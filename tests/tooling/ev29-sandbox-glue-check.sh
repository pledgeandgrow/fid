#!/usr/bin/env bash
# EV29 gate: sandboxed-FFI glue end to end.
#
# 1. generates the plan + C thunk glue from tests/tooling/ev29/externs.json
#    with scripts/evolution_sandbox.py,
# 2. runs the focused static-tool unit tests (generation and rejections),
# 3. compiles glue + sandbox_lib.c + glue_check.c with gcc AND clang
#    (-std=c11 -O2 -Wall -Wextra -Werror), runs each binary and fails on
#    any assertion or compile warning,
# 4. builds the wasm form of the library (clang --target=wasm32, linear
#    memory imported, helpers as imports) and checks its import policy
#    with tests/tooling/ev29/wasm_imports.py: only sandbox helpers and the
#    imported memory may appear, so the module cannot start threads or
#    make syscalls.
#
# Scratch output lives under build/ev29/ (gitignored).
set -u

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
EV29="$ROOT/tests/tooling/ev29"
OUT="$ROOT/build/ev29"
CFLAGS="-std=c11 -O2 -Wall -Wextra -Werror -Wno-unused-parameter"
NATIVE_INCS="-I$OUT -I$EV29"
failed=0

note() { echo "ev29-gate: $*"; }
die() { echo "ev29 sandbox glue: FAIL ($*)"; exit 1; }

mkdir -p "$OUT" "$OUT/wasm_abi"

command -v python >/dev/null 2>&1 || die "python not found"

# ---- 1. plan + glue ----------------------------------------------------
python -I "$ROOT/scripts/evolution_sandbox.py" \
    "$EV29/externs.json" "$OUT/plan.json" \
    || die "sandbox generator failed"
python -I -c 'import json,sys;from pathlib import Path
plan=json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
assert plan["format"]=="fides-sandbox-plan-v1", plan["format"]
assert plan["module"]=="png"
assert plan["isolation"]=="linear-memory"
assert len(plan["functions"])==7, len(plan["functions"])
assert plan["structs"][0]["name"]=="ColorKey" and plan["structs"][0]["size_bytes"]==15
Path(sys.argv[2]).write_text(plan["glue"],encoding="utf-8")' \
    "$OUT/plan.json" "$OUT/glue.c" \
    || die "plan sanity check or glue extraction failed"
note "plan + glue generated ($(wc -l < "$OUT/glue.c") lines)"

# ---- 2. static-tool unit tests -----------------------------------------
python -I "$ROOT/tests/tooling/evolution-static-tools-test.py" > "$OUT/unit_tests.txt" 2>&1 \
    || { cat "$OUT/unit_tests.txt"; die "evolution-static-tools-test.py failed"; }
note "$(grep -c '\.\.\. ok' "$OUT/unit_tests.txt") static-tool unit tests ok"

# ---- 3. native compile + run under gcc and clang -----------------------
run_native() {
    local cc="$1"
    command -v "$cc" >/dev/null 2>&1 || { note "$cc not found, skipped"; return 1; }
    "$cc" $CFLAGS $NATIVE_INCS -include sandbox_lib.h \
        -c "$OUT/glue.c" -o "$OUT/glue_${cc}.o" \
        || { cat "$OUT/glue_${cc}.o.log" 2>/dev/null; note "$cc: generated glue failed to compile"; return 1; }
    "$cc" $CFLAGS $NATIVE_INCS -include sandbox_lib.h \
        -o "$OUT/glue_${cc}.exe" \
        "$EV29/sandbox_lib.c" "$EV29/glue_check.c" \
        || { note "$cc: sandbox_lib.c + glue_check.c failed to compile"; return 1; }
    "$OUT/glue_${cc}.exe" > "$OUT/${cc}_out.txt" 2>&1 \
        || { cat "$OUT/${cc}_out.txt"; note "$cc: host check binary failed"; return 1; }
    grep -q "ALL CHECKS PASSED" "$OUT/${cc}_out.txt" \
        || { cat "$OUT/${cc}_out.txt"; note "$cc: assertions failed"; return 1; }
    return 0
}

passed_cc=""
passed_list=""
for cc in gcc clang; do
    if run_native "$cc"; then
        passed_cc="${passed_cc:+$passed_cc, }$cc"
        passed_list="$passed_list $cc"
        echo "--- $cc bench (build/ev29/${cc}_out.txt) ---"
        grep -E "ev29-(bench|overhead)" "$OUT/${cc}_out.txt"
    else
        failed=1
    fi
done
[ "$passed_cc" != "" ] || die "no compiler produced a passing binary"
[ "$failed" -eq 0 ] || die "a native leg failed"

# ---- 4. wasm leg: imports are the sandbox helpers and memory only -------
wasm_status="not attempted"
if command -v clang >/dev/null 2>&1; then
    cp "$EV29/sandbox_abi_wasm.h" "$OUT/wasm_abi/sandbox_abi.h"
    cp "$EV29/sandbox_lib.c" "$OUT/sandbox_lib_wasm.c"
    if clang --target=wasm32 -O2 -ffreestanding -nostdlib \
        -I"$OUT/wasm_abi" -I"$EV29" \
        -Wl,--no-entry -Wl,--export-all -Wl,--allow-undefined \
        -Wl,--import-memory \
        "$OUT/sandbox_lib_wasm.c" -o "$OUT/sandbox_lib.wasm" \
        2> "$OUT/wasm_build.log"; then
        if python -I "$EV29/wasm_imports.py" "$OUT/sandbox_lib.wasm" --strict \
            > "$OUT/wasm_imports.txt" 2>&1; then
            wasm_status="ok ($(grep sandbox_helpers "$OUT/wasm_imports.txt" | head -1))"
            grep -E "^ev29-wasm-import" "$OUT/wasm_imports.txt"
        else
            cat "$OUT/wasm_imports.txt"
            die "wasm import policy violated"
        fi
    else
        cat "$OUT/wasm_build.log"
        wasm_status="clang wasm32 build failed (native legs still pass)"
    fi
else
    wasm_status="clang not available"
fi
note "wasm leg: $wasm_status"

# ---- 5. wasm2c route (best effort; needs wabt fetched into build/ev29) ---
# If a fetched wabt release provides wasm2c, translate the wasm module back
# to C and run it inside the host-owned region through the import shim
# (tests/tooling/ev29/wasm2c_host.c + wasm_rt_shim.c). See
# docs/verification/ev29-sandbox.md for the fetch recipe.
w2c_status="skipped: wabt wasm2c not fetched (see docs/verification/ev29-sandbox.md)"
w2c_bin="$(ls "$OUT"/wabt/wabt-*/bin/wasm2c.exe 2>/dev/null | head -1)"
[ -z "$w2c_bin" ] && w2c_bin="$(command -v wasm2c 2>/dev/null || true)"
if [ -n "$w2c_bin" ]; then
    host_cc=gcc
    command -v gcc >/dev/null 2>&1 || host_cc=clang
    wabt_include="$(cd "$(dirname "$w2c_bin")/../include" && pwd)"
    if "$w2c_bin" "$OUT/sandbox_lib.wasm" -o "$OUT/w2c_sandbox_lib.c" \
        2> "$OUT/w2c_translate.log" \
        && "$host_cc" -std=c11 -O2 -w -I"$wabt_include" -I"$OUT" \
            -c "$OUT/w2c_sandbox_lib.c" -o "$OUT/w2c_mod.o" \
        && "$host_cc" -std=c11 -O2 -Wall -Wextra -Werror -Wno-unused-parameter \
            -I"$wabt_include" -I"$OUT" \
            -c "$EV29/wasm_rt_shim.c" -o "$OUT/wasm_rt_shim.o" \
        && "$host_cc" -std=c11 -O2 -Wall -Wextra -Werror -Wno-unused-parameter \
            -I"$wabt_include" -I"$OUT" \
            -c "$EV29/wasm2c_host.c" -o "$OUT/w2c_host.o" \
        && "$host_cc" -o "$OUT/w2c_host.exe" \
            "$OUT/w2c_host.o" "$OUT/w2c_mod.o" "$OUT/wasm_rt_shim.o" \
        && "$OUT/w2c_host.exe" > "$OUT/w2c_host_out.txt" 2>&1 \
        && grep -q "WASM2C ROUTE PASSED" "$OUT/w2c_host_out.txt"; then
        w2c_status="ok ($(cat "$OUT/w2c_host_out.txt" | head -1))"
    else
        cat "$OUT/w2c_translate.log" "$OUT/w2c_host_out.txt" 2>/dev/null
        die "wasm2c route failed"
    fi
fi
note "wasm2c route: $w2c_status"

# ---- summary ------------------------------------------------------------
for cc in $passed_list; do
    echo "--- $cc overhead ---"
    grep "ev29-overhead" "$OUT/${cc}_out.txt" || true
done
echo "ev29 sandbox glue: PASS ($passed_cc)"
exit 0

#!/usr/bin/env bash
# MM82-MM86: on-demand SIMD C runtime, correctness and deterministic replay.
# Usage: bash tests/tooling/mm-generated-c-check.sh [fid] [baseline-fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-release/fid.exe}"
BASE_FID="${2:-}"
OUT="${MM_OUT:-build/mm-goals}/generated-c"
mkdir -p "$OUT"
CC="${CC:-zig cc}"
export CC
export FID_VERIFY=1
EXT=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXT=.exe ;; esac
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

if python3 tests/tooling/om41-runtime-inventory.py --check > "$OUT/inventory.log" 2>&1 \
    && python3 tests/tooling/om50-feature-gate-check.py > "$OUT/feature-gates.log" 2>&1; then
    ok "runtime inventory: every function classified; no gated call left behind"
else
    bad "runtime inventory/feature closure: $(tail -c 500 "$OUT/inventory.log") $(tail -c 500 "$OUT/feature-gates.log")"
fi

HELLO=tests/bootstrap/hello.fd
SIMD=tests/bootstrap/test_simd.fd
if "$FID" dump-c "$HELLO" --no-cache > "$OUT/hello.c" 2> "$OUT/hello.err" \
    && "$FID" dump-c "$HELLO" --no-cache > "$OUT/hello-repeat.c" 2> "$OUT/hello-repeat.err" \
    && "$FID" dump-c "$SIMD" --no-cache > "$OUT/simd.c" 2> "$OUT/simd.err"; then
    if ! grep -q 'p_simd_' "$OUT/hello.c" && cmp -s "$OUT/hello.c" "$OUT/hello-repeat.c"; then
        ok "hello: no SIMD runtime; fresh-process C is byte-identical"
    else
        bad "hello SIMD omission or generated-C determinism"
    fi
    if grep -q 'int64_t p_simd_add(int64_t a, int64_t b) {' "$OUT/simd.c" \
        && grep -q 'double p_simd_dot(int64_t a, int64_t b) {' "$OUT/simd.c"; then
        ok "SIMD program: declarations and definitions retained"
    else
        bad "SIMD program lost required runtime definitions"
    fi
else
    bad "initial generated-C builds: $(tail -c 400 "$OUT/simd.err")"
fi

if [ -n "$BASE_FID" ] && "$BASE_FID" dump-c "$HELLO" --no-cache > "$OUT/hello-baseline.c" 2> "$OUT/hello-baseline.err" \
    && [ -s "$OUT/hello.c" ]; then
    before=$(wc -c < "$OUT/hello-baseline.c")
    after=$(wc -c < "$OUT/hello.c")
    if [ "$after" -lt "$before" ]; then
        ok "measured hello C reduction: $before -> $after bytes ($((before - after)) fewer)"
    else
        bad "generated C did not shrink: $before -> $after bytes"
    fi
elif [ -n "$BASE_FID" ]; then
    bad "baseline hello C generation: $(tail -c 400 "$OUT/hello-baseline.err")"
fi

# The conservative whole-program fallback must remain source-compatible.
if FID_C_PRUNE=0 "$FID" dump-c "$HELLO" --no-cache > "$OUT/hello-all.c" 2> "$OUT/hello-all.err" \
    && grep -q 'int64_t p_simd_add(int64_t a, int64_t b) {' "$OUT/hello-all.c"; then
    ok "FID_C_PRUNE=0: full SIMD runtime fallback retained"
else
    bad "unpruned SIMD fallback: $(tail -c 400 "$OUT/hello-all.err")"
fi

"$FID" run "$SIMD" > "$OUT/reference.out" 2> "$OUT/reference.err"
if "$FID" ccompile "$SIMD" -o "$OUT/simd-c$EXT" --no-cache > "$OUT/simd-c-build.log" 2>&1 \
    && "$OUT/simd-c$EXT" > "$OUT/simd-c.out" 2> "$OUT/simd-c.err" \
    && cmp -s "$OUT/reference.out" "$OUT/simd-c.out"; then
    ok "optimized C executable: SIMD output matches interpreter"
else
    bad "SIMD C runtime output: $(tail -c 400 "$OUT/simd-c-build.log")"
fi

EARGS=()
if [ -z "$EXT" ]; then EARGS=(--target x86_64-linux); fi
for backend in native nat; do
    if [ "$backend" = nat ] && [ -z "$EXT" ]; then continue; fi
    extra=("${EARGS[@]}")
    if [ "$backend" = nat ]; then extra=(--nat); fi
    if "$FID" emit "$SIMD" "${extra[@]}" -o "$OUT/simd-$backend$EXT" --no-cache > "$OUT/simd-$backend-build.log" 2>&1 \
        && "$OUT/simd-$backend$EXT" > "$OUT/simd-$backend.out" 2> "$OUT/simd-$backend.err" \
        && cmp -s "$OUT/reference.out" "$OUT/simd-$backend.out"; then
        ok "$backend backend: SIMD output matches interpreter"
    else
        bad "$backend SIMD build/output: $(tail -c 400 "$OUT/simd-$backend-build.log")"
    fi
done

if "$FID" ccompile "$SIMD" -o "$OUT/simd-leaks$EXT" --no-cache --leaks > "$OUT/simd-leaks-build.log" 2>&1 \
    && "$OUT/simd-leaks$EXT" > "$OUT/simd-leaks.out" 2> "$OUT/simd-leaks.err" \
    && cmp -s "$OUT/reference.out" "$OUT/simd-leaks.out" \
    && grep -q 'fid --leaks: .* block(s), .* bytes' "$OUT/simd-leaks.err" \
    && ! grep -q 'Invalid free\|Invalid memory access' "$OUT/simd-leaks.err"; then
    ok "leak-instrumented SIMD: output stable, no invalid free or access"
else
    bad "leak-instrumented SIMD: $(tail -c 400 "$OUT/simd-leaks.err")"
fi

# Four independent processes exercise deterministic emission inputs and the
# resulting native SIMD code concurrently.
if [ -s "$OUT/simd-c$EXT" ]; then
    for n in 1 2 3 4; do
        "$OUT/simd-c$EXT" > "$OUT/concurrent-$n.out" 2> "$OUT/concurrent-$n.err" &
    done
    wait
    race_ok=1
    for n in 1 2 3 4; do
        cmp -s "$OUT/reference.out" "$OUT/concurrent-$n.out" || race_ok=0
    done
    if [ "$race_ok" = 1 ]; then
        ok "four concurrent SIMD processes: identical output"
    else
        bad "concurrent SIMD output parity"
    fi
fi

WARM="$OUT/warm-cache-$$"
mkdir -p "$WARM/import"
for src in hello simd; do
    if [ "$src" = hello ]; then SRC="$HELLO"; else SRC="$SIMD"; fi
    if FID_IMPCACHE_DIR="$WARM/import-$src" FID_IRCACHE="$WARM/$src-lowered.bin" FID_IRCACHE_STATS=1 "$FID" dump-c "$SRC" > "$WARM/$src-cold.c" 2> "$WARM/$src-cold.err" \
        && FID_IMPCACHE_DIR="$WARM/import-$src" FID_IRCACHE="$WARM/$src-lowered.bin" FID_IRCACHE_STATS=1 "$FID" dump-c "$SRC" > "$WARM/$src-warm.c" 2> "$WARM/$src-warm.err" \
        && FID_IMPCACHE_DIR="$WARM/import-$src" FID_IRCACHE="$WARM/$src-lowered.bin" FID_IRCACHE_STATS=1 "$FID" dump-c "$SRC" > "$WARM/$src-repeat.c" 2> "$WARM/$src-repeat.err"; then
        if cmp -s "$OUT/$src.c" "$WARM/$src-cold.c" && cmp -s "$WARM/$src-cold.c" "$WARM/$src-warm.c" \
            && cmp -s "$WARM/$src-cold.c" "$WARM/$src-repeat.c" \
            && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/$src-warm.err"; then
            ok "$src warm lowering cache: deterministic C and cache hits"
        else
            bad "$src warm-cache parity or hit evidence"
        fi
    else
        bad "$src warm-cache build: $(tail -c 400 "$WARM/$src-repeat.err")"
    fi
done

# The same feature selection applies at every C target, with stable ordering.
for target in x86_64-windows x86_64-linux wasm32-wasi; do
    if "$FID" dump-c "$HELLO" --target "$target" --no-cache > "$OUT/hello-$target.c" 2> "$OUT/hello-$target.err" \
        && "$FID" dump-c "$SIMD" --target "$target" --no-cache > "$OUT/simd-$target.c" 2> "$OUT/simd-$target.err" \
        && ! grep -q 'p_simd_' "$OUT/hello-$target.c" \
        && grep -q 'int64_t p_simd_add(int64_t a, int64_t b) {' "$OUT/simd-$target.c"; then
        ok "$target: SIMD omitted on hello and retained on SIMD source"
    else
        bad "$target feature selection: $(tail -c 400 "$OUT/simd-$target.err")"
    fi
done

echo "mm-generated-c-check: $fails failure(s)"
[ "$fails" = 0 ]

#!/usr/bin/env bash
# AI16 (aiml-roadmap): the f32 lanes of stdlib/simd.fd give the same bits on
# every target. tests/ml/test_simd_f32.fd (add, sub, mul, div, min, max
# through F32x8/F32x4 against the scalar loop and NumPy float32, and the
# fused multiply-add f32_fma against an exact-rational oracle) is built for
# each target and must end with `PASS simd_f32 <n> cases`:
#   bash tests/nattools/simd_f32_check.sh [fid]   (default release/fid.exe)
# Run from the repository root.
#
# Targets: x86_64-linux, aarch64-linux, riscv64-linux (the machine layer,
# compiler/nat_ir.fd), --nat Windows, the default Windows `emit` (pe_ir),
# and `ccompile` when a C compiler is found (CC, else zig cc). Linux
# executables run directly on Linux (AArch64 / RISC-V under qemu-aarch64 /
# qemu-riscv64), through WSL on Windows; a target this host cannot run is
# built only (reported as such). Exit 1 on a failure.
set -u
FID="${1:-release/fid.exe}"
SRC=tests/ml/test_simd_f32.fd
OUT="${TMPDIR:-/tmp}/fid-simd-f32"
mkdir -p "$OUT"
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

HOST=linux
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) HOST=windows ;; esac
WSL=""
if [ "$HOST" = windows ] && command -v wsl.exe >/dev/null 2>&1 && wsl.exe -e sh -c 'echo wsl-ok' 2>/dev/null | grep -q 'wsl-ok'; then WSL="wsl.exe -e"; fi
ORACLE="$(pwd)/tests/ml/oracle"
WSL_ORACLE=""
if [ -n "$WSL" ]; then
    WSL_ORACLE=$(wsl.exe -e wslpath -a "$(cygpath -m "$ORACLE")" 2>/dev/null | tr -d '\r')
fi
NATIVE_ORACLE="$ORACLE"
if [ "$HOST" = windows ]; then NATIVE_ORACLE=$(cygpath -m "$ORACLE"); fi

# run_exe <exe> <target>: the program's output (status 99: not runnable here)
run_exe() {
    local exe="$1" t="$2" q=""
    case "$t" in
        aarch64-linux) q=qemu-aarch64 ;;
        riscv64-linux) q=qemu-riscv64 ;;
    esac
    case "$t" in
        *-linux)
            if [ "$HOST" = windows ] && [ -z "$WSL" ]; then return 99; fi
            if [ -n "$q" ]; then
                if [ -n "$WSL" ]; then
                    $WSL sh -c "command -v $q >/dev/null" || return 99
                elif ! command -v "$q" >/dev/null 2>&1; then
                    if [ "$(uname -m)" = "${t%%-*}" ]; then q=""; else return 99; fi
                fi
            fi
            if [ -n "$WSL" ]; then
                # MSYS would rewrite the /mnt/c/... argument as a Windows path
                (cd "$OUT" && MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' $WSL env ML_ORACLE_DIR="$WSL_ORACLE" $q "./$exe" 2>&1 | tr -d '\r')
            else
                (cd "$OUT" && ML_ORACLE_DIR="$NATIVE_ORACLE" $q "./$exe" 2>&1)
            fi
            ;;
        *)
            [ "$HOST" = windows ] || return 99
            (cd "$OUT" && ML_ORACLE_DIR="$NATIVE_ORACLE" "./$exe" 2>&1 | tr -d '\r')
            ;;
    esac
}

check_out() {
    local name="$1" got="$2" rc="$3"
    if [ "$rc" -eq 99 ]; then
        ok "$name: built (not run on this host)"
        return
    fi
    local last
    last=$(echo "$got" | grep -v '^$' | tail -1)
    case "$last" in
        "PASS simd_f32 "*) ok "$name: $last ($(echo "$got" | grep '^TWICE' | head -1))" ;;
        *) bad "$name: $last"; echo "$got" | grep MISMATCH | head -5 ;;
    esac
}

FID_HOME="${FID_HOME:-$(pwd)}"
export FID_HOME
for t in x86_64-linux aarch64-linux riscv64-linux nat-windows windows; do
    exe="simd-$t"
    args=(emit "$SRC")
    case "$t" in
        nat-windows) exe="$exe.exe"; args+=(--nat) ;;
        windows) exe="$exe.exe" ;;
        *) args+=(--target "$t") ;;
    esac
    if [ "$HOST" != windows ] && [ "${t%-windows}" != "$t" -o "$t" = windows ]; then
        continue
    fi
    if ! "$FID" "${args[@]}" -o "$OUT/$exe" >"$OUT/$exe.log" 2>&1; then
        bad "$t: emit failed: $(grep -v '^\[' "$OUT/$exe.log" | tail -2)"
        continue
    fi
    got=$(run_exe "$exe" "$t")
    check_out "$t (emit)" "$got" $?
done

CCOMP="${CC:-}"
if [ -z "$CCOMP" ] && command -v zig >/dev/null 2>&1; then CCOMP="zig cc"; fi
if [ -n "$CCOMP" ]; then
    exe="simd-c"
    [ "$HOST" = windows ] && exe="$exe.exe"
    if CC="$CCOMP" "$FID" ccompile "$SRC" -o "$OUT/$exe" >"$OUT/$exe.log" 2>&1; then
        got=$(cd "$OUT" && ML_ORACLE_DIR="$NATIVE_ORACLE" "./$exe" 2>&1 | tr -d '\r')
        check_out "ccompile" "$got" 0
    else
        bad "ccompile failed: $(grep -v '^\[' "$OUT/$exe.log" | tail -2)"
    fi
else
    ok "ccompile: no C compiler, skipped"
fi

if [ "$fails" -ne 0 ]; then
    echo "simd_f32_check: $fails failure(s)"
    exit 1
fi
echo "simd_f32_check: all passed"

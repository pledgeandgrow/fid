#!/usr/bin/env bash
# tests/ml/flash-attn-memory-check.sh — AI21: fa_flash's peak memory does not
# grow with the square of the sequence length.
#
#   bash tests/ml/flash-attn-memory-check.sh            # ccompile and emit
#
# Environment:
#   FID       the compiler (default: release/fid.exe or release/fid, else fid on PATH)
#   OUT       build folder (default build/ml-check/ai21-mem; never outside the tree's build/)
#   CC        C compiler for ccompile (default "zig cc" when zig is on PATH)
#
# flash_attn_peakmem.fd runs fa_flash alone (no fa_reference: that one builds
# the T x T score matrix on purpose) on one head of d 64 at lengths 256 to
# 8192 and d 128 at 4096. bench/peakmem.py measures each run's peak commit
# (Windows) or peak resident memory. The check fails when the peak at 8192
# exceeds the peak at 1024 by 64 MiB or more: the inputs and the output grow
# linearly (about 4 MiB per 1024 tokens at d 64) and the work buffers never
# grow, while one T x T score matrix at 8192 is 512 MiB. `fid explain
# --alloc` names the five allocations of fa_flash; this measures them.
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT" || exit 2

case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*) WIN=1; EXE=".exe" ;;
    *) WIN=0; EXE="" ;;
esac

if [ -z "${FID:-}" ]; then
    if [ -x "release/fid.exe" ]; then FID="$ROOT/release/fid.exe"
    elif [ -x "release/fid" ]; then FID="$ROOT/release/fid"
    else FID="$(command -v fid 2>/dev/null || true)"
    fi
fi
if [ -z "$FID" ] || [ ! -x "$FID" ]; then
    echo "flash-attn-memory-check: no fid (set FID=<compiler>)" >&2
    exit 2
fi
OUT="${OUT:-build/ml-check/ai21-mem}"
mkdir -p "$OUT" || exit 2
if [ "$WIN" = 1 ] && command -v cygpath >/dev/null 2>&1; then
    export FID_HOME="$(cygpath -w "$ROOT")"
else
    export FID_HOME="$ROOT"
fi
if [ -z "${CC:-}" ] && command -v zig >/dev/null 2>&1; then
    export CC="zig cc"
fi
PY=""
for py in python3 python; do
    if command -v "$py" > /dev/null 2>&1; then PY="$py"; break; fi
done
[ -n "$PY" ] || { echo "flash-attn-memory-check: python3 not found" >&2; exit 2; }

# A T x T score matrix of f64 at 8192 is 512 MiB; linear growth adds about
# 29 MiB between 1024 and 8192 at d 64 (inputs and output). The limit sits
# between the two.
LIMIT_KB=$((64 * 1024))

fails=0
printf '%-9s %6s %4s %12s %10s %s\n' backend length d peak-KB ms checksum
for backend in ccompile emit; do
    exe="$OUT/flash_attn_peakmem.$backend$EXE"
    rm -f "$exe"
    if [ "$backend" = ccompile ]; then
        "$FID" ccompile tests/ml/flash_attn_peakmem.fd -o "$exe" > "$OUT/$backend.build" 2>&1 || {
            echo "FAIL $backend: build"; tail -5 "$OUT/$backend.build"; fails=$((fails + 1)); continue; }
    else
        "$FID" emit tests/ml/flash_attn_peakmem.fd -o "$exe" > "$OUT/$backend.build" 2>&1 || {
            echo "FAIL $backend: build"; tail -5 "$OUT/$backend.build"; fails=$((fails + 1)); continue; }
    fi
    prev_kb=""
    for shape in "256 64" "1024 64" "2048 64" "4096 64" "8192 64" "4096 128"; do
        set -- $shape
        line="$("$PY" bench/peakmem.py --commit "$exe" "$1" "$2" 2>/dev/null)"
        kb="$(printf '%s' "$line" | awk '{print $1}')"
        ms="$(printf '%s' "$line" | awk '{print $2}')"
        status="$(printf '%s' "$line" | awk '{print $3}')"
        if [ -z "$kb" ] || [ "$status" != 0 ]; then
            echo "FAIL $backend: run $1 $2 (status '$status')"; fails=$((fails + 1)); continue
        fi
        out="$("$exe" "$1" "$2" 2>/dev/null | tail -1)"
        printf '%-9s %6s %4s %12s %10s %s\n' "$backend" "$1" "$2" "$kb" "$ms" "$out"
        case "$1 $2" in
            1024\ 64) kb_1024="$kb" ;;
            8192\ 64)
                kb_8192="$kb"
                grow=$((kb_8192 - kb_1024))
                if [ "$grow" -ge "$LIMIT_KB" ]; then
                    echo "FAIL $backend: peak grew by ${grow} KB from 1024 to 8192 (limit ${LIMIT_KB} KB)"
                    fails=$((fails + 1))
                else
                    echo "ok   $backend: peak grew by ${grow} KB from 1024 to 8192 (limit ${LIMIT_KB} KB)"
                fi ;;
        esac
        prev_kb="$kb"
    done
done

if [ "$fails" -eq 0 ]; then
    echo "flash-attn-memory-check: PASS ($FID)"
    exit 0
fi
echo "flash-attn-memory-check: FAIL ($fails)"
exit 1

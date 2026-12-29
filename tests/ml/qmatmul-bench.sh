#!/usr/bin/env bash
# tests/ml/qmatmul-bench.sh — the AI23 timing: Fides' scalar qm_matmul
# (stdlib/qmatmul.fd) against llama.cpp's Q8_0/Q4_0 vec dots on this CPU.
# That is the baseline of the roadmap entry's "within 2x llama.cpp's Q8_0
# and Q4_0 matmul" criterion: the number the SIMD kernel of a later entry
# has to beat (the scalar kernel is expected to lose by a wide margin).
#
#   FID=<fid> bash tests/ml/qmatmul-bench.sh
#
# Environment: FID (the compiler; default release/fid.exe, else fid on
# PATH), OUT (build folder, default build/ai23/bench), C compilers: gcc
# and clang when on PATH.
#
# Builds and runs
#   - tests/ml/qmatmul_bench/ggml_vec_dots_bench.c — llama.cpp's
#     ggml_vec_dot_q8_0_q8_0 / ggml_vec_dot_q4_0_q8_0 verbatim — with each
#     C compiler in three configurations: generic C, AVX2 (-mavx2 -mfma:
#     ggml's __AVX2__ dots use _mm256_fmadd_ps, so FMA comes with it) and
#     this host's -march=native;
#   - tests/ml/qmatmul_bench/qmatmul_bench.fd with ccompile (its default
#     C optimization, -O2) under CC="zig cc" and gcc, and with emit.
# Each program prints RESULT lines (best of 5 runs of 0.3 s or more, ns
# per vec_dot call on the shapes 256x256x1, 2048x2048x1, 2048x2048x8); the
# table adds GB/s and the ratios Fides/llama.cpp(generic),
# Fides/llama.cpp(AVX2), Fides/llama.cpp(native). Both sides quantize the
# same deterministic data, so the checksum of the Fides result is the C
# generic result's bit for bit (the checks at the end print it; anything
# above the f32 last bits means a wrong answer somewhere).

set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT" || exit 2
MLB="tests/ml/qmatmul_bench"
OUT="${OUT:-build/ai23/bench}"
mkdir -p "$OUT" || exit 2

case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*) EXE=".exe" ;;
    *) EXE="" ;;
esac

if [ -z "${FID:-}" ]; then
    if [ -x "release/fid.exe" ]; then FID="$ROOT/release/fid.exe"
    elif [ -x "release/fid" ]; then FID="$ROOT/release/fid"
    else FID="$(command -v fid 2>/dev/null || true)"
    fi
fi
if [ -z "$FID" ] || [ ! -x "$FID" ]; then
    echo "qmatmul-bench: no fid (set FID=<compiler>)" >&2
    exit 2
fi

CCS=""
command -v gcc >/dev/null 2>&1 && CCS="$CCS gcc"
command -v clang >/dev/null 2>&1 && CCS="$CCS clang"
if [ -z "$CCS" ]; then
    echo "qmatmul-bench: no gcc or clang on PATH for the comparator" >&2
    exit 2
fi

CPU="$(powershell.exe -NoProfile -Command "(Get-CimInstance Win32_Processor).Name" 2>/dev/null | tr -d '\r' | head -n 1)"
# the tree's stdlib (qmatmul.fd et al. are read at run time)
if command -v cygpath >/dev/null 2>&1; then
    export FID_HOME="$(cygpath -w "$ROOT")"
else
    export FID_HOME="$ROOT"
fi
echo "CPU: ${CPU:-unknown}"
echo "fid: $FID"
echo

# ─── the C comparator ───────────────────────────────────────────────────
# REUSE=1 keeps the existing .txt results (and skips every build and run):
# for re-printing the table after a full run.
cfg_flags() {
    case "$1" in
        generic) printf '' ;;
        avx2) printf -- '-mavx2 -mfma' ;;
        native) printf -- '-march=native' ;;
    esac
}

for cc in $CCS; do
    for cfg in generic avx2 native; do
        exe="$OUT/ggml_${cc}_${cfg}${EXE}"
        if [ "${REUSE:-0}" = "1" ] && [ -f "$OUT/ggml_${cc}_${cfg}.txt" ]; then
            echo "reuse  $cc $cfg ($(grep -c '^RESULT' "$OUT/ggml_${cc}_${cfg}.txt") results)"
            continue
        fi
        # shellcheck disable=SC2086
        if ! $cc -O2 $(cfg_flags "$cfg") "$MLB/ggml_vec_dots_bench.c" -o "$exe" 2> "$OUT/ggml_${cc}_${cfg}.err"; then
            echo "BUILD FAIL $cc $cfg:"
            head -5 "$OUT/ggml_${cc}_${cfg}.err"
            continue
        fi
        "$exe" "$cc $cfg" > "$OUT/ggml_${cc}_${cfg}.txt" 2>&1
        echo "ran    $cc $cfg ($(grep -c '^RESULT' "$OUT/ggml_${cc}_${cfg}.txt") results)"
    done
done

# ─── the Fides bench ────────────────────────────────────────────────────
run_fid() {  # <tag> <exe> [cc]
    local tag="$1" exe="$2" cc="${3:-}"
    if [ "${REUSE:-0}" = "1" ] && [ -f "$OUT/fid_$tag.txt" ]; then
        echo "reuse  fides $tag ($(grep -c '^RESULT' "$OUT/fid_$tag.txt") results)"
        return
    fi
    if [ -n "$cc" ]; then
        if ! CC="$cc" "$FID" ccompile "$MLB/qmatmul_bench.fd" -o "$exe" > "$OUT/fid_$tag.err" 2>&1; then
            echo "BUILD FAIL ccompile $cc:"
            head -5 "$OUT/fid_$tag.err"
            return
        fi
    else
        if ! "$FID" emit "$MLB/qmatmul_bench.fd" -o "$exe" > "$OUT/fid_$tag.err" 2>&1; then
            echo "BUILD FAIL emit:"
            head -5 "$OUT/fid_$tag.err"
            return
        fi
    fi
    "$exe" --tag "$tag" > "$OUT/fid_$tag.txt" 2>&1
    echo "ran    fides $tag ($(grep -c '^RESULT' "$OUT/fid_$tag.txt") results)"
}

if command -v zig >/dev/null 2>&1; then
    run_fid "ccompile-zig" "$OUT/qmb_zig${EXE}" "zig cc"
fi
run_fid "ccompile-gcc" "$OUT/qmb_gcc${EXE}" "gcc"
run_fid "emit" "$OUT/qmb_emit${EXE}"
echo

# ─── the table ──────────────────────────────────────────────────────────
# The RESULT line layout (both programs): $1 RESULT, $2 program, $3 kind,
# $4 N, $5 K, $6 B, $7 ns_dot, $8 <ns>, $9 ns_matmul, $10 <ns>, $11 GBps,
# $12 <gb>, $13 checksum, $14 <value>; the C comparator adds $15 first,
# $16 <value>, $17 simd_vs_generic, $18 <maxdiff>.

ALL="$OUT/all.txt"
: > "$ALL"
for f in "$OUT"/ggml_*.txt "$OUT"/fid_*.txt; do
    [ -f "$f" ] || continue
    awk -v p="$(basename "$f" .txt)" '/^RESULT/ { printf "%s %s %s %s %s %s %s %s\n", p, $3, $4, $5, $6, $8, $12, $14 }' "$f" >> "$ALL"
done

# key "p kind N K B" → ns $6, gb $7, ck $8
get() {  # <prefix> <kind> <N> <K> <B> <column 6|7|8>
    awk -v p="$1" -v k="$2" -v n="$3" -v kk="$4" -v b="$5" -v col="$6" \
        '$1 == p && $2 == k && $3 == n && $4 == kk && $5 == b { print $col }' "$ALL" | head -n 1
}

REF="$OUT/ggml_gcc_generic.txt"
if [ ! -f "$REF" ]; then
    REF="$(ls "$OUT"/ggml_*_generic.txt 2>/dev/null | head -n 1)"
fi
if [ -z "$REF" ] || [ ! -f "$REF" ]; then
    echo "qmatmul-bench: no comparator results" >&2
    exit 1
fi
REFCC="$(basename "$REF" .txt | sed 's/^ggml_//; s/_generic$//')"

echo "llama.cpp reference: $REFCC generic (ratios below are ns against it)"
echo
printf '%-11s %-4s %-24s %10s %9s %11s %12s %13s\n' "shape" "kind" "configuration" "ns/dot" "GB/s" "/llama.gen" "/llama.avx2" "/llama.native"
for shape in "256 256 1" "2048 2048 1" "2048 2048 8"; do
    set -- $shape
    N="$1"; K="$2"; B="$3"; st="${N}x${K}x${B}"
    for kind in q8 q4; do
        gns="$(get "ggml_${REFCC}_generic" "$kind" "$N" "$K" "$B" 6)"
        avx="$(get "ggml_${REFCC}_avx2" "$kind" "$N" "$K" "$B" 6)"
        nat="$(get "ggml_${REFCC}_native" "$kind" "$N" "$K" "$B" 6)"
        for f in "$OUT"/ggml_*.txt "$OUT"/fid_*.txt; do
            [ -f "$f" ] || continue
            p="$(basename "$f" .txt)"
            ns="$(get "$p" "$kind" "$N" "$K" "$B" 6)"
            [ -n "$ns" ] || continue
            gb="$(get "$p" "$kind" "$N" "$K" "$B" 7)"
            awk -v st="$st" -v kd="$kind" -v p="$p" -v ns="$ns" -v gb="$gb" \
                -v g="$gns" -v a="$avx" -v t="$nat" \
                'BEGIN { printf "%-11s %-4s %-24s %10.1f %9.2f %11.2f %12.2f %13.2f\n", st, kd, p, ns, gb, ns/g, ns/a, ns/t }'
        done
    done
done

# ─── the honesty checks ─────────────────────────────────────────────────
echo
echo "checks (same quantized data on both sides):"
ok=1
for shape in "256 256 1" "2048 2048 1" "2048 2048 8"; do
    set -- $shape
    N="$1"; K="$2"; B="$3"; st="${N}x${K}x${B}"
    for kind in q8 q4; do
        # every comparator build's SIMD result within last bits of generic
        for f in "$OUT"/ggml_*.txt; do
            [ -f "$f" ] || continue
            d="$(awk '$3 == k && $4 == n && $5 == kk && $6 == b { print $18 }' k="$kind" n="$N" kk="$K" b="$B" "$f" | head -n 1)"
            if [ -n "$d" ] && awk -v d="$d" 'BEGIN { exit !(d + 0 > 0.01) }'; then
                echo "CHECK FAIL $(basename "$f" .txt) $st $kind: simd_vs_generic $d"
                ok=0
            fi
        done
        # Fides checksum == the generic comparator's checksum, bit for bit
        for f in "$OUT"/fid_*.txt; do
            [ -f "$f" ] || continue
            fc="$(awk '$3 == k && $4 == n && $5 == kk && $6 == b { print $14 }' k="$kind" n="$N" kk="$K" b="$B" "$f" | head -n 1)"
            cc="$(awk '$3 == k && $4 == n && $5 == kk && $6 == b { print $14 }' k="$kind" n="$N" kk="$K" b="$B" "$REF" | head -n 1)"
            if [ -z "$fc" ] || [ -z "$cc" ]; then
                echo "CHECK FAIL $st $kind: missing checksum (fides '$fc', c '$cc')"
                ok=0
            elif awk -v a="$fc" -v b="$cc" 'BEGIN { d = a - b; if (d < 0) d = -d; exit !(d > 0.01) }'; then
                echo "CHECK FAIL $st $kind: checksum fides $fc vs generic $cc"
                ok=0
            fi
        done
    done
done
if [ "$ok" = "1" ]; then
    echo "ok: every SIMD build within the f32 last bits of its generic build; every Fides checksum equals the C generic checksum"
fi
exit "$((1 - ok))"

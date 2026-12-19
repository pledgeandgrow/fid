#!/bin/bash
# AI15 / AI18 (aiml-roadmap): the Fides f32 GEMM of stdlib/blas.fd timed
# against NumPy (its OpenBLAS), and its thread scaling on the work pool of
# stdlib/parallel.fd. The numbers of docs/perf/blas-gemm.md come from here.
#
#   FID=release/fid.exe bash tests/tooling/blas-bench.sh [N ...]
#
# Run from the repository root. Sizes default to 256 512 1024 2048 4096.
# Builds tests/ml/blas_bench.fd three ways: `ccompile` (the C path, the C
# compiler's baseline CPU), `ccompile --cpu x86-64-v3` (the C path with
# AVX2) and `emit` (the native path). For each size it prints one line per
# build with the best single-thread time (raw arrays and Vec<f32>), NumPy's
# best time with OPENBLAS_NUM_THREADS=1, and the largest difference between
# the Fides product and NumPy's. Then, at SCALE_N (2048), the work pool with
# 1, 2, 4, ... threads up to the processors online, and NumPy's.
#
# Environment: FID, CC (the C compiler of the two C builds; unset: the one
# `fid ccompile` picks; the result depends on it, see docs/perf/blas-gemm.md),
# PYTHON (python), OUT (build folder), SCALE_N, EMIT_MAX (the largest N the
# native build is timed at more than once: above it one run, default 1024),
# NO_EMIT=1 (no native build), NO_NUMPY=1.
FID=${FID:-release/fid.exe}
case "$FID" in /*|?:*) ;; *) FID="$(pwd)/$FID" ;; esac
export FID_HOME="${FID_HOME:-$(pwd)}"
OUT=${OUT:-${TMPDIR:-/tmp}/fid-blas-bench}
mkdir -p "$OUT"
PY=${PYTHON:-python}
EXE=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXE=.exe ;; esac
native() { if [ -n "$EXE" ]; then cygpath -m "$1"; else echo "$1"; fi; }
SIZES="${*:-256 512 1024 2048 4096}"
SCALE_N=${SCALE_N:-2048}
EMIT_MAX=${EMIT_MAX:-1024}
CPUS=$(nproc 2>/dev/null || echo 4)
export FIDES_BLAS=none
have_numpy=0
if [ -z "${NO_NUMPY:-}" ] && "$PY" -c "import numpy" >/dev/null 2>&1; then have_numpy=1; fi

"$FID" ccompile tests/ml/blas_bench.fd -o "$OUT/bench_c$EXE" > "$OUT/c.log" 2>&1 || { echo "ccompile failed: $(tail -2 "$OUT/c.log")"; exit 1; }
"$FID" ccompile tests/ml/blas_bench.fd --cpu x86-64-v3 -o "$OUT/bench_v3$EXE" > "$OUT/v3.log" 2>&1 || { echo "ccompile --cpu x86-64-v3 failed: $(tail -2 "$OUT/v3.log")"; exit 1; }
BUILDS="c v3"
if [ -z "${NO_EMIT:-}" ]; then
    BUILDS="c v3 emit"
    "$FID" emit tests/ml/blas_bench.fd -o "$OUT/bench_emit$EXE" > "$OUT/emit.log" 2>&1 || { echo "emit failed: $(tail -2 "$OUT/emit.log")"; exit 1; }
fi
echo "C compiler: $(grep -o 'Running [^.]*' "$OUT/c.log" | head -1 | sed 's/Running //')"

us_of() { echo "$1" | grep '^GEMM' | sed 's/.* us \([0-9]*\) .*/\1/'; }
gf() { awk -v n="$1" -v us="$2" 'BEGIN { if (us > 0) printf "%.1f", 2.0 * n * n * n / us / 1000.0; else printf "-" }'; }
ms() { awk -v us="$1" 'BEGIN { printf "%.2f", us / 1000.0 }'; }

echo "| N | build | raw ms | raw GFLOP/s | Vec ms | Vec GFLOP/s | NumPy 1 thread ms | NumPy GFLOP/s | max abs diff | diff / max abs C |"
echo "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|"
for n in $SIZES; do
    np_us="-"; np_gf="-"
    if [ $have_numpy = 1 ]; then
        np_us=$(OPENBLAS_NUM_THREADS=1 "$PY" tests/tooling/blas_bench.py time $n | sed 's/.* us \([0-9]*\) .*/\1/')
        np_gf=$(gf $n $np_us); np_us=$(ms $np_us)
    fi
    for b in $BUILDS; do
        runs=3
        if [ $b = emit ] && [ $n -gt $EMIT_MAX ]; then runs=1; fi
        raw=$(us_of "$(BLAS_BENCH_RUNS=$runs "$OUT/bench_$b$EXE" $n raw)")
        pre="$OUT/prod_${b}_$n"
        rm -f "$pre".*.f32
        vec=$(us_of "$(BLAS_BENCH_RUNS=$runs "$OUT/bench_$b$EXE" $n vec "$(native "$pre")")")
        d="-"; rel="-"
        if [ $have_numpy = 1 ]; then
            cmp=$("$PY" tests/tooling/blas_bench.py compare "$(native "$pre")" $n)
            d=$(echo "$cmp" | sed -n 's/.*max|fides-numpy| \([^ ]*\) rel \([^ ]*\) .*/\1/p')
            rel=$(echo "$cmp" | sed -n 's/.*max|fides-numpy| \([^ ]*\) rel \([^ ]*\) .*/\2/p')
        fi
        rm -f "$pre".*.f32
        case $b in c) name="ccompile" ;; v3) name="ccompile --cpu x86-64-v3" ;; *) name="emit" ;; esac
        echo "| $n | $name | $(ms $raw) | $(gf $n $raw) | $(ms $vec) | $(gf $n $vec) | $np_us | $np_gf | $d | $rel |"
    done
done

echo
echo "| N | build | threads | raw ms | raw speed-up | Vec ms | Vec speed-up |"
echo "|---:|---|---:|---:|---:|---:|---:|"
n=$SCALE_N
for b in c v3; do
    case $b in c) name="ccompile" ;; *) name="ccompile --cpu x86-64-v3" ;; esac
    raw1=$(us_of "$("$OUT/bench_$b$EXE" $n raw)")
    vec1=$(us_of "$("$OUT/bench_$b$EXE" $n vec)")
    echo "| $n | $name | one, no pool | $(ms $raw1) | 1.00 | $(ms $vec1) | 1.00 |"
    t=1
    while [ $t -le $CPUS ]; do
        rawp=$(us_of "$(FIDES_THREADS=$t "$OUT/bench_$b$EXE" $n rawpar)")
        vecp=$(us_of "$(FIDES_THREADS=$t "$OUT/bench_$b$EXE" $n par)")
        echo "| $n | $name | $t | $(ms $rawp) | $(awk -v a=$raw1 -v b=$rawp 'BEGIN { printf "%.2f", a / b }') | $(ms $vecp) | $(awk -v a=$vec1 -v b=$vecp 'BEGIN { printf "%.2f", a / b }') |"
        t=$((t * 2))
    done
done
if [ $have_numpy = 1 ]; then
    np1=$(OPENBLAS_NUM_THREADS=1 "$PY" tests/tooling/blas_bench.py time $n | sed 's/.* us \([0-9]*\) .*/\1/')
    t=1
    while [ $t -le $CPUS ]; do
        npt=$(OPENBLAS_NUM_THREADS=$t "$PY" tests/tooling/blas_bench.py time $n | sed 's/.* us \([0-9]*\) .*/\1/')
        echo "| $n | NumPy (OpenBLAS) | $t | $(ms $npt) | $(awk -v a=$np1 -v b=$npt 'BEGIN { printf "%.2f", a / b }') | | |"
        t=$((t * 2))
    done
fi

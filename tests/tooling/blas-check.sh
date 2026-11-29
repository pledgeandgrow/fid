#!/bin/bash
# AI14 (aiml-roadmap): stdlib/blas.fd through a BLAS library and without one.
#   BLAS_DIR=<folder holding libopenblas.dll / libopenblas.so> \
#   FID=release/fid.exe bash tests/tooling/blas-check.sh
# Run from the repository root. Checks:
#   1. tests/ml/test_blas.fd (gemm, gemv, axpy, dot, syrk in f32 and f64
#      against exact values) passes on ccompile and emit with the library
#      on the loader's path, and says `BACKEND openblas (...)`;
#   2. a 1024 x 1024 x 1024 f32 matmul (tests/ml/blas_1024.fd) through the
#      library is within 1e-4 of NumPy's float32 A @ B
#      (tests/tooling/blas_compare.py), on emit and on ccompile;
#   3. with FIDES_BLAS=none and with no library on the path, the same
#      program still runs, says `BACKEND fides (...)`, and its result (N =
#      ${FALLBACK_N:-256}) is within 1e-4 of NumPy.
# Without BLAS_DIR, 1 and 2 are skipped (said so) and 3 runs.
FID=${FID:-release/fid.exe}
case "$FID" in /*|?:*) ;; *) FID="$(pwd)/$FID" ;; esac
export FID_HOME="${FID_HOME:-$(pwd)}"
OUT=${OUT:-${TMPDIR:-/tmp}/fid-blas-check}
mkdir -p "$OUT"
PY=${PYTHON:-python}
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }
EXE=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXE=.exe ;; esac
native() { if [ -n "$EXE" ]; then cygpath -m "$1"; else echo "$1"; fi; }
if [ -z "${CC:-}" ] && command -v zig >/dev/null 2>&1; then export CC="zig cc"; fi

build() {  # build <backend> <src> <exe>
    if [ "$1" = emit ]; then
        "$FID" emit "$2" -o "$3" > "$3.log" 2>&1
    else
        "$FID" ccompile "$2" -o "$3" > "$3.log" 2>&1
    fi
}

if [ -n "${BLAS_DIR:-}" ]; then
    LIBPATH="$PATH:$BLAS_DIR"
    # 1. the small oracle test through the library
    for be in ccompile emit; do
        exe="$OUT/test_blas_$be$EXE"
        if ! build $be tests/ml/test_blas.fd "$exe"; then bad "1. $be: build failed ($(tail -2 "$exe.log"))"; continue; fi
        out=$(PATH="$LIBPATH" "$exe" 2>&1 | tr -d '\r')
        last=$(echo "$out" | tail -1)
        backend=$(echo "$out" | grep '^BACKEND' | head -1)
        case "$last|$backend" in
            "PASS blas "*"|BACKEND openblas"*) ok "1. $be: $last, $backend" ;;
            *) bad "1. $be: $last, $backend"; echo "$out" | grep MISMATCH | head -5 ;;
        esac
    done
    # 2. 1024^3 through the library, against NumPy
    for be in emit ccompile; do
        exe="$OUT/blas_1024_$be$EXE"
        if ! build $be tests/ml/blas_1024.fd "$exe"; then bad "2. $be: build failed ($(tail -2 "$exe.log"))"; continue; fi
        npy="$OUT/c1024_$be.npy"
        rm -f "$npy"
        out=$(PATH="$LIBPATH" "$exe" "$(native "$npy")" 1024 2>&1 | tr -d '\r')
        echo "$out" | sed 's/^/     /'
        if ! echo "$out" | grep -q '^BACKEND openblas'; then bad "2. $be: not through OpenBLAS"; continue; fi
        cmp=$("$PY" tests/tooling/blas_compare.py "$(native "$npy")" 1024 1e-4 2>&1)
        echo "$cmp" | sed 's/^/     /'
        if echo "$cmp" | grep -q '^OK'; then ok "2. $be: 1024^3 f32 matmul through OpenBLAS within 1e-4 of NumPy"; else bad "2. $be: $cmp"; fi
    done
else
    ok "1, 2: skipped (no BLAS_DIR)"
fi

# 3. no library: the Fides kernel, and the program says so
FN=${FALLBACK_N:-256}
for be in emit ccompile; do
    exe="$OUT/blas_1024_$be$EXE"
    if [ ! -x "$exe" ] && ! build $be tests/ml/blas_1024.fd "$exe"; then bad "3. $be: build failed"; continue; fi
    for how in none nopath; do
        npy="$OUT/cfb_${be}_$how.npy"
        rm -f "$npy"
        if [ $how = none ]; then
            out=$(FIDES_BLAS=none "$exe" "$(native "$npy")" $FN 2>&1 | tr -d '\r')
        else
            # PATH without the library's folder
            out=$("$exe" "$(native "$npy")" $FN 2>&1 | tr -d '\r')
        fi
        backend=$(echo "$out" | grep '^BACKEND' | head -1)
        case "$backend" in
            "BACKEND fides"*) ;;
            *) bad "3. $be $how: $backend (wanted the Fides kernel; is a BLAS library on PATH?)"; continue ;;
        esac
        cmp=$("$PY" tests/tooling/blas_compare.py "$(native "$npy")" $FN 1e-4 2>&1)
        if echo "$cmp" | grep -q '^OK'; then ok "3. $be $how: $backend, $(echo "$out" | grep '^SGEMM'), $(echo "$cmp" | head -1)"; else bad "3. $be $how: $cmp"; fi
    done
done
[ $fail = 0 ] && echo "blas-check: all passed" || echo "blas-check: FAILED"
exit $fail

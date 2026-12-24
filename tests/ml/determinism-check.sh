#!/usr/bin/env bash
# AI12: the same bits on every path. tests/ml/determinism_bits.fd prints the
# f64 bit patterns of reductions (tensor sum/mean/max/min/matmul/dot/softmax/
# sigmoid, tonight's activations, losses and special functions) built from
# an integer recurrence; this runs it on run, ccompile and emit and requires
# identical lines. The parallel pool and blocked GEMM legs then compare 1, 2
# and 8 workers on all three backends, covering fixed-order parallel folds
# and f32 sums. Vector widths still have no tensor-path switch to exercise.
# Usage: FID=<fid> bash tests/ml/determinism-check.sh
set -u
FID="${FID:-release/fid.exe}"
OUT="${OUT:-${TMPDIR:-/tmp}/fid-determinism}"
mkdir -p "$OUT"
export FID_HOME="${FID_HOME:-$(pwd)}"
P=tests/ml/determinism_bits.fd
"$FID" run "$P" > "$OUT/run.txt" 2>/dev/null || { echo "FAIL run (rc $?)"; exit 1; }
"$FID" ccompile "$P" -o "$OUT/det_c.exe" > "$OUT/cc.log" 2>&1 && "$OUT/det_c.exe" > "$OUT/ccompile.txt" || { echo "FAIL ccompile"; exit 1; }
"$FID" emit "$P" -o "$OUT/det_e.exe" > "$OUT/emit.log" 2>&1 && "$OUT/det_e.exe" > "$OUT/emit.txt" || { echo "FAIL emit"; exit 1; }
n=$(wc -l < "$OUT/run.txt")
fail=0
for b in ccompile emit; do
  if cmp -s <(tr -d '\r' < "$OUT/run.txt") <(tr -d '\r' < "$OUT/$b.txt"); then
    echo "ok   $b: the same $n bit patterns as run"
  else
    echo "FAIL $b differs from run:"; diff <(tr -d '\r' < "$OUT/run.txt") <(tr -d '\r' < "$OUT/$b.txt") | head -20; fail=1
  fi
done
# AI18 made tensor GEMM and fixed-order reductions parallel. Compile each
# program once per compiled backend, then require identical output at 1, 2
# and 8 workers; the interpreter remains the single-threaded oracle.
thread_program() {
  local name="$1" src="$2" backend t exe base ref
  for backend in run ccompile emit; do
    base="$OUT/${name}.${backend}"
    exe="$base.exe"
    if [ "$backend" != run ]; then
      "$FID" "$backend" "$src" -o "$exe" > "$base.build" 2>&1 || { echo "FAIL $name $backend build"; fail=1; continue; }
    fi
    for t in 1 2 8; do
      if [ "$backend" = run ]; then
        FIDES_THREADS="$t" "$FID" run "$src" > "$base.$t.txt" 2> "$base.$t.log" || { echo "FAIL $name run threads=$t"; fail=1; continue; }
      else
        FIDES_THREADS="$t" "$exe" > "$base.$t.txt" 2>> "$base.$t.log" || { echo "FAIL $name $backend threads=$t"; fail=1; continue; }
      fi
      if [ "$t" = 1 ]; then
        ref="$base.1.txt"
      elif ! cmp -s <(tr -d '\r' < "$ref") <(tr -d '\r' < "$base.$t.txt"); then
        echo "FAIL $name $backend: threads=1 and $t differ"
        diff <(tr -d '\r' < "$ref") <(tr -d '\r' < "$base.$t.txt") | head -20
        fail=1
      fi
    done
    [ $fail = 0 ] && echo "ok   $name $backend: identical output with 1, 2 and 8 threads"
  done
}

thread_program par_pool tests/bootstrap/test_par_pool.fd
thread_program blas_blocked tests/ml/test_blas_blocked.fd

[ $fail = 0 ] && echo "determinism-check: ok ($n values; threaded reductions and GEMM)" || { echo "determinism-check: FAILED"; exit 1; }

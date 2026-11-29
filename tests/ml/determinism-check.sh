#!/usr/bin/env bash
# AI12: the same bits on every path. tests/ml/determinism_bits.fd prints the
# f64 bit patterns of reductions (tensor sum/mean/max/min/matmul/dot/softmax/
# sigmoid, tonight's activations, losses and special functions) built from
# an integer recurrence; this runs it on run, ccompile and emit and requires
# identical lines. Threads (AI18) and vector widths (AI16) do not change any
# of these paths yet: no tensor operation is threaded or vectorized.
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
[ $fail = 0 ] && echo "determinism-check: ok ($n values)" || { echo "determinism-check: FAILED"; exit 1; }

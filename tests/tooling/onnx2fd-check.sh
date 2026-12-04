#!/usr/bin/env bash
# AI30: ONNX to Fides source (tools/onnx2fd.fd, stdlib/onnx_gen.fd).
# For each runnable ONNX model of tests/ml/data/onnx (the models of
# tests/ml/test_onnx_run.fd): onnx2fd writes the model as Fides source and
# its weights as safetensors; `fid check` passes on the source; the
# generated program's outputs on onnx2fd's deterministic inputs are, bit
# for bit, what onnx_run computes for the ONNX graph on the same inputs
# (`onnx2fd --ref`). attrs.onnx (a Custom op) and mnist-12-int8.onnx (the
# quantized operators) are refused with the operator named.
# Usage: bash tests/tooling/onnx2fd-check.sh [fid] [model ...]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-${FID:-release/fid.exe}}"
[ $# -gt 0 ] && shift
export FID_HOME="${FID_HOME:-$(cygpath -m "$(pwd)" 2>/dev/null || pwd)}"
T=$(mktemp -d 2>/dev/null || echo "build/onnx2fd-check.$$")
mkdir -p "$T"
TM=$(cygpath -m "$T" 2>/dev/null || echo "$T")
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }
quiet() { tr -d '\r' | grep -v '^\['; }
D=tests/ml/data/onnx
MODELS="$*"
[ -z "$MODELS" ] && MODELS="mlp cnn encoder external gpt2-tiny bert-tiny mnist-8 mnist-12"
for m in $MODELS; do
  src="$TM/$m.fd"
  "$FID" run tools/onnx2fd.fd "$D/$m.onnx" "$src" > "$T/$m.conv.txt" 2>&1
  if [ $? != 0 ] || [ ! -f "$src" ] || [ ! -f "$TM/$m.safetensors" ]; then
    bad "$m: not converted"; quiet < "$T/$m.conv.txt" | head -5 | sed 's/^/    | /'; continue
  fi
  ok "$m: converted ($(quiet < "$T/$m.conv.txt" | sed -n 's/.*: \([0-9]* nodes, [0-9]* weights\).*/\1/p'))"
  grep -q "^model " "$src" || bad "$m: the source has no model declaration"
  if "$FID" check "$src" > "$T/$m.check.txt" 2>&1; then
    ok "$m: fid check passes on the generated source"
  else
    bad "$m: fid check fails"; quiet < "$T/$m.check.txt" | head -8 | sed 's/^/    | /'; continue
  fi
  "$FID" run tools/onnx2fd.fd --ref "$D/$m.onnx" 2>&1 | quiet > "$T/$m.ref.txt"
  "$FID" run "$src" 2>&1 | quiet > "$T/$m.gen.txt"
  n=$(grep -c '^output ' "$T/$m.ref.txt")
  v=$(grep -vc '^output ' "$T/$m.ref.txt")
  if [ "$n" -gt 0 ] && cmp -s "$T/$m.ref.txt" "$T/$m.gen.txt"; then
    ok "$m: the generated program gives onnx_run's $n output(s), $v values bit for bit"
  else
    bad "$m: outputs differ from onnx_run's"
    diff "$T/$m.ref.txt" "$T/$m.gen.txt" | head -8 | sed 's/^/    | /'
  fi
done
# refusals: the operator is named and nothing is written
for r in "attrs:Custom" "mnist-12-int8:QLinearConv"; do
  m=${r%%:*}; op=${r#*:}
  out=$("$FID" run tools/onnx2fd.fd "$D/$m.onnx" "$TM/$m.fd" 2>&1 | quiet); st=$?
  if printf '%s\n' "$out" | grep -q "refused: .*operator.*$op" && [ ! -f "$TM/$m.fd" ]; then
    ok "$m: refused, $op named"
  else
    bad "$m: not refused with $op named"; printf '%s\n' "$out" | head -4 | sed 's/^/    | /'
  fi
done
if [ $fail = 0 ]; then echo "onnx2fd-check: ok"; else echo "onnx2fd-check: FAILED (files in $T)"; exit 1; fi

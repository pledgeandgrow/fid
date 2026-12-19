#!/bin/bash
# tests/wasm/simd-yield-check.sh — XT38: the vectorizer's gate on stack
# switching (compiler/wasm.fd wv_prepare, wg_as_analyze). Builds
# tests/wasm/simd_yield.fd with `fid wasm` and FID_NAT_ON=vzdump. Checked:
#   - sum_pure (a @simd loop in a function that cannot give control away)
#     is a vector loop;
#   - sum_turns (the same loop, then task_yield) is skipped as "in as_set",
#     and so is not in the "[wasm] simd:" line;
#   - the module validates and prints its Expected output under Node, and
#     under wasmtime when it is on PATH (WASMTIME=0: not).
#
#   FID=release/fid.exe bash tests/wasm/simd-yield-check.sh
#   OUT=<dir>   default build/wasm-simd
set -u
cd "$(dirname "$0")/../.." || exit 1
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) DEF=release/fid.exe ;; *) DEF=release/fid ;; esac
FID="${FID:-$DEF}"
OUT="${OUT:-build/wasm-simd}"
mkdir -p "$OUT"
WT=""
if [ "${WASMTIME:-1}" != 0 ] && command -v wasmtime > /dev/null 2>&1; then WT=wasmtime; fi
pass=0; fail=0
res() {   # res <ok 0/1> <what> <why>
  if [ "$1" = 1 ]; then echo "PASS  $2"; pass=$((pass+1)); else echo "FAIL  $2 ($3)"; fail=$((fail+1)); fi
}
S=tests/wasm/simd_yield.fd
W="$OUT/simd_yield.wasm"
WANT=$(tr -d '\r' < "$S" | sed -n '/^\/\/ Expected output:/,/^[^/]/p' | sed -n 's|^// \(.*\)|\1|p' | sed '1d')
if FID_NAT_ON=vzdump timeout 600 "$FID" wasm "$S" -o "$W" > "$W.log" 2>&1 && node tests/wasm/validate.mjs "$W" > "$W.valid" 2>&1; then
  line=$(grep -a '^\[wasm\] simd:' "$W.log")
  echo "$line" | grep -q "[( ]sum_pure bb"
  res "$([ $? = 0 ] && echo 1 || echo 0)" "sum_pure is a vector loop ($line)" "not taken"
  grep -aq '^\[vectorize\] sum_turns: skipped, in as_set' "$W.log"
  res "$([ $? = 0 ] && echo 1 || echo 0)" "sum_turns (it yields) is skipped: in as_set" "no such [vectorize] line"
  ! echo "$line" | grep -q "sum_turns"
  res "$([ $? = 0 ] && echo 1 || echo 0)" "sum_turns has no vector loop" "it is in the simd line"
  for r in node $WT; do
    if [ "$r" = node ]; then
      timeout 120 node scripts/wasm-run.mjs "$W" < /dev/null > "$W.$r.out" 2> "$W.$r.err"
    else
      timeout 120 wasmtime run "$W" < /dev/null > "$W.$r.out" 2> "$W.$r.err"
    fi
    rc=$?
    got=$(tr -d '\r' < "$W.$r.out")
    res "$([ "$rc" = 0 ] && [ "$got" = "$WANT" ] && echo 1 || echo 0)" "simd_yield under $r" "rc $rc, output differs"
  done
else
  res 0 "simd_yield build" "$(grep -a -m1 -i 'error\|invalid' "$W.log" "$W.valid" 2> /dev/null | cut -c1-160)"
fi
[ -n "$WT" ] || echo "(wasmtime not on PATH: Node only)"
echo "fid wasm SIMD yield checks: $pass passed, $fail failed"
[ $fail = 0 ]

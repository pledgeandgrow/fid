#!/bin/bash
# tests/wasm/simd-check.sh — XT38: `@simd` loops of `fid wasm` in SIMD128
# (compiler/wasm.fd "Vector loops"). Checked:
#   - tests/bootstrap/test_simd_native.fd: the build's "[wasm] simd:" line
#     names the TAKEN loops (sum_i, add_into, sub_k, diff: checked i64
#     + and -, a checked sum, an invariant operand, a Vec written in
#     place), FID_NAT_ON=vzdump says why the f64 sum (fsum) is not
#     taken; the module validates (Node's engine: SIMD128 included); it
#     prints its Expected output under Node and wasmtime (WASMTIME=0: not);
#   - the same with FID_NAT_OFF=wsimd: no vector loop, the same output;
#   - tests/bootstrap/test_simd_annotation.fd: its Expected output;
#   - tests/nattools/simd_ovf_{add,start,sum}.fd: the pre-scan skips the
#     vector loop and the loop panics on the overflow as written ("start",
#     then an overflow panic, exit 1, never "done");
#   - tests/nattools/simd_bench.fd: the same checksums with and without the
#     vector loops, and the time of each (printed, not checked).
#
#   FID=release/fid.exe bash tests/wasm/simd-check.sh
#   OUT=<dir>   default build/wasm-simd
set -u
cd "$(dirname "$0")/../.." || exit 1
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) DEF=release/fid.exe ;; *) DEF=release/fid ;; esac
FID="${FID:-$DEF}"
OUT="${OUT:-build/wasm-simd}"
mkdir -p "$OUT"
WT=""
if [ "${WASMTIME:-1}" != 0 ] && command -v wasmtime > /dev/null 2>&1; then WT=wasmtime; fi
TAKEN="sum_i add_into sub_k diff"
pass=0; fail=0
res() {   # res <ok 0/1> <what> <why>
  if [ "$1" = 1 ]; then echo "PASS  $2"; pass=$((pass+1)); else echo "FAIL  $2 ($3)"; fail=$((fail+1)); fi
}
expected() { tr -d '\r' < "$1" | sed -n '/^\/\/ Expected output:/,/^[^/]/p' | sed -n 's|^// \(.*\)|\1|p' | sed '1d'; }
build() {   # build <src> <out.wasm> [VAR=value ...]
  local src="$1" wasm="$2"; shift 2
  env "$@" timeout 600 "$FID" wasm "$src" -o "$wasm" > "$wasm.log" 2>&1 && node tests/wasm/validate.mjs "$wasm" > "$wasm.valid" 2>&1
}
runs() {   # runs <runner> <wasm>: stdout to <wasm>.<runner>.out, rc echoed
  if [ "$1" = node ]; then
    timeout 120 node scripts/wasm-run.mjs "$2" < /dev/null > "$2.$1.out" 2> "$2.$1.err"
  else
    timeout 120 wasmtime run "$2" < /dev/null > "$2.$1.out" 2> "$2.$1.err"
  fi
  echo $?
}

T=tests/bootstrap/test_simd_native.fd
A=tests/bootstrap/test_simd_annotation.fd
WANT=$(expected "$T")
WANTA=$(expected "$A")

# 1. test_simd_native: the loops taken, the output
if build "$T" "$OUT/native.wasm" FID_NAT_ON=vzdump; then
  line=$(grep -a '^\[wasm\] simd:' "$OUT/native.wasm.log")
  miss=""
  for f in $TAKEN; do echo "$line" | grep -q "[( ]$f bb" || miss="$miss $f"; done
  res "$([ -z "$miss" ] && echo 1 || echo 0)" "test_simd_native: the TAKEN loops are vector loops ($line)" "not taken:$miss"
  grep -aq '^\[vectorize\] fsum: .* not vectorized' "$OUT/native.wasm.log"
  res "$([ $? = 0 ] && echo 1 || echo 0)" "test_simd_native: fsum (an f64 sum) stays scalar" "no [vectorize] line for fsum"
  for r in node $WT; do
    rc=$(runs $r "$OUT/native.wasm")
    got=$(tr -d '\r' < "$OUT/native.wasm.$r.out")
    res "$([ "$rc" = 0 ] && [ "$got" = "$WANT" ] && echo 1 || echo 0)" "test_simd_native under $r" "rc $rc, output differs"
  done
else
  res 0 "test_simd_native build" "$(grep -a -m1 -i 'error\|invalid' "$OUT/native.wasm.log" "$OUT/native.wasm.valid" | cut -c1-160)"
fi

# 2. FID_NAT_OFF=wsimd: no vector loop, the same output
if build "$T" "$OUT/native_off.wasm" FID_NAT_OFF=wsimd; then
  ! grep -aq '^\[wasm\] simd:' "$OUT/native_off.wasm.log"
  res "$([ $? = 0 ] && echo 1 || echo 0)" "FID_NAT_OFF=wsimd: no vector loop" "a [wasm] simd: line"
  rc=$(runs node "$OUT/native_off.wasm")
  got=$(tr -d '\r' < "$OUT/native_off.wasm.node.out")
  res "$([ "$rc" = 0 ] && [ "$got" = "$WANT" ] && echo 1 || echo 0)" "test_simd_native with FID_NAT_OFF=wsimd" "rc $rc, output differs"
else
  res 0 "test_simd_native build with FID_NAT_OFF=wsimd" "build failed"
fi

# 3. test_simd_annotation
if build "$A" "$OUT/annot.wasm"; then
  for r in node $WT; do
    rc=$(runs $r "$OUT/annot.wasm")
    got=$(tr -d '\r' < "$OUT/annot.wasm.$r.out")
    res "$([ "$rc" = 0 ] && [ "$got" = "$WANTA" ] && echo 1 || echo 0)" "test_simd_annotation under $r ($(grep -a '^\[wasm\] simd:' "$OUT/annot.wasm.log" | cut -c8-))" "rc $rc, output differs"
  done
else
  res 0 "test_simd_annotation build" "build failed"
fi

# 4. the overflow programs
for o in add start sum; do
  src="tests/nattools/simd_ovf_$o.fd"
  if build "$src" "$OUT/ovf_$o.wasm"; then
    for r in node $WT; do
      rc=$(runs $r "$OUT/ovf_$o.wasm")
      sout=$(tr -d '\r' < "$OUT/ovf_$o.wasm.$r.out")
      ok=0
      [ "$sout" = "start" ] && [ "$rc" = 1 ] && grep -aqi 'overflow' "$OUT/ovf_$o.wasm.$r.err" && ok=1
      res $ok "simd_ovf_$o under $r panics on the overflow" "rc $rc, stdout '$sout'"
    done
  else
    res 0 "simd_ovf_$o build" "build failed"
  fi
done

# 5. the bench: the same checksums, and the times
B=tests/nattools/simd_bench.fd
if build "$B" "$OUT/bench.wasm" && build "$B" "$OUT/bench_off.wasm" FID_NAT_OFF=wsimd; then
  t0=$(date +%s%N); runs node "$OUT/bench.wasm" > /dev/null; t1=$(date +%s%N)
  runs node "$OUT/bench_off.wasm" > /dev/null; t2=$(date +%s%N)
  cmp -s "$OUT/bench.wasm.node.out" "$OUT/bench_off.wasm.node.out"
  res "$([ $? = 0 ] && echo 1 || echo 0)" "simd_bench: the same checksums with and without vector loops ($(( (t1 - t0) / 1000000 )) ms with, $(( (t2 - t1) / 1000000 )) ms without, under Node)" "checksums differ"
else
  res 0 "simd_bench build" "build failed"
fi

[ -n "$WT" ] || echo "(wasmtime not on PATH: Node only)"
echo "fid wasm SIMD checks: $pass passed, $fail failed"
[ $fail = 0 ]

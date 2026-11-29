#!/usr/bin/env bash
# AI59: errors a newcomer can act on. Each tests/ml/errors/err_*.fd makes one
# tensor shape error; its `// expect-message:` and `// expect-fix:` lines are
# the text the program must print (on stderr or stdout) on run, ccompile and
# emit, and it must exit non-zero. Before, a bad matmul computed garbage on
# ccompile (the C bodies did not check), and run and emit printed other texts.
# Usage: FID=<fid> [BACKENDS=run,ccompile,emit] bash tests/ml/errors-check.sh
set -u
FID="${FID:-release/fid.exe}"
BACKENDS="${BACKENDS:-run,ccompile,emit}"
OUT="${OUT:-${TMPDIR:-/tmp}/fid-ml-errors}"
mkdir -p "$OUT"
export FID_HOME="${FID_HOME:-$(pwd)}"
pass=0; fail=0
for f in tests/ml/errors/err_*.fd; do
  n=$(basename "$f" .fd)
  msg=$(grep -m1 '^// expect-message: ' "$f" | sed 's|^// expect-message: ||' | tr -d '\r')
  fix=$(grep -m1 '^// expect-fix: ' "$f" | sed 's|^// expect-fix: ||' | tr -d '\r')
  for b in $(echo "$BACKENDS" | tr ',' ' '); do
    case $b in
      run) "$FID" run "$f" > "$OUT/$n.$b.txt" 2>&1; rc=$? ;;
      ccompile) "$FID" ccompile "$f" -o "$OUT/$n.c.exe" > "$OUT/$n.cc.log" 2>&1 || { echo "FAIL $n $b: did not build"; fail=$((fail+1)); continue; }
                "$OUT/$n.c.exe" > "$OUT/$n.$b.txt" 2>&1; rc=$? ;;
      emit) "$FID" emit "$f" -o "$OUT/$n.e.exe" > "$OUT/$n.emit.log" 2>&1 || { echo "FAIL $n $b: did not build"; fail=$((fail+1)); continue; }
            "$OUT/$n.e.exe" > "$OUT/$n.$b.txt" 2>&1; rc=$? ;;
    esac
    if [ "$rc" != 0 ] && grep -qF -- "$msg" "$OUT/$n.$b.txt" && grep -qF -- "$fix" "$OUT/$n.$b.txt"; then
      pass=$((pass+1))
    else
      echo "FAIL $n $b (rc $rc): want '$msg' and '$fix', got: $(grep -v '^\[' "$OUT/$n.$b.txt" | head -3 | tr '\n' ' ' | cut -c1-200)"
      fail=$((fail+1))
    fi
  done
done
echo "errors-check: $pass passed, $fail failed"
[ $fail = 0 ]

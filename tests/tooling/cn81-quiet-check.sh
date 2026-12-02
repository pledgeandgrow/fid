#!/usr/bin/env bash
# cn81-quiet-check.sh — CN81: `fid run` prints the program's output only,
# `-v` restores the build log, and `--time` prints the requested table.
# The source check also pins the test harness change: expected-error text
# is compared without filtering [build]/[prof]/[time] lines away.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${FID:-release/fid.exe}"
OUT="${OUT:-$(mktemp -d 2>/dev/null || echo build/cn81-quiet-check)}"
mkdir -p "$OUT"
bad=0
fail() { echo "FAIL  $1"; bad=$((bad + 1)); }
ok() { echo "ok    $1"; }

[ -x "$FID" ] || { echo "cn81-quiet-check: no compiler at $FID (set FID)"; exit 2; }

# 1. Quiet by default: stdout is the program's; stderr is empty.
if "$FID" run tests/bootstrap/hello.fd > "$OUT/quiet.out" 2> "$OUT/quiet.err"; then
  grep -qF "Hello, Fides!50y is big" "$OUT/quiet.out" || fail "quiet run did not print the program output"
  if [ -s "$OUT/quiet.err" ]; then
    fail "quiet run wrote stderr: $(head -1 "$OUT/quiet.err")"
  else
    ok "fid run is quiet"
  fi
else
  fail "fid run tests/bootstrap/hello.fd exited nonzero"
fi

# 2. -v after the file restores the build/progress log.
if "$FID" run tests/bootstrap/hello.fd -v > "$OUT/verbose.out" 2> "$OUT/verbose.err"; then
  if grep -q '^\[build\]' "$OUT/verbose.err" && grep -q '^\[prof\]' "$OUT/verbose.err"; then
    ok "-v restores [build] and [prof]"
  else
    fail "-v did not restore the build log"
  fi
else
  fail "fid run -v exited nonzero"
fi

# 3. --time is explicit output: its rows appear even without -v.
if "$FID" run tests/bootstrap/hello.fd --time > "$OUT/time.out" 2> "$OUT/time.err"; then
  if grep -q '^\[time\]' "$OUT/time.err"; then
    ok "--time prints [time] rows without build noise"
    if grep -q '^\[build\]' "$OUT/time.err"; then
      fail "--time also printed unsolicited [build] noise"
    fi
  else
    fail "--time printed no [time] rows (needs a compiler built after the CN81 time-report fix)"
  fi
else
  fail "fid run --time exited nonzero"
fi

# 4. The harness no longer drops progress lines while matching expect-error.
if grep -A3 'fn test_expect_missing' compiler/main.fd | grep -q 'str_split(log'; then
  fail "compiler/main.fd still filters build-log lines in test_expect_missing"
else
  ok "test harness does not de-filter output"
fi
if grep -q '!\^\[(build|prof|time)\]' scripts/tier1.sh 2>/dev/null; then
  fail "scripts/tier1.sh still filters progress lines"
else
  ok "tier1 harness does not de-filter output"
fi

if [ "$bad" -gt 0 ]; then
  echo "cn81-quiet-check: $bad failure(s) ($OUT)"
  exit 1
fi
echo "cn81-quiet-check: ok ($OUT)"

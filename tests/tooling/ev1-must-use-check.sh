#!/usr/bin/env bash
# EV1: the warnings of tests/bootstrap/test_ev1_must_use.fd. `fid check`
# reports the dropped Result of parse_num and the dropped @must_use value of
# answer (one each, on the lines that drop them); not the call of side()
# (an i64, no mark), not the `val _ = ...` lines, nothing from the standard
# library; and `fid run` still prints the program's output.
# Usage: bash tests/tooling/ev1-must-use-check.sh [fid]
set -u
FID="${1:-${FID:-release/fid.exe}}"
T=tests/bootstrap/test_ev1_must_use.fd
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }
err=$("$FID" check "$T" 2>&1 >/dev/null)
n_res=$(printf '%s\n' "$err" | grep -c "the Result of 'parse_num' is ignored")
n_mu=$(printf '%s\n' "$err" | grep -c "the value of 'answer' (marked @must_use) is ignored")
n_all=$(printf '%s\n' "$err" | grep -c " is ignored$")
[ "$n_res" = 1 ] && ok "one warning for the dropped Result" || bad "dropped Result: $n_res warnings, want 1"
[ "$n_mu" = 1 ] && ok "one warning for the dropped @must_use value" || bad "dropped @must_use value: $n_mu warnings, want 1"
[ "$n_all" = 2 ] && ok "no other ignored-value warnings (side(), val _ = ..., stdlib)" || bad "$n_all ignored-value warnings in all, want 2"
printf '%s\n' "$err" | grep -q "Warning (line 28, in 'main'): the Result of 'parse_num'" && ok "the warning names line 28 and main" || bad "the Result warning has no 'line 28, in main'"
out=$("$FID" run "$T" 2>/dev/null | tr -d '\r')
[ "$out" = "$(printf '42\n7\ndone')" ] && ok "fid run prints the program's output" || bad "fid run printed: $out"
if [ $fail = 0 ]; then echo "ev1-must-use-check: ok"; else echo "ev1-must-use-check: FAILED"; exit 1; fi

#!/usr/bin/env bash
# FC47: every global of the type checker (`var g_tc_…`, `var g_cn75_…` in
# compiler/typechecker.fd) is emptied by tc_globals_reset, which
# TypeChecker::new calls at the start of each check, or is named in its doc
# comment as left on purpose (an environment switch read once, a table, what
# the driver records before the checker exists, a set a verifier makes
# afresh). A new global in neither fails this check.
# Usage: bash tests/tooling/fc47-tc-globals-check.sh
set -u
cd "$(dirname "$0")/../.." || exit 1
F=compiler/typechecker.fd

# the doc comment and the body of tc_globals_reset
BLOCK=$(awk '/^\/\/\/ FC47: the type checker.s global state/{on=1} on{print} on && /^}/{exit}' "$F")
if [ -z "$BLOCK" ]; then
  echo "FAIL: tc_globals_reset not found in $F"
  exit 1
fi
if ! grep -qE '^\s*tc_globals_reset\(\);' "$F"; then
  echo "FAIL: tc_globals_reset is not called"
  exit 1
fi

fail=0
n=0
for g in $(grep -oE '^(pub )?var (g_tc_[a-z0-9_]*|g_cn75_[a-z0-9_]*)' "$F" | awk '{print $NF}'); do
  n=$((n + 1))
  if printf '%s\n' "$BLOCK" | grep -qE "\b$g\b"; then
    continue
  fi
  # a family named in the comment as g_tc_req_* and so on
  ok=0
  for fam in $(printf '%s\n' "$BLOCK" | grep -oE 'g_[a-z0-9_]*_\*' | sed 's/\*$//'); do
    case "$g" in "$fam"*) ok=1 ;; esac
  done
  if [ "$ok" = 0 ]; then
    echo "FAIL $g: neither reset nor named as left in tc_globals_reset ($F)"
    fail=1
  fi
done
if [ "$fail" = 0 ]; then
  echo "ok   $n type checker globals: each reset per check or left on purpose"
  echo "PASS"
else
  echo "FAILED"
fi
exit "$fail"

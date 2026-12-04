#!/bin/bash
# CN83: docs/reference/reference.md is checked against the compiler. Every
# rule of sections 1 to 13 that names a function or an error code names one
# that exists (a `fn` of compiler/ or stdlib/, an impl method, a builtin the
# compiler knows; an error code compiler/*.fd gives), and a conformance test
# tests/conformance/sN_M_*.fd covers the rule. Exceptions, one per line with
# a reason: scripts/verify/reference-check-allow.txt. The work is done by
# scripts/verify/reference_check.py (--list prints each rule and its test).
set -u
cd "$(dirname "$0")/.." || exit 1
PY=""
for py in python3 python; do
  if command -v "$py" > /dev/null 2>&1; then PY="$py"; break; fi
done
[ -n "$PY" ] || { echo "reference-check: python3 not found" >&2; exit 2; }
exec "$PY" scripts/verify/reference_check.py "$@"

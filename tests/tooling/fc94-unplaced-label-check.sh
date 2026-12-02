#!/usr/bin/env bash
# FC94 (known-bugs 2g.114): pe_ir (the default Windows `emit`) fails a build
# whose code jumps to or calls a label no code was placed at, with exit 1 and
# an internal compiler error naming the function the reference is in; it
# used to print "[PE] WARNING: unresolved label N" and leave rel32 = 0.
# FID_PE_TEST_UNPLACED=1 makes pe_ir add one such jump. Also: a program
# naming pert_leak_malloc / pert_leak_free in a string (which compiles them
# in; the cause of 2g.114) builds with no error and runs.
# Usage: bash tests/tooling/fc94-unplaced-label-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-${FID:-release/fid.exe}}"
export FID_HOME="${FID_HOME:-$(cygpath -m "$(pwd)" 2>/dev/null || pwd)}"
W="${TMPDIR:-/tmp}/fc94.$$"
mkdir -p "$W"
fail=0
T=tests/bootstrap/test_fc94_named_leak_fns.fd

out=$(FID_PE_TEST_UNPLACED=1 "$FID" emit "$T" -o "$W/bad.exe" 2>&1)
st=$?
if [ "$st" -eq 1 ]; then echo "ok   an unplaced label fails emit with exit 1"; else echo "FAIL an unplaced label: exit $st"; fail=1; fi
if printf '%s\n' "$out" | grep -q "internal compiler error: a jump or call in .* goes to label .*which no code was placed at"; then
  echo "ok   the error names the function and the label"
else
  echo "FAIL the error: $(printf '%s\n' "$out" | tail -3)"; fail=1
fi

out=$("$FID" emit "$T" -o "$W/good.exe" 2>&1)
st=$?
if [ "$st" -eq 0 ] && ! printf '%s\n' "$out" | grep -qi "unresolved label\|no code was placed"; then
  echo "ok   naming pert_leak_malloc / pert_leak_free builds clean"
else
  echo "FAIL naming the leak functions: exit $st: $(printf '%s\n' "$out" | tail -3)"; fail=1
fi
if [ "$("$W/good.exe" 2>&1 | tr -d '\r')" = "$(printf 'pert_leak_malloc pert_leak_free\n42')" ]; then
  echo "ok   it runs"
else
  echo "FAIL it runs: $("$W/good.exe" 2>&1 | head -3)"; fail=1
fi

rm -rf "$W"
if [ "$fail" -eq 0 ]; then echo "fc94-unplaced-label-check: PASS"; else echo "fc94-unplaced-label-check: FAIL"; fi
exit "$fail"

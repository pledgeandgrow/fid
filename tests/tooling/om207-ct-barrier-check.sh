#!/bin/bash
# OM207: source, residual-IR and native-machine constant-time barriers.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${FID:-release/fid.exe}"
OUT="${OUT:-build/om207-check}"
mkdir -p "$OUT"
bad=0
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; bad=$((bad + 1)); }
unit() {
  if "$FID" run "$1" > "$OUT/$2.log" 2>&1; then pass "$2"; else fail "$2"; fi
}
unit tests/tooling/om207_transform_barrier_unit.fd transform-policy
unit tests/tooling/om207_residual_ct_unit.fd residual-ir

for f in tests/bootstrap/test_constant_time_index_fail.fd \
         tests/conformance/s11_constant_time_branch_rejected.fd \
         tests/conformance/s11_constant_time_division_rejected.fd; do
  n=$(basename "$f" .fd)
  if "$FID" run "$f" > "$OUT/$n.log" 2>&1; then
    fail "$n unexpectedly accepted"
  elif grep -q 'E098.*constant_time' "$OUT/$n.log"; then
    pass "$n source rejection"
  else
    fail "$n source diagnostic"
  fi
done

if EMIT_FLAGS="--target x86_64-windows" bash scripts/pe-ct-check.sh "$FID" > "$OUT/pe-ct.log" 2>&1; then
  pass "pe_ir native inspection"
else
  fail "pe_ir native inspection"
fi

expected() {
  sed -n '/^\/\/ Expected output:/,/^[^\/]/p' "$1" | sed -n 's|^// ||p' | grep -v '^Expected output:'
}
positive() {
  local f="$1" n="$2"
  if ! FID_VERIFY=1 "$FID" emit "$f" --nat --target x86_64-windows -o "$OUT/$n.exe" > "$OUT/$n.log" 2>&1; then
    fail "$n --nat build"
  elif "$OUT/$n.exe" > "$OUT/$n.out" 2>&1 && diff -q --strip-trailing-cr <(expected "$f") "$OUT/$n.out" > /dev/null; then
    pass "$n --nat execution"
  else
    fail "$n --nat output"
  fi
}
positive tests/bootstrap/test_windows_ct_public_loops.fd public-loops
positive scripts/pe-ct/ct_indirect_call.fd devirtualized

n=ct-outparam-negative
if "$FID" emit scripts/pe-ct/ct_outparam_branch.fd --nat --target x86_64-windows -o "$OUT/$n.exe" > "$OUT/$n.log" 2>&1; then
  fail "$n unexpectedly accepted"
elif grep -q '@constant_time violated.*conditional branch on secret data' "$OUT/$n.log"; then
  pass "$n --nat rejection"
else
  fail "$n --nat diagnostic"
fi

echo "om207 constant-time barriers: $bad failed"
exit "$bad"

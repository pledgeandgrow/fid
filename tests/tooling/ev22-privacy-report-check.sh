#!/usr/bin/env bash
# EV22: `fid privacy-report` writes the data map of a program from its
# @sensitive declarations, as a GDPR Article 30 record.
#   1. tests/tooling/ev22_shop.fd: the categories (Customer.email,
#      Customer.address, the parameters of the releases), the three flows
#      (network through for_mail, logs through masked, files through
#      privacy::release) with the function, the line and the release, the
#      recipients; the export to a file is undeclared, so the status is 1
#   2. tests/tooling/ev22_shop_declared.fd: every flow declared, status 0
#   3. -o writes the record to a file
#   4. a flow to a destination its release does not declare fails the
#      build (tests/bootstrap/test_ev22_undeclared_destination_fail.fd)
# Usage: bash tests/tooling/ev22-privacy-report-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-${FID:-release/fid.exe}}"
export FID_HOME="${FID_HOME:-$(cygpath -m "$(pwd)" 2>/dev/null || pwd)}"
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }
has() { printf '%s\n' "$out" | grep -qF -- "$1" && ok "$2" || { bad "$2 (no: $1)"; printf '%s\n' "$out" | sed 's/^/    | /'; }; }

out=$("$FID" privacy-report tests/tooling/ev22_shop.fd 2>&1 | tr -d '\r' | grep -v '^\['); st=$?
st=$("$FID" privacy-report tests/tooling/ev22_shop.fd > /dev/null 2>&1; echo $?)
has "Record of processing activities (GDPR Article 30) for tests/tooling/ev22_shop.fd" "the record names the program"
has "sensitive  field      Customer.email" "category: Customer.email"
has "sensitive  field      Customer.address" "category: Customer.address"
has "sensitive  parameter  for_mail(email)" "category: the parameter of a release"
has "network    in 'send_welcome' (line 34): 'net_send_bytes', released by 'for_mail' -- declared" "flow: the email to the network, declared"
has "logs       in 'log_signup' (line 39): output 'println', released by 'masked' -- declared" "flow: the masked email to the logs, declared"
has "files      in 'export' (line 43): output 'p_file_write', released by 'release' -- undeclared" "flow: the address to a file through privacy::release, undeclared"
has "Recipients (destination categories): network, logs, files" "the recipients"
has "1 flow(s) go to a destination no release declares" "the undeclared flow is counted"
[ "$st" = 1 ] && ok "status 1 with an undeclared destination" || bad "status $st with an undeclared destination"

out=$("$FID" privacy-report tests/tooling/ev22_shop_declared.fd 2>&1 | tr -d '\r' | grep -v '^\['); st=$?
st=$("$FID" privacy-report tests/tooling/ev22_shop_declared.fd > /dev/null 2>&1; echo $?)
has "files      in 'main' (line 27): output 'p_file_write', released by 'for_export' -- declared" "declared: the export file"
[ "$st" = 0 ] && ok "status 0 when every destination is declared" || bad "status $st when every destination is declared"

T="${TMPDIR:-/tmp}/ev22-record.$$.txt"
"$FID" privacy-report tests/tooling/ev22_shop_declared.fd -o "$T" > /dev/null 2>&1
# the file holds the record stdout printed for the same program: its count of
# categories is the report's, not a constant of this check
cats=$(printf '%s\n' "$out" | grep -o 'Categories of personal data ([0-9]*):' | head -n 1)
if [ -n "$cats" ] && grep -q -F "$cats" "$T" 2>/dev/null; then
    ok "-o writes the record"
else
    bad "-o: $(cat "$T" 2>/dev/null)"
fi
rm -f "$T"

out=$("$FID" check tests/bootstrap/test_ev22_undeclared_destination_fail.fd 2>&1 | tr -d '\r')
has "personal data released by 'for_mail' for network reaches output 'println' (logs)" "an undeclared destination fails the build"

if [ $fail = 0 ]; then echo "ev22-privacy-report-check: ok"; else echo "ev22-privacy-report-check: FAILED"; exit 1; fi

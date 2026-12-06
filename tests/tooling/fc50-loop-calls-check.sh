#!/usr/bin/env bash
# FC50: ownership temporaries and pure calls do not shorten a counted Vec;
# a call that removes an element does, so its bounds check must remain.
#   FID=build/<new>/fid.exe bash tests/tooling/fc50-loop-calls-check.sh
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${FID:-release/fid.exe}"
OUT="${OUT:-build/fc50-check}"
mkdir -p "$OUT"
bad=0

"$FID" explain tests/bootstrap/test_fc50_loop_calls.fd --fn sum_with_temporary > "$OUT/safe.txt" 2> "$OUT/safe.err"
if grep -q 'removed bounds check .* counted loop' "$OUT/safe.txt" && ! grep -q 'kept bounds check' "$OUT/safe.txt"; then
    echo "ok   string clone/length and a pure call keep the counted-loop proof"
else
    echo "FAIL safe loop did not lose its bounds check (see $OUT/safe.txt)"
    bad=$((bad + 1))
fi

"$FID" explain tests/bootstrap/test_fc50_loop_mutating.fd --fn sum_while_removing > "$OUT/mutating.txt" 2> "$OUT/mutating.err"
if grep -q 'kept bounds check' "$OUT/mutating.txt"; then
    echo "ok   Vec_remove keeps the negative loop's bounds check"
else
    echo "FAIL mutating loop lost its bounds check (see $OUT/mutating.txt)"
    bad=$((bad + 1))
fi
exit "$bad"

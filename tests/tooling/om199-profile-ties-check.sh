#!/usr/bin/env bash
# OM199: equal-count profile records are deterministic even when first-call
# order changes. This fails when pgo_write keeps its input order for ties.
#   FID=release/fid.exe bash tests/tooling/om199-profile-ties-check.sh
set -u
FID=${FID:-release/fid.exe}
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
T=tests/bootstrap/test_om199_profile_ties.fd
fail=0

"$FID" run "$T" --profile "$TMP/forward.prof" > "$TMP/forward.out" 2> "$TMP/forward.err"
rc1=$?
OM199_REVERSE=1 "$FID" run "$T" --profile "$TMP/reverse.prof" > "$TMP/reverse.out" 2> "$TMP/reverse.err"
rc2=$?
if [ "$rc1" -eq 0 ] && [ "$rc2" -eq 0 ] && [ "$(tr -d '\r' < "$TMP/forward.out")" = 3 ] && [ "$(tr -d '\r' < "$TMP/reverse.out")" = 3 ]; then
    echo "ok   both profiled runs preserve program output"
else
    echo "FAIL profiled runs failed or changed output ($rc1, $rc2)"
    fail=1
fi
if [ -f "$TMP/forward.prof" ] && [ -f "$TMP/reverse.prof" ]; then
    # The branches legitimately give different block counts and runtime
    # callers. Compare the tied user-function records themselves: their counts
    # and order must not depend on which branch called them first.
    grep -E '^[0-9]+ (alpha|beta)$' "$TMP/forward.prof" > "$TMP/forward.ties"
    grep -E '^[0-9]+ (alpha|beta)$' "$TMP/reverse.prof" > "$TMP/reverse.ties"
    if cmp -s "$TMP/forward.ties" "$TMP/reverse.ties"; then
        echo "ok   tied profile records are byte-identical"
    else
        echo "FAIL first-call order changed the tied profile records"
        diff -u "$TMP/forward.ties" "$TMP/reverse.ties"
        fail=1
    fi
    if grep -q '^1 alpha$' "$TMP/forward.prof" && grep -q '^1 beta$' "$TMP/forward.prof"; then
        echo "ok   the profile contains the tied calls"
    else
        echo "FAIL the tied calls are absent from the profile"
        fail=1
    fi
else
    echo "FAIL a profile file was not written"
    fail=1
fi
if [ "$fail" -ne 0 ]; then
    cat "$TMP/forward.err" "$TMP/reverse.err"
fi
exit "$fail"

#!/usr/bin/env bash
# CN6: compare the provenance lines of a development binary and a release
# binary. The expensive part (building the compiler each way) is done by
# build-selfhost.sh/bootstrap.sh; this check is the end-to-end assertion on
# the two resulting binaries.
#
#   tests/tooling/version-lines-check.sh <dev-fid> <release-fid> <release-version>
set -u
cd "$(dirname "$0")/../.." || exit 1
DEV="${1:-}"
REL="${2:-}"
VER="${3:-}"
[ -n "$DEV" ] && [ -n "$REL" ] && [ -n "$VER" ] || {
  echo "usage: tests/tooling/version-lines-check.sh <dev-fid> <release-fid> <release-version>" >&2
  exit 2
}
bad=0
fail() { echo "FAIL  $1"; bad=$((bad + 1)); }
ok() { echo "ok    $1"; }

dv="$("$DEV" version 2>/dev/null || true)"
rv="$("$REL" version 2>/dev/null || true)"
printf '%s\n' "$dv" | head -1 | grep -q '^fid 1\.0\.0+dev ' || fail "dev first line: $(printf '%s\n' "$dv" | head -1)"
printf '%s\n' "$dv" | grep -q '^commit: [0-9a-f]\{12\}\(+changes\)\?$' || fail "dev has no commit line"
printf '%s\n' "$dv" | grep -q '^built: 20[0-9][0-9]-[0-9][0-9]-[0-9][0-9]$' || fail "dev has no build-date line"
printf '%s\n' "$rv" | head -1 | grep -q "^fid $VER " || fail "release first line: $(printf '%s\n' "$rv" | head -1)"
printf '%s\n' "$rv" | grep -q '^commit: [0-9a-f]\{12\}\(+changes\)\?$' || fail "release has no commit line"
if [ "$bad" -eq 0 ]; then
  ok "dev and release version provenance lines differ as required"
  echo "version-lines-check: ok"
else
  echo "version-lines-check: $bad failure(s)"
fi
exit "$bad"

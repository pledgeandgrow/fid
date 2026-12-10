#!/bin/bash
# build-info-check.sh — CN6: the version mechanism round-trips.
# scripts/build-info.sh writes version/commit/date/source into
# compiler/build_info.fd and --reset empties them, so:
#   a release build's first `fid version` line is "fid <version> …"
#   a development build's is "fid <base>+dev …" with the commit line after it.
# The two lines a binary prints are compile-time constants of
# compiler/build_info.fd (main.fd cmd_version), so the round-trip of the
# file plus release.yml's release-gate.sh comparison are the test of both.
#
#   bash tests/tooling/build-info-check.sh
#
# WARNING: rewrites compiler/build_info.fd for a moment (restored by trap,
# byte for byte). Do not run it while a compile of the compiler is reading
# the tree.
set -u
cd "$(dirname "$0")/../.." || exit 1
F=compiler/build_info.fd
[ -f "$F" ] || { echo "build-info-check: no $F"; exit 1; }

tmp="$(mktemp)"
cp "$F" "$tmp"
restore() {
  cp "$tmp" "$F"
  rm -f "$tmp"
  # never leave the stamp behind either way
  bash scripts/build-info.sh --reset >/dev/null 2>&1 || true
}
trap restore EXIT

bad=0
fail() { echo "build-info-check: $1"; bad=$((bad + 1)); }

# 1. The stamp: all four values go in. FIDES_VERSION pins the version so the
#    test does not depend on tags.
FIDES_VERSION="9.9.9-test" bash scripts/build-info.sh >/dev/null || fail "build-info.sh exited $?"
grep -q 'return "9.9.9-test";' "$F" || fail "fid_build_release does not hold the version"
grep -qE 'return "[0-9a-f]{12}(\+changes)?";' "$F" || fail "fid_build_commit does not hold a short commit"
grep -qE 'return "20[0-9][0-9]-[0-9][0-9]-[0-9][0-9]";' "$F" || fail "fid_build_date does not hold a UTC date"
grep -q 'return "src-[0-9a-f]\{16\}";' "$F" || fail "fid_build_source does not hold src-<hash>"

# 1b. FIDES_DEV=1 is a development build even on a tagged commit: no release
#     version is stamped unless FIDES_VERSION was explicitly supplied.
bash scripts/build-info.sh --reset >/dev/null
FIDES_DEV=1 bash scripts/build-info.sh >/dev/null || fail "FIDES_DEV=1 build-info.sh exited $?"
awk '/^pub fn fid_build_release/{getline; if ($0 ~ /return "";/ ) ok=1} END{exit !ok}' "$F" || fail "FIDES_DEV=1 still stamps an implicit release version"
bash scripts/build-info.sh --reset >/dev/null
FIDES_DEV=1 FIDES_VERSION=9.9.9-test bash scripts/build-info.sh >/dev/null || fail "explicit FIDES_VERSION with FIDES_DEV exited $?"
grep -q 'return "9.9.9-test";' "$F" || fail "explicit FIDES_VERSION does not win under FIDES_DEV"

# 2. +changes exactly when the tree is dirty: with these build_info values
#    written (themselves a change) the commit carries the suffix; reset
#    first, then a clean tree (of the checkout the test runs in) does not —
#    when the tree is clean at all.
bash scripts/build-info.sh --reset >/dev/null
if git diff --quiet 2>/dev/null; then
  bash scripts/build-info.sh >/dev/null
  commit_line="$(awk '/^pub fn fid_build_commit/{getline; print}' "$F")"
  case "$commit_line" in
    *+changes*) fail "clean tree, commit still carries +changes: $commit_line" ;;
  esac
  bash scripts/build-info.sh --reset >/dev/null
fi

# 3. The reset: every stamp empty again, base intact.
bash scripts/build-info.sh >/dev/null
bash scripts/build-info.sh --reset >/dev/null
awk '/^pub fn fid_build_release/{getline; if ($0 ~ /return "";/ ) ok=1} END{exit !ok}' "$F" || fail "fid_build_release not empty after --reset"
awk '/^pub fn fid_build_commit/{getline; if ($0 ~ /return "";/ ) ok=1} END{exit !ok}' "$F" || fail "fid_build_commit not empty after --reset"
awk '/^pub fn fid_build_source/{getline; if ($0 ~ /return "";/ ) ok=1} END{exit !ok}' "$F" || fail "fid_build_source not empty after --reset"
base=$(awk '/^pub fn fid_version_base\(\)/ { getline; print; exit }' "$F" | sed -n 's/.*return "\(.*\)";.*/\1/p')
[ -n "$base" ] || fail "fid_version_base is empty after --reset"
grep -qF "return \"$base\";" "$F" || fail "fid_version_base is not preserved after --reset"
cmp -s "$F" "$tmp" || echo "build-info-check: note: the file differs from its start state (the trap restores it)"

if [ "$bad" -gt 0 ]; then
  echo "build-info-check: $bad failure(s)"
  exit 1
fi
echo "build-info-check: ok"
exit 0

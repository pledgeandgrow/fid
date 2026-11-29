#!/bin/bash
# release-gate.sh — CN5: a release publishes only what its artifacts show.
# Run by .github/workflows/release.yml before anything is packed or
# published; runnable by hand on the dev machine.
#
#   scripts/release-gate.sh <version> [--fid <binary>] [--tag <git-tag>]
#
# Refuses (exit 1) when:
#   1. a release document or the generated release notes hold a placeholder
#      token (@@WORD@@ — the @@FIXBYTES@@ / @@VERSIONLINE@@ of the v0.8.7
#      documents, filled in by hand before this gate existed);
#   2. --fid is given and the binary's first `fid version` line is not
#      "fid <version> " (CN6 reads the same line);
#   3. --tag is given a real v-tag and README.md does not link the release
#      of that tag.
set -u
cd "$(dirname "$0")/.." || exit 1

version="${1:-}"
[ -n "$version" ] || { echo "release-gate: usage: release-gate.sh <version> [--fid x] [--tag t]"; exit 2; }
shift || true
fid=""
tag=""
while [ $# -gt 0 ]; do
  case "$1" in
    --fid) fid="${2:-}"; shift 2 ;;
    --tag) tag="${2:-}"; shift 2 ;;
    *) echo "release-gate: unknown argument $1"; exit 2 ;;
  esac
done

bad=0
fail() { echo "release-gate: $1"; bad=$((bad + 1)); }

# 1. Placeholder tokens in the documents a release's claims live in, and in
#    the notes it would publish. @@VERSIONLINE@@ itself is a word boundary
#    pattern: any @@UPPER@@ token.
docs="README.md INDEX.md AGENTS.md docs/reference/changelog.md docs/reference/status.md docs/reference/selfhost.md docs/reference/quickstart.md docs/reference/releasing.md"
for f in $docs; do
  [ -f "$f" ] || continue
  hit="$(grep -oE '@@[A-Z][A-Z0-9_]*@@' "$f" | sort -u | tr '\n' ' ')"
  [ -z "$hit" ] || fail "$f holds placeholder token(s): $hit"
done
notes="$(python3 scripts/release-notes.py 2>/dev/null || true)"
if [ -z "$notes" ]; then
  fail "scripts/release-notes.py produced no notes"
else
  hit="$(printf '%s' "$notes" | grep -oE '@@[A-Z][A-Z0-9_]*@@' | sort -u | tr '\n' ' ')"
  [ -z "$hit" ] || fail "the generated release notes hold placeholder token(s): $hit"
fi

# 2. The binary names the release's version on its first line
#    ("fid <version> (self-hosted Fides compiler)", main.fd cmd_version).
if [ -n "$fid" ]; then
  if [ ! -x "$fid" ] && [ ! -f "$fid" ]; then
    fail "no binary at $fid"
  else
    line="$("$fid" version 2>/dev/null | head -n 1)"
    case "$line" in
      "fid $version "*) ;;
      *) fail "$fid names itself '$line', not 'fid $version …'" ;;
    esac
  fi
fi

# 3. For a real v-tag the README's install link is this release
#    (README.md line: releases/tag/<tag>). 0.0.0-ci and manual runs skip it.
case "$tag" in
  v[0-9]*)
    if ! grep -q "releases/tag/$tag" README.md; then
      fail "README.md does not link releases/tag/$tag — its install link is not the release being published"
    fi ;;
esac

if [ "$bad" -gt 0 ]; then
  echo "release-gate: $bad refusal(s)"
  exit 1
fi
echo "release-gate: ok (version $version)"
exit 0

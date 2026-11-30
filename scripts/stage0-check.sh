#!/usr/bin/env bash
# stage0-check.sh — CN2: the stage-0 rule as a gate, not a sentence.
# The pinned stage-0 `fid` runs `check compiler/main.fd` before the
# build asks it to compile the tree: a source line that only the new
# compiler accepts is named here, file and line, instead of surfacing
# as a stage-2 difference (e1115799 reached main that way).
#
# Usage: scripts/stage0-check.sh
#   STAGE0=<exe>   a specific stage-0 binary (default release/stage0/fid*)
#   STAGE0_CHECK=0  skip (the gate is opt-out: builds that pick the
#                   frozen fidesc instead cannot run it — fidesc does
#                   not know this tree's newer words, which is what
#                   stage0-names-check.sh covers)
set -u
cd "$(dirname "$0")/.." || exit 1

if [ "${STAGE0_CHECK:-1}" = 0 ]; then
  echo "stage0-check: skipped (STAGE0_CHECK=0)"
  exit 0
fi

STAGE0="${STAGE0:-}"
if [ -z "$STAGE0" ]; then
  for cand in release/stage0/fid.exe release/stage0/fid; do
    [ -x "$cand" ] && STAGE0="$cand" && break
  done
fi
case "$STAGE0" in
  *fidesc*) echo "stage0-check: fidesc cannot check this tree (names-check covers it); skipped"; exit 0 ;;
esac
if [ -z "$STAGE0" ] || [ ! -x "$STAGE0" ]; then
  echo "stage0-check: no pinned stage-0 fid (release/stage0/fid*); skipped"
  exit 0
fi

if [ -f scripts/stage0.sha256 ]; then
  want=$(sed 's/ .*//' scripts/stage0.sha256 | head -1)
  got=$(sha256sum "$STAGE0" | sed 's/ .*//')
  if [ -n "$want" ] && [ "$want" != "$got" ]; then
    echo "stage0-check: $STAGE0 does not match scripts/stage0.sha256" >&2
    echo "  want $want" >&2
    echo "  got  $got" >&2
    exit 1
  fi
fi

log="${TMPDIR:-/tmp}/stage0-check.$$.log"
echo "stage0-check: $STAGE0 check compiler/main.fd"
if ! "$STAGE0" check compiler/main.fd > "$log" 2>&1; then
  echo "stage0-check: the pinned stage 0 cannot check this tree:" >&2
  grep -m4 -n "error\|Error" "$log" >&2 || tail -8 "$log" >&2
  echo "  (full log: $log)" >&2
  exit 1
fi
echo "stage0-check: ok"

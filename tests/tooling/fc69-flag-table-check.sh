#!/usr/bin/env bash
# FC69: every `--flag` compiler/*.fd reads is in main.fd's fid_known_flags
# table (which `fid ccompile|build|emit|check|dump-c` checks the command
# line against: a near miss stops the command with "did you mean"). A flag
# added without a table entry would be reported as unknown. Static: no fid
# is run.
# Usage: bash tests/tooling/fc69-flag-table-check.sh
set -u
cd "$(dirname "$0")/../.." || exit 1

TABLE=$(awk '/^fn fid_known_flags\(\)/{on=1; next} on && /^}/{on=0} on' compiler/main.fd \
  | grep -oE '"[^"]*"' | tr -d '"' | tr -d '\n')
if [ -z "$TABLE" ]; then
  echo "FAIL: no fid_known_flags table in compiler/main.fd"
  exit 1
fi

READS=$(grep -ohE '"--[a-z0-9][a-z0-9-]*(=[^"]*)?"' compiler/*.fd \
  | tr -d '"' | sed -E 's/=.*$//' | sort -u)

fail=0
n=0
for f in $READS; do
  n=$((n + 1))
  case ",$TABLE" in
    *",$f,"*) ;;
    *) echo "FAIL $f: read in $(grep -lE "\"$f(=[^\"]*)?\"" compiler/*.fd | tr '\n' ' ')but not in fid_known_flags (compiler/main.fd)"; fail=1 ;;
  esac
done
if [ "$fail" -eq 0 ]; then
  echo "ok   $n flags read by compiler/*.fd: each in fid_known_flags"
  echo "PASS"
  exit 0
fi
echo "FAILED"
exit 1

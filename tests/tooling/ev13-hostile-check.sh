#!/usr/bin/env bash
# EV13: hostile byte images, every byte. tests/bootstrap/test_ev13_bytes_image.fd
# built through C and run with EV13_FULL=1 changes every byte of the
# image's body (bit 0 or bit 7, the checksum made right again) and cuts
# the body at every length: no change gives a bad value, every cut is
# refused, and the hand-made hostile images give their messages.
# Usage: bash tests/tooling/ev13-hostile-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-${FID:-release/fid.exe}}"
export FID_HOME="${FID_HOME:-$(cygpath -m "$(pwd)" 2>/dev/null || pwd)}"
W="${TMPDIR:-/tmp}/ev13.$$"
mkdir -p "$W"
fail=0
if ! CC="${CC:-zig cc}" "$FID" ccompile tests/bootstrap/test_ev13_bytes_image.fd -o "$W/t.exe" > "$W/build.log" 2>&1; then
  echo "FAIL the build"; cat "$W/build.log"; rm -rf "$W"; exit 1
fi
out=$(cd "$W" && EV13_FULL=1 ./t.exe | tr -d '\r')
m=$(printf '%s\n' "$out" | sed -n 's/^mutations: \([0-9]*\) tried, \([0-9]*\) bad values$/\1 \2/p')
t=$(printf '%s\n' "$out" | sed -n 's/^truncations: \([0-9]*\) tried, \([0-9]*\) refused$/\1 \2/p')
set -- $m
if [ "${1:-0}" -gt 200 ] && [ "${2:-x}" = 0 ]; then echo "ok   $1 one-byte changes, 0 bad values"; else echo "FAIL mutations: $m"; fail=1; fi
set -- $t
if [ "${1:-0}" -gt 200 ] && [ "$1" = "${2:-x}" ]; then echo "ok   $1 cut bodies, all refused"; else echo "FAIL truncations: $t"; fail=1; fi
n=$(printf '%s\n' "$out" | grep -c '^byte image: ')
[ "$n" = 10 ] && echo "ok   10 hand-made hostile images refused" || { echo "FAIL hand-made images: $n refused"; fail=1; }
rm -rf "$W"
if [ $fail = 0 ]; then echo "ev13-hostile-check: ok"; else echo "ev13-hostile-check: FAILED"; exit 1; fi

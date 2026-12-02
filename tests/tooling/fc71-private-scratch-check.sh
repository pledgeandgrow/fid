#!/usr/bin/env bash
# FC71: the driver's scratch files are private: `fid run --leaks` builds in
# a directory of its own under the temp directory (it was
# _fides_memcheck_tmp in the working directory, shared by every run there),
# removes it with the build's .c and stamp files, and passes the program
# its arguments (`--leaks -- a b` gives `a b`; they were dropped). Two runs
# at once in one directory both pass, and nothing is left in it.
# Usage: bash tests/tooling/fc71-private-scratch-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
FID="${1:-${FID:-release/fid.exe}}"
case "$FID" in /*|?:*) ;; *) FID="$ROOT/$FID" ;; esac
export FID_HOME="${FID_HOME:-$(cygpath -m "$ROOT" 2>/dev/null || echo "$ROOT")}"
W="${TMPDIR:-/tmp}/fc71.$$"
mkdir -p "$W/cwd"
cp tests/tooling/fc71_args_main.fd "$W/cwd/main.fd"
fail=0
cd "$W/cwd" || exit 1
"$FID" run main.fd --leaks -- a b > "$W/one.out" 2> "$W/one.err"
rc=$?
if [ "$rc" = 0 ] && tr -d '\r' < "$W/one.out" | grep -qx "args: a b"; then
  echo "ok   --leaks -- a b: the program gets a b"
else
  echo "FAIL --leaks -- a b: rc $rc, output: $(head -c 200 "$W/one.out")"; fail=1
fi
"$FID" run main.fd --leaks -- x > "$W/p1.out" 2>&1 &
p1=$!
"$FID" run main.fd --leaks -- y > "$W/p2.out" 2>&1 &
p2=$!
wait "$p1"; r1=$?
wait "$p2"; r2=$?
if [ "$r1" = 0 ] && [ "$r2" = 0 ] && tr -d '\r' < "$W/p1.out" | grep -qx "args: x" && tr -d '\r' < "$W/p2.out" | grep -qx "args: y"; then
  echo "ok   two runs at once in one directory both pass"
else
  echo "FAIL two runs at once: rc $r1 $r2"; fail=1
fi
# (.fidcache is the compiler's cache, kept on purpose)
left=$(ls -A "$W/cwd" | grep -v -e '^main\.fd$' -e '^\.fidcache$')
if [ -z "$left" ]; then
  echo "ok   nothing is left in the working directory"
else
  echo "FAIL left in the working directory: $left"; fail=1
fi
cd "$ROOT" || exit 1
rm -rf "$W"
exit $fail

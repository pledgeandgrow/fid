#!/usr/bin/env bash
# FC57: the generated C builds with clang's default Windows target (MSVC
# headers: alloca in <malloc.h>, no ssize_t, M_PI only with
# _USE_MATH_DEFINES), and `ccompile` refuses Microsoft cl.exe and clang-cl
# by name (the C is GNU C: __atomic builtins, GNU inline assembly) instead
# of failing inside the C. hello and test_threads are built with CC=clang
# and must print what `fid run` prints. Windows only (elsewhere: skipped).
# Usage: bash tests/tooling/fc57-msvc-clang-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-${FID:-release/fid.exe}}"
export FID_HOME="${FID_HOME:-$(cygpath -m "$(pwd)" 2>/dev/null || pwd)}"
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) ;; *) echo "skip: not a Windows host"; exit 0 ;; esac
W="${TMPDIR:-/tmp}/fc57.$$"
mkdir -p "$W"
fail=0
if clang --version 2>/dev/null | grep -q 'windows-msvc'; then
  for t in hello test_threads; do
    "$FID" dump-c "tests/bootstrap/$t.fd" > "$W/$t.c" 2>/dev/null
    if clang -fsyntax-only -w "$W/$t.c" 2> "$W/$t.err"; then
      echo "ok   $t: the C has no error under clang's MSVC target"
    else
      echo "FAIL $t: clang -fsyntax-only: $(grep -m1 error "$W/$t.err")"; fail=1
    fi
    if CC=clang "$FID" ccompile "tests/bootstrap/$t.fd" -o "$W/$t.exe" > "$W/$t.build" 2>&1; then
      want=$("$FID" run "tests/bootstrap/$t.fd" 2>/dev/null | tr -d '\r')
      got=$("$W/$t.exe" 2>/dev/null | tr -d '\r')
      if [ "$want" = "$got" ]; then echo "ok   $t: CC=clang builds it and it prints what fid run prints"; else echo "FAIL $t: CC=clang output differs"; fail=1; fi
    else
      echo "FAIL $t: CC=clang ccompile failed: $(tail -1 "$W/$t.build")"; fail=1
    fi
  done
else
  echo "skip: no clang with the MSVC target on PATH"
fi
for cc in cl.exe clang-cl; do
  if CC="$cc" "$FID" ccompile tests/bootstrap/hello.fd -o "$W/cl.exe" > "$W/cl.log" 2>&1; then
    echo "FAIL CC=$cc: ccompile accepted it"; fail=1
  elif grep -q "ccompile cannot build with $cc" "$W/cl.log"; then
    echo "ok   CC=$cc: refused with a message naming it"
  else
    echo "FAIL CC=$cc: refused without the message: $(tail -1 "$W/cl.log")"; fail=1
  fi
done
rm -rf "$W"
exit $fail

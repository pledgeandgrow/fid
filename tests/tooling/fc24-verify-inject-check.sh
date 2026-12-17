#!/bin/bash
# fc24-verify-inject-check.sh — compiler-roadmap FC24: under FID_VERIFY=each
# a bad rewrite stops the build right after the pass that made it, and the
# message names that pass. FID_VERIFY_INJECT=<pass> (iropt.fd
# iro_inject_bad) makes the first function a per-function pass leaves
# malformed (its first block lists a value that is no instruction).
#
# Checked, for each pass in PASSES:
#   1. `FID_VERIFY=each fid emit` of a small program builds (no injection):
#      the passes themselves leave the IR well formed
#   2. with FID_VERIFY_INJECT=<pass> the same build exits non-zero, writes
#      no image, and prints "after iropt pass <pass>" and the stop line
#   3. FID_VERIFY_INJECT=<pass> without FID_VERIFY=each changes nothing:
#      the hook is inert outside the check
#
# Usage: tests/tooling/fc24-verify-inject-check.sh
#   FID=<compiler>   default release/fid.exe
#   SRC=<program>    default tests/bootstrap/hello.fd
#   PASSES=<list>    default "midend"
#   OUT=<dir>        default build/fc24-inject
# Exit status: the number of failed checks.
set -u
cd "$(dirname "$0")/../.."

FID=${FID:-release/fid.exe}
SRC=${SRC:-tests/bootstrap/hello.fd}
PASSES=${PASSES:-midend}
OUT=${OUT:-build/fc24-inject}
mkdir -p "$OUT"

if [ ! -x "$FID" ] && [ ! -f "$FID" ]; then
  echo "SKIP: no compiler at $FID (set FID=)"
  exit 0
fi

ext=""
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*) ext=".exe" ;;
esac

fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

# 1. clean build under FID_VERIFY=each
img="$OUT/clean$ext"
rm -f "$img"
if FID_VERIFY=each "$FID" emit "$SRC" -o "$img" > "$OUT/clean.log" 2>&1 && [ -f "$img" ]; then
  ok "FID_VERIFY=each builds $SRC"
else
  bad "FID_VERIFY=each does not build $SRC (see $OUT/clean.log)"
fi

for pass in $PASSES; do
  # 2. the injected rewrite stops the build and names the pass
  img="$OUT/inject-$pass$ext"
  log="$OUT/inject-$pass.log"
  rm -f "$img"
  FID_VERIFY=each FID_VERIFY_INJECT="$pass" "$FID" emit "$SRC" -o "$img" > "$log" 2>&1
  st=$?
  if [ "$st" -eq 0 ]; then
    bad "$pass: the build with an injected bad rewrite exited 0"
  elif [ -f "$img" ]; then
    bad "$pass: the build stopped (exit $st) but wrote $img"
  elif ! grep -qF "after iropt pass $pass" "$log"; then
    bad "$pass: the verifier's message does not name the pass (see $log)"
  elif ! grep -qF "FID_VERIFY=each: stopped after the first pass whose result is malformed" "$log"; then
    bad "$pass: no stop line (see $log)"
  elif ! grep -qF "which is no instruction" "$log"; then
    bad "$pass: the message is not the injected fault (see $log)"
  elif ! grep -qF "invariant values" "$log"; then
    bad "$pass: the message does not name the violated invariant (see $log)"
  else
    ok "$pass: stopped, exit $st, pass and invariant named"
  fi

  # 3. the hook alone does nothing
  img="$OUT/inert-$pass$ext"
  rm -f "$img"
  if FID_VERIFY_INJECT="$pass" "$FID" emit "$SRC" -o "$img" > "$OUT/inert-$pass.log" 2>&1 && [ -f "$img" ]; then
    ok "$pass: FID_VERIFY_INJECT alone builds"
  else
    bad "$pass: FID_VERIFY_INJECT without FID_VERIFY=each broke the build (see $OUT/inert-$pass.log)"
  fi
done

echo "fc24-verify-inject-check: $fails failed"
exit $fails

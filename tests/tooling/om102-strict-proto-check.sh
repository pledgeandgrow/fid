#!/bin/bash
# tests/tooling/om102-strict-proto-check.sh -- optimisation roadmap OM102:
# the generated C of every OM2 corpus program compiles under strict
# prototype checking, on Windows and on Linux targets:
#
#   -Werror=implicit-function-declaration   (hard gate: a call to a
#       function with no declaration is a pruning/reachability bug --
#       the edge that should have kept the symbol is reported)
#   -Wmissing-prototypes                    (enabled as a warning, as the
#       roadmap words it; the count per program is reported)
#
# The C is generated per target (`fid dump-c --target`) so the Windows and
# the Linux runtime surfaces are both checked, and compiled with zig cc
# (which ships both targets' headers on every host, so this one script is
# the check on Windows and on Linux).
#
#   FID=<fid> bash tests/tooling/om102-strict-proto-check.sh [file.fd ...]
#
# Exit 0 when every program compiles with zero implicit-declaration errors.
# On a failure the output names the missing symbol and the edge that should
# have kept it: the generated-C function whose body calls it.
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) X=.exe ;; *) X="" ;; esac
FID="${FID:-release/fid$X}"
case "$FID" in /*|[A-Za-z]:*) ;; *) FID="$ROOT/$FID" ;; esac
export FID_HOME="${FID_HOME:-$(cygpath -m "$ROOT" 2>/dev/null || echo "$ROOT")}"
OUT=build/om102
mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd)
if [ $# -gt 0 ]; then FILES=("$@"); else FILES=(tests/opt/corpus/*.fd); fi

if ! command -v zig > /dev/null 2>&1; then
  echo "om102-strict-proto-check: SKIP (zig not on PATH)"
  exit 0
fi

# The first missing symbol of a failed compile, and the edge that should
# have kept it: every generated-C function whose body calls it (clang
# prints "call to undeclared function 'x'" or "implicit declaration of
# function 'x'" depending on version).
diagnose() {  # $1 = compile log, $2 = generated C
  local sym
  sym=$(sed -n "s/.*call to undeclared function '\([^']*\)'.*/\1/p;s/.*implicit declaration of function '\([^']*\)'.*/\1/p" "$1" | head -1)
  [ -z "$sym" ] && sym=$(sed -n "s/.*implicit use of '\([^']*\)'.*/\1/p" "$1" | head -1)
  if [ -z "$sym" ]; then
    echo "    first error: $(grep -m1 'error:' "$1" | cut -c1-160)"
    return
  fi
  echo "    missing symbol: $sym"
  # the edge: the innermost generated function whose body mentions it.
  # Generated user/stdlib/runtime functions start at column 1 with a
  # return type; walk backwards from each call site to the nearest one.
  grep -n "$sym" "$2" | head -4 | while IFS=: read -r ln rest; do
    case "$rest" in *" $sym("*) ;; *) continue ;; esac
    fn=$(awk -v at="$ln" 'NR <= at && /^[A-Za-z_][A-Za-z_0-9 *\t]*\t?[A-Za-z_][A-Za-z_0-9]*\(/ && $0 !~ /^int64_t fid_main/ { def=$0; defline=NR } NR == at { if (def) print defline ":" def; exit }' "$2" | head -1 | cut -c1-140)
    if [ -n "$fn" ]; then
      echo "    edge that should have kept it: call at line $ln inside: $fn"
    else
      echo "    edge that should have kept it: call at line $ln (enclosing definition not found)"
    fi
    break
  done
}

bad=0
total=0
for f in "${FILES[@]}"; do
  b=$(basename "$f" .fd)
  for tgt in x86_64-windows x86_64-linux; do
    os=${tgt##*-}
    ztgt=x86_64-windows-gnu; [ "$os" = linux ] && ztgt=x86_64-linux-musl
    c="$OUT/$b-$os.c"
    if ! "$FID" dump-c "$ROOT/$f" --target "$tgt" > "$c" 2> "$c.gen.log"; then
      echo "FAIL $b ($os): fid dump-c failed: $(grep -a -m1 -i 'error' "$c.gen.log" | cut -c1-140)"
      bad=$((bad + 1)); continue
    fi
    total=$((total + 1))
    if zig cc -target "$ztgt" -c "$c" -o "$OUT/$b-$os.o" \
        -Werror=implicit-function-declaration -Wmissing-prototypes \
        > "$c.cc.log" 2>&1; then
      nproto=$(grep -c "no previous prototype" "$c.cc.log" || true)
      echo "ok   $b ($os): no implicit declarations (missing-prototype warnings: $nproto)"
    else
      echo "FAIL $b ($os): strict prototype compile failed"
      diagnose "$c.cc.log" "$c"
      bad=$((bad + 1))
    fi
  done
done
if [ "$bad" != 0 ]; then
  echo "om102-strict-proto-check: FAIL ($bad of $total target compiles)"
  exit 1
fi
echo "om102-strict-proto-check: PASS ($total target compiles)"

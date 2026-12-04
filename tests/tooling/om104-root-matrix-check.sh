#!/bin/bash
# tests/tooling/om104-root-matrix-check.sh -- optimisation roadmap OM104:
# the root modes of the C backend's keep set have a test matrix. Every row
# has a positive symbol assertion (the root survives) and a negative one
# (the dead private function is pruned):
#
#   export_exe  @export in an executable (fid dump-c)
#   interrupt   an @interrupt entry (fid dump-c)
#   nomain      a module with no main (fid dump-c): every user function
#               stays (nothing is an entry point), and no spurious C main
#               is fabricated
#   lib         fid ccompile --lib: the exports and their live private
#               helpers stay, dead private code is pruned
#   object      object-like output (zig cc -c of the generated C): the
#               exported root is a symbol of the object, the dead function
#               is not
#
#   FID=<fid> bash tests/tooling/om104-root-matrix-check.sh
#
# Exit 0 when every assertion of every row holds.
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) X=.exe ;; *) X="" ;; esac
FID="${FID:-release/fid$X}"
case "$FID" in /*|[A-Za-z]:*) ;; *) FID="$ROOT/$FID" ;; esac
export FID_HOME="${FID_HOME:-$(cygpath -m "$ROOT" 2>/dev/null || echo "$ROOT")}"
OUT=build/om104
mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd)

bad=0

# row <name> <positive absent?...> -- use have/havenot helpers on a text file
has() {  # file symbol row-label polarity
  if grep -q "$2" "$1"; then
    [ "$3" = pos ] || { echo "FAIL $4: $2 present, expected pruned"; bad=$((bad + 1)); return; }
    echo "ok   $4: $2 present"
  else
    [ "$3" = neg ] || { echo "FAIL $4: $2 missing, expected rooted"; bad=$((bad + 1)); return; }
    echo "ok   $4: $2 pruned"
  fi
}
check_row_c() {  # row-label c-file pos-symbols... -- negative is zz_om104_dead
  local label=$1 c=$2; shift 2
  local s
  for s in "$@"; do has "$c" "$s" pos "$label"; done
  has "$c" zz_om104_dead neg "$label"
}

dumpc() {  # test -> C in $OUT/$1.c
  local t=$1
  if ! "$FID" dump-c "$ROOT/tests/opt/roots/om104_$t.fd" > "$OUT/$t.c" 2> "$OUT/$t.gen.log"; then
    echo "FAIL $t: fid dump-c failed: $(grep -a -m1 -i error "$OUT/$t.gen.log" | cut -c1-120)"
    bad=$((bad + 1)); return 1
  fi
}

# export_exe: @export in an executable roots the export
if dumpc export_exe; then check_row_c export_exe "$OUT/export_exe.c" exported_api; fi

# interrupt: an @interrupt(N) entry is rooted by its annotation alone
if dumpc interrupt; then check_row_c interrupt "$OUT/interrupt.c" on_irq; fi

# nomain: with no entry point every user function stays; no C main invented
if dumpc nomain; then
  check_row_c nomain "$OUT/nomain.c" nomain_api nomain_other
  if grep -q "^int main(" "$OUT/nomain.c"; then
    echo "FAIL nomain: a C main was fabricated for a module with no main"
    bad=$((bad + 1))
  else
    echo "ok   nomain: no spurious C main"
  fi
fi

# lib: ccompile --lib keeps the exports and live helpers, prunes dead privates
rm -f "$OUT/om104lib.dll" "$OUT/om104lib.dll.c"
if (cd "$OUT" && "$FID" ccompile "$ROOT/tests/opt/roots/om104_lib.fd" --lib -o "$OUT/om104lib.dll") > "$OUT/lib.build.log" 2>&1 && [ -f "$OUT/om104lib.dll.c" ]; then
  check_row_c lib "$OUT/om104lib.dll.c" lib_add lib_greet lib_helper
else
  echo "FAIL lib: ccompile --lib failed or left no generated C: $(grep -a -m1 -i error "$OUT/lib.build.log" | cut -c1-120)"
  bad=$((bad + 1))
fi

# object: zig cc -c of the executable's C; the symbols of the object carry
# the same rooting decision
if [ -f "$OUT/export_exe.c" ] && command -v zig > /dev/null 2>&1; then
  if zig cc -target x86_64-windows-gnu -c "$OUT/export_exe.c" -o "$OUT/export_exe.o" > "$OUT/obj.cc.log" 2>&1; then
    # the assertions read the object's bytes, not its symbol table: user
    # functions are static in the generated C, but a rooted one's name is
    # in the object as trace-table data and a pruned one's is nowhere
    has "$OUT/export_exe.o" exported_api pos object
    has "$OUT/export_exe.o" zz_om104_dead neg object
  else
    echo "FAIL object: zig cc -c of the generated C failed"
    bad=$((bad + 1))
  fi
fi

if [ "$bad" != 0 ]; then
  echo "om104-root-matrix-check: FAIL ($bad assertions)"
  exit 1
fi
echo "om104-root-matrix-check: PASS"

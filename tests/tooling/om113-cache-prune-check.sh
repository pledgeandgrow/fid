#!/usr/bin/env bash
# OM113 (docs/roadmap/optimisation-roadmap.md): incremental and cached C
# builds prune identically. The fixtures in tests/tooling/om113/ are a
# two-module program with an unused local function (unused_here) and an
# unused library function (prune_lib::never).
# Checks:
#   1. `fid dump-c` with the import cache off and twice with it warm
#      (FID_C_PRUNE on): the three C files are byte-identical, and the
#      warm runs report the import cache's save and its hits.
#   2. In one output folder FID_C_PRUNE=0 then the default build give two
#      executables of different sizes, and the reverse order in another
#      folder too (a shared build-cache entry would make them equal); the
#      same four builds with --inc; each executable prints the fixture's
#      line. With FIDES_INC_DEBUG=1 the pair's second build (FID_C_PRUNE=1
#      after 0) regenerates every unit and a rebuild with either value
#      reuses its own key's units: 0 and 1 do not share a cache entry.
#   3. `ccompile --inc` (the units' C is kept in <out>.fides-tu/): every
#      unit of the `[inc] ir units:` line has its unit C file, and the
#      functions defined by all the units together are the functions
#      defined by the pruned whole-program C (`fid dump-c`), the same
#      set. The unused program functions must be in neither.
#   4. tests/tooling/inc-ir-units-check.sh as the incremental rebuild
#      test (OM113_SKIP_REBUILD=1 leaves it to the caller).
# Usage: bash tests/tooling/om113-cache-prune-check.sh [<fid>]
#   FID=<fid> as $1 or the environment (default release/fid.exe),
#   CC=<cc> (default "zig cc"), OM113_SKIP_REBUILD=1 skips check 4.
# Needs python3 (check 3's definition-set extraction).
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
FID="${1:-${FID:-release/fid.exe}}"
case "$FID" in /*|?:*) ;; *) FID="$ROOT/$FID" ;; esac
export CC="${CC:-zig cc}"
export FID_HOME="${FID_HOME:-$ROOT}"
FIX="$ROOT/tests/tooling/om113"
EXPECT_OUT='sum: 10 5'
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
fail=0
bad() { echo "  FAIL  $1"; fail=$((fail + 1)); }
ok() { echo "  ok    $1"; }
size() { stat -c %s "$1" 2>/dev/null || echo 0; }

mkdir -p "$TMP/fix" "$TMP/impcache"
cp "$FIX"/*.fd "$TMP/fix/" || { echo "  FAIL  cannot copy the om113 fixtures"; exit 1; }
P="$TMP/fix/prune_prog.fd"
export FID_IMPCACHE_DIR="$TMP/impcache"

echo "Cached and uncached C generation:"
(cd "$TMP/fix" || exit 1
  FID_IMPCACHE=off "$FID" dump-c prune_prog.fd > c_off.c 2>/dev/null
  "$FID" dump-c prune_prog.fd > c_save.c 2> err_save.txt
  "$FID" dump-c prune_prog.fd > c_hit.c 2> err_hit.txt)
if [ -s "$TMP/fix/c_off.c" ] && cmp -s "$TMP/fix/c_off.c" "$TMP/fix/c_save.c" && cmp -s "$TMP/fix/c_off.c" "$TMP/fix/c_hit.c"; then
  ok "1. dump-c cache off, warm, warm: byte-identical C ($(wc -c < "$TMP/fix/c_off.c") bytes, pruning on)"
else
  bad "1. cache hit and miss produced different C (off $(wc -c < "$TMP/fix/c_off.c" 2>/dev/null), save $(wc -c < "$TMP/fix/c_save.c" 2>/dev/null), hit $(wc -c < "$TMP/fix/c_hit.c" 2>/dev/null) bytes)"
fi
if grep -qE 'import cache: 0 hit\(s\), [1-9][0-9]* parsed' "$TMP/fix/err_save.txt" \
   && grep -qE 'import cache: [1-9][0-9]* hit\(s\)' "$TMP/fix/err_hit.txt"; then
  ok "1. the warm runs report the save and then the hits ($(sed -n 's/.*\[build\] \(import cache:.*\)/\1/p' "$TMP/fix/err_hit.txt" | tail -1))"
else
  bad "1. no import-cache save/hit lines on stderr ($(tr '\n' ' ' < "$TMP/fix/err_save.txt" | head -c 80) / $(tr '\n' ' ' < "$TMP/fix/err_hit.txt" | head -c 80))"
fi

prune_pair() { # <dir> <first-env-value> <second-env-value> <extra flags...>
  local dir="$1" first="$2" second="$3"; shift 3
  mkdir -p "$dir"
  (cd "$dir" \
    && FIDES_INC_DEBUG=1 env FID_C_PRUNE="$first" "$FID" ccompile "$P" "$@" -o one.exe > one.log 2>&1 \
    && FIDES_INC_DEBUG=1 env FID_C_PRUNE="$second" "$FID" ccompile "$P" "$@" -o two.exe > two.log 2>&1) || return 1
  "$dir/one.exe" > "$dir/one.out" 2>/dev/null
  "$dir/two.exe" > "$dir/two.out" 2>/dev/null
}

inc_line() { # <log>; prints "generated reused" of the build that wrote it
  sed -nE 's/^\[inc\] ir units: [0-9]+ units, ([0-9]+) generated \([^;]*; [0-9]+ ms\), ([0-9]+) reused.*/\1 \2/p' "$1" | tail -1
}

inc_reuse() { # <dir> <exe name> <FID_C_PRUNE value>; prints "generated reused"
  (cd "$1" && FIDES_INC_DEBUG=1 env FID_C_PRUNE="$3" "$FID" ccompile "$P" --inc -o "$2" 2>&1 || true) \
    | sed -nE 's/^\[inc\] ir units: [0-9]+ units, ([0-9]+) generated \([^;]*; [0-9]+ ms\), ([0-9]+) reused.*/\1 \2/p' | tail -1
}

pair_differs() { # <label> <dir>
  local label="$1" dir="$2" s1 s2
  s1=$(size "$dir/one.exe"); s2=$(size "$dir/two.exe")
  if [ "$s1" != "$s2" ] && [ "$s1" != "0" ] && [ "$s2" != "0" ]; then
    ok "$label: FID_C_PRUNE=0 and 1 build different executables ($s1 vs $s2 bytes)"
  else
    bad "$label: sizes equal or missing ($s1 vs $s2 bytes: a shared cache entry, or pruning does not reach this build)"
  fi
  if [ "$(cat "$dir/one.out" 2>/dev/null)" = "$EXPECT_OUT" ] && [ "$(cat "$dir/two.out" 2>/dev/null)" = "$EXPECT_OUT" ]; then
    ok "$label: both executables print '$EXPECT_OUT'"
  else
    bad "$label: an executable printed '$(tr '\n' ' ' < "$dir/two.out" 2>/dev/null)' (want '$EXPECT_OUT')"
  fi
}

echo "FID_C_PRUNE=0 and 1 build apart, plain and --inc:"
if prune_pair "$TMP/plainA" 0 1 && prune_pair "$TMP/plainB" 1 0; then
  pair_differs "2. plain, off then on" "$TMP/plainA"
  pair_differs "2. plain, on then off (reverse)" "$TMP/plainB"
else
  bad "2. a plain ccompile build failed"
fi
if prune_pair "$TMP/incA" 0 1 --inc && prune_pair "$TMP/incB" 1 0 --inc; then
  pair_differs "2. --inc, off then on" "$TMP/incA"
  pair_differs "2. --inc, on then off (reverse)" "$TMP/incB"
else
  bad "2. an --inc ccompile build failed"
fi
# The cache entries: the --inc folder was built with FID_C_PRUNE=0 and
# then 1. The second build must regenerate (distinct keys), a third build
# with the first value again must reuse that key's units, and a fourth
# with the second value must reuse the second key's units.
line1=$(inc_line "$TMP/incA/one.log")
line2=$(inc_line "$TMP/incA/two.log")
third=$(inc_reuse "$TMP/incA" three.exe 0)
fourth=$(inc_reuse "$TMP/incA" four.exe 1)
case "$line1" in "3 0") ok "2. --inc cold build generates every unit (3 generated, 0 reused)";;
  *) bad "2. the cold --inc build did not generate every unit (generated/reused: '$line1')";; esac
case "$line2" in "3 0") ok "2. --inc with FID_C_PRUNE=1 after 0: every unit regenerated, no entry shared (3 generated, 0 reused)";;
  *) bad "2. --inc units were reused across FID_C_PRUNE values (generated/reused: '$line2')";; esac
case "$third" in "0 3") ok "2. --inc rebuilt with FID_C_PRUNE=0: that key's units are reused (0 generated, 3 reused)";;
  *) bad "2. --inc with FID_C_PRUNE=0 did not reuse its own earlier units (generated/reused: '$third')";; esac
case "$fourth" in "0 3") ok "2. --inc rebuilt with FID_C_PRUNE=1: that key's units are reused (0 generated, 3 reused)";;
  *) bad "2. --inc with FID_C_PRUNE=1 did not reuse its own earlier units (generated/reused: '$fourth')";; esac

echo "The --inc units prune like the whole program:"
inclog="$TMP/inc3.log"
mkdir -p "$TMP/inc3"
if (cd "$TMP/inc3" && FIDES_INC_DEBUG=1 "$FID" ccompile "$P" --inc -o prog.exe > "$inclog" 2>&1) && [ -f "$TMP/inc3/prog.fides-tu/0_core.c" ]; then
  units=$(sed -n 's/^\[inc\] ir units: [0-9]* units, [0-9]* generated (\([^;]*\);.*/\1/p' "$inclog" | tail -1)
  missing=""
  oldifs=$IFS; IFS=', '
  for u in $units; do
    u=$(echo "$u" | tr -d ' ')
    ls "$TMP/inc3"/prog.fides-tu/*_"$u".c >/dev/null 2>&1 || missing="$missing $u"
  done
  IFS=$oldifs
  if [ -z "$missing" ]; then ok "3. every unit of the debug line has its C file ($units)"
  else bad "3. unit C files missing for:$missing"; fi
  (cd "$TMP/inc3" && "$FID" dump-c "$P" > whole.c 2>/dev/null)
  setrc=0
  if command -v python3 > /dev/null 2>&1; then
    python3 - "$TMP/inc3" <<'EOI'
import glob, re, sys
CTRL = {'if', 'while', 'for', 'switch', 'else', 'do', 'return', 'sizeof'}
def defs(path):
    names = set()
    for line in open(path, encoding='utf-8', errors='replace'):
        s = line.strip()
        if not s.endswith('{') or '(' not in s or s.startswith('#') or s.startswith('}'):
            continue
        head = s.split('(', 1)[0].replace('*', ' ').split()
        if len(head) < 2:
            continue
        name = head[-1]
        if re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', name) and name not in CTRL:
            names.add(name)
    return names
base = sys.argv[1]
whole = defs(base + '/whole.c')
units = set()
per = {}
for f in sorted(glob.glob(base + '/prog.fides-tu/*.c')):
    d = defs(f)
    per[f] = d
    units |= d
extra = sorted(units - whole)
lone = sorted(whole - units)
print('  whole-program C defines %d functions; the units together %d' % (len(whole), len(units)))
print('  defined by the units only: %d (first: %s)' % (len(extra), ', '.join(extra[:5])))
print('  defined by the whole program only: %d (%s)' % (len(lone), ', '.join(lone)))
dead = ['never', 'unused_here']
kept = [d for d in dead if d in whole or d in units]
print('  unused program functions in either: %s' % (kept if kept else 'none'))
bad = 0
if extra or lone:
    print('  FAIL  3. the units and the pruned whole-program C define different function sets')
    bad = 1
if kept:
    print('  FAIL  3. an unused program function survived in the units or the whole-program C')
    bad = 1
sys.exit(bad)
EOI
    setrc=$?
  else
    echo "  FAIL  3. python3 is missing; the definition-set check needs it"
    setrc=1
  fi
  if [ "$setrc" -eq 0 ]; then
    ok "3. the units define the same functions as the pruned whole-program C (prunes like the plain one)"
  else
    bad "3. the --inc units prune differently from the plain C (see the sets above)"
  fi
else
  bad "3. the --inc build failed or left no unit C files in prog.fides-tu/"; tail -5 "$inclog" 2>/dev/null
fi

echo "Incremental rebuild test:"
if [ "${OM113_SKIP_REBUILD:-0}" = 1 ]; then
  echo "  skip  4. inc-ir-units-check.sh (OM113_SKIP_REBUILD=1)"
elif FID="$FID" bash tests/tooling/inc-ir-units-check.sh > "$TMP/rebuild.log" 2>&1; then
  ok "4. inc-ir-units-check.sh passes ($(tail -1 "$TMP/rebuild.log"))"
else
  bad "4. inc-ir-units-check.sh failed ($(tail -1 "$TMP/rebuild.log"))"
fi

if [ "$fail" = 0 ]; then echo "om113-cache-prune-check: 0 failed"; else echo "om113-cache-prune-check: $fail failed"; fi
exit "$fail"

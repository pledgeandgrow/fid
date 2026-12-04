#!/usr/bin/env bash
# cd1-ffi-symbol-caps-check.sh -- ffi capabilities grant externs by symbol,
# not only wholesale (docs/reference/pact-capabilities.md): "ffi" is every
# extern of the pact, "ffi:sqlite3_open" one symbol, "ffi:sqlite3_*" a
# suffix wildcard, and what matches no grant is named symbol by symbol.
#
# A project whose pact db declares three externs (never called: the check
# is at compile time):
#   sqlite3_open, sqlite3_close  the sqlite3 surface
#   deflateInit                  another library entirely
# Checks:
#   1. granted nothing: fails, naming ffi:sqlite3_open and ffi:deflateInit
#      with the extern lines, not a bare ffi
#   2. "ffi:sqlite3_*": sqlite3_open and sqlite3_close pass, deflateInit
#      is still refused, and the error does not blame the granted symbols
#   3. "ffi:sqlite3_*" plus "ffi:deflateInit": runs
#   4. the blanket "ffi": runs
#   5. an exact entry matches only itself: "ffi:sqlite3_open" refuses
#      sqlite3_close
#
# Usage: tests/tooling/cd1-ffi-symbol-caps-check.sh   (FID=<fid> to choose)
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
FID="${FID:-}"
if [ -z "$FID" ]; then
  if [ -x release/fid.exe ]; then FID=release/fid.exe; else FID=release/fid; fi
fi
case "$FID" in /*|?:*) ;; *) FID="$ROOT/$FID" ;; esac
export FID_HOME="${FID_HOME:-$ROOT}"
unset FID_ARK_CAPS
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
P="$TMP/capf"
fail=0
bad() { echo "  FAIL  $1"; fail=1; }
ok() { echo "  ok    $1"; }

mkdir -p "$P/ark_modules/db/src"
cat > "$P/ark_modules/db/src/lib.fd" <<'EOF'
extern "C" link "sqlite3" {
    fn sqlite3_open(filename: str, ppDb: *i64) -> i64;
    fn sqlite3_close(db: i64) -> i64;
}
extern "C" link "z" {
    fn deflateInit(strm: i64, level: i64) -> i64;
}

pub fn openit() -> i64 {
    return 0;
}
EOF
cat > "$P/main.fd" <<'EOF'
use db;

fn main() {
    print("ok\n");
}
EOF
manifest() {
  printf '[package]\nname = "capf"\nversion = "0.1.0"\n%s' "$1" > "$P/ark.toml"
}
run_in() {
  local log="$1"; shift
  (cd "$P" && "$FID" "$@") > "$TMP/$log" 2>&1
}
expect_runs() {
  local label="$1" log="$2"
  if run_in "$log" run main.fd && grep -q '^ok$' "$TMP/$log"; then ok "$label"
  else bad "$label"; grep -v '^\[' "$TMP/$log" | head -15; fi
}
has() {
  if grep -qF -- "$3" "$TMP/$2"; then ok "$1"
  else bad "$1: no '$3' in $2"; grep -v '^\[' "$TMP/$2" | head -20; fi
}
hasnt() {
  if grep -qF -- "$3" "$TMP/$2"; then bad "$1: '$3' in $2"; grep -v '^\[' "$TMP/$2" | head -10
  else ok "$1"; fi
}

# 1. granted nothing: every extern is named by symbol
manifest '
[capabilities]
db = []
'
if run_in r1.log run main.fd; then bad "1. ungranted externs ran"; else ok "1. fid run fails"; fi
has "1. sqlite3_open by symbol" r1.log "ffi:sqlite3_open"
has "1. deflateInit by symbol" r1.log "ffi:deflateInit"
hasnt "1. not a bare ffi use" r1.log "  ffi  "

# 2. the wildcard covers its own, not the rest
manifest '
[capabilities]
db = ["ffi:sqlite3_*"]
'
if run_in r2.log run main.fd; then bad "2. deflateInit ran under ffi:sqlite3_*"; else ok "2. deflateInit is refused"; fi
has "2. deflateInit named" r2.log "ffi:deflateInit"
hasnt "2. sqlite3_open is granted" r2.log "  ffi:sqlite3_open  "
hasnt "2. sqlite3_close is granted" r2.log "  ffi:sqlite3_close  "

# 3. each symbol granted: runs
manifest '
[capabilities]
db = ["ffi:sqlite3_*", "ffi:deflateInit"]
'
expect_runs "3. every symbol granted" r3.log

# 4. the blanket ffi: runs
manifest '
[capabilities]
db = ["ffi"]
'
expect_runs "4. blanket ffi" r4.log

# 5. an exact entry matches only itself
manifest '
[capabilities]
db = ["ffi:sqlite3_open"]
'
if run_in r5.log run main.fd; then bad "5. sqlite3_close ran under ffi:sqlite3_open"; else ok "5. sqlite3_close is refused"; fi
has "5. sqlite3_close named" r5.log "ffi:sqlite3_close"
hasnt "5. sqlite3_open is granted" r5.log "  ffi:sqlite3_open  "

if [ "$fail" = 0 ]; then echo "cd1-ffi-symbol-caps-check: PASS"; else echo "cd1-ffi-symbol-caps-check: FAIL"; fi
exit "$fail"

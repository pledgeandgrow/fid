#!/bin/bash
# ark-locked.sh -- `ark install --locked` (FC143, docs/roadmap/compiler-roadmap.md):
# it installs exactly what ark.lock records and, when the resolution of
# ark.toml would change ark.lock, exits non-zero without writing it:
#   - unchanged project: --locked succeeds, ark.lock byte for byte the same
#   - a pact added to ark.toml, a pact's path changed, a path pact's files
#     changed, every pact removed, no ark.lock at all: --locked fails and
#     ark.lock stays as it was (or absent)
#   - a plain `ark install` afterwards records the change
# Everything is local (path pacts in a temporary directory).
#
# Usage: tests/ark/ark-locked.sh [command that runs ark...]
#   default: release/fid-dev.exe ark (else release/fid.exe ark, ...)
#   e.g.     tests/ark/ark-locked.sh /tmp/ark.exe
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT="$(pwd)"
if [ $# -gt 0 ]; then
  ARK=("$@")
else
  ARK=()
  for f in release/fid-dev.exe release/fid.exe release/fid-dev release/fid; do
    if [ -x "$f" ]; then ARK=("$ROOT/$f" ark); break; fi
  done
  if [ ${#ARK[@]} -eq 0 ]; then echo "ark-locked: no compiler (give the command)"; exit 1; fi
fi
case "${ARK[0]}" in
  /*|[A-Za-z]:*) ;;
  */*) ARK[0]="$ROOT/${ARK[0]}" ;;
esac
for ((k = 1; k < ${#ARK[@]}; k++)); do
  case "${ARK[$k]}" in *.fd) [ -f "$ROOT/${ARK[$k]}" ] && ARK[$k]="$ROOT/${ARK[$k]}" ;; esac
done
export FID_HOME="${FID_HOME:-$ROOT}"
unset ARK_FID

WORK="$(mktemp -d 2>/dev/null || echo "${TMPDIR:-/tmp}/ark-locked.$$")"
mkdir -p "$WORK"
trap 'rm -rf "$WORK"' EXIT
W="$(cygpath -m "$WORK" 2>/dev/null || echo "$WORK")"
mkdir -p "$W/home"
export ARK_HOME="$W/home" HOME="$W/home" USERPROFILE="$W/home"
unset ARK_CACHE
export ARK_INDEX="$W/no-index.git"

fail=0
ok() { echo "  ok    $1"; }
bad() { echo "  FAIL  $1"; fail=1; }
run() {
  local dir="$1" log="$2"
  shift 2
  (cd "$W/$dir" && "${ARK[@]}" "$@") > "$W/$log" 2>&1
}
expect_ok() {
  local label="$1"
  shift
  if run "$@"; then ok "$label"; else bad "$label (exit $?):"; sed 's/^/        /' "$W/$2" | grep -v '^\s*\[' | head -20; fi
}
expect_fail() {
  local label="$1"
  shift
  if run "$@"; then bad "$label: succeeded"; sed 's/^/        /' "$W/$2" | grep -v '^\s*\[' | head -20; else ok "$label"; fi
}
has() {
  if grep -qF -- "$3" "$2"; then ok "$1"; else bad "$1: no '$3' in $(basename "$2")"; sed 's/^/        /' "$2" | grep -v '^\s*\[' | head -30; fi
}
same_lock() { # same_lock <label>: ark.lock is the saved copy, byte for byte
  if cmp -s "$W/app/ark.lock" "$W/lock.saved"; then ok "$1"; else bad "$1: ark.lock changed"; diff "$W/lock.saved" "$W/app/ark.lock" | head -20; fi
}

echo "== ark-locked (${ARK[*]})"
mkdir -p "$W/alib" "$W/blib" "$W/alib2" "$W/app"
printf 'pub fn alib_one() -> i64 {\n    return 1;\n}\n' > "$W/alib/lib.fd"
printf '[package]\nname = "alib"\nversion = "0.1.0"\n' > "$W/alib/ark.toml"
printf 'pub fn blib_two() -> i64 {\n    return 2;\n}\n' > "$W/blib/lib.fd"
printf '[package]\nname = "blib"\nversion = "0.1.0"\n' > "$W/blib/ark.toml"
printf 'pub fn alib_one() -> i64 {\n    return 11;\n}\n' > "$W/alib2/lib.fd"
printf '[package]\nname = "alib"\nversion = "0.1.0"\n' > "$W/alib2/ark.toml"
TOML_A='[package]\nname = "app"\n\n[dependencies]\nalib = { path = "../alib" }\n'
printf "$TOML_A" > "$W/app/ark.toml"

# no ark.lock yet: --locked has nothing to install from
expect_fail "install --locked with no ark.lock fails" app l-nolock.log install --locked
has "it says why" "$W/l-nolock.log" "--locked"
if [ -f "$W/app/ark.lock" ]; then bad "no ark.lock is written"; else ok "no ark.lock is written"; fi

expect_ok "ark install writes ark.lock" app l-install.log install
cp "$W/app/ark.lock" "$W/lock.saved"
expect_ok "install --locked of the unchanged project" app l-locked.log install --locked
same_lock "ark.lock unchanged by a passing --locked"
if [ -f "$W/app/ark_modules/alib/lib.fd" ]; then ok "alib installed"; else bad "alib installed"; fi

# a requirement added to ark.toml
printf "${TOML_A}blib = { path = \"../blib\" }\n" > "$W/app/ark.toml"
expect_fail "install --locked after a pact was added to ark.toml" app l-add.log install --locked
has "names the new pact" "$W/l-add.log" "'blib'"
has "says ark.lock is unchanged" "$W/l-add.log" "ark.lock is unchanged"
same_lock "ark.lock not written after the added pact"
if [ -e "$W/app/ark_modules/blib" ]; then bad "blib not installed"; else ok "blib not installed"; fi

# a requirement's path changed
printf '[package]\nname = "app"\n\n[dependencies]\nalib = { path = "../alib2" }\n' > "$W/app/ark.toml"
expect_fail "install --locked after a pact's path changed" app l-path.log install --locked
has "names the changed source" "$W/l-path.log" "alib2"
same_lock "ark.lock not written after the changed path"

# the path pact's files changed
printf "$TOML_A" > "$W/app/ark.toml"
printf 'pub fn alib_one() -> i64 {\n    return 3;\n}\n' > "$W/alib/lib.fd"
expect_fail "install --locked after the pact's files changed" app l-hash.log install --locked
has "names the new hash" "$W/l-hash.log" "sha256:"
same_lock "ark.lock not written after the changed files"

# every requirement removed
printf '[package]\nname = "app"\n' > "$W/app/ark.toml"
expect_fail "install --locked when ark.toml needs no pacts" app l-none.log install --locked
same_lock "ark.lock not written when nothing is needed"

# a plain install records the change
printf "${TOML_A}blib = { path = \"../blib\" }\n" > "$W/app/ark.toml"
expect_ok "ark install (without --locked) after the edit" app l-install2.log install
has "ark.lock records the added pact" "$W/app/ark.lock" 'name = "blib"'
cp "$W/app/ark.lock" "$W/lock.saved"
expect_ok "install --locked passes again" app l-locked2.log install --locked
same_lock "ark.lock unchanged by the second passing --locked"

if [ $fail -ne 0 ]; then echo "ark-locked: FAILED"; exit 1; fi
echo "ark-locked: all checks passed"

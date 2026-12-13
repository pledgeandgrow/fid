#!/bin/bash
# ark-hash-index.sh -- checks of two ark fixes (docs/roadmap/compiler-roadmap.md):
#   FC140  a path pact is hashed with SHA-256 over every file of it, not
#          FNV-1a over its .fd files: ark.lock records "sha256:..."; a
#          changed non-.fd file of the pact makes `ark install` report a
#          hash mismatch and `ark audit` fail; a lock from before
#          ("fnv:...") is accepted with a warning, and `ark install`
#          records the SHA-256 in its place
#   FC142  the local copy of the index follows ARK_INDEX: a search and an
#          install from index A, then ARK_INDEX=B gives B's versions (the
#          copy was always <home>/.ark/index, cloned once from the first)
# Everything is local (git repositories in a temporary directory).
#
# Usage: tests/ark/ark-hash-index.sh [command that runs ark...]
#   default: release/fid-dev.exe ark (else release/fid.exe ark, ...)
#   e.g.     tests/ark/ark-hash-index.sh ./release/fid-dev ark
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
  if [ ${#ARK[@]} -eq 0 ]; then echo "ark-hash-index: no compiler (give the command)"; exit 1; fi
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

WORK="$(mktemp -d 2>/dev/null || echo "${TMPDIR:-/tmp}/ark-hash-index.$$")"
mkdir -p "$WORK"
trap 'rm -rf "$WORK"' EXIT
W="$(cygpath -m "$WORK" 2>/dev/null || echo "$WORK")"
mkdir -p "$W/home"
export ARK_HOME="$W/home" HOME="$W/home" USERPROFILE="$W/home"
unset ARK_CACHE
export GIT_AUTHOR_NAME=ark-test GIT_AUTHOR_EMAIL=ark-test@example.invalid
export GIT_COMMITTER_NAME=ark-test GIT_COMMITTER_EMAIL=ark-test@example.invalid
export GIT_CONFIG_NOSYSTEM=1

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
hasnt() {
  if grep -qF -- "$3" "$2"; then bad "$1: '$3' in $(basename "$2")"; else ok "$1"; fi
}
sha() { git -C "$W/$1" rev-parse "$2^{commit}"; }
mkrepo() { # mkrepo <dir> <tag>: commit everything in <dir>, tag it
  (cd "$W/$1" && { [ -d .git ] || git init -q; } && git add -A && git commit -q -m "$2" && git tag -f "$2" > /dev/null) || { echo "git failed in $1"; exit 1; }
}
# The pre-FC140 hash of a single-file path pact: FNV-1a 64 of its bytes
# from the offset basis (its relative path is empty), as a signed decimal
# (bash arithmetic wraps at 64 bits as ark's @wrapping i64 does).
fnv_file() {
  local h=8834263827529598795 b
  for b in $(od -An -v -tu1 "$1"); do h=$(( (h ^ b) * 1099511628211 )); done
  echo "fnv:$h"
}

echo "== ark-hash-index (${ARK[*]})"

# --- FC140: SHA-256 over every file of a path pact ---------------------------
echo "-- FC140 path pacts hashed with SHA-256 over every file"
export ARK_INDEX="$W/no-index.git"
mkdir -p "$W/dlib" "$W/happ"
printf 'pub fn dlib_one() -> i64 {\n    return 1;\n}\n' > "$W/dlib/lib.fd"
printf 'first\n' > "$W/dlib/data.txt"
printf '[package]\nname = "dlib"\nversion = "0.1.0"\n' > "$W/dlib/ark.toml"
printf '[package]\nname = "happ"\n\n[dependencies]\ndlib = { path = "../dlib" }\n' > "$W/happ/ark.toml"
expect_ok "ark install of a directory pact" happ h-install.log install
has "ark.lock records a SHA-256" "$W/happ/ark.lock" 'resolved = "sha256:'
hasnt "no FNV hash in ark.lock" "$W/happ/ark.lock" 'resolved = "fnv:'
expect_ok "ark audit passes" happ h-audit.log audit
has "audit shows the SHA-256" "$W/h-audit.log" 'locked  sha256:'
# a data file of the installed copy changes: the audit sees it
printf 'tampered\n' > "$W/happ/ark_modules/dlib/data.txt"
expect_fail "ark audit: a changed non-.fd file of the installed pact" happ h-audit2.log audit
has "audit names the change" "$W/h-audit2.log" 'CHANGED: ark.lock has sha256:'
# the pact's own data file changes: ark install reports a hash mismatch
printf 'second\n' > "$W/dlib/data.txt"
expect_ok "ark install after a non-.fd file of the pact changed" happ h-install2.log install
has "install reports a hash mismatch" "$W/h-install2.log" 'hash mismatch'
# its ark.toml changes too
printf '[package]\nname = "dlib"\nversion = "0.2.0"\n' > "$W/dlib/ark.toml"
expect_ok "ark install after the pact's ark.toml changed" happ h-install3.log install
has "install reports a hash mismatch (ark.toml)" "$W/h-install3.log" 'hash mismatch'
expect_ok "ark audit passes again" happ h-audit3.log audit

# an old lock ("fnv:...") of a single-file pact is accepted, with a warning
mkdir -p "$W/flib" "$W/fapp"
printf 'pub fn flib_two() -> i64 {\n    return 2;\n}\n' > "$W/flib/flib.fd"
printf '[package]\nname = "fapp"\n\n[dependencies]\nflib = { path = "../flib/flib.fd" }\n' > "$W/fapp/ark.toml"
expect_ok "ark install of a single-file pact" fapp f-install.log install
has "its lock is a SHA-256" "$W/fapp/ark.lock" 'resolved = "sha256:'
F="$(fnv_file "$W/fapp/ark_modules/flib.fd")"
sed "s/^resolved = \"sha256:[0-9a-f]*\"/resolved = \"$F\"/" "$W/fapp/ark.lock" > "$W/fapp/ark.lock.new"
mv "$W/fapp/ark.lock.new" "$W/fapp/ark.lock"
has "the lock now holds the old FNV hash" "$W/fapp/ark.lock" "resolved = \"$F\""
expect_ok "ark audit accepts the old FNV lock" fapp f-audit.log audit
has "with a warning" "$W/f-audit.log" 'an old FNV hash'
expect_ok "ark install accepts the old FNV lock" fapp f-install2.log install
has "install warns" "$W/f-install2.log" 'old FNV hash'
hasnt "no mismatch for the old lock" "$W/f-install2.log" 'hash mismatch'
has "and records the SHA-256" "$W/fapp/ark.lock" 'resolved = "sha256:'
# an old lock that does not match is a change, not accepted
sed "s/^resolved = \"sha256:[0-9a-f]*\"/resolved = \"fnv:12345\"/" "$W/fapp/ark.lock" > "$W/fapp/ark.lock.new"
mv "$W/fapp/ark.lock.new" "$W/fapp/ark.lock"
expect_fail "ark audit: an old FNV lock that does not match" fapp f-audit2.log audit
has "audit names the change" "$W/f-audit2.log" 'CHANGED: ark.lock has fnv:12345'

# --- FC142: the index follows ARK_INDEX ---------------------------------------
echo "-- FC142 the index directory follows ARK_INDEX"
mkdir -p "$W/clib/src"
mkver() {
  printf '[package]\nname = "c"\nversion = "%s"\n' "$1" > "$W/clib/ark.toml"
  printf 'pub fn c_version() -> str {\n    return "%s";\n}\n' "$1" > "$W/clib/src/lib.fd"
  mkrepo clib "v$1"
}
mkver 1.0.0
mkver 1.5.0
for ix in A B; do
  git init -q --bare "$W/index$ix.git"
  git clone -q "$W/index$ix.git" "$W/seed$ix" 2> /dev/null
done
echo "1.0.0 $W/clib v1.0.0 $(sha clib v1.0.0)" >> "$W/seedA/c"
echo "1.0.0 $W/clib v1.0.0 $(sha clib v1.0.0)" >> "$W/seedB/c"
echo "1.5.0 $W/clib v1.5.0 $(sha clib v1.5.0)" >> "$W/seedB/c"
for ix in A B; do
  (cd "$W/seed$ix" && git add -A && git commit -q -m c && git push -q origin HEAD 2> /dev/null) || { echo "cannot seed index $ix"; exit 1; }
done
mkdir -p "$W/iapp"
printf '[package]\nname = "iapp"\n\n[dependencies]\nc = "^1"\n' > "$W/iapp/ark.toml"
export ARK_INDEX="$W/indexA.git"
expect_ok "ark search with index A" iapp i-searchA.log search c
has "index A's newest version" "$W/i-searchA.log" 'c 1.0.0'
hasnt "not B's" "$W/i-searchA.log" '1.5.0'
expect_ok "ark install with index A" iapp i-installA.log install
has "index A's version locked" "$W/iapp/ark.lock" 'version = "1.0.0"'
export ARK_INDEX="$W/indexB.git"
expect_ok "ark search with index B" iapp i-searchB.log search c
has "index B's newest version" "$W/i-searchB.log" 'c 1.5.0'
expect_ok "ark update with index B" iapp i-updB.log update
has "index B's version locked" "$W/iapp/ark.lock" 'version = "1.5.0"'
export ARK_INDEX="$W/indexA.git"
expect_ok "ark search with index A again" iapp i-searchA2.log search c
hasnt "back on index A: no 1.5.0" "$W/i-searchA2.log" '1.5.0'
n=$(ls -d "$W/home/.ark/"index* 2> /dev/null | wc -l)
if [ "$n" -ge 2 ]; then ok "one local copy per index ($n)"; else bad "one local copy per index: $n in $W/home/.ark"; fi

if [ $fail -ne 0 ]; then echo "ark-hash-index: FAILED"; exit 1; fi
echo "ark-hash-index: all checks passed"

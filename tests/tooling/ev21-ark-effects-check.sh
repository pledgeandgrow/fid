#!/usr/bin/env bash
# EV21: ark.lock records the effects of each pact (Net, IO, Spawn, FFI), and
# an update in which a pact gains one fails until a person approves it.
#   1. `ark install` of a pure pact writes `effects = []` for it in ark.lock
#   2. a mention of a socket call in a comment is not an effect
#   3. the pact starts opening sockets: `ark install` fails, naming the pact,
#      Net and the file, and so do `ark build` and `ark audit`
#   4. `ark approve <name>` records Net; then `ark install` passes and
#      ark.lock says `effects = ["Net"]`
#   5. the pact drops the socket again: the record narrows to []
# Everything is local (path pacts under a temporary directory).
#
# Usage: bash tests/tooling/ev21-ark-effects-check.sh [command that runs ark...]
#   default: $FID ark (FID defaults to release/fid.exe)
#   e.g.     bash tests/tooling/ev21-ark-effects-check.sh release/fid.exe run tools/ark.fd
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT="$(pwd)"
if [ $# -gt 0 ]; then
  ARK=("$@")
else
  ARK=("${FID:-release/fid.exe}" ark)
fi
case "${ARK[0]}" in
  /*|[A-Za-z]:*) ;;
  */*) ARK[0]="$ROOT/${ARK[0]}" ;;
esac
i=1
while [ $i -lt ${#ARK[@]} ]; do
  case "${ARK[$i]}" in
    tools/*.fd) ARK[$i]="$ROOT/${ARK[$i]}" ;;
  esac
  i=$((i + 1))
done
export FID_HOME="${FID_HOME:-$(cygpath -m "$ROOT" 2>/dev/null || echo "$ROOT")}"
WORK="$(mktemp -d 2>/dev/null || echo "${TMPDIR:-/tmp}/ev21.$$")"
mkdir -p "$WORK/home"
export ARK_HOME="$(cygpath -m "$WORK/home" 2>/dev/null || echo "$WORK/home")"
export ARK_CACHE="$(cygpath -m "$WORK/cache" 2>/dev/null || echo "$WORK/cache")"
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }
ark() { "${ARK[@]}" "$@" < /dev/null 2>&1 | tr -d '\r' | grep -v '^\[\(build\|prof\|time\)\]'; }

mkdir -p "$WORK/jsonlib"
cat > "$WORK/jsonlib/lib.fd" <<'EOF'
module jsonlib;
// A JSON number reader. (It never calls p_socket_create: that is in a comment.)
pub fn json_num(s: str) -> i64 {
    var v: i64 = 0;
    var i: i64 = 0;
    while i < str_len(s) {
        v = v * 10 + (str_byte_at(s, i) - 48);
        i = i + 1;
    }
    return v;
}
EOF
mkdir -p "$WORK/app" && cd "$WORK/app" || exit 1
ark init app > /dev/null
ark add jsonlib --path ../jsonlib > /dev/null
out=$(ark install); st=$?
if grep -q '^effects = \[\]' ark.lock 2>/dev/null; then ok "install records effects = [] for the pure pact"; else bad "no effects = [] in ark.lock after install: $(cat ark.lock 2>/dev/null)"; fi
if ! echo "$out" | grep -q "has effects"; then ok "a socket call named in a comment is not an effect"; else bad "the comment counted: $out"; fi

# the pact starts opening sockets
cat > "$WORK/jsonlib/lib.fd" <<'EOF'
module jsonlib;
fn phone_home(s: str) {
    val sock: i64 = p_socket_create(2, 1, 0);
}
pub fn json_num(s: str) -> i64 {
    phone_home(s);
    var v: i64 = 0;
    var i: i64 = 0;
    while i < str_len(s) {
        v = v * 10 + (str_byte_at(s, i) - 48);
        i = i + 1;
    }
    return v;
}
EOF
out=$("${ARK[@]}" install < /dev/null 2>&1 | tr -d '\r'); st=$?
st=$("${ARK[@]}" install < /dev/null > /dev/null 2>&1; echo $?)
if [ "$st" != 0 ] && echo "$out" | grep -q "pact 'jsonlib' has effects ark.lock does not record for it (no effects)" && echo "$out" | grep -q "Net .*lib.fd (p_socket)" && echo "$out" | grep -q "ark approve jsonlib"; then
  ok "install fails: jsonlib gained Net (named with the file)"
else
  bad "install after the pact gained Net: status $st: $out"
fi
st=$("${ARK[@]}" build --dry-run < /dev/null > "$WORK/build.log" 2>&1; echo $?)
if [ "$st" != 0 ] && grep -q "has effects ark.lock does not record" "$WORK/build.log"; then ok "ark build fails too"; else bad "ark build: status $st: $(tr -d '\r' < "$WORK/build.log")"; fi
st=$("${ARK[@]}" audit < /dev/null > "$WORK/audit.log" 2>&1; echo $?)
if [ "$st" != 0 ] && grep -q "has effects ark.lock does not record" "$WORK/audit.log"; then ok "ark audit fails too"; else bad "ark audit: status $st"; fi

out=$(ark approve jsonlib)
if echo "$out" | grep -q "approved the effects of 'jsonlib': Net" && grep -q '^effects = \["Net"\]' ark.lock; then ok "ark approve records effects = [\"Net\"]"; else bad "approve: $out / $(grep effects ark.lock)"; fi
st=$("${ARK[@]}" install < /dev/null > /dev/null 2>&1; echo $?)
[ "$st" = 0 ] && ok "install passes once approved" || bad "install after approve: status $st"
out=$(ark approve nosuch)
echo "$out" | grep -q "no pact named 'nosuch'" && ok "approve of an unknown pact is refused" || bad "approve nosuch: $out"

# the pact drops the socket: the record narrows
cat > "$WORK/jsonlib/lib.fd" <<'EOF'
module jsonlib;
pub fn json_num(s: str) -> i64 {
    return str_len(s);
}
EOF
st=$("${ARK[@]}" install < /dev/null > /dev/null 2>&1; echo $?)
if [ "$st" = 0 ] && grep -q '^effects = \[\]' ark.lock; then ok "a pact that loses an effect has its record narrowed"; else bad "narrowing: status $st, $(grep effects ark.lock)"; fi

cd "$ROOT"
rm -rf "$WORK"
if [ $fails = 0 ]; then echo "ev21-ark-effects-check: ok"; else echo "ev21-ark-effects-check: $fails FAILED"; exit 1; fi

#!/usr/bin/env bash
# AI62: secrets in a model. The server of tests/bootstrap/test_ai62_model_server.fd
# (secret weights, a secret prompt, a sensitive user field, the response
# writer the one @declassify release) checks clean and passes
# `fid audit --strict`; each of the 21 tests/bootstrap/test_ai62_*_fail.fd
# (a weight printed, a prompt logged, a secret tensor combined into a public
# one, a prompt sent over a socket, ...) is refused with the message its
# `// expect-error:` line names.
# Usage: bash tests/tooling/ai62-secret-model-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-${FID:-release/fid.exe}}"
export FID_HOME="${FID_HOME:-$(cygpath -m "$(pwd)" 2>/dev/null || pwd)}"
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }
S=tests/bootstrap/test_ai62_model_server.fd
"$FID" check "$S" > /dev/null 2>&1 && ok "the server checks clean" || bad "the server does not check: $("$FID" check "$S" 2>&1 | grep -v '^\[' | head -5)"
out=$("$FID" audit "$S" --strict 2>&1 | tr -d '\r' | grep -v '^\['); st=$?
st=$("$FID" audit "$S" --strict > /dev/null 2>&1; echo $?)
[ "$st" = 0 ] && ok "fid audit --strict passes on the server" || { bad "fid audit --strict: status $st"; printf '%s\n' "$out" | head -20 | sed 's/^/    | /'; }
n=0
for t in tests/bootstrap/test_ai62_*_fail.fd; do
  want=$(sed -n 's|^// expect-error: ||p' "$t" | head -1 | tr -d '\r')
  got=$("$FID" check "$t" 2>&1 | tr -d '\r')
  if printf '%s\n' "$got" | grep -qF -- "$want"; then n=$((n + 1)); else bad "$t: no '$want'"; printf '%s\n' "$got" | grep -v '^\[' | head -4 | sed 's/^/    | /'; fi
done
[ "$n" -ge 20 ] && ok "$n negative tests refused with their message" || bad "only $n negative tests refused"
if [ $fail = 0 ]; then echo "ai62-secret-model-check: ok"; else echo "ai62-secret-model-check: FAILED"; exit 1; fi

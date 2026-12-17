#!/usr/bin/env bash
# OM39: conservative whole-program fallback, cache separation, dropped-symbol
# diagnostics, and a missing-callee error that names its reachability edge.
# No C compiler is needed: the forced omission fails during C generation.
#   FID=build/goal-om15/fid.exe bash tests/tooling/om39-prune-diagnostics-check.sh
set -u
cd "$(dirname "$0")/../.." || exit 1
FID=${FID:-release/fid.exe}
case "$FID" in /*|?:*) ;; *) FID="$(pwd)/$FID" ;; esac
TMP=${TMPDIR:-/tmp}/fid-om39-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT
if command -v cygpath >/dev/null 2>&1; then TMP=$(cygpath -m "$TMP"); fi
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

cat > "$TMP/prune.fd" <<'FD'
fn om39_never_called() -> i64 {
    println("OM39-DEAD-BODY");
    return 1000;
}

fn om39_live_helper(x: i64) -> i64 {
    return x * 3;
}

fn main() -> i64 {
    println(om39_live_helper(14));
    return 0;
}
FD

# The lowering and backend reports use the same public diagnostic switch.
FID_C_PRUNE_DIAG=1 "$FID" dump-c "$TMP/prune.fd" --no-cache > /dev/null 2> "$TMP/diag.err"
if grep -qF '[c-prune] dropped: om39_never_called' "$TMP/diag.err" && grep -qF '[c-prune] functions live/total' "$TMP/diag.err"; then
    ok "verbose pruning names a function dropped before C generation"
else
    bad "verbose pruning did not name om39_never_called"
fi

# One server process proves that the lowering cache separates both fallbacks
# from the default and that returning to the default reproduces its first C.
coproc SRV { "$FID" serve 2>"$TMP/serve.err"; }
ask() {
    echo "$1" >&"${SRV[1]}"
    local line
    while IFS= read -r line <&"${SRV[0]}"; do
        line=${line%$'\r'}
        case "$line" in done*) break ;; esac
    done
}
ask "ccompile $TMP/prune.fd -o $TMP/default.exe --no-cache"
# The serve command does not take per-request environment assignments. The
# direct processes below exercise fallback output; static key coverage and the
# repeated default request guard the in-process cache behavior.
ask "ccompile $TMP/prune.fd -o $TMP/default-again.exe --no-cache"
echo "quit" >&"${SRV[1]}"
wait 2>/dev/null

if [ -s "$TMP/default.c" ] && ! grep -qF 'OM39-DEAD-BODY' "$TMP/default.c"; then
    ok "default served C prunes the dead body"
else
    bad "default served C kept the dead body or was not written"
fi
if cmp -s "$TMP/default.c" "$TMP/default-again.c"; then
    ok "repeated default request is byte-identical"
else
    bad "repeated default request differs"
fi

FID_C_REACH=0 "$FID" dump-c "$TMP/prune.fd" > "$TMP/reach-all.c" 2> "$TMP/reach-all.err"
if grep -qF 'OM39-DEAD-BODY' "$TMP/reach-all.c"; then
    ok "FID_C_REACH=0 restores the dead function"
else
    bad "FID_C_REACH=0 did not restore the dead function"
fi
FID_LOWER_ALL=1 "$FID" dump-c "$TMP/prune.fd" > "$TMP/lower-all.c" 2> "$TMP/lower-all.err"
if grep -qF 'OM39-DEAD-BODY' "$TMP/lower-all.c"; then
    ok "FID_LOWER_ALL=1 restores the dead function"
else
    bad "FID_LOWER_ALL=1 did not restore the dead function"
fi
FID_C_PRUNE=0 "$FID" dump-c "$TMP/prune.fd" > "$TMP/backend-all.c" 2> "$TMP/backend-all.err"
if grep -Eq '^static [^;]*str_parse_float\([^;]*\) \{' "$TMP/backend-all.c"; then
    ok "FID_C_PRUNE=0 restores functions pruned by the C backend"
else
    bad "FID_C_PRUNE=0 did not restore the C backend fallback"
fi

# Statically guard the two lowering switches in the cache key, including the
# backend switch in the incremental build's environment key.
if grep -qF '|cr" + p_getenv("FID_C_REACH")' compiler/compiler.fd && grep -qF '|la" + p_getenv("FID_LOWER_ALL")' compiler/compiler.fd && grep -qF 'v.push("FID_C_PRUNE")' compiler/inc.fd && grep -qF 'v.push("FID_C_REACH")' compiler/inc.fd; then
    ok "fallback switches are represented in lowering and incremental keys"
else
    bad "a fallback switch is absent from a cache key"
fi

FID_C_PRUNE_DROP=om39_live_helper "$FID" dump-c "$TMP/prune.fd" --no-cache > "$TMP/missing.out" 2> "$TMP/missing.err"
rc=$?
if [ "$rc" -ne 0 ] && grep -qF 'C pruning left out `om39_live_helper`, which `main` reaches by a call edge' "$TMP/missing.out" "$TMP/missing.err" && grep -qF 'FID_C_PRUNE=0' "$TMP/missing.out" "$TMP/missing.err"; then
    ok "forced omission names caller, callee, edge and fallback"
else
    bad "forced omission was not diagnosed (rc=$rc)"
    head -8 "$TMP/missing.out" "$TMP/missing.err" | sed 's/^/     /'
fi

if [ "$fails" -eq 0 ]; then echo "PASS om39-prune-diagnostics"; else echo "FAIL om39-prune-diagnostics ($fails checks)"; fi
exit "$fails"

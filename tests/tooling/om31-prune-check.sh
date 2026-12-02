#!/usr/bin/env bash
# OM31-OM39: dead Fides IR omission on the C path.
set -u
FID=${FID:-release/fid.exe}
TMP=${TMPDIR:-/tmp}/fid-om31-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT

cat > "$TMP/dead.fd" <<'FD'
fn zz_om31_never_called() -> i64 {
    println("dead string zz_om31_dead_only");
    return 1000;
}

fn main() -> i64 {
    println("om31 live");
    return 0;
}
FD

"$FID" dump-c "$TMP/dead.fd" > "$TMP/dead.c" 2>"$TMP/dead.err" || {
    echo "om31: dump-c failed"; cat "$TMP/dead.err"; exit 1;
}
if grep -q 'zz_om31_never_called' "$TMP/dead.c"; then
    echo "om31: dead function symbol survived pruning"
    exit 1
fi
if grep -q 'zz_om31_dead_only' "$TMP/dead.c"; then
    echo "om31: dead string survived pruning"
    exit 1
fi
if ! grep -q 'om31 live' "$TMP/dead.c"; then
    echo "om31: live string missing"
    exit 1
fi

FID_C_PRUNE=0 "$FID" dump-c "$TMP/dead.fd" > "$TMP/whole.c" 2>"$TMP/whole.err" || {
    echo "om31: fallback dump-c failed"; cat "$TMP/whole.err"; exit 1;
}
if ! grep -q 'zz_om31_never_called' "$TMP/whole.c"; then
    echo "om31: FID_C_PRUNE=0 did not restore the dead function"
    exit 1
fi

# Dynamic and indirect edges must stay alive: spawn by construction, a
# function value, and a trait-object implementation.
OUT=$("$FID" ccompile tests/bootstrap/test_cback_live_fns.fd -o "$TMP/cback.exe" 2>"$TMP/cback.err" && "$TMP/cback.exe" 2>>"$TMP/cback.err")
RC=$?
if [ $RC -ne 0 ]; then
    echo "om31: cback live-edge test failed rc=$RC"
    cat "$TMP/cback.err"
    exit 1
fi
printf '%s\n' "$OUT" | grep -q 'spawned 42' || { echo "om31: spawn edge wrong"; printf '%s\n' "$OUT"; exit 1; }
printf '%s\n' "$OUT" | grep -q 'twice 14' || { echo "om31: function-reference edge wrong"; printf '%s\n' "$OUT"; exit 1; }
printf '%s\n' "$OUT" | grep -q 'area 12' || { echo "om31: trait-object edge wrong"; printf '%s\n' "$OUT"; exit 1; }
printf '%s\n' "$OUT" | grep -q 'done' || { echo "om31: final output wrong"; printf '%s\n' "$OUT"; exit 1; }

echo "om31-prune-check: PASS"

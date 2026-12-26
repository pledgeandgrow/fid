#!/usr/bin/env bash
# OM85: reachability and optimization mode are inputs to IR-unit object keys.
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
FID=${FID:-release/fid-dev.exe}
case "$FID" in /*|?:*) ;; *) FID="$ROOT/$FID" ;; esac
export CC=${CC:-zig cc}
export FID_HOME=${FID_HOME:-$ROOT}
if [ -n "${KEEP:-}" ]; then
    TMP="$KEEP"
    mkdir -p "$TMP"
    echo "work files kept in $TMP"
else
    TMP=$(mktemp -d "${TMPDIR:-/tmp}/om85.XXXXXX")
    trap 'rm -rf "$TMP"' EXIT
fi
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }
mkdir -p "$TMP/app"
cat > "$TMP/app/lib.fd" <<'EOF'
module lib;
pub fn om85_live(x: i64) -> i64 {
    val y: i64 = x * 2;
    return y + 0;
}
pub fn om85_dead() -> i64 {
    return 100;
}
EOF
cat > "$TMP/app/main.fd" <<'EOF'
use lib;
fn main() -> i64 {
    println(om85_live(21));
    return 0;
}
EOF
inc_build() {
    (cd "$TMP/app" && FIDES_INC_DEBUG=1 "$FID" ccompile main.fd --inc --cc-opt 2 -o app.exe > "$1" 2>&1)
}
ref_out() {
    (cd "$TMP/app" && "$FID" ccompile main.fd --no-cache --cc-opt 2 -o ref.exe > ref.log 2>&1) || return 1
    (cd "$TMP/app" && ./ref.exe 2>&1)
}
inc_out() { (cd "$TMP/app" && ./app.exe 2>&1); }
libc() { ls "$TMP/app/app.fides-tu"/*_lib.c 2>/dev/null | head -1; }
libo() { ls "$TMP/app/app.fides-tu"/*_lib.o 2>/dev/null | head -1; }
pruned_sum=""

if inc_build "$TMP/cold.log"; then
    if [ "$(inc_out)" = 42 ] && [ "$(inc_out)" = "$(ref_out)" ]; then
        ok "cold --inc output matches single-TU output (42)"
    else
        bad "cold incremental/single-TU behavior differs"
    fi
    unit=$(libc)
    if [ -n "$unit" ] && grep -q 'om85_live' "$unit" && ! grep -q 'om85_dead' "$unit"; then
        ok "dead lib code is absent from the incremental unit and its object"
    else
        bad "dead lib code survived in ${unit:-no unit}"
    fi
else
    bad "cold --inc build failed"
    tail -20 "$TMP/cold.log"
fi

# An unreachable body is not in any unit's IR or key. Its edit changes no object.
sed -i 's/return 100;/return 200;/' "$TMP/app/lib.fd"
if inc_build "$TMP/dead-edit.log"; then
    if grep -qE 'is up to date|C translation unchanged|All [0-9]+ units up to date' "$TMP/dead-edit.log" && ! grep -qE '^Compiling [1-9]' "$TMP/dead-edit.log"; then
        ok "dead-only source edit reuses every unit object"
    else
        bad "dead-only edit rebuilt a unit: $(grep -E '^Compiling|^All|up to date|unchanged' "$TMP/dead-edit.log" | tr '\n' ' ')"
    fi
    [ "$(inc_out)" = 42 ] || bad "output changed after dead-only edit"
else
    bad "build after dead-only edit failed"
fi

# A live body edit rebuilds lib only, not core or main, and matches a fresh build.
sed -i 's/return y + 0;/return y + 1;/' "$TMP/app/lib.fd"
if inc_build "$TMP/live-edit.log"; then
    line=$(grep -E '^Compiling [0-9]+ of [0-9]+ units' "$TMP/live-edit.log" || true)
    if echo "$line" | grep -qE ': lib$'; then
        ok "live body edit rebuilds exactly lib ($line)"
    else
        bad "live edit rebuild set: '$line'"
    fi
    if [ "$(inc_out)" = 43 ] && [ "$(inc_out)" = "$(ref_out)" ]; then
        ok "live edit output matches single-TU output (43)"
        pruned_sum=$(sha256sum "$(libo)" | cut -d' ' -f1)
    else
        bad "live edit incremental/single-TU behavior differs"
    fi
else
    bad "build after live body edit failed"
fi

# Disabling reachability must not reuse the pruned stamp or objects: the control
# unit now contains om85_dead. Returning to the default must restore the exact
# pruned object. A cache hit does not rewrite the scratch .c file, so the object
# hash (not that stale text) identifies what the link actually used.
if (cd "$TMP/app" && FID_C_REACH=0 FID_C_PRUNE=0 FIDES_INC_DEBUG=1 "$FID" ccompile main.fd --inc --cc-opt 2 -o app.exe > "$TMP/whole.log" 2>&1); then
    unit=$(libc)
    if ! grep -q 'is up to date' "$TMP/whole.log" && [ -n "$unit" ] && grep -q 'om85_dead' "$unit"; then
        ok "whole-program mode invalidates pruned units and emits the dead control"
    else
        bad "whole-program mode reused pruned output or omitted its control"
    fi
    [ "$(inc_out)" = 43 ] || bad "whole-program incremental output differs"
else
    bad "whole-program --inc build failed"
    tail -20 "$TMP/whole.log"
fi
if inc_build "$TMP/pruned-again.log"; then
    restored_sum=$(sha256sum "$(libo)" | cut -d' ' -f1)
    if [ -n "$pruned_sum" ] && [ "$restored_sum" = "$pruned_sum" ] && [ "$(inc_out)" = 43 ]; then
        ok "returning to pruning restores the exact pruned object and behavior"
    else
        bad "returning to pruning selected the wrong object (want=$pruned_sum got=$restored_sum)"
        grep -E '^Compiling|^All|up to date|unchanged' "$TMP/pruned-again.log" | head -10
    fi
else
    bad "return to pruned --inc build failed"
fi

# The C mid-end is another unit-key input. Its build must not be satisfied by
# the non-iropt stamp; switching back reuses the matching original objects.
if (cd "$TMP/app" && FID_C_IROPT=1 FIDES_INC_DEBUG=1 "$FID" ccompile main.fd --inc --cc-opt 2 -o app.exe > "$TMP/iropt.log" 2>&1); then
    if ! grep -q 'is up to date' "$TMP/iropt.log" && [ "$(inc_out)" = 43 ]; then
        ok "FID_C_IROPT=1 invalidates non-iropt units with identical behavior"
    else
        bad "optimizer-mode key collision or behavior change"
    fi
else
    bad "FID_C_IROPT=1 --inc build failed"
    tail -20 "$TMP/iropt.log"
fi
if inc_build "$TMP/iropt-off.log"; then
    if ! grep -q 'is up to date' "$TMP/iropt-off.log" && [ "$(inc_out)" = 43 ]; then
        ok "returning to FID_C_IROPT=0 selects the non-iropt unit cache"
    else
        bad "returning to non-iropt mode reused the wrong stamp"
    fi
else
    bad "return to non-iropt --inc build failed"
fi

if [ "$fails" = 0 ]; then
    echo "om85-incremental-pruning-check: PASS"
    exit 0
fi
echo "om85-incremental-pruning-check: $fails FAILED"
exit 1

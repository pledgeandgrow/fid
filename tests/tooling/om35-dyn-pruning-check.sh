#!/usr/bin/env bash
# OM35: current-source closed-world dyn pruning and open-entry fallbacks.
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
FID=${FID:-release/fid.exe}
case "$FID" in /*|[A-Za-z]:*) ;; *) FID="$ROOT/$FID" ;; esac
CC=${CC:-zig cc}
TARGET=${TARGET:-}
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) HOST=windows ;; Linux) HOST=linux ;; *) HOST=other ;; esac
if [ -z "$TARGET" ]; then
    case "$HOST" in windows) TARGET=x86_64-windows ;; linux) TARGET=x86_64-linux ;; esac
fi
case "$TARGET" in *windows*) X=.exe ;; *) X="" ;; esac
TMP=${TMPDIR:-/tmp}/fid-om35-$$
mkdir -p "$TMP" || exit 1
trap 'rm -rf "$TMP"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }
run_exe() {
    if [ "$TARGET" = x86_64-linux ] && [ "$HOST" = windows ]; then
        local p
        p=$(cygpath -m "$1")
        wsl.exe -e bash -c 'p=$(wslpath -a "$1"); cd "$(dirname "$p")"; exec "./$(basename "$p")"' _ "$p"
    else
        "$1"
    fi
}

if OM35_C_OUT="$TMP/om35.c" "$FID" run tests/tooling/om35_dyn_pruning_unit.fd \
        > "$TMP/unit.out" 2>&1; then
    cat "$TMP/unit.out"
    ok "unused impl/layout omitted; open entry modes stay conservative"
else
    bad "current-source dyn pruning unit"
    head -20 "$TMP/unit.out"
fi

link_gc=()
case "$TARGET" in
    *windows*) link_gc=(-lws2_32) ;;
    *linux*|*freebsd*|*openbsd*|*android*) link_gc=(-Wl,--gc-sections) ;;
esac
if [ -f "$TMP/om35.c" ]; then
    if $CC -O2 -ffunction-sections -fdata-sections "$TMP/om35.c" "${link_gc[@]}" \
            -o "$TMP/om35$X" > "$TMP/cc.out" 2>&1; then
        "$FID" run tests/tooling/om35_dyn_pruning.fd > "$TMP/run.out" 2>&1
        rr=$?
        run_exe "$TMP/om35$X" > "$TMP/c.out" 2>&1
        cr=$?
        if [ $rr -eq $cr ] && cmp -s "$TMP/run.out" "$TMP/c.out"; then
            ok "pruned dynamic dispatch matches fid run"
        else
            bad "pruned dynamic dispatch differs (C $cr, run $rr)"
            diff "$TMP/run.out" "$TMP/c.out" | head -12
        fi
    else
        bad "generated dyn C did not compile"
        grep -E -B 2 -A 2 'error:|undefined reference|ld:' "$TMP/cc.out" || tail -40 "$TMP/cc.out"
        cp "$TMP/om35.c" build/integration-gates/om35-failed.c
        cp "$TMP/cc.out" build/integration-gates/om35-failed-cc.log
    fi
fi

echo "om35-dyn-pruning-check: $fails failed"
exit $fails

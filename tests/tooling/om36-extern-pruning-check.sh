#!/usr/bin/env bash
# OM36: current-source C emission prunes dead FFI while live headers/libraries
# and qsort/bsearch callbacks retain their behavior in the compiled program.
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
TMP=${TMPDIR:-/tmp}/fid-om36-$$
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

if OM36_C_OUT="$TMP/om36.c" "$FID" run tests/tooling/om36_extern_pruning_unit.fd \
        > "$TMP/unit.out" 2>&1; then
    cat "$TMP/unit.out"
    ok "current-source dead extern/header/library pruning"
else
    bad "current-source extern pruning unit"
    head -20 "$TMP/unit.out"
fi

# Word splitting is intentional: CC may include a target wrapper and arguments.
# Section GC also drops unused handwritten runtime shims from this directly
# generated unit module; normal CLI compilation supplies their Fides bodies.
link_gc=(-lm)
case "$TARGET" in
    *windows*) link_gc=(-lws2_32) ;;
    *linux*|*freebsd*|*openbsd*|*android*) link_gc=(-Wl,--gc-sections -lm) ;;
esac
if [ -f "$TMP/om36.c" ]; then
    if $CC -O2 -ffunction-sections -fdata-sections "$TMP/om36.c" "${link_gc[@]}" \
            -o "$TMP/om36$X" > "$TMP/cc.out" 2>&1; then
        # fid run has no native sqrt FFI. print() deliberately adds no newline.
        printf '5\n432103' > "$TMP/expected.out"
        run_exe "$TMP/om36$X" > "$TMP/c.out" 2>&1
        cr=$?
        if [ $cr -eq 0 ] && cmp -s "$TMP/expected.out" "$TMP/c.out"; then
            ok "compiled live FFI and C callbacks produce exact output"
        else
            bad "compiled FFI behavior differs (exit $cr)"
            diff "$TMP/expected.out" "$TMP/c.out" | head -12
        fi
    else
        bad "generated C did not compile"
        grep -E -B 2 -A 2 'error:|undefined reference|ld:' "$TMP/cc.out" || tail -40 "$TMP/cc.out"
        cp "$TMP/om36.c" build/integration-gates/om36-failed.c
        cp "$TMP/cc.out" build/integration-gates/om36-failed-cc.log
    fi
fi

echo "om36-extern-pruning-check: $fails failed"
exit $fails

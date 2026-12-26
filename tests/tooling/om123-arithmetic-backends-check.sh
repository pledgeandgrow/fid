#!/usr/bin/env bash
# OM123: arithmetic lattice differential gate. Generated C and the Linux
# machine-layer binary run in WSL; pe_ir runs on the Windows host.
set -u
export MSYS_NO_PATHCONV=1
FID=${1:-release/fid.exe}
P=tests/midend/om123_arithmetic_semantics.fd
OUT=build/om123-arithmetic-backends
mkdir -p "$OUT"
fails=0

ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

if ! wsl.exe -e sh -c 'command -v gcc >/dev/null' 2>/dev/null; then
    echo "FAIL OM123 needs WSL with gcc for the generated-C lane"
    exit 1
fi
LINROOT=$(wsl.exe -e wslpath -a "$(cygpath -m "$PWD")" | tr -d '\r')

"$FID" run "$P" > "$OUT/run.out" 2> "$OUT/run.err" || bad "interpreter normal run"
if ! "$FID" dump-c "$P" > "$OUT/program.c" 2> "$OUT/dump-c.err"; then
    bad "dump-c"
fi
if ! wsl.exe -e sh -c "cd '$LINROOT' && gcc -std=c11 -O2 '$OUT/program.c' -o '$OUT/c-linux'" > "$OUT/c.build" 2>&1; then
    bad "generated-C compilation"
fi
if ! "$FID" emit "$P" --target x86_64-windows -o "$OUT/pe.exe" > "$OUT/pe.build" 2>&1; then
    bad "pe_ir build"
fi
if ! "$FID" emit "$P" --nat --target x86_64-linux -o "$OUT/nat-linux" > "$OUT/nat.build" 2>&1; then
    bad "native Linux build"
fi

run_lane() {
    local lane=$1 mode=$2
    case $lane in
        run) "$FID" run "$P" "$mode" > "$OUT/$lane-$mode.out" 2> "$OUT/$lane-$mode.err" ;;
        c) wsl.exe -e "$LINROOT/$OUT/c-linux" "$mode" > "$OUT/$lane-$mode.out" 2> "$OUT/$lane-$mode.err" ;;
        pe) "$OUT/pe.exe" "$mode" > "$OUT/$lane-$mode.out" 2> "$OUT/$lane-$mode.err" ;;
        nat) wsl.exe -e "$LINROOT/$OUT/nat-linux" "$mode" > "$OUT/$lane-$mode.out" 2> "$OUT/$lane-$mode.err" ;;
    esac
}

for lane in run c pe nat; do
    if [ "$lane" != run ]; then
        run_lane "$lane" normal
        st=$?
        if [ $st -ne 0 ]; then
            bad "$lane normal run (status $st)"
        elif ! diff -q --strip-trailing-cr "$OUT/run.out" "$OUT/$lane-normal.out" >/dev/null; then
            bad "$lane normal output differs"
        else
            ok "$lane normal output matches interpreter"
        fi
    fi
    run_lane "$lane" overflow
    st=$?
    if [ $st -eq 0 ]; then
        bad "$lane checked overflow did not panic"
    elif ! grep -q -i 'overflow' "$OUT/$lane-overflow.err"; then
        bad "$lane checked overflow message missing"
    else
        ok "$lane checked overflow retained"
    fi
    run_lane "$lane" divzero
    st=$?
    if [ $st -eq 0 ]; then
        bad "$lane wrapping division by zero did not panic"
    elif ! grep -q -i 'division by zero' "$OUT/$lane-divzero.err"; then
        bad "$lane division-by-zero message missing"
    else
        ok "$lane wrapping division-by-zero retained"
    fi
done

if [ $fails -ne 0 ]; then
    echo "om123 arithmetic backends: $fails failure(s)"
    exit 1
fi
echo "om123 arithmetic backends: PASS"

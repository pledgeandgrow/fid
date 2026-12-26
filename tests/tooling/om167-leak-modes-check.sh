#!/usr/bin/env bash
# OM167: ordinary generated C has no active leak bookkeeping and every
# ordinary native runtime is silent; --leaks selects the exact instrumented
# allocator/report on each backend.
set -u
export MSYS_NO_PATHCONV=1
FID=${1:-release/fid.exe}
P=tests/midend/om167_leak_modes.fd
OUT=build/om167-leak-modes
mkdir -p "$OUT"
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

if ! wsl.exe -e sh -c 'command -v gcc >/dev/null' 2>/dev/null; then
    echo "FAIL OM167 needs WSL with gcc for the generated-C lane"
    exit 1
fi
LINROOT=$(wsl.exe -e wslpath -a "$(cygpath -m "$PWD")" | tr -d '\r')

"$FID" dump-c "$P" > "$OUT/plain.c" 2> "$OUT/plain-dump.err" || bad "ordinary dump-c"
if grep -q -E '^#define[[:space:]]+P_LEAKS[[:space:]]+1' "$OUT/plain.c"; then
    bad "ordinary C activates P_LEAKS"
else
    ok "ordinary C omits active P_LEAKS bookkeeping"
fi
# dump-c emits the configurable runtime; ccompile --leaks supplies this same
# P_LEAKS definition. Provide it explicitly for the standalone WSL C build.
if ! wsl.exe -e sh -c "cd '$LINROOT' && gcc -std=c11 -O2 '$OUT/plain.c' -o '$OUT/c-plain' && gcc -std=c11 -O2 -DP_LEAKS=1 '$OUT/plain.c' -o '$OUT/c-leaks'" > "$OUT/c.build" 2>&1; then
    bad "generated-C mode builds"
fi
for mode in plain leaks; do
    extra=""
    if [ "$mode" = leaks ]; then extra="--leaks"; fi
    if ! "$FID" emit "$P" --target x86_64-windows $extra -o "$OUT/pe-$mode.exe" > "$OUT/pe-$mode.build" 2>&1; then
        bad "pe_ir $mode build"
    fi
    if ! "$FID" emit "$P" --nat --target x86_64-linux $extra -o "$OUT/nat-$mode" > "$OUT/nat-$mode.build" 2>&1; then
        bad "native Linux $mode build"
    fi
done

run_lane() {
    local lane=$1 mode=$2
    case $lane in
        c) wsl.exe -e "$LINROOT/$OUT/c-$mode" > "$OUT/$lane-$mode.out" 2> "$OUT/$lane-$mode.err" ;;
        pe) "$OUT/pe-$mode.exe" > "$OUT/$lane-$mode.out" 2> "$OUT/$lane-$mode.err" ;;
        nat) wsl.exe -e "$LINROOT/$OUT/nat-$mode" > "$OUT/$lane-$mode.out" 2> "$OUT/$lane-$mode.err" ;;
    esac
}

for lane in c pe nat; do
    for mode in plain leaks; do
        run_lane "$lane" "$mode"
        st=$?
        if [ $st -ne 0 ]; then
            bad "$lane $mode status $st"
            continue
        fi
        if ! grep -q -x 'released 3' "$OUT/$lane-$mode.out"; then
            bad "$lane $mode program output"
        fi
        if [ "$mode" = plain ]; then
            if grep -q 'fid --leaks' "$OUT/$lane-$mode.err"; then
                bad "$lane ordinary run printed leak bookkeeping"
            else
                ok "$lane ordinary run has no leak report"
            fi
        else
            if grep -q 'fid --leaks: every block was freed' "$OUT/$lane-$mode.err"; then
                ok "$lane instrumented leak report is exact"
            else
                bad "$lane instrumented report missing"
            fi
        fi
    done
    if ! diff -q --strip-trailing-cr "$OUT/$lane-plain.out" "$OUT/$lane-leaks.out" >/dev/null; then
        bad "$lane instrumentation changed program output"
    fi
done

# A clean report proves teardown; the directed leaky program also proves that
# instrumentation still retains the exact outstanding-block accounting.
LEAKY=tests/nattools/pe_leaks_leaky.fd
if "$FID" emit "$LEAKY" --target x86_64-windows --leaks -o "$OUT/pe-leaky.exe" > "$OUT/pe-leaky.build" 2>&1; then
    "$OUT/pe-leaky.exe" > "$OUT/pe-leaky.out" 2> "$OUT/pe-leaky.err"
    if grep -q -F 'fid --leaks: 2 block(s), 128 bytes, never freed' "$OUT/pe-leaky.err" \
            && grep -q -E '128 bytes in +2 block\(s\): (leak_here|main)' "$OUT/pe-leaky.err"; then
        ok "instrumented pe_ir retains exact leaked-block accounting"
    else
        bad "instrumented pe_ir leaked-block accounting differs"
    fi
else
    bad "instrumented pe_ir leaky build"
fi

if [ $fails -ne 0 ]; then
    echo "om167 leak modes: $fails failure(s)"
    exit 1
fi
echo "om167 leak modes: PASS"

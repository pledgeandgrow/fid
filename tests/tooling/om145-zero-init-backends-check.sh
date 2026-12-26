#!/usr/bin/env bash
# OM145: run the real CFG zero-init pass fixtures on every local backend.
set -u
export MSYS_NO_PATHCONV=1
FID=${1:-release/fid-dev.exe}
P=tests/tooling/om145_zero_init_cfg_unit.fd
OUT=build/om145-zero-init-backends
mkdir -p "$OUT"
fails=0

ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

if ! wsl.exe -e sh -c 'command -v gcc >/dev/null' 2>/dev/null; then
    echo "FAIL OM145 needs WSL with gcc for the generated-C lane"
    exit 1
fi
LINROOT=$(wsl.exe -e wslpath -a "$(cygpath -m "$PWD")" | tr -d '\r')

if "$FID" run "$P" > "$OUT/run.out" 2> "$OUT/run.err"; then
    ok "interpreter build and run"
else
    bad "interpreter build and run"
fi
if "$FID" dump-c "$P" --target x86_64-linux > "$OUT/program.c" 2> "$OUT/dump-c.err"; then
    ok "Linux C generation"
else
    bad "Linux C generation"
fi
if wsl.exe -e sh -c "cd '$LINROOT' && gcc -std=c11 -O2 '$OUT/program.c' -o '$OUT/c-linux' -lm -lpthread" > "$OUT/c.build" 2>&1; then
    ok "generated-C compilation"
else
    bad "generated-C compilation"
fi
if FID_PE_PAR=0 FID_VERIFY=1 "$FID" emit "$P" --target x86_64-windows -o "$OUT/pe.exe" > "$OUT/pe.build" 2>&1; then
    ok "pe_ir build with IR verification"
else
    bad "pe_ir build with IR verification"
fi
if FID_VERIFY=1 "$FID" emit "$P" --nat --target x86_64-linux -o "$OUT/nat-linux" > "$OUT/nat.build" 2>&1; then
    ok "Linux machine-layer build with IR verification"
else
    bad "Linux machine-layer build with IR verification"
fi

run_lane() {
    local lane=$1
    case $lane in
        c) wsl.exe -e "$LINROOT/$OUT/c-linux" > "$OUT/$lane.out" 2> "$OUT/$lane.err" ;;
        pe) "$OUT/pe.exe" > "$OUT/$lane.out" 2> "$OUT/$lane.err" ;;
        nat) wsl.exe -e "$LINROOT/$OUT/nat-linux" > "$OUT/$lane.out" 2> "$OUT/$lane.err" ;;
    esac
}
for lane in c pe nat; do
    if run_lane "$lane" && diff -q --strip-trailing-cr "$OUT/run.out" "$OUT/$lane.out" >/dev/null; then
        ok "$lane output matches interpreter"
    else
        bad "$lane output or exit status differs"
    fi
done

if [ "$fails" -eq 0 ] && grep -qx 'om145 zero-init CFG unit: PASS' "$OUT/run.out"; then
    echo "om145 zero-init backends: PASS"
    exit 0
fi
[ "$fails" -ne 0 ] || bad "interpreter did not report the unit PASS marker"
echo "om145 zero-init backends: $fails failure(s)"
exit 1

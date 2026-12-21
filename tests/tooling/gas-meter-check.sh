#!/bin/bash
# gas-meter-check.sh — 0015: runtime gas metering on every backend.
#
# Metering on (the default; FID_GAS_METER unset or not "0"):
#   tests/bootstrap/test_gas_meter.fd           within budget: prints
#       "79800" and "ok", exit 0.
#   tests/bootstrap/test_gas_meter_exceed_fail.fd  over budget: prints
#       "before", panics "gas budget exhausted in count_up", exit != 0,
#       "never" never printed.
#   on: run (fid run), ccompile, emit, emit --nat (build, then run).
# Metering off (FID_GAS_METER=0): both programs are compile errors again —
# the FC41 gas error ("cost has no static bound") — on every backend.
#
# Usage: FID=<compiler> tests/tooling/gas-meter-check.sh
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${FID:-release/fid.exe}"
OUT=$(mktemp -d)
bad=0
within_expected="$(printf '79800\nok')"

check_exceed_out() { # <label> <out> <rc>
    local out="$2" rc="$3" why=""
    case "$out" in *before*) ;; *) why="$why no-'before'";; esac
    case "$out" in *"gas budget exhausted in count_up"*) ;; *) why="$why no-gas-panic";; esac
    case "$out" in *never*) why="$why 'never'-printed";; esac
    if [ "$rc" -eq 0 ]; then why="$why exit-0"; fi
    if [ -z "$why" ]; then
        echo "ok    $1: over budget panics (rc $rc)"
    else
        echo "FAIL  $1 exceed:$why [$(echo "$out" | tail -3 | tr '\n' ' ')]"; bad=$((bad + 1))
    fi
}

# --- metering on -------------------------------------------------------------
out=$("$FID" run tests/bootstrap/test_gas_meter.fd 2>&1); rc=$?
if [ "$rc" -eq 0 ] && [ "$out" = "$within_expected" ]; then
    echo "ok    run: within budget"
else
    echo "FAIL  run within budget (rc $rc): [$out]"; bad=$((bad + 1))
fi
out=$("$FID" run tests/bootstrap/test_gas_meter_exceed_fail.fd 2>&1); rc=$?
check_exceed_out "run" "$out" "$rc"

build_and_check() { # <label> <fid subcommand...>
    local label="$1"; shift
    local exe="$OUT/gm-$label.exe" out rc
    rm -f "$exe"
    if ! "$FID" "$@" tests/bootstrap/test_gas_meter.fd -o "$exe" > "$OUT/gm-$label.build" 2>&1; then
        echo "FAIL  $label build (within): $(tail -2 "$OUT/gm-$label.build" | tr '\n' ' ')"; bad=$((bad + 1))
        return
    fi
    out=$("$exe" 2>&1); rc=$?
    if [ "$rc" -eq 0 ] && [ "$out" = "$within_expected" ]; then
        echo "ok    $label: within budget"
    else
        echo "FAIL  $label within budget (rc $rc): [$out]"; bad=$((bad + 1))
    fi
    rm -f "$exe"
    if ! "$FID" "$@" tests/bootstrap/test_gas_meter_exceed_fail.fd -o "$exe" > "$OUT/gm-$label.build2" 2>&1; then
        echo "FAIL  $label build (exceed): $(tail -2 "$OUT/gm-$label.build2" | tr '\n' ' ')"; bad=$((bad + 1))
        return
    fi
    out=$("$exe" 2>&1); rc=$?
    check_exceed_out "$label" "$out" "$rc"
    rm -f "$exe"
}

build_and_check ccompile ccompile
build_and_check emit emit
build_and_check nat emit --nat

# --- metering off: the FC41 gas error returns, on every backend --------------
export FID_GAS_METER=0
for spec in "run|run" "ccompile|ccompile" "emit|emit" "nat|emit --nat"; do
    label="${spec%%|*}"; cmd="${spec#*|}"
    if [ "$label" = "run" ]; then
        for f in test_gas_meter test_gas_meter_exceed_fail; do
            out=$("$FID" run "tests/bootstrap/$f.fd" 2>&1); rc=$?
            if [ "$rc" -ne 0 ] && echo "$out" | grep -q "Gas error"; then
                echo "ok    off/run: $f is a compile error"
            else
                echo "FAIL  off/run $f: expected a Gas error compile failure, rc $rc [$(echo "$out" | tail -2 | tr '\n' ' ')]"; bad=$((bad + 1))
            fi
        done
    else
        for f in test_gas_meter test_gas_meter_exceed_fail; do
            exe="$OUT/gm-off-$label.exe"
            rm -f "$exe"
            # shellcheck disable=SC2086
            if "$FID" $cmd "tests/bootstrap/$f.fd" -o "$exe" > "$OUT/gm-off-$label.log" 2>&1; then
                echo "FAIL  off/$label: $f built (metering off!)"; bad=$((bad + 1))
            elif grep -q "Gas error" "$OUT/gm-off-$label.log"; then
                echo "ok    off/$label: $f is a compile error"
            else
                echo "FAIL  off/$label $f: failed but not with a Gas error: $(tail -2 "$OUT/gm-off-$label.log" | tr '\n' ' ')"; bad=$((bad + 1))
            fi
            rm -f "$exe"
        done
    fi
done
unset FID_GAS_METER

rm -rf "$OUT"
echo "gas-meter-check: $bad failure(s)"
[ "$bad" -eq 0 ]
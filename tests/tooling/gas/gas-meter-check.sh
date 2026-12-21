#!/bin/bash
# gas-meter-check.sh — 0015: runtime gas metering on every backend.
#
# Metering is OFF by default (proposal 0015 is not adopted; conformance
# s11_gas_nonliteral_loop_rejected.fd codifies the FC41 rejection). This
# script runs the two fixture programs with FID_GAS_METER=1 (on) and with
# the variable unset (off), on run, ccompile, emit and emit --nat:
#
# ON  (FID_GAS_METER=1):
#   test_gas_meter.fd             within budget: prints "79800" and "ok",
#                                 exit 0.
#   test_gas_meter_exceed_fail.fd over budget: prints "before", panics
#                                 "gas budget exhausted in count_up",
#                                 exit != 0, "never" never printed.
# OFF (unset, or =0): both programs are compile errors — the FC41 gas
#   error ("cost has no static bound") — on every backend.
#
# Usage: FID=<compiler> tests/tooling/gas/gas-meter-check.sh
set -u
cd "$(dirname "$0")/../../.." || exit 1
FID="${FID:-release/fid.exe}"
HERE="tests/tooling/gas"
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

check_gas_error() { # <label> <out> <rc>
    local out="$2" rc="$3"
    if [ "$rc" -ne 0 ] && echo "$out" | grep -q "Gas error"; then
        echo "ok    $1: FC41 gas error (metering off)"
    else
        echo "FAIL  $1: expected a Gas error compile failure, rc $rc [$(echo "$out" | tail -2 | tr '\n' ' ')]"; bad=$((bad + 1))
    fi
}

# --- metering ON -------------------------------------------------------------
export FID_GAS_METER=1
out=$("$FID" run "$HERE/test_gas_meter.fd" 2>&1); rc=$?
if [ "$rc" -eq 0 ] && [ "$out" = "$within_expected" ]; then
    echo "ok    run: within budget"
else
    echo "FAIL  run within budget (rc $rc): [$out]"; bad=$((bad + 1))
fi
out=$("$FID" run "$HERE/test_gas_meter_exceed_fail.fd" 2>&1); rc=$?
check_exceed_out "run" "$out" "$rc"

build_and_check() { # <label> <fid subcommand...>
    local label="$1"; shift
    local exe="$OUT/gm-$label.exe" out rc
    rm -f "$exe"
    if ! "$FID" "$@" "$HERE/test_gas_meter.fd" -o "$exe" > "$OUT/gm-$label.build" 2>&1; then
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
    if ! "$FID" "$@" "$HERE/test_gas_meter_exceed_fail.fd" -o "$exe" > "$OUT/gm-$label.build2" 2>&1; then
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

# --- metering OFF: the FC41 gas error is the rule again ----------------------
unset FID_GAS_METER
for spec in "run|run" "ccompile|ccompile" "emit|emit" "nat|emit --nat"; do
    label="${spec%%|*}"; cmd="${spec#*|}"
    for f in test_gas_meter test_gas_meter_exceed_fail; do
        if [ "$label" = "run" ]; then
            out=$("$FID" run "$HERE/$f.fd" 2>&1); rc=$?
            check_gas_error "off/run $f" "$out" "$rc"
        else
            exe="$OUT/gm-off-$label.exe"
            rm -f "$exe"
            # shellcheck disable=SC2086
            if "$FID" $cmd "$HERE/$f.fd" -o "$exe" > "$OUT/gm-off-$label.log" 2>&1; then
                echo "FAIL  off/$label $f: built (metering is off by default!)"; bad=$((bad + 1))
            else
                check_gas_error "off/$label $f" "$(cat "$OUT/gm-off-$label.log")" 1
            fi
            rm -f "$exe"
        fi
    done
done

# --- metering explicitly off (=0) behaves like unset -------------------------
export FID_GAS_METER=0
out=$("$FID" run "$HERE/test_gas_meter_exceed_fail.fd" 2>&1); rc=$?
check_gas_error "off0/run exceed" "$out" "$rc"
unset FID_GAS_METER

rm -rf "$OUT"
echo "gas-meter-check: $bad failure(s)"
[ "$bad" -eq 0 ]
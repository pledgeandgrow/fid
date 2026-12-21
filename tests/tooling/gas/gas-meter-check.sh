#!/bin/bash
# gas-meter-check.sh — 0015: runtime gas metering on every backend.
#
# Metering is OFF by default (proposal 0015 is not adopted; conformance
# s11_gas_nonliteral_loop_rejected.fd codifies the FC41 rejection). This
# script runs the fixtures with FID_GAS_METER=1 (on) and with the variable
# unset (off):
#
# ON  (FID_GAS_METER=1):
#   test_gas_meter.fd               within budget: prints "79800" and "ok",
#                                   exit 0 (run, ccompile, emit, --nat).
#   test_gas_meter_exceed_fail.fd   over budget: prints "before", panics
#                                   "gas budget exhausted in count_up",
#                                   exit != 0, "never" never printed (all
#                                   four backends).
#   test_gas_method_exceed_fail.fd  an impl method meters under its
#                                   Type_method name: panics "gas budget
#                                   exhausted in Counter_scan" (all four).
#   test_gas_closure_limit.fd       the documented closure limit: outer(400)
#                                   completes ("1200" — the closure's 1200
#                                   iterations run unmetered), then outer's
#                                   own loop panics "gas budget exhausted in
#                                   outer" (run backend; behavior pin).
# OFF (unset, or =0): the FC41 gas error ("cost has no static bound") on
#   every backend, every fixture.
#
# Usage: FID=<compiler> tests/tooling/gas/gas-meter-check.sh
set -u
cd "$(dirname "$0")/../../.." || exit 1
FID="${FID:-release/fid.exe}"
HERE="tests/tooling/gas"
OUT=$(mktemp -d)
bad=0
within_expected="$(printf '79800\nok')"

check_panic_out() { # <label> <out> <rc> <panic-substring>
    local out="$2" rc="$3" why=""
    case "$out" in *before*) ;; *) why="$why no-'before'";; esac
    case "$out" in *"$4"*) ;; *) why="$why no-panic[$4]";; esac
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

build_and_check() { # <label> <file> <panic-substring> <fid subcommand...>
    local label="$1" file="$2" msg="$3"; shift 3
    local exe="$OUT/gm-$label.exe" out rc
    rm -f "$exe"
    if ! "$FID" "$@" "$file" -o "$exe" > "$OUT/gm-$label.build" 2>&1; then
        echo "FAIL  $label build: $(tail -2 "$OUT/gm-$label.build" | tr '\n' ' ')"; bad=$((bad + 1))
        return
    fi
    out=$("$exe" 2>&1); rc=$?
    check_panic_out "$label" "$out" "$rc" "$msg"
    rm -f "$exe"
}

out=$("$FID" run "$HERE/test_gas_meter_exceed_fail.fd" 2>&1); rc=$?
check_panic_out "run" "$out" "$rc" "gas budget exhausted in count_up"
out=$("$FID" run "$HERE/test_gas_method_exceed_fail.fd" 2>&1); rc=$?
check_panic_out "run-method" "$out" "$rc" "gas budget exhausted in Counter_scan"
# the closure fixture: stdout "before\n1200" then the panic; "never" absent
out=$("$FID" run "$HERE/test_gas_closure_limit.fd" 2>&1); rc=$?
why=""
case "$out" in *"before"*) ;; *) why="$why no-'before'";; esac
case "$out" in *1200*) ;; *) why="$why no-1200";; esac
case "$out" in *"gas budget exhausted in outer"*) ;; *) why="$why no-panic[outer]";; esac
case "$out" in *never*) why="$why 'never'-printed";; esac
if [ "$rc" -eq 0 ]; then why="$why exit-0"; fi
if [ -z "$why" ]; then
    echo "ok    run-closure: limit pinned, own loop panics (rc $rc)"
else
    echo "FAIL  run-closure:$why [$(echo "$out" | tail -3 | tr '\n' ' ')]"; bad=$((bad + 1))
fi

build_and_check ccompile "$HERE/test_gas_meter_exceed_fail.fd" "gas budget exhausted in count_up" ccompile
build_and_check ccompile-m "$HERE/test_gas_method_exceed_fail.fd" "gas budget exhausted in Counter_scan" ccompile
build_and_check emit "$HERE/test_gas_meter_exceed_fail.fd" "gas budget exhausted in count_up" emit
build_and_check emit-m "$HERE/test_gas_method_exceed_fail.fd" "gas budget exhausted in Counter_scan" emit
build_and_check nat "$HERE/test_gas_meter_exceed_fail.fd" "gas budget exhausted in count_up" emit --nat
build_and_check nat-m "$HERE/test_gas_method_exceed_fail.fd" "gas budget exhausted in Counter_scan" emit --nat

# --- metering OFF: the FC41 gas error is the rule again ----------------------
unset FID_GAS_METER
for spec in "run|run" "ccompile|ccompile" "emit|emit" "nat|emit --nat"; do
    label="${spec%%|*}"; cmd="${spec#*|}"
    for f in test_gas_meter test_gas_meter_exceed_fail test_gas_method_exceed_fail test_gas_closure_limit; do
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
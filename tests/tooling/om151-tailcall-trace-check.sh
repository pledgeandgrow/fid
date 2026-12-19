#!/usr/bin/env bash
# OM151: recursion and panic traces at optimized and preserved tail calls.
# Run from the repository root:
#   FID=release/fid.exe bash tests/tooling/om151-tailcall-trace-check.sh
# BACKENDS defaults to "run emit nat"; add c with a working C compiler.
set -u
FID=${FID:-release/fid.exe}
BACKENDS=${BACKENDS:-run emit nat}
CC=${CC:-zig cc}
export CC
P=tests/tooling/om151_tailcall_panic.fd
D=$(mktemp -d ./build/om151-tailcall.XXXXXX) || exit 1
D=${D#./}
trap 'rm -rf "$D"' EXIT
fails=0

line_of() {
    grep -nF "$1" "$P" | cut -d: -f1
}
panic_line=$(line_of "// panic here")
tail_line=$(line_of "// tail call here")
keep_line=$(line_of "// non-tail call here")
main_tail_line=$(line_of "// main tail call here")
main_keep_line=$(line_of "// main keep call here")

has() {
    if tr -d '\r' < "$2" | grep -qF -- "$3"; then
        echo "ok   $1"
    else
        echo "FAIL $1: missing: $3"
        sed 's/^/       | /' "$2" | head -16
        fails=$((fails + 1))
    fi
}
hasnt() {
    if tr -d '\r' < "$2" | grep -qF -- "$3"; then
        echo "FAIL $1: unexpectedly present: $3"
        fails=$((fails + 1))
    else
        echo "ok   $1"
    fi
}

check_trace() {
    local label=$1 mode=$2 tail_elided=$3
    has "$label: panic message" "$D/err.txt" "Panic: OM151 tail panic"
    has "$label: panic place" "$D/err.txt" " at $P:$panic_line in om151_leaf"
    has "$label: leaf frame" "$D/err.txt" "    om151_leaf at $P:$panic_line"
    if [ "$mode" = keep ]; then
        has "$label: non-tail caller retained" "$D/err.txt" "    om151_keep at $P:$keep_line"
        has "$label: main frame" "$D/err.txt" "    main at $P:$main_keep_line"
    else
        if [ "$tail_elided" = 1 ]; then
            hasnt "$label: tail caller elided" "$D/err.txt" "    om151_tail at $P:$tail_line"
        else
            has "$label: tail caller retained" "$D/err.txt" "    om151_tail at $P:$tail_line"
        fi
        has "$label: main frame" "$D/err.txt" "    main at $P:$main_tail_line"
    fi
}

run_case() {
    local backend=$1 mode=$2 variant=$3 tail_elided=$4
    local label="$backend $mode $variant" exe="$D/$backend-$mode-$variant.exe"
    local code
    : > "$D/out.txt"
    : > "$D/err.txt"
    if [ "$mode" = keep ]; then export FID_OM151_KEEP=1; else export FID_OM151_KEEP=0; fi
    case "$backend-$variant" in
        run-default)
            "$FID" run "$P" > "$D/out.txt" 2> "$D/err.txt"; code=$? ;;
        emit-default)
            FID_VERIFY=1 "$FID" emit "$P" -o "$exe" > "$D/build.txt" 2>&1 && \
                "$exe" > "$D/out.txt" 2> "$D/err.txt"; code=$? ;;
        emit-notail)
            FID_VERIFY=1 FID_PE_OFF=tail "$FID" emit "$P" -o "$exe" > "$D/build.txt" 2>&1 && \
                "$exe" > "$D/out.txt" 2> "$D/err.txt"; code=$? ;;
        nat-default)
            FID_VERIFY=1 "$FID" emit "$P" --nat -o "$exe" > "$D/build.txt" 2>&1 && \
                "$exe" > "$D/out.txt" 2> "$D/err.txt"; code=$? ;;
        nat-noiropt)
            FID_VERIFY=1 FID_IROPT_OFF=tailcall "$FID" emit "$P" --nat -o "$exe" > "$D/build.txt" 2>&1 && \
                "$exe" > "$D/out.txt" 2> "$D/err.txt"; code=$? ;;
        nat-notail)
            FID_VERIFY=1 FID_NAT_OFF=tailcall "$FID" emit "$P" --nat -o "$exe" > "$D/build.txt" 2>&1 && \
                "$exe" > "$D/out.txt" 2> "$D/err.txt"; code=$? ;;
        c-default)
            "$FID" ccompile "$P" -o "$exe" > "$D/build.txt" 2>&1 && \
                "$exe" > "$D/out.txt" 2> "$D/err.txt"; code=$? ;;
        *) echo "FAIL unknown lane $backend-$variant"; fails=$((fails + 1)); return ;;
    esac
    if [ "$code" -ne 1 ]; then
        echo "FAIL $label: exit $code, expected 1"
        sed 's/^/       | /' "$D/build.txt" "$D/err.txt" 2>/dev/null | head -20
        fails=$((fails + 1))
        return
    fi
    if [ "$(tr -d '\r' < "$D/out.txt")" = start ]; then
        echo "ok   $label: start and exit 1"
    else
        echo "FAIL $label: stdout is not start"
        fails=$((fails + 1))
    fi
    check_trace "$label" "$mode" "$tail_elided"
}

for backend in $BACKENDS; do
    case "$backend" in
        run|c)
            run_case "$backend" tail default 0
            run_case "$backend" keep default 0 ;;
        emit)
            run_case emit tail default 1
            run_case emit tail notail 0
            run_case emit keep default 0 ;;
        nat)
            run_case nat tail default 1
            run_case nat tail noiropt 1
            run_case nat tail notail 0
            run_case nat keep default 0 ;;
        *) echo "FAIL unknown backend $backend"; fails=$((fails + 1)) ;;
    esac
done

if [ "$fails" -gt 0 ]; then
    echo "OM151: $fails check(s) failed"
    exit 1
fi
echo "OM151: all tail-call panic/trace checks passed"

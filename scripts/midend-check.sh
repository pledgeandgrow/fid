#!/usr/bin/env bash
# OM132: the mid-end regression corpus (tests/midend/*.fd, README.md there).
# Each program runs on `run`, `emit` and (on Windows) `emit --nat`, and its
# stdout must be its `// Expected output:` block, its exit status 0. For
# every `//@ pass: <names>` line the native builds are made again with
# FID_IROPT_OFF=<names> and must print the same (the pass on and off agree).
# Each `//@ ir: <fn>|<exact trimmed line>` also runs `fid opt --fn <fn>` and
# requires that exact normalized IR line, catching optimizer drift that happens
# not to change this program's stdout.
#   FID=build/x/fid.exe bash scripts/midend-check.sh [tests/midend/<name>.fd ...]
# MIDEND_MODES="run emit nat" picks the lanes; MIDEND_OFF=0 skips the
# pass-off reruns. Prints ok/FAIL per program and lane; exit 1 on a failure.
set -u
FID=${FID:-release/fid.exe}
MODES=${MIDEND_MODES:-run emit nat}
DO_OFF=${MIDEND_OFF:-1}
TMP=${TMPDIR:-/tmp}/fid-midend-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT

case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*) WIN=1; EXE=.exe ;;
    *) WIN=0; EXE= ;;
esac

if [ ! -x "$FID" ] && [ ! -f "$FID" ]; then
    echo "FAIL no compiler at $FID (set FID)"
    exit 1
fi

if [ $# -gt 0 ]; then
    FILES=("$@")
    RUN_ORACLE=0
else
    FILES=(tests/midend/*.fd)
    RUN_ORACLE=${OM124_ORACLE:-1}
fi

fails=0
oks=0

# The `// Expected output:` block: the comment lines after it, up to the
# first line that is not a comment or is an empty comment.
expected() {
    awk '
        /^\/\/ Expected output:/ { on = 1; next }
        on && /^\/\/ / { sub(/^\/\/ /, ""); print; next }
        on { exit }
    ' "$1"
}

# The FID_IROPT_OFF values of the file's `//@ pass:` lines.
passes() {
    sed -n 's|^//@ pass: *\([^ ]*\).*$|\1|p' "$1"
}

# check_ir <file> <name>: exact normalized lines of the optimized IR.
check_ir() {
    local f=$1 name=$2 spec fn want got safe ir_off ir_on
    ir_off=$(sed -n 's|^//@ ir-off: *\([^ ]*\).*$|\1|p' "$f")
    ir_on=$(sed -n 's|^//@ on: *\([^ ]*\).*$|\1|p' "$f")
    while IFS= read -r spec; do
        [ -n "$spec" ] || continue
        case "$spec" in
            *\|*) ;;
            *) echo "FAIL $name IR: malformed //@ ir (want fn|line)"; fails=$((fails + 1)); continue ;;
        esac
        fn=${spec%%|*}
        want=${spec#*|}
        safe=$(printf '%s' "$fn" | tr -c 'A-Za-z0-9_.-' '_')
        got="$TMP/$name-ir-$safe.out"
        if ! FID_IROPT_ON=$ir_on FID_IROPT_OFF=$ir_off "$FID" opt "$f" --fn "$fn" > "$got" 2> "$got.err"; then
            echo "FAIL $name IR $fn: fid opt failed"
            head -5 "$got.err" | sed 's/^/     /'
            fails=$((fails + 1))
            continue
        fi
        if sed 's/^[[:space:]]*//; s/[[:space:]]*$//' "$got" | grep -Fx -- "$want" > /dev/null; then
            echo "ok   $name IR $fn: $want"
            oks=$((oks + 1))
        else
            echo "FAIL $name IR $fn: missing exact line: $want"
            tail -5 "$got" | sed 's/^/     /'
            fails=$((fails + 1))
        fi
    done < <(sed -n 's|^//@ ir: *||p' "$f")
}

# run_lane <file> <lane> <off> <out>: the program's stdout in <out>,
# returns the exit status (a build failure: 125)
run_lane() {
    local f=$1 lane=$2 off=$3 out=$4 exe on
    on=$(sed -n 's|^//@ on: *\([^ ]*\).*$|\1|p' "$f")
    exe="$TMP/$(basename "$f" .fd)-$lane$EXE"
    rm -f "$exe"
    case $lane in
        run)
            FID_IROPT_ON=$on FID_IROPT_OFF=$off "$FID" run "$f" > "$out" 2> "$out.err"
            return $?
            ;;
        emit)
            FID_IROPT_ON=$on FID_IROPT_OFF=$off "$FID" emit "$f" -o "$exe" > "$out.build" 2>&1 || return 125
            ;;
        nat)
            FID_IROPT_ON=$on FID_IROPT_OFF=$off "$FID" emit "$f" --nat -o "$exe" > "$out.build" 2>&1 || return 125
            ;;
    esac
    [ -f "$exe" ] || return 125
    "$exe" > "$out" 2> "$out.err"
    return $?
}

check() {
    local name=$1 lane=$2 off=$3 want=$4 got=$5 st=$6 label
    label="$name $lane"
    if [ -n "$off" ]; then
        label="$label FID_IROPT_OFF=$off"
    fi
    if [ "$st" = 125 ]; then
        echo "FAIL $label: build failed"
        head -5 "$got.build" 2>/dev/null | sed 's/^/     /'
        fails=$((fails + 1))
    elif [ "$st" != 0 ]; then
        echo "FAIL $label: exit status $st"
        head -5 "$got.err" 2>/dev/null | sed 's/^/     /'
        fails=$((fails + 1))
    elif ! diff -q <(tr -d '\r' < "$got") "$want" > /dev/null; then
        echo "FAIL $label: output differs"
        diff <(tr -d '\r' < "$got") "$want" | head -8 | sed 's/^/     /'
        fails=$((fails + 1))
    else
        echo "ok   $label"
        oks=$((oks + 1))
    fi
}

for f in "${FILES[@]}"; do
    name=$(basename "$f" .fd)
    want="$TMP/$name.want"
    expected "$f" > "$want"
    if [ ! -s "$want" ]; then
        echo "FAIL $name: no // Expected output: block"
        fails=$((fails + 1))
        continue
    fi
    check_ir "$f" "$name"
    for lane in $MODES; do
        # MIDEND_MODES=ir runs only the structural checks above.
        if [ "$lane" = ir ]; then
            continue
        fi
        if [ "$lane" = nat ] && [ "$WIN" = 0 ]; then
            continue
        fi
        got="$TMP/$name-$lane.out"
        run_lane "$f" "$lane" "" "$got"
        check "$name" "$lane" "" "$want" "$got" $?
        # the interpreter runs no IR optimizer: pass-off reruns are native
        if [ "$DO_OFF" = 1 ] && [ "$lane" != run ]; then
            for off in $(passes "$f"); do
                got2="$TMP/$name-$lane-off.out"
                run_lane "$f" "$lane" "$off" "$got2"
                check "$name" "$lane" "$off" "$want" "$got2" $?
            done
        fi
    done
done

# OM124: the ordinary corpus checks final output; this generated-input oracle
# additionally compares original/optimized IR status, panics and heap limits.
# A file-specific midend run stays focused and does not repeat the whole oracle.
if [ "$RUN_ORACLE" = 1 ]; then
    if python3 tests/tooling/om124-ir-oracle.py --fid "$FID" \
            --count "${OM124_CASES:-4}"; then
        oks=$((oks + 1))
    else
        fails=$((fails + 1))
    fi
fi

echo "midend: $oks ok, $fails failed"
if [ "$fails" -gt 0 ]; then
    exit 1
fi
exit 0

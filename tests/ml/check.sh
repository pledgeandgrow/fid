#!/usr/bin/env bash
# tests/ml/check.sh — run every tests/ml/test_*.fd on run, ccompile and emit
# against its oracle (aiml-roadmap AI1; the convention is tests/ml/README.md).
#
#   bash tests/ml/check.sh [name ...]       # names without test_ / .fd
#
# Environment:
#   FID       the compiler (default: release/fid.exe or release/fid, else fid on PATH)
#   BACKENDS  run,ccompile,emit (default; comma or space separated)
#   JOBS      programs built and run at a time (default 1)
#   TIMEOUT   seconds per build and per run (default 600)
#   OUT       build folder (default ${TMPDIR:-/tmp}/fid-ml-check; never in the tree)
#   CC        C compiler for ccompile (default "zig cc" when zig is on PATH)
#
# A test passes on a backend when it builds, exits 0 and its last line is
# `PASS <name> ...`. tests/ml/xfail.txt lists expected failures
# (`<name> <backend|*> <reason>`): such a failure prints XFAIL, and a listed
# test that passes prints XPASS, which fails the run. Exit 0 only when every
# test passes or fails as listed.

set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT" || exit 2
ML="tests/ml"

case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*) WIN=1; EXE=".exe" ;;
    *) WIN=0; EXE="" ;;
esac

if [ -z "${FID:-}" ]; then
    if [ -x "release/fid.exe" ]; then FID="$ROOT/release/fid.exe"
    elif [ -x "release/fid" ]; then FID="$ROOT/release/fid"
    else FID="$(command -v fid 2>/dev/null || true)"
    fi
fi
if [ -z "$FID" ] || [ ! -x "$FID" ]; then
    echo "check.sh: no fid (set FID=<compiler>)" >&2
    exit 2
fi

BACKENDS="${BACKENDS:-run,ccompile,emit}"
BACKENDS="${BACKENDS//,/ }"
JOBS="${JOBS:-1}"
TIMEOUT="${TIMEOUT:-600}"
OUT="${OUT:-${TMPDIR:-/tmp}/fid-ml-check}"
mkdir -p "$OUT" || exit 2

# the tree's stdlib (ml_oracle.fd and the modules under test)
if [ "$WIN" = 1 ] && command -v cygpath >/dev/null 2>&1; then
    export FID_HOME="$(cygpath -w "$ROOT")"
else
    export FID_HOME="$ROOT"
fi
if [ -z "${CC:-}" ] && command -v zig >/dev/null 2>&1; then
    export CC="zig cc"
fi

# (Windows' own timeout.exe, when it comes first on PATH, fails this test)
if timeout 5 true >/dev/null 2>&1; then
    TO=(timeout "$TIMEOUT")
else
    TO=()
fi

for b in $BACKENDS; do
    case "$b" in
        run|ccompile|emit) ;;
        *) echo "check.sh: unknown backend '$b' (run, ccompile, emit)" >&2; exit 2 ;;
    esac
done

# ─── the tests ──────────────────────────────────────────────────────────

TESTS=()
if [ "$#" -gt 0 ]; then
    for n in "$@"; do
        n="${n##*/}"; n="${n%.fd}"; n="${n#test_}"
        if [ ! -f "$ML/test_$n.fd" ]; then
            echo "check.sh: no $ML/test_$n.fd" >&2
            exit 2
        fi
        TESTS+=("$n")
    done
else
    for f in "$ML"/test_*.fd; do
        [ -f "$f" ] || continue
        n="${f##*/}"; n="${n%.fd}"; n="${n#test_}"
        TESTS+=("$n")
    done
fi
if [ "${#TESTS[@]}" -eq 0 ]; then
    echo "check.sh: no tests in $ML" >&2
    exit 2
fi

# ─── xfail.txt ──────────────────────────────────────────────────────────

# The reason a test is expected to fail on a backend, "" when it is not.
xfail_reason() {
    local name="$1" backend="$2" t b rest
    [ -f "$ML/xfail.txt" ] || return 0
    while read -r t b rest; do
        case "$t" in ''|'#'*) continue ;; esac
        t="${t#test_}"
        if [ "$t" = "$name" ] && { [ "$b" = "$backend" ] || [ "$b" = "*" ]; }; then
            printf '%s' "${rest:-listed in xfail.txt}"
            return 0
        fi
    done < "$ML/xfail.txt"
}

# ─── one test on one backend ────────────────────────────────────────────

# Writes $OUT/<name>.<backend>.res: "<status>\t<detail>", and the logs
# beside it (.build, .out).
run_one() {
    local name="$1" backend="$2"
    local src="$ML/test_$name.fd" base="$OUT/$name.$backend"
    local exe="$base$EXE" t0 t1 rc status detail last
    rm -f "$base.res" "$base.out" "$base.build" "$exe"
    t0=$(date +%s)
    rc=0
    case "$backend" in
        run)
            "${TO[@]}" "$FID" run "$src" > "$base.out" 2> "$base.build" || rc=$?
            ;;
        ccompile|emit)
            if ! "${TO[@]}" "$FID" "$backend" "$src" -o "$exe" > "$base.build" 2>&1 || [ ! -f "$exe" ]; then
                t1=$(date +%s)
                printf 'FAIL\tbuild failed (%ss; log %s)\n' "$((t1 - t0))" "$base.build" > "$base.res"
                return
            fi
            "${TO[@]}" "$exe" > "$base.out" 2>> "$base.build" || rc=$?
            ;;
    esac
    t1=$(date +%s)
    last="$(grep -v '^[[:space:]]*$' "$base.out" 2>/dev/null | tail -n 1 | tr -d '\r')"
    if [ "$rc" -eq 0 ] && [[ "$last" == "PASS $name "* ]]; then
        status=PASS
        detail="${last#PASS $name }"
    else
        status=FAIL
        if [ "$rc" -eq 124 ] && [ "${#TO[@]}" -gt 0 ]; then
            detail="timeout after ${TIMEOUT}s"
        elif [[ "$last" == "FAIL $name "* ]]; then
            detail="${last#FAIL $name } failed, exit $rc"
        elif [ -n "$last" ]; then
            detail="exit $rc, last line: ${last:0:100}"
        else
            detail="exit $rc, no output"
        fi
    fi
    printf '%s\t%s (%ss)\n' "$status" "$detail" "$((t1 - t0))" > "$base.res"
}

PASS_N=0; FAIL_N=0; XFAIL_N=0; XPASS_N=0
FAILED=()

report_one() {
    local name="$1" backend="$2" base="$OUT/$1.$2" status detail reason
    IFS=$'\t' read -r status detail < "$base.res"
    reason="$(xfail_reason "$name" "$backend")"
    if [ -n "$reason" ]; then
        if [ "$status" = PASS ]; then
            status=XPASS
            detail="$detail; listed in xfail.txt ($reason): remove the line"
        else
            status=XFAIL
            detail="$detail; expected: $reason"
        fi
    fi
    printf '%-5s %-8s %-28s %s\n' "$status" "$backend" "$name" "$detail"
    case "$status" in
        PASS) PASS_N=$((PASS_N + 1)) ;;
        XFAIL) XFAIL_N=$((XFAIL_N + 1)) ;;
        XPASS) XPASS_N=$((XPASS_N + 1)); FAILED+=("$name/$backend") ;;
        FAIL)
            FAIL_N=$((FAIL_N + 1)); FAILED+=("$name/$backend")
            if [ -f "$base.out" ]; then
                grep -iE '^(MISMATCH|ORACLE|NO CASES|panic)' "$base.out" | head -n 10 | tr -d '\r' | sed 's/^/      /'
            fi
            if [ -f "$base.build" ] && [ ! -s "$base.out" ]; then
                grep -v '^\[' "$base.build" | grep -iE -A2 '^(error|panic|compilation error|thread)' \
                    | head -n 6 | tr -d '\r' | sed 's/^/      /'
            fi
            ;;
    esac
}

echo "tests/ml: ${#TESTS[@]} tests x [$BACKENDS] with $FID"
echo "          FID_HOME=$FID_HOME OUT=$OUT JOBS=$JOBS TIMEOUT=${TIMEOUT}s"

PAIRS=()
for b in $BACKENDS; do
    for n in "${TESTS[@]}"; do
        PAIRS+=("$n $b")
    done
done

if [ "$JOBS" -le 1 ]; then
    for p in "${PAIRS[@]}"; do
        set -- $p
        run_one "$1" "$2"
        report_one "$1" "$2"
    done
else
    running=0
    for p in "${PAIRS[@]}"; do
        set -- $p
        run_one "$1" "$2" &
        running=$((running + 1))
        if [ "$running" -ge "$JOBS" ]; then
            wait -n
            running=$((running - 1))
        fi
    done
    wait
    for p in "${PAIRS[@]}"; do
        set -- $p
        report_one "$1" "$2"
    done
fi

echo "summary: $PASS_N pass, $FAIL_N fail, $XFAIL_N xfail, $XPASS_N xpass (${#PAIRS[@]} runs)"
for b in $BACKENDS; do
    np=0; nf=0; nx=0; nxp=0
    for n in "${TESTS[@]}"; do
        IFS=$'\t' read -r st _ < "$OUT/$n.$b.res"
        r="$(xfail_reason "$n" "$b")"
        if [ -n "$r" ]; then
            if [ "$st" = PASS ]; then nxp=$((nxp + 1)); else nx=$((nx + 1)); fi
        elif [ "$st" = PASS ]; then np=$((np + 1)); else nf=$((nf + 1)); fi
    done
    printf '  %-8s %d pass, %d fail, %d xfail, %d xpass\n' "$b" "$np" "$nf" "$nx" "$nxp"
done
if [ "${#FAILED[@]}" -gt 0 ]; then
    echo "not as expected: ${FAILED[*]}"
    exit 1
fi
echo "OK"
exit 0

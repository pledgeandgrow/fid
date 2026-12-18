#!/usr/bin/env bash
# Run the machine layer's gate scripts (tests/nattools) on this host:
# compiler roadmap FC17.
#
#   bash scripts/nattools-gates.sh [fid]        (default $FID, else release/fid-dev)
#
# Every tests/nattools/*_check.sh, *_parity.sh and *_time.sh not named in
# tests/nattools/linux-skips.txt (on Linux; SKIPS=<file> picks another
# list) runs as `bash <gate> <fid>` with FID=<fid> in its environment, at
# most GATE_TIMEOUT seconds (default 1800). Benchmarks (*_bench.sh,
# greedy_compare.sh) are not gates and do not run. ONLY="a b" runs only
# the gates whose name contains one of the words.
#
# Prints one line per gate (PASS, FAIL, SKIP with the list's reason, or
# with what a gate that cannot run here says: it prints a SKIP line and
# exits 2; TIMEOUT), then the totals; each gate's output goes to
# $OUT/<gate>.log (OUT default build/nattools-gates). Exit 1 when a gate
# failed or timed out, 0 otherwise.
set -u
FID="${1:-${FID:-release/fid-dev}}"
OUT="${OUT:-build/nattools-gates}"
GATE_TIMEOUT="${GATE_TIMEOUT:-1800}"
SKIPS="${SKIPS:-}"
if [ -z "$SKIPS" ]; then
    case "$(uname -s)" in
        Linux*) SKIPS=tests/nattools/linux-skips.txt ;;
    esac
fi
mkdir -p "$OUT"
export FID
pass=0; fail=0; skip=0; tout=0
failed=""
reason() {
    [ -n "$SKIPS" ] && [ -f "$SKIPS" ] || return 1
    tr -d '\r' < "$SKIPS" | awk -v g="$1" '$1 == g { $1 = ""; sub(/^ +/, ""); print; found = 1 } END { exit !found }'
}
for g in tests/nattools/*_check.sh tests/nattools/*_parity.sh tests/nattools/*_time.sh; do
    [ -f "$g" ] || continue
    n=$(basename "$g")
    if [ -n "${ONLY:-}" ]; then
        hit=0
        for w in $ONLY; do case "$n" in *"$w"*) hit=1 ;; esac; done
        [ $hit = 1 ] || continue
    fi
    if r=$(reason "$n"); then
        echo "SKIP    $n ($r)"
        skip=$((skip + 1))
        continue
    fi
    t0=$(date +%s)
    if command -v timeout > /dev/null 2>&1; then
        timeout "$GATE_TIMEOUT" bash "$g" "$FID" > "$OUT/$n.log" 2>&1
    else
        bash "$g" "$FID" > "$OUT/$n.log" 2>&1
    fi
    rc=$?
    dt=$(( $(date +%s) - t0 ))
    if [ $rc = 0 ]; then
        echo "PASS    $n (${dt}s)"
        pass=$((pass + 1))
    elif [ $rc = 124 ]; then
        echo "TIMEOUT $n (${GATE_TIMEOUT}s)"
        tout=$((tout + 1))
        failed="$failed $n"
    elif [ $rc = 2 ] && grep -q -E '^SKIP' "$OUT/$n.log"; then
        # FC17: a gate that cannot run on this host says so and exits 2
        echo "SKIP    $n ($(grep -m 1 -E '^SKIP' "$OUT/$n.log" | sed -E 's/^SKIP:? *//'))"
        skip=$((skip + 1))
    else
        echo "FAIL    $n (exit $rc, ${dt}s): $OUT/$n.log"
        grep -m 5 -E '^(FAIL|fail|error)' "$OUT/$n.log" | sed 's/^/          /'
        fail=$((fail + 1))
        failed="$failed $n"
    fi
done
echo "gates: $pass passed, $fail failed, $tout timed out, $skip skipped"
[ -n "$failed" ] && echo "failed:$failed"
[ $fail = 0 ] && [ $tout = 0 ]

#!/bin/bash
# om181-print-lock-check.sh — optimisation-roadmap OM181: print locking is
# conditional and composable (compiler/codegen_c.fd cg_compute_bare_prims,
# g_c_threads, P_SINGLE_THREAD_PRINT). The C path is meant to define
# P_SINGLE_THREAD_PRINT (p_print_line_begin/_end become no-ops) for a
# program whose live code makes no thread, task, channel, async or
# I/O-worker call, calls through no pointer, registers no C callback and
# declares no extern of its own; a program that spawns keeps the stdout
# lock, and each concurrent println stays a whole line.
#
# On tests/tooling/om181/print_single.fd (no concurrency) and
# tests/tooling/om181/print_threads.fd (four spawned tasks printing the
# same fixed line, so the expected output is exactly defined under any
# interleaving):
#   single  the generated C defines P_SINGLE_THREAD_PRINT; without pruning
#           (FID_C_PRUNE=0, the switch the path is conditional on) the
#           lock stays; the program still prints its expected output
#   threads the generated C does NOT define it (the lock stays); the
#           program prints its expected output on a plain build
#   bench   BENCH=1 (default): the println benchmark of the entry, the
#           same loop built twice (default and FID_C_PRUNE=0), timed
#
#   FID=<compiler>  default release/fid.exe
#   CC=<compiler>   default zig cc
#   BENCH=0         skip the timing
# Exit status: the number of failed checks.
set -u
cd "$(dirname "$0")/../.."
FID=${FID:-release/fid.exe}
export CC=${CC:-zig cc}
BENCH=${BENCH:-1}
D=$(mktemp -d ./tests/_om181_check.XXXXXX)
trap 'rm -rf "$D"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

if [ ! -f "$FID" ]; then
    echo "SKIP: no compiler at $FID (set FID=)"
    exit 0
fi

expected() { awk '/^\/\/ Expected output:/ { f = 1; next } f && /^\/\/ / { sub(/^\/\/ /, ""); print; next } f { exit }' "$1" | tr -d '\r'; }

S=tests/tooling/om181/print_single.fd
T=tests/tooling/om181/print_threads.fd

# --- single-threaded: the cheaper path ---------------------------------------
"$FID" dump-c "$S" > "$D/single.c" 2> /dev/null
if grep -q '#define P_SINGLE_THREAD_PRINT 1' "$D/single.c"; then
    ok "single: the C defines P_SINGLE_THREAD_PRINT"
else
    bad "single: no P_SINGLE_THREAD_PRINT in the C (the no-op p_print_line_begin is never chosen; grep -c p_atomic_sub on this C: $(grep -c 'p_atomic_sub' "$D/single.c"))"
fi
FID_C_PRUNE=0 "$FID" dump-c "$S" > "$D/single_noprune.c" 2> /dev/null
if grep -q '#define P_SINGLE_THREAD_PRINT 1' "$D/single_noprune.c"; then
    bad "single: the define survives FID_C_PRUNE=0 (the path is not conditional on pruning)"
else
    ok "single: without pruning the lock stays (no define)"
fi

want="$(expected "$S")"
if "$FID" ccompile "$S" -o "$D/single.exe" > "$D/single-build.txt" 2>&1; then
    got="$("$D/single.exe" 2>&1 | tr -d '\r')"
    if [ "$got" = "$want" ]; then
        ok "single: expected output on ccompile"
    else
        bad "single: output differs"
        diff <(echo "$want") <(echo "$got") | head -6
    fi
else
    bad "single: ccompile failed"; head -5 "$D/single-build.txt"
fi

# --- threaded: the lock stays, the output is exactly defined ------------------
"$FID" dump-c "$T" > "$D/threads.c" 2> /dev/null
if grep -q '#define P_SINGLE_THREAD_PRINT 1' "$D/threads.c"; then
    bad "threads: the C defines P_SINGLE_THREAD_PRINT (a spawn keeps the lock)"
else
    ok "threads: the lock stays (no define in the C)"
fi

want="$(expected "$T")"
if "$FID" ccompile "$T" -o "$D/threads.exe" > "$D/threads-build.txt" 2>&1; then
    got="$("$D/threads.exe" 2>&1 | tr -d '\r')"
    if [ "$got" = "$want" ]; then
        ok "threads: expected output (12 identical concurrent lines, then the joins)"
    else
        bad "threads: output differs (a line tore or a result went missing)"
        diff <(echo "$want") <(echo "$got") | head -8
    fi
else
    bad "threads: ccompile failed"; head -5 "$D/threads-build.txt"
fi

# --- the println benchmark -----------------------------------------------------
if [ "$BENCH" = "1" ]; then
    B=tests/tooling/om181/bench_lines.fd
    if "$FID" ccompile "$B" -o "$D/bench.exe" > "$D/bench-build.txt" 2>&1 \
        && FID_C_PRUNE=0 "$FID" ccompile "$B" -o "$D/bench_noprune.exe" > "$D/bench-build2.txt" 2>&1; then
        t0=$(date +%s%N)
        "$D/bench.exe" > /dev/null 2>&1
        t1=$(date +%s%N)
        "$D/bench_noprune.exe" > /dev/null 2>&1
        t2=$(date +%s%N)
        a=$(( (t1 - t0) / 1000000 ))
        b=$(( (t2 - t1) / 1000000 ))
        echo "     bench: bench_lines.fd, 150000 short lines, one run each, wall time"
        echo "     bench: default build ${a} ms, FID_C_PRUNE=0 build ${b} ms"
        if [ "$a" = "$b" ]; then
            echo "     bench: the two builds print at the same speed tonight (both keep the lock)"
        fi
    else
        bad "bench: the benchmark build failed"; head -5 "$D/bench-build.txt" "$D/bench-build2.txt" 2>/dev/null
    fi
fi

echo "om181-print-lock-check: $fails failed"
exit $fails

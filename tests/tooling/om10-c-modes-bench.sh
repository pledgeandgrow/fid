#!/bin/bash
# om10-c-modes-bench.sh — optimisation-roadmap OM10: size and speed of the
# C path's optimization modes, measured, against a recorded baseline.
#
# Programs (one per kind of work): arithmetic (bench/fides/fib.fd, loop.fd),
# allocation (bench/game/fides/binarytrees.fd), strings
# (bench/work/fides/strings.fd), vectors (bench/fides/sieve.fd), maps
# (bench/fides/hashmap.fd), closures and dispatch (tests/opt/corpus
# om2_closures.fd, om2_dyn.fd), I/O (tests/opt/corpus/om2_print.fd). For
# each program and mode it records:
#   compile ms     `fid ccompile` wall time (front end + C + link)
#   cc peak KB     the C compiler's peak memory on the program's C
#                  (`fid dump-c`, then $CC -c under bench/peakmem.py; with
#                  zig cc only the driver process is seen)
#   run ms         best of RUNS (bench/peakmem.py around the program)
#   bytes          the executable
# Modes:
#   whole   FID_C_PRUNE=0 FID_C_IROPT=0 (no pruning, old C pipeline)
#   pruned  FID_C_IROPT=0 (pruning with the old C pipeline)
#   iropt   the default mid-end, also selected explicitly by FID_C_IROPT=1
#   size    --size (-Os, sections, linker GC) with the default mid-end
#   all     FID_C_IROPT=1 and --size
# A program whose output differs from the whole build's is marked WRONG.
#
# With BASELINE (default bench/om10-baseline.txt) present, each number is
# compared with the baseline's: more than 5% worse (run ms, bytes, cc peak
# KB; compile ms over 10%: it is noisier) fails unless the baseline line
# carries a dated explanation after `#` (e.g. "# 2026-12-04: OM43 moved the
# DB runtime, +2 KB"). SAVE=1 writes the baseline from this run.
#
#   FID=<compiler>  default release/fid.exe
#   CC=<compiler>   default zig cc
#   RUNS=<n>        default 5
#   MODES=<list>    default "whole pruned iropt size all"
#   OUT=<dir>       default build/om10
# Time on a quiet machine (bench/quiet.sh): other builds skew every number.
set -u
cd "$(dirname "$0")/../.."
FID=${FID:-release/fid.exe}
export CC=${CC:-zig cc}
RUNS=${RUNS:-5}
MODES=${MODES:-whole pruned iropt size all}
OUT=${OUT:-build/om10}
BASELINE=${BASELINE:-bench/om10-baseline.txt}
SAVE=${SAVE:-0}
mkdir -p "$OUT"
PY=python3
command -v python3 > /dev/null 2>&1 || PY=python

if [ ! -f "$FID" ]; then
    echo "SKIP: no compiler at $FID (set FID=)"
    exit 0
fi
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXE=.exe ;; *) EXE= ;; esac

PROGRAMS="arith:bench/fides/fib.fd arith-loop:bench/fides/loop.fd alloc:bench/game/fides/binarytrees.fd \
strings:bench/work/fides/strings.fd vectors:bench/fides/sieve.fd maps:bench/fides/hashmap.fd \
closures:tests/opt/corpus/om2_closures.fd dispatch:tests/opt/corpus/om2_dyn.fd io:tests/opt/corpus/om2_print.fd"

now_ms() { $PY -c 'import time; print(int(time.time() * 1000))'; }

build() {
    # mode src exe
    case $1 in
        whole) FID_C_PRUNE=0 FID_C_IROPT=0 "$FID" ccompile "$2" -o "$3" ;;
        pruned) FID_C_IROPT=0 "$FID" ccompile "$2" -o "$3" ;;
        iropt) FID_C_IROPT=1 "$FID" ccompile "$2" -o "$3" ;;
        size) "$FID" ccompile "$2" --size -o "$3" ;;
        all) FID_C_IROPT=1 "$FID" ccompile "$2" --size -o "$3" ;;
    esac
}
dumpc() {
    case $1 in
        whole) FID_C_PRUNE=0 FID_C_IROPT=0 "$FID" dump-c "$2" ;;
        pruned) FID_C_IROPT=0 "$FID" dump-c "$2" ;;
        iropt|all) FID_C_IROPT=1 "$FID" dump-c "$2" ;;
        *) "$FID" dump-c "$2" ;;
    esac
}

results="$OUT/results.txt"
: > "$results"
echo "| program | mode | compile ms | cc peak KB | run ms | bytes | output |"
echo "|---|---|---|---|---|---|---|"
for pp in $PROGRAMS; do
    name=${pp%%:*}; src=${pp#*:}
    [ -f "$src" ] || { echo "| $name | - | missing $src | | | | |"; continue; }
    for m in $MODES; do
        exe="$OUT/$name-$m$EXE"
        t0=$(now_ms)
        if ! build "$m" "$src" "$exe" > "$OUT/$name-$m.log" 2>&1; then
            echo "| $name | $m | build failed | | | | |"
            echo "$name $m FAILED" >> "$results"
            continue
        fi
        t1=$(now_ms)
        # the C compiler's memory on this program's C
        cc_kb=-
        if dumpc "$m" "$src" > "$OUT/$name-$m.c" 2> /dev/null; then
            cc_opt=-O2
            case $m in size|all) cc_opt=-Os ;; esac
            # shellcheck disable=SC2086
            cc_kb=$($PY bench/peakmem.py $CC $cc_opt -w -c "$OUT/$name-$m.c" -o "$OUT/$name-$m.o" 2> /dev/null | awk '{print $1}')
            [ -n "$cc_kb" ] || cc_kb=-
        fi
        best=""
        last=""
        r=0
        while [ $r -lt "$RUNS" ]; do
            line=$($PY bench/peakmem.py "$exe" 2> /dev/null)
            ms=$(echo "$line" | awk '{print $2}')
            last=$(echo "$line" | cut -d' ' -f3-)
            if [ -z "$best" ] || [ "${ms%.*}" -lt "${best%.*}" ]; then best=$ms; fi
            r=$((r + 1))
        done
        "$exe" > "$OUT/$name-$m.out" 2>&1
        okout=same
        if [ "$m" != "whole" ] && [ -f "$OUT/$name-whole.out" ] && ! cmp -s "$OUT/$name-whole.out" "$OUT/$name-$m.out"; then
            okout=WRONG
        fi
        size=$(wc -c < "$exe" | tr -d ' ')
        echo "| $name | $m | $((t1 - t0)) | $cc_kb | $best | $size | $okout |"
        echo "$name $m $((t1 - t0)) $cc_kb $best $size $okout" >> "$results"
    done
done

if [ "$SAVE" = "1" ]; then
    {
        echo "# om10 baseline: program mode compile_ms cc_peak_kb run_ms bytes output; $(date +%Y-%m-%d), tree $(git rev-parse --short HEAD 2>/dev/null)"
        cat "$results"
    } > "$BASELINE"
    echo "saved $BASELINE"
    exit 0
fi
if [ ! -f "$BASELINE" ]; then
    echo "no baseline ($BASELINE): SAVE=1 records one"
    $PY scripts/end_om95_budget.py "$results" --report "$OUT/budget.md"
    exit $?
fi

# compare with the baseline
$PY - "$BASELINE" "$results" <<'PYEOF'
import sys
base, cur = {}, {}
for path, d in ((sys.argv[1], base), (sys.argv[2], cur)):
    for line in open(path, encoding='utf-8'):
        if line.startswith('#') or not line.strip():
            continue
        note = ''
        if '#' in line:
            line, note = line.split('#', 1)
        f = line.split()
        d[(f[0], f[1])] = (f[2:], note.strip())
fails = 0
cols = [('compile ms', 0, 0.10), ('cc peak KB', 1, 0.05), ('run ms', 2, 0.05), ('bytes', 3, 0.05)]
for key, (vals, _) in sorted(cur.items()):
    if 'FAILED' in vals or 'WRONG' in vals:
        print('FAIL %s %s: %s' % (key[0], key[1], ' '.join(vals)))
        fails += 1
        continue
    if key not in base:
        print('new  %s %s (no baseline)' % key)
        continue
    bvals, note = base[key]
    for label, i, limit in cols:
        try:
            b, c = float(bvals[i]), float(vals[i])
        except (ValueError, IndexError):
            continue
        if b > 0 and (c - b) / b > limit:
            if note:
                print('ok   %s %s %s %g -> %g (explained: %s)' % (key[0], key[1], label, b, c, note))
            else:
                print('FAIL %s %s %s %g -> %g (+%d%%, over %d%%; explain it in %s)' % (
                    key[0], key[1], label, b, c, round((c - b) / b * 100), round(limit * 100), sys.argv[1]))
                fails += 1
print('om10-c-modes-bench: %d regressions' % fails)
sys.exit(1 if fails else 0)
PYEOF
baseline_rc=$?
# OM95: independently of drift against an old baseline, each optimized mode
# must stay within 20% of this run's whole-C build unless its measured win or
# a dated note justifies the cost.  The large-unit fallback is checked too.
$PY scripts/end_om95_budget.py "$results" --report "$OUT/budget.md"
budget_rc=$?
[ "$baseline_rc" -eq 0 ] && [ "$budget_rc" -eq 0 ]
exit $?

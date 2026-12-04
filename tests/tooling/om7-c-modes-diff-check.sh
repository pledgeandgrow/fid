#!/bin/bash
# om7-c-modes-diff-check.sh — optimisation-roadmap OM7: the C path's
# pruned and optimized builds behave as the whole, unoptimized build does.
#
# Each program is built with `fid ccompile` four ways:
#   whole   FID_C_PRUNE=0 (the reference: every function, no mid-end)
#   pruned  the default
#   iropt   FID_C_IROPT=1 (OM21's mid-end, pruning on)
#   size    --size (OM81: -Os, sections, linker GC)
# and run; stdout, stderr and the exit status of each must equal the
# whole build's. Programs: tests/opt/corpus (OM2) and up to LIMIT suite
# programs of tests/bootstrap that have an `Expected output:` block and
# none of what makes a run differ from the next (threads, tasks, clocks,
# random numbers, sockets, processes, the environment, C libraries); a
# program whose whole build fails is skipped (counted, not failed).
# Lines with an address (0x...) are compared with the address masked.
#
#   FID=<compiler>   default release/fid.exe
#   CC=<compiler>    default zig cc
#   LIMIT=<n>        suite programs, default 200
#   MODES=<list>     default "pruned iropt size"
#   JOBS=<n>         programs built at once, default 2 (C compiles are big)
#   OUT=<dir>        default build/om7-modes (logs of each failure kept)
# Exit status: 0 when no program differs, else 1.
set -u
cd "$(dirname "$0")/../.."
FID=${FID:-release/fid.exe}
export CC=${CC:-zig cc}
LIMIT=${LIMIT:-200}
MODES=${MODES:-pruned iropt size}
JOBS=${JOBS:-2}
OUT=${OUT:-build/om7-modes}
mkdir -p "$OUT"

if [ ! -f "$FID" ]; then
    echo "SKIP: no compiler at $FID (set FID=)"
    exit 0
fi

# the programs
list="$OUT/programs.txt"
ls tests/opt/corpus/*.fd > "$list"
n=0
for f in tests/bootstrap/test_*.fd; do
    [ $n -ge "$LIMIT" ] && break
    case $f in *_fail.fd) continue ;; esac
    grep -q "Expected output" "$f" || continue
    grep -q "expect-error" "$f" && continue
    grep -qE 'spawn|thread|p_task_|p_executor|async |await |p_clock|clock_|p_time|random|p_rand|socket|p_net_|http|p_sleep|sleep\(|p_getenv|env_var|p_argv|arg_at|p_spawn_process|process|extern "C"|read_line|read_stdin|p_getpid|p_file_|read_file|write_file|p_dir_' "$f" && continue
    echo "$f" >> "$list"
    n=$((n + 1))
done
echo "om7: $(wc -l < "$list") programs ($n from the suite), modes: whole + $MODES"

one() {
    local f=$1
    local tag
    tag=$(basename "$f" .fd)
    local d="$OUT/$tag"
    mkdir -p "$d"
    if ! FID_C_PRUNE=0 "$FID" ccompile "$f" -o "$d/whole.exe" > "$d/whole.cc" 2>&1; then
        echo "SKIPPED $tag (the whole build fails)"
        return 0
    fi
    "$d/whole.exe" > "$d/whole.out" 2> "$d/whole.err" < /dev/null
    echo $? > "$d/whole.code"
    sed -i 's/0x[0-9a-fA-F]\+/0xADDR/g' "$d/whole.out" "$d/whole.err"
    local bad=0
    for m in $MODES; do
        local ok=1
        case $m in
            pruned) "$FID" ccompile "$f" -o "$d/$m.exe" > "$d/$m.cc" 2>&1 || ok=0 ;;
            iropt) FID_C_IROPT=1 "$FID" ccompile "$f" -o "$d/$m.exe" > "$d/$m.cc" 2>&1 || ok=0 ;;
            size) "$FID" ccompile "$f" --size -o "$d/$m.exe" > "$d/$m.cc" 2>&1 || ok=0 ;;
        esac
        if [ $ok -eq 0 ]; then
            echo "DIFF $tag $m: the build fails where the whole one builds"
            bad=1
            continue
        fi
        "$d/$m.exe" > "$d/$m.out" 2> "$d/$m.err" < /dev/null
        echo $? > "$d/$m.code"
        sed -i 's/0x[0-9a-fA-F]\+/0xADDR/g' "$d/$m.out" "$d/$m.err"
        for part in code out err; do
            if ! cmp -s "$d/whole.$part" "$d/$m.$part"; then
                echo "DIFF $tag $m: $part differs from the whole build"
                bad=1
            fi
        done
    done
    if [ $bad -eq 0 ]; then
        echo "SAME $tag"
        rm -rf "$d"
    fi
}
export -f one
export FID MODES OUT

xargs -P "$JOBS" -I{} bash -c 'one "$@"' _ {} < "$list" > "$OUT/results.txt"
same=$(grep -c '^SAME' "$OUT/results.txt")
skipped=$(grep -c '^SKIPPED' "$OUT/results.txt")
diffs=$(grep -c '^DIFF' "$OUT/results.txt")
grep '^DIFF' "$OUT/results.txt"
echo "om7-c-modes-diff-check: $same same, $diffs differences, $skipped skipped (whole build fails); logs in $OUT"
[ "$diffs" -eq 0 ]

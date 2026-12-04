#!/usr/bin/env bash
# tests/ml/bench.sh — the ML kernel scoreboard (aiml-roadmap AI13).
#
#   bash tests/ml/bench.sh
#   BACKENDS="emit ccompile" NUMPY=1 bash tests/ml/bench.sh
#
# Builds tests/ml/bench/bench_kernels.fd on each backend and runs it:
# matmul f64 (tensor.fd and a Fides loop) and f32, a q8 matmul, attention,
# conv2d, softmax, layer norm and RMS norm at n = 64, 128, ..., 4096, each
# size skipped when the previous one says it would take longer than LIMIT
# seconds. Prints GFLOP/s and GB/s per kernel and size, and the speed
# against the previous run of the same backend (x1.25 = 25% faster).
#
# Environment:
#   FID       the compiler (default release/fid.exe, else fid on PATH)
#   BACKENDS  emit (default), ccompile, or both ("emit ccompile")
#   LIMIT     seconds a size may take (default 2); MAX largest n (4096)
#   ONLY      kernels to run, comma separated (default all)
#   NUMPY=1   also run tests/ml/bench/bench_numpy.py (NumPy and PyTorch,
#             the same kernels and sizes; THREADS=1 for one thread)
#   RESULTS   where runs are kept (default ~/.cache/fid-ml-bench):
#             <backend>.txt is the last run, <backend>.prev.txt the one
#             before; never in the tree
#   OUT       build folder (default $TMPDIR/fid-ml-bench)
#   CC        C compiler for ccompile (default "zig cc" when on PATH)
# With the defaults the script takes about a minute on this machine
# (docs/archive/perf/ml-2026-11-28.md).
set -u
T0=$(date +%s)
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT" || exit 2
case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*) EXE=".exe"; export FID_HOME="$(cygpath -w "$ROOT")" ;;
    *) EXE=""; export FID_HOME="$ROOT" ;;
esac
if [ -z "${FID:-}" ]; then
    if [ -x release/fid.exe ]; then FID="$ROOT/release/fid.exe"
    elif [ -x release/fid ]; then FID="$ROOT/release/fid"
    else FID="$(command -v fid 2>/dev/null || true)"; fi
fi
[ -n "$FID" ] && [ -x "$FID" ] || { echo "bench.sh: no fid (set FID=<compiler>)" >&2; exit 2; }
BACKENDS="${BACKENDS:-emit}"
BACKENDS="${BACKENDS//,/ }"
LIMIT="${LIMIT:-2}"
MAX="${MAX:-4096}"
ONLY="${ONLY:-}"
RESULTS="${RESULTS:-${XDG_CACHE_HOME:-$HOME/.cache}/fid-ml-bench}"
OUT="${OUT:-${TMPDIR:-/tmp}/fid-ml-bench}"
mkdir -p "$RESULTS" "$OUT" || exit 2
if [ -z "${CC:-}" ] && command -v zig >/dev/null 2>&1; then export CC="zig cc"; fi
ARGS=(--limit "$LIMIT" --max "$MAX")
[ -n "$ONLY" ] && ARGS+=(--only "$ONLY")

# table of a run, with the speed against the previous one
report() {   # file, previous file
    awk -v prevf="$2" '
        BEGIN {
            while ((getline line < prevf) > 0) {
                split(line, f, " ")
                if (f[1] == "BENCH") prev[f[2] " " f[3]] = f[4]
            }
            printf "%-20s %5s %11s %9s %8s %9s %s\n", "kernel", "n", "seconds", "GFLOP/s", "GB/s", "vs prev", "check"
        }
        $1 == "BENCH" {
            key = $2 " " $3
            vs = "-"
            if (key in prev && $4 > 0) vs = sprintf("x%.2f", prev[key] / $4)
            printf "%-20s %5d %11.6f %9.3f %8.3f %9s %s\n", $2, $3, $4, $5, $6, vs, $7
        }
        $1 == "SKIP" { n_skip++; skipped = skipped sprintf("\n  %s", $0) }
        END { if (n_skip) printf "skipped %d:%s\n", n_skip, skipped }
    ' "$1"
}

fail=0
for b in $BACKENDS; do
    exe="$OUT/bench_kernels_$b$EXE"
    t1=$(date +%s)
    if ! "$FID" "$b" tests/ml/bench/bench_kernels.fd -o "$exe" > "$OUT/build_$b.txt" 2>&1 || [ ! -f "$exe" ]; then
        echo "bench.sh: build failed on $b ($OUT/build_$b.txt)"; grep -v '^\[' "$OUT/build_$b.txt" | tail -5
        fail=1; continue
    fi
    t2=$(date +%s)
    echo "== $b (built in $((t2 - t1)) s; fid: $FID)"
    if ! "$exe" "${ARGS[@]}" > "$OUT/run_$b.txt" 2>&1; then
        echo "bench.sh: bench_kernels failed on $b"; tail -5 "$OUT/run_$b.txt"; fail=1; continue
    fi
    tr -d '\r' < "$OUT/run_$b.txt" > "$OUT/run_$b.clean"
    [ -f "$RESULTS/$b.txt" ] && cp "$RESULTS/$b.txt" "$RESULTS/$b.prev.txt"
    { echo "# $(date -u +%Y-%m-%dT%H:%M:%SZ) backend $b limit $LIMIT fid $FID"; cat "$OUT/run_$b.clean"; } > "$RESULTS/$b.txt.new"
    report "$RESULTS/$b.txt.new" "$RESULTS/$b.prev.txt"
    mv "$RESULTS/$b.txt.new" "$RESULTS/$b.txt"
    if grep -q '^BENCH .* BAD ' "$OUT/run_$b.clean"; then
        echo "bench.sh: a kernel's result is wrong on $b (BAD above)"; fail=1
    fi
    echo "   ran in $(( $(date +%s) - t2 )) s"
done
if [ "${NUMPY:-0}" = 1 ]; then
    th="${THREADS:-0}"
    echo "== numpy/torch (threads ${th/#0/default})"
    if python tests/ml/bench/bench_numpy.py "${ARGS[@]}" --threads "$th" > "$OUT/run_numpy.txt" 2>&1; then
        tr -d '\r' < "$OUT/run_numpy.txt" > "$OUT/run_numpy.clean"
        name="numpy-t$th"
        [ -f "$RESULTS/$name.txt" ] && cp "$RESULTS/$name.txt" "$RESULTS/$name.prev.txt"
        cp "$OUT/run_numpy.clean" "$RESULTS/$name.txt"
        head -1 "$OUT/run_numpy.clean"
        report "$RESULTS/$name.txt" "$RESULTS/$name.prev.txt"
    else
        echo "bench.sh: bench_numpy.py failed"; tail -5 "$OUT/run_numpy.txt"; fail=1
    fi
fi
echo "bench.sh: $(( $(date +%s) - T0 )) s in all; runs kept in $RESULTS"
exit $fail

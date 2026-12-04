#!/bin/bash
# bench/quiet-run.sh — the scoreboard run (CN21): the core, work and game sets
# of bench/run.sh on a quiet machine, each program RUNS times, the results as
# JSON, then docs/benchmarks.md's scoreboard from them.
#
#   FID=release/fid.exe bash bench/quiet-run.sh            measure; print the scoreboard
#   WRITE=1 FID=release/fid.exe bash bench/quiet-run.sh    and write it into the page
#   SETS="core work" RUNS=7 bash bench/quiet-run.sh
#
# Stop every other build first: QUIET=refuse (the default here) makes run.sh
# refuse to start while more than QUIET_MAX_PCT (20) percent of the CPU is
# busy, waiting up to QUIET_WAIT (300) seconds for it to calm down, and
# exit 3 when the machine became busy during a set. A set that is refused
# or became busy stops the whole run; its JSON is kept (marked busy) and the
# scoreboard is not written. The result files go to OUTDIR (default
# bench/out/scoreboard/<date>-<commit>/), one per set, beside the tables.
#
# Then, on another commit or binary: bench/compare.py old/<set>.json
# new/<set>.json fails on a slowdown over 5% beyond the spread (BM9).
set -u
cd "$(dirname "$0")" || exit 1
SETS="${SETS:-core work game}"
export RUNS="${RUNS:-5}"
export QUIET="${QUIET:-refuse}"
export QUIET_WAIT="${QUIET_WAIT:-300}"
COMMIT=$(git -C .. rev-parse --short HEAD 2>/dev/null || echo unknown)
OUTDIR="${OUTDIR:-$PWD/out/scoreboard/$(date +%F)-$COMMIT}"
mkdir -p "$OUTDIR"
PY=python3
command -v python3 >/dev/null 2>&1 && python3 -c '' 2>/dev/null || PY=python

FILES=()
for s in $SETS; do
  suite="$s"; [ "$s" = core ] && suite=""
  echo "== set $s (RUNS=$RUNS, QUIET=$QUIET) =="
  SUITE="$suite" RESULTS="$OUTDIR/$s.json" bash ./run.sh | tee "$OUTDIR/$s.md"
  rc=${PIPESTATUS[0]}
  if [ "$rc" -ne 0 ]; then
    echo "quiet-run.sh: set $s stopped with exit $rc (3: the machine was busy); no scoreboard." >&2
    exit "$rc"
  fi
  FILES+=("$OUTDIR/$s.json")
done

if [ "${WRITE:-0}" = 1 ]; then
  "$PY" scoreboard.py "${FILES[@]}"
else
  "$PY" scoreboard.py --print "${FILES[@]}"
  echo
  echo "Not written into docs/benchmarks.md: WRITE=1, or python3 bench/scoreboard.py ${FILES[*]}"
fi

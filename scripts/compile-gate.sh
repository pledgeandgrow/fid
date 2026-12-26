#!/bin/bash
# compile-gate.sh — the compile-time gate of the own backend
# (docs/roadmap/llvm-roadmap.md SP15): fid's per-stage times on a fixed set
# of programs, compared with a baseline file; a stage slower than the
# baseline by more than LIMIT_PCT percent fails the gate, as does a build
# that fails outright.
#
# Times come from `fid emit --time`, which prints `[time] <stage>: <ms> ms`
# per stage (compiler.fd's time_report). The baseline is
# scripts/compile-gate.baseline, one `name|stage|ms` triple per line.
#
# Usage:
#   scripts/compile-gate.sh [--save]
#   FID=<fid>        the compiler (default release/fid.exe, else release/fid)
#   TARGET=<triple>  the emit target (default x86_64-linux)
#   LIMIT_PCT=<n>    allowed slowdown over the baseline (default 10)
#   RUNS=<n>         best-of runs per program (default 3)
#   MIN_MS=<n>       stages under this many ms are noise and skipped
#                    (default 40; the `total` line is always compared)
#   COMPILE_GATE_BASE=<file>  the baseline file (default
#                    scripts/compile-gate.baseline)
#   OUT=<dir>        logs and the scratch run.txt (default build/compile-gate)
#   PROGS=<files>    fixed corpus (default hello, hashmap and tasks; a test can
#                    replace it, a release run should not)
#   --save           replace the baseline with this run's numbers
#
# Every measurement is cold (FIDES_NO_CACHE=1): a cache hit can omit the
# stage's [time] row entirely, which must not look like a disappeared pass.
#
# Times depend on the machine. CI (.github/workflows/bench.yml) builds the
# base commit's fid and this commit's on the same runner: the base one
# records a scratch baseline (COMPILE_GATE_BASE, --save), this one is
# checked against it. The checked-in baseline is for one local machine.
set -u
cd "$(dirname "$0")/.." || exit 1
FID="${FID:-}"
if [ -z "$FID" ]; then
  if [ -x release/fid.exe ]; then FID=release/fid.exe; else FID=release/fid; fi
fi
TARGET="${TARGET:-x86_64-linux}"
LIMIT_PCT="${LIMIT_PCT:-10}"
RUNS="${RUNS:-3}"
MIN_MS="${MIN_MS:-40}"
BASE="${COMPILE_GATE_BASE:-scripts/compile-gate.baseline}"
OUT="${OUT:-build/compile-gate}"
PROGS="${PROGS:-tests/bootstrap/hello.fd tests/bootstrap/test_hashmap.fd tests/bootstrap/test_tasks.fd}"
SAVE=0
[ "${1:-}" = "--save" ] && SAVE=1
mkdir -p "$OUT"

# The measured set: a small program and two medium ones, all in the suite.
# The native backend has no external linker: nat data+image and write are its
# link/image stages. Together the rows cover parse, check, lower, optimize,
# code generation and image write/link; every row is compared independently.

out="$OUT/run.txt"
: > "$out"
for prog in $PROGS; do
  name=$(basename "$prog" .fd)
  best=""
  r=0
  while [ "$r" -lt "$RUNS" ]; do
    log="$OUT/$name.$r.log"
    if ! FIDES_NO_CACHE=1 "$FID" emit "$prog" --target "$TARGET" -o "$OUT/$name" --time > "$log" 2>&1; then
      echo "FAIL $prog: emit failed"
      cat "$log"
      exit 1
    fi
    # Best of RUNS by the `[time] total` line.
    total=$(grep -a '^\[time\] total:' "$log" | sed 's/[^0-9]//g')
    if [ -z "$total" ]; then
      echo "FAIL $prog: no numeric [time] total row"
      cat "$log"
      exit 1
    fi
    if [ -z "$best" ] || [ "$total" -lt "$best" ]; then
      best=$total
      cp "$log" "$OUT/$name.log"
    fi
    r=$((r + 1))
  done
  # Stage lines of the best run, as name|stage|ms triples.
  grep -a '^\[time\]' "$OUT/$name.log" \
    | sed "s/^\[time\] \(.*\): \([0-9]*\) ms/$name|\1|\2/" >> "$out"
  if ! grep -q "^$name|" "$out"; then
    echo "FAIL $prog: no parseable [time] stage rows"
    exit 1
  fi
done

if [ "$SAVE" = 1 ] || [ ! -f "$BASE" ]; then
  cp "$out" "$BASE"
  echo "compile-gate: baseline saved to $BASE"
  exit 0
fi

# Compare per stage: now vs baseline, fail over LIMIT_PCT.
bad=0
while IFS='|' read -r name stage ms; do
  base=$(awk -F'|' -v n="$name" -v s="$stage" '$1 == n && $2 == s {print $3}' "$BASE")
  if [ -z "$base" ]; then
    echo "note: $name $stage not in the baseline (skipped)"
    continue
  fi
  if [ "$base" -lt "$MIN_MS" ] && [ "$stage" != "total" ]; then continue; fi
  if [ "$base" -eq 0 ]; then base=1; fi
  pct=$(( (ms - base) * 100 / base ))
  if [ "$pct" -gt "$LIMIT_PCT" ]; then
    echo "FAIL $name $stage: ${ms}ms vs ${base}ms baseline (+${pct}%, limit ${LIMIT_PCT}%)"
    bad=$((bad + 1))
  fi
done < "$out"

# A disappeared stage is not an improvement to skip: its time may have been
# hidden by renaming or dropping the measurement. Check only programs in this
# run, so a deliberately reduced smoke corpus does not demand the other ones.
while IFS='|' read -r name stage base; do
  grep -q "^$name|" "$out" || continue
  if ! awk -F'|' -v n="$name" -v s="$stage" '$1 == n && $2 == s {found=1} END {exit !found}' "$out"; then
    echo "FAIL $name $stage: stage row disappeared from the current run"
    bad=$((bad + 1))
  fi
done < "$BASE"

if [ "$bad" = 0 ]; then echo "compile-gate: passed (limit ${LIMIT_PCT}%)"; else echo "compile-gate: $bad stages over the limit or missing"; fi
exit $bad

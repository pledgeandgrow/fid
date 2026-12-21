#!/bin/bash
# compile-budget-check.sh — the compile-time budget on compiler-sized input:
# the time complement to bench/compile-mem.sh, which gates peak memory
# against bench/compile-mem-baseline.txt the same way (CN39). This is
# vision.md principle 14 made mechanical: "measure the cost of new checker
# work before merging" — a new checker feature that quietly erases a win
# now fails a gate instead of a principle.
#
#   bash scripts/compile-budget-check.sh                measure; compare with the baseline
#   bash scripts/compile-budget-check.sh --save         record the baseline (release build, quiet machine)
#   BASE_FID=<base fid> FID=<head fid> bash scripts/compile-budget-check.sh --ab
#                                                       base against head on this machine (CI mode)
#   FID=release/fid.exe LIMIT_PCT=15 bash scripts/compile-budget-check.sh
#   ITEMS="check@compiler/main.fd emit@compiler/main.fd" bash scripts/compile-budget-check.sh
#
# Each item is <command>@<program>, measured as the wall clock of one cold
# `fid <command> <program>` run (FIDES_NO_CACHE=1, like compile-mem.sh — the
# baseline must be recorded the same way). `gen:<lines>` is bench/gen_lines.py's
# program of that many lines. The default items keep a run near three
# minutes per compiler: check and dump-c of compiler/main.fd, and check,
# dump-c and emit of a 100k-line program. The full set — emit of
# compiler/main.fd included (native self-emit: minutes, the 5.4 GiB
# number) — is a nightly override:
#   ITEMS="check@compiler/main.fd dump-c@compiler/main.fd emit@compiler/main.fd check@gen:100000 dump-c@gen:100000 emit@gen:100000"
#
# The check fails (exit 1) when an item grew by more than LIMIT_PCT
# (default 15) over its comparison — the baseline file (BASE, default
# scripts/compile-budget-baseline.txt, lines "<item> <ms>") or, with --ab,
# BASE_FID on this machine — and exits 2 when a compile failed. Items
# under FLOOR_MS (default 250) are not compared (process start dominates
# them). There is no absolute CAP yet on purpose: the budgets vision.md
# owes (10,000 lines under 2 s, 1,000 under 200 ms) are goals, not
# measurements; record them with --save on a release build once and set
# caps in a follow-up rather than shipping invented thresholds.
#
# CI: one job, --ab against the base commit's compiler (bench.yml's
# compile-mem step is the pattern; no baseline file needed — the runner's
# own numbers are compared). Wiring is the workflow owner's call;
# .github/workflows was being edited when this was written:
#   - name: compile-time budget
#     run: BASE_FID=<base-commit fid> FID=<head fid> bash scripts/compile-budget-check.sh --ab
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 2
if [ -n "${FID:-}" ] && [ -e "$FID" ]; then FID="$(cd "$(dirname "$FID")" && pwd)/$(basename "$FID")"; fi
if [ -n "${BASE_FID:-}" ] && [ -e "$BASE_FID" ]; then BASE_FID="$(cd "$(dirname "$BASE_FID")" && pwd)/$(basename "$BASE_FID")"; fi
if [ -n "${BASE:-}" ]; then BASE="$(cd "$(dirname "$BASE")" && pwd)/$(basename "$BASE")"; fi
LIMIT_PCT="${LIMIT_PCT:-15}"
FLOOR_MS="${FLOOR_MS:-250}"
BASE="${BASE:-$ROOT/scripts/compile-budget-baseline.txt}"
ITEMS="${ITEMS:-check@compiler/main.fd dump-c@compiler/main.fd check@gen:100000 dump-c@gen:100000 emit@gen:100000}"
X=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) X=".exe" ;; esac
if [ -z "${FID:-}" ]; then
  for c in release/fid$X release/fid-dev$X release/stage0/fid$X; do
    if [ -x "$c" ]; then FID="$(cd "$(dirname "$c")" && pwd)/$(basename "$c")"; break; fi
  done
fi
[ -n "${FID:-}" ] || { echo "no fid compiler found (set FID)"; exit 2; }
PY=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c "import sys" >/dev/null 2>&1; then PY="$c"; break; fi
done
[ -n "$PY" ] || { echo "no working python found (python3 or python)"; exit 2; }
OUT="${OUT:-$ROOT/build/compile-budget}"
mkdir -p "$OUT"
# absolute: gen_lines.py runs from bench/ and must be handed an absolute dir
OUT="$(cd "$OUT" && pwd)"
MODE="${1:-}"
if [ "$MODE" = --ab ] && [ -z "${BASE_FID:-}" ]; then echo "--ab needs BASE_FID"; exit 2; fi

# prog <spec>: the program's path relative to the repository root
prog() {
  case $1 in
    gen:*)
      local n=${1#gen:}
      local d="$OUT/gen$n"
      if [ ! -f "$d/prog.fd" ]; then
        mkdir -p "$d"; (cd bench && "$PY" gen_lines.py "$n" "$d") > /dev/null || return 1
      fi
      echo "${d#"$ROOT"/}/prog.fd" ;;
    *) echo "$1" ;;
  esac
}

# time_ms <fid> <item>: prints the wall clock of one cold run in ms, or "failed"
time_ms() {
  local fid=$1 item=$2 cmd=${2%%@*} spec=${2#*@} p args r t0 t1
  p=$(prog "$spec") || { echo failed; return; }
  case $cmd in
    emit) args=(emit "$p" -o "$OUT/emit-$(echo "$spec" | tr -c 'a-zA-Z0-9' _)$X") ;;
    *) args=("$cmd" "$p") ;;
  esac
  t0=$(date +%s%3N)
  (cd "$ROOT" && FIDES_NO_CACHE=1 "$fid" "${args[@]}") > "$OUT/last.log" 2>&1
  local rc=$?
  t1=$(date +%s%3N)
  if [ "$rc" != 0 ]; then echo failed; return; fi
  echo $((t1 - t0))
}

fail=0
broke=0
declare -A NOW=() WAS=()
for item in $ITEMS; do
  NOW[$item]=$(time_ms "$FID" "$item")
  [ "$MODE" = --ab ] && WAS[$item]=$(time_ms "$BASE_FID" "$item")
done

if [ "$MODE" = --save ]; then
  : > "$BASE"
  for item in $ITEMS; do
    [ "${NOW[$item]}" = failed ] && { echo "FAILED: $item"; broke=1; continue; }
    echo "$item ${NOW[$item]}" >> "$BASE"
  done
  echo "baseline saved to $BASE:"; cat "$BASE"
  [ $broke -ne 0 ] && exit 2
  exit 0
fi

echo "| Item | before ms | now ms | change | verdict |"
echo "|---|---|---|---|---|"
for item in $ITEMS; do
  now=${NOW[$item]}
  if [ "$MODE" = --ab ]; then was=${WAS[$item]}
  else was=$(awk -v k="$item" '$1 == k {print $2}' "$BASE" 2>/dev/null); fi
  [ -z "$was" ] && was="-"
  if [ "$now" = failed ]; then echo "| $item | $was | failed | - | FAILED |"; broke=1; continue; fi
  verdict=ok; change="-"
  if [ "$was" != "-" ] && [ "$was" != failed ] && [ "$was" -gt 0 ]; then
    pct=$(( (now - was) * 100 / was ))
    change="$(printf '%+d%%' "$pct")"
    if [ "$pct" -gt "$LIMIT_PCT" ] && [ "$now" -ge "$FLOOR_MS" ]; then verdict="GREW (over ${LIMIT_PCT}%)"; fail=1; fi
  elif [ "$was" = "-" ]; then
    verdict="no baseline (informational; record with --save)"
  fi
  echo "| $item | $was | $now | $change | $verdict |"
done
echo
echo "Wall clock of one cold (FIDES_NO_CACHE=1) run in ms; $(date +%F), $(uname -s) $(uname -m); fid=$FID."
[ $broke -ne 0 ] && exit 2
exit $fail
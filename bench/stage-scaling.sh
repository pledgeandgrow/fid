#!/bin/bash
# bench/stage-scaling.sh — every compile stage checked for super-linear
# growth (cons-roadmap CN40).
#
#   bash bench/stage-scaling.sh                    25k, 50k, 100k, 200k, 400k
#   SIZES="25000 100000" bash bench/stage-scaling.sh
#   FID=release/fid.exe BUDGET=1.25 bash bench/stage-scaling.sh
#   BUDGET_iropt=1.4 ...                           one stage's own budget
#   STAGES="lex parse typecheck" ...               only these stages
#
# The programs are bench/gen_lines.py's (the compile-speed benchmark's,
# CN35): functions of about 15 lines in call chains of 100, all reachable
# from main. For each size the compiler runs three times:
#   fid check   --time   lex, parse, the step before type checking (imports,
#                        the merge and desugar passes, tc register), type
#                        check, borrow check, mono
#   fid dump-c  --time   lowering, C generation
#   fid emit    --time   iropt, and the native backend of the host: pe_ir on
#                        Windows (`emit`), nat_ir elsewhere
#   fid emit --target x86_64-linux --time (on Windows) or
#   fid emit --target x86_64-windows --time (elsewhere): the other backend
#                        (a failure of this cross build leaves its row out
#                        and is not a failure of the check)
# and the `[time]`/`[prof]` row of each stage is read. A stage's growth is
# the exponent k of time ~ lines^k, fitted (least squares on log-log) over
# every size whose time is at least FLOOR_MS (default 20 ms: smaller times
# are mostly the clock's resolution). Linear is 1.0; the stage fails when
# its exponent is over its budget (BUDGET_<stage>, else BUDGET, default
# 1.25) and its time at the largest size is at least SLOW_MS (default
# 500 ms: a stage that stays that fast at 400k lines grows harmlessly).
# A stage with fewer than two sizes over the floor is "small".
#
# Prints one table (markdown) and exits 1 when a stage is over its budget,
# 2 when the compiler failed on a program. Times are wall clock of one run
# each (RUNS=n: best of n); time on a quiet machine. Outputs and logs go to
# OUT (default bench/out/stage-scaling).
set -u
# FID and OUT may be given relative to where the script is started
if [ -n "${FID:-}" ] && [ -e "$FID" ]; then FID="$(cd "$(dirname "$FID")" && pwd)/$(basename "$FID")"; fi
if [ -n "${OUT:-}" ]; then mkdir -p "$OUT" && OUT="$(cd "$OUT" && pwd)"; fi
cd "$(dirname "$0")" || exit 2
RUNS="${RUNS:-1}"
SIZES="${SIZES:-25000 50000 100000 200000 400000}"
BUDGET="${BUDGET:-1.25}"
FLOOR_MS="${FLOOR_MS:-20}"
SLOW_MS="${SLOW_MS:-500}"
ALL_STAGES="lex parse pretc typecheck borrowck mono lower cgen iropt pe_ir nat_ir"
STAGES="${STAGES:-$ALL_STAGES}"
X=""
HOST=other
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) X=".exe"; HOST=windows ;; esac
if [ -z "${FID:-}" ]; then
  for c in ../release/fid$X ../release/stage0/fid$X ../release/fid-dev$X; do
    if [ -x "$c" ]; then FID="$c"; break; fi
  done
fi
[ -n "${FID:-}" ] || { echo "no fid compiler found (set FID)"; exit 2; }
FID="$(cd "$(dirname "$FID")" && pwd)/$(basename "$FID")"
PY=python3; command -v python3 >/dev/null 2>&1 || PY=python
OUT="${OUT:-$(pwd)/out/stage-scaling}"
mkdir -p "$OUT"
ROOT="$(cd .. && pwd)"

want() { case " $STAGES " in *" $1 "*) return 0 ;; esac; return 1; }

# row <log> <pattern>: the ms of a "[time] <pattern>: N ms" line (sum of all
# matching lines; pattern is an extended regex of the row name)
row() {
  tr -d '\r' < "$1" | sed -n -E "s/^\[time\] ($2): ([0-9]+) ms$/\2/p" \
    | awk 'BEGIN{s=0;n=0} {s+=$1;n++} END{if(n) print s; else print ""}'
}
# prow <log> <name>: the ms of a "[prof] <name>: Nms" line
prow() {
  tr -d '\r' < "$1" | sed -n -E "s/^\[prof\] $2: ([0-9]+)ms.*$/\1/p" | head -1
}

# run <log> <stdout file> <args...>: best of RUNS (by total wall), its log
# (stderr: the [time] rows) kept; stdout goes to the file (dump-c's C)
run() {
  local log=$1 sout=$2 best="" t0 t1 ms r
  shift 2
  for r in $(seq 1 "$RUNS"); do
    t0=$(date +%s%N)
    (cd "$ROOT" && FIDES_NO_CACHE=1 "$FID" "$@" --time) > "$sout" 2> "$log.tmp"
    local rc=$?
    t1=$(date +%s%N)
    ms=$(( (t1 - t0) / 1000000 ))
    if [ $rc -ne 0 ]; then
      echo "FAILED: fid $* (exit $rc), log $log"; mv "$log.tmp" "$log"; return 1
    fi
    if [ -z "$best" ] || [ "$ms" -lt "$best" ]; then best=$ms; mv "$log.tmp" "$log"; fi
  done
  rm -f "$log.tmp"
  return 0
}

declare -A T=()
failed=0
for n in $SIZES; do
  d="$OUT/$n"
  mkdir -p "$d"
  if [ ! -f "$d/prog.fd" ]; then
    "$PY" gen_lines.py "$n" "$d" > /dev/null || { echo "gen_lines.py failed"; exit 2; }
  fi
  rel="${d#"$ROOT"/}"
  if want lex || want parse || want pretc || want typecheck || want borrowck || want mono; then
    if run "$d/check.log" "$d/check.out" check "$rel/prog.fd"; then
      T[lex,$n]=$(prow "$d/check.log" "user lex")
      T[parse,$n]=$(prow "$d/check.log" "user parse")
      T[pretc,$n]=$(row "$d/check.log" "imports|merge: [a-z +]+|merge\+desugar|tc register")
      T[typecheck,$n]=$(row "$d/check.log" "typecheck")
      T[borrowck,$n]=$(row "$d/check.log" "borrowck")
      T[mono,$n]=$(row "$d/check.log" "mono")
    else failed=1; fi
  fi
  if want lower || want cgen; then
    if run "$d/dumpc.log" "$d/prog.c" dump-c "$rel/prog.fd"; then
      T[lower,$n]=$(row "$d/dumpc.log" "lower")
      T[cgen,$n]=$(row "$d/dumpc.log" "C generation")
    else failed=1; fi
  fi
  if want iropt || { want pe_ir && [ $HOST = windows ]; } || { want nat_ir && [ $HOST != windows ]; }; then
    if run "$d/emit.log" "$d/emit.out" emit "$rel/prog.fd" -o "$rel/prog$X"; then
      T[iropt,$n]=$(row "$d/emit.log" "iropt")
      if [ $HOST = windows ]; then T[pe_ir,$n]=$(row "$d/emit.log" "native code")
      else T[nat_ir,$n]=$(row "$d/emit.log" "native code"); fi
    else failed=1; fi
  fi
  if [ $HOST = windows ] && want nat_ir; then
    if run "$d/emit-nat.log" "$d/emit-nat.out" emit "$rel/prog.fd" --target x86_64-linux -o "$rel/prog.elf"; then
      T[nat_ir,$n]=$(row "$d/emit-nat.log" "native code")
    else echo "  (the other backend's row is left out)"; fi
  fi
  if [ $HOST != windows ] && want pe_ir; then
    if run "$d/emit-pe.log" "$d/emit-pe.out" emit "$rel/prog.fd" --target x86_64-windows -o "$rel/prog.exe"; then
      T[pe_ir,$n]=$(row "$d/emit-pe.log" "native code")
    else echo "  (the other backend's row is left out)"; fi
  fi
done

label() {
  case $1 in
    lex) echo "lex" ;; parse) echo "parse" ;; pretc) echo "before type check" ;;
    typecheck) echo "type check" ;; borrowck) echo "borrow check" ;; mono) echo "mono" ;;
    lower) echo "lowering" ;; cgen) echo "C generation" ;; iropt) echo "iropt" ;;
    pe_ir) echo "pe_ir" ;; nat_ir) echo "nat_ir" ;;
  esac
}

head="| Stage |"; sep="|---|"
for n in $SIZES; do head="$head ${n} |"; sep="$sep---|"; done
echo "$head exponent | budget | verdict |"
echo "$sep---|---|---|"
over=0
for s in $ALL_STAGES; do
  want "$s" || continue
  line="| $(label "$s") |"
  pts=""
  last=""
  for n in $SIZES; do
    v="${T[$s,$n]:-}"
    line="$line ${v:--} |"
    [ -n "$v" ] && { pts="$pts $n:$v"; last=$v; }
  done
  bvar="BUDGET_$s"
  b="${!bvar:-$BUDGET}"
  # least-squares slope of log(ms) on log(lines) over the points >= FLOOR_MS
  k=$(echo "$pts" | tr ' ' '\n' | awk -F: -v floor="$FLOOR_MS" '
    NF == 2 && $2 >= floor { x = log($1); y = log($2); n++; sx += x; sy += y; sxx += x*x; sxy += x*y }
    END { if (n < 2) { print "small"; exit } d = n*sxx - sx*sx; if (d == 0) { print "small"; exit }
          printf "%.2f\n", (n*sxy - sx*sy) / d }')
  verdict="ok"
  if [ "$k" = small ]; then
    verdict="small"
  elif [ -z "$last" ]; then
    verdict="no data"
  elif awk -v k="$k" -v b="$b" 'BEGIN { exit !(k > b) }'; then
    if [ "$last" -ge "$SLOW_MS" ]; then verdict="OVER"; over=1; else verdict="over (fast: ${last} ms)"; fi
  fi
  echo "$line $k | $b | $verdict |"
done
echo
echo "Milliseconds per stage, best of $RUNS; exponent k of time ~ lines^k (1.0 is linear) over"
echo "the sizes at or above ${FLOOR_MS} ms; $(date +%F), $(uname -s) $(uname -m); fid=$FID."
[ $failed -ne 0 ] && exit 2
exit $over

#!/bin/bash
# bench/compile-mem.sh — how much memory a compile takes (cons-roadmap CN39).
#
#   bash bench/compile-mem.sh                 measure; compare with the baseline
#   bash bench/compile-mem.sh --save          record the baseline
#   bash bench/compile-mem.sh --ab            BASE_FID and FID in turn, here
#   FID=release/fid.exe LIMIT_PCT=25 CAP_MB=8192 bash bench/compile-mem.sh
#   ITEMS="check@compiler/main.fd emit@gen:1000000" bash bench/compile-mem.sh
#
# Each item is <command>@<program>: `fid <command> <program>` runs once
# (dump-c's C is discarded, emit writes into OUT) and its peak memory is
# read by bench/peakmem.py --commit: on Windows the peak commit (what the
# machine's commit limit is charged: the wall builds hit on this project's
# machines), on Linux and macOS the peak resident size. A program
# `gen:<lines>` is bench/gen_lines.py's program of that many lines (the
# compile-speed benchmark's, CN35). The default items: check, dump-c and
# emit of compiler/main.fd and of a 100k-line program.
#
# The check fails (exit 1) when
#   - an item's peak is over CAP_MB (default 8192: CN39's bound), or
#   - it grew by more than LIMIT_PCT (default 25) over the baseline: the
#     file BASE (default bench/compile-mem-baseline.txt, lines "<item> <MB>")
#     or, with --ab, the same item compiled by BASE_FID on this machine
#     (what bench.yml does: the base commit's fid and the head's, so the
#     runner's own numbers are compared);
# and exits 2 when a compile failed. Items under FLOOR_MB (default 64) are
# not compared (process start dominates them).
set -u
if [ -n "${FID:-}" ] && [ -e "$FID" ]; then FID="$(cd "$(dirname "$FID")" && pwd)/$(basename "$FID")"; fi
if [ -n "${BASE_FID:-}" ] && [ -e "$BASE_FID" ]; then BASE_FID="$(cd "$(dirname "$BASE_FID")" && pwd)/$(basename "$BASE_FID")"; fi
if [ -n "${BASE:-}" ]; then BASE="$(cd "$(dirname "$BASE")" && pwd)/$(basename "$BASE")"; fi
cd "$(dirname "$0")" || exit 2
ROOT="$(cd .. && pwd)"
LIMIT_PCT="${LIMIT_PCT:-25}"
CAP_MB="${CAP_MB:-8192}"
FLOOR_MB="${FLOOR_MB:-64}"
BASE="${BASE:-$(pwd)/compile-mem-baseline.txt}"
ITEMS="${ITEMS:-check@compiler/main.fd dump-c@compiler/main.fd emit@compiler/main.fd check@gen:100000 dump-c@gen:100000 emit@gen:100000}"
X=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) X=".exe" ;; esac
if [ -z "${FID:-}" ]; then
  for c in ../release/fid$X ../release/stage0/fid$X ../release/fid-dev$X; do
    if [ -x "$c" ]; then FID="$(cd "$(dirname "$c")" && pwd)/$(basename "$c")"; break; fi
  done
fi
[ -n "${FID:-}" ] || { echo "no fid compiler found (set FID)"; exit 2; }
PY=python3; command -v python3 >/dev/null 2>&1 || PY=python
OUT="${OUT:-$(pwd)/out/compile-mem}"
mkdir -p "$OUT"
MODE="${1:-}"
if [ "$MODE" = --ab ] && [ -z "${BASE_FID:-}" ]; then echo "--ab needs BASE_FID"; exit 2; fi

# prog <spec>: the program's path relative to the repository root
prog() {
  case $1 in
    gen:*)
      local n=${1#gen:}
      local d="$OUT/gen$n"
      if [ ! -f "$d/prog.fd" ]; then
        mkdir -p "$d"; "$PY" gen_lines.py "$n" "$d" > /dev/null || return 1
      fi
      echo "${d#"$ROOT"/}/prog.fd" ;;
    *) echo "$1" ;;
  esac
}

# measure <fid> <item>: prints the peak in MB, or "failed"
measure() {
  local fid=$1 item=$2 cmd=${2%%@*} spec=${2#*@} p args r kb rc
  p=$(prog "$spec") || { echo failed; return; }
  case $cmd in
    emit) args=(emit "$p" -o "$OUT/emit-$(echo "$spec" | tr -c 'a-zA-Z0-9' _)$X") ;;
    *) args=("$cmd" "$p") ;;
  esac
  r=$(cd "$ROOT" && FIDES_NO_CACHE=1 "$PY" bench/peakmem.py --commit "$fid" "${args[@]}")
  kb=${r%% *}; rc=${r##* }
  if [ "$rc" != 0 ] || [ -z "$kb" ] || [ "$kb" -lt 0 ]; then echo failed; return; fi
  echo $(( (kb + 1023) / 1024 ))
}

fail=0
broke=0
declare -A NOW=() WAS=()
for item in $ITEMS; do
  NOW[$item]=$(measure "$FID" "$item")
  [ "$MODE" = --ab ] && WAS[$item]=$(measure "$BASE_FID" "$item")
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

echo "| Item | before MB | now MB | change | verdict |"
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
    if [ "$pct" -gt "$LIMIT_PCT" ] && [ "$now" -ge "$FLOOR_MB" ]; then verdict="GREW (over ${LIMIT_PCT}%)"; fail=1; fi
  fi
  if [ "$now" -gt "$CAP_MB" ]; then verdict="OVER ${CAP_MB} MB"; fail=1; fi
  echo "| $item | $was | $now | $change | $verdict |"
done
echo
echo "Peak $( [ -n "$X" ] && echo commit || echo resident ) memory in MB, one run each; $(date +%F), $(uname -s) $(uname -m); fid=$FID."
[ $broke -ne 0 ] && exit 2
exit $fail

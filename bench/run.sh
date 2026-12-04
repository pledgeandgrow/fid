#!/bin/bash
# bench/run.sh — the same programs in Fides, Rust, Zig, C++ and Go, built and
# timed with one command (competitive roadmap BM1).
#
#   ./bench/run.sh [bench ...]          default: every program in bench/fides/
#   RUNS=5 ./bench/run.sh fib           5 runs of each instead of 3
#   FID=path/to/fid ./bench/run.sh      the Fides compiler to measure
#   SUITE=game ./bench/run.sh           another set: bench/game/ (the
#                                       Benchmarks Game, BM3); default the
#                                       programs of bench/fides/ etc.
#   LANGS="fides fides-c" ./bench/run.sh  only these columns (of fides
#                                       fides-c rust zig cpp cpp-gcc go)
#   RESULTS=path.json ./bench/run.sh    where the JSON results go (below)
#   QUIET=refuse ./bench/run.sh         refuse a busy machine (below)
#
# Each program prints one number; a language whose output differs from the
# Fides one is reported as WRONG, not timed. A language whose toolchain is
# missing is reported as "-". Fides runs two ways: native (`fid emit`; on
# Linux `--target x86_64-linux` or `aarch64-linux`, the machine layer: a plain
# `emit` there goes through C) and through C (`fid ccompile`, needs a C
# compiler; CC or zig cc).
#
# Rivals are built the way a good programmer of that language would ship
# them: rustc -C opt-level=3, zig -O ReleaseFast, clang++ -O2 (a real Clang
# when one is on the PATH, zig c++ otherwise), g++ -O2 (GCC, when on the
# PATH), go build.
#
# Each program runs RUNS times (CN21, BM8). A cell is the median wall-clock
# time and the spread of the runs, (slowest - fastest) / median: "0.810 ±3%";
# a spread over SPREAD_FLAG_PCT (default 10) percent is flagged "!": the
# machine was not quiet, or the program is not steady. STAT=best puts the
# fastest run in the cell instead of the median (the tables before Dec 4).
#
# Quiet machine (CN21; bench/quiet.sh): the CPU share busy is sampled before
# the first program, before each program's row and after the last, never
# while one of our programs runs. QUIET=mark (default) names busy samples
# under the table and marks the run busy in the JSON; QUIET=refuse does not
# start on a busy machine (exit 3; QUIET_WAIT=<s> waits for it to calm
# down first) and exits 3 at the end when a later sample was busy, after
# writing everything; QUIET=off takes no samples. QUIET_MAX_PCT (default
# 20) is the busy threshold.
#
# Results: the Markdown table goes to stdout; the same results, every run's
# time included, go to RESULTS (default bench/out/results-<suite>.json) as
# JSON with the commit, the fid binary's SHA-256 and `fid version`, the
# toolchains and the load samples. bench/compare.py compares two such files
# (BM9); bench/scoreboard.py writes docs/benchmarks.md's scoreboard from
# them (BM10). bench/versions.txt pins the toolchains: a version that
# differs is named under the table (BM2).
set -u
START_DIR=$PWD
cd "$(dirname "$0")" || exit 1
RUNS="${RUNS:-3}"
X=""
EMIT_FLAGS=""
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*) X=".exe" ;;
  Linux) case "$(uname -m)" in
           x86_64) EMIT_FLAGS="--target x86_64-linux" ;;
           aarch64|arm64) EMIT_FLAGS="--target aarch64-linux" ;;
         esac ;;
esac
# the program set: bench/<lang>/ by default, bench/$SUITE/<lang>/ otherwise
SUITE="${SUITE:-}"
SD=""
[ -n "$SUITE" ] && SD="$SUITE/"
[ -z "$SUITE" ] || [ -d "$SUITE/fides" ] || { echo "no bench/$SUITE/fides/"; exit 2; }
if [ -z "${FID:-}" ]; then
  for c in ../release/stage0/fid$X ../release/fid$X ../release/fid-dev$X; do
    if [ -x "$c" ]; then FID="$c"; break; fi
  done
fi
[ -n "${FID:-}" ] && FID="$(cd "$(dirname "$FID")" && pwd)/$(basename "$FID")"
OUT=out
mkdir -p "$OUT"
# `fid ccompile` needs a C compiler; zig cc is the one every platform has
if [ -z "${CC:-}" ] && command -v zig >/dev/null 2>&1; then export CC="zig cc"; fi
# Go installs to a fixed place on Windows and may not be on PATH yet
[ -d "/c/Program Files/Go/bin" ] && PATH="$PATH:/c/Program Files/Go/bin"

if [ $# -gt 0 ]; then BENCHES=("$@"); else
  BENCHES=(); for f in "${SD}"fides/*.fd; do BENCHES+=("$(basename "$f" .fd)"); done
fi

have() { command -v "$1" >/dev/null 2>&1; }

# GCC (BM2): g++ on the PATH, else on Windows the g++ of WSL, which builds a
# Linux binary that is timed inside WSL (Linux on this machine, not Windows:
# the footer says so). GCC_WSL=0 turns the WSL fallback off.
GXX=""
if have g++; then GXX=native
elif [ -n "$X" ] && [ "${GCC_WSL:-1}" != 0 ] && have wsl.exe \
     && MSYS_NO_PATHCONV=1 wsl.exe -e sh -c 'command -v g++' >/dev/null 2>&1; then GXX=wsl
fi

# Clang (BM2): a real clang++ on the PATH. zig c++ is the fallback, not the
# preferred column: it is the same Clang front end but not the toolchain a
# Clang user installs.
CXXC=""
if have clang++; then CXXC=native
elif have zig; then CXXC=zig
fi

# build <lang> <bench> -> prints the executable path, or nothing
build() {
  local lang=$1 b=$2 exe="$OUT/${SUITE:+$SUITE-}$2-$1$X" d="$SD"
  local log="$OUT/${SUITE:+$SUITE-}$b-$lang.log"
  case $lang in
    # fid finds stdlib/ in the directory it runs in: build from the root
    # shellcheck disable=SC2086
    fides)   [ -n "${FID:-}" ] && (cd .. && "$FID" emit "bench/${d}fides/$b.fd" $EMIT_FLAGS -o "bench/$exe") >"$log" 2>&1 ;;
    fides-c) [ -n "${FID:-}" ] && (cd .. && "$FID" ccompile "bench/${d}fides/$b.fd" -o "bench/$exe") >"$log" 2>&1 ;;
    rust)    [ -f "${d}rust/$b.rs" ] && have rustc && rustc -C opt-level=3 -o "$exe" "${d}rust/$b.rs" >"$log" 2>&1 ;;
    zig)     [ -f "${d}zig/$b.zig" ] && have zig && zig build-exe -O ReleaseFast -femit-bin="$exe" "${d}zig/$b.zig" >"$log" 2>&1 ;;
    cpp)     [ -f "${d}cpp/$b.cpp" ] && case $CXXC in
               native) clang++ -O2 -o "$exe" "${d}cpp/$b.cpp" ;;
               zig) zig c++ -O2 -o "$exe" "${d}cpp/$b.cpp" ;;
               *) false ;;
             esac >"$log" 2>&1 ;;
    cpp-gcc) [ -f "${d}cpp/$b.cpp" ] && case $GXX in
               native) g++ -O2 -o "$exe" "${d}cpp/$b.cpp" ;;
               # a Linux ELF: best() times a *.elf inside WSL
               wsl) exe="${exe%.exe}.elf"; MSYS_NO_PATHCONV=1 wsl.exe -e g++ -O2 -o "$exe" "${d}cpp/$b.cpp" ;;
               *) false ;;
             esac >"$log" 2>&1 ;;
    go)      [ -f "${d}go/$b.go" ] && have go && go build -o "$exe" "${d}go/$b.go" >"$log" 2>&1 ;;
    *) false ;;
  esac && { [ -x "$exe" ] || { [[ $exe == *.elf ]] && [ -s "$exe" ]; }; } && echo "$exe"
}


# shellcheck source=bench/quiet.sh
. ./quiet.sh
QUIET="${QUIET:-mark}"
SPREAD_FLAG_PCT="${SPREAD_FLAG_PCT:-10}"
STAT="${STAT:-median}"
SUITE_NAME="${SUITE:-core}"
# RESULTS as given is relative to where run.sh was started
if [ -n "${RESULTS:-}" ]; then
  case $RESULTS in /*|[A-Za-z]:*) ;; *) RESULTS="$START_DIR/$RESULTS" ;; esac
else RESULTS="$PWD/$OUT/results-$SUITE_NAME.json"; fi

# stats <ns> ... -> "median_ns min_ns max_ns spread_pct" (spread to one
# decimal, (max - min) / median)
stats() {
  printf '%s\n' "$@" | sort -n | awk '
    { v[NR] = $1 }
    END {
      if (NR == 0) { print "0 0 0 0.0"; exit }
      if (NR % 2) med = v[(NR + 1) / 2]; else med = int((v[NR / 2] + v[NR / 2 + 1]) / 2)
      sp = (med > 0) ? (v[NR] - v[1]) * 100 / med : 0
      printf "%d %d %d %.1f\n", med, v[1], v[NR], sp
    }'
}

# measure_wsl <exe.elf> -> like measure, the runs timed inside WSL (one
# wsl.exe start for all of them, so its start-up is not in the times)
measure_wsl() {
  local exe=$1 out="no-output" ns o times=()
  local lim="${LIMIT:-120}"
  while read -r ns o; do
    case $ns in ''|*[!0-9]*) continue ;; esac
    if [ $((ns / 1000000000)) -ge "$lim" ]; then echo "TIMEOUT"; return; fi
    out="$o"; times+=("$ns")
  done < <(MSYS_NO_PATHCONV=1 wsl.exe -e bash -c 'for _ in $(seq 1 "$1"); do t0=$(date +%s%N); o=$(timeout "$2" "./$3" 2>&1 | tail -1); t1=$(date +%s%N); echo "$((t1 - t0)) $o"; done' run "$RUNS" "$lim" "$exe" 2>/dev/null | tr -d '\r')
  [ ${#times[@]} -eq 0 ] && { echo "NONE"; return; }
  echo "OK $(stats "${times[@]}") $(IFS=,; echo "${times[*]}") $out"
}

# measure <exe> -> "OK median_ns min_ns max_ns spread_pct times_ns_csv out"
# over RUNS runs, or "TIMEOUT"
measure() {
  local exe=$1 out="" times=()
  case $exe in *.elf) measure_wsl "$exe"; return ;; esac
  for _ in $(seq 1 "$RUNS"); do
    local t0 t1 o
    t0=$(date +%s%N)
    o=$(timeout "${LIMIT:-120}" "$exe" 2>&1 | tr -d '\r' | tail -1)
    t1=$(date +%s%N)
    # A run over the limit (LIMIT seconds, default 120) is reported, not waited for
    if [ $(( (t1 - t0) / 1000000000 )) -ge "${LIMIT:-120}" ]; then echo "TIMEOUT"; return; fi
    out="$o"; times+=($((t1 - t0)))
  done
  echo "OK $(stats "${times[@]}") $(IFS=,; echo "${times[*]}") $out"
}

# secs <ns> -> "0.810"
secs() { awk -v n="$1" 'BEGIN { printf "%.3f", n / 1e9 }'; }

# json_str <text> -> a JSON string literal
json_str() {
  printf '%s' "$1" | tr -d '\r' | awk 'BEGIN { ORS = "" }
    { gsub(/\\/, "\\\\"); gsub(/"/, "\\\""); gsub(/\t/, "\\t"); if (NR > 1) print "\\n"; print }
    END { }' | { printf '"'; cat; printf '"'; }
}

# quiet samples: QS_* hold them in order, QUIET_BUSY says whether any was busy
QS_WHEN=(); QS_CPU=(); QS_LOAD=(); QS_OTHERS=(); QUIET_BUSY=0
quiet_note() {
  [ "$QUIET" = off ] && return 0
  local c l o
  IFS='|' read -r c l o < <(quiet_sample)
  QS_WHEN+=("$1"); QS_CPU+=("$c"); QS_LOAD+=("$l"); QS_OTHERS+=("$o")
  if quiet_is_busy "$c"; then QUIET_BUSY=1; return 1; fi
  return 0
}

if [ "$QUIET" != off ]; then
  waited=0
  until quiet_note start; do
    [ "$QUIET" = refuse ] || break
    if [ "$waited" -ge "${QUIET_WAIT:-0}" ]; then
      echo "run.sh: the machine is busy: cpu ${QS_CPU[0]}% (over ${QUIET_MAX_PCT}%), load ${QS_LOAD[0]}, others ${QS_OTHERS[0]}; not timing anything (QUIET=refuse)." >&2
      exit 3
    fi
    sleep 10; waited=$((waited + 10))
    # only the last start sample counts once the machine has calmed down
    QS_WHEN=(); QS_CPU=(); QS_LOAD=(); QS_OTHERS=(); QUIET_BUSY=0
  done
fi

LANG_ALL=(fides fides-c rust zig cpp cpp-gcc go)
if [ -n "${LANGS:-}" ]; then read -r -a LANG_LIST <<< "$LANGS"; else LANG_LIST=("${LANG_ALL[@]}"); fi
lang_title() {
  case $1 in
    fides) echo "Fides native" ;; fides-c) echo "Fides via C" ;; rust) echo "Rust" ;;
    zig) echo "Zig" ;; cpp) echo "C++ (Clang)" ;; cpp-gcc) echo "C++ (GCC)" ;; go) echo "Go" ;;
    *) echo "$1" ;;
  esac
}
hdr="| Benchmark"; sep="|---"
for lang in "${LANG_LIST[@]}"; do hdr="$hdr | $(lang_title "$lang")"; sep="$sep|---"; done
echo "$hdr |"
echo "$sep|"

JROWS=$(mktemp)
NOISY=0
for b in "${BENCHES[@]}"; do
  row_quiet=true
  quiet_note "$b" || row_quiet=false
  [ "$QUIET" = off ] && row_quiet=null
  row="| $b"
  ref=""
  for lang in "${LANG_LIST[@]}"; do
    exe=$(build "$lang" "$b")
    status=missing med=0 mn=0 mx=0 spread=0 csv="" out=""
    if [ -n "$exe" ]; then
      read -r status med mn mx spread csv out < <(measure "$exe")
      [ "$status" = NONE ] && { status=missing; med=0; mn=0; mx=0; spread=0; csv=""; out=""; }
    fi
    case $status in
      missing) row="$row | -" ;;
      TIMEOUT) status=timeout; med=0; mn=0; mx=0; spread=0; csv=""; out=""
               row="$row | over ${LIMIT:-120} s" ;;
      OK)
        if [ -z "$ref" ]; then ref="$out"; fi
        if [ "$out" != "$ref" ]; then status=wrong; row="$row | WRONG ($out)"
        else
          status=ok
          shown=$med; [ "$STAT" = best ] && shown=$mn
          flag=""
          if awk -v s="$spread" -v f="$SPREAD_FLAG_PCT" 'BEGIN { exit !(s > f) }'; then flag=" !"; NOISY=$((NOISY + 1)); fi
          row="$row | $(secs "$shown") ±$(awk -v s="$spread" 'BEGIN { printf "%.0f", s }')%$flag"
        fi ;;
    esac
    noisy=false
    [ "$status" = ok ] && awk -v s="$spread" -v f="$SPREAD_FLAG_PCT" 'BEGIN { exit !(s > f) }' && noisy=true
    printf '    {"bench": %s, "lang": %s, "status": "%s", "output": %s, "times_ns": [%s], "median_ns": %s, "min_ns": %s, "max_ns": %s, "spread_pct": %s, "noisy": %s, "quiet_before": %s},\n' \
      "$(json_str "$b")" "$(json_str "$lang")" "$status" "$(json_str "$out")" "$csv" "$med" "$mn" "$mx" "$spread" "$noisy" "$row_quiet" >> "$JROWS"
  done
  echo "$row |"
done
quiet_note end || true

echo
stat_word="median"; [ "$STAT" = best ] && stat_word="best"
echo "Seconds, $stat_word of $RUNS, wall clock, ±spread of the runs ((slowest - fastest) / median; ! over ${SPREAD_FLAG_PCT}%); $(date +%F), $(uname -s) $(uname -m), suite $SUITE_NAME."
if [ "$QUIET" = off ]; then
  echo "Load average: $(quiet_loadavg) (quiet-machine sampling off)."
else
  qmax=0; qlast=$((${#QS_CPU[@]} - 1))
  for c in "${QS_CPU[@]}"; do case $c in ''|*[!0-9]*) ;; *) [ "$c" -gt "$qmax" ] && qmax=$c ;; esac; done
  others=$(printf '%s\n' "${QS_OTHERS[@]}" | tr ' ' '\n' | grep -v '^-$' | sed 's/x[0-9]*$//' | sort -u | tr '\n' ' ' | sed 's/ $//')
  if [ "$QUIET_BUSY" = 1 ]; then quiet_word="BUSY"; else quiet_word="quiet"; fi
  echo "Machine $quiet_word: CPU busy before / at most / after: ${QS_CPU[0]}% / ${qmax}% / ${QS_CPU[$qlast]}% (threshold ${QUIET_MAX_PCT}%), load average ${QS_LOAD[0]} / ${QS_LOAD[$qlast]}${others:+; also running: $others}."
fi
[ "$NOISY" -gt 0 ] && echo "$NOISY cell(s) with a spread over ${SPREAD_FLAG_PCT}%: not a quiet-machine number."
V_RUST=$(have rustc && rustc --version | awk '{print $2}')
V_ZIG=$(have zig && zig version)
V_GO=$(have go && go version | awk '{print $3}' | sed 's/^go//')
V_GCC=""
case $GXX in
  native) V_GCC=$(g++ -dumpfullversion 2>/dev/null) ;;
  wsl) V_GCC=$(MSYS_NO_PATHCONV=1 wsl.exe -e g++ -dumpfullversion 2>/dev/null | tr -d '\r') ;;
esac
clang_version() { "$@" --version 2>/dev/null | sed -n 's/^clang version \([0-9][0-9.]*\).*/\1/p' | head -1; }
V_CLANG=""
case $CXXC in
  native) V_CLANG=$(clang_version clang++) ;;
  zig) V_CLANG=$(clang_version zig c++) ;;
esac
echo "Toolchains: fid=${FID:-none}; rustc ${V_RUST:--}; zig ${V_ZIG:--}; clang++ ${V_CLANG:--}${CXXC:+ ($CXXC)}; go ${V_GO:--}; g++ ${V_GCC:--}${GXX:+ ($GXX)}."
[ "$GXX" = wsl ] && echo "C++ (GCC): g++ of WSL, built and timed inside WSL (Linux on this machine); the other columns run on Windows."
# BM2: the pinned versions (bench/versions.txt: "tool version" lines; a
# version matches when it starts with the pinned one, so "15" pins any 15.x)
if [ -f versions.txt ]; then
  while read -r tool want; do
    case "$tool" in ''|\#*) continue ;; esac
    case "$tool" in
      rustc) got="$V_RUST" ;; zig) got="$V_ZIG" ;; clang) got="$V_CLANG" ;; go) got="$V_GO" ;; gcc) got="$V_GCC" ;; *) continue ;;
    esac
    [ -z "$got" ] && continue
    case "$got" in "$want"*) ;; *) echo "Note: $tool is $got, bench/versions.txt pins $want: numbers are not comparable with the published ones." ;; esac
  done < versions.txt
fi

# The JSON results (CN21): what was measured, with what, on what machine
COMMIT=$(git -C .. rev-parse HEAD 2>/dev/null || echo unknown)
DIRTY=false
git -C .. diff --quiet HEAD 2>/dev/null || DIRTY=true
FID_SHA=""; FID_VER=""
if [ -n "${FID:-}" ] && [ -f "$FID" ]; then
  if have sha256sum; then FID_SHA=$(sha256sum "$FID" | cut -d' ' -f1)
  elif have shasum; then FID_SHA=$(shasum -a 256 "$FID" | cut -d' ' -f1); fi
  FID_VER=$(cd .. && "$FID" version 2>&1 | tr -d '\r' | head -1)
fi
json_list() { local first=1 x; printf '['; for x in "$@"; do [ $first = 1 ] || printf ', '; first=0; json_str "$x"; done; printf ']'; }
mkdir -p "$(dirname "$RESULTS")"
{
  echo "{"
  echo "  \"schema\": \"fides-bench-results/1\","
  echo "  \"date\": $(json_str "$(date -u +%Y-%m-%dT%H:%M:%SZ)"),"
  echo "  \"suite\": $(json_str "$SUITE_NAME"),"
  echo "  \"runs\": $RUNS,"
  echo "  \"stat\": $(json_str "$STAT"),"
  echo "  \"spread_flag_pct\": $SPREAD_FLAG_PCT,"
  echo "  \"os\": $(json_str "$(uname -s)"), \"arch\": $(json_str "$(uname -m)"), \"ncpu\": $(quiet_ncpu),"
  echo "  \"commit\": $(json_str "$COMMIT"), \"dirty\": $DIRTY,"
  echo "  \"fid\": {\"path\": $(json_str "${FID:-}"), \"sha256\": $(json_str "$FID_SHA"), \"version\": $(json_str "$FID_VER"), \"emit_flags\": $(json_str "$EMIT_FLAGS")},"
  echo "  \"toolchains\": {\"rustc\": $(json_str "$V_RUST"), \"zig\": $(json_str "$V_ZIG"), \"clang\": $(json_str "$V_CLANG"), \"clang_kind\": $(json_str "$CXXC"), \"go\": $(json_str "$V_GO"), \"gcc\": $(json_str "$V_GCC"), \"gcc_kind\": $(json_str "$GXX")},"
  if [ "$QUIET" = off ]; then
    echo "  \"quiet\": {\"policy\": \"off\", \"quiet\": null, \"threshold_pct\": $QUIET_MAX_PCT, \"samples\": []},"
  else
    qflag=true; [ "$QUIET_BUSY" = 1 ] && qflag=false
    echo "  \"quiet\": {\"policy\": $(json_str "$QUIET"), \"quiet\": $qflag, \"threshold_pct\": $QUIET_MAX_PCT, \"samples\": ["
    n=${#QS_WHEN[@]}
    for ((i = 0; i < n; i++)); do
      c=${QS_CPU[$i]}; case $c in ''|*[!0-9]*) c=null ;; esac
      sepc=","; [ $((i + 1)) -eq "$n" ] && sepc=""
      echo "    {\"when\": $(json_str "${QS_WHEN[$i]}"), \"cpu_pct\": $c, \"load\": $(json_str "${QS_LOAD[$i]}"), \"others\": $(json_str "${QS_OTHERS[$i]}")}$sepc"
    done
    echo "  ]},"
  fi
  echo "  \"results\": ["
  # the last row without its comma
  sed '$ s/},$/}/' "$JROWS"
  echo "  ]"
  echo "}"
} > "$RESULTS.tmp" && mv "$RESULTS.tmp" "$RESULTS"
rm -f "$JROWS"
fid_word="no fid binary"; [ -n "$FID_SHA" ] && fid_word="fid sha256 ${FID_SHA:0:12}${FID_VER:+ ($FID_VER)}"
echo "Results (JSON): $RESULTS; commit ${COMMIT:0:10}$([ "$DIRTY" = true ] && echo "+changes"), $fid_word."
if [ "$QUIET" = refuse ] && [ "$QUIET_BUSY" = 1 ]; then
  echo "run.sh: the machine became busy during the run (QUIET=refuse): the results are marked so; exit 3." >&2
  exit 3
fi
exit 0

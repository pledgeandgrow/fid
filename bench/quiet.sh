#!/bin/bash
# bench/quiet.sh — is the machine quiet enough to time anything? (CN21, BM8)
#
# Sourced by bench/run.sh; also runs on its own:
#   bash bench/quiet.sh            prints "cpu 7% load 0.31 0.40 0.52 others -"
#                                  and exits 0 when quiet, 3 when busy
#
# What it measures, without the benchmark running (run.sh samples before
# the first program, between programs and after the last, never while one
# of its own programs runs, so a sample is everybody else's load):
#   cpu     the share of all CPUs busy over about a second, in percent:
#           Linux /proc/stat read twice; Windows the PerfOS processor
#           counter through PowerShell (WMI class names are not
#           translated, unlike typeperf's counter names), typeperf when
#           PowerShell fails; macOS the second sample of `top -l 2`;
#           elsewhere the 1-minute load average over the CPU count
#   load    the load average (Linux, macOS; under Git Bash the MSYS
#           emulation of /proc/loadavg, a rough one: cpu decides there)
#   (on Windows one sample takes 5 to 10 s: PowerShell's start-up and
#   tasklist; it is not taken while a program is timed)
#   others  compilers and build tools running beside us (fid, fidesc,
#           cargo, rustc, zig, clang, gcc, cc1, cl, link, go): named so a
#           table says what else ran; they do not decide by themselves
#
# Settings:
#   QUIET_MAX_PCT=20   a sample over this many percent of CPU is busy
#   QUIET=mark|refuse|off  (read by run.sh) mark a busy run in its table
#                      and JSON; refuse to start one (exit 3), and exit 3
#                      at the end when a later sample was busy; off: no
#                      sampling (the old behaviour)
#   QUIET_WAIT=<s>     with QUIET=refuse, wait up to this many seconds for
#                      the machine to become quiet before refusing (0)

QUIET_MAX_PCT="${QUIET_MAX_PCT:-20}"

quiet_have() { command -v "$1" >/dev/null 2>&1; }

quiet_ncpu() {
  local n=""
  if quiet_have nproc; then n=$(nproc 2>/dev/null)
  elif quiet_have sysctl; then n=$(sysctl -n hw.ncpu 2>/dev/null)
  fi
  [ -z "$n" ] && n="${NUMBER_OF_PROCESSORS:-1}"
  echo "$n"
}

# the load average, "a b c", or "n/a"
quiet_loadavg() {
  if [ -r /proc/loadavg ]; then cut -d' ' -f1-3 /proc/loadavg
  elif quiet_have sysctl && sysctl -n vm.loadavg >/dev/null 2>&1; then
    sysctl -n vm.loadavg | tr -d '{}' | awk '{print $1, $2, $3}'
  else echo "n/a"; fi
}

# Linux: busy share of all CPUs between two reads of /proc/stat
quiet_cpu_linux() {
  local a b
  a=$(awk '/^cpu /{idle=$5+$6; t=0; for(i=2;i<=NF;i++) t+=$i; print t, idle}' /proc/stat)
  sleep 1
  b=$(awk '/^cpu /{idle=$5+$6; t=0; for(i=2;i<=NF;i++) t+=$i; print t, idle}' /proc/stat)
  echo "$a $b" | awk '{dt=$3-$1; di=$4-$2; if (dt <= 0) print "n/a"; else printf "%d\n", (dt-di)*100/dt + 0.5}'
}

# Windows: three samples of the processor counter, half a second apart
quiet_cpu_windows() {
  local v=""
  if quiet_have powershell.exe; then
    v=$(powershell.exe -NoProfile -NonInteractive -Command \
      'try { $s=0; for ($i=0; $i -lt 3; $i++) { $p = Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -ErrorAction Stop | Where-Object { $_.Name -eq "_Total" }; $s += $p.PercentProcessorTime; Start-Sleep -Milliseconds 500 }; [int]($s/3) } catch { "n/a" }' \
      2>/dev/null | tr -d '\r' | tail -1)
  fi
  case "$v" in ''|*[!0-9]*) v="" ;; esac
  if [ -z "$v" ] && quiet_have typeperf; then
    # English counter names only; the last CSV field of the last sample
    v=$(MSYS_NO_PATHCONV=1 typeperf "\\Processor(_Total)\\% Processor Time" -sc 2 2>/dev/null \
      | tr -d '\r' | grep '^"[0-9]' | tail -1 | awk -F'","' '{gsub(/"/, "", $NF); printf "%d\n", $NF + 0.5}')
  fi
  case "$v" in ''|*[!0-9]*) echo "n/a" ;; *) echo "$v" ;; esac
}

# macOS: `top -l 2`'s second "CPU usage: x% user, y% sys, z% idle"
quiet_cpu_macos() {
  top -l 2 -n 0 2>/dev/null | grep '^CPU usage' | tail -1 \
    | sed -n 's/.* \([0-9.]*\)% idle.*/\1/p' | awk '{ if ($1 == "") print "n/a"; else printf "%d\n", 100 - $1 + 0.5 }'
}

# the share of all CPUs busy, an integer percent, or "n/a"
quiet_cpu_pct() {
  local v=""
  case "$(uname -s)" in
    Linux) [ -r /proc/stat ] && v=$(quiet_cpu_linux) ;;
    MINGW*|MSYS*|CYGWIN*) v=$(quiet_cpu_windows) ;;
    Darwin) v=$(quiet_cpu_macos) ;;
  esac
  case "$v" in ''|*[!0-9]*)
    # fall back to the load average over the CPU count
    local l n
    l=$(quiet_loadavg | awk '{print $1}')
    n=$(quiet_ncpu)
    case "$l" in ''|n/a) v="n/a" ;; *) v=$(awk -v l="$l" -v n="$n" 'BEGIN{ if (n < 1) n = 1; p = l * 100 / n; if (p > 100) p = 100; printf "%d\n", p + 0.5 }') ;; esac
  esac
  echo "$v"
}

# compilers and build tools running now, "fid zig" or "-"
quiet_others() {
  local names=""
  case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*)
      quiet_have tasklist && names=$(MSYS_NO_PATHCONV=1 tasklist /FO CSV /NH 2>/dev/null \
        | tr -d '\r' | cut -d, -f1 | tr -d '"' | sed 's/\.exe$//I' | tr 'A-Z' 'a-z') ;;
    *) names=$(ps -A -o comm= 2>/dev/null | sed 's|.*/||') ;;
  esac
  echo "$names" | grep -E -x 'fid|fid-[a-z0-9.-]+|fidesc|cargo|rustc|zig|clang|clang\+\+|gcc|g\+\+|cc1|cc1plus|cl|link|go' \
    | sort | uniq -c | awk '{ printf "%s%s", (NR > 1 ? " " : ""), ($1 > 1 ? $2 "x" $1 : $2) } END { if (NR == 0) printf "-" }'
  echo
}

# quiet_sample -> "cpu_pct|load|others"
quiet_sample() {
  echo "$(quiet_cpu_pct)|$(quiet_loadavg)|$(quiet_others)"
}

# quiet_is_busy <cpu_pct> -> 0 when the sample is busy
quiet_is_busy() {
  case "$1" in ''|n/a|*[!0-9]*) return 1 ;; esac
  [ "$1" -gt "$QUIET_MAX_PCT" ]
}

# run on its own: one sample, exit 3 when busy
if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  IFS='|' read -r c l o < <(quiet_sample)
  echo "cpu ${c}% load ${l} others ${o} (busy above ${QUIET_MAX_PCT}%)"
  if quiet_is_busy "$c"; then exit 3; fi
  exit 0
fi

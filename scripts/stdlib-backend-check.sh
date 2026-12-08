#!/bin/bash
# Run every test that imports a standard-library module on each backend and
# check it against its own `// Expected output:` block (roadmap CN91).
#
#   FID=release/fid.exe BACKENDS=run,ccompile,emit,nat \
#     bash scripts/stdlib-backend-check.sh
#
# Which tests: the files under tests/ that `use` a stdlib/*.fd module, as
# scripts/stdlib-coverage.py finds them (its JSON is written to $OUT, the
# docs page is left alone). `core` is left out: every test loads it.
#
# Environment:
#   FID       the compiler (default release/fid.exe)
#   BACKENDS  comma list of run, ccompile, emit, nat (default run)
#   TIMEOUT   seconds for each compile and each run (default 120)
#   JOBS      tests checked at once (default 1)
#   MODULES   comma list: only the tests of these modules
#   LIMIT     only the first N tests (after MODULES), for a smoke run
#   OUT       output directory (default build/stdlib-backends)
#
# What a test must do, read as the suite's other runners read it
# (scripts/cross-test.sh, tools/expect.fd):
#   // Expected output:   the block of `//` lines after it, each compared
#                         without leading and trailing blanks; a line ending
#                         in `...` matches any line starting with the rest
#   // Expected exit: N   the exit status (default 0)
#   //@ backends: a,b     only these backends (others: SKIP)
#   //@ env: NAME=value   set for the compile and the run
#   a `_fail.fd` / `_fail2.fd` file, or `expect-error` in the first three
#   lines: must be rejected (any nonzero status) on every backend
# A test with none of these is SKIP (no reference).
#
# Writes, under $OUT:
#   tests.tsv     test, backend, verdict (PASS FAIL BUILD TIMEOUT SKIP), detail
#   results.tsv   module, backend, tests, pass, fail, skip (fail counts
#                 FAIL, BUILD and TIMEOUT)
#   summary.txt   totals per backend, and the modules with a failure
# Exit status 0 when no test fails on any backend.

set -u
SELF="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"
cd "$(dirname "$SELF")/.." || exit 2

FID="${FID:-release/fid.exe}"
BACKENDS="${BACKENDS:-run}"
TIMEOUT="${TIMEOUT:-120}"
JOBS="${JOBS:-1}"
MODULES="${MODULES:-}"
LIMIT="${LIMIT:-0}"
OUT="${OUT:-build/stdlib-backends}"

PY=python3
command -v "$PY" > /dev/null 2>&1 || PY=python

# ─── Expected-output helpers (as in scripts/cross-test.sh) ───

block_of() {   # $1 = test file: its expected lines, trimmed
  awk '
    { sub(/\r$/, "") }
    /^\/\/ Expected output:/ { on = 1; next }
    on && /^\/\/ Expected exit:/ { next }
    on && /^\/\// { sub(/^\/\/ ?/, ""); sub(/^[ \t]+/, ""); sub(/[ \t]+$/, ""); print; next }
    on { exit }
  ' "$1"
}
has_block() { grep -q '^// Expected output:' "$1" 2>/dev/null; }
block_exit_of() {
  local e
  e=$(tr -d '\r' < "$1" | sed -n 's#^// Expected exit: *\([0-9][0-9]*\).*#\1#p' | head -1)
  echo "${e:-0}"
}
same_as_block() {   # $1 = actual output, $2 = expected lines (block_of)
  tr -d '\r' < "$1" 2>/dev/null | awk -v exp_file="$2" '
    BEGIN { n = 0; while ((getline l < exp_file) > 0) { n++; e[n] = l } }
    { sub(/^[ \t]+/, ""); sub(/[ \t]+$/, ""); m++; a[m] = $0 }
    END {
      if (m != n) exit 1
      for (i = 1; i <= n; i++) {
        if (e[i] ~ /\.\.\.$/) {
          p = substr(e[i], 1, length(e[i]) - 3)
          if (substr(a[i], 1, length(p)) != p) exit 1
        } else if (a[i] != e[i]) exit 1
      }
    }
  '
}
expects_error() {   # $1 = test file
  case "$(basename "$1")" in *_fail.fd|*_fail2.fd) return 0 ;; esac
  head -3 "$1" | grep -qE '^[[:space:]]*//[[:space:]]*expect-error[[:space:]]*:'
}
backends_of() {     # $1 = test file: its `//@ backends:` list, or empty
  tr -d '\r' < "$1" | sed -n 's#^//@ backends: *##p' | head -1 | tr -d ' '
}
env_of() {          # $1 = test file: its `//@ env:` assignments, one a line
  tr -d '\r' < "$1" | sed -n 's#^//@ env: *##p'
}

# ─── One test on one backend: prints "verdict<TAB>detail" ───

check_one_backend() {   # $1 = test file, $2 = backend, $3 = scratch prefix
  local f="$1" be="$2" p="$3" rc erc
  local want_err=0
  expects_error "$f" && want_err=1
  if [ "$want_err" = 0 ] && ! has_block "$f"; then
    printf 'SKIP\tno Expected output block'; return
  fi
  local only
  only=$(backends_of "$f")
  if [ -n "$only" ] && [[ ",$only," != *",$be,"* ]]; then
    printf 'SKIP\t//@ backends: %s' "$only"; return
  fi
  local -a envs=()
  local line
  while IFS= read -r line; do
    [ -n "$line" ] && envs+=("$line")
  done < <(env_of "$f")
  local exe="$p.$be.exe"
  rm -f "$exe" "$p.$be.out" "$p.$be.err"
  if [ "$be" != run ]; then
    local -a cmd
    case "$be" in
      ccompile) cmd=("$FID" ccompile "$f" -o "$exe") ;;
      emit)     cmd=("$FID" emit "$f" -o "$exe") ;;
      nat)      cmd=("$FID" emit --nat "$f" -o "$exe") ;;
      *)        printf 'SKIP\tunknown backend'; return ;;
    esac
    env "${envs[@]+"${envs[@]}"}" timeout "$TIMEOUT" "${cmd[@]}" > "$p.$be.build" 2>&1 < /dev/null
    rc=$?
    if [ "$rc" = 124 ]; then
      if [ "$want_err" = 1 ]; then printf 'FAIL\tcompile timed out'; else printf 'TIMEOUT\tcompile over %ss' "$TIMEOUT"; fi
      return
    fi
    if [ "$rc" != 0 ] || [ ! -f "$exe" ]; then
      if [ "$want_err" = 1 ]; then printf 'PASS\trejected'; return; fi
      printf 'BUILD\t%s' "$(grep -a -m1 -i 'error' "$p.$be.build" | tr -d '\r\t' | cut -c1-120)"
      return
    fi
    env "${envs[@]+"${envs[@]}"}" timeout "$TIMEOUT" "$exe" > "$p.$be.out" 2> "$p.$be.err" < /dev/null
    rc=$?
  else
    env "${envs[@]+"${envs[@]}"}" timeout "$TIMEOUT" "$FID" run "$f" > "$p.$be.out" 2> "$p.$be.err" < /dev/null
    rc=$?
  fi
  if [ "$want_err" = 1 ]; then
    if [ "$rc" != 0 ] && [ "$rc" != 124 ]; then printf 'PASS\trejected'; else printf 'FAIL\taccepted (rc %s)' "$rc"; fi
    return
  fi
  if [ "$rc" = 124 ]; then printf 'TIMEOUT\trun over %ss' "$TIMEOUT"; return; fi
  erc=$(block_exit_of "$f")
  block_of "$f" > "$p.expected"
  if [ "$rc" = "$erc" ] && same_as_block "$p.$be.out" "$p.expected"; then
    printf 'PASS\t'
  else
    local why
    why=$(grep -a -m1 -e '^Panic' -e 'rror' "$p.$be.err" "$p.$be.out" 2>/dev/null | head -1 | sed 's#^[^:]*:##' | tr -d '\r\t' | cut -c1-100)
    printf 'FAIL\trc %s, expected rc %s, output differs from the block%s' "$rc" "$erc" "${why:+; $why}"
  fi
}

# Hidden mode: check one test on every backend, print its tests.tsv lines.
if [ "${1:-}" = "--one" ]; then
  f="$2"
  key=$(echo "$f" | tr '/\\.' '___')
  p="$OUT/work/$key"
  IFS=',' read -r -a bes <<< "$BACKENDS"
  for be in "${bes[@]}"; do
    r=$(check_one_backend "$f" "$be" "$p")
    printf '%s\t%s\t%s\n' "$f" "$be" "$r"
  done
  # the executables are large; the outputs stay for a look at a failure
  rm -f "$p".*.exe 2> /dev/null
  exit 0
fi

# ─── Main ───

if [ ! -x "$FID" ] && ! command -v "$FID" > /dev/null 2>&1; then
  echo "stdlib-backend-check: no compiler at FID=$FID" >&2
  exit 2
fi
mkdir -p "$OUT/work"
"$PY" scripts/stdlib-coverage.py --json "$OUT/coverage.json" --md "$OUT/coverage.md" > /dev/null || {
  echo "stdlib-backend-check: scripts/stdlib-coverage.py failed" >&2; exit 2; }

# module<TAB>test, one line per pair (core left out)
# (tr: a Windows Python ends its lines with CR LF)
"$PY" - "$OUT/coverage.json" "$MODULES" <<'PYEOF' | tr -d '\r' > "$OUT/pairs.tsv"
import json, sys
d = json.load(open(sys.argv[1], encoding='utf-8'))
only = set(m for m in sys.argv[2].split(',') if m)
for r in d['modules']:
    if r['module'] == 'core' or (only and r['module'] not in only):
        continue
    for t in r['test_files']:
        print('%s\t%s' % (r['module'], t))
PYEOF
cut -f2 "$OUT/pairs.tsv" | sort -u > "$OUT/tests.txt"
if [ "$LIMIT" -gt 0 ] 2> /dev/null; then
  head -n "$LIMIT" "$OUT/tests.txt" > "$OUT/tests.lim" && mv "$OUT/tests.lim" "$OUT/tests.txt"
fi
ntests=$(wc -l < "$OUT/tests.txt" | tr -d ' ')
echo "stdlib-backend-check: $ntests tests, backends $BACKENDS, fid $FID, timeout ${TIMEOUT}s, $JOBS at once"

export FID BACKENDS TIMEOUT OUT
: > "$OUT/tests.tsv"
if [ "$JOBS" -gt 1 ] 2> /dev/null; then
  tr '\n' '\0' < "$OUT/tests.txt" | xargs -0 -P "$JOBS" -n 1 bash "$SELF" --one > "$OUT/tests.unsorted"
  sort "$OUT/tests.unsorted" > "$OUT/tests.tsv"
  rm -f "$OUT/tests.unsorted"
else
  while IFS= read -r t; do
    bash "$SELF" --one "$t" | tee -a "$OUT/tests.tsv" | awk -F'\t' '$3 != "PASS" && $3 != "SKIP" { print "  " $3 "  " $1 " (" $2 "): " $4 }'
  done < "$OUT/tests.txt"
fi

# results.tsv: per module and backend
awk -F'\t' '
  FNR == NR { v[$1 "\t" $2] = $3; next }       # tests.tsv: test, backend -> verdict
  {                                            # pairs.tsv: module, test
    split(bes, b, ",")
    for (i = 1; i in b; i++) {
      k = $2 "\t" b[i]
      if (!(k in v)) continue
      key = $1 "\t" b[i]
      n[key]++
      if (v[k] == "PASS") p[key]++
      else if (v[k] == "SKIP") s[key]++
      else f[key]++
      mods[$1] = 1
    }
  }
  END {
    print "module\tbackend\ttests\tpass\tfail\tskip"
    for (key in n) print key "\t" n[key] "\t" (p[key] + 0) "\t" (f[key] + 0) "\t" (s[key] + 0) | "sort"
  }
' bes="$BACKENDS" "$OUT/tests.tsv" "$OUT/pairs.tsv" > "$OUT/results.tsv"

{
  echo "stdlib-backend-check: $ntests tests, backends $BACKENDS, fid $FID"
  IFS=',' read -r -a bes <<< "$BACKENDS"
  for be in "${bes[@]}"; do
    awk -F'\t' -v be="$be" '
      $2 == be { t++; if ($3 == "PASS") p++; else if ($3 == "SKIP") s++; else f++ }
      END { printf "%-9s %d tests: %d pass, %d fail, %d skip\n", be, t, p, f, s }
    ' "$OUT/tests.tsv"
    awk -F'\t' -v be="$be" '
      $2 == be { m++; if ($5 > 0) bad++; else if ($4 > 0) good++ }
      END { printf "%-9s modules: %d with every test passing, %d with a failure\n", be, good, bad }
    ' "$OUT/results.tsv"
  done
  echo "modules with a failure (module backend fail/tests):"
  awk -F'\t' 'NR > 1 && $5 > 0 { printf "  %s %s %d/%d\n", $1, $2, $5, $3 }' "$OUT/results.tsv"
} > "$OUT/summary.txt"
cat "$OUT/summary.txt"
echo "wrote $OUT/tests.tsv, $OUT/results.tsv, $OUT/summary.txt"
! awk -F'\t' '$3 != "PASS" && $3 != "SKIP" { bad = 1 } END { exit !bad }' "$OUT/tests.tsv"

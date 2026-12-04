#!/usr/bin/env bash
# tour-check.sh — CN97: the five programs of examples/tour/ print what
# their `// Expected output:` block says.
#
# Each examples/tour/NN_*.fd carries its output in a comment:
#     // Expected output:
#     // first line
#     // ...
# (the block ends at the first line that does not start with `//`; `// `
# or a lone `//` is taken off each line). The script runs every program
# with `$FID run` and, when EMIT=1, also builds it with `$FID emit` and
# runs the executable; stdout must equal the block and the exit code be 0.
#
#   FID=release/fid.exe bash scripts/tour-check.sh
#   FID=release/fid.exe EMIT=1 bash scripts/tour-check.sh
#   RUN=0 EMIT=1 ...        emit only (skip the interpreter)
#   TIMEOUT=120             seconds a program may take (default 120)
#
# Prints one line per program and lane, then "tour-check: N passed, M
# failed"; exits 1 when anything failed.
set -u

FID="${FID:-${1:-release/fid.exe}}"
RUN="${RUN:-1}"
EMIT="${EMIT:-0}"
TIMEOUT="${TIMEOUT:-120}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TOUR="$ROOT/examples/tour"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/tour-check.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

EXE=""
case "$(uname -s 2>/dev/null)" in
  MINGW*|MSYS*|CYGWIN*) EXE=".exe" ;;
esac

if [ ! -x "$FID" ] && ! command -v "$FID" >/dev/null 2>&1; then
  echo "tour-check: no fid at '$FID' (set FID=...)"
  exit 2
fi

# the expected block of $1, CRs dropped
expected_of() {
  awk '
    { sub(/\r$/, "") }
    on && !/^\/\// { exit }
    on { sub(/^\/\/ ?/, ""); print; next }
    /^\/\/ Expected output:/ { on = 1 }
  ' "$1"
}

pass=0
fail=0

# check NAME LANE OUTFILE STATUS EXPECTFILE
check() {
  local name="$1" lane="$2" out="$3" status="$4" exp="$5"
  tr -d '\r' < "$out" > "$out.n"
  if [ "$status" -ne 0 ]; then
    echo "FAIL $name ($lane): exit code $status"
    head -20 "$out.n" | sed 's/^/    | /'
    fail=$((fail + 1))
  elif ! cmp -s "$out.n" "$exp"; then
    echo "FAIL $name ($lane): output differs"
    diff "$exp" "$out.n" | head -20 | sed 's/^/    /'
    fail=$((fail + 1))
  else
    echo "ok   $name ($lane)"
    pass=$((pass + 1))
  fi
}

found=0
for src in "$TOUR"/[0-9][0-9]_*.fd; do
  [ -f "$src" ] || continue
  found=$((found + 1))
  name="$(basename "$src" .fd)"
  exp="$WORK/$name.expected"
  expected_of "$src" > "$exp"
  if [ ! -s "$exp" ]; then
    echo "FAIL $name: no '// Expected output:' block"
    fail=$((fail + 1))
    continue
  fi
  lines=$(wc -l < "$src")
  if [ "$lines" -ge 300 ]; then
    echo "FAIL $name: $lines lines (the tour keeps each program under 300)"
    fail=$((fail + 1))
  fi

  if [ "$RUN" = "1" ]; then
    out="$WORK/$name.run.out"
    timeout "$TIMEOUT" "$FID" run "$src" < /dev/null > "$out" 2> "$WORK/$name.run.err"
    check "$name" run "$out" $? "$exp"
  fi

  if [ "$EMIT" = "1" ]; then
    bin="$WORK/$name$EXE"
    if ! timeout "$((TIMEOUT * 5))" "$FID" emit "$src" -o "$bin" > "$WORK/$name.emit.log" 2>&1 || [ ! -f "$bin" ]; then
      echo "FAIL $name (emit): build failed"
      tail -20 "$WORK/$name.emit.log" | sed 's/^/    | /'
      fail=$((fail + 1))
      continue
    fi
    out="$WORK/$name.emit.out"
    timeout "$TIMEOUT" "$bin" < /dev/null > "$out" 2> "$WORK/$name.emit.err"
    check "$name" emit "$out" $? "$exp"
  fi
done

if [ "$found" -eq 0 ]; then
  echo "tour-check: no programs in $TOUR"
  exit 1
fi
echo "tour-check: $pass passed, $fail failed"
[ "$fail" -eq 0 ]

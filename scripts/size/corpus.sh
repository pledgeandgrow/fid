#!/bin/bash
# scripts/size/corpus.sh -- build the OM2 size corpus (tests/opt/corpus/)
# in the default optimized mode of each lane, check each program's output,
# record exact sizes, and write a size report per executable
# (scripts/size-report.py: sections, metadata, top symbols by class).
# Optimisation roadmap OM2, OM4, OM6 (the gate is scripts/size/budget-check.sh).
#
#   bash scripts/size/corpus.sh [file.fd ...]
#
# Lanes (LANES="..."; default: the ones this host can build and run):
#   pe     `fid emit`                         native Windows PE (pe_ir); Windows only
#   elf    `fid emit --target x86_64-linux`   native Linux ELF (nat_ir); built on any
#                                             host, run on x86-64 Linux only
#   wasm   `fid wasm`                         WebAssembly, run under Node's WASI
#   c      `fid ccompile` with $CC            the C path (CC="zig cc" by default
#                                             when zig is on PATH); also `fid dump-c`
#                                             for the C's composition (OM5)
# Environment:
#   FID=<fid>   default release/fid.exe (Windows) or release/fid
#   OUT=<dir>   default build/size
#   RUN=0       build and measure only (do not run the programs)
#   TOP=<n>     symbols ranked per report (default 50)
# A corpus program names the runtime features it exercises on its
# `//@ size-features:` line, and the lanes it can be built on (when not all)
# on `//@ size-lanes:`.
#
# Output: $OUT/sizes.tsv (lane, program, bytes, output check), $OUT/reports/
# <lane>-<program>.{json,md}, $OUT/summary.md. Exit 1 when a program does
# not build or prints something else than its `// Expected output:` block.
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) HOST=windows; X=.exe ;; Linux) HOST=linux; X="" ;; *) HOST=other; X="" ;; esac
if [ -z "${FID:-}" ]; then FID=release/fid$X; fi
case "$FID" in /*|[A-Za-z]:*) ;; *) FID="$ROOT/$FID" ;; esac
# the builds run in $OUT/bin (the programs write files there): fid finds
# stdlib/ through FID_HOME
export FID_HOME="${FID_HOME:-$(cygpath -m "$ROOT" 2>/dev/null || echo "$ROOT")}"
OUT="${OUT:-build/size}"
TOP="${TOP:-50}"
PY=python3; command -v python3 > /dev/null 2>&1 && python3 -c 1 > /dev/null 2>&1 || PY=python
if [ -z "${CC:-}" ] && command -v zig > /dev/null 2>&1; then export CC="zig cc"; fi
if [ -z "${LANES:-}" ]; then
  LANES="elf wasm"
  [ "$HOST" = windows ] && LANES="pe $LANES"
  [ -n "${CC:-}" ] && LANES="$LANES c"
fi
mkdir -p "$OUT/bin" "$OUT/reports"
OUT=$(cd "$OUT" && pwd)

if [ $# -gt 0 ]; then FILES=("$@"); else FILES=(tests/opt/corpus/*.fd); fi

# The `// Expected output:` block of a test, and its `// Expected exit: N`
block_of() {
  awk '{ sub(/\r$/, "") }
    /^\/\/ Expected output:/ { on = 1; next }
    on && /^\/\/ Expected exit:/ { next }
    on && /^\/\// { sub(/^\/\/ ?/, ""); sub(/^[ \t]+/, ""); sub(/[ \t]+$/, ""); print; next }
    on { exit }' "$1"
}
exit_of() { local e; e=$(tr -d '\r' < "$1" | sed -n 's#^// Expected exit: *\([0-9][0-9]*\).*#\1#p' | head -1); echo "${e:-0}"; }
check_out() {   # $1 = test, $2 = actual stdout, $3 = actual rc
  [ "$3" = "$(exit_of "$1")" ] || return 1
  diff -q <(block_of "$1") <(tr -d '\r' < "$2" | sed -e 's/^[ \t]*//' -e 's/[ \t]*$//') > /dev/null
}

build() {   # lane, test, output -> rc
  local lane=$1 f=$2 o=$3
  case $lane in
    pe)   "$FID" emit "$f" -o "$o" ;;
    elf)  "$FID" emit "$f" --target x86_64-linux -o "$o" ;;
    wasm) "$FID" wasm "$f" -o "$o" ;;
    c)    "$FID" ccompile "$f" -o "$o" ;;
  esac
}
runnable() {
  case $1 in
    pe) [ "$HOST" = windows ] ;;
    elf) [ "$HOST" = linux ] && [ "$(uname -m)" = x86_64 ] ;;
    wasm) command -v node > /dev/null 2>&1 ;;
    c) true ;;
  esac
}
run_it() {  # lane, exe -> stdout in $3, rc
  local lane=$1 e=$2 out=$3
  case $lane in
    wasm) timeout 60 node "$ROOT/scripts/wasm-run.mjs" "$e" < /dev/null > "$out" 2> "$out.err" ;;
    *)    timeout 60 "$e" < /dev/null > "$out" 2> "$out.err" ;;
  esac
}

: > "$OUT/sizes.tsv"
bad=0
FIDV=$("$FID" version 2>/dev/null | head -1)
for lane in $LANES; do
  for f in "${FILES[@]}"; do
    b=$(basename "$f" .fd)
    # `//@ size-lanes: <lane> ...`: the lanes a program can be built on
    # (no line: every lane)
    only=$(sed -n 's#^//@ size-lanes: *##p' "$f" | tr -d '\r' | head -1 | sed 's/(.*//')
    if [ -n "$only" ] && [[ " $only " != *" $lane "* ]]; then
      printf '%s\t%s\t%s\t%s\n' "$lane" "$b" "n/a" "SKIP" >> "$OUT/sizes.tsv"; continue
    fi
    case $lane in pe|c) ext=$X ;; wasm) ext=.wasm ;; *) ext="" ;; esac
    # c on Windows: .exe; c elsewhere: none
    [ "$lane" = c ] && [ "$HOST" != windows ] && ext=""
    e="$OUT/bin/$lane-$b$ext"
    rm -f "$e"
    # the corpus's programs write their files in the current folder
    if ! (cd "$OUT/bin" && build "$lane" "$ROOT/$f" "$e") > "$OUT/bin/$lane-$b.build.log" 2>&1 || [ ! -f "$e" ]; then
      printf '%s\t%s\t%s\t%s\n' "$lane" "$b" "-" "BUILD" >> "$OUT/sizes.tsv"
      echo "BUILD $lane $b: $(grep -a -m1 -i 'error\|FAILED' "$OUT/bin/$lane-$b.build.log" | cut -c1-140)"
      bad=$((bad + 1)); continue
    fi
    size=$(wc -c < "$e" | tr -d ' ')
    verdict=built
    if [ "${RUN:-1}" != 0 ] && runnable "$lane"; then
      (cd "$OUT/bin" && run_it "$lane" "$e" "$OUT/bin/$lane-$b.out"); rc=$?
      if check_out "$f" "$OUT/bin/$lane-$b.out" "$rc"; then verdict=ok; else verdict=WRONG; bad=$((bad + 1)); echo "WRONG $lane $b (rc $rc)"; fi
    fi
    printf '%s\t%s\t%s\t%s\n' "$lane" "$b" "$size" "$verdict" >> "$OUT/sizes.tsv"
    cargs=()
    if [ "$lane" = c ]; then
      "$FID" dump-c "$f" > "$OUT/bin/$b.c" 2> /dev/null && cargs=(--c "$OUT/bin/$b.c" --cc "$CC")
    fi
    "$PY" scripts/size-report.py "$e" --src "$f" --fid "$FID" --top "$TOP" "${cargs[@]+"${cargs[@]}"}" \
      --json "$OUT/reports/$lane-$b.json" --md "$OUT/reports/$lane-$b.md" || echo "size-report failed on $e"
  done
done

{
  echo "# OM2 size corpus, $(date +%F), $(uname -s) $(uname -m)"
  echo
  echo "fid: $FIDV; CC: ${CC:-none}. Bytes of each executable as built (not stripped)."
  echo
  printf '| Program |'; for lane in $LANES; do printf ' %s |' "$lane"; done; echo
  printf '|---|'; for lane in $LANES; do printf -- '---:|'; done; echo
  for f in "${FILES[@]}"; do
    b=$(basename "$f" .fd)
    printf '| %s |' "$b"
    for lane in $LANES; do
      v=$(awk -F'\t' -v l="$lane" -v p="$b" '$1 == l && $2 == p { s = $3; if ($4 == "WRONG" || $4 == "BUILD") s = s " (" $4 ")"; print s }' "$OUT/sizes.tsv")
      printf ' %s |' "${v:--}"
    done
    echo
  done
} > "$OUT/summary.md"
cat "$OUT/summary.md"
echo
echo "sizes: $OUT/sizes.tsv; reports: $OUT/reports/"
[ $bad = 0 ]

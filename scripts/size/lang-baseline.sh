#!/bin/bash
# scripts/size/lang-baseline.sh -- the language comparison baseline of
# executable size (optimisation roadmap OM3; the successor of the size
# column of bench/size.sh, BM7).
#
#   bash scripts/size/lang-baseline.sh
#
# Builds the hello of every language that has a toolchain on this host
# (bench/size/<lang>/hello.*, and a C hello written here), each in its
# release mode, then strips a copy with the same tool for all
# (llvm-strip, else strip; Go: -ldflags="-s -w"), runs both, and writes a
# dated Markdown table with the toolchain versions, as-built and stripped
# bytes. Missing toolchains are listed as "-".
#
#   Fides native   `fid emit` (Windows: pe_ir PE; Linux: nat_ir ELF)
#   Fides via C    `fid ccompile` with zig cc (or $CC)
#   C              zig cc -O2 (or $CC), and gcc -O2 when gcc is there
#   C++            zig c++ -O2, g++ -O2
#   Rust           rustc -C opt-level=3 (-C strip=symbols for the stripped one)
#   Zig            zig build-exe -O ReleaseSmall (and ReleaseFast)
#   Go             go build (-ldflags="-s -w" for the stripped one)
#
# Environment: FID (default release/fid.exe or release/fid), OUT (default
# build/size/lang), TARGET (default: the explicit target matching HOST and
# architecture). Fides emit and ccompile both receive --target, so host
# detection cannot silently select a different output format.
# Output: $OUT/lang-baseline.md, $OUT/lang-baseline.tsv.
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) HOST=windows; X=.exe ;; Linux) HOST=linux; X="" ;; *) HOST=other; X="" ;; esac
[ -d "/c/Program Files/Go/bin" ] && PATH="$PATH:/c/Program Files/Go/bin"
if [ -z "${FID:-}" ]; then FID=release/fid$X; fi
case "$FID" in /*|[A-Za-z]:*) ;; *) FID="$ROOT/$FID" ;; esac
OUT="${OUT:-build/size/lang}"
mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd)
have() { command -v "$1" > /dev/null 2>&1; }
ZCC=""; have zig && ZCC="zig cc"
CCX="${CC:-$ZCC}"
TARGET=${TARGET:-}
if [ -z "$TARGET" ]; then
  case "$HOST" in
    windows) TARGET=x86_64-windows ;;
    linux)
      case "$(uname -m)" in
        x86_64) TARGET=x86_64-linux ;;
        aarch64|arm64) TARGET=aarch64-linux ;;
        riscv64) TARGET=riscv64-linux ;;
      esac ;;
  esac
fi
TARGET_FLAGS=()
[ -n "$TARGET" ] && TARGET_FLAGS=(--target "$TARGET")
STRIP=""
if have llvm-strip; then STRIP=llvm-strip; elif have strip; then STRIP=strip; fi

cat > "$OUT/hello.c" <<'EOF'
#include <stdio.h>
int main(void) { puts("hello"); return 0; }
EOF

# name | build command for $1 = output | version command
LANES=()
add() { LANES+=("$1"); }
add "Fides native"
add "Fides via C"
add "C (zig cc -O2)"
add "C (gcc -O2)"
add "C++ (zig c++ -O2)"
add "C++ (g++ -O2)"
add "Rust (opt-level=3)"
add "Zig (ReleaseSmall)"
add "Zig (ReleaseFast)"
add "Go"

build() {   # lane, output, stripped(0|1)
  local l=$1 o=$2 s=$3
  case $l in
    "Fides native") [ -x "$FID" ] && "$FID" emit bench/size/fides/hello.fd "${TARGET_FLAGS[@]+"${TARGET_FLAGS[@]}"}" -o "$o" ;;
    "Fides via C")  [ -x "$FID" ] && [ -n "$CCX" ] && CC="$CCX" "$FID" ccompile bench/size/fides/hello.fd "${TARGET_FLAGS[@]+"${TARGET_FLAGS[@]}"}" -o "$o" ;;
    "C (zig cc -O2)") have zig && zig cc -O2 -o "$o" "$OUT/hello.c" ;;
    "C (gcc -O2)")  have gcc && gcc -O2 -o "$o" "$OUT/hello.c" ;;
    "C++ (zig c++ -O2)") have zig && zig c++ -O2 -o "$o" bench/size/cpp/hello.cpp ;;
    "C++ (g++ -O2)") have g++ && g++ -O2 -o "$o" bench/size/cpp/hello.cpp ;;
    "Rust (opt-level=3)")
      if [ "$s" = 1 ]; then have rustc && rustc -C opt-level=3 -C strip=symbols -C debuginfo=0 -o "$o" bench/size/rust/hello.rs
      else have rustc && rustc -C opt-level=3 -o "$o" bench/size/rust/hello.rs; fi ;;
    "Zig (ReleaseSmall)") have zig && zig build-exe -O ReleaseSmall -fstrip -femit-bin="$o" bench/size/zig/hello.zig ;;
    "Zig (ReleaseFast)") have zig && zig build-exe -O ReleaseFast -femit-bin="$o" bench/size/zig/hello.zig ;;
    "Go")
      if [ "$s" = 1 ]; then have go && go build -ldflags="-s -w" -o "$o" bench/size/go/hello.go
      else have go && go build -o "$o" bench/size/go/hello.go; fi ;;
  esac
}
version() {
  case $1 in
    Fides*) [ -x "$FID" ] && "$FID" version 2>/dev/null | head -1 ;;
    "C (zig cc -O2)"|"C++ (zig c++ -O2)"|Zig*) have zig && echo "zig $(zig version)" ;;
    "C (gcc -O2)") have gcc && gcc --version | head -1 ;;
    "C++ (g++ -O2)") have g++ && g++ --version | head -1 ;;
    Rust*) have rustc && rustc --version ;;
    Go) have go && go version ;;
  esac
}
commas() { echo "$1" | sed ':a;s/\B[0-9]\{3\}\>/,&/;ta'; }
slug() { echo "$1" | tr -c 'A-Za-z0-9\n' '_' ; }

: > "$OUT/lang-baseline.tsv"
rows=()
for l in "${LANES[@]}"; do
  s=$(slug "$l")
  e="$OUT/$s$X"; es="$OUT/${s}_stripped$X"
  rm -f "$e" "$es"
  if ! build "$l" "$e" 0 > "$OUT/$s.log" 2>&1 || [ ! -f "$e" ]; then
    rows+=("| $l | - | - | - | $(version "$l" | tr '|' '/') |"); continue
  fi
  # the stripped copy: rebuilt where the language strips itself, else the
  # same executable through the strip tool
  case $l in
    Rust*|Go) build "$l" "$es" 1 >> "$OUT/$s.log" 2>&1 ;;
    "Zig (ReleaseSmall)") cp "$e" "$es" ;;   # -fstrip already
    *) cp "$e" "$es"; [ -n "$STRIP" ] && "$STRIP" "$es" >> "$OUT/$s.log" 2>&1 ;;
  esac
  a=$(wc -c < "$e" | tr -d ' ')
  b="-"; [ -f "$es" ] && b=$(wc -c < "$es" | tr -d ' ')
  out=$(timeout 20 "$e" 2>&1 | tr -d '\r' | head -1)
  outs="-"; [ -f "$es" ] && outs=$(timeout 20 "$es" 2>&1 | tr -d '\r' | head -1)
  ok=yes; { [ "$out" = hello ] && { [ "$outs" = hello ] || [ "$outs" = - ]; }; } || ok="NO ($out / $outs)"
  v=$(version "$l" | tr '|' '/')
  printf '%s\t%s\t%s\t%s\t%s\n' "$l" "$a" "$b" "$ok" "$v" >> "$OUT/lang-baseline.tsv"
  rows+=("| $l | $(commas "$a") | $(commas "$b") | $ok | $v |")
done

{
  echo "## Executable size of hello by language, $(date +%F), $(uname -s) $(uname -m)"
  echo
  echo "Fides target: ${TARGET:-host default}. Bytes as built in each language's release mode, and stripped (strip tool: ${STRIP:-none}; Rust -C strip=symbols, Go -ldflags=\"-s -w\", Zig ReleaseSmall -fstrip). Runs: the program printed hello."
  echo
  echo "| Language (mode) | As built | Stripped | Runs | Toolchain |"
  echo "|---|---:|---:|---|---|"
  printf '%s\n' "${rows[@]}"
} > "$OUT/lang-baseline.md"
cat "$OUT/lang-baseline.md"

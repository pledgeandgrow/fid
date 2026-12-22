#!/bin/bash
# tests/wasm/debug-check.sh — XT40: the debug info of `fid wasm -g`
# (compiler/wasm.fd "Debug info"): DWARF 4 in the custom sections
# .debug_abbrev, .debug_info, .debug_line and .debug_str, beside the
# "name" section. Chrome DevTools is not driven here; checked instead:
#   - tests/wasm/debug_lines.fd built with -g validates (Node's engine) and
#     tests/wasm/check_dwarf.py, which decodes the sections by hand, finds a
#     subprogram for every function body, every line sequence inside one
#     body, and a row for each line the source marks (ROW, TRAP, DECL);
#     the compile unit's DW_AT_producer is `fid <version> (Fides)` and its
#     DW_AT_comp_dir is this directory (where the build ran), with `/`;
#   - the same program built without -g has no .debug_* section, runs the
#     same, and its code is the -g module's (the sections before the custom
#     ones are byte for byte the same);
#   - with llvm-dwarfdump on PATH (LLVM_DWARFDUMP=<exe>, or `0`: skipped;
#     a SKIP line says so when it is missing, and the check still passes):
#     `--verify` finds no error, the rows of debug_lines.fd it decodes
#     from .debug_line are the rows check_dwarf.py decodes, and it prints
#     the unit's DW_AT_producer and DW_AT_comp_dir;
#   - under wasmtime (when on PATH; WASMTIME=0: not): the null store's
#     trap is reported with debug_lines.fd and the line marked `// TRAP`
#     (wasmtime reads the DWARF to symbolize its trace);
#   - tests/wasm/size_hello.fd without -g is the size printed (compare it
#     with a fid from before XT40: BASE=<fid> prints both and checks that
#     they are equal).
#
#   FID=release/fid.exe bash tests/wasm/debug-check.sh
#   OUT=<dir>   default build/wasm-debug
set -u
cd "$(dirname "$0")/../.." || exit 1
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) DEF=release/fid.exe ;; *) DEF=release/fid ;; esac
FID="${FID:-$DEF}"
OUT="${OUT:-build/wasm-debug}"
mkdir -p "$OUT"
PY=python3
command -v python3 > /dev/null 2>&1 || PY=python
WT=""
if [ "${WASMTIME:-1}" != 0 ] && command -v wasmtime > /dev/null 2>&1; then WT=wasmtime; fi
DD="${LLVM_DWARFDUMP:-}"
if [ -z "$DD" ]; then
  # llvm-dwarfdump, or the newest llvm-dwarfdump-<N> (as Debian and Ubuntu,
  # and so the CI runners, name it)
  DD=llvm-dwarfdump
  if ! command -v "$DD" > /dev/null 2>&1; then
    DD=$(compgen -c llvm-dwarfdump- 2> /dev/null | grep -E '^llvm-dwarfdump-[0-9]+$' | sort -t- -k3 -n | tail -1)
  fi
fi
if [ -z "$DD" ] || [ "$DD" = 0 ] || ! command -v "$DD" > /dev/null 2>&1; then DD=""; fi
pass=0; fail=0
res() {   # res <ok 0/1> <what> <why>
  if [ "$1" = 1 ]; then echo "PASS  $2"; pass=$((pass+1)); else echo "FAIL  $2 ($3)"; fail=$((fail+1)); fi
}
S=tests/wasm/debug_lines.fd
G="$OUT/debug_lines_g.wasm"
N="$OUT/debug_lines.wasm"
WANT=$(tr -d '\r' < "$S" | sed -n '/^\/\/ Expected output:/,/^[^/]/p' | sed -n 's|^// \(.*\)|\1|p' | sed '1d')
TRAP_LINE=$(grep -n '// TRAP$' "$S" | cut -d: -f1)

if timeout 600 "$FID" wasm "$S" -g -o "$G" > "$G.log" 2>&1 && node tests/wasm/validate.mjs "$G" > "$G.valid" 2>&1; then
  res 1 "debug_lines.fd builds with -g and validates" ""
else
  res 0 "debug_lines.fd builds with -g and validates" "$(grep -a -m1 -i 'error\|invalid' "$G.log" "$G.valid" 2> /dev/null | cut -c1-160)"
  echo "fid wasm debug info checks: $pass passed, $fail failed"
  exit 1
fi
msg=$($PY tests/wasm/check_dwarf.py "$G" "$S" --cwd 2>&1 | tr -d '\r'); rc=${PIPESTATUS[0]}
res "$([ $rc = 0 ] && echo 1 || echo 0)" "the DWARF sections decode ($msg)" "$msg"
case "$msg" in
  *", producer fid "*" (Fides), comp_dir "*) res 1 "the compile unit has DW_AT_producer and DW_AT_comp_dir (this directory)" "" ;;
  *) res 0 "the compile unit has DW_AT_producer and DW_AT_comp_dir (this directory)" "see the line above" ;;
esac

# without -g: no debug sections, the same code, the same run
if timeout 600 "$FID" wasm "$S" -o "$N" > "$N.log" 2>&1; then
  msg=$($PY tests/wasm/check_dwarf.py --absent "$N" 2>&1); rc=$?
  res "$([ $rc = 0 ] && echo 1 || echo 0)" "without -g: no .debug_* section" "$msg"
  n=$(wc -c < "$N")
  cmp -s -n "$n" "$N" "$G"
  res "$([ $? = 0 ] && echo 1 || echo 0)" "-g only appends sections ($n bytes without, $(wc -c < "$G") with)" "the first $n bytes differ"
  for w in "$N" "$G"; do
    timeout 120 node scripts/wasm-run.mjs "$w" < /dev/null > "$w.node.out" 2> "$w.node.err"
    got=$(tr -d '\r' < "$w.node.out")
    res "$([ "$got" = "$WANT" ] && echo 1 || echo 0)" "$(basename "$w") under node prints the Expected output" "output differs"
  done
else
  res 0 "debug_lines.fd builds without -g" "build failed"
fi

# llvm-dwarfdump: an independent reader
if [ -n "$DD" ]; then
  "$DD" --verify "$G" > "$G.verify" 2>&1; rc=$?
  res "$([ $rc = 0 ] && ! grep -qi '^error' "$G.verify" && echo 1 || echo 0)" "llvm-dwarfdump --verify" "$(grep -i -m1 'error' "$G.verify" | cut -c1-160)"
  "$DD" --debug-line "$G" > "$G.lines" 2>&1
  # its rows of file 1 (the input file): "0x<address> <line> <column> <file> ..."
  tr -d '\r' < "$G.lines" | awk '$1 ~ /^0x[0-9a-f]+$/ && $4 == 1 && $0 !~ /end_sequence/ { printf "0x%s debug_lines.fd:%d\n", substr($1, length($1) - 7), $2 }' | sort -u > "$G.rows.llvm"
  $PY tests/wasm/check_dwarf.py "$G" "$S" --rows | tr -d '\r' | sort -u > "$G.rows.own"
  nr=$(wc -l < "$G.rows.own")
  res "$([ "$nr" -gt 0 ] && cmp -s "$G.rows.llvm" "$G.rows.own" && echo 1 || echo 0)" "llvm-dwarfdump --debug-line decodes the same $nr rows of debug_lines.fd" "see $G.rows.llvm and $G.rows.own"
  "$DD" --debug-info "$G" > "$G.info" 2>&1
  cdir=$(tr -d '\r' < "$G.info" | sed -n 's/.*DW_AT_comp_dir[^"]*("\(.*\)").*/\1/p' | head -1)
  prod=$(tr -d '\r' < "$G.info" | sed -n 's/.*DW_AT_producer[^"]*("\(.*\)").*/\1/p' | head -1)
  own_cdir=$(printf '%s\n' "$msg" | sed -n 's/.*, comp_dir //p' | head -1)
  own_prod=$(printf '%s\n' "$msg" | sed -n 's/.*, producer \(.*\), comp_dir .*/\1/p' | head -1)
  if [ -n "$cdir" ] && [ -n "$prod" ] && [ "$own_prod" = "$prod" ] && [ "$own_cdir" = "$cdir" ]; then
    res 1 "llvm-dwarfdump: DW_AT_producer \"$prod\", DW_AT_comp_dir \"$cdir\"" ""
  else
    res 0 "llvm-dwarfdump reads the same DW_AT_producer and DW_AT_comp_dir" "own decoder prints \"$own_prod\" and \"$own_cdir\"; llvm-dwarfdump prints \"$prod\" and \"$cdir\""
  fi
  for f in main fact fib poke; do
    ln=$(grep -n "// DECL $f\$" "$S" | cut -d: -f1)
    tr -d '\r' < "$G.info" | awk -v f="$f" -v ln="$ln" '
      /DW_TAG_subprogram/ { name = ""; }
      /DW_AT_name/ { name = $0 }
      /DW_AT_decl_line/ && name ~ "\\(\"" f "\"\\)" { if ($0 ~ "\\(" ln "\\)") ok = 1 }
      END { exit ok ? 0 : 1 }'
    res "$([ $? = 0 ] && echo 1 || echo 0)" "llvm-dwarfdump: $f is declared at debug_lines.fd:$ln" "no such DW_AT_decl_line"
  done
else
  echo "SKIP  llvm-dwarfdump: not on PATH (or LLVM_DWARFDUMP=0): --verify and its decoding of the rows, declarations, producer and comp_dir were not run"
fi

# wasmtime symbolizes its trap trace from the DWARF
if [ -n "$WT" ]; then
  WASMTIME_BACKTRACE_DETAILS=1 timeout 120 wasmtime run -D debug-info=y "$G" < /dev/null > "$G.wt.out" 2> "$G.wt.err"
  grep -aq "debug_lines.fd:$TRAP_LINE" "$G.wt.err"
  res "$([ $? = 0 ] && echo 1 || echo 0)" "wasmtime's trap trace names debug_lines.fd:$TRAP_LINE" "$(grep -a -m1 'poke\|error' "$G.wt.err" | cut -c1-160)"
else
  echo "SKIP  wasmtime: not on PATH (or WASMTIME=0): the trap trace is not checked"
fi

# hello world without -g: its size
H=tests/wasm/size_hello.fd
if timeout 600 "$FID" wasm "$H" -o "$OUT/hello.wasm" > "$OUT/hello.log" 2>&1; then
  hs=$(wc -c < "$OUT/hello.wasm")
  if [ -n "${BASE:-}" ]; then
    timeout 600 "$BASE" wasm "$H" -o "$OUT/hello_base.wasm" > "$OUT/hello_base.log" 2>&1
    bs=$(wc -c < "$OUT/hello_base.wasm")
    res "$([ "$hs" = "$bs" ] && echo 1 || echo 0)" "size_hello.fd without -g: $hs bytes, $bs with BASE" "the size changed"
  else
    echo "size_hello.fd without -g: $hs bytes"
  fi
  timeout 600 "$FID" wasm "$H" -g -o "$OUT/hello_g.wasm" > "$OUT/hello_g.log" 2>&1 && echo "size_hello.fd with -g: $(wc -c < "$OUT/hello_g.wasm") bytes"
else
  res 0 "size_hello.fd builds" "build failed"
fi
echo "fid wasm debug info checks: $pass passed, $fail failed"
[ $fail = 0 ]

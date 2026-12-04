#!/usr/bin/env bash
# FC86: string literals lex in linear time. The lexer appended one character
# at a time (a 400 KB literal took 6.8 s, a 1.6 MB one never finished in
# 120 s); runs of plain bytes are now one slice each (lexer.fd
# read_plain_run, lex_acc_add, lex_acc_done; parser.fd parse_fstring_parts).
# A generated file with a 1.6 MB string literal (plain text, \n escapes and
# a two-byte character in every piece), a 400 KB raw string and a 400 KB
# f-string with interpolations is lexed by `fid dump-tokens` under LIMIT
# seconds (default 1), and `fid check` of it is timed (it must succeed;
# its time is printed). Usage: bash tests/tooling/fc86-long-literal-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-${FID:-release/fid.exe}}"
LIMIT="${LIMIT:-1}"
export FID_HOME="${FID_HOME:-$(cygpath -m "$(pwd)" 2>/dev/null || pwd)}"
W="build/fc86-tmp/fc86.$$"
mkdir -p "$W"
fail=0
SRC="$W/long.fd"
{
  printf 'fn main() {\n    val n: i64 = 7;\n    val a: str = "'
  # 40,000 pieces of 41 bytes: 1.64 MB of source text
  yes 'abcdefghijklmnopqrstuvwxyz0123456789 é\n' | head -n 40000 | tr -d '\n'
  printf '";\n    val r: str = r#"'
  yes 'raw \ text "q" é ' | head -n 20000 | tr -d '\n'
  printf '"#;\n    val f: str = f"'
  yes 'x {n} y \x7B ' | head -n 30000 | tr -d '\n'
  printf '";\n    println(int_to_str(a.len() + r.len() + f.len()));\n}\n'
} > "$SRC"
echo "     source: $(wc -c < "$SRC") bytes"
now_ms() { date +%s%3N; }
t0=$(now_ms)
"$FID" dump-tokens "$SRC" > "$W/tokens.txt" 2>&1
rc=$?
t1=$(now_ms)
ms=$((t1 - t0))
if [ "$rc" -eq 0 ] && grep -q 'EOF\|Eof' "$W/tokens.txt"; then
  if [ "$ms" -lt $((LIMIT * 1000)) ]; then
    echo "ok   dump-tokens of a 1.6 MB literal in ${ms} ms (limit ${LIMIT} s)"
  else
    echo "FAIL dump-tokens took ${ms} ms (limit ${LIMIT} s)"; fail=1
  fi
else
  echo "FAIL dump-tokens exited $rc"; tail -5 "$W/tokens.txt"; fail=1
fi
t0=$(now_ms)
if "$FID" check "$SRC" > "$W/check.txt" 2>&1; then
  echo "ok   check passes (${t0:+$(( $(now_ms) - t0 ))} ms)"
else
  echo "FAIL check: $(tail -3 "$W/check.txt")"; fail=1
fi
rm -rf "$W"
exit "$fail"

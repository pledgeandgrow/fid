#!/usr/bin/env bash
# OP28 (competitive roadmap): comptime evaluation of whole tables and
# parsers. tests/bootstrap/test_comptime_table.fd builds a CRC table and
# tests/bootstrap/test_comptime_parser.fd parses constant text (core string
# functions and plain helper functions inside a comptime fn); in both, the
# compiler computes the values, `main` only builds the result from them (no
# call to the builder or the parser is left in it), nothing falls back to
# run time ("warning: comptime" absent) and the output is the expected one.
#
# usage: tests/tooling/op28-comptime-parser.sh [fid]   (default:
# release/fid.exe, run from the repository root)
set -u
FID="${1:-release/fid.exe}"
fail=0
tmp="${TMPDIR:-/tmp}/op28.$$"
mkdir -p "$tmp"
check() { # check <label> <text> <fixed string> <want: 1 present, 0 absent>
    if printf '%s\n' "$2" | grep -qF -- "$3"; then got=1; else got=0; fi
    if [ "$got" = "$4" ]; then
        echo "ok    $1"
    else
        echo "FAIL  $1"
        printf '%s\n' "$2" | sed 's/^/      /' | head -20
        fail=1
    fi
}
main_of() { # main_of <c file>: the body of main_entry
    awk '/^(static )?int64_t main_entry\(void\* v0\) \{/{p=1} p{print} p&&/^}/{exit}' "$1"
}
expected() { # the "// Expected output:" block of a test
    awk '/^\/\/ Expected output:/{p=1; next} p&&/^\/\/ /{sub(/^\/\/ /,""); print; next} p{exit}' "$1"
}
for t in test_comptime_table test_comptime_parser; do
    src="tests/bootstrap/$t.fd"
    out=$("$FID" run "$src" 2>"$tmp/$t.err" | grep -v '^\[')
    err=$(cat "$tmp/$t.err")
    want=$(expected "$src")
    if [ "$out" = "$want" ]; then echo "ok    $t: output"; else
        echo "FAIL  $t: output"; printf 'got:\n%s\nwant:\n%s\n' "$out" "$want" | sed 's/^/      /'; fail=1; fi
    check "$t: nothing left to run time" "$err" "warning: comptime" 0
    "$FID" dump-c "$src" >"$tmp/$t.c" 2>/dev/null
    body=$(main_of "$tmp/$t.c")
    check "$t: main_entry found" "$body" "main_entry" 1
done
tbody=$(main_of "$tmp/test_comptime_table.c")
check "table: main calls no crc_table" "$tbody" "crc_table(" 0
check "table: the entry 1996959894 is in main" "$tbody" "1996959894" 1
pbody=$(main_of "$tmp/test_comptime_parser.c")
check "parser: main calls no parse_nums" "$pbody" "parse_nums((" 0
check "parser: main calls no config_keys" "$pbody" "config_keys((" 0
check "parser: main calls no config_values" "$pbody" "config_values((" 0
check "parser: main still calls the run-time parser" "$pbody" "parse_nums_rt((" 1
check "parser: the parsed 300 is in main" "$pbody" "300LL" 1
# Nested compile-time unrolling: a literal inner `for` inside a
# non-literal outer `for` or `while` must still be unrolled. The
# compile-time pass rebuilds those statements after transforming their
# bodies; when it did not, the inner loop survived in `main` (one call to
# the marker instead of sixteen) and the cold-bootstrap C differed.
cat >"$tmp/nested-unroll.fd" <<'EOF'
fn ct_nested_mark_for(x: i64) -> i64 { return x + 1; }
fn ct_nested_mark_while(x: i64) -> i64 { return x + 2; }

fn main() -> i64 {
    var acc: i64 = 0;
    var blocks: i64 = 1;
    for block in 0..blocks {
        for i in 0..16 {
            acc = acc + ct_nested_mark_for(block + i);
        }
    }
    var n: i64 = 0;
    while n < 1 {
        for j in 0..16 {
            acc = acc + ct_nested_mark_while(n + j);
        }
        n = n + 1;
    }
    println(acc);
    return 0;
}
EOF
if "$FID" dump-c "$tmp/nested-unroll.fd" >"$tmp/nested-unroll.c" 2>"$tmp/nested-unroll.err"; then
    for nm in ct_nested_mark_for ct_nested_mark_while; do
        calls=$(grep -oF "$nm((void*)" "$tmp/nested-unroll.c" | wc -l | tr -d ' ')
        if [ "$calls" = 16 ]; then
            echo "ok    nested unroll: $nm sixteen times"
        else
            echo "FAIL  nested unroll: $nm call count $calls (want 16)"
            fail=1
        fi
    done
else
    echo "FAIL  nested unroll: does not compile"
    sed 's/^/      /' "$tmp/nested-unroll.err" | head -12
    fail=1
fi
nu_out=$("$FID" run "$tmp/nested-unroll.fd" 2>/dev/null | grep -v '^\[')
if [ "$nu_out" = 288 ]; then echo "ok    nested unroll: output"; else
    echo "FAIL  nested unroll: output '$nu_out' (want 288)"; fail=1; fi

rm -rf "$tmp"
exit $fail

#!/bin/bash
# FC89 and FC80 (docs/roadmap/compiler-roadmap.md):
#  - `fid ast <file>` prints the file's whole AST in flat_ast.fd's layout
#    (golden below), `--json` the same tree as JSON, and the dump-ast,
#    dump-ast-flat and dump-ast-raw aliases print the same;
#  - a file with two parse errors gets two `error[E020]` blocks, each with
#    its own `-->` line and caret.
#   FID=release/fid.exe bash tests/tooling/fid-ast-check.sh
# Run from the repository root. Needs a fid built from a tree with FC89
# (compiler/main.fd cmd_ast). Exit 0 when every check passes.
FID=${FID:-release/fid.exe}
DIR=$(mktemp -d)
trap 'rm -rf "$DIR"' EXIT
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }

cat > "$DIR/small.fd" <<'EOF'
fn add(a: i64, b: i64) -> i64 {
    return a + b * 2;
}
EOF
cat > "$DIR/want.txt" <<'EOF'
Program
  ModuleNone
  Func "add" false false false false false
    TypeParams 0
    Param "a" false 0
      I64
    Param "b" false 0
      I64
    I64
    Return 2
      Binary Add
        Ident "a"
        Binary Mul
          Ident "b"
          IntLit 2
  Layers 0
  Models 0
  Components 0
  Systems 0
  StateMachines 0
  EventHandlers 0
EOF

"$FID" ast "$DIR/small.fd" 2>/dev/null | tr -d '\r' > "$DIR/got.txt"
if diff -u "$DIR/want.txt" "$DIR/got.txt"; then ok "fid ast golden"; else bad "fid ast golden"; fi
for alias in dump-ast dump-ast-flat dump-ast-raw; do
    "$FID" $alias "$DIR/small.fd" 2>/dev/null | tr -d '\r' > "$DIR/alias.txt"
    if cmp -s "$DIR/want.txt" "$DIR/alias.txt"; then ok "fid $alias = fid ast"; else bad "fid $alias differs from fid ast"; fi
done

"$FID" ast "$DIR/small.fd" --json 2>/dev/null | tr -d '\r' > "$DIR/got.json"
for want in '{"kind": "Program", "fields": "", "children": [' \
            '{"kind": "Func", "fields": "\"add\" false false false false false", "children": [' \
            '{"kind": "IntLit", "fields": "2", "children": []}]}]}]}]},' \
            '{"kind": "EventHandlers", "fields": "0", "children": []}]}'; do
    if grep -qF -- "$want" "$DIR/got.json"; then ok "--json has $want"; else bad "--json lacks $want"; fi
done
if command -v python3 >/dev/null 2>&1; then
    if python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$DIR/got.json" 2>/dev/null; then
        ok "--json parses as JSON"
    else
        bad "--json does not parse as JSON"
    fi
fi

cat > "$DIR/two.fd" <<'EOF'
fn f() -> i64 {
    val x: i64 = ;
    return 0;
}
fn main() -> i64 {
    return );
}
EOF
"$FID" check "$DIR/two.fd" > "$DIR/two.out" 2>&1
tr -d '\r' < "$DIR/two.out" > "$DIR/two.txt"
n_err=$(grep -c '^error\[E020\]' "$DIR/two.txt")
n_loc=$(grep -c -- '--> .*two.fd:[0-9]*:[0-9]*' "$DIR/two.txt")
if [ "$n_err" -eq 2 ]; then ok "two error[E020] blocks"; else bad "two error[E020] blocks: got $n_err"; cat "$DIR/two.txt"; fi
if [ "$n_loc" -eq 2 ]; then ok "two --> lines"; else bad "two --> lines: got $n_loc"; fi
if grep -q -- 'two.fd:2:' "$DIR/two.txt" && grep -q -- 'two.fd:6:' "$DIR/two.txt"; then
    ok "each error at its own line (2 and 6)"
else
    bad "each error at its own line (2 and 6)"
fi
exit $fail

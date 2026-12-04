#!/usr/bin/env bash
# OM20: `fid explain <file.fd> --reach <fn>` says why a function is in the
# C ccompile writes (codegen_c.fd cg_explain_reach): a shortest root path
# (the live graph is walked breadth first under explain), the admission
# rule and the exact use of each edge, the live referrers, and its
# emitted / address-taken / linker-collectable state; a root's reason names
# its annotation (@export); a dead function is "not in the C".
#   FID=build/x/fid-dev.exe bash tests/tooling/om20-explain-reach-check.sh
set -u
FID=${FID:-release/fid.exe}
TMP=${TMPDIR:-/tmp}/fid-om20-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

# has <label> <fn> <substring>: `explain --reach <fn>` of the program says it
has() {
    "$FID" explain "$TMP/p.fd" --reach "$2" > "$TMP/out.txt" 2> "$TMP/err.txt"
    if grep -qF -- "$3" "$TMP/out.txt"; then
        ok "$1"
    else
        bad "$1: no \"$3\" in:"
        sed 's/^/     /' "$TMP/out.txt" | head -20
    fi
}

cat > "$TMP/p.fd" <<'FD'
fn om20_leaf(x: i64) -> i64 {
    return x * 3;
}

fn om20_mid(x: i64) -> i64 {
    return om20_leaf(x) + 1;
}

fn om20_dead() -> i64 {
    return om20_leaf(9);
}

@export
fn om20_api(x: i64) -> i64 {
    return x + 7;
}

fn main() {
    print(om20_mid(2));
    print(om20_leaf(4));
}
FD

# om20_leaf: main calls it directly and through om20_mid: the shortest path
# is the direct call
has "in the C" om20_leaf "om20_leaf: in the C"
has "shortest path: one edge from main" om20_leaf "shortest root path: 1 edge(s)"
has "the exact use: the call" om20_leaf "<- main (call) calls om20_leaf(..)"
has "every live referrer" om20_leaf "om20_mid (call)"
has "root reason" om20_leaf "main is a root: the program's entry"
has "emitted state" om20_leaf "emitted: yes"
has "address-taken state" om20_leaf "address taken: only by __p_fns"
has "linker-collectable state" om20_leaf "linker-collectable: no"
# om20_mid: one edge, the admission rule
has "admission rule" om20_mid "admitted by: call"
# an annotation that made a symbol live
has "@export root" om20_api "is a root: an export, interrupt or kernel entry (@export)"
has "exported: not collectable" om20_api "linker-collectable: no (exported)"
# nothing reaches it
"$FID" explain "$TMP/p.fd" --reach om20_dead > "$TMP/out.txt" 2>/dev/null
if grep -qF "om20_dead: not in the C" "$TMP/out.txt" || grep -qF "no function \`om20_dead\`" "$TMP/out.txt"; then
    ok "a dead function is not in the C"
else
    bad "a dead function: $(head -3 "$TMP/out.txt")"
fi
# a C runtime root on hello
"$FID" explain tests/bootstrap/hello.fd --reach Vec_sort > "$TMP/out.txt" 2>/dev/null
if grep -qF "Vec_sort is a root: the C runtime calls it by name" "$TMP/out.txt"; then
    ok "hello: Vec_sort is a C runtime root"
else
    bad "hello: Vec_sort: $(head -3 "$TMP/out.txt")"
fi

if [ "$fails" -eq 0 ]; then
    echo "PASS"
    exit 0
fi
echo "om20-explain-reach-check: $fails failed"
exit 1

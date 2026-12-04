#!/usr/bin/env bash
# OM131: `fid explain <file.fd> --missed [<name>]` names, for each missed
# optimization, the constraint that blocked it (iropt.fd
# iropt_explain_missed, checks.fd explain_branch_why/explain_missed_copies):
#   scalar replacement of a local Vec: effect (handed to a call) and panic
#   (an index not proved below the pushes); a branch: input (a parameter)
#   and alias (a global); a copy: ownership (CP4); a call: the inliner's
#   reason with its constraint.
#   FID=build/x/fid-dev.exe bash tests/tooling/om131-explain-reasons-check.sh
set -u
FID=${FID:-release/fid.exe}
TMP=${TMPDIR:-/tmp}/fid-om131-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

# expect <label> <file> <name> <substring>: `explain --missed <name>` says it
expect() {
    "$FID" explain "$2" --missed "$3" > "$TMP/out.txt" 2> "$TMP/err.txt"
    if grep -qF -- "$4" "$TMP/out.txt"; then
        ok "$1"
    else
        bad "$1: no \"$4\" in:"
        sed 's/^/     /' "$TMP/out.txt" | head -20
    fi
}

# 1. scalar replacement, effect: the Vec is handed to a function
cat > "$TMP/sroa_call.fd" <<'FD'
fn total(v: Vec<i64>) -> i64 {
    return v.get(0) + v.get(1);
}

fn om131_passed() -> i64 {
    var v: Vec<i64> = Vec::new();
    v.push(4);
    v.push(5);
    return total(v);
}

fn main() {
    print(om131_passed());
}
FD
expect "scalar replacement blocked by a call: effect" "$TMP/sroa_call.fd" om131_passed "not scalar-replaced: effect constraint"

# 2. scalar replacement, panic: an index the pushes do not prove
cat > "$TMP/sroa_index.fd" <<'FD'
fn om131_index(i: i64) -> i64 {
    var v: Vec<i64> = Vec::new();
    v.push(10);
    v.push(20);
    return v.get(i);
}

fn main() {
    print(om131_index(1));
}
FD
expect "scalar replacement blocked by an unproved index: panic" "$TMP/sroa_index.fd" om131_index "panic constraint"

# 3. a branch on a parameter: input (a function that stays: called with a
# constant at its only call, it is inlined and the branch folded, and
# nothing is missed; self-recursion, or a sum of two calls, would become
# a loop through tail-recursion elimination)
cat > "$TMP/branch_param.fd" <<'FD'
fn om131_pick(x: i64) -> i64 {
    if x > 3 {
        return om131_pick(x - 4) - om131_pick(x - 3);
    }
    return 2;
}

fn main() {
    var i: i64 = 0;
    while i < 9 {
        print(om131_pick(i));
        i = i + 1;
    }
}
FD
expect "branch on a parameter: input" "$TMP/branch_param.fd" om131_pick "depends on parameter"

# 4. a branch on a global: alias
cat > "$TMP/branch_global.fd" <<'FD'
var om131_counter: i64 = 0;

fn om131_bump() {
    om131_counter = om131_counter + 1;
}

fn om131_check(n: i64) -> i64 {
    if om131_counter > 2 {
        return 1;
    }
    if n > 0 {
        om131_bump();
        return om131_check(n - 1);
    }
    return 0;
}

fn main() {
    om131_bump();
    print(om131_check(4));
}
FD
expect "branch on a global: alias" "$TMP/branch_global.fd" om131_check "alias constraint: it reads global"

# 5. a copy the ownership rule needs
cat > "$TMP/copy.fd" <<'FD'
fn om131_copy() -> i64 {
    var a: Vec<i64> = Vec::new();
    a.push(1);
    var b: Vec<i64> = a;
    b.push(2);
    return a.len() + b.len();
}

fn main() {
    print(om131_copy());
}
FD
expect "a second owner: ownership" "$TMP/copy.fd" om131_copy "ownership constraint"

# 6. a call not inlined, with the inliner's reason and its constraint
cat > "$TMP/inline.fd" <<'FD'
fn om131_fact(n: i64) -> i64 {
    if n <= 1 {
        return 1;
    }
    return n * om131_fact(n - 1);
}

fn main() {
    print(om131_fact(6));
}
FD
expect "a call not inlined: named reason" "$TMP/inline.fd" om131_fact "call to om131_fact not inlined: "
expect "a call not inlined: its constraint" "$TMP/inline.fd" om131_fact " constraint]"

if [ "$fails" -eq 0 ]; then
    echo "PASS"
    exit 0
fi
echo "om131-explain-reasons-check: $fails failed"
exit 1

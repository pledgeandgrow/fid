#!/usr/bin/env bash
# OM33: dead globals and initialization work are pruned. What this checks:
#   - an unread immutable and an unread mutable global with literal
#     initializers leave the generated C entirely;
#   - an unread heap-typed global (HashMap, Vec) with an only-allocating
#     initializer leaves the C with its initializer edge: HashMap_new is not
#     kept by a global the program never reads;
#   - a global whose initializer has observable side effects (I/O) stays,
#     its initializer function stays, and the program still initializes in
#     source order before main (compiled output == fid run output);
#   - a global whose initializer calls a program function stays, and so does
#     the callee (the call may panic, so it is observable);
#   - a live global keeps its initializer edge (its callee is in the C);
#   - the fallbacks: FID_C_PRUNE=0 and FID_LOWER_ALL=1 restore the omitted
#     globals and their edges.
#   FID=<compiler>   default release/fid.exe
#   CC=<c compiler>  default zig cc; NO_CC=1 skips the ccompile runs
# Exit status: the number of failed checks.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID=${FID:-release/fid.exe}
case "$FID" in /*|?:*) ;; *) FID="$(pwd)/$FID" ;; esac
export CC=${CC:-zig cc}
export FID_ITASK_QUIET=1
NO_CC=${NO_CC:-0}
TMP=${TMPDIR:-/tmp}/fid-om33-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

if [ ! -f "$FID" ]; then
    echo "SKIP: no compiler at $FID (set FID=)"
    exit 0
fi

dump_c() {
    local tag=$1 src=$2
    shift 2
    if ! env "$@" "$FID" dump-c --no-cache "$src" > "$TMP/$tag.c" 2> "$TMP/$tag.err"; then
        bad "$tag: dump-c failed"
        sed 's/^/     /' "$TMP/$tag.err" | head -12
        return 1
    fi
    return 0
}

expect_gdef() {
    local want=$1 file=$2 gv=$3 label=$4
    # the C definition of a global: "static <type> _g_<name> = ...;"
    if grep -Eq "^static [^;]*_g_$gv" "$file"; then
        if [ "$want" = yes ]; then ok "$label: $gv is present"; else bad "$label: $gv is present"; fi
    else
        if [ "$want" = yes ]; then bad "$label: $gv is missing"; else ok "$label: $gv is absent"; fi
    fi
}

expect_fn() {
    local want=$1 file=$2 fn=$3 label=$4
    if grep -Eq "^static [^;]*$fn\\([^;]*\\) \\{" "$file"; then
        if [ "$want" = yes ]; then ok "$label: $fn is present"; else bad "$label: $fn is present"; fi
    else
        if [ "$want" = yes ]; then bad "$label: $fn is missing"; else ok "$label: $fn is absent"; fi
    fi
}

same_output() {
    local f=$1 tag=$2
    if [ "$NO_CC" = "1" ]; then
        return 0
    fi
    "$FID" run "$f" > "$TMP/$tag.run" 2>&1
    local rs=$?
    if ! "$FID" ccompile --no-cache "$f" -o "$TMP/$tag.exe" > "$TMP/$tag.cc" 2>&1; then
        bad "$tag: ccompile failed"; head -5 "$TMP/$tag.cc" | sed 's/^/     /'
        return 1
    fi
    "$TMP/$tag.exe" > "$TMP/$tag.out" 2>&1
    local cs=$?
    if [ $rs -ne $cs ] || ! cmp -s "$TMP/$tag.run" "$TMP/$tag.out"; then
        bad "$tag: the C build differs from fid run (exit $cs vs $rs)"
        diff "$TMP/$tag.run" "$TMP/$tag.out" | head -5 | sed 's/^/     /'
        return 1
    fi
    ok "$tag: the C build prints what fid run prints"
}

# --- 1. unread globals with literal initializers are omitted, observable
# initializers are kept, and initialization order is source order
cat > "$TMP/globals.fd" <<'FD'
var g33_lit_i: i64 = 42;
var g33_lit_mut: i64 = 43;
var g33_map: HashMap<str, i64> = HashMap::new();
var g33_vec: Vec<i64> = Vec::new();
var g33_side_a: i64 = zz_om33_side_a();
var g33_side_b: i64 = zz_om33_side_b();

fn zz_om33_side_a() -> i64 {
    print("init-a\n");
    return 1;
}

fn zz_om33_side_b() -> i64 {
    print("init-b\n");
    return 2;
}

fn main() -> i64 {
    println("main-om33");
    return 0;
}
FD
if dump_c globals "$TMP/globals.fd"; then
    expect_gdef no "$TMP/globals.c" g33_lit_i "unread-literal"
    expect_gdef no "$TMP/globals.c" g33_lit_mut "unread-literal-mutable"
    expect_gdef no "$TMP/globals.c" g33_map "unread-allocating"
    expect_gdef no "$TMP/globals.c" g33_vec "unread-allocating-vec"
    expect_gdef yes "$TMP/globals.c" g33_side_a "observable-initializer"
    expect_gdef yes "$TMP/globals.c" g33_side_b "observable-initializer"
    expect_fn yes "$TMP/globals.c" zz_om33_side_a "observable-initializer"
    expect_fn yes "$TMP/globals.c" zz_om33_side_b "observable-initializer"
    if grep -q 'init-a' "$TMP/globals.c" && grep -q 'init-b' "$TMP/globals.c"; then
        ok "observable-initializer: both side-effect strings stay in the C"
    else
        bad "observable-initializer: a side-effect string left the C"
    fi
    if grep -q 'HashMap_new' "$TMP/globals.c"; then
        bad "unread-allocating: the map global's HashMap_new edge survived"
    else
        ok "unread-allocating: the map global's initializer edge (HashMap_new) is gone"
    fi
else
    bad "unread-literal: no C to check"
fi
same_output "$TMP/globals.fd" globals-order

# --- 2. the fallbacks restore the omitted globals and their edges
if dump_c globals-p0 "$TMP/globals.fd" FID_C_PRUNE=0; then
    expect_gdef yes "$TMP/globals-p0.c" g33_lit_i "FID_C_PRUNE=0"
    expect_gdef yes "$TMP/globals-p0.c" g33_map "FID_C_PRUNE=0"
    if grep -q 'HashMap_new' "$TMP/globals-p0.c"; then
        ok "FID_C_PRUNE=0: HashMap_new is back"
    else
        bad "FID_C_PRUNE=0: HashMap_new did not come back"
    fi
else
    bad "FID_C_PRUNE=0: no C to check"
fi
if dump_c globals-la "$TMP/globals.fd" FID_LOWER_ALL=1; then
    expect_gdef yes "$TMP/globals-la.c" g33_lit_i "FID_LOWER_ALL=1"
else
    bad "FID_LOWER_ALL=1: no C to check"
fi

# --- 3. a live global keeps its initializer edge, and the value is right
cat > "$TMP/seed.fd" <<'FD'
fn zz_om33_seed() -> i64 {
    return 41;
}

var g33_seed: i64 = zz_om33_seed();

fn main() -> i64 {
    println(g33_seed + 1);
    return 0;
}
FD
if dump_c seed "$TMP/seed.fd"; then
    expect_fn yes "$TMP/seed.c" zz_om33_seed "live-global-edge"
    expect_gdef yes "$TMP/seed.c" g33_seed "live-global-edge"
else
    bad "live-global-edge: no C to check"
fi
same_output "$TMP/seed.fd" live-global-edge

# --- 4. an unread global whose initializer calls a program function stays:
# the call may panic, so it is observable and kept (with the global)
cat > "$TMP/call.fd" <<'FD'
var g33_call: i64 = zz_om33_pure();

fn zz_om33_pure() -> i64 {
    return 5;
}

fn main() -> i64 {
    println("om33-call");
    return 0;
}
FD
if dump_c call "$TMP/call.fd"; then
    expect_fn yes "$TMP/call.c" zz_om33_pure "observable-call"
    expect_gdef yes "$TMP/call.c" g33_call "observable-call"
else
    bad "observable-call: no C to check"
fi
same_output "$TMP/call.fd" observable-call

echo "om33-dead-globals-check: $fails failed"
exit $fails

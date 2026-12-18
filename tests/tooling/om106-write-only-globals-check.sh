#!/usr/bin/env bash
# OM106: write-only globals are eliminated precisely (codegen_c.fd
# cg_om106_compute, cg_store_write_only). A scalar global (integer, float,
# bool) whose every GlobalAddr in live code is only a Store's pointer leaves
# the C: the GlobalAddr becomes 0 and the Store nothing, with an
# "OM106: ... is never read" comment where the store was. What this checks:
#   - a store-only integer, a store-only float and a store-only bool leave
#     the C, and the program's output is unchanged;
#   - a global that is read (here: incremented) is kept, so the analysis is
#     precise;
#   - the kept cases the entry names: a heap-typed global (Vec) that is only
#     stored to stays (its drop and leak semantics are untouched), and a
#     global another global's initializer names stays;
#   - the switches that keep write-only globals: FID_C_WO_GLOBALS=0 (the
#     documented kill switch), FID_C_REGISTER_ALL=1 and FID_C_PRUNE=0.
#     (-g is a kept case too, but only ccompile wires it into the C's debug
#     info, whose text no dump-c-style view exposes; cg_om106_compute's
#     g_c_dbg guard is the code that holds it there.)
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
TMP=${TMPDIR:-/tmp}/fid-om106-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

if [ ! -f "$FID" ]; then
    echo "SKIP: no compiler at $FID (set FID=)"
    exit 0
fi

cat > "$TMP/wo.fd" <<'FD'
var g_wo_const: i64 = 0;
var g_wo_float: f64 = 0.0;
var g_wo_bool: bool = false;
var g_wo_rw: i64 = 0;
var g_wo_heap_v: Vec<i64> = Vec::new();
var g_wo_seed: i64 = 5;
var g_wo_named: i64 = g_wo_seed;

fn main() -> i64 {
    g_wo_const = 9;
    g_wo_float = 2.5;
    g_wo_bool = true;
    g_wo_rw = g_wo_rw + 1;
    g_wo_rw = g_wo_rw + 2;
    g_wo_heap_v = Vec::new();
    println(g_wo_rw);
    println(g_wo_named);
    return 0;
}
FD

dump_c() {
    local tag=$1
    shift
    # remaining args: NAME=VALUE env assignments (and CLI flags, if ever needed)
    local envs=() flags=() a
    for a in "$@"; do
        case "$a" in
            *=*) envs+=("$a") ;;
            *) flags+=("$a") ;;
        esac
    done
    if ! env ${envs[@]+"${envs[@]}"} "$FID" dump-c --no-cache ${flags[@]+"${flags[@]}"} "$TMP/wo.fd" > "$TMP/$tag.c" 2> "$TMP/$tag.err"; then
        bad "$tag: dump-c failed"
        sed 's/^/     /' "$TMP/$tag.err" | head -12
        return 1
    fi
    return 0
}

expect_gdef() {
    local want=$1 file=$2 gv=$3 label=$4
    # the C definition of a global: "static <type> _g_<name> = ...;"
    # (an OM106 comment mentioning the name does not start with "static")
    if grep -Eq "^static [^;]*_g_$gv" "$file"; then
        if [ "$want" = yes ]; then ok "$label: $gv is present"; else bad "$label: $gv is present"; fi
    else
        if [ "$want" = yes ]; then bad "$label: $gv is missing"; else ok "$label: $gv is absent"; fi
    fi
}

if dump_c plain; then
    expect_gdef no "$TMP/plain.c" g_wo_const "store-only-int"
    expect_gdef no "$TMP/plain.c" g_wo_float "store-only-float"
    expect_gdef no "$TMP/plain.c" g_wo_bool "store-only-bool"
    if grep -q 'OM106: _g_g_wo_const is never read' "$TMP/plain.c"; then
        ok "store-only-int: the store is replaced by the OM106 comment"
    else
        bad "store-only-int: no OM106 marker where the store was"
    fi
    expect_gdef yes "$TMP/plain.c" g_wo_rw "read-global-kept"
    expect_gdef yes "$TMP/plain.c" g_wo_heap_v "heap-typed-kept"
    expect_gdef yes "$TMP/plain.c" g_wo_seed "initializer-named-kept"
    expect_gdef yes "$TMP/plain.c" g_wo_named "initializer-named-kept"
else
    bad "store-only-int: no C to check"
fi

# The program's output is what fid run prints, with and without the mid-end
# (the store removal must not change behavior)
if [ "$NO_CC" != "1" ]; then
    "$FID" run "$TMP/wo.fd" > "$TMP/wo.run" 2>&1
    run_rs=$?
    if "$FID" ccompile --no-cache "$TMP/wo.fd" -o "$TMP/wo.exe" > "$TMP/wo.cc" 2>&1 \
        && "$TMP/wo.exe" > "$TMP/wo.out" 2>&1 && [ $? -eq $run_rs ] \
        && cmp -s "$TMP/wo.run" "$TMP/wo.out"; then
        ok "behavior: the C build prints what fid run prints"
    else
        bad "behavior: the C build differs from fid run"
        diff "$TMP/wo.run" "$TMP/wo.out" 2>/dev/null | head -5 | sed 's/^/     /'
    fi
fi

# FID_C_WO_GLOBALS=0: the documented kill switch keeps every write-only global
if dump_c wo0 FID_C_WO_GLOBALS=0; then
    expect_gdef yes "$TMP/wo0.c" g_wo_const "FID_C_WO_GLOBALS=0"
    expect_gdef yes "$TMP/wo0.c" g_wo_float "FID_C_WO_GLOBALS=0"
    expect_gdef yes "$TMP/wo0.c" g_wo_bool "FID_C_WO_GLOBALS=0"
else
    bad "FID_C_WO_GLOBALS=0: no C to check"
fi

# FID_C_REGISTER_ALL=1 and FID_C_PRUNE=0 keep it too
if dump_c ra FID_C_REGISTER_ALL=1; then
    expect_gdef yes "$TMP/ra.c" g_wo_const "FID_C_REGISTER_ALL=1"
else
    bad "FID_C_REGISTER_ALL=1: no C to check"
fi
if dump_c p0 FID_C_PRUNE=0; then
    expect_gdef yes "$TMP/p0.c" g_wo_const "FID_C_PRUNE=0"
    expect_gdef yes "$TMP/p0.c" g_wo_bool "FID_C_PRUNE=0"
else
    bad "FID_C_PRUNE=0: no C to check"
fi

echo "om106-write-only-globals-check: $fails failed"
exit $fails

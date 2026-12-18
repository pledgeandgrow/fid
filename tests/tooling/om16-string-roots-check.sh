#!/usr/bin/env bash
# OM16: spawn-by-name analysis is explicit. A string constant roots the
# function of the same name only in a program that can look a function up by
# name: a p_thread_/p_executor_/p_co_/p_spawn/p_task_/p_gt_/p_par/p_async/
# p_dl/p_reflect builtin, fides_call, a name holding spawn/by_name/_named,
# or any indirect call (codegen_c.fd cg_om16_is_lookup, cg_om16_roots_now).
# Names seen before such a lookup wait (cg_om16_pending) and root when one
# appears (cg_om16_late). What this checks:
#   - a constant name roots nothing without a live lookup, and roots its
#     function with one (also when the string is seen before the lookup);
#   - a name built by concatenating constant parts is not provable: it
#     roots nothing (even under FID_C_STR_ROOTS=all) and needs the
#     documented FID_C_REGISTER_ALL=1 fallback, which keeps and registers it;
#   - an external name (an extern "C" function's name held in a string)
#     keeps the extern declaration but roots no Fides function, a name
#     nothing declares roots nothing, and a name built from run-time data
#     selects the same register-all fallback.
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
TMP=${TMPDIR:-/tmp}/fid-om16-$$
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

has_fn() {
    grep -Eq "^static [^;]*$2\\([^;]*\\) \\{" "$1"
}

expect_fn() {
    local want=$1 file=$2 fn=$3 label=$4
    if [ "$want" = yes ]; then
        if has_fn "$file" "$fn"; then ok "$label: $fn is present"; else bad "$label: $fn is missing"; fi
    else
        if has_fn "$file" "$fn"; then bad "$label: $fn is present"; else ok "$label: $fn is absent"; fi
    fi
}

same_output() {
    local f=$1 tag=$2
    shift 2
    if [ "$NO_CC" = "1" ]; then
        return 0
    fi
    "$FID" run "$f" > "$TMP/$tag.run" 2>&1
    local rs=$?
    if ! env "$@" "$FID" ccompile --no-cache "$f" -o "$TMP/$tag.exe" > "$TMP/$tag.cc" 2>&1; then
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

# --- 1. constant name, no lookup by name anywhere: the function is not kept
cat > "$TMP/quiet.fd" <<'FD'
fn zz_om16_quiet() -> i64 {
    return 1;
}

fn main() -> i64 {
    val s: str = "zz_om16_quiet";
    println(s.len());
    return 0;
}
FD
if dump_c quiet "$TMP/quiet.fd"; then
    expect_fn no "$TMP/quiet.c" zz_om16_quiet "constant-no-lookup"
else
    bad "constant-no-lookup: no C to check"
fi
if dump_c quiet-all "$TMP/quiet.fd" FID_C_STR_ROOTS=all; then
    expect_fn yes "$TMP/quiet-all.c" zz_om16_quiet "FID_C_STR_ROOTS=all"
else
    bad "FID_C_STR_ROOTS=all: no C to check"
fi

# --- 2. a constant name with a live lookup: the function is kept and runs
cat > "$TMP/const.fd" <<'FD'
fn zz_om16_const() -> i64 {
    return 12;
}

fn main() -> i64 {
    val exec = p_executor_new();
    var t = p_executor_spawn(exec, "zz_om16_const", 0);
    println(p_executor_block_on(exec, t));
    return 0;
}
FD
if dump_c const "$TMP/const.fd"; then
    expect_fn yes "$TMP/const.c" zz_om16_const "constant-lookup"
else
    bad "constant-lookup: no C to check"
fi
same_output "$TMP/const.fd" constant-lookup

# --- 3. the name is seen before the lookup (waits pending, roots late)
cat > "$TMP/late.fd" <<'FD'
fn zz_om16_late() -> i64 {
    return 5;
}

fn main() -> i64 {
    println("zz_om16_late");
    val exec = p_executor_new();
    var t = p_executor_spawn(exec, "zz_om16_late", 0);
    println(p_executor_block_on(exec, t));
    return 0;
}
FD
if dump_c late "$TMP/late.fd"; then
    expect_fn yes "$TMP/late.c" zz_om16_late "late-string"
else
    bad "late-string: no C to check"
fi
same_output "$TMP/late.fd" late-string

# --- 4. a name built by concatenating constant parts: not provable. The
# documented fallback, FID_C_REGISTER_ALL=1, keeps and registers it; the old
# string rule FID_C_STR_ROOTS=all cannot see it either (it is no ConstStr).
cat > "$TMP/concat.fd" <<'FD'
fn zz_om16_cat() -> i64 {
    return 31;
}

fn main() -> i64 {
    val exec = p_executor_new();
    var t = p_executor_spawn(exec, "zz_om16_c" + "at", 0);
    println(p_executor_block_on(exec, t));
    return 0;
}
FD
if dump_c concat "$TMP/concat.fd"; then
    expect_fn no "$TMP/concat.c" zz_om16_cat "concatenated-parts"
else
    bad "concatenated-parts: no C to check"
fi
if dump_c concat-strall "$TMP/concat.fd" FID_C_STR_ROOTS=all; then
    expect_fn no "$TMP/concat-strall.c" zz_om16_cat "concatenated FID_C_STR_ROOTS=all"
else
    bad "concatenated FID_C_STR_ROOTS=all: no C to check"
fi
if dump_c concat-ra "$TMP/concat.fd" FID_C_REGISTER_ALL=1; then
    expect_fn yes "$TMP/concat-ra.c" zz_om16_cat "concatenated FID_C_REGISTER_ALL=1"
    if grep -q 'p_thread_register("zz_om16_cat"' "$TMP/concat-ra.c"; then
        ok "concatenated FID_C_REGISTER_ALL=1: registered by name"
    else
        bad "concatenated FID_C_REGISTER_ALL=1: no p_thread_register(\"zz_om16_cat\")"
    fi
else
    bad "concatenated FID_C_REGISTER_ALL=1: no C to check"
fi
same_output "$TMP/concat.fd" concatenated-fallback FID_C_REGISTER_ALL=1

# --- 5. external names: a string naming an extern "C" function keeps the
# extern declaration (no Fides function is behind it); an extern nothing
# names is pruned; a spawn of a name nothing declares roots nothing and the
# program still builds and runs.
cat > "$TMP/extern.fd" <<'FD'
extern "C" include "<math.h>" link "m" {
    fn zz_om16_c_sqrt(x: f64) -> f64;
}

extern "C" include "<math.h>" link "m" {
    fn zz_om16_c_unused(x: f64) -> f64;
}

fn main() -> i64 {
    val s: str = "zz_om16_c_sqrt";
    println(s.len());
    return 0;
}
FD
if dump_c extern "$TMP/extern.fd"; then
    if grep -q 'zz_om16_c_sqrt' "$TMP/extern.c"; then
        ok "external-name: the named extern declaration stays in the C"
    else
        bad "external-name: the extern named by a string left the C"
    fi
    if grep -q 'zz_om16_c_unused' "$TMP/extern.c"; then
        bad "external-name: the unmentioned extern stayed in the C"
    else
        ok "external-name: an extern nothing names is pruned"
    fi
else
    bad "external-name: no C to check"
fi

cat > "$TMP/unknown.fd" <<'FD'
fn zz_om16_known() -> i64 {
    return 12;
}

fn main() -> i64 {
    val exec = p_executor_new();
    var t = p_executor_spawn(exec, "zz_om16_known", 0);
    println(p_executor_block_on(exec, t));
    var t2 = p_executor_spawn(exec, "zz_om16_undeclared", 0);
    println(p_executor_block_on(exec, t2));
    return 0;
}
FD
if dump_c unknown "$TMP/unknown.fd"; then
    expect_fn yes "$TMP/unknown.c" zz_om16_known "external-name"
else
    bad "external-name: no C to check"
fi
if [ "$NO_CC" != "1" ]; then
    if "$FID" ccompile --no-cache "$TMP/unknown.fd" -o "$TMP/unknown.exe" > "$TMP/unknown.cc" 2>&1 \
        && "$TMP/unknown.exe" > "$TMP/unknown.out" 2>&1; then
        if grep -q '^12$' "$TMP/unknown.out"; then
            ok "external-name: the spawn of an undeclared name still builds and runs"
        else
            bad "external-name: the known spawn result is wrong"; cat "$TMP/unknown.out"
        fi
    else
        bad "external-name: the undeclared-name program does not build or exits nonzero"
        head -5 "$TMP/unknown.cc" | sed 's/^/     /'
    fi
fi

# --- 6. a name built from run-time data: dynamic external name selects the
# documented fallback (FID_C_REGISTER_ALL=1)
cat > "$TMP/dyn.fd" <<'FD'
fn zz_om16_dyn_7() -> i64 {
    return 55;
}

fn main() -> i64 {
    val name: str = "zz_om16_dyn_" + int_to_str(7);
    val exec = p_executor_new();
    var t = p_executor_spawn(exec, name, 0);
    println(p_executor_block_on(exec, t));
    return 0;
}
FD
if dump_c dyn "$TMP/dyn.fd"; then
    expect_fn no "$TMP/dyn.c" zz_om16_dyn_7 "dynamic-external"
else
    bad "dynamic-external: no C to check"
fi
if dump_c dyn-ra "$TMP/dyn.fd" FID_C_REGISTER_ALL=1; then
    expect_fn yes "$TMP/dyn-ra.c" zz_om16_dyn_7 "dynamic-external FID_C_REGISTER_ALL=1"
    if grep -q 'p_thread_register("zz_om16_dyn_7"' "$TMP/dyn-ra.c"; then
        ok "dynamic-external FID_C_REGISTER_ALL=1: registered by name"
    else
        bad "dynamic-external FID_C_REGISTER_ALL=1: no p_thread_register(\"zz_om16_dyn_7\")"
    fi
else
    bad "dynamic-external FID_C_REGISTER_ALL=1: no C to check"
fi
same_output "$TMP/dyn.fd" dynamic-external-fallback FID_C_REGISTER_ALL=1

echo "om16-string-roots-check: $fails failed"
exit $fails

#!/usr/bin/env bash
# OM115: pruning composes with the opt-in C mid-end. The mid-end
# (FID_C_IROPT=1, dump-c/ccompile --iropt) runs on the lowered module before
# C generation (compiler.fd c_iropt_on), so the C pruning's liveness
# (codegen_c.fd cg_compute_live) is computed from the final mid-end output,
# not merely from the lowered module. What this checks:
#   - pre-mid-end pruning: with FID_C_IROPT=0, a dead function is out of
#     the C and a live helper is in it;
#   - post-mid-end pruning: with FID_C_IROPT=1 the same dead function stays
#     out, and a helper whose only call the mid-end removes (an unused call
#     to a function that ends, never panics and writes nothing) is out too:
#     liveness followed the mid-end, so nothing is optimized away yet still
#     emitted or the reverse; the flag form --iropt agrees;
#   - a real program (hello) keeps its main and its output chain through
#     both modes;
#   - behavior parity: fid run, the plain C build, the --iropt build and
#     the FID_C_IROPT=1 build all print the same thing;
#   - the fallbacks: FID_C_REACH=0, FID_LOWER_ALL=1 and
#     FID_C_REGISTER_ALL=1 (no mid-end, even with FID_C_IROPT=1) keep both
#     functions; FID_C_PRUNE=0 with the mid-end explicitly off keeps the helper.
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
TMP=${TMPDIR:-/tmp}/fid-om115-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

if [ ! -f "$FID" ]; then
    echo "SKIP: no compiler at $FID (set FID=)"
    exit 0
fi

cat > "$TMP/comp.fd" <<'FD'
fn zz_om115_dead() -> i64 {
    return 1;
}

fn zz_om115_quiet(x: i64) -> i64 {
    return x + 1;
}

fn main() -> i64 {
    val unused: i64 = zz_om115_quiet(5);
    println("om115-live");
    return 0;
}
FD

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

has_main() {
    grep -q '^int main(' "$1"
}

# --- 1. pre-mid-end pruning: dead out, live helper in, main in
if dump_c pre "$TMP/comp.fd" FID_C_IROPT=0; then
    expect_fn no "$TMP/pre.c" zz_om115_dead "pre-mid-end"
    expect_fn yes "$TMP/pre.c" zz_om115_quiet "pre-mid-end"
    if has_main "$TMP/pre.c"; then
        ok "pre-mid-end: main is emitted"
    else
        bad "pre-mid-end: main went missing"
    fi
else
    bad "pre-mid-end: no C to check"
fi

# --- 2. post-mid-end pruning (FID_C_IROPT=1): dead stays out, and the
# helper the mid-end stripped is out too; no dangling references
if dump_c post "$TMP/comp.fd" FID_C_IROPT=1; then
    expect_fn no "$TMP/post.c" zz_om115_dead "post-mid-end"
    expect_fn no "$TMP/post.c" zz_om115_quiet "post-mid-end"
    if grep -q 'zz_om115_quiet' "$TMP/post.c"; then
        bad "post-mid-end: a reference to the removed helper is left in the C"
    else
        ok "post-mid-end: no dangling reference to the removed helper"
    fi
    if has_main "$TMP/post.c"; then
        ok "post-mid-end: main is still emitted"
    else
        bad "post-mid-end: main went missing"
    fi
else
    bad "post-mid-end: no C to check"
fi

# --- 3. the flag form of the same mid-end agrees
if "$FID" dump-c --no-cache --iropt "$TMP/comp.fd" > "$TMP/flag.c" 2> "$TMP/flag.err"; then
    expect_fn no "$TMP/flag.c" zz_om115_dead "--iropt"
    expect_fn no "$TMP/flag.c" zz_om115_quiet "--iropt"
else
    bad "--iropt: dump-c failed"; sed 's/^/     /' "$TMP/flag.err" | head -8
fi

# --- 4. hello: main and the print chain survive both modes
if dump_c hello-pre tests/bootstrap/hello.fd; then
    if dump_c hello-post tests/bootstrap/hello.fd FID_C_IROPT=1; then
        if has_main "$TMP/hello-pre.c" && has_main "$TMP/hello-post.c"; then
            ok "hello: main is in the C in both modes"
        else
            bad "hello: main missing in one of the two modes"
        fi
        if grep -q 'Hello, Fides!' "$TMP/hello-pre.c" && grep -q 'Hello, Fides!' "$TMP/hello-post.c"; then
            ok "hello: the print chain survives both modes"
        else
            bad "hello: the hello string lost its emitter in one mode"
        fi
    else
        bad "hello-post: no C to check"
    fi
else
    bad "hello-pre: no C to check"
fi

# --- 5. behavior parity: fid run, plain, --iropt and FID_C_IROPT=1 builds
if [ "$NO_CC" != "1" ]; then
    "$FID" run "$TMP/comp.fd" > "$TMP/comp.run" 2>&1
    run_rs=$?
    if ! "$FID" ccompile --no-cache "$TMP/comp.fd" -o "$TMP/comp-pre.exe" > "$TMP/comp-pre.cc" 2>&1; then
        bad "behavior: the plain ccompile failed"; head -5 "$TMP/comp-pre.cc" | sed 's/^/     /'
    elif ! "$FID" ccompile --no-cache --iropt "$TMP/comp.fd" -o "$TMP/comp-flag.exe" > "$TMP/comp-flag.cc" 2>&1; then
        bad "behavior: the --iropt ccompile failed"; head -5 "$TMP/comp-flag.cc" | sed 's/^/     /'
    elif ! env FID_C_IROPT=1 "$FID" ccompile --no-cache "$TMP/comp.fd" -o "$TMP/comp-mid.exe" > "$TMP/comp-mid.cc" 2>&1; then
        bad "behavior: the FID_C_IROPT=1 ccompile failed"; head -5 "$TMP/comp-mid.cc" | sed 's/^/     /'
    else
        "$TMP/comp-pre.exe" > "$TMP/comp-pre.out" 2>&1; pre_rs=$?
        "$TMP/comp-flag.exe" > "$TMP/comp-flag.out" 2>&1; flag_rs=$?
        "$TMP/comp-mid.exe" > "$TMP/comp-mid.out" 2>&1; mid_rs=$?
        if [ $pre_rs -eq $run_rs ] && [ $flag_rs -eq $run_rs ] && [ $mid_rs -eq $run_rs ] \
            && cmp -s "$TMP/comp.run" "$TMP/comp-pre.out" \
            && cmp -s "$TMP/comp.run" "$TMP/comp-flag.out" \
            && cmp -s "$TMP/comp.run" "$TMP/comp-mid.out"; then
            ok "behavior: fid run, plain, --iropt and FID_C_IROPT=1 builds all agree"
        else
            bad "behavior: outputs differ (exit $run_rs/$pre_rs/$flag_rs/$mid_rs)"
            diff "$TMP/comp.run" "$TMP/comp-mid.out" 2>/dev/null | head -5 | sed 's/^/     /'
        fi
    fi
fi

# --- 6. fallbacks: no mid-end and no pruning keeps both functions. Request
# the mid-end explicitly as well: the whole-module fallback must take
# precedence instead of letting it remove the functions before C generation.
if dump_c reach0 "$TMP/comp.fd" FID_C_REACH=0 FID_C_IROPT=1; then
    expect_fn yes "$TMP/reach0.c" zz_om115_dead "FID_C_REACH=0"
    expect_fn yes "$TMP/reach0.c" zz_om115_quiet "FID_C_REACH=0"
else
    bad "FID_C_REACH=0: no C to check"
fi
if dump_c lowerall "$TMP/comp.fd" FID_LOWER_ALL=1 FID_C_IROPT=1; then
    expect_fn yes "$TMP/lowerall.c" zz_om115_dead "FID_LOWER_ALL=1"
    expect_fn yes "$TMP/lowerall.c" zz_om115_quiet "FID_LOWER_ALL=1"
else
    bad "FID_LOWER_ALL=1: no C to check"
fi
if dump_c registerall "$TMP/comp.fd" FID_C_REGISTER_ALL=1 FID_C_IROPT=1; then
    expect_fn yes "$TMP/registerall.c" zz_om115_dead "FID_C_REGISTER_ALL=1"
    expect_fn yes "$TMP/registerall.c" zz_om115_quiet "FID_C_REGISTER_ALL=1"
else
    bad "FID_C_REGISTER_ALL=1: no C to check"
fi
if dump_c p0 "$TMP/comp.fd" FID_C_PRUNE=0 FID_C_IROPT=0; then
    expect_fn yes "$TMP/p0.c" zz_om115_quiet "FID_C_PRUNE=0"
else
    bad "FID_C_PRUNE=0: no C to check"
fi

echo "om115-c-iropt-prune-check: $fails failed"
exit $fails

#!/usr/bin/env bash
# om9-dynamic-reach-check.sh — optimisation-roadmap OM9 (and OM16's tests):
# each way a function is reached other than by a direct call survives the
# C path's pruning, and a name nothing can look up does not keep a function.
#
# For each mechanism a positive case: `fid explain --reach <fn>` says the
# function is in the C, and where a C compiler is at hand the program built
# with `fid ccompile` prints what `fid run` prints. And the negative cases:
# a dead function named by nothing, or only by a string in a program that
# looks nothing up by name, is not in the C. The documented whole-program
# escape hatch, FID_C_REGISTER_ALL=1, keeps every function.
#
# Mechanisms: executor spawn by name (a constant name), a function
# reference, a dyn trait call, a C callback (qsort), an @export, an
# @interrupt handler, a global's initializer, a string with a live lookup
# (OM16), and a name built at run time (needs the escape hatch).
#
#   FID=<compiler>   default release/fid.exe
#   CC=<c compiler>  default zig cc; NO_CC=1 skips the ccompile runs
#   TARGET=<target>  optional ccompile --target (for example x86_64-linux)
#   X=<suffix>       executable suffix; defaults from TARGET (.exe for Windows)
# Exit status: the number of failed checks.
set -u
cd "$(dirname "$0")/../.."
FID=${FID:-release/fid.exe}
export CC=${CC:-zig cc}
TARGET=${TARGET:-}
target_flags=()
if [ -n "$TARGET" ]; then
    target_flags=(--target "$TARGET")
fi
if [ -z "${X+x}" ]; then
    case "$TARGET" in
        ""|*windows*) X=.exe ;;
        *) X="" ;;
    esac
fi
run_exe() {
    if [ "$TARGET" = "x86_64-linux" ] && command -v cygpath > /dev/null 2>&1 \
            && [ "$(wsl.exe -e sh -c 'echo wsl-ok' 2>/dev/null | tr -d '\r\0')" = wsl-ok ]; then
        local p
        p=$(cygpath -m "$1")
        wsl.exe -e bash -c 'p=$(wslpath -a "$1"); cd "$(dirname "$p")"; exec "./$(basename "$p")"' _ "$p"
    else
        "$1"
    fi
}
# A native fid interprets tasks eagerly and otherwise emits a diagnostic note
# into stderr; it is not part of either program's observable output.
export FID_ITASK_QUIET=1
NO_CC=${NO_CC:-0}
TMP=${TMPDIR:-/tmp}/fid-om9-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

if [ ! -f "$FID" ]; then
    echo "SKIP: no compiler at $FID (set FID=)"
    exit 0
fi

# in_c <file> <function>: `fid explain --reach` says it is in the C
in_c() {
    "$FID" explain "$1" --reach "$2" > "$TMP/reach.out" 2>&1
    grep -q "^$2: in the C" "$TMP/reach.out"
}
not_in_c() {
    "$FID" explain "$1" --reach "$2" > "$TMP/reach.out" 2>&1
    grep -q "^$2: not in the C" "$TMP/reach.out" || grep -q "^no function \`$2\`" "$TMP/reach.out"
}

# same_output <file>: ccompile's program prints what `fid run` prints
same_output() {
    local f=$1 tag=$2
    if [ "$NO_CC" = "1" ]; then
        return 0
    fi
    "$FID" run "$f" > "$TMP/$tag.run" 2>&1
    local rs=$?
    if ! "$FID" ccompile "$f" ${target_flags[@]+"${target_flags[@]}"} -o "$TMP/$tag$X" > "$TMP/$tag.cc" 2>&1; then
        bad "$tag: ccompile failed (pruned)"; head -5 "$TMP/$tag.cc"
        return 1
    fi
    run_exe "$TMP/$tag$X" > "$TMP/$tag.out" 2>&1
    local cs=$?
    if [ $rs -ne $cs ] || ! cmp -s "$TMP/$tag.run" "$TMP/$tag.out"; then
        bad "$tag: the pruned C build differs from fid run (exit $cs vs $rs)"
        diff "$TMP/$tag.run" "$TMP/$tag.out" | head -5
        return 1
    fi
    ok "$tag: the pruned C build prints what fid run prints"
}

check_in() {
    local f=$1 fn=$2 tag=$3
    if in_c "$f" "$fn"; then
        ok "$tag: $fn is in the C ($(grep -m1 'is a root\|<-' "$TMP/reach.out" | sed 's/^ *//'))"
    else
        bad "$tag: $fn is not in the C"; head -3 "$TMP/reach.out"
    fi
}

# --- 1. executor spawn by a constant name
cat > "$TMP/spawn.fd" <<'FD'
fn zz_om9_worker(x: i64) -> i64 {
    return x * 2;
}

fn main() -> i64 {
    val exec = p_executor_new();
    var t = p_executor_spawn(exec, "zz_om9_worker", 1, 21);
    println(p_executor_block_on(exec, t));
    return 0;
}
FD
check_in "$TMP/spawn.fd" zz_om9_worker spawn-by-name
same_output "$TMP/spawn.fd" spawn-by-name

# --- 2. a function reference
cat > "$TMP/fref.fd" <<'FD'
fn zz_om9_twice(x: i64) -> i64 {
    return x + x;
}

fn apply(f: fn(i64) -> i64, x: i64) -> i64 {
    return f(x);
}

fn main() -> i64 {
    println(apply(zz_om9_twice, 21));
    return 0;
}
FD
check_in "$TMP/fref.fd" zz_om9_twice fn-reference
same_output "$TMP/fref.fd" fn-reference

# --- 3. a dyn trait call
cat > "$TMP/dyn.fd" <<'FD'
cap ZzShape {
    fn area(self) -> i64;
}

struct ZzSquare {
    side: i64,
}

impl ZzShape for ZzSquare {
    pub fn area(self: ZzSquare) -> i64 {
        return self.side * self.side;
    }
}

fn total(s: dyn ZzShape) -> i64 {
    return s.area();
}

fn main() -> i64 {
    val q = ZzSquare { side: 7 };
    println(total(q as dyn ZzShape));
    return 0;
}
FD
"$FID" explain "$TMP/dyn.fd" --reach-all > "$TMP/dyn.all" 2>&1
if grep -q "ZzSquare.*area\|area.*ZzSquare" "$TMP/dyn.all"; then
    ok "dyn-call: the impl's method is in the C ($(grep -m1 'ZzSquare.*area\|area.*ZzSquare' "$TMP/dyn.all" | cut -d'|' -f1,5))"
else
    bad "dyn-call: no ZzSquare area method in the C"; head -5 "$TMP/dyn.all"
fi
same_output "$TMP/dyn.fd" dyn-call

# A trait, implementation, constructor and dyn caller all live in an imported
# module. The main program has no concrete method call that could root the
# implementation accidentally.
mkdir -p "$TMP/dynlib"
cat > "$TMP/dynlib/shape.fd" <<'FD'
module shape;

pub cap Shape {
    fn area(self) -> i64;
}

pub struct Square {
    side: i64,
}

impl Shape for Square {
    pub fn area(self: Square) -> i64 {
        return self.side * self.side;
    }
}

pub fn make() -> dyn Shape {
    return Square { side: 8 } as dyn Shape;
}

pub fn measure(s: dyn Shape) -> i64 {
    return s.area();
}
FD
cat > "$TMP/dynlib/main.fd" <<'FD'
use shape;

fn main() -> i64 {
    println(shape::measure(shape::make()));
    return 0;
}
FD
"$FID" explain "$TMP/dynlib/main.fd" --reach-all > "$TMP/dynlib.all" 2>&1
if grep -q "Square.*area\|area.*Square" "$TMP/dynlib.all"; then
    ok "library-dyn-call: the imported impl's method is in the C"
else
    bad "library-dyn-call: no imported Square area method in the C"; head -5 "$TMP/dynlib.all"
fi
same_output "$TMP/dynlib/main.fd" library-dyn-call

# --- 4. a C callback (qsort): the suite's own test
check_in tests/bootstrap/test_c_callback.fd descending c-callback
check_in tests/bootstrap/test_c_callback.fd ascending c-callback
same_output tests/bootstrap/test_c_callback.fd c-callback

# --- 5. an @export nothing in the program calls
cat > "$TMP/export.fd" <<'FD'
@export
fn zz_om9_exported(a: i64) -> i64 {
    return a + 1;
}

fn main() -> i64 {
    println("om9 export");
    return 0;
}
FD
check_in "$TMP/export.fd" zz_om9_exported export

# --- 6. an @interrupt handler nothing calls
cat > "$TMP/irq.fd" <<'FD'
var g_zz_ticks: i64 = 0;

@interrupt(3) fn zz_om9_on_int3() {
    g_zz_ticks = g_zz_ticks + 1;
}

fn main() -> i64 {
    println(g_zz_ticks);
    return 0;
}
FD
check_in "$TMP/irq.fd" zz_om9_on_int3 interrupt

# --- 7. a global's initializer. The seed recurses, so the mid-end cannot
# inline it into the initializer and the function has to be kept by name.
# A small straight-line seed it does inline (the function then disappears
# and the program still prints the right value): the second case asks
# only for that output.
cat > "$TMP/ginit.fd" <<'FD'
fn zz_om9_seed(n: i64) -> i64 {
    if n > 0 {
        return zz_om9_seed(n - 1);
    }
    return 41;
}

var g_zz_seed: i64 = zz_om9_seed(3);

fn main() -> i64 {
    println(g_zz_seed + 1);
    return 0;
}
FD
check_in "$TMP/ginit.fd" zz_om9_seed global-init
same_output "$TMP/ginit.fd" global-init

cat > "$TMP/ginit-small.fd" <<'FD'
fn zz_om9_small() -> i64 {
    return 41;
}

var g_zz_small: i64 = zz_om9_small();

fn main() -> i64 {
    println(g_zz_small + 1);
    return 0;
}
FD
same_output "$TMP/ginit-small.fd" global-init-small

# --- 8. negative: a dead function, and one named only by a string in a
# program that looks nothing up by name (OM16)
cat > "$TMP/dead.fd" <<'FD'
fn zz_om9_dead() -> i64 {
    return 1;
}

fn zz_om9_named() -> i64 {
    return 2;
}

fn main() -> i64 {
    val s: str = "zz_om9_named";
    println(s);
    return 0;
}
FD
if not_in_c "$TMP/dead.fd" zz_om9_dead; then
    ok "negative: a dead function is not in the C"
else
    bad "negative: a dead function is in the C"; head -3 "$TMP/reach.out"
fi
if not_in_c "$TMP/dead.fd" zz_om9_named; then
    ok "negative (OM16): a string with no lookup by name keeps nothing"
else
    bad "negative (OM16): the string zz_om9_named kept its function"; head -3 "$TMP/reach.out"
fi
same_output "$TMP/dead.fd" negative
# the old rule, FID_C_STR_ROOTS=all, keeps it
if FID_C_STR_ROOTS=all "$FID" explain "$TMP/dead.fd" --reach zz_om9_named 2>&1 | grep -q "^zz_om9_named: in the C"; then
    ok "FID_C_STR_ROOTS=all: the string keeps its function, as before OM16"
else
    bad "FID_C_STR_ROOTS=all does not keep the string-named function"
fi

# --- 9. a string with a live lookup: rooted though seen before the lookup
cat > "$TMP/late.fd" <<'FD'
fn zz_om9_late() -> i64 {
    return 5;
}

fn main() -> i64 {
    val name: str = "zz_om9_late";
    val exec = p_executor_new();
    var t = p_executor_spawn(exec, name, 0);
    println(p_executor_block_on(exec, t));
    return 0;
}
FD
check_in "$TMP/late.fd" zz_om9_late string-lookup
same_output "$TMP/late.fd" string-lookup

# --- 10. a name built at run time: the escape hatch keeps every function
cat > "$TMP/built.fd" <<'FD'
fn zz_om9_built() -> i64 {
    return 9;
}

fn main() -> i64 {
    var parts: Vec<str> = Vec::new();
    parts.push("zz_om9_");
    parts.push("built");
    val name: str = parts.get(0) + parts.get(1);
    val exec = p_executor_new();
    var t = p_executor_spawn(exec, name, 0);
    println(p_executor_block_on(exec, t));
    return 0;
}
FD
if FID_C_REGISTER_ALL=1 "$FID" explain "$TMP/built.fd" --reach zz_om9_built 2>&1 | grep -q "^zz_om9_built: in the C"; then
    ok "escape hatch: FID_C_REGISTER_ALL=1 keeps a function whose name is built at run time"
else
    bad "escape hatch: FID_C_REGISTER_ALL=1 does not keep zz_om9_built"
fi
if [ "$NO_CC" != "1" ]; then
    "$FID" run "$TMP/built.fd" > "$TMP/built.run" 2>&1
    if FID_C_REGISTER_ALL=1 "$FID" ccompile "$TMP/built.fd" ${target_flags[@]+"${target_flags[@]}"} -o "$TMP/built$X" > "$TMP/built.cc" 2>&1 \
        && run_exe "$TMP/built$X" > "$TMP/built.out" 2>&1 && cmp -s "$TMP/built.run" "$TMP/built.out"; then
        ok "escape hatch: the register-all C build prints what fid run prints"
    else
        bad "escape hatch: the register-all C build differs from fid run"
        if [ -s "$TMP/built.cc" ]; then head -5 "$TMP/built.cc"; fi
        if [ -f "$TMP/built.out" ]; then diff "$TMP/built.run" "$TMP/built.out" | head -5; fi
    fi
fi

echo "om9-dynamic-reach-check: $fails failed"
exit $fails

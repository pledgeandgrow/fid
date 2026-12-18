#!/usr/bin/env bash
# OM31: a dead definition is absent from the executable. A program with a
# live function and a dead one (never called, not exported, no string names
# it, no spawn/lookup builtin anywhere: no OM16 root) is built with
# `fid ccompile` into a temp folder, and a symbol reader proves
#   - the dead function's symbol absent from the executable and the live
#     one present (default mode), and
#   - both present under FID_C_REGISTER_ALL=1, the forced dynamic-
#     registration mode that keeps every function.
# The generated C is asserted on too (definition absent / present; the C
# names the functions as the Fides ones name them, `fid dump-c` shows it).
# Symbol readers on this machine: llvm-nm and llvm-readobj --symbols (LLVM
# 21). One catch: a symbol table only exists to read. The Windows PE zig cc
# links carries none (lld-link writes none, also under -g) and GNU ld for a
# PE drops local symbols, so the executable the symbols are read from is
# the static-musl ELF of the same program (`fid ccompile --target
# x86_64-linux`, which needs zig cc); the same C, the same pruning.
#   FID=<compiler>   default release/fid.exe
#   CC=<c compiler>  default zig cc (native build); the ELF build uses zig cc
# The omission has two layers: lowering lowers what main reaches (reach.fd;
# FID_LOWER_ALL=1, or FID_C_REACH=0 on the C path, lowers everything again)
# and the C generator's live set (FID_C_PRUNE=0, FID_C_REGISTER_ALL=1
# keep the runtime's). With FID_LOWER_ALL=1 the dead function is back in
# the C and its symbol in the executable, and this check fails on it.
# Exit status: the number of failed checks.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID=${FID:-release/fid.exe}
case "$FID" in /*|?:*) ;; *) FID="$(pwd)/$FID" ;; esac
export CC=${CC:-zig cc}
TMP=${TMPDIR:-/tmp}/fid-om31-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }
skip() { echo "skip $1"; }

if [ ! -f "$FID" ]; then
    echo "SKIP: no compiler at $FID (set FID=)"
    exit 0
fi

# The live function is recursive, so the C compiler cannot inline it away
# and its symbol survives at -O2; the dead one has a real body (a print) so
# keeping it is a measurable choice, not an empty stub.
cat > "$TMP/dead.fd" <<'FD'
fn zz_om31_live_sum(n: i64) -> i64 {
    if n <= 0 {
        return 0;
    }
    return n + zz_om31_live_sum(n - 1);
}

fn zz_om31_dead_fn() -> i64 {
    println("zz_om31 dead body");
    return 1000;
}

fn main() -> i64 {
    println(zz_om31_live_sum(10));
    return 0;
}
FD

has_def() { grep -Eq "^static [^;]*$2\\([^;]*\\) \\{" "$1"; }

# --- the generated C itself: the dead definition is not written
# (the source file comes before the flags: the released compiler takes the
# first argument after the subcommand as the source)
if "$FID" dump-c "$TMP/dead.fd" --no-cache > "$TMP/dead.c" 2> "$TMP/dead.err"; then
    if has_def "$TMP/dead.c" zz_om31_live_sum && ! grep -q 'zz_om31_dead_fn' "$TMP/dead.c"; then
        ok "om31 the C defines the live function and never names the dead one"
    else
        bad "om31 the C lost the live function or kept the dead one"
    fi
else
    bad "om31 dump-c failed"; sed 's/^/     /' "$TMP/dead.err" | head -5
fi

# --- FID_C_REGISTER_ALL=1: the C keeps and registers the dead function
if FID_C_REGISTER_ALL=1 "$FID" dump-c "$TMP/dead.fd" --no-cache > "$TMP/regall.c" 2> "$TMP/regall.err"; then
    if has_def "$TMP/regall.c" zz_om31_dead_fn && grep -q 'p_thread_register("zz_om31_dead_fn"' "$TMP/regall.c"; then
        ok "om31 FID_C_REGISTER_ALL=1 keeps and registers the dead function in the C"
    else
        bad "om31 FID_C_REGISTER_ALL=1 lost or did not register the dead function"
    fi
else
    bad "om31 dump-c FID_C_REGISTER_ALL=1 failed"; sed 's/^/     /' "$TMP/regall.err" | head -5
fi

# --- the symbol test on the executable (static-musl ELF: see header)
READER=""
syms_of() {
    if [ -n "$READER" ]; then "$READER" "$@" 2> /dev/null; fi
}
if command -v llvm-nm > /dev/null 2>&1; then
    READER="llvm-nm"
elif command -v llvm-readobj > /dev/null 2>&1; then
    READER="llvm-readobj --symbols"
    syms_of() { "$READER" "$@" 2> /dev/null | grep 'Name: ' | sed 's/.*Name: //'; }
fi
if command -v zig > /dev/null 2>&1 && [ -n "$READER" ]; then
    if CC="zig cc" "$FID" ccompile "$TMP/dead.fd" --no-cache --target x86_64-linux -o "$TMP/dead.elf" > "$TMP/elf.log" 2>&1; then
        syms=$(syms_of "$TMP/dead.elf")
        if echo "$syms" | grep -q 'zz_om31_live_sum' && ! echo "$syms" | grep -q 'zz_om31_dead_fn'; then
            ok "om31 the executable's symbols: live present, dead absent ($READER)"
        else
            bad "om31 the executable's symbols are wrong ($READER): $(echo "$syms" | grep -c 'zz_om31') matches"
        fi
    else
        bad "om31 the ELF build failed"; head -5 "$TMP/elf.log" | sed 's/^/     /'
    fi
    if FID_C_REGISTER_ALL=1 CC="zig cc" "$FID" ccompile "$TMP/dead.fd" --no-cache --target x86_64-linux -o "$TMP/regall.elf" > "$TMP/ra.log" 2>&1; then
        syms=$(syms_of "$TMP/regall.elf")
        if echo "$syms" | grep -q 'zz_om31_live_sum' && echo "$syms" | grep -q 'zz_om31_dead_fn'; then
            ok "om31 FID_C_REGISTER_ALL=1: both symbols in the executable ($READER)"
        else
            bad "om31 FID_C_REGISTER_ALL=1 symbols wrong ($READER): $(echo "$syms" | grep -c 'zz_om31') matches"
        fi
    else
        bad "om31 the FID_C_REGISTER_ALL=1 ELF build failed"; head -5 "$TMP/ra.log" | sed 's/^/     /'
    fi
else
    if [ -z "$READER" ]; then
        skip "om31 symbol test (no llvm-nm or llvm-readobj on PATH)"
    else
        skip "om31 symbol test (no zig for the static-musl ELF build)"
    fi
fi

echo "om31-dead-symbol-check: $fails failed"
exit $fails

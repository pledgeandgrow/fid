#!/usr/bin/env bash
# CN19 (cons-roadmap): a compiler run is deterministic. Runs `fid dump-c`
# and `fid emit` twice on the compiler itself (unless FAST=1) and on a set
# of suite programs, and compares the bytes.
#
#   FID=release/fid.exe bash scripts/determinism-check.sh
#   FAST=1  skips the compiler's own dumps (the slow legs)
#
# Exits 0 when every artifact is byte-identical across the two runs and
# prints the SHA-256 of the compiler's own C as the entry's recorded hash.

set -u
FID="${FID:-release/fid.exe}"
OUT="${OUT:-$(mktemp -d)}"
mkdir -p "$OUT"
fail=0

check() {
    # check <label> <cmd...>: run twice, compare bytes
    local label="$1"; shift
    "$@" -o "$OUT/a.bin" > "$OUT/a.log" 2>&1
    local ra=$?
    "$@" -o "$OUT/b.bin" > "$OUT/b.log" 2>&1
    local rb=$?
    if [ $ra -ne 0 ] || [ $rb -ne 0 ]; then
        echo "FAIL $label: exit $ra/$rb (build itself failed)"
        fail=1
        return
    fi
    if cmp -s "$OUT/a.bin" "$OUT/b.bin"; then
        echo "ok   $label"
    else
        echo "FAIL $label: outputs differ"
        sha256sum "$OUT/a.bin" "$OUT/b.bin" | sed 's/^/     /'
        fail=1
    fi
}

# A fixed spread of suite programs covering the front ends each backend
# exercises (strings, floats, generics, IO, collections).
TESTS="hello arithmetic strings test_hashmap test_str test_option test_regex test_json test_env_var_unset test_file test_fs test_time test_closure test_struct_eq test_vec_builtins test_generics test_enum_simple test_result_context test_counted_loop test_vec_loop"

for t in $TESTS; do
    f="tests/bootstrap/$t.fd"
    [ -f "$f" ] || { echo "skip $t (no file)"; continue; }
    check "$t emit" "$FID" emit "$f"
done

if [ "${FAST:-0}" != 1 ]; then
    "$FID" dump-c compiler/main.fd > "$OUT/c1.c" 2>"$OUT/c1.log"
    r1=$?
    "$FID" dump-c compiler/main.fd > "$OUT/c2.c" 2>"$OUT/c2.log"
    r2=$?
    if [ $r1 -ne 0 ] || [ $r2 -ne 0 ]; then
        echo "FAIL compiler dump-c: exit $r1/$r2"
        fail=1
    elif cmp -s "$OUT/c1.c" "$OUT/c2.c"; then
        echo "ok   compiler/main.fd dump-c"
        sha256sum "$OUT/c1.c" | sed 's/^/   c-hash: /'
    else
        echo "FAIL compiler/main.fd dump-c: outputs differ"
        fail=1
    fi
    check "compiler/main.fd emit" "$FID" emit compiler/main.fd
fi

if [ $fail -eq 0 ]; then
    echo "determinism-check: all outputs byte-identical ($OUT)"
else
    echo "determinism-check: FAILURES ($OUT)"
fi
exit $fail

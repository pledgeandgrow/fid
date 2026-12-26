#!/bin/bash
# quick-check.sh [FID]: `fid emit --quick` links the precompiled standard
# library (compiler/prelib.fd) and makes a program that prints and exits as a
# full build's does. Also: a damaged library file is made again, a program
# that replaces a library function gets its own, and options the library was
# not compiled for build in full.
#   PROGS="a.fd b.fd" JOBS=4 bash tests/tooling/quick-check.sh fid.exe
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-release/fid.exe}"
JOBS="${JOBS:-4}"
W="$(cygpath -m "$(mktemp -d)" 2>/dev/null || mktemp -d)"
trap 'rm -rf "$W"' EXIT
T=tests/bootstrap
PROGS="${PROGS:-$T/hello.fd $T/test_hpack.fd $T/test_std_acme.fd $T/test_tg21_vec_f32_compact.fd $T/test_shared_str_threads.fd $T/test_bg184_dyn_struct_result.fd $T/test_bg144_trait_method_collision.fd $T/test_vec_builtins.fd}"
export FID W FID_PRELIB="$W/lib.bin"

one() {
    p="$1"; n="$(basename "$p" .fd)"; d="$W/$n"; mkdir -p "$d"
    for m in full quick; do
        f=; [ $m = quick ] && f=--quick
        if ! "$FID" emit "$p" $f --no-cache -o "$d/$m.exe" > "$d/$m.log" 2>&1; then
            echo "FAIL $n: $m did not build: $(grep -a -m1 -i error "$d/$m.log")"; return
        fi
        "$d/$m.exe" < /dev/null > "$d/$m.out" 2> /dev/null; echo "exit $?" >> "$d/$m.out"
    done
    if grep -aqE 'a full build|building again in full' "$d/quick.log"; then
        echo "FAIL $n: --quick built in full: $(grep -aE -m1 'full build|in full' "$d/quick.log")"; return
    fi
    cmp -s "$d/full.out" "$d/quick.out" || { echo "FAIL $n: --quick made a program with other output"; return; }
    echo "ok $n"
}
export -f one

extra() {
    H=$T/hello.fd
    # a damaged file is found out and made again
    cp "$FID_PRELIB" "$W/good.bin"
    printf 'XXXX' | dd of="$FID_PRELIB" bs=1 seek=200000 conv=notrunc 2> /dev/null
    "$FID" emit $H --quick --no-cache -o "$W/dmg.exe" > "$W/dmg.log" 2>&1
    if grep -aq 'compiling the standard library' "$W/dmg.log" && cmp -s "$FID_PRELIB" "$W/good.bin"; then
        echo "ok damaged file"
    else
        echo "FAIL damaged file: not made again, or made differently"
    fi
    # the program's own version of a library function wins, in library code too
    printf 'pub fn String_trim(s: str) -> str {\n    return "mine";\n}\nfn main() {\n    println(String_trim("  a  "));\n}\n' > "$W/own.fd"
    "$FID" emit "$W/own.fd" --no-cache -o "$W/own1.exe" > "$W/own1.log" 2>&1; a=$("$W/own1.exe" 2> /dev/null)
    "$FID" emit "$W/own.fd" --quick --no-cache -o "$W/own2.exe" > "$W/own2.log" 2>&1; b=$("$W/own2.exe" 2> /dev/null)
    if [ -n "$a" ] && [ "$a" = "$b" ]; then echo "ok replaced function"; else echo "FAIL replaced function: '$a' in full, '$b' quick"; fi
    for f in --debug --leaks; do
        "$FID" emit $H --quick $f --no-cache -o "$W/f.exe" > "$W/f.log" 2>&1
        if grep -aq 'quick: a full build' "$W/f.log"; then echo "ok $f"; else echo "FAIL $f: did not say it builds in full"; fi
    done
}

# one build first, so that the rest find the file
"$FID" emit $T/hello.fd --quick --no-cache -o "$W/first.exe" > "$W/first.log" 2>&1
{ printf '%s\n' $PROGS | xargs -P "$JOBS" -I{} bash -c 'one {}'; extra; } > "$W/res"
sort "$W/res"
bad=$(grep -c '^FAIL' "$W/res"); good=$(grep -c '^ok' "$W/res")
echo "quick-check: $good ok, $bad failed"
[ "$bad" = 0 ] && [ "$good" -gt 0 ]

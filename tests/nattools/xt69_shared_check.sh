#!/usr/bin/env bash
# XT69 (docs/roadmap/target-roadmap.md): `fid build <file> --shared` writes
# an ELF shared library of the program's exported functions with the
# machine layer (compiler/nat_obj.fd nat_elf_shared, compiler/nat_ir.fd
# ng_shared_roots): no C compiler, no linker.
#   0. tests/nattools/xt69_writer_unit.fd: the writer and the JNI name
#      mangling alone, run in the interpreter.
#   1. tests/nattools/xt69_shared.fd builds for x86_64-linux,
#      aarch64-linux, riscv64-linux, aarch64-android and x86_64-android;
#      each file passes tests/nattools/elf_shared_check.py (ET_DYN without
#      PT_INTERP or entry, the exports found through DT_HASH, the
#      R_*_RELATIVE and GLOB_DAT relocations, DT_SONAME, DT_NEEDED, the
#      section headers; Android: its note and bionic's library names).
#   2. `--export twice` adds a function without `@export` to the symbols.
#      What is refused: --shared without a Linux or Android target, a
#      program that exports nothing, and a name of --export that is no
#      function of the program (the message lists it).
#   3. On x86-64 Linux (or in WSL): tests/nattools/xt69_dlopen.c, built by
#      cc, loads the x86_64 library with dlopen and calls every export;
#      run again with `panic`, the library's panic (a number in its
#      message, the runtime state of pe_lib_init) is on stderr with the
#      trace of the library's frames, and the process ends with status 1.
#   4. With qemu-aarch64 / qemu-riscv64, `zig cc` and that architecture's
#      glibc (see xt69_lib.sh): the same for the aarch64-linux and
#      riscv64-linux libraries.
# Steps 3 and 4 say SKIP when their tools are missing.
# Usage: FID=release/fid.exe bash tests/nattools/xt69_shared_check.sh
set -u
cd "$(dirname "$0")/../.." || exit 1
FID=${FID:-release/fid.exe}
PY=${PY:-python3}
command -v "$PY" >/dev/null 2>&1 || PY=python
. tests/nattools/xt69_lib.sh
T=build/xt69-check.$$
mkdir -p "$T"
fail=0
bad() { echo "FAIL: $*"; fail=1; }
EXPORTS="xt69_add xt69_scale xt69_mix xt69_sum_to xt69_calls xt69_loaded xt69_name xt69_table xt69_labs xt69_cbrt xt69_format xt69_fail"

# panic_check <label> <log>: the run of `xt69_dlopen <lib> panic`
panic_check() {
    sed "s|^|  [panic $1] |" "$2"
    grep -q "^Panic: xt69: bad value 7" "$2" || bad "panic in the library on $1: no message"
    grep -q "fail_at" "$2" || bad "panic in the library on $1: no trace of the library's frames"
    grep -q "^exit=1$" "$2" || bad "panic in the library on $1: exit status is not 1"
    if grep -q "^FAIL" "$2"; then bad "panic in the library on $1: xt69_fail returned"; fi
}

# 0. the writer alone, run in the interpreter on a made-up image
"$FID" run tests/nattools/xt69_writer_unit.fd "$T/unit.so" 2>/dev/null | tr -d '\r' >"$T/unit.log"
if [ "$(cat "$T/unit.log")" = "Java_org_fides_Na_1tive_gr_000f6_000dfe
Java_a_b_C_f_3_2x_0d834_0dd1e
125371814
71152" ] && "$PY" tests/nattools/elf_shared_check.py "$T/unit.so" unit_a Java_org_fides_Na_1tive_gr_000f6_000dfe --soname libunit.so --needed libc.so --needed libm.so --note Android >"$T/unit.chk" 2>&1; then
    echo "  [writer unit] $(sed -n 4p "$T/unit.chk" | sed 's/^ *//')"
else
    cat "$T/unit.log"
    [ -f "$T/unit.chk" ] && cat "$T/unit.chk"
    bad "xt69_writer_unit"
fi

for target in x86_64-linux aarch64-linux riscv64-linux aarch64-android x86_64-android; do
    out="$T/$target/libxt69.so"
    mkdir -p "$T/$target"
    if ! "$FID" build tests/nattools/xt69_shared.fd --shared --target "$target" -o "$out" >"$T/$target.log" 2>&1; then
        tail -5 "$T/$target.log"
        bad "build --shared --target $target"
        continue
    fi
    libc=libc.so.6
    libm=libm.so.6
    extra=""
    case "$target" in
        *android*) libc=libc.so; libm=libm.so; extra="--note Android" ;;
    esac
    # shellcheck disable=SC2086
    "$PY" tests/nattools/elf_shared_check.py "$out" $EXPORTS '!twice' '!fail_at' '!main' --soname libxt69.so --needed "$libc" --needed "$libm" $extra >"$T/$target.chk" 2>&1 || bad "elf_shared_check $target"
    sed "s|^|  [$target] |" "$T/$target.chk"
done

# 2. --export: a function without @export; a name that is no function
if "$FID" build tests/nattools/xt69_shared.fd --shared --target x86_64-linux --export twice,xt69_add -o "$T/libexp.so" >"$T/exp.log" 2>&1 \
    && "$PY" tests/nattools/elf_shared_check.py "$T/libexp.so" twice xt69_add '!square' --soname libexp.so >"$T/exp.chk" 2>&1; then
    echo "  [--export twice] $(grep -c . "$T/exp.chk") lines of checks, twice is a symbol"
else
    tail -5 "$T/exp.log"
    [ -f "$T/exp.chk" ] && cat "$T/exp.chk"
    bad "--export twice"
fi
if "$FID" build tests/nattools/xt69_shared.fd --shared --target x86_64-linux --export twice,xt69_nope,sqare -o "$T/libbad.so" >"$T/badexp.log" 2>&1; then
    bad "--export with a name that is no function was accepted"
fi
grep -q -- "--export names no function of the program: \`xt69_nope\`, \`sqare\`" "$T/badexp.log" || { tail -3 "$T/badexp.log"; bad "--export xt69_nope: no message that lists the names"; }
[ -f "$T/libbad.so" ] && bad "--export with a name that is no function wrote a library"

# refused
if "$FID" build tests/nattools/xt69_shared.fd --shared -o "$T/nolinux.so" >"$T/nolinux.log" 2>&1; then
    bad "--shared without a Linux target was accepted"
fi
grep -q "Linux or Android --target" "$T/nolinux.log" || bad "--shared without a target: no message"
if "$FID" build tests/bootstrap/hello.fd --shared --target x86_64-linux -o "$T/noexp.so" >"$T/noexp.log" 2>&1; then
    bad "a program without exports built as a library"
fi
grep -q "exports no function" "$T/noexp.log" || bad "no exports: no message"

# 3. dlopen on x86-64
if [ -f "$T/x86_64-linux/libxt69.so" ] && linux_x64_ok; then
    cp tests/nattools/xt69_dlopen.c "$T/x86_64-linux/"
    linux_x64 "$T/x86_64-linux" "cc -o xt69_dlopen xt69_dlopen.c -ldl -lm && ./xt69_dlopen ./libxt69.so" >"$T/run-x64.log"
    sed 's|^|  [run x86_64] |' "$T/run-x64.log"
    grep -q "^xt69 dlopen: ok" "$T/run-x64.log" || bad "dlopen run on x86_64-linux"
    linux_x64 "$T/x86_64-linux" "./xt69_dlopen ./libxt69.so panic; echo exit=\$?" >"$T/panic-x64.log"
    panic_check x86_64 "$T/panic-x64.log"
else
    echo "SKIP: no x86-64 Linux with a C compiler here (or in WSL): the x86_64 library was not loaded"
fi

# 4. dlopen on AArch64 and RISC-V under qemu
for arch in aarch64 riscv64; do
    [ -f "$T/$arch-linux/libxt69.so" ] || continue
    qemu_run "$arch" "$T/$arch-linux" tests/nattools/xt69_dlopen.c libxt69.so >"$T/run-$arch.log"
    qrc=$?
    if [ "$qrc" -eq 2 ]; then
        echo "SKIP: no qemu-$arch, zig or $arch glibc: the $arch library was not loaded"
        continue
    fi
    sed "s|^|  [run $arch] |" "$T/run-$arch.log"
    grep -q "^xt69 dlopen: ok" "$T/run-$arch.log" || bad "dlopen run on $arch-linux (qemu)"
    qemu_run "$arch" "$T/$arch-linux" tests/nattools/xt69_dlopen.c libxt69.so panic >"$T/panic-$arch.log"
    panic_check "$arch" "$T/panic-$arch.log"
done

if [ "$fail" -eq 0 ]; then
    rm -rf "$T"
    echo "PASS"
    exit 0
fi
echo "FAILED (files left in $T)"
exit 1

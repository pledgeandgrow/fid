#!/usr/bin/env bash
# XT70 (docs/roadmap/target-roadmap.md): JNI entry points and the JNI
# bindings.
#   1. `@jni("pkg.Class")` functions of tests/nattools/xt70_jni.fd are
#      exported from a shared library (XT69) under their
#      Java_<class>_<method> names, mangled as the JNI specification says
#      (`_` as `_1`, a non-ASCII character as `_0xxxx`): checked in the
#      dynamic symbol table of the x86_64-linux, aarch64-linux and
#      aarch64-android libraries (tests/nattools/elf_shared_check.py).
#      An overloaded method (`@jni("pkg.Class", "sum", "II")`: the third
#      argument is its JVM argument signature) has the long name,
#      Java_<class>_<method>__<signature> (`;` as `_2`, `[` as `_3`, `/`
#      as `_`), and the short name `Java_org_fides_Demo_sum` is no symbol.
#      Two functions with one short name and no signature
#      (xt70_jni_clash.fd) are refused; so is, by `fid check`, an `@jni`
#      function without the JNIEnv and object parameters
#      (tests/bootstrap/test_jni_params_fail.fd).
#   2. tests/bootstrap/test_jni_table_spec.fd: stdlib/jni.fd's function
#      table is the specification's, slot by slot; with a JDK here,
#      scripts/jni-table-check.py compares it with that JDK's jni.h.
#   3. On x86-64 Linux (or in WSL), and under qemu-aarch64 when its tools
#      are here: tests/nattools/xt70_jni_harness.c loads the library and
#      calls each entry point as a VM does, with a JNIEnv whose table has
#      the functions the library calls at the specification's slots.
# A run inside a Java VM (System.loadLibrary on Android or a JDK) is not
# part of this check.
# Usage: FID=release/fid.exe bash tests/nattools/xt70_jni_check.sh
set -u
cd "$(dirname "$0")/../.." || exit 1
FID=${FID:-release/fid.exe}
PY=${PY:-python3}
command -v "$PY" >/dev/null 2>&1 || PY=python
. tests/nattools/xt69_lib.sh
T=build/xt70-check.$$
mkdir -p "$T"
fail=0
bad() { echo "FAIL: $*"; fail=1; }
NAMES="Java_org_fides_Demo_add Java_org_fides_Demo_jniVersion Java_org_fides_Demo_greet Java_org_fides_Demo_length Java_org_fides_Demo_under_1score Java_org_fides_Demo_gr_000f6_000dfe Java_org_fides_Demo_sum__ Java_org_fides_Demo_sum__II Java_org_fides_Demo_sum___3ILjava_lang_String_2"

for target in x86_64-linux aarch64-linux riscv64-linux aarch64-android x86_64-android; do
    out="$T/$target/libxt70.so"
    mkdir -p "$T/$target"
    if ! "$FID" build tests/nattools/xt70_jni.fd --shared --target "$target" -o "$out" >"$T/$target.log" 2>&1; then
        tail -5 "$T/$target.log"
        bad "build --shared --target $target"
        continue
    fi
    # the Fides names are not symbols: only the JNI names are
    # shellcheck disable=SC2086
    "$PY" tests/nattools/elf_shared_check.py "$out" $NAMES '!add' '!greet' '!demo_version' '!env_call1' '!Java_org_fides_Demo_sum' '!sum_ints' --soname libxt70.so >"$T/$target.chk" 2>&1 || bad "elf_shared_check $target"
    sed "s|^|  [$target] |" "$T/$target.chk"
done

# what is refused: two functions under one short name; an @jni function
# without the two parameters of a native method (by `fid check`)
if "$FID" build tests/nattools/xt70_jni_clash.fd --shared --target x86_64-linux -o "$T/libclash.so" >"$T/clash.log" 2>&1; then
    bad "two @jni functions with one name built as a library"
fi
if grep -q 'two @jni functions are exported as `Java_org_fides_Demo_add`' "$T/clash.log" && grep -q 'argument signatures' "$T/clash.log"; then
    echo "  [clash] refused: $(grep -o 'two @jni functions are exported as `[A-Za-z_0-9]*`' "$T/clash.log" | head -1)"
else
    tail -3 "$T/clash.log"
    bad "two @jni functions with one name: no message"
fi
if "$FID" check tests/bootstrap/test_jni_params_fail.fd >"$T/params.log" 2>&1; then
    bad "fid check accepted an @jni function with one parameter"
fi
if grep -q "of the two parameters every JNI native method receives" "$T/params.log" && grep -q "Fix: declare them first" "$T/params.log"; then
    echo "  [fid check] refused: $(grep -o "@jni function '[a-z_]*' takes [0-9]*" "$T/params.log" | head -1) parameter(s)"
else
    tail -3 "$T/params.log"
    bad "fid check of test_jni_params_fail.fd: no message"
fi

# 2. the bindings
"$FID" run tests/bootstrap/test_jni_table_spec.fd >"$T/table.log" 2>&1
sed -n '/^\/\/ Expected output:/,/^use /p' tests/bootstrap/test_jni_table_spec.fd | sed -n 's|^// ||p' | sed 1d >"$T/table.want"
if cmp -s "$T/table.log" "$T/table.want"; then
    echo "  test_jni_table_spec: $(head -1 "$T/table.log"), $(sed -n 2p "$T/table.log"), $(sed -n 4p "$T/table.log")"
else
    diff "$T/table.want" "$T/table.log" | head -10
    bad "test_jni_table_spec"
fi
"$PY" scripts/jni-table-check.py --fid "$FID" >"$T/jnih.log" 2>&1 || bad "jni-table-check.py"
sed 's|^|  [jni.h] |' "$T/jnih.log"

# 3. called as a VM calls them
if [ -f "$T/x86_64-linux/libxt70.so" ] && linux_x64_ok; then
    cp tests/nattools/xt70_jni_harness.c "$T/x86_64-linux/"
    linux_x64 "$T/x86_64-linux" "cc -o xt70_jni_harness xt70_jni_harness.c -ldl && ./xt70_jni_harness ./libxt70.so" >"$T/run-x64.log"
    sed 's|^|  [run x86_64] |' "$T/run-x64.log"
    grep -q "^xt70 jni: ok" "$T/run-x64.log" || bad "JNI harness on x86_64-linux"
else
    echo "SKIP: no x86-64 Linux with a C compiler here (or in WSL): the entry points were not called"
fi
for arch in aarch64 riscv64; do
    [ -f "$T/$arch-linux/libxt70.so" ] || continue
    qemu_run "$arch" "$T/$arch-linux" tests/nattools/xt70_jni_harness.c libxt70.so >"$T/run-$arch.log"
    qrc=$?
    if [ "$qrc" -eq 2 ]; then
        echo "SKIP: no qemu-$arch, zig or $arch glibc: the $arch library was not loaded"
        continue
    fi
    sed "s|^|  [run $arch] |" "$T/run-$arch.log"
    grep -q "^xt70 jni: ok" "$T/run-$arch.log" || bad "JNI harness on $arch-linux (qemu)"
done

if [ "$fail" -eq 0 ]; then
    rm -rf "$T"
    echo "PASS"
    exit 0
fi
echo "FAILED (files left in $T)"
exit 1

# XT69/XT70: what xt69_shared_check.sh and xt70_jni_check.sh share: where a
# Linux program can run from here. Sourced, not run.
#   linux_x64 <dir> <command>      run <command> (sh) in <dir> on x86-64
#                                  Linux: natively, or in WSL on Windows
#   linux_x64_ok                   is there such a place, with a C compiler?
#   qemu_sysroot <arch>            that architecture's glibc for qemu -L:
#                                  XT69_SYSROOT, /usr/<arch>-linux-gnu, or
#                                  build/ci-sysroots (cross-test's)
#   qemu_run <arch> <dir> <c> <so> [arg]
#                                  a C harness built by `zig cc` and run
#                                  under qemu-<arch> (aarch64, riscv64);
#                                  with [arg], the harness gets it and a
#                                  last line "exit=<status>" is printed
LX_MODE=none
if [ "$(uname -s)" = "Linux" ] && [ "$(uname -m)" = "x86_64" ]; then
    LX_MODE=native
elif command -v wsl.exe >/dev/null 2>&1 && [ "$(MSYS_NO_PATHCONV=1 wsl.exe -e sh -c 'echo wsl-ok' 2>/dev/null | tr -d '\r')" = "wsl-ok" ]; then
    LX_MODE=wsl
fi

# The path of <dir> as the Linux side sees it
lx_path() {
    if [ "$LX_MODE" = "wsl" ]; then
        MSYS_NO_PATHCONV=1 wsl.exe -e wslpath -a "$(cygpath -m "$1")" | tr -d '\r'
    else
        echo "$1"
    fi
}

linux_x64() {
    if [ "$LX_MODE" = "wsl" ]; then
        MSYS_NO_PATHCONV=1 wsl.exe -e sh -c "cd '$(lx_path "$1")' && $2" 2>&1 | tr -d '\r'
    else
        (cd "$1" && sh -c "$2") 2>&1
    fi
}

linux_x64_ok() {
    [ "$LX_MODE" != "none" ] && [ "$(linux_x64 . 'command -v cc >/dev/null && echo yes')" = "yes" ]
}

# qemu_sysroot <arch> (aarch64, riscv64): that architecture's glibc
qemu_sysroot() {
    for d in "${XT69_SYSROOT:-}" "/usr/$1-linux-gnu" "build/ci-sysroots/root/usr/$1-linux-gnu"; do
        if [ -n "$d" ] && ls "$d"/lib/ld-linux-"$1"*.so.1 >/dev/null 2>&1; then
            (cd "$d" && pwd)
            return 0
        fi
    done
    return 1
}

# qemu_run <arch> <dir> <harness.c> <library>: build the C harness for
# <arch> with `zig cc`, run it on <library> (both in <dir>) under
# qemu-<arch> with that architecture's glibc; prints the run's output
# (with a fifth argument: passed to the harness, and "exit=<status>" last).
# Status 2 (and nothing printed): the tools are not here; 1: zig failed.
qemu_run() {
    qr_sys=$(qemu_sysroot "$1" || true)
    if [ -z "$qr_sys" ] || ! command -v zig >/dev/null 2>&1 || [ "$(linux_x64 . "command -v qemu-$1 >/dev/null && echo yes")" != "yes" ]; then
        return 2
    fi
    qr_exe=$(basename "$3" .c)
    if ! zig cc -target "$1-linux-gnu" -o "$2/$qr_exe" "$3" -ldl -lm >"$2/zig.log" 2>&1; then
        tail -3 "$2/zig.log"
        return 1
    fi
    if [ -n "${5:-}" ]; then
        linux_x64 "$2" "qemu-$1 -L '$(lx_path "$qr_sys")' ./$qr_exe ./$4 $5; echo exit=\$?"
    else
        linux_x64 "$2" "qemu-$1 -L '$(lx_path "$qr_sys")' ./$qr_exe ./$4"
    fi
}

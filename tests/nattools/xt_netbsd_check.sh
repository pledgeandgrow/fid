#!/usr/bin/env bash
# Target roadmap XT59-XT62: source-only NetBSD integration checks.
# This deliberately does NOT invoke fid: release/fid.exe predates the NetBSD
# target wiring, and these assertions are not parse, type-check, emit or run
# validation. Kernel constants were checked against NetBSD 10 sources; the
# implementation still needs a current compiler and a NetBSD 10 VM.
set -u
cd "$(dirname "$0")/../.." || exit 1
PY=python3
command -v "$PY" >/dev/null 2>&1 || PY=python
"$PY" - <<'PY'
from pathlib import Path
import re
import sys

files = {
    name: Path(path).read_text(encoding="utf-8")
    for name, path in {
        "main": "compiler/main.fd",
        "compiler": "compiler/compiler.fd",
        "obj": "compiler/nat_obj.fd",
        "ir": "compiler/nat_ir.fd",
        "rt": "stdlib/linux_runtime/netbsd.fd",
    }.items()
}
failures = []

def need(name, text, label=None):
    if text not in files[name]:
        failures.append(f"{name}: missing {label or text!r}")

def reject(name, text, label=None):
    if text in files[name]:
        failures.append(f"{name}: unexpected {label or text!r}")

# Driver normalization, target OS routing, runtime selection, cfg and notes.
for token in (
    'first == "netbsd"', 'str_contains(target, "netbsd")',
    'return arch + "-netbsd";',
    'const XT_NETBSD_VERSION: i64 = 1000000000;',
    'g_nat_elf_os_ver = XT_NETBSD_VERSION;',
    'g_native_rt_nbsd = nat_bos == "netbsd";',
):
    need("main", token)
for token in (
    "pub var g_native_rt_nbsd: bool = false;",
    'rt_files.push("netbsd.fd");',
    "pub var g_cfg_now_netbsd: bool = false;",
    'g_cfg_now_netbsd = g_cfg_os == "netbsd";',
):
    need("compiler", token)
for token in (
    'return "NetBSD";', 'return ".note.netbsd.ident";',
    "img_u32(&mut out, 0x586150);", "img_u32(&mut out, 2);",
):
    need("obj", token)
reject("obj", "var pax_flags", "conditional PaX flags miss the invalid-dsplit RWX fallback")

# Both machine-code paths: seven-argument syscall primitive, LWP trampoline,
# variant-I TLS, and the version-2 signal restorer. These are wiring checks,
# not instruction-encoding validation.
for token in (
    "fn ng_nbsd(g: &NatGen) -> bool",
    "ng_gen_primitives_x64_nbsd(g);",
    'ng_prim(g, "nat_nbsd_sc");',
    'ng_win_forward(g, "pe_nbsd_syscall", 3);',
    'ng_win_forward(g, "pe_nb_clone", 1);',
    "x64_li(&mut g.e, 0, 316);",
    "x64_li(&mut g.e, 0, 317);",
    "x64_lea(&mut g.e, 7, 2, 72);",
    "x64_mov(&mut g.e, 7, 15);",
    "a64_mov(&mut g.e, 17, 0);",
    "a64_li(&mut g.e, 17, 317);",
    "a64_add_imm(&mut g.e, 0, 0, 48);",
    "a64_mov(&mut g.e, 0, 28);",
    'ng_mac_forward(g, "pe_nb_clone", 5, 1);',
    'the NetBSD layer of the runtime (stdlib/linux_runtime/netbsd.fd) is not merged',
):
    need("ir", token)

# NetBSD 10 syscall table. Keep this explicit so an accidental reversion to a
# Linux/generic number fails even though the source still has the constant.
expected = {
    "NB_EXIT": 1, "NB_FORK": 2, "NB_READ": 3, "NB_WRITE": 4,
    "NB_CLOSE": 6, "NB_GETPID": 20, "NB_GETUID": 24, "NB_GETEUID": 25,
    "NB_RECVFROM": 29, "NB_ACCEPT": 30, "NB_GETPEERNAME": 31,
    "NB_GETSOCKNAME": 32, "NB_KILL": 37, "NB_GETPPID": 39,
    "NB_GETEGID": 43, "NB_GETGID": 47, "NB_EXECVE": 59,
    "NB_MUNMAP": 73, "NB_MPROTECT": 74, "NB_MADVISE": 75,
    "NB_FCNTL": 92, "NB_CONNECT": 98, "NB_BIND": 104,
    "NB_SETSOCKOPT": 105, "NB_LISTEN": 106, "NB_GETSOCKOPT": 118,
    "NB_SENDTO": 133, "NB_SHUTDOWN": 134, "NB_SOCKETPAIR": 135,
    "NB_GETRLIMIT": 194, "NB_SETRLIMIT": 195, "NB_MMAP": 197,
    "NB_LSEEK": 199, "NB_SYSCTL": 202, "NB_SIGALTSTACK": 281,
    "NB_SIGPROCMASK": 293, "NB_GETCONTEXT": 307, "NB_LWP_CREATE": 309,
    "NB_LWP_EXIT": 310, "NB_LWP_SELF": 311, "NB_LWP_WAIT": 312,
    "NB_LWP_KILL": 318, "NB_LWP_UNPARK": 321,
    "NB_SIGACTION_SIGTRAMP": 340, "NB_KQUEUE": 344,
    "NB_SCHED_YIELD": 350, "NB_GETDENTS": 390, "NB_SOCKET": 394,
    "NB_SETITIMER": 425, "NB_CLOCK_GETTIME": 427, "NB_NANOSLEEP": 430,
    "NB_KEVENT": 435, "NB_POLLTS": 437, "NB_FSTAT": 440,
    "NB_WAIT4": 449, "NB_PIPE2": 453, "NB_PACCEPT": 456,
    "NB_RENAMEAT": 458, "NB_MKDIRAT": 461, "NB_FSTATAT": 466,
    "NB_OPENAT": 468, "NB_UNLINKAT": 471, "NB_LWP_PARK": 478,
}
actual = {
    m.group(1): int(m.group(2))
    for m in re.finditer(r"^const (NB_[A-Z0-9_]+): i64 = ([0-9]+);", files["rt"], re.M)
}
for name, value in expected.items():
    if actual.get(name) != value:
        failures.append(f"rt: {name} is {actual.get(name)!r}, expected {value}")
for name, value in {
    "NB_KERN_ARND": 81, "NB_VM_UVMEXP2": 5, "NB_HW_PHYSMEM64": 13,
    "NB_HW_NCPUONLINE": 16, "NB_UC_TLSBASE": 524288,
    "NB_X64_MC": 56, "NB_X64_TLSBASE": 264, "NB_A64_MC": 64,
    "NB_KEV_SIZE": 40,
}.items():
    if actual.get(name) != value:
        failures.append(f"rt: {name} is {actual.get(name)!r}, expected {value}")
need("rt", "pe_st(a + 34 * 8, tls + 48);")
need("rt", "pe_st(uc + NB_X64_TLSBASE, tls + 72);")
reject("rt", "pe_st(a + 34 * 8, tls);", "AArch64 TPIDR must be block + 48, not block")

if failures:
    print("xt_netbsd_check: SOURCE CHECKS FAILED", file=sys.stderr)
    for failure in failures:
        print("  " + failure, file=sys.stderr)
    print("No NetBSD image was compiled or executed.", file=sys.stderr)
    sys.exit(1)
print(f"ok driver/cfg/runtime merge and NetBSD ident + unconditional PaX note")
print(f"ok x86-64/AArch64 syscall, LWP, TLS and signal primitive wiring")
print(f"ok {len(expected)} NetBSD 10 syscall constants and kevent/ucontext/sysctl constants")
print("xt_netbsd_check: source checks passed; NOT compiled, emitted or run on NetBSD")
PY

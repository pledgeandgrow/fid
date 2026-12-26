#!/usr/bin/env bash
# XT53/XT55/XT56/XT58/XT65: focused current-source writer and runtime checks.
# The default lane is intentionally offline; XT53_SEMANTIC=1 also parses,
# merges, checks and lowers the real OpenBSD runtime (slow in the interpreter).
set -euo pipefail
cd "$(dirname "$0")/../.."
FID="${FID:-release/fid.exe}"
mkdir -p build/xt53
XT53_SEMANTIC="${XT53_SEMANTIC:-0}" "$FID" run tests/nattools/xt53_openbsd_unit.fd
python3 tests/nattools/xt53_elf_parse.py

# The runtime must cross libc for every OS service: a raw syscall here would
# violate OpenBSD pinsyscalls even if the ELF's dynamic metadata were correct.
if grep -Eq '(^|[^A-Za-z0-9_])nat_syscall[[:space:]]*\(' stdlib/linux_runtime/openbsd.fd; then
    echo 'OpenBSD runtime contains a raw nat_syscall call' >&2
    exit 1
fi
for symbol in \
    ob_openat ob_fstatat ob_getdents ob_fork ob_execve ob_wait4 \
    ob_clock_gettime ob_nanosleep ob_pthread_create ob_futex \
    ob_socket ob_connect ob_accept4 ob_kqueue ob_kevent; do
    grep -q "$symbol" stdlib/linux_runtime/openbsd.fd || {
        echo "OpenBSD runtime is missing $symbol" >&2
        exit 1
    }
done
printf '%s\n' 'xt53/xt55/xt56/xt58/xt65 focused check passed (writer + runtime source; no OpenBSD kernel or Android bionic execution)'

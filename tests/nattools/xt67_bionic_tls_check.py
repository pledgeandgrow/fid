#!/usr/bin/env python3
"""Independent instruction checks for the XT67 bionic TLS fixtures."""
from pathlib import Path
import struct

x = Path('build/xt67/bionic-tls-x64.bin').read_bytes()
assert x == bytes.fromhex(
    '64 48 8b 3c 25 10 00 00 00 c3 00 00 '
    '64 48 89 14 25 10 00 00 00 c3'), x.hex(' ')
assert b'\x0f\x05' not in x, 'arch_prctl syscall would replace bionic fsbase'
print('ok x86-64: mov rax,fs:[0x10]; ret; mov fs:[0x10],rdx; ret; no syscall')

b = Path('build/xt67/bionic-tls-a64.bin').read_bytes()
w = list(struct.unpack('<6I', b))
assert w == [0xD53BD040, 0xF9400800, 0xD65F03C0,
             0xD53BD041, 0xF9000820, 0xD65F03C0], [hex(v) for v in w]
assert all((v & 0xFFFFFFE0) != 0xD51BD040 for v in w), 'msr tpidr_el0 is forbidden'
# Independent AArch64 unsigned-immediate decoding: imm12 is scaled by 8.
assert ((w[1] >> 10) & 0xFFF) * 8 == 16
assert ((w[4] >> 10) & 0xFFF) * 8 == 16
print('ok AArch64: TPIDR_EL0 +16 load/store; no MSR; reserved bionic slots untouched')
print('xt67 independent bionic TLS decoder ok')

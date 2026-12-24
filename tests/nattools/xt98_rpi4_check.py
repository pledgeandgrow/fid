#!/usr/bin/env python3
"""Independently inspect XT98's real-writer AArch64 ELF fixtures."""
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'build' / 'xt98'
assert (OUT / 'qemu-before.elf').read_bytes() == (OUT / 'qemu-after.elf').read_bytes(), \
    'QEMU virt output changed after a Pi 4 fixture'
print('ok QEMU virt default bytes are stable across Pi 4 selection')


def inspect(name, base, stack, uart, pi4):
    data = (OUT / name).read_bytes()
    assert data[:4] == b'\x7fELF' and data[4:6] == b'\x02\x01'
    hdr = struct.unpack_from('<HHIQQQIHHHHHH', data, 16)
    etype, machine, _, entry, phoff, _, _, ehsize, phentsize, phnum = hdr[:10]
    assert etype == 2 and machine == 183 and entry == base
    assert ehsize == 64 and phentsize == 56 and phnum == 1
    p_type, p_flags, p_offset, p_vaddr, p_paddr, filesz, memsz, align = struct.unpack_from('<IIQQQQQQ', data, phoff)
    assert p_type == 1 and p_offset == 0x1000 and p_vaddr == p_paddr == base
    assert filesz == memsz and filesz > 0 and align == 0x1000
    code = data[p_offset:p_offset + filesz]
    words = list(struct.iter_unpack('<I', code))
    ws = [x[0] for x in words]
    assert len(code) % 4 == 0

    el2 = [0xD5384249, 0xD51CC009, 0xD51C4009, 0xD51C4029, 0xD69F03E0]
    positions = []
    for op in el2:
        hits = [i for i, w in enumerate(ws) if w == op]
        if pi4:
            assert len(hits) == 1, (name, hex(op), hits)
            positions.append(hits[0])
        else:
            assert not hits, f'QEMU virt unexpectedly contains {op:#x}'
    if pi4:
        assert positions == sorted(positions)
        # b.ne to the common EL1 path immediately after eret.
        branch = ws[positions[0] + 3]
        assert branch & 0xFF00001F == 0x54000001, hex(branch)
        imm19 = (branch >> 5) & 0x7FFFF
        if imm19 & (1 << 18):
            imm19 -= 1 << 19
        assert positions[0] + 3 + imm19 == positions[-1] + 1

    fr = 0xB9400000 | (6 << 10) | (10 << 5) | 13  # ldr w13,[x10,#0x18]
    assert ws.count(fr) == 1
    fr_at = ws.index(fr)
    reg10 = None
    reg9 = None
    reg9_values = []
    for w in ws[:fr_at]:
        # 64-bit MOVZ/MOVK wide-immediate instructions used by a64_li.
        if w & 0x1F800000 == 0x12800000 and w & 0x80000000:
            rd = w & 31
            imm = (w >> 5) & 0xFFFF
            shift = ((w >> 21) & 3) * 16
            opc = (w >> 29) & 3
            if rd == 10:
                if opc == 2:
                    reg10 = imm << shift
                elif opc == 3 and reg10 is not None:
                    reg10 = (reg10 & ~(0xFFFF << shift)) | (imm << shift)
            if rd == 9:
                if opc == 2:
                    reg9 = imm << shift
                elif opc == 3 and reg9 is not None:
                    reg9 = (reg9 & ~(0xFFFF << shift)) | (imm << shift)
                if opc in (2, 3):
                    reg9_values.append(reg9)
    assert reg10 == uart, (name, reg10, uart)
    assert stack in reg9_values, (name, hex(stack), [hex(x) for x in reg9_values])
    store32 = 0xB9000000 | (10 << 5) | 12
    store8 = 0x39000000 | (10 << 5) | 12
    assert (store32 in ws) == pi4
    assert (store8 in ws) == (not pi4)
    assert 0xFE000000 <= uart <= 0xFEFFFFFF if pi4 else uart == 0x09000000
    print(f'ok {name}: entry/PT_LOAD {base:#x}, stack {stack:#x}, PL011 {uart:#x}, FR+0x18, volatile-width DR store')
    if pi4:
        print('ok EL2->EL1 order: CurrentEL, HCR_EL2.RW, SPSR_EL2=0x3c5, ELR_EL2, eret')


inspect('rpi4.elf', 0x80000, 0x03FFF000, 0xFE201000, True)
inspect('qemu-before.elf', 0x40080000, 0x47FFF000, 0x09000000, False)
source = (ROOT / 'examples' / 'rpi4_uart_hello.fd').read_text()
for text in ('0xFE000000', '0xFE201000', 'pl011_init_seq', 'load32()', 'store32(', 'PL011_FR_TXFF()'):
    assert text in source, text
print('xt98 independent reader passed (no raspi4b boot or physical UART execution)')

#!/usr/bin/env python3
"""tests/uefi/efi_harness.py -- a minimal UEFI application per architecture,
written here byte by byte (no compiler of ours involved), for
tests/uefi/run_arm_rv.sh to check its QEMU + EDK2 setup before it boots
what `fid` built (target roadmap XT92).

    efi_harness.py <out dir> [aarch64|riscv64|x86_64 ...]

writes <out dir>/harness.<arch>.efi: a PE32+ (machine 0xAA64 / 0x5064 /
0x8664, subsystem EFI_APPLICATION, one .text section, no relocation needed:
the code is position-independent) whose entry point prints
"harness OK" through SystemTable->ConOut->OutputString and then powers the
machine off through RuntimeServices->ResetSystem(EfiResetShutdown), so QEMU
exits by itself.
"""
import os
import struct
import sys

MSG = "harness OK\r\n"

# EFI_SYSTEM_TABLE / protocol offsets (64-bit)
ST_CONOUT = 64
ST_RUNTIME = 88
CONOUT_OUTPUTSTRING = 8
RT_RESETSYSTEM = 104


def a64_code():
    w = []
    w.append(0xA9BF7BFD)                                   # stp x29, x30, [sp, #-16]!
    w.append(0xAA0103F4)                                   # mov x20, x1
    w.append(0xF9400000 | (ST_CONOUT // 8) << 10 | 20 << 5 | 0)   # ldr x0, [x20, #64]
    w.append(0xF9400000 | (CONOUT_OUTPUTSTRING // 8) << 10 | 0 << 5 | 9)  # ldr x9, [x0, #8]
    adr_at = len(w)
    w.append(0)                                            # adr x1, msg (patched)
    w.append(0xD63F0000 | 9 << 5)                          # blr x9
    w.append(0xF9400000 | (ST_RUNTIME // 8) << 10 | 20 << 5 | 9)  # ldr x9, [x20, #88]
    w.append(0xF9400000 | (RT_RESETSYSTEM // 8) << 10 | 9 << 5 | 9)  # ldr x9, [x9, #104]
    w.append(0xD2800000 | 2 << 5 | 0)                      # movz x0, #2 (EfiResetShutdown)
    w.append(0xD2800001)                                   # movz x1, #0
    w.append(0xD2800002)                                   # movz x2, #0
    w.append(0xD2800003)                                   # movz x3, #0
    w.append(0xD63F0000 | 9 << 5)                          # blr x9
    w.append(0x14000000)                                   # b .
    while len(w) % 4:
        w.append(0xD503201F)                               # nop
    off = (len(w) - adr_at) * 4
    w[adr_at] = 0x10000000 | (off & 3) << 29 | (off >> 2) << 5 | 1
    return b"".join(struct.pack("<I", x) for x in w)


def rv_i(imm, rs1, f3, rd, op):
    return (imm & 0xFFF) << 20 | rs1 << 15 | f3 << 12 | rd << 7 | op


def rv_s(imm, rs2, rs1, f3, op):
    return ((imm >> 5) & 0x7F) << 25 | rs2 << 20 | rs1 << 15 | f3 << 12 | (imm & 0x1F) << 7 | op


def rv_code():
    RA, SP, T0, S0, A0, A1, A2, A3 = 1, 2, 5, 8, 10, 11, 12, 13
    w = []
    w.append(rv_i(-16, SP, 0, SP, 0x13))                   # addi sp, sp, -16
    w.append(rv_s(8, RA, SP, 3, 0x23))                     # sd ra, 8(sp)
    w.append(rv_s(0, S0, SP, 3, 0x23))                     # sd s0, 0(sp)
    w.append(rv_i(0, A1, 0, S0, 0x13))                     # mv s0, a1
    w.append(rv_i(ST_CONOUT, S0, 3, A0, 0x03))             # ld a0, 64(s0)
    w.append(rv_i(CONOUT_OUTPUTSTRING, A0, 3, T0, 0x03))   # ld t0, 8(a0)
    auipc_at = len(w)
    w.append(A1 << 7 | 0x17)                               # auipc a1, 0
    w.append(0)                                            # addi a1, a1, msg (patched)
    w.append(rv_i(0, T0, 0, RA, 0x67))                     # jalr ra, 0(t0)
    w.append(rv_i(ST_RUNTIME, S0, 3, T0, 0x03))            # ld t0, 88(s0)
    w.append(rv_i(RT_RESETSYSTEM, T0, 3, T0, 0x03))        # ld t0, 104(t0)
    w.append(rv_i(2, 0, 0, A0, 0x13))                      # li a0, 2
    w.append(rv_i(0, 0, 0, A1, 0x13))                      # li a1, 0
    w.append(rv_i(0, 0, 0, A2, 0x13))                      # li a2, 0
    w.append(rv_i(0, 0, 0, A3, 0x13))                      # li a3, 0
    w.append(rv_i(0, T0, 0, RA, 0x67))                     # jalr ra, 0(t0)
    w.append(0x0000006F)                                   # j .
    while len(w) % 4:
        w.append(0x00000013)                               # nop
    off = (len(w) - auipc_at) * 4
    w[auipc_at + 1] = rv_i(off, A1, 0, A1, 0x13)
    return b"".join(struct.pack("<I", x) for x in w)


def x64_code():
    # sub rsp, 40; mov rbx, rdx; mov rcx, [rbx+64]; lea rdx, [rip+msg];
    # call [rcx+8]; mov rax, [rbx+88]; xor r9, r9; xor r8, r8; xor edx, edx;
    # mov ecx, 2; call [rax+104]; jmp .
    c = bytearray()
    c += b"\x48\x83\xEC\x28"
    c += b"\x48\x89\xD3"
    c += b"\x48\x8B\x4B" + bytes([ST_CONOUT])
    lea_at = len(c)
    c += b"\x48\x8D\x15\x00\x00\x00\x00"
    c += b"\xFF\x51" + bytes([CONOUT_OUTPUTSTRING])
    c += b"\x48\x8B\x43" + bytes([ST_RUNTIME])
    c += b"\x4D\x31\xC9\x4D\x31\xC0\x31\xD2\xB9\x02\x00\x00\x00"
    c += b"\xFF\x50" + bytes([RT_RESETSYSTEM])
    c += b"\xEB\xFE"
    while len(c) % 16:
        c += b"\x90"
    rel = len(c) - (lea_at + 7)
    c[lea_at + 3:lea_at + 7] = struct.pack("<i", rel)
    return bytes(c)


def pe(machine, code):
    text = code + MSG.encode("utf-16-le") + b"\0\0"
    text_raw = (len(text) + 0x1FF) & ~0x1FF
    image_size = 0x1000 + ((len(text) + 0xFFF) & ~0xFFF)
    dos = bytearray(64)
    dos[0:2] = b"MZ"
    struct.pack_into("<I", dos, 60, 64)
    coff = struct.pack("<HHIIIHH", machine, 1, 0, 0, 0, 240, 0x0022)
    opt = struct.pack("<HBBIIIIIQIIHHHHHHIIIIHHQQQQII",
                      0x20B, 14, 0, text_raw, 0, 0, 0x1000, 0x1000,
                      0x400000, 0x1000, 0x200, 0, 0, 0, 0, 0, 0, 0,
                      image_size, 0x200, 0, 10, 0x0100,
                      0x100000, 0x1000, 0x100000, 0x1000, 0, 16)
    opt += b"\0" * (16 * 8)
    sec = struct.pack("<8sIIIIIIHHI", b".text", len(text), 0x1000, text_raw, 0x200,
                      0, 0, 0, 0, 0xE0000020)
    hdr = bytes(dos) + b"PE\0\0" + coff + opt + sec
    hdr += b"\0" * (0x200 - len(hdr))
    return hdr + text + b"\0" * (text_raw - len(text))


def main():
    out = sys.argv[1]
    archs = sys.argv[2:] or ["aarch64", "riscv64"]
    os.makedirs(out, exist_ok=True)
    for a in archs:
        if a == "aarch64":
            img = pe(0xAA64, a64_code())
        elif a == "riscv64":
            img = pe(0x5064, rv_code())
        elif a == "x86_64":
            img = pe(0x8664, x64_code())
        else:
            sys.exit("unknown arch " + a)
        with open(os.path.join(out, "harness.%s.efi" % a), "wb") as f:
            f.write(img)


if __name__ == "__main__":
    main()

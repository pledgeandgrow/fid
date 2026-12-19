#!/usr/bin/env python3
"""enc-oracle.py — our AArch64 and RISC-V encoders against clang's assembler
(own-backend roadmap TG4, RL8).

Every instruction form compiler/nat_enc.fd emits is encoded with several
operand choices by a generated Fides program (run with `fid run`), and the
same instructions are assembled by clang's integrated assembler through
`zig cc -c`. The words must be equal.

Usage: python3 scripts/enc-oracle.py [--fid release/fid.exe] [--zig zig] [--pe [--strict]]
--pe (FC96): pe_ir's PeirEnc_* encoders (compiler/pe_ir_enc.fd) instead.
Run from the repository root. Writes build/enc-oracle/; prints each mismatch
and a summary; the exit status is the number of mismatches (0: all agree).
"""
import argparse
import os
import struct
import subprocess
import sys

CC = {'eq': 0, 'ne': 1, 'hs': 2, 'lo': 3, 'mi': 4, 'pl': 5, 'hi': 8, 'ls': 9, 'ge': 10, 'lt': 11, 'gt': 12, 'le': 13}


def a64_forms():
    f = []
    regs = [(0, 1, 2), (9, 10, 11), (19, 28, 30), (16, 17, 5)]
    for d, n, m in regs:
        for op, asm in [('add', 'add'), ('adds', 'adds'), ('sub', 'sub'), ('subs', 'subs'), ('and', 'and'),
                        ('orr', 'orr'), ('eor', 'eor'), ('mul', 'mul'), ('smulh', 'smulh'), ('umulh', 'umulh'),
                        ('sdiv', 'sdiv'), ('udiv', 'udiv'), ('lslv', 'lsl'), ('lsrv', 'lsr'), ('asrv', 'asr')]:
            f.append(('a64_%s(&mut e, %d, %d, %d)' % (op, d, n, m), '%s x%d, x%d, x%d' % (asm, d, n, m)))
        f.append(('a64_msub(&mut e, %d, %d, %d, 3)' % (d, n, m), 'msub x%d, x%d, x%d, x3' % (d, n, m)))
        f.append(('a64_mov(&mut e, %d, %d)' % (d, n), 'mov x%d, x%d' % (d, n)))
        f.append(('a64_mvn(&mut e, %d, %d)' % (d, n), 'mvn x%d, x%d' % (d, n)))
        f.append(('a64_neg(&mut e, %d, %d)' % (d, n), 'neg x%d, x%d' % (d, n)))
        f.append(('a64_cmp(&mut e, %d, %d)' % (n, m), 'cmp x%d, x%d' % (n, m)))
        for ext, asm in [('sxtb', 'sxtb x%d, w%d'), ('sxth', 'sxth x%d, w%d'), ('sxtw', 'sxtw x%d, w%d'),
                         ('uxtb', 'ubfx x%d, x%d, #0, #8'), ('uxth', 'ubfx x%d, x%d, #0, #16'),
                         ('uxtw', 'ubfx x%d, x%d, #0, #32')]:
            f.append(('a64_%s(&mut e, %d, %d)' % (ext, d, n), asm % (d, n)))
        f.append(('a64_asr63(&mut e, %d, %d)' % (d, n), 'asr x%d, x%d, #63' % (d, n)))
        for c, v in CC.items():
            f.append(('a64_cset(&mut e, %d, %d)' % (d, v), 'cset x%d, %s' % (d, c)))
        f.append(('a64_blr(&mut e, %d)' % n, 'blr x%d' % n))
        f.append(('a64_br(&mut e, %d)' % n, 'br x%d' % n))  # MI27: a jump table's jump
        f.append(('a64_ldaxr(&mut e, %d, %d)' % (d, n), 'ldaxr x%d, [x%d]' % (d, n)))
        f.append(('a64_stlxr(&mut e, 11, %d, %d)' % (d, n), 'stlxr w11, x%d, [x%d]' % (d, n)))
        f.append(('a64_ldar(&mut e, %d, %d)' % (d, n), 'ldar x%d, [x%d]' % (d, n)))
        f.append(('a64_stlr(&mut e, %d, %d)' % (d, n), 'stlr x%d, [x%d]' % (d, n)))
    for d, n, imm in [(0, 1, 0), (9, 31, 16), (31, 31, 4080), (31, 1, 0), (5, 6, 4095)]:
        rd = 'sp' if d == 31 else 'x%d' % d
        rn = 'sp' if n == 31 else 'x%d' % n
        f.append(('a64_add_imm(&mut e, %d, %d, %d)' % (d, n, imm), 'add %s, %s, #%d' % (rd, rn, imm)))
        f.append(('a64_sub_imm(&mut e, %d, %d, %d)' % (d, n, imm), 'sub %s, %s, #%d' % (rd, rn, imm)))
    f.append(('a64_add_ext(&mut e, 9, 31, 9)', 'add x9, sp, x9'))
    f.append(('a64_sub_ext(&mut e, 31, 31, 16)', 'sub sp, sp, x16'))
    for t, n, imm in [(0, 1, 0), (9, 31, 8), (19, 16, 4088), (3, 29, 64)]:
        rn = 'sp' if n == 31 else 'x%d' % n
        f.append(('a64_ldr_sized(&mut e, %d, %d, %d, 8, false)' % (t, n, imm), 'ldr x%d, [%s, #%d]' % (t, rn, imm)))
        f.append(('a64_str_sized(&mut e, %d, %d, %d, 8)' % (t, n, imm), 'str x%d, [%s, #%d]' % (t, rn, imm)))
        i4 = (imm // 2) & ~3
        f.append(('a64_ldr_sized(&mut e, %d, %d, %d, 4, false)' % (t, n, i4), 'ldr w%d, [%s, #%d]' % (t, rn, i4)))
        f.append(('a64_ldr_sized(&mut e, %d, %d, %d, 4, true)' % (t, n, i4), 'ldrsw x%d, [%s, #%d]' % (t, rn, i4)))
        f.append(('a64_str_sized(&mut e, %d, %d, %d, 4)' % (t, n, i4), 'str w%d, [%s, #%d]' % (t, rn, i4)))
        i2 = (imm // 4) & ~1
        f.append(('a64_ldr_sized(&mut e, %d, %d, %d, 2, false)' % (t, n, i2), 'ldrh w%d, [%s, #%d]' % (t, rn, i2)))
        f.append(('a64_ldr_sized(&mut e, %d, %d, %d, 2, true)' % (t, n, i2), 'ldrsh x%d, [%s, #%d]' % (t, rn, i2)))
        f.append(('a64_str_sized(&mut e, %d, %d, %d, 2)' % (t, n, i2), 'strh w%d, [%s, #%d]' % (t, rn, i2)))
        i1 = imm // 8
        f.append(('a64_ldr_sized(&mut e, %d, %d, %d, 1, false)' % (t, n, i1), 'ldrb w%d, [%s, #%d]' % (t, rn, i1)))
        f.append(('a64_ldr_sized(&mut e, %d, %d, %d, 1, true)' % (t, n, i1), 'ldrsb x%d, [%s, #%d]' % (t, rn, i1)))
        f.append(('a64_str_sized(&mut e, %d, %d, %d, 1)' % (t, n, i1), 'strb w%d, [%s, #%d]' % (t, rn, i1)))
    # RA13: register pairs of the prologue/epilogue (signed offset, no writeback).
    for t1, t2, n, imm in [(19, 20, 31, 0 - 16), (0, 1, 2, 0), (9, 10, 31, 504), (28, 29, 16, 0 - 512)]:
        rn = 'sp' if n == 31 else 'x%d' % n
        f.append(('a64_stp(&mut e, %d, %d, %d, %d)' % (t1, t2, n, imm), 'stp x%d, x%d, [%s, #%d]' % (t1, t2, rn, imm)))
        f.append(('a64_ldp(&mut e, %d, %d, %d, %d)' % (t1, t2, n, imm), 'ldp x%d, x%d, [%s, #%d]' % (t1, t2, rn, imm)))
    for d, n, m in [(0, 1, 2), (7, 3, 31)]:
        for op in ['fadd', 'fsub', 'fmul', 'fdiv']:
            f.append(('a64_%s(&mut e, %d, %d, %d)' % (op, d, n, m), '%s d%d, d%d, d%d' % (op, d, n, m)))
        f.append(('a64_fcmp(&mut e, %d, %d)' % (n, m), 'fcmp d%d, d%d' % (n, m)))
        for op in ['fsqrt', 'fabs', 'frintm', 'frintp', 'frintz', 'frinta']:
            f.append(('a64_%s(&mut e, %d, %d)' % (op, d, n), '%s d%d, d%d' % (op, d, n)))
        f.append(('a64_fcvt_ds(&mut e, %d, %d)' % (d, n), 'fcvt d%d, s%d' % (d, n)))
        f.append(('a64_fcvt_sd(&mut e, %d, %d)' % (d, n), 'fcvt s%d, d%d' % (d, n)))
    for d, n in [(0, 9), (2, 30)]:
        f.append(('a64_fmov_dx(&mut e, %d, %d)' % (d, n), 'fmov d%d, x%d' % (d, n)))
        f.append(('a64_fmov_xd(&mut e, %d, %d)' % (n, d), 'fmov x%d, d%d' % (n, d)))
        f.append(('a64_fmov_sw(&mut e, %d, %d)' % (d, n), 'fmov s%d, w%d' % (d, n)))
        f.append(('a64_fmov_ws(&mut e, %d, %d)' % (n, d), 'fmov w%d, s%d' % (n, d)))
    # B.4: SIMD/vector forms for the vector register class (NG_RC_VEC):
    # AArch64 NEON 128-bit vectors (v0..v31), two f64 lanes per register.
    for d, n, m in [(0, 1, 2), (4, 5, 6), (16, 17, 18)]:
        for op, asm in [('fadd', 'fadd'), ('fsub', 'fsub'), ('fmul', 'fmul')]:
            f.append(('a64_v_%s(&mut e, %d, %d, %d)' % (op, d, n, m), '%s v%d.2d, v%d.2d, v%d.2d' % (asm, d, n, m)))
        f.append(('a64_v_fnmul(&mut e, %d, %d, %d)' % (d, n, m), 'fnmul v%d.2d, v%d.2d, v%d.2d' % (d, n, m)))
        f.append(('a64_scvtf(&mut e, %d, %d)' % (d, n), 'scvtf d%d, x%d' % (d, n)))
        f.append(('a64_fcvtzs(&mut e, %d, %d)' % (n, d), 'fcvtzs x%d, d%d' % (n, d)))
    f += [('a64_ret(&mut e)', 'ret'), ('a64_svc0(&mut e)', 'svc #0'), ('a64_brk(&mut e)', 'brk #0'),
          ('a64_clrex(&mut e)', 'clrex'), ('a64_dmb(&mut e)', 'dmb ish'),
          ('a64_cbnz_w_words(&mut e, 11, 0 - 3)', 'cbnz w11, .-12'),
          ('a64_cbnz_words(&mut e, 4, 7)', 'cbnz x4, .+28'),
          ('a64_bcond_words(&mut e, 1, 5)', 'b.ne .+20'),
          ('a64_bcond_words(&mut e, 11, 0 - 2)', 'b.lt .-8')]
    # FC106: int -> single conversions (BG337)
    for d, n in [(0, 9), (2, 30), (31, 0)]:
        f.append(('a64_scvtf_s(&mut e, %d, %d)' % (d, n), 'scvtf s%d, x%d' % (d, n)))
        f.append(('a64_ucvtf_s(&mut e, %d, %d)' % (d, n), 'ucvtf s%d, x%d' % (d, n)))
    return f


def rv_forms():
    f = []
    for d, a, b in [(5, 6, 7), (10, 11, 12), (28, 29, 31), (1, 8, 9)]:
        for op in ['add', 'sub', 'sll', 'slt', 'sltu', 'xor', 'srl', 'sra', 'or', 'and', 'mul', 'mulh', 'mulhu',
                   'div', 'divu', 'rem', 'remu']:
            f.append(('rv_%s(&mut e, %d, %d, %d)' % (op, d, a, b), '%s x%d, x%d, x%d' % (op, d, a, b)))
        for imm in [0, 1, -1, 2047, -2048]:
            f.append(('rv_addi(&mut e, %d, %d, %d)' % (d, a, imm), 'addi x%d, x%d, %d' % (d, a, imm)))
            f.append(('rv_xori(&mut e, %d, %d, %d)' % (d, a, imm), 'xori x%d, x%d, %d' % (d, a, imm)))
            f.append(('rv_andi(&mut e, %d, %d, %d)' % (d, a, imm), 'andi x%d, x%d, %d' % (d, a, imm)))
            f.append(('rv_sltiu(&mut e, %d, %d, %d)' % (d, a, imm), 'sltiu x%d, x%d, %d' % (d, a, imm)))
            f.append(('rv_addiw(&mut e, %d, %d, %d)' % (d, a, imm), 'addiw x%d, x%d, %d' % (d, a, imm)))
        for sh in [0, 1, 32, 63]:
            for op in ['slli', 'srli', 'srai']:
                f.append(('rv_%s(&mut e, %d, %d, %d)' % (op, d, a, sh), '%s x%d, x%d, %d' % (op, d, a, sh)))
        f.append(('rv_mv(&mut e, %d, %d)' % (d, a), 'addi x%d, x%d, 0' % (d, a)))
        f.append(('rv_lui(&mut e, %d, 74565)' % d, 'lui x%d, 74565' % d))
        f.append(('rv_jalr(&mut e, 1, %d, 0)' % a, 'jalr x1, 0(x%d)' % a))
        for imm in [0, 8, -8, 2040]:
            for size, l, s in [(8, 'ld', 'sd'), (4, 'lw', 'sw'), (2, 'lh', 'sh'), (1, 'lb', 'sb')]:
                f.append(('rv_load(&mut e, %d, %d, %d, %d, true)' % (d, a, imm, size), '%s x%d, %d(x%d)' % (l, d, imm, a)))
                if size < 8:
                    f.append(('rv_load(&mut e, %d, %d, %d, %d, false)' % (d, a, imm, size),
                              '%su x%d, %d(x%d)' % (l, d, imm, a)))
                f.append(('rv_store(&mut e, %d, %d, %d, %d)' % (b, a, imm, size), '%s x%d, %d(x%d)' % (s, b, imm, a)))
        f.append(('rv_amoadd_d(&mut e, %d, %d, %d)' % (d, b, a), 'amoadd.d.aqrl x%d, x%d, (x%d)' % (d, b, a)))
        f.append(('rv_lr_d(&mut e, %d, %d)' % (d, a), 'lr.d.aqrl x%d, (x%d)' % (d, a)))
        f.append(('rv_sc_d(&mut e, %d, %d, %d)' % (d, b, a), 'sc.d.aqrl x%d, x%d, (x%d)' % (d, b, a)))
        f.append(('rv_b_off(&mut e, 0, %d, %d, 12)' % (a, b), 'beq x%d, x%d, .+12' % (a, b)))
        f.append(('rv_b_off(&mut e, 1, %d, %d, 0 - 12)' % (a, b), 'bne x%d, x%d, .-12' % (a, b)))
    for d, a, b in [(0, 1, 2), (3, 31, 7)]:
        for op in ['fadd_d', 'fsub_d', 'fmul_d', 'fdiv_d', 'fsgnj_d', 'fsgnjx_d']:
            f.append(('rv_%s(&mut e, %d, %d, %d)' % (op, d, a, b), '%s f%d, f%d, f%d' % (op.replace('_', '.'), d, a, b)))
        for op in ['feq_d', 'flt_d', 'fle_d']:
            f.append(('rv_%s(&mut e, 10, %d, %d)' % (op, a, b), '%s x10, f%d, f%d' % (op.replace('_', '.'), a, b)))
        f.append(('rv_fsqrt_d(&mut e, %d, %d)' % (d, a), 'fsqrt.d f%d, f%d' % (d, a)))
        f.append(('rv_fmv_dx(&mut e, %d, 10)' % d, 'fmv.d.x f%d, x10' % d))
        f.append(('rv_fmv_xd(&mut e, 10, %d)' % d, 'fmv.x.d x10, f%d' % d))
        f.append(('rv_fmv_wx(&mut e, %d, 10)' % d, 'fmv.w.x f%d, x10' % d))
        f.append(('rv_fmv_xw(&mut e, 10, %d)' % d, 'fmv.x.w x10, f%d' % d))
        f.append(('rv_fcvt_dl(&mut e, %d, 11)' % d, 'fcvt.d.l f%d, x11' % d))
        f.append(('rv_fcvt_ld(&mut e, 11, %d)' % d, 'fcvt.l.d x11, f%d, rtz' % d))
        f.append(('rv_fcvt_ds(&mut e, %d, %d)' % (d, a), 'fcvt.d.s f%d, f%d' % (d, a)))
        f.append(('rv_fcvt_sd(&mut e, %d, %d)' % (d, a), 'fcvt.s.d f%d, f%d' % (d, a)))
        for rm, name in [(1, 'rtz'), (2, 'rdn'), (3, 'rup'), (4, 'rmm')]:
            f.append(('rv_fcvt_ld_rm(&mut e, 12, %d, %d)' % (d, rm), 'fcvt.l.d x12, f%d, %s' % (d, name)))
    f += [('rv_ret(&mut e)', 'ret'), ('rv_ecall(&mut e)', 'ecall'), ('rv_ebreak(&mut e)', 'ebreak'),
          ('rv_fence(&mut e)', 'fence rw, rw'),
          ('rv_jalr(&mut e, 0, 5, 0)', 'jalr x0, 0(x5)')]  # MI27: a jump table's jump (jr t0)
    # FC106: int -> single conversions (BG337), dynamic rounding
    for d, a in [(0, 11), (3, 31), (31, 5)]:
        f.append(('rv_fcvt_sl(&mut e, %d, %d)' % (d, a), 'fcvt.s.l f%d, x%d, dyn' % (d, a)))
        f.append(('rv_fcvt_slu(&mut e, %d, %d)' % (d, a), 'fcvt.s.lu f%d, x%d, dyn' % (d, a)))
    return f


def x64_forms():
    """x86-64: Intel syntax, compared as whole instructions (each padded to
    16 bytes with nops on both sides)."""
    f = []
    R = ['rax', 'rcx', 'rdx', 'rbx', 'rsp', 'rbp', 'rsi', 'rdi', 'r8', 'r9', 'r10', 'r11', 'r12', 'r13', 'r14', 'r15']
    R32 = ['eax', 'ecx', 'edx', 'ebx', 'esp', 'ebp', 'esi', 'edi', 'r8d', 'r9d', 'r10d', 'r11d', 'r12d', 'r13d', 'r14d', 'r15d']
    R16 = ['ax', 'cx', 'dx', 'bx', 'sp', 'bp', 'si', 'di', 'r8w', 'r9w', 'r10w', 'r11w', 'r12w', 'r13w', 'r14w', 'r15w']
    R8 = ['al', 'cl', 'dl', 'bl', 'spl', 'bpl', 'sil', 'dil', 'r8b', 'r9b', 'r10b', 'r11b', 'r12b', 'r13b', 'r14b', 'r15b']
    for d, s_ in [(0, 1), (3, 12), (15, 7), (10, 11), (6, 13), (8, 5)]:
        f.append(('x64_mov(&mut e, %d, %d)' % (d, s_), 'mov %s, %s' % (R[d], R[s_])))
        f.append(('x64_mov32(&mut e, %d, %d)' % (d, s_), 'mov %s, %s' % (R32[d], R32[s_])))
        for code, name in [(0x01, 'add'), (0x09, 'or'), (0x21, 'and'), (0x29, 'sub'), (0x31, 'xor'), (0x39, 'cmp')]:
            f.append(('x64_alu(&mut e, %d, %d, %d)' % (code, d, s_), '%s %s, %s' % (name, R[d], R[s_])))
        f.append(('x64_imul(&mut e, %d, %d)' % (d, s_), 'imul %s, %s' % (R[d], R[s_])))
        f.append(('x64_test(&mut e, %d, %d)' % (d, s_), 'test %s, %s' % (R[d], R[s_])))
        f.append(('x64_movx(&mut e, 182, %d, %d)' % (d, s_), 'movzx %s, %s' % (R[d], R8[s_])))
        f.append(('x64_movx(&mut e, 183, %d, %d)' % (d, s_), 'movzx %s, %s' % (R[d], R16[s_])))
        f.append(('x64_movx(&mut e, 190, %d, %d)' % (d, s_), 'movsx %s, %s' % (R[d], R8[s_])))
        f.append(('x64_movx(&mut e, 191, %d, %d)' % (d, s_), 'movsx %s, %s' % (R[d], R16[s_])))
        f.append(('x64_movx(&mut e, 99, %d, %d)' % (d, s_), 'movsxd %s, %s' % (R[d], R32[s_])))
    for r in [0, 3, 7, 9, 12, 15]:
        for ext, name in [(2, 'not'), (3, 'neg'), (4, 'mul'), (5, 'imul'), (6, 'div'), (7, 'idiv')]:
            f.append(('x64_f7(&mut e, %d, %d)' % (ext, r), '%s %s' % (name, R[r])))
        for ext, name in [(4, 'shl'), (5, 'shr'), (7, 'sar')]:
            f.append(('x64_shift_cl(&mut e, %d, %d)' % (ext, r), '%s %s, cl' % (name, R[r])))
        f.append(('x64_shift_imm(&mut e, 7, %d, 63)' % r, 'sar %s, 63' % R[r]))
        f.append(('x64_call_r(&mut e, %d)' % r, 'call %s' % R[r]))
        f.append(('x64_jmp_r(&mut e, %d)' % r, 'jmp %s' % R[r]))  # MI27: a jump table's jump
        f.append(('x64_push(&mut e, %d)' % r, 'push %s' % R[r]))
        f.append(('x64_pop(&mut e, %d)' % r, 'pop %s' % R[r]))
        for cc, name in [(4, 'e'), (5, 'ne'), (12, 'l'), (13, 'ge'), (14, 'le'), (15, 'g'), (2, 'b'), (7, 'a')]:
            f.append(('x64_setcc(&mut e, %d, %d)' % (cc, r), 'set%s %s' % (name, R8[r])))
        for v in [0, 1, 127, 4294967295, -1, -2147483648, 9223372036854775807, 4294967296]:
            vv = str(v) if v >= 0 else '0 - %d' % (-v)
            if v == 0:
                asm = 'xor %s, %s' % (R32[r], R32[r])
            elif 0 < v <= 4294967295:
                asm = 'mov %s, %d' % (R32[r], v)
            elif v in (-1, -2147483648):
                asm = 'mov %s, %d' % (R[r], v)
            else:
                asm = 'movabs %s, %d' % (R[r], v)
            f.append(('x64_li(&mut e, %d, %s)' % (r, vv), asm))
        f.append(('x64_add_imm(&mut e, %d, 8)' % r, 'add %s, 8' % R[r]))
        f.append(('x64_sub_imm(&mut e, %d, 1000)' % r, 'sub %s, 1000' % R[r]))
    for d, b, disp in [(0, 4, 0), (3, 5, 16), (12, 13, 0), (7, 4, 4096), (15, 12, -8), (9, 10, 200)]:
        m = '[%s%+d]' % (R[b], disp) if disp else ('[%s+0]' % R[b] if b in (5, 13) else '[%s]' % R[b])
        f.append(('x64_load(&mut e, %d, %d, %d, 8, true)' % (d, b, disp), 'mov %s, qword ptr %s' % (R[d], m)))
        f.append(('x64_load(&mut e, %d, %d, %d, 4, true)' % (d, b, disp), 'movsxd %s, dword ptr %s' % (R[d], m)))
        f.append(('x64_load(&mut e, %d, %d, %d, 4, false)' % (d, b, disp), 'mov %s, dword ptr %s' % (R32[d], m)))
        f.append(('x64_load(&mut e, %d, %d, %d, 2, true)' % (d, b, disp), 'movsx %s, word ptr %s' % (R[d], m)))
        f.append(('x64_load(&mut e, %d, %d, %d, 2, false)' % (d, b, disp), 'movzx %s, word ptr %s' % (R[d], m)))
        f.append(('x64_load(&mut e, %d, %d, %d, 1, true)' % (d, b, disp), 'movsx %s, byte ptr %s' % (R[d], m)))
        f.append(('x64_load(&mut e, %d, %d, %d, 1, false)' % (d, b, disp), 'movzx %s, byte ptr %s' % (R[d], m)))
        f.append(('x64_store(&mut e, %d, %d, %d, 8)' % (d, b, disp), 'mov qword ptr %s, %s' % (m, R[d])))
        f.append(('x64_store(&mut e, %d, %d, %d, 4)' % (d, b, disp), 'mov dword ptr %s, %s' % (m, R32[d])))
        f.append(('x64_store(&mut e, %d, %d, %d, 2)' % (d, b, disp), 'mov word ptr %s, %s' % (m, R16[d])))
        f.append(('x64_store(&mut e, %d, %d, %d, 1)' % (d, b, disp), 'mov byte ptr %s, %s' % (m, R8[d])))
        f.append(('x64_lea(&mut e, %d, %d, %d)' % (d, b, disp), 'lea %s, %s' % (R[d], m)))
        mb = '[%s+0]' % R[b] if b in (5, 13) else '[%s]' % R[b]
        f.append(('x64_xchg_mem(&mut e, %d, %d)' % (b, d), 'xchg qword ptr %s, %s' % (mb, R[d])))
        f.append(('x64_lock_xadd(&mut e, %d, %d)' % (b, d), 'lock xadd qword ptr %s, %s' % (mb, R[d])))
        f.append(('x64_lock_cmpxchg(&mut e, %d, %d)' % (b, d), 'lock cmpxchg qword ptr %s, %s' % (mb, R[d])))
    for x, r in [(0, 7), (1, 6), (2, 12), (9, 3)]:
        f.append(('x64_movq_xr(&mut e, %d, %d, true)' % (x, r), 'movq xmm%d, %s' % (x, R[r])))
        f.append(('x64_movq_rx(&mut e, %d, %d, true)' % (r, x), 'movq %s, xmm%d' % (R[r], x)))
        f.append(('x64_movq_xr(&mut e, %d, %d, false)' % (x, r), 'movd xmm%d, %s' % (x, R32[r])))
        f.append(('x64_movq_rx(&mut e, %d, %d, false)' % (r, x), 'movd %s, xmm%d' % (R32[r], x)))
        f.append(('x64_cvtsi2sd(&mut e, %d, %d)' % (x, r), 'cvtsi2sd xmm%d, %s' % (x, R[r])))
        f.append(('x64_cvttsd2si(&mut e, %d, %d)' % (r, x), 'cvttsd2si %s, xmm%d' % (R[r], x)))
    for a, b in [(0, 1), (2, 3), (1, 0)]:
        for pre, op, name in [(0xF2, 0x58, 'addsd'), (0xF2, 0x5C, 'subsd'), (0xF2, 0x59, 'mulsd'), (0xF2, 0x5E, 'divsd'),
                              (0xF2, 0x51, 'sqrtsd'), (0xF3, 0x5A, 'cvtss2sd'), (0xF2, 0x5A, 'cvtsd2ss'), (0x66, 0x2E, 'ucomisd')]:
            f.append(('x64_sse(&mut e, %d, %d, %d, %d)' % (pre, op, a, b), '%s xmm%d, xmm%d' % (name, a, b)))
        for mode in [9, 10, 11]:
            f.append(('x64_roundsd(&mut e, %d, %d, %d)' % (a, b, mode), 'roundsd xmm%d, xmm%d, %d' % (a, b, mode)))
    f += [('x64_cqo(&mut e)', 'cqo'), ('x64_ret(&mut e)', 'ret'), ('x64_ud2(&mut e)', 'ud2'),
          ('x64_syscall(&mut e)', 'syscall'), ('x64_mfence(&mut e)', 'mfence'),
          ('x64_vfmadd213sd_012(&mut e)', 'vfmadd213sd xmm0, xmm1, xmm2'),
          ('x64_load_fs(&mut e, 7, 64)', 'mov rdi, qword ptr fs:[64]')]
    # FC106: forms of the live encoders that had no row
    for x, r in [(0, 7), (1, 6), (2, 12), (9, 3), (15, 0)]:
        f.append(('x64_cvtsi2ss(&mut e, %d, %d)' % (x, r), 'cvtsi2ss xmm%d, %s' % (x, R[r])))
    for d, b, i, s in [(0, 1, 2, 0), (3, 5, 6, 1), (12, 13, 9, 2), (7, 4, 15, 3), (15, 8, 0, 3), (9, 12, 5, 1)]:
        m = '[%s+%s*%d]' % (R[b], R[i], 1 << s)
        if b in (5, 13):
            m = '[%s+%s*%d+0]' % (R[b], R[i], 1 << s)
        f.append(('x64_lea_idx(&mut e, %d, %d, %d, %d)' % (d, b, i, s), 'lea %s, %s' % (R[d], m)))
    for r, disp in [(0, 0), (7, 64), (12, 48), (15, 4096)]:
        f.append(('x64_load_fs(&mut e, %d, %d)' % (r, disp), 'mov %s, qword ptr fs:[%d]' % (R[r], disp)))
        f.append(('x64_store_fs(&mut e, %d, %d)' % (r, disp), 'mov qword ptr fs:[%d], %s' % (disp, R[r])))
        f.append(('x64_load_gs(&mut e, %d, %d)' % (r, disp), 'mov %s, qword ptr gs:[%d]' % (R[r], disp)))
        f.append(('x64_store_gs(&mut e, %d, %d)' % (r, disp), 'mov qword ptr gs:[%d], %s' % (disp, R[r])))
    # x64_bit_cc is the condition that holds after x64_test_bit when the bit
    # is set: test + setne below bit 32, bt + setb from bit 32 on
    for r, bit in [(0, 0), (1, 2), (6, 7), (9, 5), (0, 8), (3, 31), (12, 20), (0, 32), (5, 40), (14, 63)]:
        call = 'x64_test_bit(&mut e, %d, %d); x64_setcc(&mut e, x64_bit_cc(%d), %d)' % (r, bit, bit, r)
        if bit < 8:
            asm = 'test %s, %d; setne %s' % (R8[r], 1 << bit, R8[r])
        elif bit < 32:
            asm = 'test %s, %d; setne %s' % (R32[r], 1 << bit, R8[r])
        else:
            asm = 'bt %s, %d; setb %s' % (R[r], bit, R8[r])
        f.append((call, asm))
    # B.4: x86-64 AVX vector forms (256-bit ymm registers, 4 f64 lanes).
    for x, a, b in [(0, 1, 2), (3, 4, 5)]:
        for op, asm in [('addpd', 'vaddpd'), ('subpd', 'vsubpd'), ('mulpd', 'vmulpd')]:
            f.append(('x64_v_%s(&mut e, %d, %d, %d)' % (op, x, a, b), '%s ymm%d, ymm%d, ymm%d' % (asm, x, a, b)))
        f.append(('x64_v_haddpd(&mut e, %d, %d, %d)' % (x, a, b), 'vhaddpd ymm%d, ymm%d, ymm%d' % (x, a, b)))
    for x in [0, 4]:
        f.append(('x64_v_load(&mut e, %d, %d)' % (x, x * 32), 'vmovapd ymm%d, [rsp + %d]' % (x, x * 32)))
        f.append(('x64_v_store(&mut e, %d, %d)' % (x, x * 32), 'vmovapd [rsp + %d], ymm%d' % (x * 32, x)))
    return f


PROGRAM_HEAD = '''// Generated by scripts/enc-oracle.py: each line is "arch|word" for one form.
use core;
use vec;
use string;
use compiler::nat_enc;

fn hex(v: i64) -> str {
    var digits: str = "0123456789abcdef";
    var out: str = "";
    var i: i64 = 7;
    while i >= 0 {
        var d: i64 = (v >> (i * 4)) & 15;
        out = out + str_slice(digits, d, d + 1);
        i = i - 1;
    }
    return out;
}

fn word(e: &NatEnc) -> str {
    var w: i64 = e.code.get(0) | (e.code.get(1) << 8) | (e.code.get(2) << 16) | (e.code.get(3) << 24);
    var n: str = int_to_str(e.code.len() / 4);
    return hex(w) + " " + n;
}

fn bytes(e: &NatEnc) -> str {
    var out: str = "";
    var i: i64 = 0;
    while i < e.code.len() {
        out = out + str_slice(hex(e.code.get(i)), 6, 8);
        i = i + 1;
    }
    return out + " " + int_to_str(e.code.len());
}

fn main() -> i64 {
    var e: NatEnc = NatEnc_new();
'''


def elf_sections(path):
    """ELF section name -> exact bytes (before any linker padding)."""
    data = open(path, 'rb').read()
    shoff = struct.unpack_from('<Q', data, 0x28)[0]
    shentsize, shnum, shstrndx = struct.unpack_from('<HHH', data, 0x3A)
    def sh(i):
        return struct.unpack_from('<IIQQQQIIQQ', data, shoff + i * shentsize)
    strtab = sh(shstrndx)
    out = {}
    for i in range(shnum):
        s = sh(i)
        name_off = strtab[4] + s[0]
        name = data[name_off:data.index(b'\0', name_off)].decode()
        out[name] = data[s[4]:s[4] + s[5]]
    return out


def elf_text(path):
    sections = elf_sections(path)
    if '.text' not in sections:
        raise SystemExit('no .text in ' + path)
    return sections['.text']


# --- FC96: pe_ir's encoders (compiler/pe_ir_enc.fd, the default Windows
# `emit`) against the same assembler. `--pe` runs these forms alone.
# A form whose bytes differ from clang's only by a REX prefix with no bit
# set (0x40, which changes nothing outside the byte registers) is counted
# as "longer", not as a mismatch; --strict counts it too.
PE_R = ['rax', 'rcx', 'rdx', 'rbx', 'rsp', 'rbp', 'rsi', 'rdi', 'r8', 'r9', 'r10', 'r11', 'r12', 'r13', 'r14', 'r15']
PE_R32 = ['eax', 'ecx', 'edx', 'ebx', 'esp', 'ebp', 'esi', 'edi', 'r8d', 'r9d', 'r10d', 'r11d', 'r12d', 'r13d', 'r14d', 'r15d']
PE_R16 = ['ax', 'cx', 'dx', 'bx', 'sp', 'bp', 'si', 'di', 'r8w', 'r9w', 'r10w', 'r11w', 'r12w', 'r13w', 'r14w', 'r15w']
PE_R8 = ['al', 'cl', 'dl', 'bl', 'spl', 'bpl', 'sil', 'dil', 'r8b', 'r9b', 'r10b', 'r11b', 'r12b', 'r13b', 'r14b', 'r15b']
PE_CC = {'o': 0, 'no': 1, 'b': 2, 'ae': 3, 'e': 4, 'ne': 5, 'be': 6, 'a': 7, 's': 8, 'ns': 9, 'l': 12, 'ge': 13, 'le': 14, 'g': 15}


def pe_forms():
    R, R32, R16, R8 = PE_R, PE_R32, PE_R16, PE_R8
    f = []
    f.append(('PeirEnc_ret(&mut e)', 'ret'))
    f.append(('PeirEnc_nop(&mut e)', 'nop'))
    f.append(('PeirEnc_ud2(&mut e)', 'ud2'))
    f.append(('PeirEnc_cqo(&mut e)', 'cqo'))
    for r in [0, 3, 5, 7, 8, 12, 13, 15]:
        f.append(('PeirEnc_push(&mut e, %d)' % r, 'push %s' % R[r]))
        f.append(('PeirEnc_pop(&mut e, %d)' % r, 'pop %s' % R[r]))
        f.append(('PeirEnc_call_reg(&mut e, %d)' % r, 'call %s' % R[r]))
        for op in ['not', 'neg', 'inc', 'dec', 'mul', 'idiv']:
            fn = {'idiv': 'idiv_r', 'mul': 'mul_r'}.get(op, op + '_r')
            f.append(('PeirEnc_%s(&mut e, %d)' % (fn, r), '%s %s' % (op, R[r])))
        f.append(('PeirEnc_div_rr(&mut e, %d)' % r, 'div %s' % R[r]))
        for op in ['shl', 'shr', 'sar']:
            f.append(('PeirEnc_%s_cl(&mut e, %d)' % (op, r), '%s %s, cl' % (op, R[r])))
        f.append(('PeirEnc_shl_r_i8(&mut e, %d, 5)' % r, 'shl %s, 5' % R[r]))
        f.append(('PeirEnc_xor_self(&mut e, %d)' % r, 'xor %s, %s' % (R[r], R[r])))
        for v in [0, 1, 0x7FFFFFFF, 0xFFFFFFFF, -1, -2147483648, 0x123456789]:
            if 0 <= v <= 0xFFFFFFFF:
                asm = 'mov %s, %d' % (R32[r], v)
            elif -2147483648 <= v <= 2147483647:
                asm = 'mov %s, %d' % (R[r], v)
            else:
                asm = 'movabs %s, %d' % (R[r], v)
            f.append(('PeirEnc_mov_imm(&mut e, %d, %d)' % (r, v), asm))
        f.append(('PeirEnc_mov_imm64(&mut e, %d, 81985529216486895)' % r, 'movabs %s, 81985529216486895' % R[r]))
        f.append(('PeirEnc_mov_imm32(&mut e, %d, -7)' % r, 'mov %s, -7' % R[r]))
        for imm in [5, -128, 127, 128, -129, 100000]:
            f.append(('PeirEnc_cmp_r_imm(&mut e, %d, %d)' % (r, imm), 'cmp %s, %d' % (R[r], imm)))
            f.append(('PeirEnc_add_r_imm(&mut e, %d, %d)' % (r, imm), 'add %s, %d' % (R[r], imm)))
        f.append(('PeirEnc_add_r_i32(&mut e, %d, 300)' % r, 'add %s, 300' % R[r]))
        f.append(('PeirEnc_imul_r_i32(&mut e, %d, 1000)' % r, 'imul %s, %s, 1000' % (R[r], R[r])))
        for cname, cc in PE_CC.items():
            if r in (0, 6, 12):
                f.append(('PeirEnc_setcc_r(&mut e, %d, %d)' % (cc, r), 'set%s %s' % (cname, R8[r])))
        f.append(('PeirEnc_cmp_r8_i8(&mut e, %d, 34)' % r, 'cmp %s, 34' % R8[r]))
    for d, s in [(0, 1), (3, 0), (7, 6), (8, 2), (1, 9), (12, 13), (15, 4), (5, 14)]:
        for op in ['add', 'sub', 'and', 'or', 'xor']:
            f.append(('PeirEnc_%s_rr(&mut e, %d, %d)' % (op, d, s), '%s %s, %s' % (op, R[d], R[s])))
        f.append(('PeirEnc_mov_rr(&mut e, %d, %d)' % (d, s), 'mov %s, %s' % (R[d], R[s])))
        f.append(('PeirEnc_mov_r32_r32(&mut e, %d, %d)' % (d, s), 'mov %s, %s' % (R32[d], R32[s])))
        f.append(('PeirEnc_imul_rr(&mut e, %d, %d)' % (d, s), 'imul %s, %s' % (R[d], R[s])))
        # 3B /r: clang's register/register form uses the register operand first.
        # ({load} is a disassembler annotation, not syntax clang accepts.)
        f.append(('PeirEnc_cmp_rr(&mut e, %d, %d)' % (d, s), 'cmp %s, %s' % (R[d], R[s])))
        f.append(('PeirEnc_test_rr(&mut e, %d, %d)' % (d, s), 'test %s, %s' % (R[d], R[s])))
        f.append(('PeirEnc_movzx_r32_r8(&mut e, %d, %d)' % (d, s), 'movzx %s, %s' % (R32[d], R8[s])))
        f.append(('PeirEnc_movzx_r32_r16(&mut e, %d, %d)' % (d, s), 'movzx %s, %s' % (R32[d], R16[s])))
        f.append(('PeirEnc_movsx_r64_r8(&mut e, %d, %d)' % (d, s), 'movsx %s, %s' % (R[d], R8[s])))
        f.append(('PeirEnc_movsx_r64_r16(&mut e, %d, %d)' % (d, s), 'movsx %s, %s' % (R[d], R16[s])))
        f.append(('PeirEnc_movsxd_rr(&mut e, %d, %d)' % (d, s), 'movsxd %s, %s' % (R[d], R32[s])))
        for imm in [3, -100, 1000]:
            f.append(('PeirEnc_imul_r_r_imm(&mut e, %d, %d, %d)' % (d, s, imm), 'imul %s, %s, %d' % (R[d], R[s], imm)))
    # memory operands: base registers with the special cases (rsp/r12 need a
    # SIB byte, rbp/r13 a displacement); no disp 0 (pe_ir always writes a
    # displacement byte there, clang none: the same instruction)
    for d, b in [(0, 3), (1, 4), (2, 5), (8, 12), (9, 13), (15, 0), (6, 7)]:
        for disp in [8, -16, 127, -128, 128, 4096, -4096]:
            f.append(('PeirEnc_mov_reg_mem_disp(&mut e, %d, %d, %d)' % (d, b, disp), 'mov %s, qword ptr [%s%+d]' % (R[d], R[b], disp)))
            f.append(('PeirEnc_mov_mem_disp_reg(&mut e, %d, %d, %d)' % (b, disp, d), 'mov qword ptr [%s%+d], %s' % (R[b], disp, R[d])))
            f.append(('PeirEnc_mov_mem_disp_reg32(&mut e, %d, %d, %d)' % (b, disp, d), 'mov dword ptr [%s%+d], %s' % (R[b], disp, R32[d])))
            f.append(('PeirEnc_lea_base_disp(&mut e, %d, %d, %d)' % (d, b, disp), 'lea %s, [%s%+d]' % (R[d], R[b], disp)))
        f.append(('PeirEnc_mov_reg_ptr(&mut e, %d, %d)' % (d, b), 'mov %s, qword ptr [%s]' % (R[d], R[b])))
        f.append(('PeirEnc_mov_ptr_reg(&mut e, %d, %d)' % (b, d), 'mov qword ptr [%s], %s' % (R[b], R[d])))
    for d, b, i in [(0, 3, 1), (2, 5, 6), (8, 13, 9), (7, 12, 15), (11, 0, 10)]:
        f.append(('PeirEnc_mov_reg_mem_idx(&mut e, %d, %d, %d)' % (d, b, i), 'mov %s, qword ptr [%s+%s]' % (R[d], R[b], R[i])))
        f.append(('PeirEnc_mov_mem_idx_reg(&mut e, %d, %d, %d)' % (b, i, d), 'mov qword ptr [%s+%s], %s' % (R[b], R[i], R[d])))
        for sc in range(4):
            f.append(('PeirEnc_lea_base_index(&mut e, %d, %d, %d, %d)' % (d, b, i, sc), 'lea %s, [%s+%s*%d]' % (R[d], R[b], R[i], 1 << sc)))
    for v in [8, 120, 127]:
        f.append(('PeirEnc_sub_rsp_i8(&mut e, %d)' % v, 'sub rsp, %d' % v))
        f.append(('PeirEnc_add_rsp_i8(&mut e, %d)' % v, 'add rsp, %d' % v))
    for v in [128, 4096, 1048576]:
        f.append(('PeirEnc_sub_rsp_i32(&mut e, %d)' % v, 'sub rsp, %d' % v))
        f.append(('PeirEnc_add_rsp_i32(&mut e, %d)' % v, 'add rsp, %d' % v))
    # SSE scalar forms
    for d, s in [(0, 1), (2, 9), (10, 3), (15, 14), (7, 7)]:
        for op in ['addsd', 'subsd', 'mulsd', 'divsd', 'sqrtsd', 'addss', 'subss', 'mulss', 'divss']:
            f.append(('PeirEnc_%s(&mut e, %d, %d)' % (op, d, s), '%s xmm%d, xmm%d' % (op, d, s)))
        f.append(('PeirEnc_xorpd_xmm_xmm(&mut e, %d, %d)' % (d, s), 'xorpd xmm%d, xmm%d' % (d, s)))
        f.append(('PeirEnc_ucomisd(&mut e, %d, %d)' % (d, s), 'ucomisd xmm%d, xmm%d' % (d, s)))
        f.append(('PeirEnc_ucomiss(&mut e, %d, %d)' % (d, s), 'ucomiss xmm%d, xmm%d' % (d, s)))
    for x, r in [(0, 0), (1, 9), (12, 3), (15, 15)]:
        f.append(('PeirEnc_movq_xmm_r64(&mut e, %d, %d)' % (x, r), 'movq xmm%d, %s' % (x, R[r])))
        f.append(('PeirEnc_movq_r64_xmm(&mut e, %d, %d)' % (r, x), 'movq %s, xmm%d' % (R[r], x)))
        f.append(('PeirEnc_cvtsi2sd_r64(&mut e, %d, %d)' % (x, r), 'cvtsi2sd xmm%d, %s' % (x, R[r])))
        f.append(('PeirEnc_cvttsd2si_r64(&mut e, %d, %d)' % (r, x), 'cvttsd2si %s, xmm%d' % (R[r], x)))
    # rbp-relative loads and stores of floats (frame slots)
    for x in [0, 9]:
        for disp in [-8, -200]:
            f.append(('PeirEnc_movsd_xmm_mem_rbp(&mut e, %d, %d)' % (x, disp), 'movsd xmm%d, qword ptr [rbp%+d]' % (x, disp)))
            f.append(('PeirEnc_movsd_mem_rbp_xmm(&mut e, %d, %d)' % (disp, x), 'movsd qword ptr [rbp%+d], xmm%d' % (disp, x)))
    return f


PE_PROGRAM_HEAD = '''// Generated by scripts/enc-oracle.py --pe (FC96): "pe|<bytes> <count>".
use core;
use vec;
use string;
use compiler::pe_ir_enc;

fn hex2(v: i64) -> str {
    var digits: str = "0123456789abcdef";
    return str_slice(digits, (v >> 4) & 15, ((v >> 4) & 15) + 1) + str_slice(digits, v & 15, (v & 15) + 1);
}

fn bytes(e: &PeirEnc) -> str {
    var out: str = "";
    var i: i64 = 0;
    while i < e.code.len() {
        out = out + hex2(e.code.get(i));
        i = i + 1;
    }
    return out + " " + int_to_str(e.code.len());
}

fn main() -> i64 {
    var e: PeirEnc = PeirEnc_new();
'''


def pe_main(args):
    """FC96: every form of pe_forms() through PeirEnc_* and through clang."""
    out = os.path.join('build', 'enc-oracle')
    os.makedirs(out, exist_ok=True)
    forms = pe_forms()
    prog = [PE_PROGRAM_HEAD]
    for call, _ in forms:
        prog.append('    e = PeirEnc_new(); %s; print("pe|" + bytes(&e) + "\\n");\n' % call)
    prog.append('    return 0;\n}\n')
    src = os.path.join(out, 'oracle_pe.fd')
    open(src, 'w', newline='\n').write(''.join(prog))
    r = subprocess.run([args.fid, 'run', src], capture_output=True, text=True)
    lines = [l for l in r.stdout.splitlines() if l.startswith('pe|')]
    if len(lines) != len(forms):
        sys.stderr.write(r.stdout[-2000:] + r.stderr[-2000:])
        raise SystemExit('the pe_ir encoder program printed %d of %d forms' % (len(lines), len(forms)))
    s_path = os.path.join(out, 'pe.s')
    o_path = os.path.join(out, 'pe.o')
    with open(s_path, 'w', newline='\n') as fh:
        fh.write('.intel_syntax noprefix\n')
        for i, (_, asm) in enumerate(forms):
            # Keep each form in its own section: .p2align adds variable NOP
            # padding, so byte offsets in .text are not instruction offsets.
            fh.write('.section .text.f%d,"ax"\n%s\n' % (i, asm))
    r3 = subprocess.run([args.zig, 'cc', '-target', 'x86_64-linux-musl', '-c', s_path, '-o', o_path],
                        capture_output=True, text=True)
    if r3.returncode != 0:
        sys.stderr.write(r3.stderr)
        raise SystemExit('the assembler refused ' + s_path)
    sections = elf_sections(o_path)
    bad = longer = 0
    for i, ((call, asm), line) in enumerate(zip(forms, lines)):
        hexb, n = line.split('|')[1].split()
        ob = bytes.fromhex(hexb)
        theirs = sections.get('.text.f%d' % i, b'')
        if theirs == ob:
            continue
        # an empty REX (0x40) in front of what clang wrote, before or after
        # a legacy prefix (66, F2, F3): the same instruction, one byte longer
        plain = ob.replace(b'\x40', b'', 1) if ob[:1] == b'\x40' or ob[1:2] == b'\x40' else None
        if plain == theirs and not args.strict:
            longer += 1
            print('longer   pe   %-40s ours %s  clang %s (an empty REX)   %s' % (asm, ob.hex(), theirs.hex(), call))
            continue
        bad += 1
        print('MISMATCH pe   %-40s ours %s  clang %s   %s' % (asm, ob.hex(), theirs.hex(), call))
    print('%d pe_ir forms, %d mismatches, %d one byte longer (an empty REX)' % (len(forms), bad, longer))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fid', default='release/fid.exe' if os.name == 'nt' else 'release/fid')
    ap.add_argument('--zig', default='zig')
    ap.add_argument('--pe', action='store_true', help="pe_ir's encoders only (FC96)")
    ap.add_argument('--strict', action='store_true', help='--pe: an empty REX prefix counts as a mismatch')
    args = ap.parse_args()
    if args.pe:
        return pe_main(args)
    out = os.path.join('build', 'enc-oracle')
    os.makedirs(out, exist_ok=True)
    forms = [('a64', c, a) for c, a in a64_forms()] + [('rv', c, a) for c, a in rv_forms()] \
        + [('x64', c, a) for c, a in x64_forms()]
    prog = [PROGRAM_HEAD]
    for arch, call, _ in forms:
        fn = 'bytes' if arch == 'x64' else 'word'
        prog.append('    e = NatEnc_new(); %s; print("%s|" + %s(&e) + "\\n");\n' % (call, arch, fn))
    prog.append('    return 0;\n}\n')
    src = os.path.join(out, 'oracle.fd')
    open(src, 'w', newline='\n').write(''.join(prog))
    r = subprocess.run([args.fid, 'run', src], capture_output=True, text=True)
    lines = [l for l in r.stdout.splitlines() if '|' in l]
    if len(lines) != len(forms):
        sys.stderr.write(r.stdout[-2000:] + r.stderr[-2000:])
        raise SystemExit('the encoder program printed %d of %d words' % (len(lines), len(forms)))
    ours = {}
    for (arch, call, asm), line in zip(forms, lines):
        hexw, nwords = line.split('|')[1].split()
        if arch == 'x64':
            ours.setdefault(arch, []).append((call, asm, bytes.fromhex(hexw), int(nwords)))
        else:
            ours.setdefault(arch, []).append((call, asm, int(hexw, 16), int(nwords)))
    bad = 0
    total = 0
    for arch, target, head in [('a64', 'aarch64-linux-musl', '.text\n'),
                               ('rv', 'riscv64-linux-musl', '.text\n.option norvc\n')]:
        s_path = os.path.join(out, arch + '.s')
        o_path = os.path.join(out, arch + '.o')
        with open(s_path, 'w', newline='\n') as fh:
            fh.write(head)
            for _, asm, _, _ in ours[arch]:
                fh.write(asm + '\n')
        cmd = [args.zig, 'cc', '-target', target, '-c', s_path, '-o', o_path]
        r2 = subprocess.run(cmd, capture_output=True, text=True)
        if r2.returncode != 0:
            sys.stderr.write(r2.stderr)
            raise SystemExit('the assembler refused ' + s_path)
        text = elf_text(o_path)
        for i, (call, asm, w, nwords) in enumerate(ours[arch]):
            total += 1
            theirs = struct.unpack_from('<I', text, 4 * i)[0] if 4 * i + 4 <= len(text) else -1
            if nwords != 1 or theirs != w:
                bad += 1
                print('MISMATCH %-4s %-40s ours %08x (%d words)  clang %08x   %s' % (arch, asm, w, nwords, theirs, call))
    # x86-64: one exact ELF section per instruction, without alignment NOPs.
    s_path = os.path.join(out, 'x64.s')
    o_path = os.path.join(out, 'x64.o')
    with open(s_path, 'w', newline='\n') as fh:
        fh.write('.intel_syntax noprefix\n')
        for i, (_, asm, _, _) in enumerate(ours['x64']):
            fh.write('.section .text.f%d,"ax"\n%s\n' % (i, asm))
    r3 = subprocess.run([args.zig, 'cc', '-target', 'x86_64-linux-musl', '-c', s_path, '-o', o_path],
                        capture_output=True, text=True)
    if r3.returncode != 0:
        sys.stderr.write(r3.stderr)
        raise SystemExit('the assembler refused ' + s_path)
    sections = elf_sections(o_path)
    for i, (call, asm, ob, n) in enumerate(ours['x64']):
        total += 1
        theirs = sections.get('.text.f%d' % i, b'')
        if theirs != ob:
            bad += 1
            print('MISMATCH x64  %-40s ours %s  clang %s   %s' % (asm, ob.hex(), theirs.hex(), call))
    print('%d forms, %d mismatches' % (total, bad))
    return bad


if __name__ == '__main__':
    sys.exit(min(main(), 125))

#!/usr/bin/env python3
"""Independent ELF64 reader for the XT53/XT65 writer-unit fixtures."""
from pathlib import Path
import struct

PT_LOAD = 1
PT_DYNAMIC = 2
PT_INTERP = 3
PT_PHDR = 6
DT_NULL = 0
DT_NEEDED = 1
DT_STRTAB = 5
DT_STRSZ = 10
DT_RELA = 7
DT_RELASZ = 8
DT_RELAENT = 9
DT_TEXTREL = 22
DT_FLAGS_1 = 0x6FFFFFFB
DF_1_PIE = 0x08000000
R_AARCH64_GLOB_DAT = 1025
SHT_STRTAB = 3
SHT_DYNAMIC = 6
SHF_ALLOC = 2


def u16(b, o): return struct.unpack_from('<H', b, o)[0]
def u64(b, o): return struct.unpack_from('<Q', b, o)[0]


def inspect(path, expected_interp, expected_libs, android=False, sections=False):
    b = Path(path).read_bytes()
    assert b[:4] == b'\x7fELF' and b[4] == 2 and b[5] == 1, path
    assert u16(b, 16) == 3, f'{path}: dynamic image must be ET_DYN'
    assert u16(b, 18) == 183, f'{path}: expected AArch64'
    phoff, phentsize, phnum = u64(b, 32), u16(b, 54), u16(b, 56)
    ph = []
    for i in range(phnum):
        o = phoff + i * phentsize
        ph.append(struct.unpack_from('<IIQQQQQQ', b, o))
    types = [p[0] for p in ph]
    assert PT_PHDR in types, f'{path}: no PT_PHDR'
    ip = next(p for p in ph if p[0] == PT_INTERP)
    interp = b[ip[2]:ip[2] + ip[5]].split(b'\0', 1)[0].decode()
    assert interp == expected_interp, (path, interp)
    dp = next(p for p in ph if p[0] == PT_DYNAMIC)
    dyn = {}
    needed_offsets = []
    for o in range(dp[2], dp[2] + dp[5], 16):
        tag, val = struct.unpack_from('<QQ', b, o)
        if tag == DT_NULL: break
        dyn[tag] = val
        if tag == DT_NEEDED: needed_offsets.append(val)
    assert DT_TEXTREL not in dyn, f'{path}: TEXTREL is forbidden'
    assert DT_RELAENT in dyn and dyn[DT_RELAENT] == 24

    def vaddr(va):
        for p in ph:
            if p[0] == PT_LOAD and p[3] <= va < p[3] + p[5]:
                return p[2] + va - p[3]
        raise AssertionError(f'{path}: unmapped virtual address {va:#x}')

    strings_off = vaddr(dyn[DT_STRTAB])
    strings_size = dyn[DT_STRSZ]
    assert strings_size > 1 and strings_off + strings_size <= len(b)
    strings = b[strings_off:strings_off + strings_size]
    assert strings[0] == 0 and strings[-1] == 0, f'{path}: unterminated dynamic string table'
    def cstr(o): return strings[o:].split(b'\0', 1)[0].decode()
    needed = [cstr(o) for o in needed_offsets]
    for lib in expected_libs:
        assert lib in needed, f'{path}: {lib} absent from {needed}'
    rela = b[vaddr(dyn[DT_RELA]):vaddr(dyn[DT_RELA]) + dyn[DT_RELASZ]]
    assert len(rela) % 24 == 0 and rela
    reltypes = [struct.unpack_from('<Q', rela, o + 8)[0] & 0xffffffff for o in range(0, len(rela), 24)]
    assert reltypes == [R_AARCH64_GLOB_DAT] * len(reltypes), (path, reltypes)
    if android:
        assert dyn.get(DT_FLAGS_1, 0) & DF_1_PIE, f'{path}: DF_1_PIE absent'
    if sections:
        shoff = u64(b, 40)
        shentsize, shnum, shstrndx = u16(b, 58), u16(b, 60), u16(b, 62)
        assert shoff and shentsize == 64 and shstrndx < shnum, f'{path}: bad section table'
        sh = [struct.unpack_from('<IIQQQQIIQQ', b, shoff + i * shentsize)
              for i in range(shnum)]
        shstr = sh[shstrndx]
        shnames = b[shstr[4]:shstr[4] + shstr[5]]
        def shname(s): return shnames[s[0]:].split(b'\0', 1)[0].decode()
        by_name = {shname(s): (i, s) for i, s in enumerate(sh)}
        assert '.dynstr' in by_name and '.dynamic' in by_name, f'{path}: dynamic sections absent'
        ds_i, ds = by_name['.dynstr']
        assert ds[1] == SHT_STRTAB and ds[2] & SHF_ALLOC
        assert ds[3] == dyn[DT_STRTAB], f'{path}: .dynstr address differs from DT_STRTAB'
        assert ds[4] == strings_off, f'{path}: .dynstr file offset is not its PT_LOAD mapping'
        assert ds[5] == strings_size, f'{path}: .dynstr size differs from DT_STRSZ'
        assert b[ds[4]:ds[4] + ds[5]] == strings
        dd_i, dd = by_name['.dynamic']
        assert dd[1] == SHT_DYNAMIC and dd[6] == ds_i, f'{path}: .dynamic sh_link is not .dynstr'
        assert dd[3] == dp[3] and dd[4] == dp[2] and dd[5] == dp[5], f'{path}: .dynamic differs from PT_DYNAMIC'
    suffix = '; .dynstr placement ok' if sections else ''
    print(f'ok {Path(path).name}: {interp}; {", ".join(needed)}; {len(reltypes)} GLOB_DAT; no TEXTREL{suffix}')


for path, interp, libs, is_android in [
    ('build/xt53/openbsd-dynamic.elf', '/usr/libexec/ld.so', ['libc.so.104.0'], False),
    ('build/xt53/android-dynamic.elf', '/system/bin/linker64',
     ['libc.so', 'libm.so', 'libdl.so', 'liblog.so'], True),
]:
    inspect(path, interp, libs, android=is_android)
    inspect(path + '.debug', interp, libs, android=is_android, sections=True)
print('xt53/xt65 independent ELF reader ok (segments + .dynstr section placement)')

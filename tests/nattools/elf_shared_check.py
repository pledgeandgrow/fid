#!/usr/bin/env python3
"""XT69 check: a shared library written by `fid build --shared` is one a
dynamic linker can load (compiler/nat_obj.fd nat_elf_shared).

    fid build tests/nattools/xt69_shared.fd --shared --target aarch64-linux -o libxt69.so
    python3 tests/nattools/elf_shared_check.py libxt69.so xt69_add xt69_sum_to

Reads the file as the dynamic linker does, from the program headers and
PT_DYNAMIC alone, then checks that the section headers say the same.
Checks that
  - it is a 64-bit little-endian ET_DYN with e_entry 0 and no PT_INTERP;
  - the PT_LOAD segments are in order, do not overlap, have p_vaddr
    congruent to p_offset, and none is both writable and executable;
  - PT_DYNAMIC lies in a writable PT_LOAD and holds DT_HASH, DT_STRTAB,
    DT_SYMTAB, DT_STRSZ, DT_SYMENT 24, DT_SONAME, and no DT_TEXTREL;
  - every exported symbol is STB_GLOBAL STT_FUNC, defined, its value inside
    the executable PT_LOAD; every name given on the command line is found
    through the DT_HASH table (the System V hash, as dlsym looks it up);
    a name given as `!name` must not be found;
  - the first DT_RELACOUNT relocations are R_*_RELATIVE, each at an
    8-aligned address of a writable PT_LOAD with an addend inside the
    image; the rest are GLOB_DAT (R_RISCV_64 on RISC-V) against an
    undefined symbol, in a writable PT_LOAD; an image with undefined
    symbols has DT_NEEDED; every word of DT_INIT_ARRAY is a function of the
    executable segment with a RELATIVE relocation;
  - the section headers exist, .dynamic's matches PT_DYNAMIC and its
    sh_link is the string table DT_STRTAB names, .dynsym and .hash match
    DT_SYMTAB and DT_HASH (Android's linker needs the section headers).
`--needed <lib>` requires a DT_NEEDED entry, `--soname <name>` the
DT_SONAME, `--note <owner>` a PT_NOTE of that owner (Android).
Prints a summary; exit 0 when every check holds."""
import struct
import sys

MACH = {62: 'x86_64', 183: 'aarch64', 243: 'riscv64'}
RELATIVE = {62: 8, 183: 1027, 243: 3}
GLOB_DAT = {62: 6, 183: 1025, 243: 2}


def elf_hash(name):
    h = 0
    for c in name.encode():
        h = ((h << 4) + c) & 0xFFFFFFFF
        g = h & 0xF0000000
        if g:
            h ^= g >> 24
        h &= ~g & 0xFFFFFFFF
    return h


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    path = args[0]
    want, absent, needed, soname, note_owner = [], [], [], None, None
    i = 1
    while i < len(args):
        a = args[i]
        if a == '--needed':
            needed.append(args[i + 1]); i += 2
        elif a == '--soname':
            soname = args[i + 1]; i += 2
        elif a == '--note':
            note_owner = args[i + 1]; i += 2
        elif a.startswith('!'):
            absent.append(a[1:]); i += 1
        else:
            want.append(a); i += 1
    d = open(path, 'rb').read()
    errs = []

    def bad(msg):
        errs.append(msg)

    if d[:6] != b'\x7fELF\x02\x01':
        print('FAIL: %s is not a 64-bit little-endian ELF' % path)
        return 1
    etype, mach = struct.unpack_from('<HH', d, 16)
    entry, phoff, shoff = struct.unpack_from('<QQQ', d, 24)
    phentsize, phnum, shentsize, shnum, shstrndx = struct.unpack_from('<HHHHH', d, 54)
    if etype != 3:
        bad('e_type %d, not ET_DYN' % etype)
    if entry != 0:
        bad('e_entry 0x%x, not 0' % entry)
    if mach not in MACH:
        bad('e_machine %d' % mach)
    loads, dyn, notes = [], None, []
    for k in range(phnum):
        ptype, flags, off, vaddr, paddr, filesz, memsz, align = struct.unpack_from('<IIQQQQQQ', d, phoff + k * phentsize)
        if ptype == 1:
            loads.append((vaddr, memsz, off, filesz, flags, align))
        elif ptype == 2:
            dyn = (vaddr, memsz, off, filesz)
        elif ptype == 3:
            bad('PT_INTERP in a shared library')
        elif ptype == 4:
            notes.append((off, filesz))
    last_end = 0
    for (vaddr, memsz, off, filesz, flags, align) in loads:
        if vaddr < last_end:
            bad('PT_LOAD at 0x%x overlaps the one before' % vaddr)
        last_end = vaddr + memsz
        if align and (vaddr - off) % align:
            bad('PT_LOAD at 0x%x: p_vaddr and p_offset differ modulo p_align' % vaddr)
        if (flags & 3) == 3:
            bad('PT_LOAD at 0x%x is writable and executable' % vaddr)
        if off + filesz > len(d):
            bad('PT_LOAD at 0x%x runs past the file' % vaddr)

    def seg_of(addr):
        for s in loads:
            if s[0] <= addr < s[0] + s[1]:
                return s
        return None

    def off_of(addr):
        s = seg_of(addr)
        if s is None or addr - s[0] >= s[3]:
            raise ValueError('address 0x%x is in no PT_LOAD' % addr)
        return addr - s[0] + s[2]

    def writable(addr):
        s = seg_of(addr)
        return s is not None and (s[4] & 2) != 0

    def executable(addr):
        s = seg_of(addr)
        return s is not None and (s[4] & 1) != 0

    if dyn is None:
        print('FAIL: no PT_DYNAMIC')
        return 1
    if not writable(dyn[0]):
        bad('PT_DYNAMIC is not in a writable PT_LOAD')
    tags = {}
    need_offs = []
    at = dyn[2]
    while at < dyn[2] + dyn[3]:
        tag, val = struct.unpack_from('<QQ', d, at)
        at += 16
        if tag == 0:
            break
        if tag == 1:
            need_offs.append(val)
        else:
            tags[tag] = val
    for t, nm in ((4, 'DT_HASH'), (5, 'DT_STRTAB'), (6, 'DT_SYMTAB'), (10, 'DT_STRSZ'), (11, 'DT_SYMENT')):
        if t not in tags:
            bad('no ' + nm)
    if errs:
        for e in errs:
            print('FAIL: ' + e)
        return 1
    if tags[11] != 24:
        bad('DT_SYMENT %d' % tags[11])
    if 22 in tags:
        bad('DT_TEXTREL')
    stroff = off_of(tags[5])

    def dstr(o):
        if o >= tags[10]:
            raise ValueError('string offset %d past DT_STRSZ' % o)
        end = d.index(b'\0', stroff + o)
        return d[stroff + o:end].decode('latin-1')

    libs = [dstr(o) for o in need_offs]
    so = dstr(tags[14]) if 14 in tags else None
    if so is None:
        bad('no DT_SONAME')
    if soname is not None and so != soname:
        bad('DT_SONAME %r, expected %r' % (so, soname))
    for n in needed:
        if n not in libs:
            bad('no DT_NEEDED %s (has %s)' % (n, ', '.join(libs) or 'none'))
    # the hash table gives the number of symbols
    hoff = off_of(tags[4])
    nbucket, nchain = struct.unpack_from('<II', d, hoff)
    buckets = struct.unpack_from('<%dI' % nbucket, d, hoff + 8)
    chains = struct.unpack_from('<%dI' % nchain, d, hoff + 8 + 4 * nbucket)
    symoff = off_of(tags[6])
    syms = []
    for k in range(nchain):
        name, info, other, shndx, value, size = struct.unpack_from('<IBBHQQ', d, symoff + 24 * k)
        syms.append((dstr(name), info, shndx, value))
    exports = [s for s in syms[1:] if s[2] != 0]
    undefs = [s for s in syms[1:] if s[2] == 0]
    for (nm, info, shndx, value) in exports:
        if info != 0x12:
            bad('symbol %s: st_info 0x%x, not STB_GLOBAL STT_FUNC' % (nm, info))
        if not executable(value):
            bad('symbol %s: value 0x%x is not in the executable segment' % (nm, value))
    if undefs and not libs:
        bad('undefined symbols but no DT_NEEDED')

    def lookup(nm):
        k = buckets[elf_hash(nm) % nbucket]
        steps = 0
        while k != 0 and steps <= nchain:
            if syms[k][0] == nm and syms[k][2] != 0:
                return syms[k]
            k = chains[k]
            steps += 1
        return None

    for (nm, info, shndx, value) in exports:
        if lookup(nm) is None:
            bad('symbol %s is not reachable through DT_HASH' % nm)
    for nm in want:
        if lookup(nm) is None:
            bad('symbol %s: not found through DT_HASH' % nm)
    for nm in absent:
        if lookup(nm) is not None:
            bad('symbol %s is exported' % nm)
    # relocations
    nrel = nglob = 0
    relative_at = set()
    image_end = last_end
    if 7 in tags:
        if tags.get(9) != 24:
            bad('DT_RELAENT %r' % tags.get(9))
        roff = off_of(tags[7])
        total = tags.get(8, 0) // 24
        relcount = tags.get(0x6FFFFFF9, 0)
        seen = relative_at
        for k in range(total):
            r_off, r_info, r_add = struct.unpack_from('<QQq', d, roff + 24 * k)
            rtype, rsym = r_info & 0xFFFFFFFF, r_info >> 32
            if r_off in seen:
                bad('two relocations at 0x%x' % r_off)
            seen.add(r_off)
            if r_off % 8 or not writable(r_off) or not writable(r_off + 7):
                bad('relocation %d at 0x%x: not an aligned word of a writable segment' % (k, r_off))
            if k < relcount:
                if rtype != RELATIVE.get(mach) or rsym != 0:
                    bad('relocation %d: type %d symbol %d, expected RELATIVE' % (k, rtype, rsym))
                elif not (0 < r_add < image_end):
                    bad('relocation %d: addend 0x%x outside the image' % (k, r_add))
                elif struct.unpack_from('<Q', d, off_of(r_off))[0] != r_add:
                    bad('relocation %d: the word at 0x%x does not hold its addend' % (k, r_off))
                nrel += 1
            else:
                if rtype != GLOB_DAT.get(mach):
                    bad('relocation %d: type %d, expected GLOB_DAT' % (k, rtype))
                elif not (0 < rsym < nchain) or syms[rsym][2] != 0:
                    bad('relocation %d: symbol %d is not an undefined symbol' % (k, rsym))
                nglob += 1
        if nglob != len(undefs):
            bad('%d GLOB_DAT relocations for %d undefined symbols' % (nglob, len(undefs)))
    elif undefs:
        bad('undefined symbols but no relocations')
    flags = tags.get(30, 0)
    if undefs and not (flags & 8):
        bad('DT_FLAGS has no DF_BIND_NOW')
    # .init_array: each word a function of the executable segment, with a
    # RELATIVE relocation of its own
    inits = []
    if 25 in tags:
        ioff = off_of(tags[25])
        for k in range(tags.get(27, 0) // 8):
            fn = struct.unpack_from('<Q', d, ioff + 8 * k)[0]
            inits.append(fn)
            if not executable(fn):
                bad('.init_array[%d] 0x%x is not in the executable segment' % (k, fn))
            if tags[25] + 8 * k not in relative_at:
                bad('.init_array[%d] has no RELATIVE relocation' % k)
    # section headers
    secs = {}
    if shnum == 0 or shoff == 0:
        bad('no section headers')
    else:
        raw = []
        for k in range(shnum):
            raw.append(struct.unpack_from('<IIQQQQIIQQ', d, shoff + k * shentsize))
        shstr = raw[shstrndx]
        for k, s in enumerate(raw):
            end = d.index(b'\0', shstr[4] + s[0])
            secs[d[shstr[4] + s[0]:end].decode('latin-1')] = (k,) + s
        dsec = secs.get('.dynamic')
        if dsec is None or dsec[2] != 6:
            bad('no .dynamic section of type SHT_DYNAMIC')
        else:
            if dsec[4] != dyn[0] or dsec[5] != dyn[2] or dsec[6] != dyn[3]:
                bad('.dynamic section differs from PT_DYNAMIC')
            link = raw[dsec[7]] if dsec[7] < shnum else None
            if link is None or link[1] != 3 or link[3] != tags[5] or link[5] != tags[10]:
                bad('.dynamic sh_link is not the string table of DT_STRTAB')
        ssec = secs.get('.dynsym')
        if ssec is None or ssec[2] != 11 or ssec[4] != tags[6] or ssec[6] != 24 * nchain:
            bad('.dynsym section differs from DT_SYMTAB')
        hsec = secs.get('.hash')
        if hsec is None or hsec[2] != 5 or hsec[4] != tags[4]:
            bad('.hash section differs from DT_HASH')
        tsec = secs.get('.text')
        if tsec is None or not (tsec[3] & 4):
            bad('no executable .text section')
        else:
            for (nm, info, shndx, value) in exports:
                if shndx != tsec[0] or not (tsec[4] <= value < tsec[4] + tsec[6]):
                    bad('symbol %s is not inside its section .text' % nm)
    if note_owner is not None:
        found = False
        for (off, size) in notes:
            namesz, descsz, ntype = struct.unpack_from('<III', d, off)
            if d[off + 12:off + 12 + namesz].rstrip(b'\0').decode('latin-1') == note_owner:
                found = True
        if not found:
            bad('no PT_NOTE of %s' % note_owner)
    print('%s: %s ET_DYN, %d PT_LOAD, soname %s, needed %s' % (path, MACH.get(mach, '?'), len(loads), so, ', '.join(libs) or 'none'))
    print('  exports (%d): %s' % (len(exports), ' '.join(s[0] for s in exports)))
    print('  imports (%d): %s' % (len(undefs), ' '.join(s[0] for s in undefs) or 'none'))
    print('  relocations: %d RELATIVE, %d GLOB_DAT; .init_array %s; sections: %s' % (nrel, nglob, ' '.join('0x%x' % f for f in inits) or 'none', ' '.join(sorted(secs, key=lambda n: secs[n][0])[1:])))
    if errs:
        for e in errs:
            print('FAIL: ' + e)
        return 1
    print('elf_shared_check: ok')
    return 0


if __name__ == '__main__':
    sys.exit(main())

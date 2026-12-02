#!/usr/bin/env python3
"""Structural check (and dump) of a machine-layer UEFI application:
`fid emit <file> --target aarch64-uefi|riscv64-uefi` (compiler/nat_enc.fd
nat_pe_efi; target roadmap XT14, XT89, XT90). Independent of the compiler:
it reads the bytes with struct only.

    python3 tests/uefi/check_efi_nat.py <image.efi> aarch64|riscv64 [--dump]

Checks what EDK2's PE/COFF loader relies on:
  - MZ, e_lfanew, "PE\\0\\0"; machine 0xAA64 (IMAGE_FILE_MACHINE_ARM64) or
    0x5064 (IMAGE_FILE_MACHINE_RISCV64); PE32+ magic 0x20B; optional
    header 240 bytes; EXECUTABLE_IMAGE, relocations NOT stripped, no DLL
  - subsystem 10 (EFI_APPLICATION); DYNAMIC_BASE; 16 data directories; no
    import table; the base relocation directory is .reloc
  - section alignment 4 KB, file alignment 512, SizeOfImage and
    SizeOfHeaders aligned; sections .text, .data, .reloc in RVA order,
    inside the image and the file, not overlapping; .text execute+read and
    not writable, .data read+write and not executable (EDK2 applies these
    as page attributes), .reloc discardable
  - the entry point inside .text, and its first instructions the UEFI
    entry of nat_ir.fd ng_gen_primitives_uefi (AArch64: sub sp, sp, #192;
    RISC-V: csrrs zero, sstatus, t0 within the first 16 bytes)
  - every base relocation ABSOLUTE (padding) or DIR64 (type 10), blocks of
    4 KB pages in order, each DIR64 slot 8 bytes inside a section and
    holding an address (as linked at ImageBase) inside the image
  - a scan of .data for 8-byte words that look like addresses in the
    image but have no relocation (reported; a failure only with --strict)
With --dump: the headers, sections and relocation blocks.
Exit status 0 when every check passes.
"""
import struct
import sys

MACHINES = {"aarch64": 0xAA64, "riscv64": 0x5064}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    if len(args) < 2 or args[1] not in MACHINES:
        print(__doc__)
        return 2
    path, arch = args[0], args[1]
    dump = "--dump" in flags
    strict = "--strict" in flags
    b = open(path, "rb").read()
    bad = []

    def need(cond, msg):
        if not cond:
            bad.append(msg)
        return cond

    if not need(len(b) >= 512 and b[:2] == b"MZ", "no MZ header"):
        return report(bad)
    lfanew = struct.unpack_from("<I", b, 60)[0]
    if not need(b[lfanew:lfanew + 4] == b"PE\0\0", "no PE signature"):
        return report(bad)
    coff = lfanew + 4
    machine, nsec, _ts, _sym, _nsym, optsize, chars = struct.unpack_from("<HHIIIHH", b, coff)
    need(machine == MACHINES[arch], "machine %#x, not %#x (%s)" % (machine, MACHINES[arch], arch))
    need(optsize == 240, "optional header size %d, not 240" % optsize)
    need(chars & 0x0002, "not EXECUTABLE_IMAGE")
    need(not chars & 0x0001, "RELOCS_STRIPPED set: the firmware could not move it")
    need(not chars & 0x2000, "marked as a DLL")
    opt = coff + 20
    magic = struct.unpack_from("<H", b, opt)[0]
    need(magic == 0x20B, "magic %#x, not PE32+" % magic)
    entry = struct.unpack_from("<I", b, opt + 16)[0]
    image_base = struct.unpack_from("<Q", b, opt + 24)[0]
    salign, falign = struct.unpack_from("<II", b, opt + 32)
    size_of_image, size_of_headers = struct.unpack_from("<II", b, opt + 56)
    subsystem, dllchars = struct.unpack_from("<HH", b, opt + 68)
    nrva = struct.unpack_from("<I", b, opt + 108)[0]
    need(subsystem == 10, "subsystem %d, not 10 (EFI_APPLICATION)" % subsystem)
    need(dllchars & 0x40, "no DYNAMIC_BASE")
    need(salign == 0x1000, "section alignment %#x, not 4 KB" % salign)
    need(falign == 0x200, "file alignment %#x, not 512" % falign)
    need(image_base % 0x10000 == 0, "ImageBase %#x not 64 KB aligned" % image_base)
    need(size_of_image % salign == 0, "SizeOfImage %#x not section aligned" % size_of_image)
    need(size_of_headers % falign == 0, "SizeOfHeaders not file aligned")
    need(nrva == 16, "%d data directories" % nrva)
    dirs = [struct.unpack_from("<II", b, opt + 112 + 8 * i) for i in range(min(nrva, 16))]
    need(dirs[1] == (0, 0), "an import table: a UEFI image imports nothing")

    sh = opt + optsize
    need(size_of_headers >= sh + 40 * nsec, "section headers past SizeOfHeaders")
    secs = []
    for i in range(nsec):
        h = sh + 40 * i
        name = b[h:h + 8].rstrip(b"\0").decode("latin-1")
        vsize, va, rsize, roff = struct.unpack_from("<IIII", b, h + 8)
        flags_ = struct.unpack_from("<I", b, h + 36)[0]
        secs.append((name, vsize, va, rsize, roff, flags_))
    prev_end = (size_of_headers + salign - 1) // salign * salign
    for name, vsize, va, rsize, roff, fl in secs:
        need(va % salign == 0, "%s at %#x not aligned" % (name, va))
        need(va >= prev_end, "%s overlaps the one before" % name)
        need(va + vsize <= size_of_image, "%s past SizeOfImage" % name)
        need(roff % falign == 0 and rsize % falign == 0, "%s raw data not file aligned" % name)
        need(roff + rsize <= len(b), "%s raw data past the end of the file" % name)
        prev_end = va + (max(vsize, 1) + salign - 1) // salign * salign
    names = [s[0] for s in secs]
    need(names == [".text", ".data", ".reloc"], "sections %s" % names)
    by = {s[0]: s for s in secs}

    def off(rva):
        for _n, vsize, va, rsize, roff, _f in secs:
            if va <= rva < va + vsize and rva - va < rsize:
                return roff + rva - va
        return -1

    def sec_of(rva):
        for s in secs:
            if s[2] <= rva < s[2] + s[1]:
                return s[0]
        return None

    if ".text" in by:
        t = by[".text"]
        need(t[5] & 0x20000000 and t[5] & 0x40000000 and not t[5] & 0x80000000,
             ".text flags %#x: not execute+read, or writable" % t[5])
        need(t[2] <= entry < t[2] + t[1], "entry %#x not in .text" % entry)
        eo = off(entry)
        if eo >= 0:
            if arch == "aarch64":
                w0 = struct.unpack_from("<I", b, eo)[0]
                need(w0 == 0xD10303FF, "the entry's first instruction %#010x is not sub sp, sp, #192" % w0)
            else:
                csrrs = (0x100 << 20) | (5 << 15) | (2 << 12) | 0x73
                head = b[eo:eo + 16]
                need(struct.pack("<I", csrrs) in head, "no csrrs zero, sstatus, t0 at the entry")
    if ".data" in by:
        d = by[".data"]
        need(d[5] & 0x80000000 and d[5] & 0x40000000 and not d[5] & 0x20000000,
             ".data flags %#x: not read+write, or executable" % d[5])
    if ".reloc" in by:
        need(by[".reloc"][5] & 0x02000000, ".reloc not discardable")

    rva, rsz = dirs[5]
    slots = set()
    blocks = []
    per_sec = {}
    if need(rsz >= 8 and ".reloc" in by and by[".reloc"][2] == rva, "no base relocation directory in .reloc"):
        ro = off(rva)
        p = 0
        last_page = -1
        while p < rsz:
            page, bsize = struct.unpack_from("<II", b, ro + p)
            if not need(bsize >= 8 and bsize % 4 == 0 and p + bsize <= rsz, "bad relocation block at %#x" % p):
                break
            need(page % 4096 == 0 and page > last_page, "relocation block page %#x out of order" % page)
            last_page = page
            n = 0
            for q in range(8, bsize, 2):
                e = struct.unpack_from("<H", b, ro + p + q)[0]
                typ, at = e >> 12, page + (e & 0xFFF)
                if typ == 0:
                    continue
                if not need(typ == 10, "relocation type %d at %#x" % (typ, at)):
                    continue
                n += 1
                slots.add(at)
                s = sec_of(at)
                per_sec[s] = per_sec.get(s, 0) + 1
                need(s is not None and sec_of(at + 7) == s, "DIR64 slot %#x not inside a section" % at)
                so = off(at)
                if so >= 0:
                    v = struct.unpack_from("<Q", b, so)[0] - image_base
                    need(0 < v < size_of_image, "DIR64 slot %#x holds %#x, outside the image" % (at, v + image_base))
            blocks.append((page, bsize, n))
            p += bsize
    # words in .data that look like linked addresses but are not relocated
    suspicious = []
    if ".data" in by:
        d = by[".data"]
        for rv in range(d[2], d[2] + d[1] - 7, 8):
            so = off(rv)
            if so < 0:
                continue
            v = struct.unpack_from("<Q", b, so)[0]
            if image_base + 0x1000 <= v < image_base + size_of_image and rv not in slots:
                suspicious.append((rv, v))
    if strict:
        need(not suspicious, "%d unrelocated words in .data look like image addresses" % len(suspicious))

    if dump:
        print("file %s: %d bytes" % (path, len(b)))
        print("COFF: machine %#06x, %d sections, optional header %d, characteristics %#06x" % (machine, nsec, optsize, chars))
        print("PE32+: magic %#x, entry RVA %#x, ImageBase %#x, SizeOfImage %#x, SizeOfHeaders %#x" % (magic, entry, image_base, size_of_image, size_of_headers))
        print("       subsystem %d, DllCharacteristics %#06x, section/file alignment %#x/%#x" % (subsystem, dllchars, salign, falign))
        for i, (r, s) in enumerate(dirs):
            if r or s:
                print("  directory %d: RVA %#x size %#x" % (i, r, s))
        for name, vsize, va, rsize, roff, fl in secs:
            print("  section %-7s RVA %#08x vsize %#08x file %#08x+%#08x flags %#010x" % (name, va, vsize, roff, rsize, fl))
        print("  base relocations: %d blocks, %d DIR64 entries (%s)" % (
            len(blocks), len(slots), ", ".join("%s %d" % (k, v) for k, v in sorted(per_sec.items(), key=lambda x: str(x[0])))))
        for page, bsize, n in blocks[:6]:
            print("    page %#08x: %d bytes, %d DIR64" % (page, bsize, n))
        if len(blocks) > 6:
            print("    ... %d more blocks" % (len(blocks) - 6))
        print("  unrelocated address-like words in .data: %d" % len(suspicious))
        for rv, v in suspicious[:5]:
            print("    %#x holds %#x" % (rv, v))
    if not bad:
        print("ok: %s (%s, %d bytes, EFI_APPLICATION, %d sections, %d DIR64 relocations)"
              % (path, arch, len(b), nsec, len(slots)))
    return report(bad)


def report(bad):
    for m in bad:
        print("FAIL: " + m)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

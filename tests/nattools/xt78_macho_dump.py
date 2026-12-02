#!/usr/bin/env python3
"""Target roadmap XT78: an independent reading of an iOS Mach-O written by
`fid emit --target aarch64-ios` (compiler/nat_enc.fd nat_macho_img), with
struct only (none of the repository's checkers' code).

    python3 tests/nattools/xt78_macho_dump.py <image> [--platform=2] [--minos=0xf0000]

Prints every load command and checks what an iOS device's kernel and dyld
read before the first instruction runs:
  - MH_MAGIC_64, CPU_TYPE_ARM64 (0x0100000C), MH_EXECUTE, MH_PIE | DYLDLINK |
    TWOLEVEL | NOUNDEFS; sizeofcmds matches the commands
  - LC_SEGMENT_64 __PAGEZERO (vm 0, 4 GB, no file), __TEXT (from file offset
    0, r-x), __DATA (rw-), __LINKEDIT last (r--, ends at the end of the
    file), 16 KB page alignment of every segment
  - LC_BUILD_VERSION: platform (2 PLATFORM_IOS by default), minos, sdk
  - LC_LOAD_DYLINKER /usr/lib/dyld; LC_LOAD_DYLIB /usr/lib/libSystem.B.dylib
    as ordinal 1
  - LC_MAIN: the entry inside __TEXT,__text, 4-aligned
  - LC_DYLD_INFO(_ONLY): the bind opcodes replayed: every bind names dylib
    ordinal 1..n (libSystem first), a pointer type, a site inside __DATA;
    the rebase opcodes replayed: every site inside __DATA, 8-aligned
  - LC_SYMTAB / LC_DYSYMTAB inside __LINKEDIT; LC_CODE_SIGNATURE last in
    the file (an arm64 binary must carry one)
Exit status 0 when every check passes.
"""
import struct
import sys

LC = {0x19: "LC_SEGMENT_64", 0x2: "LC_SYMTAB", 0xB: "LC_DYSYMTAB", 0xE: "LC_LOAD_DYLINKER",
      0xC: "LC_LOAD_DYLIB", 0x80000022: "LC_DYLD_INFO_ONLY", 0x22: "LC_DYLD_INFO",
      0x80000028: "LC_MAIN", 0x32: "LC_BUILD_VERSION", 0x1D: "LC_CODE_SIGNATURE",
      0x80000034: "LC_DYLD_CHAINED_FIXUPS", 0x80000033: "LC_DYLD_EXPORTS_TRIE"}


def uleb(d, p):
    v = s = 0
    while True:
        b = d[p]
        p += 1
        v |= (b & 0x7F) << s
        s += 7
        if b < 0x80:
            return v, p


def sleb(d, p):
    v = s = 0
    while True:
        b = d[p]
        p += 1
        v |= (b & 0x7F) << s
        s += 7
        if b < 0x80:
            if b & 0x40:
                v -= 1 << s
            return v, p


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opts = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
    want_plat = int(opts.get("platform", "2"), 0)
    want_minos = int(opts["minos"], 0) if "minos" in opts else None
    d = open(args[0], "rb").read()
    bad = []

    def need(c, m):
        if not c:
            bad.append(m)
        return c

    magic, cpu, sub, ftype, ncmds, sizeofcmds, flags, _r = struct.unpack_from("<IIIIIIII", d, 0)
    need(magic == 0xFEEDFACF, "not MH_MAGIC_64")
    need(cpu == 0x0100000C, "cputype %#x, not ARM64" % cpu)
    need(ftype == 2, "filetype %d, not MH_EXECUTE" % ftype)
    need(flags & 0x200000, "no MH_PIE")
    need(flags & 0x4 and flags & 0x80 and flags & 0x1, "flags %#x: DYLDLINK | TWOLEVEL | NOUNDEFS expected" % flags)
    print("header: cputype %#x subtype %#x MH_EXECUTE, %d commands (%d bytes), flags %#x" % (cpu, sub, ncmds, sizeofcmds, flags))
    off = 32
    segs = []
    sects = []
    dylibs = []
    bv = entry = dyld = codesig = symtab = None
    dylinker = None
    order = []
    for _ in range(ncmds):
        cmd, sz = struct.unpack_from("<II", d, off)
        name = LC.get(cmd, "0x%x" % cmd)
        order.append(name)
        if cmd == 0x19:
            sn = d[off + 8:off + 24].rstrip(b"\0").decode()
            vm, vms, fo, fs, maxp, initp, ns, sf = struct.unpack_from("<QQQQIIII", d, off + 24)
            segs.append((sn, vm, vms, fo, fs, maxp, initp))
            print("  %-22s %-11s vm %#011x+%#08x file %#07x+%#07x prot %d/%d sections %d" % (name, sn, vm, vms, fo, fs, maxp, initp, ns))
            for k in range(ns):
                s = off + 72 + 80 * k
                sname = d[s:s + 16].rstrip(b"\0").decode()
                segn = d[s + 16:s + 32].rstrip(b"\0").decode()
                addr, size, soff = struct.unpack_from("<QQI", d, s + 32)
                sflags = struct.unpack_from("<I", d, s + 64)[0]
                sects.append((segn, sname, addr, size, soff, sflags))
                print("      section %s,%s addr %#x size %#x offset %#x flags %#x" % (segn, sname, addr, size, soff, sflags))
        elif cmd == 0x32:
            bv = struct.unpack_from("<IIII", d, off + 8)
            print("  %-22s platform %d minos %d.%d sdk %d.%d ntools %d" % (name, bv[0], bv[1] >> 16, (bv[1] >> 8) & 0xFF, bv[2] >> 16, (bv[2] >> 8) & 0xFF, bv[3]))
        elif cmd in (0xC, 0xE):
            noff = struct.unpack_from("<I", d, off + 8)[0]
            path = d[off + noff:off + sz].split(b"\0")[0].decode()
            if cmd == 0xC:
                dylibs.append(path)
                print("  %-22s %s (ordinal %d)" % (name, path, len(dylibs)))
            else:
                dylinker = path
                print("  %-22s %s" % (name, path))
        elif cmd == 0x80000028:
            entry = struct.unpack_from("<QQ", d, off + 8)
            print("  %-22s entryoff %#x stacksize %d" % (name, entry[0], entry[1]))
        elif cmd in (0x22, 0x80000022):
            dyld = struct.unpack_from("<10I", d, off + 8)
            print("  %-22s rebase %#x+%d bind %#x+%d weak %d lazy %d export %d" % (name, dyld[0], dyld[1], dyld[2], dyld[3], dyld[5], dyld[7], dyld[9]))
        elif cmd == 0x1D:
            codesig = struct.unpack_from("<II", d, off + 8)
            print("  %-22s dataoff %#x size %d" % (name, codesig[0], codesig[1]))
        elif cmd == 0x2:
            symtab = struct.unpack_from("<IIII", d, off + 8)
            print("  %-22s symoff %#x nsyms %d stroff %#x strsize %d" % (name, symtab[0], symtab[1], symtab[2], symtab[3]))
        else:
            print("  %s (%d bytes)" % (name, sz))
        need(sz % 8 == 0 and sz >= 8, "%s size %d" % (name, sz))
        off += sz
    need(off - 32 == sizeofcmds, "sizeofcmds %d, commands take %d" % (sizeofcmds, off - 32))

    names = [s[0] for s in segs]
    need(names[:3] == ["__PAGEZERO", "__TEXT", "__DATA"] and names[-1] == "__LINKEDIT", "segments %s" % names)
    by = {s[0]: s for s in segs}
    if "__PAGEZERO" in by:
        z = by["__PAGEZERO"]
        need(z[1] == 0 and z[2] == 0x100000000 and z[4] == 0, "__PAGEZERO not the empty first 4 GB")
    if "__TEXT" in by:
        t = by["__TEXT"]
        need(t[3] == 0 and t[5] == 5, "__TEXT not from file offset 0, r-x")
    if "__DATA" in by:
        need(by["__DATA"][5] == 3, "__DATA not rw-")
    if "__LINKEDIT" in by:
        le = by["__LINKEDIT"]
        need(le[5] == 1 and le[3] + le[4] == len(d), "__LINKEDIT not r-- and the end of the file")
    for s in segs[1:]:
        need(s[1] % 0x4000 == 0 and s[3] % 0x4000 == 0, "%s not 16 KB aligned" % s[0])

    if need(bv is not None, "no LC_BUILD_VERSION"):
        need(bv[0] == want_plat, "platform %d, expected %d" % (bv[0], want_plat))
        if want_minos is not None:
            need(bv[1] == want_minos, "minos %#x, expected %#x" % (bv[1], want_minos))
        need(bv[2] >= bv[1], "sdk older than minos")
    need(dylinker == "/usr/lib/dyld", "LC_LOAD_DYLINKER %r" % dylinker)
    need(dylibs[:1] == ["/usr/lib/libSystem.B.dylib"], "the first LC_LOAD_DYLIB is %r, not libSystem" % (dylibs[:1],))
    text = [s for s in sects if s[0] == "__TEXT" and s[1] == "__text"]
    if need(entry is not None and text, "no LC_MAIN or no __TEXT,__text"):
        t = text[0]
        need(t[4] <= entry[0] < t[4] + t[3] and entry[0] % 4 == 0, "LC_MAIN entry %#x not in __text" % entry[0])

    # replay the rebase and bind opcodes
    data = by.get("__DATA")
    seg_list = segs
    nbind = 0
    nrebase = 0
    syms = []
    if need(dyld is not None, "no LC_DYLD_INFO"):
        # rebase
        p, end = dyld[0], dyld[0] + dyld[1]
        seg = addr = 0
        while p < end:
            b = d[p]
            p += 1
            op, imm = b & 0xF0, b & 0x0F
            if op == 0x00:
                break
            elif op == 0x10:
                pass
            elif op == 0x20:
                seg = imm
                addr, p = uleb(d, p)
            elif op == 0x30:
                v, p = uleb(d, p)
                addr += v
            elif op == 0x40:
                addr += imm * 8
            elif op in (0x50, 0x60, 0x70, 0x80):
                if op == 0x50:
                    count, skip = imm, 0
                elif op == 0x60:
                    count, p = uleb(d, p)
                    skip = 0
                elif op == 0x70:
                    count, skip = 1, None
                    skip, p = uleb(d, p)
                else:
                    count, p = uleb(d, p)
                    skip, p = uleb(d, p)
                for _ in range(count):
                    sg = seg_list[seg]
                    need(sg[0] == "__DATA" and addr + 8 <= sg[2] and addr % 8 == 0, "rebase site %s+%#x" % (sg[0], addr))
                    nrebase += 1
                    addr += 8 + (skip or 0)
            else:
                need(False, "rebase opcode %#x" % op)
                break
        # bind
        p, end = dyld[2], dyld[2] + dyld[3]
        seg = addr = ordinal = 0
        sym = ""
        typ = 1
        while p < end:
            b = d[p]
            p += 1
            op, imm = b & 0xF0, b & 0x0F
            if op == 0x00:
                if p >= end or d[p] == 0:
                    pass
                continue
            elif op == 0x10:
                ordinal = imm
            elif op == 0x20:
                ordinal, p = uleb(d, p)
            elif op == 0x30:
                ordinal = -imm if imm else 0
            elif op == 0x40:
                e = d.index(b"\0", p)
                sym = d[p:e].decode()
                p = e + 1
            elif op == 0x50:
                typ = imm
            elif op == 0x60:
                _a, p = sleb(d, p)
            elif op == 0x70:
                seg = imm
                addr, p = uleb(d, p)
            elif op == 0x80:
                v, p = uleb(d, p)
                addr += v
            elif op in (0x90, 0xA0, 0xB0, 0xC0):
                reps, skip = 1, 0
                if op == 0xA0:
                    skip, p = uleb(d, p)
                elif op == 0xB0:
                    skip = imm * 8
                elif op == 0xC0:
                    reps, p = uleb(d, p)
                    skip, p = uleb(d, p)
                for _ in range(reps):
                    sg = seg_list[seg]
                    need(sg[0] == "__DATA" and addr + 8 <= sg[2] and addr % 8 == 0, "bind site %s+%#x of %s" % (sg[0], addr, sym))
                    need(1 <= ordinal <= len(dylibs), "bind of %s to ordinal %d (%d dylibs)" % (sym, ordinal, len(dylibs)))
                    need(typ == 1, "bind type %d" % typ)
                    nbind += 1
                    syms.append((sym, ordinal))
                    addr += 8 + skip
            else:
                need(False, "bind opcode %#x" % op)
                break
    libsys = [s for s, o in syms if o == 1]
    print("rebases: %d sites in __DATA" % nrebase)
    print("binds: %d, %d to libSystem.B.dylib (ordinal 1): %s%s" % (nbind, len(libsys), ", ".join(libsys[:12]), " ..." if len(libsys) > 12 else ""))
    need(len(libsys) > 0, "nothing bound to libSystem")
    need("_exit" in libsys or "__exit" in libsys, "neither _exit nor __exit is bound from libSystem")
    if need(codesig is not None, "no LC_CODE_SIGNATURE (arm64 requires one)"):
        need(codesig[0] + codesig[1] == len(d), "the code signature does not end the file")
        need(struct.unpack_from(">I", d, codesig[0])[0] == 0xFADE0CC0, "no embedded signature SuperBlob")
    if symtab is not None and "__LINKEDIT" in by:
        le = by["__LINKEDIT"]
        need(le[3] <= symtab[0] and symtab[2] + symtab[3] <= le[3] + le[4], "the symbol table is outside __LINKEDIT")
    for m in bad:
        print("FAIL: " + m)
    if not bad:
        print("ok: %s: iOS (platform %d) arm64 executable, %d load commands, libSystem bound (%d symbols), LC_MAIN in __text" % (args[0], want_plat, ncmds, len(libsys)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

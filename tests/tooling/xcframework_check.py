#!/usr/bin/env python3
"""XT84: a second, independent reader for tools/xcframework.fd's output.

  xcframework_check.py gen <out.o> <arm64|x86_64> <platform> <sym,...>
      writes a small Mach-O MH_OBJECT: one __text section, LC_BUILD_VERSION
      (platform 1 macOS, 2 iOS, 7 iOS simulator, 0: none), and symbols: a
      local, the given globals (N_SECT|N_EXT), a private extern
      `_<first>_pext` (N_PEXT|N_EXT, listed by ranlib too) and an undefined
      `_printf` (not listed).
  xcframework_check.py check-ar <lib.a> <expected-arch:sym,sym ...>
      reads the archive (thin or fat) with its own parser: magic, member
      headers, 8-byte alignment of objects, the `__.SYMDEF SORTED` table
      (sorted, every entry pointing at the header of a member that defines
      the symbol, every global of every member listed). Prints PASS/FAIL
      lines; exit status = number of FAILs.
  xcframework_check.py check-xcf <dir.xcframework> <Module> <id,...>
      Info.plist parsed with plistlib (AvailableLibraries, identifiers,
      architectures, platforms, variants), the files it names, the module
      map.
"""
import os
import plistlib
import struct
import sys

CPU = {"arm64": 0x0100000C, "x86_64": 0x01000007}
ARCH = {v: k for k, v in CPU.items()}
fails = 0


def ok(m):
    print("PASS " + m)


def bad(m):
    global fails
    fails += 1
    print("FAIL " + m)


def gen(out, arch, platform, syms):
    cpu = CPU[arch]
    code = bytes.fromhex("c0035fd6") if arch == "arm64" else b"\xc3\x90\x90\x90"
    code = code * 4  # one 4-byte slot per symbol offset below
    ncmds = 3 if platform else 2
    seg = 72 + 80
    sizeofcmds = seg + (24 if platform else 0) + 24
    text_at = 32 + sizeofcmds
    text_at = (text_at + 15) // 16 * 16
    sym_at = text_at + len(code)
    # symbols: local, globals, private extern, undefined
    names = ["ltmp0"] + syms + [syms[0] + "_pext", "_printf"]
    strtab = b"\0"
    nl = b""
    for i, n in enumerate(names):
        strx = len(strtab)
        strtab += n.encode() + b"\0"
        if i == 0:
            ntype, sect, val = 0x0E, 1, 0
        elif n == "_printf":
            ntype, sect, val = 0x01, 0, 0
        elif n.endswith("_pext"):
            ntype, sect, val = 0x1F, 1, 4
        else:
            ntype, sect, val = 0x0F, 1, 4 * (i % 4)
        nl += struct.pack("<IBBHQ", strx, ntype, sect, 0, val)
    while len(strtab) % 8:
        strtab += b"\0"
    str_at = sym_at + len(nl)
    h = struct.pack("<IiiIIIII", 0xFEEDFACF, cpu, 0, 1, ncmds, sizeofcmds, 0, 0)
    lc = struct.pack("<II16sQQQQiiII", 0x19, seg, b"", 0, len(code), text_at, len(code), 7, 7, 1, 0)
    lc += struct.pack("<16s16sQQIIIIIIII", b"__text", b"__TEXT", 0, len(code), text_at, 2, 0, 0, 0x80000400, 0, 0, 0)
    if platform:
        lc += struct.pack("<IIIIII", 0x32, 24, platform, 0x000F0000, 0x00110000, 0)
    lc += struct.pack("<IIIIII", 0x2, 24, sym_at, len(names), str_at, len(strtab))
    data = h + lc
    data += b"\0" * (text_at - len(data))
    data += code + nl + strtab
    with open(out, "wb") as f:
        f.write(data)


def macho_globals(d):
    """(cputype, platform, globals) of a 64-bit Mach-O object."""
    magic, cpu, _sub, ftype, ncmds = struct.unpack_from("<IiiII", d, 0)
    if magic != 0xFEEDFACF or ftype != 1:
        raise ValueError("not a 64-bit MH_OBJECT")
    off = 32
    plat = 0
    symoff = nsyms = stroff = strsize = 0
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", d, off)
        if cmd == 0x2:
            symoff, nsyms, stroff, strsize = struct.unpack_from("<IIII", d, off + 8)
        elif cmd == 0x32:
            plat = struct.unpack_from("<I", d, off + 8)[0]
        off += size
    g = []
    for i in range(nsyms):
        strx, ntype, _sect, _desc, val = struct.unpack_from("<IBBHQ", d, symoff + 16 * i)
        if ntype & 0xE0 or not ntype & 1:
            continue
        if (ntype & 0x0E) == 0 and val == 0:
            continue
        end = d.index(b"\0", stroff + strx)
        g.append(d[stroff + strx:end].decode())
    return cpu, plat, g


def read_archive(d, base, size, label):
    """Checks one archive; returns {arch: set(symbols)} of its table."""
    if d[base:base + 8] != b"!<arch>\n":
        bad(label + ": no !<arch> magic")
        return None, set()
    at = base + 8
    members = {}
    toc = None
    order = []
    while at < base + size:
        hdr = d[at:at + 60]
        if len(hdr) < 60:
            break
        if hdr[58:60] != b"`\n":
            bad("%s: bad member header at %d" % (label, at - base))
            return None, set()
        name = hdr[0:16].decode().strip()
        msize = int(hdr[48:58].decode().strip())
        lo = at + 60
        if name.startswith("#1/"):
            n = int(name[3:])
            name = d[lo:lo + n].split(b"\0")[0].decode()
            lo += n
            msize_data = msize - n
        else:
            msize_data = msize
        body = d[lo:lo + msize_data]
        if name.startswith("__.SYMDEF"):
            toc = (at - base, name, body)
        else:
            if (lo - base) % 8:
                bad("%s: member %s's data is not 8-aligned (%d)" % (label, name, lo - base))
            members[at - base] = (name, macho_globals(body))
            order.append(at - base)
        at = at + 60 + msize
        at += at & 1
    if toc is None:
        bad(label + ": no __.SYMDEF member")
        return None, set()
    if toc[0] != 8 or toc[1] != "__.SYMDEF SORTED":
        bad("%s: the table of contents is not the first member __.SYMDEF SORTED (%r)" % (label, toc[1]))
    body = toc[2]
    nbytes = struct.unpack_from("<I", body, 0)[0]
    strsize = struct.unpack_from("<I", body, 4 + nbytes)[0]
    strs = body[8 + nbytes:8 + nbytes + strsize]
    entries = []
    for i in range(nbytes // 8):
        strx, off = struct.unpack_from("<II", body, 4 + 8 * i)
        entries.append((strs[strx:strs.index(b"\0", strx)].decode(), off))
    names = [e[0] for e in entries]
    if names == sorted(names, key=lambda s: s.encode()):
        ok("%s: table of contents sorted (%d entries)" % (label, len(names)))
    else:
        bad("%s: table of contents not sorted: %s" % (label, names))
    every = set()
    cpus = set()
    for off, (mname, (cpu, _plat, g)) in members.items():
        every.update(g)
        cpus.add(cpu)
    for sym, off in entries:
        if off not in members:
            bad("%s: %s points at %d, no member header there" % (label, sym, off))
        elif sym not in members[off][1][2]:
            bad("%s: %s points at %s, which does not define it" % (label, sym, members[off][0]))
    missing = every - set(names)
    if missing:
        bad("%s: globals missing from the table: %s" % (label, sorted(missing)))
    else:
        ok("%s: every global of %d member(s) listed, each at its member" % (label, len(members)))
    if len(cpus) != 1:
        bad("%s: members of %d CPU types" % (label, len(cpus)))
        return None, set(names)
    return ARCH.get(cpus.pop(), "?"), set(names)


def check_ar(path, expect):
    d = open(path, "rb").read()
    got = {}
    if struct.unpack_from(">I", d, 0)[0] == 0xCAFEBABE:
        n = struct.unpack_from(">I", d, 4)[0]
        for i in range(n):
            cpu, _sub, off, size, align = struct.unpack_from(">iiIII", d, 8 + 20 * i)
            if off % (1 << align):
                bad("fat slice %d at %d is not aligned to 2^%d" % (i, off, align))
            arch, syms = read_archive(d, off, size, "%s[%s]" % (os.path.basename(path), ARCH.get(cpu, cpu)))
            if arch != ARCH.get(cpu):
                bad("fat slice %d says %s, its objects are %s" % (i, ARCH.get(cpu), arch))
            got[arch] = syms
    else:
        arch, syms = read_archive(d, 0, len(d), os.path.basename(path))
        got[arch] = syms
    for e in expect:
        arch, syms = e.split(":", 1)
        want = set(s for s in syms.split(",") if s)
        if got.get(arch) == want:
            ok("%s %s: symbols %s" % (os.path.basename(path), arch, ",".join(sorted(want))))
        else:
            bad("%s %s: symbols %s, expected %s" % (os.path.basename(path), arch, sorted(got.get(arch, [])), sorted(want)))
    if set(got) != set(e.split(":", 1)[0] for e in expect):
        bad("%s: architectures %s" % (path, sorted(got)))


def check_xcf(path, module, ids):
    with open(os.path.join(path, "Info.plist"), "rb") as f:
        p = plistlib.load(f)
    if p.get("CFBundlePackageType") == "XFWK" and p.get("XCFrameworkFormatVersion") == "1.0":
        ok("Info.plist: XFWK, format 1.0")
    else:
        bad("Info.plist header keys: %r" % p)
    libs = {l["LibraryIdentifier"]: l for l in p.get("AvailableLibraries", [])}
    if sorted(libs) == sorted(ids):
        ok("Info.plist: identifiers " + ",".join(sorted(ids)))
    else:
        bad("Info.plist identifiers %s, expected %s" % (sorted(libs), sorted(ids)))
    for lid, l in libs.items():
        parts = lid.split("-")
        archs = parts[1].replace("x86_64", "x86-64").split("_")
        archs = [a.replace("x86-64", "x86_64") for a in archs]
        good = (l.get("SupportedPlatform") == parts[0]
                and l.get("SupportedArchitectures") == archs
                and l.get("SupportedPlatformVariant") == (parts[2] if len(parts) > 2 else None)
                and l.get("HeadersPath") == "Headers"
                and os.path.isfile(os.path.join(path, lid, l.get("LibraryPath", "?"))))
        mm = os.path.join(path, lid, "Headers", module, "module.modulemap")
        if good and os.path.isfile(mm):
            text = open(mm).read()
            if ("module %s {" % module) in text and "header \"" in text:
                ok("%s: platform, archs, variant, library and module map" % lid)
                continue
        bad("%s: entry %r or module map %s" % (lid, l, mm))


def main():
    cmd = sys.argv[1]
    if cmd == "gen":
        gen(sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5].split(","))
        return 0
    if cmd == "check-ar":
        check_ar(sys.argv[2], sys.argv[3:])
    elif cmd == "check-xcf":
        check_xcf(sys.argv[2], sys.argv[3], sys.argv[4].split(","))
    return fails


if __name__ == "__main__":
    sys.exit(main())

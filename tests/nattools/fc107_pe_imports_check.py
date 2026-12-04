#!/usr/bin/env python3
"""FC107: the import directory of a PE32+ image, read the way the loader
reads it.

    python tests/nattools/fc107_pe_imports_check.py <image.exe> [--list]
        [--max-names N] [--exports] [--compare <other.exe>]

Checks:
  - the import data directory's size is (descriptors + 1) * 20: every
    IMAGE_IMPORT_DESCRIPTOR up to the null one, which must be there;
  - each descriptor's lookup table (OriginalFirstThunk) and its IAT part
    (FirstThunk) name the same entries in the file (the loader overwrites
    the IAT; before that it holds the same hint/name RVAs);
  - no name is imported twice from one DLL;
  - --max-names N: at most N names in all;
  - --exports (Windows only): every imported name is an export of its DLL
    (GetProcAddress through ctypes; the loader refuses a program that
    imports a name its DLL does not have).
--list prints "dll!name" per import; --compare prints how many names the
other image imports (the before/after of FC107), and with --fewer fails
unless this image imports fewer. Exit 1 on a failed check.

The FC107 gate (hello imports only what it calls; FID_PE_OFF=impprune
imports everything, as before):
    fid emit tests/bootstrap/hello.fd -o a.exe
    FID_PE_OFF=impprune fid emit tests/bootstrap/hello.fd -o b.exe
    python tests/nattools/fc107_pe_imports_check.py a.exe --exports --compare b.exe --fewer
"""
import struct
import sys


def u16(b, o):
    return struct.unpack_from("<H", b, o)[0]


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def u64(b, o):
    return struct.unpack_from("<Q", b, o)[0]


class Image:
    def __init__(self, path):
        self.b = open(path, "rb").read()
        b = self.b
        if b[:2] != b"MZ":
            raise ValueError("no MZ header")
        pe = u32(b, 0x3C)
        if b[pe:pe + 4] != b"PE\0\0":
            raise ValueError("no PE signature")
        coff = pe + 4
        nsec = u16(b, coff + 2)
        opt_size = u16(b, coff + 16)
        opt = coff + 20
        if u16(b, opt) != 0x20B:
            raise ValueError("not PE32+")
        ndirs = u32(b, opt + 108)
        self.dirs = []
        for i in range(ndirs):
            self.dirs.append((u32(b, opt + 112 + 8 * i), u32(b, opt + 116 + 8 * i)))
        self.secs = []
        st = opt + opt_size
        for i in range(nsec):
            s = st + 40 * i
            name = b[s:s + 8].rstrip(b"\0").decode("latin-1")
            vsize, va, rsize, rptr = u32(b, s + 8), u32(b, s + 12), u32(b, s + 16), u32(b, s + 20)
            self.secs.append((name, va, max(vsize, rsize), rptr, rsize))

    def off(self, rva):
        for name, va, size, rptr, rsize in self.secs:
            if va <= rva < va + size:
                if rva - va >= rsize:
                    raise ValueError("RVA 0x%x is past the raw data of %s" % (rva, name))
                return rptr + rva - va
        raise ValueError("RVA 0x%x is in no section" % rva)

    def cstr(self, rva):
        o = self.off(rva)
        e = self.b.index(b"\0", o)
        return self.b[o:e].decode("latin-1")


def read_imports(img, errors):
    """[(dll, [names])] per descriptor, in directory order."""
    rva, size = img.dirs[1] if len(img.dirs) > 1 else (0, 0)
    out = []
    if rva == 0:
        return out, 0, size
    o = img.off(rva)
    n = 0
    while True:
        d = o + 20 * n
        if d + 20 > len(img.b):
            errors.append("the import directory runs past the end of the file")
            break
        ilt, _ts, _fc, name, iat = struct.unpack_from("<IIIII", img.b, d)
        if ilt == 0 and name == 0 and iat == 0:
            break
        dll = img.cstr(name)
        names = []
        k = 0
        while True:
            look = u64(img.b, img.off((ilt or iat) + 8 * k))
            thunk = u64(img.b, img.off(iat + 8 * k))
            if look == 0:
                break
            if ilt and look != thunk:
                errors.append("%s entry %d: lookup 0x%x, IAT 0x%x" % (dll, k, look, thunk))
            if look >> 63:
                names.append("#%d" % (look & 0xFFFF))
            else:
                names.append(img.cstr((look & 0x7FFFFFFF) + 2))
            k += 1
        out.append((dll, names))
        n += 1
    return out, n, size


def check(path, args):
    errors = []
    img = Image(path)
    imports, n, size = read_imports(img, errors)
    total = sum(len(ns) for _, ns in imports)
    if size != (n + 1) * 20:
        errors.append("import directory size %d, but %d descriptors + the null one are %d bytes" % (size, n, (n + 1) * 20))
    seen = set()
    for dll, names in imports:
        for nm in names:
            key = (dll.lower(), nm)
            if key in seen:
                errors.append("%s!%s imported twice" % (dll, nm))
            seen.add(key)
    dlls = sorted({d.lower() for d, _ in imports})
    print("%s: %d descriptors (%s), %d names, directory %d bytes" % (path, n, ", ".join(dlls), total, size))
    if "--list" in args:
        for dll, names in imports:
            for nm in names:
                print("  %s!%s" % (dll, nm))
    if "--max-names" in args:
        mx = int(args[args.index("--max-names") + 1])
        if total > mx:
            errors.append("%d names imported, more than %d" % (total, mx))
    if "--exports" in args:
        if sys.platform != "win32":
            print("  (--exports: Windows only, skipped)")
        else:
            import ctypes
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.LoadLibraryA.restype = ctypes.c_void_p
            k32.GetProcAddress.restype = ctypes.c_void_p
            k32.GetProcAddress.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
            for dll, names in imports:
                h = k32.LoadLibraryA(dll.encode())
                if not h:
                    errors.append("%s: cannot be loaded" % dll)
                    continue
                for nm in names:
                    if not nm.startswith("#") and not k32.GetProcAddress(h, nm.encode()):
                        errors.append("%s!%s is not an export of %s" % (dll, nm, dll))
    return errors, total


def main():
    args = sys.argv[1:]
    paths = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or args[i - 1] not in ("--max-names", "--compare"))]
    if len(paths) != 1:
        print(__doc__)
        return 2
    errors, total = check(paths[0], args)
    if "--compare" in args:
        other = args[args.index("--compare") + 1]
        oerr, ototal = check(other, [])
        print("names: %d here, %d in %s" % (total, ototal, other))
        errors += ["%s: %s" % (other, e) for e in oerr]
        if "--fewer" in args and not total < ototal:
            errors.append("%d names imported, not fewer than the %d of %s" % (total, ototal, other))
    for e in errors:
        print("FAIL " + e)
    if errors:
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())

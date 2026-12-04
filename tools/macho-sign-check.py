#!/usr/bin/env python3
"""Check the code signature of a Mach-O executable as `codesign --verify
--strict` would (target roadmap XT7), with the Python standard library only.

    python3 tools/macho-sign-check.py [options] <image> [<image> ...]

For each 64-bit Mach-O (a universal binary: each slice) it
  - finds LC_CODE_SIGNATURE and checks the signature's place: 16-byte
    aligned, inside __LINKEDIT, __LINKEDIT the last segment and ending at
    the end of the file, nothing after the signature but zero padding;
  - parses the SuperBlob (0xfade0cc0): the index sorted by slot type, no
    type twice, every blob inside the SuperBlob and of the magic its slot
    wants (0 CodeDirectory 0xfade0c02, 2 requirements 0xfade0c01, 5
    entitlements 0xfade7171, 7 DER entitlements 0xfade7172, 0x10000 CMS
    0xfade0b01, 0x1000.. alternate CodeDirectories);
  - checks the CodeDirectory's fields by its version: hash type and size,
    page size, codeLimit = the signature's offset, nCodeSlots = the pages
    below it, identOffset / hashOffset / teamOffset inside the directory,
    the identifier NUL-terminated, execSegBase / execSegLimit = __TEXT's
    file range, CS_EXECSEG_MAIN_BINARY on an executable, the flags known,
    CS_ADHOC when there is no CMS signature (or an empty one), CS_RUNTIME
    with a version >= 0x20500 whose runtime field is set;
  - recomputes every page hash and every special-slot hash (slot 1
    Info.plist and 3 resources must be zero for a bare executable, 2 / 5 /
    7 the hash of their blob, a blob present without its slot is an error);
  - parses the entitlements: the XML with plistlib, the DER (CoreEntitlements:
    [APPLICATION 16] { INTEGER 1, [CONTEXT 16] dict }, keys sorted) and
    checks both say the same.
Options:
  --expect-runtime         the hardened runtime must be on
  --expect-no-runtime      ... must be off
  --expect-ident <id>      the signing identifier
  --expect-entitlements <plist file>   these entitlements, XML and DER
  --expect-special <n>     nSpecialSlots
  -v                       print the CodeDirectory and the cdhash
Exit 0 when every image passes, 1 otherwise.
"""

import hashlib
import plistlib
import struct
import sys

CSMAGIC_EMBEDDED_SIGNATURE = 0xFADE0CC0
CSMAGIC_CODEDIRECTORY = 0xFADE0C02
CSMAGIC_REQUIREMENTS = 0xFADE0C01
CSMAGIC_EMBEDDED_ENTITLEMENTS = 0xFADE7171
CSMAGIC_EMBEDDED_DER_ENTITLEMENTS = 0xFADE7172
CSMAGIC_BLOBWRAPPER = 0xFADE0B01

SLOT_MAGIC = {
    0: CSMAGIC_CODEDIRECTORY,
    2: CSMAGIC_REQUIREMENTS,
    5: CSMAGIC_EMBEDDED_ENTITLEMENTS,
    7: CSMAGIC_EMBEDDED_DER_ENTITLEMENTS,
    0x10000: CSMAGIC_BLOBWRAPPER,
}

CS_ADHOC = 0x2
CS_RUNTIME = 0x10000
CS_LINKER_SIGNED = 0x20000
# every flag codesign knows (cs_blobs.h CS_ALLOWED_MASK and friends)
CS_KNOWN_FLAGS = (0x1 | 0x2 | 0x4 | 0x100 | 0x200 | 0x400 | 0x800 | 0x1000
                  | 0x2000 | 0x10000 | 0x20000)

HASH_TYPES = {1: (20, "sha1"), 2: (32, "sha256"), 3: (32, "sha256"), 4: (48, "sha384")}

LC_SEGMENT_64 = 0x19
LC_CODE_SIGNATURE = 0x1D
LC_BUILD_VERSION = 0x32
MH_EXECUTE = 2
CPU_ARM64 = 0x0100000C
CPU_X86_64 = 0x01000007


class Report:
    def __init__(self, name):
        self.name = name
        self.errors = []
        self.notes = []

    def err(self, msg):
        self.errors.append(msg)

    def note(self, msg):
        self.notes.append(msg)


def be32(b, o):
    return struct.unpack_from(">I", b, o)[0]


def be64(b, o):
    return struct.unpack_from(">Q", b, o)[0]


def le32(b, o):
    return struct.unpack_from("<I", b, o)[0]


# --- DER entitlements --------------------------------------------------------

def der_read(b, o):
    """One DER element at o: (tag, body start, body end)."""
    if o + 2 > len(b):
        raise ValueError("DER element past the end at %d" % o)
    tag = b[o]
    n = b[o + 1]
    o += 2
    if n & 0x80:
        k = n & 0x7F
        if k == 0 or k > 4 or o + k > len(b):
            raise ValueError("bad DER length form at %d" % (o - 1))
        n = int.from_bytes(b[o:o + k], "big")
        if n < 0x80 or (k > 1 and b[o] == 0):
            raise ValueError("DER length not minimal at %d" % (o - 1))
        o += k
    if o + n > len(b):
        raise ValueError("DER element runs past its parent at %d" % o)
    return tag, o, o + n


def der_value(b, o):
    """The Python value of the element at o and the offset after it."""
    tag, s, e = der_read(b, o)
    if tag == 0x01:
        if e - s != 1 or b[s] not in (0, 0xFF):
            raise ValueError("bad DER BOOLEAN")
        return b[s] == 0xFF, e
    if tag == 0x02:
        if e - s == 0 or (e - s > 1 and ((b[s] == 0 and b[s + 1] < 0x80) or (b[s] == 0xFF and b[s + 1] >= 0x80))):
            raise ValueError("DER INTEGER not minimal")
        return int.from_bytes(b[s:e], "big", signed=True), e
    if tag == 0x0C:
        return b[s:e].decode("utf-8"), e
    if tag == 0x30:
        out = []
        p = s
        while p < e:
            v, p = der_value(b, p)
            out.append(v)
        return out, e
    if tag == 0xB0:
        out = {}
        keys = []
        p = s
        while p < e:
            t2, ps, pe = der_read(b, p)
            if t2 != 0x30:
                raise ValueError("a DER dictionary entry is not a SEQUENCE")
            kt, ks, ke = der_read(b, ps)
            if kt != 0x0C:
                raise ValueError("a DER dictionary key is not a UTF8String")
            key = b[ks:ke]
            v, after = der_value(b, ke)
            if after != pe:
                raise ValueError("a DER dictionary entry holds more than a key and a value")
            keys.append(key)
            out[key.decode("utf-8")] = v
            p = pe
        if keys != sorted(keys):
            raise ValueError("DER dictionary keys are not sorted")
        if len(set(keys)) != len(keys):
            raise ValueError("a DER dictionary key appears twice")
        return out, e
    raise ValueError("DER tag 0x%02x is not one entitlements use" % tag)


def der_entitlements(b):
    tag, s, e = der_read(b, 0)
    if tag != 0x70:
        raise ValueError("DER entitlements do not start with [APPLICATION 16]")
    if e != len(b):
        raise ValueError("bytes after the DER entitlements")
    ver, p = der_value(b, s)
    if ver != 1:
        raise ValueError("DER entitlements version %r, not 1" % (ver,))
    d, p = der_value(b, p)
    if not isinstance(d, dict) or p != e:
        raise ValueError("DER entitlements hold no single dictionary")
    return d


def plain(v):
    """A plistlib value in the shapes der_value gives (bools stay bools)."""
    if isinstance(v, dict):
        return {k: plain(x) for k, x in v.items()}
    if isinstance(v, list):
        return [plain(x) for x in v]
    return v


# --- Mach-O ------------------------------------------------------------------

def slices(data):
    """[(offset, size, label)] of the 64-bit Mach-O images in data."""
    if len(data) >= 8 and be32(data, 0) in (0xCAFEBABE, 0xCAFEBABF):
        wide = be32(data, 0) == 0xCAFEBABF
        n = be32(data, 4)
        out = []
        for i in range(n):
            if wide:
                cpu, sub, off, size, _al, _r = struct.unpack_from(">IIQQII", data, 8 + 32 * i)
            else:
                cpu, sub, off, size, _al = struct.unpack_from(">IIIII", data, 8 + 20 * i)
            out.append((off, size, "slice %d (cpu 0x%x)" % (i, cpu)))
        return out
    return [(0, len(data), "image")]


def check_slice(img, rep, opts):
    if len(img) < 32 or le32(img, 0) != 0xFEEDFACF:
        rep.err("not a 64-bit little-endian Mach-O")
        return
    cputype, _sub, filetype, ncmds, sizeofcmds, _flags = struct.unpack_from("<IIIIII", img, 4)
    if 32 + sizeofcmds > len(img):
        rep.err("load commands run past the file")
        return
    segs = []
    sig = None
    sdk = None
    off = 32
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", img, off)
        if size < 8 or off + size > 32 + sizeofcmds:
            rep.err("load command at %d has a bad size %d" % (off, size))
            return
        if cmd == LC_SEGMENT_64:
            name = img[off + 8:off + 24].rstrip(b"\0").decode("ascii", "replace")
            vmaddr, vmsize, fileoff, filesize = struct.unpack_from("<QQQQ", img, off + 24)
            segs.append((name, vmaddr, vmsize, fileoff, filesize))
        elif cmd == LC_CODE_SIGNATURE:
            if sig is not None:
                rep.err("two LC_CODE_SIGNATURE commands")
            sig = struct.unpack_from("<II", img, off + 8)
        elif cmd == LC_BUILD_VERSION:
            sdk = le32(img, off + 16)
        off += size
    if sig is None:
        if cputype == CPU_ARM64:
            rep.err("no LC_CODE_SIGNATURE: the arm64 kernel will not run an unsigned image")
        else:
            rep.err("no LC_CODE_SIGNATURE")
        return
    dataoff, datasize = sig
    # where the signature is
    if dataoff % 16:
        rep.err("signature offset %d is not 16-byte aligned" % dataoff)
    if dataoff + datasize > len(img):
        rep.err("signature runs past the file (%d + %d > %d)" % (dataoff, datasize, len(img)))
        return
    if any(b != 0 for b in img[dataoff + datasize:]):
        rep.err("non-zero bytes after the signature")
    le = [s for s in segs if s[0] == "__LINKEDIT"]
    if not le:
        rep.err("no __LINKEDIT segment")
    else:
        _n, _va, vmsize, fileoff, filesize = le[0]
        if not (fileoff <= dataoff and dataoff + datasize <= fileoff + filesize):
            rep.err("signature is not inside __LINKEDIT")
        if fileoff + filesize != len(img):
            rep.err("__LINKEDIT ends at %d, the file at %d (codesign --strict wants it last)" % (fileoff + filesize, len(img)))
        if filesize > vmsize:
            rep.err("__LINKEDIT file size exceeds its vmsize")
        if max(s[3] + s[4] for s in segs) > fileoff + filesize:
            rep.err("a segment lies after __LINKEDIT in the file")
    text = [s for s in segs if s[0] == "__TEXT"]
    # the SuperBlob
    sb = img[dataoff:dataoff + datasize]
    if len(sb) < 12 or be32(sb, 0) != CSMAGIC_EMBEDDED_SIGNATURE:
        rep.err("signature does not start with the SuperBlob magic 0xfade0cc0")
        return
    sblen = be32(sb, 4)
    count = be32(sb, 8)
    if sblen > datasize or sblen < 12 + 8 * count:
        rep.err("SuperBlob length %d does not fit (datasize %d, %d entries)" % (sblen, datasize, count))
        return
    blobs = {}
    spans = []
    prev = -1
    for i in range(count):
        ty, boff = struct.unpack_from(">II", sb, 12 + 8 * i)
        if ty <= prev:
            rep.err("SuperBlob index not sorted by type (0x%x after 0x%x)" % (ty, prev))
        prev = ty
        if ty in blobs:
            rep.err("slot type 0x%x twice" % ty)
        if boff < 12 + 8 * count or boff + 8 > sblen:
            rep.err("blob of slot 0x%x at %d is outside the SuperBlob" % (ty, boff))
            continue
        magic, blen = be32(sb, boff), be32(sb, boff + 4)
        if blen < 8 or boff + blen > sblen:
            rep.err("blob of slot 0x%x (length %d) runs past the SuperBlob" % (ty, blen))
            continue
        want = SLOT_MAGIC.get(ty, CSMAGIC_CODEDIRECTORY if 0x1000 <= ty < 0x1005 else None)
        if want is None:
            rep.err("slot type 0x%x is not one codesign writes" % ty)
        elif magic != want:
            rep.err("slot 0x%x has magic 0x%08x, not 0x%08x" % (ty, magic, want))
        blobs[ty] = sb[boff:boff + blen]
        spans.append((boff, blen))
    # blobs must not overlap
    spans.sort()
    for (a, al), (b, _bl) in zip(spans, spans[1:]):
        if a + al > b:
            rep.err("SuperBlob blobs overlap at %d" % b)
    if 0 not in blobs:
        rep.err("no CodeDirectory (slot 0)")
        return
    cms = blobs.get(0x10000)
    adhoc_expected = cms is None or len(cms) == 8
    cds = [blobs[t] for t in sorted(blobs) if t == 0 or 0x1000 <= t < 0x1005]
    for cd in cds:
        check_cd(cd, img, dataoff, filetype, text, sdk, blobs, adhoc_expected, rep, opts)
    # requirements
    req = blobs.get(2)
    if req is not None:
        if be32(req, 8) == 0 and len(req) != 12:
            rep.err("an empty requirement set is %d bytes, not 12" % len(req))
    else:
        rep.note("no requirement set (ld64's linker-signed form; codesign writes an empty one)")
    if cms is not None and len(cms) != 8:
        rep.note("a CMS signature of %d bytes (not ad-hoc): not verified here" % len(cms))
    # entitlements
    ent = blobs.get(5)
    der = blobs.get(7)
    ent_v = der_v = None
    if ent is not None:
        try:
            ent_v = plain(plistlib.loads(bytes(ent[8:])))
            if not isinstance(ent_v, dict):
                rep.err("the entitlements property list is not a dictionary")
        except Exception as e:  # noqa: BLE001 - report any parse failure
            rep.err("entitlements XML does not parse: %s" % e)
    if der is not None:
        try:
            der_v = der_entitlements(bytes(der[8:]))
        except ValueError as e:
            rep.err("DER entitlements: %s" % e)
    if ent_v is not None and der_v is not None and ent_v != der_v:
        rep.err("the XML and DER entitlements differ: %r vs %r" % (ent_v, der_v))
    if ent is not None and der is None:
        rep.note("XML entitlements without DER ones (macOS 12+ codesign writes both)")
    if opts.get("entitlements") is not None:
        want = plain(plistlib.loads(opts["entitlements"]))
        if ent_v != want:
            rep.err("entitlements %r, expected %r" % (ent_v, want))
        if der_v != want:
            rep.err("DER entitlements %r, expected %r" % (der_v, want))


def check_cd(cd, img, dataoff, filetype, text, sdk, blobs, adhoc_expected, rep, opts):
    if len(cd) < 44:
        rep.err("CodeDirectory too short (%d bytes)" % len(cd))
        return
    (magic, length, version, flags, hash_off, ident_off, nspecial, ncode,
     code_limit) = struct.unpack_from(">IIIIIIIII", cd, 0)
    hash_size, hash_type, platform, page_shift = cd[36], cd[37], cd[38], cd[39]
    if version < 0x20001:
        rep.err("CodeDirectory version 0x%x is older than codesign accepts" % version)
        return
    hdr = 44
    team_off = 0
    code_limit64 = 0
    exec_base = exec_limit = exec_flags = None
    runtime = None
    if version >= 0x20100:
        hdr = 48  # scatterOffset
        if be32(cd, 44):
            rep.err("scatterOffset set (codesign does not write scatter vectors for executables)")
    if version >= 0x20200:
        hdr = 52
        team_off = be32(cd, 48)
    if version >= 0x20300:
        hdr = 64
        code_limit64 = be64(cd, 56)
    if version >= 0x20400:
        hdr = 88
        exec_base, exec_limit, exec_flags = be64(cd, 64), be64(cd, 72), be64(cd, 80)
    if version >= 0x20500:
        hdr = 96
        runtime = be32(cd, 88)
    if version >= 0x20600:
        hdr = 108
    if length != len(cd):
        rep.err("CodeDirectory length field %d, blob %d" % (length, len(cd)))
    if hdr > length:
        rep.err("CodeDirectory version 0x%x needs %d bytes, has %d" % (version, hdr, length))
        return
    if hash_type not in HASH_TYPES:
        rep.err("hash type %d unknown" % hash_type)
        return
    want_size, algo = HASH_TYPES[hash_type]
    if hash_size != want_size:
        rep.err("hash size %d for hash type %d (wants %d)" % (hash_size, hash_type, want_size))
        return
    if hash_type == 3:
        rep.err("hash type 3 (truncated SHA-256) not checked here")
        return
    if page_shift not in (0, 12, 14):
        rep.err("page size 2^%d is neither 4 KB nor 16 KB" % page_shift)
        return
    if platform != 0:
        rep.err("platform %d: only Apple's own binaries carry a platform identifier" % platform)
    if flags & ~CS_KNOWN_FLAGS:
        rep.err("unknown flags 0x%x" % (flags & ~CS_KNOWN_FLAGS))
    if adhoc_expected and not flags & CS_ADHOC:
        rep.err("no CMS signature but CS_ADHOC is not set")
    if not adhoc_expected and flags & CS_ADHOC:
        rep.err("CS_ADHOC set beside a CMS signature")
    if flags & CS_LINKER_SIGNED and nspecial:
        rep.note("CS_LINKER_SIGNED with special slots (ld64 writes none)")
    limit = code_limit64 or code_limit
    if code_limit64 and code_limit:
        rep.err("both codeLimit and codeLimit64 set")
    if limit != dataoff:
        rep.err("codeLimit %d is not the signature's offset %d" % (limit, dataoff))
    page = 1 << page_shift if page_shift else limit
    want_ncode = (limit + page - 1) // page if page else 0
    if ncode != want_ncode:
        rep.err("nCodeSlots %d, the code has %d pages of %d bytes" % (ncode, want_ncode, page))
    # identifier
    if not (hdr <= ident_off < length):
        rep.err("identOffset %d outside [%d, %d)" % (ident_off, hdr, length))
        ident = None
    else:
        end = cd.find(b"\0", ident_off)
        if end < 0 or end >= hash_off - nspecial * hash_size:
            rep.err("identifier not NUL-terminated before the hashes")
            ident = None
        else:
            ident = cd[ident_off:end].decode("utf-8", "replace")
            if not ident:
                rep.err("empty identifier")
    if team_off and not (hdr <= team_off < length and cd.find(b"\0", team_off) >= 0):
        rep.err("teamOffset %d bad" % team_off)
    if opts.get("ident") is not None and ident != opts["ident"]:
        rep.err("identifier %r, expected %r" % (ident, opts["ident"]))
    # hash area
    if hash_off - nspecial * hash_size < hdr:
        rep.err("special slots overlap the CodeDirectory header")
        return
    if hash_off + ncode * hash_size > length:
        rep.err("code hashes run past the CodeDirectory")
        return
    if opts.get("nspecial") is not None and nspecial != opts["nspecial"]:
        rep.err("nSpecialSlots %d, expected %d" % (nspecial, opts["nspecial"]))
    # executable segment (0x20400)
    if version >= 0x20400:
        if text:
            _n, _va, _vs, tfo, tfs = text[0]
            if exec_base != tfo:
                rep.err("execSegBase %d, __TEXT starts at %d" % (exec_base, tfo))
            if exec_limit != tfs:
                rep.err("execSegLimit %d, __TEXT file size %d" % (exec_limit, tfs))
        else:
            rep.err("no __TEXT segment for execSeg")
        if filetype == MH_EXECUTE and not exec_flags & 1:
            rep.err("execSegFlags lacks CS_EXECSEG_MAIN_BINARY on an executable")
    else:
        rep.note("CodeDirectory version 0x%x has no execSeg fields (codesign writes 0x20400+)" % version)
    # hardened runtime
    if flags & CS_RUNTIME:
        if version < 0x20500:
            rep.err("CS_RUNTIME with version 0x%x (needs 0x20500 for the runtime field)" % version)
        elif not runtime:
            rep.err("CS_RUNTIME with a zero runtime version")
        elif sdk is not None and runtime != sdk:
            rep.note("runtime version 0x%x, LC_BUILD_VERSION sdk 0x%x (codesign writes the sdk)" % (runtime, sdk))
    if opts.get("runtime") is True and not flags & CS_RUNTIME:
        rep.err("hardened runtime expected, CS_RUNTIME not set")
    if opts.get("runtime") is False and flags & CS_RUNTIME:
        rep.err("hardened runtime not expected, CS_RUNTIME set")
    # page hashes
    bad = 0
    for i in range(ncode):
        lo = i * page
        hi = min(lo + page, limit)
        h = hashlib.new(algo, img[lo:hi]).digest()
        want = cd[hash_off + i * hash_size:hash_off + (i + 1) * hash_size]
        if h != want:
            if bad < 3:
                rep.err("page %d [%d, %d) hash mismatch" % (i, lo, hi))
            bad += 1
    if bad > 3:
        rep.err("%d page hashes mismatch in all" % bad)
    # special slots
    zero = bytes(hash_size)
    for slot in range(1, nspecial + 1):
        got = cd[hash_off - slot * hash_size:hash_off - (slot - 1) * hash_size]
        blob = blobs.get(slot)
        if slot in (2, 5, 7):
            if blob is None:
                if got != zero:
                    rep.err("special slot %d has a hash but no blob" % slot)
            elif got != hashlib.new(algo, blob).digest():
                rep.err("special slot %d hash does not match its blob" % slot)
        elif slot in (1, 3):
            if got != zero:
                rep.note("special slot %d (%s) set: needs the bundle's file, not checked" % (slot, "Info.plist" if slot == 1 else "resources"))
        elif got != zero:
            rep.err("special slot %d set (nothing codesign writes for an executable)" % slot)
    for slot in (2, 5, 7):
        if slot in blobs and slot > nspecial:
            rep.err("blob of slot %d present but nSpecialSlots is %d (codesign: not sealed)" % (slot, nspecial))
    if opts.get("verbose"):
        cdhash = hashlib.new(algo, cd).digest()[:20].hex()
        rep.note("CodeDirectory v=0x%x flags=0x%x hashes=%d+%d page=%d ident=%r runtime=%s cdhash=%s"
                 % (version, flags, ncode, nspecial, page, ident,
                    "0x%x" % runtime if runtime is not None else "-", cdhash))


def main(argv):
    opts = {}
    files = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--expect-runtime":
            opts["runtime"] = True
        elif a == "--expect-no-runtime":
            opts["runtime"] = False
        elif a == "--expect-ident":
            i += 1
            opts["ident"] = argv[i]
        elif a == "--expect-entitlements":
            i += 1
            with open(argv[i], "rb") as f:
                opts["entitlements"] = f.read()
        elif a == "--expect-special":
            i += 1
            opts["nspecial"] = int(argv[i])
        elif a == "-v":
            opts["verbose"] = True
        elif a in ("-h", "--help"):
            print(__doc__)
            return 0
        else:
            files.append(a)
        i += 1
    if not files:
        print(__doc__)
        return 2
    failed = 0
    for path in files:
        with open(path, "rb") as f:
            data = f.read()
        for off, size, label in slices(data):
            rep = Report("%s %s" % (path, label))
            check_slice(data[off:off + size], rep, opts)
            for n in rep.notes:
                print("note %s: %s" % (rep.name, n))
            if rep.errors:
                failed += 1
                for e in rep.errors:
                    print("FAIL %s: %s" % (rep.name, e))
            else:
                print("ok   %s: signature valid" % rep.name)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

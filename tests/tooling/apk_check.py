#!/usr/bin/env python3
"""XT72: checks of an APK written by tools/apk.fd, with no Android tool.

  apk_check.py fake-so OUT [--machine 183] [--align 16384] [--type 3]
      a small ELF64 little-endian file (one PT_LOAD) to package
  apk_check.py genkey-ec OUT_BASE
      a P-256 key, deterministic, as OUT_BASE.der (PKCS#8) and .pem
  apk_check.py check APK --package P --lib-name N --label L [--abi A]
      [--min-sdk N] [--target-sdk N] [--version-code N] [--version-name S]
      [--asset NAME]... [--unsigned] [--no-v3] [--page-align BYTES]

`check` reads the APK with zipfile (every CRC), checks where each stored
entry's data starts (libraries at a multiple of --page-align, others at a
multiple of 4), parses AndroidManifest.xml as binary XML (string pool,
resource map, namespace and element chunks) and checks the NativeActivity
manifest, then finds the APK Signing Block, recomputes the v2/v3 chunked
SHA-256 content digest, checks each signer's signature over its signed
data (RSA PKCS#1 v1.5 or ECDSA P-256, in plain Python) and that the
certificate's public key is the signer's. Prints "ok ..." lines; exit 1 on
the first failure.
"""
import hashlib
import struct
import sys
import zipfile

# ── P-256 ──────────────────────────────────────────────────────────────
P = 0xffffffff00000001000000000000000000000000ffffffffffffffffffffffff
A = P - 3
B = 0x5ac635d8aa3a93e7b3ebbd55769886bc651d06b0cc53b0f63bce3c3e27d2604b
N = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551
G = (0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296,
     0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5)


def ec_add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    (x1, y1), (x2, y2) = p1, p2
    if x1 == x2 and (y1 + y2) % P == 0:
        return None
    if p1 == p2:
        lam = (3 * x1 * x1 + A) * pow(2 * y1, -1, P) % P
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, P) % P
    x3 = (lam * lam - x1 - x2) % P
    return (x3, (lam * (x1 - x3) - y1) % P)


def ec_mul(k, pt):
    r = None
    while k:
        if k & 1:
            r = ec_add(r, pt)
        pt = ec_add(pt, pt)
        k >>= 1
    return r


def ecdsa_verify(pub, msg, sig_der):
    t, r_s, _ = der_read(sig_der, 0)
    kids = der_children(sig_der, r_s)
    r = int.from_bytes(der_body(sig_der, kids[0]), "big")
    s = int.from_bytes(der_body(sig_der, kids[1]), "big")
    if not (0 < r < N and 0 < s < N) or pub[0] != 4 or len(pub) != 65:
        return False
    q = (int.from_bytes(pub[1:33], "big"), int.from_bytes(pub[33:], "big"))
    e = int.from_bytes(hashlib.sha256(msg).digest(), "big")
    w = pow(s, -1, N)
    pt = ec_add(ec_mul(e * w % N, G), ec_mul(r * w % N, q))
    return pt is not None and pt[0] % N == r


def rsa_verify(n, e, msg, sig):
    k = (n.bit_length() + 7) // 8
    if len(sig) != k:
        return False
    em = pow(int.from_bytes(sig, "big"), e, n).to_bytes(k, "big")
    info = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(msg).digest()
    return em == b"\x00\x01" + b"\xff" * (k - len(info) - 3) + b"\x00" + info


# ── DER ────────────────────────────────────────────────────────────────
def der_read(b, at):
    """(tag, (body_start, body_end), end)."""
    tag = b[at]
    ln = b[at + 1]
    at += 2
    if ln & 0x80:
        n = ln & 0x7F
        ln = int.from_bytes(b[at:at + n], "big")
        at += n
    return tag, (at, at + ln), at + ln


def der_children(b, span):
    out, at = [], span[0]
    while at < span[1]:
        t, s, end = der_read(b, at)
        out.append((t, s, at, end))
        at = end
    return out


def der_body(b, kid):
    return b[kid[1][0]:kid[1][1]]


def der_enc(tag, body):
    n = len(body)
    if n < 128:
        return bytes([tag, n]) + body
    nb = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([tag, 0x80 | len(nb)]) + nb + body


def cert_spki(cert):
    _, s, _ = der_read(cert, 0)
    tbs = der_children(cert, s)[0]
    kids = der_children(cert, tbs[1])
    at = 6 if kids[0][0] == 0xA0 else 5
    return cert[kids[at][2]:kids[at][3]]


def spki_key(spki):
    """('rsa', n, e) or ('ec', point)."""
    _, s, _ = der_read(spki, 0)
    alg, bits = der_children(spki, s)
    oid = der_body(spki, der_children(spki, alg[1])[0])
    key = der_body(spki, bits)[1:]
    if oid == bytes.fromhex("2a864886f70d010101"):
        _, ks, _ = der_read(key, 0)
        n, e = der_children(key, ks)
        return ("rsa", int.from_bytes(der_body(key, n), "big"), int.from_bytes(der_body(key, e), "big"))
    if oid == bytes.fromhex("2a8648ce3d0201"):
        return ("ec", key)
    raise ValueError("unknown key algorithm " + oid.hex())


# ── commands ───────────────────────────────────────────────────────────
def fake_so(out, machine=183, align=16384, etype=3):
    body = bytes((i * 7 + 3) & 255 for i in range(20000))
    hdr = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8)
    hdr += struct.pack("<HHIQQQIHHHHHH", etype, machine, 1, 0, 64, 0, 0, 64, 56, 1, 64, 0, 0)
    ph = struct.pack("<IIQQQQQQ", 1, 5, 0, 0, 0, 64 + 56 + len(body), 64 + 56 + len(body), align)
    with open(out, "wb") as f:
        f.write(hdr + ph + body)


def genkey_ec(base):
    d = int.from_bytes(hashlib.sha256(b"fides apk-check test key").digest(), "big") % (N - 1) + 1
    q = ec_mul(d, G)
    point = b"\x04" + q[0].to_bytes(32, "big") + q[1].to_bytes(32, "big")
    ec = der_enc(0x30, der_enc(0x02, b"\x01") + der_enc(0x04, d.to_bytes(32, "big"))
                 + der_enc(0xA1, der_enc(0x03, b"\x00" + point)))
    alg = der_enc(0x30, der_enc(0x06, bytes.fromhex("2a8648ce3d0201")) + der_enc(0x06, bytes.fromhex("2a8648ce3d030107")))
    pk8 = der_enc(0x30, der_enc(0x02, b"\x00") + alg + der_enc(0x04, ec))
    with open(base + ".der", "wb") as f:
        f.write(pk8)
    import base64
    b64 = base64.b64encode(pk8).decode()
    with open(base + ".pem", "w", newline="\n") as f:
        f.write("-----BEGIN PRIVATE KEY-----\n")
        for i in range(0, len(b64), 64):
            f.write(b64[i:i + 64] + "\n")
        f.write("-----END PRIVATE KEY-----\n")


class Fail(Exception):
    pass


def need(cond, msg):
    if not cond:
        raise Fail(msg)


# ── binary XML ─────────────────────────────────────────────────────────
ANDROID = "http://schemas.android.com/apk/res/android"
ATTR_IDS = {"label": 0x01010001, "name": 0x01010003, "hasCode": 0x0101000c, "debuggable": 0x0101000f,
            "exported": 0x01010010, "configChanges": 0x0101001f, "value": 0x01010024,
            "minSdkVersion": 0x0101020c, "versionCode": 0x0101021b, "versionName": 0x0101021c,
            "targetSdkVersion": 0x01010270, "extractNativeLibs": 0x010104ea}


def axml_parse(b):
    """A list of elements (name, {attr: value}, depth); android: attributes
    are named 'android:x' and checked against the resource map."""
    t, hs, size = struct.unpack_from("<HHI", b, 0)
    need(t == 3 and hs == 8 and size == len(b), "AXML header (type %x, size %d of %d)" % (t, size, len(b)))
    at, strings, resmap, elems, depth, nsmap = 8, [], [], [], 0, {}
    while at < len(b):
        t, hs, size = struct.unpack_from("<HHI", b, at)
        need(size >= 8 and at + size <= len(b), "chunk at %d overruns" % at)
        if t == 0x0001:
            cnt, styles, flags, sstart, _ = struct.unpack_from("<IIIII", b, at + 8)
            need(styles == 0, "styles in the pool")
            for i in range(cnt):
                off = at + sstart + struct.unpack_from("<I", b, at + hs + 4 * i)[0]
                if flags & 0x100:
                    n = b[off + 1]
                    strings.append(b[off + 2:off + 2 + n].decode())
                else:
                    n = struct.unpack_from("<H", b, off)[0]
                    if n & 0x8000:
                        n = ((n & 0x7FFF) << 16) | struct.unpack_from("<H", b, off + 2)[0]
                        off += 2
                    strings.append(b[off + 2:off + 2 + 2 * n].decode("utf-16-le"))
                    need(struct.unpack_from("<H", b, off + 2 + 2 * n)[0] == 0, "string %d not 0-terminated" % i)
            need(size % 4 == 0, "string pool not padded to 4")
        elif t == 0x0180:
            resmap = list(struct.unpack_from("<%dI" % ((size - 8) // 4), b, at + 8))
        elif t == 0x0100:
            _, _, pfx, uri = struct.unpack_from("<IIII", b, at + 8)
            nsmap[uri] = strings[pfx]
            need(strings[uri] == ANDROID and strings[pfx] == "android", "namespace")
        elif t == 0x0102:
            _, _, ns, name, astart, asize, cnt = struct.unpack_from("<IIIIHHH", b, at + 8)
            need(astart == 20 and asize == 20, "attribute layout")
            need(size == 16 + 20 + 20 * cnt, "element %s size" % strings[name])
            attrs, ids = {}, []
            for i in range(cnt):
                ans, an, raw, vs, _, dt, data = struct.unpack_from("<IIIHBBI", b, at + 36 + 20 * i)
                need(vs == 8, "Res_value size")
                key = strings[an]
                if ans != 0xFFFFFFFF:
                    need(strings[ans] == ANDROID, "attribute namespace")
                    need(an < len(resmap) and resmap[an] == ATTR_IDS.get(key), "resource id of android:" + key)
                    ids.append(resmap[an])
                    key = "android:" + key
                else:
                    ids.append(1 << 40)
                if dt == 0x03:
                    need(raw == data, "string attribute raw value")
                    attrs[key] = strings[data]
                elif dt == 0x12:
                    attrs[key] = data != 0
                elif dt in (0x10, 0x11):
                    attrs[key] = data
                else:
                    raise Fail("attribute type %x" % dt)
            need(ids == sorted(ids), "attributes of %s not in resource id order" % strings[name])
            elems.append((strings[name], attrs, depth))
            depth += 1
        elif t == 0x0103:
            depth -= 1
        elif t == 0x0101:
            pass
        else:
            raise Fail("unknown chunk %x" % t)
        at += size
    need(depth == 0, "unbalanced elements")
    return elems


# ── signing block ──────────────────────────────────────────────────────
def lp_items(b):
    out, at = [], 0
    while at < len(b):
        n = struct.unpack_from("<I", b, at)[0]
        out.append(b[at + 4:at + 4 + n])
        at += 4 + n
    need(at == len(b), "length-prefixed sequence overruns")
    return out


def lp_one(b, at):
    n = struct.unpack_from("<I", b, at)[0]
    return b[at + 4:at + 4 + n], at + 4 + n


def chunk_digest(sections):
    ds = []
    for s in sections:
        for i in range(0, len(s), 1 << 20):
            c = s[i:i + (1 << 20)]
            ds.append(hashlib.sha256(b"\xa5" + struct.pack("<I", len(c)) + c).digest())
    return hashlib.sha256(b"\x5a" + struct.pack("<I", len(ds)) + b"".join(ds)).digest()


def check_signer(signer, v3, digest, want_strip):
    sd, at = lp_one(signer, 0)
    if v3:
        smin, smax = struct.unpack_from("<II", signer, at)
        at += 8
    sigs, at = lp_one(signer, at)
    pub, at = lp_one(signer, at)
    need(at == len(signer), "signer has trailing bytes")
    dseq, a2 = lp_one(sd, 0)
    certs, a2 = lp_one(sd, a2)
    if v3:
        dmin, dmax = struct.unpack_from("<II", sd, a2)
        a2 += 8
        need((dmin, dmax) == (smin, smax), "v3 SDK range differs between signer and signed data")
        need(dmin <= 28 and dmax == 0x7FFFFFFF, "v3 SDK range %d..%x" % (dmin, dmax))
    attrs, a2 = lp_one(sd, a2)
    attr_ids = [struct.unpack_from("<I", x, 0)[0] for x in lp_items(attrs)]
    need((0xbeeff00d in attr_ids) == want_strip, "stripping protection attribute present=%s" % (not want_strip))
    digests = [(struct.unpack_from("<I", x, 0)[0], lp_one(x, 4)[0]) for x in lp_items(dseq)]
    need(len(digests) == 1 and digests[0][1] == digest, "content digest does not match the APK")
    cert_list = lp_items(certs)
    need(len(cert_list) == 1, "one certificate")
    need(cert_spki(cert_list[0]) == pub, "certificate public key is not the signer's")
    key = spki_key(pub)
    sig_list = [(struct.unpack_from("<I", x, 0)[0], lp_one(x, 4)[0]) for x in lp_items(sigs)]
    need(len(sig_list) == 1 and sig_list[0][0] == digests[0][0], "signature algorithm")
    alg, sig = sig_list[0]
    if key[0] == "rsa":
        need(alg == 0x0103, "RSA algorithm id %x" % alg)
        need(rsa_verify(key[1], key[2], sd, sig), "RSA signature does not verify")
    else:
        need(alg == 0x0201, "ECDSA algorithm id %x" % alg)
        need(ecdsa_verify(key[1], sd, sig), "ECDSA signature does not verify")
    # the self-signed certificate verifies under its own key
    _, cs, _ = der_read(cert_list[0], 0)
    tbs, _, sigbits = der_children(cert_list[0], cs)
    tbs_bytes = cert_list[0][tbs[2]:tbs[3]]
    csig = der_body(cert_list[0], sigbits)[1:]
    ok = rsa_verify(key[1], key[2], tbs_bytes, csig) if key[0] == "rsa" else ecdsa_verify(key[1], tbs_bytes, csig)
    return key[0], ok


def check(apk, o):
    data = open(apk, "rb").read()
    z = zipfile.ZipFile(apk)
    need(z.testzip() is None, "a CRC does not match")
    names = z.namelist()
    print("ok   zip: %d entries, every CRC matches" % len(names))
    for info in z.infolist():
        nlen, xlen = struct.unpack_from("<HH", data, info.header_offset + 26)
        start = info.header_offset + 30 + nlen + xlen
        need(data[info.header_offset:info.header_offset + 4] == b"PK\x03\x04", "local header of " + info.filename)
        if info.compress_type == 0:
            al = o["page_align"] if info.filename.startswith("lib/") else 4
            need(start % al == 0, "%s data at %d, not a multiple of %d" % (info.filename, start, al))
        need(info.flag_bits & 8 == 0, "data descriptor in " + info.filename)
    lib = "lib/%s/lib%s.so" % (o["abi"], o["lib_name"])
    need(lib in names, lib + " missing")
    need(z.getinfo(lib).compress_type == 0, lib + " is compressed")
    need("resources.arsc" not in names and "classes.dex" not in names, "unexpected resources.arsc/classes.dex")
    for a in o["assets"]:
        need("assets/" + a in names, "assets/" + a + " missing")
    print("ok   %s stored at a multiple of %d; stored entries 4-aligned; %d assets" % (lib, o["page_align"], len(o["assets"])))

    elems = axml_parse(z.read("AndroidManifest.xml"))
    by = {}
    for name, attrs, depth in elems:
        by.setdefault(name, []).append((attrs, depth))
    m = by["manifest"][0][0]
    need(elems[0][0] == "manifest" and m["package"] == o["package"], "manifest package")
    need(m["android:versionCode"] == o["version_code"] and m["android:versionName"] == o["version_name"], "version")
    sdk = by["uses-sdk"][0][0]
    need(sdk["android:minSdkVersion"] == o["min_sdk"] and sdk["android:targetSdkVersion"] == o["target_sdk"], "uses-sdk")
    app = by["application"][0][0]
    need(app["android:hasCode"] is False and app["android:label"] == o["label"], "application hasCode/label")
    need(app["android:extractNativeLibs"] is False, "extractNativeLibs")
    act = by["activity"][0][0]
    need(act["android:name"] == "android.app.NativeActivity" and act["android:exported"] is True, "activity")
    md = by["meta-data"][0][0]
    need(md["android:name"] == "android.app.lib_name" and md["android:value"] == o["lib_name"], "lib_name meta-data")
    need(by["action"][0][0]["android:name"] == "android.intent.action.MAIN", "MAIN action")
    need(by["category"][0][0]["android:name"] == "android.intent.category.LAUNCHER", "LAUNCHER category")
    need([e[2] for e in elems] == [0, 1, 1, 2, 3, 3, 4, 4], "element nesting %s" % [(e[0], e[2]) for e in elems])
    print("ok   AndroidManifest.xml: binary XML parses; %s, NativeActivity, lib_name %s, minSdk %d, targetSdk %d"
          % (o["package"], o["lib_name"], o["min_sdk"], o["target_sdk"]))

    eocd = len(data) - 22
    need(data[eocd:eocd + 4] == b"PK\x05\x06", "end record is not the last 22 bytes")
    cd_size, cd_off = struct.unpack_from("<II", data, eocd + 12)
    need(cd_off + cd_size == eocd, "central directory does not end at the end record")
    magic = data[cd_off - 16:cd_off]
    if o["unsigned"]:
        need(magic != b"APK Sig Block 42", "an unsigned APK has a signing block")
        print("ok   unsigned, no signing block")
        return
    need(magic == b"APK Sig Block 42", "no APK Signing Block before the central directory")
    size2 = struct.unpack_from("<Q", data, cd_off - 24)[0]
    blk = cd_off - size2 - 8
    need(blk >= 0 and struct.unpack_from("<Q", data, blk)[0] == size2, "signing block sizes")
    pairs, at = {}, blk + 8
    while at < cd_off - 24:
        n = struct.unpack_from("<Q", data, at)[0]
        pid = struct.unpack_from("<I", data, at + 8)[0]
        pairs[pid] = data[at + 12:at + 8 + n]
        at += 8 + n
    need(at == cd_off - 24, "signing block pairs overrun")
    eocd_orig = bytearray(data[eocd:])
    struct.pack_into("<I", eocd_orig, 16, blk)
    digest = chunk_digest([data[:blk], data[cd_off:eocd], bytes(eocd_orig)])
    need(0x7109871a in pairs, "no v2 block")
    want_v3 = not o["no_v3"]
    need((0xf05368c0 in pairs) == want_v3, "v3 block present=%s" % (not want_v3))
    for pid, v3 in ((0x7109871a, False), (0xf05368c0, True)):
        if pid not in pairs:
            continue
        signers = lp_items(lp_one(pairs[pid], 0)[0])
        need(len(signers) == 1, "one signer")
        kind, cert_ok = check_signer(signers[0], v3, digest, want_v3 and not v3)
        need(cert_ok, "the certificate's own signature does not verify")
        print("ok   v%d signer: content digest matches, %s signature verifies, certificate key matches"
              % (3 if v3 else 2, kind.upper()))


def main(av):
    if len(av) < 3:
        print(__doc__)
        return 2
    cmd = av[1]
    if cmd == "fake-so":
        kw = {"machine": 183, "align": 16384, "etype": 3}
        i = 3
        while i < len(av):
            kw[{"--machine": "machine", "--align": "align", "--type": "etype"}[av[i]]] = int(av[i + 1])
            i += 2
        fake_so(av[2], **kw)
        return 0
    if cmd == "genkey-ec":
        genkey_ec(av[2])
        return 0
    if cmd != "check":
        print(__doc__)
        return 2
    o = {"package": "", "lib_name": "", "label": "", "abi": "arm64-v8a", "min_sdk": 24, "target_sdk": 35,
         "version_code": 1, "version_name": "1.0", "assets": [], "unsigned": False, "no_v3": False,
         "page_align": 16384}
    i = 3
    while i < len(av):
        a = av[i]
        if a in ("--unsigned", "--no-v3"):
            o[a[2:].replace("-", "_")] = True
            i += 1
            continue
        k = a[2:].replace("-", "_")
        if k == "asset":
            o["assets"].append(av[i + 1])
        elif k in ("min_sdk", "target_sdk", "version_code", "page_align"):
            o[k] = int(av[i + 1])
        else:
            o[k] = av[i + 1]
        i += 2
    try:
        check(av[2], o)
    except (Fail, KeyError, IndexError, ValueError, struct.error, zipfile.BadZipFile) as e:
        print("FAIL %s: %s: %s" % (av[2], type(e).__name__, e))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

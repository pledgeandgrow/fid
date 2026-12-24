#!/usr/bin/env python3
"""Extract and independently inspect XT81 CodeDirectory and CMS blobs."""
from pathlib import Path
import argparse
import base64
import hashlib
import struct

ap = argparse.ArgumentParser()
ap.add_argument('image')
ap.add_argument('--out', required=True)
ap.add_argument('--cert')
ap.add_argument('--kind', choices=('adhoc', 'rsa', 'ec'), required=True)
a = ap.parse_args()
b = Path(a.image).read_bytes()
assert struct.unpack_from('<I', b, 0)[0] == 0xfeedfacf
ncmds = struct.unpack_from('<I', b, 16)[0]
p, sig = 32, None
for _ in range(ncmds):
    cmd, sz = struct.unpack_from('<II', b, p)
    assert sz >= 8 and p + sz <= len(b)
    if cmd == 0x1d:
        assert sig is None
        sig = struct.unpack_from('<II', b, p + 8)
    p += sz
assert sig and sig[0] + sig[1] <= len(b)
sb = b[sig[0]:sig[0] + sig[1]]
be32 = lambda d, o: struct.unpack_from('>I', d, o)[0]
assert be32(sb, 0) == 0xfade0cc0 and be32(sb, 4) == len(sb)
blobs = {}
blob_ends = []
for i in range(be32(sb, 8)):
    ty, off = struct.unpack_from('>II', sb, 12 + 8 * i)
    assert ty not in blobs and off + 8 <= len(sb)
    ln = be32(sb, off + 4)
    assert ln >= 8 and off + ln <= len(sb)
    blobs[ty] = sb[off:off + ln]
    blob_ends.append(off + ln)
assert not any(sb[max(blob_ends):]), 'nonzero SuperBlob trailing padding'
cd, wrapper = blobs[0], blobs[0x10000]
assert be32(cd, 0) == 0xfade0c02 and be32(cd, 4) == len(cd)
assert be32(wrapper, 0) == 0xfade0b01 and be32(wrapper, 4) == len(wrapper)
flags = be32(cd, 12)
if a.kind == 'adhoc':
    assert flags & 2 and len(wrapper) == 8
else:
    assert not (flags & 2), 'CS_ADHOC must be clear with nonempty CMS'
    assert len(wrapper) > 8

# Independently rebuild every CodeDirectory hash from the final Mach-O.
hash_offset = be32(cd, 16)
ident_offset = be32(cd, 20)
n_special = be32(cd, 24)
n_code = be32(cd, 28)
code_limit = be32(cd, 32)
hash_size, hash_type, page_shift = cd[36], cd[37], cd[39]
assert (hash_size, hash_type, page_shift) == (32, 2, 12)
assert code_limit == sig[0] and n_code == (code_limit + 4095) // 4096
assert ident_offset < hash_offset and cd[ident_offset:].split(b'\0', 1)[0]
assert hash_offset + n_code * 32 <= len(cd)
for i in range(n_code):
    lo = i * 4096
    got = cd[hash_offset + i * 32:hash_offset + (i + 1) * 32]
    assert got == hashlib.sha256(b[lo:min(lo + 4096, code_limit)]).digest(), f'code slot {i}'
for slot in range(1, n_special + 1):
    got = cd[hash_offset - slot * 32:hash_offset - (slot - 1) * 32]
    if slot in blobs:
        assert got == hashlib.sha256(blobs[slot]).digest(), f'special slot {slot}'
    else:
        assert got == bytes(32), f'empty special slot {slot}'
assert set(blobs).issubset({0, 2, 5, 7, 0x10000})

out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
(out / 'cd.bin').write_bytes(cd)
print(f'ok CodeDirectory {len(cd)} bytes: {n_code} page hashes, {n_special} special slots, flags 0x{flags:x}')
if a.kind == 'adhoc':
    print('ok ad-hoc compatibility: empty CMS BlobWrapper')
    raise SystemExit(0)

cms = wrapper[8:]
(out / 'cms.der').write_bytes(cms)

# Strict-enough DER navigation with exact bounds and no indefinite lengths.
def tlv(d, p=0):
    assert p + 2 <= len(d)
    start = p
    tag = d[p]; p += 1
    n = d[p]; p += 1
    if n & 128:
        k = n & 127
        assert 0 < k <= 4 and p + k <= len(d)
        n = int.from_bytes(d[p:p+k], 'big'); p += k
    assert p + n <= len(d)
    return tag, p, p + n, start

def kids(d, tag, p=0):
    t, s, e, _ = tlv(d, p)
    assert t == tag
    out = []
    while s < e:
        t2, s2, e2, raw = tlv(d, s)
        out.append((t2, s2, e2, raw))
        s = e2
    assert s == e
    return out

def raw(d, node):
    return d[node[3]:node[2]]

def oid(d, node):
    assert node[0] == 6
    body = d[node[1]:node[2]]
    vals = [body[0] // 40, body[0] % 40]
    n = 0
    for x in body[1:]:
        n = (n << 7) | (x & 127)
        if x < 128:
            vals.append(n); n = 0
    return '.'.join(map(str, vals))

assert a.cert
top = kids(cms, 0x30)
assert oid(cms, top[0]) == '1.2.840.113549.1.7.2'
assert top[1][0] == 0xa0
sd = kids(cms, 0x30, top[1][1])
assert len(sd) == 5, 'SignedData: version, digests, detached content, certs, signerInfos'
assert cms[sd[0][1]] == 1
assert oid(cms, kids(cms, 0x30, kids(cms, 0x31, sd[1][3])[0][3])[0]) == '2.16.840.1.101.3.4.2.1'
encap = kids(cms, 0x30, sd[2][3])
assert oid(cms, encap[0]) == '1.2.840.113549.1.7.1' and len(encap) == 1
assert sd[3][0] == 0xa0
cert_der = Path(a.cert).read_bytes()
if b'-----BEGIN' in cert_der:
    cert_der = base64.b64decode(b''.join(x for x in cert_der.splitlines() if not x.startswith(b'-')))
# The certificate's exact DER is the single element in [0] certificates.
cert_node = tlv(cms, sd[3][1])
assert raw(cms, cert_node) == cert_der
signer = kids(cms, 0x30, kids(cms, 0x31, sd[4][3])[0][3])
assert len(signer) == 6 and cms[signer[0][1]] == 1
sid = kids(cms, 0x30, signer[1][3])
ctbs = kids(cert_der, 0x30, kids(cert_der, 0x30)[0][3])
serial_index = 1 if ctbs[0][0] == 0xa0 else 0
assert raw(cms, sid[0]) == raw(cert_der, ctbs[serial_index + 2])
assert raw(cms, sid[1]) == raw(cert_der, ctbs[serial_index])
assert signer[3][0] == 0xa0
attrs = []
p = signer[3][1]
while p < signer[3][2]:
    n = tlv(cms, p); attrs.append(n); p = n[2]
by_oid = {}
for n in attrs:
    parts = kids(cms, 0x30, n[3])
    by_oid[oid(cms, parts[0])] = parts[1]
assert oid(cms, kids(cms, 0x31, by_oid['1.2.840.113549.1.9.3'][3])[0]) == '1.2.840.113549.1.7.1'
md = kids(cms, 0x31, by_oid['1.2.840.113549.1.9.4'][3])[0]
assert md[0] == 4 and cms[md[1]:md[2]] == hashlib.sha256(cd).digest()
alg = kids(cms, 0x30, signer[4][3])
want = '1.2.840.113549.1.1.11' if a.kind == 'rsa' else '1.2.840.10045.4.3.2'
assert oid(cms, alg[0]) == want
assert signer[5][0] == 4 and signer[5][2] > signer[5][1]
print(f'ok {a.kind}: detached id-data, SHA-256, issuer+serial, certificate, signed contentType/messageDigest, {want}')
print(f'ok CMS {len(cms)} bytes, CS_ADHOC clear')

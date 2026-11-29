#!/usr/bin/env python3
"""Oracle of tests/ml/test_model_sign.fd (aiml-roadmap AI65).

Writes tests/ml/oracle/model_sign.json: the files of a small model, their
SHA-256 (hashlib), the manifest text stdlib/model_sign.fd must write for
them, its Ed25519 signature under a fixed seed and the signature file's
text, the public key of a second ("wrong") seed and a forged signature
file (the pinned key's name on a signature made with the wrong seed).

Ed25519 is the RFC 8032 section 6 reference code (pure Python, checked on
the RFC's test vectors 1 and 2 below), so the oracle does not depend on
Fides's ed25519.fd. Deterministic: fixed seeds and contents.
"""

import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

# ─── RFC 8032 section 6 ─────────────────────────────────────────────────

p = 2 ** 255 - 19
d = -121665 * pow(121666, p - 2, p) % p
q = 2 ** 252 + 27742317777372353535851937790883648493
SQRT_M1 = pow(2, (p - 1) // 4, p)


def sha512(s):
    return hashlib.sha512(s).digest()


def point_add(P, Q):
    A = (P[1] - P[0]) * (Q[1] - Q[0]) % p
    B = (P[1] + P[0]) * (Q[1] + Q[0]) % p
    C = 2 * P[3] * Q[3] * d % p
    D = 2 * P[2] * Q[2] % p
    E, F, G, H = B - A, D - C, D + C, B + A
    return (E * F % p, G * H % p, F * G % p, E * H % p)


def point_mul(s, P):
    Q = (0, 1, 1, 0)
    while s > 0:
        if s & 1:
            Q = point_add(Q, P)
        P = point_add(P, P)
        s >>= 1
    return Q


def recover_x(y, sign):
    if y >= p:
        return None
    x2 = (y * y - 1) * pow(d * y * y + 1, p - 2, p)
    if x2 == 0:
        return None if sign else 0
    x = pow(x2, (p + 3) // 8, p)
    if (x * x - x2) % p != 0:
        x = x * SQRT_M1 % p
    if (x * x - x2) % p != 0:
        return None
    if (x & 1) != sign:
        x = p - x
    return x


g_y = 4 * pow(5, p - 2, p) % p
g_x = recover_x(g_y, 0)
G = (g_x, g_y, 1, g_x * g_y % p)


def point_compress(P):
    zinv = pow(P[2], p - 2, p)
    x = P[0] * zinv % p
    y = P[1] * zinv % p
    return int.to_bytes(y | ((x & 1) << 255), 32, "little")


def secret_expand(secret):
    h = sha512(secret)
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def secret_to_public(secret):
    a, _ = secret_expand(secret)
    return point_compress(point_mul(a, G))


def sha512_modq(s):
    return int.from_bytes(sha512(s), "little") % q


def sign(secret, msg):
    a, prefix = secret_expand(secret)
    A = point_compress(point_mul(a, G))
    r = sha512_modq(prefix + msg)
    Rs = point_compress(point_mul(r, G))
    h = sha512_modq(Rs + A + msg)
    s = (r + h * a) % q
    return Rs + int.to_bytes(s, 32, "little")


# RFC 8032 7.1, tests 1 and 2
_t1 = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
assert secret_to_public(_t1).hex() == "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
assert sign(_t1, b"").hex() == ("e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bac"
                                "c61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b")
_t2 = bytes.fromhex("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb")
assert secret_to_public(_t2).hex() == "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c"
assert sign(_t2, bytes([0x72])).hex() == ("92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"
                                          "085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00")

# ─── The model ──────────────────────────────────────────────────────────

SEED = bytes(range(32))
WRONG_SEED = bytes(range(100, 132))
NAME = "tiny-test-model"
MIN_ENGINE = "0.8.7"
FORMAT_VERSION = 1

FILES = {
    "config.json": b'{"hidden": 8, "layers": 2, "vocab": 16}\n',
    "tokenizer.txt": b"a\nb\nc\n<eos>\n",
    "weights/w.bin": bytes((i * 37 + 11) & 255 for i in range(300)),
}


def json_str(s):
    out = ['"']
    for ch in s:
        c = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif c < 32:
            out.append("\\u00%02x" % c)
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def manifest_text(name, min_engine, fv, files):
    s = '{\n  "fides_model": 1,\n  "format_version": %d,\n  "min_engine": %s,\n  "name": %s,\n  "files": [' % (
        fv, json_str(min_engine), json_str(name))
    paths = sorted(files)
    for i, pth in enumerate(paths):
        if i > 0:
            s += ","
        s += '\n    {"path": %s, "size": %d, "sha256": %s}' % (
            json_str(pth), len(files[pth]), json_str(hashlib.sha256(files[pth]).hexdigest()))
    if paths:
        s += "\n  "
    s += "]\n}\n"
    return s


def sig_text(pk, sig):
    return '{"alg": "ed25519", "public_key": "%s", "signature": "%s"}\n' % (pk.hex(), sig.hex())


def main():
    m = manifest_text(NAME, MIN_ENGINE, FORMAT_VERSION, FILES)
    mb = m.encode()
    pk = secret_to_public(SEED)
    sig = sign(SEED, mb)
    wrong_pk = secret_to_public(WRONG_SEED)
    forged = sign(WRONG_SEED, mb)
    # sanity: a manifest whose JSON parses and lists every file
    j = json.loads(m)
    assert [f["path"] for f in j["files"]] == sorted(FILES)
    doc = {
        "name": "model_sign",
        "function": "model_sign::ms_sign_dir, ms_verify_dir",
        "reference": "hashlib sha256; Ed25519 per RFC 8032 section 6 (reference code, checked on RFC test vectors 1 and 2)",
        "generator": "tests/ml/oracle/gen_model_sign.py",
        "tolerance": {"kind": "exact"},
        "seed": SEED.hex(),
        "public_key": pk.hex(),
        "wrong_seed": WRONG_SEED.hex(),
        "wrong_public_key": wrong_pk.hex(),
        "model_name": NAME,
        "min_engine": MIN_ENGINE,
        "format_version": FORMAT_VERSION,
        "manifest": m,
        "manifest_sha256": hashlib.sha256(mb).hexdigest(),
        "signature": sig.hex(),
        "signature_file": sig_text(pk, sig),
        "forged_signature_file": sig_text(pk, forged),
        "cases": [
            {"id": "file/" + pth, "path": pth, "data": FILES[pth].hex(),
             "sha256": hashlib.sha256(FILES[pth]).hexdigest()}
            for pth in sorted(FILES)
        ],
    }
    path = os.path.join(HERE, "model_sign.json")
    with open(path, "w", newline="\n") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    print("wrote " + os.path.relpath(path))


if __name__ == "__main__":
    main()

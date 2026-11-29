"""Oracles for stdlib/half.fd (aiml-roadmap AI7): tests/ml/oracle/half_*.json.

NumPy's float16 and ml_dtypes' bfloat16 are the reference:
  half_f16_all.json   every f16 pattern to f32 (np.float16 -> np.float32):
                      a hash of the 65,536 f32 patterns, and spot values;
  half_bf16_all.json  every bf16 pattern to f32 (ml_dtypes), and ml_dtypes'
                      f32 -> bf16 of each of those f32 (NaN canonical);
  half_round.json     f32 -> f16 / bf16 of random f32 patterns, f64 -> f16 /
                      bf16 of random f64 in and around the ranges (hashes),
                      and spot cases (ties, overflow, subnormals, NaN);
  half_arith.json     + - * / and sqrt of random pairs of patterns (hashes,
                      a NaN result counted as one NaN), and spot cases;
  half_print.json     str(np.float16) and str(ml_dtypes.bfloat16) of a
                      spread of patterns, and the hash of all 65,536 of
                      each (tests/ml/half_print_all.sh checks those).

The random inputs come from nn_init.fd's keyed SplitMix64 (stream_key,
stream_draw), replicated here, so the test makes the same inputs itself
and the files stay small. The hash is FNV-1a over 64-bit words:
  h = 0xcbf29ce484222325; for each word w: h = (h ^ w) * 0x100000001b3 mod 2^64
(a string: each byte a word, then the word 256).
"""
import json
import os

import ml_dtypes
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MASK = (1 << 64) - 1
GAMMA = 0x9E3779B97F4A7C15
BF16 = ml_dtypes.bfloat16


def mix(z):
    z &= MASK
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
    return z ^ (z >> 31)


def stream_key(seed, pid):
    a = mix(seed + GAMMA)
    b = mix(pid * 0xD1B54A32D192ED03 + GAMMA)
    return mix(a ^ b)


def draw(key, i, j):
    ek = mix(key + (i + 1) * GAMMA)
    return mix(ek + (j + 1) * GAMMA)


class Fnv:
    def __init__(self):
        self.h = 0xCBF29CE484222325

    def word(self, w):
        self.h = ((self.h ^ (w & MASK)) * 0x100000001B3) & MASK

    def text(self, s):
        for b in s.encode("ascii"):
            self.word(b)
        self.word(256)

    def hex(self):
        return "%016x" % self.h


def u16(a):
    return np.array(a, dtype=np.uint16)


def f16_of(bits):
    return u16(bits).view(np.float16)


def bf16_of(bits):
    return u16(bits).view(BF16)


def f32_of(bits):
    return np.array(bits, dtype=np.uint32).view(np.float32)


def bits32(a):
    return a.astype(np.float32).view(np.uint32)


def bits16(a):
    return a.view(np.uint16)


def write(name, obj):
    path = os.path.join(HERE, name + ".json")
    with open(path, "w", newline="\n") as f:
        json.dump(obj, f, indent=1)
        f.write("\n")
    print("wrote", path, os.path.getsize(path), "bytes")


ALL = np.arange(65536, dtype=np.uint16)
SPOT16 = [0x0000, 0x8000, 0x0001, 0x8001, 0x03FF, 0x0400, 0x3C00, 0xBC00, 0x3555, 0x2E66,
          0x7BFF, 0xFBFF, 0x7C00, 0xFC00, 0x7C01, 0x7DFF, 0x7E00, 0x7FFF, 0xFC01, 0xFE00,
          0xFFFF, 0x4248, 0x5640, 0x0200, 0x83FF]
SPOT_BF = [0x0000, 0x8000, 0x0001, 0x8001, 0x007F, 0x0080, 0x3F80, 0xBF80, 0x4049, 0x3EAB,
           0x7F7F, 0xFF7F, 0x7F80, 0xFF80, 0x7F81, 0x7FBF, 0x7FC0, 0x7FFF, 0xFF81, 0xFFC0,
           0xFFFF, 0x4CBF, 0x0040]


def gen_all():
    f = bits32(f16_of(ALL))
    h = Fnv()
    for w in f:
        h.word(int(w))
    back = bits16(f.view(np.float32).astype(np.float16))
    assert (back == ALL).all(), "numpy f16 -> f32 -> f16 is not the identity"
    cases = [{"id": "f16/%04x" % b, "h": b, "want": int(f[b])} for b in SPOT16]
    write("half_f16_all", {
        "name": "half_f16_all", "function": "half::f16_to_f32_bits, f16_from_f32_bits",
        "reference": "numpy %s float16 -> float32 (npy_halfbits_to_floatbits) and back" % np.__version__,
        "generator": "tests/ml/oracle/gen_half.py", "tolerance": {"kind": "exact"},
        "hash_f32": h.hex(), "count": 65536, "cases": cases})

    fb = bits32(bf16_of(ALL))
    h1 = Fnv()
    for w in fb:
        h1.word(int(w))
    bb = bits16(fb.view(np.float32).astype(BF16))
    h2 = Fnv()
    for w in bb:
        h2.word(int(w))
    nan_changed = int((bb != ALL).sum())
    assert nan_changed == 252, nan_changed
    cases = [{"id": "bf16/%04x" % b, "h": b, "want": int(fb[b]), "back": int(bb[b])} for b in SPOT_BF]
    write("half_bf16_all", {
        "name": "half_bf16_all", "function": "half::bf16_to_f32_bits, bf16_from_f32_bits(_keep)",
        "reference": "ml_dtypes %s bfloat16 -> float32 and back (numpy %s)" % (ml_dtypes.__version__, np.__version__),
        "generator": "tests/ml/oracle/gen_half.py", "tolerance": {"kind": "exact"},
        "hash_f32": h1.hex(), "hash_back": h2.hex(), "count": 65536,
        "back_changed": nan_changed,
        "note": "ml_dtypes gives 0x7FC0 / 0xFFC0 for every NaN: 252 NaN patterns do not come back through it",
        "cases": cases})


N32 = 8192
N64 = 4096
SEED_R = 7


def r32_inputs():
    k = stream_key(SEED_R, 1)
    return np.array([draw(k, i, 0) & 0xFFFFFFFF for i in range(N32)], dtype=np.uint32)


def r64_inputs(pid, e_lo, e_mask):
    k = stream_key(SEED_R, pid)
    out = []
    for i in range(N64):
        w = draw(k, i, 0)
        e = e_lo + ((w >> 52) & e_mask)
        b = (w & (1 << 63)) | (e << 52) | (w & ((1 << 52) - 1))
        out.append(b)
    return np.array(out, dtype=np.uint64)


def gen_round():
    x32 = r32_inputs()
    f = x32.view(np.float32)
    r16 = bits16(f.astype(np.float16))
    rbf = bits16(f.astype(BF16))
    h16, hbf = Fnv(), Fnv()
    for a, b in zip(r16, rbf):
        h16.word(int(a))
        hbf.word(int(b))
    x64f16 = r64_inputs(2, 990, 63)
    x64bf = r64_inputs(3, 896, 255)
    d16 = bits16(x64f16.view(np.float64).astype(np.float16))
    dbf = bits16(x64bf.view(np.float64).astype(BF16))
    g16, gbf = Fnv(), Fnv()
    for a in d16:
        g16.word(int(a))
    for a in dbf:
        gbf.word(int(a))
    spot32 = [0x3F800000, 0x3F801000, 0x3F803000, 0x3F802000, 0x3F806000, 0x477FEFFF, 0x477FF000,
              0x33000000, 0x33000001, 0x33C00000, 0x387FC000, 0x387FE000, 0x7F800000, 0xFF800000,
              0x7F800001, 0x7FC00000, 0xFFC00001, 0x7FBFFFFF, 0x3F808000, 0x3F818000, 0x3F818001,
              0x7F7FFFFF, 0x7F7F7FFF, 0x00010000, 0x00008000, 0x00018000, 0x80000000, 0x2F800000]
    s32 = np.array(spot32, dtype=np.uint32).view(np.float32)
    c16 = bits16(s32.astype(np.float16))
    cbf = bits16(s32.astype(BF16))
    cases = []
    for i, w in enumerate(spot32):
        cases.append({"id": "f32/%08x" % w, "kind": "f32", "x": w, "f16": int(c16[i]), "bf16": int(cbf[i])})
    spot64 = [1.0 + 2.0 ** -11, 1.0 + 2.0 ** -11 + 2.0 ** -40, 1.0 + 3 * 2.0 ** -11, 65519.99, 65520.0,
              2.0 ** -25, 2.0 ** -25 + 2.0 ** -60, 1.0 + 2.0 ** -8 + 2.0 ** -30, 1.0 + 2.0 ** -8,
              3.4e38, 3.39e38, 1e-40, -0.0, 0.1, -2.5e-8]
    s64 = np.array(spot64, dtype=np.float64)
    e16 = bits16(s64.astype(np.float16))
    ebf = bits16(s64.astype(BF16))
    for i, x in enumerate(spot64):
        b = int(s64[i:i + 1].view(np.uint64)[0])
        cases.append({"id": "f64/%016x" % b, "kind": "f64", "x": "%016x" % b, "f16": int(e16[i]), "bf16": int(ebf[i])})
    write("half_round", {
        "name": "half_round", "function": "half::f16_from_f32_bits, bf16_from_f32_bits, f16_from_f64, bf16_from_f64",
        "reference": "numpy %s float32/float64 -> float16, ml_dtypes %s -> bfloat16" % (np.__version__, ml_dtypes.__version__),
        "generator": "tests/ml/oracle/gen_half.py", "tolerance": {"kind": "exact"},
        "seed": SEED_R, "n32": N32, "n64": N64,
        "inputs": "f32: stream_draw(stream_key(7, 1), i, 0) & 0xFFFFFFFF; f64 for f16: stream 2, exponent 990 + (w >> 52 & 63); for bf16: stream 3, exponent 896 + (w >> 52 & 255); sign and mantissa from w",
        "hash_f32_f16": h16.hex(), "hash_f32_bf16": hbf.hex(), "hash_f64_f16": g16.hex(), "hash_f64_bf16": gbf.hex(),
        "cases": cases})


NP = 2048
OPS = ["add", "sub", "mul", "div", "sqrt"]


def canon(bits, nan_mask_exp, nan_word):
    out = []
    for b in bits:
        b = int(b)
        if (b & 0x7FFF) > nan_mask_exp:
            b = nan_word
        out.append(b)
    return out


def arith(t, a, b, op):
    x = a.view(t)
    y = b.view(t)
    with np.errstate(all="ignore"):
        if op == "add":
            r = x + y
        elif op == "sub":
            r = x - y
        elif op == "mul":
            r = x * y
        elif op == "div":
            r = x / y
        else:
            r = np.sqrt(x)
    return bits16(r.astype(t))


def ref_via_f32(t, a, b, op):
    """The definition: the f32 operation on the widened values, rounded."""
    x = a.view(t).astype(np.float32)
    y = b.view(t).astype(np.float32)
    with np.errstate(all="ignore"):
        r = {"add": x + y, "sub": x - y, "mul": x * y, "div": x / y, "sqrt": np.sqrt(x)}[op]
    return bits16(r.astype(t))


def gen_arith():
    k = stream_key(SEED_R, 4)
    a = u16([draw(k, i, 0) & 0xFFFF for i in range(NP)])
    b = u16([draw(k, i, 1) & 0xFFFF for i in range(NP)])
    hashes = {}
    for tname, t, nexp, nw in [("f16", np.float16, 0x7C00, 0x7E00), ("bf16", BF16, 0x7F80, 0x7FC0)]:
        for op in OPS:
            r = canon(arith(t, a, b, op), nexp, nw)
            ref = canon(ref_via_f32(t, a, b, op), nexp, nw)
            assert r == ref, (tname, op)
            h = Fnv()
            for w in r:
                h.word(w)
            hashes["%s_%s" % (tname, op)] = h.hex()
    pairs = [(0x3C00, 0x3C00), (0x2E66, 0x2E66), (0x7BFF, 0x7BFF), (0x3C00, 0xBC00), (0x0001, 0x8001),
             (0x7C00, 0xFC00), (0x0000, 0x0000), (0x3C00, 0x0000), (0x8000, 0x8000), (0x3555, 0x4200),
             (0x0001, 0x3800), (0x0003, 0x3800), (0x7E00, 0x3C00)]
    pairs_bf = [(0x3F80, 0x3F80), (0x3F80, 0x3B80), (0x4049, 0x402E), (0x7F7F, 0x7F7F), (0x0001, 0x3F00),
                (0x3EAB, 0x4040), (0x7F80, 0xFF80), (0x0000, 0x8000), (0x3F80, 0x0000), (0xC2F7, 0x4120)]
    cases = []
    for tname, t, prs, nexp, nw in [("f16", np.float16, pairs, 0x7C00, 0x7E00), ("bf16", BF16, pairs_bf, 0x7F80, 0x7FC0)]:
        pa = u16([p[0] for p in prs])
        pb = u16([p[1] for p in prs])
        for op in OPS:
            r = canon(arith(t, pa, pb, op), nexp, nw)
            for i, (x, y) in enumerate(prs):
                cases.append({"id": "%s/%s/%04x_%04x" % (tname, op, x, y), "type": tname, "op": op, "a": x, "b": y, "want": r[i]})
    write("half_arith", {
        "name": "half_arith", "function": "half::f16_add .. f16_sqrt, bf16_add .. bf16_sqrt",
        "reference": "numpy %s float16 and ml_dtypes %s bfloat16 arithmetic (asserted equal to the f32 operation rounded)" % (np.__version__, ml_dtypes.__version__),
        "generator": "tests/ml/oracle/gen_half.py", "tolerance": {"kind": "exact"},
        "seed": SEED_R, "n": NP,
        "inputs": "a = stream_draw(stream_key(7, 4), i, 0) & 0xFFFF, b = stream_draw(.., i, 1) & 0xFFFF; a NaN result is hashed as 0x7E00 (f16) / 0x7FC0 (bf16)",
        "hashes": hashes, "cases": cases})


def gen_print():
    s16 = [str(v) for v in f16_of(ALL)]
    sbf = [str(v) for v in bf16_of(ALL)]
    h16, hbf = Fnv(), Fnv()
    for s in s16:
        h16.text(s)
    for s in sbf:
        hbf.text(s)
    pick = sorted(set(list(range(0, 65536, 331)) + SPOT16 + SPOT_BF + [0x6400, 0x5BFF, 0x0A8C, 0x0A8D, 0x1000]))
    cases = []
    for b in pick:
        cases.append({"id": "%04x" % b, "h": b, "f16": s16[b], "bf16": sbf[b]})
    write("half_print", {
        "name": "half_print", "function": "half::f16_to_str, bf16_to_str",
        "reference": "str(numpy.float16) (numpy %s), str(ml_dtypes.bfloat16) (ml_dtypes %s)" % (np.__version__, ml_dtypes.__version__),
        "generator": "tests/ml/oracle/gen_half.py", "tolerance": {"kind": "exact"},
        "hash_f16_all": h16.hex(), "hash_bf16_all": hbf.hex(), "count": 65536, "cases": cases})


if __name__ == "__main__":
    gen_all()
    gen_round()
    gen_arith()
    gen_print()

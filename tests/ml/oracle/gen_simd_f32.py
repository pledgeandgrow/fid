#!/usr/bin/env python3
"""Oracle of the f32 lanes of stdlib/simd.fd (aiml-roadmap AI16).

Writes tests/ml/oracle/simd_f32.json:
  - "vec" cases: two (or three) f32 vectors of 13 elements (one 8-lane step,
    one 4-lane step, one scalar element) and the wanted result of add, sub,
    mul, div, min, max: IEEE binary32, round to nearest even. The wanted
    values are NumPy float32 arithmetic for add/sub/mul/div (correctly
    rounded by IEEE), and the IEEE 754-2019 minimum/maximum for min/max
    (NaN propagates, -0 < +0), written out below.
  - "fma" cases: a, b, c and the exactly rounded a*b+c, computed with
    Python fractions and one rounding to binary32 (round_f32). Many cases are
    chosen where rounding twice (to f64, then to f32) gives another result.

Every float is the 16 hex digits of its exact f64 widening. Deterministic.
"""

import json
import math
import os
import random
import struct
from fractions import Fraction

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
F = np.float32


def hx(x):
    return struct.pack(">d", float(x)).hex()


def f32_from_bits(b):
    return F(np.frombuffer(struct.pack("<I", b & 0xFFFFFFFF), dtype=np.float32)[0])


def round_f32(q):
    """The binary32 nearest the rational q (ties to even), as np.float32."""
    if q == 0:
        return F(0.0)
    neg = q < 0
    a = -q if neg else q
    e = math.floor(math.log2(a.numerator) - math.log2(a.denominator))
    # fix e so that 2^e <= a < 2^(e+1)
    while Fraction(2) ** e > a:
        e -= 1
    while Fraction(2) ** (e + 1) <= a:
        e += 1
    if e < -126:
        e = -126
    ulp = Fraction(2) ** (e - 23)
    n = round(a / ulp)  # Fraction.__round__: ties to even
    v = n * ulp
    if v >= Fraction(2) ** 128:
        r = F(np.inf)
    else:
        r = F(float(v))  # v is a binary32 value: exact in f64 and in f32
        assert Fraction(float(r)) == v
    return F(-r) if neg else r


def ieee_min(a, b):
    if np.isnan(a):
        return a
    if np.isnan(b):
        return b
    if a < b:
        return a
    if b < a:
        return b
    return a if math.copysign(1.0, float(a)) < 0 else b


def ieee_max(a, b):
    if np.isnan(a):
        return a
    if np.isnan(b):
        return b
    if a > b:
        return a
    if b > a:
        return b
    return a if math.copysign(1.0, float(a)) > 0 else b


def rand_f32(rng):
    k = rng.random()
    if k < 0.6:
        return F(rng.uniform(-100.0, 100.0))
    if k < 0.75:
        return F(rng.uniform(-1.0, 1.0) * 2.0 ** rng.randint(-40, 40))
    if k < 0.85:
        return f32_from_bits(rng.randint(0, 0xFFFFFFFF) & 0x7F7FFFFF | (rng.randint(0, 1) << 31))
    return f32_from_bits(rng.randint(1, 0x007FFFFF) | (rng.randint(0, 1) << 31))  # subnormal


SPECIALS = [F(0.0), F(-0.0), F(np.inf), F(-np.inf), F(np.nan), F(1.0), F(-1.0),
            f32_from_bits(1), f32_from_bits(0x7F7FFFFF), f32_from_bits(0x00800000)]


def vec_cases(rng):
    cases = []
    with np.errstate(all="ignore"):
        for k in range(4):
            n = 13
            if k == 3:
                a = [SPECIALS[i % len(SPECIALS)] for i in range(n)]
                b = [SPECIALS[(i * 3 + 1) % len(SPECIALS)] for i in range(n)]
            else:
                a = [rand_f32(rng) for _ in range(n)]
                b = [rand_f32(rng) for _ in range(n)]
                if k == 2:
                    b[0] = F(0.0)
                    b[5] = F(-0.0)
                    a[7] = F(0.0)
                    b[7] = F(-0.0)
            A = np.array(a, dtype=np.float32)
            B = np.array(b, dtype=np.float32)
            wants = {
                "add": A + B,
                "sub": A - B,
                "mul": A * B,
                "div": A / B,
                "min": np.array([ieee_min(x, y) for x, y in zip(a, b)], dtype=np.float32),
                "max": np.array([ieee_max(x, y) for x, y in zip(a, b)], dtype=np.float32),
            }
            # numpy's own minimum agrees except on the sign of equal zeros
            nm = np.minimum(A, B)
            for x, y, w in zip(nm, wants["min"], [x == 0 for x in nm]):
                assert (np.isnan(x) and np.isnan(y)) or x == y
            for op, w in wants.items():
                cases.append({
                    "id": "%s/v%d" % (op, k),
                    "op": op,
                    "a": [hx(x) for x in a],
                    "b": [hx(x) for x in b],
                    "want": [hx(x) for x in w],
                })
    return cases


def exact_fma(a, b, c):
    if any(np.isnan(v) or np.isinf(v) for v in (a, b, c)):
        with np.errstate(all="ignore"):
            return F(np.float64(a) * np.float64(b) + np.float64(c))
    q = Fraction(float(a)) * Fraction(float(b)) + Fraction(float(c))
    if q == 0:
        # an exact zero: -0 only when both a*b and c are -0 (round to nearest)
        p0 = math.copysign(1.0, float(a)) * math.copysign(1.0, float(b))
        if float(a) * float(b) == 0 and float(c) == 0:
            if p0 < 0 and math.copysign(1.0, float(c)) < 0:
                return F(-0.0)
        return F(0.0)
    return round_f32(q)


def twice(a, b, c):
    with np.errstate(all="ignore"):
        return F(np.float64(a) * np.float64(b) + np.float64(c))


def fma_cases(rng):
    cases = []
    hard = []
    # Double-rounding traps, built: c is any f32 with an odd last bit, and
    # a * b = (ulp(c) / 2) * (1 - 2^-46) exactly (a = 2^j (1 + 2^-23),
    # b = 2^i (1 - 2^-23)). The f64 sum rounds to the f32 midpoint
    # c + ulp(c)/2, which ties to even (away from c); the exact sum is just
    # below the midpoint, so the one-rounding result is c. Mirrored signs
    # (-a, -c) give the case below zero.
    up = F(1.0 + 2.0 ** -23)
    dn = F(1.0 - 2.0 ** -23)
    while len(hard) < 40:
        e = rng.randint(-100, 100)
        m = rng.randint(0, (1 << 22) - 1) * 2 + 1  # odd 23-bit fraction
        c = F(float((Fraction((1 << 23) + m, 1 << 23)) * Fraction(2) ** e))
        half_ulp = Fraction(2) ** (e - 24)
        k = half_ulp.numerator.bit_length() - 1 - (half_ulp.denominator.bit_length() - 1)
        j = k // 2
        i = k - j
        a = F(float(up) * 2.0 ** j)
        b = F(float(dn) * 2.0 ** i)
        if len(hard) % 2 == 1:
            a = F(-a)
            c = F(-c)
        w = exact_fma(a, b, c)
        assert twice(a, b, c) != w and w == c, (a, b, c)
        hard.append((a, b, c))
    tries = 0
    for (a, b, c) in hard:
        cases.append((a, b, c))
    for _ in range(60):
        cases.append((rand_f32(rng), rand_f32(rng), rand_f32(rng)))
    one = F(1.0)
    e = f32_from_bits(0x33800000)  # 2^-24
    cases.append((F(one + e * 2), F(one - e * 2), F(-one)))
    cases.append((F(0.0), F(-1.0), F(-0.0)))
    cases.append((F(-0.0), F(1.0), F(0.0)))
    cases.append((f32_from_bits(0x7F7FFFFF), F(2.0), f32_from_bits(0xFF7FFFFF)))
    cases.append((f32_from_bits(0x7F7FFFFF), F(1.0), f32_from_bits(0x73800000)))
    cases.append((f32_from_bits(1), F(0.5), F(0.0)))
    cases.append((f32_from_bits(3), F(0.5), F(0.0)))
    cases.append((F(np.inf), F(0.0), F(1.0)))
    cases.append((F(np.nan), F(1.0), F(1.0)))
    out = []
    for i, (a, b, c) in enumerate(cases):
        w = exact_fma(a, b, c)
        out.append({"id": "fma/%d" % i, "a": hx(a), "b": hx(b), "c": hx(c), "want": hx(w),
                    "twice_differs": bool(not (np.isnan(w) and np.isnan(twice(a, b, c))) and twice(a, b, c) != w)})
    return out, len(hard)


def main():
    rng = random.Random(16016)
    vc = vec_cases(rng)
    fc, nhard = fma_cases(rng)
    doc = {
        "name": "simd_f32",
        "function": "simd::f32_add/sub/mul/div/vmin/vmax/vfma, f32x4_*, f32x8_*, f32_fma",
        "reference": "numpy %s float32 (add/sub/mul/div), IEEE 754-2019 minimum/maximum, "
                     "fractions.Fraction a*b+c rounded once to binary32 (fma)" % np.__version__,
        "generator": "tests/ml/oracle/gen_simd_f32.py",
        "tolerance": {"kind": "exact"},
        "hard_fma_cases": nhard,
        "vec": vc,
        "cases": fc,
    }
    path = os.path.join(HERE, "simd_f32.json")
    with open(path, "w", newline="\n") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    print("simd_f32.json: %d vector cases, %d fma cases (%d where rounding twice differs)"
          % (len(vc), len(fc), sum(1 for c in fc if c["twice_differs"])))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Oracle of stdlib/special.fd (aiml-roadmap AI11): special_hyp.json,
special_erf.json, special_gamma.json, special_exp.json, and
special_tensor.json for the Tensor forms (a 2 x 2 tensor per function and
type; the f32 forms round each element to f32 first).

Every wanted value is the exact value (mpmath at 80 digits) rounded once to
the type (f64, or f32 written as its f64 widening), ties to even,
subnormals included. Three kinds of case:

- a value case ("tol": "ulp"): the result is within `max` units in the
  last place of the wanted value (1; 2 for erfinv, asinh and atanh, the
  goal's bound), counted as the distance between the two in the type's
  ordered bit patterns;
- an exact case ("tol": "exact"): the special values (NaN, the
  infinities, the signed zeros, exact results such as tgamma(5) = 24 and
  log2(1024) = 10): the bits are equal, any NaN matching any NaN;
- a monotonicity group ("mono"): consecutive doubles around a point where
  the implementation changes its method (and a few spread points); each
  point is also a value case, and the group is one more case that passes
  when the results never go against the direction `dir` (+1 rising, -1
  falling).

Deterministic: fixed seeds. The in-tree tests are run by the interpreter
too, so the files stay small; tests/ml/special_ulp.sh is the 100,000-point
sampling run.
"""
import json
import math
import os
import random
import struct

import mpmath as mp

mp.mp.dps = 80
HERE = os.path.dirname(os.path.abspath(__file__))
INVERSE = {"erfinv", "asinh", "atanh"}
NAN = float("nan")
INF = float("inf")


def hx(v):
    return struct.pack(">d", v).hex()


def f32(v):
    return struct.unpack("<f", struct.pack("<f", v))[0]


def nextf(v, k=1):
    """The double k steps above v (k < 0: below), v finite."""
    b = struct.unpack("<q", struct.pack("<d", v))[0]
    if b < 0:
        b = -(b & 0x7FFFFFFFFFFFFFFF)
    b += k
    if b < 0:
        b = (-b) | (-0x8000000000000000)
    return struct.unpack("<d", struct.pack("<q", b))[0]


def round_to(v, ty):
    """The mpf v rounded to nearest (ties to even) in the type, as a float."""
    p, emin, emax = (53, -1022, 1023) if ty == "f64" else (24, -126, 127)
    if v == 0:
        return 0.0
    s = -1.0 if v < 0 else 1.0
    a = abs(v)
    _, e = mp.frexp(a)
    e = max(int(e) - 1, emin)
    q = e - p + 1
    m = a / mp.ldexp(1, q)
    fl = mp.floor(m)
    d = m - fl
    if d > 0.5 or (d == 0.5 and int(fl) % 2 == 1):
        fl += 1
    r = mp.ldexp(fl, q)
    if r >= mp.ldexp(1, emax + 1):
        return s * INF
    return s * float(r)


GELU_C = "0.044715"


def exact(name, a):
    x = mp.mpf(a[0])
    if name == "tanh":
        return mp.tanh(x)
    if name == "sinh":
        return mp.sinh(x)
    if name == "cosh":
        return mp.cosh(x)
    if name == "asinh":
        return mp.asinh(x)
    if name == "atanh":
        return mp.atanh(x)
    if name == "erf":
        return mp.erf(x)
    if name == "erfc":
        return mp.erfc(x)
    if name == "erfinv":
        return mp.erfinv(x)
    if name == "tgamma":
        return mp.gamma(x)
    if name == "lgamma":
        return mp.loggamma(x) if x > 0 else mp.log(abs(mp.gamma(x)))
    if name == "digamma":
        return mp.digamma(x)
    if name == "expm1":
        return mp.expm1(x)
    if name == "log1p":
        return mp.log1p(x)
    if name == "exp2":
        return mp.power(2, x)
    if name == "log2":
        return mp.log(x, 2)
    if name == "cbrt":
        return mp.cbrt(x) if x >= 0 else -mp.cbrt(-x)
    if name == "hypot":
        return mp.hypot(x, mp.mpf(a[1]))
    if name == "atan2":
        return mp.atan2(x, mp.mpf(a[1]))
    if name == "sigmoid":
        return 1 / (1 + mp.exp(-x))
    if name == "gelu":
        return x / 2 * mp.erfc(-x / mp.sqrt(2))
    if name == "gelu_tanh":
        v = mp.sqrt(2 / mp.pi) * (x + mp.mpf(GELU_C) * x ** 3)
        return x / (1 + mp.exp(-2 * v))
    raise ValueError(name)


def want(name, ty, a):
    return round_to(exact(name, a), ty)


def tyval(ty, v):
    return f32(v) if ty == "f32" else v


class Out:
    def __init__(self, name, functions):
        self.name = name
        self.functions = functions
        self.cases = []
        self.mono = []
        self.ids = set()

    def _id(self, base):
        i = base
        k = 1
        while i in self.ids:
            k += 1
            i = "%s#%d" % (base, k)
        self.ids.add(i)
        return i

    def value(self, f, ty, args, tag):
        args = tuple(tyval(ty, v) for v in args)
        c = {"id": self._id("%s/%s/%s" % (f, ty, tag)), "f": f, "type": ty,
             "args": [hx(v) for v in args], "want": hx(want(f, ty, args)),
             "tol": "ulp", "max": 2 if f in INVERSE else 1}
        self.cases.append(c)

    def exact(self, f, ty, args, res, tag):
        args = tuple(tyval(ty, v) for v in args)
        c = {"id": self._id("%s/%s/%s" % (f, ty, tag)), "f": f, "type": ty,
             "args": [hx(v) for v in args], "want": hx(res), "tol": "exact"}
        self.cases.append(c)

    def mono_group(self, f, at, d, k=2, tag=None):
        """Consecutive doubles at-k .. at+k (f64)."""
        pts = [nextf(at, j) for j in range(-k, k + 1)]
        self.spread(f, pts, d, tag or ("near %r" % at))

    def spread(self, f, pts, d, tag):
        pts = sorted(pts)
        self.mono.append({"id": self._id("%s/mono/%s" % (f, tag)), "f": f, "type": "f64", "dir": d,
                          "args": [hx(v) for v in pts],
                          "want": [hx(want(f, "f64", (v,))) for v in pts],
                          "max": 2 if f in INVERSE else 1})

    def write(self):
        doc = {"name": self.name,
               "function": ", ".join("special::special_" + f for f in self.functions),
               "reference": "mpmath %s at 80 digits, rounded once to the type (ties to even)" % mp.__version__,
               "generator": "tests/ml/oracle/gen_special.py",
               "tolerance": {"kind": "ulp", "note": "per case: tol ulp (max ulps, ordered bit patterns of the type) or exact (bits, any NaN matches)"},
               "cases": self.cases, "mono": self.mono}
        path = os.path.join(HERE, self.name + ".json")
        with open(path, "w", newline="\n") as fh:
            json.dump(doc, fh, separators=(",", ":"))
            fh.write("\n")
        print("%s: %d entries, %d monotonicity groups, %d bytes" % (
            path, len(self.cases), len(self.mono), os.path.getsize(path)))


def randoms(out, f, ty, lo, hi, n, rng, two=False):
    for i in range(n):
        if two:
            out.value(f, ty, (rng.uniform(lo, hi), rng.uniform(lo, hi)), "r%d" % i)
        else:
            out.value(f, ty, (rng.uniform(lo, hi),), "r%d" % i)


def both(out, f, args, res, tag):
    out.exact(f, "f64", args, res, tag)
    out.exact(f, "f32", args, res, tag)


TINY = 2.0 ** -40
SUB = 5e-324
SUB32 = 1.401298464324817e-45


def gen_hyp():
    rng = random.Random(1101)
    o = Out("special_hyp", ["tanh", "sinh", "cosh", "asinh", "atanh"])
    for f, lo, hi in (("tanh", -8, 8), ("sinh", -30, 30), ("cosh", -30, 30), ("asinh", -50, 50), ("atanh", -0.99, 0.99)):
        for ty in ("f64", "f32"):
            randoms(o, f, ty, lo, hi, 5, rng)
            o.value(f, ty, (TINY,), "tiny")
            o.value(f, ty, (-0.3,), "m0.3")
    for f in ("tanh", "sinh", "asinh", "atanh"):
        both(o, f, (0.0,), 0.0, "zero")
        both(o, f, (-0.0,), -0.0, "negzero")
        both(o, f, (NAN,), NAN, "nan")
    both(o, "cosh", (0.0,), 1.0, "zero")
    both(o, "cosh", (-0.0,), 1.0, "negzero")
    both(o, "cosh", (NAN,), NAN, "nan")
    both(o, "tanh", (INF,), 1.0, "inf")
    both(o, "tanh", (-INF,), -1.0, "neginf")
    both(o, "sinh", (INF,), INF, "inf")
    both(o, "sinh", (-INF,), -INF, "neginf")
    both(o, "cosh", (-INF,), INF, "neginf")
    both(o, "asinh", (-INF,), -INF, "neginf")
    both(o, "atanh", (1.0,), INF, "one")
    both(o, "atanh", (-1.0,), -INF, "negone")
    both(o, "atanh", (1.5,), NAN, "outside")
    o.exact("sinh", "f64", (711.0,), INF, "overflow")
    o.exact("cosh", "f64", (-711.0,), INF, "overflow")
    o.value("sinh", "f64", (710.4,), "710.4")
    o.value("cosh", "f64", (710.4,), "710.4")
    o.value("asinh", "f64", (1e300,), "1e300")
    o.value("atanh", "f64", (nextf(1.0, -1),), "below1")
    o.value("atanh", "f32", (f32(1.0 - 2.0 ** -24),), "below1")
    o.value("tanh", "f64", (SUB,), "sub")
    # where the method changes
    o.mono_group("tanh", 2.0 ** -27, 1)
    o.mono_group("tanh", 0.5, 1)
    o.mono_group("tanh", 22.0, 1)
    o.mono_group("sinh", 1.0, 1)
    o.mono_group("sinh", 40.0, 1)
    o.mono_group("cosh", 40.0, 1)
    o.mono_group("cosh", -40.0, -1)
    o.mono_group("asinh", 0.5, 1)
    o.mono_group("asinh", 268435456.0, 1)
    o.mono_group("atanh", 0.25, 1)
    o.spread("tanh", [-3.0, -1.0, -0.1, 0.0, 0.1, 1.0, 3.0, 10.0], 1, "spread")
    o.spread("atanh", [-0.999, -0.5, -0.01, 0.01, 0.3, 0.9, 0.9999], 1, "spread")
    o.write()


def gen_erf():
    rng = random.Random(1102)
    o = Out("special_erf", ["erf", "erfc", "erfinv", "sigmoid", "gelu", "gelu_tanh"])
    for f, lo, hi in (("erf", -5, 5), ("erfc", -3, 20), ("erfinv", -0.999, 0.999), ("sigmoid", -60, 30),
                      ("gelu", -12, 6), ("gelu_tanh", -12, 6)):
        for ty in ("f64", "f32"):
            randoms(o, f, ty, lo, hi, 4, rng)
            o.value(f, ty, (TINY,), "tiny")
    for f in ("erf", "erfinv", "gelu", "gelu_tanh"):
        both(o, f, (0.0,), 0.0, "zero")
        both(o, f, (-0.0,), -0.0, "negzero")
    for f in ("erf", "erfc", "erfinv", "sigmoid", "gelu", "gelu_tanh"):
        both(o, f, (NAN,), NAN, "nan")
    both(o, "erf", (INF,), 1.0, "inf")
    both(o, "erf", (-INF,), -1.0, "neginf")
    both(o, "erfc", (INF,), 0.0, "inf")
    both(o, "erfc", (-INF,), 2.0, "neginf")
    both(o, "erfc", (0.0,), 1.0, "zero")
    both(o, "erfinv", (1.0,), INF, "one")
    both(o, "erfinv", (-1.0,), -INF, "negone")
    both(o, "erfinv", (1.0000001,), NAN, "outside")
    both(o, "sigmoid", (0.0,), 0.5, "zero")
    both(o, "sigmoid", (INF,), 1.0, "inf")
    both(o, "sigmoid", (-INF,), 0.0, "neginf")
    both(o, "gelu", (INF,), INF, "inf")
    both(o, "gelu", (-INF,), -0.0, "neginf")
    both(o, "gelu_tanh", (INF,), INF, "inf")
    both(o, "gelu_tanh", (-INF,), -0.0, "neginf")
    o.value("erfc", "f64", (26.5,), "26.5")
    o.value("erfc", "f64", (27.0,), "27_subnormal")
    o.value("erfc", "f32", (9.5,), "9.5")
    o.value("erfinv", "f64", (nextf(1.0, -1),), "below1")
    o.value("erfinv", "f32", (f32(1.0 - 2.0 ** -24),), "below1")
    o.value("erf", "f64", (SUB,), "sub")
    o.value("erfinv", "f64", (-SUB,), "negsub")
    o.value("sigmoid", "f64", (-740.0,), "m740_subnormal")
    o.value("gelu", "f64", (-38.0,), "m38_subnormal")
    o.value("gelu_tanh", "f64", (-21.0,), "m21")
    o.mono_group("erf", 3.0, 1)
    o.mono_group("erf", 2.0 ** -28, 1)
    o.mono_group("erfc", 3.0, -1)
    o.mono_group("erfc", 4.0, -1)
    o.mono_group("erfinv", 0.5, 1)
    o.mono_group("sigmoid", -2.0 ** -56, 1, 1)
    o.mono_group("gelu", -3.0 * math.sqrt(2.0), -1, 1)
    o.mono_group("gelu_tanh", 0.6, 1, 1)
    o.spread("erfc", [-5.0, -1.0, 0.0, 0.5, 2.9, 3.1, 6.0, 12.0, 25.0], -1, "spread")
    o.spread("erfinv", [-0.9999, -0.6, -0.2, 0.0, 0.2, 0.49, 0.51, 0.99], 1, "spread")
    o.spread("gelu", [-6.0, -2.0, -0.9, -0.76], -1, "spread_left")
    o.spread("gelu", [-0.74, -0.3, 0.0, 0.4, 2.0, 7.0], 1, "spread_right")
    o.write()


def gen_gamma():
    rng = random.Random(1103)
    o = Out("special_gamma", ["tgamma", "lgamma", "digamma", "gamma_sign"])
    for f, lo, hi in (("tgamma", -20, 30), ("lgamma", -30, 300), ("digamma", -20, 100)):
        for ty in ("f64", "f32"):
            randoms(o, f, ty, lo, hi, 4, rng)
            o.value(f, ty, (0.37,), "0.37")
            o.value(f, ty, (-2.6,), "m2.6")
    for ty in ("f64", "f32"):
        o.exact("tgamma", ty, (5.0,), 24.0, "5")
        o.exact("tgamma", ty, (1.0,), 1.0, "1")
        o.exact("lgamma", ty, (1.0,), 0.0, "1")
        o.exact("lgamma", ty, (2.0,), 0.0, "2")
        o.value("lgamma", ty, (1.0 + 2.0 ** -20,), "1+2^-20")
        o.value("lgamma", ty, (2.0 - 2.0 ** -20,), "2-2^-20")
        o.value("digamma", ty, (1.4616321449683623,), "root")
    both(o, "tgamma", (0.0,), INF, "zero")
    both(o, "tgamma", (-0.0,), -INF, "negzero")
    both(o, "tgamma", (-3.0,), NAN, "m3")
    both(o, "tgamma", (INF,), INF, "inf")
    both(o, "tgamma", (-INF,), NAN, "neginf")
    both(o, "tgamma", (NAN,), NAN, "nan")
    both(o, "lgamma", (0.0,), INF, "zero")
    both(o, "lgamma", (-0.0,), INF, "negzero")
    both(o, "lgamma", (-3.0,), INF, "m3")
    both(o, "lgamma", (INF,), INF, "inf")
    both(o, "lgamma", (-INF,), INF, "neginf")
    both(o, "lgamma", (NAN,), NAN, "nan")
    both(o, "digamma", (0.0,), -INF, "zero")
    both(o, "digamma", (-0.0,), INF, "negzero")
    both(o, "digamma", (-3.0,), NAN, "m3")
    both(o, "digamma", (INF,), INF, "inf")
    both(o, "digamma", (-INF,), NAN, "neginf")
    both(o, "digamma", (NAN,), NAN, "nan")
    both(o, "gamma_sign", (2.5,), 1.0, "2.5")
    both(o, "gamma_sign", (-0.5,), -1.0, "m0.5")
    both(o, "gamma_sign", (-1.5,), 1.0, "m1.5")
    both(o, "gamma_sign", (-0.0,), -1.0, "negzero")
    both(o, "gamma_sign", (-4.0,), NAN, "m4")
    o.exact("tgamma", "f64", (171.7,), INF, "overflow")
    o.exact("tgamma", "f32", (35.1,), INF, "overflow")
    o.value("tgamma", "f64", (171.6,), "171.6")
    o.value("tgamma", "f64", (-180.5,), "m180.5")
    o.value("tgamma", "f64", (1e-300,), "1e-300")
    o.value("tgamma", "f64", (-3.0 + 2.0 ** -40,), "near_m3")
    o.value("lgamma", "f64", (1e300,), "1e300")
    o.value("lgamma", "f64", (1e-310,), "sub")
    o.value("lgamma", "f64", (-1e10 - 0.5,), "m1e10")
    o.value("digamma", "f64", (1e-10,), "1e-10")
    o.value("digamma", "f64", (1e200,), "1e200")
    o.mono_group("lgamma", 1.0, -1, 1, "near 1.0")
    o.mono_group("lgamma", 1.0 - 1.0 / 64, -1, 1)
    o.mono_group("lgamma", 2.0, 1, 1, "near 2.0")
    o.mono_group("lgamma", 2.0 + 1.0 / 64, 1, 1)
    o.mono_group("lgamma", 25.0, 1, 1)
    o.mono_group("tgamma", 25.0, 1, 1)
    o.mono_group("digamma", 1.4616321449683623 + 1.0 / 64, 1, 1)
    o.mono_group("digamma", 25.0, 1, 1)
    o.spread("tgamma", [0.05, 0.3, 0.9, 1.2, 1.46], -1, "spread_left")
    o.spread("tgamma", [1.47, 2.0, 3.5, 10.0, 60.0], 1, "spread_right")
    o.spread("digamma", [0.01, 0.4, 1.0, 1.46, 1.47, 2.0, 30.0], 1, "spread")
    o.write()


def gen_exp():
    rng = random.Random(1104)
    o = Out("special_exp", ["expm1", "log1p", "exp2", "log2", "cbrt", "hypot", "atan2"])
    for f, lo, hi in (("expm1", -30, 80), ("log1p", -0.99, 1000), ("exp2", -100, 100), ("log2", 0.001, 1e6),
                      ("cbrt", -1e6, 1e6)):
        for ty in ("f64", "f32"):
            randoms(o, f, ty, lo, hi, 4, rng)
            o.value(f, ty, (TINY,), "tiny")
    for f in ("hypot", "atan2"):
        for ty in ("f64", "f32"):
            randoms(o, f, ty, -100, 100, 6, rng, True)
    for f in ("expm1", "log1p", "cbrt"):
        both(o, f, (0.0,), 0.0, "zero")
        both(o, f, (-0.0,), -0.0, "negzero")
    for f in ("expm1", "log1p", "exp2", "log2", "cbrt"):
        both(o, f, (NAN,), NAN, "nan")
    both(o, "expm1", (INF,), INF, "inf")
    both(o, "expm1", (-INF,), -1.0, "neginf")
    both(o, "log1p", (-1.0,), -INF, "m1")
    both(o, "log1p", (-2.0,), NAN, "m2")
    both(o, "log1p", (INF,), INF, "inf")
    both(o, "exp2", (0.0,), 1.0, "zero")
    both(o, "exp2", (-0.0,), 1.0, "negzero")
    both(o, "exp2", (10.0,), 1024.0, "10")
    both(o, "exp2", (-INF,), 0.0, "neginf")
    both(o, "exp2", (INF,), INF, "inf")
    both(o, "log2", (1.0,), 0.0, "one")
    both(o, "log2", (1024.0,), 10.0, "1024")
    both(o, "log2", (0.0,), -INF, "zero")
    both(o, "log2", (-0.0,), -INF, "negzero")
    both(o, "log2", (-1.0,), NAN, "m1")
    both(o, "log2", (INF,), INF, "inf")
    both(o, "cbrt", (27.0,), 3.0, "27")
    both(o, "cbrt", (-8.0,), -2.0, "m8")
    both(o, "cbrt", (INF,), INF, "inf")
    both(o, "cbrt", (-INF,), -INF, "neginf")
    both(o, "hypot", (3.0, 4.0), 5.0, "3_4")
    both(o, "hypot", (INF, NAN), INF, "inf_nan")
    both(o, "hypot", (NAN, -INF), INF, "nan_neginf")
    both(o, "hypot", (NAN, 1.0), NAN, "nan")
    both(o, "hypot", (-2.0, 0.0), 2.0, "m2_0")
    for (y, x, r, t) in ((0.0, -0.0, math.pi, "0_m0"), (-0.0, -0.0, -math.pi, "m0_m0"), (0.0, 0.0, 0.0, "0_0"),
                         (-0.0, 0.0, -0.0, "m0_0"), (0.0, -1.0, math.pi, "0_m1"), (-0.0, 1.0, -0.0, "m0_1"),
                         (-1.0, 0.0, -math.pi / 2, "m1_0"), (1.0, -0.0, math.pi / 2, "1_m0"),
                         (1.0, -INF, math.pi, "1_minf"), (-1.0, INF, -0.0, "m1_inf"),
                         (INF, 5.0, math.pi / 2, "inf_5"), (-INF, -INF, -3 * math.pi / 4, "minf_minf"),
                         (INF, INF, math.pi / 4, "inf_inf"), (NAN, 1.0, NAN, "nan_1")):
        o.exact("atan2", "f64", (y, x), r, t)
        o.exact("atan2", "f32", (y, x), f32(r), t)
    o.value("expm1", "f64", (709.0,), "709")
    o.exact("expm1", "f64", (710.0,), INF, "overflow")
    o.value("expm1", "f64", (-38.0,), "m38")
    o.value("log1p", "f64", (1e308,), "1e308")
    o.value("log1p", "f64", (nextf(-1.0, 1),), "above_m1")
    o.value("exp2", "f64", (-1074.5,), "subnormal")
    o.value("exp2", "f64", (1023.9,), "1023.9")
    o.value("log2", "f64", (SUB,), "sub")
    o.value("cbrt", "f64", (SUB,), "sub")
    o.value("cbrt", "f64", (1.7e308,), "big")
    o.value("cbrt", "f32", (SUB32,), "sub")
    o.value("hypot", "f64", (1e308, 1e308), "big")
    o.value("hypot", "f64", (3e-320, 4e-320), "sub")
    o.value("hypot", "f64", (1e300, 1e-300), "far")
    o.value("atan2", "f64", (1e-300, 1e300), "tiny")
    o.value("atan2", "f64", (1e-300, -1e300), "near_pi")
    o.value("atan2", "f64", (1e300, 1e-300), "near_pi_2")
    o.mono_group("expm1", 0.34, 1, 1)
    o.mono_group("expm1", -0.34, 1, 1)
    o.mono_group("log1p", 0.25, 1, 1)
    o.mono_group("log1p", -0.25, 1, 1)
    o.mono_group("log2", math.sqrt(2.0), 1, 2)
    o.mono_group("log2", 1.0, 1, 2)
    o.mono_group("exp2", 3.0, 1, 2)
    o.mono_group("cbrt", 2.0e-271, 1, 1)
    o.spread("cbrt", [-1e300, -5.0, -1e-300, 0.0, 1e-310, 2.0, 1e100], 1, "spread")
    o.spread("exp2", [-1074.9, -1000.0, -3.3, 0.0, 0.5, 1000.2], 1, "spread")
    o.write()


def gen_tensor():
    o = Out("special_tensor", ["<f>_tensor", "<f>_tensor_f32"])
    plain = [0.3, -0.7, 1.5, 2.25]
    unit = [0.3, -0.7, 0.5, -0.25]
    pos = [0.3, 0.7, 1.5, 22.25]
    for f in ("tanh", "sinh", "cosh", "asinh", "atanh", "erf", "erfc", "erfinv", "tgamma", "lgamma",
              "digamma", "expm1", "log1p", "exp2", "log2", "cbrt", "hypot", "atan2", "sigmoid", "gelu",
              "gelu_tanh"):
        xs = unit if f in ("atanh", "erfinv") else (pos if f in ("log2", "lgamma", "digamma") else plain)
        for ty in ("f64", "f32"):
            ins = [tyval(ty, v) for v in xs]
            c = {"id": o._id("%s_tensor/%s" % (f, ty)), "f": f, "type": ty, "shape": [2, 2],
                 "x": [hx(v) for v in ins], "max": 2 if f in INVERSE else 1}
            if f in ("hypot", "atan2"):
                ys = [tyval(ty, v) for v in (1.25, 0.5, -2.0, 3.0)]
                c["y"] = [hx(v) for v in ys]
                c["want"] = [hx(want(f, ty, (a, b))) for a, b in zip(ins, ys)]
            else:
                c["want"] = [hx(want(f, ty, (a,))) for a in ins]
            o.cases.append(c)
    o.write()


if __name__ == "__main__":
    gen_hyp()
    gen_erf()
    gen_gamma()
    gen_exp()
    gen_tensor()

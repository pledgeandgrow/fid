#!/usr/bin/env python3
"""The sampling half of tests/ml/special_ulp.sh (aiml-roadmap AI11).

For every function of stdlib/special.fd and both types, draws N arguments
(default 100,000; fixed seeds), has the compiled tests/ml/special_ulp_run.fd
compute them, computes each exact value with mpmath at 80 digits and prints
the largest error in ulps of the type, with the argument where it occurs.
For the functions that are monotonic on an interval it also counts, over
the sampled arguments sorted, the neighbours whose results go the wrong way.

    python tests/ml/special_ulp.py --exe <special_ulp_run.exe> [--n N]
        [--jobs J] [--only tanh,erf] [--types f64,f32] [--work DIR]

The error of a result r for an exact value v is |r - v| / ulp(v), ulp(v) =
2^(max(e, emin) - p + 1) for 2^e <= |v| < 2^(e+1) (p = 53, emin = -1022 in
f64; p = 24, emin = -126 in f32). Past the largest finite value the right
result is the infinity, with error 0; any other infinity counts as inf.
Exit 0 when every function meets its bound (1 ulp; 2 for erfinv, asinh,
atanh) and no monotonicity is broken, else 1.
"""
import argparse
import math
import multiprocessing as mpc
import os
import random
import struct
import subprocess
import sys

import mpmath as mp

DPS = 80
INVERSE = {"erfinv", "asinh", "atanh"}

# (function, arity, monotonic intervals: list of (lo, hi, +1 increasing / -1))
FUNCS = [
    ("tanh", 1, [(-math.inf, math.inf, 1)]),
    ("sinh", 1, [(-math.inf, math.inf, 1)]),
    ("cosh", 1, [(-math.inf, 0.0, -1), (0.0, math.inf, 1)]),
    ("asinh", 1, [(-math.inf, math.inf, 1)]),
    ("atanh", 1, [(-1.0, 1.0, 1)]),
    ("erf", 1, [(-math.inf, math.inf, 1)]),
    ("erfc", 1, [(-math.inf, math.inf, -1)]),
    ("erfinv", 1, [(-1.0, 1.0, 1)]),
    ("tgamma", 1, [(0.0, 1.4616321449683622, -1), (1.4616321449683623, math.inf, 1)]),
    ("lgamma", 1, [(0.0, 1.4616321449683622, -1), (1.4616321449683623, math.inf, 1)]),
    ("digamma", 1, [(0.0, math.inf, 1)]),
    ("expm1", 1, [(-math.inf, math.inf, 1)]),
    ("log1p", 1, [(-1.0, math.inf, 1)]),
    ("exp2", 1, [(-math.inf, math.inf, 1)]),
    ("log2", 1, [(0.0, math.inf, 1)]),
    ("cbrt", 1, [(-math.inf, math.inf, 1)]),
    ("hypot", 2, []),
    ("atan2", 2, []),
    ("sigmoid", 1, [(-math.inf, math.inf, 1)]),
    ("gelu", 1, [(-math.inf, -0.7517916243, -1), (-0.7517915, math.inf, 1)]),
    ("gelu_tanh", 1, [(-math.inf, -0.7524615, -1), (-0.7524614, math.inf, 1)]),
]

GELU_C = "0.044715"  # read at the working precision


def exact(name, args):
    """The exact value at the arguments (floats), an mpf."""
    x = mp.mpf(args[0])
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
        if x > 0:
            return mp.loggamma(x)
        return mp.log(abs(mp.gamma(x)))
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
        return mp.hypot(x, mp.mpf(args[1]))
    if name == "atan2":
        return mp.atan2(x, mp.mpf(args[1]))
    if name == "sigmoid":
        return 1 / (1 + mp.exp(-x))
    if name == "gelu":
        return x / 2 * mp.erfc(-x / mp.sqrt(2))
    if name == "gelu_tanh":
        # 1 + tanh(v) = 2 / (1 + e^(-2v)), without the cancellation below 0
        v = mp.sqrt(2 / mp.pi) * (x + mp.mpf(GELU_C) * x ** 3)
        return x / (1 + mp.exp(-2 * v))
    raise ValueError(name)


def f32(v):
    return struct.unpack("<f", struct.pack("<f", v))[0]


def bits(v):
    return struct.unpack("<Q", struct.pack("<d", v))[0]


def unbits(b):
    return struct.unpack("<d", struct.pack("<Q", b))[0]


# ─── Sampling ────────────────────────────────────────────────────────────


def loguni(rng, lo_e, hi_e):
    """A random magnitude 2^u, u uniform in [lo_e, hi_e]."""
    return math.ldexp(1.0 + rng.random(), rng.randint(lo_e, hi_e))


def sgn(rng):
    return -1.0 if rng.random() < 0.5 else 1.0


def near_one(rng, top):
    """1 - 2^-u, u in [1, top] (u = top is the double next to 1)."""
    return 1.0 - math.ldexp(1.0 + rng.random(), -rng.randint(1, top))


def sample(name, ty, rng):
    """One argument tuple of the function in the type's range."""
    r = rng.random()
    p = 53 if ty == "f64" else 24
    emin = -1074 if ty == "f64" else -149
    emax = 1023 if ty == "f64" else 127
    if name in ("tanh",):
        x = rng.uniform(-25, 25) if r < 0.6 else sgn(rng) * loguni(rng, emin + 1, 6)
    elif name in ("sinh", "cosh"):
        lim = 712.0 if ty == "f64" else 90.0
        if r < 0.4:
            x = rng.uniform(-lim, lim)
        elif r < 0.7:
            x = rng.uniform(-5, 5)
        else:
            x = sgn(rng) * loguni(rng, emin + 1, 9)
    elif name == "asinh":
        x = rng.uniform(-10, 10) if r < 0.4 else sgn(rng) * loguni(rng, emin + 1, emax - 1)
    elif name == "atanh":
        if r < 0.4:
            x = rng.uniform(-1, 1)
        elif r < 0.7:
            x = sgn(rng) * near_one(rng, p)
        else:
            x = sgn(rng) * loguni(rng, emin + 1, -2)
    elif name == "erf":
        x = rng.uniform(-6.5, 6.5) if r < 0.6 else sgn(rng) * loguni(rng, emin + 1, 2)
    elif name == "erfc":
        hi = 27.3 if ty == "f64" else 10.1
        if r < 0.5:
            x = rng.uniform(-6.5, hi)
        elif r < 0.8:
            x = rng.uniform(0, hi)
        else:
            x = sgn(rng) * loguni(rng, emin + 1, 1)
    elif name == "erfinv":
        if r < 0.4:
            x = rng.uniform(-1, 1)
        elif r < 0.7:
            x = sgn(rng) * near_one(rng, p)
        else:
            x = sgn(rng) * loguni(rng, emin + 1, -2)
    elif name == "tgamma":
        hi = 171.6 if ty == "f64" else 35.0
        lo = -185.0 if ty == "f64" else -42.0
        if r < 0.4:
            x = rng.uniform(lo, hi)
        elif r < 0.7:
            x = rng.uniform(-6, 6)
        else:
            x = sgn(rng) * loguni(rng, -60, 2)
    elif name == "lgamma":
        if r < 0.35:
            x = rng.uniform(-100, 100)
        elif r < 0.55:
            x = rng.uniform(0, 6)
        elif r < 0.85:
            x = loguni(rng, emin + 1, emax - 1)
        else:
            x = rng.choice([1.0, 2.0]) + rng.uniform(-1, 1) * math.ldexp(1.0, -rng.randint(4, p))
    elif name == "digamma":
        if r < 0.35:
            x = rng.uniform(-50, 50)
        elif r < 0.55:
            x = rng.uniform(0, 4)
        elif r < 0.85:
            x = loguni(rng, -60, emax - 1)
        else:
            x = 1.4616321449683623 + rng.uniform(-1, 1) * math.ldexp(1.0, -rng.randint(4, p))
    elif name == "expm1":
        hi = 709.7 if ty == "f64" else 88.7
        if r < 0.4:
            x = rng.uniform(-40, hi)
        elif r < 0.6:
            x = rng.uniform(-1, 1)
        else:
            x = sgn(rng) * loguni(rng, emin + 1, 0)
    elif name == "log1p":
        if r < 0.3:
            x = rng.uniform(-1, 10)
        elif r < 0.5:
            x = -near_one(rng, p)
        elif r < 0.8:
            x = loguni(rng, emin + 1, emax - 1)
        else:
            x = -loguni(rng, emin + 1, -2)
    elif name == "exp2":
        lo, hi = (-1075.0, 1024.0) if ty == "f64" else (-150.0, 128.0)
        x = rng.uniform(lo, hi) if r < 0.6 else (rng.uniform(-2, 2) if r < 0.8 else sgn(rng) * loguni(rng, -60, 0))
    elif name == "log2":
        x = loguni(rng, emin + 1, emax - 1) if r < 0.7 else 1.0 + rng.uniform(-1, 1) * math.ldexp(1.0, -rng.randint(1, p))
        if x <= 0:
            x = 1.0
    elif name == "cbrt":
        x = sgn(rng) * loguni(rng, emin + 1, emax - 1) if r < 0.7 else rng.uniform(-100, 100)
    elif name == "hypot":
        e = rng.randint(emin + 1, emax - 1)
        d = rng.randint(-70, 70) if r < 0.8 else rng.randint(emin + 1, emax - 1) - e
        a = sgn(rng) * math.ldexp(1.0 + rng.random(), e)
        b = sgn(rng) * math.ldexp(1.0 + rng.random(), max(emin + 1, min(emax - 1, e + d)))
        return fix(ty, (a, b))
    elif name == "atan2":
        if r < 0.5:
            a, b = rng.uniform(-1, 1), rng.uniform(-1, 1)
        else:
            e = rng.randint(emin + 1, emax - 1)
            d = rng.randint(-70, 70) if r < 0.85 else rng.randint(emin + 1, emax - 1) - e
            a = sgn(rng) * math.ldexp(1.0 + rng.random(), e)
            b = sgn(rng) * math.ldexp(1.0 + rng.random(), max(emin + 1, min(emax - 1, e + d)))
        return fix(ty, (a, b))
    elif name == "sigmoid":
        lo = -745.0 if ty == "f64" else -104.0
        x = rng.uniform(lo, 40) if r < 0.4 else (rng.uniform(-20, 20) if r < 0.7 else sgn(rng) * loguni(rng, emin + 1, 0))
    elif name == "gelu":
        x = rng.uniform(-40, 10) if r < 0.4 else (rng.uniform(-5, 5) if r < 0.7 else sgn(rng) * loguni(rng, emin + 1, 1))
    elif name == "gelu_tanh":
        x = rng.uniform(-25, 10) if r < 0.4 else (rng.uniform(-5, 5) if r < 0.7 else sgn(rng) * loguni(rng, emin + 1, 1))
    else:
        raise ValueError(name)
    return fix(ty, (x,))


def fix(ty, args):
    if ty == "f32":
        out = []
        for a in args:
            v = f32(a)
            if math.isinf(v) or v == 0.0:
                v = f32(math.copysign(1.0, a) * (3.0e38 if abs(a) > 1 else 1.4e-45))
            out.append(v)
        return tuple(out)
    return tuple(args)


def in_domain(name, args):
    x = args[0]
    if name in ("atanh", "erfinv"):
        return -1.0 < x < 1.0
    if name == "log1p":
        return x > -1.0
    if name == "log2":
        return x > 0.0
    if name in ("tgamma", "lgamma", "digamma"):
        return x != math.floor(x) or x > 0
    return True


# ─── Errors in ulps ──────────────────────────────────────────────────────


def ulp_err(ty, got, v):
    p, emin = (53, -1022) if ty == "f64" else (24, -126)
    fmax = sys.float_info.max if ty == "f64" else f32(3.4028234663852886e38)
    big = mp.mpf(fmax) + mp.ldexp(1, 1023 - 52 - 1 if ty == "f64" else 127 - 23 - 1)
    if math.isnan(got):
        return math.inf
    if abs(v) >= big:
        return 0.0 if (math.isinf(got) and (got > 0) == (v > 0)) else math.inf
    if math.isinf(got):
        return math.inf
    if v == 0:
        return float(abs(mp.mpf(got)) / mp.ldexp(1, emin - p + 1))
    _, e = mp.frexp(v)
    e = max(int(e) - 1, emin)
    return float(abs(mp.mpf(got) - v) / mp.ldexp(1, e - p + 1))


def work(job):
    name, ty, chunk = job
    mp.mp.dps = DPS
    out = []
    for args, got in chunk:
        v = exact(name, args)
        out.append(ulp_err(ty, got, v))
    return out


def run_one(exe, name, arity, mono, ty, n, jobs, workdir):
    seed = (sum(ord(c) for c in name) * 1000003 + (32 if ty == "f32" else 64)) & 0xFFFFFFFF
    rng = random.Random(seed)
    xs = []
    while len(xs) < n:
        a = sample(name, ty, rng)
        if in_domain(name, a):
            xs.append(a)
    path = os.path.join(workdir, "in_%s_%s.txt" % (name, ty))
    with open(path, "w") as f:
        for a in xs:
            f.write(" ".join("%016x" % bits(v) for v in a) + "\n")
    res = subprocess.run([exe, name, ty, path], capture_output=True, text=True)
    lines = res.stdout.split()
    if res.returncode != 0 or len(lines) != n:
        return {"name": name, "ty": ty, "error": "run failed (exit %d, %d lines)" % (res.returncode, len(lines))}
    got = [unbits(int(h, 16)) for h in lines]
    pairs = list(zip(xs, got))
    size = max(1, (n + jobs * 8 - 1) // (jobs * 8))
    chunks = [(name, ty, pairs[i:i + size]) for i in range(0, n, size)]
    with mpc.Pool(jobs) as pool:
        errs = [e for part in pool.map(work, chunks) for e in part]
    worst = max(range(n), key=lambda i: errs[i])
    # monotonicity over the sorted arguments, per interval
    bad_mono = 0
    if arity == 1:
        for lo, hi, d in mono:
            pts = sorted((a[0], g) for a, g in pairs if lo < a[0] < hi and not math.isnan(g))
            for (x1, g1), (x2, g2) in zip(pts, pts[1:]):
                if x2 > x1 and (g2 - g1) * d < 0:
                    bad_mono += 1
    return {"name": name, "ty": ty, "max": errs[worst], "arg": xs[worst], "got": got[worst],
            "mono": bad_mono, "checked_mono": arity == 1 and bool(mono)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--n", type=int, default=100000)
    ap.add_argument("--jobs", type=int, default=max(1, min(6, (os.cpu_count() or 2) - 1)))
    ap.add_argument("--only", default="")
    ap.add_argument("--types", default="f64,f32")
    ap.add_argument("--work", default=".")
    a = ap.parse_args()
    only = set(s for s in a.only.split(",") if s)
    types = [t for t in a.types.split(",") if t]
    os.makedirs(a.work, exist_ok=True)
    print("special_ulp: %d arguments per function and type, mpmath %s at %d digits" % (a.n, mp.__version__, DPS))
    print("%-10s %-4s %12s %6s  %-7s %s" % ("function", "type", "max ulp", "bound", "monot.", "worst argument"))
    fails = 0
    for name, arity, mono in FUNCS:
        if only and name not in only:
            continue
        for ty in types:
            r = run_one(a.exe, name, arity, mono, ty, a.n, a.jobs, a.work)
            if "error" in r:
                print("%-10s %-4s %s" % (name, ty, r["error"]))
                fails += 1
                continue
            bound = 2.0 if name in INVERSE else 1.0
            ok = r["max"] <= bound and r["mono"] == 0
            if not ok:
                fails += 1
            mono_s = ("%d bad" % r["mono"]) if r["checked_mono"] else "-"
            if r["checked_mono"] and r["mono"] == 0:
                mono_s = "ok"
            argtxt = ", ".join(repr(v) for v in r["arg"])
            print("%-10s %-4s %12.4f %6.0f  %-7s (%s) -> %r%s" % (
                name, ty, r["max"], bound, mono_s, argtxt, r["got"], "" if ok else "   OVER"))
            sys.stdout.flush()
    print("special_ulp: %s" % ("all within bounds" if fails == 0 else "%d over the bound" % fails))
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

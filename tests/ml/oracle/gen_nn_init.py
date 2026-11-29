"""Oracles for stdlib/nn_init.fd (aiml-roadmap AI74).

nn_init.json (bit for bit): a Python replica of nn_init.fd's generator
(keyed SplitMix64, counter-based), of its det_log / det_cos2pi (basic
arithmetic only) and of every initialiser, operation for operation, so the
wanted bits are those every backend must produce. The replica is checked
against math.log / math.cos and against torch.nn.init's formulas.

nn_init_stats.json (statistical): for each initialiser, the theoretical
mean, variance and excess kurtosis, and the same statistics of torch.nn.init
on 1e6 samples (torch.manual_seed(0)); the generator asserts torch's are
within the tolerances of the theory that the Fides test then applies to its
own samples.
"""
import json
import math
import os
import struct

import mpmath
import numpy as np
import torch
from scipy import stats

torch.set_default_dtype(torch.float64)
HERE = os.path.dirname(os.path.abspath(__file__))
MASK = (1 << 64) - 1
GAMMA = 0x9E3779B97F4A7C15


def hx(x):
    return struct.pack(">d", float(x)).hex()


def hbits(w):
    return "%016x" % (w & MASK)


def f2b(x):
    return struct.unpack(">Q", struct.pack(">d", x))[0]


def b2f(b):
    return struct.unpack(">d", struct.pack(">Q", b & MASK))[0]


# ── the replica of nn_init.fd ──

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


ULP53 = b2f(0x3CA0000000000000)


def unit(w):
    return float((w >> 11) & ((1 << 53) - 1)) * ULP53


def unit_open0(w):
    return float(((w >> 11) & ((1 << 53) - 1)) + 1) * ULP53


SQRT2 = b2f(0x3FF6A09E667F3BCD)
LN2 = b2f(0x3FE62E42FEFA39EF)
PIO2 = b2f(0x3FF921FB54442D18)


def det_log(x):
    bits = f2b(x)
    e = ((bits >> 52) & 2047) - 1023
    m = b2f((bits & 4503599627370495) | 4607182418800017408)
    if m > SQRT2:
        m = m / 2.0
        e = e + 1
    s = (m - 1.0) / (m + 1.0)
    s2 = s * s
    p = 1.0 / 21.0
    for k in range(9, -1, -1):
        p = p * s2 + 1.0 / float(2 * k + 1)
    return 2.0 * s * p + float(e) * LN2


def det_cos2pi(u):
    v = u * 4.0
    q = int(v + 0.5)
    r = v - float(q)
    a = r * PIO2
    a2 = a * a
    qm = q % 4
    if qm in (0, 2):
        c = 1.0
        for k in range(8, 0, -1):
            c = 1.0 - a2 * c / float((2 * k - 1) * (2 * k))
        return 0.0 - c if qm == 2 else c
    sn = 1.0
    for k in range(8, 0, -1):
        sn = 1.0 - a2 * sn / float((2 * k) * (2 * k + 1))
    sn = a * sn
    return 0.0 - sn if qm == 1 else sn


def normal_at(key, i, j):
    u1 = unit_open0(draw(key, i, 2 * j))
    u2 = unit(draw(key, i, 2 * j + 1))
    return math.sqrt(-2.0 * det_log(u1)) * det_cos2pi(u2)


class Stream:
    def __init__(self, seed, pid):
        self.key = stream_key(seed, pid)
        self.counter = 0


def uniform_init(s, n, a, b):
    w = b - a
    out = [a + w * unit(draw(s.key, s.counter + i, 0)) for i in range(n)]
    s.counter += n
    return out


def normal_init(s, n, mean, std):
    out = [mean + std * normal_at(s.key, s.counter + i, 0) for i in range(n)]
    s.counter += n
    return out


def trunc_normal_init(s, n, mean, std, a, b):
    out = []
    for i in range(n):
        j = 0
        x = mean + std * normal_at(s.key, s.counter + i, 0)
        while x < a or x > b:
            j += 1
            x = mean + std * normal_at(s.key, s.counter + i, j)
        out.append(x)
    s.counter += n
    return out


def numel(shape):
    n = 1
    for d in shape:
        n *= d
    return n


def fans(shape):
    rf = numel(shape[2:])
    return shape[1] * rf, shape[0] * rf


def gain(nl, param):
    if nl in ("linear", "sigmoid") or nl.startswith("conv"):
        return 1.0
    if nl == "tanh":
        return 5.0 / 3.0
    if nl == "relu":
        return math.sqrt(2.0)
    if nl == "leaky_relu":
        return math.sqrt(2.0 / (1.0 + param * param))
    if nl == "selu":
        return 3.0 / 4.0
    raise ValueError(nl)


def xavier_std(shape, g):
    fi, fo = fans(shape)
    return g * math.sqrt(2.0 / float(fi + fo))


def xavier_uniform(s, shape, g):
    bound = math.sqrt(3.0) * xavier_std(shape, g)
    return uniform_init(s, numel(shape), 0.0 - bound, bound)


def xavier_normal(s, shape, g):
    return normal_init(s, numel(shape), 0.0, xavier_std(shape, g))


def kaiming_std(shape, a, fan_out, nl):
    fi, fo = fans(shape)
    fan = fo if fan_out else fi
    return gain(nl, a) / math.sqrt(float(fan))


def kaiming_uniform(s, shape, a, fan_out, nl):
    bound = math.sqrt(3.0) * kaiming_std(shape, a, fan_out, nl)
    return uniform_init(s, numel(shape), 0.0 - bound, bound)


def kaiming_normal(s, shape, a, fan_out, nl):
    return normal_init(s, numel(shape), 0.0, kaiming_std(shape, a, fan_out, nl))


def orthogonal(s, shape, g):
    rows = shape[0]
    n = numel(shape)
    cols = n // rows
    m, k = (rows, cols) if rows >= cols else (cols, rows)
    gv = normal_init(s, n, 0.0, 1.0)
    q = [0.0] * n
    for c in range(k):
        for i in range(m):
            q[c * m + i] = gv[i * cols + c] if rows >= cols else gv[c * cols + i]
    for c in range(k):
        for _ in range(2):
            for p in range(c):
                dot = 0.0
                for i in range(m):
                    dot = dot + q[p * m + i] * q[c * m + i]
                for i in range(m):
                    q[c * m + i] = q[c * m + i] - dot * q[p * m + i]
        nn = 0.0
        for i in range(m):
            x = q[c * m + i]
            nn = nn + x * x
        norm = math.sqrt(nn)
        for i in range(m):
            q[c * m + i] = q[c * m + i] / norm
    out = [0.0] * n
    for r in range(rows):
        for cc in range(cols):
            v = q[cc * m + r] if rows >= cols else q[r * m + cc]
            out[r * cols + cc] = v * g
    return out


# ── checks of the replica ──

def check_replica():
    mpmath.mp.dps = 40
    for x in [1e-16, 1e-9, 0.001, 0.1, 0.3, 0.5, 0.70710678, 0.99999, 1.0, 2.0, 1234.5]:
        ref = float(mpmath.log(x))
        assert abs(det_log(x) - ref) <= 4.5e-16 * max(1.0, abs(ref)), x
    for i in range(4000):
        u = i / 4000.0
        assert abs(det_cos2pi(u) - float(mpmath.cos(2 * mpmath.pi * mpmath.mpf(u)))) <= 2.3e-16, u
    # the formulas are torch's (bounds and stds)
    t = torch.empty(300, 200)
    for shape, g in [((300, 200), 1.0), ((300, 200), 5.0 / 3.0)]:
        fi, fo = torch.nn.init._calculate_fan_in_and_fan_out(torch.empty(*shape))
        assert fans(list(shape)) == (fi, fo)
    for nl, a in [("relu", 0.0), ("leaky_relu", 0.2), ("tanh", 0.0), ("selu", 0.0), ("linear", 0.0)]:
        assert gain(nl, a) == torch.nn.init.calculate_gain(nl, a), nl
    del t


# ── nn_init.json: bit for bit ──

def bit_cases():
    cases = []
    # raw draws
    for seed, pid in [(0, 0), (42, 0), (42, 1), (-1, 7), (123456789, 1000)]:
        key = stream_key(seed, pid)
        words = [hbits(draw(key, i, j)) for i, j in [(0, 0), (0, 1), (1, 0), (5, 3), (1000000, 0)]]
        cases.append({"id": "draw/%d_%d" % (seed, pid), "kind": "draw", "seed": seed, "param": pid,
                      "key": hbits(key), "ij": [[0, 0], [0, 1], [1, 0], [5, 3], [1000000, 0]], "words": words})
    xs = [1e-16, 2.0 ** -53, 1e-9, 0.001, 0.1, 0.25, 0.3, 0.5, 0.7071067811865476, 0.75, 0.99999, 1.0]
    cases.append({"id": "det_log", "kind": "det_log", "x": [hx(x) for x in xs], "want": [hx(det_log(x)) for x in xs]})
    us = [0.0, 0.01, 0.124999, 0.125, 0.2, 0.25, 0.3, 0.375, 0.5, 0.6, 0.625, 0.75, 0.875, 0.9, 0.999999]
    cases.append({"id": "det_cos2pi", "kind": "det_cos2pi", "x": [hx(u) for u in us],
                  "want": [hx(det_cos2pi(u)) for u in us]})

    def add(cid, kind, seed, pid, shape, out, **kw):
        c = {"id": cid, "kind": kind, "seed": seed, "param": pid, "shape": list(shape)}
        for k, v in kw.items():
            c[k] = hx(v) if isinstance(v, float) else v
        c["want"] = [hx(v) for v in out]
        cases.append(c)

    add("uniform", "uniform", 1, 0, [4, 5], uniform_init(Stream(1, 0), 20, -1.0, 3.0), a=-1.0, b=3.0)
    add("normal", "normal", 1, 1, [4, 5], normal_init(Stream(1, 1), 20, 2.0, 0.5), mean=2.0, std=0.5)
    add("trunc_normal", "trunc_normal", 2, 0, [30], trunc_normal_init(Stream(2, 0), 30, 0.0, 1.0, -0.5, 1.0),
        mean=0.0, std=1.0, a=-0.5, b=1.0)
    add("xavier_uniform", "xavier_uniform", 3, 0, [6, 4], xavier_uniform(Stream(3, 0), [6, 4], 1.0), gain=1.0)
    add("xavier_normal", "xavier_normal", 3, 1, [2, 3, 2, 2], xavier_normal(Stream(3, 1), [2, 3, 2, 2], 5.0 / 3.0),
        gain=5.0 / 3.0)
    add("kaiming_uniform/fan_in", "kaiming_uniform", 4, 0, [5, 7],
        kaiming_uniform(Stream(4, 0), [5, 7], 0.0, False, "leaky_relu"), a=0.0, fan_out=0, nl="leaky_relu")
    add("kaiming_uniform/fan_out", "kaiming_uniform", 4, 1, [5, 7, 3],
        kaiming_uniform(Stream(4, 1), [5, 7, 3], 0.1, True, "leaky_relu"), a=0.1, fan_out=1, nl="leaky_relu")
    add("kaiming_normal/fan_in", "kaiming_normal", 4, 2, [8, 3], kaiming_normal(Stream(4, 2), [8, 3], 0.0, False, "relu"),
        a=0.0, fan_out=0, nl="relu")
    add("kaiming_normal/fan_out", "kaiming_normal", 4, 3, [3, 8, 2, 2],
        kaiming_normal(Stream(4, 3), [3, 8, 2, 2], 0.0, True, "tanh"), a=0.0, fan_out=1, nl="tanh")
    add("orthogonal/tall", "orthogonal", 5, 0, [6, 4], orthogonal(Stream(5, 0), [6, 4], 1.0), gain=1.0)
    add("orthogonal/wide", "orthogonal", 5, 1, [3, 5], orthogonal(Stream(5, 1), [3, 5], 2.0), gain=2.0)
    add("orthogonal/conv", "orthogonal", 5, 2, [4, 2, 2, 2], orthogonal(Stream(5, 2), [4, 2, 2, 2], 1.0), gain=1.0)
    # a second call on the same stream continues it (counter)
    s = Stream(6, 0)
    first = normal_init(s, 7, 0.0, 1.0)
    second = uniform_init(s, 5, 0.0, 1.0)
    add("stream/continued", "continued", 6, 0, [12], first + second)
    return cases


# ── nn_init_stats.json: statistics against the theory and torch ──

def moments(x):
    x = np.asarray(x, dtype=np.float64)
    mu = x.mean()
    d = x - mu
    var = (d * d).mean()
    kurt = (d ** 4).mean() / (var * var) - 3.0
    return mu, var, kurt


STAT_N = 1000000
ORTHO_N, ORTHO_COUNT = 64, 245    # 245 matrices of 64 x 64: 1,003,520 entries


def stat_cases():
    torch.manual_seed(0)
    out = []

    def add(cid, kind, shape, mean_t, var_t, kurt_t, torch_sample, count=1, **kw):
        tm, tv, tk = moments(torch_sample)
        sd = math.sqrt(var_t)
        # torch itself is within the tolerances the Fides test applies
        assert abs(tm - mean_t) <= 0.01 * sd and abs(tv / var_t - 1.0) <= 0.01, (cid, tm, tv)
        c = {"id": cid, "kind": kind, "shape": list(shape), "count": count,
             "theory": {"mean": hx(mean_t), "var": hx(var_t), "kurt": hx(kurt_t)},
             "torch": {"mean": hx(tm), "var": hx(tv), "kurt": hx(tk), "n": int(np.asarray(torch_sample).size)}}
        for k, v in kw.items():
            c[k] = hx(v) if isinstance(v, float) else v
        out.append(c)

    def tinit(shape, f):
        t = torch.empty(*shape)
        f(t)
        return t.reshape(-1).numpy().copy()

    sh = [1000, 1000]
    b = math.sqrt(3.0) * xavier_std(sh, 1.0)
    add("xavier_uniform", "xavier_uniform", sh, 0.0, b * b / 3.0, -1.2,
        tinit(sh, lambda t: torch.nn.init.xavier_uniform_(t, gain=1.0)), gain=1.0)
    s = xavier_std(sh, 5.0 / 3.0)
    add("xavier_normal", "xavier_normal", sh, 0.0, s * s, 0.0,
        tinit(sh, lambda t: torch.nn.init.xavier_normal_(t, gain=5.0 / 3.0)), gain=5.0 / 3.0)
    sh = [500, 2000]
    s = kaiming_std(sh, 0.0, False, "leaky_relu")
    add("kaiming_uniform/fan_in", "kaiming_uniform", sh, 0.0, s * s, -1.2,
        tinit(sh, lambda t: torch.nn.init.kaiming_uniform_(t)), a=0.0, fan_out=0, nl="leaky_relu")
    s = kaiming_std(sh, 0.2, True, "leaky_relu")
    add("kaiming_uniform/fan_out", "kaiming_uniform", sh, 0.0, s * s, -1.2,
        tinit(sh, lambda t: torch.nn.init.kaiming_uniform_(t, a=0.2, mode="fan_out")), a=0.2, fan_out=1,
        nl="leaky_relu")
    s = kaiming_std(sh, 0.0, False, "relu")
    add("kaiming_normal/fan_in", "kaiming_normal", sh, 0.0, s * s, 0.0,
        tinit(sh, lambda t: torch.nn.init.kaiming_normal_(t, nonlinearity="relu")), a=0.0, fan_out=0, nl="relu")
    sh = [250, 40, 10, 10]
    s = kaiming_std(sh, 0.0, True, "relu")
    add("kaiming_normal/fan_out_conv", "kaiming_normal", sh, 0.0, s * s, 0.0,
        tinit(sh, lambda t: torch.nn.init.kaiming_normal_(t, mode="fan_out", nonlinearity="relu")), a=0.0,
        fan_out=1, nl="relu")
    sh = [STAT_N]
    add("uniform", "uniform", sh, 1.0, 16.0 / 12.0, -1.2, tinit(sh, lambda t: torch.nn.init.uniform_(t, -1.0, 3.0)),
        a=-1.0, b=3.0)
    add("normal", "normal", sh, 2.0, 9.0, 0.0, tinit(sh, lambda t: torch.nn.init.normal_(t, 2.0, 3.0)),
        mean=2.0, std=3.0)
    for cid, mu, sd, a, bb in [("trunc_normal/std", 0.0, 1.0, -2.0, 2.0), ("trunc_normal/skew", 0.5, 0.2, 0.0, 0.6)]:
        dist = stats.truncnorm((a - mu) / sd, (bb - mu) / sd, loc=mu, scale=sd)
        m_, v_, _, k_ = dist.stats(moments="mvsk")
        add(cid, "trunc_normal", sh, float(m_), float(v_), float(k_),
            tinit(sh, lambda t: torch.nn.init.trunc_normal_(t, mu, sd, a, bb)), mean=mu, std=sd, a=a, b=bb)
    # orthogonal: entries of a Haar n x n orthogonal matrix: mean 0,
    # variance 1/n, E x^4 = 3 / (n (n + 2)): excess kurtosis -6 / (n + 2)
    n = ORTHO_N
    sample = np.concatenate([tinit([n, n], lambda t: torch.nn.init.orthogonal_(t)) for _ in range(ORTHO_COUNT)])
    add("orthogonal", "orthogonal", [n, n], 0.0, 1.0 / n, -6.0 / (n + 2), sample, count=ORTHO_COUNT, gain=1.0)
    return out


def main():
    check_replica()
    doc = {
        "name": "nn_init",
        "function": "nn_init: stream_draw, det_log, det_cos2pi and every initialiser",
        "reference": "a Python replica of stdlib/nn_init.fd, operation for operation (IEEE binary64), "
                     "checked against math.log/math.cos and torch.nn.init's fans and gains",
        "generator": "tests/ml/oracle/gen_nn_init.py",
        "tolerance": {"kind": "exact"},
        "cases": bit_cases(),
    }
    with open(os.path.join(HERE, "nn_init.json"), "w", newline="\n") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    doc2 = {
        "name": "nn_init_stats",
        "function": "nn_init initialisers: mean, variance and excess kurtosis",
        "reference": "theory (uniform, normal, scipy.stats.truncnorm, Haar orthogonal) and torch %s "
                     "torch.nn.init on 1e6 samples (torch.manual_seed(0))" % torch.__version__,
        "generator": "tests/ml/oracle/gen_nn_init.py",
        "samples": STAT_N,
        "tolerance": {"kind": "close", "rel": hx(0.01), "abs": hx(0.0),
                      "note": "variance within 1% of the theory and of torch; mean within 0.01 sd; "
                              "kurtosis within 0.05 of torch's"},
        "cases": stat_cases(),
    }
    with open(os.path.join(HERE, "nn_init_stats.json"), "w", newline="\n") as f:
        json.dump(doc2, f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()

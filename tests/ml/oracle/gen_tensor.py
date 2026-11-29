#!/usr/bin/env python3
"""Oracle files for the 27 functions of stdlib/tensor.fd (aiml-roadmap AI1).

Writes tests/ml/oracle/tensor_<fn>.json, one file per function. Floats are
16 hex digits of their binary64 bits (tests/ml/README.md). The wanted value
is the exact result rounded once to binary64 where it can be computed
(fractions.Fraction for sums and products, mpmath at 60 digits for exp);
NumPy / PyTorch are checked to agree with it within the stated tolerance.

Deterministic: fixed seeds, no time or machine dependence. Needs numpy,
mpmath and torch (torch only for a cross-check of sigmoid and softmax).

    python tests/ml/oracle/gen_tensor.py
"""

import json
import math
import os
import struct
import sys
from fractions import Fraction

import mpmath
import numpy as np

try:
    import torch
except ImportError:  # the cross-check is skipped without torch
    torch = None

HERE = os.path.dirname(os.path.abspath(__file__))
GEN = "tests/ml/oracle/gen_tensor.py"
mpmath.mp.dps = 60

INF = float("inf")
NAN = float("nan")


def hx(x):
    """binary64 bits of x as 16 lowercase hex digits."""
    return struct.pack(">d", float(x)).hex()


def tol_hex(rel, abs_):
    return {"kind": "close", "rel": hx(rel), "abs": hx(abs_),
            "note": "rel %g, abs %g" % (rel, abs_)}


EXACT = {"kind": "exact"}


def tens(a):
    a = np.asarray(a, dtype=np.float64)
    return {"shape": [int(s) for s in a.shape], "data": [hx(v) for v in a.reshape(-1)]}


def rng(seed):
    return np.random.default_rng(seed)


def normal(seed, shape):
    return rng(seed).standard_normal(shape)


def ints(seed, shape, lo=-9, hi=10):
    return rng(seed).integers(lo, hi, size=shape).astype(np.float64)


SPECIAL = [0.0, -0.0, 1.0, -1.0, 0.5, 0.1, 1.0 / 3.0, -2.5, INF, -INF, NAN,
           5e-324, -5e-324, 2.2250738585072014e-308, 1.7976931348623157e308,
           -1.7976931348623157e308, 1e-300, 1e300, 3.0, 7.0]


def write(name, function, reference, tolerance, cases):
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids)), name + ": duplicate case ids"
    doc = {"name": name, "function": function, "reference": reference,
           "generator": GEN, "tolerance": tolerance}
    path = os.path.join(HERE, name + ".json")
    # one case per line: small diffs when a case changes
    head = json.dumps(doc, separators=(", ", ": "))[:-1]
    lines = [json.dumps(c, separators=(",", ":")) for c in cases]
    text = head + ', "cases": [\n' + ",\n".join(lines) + "\n]}\n"
    json.loads(text)
    with open(path, "w", newline="\n") as f:
        f.write(text)
    print("wrote %s (%d cases, %d bytes)" % (os.path.relpath(path), len(cases), len(text)))


# ─── exact references ──────────────────────────────────────────────────

def exact_sum(xs):
    """sum of floats, rounded once (inf/nan follow IEEE)."""
    xs = [float(x) for x in xs]
    if any(math.isnan(x) for x in xs):
        return NAN
    if any(math.isinf(x) for x in xs):
        if INF in xs and -INF in xs:
            return NAN
        return INF if INF in xs else -INF
    return float(sum((Fraction(x) for x in xs), Fraction(0)))


def exact_dot(a, b):
    return float(sum((Fraction(float(x)) * Fraction(float(y)) for x, y in zip(a, b)), Fraction(0)))


def exact_matmul(a, b):
    m, k = a.shape
    k2, n = b.shape
    assert k == k2
    out = np.zeros((m, n))
    for i in range(m):
        for j in range(n):
            out[i, j] = exact_dot(a[i, :], b[:, j])
    return out


def mp_sigmoid(x):
    x = float(x)
    if math.isinf(x):
        return 1.0 if x > 0 else 0.0
    return float(1 / (1 + mpmath.exp(-mpmath.mpf(x))))


def mp_softmax_last(a):
    a = np.asarray(a, dtype=np.float64)
    if a.ndim == 0:
        return np.ones(())
    rows = a.reshape(-1, a.shape[-1])
    out = np.zeros_like(rows)
    for r in range(rows.shape[0]):
        row = [mpmath.mpf(float(v)) if not math.isinf(v) else None for v in rows[r]]
        m = max(v for v in row if v is not None)
        e = [mpmath.exp(v - m) if v is not None else mpmath.mpf(0) for v in row]
        s = sum(e)
        out[r] = [float(v / s) for v in e]
    return out.reshape(a.shape)


def close(got, want, rel, abs_):
    got = np.asarray(got, dtype=np.float64).reshape(-1)
    want = np.asarray(want, dtype=np.float64).reshape(-1)
    for g, w in zip(got, want):
        if math.isnan(w) or math.isnan(g):
            assert math.isnan(w) and math.isnan(g), (g, w)
        elif math.isinf(w) or math.isinf(g):
            assert g == w, (g, w)
        else:
            assert abs(g - w) <= max(abs_, rel * abs(w)), (g, w, abs(g - w))


def same_bits(got, want):
    got = np.asarray(got, dtype=np.float64).reshape(-1)
    want = np.asarray(want, dtype=np.float64).reshape(-1)
    for g, w in zip(got, want):
        if math.isnan(w):
            assert math.isnan(g)
        else:
            assert hx(g) == hx(w), (g, w)


# ─── the 27 functions ──────────────────────────────────────────────────

SHAPES = [[1], [5], [2, 3], [3, 1], [1, 4], [2, 3, 4], [2, 1, 2, 3]]


def gen_creators():
    for fn, value in (("zeros", 0.0), ("ones", 1.0)):
        cases = []
        for s in SHAPES + [[0], [3, 0]]:
            cases.append({"id": fn + "/" + "x".join(map(str, s)) if s else fn + "/scalar",
                          "shape": s, "want": tens(np.full(s, value))})
        write("tensor_" + fn, "tensor::" + fn, "numpy.%s(shape, float64)" % fn, EXACT, cases)

    cases = []
    vals = [2.5, -0.0, 0.1, 1e300, -1e-310, INF, -INF, NAN, 7.0]
    for i, s in enumerate(SHAPES):
        v = vals[i % len(vals)]
        cases.append({"id": "filled/%s_%d" % ("x".join(map(str, s)), i), "shape": s,
                      "value": hx(v), "want": tens(np.full(s, v))})
    for j, v in enumerate(vals):
        cases.append({"id": "filled/value_%d" % j, "shape": [2, 2], "value": hx(v),
                      "want": tens(np.full([2, 2], v))})
    write("tensor_filled", "tensor::filled", "numpy.full(shape, value, float64)", EXACT, cases)

    cases = []
    big = [2 ** 53, 2 ** 53 + 1, -(2 ** 53) - 1, 2 ** 62, -(2 ** 63), 2 ** 63 - 1, 0, -1, 123456789]
    srcs = [
        ("1x4", [1, 2, 3, 4], [4]),
        ("2x2", [1, 2, 3, 4], [2, 2]),
        ("2x3", [-3, -2, -1, 0, 1, 2], [2, 3]),
        ("3x1", [7, 8, 9], [3, 1]),
        ("2x2x2", list(range(8)), [2, 2, 2]),
        ("big", big, [len(big)]),
        ("big_3x3", big, [3, 3]),
    ]
    for name, data, s in srcs:
        want = np.array([float(x) for x in data]).reshape(s)  # int -> nearest double
        cases.append({"id": "from_vec/" + name, "ints": data, "shape": s, "want": tens(want)})
    write("tensor_from_vec", "tensor::from_vec", "numpy.array(ints).astype(float64).reshape(shape)",
          EXACT, cases)


def gen_access():
    cases = []
    for i, s in enumerate(SHAPES):
        a = normal(100 + i, s)
        flat = a.reshape(-1)
        r = rng(200 + i)
        for k in range(4):
            idx = [int(r.integers(0, d)) for d in s]
            cases.append({"id": "get/%d_%d" % (i, k), "t": tens(a), "index": idx,
                          "want": hx(a[tuple(idx)])})
    a = np.array([[INF, -0.0], [NAN, 5e-324]])
    for idx in ([0, 0], [0, 1], [1, 0], [1, 1]):
        cases.append({"id": "get/special_%d%d" % tuple(idx), "t": tens(a), "index": idx,
                      "want": hx(a[tuple(idx)])})
    write("tensor_get", "tensor::get", "numpy a[index]", EXACT, cases)

    cases = []
    for i, s in enumerate(SHAPES):
        a = normal(300 + i, s)
        r = rng(400 + i)
        idx = [int(r.integers(0, d)) for d in s]
        v = SPECIAL[i % len(SPECIAL)] if i % 2 else float(r.standard_normal())
        b = a.copy()
        b[tuple(idx)] = v
        cases.append({"id": "set/%d" % i, "t": tens(a), "index": idx, "value": hx(v), "want": tens(b)})
    for j, v in enumerate([-0.0, INF, NAN, 5e-324, -1.7976931348623157e308]):
        a = np.ones([2, 3])
        b = a.copy()
        b[1, j % 3] = v
        cases.append({"id": "set/special_%d" % j, "t": tens(a), "index": [1, j % 3],
                      "value": hx(v), "want": tens(b)})
    write("tensor_set", "tensor::set", "numpy a[index] = value", EXACT, cases)

    for fn in ("shape", "ndim", "size"):
        cases = []
        for i, s in enumerate(SHAPES + [[4, 5, 6], [1, 1, 1, 1, 7]]):
            a = np.zeros(s)
            want = {"shape": [int(x) for x in a.shape], "ndim": int(a.ndim), "size": int(a.size)}[fn]
            cases.append({"id": "%s/%s" % (fn, "x".join(map(str, s))), "t": tens(normal(500 + i, s)),
                          "want": want})
        write("tensor_" + fn, "tensor::" + fn, "numpy a.%s" % fn, EXACT, cases)


def gen_shape_ops():
    cases = []
    pairs = [([6], [2, 3]), ([2, 3], [3, 2]), ([2, 3], [6]), ([2, 3, 4], [4, 6]), ([2, 3, 4], [24]),
             ([4, 6], [2, 2, 2, 3]), ([1, 5], [5, 1]), ([2, 1, 2, 3], [3, 4])]
    for i, (s, ns) in enumerate(pairs):
        a = normal(600 + i, s)
        cases.append({"id": "reshape/%s_to_%s" % ("x".join(map(str, s)), "x".join(map(str, ns))),
                      "t": tens(a), "shape": ns, "want": tens(a.reshape(ns))})
    write("tensor_reshape", "tensor::reshape", "numpy a.reshape(shape) (row-major)", EXACT, cases)

    cases = []
    for i, s in enumerate([[2, 3], [3, 2], [1, 4], [4, 1], [5, 5], [3, 7]]):
        a = normal(700 + i, s)
        cases.append({"id": "transpose/%s" % "x".join(map(str, s)), "t": tens(a), "want": tens(a.T)})
    a = normal(710, [4])
    cases.append({"id": "transpose/1d", "t": tens(a), "want": tens(a.T)})
    write("tensor_transpose", "tensor::transpose", "numpy a.T (2-D and 1-D)", EXACT, cases)

    cases = []
    for i, s in enumerate(SHAPES):
        a = normal(800 + i, s)
        cases.append({"id": "clone/%s" % "x".join(map(str, s)), "t": tens(a), "want": tens(a.copy())})
    a = np.array([[INF, -0.0, NAN], [5e-324, -1.0, 1e300]])
    cases.append({"id": "clone/special", "t": tens(a), "want": tens(a.copy())})
    # independence: set on the clone leaves the original as it was
    a = normal(820, [2, 3])
    b = a.copy()
    b[1, 2] = 42.0
    cases.append({"id": "clone/independent", "t": tens(a), "index": [1, 2], "value": hx(42.0),
                  "want": tens(b), "want_original": tens(a)})
    write("tensor_clone", "tensor::clone", "numpy a.copy()", EXACT, cases)


def gen_elementwise():
    for fn, op in (("add", np.add), ("sub", np.subtract), ("mul", np.multiply)):
        cases = []
        for i, s in enumerate(SHAPES):
            a = normal(1000 + i, s)
            b = normal(1100 + i, s) * (10.0 ** (i - 3))
            cases.append({"id": "%s/%s" % (fn, "x".join(map(str, s))), "a": tens(a), "b": tens(b),
                          "want": tens(op(a, b))})
        sp = np.array(SPECIAL)
        with np.errstate(all="ignore"):
            for k in range(3):
                b = np.roll(sp, k + 1)
                cases.append({"id": "%s/special_%d" % (fn, k), "a": tens(sp), "b": tens(b),
                              "want": tens(op(sp, b))})
            # rounding: halfway and near-halfway sums, subnormal results
            a = np.array([1.0, 1.0, 1e16, 0.1, 2.2250738585072014e-308, 1.5e-323])
            b = np.array([2.0 ** -53, 3 * 2.0 ** -53, 1.0, 0.2, -2.2250738585072009e-308, 0.5])
            cases.append({"id": "%s/rounding" % fn, "a": tens(a), "b": tens(b), "want": tens(op(a, b))})
        write("tensor_" + fn, "tensor::" + fn, "numpy.%s float64 (IEEE, correctly rounded)" % op.__name__,
              EXACT, cases)

    cases = []
    for i, s in enumerate(SHAPES):
        a = normal(1200 + i, s)
        sc = [2.0, -0.5, 0.1, 3.0, 1e-300, -7.25, 1e10][i]
        cases.append({"id": "scale/%s" % "x".join(map(str, s)), "t": tens(a), "s": hx(sc),
                      "want": tens(a * sc)})
    sp = np.array(SPECIAL)
    with np.errstate(all="ignore"):
        for k, sc in enumerate([0.0, -0.0, INF, NAN, -1.0, 1e308]):
            cases.append({"id": "scale/special_%d" % k, "t": tens(sp), "s": hx(sc), "want": tens(sp * sc)})
    write("tensor_scale", "tensor::scale", "numpy a * s float64", EXACT, cases)

    cases = []
    for i, s in enumerate(SHAPES):
        a = normal(1300 + i, s) * 10
        cases.append({"id": "relu/%s" % "x".join(map(str, s)), "t": tens(a), "want": tens(np.maximum(a, 0.0))})
    a = np.array([INF, -INF, 5e-324, -5e-324, 1e300, -1e300, 0.0, 2.0])
    cases.append({"id": "relu/special", "t": tens(a), "want": tens(np.maximum(a, 0.0))})
    write("tensor_relu", "tensor::relu", "numpy.maximum(a, 0) (no -0.0 or NaN input: unspecified)",
          EXACT, cases)

    cases = []
    tol_sig = (1e-14, 1e-300)
    for i, s in enumerate(SHAPES):
        a = normal(1400 + i, s) * 4
        want = np.vectorize(mp_sigmoid)(a)
        if torch is not None:
            close(torch.sigmoid(torch.tensor(a, dtype=torch.float64)).numpy(), want, *tol_sig)
        cases.append({"id": "sigmoid/%s" % "x".join(map(str, s)), "t": tens(a), "want": tens(want)})
    a = np.array([0.0, -0.0, 1e-20, -1e-20, 20.0, -20.0, 36.0, -36.0, 40.0, -40.0, 100.0, -100.0,
                  700.0, -700.0, 709.0, -709.0, 800.0, -800.0, INF, -INF])
    want = np.vectorize(mp_sigmoid)(a)
    cases.append({"id": "sigmoid/range", "t": tens(a), "want": tens(want)})
    write("tensor_sigmoid", "tensor::sigmoid", "1 / (1 + exp(-x)) in mpmath (60 digits), rounded once",
          tol_hex(*tol_sig), cases)


def gen_linalg():
    tol_mm = (1e-12, 1e-13)
    cases = []
    dims = [(1, 1, 1), (2, 2, 2), (2, 3, 4), (4, 3, 2), (1, 5, 1), (5, 1, 5), (3, 8, 3), (7, 16, 5)]
    for i, (m, k, n) in enumerate(dims):
        a = normal(2000 + i, [m, k])
        b = normal(2100 + i, [k, n])
        want = exact_matmul(a, b)
        close(a @ b, want, *tol_mm)
        cases.append({"id": "matmul/%dx%dx%d" % (m, k, n), "a": tens(a), "b": tens(b), "want": tens(want)})
    for i, (m, k, n) in enumerate([(2, 2, 2), (3, 4, 2), (6, 6, 6)]):
        a = ints(2200 + i, [m, k])
        b = ints(2300 + i, [k, n])
        want = a @ b
        assert np.array_equal(want, exact_matmul(a, b))
        cases.append({"id": "matmul/int_%dx%dx%d" % (m, k, n), "a": tens(a), "b": tens(b),
                      "want": tens(want), "tolerance": EXACT})
    write("tensor_matmul", "tensor::matmul", "(M,K)@(K,N): exact sum of products (fractions), rounded once; "
          "numpy matmul agrees within the tolerance", tol_hex(*tol_mm), cases)

    cases = []
    for i, n in enumerate([1, 2, 3, 8, 17, 64]):
        a = normal(2400 + i, [n])
        b = normal(2500 + i, [n])
        want = exact_dot(a, b)
        close(np.dot(a, b), want, *tol_mm)
        cases.append({"id": "dot/n%d" % n, "a": tens(a), "b": tens(b), "want": hx(want)})
    a = ints(2600, [10])
    b = ints(2601, [10])
    cases.append({"id": "dot/int", "a": tens(a), "b": tens(b), "want": hx(float(np.dot(a, b))),
                  "tolerance": EXACT})
    write("tensor_dot", "tensor::dot", "sum of a[i]*b[i], exact (fractions), rounded once", tol_hex(*tol_mm),
          cases)


def gen_reductions():
    tol_sum = (1e-12, 1e-12)
    cases_sum, cases_mean, cases_max, cases_min = [], [], [], []
    shapes = SHAPES + [[100], [10, 10]]
    for i, s in enumerate(shapes):
        a = normal(3000 + i, s)
        flat = a.reshape(-1)
        st = exact_sum(flat)
        close(np.sum(a), st, *tol_sum)
        tag = "x".join(map(str, s))
        cases_sum.append({"id": "sum/" + tag, "t": tens(a), "want": hx(st)})
        mn = float(sum((Fraction(float(x)) for x in flat), Fraction(0)) / len(flat))
        close(np.mean(a), mn, *tol_sum)
        cases_mean.append({"id": "mean/" + tag, "t": tens(a), "want": hx(mn)})
        cases_max.append({"id": "max/" + tag, "t": tens(a), "want": hx(np.max(a))})
        cases_min.append({"id": "min/" + tag, "t": tens(a), "want": hx(np.min(a))})
    a = ints(3100, [4, 5])
    cases_sum.append({"id": "sum/int", "t": tens(a), "want": hx(np.sum(a)), "tolerance": EXACT})
    cases_mean.append({"id": "mean/int", "t": tens(a), "want": hx(float(Fraction(int(np.sum(a)), 20))),
                       "tolerance": EXACT})
    for k, row in enumerate([[1.0, INF, 2.0], [1.0, -INF], [INF, -INF], [1.0, NAN, 2.0]]):
        a = np.array(row)
        cases_sum.append({"id": "sum/special_%d" % k, "t": tens(a), "want": hx(exact_sum(row))})
        cases_mean.append({"id": "mean/special_%d" % k, "t": tens(a), "want": hx(exact_sum(row) / len(row))})
    for k, row in enumerate([[-3.0, -1.0, -2.0], [5.0], [INF, 1.0], [-INF, 1.0], [-1e300, -5e-324],
                             [2.0, 7.0, 7.0, -7.0]]):
        a = np.array(row)
        cases_max.append({"id": "max/special_%d" % k, "t": tens(a), "want": hx(np.max(a))})
        cases_min.append({"id": "min/special_%d" % k, "t": tens(a), "want": hx(np.min(a))})
    write("tensor_sum", "tensor::sum", "sum of all elements, exact (fractions), rounded once",
          tol_hex(*tol_sum), cases_sum)
    write("tensor_mean", "tensor::mean", "sum / size, exact (fractions), rounded once",
          tol_hex(*tol_sum), cases_mean)
    write("tensor_max", "tensor::max", "numpy.max (no NaN input: unspecified)", EXACT, cases_max)
    write("tensor_min", "tensor::min", "numpy.min (no NaN input: unspecified)", EXACT, cases_min)


def gen_softmax():
    tol_sm = (1e-14, 1e-300)
    cases = []
    probe = np.array([[0.0, 1.0], [2.0, 3.0]])
    inputs = [
        ("1d_n4", normal(4000, [4])),
        ("1d_n10", normal(4001, [10]) * 3),
        ("1d_big", np.array([1000.0, 1001.0, 1002.0])),
        ("2x2_probe", probe),  # the aiml-roadmap table's probe
        ("2x3", normal(4002, [2, 3])),
        ("3x4", normal(4003, [3, 4]) * 5),
        ("2x3x4", normal(4004, [2, 3, 4])),
        ("rows_big", np.array([[1000.0, 1001.0], [-1000.0, -1001.0]])),
        ("rows_neginf", np.array([[0.0, -INF, 1.0], [-INF, 2.0, 2.0]])),
        ("1x5", normal(4005, [1, 5])),
        ("5x1", normal(4006, [5, 1])),
    ]
    for name, a in inputs:
        want = mp_softmax_last(a)
        if torch is not None:
            close(torch.softmax(torch.tensor(a, dtype=torch.float64), dim=-1).numpy(), want, *tol_sm)
        cases.append({"id": "softmax/" + name, "t": tens(a), "want": tens(want)})
    write("tensor_softmax", "tensor::softmax", "softmax over the LAST axis (tensor.fd), mpmath 60 digits, "
          "rounded once; torch.softmax(dim=-1) agrees", tol_hex(*tol_sm), cases)


def fmt_str(v):
    # tensor.fd to_str: an integral finite value below 1e15 as an integer,
    # anything else with 4 decimals (C printf "%.4f")
    if math.isfinite(v) and v == math.floor(v) and abs(v) < 1e15:
        return "%d" % int(v)
    return "%.4f" % v


def fmt_json(v):
    # tensor.fd to_json: an integral value as an integer, any other in the
    # shortest text that reads back as the same double, fixed-point
    from decimal import Decimal
    if math.isfinite(v) and v == math.trunc(v) and abs(v) < 1e15:
        return "%d" % int(v)
    return format(Decimal(repr(float(v))), "f")


def gen_text():
    tests = [
        ("1d_int", np.array([1.0, 2.0, 3.0])),
        ("1d_frac", np.array([0.5, -2.25, 1.0 / 3.0, 2.0])),
        ("2x2_int", np.array([[1.0, 2.0], [3.0, 4.0]])),
        ("2x3_mixed", np.array([[0.0, -1.0, 0.125], [10.0, -0.5, 3.14159]])),
        ("3x1", np.array([[1.5], [-7.0], [100.0]])),
        ("1x3", np.array([[-3.0, 0.1, 2.0]])),
        ("1d_one", np.array([42.0])),
        ("1d_large", np.array([123456789.0, -987654321.0, 0.001])),
    ]
    cases_str, cases_json = [], []
    for name, a in tests:
        if a.ndim == 1:
            s = "[" + ", ".join(fmt_str(v) for v in a) + "]"
        else:
            s = "[" + ", ".join("[" + ", ".join(fmt_str(v) for v in row) + "]" for row in a) + "]"
        cases_str.append({"id": "to_str/" + name, "t": tens(a), "want": s})
        j = '{"shape":[' + ",".join(str(d) for d in a.shape) + '],"data":[' + \
            ",".join(fmt_json(v) for v in a.reshape(-1)) + "]}"
        json.loads(j)
        cases_json.append({"id": "to_json/" + name, "t": tens(a), "want": j})
    a = np.array([[[1.0, 2.0], [3.0, 4.0]], [[5.0, 6.0], [7.0, 8.0]]])
    cases_json.append({"id": "to_json/2x2x2", "t": tens(a),
                       "want": '{"shape":[2,2,2],"data":[1,2,3,4,5,6,7,8]}'})
    write("tensor_to_str", "tensor::to_str",
          "1-D [a, b], 2-D [[a, b], [c, d]]; integral values as integers, others %.4f", EXACT, cases_str)
    write("tensor_to_json", "tensor::to_json",
          '{"shape":[..],"data":[..]} flat; integral values as integers, others shortest round-trip, '
          "fixed-point", EXACT, cases_json)


def main():
    gen_creators()
    gen_access()
    gen_shape_ops()
    gen_elementwise()
    gen_linalg()
    gen_reductions()
    gen_softmax()
    gen_text()


if __name__ == "__main__":
    sys.exit(main())

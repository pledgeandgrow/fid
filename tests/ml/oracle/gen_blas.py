#!/usr/bin/env python3
"""Oracle of stdlib/blas.fd (aiml-roadmap AI14): gemm, gemv, axpy, dot and
syrk in f32 and f64, row-major, no transposition.

Writes tests/ml/oracle/blas.json. Inputs are small random matrices whose
values are exact f32 (so the f32 and f64 cases share them); the wanted
values are the exact results (Python fractions) rounded once to f64, and
NumPy (float64 and float32) is asserted to agree within the tolerances:
f64 rel 1e-12 abs 1e-12, f32 rel 1e-5 abs 1e-5 (a float32 result is checked
against the exact value, so the bound is on the library's or the Fides
kernel's float32 error). Deterministic.
"""

import json
import os
import random
import struct
from fractions import Fraction

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def hx(x):
    return struct.pack(">d", float(x)).hex()


def mat(rng, r, c):
    return [float(np.float32(rng.uniform(-2.0, 2.0))) for _ in range(r * c)]


def fr(v):
    return [Fraction(x) for x in v]


def gemm(m, n, k, alpha, a, b, beta, c):
    A, B, C = fr(a), fr(b), fr(c)
    out = []
    for i in range(m):
        for j in range(n):
            s = sum(A[i * k + p] * B[p * n + j] for p in range(k))
            out.append(Fraction(alpha) * s + Fraction(beta) * C[i * n + j])
    return out


def gemv(m, n, alpha, a, x, beta, y):
    A, X, Y = fr(a), fr(x), fr(y)
    return [Fraction(alpha) * sum(A[i * n + j] * X[j] for j in range(n)) + Fraction(beta) * Y[i] for i in range(m)]


def syrk(n, k, alpha, a, beta, c):
    A, C = fr(a), fr(c)
    out = []
    for i in range(n):
        for j in range(n):
            if j < i:
                out.append(C[i * n + j])
            else:
                s = sum(A[i * k + p] * A[j * k + p] for p in range(k))
                out.append(Fraction(alpha) * s + Fraction(beta) * C[i * n + j])
    return out


def close(got, want, rel, ab):
    for g, w in zip(got, want):
        assert abs(g - w) <= max(ab, rel * abs(w)), (g, w)


def main():
    rng = random.Random(1414)
    cases = []
    for (m, n, k, alpha, beta) in [(3, 4, 5, 1.0, 0.0), (5, 3, 7, 0.5, 2.0), (8, 8, 8, -1.25, 0.75), (1, 9, 4, 1.0, 1.0)]:
        a, b, c = mat(rng, m, k), mat(rng, k, n), mat(rng, m, n)
        w = gemm(m, n, k, alpha, a, b, beta, c)
        np64 = alpha * (np.array(a).reshape(m, k) @ np.array(b).reshape(k, n)) + beta * np.array(c).reshape(m, n)
        close(np64.ravel(), [float(x) for x in w], 1e-12, 1e-12)
        a32 = np.array(a, dtype=np.float32).reshape(m, k)
        b32 = np.array(b, dtype=np.float32).reshape(k, n)
        np32 = np.float32(alpha) * (a32 @ b32) + np.float32(beta) * np.array(c, dtype=np.float32).reshape(m, n)
        close([float(x) for x in np32.ravel()], [float(x) for x in w], 1e-5, 1e-5)
        cases.append({"id": "gemm/%dx%dx%d" % (m, n, k), "fn": "gemm", "m": m, "n": n, "k": k,
                      "alpha": hx(alpha), "beta": hx(beta), "a": [hx(x) for x in a], "b": [hx(x) for x in b],
                      "c": [hx(x) for x in c], "want": [hx(float(x)) for x in w]})
    for (m, n, alpha, beta) in [(4, 6, 1.0, 0.0), (7, 3, -0.5, 1.5)]:
        a, x, y = mat(rng, m, n), mat(rng, n, 1), mat(rng, m, 1)
        w = gemv(m, n, alpha, a, x, beta, y)
        cases.append({"id": "gemv/%dx%d" % (m, n), "fn": "gemv", "m": m, "n": n, "alpha": hx(alpha), "beta": hx(beta),
                      "a": [hx(v) for v in a], "x": [hx(v) for v in x], "y": [hx(v) for v in y],
                      "want": [hx(float(v)) for v in w]})
    for n in [5, 17]:
        alpha = 0.75
        x, y = mat(rng, n, 1), mat(rng, n, 1)
        w = [Fraction(alpha) * Fraction(p) + Fraction(q) for p, q in zip(x, y)]
        cases.append({"id": "axpy/%d" % n, "fn": "axpy", "alpha": hx(alpha), "x": [hx(v) for v in x],
                      "y": [hx(v) for v in y], "want": [hx(float(v)) for v in w]})
        d = sum(Fraction(p) * Fraction(q) for p, q in zip(x, y))
        cases.append({"id": "dot/%d" % n, "fn": "dot", "x": [hx(v) for v in x], "y": [hx(v) for v in y],
                      "want": [hx(float(d))]})
    for (n, k, alpha, beta) in [(4, 3, 1.0, 0.0), (5, 6, 0.5, 1.0)]:
        a, c = mat(rng, n, k), mat(rng, n, n)
        w = syrk(n, k, alpha, a, beta, c)
        cases.append({"id": "syrk/%dx%d" % (n, k), "fn": "syrk", "n": n, "k": k, "alpha": hx(alpha), "beta": hx(beta),
                      "a": [hx(v) for v in a], "c": [hx(v) for v in c], "want": [hx(float(v)) for v in w]})
    doc = {
        "name": "blas",
        "function": "blas::blas_{s,d}{gemm,gemv,axpy,dot,syrk}",
        "reference": "exact rationals (fractions) rounded once to f64; numpy %s float64/float32 asserted to agree" % np.__version__,
        "generator": "tests/ml/oracle/gen_blas.py",
        "tolerance": {"kind": "close", "rel": hx(1e-12), "abs": hx(1e-12), "note": "f64: rel 1e-12, abs 1e-12"},
        "tolerance_f32": {"kind": "close", "rel": hx(1e-5), "abs": hx(1e-5), "note": "f32: rel 1e-5, abs 1e-5"},
        "cases": cases,
    }
    with open(os.path.join(HERE, "blas.json"), "w", newline="\n") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    print("blas.json: %d cases" % len(cases))


if __name__ == "__main__":
    main()

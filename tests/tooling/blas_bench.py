#!/usr/bin/env python3
"""AI15: NumPy's side of tests/tooling/blas-bench.sh.

    python tests/tooling/blas_bench.py time <N> [<N> ...]
    python tests/tooling/blas_bench.py compare <prefix> <N>

time     the best time of float32 A @ B (N x N) over a few runs, on the
         inputs of tests/ml/blas_bench.fd, with the threads the environment
         gives the BLAS (OPENBLAS_NUM_THREADS=1 for one):
             NUMPY N <n> us <best> gflops <2 N^3 / best>
compare  the product tests/ml/blas_bench.fd wrote (<prefix>.<i>.f32, files
         of 256 rows of little-endian float32) against NumPy's float32
         A @ B and against the float64 product of the same inputs:
             COMPARE N <n> max|fides-numpy| <d> rel <d / max|C|>
                 fides-exact <e> numpy-exact <ne>
         `rel` is the largest difference divided by the largest magnitude
         in the product. The inputs are in [-1, 1), so elements of the
         product grow like sqrt(N) and float32 keeps about 7 digits of
         them: the absolute difference between two correct float32
         products grows with N, the relative one does not.
"""

import os
import sys
import time

import numpy as np

A = np.uint64(6364136223846793005)
C = np.uint64(1442695040888963407)


def lcg(state, count):
    """count values of blas_bench.fd's LCG from `state`; the state after."""
    old = np.seterr(over="ignore")
    try:
        pw = np.empty(count + 1, dtype=np.uint64)
        pw[0] = 1
        pw[1:] = A
        np.multiply.accumulate(pw, out=pw)              # A^i mod 2^64
        geo = np.empty(count + 1, dtype=np.uint64)
        geo[0] = 0
        np.cumsum(pw[:-1], out=geo[1:])                 # sum of A^t, t < i
        s = pw * np.uint64(state) + C * geo             # state after i steps
    finally:
        np.seterr(**old)
    v = ((s[1:] >> np.uint64(40)) & np.uint64(0xFFFFFF)).astype(np.float64)
    return ((v - 8388608.0) / 8388608.0).astype(np.float32), int(s[-1])


def inputs(n):
    a, s = lcg(88172645463325252, n * n)
    b, _ = lcg(s, n * n)
    return a.reshape(n, n), b.reshape(n, n)


def cmd_time(ns):
    for n in ns:
        a, b = inputs(n)
        best = None
        spent = 0.0
        runs = 0
        while runs < 3 or (spent < 0.3 and runs < 200):
            t = time.perf_counter()
            a @ b
            dt = time.perf_counter() - t
            best = dt if best is None or dt < best else best
            spent += dt
            runs += 1
        print("NUMPY N %d us %d gflops %.2f" % (n, round(best * 1e6), 2.0 * n ** 3 / best / 1e9))
    return 0


def cmd_compare(prefix, n):
    parts = []
    i = 0
    while os.path.exists("%s.%d.f32" % (prefix, i)):
        parts.append(np.fromfile("%s.%d.f32" % (prefix, i), dtype="<f4"))
        i += 1
    got = np.concatenate(parts) if parts else np.empty(0, dtype=np.float32)
    if got.size != n * n:
        print("FAIL %d elements in %s.*.f32, want %d" % (got.size, prefix, n * n))
        return 1
    got = got.reshape(n, n).astype(np.float64)
    a, b = inputs(n)
    want = (a @ b).astype(np.float64)
    exact = a.astype(np.float64) @ b.astype(np.float64)
    d = float(np.max(np.abs(got - want)))
    scale = float(np.max(np.abs(exact)))
    print("COMPARE N %d max|fides-numpy| %.3g rel %.3g fides-exact %.3g numpy-exact %.3g max|C| %.3g"
          % (n, d, d / scale, float(np.max(np.abs(got - exact))), float(np.max(np.abs(want - exact))), scale))
    return 0


def main(argv):
    if len(argv) >= 3 and argv[1] == "time":
        return cmd_time([int(x) for x in argv[2:]])
    if len(argv) == 4 and argv[1] == "compare":
        return cmd_compare(argv[2], int(argv[3]))
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))

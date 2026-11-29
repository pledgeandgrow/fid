#!/usr/bin/env python3
"""AI14: compare the C = A @ B that tests/ml/blas_1024.fd wrote (a .npy of
float64 holding float32 values) with NumPy's float32 matmul on the same
inputs (the program's 64-bit LCG, reproduced here).

    python tests/tooling/blas_compare.py <c.npy> [N] [tolerance]

Prints the largest absolute difference and `OK` when it is at most the
tolerance (default 1e-4), `FAIL` otherwise (exit 1).
"""

import sys

import numpy as np

M64 = (1 << 64) - 1


def lcg(state, count):
    out = np.empty(count, dtype=np.float32)
    s = state
    for i in range(count):
        s = (s * 6364136223846793005 + 1442695040888963407) & M64
        v = (s >> 40) & 0xFFFFFF
        out[i] = np.float32((v - 8388608) / 8388608.0)
    return out, s


def main(argv):
    path = argv[1]
    n = int(argv[2]) if len(argv) > 2 else 1024
    tol = float(argv[3]) if len(argv) > 3 else 1e-4
    a, s = lcg(88172645463325252, n * n)
    b, _ = lcg(s, n * n)
    want = a.reshape(n, n) @ b.reshape(n, n)
    exact = a.reshape(n, n).astype(np.float64) @ b.reshape(n, n).astype(np.float64)
    got = np.load(path)
    if got.shape != (n, n):
        print("FAIL shape %s, want %s" % (got.shape, (n, n)))
        return 1
    d = float(np.max(np.abs(got - want.astype(np.float64))))
    e = float(np.max(np.abs(got - exact)))
    ne = float(np.max(np.abs(want.astype(np.float64) - exact)))
    print("N %d max|fides - numpy float32| %.3g  max|fides - float64 matmul| %.3g  (numpy float32's own: %.3g)" % (n, d, e, ne))
    if d <= tol:
        print("OK within %g" % tol)
        return 0
    print("FAIL above %g" % tol)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))

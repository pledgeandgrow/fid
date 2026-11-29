#!/usr/bin/env python3
"""The kernels of tests/ml/bench/bench_kernels.fd in NumPy and PyTorch
(aiml-roadmap AI13), for docs/perf/ml-<date>.md.

    python tests/ml/bench/bench_numpy.py [--limit S] [--max N] [--threads T]

Same kernels, sizes, flop and byte counts and output format as the Fides
program (BENCH <kernel> <n> <seconds> <gflops> <gbs> <check> <what>), the
kernel names prefixed with "numpy." or "torch.". --threads 1 limits
OpenBLAS / OpenMP / PyTorch to one thread (set before NumPy is imported);
the default is the libraries' own (all cores).
"""

import argparse
import os
import sys
import time

ap = argparse.ArgumentParser()
ap.add_argument("--limit", type=float, default=2.0)
ap.add_argument("--max", type=int, default=4096)
ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--only", default="")
args = ap.parse_args()
if args.threads > 0:
    for v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[v] = str(args.threads)

import numpy as np  # noqa: E402

try:
    import torch  # noqa: E402
    import torch.nn.functional as TF  # noqa: E402
    if args.threads > 0:
        torch.set_num_threads(args.threads)
except ImportError:  # pragma: no cover
    torch = None


def flops_of(k, n):
    f = float(n)
    if "matmul" in k:
        return 2 * f ** 3
    if k.endswith("attention"):
        return 4 * f * f * 64
    if k.endswith("conv2d"):
        return 2 * 8 * 8 * 9 * f * f
    if k.endswith("softmax"):
        return 4 * f * f
    if k.endswith("layer_norm"):
        return 7 * f * f
    return 4 * f * f


def bytes_of(k, n):
    f = float(n)
    if k.endswith("matmul_f32"):
        return 12 * f * f
    if k.endswith("qmatmul_q8"):
        return 2 * f * f + 8 * f * f
    if "matmul" in k:
        return 24 * f * f
    if k.endswith("attention"):
        return 32 * f * 64
    if k.endswith("conv2d"):
        return 2 * 8 * 8 * f * f + 8 * 8 * 9 * 8
    return 16 * f * f


def growth(k):
    return 8.0 if "matmul" in k else 4.0


def softmax_np(x):
    m = x.max(axis=1, keepdims=True)
    e = np.exp(x - m)
    return e / e.sum(axis=1, keepdims=True)


def make(k, n):
    """A function running kernel k at size n once, and a check of its result."""
    lib, name = k.split(".", 1)
    rng = np.random.default_rng(13)
    if name in ("matmul_f64", "matmul_f32"):
        dt = np.float64 if name.endswith("64") else np.float32
        a = np.full((n, n), 0.5, dt)
        b = np.full((n, n), 2.0, dt)
        if lib == "numpy":
            return (lambda: a @ b), (lambda r: float(r[-1, -1]) == n)
        ta, tb = torch.from_numpy(a), torch.from_numpy(b)
        return (lambda: ta @ tb), (lambda r: float(r[-1, -1]) == n)
    if name == "qmatmul_q8":
        a = np.ones((n, n), np.int8)
        b = np.ones((n, n), np.int8)
        if lib == "numpy":
            a32, b32 = a.astype(np.int32), b.astype(np.int32)
            return (lambda: a32 @ b32), (lambda r: int(r[-1, -1]) == n)
        ta, tb = torch.from_numpy(a), torch.from_numpy(b)
        return (lambda: torch._int_mm(ta, tb)), (lambda r: int(r[-1, -1]) == n)
    if name == "attention":
        d = 64
        q = rng.standard_normal((n, d)) * 0.1
        kk = rng.standard_normal((n, d)) * 0.1
        v = np.full((n, d), 1.5)
        if lib == "numpy":
            return (lambda: softmax_np(q @ kk.T / 8.0) @ v), (lambda r: abs(float(r[-1, -1]) - 1.5) < 1e-6)
        tq, tk, tv = (torch.from_numpy(x) for x in (q, kk, v))
        return (lambda: TF.scaled_dot_product_attention(tq[None], tk[None], tv[None])), \
            (lambda r: abs(float(r[0, -1, -1]) - 1.5) < 1e-6)
    if name == "conv2d":
        x = np.ones((1, 8, n, n))
        w = np.full((8, 8, 3, 3), 0.25)
        if lib == "numpy":
            def conv():
                xp = np.pad(x[0], ((0, 0), (1, 1), (1, 1)))
                y = np.zeros((8, n, n))
                for ky in range(3):
                    for kx in range(3):
                        y += np.einsum("oc,chw->ohw", w[:, :, ky, kx], xp[:, ky:ky + n, kx:kx + n], optimize=True)
                return y
            return conv, (lambda r: float(r[0, 1, 1]) == 18.0)
        tx, tw = torch.from_numpy(x), torch.from_numpy(w)
        return (lambda: TF.conv2d(tx, tw, padding=1)), (lambda r: float(r[0, 0, 1, 1]) == 18.0)
    x = (rng.standard_normal((n, n)))
    if name == "softmax":
        if lib == "numpy":
            return (lambda: softmax_np(x)), (lambda r: abs(float(r[0].sum()) - 1) < 1e-9)
        tx = torch.from_numpy(x)
        return (lambda: torch.softmax(tx, 1)), (lambda r: abs(float(r[0].sum()) - 1) < 1e-9)
    if name == "layer_norm":
        if lib == "numpy":
            def ln():
                m = x.mean(axis=1, keepdims=True)
                v = x.var(axis=1, keepdims=True)
                return (x - m) / np.sqrt(v + 1e-5)
            return ln, (lambda r: abs(float(r[0].sum())) < 1e-6)
        tx = torch.from_numpy(x)
        return (lambda: TF.layer_norm(tx, (n,))), (lambda r: abs(float(r[0].sum())) < 1e-6)
    if name == "rms_norm":
        x2 = np.full((n, n), 2.0)
        if lib == "numpy":
            return (lambda: x2 / np.sqrt((x2 * x2).mean(axis=1, keepdims=True))), (lambda r: float(r[-1, -1]) == 1.0)
        tx = torch.from_numpy(x2)
        if hasattr(TF, "rms_norm"):
            return (lambda: TF.rms_norm(tx, (n,))), (lambda r: abs(float(r[-1, -1]) - 1.0) < 1e-12)
        return (lambda: tx * torch.rsqrt((tx * tx).mean(1, keepdim=True))), (lambda r: float(r[-1, -1]) == 1.0)
    raise ValueError(k)


WHAT = {
    "numpy.matmul_f64": "numpy @ (OpenBLAS dgemm)",
    "numpy.matmul_f32": "numpy @ (OpenBLAS sgemm)",
    "numpy.qmatmul_q8": "numpy int32 @ of int8 data (no BLAS)",
    "numpy.attention": "numpy softmax(q k^T/8) v, d=64",
    "numpy.conv2d": "numpy einsum per tap, 8->8 ch, 3x3",
    "numpy.softmax": "numpy rows",
    "numpy.layer_norm": "numpy rows",
    "numpy.rms_norm": "numpy rows",
    "torch.matmul_f64": "torch @",
    "torch.matmul_f32": "torch @",
    "torch.qmatmul_q8": "torch._int_mm int8 -> int32",
    "torch.attention": "torch scaled_dot_product_attention, d=64",
    "torch.conv2d": "torch conv2d, 8->8 ch, 3x3",
    "torch.softmax": "torch.softmax rows",
    "torch.layer_norm": "torch layer_norm rows",
    "torch.rms_norm": "torch rms_norm rows",
}


def main():
    kernels = ["matmul_f64", "matmul_f32", "qmatmul_q8", "attention", "conv2d", "softmax", "layer_norm", "rms_norm"]
    libs = ["numpy"] + (["torch"] if torch is not None else [])
    only = set(x for x in args.only.split(",") if x)
    print("# numpy %s%s, threads %s" % (np.__version__, ", torch %s" % torch.__version__ if torch else "",
                                         args.threads or "default"))
    for lib in libs:
        for name in kernels:
            k = lib + "." + name
            if only and name not in only and k not in only:
                continue
            prev = 0.0
            n = 64
            while n <= args.max:
                if prev > 0 and prev * growth(k) > args.limit:
                    print("SKIP  %s %d predicted %.1f s > limit %.1f s" % (k, n, prev * growth(k), args.limit))
                    prev *= growth(k)
                    n *= 2
                    continue
                try:
                    fn, check = make(k, n)
                    r = fn()
                    ok = check(r)
                except Exception as e:  # noqa: BLE001
                    print("SKIP  %s %d %s: %s" % (k, n, type(e).__name__, str(e).splitlines()[0][:80]))
                    break
                reps = 1
                while True:
                    t0 = time.perf_counter()
                    for _ in range(reps):
                        fn()
                    t = time.perf_counter() - t0
                    if t >= 0.05 or reps >= 1000000:
                        break
                    reps *= 10 if t < 0.005 else 2
                best = t / reps
                spent = t
                tries = 1
                while tries < 3 and spent < 0.3:
                    t0 = time.perf_counter()
                    for _ in range(reps):
                        fn()
                    t = time.perf_counter() - t0
                    best = min(best, t / reps)
                    spent += t
                    tries += 1
                print("BENCH %s %d %.6f %.3f %.3f %s %s" % (k, n, best, flops_of(k, n) / best / 1e9,
                                                           bytes_of(k, n) / best / 1e9, "ok" if ok else "BAD", WHAT[k]))
                sys.stdout.flush()
                prev = best
                n *= 2


if __name__ == "__main__":
    main()

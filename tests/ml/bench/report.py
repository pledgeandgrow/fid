#!/usr/bin/env python3
"""Markdown tables of a scoreboard run (aiml-roadmap AI13), for
docs/perf/ml-<date>.md.

    python tests/ml/bench/report.py RESULTS_DIR

Reads what tests/ml/bench.sh kept in RESULTS_DIR (emit.txt, ccompile.txt,
numpy-t0.txt for NumPy/PyTorch on all threads, numpy-t1.txt on one) and
prints, per kernel, one row per size: Fides on emit and on ccompile, and
NumPy and PyTorch on 1 thread and on all threads, in GFLOP/s (GB/s for
softmax, layer norm and RMS norm, whose work is memory). "-" is a size not
run (over the time limit, see the SKIP lines) or a kernel the library has
no counterpart of.
"""

import os
import sys

# Fides kernel -> (its NumPy/PyTorch name, unit column: 5 GFLOP/s, 6 GB/s)
KERNELS = [
    ("matmul_f64", "matmul_f64", 5),
    ("matmul_f64_fd", "matmul_f64", 5),
    ("matmul_f32_fd", "matmul_f32", 5),
    ("qmatmul_q8", "qmatmul_q8", 5),
    ("attention", "attention", 5),
    ("conv2d_fd", "conv2d", 5),
    ("softmax", "softmax", 6),
    ("layer_norm_fd", "layer_norm", 6),
    ("rms_norm", "rms_norm", 6),
]


def load(path):
    out = {}
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        for line in f:
            p = line.split()
            if len(p) >= 7 and p[0] == "BENCH":
                out[(p[1], int(p[2]))] = (float(p[4]), float(p[5]), p[6])
    return out


def cell(d, key, col):
    v = d.get(key)
    if v is None:
        return "-"
    x = v[col - 5]
    s = "%.3f" % x if x < 10 else "%.1f" % x
    return s if v[2] == "ok" else s + " (BAD)"


def main():
    rd = sys.argv[1]
    emit = load(os.path.join(rd, "emit.txt"))
    cc = load(os.path.join(rd, "ccompile.txt"))
    t0 = load(os.path.join(rd, "numpy-t0.txt"))
    t1 = load(os.path.join(rd, "numpy-t1.txt"))
    for k, ref, col in KERNELS:
        unit = "GFLOP/s" if col == 5 else "GB/s"
        print("### %s (%s)\n" % (k, unit))
        print("| n | Fides emit | Fides ccompile | NumPy 1 thread | NumPy all | PyTorch 1 thread | PyTorch all |")
        print("|---:|---:|---:|---:|---:|---:|---:|")
        sizes = sorted(set(n for (kk, n) in list(emit) + list(cc) if kk == k) |
                       set(n for (kk, n) in list(t0) + list(t1) if kk in ("numpy." + ref, "torch." + ref)))
        for n in sizes:
            print("| %d | %s | %s | %s | %s | %s | %s |" % (
                n, cell(emit, (k, n), col), cell(cc, (k, n), col),
                cell(t1, ("numpy." + ref, n), col), cell(t0, ("numpy." + ref, n), col),
                cell(t1, ("torch." + ref, n), col), cell(t0, ("torch." + ref, n), col)))
        print()


if __name__ == "__main__":
    main()

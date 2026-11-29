#!/usr/bin/env python3
"""Python reference of stdlib/anomaly.fd (aiml-roadmap AI99).

Reads the pinned dataset tests/ml/data/plant_stream.txt (written by
tests/ml/anomaly_record.fd; its sha256 is checked), builds the features of
each sample from the raw integers the frames carry, grows the isolation
forest exactly as stdlib/anomaly.fd does (the same xorshift64* stream, the
same order of draws, the same f64 operations), and writes
tests/ml/oracle/anomaly.json: the parameters, the threshold, the ratio of
every test sample, the flags and the F1 of the detection on the test part.
The forest is grown on the whole stream without its labels (an isolation
forest is unsupervised: grown on clean data only, a fault outside the
training range ends in the same edge leaf as the most extreme normal
samples and is not isolated); the threshold comes from the first N_TRAIN
samples, known normal.

The ratio is E[h(x)] / c(psi) with c(n) = 2 H(n-1) - 2 (n-1)/n, H summed
from 1 up; a sample alarms when its ratio is below the threshold, the
ratio at index floor(q * n) of the training ratios sorted ascending.
Deterministic.
"""

import hashlib
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
DATA = os.path.join(ROOT, "tests", "ml", "data", "plant_stream.txt")
M64 = (1 << 64) - 1

N_TREES = 100
PSI = 256
MAX_DEPTH = 8
SEED = 2024
Q = 0.005
N_TRAIN = 600


def hx(x):
    return struct.pack(">d", float(x)).hex()


class Rng:
    def __init__(self, seed):
        self.s = seed & M64 or 88172645463325252

    def next(self):
        x = self.s
        x ^= x >> 12
        x ^= (x << 25) & M64
        x ^= x >> 27
        self.s = x
        return (x * 2685821657736338717) & M64

    def below(self, m):
        return (self.next() >> 11) % m

    def unit(self):
        return float(self.next() >> 11) * 0.00000000000000011102230246251565


def f32_of_bits(b):
    return struct.unpack("<f", struct.pack("<I", b & 0xFFFFFFFF))[0]


def values(row):
    vb, temp, press, flow, vib = row
    return [f32_of_bits(vb), temp / 10.0, press / 100.0, float(flow), vib / 1000.0]


def features(rows):
    return [values(r) for r in rows]


def c_of(n):
    if n < 2:
        return 0.0
    h = 0.0
    for i in range(1, n):
        h = h + 1.0 / float(i)
    return 2.0 * h - 2.0 * float(n - 1) / float(n)


class Forest:
    def __init__(self):
        self.feat, self.split, self.left, self.right, self.size, self.root = [], [], [], [], [], []


def leaf(f, size):
    f.feat.append(-1)
    f.split.append(0.0)
    f.left.append(-1)
    f.right.append(-1)
    f.size.append(size)
    return len(f.feat) - 1


def grow(f, r, x, pts, depth, dim):
    if depth >= MAX_DEPTH or len(pts) <= 1:
        return leaf(f, len(pts))
    q = r.below(dim)
    lo = hi = x[pts[0]][q]
    for p in pts[1:]:
        v = x[p][q]
        if v < lo:
            lo = v
        if v > hi:
            hi = v
    if lo == hi:
        return leaf(f, len(pts))
    s = lo + r.unit() * (hi - lo)
    lp = [p for p in pts if x[p][q] < s]
    rp = [p for p in pts if not (x[p][q] < s)]
    nid = len(f.feat)
    f.feat.append(q)
    f.split.append(s)
    f.left.append(-1)
    f.right.append(-1)
    f.size.append(len(pts))
    l = grow(f, r, x, lp, depth + 1, dim)
    rr = grow(f, r, x, rp, depth + 1, dim)
    f.left[nid] = l
    f.right[nid] = rr
    return nid


def fit(x):
    n, dim = len(x), len(x[0])
    f = Forest()
    f.c = [c_of(k) for k in range(PSI + 1)]
    r = Rng(SEED)
    for _ in range(N_TREES):
        idx = list(range(n))
        for i in range(PSI):
            j = i + r.below(n - i)
            idx[i], idx[j] = idx[j], idx[i]
        f.root.append(grow(f, r, x, idx[:PSI], 0, dim))
    return f


def ratio(f, v):
    total = 0.0
    for t in range(N_TREES):
        node, depth = f.root[t], 0
        while f.feat[node] >= 0:
            node = f.left[node] if v[f.feat[node]] < f.split[node] else f.right[node]
            depth += 1
        total = total + (float(depth) + f.c[f.size[node]])
    return (total / float(N_TREES)) / f.c[PSI]


def main():
    raw = open(DATA, "rb").read()
    sha = hashlib.sha256(raw).hexdigest()
    rows, labels = [], []
    for line in raw.decode().splitlines():
        if not line or line.startswith("#"):
            continue
        p = line.split()
        labels.append(int(p[1]))
        rows.append([int(v) for v in p[2:7]])
    x = features(rows)
    # grown on the whole recorded stream (unsupervised: no label is read),
    # the threshold from its first N_TRAIN samples (the commissioning
    # period, known normal)
    train = x[:N_TRAIN]
    f = fit(x)
    tr = sorted(ratio(f, v) for v in train)
    k = int(Q * N_TRAIN)
    thr = tr[min(k, N_TRAIN - 1)]
    test = x[N_TRAIN:]
    lab = labels[N_TRAIN:]
    rs = [ratio(f, v) for v in test]
    flags = [1 if r < thr else 0 for r in rs]
    tp = sum(1 for a, b in zip(flags, lab) if a and b)
    fp = sum(1 for a, b in zip(flags, lab) if a and not b)
    fn = sum(1 for a, b in zip(flags, lab) if b and not a)
    f1 = (2.0 * tp) / float(2 * tp + fp + fn) if tp + fp + fn else 0.0
    doc = {
        "name": "anomaly",
        "function": "anomaly::iforest_fit, iforest_ratio, iforest_threshold, anomaly_alarm, plant_decode, plant_features",
        "reference": "this generator: the same isolation forest in Python floats (IEEE binary64), step by step",
        "generator": "tests/ml/oracle/gen_anomaly.py",
        "dataset": "tests/ml/data/plant_stream.txt",
        "dataset_sha256": sha,
        "params": {"n_trees": N_TREES, "psi": PSI, "max_depth": MAX_DEPTH, "seed": SEED, "q": hx(Q), "n_train": N_TRAIN},
        "nodes": len(f.feat),
        "threshold": hx(thr),
        "tp": tp, "fp": fp, "fn": fn,
        "f1": hx(f1),
        "flags": "".join(str(v) for v in flags),
        "ratios": [hx(v) for v in rs],
        "cases": [{"id": "f1", "want": hx(f1)}],
    }
    with open(os.path.join(HERE, "anomaly.json"), "w", newline="\n") as fo:
        json.dump(doc, fo, indent=1)
        fo.write("\n")
    print("anomaly.json: %d samples (%d test, %d anomalous), %d nodes, threshold %.6f, TP %d FP %d FN %d, F1 %.4f"
          % (len(x), len(test), sum(lab), len(f.feat), thr, tp, fp, fn, f1))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Fixtures and oracle for stdlib/train.fd and stdlib/idx.fd (aiml-roadmap AI86).

Writes, from the repository root:

  tests/ml/data/idx/<name>.idx   small IDX files of every element type
      (u8, i8, i16, i32, f32, f64; 1 to 3 dimensions; the MNIST layout of
      images and labels) and broken ones (bad magic, unknown type, too many
      dimensions, truncated data, bytes after the data)
  tests/ml/oracle/train.json     cases:
      idx/<name>        the shape and the values (f64 hex), or the refusal
      ce/<k>            softmax cross-entropy of a batch of logits (rows of
                        10, logits up to +-50): the mean loss and the
                        gradient d loss / d logits from torch.autograd
                        (float64), for train.fd's softmax_ce_grad and
                        cross_entropy_sum
      correct/<k>       how many rows have their largest logit at the target
                        (torch.argmax, first maximum on a tie)
      lr/<schedule>     the learning rate at each step of train_lr_at for
                        the cosine, warm-up cosine and step schedules
                        (the formulas of train.fd, computed in Python)
      shuffle           the first 20 indices of shuffled_order(1000, 7, 3):
                        nn_init's SplitMix64 stream and Fisher-Yates
                        replicated here

Deterministic (fixed seeds). Needs numpy and torch.

    python tests/ml/oracle/gen_train.py
"""

import json
import math
import os
import struct

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
DATA = "tests/ml/data/idx"
GEN = "tests/ml/oracle/gen_train.py"
M64 = (1 << 64) - 1


def h(x):
    return struct.pack(">d", float(x)).hex()


def idx_bytes(code, arr):
    fmt = {8: ">u1", 9: ">i1", 11: ">i2", 12: ">i4", 13: ">f4", 14: ">f8"}[code]
    a = np.asarray(arr).astype(fmt)
    head = bytes([0, 0, code, a.ndim]) + b"".join(struct.pack(">I", d) for d in a.shape)
    return head + a.tobytes()


def write(name, b):
    with open(os.path.join(ROOT, DATA, name), "wb") as f:
        f.write(b)


# nn_init.fd's stream (splitmix64_mix, stream_key, stream_draw)
G = 0x9E3779B97F4A7C15


def mix(z):
    z &= M64
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & M64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & M64
    return z ^ (z >> 31)


def stream_key(seed, pid):
    a = mix(seed + G)
    b = mix(pid * (-3335678366873096957 & M64) + G)
    return mix(a ^ b)


def stream_draw(key, i, j):
    ek = mix(key + (i + 1) * G)
    return mix(ek + (j + 1) * G)


def main():
    os.makedirs(os.path.join(ROOT, DATA), exist_ok=True)
    rng = np.random.RandomState(86)
    cases = []
    good = {
        "u8_images.idx": (8, rng.randint(0, 256, size=(3, 4, 5))),
        "u8_labels.idx": (8, np.array([7, 2, 1, 0, 4, 1, 4, 9, 5, 9])),
        "i8.idx": (9, np.array([-128, -1, 0, 127])),
        "i16.idx": (11, np.array([[-32768, 5], [7, 32767]])),
        "i32.idx": (12, np.array([-2147483648, 0, 2147483647])),
        "f32.idx": (13, np.array([1.5, -0.1, 3.4e38, 1e-45], dtype=np.float32)),
        "f64.idx": (14, np.array([[0.1, -2.5e-300], [1e308, -0.0]])),
    }
    for name, (code, arr) in good.items():
        write(name, idx_bytes(code, arr))
        a = np.asarray(arr)
        vals = a.astype(np.float32).astype(np.float64) if code == 13 else a.astype(np.float64)
        cases.append({"id": "idx/" + name, "file": DATA + "/" + name, "dtype": code,
                      "shape": list(a.shape), "data": [h(x) for x in vals.reshape(-1)]})
    base = idx_bytes(12, np.array([1, 2, 3]))
    bad = {
        "bad_magic.idx": (b"\x01" + base[1:], "bad magic"),
        "bad_type.idx": (base[:2] + b"\x0a" + base[3:], "unknown element type"),
        "bad_ndim.idx": (base[:3] + b"\x09" + base[4:], "bad number of dimensions"),
        "truncated.idx": (base[:-2], "truncated"),
        "trailing.idx": (base + b"\x00", "after the last element"),
        "short_header.idx": (base[:6], "too small for its"),
    }
    for name, (b, why) in bad.items():
        write(name, b)
        cases.append({"id": "idx/" + name, "file": DATA + "/" + name, "refused": why})

    torch.manual_seed(86)
    for k in range(6):
        n = [1, 3, 8, 16, 5, 2][k]
        scale = [1.0, 5.0, 0.1, 20.0, 50.0, 1e-3][k]
        x = (torch.randn(n, 10, dtype=torch.float64) * scale).requires_grad_(True)
        y = torch.randint(0, 10, (n,))
        loss = torch.nn.functional.cross_entropy(x, y)
        loss.backward()
        cases.append({"id": "ce/%d" % k, "n": n, "logits": [h(v) for v in x.detach().reshape(-1).tolist()],
                      "targets": y.tolist(), "loss": h(loss.item()),
                      "sum": h(torch.nn.functional.cross_entropy(x.detach(), y, reduction="sum").item()),
                      "grad": [h(v) for v in x.grad.reshape(-1).tolist()],
                      "correct": int((x.detach().argmax(dim=1) == y).sum().item())})

    # the schedules of train.fd (train_lr_at), lr 0.1, 20 steps, 5 per epoch
    total, spe, lr = 20, 5, 0.1
    cos = [0.0 + (lr - 0.0) * 0.5 * (1 + math.cos(math.pi * s / (total - 1))) for s in range(total)]
    w = 4
    floor = lr * 0.1
    wc = []
    for s in range(total):
        if s < w:
            wc.append(lr * (s + 1) / w)
        else:
            t = (s - w) / (total - w - 1)
            wc.append(floor + (lr - floor) * 0.5 * (1 + math.cos(math.pi * t)))
    st = [lr * 0.5 ** ((s // spe) // 2) for s in range(total)]
    cases.append({"id": "lr/cosine", "lr": [h(v) for v in cos]})
    cases.append({"id": "lr/warmup_cosine", "lr": [h(v) for v in wc]})
    cases.append({"id": "lr/step", "lr": [h(v) for v in st]})

    # shuffled_order(1000, 7, 3): key = stream_key(7, 1000003)
    key = stream_key(7, 1000000 + 3)

    def draw(i, j):
        return stream_draw(key, i, j)

    order = list(range(1000))
    for i in range(999, 0, -1):
        wv = draw(i, 0)
        j = ((wv >> 1) & 0x3FFFFFFFFFFFFFFF) % (i + 1)
        order[i], order[j] = order[j], order[i]
    cases.append({"id": "shuffle", "first": order[:20], "sum": sum(order)})

    doc = {"name": "train", "function": "train::softmax_ce_grad, train_lr_at, shuffled_order; idx::idx_load",
           "reference": "torch %s cross_entropy (float64) and autograd; Python replicas" % torch.__version__,
           "generator": GEN,
           "tolerance": {"kind": "close", "rel": h(1e-12), "abs": h(1e-15), "note": "rel 1e-12, abs 1e-15"},
           "cases": cases}
    with open(os.path.join(HERE, "train.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    print("wrote %d cases" % len(cases))


if __name__ == "__main__":
    main()

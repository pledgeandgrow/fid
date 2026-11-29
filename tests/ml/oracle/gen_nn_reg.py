"""Oracles for stdlib/nn_reg.fd (aiml-roadmap AI75).

nn_reg_dropout.json  dropout configurations; the first 64 mask values of
                     each, from the Python replica of nn_init.fd's stream
                     (gen_nn_init.py), bit for bit.
nn_reg_smooth.json   cross entropy with label smoothing:
                     torch.nn.functional.cross_entropy(label_smoothing=eps)
                     in float64 and its gradient (autograd); the generator
                     asserts torch equals the formula -sum_j q_j log p_j,
                     q = (1 - eps) one_hot + eps / K, computed with mpmath.
nn_reg_penalty.json  L1 (lambda * |w|.sum()) and L2 (lambda / 2 * (w*w).sum())
                     penalties in torch float64 and their gradients.
nn_reg_early.json    early stopping on fixed metric sequences, against the
                     reference rule written here (the one of Keras and
                     PyTorch Lightning's EarlyStopping: an epoch improves
                     when it beats the best by more than min_delta; stop
                     when `patience` epochs in a row did not).
"""
import importlib.util
import json
import math
import os
import struct
import sys

import mpmath
import numpy as np
import torch

torch.set_default_dtype(torch.float64)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True  # no __pycache__ in the tree
spec = importlib.util.spec_from_file_location("gen_nn_init_replica", os.path.join(HERE, "gen_nn_init.py"))
ni = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ni)


def hx(x):
    return struct.pack(">d", float(x)).hex()


def write(name, doc):
    with open(os.path.join(HERE, name + ".json"), "w", newline="\n") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")


# ── dropout ──
def dropout_cases():
    cases = []
    for cid, p, seed, layer in [("p0.5", 0.5, 1, 0), ("p0.1", 0.1, 1, 1), ("p0.9", 0.9, 2, 0),
                                ("p0.3", 0.3, 7, 12), ("p0", 0.0, 3, 0), ("p1", 1.0, 3, 1)]:
        key = ni.stream_key(seed, layer)
        scale = 0.0 if p >= 1.0 else 1.0 / (1.0 - p)
        mask = [scale if ni.unit(ni.draw(key, i, 0)) >= p else 0.0 for i in range(64)]
        cases.append({"id": "dropout/" + cid, "p": hx(p), "seed": seed, "layer": layer, "n": 1000000,
                      "first_mask": [hx(m) for m in mask]})
    write("nn_reg_dropout", {
        "name": "nn_reg_dropout",
        "function": "nn_reg::dropout_mask, dropout_forward, dropout_backward",
        "reference": "inverted dropout (torch.nn.Dropout's rule: keep with probability 1 - p, scale 1/(1-p)); "
                     "masks from the Python replica of nn_init.fd's stream (gen_nn_init.py)",
        "generator": "tests/ml/oracle/gen_nn_reg.py",
        "tolerance": {"kind": "exact"},
        "cases": cases,
    })


# ── label smoothing ──
def smooth_cases():
    rng = np.random.default_rng(75)
    cases = []
    for cid, batch, k, eps, scale in [("b1_k2_e0.1", 1, 2, 0.1, 1.0), ("b4_k5_e0.1", 4, 5, 0.1, 2.0),
                                      ("b8_k10_e0.2", 8, 10, 0.2, 3.0), ("b3_k7_e0", 3, 7, 0.0, 1.0),
                                      ("b5_k3_e0.5", 5, 3, 0.5, 5.0), ("b16_k100_e0.05", 16, 100, 0.05, 4.0),
                                      ("b2_k4_e1", 2, 4, 1.0, 1.0), ("b6_k6_large", 6, 6, 0.15, 40.0)]:
        logits = rng.standard_normal((batch, k)) * scale
        targets = rng.integers(0, k, batch)
        z = torch.tensor(logits, requires_grad=True)
        loss = torch.nn.functional.cross_entropy(z, torch.tensor(targets), label_smoothing=eps)
        loss.backward()
        # the formula, exactly enough
        mpmath.mp.dps = 50
        tot = mpmath.mpf(0)
        for b in range(batch):
            row = [mpmath.mpf(float(v)) for v in logits[b]]
            lse = mpmath.log(mpmath.fsum(mpmath.exp(v) for v in row))
            for j in range(k):
                q = (1 - mpmath.mpf(eps)) * (1 if j == targets[b] else 0) + mpmath.mpf(eps) / k
                tot += -q * (row[j] - lse)
        exact = float(tot / batch)
        assert abs(loss.item() - exact) <= 1e-13 * max(1.0, abs(exact)), (cid, loss.item(), exact)
        cases.append({"id": "smooth/" + cid, "batch": batch, "k": k, "eps": hx(eps),
                      "logits": [hx(v) for v in logits.reshape(-1)], "targets": [int(t) for t in targets],
                      "loss": hx(exact), "torch_loss": hx(loss.item()),
                      "grad": [hx(v) for v in z.grad.reshape(-1).tolist()]})
    write("nn_reg_smooth", {
        "name": "nn_reg_smooth",
        "function": "nn_reg::cross_entropy_smooth, cross_entropy_smooth_grad, smooth_labels",
        "reference": "loss: the formula -mean_b sum_j q_j log softmax_j with mpmath (50 digits), asserted equal "
                     "to torch %s F.cross_entropy(label_smoothing=eps) float64 within 1e-13; grad: torch autograd"
                     % torch.__version__,
        "generator": "tests/ml/oracle/gen_nn_reg.py",
        "tolerance": {"kind": "close", "rel": hx(1e-12), "abs": hx(1e-15), "note": "rel 1e-12, abs 1e-15"},
        "cases": cases,
    })


# ── L1 / L2 ──
def penalty_cases():
    rng = np.random.default_rng(175)
    cases = []
    for cid, n, lam in [("n5_l0.1", 5, 0.1), ("n100_l0.01", 100, 0.01), ("n37_l2", 37, 2.0), ("n8_l0", 8, 0.0)]:
        w = rng.standard_normal(n)
        if n == 8:
            w[3] = 0.0
        for kind in ("l1", "l2"):
            t = torch.tensor(w, requires_grad=True)
            pen = lam * t.abs().sum() if kind == "l1" else 0.5 * lam * (t * t).sum()
            pen.backward()
            cases.append({"id": "%s/%s" % (kind, cid), "kind": kind, "lambda": hx(lam),
                          "w": [hx(v) for v in w], "value": hx(pen.item()),
                          "grad": [hx(v) for v in t.grad.tolist()]})
    write("nn_reg_penalty", {
        "name": "nn_reg_penalty",
        "function": "nn_reg::l1_penalty, l1_penalty_grad, l2_penalty, l2_penalty_grad",
        "reference": "torch %s float64: lambda * w.abs().sum(), 0.5 * lambda * (w * w).sum(), autograd "
                     "(torch's sign: the L1 gradient at 0 is 0)" % torch.__version__,
        "generator": "tests/ml/oracle/gen_nn_reg.py",
        "tolerance": {"kind": "close", "rel": hx(1e-12), "abs": hx(0.0), "note": "rel 1e-12 (sum order)"},
        "cases": cases,
    })


# ── early stopping ──
def early_reference(metrics, patience, min_delta, mode_max):
    best = -math.inf if mode_max else math.inf
    best_epoch, wait, stop_epoch = 0, 0, 0
    for e, m in enumerate(metrics, start=1):
        better = (m > best + min_delta) if mode_max else (m < best - min_delta)
        if better:
            best, best_epoch, wait = m, e, 0
        else:
            wait += 1
        if wait >= patience and stop_epoch == 0:
            stop_epoch = e
            break
    return stop_epoch, best_epoch, best


def early_cases():
    cases = []
    seqs = {
        "decrease_then_flat": [1.0 / (1 + 0.3 * k) if k < 12 else 0.2 + 0.001 * math.sin(k) for k in range(40)],
        "noisy_min": [0.5 + 0.4 * math.exp(-k / 6.0) + 0.03 * math.sin(7 * k) for k in range(60)],
        "rising_max": [0.9 * (1 - math.exp(-k / 5.0)) + 0.01 * math.cos(3 * k) for k in range(50)],
        "never_improves": [1.0] * 10,
        "always_improves": [1.0 - 0.01 * k for k in range(30)],
    }
    for cid, seq, pat, md, mx in [("decrease_then_flat/p3", "decrease_then_flat", 3, 0.0, False),
                                  ("decrease_then_flat/p5_d0.01", "decrease_then_flat", 5, 0.01, False),
                                  ("noisy_min/p4", "noisy_min", 4, 0.0, False),
                                  ("noisy_min/p2_d0.005", "noisy_min", 2, 0.005, False),
                                  ("rising_max/p3", "rising_max", 3, 0.0, True),
                                  ("rising_max/p6_d0.002", "rising_max", 6, 0.002, True),
                                  ("never_improves/p3", "never_improves", 3, 0.0, False),
                                  ("always_improves/p2", "always_improves", 2, 0.0, False)]:
        metrics = seqs[seq]
        stop, best_epoch, best = early_reference(metrics, pat, md, mx)
        cases.append({"id": "early/" + cid, "patience": pat, "min_delta": hx(md), "mode_max": int(mx),
                      "metrics": [hx(m) for m in metrics], "stop_epoch": stop, "best_epoch": best_epoch,
                      "best": hx(best)})
    write("nn_reg_early", {
        "name": "nn_reg_early",
        "function": "nn_reg::early_stopping_step",
        "reference": "the early-stopping rule of Keras / PyTorch Lightning EarlyStopping, written in the generator",
        "generator": "tests/ml/oracle/gen_nn_reg.py",
        "tolerance": {"kind": "exact"},
        "cases": cases,
    })


dropout_cases()
smooth_cases()
penalty_cases()
early_cases()

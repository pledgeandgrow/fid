"""Oracle for the paged KV cache of stdlib/kv_cache.fd (aiml-roadmap AI38):
tests/ml/oracle/kv_cache_paged.json.

A toy decoder (no norm, no MLP): an embedding E [V, dm]; per layer
q = Wq x, k = Wk x, v = Wv x (y_i = sum_j W[i][j] x_j), multi-head causal
attention (heads H of dim D, dm = H * D, scores q . k / sqrt(D)), an
optional sliding window (a query at t sees t - W + 1 .. t), x = x + Wo a;
logits = Wout x of the last position; greedy decoding (the first largest).
NumPy float64 computes the logits of every step of a prompt plus n decode
steps, with and without a window; the Fides test checks its cached and
uncached runs against these (close: NumPy sums in its own order) and
against each other (the same bits).
"""
import json
import math
import os
import struct

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(38)


def hx(x):
    return struct.pack(">d", float(x)).hex()


def hv(a):
    return [hx(x) for x in np.asarray(a, dtype=np.float64).reshape(-1)]


V, L, H, D = 10, 2, 2, 4
DM = H * D


def forward(E, W, Wout, tokens, window):
    """The logits of the last position, everything recomputed."""
    x = np.array([E[t] for t in tokens], dtype=np.float64)
    n = len(tokens)
    for l in range(L):
        Wq, Wk, Wv, Wo = W[l]
        q = x @ Wq.T
        k = x @ Wk.T
        v = x @ Wv.T
        a = np.zeros_like(x)
        for t in range(n):
            lo = max(0, t - window + 1) if window > 0 else 0
            for h in range(H):
                sl = slice(h * D, (h + 1) * D)
                sc = (k[lo:t + 1, sl] @ q[t, sl]) / math.sqrt(D)
                e = np.exp(sc - sc.max())
                p = e / e.sum()
                a[t, sl] = p @ v[lo:t + 1, sl]
        x = x + a @ Wo.T
    return Wout @ x[-1]


def gen():
    E = np.round(rng.standard_normal((V, DM)), 3)
    W = [[np.round(rng.standard_normal((DM, DM)) * 0.4, 3) for _ in range(4)] for _ in range(L)]
    Wout = np.round(rng.standard_normal((V, DM)), 3)
    cases = []
    for name, prompt, steps, window, bs in [("full", [3, 1, 4, 1], 5, 0, 2), ("window3", [2, 7, 1, 8, 2], 6, 3, 2),
                                            ("window5_bs4", [5, 9], 8, 5, 4)]:
        toks = list(prompt)
        logits_all = []
        for s in range(steps):
            lg = forward(E, W, Wout, toks, window)
            logits_all.append(lg)
            toks.append(int(np.argmax(lg)))
        cases.append({"id": "kv/" + name, "prompt": prompt, "steps": steps, "window": window, "block_size": bs,
                      "want_tokens": toks, "want_logits": hv(np.array(logits_all))})
    obj = {"name": "kv_cache_paged", "function": "kv_cache::kvp_reserve, kvp_write, kvp_attend, kv_attention",
           "reference": "numpy %s float64: a toy decoder recomputed in full at every step" % np.__version__,
           "generator": "tests/ml/oracle/gen_kv_cache.py",
           "tolerance": {"kind": "close", "rel": hx(1e-12), "abs": hx(1e-12), "note": "rel 1e-12, abs 1e-12 (summation order)"},
           "vocab": V, "layers": L, "heads": H, "head_dim": D,
           "E": hv(E), "W": hv(np.array(W)), "Wout": hv(Wout), "cases": cases}
    path = os.path.join(HERE, "kv_cache_paged.json")
    with open(path, "w", newline="\n") as f:
        json.dump(obj, f, separators=(",", ":"))
        f.write("\n")
    print("wrote", path, os.path.getsize(path), "bytes")


if __name__ == "__main__":
    gen()

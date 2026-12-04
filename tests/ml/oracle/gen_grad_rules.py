"""Oracle of stdlib/grad_rules.fd (aiml-roadmap AI66): outputs and
gradients of the operations in torch float64, gradients by
torch.autograd. Writes tests/ml/oracle/grad_rules.json.

Each case is one operation at one point: `op` (the name
tests/ml/test_grad_rules.fd uses), `p` (the differentiable inputs packed
into one flat vector, in the order of the forward function's arguments),
`g` (the upstream gradient, the output's shape flattened), `y` (the
output, flattened) and `dp` (torch's gradient, packed like p). The shapes,
axes, indices and targets are fixed per operation and are the same as in
test_grad_rules.fd's op_fwd. Deterministic (fixed seed).
"""
import json
import os
import struct

import torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
N_POINTS = 3


def hx(x):
    return struct.pack(">d", float(x)).hex()


def hl(t):
    return [hx(v) for v in t.detach().reshape(-1).tolist()]


def L(*v):
    return torch.tensor(v, dtype=torch.int64)


# name -> (sizes of the packed inputs, low, high, function of the inputs)
def ops():
    def pow_(a, b):
        return torch.pow(a, b)

    def concat(a, b):
        return torch.cat([a.reshape(2, 2, 3), b.reshape(2, 1, 3)], dim=1)

    def slice_(x):
        return x.reshape(4, 5)[1:3, 0:5:2]

    def pad(x):
        # before (1, 0), after (0, 2): F.pad lists the last axis first
        return F.pad(x.reshape(2, 3), (0, 2, 1, 0), value=0.5)

    def gather(x):
        return torch.gather(x.reshape(3, 4), 1, L(0, 3, 2, 2, 1, 0).reshape(3, 2))

    def scatter(x, src):
        return x.reshape(3, 4).scatter(1, L(0, 3, 2, 1, 1, 0).reshape(3, 2), src.reshape(3, 2))

    def scatter_add(x, src):
        return x.reshape(3, 4).scatter_add(1, L(0, 0, 2, 1, 3, 3).reshape(3, 2), src.reshape(3, 2))

    def layer_norm(x, gm, bt):
        return F.layer_norm(x.reshape(3, 4), (4,), gm, bt, 1e-5)

    def batch_norm(x, gm, bt):
        return F.batch_norm(x.reshape(2, 3, 2, 2), None, None, gm, bt, training=True, eps=1e-5)

    def embedding(t):
        return F.embedding(L(4, 0, 4, 2), t.reshape(5, 3))

    def cross_entropy(z):
        return F.cross_entropy(z.reshape(3, 4), L(1, 3, 0)).reshape(1)

    def conv2d(x, w, b):
        return F.conv2d(x.reshape(2, 2, 5, 4), w.reshape(4, 1, 3, 2), b,
                        stride=(2, 1), padding=(1, 1), dilation=(1, 2), groups=2)

    def max_pool(x):
        return F.max_pool2d(x.reshape(1, 2, 5, 5), (2, 3), (2, 1), (1, 1))

    def avg_pool(x):
        return F.avg_pool2d(x.reshape(1, 2, 5, 4), 3, 2, 1, count_include_pad=True)

    def avg_pool_nopad(x):
        return F.avg_pool2d(x.reshape(1, 2, 5, 4), 3, 2, 1, count_include_pad=False)

    return [
        ("exp", [6], -2.0, 2.0, torch.exp),
        ("log", [6], 0.5, 2.0, torch.log),
        ("sqrt", [6], 0.5, 2.0, torch.sqrt),
        ("tanh", [6], -2.0, 2.0, torch.tanh),
        ("gelu", [6], -3.0, 3.0, F.gelu),
        ("silu", [6], -3.0, 3.0, F.silu),
        ("pow", [5, 5], 0.5, 2.0, pow_),
        ("softmax", [24], -2.0, 2.0, lambda x: torch.softmax(x.reshape(2, 3, 4), 1)),
        ("sum", [24], -2.0, 2.0, lambda x: x.reshape(2, 3, 4).sum(1)),
        ("mean", [24], -2.0, 2.0, lambda x: x.reshape(2, 3, 4).mean(2)),
        ("concat", [12, 6], -2.0, 2.0, concat),
        ("slice", [20], -2.0, 2.0, slice_),
        ("pad", [6], -2.0, 2.0, pad),
        ("gather", [12], -2.0, 2.0, gather),
        ("scatter", [12, 6], -2.0, 2.0, scatter),
        ("scatter_add", [12, 6], -2.0, 2.0, scatter_add),
        ("transpose", [24], -2.0, 2.0, lambda x: x.reshape(2, 3, 4).permute(2, 0, 1)),
        ("reshape", [12], -2.0, 2.0, lambda x: x.reshape(2, 6).reshape(3, 4)),
        ("broadcast", [3], -2.0, 2.0, lambda x: x.reshape(3, 1).expand(2, 3, 4)),
        ("layer_norm", [12, 4, 4], -2.0, 2.0, layer_norm),
        ("batch_norm", [24, 3, 3], -2.0, 2.0, batch_norm),
        ("embedding", [15], -2.0, 2.0, embedding),
        ("cross_entropy", [12], -2.0, 2.0, cross_entropy),
        ("conv2d", [80, 24, 4], -2.0, 2.0, conv2d),
        ("max_pool2d", [50], -2.0, 2.0, max_pool),
        ("avg_pool2d", [40], -2.0, 2.0, avg_pool),
        ("avg_pool2d_nopad", [40], -2.0, 2.0, avg_pool_nopad),
    ]


def main():
    gen = torch.Generator().manual_seed(66)
    cases = []
    for name, sizes, lo, hi, fn in ops():
        for k in range(N_POINTS):
            ins = [(lo + (hi - lo) * torch.rand(n, generator=gen, dtype=torch.float64)).requires_grad_(True)
                   for n in sizes]
            y = fn(*ins)
            g = torch.rand(y.shape, generator=gen, dtype=torch.float64) * 2.0 - 1.0
            grads = torch.autograd.grad(y, ins, grad_outputs=g, allow_unused=True)
            dp = torch.cat([(gr if gr is not None else torch.zeros_like(x)).reshape(-1)
                            for gr, x in zip(grads, ins)])
            p = torch.cat([x.detach().reshape(-1) for x in ins])
            cases.append({"id": "%s/%d" % (name, k), "op": name, "p": hl(p), "g": hl(g),
                          "y": hl(y), "dp": hl(dp)})
    doc = {
        "name": "grad_rules",
        "function": "grad_rules::gr_<op>_fwd, gr_<op>_vjp",
        "reference": "torch %s float64, gradients by torch.autograd" % torch.__version__,
        "generator": "tests/ml/oracle/gen_grad_rules.py",
        "tolerance": {"kind": "close", "rel": hx(1e-9), "abs": hx(1e-9),
                      "note": "1e-9: the sums run in another order"},
        "cases": cases,
    }
    with open(os.path.join(HERE, "grad_rules.json"), "w", newline="\n") as f:
        json.dump(doc, f, separators=(",", ":"))
        f.write("\n")


if __name__ == "__main__":
    main()

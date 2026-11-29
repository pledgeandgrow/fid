"""Oracle of stdlib/activations.fd (aiml-roadmap AI81): values and
gradients of PyTorch's activations in float64, 100 random cases per
function. Writes tests/ml/oracle/activations_<function>.json.

Each case holds the input `x` (with its `shape`), the parameters, an
upstream gradient `g` of the output's shape, the output `y` and the
gradient torch.autograd gives (`dx`; `dw` for PReLU's weight). Inputs mix
normal values with exact zeros, values where exp overflows (+-800) and
+-1e4. Deterministic (fixed seeds).
"""
import json
import os
import struct

import torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
N_CASES = 100


def hx(x):
    return struct.pack(">d", float(x)).hex()


def hl(t):
    return [hx(v) for v in t.detach().reshape(-1).tolist()]


def write(name, func, cases):
    doc = {
        "name": "activations_" + name,
        "function": func,
        "reference": "torch %s torch.nn.functional, float64, gradients by torch.autograd" % torch.__version__,
        "generator": "tests/ml/oracle/gen_activations.py",
        "tolerance": {"kind": "close", "rel": hx(0.0), "abs": hx(1e-6), "note": "abs 1e-6 (the goal)"},
        "cases": cases,
    }
    with open(os.path.join(HERE, "activations_" + name + ".json"), "w", newline="\n") as f:
        json.dump(doc, f, separators=(",", ":"))
        f.write("\n")


def rand_shape(gen, max_total, min_nd=1, max_nd=3):
    while True:
        nd = int(torch.randint(min_nd, max_nd + 1, (1,), generator=gen))
        shape = [int(v) for v in torch.randint(1, 5, (nd,), generator=gen)]
        tot = 1
        for s in shape:
            tot *= s
        if tot <= max_total:
            return shape


def rand_input(gen, shape, i):
    x = torch.randn(shape, generator=gen, dtype=torch.float64) * 3.0
    kind = i % 5
    if kind == 3:
        # extremes: +-1e4, +-800 (exp overflows), +-30, exact zeros
        pool = torch.tensor([1e4, -1e4, 800.0, -800.0, 30.0, -30.0, 0.0, 0.0], dtype=torch.float64)
        pick = torch.randint(0, len(pool), shape, generator=gen)
        mask = torch.rand(shape, generator=gen) < 0.6
        x = torch.where(mask, pool[pick], x)
    elif kind == 4:
        # small values (near the kinks and where series are used)
        x = torch.randn(shape, generator=gen, dtype=torch.float64) * 1e-3
    return x


def gen_pointwise(name, seed, fn, params=None):
    gen = torch.Generator().manual_seed(seed)
    cases = []
    for i in range(N_CASES):
        shape = rand_shape(gen, 8)
        x = rand_input(gen, shape, i).requires_grad_(True)
        p = params(i) if params else {}
        y = fn(x, p)
        g = torch.randn(y.shape, generator=gen, dtype=torch.float64)
        (dx,) = torch.autograd.grad(y, [x], grad_outputs=g)
        c = {"id": "%s/%d" % (name, i), "shape": shape, "x": hl(x), "g": hl(g), "y": hl(y), "dx": hl(dx)}
        for k, v in p.items():
            c[k] = hx(v)
        cases.append(c)
    write(name, "activations::act_%s, act_%s_backward" % (name, name), cases)


def gen_prelu():
    gen = torch.Generator().manual_seed(9003)
    cases = []
    for i in range(N_CASES):
        shape = rand_shape(gen, 8, 1 if i % 4 == 0 else 2, 3)
        x = rand_input(gen, shape, i).requires_grad_(True)
        nw = 1 if (len(shape) < 2 or i % 3 == 0) else shape[1]
        w = (torch.randn([nw], generator=gen, dtype=torch.float64) * 0.5).requires_grad_(True)
        y = F.prelu(x, w)
        g = torch.randn(y.shape, generator=gen, dtype=torch.float64)
        dx, dw = torch.autograd.grad(y, [x, w], grad_outputs=g)
        cases.append({"id": "prelu/%d" % i, "shape": shape, "x": hl(x), "w": hl(w), "g": hl(g), "y": hl(y),
                      "dx": hl(dx), "dw": hl(dw)})
    write("prelu", "activations::act_prelu, act_prelu_backward, act_prelu_backward_weight", cases)


def gen_axis(name, seed, fn):
    gen = torch.Generator().manual_seed(seed)
    cases = []
    for i in range(N_CASES):
        shape = rand_shape(gen, 12)
        nd = len(shape)
        axis = int(torch.randint(-nd, nd, (1,), generator=gen))
        x = torch.randn(shape, generator=gen, dtype=torch.float64) * 3.0
        if i % 4 == 3:
            mask = torch.rand(shape, generator=gen) < 0.5
            sgn = torch.where(torch.rand(shape, generator=gen) < 0.5, -1.0, 1.0).to(torch.float64)
            x = torch.where(mask, sgn * 1e4 + x, x)
        x = x.requires_grad_(True)
        y = fn(x, axis)
        g = torch.randn(y.shape, generator=gen, dtype=torch.float64)
        (dx,) = torch.autograd.grad(y, [x], grad_outputs=g)
        cases.append({"id": "%s/%d" % (name, i), "shape": shape, "axis": axis, "x": hl(x), "g": hl(g),
                      "y": hl(y), "dx": hl(dx)})
    write(name, "activations::act_%s, act_%s_backward (along an axis)" % (name, name), cases)


def geglu(x, axis):
    a, b = x.chunk(2, dim=axis)
    return a * F.gelu(b)


def swiglu(x, axis):
    a, b = x.chunk(2, dim=axis)
    return a * F.silu(b)


def gen_gated(name, seed, fn):
    gen = torch.Generator().manual_seed(seed)
    cases = []
    for i in range(N_CASES):
        while True:
            shape = rand_shape(gen, 12)
            nd = len(shape)
            axis = int(torch.randint(-nd, nd, (1,), generator=gen))
            if shape[axis] % 2 == 0:
                break
        x = rand_input(gen, shape, i).requires_grad_(True)
        y = fn(x, axis)
        g = torch.randn(y.shape, generator=gen, dtype=torch.float64)
        (dx,) = torch.autograd.grad(y, [x], grad_outputs=g)
        cases.append({"id": "%s/%d" % (name, i), "shape": shape, "axis": axis, "x": hl(x), "g": hl(g),
                      "y": hl(y), "dx": hl(dx)})
    write(name, "activations::act_%s, act_%s_backward (halves along an axis)" % (name, name), cases)


def main():
    gen_pointwise("relu", 9001, lambda x, p: F.relu(x))
    gen_pointwise("leaky_relu", 9002, lambda x, p: F.leaky_relu(x, p["slope"]),
                  lambda i: {"slope": [0.01, 0.2, 1.5, -0.3][i % 4]})
    gen_prelu()
    gen_pointwise("gelu", 9004, lambda x, p: F.gelu(x))
    gen_pointwise("gelu_tanh", 9005, lambda x, p: F.gelu(x, approximate="tanh"))
    gen_pointwise("silu", 9006, lambda x, p: F.silu(x))
    gen_pointwise("sigmoid", 9007, lambda x, p: torch.sigmoid(x))
    gen_pointwise("tanh", 9008, lambda x, p: torch.tanh(x))
    gen_pointwise("softplus", 9009, lambda x, p: F.softplus(x, beta=p["beta"], threshold=p["threshold"]),
                  lambda i: {"beta": [1.0, 2.0, 0.5, 1.0][i % 4], "threshold": [20.0, 20.0, 5.0, 1.0][(i // 4) % 4]})
    gen_pointwise("elu", 9010, lambda x, p: F.elu(x, alpha=p["alpha"]),
                  lambda i: {"alpha": [1.0, 0.5, 2.0][i % 3]})
    gen_pointwise("mish", 9011, lambda x, p: F.mish(x))
    gen_axis("softmax", 9012, lambda x, a: torch.softmax(x, dim=a))
    gen_axis("log_softmax", 9013, lambda x, a: torch.log_softmax(x, dim=a))
    gen_gated("glu", 9014, lambda x, a: F.glu(x, dim=a))
    gen_gated("geglu", 9015, geglu)
    gen_gated("swiglu", 9016, swiglu)


if __name__ == "__main__":
    main()

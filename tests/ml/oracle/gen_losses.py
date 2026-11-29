"""Oracle of stdlib/losses.fd (aiml-roadmap AI80): values and gradients of
the losses of torch.nn.functional in float64, 100 random cases per loss,
logits of +-1e4 among them. Writes tests/ml/oracle/losses_<loss>.json.

Each case holds the inputs, the reduction, an upstream gradient `g` (one
value for mean/sum/batchmean, one per unreduced loss for none), the loss
`y` and the gradients torch.autograd gives (`dx`; `d1`/`d2` for cosine
embedding; `da`/`dp`/`dn` for triplet margin). Deterministic (fixed seeds).
"""
import json
import os
import struct

import torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
N_CASES = 100
REDS = ["none", "mean", "sum"]


def hx(x):
    return struct.pack(">d", float(x)).hex()


def hl(t):
    return [hx(v) for v in t.detach().reshape(-1).tolist()]


def tol():
    return {"kind": "close", "rel": hx(0.0), "abs": hx(1e-6), "note": "abs 1e-6 (the goal)"}


def write(name, func, cases):
    doc = {
        "name": "losses_" + name,
        "function": func,
        "reference": "torch %s torch.nn.functional, float64, gradients by torch.autograd" % torch.__version__,
        "generator": "tests/ml/oracle/gen_losses.py",
        "tolerance": tol(),
        "cases": cases,
    }
    with open(os.path.join(HERE, "losses_" + name + ".json"), "w", newline="\n") as f:
        json.dump(doc, f, separators=(",", ":"))
        f.write("\n")


def rand_shape(gen, max_total=6):
    while True:
        nd = int(torch.randint(1, 3, (1,), generator=gen))
        shape = [int(v) for v in torch.randint(1, 4, (nd,), generator=gen)]
        tot = 1
        for s in shape:
            tot *= s
        if tot <= max_total:
            return shape


def randn(gen, shape, scale=1.0):
    return (torch.randn(shape, generator=gen, dtype=torch.float64) * scale)


def big_mix(gen, t):
    """Some elements of t replaced by +-1e4 (the stability cases)."""
    mask = torch.rand(t.shape, generator=gen, dtype=torch.float64) < 0.5
    sgn = torch.where(torch.rand(t.shape, generator=gen, dtype=torch.float64) < 0.5, -1.0, 1.0).to(torch.float64)
    return torch.where(mask, sgn * 1e4 * (1 + torch.rand(t.shape, generator=gen, dtype=torch.float64)), t)


def upstream(gen, red, loss_shape):
    if red == "none":
        return randn(gen, loss_shape)
    return randn(gen, [])


def grads(out, g, inputs):
    return torch.autograd.grad(out, inputs, grad_outputs=g)


def gen_elementwise(name, func, seed, fn, target_kind, big=False, extra=None):
    gen = torch.Generator().manual_seed(seed)
    cases = []
    for i in range(N_CASES):
        red = REDS[i % 3]
        shape = rand_shape(gen)
        x = randn(gen, shape, 2.0)
        if big and i % 4 == 3:
            x = big_mix(gen, x)
        if target_kind == "prob":
            t = torch.rand(shape, generator=gen, dtype=torch.float64)
            if i % 5 == 0:
                t = torch.round(t)
        else:
            t = randn(gen, shape, 2.0)
            if i % 7 == 0:
                # some exact ties x == t (the gradient of |d| is 0 there)
                t = torch.where(torch.rand(shape, generator=gen) < 0.5, x, t)
        x = x.clone().requires_grad_(True)
        params = extra(gen, i, shape) if extra else {}
        out = fn(x, t, red, params)
        g = upstream(gen, red, out.shape)
        (dx,) = grads(out, g, [x])
        c = {"id": "%s/%d" % (name, i), "red": red, "shape": shape, "x": hl(x), "t": hl(t), "g": hl(g),
             "y": hl(out), "dx": hl(dx)}
        for k, v in params.items():
            c[k] = v["json"]
        cases.append(c)
    write(name, func, cases)


def huber_params(gen, i, shape):
    delta = [1.0, 0.5, 2.0, 0.1][i % 4]
    return {"delta": {"json": hx(delta), "v": delta}}


def bce_params(gen, i, shape):
    if i % 2 == 0:
        return {}
    pw = torch.rand([shape[-1]], generator=gen, dtype=torch.float64) * 3 + 0.1
    return {"pw": {"json": hl(pw), "v": pw}}


def gen_mse():
    gen_elementwise("mse", "losses::loss_mse, loss_mse_backward", 8001,
                    lambda x, t, red, p: F.mse_loss(x, t, reduction=red), "real")


def gen_l1():
    gen_elementwise("l1", "losses::loss_l1, loss_l1_backward", 8002,
                    lambda x, t, red, p: F.l1_loss(x, t, reduction=red), "real")


def gen_huber():
    gen_elementwise("huber", "losses::loss_huber, loss_huber_backward", 8003,
                    lambda x, t, red, p: F.huber_loss(x, t, reduction=red, delta=p["delta"]["v"]), "real",
                    extra=huber_params)


def gen_bce():
    def fn(x, t, red, p):
        pw = p["pw"]["v"] if "pw" in p else None
        return F.binary_cross_entropy_with_logits(x, t, reduction=red, pos_weight=pw)
    gen_elementwise("bce_logits", "losses::loss_bce_logits, loss_bce_logits_backward", 8004, fn, "prob",
                    big=True, extra=bce_params)


def class_shape(gen):
    n = int(torch.randint(1, 4, (1,), generator=gen))
    c = int(torch.randint(2, 5, (1,), generator=gen))
    shape = [n, c]
    if torch.rand(1, generator=gen) < 0.25:
        shape.append(int(torch.randint(1, 3, (1,), generator=gen)))
    return shape


def pos_shape(shape):
    return [shape[0]] + shape[2:]


def gen_ce(name, seed, probs_input):
    gen = torch.Generator().manual_seed(seed)
    cases = []
    for i in range(N_CASES):
        red = REDS[i % 3]
        shape = class_shape(gen)
        logits = randn(gen, shape, 2.0)
        if not probs_input and i % 4 == 3:
            logits = big_mix(gen, logits)
        # targets: probabilities along axis 1 (one-hot in some cases)
        traw = randn(gen, shape, 1.5)
        t = torch.softmax(traw, dim=1)
        if i % 5 == 0:
            t = F.one_hot(torch.argmax(traw, dim=1), shape[1]).movedim(-1, 1).to(torch.float64)
        if probs_input:
            x = torch.softmax(logits, dim=1).detach().requires_grad_(True)
            per = -(t * torch.log(x)).sum(dim=1)
            out = per if red == "none" else (per.sum() if red == "sum" else per.mean())
        else:
            x = logits.detach().requires_grad_(True)
            out = F.cross_entropy(x, t, reduction=red)
        g = upstream(gen, red, out.shape)
        (dx,) = grads(out, g, [x])
        cases.append({"id": "%s/%d" % (name, i), "red": red, "shape": shape, "x": hl(x), "t": hl(t), "g": hl(g),
                      "y": hl(out), "dx": hl(dx)})
    func = "losses::loss_cross_entropy_probs" if probs_input else "losses::loss_cross_entropy"
    write(name, func + " and its backward", cases)


def gen_sparse():
    gen = torch.Generator().manual_seed(8007)
    cases = []
    for i in range(N_CASES):
        red = REDS[i % 3]
        shape = class_shape(gen)
        x = randn(gen, shape, 2.0)
        if i % 4 == 3:
            x = big_mix(gen, x)
        ps = pos_shape(shape)
        ti = torch.randint(0, shape[1], ps, generator=gen)
        ignore = -100
        if i % 6 == 1 and ti.numel() > 1:
            ignore = int(ti.reshape(-1)[0])  # one class ignored (keep one target counted)
            flat = ti.reshape(-1)
            if bool((flat == ignore).all()):
                flat[1] = (ignore + 1) % shape[1]
        w = None
        if i % 2 == 1:
            w = torch.rand([shape[1]], generator=gen, dtype=torch.float64) * 2 + 0.1
        x = x.detach().requires_grad_(True)
        out = F.cross_entropy(x, ti, weight=w, ignore_index=ignore, reduction=red)
        g = upstream(gen, red, out.shape)
        (dx,) = grads(out, g, [x])
        c = {"id": "sparse_ce/%d" % i, "red": red, "shape": shape, "x": hl(x),
             "ti": [int(v) for v in ti.reshape(-1).tolist()], "ignore": ignore, "w": hl(w) if w is not None else [],
             "g": hl(g), "y": hl(out), "dx": hl(dx)}
        cases.append(c)
    write("sparse_ce", "losses::loss_sparse_cross_entropy and its backward", cases)


def gen_kl():
    gen = torch.Generator().manual_seed(8008)
    cases = []
    reds = ["none", "mean", "sum", "batchmean"]
    for i in range(N_CASES):
        red = reds[i % 4]
        log_target = (i % 3 == 2)
        shape = class_shape(gen)
        logits = randn(gen, shape, 2.0)
        if i % 4 == 3:
            logits = big_mix(gen, logits)
        inp = torch.log_softmax(logits, dim=1)
        tl = torch.log_softmax(randn(gen, shape, 1.5), dim=1)
        if log_target:
            t = tl
        else:
            t = torch.exp(tl)
            if i % 5 == 0:
                t = torch.where(torch.rand(shape, generator=gen) < 0.3, torch.zeros_like(t), t)
        x = inp.detach().requires_grad_(True)
        out = F.kl_div(x, t, reduction=red, log_target=log_target)
        g = upstream(gen, red, out.shape)
        (dx,) = grads(out, g, [x])
        cases.append({"id": "kl_div/%d" % i, "red": red, "shape": shape, "log_target": log_target, "x": hl(x),
                      "t": hl(t), "g": hl(g), "y": hl(out), "dx": hl(dx)})
    write("kl_div", "losses::loss_kl_div and its backward", cases)


def gen_cosine():
    gen = torch.Generator().manual_seed(8009)
    cases = []
    for i in range(N_CASES):
        red = REDS[i % 3]
        n = int(torch.randint(1, 4, (1,), generator=gen))
        d = int(torch.randint(1, 5, (1,), generator=gen))
        x1 = randn(gen, [n, d])
        x2 = randn(gen, [n, d])
        if i % 4 == 3:
            x1 = x1 * 1e4
        y = torch.where(torch.rand([n], generator=gen) < 0.5, -1, 1).to(torch.int64)
        margin = [0.0, 0.2, -0.3, 0.5][i % 4]
        x1 = x1.detach().requires_grad_(True)
        x2 = x2.detach().requires_grad_(True)
        out = F.cosine_embedding_loss(x1, x2, y.to(torch.float64), margin=margin, reduction=red)
        g = upstream(gen, red, out.shape)
        d1, d2 = grads(out, g, [x1, x2])
        cases.append({"id": "cosine/%d" % i, "red": red, "n": n, "x1": hl(x1), "x2": hl(x2),
                      "ti": [int(v) for v in y.tolist()], "margin": hx(margin), "g": hl(g), "y": hl(out),
                      "d1": hl(d1), "d2": hl(d2)})
    write("cosine_embedding", "losses::loss_cosine_embedding and its backward", cases)


def gen_triplet():
    gen = torch.Generator().manual_seed(8010)
    cases = []
    for i in range(N_CASES):
        red = REDS[i % 3]
        n = int(torch.randint(1, 3, (1,), generator=gen))
        d = int(torch.randint(1, 4, (1,), generator=gen))
        a = randn(gen, [n, d])
        p = randn(gen, [n, d])
        ng = randn(gen, [n, d])
        if i % 4 == 3:
            ng = ng * 1e4
        margin = [1.0, 0.5, 2.0, 0.1][i % 4]
        pn = [2.0, 1.0, 3.0][i % 3 if i % 5 else 0]
        swap = (i % 2 == 1)
        eps = 1e-6
        a = a.detach().requires_grad_(True)
        p = p.detach().requires_grad_(True)
        ng = ng.detach().requires_grad_(True)
        out = F.triplet_margin_loss(a, p, ng, margin=margin, p=pn, eps=eps, swap=swap, reduction=red)
        g = upstream(gen, red, out.shape)
        da, dp, dn = grads(out, g, [a, p, ng])
        cases.append({"id": "triplet/%d" % i, "red": red, "n": n, "a": hl(a), "p": hl(p), "ng": hl(ng),
                      "margin": hx(margin), "pn": hx(pn), "eps": hx(eps), "swap": swap, "g": hl(g),
                      "y": hl(out), "da": hl(da), "dp": hl(dp), "dn": hl(dn)})
    write("triplet_margin", "losses::loss_triplet_margin and its backward", cases)


def main():
    torch.set_default_dtype(torch.float64)
    gen_mse()
    gen_l1()
    gen_huber()
    gen_bce()
    gen_ce("ce_logits", 8005, False)
    gen_ce("ce_probs", 8006, True)
    gen_sparse()
    gen_kl()
    gen_cosine()
    gen_triplet()


if __name__ == "__main__":
    main()

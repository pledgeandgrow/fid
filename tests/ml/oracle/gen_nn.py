"""Oracle of stdlib/nn_layers.fd (aiml-roadmap AI79): torch.nn's layers in
float64, output and gradients by torch.autograd. Writes
tests/ml/oracle/nn_<family>.json, read by tests/ml/test_nn_<family>.fd
through tests/ml/nn_check.fd.

Each case names the layer (`kind`) and its arguments (`cfg`: integers, 0/1
for booleans; `fcfg`: floats), the training mode, the state dict torch's
module has before the forward pass (`state`: names, kinds 0 parameter / 1
buffer / 2 integer buffer, shapes, values; the Fides test loads it with
nn_load_state_dict, strict, and checks its own state dict has the same
names in the same order), the input `x`, the output `y`, an upstream
gradient `gy`, the input's gradient `gx` (absent where torch has none) and
the parameters' gradients (`grads`), and the state after the step
(`after`: running statistics, num_batches_tracked). Deterministic (fixed
seeds). Tolerance: abs 1e-5 (the goal).
"""
import json
import os
import struct

import torch
import torch.nn as nn

HERE = os.path.dirname(os.path.abspath(__file__))
torch.set_default_dtype(torch.float64)


def hx(x):
    return struct.pack(">d", float(x)).hex()


def T(t):
    t = t.detach()
    return {"shape": list(t.shape), "data": [hx(v) for v in t.reshape(-1).tolist()]}


def kind_of(module, name):
    params = dict(module.named_parameters())
    if name in params:
        return 0
    t = module.state_dict()[name]
    return 2 if not t.is_floating_point() else 1


def state(module):
    out = []
    for name, t in module.state_dict().items():
        e = T(t)
        e["name"] = name
        e["kind"] = kind_of(module, name)
        out.append(e)
    return out


def case(cid, kind, module, x, cfg, fcfg=None, train=True, gen=None, int_input=False):
    module.train(train)
    st = state(module)
    if int_input:
        xin = x
        y = module(x.long())
    else:
        xin = x.clone().requires_grad_(True)
        y = module(xin)
    gy = torch.randn(y.shape, generator=gen)
    y.backward(gy)
    c = {"id": cid, "kind": kind, "cfg": cfg, "fcfg": {k: hx(v) for k, v in (fcfg or {}).items()},
         "train": 1 if train else 0, "state": st, "x": T(x), "y": T(y), "gy": T(gy)}
    if not int_input:
        c["gx"] = T(xin.grad)
    grads = []
    for name, p in module.named_parameters():
        g = p.grad if p.grad is not None else torch.zeros_like(p)
        grads.append({"name": name, "data": T(g)["data"]})
    c["grads"] = grads
    after = []
    for name, t in module.state_dict().items():
        if kind_of(module, name) != 0:
            e = T(t)
            e["name"] = name
            after.append(e)
    c["after"] = after
    return c


def write(name, func, cases):
    doc = {
        "name": name,
        "function": func,
        "reference": "torch %s torch.nn, float64, gradients by torch.autograd" % torch.__version__,
        "generator": "tests/ml/oracle/gen_nn.py",
        "tolerance": {"kind": "close", "rel": hx(0.0), "abs": hx(1e-5), "note": "abs 1e-5 (the goal)"},
        "cases": cases,
    }
    path = os.path.join(HERE, name + ".json")
    with open(path, "w", newline="\n") as f:
        json.dump(doc, f, separators=(",", ":"))
        f.write("\n")
    print("%s: %d cases, %d bytes" % (path, len(cases), os.path.getsize(path)))


def randn(gen, *shape):
    return torch.randn(*shape, generator=gen)


def gen_linear():
    gen = torch.Generator().manual_seed(7901)
    torch.manual_seed(7901)
    cases = []
    specs = [((3, 4), 4, 2, 1), ((2, 3, 3), 3, 4, 1), ((1, 5), 5, 1, 0), ((4, 2), 2, 3, 1),
             ((2, 2, 4), 4, 2, 0), ((3, 1), 1, 3, 1)]
    for i, (xs, nin, nout, bias) in enumerate(specs):
        m = nn.Linear(nin, nout, bias=bool(bias))
        cases.append(case("linear/%d" % i, "linear", m, randn(gen, *xs), {"in": nin, "out": nout, "bias": bias}, gen=gen))
    return cases


def gen_embedding():
    gen = torch.Generator().manual_seed(7902)
    torch.manual_seed(7902)
    cases = []
    specs = [(6, 3, -1, (2, 3)), (5, 2, 0, (4,)), (7, 4, 3, (2, 2)), (4, 3, -1, (3, 2)), (5, 2, -1, (1, 5))]
    for i, (num, dim, pad, xs) in enumerate(specs):
        m = nn.Embedding(num, dim, padding_idx=None if pad < 0 else pad)
        idx = torch.randint(0, num, xs, generator=gen)
        if pad >= 0:
            idx.view(-1)[0] = pad
        idx.view(-1)[-1] = idx.view(-1)[0]  # a repeated index: its gradients add
        cases.append(case("embedding/%d" % i, "embedding", m, idx.double(), {"num": num, "dim": dim, "padding_idx": pad},
                          gen=gen, int_input=True))
    return cases


def gen_conv():
    gen = torch.Generator().manual_seed(7903)
    torch.manual_seed(7903)
    cases = []
    # Conv1d: (N, C, L, out, k, stride, padding, dilation, groups, bias)
    for i, (n, c, l, o, k, s, p, d, g, b) in enumerate([
            (2, 2, 7, 3, 3, 1, 0, 1, 1, 1), (1, 3, 8, 2, 2, 2, 1, 1, 1, 0), (2, 4, 9, 4, 3, 1, 2, 2, 2, 1),
            (1, 2, 5, 2, 1, 1, 0, 1, 2, 1)]):
        m = nn.Conv1d(c, o, k, stride=s, padding=p, dilation=d, groups=g, bias=bool(b))
        cfg = {"cin": c, "cout": o, "k": k, "stride": s, "padding": p, "dilation": d, "groups": g, "bias": b}
        cases.append(case("conv1d/%d" % i, "conv1d", m, randn(gen, n, c, l), cfg, gen=gen))
    # Conv2d: (N, C, H, W, out, kh, kw, sh, sw, ph, pw, dh, dw, groups, bias)
    for i, (n, c, h, w, o, kh, kw, sh, sw, ph, pw, dh, dw, g, b) in enumerate([
            (2, 2, 5, 5, 3, 3, 3, 1, 1, 0, 0, 1, 1, 1, 1), (1, 3, 6, 5, 2, 2, 3, 2, 1, 1, 0, 1, 1, 1, 0),
            (1, 4, 6, 6, 2, 3, 2, 1, 2, 1, 1, 2, 1, 2, 1), (2, 1, 4, 4, 2, 2, 2, 2, 2, 0, 1, 1, 1, 1, 1)]):
        m = nn.Conv2d(c, o, (kh, kw), stride=(sh, sw), padding=(ph, pw), dilation=(dh, dw), groups=g, bias=bool(b))
        cfg = {"cin": c, "cout": o, "kh": kh, "kw": kw, "sh": sh, "sw": sw, "ph": ph, "pw": pw, "dh": dh, "dw": dw,
               "groups": g, "bias": b}
        cases.append(case("conv2d/%d" % i, "conv2d", m, randn(gen, n, c, h, w), cfg, gen=gen))
    return cases


def gen_pool():
    gen = torch.Generator().manual_seed(7904)
    cases = []
    # MaxPool1d: (N, C, L, k, stride, padding, dilation, ceil)
    for i, (n, c, l, k, s, p, d, ce) in enumerate([(2, 2, 8, 2, 2, 0, 1, 0), (1, 3, 9, 3, 2, 1, 1, 1),
                                                    (1, 2, 10, 3, 1, 1, 2, 0)]):
        m = nn.MaxPool1d(k, stride=s, padding=p, dilation=d, ceil_mode=bool(ce))
        cases.append(case("maxpool1d/%d" % i, "maxpool1d", m, randn(gen, n, c, l),
                          {"k": k, "stride": s, "padding": p, "dilation": d, "ceil": ce}, gen=gen))
    # MaxPool2d: (N, C, H, W, kh, kw, sh, sw, ph, pw, dh, dw, ceil)
    for i, (n, c, h, w, kh, kw, sh, sw, ph, pw, dh, dw, ce) in enumerate([
            (1, 2, 4, 4, 2, 2, 2, 2, 0, 0, 1, 1, 0), (2, 1, 5, 6, 3, 2, 2, 1, 1, 1, 1, 1, 1),
            (1, 2, 7, 6, 2, 3, 1, 2, 1, 1, 2, 1, 0)]):
        m = nn.MaxPool2d((kh, kw), stride=(sh, sw), padding=(ph, pw), dilation=(dh, dw), ceil_mode=bool(ce))
        cfg = {"kh": kh, "kw": kw, "sh": sh, "sw": sw, "ph": ph, "pw": pw, "dh": dh, "dw": dw, "ceil": ce}
        cases.append(case("maxpool2d/%d" % i, "maxpool2d", m, randn(gen, n, c, h, w), cfg, gen=gen))
    # AvgPool1d: (N, C, L, k, stride, padding, ceil, count_include_pad)
    for i, (n, c, l, k, s, p, ce, cip) in enumerate([(2, 2, 8, 2, 2, 0, 0, 1), (1, 2, 9, 3, 2, 1, 1, 1),
                                                     (1, 3, 7, 3, 2, 1, 1, 0)]):
        m = nn.AvgPool1d(k, stride=s, padding=p, ceil_mode=bool(ce), count_include_pad=bool(cip))
        cases.append(case("avgpool1d/%d" % i, "avgpool1d", m, randn(gen, n, c, l),
                          {"k": k, "stride": s, "padding": p, "ceil": ce, "cip": cip}, gen=gen))
    # AvgPool2d: (N, C, H, W, kh, kw, sh, sw, ph, pw, ceil, count_include_pad)
    for i, (n, c, h, w, kh, kw, sh, sw, ph, pw, ce, cip) in enumerate([
            (1, 2, 4, 4, 2, 2, 2, 2, 0, 0, 0, 1), (2, 1, 5, 6, 3, 2, 2, 1, 1, 1, 1, 1),
            (1, 2, 5, 5, 3, 3, 2, 2, 1, 1, 1, 0)]):
        m = nn.AvgPool2d((kh, kw), stride=(sh, sw), padding=(ph, pw), ceil_mode=bool(ce), count_include_pad=bool(cip))
        cfg = {"kh": kh, "kw": kw, "sh": sh, "sw": sw, "ph": ph, "pw": pw, "ceil": ce, "cip": cip}
        cases.append(case("avgpool2d/%d" % i, "avgpool2d", m, randn(gen, n, c, h, w), cfg, gen=gen))
    return cases


def gen_batchnorm():
    gen = torch.Generator().manual_seed(7905)
    cases = []
    # (dims, N, C, spatial, train, momentum (None: -1), affine, track, nbt0)
    specs = [(1, 4, 3, (), True, 0.1, 1, 1, 0), (1, 3, 2, (4,), True, 0.3, 1, 1, 2),
             (1, 5, 2, (), False, 0.1, 1, 1, 7), (1, 4, 3, (), True, None, 1, 1, 3),
             (2, 2, 3, (3, 2), True, 0.1, 1, 1, 0), (2, 3, 2, (2, 2), False, 0.1, 1, 1, 5),
             (2, 2, 2, (2, 3), True, 0.1, 0, 1, 0), (1, 3, 2, (), True, 0.1, 1, 0, 0),
             (2, 2, 2, (2, 2), False, 0.1, 1, 0, 0)]
    for i, (dims, n, c, sp, train, mom, aff, trk, nbt) in enumerate(specs):
        cls = nn.BatchNorm1d if dims == 1 else nn.BatchNorm2d
        m = cls(c, eps=1e-5, momentum=mom, affine=bool(aff), track_running_stats=bool(trk))
        with torch.no_grad():
            if aff:
                m.weight.copy_(randn(gen, c) * 0.5 + 1.0)
                m.bias.copy_(randn(gen, c) * 0.5)
            if trk:
                m.running_mean.copy_(randn(gen, c) * 0.3)
                m.running_var.copy_(torch.rand(c, generator=gen) + 0.5)
                m.num_batches_tracked.fill_(nbt)
        x = randn(gen, n, c, *sp) * 1.5 + 0.3
        kind = "batchnorm1d" if dims == 1 else "batchnorm2d"
        cfg = {"c": c, "affine": aff, "track": trk}
        fcfg = {"eps": 1e-5, "momentum": -1.0 if mom is None else mom}
        cases.append(case("%s/%d" % (kind, i), kind, m, x, cfg, fcfg, train=train, gen=gen))
    return cases


def gen_norm():
    gen = torch.Generator().manual_seed(7906)
    cases = []
    # LayerNorm: (x shape, normalized shape, eps, affine, bias)
    for i, (xs, ns, eps, aff, b) in enumerate([((3, 4), (4,), 1e-5, 1, 1), ((2, 3, 4), (3, 4), 1e-5, 1, 1),
                                                ((2, 5), (5,), 1e-3, 1, 0), ((4, 3), (3,), 1e-5, 0, 0),
                                                ((2, 2, 3), (3,), 1e-6, 1, 1)]):
        m = nn.LayerNorm(list(ns), eps=eps, elementwise_affine=bool(aff), bias=bool(b))
        if aff:
            with torch.no_grad():
                m.weight.copy_(randn(gen, *ns) * 0.5 + 1.0)
                if b:
                    m.bias.copy_(randn(gen, *ns) * 0.5)
        cases.append(case("layernorm/%d" % i, "layernorm", m, randn(gen, *xs) * 2.0 + 0.5,
                          {"ndim": len(ns), "n0": ns[0], "n1": ns[1] if len(ns) > 1 else 0, "affine": aff, "bias": b},
                          {"eps": eps}, gen=gen))
    # RMSNorm: (x shape, normalized shape, eps (None: -1), affine)
    for i, (xs, ns, eps, aff) in enumerate([((3, 4), (4,), None, 1), ((2, 3, 4), (3, 4), 1e-6, 1),
                                             ((2, 5), (5,), 1e-5, 0), ((2, 2, 3), (3,), None, 1)]):
        m = nn.RMSNorm(list(ns), eps=eps, elementwise_affine=bool(aff))
        if aff:
            with torch.no_grad():
                m.weight.copy_(randn(gen, *ns) * 0.5 + 1.0)
        cases.append(case("rmsnorm/%d" % i, "rmsnorm", m, randn(gen, *xs) * 2.0,
                          {"ndim": len(ns), "n0": ns[0], "n1": ns[1] if len(ns) > 1 else 0, "affine": aff},
                          {"eps": -1.0 if eps is None else eps}, gen=gen))
    return cases


ACTS = [("relu", 0, nn.ReLU()), ("tanh", 1, nn.Tanh()), ("sigmoid", 2, nn.Sigmoid()), ("gelu", 3, nn.GELU()),
        ("gelu_tanh", 4, nn.GELU(approximate="tanh")), ("silu", 5, nn.SiLU()),
        ("leaky_relu", 6, nn.LeakyReLU(0.2)), ("elu", 7, nn.ELU(0.7)), ("mish", 8, nn.Mish()),
        ("softmax", 9, nn.Softmax(dim=-1)), ("log_softmax", 10, nn.LogSoftmax(dim=-1))]


def gen_misc():
    gen = torch.Generator().manual_seed(7907)
    cases = []
    for i, (xs, s, e) in enumerate([((2, 3, 4), 1, -1), ((2, 3, 2, 2), 1, 2), ((3, 2, 2), 0, -1), ((2, 3, 4), -2, -1)]):
        m = nn.Flatten(s, e)
        cases.append(case("flatten/%d" % i, "flatten", m, randn(gen, *xs), {"start": s, "end": e}, gen=gen))
    # Dropout: eval (the identity) at p 0.5, and train at p 0 (the identity too)
    for i, (p, train) in enumerate([(0.5, False), (0.0, True), (0.3, False)]):
        m = nn.Dropout(p)
        cases.append(case("dropout/%d" % i, "dropout", m, randn(gen, 3, 4), {}, {"p": p}, train=train, gen=gen))
    for name, k, m in ACTS:
        param = {"leaky_relu": 0.2, "elu": 0.7}.get(name, 0.0)
        cases.append(case("act/%s" % name, "act", m, randn(gen, 2, 5) * 2.0, {"act": k}, {"param": param}, gen=gen))
    return cases


def main():
    write("nn_linear", "nn_layers::Linear", gen_linear())
    write("nn_embedding", "nn_layers::Embedding", gen_embedding())
    write("nn_conv", "nn_layers::Conv1d, Conv2d (direct)", gen_conv())
    write("nn_pool", "nn_layers::MaxPool1d/2d, AvgPool1d/2d", gen_pool())
    write("nn_batchnorm", "nn_layers::BatchNorm1d/2d", gen_batchnorm())
    write("nn_norm", "nn_layers::LayerNorm, RMSNorm", gen_norm())
    write("nn_misc", "nn_layers::Flatten, DropoutLayer, Activation", gen_misc())


if __name__ == "__main__":
    main()

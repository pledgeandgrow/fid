"""Oracle of stdlib/nn_attention.fd (aiml-roadmap AI82), float64, gradients by
torch.autograd. Writes tests/ml/oracle/nn_sdpa.json (torch.nn.functional.
scaled_dot_product_attention), nn_mha.json (torch.nn.MultiheadAttention,
batch_first) and nn_gqa.json (grouped-query attention: q/k/v/o Linear
projections and scaled_dot_product_attention(enable_gqa=True)), read by
tests/ml/test_nn_sdpa.fd, test_nn_mha.fd and test_nn_gqa.fd.

A mask is {"kind": 0 none | 1 boolean | 2 additive, "shape", "data"}: for
sdpa and GQA a boolean value 1 means "attend" (sdpa's convention); for
MultiheadAttention's key_padding_mask and attn_mask a boolean 1 means "do
not attend" (torch MHA's convention). Deterministic (fixed seeds).
Tolerance: abs 1e-5 (the goal).
"""
import json
import os
import struct

import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
torch.set_default_dtype(torch.float64)


def hx(x):
    return struct.pack(">d", float(x)).hex()


def T(t):
    t = t.detach()
    return {"shape": list(t.shape), "data": [hx(v) for v in t.reshape(-1).tolist()]}


def M(kind, t=None):
    if kind == 0:
        return {"kind": 0, "shape": [], "data": []}
    return {"kind": kind, "shape": list(t.shape), "data": [hx(float(v)) for v in t.reshape(-1).tolist()]}


def state(module):
    params = dict(module.named_parameters())
    out = []
    for name, t in module.state_dict().items():
        e = T(t)
        e["name"] = name
        e["kind"] = 0 if name in params else 1
        out.append(e)
    return out


def write(name, func, cases):
    doc = {
        "name": name,
        "function": func,
        "reference": "torch %s, float64, gradients by torch.autograd" % torch.__version__,
        "generator": "tests/ml/oracle/gen_nn_attention.py",
        "tolerance": {"kind": "close", "rel": hx(0.0), "abs": hx(1e-5), "note": "abs 1e-5 (the goal)"},
        "cases": cases,
    }
    path = os.path.join(HERE, name + ".json")
    with open(path, "w", newline="\n") as f:
        json.dump(doc, f, separators=(",", ":"))
        f.write("\n")
    print("%s: %d cases, %d bytes" % (path, len(cases), os.path.getsize(path)))


def gen_sdpa():
    gen = torch.Generator().manual_seed(8201)
    rn = lambda *s: torch.randn(*s, generator=gen)
    cases = []

    def add(cid, qs, ks, vs, mask_kind=0, mask=None, causal=False, scale=0.0, gqa=False):
        q = rn(*qs).requires_grad_(True)
        k = rn(*ks).requires_grad_(True)
        v = rn(*vs).requires_grad_(True)
        am = None
        if mask_kind == 1:
            am = mask.bool()
        elif mask_kind == 2:
            am = mask
        o = F.scaled_dot_product_attention(q, k, v, attn_mask=am, is_causal=causal,
                                           scale=None if scale == 0.0 else scale, enable_gqa=gqa)
        go = rn(*o.shape)
        dq, dk, dv = torch.autograd.grad(o, [q, k, v], grad_outputs=go)
        cases.append({"id": "sdpa/" + cid, "q": T(q), "k": T(k), "v": T(v), "mask": M(mask_kind, mask),
                      "causal": 1 if causal else 0, "scale": hx(scale), "gqa": 1 if gqa else 0,
                      "out": T(o), "go": T(go), "dq": T(dq), "dk": T(dk), "dv": T(dv)})

    add("plain_4d", (2, 2, 3, 2), (2, 2, 4, 2), (2, 2, 4, 2))
    add("plain_3d_ev", (2, 3, 2), (2, 4, 2), (2, 4, 3))
    add("scale", (1, 2, 3, 2), (1, 2, 3, 2), (1, 2, 3, 2), scale=0.3)
    add("causal_square", (1, 2, 4, 2), (1, 2, 4, 2), (1, 2, 4, 2), causal=True)
    add("causal_l_gt_s", (1, 1, 4, 2), (1, 1, 2, 2), (1, 1, 2, 2), causal=True)
    add("causal_l_lt_s", (1, 2, 2, 2), (1, 2, 5, 2), (1, 2, 5, 2), causal=True)
    m = torch.rand(3, 5, generator=gen) < 0.6
    m[:, 0] = True
    add("bool_ls", (1, 2, 3, 2), (1, 2, 5, 2), (1, 2, 5, 2), 1, m.double())
    lens = [5, 3]
    pad = torch.zeros(2, 1, 1, 5)
    for b, n in enumerate(lens):
        pad[b, 0, 0, :n] = 1.0
    add("padding", (2, 2, 2, 2), (2, 2, 5, 2), (2, 2, 5, 2), 1, pad)
    full = (torch.rand(1, 2, 3, 4, generator=gen) < 0.7).double()
    full[..., 0] = 1.0
    add("bool_full", (1, 2, 3, 2), (1, 2, 4, 2), (1, 2, 4, 2), 1, full)
    add("additive", (1, 2, 3, 2), (1, 2, 4, 2), (1, 2, 4, 2), 2, rn(3, 4))
    ninf = rn(2, 1, 3, 4)
    ninf[0, 0, 1, 2] = float("-inf")
    ninf[1, 0, 0, 0] = float("-inf")
    add("additive_ninf", (2, 1, 3, 2), (2, 1, 4, 2), (2, 1, 4, 2), 2, ninf)
    rowmask = torch.ones(3, 4)
    rowmask[1, :] = 0.0
    add("masked_row", (1, 1, 3, 2), (1, 1, 4, 2), (1, 1, 4, 2), 1, rowmask)
    lr = torch.ones(2, 4).tril(diagonal=2)
    add("causal_lower_right", (1, 2, 2, 2), (1, 2, 4, 2), (1, 2, 4, 2), 1, lr)
    add("gqa", (1, 4, 3, 2), (1, 2, 4, 2), (1, 2, 4, 2), gqa=True)
    add("gqa_causal", (1, 4, 4, 2), (1, 1, 4, 2), (1, 1, 4, 2), causal=True, gqa=True)
    add("gqa_padding", (2, 4, 2, 2), (2, 2, 5, 2), (2, 2, 5, 2), 1, pad, gqa=True)
    return cases


def gen_mha():
    gen = torch.Generator().manual_seed(8202)
    torch.manual_seed(8202)
    rn = lambda *s: torch.randn(*s, generator=gen)
    cases = []

    def add(cid, e, h, n, l, s, bias=True, self_attn=True, kpm=None, am_kind=0, am=None):
        m = nn.MultiheadAttention(e, h, bias=bias, batch_first=True)
        with torch.no_grad():
            if bias:
                m.in_proj_bias.copy_(rn(3 * e) * 0.3)
                m.out_proj.bias.copy_(rn(e) * 0.3)
        m.train()
        st = state(m)
        x = rn(n, l, e)
        mem = x if self_attn else rn(n, s, e)
        xq = x.clone().requires_grad_(True)
        xk = mem.clone().requires_grad_(True)
        xv = mem.clone().requires_grad_(True)
        attn_mask = None
        if am_kind == 1:
            attn_mask = am.bool()
        elif am_kind == 2:
            attn_mask = am
        kp = None if kpm is None else kpm.bool()
        out, w = m(xq, xk, xv, key_padding_mask=kp, need_weights=True, attn_mask=attn_mask,
                   average_attn_weights=True)
        gy = rn(*out.shape)
        out.backward(gy)
        grads = [{"name": name, "data": T(p.grad)["data"]} for name, p in m.named_parameters()]
        cases.append({"id": "mha/" + cid, "e": e, "h": h, "bias": 1 if bias else 0, "state": st,
                      "query": T(xq), "key": T(xk), "value": T(xv),
                      "kpm": M(0) if kpm is None else M(1, kpm), "attn_mask": M(am_kind, am),
                      "out": T(out), "weights": T(w), "gy": T(gy), "dquery": T(xq.grad), "dkey": T(xk.grad),
                      "dvalue": T(xv.grad), "grads": grads})

    add("self", 4, 2, 1, 3, 3)
    add("self_nobias", 4, 2, 1, 3, 3, bias=False)
    add("cross", 4, 2, 1, 2, 4, self_attn=False)
    kpm = torch.zeros(2, 4)
    kpm[0, 3] = 1.0
    kpm[1, 2:] = 1.0
    add("cross_kpm", 4, 2, 2, 2, 4, self_attn=False, kpm=kpm)
    causal = torch.ones(3, 3).triu(diagonal=1)  # MHA: True = not attended
    add("self_causal", 4, 1, 1, 3, 3, am_kind=1, am=causal)
    add("self_float_mask", 4, 2, 1, 3, 3, am_kind=2, am=rn(3, 3))
    kpm2 = torch.zeros(2, 3)
    kpm2[1, 2] = 1.0
    add("self_causal_kpm", 4, 2, 2, 3, 3, kpm=kpm2, am_kind=1, am=causal)
    return cases


class GQA(nn.Module):
    def __init__(self, e, h, hk, bias):
        super().__init__()
        self.h, self.hk, self.d = h, hk, e // h
        self.q_proj = nn.Linear(e, h * self.d, bias=bias)
        self.k_proj = nn.Linear(e, hk * self.d, bias=bias)
        self.v_proj = nn.Linear(e, hk * self.d, bias=bias)
        self.o_proj = nn.Linear(h * self.d, e, bias=bias)

    def forward(self, x, mem, mask, causal):
        n, l, _ = x.shape
        s = mem.shape[1]
        q = self.q_proj(x).view(n, l, self.h, self.d).transpose(1, 2)
        k = self.k_proj(mem).view(n, s, self.hk, self.d).transpose(1, 2)
        v = self.v_proj(mem).view(n, s, self.hk, self.d).transpose(1, 2)
        o = F.scaled_dot_product_attention(q, k, v, attn_mask=mask, is_causal=causal, enable_gqa=True)
        return self.o_proj(o.transpose(1, 2).reshape(n, l, self.h * self.d))


def gen_gqa():
    gen = torch.Generator().manual_seed(8203)
    torch.manual_seed(8203)
    rn = lambda *s: torch.randn(*s, generator=gen)
    cases = []

    def add(cid, e, h, hk, n, l, s, bias=False, cross=False, mask_kind=0, mask=None, causal=False):
        m = GQA(e, h, hk, bias)
        st = state(m)
        x = rn(n, l, e).requires_grad_(True)
        mem = rn(n, s, e).requires_grad_(True) if cross else None
        am = None
        if mask_kind == 1:
            am = mask.bool()
        elif mask_kind == 2:
            am = mask
        y = m(x, mem if cross else x, am, causal)
        gy = rn(*y.shape)
        y.backward(gy)
        grads = [{"name": name, "data": T(p.grad)["data"]} for name, p in m.named_parameters()]
        c = {"id": "gqa/" + cid, "e": e, "h": h, "hk": hk, "bias": 1 if bias else 0, "cross": 1 if cross else 0,
             "state": st, "x": T(x), "mask": M(mask_kind, mask), "causal": 1 if causal else 0,
             "out": T(y), "gy": T(gy), "dx": T(x.grad), "grads": grads}
        if cross:
            c["mem"] = T(mem)
            c["dmem"] = T(mem.grad)
        cases.append(c)

    add("self", 8, 4, 2, 1, 3, 3)
    add("mqa_causal", 6, 3, 1, 1, 3, 3, causal=True)
    add("mha_bias", 4, 2, 2, 1, 3, 3, bias=True)
    pad = torch.ones(2, 1, 1, 4)
    pad[1, 0, 0, 2:] = 0.0
    add("cross_padding", 4, 2, 1, 2, 2, 4, cross=True, mask_kind=1, mask=pad)
    return cases


def main():
    write("nn_sdpa", "nn_attention::sdpa_full, sdpa_backward", gen_sdpa())
    write("nn_mha", "nn_attention::MultiheadAttention", gen_mha())
    write("nn_gqa", "nn_attention::GroupedQueryAttention", gen_gqa())


if __name__ == "__main__":
    main()

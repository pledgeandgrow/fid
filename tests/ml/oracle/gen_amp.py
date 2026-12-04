"""Oracle for stdlib/amp.fd (aiml-roadmap AI76): tests/ml/oracle/amp.json.

PyTorch (CPU) is the reference:
  round      f32 -> bf16 and f32 -> f16 (tensor.to(dtype)) of edge values:
             ties to even, overflow to inf, f16 subnormals and their ties,
             f32 subnormals into bf16, inf, NaN (any NaN matches any NaN:
             torch's NaN bits differ between its scalar and vectorized
             paths), and random f32 values;
  matmul     A B with inputs rounded to bf16/f16, products and sums in f32
             summed in order over k, the output rounded once to the output
             type. The wanted values are computed here with NumPy float32
             scalars in that order; the generator asserts that torch.mm on
             the rounded inputs (cast to float32 for an f32 output) is
             within one unit in the last place of the output type of them,
             plus the error another order of the f32 sum can make (torch
             sums in another order);
  linear     x W + b the same way (the bias added in f32 after the sum);
  scaler     torch.amp.GradScaler("cpu") on a 2-parameter SGD (lr 0.5) for
             a sequence of steps with an inf and a NaN injected: the scale,
             the growth tracker, whether the step ran and the parameters
             after each step (all values dyadic: every operation is exact);
             and the default scaler after 1999 and 2000 clean steps;
  policy     the result dtype of mm, linear, matmul and bmm under
             torch.autocast("cpu") with f32 inputs (the low type), and of
             mse_loss and cross_entropy with low inputs (f32): the entries
             of stdlib/amp.fd's policy that torch's CPU lists share.
"""
import json
import os
import struct

import numpy as np
import torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
DT = {"bf16": torch.bfloat16, "f16": torch.float16, "f32": torch.float32}
KIND = {"f32": 0, "bf16": 1, "f16": 2}


def hx(x):
    return struct.pack(">d", float(x)).hex()


def f32_of_bits(b):
    return float(np.array([b], dtype=np.uint32).view(np.float32)[0])


def half_bits(x32, name):
    t = torch.tensor([x32], dtype=torch.float32).to(DT[name])
    return int(t.view(torch.int16).item()) & 0xFFFF


def rnd(x, name):
    """x (a float32 value) as type `name` holds it, as a Python float."""
    return float(torch.tensor([x], dtype=torch.float32).to(DT[name]).float().item())


def round_cases():
    pats = [
        ("zero", 0x00000000), ("negzero", 0x80000000), ("one", 0x3F800000),
        ("bf16_tie_even_down", 0x3F808000), ("bf16_tie_even_up", 0x3F818000),
        ("bf16_above_tie", 0x3F808001), ("f16_tie_even_down", 0x3F801000),
        ("f16_tie_even_up", 0x3F803000), ("f16_above_tie", 0x3F801001),
        ("f16_max", 0x477FE000), ("f16_overflow_tie", 0x477FF000),
        ("f16_below_overflow", 0x477FEFFF), ("f16_min_normal", 0x38800000),
        ("f16_min_sub", 0x33800000), ("f16_sub_half_tie", 0x33000000),
        ("f16_sub_above_half", 0x33000001), ("f16_sub_tie_odd", 0x33C00000),
        ("f16_sub_mid", 0x35A00000), ("f16_sub_neg", 0xB4400000),
        ("f32_min_sub", 0x00000001), ("f32_sub_tie", 0x00008000),
        ("f32_sub_tie_up", 0x00018000), ("f32_min_normal", 0x00800000),
        ("bf16_max", 0x7F7F0000), ("bf16_overflow", 0x7F7FFFFF),
        ("bf16_below_overflow", 0x7F7F7FFF), ("f32_max_neg", 0xFF7FFFFF),
        ("inf", 0x7F800000), ("neginf", 0xFF800000), ("nan", 0x7FC00000),
        ("negnan", 0xFFC00000), ("snan", 0x7F800001), ("nan_payload", 0x7FA12345),
        ("tenth", 0x3DCCCCCD), ("third", 0x3EAAAAAB), ("big", 0x4B800001),
    ]
    rng = np.random.default_rng(76)
    for i in range(24):
        v = np.float32(rng.standard_normal() * (10.0 ** rng.integers(-6, 6)))
        pats.append(("random_%d" % i, int(np.array([v]).view(np.uint32)[0])))
    cases = []
    for name, b in pats:
        x = f32_of_bits(b)
        cases.append({"id": "round/" + name, "x": b,
                      "bf16": half_bits(x, "bf16"), "f16": half_bits(x, "f16"),
                      "nan": bool(np.isnan(x))})
    return cases


def seq_matmul(a, b, m, k, n, in_t, out_t, bias=None):
    ar = [np.float32(rnd(v, in_t)) for v in a]
    br = [np.float32(rnd(v, in_t)) for v in b]
    out = []
    for i in range(m):
        for j in range(n):
            acc = np.float32(0.0)
            for t in range(k):
                acc = np.float32(acc + np.float32(ar[i * k + t] * br[t * n + j]))
            if bias is not None:
                acc = np.float32(acc + np.float32(rnd(bias[j], in_t)))
            out.append(rnd(float(acc), out_t) if out_t != "f32" else float(acc))
    return out


def ulp(x, name):
    ax = abs(x)
    if ax == 0 or not np.isfinite(ax):
        return 0.0
    mant = {"bf16": 7, "f16": 10, "f32": 23}[name]
    lo = {"bf16": -126, "f16": -14, "f32": -126}[name]
    e = max(int(np.floor(np.log2(ax))), lo)
    return 2.0 ** (e - mant)


def check_torch(got, want, out_t, what, bound=0.0):
    """torch within one unit of the output type, plus `bound` (the error
    another order of an f32 sum can make: k * 2^-23 * sum |a_t b_t|)."""
    for g, w in zip(got, want):
        if np.isinf(w) or np.isinf(g):
            assert g == w, (what, g, w)
            continue
        assert abs(g - w) <= ulp(w, out_t) + bound, (what, g, w)


def sum_bound(a, b, m, k, n):
    s = 0.0
    for i in range(m):
        for j in range(n):
            s = max(s, sum(abs(a[i * k + t] * b[t * n + j]) for t in range(k)))
    return k * 2.0 ** -23 * s


def f32_list(rng, count, scale):
    return [float(np.float32(v)) for v in rng.standard_normal(count) * scale]


def matmul_cases():
    rng = np.random.default_rng(761)
    specs = [("bf16_bf16", 3, 9, 4, "bf16", "bf16", 1.0),
             ("f16_f16", 3, 9, 4, "f16", "f16", 1.0),
             ("bf16_f32", 2, 11, 3, "bf16", "f32", 1.0),
             ("f16_f32", 2, 11, 3, "f16", "f32", 1.0),
             ("f16_overflow", 2, 4, 2, "f16", "f16", 200.0)]
    cases = []
    for name, m, k, n, in_t, out_t, sc in specs:
        a = f32_list(rng, m * k, sc)
        b = f32_list(rng, k * n, sc)
        want = seq_matmul(a, b, m, k, n, in_t, out_t)
        ta = torch.tensor(a, dtype=torch.float32).reshape(m, k).to(DT[in_t])
        tb = torch.tensor(b, dtype=torch.float32).reshape(k, n).to(DT[in_t])
        if out_t == "f32":
            tc = torch.mm(ta.float(), tb.float())
        else:
            tc = torch.mm(ta, tb).float()
        check_torch(tc.reshape(-1).tolist(), want, out_t, name, sum_bound(a, b, m, k, n))
        cases.append({"id": "matmul/" + name, "m": m, "k": k, "n": n,
                      "in": KIND[in_t], "out": KIND[out_t],
                      "a": [hx(v) for v in a], "b": [hx(v) for v in b],
                      "want": [hx(v) for v in want]})
    return cases


def linear_cases():
    rng = np.random.default_rng(762)
    cases = []
    for name, in_t in (("bf16", "bf16"), ("f16", "f16")):
        n, din, dout = 2, 7, 3
        x = f32_list(rng, n * din, 1.0)
        w = f32_list(rng, din * dout, 0.5)
        b = f32_list(rng, dout, 0.5)
        want = seq_matmul(x, w, n, din, dout, in_t, in_t, bias=b)
        # torch's F.linear on the low inputs (weight [out, in])
        tx = torch.tensor(x).reshape(n, din).to(DT[in_t])
        tw = torch.tensor(w).reshape(din, dout).t().contiguous().to(DT[in_t])
        tb = torch.tensor(b).to(DT[in_t])
        check_torch(F.linear(tx, tw, tb).float().reshape(-1).tolist(), want, in_t, "linear " + name,
                    sum_bound(x, w, n, din, dout))
        cases.append({"id": "linear/" + name, "n": n, "din": din, "dout": dout, "in": KIND[in_t],
                      "x": [hx(v) for v in x], "w": [hx(v) for v in w], "b": [hx(v) for v in b],
                      "want": [hx(v) for v in want]})
    return cases


def scaler_case():
    """Steps of SGD(lr 0.5) on 2 parameters under GradScaler(growth_interval 3)."""
    raw = [[0.25, -0.5], [0.125, 0.0625], ["inf", 0.5], [0.5, 0.25], [-0.25, 0.125],
           [0.0625, -0.125], [0.5, 0.5], [0.25, "nan"], [-0.5, 0.25], [0.125, 0.125],
           [0.25, -0.25], [0.0625, 0.0625], [0.5, -0.5], ["-inf", 0.0], [0.25, 0.25]]
    p = torch.nn.Parameter(torch.tensor([1.0, -2.0], dtype=torch.float32))
    opt = torch.optim.SGD([p], lr=0.5)
    sc = torch.amp.GradScaler("cpu", init_scale=65536.0, growth_factor=2.0,
                              backoff_factor=0.5, growth_interval=3)
    sc.scale(torch.tensor(1.0))  # makes the scale tensor (lazy in torch)
    steps = []
    for g in raw:
        gv = [float(v) for v in g]
        scale = sc.get_scale()
        before = p.detach().clone()
        p.grad = torch.tensor(gv, dtype=torch.float32) * torch.tensor(scale, dtype=torch.float32)
        sc.step(opt)
        sc.update()
        stepped = not torch.equal(before, p.detach()) or all(v == 0.0 for v in gv)
        steps.append({"grad": [hx(v) for v in gv], "scale_before": hx(scale),
                      "scale": hx(sc.get_scale()), "tracker": int(sc._get_growth_tracker()),
                      "stepped": bool(stepped and all(np.isfinite(gv))),
                      "p": [hx(v) for v in p.detach().tolist()]})
    return {"id": "scaler/interval3", "init": [hx(1.0), hx(-2.0)], "lr": hx(0.5),
            "growth_interval": 3, "steps": steps}


def scaler_default():
    p = torch.nn.Parameter(torch.tensor([1.0], dtype=torch.float32))
    opt = torch.optim.SGD([p], lr=0.0)
    sc = torch.amp.GradScaler("cpu")
    sc.scale(torch.tensor(1.0))
    out = {}
    for i in range(2000):
        p.grad = torch.tensor([0.5]) * sc.get_scale()
        sc.step(opt)
        sc.update()
        if i == 1998:
            out["scale_1999"] = hx(sc.get_scale())
            out["tracker_1999"] = int(sc._get_growth_tracker())
    out["scale_2000"] = hx(sc.get_scale())
    out["tracker_2000"] = int(sc._get_growth_tracker())
    out["init"] = hx(65536.0)
    out["id"] = "scaler/default"
    return out


def policy_case():
    x = torch.randn(4, 4)
    y = torch.randn(4, 4)
    out = {"id": "policy"}
    for name in ("bf16", "f16"):
        dt = DT[name]
        with torch.autocast("cpu", dtype=dt):
            low = [torch.mm(x, y).dtype, F.linear(x, y).dtype, torch.matmul(x, y).dtype,
                   torch.bmm(x[None], y[None]).dtype]
            xl = x.to(dt)
            f32 = [F.mse_loss(xl, xl).dtype,
                   F.cross_entropy(xl, torch.zeros(4, dtype=torch.long)).dtype]
        out[name] = {"matmul": KIND[name] if all(d == dt for d in low) else -9,
                     "loss": 0 if all(d == torch.float32 for d in f32) else -9}
    return out


def main():
    cases = round_cases() + matmul_cases() + linear_cases()
    doc = {"name": "amp", "function": "amp::*", "reference": "torch %s CPU" % torch.__version__,
           "generator": "tests/ml/oracle/gen_amp.py", "tolerance": {"kind": "exact"},
           "cases": cases, "scaler": scaler_case(), "scaler_default": scaler_default(),
           "policy": policy_case()}
    with open(os.path.join(HERE, "amp.json"), "w") as f:
        json.dump(doc, f, indent=None, separators=(",", ":"))
        f.write("\n")


if __name__ == "__main__":
    main()

"""Oracle for stdlib/optim.fd (aiml-roadmap AI72): tests/ml/oracle/optim.json.

Ten steps of each optimizer of torch.optim (float64, foreach=False, the
single-tensor reference loops) on a fixed least-squares problem
    f(x) = 0.5 * ||A x - b||^2,  grad = A^T (A x - b),
x of 5 parameters held as two tensors (3 + 2) = two parameter groups.
Lion is not in torch.optim: its reference algorithm (Chen et al. 2023,
"Symbolic Discovery of Optimization Algorithms", Program 1; the
lucidrains/lion-pytorch update) is written here with torch float64 ops.
Clipping: torch.nn.utils.clip_grad_norm_ / clip_grad_value_ before each step.
"""
import json
import os
import struct

import numpy as np
import torch

torch.set_default_dtype(torch.float64)
HERE = os.path.dirname(os.path.abspath(__file__))
SPLIT = 3  # first group: params [0, 3), second [3, 5)
N, M = 5, 6
STEPS = 10


def hx(x):
    return struct.pack(">d", float(x)).hex()


rng = np.random.default_rng(72)
A = rng.standard_normal((M, N))
b = rng.standard_normal(M)
x0 = rng.standard_normal(N)

GROUP_KEYS = ["lr", "weight_decay", "momentum", "dampening", "nesterov", "beta1", "beta2", "eps",
              "amsgrad", "alpha", "centered", "lr_decay", "initial_accumulator_value", "maximize"]
BOOL_KEYS = {"nesterov", "amsgrad", "centered", "maximize"}


def torch_opt(kind, groups):
    """groups: two dicts of hyper-parameters (Fides names)."""
    p1 = torch.tensor(x0[:SPLIT].copy(), requires_grad=True)
    p2 = torch.tensor(x0[SPLIT:].copy(), requires_grad=True)
    tg = []
    for p, g in zip([p1, p2], groups):
        d = {"params": [p], "lr": g["lr"], "weight_decay": g["weight_decay"], "maximize": g["maximize"]}
        if kind == "sgd":
            d.update(momentum=g["momentum"], dampening=g["dampening"], nesterov=g["nesterov"])
        elif kind in ("adam", "adamw"):
            d.update(betas=(g["beta1"], g["beta2"]), eps=g["eps"], amsgrad=g["amsgrad"])
        elif kind == "rmsprop":
            d.update(alpha=g["alpha"], eps=g["eps"], momentum=g["momentum"], centered=g["centered"])
        elif kind == "adagrad":
            d.update(lr_decay=g["lr_decay"], eps=g["eps"],
                     initial_accumulator_value=g["initial_accumulator_value"])
        tg.append(d)
    if kind == "sgd":
        opt = torch.optim.SGD(tg, lr=groups[0]["lr"], foreach=False)
    elif kind == "adam":
        opt = torch.optim.Adam(tg, foreach=False)
    elif kind == "adamw":
        opt = torch.optim.AdamW(tg, foreach=False)
    elif kind == "rmsprop":
        opt = torch.optim.RMSprop(tg, foreach=False)
    elif kind == "adagrad":
        # torch fills the sums at construction from the constructor's
        # initial_accumulator_value (a group's own value is ignored)
        opt = torch.optim.Adagrad(tg, foreach=False,
                                  initial_accumulator_value=groups[0]["initial_accumulator_value"])
    else:
        opt = None
    return p1, p2, opt


def lion_step(params, groups, state):
    """The reference Lion update (no torch.optim class exists)."""
    with torch.no_grad():
        for p, g in zip(params, groups):
            grad = p.grad if not g["maximize"] else -p.grad
            if id(p) not in state:
                state[id(p)] = torch.zeros_like(p)
            exp_avg = state[id(p)]
            p.mul_(1 - g["lr"] * g["weight_decay"])
            update = exp_avg.clone().mul_(g["beta1"]).add(grad, alpha=1 - g["beta1"]).sign_()
            p.add_(update, alpha=-g["lr"])
            exp_avg.mul_(g["beta2"]).add_(grad, alpha=1 - g["beta2"])


def run_case(kind, groups, clip, clip_v, neg):
    p1, p2, opt = torch_opt(kind, groups)
    At = torch.tensor(A)
    bt = torch.tensor(b)
    lion_state = {}
    out = []
    for _ in range(STEPS):
        for p in (p1, p2):
            p.grad = None
        x = torch.cat([p1, p2])
        r = At @ x - bt
        loss = 0.5 * (r * r).sum()
        if neg:
            loss = -loss
        loss.backward()
        if clip == 1:
            torch.nn.utils.clip_grad_norm_([p1, p2], clip_v, foreach=False)
        elif clip == 2:
            torch.nn.utils.clip_grad_value_([p1, p2], clip_v, foreach=False)
        if kind == "lion":
            lion_step([p1, p2], groups, lion_state)
        else:
            opt.step()
        out.append([hx(v) for v in torch.cat([p1, p2]).detach().tolist()])
    return out


def base(**kw):
    g = {"lr": 0.01, "weight_decay": 0.0, "momentum": 0.0, "dampening": 0.0, "nesterov": False,
         "beta1": 0.9, "beta2": 0.999, "eps": 1e-8, "amsgrad": False, "alpha": 0.99, "centered": False,
         "lr_decay": 0.0, "initial_accumulator_value": 0.0, "maximize": False}
    g.update(kw)
    return g


def same(**kw):
    return [base(**kw), base(**kw)]


CASES = [
    # (id, kind, groups, clip (0 none, 1 norm, 2 value), clip value, objective negated)
    ("sgd/plain", "sgd", same(lr=0.05), 0, 0.0, False),
    ("sgd/momentum", "sgd", same(lr=0.05, momentum=0.9), 0, 0.0, False),
    ("sgd/momentum_dampening_wd", "sgd", same(lr=0.03, momentum=0.8, dampening=0.3, weight_decay=0.1), 0, 0.0, False),
    ("sgd/nesterov", "sgd", same(lr=0.04, momentum=0.9, nesterov=True), 0, 0.0, False),
    ("sgd/nesterov_wd", "sgd", same(lr=0.04, momentum=0.7, nesterov=True, weight_decay=0.05), 0, 0.0, False),
    ("sgd/maximize", "sgd", same(lr=0.05, momentum=0.5, maximize=True), 0, 0.0, True),
    ("adam/default", "adam", same(lr=0.1), 0, 0.0, False),
    ("adam/wd", "adam", same(lr=0.05, beta1=0.8, beta2=0.99, weight_decay=0.1), 0, 0.0, False),
    ("adam/amsgrad", "adam", same(lr=0.2, amsgrad=True, eps=1e-6), 0, 0.0, False),
    ("adamw/default", "adamw", same(lr=0.1, weight_decay=0.01), 0, 0.0, False),
    ("adamw/wd_amsgrad", "adamw", same(lr=0.07, weight_decay=0.3, amsgrad=True, beta2=0.95), 0, 0.0, False),
    ("rmsprop/default", "rmsprop", same(lr=0.01), 0, 0.0, False),
    ("rmsprop/momentum_wd", "rmsprop", same(lr=0.005, momentum=0.9, weight_decay=0.1, alpha=0.9), 0, 0.0, False),
    ("rmsprop/centered", "rmsprop", same(lr=0.01, centered=True), 0, 0.0, False),
    ("rmsprop/centered_momentum", "rmsprop", same(lr=0.003, centered=True, momentum=0.5, eps=1e-4), 0, 0.0, False),
    ("adagrad/default", "adagrad", same(lr=0.1, eps=1e-10), 0, 0.0, False),
    ("adagrad/decay_wd_init", "adagrad",
     same(lr=0.2, lr_decay=0.05, weight_decay=0.2, initial_accumulator_value=0.3, eps=1e-10), 0, 0.0, False),
    ("lion/default", "lion", same(lr=0.01, beta1=0.9, beta2=0.99), 0, 0.0, False),
    ("lion/wd", "lion", same(lr=0.02, beta1=0.95, beta2=0.98, weight_decay=0.5), 0, 0.0, False),
    # parameter groups: the two tensors with different hyper-parameters
    ("groups/sgd", "sgd", [base(lr=0.05, momentum=0.9), base(lr=0.01, momentum=0.5, weight_decay=0.2)],
     0, 0.0, False),
    ("groups/adam", "adam", [base(lr=0.1, weight_decay=0.0), base(lr=0.02, beta1=0.5, weight_decay=0.3)],
     0, 0.0, False),
    ("groups/adamw", "adamw", [base(lr=0.1, weight_decay=0.5), base(lr=0.05, weight_decay=0.0)], 0, 0.0, False),
    ("groups/rmsprop", "rmsprop", [base(lr=0.01, centered=True), base(lr=0.02, momentum=0.3)], 0, 0.0, False),
    # clipping
    ("clip_norm/sgd_momentum", "sgd", same(lr=0.05, momentum=0.9), 1, 0.5, False),
    ("clip_norm/adam", "adam", same(lr=0.1), 1, 1.0, False),
    ("clip_value/sgd", "sgd", same(lr=0.1), 2, 0.3, False),
    ("clip_value/rmsprop", "rmsprop", same(lr=0.01, momentum=0.2), 2, 0.5, False),
]


def main():
    cases = []
    for cid, kind, groups, clip, clip_v, neg in CASES:
        steps = run_case(kind, groups, clip, clip_v, neg)
        gs = []
        for gi, g in enumerate(groups):
            e = {"start": 0 if gi == 0 else SPLIT, "len": SPLIT if gi == 0 else N - SPLIT}
            for k in GROUP_KEYS:
                e[k] = int(bool(g[k])) if k in BOOL_KEYS else hx(g[k])
            gs.append(e)
        cases.append({"id": cid, "opt": kind, "groups": gs, "clip": clip, "clip_value": hx(clip_v),
                      "negate": int(neg), "steps": steps})
    doc = {
        "name": "optim",
        "function": "optim::optim_step, clip_grad_norm, clip_grad_value",
        "reference": "torch %s torch.optim (float64, foreach=False); Lion: reference algorithm "
                     "(Chen et al. 2023) in torch float64 ops; torch.nn.utils.clip_grad_norm_/clip_grad_value_"
                     % torch.__version__,
        "generator": "tests/ml/oracle/gen_optim.py",
        "tolerance": {"kind": "close", "rel": hx(0.0), "abs": hx(1e-6), "note": "abs 1e-6 (the goal)"},
        "problem": {"n": N, "m": M, "A": [hx(v) for v in A.reshape(-1)], "b": [hx(v) for v in b],
                    "x0": [hx(v) for v in x0]},
        "steps": STEPS,
        "cases": cases,
    }
    with open(os.path.join(HERE, "optim.json"), "w", newline="\n") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()

"""Oracle for stdlib/lr_schedule.fd (aiml-roadmap AI73): tests/ml/oracle/lr_schedule.json.

200 points of each schedule of torch.optim.lr_scheduler: point 0 is the
learning rate right after the scheduler is built, point k the rate after
k calls of step() (ReduceLROnPlateau: after its k-th step(metric), with the
metric sequence of the case, k = 1..200). OneCycleLR also records the
momentum it sets (SGD momentum). The schedulers drive a torch.optim.SGD.
"""
import json
import math
import os
import struct
import warnings

import torch

warnings.filterwarnings("ignore")
torch.set_default_dtype(torch.float64)
HERE = os.path.dirname(os.path.abspath(__file__))
POINTS = 200


def hx(x):
    return struct.pack(">d", float(x)).hex()


def new_opt(lr, momentum=0.0):
    p = torch.zeros(1, requires_grad=True)
    return torch.optim.SGD([p], lr=lr, momentum=momentum)


def lr_of(opt):
    return opt.param_groups[0]["lr"]


def series(make, base_lr, momentum=0.0, with_momentum=False):
    opt = new_opt(base_lr, momentum)
    sch = make(opt)
    lrs, moms = [lr_of(opt)], [opt.param_groups[0]["momentum"]]
    for _ in range(POINTS - 1):
        opt.step()
        sch.step()
        lrs.append(lr_of(opt))
        moms.append(opt.param_groups[0]["momentum"])
    return lrs, (moms if with_momentum else None)


S = torch.optim.lr_scheduler
cases = []


def add(cid, kind, params, lrs, moms=None, metrics=None):
    c = {"id": cid, "kind": kind}
    for k, v in params.items():
        c[k] = v if isinstance(v, (int, bool)) and not isinstance(v, float) else hx(v)
    if isinstance(params.get("three_phase"), bool):
        c["three_phase"] = int(params["three_phase"])
    if metrics is not None:
        c["metrics"] = [hx(m) for m in metrics]
    c["lr"] = [hx(v) for v in lrs]
    if moms is not None:
        c["momentum"] = [hx(v) for v in moms]
    cases.append(c)


# StepLR
for cid, base, ss, g in [("step/30_0.1", 0.1, 30, 0.1), ("step/7_0.5", 0.05, 7, 0.5), ("step/1_0.97", 1.0, 1, 0.97)]:
    lrs, _ = series(lambda o: S.StepLR(o, step_size=ss, gamma=g), base)
    add(cid, "step", {"base_lr": base, "step_size": ss, "gamma": g}, lrs)

# ExponentialLR
for cid, base, g in [("exp/0.95", 0.1, 0.95), ("exp/0.999", 3.0, 0.999)]:
    lrs, _ = series(lambda o: S.ExponentialLR(o, gamma=g), base)
    add(cid, "exp", {"base_lr": base, "gamma": g}, lrs)

# CosineAnnealingLR (past t_max the recurrence goes up again)
for cid, base, tm, em in [("cosine/50_0", 0.1, 50, 0.0), ("cosine/200_1e-3", 0.5, 200, 0.001),
                          ("cosine/33_0.01", 0.2, 33, 0.01)]:
    lrs, _ = series(lambda o: S.CosineAnnealingLR(o, T_max=tm, eta_min=em), base)
    add(cid, "cosine", {"base_lr": base, "t_max": tm, "eta_min": em}, lrs)

# CosineAnnealingWarmRestarts
for cid, base, t0, tmul, em in [("restarts/20_1", 0.1, 20, 1, 0.0), ("restarts/10_2", 0.3, 10, 2, 0.001),
                                ("restarts/7_3", 0.05, 7, 3, 0.0)]:
    lrs, _ = series(lambda o: S.CosineAnnealingWarmRestarts(o, T_0=t0, T_mult=tmul, eta_min=em), base)
    add(cid, "restarts", {"base_lr": base, "t_0": t0, "t_mult": tmul, "eta_min": em}, lrs)

# LinearLR
for cid, base, sf, ef, ti in [("linear/warmup", 0.1, 0.01, 1.0, 40), ("linear/decay", 0.2, 1.0, 0.05, 150),
                              ("linear/torch_default", 0.05, 1.0 / 3, 1.0, 5)]:
    lrs, _ = series(lambda o: S.LinearLR(o, start_factor=sf, end_factor=ef, total_iters=ti), base)
    add(cid, "linear", {"base_lr": base, "start_factor": sf, "end_factor": ef, "total_iters": ti}, lrs)

# Linear warmup and decay: SequentialLR of two LinearLR
for cid, base, sf, w, ef, dcy in [("warmup_decay/10_150", 0.1, 0.1, 10, 0.0, 150),
                                  ("warmup_decay/25_100", 0.3, 0.02, 25, 0.1, 100)]:
    def mk(o, sf=sf, w=w, ef=ef, dcy=dcy):
        return S.SequentialLR(o, [S.LinearLR(o, start_factor=sf, end_factor=1.0, total_iters=w),
                                  S.LinearLR(o, start_factor=1.0, end_factor=ef, total_iters=dcy)],
                              milestones=[w])
    lrs, _ = series(mk, base)
    add(cid, "warmup_decay", {"base_lr": base, "start_factor": sf, "warmup_iters": w, "end_factor": ef,
                              "decay_iters": dcy}, lrs)

# OneCycleLR (total_steps 200: points 0..199)
for cid, mx, pct, cos, div, fdiv, three, bm, mm in [
        ("one_cycle/default", 0.1, 0.3, True, 25.0, 1e4, False, 0.85, 0.95),
        ("one_cycle/linear", 0.5, 0.25, False, 10.0, 100.0, False, 0.8, 0.9),
        ("one_cycle/three_phase", 0.2, 0.3, True, 25.0, 1e4, True, 0.85, 0.95),
        ("one_cycle/three_linear", 1.0, 0.4, False, 5.0, 1e3, True, 0.7, 0.99)]:
    def mk(o, mx=mx, pct=pct, cos=cos, div=div, fdiv=fdiv, three=three, bm=bm, mm=mm):
        return S.OneCycleLR(o, max_lr=mx, total_steps=POINTS, pct_start=pct,
                            anneal_strategy="cos" if cos else "linear", div_factor=div,
                            final_div_factor=fdiv, three_phase=three, base_momentum=bm, max_momentum=mm)
    lrs, moms = series(mk, 0.123, momentum=0.9, with_momentum=True)
    add(cid, "one_cycle", {"max_lr": mx, "total_steps": POINTS, "pct_start": pct, "anneal_cos": int(cos),
                           "div_factor": div, "final_div_factor": fdiv, "three_phase": int(three),
                           "base_momentum": bm, "max_momentum": mm}, lrs, moms)


# ReduceLROnPlateau: a metric that improves, stalls, improves again (fixed)
def metric_seq(kind):
    out = []
    for k in range(POINTS):
        if kind == 0:
            v = 1.0 / (1 + 0.05 * k) if k < 60 else (0.25 + 0.01 * math.sin(k) if k < 120 else 0.2 - 0.0001 * k)
        else:
            v = 0.5 + 0.4 * math.tanh((k - 30) / 20.0) + (0.02 * math.cos(3 * k) if k > 80 else 0.0)
        out.append(v)
    return out


for cid, base, mode, factor, pat, thr, tmode, cool, minlr, eps, mk in [
        ("plateau/min_rel", 0.1, "min", 0.1, 10, 1e-4, "rel", 0, 0.0, 1e-8, 0),
        ("plateau/min_abs_cooldown", 0.5, "min", 0.5, 3, 1e-3, "abs", 5, 0.001, 1e-8, 0),
        ("plateau/max_rel", 0.2, "max", 0.3, 5, 1e-2, "rel", 2, 0.0, 1e-8, 1),
        ("plateau/max_abs_minlr", 1.0, "max", 0.5, 0, 0.05, "abs", 0, 0.01, 1e-8, 1)]:
    metrics = metric_seq(mk)
    opt = new_opt(base)
    sch = S.ReduceLROnPlateau(opt, mode=mode, factor=factor, patience=pat, threshold=thr,
                              threshold_mode=tmode, cooldown=cool, min_lr=minlr, eps=eps)
    lrs = []
    for m in metrics:
        opt.step()
        sch.step(m)
        lrs.append(lr_of(opt))
    add(cid, "plateau", {"base_lr": base, "mode_max": int(mode == "max"), "factor": factor, "patience": pat,
                         "threshold": thr, "threshold_abs": int(tmode == "abs"), "cooldown": cool,
                         "min_lr": minlr, "eps": eps}, lrs, metrics=metrics)

doc = {
    "name": "lr_schedule",
    "function": "lr_schedule::*_step",
    "reference": "torch %s torch.optim.lr_scheduler (StepLR, ExponentialLR, CosineAnnealingLR, "
                 "CosineAnnealingWarmRestarts, LinearLR, SequentialLR of two LinearLR, OneCycleLR, "
                 "ReduceLROnPlateau) driving torch.optim.SGD" % torch.__version__,
    "generator": "tests/ml/oracle/gen_lr_schedule.py",
    "tolerance": {"kind": "close", "rel": hx(0.0), "abs": hx(1e-12), "note": "abs 1e-12 (the goal)"},
    "points": POINTS,
    "cases": cases,
}
with open(os.path.join(HERE, "lr_schedule.json"), "w", newline="\n") as f:
    json.dump(doc, f, indent=1)
    f.write("\n")

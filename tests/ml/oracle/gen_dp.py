"""Oracle for stdlib/dp_sgd.fd (aiml-roadmap AI61): tests/ml/oracle/dp_sgd.json.

DP-SGD as Opacus does it, and Opacus's RDP accountant.

Opacus is not installed on the machine that wrote this file, so the
reference below copies Opacus's code (opacus 1.x):
  - opacus/accountants/analysis/rdp.py: _log_add, _log_sub,
    _compute_log_a_for_int_alpha, _compute_log_a_for_frac_alpha, _log_erfc
    (log 2 + scipy.special.log_ndtr(-x sqrt 2)), _compute_rdp, compute_rdp,
    get_privacy_spent (eps = rdp - (log delta + log a)/(a - 1)
    + log((a - 1)/a), the minimum over the orders, NaN ignored);
  - opacus/accountants/rdp.py: RDPAccountant (history of
    (noise_multiplier, sample_rate, steps); the epsilon is the sum of the
    entries' RDP), DEFAULT_ALPHAS = [1 + x / 10.0 for x in range(1, 100)]
    + list(range(12, 64));
  - opacus/optimizers/optimizer.py DPOptimizer: per-sample clip factor
    (max_grad_norm / (per_sample_norm + 1e-6)).clamp(max=1), the clipped
    sum einsum("i,i...", factor, grad_sample), noise
    torch.normal(0, noise_multiplier * max_grad_norm), the "mean"
    reduction dividing by expected_batch_size.
When opacus is importable the script also runs Opacus itself and asserts it
agrees (it is not, here: the comparison is to the copied formulas).

The noise of the gradient case is a fixed vector z of standard normal draws
(numpy, seed 61); the noise added is noise_multiplier * max_grad_norm * z,
so the test computes exactly what this file does.
"""
import json
import math
import os
import struct

import numpy as np
import scipy
import torch
from scipy import special

torch.set_default_dtype(torch.float64)
HERE = os.path.dirname(os.path.abspath(__file__))


def hx(x):
    return struct.pack(">d", float(x)).hex()


# ---- opacus/accountants/analysis/rdp.py (copied) ----

def _log_add(logx, logy):
    a, b = min(logx, logy), max(logx, logy)
    if a == -np.inf:
        return b
    return math.log1p(math.exp(a - b)) + b


def _log_sub(logx, logy):
    if logx < logy:
        raise ValueError("The result of subtraction must be non-negative.")
    if logy == -np.inf:
        return logx
    if logx == logy:
        return -np.inf
    try:
        return math.log(math.expm1(logx - logy)) + logy
    except OverflowError:
        return logx


def _compute_log_a_for_int_alpha(q, sigma, alpha):
    log_a = -np.inf
    for i in range(alpha + 1):
        log_coef_i = (math.log(special.binom(alpha, i)) + i * math.log(q)
                      + (alpha - i) * math.log(1 - q))
        s = log_coef_i + (i * i - i) / (2 * (sigma ** 2))
        log_a = _log_add(log_a, s)
    return float(log_a)


def _log_erfc(x):
    return math.log(2) + special.log_ndtr(-x * 2 ** 0.5)


def _compute_log_a_for_frac_alpha(q, sigma, alpha):
    log_a0, log_a1 = -np.inf, -np.inf
    i = 0
    z0 = sigma ** 2 * math.log(1 / q - 1) + 0.5
    while True:
        coef = special.binom(alpha, i)
        log_coef = math.log(abs(coef))
        j = alpha - i
        log_t0 = log_coef + i * math.log(q) + j * math.log(1 - q)
        log_t1 = log_coef + j * math.log(q) + i * math.log(1 - q)
        log_e0 = math.log(0.5) + _log_erfc((i - z0) / (math.sqrt(2) * sigma))
        log_e1 = math.log(0.5) + _log_erfc((z0 - j) / (math.sqrt(2) * sigma))
        log_s0 = log_t0 + (i * i - i) / (2 * (sigma ** 2)) + log_e0
        log_s1 = log_t1 + (j * j - j) / (2 * (sigma ** 2)) + log_e1
        if coef > 0:
            log_a0 = _log_add(log_a0, log_s0)
            log_a1 = _log_add(log_a1, log_s1)
        else:
            log_a0 = _log_sub(log_a0, log_s0)
            log_a1 = _log_sub(log_a1, log_s1)
        i += 1
        if max(log_s0, log_s1) < -30:
            break
    return _log_add(log_a0, log_a1)


def _compute_log_a(q, sigma, alpha):
    if float(alpha).is_integer():
        return _compute_log_a_for_int_alpha(q, sigma, int(alpha))
    return _compute_log_a_for_frac_alpha(q, sigma, alpha)


def _compute_rdp(q, sigma, alpha):
    if q == 0:
        return 0
    if sigma == 0:
        return np.inf
    if q == 1.0:
        return alpha / (2 * sigma ** 2)
    if np.isinf(alpha):
        return np.inf
    return _compute_log_a(q, sigma, alpha) / (alpha - 1)


def compute_rdp(q, noise_multiplier, steps, orders):
    return np.array([_compute_rdp(q, noise_multiplier, o) for o in orders]) * steps


def get_privacy_spent(orders, rdp, delta):
    orders_vec = np.atleast_1d(orders)
    rdp_vec = np.atleast_1d(rdp)
    eps = (rdp_vec - (np.log(delta) + np.log(orders_vec)) / (orders_vec - 1)
           + np.log((orders_vec - 1) / orders_vec))
    if np.isnan(eps).all():
        return np.inf, np.nan
    idx = np.nanargmin(eps)
    return eps[idx], orders_vec[idx]


DEFAULT_ALPHAS = [1 + x / 10.0 for x in range(1, 100)] + list(range(12, 64))


def accountant_eps(history, delta):
    rdp = sum(compute_rdp(q, s, n, DEFAULT_ALPHAS) for (s, q, n) in history)
    return get_privacy_spent(DEFAULT_ALPHAS, rdp, delta)


try:
    import opacus  # noqa: F401
    from opacus.accountants import RDPAccountant
    HAVE_OPACUS = True
except ImportError:
    HAVE_OPACUS = False


def opacus_eps(history, delta):
    acc = RDPAccountant()
    acc.history = [(s, q, n) for (s, q, n) in history]
    return acc.get_epsilon(delta)


# ---- the cases ----

cases = []

# _compute_rdp at single orders: integer path, fractional path, q = 1
for (q, sigma, alpha) in [(0.01, 1.1, 2.0), (0.01, 1.1, 32), (0.01, 1.1, 1.5), (0.01, 1.1, 10.9),
                          (0.004, 0.8, 4.5), (0.1, 2.0, 63), (0.1, 2.0, 1.1), (1.0, 1.3, 5.5),
                          (0.02, 0.6, 2.7)]:
    v = _compute_rdp(q, sigma, alpha)
    cases.append({"id": "rdp/q%g_s%g_a%g" % (q, sigma, alpha), "kind": "rdp",
                  "q": hx(q), "sigma": hx(sigma), "alpha": hx(alpha), "rdp": hx(v)})

# accountant epsilons
eps_cases = [
    ("eps/mnist", [(1.1, 256 / 60000, 60 * 60000 // 256)], 1e-5),
    ("eps/q0.01_s1.0_1000", [(1.0, 0.01, 1000)], 1e-5),
    ("eps/q0.004_s0.8_250", [(0.8, 0.004, 250)], 1e-6),
    ("eps/q0.05_s2.0_10", [(2.0, 0.05, 10)], 1e-5),
    ("eps/q0.1_s0.7_1", [(0.7, 0.1, 1)], 1e-3),
    ("eps/q1_s5_3", [(5.0, 1.0, 3)], 1e-5),
    ("eps/two_entries", [(1.2, 0.02, 300), (0.9, 0.01, 200)], 1e-5),
]
for cid, hist, delta in eps_cases:
    e, best = accountant_eps(hist, delta)
    if HAVE_OPACUS:
        o = opacus_eps(hist, delta)
        assert abs(o - e) <= 1e-9, (cid, o, e)
    cases.append({"id": cid, "kind": "eps", "delta": hx(delta),
                  "history": [{"sigma": hx(s), "q": hx(q), "steps": n} for (s, q, n) in hist],
                  "eps": hx(e), "best_alpha": hx(best)})

# a budget: steps of (sigma, q) one at a time; the last step allowed is the
# last whose epsilon is <= target, the next one is refused
for cid, sigma, q, delta, target in [("budget/s1.0_q0.01_e1.2", 1.0, 0.01, 1e-5, 1.2),
                                     ("budget/s1.5_q0.02_e1", 1.5, 0.02, 1e-5, 1.0)]:
    n = 0
    while accountant_eps([(sigma, q, n + 1)], delta)[0] <= target:
        n += 1
        assert n < 100000
    e_last, _ = accountant_eps([(sigma, q, n)], delta)
    e_next, _ = accountant_eps([(sigma, q, n + 1)], delta)
    cases.append({"id": cid, "kind": "budget", "sigma": hx(sigma), "q": hx(q),
                  "delta": hx(delta), "target": hx(target), "allowed_steps": n,
                  "eps_last": hx(e_last), "eps_refused": hx(e_next)})

# DP-SGD step: 6 examples of 7 coordinates, Opacus's DPOptimizer arithmetic
rng = np.random.default_rng(61)
B, D = 6, 7
gs = rng.normal(0.0, 1.0, size=(B, D)) * np.array([[0.1], [1.0], [3.0], [0.05], [2.0], [0.0]])
C, sigma, ebs = 1.0, 1.1, 8
z = rng.normal(0.0, 1.0, size=D)
grad_sample = torch.tensor(gs)
per_param_norms = [grad_sample.reshape(len(grad_sample), -1).norm(2, dim=-1)]
per_sample_norms = torch.stack(per_param_norms, dim=1).norm(2, dim=1)
factor = (C / (per_sample_norms + 1e-6)).clamp(max=1.0)
summed = torch.einsum("i,i...", factor, grad_sample)
noise = sigma * C * torch.tensor(z)
grad = (summed + noise) / (ebs * 1)
cases.append({"id": "grad/6x7", "kind": "grad", "max_grad_norm": hx(C),
              "noise_multiplier": hx(sigma), "expected_batch_size": ebs,
              "rows": B, "cols": D,
              "grad_sample": [hx(x) for x in gs.reshape(-1)],
              "z": [hx(x) for x in z],
              "norms": [hx(x) for x in per_sample_norms.tolist()],
              "factors": [hx(x) for x in factor.tolist()],
              "summed": [hx(x) for x in summed.tolist()],
              "grad": [hx(x) for x in grad.tolist()],
              "tolerance": {"kind": "close", "rel": hx(1e-12), "abs": hx(1e-15),
                            "note": "rel 1e-12 (torch's norm and einsum add in their own order)"}})

ref = ("copied Opacus 1.x formulas (opacus not installed): scipy %s special.binom/log_ndtr, numpy %s, torch %s"
       % (scipy.__version__, np.__version__, torch.__version__))
if HAVE_OPACUS:
    ref = "opacus %s RDPAccountant and the copied formulas (asserted equal)" % opacus.__version__
doc = {
    "name": "dp_sgd",
    "function": "dp_sgd::*",
    "reference": ref,
    "generator": "tests/ml/oracle/gen_dp.py",
    "tolerance": {"kind": "close", "rel": hx(0.0), "abs": hx(1e-6), "note": "abs 1e-6 (the goal)"},
    "cases": cases,
}
with open(os.path.join(HERE, "dp_sgd.json"), "w", newline="\n") as f:
    json.dump(doc, f, indent=1)
    f.write("\n")
for c in cases:
    if c["kind"] in ("eps", "budget"):
        print(c["id"], {k: (struct.unpack(">d", bytes.fromhex(v))[0] if isinstance(v, str) and len(v) == 16 else v)
                        for k, v in c.items() if k in ("eps", "best_alpha", "allowed_steps", "eps_last", "eps_refused")})

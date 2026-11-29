#!/usr/bin/env python3
"""Writes tests/ml/oracle/tensor_print.json: the text of printed tensors
(aiml-roadmap AI56), made by PyTorch.

Each case is a float64 tensor, print options and the text Fides's
tensor printer must produce: PyTorch's str(t) with two changes
(docs/stdlib/tensor-printing.md):
  - the suffix `dtype=torch.float64` is `dtype=f64` and always printed;
  - `shape=(d0, d1, ...)` comes before it, always; it replaces the
    `size=(...)` suffix torch adds to an empty tensor that is not 1-d and
    when edgeitems is 0.
The text is torch's own _tensor_str (the body) and _add_suffixes (the
suffixes, wrapped at linewidth as torch wraps them). The generator also
checks that the same two functions with torch's own suffixes give exactly
str(t), so the body is the one torch prints.

A tensor is {"shape", "data": [hex...]} or, for the big summarized ones,
{"shape", "gen": {a, b, m, c, k}}: element i is (((i*a+b) % m) - c) * 2^-k.

Calls (the test's "call" field):
  "fmt"    __tensor_fmt(t) with the default options
  "set"    tensor_set_printoptions(opts...), __tensor_fmt(t), then reset
  "format" tensor_format(t, opts...) (the current options untouched)

Deterministic: numpy default_rng with fixed seeds. Usage:
  python tests/ml/oracle/gen_tensor_print.py
"""
import json
import math
import os
import struct

import numpy as np
import torch
from torch import _tensor_str as ts

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "tensor_print.json")

DEFAULT = {"precision": 4, "threshold": 1000, "edgeitems": 3, "linewidth": 80, "sci_mode": 0}


def hexf(x):
    return struct.pack(">d", float(x)).hex()


def sci_opt(m):
    return {0: None, 1: True, 2: False}[m]


def torch_text(t, o):
    """(Fides text, torch str(t)) under the options o."""
    with ts.printoptions(precision=o["precision"], threshold=o["threshold"],
                         edgeitems=o["edgeitems"], linewidth=o["linewidth"],
                         sci_mode=sci_opt(o["sci_mode"])):
        indent = len("tensor(")
        body = ts._tensor_str(t, indent)
        shape = "shape=" + str(tuple(t.shape))
        want = ts._add_suffixes("tensor(" + body, [shape, "dtype=f64"], indent, False)
        # torch's own suffixes, to check the body against str(t)
        own = []
        if t.numel() == 0:
            if t.dim() != 1:
                own.append("size=" + str(tuple(t.shape)))
        elif not o["edgeitems"]:
            own.append("size=" + str(tuple(t.shape)))
        own.append("dtype=torch.float64")
        mine = ts._add_suffixes("tensor(" + body, own, indent, False)
        real = str(t)
    assert mine == real, (mine, real)
    return want, real


def main():
    cases = []

    def add(cid, arr, call="fmt", gen=None, **opts):
        o = dict(DEFAULT)
        o.update(opts)
        a = np.asarray(arr, dtype=np.float64)
        t = torch.tensor(a, dtype=torch.float64)
        want, real = torch_text(t, o)
        if gen is None:
            tj = {"shape": list(a.shape), "data": [hexf(x) for x in a.reshape(-1)]}
        else:
            tj = {"shape": list(a.shape), "gen": gen}
        cases.append({"id": cid, "call": call, "opts": o, "t": tj, "want": want})

    def lcg(shape, a, b, m, c, k):
        """A big tensor written as its formula, not its data (the test
        builds it the same way): element i is (((i*a + b) % m) - c) * 2^-k,
        exact in binary64."""
        n = int(np.prod(shape))
        ints = [((i * a + b) % m) - c for i in range(n)]
        arr = np.array([float(x) * 2.0 ** -k for x in ints], dtype=np.float64).reshape(shape)
        return arr, {"a": a, "b": b, "m": m, "c": c, "k": k}

    rng = np.random.default_rng(56)

    # 1-d .. 4-d
    add("1d/small", [1.5, -2.25, 3.125])
    add("2d/basic", rng.standard_normal((2, 3)))
    add("3d/2x3x4", rng.standard_normal((2, 3, 4)))
    add("4d/2x2x2x3", rng.standard_normal((2, 2, 2, 3)))
    # integral values (int mode: `1.`), mixed signs, -0.0
    add("int/2x2", [[1.0, 2.0], [3.0, 4.0]])
    add("int/mixed_signs", [-0.0, 7.0, -12.0, 300.0, 0.0])
    add("mixed/signs", [[0.5, -0.125, 2.0], [-3.75, 0.0, 1.0625]])
    # sci mode chosen automatically: tiny, huge, max/min > 1000
    add("sci/tiny", [1.0e-5, 2.5e-6, -3.0e-7])
    add("sci/huge", [1.5e9, -2.0e10, 3.0e8])
    add("sci/ratio_int", [1.0, 2000.0, -3.0])
    add("sci/extremes", [1.0e-300, 1.0e300, -5.0e-310, 1.0])
    # nan / inf
    add("nonfinite/mixed", [1.5, float("nan"), float("inf"), -float("inf"), 0.0])
    add("nonfinite/only", [float("nan"), float("inf"), -float("inf")])
    add("nonfinite/int", [[1.0, float("nan")], [-float("inf"), 20.0]])
    add("zeros/2x3", np.zeros((2, 3)))
    # long rows that wrap at linewidth (the suffix wraps too)
    add("wrap/1d_30", rng.standard_normal(30) * 10.0)
    add("wrap/2d_3x15", rng.standard_normal((3, 15)))
    # summarized past the threshold (edgeitems per axis)
    arr, g = lcg((1200,), 1, 0, 100000, 0, 1)
    add("summary/1d_1200", arr, gen=g)
    arr, g = lcg((40, 40), 7919, 13, 2001, 1000, 10)
    add("summary/2d_40x40", arr, gen=g)
    arr, g = lcg((14, 2, 40), 104729, 5, 4099, 2049, 3)
    add("summary/3d_14x2x40", arr, gen=g)
    # print options through tensor_set_printoptions
    add("opts/precision2", rng.standard_normal((2, 3)), call="set", precision=2)
    add("opts/precision8", rng.standard_normal((2, 3)), call="set", precision=8)
    add("opts/sci_on", [[0.5, 1.25], [-3.0, 100.0]], call="set", sci_mode=1)
    add("opts/sci_off", [1.0e10, 1.0e-6, -2.5], call="set", sci_mode=2)
    # explicit options through tensor_format
    add("format/edge2_line40", rng.standard_normal((8, 8)), call="format",
        threshold=10, edgeitems=2, linewidth=40)
    add("format/ties_p1", [0.25, 0.75, 1.25, 0.35, 0.45, -0.05, 2.675], call="format", precision=1)
    add("format/edge0", np.arange(20, dtype=np.float64), call="format", threshold=5, edgeitems=0)
    # empty and 0-d
    add("empty/0", np.zeros((0,)))
    add("empty/2x0", np.zeros((2, 0)))
    add("scalar/0d", np.float64(3.25))

    doc = {
        "name": "tensor_print",
        "function": "tensor::__tensor_fmt, tensor::tensor_format, tensor::tensor_set_printoptions",
        "reference": "torch %s _tensor_str/_add_suffixes on float64; suffixes shape=(..), dtype=f64"
                     % torch.__version__.split("+")[0],
        "generator": "tests/ml/oracle/gen_tensor_print.py",
        "tolerance": {"kind": "exact"},
        "cases": cases,
    }
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    print("wrote %s: %d cases" % (OUT, len(cases)))


if __name__ == "__main__":
    main()

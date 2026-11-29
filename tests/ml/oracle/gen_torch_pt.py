#!/usr/bin/env python3
"""Fixtures and oracle for stdlib/torch_pt.fd (aiml-roadmap AI34).

Writes, from the repository root:

  tests/ml/data/torch_pt/<name>.pt   files saved by torch.save (PyTorch 2.x
      zip format, pickle protocol 2):
        mlp_state.pt    an MLP's state_dict (an OrderedDict with _metadata)
        mixed.pt        a dict of nested lists, tuples, dicts, str, int,
                        float, bool, None, and tensors of every common dtype
                        (float64, float16, bfloat16, int64, int32, int16,
                        int8, uint8, bool, complex64), 0-d and empty ones,
                        non-contiguous views (a transpose, a slice with a
                        storage offset, an expand with stride 0) and two
                        tensors sharing one storage
        params.pt       a list of nn.Parameter and a tuple
        checkpoint.pt   {"model", "optim" (Adam's state_dict after a step:
                        int keys, param_groups), "epoch", "loss", "name"}
        conv_state.pt   a small CNN's state_dict (Conv2d, BatchNorm2d with
                        its num_batches_tracked, Linear)
      and files that must be refused:
        evil_system.pt  a torch zip whose data.pkl calls os.system (REDUCE of
                        GLOBAL 'os system'); nothing runs it here
        evil_class.pt   an instance of a class of the saving script
                        (GLOBAL '__main__ Point', NEWOBJ/BUILD)
        evil_eval.pt    builtins.eval on a string
  tests/ml/oracle/torch_pt.json   per good file: the canonical text of what
      torch.load(weights_only=True) gives and, for each tensor in that walk,
      its element count, a 64-bit hash of its values in row-major order
      (floats as f64 bits, ints as int64, bools 0/1, complex as real then
      imaginary) and its first four words; per bad file the global it must
      be refused for (torch.load(weights_only=True) refuses each of them).

Canonical text (torch_pt.fd pt_value_text): `N`, `T`, `F`, `i:<n>`,
`f:<hex of the f64>`, `s:<hex of the UTF-8>`, `b:<hex>`, `(a,b)`, `[a,b]`,
`{k:v,...}` (in order), a tensor `t:<dtype>:<sizes>:<strides>:<offset>:<rg>`
and a Parameter the same with `P` in front.

Deterministic: fixed seeds, and the zip entries of torch.save carry no
date. Needs torch.

    python tests/ml/oracle/gen_torch_pt.py
"""

import collections
import hashlib
import io
import json
import os
import pickle
import struct
import zipfile

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
DATA = "tests/ml/data/torch_pt"
GEN = "tests/ml/oracle/gen_torch_pt.py"
MASK = (1 << 64) - 1


def p(name):
    return os.path.join(ROOT, DATA, name)


def f64hex(x):
    return struct.pack(">d", float(x)).hex()


def words_of(t):
    t = t.detach().contiguous()
    if t.dtype.is_complex:
        a = torch.view_as_real(t).to(torch.float64).reshape(-1).numpy()
        return a.view(np.uint64).tolist()
    if t.dtype.is_floating_point:
        return t.to(torch.float64).reshape(-1).numpy().view(np.uint64).tolist()
    if t.dtype == torch.bool:
        return [1 if x else 0 for x in t.reshape(-1).tolist()]
    return [int(x) & MASK for x in t.to(torch.int64).reshape(-1).tolist()]


def hash_words(ws):
    h = 0xCBF29CE484222325
    for w in ws:
        h = ((h ^ (int(w) & MASK)) * 0x100000001B3) & MASK
    return "%016x" % h


def text(v, tensors):
    if v is None:
        return "N"
    if v is True:
        return "T"
    if v is False:
        return "F"
    if isinstance(v, int):
        return "i:%d" % v
    if isinstance(v, float):
        return "f:" + f64hex(v)
    if isinstance(v, str):
        return "s:" + v.encode("utf-8").hex()
    if isinstance(v, bytes):
        return "b:" + v.hex()
    if isinstance(v, tuple):
        return "(" + ",".join(text(x, tensors) for x in v) + ")"
    if isinstance(v, list):
        return "[" + ",".join(text(x, tensors) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ",".join(text(k, tensors) + ":" + text(x, tensors) for k, x in v.items()) + "}"
    if isinstance(v, torch.Tensor):
        ws = words_of(v)
        tensors.append({"count": int(v.numel()), "hash": hash_words(ws),
                        "first": ["%016x" % (w & MASK) for w in ws[:4]]})
        s = "t:%s:%s:%s:%d:%d" % (str(v.dtype).replace("torch.", ""),
                                  ",".join(str(x) for x in v.shape),
                                  ",".join(str(x) for x in v.stride()),
                                  v.storage_offset(), 1 if v.requires_grad else 0)
        if isinstance(v, torch.nn.Parameter):
            return "P" + s
        return s
    raise TypeError(type(v))


class Point:
    def __init__(self, x):
        self.x = x


class RunsSystem:
    def __reduce__(self):
        return (os.system, ("echo pwned",))


def zip_with_pickle(name, pkl):
    """A torch-style zip whose data.pkl is `pkl` (stored, as torch.save)."""
    stem = os.path.splitext(name)[0]
    with zipfile.ZipFile(p(name), "w", compression=zipfile.ZIP_STORED) as z:
        for fn, data in [("data.pkl", pkl), ("byteorder", b"little"), ("version", b"3\n")]:
            zi = zipfile.ZipInfo(stem + "/" + fn, date_time=(1980, 1, 1, 0, 0, 0))
            z.writestr(zi, data)


def main():
    os.makedirs(p(""), exist_ok=True)
    torch.manual_seed(34)
    good = []

    mlp = torch.nn.Sequential(torch.nn.Linear(6, 5), torch.nn.ReLU(), torch.nn.Linear(5, 3))
    torch.save(mlp.state_dict(), p("mlp_state.pt"))
    good.append("mlp_state.pt")

    base = torch.randn(4, 6, dtype=torch.float32)
    shared = torch.arange(10, dtype=torch.int64)
    mixed = {
        "none": None, "t": True, "f": False, "int": -12345678901, "float": 0.1, "str": "héllo",
        "bytes": b"\x00\xff", "list": [1, [2, [3, "x"]], (4.5, None)], "tuple": (1,), "empty": [],
        "nested": {"a": {"b": {"c": 3}}, 7: "int key"},
        "f64": torch.randn(3, 2, dtype=torch.float64),
        "f16": torch.tensor([1.0, -2.0, 65504.0, 6e-8], dtype=torch.float16),
        "bf16": torch.tensor([1.0, -3.5, 1e30], dtype=torch.bfloat16),
        "i64": torch.tensor([-(2 ** 62), 0, 2 ** 62], dtype=torch.int64),
        "i32": torch.tensor([[-7, 8], [9, -10]], dtype=torch.int32),
        "i16": torch.tensor([-32768, 32767], dtype=torch.int16),
        "i8": torch.tensor([-128, 127], dtype=torch.int8),
        "u8": torch.tensor([0, 255], dtype=torch.uint8),
        "bool": torch.tensor([True, False, True]),
        "c64": torch.tensor([1 + 2j, -3.5j], dtype=torch.complex64),
        "scalar": torch.tensor(2.5),
        "empty_t": torch.zeros(0, 3),
        "transposed": base.t(),
        "sliced": base[1:3, 2:5],
        "expanded": torch.tensor([1.0, 2.0]).reshape(2, 1).expand(2, 3),
        "share_a": shared[2:6],
        "share_b": shared[5:],
    }
    torch.save(mixed, p("mixed.pt"))
    good.append("mixed.pt")

    params = [torch.nn.Parameter(torch.randn(2, 3)), torch.nn.Parameter(torch.ones(4), requires_grad=False),
              (torch.randn(2), "tag")]
    torch.save(params, p("params.pt"))
    good.append("params.pt")

    model = torch.nn.Sequential(torch.nn.Linear(3, 2))
    opt = torch.optim.Adam(model.parameters(), lr=0.01)
    model(torch.randn(4, 3)).sum().backward()
    opt.step()
    torch.save({"model": model.state_dict(), "optim": opt.state_dict(), "epoch": 3, "loss": 0.25,
                "name": "run"}, p("checkpoint.pt"))
    good.append("checkpoint.pt")

    cnn = torch.nn.Sequential(torch.nn.Conv2d(1, 2, 3), torch.nn.BatchNorm2d(2), torch.nn.Flatten(),
                              torch.nn.Linear(2 * 2 * 2, 2))
    cnn.train()
    cnn(torch.randn(2, 1, 4, 4))
    torch.save(cnn.state_dict(), p("conv_state.pt"))
    good.append("conv_state.pt")

    # refused: the global each file must be refused for
    bad = []
    buf = io.BytesIO()
    pickle.Pickler(buf, protocol=2).dump(RunsSystem())
    pk = buf.getvalue()
    # the module of os.system is 'nt' on Windows and 'posix' elsewhere: write 'os system'
    pk = pk.replace(b"cnt\nsystem\n", b"cos\nsystem\n").replace(b"cposix\nsystem\n", b"cos\nsystem\n")
    zip_with_pickle("evil_system.pt", pk)
    bad.append({"id": "evil_system.pt", "global": "os system"})
    torch.save(Point(3), p("evil_class.pt"))
    bad.append({"id": "evil_class.pt", "global": "__main__ Point"})
    pk = b"\x80\x02cbuiltins\neval\nq\x00X\x07\x00\x00\x00print()q\x01\x85q\x02Rq\x03."
    zip_with_pickle("evil_eval.pt", pk)
    bad.append({"id": "evil_eval.pt", "global": "builtins eval"})
    for b in bad:
        try:
            torch.load(p(b["id"]), weights_only=True)
            raise AssertionError(b["id"] + " was loaded by torch.load(weights_only=True)")
        except pickle.UnpicklingError:
            pass

    cases = []
    for name in good:
        obj = torch.load(p(name), weights_only=True)
        tensors = []
        t = text(obj, tensors)
        raw = open(p(name), "rb").read()
        cases.append({"id": name, "file": DATA + "/" + name, "sha256": hashlib.sha256(raw).hexdigest(),
                      "text": t, "tensors": tensors})
    for b in bad:
        raw = open(p(b["id"]), "rb").read()
        cases.append({"id": b["id"], "file": DATA + "/" + b["id"], "sha256": hashlib.sha256(raw).hexdigest(),
                      "refused": b["global"]})
    doc = {
        "name": "torch_pt",
        "function": "torch_pt::pt_load",
        "reference": "torch %s torch.load(weights_only=True)" % torch.__version__,
        "generator": GEN,
        "tolerance": {"kind": "exact"},
        "cases": cases,
    }
    with open(os.path.join(HERE, "torch_pt.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    tot = sum(os.path.getsize(p(n)) for n in os.listdir(p("")))
    print("wrote %d cases; %s holds %d bytes" % (len(cases), DATA, tot))


if __name__ == "__main__":
    main()

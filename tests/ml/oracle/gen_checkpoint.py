"""Oracle for stdlib/checkpoint.fd (aiml-roadmap AI77): tests/ml/oracle/checkpoint_files.json.

Checkpoint files written by Python's safetensors (safetensors.numpy.save,
the library PyTorch's save_file uses), as hex, with what reading each
must give:
  v1        a version 1 checkpoint in checkpoint.fd's layout: parameters
            "param/<name>" (F64, and one F32 that reads widened), a stream
            "stream/<name>" I64 [key, counter], a state "state/<name>" I64,
            metadata format / version / step / config;
  v0        a file of weights only (no metadata): version 0, converted (its
            tensors are the parameters; F32 and BF16 widen exactly);
  v7        format fides-checkpoint, version 7: refused, the error naming
            version 7;
  foreign   another format in the metadata: refused, the error naming it.
"""
import json
import os
import struct

import ml_dtypes
import numpy as np
from safetensors.numpy import save

HERE = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(77)


def hx(x):
    return struct.pack(">d", float(x)).hex()


def hv(a):
    return [hx(x) for x in np.asarray(a, dtype=np.float64).reshape(-1)]


def gen():
    w = rng.standard_normal((2, 3))
    b32 = rng.standard_normal(3).astype(np.float32)
    stream = np.array([-7046029254386353131, 12], dtype=np.int64)
    order = np.array([3, 0, 2, 1], dtype=np.int64)
    meta = {"format": "fides-checkpoint", "version": "1", "step": "42", "config": "{\"seed\":5}"}
    v1 = save({"param/w": w, "param/b": b32, "stream/dropout": stream, "state/order": order}, metadata=meta)
    emb = rng.standard_normal((2, 2)).astype(np.float32)
    bias = np.array([0.5, -1.25], dtype=np.float32).astype(ml_dtypes.bfloat16)
    v0 = save({"embed.weight": emb, "embed.bias": bias.view(np.uint16)})
    # safetensors.numpy cannot store bfloat16: write it as BF16 by hand below
    v0 = bytearray(v0)
    hlen = struct.unpack("<Q", bytes(v0[:8]))[0]
    header = json.loads(bytes(v0[8:8 + hlen]))
    header["embed.bias"]["dtype"] = "BF16"
    hb = json.dumps(header, separators=(",", ":")).encode()
    hb += b" " * ((8 - len(hb) % 8) % 8)
    v0 = struct.pack("<Q", len(hb)) + hb + bytes(v0[8 + hlen:])
    v7 = save({"param/w": w}, metadata={"format": "fides-checkpoint", "version": "7", "step": "1", "config": ""})
    foreign = save({"param/w": w}, metadata={"format": "pytorch-lightning", "version": "1"})
    files = [
        {"id": "file/v1", "hex": v1.hex(), "ok": 1, "version": 1, "step": 42, "config": "{\"seed\":5}",
         "params": [{"name": "w", "shape": [2, 3], "data": hv(w)}, {"name": "b", "shape": [3], "data": hv(b32.astype(np.float64))}],
         "stream": [int(stream[0]), int(stream[1])], "order": [int(x) for x in order]},
        {"id": "file/v0", "hex": v0.hex(), "ok": 1, "version": 0, "step": 0, "config": "",
         "params": [{"name": "embed.weight", "shape": [2, 2], "data": hv(emb.astype(np.float64))},
                    {"name": "embed.bias", "shape": [2], "data": hv(bias.astype(np.float64))}]},
        {"id": "file/v7", "hex": v7.hex(), "ok": 0, "err_has": "version 7"},
        {"id": "file/foreign", "hex": foreign.hex(), "ok": 0, "err_has": "pytorch-lightning"},
    ]
    obj = {"name": "checkpoint_files", "function": "checkpoint::ckpt_load, ckpt_param, ckpt_get_stream, ckpt_get_i64s",
           "reference": "files written by safetensors (Python) %s" % __import__("safetensors").__version__,
           "generator": "tests/ml/oracle/gen_checkpoint.py", "tolerance": {"kind": "exact"}, "cases": files}
    path = os.path.join(HERE, "checkpoint_files.json")
    with open(path, "w", newline="\n") as f:
        json.dump(obj, f, separators=(",", ":"))
        f.write("\n")
    print("wrote", path, os.path.getsize(path), "bytes")


if __name__ == "__main__":
    gen()

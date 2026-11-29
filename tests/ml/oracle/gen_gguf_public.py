#!/usr/bin/env python3
"""Oracle for three public GGUF files read by stdlib/gguf.fd (aiml-roadmap AI27).

    python tests/ml/oracle/gen_gguf_public.py <dir>

<dir> holds the files below, from the ggml-org/models repository on Hugging
Face (https://huggingface.co/ggml-org/models/resolve/main/tinyllamas/<name>);
they are not in the tree (46 MB). This script checks each against its pinned
sha256 and writes tests/ml/oracle/gguf_public.json: per file every key (its
type path as gguf.GGUFReader gives it, and a 64-bit hash of the canonical
text of its leaves, the text itself when short) and every tensor (dims,
type, offset, count, and a 64-bit hash of its values as
gguf.quants.dequantize gives them, with the first eight). The check is
tests/ml/gguf_public.fd (not run by check.sh):

    fid emit tests/ml/gguf_public.fd -o gp.exe && ./gp.exe <dir>
"""

import hashlib
import json
import os
import struct
import sys

import numpy as np
import gguf
from gguf import GGUFValueType as V

HERE = os.path.dirname(os.path.abspath(__file__))
MASK = (1 << 64) - 1

FILES = {
    "stories260K.gguf": "270cba1bd5109f42d03350f60406024560464db173c0e387d91f0426d3bd256d",
    "stories15M-q4_0.gguf": "66967fbece6dbe97886593fdbb73589584927e29119ec31f08090732d1861739",
    "stories15M-q8_0.gguf": "2eda49203f2f044f3dddf29a7dd7cc861ef5a0340f518a19613d73ba6d9c06b6",
}


def f64hex(x):
    return struct.pack(">d", float(x)).hex()


def leaf_text(v, t):
    if t == V.STRING:
        b = v.encode("utf-8") if isinstance(v, str) else bytes(v)
        return "s:" + b.hex()
    if t == V.BOOL:
        return "b:1" if v else "b:0"
    if t == V.FLOAT32:
        return "f:" + f64hex(np.float32(v))
    if t == V.FLOAT64:
        return "f:" + f64hex(v)
    return "i:%d" % int(v)


def hash_bytes(b):
    h = 0xCBF29CE484222325
    for x in b:
        h = ((h ^ x) * 0x100000001B3) & MASK
    return "%016x" % h


def hash_words(ws):
    h = 0xCBF29CE484222325
    for w in ws:
        h = ((h ^ int(w)) * 0x100000001B3) & MASK
    return "%016x" % h


def main():
    d = sys.argv[1]
    cases = []
    for name, sha in FILES.items():
        path = os.path.join(d, name)
        raw = open(path, "rb").read()
        assert hashlib.sha256(raw).hexdigest() == sha, name
        r = gguf.GGUFReader(path)
        kvs = []
        for field in r.fields.values():
            if field.name.startswith("GGUF."):
                continue
            main_t = field.types[0]
            if main_t == V.ARRAY:
                lt = field.types[-1]
                text = ",".join(leaf_text(x, lt) for x in field.contents())
            else:
                text = leaf_text(field.contents(), main_t)
            e = {"key": field.name, "types": [int(t) for t in field.types],
                 "hash": hash_bytes(text.encode("ascii"))}
            if len(text) <= 200:
                e["leaves"] = text
            kvs.append(e)
        ts = []
        for t in r.tensors:
            vals = gguf.quants.dequantize(t.data, t.tensor_type).astype(np.float32).reshape(-1)
            bits = vals.view(np.uint32).tolist()
            ts.append({"name": t.name, "dims": [int(x) for x in t.shape], "type": int(t.tensor_type),
                       "offset": int(t.data_offset) - int(r.data_offset), "count": int(vals.size),
                       "hash": hash_words(bits), "first": [f64hex(v) for v in vals[:8]]})
        cases.append({"id": name, "sha256": sha, "size": len(raw), "data_offset": int(r.data_offset),
                      "kvs": kvs, "tensors": ts})
        print(name, len(kvs), "keys", len(ts), "tensors")
    doc = {"name": "gguf_public", "function": "gguf::gguf_open",
           "reference": "gguf %s GGUFReader and quants.dequantize" % "0.19.0",
           "generator": "tests/ml/oracle/gen_gguf_public.py", "tolerance": {"kind": "exact"}, "cases": cases}
    with open(os.path.join(HERE, "gguf_public.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()

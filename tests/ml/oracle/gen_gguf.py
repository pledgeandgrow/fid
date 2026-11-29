#!/usr/bin/env python3
"""Fixtures and oracle for stdlib/gguf.fd (aiml-roadmap AI27).

Writes, from the repository root:

  tests/ml/data/gguf/<name>.gguf   five GGUF version 3 files written by the
      `gguf` package's GGUFWriter, one per family of dtypes:
        float.gguf    F32, F16, BF16, F64, I8, I16, I32, I64, and metadata
                      of every value type: each scalar type, strings (empty,
                      UTF-8), arrays of every type, nested arrays
        q8.gguf       Q8_0, Q8_1 (alignment 64)
        q45.gguf      Q4_0, Q4_1, Q5_0, Q5_1
        k_a.gguf      Q2_K, Q3_K, Q4_K
        k_b.gguf      Q5_K, Q6_K, Q8_K
  tests/ml/oracle/gguf.json   one case per file: its sha256, version, alignment, the
      metadata as gguf.GGUFReader reads it (the type list and the leaves,
      flattened as the reader flattens nested arrays) and as the generator
      wrote it (the tree), and per tensor: the name, dims (ne order), type,
      offset, element count, and the dequantized f32 values from
      gguf.quants.dequantize: their count, a 64-bit hash of the f32 bits
      (h = (h ^ bits) * 0x100000001b3 mod 2^64 from 0xcbf29ce484222325, in
      storage order) and the first 8 values.

Quantized tensors are random block bytes with sane scale fields (f16 values
of random sign and size, a zero scale and a subnormal one among them),
written raw. Q8_1 and Q8_K have no dequantizer in the gguf package: their values are
computed here, in float32 as ggml does, from ggml's block_q8_1 (f16 d, f16
s, 32 int8: 36 bytes, the layout llama.cpp writes; gguf's size table still
gives the old 40-byte block) and block_q8_K (f32 d, 256 int8, 16 int16).

Deterministic (fixed seeds). Needs numpy and gguf (pip install gguf).

    python tests/ml/oracle/gen_gguf.py
"""

import hashlib
import json
import os
import struct

import numpy as np
import gguf
from gguf import GGMLQuantizationType as Q
from gguf import GGUFValueType as V

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
DATA = "tests/ml/data/gguf"
GEN = "tests/ml/oracle/gen_gguf.py"

MASK = (1 << 64) - 1


def f64hex(x):
    return struct.pack(">d", float(x)).hex()


def fhash(vals):
    bits = np.asarray(vals, dtype=np.float32).reshape(-1).view(np.uint32)
    h = 0xCBF29CE484222325
    for b in bits.tolist():
        h = ((h ^ b) * 0x100000001B3) & MASK
    return "%016x" % h


def leaf_text(v, t):
    """The canonical text of one metadata leaf (gguf.fd's gguf_leaf_text)."""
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


def tree_text(v, t, sub=None):
    """The canonical text of a value as written: arrays as a<type>[...]."""
    if t == V.ARRAY:
        st = sub
        if st is None:
            st = V.get_type(v[0])
        inner = []
        for x in v:
            if st == V.ARRAY:
                inner.append(tree_text(x, V.ARRAY))
            else:
                inner.append(leaf_text(x, st))
        return "a%d[" % int(st) + ",".join(inner) + "]"
    return leaf_text(v, t)


rng = np.random.RandomState(27)


def f16_scale(k):
    """A sane f16 scale: random magnitude, sign; 0 and a subnormal at fixed k."""
    if k == 1:
        return 0.0
    if k == 2:
        return float(np.float16(3.0e-6))   # subnormal in f16
    return float(np.float16(rng.uniform(0.001, 2.0) * (1 if rng.rand() < 0.7 else -1)))


def put16(buf, off, x):
    buf[off:off + 2] = np.frombuffer(np.float16(x).tobytes(), dtype=np.uint8)


def quant_blocks(qt, nblocks):
    """Random blocks of type qt with every scale field set to a sane f16."""
    bsize = 36 if qt == Q.Q8_1 else gguf.GGML_QUANT_SIZES[qt][1]
    raw = rng.randint(0, 256, size=(nblocks, bsize)).astype(np.uint8)
    for k in range(nblocks):
        b = raw[k]
        if qt in (Q.Q4_0, Q.Q5_0, Q.Q8_0):
            put16(b, 0, f16_scale(k))
        elif qt in (Q.Q4_1, Q.Q5_1, Q.Q8_1):
            put16(b, 0, f16_scale(k))
            put16(b, 2, f16_scale(k + 5))
        elif qt == Q.Q2_K:
            put16(b, 80, f16_scale(k))
            put16(b, 82, f16_scale(k + 5))
        elif qt == Q.Q3_K:
            put16(b, 108, f16_scale(k))
        elif qt in (Q.Q4_K, Q.Q5_K):
            put16(b, 0, f16_scale(k))
            put16(b, 2, f16_scale(k + 5))
        elif qt == Q.Q6_K:
            put16(b, 208, f16_scale(k))
        elif qt == Q.Q8_K:
            b[0:4] = np.frombuffer(np.float32(rng.uniform(-1, 1) * 0.01 if k != 1 else 0.0).tobytes(), dtype=np.uint8)
            # bsums: the sums of 16 qs each, as llama.cpp writes them
            qs = b[4:260].view(np.int8).astype(np.int32)
            sums = qs.reshape(16, 16).sum(axis=1).astype(np.int16)
            b[260:292] = np.frombuffer(sums.tobytes(), dtype=np.uint8)
    return raw


def deq_q8_1(raw):
    d = raw[:, 0:2].copy().view(np.float16).astype(np.float32)
    qs = raw[:, 4:36].copy().view(np.int8).astype(np.float32)
    return (qs * d).reshape(-1)


def deq_q8_k(raw):
    # ggml's block_q8_K: f32 d, 256 int8, 16 int16 sums (unused here);
    # d * q in float32, as ggml's dequantize_row_q8_K
    d = raw[:, 0:4].copy().view(np.float32)
    qs = raw[:, 4:260].copy().view(np.int8).astype(np.float32)
    return (qs * d).reshape(-1)


def write_file(name, spec_kv, tensors, alignment=None):
    """tensors: list of (name, ne list, qtype, raw uint8 bytes or ndarray)."""
    path = os.path.join(ROOT, DATA, name)
    w = gguf.GGUFWriter(path, "fides-test")
    if alignment is not None:
        w.add_uint32("general.alignment", alignment)
        w.data_alignment = alignment
    for (k, v, t, sub) in spec_kv:
        w.add_key_value(k, v, t, sub_type=sub)
    for (tn, ne, qt, data) in tensors:
        if qt in (Q.F32, Q.F16, Q.F64, Q.I8, Q.I16, Q.I32, Q.I64):
            w.add_tensor(tn, data)
        else:
            # int8 view: the writer takes raw_shape as the element shape then
            # (a uint8 array's shape would be read as bytes per row)
            w.add_tensor(tn, np.asarray(data, dtype=np.uint8).view(np.int8), raw_shape=list(reversed(ne)), raw_dtype=qt)
    w.write_header_to_file()
    w.write_kv_data_to_file()
    w.write_tensors_to_file()
    w.close()
    return path


def oracle_for(name, spec_kv, tensors, alignment):
    path = os.path.join(ROOT, DATA, name)
    raw = open(path, "rb").read()
    r = gguf.GGUFReader(path)
    kvs = []
    written = {k: (v, t, sub) for (k, v, t, sub) in spec_kv}
    for field in r.fields.values():
        if field.name.startswith("GGUF."):
            continue   # the reader's own pseudo-fields (version, counts)
        types = [int(t) for t in field.types]
        main = field.types[0]
        if main == V.ARRAY:
            leaves = field.contents()
            lt = field.types[-1]
            ltext = ",".join(leaf_text(x, lt) for x in leaves)
        else:
            ltext = leaf_text(field.contents(), main)
        e = {"key": field.name, "types": types, "leaves": ltext}
        if field.name in written:
            v, t, sub = written[field.name]
            e["tree"] = tree_text(v, t, sub)
        elif field.name == "general.alignment":
            e["tree"] = leaf_text(alignment, V.UINT32)
        elif field.name == "general.architecture":
            e["tree"] = leaf_text("fides-test", V.STRING)
        kvs.append(e)
    by_name = {t.name: t for t in r.tensors}
    ts = []
    for (tn, ne, qt, data) in tensors:
        t = by_name[tn]
        if qt == Q.Q8_1:
            vals = deq_q8_1(np.asarray(data, dtype=np.uint8).reshape(-1, 36))
        elif qt == Q.Q8_K:
            vals = deq_q8_k(np.asarray(data, dtype=np.uint8).reshape(-1, 292))
        elif qt in (Q.F32, Q.F16, Q.F64, Q.I8, Q.I16, Q.I32, Q.I64):
            vals = np.asarray(t.data).astype(np.float32).reshape(-1) if qt != Q.F64 else None
            if qt == Q.F64:
                vals = np.asarray(t.data, dtype=np.float64).reshape(-1)
        else:
            vals = gguf.quants.dequantize(t.data, t.tensor_type).reshape(-1)
        assert [int(x) for x in t.shape] == ne, (tn, t.shape, ne)
        e = {"name": tn, "dims": ne, "type": int(qt), "offset": int(t.data_offset) - int(r.data_offset),
             "count": int(vals.size)}
        if qt == Q.F64:
            e["hash64"] = fhash64(vals)
            e["first"] = [f64hex(x) for x in vals[:8]]
        else:
            e["hash"] = fhash(vals)
            e["first"] = [f64hex(np.float32(x)) for x in vals[:8]]
        ts.append(e)
    return {
        "id": name,
        "file": DATA + "/" + name,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "size": len(raw),
        "version": 3,
        "alignment": alignment if alignment is not None else 32,
        "data_offset": int(r.data_offset),
        "kv_count": len(kvs) ,
        "kvs": kvs,
        "tensors": ts,
    }


def fhash64(vals):
    bits = np.asarray(vals, dtype=np.float64).reshape(-1).view(np.uint64)
    h = 0xCBF29CE484222325
    for b in bits.tolist():
        h = ((h ^ b) * 0x100000001B3) & MASK
    return "%016x" % h


def main():
    os.makedirs(os.path.join(ROOT, DATA), exist_ok=True)
    files = []

    # 1. floats and every metadata type
    kv = [
        ("t.u8", 200, V.UINT8, None),
        ("t.i8", -100, V.INT8, None),
        ("t.u16", 65000, V.UINT16, None),
        ("t.i16", -32000, V.INT16, None),
        ("t.u32", 4000000000, V.UINT32, None),
        ("t.i32", -2000000000, V.INT32, None),
        ("t.u64", 18000000000000000000, V.UINT64, None),
        ("t.i64", -9000000000000000000, V.INT64, None),
        ("t.f32", 0.1, V.FLOAT32, None),
        ("t.f64", -2.5e-300, V.FLOAT64, None),
        ("t.bool_t", True, V.BOOL, None),
        ("t.bool_f", False, V.BOOL, None),
        ("t.str", "hello, gguf", V.STRING, None),
        ("t.str_empty", "", V.STRING, None),
        ("t.str_utf8", "naïve 日本 \U0001F600", V.STRING, None),
        ("t.arr_u8", [0, 1, 255], V.ARRAY, V.UINT8),
        ("t.arr_i8", [-128, 0, 127], V.ARRAY, V.INT8),
        ("t.arr_u16", [0, 65535], V.ARRAY, V.UINT16),
        ("t.arr_i16", [-32768, 32767], V.ARRAY, V.INT16),
        ("t.arr_u32", [1, 4294967295], V.ARRAY, V.UINT32),
        ("t.arr_i32", [-5, 6, -7], V.ARRAY, V.INT32),
        ("t.arr_u64", [0, 18446744073709551615], V.ARRAY, V.UINT64),
        ("t.arr_i64", [-9223372036854775808, 9223372036854775807], V.ARRAY, V.INT64),
        ("t.arr_f32", [1.5, -0.0, 3.4e38, 1e-45], V.ARRAY, V.FLOAT32),
        ("t.arr_f64", [1e308, -5e-324, 0.1], V.ARRAY, V.FLOAT64),
        ("t.arr_bool", [True, False, True], V.ARRAY, V.BOOL),
        ("t.arr_str", ["a", "", "été", "tok▁en"], V.ARRAY, V.STRING),
        ("t.nested", [[1, 2, 3], [4], [5, 6]], V.ARRAY, V.ARRAY),
        ("t.nested2", [[[1.0, 2.0], [3.0]], [[4.0]]], V.ARRAY, V.ARRAY),
        ("t.nested_str", [["x", "yz"], ["w"]], V.ARRAY, V.ARRAY),
    ]
    ft = [
        ("f32", [5, 3], Q.F32, rng.randn(3, 5).astype(np.float32)),
        ("f16", [7], Q.F16, np.array([1.0, -2.5, 65504.0, 6.0e-8, 0.0, -0.0, 0.333], dtype=np.float16)),
        ("f64", [2, 2], Q.F64, rng.randn(2, 2).astype(np.float64)),
        ("i8", [4], Q.I8, np.array([-128, -1, 0, 127], dtype=np.int8)),
        ("i16", [3], Q.I16, np.array([-32768, 7, 32767], dtype=np.int16)),
        ("i32", [3], Q.I32, np.array([-2147483648, 9, 2147483647], dtype=np.int32)),
        ("i64", [2], Q.I64, np.array([-(1 << 40), (1 << 40) + 3], dtype=np.int64)),
    ]
    # BF16: raw bytes of bf16 bit patterns (normal, subnormal, inf, NaN)
    bf = np.array([0x3F80, 0xC020, 0x0001, 0x7F80, 0xFF80, 0x7FC1, 0x8000, 0x4049], dtype=np.uint16)
    ft.append(("bf16", [8], Q.BF16, bf.view(np.uint8)))
    files.append(("float.gguf", kv, ft, None))

    # 2. 8-bit blocks, alignment 64
    kv2 = [("t.note", "q8 family", V.STRING, None)]
    files.append(("q8.gguf", kv2, [
        ("q8_1", [64, 2], Q.Q8_1, quant_blocks(Q.Q8_1, 4).reshape(-1)),
        ("q8_0", [64, 3], Q.Q8_0, quant_blocks(Q.Q8_0, 6).reshape(-1)),
    ], 64))

    # 3. 4- and 5-bit blocks
    kv3 = [("t.note", "q4 q5 family", V.STRING, None), ("t.count", 4, V.UINT32, None)]
    files.append(("q45.gguf", kv3, [
        ("q4_0", [32, 4], Q.Q4_0, quant_blocks(Q.Q4_0, 4).reshape(-1)),
        ("q4_1", [64, 2], Q.Q4_1, quant_blocks(Q.Q4_1, 4).reshape(-1)),
        ("q5_0", [96], Q.Q5_0, quant_blocks(Q.Q5_0, 3).reshape(-1)),
        ("q5_1", [32, 2, 2], Q.Q5_1, quant_blocks(Q.Q5_1, 4).reshape(-1)),
    ], None))

    # 4, 5. K-quants
    files.append(("k_a.gguf", [("t.note", "k-quants a", V.STRING, None)], [
        ("q2_k", [256, 2], Q.Q2_K, quant_blocks(Q.Q2_K, 2).reshape(-1)),
        ("q3_k", [256, 3], Q.Q3_K, quant_blocks(Q.Q3_K, 3).reshape(-1)),
        ("q4_k", [512], Q.Q4_K, quant_blocks(Q.Q4_K, 2).reshape(-1)),
    ], None))
    files.append(("k_b.gguf", [("t.note", "k-quants b", V.STRING, None)], [
        ("q5_k", [256, 3], Q.Q5_K, quant_blocks(Q.Q5_K, 3).reshape(-1)),
        ("q6_k", [256, 2], Q.Q6_K, quant_blocks(Q.Q6_K, 2).reshape(-1)),
        ("q8_k", [256, 3], Q.Q8_K, quant_blocks(Q.Q8_K, 3).reshape(-1)),
    ], None))

    out = []
    for (name, kvs, ts, al) in files:
        write_file(name, kvs, ts, al)
        out.append(oracle_for(name, kvs, ts, al))

    doc = {
        "name": "gguf",
        "function": "gguf::gguf_open, gguf_tensor_f32",
        "reference": "gguf %s (GGUFWriter, GGUFReader, quants.dequantize)" % getattr(gguf, "__version__", "0.19.0"),
        "generator": GEN,
        "tolerance": {"kind": "exact"},
        "cases": out,
    }
    with open(os.path.join(HERE, "gguf.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    tot = sum(os.path.getsize(os.path.join(ROOT, DATA, n)) for (n, _, _, _) in files)
    print("wrote %d files (%d bytes) and gguf.json" % (len(files), tot))


if __name__ == "__main__":
    main()

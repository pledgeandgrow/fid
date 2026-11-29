#!/usr/bin/env python3
"""Fixtures and oracle files for stdlib/safetensors.fd (aiml-roadmap AI25).

Writes, from the repository root:

  tests/ml/data/safetensors/py_all.safetensors   tensors of every dtype Fides
      converts (F64 F32 F16 BF16 I8..I64 U8..U64 BOOL), written by
      safetensors.torch.save_file, with metadata
  tests/ml/data/safetensors/write_ref.safetensors, write_np_ref.safetensors
      what the reference writes for the tensors of st_write.json (the Fides
      writer must give the same bytes)
  tests/ml/data/safetensors/bad_<id>.safetensors   malformed and edge-case
      headers, each with the reference's verdict (safetensors.deserialize)
  tests/ml/oracle/safetensors_read.json    per tensor of py_all: dtype, shape,
      the raw element bits, and the bits after conversions at load as
      NumPy / PyTorch compute them
  tests/ml/oracle/safetensors_bad.json     per bad file: refused or not, and
      the reference's message
  tests/ml/oracle/safetensors_write.json   the tensors the Fides writer writes

Raw element bits are written as hex strings of the element's own width
(an F32 element as 8 hex digits), so that every check is bit for bit;
read with mlo_hex_to_bits. Deterministic (fixed seeds).

    python tests/ml/oracle/gen_safetensors.py
"""

import json
import os
import struct

import numpy as np
import safetensors
import torch
from safetensors import deserialize
from safetensors.torch import save as tsave

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
DATA = "tests/ml/data/safetensors"
GEN = "tests/ml/oracle/gen_safetensors.py"

TORCH = {
    "F64": torch.float64, "F32": torch.float32, "F16": torch.float16,
    "BF16": torch.bfloat16, "I8": torch.int8, "I16": torch.int16,
    "I32": torch.int32, "I64": torch.int64, "U8": torch.uint8,
    "U16": torch.uint16, "U32": torch.uint32, "U64": torch.uint64,
    "BOOL": torch.bool,
}
SIZE = {"F64": 8, "F32": 4, "F16": 2, "BF16": 2, "I8": 1, "I16": 2, "I32": 4,
        "I64": 8, "U8": 1, "U16": 2, "U32": 4, "U64": 8, "BOOL": 1}
UINT = {1: np.uint8, 2: np.uint16, 4: np.uint32, 8: np.uint64}


def path(name):
    return os.path.join(ROOT, DATA, name)


def rel(name):
    return DATA + "/" + name


def raw_bits(t, dtype):
    """The raw little-endian element words of a torch tensor, as hex."""
    size = SIZE[dtype]
    b = t.contiguous().view(-1).view(torch.uint8).numpy().tobytes() if t.numel() else b""
    words = np.frombuffer(b, dtype="<u%d" % size) if b else []
    return ["%0*x" % (2 * size, int(w)) for w in words]


def np_bits(a):
    a = np.ascontiguousarray(a)
    size = a.dtype.itemsize
    w = a.reshape(-1).view("<u%d" % size)
    return ["%0*x" % (2 * size, int(x)) for x in w]


def tensors_all():
    g = np.random.default_rng(25)
    t = {}
    f = g.standard_normal(12).astype(np.float32)
    f[0] = 0.0
    f[1] = -0.0
    f[2] = np.float32(np.inf)
    f[3] = np.float32(1e-45)  # the smallest subnormal
    f[4] = np.float32(3.4028235e38)
    f[5] = np.float32(np.nan)
    t["w_f32"] = torch.from_numpy(f.reshape(3, 4))
    d = g.standard_normal(6) * 1e3
    d[0] = 5e-324
    d[1] = -np.inf
    d[2] = 1.0 + 2.0 ** -40   # rounds when narrowed to f32
    d[3] = 3.4028235677973366e38  # rounds up to f32 infinity
    d[4] = 1.0000000596046448  # a tie between two f32 values (to even)
    t["w_f64"] = torch.from_numpy(d.reshape(2, 3))
    h = (g.standard_normal(8) * 100).astype(np.float16)
    h[0] = np.float16(6e-8)
    h[1] = np.float16(65504)
    h[2] = np.float16(-np.inf)
    h[3] = np.float16(np.nan)
    t["w_f16"] = torch.from_numpy(h.reshape(2, 2, 2))
    bf = torch.from_numpy((g.standard_normal(7) * 10).astype(np.float32)).to(torch.bfloat16)
    bf[0] = float("inf")
    bf[1] = -0.0
    t["w_bf16"] = bf
    t["i8"] = torch.tensor([-128, -1, 0, 1, 127], dtype=torch.int8)
    t["i16"] = torch.tensor([[-32768, 32767], [-5, 300]], dtype=torch.int16)
    t["i32"] = torch.tensor([-2147483648, 2147483647, 16777217, -16777219], dtype=torch.int32)
    t["i64"] = torch.tensor([-(2 ** 63), 2 ** 63 - 1, 2 ** 53 + 1, -7], dtype=torch.int64)
    t["u8"] = torch.tensor([0, 1, 200, 255], dtype=torch.uint8)
    t["u16"] = torch.tensor([0, 65535, 2049], dtype=torch.uint16)
    t["u32"] = torch.tensor([0, 4294967295, 16777217], dtype=torch.uint32)
    t["u64"] = torch.from_numpy(np.array([0, 2 ** 64 - 1, 2 ** 63, 2 ** 53 + 1], dtype=np.uint64))
    t["flags"] = torch.tensor([True, False, True], dtype=torch.bool)
    t["scalar"] = torch.tensor(2.5, dtype=torch.float32)
    t["empty"] = torch.zeros((0, 3), dtype=torch.float32)
    return t


def dtype_of(t):
    for k, v in TORCH.items():
        if v == t.dtype:
            return k
    raise ValueError(t.dtype)


def conv_bits(t, dtype, to):
    """t converted to `to` as the reference libraries do it: NumPy for
    everything NumPy holds, PyTorch for bf16."""
    if to == "BF16" or dtype == "BF16":
        if dtype == "BF16":
            src = t.to(torch.float32) if to != "BF16" else t
            out = src.to(TORCH[to])
        else:
            src = t.to(torch.float32) if dtype != "F32" else t
            out = src.to(torch.bfloat16)
            bits = raw_bits(out, to)
            # a NaN: the quiet NaN of its sign (ml_dtypes / Eigen
            # float_to_bfloat16_rtne); PyTorch's vectorized CPU path writes
            # 0xffff for every NaN, its scalar path 0x7fc0
            f = src.contiguous().view(-1).numpy()
            for i, v in enumerate(f):
                if np.isnan(v):
                    bits[i] = "%04x" % ((0x8000 if np.signbit(v) else 0) | 0x7FC0)
            return bits
        return raw_bits(out, to)
    npt = {"F64": np.float64, "F32": np.float32, "F16": np.float16}[to]
    a = t.numpy()
    with np.errstate(all="ignore"):
        return np_bits(a.astype(npt))


CONVS = {
    "w_f32": ["F64", "F16", "BF16"],
    "w_f64": ["F32", "F16"],
    "w_f16": ["F32", "F64"],
    "w_bf16": ["F32", "F64"],
    "i8": ["F32"], "i16": ["F16"], "i32": ["F32", "F64"], "i64": ["F32", "F64"],
    "u8": ["F16"], "u16": ["F32"], "u32": ["F32"], "u64": ["F32", "F64"],
    "flags": ["F32"], "scalar": ["F64"], "empty": ["F64"],
}


def gen_read():
    t = tensors_all()
    meta = {"format": "pt", "note": "AI25 fixture"}
    torch_save_file(t, path("py_all.safetensors"), meta)
    cases = []
    for name in sorted(t):
        x = t[name]
        dt = dtype_of(x)
        c = {"id": "read/" + name, "name": name, "dtype": dt,
             "shape": [int(s) for s in x.shape], "bits": raw_bits(x, dt), "conv": []}
        for to in CONVS.get(name, []):
            c["conv"].append({"to": to, "bits": conv_bits(x, dt, to)})
        cases.append(c)
    # what the reference reads back (the oracle is only right if it is)
    back = safetensors.torch.load_file(path("py_all.safetensors"))
    for c in cases:
        assert raw_bits(back[c["name"]], c["dtype"]) == c["bits"], c["name"]
    out = {
        "name": "safetensors_read",
        "function": "safetensors::st_parse, st_map, st_tensor, st_convert",
        "reference": "safetensors %s (safetensors.torch.save_file), numpy %s astype, torch %s .to" % (
            safetensors.__version__, np.__version__, torch.__version__),
        "generator": GEN,
        "note": "bits are raw element words in hex of the element's width; conv bits are the reference's conversion (NumPy astype; PyTorch .to for bf16, a NaN to bf16 being the quiet NaN of its sign as ml_dtypes writes it)",
        "file": rel("py_all.safetensors"),
        "metadata": meta,
        "tolerance": {"kind": "exact"},
        "cases": cases,
    }
    write_json("safetensors_read.json", out)


def torch_save_file(t, p, meta):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(tsave(t, metadata=meta))


def mk(h, data_len, hb=None):
    hb = h.encode() if hb is None else hb
    return struct.pack("<Q", len(hb)) + hb + b"\0" * data_len


def T(dt, sh, a, b):
    return '{"dtype":"%s","shape":%s,"data_offsets":[%d,%d]}' % (dt, sh, a, b)


def bad_cases():
    return [
        ("ok", mk('{"a":%s,"b":%s}' % (T("F32", "[2]", 0, 8), T("F32", "[2]", 8, 16)), 16)),
        ("overlap", mk('{"a":%s,"b":%s}' % (T("F32", "[2]", 0, 8), T("F32", "[2]", 4, 12)), 12)),
        ("overlap_same", mk('{"a":%s,"b":%s}' % (T("F32", "[2]", 0, 8), T("F32", "[2]", 0, 8)), 8)),
        ("overlap_inside", mk('{"a":%s,"b":%s}' % (T("U8", "[8]", 0, 8), T("U8", "[2]", 2, 4)), 8)),
        ("gap", mk('{"a":%s,"b":%s}' % (T("F32", "[2]", 0, 8), T("F32", "[2]", 12, 20)), 20)),
        ("not_from_zero", mk('{"a":%s}' % T("F32", "[2]", 4, 12), 12)),
        ("beyond", mk('{"a":%s}' % T("F32", "[2]", 0, 8), 4)),
        ("trailing", mk('{"a":%s}' % T("F32", "[2]", 0, 8), 12)),
        ("size_mismatch", mk('{"a":%s}' % T("F32", "[3]", 0, 8), 8)),
        ("end_before_begin", mk('{"a":%s}' % T("F32", "[0]", 8, 0), 8)),
        ("dup_name", mk('{"a":%s,"a":%s}' % (T("F32", "[2]", 0, 8), T("F32", "[2]", 8, 16)), 16)),
        ("dup_field", mk('{"a":{"dtype":"F32","dtype":"F32","shape":[2],"data_offsets":[0,8]}}', 8)),
        ("unknown_dtype", mk('{"a":%s}' % T("F33", "[2]", 0, 8), 8)),
        ("dtype_lower", mk('{"a":%s}' % T("f32", "[2]", 0, 8), 8)),
        ("neg_shape", mk('{"a":%s}' % T("F32", "[-2]", 0, 8), 8)),
        ("extra_field", mk('{"a":{"dtype":"F32","shape":[2],"data_offsets":[0,8],"x":1}}', 8)),
        ("missing_shape", mk('{"a":{"dtype":"F32","data_offsets":[0,8]}}', 8)),
        ("missing_offsets", mk('{"a":{"dtype":"F32","shape":[2]}}', 8)),
        ("meta_int", mk('{"__metadata__":{"k":1},"a":%s}' % T("F32", "[2]", 0, 8), 8)),
        ("meta_ok", mk('{"__metadata__":{"k":"v"},"a":%s}' % T("F32", "[2]", 0, 8), 8)),
        ("meta_null", mk('{"__metadata__":null,"a":%s}' % T("F32", "[2]", 0, 8), 8)),
        ("meta_nested", mk('{"__metadata__":{"a":{"b":"c"}}}', 0)),
        ("lead_space", mk(' {"a":%s}' % T("F32", "[2]", 0, 8), 8)),
        ("trail_space", mk('{"a":%s}    ' % T("F32", "[2]", 0, 8), 8)),
        ("trail_junk", mk('{"a":%s} x' % T("F32", "[2]", 0, 8), 8)),
        ("not_json", mk('{"a":', 8)),
        ("empty_obj", mk("{}", 0)),
        ("header_past_file", struct.pack("<Q", 1000) + b"{}"),
        ("header_huge", struct.pack("<Q", 200_000_000) + b"{}"),
        ("too_small", b"\x02\0\0"),
        ("zero_len", struct.pack("<Q", 0)),
        ("not_utf8", mk(None, 0, hb=b'{"\xff":{"dtype":"F32","shape":[0],"data_offsets":[0,0]}}')),
        ("array_root", mk("[]", 0)),
        ("offsets3", mk('{"a":{"dtype":"F32","shape":[2],"data_offsets":[0,8,8]}}', 8)),
        ("offset_float", mk('{"a":{"dtype":"F32","shape":[2],"data_offsets":[0,8.0]}}', 8)),
        ("shape_float", mk('{"a":{"dtype":"F32","shape":[2.0],"data_offsets":[0,8]}}', 8)),
        ("shape_exp", mk('{"a":{"dtype":"F32","shape":[2e0],"data_offsets":[0,8]}}', 8)),
        ("shape_overflow", mk('{"a":%s}' % T("F32", "[4294967296,4294967296,4]", 0, 8), 8)),
        ("f4_odd", mk('{"a":%s}' % T("F4", "[3]", 0, 2), 2)),
        ("f4_even", mk('{"a":%s}' % T("F4", "[4]", 0, 2), 2)),
        ("zero_dim", mk('{"a":%s}' % T("F32", "[0,3]", 0, 0), 0)),
        ("scalar", mk('{"a":%s}' % T("F32", "[]", 0, 4), 4)),
        ("unsorted", mk('{"b":%s,"a":%s}' % (T("F32", "[2]", 8, 16), T("F32", "[2]", 0, 8)), 16)),
        ("two_empty_same", mk('{"a":%s,"b":%s}' % (T("F32", "[0]", 0, 0), T("F32", "[0]", 0, 0)), 0)),
        ("empty_inside", mk('{"a":%s,"b":%s}' % (T("F32", "[2]", 0, 8), T("F32", "[0]", 4, 4)), 8)),
        ("empty_at_end", mk('{"a":%s,"b":%s}' % (T("F32", "[2]", 0, 8), T("F32", "[0]", 8, 8)), 8)),
        ("meta_only", mk('{"__metadata__":{"a":"b"}}', 0)),
        ("c64", mk('{"a":%s}' % T("C64", "[1]", 0, 8), 8)),
        ("f6", mk('{"a":%s}' % T("F6_E2M3", "[4]", 0, 3), 3)),
        ("e8m0", mk('{"a":%s}' % T("F8_E8M0", "[1]", 0, 1), 1)),
        ("shape_bool", mk('{"a":{"dtype":"F32","shape":true,"data_offsets":[0,8]}}', 8)),
        ("tensor_string", mk('{"a":"x"}', 0)),
        ("neg_offset", mk('{"a":{"dtype":"F32","shape":[2],"data_offsets":[-8,0]}}', 8)),
        ("dtype_number", mk('{"a":{"dtype":7,"shape":[2],"data_offsets":[0,8]}}', 8)),
    ]


def gen_bad():
    cases = []
    for cid, b in bad_cases():
        name = "bad_%s.safetensors" % cid
        with open(path(name), "wb") as f:
            f.write(b)
        try:
            r = deserialize(b)
            refused, msg, names = False, "", sorted(x[0] for x in r)
        except Exception as e:  # SafetensorError
            refused, msg, names = True, str(e), []
        cases.append({"id": "bad/" + cid, "file": rel(name), "refused": refused,
                      "message": msg, "names": names})
    out = {
        "name": "safetensors_bad",
        "function": "safetensors::st_parse, st_map (header validation)",
        "reference": "safetensors %s safetensors.deserialize" % safetensors.__version__,
        "generator": GEN,
        "tolerance": {"kind": "exact"},
        "cases": cases,
    }
    write_json("safetensors_bad.json", out)


def hx(x):
    return struct.pack(">d", float(x)).hex()


def gen_write():
    """Tensors for the Fides writer: values as given to st_put_*, and the
    file the reference writes for them."""
    g = np.random.default_rng(2025)
    spec = []

    def fl(name, dt, shape, vals):
        spec.append({"name": name, "dtype": dt, "shape": list(shape),
                     "values": [hx(v) for v in np.asarray(vals, dtype=np.float64).reshape(-1)]})

    def it(name, dt, shape, vals):
        spec.append({"name": name, "dtype": dt, "shape": list(shape),
                     "ints": ["%016x" % (int(v) & (2 ** 64 - 1)) for v in np.asarray(vals).reshape(-1)]})

    v64 = g.standard_normal(6)
    v64[0] = 1.0 + 2.0 ** -30
    v64[1] = -1e300
    fl("w64", "F64", (2, 3), v64)
    v32 = g.standard_normal(8) * 3
    v32[0] = 1.0000000596046448   # a tie: to even
    v32[1] = 3.5e38               # past f32's largest: infinity
    v32[2] = 1e-46                # under half the smallest subnormal: 0
    fl("w32", "F32", (2, 4), v32)
    v16 = g.standard_normal(5) * 50
    v16[0] = 65520.0               # rounds to f16 infinity
    v16[1] = 2.0 ** -25            # a tie to 0 (even)
    fl("h", "F16", (5,), v16)
    vb = (g.standard_normal(6) * 4).astype(np.float32).astype(np.float64)
    vb[0] = float(np.float32(1.00390625))   # a tie in bf16: to even (1.0)
    fl("B_bf", "BF16", (3, 2), vb)
    it("_ids", "I64", (4,), [-(2 ** 63), -1, 0, 2 ** 63 - 1])
    it("aa", "U64", (2,), [2 ** 64 - 1, 5])
    it("a", "I32", (3,), [-2 ** 31, 7, 2 ** 31 - 1])
    it("m", "U8", (2, 2), [0, 1, 254, 255])
    it("s", "I16", (2,), [-32768, 32767])
    it("u16", "U16", (1,), [65535])
    it("u32", "U32", (1,), [4294967295])
    it("q", "I8", (3,), [-128, 0, 127])
    it("mask", "BOOL", (3,), [1, 0, 1])
    fl("empty", "F32", (0, 4), [])
    fl("one", "F64", (), [6.25])
    meta = {"format": "fides", "k": "a\"b\\c\nd\t\x01é/"}
    t = {}
    for s in spec:
        if "values" in s:
            vals = np.array([struct.unpack(">d", bytes.fromhex(h))[0] for h in s["values"]], dtype=np.float64)
            if s["dtype"] == "BF16":
                x = torch.from_numpy(vals.astype(np.float32)).to(torch.bfloat16)
            else:
                with np.errstate(all="ignore"):
                    x = torch.from_numpy(vals.astype({"F64": np.float64, "F32": np.float32, "F16": np.float16}[s["dtype"]]).copy())
        else:
            ints = [int(h, 16) for h in s["ints"]]
            npd = {"I64": np.int64, "U64": np.uint64, "I32": np.int32, "U8": np.uint8, "I16": np.int16,
                   "U16": np.uint16, "U32": np.uint32, "I8": np.int8, "BOOL": np.bool_}[s["dtype"]]
            size = SIZE[s["dtype"]]
            raw = np.array([v & (2 ** (8 * size) - 1) for v in ints], dtype=UINT[size])
            x = torch.from_numpy(raw.view(npd).copy() if npd != np.bool_ else raw.astype(np.bool_))
        t[s["name"]] = x.reshape(s["shape"])
        s["bits"] = raw_bits(t[s["name"]], s["dtype"])
    # the metadata is written in hash order by the reference: one key per
    # file keeps the bytes comparable (the Fides writer sorts its keys)
    torch_save_file(t, path("write_ref.safetensors"), {"k": meta["k"]})
    tnp = {k: v for k, v in t.items() if v.dtype != torch.bfloat16}
    from safetensors.numpy import save_file as np_save_file
    np_save_file({k: v.numpy() for k, v in tnp.items()}, path("write_np_ref.safetensors"), metadata={"format": "fides"})
    out = {
        "name": "safetensors_write",
        "function": "safetensors::st_put_*, st_bytes",
        "reference": "safetensors %s save (torch for the file with BF16, numpy without)" % safetensors.__version__,
        "generator": GEN,
        "note": "values are the f64 values given to st_put_f64/f32/f16/bf16 (16 hex digits); ints are 64-bit patterns; bits are the stored element words",
        "ref_all": rel("write_ref.safetensors"),
        "ref_all_meta": {"k": meta["k"]},
        "ref_np": rel("write_np_ref.safetensors"),
        "ref_np_meta": {"format": "fides"},
        "tolerance": {"kind": "exact"},
        "tensors": spec,
    }
    write_json("safetensors_write.json", out)


def write_json(name, obj):
    with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=1, ensure_ascii=True)
        f.write("\n")


def main():
    os.makedirs(os.path.join(ROOT, DATA), exist_ok=True)
    gen_read()
    gen_bad()
    gen_write()


if __name__ == "__main__":
    main()

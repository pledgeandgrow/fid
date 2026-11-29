#!/usr/bin/env python3
"""Fixtures and oracle files for stdlib/npy.fd and stdlib/zip.fd (aiml-roadmap AI26).

Writes, from the repository root:

  tests/ml/data/npy/<id>.npy      arrays written by np.save (format 1.0) and
      numpy.lib.format.write_array (versions 2.0 and 3.0): every dtype
      npy.fd reads, both byte orders, C and Fortran order, 0-d and empty
      arrays, f16 specials, a bf16 array (stored as V2, as NumPy stores a
      2-byte type it has no name for)
  tests/ml/data/npy/stored.npz    np.savez (zip entries stored)
  tests/ml/data/npy/deflated.npz  np.savez_compressed (zip entries deflated)
  tests/ml/data/npy/bad_<id>.npy|.npz   corrupted files, each with NumPy's
      verdict (np.load(..., allow_pickle=False))
  tests/ml/oracle/npy.json        per array: the file (and .npz member), its
      version, descr, fortran_order, shape, NumPy's strides, the raw element
      bits in C order (hex of the element's width; complex: real and
      imaginary parts), and f32 bits for f16 / bf16 arrays
  tests/ml/oracle/npy_bad.json    per corrupted file: refused or not, and
      NumPy's message
  tests/ml/oracle/npy_write.json  arrays the Fides writer makes from values,
      with the file np.save writes for each (the bytes must be equal)

Deterministic: fixed seeds; np.savez's zip entries carry the fixed date
1980-01-01. Needs numpy and torch (torch only for the bf16 bits).

    python tests/ml/oracle/gen_npy.py
"""

import io
import json
import os
import struct
import zipfile

import numpy as np
import numpy.lib._format_impl as npfi
import torch
from numpy.lib import format as npf

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
DATA = "tests/ml/data/npy"
GEN = "tests/ml/oracle/gen_npy.py"


def path(name):
    return os.path.join(ROOT, DATA, name)


def rel(name):
    return DATA + "/" + name


def words(a, size):
    """Raw element words (byte order resolved) of a C-ordered copy, hex."""
    a = np.ascontiguousarray(a)
    if a.size == 0:
        return []
    u = a.view(a.dtype.newbyteorder("<") if a.dtype.byteorder == ">" else a.dtype)
    raw = np.ascontiguousarray(a).tobytes()
    order = ">" if a.dtype.byteorder == ">" else "<"
    w = np.frombuffer(raw, dtype=order + "u%d" % size)
    return ["%0*x" % (2 * size, int(x)) for x in w]


def elem_bits(a):
    """Element bits in C order: {"bits": [...]} or, for complex, the
    real and imaginary parts."""
    c = np.ascontiguousarray(a)
    k = c.dtype.kind
    size = c.dtype.itemsize
    if k == "c":
        half = size // 2
        order = ">" if c.dtype.byteorder == ">" else "<"
        raw = c.tobytes()
        w = np.frombuffer(raw, dtype=order + "u%d" % half)
        return {"bits": ["%0*x" % (2 * half, int(x)) for x in w[0::2]],
                "bits_im": ["%0*x" % (2 * half, int(x)) for x in w[1::2]]}
    if k == "V":
        raw = c.tobytes()
        w = np.frombuffer(raw, dtype="<u%d" % size)
        return {"bits": ["%0*x" % (2 * size, int(x)) for x in w]}
    return {"bits": words(c, size)}


def f32_bits(a):
    x = np.ascontiguousarray(a).astype(np.float32)
    return ["%08x" % int(v) for v in x.reshape(-1).view("<u4")]


def arrays():
    g = np.random.default_rng(26)
    A = []

    def add(cid, arr, version=None, note=None, bf16=False):
        A.append((cid, arr, version, note, bf16))

    add("f4_le", g.standard_normal((3, 4)).astype("<f4"))
    add("f4_be", g.standard_normal((2, 3)).astype(">f4"))
    add("f8_le", g.standard_normal(5).astype("<f8"))
    add("f8_be", g.standard_normal((2, 2, 2)).astype(">f8"))
    h = (g.standard_normal(9) * 1000).astype("<f2")
    h[:7] = np.array([0.0, -0.0, 1.0, 65504.0, 6e-8, np.inf, -np.inf], dtype="<f2")
    h[7] = np.float16(np.nan)
    h8 = h.view("<u2").copy()
    h8[8] = 0x7C01  # a signaling NaN with payload 1
    add("f2_le", h8.view("<f2"))
    add("f2_be", (g.standard_normal((2, 3)) * 10).astype(">f2"))
    add("i1", np.array([-128, -1, 0, 1, 127, 42], dtype="|i1"))
    add("u1", np.arange(16, dtype="|u1").reshape(4, 4) * 17)
    add("i2_le", np.array([-32768, 32767, -2, 1000], dtype="<i2"))
    add("i2_be", np.array([[-32768, 1], [2, 32767]], dtype=">i2"))
    add("u2_le", np.array([0, 1, 65535, 4096, 77, 9], dtype="<u2"))
    add("u2_be", np.array([65535, 256, 1], dtype=">u2"))
    add("i4_le", g.integers(-2 ** 31, 2 ** 31, size=(2, 5), dtype=np.int64).astype("<i4"))
    add("i4_be", np.array([-2 ** 31, 2 ** 31 - 1, 0, -1], dtype=">i4"))
    add("u4_le", np.array([0, 2 ** 32 - 1, 123456789], dtype="<u4"))
    add("i8_le", np.array([-2 ** 63, 2 ** 63 - 1, 0, -1, 2 ** 53 + 1], dtype="<i8"))
    add("i8_be", np.array([[-2 ** 63, 5], [6, 2 ** 63 - 1]], dtype=">i8"))
    add("u8_le", np.array([0, 2 ** 64 - 1, 2 ** 63, 1], dtype="<u8"))
    add("u8_be", np.array([2 ** 64 - 1, 2 ** 63 + 5], dtype=">u8"))
    add("b1", np.array([True, False, True, True, False, False, True], dtype="|b1"))
    add("c8_le", (g.standard_normal(3) + 1j * g.standard_normal(3)).astype("<c8"))
    add("c16_be", (g.standard_normal(2) + 1j * g.standard_normal(2)).astype(">c16"))
    add("fortran_f4", np.asfortranarray(g.standard_normal((3, 2)).astype("<f4")),
        note="Fortran order: read with its shape and Fortran strides over the stored bytes")
    add("fortran_i4_be", np.asfortranarray(np.arange(24, dtype=">i4").reshape(2, 3, 4)))
    add("fortran_f8_v3", np.asfortranarray(g.standard_normal((2, 5))), version=(3, 0))
    add("scalar_f8", np.array(3.25, dtype="<f8"))
    add("empty_f4", np.zeros((0, 3), dtype="<f4"))
    add("v3_f4", g.standard_normal(4).astype("<f4"), version=(3, 0))
    add("v2_i2_be", np.array([1, -2, 3], dtype=">i2"), version=(2, 0))
    add("v2_u8", np.array([[1, 2], [3, 4]], dtype="<u8"), version=(2, 0))
    bf = torch.from_numpy((g.standard_normal(6) * 3).astype(np.float32)).to(torch.bfloat16)
    bf[0] = float("inf")
    bf[1] = -0.0
    add("bf16_v2", bf.view(torch.int16).numpy().view("<u2").view("V2").copy(), bf16=True,
        note="bf16 stored as V2: npy_bf16_to_f32 reads its words as bf16")
    sp = np.array([0.0, -0.0, 5e-324, -2.2250738585072014e-308, 1.7976931348623157e308,
                   np.inf, -np.inf, np.nan], dtype="<f8")
    spb = sp.view("<u8").copy()
    spb[7] = 0x7FF0000000000123  # a signaling NaN with a payload
    add("f8_specials", spb.view("<f8"))
    s4 = np.array([0.0, -0.0, 1e-45, 3.4028235e38, np.inf, np.nan, 1.0, -1.5], dtype="<f4")
    s4b = s4.view("<u4").copy()
    s4b[5] = 0x7F800001
    s4b[6] = 0xFFC00123
    add("f4_specials", s4b.view("<f4"))
    return A


NPZ = {
    "stored.npz": ("savez", lambda g: {
        "a": g.standard_normal((2, 3)).astype("<f4"),
        "b": np.arange(-2, 3, dtype="<i8"),
        "c": np.array([True, False, True]),
        "d": np.asfortranarray(g.standard_normal((2, 2))),
    }),
    "deflated.npz": ("savez_compressed", lambda g: {
        "e": np.arange(1000, dtype="<f8") / 7.0,
        "f": np.arange(16, dtype="<u2") * 3,
        "g": np.array([0.5, -1.0, 65504.0, np.inf], dtype="<f2"),
        "h": np.arange(-4, 5, dtype="|i1").reshape(3, 3),
    }),
}


def case_of(cid, arr, file, member, version, note, bf16, member_bytes):
    a = np.load(io.BytesIO(member_bytes), allow_pickle=False)
    assert a.dtype == arr.dtype and a.shape == arr.shape
    hf = io.BytesIO(member_bytes)
    hv = npf.read_magic(hf)
    _, fortran, _ = npfi._read_array_header(hf, hv)
    c = {"id": cid, "file": rel(file), "member": member,
         "version": list(version), "descr": npf.dtype_to_descr(a.dtype),
         "fortran": bool(fortran),
         "shape": [int(s) for s in a.shape], "strides": [int(s) for s in a.strides]}
    c.update(elem_bits(a))
    if a.dtype.kind == "f" and a.dtype.itemsize == 2:
        c["f32_bits"] = f32_bits(a)
    if bf16:
        u = np.ascontiguousarray(a).view("<u2").astype(np.uint32) << 16
        c["f32_bits"] = ["%08x" % int(v) for v in u.reshape(-1)]
    if note:
        c["note"] = note
    return c


def gen_arrays():
    cases = []
    for cid, arr, version, note, bf16 in arrays():
        name = cid + ".npy"
        f = io.BytesIO()
        if version is None:
            np.save(f, arr)
            ver = (1, 0)
        else:
            npf.write_array(f, arr, version=version)
            ver = version
        b = f.getvalue()
        assert b[6:8] == bytes(ver)
        with open(path(name), "wb") as fh:
            fh.write(b)
        cases.append(case_of("npy/" + cid, arr, name, None, ver, note, bf16, b))
    for name, (fn, mkarrs) in NPZ.items():
        g = np.random.default_rng(len(name))
        arrs = mkarrs(g)
        p = path(name)
        getattr(np, fn)(p, **arrs)
        z = zipfile.ZipFile(p)
        for k, arr in arrs.items():
            info = z.getinfo(k + ".npy")
            want = zipfile.ZIP_STORED if fn == "savez" else zipfile.ZIP_DEFLATED
            assert info.compress_type == want, (name, k)
            mb = z.read(k + ".npy")
            cases.append(case_of("npz/%s/%s" % (name[:-4], k), arr, name, k, (1, 0), None, False, mb))
    # a zip written by Python's zipfile to a stream it cannot seek: data
    # descriptors after each entry (flag bit 3), an archive comment, one
    # entry stored and one deflated
    class NoSeek(io.RawIOBase):
        def __init__(self):
            self.buf = bytearray()

        def writable(self):
            return True

        def write(self, b):
            self.buf += b
            return len(b)

    g = np.random.default_rng(7)
    zarrs = {"p": g.standard_normal(4).astype("<f4"), "q": np.arange(6, dtype=">i2").reshape(2, 3)}
    ns = NoSeek()
    with zipfile.ZipFile(ns, "w") as zf:
        zf.comment = b"a comment the reader must skip"
        for i, (k, arr) in enumerate(zarrs.items()):
            m = io.BytesIO()
            np.save(m, arr)
            zi = zipfile.ZipInfo(k + ".npy", date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_STORED if i == 0 else zipfile.ZIP_DEFLATED
            with zf.open(zi, "w") as w:
                w.write(m.getvalue())
    name = "streamed.npz"
    with open(path(name), "wb") as fh:
        fh.write(bytes(ns.buf))
    z = zipfile.ZipFile(path(name))
    assert all(i.flag_bits & 8 for i in z.infolist())
    for k, arr in zarrs.items():
        cases.append(case_of("npz/streamed/%s" % k, arr, name, k, (1, 0), None, False, z.read(k + ".npy")))
    out = {
        "name": "npy",
        "function": "npy::npy_parse, npy_load, npy_encode, npz_load, npz_get (zip.fd)",
        "reference": "numpy %s np.save, numpy.lib.format.write_array, np.savez, np.savez_compressed" % np.__version__,
        "generator": GEN,
        "note": "bits are raw element words in C order, hex of the element's width (a complex element: bits = real parts, bits_im = imaginary parts); f32_bits are 8 hex digits of the f32 each f2 element (or each bf16 word of a V2 array) widens to; strides are NumPy's for the loaded array, in bytes",
        "tolerance": {"kind": "exact"},
        "cases": cases,
    }
    write_json("npy.json", out)
    return len(cases)


def header_file(header, data=b"", version=(1, 0), raw_len=None):
    hb = header.encode("latin1") if isinstance(header, str) else header
    if version[0] == 1:
        ln = struct.pack("<H", len(hb) if raw_len is None else raw_len)
    else:
        ln = struct.pack("<I", len(hb) if raw_len is None else raw_len)
    return b"\x93NUMPY" + bytes(version) + ln + hb + data


def pad(h):
    # a header as numpy pads it: data on a multiple of 64
    n = len(h) + 1
    return h + " " * (64 - (10 + n) % 64) + "\n"


GOOD = "{'descr': '<f4', 'fortran_order': False, 'shape': (2,), }"


def bad_cases():
    d8 = b"\0" * 8
    good = header_file(pad(GOOD), d8)
    flip_crc = bytearray(open(path("stored.npz"), "rb").read())
    # a byte inside the first member's data (after its local header)
    lh = 30 + struct.unpack("<H", flip_crc[26:28])[0] + struct.unpack("<H", flip_crc[28:30])[0]
    flip_crc[lh + 140] ^= 0x01
    bad_deflate = bytearray(open(path("deflated.npz"), "rb").read())
    lh2 = 30 + struct.unpack("<H", bad_deflate[26:28])[0] + struct.unpack("<H", bad_deflate[28:30])[0]
    bad_deflate[lh2] = 0xFF  # BTYPE 3: a reserved block type
    return [
        ("good", "npy", good),
        ("magic", "npy", b"\x93NUMPZ" + good[6:]),
        ("version_4", "npy", b"\x93NUMPY\x04\x00" + good[8:]),
        ("version_1_1", "npy", b"\x93NUMPY\x01\x01" + good[8:]),
        ("header_past_file", "npy", header_file(pad(GOOD), d8, raw_len=4000)),
        ("cut_after_magic", "npy", good[:8]),
        ("missing_shape", "npy", header_file(pad("{'descr': '<f4', 'fortran_order': False, }"), d8)),
        ("extra_key", "npy", header_file(pad("{'descr': '<f4', 'fortran_order': False, 'shape': (2,), 'x': 1, }"), d8)),
        ("negative_dim", "npy", header_file(pad("{'descr': '<f4', 'fortran_order': False, 'shape': (-2,), }"), d8)),
        ("shape_list", "npy", header_file(pad("{'descr': '<f4', 'fortran_order': False, 'shape': [2], }"), d8)),
        ("shape_float", "npy", header_file(pad("{'descr': '<f4', 'fortran_order': False, 'shape': (2.0,), }"), d8)),
        ("unknown_descr", "npy", header_file(pad("{'descr': '<f3', 'fortran_order': False, 'shape': (2,), }"), d8)),
        ("fortran_not_bool", "npy", header_file(pad("{'descr': '<f4', 'fortran_order': 'yes', 'shape': (2,), }"), d8)),
        ("unterminated", "npy", header_file(pad("{'descr': '<f4', 'fortran_order': False, 'shape': (2,), "), d8)),
        ("data_short", "npy", header_file(pad(GOOD), b"\0" * 5)),
        ("structured", "npy", header_file(pad("{'descr': [('a', '<f4')], 'fortran_order': False, 'shape': (2,), }"), d8)),
        ("object", "npy", header_file(pad("{'descr': '|O', 'fortran_order': False, 'shape': (2,), }"), d8)),
        ("not_a_dict", "npy", header_file(pad("['descr', '<f4']"), d8)),
        ("garbage_header", "npy", header_file(pad("\x00\x01\x02garbage"), d8)),
        ("v3_not_utf8", "npy", header_file(pad("{'descr': '<f4', 'fortran_order': False, 'shape': (2,), }").encode("latin1")[:-2] + b"\xff\n", d8, version=(3, 0))),
        ("double_quotes", "npy", header_file(pad('{"descr": "<f4", "fortran_order": False, "shape": (2,)}'), d8)),
        ("no_newline", "npy", header_file(GOOD + "      ", d8)),
        ("trailing_data", "npy", header_file(pad(GOOD), d8 + b"xyz")),
        ("shape_int", "npy", header_file(pad("{'descr': '<f4', 'fortran_order': False, 'shape': 2, }"), d8)),
        ("npz_bad_crc", "npz", bytes(flip_crc)),
        ("npz_bad_deflate", "npz", bytes(bad_deflate)),
        ("npz_truncated", "npz", open(path("stored.npz"), "rb").read()[:-30]),
    ]


FIDES_REFUSES = {"structured": "structured dtypes are not supported by npy.fd"}


def numpy_verdict(kind, b):
    try:
        if kind == "npy":
            np.load(io.BytesIO(b), allow_pickle=False)
        else:
            z = np.load(io.BytesIO(b), allow_pickle=False)
            for k in z.files:
                z[k]
        return False, ""
    except Exception as e:
        return True, "%s: %s" % (type(e).__name__, e)


def gen_bad():
    cases = []
    for cid, kind, b in bad_cases():
        name = "bad_%s.%s" % (cid, kind)
        with open(path(name), "wb") as f:
            f.write(b)
        refused, msg = numpy_verdict(kind, b)
        c = {"id": "bad/" + cid, "file": rel(name), "kind": kind,
             "refused": refused, "message": msg[:300]}
        if cid in FIDES_REFUSES:
            # NumPy reads it; npy.fd refuses it on purpose
            c["fides_refuses"] = True
            c["why"] = FIDES_REFUSES[cid]
        cases.append(c)
    out = {
        "name": "npy_bad",
        "function": "npy::npy_parse, npz_get (refusals)",
        "reference": "numpy %s np.load(allow_pickle=False)" % np.__version__,
        "generator": GEN,
        "tolerance": {"kind": "exact"},
        "cases": cases,
    }
    write_json("npy_bad.json", out)


def hx(x):
    return struct.pack(">d", float(x)).hex()


def gen_write():
    """Arrays the Fides writer builds from values (npy_from_f64 / npy_from_i64)
    and the file np.save writes for each: the bytes must be equal."""
    g = np.random.default_rng(260)
    spec = []

    def fl(cid, descr, shape, vals):
        v = np.asarray(vals, dtype=np.float64).reshape(shape)
        with np.errstate(all="ignore"):
            arr = v.astype(descr)
        name = "w_%s.npy" % cid
        np.save(path(name), arr)
        spec.append({"id": "write/" + cid, "descr": descr, "shape": list(shape),
                     "values": [hx(x) for x in v.reshape(-1)], "file": rel(name)})

    def it(cid, descr, shape, vals):
        arr = np.array(vals, dtype=descr).reshape(shape)
        name = "w_%s.npy" % cid
        np.save(path(name), arr)
        spec.append({"id": "write/" + cid, "descr": descr, "shape": list(shape),
                     "ints": ["%016x" % (int(x) & (2 ** 64 - 1)) for x in vals], "file": rel(name)})

    v = g.standard_normal(6)
    v[0] = 1.0000000596046448  # a tie in f32
    v[1] = 3.5e38              # f32 infinity
    fl("f4", "<f4", (2, 3), v)
    fl("f4_be", ">f4", (3,), g.standard_normal(3))
    fl("f8", "<f8", (2, 2), g.standard_normal(4))
    fl("f8_be", ">f8", (), [2.5])
    v2 = g.standard_normal(5) * 100
    v2[0] = 65520.0       # f16 infinity
    v2[1] = 2.0 ** -25    # a tie to 0
    fl("f2", "<f2", (5,), v2)
    fl("f2_be", ">f2", (1, 2), [1.5, -0.25])
    it("i1", "|i1", (3,), [-128, 0, 127])
    it("u1", "|u1", (2, 2), [0, 1, 254, 255])
    it("i2_be", ">i2", (2,), [-32768, 32767])
    it("u4", "<u4", (2,), [0, 2 ** 32 - 1])
    it("i8", "<i8", (3,), [-2 ** 63, -1, 2 ** 63 - 1])
    it("u8_be", ">u8", (2,), [2 ** 64 - 1, 7])
    it("b1", "|b1", (4,), [1, 0, 0, 1])
    fl("empty", "<f4", (0, 2), [])
    for s in spec:
        assert open(os.path.join(ROOT, s["file"]), "rb").read()[6:8] == b"\x01\x00"
    out = {
        "name": "npy_write",
        "function": "npy::npy_from_f64, npy_from_i64, npy_encode; npz_add (zip.fd)",
        "reference": "numpy %s np.save" % np.__version__,
        "generator": GEN,
        "note": "values are the f64 values given to npy_from_f64 (rounded to the descr's type by it, as astype rounds); ints are 64-bit patterns",
        "tolerance": {"kind": "exact"},
        "arrays": spec,
    }
    write_json("npy_write.json", out)


def write_json(name, obj):
    with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=1, ensure_ascii=True)
        f.write("\n")


def main():
    os.makedirs(os.path.join(ROOT, DATA), exist_ok=True)
    n = gen_arrays()
    gen_bad()
    gen_write()
    print("gen_npy: %d arrays" % n)


if __name__ == "__main__":
    main()

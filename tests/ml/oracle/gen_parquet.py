#!/usr/bin/env python3
"""Fixtures and oracle for stdlib/parquet.fd and stdlib/arrow.fd (aiml-roadmap AI36).

Writes, from the repository root:

  tests/ml/parquet/plain_none.parquet     no compression, no dictionary,
      required columns: INT64, INT32, DOUBLE, FLOAT, BYTE_ARRAY (UTF8),
      BOOLEAN, FIXED_LEN_BYTE_ARRAY(4)
  tests/ml/parquet/nulls_snappy.parquet   SNAPPY, dictionary on, optional
      columns with nulls
  tests/ml/parquet/dict_zstd.parquet      ZSTD, dictionary on, two row
      groups, repeated values
  tests/ml/parquet/gzip_v2.parquet        GZIP, DATA_PAGE_V2, nulls,
      dictionary on one column only
  tests/ml/parquet/pandas_snappy.parquet  DataFrame.to_parquet defaults
      (SNAPPY, dictionary): uint8, uint32 over 2^31, int8, float64 with a
      missing value, unicode strings with None, bool
  tests/ml/parquet/stream.arrows          an Arrow IPC stream, two record
      batches: int8, int32, int64, uint16, float32, float64, bool, utf8,
      with nulls
  tests/ml/oracle/parquet.json            one case per column of each file:
      the file, the column, its kind (int, float, str, bool), the rows and
      every value (floats as the 16 hex digits of their binary64 bits,
      null as null)

Writers. With pyarrow and pandas installed (pinned below; the oracle's
"reference" names the versions used) the files are written by pyarrow
(pq.write_table) and pandas (DataFrame.to_parquet), and the wanted values
are what pyarrow reads back from them. Without pyarrow (or with
--builtin) a small writer in this file makes files of the same layout
(Thrift compact footer, PLAIN / RLE_DICTIONARY / RLE pages, SNAPPY written
here, ZSTD from Python 3.14's compression.zstd, GZIP, DATA_PAGE_V2, and the
Arrow stream through the flatbuffers package); the wanted values are then
the source values. Those files check the reader against this writer only:
the AI36 goal needs the pyarrow run.

    pip install pyarrow==22.0.0 pandas==2.3.3
    python tests/ml/oracle/gen_parquet.py            # pyarrow when present
    python tests/ml/oracle/gen_parquet.py --builtin  # the writer below

Deterministic: fixed data, gzip with mtime 0.
"""

import gzip
import io
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
DATA = "tests/ml/parquet"
GEN = "tests/ml/oracle/gen_parquet.py"
PINNED = "pyarrow==22.0.0 pandas==2.3.3"


def path(name):
    return os.path.join(ROOT, DATA, name)


def rel(name):
    return DATA + "/" + name


def f64_hex(x):
    return struct.pack(">d", float(x)).hex()


def f32_round(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


# ─── The data ─────────────────────────────────────────────────────────────
# A column: (name, type, values); type is one of int64 int32 int8 uint8
# uint16 uint32 float64 float32 string bool fixed4. None is a null.

WORDS = ["alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta"]


def files():
    n = 24
    plain = [
        ("i64", "int64", [i * i * 1000003 - 7000000 for i in range(n)]),
        ("i32", "int32", [(i * 7919) % 65536 - 32768 for i in range(n)]),
        ("f64", "float64", [i * 0.125 - 1.5 + (i % 3) * 1e-9 for i in range(n)]),
        ("f32", "float32", [f32_round(i / 3.0 - 2.0) for i in range(n)]),
        ("s", "string", [WORDS[i % 8] + str(i) for i in range(n)]),
        ("b", "bool", [(i * 5) % 3 == 0 for i in range(n)]),
        ("fx", "fixed4", ["k%03d" % i for i in range(n)]),
    ]
    n = 30
    nulls = [
        ("i64", "int64", [None if i % 4 == 1 else i * 37 - 500 for i in range(n)]),
        ("f64", "float64", [None if i % 5 == 2 else (i % 6) * 2.5 for i in range(n)]),
        ("s", "string", [None if i % 3 == 0 else WORDS[i % 4] for i in range(n)]),
        ("b", "bool", [None if i % 7 == 3 else i % 2 == 0 for i in range(n)]),
        ("all_null", "int32", [None] * n),
    ]
    n = 50
    dictz = [
        ("cat", "string", [WORDS[(i * 3) % 5] for i in range(n)]),
        ("code", "int32", [(i // 4) % 6 for i in range(n)]),
        ("price", "float64", [[9.99, 19.5, 0.25][i % 3] for i in range(n)]),
        ("id", "int64", [100000 + i for i in range(n)]),
    ]
    n = 30
    v2 = [
        ("x", "float32", [None if i % 6 == 5 else f32_round(i * 0.1) for i in range(n)]),
        ("s", "string", [None if i % 4 == 2 else WORDS[i % 3] for i in range(n)]),
        ("n", "int64", [None if i % 9 == 0 else -i * 1234567 for i in range(n)]),
        ("b", "bool", [i % 3 != 1 for i in range(n)]),
    ]
    n = 20
    pdf = [
        ("u8", "uint8", [(i * 13) % 256 for i in range(n)]),
        ("u32", "uint32", [4000000000 - i * 99991 for i in range(n)]),
        ("i8", "int8", [(i * 11) % 256 - 128 for i in range(n)]),
        ("v", "float64", [None if i == 7 else i * 1.75 for i in range(n)]),
        ("name", "string", [None if i == 4 else ["café", "日本", "naïve", "plain"][i % 4] + str(i) for i in range(n)]),
        ("flag", "bool", [i % 4 == 0 for i in range(n)]),
    ]
    return [
        dict(name="plain_none", cols=plain, codec="none", dictionary=False, page="1.0", rg=None, required=True, pandas=False),
        dict(name="nulls_snappy", cols=nulls, codec="snappy", dictionary=True, page="1.0", rg=None, required=False, pandas=False),
        dict(name="dict_zstd", cols=dictz, codec="zstd", dictionary=True, page="1.0", rg=25, required=False, pandas=False),
        dict(name="gzip_v2", cols=v2, codec="gzip", dictionary=["s"], page="2.0", rg=None, required=False, pandas=False),
        dict(name="pandas_snappy", cols=pdf, codec="snappy", dictionary=True, page="1.0", rg=None, required=False, pandas=True),
    ]


def stream_batches():
    def batch(k, n):
        return [
            ("i8", "int8", [None if (i + k) % 5 == 0 else (i * 37 + k) % 256 - 128 for i in range(n)]),
            ("i32", "int32", [i * 100003 - 50 * k for i in range(n)]),
            ("i64", "int64", [None if i == 3 else (i - k) * 10**12 for i in range(n)]),
            ("u16", "uint16", [(i * 4099 + k) % 65536 for i in range(n)]),
            ("f32", "float32", [f32_round(i * 0.3 - k) for i in range(n)]),
            ("f64", "float64", [None if i % 4 == 3 else i / 7.0 + k for i in range(n)]),
            ("ok", "bool", [None if i == 1 else (i + k) % 2 == 0 for i in range(n)]),
            ("txt", "string", [None if i % 6 == 2 else "row" + str(k) + "_" + str(i) * (i % 3) for i in range(n)]),
        ]
    return [batch(0, 11), batch(1, 6)]


KIND = {"int64": "int", "int32": "int", "int8": "int", "uint8": "int", "uint16": "int", "uint32": "int",
        "float64": "float", "float32": "float", "string": "str", "fixed4": "str", "bool": "bool"}


def json_value(kind, v):
    if v is None:
        return None
    if kind == "float":
        return f64_hex(v)
    if kind == "bool":
        return bool(v)
    if kind == "int":
        return int(v)
    if isinstance(v, bytes):
        return v.decode("utf-8")
    return v


# ─── The pyarrow writer ───────────────────────────────────────────────────

def pa_type(pa, t):
    return {"int64": pa.int64(), "int32": pa.int32(), "int8": pa.int8(), "uint8": pa.uint8(),
            "uint16": pa.uint16(), "uint32": pa.uint32(), "float64": pa.float64(),
            "float32": pa.float32(), "string": pa.string(), "bool": pa.bool_(),
            "fixed4": pa.binary(4)}[t]


def pa_table(pa, cols):
    arrays = []
    for name, t, vals in cols:
        if t == "fixed4":
            vals = [None if v is None else v.encode("ascii") for v in vals]
        arrays.append(pa.array(vals, type=pa_type(pa, t)))
    return pa.table(arrays, names=[c[0] for c in cols])


def write_pyarrow(spec):
    import pandas as pd
    import pyarrow as pa
    import pyarrow.parquet as pq
    p = path(spec["name"] + ".parquet")
    if spec["pandas"]:
        df = pd.DataFrame({name: pd.Series(vals, dtype={"uint8": "uint8", "uint32": "uint32", "int8": "int8",
                                                        "float64": "float64", "string": "object",
                                                        "bool": "bool"}[t])
                           for name, t, vals in spec["cols"]})
        df.to_parquet(p, engine="pyarrow", index=False)
    else:
        kw = dict(compression=spec["codec"], use_dictionary=spec["dictionary"],
                  data_page_version=spec["page"])
        if spec["rg"]:
            kw["row_group_size"] = spec["rg"]
        t = pa_table(pa, spec["cols"])
        if spec["required"]:
            t = t.cast(pa.schema([pa.field(f.name, f.type, nullable=False) for f in t.schema]))
        pq.write_table(t, p, **kw)
    back = pq.read_table(p)
    return {name: back.column(name).to_pylist() for name in back.column_names}


def write_pyarrow_stream(batches):
    import pyarrow as pa
    p = path("stream.arrows")
    tables = [pa_table(pa, b) for b in batches]
    with open(p, "wb") as f:
        w = pa.ipc.new_stream(f, tables[0].schema)
        for t in tables:
            for rb in t.to_batches():
                w.write_batch(rb)
        w.close()
    with open(p, "rb") as f:
        back = pa.ipc.open_stream(f).read_all()
    return {name: back.column(name).to_pylist() for name in back.column_names}


# ─── The built-in writer ──────────────────────────────────────────────────

class Thrift:
    """Thrift compact protocol writer."""

    def __init__(self):
        self.b = bytearray()
        self.last = [0]

    def varint(self, v):
        while v >= 128:
            self.b.append((v & 127) | 128)
            v >>= 7
        self.b.append(v)

    def zz(self, v):
        self.varint((v << 1) ^ (v >> 63))

    def field(self, fid, t):
        d = fid - self.last[-1]
        if 0 < d <= 15:
            self.b.append((d << 4) | t)
        else:
            self.b.append(t)
            self.zz(fid)
        self.last[-1] = fid

    def i(self, fid, v, t=5):
        self.field(fid, t)
        self.zz(v)

    def i64(self, fid, v):
        self.i(fid, v, 6)

    def boolf(self, fid, v):
        self.field(fid, 1 if v else 2)

    def binary(self, fid, data):
        if isinstance(data, str):
            data = data.encode("utf-8")
        self.field(fid, 8)
        self.varint(len(data))
        self.b += data

    def list_header(self, fid, etype, n):
        self.field(fid, 9)
        if n < 15:
            self.b.append((n << 4) | etype)
        else:
            self.b.append(0xF0 | etype)
            self.varint(n)

    def begin(self, fid=None):
        if fid is not None:
            self.field(fid, 12)
        self.last.append(0)

    def end(self):
        self.b.append(0)
        self.last.pop()


def snappy_compress(data):
    """Raw Snappy block: literals and copies (1- and 2-byte offsets)."""
    out = bytearray()
    n = len(data)
    v = n
    while v >= 128:
        out.append((v & 127) | 128)
        v >>= 7
    out.append(v)
    table = {}
    lit = 0
    i = 0

    def literal(a, b):
        ln = b - a
        if ln == 0:
            return
        if ln <= 60:
            out.append((ln - 1) << 2)
        elif ln <= 256:
            out.append(60 << 2)
            out.append(ln - 1)
        else:
            out.append(61 << 2)
            out.extend(struct.pack("<H", ln - 1))
        out.extend(data[a:b])

    while i + 4 <= n:
        key = bytes(data[i:i + 4])
        cand = table.get(key)
        table[key] = i
        if cand is not None and i - cand < 65536:
            m = 4
            while i + m < n and data[cand + m] == data[i + m] and m < 64:
                m += 1
            literal(lit, i)
            off = i - cand
            if 4 <= m <= 11 and off < 2048:
                out.append(1 | ((m - 4) << 2) | ((off >> 8) << 5))
                out.append(off & 255)
            else:
                out.append(2 | ((m - 1) << 2))
                out += struct.pack("<H", off)
            i += m
            lit = i
        else:
            i += 1
    literal(lit, n)
    return bytes(out)


def compress(codec, data):
    if codec == "none":
        return data
    if codec == "snappy":
        return snappy_compress(data)
    if codec == "gzip":
        return gzip.compress(data, mtime=0)
    if codec == "zstd":
        import compression.zstd as zstd
        return zstd.compress(data)
    raise ValueError(codec)


CODEC = {"none": 0, "snappy": 1, "gzip": 2, "zstd": 6}
PTYPE = {"bool": 0, "int32": 1, "int8": 1, "uint8": 1, "uint16": 1, "uint32": 1, "int64": 2,
         "float32": 4, "float64": 5, "string": 6, "fixed4": 7}
CONV = {"string": 0, "uint8": 11, "uint16": 12, "uint32": 13, "int8": 15}


def hybrid(values, width):
    """RLE / bit-packed hybrid: RLE runs for 8 or more equal values, else
    bit-packed groups of 8."""
    out = bytearray()
    nb = (width + 7) // 8
    i = 0
    n = len(values)
    while i < n:
        j = i
        while j < n and values[j] == values[i]:
            j += 1
        if j - i >= 8:
            h = (j - i) << 1
            while h >= 128:
                out.append((h & 127) | 128)
                h >>= 7
            out.append(h)
            out += values[i].to_bytes(nb, "little") if nb else b""
            i = j
            continue
        k = i
        group = []
        while k < n and len(group) < 8:
            group.append(values[k])
            k += 1
        out.append((1 << 1) | 1)
        acc = 0
        for t, v in enumerate(group):
            acc |= v << (t * width)
        out += acc.to_bytes(width, "little")
        i = k
    return bytes(out)


def plain(t, vals):
    b = bytearray()
    if t == "bool":
        acc = 0
        for i, v in enumerate(vals):
            acc |= (1 if v else 0) << i
        return acc.to_bytes((len(vals) + 7) // 8, "little")
    for v in vals:
        if t in ("int32", "int8", "uint8", "uint16"):
            b += struct.pack("<i", v)
        elif t == "uint32":
            b += struct.pack("<I", v)
        elif t == "int64":
            b += struct.pack("<q", v)
        elif t == "float32":
            b += struct.pack("<f", v)
        elif t == "float64":
            b += struct.pack("<d", v)
        elif t == "string":
            e = v.encode("utf-8")
            b += struct.pack("<I", len(e)) + e
        elif t == "fixed4":
            b += v.encode("ascii")
    return bytes(b)


def page_header(kind, usize, csize, nv, enc, extra=None):
    w = Thrift()
    w.begin()
    w.i(1, kind)
    w.i(2, usize)
    w.i(3, csize)
    if kind == 0:
        w.begin(5)
        w.i(1, nv)
        w.i(2, enc)
        w.i(3, 3)
        w.i(4, 3)
        w.end()
    elif kind == 2:
        w.begin(7)
        w.i(1, nv)
        w.i(2, enc)
        w.end()
    else:
        nnulls, nrows, dlen = extra
        w.begin(8)
        w.i(1, nv)
        w.i(2, nnulls)
        w.i(3, nrows)
        w.i(4, enc)
        w.i(5, dlen)
        w.i(6, 0)
        w.boolf(7, True)
        w.end()
    w.end()
    return bytes(w.b)


def write_chunk(out, spec, name, t, vals, optional):
    codec = spec["codec"]
    use_dict = spec["dictionary"] if isinstance(spec["dictionary"], bool) else name in spec["dictionary"]
    use_dict = use_dict and t != "bool"
    present = [v for v in vals if v is not None]
    defs = [0 if v is None else 1 for v in vals]
    start = len(out)
    dict_off = None
    encs = []
    usize_total = 0
    if use_dict:
        uniq = []
        index = {}
        for v in present:
            if v not in index:
                index[v] = len(uniq)
                uniq.append(v)
        raw = plain(t, uniq)
        comp = compress(codec, raw)
        h = page_header(2, len(raw), len(comp), len(uniq), 2)
        dict_off = len(out)
        out += h + comp
        usize_total += len(h) + len(raw)
        width = max(1, (len(uniq) - 1).bit_length())
        values = bytes([width]) + hybrid([index[v] for v in present], width)
        enc = 8
        encs = [8, 0, 3]
    else:
        if spec["page"] == "2.0" and t == "bool":
            body = hybrid([1 if v else 0 for v in present], 1)
            values = struct.pack("<I", len(body)) + body
            enc = 3
        else:
            values = plain(t, present)
            enc = 0
        encs = [enc, 3]
    data_off = len(out)
    if spec["page"] == "1.0":
        raw = b""
        if optional:
            lv = hybrid(defs, 1)
            raw = struct.pack("<I", len(lv)) + lv
        raw += values
        comp = compress(codec, raw)
        h = page_header(0, len(raw), len(comp), len(vals), enc)
        out += h + comp
        usize_total += len(h) + len(raw)
    else:
        lv = hybrid(defs, 1) if optional else b""
        comp = compress(codec, values)
        h = page_header(3, len(lv) + len(values), len(lv) + len(comp), len(vals), enc,
                        (len(vals) - len(present), len(vals), len(lv)))
        out += h + lv + comp
        usize_total += len(h) + len(lv) + len(values)
    return dict(start=start, data_off=data_off, dict_off=dict_off, encs=encs, num=len(vals),
                usize=usize_total, csize=len(out) - start, t=t, name=name)


def write_builtin(spec):
    cols = spec["cols"]
    n = len(cols[0][2])
    rg = spec["rg"] or n
    optional = not spec["required"]
    out = bytearray(b"PAR1")
    groups = []
    for a in range(0, n, rg):
        chunks = [write_chunk(out, spec, name, t, vals[a:a + rg], optional) for name, t, vals in cols]
        groups.append((min(rg, n - a), chunks))
    w = Thrift()
    w.begin()
    w.i(1, 1)
    w.list_header(2, 12, len(cols) + 1)
    w.begin()
    w.binary(4, "schema")
    w.i(5, len(cols))
    w.end()
    for name, t, vals in cols:
        w.begin()
        w.i(1, PTYPE[t])
        if t == "fixed4":
            w.i(2, 4)
        w.i(3, 1 if optional else 0)
        w.binary(4, name)
        if t in CONV:
            w.i(6, CONV[t])
        w.end()
    w.i64(3, n)
    w.list_header(4, 12, len(groups))
    for rows, chunks in groups:
        w.begin()
        w.list_header(1, 12, len(chunks))
        for c in chunks:
            w.begin()
            w.i64(2, c["start"])
            w.begin(3)
            w.i(1, PTYPE[c["t"]])
            w.list_header(2, 5, len(c["encs"]))
            for e in c["encs"]:
                w.zz(e)
            w.list_header(3, 8, 1)
            e = c["name"].encode("utf-8")
            w.varint(len(e))
            w.b += e
            w.i(4, CODEC[spec["codec"]])
            w.i64(5, c["num"])
            w.i64(6, c["usize"])
            w.i64(7, c["csize"])
            w.i64(9, c["data_off"])
            if c["dict_off"] is not None:
                w.i64(11, c["dict_off"])
            w.end()
            w.end()
        w.i64(2, sum(c["usize"] for c in chunks))
        w.i64(3, rows)
        w.end()
    w.binary(6, "fid gen_parquet.py built-in writer")
    w.end()
    out += w.b + struct.pack("<I", len(w.b)) + b"PAR1"
    with open(path(spec["name"] + ".parquet"), "wb") as f:
        f.write(out)
    return {name: vals for name, t, vals in cols}


ARROW_TYPE = {"int8": (2, 8, True), "int32": (2, 32, True), "int64": (2, 64, True), "uint16": (2, 16, False),
              "float32": (3, 1), "float64": (3, 2), "bool": (6,), "string": (5,)}


def fb_message(build_header, header_type, body_len):
    import flatbuffers
    b = flatbuffers.Builder(256)
    head = build_header(b)
    b.StartObject(5)
    b.PrependInt16Slot(0, 4, 0)
    b.PrependUint8Slot(1, header_type, 0)
    b.PrependUOffsetTRelativeSlot(2, head, 0)
    b.PrependInt64Slot(3, body_len, 0)
    b.Finish(b.EndObject())
    return bytes(b.Output())


def arrow_schema(cols):
    def build(b):
        fields = []
        for name, t, _ in cols:
            spec = ARROW_TYPE[t]
            nm = b.CreateString(name)
            if spec[0] == 2:
                b.StartObject(2)
                b.PrependInt32Slot(0, spec[1], 0)
                b.PrependBoolSlot(1, spec[2], False)
            elif spec[0] == 3:
                b.StartObject(1)
                b.PrependInt16Slot(0, spec[1], 0)
            else:
                b.StartObject(0)
            ty = b.EndObject()
            b.StartVector(4, 0, 4)
            children = b.EndVector()
            b.StartObject(7)
            b.PrependUOffsetTRelativeSlot(0, nm, 0)
            b.PrependBoolSlot(1, True, False)
            b.PrependUint8Slot(2, spec[0], 0)
            b.PrependUOffsetTRelativeSlot(3, ty, 0)
            b.PrependUOffsetTRelativeSlot(5, children, 0)
            fields.append(b.EndObject())
        b.StartVector(4, len(fields), 4)
        for f in reversed(fields):
            b.PrependUOffsetTRelative(f)
        fv = b.EndVector()
        b.StartObject(4)
        b.PrependInt16Slot(0, 0, 0)
        b.PrependUOffsetTRelativeSlot(1, fv, 0)
        return b.EndObject()
    return build


def pad8(b):
    return b + b"\0" * ((-len(b)) % 8)


def arrow_batch(cols):
    n = len(cols[0][2])
    body = bytearray()
    nodes = []
    bufs = []

    def add(data):
        bufs.append((len(body), len(data)))
        body.extend(pad8(data))

    for name, t, vals in cols:
        nulls = sum(1 for v in vals if v is None)
        nodes.append((n, nulls))
        if nulls:
            acc = 0
            for i, v in enumerate(vals):
                if v is not None:
                    acc |= 1 << i
            add(acc.to_bytes((n + 7) // 8, "little"))
        else:
            add(b"")
        if t == "bool":
            acc = 0
            for i, v in enumerate(vals):
                if v:
                    acc |= 1 << i
            add(acc.to_bytes((n + 7) // 8, "little"))
        elif t == "string":
            offs = [0]
            data = bytearray()
            for v in vals:
                if v is not None:
                    data += v.encode("utf-8")
                offs.append(len(data))
            add(struct.pack("<%di" % len(offs), *offs))
            add(bytes(data))
        else:
            fmt = {"int8": "b", "int32": "i", "int64": "q", "uint16": "H", "float32": "f", "float64": "d"}[t]
            add(struct.pack("<%d%s" % (n, fmt), *[0 if v is None else v for v in vals]))

    def build(b):
        b.StartVector(16, len(nodes), 8)
        for ln, nn in reversed(nodes):
            b.Prep(8, 16)
            b.PrependInt64(nn)
            b.PrependInt64(ln)
        nv = b.EndVector()
        b.StartVector(16, len(bufs), 8)
        for off, ln in reversed(bufs):
            b.Prep(8, 16)
            b.PrependInt64(ln)
            b.PrependInt64(off)
        bv = b.EndVector()
        b.StartObject(5)
        b.PrependInt64Slot(0, n, 0)
        b.PrependUOffsetTRelativeSlot(1, nv, 0)
        b.PrependUOffsetTRelativeSlot(2, bv, 0)
        return b.EndObject()
    return build, bytes(body)


def frame(meta, body):
    meta = meta + b"\0" * ((-(len(meta) + 8)) % 8)
    return b"\xff\xff\xff\xff" + struct.pack("<i", len(meta)) + meta + body


def write_builtin_stream(batches):
    out = frame(fb_message(arrow_schema(batches[0]), 1, 0), b"")
    for cols in batches:
        build, body = arrow_batch(cols)
        out += frame(fb_message(build, 3, len(body)), body)
    out += b"\xff\xff\xff\xff\0\0\0\0"
    with open(path("stream.arrows"), "wb") as f:
        f.write(out)
    merged = {}
    for cols in batches:
        for name, t, vals in cols:
            merged.setdefault(name, []).extend(vals)
    return merged


# ─── Main ─────────────────────────────────────────────────────────────────

def main(argv):
    builtin = "--builtin" in argv
    if not builtin:
        try:
            import pandas  # noqa: F401
            import pyarrow  # noqa: F401
        except ImportError:
            print("gen_parquet.py: pyarrow/pandas not installed: using the built-in writer", file=sys.stderr)
            builtin = True
    os.makedirs(path(""), exist_ok=True)
    if builtin:
        reference = "gen_parquet.py built-in writer (NOT pyarrow; " + PINNED + " not installed)"
    else:
        import pandas
        import pyarrow
        reference = "pyarrow %s, pandas %s (pinned: %s); values as pyarrow reads them back" % (
            pyarrow.__version__, pandas.__version__, PINNED)
    cases = []
    for spec in files():
        got = write_builtin(spec) if builtin else write_pyarrow(spec)
        for name, t, vals in spec["cols"]:
            kind = KIND[t]
            back = got[name]
            cases.append({"id": spec["name"] + "/" + name, "format": "parquet",
                          "file": rel(spec["name"] + ".parquet"), "column": name, "kind": kind,
                          "rows": len(back), "values": [json_value(kind, v) for v in back]})
    batches = stream_batches()
    got = write_builtin_stream(batches) if builtin else write_pyarrow_stream(batches)
    for name, t, _ in batches[0]:
        kind = KIND[t]
        back = got[name]
        cases.append({"id": "stream/" + name, "format": "arrow", "file": rel("stream.arrows"),
                      "column": name, "kind": kind, "rows": len(back),
                      "values": [json_value(kind, v) for v in back]})
    doc = {"name": "parquet", "function": "parquet::pq_read, arrow::ar_read",
           "reference": reference, "generator": GEN, "tolerance": {"kind": "exact"}, "cases": cases}
    with open(os.path.join(HERE, "parquet.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    for name in sorted(os.listdir(path(""))):
        print("%-24s %6d bytes" % (name, os.path.getsize(path(name))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

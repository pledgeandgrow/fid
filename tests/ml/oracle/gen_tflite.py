#!/usr/bin/env python3
"""Fixtures and oracle for stdlib/tflite.fd (aiml-roadmap AI35).

Writes, from the repository root, tests/ml/tflite/*.tflite and
tests/ml/oracle/tflite.json (one case per model, input and int8 SOFTMAX
kernel: the input, the wanted output, the tolerance; plus one case per
model listing its operators).

Two sources.

1. TensorFlow (when `import tensorflow` works, pinned below): two Keras
   models with seeded random weights, an MNIST-shaped MLP (28x28x1:
   Flatten, Dense relu, Dense tanh + Dense sigmoid, Add, Dense, Softmax)
   and a CIFAR-10-shaped CNN (32x32x3: Conv2D relu6, DepthwiseConv2D
   depth_multiplier 2 relu, MaxPool, Conv2D stride 2, AveragePool,
   Flatten, Dense, Softmax), each converted to float32 and to full int8
   (int8 input and output, a seeded representative dataset). The wanted
   outputs are the TFLite interpreter's: with the reference kernels
   (OpResolverType.BUILTIN_REF; the cases with "softmax": "fixed") and with
   the builtin kernels without delegates (BUILTIN_WITHOUT_DEFAULT_DELEGATES;
   "softmax": "table"). `--train` trains the two models a few epochs on
   the real MNIST / CIFAR-10 (downloads them) instead of random weights.

2. Always: a writer in this file (the flatbuffers package, no schema
   module needed) makes four small models directly:
     fc_softmax_f32  FULLY_CONNECTED + SOFTMAX, input [1, 4]; the wanted
                     output computed by hand (below)
     ops_f32         CONV_2D (SAME, RELU6), CONV_2D (dilation 2, stride 2),
                     DEPTHWISE_CONV_2D (depth_multiplier 2, RELU),
                     MAX_POOL_2D, AVERAGE_POOL_2D (SAME, clipped windows),
                     RESHAPE, FULLY_CONNECTED, LOGISTIC, TANH, ADD (with a
                     broadcast constant), ADD, FULLY_CONNECTED, SOFTMAX
                     (beta 0.5); wanted: float64 numpy loops below
     ops_i8          the same kinds in int8 (per-channel conv/depthwise,
                     per-tensor FULLY_CONNECTED, LOGISTIC/TANH tables, ADD,
                     SOFTMAX in both kernels); wanted: this file's Python
                     port of TFLite's reference integer kernels
     quant_io_i8     QUANTIZE, per-channel FULLY_CONNECTED, RELU6,
                     DEQUANTIZE (float in, float out)
   Those check the reader and the kernels against this file only, not
   against TensorFlow Lite: the AI35 goal needs the TensorFlow run.

    pip install tensorflow==2.20.0 flatbuffers numpy
    python tests/ml/oracle/gen_tflite.py             # TF when present
    python tests/ml/oracle/gen_tflite.py --builtin   # the writer only
    python tests/ml/oracle/gen_tflite.py --train     # trained MNIST/CIFAR

Deterministic: fixed seeds, no time or machine dependence (TF's own
conversion aside).
"""

import json
import math
import os
import struct
import sys

import flatbuffers
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
DATA = "tests/ml/tflite"
GEN = "tests/ml/oracle/gen_tflite.py"
PINNED = "tensorflow==2.20.0"

# schema.fbs values
FLOAT32, INT32, INT8 = 0, 2, 9
ADD, AVG_POOL, CONV, DWCONV, DEQUANTIZE, FC = 0, 1, 3, 4, 6, 9
LOGISTIC, MAX_POOL, RELU6, RESHAPE, SOFTMAX, TANH, QUANTIZE = 14, 17, 21, 22, 25, 28, 114
SAME, VALID = 0, 1
A_NONE, A_RELU, A_RELU6 = 0, 1, 3
NAMES = {ADD: "ADD", AVG_POOL: "AVERAGE_POOL_2D", CONV: "CONV_2D",
         DWCONV: "DEPTHWISE_CONV_2D", DEQUANTIZE: "DEQUANTIZE",
         FC: "FULLY_CONNECTED", LOGISTIC: "LOGISTIC", MAX_POOL: "MAX_POOL_2D",
         19: "RELU", RELU6: "RELU6", RESHAPE: "RESHAPE", SOFTMAX: "SOFTMAX",
         TANH: "TANH", QUANTIZE: "QUANTIZE"}


def f64_hex(x):
    return struct.pack(">d", float(x)).hex()


def f32(x):
    return float(np.float32(x))


def rnd(x):
    """std::round: halves away from zero."""
    return int(math.floor(abs(x) + 0.5)) * (1 if x >= 0 else -1)


# ─── The .tflite writer ──────────────────────────────────────────────────

class Model:
    """Tensors, buffers and operators of one subgraph, then to_bytes()."""

    def __init__(self, desc):
        self.desc = desc
        self.tensors = []
        self.buffers = [b""]
        self.ops = []
        self.codes = []
        self.inputs = []
        self.outputs = []

    def tensor(self, name, shape, ttype, data=None, scale=None, zp=None, qdim=0):
        buf = 0
        if data is not None:
            if ttype == FLOAT32:
                raw = np.asarray(data, dtype="<f4").tobytes()
            elif ttype == INT32:
                raw = np.asarray(data, dtype="<i4").tobytes()
            else:
                raw = np.asarray(data, dtype="i1").tobytes()
            self.buffers.append(raw)
            buf = len(self.buffers) - 1
        if scale is not None and not isinstance(scale, (list, tuple, np.ndarray)):
            scale = [scale]
        if zp is not None and not isinstance(zp, (list, tuple, np.ndarray)):
            zp = [zp]
        self.tensors.append(dict(name=name, shape=list(shape), type=ttype, buffer=buf,
                                 scale=None if scale is None else [f32(s) for s in scale],
                                 zp=None if zp is None else [int(z) for z in zp], qdim=qdim))
        return len(self.tensors) - 1

    def op(self, code, inputs, outputs, opt_type=0, opts=()):
        """opts: (slot, kind, value, default), kind u8 i32 f32 bool ivec."""
        if code not in self.codes:
            self.codes.append(code)
        self.ops.append(dict(code=self.codes.index(code), inputs=inputs, outputs=outputs,
                             opt_type=opt_type, opts=list(opts), name=NAMES[code]))

    def to_bytes(self):
        b = flatbuffers.Builder(1024)

        def ivec(vals):
            b.StartVector(4, len(vals), 4)
            for v in reversed(vals):
                b.PrependInt32(int(v))
            return b.EndVector()

        def fvec(vals):
            b.StartVector(4, len(vals), 4)
            for v in reversed(vals):
                b.PrependFloat32(float(v))
            return b.EndVector()

        def lvec(vals):
            b.StartVector(8, len(vals), 8)
            for v in reversed(vals):
                b.PrependInt64(int(v))
            return b.EndVector()

        def ovec(offs):
            b.StartVector(4, len(offs), 4)
            for o in reversed(offs):
                b.PrependUOffsetTRelative(o)
            return b.EndVector()

        bufs = []
        for raw in self.buffers:
            data = b.CreateByteVector(raw) if raw else None
            b.StartObject(1)
            if data is not None:
                b.PrependUOffsetTRelativeSlot(0, data, 0)
            bufs.append(b.EndObject())
        tens = []
        for t in self.tensors:
            name = b.CreateString(t["name"])
            shape = ivec(t["shape"])
            q = None
            if t["scale"] is not None:
                sc = fvec(t["scale"])
                zp = lvec(t["zp"])
                b.StartObject(7)
                b.PrependUOffsetTRelativeSlot(2, sc, 0)
                b.PrependUOffsetTRelativeSlot(3, zp, 0)
                b.PrependInt32Slot(6, t["qdim"], 0)
                q = b.EndObject()
            b.StartObject(5)
            b.PrependUOffsetTRelativeSlot(0, shape, 0)
            b.PrependInt8Slot(1, t["type"], 0)
            b.PrependUint32Slot(2, t["buffer"], 0)
            b.PrependUOffsetTRelativeSlot(3, name, 0)
            if q is not None:
                b.PrependUOffsetTRelativeSlot(4, q, 0)
            tens.append(b.EndObject())
        ops = []
        for o in self.ops:
            vecs = {}
            for (slot, kind, val, dflt) in o["opts"]:
                if kind == "ivec":
                    vecs[slot] = ivec(val)
            opt = None
            if o["opt_type"]:
                b.StartObject(8)
                for (slot, kind, val, dflt) in o["opts"]:
                    if kind == "u8":
                        b.PrependUint8Slot(slot, val, dflt)
                    elif kind == "i32":
                        b.PrependInt32Slot(slot, val, dflt)
                    elif kind == "f32":
                        b.PrependFloat32Slot(slot, val, dflt)
                    elif kind == "bool":
                        b.PrependBoolSlot(slot, val, dflt)
                    elif kind == "ivec":
                        b.PrependUOffsetTRelativeSlot(slot, vecs[slot], 0)
                opt = b.EndObject()
            ins = ivec(o["inputs"])
            outs = ivec(o["outputs"])
            b.StartObject(5)
            b.PrependUint32Slot(0, o["code"], 0)
            b.PrependUOffsetTRelativeSlot(1, ins, 0)
            b.PrependUOffsetTRelativeSlot(2, outs, 0)
            if opt is not None:
                b.PrependUint8Slot(3, o["opt_type"], 0)
                b.PrependUOffsetTRelativeSlot(4, opt, 0)
            ops.append(b.EndObject())
        tv = ovec(tens)
        iv = ivec(self.inputs)
        outv = ivec(self.outputs)
        ov = ovec(ops)
        sname = b.CreateString("main")
        b.StartObject(5)
        b.PrependUOffsetTRelativeSlot(0, tv, 0)
        b.PrependUOffsetTRelativeSlot(1, iv, 0)
        b.PrependUOffsetTRelativeSlot(2, outv, 0)
        b.PrependUOffsetTRelativeSlot(3, ov, 0)
        b.PrependUOffsetTRelativeSlot(4, sname, 0)
        sg = b.EndObject()
        codes = []
        for c in self.codes:
            b.StartObject(4)
            b.PrependInt8Slot(0, min(c, 127), 0)
            b.PrependInt32Slot(2, 1, 1)
            b.PrependInt32Slot(3, c, 0)
            codes.append(b.EndObject())
        cv = ovec(codes)
        sgv = ovec([sg])
        bv = ovec(bufs)
        desc = b.CreateString(self.desc)
        b.StartObject(5)
        b.PrependUint32Slot(0, 3, 0)
        b.PrependUOffsetTRelativeSlot(1, cv, 0)
        b.PrependUOffsetTRelativeSlot(2, sgv, 0)
        b.PrependUOffsetTRelativeSlot(3, desc, 0)
        b.PrependUOffsetTRelativeSlot(4, bv, 0)
        root = b.EndObject()
        b.Finish(root, file_identifier=b"TFL3")
        return bytes(b.Output())


def conv_opts(pad, sw, sh, act, dw=1, dh=1):
    return 1, [(0, "u8", pad, 0), (1, "i32", sw, 0), (2, "i32", sh, 0), (3, "u8", act, 0),
               (4, "i32", dw, 1), (5, "i32", dh, 1)]


def dw_opts(pad, sw, sh, dm, act, dw=1, dh=1):
    return 2, [(0, "u8", pad, 0), (1, "i32", sw, 0), (2, "i32", sh, 0), (3, "i32", dm, 0),
               (4, "u8", act, 0), (5, "i32", dw, 1), (6, "i32", dh, 1)]


def pool_opts(pad, sw, sh, fw, fh, act=0):
    return 5, [(0, "u8", pad, 0), (1, "i32", sw, 0), (2, "i32", sh, 0), (3, "i32", fw, 0),
               (4, "i32", fh, 0), (5, "u8", act, 0)]


def fc_opts(act):
    return 8, [(0, "u8", act, 0)]


def softmax_opts(beta):
    return 9, [(0, "f32", beta, 0.0)]


def add_opts(act):
    return 11, [(0, "u8", act, 0)]


def reshape_opts(shape):
    return 17, [(0, "ivec", shape, None)]


# ─── Reference kernels (NHWC; float or TFLite's integer arithmetic) ─────

def out_size(pad, n, f, s, d):
    eff = (f - 1) * d + 1
    return (n + s - 1) // s if pad == SAME else (n + s - eff) // s


def pad_of(s, d, n, f, o):
    eff = (f - 1) * d + 1
    return max((o - 1) * s + eff - n, 0) // 2


def wrap32(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v >= (1 << 31) else v


def srdhm(a, b):
    if a == b == -(1 << 31):
        return (1 << 31) - 1
    ab = a * b
    nudge = (1 << 30) if ab >= 0 else 1 - (1 << 30)
    s = ab + nudge
    q = s // (1 << 31) if s >= 0 else -((-s) // (1 << 31))
    return wrap32(q)


def rdbp(x, e):
    mask = (1 << e) - 1
    rem = x & mask
    th = (mask >> 1) + (1 if x < 0 else 0)
    return (x >> e) + (1 if rem > th else 0)


def mbqm(x, qm, shift):
    ls = shift if shift > 0 else 0
    rs = 0 if shift > 0 else -shift
    return rdbp(srdhm(wrap32(x * (1 << ls)), qm), rs)


def qmult(m):
    if m <= 0:
        return 0, 0
    q, e = math.frexp(m)
    qf = rnd(q * (1 << 31))
    if qf == (1 << 31):
        qf //= 2
        e += 1
    if e < -31:
        e, qf = 0, 0
    return qf, e


def act_range(act, scale, zp):
    lo, hi = -128, 127
    qz = lambda f: zp + rnd(f32(np.float32(f) / np.float32(scale)))
    if act == A_RELU:
        lo = max(lo, qz(0.0))
    elif act == A_RELU6:
        lo, hi = max(lo, qz(0.0)), min(hi, qz(6.0))
    return lo, hi


def act_f(act, v):
    if act == A_RELU:
        return max(v, 0.0)
    if act == A_RELU6:
        return min(max(v, 0.0), 6.0)
    return v


def conv(x, w, bias, pad, sh, sw, dh, dw, act, dwise, q=None):
    """x [N,H,W,C]; w [OC,FH,FW,IC] or [1,FH,FW,OC]. q: dict with in_zp,
    mults, shifts, out_zp, lo, hi for int8 (else float)."""
    n, ih, iw, ic = x.shape
    fh, fw = w.shape[1], w.shape[2]
    oc = w.shape[3] if dwise else w.shape[0]
    dm = oc // ic
    oh, ow = out_size(pad, ih, fh, sh, dh), out_size(pad, iw, fw, sw, dw)
    ph, pw = pad_of(sh, dh, ih, fh, oh), pad_of(sw, dw, iw, fw, ow)
    out = np.zeros((n, oh, ow, oc), dtype=np.int64 if q else np.float64)
    for b in range(n):
        for oy in range(oh):
            for ox in range(ow):
                for o in range(oc):
                    chans = [o // dm] if dwise else range(ic)
                    acc = 0 if q else 0.0
                    for fy in range(fh):
                        iy = oy * sh - ph + dh * fy
                        if not 0 <= iy < ih:
                            continue
                        for fx in range(fw):
                            ix = ox * sw - pw + dw * fx
                            if not 0 <= ix < iw:
                                continue
                            for c in chans:
                                wv = w[0, fy, fx, o] if dwise else w[o, fy, fx, c]
                                if q:
                                    acc += int(wv) * (int(x[b, iy, ix, c]) - q["in_zp"])
                                else:
                                    acc += float(x[b, iy, ix, c]) * float(wv)
                    if bias is not None:
                        acc += int(bias[o]) if q else float(bias[o])
                    if q:
                        v = mbqm(wrap32(acc), q["mults"][o], q["shifts"][o]) + q["out_zp"]
                        out[b, oy, ox, o] = min(max(v, q["lo"]), q["hi"])
                    else:
                        out[b, oy, ox, o] = act_f(act, acc)
    return out


def pool(x, pad, sh, sw, fh, fw, avg, act, q=None):
    n, ih, iw, c = x.shape
    oh, ow = out_size(pad, ih, fh, sh, 1), out_size(pad, iw, fw, sw, 1)
    ph, pw = pad_of(sh, 1, ih, fh, oh), pad_of(sw, 1, iw, fw, ow)
    out = np.zeros((n, oh, ow, c), dtype=np.int64 if q else np.float64)
    for b in range(n):
        for oy in range(oh):
            for ox in range(ow):
                y0, x0 = oy * sh - ph, ox * sw - pw
                for ch in range(c):
                    vals = [x[b, y0 + fy, x0 + fx, ch]
                            for fy in range(max(0, -y0), min(fh, ih - y0))
                            for fx in range(max(0, -x0), min(fw, iw - x0))]
                    if q:
                        if avg:
                            s, k = int(sum(int(v) for v in vals)), len(vals)
                            v = (s + k // 2) // k if s > 0 else -((-s + k // 2) // k)
                        else:
                            v = int(max(vals))
                        out[b, oy, ox, ch] = min(max(v, q["lo"]), q["hi"])
                    else:
                        v = sum(float(t) for t in vals) / len(vals) if avg else float(max(vals))
                        out[b, oy, ox, ch] = act_f(act, v)
    return out


def fc(x, w, bias, act, q=None):
    rows = x.reshape(-1, w.shape[1])
    out = np.zeros((rows.shape[0], w.shape[0]), dtype=np.int64 if q else np.float64)
    for r in range(rows.shape[0]):
        for o in range(w.shape[0]):
            if q:
                acc = sum((int(w[o, d]) - q["w_zp"]) * (int(rows[r, d]) - q["in_zp"])
                          for d in range(w.shape[1]))
                if bias is not None:
                    acc += int(bias[o])
                v = mbqm(wrap32(acc), q["mults"][o], q["shifts"][o]) + q["out_zp"]
                out[r, o] = min(max(v, q["lo"]), q["hi"])
            else:
                acc = sum(float(rows[r, d]) * float(w[o, d]) for d in range(w.shape[1]))
                if bias is not None:
                    acc += float(bias[o])
                out[r, o] = act_f(act, acc)
    return out


def softmax_f(x, beta):
    x = x.reshape(-1, x.shape[-1]).astype(np.float64)
    out = np.zeros_like(x)
    for r in range(x.shape[0]):
        e = [math.exp((v - max(x[r])) * beta) for v in x[r]]
        s = sum(e)
        out[r] = [v / s for v in e]
    return out


def lut(in_s, in_zp, out_s, out_zp, tanh):
    """LUTPopulate<int8_t> with float32 steps."""
    inv = np.float32(1.0) / np.float32(out_s)
    table = []
    for v in range(-128, 128):
        deq = np.float32(in_s) * np.float32(v - in_zp)
        if tanh:
            t = np.float32(math.tanh(float(deq)))
        else:
            e = np.float32(math.exp(-float(deq)))
            t = np.float32(1.0) / (np.float32(1.0) + e)
        qv = rnd(float(t * inv)) + out_zp
        table.append(min(max(qv, -128), 127))
    return table


# gemmlowp fixed point (int32 values as Python ints)

def sat_shl(x, e):
    th = (1 << (31 - e)) - 1
    if x > th:
        return (1 << 31) - 1
    if x < -th:
        return -(1 << 31)
    return x << e


def exp_quarter(a):
    x = wrap32(a + (1 << 28))
    x2 = srdhm(x, x)
    x3 = srdhm(x2, x)
    x4 = srdhm(x2, x2)
    x4_4 = rdbp(x4, 2)
    poly = rdbp(wrap32(srdhm(wrap32(x4_4 + x3), 715827883) + x2), 1)
    return wrap32(1895147668 + srdhm(1895147668, wrap32(x + poly)))


def exp_neg_q5(a):
    quarter = 1 << 24
    a_mod = wrap32((a & (quarter - 1)) - quarter)
    result = exp_quarter(sat_shl(a_mod, 5))
    rem = wrap32(a_mod - a)
    for k, m in enumerate([1672461947, 1302514674, 790015084, 290630308, 39332535, 720401, 242]):
        if rem & (1 << (24 + k)):
            result = srdhm(result, m)
    return (1 << 31) - 1 if a == 0 else result


def one_over_one_plus_x(a):
    s = a + (1 << 31) - 1
    half = (s + 1) // 2 if s >= 0 else -((1 - s) // 2)
    x = wrap32(1515870810 + srdhm(half, -1010580540))
    for _ in range(3):
        x = wrap32(x + sat_shl(srdhm(x, wrap32((1 << 29) - srdhm(half, x))), 2))
    return sat_shl(x, 1)


def softmax_fixed(x, in_s, beta):
    real = min(float(beta) * float(in_s) * float(1 << 26), float((1 << 31) - 1))
    qm, ls = qmult(real)
    diff_min = -int(math.floor(31.0 * (1 << 26) / (1 << ls)))
    rows = x.reshape(-1, x.shape[-1])
    out = np.zeros(rows.shape, dtype=np.int64)
    for r in range(rows.shape[0]):
        mx = int(max(rows[r]))
        s = 0
        for v in rows[r]:
            d = int(v) - mx
            if d >= diff_min:
                s = wrap32(s + rdbp(exp_neg_q5(srdhm(wrap32(d * (1 << ls)), qm)), 12))
        head = 32 - s.bit_length()
        over = 12 - head
        scale = one_over_one_plus_x(wrap32(((s << head) & 0xFFFFFFFF) - (1 << 31)))
        for c, v in enumerate(rows[r]):
            d = int(v) - mx
            if d >= diff_min:
                e = exp_neg_q5(srdhm(wrap32(d * (1 << ls)), qm))
                u = rdbp(srdhm(scale, e), over + 31 - 8)
                out[r, c] = min(max(u - 128, -128), 127)
            else:
                out[r, c] = -128
    return out


def softmax_table(x, in_s, beta, out_s, out_zp):
    sc = -(np.float32(in_s) * np.float32(beta))
    table = [0.0] * 256
    for v in range(256):
        table[255 - v] = np.float32(math.exp(float(sc * np.float32(v))))
    rows = x.reshape(-1, x.shape[-1])
    out = np.zeros(rows.shape, dtype=np.int64)
    for r in range(rows.shape[0]):
        mx = int(max(rows[r]))
        s = np.float32(0.0)
        for v in rows[r]:
            s = np.float32(s + table[255 - mx + int(v)])
        inv = np.float32(1.0) / np.float32(s * np.float32(out_s))
        for c, v in enumerate(rows[r]):
            p = np.float32(table[255 - mx + int(v)] * inv)
            out[r, c] = min(max(rnd(float(p)) + out_zp, -128), 127)
    return out


def add_q(a, b, sa, za, sb, zb, so, zo, lo, hi):
    twice = 2.0 * max(sa, sb)
    m1, m2, mo = qmult(sa / twice), qmult(sb / twice), qmult(twice / ((1 << 20) * so))
    a2, b2 = np.broadcast_arrays(a, b)
    out = np.zeros(a2.shape, dtype=np.int64)
    for i in np.ndindex(a2.shape):
        x1 = mbqm(wrap32((int(a2[i]) - za) * (1 << 20)), *m1)
        x2 = mbqm(wrap32((int(b2[i]) - zb) * (1 << 20)), *m2)
        v = mbqm(wrap32(x1 + x2), *mo) + zo
        out[i] = min(max(v, lo), hi)
    return out


def calib(v, relu=False):
    """An int8 (scale, zero point) covering v (and 0)."""
    lo, hi = min(float(np.min(v)), 0.0), max(float(np.max(v)), 0.0)
    s = f32(max(hi - lo, 1e-3) / 255.0)
    z = min(max(rnd(-128 - lo / s), -128), 127)
    return s, z


def quant_w(w, axis0=True):
    """Symmetric per-channel (axis 0, or the last axis for depthwise)."""
    if axis0:
        s = np.array([f32(max(np.max(np.abs(w[o])), 1e-6) / 127.0) for o in range(w.shape[0])])
        q = np.stack([np.clip(np.round(w[o] / s[o]), -127, 127) for o in range(w.shape[0])])
    else:
        s = np.array([f32(max(np.max(np.abs(w[..., o])), 1e-6) / 127.0) for o in range(w.shape[-1])])
        q = np.clip(np.round(w / s), -127, 127)
    return q.astype(np.int64), s


def conv_q(m, x, in_s, in_zp, w_q, w_s, b_q, pad, sh, sw, dh, dw, act, dwise, out_s, out_zp):
    mults, shifts = [], []
    for o in range(len(w_s)):
        qm, sft = qmult(float(in_s) * float(w_s[o]) / float(out_s))
        mults.append(qm)
        shifts.append(sft)
    lo, hi = act_range(act, out_s, out_zp)
    return conv(x, w_q, b_q, pad, sh, sw, dh, dw, act, dwise,
                q=dict(in_zp=in_zp, mults=mults, shifts=shifts, out_zp=out_zp, lo=lo, hi=hi))


def deq(q, s, z):
    return (q.astype(np.float64) - z) * s


# ─── The built-in models ─────────────────────────────────────────────────

def fc_softmax_f32():
    """Input x = [1, 2, -1, 0.5]. Weights rows [0.5, 0.25, 0, 0], [0, 0,
    -1, 0], [0, 0, 0, 2]; bias [0, 0, -1]: logits [1, 1, 0]. Softmax:
    e / (2e + 1) = 0.4223187980..., the same, 1 / (2e + 1) = 0.1553624038...
    """
    m = Model("fc_softmax_f32: gen_tflite.py builtin writer")
    x = m.tensor("x", [1, 4], FLOAT32)
    w = m.tensor("w", [3, 4], FLOAT32, [0.5, 0.25, 0, 0, 0, 0, -1, 0, 0, 0, 0, 2])
    bias = m.tensor("b", [3], FLOAT32, [0, 0, -1])
    lg = m.tensor("logits", [1, 3], FLOAT32)
    y = m.tensor("y", [1, 3], FLOAT32)
    m.op(FC, [x, w, bias], [lg], *fc_opts(A_NONE))
    m.op(SOFTMAX, [lg], [y], *softmax_opts(1.0))
    m.inputs, m.outputs = [x], [y]
    e = math.e
    want = [e / (2 * e + 1), e / (2 * e + 1), 1 / (2 * e + 1)]
    return m, [1.0, 2.0, -1.0, 0.5], want


def ops_f32():
    rng = np.random.default_rng(3501)
    r32 = lambda *s: rng.normal(0, 0.5, s).astype(np.float32).astype(np.float64)
    m = Model("ops_f32: gen_tflite.py builtin writer")
    xin = rng.uniform(-1, 1, (1, 8, 8, 2)).astype(np.float32).astype(np.float64)
    x = m.tensor("x", [1, 8, 8, 2], FLOAT32)
    w1, b1 = r32(3, 3, 3, 2), r32(3)
    t1 = m.tensor("conv1", [1, 8, 8, 3], FLOAT32)
    m.op(CONV, [x, m.tensor("w1", w1.shape, FLOAT32, w1.ravel()), m.tensor("b1", [3], FLOAT32, b1)],
         [t1], *conv_opts(SAME, 1, 1, A_RELU6))
    v1 = conv(xin, w1, b1, SAME, 1, 1, 1, 1, A_RELU6, False)
    w2, b2 = r32(4, 3, 3, 3), r32(4)
    t2 = m.tensor("conv2", [1, 4, 4, 4], FLOAT32)
    m.op(CONV, [t1, m.tensor("w2", w2.shape, FLOAT32, w2.ravel()), m.tensor("b2", [4], FLOAT32, b2)],
         [t2], *conv_opts(SAME, 2, 2, A_NONE, 2, 2))
    v2 = conv(v1, w2, b2, SAME, 2, 2, 2, 2, A_NONE, False)
    w3, b3 = r32(1, 3, 3, 8), r32(8)
    t3 = m.tensor("dw", [1, 4, 4, 8], FLOAT32)
    m.op(DWCONV, [t2, m.tensor("w3", w3.shape, FLOAT32, w3.ravel()), m.tensor("b3", [8], FLOAT32, b3)],
         [t3], *dw_opts(SAME, 1, 1, 2, A_RELU))
    v3 = conv(v2, w3, b3, SAME, 1, 1, 1, 1, A_RELU, True)
    t4 = m.tensor("max", [1, 2, 2, 8], FLOAT32)
    m.op(MAX_POOL, [t3], [t4], *pool_opts(VALID, 2, 2, 2, 2))
    v4 = pool(v3, VALID, 2, 2, 2, 2, False, A_NONE)
    t5 = m.tensor("avg", [1, 2, 2, 8], FLOAT32)
    m.op(AVG_POOL, [t4], [t5], *pool_opts(SAME, 1, 1, 3, 3))
    v5 = pool(v4, SAME, 1, 1, 3, 3, True, A_NONE)
    t6 = m.tensor("flat", [1, 32], FLOAT32)
    m.op(RESHAPE, [t5], [t6], *reshape_opts([1, 32]))
    w7, b7 = r32(8, 32), r32(8)
    t7 = m.tensor("fc1", [1, 8], FLOAT32)
    m.op(FC, [t6, m.tensor("w7", [8, 32], FLOAT32, w7.ravel()), m.tensor("b7", [8], FLOAT32, b7)],
         [t7], *fc_opts(A_NONE))
    v7 = fc(v5.reshape(1, 32), w7, b7, A_NONE)
    t8 = m.tensor("sig", [1, 8], FLOAT32)
    m.op(LOGISTIC, [t7], [t8])
    v8 = 1.0 / (1.0 + np.exp(-v7))
    t9 = m.tensor("tanh", [1, 8], FLOAT32)
    m.op(TANH, [t7], [t9])
    v9 = np.tanh(v7)
    c10 = r32(8)
    t10 = m.tensor("sig_c", [1, 8], FLOAT32)
    m.op(ADD, [t8, m.tensor("c10", [8], FLOAT32, c10)], [t10], *add_opts(A_NONE))
    v10 = v8 + c10
    t11 = m.tensor("sum", [1, 8], FLOAT32)
    m.op(ADD, [t10, t9], [t11], *add_opts(A_RELU))
    v11 = np.maximum(v10 + v9, 0.0)
    w12, b12 = r32(5, 8), r32(5)
    t12 = m.tensor("fc2", [1, 5], FLOAT32)
    m.op(FC, [t11, m.tensor("w12", [5, 8], FLOAT32, w12.ravel()), m.tensor("b12", [5], FLOAT32, b12)],
         [t12], *fc_opts(A_NONE))
    v12 = fc(v11, w12, b12, A_NONE)
    y = m.tensor("y", [1, 5], FLOAT32)
    m.op(SOFTMAX, [t12], [y], *softmax_opts(0.5))
    vy = softmax_f(v12, 0.5)
    m.inputs, m.outputs = [x], [y]
    return m, list(xin.ravel()), list(vy.ravel())


def ops_i8():
    """Returns the model, the int8 input, and the outputs of the two int8
    SOFTMAX kernels (fixed point, float table)."""
    rng = np.random.default_rng(3502)
    m = Model("ops_i8: gen_tflite.py builtin writer")
    in_s, in_zp = f32(0.0078125 * 1.1), 3
    xin = np.clip(np.round(rng.uniform(-1, 1, (1, 6, 6, 2)) / in_s) + in_zp, -128, 127).astype(np.int64)
    x = m.tensor("x", [1, 6, 6, 2], INT8, scale=in_s, zp=in_zp)

    def conv_layer(name, xq, xs, xz, wshape, pad, s, d, act, dwise, oshape):
        wf = rng.normal(0, 0.5, wshape)
        wq, ws = quant_w(wf, axis0=not dwise)
        bf = rng.normal(0, 0.2, wshape[3] if dwise else wshape[0])
        bq = np.array([rnd(float(bf[o]) / (float(xs) * float(ws[o]))) for o in range(len(ws))])
        # calibrate the output on the dequantized computation
        vf = conv(deq(xq, xs, xz), wq * (ws if dwise else ws[:, None, None, None]),
                  bq * float(xs) * ws, pad, s, s, d, d, act, dwise)
        os_, oz = calib(vf)
        if act != A_NONE:
            oz = -128
            os_ = f32(max(float(np.max(vf)), 1e-3) / 255.0)
        out = conv_q(m, xq, xs, xz, wq, ws, bq, pad, s, s, d, d, act, dwise, os_, oz)
        wt = m.tensor(name + "_w", wshape, INT8, wq.ravel(), scale=list(ws), zp=[0] * len(ws),
                      qdim=3 if dwise else 0)
        bt = m.tensor(name + "_b", [len(ws)], INT32, bq, scale=[f32(float(xs) * float(w)) for w in ws],
                      zp=[0] * len(ws))
        return out, os_, oz, wt, bt

    v1, s1, z1, w1, b1 = conv_layer("conv", xin, in_s, in_zp, (3, 3, 3, 2), SAME, 1, 1, A_RELU6, False, None)
    t1 = m.tensor("conv", [1, 6, 6, 3], INT8, scale=s1, zp=z1)
    m.op(CONV, [x, w1, b1], [t1], *conv_opts(SAME, 1, 1, A_RELU6))
    v2, s2, z2, w2, b2 = conv_layer("dw", v1, s1, z1, (1, 3, 3, 6), SAME, 1, 1, A_RELU, True, None)
    t2 = m.tensor("dw", [1, 6, 6, 6], INT8, scale=s2, zp=z2)
    m.op(DWCONV, [t1, w2, b2], [t2], *dw_opts(SAME, 1, 1, 2, A_RELU))
    v3 = pool(v2, VALID, 2, 2, 2, 2, False, A_NONE, q=dict(lo=-128, hi=127))
    t3 = m.tensor("max", [1, 3, 3, 6], INT8, scale=s2, zp=z2)
    m.op(MAX_POOL, [t2], [t3], *pool_opts(VALID, 2, 2, 2, 2))
    v4 = pool(v3, SAME, 2, 2, 3, 3, True, A_NONE, q=dict(lo=-128, hi=127))
    t4 = m.tensor("avg", [1, 2, 2, 6], INT8, scale=s2, zp=z2)
    m.op(AVG_POOL, [t3], [t4], *pool_opts(SAME, 2, 2, 3, 3))
    t5 = m.tensor("flat", [1, 24], INT8, scale=s2, zp=z2)
    m.op(RESHAPE, [t4], [t5], *reshape_opts([1, 24]))
    v5 = v4.reshape(1, 24)
    # FULLY_CONNECTED, per-tensor weights
    wf = rng.normal(0, 0.4, (8, 24))
    ws = f32(float(np.max(np.abs(wf))) / 127.0)
    wq = np.clip(np.round(wf / ws), -127, 127).astype(np.int64)
    bq = np.array([rnd(v / (float(s2) * ws)) for v in rng.normal(0, 0.3, 8)])
    vf = fc(deq(v5, s2, z2), wq * ws, bq * float(s2) * ws, A_NONE)
    s6, z6 = calib(vf)
    prod = f32(np.float32(s2) * np.float32(ws))
    qm, sh = qmult(prod / float(s6))
    v6 = fc(v5, wq, bq, A_NONE, q=dict(w_zp=0, in_zp=z2, mults=[qm] * 8, shifts=[sh] * 8,
                                       out_zp=z6, lo=-128, hi=127))
    t6 = m.tensor("fc1", [1, 8], INT8, scale=s6, zp=z6)
    m.op(FC, [t5, m.tensor("fc1_w", [8, 24], INT8, wq.ravel(), scale=ws, zp=0),
              m.tensor("fc1_b", [8], INT32, bq, scale=prod, zp=0)], [t6], *fc_opts(A_NONE))
    # LOGISTIC and TANH (tables), ADD
    sl, zl = f32(1.0 / 256.0), -128
    st, zt = f32(1.0 / 128.0), 0
    tl = lut(s6, z6, sl, zl, False)
    tt = lut(s6, z6, st, zt, True)
    v7 = np.array([[tl[int(v) + 128] for v in v6[0]]])
    v8 = np.array([[tt[int(v) + 128] for v in v6[0]]])
    t7 = m.tensor("sig", [1, 8], INT8, scale=sl, zp=zl)
    t8 = m.tensor("tanh", [1, 8], INT8, scale=st, zp=zt)
    m.op(LOGISTIC, [t6], [t7])
    m.op(TANH, [t6], [t8])
    s9, z9 = f32(0.0085), -20
    v9 = add_q(v7, v8, sl, zl, st, zt, s9, z9, -128, 127)
    t9 = m.tensor("sum", [1, 8], INT8, scale=s9, zp=z9)
    m.op(ADD, [t7, t8], [t9], *add_opts(A_NONE))
    # FULLY_CONNECTED to 5 logits, SOFTMAX
    wf2 = rng.normal(0, 0.6, (5, 8))
    ws2 = f32(float(np.max(np.abs(wf2))) / 127.0)
    wq2 = np.clip(np.round(wf2 / ws2), -127, 127).astype(np.int64)
    bq2 = np.array([rnd(v / (float(s9) * ws2)) for v in rng.normal(0, 0.3, 5)])
    vf2 = fc(deq(v9, s9, z9), wq2 * ws2, bq2 * float(s9) * ws2, A_NONE)
    s10, z10 = calib(vf2)
    prod2 = f32(np.float32(s9) * np.float32(ws2))
    qm2, sh2 = qmult(prod2 / float(s10))
    v10 = fc(v9, wq2, bq2, A_NONE, q=dict(w_zp=0, in_zp=z9, mults=[qm2] * 5, shifts=[sh2] * 5,
                                          out_zp=z10, lo=-128, hi=127))
    t10 = m.tensor("fc2", [1, 5], INT8, scale=s10, zp=z10)
    m.op(FC, [t9, m.tensor("fc2_w", [5, 8], INT8, wq2.ravel(), scale=ws2, zp=0),
              m.tensor("fc2_b", [5], INT32, bq2, scale=prod2, zp=0)], [t10], *fc_opts(A_NONE))
    y = m.tensor("y", [1, 5], INT8, scale=sl, zp=-128)
    m.op(SOFTMAX, [t10], [y], *softmax_opts(1.0))
    m.inputs, m.outputs = [x], [y]
    fixed = softmax_fixed(v10, s10, 1.0)
    table = softmax_table(v10, s10, 1.0, sl, -128)
    return m, list(xin.ravel()), list(fixed.ravel()), list(table.ravel())


def quant_io_i8():
    rng = np.random.default_rng(3503)
    m = Model("quant_io_i8: gen_tflite.py builtin writer")
    xin = rng.uniform(-2, 2, 6).astype(np.float32).astype(np.float64)
    x = m.tensor("x", [1, 6], FLOAT32)
    qs, qz = f32(0.017), -1
    xq = np.array([min(max(rnd(f32(v) / float(qs)) + qz, -128), 127) for v in xin]).reshape(1, 6)
    t1 = m.tensor("xq", [1, 6], INT8, scale=qs, zp=qz)
    m.op(QUANTIZE, [x], [t1])
    wf = rng.normal(0, 0.7, (4, 6))
    wq, ws = quant_w(wf)
    bq = np.array([rnd(float(v) / (float(qs) * float(ws[o]))) for o, v in enumerate(rng.normal(0, 0.3, 4))])
    vf = fc(deq(xq, qs, qz), wq * ws[:, None], bq * float(qs) * ws, A_NONE)
    s2, z2 = calib(vf)
    mults, shifts = zip(*[qmult(float(qs) * float(ws[o]) / float(s2)) for o in range(4)])
    v2 = fc(xq, wq, bq, A_NONE, q=dict(w_zp=0, in_zp=qz, mults=mults, shifts=shifts,
                                       out_zp=z2, lo=-128, hi=127))
    t2 = m.tensor("fc", [1, 4], INT8, scale=s2, zp=z2)
    m.op(FC, [t1, m.tensor("w", [4, 6], INT8, wq.ravel(), scale=list(ws), zp=[0] * 4),
              m.tensor("b", [4], INT32, bq, scale=[f32(float(qs) * float(w)) for w in ws], zp=[0] * 4)],
         [t2], *fc_opts(A_NONE))
    s3, z3 = f32(6.0 / 255.0), -128
    rqm, rsh = qmult(float(s2) / float(s3))
    lo, hi = act_range(A_RELU6, s3, z3)
    v3 = np.array([[min(max(z3 + mbqm(int(v) - z2, rqm, rsh), lo), hi) for v in v2[0]]])
    t3 = m.tensor("relu6", [1, 4], INT8, scale=s3, zp=z3)
    m.op(RELU6, [t2], [t3])
    y = m.tensor("y", [1, 4], FLOAT32)
    m.op(DEQUANTIZE, [t3], [y])
    vy = [f32(float(s3) * (int(v) - z3)) for v in v3[0]]
    m.inputs, m.outputs = [x], [y]
    return m, list(xin), vy


# ─── TensorFlow ──────────────────────────────────────────────────────────

def tf_cases(train):
    import tensorflow as tf
    tf.keras.utils.set_random_seed(35)
    L = tf.keras.layers

    inp = tf.keras.Input((28, 28, 1), batch_size=1)
    h = L.Flatten()(inp)
    h = L.Dense(32, activation="relu")(h)
    a = L.Dense(16, activation="tanh")(h)
    b = L.Dense(16, activation="sigmoid")(h)
    h = L.Add()([a, b])
    out = L.Softmax()(L.Dense(10)(h))
    mnist = tf.keras.Model(inp, out)

    inp = tf.keras.Input((32, 32, 3), batch_size=1)
    h = L.Conv2D(8, 3, padding="same", activation=tf.nn.relu6)(inp)
    h = L.DepthwiseConv2D(3, depth_multiplier=2, padding="valid", activation="relu")(h)
    h = L.MaxPooling2D(2)(h)
    h = L.Conv2D(8, 3, strides=2, padding="same")(h)
    h = L.AveragePooling2D(2)(h)
    h = L.Flatten()(h)
    out = L.Softmax()(L.Dense(10)(h))
    cifar = tf.keras.Model(inp, out)

    rng = np.random.default_rng(3504)
    data = {"mnist": rng.uniform(0, 1, (16, 28, 28, 1)).astype(np.float32),
            "cifar10": rng.uniform(0, 1, (16, 32, 32, 3)).astype(np.float32)}
    if train:
        (mx, my), _ = tf.keras.datasets.mnist.load_data()
        (cx, cy), _ = tf.keras.datasets.cifar10.load_data()
        mx = (mx[..., None] / 255.0).astype(np.float32)
        cx = (cx / 255.0).astype(np.float32)
        for model, xs, ys in ((mnist, mx, my), (cifar, cx, cy)):
            model.compile("adam", "sparse_categorical_crossentropy")
            model.fit(xs[:8000], ys[:8000], batch_size=1, epochs=1, verbose=0, shuffle=False)
        data = {"mnist": mx[:16], "cifar10": cx[:16]}

    cases, models = [], []
    for name, model in (("mnist", mnist), ("cifar10", cifar)):
        conv = tf.lite.TFLiteConverter.from_keras_model(model)
        flat = conv.convert()
        conv = tf.lite.TFLiteConverter.from_keras_model(model)
        conv.optimizations = [tf.lite.Optimize.DEFAULT]
        conv.representative_dataset = lambda d=data[name]: ([d[i:i + 1]] for i in range(len(d)))
        conv.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
        conv.inference_input_type = tf.int8
        conv.inference_output_type = tf.int8
        q8 = conv.convert()
        for kind, blob in (("float", flat), ("int8", q8)):
            fname = "%s_%s.tflite" % (name, "f32" if kind == "float" else "i8")
            models.append((fname, blob))
            for k in range(3):
                x = data[name][k:k + 1]
                for mode, resolver in (("fixed", tf.lite.experimental.OpResolverType.BUILTIN_REF),
                                       ("table", tf.lite.experimental.OpResolverType.BUILTIN_WITHOUT_DEFAULT_DELEGATES)):
                    it = tf.lite.Interpreter(model_content=blob, experimental_op_resolver_type=resolver)
                    it.allocate_tensors()
                    di, do = it.get_input_details()[0], it.get_output_details()[0]
                    if kind == "int8":
                        s, z = di["quantization"]
                        xi = np.clip(np.round(x / s) + z, -128, 127).astype(np.int8)
                    else:
                        xi = x
                    it.set_tensor(di["index"], xi)
                    it.invoke()
                    y = it.get_tensor(do["index"])
                    case = dict(id="%s_%s/%d/%s" % (name, kind, k, mode), model=DATA + "/" + fname,
                                kind=kind, softmax=mode)
                    if kind == "int8":
                        case["input"] = [int(v) for v in xi.ravel()]
                        case["output"] = [int(v) for v in y.ravel()]
                    else:
                        case["input"] = [f64_hex(v) for v in xi.ravel()]
                        case["output"] = [f64_hex(v) for v in y.ravel()]
                        case["tol"] = 1e-5
                    cases.append(case)
                    if kind == "float":
                        break  # one float run: the kernels mode only matters for int8
    return cases, models


# ─── Main ────────────────────────────────────────────────────────────────

def op_names(blob):
    """The operator names of a model, read back with this file's own
    minimal FlatBuffers walk (also checks what was written)."""
    def u32(p):
        return struct.unpack_from("<I", blob, p)[0]

    def field(t, i):
        vt = t - struct.unpack_from("<i", blob, t)[0]
        if 4 + 2 * i + 2 > struct.unpack_from("<H", blob, vt)[0]:
            return -1
        off = struct.unpack_from("<H", blob, vt + 4 + 2 * i)[0]
        return t + off if off else -1

    def child(t, i):
        p = field(t, i)
        return p + u32(p) if p >= 0 else -1

    def scalar(t, i, fmt, d):
        p = field(t, i)
        return struct.unpack_from(fmt, blob, p)[0] if p >= 0 else d

    root = u32(0)
    ocv = child(root, 1)
    codes = []
    for i in range(u32(ocv)):
        oc = ocv + 4 + 4 * i + u32(ocv + 4 + 4 * i)
        codes.append(max(scalar(oc, 0, "<b", 0), scalar(oc, 3, "<i", 0)))
    sgv = child(root, 2)
    sg = sgv + 4 + u32(sgv + 4)
    opv = child(sg, 3)
    names = []
    for i in range(u32(opv)):
        op = opv + 4 + 4 * i + u32(opv + 4 + 4 * i)
        c = codes[scalar(op, 0, "<I", 0)]
        names.append(NAMES.get(c, "OP_%d" % c))
    return names


def main(argv):
    builtin_only = "--builtin" in argv
    train = "--train" in argv
    os.makedirs(os.path.join(ROOT, DATA), exist_ok=True)
    cases, models = [], []
    reference = ["builtin writer: float64 numpy loops and this file's Python port of "
                 "TFLite's reference integer kernels (self-consistency, not TFLite)"]
    if not builtin_only:
        try:
            import tensorflow as tf
            tc, tm = tf_cases(train)
            cases += tc
            models += tm
            reference.insert(0, "tensorflow %s TFLite interpreter (BUILTIN_REF for softmax 'fixed', "
                                "BUILTIN_WITHOUT_DEFAULT_DELEGATES for 'table')%s"
                             % (tf.__version__, ", trained" if train else ", seeded random weights"))
        except ImportError:
            print("gen_tflite: tensorflow not installed (pip install %s): built-in models only" % PINNED)

    m, x, y = fc_softmax_f32()
    models.append(("fc_softmax_f32.tflite", m.to_bytes()))
    cases.append(dict(id="fc_softmax_f32/hand", model=DATA + "/fc_softmax_f32.tflite", kind="float",
                      input=[f64_hex(v) for v in x], output=[f64_hex(v) for v in y], tol=1e-5))
    m, x, y = ops_f32()
    models.append(("ops_f32.tflite", m.to_bytes()))
    cases.append(dict(id="ops_f32/numpy", model=DATA + "/ops_f32.tflite", kind="float",
                      input=[f64_hex(v) for v in x], output=[f64_hex(v) for v in y], tol=1e-5))
    m, x, fixed, table = ops_i8()
    models.append(("ops_i8.tflite", m.to_bytes()))
    for mode, y in (("fixed", fixed), ("table", table)):
        cases.append(dict(id="ops_i8/" + mode, model=DATA + "/ops_i8.tflite", kind="int8", softmax=mode,
                          input=[int(v) for v in x], output=[int(v) for v in y]))
    m, x, y = quant_io_i8()
    models.append(("quant_io_i8.tflite", m.to_bytes()))
    cases.append(dict(id="quant_io_i8/port", model=DATA + "/quant_io_i8.tflite", kind="float",
                      input=[f64_hex(v) for v in x], output=[f64_hex(v) for v in y], tol=1e-9))

    for fname, blob in models:
        with open(os.path.join(ROOT, DATA, fname), "wb") as f:
            f.write(blob)
        cases.append(dict(id=fname[:-7] + "/ops", model=DATA + "/" + fname, kind="ops",
                          ops=op_names(blob)))

    doc = {
        "name": "tflite",
        "function": "tflite::tfl_run",
        "reference": "; ".join(reference),
        "generator": GEN,
        "tolerance": {"kind": "abs", "float": 1e-5, "int8": "exact"},
        "cases": cases,
    }
    with open(os.path.join(HERE, "tflite.json"), "w", newline="\n") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    print("gen_tflite: %d models, %d cases" % (len(models), len(cases)))


if __name__ == "__main__":
    main(sys.argv[1:])

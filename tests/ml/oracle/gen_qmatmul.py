# tests/ml/oracle/gen_qmatmul.py — the oracle of tests/ml/test_qmatmul.fd
# (aiml-roadmap AI23): a NumPy port of ggml's reference (generic C) code
#
#   quantize_row_q8_0_ref, quantize_row_q4_0_ref       (ggml-quants.c)
#   ggml_vec_dot_q8_0_q8_0_generic, ggml_vec_dot_q4_0_q8_0_generic
#                                                     (ggml-cpu/quants.c)
#
# with every float operation done in float32 as the C code does it
# (FLT_EVAL_METHOD 0: each +, *, / rounded to f32), f16 scales rounded to
# nearest even (GGML_FP32_TO_FP16), roundf (half away from zero) and the
# (int8_t) truncation of the Q4_0 quantizer. A matmul is ggml's mul_mat
# with a quantized src0 (the weights, M rows of K) and f32 src1 (the
# activations, N rows of K): src1 is quantized to Q8_0 row by row and each
# output dst[n][m] is the vec_dot of weight row m and activation row n.
#
# Note: ggml's SIMD quantize_row_q8_0 (AVX/NEON) rounds to nearest even and
# scales by 127/amax, and its SIMD dot products accumulate in another
# order with FMA, so a ggml build with SIMD can differ from these values in
# the last bits; the generic C is the reference here.
#
# Block layouts (bytes, as in a GGUF file): Q8_0 = f16 d (little endian),
# 32 x int8; Q4_0 = f16 d, 16 bytes, byte j holding element j in its low
# nibble and element j + 16 in its high nibble, each nibble q - 8.
#
# Cases (`op`):
#   quant_q8 / quant_q4   x (f32 values as f64 hex) -> bytes (ints 0..255)
#   dot_q8q8 / dot_q4q8   a bytes, b bytes (Q8_0) -> sumi (one int per
#                         block) and y (the f32 result as f64 hex)
#   matmul_q8 / matmul_q4 m, n, k, w (f32, M x K), x (f32, N x K) ->
#                         wq (weight bytes), xq (activation bytes),
#                         y (f32, N x M, row n holds dst[n][0..M])
import json
import os
import struct

import numpy as np

QK = 32
F32 = np.float32
rng = np.random.default_rng(23)


def hx(v):
    return struct.pack(">d", float(v)).hex()


def f16_bits(d):
    return int(np.array([F32(d)], dtype=np.float32).astype(np.float16).view(np.uint16)[0])


def f16_to_f32(bits):
    return F32(np.array([bits], dtype=np.uint16).view(np.float16)[0])


def roundf(x):
    # C roundf: half away from zero (exact in float64)
    a = np.floor(abs(float(x)) + 0.5)
    return int(-a if float(x) < 0 else a)


def quantize_row_q8_0_ref(x):
    out = []
    for i in range(len(x) // QK):
        blk = [F32(v) for v in x[i * QK:(i + 1) * QK]]
        amax = F32(0.0)
        for v in blk:
            amax = max(amax, F32(abs(v)))
        d = F32(amax / F32(127))
        idv = F32(F32(1.0) / d) if d != 0 else F32(0.0)
        h = f16_bits(d)
        out += [h & 255, h >> 8]
        for v in blk:
            q = roundf(F32(v * idv))
            out.append(q & 255)
    return out


def quantize_row_q4_0_ref(x):
    out = []
    for i in range(len(x) // QK):
        blk = [F32(v) for v in x[i * QK:(i + 1) * QK]]
        amax = F32(0.0)
        mx = F32(0.0)
        for v in blk:
            if amax < F32(abs(v)):
                amax = F32(abs(v))
                mx = v
        d = F32(mx / F32(-8))
        idv = F32(F32(1.0) / d) if d != 0 else F32(0.0)
        h = f16_bits(d)
        out += [h & 255, h >> 8]
        for j in range(QK // 2):
            x0 = F32(blk[j] * idv)
            x1 = F32(blk[j + QK // 2] * idv)
            xi0 = min(15, int(F32(x0 + F32(8.5))))   # (int8_t) truncates
            xi1 = min(15, int(F32(x1 + F32(8.5))))
            out.append(xi0 | (xi1 << 4))
    return out


def i8(b):
    return b - 256 if b >= 128 else b


def vec_dot_q8_0_q8_0(a, b, nb):
    sumf = F32(0.0)
    sums = []
    for ib in range(nb):
        oa = ib * 34
        sumi = 0
        for j in range(QK):
            sumi += i8(a[oa + 2 + j]) * i8(b[oa + 2 + j])
        sums.append(sumi)
        dx = f16_to_f32(a[oa] | (a[oa + 1] << 8))
        dy = f16_to_f32(b[oa] | (b[oa + 1] << 8))
        sumf = F32(sumf + F32(F32(sumi) * F32(dx * dy)))
    return sums, sumf


def vec_dot_q4_0_q8_0(a, b, nb):
    sumf = F32(0.0)
    sums = []
    for ib in range(nb):
        oa = ib * 18
        ob = ib * 34
        sumi0 = 0
        sumi1 = 0
        for j in range(QK // 2):
            v0 = (a[oa + 2 + j] & 15) - 8
            v1 = (a[oa + 2 + j] >> 4) - 8
            sumi0 += v0 * i8(b[ob + 2 + j])
            sumi1 += v1 * i8(b[ob + 2 + j + QK // 2])
        sumi = sumi0 + sumi1
        sums.append(sumi)
        dx = f16_to_f32(a[oa] | (a[oa + 1] << 8))
        dy = f16_to_f32(b[ob] | (b[ob + 1] << 8))
        sumf = F32(sumf + F32(F32(F32(sumi) * dx) * dy))
    return sums, sumf


def f32s(n, scale=1.0):
    return [F32(v) for v in (rng.standard_normal(n) * scale).astype(np.float32)]


cases = []


def quant_case(name, x):
    cases.append({"id": "quant_q8/" + name, "op": "quant_q8",
                  "x": [hx(v) for v in x], "bytes": quantize_row_q8_0_ref(x)})
    cases.append({"id": "quant_q4/" + name, "op": "quant_q4",
                  "x": [hx(v) for v in x], "bytes": quantize_row_q4_0_ref(x)})


def dot_case(name, a, b, q4):
    nb = len(b) // 34
    if q4:
        sums, y = vec_dot_q4_0_q8_0(a, b, nb)
    else:
        sums, y = vec_dot_q8_0_q8_0(a, b, nb)
    cases.append({"id": ("dot_q4q8/" if q4 else "dot_q8q8/") + name,
                  "op": "dot_q4q8" if q4 else "dot_q8q8",
                  "a": a, "b": b, "sumi": sums, "y": hx(y)})


def matmul_case(name, m, n, k, q4, scale=1.0):
    w = f32s(m * k, scale)
    x = f32s(n * k)
    quant = quantize_row_q4_0_ref if q4 else quantize_row_q8_0_ref
    wq = []
    for r in range(m):
        wq += quant(w[r * k:(r + 1) * k])
    xq = []
    for r in range(n):
        xq += quantize_row_q8_0_ref(x[r * k:(r + 1) * k])
    wb = 18 if q4 else 34
    nb = k // QK
    y = []
    for c in range(n):
        xr = xq[c * nb * 34:(c + 1) * nb * 34]
        for r in range(m):
            wr = wq[r * nb * wb:(r + 1) * nb * wb]
            if q4:
                _, v = vec_dot_q4_0_q8_0(wr, xr, nb)
            else:
                _, v = vec_dot_q8_0_q8_0(wr, xr, nb)
            y.append(hx(v))
    cases.append({"id": ("matmul_q4/" if q4 else "matmul_q8/") + name,
                  "op": "matmul_q4" if q4 else "matmul_q8",
                  "m": m, "n": n, "k": k,
                  "w": [hx(v) for v in w], "x": [hx(v) for v in x],
                  "wq": wq, "xq": xq, "y": y})


# ─── quantization ──────────────────────────────────────────────────────
quant_case("normal_1blk", f32s(32))
quant_case("normal_4blk", f32s(128, 3.0))
quant_case("zeros", [F32(0.0)] * 32)
# amax 127 (d = 1, id = 1): halves round away from zero in roundf
# (2.5 -> 3, -2.5 -> -3, 0.5 -> 1), where nearest-even gives 2, -2, 0
ties = [F32(v) for v in [127.0, -2.5, 2.5, 0.5, -0.5, 1.5, -1.5, 126.5]]
ties += [F32(v * 0.25) for v in range(-12, 12)]
quant_case("roundf_ties", ties)
# Q4_0: the max by magnitude is negative (-8: d = 1), so 7.5 -> 15.999 ->
# 16 -> MIN 15; ties of |v| keep the first (8 before -8 below: d = -1)
neg = [F32(v) for v in [1.0, -8.0, 7.5, 7.0, -7.5, 0.5, -0.5, 3.25]] + [F32(v * 0.5) for v in range(-12, 12)]
quant_case("q4_neg_max", neg)
tie = [F32(v) for v in [8.0, -8.0, 4.0, -4.0]] + [F32(v * 0.3) for v in range(-14, 14)]
quant_case("q4_tie_first", tie)
quant_case("tiny", f32s(32, 1e-6))
quant_case("large", f32s(64, 1e4))
quant_case("one_outlier", [F32(v) for v in (list(f32s(31, 0.01)) + [F32(50.0)])])

# ─── dot products ──────────────────────────────────────────────────────
for nm, nblk in (("1blk", 1), ("3blk", 3), ("8blk", 8)):
    xa = f32s(nblk * 32)
    xb = f32s(nblk * 32, 2.0)
    dot_case(nm, quantize_row_q8_0_ref(xa), quantize_row_q8_0_ref(xb), False)
    dot_case(nm, quantize_row_q4_0_ref(xa), quantize_row_q8_0_ref(xb), True)
# extremes of the integer sum: -128 * -128 * 32 = 524288 (a Q8_0 block from
# another quantizer may hold -128), 127 * -128, and nibbles 0 / 15
h1 = f16_bits(F32(1.0))
ext_a = [h1 & 255, h1 >> 8] + [128] * 32
ext_b = [h1 & 255, h1 >> 8] + [128] * 32
dot_case("min_min", ext_a, ext_b, False)
ext_c = [h1 & 255, h1 >> 8] + [127] * 32
dot_case("max_min", ext_c, ext_b, False)
q4_lo = [h1 & 255, h1 >> 8] + [0x00] * 16          # every weight -8
q4_hi = [h1 & 255, h1 >> 8] + [0xFF] * 16          # every weight 7
dot_case("nib_lo_min", q4_lo, ext_b, True)
dot_case("nib_hi_max", q4_hi, ext_c, True)
mixed = [h1 & 255, h1 >> 8] + [(j % 16) | ((15 - j % 16) << 4) for j in range(16)]
dot_case("nib_order", mixed, quantize_row_q8_0_ref([F32(j) for j in range(32)]), True)
# f16 subnormal scales (2^-24 .. ) and a scale near the f16 maximum
dot_case("small_scales", [1, 0] + [5] * 32, [3, 0] + [250] * 32, False)
hbig = f16_bits(F32(60000.0))
dot_case("big_scales", [hbig & 255, hbig >> 8] + [127] * 32, [hbig & 255, hbig >> 8] + [127] * 32, False)
# rounding of sumf across blocks (sums of very different size)
big = list(f32s(32, 1000.0)) + list(f32s(32, 0.001)) + list(f32s(32, 1.0))
dot_case("mixed_mag", quantize_row_q8_0_ref(big), quantize_row_q8_0_ref(f32s(96)), False)
dot_case("mixed_mag", quantize_row_q4_0_ref(big), quantize_row_q8_0_ref(f32s(96)), True)

# ─── matmul ────────────────────────────────────────────────────────────
matmul_case("m4_n1_k32", 4, 1, 32, False)
matmul_case("m4_n1_k32", 4, 1, 32, True)
matmul_case("m5_n3_k64", 5, 3, 64, False)
matmul_case("m5_n3_k64", 5, 3, 64, True, 0.1)
matmul_case("m8_n2_k128", 8, 2, 128, False, 0.05)
matmul_case("m8_n2_k128", 8, 2, 128, True, 0.05)
matmul_case("m3_n4_k96", 3, 4, 96, True, 2.0)

out = {
    "name": "qmatmul",
    "function": "qmatmul::qm_quantize_row_q8_0, qm_quantize_row_q4_0, qm_vec_dot_q8_0_q8_0, qm_vec_dot_q4_0_q8_0, qm_matmul",
    "reference": "ggml reference C (quantize_row_q8_0_ref, quantize_row_q4_0_ref, ggml_vec_dot_q8_0_q8_0_generic, ggml_vec_dot_q4_0_q8_0_generic) ported to numpy %s float32" % np.__version__,
    "generator": "tests/ml/oracle/gen_qmatmul.py",
    "tolerance": {"kind": "exact"},
    "cases": cases,
}
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qmatmul.json")
with open(path, "w", newline="\n") as fh:
    json.dump(out, fh)
    fh.write("\n")
print("wrote", path, len(cases), "cases")

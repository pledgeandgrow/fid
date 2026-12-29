# tests/ml/oracle/gen_flash_attn.py — the oracle of tests/ml/test_flash_attn.fd
# (aiml-roadmap AI21): scaled dot-product attention computed by NumPy the
# plain way (the whole score matrix, a softmax per row) on f32 inputs, in
# float64, seed fixed; each case is also checked against torch's
# scaled_dot_product_attention in float64 before it is written. Floats are
# hex (the oracle convention, stdlib/ml_oracle.fd).
#
# Each case: id, shape [b, h, hk, tq, tk, d, dv], causal (0/1), lens (one
# key length per batch, or empty: no padding), scale (hex), tiles (the
# [bq, bk] tile sizes the test runs fa_flash with), seed, y [b, h, tq, dv].
#
# The inputs are not in the file (the interpreter indexes about 4 KB of
# JSON a second): q [b, h, tq, d], k [b, hk, tk, d] and v [b, hk, tk, dv]
# are one stream of an integer LCG from the case's seed, the same in the
# test (lcg_values): s = (s * 1103515245 + 12345) mod 2^31, value =
# ((s >> 16) mod 512 - 256) / 128, multiples of 1/128 in [-2, 2), exact in
# f32. The reference arithmetic is float64. The lengths stay small
# (8 to 16) in flash_attn.json so that `fid run` (the interpreter) checks
# every case in a few minutes; flash_attn_long.json holds lengths 128 and
# 256 for a compiled build (the test reads it when FA_LONG=1).
# flash_attn_xlong.json holds 1024, 2048, 4096 and 8192 (about 19 MB),
# read with FA_LONG=1 too: the roadmap's range is 128 to 8192.
#   python gen_flash_attn.py           rewrites the three files
#   python gen_flash_attn.py xlong     only the 19 MB file
import json
import os
import struct
import sys

import numpy as np
import torch
import torch.nn.functional as F



def fv(a):
    return [struct.pack(">d", float(x)).hex() for x in np.asarray(a, dtype=np.float64).reshape(-1)]


def hx(x):
    return struct.pack(">d", float(x)).hex()


def lcg_values(seed, n):
    # the stream of tests/ml/test_flash_attn.fd lcg_values
    out = np.empty(n, dtype=np.float64)
    st = seed
    for i in range(n):
        st = (st * 1103515245 + 12345) % 2147483648
        out[i] = ((st >> 16) % 512 - 256) / 128.0
    return out


def allowed(b, tq, tk, causal, lens):
    # [b, tq, tk] booleans: True where query i may attend key j
    m = np.ones((b, tq, tk), dtype=bool)
    if causal:
        m &= np.tril(np.ones((tq, tk), dtype=bool))[None, :, :]
    if lens:
        for bi, n in enumerate(lens):
            m[bi, :, n:] = False
    return m


def attention(q, k, v, h, hk, scale, mask):
    # NumPy, the plain way: scores [b, h, tq, tk], softmax, times v
    g = h // hk
    kk = np.repeat(k, g, axis=1)
    vv = np.repeat(v, g, axis=1)
    s = np.einsum("bhid,bhjd->bhij", q, kk) * scale
    m = mask[:, None, :, :]
    s = np.where(m, s, -np.inf)
    mx = np.max(s, axis=-1, keepdims=True)
    mx = np.where(np.isfinite(mx), mx, 0.0)
    p = np.where(m, np.exp(s - mx), 0.0)
    z = np.sum(p, axis=-1, keepdims=True)
    p = np.where(z > 0, p / np.where(z > 0, z, 1.0), 0.0)
    return np.einsum("bhij,bhjd->bhid", p, vv)


def torch_check(q, k, v, h, hk, scale, mask, y):
    tm = torch.from_numpy(mask[:, None, :, :].copy())
    ty = F.scaled_dot_product_attention(
        torch.from_numpy(q), torch.from_numpy(k), torch.from_numpy(v),
        attn_mask=tm, scale=scale, enable_gqa=(h != hk))
    err = float(np.max(np.abs(ty.numpy() - y)))
    assert err < 1e-12, err


cases = []


def case(name, b, h, hk, tq, tk, d, dv, causal, lens, tiles, scale=None):
    if scale is None:
        scale = 1.0 / np.sqrt(d)
    seed = 21 + len(cases)
    nq, nk, nv = b * h * tq * d, b * hk * tk * d, b * hk * tk * dv
    x = lcg_values(seed, nq + nk + nv)
    assert np.all(x.astype(np.float32).astype(np.float64) == x)
    q = x[:nq].reshape(b, h, tq, d)
    k = x[nq:nq + nk].reshape(b, hk, tk, d)
    v = x[nq + nk:].reshape(b, hk, tk, dv)
    mask = allowed(b, tq, tk, causal, lens)
    y = attention(q, k, v, h, hk, scale, mask)
    torch_check(q, k, v, h, hk, scale, mask, y)
    cases.append({
        "id": "d%d/%s" % (d, name),
        "shape": [b, h, hk, tq, tk, d, dv],
        "causal": 1 if causal else 0,
        "lens": list(lens),
        "scale": hx(scale),
        "tiles": tiles,
        "seed": seed, "y": fv(y),
    })


def write(name, note):
    out = {
        "name": name,
        "reference": "NumPy %s plain attention, float64 on f32 inputs (checked against torch %s sdpa)%s"
                     % (np.__version__, torch.__version__, note),
        "tolerance": {"kind": "close",
                      "rel": struct.pack(">d", 1e-5).hex(),
                      "abs": struct.pack(">d", 1e-5).hex()},
        "cases": cases,
    }
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".json")
    with open(path, "w", newline="\n") as fh:
        json.dump(out, fh)
        fh.write("\n")
    print("wrote", path, len(cases), "cases",
          sum(len(c["y"]) for c in cases), "outputs")


# name, b, h, hk, tq, tk, d, dv, causal, lens, tiles
# flash_attn.json: small enough for `fid run` (about 9,000 outputs).
case("causal_t16", 1, 1, 1, 16, 16, 64, 64, True, [], [[8, 8], [5, 7]])
case("pad_t12", 2, 1, 1, 12, 12, 64, 64, False, [12, 7], [[4, 8]])
case("gqa_causal_t8", 1, 2, 1, 8, 8, 64, 64, True, [], [[4, 4]])
case("cross_pad_t6x10", 2, 1, 1, 6, 10, 64, 64, False, [10, 3], [[4, 4]])
case("scale_dv16_t8", 1, 2, 1, 8, 8, 64, 16, True, [6], [[4, 4]], scale=0.3)
case("causal_t16", 1, 1, 1, 16, 16, 128, 128, True, [], [[8, 8], [5, 7]])
case("causal_pad_t8", 2, 1, 1, 8, 8, 128, 128, True, [8, 3], [[4, 4]])
if len(sys.argv) == 1:
    write("flash_attn", "")

# flash_attn_long.json: lengths 128 and 256, for a compiled build
# (FA_LONG=1, ccompile or emit; far too slow under `fid run`).
cases = []
case("causal_pad_t128", 1, 2, 2, 128, 128, 64, 64, True, [100], [[32, 32], [48, 40]])
case("causal_t256", 1, 1, 1, 256, 256, 128, 128, True, [], [[64, 64]])
if len(sys.argv) == 1:
    write("flash_attn_long", " (long lengths)")

# flash_attn_xlong.json: the roadmap's lengths up to 8192, one head so
# the file stays near 19 MB (every output is kept).
if len(sys.argv) == 1 or sys.argv[1] == "xlong":
    cases = []
    case("causal_t1024", 1, 1, 1, 1024, 1024, 64, 64, True, [], [[32, 32]])
    case("causal_t2048", 1, 1, 1, 2048, 2048, 128, 128, True, [], [[64, 64]])
    case("pad_t4096", 1, 1, 1, 4096, 4096, 64, 64, True, [4000], [[48, 64]])
    case("causal_t8192", 1, 1, 1, 8192, 8192, 64, 64, True, [], [[64, 64]])
    write("flash_attn_xlong", " (lengths 1024 to 8192)")

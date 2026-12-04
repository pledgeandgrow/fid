# tests/ml/oracle/gen_conv.py — the oracle of tests/ml/test_conv.fd
# (aiml-roadmap AI22): torch's conv2d, conv1d, conv_transpose2d, max_pool2d
# and avg_pool2d on small fixed shapes covering each combination (layout,
# stride, padding, dilation, groups, depthwise, bias), in float64 on the
# CPU, seed fixed. Floats are hex (the oracle convention, stdlib/ml_oracle.fd).
#
# Each case: id, op, layout (0 NCHW / 1 NHWC; for conv1d NCL / NLC), shape
# (the ints the test passes to stdlib/conv.fd, see below), has_bias, x, w,
# b, y (x and y in the case's layout; w and b in torch's layout).
#   conv2d  shape [n, c, h, w, co, kh, kw, sh, sw, ph, pw, dh, dw, groups]
#   conv1d  shape [n, c, l, co, k, stride, padding, dilation, groups]
#   convt2d shape [n, c, h, w, co, kh, kw, sh, sw, ph, pw, oph, opw, dh, dw, groups]
#   maxpool shape [n, c, h, w, kh, kw, sh, sw, ph, pw, dh, dw]
#   avgpool shape [n, c, h, w, kh, kw, sh, sw, ph, pw, count_include_pad]
import json
import os
import struct

import torch
import torch.nn.functional as F

torch.manual_seed(22)
DT = torch.float64


def fv(t):
    return [struct.pack(">d", float(v)).hex() for v in t.reshape(-1).tolist()]


def rnd(*shape):
    return torch.randn(*shape, dtype=DT)


def nhwc(t):
    # [N, C, H, W] -> [N, H, W, C]; [N, C, L] -> [N, L, C]
    if t.dim() == 4:
        return t.permute(0, 2, 3, 1).contiguous()
    return t.permute(0, 2, 1).contiguous()


def lay(t, layout):
    return nhwc(t) if layout == 1 else t


cases = []


def conv2d_case(name, n, c, h, w, co, kh, kw, sh, sw, ph, pw, dh, dw, g, bias):
    x = rnd(n, c, h, w)
    wt = rnd(co, c // g, kh, kw)
    b = rnd(co) if bias else None
    y = F.conv2d(x, wt, b, stride=(sh, sw), padding=(ph, pw), dilation=(dh, dw), groups=g)
    for layout in (0, 1):
        cases.append({
            "id": "conv2d/%s/%s" % (name, "nhwc" if layout else "nchw"),
            "op": "conv2d", "layout": layout,
            "shape": [n, c, h, w, co, kh, kw, sh, sw, ph, pw, dh, dw, g],
            "has_bias": 1 if bias else 0,
            "x": fv(lay(x, layout)), "w": fv(wt), "b": fv(b) if bias else [],
            "y": fv(lay(y, layout)),
        })


def conv1d_case(name, n, c, l, co, k, s, p, d, g, bias):
    x = rnd(n, c, l)
    wt = rnd(co, c // g, k)
    b = rnd(co) if bias else None
    y = F.conv1d(x, wt, b, stride=s, padding=p, dilation=d, groups=g)
    for layout in (0, 1):
        cases.append({
            "id": "conv1d/%s/%s" % (name, "nlc" if layout else "ncl"),
            "op": "conv1d", "layout": layout,
            "shape": [n, c, l, co, k, s, p, d, g],
            "has_bias": 1 if bias else 0,
            "x": fv(lay(x, layout)), "w": fv(wt), "b": fv(b) if bias else [],
            "y": fv(lay(y, layout)),
        })


def convt_case(name, n, c, h, w, co, kh, kw, sh, sw, ph, pw, oph, opw, dh, dw, g, bias):
    x = rnd(n, c, h, w)
    wt = rnd(c, co // g, kh, kw)
    b = rnd(co) if bias else None
    y = F.conv_transpose2d(x, wt, b, stride=(sh, sw), padding=(ph, pw),
                           output_padding=(oph, opw), groups=g, dilation=(dh, dw))
    for layout in (0, 1):
        cases.append({
            "id": "convt2d/%s/%s" % (name, "nhwc" if layout else "nchw"),
            "op": "convt2d", "layout": layout,
            "shape": [n, c, h, w, co, kh, kw, sh, sw, ph, pw, oph, opw, dh, dw, g],
            "has_bias": 1 if bias else 0,
            "x": fv(lay(x, layout)), "w": fv(wt), "b": fv(b) if bias else [],
            "y": fv(lay(y, layout)),
        })


def maxpool_case(name, n, c, h, w, kh, kw, sh, sw, ph, pw, dh, dw):
    x = rnd(n, c, h, w)
    y = F.max_pool2d(x, (kh, kw), stride=(sh, sw), padding=(ph, pw), dilation=(dh, dw))
    for layout in (0, 1):
        cases.append({
            "id": "maxpool/%s/%s" % (name, "nhwc" if layout else "nchw"),
            "op": "maxpool", "layout": layout,
            "shape": [n, c, h, w, kh, kw, sh, sw, ph, pw, dh, dw],
            "has_bias": 0, "x": fv(lay(x, layout)), "w": [], "b": [],
            "y": fv(lay(y, layout)),
        })


def avgpool_case(name, n, c, h, w, kh, kw, sh, sw, ph, pw, include_pad):
    x = rnd(n, c, h, w)
    y = F.avg_pool2d(x, (kh, kw), stride=(sh, sw), padding=(ph, pw),
                     count_include_pad=include_pad)
    for layout in (0, 1):
        cases.append({
            "id": "avgpool/%s/%s" % (name, "nhwc" if layout else "nchw"),
            "op": "avgpool", "layout": layout,
            "shape": [n, c, h, w, kh, kw, sh, sw, ph, pw, 1 if include_pad else 0],
            "has_bias": 0, "x": fv(lay(x, layout)), "w": [], "b": [],
            "y": fv(lay(y, layout)),
        })


# conv2d: n, c, h, w, co, kh, kw, sh, sw, ph, pw, dh, dw, groups, bias
conv2d_case("k3", 1, 3, 6, 6, 4, 3, 3, 1, 1, 0, 0, 1, 1, 1, True)
conv2d_case("k3_s2_p1", 1, 3, 7, 7, 4, 3, 3, 2, 2, 1, 1, 1, 1, 1, True)
conv2d_case("k3_d2_p2", 1, 2, 7, 6, 3, 3, 3, 1, 1, 2, 2, 2, 2, 1, True)
conv2d_case("k2x3_s21_p10_nobias", 1, 3, 5, 6, 2, 2, 3, 2, 1, 1, 0, 1, 1, 1, False)
conv2d_case("groups2", 1, 4, 5, 5, 6, 3, 3, 1, 1, 1, 1, 1, 1, 2, True)
conv2d_case("depthwise", 1, 4, 6, 6, 4, 3, 3, 1, 1, 1, 1, 1, 1, 4, True)
conv2d_case("depthwise_mult2_s2", 1, 3, 7, 7, 6, 3, 3, 2, 2, 1, 1, 1, 1, 3, False)
conv2d_case("pointwise", 1, 5, 4, 4, 3, 1, 1, 1, 1, 0, 0, 1, 1, 1, True)
conv2d_case("all", 2, 4, 8, 7, 6, 3, 2, 2, 1, 2, 1, 2, 2, 2, True)
# a ResNet-18 basic-block 3x3 shape, scaled down: stride 2 downsampling
conv2d_case("resnet_s2", 1, 8, 8, 8, 12, 3, 3, 2, 2, 1, 1, 1, 1, 1, False)

# conv1d: n, c, l, co, k, stride, padding, dilation, groups, bias
conv1d_case("k5", 2, 2, 16, 3, 5, 1, 0, 1, 1, True)
conv1d_case("s2_p2_d2", 1, 3, 20, 4, 3, 2, 2, 2, 1, True)
conv1d_case("groups_depthwise", 1, 4, 12, 4, 3, 1, 1, 1, 4, False)

# conv_transpose2d: n, c, h, w, co, kh, kw, sh, sw, ph, pw, oph, opw, dh, dw, groups, bias
convt_case("k3", 1, 3, 4, 4, 2, 3, 3, 1, 1, 0, 0, 0, 0, 1, 1, 1, True)
convt_case("s2_p1_op1", 2, 2, 4, 3, 3, 3, 3, 2, 2, 1, 1, 1, 1, 1, 1, 1, True)
convt_case("groups2_d2", 1, 4, 3, 4, 6, 3, 2, 2, 1, 1, 0, 1, 0, 2, 1, 2, False)
convt_case("k4_s2_p1", 1, 2, 3, 3, 2, 4, 4, 2, 2, 1, 1, 0, 0, 1, 1, 1, True)

# max_pool2d: n, c, h, w, kh, kw, sh, sw, ph, pw, dh, dw
maxpool_case("k2_s2", 1, 3, 6, 6, 2, 2, 2, 2, 0, 0, 1, 1)
maxpool_case("k3_s2_p1", 1, 2, 7, 7, 3, 3, 2, 2, 1, 1, 1, 1)
maxpool_case("k3_s1_p1_d2", 1, 2, 6, 7, 3, 3, 1, 1, 1, 1, 2, 2)
maxpool_case("k2x3_s12", 1, 2, 5, 7, 2, 3, 1, 2, 1, 1, 1, 1)

# avg_pool2d: n, c, h, w, kh, kw, sh, sw, ph, pw, count_include_pad
avgpool_case("k2_s2", 1, 3, 6, 6, 2, 2, 2, 2, 0, 0, True)
avgpool_case("k3_s2_p1_incl", 1, 2, 7, 7, 3, 3, 2, 2, 1, 1, True)
avgpool_case("k3_s2_p1_excl", 1, 2, 7, 7, 3, 3, 2, 2, 1, 1, False)
avgpool_case("k3x2_s1_p11_incl", 1, 2, 5, 6, 3, 2, 1, 1, 1, 1, True)

out = {
    "name": "conv",
    "reference": "torch %s, CPU, float64" % torch.__version__,
    "tolerance": {"kind": "close",
                  "rel": struct.pack(">d", 1e-5).hex(),
                  "abs": struct.pack(">d", 1e-5).hex()},
    "cases": cases,
}
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "conv.json")
with open(path, "w", newline="\n") as fh:
    json.dump(out, fh)
    fh.write("\n")
print("wrote", path, len(cases), "cases",
      sum(len(c["y"]) for c in cases), "outputs")

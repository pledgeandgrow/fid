#!/usr/bin/env python3
"""Oracle of tests/ml/test_plot.fd (aiml-roadmap AI55).

Writes tests/ml/oracle/plot.json:
  - hist: numpy.histogram(data, bins) counts and bin edges (bits);
  - colormap: matplotlib colormaps["viridis"](t, bytes=True) as 0xRRGGBB;
  - base64: base64.b64encode;
  - png0: a small RGB image as a PNG with a stored (level 0) zlib stream,
    built with struct + zlib.compress(level=0) + zlib.crc32: the whole file,
    byte for byte; PIL decodes it to the same pixels (asserted here).
Deterministic: fixed seeds.
"""

import base64
import io
import json
import os
import struct
import zlib

import numpy as np
from matplotlib import colormaps
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))


def hx(x):
    return struct.pack(">d", float(x)).hex()


def png_stored(px, w, h):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            c = px[y * w + x]
            raw += bytes([(c >> 16) & 255, (c >> 8) & 255, c & 255])
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    out = b"\x89PNG\r\n\x1a\n"
    out += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    out += chunk(b"IDAT", zlib.compress(bytes(raw), 0))
    out += chunk(b"IEND", b"")
    return out


def main():
    rng = np.random.default_rng(55)
    cases = []
    datasets = [
        ("normal50_bins7", rng.standard_normal(50), 7),
        ("ints_0_9_bins5", np.arange(10, dtype=np.float64), 5),
        ("ints_0_9_bins3", np.arange(10, dtype=np.float64), 3),
        ("equal_bins4", np.array([3.0, 3.0, 3.0]), 4),
        ("two_bins3", np.array([0.0, 1.0]), 3),
        ("tenths_bins10", np.arange(0, 21, dtype=np.float64) / 10.0, 10),
        ("uniform60_bins13", rng.uniform(-1e3, 2e3, 60), 13),
        ("negzero_bins2", np.array([-0.0, 0.0, -1.0, 1.0]), 2),
    ]
    for name, data, bins in datasets:
        counts, edges = np.histogram(data, bins)
        cases.append({"id": "hist/" + name, "kind": "hist", "bins": bins,
                      "data": [hx(v) for v in data],
                      "counts": [int(c) for c in counts],
                      "edges": [hx(e) for e in edges]})
    cm = colormaps["viridis"]
    ts = [0.0, 1.0, 0.5, -0.5, 1.5, 0.25, 0.75, 1e-9, 1.0 - 1e-9, 0.123456789]
    ts += [k / 256.0 for k in (1, 2, 127, 128, 255)]
    ts += [k / 256.0 - 1e-12 for k in (1, 128, 255)]
    ts += [float(v) for v in rng.uniform(0, 1, 12)]
    for i, t in enumerate(ts):
        r, g, b, _ = cm(t, bytes=True)
        cases.append({"id": "colormap/%d" % i, "kind": "colormap", "t": hx(t),
                      "want": (int(r) << 16) | (int(g) << 8) | int(b)})
    for i, s in enumerate([b"", b"M", b"Ma", b"Man", b"\x00\xff\x10\x80hello", bytes(range(40))]):
        cases.append({"id": "base64/%d" % i, "kind": "base64", "data": list(s),
                      "want": base64.b64encode(s).decode()})
    w, h = 7, 5
    px = [int(v) for v in rng.integers(0, 1 << 24, w * h)]
    png = png_stored(px, w, h)
    im = Image.open(io.BytesIO(png)).convert("RGB")
    assert im.size == (w, h)
    assert [(r << 16) | (g << 8) | b for (r, g, b) in (im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())] == px
    cases.append({"id": "png/stored_7x5", "kind": "png0", "w": w, "h": h, "pixels": px, "png": png.hex()})
    doc = {
        "name": "plot",
        "function": "plot::plot_hist_counts, plot_hist_edges, plot_colormap, plot_base64, plot_png_pixels",
        "reference": "numpy %s histogram; matplotlib viridis bytes=True; base64; struct+zlib PNG (PIL decodes it)" % np.__version__,
        "generator": "tests/ml/oracle/gen_plot.py",
        "tolerance": {"kind": "exact"},
        "cases": cases,
    }
    path = os.path.join(HERE, "plot.json")
    with open(path, "w", newline="\n") as f:
        json.dump(doc, f, separators=(",", ":"))
        f.write("\n")
    print("wrote %s (%d cases, %d bytes)" % (os.path.relpath(path), len(cases), os.path.getsize(path)))


if __name__ == "__main__":
    main()

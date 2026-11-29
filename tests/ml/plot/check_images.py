#!/usr/bin/env python3
"""Checks the files tests/ml/plot/plot_demo.fd wrote (aiml-roadmap AI55).

    python tests/ml/plot/check_images.py DIR [DIR2]

For each plot: the .svg is well-formed XML whose root is an <svg> with a
width and a height; the .png decodes with PIL to an RGB image of that size
whose pixels equal the .ppm (the raster plot_png encoded); an embedded
data:image/png in the SVG decodes too. With DIR2 (another backend's
output) every file must be byte-identical to DIR's. Prints one line per
plot and exits 1 on any failure.
"""

import base64
import io
import os
import re
import sys
import xml.etree.ElementTree as ET

from PIL import Image

PLOTS = ["line", "scatter", "bar", "histogram", "heatmap", "confusion", "image", "image_rgb", "loss", "loss_log"]


def pixels(im):
    get = getattr(im, "get_flattened_data", None) or im.getdata
    return list(get())


def main(argv):
    d = argv[1]
    other = argv[2] if len(argv) > 2 else None
    bad = 0
    for name in PLOTS:
        msg = []
        try:
            svg_path = os.path.join(d, name + ".svg")
            root = ET.parse(svg_path).getroot()
            assert root.tag == "{http://www.w3.org/2000/svg}svg", root.tag
            w, h = int(root.get("width")), int(root.get("height"))
            n_items = sum(1 for _ in root.iter())
            text = open(svg_path, encoding="utf-8").read()
            for m in re.finditer(r'href="data:image/png;base64,([A-Za-z0-9+/=]+)"', text):
                emb = Image.open(io.BytesIO(base64.b64decode(m.group(1))))
                emb.load()
                msg.append("embedded png %dx%d" % emb.size)
            im = Image.open(os.path.join(d, name + ".png"))
            im.load()
            assert im.format == "PNG" and im.mode == "RGB", (im.format, im.mode)
            assert im.size == (w, h), (im.size, (w, h))
            ppm = Image.open(os.path.join(d, name + ".ppm"))
            assert pixels(im) == pixels(ppm.convert("RGB")), "png pixels differ from the raster"
            colors = len(set(pixels(im)))
            assert colors > 2, "the image has %d colors" % colors
            if other:
                for ext in (".svg", ".png", ".ppm"):
                    a = open(os.path.join(d, name + ext), "rb").read()
                    b = open(os.path.join(other, name + ext), "rb").read()
                    assert a == b, name + ext + " differs between the backends"
                msg.append("same bytes on both backends")
            print("ok   %-10s svg %dx%d, %d elements; png decodes (PIL), %d colors, = raster%s" % (
                name, w, h, n_items, colors, "; " + "; ".join(msg) if msg else ""))
        except Exception as e:  # noqa: BLE001 - report and go on
            bad += 1
            print("FAIL %-10s %s: %s" % (name, type(e).__name__, e))
    print("plots: %d ok, %d failed" % (len(PLOTS) - bad, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

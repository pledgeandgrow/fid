#!/usr/bin/env python3
"""Write the image and dataset fixtures of tests/ml/test_png.fd,
test_jpeg.fd and test_dataset.fd (aiml-roadmap AI85).

    python tests/ml/oracle/gen_images.py                  # tests/ml/images/
    python tests/ml/oracle/gen_images.py --many 1000 --out DIR
        # 1,000 random PNGs and JPEGs (the AI85 "on 1,000 files" check);
        # run the tests on them with FID_IMAGES_DIR=DIR

PNG files are written by the small encoder below (so every color type, bit
depth, filter type and Adam7 are covered; PIL cannot write most of them),
plus two that PIL writes itself. JPEG files are written by PIL (libjpeg):
baseline, quality 50 to 95, 4:4:4 / 4:2:2 / 4:2:0, grayscale, restart
intervals, odd sizes, optimized Huffman tables.

The expected pixels are what PIL decodes, as raw files beside each image:
  <name>.png.rgba   Image.open(f).convert("RGBA").tobytes()
  <name>.png.s16    (16-bit gray only) the samples, big-endian 16 bits
  <name>.jpg.raw    Image.open(f).tobytes() (RGB or L)
manifest.txt has one line per image:
  png <file> <width> <height> rgba|s16
  jpg <file> <width> <height> <channels>
Deterministic: fixed seeds; rerunning rewrites the files byte for byte (as
long as PIL's libjpeg is the same).

Dataset fixtures (test_dataset.fd): tiny.idx3 / tiny.idx1 (IDX, 6 images of
4x5), tiny.cifar (CIFAR-10 binary, 4 records), tiny.tar (3 images in two
class folders), tiny.csv.
"""

import io
import os
import random
import struct
import sys
import tarfile
import zlib

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OUT = os.path.join(ROOT, "tests", "ml", "images")


# ─── a PNG encoder ──────────────────────────────────────────────────────

def chunk(tp, data):
    c = zlib.crc32(tp + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tp + data + struct.pack(">I", c)


def channels_of(ct):
    return {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ct]


def pack_row(pixels, nch, depth):
    """pixels: list of tuples of samples -> the row's bytes."""
    if depth == 8:
        return bytes(v for px in pixels for v in px)
    if depth == 16:
        return b"".join(struct.pack(">H", v) for px in pixels for v in px)
    out = bytearray()
    acc = 0
    nbits = 0
    for px in pixels:
        acc = (acc << depth) | px[0]
        nbits += depth
        if nbits == 8:
            out.append(acc)
            acc = 0
            nbits = 0
    if nbits:
        out.append(acc << (8 - nbits))
    return bytes(out)


def paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def filter_row(ft, row, prev, bpp):
    out = bytearray([ft])
    for i, x in enumerate(row):
        a = row[i - bpp] if i >= bpp else 0
        b = prev[i] if prev is not None else 0
        c = prev[i - bpp] if (prev is not None and i >= bpp) else 0
        if ft == 0:
            p = 0
        elif ft == 1:
            p = a
        elif ft == 2:
            p = b
        elif ft == 3:
            p = (a + b) >> 1
        else:
            p = paeth(a, b, c)
        out.append((x - p) & 255)
    return bytes(out)


ADAM7 = [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
         (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]


def encode_png(w, h, ct, depth, pix, interlace=0, palette=None, trns=None,
               idat_split=97, filt=None):
    """pix[y][x] = tuple of samples. filt: None rotates the five filters."""
    nch = channels_of(ct)
    bpp = max(1, nch * depth // 8)
    raw = bytearray()
    rowno = 0
    passes = ADAM7 if interlace else [(0, 0, 1, 1)]
    for (x0, y0, dx, dy) in passes:
        xs = list(range(x0, w, dx))
        ys = list(range(y0, h, dy))
        if not xs or not ys:
            continue
        prev = None
        for y in ys:
            row = pack_row([pix[y][x] for x in xs], nch, depth)
            ft = (rowno % 5) if filt is None else filt
            raw += filter_row(ft, row, prev, bpp)
            prev = row
            rowno += 1
    z = zlib.compress(bytes(raw), 9)
    out = b"\x89PNG\r\n\x1a\n"
    out += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, depth, ct, 0, 0, interlace))
    out += chunk(b"tEXt", b"Comment\x00AI85 test image")
    if palette is not None:
        out += chunk(b"PLTE", bytes(v for rgb in palette for v in rgb))
    if trns is not None:
        out += chunk(b"tRNS", trns)
    for i in range(0, len(z), idat_split):
        out += chunk(b"IDAT", z[i:i + idat_split])
    out += chunk(b"IEND", b"")
    return out


def make_pixels(rng, w, h, ct, depth, npal=0):
    nch = channels_of(ct)
    top = (1 << depth) - 1
    if ct == 3:
        top = npal - 1
    pix = []
    for y in range(h):
        row = []
        for x in range(w):
            px = []
            for c in range(nch):
                if rng.random() < 0.3:
                    v = rng.randint(0, top)
                else:
                    v = ((x * 37 + y * 23 + c * 71) * (top + 1) // (w * 37 + h * 23 + 1)) % (top + 1)
                px.append(v)
            row.append(tuple(px))
        pix.append(row)
    return pix


# ─── writing a case ─────────────────────────────────────────────────────

class Out:
    def __init__(self, folder):
        self.folder = folder
        self.lines = []
        os.makedirs(folder, exist_ok=True)

    def write(self, name, data):
        with open(os.path.join(self.folder, name), "wb") as f:
            f.write(data)

    def add_png(self, name, data):
        self.write(name, data)
        im = Image.open(io.BytesIO(data))
        im.load()
        if im.mode in ("I;16", "I;16B", "I"):
            vals = list(im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())
            self.write(name + ".s16", b"".join(struct.pack(">H", v) for v in vals))
            self.lines.append("png %s %d %d s16" % (name, im.width, im.height))
        else:
            self.write(name + ".rgba", im.convert("RGBA").tobytes())
            self.lines.append("png %s %d %d rgba" % (name, im.width, im.height))

    def add_jpg(self, name, data):
        self.write(name, data)
        im = Image.open(io.BytesIO(data))
        im.load()
        assert im.mode in ("RGB", "L"), im.mode
        self.write(name + ".raw", im.tobytes())
        self.lines.append("jpg %s %d %d %d" % (name, im.width, im.height, 3 if im.mode == "RGB" else 1))

    def finish(self):
        with open(os.path.join(self.folder, "manifest.txt"), "w", newline="\n") as f:
            f.write("\n".join(self.lines) + "\n")


def png_case(out, rng, name, w, h, ct, depth, interlace=0, trns_kind=None, filt=None):
    palette = None
    trns = None
    npal = 0
    if ct == 3:
        npal = min(1 << depth, 1 + rng.randint(1, (1 << depth)))
        npal = max(npal, 2)
        palette = [(rng.randint(0, 255), rng.randint(0, 255), rng.randint(0, 255)) for _ in range(npal)]
    pix = make_pixels(rng, w, h, ct, depth, npal)
    if trns_kind == "pal":
        trns = bytes(rng.randint(0, 255) for _ in range(max(1, npal - 1)))
    elif trns_kind == "key":
        key = pix[h // 2][w // 2]
        trns = b"".join(struct.pack(">H", v) for v in key)
    data = encode_png(w, h, ct, depth, pix, interlace, palette, trns,
                      idat_split=rng.randint(13, 200), filt=filt)
    out.add_png(name, data)


def smooth_rgb(rng, w, h, mode):
    im = Image.new("RGB", (w, h))
    px = im.load()
    a, b, c = rng.random() * 6, rng.random() * 6, rng.random() * 6
    for y in range(h):
        for x in range(w):
            r = int(128 + 100 * ((x * a + y) % 7) / 7) % 256
            g = (x * 255 // max(1, w - 1) + rng.randint(-20, 20)) % 256
            bl = (y * 255 // max(1, h - 1)) ^ (int(c * x) & 63)
            if (x // 5 + y // 4) % 3 == 0:
                g = 255 - g
            px[x, y] = (r, g, bl % 256)
    return im.convert(mode)


def jpg_case(out, rng, name, w, h, mode, **opts):
    im = smooth_rgb(rng, w, h, mode)
    buf = io.BytesIO()
    im.save(buf, "JPEG", **opts)
    data = buf.getvalue()
    if "restart_marker_blocks" in opts or "restart_marker_rows" in opts:
        assert b"\xff\xdd" in data, "PIL wrote no DRI segment"
    out.add_jpg(name, data)


def fixed_cases(out):
    rng = random.Random(85)
    # every color type and bit depth
    png_case(out, rng, "g1.png", 13, 7, 0, 1)
    png_case(out, rng, "g2.png", 9, 5, 0, 2)
    png_case(out, rng, "g4.png", 17, 3, 0, 4)
    png_case(out, rng, "g8_trns.png", 16, 16, 0, 8, trns_kind="key")
    png_case(out, rng, "g16.png", 11, 9, 0, 16)
    png_case(out, rng, "rgb8.png", 20, 15, 2, 8)
    png_case(out, rng, "rgb16.png", 7, 6, 2, 16)
    png_case(out, rng, "rgb8_trns.png", 10, 10, 2, 8, trns_kind="key")
    png_case(out, rng, "p1.png", 15, 4, 3, 1)
    png_case(out, rng, "p2_trns.png", 9, 9, 3, 2, trns_kind="pal")
    png_case(out, rng, "p4.png", 12, 7, 3, 4)
    png_case(out, rng, "p8_trns.png", 25, 13, 3, 8, trns_kind="pal")
    png_case(out, rng, "ga8.png", 8, 8, 4, 8)
    png_case(out, rng, "ga16.png", 5, 5, 4, 16)
    png_case(out, rng, "rgba8.png", 19, 11, 6, 8)
    png_case(out, rng, "rgba16.png", 6, 4, 6, 16)
    # Adam7, with passes that are empty for the small sizes
    png_case(out, rng, "rgba8_i.png", 23, 19, 6, 8, interlace=1)
    png_case(out, rng, "g4_i.png", 9, 10, 0, 4, interlace=1)
    png_case(out, rng, "p2_i.png", 3, 3, 3, 2, interlace=1, trns_kind="pal")
    png_case(out, rng, "rgb16_i.png", 13, 5, 2, 16, interlace=1)
    png_case(out, rng, "g1_i.png", 1, 1, 0, 1, interlace=1)
    png_case(out, rng, "g16_i.png", 6, 7, 0, 16, interlace=1)
    # one filter type throughout (Paeth, Average)
    png_case(out, rng, "rgb8_paeth.png", 21, 9, 2, 8, filt=4)
    png_case(out, rng, "ga8_avg.png", 14, 6, 4, 8, filt=3)
    # written by PIL itself
    im = smooth_rgb(rng, 31, 17, "RGB")
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    out.add_png("pil_rgb.png", buf.getvalue())
    buf = io.BytesIO()
    im.quantize(colors=16).save(buf, "PNG")
    out.add_png("pil_p.png", buf.getvalue())

    # JPEG: baseline, PIL (libjpeg) encoder
    jpg_case(out, rng, "q90_444.jpg", 32, 24, "RGB", quality=90, subsampling=0)
    jpg_case(out, rng, "q50_420_odd.jpg", 33, 17, "RGB", quality=50, subsampling=2)
    jpg_case(out, rng, "q90_422.jpg", 41, 23, "RGB", quality=90, subsampling=1)
    jpg_case(out, rng, "q75_420_rst.jpg", 48, 40, "RGB", quality=75, subsampling=2, restart_marker_blocks=3)
    jpg_case(out, rng, "gray_q85.jpg", 27, 19, "L", quality=85)
    jpg_case(out, rng, "gray_rst.jpg", 40, 33, "L", quality=60, restart_marker_rows=1)
    jpg_case(out, rng, "q50_444_opt.jpg", 16, 16, "RGB", quality=50, subsampling=0, optimize=True)
    jpg_case(out, rng, "q95_420_tiny.jpg", 5, 3, "RGB", quality=95, subsampling=2)
    jpg_case(out, rng, "q80_420.jpg", 64, 48, "RGB", quality=80, subsampling=2)
    jpg_case(out, rng, "q90_422_odd_rst.jpg", 37, 29, "RGB", quality=90, subsampling=1, restart_marker_blocks=5)


def many_cases(out, n):
    rng = random.Random(1000)
    kinds = [(0, 1), (0, 2), (0, 4), (0, 8), (0, 16), (2, 8), (2, 16), (3, 1), (3, 2),
             (3, 4), (3, 8), (4, 8), (4, 16), (6, 8), (6, 16)]
    for i in range(n):
        w = rng.randint(1, 40)
        h = rng.randint(1, 40)
        if i % 2 == 0:
            ct, depth = kinds[rng.randrange(len(kinds))]
            tk = None
            if ct == 3 and rng.random() < 0.5:
                tk = "pal"
            elif ct in (0, 2) and depth == 8 and rng.random() < 0.3:
                tk = "key"
            png_case(out, rng, "m%04d.png" % i, w, h, ct, depth,
                     interlace=rng.randint(0, 1), trns_kind=tk)
        else:
            mode = "L" if rng.random() < 0.2 else "RGB"
            opts = {"quality": rng.choice([30, 50, 75, 90, 95])}
            if mode == "RGB":
                opts["subsampling"] = rng.choice([0, 1, 2])
            if rng.random() < 0.3:
                opts["restart_marker_blocks"] = rng.randint(1, 6)
            if rng.random() < 0.3:
                opts["optimize"] = True
            jpg_case(out, rng, "m%04d.jpg" % i, w, h, mode, **opts)


# ─── dataset fixtures ───────────────────────────────────────────────────

def dataset_fixtures(out):
    # IDX: 6 images of 4x5, labels 0..5
    imgs = bytes((i * 20 + j) % 256 for i in range(6) for j in range(20))
    out.write("tiny.idx3", struct.pack(">BBBBIII", 0, 0, 8, 3, 6, 4, 5) + imgs)
    out.write("tiny.idx1", struct.pack(">BBBBI", 0, 0, 8, 1, 6) + bytes([3, 1, 4, 1, 5, 9]))
    # CIFAR-10 binary: label byte, then 1024 R, 1024 G, 1024 B
    rec = bytearray()
    for r in range(4):
        rec.append([7, 2, 0, 9][r])
        for c in range(3):
            for p in range(1024):
                rec.append((r * 50 + c * 30 + p) % 256)
    out.write("tiny.cifar", bytes(rec))
    # tar: two class folders, a PNG and two JPEGs
    rng = random.Random(7)
    bio = io.BytesIO()
    with tarfile.open(fileobj=bio, mode="w", format=tarfile.USTAR_FORMAT) as tf:
        def add(name, data):
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            ti.mtime = 0
            tf.addfile(ti, io.BytesIO(data))
        pix = make_pixels(rng, 6, 4, 2, 8)
        add("cat/a.png", encode_png(6, 4, 2, 8, pix))
        for nm in ("dog/b.jpg", "dog/c.jpg"):
            buf = io.BytesIO()
            smooth_rgb(rng, 8, 8, "RGB").save(buf, "JPEG", quality=90)
            add(nm, buf.getvalue())
        add("README.txt", b"not an image\n")
    out.write("tiny.tar", bio.getvalue())
    # CSV: two features and a label
    out.write("tiny.csv", b"a,b,label\n1.5,2,0\n-3,0.25,1\n4,5,1\n")


def main(argv):
    many = 0
    folder = OUT
    i = 0
    while i < len(argv):
        if argv[i] == "--many":
            many = int(argv[i + 1])
            i += 2
        elif argv[i] == "--out":
            folder = argv[i + 1]
            i += 2
        else:
            print(__doc__)
            return 2
    out = Out(folder)
    if many:
        many_cases(out, many)
    else:
        fixed_cases(out)
        dataset_fixtures(out)
    out.finish()
    print("gen_images: %d images in %s" % (len(out.lines), folder))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

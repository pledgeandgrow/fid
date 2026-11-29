#!/usr/bin/env python3
"""Fuzz stdlib/torch_pt.fd (aiml-roadmap AI34): mutants of the pickles and
zips torch.save writes, run through tests/ml/fuzz_torch_pt.fd.

    python tests/ml/fuzz_torch_pt.py --fid <fid> [-n 10000] [--seed 1]
        [--backend emit|ccompile] [--out <dir>] [--timeout 20]

Seeds: the data.pkl of each good file of tests/ml/data/torch_pt (raw
pickles, `P`) and the files themselves (`Z`). A zip mutant is either the
file's bytes mutated, or a zip rebuilt around a mutated data.pkl (valid
CRCs, so the unpickler sees the mutation). Pickle mutations: byte flips,
deletions, truncation, duplicated spans, opcodes and integers spliced in
(huge lengths, negative sizes, deep MARK nesting, memo indexes).

The driver loads every input; a finding is an input after which it does
not print END (a panic, a crash, a hang past --timeout). Findings are kept
in <out>/finding-<n>.bin with the driver's output. Exit status 1 when there
is a finding. Not a check.sh test (it takes minutes); run it by hand.
The inputs are written under --out (default: a folder in the system temp).
"""
import argparse
import io
import os
import random
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DATA = os.path.join(ROOT, "tests", "ml", "data", "torch_pt")
GOOD = ["mlp_state.pt", "mixed.pt", "params.pt", "checkpoint.pt", "conv_state.pt"]

SPLICE = [b"(", b")", b"t", b"]", b"}", b"e", b"u", b"s", b"a", b"R", b"Q", b"b", b"0", b"1", b"2",
          b"q\xff", b"h\x00", b"h\xff", b"j\xff\xff\xff\x7f", b"r\xff\xff\xff\xff", b"\x94",
          b"K\xff", b"J\xff\xff\xff\xff", b"M\xff\xff", b"\x8a\x09" + b"\xff" * 9, b"\x8a\x08" + b"\x80" + b"\x00" * 7,
          b"X\xff\xff\xff\x7f", b"X\x00\x00\x00\x80", b"\x8c\xff", b"\x8d" + b"\xff" * 8, b"C\x05ab",
          b"G\x7f\xf8\x00\x00\x00\x00\x00\x00", b"\x95\x10\x00\x00\x00\x00\x00\x00\x00", b"\x93",
          b"ctorch._utils\n_rebuild_tensor_v2\n", b"ccollections\nOrderedDict\n", b"cos\nsystem\n",
          b"ctorch\nFloatStorage\n", b"(" * 1000, b"]" * 50 + b"e" * 50, b".", b"N", b"\x88", b"\x89",
          b"K\x00K\x00\x86", b"(X\x07\x00\x00\x00storagectorch\nFloatStorage\nX\x01\x00\x00\x009X\x03\x00\x00\x00cpuJ\xff\xff\xff\x7ftQ"]


def mutate(r, b):
    b = bytearray(b)
    for _ in range(r.randint(1, 4)):
        n = len(b)
        k = r.randint(0, 6)
        i = r.randrange(n + 1)
        if k == 0 and n:
            del b[i:i + r.randint(1, 16)]
        elif k == 1:
            b[i:i] = r.choice(SPLICE)
        elif k == 2 and n:
            j = min(n, i + r.randint(1, 32))
            b[j:j] = b[i:j] * r.randint(1, 3)
        elif k == 3:
            del b[i:]
        elif k == 4 and n:
            b[min(i, n - 1)] = r.randrange(256)
        elif k == 5 and n:
            b[min(i, n - 1)] ^= 1 << r.randrange(8)
        else:
            w = r.choice([0, 1, 0x7F, 0x80, 0xFF, 0x7FFFFFFF, 0xFFFFFFFF])
            b[i:i] = w.to_bytes(4, "little")
    return bytes(b)


def pickles():
    out = []
    for g in GOOD:
        z = zipfile.ZipFile(os.path.join(DATA, g))
        name = [n for n in z.namelist() if n.endswith("data.pkl")][0]
        out.append((g, z, name, z.read(name)))
    return out


def rezip(z, name, pkl):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as w:
        for info in z.infolist():
            data = pkl if info.filename == name else z.read(info.filename)
            w.writestr(zipfile.ZipInfo(info.filename, date_time=(1980, 1, 1, 0, 0, 0)), data)
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fid", required=True)
    ap.add_argument("-n", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--backend", default="emit")
    ap.add_argument("--out", default=os.path.join(tempfile.gettempdir(), "fid-fuzz-torch-pt"))
    ap.add_argument("--timeout", type=int, default=20)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    exe = os.path.join(a.out, "fuzz_torch_pt.exe")
    env = dict(os.environ)
    env.setdefault("FID_HOME", ROOT)
    env.setdefault("CC", "zig cc")
    q = subprocess.run([a.fid, a.backend, os.path.join(ROOT, "tests", "ml", "fuzz_torch_pt.fd"), "-o", exe],
                       capture_output=True, text=True, errors="replace", env=env, cwd=ROOT)
    if q.returncode != 0 or not os.path.exists(exe):
        print("could not build the driver:\n" + (q.stdout + q.stderr)[-3000:])
        sys.exit(2)
    r = random.Random(a.seed)
    seeds = pickles()
    inputs = os.path.join(a.out, "inputs")
    os.makedirs(inputs, exist_ok=True)
    paths = []
    kinds = {"pickle": 0, "zip_bytes": 0, "zip_rebuilt": 0}
    # first the seeds themselves: each must load, or the run proves nothing
    for k, (g, z, name, pkl) in enumerate(seeds):
        for tag, data in ((b"P", pkl), (b"Z", open(os.path.join(DATA, g), "rb").read())):
            pth = os.path.join(inputs, "seed-%d-%s.bin" % (k, tag.decode()))
            with open(pth, "wb") as f:
                f.write(tag + data)
            paths.append(pth)
    nseeds = len(paths)
    for i in range(a.n):
        g, z, name, pkl = r.choice(seeds)
        k = r.randrange(3)
        if k == 0:
            data, kind = b"P" + mutate(r, pkl), "pickle"
        elif k == 1:
            data, kind = b"Z" + mutate(r, open(os.path.join(DATA, g), "rb").read()), "zip_bytes"
        else:
            data, kind = b"Z" + rezip(z, name, mutate(r, pkl)), "zip_rebuilt"
        kinds[kind] += 1
        pth = os.path.join(inputs, "%05d.bin" % i)
        with open(pth, "wb") as f:
            f.write(data)
        paths.append(pth)
    lst = os.path.join(a.out, "inputs.txt")
    with open(lst, "wb") as f:
        f.write("\n".join(x.replace(os.sep, "/") for x in paths).encode("utf-8"))
    start = 0
    findings = 0
    ok = refused = 0
    seed_ok = 0
    while start < len(paths):
        try:
            p = subprocess.run([exe, lst, str(start)], capture_output=True, timeout=max(a.timeout, 60) * 10)
            out = (p.stdout + p.stderr).decode("utf-8", "replace")
            rc = p.returncode
        except subprocess.TimeoutExpired as e:
            out = ((e.stdout or b"") + (e.stderr or b"")).decode("utf-8", "replace")
            rc = "timeout"
        last_begin = -1
        for line in out.splitlines():
            if line.startswith("BEGIN "):
                last_begin = int(line.split()[1])
            elif line.startswith("END "):
                if line.endswith(" ok"):
                    ok += 1
                    if int(line.split()[1]) < nseeds:
                        seed_ok += 1
                else:
                    refused += 1
        if "DONE" in out and rc == 0:
            break
        if last_begin < 0:
            print("the driver printed nothing (exit %s):\n%s" % (rc, out[-2000:]))
            sys.exit(2)
        # the input at last_begin did not finish: a finding
        findings += 1
        src = paths[last_begin]
        dst = os.path.join(a.out, "finding-%d.bin" % findings)
        with open(src, "rb") as f, open(dst, "wb") as g:
            g.write(f.read())
        with open(dst + ".out", "w", encoding="utf-8") as g:
            g.write("exit: %s\n%s" % (rc, out[-4000:]))
        print("finding %d: input %d (%s), exit %s" % (findings, last_begin, src, rc), flush=True)
        start = last_begin + 1
    print("%d seeds, %d loaded; %d mutants (%s); %d inputs loaded, %d refused, %d findings" % (
        nseeds, seed_ok, a.n, ", ".join("%s %d" % kv for kv in kinds.items()), ok, refused, findings))
    if seed_ok != nseeds:
        print("a seed did not load: the run proves nothing")
        sys.exit(2)
    sys.exit(1 if findings else 0)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Files Fides writes, loaded by Python (aiml-roadmap AI25 and AI26).

Runs tests/ml/test_safetensors_write.fd and tests/ml/test_npy_write.fd with
ML_IO_OUT set to a temporary folder (outside the tree), so that they write
their files there, then loads every file with the reference libraries and
compares each element's bits with what the Fides program was asked to
write (tests/ml/oracle/safetensors_write.json, npy_write.json):

  fides_np.safetensors   safetensors.numpy.load_file (+ its metadata)
  fides_all.safetensors  safetensors.torch.load_file (it holds BF16)
  fides_<id>.npy         np.load
  fides_stored.npz       np.load (zip entries stored by zip.fd)
  fides_deflated.npz     np.load (zip entries deflated by compress.fd)

This is not a gen_*.py (gen.py does not run it) and check.sh does not run
it: it needs both a fid and Python.

    python tests/ml/oracle/check_io_python.py [--fid <fid>] [--backend run|ccompile|emit]

Exit 0 when every file loads with the same values.
"""

import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile

import numpy as np
import torch
from safetensors import safe_open
from safetensors.numpy import load_file as np_load_file
from safetensors.torch import load_file as torch_load_file

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
SIZE = {"F64": 8, "F32": 4, "F16": 2, "BF16": 2, "I8": 1, "I16": 2, "I32": 4,
        "I64": 8, "U8": 1, "U16": 2, "U32": 4, "U64": 8, "BOOL": 1}

failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


def run_fides(fid, backend, test, out):
    env = dict(os.environ, ML_IO_OUT=out, FID_HOME=ROOT)
    src = os.path.join("tests", "ml", test)
    if backend == "run":
        cmd = [fid, "run", src]
    else:
        exe = os.path.join(out, test[:-3] + ".exe")
        b = subprocess.run([fid, backend, src, "-o", exe], cwd=ROOT, env=env,
                           capture_output=True, text=True)
        if b.returncode != 0:
            check(False, "%s builds with %s: %s" % (test, backend, (b.stdout + b.stderr)[-400:]))
            return
        cmd = [exe]
    r = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    lines = [l for l in r.stdout.splitlines() if l.strip()]
    last = lines[-1] if lines else ""
    check(r.returncode == 0 and last.startswith("PASS "), "%s on %s: %s" % (test, backend, last))


def raw_bits(t, dtype):
    size = SIZE[dtype]
    if t.numel() == 0:
        return []
    b = t.contiguous().view(-1).view(torch.uint8).numpy().tobytes()
    return ["%0*x" % (2 * size, int(w)) for w in np.frombuffer(b, dtype="<u%d" % size)]


def np_raw_bits(a, dtype):
    return raw_bits(torch.from_numpy(np.ascontiguousarray(a).copy()), dtype) if a.size else []


def check_safetensors(out):
    spec = json.load(open(os.path.join(HERE, "safetensors_write.json")))
    p_np = os.path.join(out, "fides_np.safetensors")
    p_all = os.path.join(out, "fides_all.safetensors")
    check(os.path.exists(p_np) and os.path.exists(p_all), "the Fides safetensors files exist")
    if failures:
        return
    a = np_load_file(p_np)
    with safe_open(p_np, framework="np") as f:
        check(f.metadata() == spec["ref_np_meta"], "fides_np.safetensors metadata %r" % (f.metadata(),))
    t = torch_load_file(p_all)
    with safe_open(p_all, framework="pt") as f:
        check(f.metadata() == spec["ref_all_meta"], "fides_all.safetensors metadata")
    n_np = 0
    for s in spec["tensors"]:
        name, dt = s["name"], s["dtype"]
        if dt != "BF16":
            x = a.get(name)
            ok = x is not None and list(x.shape) == s["shape"] and np_raw_bits(x, dt) == s["bits"]
            check(ok, "numpy.load_file %s %s %s" % (name, dt, s["shape"]))
            n_np += 1
        y = t.get(name)
        ok = y is not None and list(y.shape) == s["shape"] and raw_bits(y, dt) == s["bits"]
        check(ok, "torch.load_file %s %s %s" % (name, dt, s["shape"]))
    check(len(a) == n_np and len(t) == len(spec["tensors"]), "no other tensors in the files")


def check_npy(out):
    spec = json.load(open(os.path.join(HERE, "npy_write.json")))
    refs = {}
    for s in spec["arrays"]:
        short = s["id"][len("write/"):]
        p = os.path.join(out, "fides_%s.npy" % short)
        ref = np.load(os.path.join(ROOT, s["file"]))
        refs[short] = ref
        if not os.path.exists(p):
            check(False, "%s exists" % p)
            continue
        x = np.load(p, allow_pickle=False)
        ok = (x.dtype == ref.dtype and x.shape == ref.shape
              and np.ascontiguousarray(x).tobytes() == np.ascontiguousarray(ref).tobytes())
        check(ok, "np.load fides_%s.npy %s %s" % (short, x.dtype.str, x.shape))
        if s.get("values") is not None:
            want = np.array([struct.unpack(">d", bytes.fromhex(h))[0] for h in s["values"]]).reshape(s["shape"])
            with np.errstate(all="ignore"):
                want = want.astype(s["descr"])
            check(want.tobytes() == x.astype(s["descr"]).tobytes(), "  values of fides_%s.npy are astype(%s) of the given f64" % (short, s["descr"]))
    for kind in ("stored", "deflated"):
        p = os.path.join(out, "fides_%s.npz" % kind)
        if not os.path.exists(p):
            check(False, "%s exists" % p)
            continue
        z = np.load(p, allow_pickle=False)
        # every array is stored; five are deflated (test_npy_write.fd)
        want_n = len(refs) if kind == "stored" else 5
        check(set(z.files) <= set(refs) and len(z.files) == want_n,
              "np.load fides_%s.npz lists %d arrays" % (kind, len(z.files)))
        for k in z.files:
            ref = refs[k]
            x = z[k]
            check(x.dtype == ref.dtype and x.shape == ref.shape and x.tobytes() == ref.tobytes(),
                  "np.load fides_%s.npz[%r]" % (kind, k))
        import zipfile
        zf = zipfile.ZipFile(p)
        want = zipfile.ZIP_STORED if kind == "stored" else zipfile.ZIP_DEFLATED
        check(all(i.compress_type == want for i in zf.infolist()) and zf.testzip() is None,
              "fides_%s.npz: every entry %s, CRC-32s right (zipfile.testzip)" % (kind, kind))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fid", default=os.environ.get("FID", os.path.join(ROOT, "release", "fid.exe")))
    ap.add_argument("--backend", default="run", choices=["run", "ccompile", "emit"])
    ap.add_argument("--keep", action="store_true", help="keep the temporary folder")
    args = ap.parse_args()
    out = tempfile.mkdtemp(prefix="fid-ml-io-")
    try:
        run_fides(args.fid, args.backend, "test_safetensors_write.fd", out)
        run_fides(args.fid, args.backend, "test_npy_write.fd", out)
        check_safetensors(out)
        check_npy(out)
    finally:
        if args.keep:
            print("files kept in " + out)
        else:
            shutil.rmtree(out, ignore_errors=True)
    print("%s: %d failure(s)" % ("PASS" if not failures else "FAIL", len(failures)))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

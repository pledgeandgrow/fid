#!/usr/bin/env python3
"""TG22: generated C keeps the f32 kernel's scalar locals out of alloca slots."""
import argparse
import os
import re
import subprocess
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fid", default=os.path.join("release", "fid.exe"))
    ap.add_argument("--src", default=os.path.join("tests", "nattools", "tg22_c_scalars.fd"))
    ap.add_argument("--out", default=os.path.join("build", "tg22", "tg22_c_scalars.c"))
    a = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    env = dict(os.environ)
    env.pop("FID_C_IROPT", None)
    env["FID_VERIFY"] = "1"
    with open(a.out, "wb") as out:
        p = subprocess.run([a.fid, "dump-c", a.src], stdout=out, stderr=subprocess.PIPE, env=env)
    if p.returncode:
        sys.stderr.buffer.write(p.stderr)
        return p.returncode
    text = open(a.out, encoding="utf-8").read()
    m = re.search(r"static float kernel\([^\n]*\) \{(.*?)(?=\nstatic |\Z)", text, re.S)
    if not m:
        print("FAIL: no scalar float kernel function in generated C")
        return 1
    body = m.group(1)
    floats = re.findall(r"^    float v\d+ = 0;", body, re.M)
    if len(floats) < 16:
        print(f"FAIL: only {len(floats)} float C locals; sixteen accumulators required")
        return 1
    bad = [ln.strip() for ln in body.splitlines() if "alloca" in ln.lower()]
    if bad:
        print("FAIL: kernel still has alloca-backed memory:")
        print("\n".join(bad[:12]))
        return 1
    print(f"tg22 C scalars ok ({len(floats)} float locals, no alloca)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

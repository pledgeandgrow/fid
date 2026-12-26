#!/usr/bin/env python3
"""OM204 focused optimized-artifact determinism gate.

Runs the explicitly enabled IR optimizer while dumping generated C twice in
independent compiler processes and compares every output byte. This is not a
stage-2/stage-3 self-host fixpoint; it is the focused artifact comparison that
must accompany that larger gate.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCES = (
    "tests/bootstrap/test_midend_inline2_limits.fd",
    "tests/bootstrap/test_midend_icf.fd",
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("sources", nargs="*", default=list(DEFAULT_SOURCES))
    parser.add_argument("--fid", default=os.environ.get("FID", "release/fid-dev.exe"))
    parser.add_argument("--out", default="build/om204")
    args = parser.parse_args()
    fid = Path(args.fid)
    if not fid.is_absolute():
        fid = ROOT / fid
    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    failed = False
    for source_name in args.sources:
        source = ROOT / source_name
        products = []
        for round_index in range(2):
            result = subprocess.run(
                [str(fid), "dump-c", str(source), "--iropt"],
                cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                timeout=180,
            )
            if result.returncode != 0:
                print(f"FAIL {source_name} round {round_index + 1}: dump-c --iropt exited {result.returncode}")
                sys.stdout.buffer.write(result.stderr)
                failed = True
                break
            artifact = out / f"{source.stem}.round{round_index + 1}.c"
            artifact.write_bytes(result.stdout)
            products.append(result.stdout)
        if len(products) != 2:
            continue
        left_hash = hashlib.sha256(products[0]).hexdigest()
        right_hash = hashlib.sha256(products[1]).hexdigest()
        if products[0] != products[1]:
            failed = True
            print(f"FAIL {source_name}: optimized C differs: {left_hash} != {right_hash}")
            for index, (left, right) in enumerate(zip(products[0].splitlines(), products[1].splitlines()), 1):
                if left != right:
                    print(f"first differing line: {index}")
                    break
        else:
            print(f"ok: {source_name}: two optimized C artifacts are byte-identical ({len(products[0])} bytes, sha256 {left_hash})")
    if failed:
        return 1
    print(f"om204 optimized determinism: {len(args.sources)} sources passed; full self-host stage comparison still required")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

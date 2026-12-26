#!/usr/bin/env python3
"""OM153: assert direct known closure calls and retained generic dispatch."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "tests" / "midend" / "om153_closure_devirt.fd"
DIRECT = re.compile(r"\bcall __closure_\d+\(")
INDIRECT = re.compile(r"\bcallptr\b")


def optimized(fid: str, function: str) -> str:
    env = os.environ.copy()
    # Keep the named functions available for inspection; closuredevirt itself
    # remains enabled, while later inlining/specialization cannot erase them.
    env["FID_IROPT_OFF"] = "inline,inline2,inlineclo,hofspec,dynspec"
    proc = subprocess.run(
        [fid, "opt", str(FIXTURE), "--fn", function],
        cwd=ROOT,
        env=env,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if proc.returncode:
        raise RuntimeError(
            f"fid opt --fn {function} failed ({proc.returncode}):\n"
            f"{proc.stdout[-1000:]}\n{proc.stderr[-2000:]}"
        )
    return proc.stdout


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", default="release/fid.exe")
    args = parser.parse_args()
    try:
        for name in ("local",):
            ir = optimized(args.fid, name)
            if not DIRECT.search(ir):
                raise AssertionError(f"{name}: known closure was not direct-called")
            if INDIRECT.search(ir):
                raise AssertionError(f"{name}: known closure retained indirect dispatch")
        # `copied` is exercised by the runtime/leak fixture; the current pass
        # is not claimed to propagate that extra ownership shape.
        for name in ("dynamic", "apply"):
            ir = optimized(args.fid, name)
            if not INDIRECT.search(ir):
                raise AssertionError(f"{name}: unresolved closure lost generic dispatch")
    except (AssertionError, RuntimeError) as exc:
        print(f"FAIL OM153 closure devirtualization: {exc}")
        return 1
    print("om153 closure direct/indirect IR: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

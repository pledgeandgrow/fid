#!/usr/bin/env python3
"""FC10 focused gate: the machine layer has only the MIR allocation path.

The static check prevents the deleted direct allocator and its kill switch
from returning. The optional compile checks use an existing fid; they are
smoke coverage, not a replacement for the native target suites.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def code_without_comments(text: str) -> str:
    # The deleted names occur in historical comments; only executable source
    # is relevant. None of the patterns spans a line or requires string parsing.
    return "\n".join(line.split("//", 1)[0] for line in text.splitlines())


def run(cmd: list[str], *, env: dict[str, str] | None = None) -> None:
    print("+", " ".join(str(part) for part in cmd), flush=True)
    proc = subprocess.run(cmd, cwd=ROOT, env=env, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"command exited {proc.returncode}: {cmd}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", default="release/fid.exe")
    parser.add_argument("--compile", action="store_true", help="check nat_ir and emit hello for four targets")
    parser.add_argument("--out", default="build/fc10-direct-path")
    args = parser.parse_args()

    source = (ROOT / "compiler/nat_ir.fd").read_text(encoding="utf-8")
    code = code_without_comments(source)
    forbidden = {
        "direct register allocator": r"\bng_regalloc\b",
        "direct allocator marker": r"\bNG_REGALLOC\b",
        "direct-path MIR flag": r"\bNG_MIR\b",
        "direct-path virtual register helper": r"\bng_vreg\b",
        "MIR kill-switch query": r'ng_on\(\s*"mir"\s*\)',
    }
    failures = []
    for label, pattern in forbidden.items():
        if re.search(pattern, code):
            failures.append(label)

    switches = (ROOT / "docs/verification/kill-switches.md").read_text(encoding="utf-8")
    if re.search(r"FID_NAT_OFF[^\n`]*\bmir\b|`mir`", switches):
        failures.append("documented FID_NAT_OFF=mir switch")
    if failures:
        for failure in failures:
            print(f"FAIL: {failure}", file=sys.stderr)
        return 1
    print("static: direct allocator and MIR switch absent")

    if args.compile:
        fid = str((ROOT / args.fid).resolve()) if not Path(args.fid).is_absolute() else args.fid
        env = os.environ.copy()
        env["FID_VERIFY"] = "1"
        run([fid, "check", "compiler/nat_ir.fd", "--target", "x86_64-windows"], env=env)
        out = ROOT / args.out
        out.mkdir(parents=True, exist_ok=True)
        targets = (
            ("x86_64-windows", ["--nat", "--target", "x86_64-windows"], "hello-windows.exe"),
            ("x86_64-linux", ["--target", "x86_64-linux"], "hello-x86_64-linux"),
            ("aarch64-linux", ["--target", "aarch64-linux"], "hello-aarch64-linux"),
            ("riscv64-linux", ["--target", "riscv64-linux"], "hello-riscv64-linux"),
        )
        for target, target_args, name in targets:
            output = out / name
            run([fid, "emit", *target_args, "tests/bootstrap/hello.fd", "-o", str(output)], env=env)
            if not output.is_file() or output.stat().st_size == 0:
                raise RuntimeError(f"empty or missing {target} image: {output}")
            print(f"emit: {target}: {output.stat().st_size} bytes")
        windows_image = out / "hello-windows.exe"
        if os.name == "nt":
            run([str(windows_image)], env=env)
    print("FC10 focused gate: PASS")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)

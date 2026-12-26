#!/usr/bin/env python3
"""OM186 environment snapshot/cache gate on Windows PE and POSIX generated C."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build" / "om186"
FID = Path(os.environ.get("FID", "release/fid-dev.exe"))
if not FID.is_absolute():
    FID = ROOT / FID


def run(argv, *, timeout=180):
    return subprocess.run(
        [str(x) for x in argv], cwd=ROOT,
        text=True, encoding="utf-8", errors="replace", capture_output=True,
        timeout=timeout,
    )


def require(result, label):
    if result.returncode != 0:
        print(f"error: {label} exited {result.returncode}", file=sys.stderr)
        print(result.stdout, file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        raise SystemExit(1)
    return result


def wsl(argv, *, timeout=180):
    return run(["wsl.exe", "-e", *argv], timeout=timeout)


def wsl_path(path):
    result = require(wsl(["wslpath", "-a", str(Path(path).resolve())]), "wslpath")
    return result.stdout.strip()


def expected_output(source):
    lines = source.read_text(encoding="utf-8").splitlines()
    start = lines.index("// Expected output:") + 1
    out = []
    while start < len(lines) and lines[start].startswith("//"):
        out.append(lines[start][3:])
        start += 1
    return "\n".join(out) + "\n"


def check_output(result, expected, label):
    require(result, label)
    if result.stdout != expected:
        print(f"error: {label} output mismatch", file=sys.stderr)
        print(f"--- expected ---\n{expected}", file=sys.stderr)
        print(f"--- actual ---\n{result.stdout}", file=sys.stderr)
        raise SystemExit(1)


def main():
    if os.name != "nt":
        print("error: this gate requires the Windows host and WSL GCC", file=sys.stderr)
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    source = ROOT / "tests" / "tooling" / "om186_env_mutation.fd"
    expected = expected_output(source)

    pe = OUT / "env_mutation_pe.exe"
    require(run([FID, "emit", source, "-o", pe]), "Windows PE build")
    check_output(run([pe]), expected, "Windows PE mutation run")
    print("ok: Windows PE observes every mutation and preserves old snapshots")

    c_file = OUT / "env_mutation.linux.c"
    generated = require(
        run([FID, "dump-c", source, "--target", "x86_64-linux"]),
        "Linux C generation",
    )
    c_file.write_text(generated.stdout, encoding="utf-8", newline="\n")
    linux = OUT / "env_mutation.linux"
    require(wsl([
        "gcc", "-O2", "-std=c99", "-fno-strict-overflow",
        "-fno-strict-aliasing", "-fno-optimize-sibling-calls",
        wsl_path(c_file), "-o", wsl_path(linux), "-lm", "-lpthread",
    ]), "POSIX GCC build")
    check_output(wsl([wsl_path(linux)]), expected, "POSIX generated-C mutation run")
    print("ok: POSIX generated C observes every mutation and preserves old snapshots")

    checks = [
        ROOT / "tests" / "bootstrap" / "test_lib_os.fd",
        ROOT / "tests" / "bootstrap" / "test_sandbox_os_getenv_fail.fd",
    ]
    require(run([
        sys.executable, ROOT / "scripts" / "verify" / "expect.py",
        "--fid", FID, "--backends", "run,emit", *checks,
    ]), "OS and sandbox expected-output checks")
    print("ok: existing OS behavior and sandbox capability rejection pass")
    print("om186-env-cache-check: 4 groups passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

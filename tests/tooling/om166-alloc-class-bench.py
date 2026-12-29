#!/usr/bin/env python3
"""Build and measure OM166 allocation hints on C, PE, and native backends."""

import argparse
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "tests" / "tooling" / "om166_alloc_class_bench.fd"


def run(command, *, env=None, timeout=300):
    return subprocess.run(
        [str(part) for part in command], cwd=ROOT, env=env, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout,
    )


def build(fid, backend, hint, out, cc):
    exe = out / f"om166-{backend}-{hint}.exe"
    env = os.environ.copy()
    env["FID_ALLOC_HINT"] = str(hint)
    if backend == "c":
        env["CC"] = cc
        command = [fid, "ccompile", FIXTURE, "-o", exe]
    elif backend == "pe":
        command = [fid, "emit", FIXTURE, "-o", exe]
    else:
        env["FID_VERIFY"] = "1"
        command = [fid, "emit", FIXTURE, "--nat", "-o", exe]
    result = run(command, env=env, timeout=900)
    if result.returncode:
        sys.stderr.write(result.stdout + result.stderr)
        raise RuntimeError(f"{backend} hint={hint} build failed")
    return exe


def execute(exe):
    start = time.perf_counter()
    result = run([exe], timeout=300)
    elapsed = time.perf_counter() - start
    if result.returncode:
        sys.stderr.write(result.stdout + result.stderr)
        raise RuntimeError(f"{exe.name} exited {result.returncode}")
    output = result.stdout.strip()
    if output != "0":
        raise RuntimeError(f"{exe.name}: expected checksum 0, got {output!r}")
    return elapsed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", required=True, type=Path)
    parser.add_argument("--runs", type=int, default=7)
    parser.add_argument("--cc", default=os.environ.get("CC", "bash build/clang-windows.sh"))
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "om166-bench")
    parser.add_argument("--backends", default="c,pe,nat")
    args = parser.parse_args()
    if args.runs < 7:
        parser.error("--runs must be at least 7")
    fid = args.fid.resolve()
    if not fid.is_file():
        parser.error(f"compiler not found: {fid}")
    args.out.mkdir(parents=True, exist_ok=True)

    for backend in args.backends.split(","):
        if backend not in ("c", "pe", "nat"):
            parser.error(f"unknown backend: {backend}")
        executables = {
            hint: build(fid, backend, hint, args.out, args.cc) for hint in (0, 1)
        }
        # Warm both allocators before any measurement.
        for hint in (0, 1):
            execute(executables[hint])
        samples = {0: [], 1: []}
        for index in range(args.runs):
            order = (0, 1) if index % 2 == 0 else (1, 0)
            for hint in order:
                elapsed = execute(executables[hint])
                samples[hint].append(elapsed)
                print(f"{backend} hint={hint} run={index + 1}: {elapsed:.6f} s", flush=True)
        off = samples[0]
        on = samples[1]
        off_median = statistics.median(off)
        on_median = statistics.median(on)
        print(
            f"{backend} off: median={off_median:.6f} s min={min(off):.6f} s; "
            f"on: median={on_median:.6f} s min={min(on):.6f} s; "
            f"median ratio on/off={on_median / off_median:.4f}",
            flush=True,
        )
    print(f"om166 allocation benchmark: PASS ({args.runs} measured pairs per backend)")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        print(f"om166 allocation benchmark: FAIL: {error}", file=sys.stderr)
        sys.exit(1)

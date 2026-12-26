#!/usr/bin/env python3
"""Shared current-source C fixture helpers for focused optimization gates."""
import os
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[2]
UNIT = ROOT / "tests/tooling/om63_om66_om68_c_unit.fd"


def run(argv, *, env=None, timeout=180):
    environment = os.environ.copy()
    if env:
        environment.update(env)
    return subprocess.run(
        [str(x) for x in argv], cwd=ROOT, env=environment,
        text=True, encoding="utf-8", errors="replace", capture_output=True,
        timeout=timeout,
    )


def generate(fid, work, label, off=""):
    """Generate C directly through current codegen_c, not fid's cached pipeline."""
    output = work / f"{label}.c"
    negative = work / f"{label}-negative.c"
    stats = work / f"{label}-ir.txt"
    made = run(
        [fid, "run", UNIT],
        env={
            "FID_C_OUT": str(output),
            "FID_C_NEGATIVE_OUT": str(negative),
            "FID_C_STATS": str(stats),
            "FID_C_OFF": off,
            "FID_OM68_LINKAGE": "ordinary",
        },
        timeout=300,
    )
    if made.returncode != 0 or not output.is_file() or not stats.is_file():
        raise RuntimeError(f"generation {label}: {(made.stdout + made.stderr)[-4000:]}")
    return output, negative, stats


def read_key_values(path):
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        key, value = line.split()
        rows[key] = int(value)
    return rows


def compile_c(zig, source, output, *, target=None, extra=()):
    argv = [
        zig, "cc", "-std=c99", "-O2", "-fstrict-aliasing",
        "-Wno-deprecated-non-prototype",
    ]
    if target:
        argv += ["-target", target]
    argv += [*extra, source, "-o", output]
    return run(argv, timeout=240)


def pe_text(path):
    """Return PE .text raw and virtual sizes without external binutils."""
    data = path.read_bytes()
    if data[:2] != b"MZ":
        raise RuntimeError(f"not a PE executable: {path}")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise RuntimeError(f"missing PE signature: {path}")
    sections = struct.unpack_from("<H", data, pe + 6)[0]
    optional_size = struct.unpack_from("<H", data, pe + 20)[0]
    table = pe + 24 + optional_size
    for index in range(sections):
        at = table + index * 40
        name = data[at:at + 8].rstrip(b"\0")
        if name == b".text":
            virtual_size = struct.unpack_from("<I", data, at + 8)[0]
            raw_size = struct.unpack_from("<I", data, at + 16)[0]
            return {"raw_bytes": raw_size, "virtual_bytes": virtual_size}
    raise RuntimeError(f"PE executable has no .text section: {path}")

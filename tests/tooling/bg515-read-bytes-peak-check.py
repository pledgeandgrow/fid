#!/usr/bin/env python3
"""BG515: compact file reads must avoid the word/doubling memory peak."""

import pathlib
import subprocess
import sys
import tempfile


ROOT = pathlib.Path(__file__).resolve().parents[2]
SIZE = 8 * 1024 * 1024


def measure(exe: pathlib.Path, mode: str, path: pathlib.Path):
    proc = subprocess.run(
        [sys.executable, str(ROOT / "bench" / "peakmem.py"), str(exe), mode, str(path)],
        cwd=ROOT,
        check=True,
        text=True,
        capture_output=True,
    )
    fields = proc.stdout.strip().split()
    if len(fields) < 3:
        raise RuntimeError(f"unexpected peakmem output: {proc.stdout!r}")
    return int(fields[0]), float(fields[1]), " ".join(fields[2:])


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: bg515-read-bytes-peak-check.py <native executable>")
    exe = pathlib.Path(sys.argv[1]).resolve()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="bg515-", dir=build) as tmp:
        path = pathlib.Path(tmp) / "bytes.bin"
        path.write_bytes(bytes(range(256)) * (SIZE // 256))
        compact = measure(exe, "compact", path)
        control = measure(exe, "control", path)
    expected = f"1 {SIZE} {SIZE} 255"
    if compact[2] != expected:
        raise SystemExit(f"compact output: got {compact[2]!r}, want {expected!r}")
    if control[2] != f"0 {SIZE} {SIZE} 255":
        raise SystemExit(f"unexpected control output: {control[2]!r}")
    if compact[0] * 2 >= control[0]:
        raise SystemExit(f"compact peak {compact[0]} KB is not below half of control {control[0]} KB")
    # Wall time is reported, not gated: this repository's shared Windows
    # builders can delay either process by hundreds of milliseconds.
    print(f"compact: {compact[0]} KB, {compact[1]:.1f} ms; control: {control[0]} KB, {control[1]:.1f} ms")
    print("BG515 peak check: PASS")


if __name__ == "__main__":
    main()

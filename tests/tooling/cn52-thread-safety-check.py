#!/usr/bin/env python3
"""CN52 focused thread-safety acceptance and rejection regressions.

This is a directed gate for deep copies, typed globals, closure lock order,
and the BG256 function-value decision. It is not a full backend suite or a
stress/TSan run. --native also executes each accepted case through Windows
--nat when run on Windows.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]

REJECTED = (
    ("tests/bootstrap/test_spawn_send_fail.fd", "not @send"),
    ("tests/bootstrap/test_spawn_fn_value_local_fail.fd", "starts the function value 'local_worker'"),
    ("tests/bootstrap/test_spawn_fn_value_global_fail.fd", "starts the function value 'global_worker'"),
    ("tests/conformance/s10_1_fn_value_spawn_rejected.fd", "not @send"),
    ("tests/bootstrap/test_spawn_closure_capture_fail.fd", "captures 'name' of type str"),
    ("tests/conformance/s10_1_spawn_closure_nonsend.fd", "it is not @send"),
    ("tests/bootstrap/test_cn52_fake_lock_fail.fd", "writes the global 'hits' with no lock"),
    ("tests/bootstrap/test_cn52_race_read_fail.fd", "reads the global 'total'"),
    ("tests/bootstrap/test_cn52_race_write_readlock_fail.fd", "writes the global"),
    ("tests/bootstrap/test_bg235_closure_lock_order_fail.fd", "Deadlock error"),
    ("tests/bootstrap/test_bg235_closure_call_held_fail.fd", "Deadlock error"),
)

ACCEPTED = (
    ("tests/conformance/s10_1_spawn_closure_value_rejected.fd", "42\n"),
    ("tests/bootstrap/test_spawn_vec_copy.fd", "task sees 3\nasync sees 4\nmain still has 2\n1 2\nparallel 5 7\n"),
    ("tests/bootstrap/test_cn52_mutex_global_ok.fd", "total 15\n"),
    ("tests/bootstrap/test_cn52_race_read_lock_ok.fd", "read 6\n"),
    ("tests/bootstrap/test_cn52_race_read_unsafe_ok.fd", "6\n"),
    ("tests/bootstrap/test_bg235_closure_lock_order_ok.fd", "ok\n"),
)


def execute(cmd: list[str], timeout: int = 240) -> subprocess.CompletedProcess[str]:
    print("+", " ".join(cmd), flush=True)
    return subprocess.run(cmd, cwd=ROOT, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=timeout)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", default="release/fid.exe")
    parser.add_argument("--native", action="store_true", help="emit and run accepted cases with Windows --nat")
    parser.add_argument("--out", default="build/cn52-thread-safety")
    args = parser.parse_args()
    fid_path = Path(args.fid)
    fid = str((ROOT / fid_path).resolve()) if not fid_path.is_absolute() else str(fid_path)
    failures = 0

    for name, expected in REJECTED:
        proc = execute([fid, "check", name, "--target", "x86_64-windows"])
        output = proc.stdout + proc.stderr
        if proc.returncode == 0 or expected not in output:
            failures += 1
            print(f"FAIL reject {name}: status {proc.returncode}; wanted {expected!r}\n{output}", file=sys.stderr)
        else:
            print(f"PASS reject {name}")

    out = ROOT / args.out
    if args.native:
        out.mkdir(parents=True, exist_ok=True)
    for name, expected in ACCEPTED:
        if args.native:
            image = out / (Path(name).stem + ".exe")
            proc = execute([fid, "emit", "--nat", "--target", "x86_64-windows", name, "-o", str(image)])
            if proc.returncode == 0:
                proc = execute([str(image)])
        else:
            proc = execute([fid, "run", name, "--target", "x86_64-windows"])
        actual = proc.stdout.replace("\r\n", "\n")
        if proc.returncode != 0 or actual != expected:
            failures += 1
            print(f"FAIL accept {name}: status {proc.returncode}; wanted {expected!r}, got {actual!r}\n{proc.stderr}", file=sys.stderr)
        else:
            print(f"PASS accept {name}" + (" (--nat)" if args.native else " (run)"))

    if failures:
        print(f"CN52 focused gate: {failures} FAILED", file=sys.stderr)
        return 1
    print(f"CN52 focused gate: PASS ({len(REJECTED)} rejected, {len(ACCEPTED)} accepted)")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)

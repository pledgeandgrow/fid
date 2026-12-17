#!/usr/bin/env python3
"""FC85: cached builtin dispatch preserves output and speeds up a hot loop."""
from __future__ import annotations

import argparse
import statistics
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "tests" / "tooling" / "fc85_builtin_loop.fd"
# Verified against the pre-FC85 compiler.
EXPECTED = "46020000\n256\n255\n"
NAMES = [
    "p_vec_new", "p_vec_push", "p_vec_get", "p_vec_set", "p_vec_len",
    "p_vec_is_empty", "p_vec_pop", "p_vec_clear", "p_vec_to_str",
    "p_vec_insert", "p_vec_remove", "p_vec_contains", "p_vec_reverse",
    "p_vec_first", "p_vec_last", "p_vec_extend", "p_vec_truncate",
    "p_vec_sort", "p_vec_clone", "p_vec_capacity",
]


def run(fid: Path) -> tuple[str, float]:
    start = time.perf_counter()
    proc = subprocess.run(
        [str(fid), "run", str(SOURCE)], cwd=ROOT, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=240,
    )
    elapsed = time.perf_counter() - start
    if proc.returncode != 0:
        raise RuntimeError(f"{fid} failed ({proc.returncode}):\n{proc.stdout}\n{proc.stderr}")
    output = proc.stdout.replace("\r\n", "\n")
    if output != EXPECTED:
        raise AssertionError(f"wrong output from {fid}: {output!r}, want {EXPECTED!r}")
    return output, elapsed


def static_checks() -> None:
    text = (ROOT / "compiler" / "interp.fd").read_text(encoding="utf-8")
    start = text.index("fn interp_vec_op_uncached")
    finish = text.index("pub fn Interpreter_call_runtime(", start)
    dispatch = text[start:finish]
    for op, name in enumerate(NAMES, 1):
        assert f'if name == "{name}" {{ return {op}; }}' in dispatch
        assert f"if op == {op} {{" in dispatch
    assert "StrTable_get(&self.vec_op_cache, name, -2)" in dispatch
    assert "StrTable_set(&mut self.vec_op_cache, name, op)" in dispatch
    main_start = text.index("pub fn Interpreter_call_runtime(", finish)
    main_end = text.index("pub fn Interpreter_call_runtime2(", main_start)
    main = text[main_start:main_end]
    assert "return Interpreter_call_vec_runtime(self, vec_op, args);" in main
    for name in NAMES:
        assert f'if name == "{name}"' not in main, f"old hot chain still handles {name}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", type=Path, required=True)
    parser.add_argument("--baseline-fid", type=Path)
    parser.add_argument("--repeat", type=int, default=3)
    args = parser.parse_args()
    static_checks()
    fid = args.fid.resolve()
    _, _ = run(fid)
    if not args.baseline_fid:
        print("fc85 builtin dispatch: output PASS (no baseline timing requested)")
        return 0

    baseline = args.baseline_fid.resolve()
    run(baseline)
    old_times: list[float] = []
    new_times: list[float] = []
    for _ in range(args.repeat):
        _, new_time = run(fid)
        _, old_time = run(baseline)
        new_times.append(new_time)
        old_times.append(old_time)
    old = statistics.median(old_times)
    new = statistics.median(new_times)
    speedup = old / new
    print(f"baseline median: {old:.3f} s; indexed median: {new:.3f} s; speedup: {speedup:.2f}x")
    assert speedup >= 3.0, f"FC85 speedup {speedup:.2f}x is below 3x"
    print("fc85 builtin dispatch: PASS (identical output, at least 3x faster)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

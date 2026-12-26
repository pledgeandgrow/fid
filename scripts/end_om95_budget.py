#!/usr/bin/env python3
"""OM95: enforce the small-program optimization time/memory budget.

Read the results.txt written by tests/tooling/om10-c-modes-bench.sh.  Every
optimized mode is compared with `whole` from the same run.  Compile time and
C-compiler peak memory may grow by at most 20%, unless the same row has a
measured runtime or executable-size win, or a dated explanation (# YYYY-MM-DD:
...).  A wrong, failed, malformed or missing row is a failure.

The large-unit side of OM95 is checked too: scripts/build-units.sh must retain
its explicit -O1/-O0 retry ladder and print the level of each fallback.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODES = ("pruned", "iropt", "size", "all")
DATED = re.compile(r"^(\d{4}-\d{2}-\d{2}):\s+\S")


@dataclass
class Result:
    program: str
    mode: str
    compile_ms: float
    cc_peak_kb: float | None
    run_ms: float
    size_bytes: float
    output: str
    note: str = ""


def number(text: str, optional: bool = False) -> float | None:
    if optional and text == "-":
        return None
    value = float(text)
    if value < 0:
        raise ValueError("negative measurement")
    return value


def parse(path: Path) -> tuple[dict[tuple[str, str], Result], list[str]]:
    rows: dict[tuple[str, str], Result] = {}
    errors: list[str] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return {}, [f"cannot read {path}: {exc}"]
    for lineno, raw in enumerate(lines, 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        text, _, note = raw.partition("#")
        fields = text.split()
        where = f"{path}:{lineno}"
        if len(fields) == 3 and fields[2] in {"FAILED", "WRONG"}:
            errors.append(f"{where}: {fields[0]} {fields[1]} {fields[2]}")
            continue
        if len(fields) != 7:
            errors.append(f"{where}: expected 7 fields, got {len(fields)}")
            continue
        try:
            row = Result(fields[0], fields[1], number(fields[2]),
                         number(fields[3], optional=True), number(fields[4]),
                         number(fields[5]), fields[6], note.strip())
        except ValueError as exc:
            errors.append(f"{where}: invalid measurement: {exc}")
            continue
        key = (row.program, row.mode)
        if key in rows:
            errors.append(f"{where}: duplicate {row.program} {row.mode}")
            continue
        if row.output not in {"same", "ok"}:
            errors.append(f"{where}: {row.program} {row.mode} output is {row.output}")
        rows[key] = row
    return rows, errors


def dated(note: str) -> bool:
    match = DATED.match(note)
    if not match:
        return False
    try:
        dt.date.fromisoformat(match.group(1))
    except ValueError:
        return False
    return True


def evaluate(rows: dict[tuple[str, str], Result], limit_pct: float = 20.0,
             modes: tuple[str, ...] = MODES) -> list[str]:
    failures: list[str] = []
    programs = sorted({program for program, _ in rows})
    if not programs:
        return ["no benchmark results"]
    for program in programs:
        whole = rows.get((program, "whole"))
        if whole is None:
            failures.append(f"{program}: missing whole baseline row")
            continue
        for mode in modes:
            row = rows.get((program, mode))
            if row is None:
                failures.append(f"{program}: missing {mode} row")
                continue
            runtime_win = whole.run_ms > 0 and row.run_ms < whole.run_ms
            size_win = whole.size_bytes > 0 and row.size_bytes < whole.size_bytes
            justified = runtime_win or size_win or dated(row.note)
            metrics = [("compile ms", whole.compile_ms, row.compile_ms)]
            if whole.cc_peak_kb is not None or row.cc_peak_kb is not None:
                if whole.cc_peak_kb is None or row.cc_peak_kb is None:
                    failures.append(f"{program} {mode}: C-compiler peak memory missing on one side")
                else:
                    metrics.append(("cc peak KB", whole.cc_peak_kb, row.cc_peak_kb))
            for label, base, current in metrics:
                change = (current - base) * 100.0 / base if base > 0 else (0.0 if current == 0 else float("inf"))
                if change > limit_pct and not justified:
                    failures.append(
                        f"{program} {mode}: {label} {base:g} -> {current:g} "
                        f"(+{change:.1f}%, over {limit_pct:g}%) without a measured runtime/size win "
                        "or a dated explanation")
    return failures


def fallback_errors(root: Path = ROOT) -> list[str]:
    path = root / "scripts" / "build-units.sh"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"cannot read {path}: {exc}"]
    required = {
        "explicit -O1/-O0 ladder": "retry_opts=(-O1 -O0)",
        "fallback diagnostic": 'retrying at $opt (the giant-unit memory wall)',
        "final fallback summary": "below it: unit",
    }
    return [f"large-unit fallback lost {label}" for label, token in required.items() if token not in text]


def report(rows: dict[tuple[str, str], Result], failures: list[str]) -> str:
    lines = ["# OM95 small-build budget", "", "| Program | Mode | Compile ms | CC peak KB | Run ms | Bytes | Note |",
             "|---|---|---:|---:|---:|---:|---|"]
    for key in sorted(rows):
        r = rows[key]
        lines.append(f"| {r.program} | {r.mode} | {r.compile_ms:g} | "
                     f"{r.cc_peak_kb if r.cc_peak_kb is not None else '-'} | {r.run_ms:g} | "
                     f"{r.size_bytes:g} | {r.note or '-'} |")
    lines += ["", f"Budget verdict: **{len(failures)} failure(s)**.", ""]
    lines += [f"- {failure}" for failure in failures]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("results", type=Path)
    ap.add_argument("--limit-pct", type=float, default=20.0)
    ap.add_argument("--report", type=Path)
    args = ap.parse_args()
    rows, errors = parse(args.results)
    failures = errors + evaluate(rows, args.limit_pct) + fallback_errors()
    text = report(rows, failures)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(text, encoding="utf-8", newline="\n")
    for line in text.splitlines():
        if line.startswith("|") or line.startswith("Budget verdict"):
            print(line)
    for failure in failures:
        print("FAIL " + failure)
    if not failures:
        print(f"end-om95-budget: ok ({len(rows)} rows, {args.limit_pct:g}% limit, large-unit fallback explicit)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

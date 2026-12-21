#!/usr/bin/env python3
"""Stdlib lint ratchet: `fid lint --perf` over every stdlib module (AGENTS.md).

Counts the warning classes `fid lint --perf` reports (quadratic string
building, unused code/parameters/imports, everything else) and compares them
with scripts/stdlib-lint-baseline.txt. Fails when any class count RISES: the
baseline only moves down (migrations) or is refreshed deliberately with
--update after a change that removes warnings. This is the gate that keeps
the quadratic-builder migration (CP9) from regressing while the stdlib's
~1000 remaining sites are worked off module by module.

    python3 scripts/stdlib-lint-gate.py            # check against baseline
    python3 scripts/stdlib-lint-gate.py --update   # rewrite the baseline
    FID=release/fid.exe JOBS=4 python3 scripts/stdlib-lint-gate.py

Exit status: 0 when no class rose, 1 otherwise.
"""
import argparse
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
BASELINE = os.path.join(ROOT, "scripts", "stdlib-lint-baseline.txt")


def find_fid():
    env = os.environ.get("FID")
    if env and env != "none":
        return env
    for cand in ("release/fid.exe", "release/fid",
                 "build/selfhost/fid.exe", "build/selfhost/fid"):
        p = os.path.join(ROOT, cand)
        if os.path.exists(p):
            return p
    return None


FID = find_fid()

CLASSES = (("quadratic", "quadratic"), ("unused", "unused"), ("total", None))


def lint_one(name):
    path = os.path.join("stdlib", name)
    try:
        r = subprocess.run([FID, "lint", path, "--perf"],
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace", cwd=ROOT)
        out = (r.stdout or "") + (r.stderr or "")
    except OSError as e:
        return name, {"quadratic": 0, "unused": 0, "total": 0}, f"run failed: {e}"
    quad = len(re.findall(r"^.*quadratic.*$", out, re.M))
    unused = len(re.findall(r"unused (function|parameter|import|code)", out))
    m = re.search(r"^(\d+) lint warning", out, re.M)
    total = int(m.group(1)) if m else (quad + unused)
    detail = [ln.strip() for ln in out.splitlines()
              if ln.startswith("warning:") or ln.startswith("error:")]
    return name, {"quadratic": quad, "unused": unused, "total": total}, detail


def read_baseline():
    base = {}
    if not os.path.exists(BASELINE):
        return None
    for ln in open(BASELINE, encoding="utf-8"):
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        k, _, v = ln.partition(" ")
        base[k] = int(v)
    return base


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--update", action="store_true",
                    help="rewrite the baseline with the current counts")
    ap.add_argument("--jobs", type=int, default=int(os.environ.get("JOBS", "4")))
    args = ap.parse_args()

    if not os.path.exists(FID):
        print(f"stdlib-lint-gate: no compiler at {FID} (set FID=)")
        return 2
    modules = sorted(f for f in os.listdir(os.path.join(ROOT, "stdlib"))
                     if f.endswith(".fd"))
    counts = {"quadratic": 0, "unused": 0, "total": 0}
    per_module = {}
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as ex:
        for name, c, detail in ex.map(lint_one, modules):
            per_module[name] = (c, detail)
            for k in counts:
                counts[k] += c[k]
    print(f"stdlib-lint-gate: {len(modules)} modules, "
          f"quadratic={counts['quadratic']} unused={counts['unused']} "
          f"total={counts['total']}")

    if args.update:
        lines = ["# Stdlib `fid lint --perf` baseline (scripts/stdlib-lint-gate.py).",
                 "# Ratchet: the gate fails when any count rises; refresh with --update",
                 "# only after a change that removes warnings (or an accepted increase,",
                 "# reviewed in the pull request).",
                 f"quadratic {counts['quadratic']}",
                 f"unused {counts['unused']}",
                 f"total {counts['total']}", ""]
        with open(BASELINE, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(lines))
        print(f"baseline written: {BASELINE}")
        return 0

    base = read_baseline()
    if base is None:
        print("stdlib-lint-gate: no baseline file; run with --update to create it")
        return 1
    bad = 0
    for k, _ in CLASSES:
        if counts[k] > base.get(k, 0):
            print(f"error: {k} rose: baseline {base.get(k, 0)}, now {counts[k]}")
            bad += 1
    if bad:
        # point at the modules that carry the class
        for name in sorted(per_module):
            c, detail = per_module[name]
            if c["total"]:
                sample = "; ".join(d[:80] for d in detail[:2])
                print(f"  {name}: quad={c['quadratic']} unused={c['unused']} {sample}")
    else:
        print("stdlib-lint-gate: OK (no class rose; counts may be below baseline "
              "- run --update to bank the reduction)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
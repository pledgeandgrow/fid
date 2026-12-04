#!/usr/bin/env python3
"""bench/compare.py -- compare two bench/run.sh result files (CN21, BM9).

    python3 bench/compare.py BASE.json HEAD.json [options]

For every (benchmark, language) cell both files timed, the head's median is
compared with the base's. A cell fails when it is slower by more than

    LIMIT + max(base spread, head spread)        (percent of the base median)

so a slowdown inside the measured noise of either run is not reported as
one, and a quiet run (spreads of 1-2%) is held to about the 5% LIMIT.
Spread is run.sh's (slowest - fastest) / median of the runs.

Also a failure: a cell that printed the right number in the base and is
WRONG or over the time limit in the head. Cells only one file has (a
program the base compiler could not build, a toolchain missing on one
machine) are listed and do not fail.

Options:
  --limit PCT        the allowed slowdown beyond the spread (default 5)
  --langs L,L        the languages to gate (default: fides,fides-c, the
                     compiler under test; the rivals' toolchains are the
                     same in both runs); "all" for every column
  --min-ms MS        cells whose base median is under MS milliseconds are
                     reported but never fail (default 20: start-up noise)
  --require-quiet    fail when either file says its machine was busy
                     (run.sh QUIET sampling), instead of warning
  --json OUT         also write the comparison as JSON

Exit status: 0 no slowdown, 1 a slowdown or a regression, 2 bad input.
"""

import argparse
import json
import sys


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        print(f"compare.py: cannot read {path}: {e}", file=sys.stderr)
        sys.exit(2)
    if not str(data.get("schema", "")).startswith("fides-bench-results/"):
        print(f"compare.py: {path} is not a bench/run.sh result file", file=sys.stderr)
        sys.exit(2)
    return data


def cells(data):
    out = {}
    for r in data.get("results", []):
        out[(r["bench"], r["lang"])] = r
    return out


def describe(data):
    fid = data.get("fid") or {}
    commit = (data.get("commit") or "unknown")[:10]
    if data.get("dirty"):
        commit += "+changes"
    sha = (fid.get("sha256") or "")[:12] or "-"
    ver = fid.get("version") or "-"
    q = (data.get("quiet") or {}).get("quiet")
    quiet = {True: "quiet", False: "BUSY", None: "not sampled"}[q]
    return f"{data.get('suite', '?')} {commit}, fid {sha} ({ver}), {data.get('runs', '?')} runs, machine {quiet}"


def compare(base, head, limit, langs, min_ms):
    """Return (rows, failures); a row is a dict per cell."""
    b, h = cells(base), cells(head)
    rows, failures = [], 0
    for key in sorted(set(b) | set(h)):
        bench, lang = key
        if langs is not None and lang not in langs:
            continue
        rb, rh = b.get(key), h.get(key)
        row = {"bench": bench, "lang": lang, "verdict": "", "change_pct": None,
               "allowed_pct": None, "base_s": None, "head_s": None}
        sb = rb["status"] if rb else "absent"
        sh = rh["status"] if rh else "absent"
        if sb == "ok" and sh == "ok":
            mb, mh = rb["median_ns"], rh["median_ns"]
            row["base_s"], row["head_s"] = mb / 1e9, mh / 1e9
            if mb <= 0:
                row["verdict"] = "no base time"
            else:
                change = (mh - mb) * 100.0 / mb
                allowed = limit + max(float(rb.get("spread_pct", 0)), float(rh.get("spread_pct", 0)))
                row["change_pct"], row["allowed_pct"] = change, allowed
                if change > allowed:
                    if mb / 1e6 < min_ms:
                        row["verdict"] = f"slower, under {min_ms:g} ms: not gated"
                    else:
                        row["verdict"] = "SLOWER"
                        failures += 1
                elif change < -allowed:
                    row["verdict"] = "faster"
                else:
                    row["verdict"] = "same"
        elif sb == "ok" and sh in ("wrong", "timeout"):
            row["verdict"] = f"REGRESSION: {sh} in head"
            failures += 1
        elif sb == "ok" and sh in ("missing", "absent"):
            row["verdict"] = "not in head (not built or not run)"
        elif sh == "ok":
            row["verdict"] = f"new (base: {sb})"
        else:
            row["verdict"] = f"base {sb}, head {sh}"
        rows.append(row)
    return rows, failures


def fmt(x, spec):
    return "-" if x is None else format(x, spec)


def main():
    ap = argparse.ArgumentParser(description="Compare two bench/run.sh result files (BM9).")
    ap.add_argument("base")
    ap.add_argument("head")
    ap.add_argument("--limit", type=float, default=5.0)
    ap.add_argument("--langs", default="fides,fides-c")
    ap.add_argument("--min-ms", type=float, default=20.0)
    ap.add_argument("--require-quiet", action="store_true")
    ap.add_argument("--json", dest="json_out")
    a = ap.parse_args()

    base, head = load(a.base), load(a.head)
    langs = None if a.langs == "all" else set(x for x in a.langs.split(",") if x)
    if base.get("suite") != head.get("suite"):
        print(f"compare.py: note: different suites ({base.get('suite')} / {head.get('suite')})")

    print(f"base: {describe(base)}")
    print(f"head: {describe(head)}")
    rows, failures = compare(base, head, a.limit, langs, a.min_ms)

    print()
    print("| Benchmark | Language | Base s | Head s | Change | Allowed | Verdict |")
    print("|---|---|---|---|---|---|---|")
    for r in rows:
        change = "-" if r["change_pct"] is None else f"{r['change_pct']:+.1f}%"
        allowed = "-" if r["allowed_pct"] is None else f"{r['allowed_pct']:.1f}%"
        print(f"| {r['bench']} | {r['lang']} | {fmt(r['base_s'], '.3f')} | {fmt(r['head_s'], '.3f')} "
              f"| {change} | {allowed} | {r['verdict']} |")
    print()

    busy = [name for name, d in (("base", base), ("head", head))
            if (d.get("quiet") or {}).get("quiet") is False]
    if busy:
        msg = f"the {' and '.join(busy)} run{'s were' if len(busy) > 1 else ' was'} on a busy machine"
        if a.require_quiet:
            print(f"FAIL: {msg} (--require-quiet)")
            failures += 1
        else:
            print(f"warning: {msg}: the spreads above say how much to trust it")

    if a.json_out:
        with open(a.json_out, "w", encoding="utf-8") as f:
            json.dump({"base": describe(base), "head": describe(head), "limit_pct": a.limit,
                       "failures": failures, "cells": rows}, f, indent=2)
            f.write("\n")

    gated = sum(1 for r in rows if r["change_pct"] is not None)
    if failures:
        print(f"FAIL: {failures} failure(s) in {gated} compared cell(s) "
              f"(slower than {a.limit:g}% beyond the spread, or a regression)")
        return 1
    print(f"OK: {gated} compared cell(s), none slower than {a.limit:g}% beyond the spread")
    return 0


if __name__ == "__main__":
    sys.exit(main())

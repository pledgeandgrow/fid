#!/usr/bin/env python3
"""CN85 (cons-roadmap): the numbers the documents quote, printed from one
place so docs stop repeating hand-typed counts.

    python3 scripts/counts.py

Prints: stdlib modules, compiler modules and lines, suite test files,
bootstrap test files, roadmap goal counts (done/partial/open) per file.
"""
import glob
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def count_lines(pattern):
    n = 0
    for f in glob.glob(os.path.join(ROOT, pattern)):
        with open(f, encoding="cp1252", errors="replace") as fh:
            n += sum(1 for _ in fh)
    return n


def roadmap(path):
    try:
        text = open(os.path.join(ROOT, path), encoding="cp1252",
                    errors="replace").read()
    except OSError:
        return None
    done = len(re.findall(r"^- \[x\]", text, re.M))
    part = len(re.findall(r"^- \[~\]", text, re.M))
    open_ = len(re.findall(r"^- \[ \]", text, re.M))
    return done, part, open_


stdlib = len(glob.glob(os.path.join(ROOT, "stdlib", "*.fd")))
compiler = len(glob.glob(os.path.join(ROOT, "compiler", "*.fd")))
tests = len(glob.glob(os.path.join(ROOT, "tests", "**", "*.fd"), recursive=True))
bootstrap = len(glob.glob(os.path.join(ROOT, "tests", "bootstrap", "*.fd")))

print(f"stdlib modules:      {stdlib}")
print(f"compiler modules:    {compiler}")
print(f"compiler lines:      {count_lines('compiler/*.fd'):,}")
print(f"stdlib lines:        {count_lines('stdlib/*.fd'):,}")
print(f"test files (all):    {tests}")
print(f"bootstrap tests:     {bootstrap}")
print()
for f in sorted(glob.glob(os.path.join(ROOT, "docs", "roadmap", "*.md"))):
    r = roadmap(f)
    if r:
        print(f"{os.path.basename(f):<28} done {r[0]:>4}  partial {r[1]:>3}  open {r[2]:>3}")

#!/usr/bin/env python3
"""Compare the line counts docs/file-analysis pages state with the files.

For each docs/archive/file-analysis/<name>.md (PROGRESS.md excepted) the file it
describes is the path on its `**Path:**` line, else compiler/<name>.fd. The
count the page states is the first number after `**LOC:**`; a page with no
such line is read for the first `N lines` / `N,NNN lines` in its first 40
lines (marked "prose"). The file's count is `wc -l`'s: newline characters.

Prints one line per page whose stated count differs from the file, or
whose count or file cannot be found, then a summary. Exit status 1 when any
page mismatches (with --strict also when a count is missing), else 0.

Usage: python3 scripts/docs/file-analysis-counts-check.py [--all] [--strict]
  --all     print matching pages too
  --strict  a page with no stated count fails the run as well

Compiler roadmap FC150.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PAGES = os.path.join(ROOT, "docs", "file-analysis")

LOC_RE = re.compile(r"\*\*LOC:\*\*\s*([0-9][0-9,]*)")
PATH_RE = re.compile(r"\*\*Path:\*\*\s*`([^`]+)`")
PROSE_RE = re.compile(r"\b([0-9][0-9,]*)\s+lines\b")


def wc_l(path):
    with open(path, "rb") as f:
        return f.read().count(b"\n")


def stated(text):
    m = LOC_RE.search(text)
    if m:
        return int(m.group(1).replace(",", "")), "LOC"
    for line in text.splitlines()[:40]:
        m = PROSE_RE.search(line)
        if m:
            return int(m.group(1).replace(",", "")), "prose"
    return None, None


def main():
    show_all = "--all" in sys.argv[1:]
    strict = "--strict" in sys.argv[1:]
    bad = 0
    missing = 0
    ok = 0
    for page in sorted(os.listdir(PAGES)):
        if not page.endswith(".md") or page == "PROGRESS.md":
            continue
        name = page[:-3]
        with open(os.path.join(PAGES, page), encoding="utf-8") as f:
            text = f.read()
        m = PATH_RE.search(text)
        rel = m.group(1) if m else "compiler/" + name + ".fd"
        src = os.path.join(ROOT, rel)
        if not os.path.isfile(src):
            print(f"NOFILE   {page}: {rel} does not exist")
            bad += 1
            continue
        actual = wc_l(src)
        count, how = stated(text)
        if count is None:
            print(f"NOCOUNT  {page}: states no line count ({rel}: {actual})")
            missing += 1
            continue
        if count != actual:
            print(f"DIFFERS  {page}: states {count:,} ({how}), {rel} has {actual:,}")
            bad += 1
        else:
            ok += 1
            if show_all:
                print(f"ok       {page}: {actual:,} ({how})")
    print(f"{ok} match, {bad} differ or have no file, {missing} state no count")
    if bad > 0 or (strict and missing > 0):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Move finished goals out of the live roadmap files.

Every top-level `- [x]` entry of docs/roadmap/<file>.md (with its indented
lines and nested items) moves, unchanged and with its ID, to the end of
docs/roadmap/done/<file>.md, under the heading it had (written once per
run). The live file keeps everything else; a heading left with nothing under
it is dropped. roadmap.md (the index) is never touched.

    python3 scripts/roadmap-archive.py          # move and report
    python3 scripts/roadmap-archive.py --dry    # report only

First run: Dec 4 2026 (all files). scripts/roadmap-check.py warns when a
live file holds a finished goal.
"""
import argparse
import datetime
import os
import re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "roadmap")
DONE = os.path.join(ROOT, "done")
SKIP = {"roadmap.md"}
ITEM = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s")
FINISHED = re.compile(r"^- \[x\]")
HEAD = re.compile(r"^(#{1,6})\s")


def read(path):
    raw = open(path, encoding="utf-8", errors="surrogateescape", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    return nl, raw.split(nl)


def write(path, nl, lines):
    with open(path, "w", encoding="utf-8", errors="surrogateescape", newline="") as fh:
        fh.write(nl.join(lines).rstrip() + nl)


def finished_blocks(lines):
    """(first, last, heading index or None) of each top-level finished entry."""
    blocks = []
    heading = None
    open_items = []
    fence = False
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.strip().startswith("```"):
            fence = not fence
            i += 1
            continue
        if fence:
            i += 1
            continue
        if HEAD.match(ln):
            heading = i
            open_items = []
            i += 1
            continue
        if not ln.strip():
            i += 1
            continue
        ind = len(ln) - len(ln.lstrip())
        while open_items and open_items[-1] >= ind:
            open_items.pop()
        nested = bool(open_items)
        if ITEM.match(ln):
            open_items.append(ind)
        if FINISHED.match(ln) and not nested:
            last = i
            j = i + 1
            while j < len(lines):
                l2 = lines[j]
                if not l2.strip():
                    j += 1
                    continue
                if HEAD.match(l2) or len(l2) - len(l2.lstrip()) == 0:
                    break
                last = j
                j += 1
            blocks.append((i, last, heading))
            open_items = []
            i = last + 1
            continue
        i += 1
    return blocks


def drop_empty_sections(lines):
    changed = True
    while changed:
        changed = False
        for t in range(len(lines) - 1, 0, -1):
            hm = HEAD.match(lines[t])
            if not hm:
                continue
            lvl = len(hm.group(1))
            u = t + 1
            empty = True
            while u < len(lines):
                h2 = HEAD.match(lines[u])
                if h2:
                    if len(h2.group(1)) > lvl:
                        empty = False
                    break
                if lines[u].strip() and lines[u].strip() != "---":
                    empty = False
                    break
                u += 1
            if empty:
                del lines[t:u]
                changed = True
                break
    tidy = []
    for ln in lines:
        if not ln.strip() and tidy and not tidy[-1].strip():
            continue
        tidy.append(ln)
    return tidy


def main():
    parser = argparse.ArgumentParser(
        description="Move checked roadmap goals to their done files; no arguments performs the move.")
    parser.add_argument("--dry", action="store_true", help="report finished goals without changing files")
    args = parser.parse_args()
    dry = args.dry
    today = datetime.date.today().strftime("%b %d %Y").replace(" 0", " ")
    os.makedirs(DONE, exist_ok=True)
    total = 0
    for fn in sorted(os.listdir(ROOT)):
        if not fn.endswith(".md") or fn in SKIP:
            continue
        path = os.path.join(ROOT, fn)
        nl, lines = read(path)
        blocks = finished_blocks(lines)
        if not blocks:
            continue
        total += len(blocks)
        print("%-28s %3d finished goal(s)" % (fn, len(blocks)))
        if dry:
            continue
        dpath = os.path.join(DONE, fn)
        if os.path.exists(dpath):
            _, out = read(dpath)
            while out and not out[-1].strip():
                out.pop()
        else:
            title = lines[0] if lines and lines[0].startswith("#") else "# " + fn
            out = [title.rstrip() + " — finished goals", "",
                   "> Finished (`[x]`) entries of [../%s](../%s), unchanged, with their IDs." % (fn, fn)]
        out += ["", "<!-- archived %s by scripts/roadmap-archive.py -->" % today]
        shown = None
        for a, b, h in blocks:
            if h is not None and h != shown:
                out += ["", lines[h], ""]
                shown = h
            out += lines[a:b + 1]
        write(dpath, nl, out)
        moved = set()
        for a, b, _ in blocks:
            moved.update(range(a, b + 1))
        keep = drop_empty_sections([ln for k, ln in enumerate(lines) if k not in moved])
        write(path, nl, keep)
    print("%d finished goal(s) %s" % (total, "found" if dry else "moved to docs/roadmap/done/"))


if __name__ == "__main__":
    main()

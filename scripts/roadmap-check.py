#!/usr/bin/env python3
"""Check that the roadmap files stay organised (docs/roadmap/roadmap.md).

Fails when:
  1. a closed file (CLOSED below) holds an open or partly done goal: new
     goals go to their subject file;
  2. two goal entries share an ID (a prefix of two or more letters; the old
     one-letter IDs A/B/C/N of inc and release clash by history, and the old
     roadmap in done/roadmap.md is left as it is);
  3. a `[>]` line of a live file points to a file that does not exist, or
     to a goal ID that file (or its done/ file) does not hold. The six
     roadmaps merged into closed.md on Dec 29 2026 resolve through it and
     their done/ archive (MERGED below);
  4. the index's "next free ID" for a prefix is not one above the highest ID
     of that prefix in any roadmap file, live or done.
Warns (fails with --strict) when a live file holds a finished `[x]` goal:
scripts/roadmap-archive.py moves those to done/.

    python3 scripts/roadmap-check.py [--strict]
"""
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "roadmap")
INDEX = "roadmap.md"
CLOSED = {"closed.md"}
# Merged into closed.md on Dec 29 2026. A pointer that still names one of
# them resolves through closed.md and that file's done/ archive.
MERGED = {"competitive-roadmap.md", "complaint-roadmap.md", "inc-roadmap.md",
          "release-roadmap.md", "bugs-roadmap.md", "cons-roadmap.md"}
ENTRY = re.compile(r"^- \[([ x~>])\]\s*(?:\*\*)?([A-Z][A-Z]*\d+)\b")
POINTER_TARGET = re.compile(r"(?:merged into|moved to)\s+(?:([A-Z][A-Z]*\d+)\s+\()?([a-z0-9-]+\.md)")


def lines_of(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read().split("\n")


def main():
    strict = "--strict" in sys.argv
    errors, warnings = [], []
    live = sorted(f for f in os.listdir(ROOT) if f.endswith(".md") and f != INDEX)
    done_dir = os.path.join(ROOT, "done")
    done = sorted(f for f in os.listdir(done_dir) if f.endswith(".md")) if os.path.isdir(done_dir) else []

    ids = {}          # file (live or done/<f>) -> set of IDs of its entries
    goals = {}        # ID -> [where], goal entries only (not pointers)
    highest = {}      # prefix -> highest number
    for rel in live + ["done/" + f for f in done]:
        path = os.path.join(ROOT, rel)
        ids[rel] = set()
        for n, ln in enumerate(lines_of(path), 1):
            m = ENTRY.match(ln)
            if not m:
                continue
            status, gid = m.group(1), m.group(2)
            ids[rel].add(gid)
            if rel == "done/roadmap.md":
                continue
            prefix = re.match(r"[A-Z]+", gid).group(0)
            highest[prefix] = max(highest.get(prefix, 0), int(gid[len(prefix):]))
            if status != ">" and len(prefix) >= 2:
                goals.setdefault(gid, []).append("%s:%d" % (rel, n))
            if rel in live and status in " ~" and rel in CLOSED:
                errors.append("%s:%d: %s is a goal in a closed file; move it to its subject file (roadmap.md)" % (rel, n, gid))
            if rel in live and status == "x":
                warnings.append("%s:%d: %s is finished; run scripts/roadmap-archive.py" % (rel, n, gid))
            if rel in live and status == ">":
                t = POINTER_TARGET.search(ln)
                if not t:
                    continue
                target_id, target_file = t.group(1) or gid, t.group(2)
                if target_file in MERGED:
                    have = set()
                    for cand in ("closed.md", "done/" + target_file):
                        if os.path.exists(os.path.join(ROOT, cand)):
                            if cand not in ids:
                                ids[cand] = {ENTRY.match(x).group(2) for x in lines_of(os.path.join(ROOT, cand)) if ENTRY.match(x)}
                            have |= ids[cand]
                    if target_id not in have:
                        errors.append("%s:%d: %s points to %s in %s, which holds no such goal" % (rel, n, gid, target_id, target_file))
                    continue
                if not os.path.exists(os.path.join(ROOT, target_file)):
                    errors.append("%s:%d: %s points to %s, which does not exist" % (rel, n, gid, target_file))
                    continue
                have = set()
                for cand in (target_file, "done/" + target_file):
                    if os.path.exists(os.path.join(ROOT, cand)):
                        if cand not in ids:
                            ids[cand] = {ENTRY.match(x).group(2) for x in lines_of(os.path.join(ROOT, cand)) if ENTRY.match(x)}
                        have |= ids[cand]
                if target_id not in have:
                    errors.append("%s:%d: %s points to %s in %s, which holds no such goal" % (rel, n, gid, target_id, target_file))

    for gid, where in sorted(goals.items()):
        if len(where) > 1:
            errors.append("%s is used by more than one goal: %s" % (gid, ", ".join(where)))

    # the index's next free IDs: the subject table's third column
    for n, ln in enumerate(lines_of(os.path.join(ROOT, INDEX)), 1):
        cells = [c.strip() for c in ln.split("|")]
        if len(cells) < 5 or not cells[2].startswith("["):
            continue
        for prefix, num in re.findall(r"\b([A-Z]{2,})(\d+)\b", cells[3]):
            want = highest.get(prefix, 0) + 1
            if int(num) != want:
                errors.append("roadmap.md:%d: next free %s is %s%d, the index says %s%s" % (n, prefix, prefix, want, prefix, num))

    for w in warnings:
        print("warning: " + w)
    for e in errors:
        print("error: " + e)
    bad = errors or (strict and warnings)
    print("roadmap-check: %d live files, %d done files, %d error(s), %d warning(s)"
          % (len(live), len(done), len(errors), len(warnings)))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

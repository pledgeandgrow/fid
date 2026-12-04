#!/usr/bin/env python3
"""feature-tables.py -- the comparison tables of positioning.md, from one source.

The source is docs/reference/features.json:

  features  id -> {label, status, fides, evidence}
            status is yes | partial | no; `fides` is the Fides cell's text
            (the script adds the mark); `evidence` lists what makes the cell
            true (see EVIDENCE below).
  tables    [{id, columns, rows: [{feature, label?, others}]}]
            `columns` are the competitors' headers, `others` their cells,
            kept as written. The Fides column is always the last one.

Each table is written into docs/reference/positioning.md between

  <!-- feature-table: ID -->
  ...
  <!-- /feature-table: ID -->

so a fact about Fides (say, the package manager) is written once and every
table that has the row says the same.

EVIDENCE entries:
  tests/..., scripts/tl/...   a test or check (file or directory) that must exist
  any other path              a repository file or directory that must exist
  cmd:NAME                    `fid NAME` is dispatched in compiler/main.fd
  ark:NAME                    `ark NAME` is dispatched in compiler/ark.fd
  stdlib:NAME                 stdlib/NAME.fd exists
  builtin:NAME                a runtime builtin compiler/typechecker.fd knows
  lsp:METHOD                  compiler/lsp.fd handles the LSP method

Usage:
  python scripts/feature-tables.py            rewrite the tables in positioning.md
  python scripts/feature-tables.py --check    exit 1 when a table differs from
                                              what features.json generates, a
                                              yes/partial Fides cell names no
                                              test, or an evidence entry does
                                              not resolve
  python scripts/feature-tables.py --report   also list the tables with a Fides
                                              column outside the markers (not
                                              generated, not checked)
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "docs", "reference", "features.json")
TARGET = os.path.join(ROOT, "docs", "reference", "positioning.md")

MARK = {"yes": "✅", "partial": "⚠️", "no": "❌"}
TEST_PREFIXES = ("tests/", "scripts/tl/")
BEGIN_RE = re.compile(r"^<!-- feature-table: ([a-z0-9-]+) -->$")
END_FMT = "<!-- /feature-table: %s -->"


def ft_read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


_cache = {}


def ft_source_text(rel):
    """The text of a compiler source file, read once."""
    if rel not in _cache:
        p = os.path.join(ROOT, rel)
        _cache[rel] = ft_read(p) if os.path.exists(p) else ""
    return _cache[rel]


def ft_evidence_ok(ev):
    """Whether one evidence entry resolves against the tree, and why not."""
    if ev.startswith("cmd:"):
        name = ev[4:]
        if ('command == "%s"' % name) in ft_source_text("compiler/main.fd"):
            return True, ""
        return False, "no `fid %s` in compiler/main.fd's dispatch" % name
    if ev.startswith("ark:"):
        name = ev[4:]
        if ('command == "%s"' % name) in ft_source_text("compiler/ark.fd"):
            return True, ""
        return False, "no `ark %s` in compiler/ark.fd" % name
    if ev.startswith("stdlib:"):
        name = ev[7:]
        if os.path.isfile(os.path.join(ROOT, "stdlib", name + ".fd")):
            return True, ""
        return False, "stdlib/%s.fd does not exist" % name
    if ev.startswith("builtin:"):
        name = ev[8:]
        if name and name in ft_source_text("compiler/typechecker.fd"):
            return True, ""
        return False, "compiler/typechecker.fd does not know %s" % name
    if ev.startswith("lsp:"):
        name = ev[4:]
        if ('"%s"' % name) in ft_source_text("compiler/lsp.fd"):
            return True, ""
        return False, "compiler/lsp.fd does not handle %s" % name
    if os.path.exists(os.path.join(ROOT, ev)):
        return True, ""
    return False, "%s does not exist" % ev


def ft_is_test(ev):
    return ev.startswith(TEST_PREFIXES)


def ft_cell(text):
    """A table cell: `|` escaped unless it already is."""
    return re.sub(r"(?<!\\)\|", r"\\|", text)


def ft_fides_cell(feat):
    status = feat["status"]
    text = feat["fides"]
    return MARK[status] + " " + ft_cell(text) if text else MARK[status]


def ft_table_lines(table, features):
    """The markdown lines of one table (markers not included)."""
    cols = table["columns"] + ["Fides"]
    lines = ["| Feature | " + " | ".join(cols) + " |",
             "|" + "|".join("---" for _ in range(len(cols) + 1)) + "|"]
    for row in table["rows"]:
        feat = features[row["feature"]]
        label = row.get("label", feat["label"])
        cells = [label] + row["others"] + [ft_fides_cell(feat)]
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def ft_validate(data):
    """Errors in features.json: unknown ids, wrong widths, missing tests,
    evidence that does not resolve. Also the unused features (warnings)."""
    errors = []
    warnings = []
    features = data["features"]
    used = set()
    for table in data["tables"]:
        width = len(table["columns"])
        for row in table["rows"]:
            fid = row["feature"]
            if fid not in features:
                errors.append("table %s: unknown feature %s" % (table["id"], fid))
                continue
            used.add(fid)
            if len(row["others"]) != width:
                errors.append("table %s, row %s: %d competitor cells, %d columns"
                              % (table["id"], fid, len(row["others"]), width))
    for fid, feat in sorted(features.items()):
        status = feat.get("status")
        if status not in MARK:
            errors.append("feature %s: status %r is not yes/partial/no" % (fid, status))
            continue
        evidence = feat.get("evidence", [])
        for ev in evidence:
            ok, why = ft_evidence_ok(ev)
            if not ok:
                errors.append("feature %s (%s): evidence %s: %s"
                              % (fid, MARK[status], ev, why))
        if status in ("yes", "partial") and not any(ft_is_test(e) for e in evidence):
            errors.append("feature %s claims %s %r but names no test (tests/... or scripts/tl/...)"
                          % (fid, MARK[status], feat["fides"]))
        if fid not in used:
            warnings.append("feature %s is in no table" % fid)
    return errors, warnings


def ft_render(text, data):
    """positioning.md with every marked table regenerated; also the ids of
    tables with no markers and markers with no table."""
    features = data["features"]
    tables = {t["id"]: t for t in data["tables"]}
    lines = text.split("\n")
    out = []
    seen = set()
    problems = []
    i = 0
    while i < len(lines):
        m = BEGIN_RE.match(lines[i].strip())
        if not m:
            out.append(lines[i])
            i += 1
            continue
        tid = m.group(1)
        end = END_FMT % tid
        j = i + 1
        while j < len(lines) and lines[j].strip() != end:
            j += 1
        if j == len(lines):
            problems.append("marker %s has no end marker" % tid)
            out.append(lines[i])
            i += 1
            continue
        out.append(lines[i])
        if tid in tables:
            out.extend(ft_table_lines(tables[tid], features))
            seen.add(tid)
        else:
            problems.append("marker %s names no table in features.json" % tid)
            out.extend(lines[i + 1:j])
        out.append(lines[j])
        i = j + 1
    for tid in tables:
        if tid not in seen:
            problems.append("table %s has no markers in positioning.md" % tid)
    return "\n".join(out), problems


def ft_unmarked_tables(text):
    """Header lines of tables with a Fides column outside the markers."""
    found = []
    inside = False
    for n, line in enumerate(text.split("\n"), 1):
        s = line.strip()
        if BEGIN_RE.match(s):
            inside = True
        elif s.startswith("<!-- /feature-table:"):
            inside = False
        elif not inside and s.startswith("| Feature") and "| Fides" in s:
            found.append(n)
    return found


def main(argv):
    check = "--check" in argv
    report = "--report" in argv
    data = json.loads(ft_read(SOURCE))
    text = ft_read(TARGET)
    errors, warnings = ft_validate(data)
    new_text, problems = ft_render(text, data)
    errors.extend(problems)
    for w in warnings:
        print("warning: " + w)
    if report:
        rest = ft_unmarked_tables(text)
        print("%d table(s) with a Fides column are not generated (positioning.md lines %s)"
              % (len(rest), ", ".join(str(n) for n in rest)))
    if check:
        if new_text != text:
            old_lines = text.split("\n")
            new_lines = new_text.split("\n")
            for n, (a, b) in enumerate(zip(old_lines, new_lines), 1):
                if a != b:
                    errors.append("positioning.md line %d differs from features.json:\n"
                                  "  has:  %s\n  want: %s" % (n, a, b))
                    break
            if len(old_lines) != len(new_lines):
                errors.append("positioning.md has %d lines, features.json makes %d"
                              % (len(old_lines), len(new_lines)))
            errors.append("run `python scripts/feature-tables.py` to regenerate the tables")
        for e in errors:
            print("error: " + e)
        n_rows = sum(len(t["rows"]) for t in data["tables"])
        if errors:
            print("feature-tables: FAIL (%d error(s))" % len(errors))
            return 1
        print("feature-tables: OK (%d tables, %d rows, %d features)"
              % (len(data["tables"]), n_rows, len(data["features"])))
        return 0
    if new_text != text:
        with open(TARGET, "w", encoding="utf-8", newline="\n") as f:
            f.write(new_text)
        print("feature-tables: rewrote the tables in docs/reference/positioning.md")
    else:
        print("feature-tables: positioning.md already matches features.json")
    for e in errors:
        print("error: " + e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))

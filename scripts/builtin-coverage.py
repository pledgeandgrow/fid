#!/usr/bin/env python3
"""builtin-coverage.py -- compiler roadmap FC87: is every runtime builtin
run by `fid run`, or refused loudly?

    python scripts/builtin-coverage.py [--list] [--write-baseline]

Reads the builtins the type checker knows (compiler/typechecker.fd
tc_builtin_names; the family prefixes ending in "_" are left out) and the
interpreter's dispatch (compiler/interp.fd: every `if` whose condition is
`name == "..."` or `str_starts_with(name, "...")`), and puts each builtin in
one class:

  implemented   a block that does something
  refused       a block that panics (`ExecOutcome::Panic`,
                interp_sandbox_panic): the program stops with a message
  silent        a block whose whole body returns a constant (0, -1, void,
                a null pointer, false, "", 0.0, Continue): the program goes
                on as if the builtin had run. Each one is a place where
                `fid run` and a native build may disagree without a word
  core          no block, but stdlib/core.fd defines a Fides function of
                that name (the interpreter runs it as Fides code)
  unhandled     neither: what the interpreter does with it is its fallback

The first block that names a builtin decides (the dispatch runs in file
order); an exact name wins over a prefix. Static reading, not execution: a
block that computes its constant through a helper counts as implemented.

scripts/builtin-silent-baseline.txt lists the silent and unhandled builtins
accepted today, one per line ("<class> <name>"). The check fails (exit 1)
on a silent or unhandled builtin the baseline does not list, so a new silent
default needs a decision: implement it, refuse it, or add it to the
baseline in the same change. A baseline line whose builtin is no longer
silent is reported as fixed (remove the line). --write-baseline writes the
file from the tree as it is. Without a baseline file the classification is
printed and the exit status is 0.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TC = os.path.join(ROOT, "compiler", "typechecker.fd")
INTERP = os.path.join(ROOT, "compiler", "interp.fd")
CORE = os.path.join(ROOT, "stdlib", "core.fd")
BASELINE = os.path.join(ROOT, "scripts", "builtin-silent-baseline.txt")

SILENT_RETURN = re.compile(
    r'^return ExecOutcome::(Continue|Value\(Value::('
    r'Void|Int\(-?(0x[0-9A-Fa-f]+|\d+)\)|Ptr\(0\)|Bool\(false\)|Str\(""\)|Float\(0(\.0)?\)'
    r')\));$')


def read(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read().replace("\r", "")


def builtin_names():
    src = read(TC)
    m = re.search(r"fn tc_builtin_names\(\) -> str \{(.*?)\n\}", src, re.S)
    if not m:
        sys.exit("builtin-coverage: no tc_builtin_names in compiler/typechecker.fd")
    names = []
    for lit in re.findall(r'"([^"]*)"', m.group(1)):
        for w in lit.split():
            if w and not w.endswith("_"):
                names.append(w)
    return sorted(set(names))


def strip_comment(line):
    """The line without a // comment (not inside a string)."""
    out, q, i = [], False, 0
    while i < len(line):
        c = line[i]
        if c == '"' and (i == 0 or line[i - 1] != "\\"):
            q = not q
        if not q and line.startswith("//", i):
            break
        out.append(c)
        i += 1
    return "".join(out)


def braces(line):
    """Net { minus } of a line, strings and comments left out."""
    s = re.sub(r'"(\\.|[^"\\])*"', '""', strip_comment(line))
    return s.count("{") - s.count("}")


def blocks():
    """(exact names, prefixes, body lines) of each dispatch block, in order."""
    lines = read(INTERP).split("\n")
    res = []
    i = 0
    while i < len(lines):
        ln = strip_comment(lines[i]).strip()
        m = re.match(r"^(\}\s*else\s+)?if (.*)\{$", ln)
        if m and ("name ==" in m.group(2) or "str_starts_with(name," in m.group(2)):
            cond = m.group(2)
            exact = re.findall(r'name == "([^"]+)"', cond)
            pre = re.findall(r'str_starts_with\(name,\s*"([^"]+)"\)', cond)
            depth, body, j = 1, [], i + 1
            while j < len(lines) and depth > 0:
                d = braces(lines[j])
                if depth + d <= 0:
                    # the closing line: keep what comes before its brace
                    break
                body.append(lines[j])
                depth += d
                j += 1
            res.append((exact, pre, body))
            i = j
            continue
        i += 1
    return res


def classify(body):
    text = "\n".join(strip_comment(b) for b in body)
    if "ExecOutcome::Panic(" in text or "interp_sandbox_panic" in text or "is not available in the interpreter" in text:
        return "refused"
    stmts = [strip_comment(b).strip() for b in body]
    stmts = [s for s in stmts if s]
    if len(stmts) == 1 and SILENT_RETURN.match(stmts[0]):
        return "silent"
    return "implemented"


def main():
    args = sys.argv[1:]
    names = builtin_names()
    core_fns = set(re.findall(r"^(?:pub\s+)?fn\s+(\w+)", read(CORE), re.M))
    exact_cls, prefix_cls = {}, []
    for exact, pre, body in blocks():
        c = classify(body)
        for n in exact:
            exact_cls.setdefault(n, c)
        for p in pre:
            prefix_cls.append((p, c))
    cls = {}
    for n in names:
        if n in exact_cls:
            cls[n] = exact_cls[n]
            continue
        hit = next((c for p, c in prefix_cls if n.startswith(p)), None)
        if hit:
            cls[n] = hit
        elif n in core_fns:
            cls[n] = "core"
        else:
            cls[n] = "unhandled"
    counts = {}
    for c in cls.values():
        counts[c] = counts.get(c, 0) + 1
    order = ["implemented", "refused", "core", "silent", "unhandled"]
    print("builtins: %d (%s)" % (len(names), ", ".join("%s %d" % (k, counts.get(k, 0)) for k in order)))
    if "--list" in args:
        for n in names:
            print("%-12s %s" % (cls[n], n))
    loose = sorted((c, n) for n, c in cls.items() if c in ("silent", "unhandled"))
    if "--write-baseline" in args:
        with open(BASELINE, "w", encoding="utf-8", newline="\n") as f:
            f.write("# scripts/builtin-coverage.py (FC87): the builtins `fid run` runs as a\n")
            f.write("# constant (silent) or does not dispatch (unhandled), accepted for now.\n")
            f.write("# Remove a line when its builtin is implemented or refused.\n")
            for c, n in loose:
                f.write("%s %s\n" % (c, n))
        print("wrote %s: %d lines" % (os.path.relpath(BASELINE, ROOT), len(loose)))
        return 0
    if not os.path.exists(BASELINE):
        print("no baseline (%s): run with --write-baseline to start the check" % os.path.relpath(BASELINE, ROOT))
        return 0
    base = set()
    for ln in read(BASELINE).split("\n"):
        ln = ln.strip()
        if ln and not ln.startswith("#"):
            parts = ln.split()
            if len(parts) == 2:
                base.add((parts[0], parts[1]))
    new = [(c, n) for c, n in loose if (c, n) not in base]
    fixed = sorted(b for b in base if b not in set(loose))
    for c, n in fixed:
        print("fixed: %s is no longer %s (remove its baseline line)" % (n, c))
    for c, n in new:
        print("NEW %s: %s (implement it, refuse it with a panic, or list it in %s)" % (c, n, os.path.relpath(BASELINE, ROOT)))
    if new:
        print("builtin-coverage: %d new silent or unhandled builtins" % len(new))
        return 1
    print("builtin-coverage: no new silent builtin (%d accepted in the baseline)" % len(base))
    return 0


if __name__ == "__main__":
    sys.exit(main())

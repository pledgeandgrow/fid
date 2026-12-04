#!/usr/bin/env python3
"""OM11: audit the C path's reachability set of one program.

For every function the C keeps (the __p_fns table of `fid dump-c`), list its
generated-C size, the rule that admitted it, its distance from a root and the
shortest root path (`fid explain <file> --reach-all`, codegen_c.fd
cg_reach_audit; paths are shortest once cg_live_graph walks breadth first
under explain, Dec 4), and rank the
admissions most likely to be over-conservative by the C bytes they bring in.

    python3 scripts/reach-audit.py [--fid build/r14/fid.exe]
        [--file tests/bootstrap/hello.fd] [--out docs/perf/reach-audit-hello.md]

A fid without --reach-all (built before Dec 4) is asked once per function
with `--reach <fn>` instead (slower; such a fid walks depth first, so its
paths are a root path, not always the shortest).
The section between the `<!-- manual -->` markers of an existing report is
kept: the hand-written analysis of the top 20 lives there.
"""
import argparse
import os
import re
import subprocess
import sys
from collections import defaultdict

FN_ROW = re.compile(r'^\s*\{\(const void\*\)([A-Za-z_][A-Za-z0-9_]*), "([^"]*)"\},')
DEF = re.compile(r'^static (?:P_SIMD_FN )?[^=;(]*?\b([A-Za-z_][A-Za-z0-9_]*)\((?:[^;]*)\) \{$')

# rules whose admission does not follow from a use the program can execute
SUSPECT = [
    ("C runtime calls it by name", "runtime root: kept whether or not the program prints or builds that collection"),
    ("module without main", "no main: everything kept"),
    ("dyn call", "dyn dispatch by method suffix: every `<Type>_<method>` kept"),
    ("string naming it", "a string constant with the function's name"),
    ("initializer of global", "a global initializer (runs before main)"),
    ("maps, which the C runtime prints", "late map root (OM15)"),
    ("C callback", "C callback table"),
]


# helpers that switch on an element's type at run time and so call the
# dup/drop/print of every kind (Box, Rc, Arc, closure, Vec, map, struct)
DISPATCH = {"vec_elem_dup", "vec_elem_drop", "__p_mem_drop", "__p_mem_dup", "__p_elem_drop",
            "__p_elem_dup", "vec_pop_empty", "coll_word_text"}


def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def c_sizes(c_text):
    """Fides name -> bytes of its C definition, and the kept names in table order."""
    lines = c_text.split("\n")
    c2f = {}
    order = []
    in_tab = False
    for ln in lines:
        if ln.startswith("const __p_fn_entry __p_fns[] = {"):
            in_tab = True
            continue
        if in_tab:
            if ln.startswith("};"):
                in_tab = False
                continue
            m = FN_ROW.match(ln)
            if m:
                c2f[m.group(1)] = m.group(2)
                order.append(m.group(2))
    sizes = defaultdict(int)
    cur = None
    acc = 0
    for ln in lines:
        if cur is None:
            m = DEF.match(ln)
            if m and m.group(1) in c2f:
                cur = c2f[m.group(1)]
                acc = len(ln) + 1
            continue
        acc += len(ln) + 1
        if ln == "}":
            sizes[cur] += acc
            cur = None
    return order, sizes


def reach_all(fid, src):
    """codegen_c.fd cg_reach_audit's table: `name | depth | IR insts |
    subtree insts | admitted by | root`, where "admitted by" is the edge
    kind, then " from <parent>" unless it is a root."""
    rc, out, _ = run([fid, "explain", src, "--reach-all"])
    if rc != 0:
        return None
    rows = {}
    parent = {}
    for ln in out.split("\n"):
        parts = ln.split(" | ")
        if len(parts) != 6 or parts[0] == "function" or not parts[1].strip().isdigit():
            continue
        name, depth, insts, _sub, by, root = [p.strip() for p in parts]
        kind, par = by, ""
        if " from " in by:
            kind, par = by.rsplit(" from ", 1)
        rows[name] = {"cbytes": 0, "depth": int(depth), "insts": int(insts) if insts.isdigit() else 0,
                      "rule": kind if par else "root: " + kind, "root": root, "addr": ""}
        parent[name] = par
    if not rows:
        return None
    for name, r in rows.items():
        path, cur, seen = [name], name, set()
        while parent.get(cur) and cur not in seen:
            seen.add(cur)
            cur = parent[cur]
            path.append(cur)
        r["path"] = path
    return rows


def reach_one(fid, src, name):
    rc, out, _ = run([fid, "explain", src, "--reach", name])
    path = [name]
    rule = ""
    first_kind = ""
    addr = ""
    for ln in out.split("\n"):
        if ln.startswith("  address taken: ") and not ln.startswith("  address taken: only by __p_fns"):
            addr = ln[len("  address taken: "):]
        m = re.match(r"^  <- (\S+) \(([^)]*)\)", ln)
        if m:
            path.append(m.group(1))
            if not first_kind:
                first_kind = m.group(2)
            continue
        m = re.match(r"^  (\S+) is a root: (.*)$", ln)
        if m:
            rule = m.group(2)
    if not first_kind:
        first_kind = "root: " + rule
    return {"cbytes": 0, "depth": len(path) - 1, "rule": first_kind, "root": rule, "addr": addr, "path": path}


def classify(rule_text):
    for key, label in SUSPECT:
        if key in rule_text:
            return label
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fid", default=os.environ.get("FID", "build/r14/fid.exe"))
    ap.add_argument("--file", default="tests/bootstrap/hello.fd")
    ap.add_argument("--out", default="docs/perf/reach-audit-hello.md")
    args = ap.parse_args()
    fid_shown = args.fid.replace("\\", "/")
    if os.path.exists(args.fid):
        args.fid = os.path.abspath(args.fid)

    rc, c_text, err = run([args.fid, "dump-c", args.file])
    if rc != 0:
        sys.stderr.write(err)
        return 1
    order, sizes = c_sizes(c_text)
    total_fn_bytes = sum(sizes.values())

    rows = reach_all(args.fid, args.file)
    mode = "--reach-all"
    if rows is None:
        mode = "--reach <fn> per function"
        rows = {n: reach_one(args.fid, args.file, n) for n in order}
    for n in order:
        r = rows.setdefault(n, {"cbytes": 0, "depth": -1, "rule": "(explain did not list it)", "addr": "", "path": [n]})
        r["cbytes"] = sizes.get(n, r["cbytes"])
        # the root of the path and its reason
        if "root" not in r:
            r["root"] = r["rule"] if r["depth"] == 0 else ""

    # each function's tree of first discoveries: what it alone brings in
    children = defaultdict(list)
    for n in order:
        p = rows[n]["path"]
        if len(p) >= 2:
            children[p[1]].append(n)

    def subtree(n, seen):
        if n in seen:
            return 0, 0
        seen.add(n)
        b, c = rows.get(n, {}).get("cbytes", 0), 1
        for ch in children.get(n, []):
            sb, sc = subtree(ch, seen)
            b += sb
            c += sc
        return b, c

    sub = {n: subtree(n, set()) for n in order}

    # an admission is suspect when its own edge or its root is one of the
    # by-name / blanket rules; ranked by the C its subtree brings in
    suspects = []
    for n in order:
        r = rows[n]
        label = classify(r["rule"])
        if not label and len(r["path"]) >= 2 and r["path"][1] in DISPATCH and r["rule"].startswith("call"):
            label = "type dispatch in " + r["path"][1] + ": one case per element kind, kept whatever kinds the program has"
        if label:
            suspects.append((sub[n][0], n, label))
    suspects.sort(reverse=True)

    by_rule = defaultdict(lambda: [0, 0])
    for n in order:
        k = rows[n]["rule"]
        k = re.sub(r"global \S+", "global G", k)
        k = re.sub(r"dyn call \.\S+", "dyn call .m", k)
        k = re.sub(r", line \d+|`[^`]*`|at %\d+", "", k).strip()
        by_rule[k][0] += 1
        by_rule[k][1] += rows[n]["cbytes"]

    manual = ""
    if os.path.exists(args.out):
        old = open(args.out, encoding="utf-8").read()
        m = re.search(r"<!-- manual -->\n(.*?)<!-- /manual -->", old, re.S)
        if m:
            manual = m.group(1)
    if not manual:
        manual = "(write the analysis of the top 20 here)\n"

    o = []
    o.append("# Reachability audit: " + args.file + " (OM11)\n")
    o.append("Generated by `python3 scripts/reach-audit.py --fid " + fid_shown + " --file " + args.file + "`;")
    o.append("rule and path from `fid explain " + args.file + " " + ("--reach-all" if mode == "--reach-all" else "--reach <fn>") + "` (" + mode + "),")
    o.append("C bytes measured from `fid dump-c` (each kept function's `static` definition).\n")
    o.append("Kept functions: %d; their C: %d bytes of %d bytes of C in all (%.1f%%).\n" % (
        len(order), total_fn_bytes, len(c_text), 100.0 * total_fn_bytes / max(1, len(c_text))))
    o.append("## By admission rule\n")
    o.append("| Rule (first edge, or root reason) | Functions | C bytes |")
    o.append("|---|---:|---:|")
    for k, (cnt, b) in sorted(by_rule.items(), key=lambda kv: -kv[1][1]):
        o.append("| %s | %d | %d |" % (k.replace("|", "\\|"), cnt, b))
    o.append("")
    o.append("## Top 20 suspect admissions (by C their first-discovery subtree brings in)\n")
    o.append("| # | Function | Own C | Subtree C (fns) | Rule | Why suspect |")
    o.append("|---:|---|---:|---:|---|---|")
    for i, (b, n, label) in enumerate(suspects[:20]):
        o.append("| %d | `%s` | %d | %d (%d) | %s | %s |" % (i + 1, n, rows[n]["cbytes"], b, sub[n][1], rows[n]["rule"].replace("|", "\\|"), label))
    o.append("")
    o.append("## Analysis\n")
    o.append("<!-- manual -->\n" + manual + "<!-- /manual -->\n")
    o.append("## Every kept function\n")
    o.append("| Function | C bytes | Depth | Rule | Address taken by the program | Shortest root path |")
    o.append("|---|---:|---:|---|---|---|")
    for n in sorted(order, key=lambda x: (rows[x]["depth"], x)):
        r = rows[n]
        o.append("| `%s` | %d | %d | %s | %s | %s |" % (n, r["cbytes"], r["depth"], r["rule"].replace("|", "\\|"), r.get("addr", "") or "", " <- ".join(r["path"])))
    o.append("")
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(o))
    print("reach-audit: %d functions, %d C bytes, %d suspect admissions -> %s" % (len(order), total_fn_bytes, len(suspects), args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""The reference against the compiler (CN83, finishes VF10's D24).

    python scripts/verify/reference_check.py [--list] [--verbose]

docs/reference/reference.md says, rule by rule, where the compiler implements
the language (`TypeChecker_check_capability`, `Lexer.tokenize`,
`lower.fd:Lowerer_lower_f2i_sat`) and which error code a rejection carries
(`E090`). This checks every rule of sections 1 to 13 that names a function or
an error code:

  1. each function it names exists in compiler/ or stdlib/: a `fn` of that
     name, a method `Type.m` / `Type_m` of an `impl Type`, or a builtin the
     compiler knows by name (a string literal in compiler/*.fd);
  2. each error code it names is one the compiler gives (it occurs in
     compiler/*.fd);
  3. a conformance test covers the rule: a file tests/conformance/sN_M_*.fd
     of the rule's section that quotes the rule (its header comment shares a
     run of six words with the rule's text) or names one of the rule's
     functions or error codes in its header comment.

A rule is a paragraph, a list item or a table row of the reference (code
blocks belong to the paragraph before them). Exceptions are listed, one per
line with its reason, in scripts/verify/reference-check-allow.txt:

    func <name> <reason>              the name is not a function to look up
    rule <section> <first words...> | <reason>
                                      the rule needs no conformance test

The exit status is 1 when a check fails or an allow-list line matches
nothing (a stale exception), 0 otherwise.
"""
import argparse
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REF = os.path.join(ROOT, "docs", "reference", "reference.md")
SUITE = os.path.join(ROOT, "tests", "conformance")
ALLOW = os.path.join(ROOT, "scripts", "verify", "reference-check-allow.txt")
SHINGLE = 6

IDENT = r"[A-Za-z_][A-Za-z0-9_]*"


# ---------------------------------------------------------------- the tree

def source_files():
    files = glob.glob(os.path.join(ROOT, "compiler", "*.fd"))
    files += glob.glob(os.path.join(ROOT, "stdlib", "**", "*.fd"), recursive=True)
    return sorted(files)


def symbols():
    """(functions, names, builtins, codes):
    functions: every `fn` name, and `Type_m` / `Type.m` for impl methods;
    names: every top-level var/val/const/struct/enum/cap/type name;
    builtins: identifiers in string literals of compiler/*.fd;
    codes: error codes `E` + 3-4 digits occurring in compiler/*.fd."""
    funcs, names, builtins, codes = set(), set(), set(), set()
    impl_re = re.compile(r"^impl\b(?:\s*<[^{]*?>)?\s+(?:(" + IDENT + r")(?:<[^{]*>)?\s+for\s+)?(" + IDENT + r")")
    fn_re = re.compile(r"\bfn\s+(" + IDENT + r")")
    top_re = re.compile(r"^(?:pub\s+)?(?:var|val|const|struct|enum|cap|type|trait|state|domain)\s+(" + IDENT + r")")
    str_re = re.compile(r'"((?:[^"\\]|\\.)*)"')
    field_re = re.compile(r"^\s+(?:pub\s+)?(" + IDENT + r")\s*:\s*[A-Za-z&(\[]")
    for path in source_files():
        in_compiler = os.sep + "compiler" + os.sep in path
        cur = None
        try:
            text = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        # a module's name (`crypto_bind_rsa`) may be named too
        names.add(os.path.basename(path)[:-3])
        for mm in re.finditer(r"^module\s+(" + IDENT + r")", text, re.M):
            names.add(mm.group(1))
        for line in text.split("\n"):
            m = impl_re.match(line)
            if m:
                cur = m.group(2)
                # `impl Trait for Type`: methods are Type_m
            elif line.startswith("}"):
                cur = None
            for fm in fn_re.finditer(line):
                n = fm.group(1)
                funcs.add(n)
                if cur and line.startswith((" ", "\t")):
                    funcs.add(cur + "_" + n)
                    funcs.add(cur + "." + n)
            tm = top_re.match(line)
            if tm:
                names.add(tm.group(1))
            elif not cur:
                fm2 = field_re.match(line)  # a struct field (`global_inits`)
                if fm2:
                    names.add(fm2.group(1))
            if in_compiler and '"' in line:
                for sm in str_re.finditer(line):
                    s = sm.group(1)
                    for w in re.findall(IDENT, s):
                        builtins.add(w)
                    for c in re.findall(r"\bE\d{3,4}\b", s):
                        codes.add(c)
    return funcs, names, builtins, codes


# ---------------------------------------------------------------- the rules

def rules():
    """[(section, line, text)] of sections 1-13: paragraphs, list items, table
    rows; a code block is added to the rule before it."""
    out = []
    sec = None
    cur = None  # [section, line, [lines]]
    in_code = False

    def flush():
        nonlocal cur
        if cur and sec_ok(cur[0]):
            out.append((cur[0], cur[1], "\n".join(cur[2])))
        cur = None

    def sec_ok(s):
        return s is not None and s.split(".")[0].isdigit() and 1 <= int(s.split(".")[0]) <= 13

    lines = open(REF, encoding="utf-8").read().split("\n")
    for i, line in enumerate(lines, 1):
        if line.startswith("```"):
            in_code = not in_code
            if cur is None and sec_ok(sec) and out and out[-1][0] == sec:
                # the code block belongs to the rule before it
                s, ln, t = out.pop()
                cur = [s, ln, [t]]
            if cur is not None:
                cur[2].append(line)
            continue
        if in_code:
            if cur is not None:
                cur[2].append(line)
            continue
        h = re.match(r"^(#{1,6})\s+(\d+(?:\.\d+)?)\.?\s", line)
        if h:
            flush()
            sec = h.group(2)
            continue
        if line.startswith("#"):
            flush()
            continue
        if not line.strip() or line.strip() == "---":
            flush()
            continue
        if line.startswith("|"):
            flush()
            if re.match(r"^\|[\s\-:|]+\|?\s*$", line):
                continue
            cur = [sec, i, [line]]
            flush()
            continue
        if re.match(r"^\s*(?:[-*]|\d+\.)\s", line):
            flush()
            cur = [sec, i, [line]]
            continue
        if cur is None:
            cur = [sec, i, [line]]
        else:
            cur[2].append(line)
    flush()
    return out


FILE_FN = re.compile(r"^(?:compiler/|stdlib/)?[\w/]+\.fd:(" + IDENT + r"(?:\." + IDENT + r")?)$")


def named(text):
    """(function names, error codes) a rule names."""
    funcs, codes = [], []
    for tok in re.findall(r"`([^`\n]+)`", text):
        t = tok.strip()
        m = FILE_FN.match(t)
        if m:
            funcs.append(m.group(1))
            continue
        t2 = re.sub(r"\(\)$", "", t)
        if CONF_TEST.fullmatch(t2) or re.fullmatch(r"test_\w+", t2):
            continue  # a test, not a function (see named_tests)
        if re.fullmatch(r"[A-Z][._].*", t2) or re.search(r"\.(?:toml|md|fd|rs|c|h|exe|json|sh|py|txt)$", t2):
            continue  # a placeholder (`S_clone`, `E.m`) or a file name
        if re.fullmatch(r"[A-Z]" + r"[A-Za-z0-9]*_[A-Za-z0-9_]+", t2) and not re.fullmatch(r"[A-Z0-9_]+", t2):
            funcs.append(t2)
        elif re.fullmatch(r"[A-Z][A-Za-z0-9]*\.[a-z_][A-Za-z0-9_]*", t2):
            funcs.append(t2)
        elif re.fullmatch(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)+", t2):
            funcs.append(t2)
    for c in re.findall(r"\bE\d{3,4}\b", text):
        codes.append(c)
    # a list of names in one parenthesis is common: keep order, no repeats
    return list(dict.fromkeys(funcs)), list(dict.fromkeys(codes))


CONF_TEST = re.compile(r"s\d+(?:_\d+)?_\w+?(?:\.fd)?")
GOAL_ID = re.compile(r"\b(?:CN|EV|BG|AI|CA|LG|CU|CF|CE|FC|MI|LF|SP|RA|TG|VF|K|D)\d+\b")


def named_tests(text):
    """The conformance tests a rule names (`s6_or_pattern.fd`)."""
    out = []
    for tok in re.findall(r"`([^`\n]+)`", text):
        t = tok.strip()
        if CONF_TEST.fullmatch(t):
            out.append(t if t.endswith(".fd") else t + ".fd")
    return list(dict.fromkeys(out))


# ---------------------------------------------------------------- the tests

def words(text):
    t = re.sub(r"[`*_\[\]()]", " ", text.lower())
    return re.findall(r"[a-z0-9']+|[^\sa-z0-9']", t)


def shingles(ws):
    return {" ".join(ws[i:i + SHINGLE]) for i in range(max(0, len(ws) - SHINGLE + 1))}


def suite():
    """{prefix: [(file, header text, shingles, whole text)]}; prefix is
    `s9_2_`."""
    by = {}
    for path in sorted(glob.glob(os.path.join(SUITE, "s*.fd"))):
        base = os.path.basename(path)
        m = re.match(r"^(s\d+(?:_\d+)?_)", base)
        if not m:
            continue
        head = []
        whole = open(path, encoding="utf-8", errors="replace").read()
        first = whole.split("\n", 1)[0]
        secs = re.findall(r"§(\d+(?:\.\d+)?)", first) if first.startswith("// Conformance:") else []
        for line in whole.split("\n"):
            s = line.strip()
            if not s.startswith("//"):
                break
            if s.startswith("// Conformance:"):
                continue
            head.append(re.sub(r"^//[!>@]?\s?", "", s))
        text = " ".join(head)
        entry = (base, text, shingles(words(text)), whole)
        pres = [m.group(1)] + [q for sc in secs for q in prefixes(sc) if q != m.group(1)]
        for q in dict.fromkeys(pres):
            by.setdefault(q, []).append(entry)
    return by


def row_keys(text):
    """The keys of a table row: the code of its first cell that has code
    (`@no-recursion`, `IO`; for §4.1's levels the operators)."""
    if not text.startswith("|"):
        return []
    cells = re.split(r"(?<!\\)\|", text.strip().strip("|"))
    for c in cells:
        toks = [t.replace("\\|", "|").strip() for t in re.findall(r"`([^`]+)`", c)]
        if toks:
            return [re.sub(r"\(.*\)$", "", t) if t.startswith("@") else t for t in toks]
    return []


def has_key(key, text):
    """`key` occurs in `text` as a word, or as an operator not part of a
    longer one."""
    if re.fullmatch(r"[\w@-]+", key):
        return re.search(r"(?<![\w@-])" + re.escape(key) + r"(?![\w-])", text) is not None
    op = "|&^<>=!?.+*/%~-"
    pat = r"(?<![" + re.escape(op) + r"])" + re.escape(key) + r"(?![" + re.escape(op) + r"])"
    return re.search(pat, text) is not None


def prefixes(sec):
    """Test file prefixes of a section: §9.2 -> s9_2_; §6 -> s6_."""
    return ["s" + sec.replace(".", "_") + "_"]


# ---------------------------------------------------------------- allow list

def load_allow():
    funcs, rules_ = {}, []
    if not os.path.exists(ALLOW):
        return funcs, rules_
    for n, line in enumerate(open(ALLOW, encoding="utf-8"), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("func "):
            parts = s.split(None, 2)
            if len(parts) < 3:
                sys.exit(f"{ALLOW}:{n}: `func <name> <reason>` needs a reason")
            funcs[parts[1]] = [n, False]
        elif s.startswith("rule "):
            body = s[5:]
            if "|" not in body:
                sys.exit(f"{ALLOW}:{n}: `rule <section> <words> | <reason>` needs a reason")
            key, reason = body.split("|", 1)
            if not reason.strip():
                sys.exit(f"{ALLOW}:{n}: empty reason")
            sec, _, start = key.strip().partition(" ")
            rules_.append([sec, " ".join(words(start)), n, False])
        else:
            sys.exit(f"{ALLOW}:{n}: unknown line (func ... / rule ...)")
    return funcs, rules_


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="list every checked rule and its test")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()

    funcs, names, builtins, codes = symbols()
    tests = suite()
    allow_f, allow_r = load_allow()
    bad = 0
    checked = 0
    all_rules = rules()
    for ri, (sec, line, text) in enumerate(all_rules):
        fns, ecs = named(text)
        if not fns and not ecs:
            continue
        # a paragraph that ends with ':' introduces the table after it: a
        # test of one of its rows tests it too
        intro = []
        if not text.startswith("|") and text.rstrip().endswith(":"):
            j = ri + 1
            while j < len(all_rules) and all_rules[j][2].startswith("|") and all_rules[j][0] == sec:
                intro += row_keys(all_rules[j][2])[:1]
                j += 1
        checked += 1
        where = f"reference.md:{line} §{sec}"
        for f in fns:
            if f in allow_f:
                allow_f[f][1] = True
                continue
            if f in funcs or f in builtins or f in names:
                continue
            print(f"{where}: `{f}` is no function of compiler/ or stdlib/")
            bad += 1
        for c in ecs:
            if c not in codes:
                print(f"{where}: error code {c} is not in compiler/*.fd")
                bad += 1
        # a conformance test for the rule
        rw = words(text)
        rs = shingles(rw)
        keys = [f for f in fns if f not in allow_f] + ecs
        rk = row_keys(text)
        hit = None
        ids = set(GOAL_ID.findall(text))
        for t in named_tests(text):
            if os.path.exists(os.path.join(SUITE, t)):
                hit = hit or t
            else:
                print(f"{where}: names the conformance test {t}, which does not exist")
                bad += 1
        if not hit and text.startswith("Source:"):
            # where a whole section is implemented: its tests are the
            # section's and its subsections'
            p = prefixes(sec)[0]
            hit = next((b for q, ts in sorted(tests.items()) if q.startswith(p[:-1])
                        and (q == p or q.startswith(p[:-1] + "_")) for b, _, _, _ in ts), None)
        for p in ([] if hit else prefixes(sec)):
            for base, head, hs, whole in tests.get(p, []):
                if rs & hs or (ids & set(GOAL_ID.findall(head))) or any(re.search(r"(?<![\w.])" + re.escape(k) + r"(?![\w])", head) for k in keys) \
                        or (rk and has_key(rk[0], whole)) or any(has_key(k, whole) for k in intro):
                    hit = base
                    break
            if hit:
                break
        if not hit and rk:
            # a row that sends the reader to another section (`@cfg(…)`:
            # §12) is tested by that section's tests of its key
            for other in re.findall(r"§(\d+(?:\.\d+)?)", text):
                for p in prefixes(other):
                    hit = next((b for b, _, _, whole in tests.get(p, []) if has_key(rk[0], whole)), None)
                    if hit:
                        break
                if hit:
                    break
        if not hit:
            start = " ".join(rw)
            for ar in allow_r:
                if ar[0] == sec and start.startswith(ar[1]):
                    ar[3] = True
                    hit = "(allowed)"
                    break
        if not hit:
            first = re.sub(r"\s+", " ", text.strip())[:90]
            print(f"{where}: no conformance test s{sec.replace('.', '_')}_* for: {first}")
            bad += 1
        elif a.list:
            print(f"{where}: {hit}")
    for f, (n, used) in allow_f.items():
        if not used:
            print(f"{ALLOW}:{n}: `{f}` is named by no rule (stale)")
            bad += 1
    for sec, start, n, used in allow_r:
        if not used:
            print(f"{ALLOW}:{n}: §{sec} rule allowed but not found or now tested (stale)")
            bad += 1
    print(f"reference-check: {checked} rules name a function or error code; {bad} problems")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

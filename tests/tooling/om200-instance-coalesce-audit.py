#!/usr/bin/env python3
"""OM200: find duplicate generated instances that are legal coalescing candidates.

The audit reads generated C (normally `fid dump-c --all`), extracts ordinary
function definitions, normalizes only the function identifier itself, and
hashes the result.  Identical hashes are exact duplicate bodies/signatures
modulo their exported names: the cheapest legal coalescing candidates.  The
report includes parameter/return text and instruction-line count so obvious
ABI differences are visible instead of hidden.

    python3 tests/tooling/om200-instance-coalesce-audit.py generated.c --check
`--check` exits 1 when a duplicate group is present.  This is an audit: it
never decides legality by itself, because type provenance and address-use
rules still decide whether a duplicate may share one symbol.
"""
import argparse
import hashlib
import re
import sys
from pathlib import Path

HEAD = re.compile(r'(^|\n)([A-Za-z_][\w\s\*]*?)\s+([A-Za-z_]\w*)\s*\(([^;{}]*)\)\s*\{')
SKIP_PREFIX = ('if ', 'while ', 'for ', 'switch ', 'return ')


def functions(text):
    pos = 0
    for m in HEAD.finditer(text):
        name = m.group(3)
        prefix = m.group(2).strip()
        if name.startswith(SKIP_PREFIX) or prefix.startswith(('if', 'while', 'for', 'switch')):
            continue
        depth, i, start = 1, m.end(), m.end()
        while i < len(text) and depth:
            ch = text[i]
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
            i += 1
        if depth == 0:
            body = text[start:i - 1]
            yield name, prefix, m.group(4).strip(), body
        pos = m.end()


def normalized(name, ret, args, body):
    # The name inside recursion or self-references is part of the shape too.
    shape = re.sub(r'\b' + re.escape(name) + r'\b', '@FN@', body)
    shape = re.sub(r'\s+', ' ', shape).strip()
    sig = re.sub(r'\s+', ' ', ret + ' (' + args + ')').strip()
    return hashlib.sha256((sig + '::' + shape).encode()).hexdigest(), sig, len([x for x in body.splitlines() if x.strip()])


def audit(text):
    groups = {}
    total = 0
    for name, ret, args, body in functions(text):
        total += 1
        if not body.strip():
            # empty target-runtime stubs are often repeated under #ifdefs;
            # they are not generic-instance coalescing candidates
            continue
        h, sig, lines = normalized(name, ret, args, body)
        xs = groups.setdefault(h, [])
        if not any(x[0] == name for x in xs):
            xs.append((name, sig, lines))
    return total, {h: xs for h, xs in groups.items() if len(xs) > 1}


def self_test():
    text = 'int64_t f1(int64_t x) { return x + 1; }\n' + \
           'int64_t f2(int64_t x) { return x + 1; }\n' + \
           'int64_t f3(int64_t x) { return x + 2; }\n'
    total, groups = audit(text)
    assert total == 3 and len(groups) == 1 and sorted(n for n, _, _ in next(iter(groups.values()))) == ['f1', 'f2']
    print('om200 selftest: PASS')
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='*')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.files:
        ap.error('at least one generated C file is required')
    grand_total = 0
    grand_groups = 0
    duplicate_fns = 0
    for f in a.files:
        text = Path(f).read_text(encoding='utf-8', errors='replace')
        total, groups = audit(text)
        grand_total += total
        grand_groups += len(groups)
        duplicate_fns += sum(len(xs) for xs in groups.values())
        print('%s: %d functions, %d duplicate group(s)' % (f, total, len(groups)))
        for h, xs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            print('  group %s (%d instances):' % (h[:12], len(xs)))
            for name, sig, lines in xs[:12]:
                print('    %-42s %-48s %d lines' % (name, sig[:48], lines))
            if len(xs) > 12:
                print('    ... %d more' % (len(xs) - 12))
    print('om200-instance-coalesce-audit: %d duplicate instance(s) in %d group(s)' % (duplicate_fns, grand_groups))
    return 1 if grand_groups and a.check else 0

if __name__ == '__main__':
    sys.exit(main())

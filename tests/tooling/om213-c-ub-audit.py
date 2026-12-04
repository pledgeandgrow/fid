#!/usr/bin/env python3
"""OM213: audit generated C for easy-to-miss undefined behavior.

This is a source scanner, not a replacement for UBSan. It catches the UB
shapes a code generator can introduce even when the input program is safe:
uninitialized scalar declarations, literal divisions/remainers by zero,
constant shifts outside the operand width, object-size-changing memcpy calls,
restrict-qualified generated temporaries, and suspicious aliasing casts in the
generated code. `--self-test` exercises the rules on positive and negative
fixtures; normal use scans one or more .c files:

    python3 tests/tooling/om213-c-ub-audit.py build/out.c [--check]
"""
import argparse
import re
import sys
from pathlib import Path

RULES = [
    ('literal-divide-by-zero', re.compile(r'(?<![\w/])[/%%]\s*\(?\s*0\s*\)?(?![\w.])'), 'division or remainder by a literal zero'),
    ('constant-shift-negative', re.compile(r'(?:<<|>>)\s*-\s*\d+'), 'shift by a negative constant'),
    ('constant-shift-wide', re.compile(r'(?:<<|>>)\s*(?:6[4-9]|[7-9]\d|\d{3,})\b'), 'shift at or above i64 width'),
    ('uninitialized-scalar', re.compile(r'^\s*(?:int\d+_t|uint\d+_t|double|float|size_t|ptrdiff_t|void\s*\*)\s+v\d+\s*;', re.M), 'scalar temporary declared without an initializer'),
    ('negative-memcpy-size', re.compile(r'\bmemcpy\s*\([^;]*,\s*-\s*\d+\s*\)'), 'memcpy size is a negative constant'),
    ('restrict-temporary', re.compile(r'\brestrict\b'), 'restrict qualification in generated code requires a no-alias proof'),
    ('aliasing-cast', re.compile(r'\(\s*(?:double|float|int\d+_t|uint\d+_t)\s*\*\s*\)\s*\(\s*(?:void\s*\*)?'), 'object-pointer cast that can violate effective type'),
]

KNOWN_SAFE = ('__p_memcpy_overlap', 'P_NO_UB')


def strip_comments(text):
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
    return re.sub(r'//.*', '', text)


def scan(text, path='<input>'):
    text = strip_comments(text)
    findings = []
    lines = text.splitlines()
    for no, line in enumerate(lines, 1):
        if any(k in line for k in KNOWN_SAFE):
            continue
        # The runtime's word-memory boundary deliberately round-trips word
        # values through intptr_t. Those are implementation-defined-boundary
        # candidates for a documented exception, not the hard UB this gate
        # fails on; report the remaining casts as review findings.
        impl_boundary = 'intptr_t' in line or line.lstrip().startswith('#define P_')
        if '__asm__' in line:
            continue
        for name, rx, msg in RULES:
            if rx.search(line):
                if name == 'aliasing-cast' and impl_boundary:
                    continue
                findings.append((path, no, name, msg, line.strip()))
    # declaration rules span a line in generated C, but keep the regex multiline
    # path for compact generated output too.
    for name, rx, msg in RULES:
        if name == 'uninitialized-scalar':
            for m in rx.finditer(text):
                no = text.count('\n', 0, m.start()) + 1
                if not any(f[1] == no and f[2] == name for f in findings):
                    findings.append((path, no, name, msg, m.group(0).strip()))
    return sorted(set(findings))


def self_test():
    bad = 'int64_t v12;\nx = y / 0;\nz = a << 64;\nmemcpy(p,q,-4);\n'
    good = 'int64_t v12 = 0;\nx = y / 2;\nz = a << 3;\nmemcpy(p,q,4);\n'
    assert len(scan(bad)) >= 4, scan(bad)
    assert scan(good) == [], scan(good)
    print('om213 selftest: PASS')
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='*')
    ap.add_argument('--check', action='store_true', help='exit 1 on findings')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.files:
        ap.error('at least one generated C file is required')
    findings = []
    for f in a.files:
        p = Path(f)
        findings += scan(p.read_text(encoding='utf-8', errors='replace'), str(p))
    for path, no, rule, msg, line in findings:
        print('%s:%d: %s: %s\n    %s' % (path, no, rule, msg, line[:180]))
    hard = [x for x in findings if x[2] != 'aliasing-cast']
    review = [x for x in findings if x[2] == 'aliasing-cast']
    print('om213-c-ub-audit: %d hard finding(s), %d aliasing review finding(s)' % (len(hard), len(review)))
    return 1 if hard and a.check else 0

if __name__ == '__main__':
    sys.exit(main())

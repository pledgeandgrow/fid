#!/usr/bin/env python3
"""CN55: every `unsafe` block carries a `// SAFETY:` comment.

The rule of `fid lint` (compiler.fd lint_unsafe_safety), read over files
instead of one linted source: the word `unsafe`, not a part of another name
and not the `@unsafe` annotation, followed by `{` or by the end of its line,
opens a block; the block needs `SAFETY:` on its own line or in the comment
lines right above it. `fid lint` lints one file and cannot lint the
compiler's modules one by one (they type-check only as a whole), so this
scan is what holds the tree to the rule; tests/tooling/
cn55-safety-lint-check.sh runs both on the same two files.

usage: cn55-safety-scan.py [--count] [file or directory ...]
  no path:  compiler/*.fd, every stdlib/*.fd and tools/*.fd of this tree
  exit 1 when a block has no comment; each one is a line of output
  --count also prints the blocks per group (code only, not strings or
  comments), the numbers of CN55's entry
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))


def code_only(line):
    """The line without its strings and its // comment (lint_code_only)."""
    out = []
    i, n = 0, len(line)
    while i < n:
        c = line[i]
        if c == '"':
            i += 1
            while i < n:
                if line[i] == '\\':
                    i += 2
                    continue
                if line[i] == '"':
                    break
                i += 1
            i += 1
            continue
        if c == '/' and i + 1 < n and line[i + 1] == '/':
            break
        out.append(c)
        i += 1
    return ''.join(out)


def opens_unsafe(code):
    for m in re.finditer('unsafe', code):
        at = m.start()
        if at > 0 and (code[at - 1].isalnum() or code[at - 1] in '_@'):
            continue
        rest = code[at + 6:].lstrip(' \t\r')
        if rest == '' or rest.startswith('{'):
            return True
    return False


def blocks(path):
    """(line number, justified) of every `unsafe` block of the file."""
    with open(path, encoding='utf-8', errors='replace') as fh:
        lines = fh.read().split('\n')
    found = []
    for i, line in enumerate(lines):
        if not opens_unsafe(code_only(line)):
            continue
        ok = 'SAFETY:' in line
        k = i - 1
        while not ok and k >= 0 and lines[k].strip().startswith('//'):
            ok = 'SAFETY:' in lines[k]
            k -= 1
        found.append((i + 1, ok))
    return found


def is_base(path):
    rel = os.path.relpath(path, ROOT).replace('\\', '/')
    return rel == 'stdlib/core.fd' or rel.startswith('stdlib/pe_runtime/') or rel.startswith('stdlib/linux_runtime/')


def targets(argv):
    if argv:
        out = []
        for a in argv:
            if os.path.isdir(a):
                out += sorted(glob.glob(os.path.join(a, '**', '*.fd'), recursive=True))
            else:
                out.append(a)
        return out
    return (sorted(glob.glob(os.path.join(ROOT, 'compiler', '*.fd')))
            + sorted(glob.glob(os.path.join(ROOT, 'stdlib', '*.fd')))
            + sorted(glob.glob(os.path.join(ROOT, 'stdlib', 'pe_runtime', '*.fd')))
            + sorted(glob.glob(os.path.join(ROOT, 'stdlib', 'linux_runtime', '*.fd')))
            + sorted(glob.glob(os.path.join(ROOT, 'tools', '*.fd'))))


def shown(path):
    """The path as this tree names it; a file on another drive (CI's temp
    directory beside a repository on D:) as it was given."""
    try:
        return os.path.relpath(path, ROOT).replace('\\', '/')
    except ValueError:
        return path.replace('\\', '/')


def main():
    args = [a for a in sys.argv[1:] if a != '--count']
    count = '--count' in sys.argv
    files = targets(args)
    bad = 0
    for p in files:
        for no, ok in blocks(p):
            if not ok:
                bad += 1
                print(f'{shown(p)}:{no}: an `unsafe` block without a `// SAFETY:` comment')
    if count:
        groups = {}
        for p in files:
            rel = shown(p)
            g = ('compiler/*.fd' if rel.startswith('compiler/') else
                 'trusted base' if is_base(p) else
                 'stdlib/*.fd outside the base' if rel.startswith('stdlib/') else
                 'tools/*.fd' if rel.startswith('tools/') else 'other')
            b = blocks(p)
            if b:
                groups.setdefault(g, [0, 0])
                groups[g][0] += len(b)
                groups[g][1] += 1
        for g, (n, f) in sorted(groups.items()):
            print(f'{g}: {n} blocks in {f} files')
    print(f'cn55-safety-scan: {len(files)} files, {bad} block(s) without a SAFETY comment')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())

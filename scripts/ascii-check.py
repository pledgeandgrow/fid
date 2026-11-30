#!/usr/bin/env python3
"""Reject non-ASCII bytes in compiler/*.fd outside comments and string
literals (cons-roadmap CN10, issue #4).

    python3 scripts/ascii-check.py [file.fd ...]     (default: compiler/*.fd)

The compiler's code is ASCII: a non-ASCII byte in an identifier or between
tokens is either a mistake (a typographic quote or dash pasted from a
document) or text the frozen stage 0 may read differently. Comments (`//`
to the end of the line) and string literals ("...", f"...", with `\\`
escapes) may hold any UTF-8. Prints each offending file:line:column and
exits 1 when there is one; prints the count of files checked and exits 0
otherwise.
"""
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def check(path):
    data = open(path, 'rb').read()
    bad = []
    i = 0
    n = len(data)
    line, col = 1, 1
    in_str = False
    while i < n:
        b = data[i]
        if not in_str and data.startswith(b'//', i):
            j = data.find(b'\n', i)
            j = n if j < 0 else j
            col += j - i
            i = j
            continue
        if not in_str and b == 0x27:  # a character literal, 'x' or '\n' or 'é'
            j = data.find(b"'", i + 1, i + 8)
            if j > i and b'\n' not in data[i:j]:
                col += j + 1 - i
                i = j + 1
                continue
        if b == 0x22:  # "
            in_str = not in_str
        elif in_str and b == 0x5C and i + 1 < n:  # a \ escape: skip the next byte
            i += 2
            col += 2
            continue
        elif b == 0x0A:
            line += 1
            col = 0
            in_str = False  # a string never spans lines in Fid
        elif b >= 0x80 and not in_str:
            bad.append((line, col, b))
        i += 1
        col += 1
    return bad


def main():
    files = sys.argv[1:] or sorted(glob.glob(os.path.join(ROOT, 'compiler', '*.fd')))
    total = 0
    for f in files:
        for line, col, b in check(f):
            total += 1
            print('%s:%d:%d: non-ASCII byte 0x%02X outside a comment or string literal' % (os.path.relpath(f, ROOT), line, col, b))
    if total:
        print('ascii-check: %d byte(s); write the character in a comment or a string, or as an escape (\\u{...})' % total)
        return 1
    print('ascii-check: ok (%d files)' % len(files))
    return 0


if __name__ == '__main__':
    sys.exit(main())

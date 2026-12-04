#!/usr/bin/env python3
"""Static test coverage of the standard library (roadmap CN91).

For every stdlib/*.fd module: the test files that import it (every .fd under
tests/ with `use <module>;`, `use <module>::*`, `use <module>::{..}`,
`use <module> {..}` or `use <module> as x`), its public functions (`pub fn`,
free and in impl blocks), and how many of those are called by at least one
of the tests that import it. A function counts as called when its name
appears in one of those tests as `name(`, `name::<` or `.name(` outside
comments and string literals: a static scan by name, so a call to another
module's function of the same name counts too (an upper bound).

Writes docs/stdlib/coverage.md (a table sorted by module, then the modules
with no test, then the largest modules where no test calls half of the
public functions) and build/stdlib-coverage.json (the same, as data).

usage: python3 scripts/stdlib-coverage.py [--root DIR] [--md PATH] [--json PATH]
"""

import argparse
import json
import os
import re
import sys

PUB_FN = re.compile(
    r'^\s*pub\s+(?:(?:async|comptime|interrupt|unsafe|const)\s+)*fn\s+([A-Za-z_]\w*)')
IMPL = re.compile(r'^\s*impl\b(?:\s*<[^>]*>)?\s+(?:([A-Za-z_]\w*)\s+for\s+)?([A-Za-z_]\w*)')
USE = re.compile(
    r'^\s*(?:pub\s+)?use\s+([A-Za-z_]\w*)\s*(?:;|\{|::\s*\*|::\s*\{|as\b)')

# A module imported under another name (scripts/check-stdlib.sh does the
# same): `use tls` is tls_windows or tls_unix by system, `use crypto_bind`
# is crypto_bind_unix off Windows.
ALIASES = {
    'tls_windows': 'tls',
    'tls_unix': 'tls',
    'crypto_bind_unix': 'crypto_bind',
}


def strip_code(text):
    """The text with // comments, /* */ comments and "..." strings blanked."""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == '/' and i + 1 < n and text[i + 1] == '/':
            j = text.find('\n', i)
            if j < 0:
                break
            i = j
            continue
        if c == '/' and i + 1 < n and text[i + 1] == '*':
            j = text.find('*/', i + 2)
            i = n if j < 0 else j + 2
            out.append(' ')
            continue
        if c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                if text[j] == '\\':
                    j += 1
                elif text[j] == '\n':
                    break
                j += 1
            out.append('""')
            i = j + 1
            continue
        if c == "'" and i + 2 < n and (text[i + 2] == "'" or
                                       (text[i + 1] == '\\' and i + 3 < n and text[i + 3] == "'")):
            # a character literal: '(' must not look like a call
            i += 3 if text[i + 2] == "'" else 4
            out.append("' '")
            continue
        out.append(c)
        i += 1
    return ''.join(out)


def module_pub_fns(path):
    """[(owner, name)]: owner is the impl's type, or '' for a free function."""
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            text = f.read()
    except OSError:
        return []
    fns = []
    depth = 0
    impl_owner = None
    impl_depth = 0
    for raw in strip_code(text).split('\n'):
        if depth == 0:
            m = IMPL.match(raw)
            if m and '{' in raw:
                impl_owner = m.group(2)
                impl_depth = 0
        m = PUB_FN.match(raw)
        if m:
            in_impl = impl_owner is not None and depth == impl_depth + 1
            if depth == 0 or in_impl:
                fns.append((impl_owner if in_impl else '', m.group(1)))
        depth += raw.count('{') - raw.count('}')
        if depth <= 0:
            depth = 0
            impl_owner = None
    return fns


def scan_tests(root):
    """{module: [test path]} and {test path: set of names called}."""
    imports = {}
    calls = {}
    call_re = re.compile(r'(?:\b|\.)([A-Za-z_]\w*)\s*(?:\(|::\s*<)')
    tests_dir = os.path.join(root, 'tests')
    for dirpath, dirnames, filenames in os.walk(tests_dir):
        dirnames.sort()
        for fn in sorted(filenames):
            if not fn.endswith('.fd'):
                continue
            path = os.path.join(dirpath, fn)
            rel = os.path.relpath(path, root).replace('\\', '/')
            try:
                with open(path, encoding='utf-8', errors='replace') as f:
                    text = f.read()
            except OSError:
                continue
            code = strip_code(text)
            mods = set()
            for line in code.split('\n'):
                m = USE.match(line)
                if m:
                    mods.add(m.group(1))
            # `core` is always loaded: every test file is one of its tests
            mods.add('core')
            for mod in mods:
                imports.setdefault(mod, []).append(rel)
            calls[rel] = set(call_re.findall(code))
    return imports, calls


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--root', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
    ap.add_argument('--md', default=None)
    ap.add_argument('--json', default=None)
    ap.add_argument('--top', type=int, default=10)
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    md_path = args.md or os.path.join(root, 'docs', 'stdlib', 'coverage.md')
    json_path = args.json or os.path.join(root, 'build', 'stdlib-coverage.json')

    stdlib = os.path.join(root, 'stdlib')
    modules = sorted(f[:-3] for f in os.listdir(stdlib) if f.endswith('.fd'))
    imports, calls = scan_tests(root)

    rows = []
    for mod in modules:
        fns = module_pub_fns(os.path.join(stdlib, mod + '.fd'))
        tests = sorted(set(imports.get(mod, []) + imports.get(ALIASES.get(mod, ''), [])))
        names = set()
        for t in tests:
            names |= calls.get(t, set())
        called = [f for f in fns if f[1] in names]
        uncalled = [f for f in fns if f[1] not in names]
        pct = (100.0 * len(called) / len(fns)) if fns else None
        rows.append({
            'module': mod,
            'tests': len(tests),
            'test_files': tests,
            'pub_fns': len(fns),
            'called': len(called),
            'percent': None if pct is None else round(pct, 1),
            'uncalled': ['%s::%s' % f if f[0] else f[1] for f in uncalled],
        })

    no_test = [r for r in rows if r['tests'] == 0]
    tested = [r for r in rows if r['tests'] > 0]
    under_half = sorted((r for r in rows if r['pub_fns'] and r['called'] * 2 < r['pub_fns']),
                        key=lambda r: (-r['pub_fns'], r['module']))
    no_test_big = sorted(no_test, key=lambda r: (-r['pub_fns'], r['module']))
    total_fns = sum(r['pub_fns'] for r in rows)
    total_called = sum(r['called'] for r in rows)
    summary = {
        'modules': len(rows),
        'modules_with_test': len(tested),
        'modules_without_test': len(no_test),
        'pub_fns': total_fns,
        'pub_fns_called': total_called,
        'percent': round(100.0 * total_called / total_fns, 1) if total_fns else None,
        'modules_under_half': len(under_half),
        'largest_under_half': [r['module'] for r in under_half[:args.top]],
        'largest_without_test': [r['module'] for r in no_test_big[:args.top]],
    }

    os.makedirs(os.path.dirname(json_path), exist_ok=True)
    with open(json_path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'summary': summary, 'modules': rows}, f, indent=1)
        f.write('\n')

    def pct_s(r):
        return '-' if r['percent'] is None else '%.1f%%' % r['percent']

    L = []
    L.append('# Standard library test coverage')
    L.append('')
    L.append('Generated by `python3 scripts/stdlib-coverage.py` (roadmap CN91); do not')
    L.append('edit by hand. A static scan: a module\'s tests are the files under `tests/`')
    L.append('that `use` it directly (every test file for `core`, which is always')
    L.append('loaded); a public function (`pub fn`, free or in an `impl`)')
    L.append('counts as called when one of those tests names it in a call (`name(`,')
    L.append('`.name(`, `name::<`) outside comments and strings. A call to another')
    L.append('module\'s function of the same name counts too, so the figures are an upper')
    L.append('bound; whether the tests pass on each backend is')
    L.append('`scripts/stdlib-backend-check.sh`\'s job. The same data as JSON:')
    L.append('`build/stdlib-coverage.json`.')
    L.append('')
    L.append('## Summary')
    L.append('')
    L.append('| | |')
    L.append('|---|---|')
    L.append('| Modules (`stdlib/*.fd`) | %d |' % summary['modules'])
    L.append('| Imported by at least one test | %d |' % summary['modules_with_test'])
    L.append('| Imported by no test | %d |' % summary['modules_without_test'])
    L.append('| Public functions | %d |' % total_fns)
    L.append('| Called by a test that imports the module | %d (%s%%) |' % (total_called, summary['percent']))
    L.append('| Modules where tests call under half the public functions | %d |' % len(under_half))
    L.append('')
    L.append('## Largest modules where no test calls half of the public functions')
    L.append('')
    L.append('| Module | Tests | Pub fns | Called | Percent |')
    L.append('|---|---:|---:|---:|---:|')
    for r in under_half[:args.top]:
        L.append('| %s | %d | %d | %d | %s |' % (r['module'], r['tests'], r['pub_fns'], r['called'], pct_s(r)))
    L.append('')
    L.append('## Modules no test imports (%d), largest first' % len(no_test))
    L.append('')
    L.append(', '.join('%s (%d)' % (r['module'], r['pub_fns']) for r in no_test_big) or 'none')
    L.append('')
    L.append('## Every module')
    L.append('')
    L.append('| Module | Tests | Pub fns | Called | Percent |')
    L.append('|---|---:|---:|---:|---:|')
    for r in rows:
        L.append('| %s | %d | %d | %d | %s |' % (r['module'], r['tests'], r['pub_fns'], r['called'], pct_s(r)))
    L.append('')
    os.makedirs(os.path.dirname(md_path), exist_ok=True)
    with open(md_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(L))

    print('stdlib coverage: %d modules, %d with a test, %d without; %d of %d public '
          'functions called (%s%%); %d modules under half'
          % (summary['modules'], summary['modules_with_test'], summary['modules_without_test'],
             total_called, total_fns, summary['percent'], len(under_half)))
    print('largest without a test: ' + ', '.join(
        '%s (%d)' % (r['module'], r['pub_fns']) for r in no_test_big[:args.top]))
    print('wrote %s and %s' % (os.path.relpath(md_path, root), os.path.relpath(json_path, root)))
    return 0


if __name__ == '__main__':
    sys.exit(main())

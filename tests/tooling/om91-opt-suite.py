#!/usr/bin/env python3
"""OM91: one first-class runner for optimization correctness tests.

The runner discovers the optimization corpus in tests/opt/corpus,
tests/opt/roots and tests/midend, assigns every file a layer and a kind, and
can either inventory the suite (--check, no compiler needed) or run it with a
fid binary.  A test may override inference with comments:

    //@ layer: reach|midend|c-backend|runtime|link
    //@ kind: positive|negative|mode-matrix
    //@ pass: <FID_IROPT_OFF value>     (as tests/midend uses)
    //@ needs-native: yes              no `fid run` lane: the interpreter
                                      does not do what the test needs

Positive tests must have an // Expected output: block, and may say
`// Expected exit: N` (0 unless said) for a program that ends in a panic.
Negative tests must carry `// expect-error:` or `//! error:`.  Mode-matrix
tests are run once in the interpreter and once per declared pass through
`fid emit` with FID_IROPT_OFF set (the interpreter does not run the
mid-end); output must not change.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from opt_gate_common import ROOT, find_fid, no_fid, expected_output, metadata, run, clean_text

DIRS = [('tests/opt/corpus', 'c-backend'), ('tests/opt/roots', 'reach'), ('tests/midend', 'midend')]
LAYERS = {'reach', 'midend', 'c-backend', 'runtime', 'link'}
KINDS = {'positive', 'negative', 'mode-matrix', 'structural'}
EXIT_LINE = re.compile(r'(?m)^//\s*Expected exit:\s*(-?\d+)\s*$')


def expected(path):
    """(text, exit status) a test must produce.

    opt_gate_common.expected_output reads every `// ` line after the
    expected-output marker, so an `// Expected exit: N` line under it lands
    in the text; it is taken out here and becomes the status to check."""
    text = expected_output(path)
    m = EXIT_LINE.search(path.read_text(encoding='utf-8', errors='replace'))
    code = int(m.group(1)) if m else 0
    if text is not None and m:
        text = re.sub(r'(?m)^Expected exit:\s*-?\d+\n?', '', text)
    return text, code


def discover():
    rows = []
    for d, default_layer in DIRS:
        for p in sorted((ROOT / d).glob('*.fd')) if (ROOT / d).exists() else []:
            md = metadata(p)
            layer = (md.get('layer', [default_layer])[0]).lower()
            default_kind = 'structural' if layer == 'reach' else ('mode-matrix' if md.get('pass') else 'positive')
            kind = (md.get('kind', [default_kind])[0]).lower()
            rows.append({'path': p, 'rel': str(p.relative_to(ROOT)), 'layer': layer, 'kind': kind, 'passes': md.get('pass', []),
                         'native': bool(md.get('needs-native'))})
    return rows


def inventory(rows, strict=False):
    bad = []
    counts = {}
    for r in rows:
        counts[(r['layer'], r['kind'])] = counts.get((r['layer'], r['kind']), 0) + 1
        if r['layer'] not in LAYERS:
            bad.append('%s: unknown layer %s' % (r['rel'], r['layer']))
        if r['kind'] not in KINDS:
            bad.append('%s: unknown kind %s' % (r['rel'], r['kind']))
        text = r['path'].read_text(encoding='utf-8', errors='replace')
        if r['kind'] not in ('negative', 'structural') and expected_output(r['path']) is None:
            bad.append('%s: no // Expected output: block' % r['rel'])
        if r['kind'] == 'negative' and 'expect-error:' not in text and '//! error:' not in text:
            bad.append('%s: negative test has no expect-error marker' % r['rel'])
    print('| layer | kind | tests |')
    print('|---|---|---:|')
    for (layer, kind), n in sorted(counts.items()):
        print('| %s | %s | %d |' % (layer, kind, n))
    print('total: %d optimization tests' % len(rows))
    if bad:
        for x in bad:
            print('FAIL ' + x)
        return 1
    if strict and not rows:
        print('FAIL no optimization tests discovered')
        return 1
    return 0


def run_rows(rows, fid, modes):
    failures = 0
    total = 0
    for r in rows:
        want, want_rc = expected(r['path'])
        if want is None:
            continue
        labels = [] if r['native'] else [('run', {})]
        if 'emit' in modes:
            labels.append(('emit', {}))
        for p in r['passes']:
            labels.append(('emit FID_IROPT_OFF=' + p, {'FID_IROPT_OFF': p}))
        for label, extra in labels:
            total += 1
            if label.startswith('emit') or 'FID_IROPT_OFF=' in label:
                suffix = ''.join(ch if ch.isalnum() else '_' for ch in label)
                exe = ROOT / 'build' / 'om91' / (r['path'].stem + '-' + suffix + '.exe')
                exe.parent.mkdir(parents=True, exist_ok=True)
                rc, out, err, _ = run([fid, 'emit', r['rel'], '-o', str(exe)], env=extra)
                if rc == 0:
                    rc, out, err, _ = run([exe], env=extra)
            else:
                rc, out, err, _ = run([fid, 'run', r['rel']], env=extra)
            ok = rc == want_rc and clean_text(out) == clean_text(want)
            print(('ok   ' if ok else 'FAIL ') + r['rel'] + ' ' + label)
            if not ok:
                failures += 1
                if err:
                    print('     ' + err.strip().splitlines()[-1][:180])
    print('om91-opt-suite: %d ok, %d failed' % (total - failures, failures))
    return 1 if failures else 0


def self_test():
    rows = discover()
    assert all(r['path'].suffix == '.fd' for r in rows)
    assert all(r['layer'] for r in rows)
    print('om91 selftest: PASS (%d files discovered)' % len(rows))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fid', default=None)
    ap.add_argument('--check', action='store_true', help='validate discovery and metadata only')
    ap.add_argument('--run', action='store_true', help='run discovered tests')
    ap.add_argument('--modes', default='run', help='comma-separated run,emit lanes')
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('files', nargs='*', help='optional subset of test files')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    rows = discover()
    if a.files:
        wanted = {str(Path(x)).replace(chr(92), '/') for x in a.files}
        rows = [r for r in rows if r['rel'].replace(chr(92), '/') in wanted or str(r['path']) in a.files]
    if a.check or not a.run:
        return inventory(rows, strict=True)
    fid = find_fid(a.fid)
    if no_fid(fid):
        return 0
    return run_rows(rows, fid, set(a.modes.split(',')))

if __name__ == '__main__':
    sys.exit(main())

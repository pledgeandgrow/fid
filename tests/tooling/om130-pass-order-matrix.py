#!/usr/bin/env python3
"""OM130: pass-interaction matrix over a semantic corpus.

Runs each selected test with no kill switch, each pass disabled alone, and
each selected pair disabled in both written orders (`a,b` and `b,a`). Every
configuration must preserve the test's expected output. A difference in
either order is a pass interaction; identical output for both written orders
also checks that the kill-switch parser itself is order insensitive. When the
compiler grows a real pass-order control this is the matrix it should plug
into.
"""
import argparse
import itertools
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from opt_gate_common import ROOT, EXE, find_fid, no_fid, run, expected_output, clean_text

DEFAULT_PASSES = ['fold', 'sccp', 'gvn', 'dce', 'dse', 'licm', 'inline', 'promote']


def configs(passes):
    yield 'default', ''
    for p in passes:
        yield 'off-' + p, p
    for a, b in itertools.combinations(passes, 2):
        yield 'off-%s+%s' % (a, b), a + ',' + b
        yield 'off-%s+%s' % (b, a), b + ',' + a


def run_case(fid, f, off, want, work, tag):
    env = {'FID_IROPT_OFF': off} if off else {}
    # The interpreter and the C path run no IR optimizer (see
    # docs/verification/kill-switches.md); emit is the behavior lane here.
    import re
    exe = work / (re.sub(r'[^A-Za-z0-9_.-]+', '_', tag) + EXE)
    rc, out, err, _ = run([fid, 'emit', f, '-o', str(exe)], env=env)
    if rc == 0 and exe.exists():
        rc, out, err, _ = run([exe])
    return rc == 0 and clean_text(out) == clean_text(want), rc, out, err


def self_test():
    xs = list(configs(['a', 'b']))
    assert ('off-a+b', 'a,b') in xs and ('off-b+a', 'b,a') in xs
    print('om130 selftest: PASS')
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='*')
    ap.add_argument('--fid')
    ap.add_argument('--passes', default=','.join(DEFAULT_PASSES))
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    fid = find_fid(a.fid)
    if no_fid(fid):
        return 0
    files = a.files or sorted(str(p) for p in (ROOT / 'tests/midend').glob('*.fd'))
    work = ROOT / 'build' / 'om130'
    work.mkdir(parents=True, exist_ok=True)
    passes = [x for x in a.passes.split(',') if x]
    bad = total = 0
    for f in files:
        p = Path(f)
        full = p if p.is_absolute() else ROOT / p
        want = expected_output(full)
        if want is None:
            continue
        file_bad = []
        for label, off in configs(passes):
            ok, rc, out, err = run_case(fid, str(full), off, want, work, full.stem + '-' + label)
            total += 1
            if not ok:
                file_bad.append((label, rc, err.strip().splitlines()[-1] if err.strip() else ''))
        if file_bad:
            bad += len(file_bad)
            print('FAIL %s' % f)
            for label, rc, err in file_bad[:8]:
                print('     %s rc=%d %s' % (label, rc, err[:130]))
        else:
            print('ok   %s (%d configurations)' % (f, 1 + len(passes) + len(passes) * (len(passes) - 1)))
    print('om130-pass-order-matrix: %d configurations, %d failures' % (total, bad))
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(main())

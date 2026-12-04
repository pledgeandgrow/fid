#!/usr/bin/env python3
"""OM121: consistency checks for the inspectable optimization pipeline.

`FID_IROPT_STATS=order` is supposed to show passes in first-run pipeline
order. This harness compares that mode with the ordinary timing-sorted stats
mode on the same input:

* both modes must report the same pass set;
* order mode must not duplicate a pass name;
* two separate order-mode runs must print the same sequence;
* pass rows must carry nonnegative call counts/timings.

That does not replace a declarative pipeline table, but it is the regression
gate for the inspection surface while the pipeline remains code-driven.
"""
import argparse
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from opt_gate_common import ROOT, find_fid, no_fid, run

ROW = re.compile(r'iropt:\s+pass\s+([^:\n]+):\s+(\d+)\s+ms\s*\((\d+)\s+calls?', re.I)


def pass_rows(text):
    rows = []
    for m in ROW.finditer(text):
        rows.append((m.group(1).strip(), int(m.group(2)), int(m.group(3))))
    return rows


def stats_for(fid, src, mode):
    env = {'FID_IROPT_STATS': mode}
    rc, out, err, _ = run([fid, 'opt', str(src)], env=env)
    return rc, pass_rows(out + '\n' + err), out + err


def check(fid, src):
    problems = []
    rc_o, ordered, text_o = stats_for(fid, src, 'order')
    rc_s, sorted_rows, text_s = stats_for(fid, src, '1')
    rc_o2, ordered2, _ = stats_for(fid, src, 'order')
    if rc_o != 0 or rc_s != 0 or rc_o2 != 0:
        problems.append('fid opt failed in one stats mode')
    names_o = [x[0] for x in ordered]
    names_s = [x[0] for x in sorted_rows]
    if set(names_o) != set(names_s):
        problems.append('order and sorted stats report different pass sets')
    if len(names_o) != len(set(names_o)):
        problems.append('order stats duplicate a pass name')
    if [x[0] for x in ordered2] != names_o:
        problems.append('first-run order differs across identical processes')
    if any(ms < 0 or calls < 0 for _, ms, calls in ordered + sorted_rows):
        problems.append('negative timing or call count in stats')
    if 'order they first ran' not in text_o:
        problems.append('order-mode explanatory header is missing')
    return problems, names_o


def self_test():
    sample = 'iropt: pass fold: 2 ms (3 calls)\niropt: pass dce: 1 ms (1 call)\n'
    rows = pass_rows(sample)
    assert rows == [('fold', 2, 3), ('dce', 1, 1)]
    print('om121 selftest: PASS')
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='*')
    ap.add_argument('--fid')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.files:
        a.files = sorted(str(p) for p in (ROOT / 'tests/midend').glob('*.fd'))[:3]
    fid = find_fid(a.fid)
    if no_fid(fid):
        return 0
    bad = 0
    for f in a.files:
        src = Path(f)
        if not src.is_absolute():
            src = ROOT / src
        problems, order = check(fid, src)
        if problems:
            bad += 1
            print('FAIL %s' % f)
            for p in problems:
                print('     ' + p)
        else:
            print('ok   %s: %d passes, stable first-run order' % (f, len(order)))
    print('om121-pipeline-check: ' + ('FAILED' if bad else 'PASS'))
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(main())

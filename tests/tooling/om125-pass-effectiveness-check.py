#!/usr/bin/env python3
"""OM125: every optimizer pass has a stable cost/benefit report.

Pass order, calls and instruction deltas must agree across fresh processes.
Wall time and sampled resident memory are measurements, so the gate validates
their domains rather than comparing their exact values. It also checks a
module-specialization pass with a real instruction delta and verifies that
instrumentation does not change optimized IR.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from opt_gate_common import ROOT, clean_text, find_fid, no_fid, run

ROW = re.compile(
    r'^iropt: pass\s+([^:\n]+):\s+(\d+) ms\s+'
    r'\((\d+) calls, -(\d+) \+(\d+) instructions, peak-rss=(-?\d+) bytes\)$',
    re.M,
)


def rows(text):
    return [(m.group(1).strip(), *(int(m.group(i)) for i in range(2, 7)))
            for m in ROW.finditer(clean_text(text))]


def opt(fid, source, extra_env=None):
    env = {'FID_IROPT_STATS': 'order'}
    if extra_env:
        env.update(extra_env)
    rc, out, err, _ = run([fid, 'opt', source], env=env)
    return rc, out, err, rows(err)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fid')
    ap.add_argument('files', nargs='*')
    args = ap.parse_args()
    fid = find_fid(args.fid)
    if no_fid(fid):
        return 0
    files = args.files or ['tests/midend/fold.fd', 'tests/midend/devirt.fd']
    bad = 0
    for name in files:
        source = str(ROOT / name)
        rc1, ir1, err1, first = opt(fid, source)
        rc2, ir2, err2, second = opt(fid, source)
        problems = []
        if rc1 != 0 or rc2 != 0:
            problems.append('fid opt failed')
        if not first:
            problems.append('no complete pass-effectiveness rows')
        old_style = re.findall(r'^iropt: pass .*$', clean_text(err1), re.M)
        if len(old_style) != len(first):
            problems.append('a pass row lacks deltas, timing or peak RSS')
        stable1 = [(n, calls, removed, added)
                   for n, ms, calls, removed, added, peak in first]
        stable2 = [(n, calls, removed, added)
                   for n, ms, calls, removed, added, peak in second]
        if stable1 != stable2:
            problems.append('pass order/calls/instruction deltas differ across processes')
        if any(ms < 0 or calls < 1 or peak == 0 or peak < -1
               for _, ms, calls, _, _, peak in first):
            problems.append('invalid timing, call count or resident-memory value')
        if (sys.platform.startswith(('linux', 'win', 'darwin')) and first
                and not any(peak > 0 for *_, peak in first)):
            problems.append('no supported desktop OS resident-memory sample succeeded')
        names = [row[0] for row in first]
        for required in ('midreach', 'inline', 'midend', 'dce', 'deadf'):
            if required not in names:
                problems.append('missing module/function pass: ' + required)
        if ir1 != ir2:
            problems.append('identical stats runs produced different optimized IR')
        rc_plain, plain_ir, plain_err, _ = run([fid, 'opt', source])
        if rc_plain != 0 or plain_ir != ir1:
            problems.append('measurement changed optimized IR')
        if 'peak-rss=' in plain_err:
            problems.append('measurement output appeared without FID_IROPT_STATS')
        if problems:
            bad += 1
            print('FAIL ' + name)
            for problem in problems:
                print('     ' + problem)
        else:
            changed = sum(removed + added for _, _, _, removed, added, _ in first)
            print(f'ok   {name}: {len(first)} complete rows, deterministic deltas '
                  f'({changed} instruction changes), valid per-pass peak RSS')

    # WP14's directed input makes the module-level `spec` pass clone a body.
    # This proves that module passes are measured, not just assigned zeroes.
    spec_source = str(ROOT / 'tests/bootstrap/test_midend_spec_hot.fd')
    rc, _, err, spec_rows = opt(fid, spec_source,
                                {'FID_IROPT_OFF': 'inline,inline2'})
    spec = next((row for row in spec_rows if row[0] == 'spec'), None)
    if rc != 0 or spec is None or spec[3] + spec[4] == 0:
        bad += 1
        print('FAIL module-level spec has no measured instruction delta')
        print(err[-2000:])
    else:
        print(f'ok   module spec: -{spec[3]} +{spec[4]} instructions, '
              f'{spec[1]} ms, peak-rss={spec[5]} bytes')
    print('om125-pass-effectiveness-check: ' + ('FAILED' if bad else 'PASS'))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())

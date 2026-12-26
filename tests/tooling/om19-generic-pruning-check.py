#!/usr/bin/env python3
"""OM19: prune dead generic instances before lowering and after C codegen."""
import argparse
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from opt_gate_common import ROOT, clean_text, find_fid, no_fid, run


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fid')
    args = parser.parse_args()
    fid = find_fid(args.fid)
    if no_fid(fid):
        return 0
    out = ROOT / 'build/om19'
    out.mkdir(parents=True, exist_ok=True)
    problems = []

    rc, stdout, stderr, _ = run(
        [fid, 'run', 'tests/tooling/om19_reach_unit.fd'], timeout=900)
    if rc != 0:
        problems.append('reach/lowering unit failed: ' + clean_text(stdout + stderr)[-2000:])
    else:
        print('ok   generic provenance does not root a dead instance during lowering')

    rc, _, report, _ = run(
        [fid, 'opt', 'tests/midend/generic_provenance.fd', '--generics'],
        env={'FID_IROPT_OFF': 'inline,inline2,spec,icf'})
    report = clean_text(report)
    provenance_patterns = [
        r'generic-instance name=om128_identity__i64 origin=om128_identity args=i64 .* state=kept',
        r'generic-instance name=om128_identity__str origin=om128_identity args=str .* state=kept',
        r'generic-instance name=Om128Box__get__i64 origin=Om128Box::get args=i64 .* state=kept',
        r'generic-instance name=om128_pruned__i64 origin=om128_pruned args=i64 .* state=pruned',
    ]
    if rc != 0:
        problems.append('generic provenance report failed: ' + report[-1000:])
    else:
        for pattern in provenance_patterns:
            if not re.search(pattern, report):
                problems.append('missing provenance row matching ' + pattern)
        if not problems:
            print('ok   live, method and dead monomorphized instances carry provenance')

    cases = [
        ('tests/midend/generic_provenance.fd',
         '7\nok\n9\n42\n12\ngeneric\n', 'om128_pruned__i64'),
        ('tests/bootstrap/test_generics.fd', '421002050', None),
    ]
    for source, expected, dead_name in cases:
        stem = Path(source).stem
        c_pruned = out / (stem + '.pruned.c')
        c_whole = out / (stem + '.whole.c')
        rc_p, cp, ep, _ = run([fid, 'dump-c', source])
        whole_env = {'FID_C_REACH': '0', 'FID_C_PRUNE': '0'}
        rc_w, cw, ew, _ = run([fid, 'dump-c', source], env=whole_env)
        if rc_p != 0 or rc_w != 0:
            problems.append(stem + ': dump-c failed: ' + clean_text(ep + ew)[-1000:])
            continue
        c_pruned.write_text(cp, encoding='utf-8', newline='\n')
        c_whole.write_text(cw, encoding='utf-8', newline='\n')
        if len(cp.encode()) >= len(cw.encode()):
            problems.append('%s: pruned C %d bytes is not smaller than whole C %d' %
                            (stem, len(cp.encode()), len(cw.encode())))
        else:
            print('ok   %s C: %d pruned vs %d whole bytes' %
                  (stem, len(cp.encode()), len(cw.encode())))
        if dead_name:
            if re.search(r'\b' + re.escape(dead_name) + r'\s*\(', cp):
                problems.append(stem + ': dead generic instance emitted in pruned C')
            if not re.search(r'\b' + re.escape(dead_name) + r'\s*\(', cw):
                problems.append(stem + ': unpruned control did not emit dead generic instance')

        outputs = []
        for mode, env in [('pruned', {}), ('whole', whole_env)]:
            exe = out / (stem + '.' + mode + '.exe')
            rc, so, se, _ = run(
                [fid, 'ccompile', source, '--cc-opt', '2', '-o', exe], env=env)
            if rc != 0:
                problems.append(stem + ' ' + mode + ': ccompile failed: ' + clean_text(so + se)[-1000:])
                outputs.append(None)
                continue
            rc_run, got, run_err, _ = run([exe], timeout=30)
            outputs.append((rc_run, clean_text(got), clean_text(run_err)))
        if outputs[0] is not None and outputs[1] is not None:
            if outputs[0] != outputs[1]:
                problems.append(stem + ': pruned/whole behavior differs: %r vs %r' % tuple(outputs))
            elif outputs[0][0] != 0 or outputs[0][1] != expected:
                problems.append(stem + ': unexpected behavior %r, want stdout %r' %
                                (outputs[0], expected))
            else:
                print('ok   ' + stem + ': pruned and whole executables agree')

    for problem in problems:
        print('FAIL ' + problem)
    print('om19-generic-pruning-check: ' + ('FAILED' if problems else 'PASS'))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""OM94: isolate which optimization layer first miscompiles a program.

Given one failing .fd program, the command builds it in a matrix of C-path
configurations: whole compilation, pruning, linker GC, the C mid-end, size
mode and selected individual iropt kill switches.  stdout and exit status are
compared with the unoptimized whole build.  The first bad configuration is
reported and a reproduction bundle (source, command matrix, logs and outputs)
is written.

    python3 tests/tooling/om94-miscompile-triage.py program.fd \
        --fid build/r14/fid.exe --out build/om94-program

`--passes a,b` selects the FID_C_IROPT=1/FID_IROPT_OFF=<pass> rows; the default is a directed dozen of the documented kill switches.  The harness does not assume a
particular failure: the reference row itself must first reproduce the expected
output block when one exists; without a block rows are compared with the
whole-build behavior byte for byte.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from opt_gate_common import ROOT, EXE, find_fid, no_fid, expected_output, run, clean_text, write, program_stem

BASE_ROWS = [
    ('whole', {'FID_C_PRUNE': '0', 'FID_C_GC': '0'}),
    ('prune', {'FID_C_GC': '0'}),
    ('linker-gc', {}),
    ('c-iropt', {'FID_C_IROPT': '1'}),
    ('size', {}),
    ('register-all-fallback', {'FID_C_REGISTER_ALL': '1'}),
]


def compile_and_run(fid, src, tag, env_extra, tmp, timeout):
    exe = tmp / (tag + EXE)
    env = dict(env_extra)
    if tag == 'size':
        args = [fid, 'ccompile', str(src), '--size', '-o', str(exe)]
    else:
        args = [fid, 'ccompile', str(src), '-o', str(exe)]
    brc, bout, berr, bms = run(args, env=env, timeout=timeout)
    row = {'tag': tag, 'build_rc': brc, 'build_ms': bms, 'build_stdout': bout, 'build_stderr': berr,
           'env': env_extra, 'run_rc': None, 'stdout': '', 'stderr': ''}
    if brc == 0 and exe.exists():
        rrc, rout, rerr, rms = run([exe], timeout=timeout)
        row.update(run_rc=rrc, stdout=rout, stderr=rerr, run_ms=rms)
    return row


def behavior(row):
    return row['run_rc'], clean_text(row['stdout'])


def triage(fid, src, passes, outdir, timeout):
    tmp = outdir / 'work'
    tmp.mkdir(parents=True, exist_ok=True)
    rows = []
    matrix = list(BASE_ROWS)
    matrix += [('pass-off-' + p, {'FID_C_IROPT': '1', 'FID_IROPT_OFF': p}) for p in passes]
    for tag, env in matrix:
        rows.append(compile_and_run(fid, src, tag, env, tmp, timeout))
    ref = rows[0]
    ref_behavior = behavior(ref)
    want = expected_output(src)
    reference_note = 'whole-build behavior'
    if want is not None:
        reference_note = 'expected-output block'
        if clean_text(want) != clean_text(ref['stdout']) or ref['run_rc'] != 0:
            return rows, None, 'reference whole build does not satisfy the expected-output block'
    first_bad = None
    for row in rows[1:]:
        bad = row['build_rc'] != 0 or behavior(row) != ref_behavior
        if bad:
            first_bad = row
            break
    return rows, first_bad, reference_note


def write_bundle(outdir, src, rows, verdict):
    logs = outdir / 'logs'
    logs.mkdir(parents=True, exist_ok=True)
    (outdir / 'source.fd').write_text(Path(src).read_text(encoding='utf-8', errors='replace'), encoding='utf-8')
    summary = []
    for r in rows:
        tag = r['tag']
        write(logs / (tag + '.build.out'), r['build_stdout'])
        write(logs / (tag + '.build.err'), r['build_stderr'])
        write(logs / (tag + '.stdout'), r['stdout'])
        write(logs / (tag + '.stderr'), r['stderr'])
        summary.append({'tag': tag, 'env': r['env'], 'build_rc': r['build_rc'], 'run_rc': r['run_rc']})
    write(outdir / 'matrix.json', json.dumps(summary, indent=2) + '\n')
    write(outdir / 'VERDICT.txt', verdict + '\n')


def self_test():
    rows = [{'run_rc': 0, 'stdout': 'x\n'}, {'run_rc': 0, 'stdout': 'x\n'}, {'run_rc': 0, 'stdout': 'y\n'}]
    assert behavior(rows[0]) == behavior(rows[1])
    assert behavior(rows[0]) != behavior(rows[2])
    print('om94 selftest: PASS')
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('program', nargs='?')
    ap.add_argument('--fid')
    ap.add_argument('--out')
    ap.add_argument('--passes', default='fold,sccp,gvn,dce,dse,licm,inline,promote,deadf,envtrim,spec,devirt')
    ap.add_argument('--timeout', type=int, default=180)
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.program:
        ap.error('program.fd is required')
    fid = find_fid(a.fid)
    if no_fid(fid):
        return 0
    src = Path(a.program)
    if not src.is_absolute():
        src = ROOT / src
    outdir = Path(a.out) if a.out else ROOT / 'build' / ('om94-' + program_stem(src))
    if not outdir.is_absolute():
        outdir = ROOT / outdir
    passes = [x for x in a.passes.split(',') if x]
    rows, bad, note = triage(fid, src, passes, outdir, a.timeout)
    if isinstance(note, str) and note.startswith('reference whole build does not'):
        verdict = note
    elif bad is None:
        verdict = 'no behavior difference found; every enabled configuration matches ' + note
    else:
        verdict = 'first bad configuration: %s (build rc %s, run rc %s)' % (bad['tag'], bad['build_rc'], bad['run_rc'])
    write_bundle(outdir, src, rows, verdict)
    print(verdict)
    print('reproduction bundle: ' + str(outdir))
    return 1 if bad is not None else 0

if __name__ == '__main__':
    sys.exit(main())

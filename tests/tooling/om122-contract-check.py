#!/usr/bin/env python3
"""OM122: declared and enforced invariants at IR optimizer pass boundaries."""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from opt_gate_common import ROOT, find_fid, no_fid, run

FUNCTION = 'values,cfg,terminators,memory-types'
MODULE = FUNCTION + ',call-arity'
ROW = re.compile(
    r'^pipeline-pass\s+(\d+)\s+(\S+)\s+scope=(module|function)\s+'
    r'repeat=(\S+)\s+requires=([\w,-]+)\s+preserves=([\w,-]+)$', re.M)
MID_ROW = re.compile(
    r'^pipeline-midend\s+(\d+)\s+(\S+)\s+scope=function\s+'
    r'repeat=(\S+)\s+requires=([\w,-]+)\s+preserves=([\w,-]+)$', re.M)


def check_rows(text, backend):
    problems = []
    rows = ROW.findall(text)
    if not rows:
        return ['%s has no pipeline-pass rows' % backend]
    for line in text.splitlines():
        if line.startswith('pipeline-pass ') and not ROW.match(line):
            problems.append('%s has a malformed contract row: %s' % (backend, line))
    for n, name, scope, repeat, requires, preserves in rows:
        expected = MODULE if scope == 'module' else FUNCTION
        if requires != expected or preserves != expected:
            problems.append('%s/%s has the wrong %s contract' % (backend, name, scope))
        if int(n) < 1 or not repeat:
            problems.append('%s/%s lacks order or repetition metadata' % (backend, name))
    for line in text.splitlines():
        if not line.startswith('pipeline-midend '):
            continue
        match = MID_ROW.match(line)
        if not match:
            problems.append('%s has a malformed midend contract row: %s' % (backend, line))
        elif match.group(4) != FUNCTION or match.group(5) != FUNCTION:
            problems.append('%s/%s lacks the function contract' % (backend, match.group(2)))
    return problems


def check_sources():
    iropt = (ROOT / 'compiler/iropt.fd').read_text(encoding='utf-8')
    verifier = (ROOT / 'compiler/irverify.fd').read_text(encoding='utf-8')
    problems = []
    if 'before iropt pipeline requires=' not in iropt:
        problems.append('the pipeline input boundary is not verified')
    if iropt.find('before iropt pipeline requires=') > iropt.find('iro_verify_each(module, "midreach")'):
        problems.append('input verification does not precede the first pipeline step')
    for invariant in ('values', 'cfg', 'terminators', 'memory-types', 'call-arity'):
        if 'stage, "%s", ' % invariant not in verifier:
            problems.append('no verifier diagnostic is classified as %s' % invariant)
    if 'invariant " + invariant + ": ' not in verifier:
        problems.append('verifier diagnostics do not print their invariant')
    return problems


def self_test():
    row = ('pipeline-pass 1 midreach scope=module repeat=1/module '
           'requires=%s preserves=%s\n' % (MODULE, MODULE))
    assert not check_rows(row, 'selftest')
    assert check_rows(row.replace(MODULE, FUNCTION), 'selftest')
    mid = ('pipeline-midend 1 sra scope=function repeat=1/function '
           'requires=%s preserves=%s\n' % (FUNCTION, FUNCTION))
    assert not check_rows(row + mid, 'selftest')
    print('om122 selftest: PASS')
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fid')
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    problems = check_sources()
    fid = find_fid(args.fid)
    if no_fid(fid):
        return 1 if problems else 0
    src = ROOT / 'tests/bootstrap/hello.fd'
    for backend, extra in (
            ('native', {}), ('pe', {'FID_PE_RULES': '1'}),
            ('c', {'FID_C_IROPT': '1'}), ('wasm', {})):
        rc, out, err, _ = run([fid, 'explain', str(src), '--pipeline', backend], env=extra)
        text = out + '\n' + err
        if rc != 0:
            problems.append('%s pipeline report exited %d' % (backend, rc))
        else:
            problems.extend(check_rows(text, backend))
        print('ok   %s: required/preserved contracts inspected' % backend)

    clean_env = {'FID_VERIFY': 'each', 'FID_VERIFY_INJECT': ''}
    rc, out, err, _ = run([fid, 'opt', str(src)], env=clean_env)
    if rc != 0:
        problems.append('clean input/output boundary verification failed: ' + out + err)
    else:
        print('ok   pipeline input and clean pass outputs verify')

    injected_env = {'FID_VERIFY': 'each', 'FID_VERIFY_INJECT': 'midend'}
    rc, out, err, _ = run([fid, 'opt', str(src)], env=injected_env)
    text = out + '\n' + err
    for needle in ('after iropt pass midend', 'invariant values',
                   'requires=' + FUNCTION, 'preserves=' + FUNCTION):
        if rc == 0 or needle not in text:
            problems.append('injected violation lacks %r (exit %d)' % (needle, rc))
    if rc != 0 and not problems:
        print('ok   injected violation names pass, invariant and contract')

    for problem in problems:
        print('FAIL ' + problem)
    print('om122-contract-check: ' + ('FAILED' if problems else 'PASS'))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())

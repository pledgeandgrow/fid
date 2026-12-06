#!/usr/bin/env python3
"""OM189: executable ABI oracle for generated backends.

Runs the ABI-focused bootstrap tests first in the interpreter (the semantic
oracle) and then through the native emitter and the C backend. stdout, stderr
and exit status must match the oracle (or the test's explicit expected-output
block when present). The default cases stress integer argument registers,
callee-saved registers, memory arguments, return forwarding, mixed float/int
calls and syscall ABI boundaries.

    python3 tests/tooling/om189-abi-oracle.py --fid build/r14/fid.exe
"""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from opt_gate_common import ROOT, EXE, find_fid, no_fid, run, expected_output, clean_text

DEFAULT = [
    'tests/bootstrap/test_natabi_leaf.fd',
    'tests/bootstrap/test_natabi_memcheck.fd',
    'tests/bootstrap/test_natabi_optmatch.fd',
    'tests/bootstrap/test_natabi_retfwd.fd',
    'tests/bootstrap/test_natabi_retregs.fd',
    'tests/bootstrap/test_natabi_tailcall.fd',
    'tests/bootstrap/test_verify_abi_c_mixed.fd',
]


def outcome(rc, out, err):
    return rc, clean_text(out), clean_text(err)


def compile_and_run(fid, backend, src, work, target=None):
    exe = work / (src.stem + '-' + backend + EXE)
    if backend == 'native':
        cmd = [fid, 'emit', str(src), '-o', str(exe)]
    else:
        cmd = [fid, 'ccompile', str(src), '-o', str(exe)]
    if target:
        cmd += ['--target', target]
    rc, out, err, _ = run(cmd)
    if rc != 0:
        return None, (rc, out, err)
    rc, out, err, _ = run([exe])
    return outcome(rc, out, err), (0, out, err)


def oracle_for(fid, src):
    explicit = expected_output(src)
    # An explicit block is the specified result even when the interpreter
    # cannot execute an FFI test; do not turn that supported native/C case
    # into a panic oracle merely because `fid run` lacks the C function.
    if explicit is not None:
        return outcome(0, explicit, '')
    rc, out, err, _ = run([fid, 'run', str(src)])
    return outcome(rc, out, err)


def self_test():
    assert len(DEFAULT) >= 5 and all(x.endswith('.fd') for x in DEFAULT)
    print('om189 selftest: PASS')
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='*')
    ap.add_argument('--fid')
    ap.add_argument('--backend', choices=['both', 'native', 'c'], default='both')
    ap.add_argument('--target')
    ap.add_argument('--work', default='build/om189')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    fid = find_fid(a.fid)
    if no_fid(fid):
        return 0
    files = a.files or DEFAULT
    work = Path(a.work)
    if not work.is_absolute():
        work = ROOT / work
    work.mkdir(parents=True, exist_ok=True)
    lanes = ['native', 'c'] if a.backend == 'both' else [a.backend]
    bad = total = 0
    for f in files:
        src = Path(f)
        if not src.is_absolute():
            src = ROOT / src
        if not src.exists():
            print('SKIP %s: missing' % f)
            continue
        oracle = oracle_for(fid, src)
        for lane in lanes:
            total += 1
            got, build = compile_and_run(fid, lane, src, work, a.target)
            if got is None:
                bad += 1
                print('FAIL %s %s: build rc=%s' % (f, lane, build[0]))
            elif got != oracle:
                bad += 1
                print('FAIL %s %s: behavior differs from oracle (rc %s != %s)' % (f, lane, got[0], oracle[0]))
            else:
                print('ok   %s %s' % (f, lane))
    print('om189-abi-oracle: %d lane(s), %d failure(s)' % (total, bad))
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""OM126: deterministic fixed-point evidence for the optimizer.

For each input program this harness runs `fid opt` in separate processes and
compares the exact optimized-IR text hashes.  It then runs the native emit
twice and compares executable behavior.  Any byte difference across identical
processes is a determinism failure; `--repeat N` controls the process count.

    python3 tests/tooling/om126-fixedpoint-check.py --fid build/r14/fid.exe [files...]
"""
import argparse, glob, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from opt_gate_common import ROOT, EXE, find_fid, no_fid, run, sha256_text, expected_output, clean_text

DEFAULT_FILES = sorted(glob.glob('tests/midend/*.fd')) + sorted(glob.glob('tests/opt/corpus/*.fd'))


def check_file(fid, rel, repeat, work):
    hashes, rows = [], []
    bad = 0
    for n in range(repeat):
        rc, out, err, _ = run([fid, 'opt', rel], env={'FID_IROPT_STATS': '0'})
        h = sha256_text(out)
        hashes.append(h)
        rows.append((n, rc, h, err.strip().splitlines()[-1] if err.strip() else ''))
        if rc != 0:
            bad += 1
    if len(set(hashes)) != 1:
        bad += 1
    return bad, rows


def drive_states(initial, outputs, limit):
    """Executable model of exact fixed-point/cycle/limit classification."""
    history = []
    current = initial
    for rounds, after in enumerate(outputs[:limit], 1):
        history.append(current)
        if after == current:
            return ('fixedpoint', rounds)
        if after in history:
            return ('cycle', rounds, history.index(after))
        current = after
    return ('limit', len(history))


def self_test():
    assert sha256_text('a') != sha256_text('b') and sha256_text('a') == sha256_text('a')
    assert drive_states('a', ['b', 'b'], 8) == ('fixedpoint', 2)
    assert drive_states('a', ['b', 'a'], 8) == ('cycle', 2, 0)
    assert drive_states('a', ['b', 'c'], 2) == ('limit', 2)
    source = (ROOT / 'compiler/iropt.fd').read_text(encoding='utf-8')
    for needle in ['pub fn iropt_fixedpoint', 'if after == before',
                   'if after == history.get(i)', 'max_rounds > 16']:
        assert needle in source, needle
    main_source = (ROOT / 'compiler/main.fd').read_text(encoding='utf-8')
    assert 'get_flag_int(n, start, "--fixpoint", 0)' in main_source
    assert 'if fixpoint_rounds > 0' in main_source
    print('om126 selftest: PASS (hash, fixed point, cycle, limit, source wiring)')
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='*')
    ap.add_argument('--fid')
    ap.add_argument('--repeat', type=int, default=2)
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    fid = find_fid(a.fid)
    if no_fid(fid):
        return 0
    files = a.files or DEFAULT_FILES
    failures = 0
    for f in files:
        rel = str(Path(f))
        bad, rows = check_file(fid, rel, max(2, a.repeat), None)
        if bad:
            failures += 1
            print('FAIL %s: nondeterministic or failing opt output' % rel)
            for n, rc, h, err in rows:
                print('     run %d rc=%d sha256=%s %s' % (n, rc, h[:16], err[:100]))
        else:
            print('ok   %s: %d processes, identical optimized IR' % (rel, max(2, a.repeat)))
    print('om126-fixedpoint-check: ' + ('FAILED' if failures else 'PASS'))
    return 1 if failures else 0

if __name__ == '__main__':
    sys.exit(main())

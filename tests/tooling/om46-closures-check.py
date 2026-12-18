#!/usr/bin/env python3
"""om46-closures-check.py — optimisation-roadmap OM46: process, filesystem
and environment support are split.

codegen_c.fd writes each of these parts of the runtime only when a live
function calls or references one of its builtins (g_c_file, g_c_env,
g_c_proc, g_c_sig, g_c_mmap: tests/tooling/om50-detection-check.py checks
that each probe switches its gate on). This check is the other half: what a
program that uses one of them carries. For hello and each probe it lists
the functions of the five families the generated C defines, and fails when

  - a program has a function of a family it does not use, or
  - hello (tests/bootstrap/hello.fd), which uses none, has any of them.

  python3 tests/tooling/om46-closures-check.py
  FID=<compiler> python3 tests/tooling/om46-closures-check.py

Exit 1 on a finding, 0 with "om46-closures-check: PASS".
"""
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROBE_DIR = ROOT / 'tests' / 'tooling' / 'om50'
HELLO = ROOT / 'tests' / 'bootstrap' / 'hello.fd'

# A definition in the generated C: a type, a name, a parameter list and a
# brace (a prototype ends with a semicolon and does not count).
DEF = re.compile(r'^(?:[A-Za-z_][A-Za-z0-9_]*[ *+]+)+([A-Za-z_][A-Za-z0-9_]*)\s*\([^;{}]*\)\s*\{', re.M)

FAMILIES = [
    ('file', lambda n: n.startswith('p_file_')),
    ('env', lambda n: n == 'p_getenv'),
    ('process', lambda n: n.startswith(('p_process_', 'fid_proc_', '__p_child_'))),
    ('signal', lambda n: n.startswith('p_signal_')),
    ('mmap', lambda n: n.startswith('p_mmap_') or n in ('p_munmap', 'p_msync')),
]
PROGRAMS = [
    ('hello', HELLO, None),
    ('file only', PROBE_DIR / 'om50_file.fd', 'file'),
    ('env only', PROBE_DIR / 'om50_env.fd', 'env'),
    ('process only', PROBE_DIR / 'om50_proc.fd', 'process'),
    ('signal only', PROBE_DIR / 'om50_sig.fd', 'signal'),
    ('mmap only', PROBE_DIR / 'om50_mmap.fd', 'mmap'),
]


def main():
    fid = Path(os.environ.get('FID', 'release/fid.exe'))
    if not fid.is_absolute():
        fid = ROOT / fid
    if not fid.exists():
        print('SKIP: no compiler at %s (set FID=)' % fid)
        return 0
    env = dict(os.environ, FID_HOME=str(ROOT))
    print('%-14s %9s  %s' % ('program', 'C bytes', '  '.join('%7s' % f[0] for f in FAMILIES)))
    bad = 0
    for label, src, own in PROGRAMS:
        r = subprocess.run([str(fid), 'dump-c', str(src), '--no-cache'], cwd=str(ROOT), env=env,
                           text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        if r.returncode != 0:
            print('FAIL %s: dump-c exit %d' % (label, r.returncode))
            bad += 1
            continue
        names = set(DEF.findall(r.stdout))
        counts = {name: sum(1 for n in names if pred(n)) for name, pred in FAMILIES}
        print('%-14s %9d  %s' % (label, len(r.stdout), '  '.join('%7d' % counts[f[0]] for f in FAMILIES)))
        for name, n in counts.items():
            if n > 0 and name != own:
                print('FAIL %s carries %d function(s) of the %s part' % (label, n, name))
                bad += 1
        if own and counts[own] == 0:
            print('FAIL %s has no function of the %s part' % (label, own))
            bad += 1
    if bad:
        print('FAIL: %d problem(s)' % bad)
        return 1
    print('om46-closures-check: PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())

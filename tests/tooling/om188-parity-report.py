#!/usr/bin/env python3
"""om188-parity-report.py — optimisation-roadmap OM188: what the mid-end
does on the C path compared with the native path, per program.

For each program of the corpus (tests/opt/corpus/*.fd and
tests/midend/*.fd, or the files given), the mid-end runs twice:
  C       `FID_C_IROPT=1 FID_IROPT_STATS=1 fid dump-c <file>`
  native  `FID_IROPT_STATS=1 fid emit <file> -o <exe>`
and the `iropt: <pass> <n>, ...` lines of each are read into pass -> count
(functions each pass changed). A pass that changed a different number of
functions on the two paths is a parity difference. Then the final size on
each path: the object the C compiles to ($CC -O2 -c) and the native
executable, for scale (the native one holds its runtime).

A difference listed in tests/opt/parity-notes.txt ("<program> <pass>
<reason>", one per line; `*` for any program) is intentional and shown
with its reason; any other is reported as unexplained.

    python3 tests/tooling/om188-parity-report.py [--fid release/fid.exe]
        [--md build/om188-parity.md] [--check] [files ...]
--check exits 1 on an unexplained difference.
"""
import argparse
import glob
import os
import re
import subprocess
import sys
import tempfile

NOTES = 'tests/opt/parity-notes.txt'


def stats(text):
    """pass -> count, from every `iropt:` line of `text`."""
    out = {}
    for line in text.splitlines():
        if not line.startswith('iropt:'):
            continue
        body = line[len('iropt:'):]
        body = re.sub(r'\bfunctions changed\b|\bcalls\b|\bquiet functions\b', '', body)
        for part in body.split(','):
            m = re.match(r'\s*([A-Za-z][A-Za-z0-9 ]*?)\s+(\d+)\b', part)
            if m:
                name = m.group(1).strip().replace(' ', '-')
                out[name] = out.get(name, 0) + int(m.group(2))
    return out


def run(cmd, env_extra):
    env = dict(os.environ)
    env.update(env_extra)
    p = subprocess.run(cmd, env=env, capture_output=True, text=True, errors='replace')
    return p.returncode, p.stdout, p.stderr


def notes():
    n = {}
    if os.path.exists(NOTES):
        for line in open(NOTES, encoding='utf-8'):
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            f = line.split(None, 2)
            if len(f) == 3:
                n[(f[0], f[1])] = f[2]
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fid', default=os.environ.get('FID', 'release/fid.exe'))
    ap.add_argument('--cc', default=os.environ.get('CC', 'zig cc'))
    ap.add_argument('--md')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('files', nargs='*')
    a = ap.parse_args()
    if not os.path.exists(a.fid):
        print('SKIP: no compiler at %s (--fid)' % a.fid)
        return 0
    files = a.files or sorted(glob.glob('tests/opt/corpus/*.fd')) + sorted(glob.glob('tests/midend/*.fd'))
    known = notes()
    tmp = tempfile.mkdtemp(prefix='om188-')
    exe_ext = '.exe' if os.name == 'nt' else ''
    rows, diffs, unexplained = [], [], 0
    for f in files:
        prog = os.path.splitext(os.path.basename(f))[0]
        cfile = os.path.join(tmp, prog + '.c')
        rc_c, c_out, c_err = run([a.fid, 'dump-c', f], {'FID_C_IROPT': '1', 'FID_IROPT_STATS': '1'})
        exe = os.path.join(tmp, prog + exe_ext)
        rc_n, n_out, n_err = run([a.fid, 'emit', f, '-o', exe], {'FID_IROPT_STATS': '1'})
        if rc_c != 0 or rc_n != 0:
            rows.append((prog, 'build failed (C %d, native %d)' % (rc_c, rc_n), '', ''))
            continue
        cs, ns = stats(c_err + c_out[:0]), stats(n_err + n_out)
        # sizes
        obj_bytes = ''
        open(cfile, 'w', encoding='utf-8').write(c_out)
        obj = os.path.join(tmp, prog + '.o')
        cc = a.cc.split() + ['-O2', '-w', '-c', cfile, '-o', obj]
        if subprocess.run(cc, capture_output=True).returncode == 0 and os.path.exists(obj):
            obj_bytes = str(os.path.getsize(obj))
        exe_bytes = str(os.path.getsize(exe)) if os.path.exists(exe) else ''
        nd = 0
        for p in sorted(set(cs) | set(ns)):
            c, n = cs.get(p, 0), ns.get(p, 0)
            if c == n:
                continue
            nd += 1
            why = known.get((prog, p)) or known.get(('*', p))
            if not why:
                unexplained += 1
            diffs.append((prog, p, c, n, why or 'UNEXPLAINED'))
        rows.append((prog, '%d passes, %d differ' % (len(set(cs) | set(ns)), nd), obj_bytes, exe_bytes))
    out = ['# C/native mid-end parity (OM188)', '',
           'Compiler: `%s`; programs: %d. A pass count is the number of functions the pass changed.' % (a.fid, len(files)), '',
           '| program | passes | C object bytes | native exe bytes |', '|---|---|---|---|']
    out += ['| %s | %s | %s | %s |' % r for r in rows]
    out += ['', '| program | pass | C | native | note |', '|---|---|---|---|---|']
    out += ['| %s | %s | %d | %d | %s |' % d for d in diffs]
    out += ['', '%d differences, %d unexplained (explain one in %s)' % (len(diffs), unexplained, NOTES)]
    text = '\n'.join(out) + '\n'
    if a.md:
        os.makedirs(os.path.dirname(a.md) or '.', exist_ok=True)
        open(a.md, 'w', encoding='utf-8').write(text)
        print('wrote', a.md)
    print(text)
    if a.check and unexplained:
        return 1
    return 0


sys.exit(main())

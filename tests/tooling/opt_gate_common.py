"""Shared helpers for the optimisation-roadmap tooling gates.

The gates are deliberately ordinary subprocess harnesses: they work with any
fid binary supplied by --fid/FID and keep compiler-path logic out of the
assertions themselves.  Only Python's standard library is used.
"""
import hashlib
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXE = '.exe' if os.name == 'nt' else ''


def find_fid(value=None):
    cand = value or os.environ.get('FID') or 'release/fid.exe'
    p = Path(cand)
    if not p.is_absolute():
        p = ROOT / p
    return p


def run(argv, env=None, cwd=ROOT, timeout=180):
    """Run argv, returning (rc, stdout, stderr, milliseconds)."""
    e = os.environ.copy()
    if env:
        e.update({k: v for k, v in env.items() if v is not None})
    t0 = time.perf_counter()
    try:
        p = subprocess.run([str(x) for x in argv], cwd=str(cwd), env=e,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True, errors='replace', timeout=timeout)
        ms = int((time.perf_counter() - t0) * 1000)
        return p.returncode, p.stdout, p.stderr, ms
    except subprocess.TimeoutExpired as x:
        ms = int((time.perf_counter() - t0) * 1000)
        return 124, x.stdout or '', (x.stderr or '') + '\n<timeout>\n', ms


def clean_text(s):
    return s.replace('\r\n', '\n').replace('\r', '\n')


def expected_output(path):
    """The // Expected output: block of a .fd test, or None."""
    lines = Path(path).read_text(encoding='utf-8', errors='replace').splitlines()
    out, on = [], False
    for line in lines:
        if line.startswith('// Expected output:'):
            on = True
            continue
        if on and line.startswith('// '):
            out.append(line[3:])
            continue
        if on:
            break
    return '\n'.join(out) + ('\n' if out else '') if on else None


def metadata(path):
    """//@ key: value lines of a test, lower-case key -> value list."""
    out = {}
    for line in Path(path).read_text(encoding='utf-8', errors='replace').splitlines()[:80]:
        m = re.match(r'//@\s*([A-Za-z0-9_-]+)\s*:\s*(.*?)\s*$', line)
        if m:
            out.setdefault(m.group(1).lower(), []).append(m.group(2))
    return out


def sha256_text(s):
    return hashlib.sha256(s.encode('utf-8', errors='replace')).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')


def program_stem(path):
    return re.sub(r'[^A-Za-z0-9_.-]+', '_', Path(path).stem)


def fail(msg):
    print('FAIL ' + msg)
    return 1


def no_fid(fid):
    if not Path(fid).exists():
        print('SKIP: no compiler at %s (set FID or pass --fid)' % fid)
        return True
    return False


def parse_expected_or_die(path):
    want = expected_output(path)
    if want is None:
        raise ValueError('%s has no // Expected output: block' % path)
    return clean_text(want)


def behavior_matches(got, want, rc=0):
    return rc == 0 and clean_text(got) == clean_text(want)

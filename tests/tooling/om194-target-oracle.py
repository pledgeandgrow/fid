#!/usr/bin/env python3
"""OM194: cross-target semantic oracle runner.

Builds a program for one or more non-host targets and compares target stdout,
stderr and exit status with the host interpreter oracle (or an explicit
// Expected output: block). qemu-user is used for Linux targets and node plus
scripts/wasm-run.mjs for wasm32-wasi. Missing runners are reported as SKIP,
not as passes.

    python3 tests/tooling/om194-target-oracle.py \
        --targets aarch64-linux,riscv64-linux,wasm32-wasi tests/bootstrap/hello.fd
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from opt_gate_common import ROOT, find_fid, no_fid, run, expected_output, clean_text

RUNNERS = {
    'x86_64-linux': ('qemu-x86_64', []),
    'aarch64-linux': ('qemu-aarch64', []),
    'riscv64-linux': ('qemu-riscv64', []),
    'wasm32-wasi': ('node', ['scripts/wasm-run.mjs']),
}


def outcome(rc, out, err):
    return rc, clean_text(out), clean_text(err)


def target_build(fid, src, target, out):
    suffix = '.wasm' if target == 'wasm32-wasi' else ''
    backend = 'emit' if target in ('x86_64-linux', 'aarch64-linux', 'riscv64-linux') else 'ccompile'
    cmd = [fid, backend, str(src), '--target', target, '-o', str(out) + suffix]
    rc, so, se, _ = run(cmd)
    return rc, so, se, Path(str(out) + suffix)


def runner_for(target):
    if target not in RUNNERS:
        return None
    exe, prefix = RUNNERS[target]
    if shutil.which(exe) is not None:
        return [exe] + prefix
    # A Windows host can use WSL's qemu-user without a second compiler or a
    # second source tree. The executable argument is translated below.
    if os.name == 'nt' and shutil.which('wsl.exe') is not None:
        probe = subprocess.run(['wsl.exe', '-e', 'sh', '-c', 'command -v ' + exe],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if probe.returncode == 0:
            return ['wsl.exe', '-e', exe] + prefix
    return None


def runner_path(prefix, exe):
    if prefix[:2] == ['wsl.exe', '-e']:
        return subprocess.check_output(['wsl.exe', '-e', 'wslpath', '-a', str(exe)],
                                       text=True).strip()
    return str(exe)


def oracle(fid, src):
    exp = expected_output(src)
    # The explicit result remains authoritative for targets whose source uses
    # native FFI or another facility the host interpreter does not implement.
    if exp is not None:
        return outcome(0, exp, '')
    rc, out, err, _ = run([fid, 'run', str(src)])
    return outcome(rc, out, err)


def self_test():
    assert 'aarch64-linux' in RUNNERS and 'wasm32-wasi' in RUNNERS
    print('om194 selftest: PASS')
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='*')
    ap.add_argument('--fid')
    ap.add_argument('--targets', default='aarch64-linux,riscv64-linux')
    ap.add_argument('--work', default='build/om194')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.files:
        ap.error('at least one program is required')
    fid = find_fid(a.fid)
    if no_fid(fid):
        return 0
    work = Path(a.work)
    if not work.is_absolute():
        work = ROOT / work
    work.mkdir(parents=True, exist_ok=True)
    bad = ran = skipped = 0
    for f in a.files:
        src = Path(f)
        if not src.is_absolute():
            src = ROOT / src
        want = oracle(fid, src)
        for target in [x for x in a.targets.split(',') if x]:
            prefix = runner_for(target)
            if prefix is None:
                print('SKIP %s %s: no runner' % (f, target))
                skipped += 1
                continue
            brc, bout, berr, exe = target_build(fid, src, target, work / (src.stem + '-' + target))
            if brc != 0:
                print('FAIL %s %s: build rc=%d' % (f, target, brc))
                bad += 1
                continue
            rc, out, err, _ = run(prefix + [runner_path(prefix, exe)])
            got = outcome(rc, out, err)
            ran += 1
            if got != want:
                print('FAIL %s %s: behavior differs from oracle (rc %s != %s)' % (f, target, got[0], want[0]))
                bad += 1
            else:
                print('ok   %s %s' % (f, target))
    print('om194-target-oracle: %d run, %d failure(s), %d skipped' % (ran, bad, skipped))
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(main())

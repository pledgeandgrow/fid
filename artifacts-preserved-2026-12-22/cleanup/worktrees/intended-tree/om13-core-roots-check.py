#!/usr/bin/env python3
"""OM13: core functions are reachable uses, not blanket roots."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def emit(fid, source, output, lower_all=False):
    env = os.environ.copy()
    env['FID_HOME'] = str(ROOT)
    env.pop('FID_LOWER_ALL', None)
    if lower_all:
        env['FID_LOWER_ALL'] = '1'
    proc = subprocess.run([str(fid), 'emit', str(source), '-o', str(output)],
                          cwd=ROOT, env=env, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=240)
    return proc


def admitted_functions(fid, source, lower_all=False):
    env = os.environ.copy()
    env['FID_HOME'] = str(ROOT)
    env.pop('FID_LOWER_ALL', None)
    if lower_all:
        env['FID_LOWER_ALL'] = '1'
    proc = subprocess.run([str(fid), 'dump-ir', str(source)], cwd=ROOT, env=env,
                          text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=240)
    if proc.returncode:
        print('FAIL OM13 dump-ir (FID_LOWER_ALL=%d):\n%s%s' %
              (lower_all, proc.stdout, proc.stderr))
        raise SystemExit(1)
    return set(re.findall(r'^fn ([^(]+)\(', proc.stdout, re.MULTILINE))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fid', default=os.environ.get('FID', 'release/fid-dev'))
    args = parser.parse_args()
    fid = Path(args.fid)
    if not fid.is_absolute():
        fid = ROOT / fid
    if not fid.exists():
        print('SKIP OM13: no compiler at %s' % fid)
        return 0
    (ROOT / 'build').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='om13-', dir=ROOT / 'build') as tmp_name:
        tmp = Path(tmp_name)
        source = ROOT / 'tests/bootstrap/test_hello_simple.fd'
        normal = tmp / 'hello-normal'
        everything = tmp / 'hello-all'
        for output, lower_all in ((normal, False), (everything, True)):
            proc = emit(fid, source, output, lower_all)
            if proc.returncode or not output.exists():
                print('FAIL OM13 build (FID_LOWER_ALL=%d):\n%s%s' %
                      (lower_all, proc.stdout, proc.stderr))
                return 1
            proc = subprocess.run([str(output)], cwd=ROOT, text=True,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  timeout=30)
            if proc.returncode:
                print('FAIL OM13 execution (FID_LOWER_ALL=%d):\n%s%s' %
                      (lower_all, proc.stdout, proc.stderr))
                return 1

        # Native symbols cannot measure admission: the backend's own dead-code
        # removal strips unused functions in both modes. dump-ir is before that.
        normal_functions = admitted_functions(fid, source)
        all_functions = admitted_functions(fid, source, lower_all=True)
        removed = all_functions - normal_functions
        ratio = len(normal_functions) / max(1, len(all_functions))
        print('OM13 IR admission: %d normal, %d with FID_LOWER_ALL=1 (%.1f%%); image sizes %d vs %d' %
              (len(normal_functions), len(all_functions), ratio * 100,
               normal.stat().st_size, everything.stat().st_size))
        if len(removed) < 10 or ratio > 0.90:
            print('FAIL OM13: core admission did not drop measurably')
            return 1
    print('om13 core roots: PASS (entry/use reachability, measurable reduction, explicit fallback)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

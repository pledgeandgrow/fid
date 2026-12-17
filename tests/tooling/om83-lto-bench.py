#!/usr/bin/env python3
"""Measure OM83 plain and LTO incremental builds on cross-unit direct calls."""
import argparse
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
LEFT = '''module left;
pub fn twice(x: i64) -> i64 { return x * 2; }
'''
RIGHT = '''module right;
pub fn plus_one(x: i64) -> i64 { return x + 1; }
'''
MAIN = '''use left;
use right;
fn main() -> i64 {
    var x: i64 = 1;
    var i: i64 = 0;
    while i < %d {
        x = left::twice(right::plus_one(x)) %% 1000003;
        i = i + 1;
    }
    println(x);
    return 0;
}
'''


def measure_build(fid, source, output, lto, log_path, env):
    argv = [str(fid), 'ccompile', str(source), '--inc', '--no-cache',
            '--cc-opt', '2', '-o', str(output)]
    if lto:
        argv.append('--lto')
    start = time.perf_counter()
    with open(log_path, 'w', encoding='utf-8') as log:
        proc = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=log,
                                stderr=subprocess.STDOUT)
        if hasattr(os, 'wait4'):
            _, status, usage = os.wait4(proc.pid, 0)
            proc.returncode = os.waitstatus_to_exitcode(status)
            peak_kib = usage.ru_maxrss / 1024 if sys.platform == 'darwin' else usage.ru_maxrss
        else:
            proc.returncode = proc.wait()
            peak_kib = 0
    elapsed = time.perf_counter() - start
    text = Path(log_path).read_text(encoding='utf-8', errors='replace')
    if proc.returncode or 'Compiling ' not in text:
        raise RuntimeError('cold build failed for %s:\n%s' % (output, text))
    return elapsed, peak_kib / 1024.0


def measure_run(exe, expected, runs):
    samples = []
    for _ in range(runs):
        start = time.perf_counter()
        proc = subprocess.run([str(exe)], text=True, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=120)
        samples.append((time.perf_counter() - start) * 1000.0)
        if proc.returncode or proc.stdout != expected:
            raise RuntimeError('wrong output from %s: rc=%r stdout=%r stderr=%r' %
                               (exe, proc.returncode, proc.stdout, proc.stderr))
    return statistics.median(samples)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fid', default=os.environ.get('FID', 'release/fid-dev'))
    parser.add_argument('--runs', type=int, default=7)
    parser.add_argument('--iterations', type=int, default=20000000)
    parser.add_argument('--write')
    args = parser.parse_args()
    if os.name == 'nt' or not hasattr(os, 'wait4'):
        print('SKIP OM83 benchmark: POSIX wait4 is required for peak RSS')
        return 0
    if args.runs < 1 or args.iterations < 1:
        parser.error('--runs and --iterations must be positive')
    fid = Path(args.fid)
    if not fid.is_absolute():
        fid = ROOT / fid
    gcc = shutil.which('gcc')
    if not fid.exists() or not gcc:
        print('FAIL OM83 benchmark: both the compiler and gcc are required')
        return 1

    x = 1
    for _ in range(args.iterations):
        x = (2 * (x + 1)) % 1000003
    expected = '%d\n' % x
    env = os.environ.copy()
    env.update({'CC': gcc, 'FID_HOME': str(ROOT)})
    env.pop('FIDES_INC_IR', None)
    env.pop('FIDES_INC_FLAT', None)
    env.pop('FIDES_NO_CACHE', None)
    (ROOT / 'build').mkdir(exist_ok=True)
    lines = []
    try:
        with tempfile.TemporaryDirectory(prefix='om83-bench-', dir=ROOT / 'build') as tmp_name:
            tmp = Path(tmp_name)
            (tmp / 'left.fd').write_text(LEFT, encoding='utf-8')
            (tmp / 'right.fd').write_text(RIGHT, encoding='utf-8')
            source = tmp / 'main.fd'
            source.write_text(MAIN % args.iterations, encoding='utf-8')
            results = {}
            for label, lto in (('plain', False), ('lto', True)):
                exe = tmp / ('app-' + label)
                seconds, peak_mib = measure_build(fid, source, exe, lto,
                                                  tmp / (label + '-build.log'), env)
                # Interleave runtime samples to reduce host drift between modes.
                results[label] = {'exe': exe, 'build': seconds, 'memory': peak_mib,
                                  'size': exe.stat().st_size, 'samples': []}
            for run in range(args.runs):
                order = (('plain', 'lto') if run % 2 == 0 else ('lto', 'plain'))
                for label in order:
                    elapsed_ms = measure_run(results[label]['exe'], expected, 1)
                    results[label]['samples'].append(elapsed_ms)
            for label in ('plain', 'lto'):
                result = results[label]
                result['runtime'] = statistics.median(result['samples'])
                lines.append('%s: cold build %.3f s; peak RSS %.1f MiB; executable %d bytes; runtime median %.3f ms over %d runs' %
                             (label, result['build'], result['memory'], result['size'],
                              result['runtime'], args.runs))
            plain, lto = results['plain'], results['lto']
            lines.append('LTO/plain: build %.3fx; peak RSS %.3fx; size %.3fx; runtime %.3fx (larger runtime ratio is faster)' %
                         (lto['build'] / plain['build'], lto['memory'] / plain['memory'],
                          lto['size'] / plain['size'], plain['runtime'] / lto['runtime']))
            lines.append('output: %r; iterations: %d; compiler: %s; CC: %s' %
                         (expected, args.iterations, fid, gcc))
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print('FAIL OM83 benchmark: %s' % exc)
        return 1
    text = '\n'.join(lines) + '\n'
    print(text, end='')
    if args.write:
        output = Path(args.write)
        if not output.is_absolute():
            output = ROOT / output
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

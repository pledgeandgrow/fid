#!/usr/bin/env python3
"""OM83: C LTO covers incremental units, their cache keys, and fallback."""
import argparse
import hashlib
import os
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def run(argv, **kwargs):
    kwargs.setdefault('cwd', ROOT)
    return subprocess.run([str(x) for x in argv], text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=240, **kwargs)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fid', default=os.environ.get('FID', 'release/fid-dev'))
    args = parser.parse_args()
    fid = Path(args.fid)
    if not fid.is_absolute():
        fid = ROOT / fid
    if not fid.exists():
        print('SKIP OM83: no compiler at %s' % fid)
        return 0
    if os.name == 'nt':
        print('SKIP OM83: this compiler-driver probe is POSIX-only')
        return 0
    real_cc = shlex.split(os.environ.get('CC', 'gcc'))
    if not real_cc or not shutil.which(real_cc[0]):
        print('FAIL OM83: C compiler not found: %r' % real_cc)
        return 1

    (ROOT / 'build').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='om83-', dir=ROOT / 'build') as tmp_name:
        tmp = Path(tmp_name)
        (tmp / 'left.fd').write_text('''module left;
pub fn twice(x: i64) -> i64 { return x * 2; }
''', encoding='utf-8')
        (tmp / 'right.fd').write_text('''module right;
pub fn plus_one(x: i64) -> i64 { return x + 1; }
''', encoding='utf-8')
        (tmp / 'main.fd').write_text('''use left;
use right;
fn main() -> i64 {
    println(left::twice(right::plus_one(20)));
    return 0;
}
''', encoding='utf-8')
        log = tmp / 'cc.log'
        wrapper = tmp / 'cc-driver'
        wrapper.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$OM83_LOG"\nexec ' +
                           shlex.join(real_cc) + ' "$@"\n', encoding='utf-8')
        wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR)
        # The fallback probe deliberately calls this driver "tcc": fid must
        # omit -flto on that path even though the local backend is GCC.
        tcc = tmp / 'tcc'
        shutil.copy2(wrapper, tcc)

        env = os.environ.copy()
        env.update({'CC': str(wrapper), 'OM83_LOG': str(log),
                    'FID_HOME': str(ROOT), 'FIDES_INC_DEBUG': '1'})

        def build(label, output, lto, extra_env=None, no_cache=False):
            log.write_text('', encoding='utf-8')
            argv = [fid, 'ccompile', 'main.fd', '--inc', '--cc-opt', '2',
                    '-o', output]
            if lto:
                argv.append('--lto')
            if no_cache:
                argv.append('--no-cache')
            build_env = env.copy()
            if extra_env:
                build_env.update(extra_env)
            proc = run(argv, cwd=tmp, env=build_env)
            if proc.returncode:
                print('FAIL OM83 %s:\n%s%s' % (label, proc.stdout, proc.stderr))
                return None
            calls = log.read_text(encoding='utf-8').splitlines()
            unit_calls = [call for call in calls if '.fides-tu' in call]
            exe = tmp / output
            ran = run([exe], cwd=tmp)
            if ran.returncode or ran.stdout != '42\n':
                print('FAIL OM83 %s output: rc=%r stdout=%r stderr=%r' %
                      (label, ran.returncode, ran.stdout, ran.stderr))
                return None
            objects = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in sorted((tmp / (output + '.fides-tu')).glob('*.o'))}
            return calls, unit_calls, proc.stdout + proc.stderr, objects

        # Use one output in all three modes. A mode switch must not reuse the
        # preceding mode's objects; an identical warm build should reuse all.
        plain = build('plain cold', 'app', False)
        if plain is None:
            return 1
        calls, units, _, plain_objects = plain
        if len(units) < 2 or any('-flto' in call for call in units):
            print('FAIL OM83: plain unit build changed or compiled too little: %r' % calls)
            return 1

        lto = build('LTO after plain', 'app', True)
        if lto is None:
            return 1
        calls, units, _, _ = lto
        if len(units) < 2 or any('-flto' not in call for call in units):
            print('FAIL OM83: -flto missing from a unit compile or link: %r' % calls)
            return 1
        if not any(' -c ' in call and '-flto' in call for call in units):
            print('FAIL OM83: no LTO object compilation was recorded')
            return 1
        if not any(' -c ' not in call and '-flto' in call for call in units):
            print('FAIL OM83: no LTO link was recorded')
            return 1

        plain_again = build('plain after LTO', 'app', False)
        if plain_again is None:
            return 1
        calls, units, _, plain_again_objects = plain_again
        if any('-flto' in call for call in units):
            print('FAIL OM83: LTO polluted the plain compiler calls: %r' % calls)
            return 1
        if plain_again_objects != plain_objects:
            print('FAIL OM83: switching modes did not restore the original plain objects')
            return 1

        warm = build('plain warm', 'app', False)
        if warm is None:
            return 1
        calls, units, text, _ = warm
        if calls or 'up to date' not in text:
            print('FAIL OM83: identical warm build did not reuse its artifact: %r\n%s' %
                  (calls, text))
            return 1

        fallback = build('TCC fallback', 'tcc-app', True,
                         {'CC': 'tcc', 'PATH': str(tmp) + os.pathsep + env.get('PATH', '')},
                         no_cache=True)
        if fallback is None:
            return 1
        calls, units, text, _ = fallback
        if 'tcc has no link-time optimization' not in text or any('-flto' in call for call in calls):
            print('FAIL OM83: TCC did not fall back to a safe ordinary build: %r\n%s' %
                  (calls, text))
            return 1

    print('om83 LTO units: PASS (compile+link, cache separation, warm reuse, TCC fallback)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

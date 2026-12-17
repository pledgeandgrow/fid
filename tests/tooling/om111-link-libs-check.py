#!/usr/bin/env python3
"""OM111: link-library selection reads the emission graph's extern set."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = '''// SAFETY: fictitious libraries; this test only generates C.
extern "C" link "zz_om111_used" {
    fn zz_om111_used_fn(x: i64) -> i64;
}

// SAFETY: fictitious libraries; this test only generates C.
extern "C" link "zz_om111_dead" {
    fn zz_om111_dead_fn(x: i64) -> i64;
}

fn om111_live(x: i64) -> i64 {
    var r: i64 = 0;
    // SAFETY: never executed.
    unsafe { r = zz_om111_used_fn(x); }
    return r;
}

fn om111_dead(x: i64) -> i64 {
    var r: i64 = 0;
    // SAFETY: never executed.
    unsafe { r = zz_om111_dead_fn(x); }
    return r;
}

fn main() -> i64 {
    println(om111_live(1));
    return 0;
}
'''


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
        print('SKIP OM111: no compiler at %s' % fid)
        return 0
    generator = (ROOT / 'compiler/codegen_c.fd').read_text(encoding='utf-8')
    if 'cg_ul_push' in generator or 'g_cg_live_externs' not in generator:
        print('FAIL OM111: duplicate traversal remains or the shared extern set is unused')
        return 1

    env = os.environ.copy()
    env['FID_HOME'] = str(ROOT)
    for key in ('FID_C_PRUNE', 'FID_C_REACH', 'FID_LOWER_ALL',
                'FID_C_REGISTER_ALL'):
        env.pop(key, None)
    (ROOT / 'build').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='om111-', dir=ROOT / 'build') as tmp_name:
        source = Path(tmp_name) / 'main.fd'
        source.write_text(SOURCE, encoding='utf-8')

        for label, updates in (
                ('pruned', {}),
                ('C fallback', {'FID_C_PRUNE': '0'}),
                ('register all', {'FID_C_REGISTER_ALL': '1'})):
            build_env = env.copy()
            build_env.update(updates)
            proc = run([fid, 'dump-c', source], env=build_env)
            if proc.returncode:
                print('FAIL OM111 %s:\n%s%s' % (label, proc.stdout, proc.stderr))
                return 1
            text = proc.stdout
            used = '// PLINK: zz_om111_used' in text
            dead = '// PLINK: zz_om111_dead' in text
            if label == 'register all':
                if not used or not dead or 'om111_dead(' not in text:
                    print('FAIL OM111: register-all did not retain both functions and libraries')
                    return 1
            elif not used or dead:
                print('FAIL OM111 %s: used=%r dead=%r' % (label, used, dead))
                return 1

    print('om111 link libraries: PASS (shared extern liveness, used/unused, fallback, register-all)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

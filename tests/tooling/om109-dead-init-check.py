#!/usr/bin/env python3
"""OM109: dead initializer edges, their fallback, and dynamic lookups."""
import argparse
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
INIT_SOURCE = '''var g_om109_dead: str = "zz_om109_target";
var g_om109_live: str = "zz_om109_kept";
var g_om109_observable: i64 = zz_om109_observable();

fn zz_om109_target() -> i64 {
    return 1;
}

fn zz_om109_kept() -> i64 {
    return 2;
}

fn zz_om109_observable() -> i64 {
    return 3;
}

fn main() -> i64 {
    println(g_om109_live);
    return 0;
}
'''
DYNAMIC_NAME_SOURCE = '''fn zz_om109_built() -> i64 {
    return 9;
}

fn main() -> i64 {
    var parts: Vec<str> = Vec::new();
    parts.push("zz_om109_");
    parts.push("built");
    val name: str = parts.get(0) + parts.get(1);
    val exec = p_executor_new();
    var task = p_executor_spawn(exec, name, 0);
    println(p_executor_block_on(exec, task));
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
        print('SKIP OM109: no compiler at %s' % fid)
        return 0
    if os.name == 'nt':
        print('SKIP OM109: this compiler-driver probe is POSIX-only')
        return 0
    cc = shlex.split(os.environ.get('CC', 'gcc'))
    if not cc or not shutil.which(cc[0]):
        print('FAIL OM109: C compiler not found: %r' % cc)
        return 1
    env = os.environ.copy()
    env.update({'FID_HOME': str(ROOT), 'CC': shlex.join(cc),
                'FID_ITASK_QUIET': '1'})
    env.pop('FID_C_INIT_ROOTS', None)
    env.pop('FID_C_REGISTER_ALL', None)
    env.pop('FID_C_PRUNE', None)
    env.pop('FID_C_REACH', None)
    env.pop('FID_LOWER_ALL', None)

    (ROOT / 'build').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='om109-', dir=ROOT / 'build') as tmp_name:
        tmp = Path(tmp_name)
        source = tmp / 'init.fd'
        source.write_text(INIT_SOURCE, encoding='utf-8')

        generated = run([fid, 'dump-c', source], env=env)
        if generated.returncode:
            print('FAIL OM109 dump-c:\n%s%s' % (generated.stdout, generated.stderr))
            return 1
        if 'zz_om109_target(' in generated.stdout:
            print('FAIL OM109: a dead global initializer rooted its function')
            return 1
        if 'zz_om109_kept(' not in generated.stdout:
            print('FAIL OM109: a surviving global lost its initializer edge')
            return 1
        if 'zz_om109_observable(' not in generated.stdout:
            print('FAIL OM109: an observable global lost its initializer edge')
            return 1

        all_env = env.copy()
        all_env['FID_C_INIT_ROOTS'] = 'all'
        restored = run([fid, 'dump-c', source], env=all_env)
        if restored.returncode or 'zz_om109_target(' not in restored.stdout or \
                'zz_om109_kept(' not in restored.stdout:
            print('FAIL OM109: FID_C_INIT_ROOTS=all did not restore every edge')
            return 1

        # The runtime-name case needs both halves of register-all: lowering
        # must retain the target and the C backend must register it by name.
        dynamic = tmp / 'dynamic.fd'
        dynamic.write_text(DYNAMIC_NAME_SOURCE, encoding='utf-8')
        plain = run([fid, 'dump-c', dynamic], env=env)
        if plain.returncode or 'zz_om109_built(' in plain.stdout:
            print('FAIL OM109: an unreferenced runtime-name target was not pruned')
            return 1
        register_env = env.copy()
        register_env['FID_C_REGISTER_ALL'] = '1'
        registered = run([fid, 'dump-c', dynamic], env=register_env)
        if registered.returncode or 'zz_om109_built(' not in registered.stdout or \
                'p_thread_register("zz_om109_built"' not in registered.stdout:
            print('FAIL OM109: register-all did not lower and register the target')
            return 1
        exe = tmp / 'dynamic'
        built = run([fid, 'ccompile', dynamic, '--no-cache', '-o', exe],
                    env=register_env)
        if built.returncode:
            print('FAIL OM109 register-all build:\n%s%s' % (built.stdout, built.stderr))
            return 1
        ran = run([exe], cwd=tmp)
        if ran.returncode or ran.stdout != '9\n':
            print('FAIL OM109 runtime lookup: rc=%r stdout=%r stderr=%r' %
                  (ran.returncode, ran.stdout, ran.stderr))
            return 1

        # Current-language spawn-by-name, function-value and trait-object paths.
        current = ROOT / 'tests/bootstrap/test_cback_live_fns.fd'
        current_exe = tmp / 'current-dynamic'
        built = run([fid, 'ccompile', current, '--no-cache', '-o', current_exe], env=env)
        if built.returncode:
            print('FAIL OM109 current dynamic build:\n%s%s' % (built.stdout, built.stderr))
            return 1
        ran = run([current_exe], cwd=tmp)
        expected = 'spawned 42\ntwice 14\narea 12\ndone\n'
        if ran.returncode or ran.stdout != expected:
            print('FAIL OM109 current dynamic output: rc=%r stdout=%r stderr=%r' %
                  (ran.returncode, ran.stdout, ran.stderr))
            return 1

    print('om109 dead initializers: PASS (dead/live/observable edges, fallback, runtime and trait lookup)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

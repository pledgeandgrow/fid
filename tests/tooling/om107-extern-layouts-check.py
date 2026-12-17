#!/usr/bin/env python3
"""OM107: live extern signatures root exact layouts, not every struct."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = '''@repr(C)
struct Pair {
    x: i64,
    y: i64,
}

@repr(C)
struct UnusedLayout {
    a: i64,
    b: i64,
    c: i64,
}

extern "C" link "om107_ffi" {
    fn om107_sum(p: Pair) -> i64;
    fn om107_make(x: i64) -> Pair;
}

fn main() -> i64 {
    var p: Pair = Pair { x: 20, y: 22 };
    unsafe {
        println(om107_sum(p));
        val q: Pair = om107_make(40);
        println(q.x + q.y);
    }
    return 0;
}
'''
HELPER = '''#include <stdint.h>
typedef struct { int64_t x; int64_t y; } Pair;
int64_t om107_sum(Pair p) { return p.x + p.y; }
Pair om107_make(int64_t x) { Pair p = {x, x + 2}; return p; }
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
        print('SKIP OM107: no compiler at %s' % fid)
        return 0
    if os.name == 'nt':
        print('SKIP OM107: the static-library fixture is POSIX-only')
        return 0
    gcc, ar = shutil.which('gcc'), shutil.which('ar')
    if not gcc or not ar:
        print('FAIL OM107: gcc and ar are required')
        return 1

    (ROOT / 'build').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='om107-', dir=ROOT / 'build') as tmp_name:
        tmp = Path(tmp_name)
        source = tmp / 'main.fd'
        source.write_text(SOURCE, encoding='utf-8')
        helper = tmp / 'helper.c'
        helper.write_text(HELPER, encoding='utf-8')

        generated = run([fid, 'dump-c', source])
        if generated.returncode:
            print('FAIL OM107 dump-c:\n%s%s' % (generated.stdout, generated.stderr))
            return 1
        c_text = generated.stdout
        if 'struct Pair_s' not in c_text:
            print('FAIL OM107: the live extern result/parameter layout is absent')
            return 1
        if 'UnusedLayout' in c_text:
            print('FAIL OM107: a live extern rooted an unrelated struct layout')
            return 1
        if 'int64_t __c_wrap_om107_sum(void* a0)' not in c_text or \
                'void __c_wrap_om107_make(void* ret, int64_t a0)' not in c_text:
            print('FAIL OM107: by-value extern adapters changed shape')
            return 1

        for command in ([gcc, '-c', helper, '-o', tmp / 'helper.o'],
                        [ar, 'rcs', tmp / 'libom107_ffi.a', tmp / 'helper.o']):
            proc = run(command, cwd=tmp)
            if proc.returncode:
                print('FAIL OM107 helper build:\n%s%s' % (proc.stdout, proc.stderr))
                return 1
        env = os.environ.copy()
        env.update({'CC': gcc, 'LIBRARY_PATH': str(tmp), 'FID_HOME': str(ROOT)})
        for label, extra in (('single unit', []), ('incremental units', ['--inc'])):
            exe = tmp / ('app-single' if not extra else 'app-inc')
            proc = run([fid, 'ccompile', source, '--no-cache', '-o', exe] + extra,
                       env=env)
            if proc.returncode:
                print('FAIL OM107 %s build:\n%s%s' % (label, proc.stdout, proc.stderr))
                return 1
            proc = run([exe], cwd=tmp)
            if proc.returncode or proc.stdout != '42\n82\n':
                print('FAIL OM107 %s output: rc=%r stdout=%r stderr=%r' %
                      (label, proc.returncode, proc.stdout, proc.stderr))
                return 1

    print('om107 extern layouts: PASS (by-value FFI, single+incremental, unrelated layout absent)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

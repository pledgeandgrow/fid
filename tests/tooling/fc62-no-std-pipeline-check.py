#!/usr/bin/env python3
"""FC62: no-std builds run the hosted front end's required passes."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]

CASES = {
    'cfg': '''@cfg(aarch64)
fn excluded() -> i64 {
    return "not an integer";
}

fn main() -> i64 {
    return 0;
}
''',
    'derive': '''@derive(Clone)
struct Point {
    x: i64,
}

fn main() -> i64 {
    val p = Point { x: 7 };
    val q = Point_clone(p);
    return q.x - 7;
}
''',
    'turbofish': '''fn identity<T>(x: T) -> T {
    return x;
}

fn main() -> i64 {
    return identity::<i64>(0);
}
''',
    'comptime': '''fn main() -> i64 {
    comptime if true {
        return 0;
    } else {
        return "not an integer";
    }
    return 1;
}
''',
}

BORROW = '''fn bump(x: &mut i64) -> i64 {
    *x = *x + 1;
    return *x;
}

fn add(x: &mut i64, y: i64) -> i64 {
    return *x + y;
}

fn main() -> i64 {
    var x: i64 = 1;
    return add(&mut x, bump(&mut x));
}
'''

BAD_TURBOFISH = '''fn twice(x: i64) -> i64 {
    return x * 2;
}

fn main() -> i64 {
    return twice::<i64>(4);
}
'''


def invoke(fid, source, output, extra=()):
    env = os.environ.copy()
    env['FID_HOME'] = str(ROOT)
    return subprocess.run(
        [str(fid), 'build', str(source), '--bare', '-o', str(output), *extra],
        cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, timeout=240)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fid', default=os.environ.get('FID', 'release/fid-dev'))
    args = parser.parse_args()
    fid = Path(args.fid)
    if not fid.is_absolute():
        fid = ROOT / fid
    if not fid.exists():
        print('SKIP FC62: no compiler at %s' % fid)
        return 0
    (ROOT / 'build').mkdir(exist_ok=True)
    failures = []
    with tempfile.TemporaryDirectory(prefix='fc62-', dir=ROOT / 'build') as tmp_name:
        tmp = Path(tmp_name)
        for name, text in CASES.items():
            source = tmp / (name + '.fd')
            output = tmp / (name + '.bin')
            source.write_text(text, encoding='utf-8')
            proc = invoke(fid, source, output)
            if proc.returncode or not output.exists():
                failures.append('%s did not build:\n%s%s' %
                                (name, proc.stdout, proc.stderr))

        # The user's declaration wins over an imported module's declaration.
        # Different arities make the old import-first merge fail type checking.
        (tmp / 'helper.fd').write_text(
            'pub fn value() -> i64 {\n    return 1;\n}\n', encoding='utf-8')
        merge = tmp / 'merge.fd'
        merge.write_text('''use helper;

fn value(x: i64) -> i64 {
    return x;
}

fn main() -> i64 {
    return value(0);
}
''', encoding='utf-8')
        proc = invoke(fid, merge, tmp / 'merge.bin')
        if proc.returncode or not (tmp / 'merge.bin').exists():
            failures.append('user definitions did not override imports:\n%s%s' %
                            (proc.stdout, proc.stderr))

        borrow = tmp / 'borrow.fd'
        borrow.write_text(BORROW, encoding='utf-8')
        proc = invoke(fid, borrow, tmp / 'borrow.bin')
        combined = proc.stdout + proc.stderr
        if proc.returncode == 0 or 'cannot create &mut x' not in combined:
            failures.append('borrow error was not rejected with its diagnostic:\n' + combined)
        proc = invoke(fid, borrow, tmp / 'borrow-off.bin', ('--borrowck=off',))
        if proc.returncode or not (tmp / 'borrow-off.bin').exists():
            failures.append('--borrowck=off did not restore the explicit fallback:\n%s%s' %
                            (proc.stdout, proc.stderr))

        bad = tmp / 'bad-turbofish.fd'
        bad.write_text(BAD_TURBOFISH, encoding='utf-8')
        proc = invoke(fid, bad, tmp / 'bad-turbofish.bin')
        combined = proc.stdout + proc.stderr
        if proc.returncode == 0 or 'not a generic function' not in combined:
            failures.append('invalid turbofish was not diagnosed:\n' + combined)

    if failures:
        for failure in failures:
            print('FAIL FC62: ' + failure)
        return 1
    print('fc62 no-std pipeline: PASS (cfg, derive, turbofish, comptime, borrow modes)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

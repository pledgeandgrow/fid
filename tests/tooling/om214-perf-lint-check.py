#!/usr/bin/env python3
"""OM214: opt-in diagnostics for source pessimizations the optimizer cannot undo.

Each case is a complete program. Positive cases must name the expensive source
operation and a useful Fix; negative cases must not emit either OM214 warning.
The same positive source without --perf proves that the diagnostics are opt-in.
"""
import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from opt_gate_common import find_fid, no_fid, run

PARAM = 'whole value is copied'
CLONE = '.clone() in a loop copies all of'

CASES = [
    ('Vec explicit parameter copy', '''
fn change(v: Vec<i64>) {
    var local = v;
    local.push(1);
    local.push(2);
}
fn main() {}
''', PARAM, 1, 'Fix: take it as `&mut`'),
    ('str parameter assignment', '''
fn change(s: str) -> str {
    s = s + "!";
    return s;
}
fn main() {}
''', PARAM, 1, 'Fix: take it as `&mut`'),
    ('HashMap explicit parameter copy', '''
fn change(m: HashMap<str, i64>) {
    var local = m;
    local.insert("answer", 42);
}
fn main() {}
''', PARAM, 1, 'Fix: take it as `&mut`'),
    ('clone in loop', '''
fn copies(v: Vec<i64>) -> i64 {
    var i: i64 = 0;
    var n: i64 = 0;
    while i < 2 {
        val copy = v.clone();
        n = n + copy.len();
        i = i + 1;
    }
    return n;
}
fn main() {}
''', CLONE, 1, 'clone once before the loop'),
]

NEGATIVE = '''
fn borrowed(v: &mut Vec<i64>) {
    v.push(1);
}
fn read_only(v: Vec<i64>, m: HashMap<str, i64>) -> i64 {
    return v.len() + m.len();
}
fn clone_once(v: Vec<i64>) -> Vec<i64> {
    return v.clone();
}
fn main() {}
'''


def lint(fid, source, perf):
    with tempfile.TemporaryDirectory(prefix='om214-') as directory:
        path = Path(directory) / 'case.fd'
        path.write_text(source, encoding='utf-8')
        command = [fid, 'lint', str(path)]
        if perf:
            command.append('--perf')
        rc, out, err, _ = run(command)
        return rc, out + '\n' + err


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fid')
    args = parser.parse_args()
    fid = find_fid(args.fid)
    if no_fid(fid):
        return 0
    failures = []
    for name, source, marker, count, fix in CASES:
        rc, text = lint(fid, source, True)
        actual = text.count(marker)
        if rc != 0 or actual != count or fix not in text:
            failures.append('%s: exit %d, marker count %d (wanted %d), Fix present %s\n%s' %
                            (name, rc, actual, count, fix in text, text[-800:]))
        else:
            print('ok   %s: one targeted warning with a source fix' % name)
        if name == 'Vec explicit parameter copy':
            rc_plain, plain = lint(fid, source, False)
            if rc_plain != 0 or PARAM in plain or CLONE in plain:
                failures.append('OM214 diagnostics fired without --perf')
            else:
                print('ok   diagnostics are disabled without --perf')
    rc, text = lint(fid, NEGATIVE, True)
    if rc != 0 or PARAM in text or CLONE in text:
        failures.append('borrowed/read-only parameters or a non-loop clone produced a false positive\n' + text[-1200:])
    else:
        print('ok   borrowed, read-only and non-loop clone cases stay quiet')
    for failure in failures:
        print('FAIL', failure)
    print('om214-perf-lint-check: ' + ('FAILED' if failures else 'PASS'))
    return bool(failures)


if __name__ == '__main__':
    sys.exit(main())

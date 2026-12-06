#!/usr/bin/env python3
"""OM119: prove registration/definition consistency checking catches drift.

The compiler has the FID_C_DEF_DROP mutation hook.  This harness compiles a
small program that spawns the helper normally (control: no #error, helper
present) and then with the helper's definition dropped.  The mutation must be diagnosed by the compiler
itself, either as a nonzero ccompile status or as an explicit #error /
"C registration consistency" diagnostic in the generated C or logs.

    FID=build/r14/fid.exe python3 tests/tooling/om119-registration-check.py
"""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from opt_gate_common import ROOT, EXE, find_fid, no_fid, run, write

SRC = '''fn zz_om119_helper(x: i64) -> i64 {
    return x * 3;
}

fn main() -> i64 {
    val t = p_thread_spawn("zz_om119_helper", 1, 14);
    val _r = p_future_poll(t);
    return 0;
}
'''

DEAD_STRING_SRC = '''fn zz_om119_dead(x: i64) -> i64 {
    return x * 3;
}

fn main() {
    println("zz_om119_dead");
}
'''


def compile_case(fid, work, name, drop, source=SRC):
    src = work / (name + '.fd')
    write(src, source)
    exe = work / (name + EXE)
    env = {'FID_C_DEF_DROP': drop} if drop else {}
    rc, out, err, _ = run([fid, 'ccompile', str(src), '-o', str(exe)], env=env)
    write(work / (name + '.log'), out + err)
    cfile = src.with_suffix('.c')
    ctext = cfile.read_text(encoding='utf-8', errors='replace') if cfile.exists() else ''
    return rc, out + err, ctext


def self_test():
    assert 'zz_om119_helper' in SRC and 'main' in SRC
    print('om119 selftest: PASS')
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fid')
    ap.add_argument('--work', default='build/om119')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    fid = find_fid(a.fid)
    if no_fid(fid):
        return 0
    work = Path(a.work)
    if not work.is_absolute():
        work = ROOT / work
    work.mkdir(parents=True, exist_ok=True)
    bad = 0
    rc, log, ctext = compile_case(fid, work, 'control', '')
    if rc == 0 and 'zz_om119_helper' in ctext and '#error' not in ctext:
        print('ok   control build keeps helper and has no consistency #error')
    else:
        print('FAIL control build (rc=%d)' % rc); bad += 1
    rc, log, ctext = compile_case(fid, work, 'mutated', 'zz_om119_helper')
    detected = rc != 0 or '#error' in ctext or 'registration consistency' in log.lower() or 'no definition' in log.lower()
    if detected:
        print('ok   dropped definition is diagnosed before or during C compilation')
    else:
        print('FAIL dropped definition was not diagnosed'); bad += 1
    rc, log, ctext = compile_case(fid, work, 'dead_string', '', DEAD_STRING_SRC)
    registration = 'p_thread_register("zz_om119_dead"'
    thunk = '__p_wt_zz_om119_dead'
    if rc == 0 and '#error' not in ctext and registration not in ctext and thunk not in ctext:
        print('ok   a printed dead function name is not registered and has no thunk')
    else:
        print('FAIL dead string build or registration (rc=%d)' % rc); bad += 1
    print('om119-registration-check: ' + ('FAILED' if bad else 'PASS'))
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(main())

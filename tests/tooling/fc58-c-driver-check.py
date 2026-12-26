#!/usr/bin/env python3
"""FC58: shared C-driver inputs, including Windows CRT math linking."""
import argparse
import _ctypes
import ctypes
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def run(argv, **kwargs):
    kwargs.setdefault('cwd', ROOT)
    return subprocess.run([str(x) for x in argv], text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=180, **kwargs)


def static_check():
    problems = []
    sources = list((ROOT / 'compiler').glob('*.fd'))
    probes = []
    for path in sources:
        text = path.read_text(encoding='utf-8')
        for probe in ('p_system("gcc --version"', 'p_system("clang --version"',
                      'p_system("cc --version"', 'p_system("tcc -v"'):
            if probe in text:
                probes.append((path.name, probe))
    if len(probes) != 4 or {p[0] for p in probes} != {'codegen_c.fd'}:
        problems.append('compiler detection probes are not centralized: %r' % probes)
    main = (ROOT / 'compiler/main.fd').read_text(encoding='utf-8')
    via = main[main.index('// FC58: the compiler ccompile would use'):]
    via = via[:via.index('\n            // Windows reaches here')]
    for text in ('c_find_compiler(', 'plink_libs(', 'inc_system_libs(',
                 '-fno-strict-aliasing'):
        if text not in via:
            problems.append('build --via-c lost ' + text)
    return problems


def find_fid(value):
    candidate = Path(value or os.environ.get('FID', 'release/fid-dev'))
    return candidate if candidate.is_absolute() else ROOT / candidate


def windows_math_check(fid):
    """Build math through both C drivers and reject a separate Windows libm."""
    (ROOT / 'build').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='fc58-win-', dir=ROOT / 'build') as tmp_name:
        tmp = Path(tmp_name)
        source = tmp / 'main.fd'
        source.write_text('''use math;

@export
fn fc58_root(x: i64) -> i64 {
    return math_sqrt(x as f64) as i64;
}

fn main() -> i64 {
    if fc58_root(25) != 5 {
        return 1;
    }
    println("fc58 Windows math: PASS");
    return 0;
}
''', encoding='utf-8')
        # Library sources export their API without an executable entry point.
        library_source = tmp / 'library.fd'
        library_source.write_text('''use math;

@export
fn fc58_root(x: i64) -> i64 {
    return math_sqrt(x as f64) as i64;
}
''', encoding='utf-8')
        log = tmp / 'cc.log'
        # The CC name selects the driver's MSVC-compatible flags.
        wrapper = tmp / 'clang-driver.sh'
        cc = shlex.join(shlex.split(os.environ.get('CC', 'clang')))
        wrapper.write_text('#!/usr/bin/env bash\n'
                           'printf "%s\\n" "$*" >> "$FC58_LOG"\n' +
                           cc + ' "$@"\n', encoding='utf-8', newline='\n')
        env = os.environ.copy()
        env.update({'CC': 'bash ' + shlex.quote(wrapper.as_posix()),
                    'FC58_LOG': log.as_posix()})
        executable = tmp / 'math.exe'
        library = tmp / 'math.dll'
        for label, arguments in (
                ('ccompile', ['ccompile', source, '-o', executable]),
                ('ccompile --lib', ['ccompile', library_source, '--lib', '-o', library])):
            log.write_text('', encoding='utf-8')
            proc = run([fid] + arguments, env=env)
            if proc.returncode:
                print('FAIL FC58 Windows %s:\n%s%s' %
                      (label, proc.stdout, proc.stderr))
                return 1
            calls = log.read_text(encoding='utf-8').splitlines()
            if not calls:
                print('FAIL FC58 Windows %s: the C compiler was not called' % label)
                return 1
            if re.search(r'(?:^|\s)-lm(?:\s|$)', calls[-1]):
                print('FAIL FC58 Windows %s: separate libm argument remains: %s' %
                      (label, calls[-1]))
                return 1
            if label == 'ccompile --lib':
                generated = Path(str(library) + '.c').read_text(encoding='utf-8')
                if '// PLINK: m' not in generated:
                    print('FAIL FC58 Windows DLL: the math link input was not exercised')
                    return 1
        proc = run([executable])
        if proc.returncode or proc.stdout != 'fc58 Windows math: PASS\n':
            print('FAIL FC58 Windows executable: rc=%r stdout=%r stderr=%r' %
                  (proc.returncode, proc.stdout, proc.stderr))
            return 1
        dll = ctypes.CDLL(str(library))
        try:
            function = dll.fc58_root
            function.argtypes = [ctypes.c_int64]
            function.restype = ctypes.c_int64
            result = function(25)
        except AttributeError:
            print('FAIL FC58 Windows DLL: fc58_root is not exported')
            return 1
        finally:
            function = None
            if dll is not None:
                _ctypes.FreeLibrary(dll._handle)
            dll = None
        if result != 5:
            print('FAIL FC58 Windows DLL: fc58_root returned %r' % result)
            return 1
    print('fc58 C driver: PASS (Windows executable and DLL use CRT math without -lm)')
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fid')
    args = parser.parse_args()
    problems = static_check()
    if problems:
        for problem in problems:
            print('FAIL FC58: ' + problem)
        return 1
    fid = find_fid(args.fid)
    if not fid.exists():
        print('SKIP FC58: no compiler at %s' % fid)
        return 0
    if os.name == 'nt':
        return windows_math_check(fid)
    gcc, ar = shutil.which('gcc'), shutil.which('ar')
    if not gcc or not ar:
        print('FAIL FC58: gcc and ar are required')
        return 1

    (ROOT / 'build').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='fc58-', dir=ROOT / 'build') as tmp_name:
        tmp = Path(tmp_name)
        (tmp / 'answer.c').write_text('long fc58_twice(long x) { return x * 2; }\n',
                                      encoding='utf-8')
        for command in ([gcc, '-c', 'answer.c', '-o', 'answer.o'],
                        [ar, 'rcs', 'libfc58_driver.a', 'answer.o']):
            proc = run(command, cwd=tmp)
            if proc.returncode:
                print(proc.stdout + proc.stderr)
                return 1
        source = tmp / 'main.fd'
        source.write_text('''// FC58: an external static library through both C build paths.
// PLINK: fc58_driver
use core;
extern "C" link "fc58_driver" {
    fn fc58_twice(x: i64) -> i64;
}
fn main() -> i64 {
    var answer: i64 = 0;
    unsafe { answer = fc58_twice(42); }
    println("fc58: " + int_to_str(answer));
    return 0;
}
''', encoding='utf-8')
        log = tmp / 'cc.log'
        wrapper = tmp / 'cc-driver'
        wrapper.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$FC58_LOG"\nexec gcc "$@"\n',
                           encoding='utf-8')
        wrapper.chmod(0o755)
        env = os.environ.copy()
        env.update({'CC': str(wrapper), 'FC58_LOG': str(log),
                    'LIBRARY_PATH': str(tmp)})
        outputs = []
        for label, arguments in (
                ('ccompile', ['ccompile', source, '-o', tmp / 'a-ccompile']),
                ('build --via-c', ['build', source, '--via-c', '-o', tmp / 'a-build'])):
            proc = run([fid] + arguments, env=env)
            if proc.returncode:
                print('FAIL FC58 %s:\n%s%s' % (label, proc.stdout, proc.stderr))
                return 1
            exe = tmp / ('a-ccompile' if label == 'ccompile' else 'a-build')
            proc = run([exe])
            if proc.returncode or proc.stdout != 'fc58: 84\n':
                print('FAIL FC58 %s output: rc=%r stdout=%r stderr=%r' %
                      (label, proc.returncode, proc.stdout, proc.stderr))
                return 1
            outputs.append(proc.stdout)
        calls = log.read_text(encoding='utf-8').splitlines()
        # Compiler probing and ancillary commands may add lines; the two actual
        # builds are the calls that compile our generated C translation unit.
        builds = [call for call in calls if 'fc58_driver' in call]
        if len(builds) != 2:
            print('FAIL FC58: expected two external-library C builds, got %r' % calls)
            return 1
        for call in builds:
            if ('-fno-strict-aliasing' not in call or
                    '-fno-optimize-sibling-calls' not in call or
                    '-lfc58_driver' not in call):
                print('FAIL FC58: missing required driver argument: ' + call)
                return 1
    print('fc58 C driver: PASS (same output, PLINK, aliasing and trace-tail flags on both paths)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

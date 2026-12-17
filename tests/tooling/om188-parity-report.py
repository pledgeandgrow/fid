#!/usr/bin/env python3
"""om188-parity-report.py — compare C and native mid-end results (OM188).

For each program of the corpus (tests/opt/corpus/*.fd and tests/midend/*.fd,
or the files given), equivalent lowered modules go through the named pipelines:

  C       FID_IROPT_STATS=1 fid opt <file> --pipeline c
  native  FID_IROPT_STATS=1 fid opt <file> --pipeline native

Both runs disable envtrim. C must retain its uniform environment-word ABI;
disabling the pass on native too makes this an apples-to-apples comparison.
FID_LOWER_ALL=1 and FID_PE_PRUNE=0 retain the same lowered input population.
The report compares pass activity, per-pass instruction deltas, normalized IR
module text, and normalized IR/operation counts for each named function.

Final linked-image evidence is separate: the C path uses dump-c and $CC, the
native path uses emit, and `fid disasm` counts decoded instructions. Native
merges an IR runtime while C links a handwritten runtime, so unequal final
instruction totals alone are not optimizer defects.

A difference in tests/opt/parity-notes.txt ("<program> <pass> <reason>", one
per line; `*` for any program) is intentional and shown with its reason. IR
functions use keys such as `ir:main` or `ir-function:main`; non-function IR
uses `ir-module`. Any other difference is unexplained. --check exits 1 on an
unexplained difference or a build/disassembly failure.

    python3 tests/tooling/om188-parity-report.py [--fid release/fid.exe]
        [--cc cc] [--md build/om188-parity.md] [--check] [files ...]
"""
import argparse
import glob
import os
import re
import shlex
import subprocess
import sys
import tempfile

NOTES = 'tests/opt/parity-notes.txt'


# Only these leading fields are pass-activity counters. The stats stream also
# contains cache hit rates, timings, instruction deltas and inline-cost details;
# treating every "<words> <number>" field as a pass manufactures differences.
PASSES = {
    'dead-functions', 'envtrim', 'vsafecall', 'identical-functions-folded',
    'quietcall', 'guardcall', 'nowritecall', 'fold', 'simplify', 'branchfold',
    'branchfacts', 'sccp', 'promote', 'ipcp', 'devirt', 'gconst', 'dse',
    'dce', 'dead-allocas', 'tailcall', 'gvn', 'licm', 'iv', 'spec',
    'cdevirt', 'hofspec', 'versioned-loops', 'licmguard', 'vecdata',
    'inline2', 'vecalias', 'dynspec', 'fielddevirt', 'ivsr', 'unroll',
    'ssaexit', 'rotate', 'tagcse', 'vecsroa', 'soleown',
}

PASS_ROW = re.compile(
    r'^iropt: pass ([^:\n]+): \d+ ms \((\d+) calls?, '
    r'-(\d+) \+(\d+) instructions, peak-rss=-?\d+ bytes\)$', re.M)
FUNCTION_ROW = re.compile(r'^fn\s+([^\s(]+)\(')
INSTRUCTION_ROW = re.compile(r'^\s+%\d+\s+=\s+([A-Za-z][A-Za-z0-9_]*)\b')


def normalized(text):
    """Stable text comparison without changing IR values or instructions."""
    return '\n'.join(line.rstrip() for line in
                     text.replace('\r\n', '\n').replace('\r', '\n').splitlines()).strip()


def ir_functions(text):
    """name -> (operation count, normalized function text), plus other IR.

    IrModule_to_str prints one `fn name(...)`, a braced body and one `%id = Op`
    row per instruction. Keep every row: renumbering or dropping instructions
    would hide genuine backend differences instead of reporting them.
    """
    lines = normalized(text).splitlines()
    functions = {}
    occupied = [False] * len(lines)
    i = 0
    while i < len(lines):
        match = FUNCTION_ROW.match(lines[i])
        if not match:
            i += 1
            continue
        name = match.group(1)
        body = [lines[i]]
        occupied[i] = True
        i += 1
        closed = False
        while i < len(lines):
            body.append(lines[i])
            occupied[i] = True
            end = lines[i] == '}'
            i += 1
            if end:
                closed = True
                break
        if not closed:
            raise ValueError('unterminated IR function: ' + name)
        if name in functions:
            raise ValueError('duplicate IR function name: ' + name)
        operations = sum(bool(INSTRUCTION_ROW.match(line)) for line in body)
        functions[name] = (operations, '\n'.join(body))
    other = '\n'.join(line for line, used in zip(lines, occupied) if not used).strip()
    return functions, other


def stats(text):
    """Named pass -> activity count, excluding metrics and timing rows."""
    out = {}
    for line in text.splitlines():
        if not line.startswith('iropt:') or line.startswith('iropt: pass '):
            continue
        for part in line[len('iropt:'):].split(','):
            match = re.match(r'\s*([A-Za-z][A-Za-z0-9 ]*?)\s+(\d+)\b', part)
            if not match:
                continue
            name = match.group(1).strip().replace(' ', '-')
            if name in PASSES:
                out[name] = out.get(name, 0) + int(match.group(2))
    return out


def pass_deltas(text):
    """Named pass -> aggregate (removed, added), from OM125's complete rows."""
    out = {}
    for match in PASS_ROW.finditer(text):
        name = match.group(1).strip()
        old = out.get(name, (0, 0))
        out[name] = (old[0] + int(match.group(3)), old[1] + int(match.group(4)))
    return out


def operations(text):
    """(IR operations before, after) from the optimizer's normalized IR."""
    before, after = 0, 0
    row = re.compile(r'^iropt: instructions (\d+) -> (\d+) in \d+ ms$')
    for line in text.splitlines():
        match = row.match(line)
        if match:
            before += int(match.group(1))
            after += int(match.group(2))
    return before, after


FINAL_INSN = re.compile(
    r'^  [0-9a-f]+:  ((?:[0-9a-f]{2} )*[0-9a-f]{2}(?: \.\.)?)\s+(.*)$')


def final_operations(fid, image):
    """Decoded instructions in a final image, or (None, diagnostic)."""
    rc, out, err = run([fid, 'disasm', image], {})
    if rc != 0:
        return None, 'disassembler exited %d: %s' % (rc, (err or out).strip()[:160])
    count = 0
    for line in out.splitlines():
        match = FINAL_INSN.match(line)
        if match and not match.group(2).startswith(('.byte', '.word', '.half')):
            count += 1
    if count == 0:
        return None, 'disassembler decoded no instructions'
    return count, ''


def run(cmd, env_extra):
    env = dict(os.environ)
    env.update(env_extra)
    process = subprocess.run(cmd, env=env, capture_output=True, text=True, errors='replace')
    return process.returncode, process.stdout, process.stderr


def notes():
    result = {}
    if os.path.exists(NOTES):
        for line in open(NOTES, encoding='utf-8'):
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            fields = line.split(None, 2)
            if len(fields) == 3:
                result[(fields[0], fields[1])] = fields[2]
    return result


def reason(known, prog, key):
    return known.get((prog, key)) or known.get(('*', key)) or 'UNEXPLAINED'


def self_test():
    sample = '''; --- Function: main ---\r\nfn main(%0: *u8) -> i64 !io  \r\n{\r\n  bb0:\r\n    %1 = ConstInt  ; i64 pure\r\n    %2 = Return  ; void pure\r\n}\r\n'''
    functions, other = ir_functions(sample)
    assert functions['main'][1] == '\n'.join(normalized(sample).splitlines()[1:])
    assert functions['main'][0] == 2
    assert other == '; --- Function: main ---'
    rows = pass_deltas('iropt: pass fold: 2 ms (3 calls, -4 +1 instructions, peak-rss=20 bytes)\n')
    assert rows == {'fold': (4, 1)}
    assert normalized('a  \r\nb\r') == 'a\nb'
    try:
        ir_functions('fn broken()\n{\n  bb0:\n')
        raise AssertionError('unterminated IR function was accepted')
    except ValueError as error:
        assert 'broken' in str(error)
    print('om188 selftest: PASS')
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fid', default=os.environ.get('FID', 'release/fid.exe'))
    parser.add_argument('--cc', default=os.environ.get('CC', 'zig cc'))
    parser.add_argument('--md')
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('files', nargs='*')
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not os.path.exists(args.fid):
        print('SKIP: no compiler at %s (--fid)' % args.fid)
        return 0
    files = args.files or sorted(glob.glob('tests/opt/corpus/*.fd')) + sorted(glob.glob('tests/midend/*.fd'))
    known = notes()
    tmp = tempfile.mkdtemp(prefix='om188-')
    old_off = os.environ.get('FID_IROPT_OFF', '')
    off = ','.join(part for part in (old_off, 'envtrim') if part)
    common_env = {'FID_LOWER_ALL': '1', 'FID_PE_PRUNE': '0', 'FID_IROPT_OFF': off}
    exe_ext = '.exe' if os.name == 'nt' else ''
    rows, ir_rows, final_rows, diffs = [], [], [], []
    unexplained, failures = 0, 0
    for source in files:
        prog = os.path.splitext(os.path.basename(source))[0]
        rc_c, c_out, c_err = run(
            [args.fid, 'opt', source, '--pipeline', 'c'],
            dict(common_env, FID_IROPT_STATS='1'))
        rc_n, n_out, n_err = run(
            [args.fid, 'opt', source, '--pipeline', 'native'],
            dict(common_env, FID_IROPT_STATS='1'))
        if rc_c != 0 or rc_n != 0:
            rows.append((prog, 'opt failed (C %d, native %d)' % (rc_c, rc_n), '', '', '', '', ''))
            failures += 1
            diagnostic_text = (c_err + c_out) if rc_c != 0 else (n_err + n_out)
            diagnostic = diagnostic_text.strip().splitlines()
            diffs.append((prog, 'opt', rc_c, rc_n,
                          diagnostic[-1][:160] if diagnostic else 'optimizer failed'))
            continue
        c_text, n_text = c_err + '\n' + c_out, n_err + '\n' + n_out
        cs, ns = stats(c_text), stats(n_text)
        cd, nd = pass_deltas(c_text), pass_deltas(n_text)
        c_ops, n_ops = operations(c_text), operations(n_text)
        try:
            c_functions, _ = ir_functions(c_out)
            n_functions, _ = ir_functions(n_out)
        except ValueError as error:
            rows.append((prog, 'IR parse failed: %s' % error, '', '', '', '', ''))
            failures += 1
            continue
        if not c_functions or not n_functions:
            rows.append((prog, 'IR parse found no functions', '', '', '', '', ''))
            failures += 1
            continue

        difference_count = 0
        for name in sorted(set(cs) | set(ns)):
            c, n = cs.get(name, 0), ns.get(name, 0)
            if c == n:
                continue
            difference_count += 1
            why = reason(known, prog, name)
            unexplained += why == 'UNEXPLAINED'
            diffs.append((prog, name, c, n, why))
        for name in sorted(set(cd) | set(nd)):
            c, n = cd.get(name, (0, 0)), nd.get(name, (0, 0))
            if c == n:
                continue
            difference_count += 1
            why = reason(known, prog, name)
            unexplained += why == 'UNEXPLAINED'
            diffs.append((prog, name + '-delta', '-%d +%d' % c, '-%d +%d' % n, why))

        common = sorted(set(c_functions) & set(n_functions))
        c_only = sorted(set(c_functions) - set(n_functions))
        n_only = sorted(set(n_functions) - set(c_functions))
        changed = []
        for name in common:
            if c_functions[name][1] == n_functions[name][1]:
                continue
            changed.append(name)
            difference_count += 1
            key = 'ir:' + name
            why = reason(known, prog, key)
            unexplained += why == 'UNEXPLAINED'
            diffs.append((prog, key, c_functions[name][0], n_functions[name][0], why))
        for name, lane in [(name, 'C-only') for name in c_only] + [(name, 'native-only') for name in n_only]:
            difference_count += 1
            key = 'ir-function:' + name
            why = reason(known, prog, key)
            unexplained += why == 'UNEXPLAINED'
            functions = c_functions if lane == 'C-only' else n_functions
            diffs.append((prog, key, functions[name][0] if lane == 'C-only' else 'missing',
                          functions[name][0] if lane == 'native-only' else 'missing', why))
        module_equal = normalized(c_out) == normalized(n_out)
        if not module_equal and not changed and not c_only and not n_only:
            difference_count += 1
            why = reason(known, prog, 'ir-module')
            unexplained += why == 'UNEXPLAINED'
            diffs.append((prog, 'ir-module', len(normalized(c_out)), len(normalized(n_out)), why))

        c_after = sum(value[0] for value in c_functions.values())
        n_after = sum(value[0] for value in n_functions.values())
        ir_rows.append((prog, len(common), len(c_only), len(n_only), len(changed),
                        c_after, n_after, 'yes' if module_equal else 'no'))
        rows.append((prog, '%d differences' % difference_count,
                     '%d -> %d' % c_ops, '%d -> %d' % n_ops,
                     len(c_functions), len(n_functions), ''))

        # Build final images only after the equivalent IR comparison. Their
        # runtime populations intentionally differ and are reported separately.
        cfile = os.path.join(tmp, prog + '.c')
        exe = os.path.join(tmp, prog + exe_ext)
        rc_dump, c_source, dump_err = run(
            [args.fid, 'dump-c', source], dict(common_env, FID_C_IROPT='1'))
        rc_emit, emit_out, emit_err = run([args.fid, 'emit', source, '-o', exe], common_env)
        if rc_dump != 0 or rc_emit != 0:
            final_rows.append((prog, 'build failed (C %d, native %d)' % (rc_dump, rc_emit), '', '', ''))
            failures += 1
            diagnostic = (dump_err if rc_dump != 0 else emit_err + emit_out).strip().splitlines()
            diffs.append((prog, 'final-build', rc_dump, rc_emit,
                          diagnostic[-1][:160] if diagnostic else 'build failed'))
            continue
        with open(cfile, 'w', encoding='utf-8', newline='\n') as output:
            output.write(c_source)
        obj = os.path.join(tmp, prog + '.o')
        cc = shlex.split(args.cc)
        compiled = subprocess.run(cc + ['-O2', '-w', '-c', cfile, '-o', obj],
                                  capture_output=True, text=True, errors='replace')
        obj_bytes = ''
        if compiled.returncode == 0 and os.path.exists(obj):
            obj_bytes = str(os.path.getsize(obj))
        else:
            failures += 1
            first_error = next((line for line in (compiled.stderr + compiled.stdout).splitlines()
                                if 'error:' in line), 'C compiler exited %d' % compiled.returncode)
            diffs.append((prog, 'C-object', 0, 0, first_error[:160]))
        rows[-1] = rows[-1][:-1] + (obj_bytes,)

        cexe = os.path.join(tmp, prog + '-c' + exe_ext)
        link = cc + ['-O2', '-w', cfile, '-o', cexe]
        if os.name == 'nt':
            link.append('-lws2_32')
        else:
            link += ['-lm', '-lpthread', '-ldl']
            if 'zig' in args.cc:
                link.append('-lunwind')
        linked = subprocess.run(link, capture_output=True, text=True, errors='replace')
        c_final, n_final = None, None
        c_bytes, n_bytes = '', ''
        if os.path.exists(exe):
            n_bytes = str(os.path.getsize(exe))
            n_final, problem = final_operations(args.fid, exe)
            if problem:
                failures += 1
                diffs.append((prog, 'native-final', 0, 0, problem))
        if linked.returncode != 0:
            failures += 1
            first_error = next((line for line in (linked.stderr + linked.stdout).splitlines()
                                if 'error:' in line), 'C linker exited %d' % linked.returncode)
            diffs.append((prog, 'C-final', 0, 0, first_error[:160]))
        else:
            c_bytes = str(os.path.getsize(cexe))
            c_final, problem = final_operations(args.fid, cexe)
            if problem:
                failures += 1
                diffs.append((prog, 'C-final', 0, 0, problem))
        final_rows.append((prog, c_final if c_final is not None else 'failed',
                           n_final if n_final is not None else 'failed', c_bytes, n_bytes))

    out = ['# C/native mid-end parity (OM188)', '',
           'Compiler: `%s`; programs: %d. Both `fid opt` runs use the same lowered module and disable envtrim for ABI-neutral comparison. Pass deltas are net removed/added IR instructions; timing and host RSS are deliberately excluded.' % (args.fid, len(files)), '',
           '| program | comparison | C IR ops before -> after | native IR ops before -> after | C functions | native functions | C object bytes |',
           '|---|---|---|---|---:|---:|---:|']
    out += ['| %s | %s | %s | %s | %s | %s | %s |' % row for row in rows]
    out += ['', '| program | common functions | C-only | native-only | normalized IR differs | C function ops | native function ops | whole module equal |',
            '|---|---:|---:|---:|---:|---:|---:|---|']
    out += ['| %s | %s | %s | %s | %s | %s | %s | %s |' % row for row in ir_rows]
    out += ['', 'Final instruction counts include different runtime implementations and are evidence, not a requirement that the totals match.', '',
            '| program | C final instructions | native final instructions | C exe bytes | native exe bytes |',
            '|---|---:|---:|---:|---:|']
    out += ['| %s | %s | %s | %s | %s |' % row for row in final_rows]
    out += ['', '| program | item | C | native | note |', '|---|---|---:|---:|---|']
    out += ['| %s | %s | %s | %s | %s |' % row for row in diffs]
    out += ['', '%d differences, %d unexplained, %d build failures (explain intentional differences in %s)' %
            (len(diffs), unexplained, failures, NOTES)]
    text = '\n'.join(out) + '\n'
    if args.md:
        os.makedirs(os.path.dirname(args.md) or '.', exist_ok=True)
        with open(args.md, 'w', encoding='utf-8', newline='\n') as output:
            output.write(text)
        print('wrote', args.md)
    print(text)
    if args.check and (unexplained or failures):
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())

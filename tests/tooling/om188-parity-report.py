#!/usr/bin/env python3
"""om188-parity-report.py — optimisation-roadmap OM188: what the mid-end
does on the C path compared with the native path, per program.

For each program of the corpus (tests/opt/corpus/*.fd and
tests/midend/*.fd, or the files given), the mid-end runs twice:
  C       `FID_C_IROPT=1 FID_IROPT_STATS=1 fid dump-c <file>`
  native  `FID_IROPT_STATS=1 fid emit <file> -o <exe>`
and the named `iropt: <pass> <n>, ...` activity counters of each are read
into pass -> count. Both paths lower the same complete module: FID_LOWER_ALL=1
and FID_PE_PRUNE=0 disable the otherwise different pruning points. A counter
that differs on the two paths is a parity difference. The normalized IR operation totals before/after the mid-end, final decoded
instruction counts from `fid disasm`, and final sizes are reported too. The C
path is compiled to an object and linked to an executable with $CC; the native
executable holds its runtime, so final counts and sizes are not expected to be
equal across backends.

A difference listed in tests/opt/parity-notes.txt ("<program> <pass>
<reason>", one per line; `*` for any program) is intentional and shown
with its reason; any other is reported as unexplained.

    python3 tests/tooling/om188-parity-report.py [--fid release/fid.exe]
        [--md build/om188-parity.md] [--check] [files ...]
--check exits 1 on an unexplained difference or a build/disassembly failure.
"""
import argparse
import glob
import os
import re
import subprocess
import sys
import tempfile

NOTES = 'tests/opt/parity-notes.txt'


# Only these leading fields are pass-activity counters.  The stats stream also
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


def stats(text):
    """Named pass -> activity count, excluding metrics and timing rows."""
    out = {}
    for line in text.splitlines():
        if not line.startswith('iropt:') or line.startswith('iropt: pass '):
            continue
        for part in line[len('iropt:'):].split(','):
            m = re.match(r'\s*([A-Za-z][A-Za-z0-9 ]*?)\s+(\d+)\b', part)
            if not m:
                continue
            name = m.group(1).strip().replace(' ', '-')
            if name in PASSES:
                out[name] = out.get(name, 0) + int(m.group(2))
    return out


def operations(text):
    """(IR operations before, after) from the optimizer's normalized IR."""
    before, after = 0, 0
    row = re.compile(r'^iropt: instructions (\d+) -> (\d+) in \d+ ms$')
    for line in text.splitlines():
        m = row.match(line)
        if m:
            before += int(m.group(1))
            after += int(m.group(2))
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
        m = FINAL_INSN.match(line)
        if m and not m.group(2).startswith(('.byte', '.word', '.half')):
            count += 1
    if count == 0:
        return None, 'disassembler decoded no instructions'
    return count, ''


def run(cmd, env_extra):
    env = dict(os.environ)
    env.update(env_extra)
    p = subprocess.run(cmd, env=env, capture_output=True, text=True, errors='replace')
    return p.returncode, p.stdout, p.stderr


def notes():
    n = {}
    if os.path.exists(NOTES):
        for line in open(NOTES, encoding='utf-8'):
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            f = line.split(None, 2)
            if len(f) == 3:
                n[(f[0], f[1])] = f[2]
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fid', default=os.environ.get('FID', 'release/fid.exe'))
    ap.add_argument('--cc', default=os.environ.get('CC', 'zig cc'))
    ap.add_argument('--md')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('files', nargs='*')
    a = ap.parse_args()
    if not os.path.exists(a.fid):
        print('SKIP: no compiler at %s (--fid)' % a.fid)
        return 0
    files = a.files or sorted(glob.glob('tests/opt/corpus/*.fd')) + sorted(glob.glob('tests/midend/*.fd'))
    known = notes()
    tmp = tempfile.mkdtemp(prefix='om188-')
    # Compare the same input population. Normally C prunes during lowering and
    # pe_ir prunes again after lowering, which makes whole-module counters and
    # normalized IR totals incomparable rather than merely different.
    common_env = {'FID_LOWER_ALL': '1', 'FID_PE_PRUNE': '0'}
    exe_ext = '.exe' if os.name == 'nt' else ''
    rows, final_rows, diffs, unexplained, failures = [], [], [], 0, 0
    for f in files:
        prog = os.path.splitext(os.path.basename(f))[0]
        cfile = os.path.join(tmp, prog + '.c')
        rc_c, c_out, c_err = run([a.fid, 'dump-c', f], dict(common_env, FID_C_IROPT='1', FID_IROPT_STATS='1'))
        exe = os.path.join(tmp, prog + exe_ext)
        rc_n, n_out, n_err = run([a.fid, 'emit', f, '-o', exe], dict(common_env, FID_IROPT_STATS='1'))
        if rc_c != 0 or rc_n != 0:
            rows.append((prog, 'build failed (C %d, native %d)' % (rc_c, rc_n), '', '', '', ''))
            failures += 1
            continue
        c_text, n_text = c_err + c_out[:0], n_err + n_out
        cs, ns = stats(c_text), stats(n_text)
        c_ops, n_ops = operations(c_text), operations(n_text)
        # sizes
        obj_bytes = ''
        open(cfile, 'w', encoding='utf-8').write(c_out)
        obj = os.path.join(tmp, prog + '.o')
        cc = a.cc.split() + ['-O2', '-w', '-c', cfile, '-o', obj]
        cc_result = subprocess.run(cc, capture_output=True, text=True, errors='replace')
        if cc_result.returncode == 0 and os.path.exists(obj):
            obj_bytes = str(os.path.getsize(obj))
        else:
            obj_bytes = 'C compile failed'
            failures += 1
            first_error = next((line for line in (cc_result.stderr + cc_result.stdout).splitlines()
                                if 'error:' in line), 'C compiler exited %d' % cc_result.returncode)
            diffs.append((prog, 'C-object', 0, 0, first_error))
        exe_bytes = str(os.path.getsize(exe)) if os.path.exists(exe) else ''

        # Final operation counts come from real linked images on both paths.
        cexe = os.path.join(tmp, prog + '-c' + exe_ext)
        link = a.cc.split() + ['-O2', '-w', cfile, '-o', cexe]
        if os.name == 'nt':
            link.append('-lws2_32')
        else:
            link += ['-lm', '-lpthread', '-ldl']
            if 'zig' in a.cc:
                link.append('-lunwind')
        linked = subprocess.run(link, capture_output=True, text=True, errors='replace')
        if linked.returncode != 0:
            final_rows.append((prog, 'link failed', ''))
            failures += 1
            first_error = next((line for line in (linked.stderr + linked.stdout).splitlines()
                                if 'error:' in line), 'C linker exited %d' % linked.returncode)
            diffs.append((prog, 'C-final', 0, 0, first_error))
        else:
            c_final, c_problem = final_operations(a.fid, cexe)
            n_final, n_problem = final_operations(a.fid, exe)
            final_rows.append((prog, c_final if c_final is not None else 'failed',
                               n_final if n_final is not None else 'failed'))
            for lane, problem in (('C-final', c_problem), ('native-final', n_problem)):
                if problem:
                    failures += 1
                    diffs.append((prog, lane, 0, 0, problem))
        nd = 0
        for p in sorted(set(cs) | set(ns)):
            c, n = cs.get(p, 0), ns.get(p, 0)
            if c == n:
                continue
            nd += 1
            why = known.get((prog, p)) or known.get(('*', p))
            if not why:
                unexplained += 1
            diffs.append((prog, p, c, n, why or 'UNEXPLAINED'))
        if c_ops != n_ops:
            why = known.get((prog, 'ir-operations')) or known.get(('*', 'ir-operations'))
            if not why:
                unexplained += 1
            diffs.append((prog, 'ir-operations', c_ops[1], n_ops[1], why or 'UNEXPLAINED'))
            nd += 1
        rows.append((prog, '%d passes, %d differ' % (len(set(cs) | set(ns)), nd),
                     '%d -> %d' % c_ops, '%d -> %d' % n_ops, obj_bytes, exe_bytes))
    out = ['# C/native mid-end parity (OM188)', '',
           'Compiler: `%s`; programs: %d. Pass counters use each pass’s reported activity unit; IR operations are normalized IR before -> after the mid-end.' % (a.fid, len(files)), '',
           '| program | passes | C IR ops | native IR ops | C object bytes | native exe bytes |', '|---|---|---|---|---|---|']
    out += ['| %s | %s | %s | %s | %s | %s |' % r for r in rows]
    out += ['', '| program | C final instructions | native final instructions |', '|---|---|---|']
    out += ['| %s | %s | %s |' % r for r in final_rows]
    out += ['', '| program | pass | C | native | note |', '|---|---|---|---|---|']
    out += ['| %s | %s | %d | %d | %s |' % d for d in diffs]
    out += ['', '%d differences, %d unexplained, %d build failures (explain intentional differences in %s)' %
            (len(diffs), unexplained, failures, NOTES)]
    text = '\n'.join(out) + '\n'
    if a.md:
        os.makedirs(os.path.dirname(a.md) or '.', exist_ok=True)
        open(a.md, 'w', encoding='utf-8').write(text)
        print('wrote', a.md)
    print(text)
    if a.check and (unexplained or failures):
        return 1
    return 0


sys.exit(main())

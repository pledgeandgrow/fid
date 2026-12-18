#!/usr/bin/env python3
"""om50-detection-check.py — optimisation-roadmap OM50: the detection side of
the C generator's feature gates (runs fid dump-c, needs no C compiler).

codegen_c.fd writes parts of the runtime only when the program uses them:
`if g_c_<flag> {`, set by cg_compute_bare_prims from the live calls of the
builtins, types and attributes each feature is made of. The static half is
om50-feature-gate-check.py (no gated function named outside its gate). This
is the live half: for every flag, the smallest program in
tests/tooling/om50/ that clearly uses the feature (one live call of a
builtin the detector looks for) must switch the gate on — every C function
the gate defines must be in that program's C — and hello
(tests/bootstrap/hello.fd), which uses none of the ten features, must leave
every one of them out of its C (the kept prototypes do not count).

If a detector does not fire for a program that clearly uses the feature,
that is a finding and this check fails on it.

  python3 tests/tooling/om50-detection-check.py            # every flag
  python3 tests/tooling/om50-detection-check.py g_c_ml     # one flag
  FID=<compiler> python3 tests/tooling/om50-detection-check.py
Exit 1 when a probe fails to switch its gate on, or a gate's functions stay
in hello's C, or a flag has no probe program.
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'compiler' / 'codegen_c.fd'
PROBE_DIR = ROOT / 'tests' / 'tooling' / 'om50'
HELLO = ROOT / 'tests' / 'bootstrap' / 'hello.fd'

# The same shape om50-feature-gate-check.py reads: the definition the gate
# writes (a prototype's `);` does not match, the `{` does).
DEF = re.compile(r'wln\(self, "(?:static )?(?:inline )?[A-Za-z_][A-Za-z0-9_ ]*?[ *]+\**([A-Za-z_][A-Za-z0-9_]*)\([^;]*\{')

# A definition in the generated C: `name(...` with `{` after the parameter
# list (the body may follow on the same line). A kept prototype ends with
# ';' and does not count.
IN_C_PATTERN = r'\b%s\s*\([^;{}]*\)\s*\{'


def in_c(c_text, name):
    return re.search(IN_C_PATTERN % re.escape(name), c_text) is not None


def gate_defs(flag):
    """The C functions every `if <flag> {` block in codegen_c.fd defines."""
    lines = SRC.read_text(encoding='utf-8').split('\n')
    out = []
    i = 0
    while i < len(lines):
        if lines[i].strip() == 'if %s {' % flag:
            ind = len(lines[i]) - len(lines[i].lstrip())
            j = i + 1
            while j < len(lines) and not (lines[j].strip() == '}' and len(lines[j]) - len(lines[j].lstrip()) == ind):
                m = DEF.search(lines[j])
                if m:
                    out.append(m.group(1))
                j += 1
            i = j
        i += 1
    return out


def run_dump_c(fid, src, out_path):
    """dump-c of one program into out_path; None on failure (stderr shown)."""
    env = dict(os.environ)
    env['FID_HOME'] = str(ROOT)
    # The source file comes before the flags: the released compiler takes
    # the first argument after the subcommand as the source.
    r = subprocess.run([str(fid), 'dump-c', str(src), '--no-cache'],
                       text=True, stdout=open(out_path, 'w', encoding='utf-8'),
                       stderr=subprocess.PIPE, timeout=120, cwd=str(ROOT), env=env)
    if r.returncode != 0:
        sys.stdout.write('     dump-c failed for %s:\n' % Path(src).name)
        for line in r.stderr.split('\n')[:12]:
            sys.stdout.write('       %s\n' % line)
        return False
    return True


def main():
    fid = Path(os.environ.get('FID', 'release/fid.exe'))
    if not fid.is_absolute():
        fid = ROOT / fid
    if not fid.exists():
        print('SKIP: no compiler at %s (set FID=)' % fid)
        return 0

    # The flags of om50-feature-gate-check.py: every `var g_c_X: bool = true;`
    # that has at least one `if g_c_X {` gate in codegen_c.fd.
    text = SRC.read_text(encoding='utf-8')
    flags = sorted(set(re.findall(r'^var (g_c_[a-z_0-9]+): bool = true;', text, re.M)))
    flags = [f for f in flags if gate_defs(f)]
    want = [a for a in sys.argv[1:] if a.startswith('g_c_')]
    if want:
        flags = want

    tmp = Path(tempfile.mkdtemp(prefix='om50-detect-'))
    bad = 0
    try:
        hello_c = tmp / 'hello.c'
        if not run_dump_c(fid, HELLO, hello_c):
            print('FAIL: hello (tests/bootstrap/hello.fd) does not dump-c')
            return 1
        hello_text = hello_c.read_text(encoding='utf-8', errors='replace')

        for flag in flags:
            name = flag[len('g_c_'):]
            probe = PROBE_DIR / ('om50_%s.fd' % name)
            defs = gate_defs(flag)
            if not probe.exists():
                print('%-16s no probe program %s' % (flag, probe.relative_to(ROOT)))
                bad += 1
                continue
            probe_c = tmp / ('%s.c' % name)
            if not run_dump_c(fid, probe, probe_c):
                bad += 1
                continue
            probe_text = probe_c.read_text(encoding='utf-8', errors='replace')
            missing = [d for d in defs if not in_c(probe_text, d)]
            kept = [d for d in defs if in_c(hello_text, d)]
            # A probe may also switch on flags the feature implies; that is
            # fine here: each flag is judged only on its own functions.
            if missing:
                print('%-16s FAIL: %d of %d gate function(s) missing from the probe C: %s'
                      % (flag, len(missing), len(defs), ', '.join(missing[:6])))
                bad += 1
            else:
                print('%-16s ok: all %d gate function(s) in %s C'
                      % (flag, len(defs), probe.name))
            if kept:
                print('%-16s FAIL: %d gate function(s) still in hello C: %s'
                      % (flag, len(kept), ', '.join(kept[:6])))
                bad += 1
    finally:
        for p in tmp.glob('*'):
            p.unlink()
        tmp.rmdir()

    if bad:
        print('FAIL: %d detection problem(s)' % bad)
        return 1
    print('PASS: %d flag(s), every probe switches its gate on, hello keeps none of them' % len(flags))
    return 0


if __name__ == '__main__':
    sys.exit(main())

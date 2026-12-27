#!/usr/bin/env python3
"""om50-feature-gate-check.py — optimisation-roadmap OM50: a runtime part the
C generator leaves out must not be named by the C it still writes (static:
reads compiler/codegen_c.fd, no build).

The C runtime is written in parts, some under a feature flag
(`if g_c_json { ... }`, set by cg_compute_bare_prims from the live calls).
For each flag this finds the C functions its blocks define and every
`wln(self, ...)` line outside those blocks that names one. A use is
allowed when
  - it is a prototype (`type name(...);`),
  - it sits under a flag that implies this one (IMPLIES: the JSON/HTTP
    block answers through p_socket_write, so g_c_json forces g_c_net),
  - or it is listed in ALLOWED with the reason the use is only written
    when the feature is on (a call the generator writes only for a live
    call of a builtin that sets the flag).
Anything else is a part that could be left out while the C still calls it:
a C compile or link error in the program that does not use the feature.
That is the error this check moves from the C compiler to the gate.

  python3 tests/tooling/om50-feature-gate-check.py           # every flag
  python3 tests/tooling/om50-feature-gate-check.py g_c_net   # one flag
Exit 1 when a use is neither allowed nor implied.
"""
import re
import sys

SRC = 'compiler/codegen_c.fd'

# flag: the flags whose blocks may use it (cg_compute_bare_prims sets the
# key flag whenever one of these is set)
IMPLIES = {
    'g_c_net': ['g_c_json'],
    'g_c_conc': ['g_c_net', 'g_c_json'],
}

# (flag, substring of the generator line): why it is written only with
# the feature on
ALLOWED = [
    ('g_c_net', 'p_socket_write_str(" + val_name',
     'gen_inst rewrites a two-argument p_socket_write call: written only for a live p_socket_write, which sets g_c_net'),
    ('g_c_ml', 'p_tensor_to_str(',
     'a print or to_str of a Tensor-typed value: a live Tensor value sets g_c_ml (cg_om43_tensor_ty)'),
    ('g_c_ml', '"    p_autograd_begin();"', 'Inst::GradBegin, which sets g_c_ml'),
    ('g_c_ml', '"    p_autograd_end();"', 'Inst::GradEnd, which sets g_c_ml'),
    ('g_c_ml', '"    p_autograd_backward(" + lossarg', 'Inst::Backward, which sets g_c_ml'),
]

# flag: generator functions whose whole output belongs to the flag's part.
# Checked: every call of one must itself sit inside a gate of the flag.
GATED_FNS = {
    'g_c_ml': ['cg_emit_tp_runtime'],
    'g_c_conc': ['cg_emit_registrations'],
}


def fn_ranges(lines, name):
    """Lines of the Fides function `name` (its `fn` line to its closing brace)."""
    out = []
    for i, l in enumerate(lines):
        if re.match(r'^(pub )?fn %s\(' % re.escape(name), l):
            j = i + 1
            while j < len(lines) and lines[j] != '}':
                j += 1
            out.append((i, j))
    return out

DEF = re.compile(r'wln\(self, "(?:static )?(?:inline )?[A-Za-z_][A-Za-z0-9_ ]*?[ *]+\**([A-Za-z_][A-Za-z0-9_]*)\([^;]*\{')


def braces(line):
    """`{` minus `}` of a line, outside its strings, characters and comment."""
    line = re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])\'', '', line)
    line = line.split('//', 1)[0]
    return line.count('{') - line.count('}')


def gates(lines, flag):
    """(first, last) line of every `if <flag> {` block, by its braces (the
    body of a long block is not always indented)."""
    out = []
    i = 0
    while i < len(lines):
        if lines[i].strip() == 'if %s {' % flag:
            depth = 1
            j = i + 1
            while j < len(lines):
                depth += braces(lines[j])
                if depth <= 0:
                    break
                j += 1
            out.append((i, j))
            i = j
        i += 1
    return out


def main():
    lines = open(SRC, encoding='utf-8').read().split('\n')
    flags = sorted(set(re.findall(r'^var (g_c_[a-z_0-9]+): bool = true;', '\n'.join(lines), re.M)))
    want = [a for a in sys.argv[1:] if a.startswith('g_c_')]
    if want:
        flags = want
    bad = 0
    checked = 0
    for flag in flags:
        gs = gates(lines, flag)
        if not gs:
            continue
        checked += 1
        ok_ranges = list(gs)
        for other in IMPLIES.get(flag, []):
            ok_ranges += gates(lines, other)
        in_gate = lambda n: any(a <= n <= b for a, b in gs)
        part = list(gs)
        for gf in GATED_FNS.get(flag, []):
            calls = [n for n, l in enumerate(lines) if re.search(r'\b%s\(self' % re.escape(gf), l)
                     and not re.match(r'^(pub )?fn ', l)]
            stray = [n for n in calls if not in_gate(n)]
            for n in stray:
                print('  %s:%d calls %s outside every `if %s` gate' % (SRC, n + 1, gf, flag))
            bad += len(stray)
            part += fn_ranges(lines, gf)
        ok_ranges += part[len(gs):]
        inside = lambda n: any(a <= n <= b for a, b in ok_ranges)
        syms = set()
        for a, b in part:
            for l in lines[a:b]:
                m = DEF.search(l)
                if m:
                    syms.add(m.group(1))
        uses = []
        for n, l in enumerate(lines):
            if inside(n) or 'wln(self' not in l:
                continue
            for s in syms:
                if not re.search(r'\b%s\b' % re.escape(s), l):
                    continue
                c = l.split('wln(self,', 1)[1]
                if re.search(r'"\s*(?:static\s+)?[A-Za-z_][A-Za-z0-9_ ]*[ *]+\**%s\([^)]*\);"' % re.escape(s), c):
                    continue  # a prototype
                if re.match(r'\s*"\s*//', c):
                    continue  # a C comment
                if any(f == flag and sub in l for f, sub, _ in ALLOWED):
                    continue
                uses.append((n + 1, s, l.strip()))
        print('%-12s %d block(s), %d function(s), %d use(s) outside' % (flag, len(gs), len(syms), len(uses)))
        for n, s, l in uses:
            print('  %s:%d names %s: %s' % (SRC, n, s, l[:150]))
        bad += len(uses)
    if bad:
        print('FAIL: %d use(s) of a gated runtime function outside its gate' % bad)
        return 1
    print('PASS: %d feature flag(s), no gated function named outside its gate' % checked)
    return 0


if __name__ == '__main__':
    sys.exit(main())

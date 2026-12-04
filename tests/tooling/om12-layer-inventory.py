#!/usr/bin/env python3
"""om12-layer-inventory.py — optimisation-roadmap OM12: which layer each
runtime-looking function belongs to (static: reads the source, no build).

The prefixes `p_`, `__`, `pe_` and `nat_` mix several kinds of function.
Every function with one of those prefixes (and `pert_`, `pet_`, `ped_`,
`Vec_`/`HashMap_`/`Str_` of core) is put in exactly one layer:

  c-runtime     handwritten C the C generator writes (compiler/codegen_c.fd
                `wln(self, "...")` definitions at file scope)
  core          a Fides function of stdlib/core.fd (the language's own
                runtime: Vec, HashMap, strings, ownership)
  pe-runtime    a Fides function of stdlib/pe_runtime/*.fd (pe_ir's runtime;
                builtin p_X runs pert_X there)
  nat-runtime   a Fides function of stdlib/linux_runtime/*.fd (nat_ir's
                runtime: Linux targets, --nat Windows, darwin, wasi)
  compiler      a function of compiler/*.fd itself (pe_*, nat_* of the
                backends: code that runs in the compiler, not in programs)

A name defined in more than one of c-runtime, core, pe-runtime and
nat-runtime is reported: the same name in two layers is the trap of
AGENTS.md (a builtin that core also defines as a Fides function gets its
arguments with the `__env` word first). Backend runtimes that implement
the same builtin for their own backend (a p_X in both pe-runtime and
nat-runtime) are expected and listed apart as `per-backend`.

  python3 tests/tooling/om12-layer-inventory.py            # summary
  python3 tests/tooling/om12-layer-inventory.py --table    # every name
  python3 tests/tooling/om12-layer-inventory.py --layer core
  python3 tests/tooling/om12-layer-inventory.py --check    # gate
--check fails (exit 1) when a name is defined both by the C runtime and by
core and is not in KNOWN_SHARED below (each entry says why it may be).
"""
import glob
import os
import re
import sys

PREFIXES = ('p_', '__', 'pe_', 'nat_', 'pert_', 'pet_', 'ped_', 'Vec_', 'HashMap_', 'Str_', 'Box_')

# C runtime and core both define these; each is a deliberate pair.
# (name: reason). A new overlap must be added here with its reason, or
# renamed: see AGENTS.md "a runtime builtin that core also defines".
KNOWN_SHARED = {
}

C_DEF = re.compile(r'^(?!typedef\b|return\b|if\b|while\b|for\b|switch\b|else\b|do\b|case\b|goto\b)'
                   r'(?:static\s+|inline\s+|extern\s+|const\s+|unsigned\s+|signed\s+|struct\s+|volatile\s+|__attribute__\(\([^)]*\)\)\s+)*'
                   r'[A-Za-z_][A-Za-z0-9_]*[\s\*]+\**([A-Za-z_][A-Za-z0-9_]*)\s*\([^;]*\)\s*\{')
WLN = re.compile(r'^\s*wln\(self,\s*"((?:[^"\\]|\\.)*)"\);')
FD_FN = re.compile(r'^\s*(?:pub\s+)?(?:@[A-Za-z_]+(?:\([^)]*\))?\s+)*fn\s+([A-Za-z_][A-Za-z0-9_]*)\s*[(<]')


def wanted(name):
    return name.startswith(PREFIXES)


def c_runtime():
    out = {}
    with open('compiler/codegen_c.fd', encoding='utf-8') as f:
        for no, line in enumerate(f, 1):
            m = WLN.match(line)
            if not m:
                continue
            c = m.group(1).replace('\\"', '"').replace('\\\\', '\\')
            if c[:1].isspace():
                continue
            d = C_DEF.match(c)
            if d and wanted(d.group(1)):
                out.setdefault(d.group(1), 'compiler/codegen_c.fd:%d' % no)
    return out


def fd_fns(paths):
    out = {}
    for p in paths:
        with open(p, encoding='utf-8') as f:
            for no, line in enumerate(f, 1):
                m = FD_FN.match(line)
                if m and wanted(m.group(1)):
                    out.setdefault(m.group(1), '%s:%d' % (p.replace(os.sep, '/'), no))
    return out


def main():
    args = sys.argv[1:]
    layers = [
        ('c-runtime', c_runtime()),
        ('core', fd_fns(['stdlib/core.fd'])),
        ('pe-runtime', fd_fns(sorted(glob.glob('stdlib/pe_runtime/*.fd')))),
        ('nat-runtime', fd_fns(sorted(glob.glob('stdlib/linux_runtime/*.fd')))),
        ('compiler', fd_fns(sorted(glob.glob('compiler/*.fd')))),
    ]
    runtime_layers = ('c-runtime', 'core', 'pe-runtime', 'nat-runtime')
    where = {}
    for lname, names in layers:
        for n, at in names.items():
            where.setdefault(n, []).append((lname, at))

    # one layer per name: the first runtime layer that defines it, else
    # compiler
    def layer_of(n):
        ls = [l for l, _ in where[n]]
        for l in runtime_layers:
            if l in ls:
                return l
        return 'compiler'

    shared = []      # c-runtime and core: the trap
    per_backend = [] # pe-runtime and nat-runtime, or a backend runtime and core/C
    for n in sorted(where):
        ls = sorted(set(l for l, _ in where[n] if l in runtime_layers))
        if len(ls) < 2:
            continue
        if 'c-runtime' in ls and 'core' in ls:
            shared.append(n)
        else:
            per_backend.append(n)

    if '--layer' in args:
        want = args[args.index('--layer') + 1]
        for n in sorted(where):
            if layer_of(n) == want:
                print('%s  %s' % (n, where[n][0][1]))
        return 0

    if '--table' in args:
        print('| name | layer | also defined in |')
        print('|---|---|---|')
        for n in sorted(where):
            l = layer_of(n)
            also = ', '.join('%s (%s)' % (x, at) for x, at in where[n] if x != l)
            print('| `%s` | %s | %s |' % (n, l, also or '-'))
        return 0

    counts = {}
    for n in where:
        counts[layer_of(n)] = counts.get(layer_of(n), 0) + 1
    print('OM12 layer inventory: %d names with a runtime prefix' % len(where))
    for lname, _ in layers:
        print('  %-12s %5d' % (lname, counts.get(lname, 0)))
    print('defined by both the C runtime and core: %d' % len(shared))
    for n in shared:
        tag = 'known' if n in KNOWN_SHARED else 'NEW'
        print('  %-28s %s  %s' % (n, tag, '; '.join(at for _, at in where[n] if _ in ('c-runtime', 'core'))))
    print('defined by more than one backend runtime (expected): %d' % len(per_backend))

    if '--check' in args:
        bad = [n for n in shared if n not in KNOWN_SHARED]
        stale = [n for n in KNOWN_SHARED if n not in shared]
        for n in stale:
            print('note: KNOWN_SHARED names %s, which is no longer in both layers' % n)
        if bad:
            print('FAIL: %d name(s) defined by both the C runtime and core without a reason in KNOWN_SHARED' % len(bad))
            return 1
        print('PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())

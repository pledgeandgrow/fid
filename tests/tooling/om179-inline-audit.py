#!/usr/bin/env python3
"""om179-inline-audit.py — optimisation-roadmap OM179: the inline-versus-call
class of every hot runtime helper (static: reads the source, no build).

A helper is in one of four classes, read from how it is written:

  always-inline    C with __attribute__((always_inline))
  compiler-inline  C `static inline`, or a core function the C generator
                   special-cases at the call (codegen_c.fd compares the
                   callee's name with it: the Vec fast paths, Str_dup, ...)
                   or that is a C runtime root the generator writes inline
  runtime-call     an ordinary C function or core Fides function: a call
  cold             C marked cold or noinline (P_COLD, P_ALLOC_COLD,
                   P_NOINLINE, P_MN_NOINLINE, P_ALLOC_OUT): kept out of
                   the hot path on purpose

The hot list is HOT below (allocation, strings, Vec, HashMap, printing,
the trace frames), or names one per line from `--hot FILE` (for example
the top of `fid profile`). With `--profile FILE` (lines "<count> <name>"
or "<name> <count>", such as a sampler's report) each helper gets its
samples, and a runtime-call helper in the top 20 is flagged: that is the
measurement a class has to answer to.

  python3 tests/tooling/om179-inline-audit.py
  python3 tests/tooling/om179-inline-audit.py --hot names.txt --profile prof.txt
  python3 tests/tooling/om179-inline-audit.py --check
--check fails (exit 1) when a hot helper is defined nowhere (renamed or
removed: update HOT) or is defined both as C and as a core function.
"""
import re
import sys

HOT = [
    # allocation and ownership
    'p_malloc', 'p_free', 'p_str_alloc', 'p_str_alloc_c', 'p_str_own_c',
    'Str_dup', 'Str_drop', 'Box_dup', 'Box_drop_t', 'vec_buf_alloc', 'vec_buf_free',
    # strings
    'p_str_concat', 'p_str_equal', 'str_equal', 'str_len', 'p_str_length',
    'p_to_str', 'str_slice', 'p_string_char_at', 'p_str_hash',
    # Vec
    'Vec_new', 'Vec_push', 'Vec_get', 'Vec_set', 'Vec_len', 'Vec_pop',
    'Vec_is_empty', 'Vec_push_mem', 'Vec_set_mem', 'Vec_share',
    # HashMap
    'HashMap_new', 'HashMap_get', 'HashMap_insert', 'HashMap_contains',
    'HashMap_share',
    # printing
    'p_print_str', 'p_print_int', 'p_print_newline', 'p_print_float',
    # traces
    '__p_trace_push', '__p_trace_pop',
]

WLN = re.compile(r'^\s*wln\(self,\s*"((?:[^"\\]|\\.)*)"\);')
C_DEF = re.compile(r'^((?:[A-Za-z_][A-Za-z0-9_]*(?:\(\([^)]*\)\))?[\s\*]+)+)\**([A-Za-z_][A-Za-z0-9_]*)\s*\([^;]*\)\s*\{')
FD_FN = re.compile(r'^\s*(?:pub\s+)?((?:@[A-Za-z_]+(?:\([^)]*\))?\s+)*)fn\s+([A-Za-z_][A-Za-z0-9_]*)\s*[(<]')
SPECIAL = re.compile(r'\b(?:cn|name|fname|callee|n|dn)\s*==\s*"([A-Za-z_][A-Za-z0-9_]*)"')
COLD = ('P_COLD', 'P_ALLOC_COLD', 'P_NOINLINE', 'P_MN_NOINLINE', 'P_ALLOC_OUT', 'cold', 'noinline')


def read_c():
    out = {}
    special = set()
    with open('compiler/codegen_c.fd', encoding='utf-8') as f:
        for no, line in enumerate(f, 1):
            for s in SPECIAL.findall(line):
                special.add(s)
            m = WLN.match(line)
            if not m:
                continue
            c = m.group(1).replace('\\"', '"')
            if c[:1].isspace() or c.startswith(('typedef', 'return', 'if ', 'while', 'for ', '#')):
                continue
            d = C_DEF.match(c)
            if not d:
                continue
            quals, name = d.group(1), d.group(2)
            if name in out:
                continue
            if 'always_inline' in quals:
                cls = 'always-inline'
            elif any(re.search(r'\b%s\b' % q, quals) for q in COLD):
                cls = 'cold'
            elif re.search(r'\binline\b', quals):
                cls = 'compiler-inline'
            else:
                cls = 'runtime-call'
            out[name] = (cls, 'compiler/codegen_c.fd:%d' % no)
    return out, special


def read_core():
    out = {}
    with open('stdlib/core.fd', encoding='utf-8') as f:
        for no, line in enumerate(f, 1):
            m = FD_FN.match(line)
            if m and m.group(2) not in out:
                ann = m.group(1)
                cls = 'runtime-call'
                if '@inline' in ann:
                    cls = 'compiler-inline'
                elif '@cold' in ann:
                    cls = 'cold'
                out[m.group(2)] = (cls, 'stdlib/core.fd:%d' % no)
    return out


def read_profile(path):
    prof = {}
    with open(path, encoding='utf-8') as f:
        for line in f:
            parts = line.replace('|', ' ').split()
            nums = [p for p in parts if re.fullmatch(r'\d+', p)]
            names = [p for p in parts if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', p)]
            if nums and names:
                prof[names[0]] = prof.get(names[0], 0) + int(nums[0])
    return prof


def main():
    args = sys.argv[1:]
    hot = list(HOT)
    if '--hot' in args:
        with open(args[args.index('--hot') + 1], encoding='utf-8') as f:
            hot = [l.strip() for l in f if l.strip() and not l.startswith('#')]
    prof = read_profile(args[args.index('--profile') + 1]) if '--profile' in args else {}
    c, special = read_c()
    core = read_core()
    rows = []
    bad = []
    for n in hot:
        in_c, in_core = n in c, n in core
        if in_c and in_core:
            bad.append('%s: defined both in C (%s) and in core (%s)' % (n, c[n][1], core[n][1]))
        if in_c:
            cls, at = c[n]
            layer = 'C'
        elif in_core:
            cls, at = core[n]
            layer = 'core'
            if cls == 'runtime-call' and n in special:
                cls = 'compiler-inline'
                at = at + ' (special-cased in codegen_c.fd)'
        else:
            bad.append('%s: defined nowhere (C runtime or core)' % n)
            rows.append((n, '-', 'missing', '-'))
            continue
        rows.append((n, layer, cls, at))

    top = set(sorted(prof, key=lambda k: -prof[k])[:20]) if prof else set()
    print('| helper | layer | class | samples | defined at |')
    print('|---|---|---|---|---|')
    flagged = []
    for n, layer, cls, at in rows:
        s = str(prof.get(n, '-')) if prof else '-'
        print('| `%s` | %s | %s | %s | %s |' % (n, layer, cls, s, at))
        if n in top and cls == 'runtime-call':
            flagged.append(n)
    counts = {}
    for _, _, cls, _ in rows:
        counts[cls] = counts.get(cls, 0) + 1
    print('')
    print('classes: ' + ', '.join('%s %d' % (k, counts[k]) for k in sorted(counts)))
    if flagged:
        print('runtime-call helpers in the profile\'s top 20 (inline candidates): ' + ', '.join(flagged))
    if '--check' in args:
        for b in bad:
            print('FAIL: ' + b)
        if bad:
            return 1
        print('PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())

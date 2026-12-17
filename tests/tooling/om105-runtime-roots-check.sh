#!/usr/bin/env bash
# OM105: every Fides function of stdlib/core.fd that the hand-written C
# runtime or the generated dispatch calls by name (a `NAME(` inside the
# string literals of a `wln(self, ...)` line of compiler/codegen_c.fd) must
# be a root of the C path's live graph (codegen_c.fd `cg_runtime_root`):
# the IR has no edge to it, so without the root a pruned program would call
# a function the C no longer defines. Static: no fid is run.
# p_* and __* names are left out (the C runtime defines those itself), and
# so is Fides code joined onto the strings (`" + int_to_str(n) + "`): only
# the text inside the quotes is C.
# Usage: bash tests/tooling/om105-runtime-roots-check.sh
set -u
cd "$(dirname "$0")/../.." || exit 1
PY=python3
command -v "$PY" >/dev/null 2>&1 || PY=python
"$PY" - <<'PYEOF'
import os
import re
import sys

cg_text = open('compiler/codegen_c.fd', encoding='utf-8').read()
cg = cg_text.splitlines()
core = open('stdlib/core.fd', encoding='utf-8').read()
core_fns = set(m for m in re.findall(r'^pub fn ([A-Za-z_][A-Za-z0-9_]*)', core, re.M)
               if not m.startswith('p_') and not m.startswith('__'))
if not core_fns:
    print('FAIL: no pub fn found in stdlib/core.fd'); sys.exit(1)

def runtime_roots(lines):
    roots, on = set(), False
    for line in lines:
        if line.startswith('fn cg_runtime_root(name: str) -> bool {'):
            on = True
            continue
        if on and line.startswith('}'):
            break
        if on:
            roots |= set(re.findall(r'name == "([A-Za-z0-9_]+)"', line))
    return roots

def literal_calls(lines):
    # String literals on C-emission lines ("..." with \" and \\ escapes).
    # Dynamic names are checked separately below: they are not in literals.
    lit = re.compile(r'"((?:[^"\\]|\\.)*)"')
    first = {}
    for i, line in enumerate(lines, 1):
        if 'wln(self, "' not in line:
            continue
        for text in lit.findall(line[line.index('wln(self, '):]):
            for name in re.findall(r'\b([A-Za-z_][A-Za-z0-9_]*)\(', text):
                if name in core_fns and name not in first:
                    first[name] = i
    return first

def dispatch_errors(text):
    # CallPtr emits calls through names computed at run time. Its candidate
    # population must therefore be live already; cg_runtime_root cannot list
    # these user-defined names. DynCall has the equivalent reachability edge
    # from each live call site to every valid <Type>_<method> implementation.
    required = {
        'CallPtr candidates are restricted to live functions':
            'if name != "" && cg_is_live(name)',
        'CallPtr emits the sanitized live candidate':
            'var call_expr: str = c_fname + "("',
        'DynCall reachability uses the dynamic-target predicate':
            'if str_ends_with(dn, suffix) && cg_om17_dyn_target(dn, method)',
        'DynCall reachability retains every matching implementation':
            'cg_live_push(pos, &mut work, dn);',
        'DynCall emission uses its candidate predicate':
            'if cg_dyn_candidate(self, fname, method, args.len() + 1)',
    }
    return [description for description, needle in required.items() if needle not in text]

roots = runtime_roots(cg)
if not roots:
    print('FAIL: no cg_runtime_root list in compiler/codegen_c.fd'); sys.exit(1)
first = literal_calls(cg)

if os.environ.get('SELFTEST') == '1':
    if 'Vec_sort' not in roots or 'Vec_sort' not in first:
        print('FAIL: self-test fixture no longer exercises Vec_sort'); sys.exit(1)
    broken = roots - {'Vec_sort'}
    if not any(name not in broken for name in first):
        print('FAIL: self-test did not detect a removed runtime root'); sys.exit(1)
    probe = cg_text.replace('if name != "" && cg_is_live(name)', 'if name != ""', 1)
    if not any('CallPtr candidates' in error for error in dispatch_errors(probe)):
        print('FAIL: self-test did not detect an unguarded CallPtr candidate'); sys.exit(1)
    print('ok   self-test: a missing literal root and an unguarded dispatch are fatal')

fail = False
for name in sorted(first):
    if name not in roots:
        print(f'FAIL {name}: called from the C runtime (compiler/codegen_c.fd:{first[name]}) but not in cg_runtime_root')
        fail = True
for error in dispatch_errors(cg_text):
    print('FAIL generated dispatch: ' + error)
    fail = True
if fail:
    print('FAILED'); sys.exit(1)
print(f'ok   {len(first)} core functions the C runtime calls by name: each a cg_runtime_root')
print('ok   generated CallPtr and DynCall callees are covered by live-graph edges')
print('PASS')
PYEOF

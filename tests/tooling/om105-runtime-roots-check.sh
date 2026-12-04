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
import re, sys

cg = open('compiler/codegen_c.fd', encoding='utf-8').read().splitlines()
core = open('stdlib/core.fd', encoding='utf-8').read()
core_fns = set(m for m in re.findall(r'^pub fn ([A-Za-z_][A-Za-z0-9_]*)', core, re.M)
               if not m.startswith('p_') and not m.startswith('__'))
if not core_fns:
    print('FAIL: no pub fn found in stdlib/core.fd'); sys.exit(1)

roots, on = set(), False
for l in cg:
    if l.startswith('fn cg_runtime_root(name: str) -> bool {'):
        on = True; continue
    if on and l.startswith('}'):
        break
    if on:
        roots |= set(re.findall(r'name == "([A-Za-z0-9_]+)"', l))
if not roots:
    print('FAIL: no cg_runtime_root list in compiler/codegen_c.fd'); sys.exit(1)

# the string literals of a Fides line ("..." with \" and \\ escapes)
lit = re.compile(r'"((?:[^"\\]|\\.)*)"')
first = {}
for i, l in enumerate(cg, 1):
    if 'wln(self, "' not in l:
        continue
    for s in lit.findall(l[l.index('wln(self, '):]):
        for name in re.findall(r'\b([A-Za-z_][A-Za-z0-9_]*)\(', s):
            if name in core_fns and name not in first:
                first[name] = i

fail = False
for name in sorted(first):
    if name not in roots:
        print(f'FAIL {name}: called from the C runtime (compiler/codegen_c.fd:{first[name]}) but not in cg_runtime_root')
        fail = True
if fail:
    print('FAILED'); sys.exit(1)
print(f'ok   {len(first)} core functions the C runtime calls by name: each a cg_runtime_root')
print('PASS')
PYEOF

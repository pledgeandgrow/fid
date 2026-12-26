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
# BG517: the same for the bodies the generator writes itself
# (fast_core_vec_body and fast_zero_copy_body: `out.push("...")`). Each core
# function such a body names must be in the canonical `ir_generated_body_callees`
# list. IR DFE and the C live graph both consume those edges: once iropt has
# inlined the callee everywhere, no IR call reaches it.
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
ir_text = open('compiler/ir.fd', encoding='utf-8').read()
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

def fast_body_calls(lines):
    # Core functions the bodies written with out.push("...") call by name:
    # {the body's function: {what it calls}}. One body per `name == "..."`.
    # The formatter may split one out.push over several source lines, so
    # examine the whole statement rather than only its first line.
    lit = re.compile(r'"((?:[^"\\]|\\.)*)"')
    calls, cur, on = {}, None, False
    pending = ''
    for line in lines:
        if line.startswith('fn fast_core_vec_body(') or line.startswith('fn fast_zero_copy_body('):
            on, cur, pending = True, None, ''
            continue
        if on and line.startswith('}'):
            on = False
        if not on or line.lstrip().startswith('//'):
            continue
        m = re.search(r'\bif name == "([A-Za-z0-9_]+)"', line)
        if m:
            cur = m.group(1)
            calls.setdefault(cur, set())
        if cur is None:
            continue
        if pending:
            pending += '\n' + line
        elif 'out.push(' in line:
            pending = line[line.index('out.push('):]
        else:
            continue
        if not pending.rstrip().endswith(');'):
            continue
        statement, pending = pending, ''
        for text in lit.findall(statement):
            for name in re.findall(r'\b([A-Za-z_][A-Za-z0-9_]*)\(', text):
                if name in core_fns:
                    calls[cur].add(name)
    return calls

def fast_body_lists(text, fn_name):
    # {the body's function: {the callees listed for it}} in the canonical
    # generated-body reachability helper.
    lists, cur, on = {}, None, False
    for line in text.splitlines():
        if line.startswith('fn ' + fn_name + '(') or line.startswith('pub fn ' + fn_name + '('):
            on = True
            continue
        if on and line.startswith('}'):
            break
        if not on:
            continue
        m = re.search(r'\bif name == "([A-Za-z0-9_]+)"', line)
        if m:
            cur = m.group(1)
            lists.setdefault(cur, set())
        m = re.search(r'out\.push\("([A-Za-z0-9_]+)"\)', line)
        if m and cur is not None:
            lists[cur].add(m.group(1))
    return lists

def fast_body_errors(calls, lists):
    errors = []
    for fn in sorted(set(calls) | set(lists)):
        for name in sorted(calls.get(fn, set()) - lists.get(fn, set())):
            errors.append(f'FAIL {fn}: its generated body calls {name}, which ir_generated_body_callees does not list (BG517)')
        for name in sorted(lists.get(fn, set()) - calls.get(fn, set())):
            errors.append(f'FAIL ir_generated_body_callees: lists {name} for {fn}, whose generated body does not call it')
    return errors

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
            'graph.edges.push(ReachEdge_new(why_caller, dn, REACH_EDGE_DYN));',
        'DynCall emission uses its candidate predicate':
            'if cg_dyn_candidate(self, fname, method, args.len() + 1)',
    }
    return [description for description, needle in required.items() if needle not in text]

roots = runtime_roots(cg)
if not roots:
    print('FAIL: no cg_runtime_root list in compiler/codegen_c.fd'); sys.exit(1)
first = literal_calls(cg)
fast = fast_body_calls(cg)
ir_lists = fast_body_lists(ir_text, 'ir_generated_body_callees')
if not ir_lists:
    print('FAIL: generated-body callee list missing from compiler/ir.fd'); sys.exit(1)

if os.environ.get('SELFTEST') == '1':
    if 'Vec_sort' not in roots or 'Vec_sort' not in first:
        print('FAIL: self-test fixture no longer exercises Vec_sort'); sys.exit(1)
    broken = roots - {'Vec_sort'}
    if not any(name not in broken for name in first):
        print('FAIL: self-test did not detect a removed runtime root'); sys.exit(1)
    probe = cg_text.replace('if name != "" && cg_is_live(name)', 'if name != ""', 1)
    if not any('CallPtr candidates' in error for error in dispatch_errors(probe)):
        print('FAIL: self-test did not detect an unguarded CallPtr candidate'); sys.exit(1)
    if 'rg_vec_fit' not in fast.get('Vec_push', set()) or 'rg_vec_fit' not in ir_lists.get('Vec_push', set()):
        print('FAIL: self-test fixture no longer exercises Vec_push and rg_vec_fit'); sys.exit(1)
    broken = {fn: set(v) for fn, v in ir_lists.items()}
    broken['Vec_push'].discard('rg_vec_fit')
    if not any('calls rg_vec_fit' in error for error in fast_body_errors(fast, broken)):
        print('FAIL: self-test did not detect a callee missing from ir_generated_body_callees'); sys.exit(1)
    print('ok   self-test: a missing literal root, an unguarded dispatch and a missing body callee are fatal')

fail = False
for name in sorted(first):
    if name not in roots:
        print(f'FAIL {name}: called from the C runtime (compiler/codegen_c.fd:{first[name]}) but not in cg_runtime_root')
        fail = True
for error in fast_body_errors(fast, ir_lists):
    print(error)
    fail = True
if 'ir_generated_body_callees(source)' not in ir_text or 'REACH_EDGE_GENERATED' not in ir_text:
    print('FAIL native reach graph does not consume ir_generated_body_callees')
    fail = True
catalog = ir_text.split('pub fn ir_generated_body_names()', 1)[-1].split('pub fn pe_ir_reach_graph', 1)[0]
for name in ir_lists:
    if f'out.push("{name}")' not in catalog:
        print(f'FAIL generated-body source {name} missing from ir_generated_body_names')
        fail = True
if 'ir_generated_body_callees(why_caller)' not in cg_text:
    print('FAIL cg_live_graph does not consume ir_generated_body_callees')
    fail = True
for error in dispatch_errors(cg_text):
    print('FAIL generated dispatch: ' + error)
    fail = True
if fail:
    print('FAILED'); sys.exit(1)
print(f'ok   {len(first)} core functions the C runtime calls by name: each a cg_runtime_root')
print(f'ok   {sum(len(v) for v in fast.values())} core functions the generated Vec bodies call by name: each in ir_generated_body_callees')
print('ok   generated CallPtr and DynCall callees are covered by live-graph edges')
print('PASS')
PYEOF

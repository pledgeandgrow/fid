#!/usr/bin/env python3
"""OM121: consistency checks for the inspectable optimization pipeline.

`FID_IROPT_STATS=order` is supposed to show passes in first-run pipeline
order. This harness compares that mode with the ordinary timing-sorted stats
mode on the same input:

* both modes must report the same pass set;
* order mode must not duplicate a pass name;
* two separate order-mode runs must print the same sequence;
* pass rows must carry nonnegative call counts/timings.

The OM121 declarative report is checked too: its unique native pass order
must equal an actual run, disabled passes must disappear from both views, and
the pe/c/wasm descriptions must expose their own stages and ABI decisions.
"""
import argparse
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from opt_gate_common import ROOT, find_fid, no_fid, run

ROW = re.compile(r'iropt:\s+pass\s+([^:\n]+):\s+(\d+)\s+ms\s*\((\d+)\s+calls?', re.I)
CONTRACT = r'([\w,-]+)'
PIPE_ROW = re.compile(r'^pipeline-pass\s+(\d+)\s+(\S+)\s+scope=(\S+)\s+repeat=(\S+)\s+requires=' + CONTRACT + r'\s+preserves=' + CONTRACT + r'$', re.M)
MID_ROW = re.compile(r'^pipeline-midend\s+(\d+)\s+(\S+)\s+scope=function\s+repeat=(\S+)\s+requires=' + CONTRACT + r'\s+preserves=' + CONTRACT + r'$', re.M)


def pass_rows(text):
    rows = []
    for m in ROW.finditer(text):
        rows.append((m.group(1).strip(), int(m.group(2)), int(m.group(3))))
    return rows


def stats_for(fid, src, mode):
    env = {'FID_IROPT_STATS': mode}
    rc, out, err, _ = run([fid, 'opt', str(src)], env=env)
    return rc, pass_rows(out + '\n' + err), out + err


def pipeline_for(fid, src, backend='native', env=None):
    run_env = {'FID_IROPT_STATS': 'order'}
    if env:
        run_env.update(env)
    rc, out, err, _ = run([fid, 'explain', str(src), '--pipeline', backend],
                          env=run_env)
    text = out + '\n' + err
    rows = [(int(n), name, scope, repeat, requires, preserves)
            for n, name, scope, repeat, requires, preserves in PIPE_ROW.findall(text)]
    mid = [(int(n), name, repeat, requires, preserves)
           for n, name, repeat, requires, preserves in MID_ROW.findall(text)]
    return rc, text, rows, mid


def unique(names):
    return list(dict.fromkeys(names))


def check(fid, src):
    problems = []
    rc_o, ordered, text_o = stats_for(fid, src, 'order')
    rc_s, sorted_rows, text_s = stats_for(fid, src, '1')
    rc_o2, ordered2, _ = stats_for(fid, src, 'order')
    if rc_o != 0 or rc_s != 0 or rc_o2 != 0:
        problems.append('fid opt failed in one stats mode')
    names_o = [x[0] for x in ordered]
    names_s = [x[0] for x in sorted_rows]
    if set(names_o) != set(names_s):
        problems.append('order and sorted stats report different pass sets')
    if len(names_o) != len(set(names_o)):
        problems.append('order stats duplicate a pass name')
    if [x[0] for x in ordered2] != names_o:
        problems.append('first-run order differs across identical processes')
    if any(ms < 0 or calls < 0 for _, ms, calls in ordered + sorted_rows):
        problems.append('negative timing or call count in stats')
    if 'order they first ran' not in text_o:
        problems.append('order-mode explanatory header is missing')

    rc_p, text_p, declared, mid = pipeline_for(fid, src)
    if rc_p != 0:
        problems.append('fid explain --pipeline native failed')
        return problems, names_o
    if 'pipeline native enabled=1' not in text_p:
        problems.append('native pipeline is not named and enabled')
    declared_names = [x[1] for x in declared]
    if [x[0] for x in declared] != list(range(1, len(declared) + 1)):
        problems.append('pipeline indices are not contiguous execution order')
    if unique(declared_names) != names_o:
        problems.append('printed pipeline differs from execution: declared %r, observed %r' %
                        (unique(declared_names), names_o))
    if any(scope not in ('module', 'function') or not repeat
           for _, _, scope, repeat, _, _ in declared):
        problems.append('a pass lacks a valid scope or repetition count')
    function_contract = 'values,cfg,terminators,memory-types'
    module_contract = function_contract + ',call-arity'
    if any(requires != preserves or requires != (module_contract if scope == 'module' else function_contract)
           for _, _, scope, _, requires, preserves in declared):
        problems.append('a pass has a missing, unequal or scope-inappropriate invariant contract')
    if any(requires != function_contract or preserves != function_contract
           for _, _, _, requires, preserves in mid):
        problems.append('a midend subpass lacks the function invariant contract')
    if len(mid) == 0 or [x[0] for x in mid] != list(range(1, len(mid) + 1)):
        problems.append('midend subpass order is missing or not contiguous')
    if declared_names.count('closuredevirt') == 2:
        scopes = [scope for _, name, scope, _, _, _ in declared if name == 'closuredevirt']
        if scopes != ['module', 'function']:
            problems.append('closuredevirt module/function repetition is misreported')

    off_env = {'FID_IROPT_OFF': 'fold,dce'}
    rc_off, text_off, declared_off, _ = pipeline_for(fid, src, env=off_env)
    # Both the report and execution see exactly the same off list.
    rc_obs_off, out_off, err_off, _ = run([fid, 'opt', str(src)], env=off_env | {'FID_IROPT_STATS': 'order'})
    observed_off = [x[0] for x in pass_rows(out_off + '\n' + err_off)]
    off_names = [x[1] for x in declared_off]
    if rc_off != 0 or rc_obs_off != 0:
        problems.append('pipeline/off-switch run failed')
    if 'fold' in off_names or 'dce' in off_names or 'fold' in observed_off or 'dce' in observed_off:
        problems.append('FID_IROPT_OFF did not remove fold/dce from report and execution')
    if unique(off_names) != observed_off:
        problems.append('off-switch pipeline differs from execution')
    return problems, names_o


def check_backend_descriptions(fid, src):
    problems = []
    base = {'FID_IROPT_ON': '', 'FID_IROPT_OFF': '', 'FID_NAT_OFF': ''}
    reports = {}
    for backend, extra in (
            ('native', {}),
            ('pe', {'FID_PE_RULES': '1'}),
            ('c', {'FID_C_IROPT': '1'}),
            ('wasm', {})):
        rc, text, rows, mid = pipeline_for(fid, src, backend, base | extra)
        reports[backend] = (text, rows, mid)
        if rc != 0 or 'pipeline %s enabled=1' % backend not in text or not rows:
            problems.append('%s pipeline report failed or is empty' % backend)
        if backend in ('c', 'wasm') and 'pipeline-stage rules' in text:
            problems.append('%s unexpectedly claims the native rules stage' % backend)
    native_text = reports['native'][0]
    pe_text = reports['pe'][0]
    c_names = [x[1] for x in reports['c'][1]]
    wasm_names = [x[1] for x in reports['wasm'][1]]
    wasm_mid = [x[1] for x in reports['wasm'][2]]
    if 'pipeline-stage rules' not in native_text or 'pipeline-stage egraph' not in native_text:
        problems.append('native pipeline omits rules/egraph stages')
    if 'pipeline-rewrite rules 0:x + 0 = x' not in native_text:
        problems.append('native enabled rule table is missing')
    if 'pipeline-rewrite egraph rule:fold' not in native_text:
        problems.append('native enabled e-graph families are missing')
    if 'pipeline-stage rules' not in pe_text or 'pipeline-stage egraph' not in pe_text:
        problems.append('pe opt-in rules/egraph stages are missing')
    if 'envtrim' in c_names:
        problems.append('c pipeline would break the uniform C environment ABI')
    if 'inline2' in wasm_names or 'unroll' in wasm_mid:
        problems.append('wasm defaults do not disable inline2/unroll')
    rc, text, rows, mid = pipeline_for(fid, src, 'wasm', base | {'FID_IROPT_ON': 'inline2,unroll'})
    if rc != 0 or 'inline2' not in [x[1] for x in rows] or 'unroll' not in [x[1] for x in mid]:
        problems.append('wasm explicit FID_IROPT_ON does not restore inline2/unroll')

    filtered = base | {'FID_RULES_OFF': '0', 'FID_EGRAPH_OFF': 'fold,float'}
    rc, text, _, _ = pipeline_for(fid, src, 'native', filtered)
    if rc != 0:
        problems.append('filtered rewrite report failed')
    if 'pipeline-rewrite rules 0:' in text:
        problems.append('FID_RULES_OFF=0 remains in the enabled rewrites')
    if 'pipeline-rewrite rules 1:0 + x = x' not in text:
        problems.append('an unrelated rule was lost by FID_RULES_OFF=0')
    if 'pipeline-rewrite egraph rule:fold' in text or 'pipeline-rewrite egraph rule:float' in text:
        problems.append('disabled e-graph families remain enabled')
    if 'pipeline-rewrite egraph rule:ident' not in text:
        problems.append('an unrelated e-graph family was lost')

    rc, text, rows, _ = pipeline_for(fid, src, 'c')
    if rc != 0 or 'pipeline c enabled=0' not in text or rows:
        problems.append('c without --iropt/FID_C_IROPT should report an inactive pipeline')
    rc, _, _, _ = pipeline_for(fid, src, 'not-a-backend')
    if rc == 0:
        problems.append('an unknown pipeline name was accepted')
    return problems


def self_test():
    sample = 'iropt: pass fold: 2 ms (3 calls)\niropt: pass dce: 1 ms (1 call)\n'
    rows = pass_rows(sample)
    assert rows == [('fold', 2, 3), ('dce', 1, 1)]
    contract = 'values,cfg,terminators,memory-types'
    pipe = PIPE_ROW.findall('pipeline-pass 1 midreach scope=module repeat=1/module requires=%s,call-arity preserves=%s,call-arity\n' % (contract, contract))
    assert pipe == [('1', 'midreach', 'module', '1/module', contract + ',call-arity', contract + ',call-arity')]
    mid = MID_ROW.findall('pipeline-midend 2 forward-after-vecdata scope=function repeat=0..1/function requires=%s preserves=%s\n' % (contract, contract))
    assert mid == [('2', 'forward-after-vecdata', '0..1/function', contract, contract)]
    print('om121 selftest: PASS')
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='*')
    ap.add_argument('--fid')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.files:
        a.files = sorted(str(p) for p in (ROOT / 'tests/midend').glob('*.fd'))[:3]
    fid = find_fid(a.fid)
    if no_fid(fid):
        return 0
    bad = 0
    for f in a.files:
        src = Path(f)
        if not src.is_absolute():
            src = ROOT / src
        problems, order = check(fid, src)
        if problems:
            bad += 1
            print('FAIL %s' % f)
            for p in problems:
                print('     ' + p)
        else:
            print('ok   %s: %d passes, stable first-run order; report matches execution' % (f, len(order)))
    if a.files:
        backend_problems = check_backend_descriptions(fid, Path(a.files[0]))
        if backend_problems:
            bad += 1
            print('FAIL backend pipeline descriptions')
            for p in backend_problems:
                print('     ' + p)
        else:
            print('ok   native/pe/c/wasm stages, repetitions and enabled rewrites')
    print('om121-pipeline-check: ' + ('FAILED' if bad else 'PASS'))
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""OM128: generic-instance provenance and per-origin optimization costs."""
import argparse
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from opt_gate_common import ROOT, clean_text, find_fid, no_fid, run

INSTANCE = re.compile(
    r'^generic-instance name=(\S+) origin=(\S+) args=(.*) before=(\d+) '
    r'after=(\d+) delta=(-?\d+) state=(kept|pruned|created)$', re.M)
ORIGIN = re.compile(
    r'^generic-origin origin=(\S+) instances-before=(\d+) instances-after=(\d+) '
    r'before=(\d+) after=(\d+) delta=(-?\d+)$', re.M)
OFF = 'inline,inline2,spec,icf'


def parse_report(text):
    text = clean_text(text)
    instances = {}
    origins = {}
    for match in INSTANCE.finditer(text):
        name, origin, args, before, after, delta, state = match.groups()
        row = {
            'name': name, 'origin': origin, 'args': args,
            'before': int(before), 'after': int(after),
            'delta': int(delta), 'state': state,
        }
        if row['delta'] != row['after'] - row['before']:
            raise AssertionError('bad instance delta: ' + match.group(0))
        instances[name] = row
    for match in ORIGIN.finditer(text):
        origin, nb, na, before, after, delta = match.groups()
        row = {
            'instances-before': int(nb), 'instances-after': int(na),
            'before': int(before), 'after': int(after), 'delta': int(delta),
        }
        if row['delta'] != row['after'] - row['before']:
            raise AssertionError('bad origin delta: ' + match.group(0))
        origins[origin] = row
    if 'generic-report metric=IR-instructions (not machine-code bytes)' not in text:
        raise AssertionError('report does not identify its IR-instruction metric')
    return instances, origins


def report_lines(text):
    return [line for line in clean_text(text).splitlines()
            if line.startswith(('generic-report ', 'generic-instance ', 'generic-origin '))]


def opt(fid, source, generics=False, extra_env=None):
    env = {'FID_IROPT_OFF': OFF}
    if extra_env:
        env.update(extra_env)
    argv = [fid, 'opt', source]
    if generics:
        argv.append('--generics')
    return run(argv, env=env)


def check_groups(instances, origins):
    problems = []
    for origin, group in origins.items():
        rows = [row for row in instances.values() if row['origin'] == origin]
        expected = {
            'instances-before': sum(row['state'] != 'created' for row in rows),
            'instances-after': sum(row['state'] != 'pruned' for row in rows),
            'before': sum(row['before'] for row in rows),
            'after': sum(row['after'] for row in rows),
        }
        expected['delta'] = expected['after'] - expected['before']
        if group != expected:
            problems.append('%s group %r does not match instances %r' %
                            (origin, group, expected))
    return problems


def self_test():
    sample = (
        'generic-report metric=IR-instructions (not machine-code bytes)\n'
        'generic-instance name=f__i64 origin=f args=i64 before=4 after=3 delta=-1 state=kept\n'
        'generic-instance name=f__str origin=f args=str before=4 after=0 delta=-4 state=pruned\n'
        'generic-origin origin=f instances-before=2 instances-after=1 before=8 after=3 delta=-5\n')
    instances, origins = parse_report(sample)
    assert len(instances) == 2 and origins['f']['instances-before'] == 2
    assert not check_groups(instances, origins)
    bad = sample.replace('instances-before=2', 'instances-before=1')
    assert check_groups(*parse_report(bad))
    print('om128 selftest: PASS')
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fid')
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    fid = find_fid(args.fid)
    if no_fid(fid):
        return 0
    source = str(ROOT / 'tests/midend/generic_provenance.fd')
    problems = []

    rc_plain, plain_ir, plain_err, _ = opt(fid, source)
    rc, reported_ir, err, _ = opt(fid, source, generics=True)
    if rc_plain != 0 or rc != 0:
        problems.append('fid opt failed: ' + clean_text(plain_err + err)[-2000:])
        instances, origins = {}, {}
    else:
        if reported_ir != plain_ir:
            problems.append('--generics changed optimized IR on stdout')
        if report_lines(plain_err):
            problems.append('generic report appeared without --generics')
        try:
            instances, origins = parse_report(err)
        except AssertionError as exc:
            problems.append(str(exc))
            instances, origins = {}, {}

    expected = {
        ('om128_identity', 'i64'): 'kept',
        ('om128_identity', 'str'): 'kept',
        ('om128_pair', 'bool,i64'): 'kept',
        ('om128_special', 'i64'): 'kept',
        ('Om128Box::get', 'i64'): 'kept',
        ('Om128Box::get', 'str'): 'kept',
        ('om128_pruned', 'i64'): 'pruned',
    }
    actual = {(row['origin'], row['args']): row['state']
              for row in instances.values()}
    for key, state in expected.items():
        if actual.get(key) != state:
            problems.append('missing or wrong provenance %r: expected %s, got %r' %
                            (key, state, actual.get(key)))
    if any(row['origin'] == 'om128_never' for row in instances.values()):
        problems.append('an uncalled generic acquired a fabricated instance')
    if 'fn om128_pruned__i64(' in plain_ir:
        problems.append('dead generic instance survived deadf')
    problems.extend(check_groups(instances, origins))
    if not problems:
        print('ok   live, specialized, method and pruned instances; grouped IR costs')

    # Translation-validation snapshots must retain the same metadata.
    rc_tv, ir_tv, err_tv, _ = opt(fid, source, generics=True,
                                  extra_env={'FID_VALIDATE': '1'})
    if rc_tv != 0 or ir_tv != plain_ir or report_lines(err_tv) != report_lines(err):
        problems.append('translation validation changed IR or generic provenance')
    else:
        print('ok   translation-validation snapshots preserve provenance')

    # Both cache layers must replay the metadata and leave optimized IR alone.
    out = ROOT / 'build/om128'
    out.mkdir(parents=True, exist_ok=True)
    lowered = out / 'generic.ircache.bin'
    optimized = out / 'generic.irocache.bin'
    for path in (lowered, optimized):
        try:
            path.unlink()
        except FileNotFoundError:
            pass
    cache_env = {
        'FID_IRCACHE': str(lowered), 'FID_IRCACHE_STATS': '1',
        'FID_IROCACHE': str(optimized), 'FID_IROCACHE_STATS': '1',
    }
    cache_problem_start = len(problems)
    cold = opt(fid, source, generics=True, extra_env=cache_env)
    warm_env = dict(cache_env)
    warm_env['FID_IROCACHE_VERIFY'] = '1'
    warm = opt(fid, source, generics=True, extra_env=warm_env)
    warm_plain = opt(fid, source, generics=False, extra_env=cache_env)
    if cold[0] != 0 or warm[0] != 0 or warm_plain[0] != 0:
        problems.append('cached fid opt failed: ' +
                        clean_text(cold[2] + warm[2] + warm_plain[2])[-2000:])
    else:
        if cold[1] != plain_ir:
            problems.append('cold cache run changed optimized IR')
        # Lowered-cache replay may renumber string constants. Compare two warm
        # runs so this gate tests --generics, not that pre-existing ordering.
        if warm[1] != warm_plain[1]:
            (out / 'warm-plain.ir').write_text(warm_plain[1], encoding='utf-8', newline='\n')
            (out / 'warm.ir').write_text(warm[1], encoding='utf-8', newline='\n')
            problems.append('--generics changed optimized IR on warm cache replay')
        if report_lines(cold[2]) != report_lines(err) or report_lines(warm[2]) != report_lines(err):
            problems.append('cache replay lost or changed generic provenance')
        if not lowered.is_file() or lowered.stat().st_size == 0:
            problems.append('lowered-IR cache was not written')
        if not optimized.is_file() or optimized.stat().st_size == 0:
            problems.append('optimizer cache was not written')
        if not re.search(r'^\[ircache\] [1-9][0-9]* hits', clean_text(warm[2]), re.M):
            problems.append('warm run had no lowered-IR cache hits')
        if not re.search(r'^\[irocache\] [1-9][0-9]* hits', clean_text(warm[2]), re.M):
            problems.append('warm run had no optimizer cache hits')
        if 'MISMATCH' in warm[2]:
            problems.append('optimizer cache verification reported a mismatch')
        if len(problems) == cache_problem_start:
            print('ok   cold/warm lowered-IR and optimizer caches preserve provenance')

    # Also exercise the ordinary default pipeline, without directed pass disables.
    rc_default, default_ir, default_err, _ = run(
        [fid, 'opt', source, '--generics'], env={'FID_IROPT_OFF': ''})
    rc_default_plain, default_plain_ir, _, _ = run(
        [fid, 'opt', source], env={'FID_IROPT_OFF': ''})
    if rc_default != 0 or rc_default_plain != 0 or default_ir != default_plain_ir:
        problems.append('default pipeline report failed or changed optimized IR')
    else:
        print('ok   default pipeline output is unchanged by reporting')

    for problem in problems:
        print('FAIL ' + problem)
    print('om128-generic-provenance-check: ' + ('FAILED' if problems else 'PASS'))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())

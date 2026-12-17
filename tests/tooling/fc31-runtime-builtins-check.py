#!/usr/bin/env python3
"""FC31: one runtime-builtin table owns signatures, effects and backend names."""
import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOWER = ROOT / 'compiler/lower.fd'
IR = ROOT / 'compiler/ir.fd'
CALL = re.compile(r'^\s*RuntimeBuiltin_add_([0-5])\(&mut table,\s*(.*)\);\s*$')


def split_args(text):
    args, start, depth, in_string, escaped = [], 0, 0, False, False
    for i, char in enumerate(text):
        if in_string:
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char in '(<':
            depth += 1
        elif char in ')>':
            depth -= 1
        elif char == ',' and depth == 0:
            args.append(text[start:i].strip())
            start = i + 1
    args.append(text[start:].strip())
    if depth != 0 or in_string:
        raise ValueError('unterminated builtin argument list')
    return args


def parse_rows(text):
    start = text.index('fn runtime_builtin_table() -> Vec<RuntimeBuiltin> {')
    end = text.index('\npub fn Lowerer_register_runtime', start)
    rows = []
    for line_no, line in enumerate(text[:end].splitlines(), 1):
        if line_no <= text[:start].count('\n') + 1:
            continue
        match = CALL.match(line)
        if not match:
            continue
        arity = int(match.group(1))
        args = split_args(match.group(2))
        if not args or not re.fullmatch(r'"p_[A-Za-z0-9_]+"', args[0]):
            raise AssertionError('line %d: invalid builtin source name' % line_no)
        rows.append((line_no, arity, args[0][1:-1], args[1:]))
    return rows


def check_rows(rows):
    problems, seen = [], {}
    for line, arity, name, signature in rows:
        if name in seen:
            problems.append('%s is registered at lines %d and %d' %
                            (name, seen[name], line))
        seen[name] = line
        if len(signature) != arity + 1:
            problems.append('line %d: %s has add_%d but %d parameter/return types' %
                            (line, name, arity, len(signature)))
    return problems


def function_body(text, signature, next_signature):
    start = text.index(signature)
    end = text.index(next_signature, start)
    return text[start:end]


def check_source(text, ir_text):
    problems = check_rows(parse_rows(text))
    rows = parse_rows(text)
    if len(rows) < 305:
        problems.append('only %d table rows; the original 305 registrations were not preserved' % len(rows))
    if 'Lowerer_add_extern_' in text:
        problems.append('the old per-extern registration path remains')
    if text.count('fn runtime_builtin_table() -> Vec<RuntimeBuiltin>') != 1:
        problems.append('there must be exactly one runtime builtin table')

    constructor = function_body(text, 'pub fn RuntimeBuiltin_new(', 'pub fn RuntimeBuiltin_add_0(')
    if 'runtime_classify_effects(name)' not in constructor:
        problems.append('table rows do not receive the shared effect classification')
    if 'backend_name: name' not in constructor:
        problems.append('table rows do not define their backend name')

    effects = function_body(text, 'pub fn runtime_effects(name: str)', '/// FC22:')
    if 'g_runtime_builtins.get(at).effects' not in effects:
        problems.append('registered builtin effects do not come from the table')
    if 'return runtime_classify_effects(name);' not in effects:
        problems.append('unregistered runtime names lost the prefix/default fallback')

    registration = function_body(text, 'pub fn Lowerer_register_runtime', '\n// --- Lower program')
    if 'builtin.backend_name' not in registration or 'builtin.params' not in registration or 'builtin.ret' not in registration:
        problems.append('extern registration does not consume the table signature/backend name')
    if re.search(r'RuntimeBuiltin_add_[0-5]\(', registration):
        problems.append('registration still has individual builtin rows')

    if 'if IrModule_extern_pos(self, name) >= 0' not in ir_text:
        problems.append('IrModule_add_extern no longer rejects duplicate externs')

    signatures = {name: [re.sub(r'\s+', '', arg) for arg in signature]
                  for _, _, name, signature in rows}
    expected = {
        'p_f64_from_bits': ['IrType::I64', 'IrType::F64'],
        'p_f32_from_bits': ['IrType::I64', 'IrType::F32'],
        'p_tensor_get': ['tensor_ty', 'vec_i64_ty', 'IrType::F64'],
        'p_tensor_sum': ['tensor_ty', 'IrType::F64'],
        'p_vec_new': ['IrType::I64'],
        'p_vec_push': ['IrType::I64', 'IrType::I64', 'IrType::Void'],
        'p_vec_get': ['IrType::I64', 'IrType::I64', 'IrType::I64'],
        'p_vec_resize': ['IrType::I64', 'IrType::I64', 'IrType::Void'],
    }
    for name, signature in expected.items():
        if signatures.get(name) != signature:
            problems.append('%s signature drifted: %r' % (name, signatures.get(name)))
    return problems


def self_test():
    sample = '''fn runtime_builtin_table() -> Vec<RuntimeBuiltin> {
 RuntimeBuiltin_add_1(&mut table, "p_one", IrType::I64, IrType::I64);
 RuntimeBuiltin_add_0(&mut table, "p_zero", IrType::Void);
}
pub fn Lowerer_register_runtime'''
    rows = parse_rows(sample)
    assert len(rows) == 2 and not check_rows(rows)
    duplicate = sample.replace('"p_zero"', '"p_one"')
    assert any('registered at lines' in p for p in check_rows(parse_rows(duplicate)))
    bad_arity = sample.replace('add_0(&mut table, "p_zero", IrType::Void)',
                               'add_1(&mut table, "p_zero", IrType::Void)')
    assert any('parameter/return types' in p for p in check_rows(parse_rows(bad_arity)))
    print('fc31 runtime-builtins selftest: PASS')
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    problems = check_source(LOWER.read_text(encoding='utf-8'),
                            IR.read_text(encoding='utf-8'))
    for problem in problems:
        print('FAIL FC31: ' + problem)
    if problems:
        return 1
    print('fc31 runtime-builtins: PASS (%d unique table rows)' %
          len(parse_rows(LOWER.read_text(encoding='utf-8'))))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

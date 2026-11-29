#!/usr/bin/env python3
"""Oracle of tests/ml/test_jinja.fd (aiml-roadmap AI41): small templates
that use one feature each of the subset stdlib/jinja.fd implements, each
rendered by jinja2 with apply_chat_template's settings (as in
gen_chat_template.py). Writes tests/ml/oracle/jinja_features.json:
template, context (JSON), and the text or the error ("error": the message
of raise_exception; "error_any": any other failure, whose message the
Fides renderer need not match).
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_chat_template import compile_template  # noqa: E402

import jinja2  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))

D = {"a": 1, "x": 2, "c": 3}
MSGS = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "yo"}, {"role": "user", "content": "bye"}]

CASES = [
    ("text", "plain text\nline 2", {}),
    ("trailing_newline", "one\n", {}),
    ("crlf", "a\r\nb\r\n{% if true %}\r\nc\r\n{% endif %}\r\n", {}),
    ("print_values", "{{ 1 }} {{ 1.0 }} {{ 2.5e-7 }} {{ 1e16 }} {{ 1e15 }} {{ 0.1 + 0.2 }} {{ none }} {{ true }} {{ 'x' }}", {}),
    ("print_containers", "{{ [1, 'a', none, true, 1.5] }} {{ {'k': \"v'\", 'n': [1, {}]} }} {{ d }}", {"d": D}),
    ("undefined_prints_empty", "[{{ nope }}][{{ d.nope }}][{{ d['nope'] }}]", {"d": D}),
    ("arith", "{{ 7 // 2 }} {{ -7 // 2 }} {{ 7 % 3 }} {{ -7 % 3 }} {{ 7 / 2 }} {{ 2 ** 10 }} {{ 2 * 3 + 4 }} {{ 'ab' * 3 }} {{ 1 + 2.5 }} {{ 10 - 4 - 3 }}", {}),
    ("concat_tilde", "{{ 'a' ~ 1 ~ none ~ true ~ nope }}", {}),
    ("compare", "{{ 1 == 1.0 }} {{ true == 1 }} {{ 'a' < 'b' }} {{ 2 >= 3 }} {{ [1, 2] == [1, 2] }} {{ d == e }} {{ 1 != 2 }}", {"d": {"a": 1, "b": 2}, "e": {"b": 2, "a": 1}}),
    ("logic", "{{ 0 or 'x' }} {{ 1 and 'y' }} {{ not 0 }} {{ none or [] or 'z' }} {{ 'q' if 0 else 'r' }} [{{ 'q' if false }}]", {}),
    ("in_operator", "{{ 'b' in 'abc' }} {{ 2 in [1, 2] }} {{ 'a' in d }} {{ 'z' not in d }} {{ 'role' in m }}", {"d": D, "m": MSGS[0]}),
    ("tests", "{{ x is defined }} {{ y is undefined }} {{ none is none }} {{ 'a' is string }} {{ 1 is number }} {{ 1.5 is float }} {{ 2 is integer }} {{ d is mapping }} {{ 'a' is iterable }} {{ y is iterable }} {{ [1] is sequence }} {{ 3 is odd }} {{ 4 is even }} {{ 9 is divisibleby 3 }} {{ x is not none }} {{ 1 is eq 1 }} {{ 1 is equalto(2) }} {{ true is boolean }} {{ 'AB' is upper }}", {"x": 1, "d": D}),
    ("filters_text", "[{{ '  a b  ' | trim }}][{{ 'xxaxx' | trim('x') }}][{{ 'abc' | upper }}][{{ 'ABC' | lower }}][{{ 'hello world' | capitalize }}][{{ 'hello world' | title }}][{{ 'a-b-c' | replace('-', '+') }}]", {}),
    ("filters_len", "{{ 'é😀' | length }} {{ [1, 2, 3] | length }} {{ d | length }} {{ nope | length }} {{ d | count }}", {"d": D}),
    ("filters_list", "{{ 'abc' | list }} {{ d | list }} {{ [3, 1] | first }} {{ [3, 1] | last }} {{ [1, 2, 3] | reverse | list }} {{ 'abc' | reverse }} {{ [1, 2, 3] | sum }} {{ -3 | abs }}", {"d": D}),
    ("filters_join", "{{ [1, 'a', none] | join(', ') }}|{{ ['x', 'y'] | join }}|{{ m | join(';', attribute='role') }}", {"m": MSGS}),
    ("filters_select", "{{ [1, 2, 3, 4] | select('odd') | list }} {{ [1, 2, 3] | reject('equalto', 2) | list }} {{ m | selectattr('role', 'equalto', 'user') | map(attribute='content') | list }} {{ m | rejectattr('role', 'equalto', 'user') | list | length }} {{ [0, 1, '', 'a'] | select | list }}", {"m": MSGS}),
    ("filters_default", "{{ nope | default('dflt') }} {{ '' | default('e', true) }} {{ 'v' | d('w') }} {{ none | default('n') }}", {}),
    ("filters_convert", "{{ '42' | int + 1 }} {{ 3.9 | int }} {{ '2.5' | float }} {{ 3 | float }} {{ 5 | string ~ '!' }}", {}),
    ("filters_items", "{% for k, v in d | items %}{{ k }}={{ v }};{% endfor %}", {"d": D}),
    ("tojson", "{{ x | tojson }}\n{{ x | tojson(indent=2) }}\n{{ 'é\"\\\\\\n\\t\\u0001' | tojson }} {{ [] | tojson }} {{ {} | tojson(indent=4) }} {{ 1.0 | tojson }}", {"x": {"a": [1, 2.5, "s"], "b": None, "c": True, "d": {"e": []}}}),
    ("methods", "{{ 'a,b,,c'.split(',') }} {{ '  x  y '.split() }} {{ 'a b c'.split(' ', 1) }} [{{ ' p '.strip() }}][{{ 'xyx'.strip('x') }}][{{ '  l'.lstrip() }}][{{ 'r  '.rstrip() }}] {{ 'abc'.startswith('ab') }} {{ 'abc'.endswith('bc') }} {{ 'aXa'.replace('a', 'b') }} {{ 'Mixed'.upper() }}{{ 'Mixed'.lower() }}", {}),
    ("dict_methods", "{{ d.keys() | list }} {{ d.values() | list }} {{ d.items() | list }} {{ d.get('a') }} {{ d.get('zz', 'none') }} {{ d.get('zz') }}", {"d": D}),
    ("subscript_slice", "{{ m[0].content }} {{ m[-1]['role'] }} {{ m[1:] | length }} {{ m[:1] | length }} {{ 'abcdef'[1:4] }} {{ 'abcdef'[::-1] }} {{ 'abcdef'[::2] }} {{ 'héllo'[1] }} {{ [1, 2, 3][-2:] }} [{{ m[9] }}]", {"m": MSGS}),
    ("for_loop_vars", "{% for x in xs %}{{ loop.index }}/{{ loop.index0 }}/{{ loop.revindex }}/{{ loop.revindex0 }}/{{ loop.first }}/{{ loop.last }}/{{ loop.length }};{% endfor %}", {"xs": ["a", "b", "c"]}),
    ("for_prev_next", "{% for x in xs %}{{ loop.previtem | default('-') }}<{{ x }}>{{ loop.nextitem | default('-') }} {% endfor %}", {"xs": [1, 2, 3]}),
    ("for_filter_else", "{% for k, v in d.items() if k != 'x' %}{{ k }}={{ v }}{% if not loop.last %},{% endif %}{% endfor %} {% for i in [] %}x{% else %}empty{% endfor %}", {"d": D}),
    ("for_nested", "{% for a in [1, 2] %}{% for b in ['x', 'y'] %}{{ a }}{{ b }}{{ loop.index }} {% endfor %}{{ loop.index }}|{% endfor %}", {}),
    ("for_over_dict_and_str", "{% for k in d %}{{ k }}{% endfor %} {% for c in 'hé!' %}[{{ c }}]{% endfor %}", {"d": D}),
    ("break_continue", "{% for i in range(10) %}{% if i == 2 %}{% continue %}{% endif %}{% if i == 5 %}{% break %}{% endif %}{{ i }}{% endfor %}", {}),
    ("range", "{{ range(3) | list }} {{ range(1, 7, 2) | list }} {{ range(5, 0, -2) | list }}", {}),
    ("set_scoping", "{% set x = 0 %}{% for i in [1, 2] %}{{ x }}{% set x = i %}{{ x }}{% endfor %}{{ x }}{% if true %}{% set z = 5 %}{% endif %}{{ z }}", {}),
    ("namespace", "{% set ns = namespace(a=1, b='s') %}{% for i in [1, 2, 3] %}{% set ns.a = ns.a + i %}{% endfor %}{{ ns.a }}{{ ns.b }}", {}),
    ("set_block", "{% set greeting %}Hello {{ name }}!{% endset %}[{{ greeting }}]", {"name": "Ada"}),
    ("raise", "{% if x > 1 %}{{ raise_exception('x is too big: ' ~ x) }}{% endif %}ok", {"x": 3}),
    ("strftime", "{{ strftime_now('%d %b %Y') }} {{ strftime_now('%A %B %d, %y') }}", {}),
    ("whitespace_minus", "a  {{- ' b ' -}}  c\n  {%- if true -%}  d  {%- endif -%}\n  e", {}),
    ("whitespace_lstrip_trim", "<ul>\n    {% for x in xs %}\n    <li>{{ x }}</li>\n    {% endfor %}\n</ul>\n", {"xs": [1, 2]}),
    ("whitespace_plus", "a\n    {%+ if true %}b{% endif %}\n  {%- if true +%}\nc{% endif %}", {}),
    ("comments", "a{# one #}b\n  {# two #}\nc {#- three -#} d", {}),
    ("string_escapes", "{{ 'tab\\there' }}|{{ \"q\\\"\" }}|{{ 'u\\u00e9\\x41' }}|{{ 'a' 'b' }}|{{ 'back\\\\slash' }}", {}),
    ("literals", "{{ [1, [2, 3]] }} {{ (1, 2) }} {{ {'a': {'b': 1}} }} {{ True }} {{ False }} {{ None }} {{ -1.5 }} {{ +2 }} {{ 1_000 }}", {}),
    ("filter_precedence", "{{ -3 | abs }} {{ 'a' ~ 'B' | lower }} {{ [3, 4] | length + 1 }} {{ not 'x' is string }}", {}),
    ("generation_block", "{% for m in ms %}{% if m.role == 'assistant' %}{% generation %}{{ m.content }}{% endgeneration %}{% else %}[{{ m.content }}]{% endif %}{% endfor %}", {"ms": MSGS}),
    ("error_undefined_attr", "{{ nope.attr }}", {}),
    ("error_undefined_add", "{{ nope + 1 }}", {}),
    ("error_str_plus_int", "{{ 'a' + 1 }}", {}),
    ("error_ns_assign", "{% set d.a = 1 %}", {"d": D}),
]


def main():
    cases = []
    for cid, tpl, ctx in CASES:
        c = {"id": cid, "template": tpl, "context": ctx}
        try:
            c["want"] = compile_template(tpl).render(**ctx)
        except jinja2.exceptions.UndefinedError as e:
            c["error_any"] = "%s: %s" % (type(e).__name__, e)
        except jinja2.exceptions.TemplateError as e:
            if type(e) is jinja2.exceptions.TemplateError:
                c["error"] = str(e)
            else:
                c["error_any"] = "%s: %s" % (type(e).__name__, e)
        except Exception as e:  # noqa: BLE001
            c["error_any"] = "%s: %s" % (type(e).__name__, e)
        cases.append(c)
    doc = {
        "name": "jinja_features",
        "function": "jinja::jinja_compile, jinja_render",
        "reference": "jinja2 %s with apply_chat_template's settings (gen_chat_template.compile_template)" % jinja2.__version__,
        "generator": "tests/ml/oracle/gen_jinja.py",
        "tolerance": {"kind": "exact"},
        "cases": cases,
    }
    path = os.path.join(HERE, "jinja_features.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("wrote %s: %d cases, %d errors" % (path, len(cases), sum(1 for c in cases if "want" not in c)))


if __name__ == "__main__":
    main()

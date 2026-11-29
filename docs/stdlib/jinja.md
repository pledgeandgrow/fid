[All modules](index.md)

# jinja -- Fides Documentation

Chat templates without Python (aiml-roadmap AI41). A model card's
`chat_template` (in `tokenizer_config.json`) is a Jinja2 template; this
module interprets the subset chat templates use, with the settings Hugging
Face's `apply_chat_template` renders them with: an
`ImmutableSandboxedEnvironment` with `trim_blocks` and `lstrip_blocks`,
the `loopcontrols` extension, transformers' own `tojson` filter
(`json.dumps(..., ensure_ascii=False)`), its `{% generation %}` tag, and
the globals `raise_exception` and `strftime_now`.

A template is data: it can call nothing but the functions, filters, tests
and methods listed below, none of which reads a file, the network, the
process or the clock (`strftime_now` formats the date the host sets).

```fides
use jinja;

var j: Jinja = jinja_compile(template_text);          // j.ok, j.error
jinja_set_json_text(&mut j, "messages", messages_json);
jinja_set_none(&mut j, "tools");                      // as transformers passes it
jinja_set_none(&mut j, "documents");
jinja_set_bool(&mut j, "add_generation_prompt", true);
jinja_set_str(&mut j, "bos_token", "<|begin_of_text|>");
val prompt: str = jinja_render(&mut j);               // "" and !j.ok on error
jinja_reset(&mut j);                                  // before the next conversation

// or in one call
val r: JinjaResult = chat_template_render(template_text, messages_json, tools_json,
                                          true, "{\"bos_token\": \"<s>\", \"eos_token\": \"</s>\"}");
```

## API

| Function | What |
|---|---|
| `jinja_compile(source: str) -> Jinja` | lexes and parses; `ok` false and `error` when the template does not parse |
| `jinja_reset(j: &mut Jinja)` | forgets the context and the last render's values, keeps the compiled template |
| `jinja_set_str / _bool / _int / _none(j, name, ...)` | a context variable |
| `jinja_set_json(j, name, d: &JsonDoc, node)` | a context variable from a JSON node (objects keep their key order) |
| `jinja_set_json_text(j, name, text) -> bool` | the same from JSON text |
| `jinja_set_date(j, year, month, day)` | the date `strftime_now` formats (default 26 Jul 2024) |
| `jinja_render(j: &mut Jinja) -> str` | renders; on an error (`raise_exception(msg)`, an undefined attribute, ...) returns "" with `ok` false and `error` |
| `chat_template_render(template, messages_json, tools_json, add_generation_prompt, extra_json) -> JinjaResult` | compile, set `messages`, `tools` (None for "" or "null"), `documents` (None), `add_generation_prompt` and the members of `extra_json`, render |

## The language

- `{{ expr }}`, `{% stmt %}`, `{# comment #}`; whitespace control with `-`
  and `+` on either side; `trim_blocks` (the newline after a block or
  comment tag is dropped), `lstrip_blocks` (blanks before a block or comment
  tag alone on its line are dropped); one trailing newline of the template
  is dropped; `\r\n` and `\r` read as `\n`.
- Statements: `if` / `elif` / `else` / `endif`; `for x in e [if cond]` /
  `else` / `endfor`, also `for k, v in ...`, with `loop.index`, `index0`,
  `revindex`, `revindex0`, `first`, `last`, `length`, `previtem`,
  `nextitem`; `break`, `continue`; `set x = e`, `set ns.attr = e`,
  `set x %}...{% endset`; `generation` / `endgeneration`.
- Scopes as in Jinja: each pass of a for loop starts from the scope around
  the loop and nothing it sets survives the loop (use a namespace); `if`
  makes no scope.
- Expressions: string literals with Python's escapes (adjacent ones
  concatenated), integers (with `_`), floats, `true`/`false`/`none` in
  either case, lists, tuples, dicts; names, `a.b`, `a[i]`, `a[i:j:k]`,
  calls with keyword arguments, filters `x|f(args)`, tests `x is [not] t`,
  `x is t(arg)`, `x is t arg`; `not`, `and`, `or` (returning an operand, as
  Python), `in`, `not in`, `== != < > <= >=`, `+ - * / // % **`, `~`,
  unary `-` and `+`, `a if c else b`. Precedence as Jinja's parser.
- Functions: `raise_exception(msg)`, `namespace(k=v, ...)`, `range(...)`,
  `dict(k=v, ...)`, `strftime_now(fmt)` (`%d %m %Y %y %b %B %a %A %H %M %S %%`).
- Filters: `abs capitalize count d default first float int items join last
  length list lower map(attribute=...) reject rejectattr replace reverse
  safe select selectattr string sum title tojson(indent=n) trim upper`.
- Tests: `boolean callable defined divisibleby eq equalto escaped even false
  float ge gt in integer iterable le lower lt mapping ne none number odd
  sameas sequence string true undefined upper` and `== != < > <= >=`.
- Methods: of dicts `items() keys() values() get(k[, d])`; of strings
  `split([sep[, max]]) strip/lstrip/rstrip([chars]) startswith endswith
  upper lower replace title capitalize`.
- Values print as Python's `str()`: `None`, `True`, `1.0`, `1e+16`,
  `['a', 1]`, `{'k': 'v'}`, `('a', 1)`; `tojson` writes `json.dumps`
  text with the keys in their order. Strings are UTF-8; their length,
  indexes and slices count code points; `trim` strips what Python's
  `str.strip()` strips.
- Undefined: prints as "", is false, iterates as empty, has length 0; an
  attribute of an Undefined, or arithmetic on one, fails the render (as
  Jinja's default `Undefined`).

Not in it: macros, call blocks, `include`/`import`/`extends`, filters and
tests not listed, autoescaping, attribute assignment except on a
namespace, the assistant-token mask that transformers can collect from
`{% generation %}`. An unsupported tag is a compile error that names it.

## How it works

`jinja_compile` lexes the template into tokens (text, tag delimiters and
the expression tokens inside them, with the whitespace rules applied
there, as Jinja's lexer does) and parses them into a tree of nodes kept in
parallel arrays of the `Jinja` struct. Values (Undefined, None, bools,
integers, floats, strings, lists, tuples, dicts, namespaces, functions and
bound methods) live in another set of arrays; lists and dicts are
`Vec<Vec<i64>>` entries of value indexes, dicts with their keys in order.
`jinja_reset` truncates the values back to the template's own literals,
so one compiled template renders any number of conversations.

## Tests

| Test | What |
|---|---|
| `tests/ml/test_chat_template_<name>.fd` (one per template) | 11 pinned chat templates x 20 conversations (220 renders: plain turns, system prompts, whitespace and Unicode, quotes and backslashes, tool definitions, tool calls and tool results, conversations a template refuses) byte for byte |
| `tests/ml/test_jinja.fd` | 48 one-feature templates, plus a parse error and `chat_template_render` |

The oracles (`tests/ml/oracle/chat_template_<name>.json`,
`jinja_features.json`) are rendered by jinja2 3.1.6 set up as
transformers sets it up (`tests/ml/oracle/gen_chat_template.py`;
transformers itself is not installed on the machine that wrote them). The
templates are in `tests/ml/data/chat_templates/`: eight downloaded from the
model's own repository at a pinned revision (`downloaded.json` has the URL
and revision of each: Qwen2.5-0.5B-Instruct, Mistral-7B-Instruct-v0.3,
Phi-3-mini-4k-instruct, zephyr-7b-beta, SmolLM2-360M-Instruct,
granite-3.0-2b-instruct, OLMo-2-1124-7B-Instruct,
DeepSeek-R1-Distill-Qwen-1.5B), and three hand-written after the model
cards of gated repositories (Llama 3, Llama 3.1 with tools, Gemma 2). A
template's own `raise_exception` message must be the same; other failures
(a template that adds a string to a dict) must fail too.

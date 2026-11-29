#!/usr/bin/env python3
"""Oracle of tests/ml/test_chat_template.fd (aiml-roadmap AI41).

For each pinned chat template in tests/ml/data/chat_templates/ (eight
downloaded from the model's own Hugging Face repository at a pinned
revision, listed with its URL in downloaded.json; three hand-written after
the model cards of gated repositories: Llama 3, Llama 3.1, Gemma 2) it
renders the 20 conversations below and writes
tests/ml/oracle/chat_template_<name>.json: the template text, the special
tokens, and per conversation the text, or the error when the template
refuses it.

The renderer is jinja2 set up as transformers' apply_chat_template sets it
up (transformers/utils/chat_template_utils.py, _compile_jinja_template and
render_jinja_template, 4.4x): an ImmutableSandboxedEnvironment with
trim_blocks, lstrip_blocks and the loopcontrols extension, transformers'
own tojson filter (json.dumps with ensure_ascii=False), its
{% generation %} tag (AssistantTracker, here rendering its body), the globals
raise_exception and strftime_now, and the variables messages, tools
(None when there are none), documents (None), add_generation_prompt and the
tokenizer's special tokens. transformers itself is not installed here, so
this is that setup rewritten, not transformers run.

An error raised by the template (raise_exception) is kept with its message,
which the Fides renderer must give too; any other exception (a template
that cannot take a conversation, e.g. string + dict) is kept as
"error_any": the Fides renderer must fail too, with any message.
Deterministic: no clock (strftime_now is pinned to 26 Jul 2024, the date
jinja.fd defaults to).
"""

import datetime
import json
import os
import sys

import jinja2
import jinja2.ext
from jinja2.sandbox import ImmutableSandboxedEnvironment

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
TPL = os.path.join(ROOT, "tests", "ml", "data", "chat_templates")

HAND = {
    "llama3": {"source": "hand-written after the chat_template of meta-llama/Meta-Llama-3-8B-Instruct (gated repository)",
               "special_tokens": {"bos_token": "<|begin_of_text|>", "eos_token": "<|eot_id|>"}},
    "llama3_1": {"source": "hand-written after the chat_template of meta-llama/Llama-3.1-8B-Instruct (gated repository)",
                 "special_tokens": {"bos_token": "<|begin_of_text|>", "eos_token": "<|eot_id|>"}},
    "gemma2": {"source": "hand-written after the chat_template of google/gemma-2-2b-it (gated repository)",
               "special_tokens": {"bos_token": "<bos>", "eos_token": "<eos>", "pad_token": "<pad>", "unk_token": "<unk>"}},
}


class AssistantTracker(jinja2.ext.Extension):
    """transformers' {% generation %} tag, rendered as its body (transformers
    also records where the body starts and ends when asked for an assistant
    mask; nothing here asks)."""
    tags = {"generation"}

    def parse(self, parser):
        lineno = next(parser.stream).lineno
        body = parser.parse_statements(("name:endgeneration",), drop_needle=True)
        return jinja2.nodes.CallBlock(self.call_method("_render", []), [], [], body).set_lineno(lineno)

    def _render(self, caller):
        return caller()


def compile_template(text):
    def raise_exception(message):
        raise jinja2.exceptions.TemplateError(message)

    def tojson(x, ensure_ascii=False, indent=None, separators=None, sort_keys=False):
        return json.dumps(x, ensure_ascii=ensure_ascii, indent=indent, separators=separators, sort_keys=sort_keys)

    def strftime_now(fmt):
        return datetime.datetime(2024, 7, 26).strftime(fmt)

    env = ImmutableSandboxedEnvironment(trim_blocks=True, lstrip_blocks=True,
                                        extensions=[AssistantTracker, jinja2.ext.loopcontrols])
    env.filters["tojson"] = tojson
    env.globals["raise_exception"] = raise_exception
    env.globals["strftime_now"] = strftime_now
    return env.from_string(text)


TOOLS = [
    {"type": "function", "function": {
        "name": "get_weather",
        "description": "Get the current weather in a city.",
        "parameters": {"type": "object", "properties": {
            "location": {"type": "string", "description": "The city, e.g. Paris"},
            "unit": {"type": "string", "enum": ["celsius", "fahrenheit"]}},
            "required": ["location"]}}},
    {"type": "function", "function": {
        "name": "search",
        "description": "Search the web; returns the top hits.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string"},
            "max_results": {"type": "integer", "default": 5}},
            "required": ["query"]},
        "return": {"type": "array"}}},
]

U = lambda c: {"role": "user", "content": c}  # noqa: E731
A = lambda c: {"role": "assistant", "content": c}  # noqa: E731
SYS = lambda c: {"role": "system", "content": c}  # noqa: E731


def call(cid, name, args):
    return {"id": cid, "type": "function", "function": {"name": name, "arguments": args}}


CONVS = [
    ("single_user", [U("Hello!")], None, True),
    ("system_user", [SYS("You are a terse assistant."), U("What is 2+2?")], None, True),
    ("three_turns", [U("Hi"), A("Hello! How can I help?"), U("Tell me a joke.")], None, True),
    ("system_three_turns_no_prompt", [SYS("Be kind."), U("Hi"), A("Hi there."), U("Bye")], None, False),
    ("padded_content", [U("  spaced out  \n"), A("\n\n  ok  "), U("\tagain\t")], None, True),
    ("unicode", [U("Café ☕ — naïve 日本語 😀 Ελληνικά"), A("Très bien ✓"), U("ok 👍")], None, True),
    ("quotes_backslashes", [U('He said "hi" and \'bye\'; path C:\\dir\\file \\n {"k": 1}\nsecond line')], None, True),
    ("empty_content", [U("")], None, True),
    ("ends_with_assistant", [U("Name a color."), A("Blue.")], None, False),
    ("six_messages", [U("1"), A("one"), U("2"), A("two"), U("3"), A("three")], None, True),
    ("tools_question", [U("What's the weather in Paris?")], TOOLS, True),
    ("tool_call_round_trip", [
        U("What's the weather in Paris?"),
        {"role": "assistant", "content": "", "tool_calls": [call("call12345", "get_weather", {"location": "Paris", "unit": "celsius"})]},
        {"role": "tool", "tool_call_id": "call12345", "name": "get_weather", "content": "{\"temperature\": 21.5, \"sky\": \"clear\"}"},
    ], TOOLS, True),
    ("two_tool_calls", [
        U("Weather in Paris and Rome?"),
        {"role": "assistant", "content": "", "tool_calls": [
            call("callAAAAA", "get_weather", {"location": "Paris"}),
            call("callBBBBB", "get_weather", {"location": "Rome"})]},
        {"role": "tool", "tool_call_id": "callAAAAA", "name": "get_weather", "content": "18"},
        {"role": "tool", "tool_call_id": "callBBBBB", "name": "get_weather", "content": "24"},
    ], TOOLS, True),
    ("tool_args_nested", [
        U("Search for café prices"),
        {"role": "assistant", "content": "", "tool_calls": [call("call00001", "search", {
            "query": "café \"prices\" ☕", "max_results": 3, "filters": {"lang": ["fr", "en"], "safe": True, "since": None, "score": 0.25}})]},
        {"role": "tool", "tool_call_id": "call00001", "name": "search", "content": "[]"},
        A("Nothing found."),
    ], TOOLS, False),
    ("system_and_tools", [SYS("You can call tools."), U("Find news about Fides.")], TOOLS, True),
    ("template_like_text", [U("{{ not a tag }} {% raw %} {# no #} <|eot_id|> [INST]")], None, True),
    ("two_users_in_a_row", [U("first"), U("second")], None, True),
    ("system_only", [SYS("Only a system message.")], None, True),
    ("assistant_first", [A("I speak first."), U("ok")], None, True),
    ("tools_empty_list", [U("No tools here.")], [], True),
]


def render(tpl, special, msgs, tools, agp):
    ctx = dict(special)
    return tpl.render(messages=msgs, tools=tools, documents=None, add_generation_prompt=agp, **ctx)


def main():
    names = sorted(n[:-6] for n in os.listdir(TPL) if n.endswith(".jinja"))
    with open(os.path.join(TPL, "downloaded.json"), encoding="utf-8") as f:
        downloaded = json.load(f)
    assert len(CONVS) == 20
    total = 0
    for name in names:
        with open(os.path.join(TPL, name + ".jinja"), encoding="utf-8", newline="") as f:
            text = f.read()
        info = downloaded.get(name) or HAND[name]
        special = info["special_tokens"]
        tpl = compile_template(text)
        cases = []
        for cid, msgs, tools, agp in CONVS:
            case = {"id": cid, "messages": msgs, "tools": tools, "add_generation_prompt": agp}
            try:
                case["want"] = render(tpl, special, msgs, tools, agp)
            except jinja2.exceptions.UndefinedError as e:
                case["error_any"] = "%s: %s" % (type(e).__name__, e)
            except jinja2.exceptions.TemplateError as e:
                case["error"] = str(e)
            except Exception as e:  # noqa: BLE001 - kept as "fails with any message"
                case["error_any"] = "%s: %s" % (type(e).__name__, e)
            cases.append(case)
        doc = {
            "name": "chat_template_" + name,
            "function": "jinja::jinja_compile, jinja_render (chat templates)",
            "reference": "jinja2 %s, set up as transformers' apply_chat_template (see generator)" % jinja2.__version__,
            "generator": "tests/ml/oracle/gen_chat_template.py",
            "template_source": info.get("source"),
            "revision": info.get("revision", ""),
            "template": text,
            "special_tokens": special,
            "tolerance": {"kind": "exact"},
            "cases": cases,
        }
        path = os.path.join(HERE, "chat_template_%s.json" % name)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.write("\n")
        n_err = sum(1 for c in cases if "error" in c or "error_any" in c)
        total += len(cases)
        print("wrote %s: %d conversations, %d refused, %d bytes" % (os.path.relpath(path, ROOT), len(cases), n_err, os.path.getsize(path)))
    print("%d templates, %d renders" % (len(names), total))
    return 0


if __name__ == "__main__":
    sys.exit(main())

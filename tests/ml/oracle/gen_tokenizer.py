#!/usr/bin/env python3
"""Oracle for stdlib/tokenizer.fd (aiml-roadmap AI33).

Writes tokenizer_corpus.json plus one small oracle file per pinned tokenizer.
The corpus is deterministic and deliberately heavy in the cases tokenizer
implementations get wrong: emoji sequences, CJK, combining marks, NFKC-only
characters, odd whitespace, punctuation, numbers and replacement characters
(the JSON encoding of the malformed-UTF-8 inputs; see test_tokenizer.fd for
raw-byte probes).
"""

import hashlib
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
DATA = os.path.join(ROOT, "tests", "ml", "data", "tokenizers")
OUT = os.path.join(ROOT, "tests", "ml", "oracle")

try:
    import tokenizers as hf_tokenizers
except ImportError as e:
    print("gen_tokenizer.py: pip install tokenizers is required", file=sys.stderr)
    raise
try:
    import sentencepiece
except ImportError as e:
    print("gen_tokenizer.py: pip install sentencepiece is required", file=sys.stderr)
    raise


def corpus():
    rows = []

    # Plain and punctuation-heavy English, contractions, numbers and case.
    ascii_templates = [
        "The quick brown fox jumps over the lazy dog {i}.",
        "I'm testing tokenizer number {i}, aren't I?",
        "Hello world! This is sentence {i}?? Really...",
        "In 2026, model v{i}.0 cost ${price}.99 and scored 98.{i2}%",
        "don't can't won't it's we're they've I'd `quoted` \"double\"",
        "Order {i}: alpha,beta;gamma:delta(epsilon)[zeta]{{eta}}",
        "e-mail addresses look like user+{i}@example.com in text",
        "Hyphenated well-known state-of-the-art tokenization test {i}",
        "NASA FBI HTTP SSL JSON XML protobuf SQL number {i}",
        "One   two    three     spaces before sentence {i}",
    ]
    for i in range(180):
        s = ascii_templates[i % len(ascii_templates)].format(i=i, i2=i % 10, price=(i * 37) % 900)
        if i % 7 == 0:
            s = s.upper()
        elif i % 7 == 1:
            s = s.lower()
        elif i % 7 == 2:
            s = "  " + s + "  "
        rows.append(s)

    # Chinese, Japanese, Korean and mixed-script text.
    cjk_parts = [
        "人工智能编译器正在处理第{i}个句子。",
        "東京は雨です。テスト{i}番を実行します。",
        "한국어 토크나이저 시험 문장 {i}입니다.",
        "世界你好， tokenizer 混合 {i} テスト입니다。",
        "漢字かな交じり文とEnglish wordsと数字123：{i}",
        "机器学习需要分词器、张量与注意カ。項目{i}",
        "标点符号：，。！？；：“”‘’（）《》【】〜{i}",
        "繁體中文測試句子，編號{i}，包含標點。",
    ]
    for i in range(160):
        s = cjk_parts[i % len(cjk_parts)].format(i=i)
        if i % 5 == 0:
            s += " 😀"
        if i % 11 == 0:
            s = " " + s + "\n"
        rows.append(s)

    # Emoji, including skin tones, ZWJ sequences, flags and symbols.
    emojis = [
        "😀", "😃", "😄", "😁", "🤣", "😊", "😍", "🤔", "👍", "👎",
        "👨‍👩‍👧‍👦", "🏳️‍🌈", "🇺🇸", "🇯🇵", "👩🏽‍💻", "🧑🏿‍🚀", "❤️", "♻️",
        "🔥", "✨", "🌍", "🚀", "🧠", "📚", "⚙️", "🙂", "🙃", "🫠",
    ]
    for i in range(120):
        e = emojis[i % len(emojis)]
        if i % 6 == 0:
            s = e + e + " " + emojis[(i + 3) % len(emojis)] + " emoji run"
        elif i % 6 == 1:
            s = "emoji " + e + " in the middle " + emojis[(i + 1) % len(emojis)]
        elif i % 6 == 2:
            s = "😀😃😄😁🤣😊 " + str(i) + " 🚀🌍✨"
        elif i % 6 == 3:
            s = e + "\n" + e + "\t" + e
        elif i % 6 == 4:
            s = "family 👨‍👩‍👧‍👦 flag 🇺🇸 technologist 👩🏽‍💻 " + str(i)
        else:
            s = e + str(i)
        rows.append(s)

    # Normalization-sensitive text: composed/decomposed accents, ligatures,
    # compatibility width, mathematical letters and non-Latin scripts.
    norm_parts = [
        "café naïve résumé jalapeño {i}",
        "cafe\u0301 nai\u0308ve re\u0301sume\u0301 {i}",
        "ﬁ ﬂ ｶﾀｶﾅ １２３ ＡＢＣ abc {i}",
        "①②③ ㍿ ㌀ ㌫ ㍑ ㋿ test {i}",
        "𝐀𝐁𝐂 𝐚𝐛𝐜 𝕏𝕐𝕑 mathematical {i}",
        "İ I ı i σ Σ ς greek turkish {i}",
        "Ångström åstro\u0308m z̷̨̛̺̲ test {i}",
        "हिन्दी परीक्षण वाक्य {i} संख्या",
        "עברית מבחן טוקנים {i}",
        "العربية اختبار الرموز {i}",
    ]
    for i in range(140):
        rows.append(norm_parts[i % len(norm_parts)].format(i=i))

    # Whitespace and control characters. The replacement characters stand in
    # the corpus for byte strings that are not valid UTF-8 (raw-byte probes in
    # the Fides test use the bytes themselves).
    for i in range(120):
        k = i % 12
        if k == 0:
            s = ""
        elif k == 1:
            s = " "
        elif k == 2:
            s = "  hello  "
        elif k == 3:
            s = "a\n\n b" + str(i)
        elif k == 4:
            s = "\tA\t B\t" + str(i)
        elif k == 5:
            s = "line1\r\nline2\rline3\n" + str(i)
        elif k == 6:
            s = "a\u00a0b\u2003c\u202fd" + str(i)
        elif k == 7:
            s = "bad utf8 � replacement � char " + str(i)
        elif k == 8:
            s = "trailing spaces      "
        elif k == 9:
            s = "      leading spaces"
        elif k == 10:
            s = "vertical\vtab form\ffeed " + str(i)
        else:
            s = "control\u0001bits\u0002and nul\u0000end" + str(i)
        rows.append(s)

    # Code, URLs, math and symbol-dense text.
    code_parts = [
        "fn main() -> i64 {{ return {i}; }}",
        "https://example.com/path/{i}?q=token&lang=en#frag",
        "C:\\Users\\test\\file_{i}.txt and /usr/local/bin/fid",
        "SELECT * FROM tokens WHERE id = {i} ORDER BY score DESC;",
        "regex ^[A-Za-z_][A-Za-z0-9_]*$ plus \\p{{L}}+ test {i}",
        "math ∑ᵢ xᵢ² ≤ ∫₀¹ f(x) dx ± ε → ∞ case {i}",
        "json {{\"key\": [1, 2, {i}], \"ok\": true, \"none\": null}}",
        "html <div class=\"tok-{i}\">&amp; entities &lt;tag&gt;</div>",
        "0xdeadbeef 0b101010 1e-9 -42 +3.14159 case {i}",
        "emoji in code: print('😀', {i}) # comment 😀",
    ]
    for i in range(140):
        rows.append(code_parts[i % len(code_parts)].format(i=i))

    # Deterministic pseudo-random multilingual mixtures.
    rng = random.Random(1337)
    words = [
        "hello", "world", "tokenizer", "compiler", "vector", "cache",
        "世界", "東京", "한국어", "😀", "🚀", "café", "naïve", "数値",
        "alpha", "beta", "gamma", "don't", "123", "45.67", "edge-case",
        "newline\n", "tab\t", "spaces  ", "symbols!?",
    ]
    for i in range(140):
        n = 4 + (i % 9)
        s = " ".join(rng.choice(words) for _ in range(n))
        if i % 8 == 0:
            s = s.upper()
        if i % 8 == 1:
            s = " " + s + " "
        if i % 8 == 2:
            s += "。"
        rows.append(s + " #" + str(i))

    if len(rows) != 1000:
        raise AssertionError(len(rows))
    return rows


def write_json(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def case_rows(texts, ids_rows, decode_rows):
    return [
        {"id": "s%04d" % i, "ids": ids_rows[i], "decode": decode_rows[i]}
        for i in range(len(texts))
    ]


def main():
    texts = corpus()
    os.makedirs(OUT, exist_ok=True)
    write_json(os.path.join(OUT, "tokenizer_corpus.json"), {
        "name": "tokenizer_corpus",
        "reference": "deterministic generator",
        "generator": "tests/ml/oracle/gen_tokenizer.py",
        "tolerance": {"kind": "exact"},
        "cases": [{"id": "s%04d" % i, "text": s} for i, s in enumerate(texts)],
    })

    json_models = [
        ("gpt2", "gpt2.json"),
        ("bert", "bert-base-uncased.json"),
        ("llama3", "llama3.json"),
        ("mistral_json", "mistral.json"),
        ("qwen2", "qwen2.json"),
        ("roberta", "roberta-base.json"),
        ("phi2", "phi-2.json"),
        ("t5_json", "t5-base.json"),
        ("xlm_json", "xlm-roberta-base.json"),
        ("falcon", "falcon-7b.json"),
    ]
    sp_models = [
        ("mistral_sp", "mistral.model"),
        ("gemma_sp", "gemma.model"),
        ("t5_sp", "t5-base.model"),
        ("xlm_sp", "xlm-roberta-base.model"),
    ]

    print("tokenizers", hf_tokenizers.__version__, "sentencepiece", sentencepiece.__version__)
    for name, fn in json_models:
        path = os.path.join(DATA, fn)
        tk = hf_tokenizers.Tokenizer.from_file(path)
        ids_rows = []
        decode_rows = []
        for s in texts:
            ids = tk.encode(s).ids
            ids_rows.append(ids)
            decode_rows.append(tk.decode(ids, skip_special_tokens=True))
        write_json(os.path.join(OUT, "tokenizer_" + name + ".json"), {
            "name": "tokenizer_" + name,
            "function": "tokenizer::tokenizer_encode_full/tokenizer_decode_full",
            "reference": "huggingface tokenizers " + hf_tokenizers.__version__,
            "generator": "tests/ml/oracle/gen_tokenizer.py",
            "tokenizer": "tests/ml/data/tokenizers/" + fn,
            "format": "json",
            "sha256": sha256(path),
            "tolerance": {"kind": "exact"},
            "cases": case_rows(texts, ids_rows, decode_rows),
        })
        print(name, "ok")

    for name, fn in sp_models:
        path = os.path.join(DATA, fn)
        sp = sentencepiece.SentencePieceProcessor(model_file=path)
        ids_rows = [sp.encode(s, out_type=int) for s in texts]
        decode_rows = [sp.decode(ids) for ids in ids_rows]
        write_json(os.path.join(OUT, "tokenizer_" + name + ".json"), {
            "name": "tokenizer_" + name,
            "function": "tokenizer::tokenizer_encode_full/tokenizer_decode_full",
            "reference": "sentencepiece " + sentencepiece.__version__,
            "generator": "tests/ml/oracle/gen_tokenizer.py",
            "tokenizer": "tests/ml/data/tokenizers/" + fn,
            "format": "sentencepiece",
            "sha256": sha256(path),
            "tolerance": {"kind": "exact"},
            "cases": case_rows(texts, ids_rows, decode_rows),
        })
        print(name, "ok")


if __name__ == "__main__":
    main()

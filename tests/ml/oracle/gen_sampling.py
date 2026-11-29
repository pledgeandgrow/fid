"""Oracles for stdlib/sampling.fd (aiml-roadmap AI39): tests/ml/oracle/sampling_*.json.

sampling_procs.json   the logits processors of Hugging Face transformers
                      (generation/logits_process.py: Temperature, TopK,
                      TopP, MinP, RepetitionPenalty; SequenceBias for
                      one-token sequences) on fixed logits, and the
                      frequency / presence penalties of OpenAI's definition.
                      transformers is not installed on this machine: the
                      processors' __call__ bodies are transcribed below in
                      torch float64, line for line (transformers 4.4x).
                      The top-p and min-p cases are chosen so that no
                      cumulative probability or probability lies within
                      1e-9 of its threshold (the summation order cannot
                      change which tokens stay).
sampling_chi2.json    distributions (softmax at a temperature, and after
                      top-k / top-p) as mpmath computes them at 50 digits,
                      the sample count and scipy's chi-square critical value
                      at p = 0.001: the test draws 100,000 tokens with its
                      seeded stream and its statistic must stay below it.
sampling_beam.json    beam search on a toy Markov model (logits of the next
                      token given the last), against a Python implementation
                      of the same algorithm (HF's BeamSearchScorer with
                      early_stopping=True: 2 * num_beams candidates, an end
                      of sequence among the first num_beams finishes a
                      hypothesis scored sum / generated_len ** length_penalty).
sampling_stop.json    stop strings: Python's str.find, the earliest.
sampling_schema.json  a schema, documents it accepts or not (json.loads and
                      the schema's rules), for the guided generation test.
"""
import json
import math
import os
import struct

import mpmath
import numpy as np
import torch
from scipy import stats

torch.set_default_dtype(torch.float64)
HERE = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(39)
NINF = float("-inf")


def hx(x):
    return struct.pack(">d", float(x)).hex()


def hv(v):
    return [hx(x) for x in v]


# ── HF's processors, transcribed (scores: [1, V] float64) ──

def hf_temperature(scores, t):
    return scores / t


def hf_top_k(scores, top_k, min_tokens_to_keep=1, filter_value=NINF):
    top_k = min(max(top_k, min_tokens_to_keep), scores.size(-1))
    indices_to_remove = scores < torch.topk(scores, top_k)[0][..., -1, None]
    return scores.masked_fill(indices_to_remove, filter_value)


def hf_top_p(scores, top_p, min_tokens_to_keep=1, filter_value=NINF):
    sorted_logits, sorted_indices = torch.sort(scores, descending=False)
    cumulative_probs = sorted_logits.softmax(dim=-1).cumsum(dim=-1)
    sorted_indices_to_remove = cumulative_probs <= (1 - top_p)
    sorted_indices_to_remove[..., -min_tokens_to_keep:] = 0
    indices_to_remove = sorted_indices_to_remove.scatter(1, sorted_indices, sorted_indices_to_remove)
    # the margin: no cumulative probability near the threshold
    gap = (cumulative_probs - (1 - top_p)).abs().min().item()
    assert gap > 1e-9, gap
    return scores.masked_fill(indices_to_remove, filter_value)


def hf_min_p(scores, min_p, min_tokens_to_keep=1, filter_value=NINF):
    probs = torch.softmax(scores, dim=-1)
    top_probs, _ = probs.max(dim=-1, keepdim=True)
    scaled_min_p = min_p * top_probs
    tokens_to_remove = probs < scaled_min_p
    sorted_indices = torch.argsort(scores, descending=True, dim=-1)
    sorted_indices_to_remove = torch.gather(tokens_to_remove, dim=-1, index=sorted_indices)
    sorted_indices_to_remove[..., :min_tokens_to_keep] = False
    indices_to_remove = sorted_indices_to_remove.scatter(1, sorted_indices, sorted_indices_to_remove)
    gap = ((probs - scaled_min_p).abs() / scaled_min_p).min().item()
    assert gap > 1e-9, gap
    return scores.masked_fill(indices_to_remove, filter_value)


def hf_repetition(input_ids, scores, penalty):
    score = torch.gather(scores, 1, input_ids)
    score = torch.where(score < 0, score * penalty, score / penalty)
    return scores.scatter(1, input_ids, score)


def hf_sequence_bias_one_token(scores, ids, bias):
    out = scores.clone()
    for t, b in zip(ids, bias):
        out[0, t] = out[0, t] + b
    return out


def openai_freq_presence(scores, history, frequency, presence):
    out = scores.clone()
    counts = np.bincount(np.array(history, dtype=np.int64), minlength=scores.size(-1))
    for j in range(scores.size(-1)):
        c = int(counts[j])
        if c > 0:
            out[0, j] = (out[0, j] - c * frequency) - presence
    return out


def vec(t):
    return [float(x) for x in t.reshape(-1)]


def gen_procs():
    V = 12
    cases = []
    for k in range(6):
        logits = np.round(rng.standard_normal(V) * 2.0, 3)
        while len(set(logits)) < V:
            logits = np.round(rng.standard_normal(V) * 2.0, 3)
        s = torch.tensor(logits).reshape(1, V)
        hist = [int(x) for x in rng.integers(0, V, size=8)]
        temp = [0.7, 1.3, 0.5, 2.0, 1.0, 0.9][k]
        top_k = [3, 5, 1, 12, 4, 20][k]
        top_p = None
        for cand in [0.9, 0.8, 0.95, 0.5, 0.7, 0.6, 0.85, 0.75]:
            try:
                hf_top_p(s, cand)
                top_p = cand
                break
            except AssertionError:
                continue
        min_p = None
        for cand in [0.1, 0.05, 0.2, 0.3, 0.15]:
            try:
                hf_min_p(s, cand)
                min_p = cand
                break
            except AssertionError:
                continue
        min_keep = [1, 2, 1, 3, 1, 1][k]
        rep = [1.2, 1.5, 0.8, 1.1, 2.0, 1.3][k]
        freq, pres = [(0.5, 0.25), (0.1, 0.0), (0.0, 1.0), (1.5, 0.5), (0.3, 0.3), (2.0, 0.0)][k]
        bias_ids = [int(x) for x in rng.integers(0, V, size=3)]
        bias = [float(x) for x in np.round(rng.standard_normal(3) * 3, 2)]
        ids = torch.tensor(hist, dtype=torch.int64).reshape(1, -1)
        c = {"id": "procs/%d" % k, "logits": hv(logits), "history": hist,
             "temperature": hx(temp), "top_k": top_k, "top_p": hx(top_p), "min_p": hx(min_p), "min_keep": min_keep,
             "repetition_penalty": hx(rep), "frequency": hx(freq), "presence": hx(pres),
             "bias_ids": bias_ids, "bias": hv(bias)}
        c["want_temperature"] = hv(vec(hf_temperature(s, temp)))
        c["want_top_k"] = hv(vec(hf_top_k(s, top_k, min_keep)))
        c["want_top_p"] = hv(vec(hf_top_p(s, top_p, min_keep)))
        c["want_min_p"] = hv(vec(hf_min_p(s, min_p, min_keep)))
        c["want_repetition"] = hv(vec(hf_repetition(ids, s, rep)))
        c["want_freq_presence"] = hv(vec(openai_freq_presence(s, hist, freq, pres)))
        c["want_bias"] = hv(vec(hf_sequence_bias_one_token(s, bias_ids, bias)))
        # the whole chain in HF's order: repetition, frequency/presence,
        # bias, temperature, top-k, top-p, min-p
        x = hf_repetition(ids, s, rep)
        x = openai_freq_presence(x, hist, freq, pres)
        x = hf_sequence_bias_one_token(x, bias_ids, bias)
        x = hf_temperature(x, temp)
        x = hf_top_k(x, top_k, min_keep)
        try:
            x = hf_top_p(x, top_p, min_keep)
            x = hf_min_p(x, min_p, min_keep)
            c["want_chain"] = hv(vec(x))
        except AssertionError:
            pass
        cases.append(c)
    return {"name": "sampling_procs", "function": "sampling::sampling_temperature .. sampling_process",
            "reference": "Hugging Face transformers 4.4x LogitsProcessors (transcribed; transformers not installed), torch %s float64; OpenAI frequency/presence penalties" % torch.__version__,
            "generator": "tests/ml/oracle/gen_sampling.py", "tolerance": {"kind": "exact"}, "cases": cases}


def mp_softmax(logits, keep=None):
    mpmath.mp.dps = 50
    xs = [mpmath.mpf(float(x)) for x in logits]
    es = [mpmath.e ** x if (keep is None or keep[i]) else mpmath.mpf(0) for i, x in enumerate(xs)]
    s = sum(es)
    return [float(e / s) for e in es]


def gen_chi2():
    cases = []
    N = 100000
    specs = [("softmax_t1", 10, 1.0, 0, 1.0), ("softmax_t07", 10, 0.7, 0, 1.0), ("top_k_top_p", 16, 1.2, 8, 0.9)]
    for name, V, temp, top_k, top_p in specs:
        logits = np.round(rng.standard_normal(V) * 1.5, 3)
        x = torch.tensor(logits).reshape(1, V) / temp
        keep = [True] * V
        if top_k > 0:
            x = hf_top_k(x, top_k)
        if top_p < 1.0:
            x = hf_top_p(x, top_p)
        keep = [not math.isinf(float(v)) for v in x.reshape(-1)]
        p = mp_softmax([float(v) if k else 0.0 for v, k in zip(x.reshape(-1), keep)], keep)
        df = sum(1 for k in keep if k) - 1
        crit = float(stats.chi2.ppf(0.999, df))
        cases.append({"id": "chi2/" + name, "logits": hv(logits), "temperature": hx(temp), "top_k": top_k, "top_p": hx(top_p),
                      "n": N, "seed": 1000 + len(cases), "probs": hv(p), "df": df, "critical": hx(crit)})
    return {"name": "sampling_chi2", "function": "sampling::sampler_next (draws), sampling_draw_cdf",
            "reference": "mpmath 50-digit softmax; scipy.stats.chi2.ppf(0.999, df)",
            "generator": "tests/ml/oracle/gen_sampling.py", "tolerance": {"kind": "exact"}, "cases": cases}


# ── beam search ──

def log_softmax(v):
    m = max(v)
    s = 0.0
    for x in v:
        s += math.exp(x - m)
    lse = m + math.log(s)
    return [x - lse for x in v]


def beam_search(table, prompt, num_beams, eos, max_new, lp):
    V = len(table)
    live = [list(prompt)]
    scores = [0.0]
    fin = []  # (score, tokens)
    steps = 0
    done = False

    def add(tokens, s, gen_len):
        sc = s / (gen_len ** lp)
        if len(fin) >= num_beams:
            worst = min(range(len(fin)), key=lambda i: (fin[i][0], i))
            # first minimum (Fides scans for the first strict minimum)
            w = 0
            for i in range(len(fin)):
                if fin[i][0] < fin[w][0]:
                    w = i
            if not sc > fin[w][0]:
                return
            fin[w] = (sc, list(tokens))
        else:
            fin.append((sc, list(tokens)))

    while not done:
        cand = []
        for b, toks in enumerate(live):
            lps = log_softmax(table[toks[-1]])
            for j in range(V):
                cand.append((scores[b] + lps[j], b, j))
        order = []
        used = [False] * len(cand)
        for _ in range(min(2 * num_beams, len(cand))):
            best = -1
            for i, c in enumerate(cand):
                if not used[i] and (best < 0 or c[0] > cand[best][0]):
                    best = i
            used[best] = True
            order.append(best)
        nl, ns = [], []
        for r, ci in enumerate(order):
            if len(ns) >= num_beams:
                break
            s, b, j = cand[ci]
            if j == eos:
                if r < num_beams:
                    add(live[b], s, steps + 1)
            else:
                nl.append(live[b] + [j])
                ns.append(s)
        live, scores = nl, ns
        steps += 1
        if len(fin) >= num_beams:
            done = True
        elif steps >= max_new or not live:
            for b in range(len(live)):
                add(live[b], scores[b], steps)
            done = True
    best = 0
    for i in range(len(fin)):
        if fin[i][0] > fin[best][0]:
            best = i
    return fin[best][1], fin[best][0], sorted(f[0] for f in fin)


def gen_beam():
    cases = []
    for k, (V, nb, mx, lp) in enumerate([(6, 3, 6, 1.0), (6, 2, 5, 0.5), (8, 4, 7, 1.0), (5, 1, 6, 1.0), (7, 3, 4, 2.0)]):
        table = np.round(rng.standard_normal((V, V)) * 2.0, 3)
        table[:, 0] -= 1.0  # the end token (0) a little less likely
        prompt = [int(rng.integers(1, V))]
        toks, score, allsc = beam_search(table.tolist(), prompt, nb, 0, mx, lp)
        cases.append({"id": "beam/%d" % k, "vocab": V, "table": hv(table.reshape(-1)), "prompt": prompt,
                      "num_beams": nb, "eos": 0, "max_new": mx, "length_penalty": hx(lp),
                      "want_tokens": toks, "want_score": hx(score)})
    return {"name": "sampling_beam", "function": "sampling::beam_new, beam_step, beam_best",
            "reference": "a Python implementation of the same algorithm (HF BeamSearchScorer, early_stopping=True)",
            "generator": "tests/ml/oracle/gen_sampling.py",
            "tolerance": {"kind": "close", "rel": hx(1e-12), "abs": hx(1e-12), "note": "rel 1e-12 (exp and log of libm)"},
            "cases": cases}


def gen_stop():
    cases = []
    for k, (text, stops) in enumerate([("Hello world. Bye", ["."]), ("abc</s>def</s>", ["</s>", "def"]),
                                       ("no stop here", ["\n", "STOP"]), ("aaab", ["ab", "aab"]),
                                       ("x\n\nUser:", ["User:", "\n\n"]), ("", ["a"])]):
        best, which = -1, -1
        for i, s in enumerate(stops):
            p = text.find(s)
            if p >= 0 and (best < 0 or p < best):
                best, which = p, i
        cut = text if best < 0 else text[:best]
        cases.append({"id": "stop/%d" % k, "text": text, "stops": stops, "want_pos": best, "want_which": which, "want_cut": cut})
    return {"name": "sampling_stop", "function": "sampling::sampling_find_stop, sampling_cut_at_stop",
            "reference": "Python str.find (the earliest stop string)", "generator": "tests/ml/oracle/gen_sampling.py",
            "tolerance": {"kind": "exact"}, "cases": cases}


SCHEMA = {"type": "object", "properties": {
    "name": {"type": "string", "maxLength": 6},
    "count": {"type": "integer", "maxDigits": 4},
    "ok": {"type": "boolean"},
    "color": {"enum": ["red", "green", "blue"]},
    "tags": {"type": "array", "items": {"type": "integer", "maxDigits": 2}, "maxItems": 3},
    "meta": {"type": "object", "properties": {"v": {"const": 1}, "n": {"type": "null"}}}}}


def schema_valid(doc_text):
    """The schema's rules on a compact document (keys in order)."""
    try:
        v = json.loads(doc_text)
    except ValueError:
        return False
    if json.dumps(v, separators=(",", ":")) != doc_text:
        return False
    if not isinstance(v, dict) or list(v.keys()) != list(SCHEMA["properties"].keys()):
        return False
    if not isinstance(v["name"], str) or len(v["name"]) > 6 or any(ord(c) < 32 or ord(c) > 126 or c in '"\\' for c in v["name"]):
        return False
    if type(v["count"]) is not int or len(str(abs(v["count"]))) > 4:
        return False
    if type(v["ok"]) is not bool or v["color"] not in ("red", "green", "blue"):
        return False
    if not isinstance(v["tags"], list) or len(v["tags"]) > 3 or any(type(t) is not int or len(str(abs(t))) > 2 for t in v["tags"]):
        return False
    return v["meta"] == {"v": 1, "n": None} and list(v["meta"].keys()) == ["v", "n"]


def gen_schema():
    docs = ['{"name":"ab","count":12,"ok":true,"color":"red","tags":[1,2],"meta":{"v":1,"n":null}}',
            '{"name":"","count":-7,"ok":false,"color":"blue","tags":[],"meta":{"v":1,"n":null}}',
            '{"name":"abcdef","count":0,"ok":true,"color":"green","tags":[0,-5,99],"meta":{"v":1,"n":null}}',
            '{"name":"abcdefg","count":1,"ok":true,"color":"red","tags":[],"meta":{"v":1,"n":null}}',
            '{"name":"a","count":01,"ok":true,"color":"red","tags":[],"meta":{"v":1,"n":null}}',
            '{"name":"a","count":12345,"ok":true,"color":"red","tags":[],"meta":{"v":1,"n":null}}',
            '{"name":"a","count":1,"ok":yes,"color":"red","tags":[],"meta":{"v":1,"n":null}}',
            '{"name":"a","count":1,"ok":true,"color":"pink","tags":[],"meta":{"v":1,"n":null}}',
            '{"name":"a","count":1,"ok":true,"color":"red","tags":[1,2,3,4],"meta":{"v":1,"n":null}}',
            '{"name":"a","count":1,"ok":true,"color":"red","tags":[],"meta":{"v":2,"n":null}}',
            '{"count":1,"name":"a","ok":true,"color":"red","tags":[],"meta":{"v":1,"n":null}}',
            '{"name":"a","count":1,"ok":true,"color":"red","tags":[],"meta":{"v":1,"n":null}',
            '{"name":"a\\"","count":1,"ok":true,"color":"red","tags":[],"meta":{"v":1,"n":null}}',
            '{"name":"a","count":-,"ok":true,"color":"red","tags":[],"meta":{"v":1,"n":null}}']
    cases = []
    for k, d in enumerate(docs):
        cases.append({"id": "schema_doc/%d" % k, "doc": d, "want": 1 if schema_valid(d) else 0})
    assert sum(c["want"] for c in cases) == 3
    return {"name": "sampling_schema", "function": "sampling::schema_compile, schema_feed_text, schema_can_end",
            "reference": "json.loads and the schema's rules (compact JSON, keys in order)", "generator": "tests/ml/oracle/gen_sampling.py",
            "tolerance": {"kind": "exact"}, "schema": json.dumps(SCHEMA, separators=(",", ":")),
            "generations": 5, "cases": cases}


if __name__ == "__main__":
    for obj in [gen_procs(), gen_chi2(), gen_beam(), gen_stop(), gen_schema()]:
        path = os.path.join(HERE, obj["name"] + ".json")
        with open(path, "w", newline="\n") as f:
            json.dump(obj, f, separators=(",", ":"))
            f.write("\n")
        print("wrote", path, os.path.getsize(path), "bytes")

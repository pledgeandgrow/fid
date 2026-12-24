"""Tiny GPT-2 oracle: Conv1D, learned positions, LayerNorm and GELU."""
import json
import os
import shutil
import struct

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DATA = os.path.join(ROOT, "tests", "ml", "data", "llm", "gpt2_tiny")
TOY2 = os.path.join(ROOT, "tests", "ml", "data", "llm", "toy2")
os.makedirs(DATA, exist_ok=True)
CFG = {
    "architectures": ["GPT2LMHeadModel"], "vocab_size": 31,
    "n_embd": 8, "n_inner": 16, "n_layer": 2, "n_head": 2,
    "n_positions": 32, "layer_norm_epsilon": 1e-5,
    "tie_word_embeddings": True, "activation_function": "gelu_new",
}
V, E, I, L = (CFG[k] for k in ("vocab_size", "n_embd", "n_inner", "n_layer"))
H, D = CFG["n_head"], CFG["n_embd"] // CFG["n_head"]
rng = np.random.default_rng(19241)


def rnd(*shape, scale=0.13):
    return (rng.standard_normal(shape, dtype=np.float32) * np.float32(scale)).astype(np.float32)


weights = {
    "transformer.wte.weight": rnd(V, E, scale=0.18),
    "transformer.wpe.weight": rnd(CFG["n_positions"], E, scale=0.06),
    "transformer.ln_f.weight": np.float32(1.0) + rnd(E, scale=0.07),
    "transformer.ln_f.bias": rnd(E, scale=0.025),
}
for li in range(L):
    p = f"transformer.h.{li}."
    weights[p + "ln_1.weight"] = np.float32(1.0) + rnd(E, scale=0.07)
    weights[p + "ln_1.bias"] = rnd(E, scale=0.025)
    weights[p + "attn.c_attn.weight"] = rnd(E, 3 * E)
    weights[p + "attn.c_attn.bias"] = rnd(3 * E, scale=0.025)
    weights[p + "attn.c_proj.weight"] = rnd(E, E)
    weights[p + "attn.c_proj.bias"] = rnd(E, scale=0.025)
    weights[p + "ln_2.weight"] = np.float32(1.0) + rnd(E, scale=0.07)
    weights[p + "ln_2.bias"] = rnd(E, scale=0.025)
    weights[p + "mlp.c_fc.weight"] = rnd(E, I)
    weights[p + "mlp.c_fc.bias"] = rnd(I, scale=0.025)
    weights[p + "mlp.c_proj.weight"] = rnd(I, E)
    weights[p + "mlp.c_proj.bias"] = rnd(E, scale=0.025)


def conv1d(x, w, b):
    return (x @ w + b).astype(np.float32)


def norm(x, w, b):
    mean = np.sum(x, axis=-1, keepdims=True, dtype=np.float32) / np.float32(E)
    centered = (x - mean).astype(np.float32)
    var = np.sum(centered * centered, axis=-1, keepdims=True, dtype=np.float32) / np.float32(E)
    return (centered / np.sqrt(var + np.float32(CFG["layer_norm_epsilon"]), dtype=np.float32) * w + b).astype(np.float32)


def forward(tokens):
    seq = len(tokens)
    x = (weights["transformer.wte.weight"][np.asarray(tokens, dtype=np.int64)] + weights["transformer.wpe.weight"][:seq]).astype(np.float32)
    for li in range(L):
        p = f"transformer.h.{li}."
        nx = norm(x, weights[p + "ln_1.weight"], weights[p + "ln_1.bias"])
        qkv = conv1d(nx, weights[p + "attn.c_attn.weight"], weights[p + "attn.c_attn.bias"])
        q = qkv[:, :E].reshape(seq, H, D)
        k = qkv[:, E:2 * E].reshape(seq, H, D)
        v = qkv[:, 2 * E:].reshape(seq, H, D)
        ctx = np.empty((seq, H, D), dtype=np.float32)
        for t in range(seq):
            for h in range(H):
                scores = np.sum(q[t, h][None, :] * k[:t + 1, h], axis=-1, dtype=np.float32) / np.sqrt(np.float32(D))
                probs = np.exp(scores - np.max(scores)).astype(np.float32)
                probs = (probs / np.sum(probs, dtype=np.float32)).astype(np.float32)
                ctx[t, h] = np.sum(probs[:, None] * v[:t + 1, h], axis=0, dtype=np.float32)
        x = (x + conv1d(ctx.reshape(seq, E), weights[p + "attn.c_proj.weight"], weights[p + "attn.c_proj.bias"])).astype(np.float32)
        nx = norm(x, weights[p + "ln_2.weight"], weights[p + "ln_2.bias"])
        fc = conv1d(nx, weights[p + "mlp.c_fc.weight"], weights[p + "mlp.c_fc.bias"])
        inner = np.float32(0.7978845608028654) * (fc + np.float32(0.044715) * fc * fc * fc)
        act = (np.float32(0.5) * fc * (np.float32(1.0) + np.tanh(inner))).astype(np.float32)
        x = (x + conv1d(act, weights[p + "mlp.c_proj.weight"], weights[p + "mlp.c_proj.bias"])).astype(np.float32)
    nx = norm(x, weights["transformer.ln_f.weight"], weights["transformer.ln_f.bias"])
    return (nx @ weights["transformer.wte.weight"].T).astype(np.float32)


header, blobs, offset = {}, [], 0
for name, value in weights.items():
    raw = np.ascontiguousarray(value, dtype="<f4").tobytes()
    header[name] = {"dtype": "F32", "shape": list(value.shape), "data_offsets": [offset, offset + len(raw)]}
    blobs.append(raw)
    offset += len(raw)
encoded = json.dumps(header, separators=(",", ":")).encode("utf8")
encoded += b" " * ((-len(encoded)) % 8)
with open(os.path.join(DATA, "model.safetensors"), "wb") as f:
    f.write(struct.pack("<Q", len(encoded)))
    f.write(encoded)
    for raw in blobs:
        f.write(raw)
with open(os.path.join(DATA, "config.json"), "w", encoding="utf8") as f:
    json.dump(CFG, f, indent=2, sort_keys=True)
shutil.copyfile(os.path.join(TOY2, "tokenizer.json"), os.path.join(DATA, "tokenizer.json"))

prompts = [[1, 2, 3, 4], [5, 1, 7, 2, 9], [30, 29, 28], [0, 1, 0, 1, 0, 1]]
cases = [{"id": f"gpt2/p{i}", "tokens": ts, "want": forward(ts).reshape(-1).tolist()} for i, ts in enumerate(prompts)]
obj = {
    "name": "llm_gpt2", "function": "llm::llm_forward",
    "reference": "NumPy float32 GPT-2 equations with Conv1D, absolute positions, LayerNorm and gelu_new",
    "generator": "tests/ml/oracle/gen_llm_gpt2.py",
    "tolerance": {"kind": "close", "rel": 0.0001, "abs": 0.0002},
    "model_dir": "tests/ml/data/llm/gpt2_tiny", "cases": cases,
}
with open(os.path.join(HERE, "llm_gpt2.json"), "w", encoding="utf8") as f:
    json.dump(obj, f, separators=(",", ":"))
print("wrote", len(cases), "GPT-2 cases", os.path.getsize(os.path.join(DATA, "model.safetensors")), "model bytes")

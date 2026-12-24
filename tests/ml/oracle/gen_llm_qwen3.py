"""Tiny Qwen3 numerical oracle with per-head query/key RMSNorm.

The reference uses NumPy float32 equations independently of stdlib/llm.fd.
It writes a real safetensors checkpoint and full-logit cases, so the Fides
test exercises the public llm_load dispatcher as well as prefill, KV and
batched decoding. No PyTorch or safetensors package is required.
"""
import json
import os
import shutil
import struct

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DATA = os.path.join(ROOT, "tests", "ml", "data", "llm", "qwen3_tiny")
TOY2 = os.path.join(ROOT, "tests", "ml", "data", "llm", "toy2")
os.makedirs(DATA, exist_ok=True)

CFG = {
    "architectures": ["Qwen3ForCausalLM"],
    "vocab_size": 31,
    "hidden_size": 8,
    "intermediate_size": 16,
    "num_hidden_layers": 2,
    "num_attention_heads": 2,
    "num_key_value_heads": 1,
    "head_dim": 4,
    "max_position_embeddings": 32,
    "rope_theta": 10000.0,
    "rms_norm_eps": 1e-5,
    "tie_word_embeddings": False,
    "attention_bias": False,
}
V, E, I, L = (CFG[k] for k in ("vocab_size", "hidden_size", "intermediate_size", "num_hidden_layers"))
H, KV, D = CFG["num_attention_heads"], CFG["num_key_value_heads"], CFG["head_dim"]
rng = np.random.default_rng(49173)


def rnd(*shape, scale=0.13):
    return (rng.standard_normal(shape, dtype=np.float32) * np.float32(scale)).astype(np.float32)


weights = {
    "model.embed_tokens.weight": rnd(V, E, scale=0.18),
    "model.norm.weight": np.float32(1.0) + rnd(E, scale=0.07),
    "lm_head.weight": rnd(V, E, scale=0.15),
}
for li in range(L):
    p = f"model.layers.{li}."
    weights[p + "input_layernorm.weight"] = np.float32(1.0) + rnd(E, scale=0.07)
    weights[p + "self_attn.q_proj.weight"] = rnd(H * D, E)
    weights[p + "self_attn.k_proj.weight"] = rnd(KV * D, E)
    weights[p + "self_attn.v_proj.weight"] = rnd(KV * D, E)
    weights[p + "self_attn.o_proj.weight"] = rnd(E, H * D)
    weights[p + "self_attn.q_norm.weight"] = np.float32(1.0) + rnd(D, scale=0.19)
    weights[p + "self_attn.k_norm.weight"] = np.float32(1.0) + rnd(D, scale=0.17)
    weights[p + "post_attention_layernorm.weight"] = np.float32(1.0) + rnd(E, scale=0.07)
    weights[p + "mlp.gate_proj.weight"] = rnd(I, E)
    weights[p + "mlp.up_proj.weight"] = rnd(I, E)
    weights[p + "mlp.down_proj.weight"] = rnd(E, I)


def linear(x, w):
    return (x @ w.T).astype(np.float32)


def rms(x, w):
    # Keep the reduction in float32, as the Fides scalar implementation does.
    mean = np.sum(x * x, axis=-1, keepdims=True, dtype=np.float32) / np.float32(x.shape[-1])
    return (x / np.sqrt(mean + np.float32(CFG["rms_norm_eps"]), dtype=np.float32) * w).astype(np.float32)


def rope(x):
    seq = x.shape[0]
    inv = (np.float32(1.0) / (np.float32(CFG["rope_theta"]) ** (np.arange(0, D, 2, dtype=np.float32) / np.float32(D)))).astype(np.float32)
    ang = (np.arange(seq, dtype=np.float32)[:, None] * inv[None, :]).astype(np.float32)
    cos = np.cos(ang).astype(np.float32)[:, None, :]
    sin = np.sin(ang).astype(np.float32)[:, None, :]
    x1, x2 = x[..., : D // 2], x[..., D // 2 :]
    return np.concatenate((x1 * cos - x2 * sin, x2 * cos + x1 * sin), axis=-1).astype(np.float32)


def forward(tokens):
    x = weights["model.embed_tokens.weight"][np.asarray(tokens, dtype=np.int64)].copy()
    seq = len(tokens)
    for li in range(L):
        p = f"model.layers.{li}."
        nx = rms(x, weights[p + "input_layernorm.weight"])
        q = linear(nx, weights[p + "self_attn.q_proj.weight"]).reshape(seq, H, D)
        k = linear(nx, weights[p + "self_attn.k_proj.weight"]).reshape(seq, KV, D)
        v = linear(nx, weights[p + "self_attn.v_proj.weight"]).reshape(seq, KV, D)
        # Qwen3 RMSNorm is per head, not over the concatenated projection.
        q = rms(q, weights[p + "self_attn.q_norm.weight"])
        k = rms(k, weights[p + "self_attn.k_norm.weight"])
        q, k = rope(q), rope(k)
        ctx = np.empty((seq, H, D), dtype=np.float32)
        group = H // KV
        for t in range(seq):
            for h in range(H):
                kh = h // group
                scores = np.sum(q[t, h][None, :] * k[: t + 1, kh], axis=-1, dtype=np.float32) / np.sqrt(np.float32(D))
                scores = scores - np.max(scores)
                probs = np.exp(scores).astype(np.float32)
                probs = (probs / np.sum(probs, dtype=np.float32)).astype(np.float32)
                ctx[t, h] = np.sum(probs[:, None] * v[: t + 1, kh], axis=0, dtype=np.float32)
        x = (x + linear(ctx.reshape(seq, H * D), weights[p + "self_attn.o_proj.weight"])).astype(np.float32)
        nx = rms(x, weights[p + "post_attention_layernorm.weight"])
        gate = linear(nx, weights[p + "mlp.gate_proj.weight"])
        up = linear(nx, weights[p + "mlp.up_proj.weight"])
        act = (gate / (np.float32(1.0) + np.exp(-gate)) * up).astype(np.float32)
        x = (x + linear(act, weights[p + "mlp.down_proj.weight"])).astype(np.float32)
    x = rms(x, weights["model.norm.weight"])
    return linear(x, weights["lm_head.weight"])


def save_safetensors(tensors, path):
    header = {}
    blobs = []
    offset = 0
    for name, value in tensors.items():
        a = np.ascontiguousarray(value, dtype="<f4")
        raw = a.tobytes(order="C")
        header[name] = {"dtype": "F32", "shape": list(a.shape), "data_offsets": [offset, offset + len(raw)]}
        blobs.append(raw)
        offset += len(raw)
    encoded = json.dumps(header, separators=(",", ":")).encode("utf8")
    encoded += b" " * ((-len(encoded)) % 8)
    with open(path, "wb") as f:
        f.write(struct.pack("<Q", len(encoded)))
        f.write(encoded)
        for raw in blobs:
            f.write(raw)


save_safetensors(weights, os.path.join(DATA, "model.safetensors"))
with open(os.path.join(DATA, "config.json"), "w", encoding="utf8") as f:
    json.dump(CFG, f, indent=2, sort_keys=True)
shutil.copyfile(os.path.join(TOY2, "tokenizer.json"), os.path.join(DATA, "tokenizer.json"))

prompts = [[1, 2, 3, 4], [5, 1, 7, 2, 9], [30, 29, 28], [0, 1, 0, 1, 0, 1]]
cases = []
for i, tokens in enumerate(prompts):
    cases.append({"id": f"qwen3/p{i}", "tokens": tokens, "want": forward(tokens).reshape(-1).tolist()})
obj = {
    "name": "llm_qwen3",
    "function": "llm::llm_forward",
    "reference": "NumPy float32 Qwen3 equations with independent per-head q/k RMSNorm",
    "generator": "tests/ml/oracle/gen_llm_qwen3.py",
    "tolerance": {"kind": "close", "rel": 0.0001, "abs": 0.0002},
    "model_dir": "tests/ml/data/llm/qwen3_tiny",
    "cases": cases,
}
with open(os.path.join(HERE, "llm_qwen3.json"), "w", encoding="utf8") as f:
    json.dump(obj, f, separators=(",", ":"))
print("wrote", len(cases), "Qwen3 cases", os.path.getsize(os.path.join(DATA, "model.safetensors")), "model bytes")

"""AI37 toy Llama-family decoder oracle.

Writes a two-layer f32 safetensors model under tests/ml/data/llm/toy2 and
tests/ml/oracle/llm_toy.json. The reference is a small PyTorch implementation
of the same Hugging Face Llama equations.
"""
import json, os
import torch
import torch.nn.functional as F
from safetensors.torch import save_file

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DATA = os.path.join(ROOT, "tests", "ml", "data", "llm", "toy2")
os.makedirs(DATA, exist_ok=True)

torch.manual_seed(3717)
cfg = {
    "vocab_size": 31,
    "hidden_size": 16,
    "intermediate_size": 32,
    "num_hidden_layers": 2,
    "num_attention_heads": 4,
    "num_key_value_heads": 2,
    "max_position_embeddings": 32,
    "rope_theta": 10000.0,
    "rms_norm_eps": 1e-5,
    "tie_word_embeddings": False,
    "attention_bias": True,
}
V, E, I, L, H, KV = cfg["vocab_size"], cfg["hidden_size"], cfg["intermediate_size"], cfg["num_hidden_layers"], cfg["num_attention_heads"], cfg["num_key_value_heads"]
D = E // H
KD = KV * D

def rnd(*shape, scale=0.09):
    return (torch.randn(*shape, dtype=torch.float32) * scale).contiguous()

weights = {"model.embed_tokens.weight": rnd(V, E, scale=0.15), "model.norm.weight": 1 + rnd(E, scale=0.04), "lm_head.weight": rnd(V, E, scale=0.12)}
for li in range(L):
    p = f"model.layers.{li}."
    weights[p + "input_layernorm.weight"] = 1 + rnd(E, scale=0.04)
    weights[p + "self_attn.q_proj.weight"] = rnd(H * D, E)
    weights[p + "self_attn.k_proj.weight"] = rnd(KV * D, E)
    weights[p + "self_attn.v_proj.weight"] = rnd(KV * D, E)
    weights[p + "self_attn.o_proj.weight"] = rnd(E, H * D)
    weights[p + "self_attn.q_proj.bias"] = rnd(H * D, scale=0.02)
    weights[p + "self_attn.k_proj.bias"] = rnd(KV * D, scale=0.02)
    weights[p + "self_attn.v_proj.bias"] = rnd(KV * D, scale=0.02)
    weights[p + "post_attention_layernorm.weight"] = 1 + rnd(E, scale=0.04)
    weights[p + "mlp.gate_proj.weight"] = rnd(I, E)
    weights[p + "mlp.up_proj.weight"] = rnd(I, E)
    weights[p + "mlp.down_proj.weight"] = rnd(E, I)

def rms(x, w):
    return x * torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + cfg["rms_norm_eps"]) * w

def rope(x, theta):
    # x [seq, heads, head_dim], Llama's rotate-half pairing.
    seq = x.shape[0]
    inv = 1.0 / (theta ** (torch.arange(0, D, 2, dtype=torch.float32) / D))
    ang = torch.arange(seq, dtype=torch.float32)[:, None] * inv[None, :]
    cos = ang.cos()[ :, None, :]
    sin = ang.sin()[ :, None, :]
    x1 = x[..., : D // 2]
    x2 = x[..., D // 2 :]
    return torch.cat((x1 * cos - x2 * sin, x2 * cos + x1 * sin), dim=-1)

def forward(tokens):
    x = weights["model.embed_tokens.weight"][torch.tensor(tokens)]
    seq = len(tokens)
    for li in range(L):
        p = f"model.layers.{li}."
        nx = rms(x, weights[p + "input_layernorm.weight"])
        q = F.linear(nx, weights[p + "self_attn.q_proj.weight"], weights[p + "self_attn.q_proj.bias"]).view(seq, H, D)
        k = F.linear(nx, weights[p + "self_attn.k_proj.weight"], weights[p + "self_attn.k_proj.bias"]).view(seq, KV, D)
        v = F.linear(nx, weights[p + "self_attn.v_proj.weight"], weights[p + "self_attn.v_proj.bias"]).view(seq, KV, D)
        q, k = rope(q, cfg["rope_theta"]), rope(k, cfg["rope_theta"])
        ctx = torch.empty(seq, H, D)
        group = H // KV
        for t in range(seq):
            for h in range(H):
                kh = h // group
                scores = (q[t, h][None, :] * k[: t + 1, kh]).sum(-1) / (D ** 0.5)
                probs = scores.softmax(-1)
                ctx[t, h] = (probs[:, None] * v[: t + 1, kh]).sum(0)
        x = x + F.linear(ctx.reshape(seq, H * D), weights[p + "self_attn.o_proj.weight"])
        nx = rms(x, weights[p + "post_attention_layernorm.weight"])
        gate = F.linear(nx, weights[p + "mlp.gate_proj.weight"])
        up = F.linear(nx, weights[p + "mlp.up_proj.weight"])
        x = x + F.linear(F.silu(gate) * up, weights[p + "mlp.down_proj.weight"])
    x = rms(x, weights["model.norm.weight"])
    return F.linear(x, weights["lm_head.weight"])

save_file(weights, os.path.join(DATA, "model.safetensors"))
with open(os.path.join(DATA, "config.json"), "w", encoding="utf8") as f:
    json.dump(cfg, f, indent=2, sort_keys=True)

prompts = [
    [1, 2, 3, 4],
    [5, 1, 7, 2, 9],
    [30, 29, 28],
    [0, 1, 0, 1, 0, 1],
    [11, 13, 17, 19, 23, 29],
    [3, 3, 3, 3],
    [20, 5, 24, 8, 12, 16, 4],
    [6, 7],
    [2, 4, 8, 16, 30, 15, 14, 13],
    [9, 8, 7, 6, 5, 4, 3, 2, 1],
]
cases = []
for i, tokens in enumerate(prompts):
    y = forward(tokens).detach().reshape(-1).tolist()
    cases.append({"id": f"toy/p{i}", "tokens": tokens, "want": y})
obj = {
    "name": "llm_toy",
    "function": "llm::llm_forward",
    "reference": "PyTorch 2.15.0 float32 Llama equations on the generated two-layer model",
    "generator": "tests/ml/oracle/gen_llm.py",
    "tolerance": {"kind": "close", "rel": 1e-4, "abs": 2e-4},
    "model_dir": "tests/ml/data/llm/toy2",
    "cases": cases,
}
with open(os.path.join(HERE, "llm_toy.json"), "w", encoding="utf8") as f:
    json.dump(obj, f, separators=(",", ":"))
print("wrote", len(cases), "cases", os.path.getsize(os.path.join(DATA, "model.safetensors")), "model bytes")

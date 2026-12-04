"""AI49 pinned-model zoo: nine more tiny llama-family fixtures beside toy2.

Each fixture is a directory tests/ml/data/llm/zoo/<name>/ with config.json,
model.safetensors and tokenizer.json (copied from toy2: the vocab is 31 in
every fixture so one tokenizer serves all). Weights are small random f32 —
the zoo test only loads and generates; exactness is the toy2/real oracle's
job, not this one's. The fixtures vary across the implemented feature
matrix: architecture name, attention bias, tied embeddings, rope theta,
GQA ratio, layer count.
"""
import json, os, shutil, sys

import torch
from safetensors.torch import save_file

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ZOO = os.path.join(ROOT, "tests", "ml", "data", "llm", "zoo")
TOY2 = os.path.join(ROOT, "tests", "ml", "data", "llm", "toy2")

# name -> overrides of the base config
VARIANTS = {
    "llama_tiny": {"architectures": ["LlamaForCausalLM"], "attention_bias": False},
    "llama_tied": {"architectures": ["LlamaForCausalLM"], "attention_bias": False, "tie_word_embeddings": True},
    "llama_theta1m": {"architectures": ["LlamaForCausalLM"], "attention_bias": False, "rope_theta": 1000000.0},
    "llama_mha": {"architectures": ["LlamaForCausalLM"], "attention_bias": False, "num_key_value_heads": 4},
    "llama_kv1": {"architectures": ["LlamaForCausalLM"], "attention_bias": False, "num_key_value_heads": 1},
    "llama_1layer": {"architectures": ["LlamaForCausalLM"], "attention_bias": False, "num_hidden_layers": 1},
    "llama_3layer": {"architectures": ["LlamaForCausalLM"], "attention_bias": False, "num_hidden_layers": 3},
    "mistral_tiny": {"architectures": ["MistralForCausalLM"], "attention_bias": False},
    "qwen2_tiny": {"architectures": ["Qwen2ForCausalLM"], "attention_bias": True},
}

BASE = {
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
    "attention_bias": False,
}

def rnd(*shape, scale=0.09):
    return (torch.randn(*shape, dtype=torch.float32) * scale).contiguous()

def build(name, over, seed):
    torch.manual_seed(seed)
    cfg = dict(BASE)
    cfg.update(over)
    archs = cfg.pop("architectures")
    V, E, I = cfg["vocab_size"], cfg["hidden_size"], cfg["intermediate_size"]
    L, H, KV = cfg["num_hidden_layers"], cfg["num_attention_heads"], cfg["num_key_value_heads"]
    D = E // H
    weights = {
        "model.embed_tokens.weight": rnd(V, E, scale=0.15),
        "model.norm.weight": 1 + rnd(E, scale=0.04),
    }
    if not cfg["tie_word_embeddings"]:
        weights["lm_head.weight"] = rnd(V, E, scale=0.12)
    for li in range(L):
        p = f"model.layers.{li}."
        weights[p + "input_layernorm.weight"] = 1 + rnd(E, scale=0.04)
        weights[p + "self_attn.q_proj.weight"] = rnd(H * D, E)
        weights[p + "self_attn.k_proj.weight"] = rnd(KV * D, E)
        weights[p + "self_attn.v_proj.weight"] = rnd(KV * D, E)
        weights[p + "self_attn.o_proj.weight"] = rnd(E, H * D)
        if cfg["attention_bias"]:
            weights[p + "self_attn.q_proj.bias"] = rnd(H * D, scale=0.02)
            weights[p + "self_attn.k_proj.bias"] = rnd(KV * D, scale=0.02)
            weights[p + "self_attn.v_proj.bias"] = rnd(KV * D, scale=0.02)
        weights[p + "post_attention_layernorm.weight"] = 1 + rnd(E, scale=0.04)
        weights[p + "mlp.gate_proj.weight"] = rnd(I, E)
        weights[p + "mlp.up_proj.weight"] = rnd(I, E)
        weights[p + "mlp.down_proj.weight"] = rnd(E, I)
    out = dict(cfg)
    out["architectures"] = archs
    d = os.path.join(ZOO, name)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "config.json"), "w") as f:
        json.dump(out, f, indent=2)
    save_file(weights, os.path.join(d, "model.safetensors"))
    shutil.copyfile(os.path.join(TOY2, "tokenizer.json"), os.path.join(d, "tokenizer.json"))
    print("wrote", d)

def main():
    os.makedirs(ZOO, exist_ok=True)
    for i, (name, over) in enumerate(sorted(VARIANTS.items())):
        build(name, over, 8100 + i)
    print("zoo done:", len(VARIANTS), "fixtures")

if __name__ == "__main__":
    sys.exit(main())

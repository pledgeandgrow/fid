"""AI37 real-model oracle: Qwen2.5-0.5B-Instruct logits from PyTorch.

Writes tests/ml/data/llm/qwen25_05b/oracle.safetensors and oracle.json.
The weights themselves stay in the user's Hugging Face cache; the test uses
the locally pinned snapshot path recorded in oracle.json or QWEN25_MODEL_DIR.
"""
import json, os
import torch
from safetensors.torch import save_file

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "tests", "ml", "data", "llm", "qwen25_05b")
os.makedirs(OUT, exist_ok=True)
MODEL = os.environ.get("QWEN25_MODEL_DIR", "Qwen/Qwen2.5-0.5B-Instruct")

from transformers import AutoModelForCausalLM, AutoTokenizer

prompts = [
    "The capital of France is",
    "One plus one equals",
    "Write a haiku about rain",
    "The quick brown fox",
    "In machine learning, a tensor",
    "Hello, world!",
    "2 + 3 =",
    "The meaning of life is",
    "Once upon a time",
    "Water is made of",
]

print("loading tokenizer", flush=True)
tok = AutoTokenizer.from_pretrained(MODEL)
print("loading model", flush=True)
try:
    model = AutoModelForCausalLM.from_pretrained(MODEL, dtype=torch.float32)
except TypeError:
    model = AutoModelForCausalLM.from_pretrained(MODEL, torch_dtype=torch.float32)
model.eval()

tensors = {}
cases = []
with torch.no_grad():
    for i, text in enumerate(prompts):
        ids = tok(text, return_tensors="pt", add_special_tokens=False)["input_ids"][0].to(torch.int64)
        print("forward", i, ids.numel(), text, flush=True)
        logits = model(ids.unsqueeze(0)).logits[0].detach().to(torch.float32).contiguous()
        tensors[f"tokens_p{i}"] = ids.cpu()
        tensors[f"logits_p{i}"] = logits.cpu()
        cases.append({
            "id": f"qwen/p{i}",
            "prompt": text,
            "tokens_key": f"tokens_p{i}",
            "logits_key": f"logits_p{i}",
            "len": int(ids.numel()),
        })

save_file(tensors, os.path.join(OUT, "oracle.safetensors"))
meta = {
    "name": "llm_real_qwen25_05b",
    "function": "llm::llm_forward",
    "reference": "PyTorch/transformers Qwen2.5-0.5B-Instruct, weights converted to float32",
    "generator": "tests/ml/oracle/gen_llm_real.py",
    "tolerance": {"kind": "close", "rel": 0.0, "abs": 1e-2},
    "model_id": "Qwen/Qwen2.5-0.5B-Instruct",
    "model_dir": os.environ.get("QWEN25_MODEL_DIR", ""),
    "oracle": "tests/ml/data/llm/qwen25_05b/oracle.safetensors",
    "cases": cases,
}
with open(os.path.join(OUT, "oracle.json"), "w", encoding="utf8") as f:
    json.dump(meta, f, indent=2)
print("wrote", os.path.join(OUT, "oracle.safetensors"), flush=True)

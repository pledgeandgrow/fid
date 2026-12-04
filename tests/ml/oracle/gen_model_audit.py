#!/usr/bin/env python3
"""Fixtures and oracle for stdlib/model_audit.fd (aiml-roadmap AI58,
`fid audit --model`).

Writes, from the repository root:

  tests/ml/data/model_audit/
      decoder.safetensors   a tiny llama-shaped decoder (Hugging Face names):
                            vocab 128, hidden 64, ffn 172, 2 blocks, 4 heads,
                            2 kv heads, head dim 16, an untied lm_head;
                            BF16 matmul weights, F32 norms, F16 lm_head; the
                            head counts in __metadata__
      qknorm.safetensors    a Qwen3-shaped decoder (q/k norm, tied output
                            head, no head counts in the file: the head dim
                            comes from the q_norm width); llm.fd has no q/k
                            norm and refuses Qwen3ForCausalLM, so the audit
                            must name those operations as having no kernel
      mlp.safetensors       nn.Sequential of three Linear layers (F32)
      cnn.safetensors       Conv2d, BatchNorm2d, Conv2d, BatchNorm2d, Linear:
                            F16 weights, F32 running statistics and I64
                            counters (buffers, not parameters)
      decoder.gguf          a tiny llama in GGUF (gguf.GGUFWriter): Q8_0
                            matmul weights, F16 embedding, F32 norms and head
  tests/ml/oracle/model_audit.json   per model: the totals as the reference
      computes them (safetensors.safe_open / gguf.GGUFReader for the dtypes,
      shapes and byte ranges; torch for the parameter count, with torchinfo's
      total when torchinfo is installed), the decoder configuration, and the
      output shape of every module that has one in a real torch forward at
      batch SHAPE_B and length SHAPE_T (forward hooks), and the KV-cache and
      activation bytes measured on the tensors of a real forward at the
      context MEM_T and batch MEM_B (f32), and the operations that must be
      reported without a cpu kernel.

The activation bytes are, as model_audit.fd documents them: the residual
stream and its normed copy (2 x [B, T, E]), the widest of a block's q+k+v
and gate+up outputs, one block's attention scores [B, H, T, T], and the
logits [B, T, V]; each measured here as the nbytes of that torch tensor.

Deterministic (fixed seeds). Needs torch, safetensors, numpy, gguf.

    python tests/ml/oracle/gen_model_audit.py
"""

import json
import os

import numpy as np
import torch
import torch.nn as nn
import gguf
from safetensors import safe_open
from safetensors.torch import save_file

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
DATA = "tests/ml/data/model_audit"
GEN = "tests/ml/oracle/gen_model_audit.py"

SHAPE_B, SHAPE_T = 2, 5      # the batch and length the shapes are checked at
MEM_B, MEM_T = 2, 40         # the batch and context the bytes are checked at

try:
    import torchinfo
    HAVE_TORCHINFO = True
except ImportError:
    HAVE_TORCHINFO = False


def path(name):
    return os.path.join(ROOT, DATA, name)


def rel(name):
    return DATA + "/" + name


# ─── A llama-shaped decoder in torch, with Hugging Face module names ─────

class RMSNorm(nn.Module):
    def __init__(self, n):
        super().__init__()
        self.weight = nn.Parameter(torch.ones(n))

    def forward(self, x):
        return x * torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + 1e-6) * self.weight


class Attn(nn.Module):
    def __init__(self, e, hq, hk, hd, qknorm, rec, name):
        super().__init__()
        self.hq, self.hk, self.hd = hq, hk, hd
        self.q_proj = nn.Linear(e, hq * hd, bias=False)
        self.k_proj = nn.Linear(e, hk * hd, bias=False)
        self.v_proj = nn.Linear(e, hk * hd, bias=False)
        self.o_proj = nn.Linear(hq * hd, e, bias=False)
        if qknorm:
            self.q_norm = RMSNorm(hd)
            self.k_norm = RMSNorm(hd)
        self.qknorm = qknorm
        self.rec, self.name = rec, name

    def forward(self, x):
        b, t, _ = x.shape
        q = self.q_proj(x).view(b, t, self.hq, self.hd).transpose(1, 2)
        k = self.k_proj(x).view(b, t, self.hk, self.hd).transpose(1, 2)
        v = self.v_proj(x).view(b, t, self.hk, self.hd).transpose(1, 2)
        if self.qknorm:
            q = self.q_norm(q)
            k = self.k_norm(k)
        self.rec["kv"].append(k.nbytes + v.nbytes)
        rep = self.hq // self.hk
        k = k.repeat_interleave(rep, dim=1)
        v = v.repeat_interleave(rep, dim=1)
        s = q @ k.transpose(-1, -2) / (self.hd ** 0.5)
        s = s + torch.triu(torch.full((t, t), float("-inf")), 1)
        self.rec["shapes"][self.name + ".attn_scores"] = list(s.shape)
        self.rec["scores"] = max(self.rec.get("scores", 0), s.nbytes)
        p = torch.softmax(s, -1)
        o = (p @ v).transpose(1, 2).reshape(b, t, self.hq * self.hd)
        return self.o_proj(o)


class Mlp(nn.Module):
    def __init__(self, e, ff):
        super().__init__()
        self.gate_proj = nn.Linear(e, ff, bias=False)
        self.up_proj = nn.Linear(e, ff, bias=False)
        self.down_proj = nn.Linear(ff, e, bias=False)

    def forward(self, x):
        return self.down_proj(torch.nn.functional.silu(self.gate_proj(x)) * self.up_proj(x))


class Block(nn.Module):
    def __init__(self, e, ff, hq, hk, hd, qknorm, rec, name):
        super().__init__()
        self.input_layernorm = RMSNorm(e)
        self.self_attn = Attn(e, hq, hk, hd, qknorm, rec, name)
        self.post_attention_layernorm = RMSNorm(e)
        self.mlp = Mlp(e, ff)

    def forward(self, x):
        x = x + self.self_attn(self.input_layernorm(x))
        return x + self.mlp(self.post_attention_layernorm(x))


class Inner(nn.Module):
    def __init__(self, v, e, ff, nl, hq, hk, hd, qknorm, rec):
        super().__init__()
        self.embed_tokens = nn.Embedding(v, e)
        self.layers = nn.ModuleList([Block(e, ff, hq, hk, hd, qknorm, rec, "model.layers.%d" % i) for i in range(nl)])
        self.norm = RMSNorm(e)


class Decoder(nn.Module):
    def __init__(self, v, e, ff, nl, hq, hk, hd, qknorm=False, tied=False):
        super().__init__()
        self.rec = {"shapes": {}, "kv": []}
        self.model = Inner(v, e, ff, nl, hq, hk, hd, qknorm, self.rec)
        self.tied = tied
        if not tied:
            self.lm_head = nn.Linear(e, v, bias=False)

    def forward(self, tok):
        x = self.model.embed_tokens(tok)
        for blk in self.model.layers:
            x = blk(x)
        x = self.model.norm(x)
        if self.tied:
            return x @ self.model.embed_tokens.weight.t()
        return self.lm_head(x)


def hook_shapes(model, run):
    """Output shape of every leaf module (by its state_dict prefix) in run()."""
    shapes = {}
    hooks = []
    for name, m in model.named_modules():
        if len(list(m.children())) == 0 and name:
            def h(mod, inp, out, name=name):
                shapes[name] = list(out.shape)
            hooks.append(m.register_forward_hook(h))
    out = run()
    for h in hooks:
        h.remove()
    return shapes, out


def total_params(model, sample):
    n = sum(p.numel() for p in model.parameters())
    if HAVE_TORCHINFO:
        s = torchinfo.summary(model, input_data=sample, verbose=0)
        assert s.total_params == n, (s.total_params, n)
    return n


def st_facts(file):
    """Totals from the reference reader: per-dtype tensors/elements/bytes."""
    dt_size = {"F64": 8, "F32": 4, "F16": 2, "BF16": 2, "I64": 8, "I32": 4,
               "I16": 2, "I8": 1, "U8": 1, "BOOL": 1}
    dtypes = {}
    elems_all = 0
    buffers = 0
    nbytes = 0
    count = 0
    with safe_open(file, "pt") as f:
        for k in f.keys():
            sl = f.get_slice(k)
            dt = sl.get_dtype()
            n = int(np.prod(sl.get_shape())) if sl.get_shape() else 1
            b = n * dt_size[dt]
            d = dtypes.setdefault(dt, {"dtype": dt, "tensors": 0, "elems": 0, "bytes": 0})
            d["tensors"] += 1
            d["elems"] += n
            d["bytes"] += b
            if k.endswith((".running_mean", ".running_var", ".num_batches_tracked")):
                buffers += n
            else:
                elems_all += n
            nbytes += b
            count += 1
    # the file's data region is exactly the tensors' bytes
    raw = open(file, "rb").read()
    hlen = int.from_bytes(raw[:8], "little")
    assert len(raw) - 8 - hlen == nbytes
    return {"params": elems_all, "buffer_elems": buffers, "weight_bytes": nbytes,
            "tensors": count, "dtypes": sorted(dtypes.values(), key=lambda d: d["dtype"])}


def decoder_memory(model, v, e, ff, hq, hk, hd, nl):
    """KV and activation bytes measured on a real f32 forward."""
    model.rec["kv"] = []
    model.rec["scores"] = 0
    tok = torch.zeros(MEM_B, MEM_T, dtype=torch.long)
    sh, logits = hook_shapes(model, lambda: model(tok))
    x = torch.zeros(MEM_B, MEM_T, e)
    q = torch.zeros(MEM_B, MEM_T, hq * hd)
    k = torch.zeros(MEM_B, MEM_T, hk * hd)
    g = torch.zeros(MEM_B, MEM_T, ff)
    # the shapes the hooks saw are those tensors' shapes
    assert sh["model.layers.0.self_attn.q_proj"] == list(q.shape)
    assert sh["model.layers.0.self_attn.k_proj"] == list(k.shape)
    assert sh["model.layers.0.mlp.gate_proj"] == list(g.shape)
    parts = {
        "residual": 2 * x.nbytes,
        "projections": max(q.nbytes + 2 * k.nbytes, 2 * g.nbytes),
        "scores": model.rec["scores"],
        "logits": logits.nbytes,
    }
    return {"ctx": MEM_T, "batch": MEM_B, "kv_cache_bytes": sum(model.rec["kv"]),
            "activation_bytes": sum(parts.values()), "parts": parts}


def decoder_case(cid, file, v, e, ff, nl, hq, hk, hd, qknorm, tied, dtypes_of, meta, missing, arch):
    torch.manual_seed(58)
    model = Decoder(v, e, ff, nl, hq, hk, hd, qknorm, tied).eval()
    sd = {}
    for k, t in model.state_dict().items():
        sd[k] = t.to(dtypes_of(k)).contiguous()
    save_file(sd, path(file), metadata=meta)
    tok = torch.zeros(SHAPE_B, SHAPE_T, dtype=torch.long)
    with torch.no_grad():
        n = total_params(model, tok)
        model.rec["shapes"] = {}
        shapes, _ = hook_shapes(model, lambda: model(tok))
        shapes.update(model.rec["shapes"])
        mem = decoder_memory(model, v, e, ff, hq, hk, hd, nl)
    facts = st_facts(path(file))
    # tied weights are one tensor in the file and one parameter in torch
    assert facts["params"] == n, (facts["params"], n)
    c = {"id": cid, "file": rel(file), "format": "safetensors", "family": "decoder",
         "arch": arch, "torch_params": n, "torchinfo": HAVE_TORCHINFO,
         "config": {"vocab": v, "hidden": e, "ffn": ff, "layers": nl, "heads": hq,
                    "kv_heads": hk, "head_dim": hd, "tied": tied},
         "shapes": [{"op": k, "out": s} for k, s in sorted(shapes.items())],
         "missing_cpu": missing}
    c.update(facts)
    c.update(mem)
    return c


def mlp_case():
    torch.manual_seed(59)
    model = nn.Sequential(nn.Linear(32, 64), nn.ReLU(), nn.Linear(64, 64), nn.ReLU(), nn.Linear(64, 10)).eval()
    save_file({k: t.contiguous() for k, t in model.state_dict().items()}, path("mlp.safetensors"))
    x = torch.zeros(SHAPE_B, 32)
    with torch.no_grad():
        n = total_params(model, x)
        shapes, _ = hook_shapes(model, lambda: model(x))
        xm = torch.zeros(MEM_B, 32)
        outs = []
        hs = [m.register_forward_hook(lambda mod, i, o: outs.append(o.nbytes)) for m in model if isinstance(m, nn.Linear)]
        model(xm)
        for h in hs:
            h.remove()
    facts = st_facts(path("mlp.safetensors"))
    assert facts["params"] == n
    shapes = {k: s for k, s in shapes.items() if isinstance(model[int(k)], nn.Linear)}
    c = {"id": "mlp", "file": rel("mlp.safetensors"), "format": "safetensors", "family": "mlp",
         "arch": "", "torch_params": n, "torchinfo": HAVE_TORCHINFO,
         "shapes": [{"op": k, "out": s} for k, s in sorted(shapes.items())],
         "missing_cpu": [], "ctx": 0, "batch": MEM_B, "kv_cache_bytes": -1,
         # the input and every Linear output, f32
         "activation_bytes": xm.nbytes + sum(outs)}
    c.update(facts)
    return c


def cnn_case():
    torch.manual_seed(60)
    model = nn.Sequential(
        nn.Conv2d(3, 8, 3, padding=1), nn.BatchNorm2d(8), nn.ReLU(),
        nn.Conv2d(8, 16, 3, stride=2), nn.BatchNorm2d(16), nn.ReLU(),
        nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Linear(16, 10)).eval()
    sd = {}
    for k, t in model.state_dict().items():
        if k.endswith(".weight") and t.dim() > 1:
            t = t.half()
        sd[k] = t.contiguous()
    save_file(sd, path("cnn.safetensors"))
    x = torch.zeros(SHAPE_B, 3, 12, 12)
    with torch.no_grad():
        n = total_params(model, x)
        shapes, _ = hook_shapes(model, lambda: model(x))
    facts = st_facts(path("cnn.safetensors"))
    assert facts["params"] == n
    keep = {k: s for k, s in shapes.items() if isinstance(model[int(k)], (nn.Conv2d, nn.BatchNorm2d, nn.Linear))}
    c = {"id": "cnn", "file": rel("cnn.safetensors"), "format": "safetensors", "family": "cnn",
         "arch": "", "torch_params": n, "torchinfo": HAVE_TORCHINFO,
         "shapes": [{"op": k, "out": s} for k, s in sorted(keep.items())],
         "missing_cpu": [], "ctx": 0, "batch": MEM_B, "kv_cache_bytes": -1, "activation_bytes": -1}
    c.update(facts)
    return c


def gguf_case():
    """A one-block llama in GGUF: Q8_0 matmuls, F16 embedding, F32 rest."""
    rng = np.random.default_rng(61)
    v, e, ff, hq, hk, hd = 96, 64, 128, 4, 2, 16
    Q = gguf.GGMLQuantizationType
    file = path("decoder.gguf")
    w = gguf.GGUFWriter(file, "llama")
    w.add_uint32("llama.embedding_length", e)
    w.add_uint32("llama.block_count", 1)
    w.add_uint32("llama.attention.head_count", hq)
    w.add_uint32("llama.attention.head_count_kv", hk)
    w.add_uint32("llama.feed_forward_length", ff)
    w.add_uint32("llama.context_length", 512)
    # (rows, cols) in PyTorch order; ne = (cols, rows)
    spec = [
        ("token_embd.weight", (v, e), Q.F16),
        ("blk.0.attn_norm.weight", (e,), Q.F32),
        ("blk.0.attn_q.weight", (hq * hd, e), Q.Q8_0),
        ("blk.0.attn_k.weight", (hk * hd, e), Q.Q8_0),
        ("blk.0.attn_v.weight", (hk * hd, e), Q.Q8_0),
        ("blk.0.attn_output.weight", (e, hq * hd), Q.Q8_0),
        ("blk.0.ffn_norm.weight", (e,), Q.F32),
        ("blk.0.ffn_gate.weight", (ff, e), Q.Q8_0),
        ("blk.0.ffn_up.weight", (ff, e), Q.Q8_0),
        ("blk.0.ffn_down.weight", (e, ff), Q.Q8_0),
        ("output_norm.weight", (e,), Q.F32),
        ("output.weight", (v, e), Q.F32),
    ]
    for name, shape, qt in spec:
        a = rng.standard_normal(shape).astype(np.float32)
        if qt == Q.F32:
            w.add_tensor(name, a)
        elif qt == Q.F16:
            w.add_tensor(name, a.astype(np.float16))
        else:
            qd = gguf.quants.quantize(a, qt)
            w.add_tensor(name, qd, raw_shape=qd.shape, raw_dtype=qt)
    w.write_header_to_file()
    w.write_kv_data_to_file()
    w.write_tensors_to_file()
    w.close()
    r = gguf.GGUFReader(file)
    dtypes = {}
    params = 0
    nbytes = 0
    shapes = {}
    for t in r.tensors:
        dt = t.tensor_type.name
        d = dtypes.setdefault(dt, {"dtype": dt, "tensors": 0, "elems": 0, "bytes": 0})
        d["tensors"] += 1
        d["elems"] += int(t.n_elements)
        d["bytes"] += int(t.n_bytes)
        params += int(t.n_elements)
        nbytes += int(t.n_bytes)
    for name, shape, qt in spec:
        t = [x for x in r.tensors if x.name == name][0]
        assert list(reversed([int(n) for n in t.shape])) == list(shape), (name, t.shape, shape)
    # what the dry run must give, at SHAPE_B x SHAPE_T
    b, tl = SHAPE_B, SHAPE_T
    shapes = {"token_embd": [b, tl, e], "blk.0.attn_q": [b, tl, hq * hd],
              "blk.0.attn_k": [b, tl, hk * hd], "blk.0.attn_v": [b, tl, hk * hd],
              "blk.0.attn_output": [b, tl, e], "blk.0.ffn_gate": [b, tl, ff],
              "blk.0.ffn_down": [b, tl, e], "blk.0.attn_scores": [b, hq, tl, tl],
              "output": [b, tl, v]}
    kv = 2 * 1 * MEM_B * MEM_T * hk * hd * 4
    parts = {"residual": 4 * MEM_B * MEM_T * 2 * e,
             "projections": 4 * MEM_B * MEM_T * max(hq * hd + 2 * hk * hd, 2 * ff),
             "scores": 4 * MEM_B * hq * MEM_T * MEM_T, "logits": 4 * MEM_B * MEM_T * v}
    return {"id": "gguf", "file": rel("decoder.gguf"), "format": "gguf", "family": "decoder",
            "arch": "llama", "torch_params": params, "torchinfo": False,
            "params": params, "buffer_elems": 0, "weight_bytes": nbytes, "tensors": len(r.tensors),
            "dtypes": sorted(dtypes.values(), key=lambda d: d["dtype"]),
            "config": {"vocab": v, "hidden": e, "ffn": ff, "layers": 1, "heads": hq,
                       "kv_heads": hk, "head_dim": hd, "tied": False},
            "shapes": [{"op": k, "out": s} for k, s in sorted(shapes.items())],
            "missing_cpu": [], "ctx": MEM_T, "batch": MEM_B, "kv_cache_bytes": kv,
            "activation_bytes": sum(parts.values()), "parts": parts}


def main():
    os.makedirs(path(""), exist_ok=True)
    cases = []

    def dec_dtype(k):
        if k.endswith("layernorm.weight") or k == "model.norm.weight":
            return torch.float32
        if k == "lm_head.weight":
            return torch.float16
        return torch.bfloat16

    cases.append(decoder_case(
        "decoder", "decoder.safetensors", 128, 64, 172, 2, 4, 2, 16, False, False, dec_dtype,
        {"num_attention_heads": "4", "num_key_value_heads": "2", "head_dim": "16",
         "max_position_embeddings": "256", "architecture": "LlamaForCausalLM"},
        [], "LlamaForCausalLM"))
    cases.append(decoder_case(
        "qknorm", "qknorm.safetensors", 64, 32, 64, 1, 2, 1, 16, True, True, lambda k: torch.float32,
        {"architecture": "Qwen3ForCausalLM"},
        [{"name": "model.layers.0.self_attn.q_norm", "kind": "qk_norm"},
         {"name": "model.layers.0.self_attn.k_norm", "kind": "qk_norm"},
         {"name": "architecture Qwen3ForCausalLM", "kind": "load"}],
        "Qwen3ForCausalLM"))
    cases.append(mlp_case())
    cases.append(cnn_case())
    cases.append(gguf_case())
    oracle = {
        "name": "model_audit",
        "function": "model_audit::model_audit",
        "reference": "torch %s, safetensors safe_open, gguf GGUFReader%s" % (
            torch.__version__, ", torchinfo" if HAVE_TORCHINFO else " (torchinfo not installed: torch_params is sum(p.numel()), what torchinfo's Total params counts)"),
        "generator": GEN,
        "shape_b": SHAPE_B, "shape_t": SHAPE_T,
        "cases": cases,
    }
    with open(os.path.join(HERE, "model_audit.json"), "w") as f:
        json.dump(oracle, f, indent=1)
        f.write("\n")
    print("wrote", len(cases), "cases")


if __name__ == "__main__":
    main()

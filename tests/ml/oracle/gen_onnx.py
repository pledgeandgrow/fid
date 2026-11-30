#!/usr/bin/env python3
"""Fixtures and oracle for stdlib/onnx.fd (aiml-roadmap AI28).

Writes, from the repository root:

  tests/ml/data/onnx/*.onnx   the models below
  tests/ml/oracle/onnx.json   one case per model: what onnx.load reports

Models:
  mnist-8, mnist-12, mnist-12-int8   public models of the ONNX model zoo
      (github.com/onnx/models, validated/vision/classification/mnist),
      copied in by hand and pinned here by sha256 (this script checks the
      hashes and does not download)
  mlp.onnx        torch.onnx.export (TorchScript exporter) of
                  Linear(8, 16) ReLU Linear(16, 4), a symbolic batch axis
  cnn.onnx        torch export of Conv2d BatchNorm2d ReLU MaxPool2d Flatten
                  Linear (eval mode)
  encoder.onnx    torch export of a BERT-style encoder block (d_model 16,
                  2 heads, post-norm, GELU feed-forward): MatMul, Softmax,
                  LayerNormalization, Erf, and the reshapes of attention
  attrs.onnx      onnx.helper: an attribute of every type (FLOAT, INT,
                  STRING, TENSOR, GRAPH (If branches), FLOATS, INTS,
                  STRINGS, TENSORS, GRAPHS), initializers of every common
                  data type in raw_data and in the typed fields (float_data,
                  int32_data, int64_data, double_data, uint64_data,
                  string_data), value_info, doc strings, metadata_props,
                  two opset domains
  external.onnx   the MLP with every initializer in external.onnx.data
                  (location, offset, length entries; data_location EXTERNAL)

Per model the oracle has: ir_version, producer, model_version, the opset
imports, the graph name, the inputs, outputs and value_info (name, elem
type, shape: each dim a value or a parameter), every node (name, op_type,
domain, inputs, outputs, every attribute as canonical text, below) and
every initializer (name, data_type, dims, location, external entries, the
element count and a 64-bit hash of the values as f64 bits; strings as
their bytes). Nodes of subgraphs are listed after the main graph's, with
the path of their graph.

Canonical attribute text (onnx.fd onnx_attr_text): `f:<hex of the f32
widened to f64>`, `i:<decimal>`, `s:<hex bytes>`, `t:<name>:<type>:<dims>`,
`g:<name>:<nodes>`, `fs:`, `is:`, `ss:` with comma lists, `ts:<n>`,
`gs:<n>`.

Deterministic (fixed seeds; the TorchScript exporter's output is stable for
a fixed torch version: torch 2.15.0). Needs numpy, torch and onnx.

    python tests/ml/oracle/gen_onnx.py
"""

import hashlib
import io
import json
import os
import struct
import warnings

import numpy as np
import onnx
from onnx import helper, numpy_helper, TensorProto, AttributeProto

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
DATA = "tests/ml/data/onnx"
GEN = "tests/ml/oracle/gen_onnx.py"
MASK = (1 << 64) - 1

PINNED = {
    "mnist-8.onnx": "2f06e72de813a8635c9bc0397ac447a601bdbfa7df4bebc278723b958831c9bf",
    "mnist-12.onnx": "5c688690f8bacf667d4c2074af5ad0646ca328d7ab03eccf944a65b320171bdd",
    "mnist-12-int8.onnx": "5eac0752eecf4991a5e4157cf31a186f2c61090494019e87979ac17df1dae253",
    # huggingface.co/hf-internal-testing/tiny-random-bert, onnx/model.onnx
    # (a public small BERT), downloaded Nov 29
    "bert-tiny.onnx": "083459756ab4f6e37a2ebbd0c9ab4cebbda7638d2015958dd2a7ac9047588f93",
}


def p(name):
    return os.path.join(ROOT, DATA, name)


def f64hex(x):
    return struct.pack(">d", float(x)).hex()


def f32hex(x):
    return f64hex(np.float32(x))


def hexb(b):
    return bytes(b).hex()


def hash_bits(words):
    h = 0xCBF29CE484222325
    for w in words:
        h = ((h ^ (int(w) & MASK)) * 0x100000001B3) & MASK
    return "%016x" % h


def tensor_values(t, base_dir):
    """The values as 64-bit words: floats as f64 bits, ints as int64, bools 0/1,
    strings as one word per byte."""
    if t.data_type == TensorProto.STRING:
        words = []
        for s in t.string_data:
            words.append(len(s))
            words.extend(bytes(s))
        return len(t.string_data), words
    a = numpy_helper.to_array(t, base_dir=base_dir)
    a = np.asarray(a).reshape(-1)
    if a.dtype.kind == "f" or a.dtype.name == "bfloat16":
        w = a.astype(np.float64).view(np.uint64).tolist()
    elif a.dtype.kind == "c":
        w = np.stack([a.real, a.imag], axis=-1).astype(np.float64).reshape(-1).view(np.uint64).tolist()
    elif a.dtype.kind == "b":
        w = [1 if x else 0 for x in a.tolist()]
    else:
        w = a.astype(np.int64).tolist()
    return int(a.size), w


def shape_of(vi):
    tt = vi.type.tensor_type
    dims = []
    if tt.HasField("shape"):
        for d in tt.shape.dim:
            if d.HasField("dim_value"):
                dims.append("%d" % d.dim_value)
            elif d.HasField("dim_param"):
                dims.append("?" + d.dim_param)
            else:
                dims.append("?")
    else:
        dims = None
    return {"name": vi.name, "elem_type": int(tt.elem_type), "has_shape": dims is not None,
            "dims": ",".join(dims) if dims is not None else ""}


def attr_text(a):
    t = a.type
    if t == AttributeProto.FLOAT:
        return "f:" + f32hex(a.f)
    if t == AttributeProto.INT:
        return "i:%d" % a.i
    if t == AttributeProto.STRING:
        return "s:" + hexb(a.s)
    if t == AttributeProto.TENSOR:
        return "t:%s:%d:%s" % (a.t.name, a.t.data_type, ",".join(str(d) for d in a.t.dims))
    if t == AttributeProto.GRAPH:
        return "g:%s:%d" % (a.g.name, len(a.g.node))
    if t == AttributeProto.FLOATS:
        return "fs:" + ",".join(f32hex(x) for x in a.floats)
    if t == AttributeProto.INTS:
        return "is:" + ",".join("%d" % x for x in a.ints)
    if t == AttributeProto.STRINGS:
        return "ss:" + ",".join(hexb(x) for x in a.strings)
    if t == AttributeProto.TENSORS:
        return "ts:%d" % len(a.tensors)
    if t == AttributeProto.GRAPHS:
        return "gs:%d" % len(a.graphs)
    return "type:%d" % t


def graph_nodes(g, path, out):
    for n in g.node:
        out.append({
            "graph": path, "name": n.name, "op_type": n.op_type, "domain": n.domain,
            "inputs": list(n.input), "outputs": list(n.output),
            "attrs": [{"name": a.name, "type": int(a.type), "text": attr_text(a)} for a in n.attribute],
        })
    for n in g.node:
        for a in n.attribute:
            if a.type == AttributeProto.GRAPH:
                graph_nodes(a.g, path + "/" + n.name + "." + a.name, out)
            elif a.type == AttributeProto.GRAPHS:
                for k, sg in enumerate(a.graphs):
                    graph_nodes(sg, path + "/" + n.name + "." + a.name + "[%d]" % k, out)


def case_for(name, path=None, rel=None):
    """The oracle case of a model (in tests/ml/data/onnx unless `path` is given)."""
    if path is None:
        path = p(name)
        rel = DATA + "/" + name
    raw = open(path, "rb").read()
    m = onnx.load(path, load_external_data=False)
    g = m.graph
    nodes = []
    graph_nodes(g, "", nodes)
    inits = []
    for t in g.initializer:
        ext = {e.key: e.value for e in t.external_data}
        if t.data_location == TensorProto.EXTERNAL:
            tt = onnx.TensorProto()
            tt.CopyFrom(t)
            onnx.external_data_helper.load_external_data_for_tensor(tt, os.path.dirname(path))
            count, words = tensor_values(tt, None)
        else:
            count, words = tensor_values(t, None)
        inits.append({
            "name": t.name, "data_type": int(t.data_type), "dims": [int(d) for d in t.dims],
            "external": t.data_location == TensorProto.EXTERNAL,
            "location": ext.get("location", ""), "offset": int(ext.get("offset", "0")),
            "length": int(ext.get("length", "-1")),
            "count": count, "hash": hash_bits(words),
            "first": [("%016x" % (w & MASK)) for w in words[:4]],
        })
    return {
        "id": name,
        "file": rel,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "ir_version": int(m.ir_version),
        "producer_name": m.producer_name,
        "producer_version": m.producer_version,
        "model_version": int(m.model_version),
        "doc_string": hexb(m.doc_string.encode("utf-8")),
        "opsets": [{"domain": o.domain, "version": int(o.version)} for o in m.opset_import],
        "metadata": [{"key": e.key, "value": e.value} for e in m.metadata_props],
        "graph_name": g.name,
        "inputs": [shape_of(v) for v in g.input],
        "outputs": [shape_of(v) for v in g.output],
        "value_info": [shape_of(v) for v in g.value_info],
        "node_count": len(nodes),
        "nodes": nodes,
        "initializers": inits,
    }


def export(module, args, name, **kw):
    import torch
    module.eval()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        torch.onnx.export(module, args, p(name), dynamo=False, **kw)


def encoder_class():
    import torch

    class Encoder(torch.nn.Module):
        """One self-attention block with two heads: x + W_o softmax(q k^T / sqrt(8)) v, LayerNorm,
        then a GELU feed-forward and a second LayerNorm (post-norm, as BERT)."""

        def __init__(self):
            super().__init__()
            self.q = torch.nn.Linear(16, 16)
            self.k = torch.nn.Linear(16, 16)
            self.v = torch.nn.Linear(16, 16)
            self.o = torch.nn.Linear(16, 16)
            self.ln1 = torch.nn.LayerNorm(16)
            self.ff1 = torch.nn.Linear(16, 32)
            self.ff2 = torch.nn.Linear(32, 16)
            self.ln2 = torch.nn.LayerNorm(16)

        def forward(self, x):
            b, t, d = x.shape
            q = self.q(x).reshape(b, t, 2, 8).transpose(1, 2)
            k = self.k(x).reshape(b, t, 2, 8).transpose(1, 2)
            v = self.v(x).reshape(b, t, 2, 8).transpose(1, 2)
            a = torch.softmax(q @ k.transpose(-1, -2) / 8 ** 0.5, dim=-1)
            h = (a @ v).transpose(1, 2).reshape(b, t, d)
            x = self.ln1(x + self.o(h))
            return self.ln2(x + self.ff2(torch.nn.functional.gelu(self.ff1(x))))

    return Encoder


def make_torch_models():
    Encoder = encoder_class()
    import torch
    torch.manual_seed(28)
    mlp = torch.nn.Sequential(torch.nn.Linear(8, 16), torch.nn.ReLU(), torch.nn.Linear(16, 4))
    export(mlp, (torch.randn(2, 8),), "mlp.onnx", input_names=["x"], output_names=["y"],
           dynamic_axes={"x": {0: "batch"}, "y": {0: "batch"}}, opset_version=17)
    cnn = torch.nn.Sequential(
        torch.nn.Conv2d(1, 4, 3, padding=1), torch.nn.BatchNorm2d(4), torch.nn.ReLU(),
        torch.nn.MaxPool2d(2), torch.nn.Flatten(), torch.nn.Linear(4 * 4 * 4, 3))
    with torch.no_grad():
        cnn[1].running_mean.copy_(torch.randn(4) * 0.1)
        cnn[1].running_var.copy_(torch.rand(4) + 0.5)
    export(cnn, (torch.randn(1, 1, 8, 8),), "cnn.onnx", input_names=["img"], output_names=["logits"],
           opset_version=13, do_constant_folding=False)
    enc = Encoder()
    export(enc, (torch.randn(1, 5, 16),), "encoder.onnx", input_names=["tokens"], output_names=["hidden"],
           opset_version=17)

    # a GPT-2-architecture export (the weights of a real GPT-2 are far past
    # a test fixture's size; the architecture — learned positions, pre-norm
    # blocks, causal attention, the GELU MLP, the tied head — is what the
    # parser must cover)
    class GPT2Block(torch.nn.Module):
        def __init__(self, dm, nh):
            super().__init__()
            self.nh = nh
            self.ln1 = torch.nn.LayerNorm(dm)
            self.qkv = torch.nn.Linear(dm, 3 * dm)
            self.proj = torch.nn.Linear(dm, dm)
            self.ln2 = torch.nn.LayerNorm(dm)
            self.fc = torch.nn.Linear(dm, 4 * dm)
            self.out = torch.nn.Linear(4 * dm, dm)

        def forward(self, x, mask):
            b, l, dm = x.shape
            h = self.ln1(x)
            qkv = self.qkv(h).reshape(b, l, 3, self.nh, dm // self.nh).permute(2, 0, 3, 1, 4)
            q, k, v = qkv[0], qkv[1], qkv[2]
            att = torch.matmul(q, k.transpose(-1, -2)) / (dm // self.nh) ** 0.5 + mask
            att = torch.softmax(att, dim=-1)
            h = torch.matmul(att, v).permute(0, 2, 1, 3).reshape(b, l, dm)
            x = x + self.proj(h)
            x = x + self.out(torch.nn.functional.gelu(self.fc(self.ln2(x))))
            return x

    class GPT2(torch.nn.Module):
        def __init__(self, vocab=32, dm=16, nh=2, nl=2, maxlen=12):
            super().__init__()
            self.tok = torch.nn.Embedding(vocab, dm)
            self.pos = torch.nn.Embedding(maxlen, dm)
            self.blocks = torch.nn.ModuleList([GPT2Block(dm, nh) for _ in range(nl)])
            self.lnf = torch.nn.LayerNorm(dm)

        def forward(self, idx):
            b, l = idx.shape
            pos = torch.arange(l).unsqueeze(0)
            x = self.tok(idx) + self.pos(pos)
            mask = torch.triu(torch.full((l, l), -1e9), diagonal=1)
            for blk in self.blocks:
                x = blk(x, mask)
            x = self.lnf(x)
            return torch.matmul(x, self.tok.weight.t())

    torch.manual_seed(2)
    gpt = GPT2().eval()
    export(gpt, (torch.randint(0, 32, (1, 6)),), "gpt2-tiny.onnx", input_names=["idx"], output_names=["logits"],
           opset_version=17)
    # the MLP again, its initializers in an external file
    m = onnx.load(p("mlp.onnx"))
    m.graph.name = "mlp_external"
    if os.path.exists(p("external.onnx.data")):
        os.remove(p("external.onnx.data"))
    onnx.save_model(m, p("external.onnx"), save_as_external_data=True, all_tensors_to_one_file=True,
                    location="external.onnx.data", size_threshold=0)


def make_attrs_model():
    rng = np.random.RandomState(28)
    f32 = rng.randn(2, 3).astype(np.float32)
    inits = [
        numpy_helper.from_array(f32, "w_raw"),                       # raw_data
        helper.make_tensor("w_fdata", TensorProto.FLOAT, [3], [1.5, -0.0, 3.25]),  # float_data
        helper.make_tensor("i32", TensorProto.INT32, [2], [-7, 2147483647]),
        helper.make_tensor("i64", TensorProto.INT64, [3], [-1, 0, 9223372036854775807]),
        helper.make_tensor("dbl", TensorProto.DOUBLE, [2], [1e-300, -2.5]),
        helper.make_tensor("u64", TensorProto.UINT64, [1], [18446744073709551615]),
        helper.make_tensor("i8", TensorProto.INT8, [3], [-128, 0, 127]),
        helper.make_tensor("u8", TensorProto.UINT8, [2], [0, 255]),
        helper.make_tensor("i16", TensorProto.INT16, [2], [-32768, 32767]),
        helper.make_tensor("u16", TensorProto.UINT16, [2], [0, 65535]),
        helper.make_tensor("u32", TensorProto.UINT32, [1], [4294967295]),
        helper.make_tensor("bools", TensorProto.BOOL, [3], [True, False, True]),
        helper.make_tensor("half", TensorProto.FLOAT16, [3], np.array([1.0, -2.0, 65504.0], dtype=np.float16)),
        helper.make_tensor("bf16", TensorProto.BFLOAT16, [2], [1.0, -3.0]),
        helper.make_tensor("strs", TensorProto.STRING, [2], [b"abc", b"\xc3\xa9t\xc3\xa9"]),
        numpy_helper.from_array(rng.randint(-100, 100, size=(4,)).astype(np.int64), "i64_raw"),
        numpy_helper.from_array(np.array([0.5, 0.25], dtype=np.float64), "dbl_raw"),
        numpy_helper.from_array(np.array(3.0, dtype=np.float32), "scalar"),
    ]
    then_g = helper.make_graph(
        [helper.make_node("Identity", ["w_raw"], ["then_out"], name="then_id")],
        "then_branch", [], [helper.make_tensor_value_info("then_out", TensorProto.FLOAT, [2, 3])])
    else_g = helper.make_graph(
        [helper.make_node("Neg", ["w_raw"], ["else_neg"], name="else_neg"),
         helper.make_node("Identity", ["else_neg"], ["else_out"], name="else_id")],
        "else_branch", [], [helper.make_tensor_value_info("else_out", TensorProto.FLOAT, [2, 3])])
    t_attr = helper.make_tensor("t_attr", TensorProto.FLOAT, [2], [0.1, 0.2])
    nodes = [
        helper.make_node("Greater", ["x", "scalar"], ["cond_v"], name="gt"),
        helper.make_node("ReduceMax", ["cond_v_f"], ["cond_any"], name="rmax", keepdims=0),
        helper.make_node("Cast", ["cond_v"], ["cond_v_f"], name="cast_f", to=TensorProto.FLOAT),
        helper.make_node("Cast", ["cond_any"], ["cond"], name="cast_b", to=TensorProto.BOOL),
        helper.make_node("If", ["cond"], ["branch"], name="if0", then_branch=then_g, else_branch=else_g),
        helper.make_node("Custom", ["branch"], ["y"], name="custom", domain="fides.test",
                         alpha=0.1, count=-3, label="héllo", weights=t_attr,
                         scales=[1.0, -0.5, 1e-40], axes=[0, -1, 7], names=["a", "", "é"],
                         tlist=[t_attr, helper.make_tensor("t2", TensorProto.INT64, [1], [5])],
                         glist=[then_g, else_g], doc_string="a node doc"),
    ]
    g = helper.make_graph(
        nodes, "attrs_graph",
        [helper.make_tensor_value_info("x", TensorProto.FLOAT, ["N", 3])],
        [helper.make_tensor_value_info("y", TensorProto.FLOAT, None)],
        initializer=inits,
        value_info=[helper.make_tensor_value_info("cond_v", TensorProto.BOOL, ["N", 3]),
                    helper.make_tensor_value_info("branch", TensorProto.FLOAT, [2, 3])],
        doc_string="graph doc")
    m = helper.make_model(g, producer_name="gen_onnx.py", producer_version="1",
                          opset_imports=[helper.make_opsetid("", 18), helper.make_opsetid("fides.test", 2)],
                          doc_string="model doc é")
    m.model_version = 42
    m.ir_version = 9
    helper.set_model_props(m, {"author": "fides", "license": "test"})
    onnx.save(m, p("attrs.onnx"))


def main():
    os.makedirs(os.path.join(ROOT, DATA), exist_ok=True)
    for name, h in PINNED.items():
        got = hashlib.sha256(open(p(name), "rb").read()).hexdigest()
        assert got == h, "%s: sha256 %s, pinned %s" % (name, got, h)
    make_torch_models()
    make_attrs_model()
    names = list(PINNED.keys()) + ["mlp.onnx", "cnn.onnx", "encoder.onnx", "attrs.onnx", "external.onnx", "gpt2-tiny.onnx"]
    cases = [case_for(n) for n in names]
    doc = {
        "name": "onnx",
        "function": "onnx::onnx_load",
        "reference": "onnx %s onnx.load" % onnx.__version__,
        "generator": GEN,
        "tolerance": {"kind": "exact"},
        "cases": cases,
    }
    with open(os.path.join(HERE, "onnx.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    tot = sum(os.path.getsize(p(n)) for n in os.listdir(os.path.join(ROOT, DATA)))
    print("wrote %d cases; %s holds %d bytes" % (len(cases), DATA, tot))


if __name__ == "__main__":
    main()

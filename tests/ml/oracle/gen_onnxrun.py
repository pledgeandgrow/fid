# tests/ml/oracle/gen_onnxrun.py — the oracle of tests/ml/test_onnx_run.fd
# (aiml-roadmap AI29): onnxruntime's outputs for the runnable models of
# tests/ml/data/onnx on fixed seeded inputs. attrs.onnx has a Custom op
# (unrunnable by definition) and mnist-12-int8 the quantized operators
# (AI42's domain): both are out of this oracle.
import json, struct
import numpy as np
import onnx
import onnxruntime as ort

def f(x):
    return struct.pack(">d", float(x)).hex()

def fv(v):
    return [struct.pack(">d", float(x)).hex() for x in np.asarray(v).ravel()]

DATA = "tests/ml/data/onnx"
rng = np.random.RandomState(11)
out = {"name": "onnxrun", "reference": "onnxruntime " + ort.__version__, "cases": {}}

for name in ["mlp", "cnn", "encoder", "external", "gpt2-tiny", "bert-tiny", "mnist-8", "mnist-12"]:
    path = f"{DATA}/{name}.onnx"
    m = onnx.load(path)
    sess = ort.InferenceSession(path, providers=["CPUExecutionProvider"])
    inputs = {}
    inps = {}
    for inp in sess.get_inputs():
        shape = [d if isinstance(d, int) and d > 0 else 1 for d in inp.shape]
        if inp.type in ("tensor(int64)", "tensor(int32)"):
            arr = rng.randint(0, 5, size=shape).astype(np.int64 if inp.type == "tensor(int64)" else np.int32)
        else:
            arr = rng.randn(*shape).astype(np.float32)
        inputs[inp.name] = arr
        inps[inp.name] = {"shape": shape, "data": fv(arr.astype(np.float64))}
    res = sess.run(None, inputs)
    outs = {}
    for o, val in zip(sess.get_outputs(), res):
        outs[o.name] = {"shape": list(val.shape), "data": fv(val.astype(np.float64))}
    out["cases"][name] = {"inputs": inps, "outputs": outs}

with open("tests/ml/oracle/onnxrun.json", "w") as fp:
    json.dump(out, fp)
print("written", len(out["cases"]), "cases")

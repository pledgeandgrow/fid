#!/usr/bin/env python3
"""Oracle for public ONNX models read by stdlib/onnx.fd (aiml-roadmap AI28).

    python tests/ml/oracle/gen_onnx_public.py <dir>

<dir> holds the models below, from the ONNX model zoo
(https://github.com/onnx/models/raw/main/validated/vision/...): they are not
in the tree (110 MB). The script checks each against its pinned sha256 and
writes tests/ml/oracle/onnx_public.json with gen_onnx.py's case_for (what
onnx.load reports: header, opsets, inputs, outputs, every node and attribute,
every initializer with a hash of its values). The check is test_onnx.fd
given the oracle's name and the folder (not run by check.sh):

    fid emit tests/ml/test_onnx.fd -o to.exe && ./to.exe onnx_public <dir>

(mnist-8, mnist-12 and mnist-12-int8 are in tests/ml/data/onnx and in
onnx.json.)
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_onnx  # noqa: E402

FILES = {
    "squeezenet1.0-12.onnx": "dec81a8684617770b3cf13fadc1d92565d1d453d23935fc6388b792d99c992bd",
    "super-resolution-10.onnx": "85f36ff88cc504a24af5e0602148bc56a8aa09a58eca8c0da2756f3e8186035e",
    "shufflenet-v2-12.onnx": "ea69821b4dd374ae2f33f9710dd1229ac263d0ee5b5a46ca3521f6483e1ba035",
    "mobilenetv2-12.onnx": "c0c3f76d93fa3fd6580652a45618618a220fced18babf65774ed169de0432ad5",
    "emotion-ferplus-8.onnx": "a2a2ba6a335a3b29c21acb6272f962bd3d47f84952aaffa03b60986e04efa61c",
    "resnet18-v1-7.onnx": "4e8f8653e7a2222b3904cc3fe8e304cd8b339ce1d05fd24688162f86fb6df52c",
}


def main():
    d = sys.argv[1]
    cases = []
    for name, sha in FILES.items():
        path = os.path.join(d, name)
        got = hashlib.sha256(open(path, "rb").read()).hexdigest()
        assert got == sha, "%s: sha256 %s, pinned %s" % (name, got, sha)
        c = gen_onnx.case_for(name, path, name)
        cases.append(c)
        print(name, c["node_count"], "nodes", len(c["initializers"]), "initializers")
    doc = {"name": "onnx_public", "function": "onnx::onnx_load",
           "reference": "onnx %s onnx.load" % gen_onnx.onnx.__version__,
           "generator": "tests/ml/oracle/gen_onnx_public.py", "tolerance": {"kind": "exact"}, "cases": cases}
    with open(os.path.join(HERE, "onnx_public.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()

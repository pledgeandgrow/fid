#!/usr/bin/env python3
"""NumPy oracle for gpu_engine.fd's ordered f32 CPU twins.

Softmax/RMS results use a 1e-5 absolute+relative comparison because host libm
and NumPy may round transcendental functions differently. SGD is exact binary32
arithmetic and is compared by result bits. No GPU result is generated here.
"""
from __future__ import annotations

import json
from pathlib import Path
import struct

import numpy as np

OUT = Path(__file__).with_name("gpu_engine.json")


def f32(value) -> np.float32:
    return np.float32(value)


def bits(value) -> str:
    return f"{struct.unpack('<I', struct.pack('<f', f32(value)))[0]:08x}"


def f64bits(value: float) -> str:
    return f"{struct.unpack('<Q', struct.pack('<d', float(value)))[0]:016x}"


def values(rng: np.random.Generator, n: int) -> list[np.float32]:
    return [f32(int(x) / 16.0) for x in rng.integers(-127, 128, size=n)]


def case_softmax(rng, rows: int, features: int, workgroup: int) -> dict:
    a = values(rng, rows * features)
    want: list[np.float32] = []
    for row in range(rows):
        base = row * features
        m = a[base]
        for j in range(1, features):
            m = max(m, a[base + j])
        exps = []
        total = f32(0)
        for j in range(features):
            e = f32(np.exp(f32(a[base + j] - m)))
            exps.append(e)
            total = f32(total + e)
        want.extend(f32(e / total) for e in exps)
    return {
        "id": f"softmax/{rows}x{features}", "kind": "softmax",
        "name": f"softmax_{rows}x{features}", "rows": rows,
        "features": features, "length": rows * features,
        "workgroup": workgroup, "a": [bits(x) for x in a],
        "want": [bits(x) for x in want],
    }


def case_rms(rng, rows: int, features: int, workgroup: int, epsilon: float) -> dict:
    a = values(rng, rows * features)
    weight = values(rng, features)
    eps = f32(epsilon)
    want: list[np.float32] = []
    for row in range(rows):
        base = row * features
        total = f32(0)
        for j in range(features):
            x = a[base + j]
            total = f32(total + f32(x * x))
        mean = f32(total / f32(features))
        root = f32(np.sqrt(f32(mean + eps)))
        rinv = f32(f32(1) / root)
        for j in range(features):
            want.append(f32(f32(a[base + j] * rinv) * weight[j]))
    return {
        "id": f"rms_norm/{rows}x{features}", "kind": "rms_norm",
        "name": f"rms_{rows}x{features}", "rows": rows,
        "features": features, "length": rows * features,
        "workgroup": workgroup, "epsilon": bits(eps),
        "a": [bits(x) for x in a], "b": [bits(x) for x in weight],
        "want": [bits(x) for x in want],
    }


def case_sgd(rng, length: int, workgroup: int, learning_rate: float) -> dict:
    weights = values(rng, length)
    gradients = values(rng, length)
    lr = f32(learning_rate)
    want = [f32(w - f32(lr * g)) for w, g in zip(weights, gradients)]
    return {
        "id": f"sgd/{length}", "kind": "sgd", "name": f"sgd_{length}",
        "rows": 1, "features": 1, "length": length, "workgroup": workgroup,
        "learning_rate": bits(lr), "a": [bits(x) for x in weights],
        "b": [bits(x) for x in gradients], "want": [bits(x) for x in want],
    }


def main() -> None:
    rng = np.random.default_rng(9396)
    cases = [
        case_softmax(rng, 1, 1, 1),
        case_softmax(rng, 3, 5, 2),
        case_rms(rng, 2, 4, 2, 1e-5),
        case_rms(rng, 3, 3, 4, 1e-6),
        case_sgd(rng, 1, 1, 0.03125),
        case_sgd(rng, 17, 8, 0.03125),
    ]
    document = {
        "description": "Explicit NumPy float32 operations in generated engine-kernel index order",
        "tolerance": {"kind": "close", "rel": f64bits(1e-5), "abs": f64bits(1e-5)},
        "cases": cases,
    }
    OUT.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(cases)} cases)")


if __name__ == "__main__":
    main()

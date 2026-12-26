#!/usr/bin/env python3
"""NumPy oracle for stdlib/gpu_codegen.fd's ordered f32 CPU twins.

This validates the arithmetic contract of the generated WGSL/MSL/HLSL, not GPU
execution. Every operation is explicitly rounded to float32 in source index
order; no BLAS reduction or reassociation is used. Deterministic; writes
 tests/ml/oracle/gpu_codegen.json.
"""
from __future__ import annotations

import json
from pathlib import Path
import struct

import numpy as np

OUT = Path(__file__).with_name("gpu_codegen.json")


def f32(value) -> np.float32:
    return np.float32(value)


def bits(value) -> str:
    return f"{struct.unpack('<I', struct.pack('<f', f32(value)))[0]:08x}"


def values(rng: np.random.Generator, n: int) -> list[np.float32]:
    # Exact binary32 inputs with cancellation and fractional values.
    return [f32(int(x) / 16.0) for x in rng.integers(-127, 128, size=n)]


def ordered_sum(items) -> np.float32:
    acc = f32(0)
    for item in items:
        acc = f32(acc + f32(item))
    return acc


def case_vector(rng, length: int, workgroup: int) -> dict:
    a = values(rng, length)
    b = values(rng, length)
    want = [f32(x + y) for x, y in zip(a, b)]
    return {
        "id": f"vector_add/{length}", "kind": "vector_add",
        "name": f"add_{length}", "length": length, "workgroup": workgroup,
        "a": [bits(x) for x in a], "b": [bits(x) for x in b],
        "want": [bits(x) for x in want],
    }


def case_reduction(rng, length: int, workgroup: int) -> dict:
    a = values(rng, length)
    want = ordered_sum(a)
    return {
        "id": f"reduction/{length}", "kind": "reduction",
        "name": f"reduce_{length}", "length": length, "workgroup": workgroup,
        "a": [bits(x) for x in a], "want": [bits(want)],
    }


def case_gemm(rng, m: int, n: int, k: int, workgroup: int) -> dict:
    a = values(rng, m * k)
    b = values(rng, k * n)
    want = []
    for row in range(m):
        for col in range(n):
            products = [f32(a[row * k + p] * b[p * n + col]) for p in range(k)]
            want.append(ordered_sum(products))
    return {
        "id": f"gemm/{m}x{n}x{k}", "kind": "gemm",
        "name": f"gemm_{m}x{n}x{k}", "length": m * n,
        "m": m, "n": n, "k": k, "workgroup": workgroup,
        "a": [bits(x) for x in a], "b": [bits(x) for x in b],
        "want": [bits(x) for x in want],
    }


def main() -> None:
    rng = np.random.default_rng(95095)
    cases = [
        case_vector(rng, 1, 1),
        case_vector(rng, 17, 8),
        case_reduction(rng, 19, 16),
        case_reduction(rng, 65, 32),
        case_gemm(rng, 2, 3, 4, 4),
        case_gemm(rng, 3, 2, 5, 8),
    ]
    document = {
        "description": "Explicit NumPy float32 operations in the generated kernels' index order",
        "cases": cases,
    }
    OUT.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(cases)} cases)")


if __name__ == "__main__":
    main()

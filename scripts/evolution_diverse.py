#!/usr/bin/env python3
"""EV18: deterministic per-channel diverse compilation plans (planning only)."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

FORMATS = {"fides-diverse-input-v1"}
BACKENDS = {"pe_ir", "nat"}
OPTIMIZERS = {"iropt", "none"}
ALLOCATORS = {"greedy", "linear"}


def _name(value: object, label: str) -> str:
    if not isinstance(value, str) or not value or not value.replace("_", "a").isalnum() or value[0].isdigit():
        raise ValueError(f"invalid {label}: {value!r}")
    return value


def make_plan(document: dict) -> dict:
    if not isinstance(document, dict) or document.get("format") not in FORMATS:
        raise ValueError("expected format fides-diverse-input-v1")
    functions = document.get("functions")
    if not isinstance(functions, list) or not functions:
        raise ValueError("functions must be a nonempty list")
    seen: set[str] = set()
    output = []
    for item in functions:
        if not isinstance(item, dict):
            raise ValueError("each function must be an object")
        name = _name(item.get("name"), "function name")
        if name in seen:
            raise ValueError(f"duplicate function: {name}")
        seen.add(name)
        if item.get("redundant") is not True:
            raise ValueError(f"function is not @redundant: {name}")
        backend = item.get("backend", "pe_ir")
        if backend not in BACKENDS:
            raise ValueError(f"unsupported diverse backend: {backend}")
        opt_a = item.get("optimizer_a", "iropt")
        opt_b = item.get("optimizer_b", "none")
        alloc_a = item.get("allocator_a", "greedy")
        alloc_b = item.get("allocator_b", "linear")
        for optimizer in (opt_a, opt_b):
            if optimizer not in OPTIMIZERS:
                raise ValueError(f"unknown optimizer: {optimizer}")
        for allocator in (alloc_a, alloc_b):
            if allocator not in ALLOCATORS:
                raise ValueError(f"unknown allocator: {allocator}")
        a = {"backend": backend, "optimizer": opt_a, "allocator": alloc_a}
        b = {"backend": backend, "optimizer": opt_b, "allocator": alloc_b}
        if a == b:
            raise ValueError(f"channels are not diverse for {name}")
        if opt_a == opt_b and alloc_a == alloc_b:
            raise ValueError(f"channels share every pipeline choice for {name}")
        output.append({
            "function": name,
            "channels": [{"id": "A", **a}, {"id": "B", **b}],
            "voter": {"kind": "equality", "on_mismatch": "trap", "inputs": "channel-results"},
        })
    canonical = json.dumps(output, sort_keys=True, separators=(",", ":")).encode()
    return {"format": "fides-diverse-plan-v1", "functions": output,
            "plan_sha256": hashlib.sha256(canonical).hexdigest()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        plan = make_plan(json.loads(args.input.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.error(str(exc))
    args.output.write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

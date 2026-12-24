#!/usr/bin/env python3
"""EV29: sandbox plans and C thunk glue for scalar/input-buffer externs.

The generated ABI calls wasm2c-style functions through FdSandbox. Host raw
pointers are never passed to the module: bytes/strings are allocated in linear
memory, range-checked, copied, and freed on every path. Compiling native code
to wasm and linking the generated glue are separate integration milestones.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

SCALARS = {
    "i8": "int8_t", "u8": "uint8_t", "i16": "int16_t", "u16": "uint16_t",
    "i32": "int32_t", "u32": "uint32_t", "i64": "int64_t", "u64": "uint64_t",
    "f32": "float", "f64": "double",
}
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _ident(value: object, label: str) -> str:
    if not isinstance(value, str) or not IDENT.fullmatch(value):
        raise ValueError(f"invalid {label}: {value!r}")
    return value


def generate(document: dict) -> dict:
    if not isinstance(document, dict) or document.get("format") != "fides-sandbox-externs-v1":
        raise ValueError("expected format fides-sandbox-externs-v1")
    module = _ident(document.get("module"), "sandbox module")
    rows = document.get("functions")
    if not isinstance(rows, list) or not rows:
        raise ValueError("functions must be a nonempty list")
    seen: set[str] = set()
    plans = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("extern function must be an object")
        name = _ident(row.get("name"), "extern function")
        if name in seen:
            raise ValueError(f"duplicate extern function: {name}")
        seen.add(name)
        params = row.get("params", [])
        if not isinstance(params, list):
            raise ValueError(f"params must be a list in {name}")
        result = row.get("result", "void")
        if result != "void" and result not in SCALARS:
            raise ValueError(f"unsupported sandbox result in {name}: {result}; buffers are input-only")
        param_names: set[str] = set()
        lowered = []
        marshalled = []
        for param in params:
            if not isinstance(param, dict):
                raise ValueError(f"invalid parameter in {name}")
            pname = _ident(param.get("name"), f"parameter in {name}")
            ptype = param.get("type")
            if pname in param_names:
                raise ValueError(f"duplicate parameter {pname} in {name}")
            param_names.add(pname)
            if ptype in SCALARS:
                lowered.append({"name": pname, "kind": "scalar", "type": ptype})
            elif ptype in {"buffer", "str"}:
                if param.get("direction", "in") != "in":
                    raise ValueError(f"only input buffers are implemented: {name}.{pname}")
                lowered.append({"name": pname, "kind": ptype, "abi": ["u64_offset", "u64_length"]})
                marshalled.append(pname)
            else:
                raise ValueError(f"unsupported sandbox parameter in {name}: {ptype}; raw pointers/callbacks are rejected")
        plans.append({"name": name, "symbol": f"wasm_{module}_{name}",
                      "parameters": lowered, "result": result, "marshalled": marshalled})
    return {"format": "fides-sandbox-plan-v1", "module": module, "functions": plans,
            "isolation": "linear-memory", "glue": _glue(module, plans)}


def _glue(module: str, plans: list[dict]) -> str:
    lines = [
        "/* Generated EV29 glue. Requires the reviewed sandbox_abi.h contract. */",
        '#include "sandbox_abi.h"', "#include <stdint.h>", "#include <stddef.h>", "",
    ]
    for fn in plans:
        c_params = ["FdSandbox *sandbox"]
        for param in fn["parameters"]:
            if param["kind"] == "scalar":
                c_params.append(f"{SCALARS[param['type']]} {param['name']}")
            elif param["kind"] == "buffer":
                c_params.extend([f"const uint8_t *{param['name']}", f"size_t {param['name']}_len"])
            else:
                c_params.extend([f"const char *{param['name']}", f"size_t {param['name']}_len"])
        if fn["result"] != "void":
            c_params.append(f"{SCALARS[fn['result']]} *out_result")
        lines.append(f"int fd_{module}_{fn['name']}(" + ", ".join(c_params) + ") {")
        if fn["result"] != "void":
            lines.append("    if (out_result == NULL) return FD_SANDBOX_BOUNDS;")
        allocations = []
        buffered = [p for p in fn["parameters"] if p["kind"] != "scalar"]
        for index, param in enumerate(buffered):
            offset = f"_fd_offset_{index}"
            allocations.append((offset, param["name"]))
            lines.append(f"    uint64_t {offset} = 0;")
        for index, param in enumerate(buffered):
            name = param["name"]
            offset = f"_fd_offset_{index}"
            size = f"_fd_size_{index}"
            extra = " + 1" if param["kind"] == "str" else ""
            lines.append(f"    if ({name} == NULL) goto fail;")
            if param["kind"] == "str":
                lines.append(f"    if ((uint64_t){name}_len == UINT64_MAX) goto fail;")
            lines.append(f"    uint64_t {size} = (uint64_t){name}_len{extra};")
            lines.append(f"    {offset} = fd_sandbox_alloc(sandbox, {size} == 0 ? 1 : {size});")
            lines.append(f"    if ({offset} == 0 || !fd_sandbox_range(sandbox, {offset}, {size})) goto fail;")
            lines.append(f"    if (!fd_sandbox_write(sandbox, {offset}, {name}, (uint64_t){name}_len)) goto fail;")
            if param["kind"] == "str":
                lines.append(f"    if (!fd_sandbox_write_u8(sandbox, {offset} + (uint64_t){name}_len, 0)) goto fail;")
        call_args = ["sandbox"]
        offsets = iter(allocations)
        for param in fn["parameters"]:
            if param["kind"] == "scalar":
                call_args.append(param["name"])
            else:
                offset, name = next(offsets)
                call_args.extend([offset, f"(uint64_t){name}_len"])
        call = f"{fn['symbol']}(" + ", ".join(call_args) + ")"
        if fn["result"] == "void":
            lines.append(f"    {call};")
        else:
            lines.append(f"    {SCALARS[fn['result']]} result = {call};")
            lines.append("    *out_result = result;")
        for offset, _ in reversed(allocations):
            lines.append(f"    if ({offset} != 0) fd_sandbox_free(sandbox, {offset});")
        lines.append("    return FD_SANDBOX_OK;")
        lines.append("fail:")
        for offset, _ in reversed(allocations):
            lines.append(f"    if ({offset} != 0) fd_sandbox_free(sandbox, {offset});")
        lines.extend(["    return FD_SANDBOX_BOUNDS;", "}", ""])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        result = generate(json.loads(args.input.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.error(str(exc))
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

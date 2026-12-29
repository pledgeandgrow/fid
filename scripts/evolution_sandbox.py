#!/usr/bin/env python3
"""EV29: sandbox plans and C thunk glue for sandboxed extern declarations.

The generated ABI calls wasm2c-style functions through FdSandbox. Host raw
pointers are never passed to the module: bytes/strings/struct records are
allocated in linear memory, range-checked, copied, and freed on every path,
and host callbacks are installed in the sandbox host-call table for the
duration of the call (the module receives only a table index). Struct
parameters are described in the input document and cross the boundary as
packed little-endian records. Compiling native code to wasm and linking the
generated glue are separate integration milestones; the contract header and
the compile/run gate live in tests/tooling/ev29/.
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
SCALAR_SIZES = {
    "i8": 1, "u8": 1, "i16": 2, "u16": 2, "i32": 4, "u32": 4,
    "i64": 8, "u64": 8, "f32": 4, "f64": 8,
}
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _ident(value: object, label: str) -> str:
    if not isinstance(value, str) or not IDENT.fullmatch(value):
        raise ValueError(f"invalid {label}: {value!r}")
    return value


def _scalar_fields(fields: object, label: str) -> list[dict]:
    """Validates an ordered list of scalar-only named fields."""
    if not isinstance(fields, list) or not fields:
        raise ValueError(f"{label} must be a nonempty list of scalar fields")
    names: set[str] = set()
    rows = []
    for field in fields:
        if not isinstance(field, dict):
            raise ValueError(f"invalid field in {label}")
        fname = _ident(field.get("name"), f"field name in {label}")
        ftype = field.get("type")
        if ftype not in SCALARS:
            raise ValueError(
                f"unsupported field {fname} in {label}: {ftype}; struct fields must be scalar")
        if fname in names:
            raise ValueError(f"duplicate field {fname} in {label}")
        names.add(fname)
        rows.append({"name": fname, "type": ftype})
    return rows


def _record_size(rows: list[dict]) -> int:
    return sum(SCALAR_SIZES[row["type"]] for row in rows)


def generate(document: dict) -> dict:
    if not isinstance(document, dict) or document.get("format") != "fides-sandbox-externs-v1":
        raise ValueError("expected format fides-sandbox-externs-v1")
    module = _ident(document.get("module"), "sandbox module")
    rows = document.get("functions")
    if not isinstance(rows, list) or not rows:
        raise ValueError("functions must be a nonempty list")
    structs_in = document.get("structs", [])
    if not isinstance(structs_in, list):
        raise ValueError("structs must be a list")
    registry: dict[str, list[dict]] = {}
    for entry in structs_in:
        if not isinstance(entry, dict):
            raise ValueError("struct definition must be an object")
        sname = _ident(entry.get("name"), "struct name")
        if sname in registry:
            raise ValueError(f"duplicate sandbox struct: {sname}")
        registry[sname] = _scalar_fields(entry.get("fields"), f"struct {sname}")
    seen: set[str] = set()
    plans = []
    used_structs: dict[str, list[dict]] = {}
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
            elif ptype == "struct":
                if param.get("direction", "in") != "in":
                    raise ValueError(f"only input structs are implemented: {name}.{pname}")
                skey = _resolve_struct_key(param, registry, name, pname)
                if skey not in registry and f"{name}_{pname}" == skey:
                    registry[skey] = _scalar_fields(
                        param.get("fields"), f"struct {name}.{pname}")
                used_structs.setdefault(skey, registry[skey])
                lowered.append({"name": pname, "kind": "struct", "struct": skey,
                                "abi": ["u64_offset", "u64_length"]})
            elif ptype == "callback":
                lowered.append(_lower_callback(param, name, pname))
            else:
                raise ValueError(
                    f"unsupported sandbox parameter in {name}: {ptype}; raw pointers are rejected")
        plans.append({"name": name, "symbol": f"wasm_{module}_{name}",
                      "parameters": lowered, "result": result, "marshalled": marshalled})
    struct_rows = [{"name": key, "fields": fields, "size_bytes": _record_size(fields)}
                   for key, fields in used_structs.items()]
    return {"format": "fides-sandbox-plan-v1", "module": module, "structs": struct_rows,
            "functions": plans, "isolation": "linear-memory", "glue": _glue(module, struct_rows, plans)}


def _resolve_struct_key(param: dict, registry: dict, fname: str, pname: str) -> str:
    ref = param.get("struct")
    if ref is not None:
        if not isinstance(ref, str) or ref not in registry:
            raise ValueError(f"unknown sandbox struct in {fname}.{pname}: {ref}")
        return ref
    if "fields" in param:
        skey = f"{fname}_{pname}"
        if skey in registry:
            raise ValueError(f"inline struct {skey} collides with a declared struct")
        return skey
    raise ValueError(f"struct parameter {fname}.{pname} needs \"struct\" or inline \"fields\"")


def _lower_callback(param: dict, fname: str, pname: str) -> dict:
    if param.get("direction", "in") != "in":
        raise ValueError(f"callbacks are inputs provided by the glue: {fname}.{pname}")
    cb_params = param.get("params", [])
    if not isinstance(cb_params, list):
        raise ValueError(f"callback params must be a list in {fname}.{pname}")
    if len(cb_params) > 3:
        raise ValueError(
            f"callbacks take at most three scalar parameters: {fname}.{pname} has {len(cb_params)}")
    rows = []
    names: set[str] = set()
    for field in cb_params:
        if not isinstance(field, dict):
            raise ValueError(f"invalid callback parameter in {fname}.{pname}")
        cname = _ident(field.get("name"), f"callback parameter name in {fname}.{pname}")
        ctype = field.get("type")
        if ctype not in SCALARS:
            raise ValueError(
                f"unsupported callback parameter {cname} in {fname}.{pname}: {ctype}; callback parameters must be scalar")
        if cname in names:
            raise ValueError(f"duplicate callback parameter {cname} in {fname}.{pname}")
        names.add(cname)
        rows.append({"name": cname, "type": ctype})
    cb_result = param.get("result", "void")
    if cb_result != "void" and cb_result not in SCALARS:
        raise ValueError(
            f"unsupported callback result in {fname}.{pname}: {cb_result}; buffers are input-only")
    return {"name": pname, "kind": "callback", "params": rows, "result": cb_result,
            "abi": ["u32_table_index"]}


def _callback_sig(param: dict) -> str:
    if not param["params"]:
        return "void"
    return ", ".join(f"{SCALARS[row['type']]} {row['name']}" for row in param["params"])


def _emit_callback_prefix(lines: list[str], module: str, fn: dict, param: dict) -> str:
    """Emits the callback typedef plus the host-table adapter for one
    callback parameter; returns the adapter symbol."""
    cbt = f"fd_{module}_{fn['name']}_{param['name']}_t"
    adapter = f"_fd_host_adapter_{module}_{fn['name']}_{param['name']}"
    ret = "void" if param["result"] == "void" else SCALARS[param["result"]]
    lines.append(f"typedef {ret} (*{cbt})({_callback_sig(param)});")
    lines.append(f"static int32_t {adapter}(void *user, uint64_t a, uint64_t b, uint64_t c) {{")
    lines.append(f"    {cbt} fn = ({cbt})(uintptr_t)user;")
    call_args = [f"({SCALARS[row['type']]}){channel}"
                 for channel, row in zip(("a", "b", "c"), param["params"])]
    for channel in ("a", "b", "c")[len(call_args):]:
        lines.append(f"    (void){channel};")
    if param["result"] == "void":
        lines.append(f"    fn({', '.join(call_args)});")
        lines.append("    return 0;")
    else:
        lines.append(f"    return fn({', '.join(call_args)});")
    lines.append("}")
    return adapter


def _glue(module: str, structs: list[dict], plans: list[dict]) -> str:
    lines = [
        "/* Generated EV29 glue. Requires the reviewed sandbox_abi.h contract. */",
        '#include "sandbox_abi.h"', "#include <stdint.h>", "#include <stddef.h>", "",
    ]
    for row in structs:
        rec = f"fd_{module}_rec_{row['name']}"
        fields = " ".join(f"{SCALARS[f['type']]} {f['name']};" for f in row["fields"])
        lines.append("/* packed little-endian record */")
        lines.append(f"typedef struct __attribute__((packed)) {rec} {{ {fields} }} {rec};")
        lines.append(f"_Static_assert(sizeof({rec}) == {row['size_bytes']}, "
                     f"\"sandbox struct {row['name']} must pack to its little-endian record size\");")
        lines.append("")
    for fn in plans:
        adapters = {}
        for param in fn["parameters"]:
            if param["kind"] == "callback":
                adapters[param["name"]] = _emit_callback_prefix(lines, module, fn, param)
        c_params = ["FdSandbox *sandbox"]
        for param in fn["parameters"]:
            if param["kind"] == "scalar":
                c_params.append(f"{SCALARS[param['type']]} {param['name']}")
            elif param["kind"] == "buffer":
                c_params.extend([f"const uint8_t *{param['name']}", f"size_t {param['name']}_len"])
            elif param["kind"] == "str":
                c_params.extend([f"const char *{param['name']}", f"size_t {param['name']}_len"])
            elif param["kind"] == "struct":
                c_params.append(f"fd_{module}_rec_{param['struct']} {param['name']}")
            else:
                c_params.append(f"fd_{module}_{fn['name']}_{param['name']}_t {param['name']}")
        if fn["result"] != "void":
            c_params.append(f"{SCALARS[fn['result']]} *out_result")
        lines.append(f"int fd_{module}_{fn['name']}(" + ", ".join(c_params) + ") {")
        if fn["result"] != "void":
            lines.append("    if (out_result == NULL) return FD_SANDBOX_BOUNDS;")
        copied = [p for p in fn["parameters"] if p["kind"] in {"buffer", "str", "struct"}]
        callbacks = [p for p in fn["parameters"] if p["kind"] == "callback"]
        fallible = bool(copied) or bool(callbacks)
        allocations = []
        for index, param in enumerate(copied):
            offset = f"_fd_offset_{index}"
            allocations.append((offset, param["name"]))
            lines.append(f"    uint64_t {offset} = 0;")
        for index, _ in enumerate(callbacks):
            lines.append(f"    uint32_t _fd_cb_index_{index} = FD_SANDBOX_NO_HOST_INDEX;")
        for index, param in enumerate(copied):
            name = param["name"]
            offset = f"_fd_offset_{index}"
            size = f"_fd_size_{index}"
            if param["kind"] == "struct":
                lines.append(f"    uint64_t {size} = (uint64_t)sizeof(fd_{module}_rec_{param['struct']});")
            else:
                extra = " + 1" if param["kind"] == "str" else ""
                lines.append(f"    if ({name} == NULL) goto fail;")
                if param["kind"] == "str":
                    lines.append(f"    if ((uint64_t){name}_len == UINT64_MAX) goto fail;")
                lines.append(f"    uint64_t {size} = (uint64_t){name}_len{extra};")
            lines.append(f"    {offset} = fd_sandbox_alloc(sandbox, {size} == 0 ? 1 : {size});")
            lines.append(f"    if ({offset} == 0 || !fd_sandbox_range(sandbox, {offset}, {size})) goto fail;")
            if param["kind"] == "struct":
                lines.append(f"    if (!fd_sandbox_write(sandbox, {offset}, &{name}, {size})) goto fail;")
            else:
                lines.append(f"    if (!fd_sandbox_write(sandbox, {offset}, {name}, (uint64_t){name}_len)) goto fail;")
            if param["kind"] == "str":
                lines.append(f"    if (!fd_sandbox_write_u8(sandbox, {offset} + (uint64_t){name}_len, 0)) goto fail;")
        for index, param in enumerate(callbacks):
            adapter = adapters[param["name"]]
            lines.append(f"    _fd_cb_index_{index} = fd_sandbox_install_host(sandbox, {adapter}, "
                         f"(void *)(uintptr_t){param['name']});")
            lines.append(f"    if (_fd_cb_index_{index} == FD_SANDBOX_NO_HOST_INDEX) goto fail;")
        call_args = ["sandbox"]
        offsets = iter(allocations)
        cb_indices = iter(range(len(callbacks)))
        for param in fn["parameters"]:
            if param["kind"] == "scalar":
                call_args.append(param["name"])
            elif param["kind"] == "callback":
                call_args.append(f"(uint32_t)_fd_cb_index_{next(cb_indices)}")
            elif param["kind"] == "struct":
                offset, _ = next(offsets)
                call_args.extend([offset, f"(uint64_t)sizeof(fd_{module}_rec_{param['struct']})"])
            else:
                offset, name = next(offsets)
                call_args.extend([offset, f"(uint64_t){name}_len"])
        call = f"{fn['symbol']}(" + ", ".join(call_args) + ")"
        if not fallible:
            # No allocation or table slot can fail: no fail path is emitted
            # (an unused `fail:` label would not compile under -Werror).
            if fn["result"] == "void":
                lines.append(f"    {call};")
            else:
                lines.append(f"    {SCALARS[fn['result']]} result = {call};")
                lines.append("    *out_result = result;")
            lines.append("    return FD_SANDBOX_OK;")
            lines.extend(["}", ""])
            continue
        if fn["result"] == "void":
            lines.append(f"    {call};")
        else:
            lines.append(f"    {SCALARS[fn['result']]} result = {call};")
            lines.append("    *out_result = result;")
        for offset, _ in reversed(allocations):
            lines.append(f"    if ({offset} != 0) fd_sandbox_free(sandbox, {offset});")
        for index in reversed(range(len(callbacks))):
            lines.append(f"    if (_fd_cb_index_{index} != FD_SANDBOX_NO_HOST_INDEX) "
                         f"fd_sandbox_remove_host(sandbox, _fd_cb_index_{index});")
        lines.append("    return FD_SANDBOX_OK;")
        lines.append("fail:")
        for offset, _ in reversed(allocations):
            lines.append(f"    if ({offset} != 0) fd_sandbox_free(sandbox, {offset});")
        for index in reversed(range(len(callbacks))):
            lines.append(f"    if (_fd_cb_index_{index} != FD_SANDBOX_NO_HOST_INDEX) "
                         f"fd_sandbox_remove_host(sandbox, _fd_cb_index_{index});")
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

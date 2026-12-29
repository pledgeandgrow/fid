#!/usr/bin/env python3
"""EV29 WebAssembly import policy: a sandboxed module may import only the
sandbox helpers and its linear memory.

Usage: python -I wasm_imports.py <module.wasm> [--strict]

Reads the wasm binary's import and export sections and prints one CSV row
per import, then a verdict row. Under --strict (the gate's mode) it fails
when:
  - any import comes from a module other than "env" (catches
    wasi_snapshot_preview1, wasi_unstable and friends: no syscalls),
  - any "env" import is outside the sandbox-helper allowlist (catches
    thread/process built-ins and anything the module was not granted),
  - the linear memory is exported instead of imported (the sandbox region
    must be host-owned, RLBox style).
"""
from __future__ import annotations

import sys
from pathlib import Path

SANDBOX_HELPERS = {
    "fd_sandbox_alloc", "fd_sandbox_range", "fd_sandbox_write",
    "fd_sandbox_read", "fd_sandbox_write_u8", "fd_sandbox_read_u8",
    "fd_sandbox_write_u16_le", "fd_sandbox_read_u16_le",
    "fd_sandbox_write_u32_le", "fd_sandbox_read_u32_le",
    "fd_sandbox_write_u64_le", "fd_sandbox_read_u64_le",
    "fd_sandbox_memcpy", "fd_sandbox_install_host", "fd_sandbox_remove_host",
    "fd_sandbox_call_host", "fd_sandbox_memory_size",
}
ALLOWED_MODULES = {"env"}
ALLOWED_NON_HELPER = {"memory"}
# The linker materializes the shadow stack pointer as an "env" global when a
# function needs a stack frame; it is part of the machine model, not a
# capability. Any new name here must be justified in the docs page.
ALLOWED_LINKER_GLOBALS = {"__stack_pointer", "__tls_base"}

KINDS = {0: "func", 1: "table", 2: "memory", 3: "global", 4: "tag"}


class Reader:
    def __init__(self, buf: bytes, pos: int = 0):
        self.buf = buf
        self.pos = pos

    def byte(self) -> int:
        value = self.buf[self.pos]
        self.pos += 1
        return value

    def uleb(self) -> int:
        result = 0
        shift = 0
        while True:
            b = self.byte()
            result |= (b & 0x7F) << shift
            if not b & 0x80:
                return result
            shift += 7

    def name(self) -> str:
        length = self.uleb()
        raw = self.buf[self.pos:self.pos + length]
        self.pos += length
        return raw.decode("utf-8")

    def limits(self) -> int:
        flag = self.byte()
        minimum = self.uleb()
        if flag & 0x01:
            self.uleb()
        return minimum


def parse(path: Path):
    buf = path.read_bytes()
    if buf[:8] != b"\0asm" + (1).to_bytes(4, "little"):
        raise ValueError(f"not a wasm module: {path}")
    imports = []
    exports = []
    pos = Reader(buf, 8)
    while pos.pos < len(buf):
        section = pos.byte()
        size = pos.uleb()
        end = pos.pos + size
        body = Reader(buf, pos.pos)
        if section == 2:  # import
            for _ in range(body.uleb()):
                module = body.name()
                field = body.name()
                kind = KINDS.get(body.byte(), f"kind{section}")
                if kind == "func":
                    body.uleb()  # type index
                elif kind == "table":
                    body.byte()
                    body.limits()
                elif kind == "memory":
                    body.limits()
                elif kind == "global":
                    body.byte()
                    body.byte()
                elif kind == "tag":
                    body.byte()
                    body.uleb()
                imports.append((module, field, kind))
        elif section == 7:  # export
            for _ in range(body.uleb()):
                name = body.name()
                kind = KINDS.get(body.byte(), "?")
                body.uleb()  # index
                exports.append((name, kind))
        pos.pos = end
    return imports, exports


def main(argv: list[str]) -> int:
    strict = "--strict" in argv
    paths = [a for a in argv if not a.startswith("--")]
    if len(paths) != 1:
        print("usage: python -I wasm_imports.py <module.wasm> [--strict]")
        return 2
    imports, exports = parse(Path(paths[0]))
    for module, field, kind in imports:
        print(f"ev29-wasm-import,{module},{field},{kind}")
    for name, kind in exports:
        print(f"ev29-wasm-export,{name},{kind}")
    problems = []
    for module, field, kind in imports:
        if module not in ALLOWED_MODULES:
            problems.append(f"import from disallowed module {module!r} "
                            f"({module}.{field}: syscalls/threads are forbidden)")
            continue
        if field == "memory" and kind == "memory":
            continue
        if field in SANDBOX_HELPERS:
            continue
        if kind == "global" and field in ALLOWED_LINKER_GLOBALS:
            continue
        problems.append(f"unexpected env import {module}.{field} ({kind})")
    if not any(m == "env" and f == "memory" and k == "memory"
               for m, f, k in imports):
        problems.append("linear memory is not imported: the sandbox region "
                        "must be host-owned (build with -Wl,--import-memory)")
    if any(name == "memory" for name, _ in exports):
        problems.append("linear memory is exported: host code must own the "
                        "region, the module must not hand it out")
    helpers_used = sorted({f for _, f, _ in imports if f in SANDBOX_HELPERS})
    print(f"ev29-wasm-policy,imports={len(imports)},"
          f"sandbox_helpers={len(helpers_used)},problems={len(problems)}")
    for problem in problems:
        print(f"ev29-wasm-policy-problem,{problem}")
    if problems:
        print("WASM IMPORT POLICY FAILED")
        return 1 if strict else 0
    print("WASM IMPORT POLICY OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

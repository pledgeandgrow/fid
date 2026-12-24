#!/usr/bin/env python3
"""Independent, strict parser for the small XT33 component fixtures."""
from pathlib import Path

ROOT = Path("build/roadmap-targets/xt33")


def uleb(data, at):
    value = 0
    shift = 0
    while True:
        assert at < len(data), "truncated ULEB"
        b = data[at]
        at += 1
        value |= (b & 0x7f) << shift
        if not b & 0x80:
            return value, at
        shift += 7
        assert shift < 35, "oversized ULEB"


def text(data, at):
    n, at = uleb(data, at)
    end = at + n
    assert end <= len(data), "truncated name"
    return data[at:end].decode("utf-8"), end


def sections(data):
    assert data[:8] == b"\0asm\x0d\x00\x01\x00", "not a component preamble"
    at = 8
    result = []
    while at < len(data):
        kind = data[at]
        at += 1
        size, at = uleb(data, at)
        end = at + size
        assert end <= len(data), "section outside file"
        result.append((kind, data[at:end]))
        at = end
    return result


c = (ROOT / "component.wasm").read_bytes()
ss = sections(c)
assert [k for k, _ in ss] == [7, 10]
types = ss[0][1]
count, at = uleb(types, 0)
assert count == 1 and types[at] == 0x40
at += 1
nparams, at = uleb(types, at)
assert nparams == 1
label, at = text(types, at)
assert label == "value" and types[at] == 0x73
at += 1
assert types[at:at + 2] == b"\x00\x73"
assert at + 2 == len(types)
imports = ss[1][1]
count, at = uleb(imports, 0)
assert count == 1 and imports[at] == 0
at += 1
import_name, at = text(imports, at)
assert import_name == "echo"
assert imports[at] == 1  # component function externtype
at += 1
type_index, at = uleb(imports, at)
assert type_index == 0 and at == len(imports)

embedded = (ROOT / "embedded.wasm").read_bytes()
es = sections(embedded)
assert len(es) == 1 and es[0][0] == 1
assert es[0][1] == b"\0asm\x01\x00\x00\x00"

wit = Path("stdlib/wasi_preview2_worlds.wit").read_text(encoding="utf-8")
for interface in (
    "wasi:filesystem/types@0.2.8", "wasi:filesystem/preopens@0.2.8",
    "wasi:sockets/tcp@0.2.8", "wasi:sockets/udp@0.2.8",
    "wasi:sockets/ip-name-lookup@0.2.8", "wasi:http/imports@0.2.8",
    "wasi:http/incoming-handler@0.2.8",
):
    assert interface in wit, interface
print("xt33 independent component parser ok (preamble, sections, types, import, core embedding)")
print("xt34 WIT references ok (filesystem, TCP/UDP/DNS, HTTP incoming/outgoing)")
print("SOURCE/BINARY GRAMMAR ONLY: no Canonical ABI adapter, wasip2 execution, sockets or HTTP run.")

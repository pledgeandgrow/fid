#!/usr/bin/env python3
"""Build small independent core-WASM fixtures for XT35/XT37 host tests.

These are not Fides compiler outputs. They exercise the JS ABI and the threads
opcodes with Node's WebAssembly engine without requiring a rebuilt fid.
"""
from pathlib import Path

OUT = Path("build/roadmap-targets/xt35-fixtures")
OUT.mkdir(parents=True, exist_ok=True)


def u(n):
    out = bytearray()
    while True:
        b = n & 0x7f
        n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def name(s):
    b = s.encode("utf-8")
    return u(len(b)) + b


def section(i, body):
    return bytes([i]) + u(len(body)) + body


def types(entries):
    out = bytearray(u(len(entries)))
    for params, results in entries:
        out += b"\x60" + u(len(params)) + bytes(params) + u(len(results)) + bytes(results)
    return section(1, out)


def functions(indices):
    return section(3, u(len(indices)) + b"".join(u(i) for i in indices))


def exports(entries):
    out = bytearray(u(len(entries)))
    for n, kind, index in entries:
        out += name(n) + bytes([kind]) + u(index)
    return section(7, out)


def code(bodies):
    out = bytearray(u(len(bodies)))
    for body in bodies:
        body = b"\x00" + body + b"\x0b"
        out += u(len(body)) + body
    return section(10, out)


I32, I64, F64 = 0x7f, 0x7e, 0x7c
MAGIC = b"\x00asm\x01\x00\x00\x00"

# One JS import and four defined functions. The function indices therefore
# start at one. This fixture also checks JS Number/BigInt conversions.
browser = bytearray(MAGIC)
browser += types([([I32, I32], [I32]), ([I32, F64], [F64]), ([I64], [I64]), ([I32, I32], [I32])])
imports = name("fides") + name("capture") + b"\x00" + u(0)
browser += section(2, u(1) + imports)
browser += functions([1, 2, 3, 3])
browser += section(5, b"\x01\x00\x01")
browser += exports([
    ("memory", 2, 0), ("add", 0, 1), ("big", 0, 2),
    ("put", 0, 3), ("capture", 0, 4),
])
browser += code([
    b"\x20\x00\xb7\x20\x01\xa0",       # f64.convert_i32_s; f64.add
    b"\x20\x00\x42\x01\x7c",           # i64.const 1; i64.add
    b"\x20\x00\x20\x01\x3a\x00\x00\x20\x01",  # i32.store8
    b"\x20\x00\x20\x01\x10\x00",       # imported fides.capture
])
(OUT / "browser.wasm").write_bytes(browser)

# A shared imported memory and one real i64.atomic.rmw.add per worker.
threads = bytearray(MAGIC)
threads += types([([I64], [I64])])
threads += section(2, u(1) + name("env") + name("memory") + b"\x02\x03\x01\x01")
threads += functions([0])
threads += exports([("work", 0, 0)])
threads += code([b"\x41\x00\x20\x00\xfe\x1f\x03\x00"])
(OUT / "threads.wasm").write_bytes(threads)

assert b"\xfe\x1f\x03\x00" in threads
assert b"\x02\x03\x01\x01" in threads
print(f"wrote independent fixtures in {OUT}")

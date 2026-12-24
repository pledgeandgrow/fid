#!/usr/bin/env python3
"""Independent MSF/PDB reader for the synthetic ARM64 image unit."""
from pathlib import Path
import struct

p = Path("build/xt24/arm64.pdb")
data = p.read_bytes()
assert data[:32] == b"Microsoft C/C++ MSF 7.00\r\n\x1aDS\0\0\0"
bs, fpm, nblocks, dirbytes, _, mapaddr = struct.unpack_from("<IIIIII", data, 32)
assert bs == 4096 and len(data) == nblocks * bs
ndir = (dirbytes + bs - 1) // bs
dblocks = struct.unpack_from(f"<{ndir}I", data, mapaddr * bs)
directory = b"".join(data[b * bs:(b + 1) * bs] for b in dblocks)[:dirbytes]
nstreams = struct.unpack_from("<I", directory, 0)[0]
sizes = struct.unpack_from(f"<{nstreams}I", directory, 4)
pos = 4 + 4 * nstreams
streams = []
for size in sizes:
    if size == 0xFFFFFFFF:
        streams.append(None)
        continue
    count = (size + bs - 1) // bs
    blocks = struct.unpack_from(f"<{count}I", directory, pos) if count else ()
    pos += 4 * count
    streams.append(b"".join(data[b * bs:(b + 1) * bs] for b in blocks)[:size])
assert pos == dirbytes

dbi = streams[3]
machine = struct.unpack_from("<H", dbi, 58)[0]
assert machine == 0xAA64, hex(machine)
module = streams[6]
assert module[:4] == b"\x04\0\0\0"
pos = 4
found = False
while pos + 4 <= len(module):
    length, kind = struct.unpack_from("<HH", module, pos)
    if length < 2:
        break
    if kind == 0x113C:
        language, cpu = struct.unpack_from("<IH", module, pos + 4)
        assert language == 0 and cpu == 0xF6, (language, cpu)
        found = True
        break
    pos += length + 2
assert found, "S_COMPILE3 missing"
print("xt24 independent PDB reader ok (ARM64 DBI + S_COMPILE3)")

#!/usr/bin/env python3
"""Independent XT74 ELF/DWARF reader; no debugger or Android execution."""
from pathlib import Path
import struct

b = Path('build/xt74/android-dwarf.elf').read_bytes()
U16 = lambda o: struct.unpack_from('<H', b, o)[0]
U32 = lambda o: struct.unpack_from('<I', b, o)[0]
U64 = lambda o: struct.unpack_from('<Q', b, o)[0]
assert b[:6] == b'\x7fELF\x02\x01' and U16(16) == 3 and U16(18) == 183
phoff, phentsz, phnum = U64(32), U16(54), U16(56)
ph = [struct.unpack_from('<IIQQQQQQ', b, phoff + i * phentsz) for i in range(phnum)]
loads = [p for p in ph if p[0] == 1]
interp = next(p for p in ph if p[0] == 3)
assert b[interp[2]:interp[2] + interp[5]].split(b'\0')[0] == b'/system/bin/linker64'
notes = [p for p in ph if p[0] == 4]
assert len(notes) == 1
n = notes[0]
namesz, descsz, ntype = struct.unpack_from('<III', b, n[2])
assert namesz == 8 and descsz == 4 and ntype == 1
assert b[n[2] + 12:n[2] + 20] == b'Android\0'
assert U32(n[2] + 20) == 34
assert n[2] == 0xf00 and any(p[2] <= n[2] and n[2] + n[5] <= p[2] + p[5] for p in loads)

shoff, shentsz, shnum, shstrndx = U64(40), U16(58), U16(60), U16(62)
assert shoff and shentsz == 64
sh = [struct.unpack_from('<IIQQQQIIQQ', b, shoff + i * shentsz) for i in range(shnum)]
shstr = b[sh[shstrndx][4]:sh[shstrndx][4] + sh[shstrndx][5]]
def name(s): return shstr[s[0]:].split(b'\0')[0].decode()
secs = {name(s): b[s[4]:s[4] + s[5]] for s in sh}
for want in ('.debug_info', '.debug_abbrev', '.debug_line', '.debug_frame', '.note.android.ident'):
    assert want in secs, want
assert secs['.note.android.ident'] == b[n[2]:n[2] + n[5]]

def uleb(d, p):
    v = shift = 0
    while True:
        x = d[p]; p += 1; v |= (x & 127) << shift
        if x < 128: return v, p
        shift += 7

def sleb(d, p):
    v = shift = 0
    while True:
        x = d[p]; p += 1; v |= (x & 127) << shift; shift += 7
        if x < 128:
            if x & 64: v -= 1 << shift
            return v, p

def cstr(d, p):
    e = d.index(0, p)
    return d[p:e].decode(), e + 1

# Abbreviation declarations and their forms.
ab, p, abbrevs = secs['.debug_abbrev'], 0, {}
while ab[p]:
    code, p = uleb(ab, p); tag, p = uleb(ab, p); children = ab[p]; p += 1
    attrs = []
    while True:
        at, p = uleb(ab, p); form, p = uleb(ab, p)
        if at == 0 and form == 0: break
        attrs.append((at, form))
    abbrevs[code] = (tag, children, attrs)

info = secs['.debug_info']
length, version, aboff, addrsize = struct.unpack_from('<IHIB', info, 0)
assert version == 4 and length + 4 == len(info) and aboff == 0 and addrsize == 8
p, dies = 11, []
while p < len(info):
    code, p = uleb(info, p)
    if code == 0: continue
    tag, children, attrs = abbrevs[code]
    values = {}
    for at, form in attrs:
        if form == 0x08:
            values[at], p = cstr(info, p)
        elif form == 0x01:
            values[at] = struct.unpack_from('<Q', info, p)[0]; p += 8
        elif form == 0x07:
            values[at] = struct.unpack_from('<Q', info, p)[0]; p += 8
        elif form == 0x05:
            values[at] = struct.unpack_from('<H', info, p)[0]; p += 2
        elif form in (0x17, 0x13):
            values[at] = struct.unpack_from('<I', info, p)[0]; p += 4
        elif form == 0x19:
            values[at] = True
        elif form == 0x0b:
            values[at] = info[p]; p += 1
        elif form == 0x18:
            n, p = uleb(info, p); values[at] = info[p:p+n]; p += n
        else:
            raise AssertionError(f'unhandled DWARF form {form:#x}')
    dies.append((tag, values))
subs = [v for t, v in dies if t == 0x2e]
assert [(v[0x03], v[0x11], v[0x12]) for v in subs] == [
    ('xt74_first', 0x1000, 16), ('xt74_second', 0x1010, 16)]
assert all(v.get(0x3f) is True for v in subs)
for v in subs:
    lo, hi = v[0x11], v[0x11] + v[0x12]
    assert any(p[1] & 1 and p[3] <= lo and hi <= p[3] + p[5] for p in loads)

# Decode the line-number state machine independently.
d = secs['.debug_line']
unit_len, ver = struct.unpack_from('<IH', d, 0)
assert ver == 4 and unit_len + 4 == len(d)
hdrlen = struct.unpack_from('<I', d, 6)[0]
p = 10
mininst, maxops, default_stmt, line_base, line_range, opcode_base = struct.unpack_from('<BBBbbB', d, p)
p += 6 + opcode_base - 1
while d[p]: _, p = cstr(d, p)
p += 1
files = []
while d[p]:
    fn, p = cstr(d, p); _, p = uleb(d, p); _, p = uleb(d, p); _, p = uleb(d, p)
    files.append(fn)
assert files == ['xt74_android.fd']
p = 10 + hdrlen
address = 0
line = file = 1
is_stmt = bool(default_stmt)
rows = []
while p < len(d):
    op = d[p]; p += 1
    if op == 0:
        n, p = uleb(d, p); end = p + n; sub = d[p]; p += 1
        if sub == 1:
            rows.append((address, line, True))
            address = 0
            line = file = 1
            is_stmt = bool(default_stmt)
        elif sub == 2:
            address = struct.unpack_from('<Q', d, p)[0]; p += 8
        else:
            p = end
        if sub != 1: assert p == end
    elif op < opcode_base:
        if op == 1: rows.append((address, line, False))
        elif op == 2:
            a, p = uleb(d, p); address += a * mininst
        elif op == 3:
            a, p = sleb(d, p); line += a
        elif op == 4: file, p = uleb(d, p)
        elif op == 5: _, p = uleb(d, p)
        elif op == 6: is_stmt = not is_stmt
        elif op == 7: pass
        elif op == 8: address += ((255 - opcode_base) // line_range) * mininst
        elif op == 9: address += struct.unpack_from('<H', d, p)[0]; p += 2
        elif op in (10, 11): pass
        elif op == 12: _, p = uleb(d, p)
        else: raise AssertionError(f'line opcode {op}')
    else:
        adj = op - opcode_base
        address += (adj // line_range) * mininst
        line += line_base + adj % line_range
        rows.append((address, line, False))
assert (0x1000, 10, False) in rows and (0x1004, 11, False) in rows, rows
assert (0x1010, 17, False) in rows and (0x1014, 18, False) in rows, rows
assert rows[-1][0] == 0x1020 and rows[-1][2]

# CIE and two FDEs in .debug_frame (64-bit addresses).
f = secs['debug_frame'] if 'debug_frame' in secs else secs['.debug_frame']
p, cies, fdes = 0, [], []
while p < len(f):
    ln = struct.unpack_from('<I', f, p)[0]
    if ln == 0: break
    end = p + 4 + ln; cid = struct.unpack_from('<I', f, p + 4)[0]
    if cid == 0xffffffff:
        q = p + 8; assert f[q] == 1; q += 1; aug, q = cstr(f, q); assert aug == ''
        ca, q = uleb(f, q); da, q = sleb(f, q); ra, q = uleb(f, q)
        cies.append((ca, da, ra, f[q:end]))
    else:
        assert cid == 0
        start, size = struct.unpack_from('<QQ', f, p + 8)
        fdes.append((start, size, f[p + 24:end]))
    p = end
assert len(cies) == 1 and cies[0][:3] == (4, -8, 30)
assert [(x, n) for x, n, _ in fdes] == [(0x1000, 16), (0x1010, 16)]
assert all(any(op & 0xc0 == 0x80 for op in body) for _, _, body in fdes)
print('ok Android loader and API-34 note in PT_LOAD')
print('ok DWARF 4 abbrev/info: xt74_first and xt74_second, exact executable ranges')
print('ok line rows and CIE code alignment 4, data alignment -8, RA x30; 2 FDEs')
print('xt74 independent reader passed (no adb, lldb, Android OS or device execution)')

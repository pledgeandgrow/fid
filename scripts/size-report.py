#!/usr/bin/env python3
"""size-report.py -- where the bytes of a Fides executable go (optimisation
roadmap OM1, OM4, OM5).

    python3 scripts/size-report.py [EXE] [--c FILE.c] [--src FILE.fd ...]
                                   [--fid FID] [--cc "zig cc"] [--top 50]
                                   [--json OUT.json] [--md OUT.md]

EXE is a PE (Windows: `fid emit`, `fid ccompile`), an ELF (`fid emit
--target x86_64-linux`, a Linux ccompile) or a WebAssembly module
(`fid wasm`). Read with nothing but Python: no objdump/nm needed.

The report (JSON, and Markdown with --md; Markdown on stdout when neither
is given):
  file size, format, machine; toolchain (`fid version` with --fid, the C
  compiler's version with --cc); sections (memory size and bytes in the
  file); header and padding bytes; metadata cost (relocations, unwind
  tables, symbols, debug info, build id, import tables);
  symbols: every function/object symbol with its size (ELF st_size; PE
  COFF symbols, which carry no size, measured to the next symbol of the
  section; a WebAssembly function body, named by the module's name
  section), the top N ranked, each classified (OM4) as
    user        defined in a --src file (the program's own functions)
    stdlib      defined in stdlib/*.fd (core's Vec_*, Str_*, ... included)
    runtime     defined in stdlib/pe_runtime or stdlib/linux_runtime, or a
                runtime prefix (pe_, pert_, lrt_, nat_, p_, __p_, ...)
    panic/trace panics, traces, unwinding, crash and overflow handlers
    ffi         import thunks, callbacks, dynamic loading
    crt         the C runtime / libc a C compiler linked in
    unknown     none of these
  and the runtime/generated-code split: code bytes per class;
  with --c (generated C, `fid dump-c`): the C's composition (OM5): bytes
  and lines of each part (declarations, string constants, struct
  definitions, prototypes, the compiled Fides functions, the C runtime),
  defined functions per class, functions reachable from main (live) against
  emitted, string constants, `__p_fns` trace-table entries; and, for a C
  build whose image has no symbol table (zig cc on Windows), the per
  function attribution falls back to the functions' C bytes.

Exit status 0; 2 on a file it cannot read.
"""
import argparse
import datetime
import json
import os
import re
import struct
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------- names

FN_RE = re.compile(r'^\s*(?:pub\s+)?(?:@\w+(?:\([^)]*\))?\s+)*(?:pub\s+)?(?:extern\s+"C"\s+)?fn\s+([A-Za-z_]\w*)')
IMPL_RE = re.compile(r'^impl(?:<[^>]*>)?\s+(?:[A-Za-z_][\w<>, ]*\s+for\s+)?([A-Za-z_]\w*)')


def defined_names(paths):
    """fn names of .fd files, impl methods as Type_method"""
    names = set()
    for p in paths:
        try:
            with open(p, encoding='utf-8', errors='replace') as f:
                lines = f.readlines()
        except OSError:
            continue
        cur = None
        for line in lines:
            m = IMPL_RE.match(line)
            if m:
                cur = m.group(1)
                continue
            if line.startswith('}'):
                cur = None
                continue
            m = FN_RE.match(line)
            if m:
                n = m.group(1)
                if cur and line[:1] in (' ', '\t'):
                    names.add(cur + '_' + n)
                else:
                    names.add(n)
    return names


def fd_files(d):
    out = []
    for dp, _dn, fn in os.walk(d):
        for f in fn:
            if f.endswith('.fd'):
                out.append(os.path.join(dp, f))
    return out


_SETS = {}


def name_sets(srcs):
    if 'runtime' not in _SETS:
        rt = []
        for sub in ('pe_runtime', 'linux_runtime'):
            rt += fd_files(os.path.join(ROOT, 'stdlib', sub))
        _SETS['runtime'] = defined_names(rt)
        std = [p for p in fd_files(os.path.join(ROOT, 'stdlib'))
               if os.sep + 'pe_runtime' + os.sep not in p and os.sep + 'linux_runtime' + os.sep not in p
               and '/pe_runtime/' not in p and '/linux_runtime/' not in p]
        _SETS['stdlib'] = defined_names(std)
    return defined_names(srcs), _SETS['stdlib'], _SETS['runtime']


PANIC_RE = re.compile(r'panic|trace|unwind|backtrace|__p_frames|__p_fn_|crash|overflow|abort|guard|signal|__p_limits|stack_check|oom', re.I)
FFI_RE = re.compile(r'^(__imp_|__c_fn_|pe_win_|p_dl_|pe_dl|dl_|ffi_|__ffi)|callback|_thunk$', re.I)
RUNTIME_PREFIX_RE = re.compile(r'^(pe_|pert_|pet_|ped_|lrt_|nat_|p_|__p_|__own_|__fid_|rg_|clos_|wasi_|__init_globals|main_entry|P_)')
STDLIB_PREFIX_RE = re.compile(r'^(Vec_|HashMap_|Str_|String_|Box_|Option_|Result_|vec_|hm_|map_|str_|rc_|int_to_|float_to_)')
CRT_RE = re.compile(r'^(_|\.|mainCRTStartup|WinMainCRTStartup|DllMain|atexit|mem|str|printf|fprintf|sprintf|snprintf|vsnprintf|fwrite|fputs|puts|malloc|calloc|realloc|free|exit|abort|qsort|bsearch|__stack_chk|_Unwind|__gxx|__cxa|pthread_|tls_|ucrt|__acrt|__vcrt|__security|__report|__chkstk|___chkstk|__mingw|__dyn_tls|__tlregdtor|_pei386|atoi|strto|isalpha|isdigit|tolower|toupper|time|clock|getenv|signal|raise|setjmp|longjmp|fopen|fclose|fread|fseek|ftell|fflush|sqrt|pow|exp|log|sin|cos|tan|floor|ceil|fmod|round|trunc|fabs|frexp|ldexp)')


def classify(name, user, stdlib, runtime):
    base = name
    if base.startswith('(embedded table'):
        return 'metadata'
    if base in user or base == 'main':
        return 'user'
    if PANIC_RE.search(base):
        return 'panic/trace'
    if FFI_RE.search(base):
        return 'ffi'
    if base in runtime or RUNTIME_PREFIX_RE.match(base):
        return 'runtime'
    if base in stdlib or STDLIB_PREFIX_RE.match(base):
        return 'stdlib'
    if CRT_RE.match(base):
        return 'crt'
    return 'unknown'


# Sections that are not code or program data: what the image carries to be
# loaded, unwound, debugged or linked
META_RE = re.compile(r'^(\.reloc|\.pdata|\.xdata|\.eh_frame.*|\.gcc_except_table|\.debug.*|\.zdebug.*|\.symtab|\.strtab|\.shstrtab|\.buildid|\.idata|\.edata|\.note.*|\.gnu.*|\.rela?\..*|\.dynsym|\.dynstr|\.dynamic|\.hash|\.interp|\.comment|\.tls|__p_lt|\.rsrc|name|producers|target_features|\.debug_.*|custom:.*|import|export|type|elem|global|table|start)$')

# ---------------------------------------------------------------- readers


def read_pe(b):
    pe = struct.unpack_from('<I', b, 0x3c)[0]
    if b[pe:pe + 4] != b'PE\0\0':
        raise ValueError('not a PE')
    machine, nsec, _ts, symptr, nsym, optsz, _ch = struct.unpack_from('<HHIIIHH', b, pe + 4)
    opt = pe + 24
    magic = struct.unpack_from('<H', b, opt)[0]
    image_base = struct.unpack_from('<Q', b, opt + 24)[0] if magic == 0x20b else struct.unpack_from('<I', b, opt + 28)[0]
    size_of_headers = struct.unpack_from('<I', b, opt + 60)[0]
    nd_off = opt + (108 if magic == 0x20b else 92)
    ndirs = struct.unpack_from('<I', b, nd_off)[0]
    dirs = [struct.unpack_from('<II', b, nd_off + 4 + 8 * i) for i in range(min(ndirs, 16))]
    secs = []
    st = opt + optsz
    for i in range(nsec):
        o = st + 40 * i
        raw = b[o:o + 8]
        name = raw.rstrip(b'\0').decode('latin1')
        vsize, va, rawsize, rawptr = struct.unpack_from('<IIII', b, o + 8)
        ch = struct.unpack_from('<I', b, o + 36)[0]
        kind = 'code' if ch & 0x20 else ('bss' if ch & 0x80 and rawsize == 0 else 'data')
        secs.append({'name': name, 'size': vsize, 'file_size': rawsize, 'vaddr': va, 'offset': rawptr, 'kind': kind})
    # COFF symbols (fid emit writes them; a zig/clang link usually does not)
    syms = []
    if symptr and nsym and symptr + 18 * nsym <= len(b):
        strtab = symptr + 18 * nsym
        i = 0
        while i < nsym:
            o = symptr + 18 * i
            n = b[o:o + 8]
            if n[:4] == b'\0\0\0\0':
                so = strtab + struct.unpack_from('<I', n, 4)[0]
                e = b.index(b'\0', so)
                name = b[so:e].decode('latin1')
            else:
                name = n.rstrip(b'\0').decode('latin1')
            val, secno, typ, cls, naux = struct.unpack_from('<IhHBB', b, o + 8)
            if secno > 0 and cls in (2, 3, 6) and secno <= len(secs) and not name.startswith('.'):
                s = secs[secno - 1]
                syms.append({'name': name, 'addr': s['vaddr'] + val, 'section': s['name'], 'size': 0,
                             'func': (typ >> 4) == 2 or s['kind'] == 'code'})
            i += 1 + naux
        fill_sizes(syms, {s['name']: s['vaddr'] + s['size'] for s in secs})
        split_pointer_tables(b, syms, secs, image_base)
    covered = size_of_headers + sum(s['file_size'] for s in secs)
    meta = {}
    names = ['export', 'import', 'resource', 'exception', 'certificate', 'base relocations', 'debug']
    for idx, dn in enumerate(names):
        if idx < len(dirs) and dirs[idx][1]:
            meta['dir:' + dn] = dirs[idx][1]
    return {
        'format': 'PE', 'machine': {0x8664: 'x86-64', 0xaa64: 'AArch64', 0x14c: 'i386'}.get(machine, hex(machine)),
        'image_base': image_base, 'headers': size_of_headers, 'sections': secs, 'symbols': syms,
        'trailing': max(0, len(b) - covered), 'directories': meta,
    }


def read_elf(b):
    if b[4] != 2:
        raise ValueError('only ELF64 is read')
    le = b[5] == 1
    E = '<' if le else '>'
    (e_type, e_machine, _v, _entry, phoff, shoff, _fl, ehsize, phentsize, phnum,
     shentsize, shnum, shstrndx) = struct.unpack_from(E + 'HHIQQQIHHHHHH', b, 16)
    shdrs = []
    for i in range(shnum):
        o = shoff + shentsize * i
        name, typ, flags, addr, off, size, link, info, align, entsize = struct.unpack_from(E + 'IIQQQQIIQQ', b, o)
        shdrs.append((name, typ, flags, addr, off, size, link, entsize))
    def sname(n):
        if shstrndx >= len(shdrs):
            return '?'
        so = shdrs[shstrndx][4] + n
        return b[so:b.index(b'\0', so)].decode('latin1')
    secs = []
    for (n, typ, flags, addr, off, size, link, ent) in shdrs[1:]:
        nm = sname(n)
        kind = 'code' if flags & 4 else ('bss' if typ == 8 else ('data' if flags & 2 else 'meta'))
        secs.append({'name': nm, 'size': size, 'file_size': 0 if typ == 8 else size, 'vaddr': addr, 'offset': off, 'kind': kind})
    syms = []
    for idx, (n, typ, flags, addr, off, size, link, ent) in enumerate(shdrs):
        if typ != 2:   # SHT_SYMTAB
            continue
        stro = shdrs[link][4]
        for k in range(size // (ent or 24)):
            o = off + k * (ent or 24)
            st_name, st_info, _oth, st_shndx, st_value, st_size = struct.unpack_from(E + 'IBBHQQ', b, o)
            t = st_info & 0xf
            if t not in (0, 1, 2) or st_shndx == 0 or st_shndx >= 0xff00 or st_name == 0:
                continue
            nm = b[stro + st_name:b.index(b'\0', stro + st_name)].decode('latin1')
            if not nm or nm.startswith('.L'):
                continue
            sec = secs[st_shndx - 1]['name'] if 0 < st_shndx <= len(secs) else '?'
            syms.append({'name': nm, 'addr': st_value, 'section': sec, 'size': st_size,
                         'func': t == 2 or (t == 0 and secs[st_shndx - 1]['kind'] == 'code')})
    if syms and all(s['size'] == 0 for s in syms):
        fill_sizes(syms, {s['name']: s['vaddr'] + s['size'] for s in secs})
    headers = ehsize + phentsize * phnum + shentsize * shnum
    covered = headers + sum(s['file_size'] for s in secs)
    return {
        'format': 'ELF', 'machine': {62: 'x86-64', 183: 'AArch64', 243: 'RISC-V'}.get(e_machine, str(e_machine)),
        'headers': headers, 'sections': secs, 'symbols': syms,
        'trailing': max(0, len(b) - covered), 'directories': {},
    }


def leb(b, o):
    r = s = 0
    while True:
        x = b[o]; o += 1
        r |= (x & 0x7f) << s; s += 7
        if x < 0x80:
            return r, o


def read_wasm(b):
    ids = {0: 'custom', 1: 'type', 2: 'import', 3: 'function', 4: 'table', 5: 'memory', 6: 'global',
           7: 'export', 8: 'start', 9: 'elem', 10: 'code', 11: 'data', 12: 'datacount'}
    o = 8
    secs, bodies, names, nimports = [], [], {}, 0
    while o < len(b):
        sid = b[o]; o += 1
        size, o2 = leb(b, o)
        body = o2
        nm = ids.get(sid, str(sid))
        if sid == 0:
            ln, p = leb(b, body)
            cname = b[p:p + ln].decode('latin1')
            nm = cname if cname == 'name' else 'custom:' + cname
            if cname == 'name':
                q = p + ln
                while q < body + size:
                    sub = b[q]; q += 1
                    sl, q = leb(b, q)
                    if sub == 1:
                        cnt, r = leb(b, q)
                        for _ in range(cnt):
                            idx, r = leb(b, r)
                            l2, r = leb(b, r)
                            names[idx] = b[r:r + l2].decode('utf-8', 'replace'); r += l2
                    q += sl
        elif sid == 2:
            cnt, p = leb(b, body)
            for _ in range(cnt):
                for _k in range(2):
                    l2, p = leb(b, p); p += l2
                kind = b[p]; p += 1
                if kind == 0:
                    _t, p = leb(b, p); nimports += 1
                elif kind == 1:
                    p += 1; fl, p = leb(b, p); _m, p = leb(b, p)
                    if fl & 1: _m, p = leb(b, p)
                elif kind == 2:
                    fl, p = leb(b, p); _m, p = leb(b, p)
                    if fl & 1: _m, p = leb(b, p)
                elif kind == 3:
                    p += 2
        elif sid == 10:
            cnt, p = leb(b, body)
            for i in range(cnt):
                bs, q = leb(b, p)
                bodies.append((i, q - p + bs, p))
                p = q + bs
        kind = 'code' if sid == 10 else ('data' if sid == 11 else 'meta')
        secs.append({'name': nm, 'size': size, 'file_size': o2 - o + 1 + size, 'vaddr': 0, 'offset': o - 1, 'kind': kind})
        o = body + size
    syms = [{'name': names.get(nimports + i, 'func[%d]' % (nimports + i)), 'addr': off, 'section': 'code',
             'size': sz, 'func': True} for (i, sz, off) in bodies]
    return {'format': 'WebAssembly', 'machine': 'wasm32', 'headers': 8, 'sections': secs, 'symbols': syms,
            'trailing': 0, 'directories': {}}


def fill_sizes(syms, sec_end):
    """a symbol's size: to the next symbol of its section, the last one to
    the end of the section's memory size"""
    by = {}
    for s in syms:
        by.setdefault(s['section'], []).append(s)
    for sec, lst in by.items():
        lst.sort(key=lambda s: s['addr'])
        end = sec_end.get(sec, lst[-1]['addr'])
        for i, s in enumerate(lst):
            nxt = lst[i + 1]['addr'] if i + 1 < len(lst) else end
            s['size'] = max(0, nxt - s['addr'])


def split_pointer_tables(b, syms, secs, image_base):
    """PE COFF symbols have no size, and pe_ir puts tables (addresses of
    functions and lines) in .text after the last function before them: the
    distance to the next symbol would charge the table to that function.
    A run of 4 or more 8-byte words that are all addresses inside the image
    ends the function; the rest becomes an `(embedded table after <fn>)`
    entry, classified as metadata."""
    lo = image_base
    hi = image_base + max(s['vaddr'] + s['size'] for s in secs)
    by_name = {s['name']: s for s in secs}
    extra = []
    for sy in syms:
        sec = by_name.get(sy['section'])
        if not sec or sec['kind'] != 'code' or sy['size'] < 512:
            continue
        start = sec['offset'] + (sy['addr'] - sec['vaddr'])
        end = start + min(sy['size'], max(0, sec['file_size'] - (sy['addr'] - sec['vaddr'])))
        o = (start + 7) & ~7
        run = 0
        cut = None
        while o + 8 <= end:
            v = struct.unpack_from('<Q', b, o)[0]
            if lo <= v < hi:
                run += 1
                if run == 4:
                    cut = o - 24
                    break
            else:
                run = 0
            o += 8
        if cut is not None and cut - start >= 16:
            rest = sy['size'] - (cut - start)
            sy['size'] = cut - start
            extra.append({'name': '(embedded table after %s)' % sy['name'], 'addr': sy['addr'] + sy['size'],
                          'section': sy['section'], 'size': rest, 'func': False, 'table': True})
    syms.extend(extra)


# ---------------------------------------------------------------- C


C_DEF_RE = re.compile(r'^(?!typedef|struct\b|#|//|\s)[A-Za-z_][\w\s\*]*?\b([A-Za-z_]\w*)\s*\([^;]*\)\s*\{\s*$')
C_DEF1_RE = re.compile(r'^(?!typedef|struct\b|#|//|\s)[A-Za-z_][\w\s\*]*?\b([A-Za-z_]\w*)\s*\([^;{]*\)\s*\{.*\}\s*$')
IDENT_RE = re.compile(r'[A-Za-z_]\w*')


def analyse_c(path, user, stdlib, runtime):
    with open(path, encoding='utf-8', errors='replace') as f:
        text = f.read()
    lines = text.split('\n')
    # the parts, by the generator's "// --- <part> ---" markers
    marks = [(i, m.group(1)) for i, l in enumerate(lines) for m in [re.match(r'^// --- (.*?) ---\s*$', l)] if m]
    def part_of(title):
        t = title.lower()
        if 'string constants' in t: return 'string constants'
        if 'struct definitions' in t: return 'struct definitions'
        if 'function prototypes' in t: return 'prototypes'
        if 'runtime global initialization' in t: return 'compiled Fides functions'
        if 'c entry point' in t: return 'C entry point'
        if 'extern declarations' in t or 'runtime types' in t or 'runtime function declarations' in t: return 'declarations'
        return 'C runtime'
    parts = {}
    bounds = [(0, 'preamble')]
    for i, title in marks:
        bounds.append((i, part_of(title)))
    bounds.append((len(lines), None))
    line_part = [None] * len(lines)
    for k in range(len(bounds) - 1):
        s, nm = bounds[k]
        e = bounds[k + 1][0]
        p = parts.setdefault(nm, {'lines': 0, 'bytes': 0})
        p['lines'] += e - s
        p['bytes'] += sum(len(l) + 1 for l in lines[s:e])
        for j in range(s, e):
            line_part[j] = nm
    # function definitions (a line `... name(...) {`, to the next `}` in column 0)
    funcs = {}
    in_body = set()
    i = 0
    while i < len(lines):
        m = C_DEF_RE.match(lines[i])
        if m and not lines[i].startswith(('if', 'for', 'while', 'switch', 'else', 'return')):
            name = m.group(1)
            j = i + 1
            while j < len(lines) and not lines[j].startswith('}'):
                j += 1
            body = '\n'.join(lines[i:j + 1])
            funcs[name] = {'name': name, 'bytes': len(body) + 1, 'lines': j - i + 1, 'part': line_part[i], 'body': body}
            in_body.update(range(i, j + 1))
            i = j + 1
            continue
        m = C_DEF1_RE.match(lines[i])
        if m and not lines[i].startswith(('if', 'for', 'while', 'switch', 'else', 'return')):
            # a whole function on one line: `... name(...) { ... }`
            name = m.group(1)
            funcs[name] = {'name': name, 'bytes': len(lines[i]) + 1, 'lines': 1, 'part': line_part[i], 'body': lines[i]}
            in_body.add(i)
        i += 1
    # comments name functions too: not data
    in_comment = False
    for k, l in enumerate(lines):
        st = l.lstrip()
        if in_comment or st.startswith(('/*', '//', '* ', '*/')) or st == '*':
            in_body.add(k)
        if '/*' in l and '*/' not in l[l.index('/*'):]:
            in_comment = True
        elif in_comment and '*/' in l:
            in_comment = False
    # reachable from main (and what the C entry and the trace table name):
    # an identifier of another defined function in a body is an edge
    names = set(funcs)
    edges = {n: set(x for x in IDENT_RE.findall(f['body']) if x in names and x != n) for n, f in funcs.items()}
    roots = [n for n in ('main', 'main_entry', '__init_globals') if n in funcs]
    # functions named by data outside any function (vtables of `dyn`,
    # closure and callback tables), but not by prototypes nor by the
    # __p_fns trace table (counted apart below): kept, so roots too
    table_lines = set()
    for k, l in enumerate(lines):
        if l.startswith('const __p_fn_entry __p_fns[]'):
            e = k
            while e < len(lines) and not lines[e].startswith('};'):
                e += 1
            table_lines.update(range(k, e + 1))
    proto = re.compile(r'^[A-Za-z_][\w\s\*]*\b\w+\s*\(.*\)\s*;\s*$')
    data_refs = set()
    for k, l in enumerate(lines):
        if k in in_body or k in table_lines or proto.match(l) or l.startswith('#'):
            continue
        for x in IDENT_RE.findall(l):
            if x in names:
                data_refs.add(x)
    roots += sorted(data_refs)
    entry = [n for n, f in funcs.items() if f['part'] == 'C entry point']
    seen = set()
    stack = roots + entry
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        stack.extend(edges.get(n, ()))
    # also: a runtime function named only by another runtime table entry is
    # not counted live (that is what linker GC would drop)
    classes = {}
    for n, f in funcs.items():
        c = classify(n, user, stdlib, runtime) if f['part'] != 'C runtime' else (
            'panic/trace' if PANIC_RE.search(n) else 'runtime')
        f['class'] = c
        f['live'] = n in seen
        k = classes.setdefault(c, {'functions': 0, 'live': 0, 'bytes': 0, 'live_bytes': 0})
        k['functions'] += 1
        k['bytes'] += f['bytes']
        if f['live']:
            k['live'] += 1
            k['live_bytes'] += f['bytes']
    fides_fns = [f for f in funcs.values() if f['part'] == 'compiled Fides functions']
    strings = re.findall(r'^static const struct \{ int64_t m; int64_t l; char s\[(\d+)\]; \} _str\d+_h', text, re.M)
    m = re.search(r'__p_fn_count = (\d+);', text)
    prototypes = sum(1 for l in lines[:] if re.match(r'^[A-Za-z_][\w\s\*]*\b\w+\s*\([^)]*\)\s*;\s*$', l))
    tm = re.search(r'__p_fns\[\] = \{(.*?)\n\};', text, re.S)
    in_table = set(re.findall(r'\(const void\*\)(\w+)', tm.group(1))) if tm else set()
    kept_only = [n for n in in_table if n in funcs and n not in seen]
    top = sorted(funcs.values(), key=lambda f: -f['bytes'])
    return {
        'trace_table_keeps': len(kept_only),
        'trace_table_keeps_bytes': sum(funcs[n]['bytes'] for n in kept_only),
        'file': path, 'bytes': len(text.encode('utf-8')), 'lines': len(lines),
        'parts': parts,
        'functions_defined': len(funcs),
        'functions_live': len(seen),
        'fides_functions_emitted': len(fides_fns),
        'fides_functions_live': sum(1 for f in fides_fns if f['live']),
        'runtime_functions': sum(1 for f in funcs.values() if f['part'] == 'C runtime'),
        'runtime_functions_live': sum(1 for f in funcs.values() if f['part'] == 'C runtime' and f['live']),
        'prototypes': prototypes,
        'string_constants': len(strings),
        'string_bytes': sum(int(s) for s in strings),
        'trace_table_entries': int(m.group(1)) if m else None,
        'classes': classes,
        'top_functions': [{k: f[k] for k in ('name', 'bytes', 'lines', 'part', 'class', 'live')} for f in top],
    }


# ---------------------------------------------------------------- report


def tool_version(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        out = (r.stdout or r.stderr).strip().splitlines()
        return out[0].strip() if out else None
    except Exception:
        return None


def build_report(a):
    rep = {'date': datetime.date.today().isoformat(), 'toolchain': {}}
    if a.fid:
        rep['toolchain']['fid'] = tool_version([os.path.abspath(a.fid) if os.path.exists(a.fid) else a.fid, 'version'])
    if a.cc:
        rep['toolchain']['cc'] = tool_version(a.cc.split() + ['--version'])
    user, stdlib, runtime = name_sets(a.src or [])
    if a.exe:
        with open(a.exe, 'rb') as f:
            b = f.read()
        if b[:2] == b'MZ':
            img = read_pe(b)
        elif b[:4] == b'\x7fELF':
            img = read_elf(b)
        elif b[:4] == b'\0asm':
            img = read_wasm(b)
        else:
            raise ValueError('neither PE, ELF nor WebAssembly: ' + a.exe)
        syms = [s for s in img['symbols'] if s['size'] > 0]
        for s in syms:
            s['class'] = classify(s['name'], user, stdlib, runtime)
        syms.sort(key=lambda s: -s['size'])
        split = {}
        for s in syms:
            if s['func'] or s.get('table'):
                split[s['class']] = split.get(s['class'], 0) + s['size']
        code = sum(s['size'] for s in img['sections'] if s['kind'] == 'code')
        named = sum(split.values())
        meta_secs = {s['name']: s['file_size'] for s in img['sections'] if META_RE.match(s['name']) or s['kind'] == 'meta'}
        rep.update({
            'file': a.exe, 'file_size': len(b), 'format': img['format'], 'machine': img['machine'],
            'headers': img['headers'], 'trailing_bytes': img['trailing'],
            'padding': max(0, len(b) - img['headers'] - sum(s['file_size'] for s in img['sections']) - img['trailing']),
            'sections': img['sections'],
            'metadata': {'sections': meta_secs, 'directories': img['directories'],
                         'bytes': sum(meta_secs.values()) + img['headers'] + img['trailing']},
            'symbols_count': len(img['symbols']),
            'symbols_source': 'symbol table' if img['symbols'] else 'none (no symbol table in the image)',
            'code_bytes': code,
            'code_split': dict(sorted(split.items(), key=lambda kv: -kv[1])),
            'code_unattributed': max(0, code - named) if img['symbols'] else code,
            'top_symbols': [{k: s[k] for k in ('name', 'size', 'section', 'class')} for s in syms[:a.top]],
        })
    if a.c:
        c = analyse_c(a.c, user, stdlib, runtime)
        rep['c'] = dict(c, top_functions=c['top_functions'][:a.top])
        if a.exe and not rep.get('top_symbols'):
            # an image with no symbols (a zig/clang link on Windows): the
            # functions ranked by their C bytes (all of them: the __p_fns
            # trace table keeps every compiled Fides function linked)
            rep['attribution'] = 'generated C (the image has no symbol table)'
            rep['top_symbols'] = [{'name': f['name'], 'size': f['bytes'], 'section': 'C source', 'class': f['class']}
                                  for f in c['top_functions'][:a.top]]
    return rep


def kb(n):
    return '%.1f KB' % (n / 1024.0)


def markdown(rep):
    out = []
    if 'file' in rep:
        out.append('### %s' % os.path.basename(rep['file']))
        out.append('')
        out.append('%s %s, %s bytes (%s); %s. Toolchain: %s.' % (
            rep['format'], rep['machine'], f"{rep['file_size']:,}", kb(rep['file_size']), rep['date'],
            '; '.join('%s: %s' % kv for kv in rep['toolchain'].items() if kv[1]) or 'not recorded'))
        out.append('')
        out.append('| Section | Kind | Memory | In file |')
        out.append('|---|---|---:|---:|')
        for s in rep['sections']:
            out.append('| `%s` | %s | %s | %s |' % (s['name'] or '(none)', s['kind'], f"{s['size']:,}", f"{s['file_size']:,}"))
        out.append('| headers | | | %s |' % f"{rep['headers']:,}")
        if rep['padding'] or rep['trailing_bytes']:
            out.append('| padding / trailing | | | %s |' % f"{rep['padding'] + rep['trailing_bytes']:,}")
        out.append('')
        out.append('Metadata (relocations, unwind, symbols, debug, imports, headers): %s bytes.' % f"{rep['metadata']['bytes']:,}")
        out.append('')
        out.append('Code by class (%s of %s code bytes attributed; symbols: %s):' % (
            f"{rep['code_bytes'] - rep['code_unattributed']:,}", f"{rep['code_bytes']:,}", rep['symbols_source']))
        out.append('')
        out.append('| Class | Bytes |')
        out.append('|---|---:|')
        for k, v in rep['code_split'].items():
            out.append('| %s | %s |' % (k, f"{v:,}"))
        out.append('')
    if 'c' in rep:
        c = rep['c']
        out.append('Generated C (%s): %s bytes, %s lines; %s functions defined, %s reachable from main; '
                   '%s compiled Fides functions (%s live); %s C runtime functions (%s live); %s prototypes; '
                   '%s string constants (%s bytes); `__p_fns`: %s entries, %s of them (%s bytes of C) '
                   'functions nothing reachable from main calls, kept linked only by the table.' % (
                       os.path.basename(c['file']), f"{c['bytes']:,}", f"{c['lines']:,}", c['functions_defined'],
                       c['functions_live'], c['fides_functions_emitted'], c['fides_functions_live'],
                       c['runtime_functions'], c['runtime_functions_live'], c['prototypes'],
                       c['string_constants'], c['string_bytes'], c['trace_table_entries'],
                       c['trace_table_keeps'], f"{c['trace_table_keeps_bytes']:,}"))
        out.append('')
        out.append('| Part of the C | Lines | Bytes |')
        out.append('|---|---:|---:|')
        for k, v in sorted(c['parts'].items(), key=lambda kv: -kv[1]['bytes']):
            out.append('| %s | %s | %s |' % (k, f"{v['lines']:,}", f"{v['bytes']:,}"))
        out.append('')
        out.append('| Class (C functions) | Defined | Live | Bytes | Live bytes |')
        out.append('|---|---:|---:|---:|---:|')
        for k, v in sorted(c['classes'].items(), key=lambda kv: -kv[1]['bytes']):
            out.append('| %s | %d | %d | %s | %s |' % (k, v['functions'], v['live'], f"{v['bytes']:,}", f"{v['live_bytes']:,}"))
        out.append('')
    if rep.get('top_symbols'):
        out.append('Top %d %s:' % (len(rep['top_symbols']), 'functions by C bytes' if rep.get('attribution') else 'symbols'))
        out.append('')
        out.append('| # | Symbol | Bytes | Section | Class |')
        out.append('|---:|---|---:|---|---|')
        for i, s in enumerate(rep['top_symbols'], 1):
            out.append('| %d | `%s` | %s | %s | %s |' % (i, s['name'], f"{s['size']:,}", s['section'], s['class']))
        out.append('')
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('exe', nargs='?')
    ap.add_argument('--c', help='the generated C (fid dump-c)')
    ap.add_argument('--src', nargs='*', default=[], help="the program's .fd files (its functions are 'user')")
    ap.add_argument('--fid', help='record `fid version`')
    ap.add_argument('--cc', help='record the C compiler\'s --version')
    ap.add_argument('--top', type=int, default=50)
    ap.add_argument('--json')
    ap.add_argument('--md')
    a = ap.parse_args()
    if not a.exe and not a.c:
        ap.error('give an executable, --c FILE.c, or both')
    try:
        rep = build_report(a)
    except (OSError, ValueError, struct.error) as e:
        print('size-report: %s' % e, file=sys.stderr)
        return 2
    if a.json:
        with open(a.json, 'w', encoding='utf-8') as f:
            json.dump(rep, f, indent=1)
    md = markdown(rep)
    if a.md:
        with open(a.md, 'w', encoding='utf-8') as f:
            f.write(md + '\n')
    if not a.json and not a.md:
        print(md)
    return 0


if __name__ == '__main__':
    sys.exit(main())

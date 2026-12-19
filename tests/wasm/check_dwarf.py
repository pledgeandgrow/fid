#!/usr/bin/env python3
"""XT40: the DWARF custom sections of a `fid wasm -g` module.

    python3 tests/wasm/check_dwarf.py <module.wasm> <source.fd> [--rows] [--cwd]
    python3 tests/wasm/check_dwarf.py --absent <module.wasm>

Walks the module's sections and decodes .debug_abbrev, .debug_info,
.debug_line and .debug_str by hand (no tool needed). Checked:
  - the four sections and the "name" section are there, each once;
  - .debug_info is one DWARF 4 unit with 4-byte addresses whose compile
    unit spans the function bodies of the Code section, and which has a
    DW_TAG_subprogram for every function body, its [low_pc, high_pc) being
    exactly that body (from its locals to its `end`), named as the "name"
    section names it;
  - the compile unit has DW_AT_producer ("fid <version> (Fides)") and
    DW_AT_comp_dir: an absolute directory written with `/`, from which the
    unit's DW_AT_name leads to <source.fd> (with --cwd: it is also the
    directory this script runs in, where the build ran);
  - .debug_line is version 4; every sequence lies in one function body,
    its addresses ascend and its first row is the body's start; every row's
    file is in the file table and its line exists in that file when the
    file can be read;
  - against <source.fd>: each line marked `// ROW` or `// TRAP` has a row
    of that file, and each `// DECL <name>` line is the DW_AT_decl_line
    (and the file the DW_AT_decl_file) of the subprogram <name>.
--rows prints the rows of <source.fd> as `address file:line` (the format
debug-check.sh compares with llvm-dwarfdump's). --absent: the module must
have no .debug_* section. Exit status 0 when everything holds.
"""
import os
import re
import struct
import sys


def uleb(b, i):
    v = 0
    shift = 0
    while True:
        x = b[i]
        i += 1
        v |= (x & 0x7F) << shift
        shift += 7
        if x & 0x80 == 0:
            return v, i


def sleb(b, i):
    v = 0
    shift = 0
    while True:
        x = b[i]
        i += 1
        v |= (x & 0x7F) << shift
        shift += 7
        if x & 0x80 == 0:
            if x & 0x40:
                v -= 1 << shift
            return v, i


def cstr(b, i):
    j = b.index(0, i)
    return b[i:j].decode("utf-8"), j + 1


def sections(b):
    assert b[:4] == b"\0asm", "not a wasm module"
    i = 8
    while i < len(b):
        sid = b[i]
        size, j = uleb(b, i + 1)
        yield sid, j, b[j:j + size]
        i = j + size


def read_module(path):
    b = open(path, "rb").read()
    custom = {}
    code = None
    nimports = 0
    for sid, at, body in sections(b):
        if sid == 0:
            n, k = uleb(body, 0)
            nm = body[k:k + n].decode("utf-8")
            custom.setdefault(nm, []).append(body[k + n:])
        elif sid == 2:
            cnt, k = uleb(body, 0)
            for _ in range(cnt):
                n, k = uleb(body, k)
                k += n
                n, k = uleb(body, k)
                k += n
                kind = body[k]
                k += 1
                assert kind == 0, "an import that is not a function"
                _, k = uleb(body, k)
                nimports += 1
        elif sid == 10:
            code = body
    return custom, code, nimports


def code_bodies(code):
    """[start, end) of each function body, as offsets in the section's
    contents: from the first byte after the body's size"""
    cnt, k = uleb(code, 0)
    out = []
    for _ in range(cnt):
        size, k = uleb(code, k)
        out.append((k, k + size))
        k += size
    assert k == len(code), "the Code section does not end with its last body"
    return out


def func_names(sec):
    names = {}
    i = 0
    while i < len(sec):
        sub = sec[i]
        size, j = uleb(sec, i + 1)
        if sub == 1:
            cnt, k = uleb(sec, j)
            for _ in range(cnt):
                idx, k = uleb(sec, k)
                n, k = uleb(sec, k)
                names[idx] = sec[k:k + n].decode("utf-8")
                k += n
        i = j + size
    return names


def parse_abbrev(b):
    out = {}
    i = 0
    while True:
        code, i = uleb(b, i)
        if code == 0:
            break
        tag, i = uleb(b, i)
        children = b[i]
        i += 1
        attrs = []
        while True:
            at, i = uleb(b, i)
            form, i = uleb(b, i)
            if at == 0 and form == 0:
                break
            attrs.append((at, form))
        out[code] = (tag, children, attrs)
    return out


def parse_info(info, abbrev, strs):
    ulen, ver, aboff, asize = struct.unpack_from("<IHIB", info, 0)
    assert ulen == len(info) - 4, ".debug_info: unit length %d, section %d" % (ulen, len(info))
    assert ver == 4, ".debug_info: DWARF version %d" % ver
    assert aboff == 0 and asize == 4, ".debug_info: abbrev offset %d, address size %d" % (aboff, asize)
    i = 11
    dies = []
    depth = 0
    while i < len(info):
        code, i = uleb(info, i)
        if code == 0:
            depth -= 1
            if depth <= 0:
                break
            continue
        tag, children, attrs = abbrev[code]
        d = {"tag": tag}
        for at, form in attrs:
            if form == 0x0E:
                off = struct.unpack_from("<I", info, i)[0]
                i += 4
                v, _ = cstr(strs, off)
            elif form in (0x01, 0x06, 0x17):
                v = struct.unpack_from("<I", info, i)[0]
                i += 4
            elif form == 0x05:
                v = struct.unpack_from("<H", info, i)[0]
                i += 2
            elif form == 0x19:
                v = True
            else:
                raise AssertionError(".debug_info: form 0x%x not expected" % form)
            d[at] = v
        dies.append(d)
        if children:
            depth += 1
    assert i == len(info), ".debug_info: %d bytes after the unit" % (len(info) - i)
    return dies


def parse_line(b):
    ulen, ver, hlen = struct.unpack_from("<IHI", b, 0)
    assert ulen == len(b) - 4, ".debug_line: unit length %d, section %d" % (ulen, len(b))
    assert ver == 4, ".debug_line: version %d" % ver
    i = 10
    prog = i + hlen
    min_inst, max_ops, _is_stmt, line_base, line_range, opcode_base = struct.unpack_from("<BBBbBB", b, i)
    i += 6
    i += opcode_base - 1
    while b[i] != 0:
        _, i = cstr(b, i)
    i += 1
    files = []
    while b[i] != 0:
        nm, i = cstr(b, i)
        _, i = uleb(b, i)
        _, i = uleb(b, i)
        _, i = uleb(b, i)
        files.append(nm)
    i += 1
    assert i == prog, ".debug_line: header length %d, header ends at %d" % (hlen, i - 10)
    seqs = []
    cur = []
    addr, file, line = 0, 1, 1
    while i < len(b):
        op = b[i]
        i += 1
        if op >= opcode_base:
            adj = op - opcode_base
            addr += (adj // line_range) * min_inst
            line += line_base + adj % line_range
            cur.append((addr, file, line))
        elif op == 0:
            n, i = uleb(b, i)
            sub = b[i]
            if sub == 1:
                seqs.append((cur, addr))
                cur = []
                addr, file, line = 0, 1, 1
            elif sub == 2:
                assert n == 5, ".debug_line: set_address of %d bytes, not 4" % (n - 1)
                addr = struct.unpack_from("<I", b, i + 1)[0]
            else:
                raise AssertionError(".debug_line: extended opcode %d" % sub)
            i += n
        elif op == 1:
            cur.append((addr, file, line))
        elif op == 2:
            n, i = uleb(b, i)
            addr += n * min_inst
        elif op == 3:
            n, i = sleb(b, i)
            line += n
        elif op == 4:
            file, i = uleb(b, i)
        else:
            raise AssertionError(".debug_line: opcode %d not expected" % op)
    assert not cur, ".debug_line: the last sequence has no end"
    return files, seqs


def main():
    args = sys.argv[1:]
    if args and args[0] == "--absent":
        custom, _, _ = read_module(args[1])
        dbg = sorted(n for n in custom if n.startswith(".debug"))
        if dbg:
            print("FAIL: a module built without -g has", ", ".join(dbg))
            return 1
        print("ok: no .debug_* section")
        return 0
    show = "--rows" in args
    here = "--cwd" in args
    args = [a for a in args if a not in ("--rows", "--cwd")]
    wasm, src = args[0], args[1]
    custom, code, nimports = read_module(wasm)
    for n in (".debug_abbrev", ".debug_info", ".debug_line", ".debug_str", "name"):
        assert n in custom, "no %s section" % n
        assert len(custom[n]) == 1, "%d %s sections" % (len(custom[n]), n)
    bodies = code_bodies(code)
    names = func_names(custom["name"][0])
    abbrev = parse_abbrev(custom[".debug_abbrev"][0])
    dies = parse_info(custom[".debug_info"][0], abbrev, custom[".debug_str"][0])
    files, seqs = parse_line(custom[".debug_line"][0])

    cu = dies[0]
    assert cu["tag"] == 0x11, "the first entry is not a compile unit"
    assert cu[0x10] == 0, "DW_AT_stmt_list %d" % cu[0x10]
    producer = cu.get(0x25)
    assert producer and re.match(r"fid \S+ \(Fides\)$", producer), "DW_AT_producer %r, not `fid <version> (Fides)`" % producer
    comp_dir = cu.get(0x1B)
    assert comp_dir, "the compile unit has no DW_AT_comp_dir"
    assert "\\" not in comp_dir, "DW_AT_comp_dir %r has a backslash" % comp_dir
    assert comp_dir.startswith("/") or re.match(r"[A-Za-z]:/", comp_dir), "DW_AT_comp_dir %r is not absolute" % comp_dir
    assert os.path.isdir(comp_dir), "DW_AT_comp_dir %r is no directory here" % comp_dir
    cu_file = cu[0x03] if os.path.isabs(cu[0x03]) else os.path.join(comp_dir, cu[0x03])
    assert os.path.isfile(cu_file) and os.path.samefile(cu_file, src), "DW_AT_comp_dir %r with DW_AT_name %r is not %s" % (comp_dir, cu[0x03], src)
    if here:
        assert os.path.samefile(comp_dir, os.getcwd()), "DW_AT_comp_dir %r is not this directory, %s" % (comp_dir, os.getcwd())
    assert cu[0x11] <= bodies[0][0], "the unit starts after the first body"
    assert cu[0x11] + cu[0x12] == bodies[-1][1], "the unit does not end with the last body"
    subs = [d for d in dies[1:] if d["tag"] == 0x2E]
    assert len(subs) == len(dies) - 1, "an entry that is not a subprogram"
    assert len(subs) == len(bodies), "%d subprograms for %d function bodies" % (len(subs), len(bodies))
    by_range = {}
    for d in subs:
        by_range[(d[0x11], d[0x11] + d[0x12])] = d
    for k, rng in enumerate(bodies):
        assert rng in by_range, "function %d (%s): no subprogram for its body [0x%x, 0x%x)" % (k, names.get(nimports + k), rng[0], rng[1])
        want = names.get(nimports + k)
        assert by_range[rng][0x03] == want, "body %d is %s in the name section, %s in .debug_info" % (k, want, by_range[rng][0x03])

    starts = {r[0]: r for r in bodies}
    src_norm = os.path.normpath(src).replace("\\", "/")
    src_ix = [k + 1 for k, f in enumerate(files) if os.path.normpath(f).replace("\\", "/") == src_norm]
    assert src_ix, "%s is not in the file table %r" % (src, files)
    line_counts = {}
    for k, f in enumerate(files):
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                line_counts[k + 1] = sum(1 for _ in fh)
        except OSError:
            pass
    nrows = 0
    src_rows = []
    for rows, end in seqs:
        assert rows, "an empty sequence"
        lo = rows[0][0]
        assert lo in starts, "a sequence starts at 0x%x, not at a function body" % lo
        assert end == starts[lo][1], "the sequence of body 0x%x ends at 0x%x, the body at 0x%x" % (lo, end, starts[lo][1])
        prev = -1
        for addr, file, line in rows:
            assert addr > prev, "addresses do not ascend at 0x%x" % addr
            assert addr < end, "row 0x%x is past its body" % addr
            prev = addr
            assert 1 <= file <= len(files), "row 0x%x: file %d of %d" % (addr, file, len(files))
            assert line >= 1, "row 0x%x: line %d" % (addr, line)
            if file in line_counts:
                assert line <= line_counts[file], "row 0x%x: line %d, %s has %d" % (addr, line, files[file - 1], line_counts[file])
            if file in src_ix:
                src_rows.append((addr, line))
            nrows += 1

    have = set(l for _, l in src_rows)
    with open(src, encoding="utf-8") as fh:
        text = fh.read().split("\n")
    marked = 0
    for n, t in enumerate(text, 1):
        if t.rstrip().endswith("// ROW") or t.rstrip().endswith("// TRAP"):
            assert n in have, "%s:%d is marked and has no row" % (src, n)
            marked += 1
        decl = re.search(r"// DECL (\w+)\s*$", t)
        if decl and not t.lstrip().startswith("//"):
            fn = decl.group(1)
            ds = [d for d in subs if d[0x03] == fn]
            assert len(ds) == 1, "%d subprograms named %s" % (len(ds), fn)
            assert ds[0].get(0x3B) == n, "%s: DW_AT_decl_line %r, declared at line %d" % (fn, ds[0].get(0x3B), n)
            assert ds[0].get(0x3A) in src_ix, "%s: DW_AT_decl_file %r" % (fn, ds[0].get(0x3A))
            marked += 1
    if show:
        for addr, line in sorted(src_rows):
            print("0x%08x %s:%d" % (addr, os.path.basename(src), line))
    else:
        print("ok: %d subprograms, %d sequences, %d rows in %d files, %d of them in %s, %d marked lines found, producer %s, comp_dir %s" %
              (len(subs), len(seqs), nrows, len(files), len(src_rows), src, marked, producer, comp_dir))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as e:
        print("FAIL:", e)
        sys.exit(1)

#!/usr/bin/env python3
"""BG243: the inlined calls of a pe_ir debug build, as dbghelp.dll reads
them from the PDB alone (compiler/pdb.fd: LF_FUNC_ID, S_INLINESITE,
DEBUG_S_INLINEELINES). Windows only.

    fid emit tests/bootstrap/test_pe_dbg_vars.fd -g -o t.exe        (t.pdb)
    python tests/nattools/pe_pdb_inline_check.py t.exe scale area

For each S_INLINESITE that `llvm-pdbutil dump --symbols` lists (the tool
must be on PATH or in LLVM_BIN), the address of its first code range is
asked of dbghelp: SymAddrIncludeInlineTrace must count an inline frame
there, and SymFromInlineContextW must name the callee. Every callee named
on the command line must be found that way. Exit 0 when every check holds,
1 when one fails, 2 when not on Windows or a tool is missing."""
import ctypes
import os
import re
import shutil
import subprocess
import sys
from ctypes import wintypes


def pdbutil():
    cand = os.environ.get("LLVM_BIN", "")
    if cand:
        p = os.path.join(cand, "llvm-pdbutil.exe")
        if os.path.exists(p):
            return p
    return shutil.which("llvm-pdbutil") or ""


def inline_sites(tool, pdb):
    """(callee, first code offset from the procedure) per S_INLINESITE, and
    the procedure's address (section offset) each is in."""
    out = subprocess.run([tool, "dump", "--symbols", pdb], capture_output=True, text=True).stdout
    sites = []
    proc_off = None
    cur = None
    for line in out.splitlines():
        m = re.search(r"S_GPROC32 .*`([^`]*)`", line)
        if m:
            proc_off = None
            continue
        m = re.search(r"addr = 0001:(\d+)", line)
        if m and proc_off is None:
            proc_off = int(m.group(1))
            continue
        m = re.search(r"inlinee = 0x[0-9A-Fa-f]+ \(([^)]*)\)", line)
        if m:
            cur = [m.group(1), None, proc_off]
            sites.append(cur)
            continue
        m = re.search(r"code 0x([0-9A-Fa-f]+) \(\+", line)
        if m and cur is not None and cur[1] is None:
            cur[1] = int(m.group(1), 16)
    return [s for s in sites if s[1] is not None and s[2] is not None]


class SYMBOL_INFOW(ctypes.Structure):
    _fields_ = [("SizeOfStruct", wintypes.ULONG), ("TypeIndex", wintypes.ULONG),
                ("Reserved", ctypes.c_uint64 * 2), ("Index", wintypes.ULONG),
                ("Size", wintypes.ULONG), ("ModBase", ctypes.c_uint64),
                ("Flags", wintypes.ULONG), ("Value", ctypes.c_uint64),
                ("Address", ctypes.c_uint64), ("Register", wintypes.ULONG),
                ("Scope", wintypes.ULONG), ("Tag", wintypes.ULONG),
                ("NameLen", wintypes.ULONG), ("MaxNameLen", wintypes.ULONG),
                ("Name", wintypes.WCHAR * 256)]


def main():
    if os.name != "nt":
        print("pe_pdb_inline_check: Windows only")
        return 2
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    exe = os.path.abspath(sys.argv[1])
    want = sys.argv[2:]
    pdb = os.path.splitext(exe)[0] + ".pdb"
    tool = pdbutil()
    if not tool or not os.path.exists(pdb):
        print("pe_pdb_inline_check: llvm-pdbutil or the PDB is missing")
        return 2
    sites = inline_sites(tool, pdb)
    if not sites:
        print("FAIL  no S_INLINESITE in " + pdb)
        return 1
    dbg = ctypes.WinDLL("dbghelp")
    k32 = ctypes.WinDLL("kernel32")
    h = k32.GetCurrentProcess()
    dbg.SymSetOptions(0x2 | 0x10)  # SYMOPT_UNDNAME | SYMOPT_LOAD_LINES (not deferred: the PDB now)
    dbg.SymInitializeW.argtypes = [wintypes.HANDLE, wintypes.LPCWSTR, wintypes.BOOL]
    if not dbg.SymInitializeW(h, os.path.dirname(exe), False):
        print("FAIL  SymInitialize")
        return 1
    dbg.SymLoadModuleExW.restype = ctypes.c_uint64
    dbg.SymLoadModuleExW.argtypes = [wintypes.HANDLE, wintypes.HANDLE, wintypes.LPCWSTR, wintypes.LPCWSTR,
                                     ctypes.c_uint64, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    base = 0x140000000
    got = dbg.SymLoadModuleExW(h, None, exe, None, base, 0, None, 0)
    if not got:
        print("FAIL  SymLoadModuleEx")
        return 1
    dbg.SymAddrIncludeInlineTrace.restype = wintypes.DWORD
    dbg.SymAddrIncludeInlineTrace.argtypes = [wintypes.HANDLE, ctypes.c_uint64]
    dbg.SymQueryInlineTrace.argtypes = [wintypes.HANDLE, ctypes.c_uint64, wintypes.DWORD, ctypes.c_uint64,
                                        ctypes.c_uint64, ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD)]
    dbg.SymFromInlineContextW.argtypes = [wintypes.HANDLE, ctypes.c_uint64, wintypes.ULONG,
                                          ctypes.POINTER(ctypes.c_uint64), ctypes.POINTER(SYMBOL_INFOW)]
    text_rva = 0x1000
    bad = 0
    found = set()
    for callee, code_off, proc_off in sites:
        addr = base + text_rva + proc_off + code_off
        n = dbg.SymAddrIncludeInlineTrace(h, addr)
        if n == 0:
            print("FAIL  no inline frame at %#x (%s)" % (addr, callee))
            bad += 1
            continue
        ctx = wintypes.DWORD(0)
        idx = wintypes.DWORD(0)
        if not dbg.SymQueryInlineTrace(h, addr, 0, addr, addr, ctypes.byref(ctx), ctypes.byref(idx)):
            print("FAIL  SymQueryInlineTrace at %#x (%s)" % (addr, callee))
            bad += 1
            continue
        si = SYMBOL_INFOW()
        si.SizeOfStruct = 88  # sizeof(SYMBOL_INFOW) as dbghelp declares it (Name[1])
        si.MaxNameLen = 255
        disp = ctypes.c_uint64(0)
        if not dbg.SymFromInlineContextW(h, addr, ctx.value, ctypes.byref(disp), ctypes.byref(si)):
            print("FAIL  SymFromInlineContext at %#x (%s)" % (addr, callee))
            bad += 1
            continue
        if si.Name != callee:
            print("FAIL  at %#x dbghelp names %r, the PDB %r" % (addr, si.Name, callee))
            bad += 1
            continue
        print("ok    %#x: %d inline frame(s), %s" % (addr, n, si.Name))
        found.add(callee)
    for w in want:
        if w not in found:
            print("FAIL  no inline frame of " + w)
            bad += 1
    dbg.SymCleanup(h)
    if bad:
        print("pe_pdb_inline_check: %d failed" % bad)
        return 1
    print("pe_pdb_inline_check: all passed (%d sites)" % len(sites))
    return 0


if __name__ == "__main__":
    sys.exit(main())

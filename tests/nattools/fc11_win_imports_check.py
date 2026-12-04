#!/usr/bin/env python3
"""FC11 (docs/roadmap/compiler-roadmap.md): the `--nat` Windows import table
against win.fd's PE_W_* constants.

compiler/nat_ir.fd `ng_win_imports` lists the imports of a `--nat` Windows
executable by hand; stdlib/linux_runtime/win.fd calls each one through
nat_win_call(PE_W_<NAME>, ...), so the constant's value must be the
import's index in that list. Nothing compared them, and BG499 reached a
release that way. This check fails when:

  - the list and the constants differ in number;
  - two constants share a value, or the values are not 0..n-1;
  - the import at index PE_W_X is not the function PE_W_X names: the name
    is derived from the function (CreateFileA -> CREATE_FILE) or comes from
    ALIASES below for the constants whose names are abbreviations;
  - a constant has no function it can be paired with.

    python tests/nattools/fc11_win_imports_check.py [--nat-ir F] [--win F]

Passing: the last line is "fc11_win_imports_check: N ok, 0 failed".
"""
import argparse
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

# PE_W_<suffix> -> the Windows function it calls, where the suffix is not the
# function's own name in UPPER_SNAKE case (see derived() below).
ALIASES = {
    "SET_FILE_POINTER": "SetFilePointerEx",
    "MOVE_FILE": "MoveFileExA",
    "FILE_ATTRIBUTES": "GetFileAttributesExA",
    "FIND_FIRST": "FindFirstFileA",
    "FIND_NEXT": "FindNextFileA",
    "SYSTEM_TIME": "GetSystemTimePreciseAsFileTime",
    "QPC": "QueryPerformanceCounter",
    "QPF": "QueryPerformanceFrequency",
    "PROCESS_ID": "GetCurrentProcessId",
    "THREAD_ID": "GetCurrentThreadId",
    "ADD_VEH": "AddVectoredExceptionHandler",
    "STACK_GUARANTEE": "SetThreadStackGuarantee",
    "COMMAND_LINE": "GetCommandLineA",
    "ENVIRONMENT": "GetEnvironmentStringsA",
    "MEMORY_STATUS": "GlobalMemoryStatusEx",
    "WAIT_OBJECT": "WaitForSingleObject",
    "EXIT_CODE": "GetExitCodeProcess",
    "PEEK_PIPE": "PeekNamedPipe",
    "FILE_SIZE": "GetFileSizeEx",
    "WAKE_ONE": "WakeByAddressSingle",
    "WAKE_ALL": "WakeByAddressAll",
    "GEN_RANDOM": "BCryptGenRandom",
    "POLL": "WSAPoll",
    "WSA_ERROR": "WSAGetLastError",
    "CREATE_IOCP": "CreateIoCompletionPort",
    "GQCS_EX": "GetQueuedCompletionStatusEx",
    "PQCS": "PostQueuedCompletionStatus",
    "NT_IOCTL": "NtDeviceIoControlFile",
    "NT_CANCEL": "NtCancelIoFileEx",
    "THREAD_CYCLES": "QueryThreadCycleTime",
    "NT_TIMER_RES": "NtSetTimerResolution",
    "SET_HANDLE_INFO": "SetHandleInformation",
    "MEM_INFO": "K32GetProcessMemoryInfo",
    "FILE_INFO": "GetFileInformationByHandle",
    "CONSOLE_OUTPUT_CP": "SetConsoleOutputCP",
    "CLOSE_SOCKET": "closesocket",
    "IOCTL_SOCKET": "ioctlsocket",
}


def derived(fn):
    """CreateFileA -> CREATE_FILE, WSAStartup -> WSA_STARTUP, ioctlsocket ->
    IOCTLSOCKET; also the name without a leading Get (LAST_ERROR)."""
    base = re.sub(r"(?<=[a-z])A$", "", fn)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", base)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", s).upper()
    names = {s}
    if s.startswith("GET_"):
        names.add(s[4:])
    return names


def parse_imports(path):
    """The list ng_win_imports returns, in order ("dll|function")."""
    text = open(path, encoding="utf-8").read()
    m = re.search(r"\nfn ng_win_imports\(\) -> Vec<str> \{\n(.*?)\n\}\n", text, re.S)
    if not m:
        sys.exit("fc11: no `fn ng_win_imports` in " + path)
    lists = {}
    out = []
    loop_of = None
    for line in m.group(1).splitlines():
        s = line.strip()
        if s.startswith("//"):
            continue
        lm = re.match(r"while i < (\w+)\.len\(\)", s)
        if lm:
            loop_of = lm.group(1)
            continue
        pm = re.match(r'(\w+)\.push\((.*)\);$', s)
        if not pm:
            continue
        target, arg = pm.group(1), pm.group(2)
        cm = re.match(r'"([^"]*)" \+ (\w+)\.get\(i\)$', arg)
        if cm:
            src = cm.group(2)
            if src != loop_of or src not in lists:
                sys.exit("fc11: cannot follow `%s` in ng_win_imports" % s)
            for f in lists[src]:
                out.append(cm.group(1) + f)
            continue
        lm2 = re.match(r'"([^"]*)"$', arg)
        if not lm2:
            sys.exit("fc11: cannot read `%s` in ng_win_imports" % s)
        if target == "v":
            out.append(lm2.group(1))
        else:
            lists.setdefault(target, []).append(lm2.group(1))
    return out


def parse_consts(path):
    out = []
    for line in open(path, encoding="utf-8"):
        m = re.match(r"\s*(?:pub\s+)?const PE_W_(\w+)\s*:\s*i64\s*=\s*(\d+)\s*;", line)
        if m:
            out.append((m.group(1), int(m.group(2))))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nat-ir", default=os.path.join(ROOT, "compiler", "nat_ir.fd"))
    ap.add_argument("--win", default=os.path.join(ROOT, "stdlib", "linux_runtime", "win.fd"))
    a = ap.parse_args()
    imports = parse_imports(a.nat_ir)
    consts = parse_consts(a.win)
    ok = 0
    failed = 0

    def bad(msg):
        nonlocal failed
        failed += 1
        print("FAIL " + msg)

    if len(imports) == len(consts):
        ok += 1
    else:
        bad("ng_win_imports has %d entries, win.fd %d PE_W_* constants" % (len(imports), len(consts)))
    values = sorted(v for _, v in consts)
    if values == list(range(len(consts))):
        ok += 1
    else:
        seen = {}
        for n, v in consts:
            seen.setdefault(v, []).append(n)
        dup = ["%d: %s" % (v, ", ".join(ns)) for v, ns in sorted(seen.items()) if len(ns) > 1]
        bad("PE_W_* values are not 0..%d (duplicates: %s)" % (len(consts) - 1, "; ".join(dup) or "none"))
    where = {}
    for i, e in enumerate(imports):
        where.setdefault(e.split("|", 1)[1], []).append(i)
    for name, v in consts:
        want = ALIASES.get(name)
        if want is None:
            cands = [f for f in where if name in derived(f)]
            if len(cands) != 1:
                bad("PE_W_%s = %d: no import of that name (add it to ALIASES if the name is an abbreviation)" % (name, v))
                continue
            want = cands[0]
        if want not in where:
            bad("PE_W_%s = %d: %s is not in ng_win_imports" % (name, v, want))
            continue
        if v < len(imports) and imports[v].split("|", 1)[1] == want:
            ok += 1
        else:
            got = imports[v] if v < len(imports) else "(past the end)"
            bad("PE_W_%s = %d: import %d is %s, but %s is at %s" % (
                name, v, v, got, want, ",".join(str(i) for i in where[want])))
    print("fc11_win_imports_check: %d ok, %d failed" % (ok, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""OM84: internal C linkage, exported visibility, and dynamic lookup."""
import argparse
import ctypes
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def run(argv):
    return subprocess.run(
        [str(x) for x in argv], cwd=ROOT, text=True, encoding="utf-8",
        errors="replace", capture_output=True, timeout=180,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", required=True)
    args = parser.parse_args()
    fid = Path(args.fid).resolve()
    if not fid.is_file():
        print(f"om84: compiler not found: {fid}")
        return 2
    work = Path(tempfile.mkdtemp(prefix="om84-", dir=ROOT / "build"))
    if os.name == "nt":
        library = work / "om84.dll"
    elif sys.platform == "darwin":
        library = work / "libom84.dylib"
    else:
        library = work / "libom84.so"
    source = ROOT / "tests/tooling/om84_linkage.fd"
    built = run([fid, "ccompile", source, "--lib", "-o", library])
    if built.returncode != 0:
        print("om84: library build failed")
        print((built.stdout + built.stderr)[-6000:])
        return 1
    c_file = Path(str(library) + ".c")
    if not c_file.is_file():
        print(f"om84: generated C missing: {c_file}")
        return 1
    text = c_file.read_text(encoding="utf-8")
    checks = [
        (r"(?m)^static int64_t om84_helper\(", "live helper has internal linkage"),
        (r"(?m)^static int64_t p_om84_add_fx\(", "internal implementation has internal linkage"),
        (r"P_EXPORT int64_t om84_add\(", "public wrapper has exported visibility"),
        (r"(?m)^static const __p_lib_fn_t __p_lib_fns", "dynamic lookup table has internal linkage"),
    ]
    for pattern, label in checks:
        if not re.search(pattern, text):
            print(f"om84: FAIL: {label}")
            return 1
        print(f"ok: {label}")
    if re.search(r"(?m)^(?:static\s+)?\w[^\n]*\bom84_dead\s*\(", text):
        print("om84: FAIL: dead private function was emitted")
        return 1
    print("ok: dead private function is absent")
    try:
        lib = ctypes.CDLL(str(library))
        lib.om84_add.argtypes = [ctypes.c_int64, ctypes.c_int64]
        lib.om84_add.restype = ctypes.c_int64
        answer = lib.om84_add(20, 21)
        if answer != 42:
            print(f"om84: FAIL: dynamic call returned {answer}, expected 42")
            return 1
        print("ok: dynamic loader resolves and calls om84_add")
        try:
            getattr(lib, "om84_helper")
        except AttributeError:
            print("ok: dynamic loader cannot resolve om84_helper")
        else:
            print("om84: FAIL: om84_helper leaked into the dynamic ABI")
            return 1
    except (OSError, AttributeError) as exc:
        print(f"om84: FAIL: dynamic loading: {exc}")
        return 1
    symbol_count = "unavailable"
    if sys.platform != "win32":
        nm_args = ["nm", "-gU"] if sys.platform == "darwin" else ["nm", "-D", "--defined-only"]
        listed = run(nm_args + [library])
        if listed.returncode == 0:
            rows = [line for line in listed.stdout.splitlines() if line.strip()]
            symbol_count = str(len(rows))
            symbols = "\n".join(rows)
            if "om84_helper" in symbols or "om84_dead" in symbols:
                print("om84: FAIL: private symbol in the global symbol table")
                return 1
            if "om84_add" not in symbols:
                print("om84: FAIL: export missing from the global symbol table")
                return 1
            print("ok: global symbol table contains the export and no private fixture symbols")
    print(f"om84 linkage: PASS; global symbol rows: {symbol_count}; artifacts {work}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

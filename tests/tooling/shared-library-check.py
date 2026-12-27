#!/usr/bin/env python3
"""Local AI50 integration: one Fides library from ctypes, C and Fides.

Builds tests/projects/embed/mathlib.fd through `fid ccompile --lib`, or through
`fid emit --dll/--so/--dylib` with --alias, then loads it with all three
consumers. This proves only the host and target on which it is run. CC follows
normal compiler command conventions.
"""
from __future__ import annotations

import argparse
import ctypes
import os
from pathlib import Path
import platform
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
EMBED = ROOT / "tests" / "projects" / "embed"


def run(command: list[str], **kwargs) -> subprocess.CompletedProcess[str]:
    print("+", " ".join(shlex.quote(str(x)) for x in command), flush=True)
    return subprocess.run([str(x) for x in command], check=True, text=True,
                          encoding="utf-8", errors="replace", **kwargs)


def host_target() -> str:
    arch = "aarch64" if platform.machine().lower() in ("arm64", "aarch64") else "x86_64"
    if os.name == "nt":
        return f"{arch}-windows"
    if sys.platform == "darwin":
        return f"{arch}-macos"
    return f"{arch}-linux"


def ctypes_check(library: Path) -> None:
    dll = ctypes.CDLL(str(library))
    dll.fides_init.argtypes = []
    dll.fides_init.restype = ctypes.c_int
    assert dll.fides_init() == 0
    dll.add.argtypes = [ctypes.c_int64, ctypes.c_int64]
    dll.add.restype = ctypes.c_int64
    assert dll.add(40, 2) == 42
    dll.greet.argtypes = [ctypes.c_char_p]
    dll.greet.restype = ctypes.c_void_p
    dll.fides_str_free.argtypes = [ctypes.c_void_p]
    dll.fides_str_free.restype = None
    pointer = dll.greet(b"ctypes")
    assert pointer
    try:
        assert ctypes.string_at(pointer) == b"hello, ctypes"
    finally:
        dll.fides_str_free(pointer)
    args = (ctypes.c_int64 * 2)(20, 22)
    result = ctypes.c_int64()
    dll.fides_call.argtypes = [ctypes.c_char_p, ctypes.c_uint64, ctypes.c_int64,
                               ctypes.POINTER(ctypes.c_int64), ctypes.POINTER(ctypes.c_int64)]
    dll.fides_call.restype = ctypes.c_int
    assert dll.fides_call(b"add", 0, 2, args, ctypes.byref(result)) == 0
    assert result.value == 42
    print("PASS ctypes add, greet/string free, fides_call")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fid", default=str(ROOT / "release" / ("fid.exe" if os.name == "nt" else "fid")))
    parser.add_argument("--out", default=str(ROOT / "build" / "aiml-open" / "shared-library"))
    parser.add_argument("--alias", action="store_true",
                        help="exercise emit --dll/--so/--dylib instead of ccompile --lib")
    args = parser.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        library = out / "mathlib.dll"
        host = out / "host.exe"
        consumer = out / "fides-consumer.exe"
    elif sys.platform == "darwin":
        library = out / "libmathlib.dylib"
        host = out / "host"
        consumer = out / "fides-consumer"
    else:
        library = out / "libmathlib.so"
        host = out / "host"
        consumer = out / "fides-consumer"
    fid = str(Path(args.fid).resolve())
    route = "ccompile"
    library_flag = "--lib"
    if args.alias:
        route = "emit"
        library_flag = "--dylib" if sys.platform == "darwin" else ("--dll" if os.name == "nt" else "--so")
    run([fid, route, str(EMBED / "mathlib.fd"), library_flag, "--target", host_target(),
         "-o", str(library)], cwd=ROOT)
    header = out / "mathlib.h"
    if not header.is_file():
        raise RuntimeError(f"generated header is missing: {header}")
    ctypes_check(library)

    cc = shlex.split(os.environ.get("CC", "clang" if os.name == "nt" else "cc"))
    command = cc + ["-I", str(out), "-o", str(host), str(EMBED / "host.c")]
    if os.name == "nt":
        command.append(str(out / "mathlib.lib"))
    else:
        command += [f"-L{out}", "-lmathlib"]
        command += ["-Wl,-rpath,@loader_path" if sys.platform == "darwin" else f"-Wl,-rpath,{out}"]
    run(command, cwd=ROOT)
    completed = run([str(host)], cwd=EMBED, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    expected = (EMBED / "expected.txt").read_text(encoding="utf-8").replace("\r\n", "\n")
    actual = completed.stdout.replace("\r\n", "\n")
    if actual != expected:
        (out / "host-actual.txt").write_text(actual, encoding="utf-8")
        raise AssertionError(f"C consumer output differs; see {out / 'host-actual.txt'}")
    print("PASS C consumer expected output")

    link_env = dict(os.environ)
    if os.name == "nt":
        link_env["LIB"] = str(out) + (os.pathsep + link_env["LIB"] if link_env.get("LIB") else "")
    # zig cc reads no LIB: FID_LIB_PATH is the -L<dir> of every C compiler
    link_env["FID_LIB_PATH"] = str(out) + (os.pathsep + link_env["FID_LIB_PATH"] if link_env.get("FID_LIB_PATH") else "")
    run([fid, "ccompile", str(ROOT / "tests" / "tooling" / "shared_library_consumer.fd"),
         "--target", host_target(), "-o", str(consumer)], cwd=ROOT, env=link_env)
    completed = run([str(consumer)], cwd=ROOT,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if completed.stdout.strip().splitlines()[-1] != "PASS fides shared library add=42":
        raise AssertionError(completed.stdout)
    print("PASS Fides consumer linked C ABI call")
    print(f"PASS ai50 shared library: ctypes, C, Fides on {host_target()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

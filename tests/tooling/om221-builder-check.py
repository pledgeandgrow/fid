#!/usr/bin/env python3
"""Focused OM221 regression gate for the StringBuilder migration tranche.

Compares each touched module's existing bootstrap test on the interpreter,
Linux generated C (WSL GCC on Windows), Windows pe_ir and the machine layer.
Generated artifacts stay under build/om221/.
"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build" / "om221"
CASES = (
    ("test_std_deep_link", "deep_link.fd"),
    ("test_std_sql_builder", "sql_builder.fd"),
    ("test_std_html", "html.fd"),
    ("test_csv_dialects", "csv.fd"),
    ("test_encoding", "encoding.fd"),
    ("test_lib_url", "url.fd"),
)


def run(argv, *, env=None, timeout=180):
    return subprocess.run(
        [str(x) for x in argv], cwd=ROOT, env=env,
        text=True, encoding="utf-8", errors="replace", capture_output=True,
        timeout=timeout,
    )


def require_ok(result, label):
    if result.returncode != 0:
        print(f"error: {label} exited {result.returncode}", file=sys.stderr)
        print(result.stdout, file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        raise SystemExit(1)


def dump_c(fid, source, output):
    result = run([fid, "dump-c", source, "--target", "x86_64-linux"])
    if result.returncode == 0:
        Path(output).write_text(result.stdout, encoding="utf-8", newline="\n")
    return result


def wsl_run(argv, *, timeout=180):
    return subprocess.run(
        ["wsl.exe", "-e", *[str(x) for x in argv]], cwd=ROOT,
        text=True, encoding="utf-8", errors="replace", capture_output=True,
        timeout=timeout,
    )


def wsl_path(path):
    result = wsl_run(["wslpath", "-a", str(Path(path).resolve())], timeout=30)
    require_ok(result, f"wslpath {path}")
    return result.stdout.strip()


def compile_linux_c(c_file, output):
    return wsl_run([
        "gcc", "-O2", "-std=c99", "-fno-strict-overflow",
        "-fno-strict-aliasing", "-fno-optimize-sibling-calls",
        "-ffunction-sections", "-fdata-sections", "-Wl,--gc-sections",
        wsl_path(c_file), "-o", wsl_path(output), "-lm", "-lpthread",
    ], timeout=240)


def same_output(result, reference, label):
    require_ok(result, label)
    if result.stdout != reference.stdout:
        print(f"error: {label} output differs from fid run", file=sys.stderr)
        print(f"--- reference ---\n{reference.stdout}", file=sys.stderr)
        print(f"--- {label} ---\n{result.stdout}", file=sys.stderr)
        raise SystemExit(1)


def main():
    fid = Path(os.environ.get("FID", "release/fid-dev.exe"))
    if not fid.is_absolute():
        fid = ROOT / fid
    if not fid.exists():
        print(f"error: compiler not found: {fid}", file=sys.stderr)
        return 2
    if os.name != "nt":
        print("error: this focused gate currently targets the Windows host", file=sys.stderr)
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    require_ok(wsl_run(["sh", "-c", "command -v gcc"]), "WSL GCC probe")
    for name, module in CASES:
        source = ROOT / "tests" / "bootstrap" / f"{name}.fd"
        lint = run([fid, "lint", ROOT / "stdlib" / module, "--perf"])
        require_ok(lint, f"{module} lint")
        if "No lint warnings." not in lint.stdout:
            print(f"error: {module} still has lint warnings\n{lint.stdout}", file=sys.stderr)
            return 1

        reference = run([fid, "run", source])
        require_ok(reference, f"{name} fid run")

        c_file = OUT / f"{name}.linux.c"
        generated = dump_c(fid, source, c_file)
        require_ok(generated, f"{name} dump-c")
        c_exe = OUT / f"{name}.linux"
        require_ok(compile_linux_c(c_file, c_exe), f"{name} Linux GCC")
        same_output(wsl_run([wsl_path(c_exe)]), reference, f"{name} generated C")

        pe_exe = OUT / f"{name}.pe.exe"
        require_ok(run([fid, "emit", source, "-o", pe_exe]), f"{name} pe_ir build")
        same_output(run([pe_exe]), reference, f"{name} pe_ir")

        nat_exe = OUT / f"{name}.nat.exe"
        env = os.environ.copy()
        env["FID_VERIFY"] = "1"
        require_ok(
            run([fid, "emit", source, "--nat", "-o", nat_exe], env=env),
            f"{name} machine-layer build",
        )
        same_output(run([nat_exe]), reference, f"{name} machine layer")
        print(f"ok: {name}: run, generated C, pe_ir and machine layer agree; lint clean")
    print(f"om221-builder-check: {len(CASES)} modules passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

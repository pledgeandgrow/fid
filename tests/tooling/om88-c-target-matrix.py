#!/usr/bin/env python3
"""OM88: compile/run one current-source C fixture across the target matrix."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys

from om_c_fixture import compile_c, generate, run

TARGETS = (
    ("windows-x86_64", "x86_64-windows-gnu", ".exe", "host"),
    ("linux-x86_64", "x86_64-linux-gnu", "", "wsl"),
    ("linux-aarch64", "aarch64-linux-gnu", "", "qemu-aarch64"),
    ("linux-riscv64", "riscv64-linux-gnu", "", "qemu-riscv64"),
    ("macos-aarch64", "aarch64-macos", "", "none"),
    ("wasi-wasm32", "wasm32-wasi", ".wasm", "node-wasi"),
)


def wsl_path(path):
    text = str(path.resolve())
    drive = text[0].lower()
    return f"/mnt/{drive}/" + text[3:].replace("\\", "/")


def wsl_available():
    if os.name != "nt" or not shutil.which("wsl.exe"):
        return False
    probe = run(["wsl.exe", "-e", "sh", "-c", "echo wsl-ok"], timeout=30)
    return probe.returncode == 0 and "wsl-ok" in probe.stdout


def execute(kind, exe, wsl_ok):
    if kind == "host":
        if os.name != "nt":
            return None, "not a Windows host"
        return run([exe], timeout=60), None
    if kind == "wsl":
        if not wsl_ok:
            return None, "WSL unavailable"
        return run(["wsl.exe", "-e", wsl_path(exe)], timeout=60), None
    if kind.startswith("qemu-"):
        if not wsl_ok:
            return None, "WSL unavailable"
        probe = run(["wsl.exe", "-e", "sh", "-c", f"command -v {kind}"], timeout=30)
        if probe.returncode != 0:
            return None, f"{kind} unavailable in WSL"
        architecture = kind.removeprefix("qemu-")
        prefix = f"/usr/{architecture}-linux-gnu"
        libc = run(["wsl.exe", "-e", "sh", "-c", f"test -d {prefix}/lib"], timeout=30)
        if libc.returncode != 0:
            return None, f"target libc unavailable under {prefix}"
        return run(["wsl.exe", "-e", kind, "-L", prefix, wsl_path(exe)], timeout=60), None
    if kind == "node-wasi":
        if shutil.which("node"):
            return run(["node", "scripts/wasm-run.mjs", exe], timeout=60), None
        if shutil.which("wasmtime"):
            return run(["wasmtime", "run", exe], timeout=60), None
        return None, "neither Node nor wasmtime is available"
    return None, "no macOS execution infrastructure on this host"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", required=True)
    parser.add_argument("--zig", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--c", help="reuse a current-source fixture instead of generating one")
    args = parser.parse_args()
    fid = Path(args.fid).resolve()
    zig = Path(args.zig).resolve()
    work = Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    try:
        if args.c:
            source = Path(args.c).resolve()
        else:
            source, _, _ = generate(fid, work, "default")
    except RuntimeError as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1
    wsl_ok = wsl_available()
    rows = []
    failures = 0
    for name, target, suffix, runner in TARGETS:
        exe = work / f"program-{name}{suffix}"
        extra = ()
        if runner == "wsl" or runner.startswith("qemu-"):
            extra = ("-lm", "-lpthread", "-lunwind")
        if runner == "node-wasi":
            extra = (
                "-D_POSIX_C_SOURCE=200809L",
                "-D_WASI_EMULATED_MMAN", "-D_WASI_EMULATED_SIGNAL",
                "-D_WASI_EMULATED_PROCESS_CLOCKS", "-D_WASI_EMULATED_GETPID",
                "-lm", "-lwasi-emulated-mman", "-lwasi-emulated-signal",
                "-lwasi-emulated-process-clocks", "-lwasi-emulated-getpid",
            )
        built = compile_c(zig, source, exe, target=target, extra=extra)
        row = {
            "target": name,
            "zig_target": target,
            "compiled": built.returncode == 0,
            "artifact": str(exe),
            "execution": "not_attempted",
        }
        if built.returncode != 0:
            row["compile_log"] = (built.stdout + built.stderr)[-4000:]
            failures += 1
            rows.append(row)
            print(f"FAIL {name}: C compile")
            continue
        print(f"ok {name}: compiled")
        ran, skip = execute(runner, exe, wsl_ok)
        if ran is None:
            row["execution"] = "skipped"
            row["skip_reason"] = skip
            print(f"skip {name}: {skip}")
        else:
            row["status"] = ran.returncode
            row["stdout"] = ran.stdout.replace("\r", "")
            row["stderr"] = ran.stderr.replace("\r", "")
            row["execution"] = "passed" if ran.returncode == 0 else "failed"
            if ran.returncode == 0:
                print(f"ok {name}: executed with status 0")
            else:
                failures += 1
                print(f"FAIL {name}: execution status {ran.returncode}")
        rows.append(row)
    report = {
        "source": str(source),
        "targets": rows,
        "scope": "one local current-source C fixture; not continuous tier-one support",
        "compiled_count": sum(row["compiled"] for row in rows),
        "executed_count": sum(row["execution"] == "passed" for row in rows),
        "skipped_count": sum(row["execution"] == "skipped" for row in rows),
    }
    (work / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if failures:
        print(f"om88 target matrix: {failures} failure(s); artifacts {work}", file=sys.stderr)
        return 1
    print(f"om88 target matrix: PASS; {report['compiled_count']} compiled, {report['executed_count']} executed, {report['skipped_count']} skipped")
    return 0


if __name__ == "__main__":
    sys.exit(main())

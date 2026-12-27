#!/usr/bin/env python3
"""OM220 fixed-corpus, two-platform Fides end-state evidence.

Build and run Fides native and C routes, each unoptimized and optimized, plus
optimized C, Rust and Zig.  Every lane records correctness, compile time,
compile-driver peak memory, executable size, repeated runtime and runtime peak
memory.  Missing tools, failed commands and wrong output stay explicit.

Windows x64 can run the Linux x86_64 leg through WSL:

    python scripts/end_om220_report.py run --platform all \
        --fid release/fid-dev.exe --runs 3 --out build/end-om220
    python scripts/end_om220_report.py render --out build/end-om220 \
        --report docs/verification/om220-end-state.md

The report is evidence, not a performance gate.  ``--require-complete`` makes
render fail while any required target/lane is absent or not correct.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import platform as host_platform
import shlex
import shutil
import statistics
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "fides-om220-report/1"
REQUIRED_PLATFORMS = ("windows-x86_64", "linux-x86_64")
OTHER_TIER_ONE = ("macos-arm64", "linux-arm64")
TARGETS = {
    "windows-x86_64": "x86_64-windows",
    "linux-x86_64": "x86_64-linux",
    "macos-arm64": "aarch64-macos",
    "linux-arm64": "aarch64-linux",
}
LANES = (
    "fides-native-unoptimized",
    "fides-native-optimized",
    "fides-c-unoptimized",
    "fides-c-optimized",
    "c-optimized",
    "rust-optimized",
    "zig-optimized",
)
FIDES_LANES = frozenset(LANES[:4])
STATUSES = frozenset({
    "ok", "unavailable", "build-failed", "build-timeout", "wrong-output",
    "run-failed", "run-timeout",
})
SCRUB_ENV = (
    "CC", "FIDES_CC_OPT", "FIDES_CFLAGS", "FID_C_IROPT", "FID_C_PRUNE",
    "FID_C_REACH", "FID_IROPT_OFF", "FID_IROPT_ON", "FID_PE_OFF",
    "FID_NAT_OFF", "FID_NO_REPRO",
)


@dataclass(frozen=True)
class Benchmark:
    name: str
    expected: str
    sources: dict[str, str]


BENCHMARKS = (
    Benchmark("hello", "hello\n", {
        "fides": "bench/size/fides/hello.fd",
        "c": "bench/om220/c/hello.c",
        "rust": "bench/size/rust/hello.rs",
        "zig": "bench/size/zig/hello.zig",
    }),
    Benchmark("fib", "102334155\n", {
        "fides": "bench/fides/fib.fd",
        "c": "bench/om220/c/fib.c",
        "rust": "bench/rust/fib.rs",
        "zig": "bench/zig/fib.zig",
    }),
    Benchmark("loop", "15999999985\n", {
        "fides": "bench/fides/loop.fd",
        "c": "bench/om220/c/loop.c",
        "rust": "bench/rust/loop.rs",
        "zig": "bench/zig/loop.zig",
    }),
    Benchmark("sieve", "1270607\n", {
        "fides": "bench/fides/sieve.fd",
        "c": "bench/om220/c/sieve.c",
        "rust": "bench/rust/sieve.rs",
        "zig": "bench/zig/sieve.zig",
    }),
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path, root: Path = ROOT) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def command_text(argv: list[str], windows: bool) -> str:
    return subprocess.list2cmdline(argv) if windows else shlex.join(argv)


def clean_env() -> dict[str, str]:
    env = os.environ.copy()
    for name in SCRUB_ENV:
        env.pop(name, None)
    env["SOURCE_DATE_EPOCH"] = "0"
    return env


def windows_peak_kb(handle: int) -> int | None:
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    psapi = ctypes.WinDLL("psapi")
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    if not psapi.GetProcessMemoryInfo(int(handle), ctypes.byref(counters), counters.cb):
        return None
    return counters.PeakWorkingSetSize // 1024


def parse_gnu_time_peak(text: str) -> int | None:
    marker = "Maximum resident set size (kbytes):"
    for line in text.splitlines():
        if line.strip().startswith(marker):
            value = line.split(":", 1)[1].strip()
            try:
                peak = int(value)
            except ValueError:
                return None
            return peak if peak >= 0 else None
    return None


def measure_command(argv: list[str], *, cwd: Path, env: dict[str, str],
                    timeout_s: float) -> dict[str, Any]:
    """Measure one direct child; descendant memory is deliberately not summed.

    WSL2's Python wait4 can report the caller's high-water mark for every
    child.  GNU time gives per-child accounting there, so Linux uses it and
    passes its output through an anonymous pipe.
    """
    start = time.perf_counter()
    stats_read_fd: int | None = None
    stats_write_fd: int | None = None
    actual_argv = list(argv)
    memory_method = "GetProcessMemoryInfo" if os.name == "nt" else "wait4"
    if os.name != "nt" and sys.platform.startswith("linux") and Path("/usr/bin/time").is_file():
        stats_read_fd, stats_write_fd = os.pipe()
        actual_argv = ["/usr/bin/time", "-o", f"/dev/fd/{stats_write_fd}", "-v", "--", *argv]
        memory_method = "GNU time -v"
    try:
        try:
            process = subprocess.Popen(
                actual_argv, cwd=str(cwd), env=env, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, pass_fds=(stats_write_fd,) if stats_write_fd is not None else (),
            )
            if stats_write_fd is not None:
                os.close(stats_write_fd)
                stats_write_fd = None
        except OSError as exc:
            return {
                "exit_code": None, "timed_out": False, "wall_ms": 0.0,
                "peak_memory_kib": None, "memory_method": memory_method,
                "stdout": "", "stderr": str(exc), "start_error": True,
            }

        captured: dict[str, bytes] = {"stdout": b"", "stderr": b""}

        def reader(name: str, stream: Any) -> None:
            captured[name] = stream.read()

        threads = [
            threading.Thread(target=reader, args=("stdout", process.stdout), daemon=True),
            threading.Thread(target=reader, args=("stderr", process.stderr), daemon=True),
        ]
        for thread in threads:
            thread.start()

        timed_out = False
        peak: int | None = None
        if os.name == "nt":
            try:
                process.wait(timeout=timeout_s)
            except subprocess.TimeoutExpired:
                timed_out = True
                process.kill()
                process.wait()
            peak = windows_peak_kb(process._handle)  # noqa: SLF001 - same approach as bench/peakmem.py
            status = process.returncode
        elif stats_read_fd is not None:
            try:
                process.wait(timeout=timeout_s)
            except subprocess.TimeoutExpired:
                timed_out = True
                process.kill()
                process.wait()
            status = process.returncode
        else:
            deadline = time.monotonic() + timeout_s
            while True:
                waited, raw_status, usage = os.wait4(process.pid, os.WNOHANG)
                if waited == process.pid:
                    process.returncode = os.waitstatus_to_exitcode(raw_status)
                    status = process.returncode
                    peak = usage.ru_maxrss // 1024 if sys.platform == "darwin" else usage.ru_maxrss
                    break
                if time.monotonic() >= deadline:
                    timed_out = True
                    process.kill()
                    _, raw_status, usage = os.wait4(process.pid, 0)
                    process.returncode = os.waitstatus_to_exitcode(raw_status)
                    status = process.returncode
                    peak = usage.ru_maxrss // 1024 if sys.platform == "darwin" else usage.ru_maxrss
                    break
                time.sleep(0.005)
        for thread in threads:
            thread.join(timeout=5)
        if stats_read_fd is not None:
            blocks = []
            try:
                while True:
                    block = os.read(stats_read_fd, 4096)
                    if not block:
                        break
                    blocks.append(block)
                peak = parse_gnu_time_peak(b"".join(blocks).decode("utf-8", "replace"))
            except OSError:
                peak = None
            finally:
                os.close(stats_read_fd)
                stats_read_fd = None
        return {
            "exit_code": status,
            "timed_out": timed_out,
            "wall_ms": round((time.perf_counter() - start) * 1000.0, 3),
            "peak_memory_kib": peak,
            "memory_method": memory_method,
            "stdout": captured["stdout"].decode("utf-8", "replace"),
            "stderr": captured["stderr"].decode("utf-8", "replace"),
            "start_error": False,
        }
    finally:
        for descriptor in (stats_read_fd, stats_write_fd):
            if descriptor is not None:
                try:
                    os.close(descriptor)
                except OSError:
                    pass


def run_simple(argv: list[str], *, cwd: Path = ROOT, env: dict[str, str] | None = None,
               timeout_s: float = 30.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        argv, cwd=str(cwd), env=env, text=True, encoding="utf-8", errors="replace",
        capture_output=True, timeout=timeout_s, check=False,
    )


def find_tool(name: str, candidates: list[Path] | None = None) -> Path | None:
    found = shutil.which(name)
    if found:
        # Do NOT .resolve() here: on Linux a rustup install makes
        # ~/.cargo/bin/rustc a symlink to rustup, so resolving hands back
        # `rustup`, which rejects rustc's -C flags (the OM220 rust leg then
        # build-fails). The as-found shim path invokes correctly because the
        # rustup proxy dispatches on argv[0]. shutil.which already returns an
        # absolute path, so nothing else needs the symlink resolved.
        return Path(found)
    for candidate in candidates or []:
        if candidate.is_file():
            return candidate.resolve()
    return None


def version_of(path: Path, args: list[str]) -> str:
    try:
        result = run_simple([str(path), *args])
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"version query failed: {exc}"
    text = (result.stdout + result.stderr).strip()
    return text.splitlines()[0] if text else f"version query exited {result.returncode}"


def tool_record(path: Path | None, args: list[str], missing: str) -> dict[str, Any]:
    if path is None:
        return {"status": "unavailable", "path": None, "version": None, "reason": missing}
    return {"status": "available", "path": str(path), "version": version_of(path, args), "reason": None}


def detect_tools(platform_id: str, fid_arg: str) -> dict[str, dict[str, Any]]:
    windows = platform_id.startswith("windows")
    fid = Path(fid_arg)
    if not fid.is_absolute():
        fid = ROOT / fid
    fid = fid.resolve()
    tools: dict[str, dict[str, Any]] = {}
    if not fid.is_file():
        tools["fides"] = {"status": "unavailable", "path": str(fid), "version": None,
                          "reason": f"compiler not found: {fid}"}
    else:
        tools["fides"] = {
            "status": "available", "path": str(fid), "sha256": sha256(fid),
            "version": version_of(fid, ["version"]), "reason": None,
        }
    if windows:
        clang_candidates = [Path(
            r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\Llvm\x64\bin\clang.exe")]
        program_files = os.environ.get("ProgramFiles") or os.environ.get("PROGRAMFILES")
        if program_files:
            clang_candidates.insert(0, Path(program_files) /
                "Microsoft Visual Studio/18/Community/VC/Tools/Llvm/x64/bin/clang.exe")
        cc = find_tool("clang", clang_candidates)
        rust = find_tool("rustc", [Path.home() / ".cargo/bin/rustc.exe"])
    elif platform_id == "macos-arm64":
        cc = find_tool("clang")
        rust = find_tool("rustc")
    else:
        cc = find_tool("gcc")
        rust = find_tool("rustc")
    zig = find_tool("zig")
    missing_c = ("no Clang on Windows PATH/VS18 location" if windows else
                 "no Clang on macOS PATH" if platform_id == "macos-arm64" else "no GCC on Linux PATH")
    tools["c"] = tool_record(cc, ["--version"], missing_c)
    missing_rust = ("rustc not found" if windows else
                    "rustc not found on macOS PATH" if platform_id == "macos-arm64" else
                    "rustc not found on Linux PATH")
    tools["rust"] = tool_record(rust, ["--version"], missing_rust)
    tools["zig"] = tool_record(zig, ["version"], "zig not found on PATH")
    return tools


def git_metadata() -> dict[str, Any]:
    try:
        result = run_simple(["git", "rev-parse", "HEAD"])
        if result.returncode != 0:
            raise OSError(result.stderr.strip() or "git rev-parse failed")
        commit = result.stdout.strip() or "unknown"
        dirty = bool(run_simple(["git", "status", "--porcelain"]).stdout.strip())
    except (OSError, subprocess.TimeoutExpired):
        commit, dirty = "unknown", None
        # Minimal WSL installations need not contain Git.  HEAD still binds
        # the evidence to a source commit; dirty remains explicitly unknown.
        try:
            head = (ROOT / ".git" / "HEAD").read_text(encoding="utf-8").strip()
            if head.startswith("ref: "):
                reference = head[5:]
                ref_path = ROOT / ".git" / reference
                if ref_path.is_file():
                    commit = ref_path.read_text(encoding="utf-8").strip()
                else:
                    packed = (ROOT / ".git" / "packed-refs").read_text(encoding="utf-8")
                    for line in packed.splitlines():
                        if line.endswith(" " + reference):
                            commit = line.split(" ", 1)[0]
                            break
            elif head:
                commit = head
        except OSError:
            pass
    return {"commit": commit, "dirty": dirty}


def corpus_metadata(selected: list[Benchmark]) -> list[dict[str, Any]]:
    result = []
    for benchmark in selected:
        sources = {}
        for language, name in benchmark.sources.items():
            path = ROOT / name
            sources[language] = {
                "path": name, "sha256": sha256(path) if path.is_file() else None,
                "status": "available" if path.is_file() else "unavailable",
            }
        result.append({"name": benchmark.name, "expected_output": benchmark.expected,
                       "sources": sources})
    return result


def unavailable_row(benchmark: str, lane: str, reason: str) -> dict[str, Any]:
    return {"benchmark": benchmark, "lane": lane, "status": "unavailable",
            "reason": reason, "command": None, "compile": None, "binary": None,
            "correctness": None, "runs": [], "summary": None}


def source_language(lane: str) -> str:
    if lane.startswith("fides"):
        return "fides"
    return lane.split("-", 1)[0]


def wsl_windows_path(path: Path) -> str:
    result = run_simple(["wslpath", "-w", str(path)])
    if result.returncode != 0 or not result.stdout.strip():
        raise RuntimeError(f"wslpath -w failed for {path}: {result.stderr.strip()}")
    return result.stdout.strip().replace("\\", "/")


def build_command(lane: str, benchmark: Benchmark, platform_id: str,
                  tools: dict[str, dict[str, Any]], output: Path) -> tuple[list[str], dict[str, str]]:
    env = clean_env()
    windows = platform_id.startswith("windows")
    target = TARGETS[platform_id]
    fid = tools["fides"]["path"]
    source = str(ROOT / benchmark.sources[source_language(lane)])
    windows_fid = not windows and str(fid).lower().endswith(".exe")
    fides_source = wsl_windows_path(Path(source)) if windows_fid else source
    fides_output = wsl_windows_path(output) if windows_fid else str(output)
    if lane.startswith("fides-native"):
        level = "--no-opt" if lane.endswith("unoptimized") else "--release"
        return [fid, "emit", fides_source, "--target", target, level, "--no-cache", "-o", fides_output], env
    if lane.startswith("fides-c"):
        level = ["--fid-opt", "off", "--cc-opt", "0"] if lane.endswith("unoptimized") else [
            "--fid-opt", "aggressive", "--cc-opt", "2"]
        cc_path = Path(tools["c"]["path"])
        if windows_fid:
            env["CC"] = "wsl.exe bash scripts/end_om220_wsl_cc.sh"
            prior_wshenv = env.get("WSLENV", "")
            env["WSLENV"] = (prior_wshenv + ":" if prior_wshenv else "") + "CC:SOURCE_DATE_EPOCH"
        else:
            env["CC"] = cc_path.name
            env["PATH"] = str(cc_path.parent) + os.pathsep + env.get("PATH", "")
        return [fid, "ccompile", fides_source, "--target", target, *level, "--no-cache",
                "-o", fides_output], env
    if lane == "c-optimized":
        return [tools["c"]["path"], "-O2", "-std=c99", source, "-o", str(output)], env
    if lane == "rust-optimized":
        return [tools["rust"]["path"], "-C", "opt-level=3", "-C", "debuginfo=0",
                source, "-o", str(output)], env
    if lane == "zig-optimized":
        return [tools["zig"]["path"], "build-exe", "-O", "ReleaseFast",
                f"-femit-bin={output}", source], env
    raise ValueError(f"unknown lane: {lane}")


def summarize_runs(runs: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not runs:
        return None
    times = [float(run["wall_ms"]) for run in runs]
    memories = [run["peak_memory_kib"] for run in runs if run["peak_memory_kib"] is not None]
    median = statistics.median(times)
    return {
        "median_ms": round(median, 3), "min_ms": round(min(times), 3),
        "max_ms": round(max(times), 3),
        "spread_pct": round(((max(times) - min(times)) * 100.0 / median) if median > 0 else 0.0, 3),
        "max_peak_memory_kib": max(memories) if memories else None,
    }


def execute_row(benchmark: Benchmark, lane: str, platform_id: str,
                tools: dict[str, dict[str, Any]], out: Path, runs_count: int,
                run_timeout_s: float, compile_timeout_s: float,
                measure: Callable[..., dict[str, Any]] = measure_command) -> dict[str, Any]:
    source_name = benchmark.sources[source_language(lane)]
    if not (ROOT / source_name).is_file():
        return unavailable_row(benchmark.name, lane, f"source not found: {source_name}")
    needed = ["fides"] if lane in FIDES_LANES else [source_language(lane)]
    if lane.startswith("fides-c"):
        needed.append("c")
    for tool in needed:
        if tools[tool]["status"] != "available":
            return unavailable_row(benchmark.name, lane, f"{tool}: {tools[tool]['reason']}")

    extension = ".exe" if platform_id.startswith("windows") else ""
    binary_path = out / "bin" / platform_id / f"{benchmark.name}-{lane}{extension}"
    binary_path.parent.mkdir(parents=True, exist_ok=True)
    log_path = out / "logs" / platform_id / f"{benchmark.name}-{lane}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    argv, env = build_command(lane, benchmark, platform_id, tools, binary_path)
    command = {
        "argv": argv, "text": command_text(argv, platform_id.startswith("windows")),
        "cwd": str(ROOT), "cc_env": env.get("CC"),
        "scrubbed_environment": list(SCRUB_ENV), "source_date_epoch": "0",
    }
    compile_result = measure(argv, cwd=ROOT, env=env, timeout_s=compile_timeout_s)
    log_path.write_text(
        "$ " + command["text"] + "\n\n[stdout]\n" + compile_result["stdout"] +
        "\n[stderr]\n" + compile_result["stderr"], encoding="utf-8", newline="\n")
    compile_result["log"] = rel(log_path)
    row: dict[str, Any] = {
        "benchmark": benchmark.name, "lane": lane, "command": command,
        "compile": compile_result, "binary": None, "correctness": None,
        "runs": [], "summary": None, "reason": None,
    }
    if compile_result["timed_out"]:
        row["status"] = "build-timeout"
        row["reason"] = f"build exceeded {compile_timeout_s:g} s"
        return row
    if compile_result["exit_code"] != 0 or not binary_path.is_file() or binary_path.stat().st_size == 0:
        row["status"] = "build-failed"
        row["reason"] = f"build exit {compile_result['exit_code']}; see {rel(log_path)}"
        return row
    row["binary"] = {"path": rel(binary_path), "size_bytes": binary_path.stat().st_size,
                     "sha256": sha256(binary_path)}
    env_run = clean_env()
    for index in range(runs_count):
        measured = measure([str(binary_path)], cwd=ROOT, env=env_run, timeout_s=run_timeout_s)
        measured["index"] = index
        observed = measured["stdout"] + measured["stderr"]
        measured["observed_output"] = observed.replace("\r\n", "\n")
        row["runs"].append(measured)
        if measured["timed_out"]:
            row["status"] = "run-timeout"
            row["reason"] = f"run {index + 1} exceeded {run_timeout_s:g} s"
            return row
        if measured["exit_code"] != 0:
            row["status"] = "run-failed"
            row["reason"] = f"run {index + 1} exited {measured['exit_code']}"
            return row
    expected = benchmark.expected
    wrong = [run for run in row["runs"] if run["observed_output"] != expected]
    row["correctness"] = {
        "expected_output": expected,
        "all_outputs_match": not wrong,
        "all_exit_zero": all(run["exit_code"] == 0 for run in row["runs"]),
    }
    if wrong:
        row["status"] = "wrong-output"
        row["reason"] = f"run {wrong[0]['index'] + 1} output differs from the fixed oracle"
        return row
    row["status"] = "ok"
    row["summary"] = summarize_runs(row["runs"])
    return row


def run_platform(platform_id: str, fid: str, out: Path, runs_count: int,
                 selected: list[Benchmark], run_timeout_s: float,
                 compile_timeout_s: float) -> dict[str, Any]:
    tools = detect_tools(platform_id, fid)
    document: dict[str, Any] = {
        "schema": SCHEMA, "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "platform": {
            "id": platform_id, "system": host_platform.system(),
            "release": host_platform.release(), "machine": host_platform.machine(),
            "python": host_platform.python_version(),
        },
        **git_metadata(),
        "configuration": {"runs": runs_count, "run_timeout_s": run_timeout_s,
                          "compile_timeout_s": compile_timeout_s,
                          "memory_scope": "direct child only; descendants are not summed",
                          "windows_memory": "peak working set", "posix_memory": "ru_maxrss",
                          "cache_policy": "Fides --no-cache; other OS/toolchain caches remain"},
        "toolchains": tools, "corpus": corpus_metadata(selected), "rows": [],
    }
    for benchmark in selected:
        for lane in LANES:
            print(f"{platform_id} {benchmark.name} {lane}", flush=True)
            row = execute_row(benchmark, lane, platform_id, tools, out, runs_count,
                              run_timeout_s, compile_timeout_s)
            document["rows"].append(row)
            print(f"  {row['status']}: {row.get('reason') or 'ok'}", flush=True)
    return document


def finite_nonnegative(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0


def validate_document(document: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if document.get("schema") != SCHEMA:
        return [f"unsupported schema: {document.get('schema')!r}"]
    platform_id = document.get("platform", {}).get("id")
    if platform_id not in (*REQUIRED_PLATFORMS, *OTHER_TIER_ONE):
        errors.append(f"unsupported platform: {platform_id!r}")
    if document.get("error"):
        if not document.get("reason"):
            errors.append("platform error has no reason")
        return errors
    seen: set[tuple[str, str]] = set()
    corpus_names = {entry.get("name") for entry in document.get("corpus", [])}
    for entry in document.get("corpus", []):
        for language, source in entry.get("sources", {}).items():
            digest = source.get("sha256")
            if digest is not None and (not isinstance(digest, str) or len(digest) != 64 or
                                       any(c not in "0123456789abcdef" for c in digest)):
                errors.append(f"{entry.get('name')} {language}: invalid source hash")
    for index, row in enumerate(document.get("rows", [])):
        key = (row.get("benchmark"), row.get("lane"))
        where = f"row {index + 1} ({key[0]} {key[1]})"
        if key in seen:
            errors.append(f"{where}: duplicate")
        seen.add(key)
        if key[0] not in corpus_names or key[1] not in LANES:
            errors.append(f"{where}: outside fixed corpus/lane registry")
        if row.get("status") not in STATUSES:
            errors.append(f"{where}: invalid status {row.get('status')!r}")
            continue
        if row["status"] == "unavailable":
            if not row.get("reason"):
                errors.append(f"{where}: unavailable without reason")
            continue
        compile_result = row.get("compile")
        if not isinstance(compile_result, dict):
            errors.append(f"{where}: missing compile measurement")
            continue
        if not finite_nonnegative(compile_result.get("wall_ms")):
            errors.append(f"{where}: invalid compile wall time")
        if compile_result.get("peak_memory_kib") is not None and not finite_nonnegative(
                compile_result.get("peak_memory_kib")):
            errors.append(f"{where}: invalid compile memory")
        if row["status"] == "ok":
            if not finite_nonnegative(compile_result.get("peak_memory_kib")):
                errors.append(f"{where}: missing or invalid compile memory")
            binary = row.get("binary") or {}
            summary = row.get("summary") or {}
            correctness = row.get("correctness") or {}
            if not isinstance(binary.get("size_bytes"), int) or binary.get("size_bytes", 0) <= 0:
                errors.append(f"{where}: successful row has invalid binary size")
            digest = binary.get("sha256")
            if not isinstance(digest, str) or len(digest) != 64 or any(
                    c not in "0123456789abcdef" for c in digest):
                errors.append(f"{where}: successful row has invalid binary hash")
            if not correctness.get("all_outputs_match") or not correctness.get("all_exit_zero"):
                errors.append(f"{where}: successful row lacks correctness evidence")
            for metric in ("median_ms", "min_ms", "max_ms", "spread_pct", "max_peak_memory_kib"):
                if not finite_nonnegative(summary.get(metric)):
                    errors.append(f"{where}: invalid {metric}")
            runs = row.get("runs") or []
            expected_runs = document.get("configuration", {}).get("runs")
            if not isinstance(expected_runs, int) or expected_runs < 1 or len(runs) != expected_runs:
                errors.append(f"{where}: successful row does not have the configured runtime samples")
            for run in runs:
                if run.get("exit_code") != 0 or run.get("timed_out"):
                    errors.append(f"{where}: successful row contains a failed runtime sample")
                if not finite_nonnegative(run.get("wall_ms")):
                    errors.append(f"{where}: runtime sample has invalid wall time")
                if not finite_nonnegative(run.get("peak_memory_kib")):
                    errors.append(f"{where}: runtime sample has invalid memory")
                if run.get("observed_output") != correctness.get("expected_output"):
                    errors.append(f"{where}: runtime sample differs from its correctness oracle")
    return errors


def blockers(documents: dict[str, dict[str, Any]]) -> list[str]:
    missing: list[str] = []
    for platform_id in REQUIRED_PLATFORMS:
        document = documents.get(platform_id)
        if document is None:
            missing.append(f"{platform_id}: no result document")
            continue
        problems = validate_document(document)
        if problems:
            missing.extend(f"{platform_id}: {problem}" for problem in problems)
            continue
        if document.get("error"):
            missing.append(f"{platform_id}: {document.get('reason', 'not run')}")
            continue
        present = {(row.get("benchmark"), row.get("lane")): row for row in document.get("rows", [])}
        for benchmark in BENCHMARKS:
            for lane in LANES:
                row = present.get((benchmark.name, lane))
                if row is None:
                    missing.append(f"{platform_id}: {benchmark.name} {lane}: not run")
                elif row.get("status") != "ok":
                    missing.append(f"{platform_id}: {benchmark.name} {lane}: "
                                   f"{row.get('status')} ({row.get('reason') or 'no reason'})")
    if all(platform_id in documents and not documents[platform_id].get("error")
           for platform_id in REQUIRED_PLATFORMS):
        first = documents[REQUIRED_PLATFORMS[0]]
        second = documents[REQUIRED_PLATFORMS[1]]
        if first.get("commit") != second.get("commit"):
            missing.append("required platforms used different source commits")
        first_fid = first.get("toolchains", {}).get("fides", {}).get("sha256")
        second_fid = second.get("toolchains", {}).get("fides", {}).get("sha256")
        if first_fid and second_fid and first_fid != second_fid:
            missing.append("required platforms used different Fides compiler binaries")
    for platform_id in OTHER_TIER_ONE:
        document = documents.get(platform_id)
        if document is None:
            missing.append(f"{platform_id}: tier-one target not run in this report")
        elif document.get("error"):
            missing.append(f"{platform_id}: {document.get('reason', 'tier-one target not run')}")
        else:
            problems = validate_document(document)
            if problems:
                missing.extend(f"{platform_id}: {problem}" for problem in problems)
            else:
                present = {(row.get("benchmark"), row.get("lane")): row
                           for row in document.get("rows", [])}
                for benchmark in BENCHMARKS:
                    for lane in LANES:
                        row = present.get((benchmark.name, lane))
                        if row is None or row.get("status") != "ok":
                            state = "not run" if row is None else row.get("status")
                            missing.append(f"{platform_id}: {benchmark.name} {lane}: {state}")
    return missing


def fmt(value: Any, digits: int = 3) -> str:
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:.{digits}f}".rstrip("0").rstrip(".")
    return str(value)


def render_report(documents: dict[str, dict[str, Any]], out: Path) -> tuple[str, list[str]]:
    problems = blockers(documents)
    lines = [
        "# OM220 optimized Fides end-state evidence", "",
        "Generated by `scripts/end_om220_report.py` from the fixed corpus named below. "
        "This is a measurement report, not a claim that optimization goals are met.", "",
        f"**OM220 evidence verdict: {'COMPLETE' if not problems else 'INCOMPLETE'} — "
        f"{len(problems)} blocker(s).**", "",
        "## Reproduce", "",
        "```bash",
        "python scripts/end_om220_report.py run --platform all --fid release/fid-dev.exe --runs 3 --out build/end-om220",
        "python scripts/end_om220_report.py render --out build/end-om220 --report docs/verification/om220-end-state.md",
        "python tests/tooling/end-om220-report-check.py",
        "```", "",
        "On the other tier-one hosts, merge their JSON into the same output directory with "
        "`run --platform macos-arm64 --fid <compiler>` or `run --platform linux-arm64 --fid "
        "<compiler>`, then render again.", "",
        "`--no-cache` bypasses Fides artifact reuse; import/toolchain/OS caches are not claimed cold. "
        "Compile time is the whole direct compiler process. Compile and runtime memory are the direct "
        "child's peak working set on Windows and GNU `time -v` maximum resident size on Linux "
        "(`ru_maxrss` remains the fallback on other POSIX hosts); descendant memory is not summed. "
        "Runtime is the median of complete process runs, with `(max-min)/median` spread; memory is the "
        "maximum observed over those runs. Binary sizes are as built and unstripped. No quiet-machine "
        "claim is made: use the recorded spread and rerun on the target host. C is Clang on "
        "Windows and GCC on Linux, both `-O2`; Rust is `-C opt-level=3`; Zig is `ReleaseFast`.", "",
        "Fides native unoptimized uses `emit --no-opt`; optimized uses `emit --release`. Fides C "
        "unoptimized uses `ccompile --fid-opt off --cc-opt 0`; optimized uses `--fid-opt aggressive "
        "--cc-opt 2`. Both routes pass an explicit `--target`. Exact argv, environment scrubbing, "
        "logs, output and per-run measurements are in the JSON files.", "",
        "When a Windows `fid.exe` is used for the Linux leg under WSL, `wslpath` converts its source "
        "and output arguments to Windows paths. Its C route uses `scripts/end_om220_wsl_cc.sh` to "
        "convert compiler arguments back and invoke Linux GCC; resulting ELF programs are measured "
        "inside WSL. Native Linux compilers can instead be supplied with `--fid` on a Linux host.", "",
        "## Target coverage", "",
        "| Target | Evidence | Commit | Fides SHA-256 |",
        "|---|---|---|---|",
    ]
    for platform_id in (*REQUIRED_PLATFORMS, *OTHER_TIER_ONE):
        document = documents.get(platform_id)
        if document is None:
            lines.append(f"| {platform_id} | not run | - | - |")
        elif document.get("error"):
            lines.append(f"| {platform_id} | unavailable: {document.get('reason')} | - | - |")
        else:
            fid_hash = document.get("toolchains", {}).get("fides", {}).get("sha256")
            lines.append(f"| {platform_id} | `{platform_id}.json` | `{document.get('commit')}` | "
                         f"`{fid_hash or '-'}` |")
    for platform_id in REQUIRED_PLATFORMS:
        document = documents.get(platform_id)
        if document is None or document.get("error"):
            continue
        lines += ["", f"## {platform_id}", "",
                  f"Host observed: {document['platform']['system']} {document['platform']['release']} "
                  f"{document['platform']['machine']}; Python {document['platform']['python']}. "
                  f"Dirty worktree: {document.get('dirty')}.", ""]
        fid_path = document.get("toolchains", {}).get("fides", {}).get("path", "")
        if platform_id == "linux-x86_64" and str(fid_path).lower().endswith(".exe"):
            lines += ["**Compile-memory scope:** the Windows compiler runs through WSL interop, so "
                      "GNU `time` observes its Linux interop child rather than the Windows compiler's "
                      "private working set. These compile-memory cells are not directly comparable "
                      "with the Windows column; Linux ELF runtime memory is measured normally.", ""]
        lines += ["### Toolchains", "", "| Tool | Status | Version | Path / reason |",
                  "|---|---|---|---|"]
        for name, tool in document["toolchains"].items():
            lines.append(f"| {name} | {tool['status']} | {tool.get('version') or '-'} | "
                         f"{tool.get('path') or tool.get('reason') or '-'} |")
        lines += ["", "### Fixed corpus hashes", "",
                  "| Benchmark | Expected output | Language | Source | SHA-256 |",
                  "|---|---|---|---|---|"]
        for entry in document["corpus"]:
            for language, source in entry["sources"].items():
                lines.append(f"| {entry['name']} | `{entry['expected_output'].encode('unicode_escape').decode()}` | "
                             f"{language} | `{source['path']}` | `{source.get('sha256') or '-'}` |")
        for benchmark in BENCHMARKS:
            rows = [row for row in document["rows"] if row.get("benchmark") == benchmark.name]
            if not rows:
                continue
            lines += ["", f"### {benchmark.name}", "",
                      "| Lane | Status | Correct | Compile ms | Compile peak KiB | Runtime median ms | Spread % | Runtime peak KiB | Bytes | Reason |",
                      "|---|---|---|---:|---:|---:|---:|---:|---:|---|"]
            for row in rows:
                compile_result = row.get("compile") or {}
                summary = row.get("summary") or {}
                correct = row.get("correctness") or {}
                correctness = "yes" if correct.get("all_outputs_match") and correct.get("all_exit_zero") else "-"
                lines.append(
                    f"| {row['lane']} | {row['status']} | {correctness} | "
                    f"{fmt(compile_result.get('wall_ms'))} | {fmt(compile_result.get('peak_memory_kib'))} | "
                    f"{fmt(summary.get('median_ms'))} | {fmt(summary.get('spread_pct'))} | "
                    f"{fmt(summary.get('max_peak_memory_kib'))} | {fmt((row.get('binary') or {}).get('size_bytes'))} | "
                    f"{row.get('reason') or '-'} |")
        lines += ["", "### Per-run observations", "",
                  "| Benchmark | Lane | Run | Exit | Runtime ms | Peak KiB | Output |",
                  "|---|---|---:|---:|---:|---:|---|"]
        for row in document["rows"]:
            for run in row.get("runs", []):
                output = run.get("observed_output", "").encode("unicode_escape").decode()
                lines.append(f"| {row['benchmark']} | {row['lane']} | {run['index'] + 1} | "
                             f"{run.get('exit_code')} | {fmt(run.get('wall_ms'))} | "
                             f"{fmt(run.get('peak_memory_kib'))} | `{output}` |")
    lines += ["", "## Blockers and non-evidence", ""]
    if problems:
        lines.extend(f"- {problem}" for problem in problems)
    else:
        lines.append("- None: every required row built, ran repeatedly and matched the fixed oracle.")
    lines += ["", "A dash is not zero. No unavailable toolchain, unrun target, failed build or wrong "
              "output is converted into a performance or size number.", ""]
    return "\n".join(lines), problems


def write_json(path: Path, document: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8", newline="\n")


def load_documents(out: Path) -> dict[str, dict[str, Any]]:
    documents = {}
    for platform_id in (*REQUIRED_PLATFORMS, *OTHER_TIER_ONE):
        path = out / f"{platform_id}.json"
        if path.is_file():
            documents[platform_id] = json.loads(path.read_text(encoding="utf-8"))
    return documents


def wsl_path(path: Path) -> str:
    result = run_simple(["wsl.exe", "-e", "wslpath", "-a", str(path.resolve())])
    if result.returncode != 0 or not result.stdout.strip():
        raise RuntimeError(f"wslpath failed for {path}: {result.stderr.strip()}")
    return result.stdout.strip()


def error_document(platform_id: str, reason: str) -> dict[str, Any]:
    return {"schema": SCHEMA, "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "platform": {"id": platform_id}, "error": True, "reason": reason,
            "toolchains": {}, "corpus": [], "rows": []}


def select_benchmarks(text: str) -> list[Benchmark]:
    wanted = text.split(",") if text else [benchmark.name for benchmark in BENCHMARKS]
    unknown = sorted(set(wanted) - {benchmark.name for benchmark in BENCHMARKS})
    if unknown:
        raise ValueError(f"unknown benchmarks: {', '.join(unknown)}")
    return [benchmark for benchmark in BENCHMARKS if benchmark.name in wanted]


def current_platform_id() -> str:
    if os.name == "nt":
        return "windows-x86_64"
    system = host_platform.system()
    machine = host_platform.machine().lower()
    if system == "Darwin" and machine in {"arm64", "aarch64"}:
        return "macos-arm64"
    if system == "Linux" and machine in {"arm64", "aarch64"}:
        return "linux-arm64"
    if system == "Linux":
        return "linux-x86_64"
    return "unsupported"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="action", required=True)
    run_parser = subparsers.add_parser("run")
    run_parser.add_argument("--platform", choices=(
        "current", "windows", "linux", "all", *REQUIRED_PLATFORMS, *OTHER_TIER_ONE), default="all")
    run_parser.add_argument("--fid", default="release/fid-dev.exe")
    run_parser.add_argument("--runs", type=int, default=3)
    run_parser.add_argument("--out", type=Path, default=Path("build/end-om220"))
    run_parser.add_argument("--programs", default=",".join(b.name for b in BENCHMARKS))
    run_parser.add_argument("--run-timeout", type=float, default=180.0)
    run_parser.add_argument("--compile-timeout", type=float, default=300.0)
    render_parser = subparsers.add_parser("render")
    render_parser.add_argument("--out", type=Path, default=Path("build/end-om220"))
    render_parser.add_argument("--report", type=Path)
    render_parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args(argv)

    out = args.out if args.out.is_absolute() else ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    if args.action == "render":
        documents = load_documents(out)
        text, problems = render_report(documents, out)
        report = args.report or out / "report.md"
        if not report.is_absolute():
            report = ROOT / report
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(text, encoding="utf-8", newline="\n")
        print(f"OM220 report: {report}; {len(problems)} blocker(s)")
        for problem in problems:
            print(f"OPEN {problem}")
        return 1 if args.require_complete and problems else 0

    if args.runs < 1 or args.run_timeout <= 0 or args.compile_timeout <= 0:
        parser.error("runs and timeouts must be positive")
    try:
        selected = select_benchmarks(args.programs)
    except ValueError as exc:
        parser.error(str(exc))
    is_windows = os.name == "nt"
    host_id = current_platform_id()
    requested = args.platform
    aliases = {"current": host_id, "windows": "windows-x86_64", "linux": "linux-x86_64"}
    requested = aliases.get(requested, requested)
    if requested == "all" and is_windows:
        platforms = ["windows-x86_64", "linux-x86_64"]
    elif requested == "all":
        platforms = [host_id]
        for required in REQUIRED_PLATFORMS:
            if required != host_id:
                write_json(out / f"{required}.json", error_document(
                    required, f"not run: invoke the required leg on its own host (current host is {host_id})"))
    else:
        platforms = [requested]
    overall = 0
    for platform_id in platforms:
        if platform_id == "windows-x86_64" and not is_windows:
            write_json(out / f"{platform_id}.json", error_document(
                platform_id, "Windows leg requested on a non-Windows host"))
            overall = 1
            continue
        if platform_id == "linux-x86_64" and is_windows:
            if shutil.which("wsl.exe") is None:
                write_json(out / f"{platform_id}.json", error_document(platform_id, "wsl.exe not found"))
                overall = 1
                continue
            try:
                command = ["wsl.exe", "-e", "python3", wsl_path(Path(__file__)), "run",
                           "--platform", "linux", "--fid", wsl_path((ROOT / args.fid).resolve()),
                           "--runs", str(args.runs), "--out", wsl_path(out),
                           "--programs", args.programs, "--run-timeout", str(args.run_timeout),
                           "--compile-timeout", str(args.compile_timeout)]
                result = subprocess.run(command, cwd=str(ROOT), check=False)
                if result.returncode != 0:
                    overall = result.returncode
            except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
                write_json(out / f"{platform_id}.json", error_document(platform_id, str(exc)))
                overall = 1
            continue
        if platform_id not in TARGETS:
            write_json(out / "unsupported.json", error_document(platform_id, "unsupported host platform"))
            overall = 1
            continue
        if host_id != platform_id:
            write_json(out / f"{platform_id}.json", error_document(
                platform_id, f"requested target must run natively; current host is {host_id}"))
            overall = 1
            continue
        document = run_platform(platform_id, args.fid, out, args.runs, selected,
                                args.run_timeout, args.compile_timeout)
        write_json(out / f"{platform_id}.json", document)
    documents = load_documents(out)
    text, problems = render_report(documents, out)
    (out / "report.md").write_text(text, encoding="utf-8", newline="\n")
    print(f"OM220 run finished: {len(problems)} evidence blocker(s); report {out / 'report.md'}")
    return overall


if __name__ == "__main__":
    raise SystemExit(main())

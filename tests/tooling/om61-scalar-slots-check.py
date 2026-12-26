#!/usr/bin/env python3
"""OM61: typed scalar locals, retained memory cases, size and runtime."""
import argparse
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from c_wsl_common import ROOT, LinuxGcc, dump_c

TYPES = r"(?:void|bool|float|double|u?int(?:8|16|32|64)_t|u?intptr_t)"
LOAD = re.compile(r"=\s*\*\(\s*" + TYPES + r"\s*\*+\s*\)\s*[A-Za-z_]")
STORE = re.compile(r"(?m)^\s*\*\(\s*" + TYPES + r"\s*\*+\s*\)\s*[A-Za-z_]\w*\s*=")
MEMSET = re.compile(r"\bmemset\s*\(")


def run_fid(fid, source, env):
    environment = os.environ.copy()
    environment.update(env)
    return subprocess.run(
        [str(fid), "run", str(source)], cwd=ROOT, env=environment,
        text=True, encoding="utf-8", errors="replace", capture_output=True,
        timeout=240,
    )


def run_command(argv):
    return subprocess.run(
        [str(x) for x in argv], cwd=ROOT,
        text=True, encoding="utf-8", errors="replace", capture_output=True,
        timeout=240,
    )


def function_body(c_text, name):
    match = re.search(
        r"(?ms)^static\s+[^;{]+\b" + re.escape(name) + r"\([^;{]*\)\s*\{\n(.*?)^\}",
        c_text,
    )
    if not match:
        raise RuntimeError(f"generated function {name} not found")
    return match.group(0)


def counts(c_text):
    return {
        "memset": len(MEMSET.findall(c_text)),
        "loads": len(LOAD.findall(c_text)),
        "stores": len(STORE.findall(c_text)),
    }


def total(values):
    return sum(values.values())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", required=True)
    parser.add_argument("--work")
    parser.add_argument("--runs", type=int, default=7)
    args = parser.parse_args()
    fid = Path(args.fid).resolve()
    if not fid.is_file():
        print(f"om61: compiler not found: {fid}")
        return 2
    if args.runs < 3:
        print("om61: --runs must be at least 3")
        return 2
    work = Path(args.work).resolve() if args.work else Path(
        tempfile.mkdtemp(prefix="om61-", dir=ROOT / "build")
    )
    work.mkdir(parents=True, exist_ok=True)
    failures = []
    debug_names = run_fid(fid, ROOT / "tests/tooling/c_dbg_names_unit.fd", {})
    if debug_names.returncode != 0 or "no -g: scalar slot true" not in debug_names.stdout:
        failures.append(f"hand-built scalar-slot unit: {(debug_names.stdout + debug_names.stderr)[-2500:]}")

    try:
        gcc = LinuxGcc()
    except RuntimeError as exc:
        print(f"om61: FAIL: {exc}")
        return 1
    texts = {}
    executables = {}
    for fixture in ("behavior", "loop"):
        source = ROOT / ("tests/tooling/om62_scalar_memory.fd" if fixture == "behavior"
                         else "tests/tooling/om61_scalar_loop.fd")
        for mode in ("memory", "promoted"):
            stem = f"{fixture}-{mode}"
            c_file = work / f"{stem}.c"
            exe = work / stem
            if mode == "memory":
                # dump-c deliberately has no -g driver path. ccompile writes
                # the same C before looking for a host C compiler, so a
                # missing Windows cross-compiler is harmless; GCC below does
                # the actual Linux build and exposes any invalid generated C.
                generated = run_command([
                    fid, "ccompile", source.relative_to(ROOT).as_posix(), "-g",
                    "--target", "x86_64-linux", "-o", exe,
                ])
                if not c_file.is_file():
                    failures.append(f"{stem} C generation: {(generated.stdout + generated.stderr)[-3000:]}")
                    continue
            else:
                generated = dump_c(fid, source.relative_to(ROOT).as_posix(), c_file)
                if generated.returncode != 0:
                    failures.append(f"{stem} dump-c: {(generated.stdout + generated.stderr)[-3000:]}")
                    continue
            built = gcc.compile(c_file, exe, opt=2)
            if built.returncode != 0:
                failures.append(f"{stem} GCC: {(built.stdout + built.stderr)[-3000:]}")
                continue
            texts[stem] = c_file.read_text(encoding="utf-8")
            executables[stem] = exe
            ran = gcc.execute(exe)
            expected = "om62 scalar memory: ok\n" if fixture == "behavior" else "199999990000000\n"
            if ran.returncode != 0 or ran.stdout.replace("\r", "") != expected or ran.stderr:
                failures.append(f"{stem}: bad behavior: {ran.returncode}, {ran.stdout!r}, {ran.stderr!r}")

    if all(name in texts for name in ("behavior-memory", "behavior-promoted")):
        memory = texts["behavior-memory"]
        promoted = texts["behavior-promoted"]
        try:
            sum_memory = function_body(memory, "sum")
            sum_promoted = function_body(promoted, "sum")
            overwritten_memory = counts(function_body(memory, "overwritten"))
            overwritten_promoted = counts(function_body(promoted, "overwritten"))
            if total(counts(sum_memory)) == 0:
                failures.append("memory sum fixture did not exercise fake slots")
            if total(counts(sum_promoted)) != 0 or "__fs" in sum_promoted:
                failures.append(f"promoted sum retained fake-slot memory operations: {counts(sum_promoted)}")
            if total(overwritten_memory) == 0 or total(overwritten_promoted) != 0:
                failures.append(f"overwritten stores not promoted: {overwritten_memory} -> {overwritten_promoted}")
            for name in ("aliased", "wiped", "owned"):
                kept = counts(function_body(promoted, name))
                if total(kept) == 0:
                    failures.append(f"{name} lost required memory-based operations")
            print(
                f"sum memory operations {total(counts(sum_memory))} -> {total(counts(sum_promoted))}; "
                f"overwritten {total(overwritten_memory)} -> {total(overwritten_promoted)}; "
                "aliased/zeroized/owned slots retained"
            )
        except RuntimeError as exc:
            failures.append(str(exc))

    sizes = {}
    for stem, exe in executables.items():
        sizes[stem] = {
            "c": Path(str(exe) + ".c").stat().st_size,
            "elf": exe.stat().st_size,
            "text": gcc.section(exe, ".text"),
        }
    for fixture in ("behavior", "loop"):
        memory = sizes.get(f"{fixture}-memory")
        promoted = sizes.get(f"{fixture}-promoted")
        if memory and promoted:
            print(
                f"{fixture}: C {memory['c']} -> {promoted['c']} bytes; "
                f"ELF {memory['elf']} -> {promoted['elf']}; "
                f".text {memory['text']} -> {promoted['text']}"
            )
            if promoted["c"] >= memory["c"] or promoted["text"] >= memory["text"]:
                failures.append(f"{fixture}: promoted C/.text did not shrink")

    timings = {"memory": [], "promoted": []}
    if all(name in executables for name in ("loop-memory", "loop-promoted")):
        # Warm up once, then alternate order to reduce machine drift. The
        # memory side is the -g C and therefore also carries its documented
        # debug instrumentation; the comparison is conservative for OM61.
        gcc.execute(executables["loop-memory"])
        gcc.execute(executables["loop-promoted"])
        for index in range(args.runs):
            order = ("memory", "promoted") if index % 2 == 0 else ("promoted", "memory")
            for mode in order:
                start = time.perf_counter()
                ran = gcc.execute(executables[f"loop-{mode}"], timeout=120)
                elapsed = time.perf_counter() - start
                if ran.returncode != 0:
                    failures.append(f"timing {mode} run failed: {ran.returncode}")
                timings[mode].append(elapsed)
        memory_median = statistics.median(timings["memory"])
        promoted_median = statistics.median(timings["promoted"])
        print(
            f"loop O2 median over {args.runs}: memory {memory_median:.6f}s "
            f"(min {min(timings['memory']):.6f}), promoted {promoted_median:.6f}s "
            f"(min {min(timings['promoted']):.6f})"
        )
        if promoted_median > memory_median * 1.05:
            failures.append(
                f"promoted runtime regressed over 5%: {memory_median:.6f}s -> {promoted_median:.6f}s"
            )

    if failures:
        for failure in failures:
            print(f"FAIL {failure}", file=sys.stderr)
        print(f"om61: {len(failures)} failure(s); artifacts {work}", file=sys.stderr)
        return 1
    print(f"om61: PASS; typed locals, retained memory cases, smaller C/.text and no runtime regression; artifacts {work}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

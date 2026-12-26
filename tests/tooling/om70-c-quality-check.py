#!/usr/bin/env python3
"""OM70: fixed-live-fixture C quality A/B, independent of pruning."""
import argparse
import json
from pathlib import Path
import statistics
import sys
import time

from om_c_fixture import ROOT, compile_c, generate, pe_text, read_key_values, run

METRICS = (
    ("ir_instructions", "IR instructions"),
    ("c_lines", "generated C lines"),
    ("c_bytes", "generated C bytes"),
    ("pe_text_raw_bytes", "PE .text raw bytes"),
    ("c_compile_seconds", "C compile seconds"),
    ("runtime_seconds", "benchmark runtime seconds"),
)


def timed_compile(zig, source, output):
    samples = []
    for index in range(3):
        candidate = output.with_name(f"{output.stem}-{index}{output.suffix}")
        start = time.perf_counter()
        built = compile_c(zig, source, candidate)
        elapsed = time.perf_counter() - start
        if built.returncode != 0:
            raise RuntimeError(f"C compile {source.name}: {(built.stdout + built.stderr)[-3000:]}")
        samples.append(elapsed)
    final = output.with_name(f"{output.stem}-0{output.suffix}")
    return final, statistics.median(samples), samples


def benchmark(zig, work, label, source, iterations):
    harness = work / f"om70-bench-{label}.c"
    exe = work / f"om70-bench-{label}.exe"
    harness.write_text(
        f'#define main om70_embedded_main\n#include "{source.name}"\n#undef main\n'
        '#include <stdlib.h>\n'
        'int main(int argc, char** argv) {\n'
        '    int64_t n = argc > 1 ? (int64_t)strtoll(argv[1], NULL, 10) : 1000000;\n'
        '    int64_t v = Vec_new(0);\n'
        '    if (!v || om66_len_loop(v, n) != 0) return 2;\n'
        '    return 0;\n'
        '}\n', encoding="utf-8",
    )
    built = compile_c(zig, harness, exe)
    if built.returncode != 0:
        raise RuntimeError(f"benchmark compile {label}: {(built.stdout + built.stderr)[-3000:]}")
    samples = []
    for _ in range(3):
        start = time.perf_counter()
        ran = run([exe, str(iterations)], timeout=180)
        samples.append(time.perf_counter() - start)
        if ran.returncode != 0:
            raise RuntimeError(f"benchmark run {label}: {(ran.stdout + ran.stderr)[-1000:]}")
    return statistics.median(samples), samples


def collect(zig, work, label, source, stats, iterations):
    rows = read_key_values(stats)
    data = source.read_bytes()
    rows.update({
        "c_lines": len(data.decode("utf-8").splitlines()),
        "c_bytes": len(data),
    })
    exe, compile_median, compile_samples = timed_compile(zig, source, work / f"om70-{label}.exe")
    rows["c_compile_seconds"] = compile_median
    rows["c_compile_samples"] = compile_samples
    rows["pe_text_raw_bytes"] = pe_text(exe)["raw_bytes"]
    ran = run([exe], timeout=60)
    if ran.returncode != 0:
        raise RuntimeError(f"fixture run {label}: {(ran.stdout + ran.stderr)[-1000:]}")
    rows["behavior"] = [ran.returncode, ran.stdout.replace("\r", ""), ran.stderr.replace("\r", "")]
    runtime_median, runtime_samples = benchmark(zig, work, label, source, iterations)
    rows["runtime_seconds"] = runtime_median
    rows["runtime_samples"] = runtime_samples
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", required=True)
    parser.add_argument("--zig", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--iterations", type=int, default=2_000_000)
    args = parser.parse_args()
    fid = Path(args.fid).resolve()
    zig = Path(args.zig).resolve()
    work = Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    failures = []
    try:
        default_c, _, default_stats = generate(fid, work, "default")
        off_c, _, off_stats = generate(fid, work, "off", "ptrsame,veclendir,internalconst")
        results = {
            "scope": "one fixed current-source IR fixture; pruning is enabled in both arms",
            "iterations": args.iterations,
            "default": collect(zig, work, "default", default_c, default_stats, args.iterations),
            "off": collect(zig, work, "off", off_c, off_stats, args.iterations),
        }
    except RuntimeError as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1
    if results["default"]["behavior"] != results["off"]["behavior"]:
        failures.append("default/off behavior differs")
    regressions = []
    comparisons = {}
    for key, label in METRICS:
        before = results["off"][key]
        after = results["default"][key]
        delta = ((after - before) / before * 100.0) if before else 0.0
        comparisons[key] = {"off": before, "default": after, "delta_percent": delta}
        print(f"{label}: off {before:.6g}, default {after:.6g}, delta {delta:+.2f}%")
        if delta > 5.0:
            regressions.append({"metric": key, "delta_percent": delta})
            print(f"REGRESSION {label}: {delta:+.2f}% exceeds 5%")
    if results["default"]["ir_functions"] != results["off"]["ir_functions"]:
        failures.append("live function count changed; pruning was not constant")
    results["comparisons"] = comparisons
    results["regressions_over_5_percent"] = regressions
    results["failures"] = failures
    results["not_evidence_of"] = [
        "whole-corpus performance",
        "integrated release-binary behavior",
        "bootstrap or fixpoint health",
    ]
    (work / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    for failure in failures:
        print(f"FAIL {failure}", file=sys.stderr)
    if failures or regressions:
        print(f"om70 C quality: {len(failures)} correctness failure(s), {len(regressions)} regression(s)", file=sys.stderr)
        return 1
    print(f"om70 C quality: PASS; fixed-pruning A/B artifacts {work}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

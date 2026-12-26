#!/usr/bin/env python3
"""OM63/66/68 current-source C differentials and focused Vec_len timings."""
import argparse
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
UNIT = ROOT / "tests/tooling/om63_om66_om68_c_unit.fd"


def run(argv, *, env=None, timeout=180):
    environment = os.environ.copy()
    if env:
        environment.update(env)
    return subprocess.run(
        [str(x) for x in argv], cwd=ROOT, env=environment,
        text=True, encoding="utf-8", errors="replace", capture_output=True,
        timeout=timeout,
    )


def body(text, name):
    match = re.search(
        rf"(?ms)^static[^\n]*\b{re.escape(name)}\([^;{{]*\)\s*\{{.*?^\}}", text,
    )
    if not match:
        raise RuntimeError(f"missing generated function {name}")
    return match.group(0)


def assignment(function_text, value):
    match = re.search(rf"(?m)^\s*{value} = ([^;]+);$", function_text)
    if not match:
        raise RuntimeError(f"missing assignment {value}\n{function_text}")
    return match.group(1).strip()


def generate(fid, work, label, off="", linkage="ordinary"):
    output = work / f"{label}.c"
    negative = work / f"{label}-negative.c"
    env = {
        "FID_C_OUT": str(output),
        "FID_C_NEGATIVE_OUT": str(negative),
        "FID_C_OFF": off,
        "FID_OM68_LINKAGE": linkage,
    }
    made = run([fid, "run", UNIT], env=env, timeout=300)
    if made.returncode != 0 or not output.is_file() or not negative.is_file():
        raise RuntimeError(f"generation {label}: {(made.stdout + made.stderr)[-4000:]}")
    return output, negative


def check_shapes(default_text, off_text, negative_text, unit_text, lib_text):
    failures = []
    try:
        default_pointer = body(default_text, "om63_pointer_probe")
        off_pointer = body(off_text, "om63_pointer_probe")
        if assignment(default_pointer, "v1") != "v0":
            failures.append("OM63 default pointer BitCast was not removed")
        if "intptr_t" not in assignment(off_pointer, "v1"):
            failures.append("OM63 opt-out did not restore the pointer cast")
        for label, text in (("default", default_text), ("off", off_text)):
            retained = body(text, "om63_retained_casts")
            for value in ("v1", "v3"):
                if "(int64_t)" not in assignment(retained, value):
                    failures.append(f"OM63 {label} changed pointer/integer cast {value}")
            if "(void*)(intptr_t)" not in assignment(retained, "v2"):
                failures.append(f"OM63 {label} changed integer/pointer cast v2")
            if assignment(retained, "v4") != "(int8_t)v3":
                failures.append(f"OM63 {label} changed narrowing")
            if assignment(retained, "v5") != "(int64_t)v4":
                failures.append(f"OM63 {label} changed extension")
            if "(double)" not in assignment(body(text, "om63_float_cast"), "v1"):
                failures.append(f"OM63 {label} changed float conversion")
        default_main = body(default_text, "main_entry")
        off_main = body(off_text, "main_entry")
        negative_main = body(negative_text, "main_entry")
        direct = re.search(r"= \(\(int64_t\*\)\(intptr_t\)v\d+\)\[1\];", default_main)
        if not direct:
            failures.append("OM66 default direct Vec_len read is absent")
        if not re.search(r"= \(int64_t\)Vec_len\(v\d+, v\d+\);", off_main):
            failures.append("OM66 opt-out did not restore Vec_len call")
        if "Vec_len(v0)" not in negative_main or ")[1]" in negative_main:
            failures.append("OM66 wrong-arity call did not retain its wrapper")
        for label, main_text in (("default", default_main), ("off", off_main)):
            if "Vec_is_empty(" not in main_text:
                failures.append(f"OM66 {label} changed another Vec operation")
        if "static const __p_fn_entry __p_fns[] = {" not in default_text \
                or "static const int __p_fn_count = " not in default_text:
            failures.append("OM68 ordinary tables are not internal const")
        for label, text in (("off", off_text), ("unit", unit_text), ("lib", lib_text)):
            if "extern const __p_fn_entry __p_fns[];" not in text \
                    or "extern const int __p_fn_count;" not in text \
                    or "\nconst __p_fn_entry __p_fns[] = {" not in text \
                    or not re.search(r"(?m)^const int __p_fn_count = ", text):
                failures.append(f"OM68 {label} external table contract changed")
    except RuntimeError as exc:
        failures.append(str(exc))
    return failures


def compile_c(zig, source, exe, opt, strict):
    flags = [f"-{opt}", "-fstrict-aliasing" if strict else "-fno-strict-aliasing"]
    return run([
        zig, "cc", "-std=c99", *flags, "-Wno-deprecated-non-prototype",
        source, "-o", exe,
    ], timeout=180)


def benchmark(zig, work, label, source, opt, strict, iterations):
    harness = work / f"bench-{label}-{opt}-{strict}.c"
    exe = work / f"bench-{label}-{opt}-{strict}.exe"
    harness.write_text(
        f'#define main om_embedded_main\n#include "{source.name}"\n#undef main\n'
        '#include <stdlib.h>\n'
        'int main(int argc, char** argv) {\n'
        '    int64_t n = argc > 1 ? (int64_t)strtoll(argv[1], NULL, 10) : 1000000;\n'
        '    int64_t v = Vec_new(0);\n'
        '    if (!v || om66_len_loop(v, n) != 0) return 2;\n'
        '    return 0;\n'
        '}\n', encoding="utf-8",
    )
    built = compile_c(zig, harness, exe, opt, strict)
    if built.returncode != 0:
        raise RuntimeError(f"benchmark compile {label} {opt} {strict}: {(built.stdout + built.stderr)[-3000:]}")
    samples = []
    for _ in range(3):
        start = time.perf_counter()
        ran = run([exe, str(iterations)], timeout=180)
        elapsed = time.perf_counter() - start
        if ran.returncode != 0:
            raise RuntimeError(f"benchmark run {label} {opt} {strict}: {(ran.stdout + ran.stderr)[-1000:]}")
        samples.append(elapsed)
    return statistics.median(samples)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", required=True)
    parser.add_argument("--zig", required=True, help="path to zig executable")
    parser.add_argument("--work", required=True)
    parser.add_argument("--iterations", type=int, default=2_000_000)
    args = parser.parse_args()
    fid = Path(args.fid).resolve()
    zig = Path(args.zig).resolve()
    work = Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    failures = []
    try:
        default_c, negative_c = generate(fid, work, "default")
        off_c, _ = generate(fid, work, "off", "ptrsame,veclendir,internalconst")
        unit_c, _ = generate(fid, work, "unit", "ptrsame,veclendir", "unit")
        lib_c, _ = generate(fid, work, "lib", "ptrsame,veclendir", "lib")
        texts = [path.read_text(encoding="utf-8") for path in (default_c, off_c, negative_c, unit_c, lib_c)]
        failures.extend(check_shapes(*texts))
    except RuntimeError as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1
    if failures:
        for failure in failures:
            print(f"FAIL {failure}", file=sys.stderr)
        return 1
    print("ok: pointer casts, Vec_len arity/operation guards, and table linkage")

    observations = {}
    for opt in ("O0", "O2"):
        for strict in (True, False):
            strict_name = "strict" if strict else "no-strict"
            outcomes = []
            for label, source in (("default", default_c), ("off", off_c)):
                exe = work / f"run-{label}-{opt}-{strict_name}.exe"
                built = compile_c(zig, source, exe, opt, strict)
                if built.returncode != 0:
                    failures.append(f"compile {label} {opt} {strict_name}: {(built.stdout + built.stderr)[-2500:]}")
                    outcomes.append(None)
                    continue
                ran = run([exe], timeout=60)
                outcomes.append((ran.returncode, ran.stdout.replace("\r", ""), ran.stderr.replace("\r", "")))
            if len(outcomes) == 2 and all(item is not None for item in outcomes):
                if outcomes[0] != outcomes[1] or outcomes[0][0] != 0:
                    failures.append(f"behavior differs at {opt} {strict_name}: {outcomes!r}")
                else:
                    print(f"ok: {opt} {strict_name}: stdout, stderr and zero status identical")

    timings = {}
    for opt in ("O0", "O2"):
        for strict in (True, False):
            strict_name = "strict" if strict else "no-strict"
            for label, source in (("off", off_c), ("default", default_c)):
                try:
                    elapsed = benchmark(zig, work, label, source, opt, strict, args.iterations)
                    timings[f"{label}.{opt}.{strict_name}"] = elapsed
                except RuntimeError as exc:
                    failures.append(str(exc))
            off_key = f"off.{opt}.{strict_name}"
            default_key = f"default.{opt}.{strict_name}"
            if off_key in timings and default_key in timings:
                delta = (timings[default_key] / timings[off_key] - 1.0) * 100.0
                print(f"Vec_len {opt} {strict_name}: off {timings[off_key]:.6f}s, direct {timings[default_key]:.6f}s, delta {delta:+.2f}%")
    observations["iterations"] = args.iterations
    observations["median_seconds"] = timings
    observations["failures"] = failures
    (work / "results.json").write_text(json.dumps(observations, indent=2) + "\n", encoding="utf-8")
    if failures:
        for failure in failures:
            print(f"FAIL {failure}", file=sys.stderr)
        print(f"om63/66/68: {len(failures)} failure(s); artifacts {work}", file=sys.stderr)
        return 1
    print(f"om63/66/68: PASS; artifacts {work}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

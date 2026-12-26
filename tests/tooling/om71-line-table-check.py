#!/usr/bin/env python3
"""OM71/OM80: static C line rows, exact traces and optimized size cost."""
import argparse
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from c_wsl_common import ROOT, LinuxGcc, dump_c

CASES = [
    ("ovf", "add", "Integer overflow on addition"),
    ("index", "get", "Vec index out of bounds"),
    ("call", "check", "too big"),
    ("div", "d", "Division by zero"),
]
OPTS = (0, 2, 3)
ORIGINAL_TEXT_INCREASE = 167_000
CEILING = ORIGINAL_TEXT_INCREASE * 20 // 100


def marker(source, text):
    for number, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
        if text in line:
            return number
    raise RuntimeError(f"{source}: missing marker {text!r}")


def trace_failure(result, source, function, message, call_marker="// call here"):
    relative = source.relative_to(ROOT).as_posix()
    panic_line = marker(source, "// panic here")
    call_line = marker(source, call_marker)
    expected = [
        f"Panic: {message} at {relative}:{panic_line} in {function}",
        "stack trace:",
        f"    {function} at {relative}:{panic_line}",
        f"    main at {relative}:{call_line}",
    ]
    err = result.stderr.replace("\r", "")
    missing = [text for text in expected if text not in err]
    if result.returncode != 1 or result.stdout.replace("\r", "") != "start\n" or missing:
        return f"exit={result.returncode}, stdout={result.stdout!r}, missing={missing}\n{err[-3000:]}"
    return None


def build(gcc, fid, source, c_file, exe, opt, env=None):
    generated = dump_c(
        fid, source.relative_to(ROOT).as_posix(), c_file, env=env,
    )
    if generated.returncode != 0:
        return f"dump-c: {(generated.stdout + generated.stderr)[-2500:]}"
    built = gcc.compile(c_file, exe, opt=opt)
    if built.returncode != 0:
        return f"GCC: {(built.stdout + built.stderr)[-2500:]}"
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", required=True)
    parser.add_argument("--work")
    args = parser.parse_args()
    fid = Path(args.fid).resolve()
    if not fid.is_file():
        print(f"om71/om80: compiler not found: {fid}")
        return 2
    work = Path(args.work).resolve() if args.work else Path(
        tempfile.mkdtemp(prefix="om71-", dir=ROOT / "build")
    )
    work.mkdir(parents=True, exist_ok=True)
    failures = []
    try:
        gcc = LinuxGcc()
    except RuntimeError as exc:
        print(f"om71/om80: FAIL: {exc}")
        return 1

    trace_count = 0
    for stem, function, message in CASES:
        source = ROOT / f"tests/tooling/cn73/{stem}.fd"
        for opt in OPTS:
            exe = work / f"{stem}-O{opt}"
            error = build(gcc, fid, source, Path(str(exe) + ".c"), exe, opt)
            if error:
                failures.append(f"{stem} O{opt} {error}")
                continue
            ran = gcc.execute(exe)
            error = trace_failure(ran, source, function, message)
            if error:
                failures.append(f"{stem} O{opt}: {error}")
            else:
                trace_count += 1
                print(f"ok: {stem} O{opt}: exact panic, function and caller lines")

    callback_source = ROOT / "tests/tooling/om77_trace_inlining.fd"
    callback_line = marker(callback_source, "// callback call here")
    apply_line = marker(callback_source, "// indirect call here")
    for opt in OPTS:
        exe = work / f"callback-O{opt}"
        error = build(gcc, fid, callback_source, Path(str(exe) + ".c"), exe, opt)
        if error:
            failures.append(f"callback O{opt} {error}")
            continue
        ran = gcc.execute(exe)
        error = trace_failure(
            ran, callback_source, "om77_inline_leaf", "inline leaf failed",
            call_marker="// main call here",
        )
        relative = callback_source.relative_to(ROOT).as_posix()
        for text in (
            f"    om77_callback at {relative}:{callback_line}",
            f"    om77_apply at {relative}:{apply_line}",
        ):
            if text not in ran.stderr.replace("\r", ""):
                error = (error or "") + f"\nmissing {text}\n{ran.stderr[-2000:]}"
        if error:
            failures.append(f"callback O{opt}: {error}")
        else:
            trace_count += 1
            print(f"ok: callback O{opt}: leaf, callback, indirect caller and main lines exact")

    hello = ROOT / "bench/size/fides/hello.fd"
    metrics = {}
    for rows in (True, False):
        label = "rows" if rows else "no-rows"
        exe = work / f"hello-{label}"
        env = None if rows else {"FID_C_LT_OFF": "1"}
        error = build(gcc, fid, hello, Path(str(exe) + ".c"), exe, 2, env)
        if error:
            failures.append(f"hello {label}: {error}")
            continue
        ran = gcc.execute(exe)
        if ran.returncode != 0 or ran.stdout.replace("\r", "") != "hello\n" or ran.stderr:
            failures.append(f"hello {label}: output/status differs: {ran.returncode}, {ran.stdout!r}, {ran.stderr!r}")
        c_text = Path(str(exe) + ".c").read_text(encoding="utf-8")
        row_sites = len(re.findall(r"(?m)^\s*P_L\(", c_text))
        executable_stores = len(re.findall(r"__p_panic_trace_line\s*=\s*\d+", c_text))
        metrics[label] = {
            "c": Path(str(exe) + ".c").stat().st_size,
            "elf": exe.stat().st_size,
            "text": gcc.text_size(exe)[0],
            "dot_text": gcc.section(exe, ".text"),
            "instructions": gcc.instructions(exe),
            "sites": row_sites,
            "stores": executable_stores,
            "table_bytes": gcc.section_or_zero(exe, "__p_lt"),
        }
    if len(metrics) == 2:
        rows = metrics["rows"]
        without = metrics["no-rows"]
        text_delta = rows["text"] - without["text"]
        elf_delta = rows["elf"] - without["elf"]
        c_delta = rows["c"] - without["c"]
        instruction_delta = rows["instructions"] - without["instructions"]
        print(
            f"hello O2: C {without['c']} -> {rows['c']} ({c_delta:+} bytes); "
            f"ELF {without['elf']} -> {rows['elf']} ({elf_delta:+}); "
            f"text {without['text']} -> {rows['text']} ({text_delta:+}); "
            f".text {without['dot_text']} -> {rows['dot_text']} "
            f"({rows['dot_text'] - without['dot_text']:+})"
        )
        print(
            f"hello O2: instructions {without['instructions']} -> {rows['instructions']} "
            f"({instruction_delta:+}); P_L sites {without['sites']} -> {rows['sites']}"
        )
        if rows["sites"] < 100 or without["sites"] != 0:
            failures.append(f"static P_L site counts are wrong: {rows['sites']} / {without['sites']}")
        if rows["stores"] != 0 or without["stores"] != 0:
            failures.append("generated C contains executable per-line trace stores")
        if rows["table_bytes"] == 0 or without["table_bytes"] != 0:
            failures.append("__p_lt table section does not follow the line-row switch")
        if text_delta >= CEILING:
            failures.append(f"text overhead {text_delta} is not below {CEILING}")
        if rows["instructions"] > without["instructions"] * 1.20:
            failures.append(f"instruction count increased by over 20%: {instruction_delta:+}")

    if failures:
        for failure in failures:
            print(f"FAIL {failure}", file=sys.stderr)
        print(f"om71/om80: {len(failures)} failure(s); artifacts {work}", file=sys.stderr)
        return 1
    print(
        f"om71/om80: PASS; {trace_count} exact traces at O0/O2/O3; "
        f"text overhead {text_delta} bytes ({100.0 * text_delta / ORIGINAL_TEXT_INCREASE:.2f}% "
        f"of the original increase, ceiling {CEILING}); artifacts {work}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Benchmark the Fides C backend.

Typical use:
    python3 scripts/cgen-bench.py --fid build/old/fid.exe --save build/cgen-before.json
    python3 scripts/cgen-bench.py --fid build/new/fid.exe --compare build/cgen-before.json

For one command that measures both compilers:
    python3 scripts/cgen-bench.py --before-fid build/old/fid.exe --after-fid build/new/fid.exe
"""

import argparse
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_CORPUS = [
    "tests/bootstrap/hello.fd",
    "tests/bootstrap/arithmetic.fd",
    "tests/bootstrap/control_flow.fd",
    "tests/bootstrap/strings.fd",
    "tests/bootstrap/struct.fd",
    "tests/bootstrap/test_bg129_match_patterns.fd",
    "tests/bootstrap/test_bare_vec.fd",
    "tests/bootstrap/bench_stringbuilder.fd",
]


def run_timed(cmd, stdout=None, timeout=None):
    start = time.perf_counter()
    proc = subprocess.run(cmd, stdout=stdout, stderr=subprocess.PIPE, timeout=timeout)
    elapsed = time.perf_counter() - start
    return proc, elapsed


def exe_name(name):
    if platform.system() == "Windows" or os.name == "nt":
        return name + ".exe"
    return name


def find_cc():
    if os.environ.get("CC"):
        return shlex.split(os.environ["CC"])
    for cand in (["zig", "cc"], ["gcc"], ["clang"], ["cc"]):
        if shutil.which(cand[0]):
            return cand
    return None


def c_link_flags():
    system = platform.system()
    if system == "Windows" or os.name == "nt":
        return ["-lws2_32"]
    if system == "Darwin":
        return ["-lm", "-lpthread"]
    return ["-lm", "-lpthread", "-ldl"]


def objdump_metrics(exe):
    objdump = shutil.which("objdump") or shutil.which("llvm-objdump")
    if not objdump:
        return {"text_bytes": None, "machine_instructions": None}
    text_bytes = None
    instructions = None
    try:
        headers = subprocess.run([objdump, "-h", exe], stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, text=True, timeout=20).stdout
        m = re.search(r"^\s*\d+\s+\.text\s+([0-9a-fA-F]+)", headers, re.M)
        if m:
            text_bytes = int(m.group(1), 16)
        dis = subprocess.run([objdump, "-d", exe], stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, text=True, timeout=60).stdout
        instructions = sum(1 for line in dis.splitlines() if re.match(r"^\s*[0-9a-fA-F]+:", line))
    except Exception:
        pass
    return {"text_bytes": text_bytes, "machine_instructions": instructions}


def count_c_statements(c_text):
    statements = 0
    in_block_comment = False
    in_line_comment = False
    in_string = False
    in_char = False
    esc = False
    for ch, nxt in zip(c_text, c_text[1:] + "\0"):
        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
            continue
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
            continue
        if in_string or in_char:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif in_string and ch == '"':
                in_string = False
            elif in_char and ch == "'":
                in_char = False
            continue
        if ch == "/" and nxt == "/":
            in_line_comment = True
        elif ch == "/" and nxt == "*":
            in_block_comment = True
        elif ch == '"':
            in_string = True
        elif ch == "'":
            in_char = True
        elif ch == ";":
            statements += 1
    return statements


def benchmark_one(fid, source, workdir, cc, runs, strict_c):
    workdir.mkdir(parents=True, exist_ok=True)
    stem = Path(source).stem
    c_path = workdir / (stem + ".c")
    exe_path = workdir / exe_name(stem)
    errors = []

    with c_path.open("w", encoding="utf-8", newline="") as out:
        proc, codegen_s = run_timed([fid, "dump-c", source], stdout=out, timeout=180)
    if proc.returncode != 0 or c_path.stat().st_size == 0:
        errors.append("dump-c exited " + str(proc.returncode) + ": " + proc.stderr.decode(errors="replace")[-500:])

    c_bytes = c_path.stat().st_size if c_path.exists() else 0
    c_text = c_path.read_text(encoding="utf-8", errors="replace") if c_bytes else ""
    c_lines = c_text.count("\n") + (1 if c_text and not c_text.endswith("\n") else 0)
    c_statements = count_c_statements(c_text)

    compile_ms = None
    if cc and not errors:
        if strict_c:
            cflags = ["-O2", "-Wall", "-Wextra", "-Werror", "-fno-sanitize=all"]
        else:
            cflags = ["-O2", "-w", "-fno-sanitize=all", "-Wno-int-conversion", "-Wno-incompatible-pointer-types", "-Wno-implicit-function-declaration", "-Wno-return-type"]
        cmd = cc + cflags + [str(c_path), "-o", str(exe_path)] + c_link_flags()
        proc, compile_s = run_timed(cmd, stdout=subprocess.DEVNULL, timeout=300)
        compile_ms = compile_s * 1000.0
        if proc.returncode != 0:
            errors.append("C compile exited " + str(proc.returncode) + ": " + proc.stderr.decode(errors="replace")[-500:])

    object_metrics = objdump_metrics(str(exe_path)) if exe_path.exists() else {"text_bytes": None, "machine_instructions": None}

    run_times = []
    exit_code = None
    output_sha256 = None
    output_bytes = None
    if exe_path.exists():
        try:
            warm = subprocess.run([str(exe_path)], stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, timeout=30)
            exit_code = warm.returncode
            output_bytes = len(warm.stdout)
            output_sha256 = hashlib.sha256(warm.stdout).hexdigest()
            if warm.returncode != 0:
                errors.append("program exited " + str(warm.returncode) + ": " + warm.stderr.decode(errors="replace")[-500:])
        except subprocess.TimeoutExpired:
            errors.append("program timed out")
        for _ in range(runs):
            try:
                proc, elapsed = run_timed([str(exe_path)], stdout=subprocess.DEVNULL, timeout=30)
                exit_code = proc.returncode
                run_times.append(elapsed * 1000.0)
            except subprocess.TimeoutExpired:
                errors.append("program timed out")
                break

    return {
        "source": source,
        "codegen_ms": codegen_s * 1000.0,
        "c_bytes": c_bytes,
        "c_lines": c_lines,
        "c_statements": c_statements,
        "compile_ms": compile_ms,
        "runtime_ms": statistics.median(run_times) if run_times else None,
        "exit_code": exit_code,
        "output_sha256": output_sha256,
        "output_bytes": output_bytes,
        "text_bytes": object_metrics["text_bytes"],
        "machine_instructions": object_metrics["machine_instructions"],
        "errors": errors,
    }


def aggregate(rows):
    keys = ["codegen_ms", "c_bytes", "c_lines", "c_statements", "compile_ms", "runtime_ms", "text_bytes", "machine_instructions"]
    out = {}
    for key in keys:
        vals = [r[key] for r in rows if r.get(key) is not None]
        out[key] = sum(vals) if vals else None
    out["programs"] = len(rows)
    out["errors"] = sum(len(r.get("errors", [])) for r in rows)
    return out


def measure(fid, corpus, outdir, cc, runs, label, strict_c):
    rows = []
    for source in corpus:
        rows.append(benchmark_one(fid, source, outdir / label / Path(source).stem, cc, runs, strict_c))
    return {
        "label": label,
        "fid": os.path.abspath(fid),
        "corpus": corpus,
        "rows": rows,
        "total": aggregate(rows),
    }


def fmt_metric(value):
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def print_table(result):
    print(f"C-codegen benchmark: {result['label']} ({result['fid']})")
    print("program                    C lines  C stmts    .text B  machine insns  runtime ms  compile ms")
    for row in result["rows"]:
        print(f"{Path(row['source']).stem:<24} {row['c_lines']:>8} {row['c_statements']:>9} "
              f"{fmt_metric(row['text_bytes']):>10} {fmt_metric(row['machine_instructions']):>14} "
              f"{fmt_metric(row['runtime_ms']):>11} {fmt_metric(row['compile_ms']):>11}")
    total = result["total"]
    print(f"TOTAL                    {total['c_lines']:>8} {total['c_statements']:>9} "
          f"{fmt_metric(total['text_bytes']):>10} {fmt_metric(total['machine_instructions']):>14} "
          f"{fmt_metric(total['runtime_ms']):>11} {fmt_metric(total['compile_ms']):>11}")
    if total["errors"]:
        print(f"errors: {total['errors']} (see JSON output)")


def compare_results(before, after):
    keys = ["codegen_ms", "c_bytes", "c_lines", "c_statements", "compile_ms", "runtime_ms", "text_bytes", "machine_instructions"]
    mismatches = []
    after_rows = {row["source"]: row for row in after.get("rows", [])}
    for brow in before.get("rows", []):
        arow = after_rows.get(brow.get("source"))
        if arow and (brow.get("output_sha256") != arow.get("output_sha256") or brow.get("exit_code") != arow.get("exit_code")):
            mismatches.append(brow.get("source"))
    if mismatches:
        print("\nOUTPUT MISMATCHES: " + ", ".join(mismatches))
    print("\nComparison (negative is better for after):")
    print("metric                    before          after          delta          pct")
    comparison = {}
    for key in keys:
        b = before["total"].get(key)
        a = after["total"].get(key)
        if b is None or a is None:
            print(f"{key:<22} {fmt_metric(b):>14} {fmt_metric(a):>14} {'-':>14} {'-':>9}")
            comparison[key] = None
        else:
            delta = a - b
            pct = (delta / b * 100.0) if b else 0.0
            print(f"{key:<22} {fmt_metric(b):>14} {fmt_metric(a):>14} {fmt_metric(delta):>14} {pct:>8.2f}%")
            comparison[key] = {"before": b, "after": a, "delta": delta, "pct": pct}
    return comparison


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fid", help="compiler binary to measure")
    ap.add_argument("--before-fid", help="baseline compiler binary")
    ap.add_argument("--after-fid", help="candidate compiler binary")
    ap.add_argument("--out", default="build/cgen-bench", help="work directory")
    ap.add_argument("--save", help="write this measurement JSON")
    ap.add_argument("--compare", help="compare with a saved measurement JSON")
    ap.add_argument("--output", help="write the full result JSON here")
    ap.add_argument("--corpus", help="comma-separated .fd files")
    ap.add_argument("--runs", type=int, default=3, help="runtime repetitions per program")
    ap.add_argument("--strict-c", action="store_true", help="compile generated C without compatibility warning suppression")
    ap.add_argument("--no-prune", action="store_true", help="set FID_C_PRUNE=0 while measuring, isolating codegen quality from reachability pruning")
    args = ap.parse_args()

    if args.no_prune:
        os.environ["FID_C_PRUNE"] = "0"
    corpus = args.corpus.split(",") if args.corpus else DEFAULT_CORPUS
    missing = [p for p in corpus if not Path(p).exists()]
    if missing:
        print("missing corpus files: " + ", ".join(missing), file=sys.stderr)
        return 2
    cc = find_cc()
    if not cc:
        print("error: no C compiler found (set CC)", file=sys.stderr)
        return 2
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)

    result = {"corpus": corpus, "measurements": []}
    before = None
    after = None

    if args.before_fid or args.after_fid:
        if not args.before_fid or not args.after_fid:
            print("--before-fid and --after-fid must be used together", file=sys.stderr)
            return 2
        before = measure(args.before_fid, corpus, outdir, cc, args.runs, "before", args.strict_c)
        print_table(before)
        result["measurements"].append(before)
        after = measure(args.after_fid, corpus, outdir, cc, args.runs, "after", args.strict_c)
        print_table(after)
        result["measurements"].append(after)
        result["comparison"] = compare_results(before, after)
    else:
        if not args.fid:
            print("error: pass --fid, or --before-fid with --after-fid", file=sys.stderr)
            return 2
        measured = measure(args.fid, corpus, outdir, cc, args.runs, "candidate", args.strict_c)
        print_table(measured)
        result["measurements"].append(measured)
        after = measured
        if args.compare:
            with open(args.compare, "r", encoding="utf-8") as f:
                before = json.load(f)
            result["comparison"] = compare_results(before, measured)

    if args.save:
        payload = measured if not (args.before_fid or args.after_fid) else after
        with open(args.save, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
            f.write("\n")
    output = args.output or str(outdir / "cgen-bench.json")
    with open(output, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    print(f"\nwrote {output}")
    return 1 if any(m["total"]["errors"] for m in result["measurements"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())

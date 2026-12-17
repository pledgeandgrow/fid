#!/usr/bin/env python3
"""OM62: compare generated scalar-slot memory operations and C behavior.

`-g` deliberately disables scalar-slot promotion so debugger frames can name
and address locals. It also adds debug instrumentation, so this is not a
whole-file size comparison: counts cover only memset and typed pointer
loads/stores in the generated Fides-function region. Both executables must
print identical output. Aliased and zeroized fixture functions must retain
memory operations; the promoted overwritten function must have none.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
TYPES = r"(?:void|bool|float|double|u?int(?:8|16|32|64)_t|u?intptr_t)"
LOAD = re.compile(r"=\s*\*\(\s*" + TYPES + r"\s*\*+\s*\)\s*[A-Za-z_]")
STORE = re.compile(
    r"(?m)^\s*\*\(\s*" + TYPES + r"\s*\*+\s*\)\s*[A-Za-z_]\w*\s*="
)
MEMSET = re.compile(r"\bmemset\s*\(")


def run(argv, cwd=ROOT, timeout=180):
    return subprocess.run(
        [str(x) for x in argv], cwd=cwd, text=True, encoding="utf-8",
        errors="replace", capture_output=True, timeout=timeout,
    )


def require_ok(proc, label):
    if proc.returncode != 0:
        print(f"om62: FAIL: {label} exited {proc.returncode}")
        print((proc.stdout + proc.stderr)[-6000:])
        raise RuntimeError(label)
    return proc.stdout.replace("\r", "")


def generated_region(c_text):
    marker = "static void __init_globals(void) { }"
    if marker not in c_text:
        raise RuntimeError("generated C has no init-globals boundary")
    region = c_text.split(marker, 1)[1]
    region = re.split(r"(?m)^int main\(", region, maxsplit=1)[0]
    return region


def counts(c_text, generated=True):
    region = generated_region(c_text) if generated else c_text
    return {
        "memset": len(MEMSET.findall(region)),
        "loads": len(LOAD.findall(region)),
        "stores": len(STORE.findall(region)),
    }


def total(values):
    return sum(values.values())


def function_body(c_text, name):
    match = re.search(
        r"(?ms)^static\s+[^;{]+\b" + re.escape(name) +
        r"\([^;{]*\)\s*\{\n(.*?)^\}",
        c_text,
    )
    if not match:
        raise RuntimeError(f"generated function {name} not found")
    return match.group(0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", required=True)
    args = parser.parse_args()
    fid = Path(args.fid).resolve()
    if not fid.is_file():
        print(f"om62: compiler not found: {fid}")
        return 2
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="om62-", dir=build))
    fixture = ROOT / "tests/tooling/om62_scalar_memory.fd"
    programs = [
        fixture,
        ROOT / "tests/bootstrap/test_vec_builtins.fd",
        ROOT / "tests/bootstrap/test_deref_assign_checked.fd",
        ROOT / "tests/bootstrap/test_zeroize_vec.fd",
        ROOT / "tests/bootstrap/test_fc19_zeroize_struct.fd",
    ]
    suffix = ".exe" if os.name == "nt" else ""
    before_all = after_all = 0
    fixture_texts = None
    try:
        for source in programs:
            if not source.is_file():
                raise RuntimeError(f"missing corpus program: {source}")
            outputs = []
            texts = []
            for debug in (True, False):
                mode = "memory" if debug else "promoted"
                exe = work / f"{source.stem}-{mode}{suffix}"
                argv = [fid, "ccompile"]
                if debug:
                    argv.append("-g")
                argv += [source, "-o", exe]
                require_ok(run(argv), f"ccompile {source.name} ({mode})")
                c_file = Path(str(exe) + ".c")
                if not c_file.is_file():
                    raise RuntimeError(f"missing generated C: {c_file}")
                texts.append(c_file.read_text(encoding="utf-8"))
                outputs.append(require_ok(run([exe], timeout=60), f"run {source.name} ({mode})"))
            if outputs[0] != outputs[1]:
                raise RuntimeError(f"output differs for {source.name}")
            before = counts(texts[0])
            after = counts(texts[1])
            if total(after) > total(before):
                raise RuntimeError(f"memory operations increased for {source.name}: {before} -> {after}")
            before_all += total(before)
            after_all += total(after)
            print(
                f"{source.name}: memory {total(before)} -> {total(after)} "
                f"(memset {before['memset']} -> {after['memset']}, "
                f"loads {before['loads']} -> {after['loads']}, "
                f"stores {before['stores']} -> {after['stores']}); output identical"
            )
            if source == fixture:
                fixture_texts = texts
        if before_all <= after_all or before_all == 0:
            raise RuntimeError(f"no aggregate memory-operation reduction: {before_all} -> {after_all}")
        memory_c, promoted_c = fixture_texts
        if total(counts(function_body(memory_c, "overwritten"), generated=False)) == 0:
            raise RuntimeError("fixture did not exercise memory-based overwritten stores")
        if total(counts(function_body(promoted_c, "overwritten"), generated=False)) != 0:
            raise RuntimeError("promoted overwritten function retained slot memory operations")
        sum_before = counts(function_body(memory_c, "sum"), generated=False)
        sum_after = counts(function_body(promoted_c, "sum"), generated=False)
        if sum_after["loads"] >= sum_before["loads"] or sum_after["stores"] >= sum_before["stores"]:
            raise RuntimeError(f"loop reloads/stores were not reduced: {sum_before} -> {sum_after}")
        for name in ("aliased", "wiped"):
            if total(counts(function_body(promoted_c, name), generated=False)) == 0:
                raise RuntimeError(f"{name} lost its required memory-based operations")
        reduction = 100.0 * (before_all - after_all) / before_all
        print(
            f"om62 scalar memory: PASS; aggregate {before_all} -> {after_all} "
            f"({reduction:.1f}% fewer); artifacts {work}"
        )
        return 0
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"om62: FAIL: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

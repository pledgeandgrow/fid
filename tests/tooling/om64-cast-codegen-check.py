#!/usr/bin/env python3
"""OM64: generated-C cast rules and off/on behavior differentials."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from c_wsl_common import ROOT, LinuxGcc, dump_c

UNIT = ROOT / "tests/tooling/om64_cast_codegen_unit.fd"
CHAIN_UNIT = ROOT / "tests/tooling/om170_conversion_chain_unit.fd"
CORPUS = [
    ROOT / "tests/bootstrap/test_same_width_int_cast.fd",
    ROOT / "tests/bootstrap/test_cn44_narrow_module_cast_ok.fd",
    ROOT / "tests/bootstrap/test_overflow_safe.fd",
    ROOT / "tests/tooling/cn73/div.fd",
]


def run(argv, *, env=None, timeout=180):
    environment = os.environ.copy()
    if env:
        environment.update(env)
    return subprocess.run(
        [str(x) for x in argv], cwd=ROOT, env=environment,
        text=True, encoding="utf-8", errors="replace", capture_output=True,
        timeout=timeout,
    )


def function_body(c_text):
    match = re.search(
        r"(?ms)^static[^\n]*\bom64_cast_probe\([^;{]*\)\s*\{.*?^\}",
        c_text,
    )
    if not match:
        raise RuntimeError("om64_cast_probe was not generated")
    return match.group(0)


def assignment(body, value):
    match = re.search(rf"(?m)^\s*{value} = ([^;]+);$", body)
    if not match:
        raise RuntimeError(f"missing assignment to {value}\n{body}")
    return match.group(1).strip()


def check_generated(off_text, on_text):
    off = function_body(off_text)
    on = function_body(on_text)
    failures = []
    for value in ("v1", "v2", "v3"):
        before = assignment(off, value)
        after = assignment(on, value)
        if after != "v0":
            failures.append(f"{value}: castsSame produced {after!r}, not a plain assignment")
        if before == "v0" or "int64_t" not in before:
            failures.append(f"{value}: baseline did not exercise an int64_t cast: {before!r}")
    for text, label in ((off, "off"), (on, "on")):
        narrow = assignment(text, "v4")
        extend = assignment(text, "v5")
        if narrow != "(int8_t)v0":
            failures.append(f"{label}: narrowing cast changed: {narrow!r}")
        if extend != "(int64_t)v4":
            failures.append(f"{label}: real extension cast changed: {extend!r}")
    return failures


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", required=True)
    parser.add_argument("--work")
    args = parser.parse_args()
    fid = Path(args.fid).resolve()
    if not fid.is_file():
        print(f"om64: compiler not found: {fid}")
        return 2
    work = Path(args.work).resolve() if args.work else Path(
        tempfile.mkdtemp(prefix="om64-", dir=ROOT / "build")
    )
    work.mkdir(parents=True, exist_ok=True)
    failures = []
    texts = {}
    for enabled in (False, True):
        label = "on" if enabled else "off"
        output = work / f"casts-{label}.c"
        env = {"FID_C_OUT": str(output)}
        if enabled:
            env["FID_C_ON"] = "castsame"
        else:
            env["FID_C_ON"] = ""
        built = run([fid, "run", UNIT], env=env)
        if built.returncode != 0 or not output.is_file():
            failures.append(f"unit {label}: {(built.stdout + built.stderr)[-3000:]}")
        else:
            texts[label] = output.read_text(encoding="utf-8")
    if len(texts) == 2:
        failures.extend(check_generated(texts["off"], texts["on"]))
        if not failures:
            print("ok: three same-C-type casts disappear; narrowing and extension remain")

    chain = run([fid, "run", CHAIN_UNIT])
    if chain.returncode != 0 or "om170 conversion-chain IR unit: PASS" not in chain.stdout:
        failures.append(f"conversion-chain unit: {(chain.stdout + chain.stderr)[-3000:]}")
    else:
        print("ok: semantics-preserving conversion chains canonicalize; mixed-sign chain remains")

    try:
        gcc = LinuxGcc()
    except RuntimeError as exc:
        print(f"om64: FAIL: {exc}")
        return 1
    for source in CORPUS:
        outcomes = []
        for enabled in (False, True):
            label = "on" if enabled else "off"
            stem = f"{source.stem}-{label}"
            c_file = work / f"{stem}.c"
            exe = work / stem
            env = {"FID_C_ON": "castsame" if enabled else ""}
            generated = dump_c(
                fid, source.relative_to(ROOT).as_posix(), c_file, env=env,
            )
            if generated.returncode != 0:
                failures.append(f"{source.name} {label} dump-c: {(generated.stdout + generated.stderr)[-2500:]}")
                outcomes.append(None)
                continue
            built = gcc.compile(c_file, exe)
            if built.returncode != 0:
                failures.append(f"{source.name} {label} GCC: {(built.stdout + built.stderr)[-2500:]}")
                outcomes.append(None)
                continue
            ran = gcc.execute(exe)
            outcomes.append((ran.returncode, ran.stdout.replace("\r", ""), ran.stderr.replace("\r", "")))
        if len(outcomes) == 2 and all(item is not None for item in outcomes):
            if outcomes[0] != outcomes[1]:
                failures.append(f"{source.name}: behavior differs: {outcomes[0]!r} != {outcomes[1]!r}")
            else:
                print(f"ok: {source.name}: stdout, stderr and status identical (status {outcomes[0][0]})")

    if failures:
        for failure in failures:
            print(f"FAIL {failure}", file=sys.stderr)
        print(f"om64: {len(failures)} failure(s); artifacts {work}", file=sys.stderr)
        return 1
    print(f"om64: PASS; generated-C assertions and {len(CORPUS)} differentials; artifacts {work}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

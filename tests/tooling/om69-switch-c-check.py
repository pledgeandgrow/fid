#!/usr/bin/env python3
"""OM69: direct C switches versus compare chains, with behavior and size."""
import argparse
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from c_wsl_common import ROOT, LinuxGcc, dump_c

CASES = [
    (ROOT / "tests/bootstrap/test_irswitch_match.fd", "p_small_user"),
    (ROOT / "tests/bootstrap/test_irswitch_narrow.fd", "digit"),
]


def function_body(c_text, name):
    match = re.search(
        r"(?ms)^static\s+[^;{]+\b" + re.escape(name) + r"\([^;{]*\)\s*\{\n(.*?)^\}",
        c_text,
    )
    if not match:
        raise RuntimeError(f"generated function {name} not found")
    return match.group(0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", required=True)
    parser.add_argument("--work")
    args = parser.parse_args()
    fid = Path(args.fid).resolve()
    if not fid.is_file():
        print(f"om69: compiler not found: {fid}")
        return 2
    work = Path(args.work).resolve() if args.work else Path(
        tempfile.mkdtemp(prefix="om69-", dir=ROOT / "build")
    )
    work.mkdir(parents=True, exist_ok=True)
    failures = []
    try:
        gcc = LinuxGcc()
    except RuntimeError as exc:
        print(f"om69: FAIL: {exc}")
        return 1

    for source, function in CASES:
        outcomes = {}
        sizes = {}
        for enabled in (False, True):
            label = "switch" if enabled else "chain"
            stem = f"{source.stem}-{label}"
            c_file = work / f"{stem}.c"
            exe = work / stem
            env = {} if enabled else {"FID_SWITCH": "off"}
            generated = dump_c(fid, source.relative_to(ROOT).as_posix(), c_file, env=env)
            if generated.returncode != 0:
                failures.append(f"{source.name} {label} dump-c: {(generated.stdout + generated.stderr)[-2500:]}")
                continue
            built = gcc.compile(c_file, exe, opt=2)
            if built.returncode != 0:
                failures.append(f"{source.name} {label} GCC: {(built.stdout + built.stderr)[-2500:]}")
                continue
            ran = gcc.execute(exe)
            outcomes[label] = (ran.returncode, ran.stdout.replace("\r", ""), ran.stderr.replace("\r", ""))
            sizes[label] = (c_file.stat().st_size, gcc.section(exe, ".text"))
            try:
                body = function_body(c_file.read_text(encoding="utf-8"), function)
                has_switch = re.search(r"\bswitch\s*\(", body) is not None
                if has_switch != enabled:
                    failures.append(f"{source.name} {function} {label}: direct C switch={has_switch}")
            except RuntimeError as exc:
                failures.append(str(exc))
        if len(outcomes) == 2:
            if outcomes["switch"] != outcomes["chain"]:
                failures.append(f"{source.name}: output/status differs: {outcomes}")
            elif outcomes["switch"][0] != 0:
                failures.append(f"{source.name}: both modes exited {outcomes['switch'][0]}")
            else:
                print(f"ok: {source.name}: switch and chain stdout/stderr/status identical")
        if len(sizes) == 2:
            print(
                f"{source.name}: C chain {sizes['chain'][0]} -> switch {sizes['switch'][0]} bytes; "
                f".text chain {sizes['chain'][1]} -> switch {sizes['switch'][1]}"
            )

    if failures:
        for failure in failures:
            print(f"FAIL {failure}", file=sys.stderr)
        print(f"om69: {len(failures)} failure(s); artifacts {work}", file=sys.stderr)
        return 1
    print(f"om69 C lane: PASS; direct switches, identical behavior and measured sizes; artifacts {work}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

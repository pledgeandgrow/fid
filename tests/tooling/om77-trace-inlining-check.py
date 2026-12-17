#!/usr/bin/env python3
"""OM73/OM77: elidable C frames and traces across C inlining choices."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
MODES = {
    "release-O2": [],
    "release-O3": ["--cc-opt", "3"],
    "unoptimized-O0": ["--cc-opt", "0"],
    "debug": ["-g"],
}


def run(argv, *, env=None, timeout=180):
    return subprocess.run(
        [str(x) for x in argv], cwd=ROOT, text=True, encoding="utf-8",
        errors="replace", capture_output=True, timeout=timeout, env=env,
    )


def marker(source, text):
    for number, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
        if text in line:
            return number
    raise RuntimeError(f"{source}: missing marker {text!r}")


def trace_error(result, source, function, panic_marker, call_marker, message):
    path = source.relative_to(ROOT).as_posix()
    panic_line = marker(source, panic_marker)
    call_line = marker(source, call_marker)
    err = result.stderr.replace("\r", "")
    expected = [
        f"Panic: {message}",
        f" at {path}:{panic_line} in {function}",
        f"    {function} at {path}:{panic_line}",
        f"    main at {path}:{call_line}",
    ]
    missing = [text for text in expected if text not in err]
    if result.returncode != 1 or result.stdout.replace("\r", "") != "start\n" or missing:
        return f"exit={result.returncode}, stdout={result.stdout!r}, missing={missing}\n{err[-4000:]}"
    return None


def function_text(c_text, name):
    match = re.search(rf"(?m)^static[^\n]*\b{re.escape(name)}\([^;]*$", c_text)
    if not match:
        raise RuntimeError(f"generated C has no function {name}")
    end = c_text.find("\n}\n", match.end())
    return c_text[match.start():end if end >= 0 else len(c_text)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", required=True)
    args = parser.parse_args()
    fid = Path(args.fid).resolve()
    if not fid.is_file():
        print(f"om77: compiler not found: {fid}")
        return 2
    work = Path(tempfile.mkdtemp(prefix="om77-", dir=ROOT / "build"))
    failures = []

    # OM73: a quiet leaf needs no logical frame under -g; a function that can
    # panic keeps one, and the documented escape hatch restores the leaf's.
    fixture = ROOT / "tests/tooling/om77_trace_inlining.fd"
    relative_fixture = fixture.relative_to(ROOT)
    generated = {}
    for label, extra_env in (("elided", {}), ("all", {"FID_C_LINE_ALL": "1"})):
        env = os.environ.copy()
        env.update(extra_env)
        exe = work / f"frames-{label}"
        result = run([fid, "ccompile", relative_fixture.as_posix(), "-g", "-o", exe], env=env)
        if result.returncode != 0:
            failures.append(f"debug C {label}: {(result.stdout + result.stderr)[-2000:]}")
            continue
        generated[label] = Path(str(exe) + ".c").read_text(encoding="utf-8")
    if len(generated) == 2:
        try:
            quiet_elided = function_text(generated["elided"], "om77_quiet_leaf")
            panic_elided = function_text(generated["elided"], "om77_inline_leaf")
            quiet_all = function_text(generated["all"], "om77_quiet_leaf")
            if "__p_trace_push" in quiet_elided:
                failures.append("OM73: quiet leaf still pushes a logical frame")
            if "__p_trace_push" not in panic_elided:
                failures.append("OM73: panicking function lost its logical frame")
            if "__p_trace_push" not in quiet_all:
                failures.append("OM73: FID_C_LINE_ALL=1 did not restore the leaf frame")
        except RuntimeError as exc:
            failures.append(f"OM73: {exc}")
        if not any(item.startswith("OM73:") for item in failures):
            print("ok: quiet leaf frame elided; panic frame retained; override restored")
        release_exe = work / "frames-release"
        release_c = run([fid, "ccompile", relative_fixture.as_posix(), "-o", release_exe])
        if release_c.returncode == 0:
            try:
                release_text = Path(str(release_exe) + ".c").read_text(encoding="utf-8")
                if "__p_trace_push" in function_text(release_text, "om77_inline_leaf"):
                    failures.append("OM73: release build added per-call logical frames")
                else:
                    print("ok: optimized release keeps zero per-call logical-frame bookkeeping")
                for name in ("om77_callback", "om77_apply"):
                    if not function_text(release_text, name).startswith("static P_NOINLINE "):
                        failures.append(f"OM77: indirect boundary {name} is not no-inline")
                for name in ("om77_quiet_leaf", "om77_inline_leaf"):
                    if function_text(release_text, name).startswith("static P_NOINLINE "):
                        failures.append(f"OM77: direct leaf {name} was unnecessarily blocked from inlining")
                if not any(item.startswith("OM77: indirect") or item.startswith("OM77: direct") for item in failures):
                    print("ok: indirect boundaries pinned; direct leaves remain inlineable")
            except RuntimeError as exc:
                failures.append(f"OM73 release: {exc}")
        else:
            failures.append(f"release C: {(release_c.stdout + release_c.stderr)[-2000:]}")

    cases = [
        ("cn73-ovf", ROOT / "tests/tooling/cn73/ovf.fd", "add", "// panic here", "// call here", "Integer overflow on addition"),
        ("cn73-index", ROOT / "tests/tooling/cn73/index.fd", "get", "// panic here", "// call here", "Vec index out of bounds"),
        ("cn73-call", ROOT / "tests/tooling/cn73/call.fd", "check", "// panic here", "// call here", "too big"),
        ("cn73-div", ROOT / "tests/tooling/cn73/div.fd", "d", "// panic here", "// call here", "Division by zero"),
        ("inline-callback", fixture, "om77_inline_leaf", "// panic here", "// main call here", "inline leaf failed"),
    ]
    for label, source, function, panic_marker, call_marker, message in cases:
        for mode, flags in MODES.items():
            exe = work / f"{label}-{mode}"
            built = run([fid, "ccompile", source.relative_to(ROOT).as_posix(), *flags, "-o", exe])
            if built.returncode != 0:
                failures.append(f"{label} {mode}: build failed\n{(built.stdout + built.stderr)[-3000:]}")
                continue
            result = run([exe])
            error = trace_error(result, source, function, panic_marker, call_marker, message)
            if error:
                failures.append(f"{label} {mode}: {error}")
            else:
                print(f"ok: {label} {mode}: exact panic and caller lines")

    # The callback case also checks both intermediate frames. They are
    # intentionally separate assertions so a correct leaf cannot hide a lost
    # callback or indirect caller.
    callback_line = marker(fixture, "// callback call here")
    apply_line = marker(fixture, "// indirect call here")
    for mode in MODES:
        result = run([work / f"inline-callback-{mode}"])
        err = result.stderr.replace("\r", "")
        for text in (
            f"    om77_callback at {relative_fixture.as_posix()}:{callback_line}",
            f"    om77_apply at {relative_fixture.as_posix()}:{apply_line}",
        ):
            if text not in err:
                failures.append(f"inline-callback {mode}: missing {text}\n{err[-3000:]}")
    if not any(item.startswith("inline-callback") for item in failures):
        print("ok: callback and indirect caller survive every C optimization mode")

    if failures:
        print("\nFAILURES:", file=sys.stderr)
        for failure in failures:
            print(f"- {failure}", file=sys.stderr)
        print(f"om73/om77: {len(failures)} failure group(s); artifacts {work}", file=sys.stderr)
        return 1
    print(f"om73/om77: PASS; {len(cases) * len(MODES)} optimized/unoptimized traces; artifacts {work}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

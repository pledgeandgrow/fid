#!/usr/bin/env python3
"""OM87: a Fides text profile affects C generation, independently of GCC PGO."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from c_wsl_common import ROOT, LinuxGcc, dump_c


def run(argv):
    return subprocess.run(
        [str(x) for x in argv], cwd=ROOT,
        text=True, encoding="utf-8", errors="replace", capture_output=True,
        timeout=180,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", required=True)
    parser.add_argument("--work")
    args = parser.parse_args()
    fid = Path(args.fid).resolve()
    if not fid.is_file():
        print(f"om87: compiler not found: {fid}")
        return 2
    work = Path(args.work).resolve() if args.work else Path(
        tempfile.mkdtemp(prefix="om87-", dir=ROOT / "build")
    )
    work.mkdir(parents=True, exist_ok=True)
    source = ROOT / "tests/bootstrap/test_pgo_block_profile.fd"
    profile = work / "run.prof"
    recorded = run([fid, "run", source.relative_to(ROOT).as_posix(), "--profile", profile])
    if recorded.returncode != 0 or not profile.is_file() or not profile.read_text(
        encoding="utf-8"
    ).startswith("fides-profile 2\n"):
        print(f"om87: profile recording failed:\n{(recorded.stdout + recorded.stderr)[-4000:]}")
        return 1
    try:
        gcc = LinuxGcc()
    except RuntimeError as exc:
        print(f"om87: FAIL: {exc}")
        return 1
    failures = []
    outcomes = {}
    hint_counts = {}
    for use_profile in (False, True):
        label = "profile" if use_profile else "plain"
        c_file = work / f"{label}.c"
        exe = work / label
        extra = ("--profile-use", str(profile)) if use_profile else ()
        generated = dump_c(fid, source.relative_to(ROOT).as_posix(), c_file, extra=extra)
        if generated.returncode != 0:
            failures.append(f"{label} dump-c: {(generated.stdout + generated.stderr)[-2500:]}")
            continue
        c_text = c_file.read_text(encoding="utf-8")
        hint_counts[label] = c_text.count("__builtin_expect(")
        built = gcc.compile(c_file, exe)
        if built.returncode != 0:
            failures.append(f"{label} GCC: {(built.stdout + built.stderr)[-2500:]}")
            continue
        ran = gcc.execute(exe)
        outcomes[label] = (ran.returncode, ran.stdout.replace("\r", ""), ran.stderr.replace("\r", ""))
    if len(outcomes) == 2 and outcomes["plain"] != outcomes["profile"]:
        failures.append(f"profile changed behavior: {outcomes}")
    if len(outcomes) == 2 and outcomes["profile"][0] == 0:
        print("ok: plain and Fides-profile C builds have identical stdout/stderr/status")
    if len(hint_counts) == 2:
        print(f"__builtin_expect occurrences: plain {hint_counts['plain']}, Fides profile {hint_counts['profile']}")
        if hint_counts["profile"] <= hint_counts["plain"]:
            failures.append("Fides profile did not add C branch hints")
    if failures:
        for failure in failures:
            print(f"FAIL {failure}", file=sys.stderr)
        return 1
    print(f"om87 C profile lane: PASS; artifacts {work}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

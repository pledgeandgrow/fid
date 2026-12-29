#!/usr/bin/env python3
"""OM118: one generated-C pruning contract on Windows x64 and Linux x86_64.

Each native target lane runs this driver against the same checked-in corpus.
A case passes only when every generated C function name equals its shared live
set (both missing and extra names fail) and the compiled executable's status,
stdout and stderr equal the checked-in behavior. Binary size is not consulted.

The self-test uses a fake in-memory compiler and mutations of its output. It
validates the contract and its failure modes without running Fides or a target
executable, and is not cross-platform runtime evidence.

--record rewrites each case's live set from what this compiler's C defines
(the behavior is still checked). Record on one target, then run the other
target without --record: it passes only if it produces the same set.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
TOOLING = ROOT / "tests" / "tooling"
CORPUS = TOOLING / "om118" / "corpus.json"
SCHEMA = "fides-om118-corpus/1"
TARGETS = {"x86_64-windows": ".exe", "x86_64-linux": ""}
NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# Generated definitions start in column zero. Prototypes end in ';' and do not
# match. Alternative platform bodies may repeat a name; a live set is a set.
C_HEAD = re.compile(
    r"(^|\n)([A-Za-z_][\w\s\*]*?)\s+([A-Za-z_]\w*)\s*"
    r"\(([^;{}]*)\)\s*\{"
)
C_KEYWORDS = {"if", "while", "for", "switch", "return", "sizeof", "catch"}


class ContractError(Exception):
    pass


def extract_live_functions(c_text: str) -> set[str]:
    """Extract definitions, not declarations or binary/string occurrences."""
    return {
        match.group(3)
        for match in C_HEAD.finditer(c_text.replace("\r\n", "\n"))
        if match.group(3) not in C_KEYWORDS
    }


def compare_live_functions(expected: set[str], actual: set[str]) -> list[str]:
    failures = []
    missing = sorted(expected - actual)
    extra = sorted(actual - expected)
    if missing:
        failures.append("missing live functions (%d): %s" %
                        (len(missing), ", ".join(missing)))
    if extra:
        failures.append("extra live functions (%d): %s" %
                        (len(extra), ", ".join(extra)))
    return failures


def normalize_output(data: bytes) -> str:
    # C stdout is text-mode on Windows. Only its CRLF transport spelling is
    # normalized; every other byte, including a missing final newline, matters.
    return data.decode("utf-8", errors="replace").replace("\r\n", "\n")


def compare_behavior(expected: dict[str, Any],
                     actual: dict[str, Any]) -> list[str]:
    failures = []
    for key in ("returncode", "stdout", "stderr"):
        if actual[key] != expected[key]:
            failures.append("%s differs: expected %r, got %r" %
                            (key, expected[key], actual[key]))
    return failures


def contained_path(base: Path, relative: str) -> Path:
    if not relative or Path(relative).is_absolute():
        raise ContractError("path must be relative and nonempty: %r" % relative)
    path = (base / relative).resolve()
    try:
        path.relative_to(base.resolve())
    except ValueError:
        raise ContractError("path escapes its contract root: %r" % relative)
    return path


def load_corpus(path: Path = CORPUS) -> list[dict[str, Any]]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ContractError("cannot read %s: %s" % (path, exc))
    if not isinstance(document, dict) or document.get("schema") != SCHEMA:
        raise ContractError("corpus schema must be %s" % SCHEMA)
    rows = document.get("cases")
    if not isinstance(rows, list) or not rows:
        raise ContractError("corpus must contain a nonempty cases array")
    cases = []
    names = set()
    for index, row in enumerate(rows):
        where = "case %d" % index
        if not isinstance(row, dict):
            raise ContractError(where + " is not an object")
        name = row.get("name")
        if not isinstance(name, str) or not NAME.match(name.replace("-", "_")):
            raise ContractError(where + " has an invalid name")
        if name in names:
            raise ContractError("duplicate case name: " + name)
        names.add(name)
        where = "case " + name
        source = contained_path(ROOT, row.get("source", ""))
        if not source.is_file():
            raise ContractError(where + " source does not exist: " + str(source))
        live_path = contained_path(TOOLING, row.get("live_set", ""))
        try:
            lines = live_path.read_text(encoding="utf-8").splitlines()
        except OSError as exc:
            raise ContractError(where + " live set: " + str(exc))
        if not lines or any(not NAME.match(line) for line in lines):
            raise ContractError(where + " live set is empty or has an invalid name")
        if lines != sorted(lines) or len(lines) != len(set(lines)):
            raise ContractError(where + " live set must be sorted and duplicate-free")
        if "main" not in lines:
            raise ContractError(where + " live set has no main root")
        behavior = row.get("behavior")
        if not isinstance(behavior, dict) or set(behavior) != {
                "returncode", "stdout", "stderr"}:
            raise ContractError(where + " behavior needs returncode/stdout/stderr")
        if (type(behavior["returncode"]) is not int or
                not isinstance(behavior["stdout"], str) or
                not isinstance(behavior["stderr"], str)):
            raise ContractError(where + " behavior has invalid value types")
        checked = dict(row)
        checked["source_path"] = source
        checked["live_path"] = live_path
        checked["expected_functions"] = set(lines)
        cases.append(checked)
    return cases


def native_target() -> str | None:
    machine = platform.machine().lower()
    if machine not in {"x86_64", "amd64"}:
        return None
    if os.name == "nt":
        return "x86_64-windows"
    if sys.platform.startswith("linux"):
        return "x86_64-linux"
    return None


def c_sidecar_candidates(executable: Path) -> tuple[Path, ...]:
    """Support both output.c and output.exe.c compiler conventions."""
    appended = Path(str(executable) + ".c")
    replaced = executable.with_suffix(".c") if executable.suffix else appended
    return tuple(dict.fromkeys((replaced, appended)))


def resolve_c_sidecar(executable: Path) -> Path:
    candidates = c_sidecar_candidates(executable)
    present = [path for path in candidates if path.is_file()]
    if not present:
        raise ContractError("generated C sidecar is missing (looked for %s)" %
                            ", ".join(str(path) for path in candidates))
    if len(present) > 1 and present[0].read_bytes() != present[1].read_bytes():
        raise ContractError("ambiguous stale generated C sidecars: %s" %
                            ", ".join(str(path) for path in present))
    return present[0]


def run_real(fid: Path, target: str, out: Path,
             cases: list[dict[str, Any]], record: bool = False) -> int:
    host_target = native_target()
    if host_target != target:
        print("FAIL OM118 requires native execution: host is %s, requested %s" %
              (host_target or "unsupported", target), file=sys.stderr)
        return 2
    if not fid.is_file():
        print("FAIL compiler not found: %s" % fid, file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    environment = os.environ.copy()
    environment.update({
        "FID_C_PRUNE": "1",
        "FID_C_REACH": "1",
        "FIDES_NO_CACHE": "1",
    })
    observations = []
    failure_count = 0
    for case in cases:
        name = case["name"]
        executable = out / (name + TARGETS[target])
        command = [
            str(fid), "ccompile", case["source"], "--target", target,
            "-o", str(executable),
        ]
        try:
            built = subprocess.run(
                command, cwd=ROOT, env=environment, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, timeout=300, check=False,
            )
        except subprocess.TimeoutExpired:
            print("FAIL %s: ccompile exceeded 300 seconds" % name, file=sys.stderr)
            failure_count += 1
            continue
        compile_log = out / (name + ".compile.log")
        compile_log.write_bytes(
            b"$ " + " ".join(command).encode() + b"\n" +
            built.stdout + built.stderr
        )
        if built.returncode != 0:
            print("FAIL %s: ccompile exited %d; see %s" %
                  (name, built.returncode, compile_log), file=sys.stderr)
            failure_count += 1
            continue
        try:
            c_file = resolve_c_sidecar(executable)
        except ContractError as exc:
            print("FAIL %s: %s" % (name, exc), file=sys.stderr)
            failure_count += 1
            continue
        actual_functions = extract_live_functions(c_file.read_text(encoding="utf-8"))
        if record:
            # this compiler's live set becomes the shared expectation; the
            # other target's lane has to produce the same one afterwards
            case["live_path"].write_text(
                "".join(name + "\n" for name in sorted(actual_functions)),
                encoding="utf-8", newline="\n")
            case["expected_functions"] = set(actual_functions)
        failures = compare_live_functions(case["expected_functions"], actual_functions)
        try:
            ran = subprocess.run(
                [str(executable)], cwd=ROOT, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, timeout=90, check=False,
            )
            actual_behavior = {
                "returncode": ran.returncode,
                "stdout": normalize_output(ran.stdout),
                "stderr": normalize_output(ran.stderr),
            }
            failures.extend(compare_behavior(case["behavior"], actual_behavior))
        except subprocess.TimeoutExpired:
            actual_behavior = None
            failures.append("executable exceeded 90 seconds")
        observations.append({
            "name": name,
            "live_functions": sorted(actual_functions),
            "behavior": actual_behavior,
        })
        if failures:
            failure_count += 1
            for failure in failures:
                print("FAIL %s: %s" % (name, failure), file=sys.stderr)
        else:
            print("ok   %s: %d live functions%s; exact behavior" %
                  (name, len(actual_functions), " recorded" if record else ""))
    result = {
        "schema": "fides-om118-observation/1",
        "target": target,
        "compiler": str(fid),
        "expected_corpus": str(CORPUS.relative_to(ROOT)).replace(os.sep, "/"),
        "cases": observations,
    }
    (out / "observation.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if failure_count:
        print("om118-corpus-check: FAILED %d/%d cases on %s" %
              (failure_count, len(cases), target), file=sys.stderr)
        return 1
    print("om118-corpus-check: PASS %d cases on %s against %s" %
          (len(cases), target, CORPUS.relative_to(ROOT)))
    return 0


def run_self_test(cases: list[dict[str, Any]]) -> int:
    sample_c = r"""
static int64_t prototype(int64_t value);
static int64_t live(int64_t value)
{
    return value;
}
static void duplicate(void) { }
static void duplicate(void) { }
int main(void) {
    if (live(1)) { return 0; }
    return 1;
}
"""
    extracted = extract_live_functions(sample_c)
    assert "prototype" not in extracted
    assert extracted == {"live", "duplicate", "main"}
    assert not compare_live_functions({"a", "b"}, {"a", "b"})
    assert "missing" in compare_live_functions({"a", "b"}, {"a"})[0]
    assert "extra" in compare_live_functions({"a"}, {"a", "b"})[0]

    # Windows fid writes hello.c for hello.exe; other versions/targets may
    # append .c instead. Both resolve, and conflicting stale files do not.
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="om118-selftest-", dir=build) as temp:
        work = Path(temp)
        windows_exe = work / "hello.exe"
        replaced = work / "hello.c"
        appended = work / "hello.exe.c"
        assert c_sidecar_candidates(windows_exe) == (replaced, appended)
        replaced.write_text("static void replaced(void) {}\n", encoding="utf-8")
        assert resolve_c_sidecar(windows_exe) == replaced
        replaced.unlink()
        appended.write_text("static void appended(void) {}\n", encoding="utf-8")
        assert resolve_c_sidecar(windows_exe) == appended
        replaced.write_text("static void stale(void) {}\n", encoding="utf-8")
        try:
            resolve_c_sidecar(windows_exe)
        except ContractError:
            pass
        else:
            raise AssertionError("conflicting sidecars were not rejected")
        linux_exe = work / "hello"
        linux_c = work / "hello.c"
        assert c_sidecar_candidates(linux_exe) == (linux_c,)
        assert resolve_c_sidecar(linux_exe) == linux_c
        replaced.unlink()
        appended.unlink()
        try:
            resolve_c_sidecar(windows_exe)
        except ContractError:
            pass
        else:
            raise AssertionError("missing sidecar was not rejected")

    # Fake compiler: synthesize C definitions and behavior from the contract.
    # The same extraction/comparison code used by real mode checks every case.
    for case in cases:
        expected = case["expected_functions"]
        fake_c = "".join("static void %s(void) {}\n" % name
                         for name in sorted(expected))
        actual = extract_live_functions(fake_c)
        assert not compare_live_functions(expected, actual), case["name"]
        assert not compare_behavior(case["behavior"], dict(case["behavior"]))

    first = cases[0]
    missing = set(first["expected_functions"])
    removed = sorted(missing)[0]
    missing.remove(removed)
    assert compare_live_functions(first["expected_functions"], missing)
    extra = set(first["expected_functions"])
    extra.add("om118_selftest_extra")
    assert compare_live_functions(first["expected_functions"], extra)
    for key, bad_value in (("returncode", 97),
                           ("stdout", "wrong output"),
                           ("stderr", "wrong error")):
        changed = dict(first["behavior"])
        changed[key] = bad_value
        assert compare_behavior(first["behavior"], changed), key
    assert normalize_output(b"a\r\nb") == "a\nb"
    assert normalize_output(b"a\rb") == "a\rb"
    print("om118 self-test: PASS extraction, portable sidecar naming, shared "
          "contract, fake compiler, missing/extra functions, and "
          "status/stdout/stderr mutations")
    print("om118 self-test: no Fides compiler or target executable was run; "
          "this is not cross-platform runtime evidence")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fid", default=os.environ.get("FID"),
                        help="self-hosted fid used by real mode")
    parser.add_argument("--target", choices=sorted(TARGETS),
                        default=os.environ.get("TARGET"))
    parser.add_argument("--out", help="artifact directory (default build/om118/<target>)")
    parser.add_argument("--self-test", action="store_true",
                        help="fast fake-compiler checks; does not execute corpus programs")
    parser.add_argument("--record", action="store_true",
                        help="rewrite each case's live set from this compiler's C (behavior is "
                             "still checked); the other target's lane must then match it")
    args = parser.parse_args()
    try:
        cases = load_corpus()
    except ContractError as exc:
        print("FAIL OM118 contract: %s" % exc, file=sys.stderr)
        return 2
    if args.self_test:
        return run_self_test(cases)
    if not args.fid or not args.target:
        parser.error("real mode requires --fid and --target (or FID and TARGET)")
    fid = Path(args.fid)
    if not fid.is_absolute():
        fid = ROOT / fid
    out = Path(args.out) if args.out else ROOT / "build" / "om118" / args.target
    if not out.is_absolute():
        out = ROOT / out
    return run_real(fid.resolve(), args.target, out.resolve(), cases, args.record)


if __name__ == "__main__":
    raise SystemExit(main())

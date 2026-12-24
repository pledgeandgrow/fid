#!/usr/bin/env python3
"""FC49: indexed typechecker lookups keep diagnostics and scale to 2,000 enums."""
from __future__ import annotations

import argparse
import re
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TC = ROOT / "compiler" / "typechecker.fd"


def run(fid: Path, source: Path) -> tuple[subprocess.CompletedProcess[str], float]:
    start = time.perf_counter()
    proc = subprocess.run(
        [str(fid), "check", str(source), "--time"],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=300,
    )
    return proc, time.perf_counter() - start


def diagnostics(output: str) -> str:
    """Discard progress, cache and timing text; retain every diagnostic."""
    lines = []
    for line in output.replace("\r\n", "\n").splitlines():
        if line.startswith(("[build]", "[prof]", "[time]")):
            continue
        line = re.sub(r"\(\d+(?:\.\d+)? ms\)", "(TIME)", line)
        if line:
            lines.append(line)
    return "\n".join(lines)


def typecheck_ms(output: str) -> float:
    match = re.search(r"^\[time\] typecheck: (\d+) ms$", output, re.MULTILINE)
    if not match:
        raise RuntimeError("missing [time] typecheck measurement")
    return float(match.group(1))


def enum_program(count: int) -> str:
    declarations = []
    calls = []
    for i in range(count):
        declarations.append(
            f"enum E{i} {{ A{i}, B{i}(i64) }}\n"
            f"fn use_e{i}(x: E{i}) -> i64 {{\n"
            f"    val y = E{i}::B{i}({i});\n"
            f"    match x {{\n"
            f"        E{i}::A{i} => {{ return 0; }}\n"
            f"        E{i}::B{i}(v) => {{ return v; }}\n"
            f"    }}\n"
            f"}}\n"
        )
        calls.append(f"    println(use_e{i}(E{i}::A{i}));")
    return "\n".join(declarations) + "\nfn main() {\n" + "\n".join(calls) + "\n}\n"


def static_checks() -> None:
    text = TC.read_text(encoding="utf-8")
    # Indexed lookups may scan only registrations not yet added to an index;
    # neither a compatibility lookup nor unique-variant resolution may restart
    # at the beginning of the complete enum table.
    actual = text.count("while ei < self.enum_variants.len()")
    assert actual == 2, f"unexpected enum-table loop count: {actual}"
    assert "var ei: i64 = self.ename_indexed;" in text
    assert "return TypeChecker_unique_variant_enum(self, variant);" in text
    assert "while self.variant_indexed < self.enum_variants.len()" in text
    assert "while mi < g_tc_must_use.len()" not in text
    assert "HashMap_contains(g_tc_must_use_set, callee)" in text
    assert "TypeChecker_enum_first2(self, resolved, enum_name)" in text
    assert "var funcs: Vec<Func> = Vec::new();" not in text


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", type=Path, required=True)
    parser.add_argument("--baseline-fid", type=Path)
    parser.add_argument("--small", type=int, default=200)
    parser.add_argument("--large", type=int, default=2000)
    parser.add_argument("--repeat", type=int, default=2)
    args = parser.parse_args()
    fid = args.fid.resolve()
    static_checks()

    diagnostic_tests = [
        ROOT / "tests/bootstrap/test_ev1_must_use.fd",
        ROOT / "tests/conformance/s11_must_use_warns_only.fd",
        ROOT / "tests/conformance/s6_unit_variant_without_enum_binds.fd",
        ROOT / "tests/conformance/s6_match_exhaustive_enum.fd",
        ROOT / "tests/bootstrap/test_literal_enum_fail.fd",
        ROOT / "tests/bootstrap/test_bg129_match_other_enum_fail.fd",
        ROOT / "tests/bootstrap/test_bg146_is_other_enum_variant_fail.fd",
        ROOT / "tests/bootstrap/test_bg372_dup_enum_fail.fd",
    ]
    for source in diagnostic_tests:
        proc, _ = run(fid, source)
        assert proc.returncode in (0, 1), f"{source.name}: fid check crashed\n{proc.stdout}"
        if args.baseline_fid:
            old, _ = run(args.baseline_fid.resolve(), source)
            assert old.returncode == proc.returncode, f"{source.name}: status changed"
            assert diagnostics(old.stdout) == diagnostics(proc.stdout), (
                f"{source.name}: diagnostics changed\n"
                f"OLD:\n{diagnostics(old.stdout)}\nNEW:\n{diagnostics(proc.stdout)}"
            )
    print(f"diagnostics: {len(diagnostic_tests)} programs identical")

    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fc49-", dir=build) as tmp:
        tmp_path = Path(tmp)
        sources = {}
        for count in (args.small, args.large):
            source = tmp_path / f"enums_{count}.fd"
            source.write_text(enum_program(count), encoding="utf-8", newline="\n")
            sources[count] = source
        timings = {}
        # Warm each program once, then retain the best measured typecheck.
        for count in (args.small, args.large):
            proc, _ = run(fid, sources[count])
            assert proc.returncode == 0, f"{count} enums: {proc.stdout}"
            samples = []
            for _ in range(args.repeat):
                proc, _ = run(fid, sources[count])
                assert proc.returncode == 0, f"{count} enums: {proc.stdout}"
                samples.append(typecheck_ms(proc.stdout))
            timings[count] = min(samples)
    normalized = timings[args.small] * args.large / args.small
    ratio = timings[args.large] / max(normalized, 1.0)
    print(
        f"fc49 scaling: {args.small} enums {timings[args.small]:.0f} ms; "
        f"{args.large} enums {timings[args.large]:.0f} ms; "
        f"linear-normalized ratio {ratio:.3f}"
    )
    assert ratio < 3.5, f"FC49 scaling ratio {ratio:.3f} is not below 3.5"
    print("fc49 typecheck indexes: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""OM93: build and check the optimization proof/validator matrix.

The inventory is read from the current compiler sources, not copied into the
report.  It includes every pass the pipeline descriptor can enable (including
opt-in passes), every native/pe_ir run-time switch, the rewrite-rule groups,
and the default C-output rewrites.  Each row names at least one acceptance
story required by OM93: semantic tests, IR/MIR verification, translation
validation, rule proof, or documented manual reasoning.

    python scripts/end_om93_matrix.py --write
    python scripts/end_om93_matrix.py --check
    python scripts/end_om93_matrix.py --self-test

--check also verifies that every evidence path still exists.  The report is an
inventory of evidence mechanisms, not a claim that every long validation run
is green; those runs have their own roadmap entries and CI verdicts.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = Path("docs/verification/optimization-validation.md")


@dataclass(frozen=True)
class Evidence:
    story: str
    command: str
    paths: tuple[str, ...]


@dataclass(frozen=True)
class Row:
    layer: str
    name: str
    evidence: Evidence


EVIDENCE = {
    "midend": Evidence(
        "IR verification and pass contracts; translation-validation story",
        "FID_VERIFY=each fid emit <test>; tests/tooling/om122-contract-check.py and tv-check.sh",
        ("compiler/irverify.fd", "compiler/tv.fd", "tests/tooling/om122-contract-check.py",
         "tests/tooling/fc24-verify-inject-check.sh", "tests/tooling/tv-check.sh"),
    ),
    "rules": Evidence(
        "rewrite-rule proof and per-rule semantic toggle matrix",
        "bash scripts/rules-smt.sh <fid>; tests/tooling/rl3-rules-off-check.sh",
        ("scripts/rules-smt.sh", "tests/tooling/rl3-rules-off-check.sh"),
    ),
    "egraph": Evidence(
        "targeted rule identities and output-equivalence matrix with each family off",
        "tests/tooling/rl3-rules-off-check.sh; NATIVE=1 bash scripts/pass-matrix.sh <target>",
        ("tests/tooling/rl3-rules-off-check.sh", "scripts/pass-matrix.sh", "compiler/egraph.fd"),
    ),
    "native": Evidence(
        "MIR/register-allocation/instruction-selection verification and semantic off matrix",
        "FID_VERIFY=1 fid emit <test> --target <target>; NATIVE=1 bash scripts/pass-matrix.sh <target>",
        ("compiler/nat_ir.fd", "compiler/nat_enc.fd", "scripts/pass-matrix.sh"),
    ),
    "pe": Evidence(
        "documented before/after reasoning, backend gates, and rebuilt-variant semantic comparison",
        "docs/verification/kill-switches.md; scripts/verify/variants.py toggle; tests/nattools/",
        ("docs/verification/kill-switches.md", "scripts/verify/variants.py", "tests/nattools"),
    ),
    "c": Evidence(
        "optimized/whole-C differential behavior and mode-corpus semantic comparison",
        "python scripts/fuzz/end_om92_c_fuzz.py; tests/tooling/om10-c-modes-bench.sh",
        ("scripts/fuzz/end_om92_c_fuzz.py", "tests/tooling/om10-c-modes-bench.sh"),
    ),
}

# Default C-output transformations which are not part of the IR pipeline.
# Keeping this list small and explicit is intentional: front-end checks and
# cache-only shortcuts are not optimizations covered by OM93.
C_PASSES = ("reach-prune", "section-gc", "decl-prune", "jumpthread", "boolcanon", "init-prune")


def source(root: Path, name: str) -> str:
    return (root / "compiler" / name).read_text(encoding="utf-8", errors="replace")


def section(text: str, start: str, end: str) -> str:
    try:
        return text.split(start, 1)[1].split(end, 1)[0]
    except IndexError:
        return ""


def names(pattern: str, text: str) -> set[str]:
    return set(re.findall(pattern, text))


def discover(root: Path = ROOT) -> list[Row]:
    compiler = "\n".join(p.read_text(encoding="utf-8", errors="replace")
                         for p in sorted((root / "compiler").glob("*.fd")))
    iropt = source(root, "iropt.fd")
    ime = source(root, "iropt_me.fd")
    found: dict[tuple[str, str], Row] = {}

    def add(layer: str, name: str) -> None:
        if not name or name in {"midend", "irocache"}:
            return
        found[(layer, name)] = Row(layer, name, EVIDENCE[layer])

    pipeline = section(iropt, "pub fn iropt_pipeline_passes", "pub fn iro_pass_invariants")
    for name in names(r'out\.push\("([a-zA-Z0-9_-]+)"\)', pipeline):
        add("midend", name)
    steps = section(ime, "pub fn ime_pipeline_steps", "pub fn ime_function_passes")
    for name in names(r'out\.push\("([a-zA-Z0-9_-]+)"\)', steps):
        add("midend", name)
    add("midend", "ssaexit")

    # Source-driven run-time switches cover backend passes not described by
    # explain --pipeline (which currently describes the mid-end and rewrites).
    for name in names(r'(?:ng_on|ru_on)\("([a-z0-9_]+)"\)', compiler):
        add("native", name)
    for name in names(r'eg_on\("([a-z0-9_]+)"\)', compiler):
        add("egraph", name)
    for name in names(r'eg_rule_named\(off,\s*"([a-z0-9_]+)"\)', compiler):
        if name != "all":
            add("egraph", "rule:" + name)
    for name in names(r'peir_on\("([a-z0-9_]+)"\)', compiler):
        add("pe", name)
    for name in names(r'const\s+(PEIR_[A-Z0-9_]+)\s*:\s*bool\s*=\s*true\s*;', source(root, "pe_ir.fd")):
        add("pe", name.lower())

    # Individual rules.fd entries share the SMT proof gate.  Keep one row per
    # rule so adding a rule without proof coverage changes the inventory.
    rules = source(root, "rules.fd")
    rule_texts = list(dict.fromkeys(re.findall(r'v\.push\(ru\("([^"]+)"', rules)))
    for i, text in enumerate(rule_texts):
        add("rules", f"{i}:{text}")
    for name in ("purecse", "readcse"):
        if name in compiler:
            add("rules", name)

    for name in C_PASSES:
        add("c", name)
    return [found[key] for key in sorted(found)]


def validate(rows: list[Row], root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    if not rows:
        errors.append("empty optimization inventory")
    seen: set[tuple[str, str]] = set()
    for row in rows:
        key = (row.layer, row.name)
        if key in seen:
            errors.append(f"duplicate row: {row.layer}/{row.name}")
        seen.add(key)
        if row.layer not in EVIDENCE:
            errors.append(f"no evidence story for {row.layer}/{row.name}")
            continue
        for rel in row.evidence.paths:
            if not (root / rel).exists():
                errors.append(f"{row.layer}/{row.name}: missing evidence path {rel}")
    for layer in ("midend", "rules", "egraph", "native", "pe", "c"):
        if not any(r.layer == layer for r in rows):
            errors.append(f"no {layer} rows discovered")
    return errors


def render(rows: list[Row]) -> str:
    lines = [
        "# Optimization proof and validator matrix (OM93)",
        "",
        "<!-- generated by scripts/end_om93_matrix.py; do not edit by hand -->",
        "",
        "This is the end-gate inventory of optimization passes and their correctness",
        "stories. It is generated from `compiler/*.fd`; a new pipeline pass or switch",
        "therefore changes `--check` instead of silently falling outside the matrix.",
        "Opt-in passes are included as well as defaults. Cache-only and diagnostic",
        "switches are excluded because they do not rewrite program semantics.",
        "",
        "The matrix records an available proof or validation mechanism per row. It",
        "does **not** replace the actual nightly/weekly run verdicts: VF4, VF6, VF7,",
        "RL3, RL11 and OM92 own those runs and their findings.",
        "",
        "| Layer | Pass or rule | Evidence story | Reproduce / gate |",
        "|---|---|---|---|",
    ]
    for row in rows:
        e = row.evidence
        name = row.name.replace("|", "\\|")
        lines.append(f"| {row.layer} | `{name}` | {e.story} | `{e.command}` |")
    lines += [
        "",
        "## Layer evidence and limits",
        "",
        "- **Mid-end:** `FID_VERIFY=each` checks the declared structural contract",
        "  after every pass; `fid explain --pipeline` exposes that contract.",
        "  `FID_VALIDATE=1` adds translation validation where a witness or random",
        "  execution check applies. Structural verification is not claimed to be",
        "  semantic equivalence; the semantic suites and mutation runs remain required.",
        "- **rules.fd:** individual rewrite rules are proved by `rules-smt.sh` and",
        "  exercised independently by the per-rule off matrix.",
        "- **E-graph and machine layer:** the rule families and backend switches have",
        "  output-equivalence matrices. `FID_VERIFY=1` additionally checks MIR,",
        "  register allocation and instruction selection; it does not prove every",
        "  machine-code transformation correct on every possible input.",
        "- **pe_ir:** each switch documents the optimized and conservative behavior.",
        "  Backend gates and rebuilt PEIR variants supply semantic checks. This is the",
        "  manual-reasoning-plus-testing branch of OM93, not a formal proof claim.",
        "- **C output:** whole versus optimized C behavior is compared on the fixed",
        "  corpus and by the differential fuzzer, including pass-mode attribution.",
        "",
        f"Inventory rows: **{len(rows)}**. Regenerate with",
        "`python scripts/end_om93_matrix.py --write`; CI uses `--check`.",
        "",
    ]
    return "\n".join(lines)


def self_test() -> int:
    rows = [
        Row("midend", "fold", EVIDENCE["midend"]),
        Row("rules", "0:x + 0 = x", EVIDENCE["rules"]),
        Row("egraph", "rule:fold", EVIDENCE["egraph"]),
        Row("native", "coalesce", EVIDENCE["native"]),
        Row("pe", "ra", EVIDENCE["pe"]),
        Row("c", "jumpthread", EVIDENCE["c"]),
    ]
    assert validate(rows) == []
    text = render(rows)
    assert "| midend | `fold` |" in text
    assert "Inventory rows: **6**" in text
    bad = validate(rows + [rows[0]])
    assert any("duplicate row" in e for e in bad)
    print("end-om93-matrix selftest: ok (render, evidence paths, duplicate rejection)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--report", default=str(REPORT))
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if args.check == args.write:
        ap.error("choose exactly one of --check or --write")
    rows = discover()
    errors = validate(rows)
    if errors:
        for error in errors:
            print("FAIL " + error)
        return 1
    text = render(rows)
    path = ROOT / args.report
    try:
        label = str(path.relative_to(ROOT))
    except ValueError:
        label = str(path)
    if args.write:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"end-om93-matrix: wrote {label} ({len(rows)} rows)")
        return 0
    try:
        current = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    except OSError:
        current = ""
    if current != text:
        print(f"FAIL {label} is stale; run python scripts/end_om93_matrix.py --write")
        return 1
    print(f"end-om93-matrix: ok ({len(rows)} passes/rules, all evidence paths present)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

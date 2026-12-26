#!/usr/bin/env python3
"""Offline CN20 release-driver and focused-regression acceptance checks."""
from __future__ import annotations

import ast
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
DRIVER_PATH = ROOT / "scripts/fuzz/cn20_release.py"
SPEC = importlib.util.spec_from_file_location("cn20_release", DRIVER_PATH)
assert SPEC is not None and SPEC.loader is not None
cn20_release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cn20_release)


def source(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def function_body(text: str, name: str) -> str:
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return ast.get_source_segment(text, node) or ""
    raise AssertionError(f"missing Python function {name}")


class CampaignVerdictTests(unittest.TestCase):
    def test_every_rejection_case(self) -> None:
        cases = (
            ("aborted", 86400, 86400.0, 1, [], True, "ABORTED"),
            ("finding", 86400, 86400.0, 1, ["seed 7"], False, "FINDINGS"),
            ("short smoke", 60, 60.0, 1, [], False, "SMOKE ONLY"),
            ("elapsed below request", 86400, 86399.999, 1, [], False, "INCOMPLETE"),
            ("no complete round", 86400, 86400.0, 0, [], False, "INCOMPLETE"),
        )
        for label, duration, elapsed, rounds, findings, aborted, message in cases:
            with self.subTest(label):
                complete, verdict = cn20_release.campaign_verdict(
                    duration, elapsed, rounds, findings, aborted)
                self.assertFalse(complete)
                self.assertIn("CN20 remains OPEN", verdict)
                self.assertIn(message, verdict)

    def test_clean_full_length_campaign(self) -> None:
        complete, verdict = cn20_release.campaign_verdict(86400, 86400.0, 1, [])
        self.assertTrue(complete)
        self.assertIn("CLEAN 24-HOUR RUN", verdict)

    def test_default_is_a_day_after_preflight(self) -> None:
        self.assertEqual(cn20_release.DAY, 86400)
        args = cn20_release.parse_args([])
        self.assertEqual(args.duration, 86400)
        self.assertIn("86400 seconds *after* preflight", cn20_release.__doc__)


class StaticRegressionTests(unittest.TestCase):
    def test_release_preflight_and_artifacts(self) -> None:
        text = source("scripts/fuzz/cn20_release.py")
        preflight = function_body(text, "preflight")
        campaign = function_body(text, "campaign")
        for anchor in (
            'if self.args.duration >= DAY:', '"release-fresh"',
            '"scripts/release-fresh.sh"', '"fuzz-preflight"',
            '"tests/tooling/cn20_fuzz_target.fd"', '"reduce-preflight"',
            '"CN20_REDUCE_KEEP"', '"ir-preflight"',
            '"scripts/fuzz/fuzz_ir.sh", "3"',
            '("fuzz_nightly", "fuzz_gen", "fuzz_triage")',
            '"ccompile"', 'sha256(self.fid)',
        ):
            self.assertIn(anchor, preflight)
        for anchor in (
            'RUN_TIMEOUT="180"', 'round_out = self.out / f"round-{number:06d}"',
            'OUT=str(round_out / "nightly")', 'OUT=str(round_out / "ir")',
            'args.seed + 1000000', 'summary.json', 'report.md',
        ):
            if anchor in ("summary.json", "report.md"):
                self.assertIn(anchor, text)
            else:
                self.assertIn(anchor, campaign)
        main = function_body(text, "main")
        self.assertIn("output directory is not empty", main)
        self.assertIn("driver.preflight()", main)

    def test_timeout_parity_and_sanitizer_build_failures(self) -> None:
        nightly = source("tools/fuzz_nightly.fd")
        shell = source("scripts/fuzz/nightly.sh")
        self.assertIn('env_or("RUN_TIMEOUT", "180")', nightly)
        self.assertIn('RUN_TIMEOUT="${RUN_TIMEOUT:-180}"', shell)
        self.assertIn('val build_log: str = san_dir + "/" + name + ".build"', nightly)
        self.assertIn('if !b.started || b.timed_out || b.code != 0', nightly)
        self.assertIn('fl_print("sanitizer build finding: "', nightly)
        self.assertIn("status = 1;", nightly[nightly.index("sanitizer build finding:"):])
        self.assertIn('> "$SAN_DIR/$name.build" 2>&1', shell)
        self.assertIn('echo "sanitizer build finding: $f ($SAN_DIR/$name.build)"', shell)
        self.assertIn("status=1", shell[shell.index("sanitizer build finding:"):])

    def test_native_cwd_is_portable(self) -> None:
        text = source("tools/fuzz_lib.fd")
        cwd = text[text.index("pub fn fl_cwd()"):text.index("fn fl_split(")]
        self.assertIn("use os;", text)
        self.assertNotIn('fn getcwd(', text)
        self.assertIn("fl_cwd_cache = os_cwd();", cwd)
        self.assertIn('str_byte_at(fl_cwd_cache, 0) == 47', cwd)
        self.assertIn('str_byte_at(fl_cwd_cache, 2) == 47', cwd)
        self.assertIn('str_slice(fl_cwd_cache, 1, 2) + ":"', cwd)
        self.assertIn('str_replace(str_slice(fl_cwd_cache, 2, str_len(fl_cwd_cache)), "/", "\\\\")', cwd)

    def test_fuzz_coverage_refills_both_lists_in_place(self) -> None:
        text = source("compiler/compiler.fd")
        start = text.index("pub fn fuzz_cov_program(program: &mut Program)")
        end = text.index("fn fzc_refill_funcs", start)
        body = text[start:end]
        self.assertIn("2g.83", text[text.rfind("/// Instrument every function", 0, start):start])
        self.assertIn("fzc_refill_funcs(&mut program.funcs, funcs);", body)
        self.assertIn("fzc_refill_impls(&mut program.impls, impls);", body)
        self.assertNotIn("program.funcs =", body)
        self.assertNotIn("program.impls =", body)
        for name, ty in (("fzc_refill_funcs", "Func"), ("fzc_refill_impls", "ImplDef")):
            start = text.index(f"fn {name}(dst: &mut Vec<{ty}>")
            body = text[start:text.index("\n}", start) + 2]
            self.assertIn("dst.clear();", body)
            self.assertIn("dst.push(src.get(i));", body)

    def test_ir_artifacts_are_isolated(self) -> None:
        self.assertIn('OUT="${OUT:-build/fuzz-ir}"', source("scripts/fuzz/fuzz_ir.sh"))

    def test_focused_fixtures_cover_the_required_paths(self) -> None:
        coverage = source("tests/tooling/cn20_fuzz_cov.fd")
        self.assertIn("fn covered_branch", coverage)
        self.assertIn("impl Counter", coverage)
        self.assertIn("pub fn choose", coverage)
        self.assertIn("fn __fz_hit", coverage)
        self.assertIn("fn fuzz_cn20(data: Vec<u8>)", source("tests/tooling/cn20_fuzz_target.fd"))
        self.assertIn('panic("CN20_REDUCE_KEEP")', source("tests/tooling/cn20_reduce_input.fd"))


if __name__ == "__main__":
    unittest.main(verbosity=2)

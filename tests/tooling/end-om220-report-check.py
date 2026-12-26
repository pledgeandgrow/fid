#!/usr/bin/env python3
"""Offline acceptance and rejection tests for scripts/end_om220_report.py."""
from __future__ import annotations

import copy
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("end_om220_report", ROOT / "scripts/end_om220_report.py")
om220 = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = om220
assert SPEC.loader is not None
SPEC.loader.exec_module(om220)


def successful_row(benchmark: str, lane: str) -> dict:
    run = {
        "index": 0, "exit_code": 0, "timed_out": False, "wall_ms": 10.0,
        "peak_memory_kib": 100, "stdout": "expected\n", "stderr": "",
        "observed_output": "expected\n",
    }
    return {
        "benchmark": benchmark, "lane": lane, "status": "ok", "reason": None,
        "command": {"argv": ["fake"], "text": "fake"},
        "compile": {"exit_code": 0, "timed_out": False, "wall_ms": 20.0,
                    "peak_memory_kib": 200, "stdout": "", "stderr": ""},
        "binary": {"path": "fake.exe", "size_bytes": 1234, "sha256": "a" * 64},
        "correctness": {"expected_output": "expected\n", "all_outputs_match": True,
                        "all_exit_zero": True},
        "runs": [run],
        "summary": {"median_ms": 10.0, "min_ms": 10.0, "max_ms": 10.0,
                    "spread_pct": 0.0, "max_peak_memory_kib": 100},
    }


def document(platform: str) -> dict:
    return {
        "schema": om220.SCHEMA,
        "platform": {"id": platform, "system": "test", "release": "1",
                     "machine": "test", "python": "3"},
        "commit": "a" * 40, "dirty": False,
        "configuration": {"runs": 1},
        "toolchains": {
            "fides": {"status": "available", "sha256": "b" * 64, "path": "fid",
                      "version": "test", "reason": None},
        },
        "corpus": om220.corpus_metadata(list(om220.BENCHMARKS)),
        "rows": [successful_row(benchmark.name, lane)
                 for benchmark in om220.BENCHMARKS for lane in om220.LANES],
    }


def all_documents() -> dict:
    return {name: document(name) for name in (*om220.REQUIRED_PLATFORMS, *om220.OTHER_TIER_ONE)}


class ReportValidationTests(unittest.TestCase):
    def test_complete_fixture_has_no_blocker(self):
        self.assertEqual(om220.blockers(all_documents()), [])

    def test_missing_required_linux_is_rejected(self):
        docs = all_documents()
        del docs["linux-x86_64"]
        self.assertIn("linux-x86_64: no result document", om220.blockers(docs))

    def test_missing_other_tier_one_target_is_rejected(self):
        docs = all_documents()
        del docs["macos-arm64"]
        self.assertIn("macos-arm64: tier-one target not run in this report", om220.blockers(docs))

    def test_unavailable_zig_stays_explicit_and_blocks(self):
        docs = all_documents()
        row = docs["windows-x86_64"]["rows"][6]
        self.assertEqual(row["lane"], "zig-optimized")
        docs["windows-x86_64"]["rows"][6] = om220.unavailable_row(
            "hello", "zig-optimized", "zig: zig not found on PATH")
        problems = om220.blockers(docs)
        self.assertTrue(any("zig-optimized" in problem and "zig not found" in problem
                            for problem in problems))
        self.assertIsNone(docs["windows-x86_64"]["rows"][6]["summary"])

    def test_wrong_output_blocks_even_with_build_metrics(self):
        docs = all_documents()
        row = docs["linux-x86_64"]["rows"][0]
        row["status"] = "wrong-output"
        row["reason"] = "run 1 output differs from the fixed oracle"
        self.assertTrue(any("wrong-output" in problem for problem in om220.blockers(docs)))

    def test_success_without_binary_size_is_rejected(self):
        doc = document("windows-x86_64")
        doc["rows"][0]["binary"]["size_bytes"] = 0
        self.assertTrue(any("invalid binary size" in error for error in om220.validate_document(doc)))

    def test_negative_runtime_is_rejected(self):
        doc = document("windows-x86_64")
        doc["rows"][0]["summary"]["median_ms"] = -1.0
        self.assertTrue(any("invalid median_ms" in error for error in om220.validate_document(doc)))

    def test_non_finite_compile_time_is_rejected(self):
        doc = document("windows-x86_64")
        doc["rows"][0]["compile"]["wall_ms"] = float("nan")
        self.assertTrue(any("invalid compile wall time" in error for error in om220.validate_document(doc)))

    def test_duplicate_row_is_rejected(self):
        doc = document("windows-x86_64")
        doc["rows"].append(copy.deepcopy(doc["rows"][0]))
        self.assertTrue(any("duplicate" in error for error in om220.validate_document(doc)))

    def test_bad_source_hash_is_rejected(self):
        doc = document("windows-x86_64")
        doc["corpus"][0]["sources"]["fides"]["sha256"] = "not-a-sha256"
        self.assertTrue(any("invalid source hash" in error for error in om220.validate_document(doc)))

    def test_success_without_correctness_is_rejected(self):
        doc = document("windows-x86_64")
        doc["rows"][0]["correctness"]["all_outputs_match"] = False
        self.assertTrue(any("lacks correctness evidence" in error for error in om220.validate_document(doc)))

    def test_success_without_compile_memory_is_rejected(self):
        doc = document("windows-x86_64")
        doc["rows"][0]["compile"]["peak_memory_kib"] = None
        self.assertTrue(any("compile memory" in error for error in om220.validate_document(doc)))

    def test_success_without_runtime_memory_is_rejected(self):
        doc = document("windows-x86_64")
        doc["rows"][0]["runs"][0]["peak_memory_kib"] = None
        self.assertTrue(any("runtime sample has invalid memory" in error
                            for error in om220.validate_document(doc)))

    def test_success_with_missing_runtime_sample_is_rejected(self):
        doc = document("windows-x86_64")
        doc["configuration"]["runs"] = 2
        self.assertTrue(any("configured runtime samples" in error
                            for error in om220.validate_document(doc)))

    def test_unsupported_schema_is_rejected(self):
        doc = document("windows-x86_64")
        doc["schema"] = "future/99"
        self.assertEqual(om220.validate_document(doc), ["unsupported schema: 'future/99'"])

    def test_compiler_hash_mismatch_between_required_hosts_blocks(self):
        docs = all_documents()
        docs["linux-x86_64"]["toolchains"]["fides"]["sha256"] = "c" * 64
        self.assertIn("required platforms used different Fides compiler binaries", om220.blockers(docs))


class MeasurementTests(unittest.TestCase):
    def test_gnu_time_peak_is_parsed_and_bad_data_is_rejected(self):
        self.assertEqual(om220.parse_gnu_time_peak(
            "Elapsed: 1\n\tMaximum resident set size (kbytes): 20736\n"), 20736)
        self.assertIsNone(om220.parse_gnu_time_peak("Maximum resident set size (kbytes): nope\n"))
        self.assertIsNone(om220.parse_gnu_time_peak("no resource data\n"))

    def test_summary_has_median_spread_and_max_memory(self):
        runs = [{"wall_ms": 10.0, "peak_memory_kib": 100},
                {"wall_ms": 20.0, "peak_memory_kib": 140},
                {"wall_ms": 30.0, "peak_memory_kib": 120}]
        self.assertEqual(om220.summarize_runs(runs), {
            "median_ms": 20.0, "min_ms": 10.0, "max_ms": 30.0,
            "spread_pct": 100.0, "max_peak_memory_kib": 140,
        })

    def test_failed_build_is_not_run_or_timed(self):
        benchmark = om220.BENCHMARKS[0]
        tools = {
            "fides": {"status": "available", "path": "fake-fid", "reason": None},
            "c": {"status": "available", "path": "fake-cc", "reason": None},
            "rust": {"status": "available", "path": "fake-rust", "reason": None},
            "zig": {"status": "available", "path": "fake-zig", "reason": None},
        }

        def failed_measure(argv, **kwargs):
            return {"exit_code": 1, "timed_out": False, "wall_ms": 3.0,
                    "peak_memory_kib": 10, "stdout": "", "stderr": "deliberate failure"}

        with tempfile.TemporaryDirectory() as tmp:
            row = om220.execute_row(benchmark, "fides-native-optimized", "windows-x86_64",
                                    tools, Path(tmp), 3, 10, 10, failed_measure)
        self.assertEqual(row["status"], "build-failed")
        self.assertEqual(row["runs"], [])
        self.assertIsNone(row["summary"])

    def test_wrong_program_output_is_not_aggregated_as_performance(self):
        benchmark = om220.BENCHMARKS[0]
        tools = {
            "fides": {"status": "available", "path": "fake-fid", "reason": None},
            "c": {"status": "available", "path": "fake-cc", "reason": None},
            "rust": {"status": "available", "path": "fake-rust", "reason": None},
            "zig": {"status": "available", "path": "fake-zig", "reason": None},
        }

        def wrong_measure(argv, **kwargs):
            if "-o" in argv:
                Path(argv[argv.index("-o") + 1]).write_bytes(b"exe")
                return {"exit_code": 0, "timed_out": False, "wall_ms": 3.0,
                        "peak_memory_kib": 10, "stdout": "", "stderr": ""}
            return {"exit_code": 0, "timed_out": False, "wall_ms": 1.0,
                    "peak_memory_kib": 10, "stdout": "wrong\n", "stderr": ""}

        with tempfile.TemporaryDirectory() as tmp:
            row = om220.execute_row(benchmark, "fides-native-optimized", "windows-x86_64",
                                    tools, Path(tmp), 2, 10, 10, wrong_measure)
        self.assertEqual(row["status"], "wrong-output")
        self.assertFalse(row["correctness"]["all_outputs_match"])
        self.assertIsNone(row["summary"])

    def test_incomplete_render_contains_no_passing_claim(self):
        docs = all_documents()
        del docs["linux-x86_64"]
        text, problems = om220.render_report(docs, Path("unused"))
        self.assertIn("OM220 evidence verdict: INCOMPLETE", text)
        self.assertIn("linux-x86_64: no result document", problems)
        self.assertNotIn("OM220 evidence verdict: COMPLETE", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)

#!/usr/bin/env python3
"""Offline fixtures for CN100 parsing, missing-evidence and report behavior."""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("cons", Path(__file__).resolve().parents[2] / "scripts/cons_check.py")
cons = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = cons
assert SPEC.loader
SPEC.loader.exec_module(cons)
COMMIT = "a" * 40


def suite_file(kind="normal", counts=(10, 10)):
    title = "normal" if kind == "normal" else "expected-fail"
    p, t = counts
    return (f"=== Results ({title}) ===\nInterpreter: {p}/{t} passed\n"
            f"C Codegen: {p}/{t} matched\nPE Emitter: {p}/{t} matched\n")


class ConsTests(unittest.TestCase):
    def test_ci_requires_every_workflow_green_on_exact_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".github/workflows").mkdir(parents=True)
            (root / ".github/workflows/a.yml").write_text("name: a\n", encoding="utf-8")
            (root / ".github/workflows/b.yml").write_text("name: b\n", encoding="utf-8")
            data = {"workflow_runs": [{"path": ".github/workflows/a.yml", "head_sha": COMMIT,
                                       "id": 1, "status": "completed", "conclusion": "success"}]}
            checks = cons.ci_checks(data, root, COMMIT)
            self.assertTrue(checks[0].ok)
            self.assertFalse(checks[1].ok)
            self.assertIn("no run", checks[1].detail)
            data["workflow_runs"][0]["conclusion"] = "failure"
            self.assertFalse(cons.ci_checks(data, root, COMMIT)[0].ok)

    def test_wrong_commit_does_not_count_as_ci_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".github/workflows").mkdir(parents=True)
            (root / ".github/workflows/a.yml").write_text("name: a\n", encoding="utf-8")
            data = {"workflow_runs": [{"path": ".github/workflows/a.yml", "head_sha": "b" * 40,
                                       "status": "completed", "conclusion": "success"}]}
            self.assertFalse(cons.ci_checks(data, root, COMMIT)[0].ok)

    def test_suite_counts_and_missing_platforms(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for platform in ("Linux", "Windows"):
                d = root / platform
                d.mkdir(parents=True)
                (d / "normal.txt").write_text(suite_file(), encoding="utf-8")
                (d / "fail.txt").write_text(suite_file("fail", (9, 9)), encoding="utf-8")
            checks = cons.suite_checks(root)
            self.assertEqual(len(checks), 2)
            self.assertTrue(all(c.ok for c in checks))
            (root / "Windows/normal.txt").write_text(suite_file(counts=(8, 10)), encoding="utf-8")
            self.assertTrue(any(not c.ok and "Windows" in c.goal for c in cons.suite_checks(root)))
            (root / "Windows/fail.txt").unlink()
            self.assertTrue(any("missing expected-fail" in c.detail for c in cons.suite_checks(root)))

    def test_suite_missing_rows_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "result.txt"
            path.write_text("=== Results (normal) ===\nInterpreter: 1/1 passed\n", encoding="utf-8")
            _, errors = cons.suite_counts(path)
            self.assertGreaterEqual(len(errors), 5)

    def test_benchmark_requires_three_comparisons_and_reports_ratios(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing = cons.benchmark_checks(root)
            self.assertEqual(len(missing), 3)
            self.assertTrue(all(not c.ok for c in missing))
            for suite in ("core", "game", "work"):
                (root / f"compare-{suite}.json").write_text(json.dumps({"failures": 0, "cells": [
                    {"bench": "fib", "lang": "fides", "base_s": 1.0, "head_s": 1.1,
                     "change_pct": 10.0, "verdict": "same"}]}), encoding="utf-8")
            checks = cons.benchmark_checks(root)
            self.assertTrue(all(c.ok for c in checks))
            self.assertEqual(checks[0].evidence["ratios"][0]["ratio"], 1.1)
            data = json.loads((root / "compare-core.json").read_text(encoding="utf-8"))
            data["failures"] = 1
            (root / "compare-core.json").write_text(json.dumps(data), encoding="utf-8")
            self.assertFalse(cons.benchmark_checks(root)[0].ok)

    def test_placeholders_and_missing_documents_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in cons.DOCS:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("clean\n", encoding="utf-8")
            self.assertTrue(cons.placeholder_checks(root)[0].ok)
            (root / "README.md").write_text("@@VERSIONLINE@@\n", encoding="utf-8")
            self.assertFalse(cons.placeholder_checks(root)[0].ok)

    def test_report_marks_open_and_never_hides_it(self):
        checks = [cons.Check("CN3", False, "no run", {})]
        text = cons.markdown(checks, {"generated_utc": "now", "commit": COMMIT, "evidence_source": "fixture"})
        self.assertIn("1 open / 1 checks", text)
        self.assertIn("OPEN", text)


if __name__ == "__main__":
    unittest.main()

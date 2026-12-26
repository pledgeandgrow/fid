#!/usr/bin/env python3
"""Offline rejection tests for scripts/end_om95_budget.py."""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("om95", Path(__file__).resolve().parents[2] / "scripts/end_om95_budget.py")
om95 = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = om95
assert SPEC.loader
SPEC.loader.exec_module(om95)


def row(compile_ms=100, memory=1000, run_ms=100, size=1000, output="same"):
    return f"{compile_ms} {memory} {run_ms} {size} {output}"


class BudgetTests(unittest.TestCase):
    def rows(self, optimized):
        text = "p whole " + row() + "\n"
        for mode, values in zip(om95.MODES, optimized):
            text += f"p {mode} {values}\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "results.txt"
            path.write_text(text, encoding="utf-8")
            rows, errors = om95.parse(path)
        self.assertEqual(errors, [])
        return rows

    def test_unchanged_passes(self):
        failures = om95.evaluate(self.rows([row()] * 4)) + om95.fallback_errors()
        self.assertEqual(failures, [])

    def test_twenty_percent_boundary_passes(self):
        failures = om95.evaluate(self.rows([row(120)] * 4))
        self.assertEqual(failures, [])

    def test_unjustified_compile_regression_fails(self):
        failures = om95.evaluate(self.rows([row(121)] * 4))
        self.assertEqual(len([f for f in failures if "compile ms" in f]), 4)

    def test_memory_regression_fails(self):
        failures = om95.evaluate(self.rows([row(memory=1201)] * 4))
        self.assertEqual(len([f for f in failures if "cc peak KB" in f]), 4)

    def test_runtime_win_justifies_cost(self):
        self.assertEqual(om95.evaluate(self.rows([row(150, 1300, run_ms=90)] * 4)), [])

    def test_size_win_justifies_cost(self):
        self.assertEqual(om95.evaluate(self.rows([row(150, 1300, size=900)] * 4)), [])

    def test_dated_explanation_justifies_but_undated_does_not(self):
        explained = self.rows([row(150) + " # 2026-12-26: new range analysis"] * 4)
        self.assertEqual(om95.evaluate(explained), [])
        undated = self.rows([row(150) + " # new range analysis"] * 4)
        self.assertEqual(len(om95.evaluate(undated)), 4)

    def test_missing_wrong_and_malformed_rows_fail(self):
        rows = self.rows([row()] * 4)
        del rows[("p", "all")]
        self.assertTrue(any("missing all" in f for f in om95.evaluate(rows)))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "results.txt"
            path.write_text("p whole " + row() + "\np pruned 1 2 3 4 WRONG\np iropt nope\n", encoding="utf-8")
            _, errors = om95.parse(path)
        self.assertTrue(any("WRONG" in e for e in errors))
        self.assertTrue(any("expected 7 fields" in e for e in errors))

    def test_missing_optional_memory_is_rejected_when_other_side_has_it(self):
        rows = self.rows([row()] * 4)
        r = rows[("p", "all")]
        r.cc_peak_kb = None
        self.assertTrue(any("peak memory missing" in f for f in om95.evaluate(rows)))

    def test_fallback_ladder_is_mandatory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            (root / "scripts/build-units.sh").write_text("retry_opts=(-O0)\n", encoding="utf-8")
            self.assertGreaterEqual(len(om95.fallback_errors(root)), 2)


if __name__ == "__main__":
    unittest.main()

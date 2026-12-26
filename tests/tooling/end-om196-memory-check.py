#!/usr/bin/env python3
"""Offline tests for the OM196 hard-budget and attribution logic."""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("om196", Path(__file__).resolve().parents[2] / "scripts/end_om196_memory.py")
om196 = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = om196
assert SPEC.loader
SPEC.loader.exec_module(om196)


def measurement(mib, rc=0):
    return {"peak_kb": int(mib * 1024), "wall_ms": 1, "exit_code": rc}


def config(**kw):
    value = {"cap_mb": 8192, "limit_pct": 25, "floor_mb": 64, "passes": ["fold", "dce"]}
    value.update(kw)
    return value


def rows(base=1000, off=950, current=None):
    current = base if current is None else current
    return [{"pass": "base", "on": measurement(base), "off": None},
            {"pass": "fold", "on": measurement(current), "off": measurement(off)},
            {"pass": "dce", "on": measurement(base), "off": measurement(base)}]


class MemoryTests(unittest.TestCase):
    def test_source_discovers_real_passes(self):
        found = om196.discover_passes()
        self.assertIn("fold", found)
        self.assertIn("dce", found)
        self.assertGreater(len(found), 30)

    def test_normal_attribution_passes(self):
        self.assertEqual(om196.failures(config(), rows()), [])

    def test_total_cap_is_hard(self):
        bad = om196.failures(config(), rows(base=8193, off=8000, current=8193))
        self.assertTrue(any("exceeds 8192" in x for x in bad))

    def test_pass_cost_over_percentage_and_floor_fails(self):
        bad = om196.failures(config(), rows(current=1300, off=1000))
        self.assertTrue(any("fold adds" in x for x in bad))

    def test_small_absolute_delta_uses_floor(self):
        self.assertEqual(om196.failures(config(), rows(base=100, current=110, off=100)), [])

    def test_failed_and_missing_measurements_fail(self):
        broken = rows()
        broken[1]["off"] = measurement(1, rc=1)
        bad = om196.failures(config(), broken)
        self.assertTrue(any("fold off compile failed" in x for x in bad))
        self.assertTrue(any("missing dce" in x for x in om196.failures(config(), broken[:2])))

    def test_previous_baseline_growth_fails(self):
        previous = {"rows": rows(base=1000, current=1000, off=950)}
        bad = om196.failures(config(), rows(base=1300, current=1300, off=950), previous)
        self.assertTrue(any("total peak grew" in x for x in bad))

    def test_disabling_a_pass_that_increases_peak_is_not_a_regression(self):
        self.assertEqual(om196.failures(config(), rows(base=1000, current=950, off=1000)), [])


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""Portable VF17 tests for chaos.py's result judgment and helper protocol.

These tests inject results directly: no compiler, network, WSL, privileges or
real fault injection is needed.  Actual host/Linux chaos scenarios remain the
integration gates.
"""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("fides_chaos", ROOT / "scripts" / "verify" / "chaos.py")
chaos = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(chaos)


def capture(fn, *args):
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        result = fn(*args)
    return result, output.getvalue()


class ChaosJudgmentTest(unittest.TestCase):
    def setUp(self):
        self.strict = chaos.STRICT
        self.backend = chaos.BACKEND
        chaos.STRICT = False
        chaos.BACKEND = ""

    def tearDown(self):
        chaos.STRICT = self.strict
        chaos.BACKEND = self.backend

    def judge(self, name, result, expect):
        return capture(chaos.judge, name, result, expect)

    def test_ordinary_pass(self):
        result, output = self.judge("ordinary", (0, "none\n", "", 0.1),
                                    lambda rc, out, err: (rc == 0 and out == "none\n", "reported"))
        self.assertTrue(result[0])
        self.assertIn("PASS", output)

    def test_timeout_overrides_an_otherwise_true_predicate(self):
        result, output = self.judge("timeout", ("timeout", "", "", 3.0),
                                    lambda rc, out, err: (True, "unreachable"))
        self.assertFalse(result[0])
        self.assertIn("hung", output)

    def test_crash_overrides_an_otherwise_true_predicate(self):
        for result in ((1, "", "Access violation\n", 0.1),
                       (0xC0000409, "", "stack probe failed", 0.1)):
            with self.subTest(result=result):
                judged, output = self.judge("crash", result,
                                            lambda rc, out, err: (rc != 0, "nonzero is not enough"))
                self.assertFalse(judged[0])
                self.assertIn("crashed", output)

    def test_deliberate_stack_overflow_is_not_misclassified_as_a_crash(self):
        result, output = self.judge("stack exhaustion", (0xC0000409, "", "Stack overflow\n", 0.1),
                                    lambda rc, out, err: (rc != 0 and "Stack overflow" in err, "clean panic"))
        self.assertTrue(result[0])
        self.assertNotIn("crashed", output)

    def test_known_finding_strictness(self):
        result, output = self.judge("silent server", (1, "", "", 0.1),
                                    lambda rc, out, err: (False, "still hangs"))
        self.assertTrue(result[0])
        self.assertIn("OPEN C1", output)
        chaos.STRICT = True
        result, output = self.judge("silent server", (1, "", "", 0.1),
                                    lambda rc, out, err: (False, "still hangs"))
        self.assertFalse(result[0])
        self.assertIn("OPEN C1", output)

    def test_known_finding_that_passes_is_called_out(self):
        result, output = self.judge("silent server", (0, "status 0\n", "", 0.1),
                                    lambda rc, out, err: (True, "reported"))
        self.assertTrue(result[0])
        self.assertIn("C1 looks fixed", output)

    def test_backend_specific_known_finding(self):
        chaos.BACKEND = "emit"
        result, output = self.judge("argument past the last", (1, "", "", 0.1),
                                    lambda rc, out, err: (False, "bad arguments"))
        self.assertTrue(result[0])
        self.assertIn("OPEN C8", output)


class ChaosHelperProtocolTest(unittest.TestCase):
    def setUp(self):
        self.strict = chaos.STRICT
        self.backend = chaos.BACKEND
        chaos.STRICT = False
        chaos.BACKEND = "linux"

    def tearDown(self):
        chaos.STRICT = self.strict
        chaos.BACKEND = self.backend

    def test_valid_helper_result(self):
        line = "RESULT " + json.dumps({"name": "clock sleep", "ok": True, "why": "1.0 s", "secs": 1.25})
        results, output = capture(chaos.helper_results, "clock", line + "\n", "")
        self.assertEqual(len(results), 1)
        self.assertTrue(results[0][0])
        self.assertIn("PASS", output)

    def test_malformed_helper_results_fail_without_raising(self):
        lines = [
            "RESULT {",
            "RESULT []",
            "RESULT " + json.dumps({"ok": True, "why": "missing name", "secs": 0}),
            "RESULT " + json.dumps({"name": "bad bool", "ok": 1, "why": "not bool", "secs": 0}),
            "RESULT " + json.dumps({"name": "bad time", "ok": True, "why": "not time", "secs": "0"}),
        ]
        for line in lines:
            with self.subTest(line=line):
                results, output = capture(chaos.helper_results, "clock", line + "\n", "")
                self.assertEqual(len(results), 1)
                self.assertFalse(results[0][0])
                self.assertIn("malformed helper result", output)

    def test_missing_helper_result_is_a_failure(self):
        results, output = capture(chaos.helper_results, "partition", "helper diagnostic\n",
                                  "partition: helper stopped\n")
        self.assertEqual(results, [(False, "partition: no results")])
        self.assertIn("partition: helper stopped", output)
        self.assertIn("no results", output)


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""Offline tests for end_om92_c_fuzz.py; no Fides compiler is required."""

import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = importlib.util.spec_from_file_location(
    "end_om92_c_fuzz", os.path.join(HERE, "end_om92_c_fuzz.py"))
fuzz = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = fuzz
SPEC.loader.exec_module(fuzz)


def result(stage="run", rc=0, out="", err="", optimized=False, pass_off=""):
    return fuzz.ModeResult(stage=stage, returncode=rc, stdout=out, stderr=err,
                           optimized=optimized, pass_off=pass_off)


class EndOM92Tests(unittest.TestCase):
    def setUp(self):
        self.settings = fuzz.Settings(sys.executable, build_timeout=10, run_timeout=10)

    def test_mode_commands_and_environments_isolate_iropt(self):
        with mock.patch.dict(os.environ, {"FID_C_PRUNE": "1", "FID_IROPT_OFF": "old",
                                          "FID_IROPT_ON": "old2"}, clear=False):
            reference_cmd = fuzz.mode_command(self.settings, "in.fd", "ref.exe", False)
            optimized_cmd = fuzz.mode_command(self.settings, "in.fd", "opt.exe", True)
            reference_env = fuzz.mode_env(False)
            optimized_env = fuzz.mode_env(True, "gvn")
        self.assertNotIn("--iropt", reference_cmd)
        self.assertIn("--iropt", optimized_cmd)
        self.assertEqual(reference_cmd[reference_cmd.index("--cc-opt") + 1], "0")
        self.assertEqual(optimized_cmd[optimized_cmd.index("--cc-opt") + 1], "0")
        self.assertEqual(reference_env["FID_C_PRUNE"], "0")
        self.assertEqual(reference_env["FID_C_IROPT"], "0")
        self.assertNotIn("FID_IROPT_OFF", reference_env)
        self.assertNotIn("FID_IROPT_ON", reference_env)
        self.assertEqual(optimized_env["FID_C_IROPT"], "1")
        self.assertEqual(optimized_env["FID_IROPT_OFF"], "gvn")

    def test_subprocess_receives_mode_environment(self):
        with tempfile.TemporaryDirectory() as work:
            env = fuzz.mode_env(False)
            env["END_OM92_TEST_VALUE"] = "present"
            completed = fuzz._run(
                [sys.executable, "-c", "import os; print(os.environ['END_OM92_TEST_VALUE'])"],
                10, work, env)
        self.assertEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout.strip(), "present")

    def test_classification_and_behavior_oracle(self):
        self.assertEqual(fuzz.classify(result(out="1\n"), result(out="1\n", optimized=True)), "ok")
        self.assertEqual(fuzz.classify(result(out="1\n"), result(out="2\n", optimized=True)), "diff")
        self.assertEqual(fuzz.classify(result(rc=0), result(rc=1, optimized=True)), "diff")
        self.assertEqual(
            fuzz.classify(result(err="trace A"), result(err="trace B", optimized=True)),
            "ok", "stderr is retained but is not the behavioral oracle")
        self.assertEqual(fuzz.classify(result(stage="build-failed", rc=1), result()), "invalid")
        self.assertEqual(fuzz.classify(result(stage="run-timeout", rc=None), result()), "error")
        self.assertEqual(fuzz.classify(result(), result(stage="build-failed", rc=1,
                                                       optimized=True)), "diff")
        self.assertEqual(fuzz.classify(result(), result(stage="build-timeout", rc=None,
                                                       optimized=True)), "diff")

    def test_pass_attribution_and_failure_preserving_reduction(self):
        def fake(src, work, tag, settings, optimized, pass_off=""):
            with open(src, encoding="utf-8") as handle:
                source = handle.read()
            if not optimized and "var keep" not in source:
                return result(stage="build-failed", rc=1)
            if optimized and "var trigger" in source and pass_off != "fold":
                return result(out="wrong\n", optimized=True, pass_off=pass_off)
            return result(out="right\n", optimized=optimized, pass_off=pass_off)

        source = """fn main() -> i64 {
    var keep: i64 = 1;
    var noise: i64 = 2;
    var trigger: i64 = 3;
    println(keep);
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as work:
            evaluation = fuzz.evaluate(source, work, self.settings,
                                       passes=("fold", "dce"), runner=fake)
            self.assertEqual(evaluation.verdict, "diff")
            self.assertEqual(evaluation.pass_attribution,
                             {"fold": "masked", "dce": "reproduces"})
            reduced, ref, opt, steps = fuzz.reduce_failure(
                source, work, self.settings, evaluation, max_steps=30, runner=fake)
        self.assertGreater(steps, 0)
        self.assertIn("var keep", reduced)
        self.assertIn("var trigger", reduced)
        self.assertNotIn("var noise", reduced)
        self.assertEqual(fuzz.classify(ref, opt), "diff")
        self.assertEqual(fuzz.failure_signature(ref, opt),
                         fuzz.failure_signature(evaluation.reference, evaluation.optimized))

    def test_cli_rejects_missing_c_compiler_before_fuzzing(self):
        missing = os.path.join("definitely-missing", "end-om92-cc")
        with tempfile.TemporaryDirectory() as out, \
                mock.patch.dict(os.environ, {"CC": missing}, clear=False), \
                contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                fuzz.main(["--fid", sys.executable, "--count", "1", "--out", out])
        self.assertEqual(raised.exception.code, 2)
        self.assertFalse(os.path.exists(os.path.join(out, "summary.json")))

    def test_cli_keeps_reproducer_manifest_and_pass_modes(self):
        def fake(src, work, tag, settings, optimized, pass_off=""):
            if optimized and pass_off != "fold":
                return result(out="optimized\n", optimized=True, pass_off=pass_off)
            return result(out="whole\n", optimized=optimized, pass_off=pass_off)

        with tempfile.TemporaryDirectory() as out:
            stdout = io.StringIO()
            with mock.patch.object(fuzz, "execute_mode", fake), \
                    mock.patch.dict(os.environ, {"CC": sys.executable}, clear=False), \
                    contextlib.redirect_stdout(stdout):
                status = fuzz.main(["--fid", sys.executable, "--seed", "9", "--count", "1",
                                    "--out", out, "--passes", "fold,dce"])
            case = os.path.join(out, "failures", "9")
            for name in ("original.fd", "reference.out", "optimized.out",
                         "pass-off-fold.out", "pass-off-dce.out", "manifest.json", "repro.txt"):
                self.assertTrue(os.path.isfile(os.path.join(case, name)), name)
            with open(os.path.join(case, "manifest.json"), encoding="utf-8") as handle:
                manifest = json.load(handle)
            with open(os.path.join(out, "summary.json"), encoding="utf-8") as handle:
                summary = json.load(handle)
            self.assertEqual(status, 1)
            self.assertEqual(manifest["pass_attribution"],
                             {"fold": "masked", "dce": "reproduces"})
            self.assertEqual(summary["counts"], {"ok": 0, "diff": 1, "invalid": 0, "error": 0})
            self.assertIn("seed 9: diff", stdout.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)

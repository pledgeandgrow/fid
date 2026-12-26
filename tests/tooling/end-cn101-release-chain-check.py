#!/usr/bin/env python3
"""Offline fixture tests for CN101 release-chain evidence."""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("chain", Path(__file__).resolve().parents[2] / "scripts/release_chain.py")
chain = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = chain
assert SPEC.loader
SPEC.loader.exec_module(chain)


class ChainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.seed = self.root / "seed"
        self.compiler = self.root / "compiler"
        self.log = self.root / "fixpoint.log"
        self.seed.write_bytes(b"previous release seed")
        self.compiler.write_bytes(b"current release compiler")
        self.log.write_text("stage 1\nFIXPOINT OK: stage 2 and stage 3 emit identical C\n", encoding="utf-8")
        self.real_fid_version = chain.fid_version
        chain.fid_version = lambda path: (
            "fid 0.8.0 (test seed)" if Path(path).name == "seed" else "fid 0.9.0 (test compiler)")

    def tearDown(self):
        chain.fid_version = self.real_fid_version
        self.tmp.cleanup()

    def args(self):
        return argparse.Namespace(target="test-target", previous_tag="v0.8.0", current_tag="v0.9.0",
            source_commit="a" * 40, repository="example/fides", seed=self.seed,
            seed_url=self.seed.as_uri(), compiler=self.compiler, fixpoint_log=self.log,
            out=self.root / "package")

    def test_record_and_verify_package_and_local_hashes(self):
        evidence = chain.make_record(self.args())
        path = chain.write_package(evidence, self.log, self.root / "package")
        self.assertEqual(chain.verify_package(path, self.seed, self.compiler), [])
        loaded = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(loaded["seed"]["sha256"], chain.sha256(self.seed))
        self.assertEqual(loaded["compiler"]["sha256"], chain.sha256(self.compiler))

    def test_no_fixpoint_success_is_rejected(self):
        self.log.write_text("stage 1 finished\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "FIXPOINT OK"):
            chain.make_record(self.args())

    def test_tampered_log_and_compiler_are_rejected(self):
        evidence = chain.make_record(self.args())
        path = chain.write_package(evidence, self.log, self.root / "package")
        packaged_log = path.parent / evidence["fixpoint"]["file"]
        packaged_log.write_text("FIXPOINT OK but different\n", encoding="utf-8")
        self.assertTrue(any("log hash" in x for x in chain.verify_package(path)))
        # Restore the log to isolate the compiler check.
        packaged_log.write_bytes(self.log.read_bytes())
        wrong = self.root / "wrong"
        wrong.write_bytes(b"wrong compiler")
        self.assertTrue(any("compiler hash" in x for x in chain.verify_package(path, self.seed, wrong)))

    def test_missing_seed_and_truncated_commit_are_rejected(self):
        args = self.args()
        args.source_commit = "abc"
        with self.assertRaisesRegex(ValueError, "40-character"):
            chain.make_record(args)
        evidence = chain.make_record(self.args())
        del evidence["seed"]
        self.assertTrue(chain.validate(evidence))

    def test_wrong_seed_or_compiler_release_version_is_rejected(self):
        args = self.args()
        versions = chain.fid_version
        chain.fid_version = lambda path: "fid 0.8.7 (wrong previous release)"
        with self.assertRaisesRegex(ValueError, "seed version.*v0.8.0"):
            chain.make_record(args)
        chain.fid_version = versions
        evidence = chain.make_record(self.args())
        evidence["compiler"]["version"] = "fid 0.9.1 (wrong current release)"
        self.assertIn("compiler.version does not match current_tag", chain.validate(evidence))

    def test_chain_render_and_immutable_conflict(self):
        evidence = chain.make_record(self.args())
        path = chain.write_package(evidence, self.log, self.root / "package")
        args = argparse.Namespace(chain=self.root / "chain.jsonl", doc=self.root / "chain.md", evidence=[path])
        self.assertEqual(chain.merge(args), 0)
        self.assertIn("v0.9.0", args.doc.read_text(encoding="utf-8"))
        self.assertEqual(chain.merge(args), 0)  # identical duplicate is idempotent
        changed = dict(evidence)
        changed["source_commit"] = "b" * 40
        path.write_text(json.dumps(changed), encoding="utf-8")
        self.assertEqual(chain.merge(args), 1)


if __name__ == "__main__":
    unittest.main()

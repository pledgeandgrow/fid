#!/usr/bin/env python3
"""Focused offline tests for scripts/end_om93_matrix.py (OM93)."""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("end_om93_matrix", ROOT / "scripts/end_om93_matrix.py")
matrix = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
sys.modules[SPEC.name] = matrix
SPEC.loader.exec_module(matrix)


class MatrixTests(unittest.TestCase):
    def test_current_inventory_is_nonempty_and_layered(self):
        rows = matrix.discover()
        self.assertGreater(len(rows), 100)
        self.assertEqual(matrix.validate(rows), [])
        self.assertEqual({r.layer for r in rows},
                         {"midend", "rules", "egraph", "native", "pe", "c"})
        self.assertIn(("midend", "fold"), {(r.layer, r.name) for r in rows})
        self.assertIn(("pe", "ra"), {(r.layer, r.name) for r in rows})

    def test_missing_evidence_is_rejected(self):
        row = matrix.Row("midend", "fold", matrix.Evidence("test", "test", ("no/such/evidence",)))
        errors = matrix.validate([row], ROOT)
        self.assertTrue(any("missing evidence path" in e for e in errors))

    def test_stale_report_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "matrix.md"
            path.write_text("stale\n", encoding="utf-8")
            p = subprocess.run(
                [sys.executable, str(ROOT / "scripts/end_om93_matrix.py"), "--check",
                 "--report", str(path)],
                cwd=ROOT, text=True, capture_output=True)
            self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
            self.assertIn("is stale", p.stdout)

    def test_render_names_every_row(self):
        rows = matrix.discover()
        text = matrix.render(rows)
        for row in rows:
            self.assertIn(f"| {row.layer} | `{row.name.replace('|', chr(92) + '|')}` |", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)

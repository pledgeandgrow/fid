#!/usr/bin/env python3
"""Unit tests for the Fides abi3 generator (no compiler required)."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("fides_pyext", ROOT / "tools/fides_pyext.py")
pyext = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = pyext
SPEC.loader.exec_module(pyext)


class PyextTests(unittest.TestCase):
    def test_scalar_exports_and_gil(self):
        exports = pyext.parse_exports((ROOT / "tests/tooling/pyext_math.fd").read_text(encoding="utf-8"))
        self.assertEqual([e.name for e in exports], ["add", "halve", "positive", "greet", "fail"])
        c = pyext.generate_c("pyext_math", exports, "pyext_math.h")
        self.assertEqual(c.count("Py_BEGIN_ALLOW_THREADS"), 5)
        self.assertRegex(c, r'rc = fides_call\("add", FIDES_CAP_ALL, 2,\s+words, &result\);')
        self.assertIn('PyErr_Format(PyExc_RuntimeError, "pyext_math.fail: %s"', c)
        self.assertIn("fides_str_free(text);", c)
        self.assertIn("PyInit_pyext_math", c)
        self.assertIn("#define Py_LIMITED_ABI 0x03080000", c)

    def test_array_is_refused(self):
        with self.assertRaisesRegex(ValueError, "arrays require the buffer/DLPack bridge"):
            pyext.parse_exports('@export fn sum(x: Vec<f64>) -> f64 { return 0.0; }')

    def test_no_export_is_refused(self):
        with self.assertRaisesRegex(ValueError, "no @export"):
            pyext.parse_exports("fn main() -> i64 { return 0; }")

    def test_wheel_hashes_and_abi_tag(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "build") as raw:
            work = Path(raw)
            extension = work / "demo.abi3.so"
            extension.write_bytes(b"fides fixture")
            wheel = work / f"demo-0.0.0-{pyext._wheel_tag()}.whl"
            pyext.make_wheel(wheel, "demo", extension)
            with zipfile.ZipFile(wheel) as archive:
                names = archive.namelist()
                self.assertIn("demo.abi3.so", names)
                metadata = archive.read("demo-0.0.0.dist-info/WHEEL").decode()
                self.assertIn("Tag: cp38-abi3-", metadata)
                record = archive.read("demo-0.0.0.dist-info/RECORD").decode()
                self.assertIn("sha256=", record)
                self.assertIn("demo.abi3.so", record)


    def test_noncanonical_wheel_filename_is_refused(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "build") as raw:
            work = Path(raw)
            extension = work / "demo.abi3.so"
            extension.write_bytes(b"fides fixture")
            with self.assertRaisesRegex(ValueError, "wheel filename must be demo-0.0.0-cp38-abi3-"):
                pyext.make_wheel(work / "demo.whl", "demo", extension)



if __name__ == "__main__":
    unittest.main()

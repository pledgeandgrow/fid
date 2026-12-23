from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "python" / "fides-export" / "src"))

from fides import exporter


class FakeTensor:
    def __init__(self, shape=(2, 3), dtype="torch.float32"):
        self.shape = shape
        self.dtype = dtype


class FakeModule:
    training = True

    def eval(self):
        self.training = False

    def train(self, mode=True):
        self.training = mode


class FakeTorch:
    Tensor = FakeTensor
    __version__ = "2.6.test"

    def __init__(self):
        self.export_calls = []
        self.onnx_calls = []
        self.export = type("ExportNamespace", (), {})()
        self.export.export = self._export
        self.onnx = type("OnnxNamespace", (), {})()
        self.onnx.export = self._onnx

    def _export(self, module, args, kwargs, strict):
        self.export_calls.append((module, args, kwargs, strict))
        return object()

    def _onnx(self, exported, args, path, opset_version, dynamo):
        self.onnx_calls.append((exported, args, opset_version, dynamo))
        Path(path).write_bytes(b"onnx fixture")


class ExporterTests(unittest.TestCase):
    def test_argument_forms(self):
        one = FakeTensor()
        two = FakeTensor()
        self.assertEqual(exporter._arguments(one), ((one,), {}))
        self.assertEqual(exporter._arguments([one, two]), ((one, two), {}))
        self.assertEqual(exporter._arguments({"x": one}), ((), {"x": one}))

    def test_model_name(self):
        self.assertEqual(exporter._model_name(FakeModule(), None), "FakeModule")
        self.assertEqual(exporter._model_name(FakeModule(), "my-model 2"), "MyModel2")
        with self.assertRaises(exporter.ExportError):
            exporter._model_name(FakeModule(), "123")

    def test_export_writes_complete_directory_and_restores_mode(self):
        fake = FakeTorch()
        module = FakeModule()

        def convert(fid, writer, onnx, source, weights, name, weights_reference=None):
            self.assertEqual(name, "Demo")
            self.assertEqual(weights_reference, Path(temporary).resolve() / "model.safetensors")
            source.write_text("model Demo {}\n", encoding="utf-8")
            weights.write_bytes(b"weights")

        with tempfile.TemporaryDirectory() as temporary, mock.patch.dict(sys.modules, {"torch": fake}), \
                mock.patch.object(exporter, "_find_executable", return_value="fid"), \
                mock.patch.object(exporter, "_find_writer", return_value=Path("onnx2fd.fd")), \
                mock.patch.object(exporter, "_convert", side_effect=convert):
            result = exporter.export(module, (FakeTensor(),), temporary, name="demo")

            self.assertTrue(module.training)
            self.assertEqual(len(fake.export_calls), 1)
            self.assertEqual(fake.onnx_calls[0][1], ())
            self.assertTrue(fake.onnx_calls[0][3])
            for path in (result.source, result.weights, result.onnx, result.config):
                self.assertTrue(path.is_file(), path)
            config = json.loads(result.config.read_text(encoding="utf-8"))
            self.assertEqual(config["trace"], "torch.export")
            self.assertEqual(config["name"], "Demo")
            self.assertEqual(config["inputs"][0]["shape"], [2, 3])
            self.assertEqual(config["inputs"][0]["dtype"], "float32")

    def test_conversion_failure_leaves_no_partial_model(self):
        fake = FakeTorch()
        with tempfile.TemporaryDirectory() as temporary, mock.patch.dict(sys.modules, {"torch": fake}), \
                mock.patch.object(exporter, "_find_executable", return_value="fid"), \
                mock.patch.object(exporter, "_find_writer", return_value=Path("onnx2fd.fd")), \
                mock.patch.object(exporter, "_convert", side_effect=exporter.ExportError("bad graph")):
            with self.assertRaisesRegex(exporter.ExportError, "bad graph"):
                exporter.export(FakeModule(), FakeTensor(), temporary)
            self.assertEqual(list(Path(temporary).iterdir()), [])

    def test_convert_invokes_ai30_with_library_mode(self):
        commands = []

        def run(command, text, capture_output, check):
            commands.append(command)
            Path(command[4]).write_text("model Exported {}", encoding="utf-8")
            Path(command[5]).write_bytes(b"weights")
            return type("Result", (), {"returncode": 0, "stdout": "", "stderr": ""})()

        with tempfile.TemporaryDirectory() as temporary, mock.patch.object(exporter.subprocess, "run", side_effect=run):
            root = Path(temporary)
            exporter._convert(
                "fid", root / "writer.fd", root / "model.onnx", root / "model.fd",
                root / "model.safetensors", "Exported", weights_reference=root / "public.safetensors"
            )
        self.assertEqual(commands[0][1:3], ["run", str(Path(temporary) / "writer.fd")])
        self.assertEqual(commands[0][6:], ["--lib", "--name", "Exported", "--weights-path", str(Path(temporary) / "public.safetensors")])

    def test_convert_names_tool_error(self):
        result = type("Result", (), {"returncode": 3, "stdout": "", "stderr": "refused: Custom"})()
        with tempfile.TemporaryDirectory() as temporary, mock.patch.object(exporter.subprocess, "run", return_value=result):
            root = Path(temporary)
            with self.assertRaisesRegex(exporter.ExportError, "refused: Custom"):
                exporter._convert("fid", root / "writer.fd", root / "m.onnx", root / "m.fd", root / "m.safetensors", "M")

    def test_writer_discovery_uses_source_tree(self):
        with mock.patch.dict(os.environ, {"FIDES_ONNX2FD": str(ROOT / "tools" / "onnx2fd.fd")}):
            self.assertEqual(exporter._find_writer(None), ROOT / "tools" / "onnx2fd.fd")


if __name__ == "__main__":
    unittest.main()

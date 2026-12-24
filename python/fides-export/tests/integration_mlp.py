"""Real PyTorch/AI30 integration check; run with the package and torch installed."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import struct
import subprocess
import tempfile

import torch

import fides


ROOT = Path(__file__).resolve().parents[3]


def fides_string(path: Path) -> str:
    return json.dumps(str(path.resolve()))


def outputs(text: str) -> list[float]:
    lines = text.splitlines()
    values: list[float] = []
    reading = False
    for line in lines:
        if line.startswith("output actual "):
            reading = True
        elif line.startswith("output "):
            reading = False
        elif reading:
            values.append(struct.unpack(">d", bytes.fromhex(line))[0])
    return values


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", default="release/fid.exe")
    parser.add_argument("--converter", help="native onnx2fd executable (otherwise use FIDES_ONNX2FD_NATIVE or discovery)")
    args = parser.parse_args()
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ai31-integration-", dir=ROOT / "build") as temporary:
        directory = Path(temporary)
        torch.manual_seed(20261223)
        model = torch.nn.Sequential(
            torch.nn.Linear(3, 4), torch.nn.ReLU(), torch.nn.Linear(4, 2)
        ).eval()
        sample = torch.randn(2, 3)
        result = fides.export(model, (sample,), directory / "model", fid=args.fid, converter=args.converter)
        source = result.source.read_text(encoding="utf-8")
        assert ".fides-export-" not in source, "temporary staging path leaked into model.fd"

        inputs = torch.randn(20, 2, 3)
        expected = model(inputs).detach().numpy().reshape(-1)
        runner = [
            source,
            "\nfn main() -> i64 {",
            f"    var m: Sequential = sequential_load({fides_string(result.weights)});",
            "    val sh: Vec<i64> = og_parse_ints(\"2 3\");",
        ]
        for case in range(20):
            runner.append(f"    var x{case}: RTen = RTen {{ shape: sh.clone(), data: Vec::new() }};")
            for value in inputs[case].detach().numpy().reshape(-1):
                runner.append(f"    x{case}.data.push({float(value)!r});")
            runner.append(f"    val out{case}: Vec<RTen> = m.forward(&x{case});")
            runner.append(f"    og_print(\"actual\", &out{case}.get(0));")
        runner.extend(("    return 0;", "}"))
        runner_path = directory / "runner.fd"
        runner_path.write_text("\n".join(runner) + "\n", encoding="utf-8")
        completed = subprocess.run(
            [str((ROOT / args.fid).resolve()), "run", str(runner_path)],
            cwd=ROOT, text=True, capture_output=True, check=False,
        )
        if completed.returncode:
            raise RuntimeError(completed.stdout + completed.stderr)
        actual = outputs(completed.stdout)
        assert len(actual) == len(expected), (len(actual), len(expected), completed.stdout)
        worst = max(abs(a - float(e)) for a, e in zip(actual, expected))
        assert worst <= 1e-4, worst
        print(f"PASS AI31 real MLP: 20 inputs, max error {worst:.3g}")


if __name__ == "__main__":
    main()

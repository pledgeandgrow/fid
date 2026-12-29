"""AI31 real PyTorch comparisons for CNN, ResNet-18 and transformer blocks."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
from typing import Callable

import torch

import fides


ROOT = Path(__file__).resolve().parents[3]

# Part of every generated runner: the inputs as one text file of floats.
READ_INPUTS = """\
/// The comparison's inputs: a text file of space-separated floats.
fn read_inputs(path: str) -> Vec<f64> {
    val text: str = read_file(path) ?? "";
    val parts: Vec<str> = str_split_char(text, 32);
    var out: Vec<f64> = Vec::new();
    var i: i64 = 0;
    while i < parts.len() {
        if str_len(parts.get(i)) > 0 {
            out.push(str_parse_float(parts.get(i)));
        }
        i = i + 1;
    }
    return out;
}
"""


class Encoder(torch.nn.Module):
    """A small two-headed post-norm transformer encoder block."""

    def __init__(self) -> None:
        super().__init__()
        self.q = torch.nn.Linear(16, 16)
        self.k = torch.nn.Linear(16, 16)
        self.v = torch.nn.Linear(16, 16)
        self.o = torch.nn.Linear(16, 16)
        self.ln1 = torch.nn.LayerNorm(16)
        self.ff1 = torch.nn.Linear(16, 32)
        self.ff2 = torch.nn.Linear(32, 16)
        self.ln2 = torch.nn.LayerNorm(16)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        b, t, d = x.shape
        q = self.q(x).reshape(b, t, 2, 8).transpose(1, 2)
        k = self.k(x).reshape(b, t, 2, 8).transpose(1, 2)
        v = self.v(x).reshape(b, t, 2, 8).transpose(1, 2)
        a = torch.softmax(q @ k.transpose(-1, -2) / 8**0.5, dim=-1)
        h = (a @ v).transpose(1, 2).reshape(b, t, d)
        x = self.ln1(x + self.o(h))
        return self.ln2(x + self.ff2(torch.nn.functional.gelu(self.ff1(x))))


class GPT2Block(torch.nn.Module):
    """One pre-norm GPT-2 block with causal attention and a GELU MLP."""

    def __init__(self, dm: int = 16, nh: int = 2) -> None:
        super().__init__()
        self.nh = nh
        self.ln1 = torch.nn.LayerNorm(dm)
        self.qkv = torch.nn.Linear(dm, 3 * dm)
        self.proj = torch.nn.Linear(dm, dm)
        self.ln2 = torch.nn.LayerNorm(dm)
        self.fc = torch.nn.Linear(dm, 4 * dm)
        self.out = torch.nn.Linear(4 * dm, dm)

    def forward(self, x: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        b, length, dm = x.shape
        h = self.ln1(x)
        qkv = self.qkv(h).reshape(b, length, 3, self.nh, dm // self.nh).permute(2, 0, 3, 1, 4)
        q, k, v = qkv[0], qkv[1], qkv[2]
        attention = torch.matmul(q, k.transpose(-1, -2)) / (dm // self.nh) ** 0.5 + mask
        attention = torch.softmax(attention, dim=-1)
        h = torch.matmul(attention, v).permute(0, 2, 1, 3).reshape(b, length, dm)
        x = x + self.proj(h)
        return x + self.out(torch.nn.functional.gelu(self.fc(self.ln2(x))))


class BasicBlock(torch.nn.Module):
    expansion = 1

    def __init__(self, in_planes: int, planes: int, stride: int = 1) -> None:
        super().__init__()
        self.conv1 = torch.nn.Conv2d(in_planes, planes, 3, stride=stride, padding=1, bias=False)
        self.bn1 = torch.nn.BatchNorm2d(planes)
        self.conv2 = torch.nn.Conv2d(planes, planes, 3, padding=1, bias=False)
        self.bn2 = torch.nn.BatchNorm2d(planes)
        self.downsample = torch.nn.Sequential()
        if stride != 1 or in_planes != planes:
            self.downsample = torch.nn.Sequential(
                torch.nn.Conv2d(in_planes, planes, 1, stride=stride, bias=False),
                torch.nn.BatchNorm2d(planes),
            )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out = torch.relu(self.bn1(self.conv1(x)))
        out = self.bn2(self.conv2(out))
        out += self.downsample(x)
        return torch.relu(out)


class ResNet18(torch.nn.Module):
    """The standard 18-layer ResNet, with a 32x32-friendly input stem."""

    def __init__(self) -> None:
        super().__init__()
        self.in_planes = 64
        self.conv1 = torch.nn.Conv2d(3, 64, 3, padding=1, bias=False)
        self.bn1 = torch.nn.BatchNorm2d(64)
        self.layer1 = self._make_layer(64, 2, 1)
        self.layer2 = self._make_layer(128, 2, 2)
        self.layer3 = self._make_layer(256, 2, 2)
        self.layer4 = self._make_layer(512, 2, 2)
        self.linear = torch.nn.Linear(512, 10)

    def _make_layer(self, planes: int, blocks: int, stride: int) -> torch.nn.Sequential:
        strides = [stride] + [1] * (blocks - 1)
        layers = []
        for stride in strides:
            layers.append(BasicBlock(self.in_planes, planes, stride))
            self.in_planes = planes
        return torch.nn.Sequential(*layers)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out = torch.relu(self.bn1(self.conv1(x)))
        out = self.layer1(out)
        out = self.layer2(out)
        out = self.layer3(out)
        out = self.layer4(out)
        out = torch.nn.functional.adaptive_avg_pool2d(out, 1)
        out = torch.flatten(out, 1)
        return self.linear(out)


def cnn() -> tuple[torch.nn.Module, tuple[torch.Tensor, ...]]:
    model = torch.nn.Sequential(
        torch.nn.Conv2d(1, 4, 3, padding=1),
        torch.nn.BatchNorm2d(4),
        torch.nn.ReLU(),
        torch.nn.MaxPool2d(2),
        torch.nn.Flatten(),
        torch.nn.Linear(4 * 4 * 4, 3),
    ).eval()
    with torch.no_grad():
        model[1].running_mean.copy_(torch.randn(4) * 0.1)
        model[1].running_var.copy_(torch.rand(4) + 0.5)
    return model, (torch.randn(1, 1, 8, 8),)


def transformer() -> tuple[torch.nn.Module, tuple[torch.Tensor, ...]]:
    return Encoder().eval(), (torch.randn(1, 5, 16),)


def gpt2_block() -> tuple[torch.nn.Module, tuple[torch.Tensor, ...]]:
    mask = torch.triu(torch.full((6, 6), -1e9), diagonal=1)
    return GPT2Block().eval(), (torch.randn(1, 6, 16), mask)


def resnet18() -> tuple[torch.nn.Module, tuple[torch.Tensor, ...]]:
    return ResNet18().eval(), (torch.randn(1, 3, 32, 32),)


FACTORIES: dict[str, Callable[[], tuple[torch.nn.Module, tuple[torch.Tensor, ...]]]] = {
    "cnn": cnn,
    "resnet18": resnet18,
    "transformer": transformer,
    "gpt2-block": gpt2_block,
}


def outputs(text: str) -> list[float]:
    values: list[float] = []
    reading = False
    for line in text.splitlines():
        if line.startswith("output actual "):
            reading = True
        elif line.startswith("output "):
            reading = False
        elif reading:
            values.append(struct.unpack(">d", bytes.fromhex(line))[0])
    return values


def fides_string(path: Path) -> str:
    return json.dumps(str(path.resolve()))


def run_checked(command: list[str]) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=False)
    if completed.returncode:
        raise RuntimeError(" ".join(command) + "\n" + completed.stdout + completed.stderr)
    return completed


def check_model(family: str, fid: str, target: str, interpret: bool, converter: str | None) -> None:
    torch.manual_seed(20261223)
    model, sample = FACTORIES[family]()
    # FIDES_AI31_KEEP=1 keeps the generated files (to run a cross-compiled
    # runner elsewhere, for example).
    keep = bool(os.environ.get("FIDES_AI31_KEEP"))
    directory = Path(tempfile.mkdtemp(prefix=f"ai31-{family}-", dir=ROOT / "build"))
    try:
        result = fides.export(model, sample, directory / "model", fid=fid, converter=converter, name="Model")
        inputs = tuple(torch.randn(20, *tensor.shape) for tensor in sample)
        if family == "gpt2-block":
            inputs = (inputs[0], sample[1].unsqueeze(0).repeat(20, 1, 1))
        expected = []
        with torch.no_grad():
            for case in range(20):
                expected.extend(model(*(tensor[case] for tensor in inputs)).detach().numpy().reshape(-1))

        # The inputs are a text file the runner reads at run time. One push
        # statement per value made main 61,440 statements for ResNet-18, and
        # the Linux machine layer's register allocator grows quadratically
        # with a function: 34 GiB of commit there, then a 16 GiB request
        # (which took CI's 16 GB runner down three times on Dec 29).
        values = []
        for case in range(20):
            for tensor in inputs:
                values.extend(float(value) for value in tensor[case].detach().numpy().reshape(-1))
        inputs_path = directory / "inputs.txt"
        inputs_path.write_text(" ".join(repr(value) for value in values), encoding="utf-8")

        runner = [result.source.read_text(encoding="utf-8"), READ_INPUTS, "\nfn main() -> i64 {"]
        runner.append(f"    var m: Model = model_load({fides_string(result.weights)});")
        runner.append(f"    val vals: Vec<f64> = read_inputs({fides_string(inputs_path)});")
        runner.append("    var pos: i64 = 0;")
        for case in range(20):
            arguments = []
            for index, tensor in enumerate(inputs):
                name = f"x{case}_{index}"
                arguments.append(f"&{name}")
                shape = " ".join(str(dimension) for dimension in tensor.shape[1:])
                runner.append(f"    val sh{case}_{index}: Vec<i64> = og_parse_ints({json.dumps(shape)});")
                runner.append(f"    var {name}: RTen = RTen {{ shape: sh{case}_{index}, data: Vec::new() }};")
                runner.append(f"    var k{case}_{index}: i64 = 0;")
                runner.append(f"    while k{case}_{index} < {tensor[case].numel()} {{")
                runner.append(f"        {name}.data.push(vals.get(pos));")
                runner.append("        pos = pos + 1;")
                runner.append(f"        k{case}_{index} = k{case}_{index} + 1;")
                runner.append("    }")
            runner.append(f"    val out{case}: Vec<RTen> = m.forward({', '.join(arguments)});")
            runner.append(f"    og_print(\"actual\", &out{case}.get(0));")
        runner.extend(("    return 0;", "}"))
        runner_path = directory / "runner.fd"
        runner_path.write_text("\n".join(runner) + "\n", encoding="utf-8")
        executable = str((ROOT / fid).resolve())
        if interpret:
            completed = run_checked([executable, "run", str(runner_path)])
        else:
            binary = directory / "runner.exe"
            run_checked([executable, "emit", str(runner_path), "--target", target, "-o", str(binary)])
            completed = run_checked([str(binary)])
        actual = outputs(completed.stdout)
        if len(actual) != len(expected):
            raise AssertionError((family, len(actual), len(expected), completed.stdout[-2000:]))
        worst = max(abs(a - float(e)) for a, e in zip(actual, expected))
        if worst > 1e-4:
            raise AssertionError(f"{family}: maximum error {worst}")
        print(f"PASS AI31 {family}: 20 inputs, max error {worst:.3g}", flush=True)
    finally:
        if keep:
            print(f"kept {directory}", flush=True)
        else:
            shutil.rmtree(directory, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    # No choices= on a "*" positional with a list default: given no family,
    # argparse holds the default itself against choices and raises
    # "unhashable type: 'list'" (the first CI run of AI31 did).
    parser.add_argument("families", nargs="*", metavar="FAMILY",
                        help=", ".join(FACTORIES) + "; every family when none is given")
    parser.add_argument("--fid", default="release/fid.exe")
    parser.add_argument("--target", default="x86_64-windows")
    parser.add_argument("--converter", help="native onnx2fd executable (otherwise use FIDES_ONNX2FD_NATIVE or discovery)")
    parser.add_argument("--interpret", action="store_true")
    args = parser.parse_args()
    unknown = [family for family in args.families if family not in FACTORIES]
    if unknown:
        parser.error(f"unknown family {unknown[0]!r}; choose from {', '.join(FACTORIES)}")
    (ROOT / "build").mkdir(exist_ok=True)
    for family in args.families or list(FACTORIES):
        check_model(family, args.fid, args.target, args.interpret, args.converter)


if __name__ == "__main__":
    main()

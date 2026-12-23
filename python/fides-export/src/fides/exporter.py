"""Export a ``torch.export`` program through the existing AI30 writer."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any, Mapping


class ExportError(RuntimeError):
    """A trace, conversion, or output transaction failed."""


@dataclass(frozen=True)
class ExportResult:
    """The four files that make up one exported model."""

    directory: Path
    source: Path
    weights: Path
    onnx: Path
    config: Path


def _arguments(sample_inputs: Any) -> tuple[tuple[Any, ...], dict[str, Any]]:
    if isinstance(sample_inputs, Mapping):
        return (), dict(sample_inputs)
    if isinstance(sample_inputs, tuple):
        return sample_inputs, {}
    if isinstance(sample_inputs, list):
        return tuple(sample_inputs), {}
    return (sample_inputs,), {}


def _model_name(module: Any, requested: str | None) -> str:
    name = requested or module.__class__.__name__
    parts = re.findall(r"[A-Za-z0-9]+", name)
    result = "".join(part[:1].upper() + part[1:] for part in parts)
    if not result or not result[0].isalpha():
        raise ExportError("model name must contain a letter and start with one")
    return result


def _tensor_tree(value: Any, torch: Any) -> Any:
    if isinstance(value, torch.Tensor):
        return {
            "dtype": str(value.dtype).removeprefix("torch."),
            "shape": [dimension if isinstance(dimension, int) else str(dimension) for dimension in value.shape],
        }
    if isinstance(value, Mapping):
        return {str(key): _tensor_tree(item, torch) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_tensor_tree(item, torch) for item in value]
    return {"value": repr(value)}


def _find_executable(fid: str | os.PathLike[str] | None) -> str:
    candidate = str(fid or os.environ.get("FID") or "fid")
    resolved = shutil.which(candidate)
    if resolved:
        return resolved
    path = Path(candidate)
    if path.is_file():
        return str(path.resolve())
    raise ExportError(f"fid executable not found: {candidate}; pass fid= or set FID")


def _find_writer(writer: str | os.PathLike[str] | None) -> Path:
    explicit = writer or os.environ.get("FIDES_ONNX2FD")
    if explicit:
        path = Path(explicit).resolve()
        if path.is_file():
            return path
        raise ExportError(f"AI30 writer not found: {path}")

    roots: list[Path] = []
    if os.environ.get("FIDES_ROOT"):
        roots.append(Path(os.environ["FIDES_ROOT"]).resolve())
    roots.extend((Path.cwd(), *Path.cwd().parents))
    roots.extend(Path(__file__).resolve().parents)
    seen: set[Path] = set()
    for root in roots:
        if root in seen:
            continue
        seen.add(root)
        candidate = root / "tools" / "onnx2fd.fd"
        if candidate.is_file():
            return candidate
    raise ExportError(
        "tools/onnx2fd.fd not found; pass writer=, set FIDES_ONNX2FD, "
        "or set FIDES_ROOT to the Fides source tree"
    )


def _convert(
    fid: str,
    writer: Path,
    onnx: Path,
    source: Path,
    weights: Path,
    name: str,
    weights_reference: Path | None = None,
) -> None:
    command = [
        fid,
        "run",
        str(writer),
        str(onnx),
        str(source),
        str(weights),
        "--lib",
        "--name",
        name,
    ]
    if weights_reference is not None:
        command.extend(("--weights-path", str(weights_reference)))
    result = subprocess.run(command, text=True, capture_output=True, check=False)
    if result.returncode != 0:
        detail = (result.stderr + result.stdout).strip()
        raise ExportError(f"AI30 conversion failed with exit code {result.returncode}:\n{detail}")
    missing = [str(path) for path in (source, weights) if not path.is_file()]
    if missing:
        raise ExportError("AI30 conversion did not write: " + ", ".join(missing))


def export(
    module: Any,
    sample_inputs: Any,
    output_dir: str | os.PathLike[str],
    *,
    fid: str | os.PathLike[str] | None = None,
    writer: str | os.PathLike[str] | None = None,
    name: str | None = None,
    opset: int = 18,
    strict: bool = True,
) -> ExportResult:
    """Trace ``module`` and write Fides source, weights, ONNX, and config.

    The four output files are prepared in a temporary directory. A failed
    trace or conversion therefore cannot leave a partial model in
    ``output_dir``. ``sample_inputs`` may be one tensor, a tuple/list of
    positional arguments, or a mapping of keyword arguments.
    """

    try:
        import torch
    except ImportError as error:
        raise ExportError("PyTorch is required: install fides-export with its dependencies") from error
    if opset < 17:
        raise ExportError("opset must be at least 17 for the AI30 operator set")

    args, kwargs = _arguments(sample_inputs)
    model_name = _model_name(module, name)
    executable = _find_executable(fid)
    ai30_writer = _find_writer(writer)
    destination = Path(output_dir).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    if not destination.is_dir():
        raise ExportError(f"export destination is not a directory: {destination}")

    was_training = bool(getattr(module, "training", False))
    if hasattr(module, "eval"):
        module.eval()
    try:
        try:
            exported = torch.export.export(module, args, kwargs, strict=strict)
        except Exception as error:
            raise ExportError(f"torch.export failed: {error}") from error

        with tempfile.TemporaryDirectory(prefix=".fides-export-", dir=destination) as temporary:
            staging = Path(temporary)
            onnx = staging / "model.onnx"
            source = staging / "model.fd"
            weights = staging / "model.safetensors"
            try:
                # An ExportedProgram already carries its example inputs and
                # dynamic shapes. Passing an empty argument tuple avoids a
                # second specialization in the dynamo ONNX exporter.
                torch.onnx.export(
                    exported,
                    (),
                    str(onnx),
                    opset_version=opset,
                    dynamo=True,
                )
            except Exception as error:
                raise ExportError(f"ONNX export failed: {error}") from error
            if not onnx.is_file():
                raise ExportError("ONNX exporter returned without writing model.onnx")
            _convert(
                executable,
                ai30_writer,
                onnx,
                source,
                weights,
                model_name,
                weights_reference=destination / "model.safetensors",
            )

            config = {
                "format_version": 1,
                "name": model_name,
                "source": "model.fd",
                "weights": "model.safetensors",
                "onnx": "model.onnx",
                "opset": opset,
                "trace": "torch.export",
                "torch_version": torch.__version__,
                "inputs": _tensor_tree(sample_inputs, torch),
            }
            config_path = staging / "config.json"
            config_path.write_text(json.dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            for filename in ("model.fd", "model.safetensors", "model.onnx", "config.json"):
                os.replace(staging / filename, destination / filename)
    finally:
        if hasattr(module, "train"):
            module.train(was_training)

    return ExportResult(
        directory=destination,
        source=destination / "model.fd",
        weights=destination / "model.safetensors",
        onnx=destination / "model.onnx",
        config=destination / "config.json",
    )

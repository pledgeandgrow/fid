# The PyTorch exporter (fides-export)

`python/fides-export` is the user's face of AI31
([docs/roadmap/aiml-roadmap.md](../roadmap/aiml-roadmap.md)): it traces a
PyTorch module with `torch.export`, converts the traced graph through the
dynamo ONNX exporter and AI30's writer
([docs/roadmap/aiml-roadmap.md](../roadmap/aiml-roadmap.md), AI30), and
stages four files that are published together or not at all:
`model.fd` (Fides source), `model.safetensors` (the weights), the
intermediate `model.onnx`, and a `config.json` describing all of it. The
guide "Train in PyTorch, run and serve in Fides" in
[docs/guides/migrating.md](../guides/migrating.md#coming-from-python) is written around it.

## The API

```python
import fides
result = fides.export(module, (sample_input,), "model/")
```

`sample_inputs` is one tensor, a tuple or list of positional arguments, or a
mapping of keyword arguments. The keyword arguments: `fid` (the Fides
executable; default `FID` or `fid` on `PATH`), `converter` (a native
`onnx2fd` executable), `writer` (the source writer, default `FIDES_ONNX2FD`
or `tools/onnx2fd.fd` found upwards from the working directory or via
`FIDES_ROOT`), `name` (the generated model's name; default from the module
class), `opset` (default 18; at least 17), and `strict` (passed to
`torch.export`). The returned `ExportResult` names `directory`, `source`,
`weights`, `onnx` and `config`. The module is put in eval mode for the trace
and restored afterwards. A failed trace, conversion or publication leaves no
partial model in the output directory; a replaced model's previous four
files are restored on rollback.

Conversion runs the native `onnx2fd` executable when one is given, named by
`FIDES_ONNX2FD_NATIVE`, or found beside `fid`; otherwise it falls back to
`fid run tools/onnx2fd.fd`. `config.json` records which path ran
(`"conversion": "native onnx2fd"` or `"fid run onnx2fd"`), the torch
version, the opset, and the traced input tree. The generated default
weights loader points at the final directory, not the staging directory.

PyTorch 2.15/2.16's dynamo exporter writes large tensors to an external
`model.onnx.data` beside the staged file by default. The exporter passes
`external_data=False` (on torch versions that accept the parameter), so the
published `model.onnx` is self-contained and loads with `onnx.load` alone.

## Install

The package is **not published to PyPI** (that needs the owner's account),
so `pip install fides-export` from PyPI is not possible; install the wheel
file:

```bash
python -m pip wheel python/fides-export -w dist --no-deps   # build (pure Python)
pip install dist/fides_export-0.1.0-py3-none-any.whl
```

Dependencies are `torch>=2.6`, `onnx>=1.16`, `onnxscript>=0.2`; the `test`
extra adds `onnxruntime` and `numpy`. `import fides` itself does not need
torch at import time; torch is required only when `export` runs.

Install evidence (Dec 29):

- **Windows 11 x64**: fresh venv, Python 3.14.0, pip 26.3.1; the wheel plus
  its dependencies installed (torch 2.16.0+cpu, onnx 1.24.0, onnxscript
  0.7.2), `import fides` resolved to site-packages, and the 11
  dependency-free unit tests passed against the installed package. The MLP
  comparison re-run from the installed package under torch 2.16 matched
  with maximum error 4.12e-08.
- **Linux** (CI, ubuntu-latest, Python 3.12.16, Dec 29): `fides-export`
  0.1.0 installed from the wheel with CPU torch 2.16.0; the 11 unit tests
  pass against the installed package and the four model families against
  the compiler the job built (run 52579254384).
- **Linux** (WSL2 Ubuntu, Python 3.12.3): the wheel installs and imports,
  and the 11 dependency-free unit tests pass against the installed package.
  That box had no network, so torch/onnx/onnxscript were not installed
  there; a networked Linux follows the Windows recipe.
- **macOS**: no local machine; evidence comes only from the
  `python-export-macos` CI job, which has not had a runner yet (Dec 29).

## Verified model families

Five families, 20 random inputs each against PyTorch eager outputs,
tolerance 1e-4, seed `20261223` (Dec 29, Windows 11 x64, torch 2.15.0+cpu,
a Dec 27 C-built `fid`, the native converter built with
`fid emit tools/onnx2fd.fd`, and the generated model compiled with
`fid emit --target x86_64-windows`):

| family | model | max abs error | wall time |
|--------|-------|--------------:|----------:|
| mlp | `Linear(3,4)-ReLU-Linear(4,2)` | 4.12e-08 | ~9 s |
| cnn | `Conv2d(1,4)`-BatchNorm-ReLU-MaxPool-Linear, 8x8 input | 8.31e-08 | ~9 s |
| resnet18 | the standard 18 layers, 32x32-friendly stem | 1.29e-08 | ~90 s |
| transformer | two-head post-norm encoder block, d=16 | 4.81e-07 | ~10 s |
| gpt2-block | pre-norm causal GPT-2 block, d=16, 2 heads | 3.07e-07 | ~10 s |

The drivers are
[python/fides-export/tests/integration_models.py](../../python/fides-export/tests/integration_models.py)
(the families `cnn`, `resnet18`, `transformer`, `gpt2-block` as arguments,
every family when none is given; `--interpret` runs the generated model
under `fid run` instead of `emit`; `--target` cross-compiles the runner;
`FIDES_AI31_KEEP=1` keeps the generated files; the four families take
83 s on Windows) and
[python/fides-export/tests/integration_mlp.py](../../python/fides-export/tests/integration_mlp.py)
for the MLP. Both accept `--fid` and `--converter`:

```bash
python python/fides-export/tests/integration_models.py \
    --fid release/fid-dev.exe --converter build/onnx2fd.exe
```

The comparison harness appends a `main` to the generated `model.fd` that
loads the weights with the generated loader, reads the inputs from a text
file, fills each `RTen`, calls `forward`, and prints the output as hex f64;
the driver unpacks and compares. All five families pass with the native
converter and a compiled runner. ResNet-18 needs that path: the
interpreter's default 133 MiB heap cannot hold the 89 MB safetensors (pass
`--heap`), and interpreting 20 ResNet-18 forwards is far slower than the
~65 s the compiled runner takes. Conversion itself is seconds; ResNet-18's
wall time is the generated runner's 20 forwards through the one-node-graph
kernels. The inputs are a file because one `push` per value made `main`
61,440 statements long, which the Linux machine layer's register allocator
grows quadratically with (34 GiB of commit, then a 16 GiB request; BG519):
with the file the runner is 762 lines and compiles for x86_64-linux in
3.3 s at 1.08 GiB.

The 11 dependency-free unit tests (transaction, rollback, native dispatch,
discovery, AI30 hand-off) run with
`python -m unittest discover -s python/fides-export/tests -v`; CI runs them
in-tree in the `static-rust` job.

## CI

Two jobs in [.github/workflows/main.yml](../../.github/workflows/main.yml)
check the package as a pip user meets it, with Python 3.12:
`python-export` on ubuntu-latest and `python-export-macos` on macos-15
(ARM64). Each builds `fid` as the platform's build job does
(`scripts/ci/build-fid.sh`) and a native `onnx2fd` beside it, builds the
wheel (no compiler and no torch at build time), installs CPU torch and the
wheel with its dependencies, imports `fides` from site-packages, runs the
unit tests against the installed package, and the four model comparisons
(`tests/integration_models.py`, every family when none is named). Neither
depends on another job; the first version waited for the platform's build
job and started 80 minutes after the push. `scripts/ci-job-count-check.py`
pins `main.yml` at exactly 26 jobs and rejects matrices.

Dec 29: three runs lost their Linux runner in the ResNet-18 comparison,
because the compile of a `main` with one `push` per input value took the
Linux machine layer's register allocator past the runner's 16 GB (BG519);
the runner reads its inputs from a file now. The fourth run (52579254384)
is green on Ubuntu with Python 3.12.16 and torch 2.16.0+cpu:
fides-export 0.1.0 installs with its dependencies, the 11 unit tests pass
against the installed package, and the four families pass on the compiler
the job built (7.68e-08, 1.42e-08, 4.49e-07 and 2.73e-07; 10.5 minutes
for the job). The macOS job has not run: five times GitHub assigned no
ARM64 macOS runner within its 15 minutes in the queue ("Due to capacity
constraints, jobs targeting macOS arm64 runners may experience longer
queue times"). An Intel Mac runner is no substitute: the newest x86_64
macOS wheel on PyTorch's CPU index is torch 2.2.2, and the exporter needs
a current release.

## What is not done

- **Publication to PyPI.** Until the owner publishes, users install the
  wheel file; `pip install fides-export` from PyPI does not work.
- **macOS evidence** beyond the CI job, and a networked Linux install.
- **Dynamic shapes.** `torch.export` specializes the sample input shapes;
  the generated model expects exactly those shapes.
- **Quantized/int8 and devices.** The path is CPU float traced to f64
  arithmetic in the generated model; no GPU, no int8.
- **Operators outside the AI29/AI30 set** (35 operators) are refused by the
  converter with the operator and node named, and nothing is written;
  graph-valued attributes and custom ops are refused too.
- **Control flow.** A trace covers the path taken with the sample inputs.

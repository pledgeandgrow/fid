# AI/ML integration proof — December 25, 2026

This page records only commands run in this checkout and their observed
results. It is the reproducibility slice of AI100, **not** the full AI100
comparison. There are no new throughput, accuracy, memory or binary-size
claims here.

## Environment and scope

- Host: Windows x64.
- Compiler: `release/fid.exe`, `fid 0.8.9+dev`, build
  `exe:14dca70ea660cc23`, commit `7eb193be+changes`.
- The compiler binary predates the new `--dll`/`--so`/`--dylib` and `--pyext`
  dispatchers. The integration tests exercise `ccompile --lib` and call
  `tools/fides_pyext.py` directly.
- The installed release also predates the Windows library-link flag fix.
  `tests/tooling/cc_clang_windows.py` adapts its obsolete `-fPIC`, `-fPIE`,
  `-lm` and `-lpthread` flags for the local clang/MSVC toolchain.

On a normally configured C toolchain, the portable test entry points are:

```bash
python tests/tooling/shared-library-check.py --fid release/fid.exe
python tests/tooling/pyext-wheel-check.py --fid release/fid.exe
```

The exact local commands below additionally initialize Visual Studio 18 and
LLVM with ignored `build/aiml-open/with-clang.cmd` scaffolding. That machine-
specific initializer is not a tracked deliverable.

## AI17 — predicates and encodings only

```bash
./release/fid.exe run tests/nattools/avx512_dispatch_unit.fd
# PASS simd_avx512_dispatch 13 cases

./release/fid.exe run tests/nattools/avx512_enc_unit.fd
# PASS avx512_enc 9 forms, compressed and disp32 memory operands
```

The first test supplies CPUID/XGETBV values to the dispatch predicates. The
second compares architectural EVEX bytes. Neither executes an AVX-512
instruction. Runtime hardware detection, 512-bit vector lowering, masked
tails, AI12 bit comparisons and an AVX-512 performance result remain absent.

## AI50 — one library, three consumers on Windows x64

Exact local command:

```bash
CC='python C:/Users/pledg/png/fid/p-lang/tests/tooling/cc_clang_windows.py' \
MSYS2_ARG_CONV_EXCL='*' \
cmd.exe /d /c 'build\aiml-open\with-clang.cmd python tests\tooling\shared-library-check.py --fid release\fid.exe'
```

Observed output:

```text
PASS ctypes add, greet/string free, fides_call
PASS C consumer expected output
PASS Fides consumer linked C ABI call
PASS ai50 shared library: ctypes, C, Fides on x86_64-windows
```

The script builds `tests/projects/embed/mathlib.fd` with `ccompile --lib`,
checks direct and `fides_call` access through Python `ctypes`, compares the C
host with `expected.txt`, and links a separate Fides C-ABI caller. Linux,
macOS and the new format aliases were not run.

## AI51 — abi3 wheel build, installation and import on Windows x64

Dependency-free unit tests:

```bash
python -m unittest tests/tooling/test_fides_pyext.py -v
# Ran 5 tests in 0.078s
# OK
```

They cover scalar wrapper generation and GIL release, wheel hashes/tags,
canonical wheel-name refusal, array refusal and missing-export refusal.

Exact local integration command:

```bash
CC='python C:/Users/pledg/png/fid/p-lang/tests/tooling/cc_clang_windows.py' \
MSYS2_ARG_CONV_EXCL='*' \
cmd.exe /d /c 'build\aiml-open\with-clang.cmd python tests\tooling\pyext-wheel-check.py --fid release\fid.exe'
```

The test built
`pyext_math-0.0.0-cp38-abi3-win_amd64.whl`, installed it with real
`pip install --target ... --no-index --no-deps`, imported it and printed:

```text
PASS ai51 abi3 wheel: scalar calls, strings, bool, float, panic exception
```

The calls checked `add(20, 22) == 42`, `halve(5.0) == 2.5`, true and false
`positive` results, `greet("Python") == "hello, Python"`, and division-by-zero
panic translation to `RuntimeError`. Linux x64/ARM64 and macOS x64/ARM64 wheels,
CI builds and array arguments remain unproved.

## AI89/AI91/AI92/AI95 — generated source and CPU oracles

Regenerate the independent NumPy fixture when changing the oracle generator:

```bash
python tests/ml/oracle/gen_gpu_codegen.py
```

Run the interpreted lane and static source checks:

```bash
bash tests/ml/gpu/codegen-check.sh
# PASS gpu_codegen 101 cases
# PASS gpu_codegen_sources 18 files (static structure only; no shader compiler or GPU execution)
```

Run the Windows native lane (the script supplies the explicit host target):

```bash
BACKENDS=emit bash tests/ml/gpu/codegen-check.sh
# PASS gpu_codegen 101 cases
# PASS gpu_codegen_sources 18 files (static structure only; no shader compiler or GPU execution)
```

Six deterministic NumPy float32 cases cover vector addition, source-index-
ordered reduction and row-major GEMM. The Fides test compares exact f32 result
bits and also checks validation and dispatch sizing. `FIDES_GPU_DUMP_DIR`
writes six kernels in each of WGSL, MSL and HLSL. The Python checker verifies
entry points, buffer/order markers, bounds and balanced delimiters; it is not
a shader validator.

A C-backend attempt did not complete in the old release's local C-driver setup,
so no `ccompile` pass is claimed. No shader compiler or GPU ran. `spirv-val`,
`ptxas` and DXC are absent; `nvidia-smi` failed to initialize NVML.
`vulkaninfo --summary` saw AMD Radeon 780M and NVIDIA RTX 5060 devices, but
device enumeration is not compute evidence.

## AI88/AI90/AI93/AI94/AI96 — host seams, generated kernels and CPU models

The following December 26 checks use `release/fid-dev.exe`, not the older
`release/fid.exe` described above. All four source/test type checks completed
successfully:

```bash
./release/fid-dev.exe check stdlib/gpu_engine.fd
./release/fid-dev.exe check stdlib/gpu_region.fd
./release/fid-dev.exe check stdlib/cuda.fd
./release/fid-dev.exe check tests/bootstrap/test_std_vulkan.fd
```

Regenerate the six NumPy oracle cases and run the generated-engine test
without source dumping:

```bash
python tests/ml/oracle/gen_gpu_engine.py
./release/fid-dev.exe run tests/ml/test_gpu_engine.fd
# PASS gpu_engine 129 cases
```

The dump harness adds one dump check per case, then independently checks the
18 generated files. Both the interpreted and Windows native lanes passed:

```bash
FID=release/fid-dev.exe BACKENDS=run ./tests/ml/gpu/engine-check.sh
# PASS gpu_engine 135 cases
# PASS gpu_engine_sources 18 files (static structure only; no shader compiler or GPU execution)

FID=release/fid-dev.exe BACKENDS=emit ./tests/ml/gpu/engine-check.sh
# PASS gpu_engine 135 cases
# PASS gpu_engine_sources 18 files (static structure only; no shader compiler or GPU execution)
```

The cases cover softmax at 1x1 and 3x5, RMS normalization at 2x4 and 3x3, and
SGD at lengths 1 and 17. Softmax and RMS CPU twins use 1e-5 relative and
absolute tolerances; SGD compares exact f32 bits. The source checker checks
entry points, operation markers, bounds and delimiters, not shader validity.

The combined host-side Vulkan/CUDA/region test passed interpreted and native:

```bash
./release/fid-dev.exe run tests/ml/test_gpu_runtime.fd
# PASS gpu_runtime 77 cases

mkdir -p build/aiml-open/gpu-runtime
./release/fid-dev.exe emit tests/ml/test_gpu_runtime.fd \
  --target x86_64-windows -o build/aiml-open/gpu-runtime/gpu_runtime.exe
./build/aiml-open/gpu-runtime/gpu_runtime.exe
# PASS gpu_runtime 77 cases
```

The existing `test_std_vulkan.fd` regression also ran under `run` and native
`emit` and printed its established layout/validation output. The new checks
cover Vulkan x64 structure images, CUDA launch validation and a CPU lifecycle
model. They call no Vulkan or CUDA driver function. The region model is not
compiler device-region support and allocates no device memory.

No shader compiler or GPU executed in any of these lanes. Device enumeration
saw AMD Radeon 780M and NVIDIA GeForce RTX 5060 Laptop GPU with Vulkan
instance 1.4.341, but this is not execution evidence. `spirv-val`, `ptxas`,
`dxc`, `clang` and `zig` were absent from the Git Bash PATH, and `nvidia-smi`
failed with `Failed to initialize NVML: Unknown Error`. Consequently there is
no Vulkan dispatch/read-back, CUDA context/JIT/launch, device-versus-CPU
comparison, shader-validator acceptance, register count, GPU training step,
or model-migration result to report.

## What AI100 still requires

No new 0.5B f32/q8_0/q4_0 run, llama.cpp or ONNX Runtime comparison, tokens/s,
time to first token, concurrency memory table, CIFAR-10 result or independent
user walkthrough was produced. Existing historical measurements elsewhere in
`docs/perf` are not repromoted as new evidence here. The full scoreboards,
website publication and independent guide walkthrough remain open.

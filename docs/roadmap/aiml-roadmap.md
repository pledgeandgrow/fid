# AI/ML Roadmap — Train in PyTorch, Compile and Serve with Fides

> Finished goals (38) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/aiml-roadmap.md](done/aiml-roadmap.md). This file keeps the open and partly done ones.

> Goal: a Python team keeps PyTorch for research and hands Fides the part
> Python is bad at — a model that runs as one small, fast, checkable native
> binary on x86-64, ARM64, RISC-V, Windows, WebAssembly and bare metal — and
> then, once the numerics are real, finds that training in Fides works too.
> People do not leave PyTorch for a nicer syntax. They leave a slow or fat
> deployment, or they rewrite one hot spot behind a Python call. This
> roadmap is built on that: sections A to E are the way in, F is what
> Python's ML stack lacks, G to I grow from it.
>
> Created Nov 27 2026, at the user's request ("make the language better,
> more unique and useful for AI and machine learning, good enough to switch
> from Python TensorFlow or PyTorch"). Every "Today" line below was read in
> the tree or run that day. 100 goals, AI1 to AI100.
>
> Not in scope: parity with pandas (AI84 is the common core), a
> TensorFlow-style graph API, training past what one machine's memory holds
> (AI67 stops at a few processes and machines), convolutions of cuDNN's
> class.
>
> Outside the 1.0.0 gate. `release-roadmap.md`'s tracks A to N are the gate;
> no goal below is in it unless the user moves one there. `roadmap.md`'s
> Phase 6 ("AI/ML — complete") describes the fidesc-era builtins; for `fid`
> this file replaces that claim, and `docs/reference/positioning.md` §6 is
> corrected by AI100.
>
> Markers: `[ ]` open, `[~]` partly done, `[x]` done. Sizes are judgments,
> not measurements: S days, M weeks, L months, XL a year or more. Each goal
> says what checks it.
>
> Words used in every entry:
> - **The oracle**: reference values that Python computes (NumPy, PyTorch,
>   onnxruntime, scikit-learn, mpmath), kept in `tests/ml/oracle/` (AI1).
> - **The three backends**: `run`, `ccompile` and `emit`, through
>   `python scripts/verify/expect.py --fid <fid> --backends
>   run,ccompile,emit <test>`; a goal that names the Linux targets adds
>   `--nat`.
> - **Within x**: the largest absolute difference over all elements is at
>   most x, unless the goal says relative.
> - **Done means proved** ([goal-workflow.md](../reference/goal-workflow.md) rule 4): a dated note in the
>   entry with the numbers and the binary that gave them.

## The state it starts from (Nov 27)

| Piece | Where | State |
|---|---|---|
| Tensors | `stdlib/tensor.fd` (160 lines), `compiler/codegen_c.fd`, `compiler/interp.fd`, `stdlib/pe_runtime/tensor.fd` | 27 functions over one builtin type: a flat f64 array with a shape. Three runtimes (C strings the C generator emits, the interpreter's, the native one's). A malloc per operation; no dtype, stride, view, broadcast or slice. `matmul` is an i-j-k loop. |
| Softmax | `codegen_c.fd`, `p_tensor_softmax` | **The backends disagree (run today with `release/fid-night.exe`).** `softmax([[0,1],[2,3]])` is `0.032 0.087 0.237 0.644` through `ccompile` (all elements) and `0.269 0.731 0.269 0.731` through `run` and `emit` (the last axis, as `tensor.fd` documents). The probe is `build/tmp/aiml-probe/softmax.fd`. |
| The example | `examples/neural_network.fd` | Cannot add its biases: `forward_layer` returns `z` unchanged. |
| Autograd | a runtime tape in `compiler/interp.fd` and in the C runtime; `compiler/autograd.fd` is a no-op | 9 primitives (add, sub, mul, matmul, scale, relu, sigmoid, sum, mean); `grad(x) { }`, `backward(loss)`. `@differentiable` is a type-checker mark. `@no_grad` is in neither the type checker nor the reference. |
| Speed | `stdlib/simd.fd`, `stdlib/parallel.fd`, `stdlib/math.fd` | SIMD over f64 lanes (two at a step, four under AVX2). `parallel.fd` spawns threads per call. `math.fd` has 13 functions and 2 constants, f64, and no tanh. No BLAS anywhere. |
| GPU | `compiler/gpu.fd`; `stdlib/vulkan.fd`, `metal.fd`, `webgpu.fd`, `d3d12.fd` | `fid gpu` emits SPIR-V and PTX for integer kernels only. The FFI modules have bindings (Metal and WebGPU down to a dispatch); no `@kernel` runs on a GPU today. |
| Formats | `stdlib/safetensors.fd`, `bpe.fd`, `csv.fd`, `protobuf.fd` | safetensors reads only (F16 and BF16 widen to f32); a GPT-2 style BPE; CSV; the protobuf wire format. No GGUF, ONNX, NumPy file, Parquet or TFLite. |
| Inference | `stdlib/infer.fd` (245 lines), `stdlib/kv_cache.fd` (51 lines) | f64 kernels on `Vec<f64>`: matvec, RMSNorm, RoPE, softmax, argmax, single-head attention, top-k and top-p sampling; a KV cache behind 6 builtins. |
| Serving | `stdlib/http.fd`, `http2.fd`, `grpc.fd`, `sse.fd`, `metrics.fd`, `trace.fd` | The parts of an inference server exist. No model is served. |
| Python | — | Nothing embeds or extends CPython. `emit` writes no shared library. `docs/guides/from-python.md` is a guide for people. |
| Language | `docs/reference/reference.md` | Generics and comptime, `layer` and `model` sugar (a struct, an impl, a constructor), the quantisation cast `e ~> T`, `region … with budget(N)` (a compile-time check), `@dp`, `@checkpoint` and `@shard` (marks with small runtime helpers). No operator overloading, no bf16 or f16, no slices (EV12), no tuples. |

## Costs that come on top of every goal

- **The test cycle.** A build of the compiler is 15 to 30 minutes with the
  machine shared, and the whole-suite run takes hours (AGENTS.md). The
  tensor core and the kernels are standard library code, which the compiler
  reads at run time: no build. A goal that touches `compiler/*.fd` (AI7,
  AI9, AI12, AI17, AI19, AI50, AI60, AI63, AI68, AI70, AI87) costs a build
  for every iteration.
- **Stage 0 pins the language.** `compiler/*.fd` is built by the pinned
  stage 0 (`scripts/stage0.sha256`). New syntax (AI9's operators, AI60's
  shape types) cannot appear in the compiler's own source until stage 0 is
  re-pinned to a fid that has it.
- **Another session edits the tree.** [goal-workflow.md](../reference/goal-workflow.md) rule 2: run
  `git status --porcelain -- <file>` before touching a file.
- **A number needs a quiet machine.** A benchmark taken while another
  session compiles is not a result (AGENTS.md: several fid processes at
  once make a stage 10 to 200 times slower). Every number recorded in an
  entry says with which binary and on how loaded a machine.
- **The interpreter is slow.** A `tests/ml` test is small enough for `run`;
  a benchmark or a model run goes through `ccompile` and `emit`.

## A. The tensor core (AI2–AI12)

Proof at the end: every function of `tensor.fd` gives NumPy's bits for
add, sub, mul, div and sqrt on the three backends, in f32 and in f64.

- [~] AI2. The tensor core written in Fides (M).
      The bodies of `p_tensor_*` leave `compiler/codegen_c.fd` (today C
      strings that every tensor program carries) and become Fides in the
      standard library: one implementation for C, pe_ir and nat_ir, as
      `Vec` is one implementation since Nov 9 (`pe_runtime_alias` sends
      `p_vec_*` to core). The interpreter keeps a thin simulation over its
      own memory, as it does for `p_vec_*`; the arithmetic of
      `pert_tensor_*` and of the interpreter's copy goes.
      Why first: everything after would else be written three times, and
      the three already disagree (softmax).
      Done when: the C of a tensor program no longer contains the 27
      bodies (its size before and after recorded), the oracle results are
      the same on the three backends, and `test_ml_full.fd` with
      `test_ml_edge_cases.fd` pass unchanged.
      Nov 29, partial: stdlib/tensorcore.fd � the whole tensor core in
      Fides, one implementation over one representation for all three
      backends (a Vec<i64> word buffer + offset + shape + strides + a
      dtype tag). tests/ml/test_tensorcore.fd passes 969 oracle checks
      identically on run, ccompile and emit, and is leak-clean. Left for
      the done-when: the p_tensor_* bodies still sit in codegen_c.fd �
      excising them means retargeting the ~90 call sites on the builtin
      Tensor API, a change too broad to land blind while other sessions
      edit the tree; and the interpreter's thin simulation.
      Dec 24, later partial: `tensorcore.fd` adds an incremental legacy ABI
      bridge (`tc_from_builtin`, `tc_to_builtin`, and add/sub/mul/matmul/
      softmax entry points). It copies at the legacy Tensor boundary while
      preserving zero-copy views inside tensorcore.
      `tests/ml/test_tensorcore_bridge.fd` passes 9 interpreted cases with
      release/fid.exe. No `p_tensor_*` body was excised and the interpreter's
      simulation is unchanged; the full done-when remains open.

- [~] AI3. One type parameter: `Tensor<f32>` and `Tensor<f64>` (M).
      f32 is what the engine runs on; f64 stays for science and for the
      interpreter's checks. Every function of `tensor.fd` and every kernel
      takes the type parameter.
      Today: one builtin type over a flat f64 array in a 32-byte block
      (`stdlib/pe_runtime/tensor.fd`); `safetensors.fd` widens F16 and
      BF16 to f32 on read.
      Done when: the 27 functions and the kernels of `infer.fd` run on
      both types on the three backends; add, sub, mul, div and sqrt are
      NumPy's `float32` and `float64` bits; matmul is within 1e-5 of NumPy
      (the order of summation differs).
      Nov 29, partial: the bits are proven � add, sub, mul, div and sqrt
      on tensorcore give NumPy's float32 and float64 bits on run, ccompile
      and emit (the f32 cases widen the float32 result, exact), and f32
      matmul is within 1e-5. The type parameter became a dtype tag:
      `Tensor<f32>` cannot exist because Fides has no arithmetic over a
      type parameter (`x: T + y: T` does not typecheck) � constructors
      take the tag (`tc_zeros_dt(shape, TC_F32)`), ops dispatch on it.
      Left: the 27 functions and infer.fd's kernels on both types.
      Dec 24, later partial: `infer.fd` now has binary32 AXPY, scaling,
      matvec, RMSNorm and stable softmax kernels. Reductions accumulate f32
      in source index order; no reassociation is requested.
      `tests/ml/test_infer_f32.fd` passes 16 interpreted cases with
      release/fid.exe. The legacy 27-function API, all-kernel f32 coverage
      and the three-backend gate remain open.

- [~] AI8. Integer and quantized tensors (M).
      i8, i16, i32, i64, u8 and bool tensors; `q8` symmetric and
      asymmetric (a scale and a zero point) and packed `q4`, two weights
      to a byte, in GGUF's block layout (AI27 reads the same bytes);
      `e ~> q8` on the quantisation cast the reference already defines.
      Today: `p_quantize` and `p_quantize_q8` on an f64 tensor.
      Done when: quantize then dequantize is within one step of the
      original on random tensors, equal to NumPy's formula; casts out of
      range saturate; the byte layout is in the reference.
      Nov 29, partial: i8/i16/i32/i64/u8/bool tags with saturating stores
      (the i8 saturation case: 300 -> 127, -300 -> -128); q8 symmetric and
      asymmetric (scale + zero-point, dequantize within one step, oracle-
      checked) and packed q4 (sixteen int4 nibbles a word, scale =
      max|x|/7, codes in [-8, 7] � the GGUF block is AI27's to match).
      Left: `e ~> q8` syntax, the reference byte layout, and GGUF's exact
      block order when AI27 lands.
      Dec 24, later partial: `stdlib/quant_ext.fd` now implements raw-q
      ReLU/ReLU6, requantized NCHW convolution with zero points, max pooling
      and biased linear instead of returning placeholder tensors.
      `tests/ml/test_quant_ext.fd` passes 61 exact interpreted cases. Packed
      byte storage, saturating-cast syntax and compiled-backend gates remain.

- [~] AI12. The same bits on every path (M).
      Every reduction (sum, dot, matmul, softmax, a norm) returns the same
      bits whatever the backend, the thread count (AI18) and the vector
      width (AI16), by a fixed order of summation that each path
      implements; nothing is reassociated unless a goal says so (AI19).
      Nov 29: tensorcore's whole op set sums in index order on every
      backend (no reassociation, no vector- or thread-dependent order) --
      the 969 oracle cases are byte-identical on run, ccompile and emit.
      The thread-count and vector-width clauses still wait for AI16/AI18
      to exist.
      Today: `simd.dot` gives the same bits on every path by summing in
      order (its header); nothing promises it for a tensor operation that
      is threaded or vectorized.
      Done when: a program prints the bit patterns of its results and the
      three backends with 1, 2 and 8 threads print the same lines;
      `tests/ml/determinism-check.sh` runs in CI.
      Nov 28, stopped by request before verification:
      tests/ml/determinism-check.sh with tests/ml/determinism_bits.fd (22 bit
      patterns of tensor sum/mean/max/min/matmul/dot/softmax/sigmoid,
      activations, losses, special functions): with the Nov 28 fid, emit
      equals run on all 22 and ccompile differed only in the C runtime's
      softmax, which normalised over all elements; codegen_c.fd now does it
      row by row over the last axis in the interpreter's order.
      Verified Nov 29 on fid-cn78d: determinism-check.sh passes -- the
      same 22 bit patterns on run, ccompile and emit (no tensor_softmax
      line in xfail.txt to drop). Left: threads (AI18) and vector
      widths (AI16) do not exist yet;
      CI. Not run by the parent; the compiler changes are not in any built fid
      (the tree type-checks: `check compiler/main.fd` no errors).
      Verified Nov 29 with ev6-fid4 (the changes are in it):
      determinism-check.sh passes — ccompile and emit print the same 22 bit
      patterns as run, the C runtime's softmax included; tensor_softmax
      XPASSed on ccompile and its line is removed from tests/ml/xfail.txt.
      Open: the 1/2/8-thread clause has no meaning until AI18 exists, the
      vector-width clause until AI16; determinism-check.sh is not in CI yet.
      Dec 24: AI18 now exists, so determinism-check.sh also runs par_pool and
      blas_blocked with FIDES_THREADS=1, 2 and 8 on run, ccompile and emit.
      `bash -n` passes. One interpreted `test_blas_blocked.fd` run passed all
      77 cases (digest 3466602946132045521); the subsequent 2/8-thread repeat
      sequence timed out after 900 s on the loaded machine, so no multi-run
      equality or compiled-backend pass is claimed. CI remains unwired.

## B. Fast on a CPU (AI13–AI24)

Proof at the end: the scoreboard has Fides on it, next to NumPy and
PyTorch, and the GEMM is within 2 times OpenBLAS.

- [~] AI14. BLAS through FFI (M).
      `stdlib/blas.fd`: `extern "C" link "openblas"` (BLIS, MKL and
      Accelerate as alternatives chosen at build time); gemm, gemv, axpy,
      dot and syrk in f32 and f64, the bindings from `fid parse-header` on
      `cblas.h`. When the library is missing, the kernel of AI15 runs.
      Today: no BLAS is mentioned in the standard library or the compiler;
      `extern "C" link` works (`vulkan.fd`, `d3d12.fd`).
      Done when: a 1024³ f32 matmul through OpenBLAS is within 1e-4 of
      NumPy on Windows, Linux and macOS (CI installs the library), and a
      program on a machine without it still runs and says which path it
      took.
      Nov 28, stopped by request before verification: stdlib/blas.fd,
      stdlib/blas_cblas.fd, tests/ml/test_blas.fd and
      tests/tooling/blas-check.sh, blas_compare.py exist. Not verified.
      Partly verified Nov 29 with ev6-fid4: test_blas passes on emit
      (352 cases) on the Fides fallback kernels - no BLAS library is
      installed on this machine ("BACKEND fides"). Open: the FFI path
      itself. numpy's bundled scipy-openblas is the ILP64 build and does
      not match blas.fd's 32-bit cblas prototypes, so it is not a stand-in;
      verification needs a real OpenBLAS install (CI installs it).

      Open clauses Nov 29: the OpenBLAS FFI path itself is unverified (the machine's only libscipy_openblas64 is ILP64, the bindings are the 32-bit cblas interface); Linux and macOS runs are CI's, not yet made.

- [~] AI15. A blocked f32 GEMM written in Fides (L).
      Packed panels, a micro-kernel on the f32 lanes of AI16, blocking for
      the L2 cache; single-threaded within 2 times OpenBLAS on the same
      CPU from N = 256 to 4096. The C path and the native paths are
      measured apart.
      Why: this kernel is the proof that the language can express a real
      one, and it is what runs when AI14 has no library.
      Done when: the numbers are in `docs/perf`, and the result is within
      1e-5 of NumPy.
      Progress Dec 2: `stdlib/blas.fd`'s Fides fallback now copies A/B once
      into compact packed 4-row/4-column raw-f32 panels and runs a 4x4
      register-blocked micro-kernel over those contiguous streams. Exact
      oracle tests still pass (352 cases). `docs/archive/perf/blas-2026-12-02.md`:
      11 ms at N=256 (about 3.05 GFLOP/s) and 82 ms at N=512 (about 3.27),
      roughly 13-19x the documented Nov 28 fallback. Open and structural:
      NumPy/OpenBLAS is still about 30x faster here; Vec<f32> is not compact
      contiguous f32, generated C keeps mutable locals in memory, and the
      compiler has no f32 vector lane type/vectorizer. L2 blocking and the
      full N=256..4096 comparison remain open.
      Dec 18 (L2 blocking written; the bar met on one build only):
      `stdlib/blas.fd` has the GotoBLAS loop nest (NC 4096, KC 256, MC
      384, operands packed per block) over an 8x8 micro-kernel, with C
      held as 8x8 tiles while it is computed. Each element is still
      summed in ascending order with one rounding per operation, so the
      result has the plain loop's bits on every backend
      (`tests/ml/test_blas_blocked.fd`, 77 cases; the 352 exact-oracle
      cases still pass). `docs/perf/blas-gemm.md`, single thread, N = 256
      to 4096, against NumPy with OpenBLAS at about 115 to 130 GFLOP/s,
      on a loaded machine: through C with gcc and `--cpu x86-64-v3`, 74
      to 86 GFLOP/s (1.4 to 1.8 times OpenBLAS's time: inside the bar);
      gcc without `--cpu`, 28 to 35 (3.3 to 4.1 times); zig cc, 6 to 10
      (clang does not vectorize the generated C); native emit, 1.0 to
      1.5 (no f32 vector lane: AI16, AI19). Against NumPy the largest
      difference is 2.9e-6 of the largest element at every N; the
      absolute 1e-5 holds at N = 256 only (float32 itself is 3.4e-5 from
      the float64 product at N = 1024), so that clause needs rewording.
      Open: the bar on zig cc and on emit; KC, MC and NC tuned on an idle
      machine.

- [~] AI17. AVX-512 (M).
      Under `--cpu x86-64-v4`: loads and stores of 512 bits, masked tails
      instead of scalar remainder loops; one binary that runs on old and
      new CPUs by choosing at run time.
      Today: `--cpu x86-64-v4` selects AVX2 (`simd.fd`); `nat_ir.fd`
      mentions AVX-512 once.
      Done when: the gain is on the scoreboard on a CPU with AVX-512
      (Intel's SDE emulator if none is at hand), and the bits are those of
      AI12.
      Dec 25, partial: `release/fid.exe` passes
      `tests/nattools/avx512_dispatch_unit.fd` (13 feature-predicate cases)
      and `avx512_enc_unit.fd` (nine architectural EVEX byte sequences,
      including compressed and disp32 memory operands). These tests execute
      no AVX-512 instruction. `simd_avx512.fd` does not execute CPUID/XGETBV,
      `ng_x64_avx512()` has no call site, vector planning is still capped at
      32 bytes, 512-bit load/store/arithmetic paths and masked tails are not
      wired, and tails remain scalar. No AVX-512 execution or performance
      result was obtained on this machine's Ryzen 7 250; runtime dispatch,
      AI12 bit equality and the scoreboard gate remain open.

- [~] AI18. A work pool for tensors (M).
      A parallel loop over row blocks on one pool per process; nested
      loops that do not oversubscribe; results that do not depend on the
      thread count (AI12).
      Today: `stdlib/parallel.fd` spawns threads per call for `par_sum`
      and `par_dot`, and runs `par_map`, `par_for_each` and `par_reduce`
      sequentially; a function value cannot reach a spawned task
      (bugs-roadmap BG256, open: a decision of the language).
      Done when: the GEMM of AI15 at N = 2048 uses at least 70% of the
      cores of this machine, and the tests in `tests/par` are unchanged.
      The entry takes the decision of BG256, or passes a function pointer
      and a context word.
      Dec 18 (the pool written and tested; the 70% bar not shown):
      `stdlib/parallel.fd` has one pool per process (`FIDES_THREADS`,
      else the core count), `par_rows(n, grain, f, ctx)` with the task a
      plain function and a context word (the way out of BG256 this entry
      allows), `par_reduce_blocks` folding in block order, and a busy
      flag that runs a nested or concurrent loop inline. The partition
      depends only on `n` and `grain`, so results do not depend on the
      thread count (`tests/bootstrap/test_par_pool.fd`, same output with
      1, 2, 5 and 16 threads on emit and ccompile; `fid run` is always
      inline). `blas_fides_sgemm_raw_par` splits the AI15 kernel over row
      blocks: at N = 2048 with 16 threads it runs 5.0 to 5.3 times the
      single-thread time through C on this 8-core machine, which is 63
      to 66% of the cores, measured while other builds ran (OpenBLAS
      reached 3.8 times in the same run). `tests/par`: the imports and
      parse checks pass; `par_check.sh` fails on `test_par_escape`,
      whose expected text predates the compiler's `Fix:` lines and which
      does not use parallel.fd. Open: the measurement on an idle
      machine; `par_map`, `par_for_each`, `par_reduce`, `par_sum` and
      `par_dot` are as before (they take Vecs and closures).

- [~] AI19. `@simd` on f32 loops (M).
      The vectorizer of the machine layer (`@simd`, checked operations,
      TG11) learns f32 loads and stores, reductions in a fixed order and
      strided loads; an explicit `@simd(fast)` asks for reassociation and
      states its accuracy bound.
      Today: TG11's open cases are two reductions; the loops of
      `infer.fd` are not marked.
      Done when: `infer_matvec`, `infer_rmsnorm` and `infer_softmax` marked
      `@simd` show vector instructions in `FID_NAT_DUMP`, the speed-up is
      on the scoreboard, and `@simd` alone leaves the bits unchanged.
      Dec 18, not started: the three loops are f64 loops with a float
      reduction (`acc + w * x`) and `push`. `@simd` alone must keep the
      bits, so the reduction needs an ordered form (vector multiply,
      lanes added in order), which is new MIR on three encoders. The
      vectorizer's part of compiler/nat_ir.fd was being changed by
      another session that day (`--nat` failed the MIR verifier on a
      vector register), so the work was left for a quiet tree.
      Dec 24, later partial: the new f32 AXPY and scaling loops carry
      `@simd`; f32 matvec, RMSNorm and softmax exist but their ordered
      reductions deliberately remain unmarked. The 16-case interpreted
      arithmetic test passes. No FID_NAT_DUMP vector-instruction inspection,
      compiled-backend bit comparison or speed scoreboard run is claimed;
      ordered vector reductions and strided loads remain for another pass.

- [~] AI20. Fused kernels (M).
      Bias and activation, RMS norm, layer norm, softmax and gelu, each in
      one pass over memory.
      Done when: each fused kernel reads its input once (bandwidth of at
      least 80% of the machine's stream bandwidth on large tensors) and is
      within 2 ulp of the same operations composed.
      Dec 18 (written and tested, the bandwidth bar not met):
      `stdlib/fused.fd` has `fused_bias_act` (none, relu, gelu, silu),
      `fused_rmsnorm`, `fused_layernorm`, `fused_softmax` and `fused_gelu`,
      each with an `_into` form that allocates nothing.
      `tests/ml/test_fused.fd` passes 61 cases on run, emit and ccompile
      with the same bytes; the largest distance from the composed
      operations is 0 ulp over 13,275 values. Bandwidth
      (`docs/perf/fused-qinfer-2026-12-18.md`, measured on a loaded
      machine): bias+relu 36% of the stream loop on emit and 57% through
      C, RMS norm 34% / 46%, layer norm 21% / 26%, softmax 10% / 17%,
      gelu under 1%. Open: the 80% bar. The loops are scalar (it waits
      for AI19), `math_exp` costs about 10 ns a call and the erfc of gelu
      about 500 ns. No f32 forms yet.

- [~] AI22. Convolution (L).
      conv2d by im2col with GEMM and by a direct tiled loop, NHWC and
      NCHW, stride, padding, dilation and groups; depthwise; conv1d for
      audio; the transposed convolution; max and average pooling.
      Done when: within 1e-5 of PyTorch on a CPU for each combination
      tested, and the images per second of a ResNet-18-shaped block are on
      the scoreboard.
      Dec 4 (written; run on `fid run` only): stdlib/conv.fd (no
      imports, `cv_` prefix, flat Vec<f64>) adds conv2d by im2col with a
      plain GEMM (`cv_conv2d_im2col`, the default `cv_conv2d`) and by a
      direct loop tiled 4 output channels by 8 columns
      (`cv_conv2d_direct`), in NCHW and NHWC (weights in torch's
      layout), with stride, padding per axis, dilation, groups,
      depthwise with a channel multiplier and bias; conv1d (NCL/NLC),
      conv_transpose2d (stride, padding, output_padding, groups,
      dilation), max_pool2d (dilation; NaN propagates as in torch),
      avg_pool2d (count_include_pad) and layout conversions.
      tests/ml/test_conv.fd checks 50 torch 2.15 float64 cases
      (tests/ml/oracle/gen_conv.py → conv.json, both layouts, conv2d and
      conv1d through both methods) within 1e-5, plus the layout round
      trip, and passes on `fid run`: `PASS conv 78 cases`, 2 min 31 s
      with build/r11/fid.exe. Not supported: padding='same', padding
      modes other than zeros, ceil_mode, divisor_override, backward
      passes, f32. Still needed: tests/ml/check.sh conv on ccompile and
      emit, a blocked/SIMD GEMM, adapters to Tensor/TcTensor, and the
      images/second of a ResNet-18-shaped block on the scoreboard; then
      [x].
      Dec 24, later partial: `quant_ext.fd` adds real q8 NCHW/OIHW
      convolution (stride, padding, dilation and zero points) and
      shape-preserving NCHW max pooling over raw q values. Exact fixtures in
      `test_quant_ext.fd` pass 61 interpreted cases; this does not cover the
      floating-point layout/SIMD/performance gates above.

- [~] AI23. Quantized matmul (L).
      q8 by q8 into i32 (`vpmaddubsw` and `vpmaddwd` on x86, `sdot` on
      AArch64 with the dot-product extension), q4 weights unpacked as they
      are read (AI8).
      Done when: bit for bit the integer reference, and within 2 times
      llama.cpp's Q8_0 and Q4_0 matmul on the same CPU, measured.
      Dec 4 (written; run on `fid run` only): stdlib/qmatmul.fd (`qm_`
      prefix) adds Q8_0·Q8_0 and Q4_0·Q8_0 dot products and matmul on
      GGUF-layout block bytes (`qm_matmul`, `qm_matmul_f32`, which
      quantizes f32 activations to Q8_0 as ggml does with src1) and
      Q8_0/Q4_0 quantization, following ggml's reference C
      (quantize_row_q8_0_ref / q4_0_ref, the generic
      ggml_vec_dot_q8_0_q8_0 / q4_0_q8_0): each 32-element block summed
      as an integer, Q4 nibbles unpacked as read, f16 scales applied in
      f32 in ggml's order. tests/ml/test_qmatmul.fd checks it against
      tests/ml/oracle/gen_qmatmul.py (a NumPy float32 port of those
      functions → qmatmul.json, 40 cases with roundf ties, Q4 clamps,
      integer extremes, subnormal scales): the bytes and per-block sums
      byte for byte and every f32 result bit for bit; `PASS qmatmul 83
      cases` on `fid run` with build/r11/fid.exe (1 min 47 s). The
      integer inner loop is two kernel functions (`qm_block_dot_q8_q8`,
      `qm_block_dot_q4_q8`) a SIMD kernel can replace. Bytes are held
      one per i64 (8 times the real size). ggml's AVX/NEON paths round
      activations differently and sum in another order with FMA, so a
      SIMD llama.cpp can differ in the last bits. Still needed:
      tests/ml/check.sh qmatmul on ccompile and emit; a byte-packed
      buffer; 8/16-bit integer vector lanes or intrinsics (vpmaddubsw,
      vpmaddwd, vpdpbusd, sdot) in nat_enc.fd/pe_ir_enc.fd with
      CPU-feature dispatch; wiring into llm.fd's GGUF path; the timing
      against llama.cpp's Q8_0/Q4_0 matmul (the 2x target); then [x].
      Dec 24, later partial: `quant_ext.fd` now performs actual requantized
      q8 convolution and linear `x @ w^T + b` for vector and batched inputs,
      with accumulator-scale bias. `test_quant_ext.fd` passes 61 interpreted
      cases. The block-packed q8/q4 matmul kernels and their SIMD and timing
      requirements are unchanged and remain open.
      Dec 29 (bit for bit on every backend; within 2x on the C backend;
      the native backends still run the scalar kernel): the weights are
      byte-packed (`QmMat.bytes` is a `Vec<u8>`: a 64x64 Q8_0 matrix is
      4352 bytes), llm.fd loads a GGUF tensor's Q8_0/Q4_0 blocks as they
      are (`llm_gguf_tensor_qmat`) and multiplies through them
      (`llm_qlinear`: the activations quantized to Q8_0 as ggml does
      src1). The dot product is the runtime builtin `p_qm_vec_dot(kind,
      a, ao, b, bo, nb)`: each 32-element block is summed as integers, the
      f16 scales are read from the blocks, and the f32 accumulation is the
      reference's block by block (Q8_0 `sumi * (dx * dy)`, Q4_0
      `(sumi * dx) * dy`), each product its own statement, so no FMA can
      fold one. On x86-64 with AVX2 and F16C (CPUID at run time) the C
      runtime runs a vector kernel (`vpmovsxbw` + `vpmaddwd`; for Q4_0 the
      nibbles unsigned in `vpmaddubsw`, 8 * y removed per pair; eight
      blocks reduced together), elsewhere the scalar kernel; the
      interpreter and the native backends (`pert_qm_vec_dot`) run the same
      scalar operations. `tests/ml/test_qmatmul.fd`: 198 cases pass on
      run, ccompile and emit (fid-dev of Dec 29): the oracle's 103, every
      dot case again against `qm_vec_dot_scalar` (the reference in
      Fides), and 80 adversarial rows (int8 -128 and 127, subnormal
      scales, 1 to 257 blocks, blocks not at offset 0) bit for bit.
      `tests/ml/qmatmul-bench.sh` (Ryzen 7 250, one thread, the dot
      products of one matmul on rows quantized once; ns per dot of 2048
      elements, one activation row): Fides through ccompile with zig cc
      109.7 ns Q8_0 and 123.6 ns Q4_0, with gcc 153.6 and
      165.3; llama.cpp's own x86 kernels from its source: gcc AVX2
      123.9 and 154.8, gcc -march=native (AVX-512 and VNNI
      here) 133.6 and 142.5, clang AVX2 137.9 and
      147.2. With 8 activation rows Fides 117.1 and
      111.1 against gcc AVX2 166.9 and 154.8; with
      256 elements 17.0 and 18.3 against 14.9 and
      16.7. Over the three shapes Fides is 0.70 to 1.24
      of llama.cpp's AVX2 and native builds, and every Fides checksum
      equals ggml's generic one bit for bit. `fid emit`, the scalar
      stand-in, takes 23.8 us: the vector kernel in the
      machine layer (the encoders of nat_enc.fd and pe_ir_enc.fd) is what
      keeps the entry open.

- [~] AI24. Weights in one arena, read once (M).
      `region weights { … }`: every parameter of a model in one arena,
      filled from the file, under `with budget(N)`; a decoder block reads
      the weights in place, with no copy per layer; peak memory and load
      time reported.
      The model now owns one pre-sized packed arena (`Vec<i64>`, two f32
      bit patterns per cell); each layer and embedding/output tensor stores
      only an offset and length. This avoids `Vec<f32>`'s 8-byte cells.
      Safetensors values are read directly from the mapped view into it, and
      GGUF values are dequantized through a reusable bit scratch buffer into
      the same arena. `test_llm_gguf` checks that
      every layer view lies within the single arena and keeps exact logits
      parity. Verified after the final lookup refactor and loader preflight
      on Qwen2.5-0.5B-Instruct: 43.91 s load, 3,354.5 MiB peak working set
      and 2,497.1 MiB peak private bytes (see
      `docs/benchmarks.md`; HNSW and other builds were active).
      Safetensors layer lookup
      compares names without constructing per-layer strings;
      `fid explain --alloc` reports five static loader sites, with the
      pre-sized arena as the sole weight-buffer allocation and no
      successful per-layer name-allocation site. This is a code-level
      allocation-site check, not a runtime allocation counter; the formal
      allocation-count criterion remains open.
      Done when: the 0.5B model of AI37 loads with a number of allocations
      that does not grow with the number of tensors, and the peak and the
      load time are in `docs/perf`.

## C. Formats, and the way in from Python (AI25–AI36)

Proof at the end: `fides.export(module)` in a notebook writes a directory
that Fides loads, and the Fides program gives PyTorch's outputs.

- [~] AI27. GGUF (M).
      A reader for version 3: the header, the metadata values (strings,
      arrays of every type, nested arrays), the tensor infos, the
      alignment; tensor data by type F32, F16, BF16, Q8_0, Q8_1, Q4_0,
      Q4_1, Q5_0, Q5_1 and the K-quants; mapped where the OS has `mmap`,
      read elsewhere.
      Today: nothing reads GGUF.
      Done when: for five public files pinned by sha256 (one per family of
      dtypes, small ones) every tensor's dequantized values equal the `gguf`
      Python package's (f32 and f16 exactly), the metadata is equal, and a
      truncated file is refused.
      Nov 28, stopped by request before verification: stdlib/gguf.fd and
      tests/ml/test_gguf.fd exist. Not verified.
      Verified Nov 29 with ev6-fid4: test_gguf passes on run, ccompile and
      emit (427 cases each: the metadata, the type paths and the dequantized
      values bit-equal to the gguf Python package, a truncated file refused).
      Caveat against the done-when: the five files are written by
      tests/ml/oracle/gen_gguf.py (gguf.GGUFWriter), one per dtype family —
      not yet five public files pinned by sha256.

      Open clause Nov 29: the done-when's five PUBLIC files pinned by sha256 (one per dtype family) — the oracle files are written by gguf.GGUFWriter instead, so the python package is the writer, not an independent reference.
      Scouted Nov 29: small public GGUFs are rare — ggml-org/models has
      tinyllamas/stories260K.gguf and its big-endian sibling (1.1 MB each,
      downloaded and sha256-pinned in tests/ml/data/gguf-public/, not yet
      oracle-wired: the oracle path writes cases with GGUFWriter and a
      reader-extraction does not exist) — but the quant families publish
      only big files (the stories15M quants are 19-27 MB, K-quants start
      at hundreds of MB), so "small ones, one per family" may not be
      satisfiable publicly; the families' coverage is already the
      synthetic files'.

      Verified Nov 29 on fid-cn78d: the oracle wiring exists after all
      (tests/ml/gguf_public.fd + oracle/gguf_public.json). All three
      pinned public files downloaded to tests/ml/data/gguf-public/ and
      sha256-verified -- stories260K (F32), stories15M-q4_0,
      stories15M-q8_0 -- and gguf_public.fd passes 2,236 cases on emit:
      metadata, tensor infos and dequantized values bit-equal to the
      gguf package. 3 of the done-when's 5 families covered (F32, Q4_0,
      Q8_0); F16/BF16 and K-quants have no small public files (the
      entry's caveat stands).

- [~] AI28. ONNX, read (M).
      ModelProto, GraphProto, NodeProto, AttributeProto, TensorProto and
      ValueInfoProto on top of `stdlib/protobuf.fd` (343 lines: the wire
      format, no schema compiler); the opset version; external tensor
      data (location, offset, length).
      Done when: ten public models pinned by sha256 (MNIST, a CIFAR CNN, a
      small BERT, a GPT-2 export among them) parse with every node,
      attribute and initializer named, equal to what `onnx.load` reports
      (the oracle, made once by `gen.py`).
      Nov 28, stopped by request before verification: stdlib/onnx.fd and
      tests/ml/test_onnx.fd exist. Not verified.
      Verified Nov 29 with ev6-fid4: test_onnx passes on run, ccompile and
      emit (2,344 cases each, against the onnx.load oracle made by gen.py).
      Caveat against the done-when: whether the ten models are the pinned
      public set of the entry was not re-checked.

      Later Nov 29: ten models in the oracle — bert-tiny.onnx, the public
      ONNX of huggingface hf-internal-testing/tiny-random-bert pinned by
      sha256, and gpt2-tiny.onnx, a torch export of the GPT-2 architecture
      (learned positions, pre-norm causal blocks, GELU, the tied head;
      a real GPT-2's weights are past a fixture's size) — 8,709 cases pass
      with the current-tree fid on emit, every node, attribute and
      initializer equal to onnx.load. Left against a strict reading of
      the done-when: it asks ten PUBLIC models — four are public pinned
      (the three MNIST, the BERT) — and a CIFAR CNN among them.

      Dec 24, later partial: the legacy `stdlib/onnx_import.fd` compatibility
      layer now delegates protobuf decoding to `onnx.fd` and implements model,
      graph, node, attribute, shape, opset, metadata and tensor conversion in
      both directions. It decodes typed/raw floating-point, integer, bool,
      f16 and bf16 tensors, retains external-data references, loads external
      bytes through the robust reader and assigns stable graph-wide value IDs.
      A real save/load test with exact tensors and raw bytes passes 43
      interpreted cases. Graph-valued attributes and dropped doc/denotation
      fields are not claimed; the ten-public-model compiled gate is unchanged.

- [~] AI30. ONNX to Fides source (L).
      A converter (`fid onnx2fd`) that writes a Fides model with the
      `layer` and `model` sugar and its weights in safetensors, so that
      `fid check` checks the model and the optimizer sees it with the
      program that uses it.
      Done when: for the ten models the generated source passes
      `fid check`, runs with the outputs of AI29, and is at least as fast
      as AI29's reading of the graph.
      Dec 4 (written; 7 models compared on `fid run`): tools/onnx2fd.fd
      converts an ONNX model into Fides source, and stdlib/onnx_gen.fd
      is the runtime those sources use. The source has a weights struct
      loaded from a safetensors file (F64, exact for f32 weights and
      int64 shapes) and a `model N { w, fn forward }` (the `model`
      sugar; `layer` cannot hold weights loaded from a file) whose
      forward is straight-line code with one group of statements per
      node; each node runs with onnx_run's kernels through `og_apply`, a
      one-node graph, since those kernels are private. A node outside
      onnx_run's 35 operators, in another domain or with an attribute
      kind it does not read is refused with the operator and node named,
      and nothing is written; `--ref` prints onnx_run's outputs on the
      same fixed inputs. tests/tooling/onnx2fd-check.sh passes with
      build/r11/fid.exe on mlp, cnn, external, encoder, mnist-8 and
      mnist-12 (gpt2-tiny compared by hand): `fid check` clean and the
      outputs equal onnx_run's bit for bit; attrs.onnx and
      mnist-12-int8.onnx are refused. bert-tiny (586 nodes) converts and
      checks clean, its output not compared. Under `fid run` the
      generated program is not faster than AI29's graph runner
      (gpt2-tiny 67 s against 53 s). Still needed: onnx_run's kernels
      public (and its inline ops in functions) so generated code calls
      them directly and the optimizer sees them; `fid onnx2fd` in
      main.fd; the onnxruntime oracle; the bert-tiny comparison; the
      timing under ccompile/emit; then [x].

- [~] AI31. The PyTorch exporter (L).
      A Python package, `fides-export` on PyPI: `fides.export(module,
      sample_inputs, "model/")` traces the module with `torch.export`,
      writes Fides source (AI30's writer), weights in safetensors (AI25)
      and a `config.json`. This is the user's face of the roadmap: the
      guide "Train in PyTorch, serve in Fides" is written around it.
      Dec 23 (implemented; one of the five model families verified):
      `python/fides-export` provides `fides.export`, traces with
      `torch.export`, converts through the dynamo ONNX exporter and AI30,
      and stages model.onnx, model.fd, model.safetensors and config.json
      before publishing them. AI30's `--weights-path` keeps the generated
      default loader pointed at the final directory rather than the staging
      directory. Seven dependency-free unit tests pass and run in the
      existing static-rust CI job; an installable wheel builds. With real
      CPU PyTorch 2.16, `integration_mlp.py` matched an MLP on 20 random
      inputs with maximum error 4.12e-8. Left: the CNN, ResNet-18, small
      transformer and GPT-2 block comparisons (20 inputs each), wheel
      installation on Linux and macOS as well as Windows, and publication
      to PyPI.
      Dec 24 (native conversion path implemented; model gates not rerun):
      `fides.export(..., converter=...)` accepts a native onnx2fd executable,
      FIDES_ONNX2FD_NATIVE selects one, and an onnx2fd beside fid is found
      without searching scratch builds. The native path invokes the executable
      directly; otherwise the original `fid run tools/onnx2fd.fd` fallback is
      unchanged. config.json records which path ran. Both integration drivers
      accept `--converter`. Eleven dependency-free unit tests pass, including
      native dispatch, native-without-source-writer, explicit discovery and
      publication rollback. Constructing the temporary native converter was
      blocked by concurrency: several fid/zig lanes were active and commit
      headroom was 3,903,893,504 bytes (50,795,499,520 limit minus
      46,891,606,016 committed). No emit build or new model comparison was
      run; the ResNet-18 timeout is not promoted to evidence.
      Done when: `pip install fides-export` works on Windows, Linux and
      macOS; five models (an MLP, a CNN, ResNet-18, a small transformer,
      one GPT-2 block) give PyTorch's outputs within 1e-4 on 20 random
      inputs each; the package's own tests run in CI.
      Dec 29 (the model comparisons pass on Windows and in CI on Linux;
      macOS is cancelled for want of a runner; publication is what is
      left): with CPU torch 2.15,
      python/fides-export/tests/integration_models.py runs the four families
      (cnn, resnet18, transformer, gpt2-block; 20 random inputs each, the
      runners compiled by `fid emit`) against PyTorch, and all pass: the
      largest errors are 8.31e-8, 1.29e-8, 4.81e-7 and 3.07e-7 against the
      1e-4 of the entry (with the MLP of Dec 23 that is the fifth model).
      ResNet-18 and the larger families need the native converter
      (`onnx2fd` beside fid, built with `fid ccompile tools/onnx2fd.fd`):
      the interpreted `fid run tools/onnx2fd.fd` stops at the
      interpreter's 127 MiB heap on ResNet-18's weights. The dynamo ONNX
      exporter is asked not to write external data
      (external_data=False), so a model stays one file. A wheel built from
      the tree installs on Windows with its dependencies and imports from
      site-packages, and the unit tests pass against the installed package;
      a WSL install without dependencies works too. main.yml gains two
      jobs, python-export (ubuntu-latest) and python-export-macos (macos-15,
      ARM64): each builds fid as the platform's build job does
      (scripts/ci/build-fid.sh) and a native converter beside it, builds
      the wheel, installs CPU torch and the wheel, imports it, runs the unit
      tests against the installed package and the four model comparisons
      (scripts/ci-job-count-check.py now pins 26 jobs). The page is
      docs/reference/pytorch-exporter.md. First run (52550871710): on
      Ubuntu with Python 3.12 the wheel builds, installs with torch,
      imports, and its unit tests pass from site-packages; the comparisons
      stopped before the first model on an argument-parsing bug of the test
      (no family on the command line raised TypeError under 3.12; fixed and
      checked under 3.12.3), and that job had started 80 minutes after the
      push because it waited for linux-build's suite lanes, so the two jobs
      build their own compiler now. A second run (52568503725) passed the
      CNN comparison on the compiler the job built (6.65e-08) and lost its
      Linux runner to a shutdown signal in the ResNet-18 comparison, and a
      third the same way. The cause was the compile of the runner, not its
      run: its `main` held one `push` per input value (61,440 for
      ResNet-18), and the Linux machine layer's register allocator grows
      quadratically with a function (34 GiB of commit, then one request of
      16 GiB: BG519), which took the 16 GB runner down. The runner reads
      its inputs from a text file at run time now (`read_inputs` in
      integration_models.py): 762 lines instead of 61,525. The ResNet-18
      runner compiles for x86_64-linux in 3.3 s at 1.08 GiB of peak commit
      (was 48 s and 34 GiB), and that binary, cross-compiled on Windows and
      run under WSL, gives torch's 200 outputs within 1.29e-08 in 2 min at
      428 MB. The four families pass on Windows again with the same
      errors, 83 s for all four. Fourth run (52579254384), with that
      runner: python-export is green on ubuntu-latest (Python 3.12.16,
      torch 2.16.0+cpu): fides-export 0.1.0 installs with its
      dependencies, the 11 unit tests pass against the installed package,
      and the four families pass on the compiler the job built (7.68e-08,
      1.42e-08, 4.49e-07 and 2.73e-07; 10.5 minutes for the job, 2 for the
      comparisons). python-export-macos was cancelled a fourth time: no
      ARM64 macOS runner in its 15 minutes in the queue ("The job was not
      acquired by Runner of type hosted even after multiple attempts"),
      the run's macos-arm64-c having got the one GitHub assigned; a fifth
      run (52582650086), the same. An Intel Mac is no substitute: the
      newest x86_64 macOS wheel on PyTorch's CPU index is torch 2.2.2, and
      the exporter needs the `torch.export` and dynamo ONNX exporter of a
      current release (CI has 2.16). Not yet
      met: a green run of python-export-macos, and
      `pip install fides-export` by name, which needs publication to PyPI
      under the owner's account.

- [~] AI35. TensorFlow Lite models (L).
      `.tflite` FlatBuffers: tables and vtables; the schema of the fully
      connected, conv2d, depthwise conv2d, average pool, max pool,
      softmax, reshape, add, logistic and tanh operators, in float and in
      int8. This is the way in for a TensorFlow user.
      Done when: the MNIST and the CIFAR-10 TFLite models (pinned) give
      the TensorFlow Lite interpreter's outputs within 1e-4 (float) and
      bit for bit (int8).
      Dec 4 (written; not compared with TFLite): stdlib/tflite.fd reads
      .tflite FlatBuffers (model, operator codes, the first subgraph,
      tensors with quantization, buffers including the offset/size form,
      the options of the listed operators; `tfl_open`, `tfl_load`) and
      runs float32 and int8 models (`tfl_run`): conv, depthwise, fully
      connected, pools, add with broadcasting, reshape, logistic, tanh,
      softmax, plus QUANTIZE, DEQUANTIZE, RELU and RELU6, which
      converted int8 models use. Its int8 arithmetic follows TFLite's
      reference kernels as recalled (QuantizeMultiplier, double-rounding
      MultiplyByQuantizedMultiplier, per-channel conv/depthwise, ADD's
      three multipliers, table-based LOGISTIC/TANH, SOFTMAX in both the
      fixed-point and the float-table kernel); floats are computed in
      f64; bad input gives an error, never a panic.
      tests/ml/oracle/gen_tflite.py writes four small models with the
      flatbuffers package, and tests/ml/test_tflite.fd passes 14 cases
      on `fid run` (and fails when the oracle is changed), but against
      the generator's own numpy and Python integer port, not TFLite.
      With TensorFlow installed the generator also builds MNIST- and
      CIFAR-shaped Keras models, converts them to float and full int8,
      and records the interpreter's outputs for both softmax kernels.
      Not supported: uint8, int16 and float16 tensors, custom ops and
      sparsity. Still needed: a TensorFlow run (pinned
      trained MNIST/CIFAR-10 models with --train), checking which int8
      SOFTMAX kernel the reference resolver uses and that the
      LOGISTIC/TANH tables match bit for bit, ccompile and emit; then
      [x].
      Dec 24, later partial: `TflInput`, `TflOutputs` and `tfl_run_many`
      handle every model input and output in subgraph order; the old
      single-input API refuses multi-input models. The standard-library-only
      `tests/ml/oracle/gen_tflite_multi.py` writes deterministic f32 and int8
      two-input/two-output ADD fixtures without NumPy or flatbuffers.
      `tests/ml/test_tflite_multi.fd` passes 52 cases on both run and native
      Windows emit, checking values, shapes, output order, wrong count/type,
      int8 range errors and single-API refusal. The original test still
      passes 14 interpreted cases. These expected values are hand-computed,
      not a TensorFlow oracle; trained MNIST/CIFAR and ccompile remain open.

## D. The inference engine (AI37–AI49)

Proof at the end: a 0.5B model answers from one binary through an
OpenAI-compatible API.

- [~] AI42. Quantized inference, end to end (M).
      A model in Q8_0 or Q4_0 (AI8, AI23, AI27) with f32 activations, and
      its perplexity on wikitext-2-raw (the usual stride of 2048) next to
      the f32 model's.
      Today: `p_quantize`, `p_quantize_q8` and the cast `e ~> T`.
      Done when: for a 0.5B model q8_0 is within 0.5% of the f32
      perplexity and q4_0 within 3%, at 1.5 times the speed of f32 or
      better on this machine.
      Dec 18 (the library written and tested, the bar not measured):
      `stdlib/qinfer.fd` keeps GGUF's Q8_0 and Q4_0 blocks as they are
      (`QiLin`, `QiModel`), multiplies them by f32 activations
      (`qi_matvec_q8`, `qi_matvec_q4`) in a fixed order, runs the decoder
      through one forward path (`qi_forward`) and measures perplexity
      (`qi_perplexity`, stride 2048). `tests/ml/test_qinfer.fd` passes 39
      cases on run, emit and ccompile with the same bytes. On the models
      on disk (`docs/perf/fused-qinfer-2026-12-18.md`): stories260K, Q8_0
      is 0.09% from f32 and Q4_0 13.2%; stories15M, the Q8_0 and Q4_0
      kernels run at 1.5 to 1.8 times the f32 kernel through C and 1.3
      times on emit. Open: the 0.5B model and wikitext-2-raw (neither is
      on disk), a tokenizer for GGUF vocabularies, and the emit speed.
      Found on the way, not fixed: `stdlib/llm.fd` rotates RoPE pairs
      (i, i + d/2) for every model, where llama-architecture files need
      (2i, 2i + 1); stories260K's perplexity is 95.7 with it and 6.56
      without.
      Dec 24, later partial: the separate `quant_ext.fd` q8 operator library
      now has real activation, convolution, pooling and linear computations,
      verified by 61 exact interpreted fixtures. This is not an end-to-end
      GGUF inference change: the 0.5B wikitext perplexity and speed gates
      remain entirely unmeasured.

- [~] AI43. Speculative decoding (L).
      A small draft model proposes k tokens and the target verifies them
      in one pass; the distribution of the output is the target's own.
      Done when: greedy output is identical to the target's alone for 100
      prompts, and a pair of a 0.1B and a 0.5B model accepts at least 1.5
      tokens per step on this machine.
      Dec 3: `llm_speculative_greedy` proposes with the draft KV cache and
      verifies a block plus bonus token in one target causal prefill.
      `test_llm_speculative.fd` passes exact equality on 100 prompts using
      toy2 as both models (1,830 accepted / 464 steps = 3.94 per step) and
      also forces a divergent draft EOS to cover rejection/cache rebuild.
      This validates correctness, not speed: the target uses full-history
      prefill per block, and no 0.1B/0.5B pair was benchmarked.

- [~] AI44. Embeddings and retrieval (M-L).
      Sentence embeddings (a BERT-class encoder through AI29 or AI83),
      cosine similarity, exact search and an HNSW index kept in a file; a
      `rag` helper from chunks to a prompt.
      Today: nothing of the kind in the standard library.
      Done when: on 1M random vectors of dimension 384 the recall@10 of
      HNSW is at least 0.95 of the exact search at a stated build time,
      and a reloaded index gives the same neighbours.
      Dec 3: `stdlib/retrieval.fd` now has cosine similarity, exact top-k,
      a deterministic HNSW index with flat packed neighbor storage (no
      nested mutable Vecs), binary persistence, and a RAG prompt assembler.
      `tests/ml/test_retrieval.fd` passes on ccompile: 10k x 128, M=16,
      efConstruction=200, efSearch=512, recall@10 0.997 against exact
      search across 100 random queries; build 35.043 s; a saved/reloaded
      index returns identical ids and scores. The 1M x 384 gate was not
      completed: an attempt was stopped after 189 s to preserve the host
      (about 3.2 GiB free physical and 7.3 GiB commit headroom while another
      process used about 8 GiB). It produced no recall result. Also still
      open: no BERT-class sentence encoder is wired into the OpenAI
      embeddings endpoint; the retrieval API accepts embeddings from an
      encoder.

- [~] AI47. Production behaviour (M).
      `/metrics` (`metrics.fd`: counters, gauges and histograms in
      Prometheus text); traces (`trace.fd`: a JSON line per span under
      `FIDES_TRACE`); request timeouts; cancellation (`cancel scope;`);
      a limit on concurrent requests with a named refusal; back-pressure
      on streams; a shutdown that finishes the running requests; flat
      memory.
      Done when: a 24-hour run with 16 clients keeps the memory at hour 24
      within 5% of hour 1 with no request failed that the test did not
      cause, the p50 and the p99 latency are recorded, and
      `scripts/leak-check.sh` is clean on the server program.
      Nov 28, stopped by request before verification: the agent was editing
      stdlib/metrics.fd (replacing StringBuilder in metrics_label and
      metrics_text) when stopped: that file may be half edited. Not verified.
      Found Nov 29 (openai-server-check.sh soak, 30 s, 16 clients): every
      production behaviour passes — concurrency limits with the named 429,
      the 504 request_timeout in and out of streams, hang-up cancellation,
      slow-reader isolation, the drain, /metrics, the trace spans — except
      memory: RSS grew 24,160 -> 151,184 KB over 149,055 requests (~480
      bytes a request, linear in requests, p50 3.1 ms/p99 6.7 ms and 0
      failed). The metrics are fixed-bucket and the server avoids
      StringBuilder on the request path: the leak is per-request memory of
      the runtime or the tcp/http layers, not yet localized.
      Dec 3, localized and fixed: the leak was never in the tcp/http
      layers (an err404 traffic mix is perfectly flat single-threaded)
      but in the endpoints' string building, and the mechanism is
      compiler-level: the ownership pass only claims raw memory returned
      from functions named String_* / p_str_* (own_raw_ret,
      compiler/lower.fd:7032 -- the VF16 pattern), so a counted string
      built by hand and returned as an i64 local was NEVER owned and
      leaked whole wherever it was made. The two stdlib constructors
      with that shape are fixed: str_from_bytes (core.fd -- this also
      covers str_join, str_replace and everything built on them: one
      26-byte block per chat request, the whole /metrics text per
      scrape, the whole embedding array per call) and enc_bytes_to_str
      (encoding.fd), both now end in p_str_adopt. Measured on
      serve_fixed2 (emit, Windows): embed 1938.8 -> 43.7, metrics
      3604.5 -> 24.6, chat 169.3 -> ~101 bytes/req.
      Dec 3 later, the decisive experiments. The full
      openai-server-check.sh with the fixes: every production behaviour
      passes (56 error shapes, timeouts, 429s, cancellation, drain,
      metrics, traces) EXCEPT memory. SOAK_S=300 settles the plateau
      question: the growth does NOT saturate -- 1,278,407 requests in
      300 s, RSS 33,084 -> 243,752 KB (+637%), the slope constant at
      ~170 bytes/req from first sample to last. Yet the instrumented
      --leaks server reports ZERO per-request blocks never freed, which
      is contradictory evidence and puts the leak TRACKER itself in
      doubt: the server allocates on worker task threads and the RL16
      debug path (linux_runtime/base.fd) was designed single-threaded;
      under concurrency its global leak list may lose blocks or
      cross-thread frees may never match, making "zero never-freed"
      worthless exactly where it is needed.
      Dec 3, the concurrency discriminator (serve_fixed2, 30 s windows,
      16 concurrent keep-alive clients): err404 grows 34.7 bytes/req at
      16 clients where it was 0.0 at one client, and chat grows 127.8
      bytes/req. Two distinct leaks: (1) ~35 bytes/req in the
      accept/spawn/read machinery itself, present only under concurrency
      -- the signature of cross-thread frees stranding in per-thread
      heaps (connection/task state allocated on the accept thread,
      dropped on a worker) or of a race in the runtime's remote-free
      path; and (2) ~93 bytes/req additionally in the chat endpoint's
      request/response temporaries. Where to dig: the task spawn/finish
      path in the runtime (who frees the task state and on which
      thread), pe_free_raw's remote-free list drain, and the endpoint
      temporaries with the own-series repro method that caught
      str_from_bytes (nested returns of counted values across function
      boundaries are the pattern to try first).
      Dec 3 final, the hunt escalated with a minimal repro (no server):
      build/ai47hunt/taskalloc.fd churns task_go/task_run/task_result
      rounds of 64 tiny tasks and grows RSS LINEARLY at ~160 MB/s --
      and the bisected variant with an EMPTY task body (taskempty.fd,
      the worker returns immediately, zero user allocation) still grows
      ~943 MB in 6 s. The task MACHINERY itself strands memory per task
      spawn/join on Windows emit: the control block, the result slot,
      or the green-thread stack lifecycle (the XT46 deferred-munmap fix
      was verified on FreeBSD; the Windows task path never got the same
      scrutiny). This is a runtime bug in every concurrent Fides
      program, not an openai_server problem -- and it fully explains
      both discriminator leaks: err404 traffic spawns exactly one task
      per connection with minimal work (35 bytes/req once spread over
      keep-alive rounds), chat traffic the same plus its real per-task
      temporaries. Where to dig first: who frees the task control block
      and result slot after task_result, whether green-thread stacks
      are recycled or mmap-per-task in the win32 runtime, and whether
      either free lands on a heap whose owner is the accepting thread
      (the remote-free drain only runs on the owner's slow path -- a
      thread that never exhausts a size class never reclaims what
      workers freed remotely; pe_rf_drain, linux_runtime/base.fd:450).
      Repro binaries and sources are in build/ai47hunt/.
      Dec 3 night, the fix hunt narrowed it further. FIRST fix applied
      (conc.fd, in tree): a task's control block was NEVER freed for
      non-detached tasks -- pert_co_result read the result and nothing
      reclaimed the ~240-byte block, ever. Now the joiner claims the
      block (state 3 at t+160) and exactly one of joiner/finish/detach
      frees it through the existing CAS protocol. Necessary but NOT
      sufficient: the empty-task repro still grows ~974 MB in 6 s with
      the fix, the same slope as before. The dominant leak is therefore
      the per-task STACK: pe_task_stack_new mmaps PE_TASK_STACK (256
      KB) + guard per task on Windows (BG249 partial-commit), and
      pe_co_finish's PE_SYS_MUNMAP apparently never releases it -- the
      prime suspect is win.fd's munmap implementation mishandling the
      BG249 partial-commit case (VirtualFree MEM_RELEASE requires the
      allocation base and size 0; a size-passing or partial-free
      implementation fails or leaks the reservation). Evidence fits:
      ~6.5 KB of RSS per empty task (the few pages the context switch
      touches) plus 256 KB of commit charge per task. Where to dig:
      win.fd's PE_SYS_MUNMAP/PE_MMAP_TASK_STACK path -- verify what
      VirtualFree call is actually made for a task stack; the correct
      fix is either releasing the whole reservation at finish or
      recycling stacks per worker (a free list keyed by nothing --
      stacks are interchangeable -- would also end the mmap/munmap
      churn). Repro: build/ai47hunt/taskempty.exe vs taskempty_fixed.exe
      (the control-block fix alone), 6-second RSS measurement.
      CORRECTION same night: that hypothesis is refuted by measurement.
      taskempty_fixed's private bytes grow in lockstep with RSS (ratio
      exactly 1.0 over 797 MB of growth): the stranded memory is
      COMMITTED small blocks inside the allocator's heaps, not
      unreleased virtual reservations -- win.fd's munmap is exonerated.
      So the leak is in the heap layer after all: either the per-task
      allocations (control block, queue nodes, result machinery) are
      freed remotely and never drained (the pe_rf_drain slow-path
      problem first suspected), or some per-task small allocation is
      never freed at all. The control-block fix is in the tree but did
      not move the slope, which means either its claim path does not
      engage in practice (verify with a counter print) or it is not the
      allocating remainder. Next measurement, decisive and cheap: count
      pert_malloc/pert_free calls per size class in the churn repro --
      the class whose count grows without bound names the leaking
      allocation exactly.
      Dec 3 verification on current stdlib sources, 30 s each, 16 clients:
      `BACKEND=ccompile` passes all server checks and is flat at 7,848 ->
      7,756 KB (-1.2%) over 216,966 requests (p50 2.1 ms, p99 4.8 ms,
      zero failures). `BACKEND=emit` passes the functional checks but
      reproduces allocator growth: 13,344 -> 48,400 KB (+262.7%) over
      201,059 requests (p50 2.3 ms, p99 5.1 ms, zero request failures).
      The emit task/heap leak therefore remains unresolved. Neither
      24-hour stability nor the server `--leaks` gate is satisfied.
      A separate idle `emit --leaks` server smoke exits 0 but reports
      46 blocks / 1,872 bytes still live (24 Vec_new, 20 main-owned Vec,
      and 2 HashMaps); it is not a clean ownership gate.
      Dec 3 follow-up: removed two per-request Vec constructions from
      metrics accounting and cached the stub vocabulary, then reran
      `BACKEND=emit` for 30 s with 16 clients. Functional checks still pass,
      but RSS grew 12,076 -> 33,560 KB (+177.9%) over 124,682 requests
      (p50 3.6 ms, p99 8.7 ms, zero request failures). This does not fix or
      localize the task/heap leak; AI47 remains open.
      Dec 3 late-night measurement and fix: with `FID_LEAK_ALLOC_COUNTS=1`,
      `--leaks` now prints PE allocator allocation/free counts by size class.
      In the instrumented server the unbounded class was class 8: before the fix, 14,028
      allocations against 39 frees in 10 s, with 13,981 live blocks at
      `pe_time_100ns <- pert_clock_now_ms`. `pe_time_100ns` allocated an
      8-byte FILETIME buffer on every clock call and never freed it; it
      now frees that buffer before returning. This, not the remote-free
      drain or stack release, was the dominant emit soak leak. The task
      control-block reclaim is fixed too: `task_result` is documented as
      consuming the handle, and the PE/Linux finish/detach/result paths use
      a CAS state machine (0 initial, 1 detached, 3 result-read, 4 finisher
      done, 2 claimed) so exactly one path frees the block after the
      finisher's last access.
      Validation: the empty-task churn repro stayed flat after worker and
      arena warm-up (about 3.3 million tasks in 8 s; working set 5.3 ->
      5.4 MiB, private bytes 103 -> 104 MiB). `test_tasks`,
      `test_task_interleave` and `test_machine_tasks_once` pass on emit.
      The full `openai-server-check.sh` emit run with `SOAK_S=30` and 16
      clients passed again after the fix: 134,491 requests, zero failures,
      p50 3.4 ms, p99 7.8 ms, RSS 8,392 -> 8,500 KB (+1.29%), on a loaded
      machine. A 10 s instrumented server after the fix had class 8 nearly
      balanced (14,137 allocations, 14,129 frees) instead of the previous
      unbounded growth. A full `verify.sh` run was attempted afterward but
      did not complete: the Rust harness again stalled in the pre-existing
      expected-fail case `test_bg240_alias_cycle_fail.fd` (a type-alias
      cycle case unrelated to this runtime change), so no full-suite pass is
      claimed.
      Remaining gate: the `emit --leaks` server self-test is functionally
      clean but still reports a fixed 88 blocks / 3,255 bytes at exit,
      independent of traffic. Merely importing `openai_server` and returning
      produces the same report, so these are startup/global-owned Vecs,
      strings and maps (process-lifetime values under the current ownership
      rules), not per-request growth. Import bisection accounts for the
      whole fixed set: 20 world-module empty Vec headers (the fake file,
      network, socket and simulation state imported through fs/http/trace),
      10 empty Vec headers in metrics' process-global metrics_srv, 13 empty
      Vec headers and 2 empty HashMaps in openai_server's empty engine/tokenizer
      handle and cached stub vocabulary, plus that vocabulary's 42 counted
      strings and one 512-byte Vec buffer. `bash scripts/leak-check.sh
      release/fid.exe tests/tooling/openai_server_selftest.fd` matches the
      expected output but fails the zero-blocks clause with the same 88
      blocks / 3,255 bytes. Making that clause pass requires a deliberate
      process-global ownership/cleanup design (or a justified leak-check
      baseline for startup-owned state), not another per-request server fix.
      The strict leak-check gate is therefore still not clean, and the
      24-hour soak has not been run. AI47 remains open.

- [~] AI48. A hard memory ceiling (M).
      `with budget(N)` on the regions that hold the weights, the cache and
      the activations, enforced at run time for each request: a request
      that would cross it is refused before anything is allocated, with
      what it asked for and what was left.
      Today: budgets are compile-time checks (roadmap.md: "only
      compile-time budgets … exist; no run-time memory limit"); the KV
      region counts what `p_kv_cache_new` allocates.
      Done when: a server started with a budget never allocates more than
      it under adversarial requests (long contexts, many sequences),
      checked with the checked allocator (`--checked-alloc`); a refused
      request gets a named answer and the server keeps serving.
      Dec 3 validation: the generated-C allocator already honors
      `FID_MEM_LIMIT` globally. A ccompiled 200,000-element Vec under
      `FID_MEM_LIMIT=512K` refused an allocation at 196,608 bytes in use,
      named the 393,216-byte request, and exited 125 before it happened.
      This validates the hard process ceiling, not the server done-when:
      allocator exhaustion currently terminates the process instead of
      returning a request-level refusal and keeping the server alive.
      Dec 3 later: `llm_preflight_weight_arena` now compares the packed
      arena size with `FID_MEM_LIMIT` before allocating the weight buffer.
      A ccompiled Qwen2.5-0.5B load under `FID_MEM_LIMIT=1G` refused the
      2,520,669,696-byte arena against the 1,073,741,824-byte limit before
      allocation. This is a loader guard, not request-level accounting:
      it does not subtract current heap use or reserve KV/activation bytes.
      Remaining: estimate current remaining budget and concurrent request
      reservations, return a named graceful server response, and pass the
      adversarial server test under `--checked-alloc`.

- [~] AI49. One call to load a model (M).
      `llm_load("qwen2.5-0.5b-instruct")`: the format (GGUF, safetensors
      with a config, ONNX); the architecture from a table (Llama, Llama 3,
      Mistral, Qwen2, Qwen3, Gemma 2, Gemma 3, Phi-3, GPT-2); the
      tokenizer (AI33); the weights in one arena (AI24).
      Done when: ten pinned models load and generate, and a model whose
      architecture or operation is missing is refused after its config and
      before any weight is read, naming what is missing.
      Dec 3: both halves of the done-when verified on ccompile.
      tests/ml/test_llm_zoo.fd loads ten pinned fixtures -- toy2 plus nine
      tiny zoo models (tests/ml/oracle/gen_llm_zoo.py) varying the
      implemented matrix: llama/mistral/qwen2 architecture names, attention
      bias on/off, tied and untied embeddings, rope theta 1e4/1e6, GQA
      ratios 4/2/1, 1-3 layers -- and greedy-generates from each:
      `PASS llm_zoo 10 models`. The refusal ordering is proven end to end:
      a MambaForCausalLM directory with NO weights file panics with
      "refusing ... before reading weights: unknown architecture
      'MambaForCausalLM'", never the missing-weights error. Honest gaps
      still open: the zoo covers the llama-family config matrix rather
      than architecturally diverse models (Qwen3/Gemma/Phi-3/GPT-2 are
      REFUSED by name, not loaded); ONNX is detected and refused, not
      loaded. AI24 now uses one packed weight arena and has a measured 0.5B
      load/peak sample; its formal allocation-count gate remains open (see
      AI24).
      Dec 3 later: GGUF weight loading implemented (the gap above).
      llm_load_gguf reads the config from the gguf metadata
      (embedding_length, head counts, rope freq_base, rms epsilon, tied
      embeddings from output.weight's absence, qkv biases from blk.0's
      bias tensors) and the tensors with ggml names, dequantized to f32
      by the existing gguf.fd reader (Q2_K-Q6_K/Q8_K/Q4_0/Q8_0/F16/BF16/
      F32/F64); the physical ggml matrix order is byte-for-byte the
      safetensors [out, in] order, so the same transpose treatment
      applies. Refusal naming the architecture runs before any weight is
      read, as with safetensors. Verified by tests/ml/test_llm_gguf.fd
      against tests/ml/data/llm/toy2.gguf (oracle/gen_llm_gguf.py converts
      the toy2 safetensors checkpoint): logits of the GGUF load match the
      safetensors load EXACTLY bit for bit, greedy generation matches
      token for token, the llm_load dispatcher returns format "gguf".
      Dec 3: `tokenizer_load_gguf` now reads tokens, merges, scores and
      token types; `llm_load` prefers this metadata and falls back to
      neighboring tokenizer.json. `test_llm_gguf.fd` copies the fixture to
      a path with no tokenizer.json and verifies identical token ids.
      The llama.cpp SentencePiece-BPE path is used for llama/spm metadata;
      score-driven merging parity still needs a real Llama/Mistral fixture.
      Quantized-tensor inference runs dequantized to f32 (AI42's true
      quantized matmul is the performance half, still open); a real
      llama.cpp-family GGUF (a Llama/Mistral Q4_K_M as users actually
      have them) has not been loaded yet, only the f32 toy conversion.
      Dec 24, later partial: safetensors Qwen3 and Phi-3 now map onto the
      decoder instead of being refused. Qwen3 loads per-head q/k RMSNorm gains
      into the arena and applies them before RoPE in prefill, KV and batched
      paths. Phi-3 splits fused QKV weights and optional biases into the same
      three transposed arena tensors. Non-null `rope_scaling` and partial
      rotary factors are refused from config before weights. Independent
      NumPy float32 full-logit oracles pass `PASS llm_qwen3 1681 cases` and
      `PASS llm_phi3 1126 cases`; existing Llama prefill also passes 1691.
      Gemma2/3 and GPT-2 remain explicitly refused, ONNX loading remains
      absent, and no real pinned Qwen3/Phi-3 checkpoint was available.

## E. The Python bridge and the tools (AI50–AI59)

Proof at the end: `pip install` a wheel, import it, hand it a NumPy array,
get the result without a copy.

- [~] AI51. A CPython extension (L).
      `fid build --pyext module.fd`: a module against the stable ABI
      (abi3) with a method table; arguments of i64, f64, str, bool and
      arrays (AI52); a Python exception where Fides returns an error or
      panics; the GIL released around a long computation; wheels for
      Windows x64, Linux x86-64 and ARM64, macOS x64 and ARM64, built in
      CI. The prototypes of `Python.h` as `stdlib/sdl2_h.fd` has a C
      library's.
      Today: nothing extends or embeds CPython; `docs/guides/from-python.md`
      is a guide for people.
      Done when: `pip install` of a wheel and `import` call a Fides
      function on the five platforms, and a guide page takes a newcomer
      through it.
      Dec 25, partial: `tools/fides_pyext.py` builds CPython limited-API
      3.8 extensions and canonical `cp38-abi3-*` wheels through
      `fides_call`; compiler source adds `fid build module.fd --pyext`.
      Signed and unsigned 64/32-bit integers, f64/f32, bool, str and void
      are supported. The GIL is released around every Fides call, a panic
      becomes `RuntimeError`, returned strings are freed with
      `fides_str_free`, and arrays are explicitly refused for AI52 rather
      than copied. Five dependency-free unit tests pass. On Windows x64,
      `pyext-wheel-check.py` built
      `pyext_math-0.0.0-cp38-abi3-win_amd64.whl`, installed it with real
      `pip install --target --no-index --no-deps`, imported it, and passed
      scalar, string, bool, float and panic checks. The other four platform
      legs, CI wheel builds, arrays, and the source-only compiler CLI route
      remain open.

- [~] AI52. NumPy arrays without a copy (M).
      The buffer protocol on a Fides tensor (`__array_interface__`) and
      DLPack in both directions (`__dlpack__`, `from_dlpack`): a NumPy
      array given to Fides is worked on in place, and a tensor returned is
      a NumPy view. The buffer lives while either side holds it (the owner
      count of proposal 0004).
      Done when: `np.shares_memory` is True in both directions, a use
      after the other side let go is caught by the checked allocator in a
      test, and a 4096² matmul through the bridge costs the kernel's time
      and no more (measured, the copies counted).
      Dec 4 (written, not run): stdlib/python.fd (AI53's module) gains
      `py_nd_view`, a `PyNdView` over a C-contiguous
      float64/float32/int64 NumPy array read from `__array_interface__`,
      holding a reference to the array (which also makes NumPy refuse a
      resize; strided, masked and other dtypes refused with an Err), and
      `py_nd_from_dlpack`, the same from a "dltensor" capsule held
      unconsumed so the producer's deleter runs at release.
      `py_nd_buf`/`py_nd_buf_numpy` give NumPy a Fides block
      `[owners][next] data` through a `_fides_nd.Holder` with
      `__array_interface__`: each live holder is one owner (ctypes adds
      1 when it is made, its `__del__` takes 1 off), Fides's release is
      another, and a block released while NumPy still holds it waits on
      a pending list for `py_nd_collect` (the GIL serializes the owner
      word). tests/ml/test_numpy_bridge.fd checks np.shares_memory both
      ways, in-place writes seen on both sides, the owner count, a
      pending block freed after the last array goes, refused arrays and
      DLPack both ways; tests/tooling/numpy-bridge-check.sh runs it;
      docs/stdlib/python.md has the section. Both .fd files and
      test_python_embed.fd pass `fid check`. Still needed: run
      numpy-bridge-check.sh and python-embed-check.sh with NumPy on
      Windows, Linux and macOS; a checked-allocator use-after-release
      test (the Fides side panics on a released handle today); the 4096²
      matmul measured with copies counted; a Fides-made DLPack capsule
      (needs a C-callable Fides deleter) and the zero-copy path into
      stdlib/tensor.fd; then [x].
      Dec 18 (fid-1308, Python 3.14.0 with its
      python3.dll, NumPy 2.4.3, Windows):
      tests/tooling/numpy-bridge-check.sh, all
      passed on ccompile and emit in 17 s (a NumPy
      array as a Fides view, Fides buffers in NumPy
      with the owner count following the arrays,
      DLPack both ways); tests/tooling/
      python-embed-check.sh, all passed on both in
      25 s (NumPy's sum and arange, a matplotlib
      PNG of 17,636 bytes, 1e5 calls, an
      exception's text). Left: the Linux legs (a
      Linux fid and a Python with NumPy in WSL),
      the macOS leg, the checked-allocator
      use-after-release test, the 4096² matmul
      with the copies counted, a Fides-made DLPack
      capsule and the zero-copy path into
      stdlib/tensor.fd.

- [~] AI53. Calling Python from Fides (M).
      Embedding: `py.import("numpy")`, calls, conversions both ways,
      reference counting per call, the GIL around threads; the link to
      `libpython` (`python3x.dll` on Windows) documented for each platform.
      Done when: a Fides program calls NumPy and matplotlib (a plot written
      to disk) on the three systems in CI, and 1e5 calls grow the memory
      of the process by less than 1 MB.
      Dec 4 (written, not run): stdlib/python.fd embeds CPython through
      the stable ABI (3.8 and later), loaded at run time with
      p_dl_load/p_dl_find (FIDES_PYTHON_LIB, else python3.dll,
      python3XY.dll, libpython3.X.so, .dylib and the macOS framework
      paths; `py_candidates`), and re-opens libpython RTLD_GLOBAL on
      Linux and macOS (`py_promote_global`) so NumPy's extension modules
      resolve. It has a PyObj handle released explicitly (`release`,
      `py_dup`; no `drop`, since a struct's drop runs at function exit,
      not per loop iteration, and would release a returned local),
      import/attr/call/call_kw/call_method, conversions both ways
      including `py_to_vec_f64` over NumPy arrays, Python exceptions as
      Err text, py_run/py_eval through exec/eval in __main__, and the
      GIL helpers. tests/ml/test_python_embed.fd checks a NumPy sum and
      arange, a matplotlib PNG, 1e5 calls with a sys.getallocatedblocks
      bound, and an error; tests/tooling/python-embed-check.sh runs it
      on ccompile (and emit on Windows) against the libpython it finds;
      docs/stdlib/python.md has the per-platform notes. Both .fd files
      pass `fid check`. Still needed: run the check on Windows, Linux
      and macOS with numpy and matplotlib installed (a CI lane), measure
      process memory growth over 1e5 calls (under 1 MB), list the module
      in docs/stdlib/index.md; then [x].

- [~] AI54. A Jupyter kernel (M).
      The REPL behind the Jupyter protocol (over WebSockets with
      `stdlib/wss.fd`, or over ZMQ: the first decision of the entry), with
      execution counts, rich display (AI55), an interrupt
      (`cancel scope;`) and errors with their source line.
      Today: `fid repl` runs line by line; `fid notebook <file.fd>`
      renders a Fides file as an HTML page of text and code cells, and
      can run it once.
      Done when: a notebook of ten cells (text, code, a plot, an
      interrupted long cell, a failing cell) runs in JupyterLab on this
      machine, and `jupyter kernelspec list` shows `fides`.
      Dec 4 (written, not run): tools/jupyter_kernel.fd is a Jupyter
      kernel that speaks ZMTP 3.0 itself over the stdlib's TCP sockets
      (ROUTER shell/control/stdin, PUB iopub, REP heartbeat; NULL
      mechanism, PING/PONG; protocol 5.3 messages signed with
      HMAC-SHA256), with editors/jupyter/kernel.json (interrupt_mode
      message) and docs/guides/jupyter.md. Each cell runs as `fid run` of
      a program made from the session's kept definitions plus the cell
      (`jk_split`, `jk_run_cell`); its last expression becomes
      execute_result with the execution count, errors name
      `cell[n]:line`, `@@fid-display <mime>` blocks become display_data
      (AI55), control and heartbeat stay served while a cell runs, and
      interrupt_request kills the child. `fid check` of the tool passes;
      tests/tooling/jupyter-kernel-check.py (jupyter_client or its own
      ZMTP client: kernel_info, signatures, heartbeat, an execute giving
      42, shutdown) was not run. The tool has its own HMAC and UUID:
      with kdf.fd or uuid.fd imported the tool's check failed with 12
      E059 errors from crypto.fd's @secret HMAC, placed on the tool's
      lines (a bare `use kdf;` checks clean, so it depends on what the
      importer calls; not reduced yet). Still needed: build the kernel
      and run the check (also with ZMTP=1); confirm
      p_co_wait_fd/p_co_recv outside a task on the C runtime (else run
      the loop as one task); the ten-cell notebook in JupyterLab and
      `jupyter kernelspec list` showing fides; variables across cells,
      streaming output, and `cancel scope;` for interrupts; then [x].
      Dec 24, later partial: the harness now supports `BUILD=emit` and the
      explicit Windows native target. `BUILD=emit ZMTP=1` passes the raw
      ZMTP integration: signed kernel_info, heartbeat, execute result 42,
      SVG display_data, function definitions across cells and clean shutdown.
      This does not prove variable persistence, streaming, JupyterLab or
      interrupt acceptance; those clauses and the kernelspec check remain.

- [~] AI55. Plots without Python (S-M).
      `stdlib/plot.fd`: line, scatter, bar, histogram, heatmap (an
      attention map, a confusion matrix) and an image; SVG and PNG
      (`zlib_compress` is in `compress.fd`); the loss curve of a training
      run.
      Today: nothing plots; the migration path of positioning.md ends at
      the binary.
      Done when: the six plots render in a browser and in the kernel (AI54)
      from a Fides program, the PNGs decode with Python's PIL, and the loss
      curves of AI86 are in docs.
      Nov 28, stopped by request before verification: stdlib/plot.fd edited,
      tests/ml/test_plot.fd and tests/ml/plot/, docs/stdlib/plot/ exist. Not
      verified.
      Verified Nov 29 with ev6-fid4: test_plot passes on ccompile and emit
      (123 cases each - the six plot kinds, the PNGs decoded with Python's
      PIL in the test harness). Open against the done-when: rendering in
      the kernel waits for AI54; the loss curves of AI86 are not in docs
      yet.

      Open clauses Nov 29: rendering in the kernel (AI54) and the loss curves of AI86 in docs — both dependencies are themselves open.
      Dec 7: the AI86 curves/numbers are in docs (docs/perf/ml-training-mnist.md); kernel rendering still waits on AI54.
      Dec 24, later partial: `plot_display_svg`, `plot_display_png` and
      `plot_display_html` emit the kernel's `@@fid-display` protocol.
      `tests/ml/test_plot.fd` passes 123 interpreted cases, and the native
      raw-ZMTP kernel run observes SVG `display_data`. PNG/HTML helper
      emission is implemented but only SVG rich display was exercised end
      to end in this pass; the full six-plot JupyterLab gate remains open.

- [~] AI57. `fid profile` for operations (M).
      The time, the calls and the peak memory of each operation of a model
      run (an operation is a tensor function), and a timeline in the
      Chrome Trace Event format that a viewer opens.
      Today: `fid profile` times functions; `trace.fd` writes a JSON span
      per call of the traced library functions under `FIDES_TRACE`;
      `fid explain --alloc` lists the allocation sites.
      Done when: a profile of the prefill of the 0.5B model names the ten
      operations that take the most time with their share, and the trace
      opens in a trace viewer.
      Nov 28, stopped by request before verification: stdlib/op_profile.fd,
      tests/bootstrap/test_ai57_op_profile.fd and
      tests/tooling/ai57-op-trace-check.sh exist. Not run by the parent; the
      compiler changes are not in any built fid (the tree type-checks: `check
      compiler/main.fd` no errors).
      Verified Nov 29 with ev6-fid4 (the changes are in it):
      ai57-op-trace-check.sh passes - on run and on ccompile the timeline is
      Chrome Trace Event JSON (15 complete events, checked with Python's
      json) and the report ranks the operations (6 matmul calls counted).
      Open against the done-when: the profile of the 0.5B model's prefill
      waits for AI37.

      Open clause Nov 29: the profile of the prefill of the 0.5B model naming the ten costliest operations with their shares — the machinery is verified, the model run is not yet made.

- [~] AI58. `fid audit --model` (M).
      Loads a model file and, without running it, reports the
      architecture, the operations, the dtypes, every intermediate shape
      (a dry run with a symbolic batch and length), the parameters, the
      weight bytes, the activation bytes for a context length, and whether
      each operation has a kernel on the chosen device.
      Today: `fid audit` reports the unsafe code a program reaches.
      Done when: the report for ten pinned models agrees with the
      safetensors metadata and with torchinfo, and an operation without a
      kernel is named before a server starts.
      Dec 4 (written; run on `fid run` only): stdlib/model_audit.fd
      (`model_audit`, `model_report_text`/`model_report_json`,
      `model_audit_preflight`) and tools/audit_model.fd (named so
      because a tools/model_audit.fd beside it would shadow the stdlib
      module) audit a safetensors or GGUF file from its header alone:
      tensors, parameters and buffers (BatchNorm statistics as buffers,
      as torchinfo counts them), weight bytes per dtype, the
      architecture (decoder, cnn, mlp, generic), a dry run of every
      operation's shape in symbolic B and T, KV-cache and prefill
      activation bytes, and which operations have a cpu kernel (what
      llm.fd and nn_layers.fd run; gpu: none, every operation missing);
      the tool exits 3 when some operation has no kernel.
      tests/ml/test_model_audit.fd passes 211 cases on `run` with
      build/r11/fid.exe against gen_model_audit.py's five synthetic
      models (a llama-shaped and a Qwen3-shaped decoder, an MLP, a CNN,
      a Q8_0 GGUF), whose totals come from safe_open and GGUFReader and
      whose shapes and bytes come from a real torch forward. Still
      needed: `fid audit --model` in main.fd's `cmd_audit` (a child `fid
      run` of the tool, since stdlib json.fd's names clash with
      compiler/json.fd's; plus --model, --device, --ctx and --batch in
      `fid_known_flags`, and the installer shipping
      tools/audit_model.fd); the ten pinned real models; a torchinfo
      cross-check; ccompile/emit lanes; the preflight called by the
      server before it starts; then [x].

## F. The trust layer (AI60–AI65)

Properties of a model that the compiler enforces. PyTorch, llama.cpp and
ONNX Runtime have none of them. Lean has the first by construction (its
dependent types give sized arrays) and none of the rest, which are about
the machine a program runs on.
Proof at the end: a decoder whose shapes are checked at compile time, whose
forward pass is pure by type, under a hard memory ceiling, with signed
weights.

- [~] AI60. Shapes checked at compile time (L).
      `Tensor<f32, [B, T, D]>`: the dimensions are comptime values
      (generics and comptime exist), symbolic ones unify, a matmul of
      `[B, T, D]` by `[D, F]` type-checks and one by `[T, D]` does not,
      broadcasting is computed by the type checker; shapes known only at
      run time stay dynamic.
      Today: `stdlib/shape.fd` (147 lines) asserts at run time and says the
      compile-time checks come later; positioning.md §6 advertises "shape
      mismatch = compile error".
      Not unique to Fides: a dependent type system (Lean's) has sized
      vectors by construction. Its value here is having it in a language
      that needs no runtime and asks for no proofs.
      Done when: 20 conformance tests (10 with `//! error:`) in
      `tests/conformance`; the decoder of AI37 written with shape types
      passes `fid check`; the error names both shapes and the dimension
      that differs.
      Dec 18 (built; one clause short): compiler/shapecheck.fd runs
      after the type checker on programs that write a shaped type. A
      dimension is an integer, an integer constant's name, or a name that
      is one size through a signature; a call binds the names and checks
      every later use; `a @ b` is `[.., M, K]` by `[K, N]`; the
      arithmetic operators broadcast (stdlib/tensor.fd does the same at
      run time); `transpose` reverses; a declaration, an assignment and
      a result must have the value's shape. A plain `Tensor` stays
      dynamic. An error names both shapes and the dimension:
      "`lin`: argument 2 is [4, 5] where parameter `w` is [D, F]:
      dimension 0 differs: D is 3 from argument 1, but 4 here."
      20 conformance tests, 10 of them `//! error:`
      (`tests/conformance/s3_2_shape_*.fd`), pass with a one-stage build
      of the tree. `tests/ml/test_shape_decoder.fd` is a decoder block
      written with shape types (RMS norm, single-head causal attention,
      the residual adds, a gated MLP, the head) that passes `fid check`
      and runs on run, emit and ccompile. Open: that block is on f64
      `Tensor` values with one head; stdlib/llm.fd itself (f32 buffers,
      grouped-query attention, RoPE) is not rewritten with shape types.
      A shape is not checked at run time where a plain `Tensor` is
      given to a shaped declaration. positioning.md §6 was not revised.

- [~] AI61. Differential privacy that means something (M-L).
      `@dp(epsilon=N)` today adds noise and counts epsilon (`p_dp_noise`,
      `p_dp_budget_reset`, `p_dp_budget_check`). Add the mechanism behind
      the number: DP-SGD (a gradient clipped per example, Gaussian noise on
      the sum, an accountant from Rényi differential privacy to a pair
      (ε, δ)), the sampling rate and the number of steps as inputs, epsilon
      reported at each step.
      Done when: the clipped and noised gradient of a DP-SGD step equals
      Opacus's on the same batch within tolerance, the accountant's epsilon
      equals Opacus's RDP accountant within 1e-6, and a step that would
      cross the budget is refused.
      Dec 4 (written; run on `fid run` only): stdlib/dp_sgd.fd (stdlib/dp.fd stays the runtime shim) adds per-example clipping (Opacus's min(1, C/(norm+1e-6))), Gaussian noise sigma·C on the sum and the mean over the expected batch size (`dp_noised_grad`, seeded `dp_noised_grad_seeded`), Opacus's RDP accountant for the subsampled Gaussian ported function for function (`dp_compute_rdp` with integer and fractional orders, log erfc from Cody's rational functions, the default orders, the improved RDP-to-(ε, δ) conversion in `dp_privacy_spent`), `DpAccountant` with `dp_epsilon` and `dp_step_allowed`, and `DpSgd`, which reports epsilon at each step and refuses a step that would cross the target (parameters and accountant unchanged). tests/ml/test_dp_sgd.fd passes 71 cases on `fid run` (epsilon within 3.6e-14, the MNIST setting's 2.5966 to the last bit; gradient within 1e-12) against tests/ml/oracle/dp_sgd.json, written by gen_dp.py from Opacus 1.x's formulas copied into it, since opacus is not installed (gen_dp.py asserts agreement with Opacus within 1e-9 when it is). Still needed: regenerate with opacus installed, tests/ml/check.sh dp_sgd on ccompile and emit, and `@dp(epsilon=N)` wired to the accountant in the compiler; then [x].
      Dec 18 (the same build): tests/ml/test_dp_sgd.fd passes on
      run, ccompile, emit and --nat: `PASS dp_sgd 71 cases`, the
      worst epsilon difference from the RDP accountant
      0.00000000000003552713678800501. Left: the oracle regenerated
      with Opacus, and @dp(epsilon=N) wired to the accountant.

- [~] AI64. The same output bytes everywhere (M).
      The same model, prompt, seed and device give the same output across
      runs, across two builds of the compiler and across Windows, Linux
      and macOS wherever the kernels are deterministic (AI12); a
      `--deterministic` flag turns every other path off.
      Today: `tests/determinism` holds one program (`walks_map.fd`).
      Done when: 10 prompts and 3 models give the same sha256 of the output
      on the three systems in CI, with and without the flag.
      Dec 4 (written; run on `fid run` on Windows only):
      stdlib/determinism.fd adds the `FIDES_DETERMINISTIC=1` switch
      (`det_on`, `det_force`, `det_threads`, `det_seed`, fixed-chunk
      sums `det_sum_f64_chunked`, stable sorted keys, and fdlibm's exp
      and log ported to plain arithmetic, `det_exp`/`det_ln`, within 1
      ulp of the C library on 20,000 arguments each and the same bits
      everywhere), used by tensorcore (exp/log/sigmoid/silu, softmax),
      nn_reg, nn_attention, nn_transformer and random.fd's OS seed (the
      n-th self-seeding generator gets `det_seed()` plus a counter);
      with the switch off they behave as before. docs/reference/ml-determinism.md
      lists every nondeterministic ML path with file:line: an installed
      BLAS library (blas.fd:122) and the C library's exp/log/pow/sin/cos
      are the open ones, and struct-keyed maps walked in slot order
      after a reseed; plain map walks, seeds and FMA are already
      deterministic. tests/determinism gains sampler_mlp, par_reduce,
      hashmap_output and seeded_shuffle and check.sh (each run RUNS
      times with and without the switch, hashes against
      expected-hashes.txt, EMIT=1 for ccompile and emit); two runs per
      mode were identical for all four. Still needed: the switch in
      blas.fd `blas_init`, llm.fd (:758, :792, :978; RoPE) and
      sampling.fd (:146, :699), a `--deterministic` flag in main.fd, a
      deterministic pow/sin/cos, EMIT=1 runs, the same hashes on Linux
      and macOS in CI, and the done-when's 10 prompts x 3 models; then
      [x].
      Dec 24, partial: FIDES_DETERMINISTIC disables external BLAS in
      blas_init and names that fallback. `determinism.fd` now supplies
      fixed-arithmetic exp/log/pow/sin/cos (sin/cos use fdlibm-style kernels
      and two-word pi/2 reduction; inputs outside the supported |x| <= 1e18
      reduction range return NaN). Sampling softmax/log-softmax/beam length
      penalty, transformer sinusoidal positions, LLM RoPE and prefill
      SwiGLU/attention exp use these paths; cached decoding uses det_math_exp.
      `fid run --deterministic` is wired in main.fd and cli.fd to set the
      environment for the interpreted program, but the current release
      executable predates that flag so its end-to-end invocation is untested.
      `tests/ml/test_deterministic_paths.fd` passes 13 interpreted cases, and
      `FIDES_DETERMINISTIC=1 fid run tests/determinism/sampler_mlp.fd`
      reproduces the recorded sampler_mlp sha256, so no hash update is needed.
      Compiled runs, cross-platform hashes and the 10 prompts x 3 models gate
      remain open; no completion is claimed.

## G. Autograd and training (AI66–AI77)

Proof at the end: MNIST above 97% with an MLP and above 99% with a CNN,
trained in Fides, and a run that resumes bit for bit.

- [~] AI67. Training on several processes and machines (M-L).
      Data-parallel training: a rank per process or per machine; the
      gradients all-reduced in a ring or a tree over TCP, in buckets and
      overlapped with the backward pass; the model broadcast at the start.
      Dec 23 (local data parallelism implemented; the CNN and distributed
      transport criteria remain): the existing tensor collectives start
      separate processes and broadcast parameters. `stdlib/data_parallel.fd`
      adds contiguous dataset shards, parameter broadcast and loss averaging,
      and gradient averaging in bounded buckets (4,096 values by default).
      `dp_ring_sum` circulates each contribution around the process ring, so
      every rank receives the same sum without rank 0 collecting full-model
      buffers. `dp_average_bucket` is the ready-bucket interface for a
      backward engine. `tests/tp/dp_training.fd` compares four processes over
      four training steps with one joined-batch run: worst gradient error
      1.11e-13, loss error 1.39e-14 and parameter error 0 on native Windows;
      the one-rank interpreter fallback also passes.
      `tests/tp/data_parallel_check.sh` is wired into the existing Linux and
      Windows native CI jobs. Left: ring/tree transport over TCP between
      machines, actual asynchronous backward/communication overlap, and the
      four-process AI86 CNN accuracy/loss-curve proof.
      Done when: four processes on this machine train the CNN of AI86 to
      the accuracy of one process with four times the batch; the gradient
      of the first step equals the one-process gradient of the joined
      batch within 1e-6, and so does the loss curve.
      Dec 24, later partial: `stdlib/dp_tcp.fd` adds bounded DPT1 frames,
      checked little-endian f64 bucket decoding, loopback connection setup,
      send/receive, ring sum and bucketed gradient averaging.
      `tests/ml/test_dp_tcp_wire.fd` passes 19 cases, including malformed
      frames and explicit refusal of worlds above two. Native Windows emit
      passes two ranks averaging 103 gradients in 17-value buckets. Three-
      and four-rank startup did not pass: a successor connect completed but
      the receiving rank's accept stayed blocked under both accept APIs, so
      larger worlds now return an error instead of hanging. This is not
      cross-machine or four-rank TCP proof; overlap and the CNN gate also
      remain. The separate existing four-process collective test is unchanged.

- [~] AI68. Autograd at compile time (L).
      `grad(x) { … backward(loss); }` is rewritten by the compiler
      (comptime, from source to source) into the forward function and its
      transpose: no tape, no history kept per operation, and the fused
      kernels of AI20 keep their gradient fused. The runtime tape stays in
      the interpreter as the oracle of the transform. This closes
      roadmap.md's Issue 7, and `@differentiable` gets its meaning: a
      backward pass was generated.
      Dec 23 (transform and native tape parity implemented; final gates
      remain): `compiler/autograd.fd` builds backward twins, including
      nested calls and multiple parameter gradients. The MLP training step
      records zero tape entries in its compiled step, matches the tape's
      four gradients within 1e-12, has nonzero gradients and lowers the
      loss on run, emit and --nat. The ten-case tape comparison also
      agrees on emit. Fixing this exposed the native runtime's product
      backward rules: pe_runtime now saves both forward inputs and computes
      elementwise and matrix product gradients instead of all ones;
      `native_tape_product_grad.fd` checks exact values on run, emit and
      --nat, and is annotated for ccompile as well.
      Left: a clean full `check compiler/main.fd` and the complete
      `test_autodiff*.fd` / `tests/ml` three-backend gate.
      Done when: `check compiler/main.fd` is clean; the training step of an
      MLP compiled this way allocates nothing for history (counted) and
      gives the tape's gradients within 1e-12; `test_autodiff*.fd` and the
      gradients of `tests/ml` pass on the three backends.

- [~] AI69. The gradient of a function, as a value (M-L).
      `grad_of(loss_fn)`: the backward twin of any `@differentiable`
      function, to pass around and to call, for functions closed over
      parameters too.
      Today: `grad(x) { }` is a block written around expressions.
      Done when: it holds for ten functions, with the test of AI68.
      Dec 18 (built on the run-time tape; AI68 still open): `grad_of(f)`
      and `grad_of(f, k)` give the gradient of `f` with respect to
      parameter `k` as a function value, to store, pass and call
      (`grad_of(loss)(x)`), for a function of the file and for a closure
      bound by `val` (parser.fd `pd_grad_of`, `pd_grad_functions`: the
      parser writes a function that runs `f` under `grad`, sends its
      result backward and returns the tape's gradient).
      `tests/bootstrap/test_grad_of.fd` checks ten functions and a
      closure over a parameter against gradients written by hand, on run
      and ccompile. Open: "the test of AI68" (there is no compile-time
      transform yet, so this is the tape's gradient); emit has no tape
      for these (as test_fc128_mul_matmul_grad.fd); the C runtime's tape
      gives no gradient through `sub` (known-bugs 2g.122).

- [~] AI71. Checkpointing, measured (M).
      Activation checkpointing at the level of a block
      (`checkpoint(block, x)`): the backward pass recomputes the
      activations of the block; what it saves and what it costs are
      measured.
      Today: `@checkpoint` is a mark; the tape of the runtime has a mode
      that keeps the inputs (`ag_checkpoint_mode`).
      Done when: the peak memory for activations of a toy transformer of 12
      blocks is below a third with checkpointing, the cost in time is
      recorded, and the gradients are identical.
      Dec 4 (written; run on `fid run` only): stdlib/act_checkpoint.fd
      (named so because stdlib/checkpoint.fd is AI77's save/resume
      module) checkpoints nn_transformer's EncBlock at the library
      level: `checkpoint_block` keeps only the block's input,
      `checkpoint_backward` runs its forward again from that input and
      then its backward, `ack_stack_forward`/`ack_stack_backward` do a
      stack of blocks with checkpointing on or off, and every f64 a
      layer holds for backward is counted (`ack_live`, `ack_peak`; `fid
      run --leaks` shows what is left at exit and `explain --alloc` the
      sites, not a peak). tests/ml/test_act_checkpoint.fd runs a toy
      transformer of 12 pre-norm blocks (embed 8, 2 heads, ff 16, 6
      tokens, 7,200 parameters) from the same seed with and without
      checkpointing: outputs, the input gradient and every parameter
      gradient identical bit for bit; the peak held for backward drops
      from 12,960 to 1,608 values (ratio 0.124, below a third) for 1.29
      times the time (76.7 s to 98.6 s on the interpreter, 12
      recomputations); 12 of 12 checks pass with build/r11/fid.exe. The
      agent saw `nn_grads(&b)` panic ("Unknown function 'b_visit'")
      inside the test, so the test reads the state dict through `visit`;
      a small program with the same call does not reproduce it. Still
      needed: the test on ccompile, emit and --nat; DecBlock; the peak
      in real bytes; the runtime tape's `@checkpoint`/ag_checkpoint_mode
      in the compiler; then [x].
      Dec 24, partial: act_checkpoint.fd adds the DecBlock counterparts
      (saved-value accounting, dropping, plain/checkpointed forward and
      backward, and stack APIs), so causal blocks recompute through DecBlock's
      masked forward. tests/ml/test_dec_checkpoint.fd compares a three-block
      causal stack's outputs, input gradient and every parameter gradient bit
      for bit and checks recomputation and peak reduction. `fid check`
      reports no errors and `fid run` passes all 8 cases (123.086 s). The
      default Module.load_state_dict capability method that caused E079 was
      removed; nn_load_state_dict and nn_set_parameters call m.load directly.
      Compiled-backend coverage and the full done-when gate remain open.

- [~] AI76. Mixed precision on a CPU (M).
      Storage in bf16 and f16 (AI7) with accumulation and master weights in
      f32; a dynamic loss scale for f16; an `autocast` block that decides
      per operation which type runs.
      Done when: a CNN and an MLP trained under `autocast` reach the
      accuracy of the f32 run within 0.3 points on MNIST and on CIFAR-10 in
      the same number of steps.
      Dec 4 (written; run on `fid run` only): stdlib/amp.fd gives
      bf16/f16 storage tensors (`AmpTensor`, the 16-bit patterns in
      Vec<i64> as half.fd holds them; rounding to nearest even by
      half.fd, which matches torch on every non-NaN edge case), an exact
      f32 rounding (`amp_r32`, integer code, the same bits on every
      backend), `amp_matmul`/`amp_linear` with low-precision inputs, f32
      sums in order and the output rounded once, an autocast policy
      (CUDA's f32 list; `amp_cast_for`, nested
      `amp_autocast_enter/exit`, `autocast(p, closure)`), f32 master
      weights with a refreshed low copy (`AmpMaster`; optim.fd's Adam
      buffers stay f64, torch's are f32), and torch.amp.GradScaler's
      dynamic loss scale with skipped steps (`grad_scaler`,
      `gs_unscale`, `gs_step`, `gs_update`). tests/ml/test_amp.fd passes
      515 of 515 cases on `fid run` against tests/ml/oracle/amp.json
      (gen_amp.py, torch 2.15.0+cpu: rounding edge cases, matmul/linear
      bit for bit, a GradScaler run with injected inf/NaN, the default
      2000-step growth) and fails when the oracle is changed.
      tests/ml/mnist/mnist_mlp_amp.fd trains the AI86 MLP under bf16 or
      f16 autocast (passes `fid check`, not run). Still needed: the MLP
      and a CNN under autocast against their f32 runs on MNIST and
      CIFAR-10 (within 0.3 points in the same steps), test_amp on
      ccompile and emit, a faster f32 path, and the language-level
      `autocast { }` block (parser, type checker, lower.fd); then [x].

## H. The neural network library (AI78–AI86)

- [~] AI78. Modules with state (M).
      A `Module` trait: parameters and buffers with names, `train()` and
      `eval()`, `parameters()`, `state_dict()` and `load_state_dict()` with
      the names PyTorch gives (`layers.0.weight`). The `layer` and `model`
      sugar of the reference gets parameters and a training mode.
      Today: `layer L(args) { fields; fn forward(…) }` and
      `model M { name: Layer(args), …; fn forward(…) }` are a struct, an
      impl and a constructor.
      Done when: an MLP written with `layer` and `model` trains, and its
      state dict has the names PyTorch gives the same architecture.
      Partly Nov 28: stdlib/nn_module.fd: a Module cap (visit, load,
      set_training, zero_grad), StateDict with torch's names and kinds,
      nn_state_dict / nn_load_state_dict (torch's error messages), parameters,
      grads. test_nn_module.fd: an MLP written with `model` and `layer` trains
      12 steps (Adam, SGD momentum) equal to torch step by step, its state
      dict has PyTorch's names (fc1.weight, layers.1.running_mean, ...), on
      run, ccompile and emit. Left: the sugar is too weak (compiler.fd
      desugar_layers_models): a layer keeps only forward, `layer L(args)` is
      ignored, model arguments are integer literals or names only, and no
      `impl Module` is generated (the test writes it); a design is in the nn
      agent's report (parent session, Nov 28).

- [~] AI85. The data pipeline (L).
      A `Dataset` trait with map, filter, shuffle, batch, decoding in
      parallel (AI18) and prefetch; readers for MNIST (IDX), CIFAR-10, tar
      archives (`tar.fd`), the columns of a CSV (`csv.fd`, `data.fd`) and
      Parquet (AI36); crops, flips, normalisation, mixup; decoders for PNG
      and for baseline JPEG written in Fides.
      Today: `image.fd` loads PNG, JPEG and BMP through SDL2_image or
      libpng.
      Done when: an epoch of CIFAR-10 decodes at 5,000 images a second or
      better with four threads on this machine; the augmented data of a
      seed is reproducible; on 1,000 files the pixels of PNG equal PIL's
      and those of JPEG are within 1 of PIL's.
      Dec 4 (written; run on `fid run` only): stdlib/png.fd (color types
      0/2/3/4/6, bit depths 1-16, PLTE/tRNS, all five filters, Adam7,
      split IDAT, every chunk's CRC checked, inflate by compress.fd
      capped at the size the header promises), stdlib/jpeg.fd (baseline
      and extended sequential Huffman, 8- and 16-bit tables, restart
      intervals, libjpeg's islow IDCT, libjpeg-turbo's fancy upsampling
      and fixed-point YCbCr tables; progressive, lossless, arithmetic,
      12-bit and CMYK refused with a message) and stdlib/dataset.fd
      (map, filter, seeded shuffle, take, batch; crop, flip, scale,
      normalise and mixup drawn from (seed, epoch, index), so the same
      whatever the order or thread; readers for IDX, CIFAR with N
      threads, tar class folders, CSV and Parquet; N-thread PNG/JPEG
      decoding; bounded-channel prefetch). tests/ml/oracle/gen_images.py
      writes 26 PNGs (its own encoder, every type, depth, filter and
      Adam7) and 10 PIL JPEGs with PIL's pixels. On `fid run` with
      build/r11/fid.exe PNG equals PIL 12.3.0 byte for byte on 51 files
      and JPEG exactly (largest difference 0) on 70; test_dataset's 38
      checks passed in two separate runs and have not run whole (too
      slow for the interpreter). Function values cannot reach threads
      (BG256), so the parallel paths take paths and records as data, and
      workers avoid fs.fd's and random.fd's globals (E082). Still
      needed: the 1,000-file check (`gen_images.py --many 1000`), the
      three tests on ccompile and emit, and
      tests/ml/bench/bench_cifar.fd on real CIFAR-10 for the 5,000
      images/s bar with four threads; then [x].

## I. GPU (AI87–AI96)

The CPU kernels are the oracles of the GPU kernels, so this section waits
for A, B and D. Proof at the end: the 0.5B model generates on a GPU, from
kernels written in Fides.

- [~] AI87. Floats in `fid gpu` (M).
      f32 and f64 arithmetic, comparisons and selects, and loads and stores
      of the arguments of a kernel (a pointer to a buffer with an offset),
      translated to SPIR-V and to PTX.
      Today: "integer kernels only": calls, memory other than scalar slots,
      floats, prints and dynamic values are not translated and give 0, with
      a warning (`compiler/gpu.fd`).
      Done when: `@kernel` functions that compute `y[i] = x[i] * a + b` in
      f32, and a reduction, have no line "not translated", and their SPIR-V
      passes `spirv-val`.
      Dec 4 (written, not run): compiler/gpu.fd translates f32/f64 arithmetic (with float remainder in SPIR-V only), ordered compares, int↔float and f32↔f64 conversions and float constants, and loads and stores through buffer parameters, found by following a parameter's address arithmetic to a Load or Store (`gpu_analyze_buffers`): SPIR-V puts each buffer in a Uniform BufferBlock (set 0, binding = its number; the other parameters in one more block, 8 bytes each), PTX uses `.f32`/`.f64` registers, `ld.global`/`st.global` and `cvta.to.global`. Test: tests/bootstrap/test_ai87_gpu_float.fd (saxpy in f32 over `*mut f32` buffers, and an f32 reduction), checked by tests/tooling/gpu-spirv-val-check.sh (no "not translated", spirv-val, ptxas when installed). tests/tooling/fc126_float_kernel.fd now uses a println as its untranslated instruction, since floats are translated. `fid check compiler/gpu.fd` and of the test pass. Still needed: a fid built from the tree, the check with spirv-val and ptxas, the test on `run`; `thread_id` still lowers to 0 (lower.fd); a float remainder in PTX; then [x].
      Dec 24, partial: compiler/gpu.fd now bypasses empty Jump-only
      forwarding blocks before CFG structuring and normalizes a branch
      whose successors become equal. tests/tooling/gpu_cfg_unit.fd
      imports the current compiler/gpu.fd, so the old fid checks the
      edited source without a compiler rebuild: `fid check` passes,
      and `fid run` reports two OpLoopMerge and zero untranslated for
      the nested-break CFG, then zero OpBranchConditional and zero
      untranslated for the empty-if CFG. The baseline
      tests/tooling/gpu-spirv-val-check.sh release/fid.exe still fails
      k_nested because that executable predates the edit (built
      Nov 30, exe:ebfa51cd19229d9b); this is not a rebuilt-fid
      end-to-end pass. spirv-val and ptxas are not on PATH. thread_id
      remains blocked in lower.fd and the PTX float remainder remains
      open.
      Dec 24, later partial: `ptx_farith` now lowers BinOp::Mod to PTX
      `rem.rn` for f32 and f64, and the obsolete untranslated-remainder
      diagnostics are removed. `tests/tooling/gpu_ptx_float_rem_unit.fd`
      imports the current generator and passes manual-IR checks for both
      opcodes with zero untranslated instructions; `fid check compiler/gpu.fd`
      and both existing CFG unit regressions also pass. No compiler rebuild,
      ptxas/JIT execution or spirv-val run is claimed. thread_id lowering is
      unchanged, so the overall goal stays partial.

- [~] AI88. Running a kernel: Vulkan (L).
      `kern.launch([n], args)`: an instance, a device with a compute queue,
      the shader module from the SPIR-V of AI87, a pipeline, buffers, a
      descriptor set, the dispatch, the read back; on the FFI bindings of
      `stdlib/vulkan.fd` (1,387 lines of bindings and structure builders).
      Done when: a vector addition, a reduction and a GEMM give the results
      of the CPU on the driver of this machine, and in CI on a software
      Vulkan (lavapipe on Linux).
      Dec 25: the new `gpu_codegen.fd` source generator does not emit SPIR-V
      or launch Vulkan, and no vector add, reduction or GEMM ran on a driver.
      Device visibility from `vulkaninfo --summary` is not execution proof;
      `nvidia-smi` failed to initialize NVML. This goal remains open.
      Dec 26, host-ABI slice only: `stdlib/vulkan.fd` now builds shader-module,
      descriptor, compute-pipeline, command-buffer, fence, submission and
      shader-write-to-host-read barrier images with explicit x64 layouts.
      `tests/ml/test_gpu_runtime.fd` passes 77 combined Vulkan/CUDA/region
      host-side checks on `run` and Windows `emit`; the existing Vulkan
      regression also passes on both lanes. These checks call no Vulkan
      function. Instance/device selection, pipeline creation, dispatch,
      read-back, CPU comparisons, lavapipe CI and `spirv-val` remain unrun.

- [~] AI89. Running a kernel: Metal (L).
      MSL for the `@kernel` functions, compiled from source at run time;
      buffers and a dispatch through the Objective-C messages of
      `stdlib/metal.fd` (which has the pipeline, the encoder and the
      dispatch).
      Done when: the three kernels of AI88 give the results of the CPU on a
      macOS runner (`macos-native.yml`).
      Dec 25, source-generation slice only: `stdlib/gpu_codegen.fd` emits
      deterministic MSL for explicit f32 vector addition, ordered reduction
      and row-major GEMM specifications. Six NumPy-oracle cases pass on the
      Fides CPU twins and six dumped `.metal` files pass static structural
      checks. This is not arbitrary `@kernel` IR lowering; no Metal shader
      compiler, macOS runner, buffer, pipeline or dispatch was exercised.

- [~] AI90. Running a kernel: CUDA (L).
      The PTX of `fid gpu` loaded with the driver API (`nvcuda.dll`,
      `libcuda.so`); shared memory, a barrier, the shuffles of a warp.
      This machine has an NVIDIA GeForce RTX 5060 Laptop GPU beside an
      AMD Radeon 780M, and `nvcuda.dll`, `vulkan-1.dll` and `d3d12.dll`
      are installed (Nov 28), so the gate runs here. (Until Nov 28 this
      entry said the machine had no NVIDIA GPU: written without checking.)
      Done when: the kernels run on that GPU, and the driver's JIT log (or
      `ptxas -v` where the CUDA toolkit is installed) accepts every kernel
      of `tests/ml/gpu` with the register counts recorded.
      Dec 25: no driver load, JIT, `ptxas`, dispatch or read-back ran;
      `ptxas` is absent and NVML initialization failed. Remains open.
      Dec 26, dynamic-driver seam only: `stdlib/cuda.fd` resolves
      `nvcuda.dll`/`libcuda.so` through `dynlib`, probes the compute symbols,
      and exposes typed initialization, device-count, module-load,
      function-lookup, launch and context-synchronize calls plus launch
      validation. Its host-side validation checks pass on `run` and Windows
      `emit` as part of `test_gpu_runtime.fd`'s 77 cases, but call no driver
      function. Context creation, PTX JIT, an actual launch, read-back,
      `ptxas` acceptance and register counts remain open.

- [~] AI91. Running a kernel: WebGPU (M-L).
      WGSL for the `@kernel` functions, run in Node and in a browser
      through `fid wasm`; the bindings of `stdlib/webgpu.fd` (a compute
      pipeline, `dispatchWorkgroups`) as the other way in.
      Done when: `tests/ml/gpu/webgpu-run.mjs` runs the kernels in CI where
      a WebGPU implementation is installed.
      Dec 25, source-generation slice only: `gpu_codegen.fd` emits WGSL for
      the three explicit f32 specifications, with dispatch sizing and ordered
      CPU twins. Six NumPy-oracle cases and six dumped `.wgsl` static checks
      pass on `run` and Windows `emit`. No WGSL validator, Node, browser,
      WebGPU pipeline or device execution was exercised.

- [~] AI92. Running a kernel: D3D12 (L).
      HLSL compiled at build time by DXC (the compiler does not sign DXIL);
      a root signature and a compute pipeline (`stdlib/d3d12.fd` has the
      builders); UAV barriers; the dispatch through the COM calls of the
      module.
      Done when: the kernels run on the device of this machine, and the
      numbers stand next to those of Vulkan (AI88).
      Dec 25, source-generation slice only: `gpu_codegen.fd` emits HLSL for
      the three explicit f32 specifications. Six NumPy-oracle cases and six
      dumped `.hlsl` static checks pass. DXC is absent; no DXIL, root
      signature, pipeline, barrier, dispatch, read-back or timing exists.

- [~] AI93. GPU kernels for the engine (L).
      The elementwise and the fused operations (AI20); reductions; a tiled
      GEMM in shared memory, with cuBLAS through FFI as the fast path where
      it exists; softmax; RMS norm; attention.
      Done when: each equals its CPU kernel within 1e-4; the throughput of
      the GEMM is recorded against cuBLAS; the 0.5B model generates on the
      GPU.
      Dec 25: three standalone generated-source examples do not implement
      the engine's elementwise/fused set, tiled shared-memory GEMM, softmax,
      RMS norm or attention. No device result, cuBLAS comparison or model
      generation exists. Remains open.
      Dec 26, generated-source and CPU-oracle slice: `stdlib/gpu_engine.fd`
      emits WGSL, MSL and HLSL for stable row-wise softmax, RMS normalization
      and in-place SGD, with validation, dispatch sizing, source dumping and
      ordered CPU twins. Six NumPy cases pass: softmax and RMS use 1e-5
      relative/absolute tolerances, and SGD compares exact f32 bits.
      `engine-check.sh` passes 135 dump-lane checks and 18 static source-file
      checks on both `run` and Windows `emit`. These are standalone kernels,
      not engine integration; no shader compiler or GPU ran. Elementwise and
      fused engine operations, tiled shared-memory GEMM, attention, device
      equality, cuBLAS timing and 0.5B generation remain open.

- [~] AI94. Devices: `cpu` and `gpu` blocks, device regions (L).
      The form was settled with the user on Nov 28. Where code runs is said
      by a block: `gpu [n] { … }`, with an optional other branch
      `cpu { … }` for a machine without a GPU; `gpu fn` is what `@kernel`
      is today. Memory on a device belongs to a region, which frees it at
      its exit, the innermost region first, after waiting for its work:
      `region gpu dev with budget(N) { … }` (the syntax exists today and
      owns nothing). A second device is an instance (`gpu[1]`). `cpu` is
      the default kind: a plain `region r` is a CPU region. Another
      component (an NPU, a DSP) takes the same two forms once a backend can
      emit code for it: no keyword per part.
      Today: a CPU region is an arena, and the end of a region frees the
      Vecs and HashMaps declared in it that provably never leave it; "there
      is no check that nothing uses a region's memory after its end"
      (reference §8.6), and the checker's `freed_regions` list is written
      and never read; a `region gpu` only checks a budget that is a sum of
      sizes known at compile time (AI48 makes it a ceiling at run time);
      `is_gpu` and `is_kv_cache` are two flags of one statement.
      Done when: one source, a float kernel from AI87, runs on this
      machine's GPU from a `gpu { }` block and on its CPU from the `cpu { }`
      branch with the same result; a value that would outlive its device
      region is a compile error (ten negative tests); leaving a region
      waits for its work and frees its memory (the device allocator is back
      to zero); a model moved from CPU to GPU gives the CPU's logits within
      1e-3.
      Dec 25: no device-block execution, escape diagnostics, device-region
      lifetime accounting or model migration was implemented or tested.
      Remains open.
      Dec 26, CPU lifecycle model only: `stdlib/gpu_region.fd` models
      budgeted allocations, queued work, wait-before-free accounting, escape
      refusal and zero live bytes after a successful close. Its checks pass
      on `run` and Windows `emit` within `test_gpu_runtime.fd`'s 77 combined
      cases. This is not compiler `region gpu` support or a device allocator:
      no `gpu {}`/`cpu {}` execution, ten compile-error escape tests, real
      device allocation, or migrated-model logit comparison exists.

- [~] AI95. Kernel checks (M).
      Every GPU kernel has a twin on the CPU, and the two are compared on
      every lane that has a GPU (a software one in CI); `--validate` covers
      kernels; an environment variable dumps the SPIR-V, the PTX, the MSL,
      the WGSL and the HLSL.
      Done when: `tests/ml/gpu/check.sh` is green on lavapipe (Linux), on
      the macOS runner, and on the drivers of this machine.
      Dec 25, local harness only: `tests/ml/test_gpu_codegen.fd` checks 101
      cases on `run` and Windows `emit`, including exact NumPy f32 result
      bits for six CPU-twin cases, invalid inputs and dispatch sizes.
      `FIDES_GPU_DUMP_DIR` writes WGSL, MSL and HLSL;
      `tests/ml/gpu/codegen-check.sh` independently checks 18 files' entry
      points, buffer/order markers, bounds and balanced delimiters. These
      are static source checks, not shader validation or device comparisons.
      SPIR-V/PTX dumping, `--validate`, GPU lanes and the required
      `tests/ml/gpu/check.sh` remain open.

- [~] AI96. A training step on the GPU (L).
      The gradients of AI66 as GPU kernels; the optimizer on the device,
      with no round trip per step; an MLP trained on the GPU.
      Convolutions of the class of cuDNN are not in this roadmap.
      Done when: MNIST reaches 97% from an MLP trained on a GPU in a stated
      time, with no copy between host and device inside an epoch (counted).
      Dec 25: no GPU gradient, optimizer, training step, MNIST run or copy
      accounting exists. Remains open.
      Dec 26, SGD source and CPU oracle only: `gpu_engine.fd` generates
      in-place SGD in WGSL, MSL and HLSL and provides an ordered CPU twin.
      NumPy cases of lengths 1 and 17 compare exact f32 result bits and pass
      on `run` and Windows `emit`; generated files receive static structure
      checks only. No GPU gradient kernels, device optimizer state, complete
      training step, MLP/MNIST accuracy or timing, or per-epoch host/device
      copy accounting exists.

## J. Edge, robots, the plant floor, and the proof (AI97–AI100)

The standard library already speaks to robots and to industrial plants;
these four goals put a model beside that code.

- [~] AI97. Inference without an operating system (L).
      A keyword-spotting CNN, or an MLP, through `emit --bare` on x86 bare
      metal (QEMU in CI: `bare-metal.yml`) and on Cortex-M
      (`compiler/nat_thumb.fd`), with static allocation only (`--no-std`)
      and int8 weights; and in a browser through `fid wasm` (316 of 344
      suite tests today) with the SIMD128 of WebAssembly (AI16).
      Done when: the outputs of the model equal those of the host within
      the error of the quantization; RAM and flash are stated and under a
      stated budget (256 KB of RAM for a part of the class of a Cortex-M4);
      the time of an iteration is measured on real hardware (outside this
      machine).
      Dec 4 (written; the host test run, the images built but not run):
      examples/tinyml/gen_model.py trains a keyword-spotting-shaped 1-D
      CNN on synthetic MFCC data (49x10 → conv 24x8 → 16 → 4 classes) in
      numpy, quantizes it the TFLite way (int8 activations and weights,
      int32 biases, QuantizeMultiplier) and writes
      examples/tinyml/kws_cnn.fd and
      tests/bootstrap/test_ai97_tinyml_host.fd from one template: no
      imports (`emit --bare` has no core), static arrays only (int8
      weights packed 7 per i64 word, fixed activation buffers, nothing
      allocated), int32 accumulation and stdlib/tflite.fd's
      requantization copied in. On 400 held-out samples float and int8
      accuracy are both 0.998 with 100% class agreement; `fid run` of
      the host test prints exactly the script's integer reference (6 of
      6). `emit --bare` builds a 146,368-byte Multiboot image and
      `--target thumbv7m-none` 553,928 bytes of code and read-only data
      (mostly the merged core runtime; thumb is not a no-std build) plus
      13,424 bytes of data; neither image was run. RAM is 13.4 KB as
      written (the `var` arrays copy weights to RAM; 0.7 KB of
      activations with true int8 arrays), against the 256 KB budget.
      Still needed: the QEMU runs (bare-metal.yml; mps2-an385 as
      thumb_check.sh) compared with the host output, timing per
      inference on a real Cortex-M4, weights in flash-only read-only
      data and a no-std thumb build, the `fid wasm` SIMD128 lane; then
      [x].

- [~] AI98. A robot policy beside the stack that exists (M-L).
      A trained policy (an MLP or a small transformer) loaded from ONNX
      (AI29) and run at a fixed rate in one process with the publishers of
      ROS2 and DDS (`ros2_msg.fd`, `dds.fd`), the filters (`kalman.fd`,
      `particle_filter.fd`) and the planner (`planner.fd`); the inference
      function under `@realtime`.
      Done when: a loop of 50 Hz on this machine keeps its iteration under
      0.5 ms for 1e6 iterations (the maximum recorded), and a missed
      deadline is detected and reported.
      Dec 4 (written; the test run on `fid run`, the loop not run
      compiled): examples/robot_policy/ runs a 4-16-2 MLP (trained by
      gen_policy.py to imitate a saturated PD controller, written as
      policy.onnx, loaded through onnx.fd and checked against
      onnx_run.fd within 1e-6 at startup) at 50 Hz in one process beside
      two kalman.fd filters on simulated sensor data (noise from
      particle_filter.fd's seeded generator), a planner.fd A* route
      computed before the loop, and ROS 2 Twist commands in CDR
      (ros2_msg.fd) through a reliable RTPS writer and reader in memory
      (dds.fd, acknowledged history trimmed so memory stays flat). The
      forward pass `rp_infer`, `rp_saturate` and the time recorder are
      `@realtime` and work on buffers made before the loop (check
      enforces it: a push there is E099); the filters, CDR and RTPS
      still allocate each iteration. Every iteration's time, the
      maximum, mean and p99 are recorded; an iteration over the budget
      (0.5 ms) is reported as a missed deadline, `--strict` exits 1 on
      one, `--million` runs 1e6 iterations and `--paced` waits for real
      20 ms ticks. tests/bootstrap/test_ai98_policy_loop.fd (150
      iterations, 0 collisions, every command delivered, the deadline
      detector on fixed durations) matches its Expected block on `fid
      run` with build/r11/fid.exe; on the interpreter an iteration takes
      about 0.7 s. Still needed: a compiled run (ccompile and emit) of
      `--million --strict` with the maximum under 0.5 ms, the filters
      and RTPS without per-iteration allocation if the whole iteration
      is to be `@realtime`, a monotonic clock in place of p_clock_now,
      the test on the C and native backends, a row in
      examples/README.md; then [x].

- [~] AI100. The proof, written down (M).
      One page (under `docs/perf`, and on the website): the 0.5B model in
      f32, in q8_0 and in q4_0 — tokens per second, time to the first
      token, the size of the binary, the memory at 1, 16 and 64 concurrent
      requests — next to llama.cpp and ONNX Runtime on the same machine;
      the time and the accuracy of training on MNIST and on CIFAR-10 next
      to PyTorch on a CPU; the kernel table of AI13. The half of
      `docs/guides/from-python.md` for machine learning ("Train in
      PyTorch, serve in Fides": export, serve, a client, in ten minutes).
      positioning.md §6 corrected row by row to what exists.
      Done when: every number comes from a script in the tree that somebody
      else can run, and a person who did not write the guide followed it to
      the end.
      Dec 25, partial: `docs/perf/aiml-proof.md` records only the commands
      and observed results for AI17, AI50, AI51 and the GPU source generator.
      The shared-library and Python guides now document the implemented
      scalar abi3 route and its limits; the Python/ML guide distinguishes
      ONNX execution, generated Fides source and LLM serving, and the
      positioning page no longer says training is absent. The full 0.5B
      f32/q8_0/q4_0 and llama.cpp/ONNX Runtime comparison, training and
      kernel scoreboards, website publication, and an independent newcomer
      walkthrough were not produced. AI100 therefore remains partial.
- [ ] AI101. The runtime tape records the operations of the training set (M).
      Split off AI66 on Dec 29. The tape of interp.fd and codegen_c.fd still
      records nine primitives (add, sub, mul, matmul, scale, relu, sigmoid,
      sum, mean); `stdlib/grad_rules.fd` has a checked backward rule for every
      operation of the training set (AI66, 100 points each on ccompile and
      emit) and `stdlib/autograd.fd` a library graph, and the tape calls
      neither. So `backward(loss)` in the interpreter has no rule for a
      program that uses any of the others.
      Done when: each operation `tests/ml/test_grad_rules.fd` covers adds its
      inputs and rule to the tape in both the interpreter and the C backend,
      `backward(loss)` on a program using them gives the tape's gradients
      within 1e-5 of `grad_rules.fd`'s, and a test shows it on `run` and
      `ccompile`. Related: AI66, AI68 (the compile-time transform keeps this
      tape as its oracle).
- [ ] AI102. A blocked SIMD f32 kernel for flash attention, on the
      scoreboard (M). Split off AI21 on Dec 29. `fa_flash` (AI21, done) is
      right to 8192 and linear in memory, but it computes in f64 words
      that hold f32 values, with one scalar loop per tile: at 8192 tokens
      and d 64 one head takes 6.0 s through C and 6.4 s through emit
      (`tests/ml/flash-attn-memory-check.sh`).
      Done when: a blocked kernel that computes in f32 (values held as
      f32, or in the `p_simd_*` lanes) gives the same outputs within 1e-5
      of `fa_flash` on every case of the three oracle files, and
      `bench/check.sh` lists its time for 8192 tokens beside Rust's and
      NumPy's.

## Order

1. AI1, then A in its order: AI2 first, so that one implementation serves
   every backend; then the types, the views, broadcasting and indexing.
2. AI13 before any work on speed, so that each kernel has a number the day
   it lands. AI14 gives the engine a fast matmul at once; AI15 is the proof
   that the language can write one itself.
3. C and D together, in this order: AI25, AI27, AI32, AI33, then AI37 to
   AI39 and AI45 (a GGUF model served over HTTP); then AI28 to AI31 (the
   way in from PyTorch) and the rest of D.
4. E: AI50 to AI52 as soon as a model runs. Nothing moves to Fides while
   Python cannot call it.
5. F whenever its base exists: AI48 and AI63 need only the server of D;
   AI60 and AI61 are their own work. This is the reason to choose
   Fides over llama.cpp or ONNX Runtime.
6. G and H: training. AI66 and AI68 are the long poles; AI86 is the bar.
7. I after the engine is right on a CPU.
8. J last; AI100 whenever a number in it has been measured.

Goals of other roadmaps these depend on: EV12 (slices, AI6), EV4 and EV9
(iterators and struct-of-arrays layouts, AI85), BG256 (function values into
tasks, AI18), TG11's two reductions (AI19), the 24-hour soak that
release-roadmap I6 moved to end-roadmap.md (AI47).

Count on Nov 27 2026: 100 goals, AI1 to AI100, all open.

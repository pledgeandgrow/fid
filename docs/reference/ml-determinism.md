# Determinism of the ML stdlib (AI64)

aiml-roadmap AI64 asks for the same output bytes from the same model,
prompt, seed and device across runs, across two builds of the compiler and
across Windows, Linux and macOS, wherever the kernels are deterministic
(AI12), and for a switch that turns every other path off. This page lists
the paths that can make an ML program's output differ, says for each
whether it is deterministic, and what `FIDES_DETERMINISTIC=1` does about it.

Written Dec 4 from a reading of the sources (line numbers as of that day).
"Deterministic" below means: the same bits on every run, backend (`fid
run`, `ccompile`, `emit`) and system, given the same inputs and seeds.

## The switch

`stdlib/determinism.fd` (new): `det_on()` reads `FIDES_DETERMINISTIC` once
(`1`, `true`, `on` or `yes` turn it on); `det_force(on)` sets it from a
program. A module that reads it takes its fixed-order path:

| Helper | What it gives |
|---|---|
| `det_threads(want)` | 1 when on, else `want`: for a kernel whose summation order follows its thread count |
| `det_sum_f64`, `det_sum_f64_range`, `det_sum_f64_chunked(v, DET_CHUNK)` | index-order sums; a fixed-chunk reduction (chunks of 4096 summed in order, partials added in chunk order) that a threaded kernel reproduces bit for bit whatever its thread count |
| `det_sorted_str_keys(&m)`, `det_sorted_strs(&v)` | keys or strings sorted by their bytes (merge sort, stable) |
| `det_exp`, `det_ln` | fdlibm's exp and log in `+ - * /` and bit operations: under 1 ulp, the same bits on every backend and system (measured against the host's C library: at most 1 ulp apart on 20,000 arguments each) |
| `det_math_exp`, `det_math_log` | `det_exp`/`det_ln` when on, else `math_exp`/`math_log` (the C library) |
| `det_seed()` | the seed of a generator that would seed itself from the OS: `FIDES_TEST_SEED`, else 0 |
| `det_sha256_words`, `det_sha256_text` | the SHA-256 of an output (words as little-endian bytes, or text) |

Used, as of Dec 4, by:

- `stdlib/tensorcore.fd`: `tc_unary`'s exp, log, sigmoid, silu
  (tensorcore.fd:986-990) and the softmax/log-softmax
  (`tc_softmax_axis_impl`, tensorcore.fd:1682, 1685, 1693) call
  `det_math_exp`/`det_math_log`.
- `stdlib/nn_reg.fd`: `log_softmax_row` (nn_reg.fd:150, 153) and
  `cross_entropy_smooth_grad` (nn_reg.fd:199).
- `stdlib/nn_attention.fd`: `na_exp` (nn_attention.fd:242), the softmax of
  attention.
- `stdlib/nn_transformer.fd`: the attention softmax (nn_transformer.fd:493).
- `stdlib/random.fd`: `os_seed` (random.fd:47-66): when on, the n-th
  generator that would read the OS and the clock (the unseeded process
  generator, `RngState::new_os`, `random_seed_time` without
  `FIDES_TEST_SEED`) gets `sm64(det_seed() + n * gamma)` instead.

With the switch off nothing changes: the same calls of the C library as
before. With it on, an exp or a log can differ in the last bit from the
switch-off result on the same machine (fdlibm is not the C library), so a
recorded hash belongs to one mode.

## The paths

### Reductions and thread order

| Where | What | Deterministic? |
|---|---|---|
| stdlib/tensorcore.fd:26-27 (header), whole op set | every reduction (sum, mean, matmul, dot, softmax, norms) sums in index order on one thread | yes (AI12: 969 oracle cases byte-identical on run, ccompile, emit, Nov 29) |
| stdlib/blas.fd:374-404 `blas_fides_sgemm_packed_range`, :621 `blas_fides_sgemm` and the packed fallback (:425 on) | plain or 4x4-panel loops, ascending k, one rounding per multiply and add | yes |
| stdlib/blas.fd:122-160 `blas_init`, used by every `blas_*` entry (`blas_sgemm_packed_range` :340-371, `blas_sgemm` :408) | at run time picks OpenBLAS, BLIS, MKL or Accelerate when one is installed: threaded kernels whose split follows the thread count (`OPENBLAS_NUM_THREADS`), FMA and CPU-dispatched micro-kernels | **no**: differs between machines, thread counts and CPUs, and between `fid run` (always the Fides kernels, `blas_interpreted` :110) and a built program (the library) on one machine |
| stdlib/llm.fd:815, 1022-1067, 1302-1379 (`llm_forward`, the KV-cache decode and batched paths) | every projection goes through `blas_sgemm_packed_range`, so through the library above when there is one | **no** where a BLAS library is installed; yes with `FIDES_BLAS=none` |
| stdlib/llm.fd:823-824 `llm_forward_pure` | `blas_fides_sgemm_packed_range` only | yes |
| stdlib/parallel.fd:130-175 `par_sum`, `par_dot` | two threads over i64, partials added in a fixed order | yes (integer addition is associative); par_map/par_reduce/par_sum_by run sequentially |
| stdlib/simd.fd `dot` | sums in order (its header) | yes |
| tests/determinism/par_reduce.fd | tasks over fixed chunks of `DET_CHUNK`, partials added in chunk order | yes (checked equal to `det_sum_f64_chunked`) |

No tensor, nn_* or llm kernel is threaded or vectorized today (AI16 and
AI18 do not exist yet), so `det_threads` has no caller in the stdlib: it
is the hook those goals must use.

### Hash-map iteration

| Where | What | Deterministic? |
|---|---|---|
| stdlib/core.fd:7024-7077 `HashMap_keys` | integer keys sorted by value, string keys by their text (D22) | yes |
| stdlib/core.fd:7080 `HashMap_values` | in sorted-key order | yes |
| stdlib/core.fd:7650 `HashMap_to_str` (printing a map) | sorted keys | yes |
| `for k in map` | lowered to `HashMap_keys` | yes |
| stdlib/core.fd:6117-6143 `hm_skey_list` (keys of a map with struct keys, RT5) | slot order, which is hash order | **no** across a reseed: a map that was flooded reseeds from `p_os_random_u64` (core.fd:5454 `hm_reseed`) and then walks in a different order on each run; without a reseed, hash order follows the keys' contents and the insertion history (the same on every run of the same program). Not used by the ML modules |
| stdlib/tensor*, nn_*, sampling, llm | no HashMap walk feeds an output (the tokenizer and loaders look keys up) | yes |

### Seeds and random numbers

| Where | What | Deterministic? |
|---|---|---|
| stdlib/random.fd:47-66 `os_seed`, :76-79 `RngState::new_os`, :84-87 (lazy seed of an unseeded generator), :137-152 `random_seed_time` | OS entropy (`p_os_random_u64`) mixed with the clock | **no**, unless seeded (`random_seed`, `RngState::new`) or `FIDES_TEST_SEED` (random_seed_time); with `FIDES_DETERMINISTIC=1` a fixed seed (above) |
| stdlib/random.fd `random_seed`, `RngState::new`, `random_shuffle` (:313-323) | xorshift64* from SplitMix64, Fisher-Yates | yes |
| stdlib/nn_init.fd:39-190 | counter-based streams keyed by (seed, parameter id); normals by Box-Muller with `det_log`/`det_cos2pi` (basic arithmetic) and `math_sqrt` (correctly rounded by IEEE 754) | yes, and independent of the order parameters are initialised in |
| stdlib/nn_module.fd:46-75 `nn_manual_seed`, `nn_next_id` | a global counter numbers the layers' streams | yes when layers are constructed in program order; constructing them from several tasks would number them in scheduling order |
| stdlib/nn_reg.fd:50-56, nn_layers.fd:1718-1728 (Dropout) | masks from a seeded stream per layer | yes |
| stdlib/sampling.fd:412-430 `sampler_new`, `sampler_next` | nn_init stream (seed, 0); ties broken by index (`sp_order` :50) | yes given the probabilities (see exp below) |
| stdlib/crypto.fd:299, uuid.fd:39 | OS entropy, on purpose | not deterministic, not touched by the switch |

### Floating point: fused multiply-add and the C library

| Where | What | Deterministic? |
|---|---|---|
| compiler/codegen_c.fd:3021-3026 | the generated C turns contraction off (`#pragma STDC FP_CONTRACT OFF` for clang, `fp-contract=off` for gcc) | yes on clang and gcc; MSVC (`cl`) gets no pragma, and contracts only under `/fp:fast` or `/fp:contract` |
| compiler/nat_ir.fd, nat_enc.fd, pe_ir.fd | no fused multiply-add instruction is selected (no fmadd/vfmadd/fmla) | yes |
| stdlib/special.fd (tanh, gelu, sigmoid, erf, expm1, log1p, exp2, log2, ...) | double-double in Fides, one rounding at the end | yes |
| stdlib/math.fd:19-29 `math_exp`, `math_log`, `math_pow`, `math_sin`, `math_cos` | the C library (libm, msvcrt/UCRT, libSystem), or the host's under `fid run` | **no across systems**: the last bit differs between C libraries; the same on every run of one build. `math_sqrt`, `math_fabs`, `floor`, `ceil` are exact |
| stdlib/tensorcore.fd:805 `TC_OP_POW` | `math_pow` | **no across systems**, not switched (no det_pow yet) |
| stdlib/tensorcore.fd:986-990, 1682-1693; nn_reg.fd:150-199; nn_attention.fd:242; nn_transformer.fd:493 | exp/log of softmax, sigmoid, silu, log-softmax, cross-entropy | yes with `FIDES_DETERMINISTIC=1` (det_exp/det_ln); C library otherwise |
| stdlib/nn_attention.fd:706-751, nn_transformer.fd:70-72, 106-165, 447-448 | RoPE angles and ALiBi slopes: `math_pow`, `math_sin`, `math_cos` | **no across systems**, not switched (no det_sin/det_cos/det_pow yet) |
| stdlib/sampling.fd:146 `sampling_softmax`, :699 (beam log-sum-exp) | `math_exp` | **no across systems** (a probability's last bit can move a draw at a boundary); sampling.fd is not switched (see below) |
| stdlib/llm.fd:687 (rms norm `math_sqrt`) | exact | yes |
| stdlib/llm.fd:743-745 (RoPE `math_pow`, `math_cos`, `math_sin`), :758 (silu `math_exp`), :792, :978 (attention softmax `math_exp`) | the C library, computed in f64 and rounded to f32 | **no across systems**; llm.fd is not switched (below) |
| stdlib/tensor.fd (the `p_tensor_*` builtins) | the runtimes: C runtime compiler/codegen_c.fd:21684 (softmax `exp`), :22199 (matmul, index order); stdlib/pe_runtime/tensor.fd:827, 904 (`pet_c_exp`); the interpreter compiler/interp.fd | order fixed on every path; exp from each runtime's C library: **no across systems** |

## What is left for the files this change did not touch

- **stdlib/blas.fd**: in `blas_init` (blas.fd:122), `if det_on() {
  g_blas_why = "FIDES_DETERMINISTIC=1"; return; }` before the library
  search, next to the `FIDES_BLAS=none` test: every `blas_*` call then
  takes the Fides kernels, which are deterministic. (Today:
  `FIDES_BLAS=none` does the same by hand.)
- **stdlib/llm.fd**: `use determinism;` and `det_math_exp` in place of
  `math_exp` at llm.fd:758, 792 and 978; RoPE (743-745) needs a
  deterministic pow/sin/cos (not written yet). `llm_forward_pure` is
  declared `!Pure`, and `det_on()` reads the environment, so the pure
  path cannot call it: it needs a `det: bool` parameter (or the switch
  read by the caller), or `det_exp` unconditionally.
- **stdlib/sampling.fd** (not in this change's file list):
  `det_math_exp` at sampling.fd:146 and 699.
- **compiler/main.fd**, the `--deterministic` flag: for `fid run`, set
  `FIDES_DETERMINISTIC=1` in the process environment before the program
  starts (the interpreter's `p_getenv` then sees it); for `ccompile`,
  `emit` and `build`, make the built program start with the switch on
  (emit a call of `det_force(true)` at the top of `main` when the program
  imports `determinism`, or a startup that sets the variable), and refuse
  or warn where a BLAS library would otherwise be linked
  (`blas_cblas.fd`'s `extern "C" link "openblas"`). The flag belongs in
  the CLI flag table (tests/tooling/fc69-flag-table-check.sh).
- **Deterministic pow, sin and cos** (for RoPE, ALiBi and
  `TC_OP_POW`): `det_pow(x, y)` as `det_exp(y * det_ln(x))` loses up to
  ~|y ln x| ulps and is not good enough; fdlibm's e_pow.c and k_sin/k_cos
  with the Payne-Hanek reduction are the candidates. special.fd's
  double-double exp/log kernels (`spx_exp_dd`) could serve too if
  special.fd exported them.

## The test

`tests/determinism/check.sh` runs `sampler_mlp.fd` (a seeded sampler over a
two-layer MLP in tensorcore), `par_reduce.fd` (a task reduction over fixed
chunks), `hashmap_output.fd` (word counts written from hash maps) and
`seeded_shuffle.fd` (random.fd and nn_init draws) RUNS times with and
without the switch, on `run` (and `ccompile`/`emit` with EMIT=1), and
compares the switch-on hashes with `tests/determinism/expected-hashes.txt`,
recorded on Windows x86-64 with `fid run`: the hashes Linux and macOS must
print too. `walks_map.fd` in the same folder is a fixture of
scripts/determinism-check.sh, not one of these programs; none of the four
calls `.keys()`/`.values()`, so that script's source scan still reports
walks_map alone.

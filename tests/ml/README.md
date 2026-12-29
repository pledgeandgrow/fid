# tests/ml — numbers checked against an oracle (aiml-roadmap AI1)

Every number an ML function of the standard library computes is checked
against reference values that Python computes (NumPy, PyTorch, mpmath,
exact rational arithmetic), kept in the tree in `tests/ml/oracle/`.
Running the tests never needs Python; regenerating the oracle does.

```bash
bash tests/ml/check.sh                      # every test_*.fd on run, ccompile, emit
BACKENDS=run bash tests/ml/check.sh         # one backend (comma or space list)
FID=/path/to/fid.exe bash tests/ml/check.sh # the compiler (default: release/fid.exe, else fid)
bash tests/ml/check.sh tensor_elementwise tensor_softmax   # only these tests
python tests/ml/oracle/gen.py               # regenerate every oracle file (runs gen_*.py)
```

## Files

| File | What |
|---|---|
| `test_<name>.fd` | A self-checking program (below). check.sh runs every `test_*.fd` in this folder. |
| `oracle/gen_<name>.py` | Writes its oracle file(s) `oracle/<name>*.json`. Deterministic: fixed seeds, no time or machine dependence. |
| `oracle/<name>.json` | The oracle: inputs, wanted outputs, tolerance. |
| `oracle/gen.py` | Runs every `oracle/gen_*.py` (`python tests/ml/oracle/gen.py [name ...]`). |
| `check.sh` | The runner. |
| `xfail.txt` | Expected failures, one per test and backend, each with its reason. |
| `flash-attn-memory-check.sh` | AI21: `fa_flash`'s peak commit at sequence lengths 256 to 8192 grows linearly (under 64 MiB from 1024 to 8192); runs `flash_attn_peakmem.fd` through ccompile and emit. Not run by check.sh. |
| `qmatmul-bench.sh` | AI23: the quantized dot products against llama.cpp's kernels (`qmatmul_bench/ggml_vec_dots_bench.c`: its generic, AVX2 and `-march=native` builds), single-threaded, and every Fides checksum bit for bit against ggml's generic build. `REUSE=1` prints the table again. Not run by check.sh. |
| `stdlib/ml_oracle.fd` | The Fides helpers every test uses: hex floats, reading an oracle, tolerances, the report lines (API below). |

## A test

`tests/ml/test_<name>.fd` reads its oracle file `tests/ml/oracle/<name>.json`
(a path relative to the repository root: check.sh runs every backend from
there). A test that covers several functions may read one oracle file per
function instead (`test_tensor_elementwise.fd` reads `tensor_add.json`,
`tensor_sub.json`, ...); each function then has its own cases and its own
file. The test computes every case, compares it within the oracle's
tolerance, and prints:

- one line per failing case: `MISMATCH <case> got <x> want <y>`
  (`ml_oracle.fd` writes a float as its decimal text and its 16 hex digits:
  `got 0.5 [3fe0000000000000] want 0.25 [3fd0000000000000]`);
- other lines as it likes (they are ignored), except that
- the LAST line is exactly one of `PASS <name> <n> cases` (and `main`
  returns 0) or `FAIL <name> <k> of <n>` (and `main` returns 1), where
  `<name>` is the file name without `test_` and `.fd`.

A test passes on a backend when it builds, exits 0 and its last line is
`PASS <name> ...`. Anything else (a build error, a crash, a timeout, a
missing PASS line) fails.

## The oracle file

```json
{
  "name": "tensor_add",
  "function": "tensor::add",
  "reference": "numpy 2.4.0 float64 a + b",
  "generator": "tests/ml/oracle/gen_tensor.py",
  "tolerance": {"kind": "exact"},
  "cases": [
    {"id": "add/2x3_normal",
     "a": {"shape": [2, 3], "data": ["3ff0000000000000", "..."]},
     "b": {"shape": [2, 3], "data": ["..."]},
     "want": {"shape": [2, 3], "data": ["..."]}}
  ]
}
```

- **Floats are strings of 16 lowercase hex digits**, the IEEE-754 binary64
  bits (`"3ff0000000000000"` is 1.0, `"8000000000000000"` is -0.0,
  `"7ff8000000000000"` a NaN). An f32 value is written as the bits of its
  exact f64 widening. Nothing depends on decimal parsing or printing.
  Python: `struct.pack('>d', x).hex()`; Fides: `mlo_f64_to_hex(x)`,
  `mlo_hex_to_f64(h)`.
- Integers, booleans and strings are plain JSON; a shape or an index is an
  array of ints.
- A tensor is `{"shape": [...], "data": [hex, ...]}`, data in row-major
  (C) order.
- Field names inside a case are the function's own (each test knows its
  function's arguments); `id` is unique in the file and is what MISMATCH
  prints, with `[i]` added for element i of a tensor.
- **The tolerance** is stated per function at the top level and may be
  overridden in a case (`"tolerance"` inside the case):
  - `{"kind": "exact"}`: the bits are equal, except that any NaN matches
    any NaN. +0.0 and -0.0 differ. For results where IEEE arithmetic is
    exact or correctly rounded (add, sub, mul, scale, reshape, copies,
    max/min).
  - `{"kind": "close", "rel": hex, "abs": hex, "note": "rel 1e-12, abs 1e-300"}`:
    `|got - want| <= max(abs, rel * |want|)`; a NaN matches only a NaN, an
    infinity only the same infinity. For results that depend on the order
    of a sum or on libm (matmul, dot, sum, mean, sigmoid, softmax).
    `note` is for people; the hex values decide.
- The wanted values are the mathematically exact result rounded once to
  binary64 wherever the generator can compute it (Python `fractions` for
  sums and products, mpmath at 60 digits for exp), and the generator
  asserts that NumPy (or PyTorch) agrees within the stated tolerance. So a
  "close" tolerance is a bound on Fides's error, not on NumPy's.
- Keep each file under about 1 MB. A larger sampling run belongs in a
  separate script that check.sh does not run.

## xfail.txt

```
# <test> <backend> <reason ...>
tensor_softmax ccompile softmax over all elements, not the last axis (aiml-roadmap table); until AI10
```

- `<test>` is the name without `test_` (`test_` is accepted too);
  `<backend>` is `run`, `ccompile`, `emit` or `*` for all three.
- A listed failure prints `XFAIL` and does not fail the run. A listed test
  that passes prints `XPASS` and fails the run: remove its line.
- The reason says what is wrong and which goal removes it.

## check.sh

- Environment: `FID` (the compiler; default `release/fid.exe`, else `fid`
  on PATH), `BACKENDS` (default `run,ccompile,emit`), `JOBS` (default 1;
  builds share a memory-tight machine), `TIMEOUT` (seconds per program run,
  default 600), `OUT` (build folder, default `$TMPDIR/fid-ml-check`, never
  in the tree), `CC` for ccompile (default `zig cc` when zig is on PATH).
  `FID_HOME` is set to the repository so the tree's stdlib is used.
  `ML_ORACLE_DIR=<dir>` makes every test read its oracle files from `<dir>`
  instead of `tests/ml/oracle` (a native path: `cygpath -m` on Windows).
  That is how to see the check catch a wrong number without touching the
  tree: copy the oracle, change one value, run check.sh on the copy.
- Prints one line per test per backend
  (`PASS|FAIL|XFAIL|XPASS <backend> <name> <detail>`), the MISMATCH lines
  of a failure (the first 10), and a summary; exits 0 only when every test
  passes or fails as xfail.txt lists.

## stdlib/ml_oracle.fd

`use ml_oracle;` (it uses `json`, `fs` and `string`).

| Function | What |
|---|---|
| `mlo_hex_to_bits(h: str) -> i64` | 16 hex digits to the 64-bit pattern |
| `mlo_bits_to_hex(b: i64) -> str` | the pattern to 16 lowercase hex digits |
| `mlo_hex_to_f64(h: str) -> f64` | 16 hex digits to the f64 |
| `mlo_f64_to_hex(x: f64) -> str` | an f64 to its 16 hex digits |
| `mlo_load(name: str) -> JsonDoc` | reads and indexes `tests/ml/oracle/<name>.json`; prints `ORACLE MISSING <path>` (and `!d.ok`) when it cannot |
| `mlo_open(r: &mut MlReport, name: str) -> JsonDoc` | `mlo_load`, and one failing case `<name>/oracle` when the file is missing, invalid or has no case (use it: a test reading several files cannot then pass with one gone) |
| `mlo_path(name: str) -> str` | `tests/ml/oracle/<name>.json`, or `$ML_ORACLE_DIR/<name>.json` when that is set |
| `mlo_bits_of(d: &JsonDoc, node: i64) -> i64` | a hex string node as its bits (read in place, no copy) |
| `mlo_bits_is_nan(b: i64)`, `mlo_bits_is_inf(b: i64)` | classify bits |
| `mlo_show(x: f64) -> str`, `mlo_ints_text(v: Vec<i64>) -> str` | `0.5 [3fe0000000000000]`, `[2, 3]` |
| `mlo_cases(d: &JsonDoc) -> Vec<i64>` | the nodes of the `cases` array |
| `mlo_field(d: &JsonDoc, node: i64, key: str) -> i64` | a field's node (-1 when missing) |
| `mlo_id(d: &JsonDoc, case: i64) -> str` | a case's `id` |
| `mlo_f64_of(d: &JsonDoc, node: i64) -> f64` | a hex string node as an f64 |
| `mlo_bits_list(d: &JsonDoc, node: i64) -> Vec<i64>` | an array of hex strings as bit patterns |
| `mlo_int_list(d: &JsonDoc, node: i64) -> Vec<i64>` | an array of ints (a shape, an index) |
| `mlo_int_of(d: &JsonDoc, node: i64) -> i64`, `mlo_str_of(d: &JsonDoc, node: i64) -> str` | plain values |
| `MlTol`, `mlo_tol_exact()`, `mlo_tol_close(rel: f64, abs: f64)`, `mlo_tol(d: &JsonDoc, case: i64) -> MlTol` | tolerances; `mlo_tol` reads the case's `tolerance`, else the file's |
| `mlo_f64_ok(got: f64, want: f64, t: &MlTol) -> bool` | the comparison above |
| `MlReport`, `mlo_report(name: str) -> MlReport` | counts cases and failures |
| `mlo_check_f64(r: &mut MlReport, id: str, got: f64, want: f64, t: &MlTol)` | one float case |
| `mlo_check_bits(r: &mut MlReport, id: str, got: f64, want_bits: i64, t: &MlTol)` | the same, wanted value as bits |
| `mlo_check_int(r: &mut MlReport, id: str, got: i64, want: i64)` | one integer case |
| `mlo_check_str(r: &mut MlReport, id: str, got: str, want: str)` | one string case |
| `mlo_check_ints(r: &mut MlReport, id: str, got: Vec<i64>, want: Vec<i64>)` | a shape or an index list |
| `mlo_ok(r: &mut MlReport)`, `mlo_bad(r: &mut MlReport, id: str, got: str, want: str)` | count a case by hand |
| `mlo_finish(r: &MlReport) -> i64` | prints the `PASS`/`FAIL` line, returns 0 or 1 (return it from `main`) |

A case is one call of `mlo_check_*` (or `mlo_ok`/`mlo_bad`): a tensor of 6
elements checked element by element counts 6 cases.

Speed: `fid run` is slow on text (about a millisecond per byte to index
JSON on the Nov 28 build): an 8 KB oracle takes some 8 s to index under
`run` and milliseconds under ccompile and emit. Keep the oracle a test
reads under `run` to tens of KB, and read floats with `mlo_bits_of` /
`mlo_bits_list` (in place) rather than `jd_str` + `mlo_hex_to_bits`.

## The tensor tests (AI1)

`oracle/gen_tensor.py` writes one file per function of `stdlib/tensor.fd`
(27: `tensor_<fn>.json`); eight tests read them:

| Test | Functions (oracle files) |
|---|---|
| `test_tensor_create.fd` | zeros, ones, filled, from_vec |
| `test_tensor_access.fd` | get, set, shape, ndim, size |
| `test_tensor_layout.fd` | reshape, transpose, clone |
| `test_tensor_elementwise.fd` | add, sub, mul, scale, relu, sigmoid |
| `test_tensor_linalg.fd` | matmul, dot |
| `test_tensor_reduce.fd` | sum, mean, max, min |
| `test_tensor_softmax.fd` | softmax (its own test: xfail on ccompile until AI10) |
| `test_tensor_text.fd` | to_str, to_json |

Input tensors are built as `zeros(shape)` then `set` per element; results
are read with `shape` and `get`. Tolerances: exact for creation, access,
layout, add, sub, mul, scale, relu, max, min and the text functions;
close for matmul and dot (rel 1e-12, abs 1e-13; exact for integer cases),
sum and mean (rel 1e-12, abs 1e-12), sigmoid and softmax (rel 1e-14,
abs 1e-300). Not covered because tensor.fd does not say what they give:
NaN in max/min/relu, -0.0 in relu, 0-d tensors, to_str of more than two
dimensions, transpose of more than two.

## The tokenizer test (AI33)

`oracle/gen_tokenizer.py` uses the Python `tokenizers` and `sentencepiece`
packages to write `tokenizer_corpus.json` (1,000 deterministic Unicode,
whitespace, normalization, malformed-control and multilingual strings) and
one oracle per pinned tokenizer in `tests/ml/data/tokenizers/`.
`test_tokenizer.fd` loads all ten Hugging Face `tokenizers.json` files and
all four SentencePiece `.model` files, compares ids and decode output for
every corpus sentence, checks representative chunked streaming encodes, and
checks malformed UTF-8 against SentencePiece's byte-oriented behavior. It is
exact: no tolerances and no sampled subset.

## The decoder test (AI37)

`oracle/gen_llm.py` writes a deterministic two-layer Llama-family f32
safetensors model under `tests/ml/data/llm/toy2/` and a PyTorch oracle in
`oracle/llm_toy.json`. `test_llm.fd` loads the config and weights through
`stdlib/llm.fd`, runs ten prompts, and compares every position's logits
within rel 1e-4 / abs 2e-4. The model exercises grouped-query attention,
RoPE, RMS norm, SwiGLU, q/k/v biases and an untied output head.

`oracle/gen_llm_real.py` writes the opt-in real-model oracle
`tests/ml/data/llm/qwen25_05b/oracle.safetensors` from
Qwen2.5-0.5B-Instruct through PyTorch/transformers in float32.
`test_llm_real.fd` is skipped unless `LLM_REAL=1`; then it loads the local
BF16 checkpoint (`QWEN25_MODEL_DIR` or the Hugging Face cache), converts it
through `stdlib/llm.fd`, compares all positions' logits within abs 1e-2 and
checks next-token argmax. On Dec 2 it passed 20/20 checks: max difference
0.000787 over ten prompts and 0/46 argmax mismatches.

`test_llm_batch.fd` (AI40): batched decoding correctness — four prompts
through `llm_batch_greedy` produce exactly the tokens `llm_greedy_kv`
generates alone — plus a toy throughput comparison. `test_llm_batch_real.fd`
is the real-model gate, skipped unless `LLM_BATCH_REAL=1`: 16 concurrent
sequences against 16 sequential on Qwen2.5-0.5B; on Dec 3 it measured
24,660 ms vs 263,233 ms = 10.67× (gate: 3×).

`test_llm_gguf.fd` (AI49): GGUF weight loading — `oracle/gen_llm_gguf.py`
converts the toy2 safetensors checkpoint to `tests/ml/data/llm/toy2.gguf`;
the test checks the GGUF load's logits match the safetensors load bit for
bit and greedy generation matches token for token, through both
`llm_load_gguf` and the `llm_load` dispatcher. The fixture embeds
`tokenizer.ggml.*`; it is also copied to a path without a neighboring
`tokenizer.json` to verify that native metadata gives identical token ids.
The test also checks that each model's layer and output tensor views stay
inside its single contiguous weight arena. See
`docs/benchmarks.md` for the real-model load/peak sample;
the allocation-count gate remains open.

`test_llm_sampling.fd`: the sampling wiring in generation — `llm_generate`
(KV-cached) with a `Sampler` (AI39): temperature 0 is exactly
`llm_greedy_kv` token for token, a seed is deterministic across runs, and
top-k 1 is greedy at any temperature.

`test_llm_zoo.fd` (AI49): ten pinned fixtures — toy2 plus nine tiny
llama-family zoo models from `oracle/gen_llm_zoo.py` — each loaded through
the one `llm_load` call and greedy-generated from; verifies the
config-matrix acceptance and tokenizer wiring, not numeric exactness.

`test_llm_kv.fd` (inference engine): KV-cached decoding must reproduce the
uncached greedy tokens exactly and measures the speedup; the flat
step-major cache (`LlmKv` in stdlib/llm.fd) avoids nested-Vec copies.

`test_llm_gen_real.fd`: end-to-end real-model generation — one `llm_load`
of Qwen2.5-0.5B-Instruct, prompt encoded with the model's own tokenizer,
KV-cached greedy decoding, decoded back to text. Opt-in with
LLM_GEN_REAL=1 (memory-bound, minutes); no numeric oracle — correctness is
owned by test_llm_kv (exactness) and test_llm_real (logits oracle).

The AI48 loader preflight can be exercised with `bench_llm_arena.fd` and a
local model path: `FID_MEM_LIMIT=1G` on Qwen2.5-0.5B-Instruct reports the
2,520,669,696-byte packed arena request and refuses before allocating it.
This does not yet test request-level KV/activation reservations.

`test_qmatmul.fd` (AI23): Q8_0 and Q4_0 quantization, dot products and matmul against `oracle/qmatmul.json` (a NumPy float32 port of ggml's reference C): the bytes byte for byte, each block's integer sum, every f32 result bit for bit. The dot products run the runtime builtin `p_qm_vec_dot` (an AVX2 kernel on x86-64 where the CPU has it, `tests/ml/qmatmul-bench.sh`); every dot case also checks it against `qm_vec_dot_scalar`, the reference in Fides, and `run_kernel` does so on adversarial data (int8 -128 and 127, subnormal scales, 1 to 257 blocks, blocks not at offset 0). With `FA_LONG=1` `test_flash_attn.fd` (AI21) adds the 1024 to 8192 lengths of `oracle/flash_attn_xlong.json`.

`test_retrieval.fd` (AI44): exact cosine top-k and HNSW over flat
`Vec<f32>` embeddings, plus binary save/reload and RAG prompt assembly.
The deterministic 10k x 128 gate uses M=16, efConstruction=200 and
efSearch=512; on Dec 3 it matched 997/1000 exact top-10 results (0.997
recall) over 100 random queries, built in 35.043 s with ccompile, and
returned identical neighbor ids and scores after reload. A 1M x 384 run was
stopped after 189 s to preserve host memory headroom and produced no recall
result; the roadmap gate remains open. Set `FID_RETRIEVAL_COUNT`,
`FID_RETRIEVAL_DIM`, `FID_RETRIEVAL_QUERIES` and
`FID_RETRIEVAL_EF_SEARCH` to scale the same deterministic gate; the exact
baseline reads `index.vectors` to avoid a second full copy of the corpus.

`test_openai_sampling.fd`: the real engine's temperature-0 output matches
greedy decoding token-for-token; nonzero temperature/top-p sampling is
repeatable for the same seed.

`test_llm_speculative.fd` (AI43): exact greedy equality for 100 prompts
with toy2 as both draft and target, a forced divergent draft proposal to
exercise rejection/cache rebuild, and accepted tokens per step. The
0.1B/0.5B performance pair remains an opt-in real-model gate.

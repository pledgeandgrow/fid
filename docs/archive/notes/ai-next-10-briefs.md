# Implementation briefs for the next 10 AI goals

Written Dec 3 after closing AI40/GGUF/AI45-engine/AI26. Each brief has:
what exists, the exact seams, the traps, the test pattern. Read the
matching roadmap entry in aiml-roadmap.md first.

## Hard-won facts every goal benefits from

- **Fides `Vec::get` COPIES.** Mutation through a retrieved nested
  Vec/struct silently does not persist (copy-on-write). Use flat buffers
  with index arithmetic for any mutable nested structure. Verified
  empirically; this cost a redesign in the KV cache.
- **blas_sgemm keeps ascending-k order**, so n=1 matvec rows are
  bit-identical to the same rows in a batched GEMM. Batching/caching
  correctness tests can demand EXACT equality, not tolerance.
- **Vec<f32> is NOT compact** — 8 bytes per element, mixed f32/f64 bit
  forms. Memory-bound workloads pay double traffic. TG21 in
  llvm-roadmap.md has the full fix blueprint. Never assume compactness.
- **Release compiler works fine**: `./release/fid.exe ccompile x.fd -o x.exe`.
  The compiler TREE does not build (mid-refactor, another agent) — do not
  touch compiler/*.fd until that lands.
- Tests live in tests/ml/, oracle generators in tests/ml/oracle/gen_*.py,
  fixtures in tests/ml/data/. Document in tests/ml/README.md. Real-model
  tests are opt-in env vars (LLM_REAL=1 pattern).
- toy2 (tests/ml/data/llm/toy2 + toy2.gguf) is the fast correctness
  model; Qwen2.5-0.5B in the HF cache is the real one (QWEN_DIR env).
- `fid lint stdlib/x.fd` must be clean; run it before declaring done.

## 1. AI44 — Embeddings and retrieval (M-L)

Exists: nn embeddings layers, blas, the server's stub oai_embed seam
(stdlib/openai_server.fd line ~460, same replacement pattern as
oai_generate which is now wired — copy that pattern).
Work: cosine similarity + exact top-k over flat Vec<f32> (half day);
HNSW index — hierarchical navigable small world, layers with decreasing
density, greedy search per layer, file persistence (half the work is the
serialization format). Test recall vs exact on random vectors at 10k×128
first, scale toward the 1M×384 done-when only if memory allows (the
compact-vec wall: 1M×384×8B = 3GB, possible but tight).
Trap: HNSW neighbor lists are exactly the nested-mutable-structure
pattern — use flat CSR-style arrays (offsets + neighbors), NOT Vec<Vec>.

## 2. AI48 — Hard memory ceiling (M)

Exists: arena allocator pieces (check stdlib/arena.fd, core alloc);
the 0.5B OOM is the concrete motivation.
Work: a global byte budget checked at every allocation point; the model
loader accounting. The done-when is about graceful refusal, not crashing.
Small surface, mostly careful plumbing.

Dec 3: `FID_MEM_LIMIT` is enforced by the generated-C allocator, and the
safetensors/GGUF loaders now preflight packed arena bytes against that
configured limit before allocating the weight arena. A Qwen2.5-0.5B load
under `FID_MEM_LIMIT=1G` refused its 2,520,669,696-byte arena against the
1,073,741,824-byte limit. Request-level KV/activation reservations and a
named refusal that keeps the server alive remain open.

## 3. AI24 — Weights in one arena, read once (M)

Implemented: `LlmModel` owns one pre-sized packed `Vec<i64>` with two f32
bit patterns per cell; layer tensors are offset/length views. This avoids
the 8-byte cells in `Vec<f32>`. Safetensors are read directly from the
mapped view, and GGUF reuses one dequantization scratch buffer while filling
the arena.
The toy fixture verifies view bounds and exact logits. Initial load/peak
figures on Qwen2.5-0.5B-Instruct are in `docs/perf/llm-arena-qwen25-0.5b.md`.
Validated after the safetensors layer lookup stopped constructing per-layer
strings: the real Qwen2.5-0.5B-Instruct load took 43.91 s at 3,354.5 MiB peak
working set / 2,497.1 MiB private bytes after the AI48 preflight was added.
`fid explain --alloc` reports five
static loader sites, including one pre-sized weight-arena buffer and no
successful per-layer name-allocation site. This is static allocation-site
evidence, not a runtime allocation counter, so the formal allocation-count
criterion remains open. The load sample is warm-cache, not a controlled
cold-cache comparison.

## 4. AI42 — Quantized inference end-to-end (M)

Half done already: gguf.fd dequantizes Q2_K-Q6_K/Q8/Q4_0/Q8_0 to f32 —
a dequantized GGUF RUNS today (correctness-wise). Missing: the speed.
Work: (a) verify perplexity parity q8 vs f32 on wikitext-2 (done-when:
within 0.5%); the harness for perplexity needs writing (sliding window,
stride 2048). (b) the 1.5× speed requirement needs true quantized
matmul — that is AI23 and COMPILER-BLOCKED. Honest closeout may be
perplexity-only with the speed clause explicitly blocked on TG23.

## 5. AI43 — Speculative decoding (L)

Exists: KV cache, batching, sampling. The classic draft+verify scheme:
toy2 can be BOTH draft and target in tests (self-speculative); better,
make a second smaller fixture.
Work: draft k tokens with the small model, verify in one batched forward
of the target (the batching machinery is exactly what verification
needs), accept longest matching prefix. Correctness test is EXACT
(ascending-k property): speculative output must equal greedy token for
token. Measure acceptance rate + speedup on the real model.

## 6. AI47 — Production behaviour (M)

Exists: the live server, metrics, the named soak memory-growth failure
in openai-server-check.sh.
Work: reproduce the soak test, find the leak (per-request allocations —
the cache writeback copies are prime suspects; --leaks flag exists:
`fid run x --leaks`), fix, add graceful degradation. Concurrency +
Fides globals: weights are read-only-shared, caches are per-request
local — that part is safe by design.

## 7. AI15 — blocked f32 GEMM (COMPILER-BLOCKED)

Do not start until the tree builds. The full blueprint is in
llvm-roadmap.md TG21/TG22/TG23 entries — read those first, they correct
several wrong assumptions (no phi construction exists; the write
conversion funnel is below IR). Current state: packed-register fallback
at 3.3 GFLOP/s vs OpenBLAS ~30x. Nothing more is possible in stdlib.

## 8. AI19 — @simd on f32 loops (COMPILER-BLOCKED)
## 9. AI23 — Quantized matmul (COMPILER-BLOCKED)

Both need TG23 (hardware f32 lanes) first. Same blueprint.

## 10. AI60 — Shapes checked at compile time (COMPILER-BLOCKED)

Typechecker work; needs the finished refactor tree.

## Untracked small wiring (hours each, highest value density)

a. **Sampling passthrough**: server's request already parses temperature/
   top_p; thread them into oai_engine_generate, use llm_generate with a
   configured Sampler instead of llm_greedy_kv. ~50 lines + test.
b. **Batching under the server**: when N requests are in flight, step
   them together with llm_batch_step instead of sequential forwards.
   The batch correctness is proven; the work is the scheduler loop.
c. **GGUF-native tokenizer**: tokenizer.ggml.tokens/merges/scores in the
   gguf metadata → construct a Tokenizer directly. llama.cpp BPE differs
   subtly from HF byte-level (piece merging by score over the whole
   sequence); tokenizer.fd's sentencepiece-BPE path is the closer match.

Dec 3 status: sampling passthrough is wired for the loaded engine and
covered by `test_openai_sampling.fd` (temperature 0 equals greedy; seeded
sampling repeats; invalid temperature/top_p are rejected). GGUF-native
tokenizer metadata is read and tested with no adjacent tokenizer.json by
`test_llm_gguf.fd`. Batching across independent in-flight server requests
is still open; the existing batch correctness test does not provide the
request scheduler.

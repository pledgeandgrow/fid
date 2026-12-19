# Fused kernels and quantized inference, Dec 18 2026

Measurements for aiml-roadmap AI20 (`stdlib/fused.fd`) and AI42
(`stdlib/qinfer.fd`). Compiler: `build/wide12/fid-dev.exe`. Backends: `emit`
(pe_ir) and `ccompile` (zig cc). The machine (16 logical processors) was at
about 95% CPU load from other builds during every run, so the absolute
numbers are low and noisy; the ratios are what to read.

## AI20: fused kernels

`tests/ml/bench/bench_fused.fd`, f64, rows of 1024 elements, 64 MiB of
input (8 MiB for the kernels that call exp or erfc per element). GB/s
counts the input and the output once each. `stream` is the Fides loop
`out[i] = x[i] * s` over the same size. `composed` is the same result by
the library's separate operations.

| Kernel | emit GB/s | of stream | ccompile GB/s | of stream | against composed |
|---|---|---|---|---|---|
| stream (scale), 64 MiB | 8.42 | | 8.43 | | |
| bias + relu | 3.00 | 36% | 4.81 | 57% | 3.9x / 4.3x |
| RMS norm | 2.83 | 34% | 3.91 | 46% | 10.9x / 9.3x |
| layer norm | 1.79 | 21% | 2.15 | 26% | 11.1x / 8.4x |
| stream (scale), 8 MiB | 5.80 | | 7.20 | | |
| softmax | 0.59 | 10% | 1.22 | 17% | 1.5x / 1.7x |
| bias + silu | 0.47 | 8% | 0.83 | 12% | 1.3x / 1.2x |
| gelu | 0.05 | 0.9% | 0.05 | 0.7% | 1.1x / 1.2x |
| bias + gelu | 0.03 | 0.6% | 0.04 | 0.6% | 0.8x / 1.0x |

Every result is the composed operations' bits (`tests/ml/test_fused.fd`:
largest distance 0 ulp over 13,275 compared values, on `run`, `emit` and
`ccompile`).

No kernel reaches 80% of the stream figure. Why:

- The stream loop itself is not bound by memory here: it is a scalar loop
  of one load, one multiply and one store an element. A row kernel that
  runs two (RMS norm, softmax) or three (layer norm) scalar loops over a
  row in the cache does two or three times that work, and lands at a half
  or a third of the stream figure, which is what is measured. The input is
  read from memory once, but the saving does not show until the loops are
  vector code (AI19).
- Softmax, silu and gelu are bound by the scalar function: `math_exp` is
  about 10 ns a call and the erfc of `act_gelu` (a 120-term continued
  fraction) about 500 ns, against about 2 ns an element for the stream
  loop. They need a vector exp and a cheaper erfc with the same bits
  policy before bandwidth is the limit.

## AI42: quantized weights, f32 activations

`tests/ml/bench/bench_qppl.fd`. No 0.5B model in GGUF and no
wikitext-2-raw are on this machine, and nothing was downloaded. The models
are the three GGUF files under `tests/ml/data/gguf-public`; the token
stream is a 380-word story in the bench file, cut into each file's
vocabulary by longest match (not SentencePiece's own segmentation).

Perplexity (identical on `emit` and `ccompile` to the digits shown):

| Model | Weights | Perplexity | Against f32 |
|---|---|---|---|
| stories260K (F32 file), 738 scored tokens, ctx 256 | F32 | 6.5552 | |
| | Q8_0, quantized here | 6.5490 | -0.09% |
| | Q4_0, quantized here | 7.4188 | +13.2% |
| stories15M-q8_0.gguf, 479 scored tokens, ctx 128 | the file's Q8_0 blocks | 8.1973 | |
| | the same weights dequantized to f32 | 8.1973 | 0.0000% |
| stories15M-q4_0.gguf | the file's Q4_0 blocks (output matrix Q8_0) | 9.8415 | +20.1% against the Q8_0 file |
| | the same weights dequantized to f32 | 9.8415 | 0.0000% |

In stories260K the five `ffn_down` matrices have rows of 172 elements,
which are not whole blocks of 32, and stay F32 (as llama.cpp leaves them).
There is no f32 file of stories15M on disk, so its Q8_0 file stands in for
f32 in the last comparison.

Speed, tokens a second through the decoder (stories15M, 483 tokens in four
windows; two `ccompile` runs under different load):

| Weights | emit | ccompile, run 1 | ccompile, run 2 |
|---|---|---|---|
| Q8_0 file, quantized kernels | 7.86 | 50.46 | 35.91 |
| the same weights as F32 (qinfer's f32 kernel) | 6.09 | 29.22 | 24.36 |
| ratio | 1.29x | 1.73x | 1.47x |
| Q4_0 file, quantized kernels | 8.00 | 49.54 | 36.31 |
| the same weights as F32 | 5.99 | 28.99 | 19.80 |
| ratio | 1.34x | 1.71x | 1.83x |
| `llm_forward_pure` (stdlib/llm.fd's f32 path), 16 tokens | 3.78 | 9.34 | 8.54 |

On stories260K (hidden size 64) the quantized kernels are 0.83x the f32
speed on `emit` and 1.14x to 1.31x on `ccompile`: one block a row leaves
the kernels little to amortize.

RoPE: GGUF files of the llama architecture turn the pairs (2i, 2i + 1).
With the pairs (i, i + d/2) that `stdlib/llm.fd` applies to every model,
stories260K's perplexity is 95.7 instead of 6.56 and stories15M-q8_0's
99.5 instead of 8.20.

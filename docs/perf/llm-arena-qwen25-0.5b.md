# LLM Weight Arena Load — Qwen2.5-0.5B-Instruct

Measured with the cached Hugging Face snapshot
`Qwen/Qwen2.5-0.5B-Instruct` (24 layers; 630,167,424 f32 weights) using the
native C backend on Windows. The loader reported `format=safetensors` and
`arch=Qwen2ForCausalLM`.

| Representation | Load time | Peak working set | Peak private bytes |
|---|---:|---:|---:|
| One `Vec<f32>` arena | 42.01 s | 5,758.9 MiB | 4,911.7 MiB |
| Packed f32-bit arena | 29.77 s | 3,355.1 MiB | 2,545.3 MiB |
| Packed arena after allocation-site refactor | 37.39 s | 3,353.2 MiB | 2,493.1 MiB |
| Final loader with budget preflight | 43.91 s | 3,354.5 MiB | 2,497.1 MiB |

The packed representation stores two f32 bit patterns per `i64` cell and
keeps tensor offsets measured in f32 elements. The latest run includes the
safetensors lookup refactor and AI48 loader preflight; it ran while the HNSW
scale test and other builds were active. The packed runs used cached files
and were not controlled repeat measurements; peak memory was sampled from
the process every 250 ms.

Re-run the load with any local HF model directory:

```powershell
$env:FIDES_BENCH_MODEL = 'C:\path\to\Qwen2.5-0.5B-Instruct'
.\release\fid.exe ccompile tests\ml\bench_llm_arena.fd -o build\bench_llm_arena.exe
Measure-Command { .\build\bench_llm_arena.exe }
```

This verifies that the 0.5B-class model loads through the one-arena path and
records peak/load figures. `fid explain --alloc` reports five static sites
for `llm_load_safetensors`, with the pre-sized arena as the single
weight-buffer allocation and no successful per-layer name creation. This is
not a runtime allocation counter; the formal allocation-count criterion is
still open. The load measurements are warm-cache samples, not a controlled
cold/repeated benchmark.

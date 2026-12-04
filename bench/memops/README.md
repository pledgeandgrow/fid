# Runtime memory routines (competitive roadmap OP23)

`memops.fd` times the runtime's byte search, block compare, block copy,
string compare and string hash (core's `p_mem_find_byte`, `p_bytes_eq`,
`p_mem_copy`, `str_compare`, `p_str_hash`) against the same work done by a
byte loop in the program, on the same 1 MB blocks and 64 KB strings, and
checks that both give the same answers.

```bash
bash bench/memops/run.sh                       # every backend here
FID=release/fid.exe TARGETS="c native" bash bench/memops/run.sh
```

What each backend runs for those routines:

| Backend | Routines |
|---|---|
| C (`ccompile`) | the C library: `memchr`, `memcmp`, `memmove`; a word-at-a-time compare and hash (codegen_c.fd fast core bodies) |
| pe_ir (`emit` on Windows) | msvcrt's `memchr`, `memcmp`, `memcpy` (stdlib/pe_runtime/base.fd) |
| machine layer (Linux targets, `--nat`) | stdlib/linux_runtime/base.fd: two words (16 bytes) per step for the search, words for compare, copy, fill and hash |
| interpreter | core's byte loops (not timed: the interpreter is not a speed target) |

## Numbers

In [docs/benchmarks.md](../../docs/benchmarks.md) (OP23, Nov 16–17). The
block routines of the machine layer's runtime are still word loops:
vector code there (SSE2/AVX2, NEON, RVV, by lowering a call of one by its
name as `simd_lanes_*` is lowered) would close the gap to msvcrt; see
docs/reference/machine-layer.md.

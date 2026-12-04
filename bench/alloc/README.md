# bench/alloc: allocator speed (competitive roadmap RT8)

Five programs in the shapes of mimalloc-bench's tests, each in C
(`c/*.c`, the allocator chosen by `c/alloc.h`) and in Fides (`fides/*.fd`,
`p_malloc`/`p_free`), the same blocks in the same order:

| program | shape (mimalloc-bench) | what it does |
|---------|------------------------|--------------|
| small   | alloc-test, cfrac      | 40 rounds of 100,000 blocks of 16..271 bytes, every other one freed and refilled, then all freed newest first |
| churn   | glibc-simple, rptest   | a ring of 64 live blocks, 30 million times the oldest freed and a new one of 8..135 bytes made |
| sizes   | sh6bench, sh8bench     | 20,000 slots, 4 million random replacements by blocks of 8 bytes to 64 KB (log-uniform) |
| threads | larson, xmalloc-test   | 4 threads at once, blocks freed by a thread other than the one that made them |
| large   | malloc-large           | 64 slots, 40,000 replacements by blocks of 64 KB to 4 MB, one word written per page |

`bash bench/alloc/run.sh` builds every C program five ways (the C
library's `malloc` and `calloc`, mimalloc's `mi_malloc` and `mi_zalloc`,
fid's `p_malloc` from the C runtime `fid dump-c c/rt.fd` writes) and the
Fides programs with `fid ccompile` and `fid emit`, runs each `RUNS` times
and prints the best time of each and fid's time over mimalloc's. Every
variant of a program must print the same number. mimalloc's source is
`MIMALLOC_DIR`, the copy cargo keeps for the mimalloc crate, or a clone
(`MIMALLOC_FETCH=1`); see the script's header.

fid hands out zeroed memory (a Fides allocation reads as zero), so its
fair comparison is `mi_zalloc` (`mi-z`); `mi_malloc` (`mi`) does not zero.

## Results

[docs/benchmarks.md](../../docs/benchmarks.md) keeps them (RT8, Nov 17 and
Nov 22). In short: without the zeroing fid is at or below `mi_malloc`; with
it, 1.4-1.8x `mi_malloc` on the small-block programs and faster than
`mi_zalloc` on all of them.

## How the C runtime's allocator works (compiler/codegen_c.fd)

- Each thread allocates from a heap of its own (free lists, chunks, trim
  counts, span cache) that goes to a pool when the thread ends and is
  taken whole by the next thread. A 4 MB chunk is aligned to its size and
  names its owner heap, so a block freed by another thread goes back to
  its owner.
- `p_malloc` / `__p_malloc_uninit` are one inline path for blocks up to
  1016 bytes (class by table, the list head) that reads the heap through
  the thread pointer. A reused block is zeroed in the bytes asked for
  (rounded up to 16), not the whole class (`-DP_ZERO_FULL`: the old way),
  with `__p_zero` (constant-size stores up to 256 bytes, `rep stosb`
  beyond on x86-64). `__p_malloc_uninit` skips the zeroing (core and the
  runtimes only; core's `p_malloc_uninit` calls it); `-DUNINIT` builds the
  C programs with it, and `sizes_uninit.c` is sizes so, like for like with
  mimalloc.
- Left out: a per-thread cache of mapped spans over 1 MB (about 20% on
  large) would keep freed memory resident, against RT7.

`tests/bootstrap/test_alloc_reuse_zero.fd` checks that a reused block is
zero in every byte asked for on every backend; `check_owner.c` checks the
uninit blocks and owner return across threads (not a benchmark).

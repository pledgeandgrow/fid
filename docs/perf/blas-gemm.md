# f32 GEMM written in Fides: speed and thread scaling (AI15, AI18)

Measured Dec 18 2026 with `tests/tooling/blas-bench.sh` (the program is
`tests/ml/blas_bench.fd`, NumPy's side `tests/tooling/blas_bench.py`), the
compiler `build/wide12/fid-dev.exe`.

- Machine: AMD Ryzen 7 250 (8 cores, 16 threads), Windows 11, 32 GB.
- **The machine was not idle.** Other builds ran during every measurement
  (the processor load read 60% to 99% before the runs). Every time is the
  best of at least 3 runs (of as many as fit in 300 ms), but the numbers
  below are lower bounds, and the thread scaling most of all. They have to
  be taken again on an idle machine.
- NumPy 2.4.3 with its bundled OpenBLAS 0.3.31.dev, `OPENBLAS_NUM_THREADS=1`
  for the single-thread columns.
- What is timed: `C = A * B`, N x N x N, f32, `FIDES_BLAS=none` (no
  library). "raw" is `blas_fides_sgemm_raw` on raw f32 arrays; "Vec" is
  `blas_fides_sgemm_ref`, which copies its `Vec<f32>` operands in and the
  result out. GFLOP/s is 2 N^3 / time.
- Differences are between the Fides product (the Vec entry) and NumPy's
  float32 `A @ B` on the same inputs (values in [-1, 1)). The Fides product
  has the same bits on every build below, and on `fid run`
  (`tests/ml/test_blas_blocked.fd`).

## One thread

### The C path with gcc 15.2 (`CC=gcc`, the compiler `fid ccompile` picks on this machine)

| N | build | raw ms | raw GFLOP/s | Vec ms | Vec GFLOP/s | NumPy 1 thread ms | NumPy GFLOP/s | max abs diff | diff / max abs C |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 256 | ccompile | 0.97 | 34.5 | 1.12 | 30.0 | 0.26 | 131.6 | 5.72e-06 | 2.68e-07 |
| 256 | ccompile --cpu x86-64-v3 | 0.46 | 73.6 | 0.58 | 57.6 | 0.26 | 131.6 | 5.72e-06 | 2.68e-07 |
| 512 | ccompile | 7.62 | 35.2 | 7.98 | 33.6 | 2.32 | 115.8 | 3.24e-05 | 9.87e-07 |
| 512 | ccompile --cpu x86-64-v3 | 3.13 | 85.6 | 3.62 | 74.1 | 2.32 | 115.8 | 3.24e-05 | 9.87e-07 |
| 1024 | ccompile | 62.78 | 34.2 | 63.98 | 33.6 | 18.52 | 115.9 | 7.63e-05 | 1.4e-06 |
| 1024 | ccompile --cpu x86-64-v3 | 26.29 | 81.7 | 27.34 | 78.5 | 18.52 | 115.9 | 7.63e-05 | 1.4e-06 |
| 2048 | ccompile | 494.04 | 34.8 | 489.12 | 35.1 | 136.91 | 125.5 | 0.000187 | 2.41e-06 |
| 2048 | ccompile --cpu x86-64-v3 | 222.37 | 77.3 | 223.80 | 76.8 | 136.91 | 125.5 | 0.000187 | 2.41e-06 |
| 4096 | ccompile | 4907.62 | 28.0 | 5022.31 | 27.4 | 1195.19 | 115.0 | 0.000343 | 2.87e-06 |
| 4096 | ccompile --cpu x86-64-v3 | 1794.05 | 76.6 | 1707.30 | 80.5 | 1195.19 | 115.0 | 0.000343 | 2.87e-06 |

### The C path with zig cc 0.16 (clang), and the native path (`fid emit`)

| N | build | raw ms | raw GFLOP/s | Vec ms | Vec GFLOP/s | NumPy 1 thread ms | NumPy GFLOP/s | max abs diff | diff / max abs C |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 256 | ccompile | 3.37 | 10.0 | 3.52 | 9.5 | 0.29 | 117.3 | 5.72e-06 | 2.68e-07 |
| 256 | ccompile --cpu x86-64-v3 | 3.90 | 8.6 | 3.94 | 8.5 | 0.29 | 117.3 | 5.72e-06 | 2.68e-07 |
| 512 | ccompile | 28.60 | 9.4 | 30.28 | 8.9 | 2.63 | 102.0 | 3.24e-05 | 9.87e-07 |
| 512 | ccompile --cpu x86-64-v3 | 32.80 | 8.2 | 35.26 | 7.6 | 2.63 | 102.0 | 3.24e-05 | 9.87e-07 |
| 1024 | ccompile | 256.88 | 8.4 | 251.88 | 8.5 | 19.68 | 109.1 | 7.63e-05 | 1.4e-06 |
| 1024 | ccompile --cpu x86-64-v3 | 309.29 | 6.9 | 262.22 | 8.2 | 19.68 | 109.1 | 7.63e-05 | 1.4e-06 |
| 2048 | ccompile | 2262.13 | 7.6 | 2106.75 | 8.2 | 149.90 | 114.6 | 0.000187 | 2.41e-06 |
| 2048 | ccompile --cpu x86-64-v3 | 2274.34 | 7.6 | 2042.52 | 8.4 | 149.90 | 114.6 | 0.000187 | 2.41e-06 |
| 4096 | ccompile | 23262.08 | 5.9 | 22233.46 | 6.2 | 1066.50 | 128.9 | 0.000343 | 2.87e-06 |
| 4096 | ccompile --cpu x86-64-v3 | 23575.78 | 5.8 | 23174.90 | 5.9 | 1066.50 | 128.9 | 0.000343 | 2.87e-06 |
| 256 | emit | 22.01 | 1.5 | 25.00 | 1.3 | 0.29 | 117.3 | 5.72e-06 | 2.68e-07 |
| 512 | emit | 190.82 | 1.4 | 192.42 | 1.4 | 2.63 | 102.0 | 3.24e-05 | 9.87e-07 |
| 1024 | emit | 1686.65 | 1.3 | 1749.89 | 1.2 | 19.68 | 109.1 | 7.63e-05 | 1.4e-06 |
| 2048 | emit | 16531.84 | 1.0 | 16677.34 | 1.0 | 149.90 | 114.6 | 0.000187 | 2.41e-06 |
| 4096 | emit | 138862.40 | 1.0 | 140107.40 | 1.0 | 1066.50 | 128.9 | 0.000343 | 2.87e-06 |

(The native build is timed once at N = 2048 and 4096.)

### What the numbers say

- **Within 2 times OpenBLAS only on the C path with gcc and
  `--cpu x86-64-v3`**: 1.4 to 1.8 times OpenBLAS's time from N = 256 to
  4096. gcc turns the 8 sums of a row of the 8 x 8 micro-kernel into one
  256-bit multiply and one add, with the scalar rounding (no fused
  multiply-add: the bits are those of the plain loop).
- The C path with gcc and no `--cpu`: SSE2, 4 lanes, 3.3 to 4.1 times
  OpenBLAS's time.
- The C path with zig cc (clang): about 6 to 10 GFLOP/s, 12 to 22 times
  OpenBLAS's time, with or without `--cpu x86-64-v3`. clang does not
  vectorize the kernel: the generated C computes every address as an
  integer and casts it to a pointer, so clang cannot see that 8 loads or
  stores are next to each other, and it keeps 64 scalar sums (more than
  the 16 registers). This is in `compiler/codegen_c.fd`, not in the kernel.
- The native path: 1.0 to 1.5 GFLOP/s, about 100 times OpenBLAS's time.
  The native backends keep an f32 local in a general register and move it
  to an SSE register and back for each operation; there is no f32 vector
  lane (AI16, AI19). The kernel cannot change that.
- Before this work (`docs/archive/perf/blas-2026-12-02.md`): 3.05 GFLOP/s
  at N = 256 and 3.27 at N = 512 on the C path.
- "Within 1e-5 of NumPy" holds as an absolute difference at N = 256 only.
  Elements of the product grow like sqrt(N) (up to about 100 at N = 4096)
  and float32 keeps 7 digits of them: NumPy's own float32 product is
  3.4e-5 from the float64 product at N = 1024. Relative to the largest
  element the difference is at most 2.9e-6 at every N.

## Threads (AI18): N = 2048 on the work pool

`blas_fides_sgemm_raw_par` ("raw") and `blas_fides_sgemm_par` ("Vec") on
the pool of `stdlib/parallel.fd`, `FIDES_THREADS` threads; the speed-up is
against the single-thread entry of the same build ("one, no pool").

### gcc 15.2

| N | build | threads | raw ms | raw speed-up | Vec ms | Vec speed-up |
|---:|---|---:|---:|---:|---:|---:|
| 2048 | ccompile | one, no pool | 535.43 | 1.00 | 494.00 | 1.00 |
| 2048 | ccompile | 1 | 600.57 | 0.89 | 592.97 | 0.83 |
| 2048 | ccompile | 2 | 322.28 | 1.66 | 343.07 | 1.44 |
| 2048 | ccompile | 4 | 170.14 | 3.15 | 189.12 | 2.61 |
| 2048 | ccompile | 8 | 119.11 | 4.50 | 153.74 | 3.21 |
| 2048 | ccompile | 16 | 101.02 | 5.30 | 114.60 | 4.31 |
| 2048 | ccompile --cpu x86-64-v3 | one, no pool | 236.04 | 1.00 | 233.09 | 1.00 |
| 2048 | ccompile --cpu x86-64-v3 | 1 | 226.23 | 1.04 | 235.23 | 0.99 |
| 2048 | ccompile --cpu x86-64-v3 | 2 | 125.97 | 1.87 | 142.20 | 1.64 |
| 2048 | ccompile --cpu x86-64-v3 | 4 | 67.46 | 3.50 | 120.48 | 1.93 |
| 2048 | ccompile --cpu x86-64-v3 | 8 | 62.22 | 3.79 | 84.05 | 2.77 |
| 2048 | ccompile --cpu x86-64-v3 | 16 | 47.16 | 5.01 | 69.62 | 3.35 |
| 2048 | NumPy (OpenBLAS) | 1 | 138.41 | 1.01 | | |
| 2048 | NumPy (OpenBLAS) | 2 | 74.93 | 1.87 | | |
| 2048 | NumPy (OpenBLAS) | 4 | 43.35 | 3.24 | | |
| 2048 | NumPy (OpenBLAS) | 8 | 35.71 | 3.93 | | |
| 2048 | NumPy (OpenBLAS) | 16 | 37.37 | 3.76 | | |

### zig cc 0.16

| N | build | threads | raw ms | raw speed-up | Vec ms | Vec speed-up |
|---:|---|---:|---:|---:|---:|---:|
| 2048 | ccompile | one, no pool | 1629.65 | 1.00 | 1673.47 | 1.00 |
| 2048 | ccompile | 1 | 1686.82 | 0.97 | 1666.26 | 1.00 |
| 2048 | ccompile | 2 | 862.72 | 1.89 | 891.12 | 1.88 |
| 2048 | ccompile | 4 | 489.14 | 3.33 | 507.51 | 3.30 |
| 2048 | ccompile | 8 | 363.07 | 4.49 | 382.39 | 4.38 |
| 2048 | ccompile | 16 | 312.77 | 5.21 | 335.43 | 4.99 |
| 2048 | ccompile --cpu x86-64-v3 | one, no pool | 1845.05 | 1.00 | 1868.43 | 1.00 |
| 2048 | ccompile --cpu x86-64-v3 | 1 | 1878.77 | 0.98 | 1987.83 | 0.94 |
| 2048 | ccompile --cpu x86-64-v3 | 2 | 982.37 | 1.88 | 1007.97 | 1.85 |
| 2048 | ccompile --cpu x86-64-v3 | 4 | 570.11 | 3.24 | 591.31 | 3.16 |
| 2048 | ccompile --cpu x86-64-v3 | 8 | 401.29 | 4.60 | 443.61 | 4.21 |
| 2048 | ccompile --cpu x86-64-v3 | 16 | 348.05 | 5.30 | 359.76 | 5.19 |
| 2048 | NumPy (OpenBLAS) | 1 | 134.49 | 0.98 | | |
| 2048 | NumPy (OpenBLAS) | 2 | 71.84 | 1.83 | | |
| 2048 | NumPy (OpenBLAS) | 4 | 45.29 | 2.90 | | |
| 2048 | NumPy (OpenBLAS) | 8 | 37.66 | 3.49 | | |
| 2048 | NumPy (OpenBLAS) | 16 | 34.95 | 3.76 | | |

- The machine has 8 cores (16 hardware threads). 70% of 8 cores is a
  speed-up of 5.6. Measured with 16 threads, on a loaded machine: 5.0 to
  5.3 on raw arrays (63% to 66% of 8 cores), 3.4 to 5.2 through
  `Vec<f32>`. OpenBLAS in the same conditions: 3.8 to 3.9.
- The Vec entry scales less because its copies (two operands in, the result
  out, about 4 million `Vec` elements each at N = 2048) are made by the
  calling thread: a `Vec` cannot be read from a task of the pool.
- The result has the same bits for every thread count
  (`tests/ml/test_blas_blocked.fd`, `tests/bootstrap/test_par_pool.fd`).

## To reproduce

```bash
CC=gcc FID=release/fid.exe bash tests/tooling/blas-bench.sh            # every size, about 10 minutes
CC="zig cc" NO_EMIT=1 FID=release/fid.exe bash tests/tooling/blas-bench.sh 256 1024
```

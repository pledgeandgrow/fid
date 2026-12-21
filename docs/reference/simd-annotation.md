# `@simd`

`@simd` on a function asks for its loops to be vectorized. It never changes
what the function computes: every path prints the same output, and an
overflow panics where it would without the annotation.

| Path | What `@simd` does |
|------|-------------------|
| `fid run` (interpreter) | nothing: the loops run as written |
| C (`ccompile`, `dump-c`) | `p_simd_add/sub/mul/div/dot/sum/scale` emit `__builtin_ia32_addpd/subpd/mulpd/divpd` under `#if defined(__SSE2__) && defined(__x86_64__)`, two f64 lanes per instruction, with a scalar `#else` fallback; `P_SIMD_FN` attribute also set under GCC (codegen_c.fd) |
| machine layer (`fid emit` for Linux x86-64, AArch64, RISC-V with V, `--nat` Windows, macOS) | the loop vectorizer ([optimization.md](optimization.md#8-loop-vectorization)) takes more loops and unrolls them, below |
| WASM | the loops the machine layer would take get a SIMD128 loop (two i64 or f64 lanes) in front (wasm.fd, "Vector loops") |
| pe_ir (the default Windows `emit`) | nothing: pe_ir does not vectorize |

## The machine layer

compiler/nat_ir.fd, section "OP22: automatic loop vectorization":
`NgVz.simd` (set in `ng_vz_try` from `IrFunction.is_simd`),
`ng_vz_simd_kind`, `ng_vz_scan`, `ng_vz_guard`, `ng_vz_body`.

Outside `@simd` the vectorizer leaves a loop with a checked i64 `+` or `-`
alone: lanes would wrap where the scalar loop panics. In a `@simd` function
it also takes

- a checked i64 `+` or `-` whose operands are element reads `v.get(i)` /
  `v[i]` or invariants (`c[i] = a[i] + b[i]`, `v[i] = v[i] - k`);
- a checked `s = s + v.get(i)` reduction into an i64 local,

and proves before the vector loop, at run time, that none can overflow
(`ng_vz_guard`): each invariant operand is in [-2^31, 2^31); for the
reduction, `s` starts in [-2^61, 2^61) and fewer than 2^30 iterations are
left; a vector pre-scan of each Vec that feeds one of them finds every
element in [-2^31, 2^31). Then every sum or difference of two operands stays
within 2^32 and any sum of the reduction's elements within 2^62, so the
wrapping vector operations give exactly what the checked ones would. When a
check fails the vector loop is skipped and the loop runs as written,
panicking on the same element with the same elements written before it
(tests/nattools/simd_ovf_*.fd). The pre-scan reads what the loop reads: the
loop reads each element at index `i` only, before it writes it.

The vector loop of a `@simd` function is unrolled twice (two vectors a
trip, then one, then the scalar tail).

Not taken, also under `@simd`: an `f64` sum (lanes change the rounding, and
the C path does not reassociate either), an i64 `*` (no 64-bit vector
multiply before AVX-512), a checked `+` of computed lanes
(`s = s + (a[i] ^ b[i])`), loops with `if`, `Vec_push`, or the counter in
the arithmetic. So the four loops of tests/bootstrap/test_simd_annotation.fd
stay scalar natively; test_simd_native.fd has the ones that are taken.

## Switches and dump

- `FID_NAT_OFF=vzsimd`: `@simd` changes nothing on the machine layer.
- `FID_NAT_OFF=vzunroll`: the relaxations stay, the unrolling goes.
- `FID_NAT_OFF=vectorize`: no loop is vectorized.
- `fid emit --stats` (or `FID_NAT_ON=vzdump`): the `[vectorize]` line of a
  `@simd` loop ends with what `@simd` added:

  ```
  [vectorize] sum_i: bb1 vectorized: 16-byte vectors (2 lanes), 1 reads, 0 writes, 0 splats, reduction +, @simd: 1 checked (pre-scan of 1 Vecs, 0 invariants), unrolled x2
  [vectorize] sum_plain: bb1 not vectorized: a reduction other than ^ | & or a wrapping +
  ```

## Tests

- tests/bootstrap/test_simd_annotation.fd: four `@simd` functions, the same
  output on every path.
- tests/bootstrap/test_simd_native.fd: the loops `@simd` lets in, the same
  loop without `@simd`, an `f64` sum; lengths 0..9, 33 and 1001; elements
  and an invariant past 2^31 (the pre-scan skips the vector loop).
- tests/nattools/simd_native_check.sh `<fid> [runs]`: run and ccompile of
  both; FID_VERIFY=1 builds for SSE2, AVX2, NEON, RVV and `--nat`; the
  `[vectorize]` lines; 4 `vld` in sum_i's MIR (2 with `vzunroll` off); the
  images' output with `vzsimd` and `vzunroll` off; the overflow programs;
  the speed of tests/nattools/simd_bench.fd. Its timings are not recorded in
  [benchmarks.md](../benchmarks.md) yet.

## Not done

AVX2 for a loop with a reduction (lane extraction reads lanes 0 and 1 only),
`f64` reductions under a flag that allows reassociation, an i64 `*`, checked
operations on computed lanes, a runtime-dispatched AVX2 path without
`--cpu`; pe_ir and the interpreter ignore `@simd`.

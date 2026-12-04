[All modules](index.md)

# blas -- Fides Documentation

`use blas;`

BLAS through FFI (aiml-roadmap AI14)

gemm, gemv, axpy, dot and syrk in f32 and f64 over row-major Vec<f32> /
Vec<f64>, run by the CBLAS of a BLAS library when one is found at run
time, else by kernels written in Fides. The library is looked for when
the first function is called, through the OS loader (stdlib/dynlib.fd:
LoadLibraryA / dlopen), so the same program runs on a machine without it
and says which path it took (blas_backend):

```
FIDES_BLAS=<file>   that library first (a path or a name the loader
                    searches for)
FIDES_BLAS=none     no library: the Fides kernels
otherwise           OpenBLAS (libopenblas.dll, openblas.dll,
                    libopenblas.so.0, libopenblas.so,
                    libopenblas.dylib), then BLIS (libblis.dll,
                    libblis.so.4, libblis.so), MKL's runtime
                    (mkl_rt.2.dll, mkl_rt.dll, libmkl_rt.so.2,
                    libmkl_rt.so) and Accelerate
                    (/System/Library/Frameworks/Accelerate.framework/
                    Accelerate)

```
The symbols bound are the CBLAS ones (cblas_sgemm, cblas_dgemm, ...),
with the prototypes of `fid parse-header` on OpenBLAS's cblas.h (32-bit
ints, the LP64 interface; stdlib/blas_cblas.fd has the whole binding as
`extern "C" link "openblas"`, for a program linked with the library at
build time). Matrices are row-major, no transposition: A is m x k, B is
k x n, C is m x n. Each call copies its operands into C arrays and the
result back (the Vec element layout is not the C one).

Backends: `fid ccompile` and `fid emit` on Windows load the library
through the OS. `fid run` can load a library but not call a C function
through a pointer, so it always takes the Fides kernels (as does a static
Linux `fid emit` executable, which has no loader).

```
use blas;
val c: Vec<f32> = blas_sgemm(2, 2, 2, 1.0 as f32, a, b, 0.0 as f32, c0);
println(blas_backend());   // "openblas (libopenblas.dll)" or "fides (...)"

```
The Fides kernels are plain loops (i, p, j order for gemm, one f32 or f64
rounding per multiply and per add, sums in order of p). They are what
runs when no library is found, until the blocked kernel of AI15 exists.

## Contents

- [CBLAS_ROW_MAJOR](#CBLAS_ROW_MAJOR) (const)
- [CBLAS_NO_TRANS](#CBLAS_NO_TRANS) (const)
- [CBLAS_TRANS](#CBLAS_TRANS) (const)
- [CBLAS_UPPER](#CBLAS_UPPER) (const)
- [CBLAS_LOWER](#CBLAS_LOWER) (const)
- [blas_candidates](#blas_candidates) (function)
- [blas_available](#blas_available) (function)
- [blas_backend](#blas_backend) (function)
- [blas_sgemm](#blas_sgemm) (function)
- [blas_fides_sgemm](#blas_fides_sgemm) (function)
- [blas_dgemm](#blas_dgemm) (function)
- [blas_fides_sgemm_packed_range](#blas_fides_sgemm_packed_range) (function)
- [blas_fides_dgemm](#blas_fides_dgemm) (function)
- [blas_sgemv](#blas_sgemv) (function)
- [blas_dgemv](#blas_dgemv) (function)
- [blas_saxpy](#blas_saxpy) (function)
- [blas_daxpy](#blas_daxpy) (function)
- [blas_sdot](#blas_sdot) (function)
- [blas_ddot](#blas_ddot) (function)
- [blas_ssyrk](#blas_ssyrk) (function)
- [blas_dsyrk](#blas_dsyrk) (function)

## CBLAS_ROW_MAJOR

```fides
pub const CBLAS_ROW_MAJOR: i64 = 101;
```

*Defined at line 47*

---

## CBLAS_NO_TRANS

```fides
pub const CBLAS_NO_TRANS: i64 = 111;
```

*Defined at line 48*

---

## CBLAS_TRANS

```fides
pub const CBLAS_TRANS: i64 = 112;
```

*Defined at line 49*

---

## CBLAS_UPPER

```fides
pub const CBLAS_UPPER: i64 = 121;
```

*Defined at line 50*

---

## CBLAS_LOWER

```fides
pub const CBLAS_LOWER: i64 = 122;
```

*Defined at line 51*

---

## blas_candidates

The library names tried, in order (FIDES_BLAS first when set).

```fides
pub fn blas_candidates() -> Vec<str> {
```

**Returns:** `Vec<str>`

*Defined at line 71*

---

## blas_available

Whether a BLAS library runs the calls (false: the Fides kernels).

```fides
pub fn blas_available() -> bool {
```

**Returns:** `bool`

*Defined at line 167*

---

## blas_backend

The path the calls take: "openblas (<library>)" (or the library's name
for another one) when a library was loaded, else "fides (<why>)".

```fides
pub fn blas_backend() -> str {
```

**Returns:** `str`

*Defined at line 174*

---

## blas_sgemm

alpha * A * B + beta * C, row-major, A m x k, B k x n, C m x n (f32).

```fides
pub fn blas_sgemm(m: i64, n: i64, k: i64, alpha: f32, a: Vec<f32>, b: Vec<f32>, beta: f32, c: Vec<f32>) -> Vec<f32> {
```

**Parameters:**

- `m`: `i64`
- `n`: `i64`
- `k`: `i64`
- `alpha`: `f32`
- `a`: `Vec<f32>`
- `b`: `Vec<f32>`
- `beta`: `f32`
- `c`: `Vec<f32>`

**Returns:** `Vec<f32>`

*Defined at line 269*

---

## blas_fides_sgemm

The Fides kernel of blas_sgemm (what runs without a library).

```fides
pub fn blas_fides_sgemm(m: i64, n: i64, k: i64, alpha: f32, a: Vec<f32>, b: Vec<f32>, beta: f32, c: Vec<f32>) -> Vec<f32> {
```

**Parameters:**

- `m`: `i64`
- `n`: `i64`
- `k`: `i64`
- `alpha`: `f32`
- `a`: `Vec<f32>`
- `b`: `Vec<f32>`
- `beta`: `f32`
- `c`: `Vec<f32>`

**Returns:** `Vec<f32>`

*Defined at line 290*

---

## blas_dgemm

alpha * A * B + beta * C, row-major, A m x k, B k x n, C m x n (f64).

```fides
pub fn blas_dgemm(m: i64, n: i64, k: i64, alpha: f64, a: Vec<f64>, b: Vec<f64>, beta: f64, c: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `m`: `i64`
- `n`: `i64`
- `k`: `i64`
- `alpha`: `f64`
- `a`: `Vec<f64>`
- `b`: `Vec<f64>`
- `beta`: `f64`
- `c`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 327*

---

## blas_fides_sgemm_packed_range

AI63: blas_sgemm_packed_range in Fides alone (no library looked up, no
FFI call): pure, so a `!Pure` caller (stdlib/llm.fd llm_forward_pure)
can use it. The same results as the fallback of blas_sgemm_packed_range.

```fides
pub fn blas_fides_sgemm_packed_range(m: i64, n: i64, k: i64, alpha: f32, a: &Vec<f32>, b: &Vec<i64>, b_offset: i64, beta: f32, c: &Vec<f32>) -> Vec<f32> {
```

**Parameters:**

- `m`: `i64`
- `n`: `i64`
- `k`: `i64`
- `alpha`: `f32`
- `a`: `&Vec<f32>`
- `b`: `&Vec<i64>`: B's f32 values as bit patterns, two to a word
- `b_offset`: `i64`: where B starts in `b`, in f32 values
- `beta`: `f32`
- `c`: `&Vec<f32>`

**Returns:** `Vec<f32>`

*Defined at line 374*

---

## blas_fides_dgemm

The Fides kernel of blas_dgemm.

```fides
pub fn blas_fides_dgemm(m: i64, n: i64, k: i64, alpha: f64, a: Vec<f64>, b: Vec<f64>, beta: f64, c: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `m`: `i64`
- `n`: `i64`
- `k`: `i64`
- `alpha`: `f64`
- `a`: `Vec<f64>`
- `b`: `Vec<f64>`
- `beta`: `f64`
- `c`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 348*

---

## blas_sgemv

alpha * A * x + beta * y, A m x n row-major, x of n, y of m (f32).

```fides
pub fn blas_sgemv(m: i64, n: i64, alpha: f32, a: Vec<f32>, x: Vec<f32>, beta: f32, y: Vec<f32>) -> Vec<f32> {
```

**Parameters:**

- `m`: `i64`
- `n`: `i64`
- `alpha`: `f32`
- `a`: `Vec<f32>`
- `x`: `Vec<f32>`
- `beta`: `f32`
- `y`: `Vec<f32>`

**Returns:** `Vec<f32>`

*Defined at line 382*

---

## blas_dgemv

alpha * A * x + beta * y, A m x n row-major, x of n, y of m (f64).

```fides
pub fn blas_dgemv(m: i64, n: i64, alpha: f64, a: Vec<f64>, x: Vec<f64>, beta: f64, y: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `m`: `i64`
- `n`: `i64`
- `alpha`: `f64`
- `a`: `Vec<f64>`
- `x`: `Vec<f64>`
- `beta`: `f64`
- `y`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 419*

---

## blas_saxpy

alpha * x + y (f32), over x's length.

```fides
pub fn blas_saxpy(alpha: f32, x: Vec<f32>, y: Vec<f32>) -> Vec<f32> {
```

**Parameters:**

- `alpha`: `f32`
- `x`: `Vec<f32>`
- `y`: `Vec<f32>`

**Returns:** `Vec<f32>`

*Defined at line 458*

---

## blas_daxpy

alpha * x + y (f64), over x's length.

```fides
pub fn blas_daxpy(alpha: f64, x: Vec<f64>, y: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `alpha`: `f64`
- `x`: `Vec<f64>`
- `y`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 482*

---

## blas_sdot

x . y (f32), over x's length.

```fides
pub fn blas_sdot(x: Vec<f32>, y: Vec<f32>) -> f32 {
```

**Parameters:**

- `x`: `Vec<f32>`
- `y`: `Vec<f32>`

**Returns:** `f32`

*Defined at line 506*

---

## blas_ddot

x . y (f64), over x's length.

```fides
pub fn blas_ddot(x: Vec<f64>, y: Vec<f64>) -> f64 {
```

**Parameters:**

- `x`: `Vec<f64>`
- `y`: `Vec<f64>`

**Returns:** `f64`

*Defined at line 529*

---

## blas_ssyrk

alpha * A * A^T + beta * C on the upper triangle of C (n x n, row-major;
A n x k); the strict lower triangle of the result is C's (f32).

```fides
pub fn blas_ssyrk(n: i64, k: i64, alpha: f32, a: Vec<f32>, beta: f32, c: Vec<f32>) -> Vec<f32> {
```

**Parameters:**

- `n`: `i64`
- `k`: `i64`
- `alpha`: `f32`
- `a`: `Vec<f32>`
- `beta`: `f32`
- `c`: `Vec<f32>`

**Returns:** `Vec<f32>`

*Defined at line 555*

---

## blas_dsyrk

alpha * A * A^T + beta * C on the upper triangle of C (f64; as
blas_ssyrk).

```fides
pub fn blas_dsyrk(n: i64, k: i64, alpha: f64, a: Vec<f64>, beta: f64, c: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `n`: `i64`
- `k`: `i64`
- `alpha`: `f64`
- `a`: `Vec<f64>`
- `beta`: `f64`
- `c`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 598*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

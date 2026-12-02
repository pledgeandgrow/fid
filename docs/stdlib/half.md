[All modules](index.md)

# half -- Fides Documentation

`use half;` — half-precision floats, IEEE f16 (binary16) and bfloat16
(aiml-roadmap AI7). A half value is held as its 16-bit pattern in an `i64`
(0..65535): the language has no `f16`/`bf16` type yet (the compiler part of
AI7, not done).

## What it gives

- **Conversions**, rounded to nearest even: `f16_to_f32_bits`,
  `f16_from_f32_bits`, `f16_to_f64`, `f16_from_f64` (rounds once from f64),
  `f16_to_f32`, `f16_from_f32`, and the same for `bf16_`. Bit for bit
  NumPy's `float16` (`npy_halfbits_to_floatbits`, `npy_floatbits_to_halfbits`,
  `npy_doublebits_to_halfbits`) and `ml_dtypes.bfloat16`. The conversions
  are the integer-only ones of `safetensors.fd` (`st_f16_to_f32_bits`, ...),
  so a value read from or written to a safetensors file is the same value.
- **NaN**: f16 keeps the payload (all 65,536 patterns go to f32 and back
  unchanged). `bf16_from_f32_bits` gives the quiet NaN of the sign for every
  NaN, as ml_dtypes does, so 252 bf16 NaN patterns do not come back through
  it; `bf16_from_f32_bits_keep` keeps the payload's top bits and all 65,536
  come back.
- **Arithmetic by widening to f32**: `f16_add/sub/mul/div/sqrt`,
  `bf16_add/...`: the f32 operation on the widened operands, rounded to the
  half format (what NumPy and ml_dtypes compute). The f32 result is computed
  exactly in f64 and rounded once to f32 by integer code, so it is the same
  on every backend. `neg`, `abs`, `eq`, `lt`, `le`, `min`, `max` (NaN
  propagating, as `np.minimum`), `is_nan`, `is_inf`, `is_finite`.
- **Printing**: `f16_to_str` is `str(np.float16(x))` (the shortest digits
  that read back, positional for 1e-4 <= |x| < 1e3); `bf16_to_str` is
  `str(ml_dtypes.bfloat16(x))` (C's `%g`, six digits).
- **Storage**: `f16_round_vec`, `bf16_round_vec`, `f16_encode/decode`,
  `bf16_encode/decode`, `half_round_tensor` (a tensor as an f16 or bf16
  store holds it). Writing f16/bf16 tensors to a file: `st_put_f16`,
  `st_put_bf16` of safetensors.fd.

## Verified

`tests/ml/test_half_f16_all.fd`, `test_half_bf16_all.fd` (all 65,536
patterns of each type to f32 and back, hashed against NumPy / ml_dtypes),
`test_half_round.fd` (8,192 random f32 and 4,096 random f64 per format),
`test_half_arith.fd` (2,048 random pairs, five operations, two types),
`test_half_print.fd` (230 patterns); `tests/ml/half_print_all.sh` prints all
65,536 of each through `emit` (too slow for `fid run`). Oracles:
`tests/ml/oracle/gen_half.py` (numpy 2.4, ml_dtypes 0.7).

## Note

`p_f32_from_bits` / `p_f32_to_bits` do not give the bits on every backend
today (on `run` and `ccompile` they convert the value): the f32-typed
functions here go through the f64 value instead.

## Contents

- [f16_to_f32_bits](#f16_to_f32_bits) (function)
- [f16_from_f32_bits](#f16_from_f32_bits) (function)
- [f16_to_f64](#f16_to_f64) (function)
- [f16_from_f64](#f16_from_f64) (function)
- [f16_to_f32](#f16_to_f32) (function)
- [f16_from_f32](#f16_from_f32) (function)
- [bf16_to_f32_bits](#bf16_to_f32_bits) (function)
- [bf16_from_f32_bits](#bf16_from_f32_bits) (function)
- [bf16_from_f32_bits_keep](#bf16_from_f32_bits_keep) (function)
- [bf16_to_f64](#bf16_to_f64) (function)
- [bf16_from_f64](#bf16_from_f64) (function)
- [bf16_to_f32](#bf16_to_f32) (function)
- [bf16_from_f32](#bf16_from_f32) (function)
- [f16_is_nan](#f16_is_nan) (function)
- [f16_is_inf](#f16_is_inf) (function)
- [f16_is_finite](#f16_is_finite) (function)
- [bf16_is_nan](#bf16_is_nan) (function)
- [bf16_is_inf](#bf16_is_inf) (function)
- [bf16_is_finite](#bf16_is_finite) (function)
- [f16_add](#f16_add) (function)
- [f16_sub](#f16_sub) (function)
- [f16_mul](#f16_mul) (function)
- [f16_div](#f16_div) (function)
- [f16_sqrt](#f16_sqrt) (function)
- [f16_neg](#f16_neg) (function)
- [f16_abs](#f16_abs) (function)
- [bf16_add](#bf16_add) (function)
- [bf16_sub](#bf16_sub) (function)
- [bf16_mul](#bf16_mul) (function)
- [bf16_div](#bf16_div) (function)
- [bf16_sqrt](#bf16_sqrt) (function)
- [bf16_neg](#bf16_neg) (function)
- [bf16_abs](#bf16_abs) (function)
- [f16_eq](#f16_eq) (function)
- [f16_lt](#f16_lt) (function)
- [f16_le](#f16_le) (function)
- [f16_min](#f16_min) (function)
- [f16_max](#f16_max) (function)
- [bf16_eq](#bf16_eq) (function)
- [bf16_lt](#bf16_lt) (function)
- [bf16_le](#bf16_le) (function)
- [bf16_min](#bf16_min) (function)
- [bf16_max](#bf16_max) (function)
- [f16_round_vec](#f16_round_vec) (function)
- [bf16_round_vec](#bf16_round_vec) (function)
- [f16_encode](#f16_encode) (function)
- [f16_decode](#f16_decode) (function)
- [bf16_encode](#bf16_encode) (function)
- [bf16_decode](#bf16_decode) (function)
- [half_round_tensor](#half_round_tensor) (function)
- [f16_to_str](#f16_to_str) (function)
- [bf16_to_str](#bf16_to_str) (function)

## f16_to_f32_bits

f16 bits -> f32 bits, exact (the payload of a NaN kept).


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert_eq(f16_to_f32_bits(0x3C00), 0x3F800000);
assert_eq(f16_to_f32_bits(0x0001), 0x33800000);
assert_eq(f16_to_f32_bits(0x7E01), 0x7FC02000);
```

```fides
pub fn f16_to_f32_bits(h: i64) -> i64 {
```

**Parameters:**

- `h`: `i64`

**Returns:** `i64`

*Defined at line 54*

---

## f16_from_f32_bits

f32 bits -> f16 bits, rounded to nearest even; a NaN keeps the top 10
bits of its payload (one bit set when they are all zero), as NumPy's
npy_floatbits_to_halfbits.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert_eq(f16_from_f32_bits(0x3F800000), 0x3C00);
assert_eq(f16_from_f32_bits(0x477FF000), 0x7C00);
assert_eq(f16_from_f32_bits(0x33000000), 0x0000);
assert_eq(f16_from_f32_bits(0x33000001), 0x0001);
```

```fides
pub fn f16_from_f32_bits(f: i64) -> i64 {
```

**Parameters:**

- `f`: `i64`

**Returns:** `i64`

*Defined at line 67*

---

## f16_to_f64

The f16 as an f64 (exact; a NaN's payload kept, quieted).


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert(f16_to_f64(0x3C00) == 1.0);
assert(f16_to_f64(0xC000) == -2.0);
assert(f16_to_f64(0x7BFF) == 65504.0);
```

```fides
pub fn f16_to_f64(h: i64) -> f64 {
```

**Parameters:**

- `h`: `i64`

**Returns:** `f64`

*Defined at line 77*

---

## f16_from_f64

An f64 rounded once to f16, nearest even (NumPy's
npy_doublebits_to_halfbits, what np.float16(x) gives for a float).


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert_eq(f16_from_f64(0.1), 0x2E66);
assert_eq(f16_from_f64(65520.0), 0x7C00);
assert_eq(f16_from_f64(-0.0), 0x8000);
```

```fides
pub fn f16_from_f64(x: f64) -> i64 {
```

**Parameters:**

- `x`: `f64`

**Returns:** `i64`

*Defined at line 88*

---

## f16_to_f32

The f16 as an f32 (exact). (Through the f64 value: p_f32_from_bits
and p_f32_to_bits do not give the bits on every backend today.)

```fides
pub fn f16_to_f32(h: i64) -> f32 {
```

**Parameters:**

- `h`: `i64`

**Returns:** `f32`

*Defined at line 94*

---

## f16_from_f32

An f32 rounded to f16: the same as f16_from_f32_bits of its bits (the
widening to f64 is exact, so rounding from it is rounding once).

```fides
pub fn f16_from_f32(x: f32) -> i64 {
```

**Parameters:**

- `x`: `f32`

**Returns:** `i64`

*Defined at line 100*

---

## bf16_to_f32_bits

bf16 bits -> f32 bits, exact (the top half of the word).


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert_eq(bf16_to_f32_bits(0x3F80), 0x3F800000);
assert_eq(bf16_to_f32_bits(0xFF81), 0xFF810000);
```

```fides
pub fn bf16_to_f32_bits(h: i64) -> i64 {
```

**Parameters:**

- `h`: `i64`

**Returns:** `i64`

*Defined at line 111*

---

## bf16_from_f32_bits

f32 bits -> bf16 bits, rounded to nearest even; every NaN gives the
quiet NaN of its sign (0x7FC0 or 0xFFC0), as ml_dtypes.bfloat16.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert_eq(bf16_from_f32_bits(0x3F808000), 0x3F80);
assert_eq(bf16_from_f32_bits(0x3F818000), 0x3F82);
assert_eq(bf16_from_f32_bits(0x7F810000), 0x7FC0);
assert_eq(bf16_from_f32_bits(0x7F7FFFFF), 0x7F80);
```

```fides
pub fn bf16_from_f32_bits(f: i64) -> i64 {
```

**Parameters:**

- `f`: `i64`

**Returns:** `i64`

*Defined at line 123*

---

## bf16_from_f32_bits_keep

f32 bits -> bf16 bits as bf16_from_f32_bits, except that a NaN keeps
its sign and the top 7 bits of its payload (the quiet bit set when
those are all zero), so bf16 -> f32 -> bf16 gives back every pattern.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert_eq(bf16_from_f32_bits_keep(0x7F810000), 0x7F81);
assert_eq(bf16_from_f32_bits_keep(0xFF800001), 0xFFC0);
assert_eq(bf16_from_f32_bits_keep(0x3F818000), 0x3F82);
```

```fides
pub fn bf16_from_f32_bits_keep(f: i64) -> i64 {
```

**Parameters:**

- `f`: `i64`

**Returns:** `i64`

*Defined at line 150*

---

## bf16_to_f64

The bf16 as an f64 (exact; a NaN's payload kept, quieted).


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert(bf16_to_f64(0x3F80) == 1.0);
assert(bf16_to_f64(0x4049) == 3.140625);
```

```fides
pub fn bf16_to_f64(h: i64) -> f64 {
```

**Parameters:**

- `h`: `i64`

**Returns:** `f64`

*Defined at line 167*

---

## bf16_from_f64

An f64 rounded once to bf16, nearest even (ml_dtypes converts a
float64 to bfloat16 the same way). A NaN gives the quiet NaN of its
sign.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert_eq(bf16_from_f64(3.14159), 0x4049);
assert_eq(bf16_from_f64(1.0), 0x3F80);
```

```fides
pub fn bf16_from_f64(x: f64) -> i64 {
```

**Parameters:**

- `x`: `f64`

**Returns:** `i64`

*Defined at line 178*

---

## bf16_to_f32

The bf16 as an f32 (exact).

```fides
pub fn bf16_to_f32(h: i64) -> f32 {
```

**Parameters:**

- `h`: `i64`

**Returns:** `f32`

*Defined at line 183*

---

## bf16_from_f32

An f32 rounded to bf16 (as bf16_from_f32_bits of its bits).

```fides
pub fn bf16_from_f32(x: f32) -> i64 {
```

**Parameters:**

- `x`: `f32`

**Returns:** `i64`

*Defined at line 188*

---

## f16_is_nan

True for the 2,046 f16 NaN patterns.

```fides
pub fn f16_is_nan(h: i64) -> bool {
```

**Parameters:**

- `h`: `i64`

**Returns:** `bool`

*Defined at line 195*

---

## f16_is_inf

True for +inf (0x7C00) and -inf (0xFC00).

```fides
pub fn f16_is_inf(h: i64) -> bool {
```

**Parameters:**

- `h`: `i64`

**Returns:** `bool`

*Defined at line 200*

---

## f16_is_finite

```fides
pub fn f16_is_finite(h: i64) -> bool {
```

**Parameters:**

- `h`: `i64`

**Returns:** `bool`

*Defined at line 204*

---

## bf16_is_nan

True for the 254 bf16 NaN patterns.

```fides
pub fn bf16_is_nan(h: i64) -> bool {
```

**Parameters:**

- `h`: `i64`

**Returns:** `bool`

*Defined at line 209*

---

## bf16_is_inf

True for +inf (0x7F80) and -inf (0xFF80).

```fides
pub fn bf16_is_inf(h: i64) -> bool {
```

**Parameters:**

- `h`: `i64`

**Returns:** `bool`

*Defined at line 214*

---

## bf16_is_finite

```fides
pub fn bf16_is_finite(h: i64) -> bool {
```

**Parameters:**

- `h`: `i64`

**Returns:** `bool`

*Defined at line 218*

---

## f16_add

a + b: the f32 sum of the widened operands, rounded to f16 (NumPy's
float16 add).


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert_eq(f16_add(0x3C00, 0x3C00), 0x4000);
assert_eq(f16_add(0x2E66, 0x2E66), 0x3266);
assert_eq(f16_add(0x7BFF, 0x7BFF), 0x7C00);
```

```fides
pub fn f16_add(a: i64, b: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `i64`

*Defined at line 236*

---

## f16_sub

a - b (as f16_add).

```fides
pub fn f16_sub(a: i64, b: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `i64`

*Defined at line 241*

---

## f16_mul

a * b (as f16_add).

```fides
pub fn f16_mul(a: i64, b: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `i64`

*Defined at line 246*

---

## f16_div

a / b (as f16_add).

```fides
pub fn f16_div(a: i64, b: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `i64`

*Defined at line 251*

---

## f16_sqrt

sqrt(a) (as f16_add; NaN for a negative a).

```fides
pub fn f16_sqrt(a: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`

**Returns:** `i64`

*Defined at line 256*

---

## f16_neg

-a (the sign bit flipped, a NaN included).

```fides
pub fn f16_neg(a: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`

**Returns:** `i64`

*Defined at line 261*

---

## f16_abs

|a| (the sign bit cleared).

```fides
pub fn f16_abs(a: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`

**Returns:** `i64`

*Defined at line 266*

---

## bf16_add

a + b in bf16 (the f32 sum rounded to bf16, as ml_dtypes computes it).


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert_eq(bf16_add(0x3F80, 0x3F80), 0x4000);
assert_eq(bf16_add(0x3F80, 0x3B80), 0x3F80);
```

```fides
pub fn bf16_add(a: i64, b: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `i64`

*Defined at line 275*

---

## bf16_sub

```fides
pub fn bf16_sub(a: i64, b: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `i64`

*Defined at line 279*

---

## bf16_mul

```fides
pub fn bf16_mul(a: i64, b: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `i64`

*Defined at line 283*

---

## bf16_div

```fides
pub fn bf16_div(a: i64, b: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `i64`

*Defined at line 287*

---

## bf16_sqrt

```fides
pub fn bf16_sqrt(a: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`

**Returns:** `i64`

*Defined at line 291*

---

## bf16_neg

```fides
pub fn bf16_neg(a: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`

**Returns:** `i64`

*Defined at line 295*

---

## bf16_abs

```fides
pub fn bf16_abs(a: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`

**Returns:** `i64`

*Defined at line 299*

---

## f16_eq

```fides
pub fn f16_eq(a: i64, b: i64) -> bool {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `bool`

*Defined at line 305*

---

## f16_lt

```fides
pub fn f16_lt(a: i64, b: i64) -> bool {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `bool`

*Defined at line 309*

---

## f16_le

```fides
pub fn f16_le(a: i64, b: i64) -> bool {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `bool`

*Defined at line 313*

---

## f16_min

np.minimum: a NaN operand gives that NaN (the first when both are).

```fides
pub fn f16_min(a: i64, b: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `i64`

*Defined at line 318*

---

## f16_max

np.maximum: a NaN operand gives that NaN (the first when both are).

```fides
pub fn f16_max(a: i64, b: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `i64`

*Defined at line 329*

---

## bf16_eq

```fides
pub fn bf16_eq(a: i64, b: i64) -> bool {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `bool`

*Defined at line 336*

---

## bf16_lt

```fides
pub fn bf16_lt(a: i64, b: i64) -> bool {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `bool`

*Defined at line 340*

---

## bf16_le

```fides
pub fn bf16_le(a: i64, b: i64) -> bool {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `bool`

*Defined at line 344*

---

## bf16_min

```fides
pub fn bf16_min(a: i64, b: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `i64`

*Defined at line 348*

---

## bf16_max

```fides
pub fn bf16_max(a: i64, b: i64) -> i64 {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `i64`

*Defined at line 355*

---

## f16_round_vec

Each value rounded to f16 (once, from f64) and read back: what storing
the values in f16 gives.

```fides
pub fn f16_round_vec(v: &Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `v`: `&Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 366*

---

## bf16_round_vec

Each value rounded to bf16 (once, from f64) and read back.

```fides
pub fn bf16_round_vec(v: &Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `v`: `&Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 377*

---

## f16_encode

The f16 patterns of the values (each rounded once from f64).

```fides
pub fn f16_encode(v: &Vec<f64>) -> Vec<i64> {
```

**Parameters:**

- `v`: `&Vec<f64>`

**Returns:** `Vec<i64>`

*Defined at line 388*

---

## f16_decode

The values of f16 patterns.

```fides
pub fn f16_decode(h: &Vec<i64>) -> Vec<f64> {
```

**Parameters:**

- `h`: `&Vec<i64>`

**Returns:** `Vec<f64>`

*Defined at line 399*

---

## bf16_encode

The bf16 patterns of the values (each rounded once from f64).

```fides
pub fn bf16_encode(v: &Vec<f64>) -> Vec<i64> {
```

**Parameters:**

- `v`: `&Vec<f64>`

**Returns:** `Vec<i64>`

*Defined at line 410*

---

## bf16_decode

The values of bf16 patterns.

```fides
pub fn bf16_decode(h: &Vec<i64>) -> Vec<f64> {
```

**Parameters:**

- `h`: `&Vec<i64>`

**Returns:** `Vec<f64>`

*Defined at line 421*

---

## half_round_tensor

A copy of the tensor with each element rounded through f16 (`bf16`
false) or bf16 (`bf16` true): the tensor as a half-precision store
holds it.

```fides
pub fn half_round_tensor(t: Tensor, bf16: bool) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `bf16`: `bool`

**Returns:** `Tensor`

*Defined at line 450*

---

## f16_to_str

The f16 as NumPy prints it (str(np.float16(x))): the shortest digits
that read back as the same f16, positional for 1e-4 <= |x| < 1e3
("0.3333", "1.0", "-0.0"), else scientific ("1e+03", "6.55e+04",
"6e-08"); "nan", "inf", "-inf".


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert_eq(f16_to_str(0x3C00), "1.0");
assert_eq(f16_to_str(0x3555), "0.3333");
assert_eq(f16_to_str(0x7BFF), "6.55e+04");
assert_eq(f16_to_str(0x6400), "1e+03");
assert_eq(f16_to_str(0x0001), "6e-08");
assert_eq(f16_to_str(0x8000), "-0.0");
assert_eq(f16_to_str(0xFE00), "nan");
```

```fides
pub fn f16_to_str(h0: i64) -> str {
```

**Parameters:**

- `h0`: `i64`

**Returns:** `str`

*Defined at line 602*

---

## bf16_to_str

The bf16 as ml_dtypes prints it (str(bfloat16(x))): C's "%g", six
significant digits of the exact value rounded half to even, trailing
zeros dropped ("1", "0.333984", "3.14062", "9.99922e+09", "-0");
"nan", "inf", "-inf".


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert_eq(bf16_to_str(0x3F80), "1");
assert_eq(bf16_to_str(0x3EAB), "0.333984");
assert_eq(bf16_to_str(0x4049), "3.14062");
assert_eq(bf16_to_str(0x8000), "-0");
assert_eq(bf16_to_str(0x7F7F), "3.38953e+38");
```

```fides
pub fn bf16_to_str(h0: i64) -> str {
```

**Parameters:**

- `h0`: `i64`

**Returns:** `str`

*Defined at line 700*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

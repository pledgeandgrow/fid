[All modules](index.md)

# simd -- Fides Documentation

## Contents

- [add](#add) (function)
- [sub](#sub) (function)
- [mul](#mul) (function)
- [div](#div) (function)
- [dot](#dot) (function)
- [sum](#sum) (function)
- [scale](#scale) (function)
- [from_vec](#from_vec) (function)
- [to_str](#to_str) (function)
- [add_i64](#add_i64) (function)
- [sub_i64](#sub_i64) (function)
- [and_i64](#and_i64) (function)
- [or_i64](#or_i64) (function)
- [xor_i64](#xor_i64) (function)
- [simd_lanes_add_i64](#simd_lanes_add_i64) (function)
- [simd_lanes_sub_i64](#simd_lanes_sub_i64) (function)
- [simd_lanes_and_i64](#simd_lanes_and_i64) (function)
- [simd_lanes_or_i64](#simd_lanes_or_i64) (function)
- [simd_lanes_xor_i64](#simd_lanes_xor_i64) (function)
- [F32x4](#F32x4) (struct)
- [F32x8](#F32x8) (struct)
- [f32_min](#f32_min) (function)
- [f32_max](#f32_max) (function)
- [f32_bits](#f32_bits) (function)
- [f32_from_bits](#f32_from_bits) (function)
- [f32_fma](#f32_fma) (function)
- [f32x4_splat](#f32x4_splat) (function)
- [f32x4_new](#f32x4_new) (function)
- [f32x4_lane](#f32x4_lane) (function)
- [f32x4_load](#f32x4_load) (function)
- [f32x4_store](#f32x4_store) (function)
- [f32x4_add](#f32x4_add) (function)
- [f32x4_sub](#f32x4_sub) (function)
- [f32x4_mul](#f32x4_mul) (function)
- [f32x4_div](#f32x4_div) (function)
- [f32x4_min](#f32x4_min) (function)
- [f32x4_max](#f32x4_max) (function)
- [f32x4_fma](#f32x4_fma) (function)
- [f32x4_sum](#f32x4_sum) (function)
- [f32x8_splat](#f32x8_splat) (function)
- [f32x8_lane](#f32x8_lane) (function)
- [f32x8_load](#f32x8_load) (function)
- [f32x8_store](#f32x8_store) (function)
- [f32x8_add](#f32x8_add) (function)
- [f32x8_sub](#f32x8_sub) (function)
- [f32x8_mul](#f32x8_mul) (function)
- [f32x8_div](#f32x8_div) (function)
- [f32x8_min](#f32x8_min) (function)
- [f32x8_max](#f32x8_max) (function)
- [f32x8_fma](#f32x8_fma) (function)
- [f32_add](#f32_add) (function)
- [f32_sub](#f32_sub) (function)
- [f32_mul](#f32_mul) (function)
- [f32_div](#f32_div) (function)
- [f32_vmin](#f32_vmin) (function)
- [f32_vmax](#f32_vmax) (function)
- [f32_vfma](#f32_vfma) (function)
- [f32_scalar_loop](#f32_scalar_loop) (function)

## add

Elementwise addition of two SIMD vectors.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
var a: Vec<f64> = Vec::new();
a.push(1.0); a.push(2.0); a.push(3.0);
var b: Vec<f64> = Vec::new();
b.push(4.0); b.push(5.0); b.push(6.0);
assert(dot(a, b) == 32.0);
assert(sum(a) == 6.0);
var x: Vec<i64> = Vec::new();
x.push(12); x.push(10);
assert_eq(and_i64(x, x).get(0), 12);
assert_eq(add_i64(x, x).get(1), 20);
```


*Example (native only) -- run as a test by `scripts/doctest.py`:*

```fides
var a: Vec<f64> = Vec::new();
a.push(1.0); a.push(2.0); a.push(3.0);
var b: Vec<f64> = Vec::new();
b.push(4.0); b.push(5.0); b.push(6.0);
assert(add(a, b).get(2) == 9.0);
assert(mul(a, b).get(1) == 10.0);
assert(sum(scale(a, 2.0)) == 12.0);
```

```fides
pub fn add(a: Vec<f64>, b: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `a`: `Vec<f64>`
- `b`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 45*

---

## sub

Elementwise subtraction.

```fides
pub fn sub(a: Vec<f64>, b: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `a`: `Vec<f64>`
- `b`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 50*

---

## mul

Elementwise multiplication.

```fides
pub fn mul(a: Vec<f64>, b: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `a`: `Vec<f64>`
- `b`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 55*

---

## div

Elementwise division.

```fides
pub fn div(a: Vec<f64>, b: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `a`: `Vec<f64>`
- `b`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 60*

---

## dot

Dot product of two SIMD vectors -> scalar.

```fides
pub fn dot(a: Vec<f64>, b: Vec<f64>) -> f64 {
```

**Parameters:**

- `a`: `Vec<f64>`
- `b`: `Vec<f64>`

**Returns:** `f64`

*Defined at line 65*

---

## sum

Sum all elements of a SIMD vector -> scalar.

```fides
pub fn sum(a: Vec<f64>) -> f64 {
```

**Parameters:**

- `a`: `Vec<f64>`

**Returns:** `f64`

*Defined at line 70*

---

## scale

Scale a SIMD vector by a scalar.

```fides
pub fn scale(a: Vec<f64>, s: f64) -> Vec<f64> {
```

**Parameters:**

- `a`: `Vec<f64>`
- `s`: `f64`

**Returns:** `Vec<f64>`

*Defined at line 75*

---

## from_vec

Convert a Vec to a SIMD vector (identity — same representation).

```fides
pub fn from_vec(a: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `a`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 80*

---

## to_str

Convert SIMD vector to string.

```fides
pub fn to_str(a: Vec<f64>) -> str {
```

**Parameters:**

- `a`: `Vec<f64>`

**Returns:** `str`

*Defined at line 85*

---

## add_i64

Elementwise wrapping addition of two Vec<i64>.

```fides
pub fn add_i64(a: Vec<i64>, b: Vec<i64>) -> Vec<i64> {
```

**Parameters:**

- `a`: `Vec<i64>`
- `b`: `Vec<i64>`

**Returns:** `Vec<i64>`

*Defined at line 103*

---

## sub_i64

Elementwise wrapping subtraction of two Vec<i64>.

```fides
pub fn sub_i64(a: Vec<i64>, b: Vec<i64>) -> Vec<i64> {
```

**Parameters:**

- `a`: `Vec<i64>`
- `b`: `Vec<i64>`

**Returns:** `Vec<i64>`

*Defined at line 108*

---

## and_i64

Elementwise bitwise and of two Vec<i64>.

```fides
pub fn and_i64(a: Vec<i64>, b: Vec<i64>) -> Vec<i64> {
```

**Parameters:**

- `a`: `Vec<i64>`
- `b`: `Vec<i64>`

**Returns:** `Vec<i64>`

*Defined at line 113*

---

## or_i64

Elementwise bitwise or of two Vec<i64>.

```fides
pub fn or_i64(a: Vec<i64>, b: Vec<i64>) -> Vec<i64> {
```

**Parameters:**

- `a`: `Vec<i64>`
- `b`: `Vec<i64>`

**Returns:** `Vec<i64>`

*Defined at line 118*

---

## xor_i64

Elementwise bitwise exclusive or of two Vec<i64>.

```fides
pub fn xor_i64(a: Vec<i64>, b: Vec<i64>) -> Vec<i64> {
```

**Parameters:**

- `a`: `Vec<i64>`
- `b`: `Vec<i64>`

**Returns:** `Vec<i64>`

*Defined at line 123*

---

## simd_lanes_add_i64

```fides
pub fn simd_lanes_add_i64(a: Vec<i64>, b: Vec<i64>) -> Vec<i64> {
```

**Parameters:**

- `a`: `Vec<i64>`
- `b`: `Vec<i64>`

**Returns:** `Vec<i64>`

*Defined at line 130*

---

## simd_lanes_sub_i64

```fides
pub fn simd_lanes_sub_i64(a: Vec<i64>, b: Vec<i64>) -> Vec<i64> {
```

**Parameters:**

- `a`: `Vec<i64>`
- `b`: `Vec<i64>`

**Returns:** `Vec<i64>`

*Defined at line 143*

---

## simd_lanes_and_i64

The lanes of and_i64.

```fides
pub fn simd_lanes_and_i64(a: Vec<i64>, b: Vec<i64>) -> Vec<i64> {
```

**Parameters:**

- `a`: `Vec<i64>`
- `b`: `Vec<i64>`

**Returns:** `Vec<i64>`

*Defined at line 155*

---

## simd_lanes_or_i64

The lanes of or_i64.

```fides
pub fn simd_lanes_or_i64(a: Vec<i64>, b: Vec<i64>) -> Vec<i64> {
```

**Parameters:**

- `a`: `Vec<i64>`
- `b`: `Vec<i64>`

**Returns:** `Vec<i64>`

*Defined at line 167*

---

## simd_lanes_xor_i64

The lanes of xor_i64.

```fides
pub fn simd_lanes_xor_i64(a: Vec<i64>, b: Vec<i64>) -> Vec<i64> {
```

**Parameters:**

- `a`: `Vec<i64>`
- `b`: `Vec<i64>`

**Returns:** `Vec<i64>`

*Defined at line 179*

---

## F32x4

Four f32 lanes.

```fides
pub struct F32x4 {
```

**Fields:**

| Name | Type |
|------|------|
| `l0` | `f32` |
| `l1` | `f32` |
| `l2` | `f32` |
| `l3` | `f32` |

*Defined at line 220*

---

## F32x8

Eight f32 lanes: `lo` holds lanes 0..3, `hi` lanes 4..7.

```fides
pub struct F32x8 {
```

**Fields:**

| Name | Type |
|------|------|
| `lo` | `F32x4` |
| `hi` | `F32x4` |

*Defined at line 228*

---

## f32_min

IEEE 754-2019 minimum of two f32: a NaN operand gives that NaN, -0.0 is
below +0.0.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert((f32_min(1.0 as f32, 2.0 as f32) as f64) == 1.0);
```

```fides
pub fn f32_min(a: f32, b: f32) -> f32 {
```

**Parameters:**

- `a`: `f32`
- `b`: `f32`

**Returns:** `f32`

*Defined at line 238*

---

## f32_max

IEEE 754-2019 maximum of two f32: a NaN operand gives that NaN, +0.0 is
above -0.0.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert((f32_max(1.0 as f32, 2.0 as f32) as f64) == 2.0);
```

```fides
pub fn f32_max(a: f32, b: f32) -> f32 {
```

**Parameters:**

- `a`: `f32`
- `b`: `f32`

**Returns:** `f32`

*Defined at line 263*

---

## f32_bits

```fides
pub fn f32_bits(x: f32) -> i64 {
```

**Parameters:**

- `x`: `f32`

**Returns:** `i64`

*Defined at line 287*

---

## f32_from_bits

```fides
pub fn f32_from_bits(b: i64) -> f32 {
```

**Parameters:**

- `b`: `i64`

**Returns:** `f32`

*Defined at line 311*

---

## f32_fma

a * b + c rounded once to f32 (IEEE 754 fusedMultiplyAdd, round to
nearest, ties to even), the same bits on every backend (see above).


*Example -- run as a test by `scripts/doctest.py`:*

```fides
val e: f32 = f32_from_bits(0x39800000);
val one: f32 = 1.0 as f32;
assert(f32_bits(f32_fma(one + e, one - e, 0.0 - one)) == f32_bits(0.0 - e * e));
```

```fides
pub fn f32_fma(a: f32, b: f32, c: f32) -> f32 {
```

**Parameters:**

- `a`: `f32`
- `b`: `f32`
- `c`: `f32`

**Returns:** `f32`

*Defined at line 351*

---

## f32x4_splat

Four lanes of x.

```fides
pub fn f32x4_splat(x: f32) -> F32x4 {
```

**Parameters:**

- `x`: `f32`

**Returns:** `F32x4`

*Defined at line 398*

---

## f32x4_new

Lanes from four values.

```fides
pub fn f32x4_new(a: f32, b: f32, c: f32, d: f32) -> F32x4 {
```

**Parameters:**

- `a`: `f32`
- `b`: `f32`
- `c`: `f32`
- `d`: `f32`

**Returns:** `F32x4`

*Defined at line 403*

---

## f32x4_lane

Lane i (0..3); another i panics.

```fides
pub fn f32x4_lane(x: F32x4, i: i64) -> f32 {
```

**Parameters:**

- `x`: `F32x4`
- `i`: `i64`

**Returns:** `f32`

*Defined at line 408*

---

## f32x4_load

v[at..at+4] as lanes (out of bounds panics).

```fides
pub fn f32x4_load(v: Vec<f32>, at: i64) -> F32x4 {
```

**Parameters:**

- `v`: `Vec<f32>`
- `at`: `i64`

**Returns:** `F32x4`

*Defined at line 425*

---

## f32x4_store

Write the lanes to v[at..at+4] (out of bounds panics).

```fides
pub fn f32x4_store(v: &mut Vec<f32>, at: i64, x: F32x4) {
```

**Parameters:**

- `v`: `&mut Vec<f32>`
- `at`: `i64`
- `x`: `F32x4`

*Defined at line 430*

---

## f32x4_add

```fides
pub fn f32x4_add(a: F32x4, b: F32x4) -> F32x4 {
```

**Parameters:**

- `a`: `F32x4`
- `b`: `F32x4`

**Returns:** `F32x4`

*Defined at line 437*

---

## f32x4_sub

```fides
pub fn f32x4_sub(a: F32x4, b: F32x4) -> F32x4 {
```

**Parameters:**

- `a`: `F32x4`
- `b`: `F32x4`

**Returns:** `F32x4`

*Defined at line 441*

---

## f32x4_mul

```fides
pub fn f32x4_mul(a: F32x4, b: F32x4) -> F32x4 {
```

**Parameters:**

- `a`: `F32x4`
- `b`: `F32x4`

**Returns:** `F32x4`

*Defined at line 445*

---

## f32x4_div

```fides
pub fn f32x4_div(a: F32x4, b: F32x4) -> F32x4 {
```

**Parameters:**

- `a`: `F32x4`
- `b`: `F32x4`

**Returns:** `F32x4`

*Defined at line 449*

---

## f32x4_min

```fides
pub fn f32x4_min(a: F32x4, b: F32x4) -> F32x4 {
```

**Parameters:**

- `a`: `F32x4`
- `b`: `F32x4`

**Returns:** `F32x4`

*Defined at line 453*

---

## f32x4_max

```fides
pub fn f32x4_max(a: F32x4, b: F32x4) -> F32x4 {
```

**Parameters:**

- `a`: `F32x4`
- `b`: `F32x4`

**Returns:** `F32x4`

*Defined at line 457*

---

## f32x4_fma

a * b + c per lane, each rounded once (f32_fma).

```fides
pub fn f32x4_fma(a: F32x4, b: F32x4, c: F32x4) -> F32x4 {
```

**Parameters:**

- `a`: `F32x4`
- `b`: `F32x4`
- `c`: `F32x4`

**Returns:** `F32x4`

*Defined at line 462*

---

## f32x4_sum

The lanes added in order, lane 0 first (one f32 rounding per add).

```fides
pub fn f32x4_sum(a: F32x4) -> f32 {
```

**Parameters:**

- `a`: `F32x4`

**Returns:** `f32`

*Defined at line 467*

---

## f32x8_splat

Eight lanes of x.

```fides
pub fn f32x8_splat(x: f32) -> F32x8 {
```

**Parameters:**

- `x`: `f32`

**Returns:** `F32x8`

*Defined at line 472*

---

## f32x8_lane

Lane i (0..7); another i panics.

```fides
pub fn f32x8_lane(x: F32x8, i: i64) -> f32 {
```

**Parameters:**

- `x`: `F32x8`
- `i`: `i64`

**Returns:** `f32`

*Defined at line 477*

---

## f32x8_load

v[at..at+8] as lanes (out of bounds panics).

```fides
pub fn f32x8_load(v: Vec<f32>, at: i64) -> F32x8 {
```

**Parameters:**

- `v`: `Vec<f32>`
- `at`: `i64`

**Returns:** `F32x8`

*Defined at line 485*

---

## f32x8_store

Write the lanes to v[at..at+8] (out of bounds panics).

```fides
pub fn f32x8_store(v: &mut Vec<f32>, at: i64, x: F32x8) {
```

**Parameters:**

- `v`: `&mut Vec<f32>`
- `at`: `i64`
- `x`: `F32x8`

*Defined at line 490*

---

## f32x8_add

```fides
pub fn f32x8_add(a: F32x8, b: F32x8) -> F32x8 {
```

**Parameters:**

- `a`: `F32x8`
- `b`: `F32x8`

**Returns:** `F32x8`

*Defined at line 495*

---

## f32x8_sub

```fides
pub fn f32x8_sub(a: F32x8, b: F32x8) -> F32x8 {
```

**Parameters:**

- `a`: `F32x8`
- `b`: `F32x8`

**Returns:** `F32x8`

*Defined at line 499*

---

## f32x8_mul

```fides
pub fn f32x8_mul(a: F32x8, b: F32x8) -> F32x8 {
```

**Parameters:**

- `a`: `F32x8`
- `b`: `F32x8`

**Returns:** `F32x8`

*Defined at line 503*

---

## f32x8_div

```fides
pub fn f32x8_div(a: F32x8, b: F32x8) -> F32x8 {
```

**Parameters:**

- `a`: `F32x8`
- `b`: `F32x8`

**Returns:** `F32x8`

*Defined at line 507*

---

## f32x8_min

```fides
pub fn f32x8_min(a: F32x8, b: F32x8) -> F32x8 {
```

**Parameters:**

- `a`: `F32x8`
- `b`: `F32x8`

**Returns:** `F32x8`

*Defined at line 511*

---

## f32x8_max

```fides
pub fn f32x8_max(a: F32x8, b: F32x8) -> F32x8 {
```

**Parameters:**

- `a`: `F32x8`
- `b`: `F32x8`

**Returns:** `F32x8`

*Defined at line 515*

---

## f32x8_fma

a * b + c per lane, each rounded once (f32_fma).

```fides
pub fn f32x8_fma(a: F32x8, b: F32x8, c: F32x8) -> F32x8 {
```

**Parameters:**

- `a`: `F32x8`
- `b`: `F32x8`
- `c`: `F32x8`

**Returns:** `F32x8`

*Defined at line 520*

---

## f32_add

Elementwise over Vec<f32> through the lanes (b at least as long as a).

```fides
pub fn f32_add(a: Vec<f32>, b: Vec<f32>) -> Vec<f32> {
```

**Parameters:**

- `a`: `Vec<f32>`
- `b`: `Vec<f32>`

**Returns:** `Vec<f32>`

*Defined at line 614*

---

## f32_sub

```fides
pub fn f32_sub(a: Vec<f32>, b: Vec<f32>) -> Vec<f32> {
```

**Parameters:**

- `a`: `Vec<f32>`
- `b`: `Vec<f32>`

**Returns:** `Vec<f32>`

*Defined at line 618*

---

## f32_mul

```fides
pub fn f32_mul(a: Vec<f32>, b: Vec<f32>) -> Vec<f32> {
```

**Parameters:**

- `a`: `Vec<f32>`
- `b`: `Vec<f32>`

**Returns:** `Vec<f32>`

*Defined at line 622*

---

## f32_div

```fides
pub fn f32_div(a: Vec<f32>, b: Vec<f32>) -> Vec<f32> {
```

**Parameters:**

- `a`: `Vec<f32>`
- `b`: `Vec<f32>`

**Returns:** `Vec<f32>`

*Defined at line 626*

---

## f32_vmin

```fides
pub fn f32_vmin(a: Vec<f32>, b: Vec<f32>) -> Vec<f32> {
```

**Parameters:**

- `a`: `Vec<f32>`
- `b`: `Vec<f32>`

**Returns:** `Vec<f32>`

*Defined at line 630*

---

## f32_vmax

```fides
pub fn f32_vmax(a: Vec<f32>, b: Vec<f32>) -> Vec<f32> {
```

**Parameters:**

- `a`: `Vec<f32>`
- `b`: `Vec<f32>`

**Returns:** `Vec<f32>`

*Defined at line 634*

---

## f32_vfma

a[i] * b[i] + c[i], each rounded once, through the lanes.

```fides
pub fn f32_vfma(a: Vec<f32>, b: Vec<f32>, c: Vec<f32>) -> Vec<f32> {
```

**Parameters:**

- `a`: `Vec<f32>`
- `b`: `Vec<f32>`
- `c`: `Vec<f32>`

**Returns:** `Vec<f32>`

*Defined at line 639*

---

## f32_scalar_loop

The scalar loop the lane functions are checked against: `op` 0 add,
1 sub, 2 mul, 3 div, 4 min, 5 max, one element at a time.

```fides
pub fn f32_scalar_loop(op: i64, a: Vec<f32>, b: Vec<f32>) -> Vec<f32> {
```

**Parameters:**

- `op`: `i64`
- `a`: `Vec<f32>`
- `b`: `Vec<f32>`

**Returns:** `Vec<f32>`

*Defined at line 660*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

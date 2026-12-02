[All modules](index.md)

# nn_init -- Fides Documentation

## Contents

- [SeededStream](#SeededStream) (struct)
- [splitmix64_mix](#splitmix64_mix) (function)
- [stream_key](#stream_key) (function)
- [stream_new](#stream_new) (function)
- [stream_draw](#stream_draw) (function)
- [word_to_unit](#word_to_unit) (function)
- [word_to_unit_open0](#word_to_unit_open0) (function)
- [det_log](#det_log) (function)
- [det_cos2pi](#det_cos2pi) (function)
- [stream_uniform_at](#stream_uniform_at) (function)
- [stream_normal_at](#stream_normal_at) (function)
- [stream_next_uniform](#stream_next_uniform) (function)
- [stream_next_normal](#stream_next_normal) (function)
- [shape2](#shape2) (function)
- [shape4](#shape4) (function)
- [shape_numel](#shape_numel) (function)
- [fan_in](#fan_in) (function)
- [fan_out](#fan_out) (function)
- [calculate_gain](#calculate_gain) (function)
- [uniform_init](#uniform_init) (function)
- [normal_init](#normal_init) (function)
- [trunc_normal_init](#trunc_normal_init) (function)
- [xavier_uniform](#xavier_uniform) (function)
- [xavier_normal](#xavier_normal) (function)
- [kaiming_std](#kaiming_std) (function)
- [kaiming_uniform](#kaiming_uniform) (function)
- [kaiming_normal](#kaiming_normal) (function)
- [orthogonal](#orthogonal) (function)
- [constant_init](#constant_init) (function)
- [zeros_init](#zeros_init) (function)
- [ones_init](#ones_init) (function)
- [eye_init](#eye_init) (function)

## SeededStream

A counter-based stream of random numbers: element `counter` of the
stream `key` is next. Plain fields: save them to resume the stream.

```fides
pub struct SeededStream {
```

**Fields:**

| Name | Type |
|------|------|
| `key` | `i64` |
| `counter` | `i64` |

*Defined at line 41*

---

## splitmix64_mix

```fides
pub fn splitmix64_mix(z0: i64) -> i64 {
```

**Parameters:**

- `z0`: `i64`

**Returns:** `i64`

*Defined at line 52*

---

## stream_key

```fides
pub fn stream_key(seed: i64, param_id: i64) -> i64 {
```

**Parameters:**

- `seed`: `i64`
- `param_id`: `i64`

**Returns:** `i64`

*Defined at line 61*

---

## stream_new

The stream of parameter `param_id` under `seed`, at element 0.

```fides
pub fn stream_new(seed: i64, param_id: i64) -> SeededStream {
```

**Parameters:**

- `seed`: `i64`
- `param_id`: `i64`

**Returns:** `SeededStream`

*Defined at line 68*

---

## stream_draw

```fides
pub fn stream_draw(key: i64, i: i64, j: i64) -> i64 {
```

**Parameters:**

- `key`: `i64`
- `i`: `i64`
- `j`: `i64`

**Returns:** `i64`

*Defined at line 78*

---

## word_to_unit

A word as a uniform in [0, 1): its top 53 bits times 2^-53.

```fides
pub fn word_to_unit(w: i64) -> f64 {
```

**Parameters:**

- `w`: `i64`

**Returns:** `f64`

*Defined at line 89*

---

## word_to_unit_open0

A word as a uniform in (0, 1]: (top 53 bits + 1) times 2^-53.

```fides
pub fn word_to_unit_open0(w: i64) -> f64 {
```

**Parameters:**

- `w`: `i64`

**Returns:** `f64`

*Defined at line 94*

---

## det_log

ln(x) for a positive finite normal x, with + - * / only (about 1 ulp;
the same bits on every backend). Not for 0, negatives, subnormals,
infinities or NaN (callers here pass (0, 1]).

```fides
pub fn det_log(x: f64) -> f64 {
```

**Parameters:**

- `x`: `f64`

**Returns:** `f64`

*Defined at line 103*

---

## det_cos2pi

cos(2 pi u) for u in [0, 1), with + - * / only: the quadrant from 4u,
then Taylor series of sin and cos on [-pi/4, pi/4].

```fides
pub fn det_cos2pi(u: f64) -> f64 {
```

**Parameters:**

- `u`: `f64`

**Returns:** `f64`

*Defined at line 130*

---

## stream_uniform_at

Element `i` of a stream as a uniform in [0, 1).

```fides
pub fn stream_uniform_at(key: i64, i: i64) -> f64 {
```

**Parameters:**

- `key`: `i64`
- `i`: `i64`

**Returns:** `f64`

*Defined at line 166*

---

## stream_normal_at

Attempt `j` of element `i` as a standard normal (Box-Muller with
draws 2j and 2j + 1).

```fides
pub fn stream_normal_at(key: i64, i: i64, j: i64) -> f64 {
```

**Parameters:**

- `key`: `i64`
- `i`: `i64`
- `j`: `i64`

**Returns:** `f64`

*Defined at line 172*

---

## stream_next_uniform

The next uniform in [0, 1) of the stream.

```fides
pub fn stream_next_uniform(s: &mut SeededStream) -> f64 {
```

**Parameters:**

- `s`: `&mut SeededStream`

**Returns:** `f64`

*Defined at line 179*

---

## stream_next_normal

The next standard normal of the stream.

```fides
pub fn stream_next_normal(s: &mut SeededStream) -> f64 {
```

**Parameters:**

- `s`: `&mut SeededStream`

**Returns:** `f64`

*Defined at line 186*

---

## shape2

The shape [rows, cols].

```fides
pub fn shape2(rows: i64, cols: i64) -> Vec<i64> {
```

**Parameters:**

- `rows`: `i64`
- `cols`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 195*

---

## shape4

The shape [out, in, k1, k2] (a 2-d convolution's weight).

```fides
pub fn shape4(a: i64, b: i64, c: i64, d: i64) -> Vec<i64> {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`
- `c`: `i64`
- `d`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 203*

---

## shape_numel

The number of elements of a shape.

```fides
pub fn shape_numel(shape: &Vec<i64>) -> i64 {
```

**Parameters:**

- `shape`: `&Vec<i64>`

**Returns:** `i64`

*Defined at line 211*

---

## fan_in

fan_in: shape[1] times the receptive field (the product of shape[2..]),
as torch's _calculate_fan_in_and_fan_out. A shape of fewer than two
dimensions panics, as torch raises.

```fides
pub fn fan_in(shape: &Vec<i64>) -> i64 {
```

**Parameters:**

- `shape`: `&Vec<i64>`

**Returns:** `i64`

*Defined at line 234*

---

## fan_out

fan_out: shape[0] times the receptive field.

```fides
pub fn fan_out(shape: &Vec<i64>) -> i64 {
```

**Parameters:**

- `shape`: `&Vec<i64>`

**Returns:** `i64`

*Defined at line 242*

---

## calculate_gain

torch.nn.init.calculate_gain: "linear", "conv1d".."conv3d",
"conv_transpose1d".."3d", "sigmoid": 1; "tanh": 5/3; "relu": sqrt(2);
"leaky_relu": sqrt(2 / (1 + param^2)) (param the negative slope);
"selu": 3/4. Anything else panics.

```fides
pub fn calculate_gain(nonlinearity: str, param: f64) -> f64 {
```

**Parameters:**

- `nonlinearity`: `str`
- `param`: `f64`

**Returns:** `f64`

*Defined at line 253*

---

## uniform_init

n values uniform in [a, b): a + (b - a) u.

```fides
pub fn uniform_init(s: &mut SeededStream, n: i64, a: f64, b: f64) -> Vec<f64> {
```

**Parameters:**

- `s`: `&mut SeededStream`
- `n`: `i64`
- `a`: `f64`
- `b`: `f64`

**Returns:** `Vec<f64>`

*Defined at line 276*

---

## normal_init

n values normal(mean, std).

```fides
pub fn normal_init(s: &mut SeededStream, n: i64, mean: f64, std: f64) -> Vec<f64> {
```

**Parameters:**

- `s`: `&mut SeededStream`
- `n`: `i64`
- `mean`: `f64`
- `std`: `f64`

**Returns:** `Vec<f64>`

*Defined at line 289*

---

## trunc_normal_init

n values of normal(mean, std) truncated to [a, b] (a, b absolute, as
torch's trunc_normal_), by rejection: element i redraws (attempts 0,
1, ...) until its value falls in [a, b], so the distribution is the
exact truncated normal. An interval far in a tail is slow (each
attempt succeeds with probability P(a <= X <= b)).

```fides
pub fn trunc_normal_init(s: &mut SeededStream, n: i64, mean: f64, std: f64, a: f64, b: f64) -> Vec<f64> {
```

**Parameters:**

- `s`: `&mut SeededStream`
- `n`: `i64`
- `mean`: `f64`
- `std`: `f64`
- `a`: `f64`
- `b`: `f64`

**Returns:** `Vec<f64>`

*Defined at line 305*

---

## xavier_uniform

Xavier/Glorot uniform: U(-bound, bound), bound = gain sqrt(3) sqrt(2 /
(fan_in + fan_out)) (torch.nn.init.xavier_uniform_).

```fides
pub fn xavier_uniform(s: &mut SeededStream, shape: &Vec<i64>, gain: f64) -> Vec<f64> {
```

**Parameters:**

- `s`: `&mut SeededStream`
- `shape`: `&Vec<i64>`
- `gain`: `f64`

**Returns:** `Vec<f64>`

*Defined at line 324*

---

## xavier_normal

Xavier/Glorot normal: N(0, std^2), std = gain sqrt(2 / (fan_in +
fan_out)) (xavier_normal_).

```fides
pub fn xavier_normal(s: &mut SeededStream, shape: &Vec<i64>, gain: f64) -> Vec<f64> {
```

**Parameters:**

- `s`: `&mut SeededStream`
- `shape`: `&Vec<i64>`
- `gain`: `f64`

**Returns:** `Vec<f64>`

*Defined at line 332*

---

## kaiming_std

The standard deviation of Kaiming/He: gain / sqrt(fan), the fan in
(mode_fan_out false) or out, gain = calculate_gain(nonlinearity, a).

```fides
pub fn kaiming_std(shape: &Vec<i64>, a: f64, mode_fan_out: bool, nonlinearity: str) -> f64 {
```

**Parameters:**

- `shape`: `&Vec<i64>`
- `a`: `f64`
- `mode_fan_out`: `bool`
- `nonlinearity`: `str`

**Returns:** `f64`

*Defined at line 339*

---

## kaiming_uniform

Kaiming/He uniform: U(-bound, bound), bound = sqrt(3) * kaiming_std
(kaiming_uniform_; torch's defaults a = 0, fan in, "leaky_relu").

```fides
pub fn kaiming_uniform(s: &mut SeededStream, shape: &Vec<i64>, a: f64, mode_fan_out: bool, nonlinearity: str) -> Vec<f64> {
```

**Parameters:**

- `s`: `&mut SeededStream`
- `shape`: `&Vec<i64>`
- `a`: `f64`
- `mode_fan_out`: `bool`
- `nonlinearity`: `str`

**Returns:** `Vec<f64>`

*Defined at line 349*

---

## kaiming_normal

Kaiming/He normal: N(0, kaiming_std^2) (kaiming_normal_).

```fides
pub fn kaiming_normal(s: &mut SeededStream, shape: &Vec<i64>, a: f64, mode_fan_out: bool, nonlinearity: str) -> Vec<f64> {
```

**Parameters:**

- `s`: `&mut SeededStream`
- `shape`: `&Vec<i64>`
- `a`: `f64`
- `mode_fan_out`: `bool`
- `nonlinearity`: `str`

**Returns:** `Vec<f64>`

*Defined at line 355*

---

## orthogonal

Orthogonal (torch.nn.init.orthogonal_): the shape is seen as rows =
shape[0] by cols = the rest; a normal matrix (the taller orientation)
is orthonormalised (Gram-Schmidt run twice per column: the Q of its QR
with R's diagonal positive, which is the Q torch's QR times sign(diag
R)), transposed back when rows < cols, times gain. The rows (rows <=
cols) or the columns (rows >= cols) are orthonormal.

```fides
pub fn orthogonal(s: &mut SeededStream, shape: &Vec<i64>, gain: f64) -> Vec<f64> {
```

**Parameters:**

- `s`: `&mut SeededStream`
- `shape`: `&Vec<i64>`
- `gain`: `f64`

**Returns:** `Vec<f64>`

*Defined at line 365*

---

## constant_init

n copies of `value` (constant_).

```fides
pub fn constant_init(n: i64, value: f64) -> Vec<f64> {
```

**Parameters:**

- `n`: `i64`
- `value`: `f64`

**Returns:** `Vec<f64>`

*Defined at line 455*

---

## zeros_init

n zeros (zeros_).

```fides
pub fn zeros_init(n: i64) -> Vec<f64> {
```

**Parameters:**

- `n`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 460*

---

## ones_init

n ones (ones_).

```fides
pub fn ones_init(n: i64) -> Vec<f64> {
```

**Parameters:**

- `n`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 465*

---

## eye_init

The rows x cols identity, row-major (eye_: ones on the diagonal of a
non-square matrix too).

```fides
pub fn eye_init(rows: i64, cols: i64) -> Vec<f64> {
```

**Parameters:**

- `rows`: `i64`
- `cols`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 471*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

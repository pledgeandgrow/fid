[All modules](index.md)

# activations -- Fides Documentation

`use activations;` — PyTorch's activation functions, each with its analytic
gradient (aiml-roadmap AI81). Functions, not modules: the layers and modules
with state are AI78/AI79.

## Conventions

- **Data**: f64 values in a flat `Vec<f64>`, row-major (C) order. The
  elementwise functions take the Vec alone. Softmax, LogSoftmax and the
  gated linear units work along an axis and take the shape and the axis
  (negative counts from the end). PReLU takes the shape: its weights run
  along the channel axis, axis 1.
- **Gradients**: every `act_<f>` has `act_<f>_backward(x, ..., g)`, with the
  same input and the gradient `g` of the loss with respect to the output;
  it returns the gradient with respect to the input (the vector-Jacobian
  product `torch.autograd` computes). `act_prelu_backward_weight` gives the
  gradient of PReLU's weights.
- **Kinks** as PyTorch: ReLU's gradient is 0 at x = 0; LeakyReLU, PReLU and
  ELU take their negative branch at x = 0.
- **Stability**: the sigmoid, softplus and Mish never overflow (e^-|x| only);
  softmax and log-softmax subtract the line's maximum (log-sum-exp).
- **Scalar helpers**: e^x - 1, log(1 + x), tanh, erf and erfc are private
  to the module (series and a continued fraction, a few ulps), written
  before the shared module of special functions; `act_sigmoid1`,
  `act_softplus1`, `act_log1p1`, `act_tanh1` and `act_erf1` expose the
  scalars other modules need (losses.fd uses them).

## The functions

| Activation | Function | PyTorch |
|---|---|---|
| ReLU | `act_relu(x)` | `relu` |
| LeakyReLU | `act_leaky_relu(x, slope)` | `leaky_relu(negative_slope=)` |
| PReLU | `act_prelu(x, shape, w)` | `prelu` (1 weight or one per channel) |
| GELU, exact | `act_gelu(x)` | `gelu` |
| GELU, tanh form | `act_gelu_tanh(x)` | `gelu(approximate='tanh')` |
| SiLU | `act_silu(x)` | `silu` |
| Sigmoid | `act_sigmoid(x)` | `sigmoid` |
| Tanh | `act_tanh(x)` | `tanh` |
| Softplus | `act_softplus(x, beta, threshold)` | `softplus(beta=, threshold=)` |
| ELU | `act_elu(x, alpha)` | `elu(alpha=)` |
| Mish | `act_mish(x)` | `mish` |
| Softmax | `act_softmax(x, shape, axis)` | `softmax(dim=)` |
| LogSoftmax | `act_log_softmax(x, shape, axis)` | `log_softmax(dim=)` |
| GLU | `act_glu(x, shape, axis)` | `glu(dim=)`: a * sigmoid(b) |
| GEGLU | `act_geglu(x, shape, axis)` | a * gelu(b) (exact GELU) |
| SwiGLU | `act_swiglu(x, shape, axis)` | a * silu(b) |

The gated units split x along `axis` into halves a (first) and b (second);
their output has the shape `act_glu_shape(shape, axis)`. `act_gated(x,
shape, axis, kind)` with `GLU_SIGMOID`, `GLU_GELU` or `GLU_SILU` is the
general form.

## Accuracy

`tests/ml/test_activations_<f>.fd` checks each function, value and
gradient, against PyTorch and `torch.autograd` in float64 on 100 random
cases (the oracle `tests/ml/oracle/activations_<f>.json`, written by
`gen_activations.py`) within an absolute 1e-6. The elementwise and gated
cases mix normal values with exact zeros, values near 0, ±30, ±800 (where
e^x overflows) and ±1e4; softmax and log-softmax have values of ±1e4 in a
quarter of the cases and every axis of 1 to 3 dimensions. The largest
absolute error seen over the backends (Nov 28, the tests' `MAXERR` lines;
"values checked" counts every element of a value or gradient compared):

| Function | cases | values checked | largest abs error | backends |
|---|---|---|---|---|
| relu | 100 | 746 | 0.0e+00 | ccompile, emit, run |
| leaky_relu | 100 | 692 | 0.0e+00 | ccompile, emit, run |
| prelu | 100 | 987 | 9.1e-13 | ccompile, emit, run |
| gelu | 100 | 692 | 8.9e-16 | ccompile, emit, run |
| gelu_tanh | 100 | 656 | 2.1e-15 | ccompile, emit, run |
| silu | 100 | 782 | 8.9e-16 | ccompile, emit, run |
| sigmoid | 100 | 680 | 1.1e-16 | ccompile, emit, run |
| tanh | 100 | 782 | 3.3e-16 | ccompile, emit, run |
| softplus | 100 | 734 | 4.4e-16 | ccompile, emit, run |
| elu | 100 | 758 | 2.2e-16 | ccompile, emit, run |
| mish | 100 | 706 | 4.4e-16 | ccompile, emit, run |
| softmax | 100 | 958 | 2.1e-16 | ccompile, emit, run |
| log_softmax | 100 | 838 | 8.9e-16 | ccompile, emit, run |
| glu | 100 | 687 | 9.1e-13 | ccompile, emit, run |
| geglu | 100 | 756 | 3.6e-12 | ccompile, emit, run |
| swiglu | 100 | 816 | 7.3e-12 | ccompile, emit, run |

## Contents

- [act_sigmoid1](#act_sigmoid1) (function)
- [act_softplus1](#act_softplus1) (function)
- [act_log1p1](#act_log1p1) (function)
- [act_tanh1](#act_tanh1) (function)
- [act_erf1](#act_erf1) (function)
- [act_axis](#act_axis) (function)
- [act_relu](#act_relu) (function)
- [act_relu_backward](#act_relu_backward) (function)
- [act_leaky_relu](#act_leaky_relu) (function)
- [act_leaky_relu_backward](#act_leaky_relu_backward) (function)
- [act_prelu](#act_prelu) (function)
- [act_prelu_backward](#act_prelu_backward) (function)
- [act_prelu_backward_weight](#act_prelu_backward_weight) (function)
- [act_gelu](#act_gelu) (function)
- [act_gelu_backward](#act_gelu_backward) (function)
- [act_gelu_tanh](#act_gelu_tanh) (function)
- [act_gelu_tanh_backward](#act_gelu_tanh_backward) (function)
- [act_silu](#act_silu) (function)
- [act_silu_backward](#act_silu_backward) (function)
- [act_sigmoid](#act_sigmoid) (function)
- [act_sigmoid_backward](#act_sigmoid_backward) (function)
- [act_tanh](#act_tanh) (function)
- [act_tanh_backward](#act_tanh_backward) (function)
- [act_softplus](#act_softplus) (function)
- [act_softplus_backward](#act_softplus_backward) (function)
- [act_elu](#act_elu) (function)
- [act_elu_backward](#act_elu_backward) (function)
- [act_mish](#act_mish) (function)
- [act_mish_backward](#act_mish_backward) (function)
- [act_log_softmax](#act_log_softmax) (function)
- [act_softmax](#act_softmax) (function)
- [act_softmax_backward](#act_softmax_backward) (function)
- [act_log_softmax_backward](#act_log_softmax_backward) (function)
- [GLU_SIGMOID](#GLU_SIGMOID) (const)
- [GLU_GELU](#GLU_GELU) (const)
- [GLU_SILU](#GLU_SILU) (const)
- [act_glu_shape](#act_glu_shape) (function)
- [act_gated](#act_gated) (function)
- [act_gated_backward](#act_gated_backward) (function)
- [act_glu](#act_glu) (function)
- [act_glu_backward](#act_glu_backward) (function)
- [act_geglu](#act_geglu) (function)
- [act_geglu_backward](#act_geglu_backward) (function)
- [act_swiglu](#act_swiglu) (function)
- [act_swiglu_backward](#act_swiglu_backward) (function)

## act_sigmoid1

The scalar logistic sigmoid 1 / (1 + e^-x), computed without overflow
(for other modules: losses.fd uses it).


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert(act_sigmoid1(0.0) == 0.5);
```

```fides
pub fn act_sigmoid1(x: f64) -> f64 {
```

**Parameters:**

- `x`: `f64`

**Returns:** `f64`

*Defined at line 171*

---

## act_softplus1

The scalar softplus log(1 + e^x), computed without overflow.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert(act_softplus1(10000.0) == 10000.0);
```

```fides
pub fn act_softplus1(x: f64) -> f64 {
```

**Parameters:**

- `x`: `f64`

**Returns:** `f64`

*Defined at line 179*

---

## act_log1p1

The scalar log(1 + x), accurate for x near 0.

```fides
pub fn act_log1p1(x: f64) -> f64 {
```

**Parameters:**

- `x`: `f64`

**Returns:** `f64`

*Defined at line 184*

---

## act_tanh1

The scalar tanh(x).

```fides
pub fn act_tanh1(x: f64) -> f64 {
```

**Parameters:**

- `x`: `f64`

**Returns:** `f64`

*Defined at line 189*

---

## act_erf1

The scalar erf(x).

```fides
pub fn act_erf1(x: f64) -> f64 {
```

**Parameters:**

- `x`: `f64`

**Returns:** `f64`

*Defined at line 194*

---

## act_axis

An axis given as -ndim..ndim-1 as 0..ndim-1 (panics when it is out of
range).

```fides
pub fn act_axis(shape: Vec<i64>, axis: i64) -> i64 {
```

**Parameters:**

- `shape`: `Vec<i64>`
- `axis`: `i64`

**Returns:** `i64`

*Defined at line 212*

---

## act_relu

ReLU: max(0, x).


*Example -- run as a test by `scripts/doctest.py`:*

```fides
var x: Vec<f64> = Vec::new();
x.push(-1.0); x.push(2.0);
assert(act_relu(x).get(0) == 0.0);
assert(act_relu(x).get(1) == 2.0);
```

```fides
pub fn act_relu(x: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 244*

---

## act_relu_backward

The gradient of ReLU: g where x > 0, else 0 (0 at x = 0, as PyTorch).

```fides
pub fn act_relu_backward(x: Vec<f64>, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 260*

---

## act_leaky_relu

LeakyReLU: x where x > 0, else slope * x (PyTorch's default slope is
0.01).

```fides
pub fn act_leaky_relu(x: Vec<f64>, slope: f64) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `slope`: `f64`

**Returns:** `Vec<f64>`

*Defined at line 277*

---

## act_leaky_relu_backward

The gradient of LeakyReLU: g where x > 0, else slope * g.

```fides
pub fn act_leaky_relu_backward(x: Vec<f64>, slope: f64, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `slope`: `f64`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 293*

---

## act_prelu

PReLU: x where x > 0, else w[c] * x, where c is the element's channel
(axis 1 of `shape`) when `w` has one weight per channel, and 0 when `w`
has one weight.

```fides
pub fn act_prelu(x: Vec<f64>, shape: Vec<i64>, w: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `w`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 331*

---

## act_prelu_backward

The gradient of PReLU with respect to its input: g where x > 0, else
w[c] * g.

```fides
pub fn act_prelu_backward(x: Vec<f64>, shape: Vec<i64>, w: Vec<f64>, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `w`: `Vec<f64>`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 349*

---

## act_prelu_backward_weight

The gradient of PReLU with respect to its weight: for each weight, the
sum of x * g over the elements x <= 0 it scales.

```fides
pub fn act_prelu_backward_weight(x: Vec<f64>, shape: Vec<i64>, w: Vec<f64>, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `w`: `Vec<f64>`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 367*

---

## act_gelu

GELU, exact form: x * Phi(x), Phi the standard normal CDF
(0.5 * erfc(-x / sqrt 2)).

```fides
pub fn act_gelu(x: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 387*

---

## act_gelu_backward

The gradient of exact GELU: g * (Phi(x) + x * phi(x)).

```fides
pub fn act_gelu_backward(x: Vec<f64>, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 399*

---

## act_gelu_tanh

GELU, tanh form (PyTorch approximate='tanh'):
0.5 x (1 + tanh(sqrt(2/pi) (x + 0.044715 x^3))).

```fides
pub fn act_gelu_tanh(x: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 418*

---

## act_gelu_tanh_backward

The gradient of GELU's tanh form.

```fides
pub fn act_gelu_tanh_backward(x: Vec<f64>, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 430*

---

## act_silu

SiLU (swish): x * sigmoid(x).

```fides
pub fn act_silu(x: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 446*

---

## act_silu_backward

The gradient of SiLU: g * s (1 + x (1 - s)), s = sigmoid(x).

```fides
pub fn act_silu_backward(x: Vec<f64>, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 458*

---

## act_sigmoid

The logistic sigmoid 1 / (1 + e^-x), without overflow.

```fides
pub fn act_sigmoid(x: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 472*

---

## act_sigmoid_backward

The gradient of the sigmoid: g * s (1 - s).

```fides
pub fn act_sigmoid_backward(x: Vec<f64>, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 483*

---

## act_tanh

tanh(x).

```fides
pub fn act_tanh(x: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 496*

---

## act_tanh_backward

The gradient of tanh: g * (1 - tanh(x)^2).

```fides
pub fn act_tanh_backward(x: Vec<f64>, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 507*

---

## act_softplus

Softplus: log(1 + e^(beta x)) / beta, and x itself where beta x >
threshold (PyTorch's defaults: beta 1, threshold 20).

```fides
pub fn act_softplus(x: Vec<f64>, beta: f64, threshold: f64) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `beta`: `f64`
- `threshold`: `f64`

**Returns:** `Vec<f64>`

*Defined at line 521*

---

## act_softplus_backward

The gradient of softplus: g * sigmoid(beta x), and g where beta x >
threshold.

```fides
pub fn act_softplus_backward(x: Vec<f64>, beta: f64, threshold: f64, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `beta`: `f64`
- `threshold`: `f64`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 538*

---

## act_elu

ELU: x where x > 0, else alpha (e^x - 1) (PyTorch's default alpha is 1).

```fides
pub fn act_elu(x: Vec<f64>, alpha: f64) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `alpha`: `f64`

**Returns:** `Vec<f64>`

*Defined at line 555*

---

## act_elu_backward

The gradient of ELU: g where x > 0, else g * alpha e^x.

```fides
pub fn act_elu_backward(x: Vec<f64>, alpha: f64, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `alpha`: `f64`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 571*

---

## act_mish

Mish: x * tanh(softplus(x)).

```fides
pub fn act_mish(x: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 588*

---

## act_mish_backward

The gradient of Mish: g * (t + x sigmoid(x) (1 - t^2)), t =
tanh(softplus(x)).

```fides
pub fn act_mish_backward(x: Vec<f64>, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 601*

---

## act_log_softmax

LogSoftmax along `axis` (negative counts from the end): x - max -
log(sum(e^(x - max))) along each line of the axis.

```fides
pub fn act_log_softmax(x: Vec<f64>, shape: Vec<i64>, axis: i64) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `axis`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 680*

---

## act_softmax

Softmax along `axis`: e^(x - max) / sum(e^(x - max)) along each line.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
var x: Vec<f64> = Vec::new();
x.push(10000.0); x.push(10000.0);
var s: Vec<i64> = Vec::new();
s.push(2);
assert(act_softmax(x, s, -1).get(1) == 0.5);
```

```fides
pub fn act_softmax(x: Vec<f64>, shape: Vec<i64>, axis: i64) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `axis`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 692*

---

## act_softmax_backward

The gradient of softmax along `axis`: y (g - sum(g y)) along each line,
y = softmax(x).

```fides
pub fn act_softmax_backward(x: Vec<f64>, shape: Vec<i64>, axis: i64, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `axis`: `i64`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 732*

---

## act_log_softmax_backward

The gradient of LogSoftmax along `axis`: g - softmax(x) sum(g) along
each line.

```fides
pub fn act_log_softmax_backward(x: Vec<f64>, shape: Vec<i64>, axis: i64, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `axis`: `i64`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 752*

---

## GLU_SIGMOID

GLU_SIGMOID, GLU_GELU, GLU_SILU: the gate of a gated linear unit.

```fides
pub const GLU_SIGMOID: i64 = 0;
```

*Defined at line 773*

---

## GLU_GELU

```fides
pub const GLU_GELU: i64 = 1;
```

*Defined at line 774*

---

## GLU_SILU

```fides
pub const GLU_SILU: i64 = 2;
```

*Defined at line 775*

---

## act_glu_shape

The shape of a gated linear unit's output: `shape` with `axis` halved
(panics when that axis has an odd size).

```fides
pub fn act_glu_shape(shape: Vec<i64>, axis: i64) -> Vec<i64> {
```

**Parameters:**

- `shape`: `Vec<i64>`
- `axis`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 801*

---

## act_gated

A gated linear unit with gate `kind`: x split along `axis` into halves
a (first) and b (second); a * gate(b), where gate is the sigmoid
(GLU_SIGMOID: torch.nn.functional.glu), exact GELU (GLU_GELU: GEGLU) or
SiLU (GLU_SILU: SwiGLU). The result has the shape act_glu_shape gives.

```fides
pub fn act_gated(x: Vec<f64>, shape: Vec<i64>, axis: i64, kind: i64) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `axis`: `i64`
- `kind`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 823*

---

## act_gated_backward

The gradient of a gated linear unit with respect to x (the shape of x):
g * gate(b) for the first half, g * a * gate'(b) for the second.

```fides
pub fn act_gated_backward(x: Vec<f64>, shape: Vec<i64>, axis: i64, kind: i64, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `axis`: `i64`
- `kind`: `i64`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 851*

---

## act_glu

GLU (torch.nn.functional.glu): a * sigmoid(b), halves along `axis`.

```fides
pub fn act_glu(x: Vec<f64>, shape: Vec<i64>, axis: i64) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `axis`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 886*

---

## act_glu_backward

The gradient of GLU with respect to x.

```fides
pub fn act_glu_backward(x: Vec<f64>, shape: Vec<i64>, axis: i64, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `axis`: `i64`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 891*

---

## act_geglu

GEGLU: a * gelu(b) (exact GELU), halves along `axis`.

```fides
pub fn act_geglu(x: Vec<f64>, shape: Vec<i64>, axis: i64) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `axis`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 896*

---

## act_geglu_backward

The gradient of GEGLU with respect to x.

```fides
pub fn act_geglu_backward(x: Vec<f64>, shape: Vec<i64>, axis: i64, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `axis`: `i64`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 901*

---

## act_swiglu

SwiGLU: a * silu(b), halves along `axis`.

```fides
pub fn act_swiglu(x: Vec<f64>, shape: Vec<i64>, axis: i64) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `axis`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 906*

---

## act_swiglu_backward

The gradient of SwiGLU with respect to x.

```fides
pub fn act_swiglu_backward(x: Vec<f64>, shape: Vec<i64>, axis: i64, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `axis`: `i64`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 911*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

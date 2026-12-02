[All modules](index.md)

# losses -- Fides Documentation

`use losses;` — the loss functions of PyTorch's `torch.nn.functional`, each
with its analytic gradient (aiml-roadmap AI80). Functions, not modules: the
layers and modules with state are AI78/AI79.

## Conventions

- **Data**: f64 values in a flat `Vec<f64>`, row-major (C) order. The
  elementwise losses take the prediction `x` and the target `y` of the same
  length. The classification losses take the shape too: `(N, C)` or
  `(N, C, d1, ...)`, the classes along axis 1, as PyTorch. Cosine embedding
  and triplet margin take rows of `(N, D)`.
- **Reductions**: `LOSS_NONE` (one loss per element, or per position / row),
  `LOSS_MEAN`, `LOSS_SUM`, and `LOSS_BATCHMEAN` for KL divergence only (the
  sum over the batch size, axis 0). A reduced loss comes back as a `Vec` of
  one value: `loss_scalar(v)` reads it.
- **Gradients**: every `loss_<f>` has `loss_<f>_backward(..., g)`, with the
  same arguments and the upstream gradient `g`: one value for a reduced loss
  (`loss_one()` gives `[1.0]`, the plain d(loss)/d(input)), one per
  unreduced loss for `LOSS_NONE`. It returns the gradient with respect to
  the prediction (the vector-Jacobian product `torch.autograd` computes).
  The losses of two or three inputs return a `LossGrads` (`a`, `b`, `c`,
  in the order of the inputs).
- **Stability**: log-softmax by log-sum-exp (the maximum subtracted first),
  binary cross-entropy from logits as `max(x, 0) - x y + log(1 + e^-|x|)`
  (with pos_weight: `(1 - y) x + l (log(1 + e^-|x|) + max(-x, 0))`). Logits
  of ±1e4 give finite, exact-to-rounding values and gradients.

## The losses

| Loss | Function | PyTorch | Notes |
|---|---|---|---|
| Mean squared error | `loss_mse(x, y, red)` | `mse_loss` | |
| Absolute error | `loss_l1(x, y, red)` | `l1_loss` | gradient 0 where x == y |
| Huber | `loss_huber(x, y, delta, red)` | `huber_loss(delta=)` | |
| BCE from logits | `loss_bce_logits(x, y, pos_weight, red)` | `binary_cross_entropy_with_logits(pos_weight=)` | `pos_weight` empty or one per entry of the last axis; no elementwise `weight` |
| CE from logits | `loss_cross_entropy(x, shape, y, red)` | `cross_entropy` with probability targets | no `weight`, no `label_smoothing`; the mean divides by the number of positions |
| CE from probabilities | `loss_cross_entropy_probs(p, shape, y, red)` | `-(y * log p).sum(1)` | nothing clipped: p = 0 with y > 0 gives +inf |
| Sparse CE | `loss_sparse_cross_entropy(x, shape, targets, w, ignore_index, red)` | `cross_entropy` with class indices (`weight=`, `ignore_index=`) | the mean divides by the sum of the counted targets' weights; no `label_smoothing` |
| KL divergence | `loss_kl_div(input, target, batch, log_target, red)` | `kl_div(log_target=)` | `input` is log-probabilities; `LOSS_BATCHMEAN` |
| Cosine embedding | `loss_cosine_embedding(x1, x2, y, margin, red)` | `cosine_embedding_loss` | targets ±1 as `Vec<i64>`; the norms get PyTorch's 1e-12 |
| Triplet margin | `loss_triplet_margin(a, p, n, rows, margin, pnorm, eps, swap, red)` | `triplet_margin_loss` | distance `‖u - v + eps‖_p` as `pairwise_distance` |

## Accuracy

`tests/ml/test_losses_<loss>.fd` checks each loss, its value and its
gradient(s), against `torch.nn.functional` and `torch.autograd` in float64
on 100 random cases (the oracle `tests/ml/oracle/losses_<loss>.json`,
written by `gen_losses.py`), with the reductions none, mean and sum (and
batchmean for KL), within an absolute 1e-6. Logits of ±1e4 are among the
cases of BCE, CE from logits, sparse CE and KL; cosine embedding and
triplet margin have inputs scaled by 1e4. The largest absolute error seen
over the backends (Nov 28, the tests' `MAXERR` lines; "values checked"
counts every element of a value or gradient compared):

| Loss | cases | values checked | largest abs error | backends |
|---|---|---|---|---|
| mse | 100 | 444 | 1.8e-15 | ccompile, emit, run |
| l1 | 100 | 442 | 1.8e-15 | ccompile, emit, run |
| huber | 100 | 426 | 1.8e-15 | ccompile, emit, run |
| bce_logits | 100 | 436 | 1.8e-15 | ccompile, emit, run |
| ce_logits | 100 | 795 | 1.8e-12 | ccompile, emit, run |
| ce_probs | 100 | 781 | 2.3e-13 | ccompile, emit, run |
| sparse_ce | 100 | 865 | 1.8e-15 | ccompile, emit, run |
| kl_div | 100 | 942 | 7.3e-12 | ccompile, emit, run |
| cosine_embedding | 100 | 990 | 4.1e-15 | ccompile, emit, run |
| triplet_margin | 100 | 1047 | 2.2e-16 | ccompile, emit, run |

## Contents

- [LOSS_NONE](#LOSS_NONE) (const)
- [LOSS_MEAN](#LOSS_MEAN) (const)
- [LOSS_SUM](#LOSS_SUM) (const)
- [LOSS_BATCHMEAN](#LOSS_BATCHMEAN) (const)
- [LossGrads](#LossGrads) (struct)
- [loss_scalar](#loss_scalar) (function)
- [loss_one](#loss_one) (function)
- [loss_mse](#loss_mse) (function)
- [loss_mse_backward](#loss_mse_backward) (function)
- [loss_l1](#loss_l1) (function)
- [loss_l1_backward](#loss_l1_backward) (function)
- [loss_huber](#loss_huber) (function)
- [loss_huber_backward](#loss_huber_backward) (function)
- [loss_bce_logits](#loss_bce_logits) (function)
- [loss_bce_logits_backward](#loss_bce_logits_backward) (function)
- [loss_cross_entropy](#loss_cross_entropy) (function)
- [loss_cross_entropy_backward](#loss_cross_entropy_backward) (function)
- [loss_cross_entropy_probs](#loss_cross_entropy_probs) (function)
- [loss_cross_entropy_probs_backward](#loss_cross_entropy_probs_backward) (function)
- [loss_sparse_cross_entropy](#loss_sparse_cross_entropy) (function)
- [loss_sparse_cross_entropy_backward](#loss_sparse_cross_entropy_backward) (function)
- [loss_kl_div](#loss_kl_div) (function)
- [loss_kl_div_backward](#loss_kl_div_backward) (function)
- [loss_cosine_embedding](#loss_cosine_embedding) (function)
- [loss_cosine_embedding_backward](#loss_cosine_embedding_backward) (function)
- [loss_triplet_margin](#loss_triplet_margin) (function)
- [loss_triplet_margin_backward](#loss_triplet_margin_backward) (function)

## LOSS_NONE

The reductions of a loss.

```fides
pub const LOSS_NONE: i64 = 0;
```

*Defined at line 32*

---

## LOSS_MEAN

```fides
pub const LOSS_MEAN: i64 = 1;
```

*Defined at line 33*

---

## LOSS_SUM

```fides
pub const LOSS_SUM: i64 = 2;
```

*Defined at line 34*

---

## LOSS_BATCHMEAN

```fides
pub const LOSS_BATCHMEAN: i64 = 3;
```

*Defined at line 35*

---

## LossGrads

The gradients of a loss of several inputs: `a`, `b` and (triplet margin)
`c`, in the order of the inputs; an unused one is empty.

```fides
pub struct LossGrads {
```

**Fields:**

| Name | Type |
|------|------|
| `a` | `Vec<f64>` |
| `b` | `Vec<f64>` |
| `c` | `Vec<f64>` |

*Defined at line 39*

---

## loss_scalar

The value of a reduced loss (the one value of the Vec a LOSS_MEAN,
LOSS_SUM or LOSS_BATCHMEAN loss returns).

```fides
pub fn loss_scalar(v: Vec<f64>) -> f64 {
```

**Parameters:**

- `v`: `Vec<f64>`

**Returns:** `f64`

*Defined at line 124*

---

## loss_one

The upstream gradient 1.0 of a reduced loss: pass it to a backward
function to get d(loss)/d(input).

```fides
pub fn loss_one() -> Vec<f64> {
```

**Returns:** `Vec<f64>`

*Defined at line 133*

---

## loss_mse

Mean squared error: (x - y)^2 per element, reduced.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
var x: Vec<f64> = Vec::new();
x.push(1.0); x.push(3.0);
var y: Vec<f64> = Vec::new();
y.push(0.0); y.push(1.0);
assert(loss_scalar(loss_mse(x, y, LOSS_MEAN)) == 2.5);
assert(loss_mse_backward(x, y, LOSS_MEAN, loss_one()).get(1) == 2.0);
```

```fides
pub fn loss_mse(x: Vec<f64>, y: Vec<f64>, red: i64) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `y`: `Vec<f64>`
- `red`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 150*

---

## loss_mse_backward

The gradient of the mean squared error with respect to x: 2 (x - y),
times the upstream gradient.

```fides
pub fn loss_mse_backward(x: Vec<f64>, y: Vec<f64>, red: i64, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `y`: `Vec<f64>`
- `red`: `i64`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 165*

---

## loss_l1

Absolute error (L1): |x - y| per element, reduced.

```fides
pub fn loss_l1(x: Vec<f64>, y: Vec<f64>, red: i64) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `y`: `Vec<f64>`
- `red`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 179*

---

## loss_l1_backward

The gradient of the absolute error: sign(x - y) (0 where x == y, as
PyTorch), times the upstream gradient.

```fides
pub fn loss_l1_backward(x: Vec<f64>, y: Vec<f64>, red: i64, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `y`: `Vec<f64>`
- `red`: `i64`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 193*

---

## loss_huber

Huber loss with threshold `delta` (PyTorch's default is 1.0): with
d = x - y, 0.5 d^2 where |d| < delta, else delta (|d| - 0.5 delta).

```fides
pub fn loss_huber(x: Vec<f64>, y: Vec<f64>, delta: f64, red: i64) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `y`: `Vec<f64>`
- `delta`: `f64`
- `red`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 208*

---

## loss_huber_backward

The gradient of the Huber loss: d where |d| < delta, else delta
sign(d), times the upstream gradient.

```fides
pub fn loss_huber_backward(x: Vec<f64>, y: Vec<f64>, delta: f64, red: i64, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `y`: `Vec<f64>`
- `delta`: `f64`
- `red`: `i64`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 228*

---

## loss_bce_logits

Binary cross-entropy from logits x with targets y in [0, 1]:
(1 - y) x + l (log(1 + e^-|x|) + max(-x, 0)), l = 1 + (pos_weight - 1) y,
per element, reduced. `pos_weight` is empty (no weight) or one weight
per entry of the last axis (it repeats every pos_weight.len() elements),
as PyTorch's pos_weight. Stable for logits of any size.

```fides
pub fn loss_bce_logits(x: Vec<f64>, y: Vec<f64>, pos_weight: Vec<f64>, red: i64) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `y`: `Vec<f64>`
- `pos_weight`: `Vec<f64>`
- `red`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 265*

---

## loss_bce_logits_backward

The gradient of binary cross-entropy from logits with respect to x:
(1 - y) - l sigmoid(-x), which is sigmoid(x) - y without pos_weight,
times the upstream gradient.

```fides
pub fn loss_bce_logits_backward(x: Vec<f64>, y: Vec<f64>, pos_weight: Vec<f64>, red: i64, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `y`: `Vec<f64>`
- `pos_weight`: `Vec<f64>`
- `red`: `i64`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 289*

---

## loss_cross_entropy

Categorical cross-entropy from logits with class-probability targets
(PyTorch's cross_entropy with a float target of the input's shape):
-sum_c y_c log_softmax(x)_c at each position (n, d1, ...), reduced; the
mean divides by the number of positions. Stable by log-sum-exp.

```fides
pub fn loss_cross_entropy(x: Vec<f64>, shape: Vec<i64>, y: Vec<f64>, red: i64) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `y`: `Vec<f64>`
- `red`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 338*

---

## loss_cross_entropy_backward

The gradient of cross-entropy from logits (probability targets) with
respect to the logits: softmax(x)_c sum(y) - y_c at each position, times
the upstream gradient.

```fides
pub fn loss_cross_entropy_backward(x: Vec<f64>, shape: Vec<i64>, y: Vec<f64>, red: i64, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `y`: `Vec<f64>`
- `red`: `i64`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 365*

---

## loss_cross_entropy_probs

Categorical cross-entropy from probabilities p (already normalized,
each > 0) with class-probability targets y: -sum_c y_c log(p_c) at each
position, reduced; the mean divides by the number of positions. Nothing
is clipped: a p of 0 with a y > 0 gives +inf.

```fides
pub fn loss_cross_entropy_probs(p: Vec<f64>, shape: Vec<i64>, y: Vec<f64>, red: i64) -> Vec<f64> {
```

**Parameters:**

- `p`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `y`: `Vec<f64>`
- `red`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 400*

---

## loss_cross_entropy_probs_backward

The gradient of cross-entropy from probabilities with respect to p:
-y_c / p_c, times the upstream gradient.

```fides
pub fn loss_cross_entropy_probs_backward(p: Vec<f64>, shape: Vec<i64>, y: Vec<f64>, red: i64, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `p`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `y`: `Vec<f64>`
- `red`: `i64`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 428*

---

## loss_sparse_cross_entropy

Sparse categorical cross-entropy from logits with class-index targets
(PyTorch's cross_entropy with integer targets): -w[t] log_softmax(x)_t
at each position, 0 where t == ignore_index. `w` is empty (no class
weights) or one weight per class. The mean divides by the sum of w[t]
over the positions not ignored, as PyTorch. Stable by log-sum-exp.

```fides
pub fn loss_sparse_cross_entropy(x: Vec<f64>, shape: Vec<i64>, targets: Vec<i64>, w: Vec<f64>, ignore_index: i64, red: i64) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `targets`: `Vec<i64>`
- `w`: `Vec<f64>`
- `ignore_index`: `i64`
- `red`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 498*

---

## loss_sparse_cross_entropy_backward

The gradient of sparse cross-entropy with respect to the logits:
w[t] (softmax(x)_c - [c == t]) at each position not ignored, 0 at the
others, times the upstream gradient.

```fides
pub fn loss_sparse_cross_entropy_backward(x: Vec<f64>, shape: Vec<i64>, targets: Vec<i64>, w: Vec<f64>, ignore_index: i64, red: i64, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `Vec<f64>`
- `shape`: `Vec<i64>`
- `targets`: `Vec<i64>`
- `w`: `Vec<f64>`
- `ignore_index`: `i64`
- `red`: `i64`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 522*

---

## loss_kl_div

KL divergence (PyTorch's kl_div): `input` holds log-probabilities;
`target` probabilities (log_target false: target (log target - input),
0 where target is 0) or log-probabilities (log_target true:
e^target (target - input)), per element, reduced. LOSS_MEAN is the mean
over every element; LOSS_BATCHMEAN divides the sum by `batch` (the size
of axis 0), the mathematically right KL per sample.

```fides
pub fn loss_kl_div(input: Vec<f64>, target: Vec<f64>, batch: i64, log_target: bool, red: i64) -> Vec<f64> {
```

**Parameters:**

- `input`: `Vec<f64>`
- `target`: `Vec<f64>`
- `batch`: `i64`
- `log_target`: `bool`
- `red`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 568*

---

## loss_kl_div_backward

The gradient of KL divergence with respect to `input`: -target (or
-e^target with log_target), times the upstream gradient.

```fides
pub fn loss_kl_div_backward(input: Vec<f64>, target: Vec<f64>, batch: i64, log_target: bool, red: i64, g: Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `input`: `Vec<f64>`
- `target`: `Vec<f64>`
- `batch`: `i64`
- `log_target`: `bool`
- `red`: `i64`
- `g`: `Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 595*

---

## loss_cosine_embedding

Cosine embedding loss of rows x1, x2 of (N, D) with targets y of 1 or
-1: 1 - cos where y = 1, max(0, cos - margin) where y = -1, per row,
reduced; cos = x1.x2 / sqrt((|x1|^2 + 1e-12)(|x2|^2 + 1e-12)) as PyTorch.

```fides
pub fn loss_cosine_embedding(x1: Vec<f64>, x2: Vec<f64>, y: Vec<i64>, margin: f64, red: i64) -> Vec<f64> {
```

**Parameters:**

- `x1`: `Vec<f64>`
- `x2`: `Vec<f64>`
- `y`: `Vec<i64>`
- `margin`: `f64`
- `red`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 659*

---

## loss_cosine_embedding_backward

The gradients of the cosine embedding loss with respect to x1 (`a`) and
x2 (`b`).

```fides
pub fn loss_cosine_embedding_backward(x1: Vec<f64>, x2: Vec<f64>, y: Vec<i64>, margin: f64, red: i64, g: Vec<f64>) -> LossGrads {
```

**Parameters:**

- `x1`: `Vec<f64>`
- `x2`: `Vec<f64>`
- `y`: `Vec<i64>`
- `margin`: `f64`
- `red`: `i64`
- `g`: `Vec<f64>`

**Returns:** `LossGrads`

*Defined at line 681*

---

## loss_triplet_margin

Triplet margin loss of anchors, positives and negatives, rows of (N, D):
max(margin + d(a, p) - d(a, n), 0) per row, reduced, with d the
p-norm distance ||u - v + eps||_p (PyTorch's defaults: margin 1, p 2,
eps 1e-6). With `swap`, d(a, n) is min(d(a, n), d(p, n)).

```fides
pub fn loss_triplet_margin(a: Vec<f64>, pos: Vec<f64>, neg: Vec<f64>, n: i64, margin: f64, p: f64, eps: f64, swap: bool, red: i64) -> Vec<f64> {
```

**Parameters:**

- `a`: `Vec<f64>`
- `pos`: `Vec<f64>`
- `neg`: `Vec<f64>`
- `n`: `i64`
- `margin`: `f64`
- `p`: `f64`
- `eps`: `f64`
- `swap`: `bool`
- `red`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 778*

---

## loss_triplet_margin_backward

The gradients of the triplet margin loss with respect to the anchors
(`a`), the positives (`b`) and the negatives (`c`).

```fides
pub fn loss_triplet_margin_backward(a: Vec<f64>, pos: Vec<f64>, neg: Vec<f64>, n: i64, margin: f64, p: f64, eps: f64, swap: bool, red: i64, g: Vec<f64>) -> LossGrads {
```

**Parameters:**

- `a`: `Vec<f64>`
- `pos`: `Vec<f64>`
- `neg`: `Vec<f64>`
- `n`: `i64`
- `margin`: `f64`
- `p`: `f64`
- `eps`: `f64`
- `swap`: `bool`
- `red`: `i64`
- `g`: `Vec<f64>`

**Returns:** `LossGrads`

*Defined at line 805*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

[All modules](index.md)

# nn_reg -- Fides Documentation

## Contents

- [Dropout](#Dropout) (struct)
- [dropout_new](#dropout_new) (function)
- [dropout_set_train](#dropout_set_train) (function)
- [dropout_scale](#dropout_scale) (function)
- [dropout_mask](#dropout_mask) (function)
- [dropout_forward](#dropout_forward) (function)
- [dropout_apply](#dropout_apply) (function)
- [dropout_backward](#dropout_backward) (function)
- [smooth_labels](#smooth_labels) (function)
- [cross_entropy_smooth](#cross_entropy_smooth) (function)
- [cross_entropy_smooth_grad](#cross_entropy_smooth_grad) (function)
- [l1_penalty](#l1_penalty) (function)
- [l1_penalty_grad](#l1_penalty_grad) (function)
- [l2_penalty](#l2_penalty) (function)
- [l2_penalty_grad](#l2_penalty_grad) (function)
- [EarlyStopping](#EarlyStopping) (struct)
- [early_stopping_new](#early_stopping_new) (function)
- [early_stopping_improves](#early_stopping_improves) (function)
- [early_stopping_step](#early_stopping_step) (function)

## Dropout

A dropout layer: drop probability `p`, mode, and its mask stream.

```fides
pub struct Dropout {
```

**Fields:**

| Name | Type |
|------|------|
| `p` | `f64` |
| `train` | `bool` |
| `key` | `i64` |
| `counter` | `i64` |

*Defined at line 41*

---

## dropout_new

A dropout layer in train mode whose masks come from stream
(seed, layer_id). p must be in [0, 1].

```fides
pub fn dropout_new(p: f64, seed: i64, layer_id: i64) -> Dropout {
```

**Parameters:**

- `p`: `f64`
- `seed`: `i64`
- `layer_id`: `i64`

**Returns:** `Dropout`

*Defined at line 51*

---

## dropout_set_train

Train (true) or eval (false) mode.

```fides
pub fn dropout_set_train(d: &mut Dropout, train: bool) {
```

**Parameters:**

- `d`: `&mut Dropout`
- `train`: `bool`

*Defined at line 61*

---

## dropout_scale

The factor kept elements are multiplied by: 1 / (1 - p) (0 when p = 1).

```fides
pub fn dropout_scale(p: f64) -> f64 {
```

**Parameters:**

- `p`: `f64`

**Returns:** `f64`

*Defined at line 66*

---

## dropout_mask

The next mask of n elements: each 1 / (1 - p) (kept) or 0 (dropped);
element i is kept when uniform i of the stream is >= p. Advances the
stream by n. In eval mode: all ones, and the stream does not move.

```fides
pub fn dropout_mask(d: &mut Dropout, n: i64) -> Vec<f64> {
```

**Parameters:**

- `d`: `&mut Dropout`
- `n`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 76*

---

## dropout_forward

x times the next mask (train), or a copy of x (eval: the identity).

```fides
pub fn dropout_forward(d: &mut Dropout, x: &Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `d`: `&mut Dropout`
- `x`: `&Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 94*

---

## dropout_apply

x * mask element by element (a dropped element is 0 even when x is
infinite or NaN, as torch's mask multiplication is not: here the
element is set, not multiplied).

```fides
pub fn dropout_apply(x: &Vec<f64>, mask: &Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `x`: `&Vec<f64>`
- `mask`: `&Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 105*

---

## dropout_backward

The gradient through dropout: grad_out * mask (the mask of the
forward pass).

```fides
pub fn dropout_backward(grad_out: &Vec<f64>, mask: &Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `grad_out`: `&Vec<f64>`
- `mask`: `&Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 120*

---

## smooth_labels

The smoothed target of class `target` among k: (1 - eps) on the class
plus eps / k on every class.

```fides
pub fn smooth_labels(target: i64, k: i64, eps: f64) -> Vec<f64> {
```

**Parameters:**

- `target`: `i64`
- `k`: `i64`
- `eps`: `f64`

**Returns:** `Vec<f64>`

*Defined at line 128*

---

## cross_entropy_smooth

The mean over the batch of the cross entropy between softmax(logits
row) and the smoothed target: (1 - eps) (-log p_t) + eps mean_j(-log
p_j). eps = 0 is the plain cross entropy. torch:
F.cross_entropy(logits, targets, label_smoothing=eps).

```fides
pub fn cross_entropy_smooth(logits: &Vec<f64>, batch: i64, k: i64, targets: &Vec<i64>, eps: f64) -> f64 {
```

**Parameters:**

- `logits`: `&Vec<f64>`
- `batch`: `i64`
- `k`: `i64`
- `targets`: `&Vec<i64>`
- `eps`: `f64`

**Returns:** `f64`

*Defined at line 166*

---

## cross_entropy_smooth_grad

The gradient of cross_entropy_smooth by the logits: (softmax - q) /
batch, q the smoothed target.

```fides
pub fn cross_entropy_smooth_grad(logits: &Vec<f64>, batch: i64, k: i64, targets: &Vec<i64>, eps: f64) -> Vec<f64> {
```

**Parameters:**

- `logits`: `&Vec<f64>`
- `batch`: `i64`
- `k`: `i64`
- `targets`: `&Vec<i64>`
- `eps`: `f64`

**Returns:** `Vec<f64>`

*Defined at line 186*

---

## l1_penalty

lambda * sum |w|.

```fides
pub fn l1_penalty(w: &Vec<f64>, lambda: f64) -> f64 {
```

**Parameters:**

- `w`: `&Vec<f64>`
- `lambda`: `f64`

**Returns:** `f64`

*Defined at line 209*

---

## l1_penalty_grad

Add the L1 gradient lambda * sign(w) to grads (sign(0) = 0).

```fides
pub fn l1_penalty_grad(w: &Vec<f64>, lambda: f64, grads: &mut Vec<f64>) {
```

**Parameters:**

- `w`: `&Vec<f64>`
- `lambda`: `f64`
- `grads`: `&mut Vec<f64>`

*Defined at line 220*

---

## l2_penalty

lambda / 2 * sum w^2.

```fides
pub fn l2_penalty(w: &Vec<f64>, lambda: f64) -> f64 {
```

**Parameters:**

- `w`: `&Vec<f64>`
- `lambda`: `f64`

**Returns:** `f64`

*Defined at line 234*

---

## l2_penalty_grad

Add the L2 gradient lambda * w to grads (what an optimizer's
weight_decay = lambda adds: grad + lambda * w).

```fides
pub fn l2_penalty_grad(w: &Vec<f64>, lambda: f64, grads: &mut Vec<f64>) {
```

**Parameters:**

- `w`: `&Vec<f64>`
- `lambda`: `f64`
- `grads`: `&mut Vec<f64>`

*Defined at line 247*

---

## EarlyStopping

Early stopping on a validation metric (lower is better, or higher with
mode_max). An epoch improves when the metric beats the best by more
than min_delta; `stopped` is set once `patience` epochs in a row have
not improved.

```fides
pub struct EarlyStopping {
```

**Fields:**

| Name | Type |
|------|------|
| `patience` | `i64` |
| `min_delta` | `f64` |
| `mode_max` | `bool` |
| `best` | `f64` |
| `best_epoch` | `i64` |
| `bad_epochs` | `i64` |
| `epoch` | `i64` |
| `stopped` | `bool` |

*Defined at line 261*

---

## early_stopping_new

```fides
pub fn early_stopping_new(patience: i64, min_delta: f64, mode_max: bool) -> EarlyStopping {
```

**Parameters:**

- `patience`: `i64`
- `min_delta`: `f64`
- `mode_max`: `bool`

**Returns:** `EarlyStopping`

*Defined at line 275*

---

## early_stopping_improves

Whether `metric` improves on the best.

```fides
pub fn early_stopping_improves(es: &EarlyStopping, metric: f64) -> bool {
```

**Parameters:**

- `es`: `&EarlyStopping`
- `metric`: `f64`

**Returns:** `bool`

*Defined at line 286*

---

## early_stopping_step

Record one epoch's metric; returns true when training should stop
(and stays true after).

```fides
pub fn early_stopping_step(es: &mut EarlyStopping, metric: f64) -> bool {
```

**Parameters:**

- `es`: `&mut EarlyStopping`
- `metric`: `f64`

**Returns:** `bool`

*Defined at line 295*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

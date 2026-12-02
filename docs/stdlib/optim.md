[All modules](index.md)

# optim -- Fides Documentation

## Contents

- [OPT_SGD](#OPT_SGD) (const)
- [OPT_ADAM](#OPT_ADAM) (const)
- [OPT_ADAMW](#OPT_ADAMW) (const)
- [OPT_RMSPROP](#OPT_RMSPROP) (const)
- [OPT_ADAGRAD](#OPT_ADAGRAD) (const)
- [OPT_LION](#OPT_LION) (const)
- [ParamGroup](#ParamGroup) (struct)
- [Optimizer](#Optimizer) (struct)
- [param_group_default](#param_group_default) (function)
- [sgd](#sgd) (function)
- [adam](#adam) (function)
- [adamw](#adamw) (function)
- [rmsprop](#rmsprop) (function)
- [adagrad](#adagrad) (function)
- [lion](#lion) (function)
- [optim_add_group](#optim_add_group) (function)
- [optim_group](#optim_group) (function)
- [optim_set_group](#optim_set_group) (function)
- [optim_set_lr](#optim_set_lr) (function)
- [optim_lr](#optim_lr) (function)
- [optim_set_weight_decay](#optim_set_weight_decay) (function)
- [optim_set_momentum](#optim_set_momentum) (function)
- [optim_step](#optim_step) (function)
- [optim_reset](#optim_reset) (function)
- [grad_norm](#grad_norm) (function)
- [clip_grad_norm](#clip_grad_norm) (function)
- [clip_grad_norm_p](#clip_grad_norm_p) (function)
- [clip_grad_value](#clip_grad_value) (function)

## OPT_SGD

Optimizer kinds (Optimizer.kind).

```fides
pub const OPT_SGD: i64 = 0;
```

*Defined at line 37*

---

## OPT_ADAM

```fides
pub const OPT_ADAM: i64 = 1;
```

*Defined at line 38*

---

## OPT_ADAMW

```fides
pub const OPT_ADAMW: i64 = 2;
```

*Defined at line 39*

---

## OPT_RMSPROP

```fides
pub const OPT_RMSPROP: i64 = 3;
```

*Defined at line 40*

---

## OPT_ADAGRAD

```fides
pub const OPT_ADAGRAD: i64 = 4;
```

*Defined at line 41*

---

## OPT_LION

```fides
pub const OPT_LION: i64 = 5;
```

*Defined at line 42*

---

## ParamGroup

The hyper-parameters of a range of parameters. Fields an optimizer
does not use are ignored (`momentum` by Adam, `beta2` by SGD, ...).

```fides
pub struct ParamGroup {
```

**Fields:**

| Name | Type |
|------|------|
| `start` | `i64` |
| `len` | `i64` |
| `lr` | `f64` |
| `weight_decay` | `f64` |
| `momentum` | `f64` |
| `dampening` | `f64` |
| `nesterov` | `bool` |
| `beta1` | `f64` |
| `beta2` | `f64` |
| `eps` | `f64` |
| `amsgrad` | `bool` |
| `alpha` | `f64` |
| `centered` | `bool` |
| `lr_decay` | `f64` |
| `initial_accumulator_value` | `f64` |
| `maximize` | `bool` |

*Defined at line 46*

---

## Optimizer

An optimizer and its state.

```fides
pub struct Optimizer {
```

**Fields:**

| Name | Type |
|------|------|
| `kind` | `i64` |
| `defaults` | `ParamGroup` |
| `groups` | `Vec<ParamGroup>` |
| `steps` | `i64` |
| `initialized` | `bool` |
| `buf_a` | `Vec<f64>` |
| `buf_b` | `Vec<f64>` |
| `buf_c` | `Vec<f64>` |

*Defined at line 79*

---

## param_group_default

A group with torch's Adam defaults (lr 1e-3, betas 0.9 and 0.999, eps
1e-8, RMSprop alpha 0.99), everything else 0 or false; the
constructors set their own.

```fides
pub fn param_group_default() -> ParamGroup {
```

**Returns:** `ParamGroup`

*Defined at line 101*

---

## sgd

SGD (torch.optim.SGD): momentum 0 is plain gradient descent; nesterov
needs momentum > 0 and dampening 0.

```fides
pub fn sgd(lr: f64, momentum: f64, dampening: f64, weight_decay: f64, nesterov: bool) -> Optimizer {
```

**Parameters:**

- `lr`: `f64`
- `momentum`: `f64`
- `dampening`: `f64`
- `weight_decay`: `f64`
- `nesterov`: `bool`

**Returns:** `Optimizer`

*Defined at line 115*

---

## adam

Adam (torch.optim.Adam; weight decay is added to the gradient). Set
`defaults.amsgrad` (or a group's) for AMSGrad.

```fides
pub fn adam(lr: f64, beta1: f64, beta2: f64, eps: f64, weight_decay: f64) -> Optimizer {
```

**Parameters:**

- `lr`: `f64`
- `beta1`: `f64`
- `beta2`: `f64`
- `eps`: `f64`
- `weight_decay`: `f64`

**Returns:** `Optimizer`

*Defined at line 127*

---

## adamw

AdamW (torch.optim.AdamW: decoupled weight decay, p *= 1 - lr * wd;
torch's default weight_decay is 0.01).

```fides
pub fn adamw(lr: f64, beta1: f64, beta2: f64, eps: f64, weight_decay: f64) -> Optimizer {
```

**Parameters:**

- `lr`: `f64`
- `beta1`: `f64`
- `beta2`: `f64`
- `eps`: `f64`
- `weight_decay`: `f64`

**Returns:** `Optimizer`

*Defined at line 139*

---

## rmsprop

RMSprop (torch.optim.RMSprop; torch's defaults: lr 0.01, alpha 0.99,
eps 1e-8).

```fides
pub fn rmsprop(lr: f64, alpha: f64, eps: f64, weight_decay: f64, momentum: f64, centered: bool) -> Optimizer {
```

**Parameters:**

- `lr`: `f64`
- `alpha`: `f64`
- `eps`: `f64`
- `weight_decay`: `f64`
- `momentum`: `f64`
- `centered`: `bool`

**Returns:** `Optimizer`

*Defined at line 151*

---

## adagrad

Adagrad (torch.optim.Adagrad; torch's defaults: lr 0.01, lr_decay 0,
initial_accumulator_value 0, eps 1e-10).

```fides
pub fn adagrad(lr: f64, lr_decay: f64, weight_decay: f64, initial_accumulator_value: f64, eps: f64) -> Optimizer {
```

**Parameters:**

- `lr`: `f64`
- `lr_decay`: `f64`
- `weight_decay`: `f64`
- `initial_accumulator_value`: `f64`
- `eps`: `f64`

**Returns:** `Optimizer`

*Defined at line 164*

---

## lion

Lion (the reference algorithm of the paper; defaults there: lr 1e-4,
betas 0.9 and 0.99, decoupled weight decay).

```fides
pub fn lion(lr: f64, beta1: f64, beta2: f64, weight_decay: f64) -> Optimizer {
```

**Parameters:**

- `lr`: `f64`
- `beta1`: `f64`
- `beta2`: `f64`
- `weight_decay`: `f64`

**Returns:** `Optimizer`

*Defined at line 176*

---

## optim_add_group

Add the parameters [start, start + len) as a group with the defaults;
returns the group's index. Groups must not overlap.

```fides
pub fn optim_add_group(opt: &mut Optimizer, start: i64, len: i64) -> i64 {
```

**Parameters:**

- `opt`: `&mut Optimizer`
- `start`: `i64`
- `len`: `i64`

**Returns:** `i64`

*Defined at line 187*

---

## optim_group

The group at `index` (a copy).

```fides
pub fn optim_group(opt: &Optimizer, index: i64) -> ParamGroup {
```

**Parameters:**

- `opt`: `&Optimizer`
- `index`: `i64`

**Returns:** `ParamGroup`

*Defined at line 196*

---

## optim_set_group

Replace the group at `index` (to change several fields at once).

```fides
pub fn optim_set_group(opt: &mut Optimizer, index: i64, g: ParamGroup) {
```

**Parameters:**

- `opt`: `&mut Optimizer`
- `index`: `i64`
- `g`: `ParamGroup`

*Defined at line 201*

---

## optim_set_lr

Set the learning rate of a group (a schedule's value).

```fides
pub fn optim_set_lr(opt: &mut Optimizer, index: i64, lr: f64) {
```

**Parameters:**

- `opt`: `&mut Optimizer`
- `index`: `i64`
- `lr`: `f64`

*Defined at line 206*

---

## optim_lr

The learning rate of a group.

```fides
pub fn optim_lr(opt: &Optimizer, index: i64) -> f64 {
```

**Parameters:**

- `opt`: `&Optimizer`
- `index`: `i64`

**Returns:** `f64`

*Defined at line 213*

---

## optim_set_weight_decay

Set the weight decay of a group.

```fides
pub fn optim_set_weight_decay(opt: &mut Optimizer, index: i64, wd: f64) {
```

**Parameters:**

- `opt`: `&mut Optimizer`
- `index`: `i64`
- `wd`: `f64`

*Defined at line 219*

---

## optim_set_momentum

Set the momentum of a group (SGD, RMSprop; beta1 for Adam, AdamW and
Lion), as a one-cycle schedule does.

```fides
pub fn optim_set_momentum(opt: &mut Optimizer, index: i64, m: f64) {
```

**Parameters:**

- `opt`: `&mut Optimizer`
- `index`: `i64`
- `m`: `f64`

*Defined at line 227*

---

## optim_step

One step: update `params` from `grads` (the same length; clip the
gradients first if wanted). With no group added, every parameter is
one group with the defaults.

```fides
pub fn optim_step(opt: &mut Optimizer, params: &mut Vec<f64>, grads: &Vec<f64>) {
```

**Parameters:**

- `opt`: `&mut Optimizer`
- `params`: `&mut Vec<f64>`
- `grads`: `&Vec<f64>`

*Defined at line 280*

---

## optim_reset

Forget the state (buffers and step count); the groups stay.

```fides
pub fn optim_reset(opt: &mut Optimizer) {
```

**Parameters:**

- `opt`: `&mut Optimizer`

*Defined at line 401*

---

## grad_norm

The p-norm of a vector (`norm_type` 2.0 for the Euclidean norm, any
p > 0; a negative `norm_type` means the infinity norm, the largest
absolute value).

```fides
pub fn grad_norm(grads: &Vec<f64>, norm_type: f64) -> f64 {
```

**Parameters:**

- `grads`: `&Vec<f64>`
- `norm_type`: `f64`

**Returns:** `f64`

*Defined at line 414*

---

## clip_grad_norm

Scale the gradients so their 2-norm is at most `max_norm`
(torch.nn.utils.clip_grad_norm_: the factor is max_norm / (norm +
1e-6), capped at 1). Returns the norm before clipping.

```fides
pub fn clip_grad_norm(grads: &mut Vec<f64>, max_norm: f64) -> f64 {
```

**Parameters:**

- `grads`: `&mut Vec<f64>`
- `max_norm`: `f64`

**Returns:** `f64`

*Defined at line 452*

---

## clip_grad_norm_p

clip_grad_norm with another norm (see grad_norm for `norm_type`).

```fides
pub fn clip_grad_norm_p(grads: &mut Vec<f64>, max_norm: f64, norm_type: f64) -> f64 {
```

**Parameters:**

- `grads`: `&mut Vec<f64>`
- `max_norm`: `f64`
- `norm_type`: `f64`

**Returns:** `f64`

*Defined at line 457*

---

## clip_grad_value

Clamp every gradient to [-clip_value, clip_value]
(torch.nn.utils.clip_grad_value_).

```fides
pub fn clip_grad_value(grads: &mut Vec<f64>, clip_value: f64) {
```

**Parameters:**

- `grads`: `&mut Vec<f64>`
- `clip_value`: `f64`

*Defined at line 473*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

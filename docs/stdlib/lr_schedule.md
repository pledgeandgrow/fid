[All modules](index.md)

# lr_schedule -- Fides Documentation

## Contents

- [StepLr](#StepLr) (struct)
- [step_lr_new](#step_lr_new) (function)
- [step_lr_step](#step_lr_step) (function)
- [ExponentialLr](#ExponentialLr) (struct)
- [exp_lr_new](#exp_lr_new) (function)
- [exp_lr_step](#exp_lr_step) (function)
- [CosineLr](#CosineLr) (struct)
- [cosine_lr_new](#cosine_lr_new) (function)
- [cosine_lr_step](#cosine_lr_step) (function)
- [cosine_lr_at](#cosine_lr_at) (function)
- [CosineRestartsLr](#CosineRestartsLr) (struct)
- [cosine_restarts_new](#cosine_restarts_new) (function)
- [cosine_restarts_step](#cosine_restarts_step) (function)
- [LinearLr](#LinearLr) (struct)
- [linear_lr_new](#linear_lr_new) (function)
- [linear_lr_step](#linear_lr_step) (function)
- [WarmupDecayLr](#WarmupDecayLr) (struct)
- [warmup_decay_new](#warmup_decay_new) (function)
- [warmup_decay_step](#warmup_decay_step) (function)
- [OneCycleLr](#OneCycleLr) (struct)
- [one_cycle_new](#one_cycle_new) (function)
- [one_cycle_step](#one_cycle_step) (function)
- [PlateauLr](#PlateauLr) (struct)
- [plateau_new](#plateau_new) (function)
- [plateau_is_better](#plateau_is_better) (function)
- [plateau_step](#plateau_step) (function)

## StepLr

lr = base_lr * gamma^(floor(epoch / step_size)).

```fides
pub struct StepLr {
```

**Fields:**

| Name | Type |
|------|------|
| `base_lr` | `f64` |
| `lr` | `f64` |
| `step_size` | `i64` |
| `gamma` | `f64` |
| `last_epoch` | `i64` |

*Defined at line 54*

---

## step_lr_new

```fides
pub fn step_lr_new(base_lr: f64, step_size: i64, gamma: f64) -> StepLr {
```

**Parameters:**

- `base_lr`: `f64`
- `step_size`: `i64`
- `gamma`: `f64`

**Returns:** `StepLr`

*Defined at line 62*

---

## step_lr_step

One step; returns the new learning rate.

```fides
pub fn step_lr_step(s: &mut StepLr) -> f64 {
```

**Parameters:**

- `s`: `&mut StepLr`

**Returns:** `f64`

*Defined at line 69*

---

## ExponentialLr

lr = base_lr * gamma^epoch (one multiplication per step, as torch).

```fides
pub struct ExponentialLr {
```

**Fields:**

| Name | Type |
|------|------|
| `base_lr` | `f64` |
| `lr` | `f64` |
| `gamma` | `f64` |
| `last_epoch` | `i64` |

*Defined at line 80*

---

## exp_lr_new

```fides
pub fn exp_lr_new(base_lr: f64, gamma: f64) -> ExponentialLr {
```

**Parameters:**

- `base_lr`: `f64`
- `gamma`: `f64`

**Returns:** `ExponentialLr`

*Defined at line 87*

---

## exp_lr_step

```fides
pub fn exp_lr_step(s: &mut ExponentialLr) -> f64 {
```

**Parameters:**

- `s`: `&mut ExponentialLr`

**Returns:** `f64`

*Defined at line 93*

---

## CosineLr

eta_min + (base_lr - eta_min) (1 + cos(pi epoch / t_max)) / 2, by torch's
recurrence (it keeps going past t_max: the rate rises again until
2 t_max, and so on).

```fides
pub struct CosineLr {
```

**Fields:**

| Name | Type |
|------|------|
| `base_lr` | `f64` |
| `lr` | `f64` |
| `t_max` | `i64` |
| `eta_min` | `f64` |
| `last_epoch` | `i64` |

*Defined at line 104*

---

## cosine_lr_new

```fides
pub fn cosine_lr_new(base_lr: f64, t_max: i64, eta_min: f64) -> CosineLr {
```

**Parameters:**

- `base_lr`: `f64`
- `t_max`: `i64`
- `eta_min`: `f64`

**Returns:** `CosineLr`

*Defined at line 112*

---

## cosine_lr_step

```fides
pub fn cosine_lr_step(s: &mut CosineLr) -> f64 {
```

**Parameters:**

- `s`: `&mut CosineLr`

**Returns:** `f64`

*Defined at line 118*

---

## cosine_lr_at

The closed form at an epoch (torch's _get_closed_form_lr).

```fides
pub fn cosine_lr_at(base_lr: f64, t_max: i64, eta_min: f64, epoch: i64) -> f64 {
```

**Parameters:**

- `base_lr`: `f64`
- `t_max`: `i64`
- `eta_min`: `f64`
- `epoch`: `i64`

**Returns:** `f64`

*Defined at line 133*

---

## CosineRestartsLr

Cosine from base_lr to eta_min over t_i steps, then a restart at
base_lr; t_i starts at t_0 and is multiplied by t_mult at each restart.

```fides
pub struct CosineRestartsLr {
```

**Fields:**

| Name | Type |
|------|------|
| `base_lr` | `f64` |
| `lr` | `f64` |
| `t_0` | `i64` |
| `t_i` | `i64` |
| `t_mult` | `i64` |
| `eta_min` | `f64` |
| `t_cur` | `i64` |
| `last_epoch` | `i64` |

*Defined at line 141*

---

## cosine_restarts_new

```fides
pub fn cosine_restarts_new(base_lr: f64, t_0: i64, t_mult: i64, eta_min: f64) -> CosineRestartsLr {
```

**Parameters:**

- `base_lr`: `f64`
- `t_0`: `i64`
- `t_mult`: `i64`
- `eta_min`: `f64`

**Returns:** `CosineRestartsLr`

*Defined at line 157*

---

## cosine_restarts_step

```fides
pub fn cosine_restarts_step(s: &mut CosineRestartsLr) -> f64 {
```

**Parameters:**

- `s`: `&mut CosineRestartsLr`

**Returns:** `f64`

*Defined at line 165*

---

## LinearLr

base_lr times a factor going linearly from start_factor (step 0) to
end_factor (step total_iters), then constant.

```fides
pub struct LinearLr {
```

**Fields:**

| Name | Type |
|------|------|
| `base_lr` | `f64` |
| `lr` | `f64` |
| `start_factor` | `f64` |
| `end_factor` | `f64` |
| `total_iters` | `i64` |
| `last_epoch` | `i64` |

*Defined at line 180*

---

## linear_lr_new

```fides
pub fn linear_lr_new(base_lr: f64, start_factor: f64, end_factor: f64, total_iters: i64) -> LinearLr {
```

**Parameters:**

- `base_lr`: `f64`
- `start_factor`: `f64`
- `end_factor`: `f64`
- `total_iters`: `i64`

**Returns:** `LinearLr`

*Defined at line 189*

---

## linear_lr_step

```fides
pub fn linear_lr_step(s: &mut LinearLr) -> f64 {
```

**Parameters:**

- `s`: `&mut LinearLr`

**Returns:** `f64`

*Defined at line 195*

---

## WarmupDecayLr

Linear warmup from base_lr * start_factor to base_lr over warmup_iters
steps, then linear decay from base_lr to base_lr * end_factor over
decay_iters steps, then constant. torch: SequentialLR([LinearLR(
start_factor, 1.0, warmup_iters), LinearLR(1.0, end_factor,
decay_iters)], milestones=[warmup_iters]).

```fides
pub struct WarmupDecayLr {
```

**Fields:**

| Name | Type |
|------|------|
| `base_lr` | `f64` |
| `lr` | `f64` |
| `start_factor` | `f64` |
| `warmup_iters` | `i64` |
| `end_factor` | `f64` |
| `decay_iters` | `i64` |
| `last_epoch` | `i64` |

*Defined at line 212*

---

## warmup_decay_new

```fides
pub fn warmup_decay_new(base_lr: f64, start_factor: f64, warmup_iters: i64, end_factor: f64, decay_iters: i64) -> WarmupDecayLr {
```

**Parameters:**

- `base_lr`: `f64`
- `start_factor`: `f64`
- `warmup_iters`: `i64`
- `end_factor`: `f64`
- `decay_iters`: `i64`

**Returns:** `WarmupDecayLr`

*Defined at line 222*

---

## warmup_decay_step

```fides
pub fn warmup_decay_step(s: &mut WarmupDecayLr) -> f64 {
```

**Parameters:**

- `s`: `&mut WarmupDecayLr`

**Returns:** `f64`

*Defined at line 232*

---

## OneCycleLr

The 1cycle policy over total_steps steps: from max_lr / div_factor up
to max_lr (pct_start of the steps), then down to that / final_div_factor
(three_phase: down to the initial rate first, symmetrically, then to the
minimum). The momentum goes the other way, max_momentum to
base_momentum and back. anneal_cos false: linear.

```fides
pub struct OneCycleLr {
```

**Fields:**

| Name | Type |
|------|------|
| `max_lr` | `f64` |
| `initial_lr` | `f64` |
| `min_lr` | `f64` |
| `total_steps` | `i64` |
| `pct_start` | `f64` |
| `anneal_cos` | `bool` |
| `three_phase` | `bool` |
| `base_momentum` | `f64` |
| `max_momentum` | `f64` |
| `lr` | `f64` |
| `momentum` | `f64` |
| `last_epoch` | `i64` |

*Defined at line 261*

---

## one_cycle_new

torch's defaults: pct_start 0.3, cosine, div_factor 25, final_div_factor
1e4, two phases, momentum 0.85 to 0.95.

```fides
pub fn one_cycle_new(max_lr: f64, total_steps: i64, pct_start: f64, anneal_cos: bool, div_factor: f64, final_div_factor: f64, three_phase: bool, base_momentum: f64, max_momentum: f64) -> OneCycleLr {
```

**Parameters:**

- `max_lr`: `f64`
- `total_steps`: `i64`
- `pct_start`: `f64`
- `anneal_cos`: `bool`
- `div_factor`: `f64`
- `final_div_factor`: `f64`
- `three_phase`: `bool`
- `base_momentum`: `f64`
- `max_momentum`: `f64`

**Returns:** `OneCycleLr`

*Defined at line 354*

---

## one_cycle_step

One step; returns the learning rate (s.momentum has the momentum).
Stepping past total_steps panics, as torch raises.

```fides
pub fn one_cycle_step(s: &mut OneCycleLr) -> f64 {
```

**Parameters:**

- `s`: `&mut OneCycleLr`

**Returns:** `f64`

*Defined at line 366*

---

## PlateauLr

Multiply lr by `factor` when the metric has not improved for more than
`patience` steps (mode_max: higher is better; threshold relative, or
absolute when threshold_abs), then wait `cooldown` steps; never below
min_lr, and no change smaller than eps. torch's defaults: factor 0.1,
patience 10, threshold 1e-4 relative, cooldown 0, min_lr 0, eps 1e-8.

```fides
pub struct PlateauLr {
```

**Fields:**

| Name | Type |
|------|------|
| `lr` | `f64` |
| `mode_max` | `bool` |
| `factor` | `f64` |
| `patience` | `i64` |
| `threshold` | `f64` |
| `threshold_abs` | `bool` |
| `cooldown` | `i64` |
| `min_lr` | `f64` |
| `eps` | `f64` |
| `best` | `f64` |
| `num_bad_epochs` | `i64` |
| `cooldown_counter` | `i64` |
| `last_epoch` | `i64` |

*Defined at line 383*

---

## plateau_new

```fides
pub fn plateau_new(lr: f64, mode_max: bool, factor: f64, patience: i64, threshold: f64, threshold_abs: bool, cooldown: i64, min_lr: f64, eps: f64) -> PlateauLr {
```

**Parameters:**

- `lr`: `f64`
- `mode_max`: `bool`
- `factor`: `f64`
- `patience`: `i64`
- `threshold`: `f64`
- `threshold_abs`: `bool`
- `cooldown`: `i64`
- `min_lr`: `f64`
- `eps`: `f64`

**Returns:** `PlateauLr`

*Defined at line 400*

---

## plateau_is_better

Whether `a` is better than the best so far.

```fides
pub fn plateau_is_better(s: &PlateauLr, a: f64) -> bool {
```

**Parameters:**

- `s`: `&PlateauLr`
- `a`: `f64`

**Returns:** `bool`

*Defined at line 411*

---

## plateau_step

One step with this epoch's metric; returns the learning rate.

```fides
pub fn plateau_step(s: &mut PlateauLr, metric: f64) -> f64 {
```

**Parameters:**

- `s`: `&mut PlateauLr`
- `metric`: `f64`

**Returns:** `f64`

*Defined at line 425*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

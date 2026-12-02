[All modules](index.md)

# checkpoint -- Fides Documentation

`use checkpoint;` — training checkpoints: save, resume, reproduce
(aiml-roadmap AI77).

## The file

A safetensors file (written with `safetensors.fd`, readable by PyTorch's
`safetensors.torch.load_file`):

| Tensor | What |
|---|---|
| `param/<name>` F64 | a parameter, with its shape |
| `optim/head` I64 `[kind, steps, initialized, groups]`, `optim/groups_f` F64, `optim/groups_i` I64, `optim/buf_a/b/c` F64 | an `Optimizer` of optim.fd |
| `sched/<name>/f` F64, `sched/<name>/i` I64 | a schedule of lr_schedule.fd (all eight kinds) |
| `stream/<name>` I64 | a `SeededStream` (key, counter) or a random.fd `RngState` (state, seeded) |
| `state/<name>` F64 or I64 | any other state (an epoch's data order, a position) |

`__metadata__`: `format` = `fides-checkpoint`, `version` (CKPT_VERSION, 1),
`step`, `config` (the run's settings as JSON text). Every float is stored as
its f64 bits.

## Versions

`ckpt_load` accepts version 1, and converts a safetensors file without a
`format` (version 0: weights only, as PyTorch writes them): its tensors are
the parameters (named as in the file, any float dtype widened exactly), with
no optimizer (`ckpt_has_optimizer` false). Any other format or version is
refused with an error naming it (`checkpoint: version 7 of
fides-checkpoint is not one this reader knows ...`).

## Verified

`tests/ml/test_checkpoint_resume.fd`: an MLP trained two epochs (AdamW, two
groups, clipping, OneCycle, dropout and shuffling from seeded streams),
interrupted after five steps, each time rebuilt from the checkpoint alone
(one of them through a file): the final parameters and the bytes of their
safetensors file equal the uninterrupted run's. `test_checkpoint_format.fd`:
files written by Python's safetensors (version 1, version 0 with F32 and
BF16, version 7, a foreign format), and every schedule, RngState,
SeededStream and four optimizers through a checkpoint and on.

## Not covered

random.fd's process-wide generator (`RNG_DEFAULT`) has no getter or setter:
only generators the program holds (`RngState`, `SeededStream`) are saved.

## Contents

- [CKPT_VERSION](#CKPT_VERSION) (const)
- [Checkpoint](#Checkpoint) (struct)
- [ckpt_writer](#ckpt_writer) (function)
- [ckpt_put_param](#ckpt_put_param) (function)
- [ckpt_put_f64s](#ckpt_put_f64s) (function)
- [ckpt_put_i64s](#ckpt_put_i64s) (function)
- [ckpt_put_optimizer](#ckpt_put_optimizer) (function)
- [ckpt_put_stream](#ckpt_put_stream) (function)
- [ckpt_put_rng](#ckpt_put_rng) (function)
- [ckpt_put_step_lr](#ckpt_put_step_lr) (function)
- [ckpt_put_exp_lr](#ckpt_put_exp_lr) (function)
- [ckpt_put_cosine_lr](#ckpt_put_cosine_lr) (function)
- [ckpt_put_cosine_restarts](#ckpt_put_cosine_restarts) (function)
- [ckpt_put_linear_lr](#ckpt_put_linear_lr) (function)
- [ckpt_put_warmup_decay](#ckpt_put_warmup_decay) (function)
- [ckpt_put_one_cycle](#ckpt_put_one_cycle) (function)
- [ckpt_put_plateau](#ckpt_put_plateau) (function)
- [ckpt_bytes](#ckpt_bytes) (function)
- [ckpt_save](#ckpt_save) (function)
- [ckpt_load](#ckpt_load) (function)
- [ckpt_open](#ckpt_open) (function)
- [ckpt_has_param](#ckpt_has_param) (function)
- [ckpt_param_names](#ckpt_param_names) (function)
- [ckpt_param](#ckpt_param) (function)
- [ckpt_param_shape](#ckpt_param_shape) (function)
- [ckpt_get_f64s](#ckpt_get_f64s) (function)
- [ckpt_get_i64s](#ckpt_get_i64s) (function)
- [ckpt_has_optimizer](#ckpt_has_optimizer) (function)
- [ckpt_get_optimizer](#ckpt_get_optimizer) (function)
- [ckpt_get_stream](#ckpt_get_stream) (function)
- [ckpt_get_rng](#ckpt_get_rng) (function)
- [ckpt_get_step_lr](#ckpt_get_step_lr) (function)
- [ckpt_get_exp_lr](#ckpt_get_exp_lr) (function)
- [ckpt_get_cosine_lr](#ckpt_get_cosine_lr) (function)
- [ckpt_get_cosine_restarts](#ckpt_get_cosine_restarts) (function)
- [ckpt_get_linear_lr](#ckpt_get_linear_lr) (function)
- [ckpt_get_warmup_decay](#ckpt_get_warmup_decay) (function)
- [ckpt_get_one_cycle](#ckpt_get_one_cycle) (function)
- [ckpt_get_plateau](#ckpt_get_plateau) (function)

## CKPT_VERSION

The version this module writes.

```fides
pub const CKPT_VERSION: i64 = 1;
```

*Defined at line 48*

---

## Checkpoint

A checkpoint read back: `ok` false (and `err`) when it was refused.

```fides
pub struct Checkpoint {
```

**Fields:**

| Name | Type |
|------|------|
| `ok` | `bool` |
| `err` | `str` |
| `version` | `i64` |
| `step` | `i64` |
| `config` | `str` |
| `bytes` | `Vec<i64>` |
| `file` | `StFile` |

*Defined at line 51*

---

## ckpt_writer

A writer with the checkpoint's metadata: format, version, step, config
(JSON text; "" for none).

```fides
pub fn ckpt_writer(step: i64, config: str) -> StWriter {
```

**Parameters:**

- `step`: `i64`
- `config`: `str`

**Returns:** `StWriter`

*Defined at line 66*

---

## ckpt_put_param

A parameter: "param/<name>", F64, of the shape (its element count must
be vals.len()).

```fides
pub fn ckpt_put_param(w: &mut StWriter, name: str, shape: Vec<i64>, vals: &Vec<f64>) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `shape`: `Vec<i64>`
- `vals`: `&Vec<f64>`

**Returns:** `bool`

*Defined at line 83*

---

## ckpt_put_f64s

Any other float state: "state/<name>", F64, 1-D.

```fides
pub fn ckpt_put_f64s(w: &mut StWriter, name: str, vals: &Vec<f64>) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `vals`: `&Vec<f64>`

**Returns:** `bool`

*Defined at line 88*

---

## ckpt_put_i64s

Any other integer state: "state/<name>", I64, 1-D.

```fides
pub fn ckpt_put_i64s(w: &mut StWriter, name: str, vals: &Vec<i64>) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `vals`: `&Vec<i64>`

**Returns:** `bool`

*Defined at line 93*

---

## ckpt_put_optimizer

The optimizer: "optim/head" I64 [kind, steps, initialized, groups],
"optim/groups_f" F64 and "optim/groups_i" I64 (the defaults first,
then each group), "optim/buf_a", "optim/buf_b", "optim/buf_c" F64.

```fides
pub fn ckpt_put_optimizer(w: &mut StWriter, o: &Optimizer) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `o`: `&Optimizer`

**Returns:** `bool`

*Defined at line 133*

---

## ckpt_put_stream

A SeededStream: "stream/<name>" I64 [key, counter].

```fides
pub fn ckpt_put_stream(w: &mut StWriter, name: str, s: &SeededStream) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `s`: `&SeededStream`

**Returns:** `bool`

*Defined at line 166*

---

## ckpt_put_rng

A random.fd generator: "stream/<name>" I64 [state, seeded].

```fides
pub fn ckpt_put_rng(w: &mut StWriter, name: str, g: &RngState) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `g`: `&RngState`

**Returns:** `bool`

*Defined at line 174*

---

## ckpt_put_step_lr

```fides
pub fn ckpt_put_step_lr(w: &mut StWriter, name: str, s: &StepLr) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `s`: `&StepLr`

**Returns:** `bool`

*Defined at line 186*

---

## ckpt_put_exp_lr

```fides
pub fn ckpt_put_exp_lr(w: &mut StWriter, name: str, s: &ExponentialLr) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `s`: `&ExponentialLr`

**Returns:** `bool`

*Defined at line 197*

---

## ckpt_put_cosine_lr

```fides
pub fn ckpt_put_cosine_lr(w: &mut StWriter, name: str, s: &CosineLr) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `s`: `&CosineLr`

**Returns:** `bool`

*Defined at line 207*

---

## ckpt_put_cosine_restarts

```fides
pub fn ckpt_put_cosine_restarts(w: &mut StWriter, name: str, s: &CosineRestartsLr) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `s`: `&CosineRestartsLr`

**Returns:** `bool`

*Defined at line 218*

---

## ckpt_put_linear_lr

```fides
pub fn ckpt_put_linear_lr(w: &mut StWriter, name: str, s: &LinearLr) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `s`: `&LinearLr`

**Returns:** `bool`

*Defined at line 232*

---

## ckpt_put_warmup_decay

```fides
pub fn ckpt_put_warmup_decay(w: &mut StWriter, name: str, s: &WarmupDecayLr) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `s`: `&WarmupDecayLr`

**Returns:** `bool`

*Defined at line 244*

---

## ckpt_put_one_cycle

```fides
pub fn ckpt_put_one_cycle(w: &mut StWriter, name: str, s: &OneCycleLr) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `s`: `&OneCycleLr`

**Returns:** `bool`

*Defined at line 257*

---

## ckpt_put_plateau

```fides
pub fn ckpt_put_plateau(w: &mut StWriter, name: str, s: &PlateauLr) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `s`: `&PlateauLr`

**Returns:** `bool`

*Defined at line 275*

---

## ckpt_bytes

The file's bytes (st_bytes) and writing it (st_save).

```fides
pub fn ckpt_bytes(w: &StWriter) -> Vec<i64> {
```

**Parameters:**

- `w`: `&StWriter`

**Returns:** `Vec<i64>`

*Defined at line 295*

---

## ckpt_save

```fides
pub fn ckpt_save(w: &StWriter, path: str) -> bool {
```

**Parameters:**

- `w`: `&StWriter`
- `path`: `str`

**Returns:** `bool`

*Defined at line 299*

---

## ckpt_load

A checkpoint from a file's bytes: version 1 as written here, version 0
(a safetensors file without "format") converted, anything else
refused naming its format or version.

```fides
pub fn ckpt_load(b: Vec<i64>) -> Checkpoint {
```

**Parameters:**

- `b`: `Vec<i64>`

**Returns:** `Checkpoint`

*Defined at line 314*

---

## ckpt_open

ckpt_load of a file; refused when it cannot be read.

```fides
pub fn ckpt_open(path: str) -> Checkpoint {
```

**Parameters:**

- `path`: `str`

**Returns:** `Checkpoint`

*Defined at line 340*

---

## ckpt_has_param

True when the checkpoint has the parameter.

```fides
pub fn ckpt_has_param(c: &Checkpoint, name: str) -> bool {
```

**Parameters:**

- `c`: `&Checkpoint`
- `name`: `str`

**Returns:** `bool`

*Defined at line 383*

---

## ckpt_param_names

The names of the parameters, in the file's order.

```fides
pub fn ckpt_param_names(c: &Checkpoint) -> Vec<str> {
```

**Parameters:**

- `c`: `&Checkpoint`

**Returns:** `Vec<str>`

*Defined at line 388*

---

## ckpt_param

A parameter's values (a version 0 file's tensors of any float or
integer dtype are widened to f64).

```fides
pub fn ckpt_param(c: &Checkpoint, name: str) -> Vec<f64> {
```

**Parameters:**

- `c`: `&Checkpoint`
- `name`: `str`

**Returns:** `Vec<f64>`

*Defined at line 405*

---

## ckpt_param_shape

```fides
pub fn ckpt_param_shape(c: &Checkpoint, name: str) -> Vec<i64> {
```

**Parameters:**

- `c`: `&Checkpoint`
- `name`: `str`

**Returns:** `Vec<i64>`

*Defined at line 409*

---

## ckpt_get_f64s

```fides
pub fn ckpt_get_f64s(c: &Checkpoint, name: str) -> Vec<f64> {
```

**Parameters:**

- `c`: `&Checkpoint`
- `name`: `str`

**Returns:** `Vec<f64>`

*Defined at line 413*

---

## ckpt_get_i64s

```fides
pub fn ckpt_get_i64s(c: &Checkpoint, name: str) -> Vec<i64> {
```

**Parameters:**

- `c`: `&Checkpoint`
- `name`: `str`

**Returns:** `Vec<i64>`

*Defined at line 417*

---

## ckpt_has_optimizer

True when an optimizer was saved (false for a version 0 file).

```fides
pub fn ckpt_has_optimizer(c: &Checkpoint) -> bool {
```

**Parameters:**

- `c`: `&Checkpoint`

**Returns:** `bool`

*Defined at line 422*

---

## ckpt_get_optimizer

The optimizer as it was saved (its next step is the one the saved
optimizer would have taken).

```fides
pub fn ckpt_get_optimizer(c: &Checkpoint) -> Optimizer {
```

**Parameters:**

- `c`: `&Checkpoint`

**Returns:** `Optimizer`

*Defined at line 451*

---

## ckpt_get_stream

```fides
pub fn ckpt_get_stream(c: &Checkpoint, name: str) -> SeededStream {
```

**Parameters:**

- `c`: `&Checkpoint`
- `name`: `str`

**Returns:** `SeededStream`

*Defined at line 466*

---

## ckpt_get_rng

```fides
pub fn ckpt_get_rng(c: &Checkpoint, name: str) -> RngState {
```

**Parameters:**

- `c`: `&Checkpoint`
- `name`: `str`

**Returns:** `RngState`

*Defined at line 473*

---

## ckpt_get_step_lr

```fides
pub fn ckpt_get_step_lr(c: &Checkpoint, name: str) -> StepLr {
```

**Parameters:**

- `c`: `&Checkpoint`
- `name`: `str`

**Returns:** `StepLr`

*Defined at line 488*

---

## ckpt_get_exp_lr

```fides
pub fn ckpt_get_exp_lr(c: &Checkpoint, name: str) -> ExponentialLr {
```

**Parameters:**

- `c`: `&Checkpoint`
- `name`: `str`

**Returns:** `ExponentialLr`

*Defined at line 496*

---

## ckpt_get_cosine_lr

```fides
pub fn ckpt_get_cosine_lr(c: &Checkpoint, name: str) -> CosineLr {
```

**Parameters:**

- `c`: `&Checkpoint`
- `name`: `str`

**Returns:** `CosineLr`

*Defined at line 504*

---

## ckpt_get_cosine_restarts

```fides
pub fn ckpt_get_cosine_restarts(c: &Checkpoint, name: str) -> CosineRestartsLr {
```

**Parameters:**

- `c`: `&Checkpoint`
- `name`: `str`

**Returns:** `CosineRestartsLr`

*Defined at line 512*

---

## ckpt_get_linear_lr

```fides
pub fn ckpt_get_linear_lr(c: &Checkpoint, name: str) -> LinearLr {
```

**Parameters:**

- `c`: `&Checkpoint`
- `name`: `str`

**Returns:** `LinearLr`

*Defined at line 520*

---

## ckpt_get_warmup_decay

```fides
pub fn ckpt_get_warmup_decay(c: &Checkpoint, name: str) -> WarmupDecayLr {
```

**Parameters:**

- `c`: `&Checkpoint`
- `name`: `str`

**Returns:** `WarmupDecayLr`

*Defined at line 528*

---

## ckpt_get_one_cycle

```fides
pub fn ckpt_get_one_cycle(c: &Checkpoint, name: str) -> OneCycleLr {
```

**Parameters:**

- `c`: `&Checkpoint`
- `name`: `str`

**Returns:** `OneCycleLr`

*Defined at line 536*

---

## ckpt_get_plateau

```fides
pub fn ckpt_get_plateau(c: &Checkpoint, name: str) -> PlateauLr {
```

**Parameters:**

- `c`: `&Checkpoint`
- `name`: `str`

**Returns:** `PlateauLr`

*Defined at line 544*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

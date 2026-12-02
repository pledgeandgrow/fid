[All modules](index.md)

# nn_module -- Fides Documentation

`use nn_module;` — modules with state (aiml-roadmap AI78): named
parameters and buffers, a training mode, gradients, and the state dict
with the names PyTorch gives (`fc1.weight`, `layers.0.bias`,
`bn.running_mean`). The layers are in [nn_layers](nn_layers.md), attention
in [nn_attention](nn_attention.md).

## Conventions

- **Values**: `NdVec { shape, data }`, f64 data in row-major order (the
  convention of activations.fd and losses.fd, with the shape kept beside
  the data). `nd(shape, data)` checks that the data fills the shape.
- **A module** implements `cap Module`:
  `visit(prefix, sd)` appends its own parameters and buffers named
  `prefix + name`, then each child's under `prefix + "<child>."` (torch's
  state_dict order); `load(prefix, sd)` reads the same names back
  (`sd_read`); `set_training(flag)`; `zero_grad()`. A module made of other
  modules implements the four by calling them on its children.
- **Gradients**: a layer's `forward` keeps what its `backward` needs;
  `backward(gy)` returns the gradient of its input and *adds* the
  gradients of its parameters to their `grad_*` fields, as torch's `.grad`
  accumulates until `zero_grad`. A model's `backward` calls its children's
  in reverse order (there is no tape here: AI66 is the autograd).
- **The state dict** (`StateDict`) holds, per entry, the name, the kind
  (`NN_PARAM`, `NN_BUFFER`, `NN_BUFFER_INT` for num_batches_tracked), the
  shape, the values and, for a parameter, its gradient.
- **Initialisation**: the layers' constructors draw from nn_init.fd streams
  keyed by a global seed (`nn_manual_seed(seed)`) and a counter, so the
  same seed builds the same weights on every backend. The distributions
  are torch's; the numbers are not torch's generator (load a torch state
  dict to get torch's weights).

## The functions over any module

| Function | torch |
|---|---|
| `nn_state_dict(&m) -> StateDict` | `m.state_dict()` (with the gradients) |
| `nn_load_state_dict(&mut m, &sd, strict) -> Result<i64, str>` | `m.load_state_dict(sd, strict)`: missing keys and unexpected keys (strict), size mismatches; on an error nothing is loaded and the message is torch's without the class name |
| `nn_check_state_dict(&m, &sd, strict) -> str` | the same check without loading ("" when it fits) |
| `nn_train(&mut m)`, `nn_eval(&mut m)` | `m.train()`, `m.eval()` |
| `nn_zero_grad(&mut m)` | `m.zero_grad()` (to zeros) |
| `nn_parameters(&m) -> Vec<f64>` | the parameters end to end, the vector optim.fd's `optim_step` updates |
| `nn_grads(&m) -> Vec<f64>` | their gradients, laid out the same |
| `nn_set_parameters(&mut m, &p)` | writes such a vector back (buffers unchanged) |
| `nn_named_parameters(&m)`, `nn_named_buffers(&m)` | the names |
| `nn_num_parameters(&m)` | `sum(p.numel() for p in m.parameters())` |
| `nn_param_offset(&m, name)` | where a parameter starts in `nn_parameters` (for `optim_add_group`) |

A training step:

```fides
nn_zero_grad(&mut m);
val out: NdVec = m.forward(&x);
val g: Vec<f64> = loss_sparse_cross_entropy_backward(out.data.clone(), out.shape.clone(), y.clone(), Vec::new(), -100, LOSS_MEAN, loss_one());
m.backward(&nd(out.shape.clone(), g));
var p: Vec<f64> = nn_parameters(&m);
val grads: Vec<f64> = nn_grads(&m);
optim_step(&mut opt, &mut p, &grads);
nn_set_parameters(&mut m, &p);
```

## With `layer` and `model`

`model M { fc1: Linear(4, 8), act: ReLU, fc2: Linear(8, 3); fn forward(…) }`
is a struct whose fields are built by `Linear_new(4, 8)`, `ReLU_new()`, …:
every layer of nn_layers has such a constructor. The declaration does not
write `backward` or `impl Module` (write them beside it, as
tests/ml/test_nn_module.fd does), keeps no method but `forward`, and
passes only integers and names to the constructors (`Dropout(0.5)` does
not build: `DropoutLayer(50)` takes percent). A `layer` declaration's
constructor takes all its fields, so a `layer` cannot create its own
parameters from `model`'s arguments; it is fit for a layer without
parameters (`Gain` in the test). aiml-roadmap AI78's report has the
design that lifts these limits.

## Accuracy

`tests/ml/test_nn_module.fd` (oracle `nn_module.json`, `gen_nn_module.py`)
trains two networks written with `model` (one has a `layer`) for 12 steps
from torch's initial state dict and compares with torch in float64: the
names, kinds and shapes of the state dict and of `named_parameters`, the
loss at each step, every parameter and buffer after training
(running statistics and num_batches_tracked included), the output in eval
mode, and the messages of three refused loads.

## Contents

- [nn_manual_seed](#nn_manual_seed) (function)
- [nn_seed](#nn_seed) (function)
- [nn_next_id](#nn_next_id) (function)
- [nn_next_stream](#nn_next_stream) (function)
- [NdVec](#NdVec) (struct)
- [NdVec](#NdVec) (impl)
- [nn_numel](#nn_numel) (function)
- [nd](#nd) (function)
- [nd_zeros](#nd_zeros) (function)
- [nd_empty](#nd_empty) (function)
- [nn_shape1](#nn_shape1) (function)
- [nn_shape2](#nn_shape2) (function)
- [nn_shape3](#nn_shape3) (function)
- [nn_shape4](#nn_shape4) (function)
- [nn_shape_text](#nn_shape_text) (function)
- [NN_PARAM](#NN_PARAM) (const)
- [NN_BUFFER](#NN_BUFFER) (const)
- [NN_BUFFER_INT](#NN_BUFFER_INT) (const)
- [StateDict](#StateDict) (struct)
- [sd_new](#sd_new) (function)
- [sd_len](#sd_len) (function)
- [sd_add](#sd_add) (function)
- [sd_param](#sd_param) (function)
- [sd_buffer](#sd_buffer) (function)
- [sd_buffer_int](#sd_buffer_int) (function)
- [sd_find](#sd_find) (function)
- [sd_name](#sd_name) (function)
- [sd_kind](#sd_kind) (function)
- [sd_numel](#sd_numel) (function)
- [sd_shape](#sd_shape) (function)
- [sd_data](#sd_data) (function)
- [sd_grad](#sd_grad) (function)
- [sd_get](#sd_get) (function)
- [sd_set_data](#sd_set_data) (function)
- [sd_set](#sd_set) (function)
- [sd_keys](#sd_keys) (function)
- [sd_text](#sd_text) (function)
- [sd_read](#sd_read) (function)
- [sd_read_int](#sd_read_int) (function)
- [Module](#Module) (trait)
- [nn_state_dict](#nn_state_dict) (function)
- [nn_check_state_dict](#nn_check_state_dict) (function)
- [nn_load_state_dict](#nn_load_state_dict) (function)
- [nn_train](#nn_train) (function)
- [nn_eval](#nn_eval) (function)
- [nn_zero_grad](#nn_zero_grad) (function)
- [nn_parameters](#nn_parameters) (function)
- [nn_grads](#nn_grads) (function)
- [nn_set_parameters](#nn_set_parameters) (function)
- [nn_named_parameters](#nn_named_parameters) (function)
- [nn_named_buffers](#nn_named_buffers) (function)
- [nn_num_parameters](#nn_num_parameters) (function)
- [nn_param_offset](#nn_param_offset) (function)

## nn_manual_seed

Sets the seed the layers' constructors draw from and restarts their
counter (torch.manual_seed for the initialisation).

```fides
pub fn nn_manual_seed(seed: i64) {
```

**Parameters:**

- `seed`: `i64`

*Defined at line 53*

---

## nn_seed

The seed of nn_manual_seed (0 before any call).

```fides
pub fn nn_seed() -> i64 {
```

**Returns:** `i64`

*Defined at line 59*

---

## nn_next_id

The next stream id of the constructors (the counter, then counter + 1).

```fides
pub fn nn_next_id() -> i64 {
```

**Returns:** `i64`

*Defined at line 64*

---

## nn_next_stream

The next stream of the constructors: stream (seed, nn_next_id()).

```fides
pub fn nn_next_stream() -> SeededStream {
```

**Returns:** `SeededStream`

*Defined at line 71*

---

## NdVec

A tensor of f64: its shape and its data in row-major order.

```fides
pub struct NdVec {
```

**Fields:**

| Name | Type |
|------|------|
| `shape` | `Vec<i64>` |
| `data` | `Vec<f64>` |

*Defined at line 78*

---

## NdVec

```fides
impl NdVec {
```

**Methods:**

### clone

A copy (NdVec is a value: this is `*x` for a reference).

```fides
pub fn clone(self: &NdVec) -> NdVec {
```

### numel

The number of elements.

```fides
pub fn numel(self: &NdVec) -> i64 {
```

*Defined at line 83*

---

## nn_numel

The number of elements of a shape (1 for []).

```fides
pub fn nn_numel(shape: &Vec<i64>) -> i64 {
```

**Parameters:**

- `shape`: `&Vec<i64>`

**Returns:** `i64`

*Defined at line 98*

---

## nd

An NdVec of a shape and data; panics when they disagree.

```fides
pub fn nd(shape: Vec<i64>, data: Vec<f64>) -> NdVec {
```

**Parameters:**

- `shape`: `Vec<i64>`
- `data`: `Vec<f64>`

**Returns:** `NdVec`

*Defined at line 109*

---

## nd_zeros

Zeros of a shape.

```fides
pub fn nd_zeros(shape: Vec<i64>) -> NdVec {
```

**Parameters:**

- `shape`: `Vec<i64>`

**Returns:** `NdVec`

*Defined at line 119*

---

## nd_empty

An empty NdVec (shape [0]).

```fides
pub fn nd_empty() -> NdVec {
```

**Returns:** `NdVec`

*Defined at line 127*

---

## nn_shape1

A shape of 1 to 4 dimensions.

```fides
pub fn nn_shape1(a: i64) -> Vec<i64> {
```

**Parameters:**

- `a`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 136*

---

## nn_shape2

```fides
pub fn nn_shape2(a: i64, b: i64) -> Vec<i64> {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 142*

---

## nn_shape3

```fides
pub fn nn_shape3(a: i64, b: i64, c: i64) -> Vec<i64> {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`
- `c`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 149*

---

## nn_shape4

```fides
pub fn nn_shape4(a: i64, b: i64, c: i64, d: i64) -> Vec<i64> {
```

**Parameters:**

- `a`: `i64`
- `b`: `i64`
- `c`: `i64`
- `d`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 157*

---

## nn_shape_text

A shape as text: `[2, 3]`.

```fides
pub fn nn_shape_text(shape: &Vec<i64>) -> str {
```

**Parameters:**

- `shape`: `&Vec<i64>`

**Returns:** `str`

*Defined at line 167*

---

## NN_PARAM

Kinds of the entries of a StateDict.

```fides
pub const NN_PARAM: i64 = 0;
```

*Defined at line 197*

---

## NN_BUFFER

A float buffer (running_mean, running_var).

```fides
pub const NN_BUFFER: i64 = 1;
```

*Defined at line 199*

---

## NN_BUFFER_INT

An integer buffer (num_batches_tracked), its value held exactly in an f64.

```fides
pub const NN_BUFFER_INT: i64 = 2;
```

*Defined at line 201*

---

## StateDict

The named tensors of a module, in torch's state_dict order. Entry i
is `names[i]`, of kind `kinds[i]`, its shape `dims[dim_at[i] ..
dim_at[i + 1]]`, its values `data[at[i] .. at[i + 1]]` and, for a
parameter, its gradient `grads[at[i] .. at[i + 1]]` (zeros for a buffer).

```fides
pub struct StateDict {
```

**Fields:**

| Name | Type |
|------|------|
| `names` | `Vec<str>` |
| `kinds` | `Vec<i64>` |
| `at` | `Vec<i64>` |
| `dims` | `Vec<i64>` |
| `dim_at` | `Vec<i64>` |
| `data` | `Vec<f64>` |
| `grads` | `Vec<f64>` |

*Defined at line 207*

---

## sd_new

An empty state dict.

```fides
pub fn sd_new() -> StateDict {
```

**Returns:** `StateDict`

*Defined at line 218*

---

## sd_len

The number of entries.

```fides
pub fn sd_len(sd: &StateDict) -> i64 {
```

**Parameters:**

- `sd`: `&StateDict`

**Returns:** `i64`

*Defined at line 229*

---

## sd_add

Appends an entry. `grad` may be empty (zeros); otherwise it has the
size of `data`. Panics when data does not fill the shape.

```fides
pub fn sd_add(sd: &mut StateDict, name: str, kind: i64, shape: &Vec<i64>, data: &Vec<f64>, grad: &Vec<f64>) {
```

**Parameters:**

- `sd`: `&mut StateDict`
- `name`: `str`
- `kind`: `i64`
- `shape`: `&Vec<i64>`
- `data`: `&Vec<f64>`
- `grad`: `&Vec<f64>`

*Defined at line 235*

---

## sd_param

A parameter entry with its gradient.

```fides
pub fn sd_param(sd: &mut StateDict, name: str, shape: &Vec<i64>, data: &Vec<f64>, grad: &Vec<f64>) {
```

**Parameters:**

- `sd`: `&mut StateDict`
- `name`: `str`
- `shape`: `&Vec<i64>`
- `data`: `&Vec<f64>`
- `grad`: `&Vec<f64>`

*Defined at line 262*

---

## sd_buffer

A float buffer entry.

```fides
pub fn sd_buffer(sd: &mut StateDict, name: str, shape: &Vec<i64>, data: &Vec<f64>) {
```

**Parameters:**

- `sd`: `&mut StateDict`
- `name`: `str`
- `shape`: `&Vec<i64>`
- `data`: `&Vec<f64>`

*Defined at line 267*

---

## sd_buffer_int

An integer buffer entry of shape [] (torch's 0-d int64 tensor).

```fides
pub fn sd_buffer_int(sd: &mut StateDict, name: str, value: i64) {
```

**Parameters:**

- `sd`: `&mut StateDict`
- `name`: `str`
- `value`: `i64`

*Defined at line 273*

---

## sd_find

The index of the entry `name`, -1 when there is none.

```fides
pub fn sd_find(sd: &StateDict, name: str) -> i64 {
```

**Parameters:**

- `sd`: `&StateDict`
- `name`: `str`

**Returns:** `i64`

*Defined at line 282*

---

## sd_name

The name of entry i.

```fides
pub fn sd_name(sd: &StateDict, i: i64) -> str {
```

**Parameters:**

- `sd`: `&StateDict`
- `i`: `i64`

**Returns:** `str`

*Defined at line 294*

---

## sd_kind

The kind of entry i (NN_PARAM, NN_BUFFER, NN_BUFFER_INT).

```fides
pub fn sd_kind(sd: &StateDict, i: i64) -> i64 {
```

**Parameters:**

- `sd`: `&StateDict`
- `i`: `i64`

**Returns:** `i64`

*Defined at line 299*

---

## sd_numel

The number of values of entry i.

```fides
pub fn sd_numel(sd: &StateDict, i: i64) -> i64 {
```

**Parameters:**

- `sd`: `&StateDict`
- `i`: `i64`

**Returns:** `i64`

*Defined at line 304*

---

## sd_shape

The shape of entry i.

```fides
pub fn sd_shape(sd: &StateDict, i: i64) -> Vec<i64> {
```

**Parameters:**

- `sd`: `&StateDict`
- `i`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 309*

---

## sd_data

The values of entry i.

```fides
pub fn sd_data(sd: &StateDict, i: i64) -> Vec<f64> {
```

**Parameters:**

- `sd`: `&StateDict`
- `i`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 320*

---

## sd_grad

The gradient of entry i (zeros for a buffer).

```fides
pub fn sd_grad(sd: &StateDict, i: i64) -> Vec<f64> {
```

**Parameters:**

- `sd`: `&StateDict`
- `i`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 331*

---

## sd_get

The values of the entry `name` (empty when there is none).

```fides
pub fn sd_get(sd: &StateDict, name: str) -> Vec<f64> {
```

**Parameters:**

- `sd`: `&StateDict`
- `name`: `str`

**Returns:** `Vec<f64>`

*Defined at line 342*

---

## sd_set_data

Replaces the values of entry i (the same number of values).

```fides
pub fn sd_set_data(sd: &mut StateDict, i: i64, data: &Vec<f64>) {
```

**Parameters:**

- `sd`: `&mut StateDict`
- `i`: `i64`
- `data`: `&Vec<f64>`

*Defined at line 351*

---

## sd_set

Replaces the values of the entry `name`; false when there is none.

```fides
pub fn sd_set(sd: &mut StateDict, name: str, data: &Vec<f64>) -> bool {
```

**Parameters:**

- `sd`: `&mut StateDict`
- `name`: `str`
- `data`: `&Vec<f64>`

**Returns:** `bool`

*Defined at line 364*

---

## sd_keys

The names, in order.

```fides
pub fn sd_keys(sd: &StateDict) -> Vec<str> {
```

**Parameters:**

- `sd`: `&StateDict`

**Returns:** `Vec<str>`

*Defined at line 374*

---

## sd_text

One line per entry: `fc1.weight [8, 4]` (and ` buffer` / ` int buffer`).

```fides
pub fn sd_text(sd: &StateDict) -> str {
```

**Parameters:**

- `sd`: `&StateDict`

**Returns:** `str`

*Defined at line 379*

---

## sd_read

For a module's `load`: when `sd` has `name` with the shape `shape`,
its values; otherwise `cur` unchanged (a key nn_load_state_dict let
through as missing, strict = false).

```fides
pub fn sd_read(sd: &StateDict, name: str, shape: &Vec<i64>, cur: &Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `sd`: `&StateDict`
- `name`: `str`
- `shape`: `&Vec<i64>`
- `cur`: `&Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 400*

---

## sd_read_int

For a module's `load`: an integer buffer's value, or `cur`.

```fides
pub fn sd_read_int(sd: &StateDict, name: str, cur: i64) -> i64 {
```

**Parameters:**

- `sd`: `&StateDict`
- `name`: `str`
- `cur`: `i64`

**Returns:** `i64`

*Defined at line 413*

---

## Module

A module: named parameters and buffers, a training mode, gradients.
`visit` appends the module's own entries named `prefix + name`, then
each child's under `prefix + "<child>."`; `load` reads the same names
back (with sd_read); `set_training` sets the mode of the module and its
children; `zero_grad` clears the gradients.

```fides
pub cap Module {
```

*Defined at line 428*

---

## nn_state_dict

The state dict of a module: its parameters and buffers by name (with
the parameters' gradients).

```fides
pub fn nn_state_dict<M: Module>(m: &M) -> StateDict {
```

**Parameters:**

- `m`: `&M`

**Returns:** `StateDict`

*Defined at line 437*

---

## nn_check_state_dict

The check of nn_load_state_dict, without loading: "" when `sd` fits
the module, else torch's message without its class name ("Error(s) in
loading state_dict:", then the missing keys and the unexpected keys
when strict, then the size mismatches, each after "\n\t").

```fides
pub fn nn_check_state_dict<M: Module>(m: &M, sd: &StateDict, strict: bool) -> str {
```

**Parameters:**

- `m`: `&M`
- `sd`: `&StateDict`
- `strict`: `bool`

**Returns:** `str`

*Defined at line 460*

---

## nn_load_state_dict

Loads a state dict into a module by name (torch's load_state_dict).
Strict: every key of the module must be in `sd` and no other. Either
way a shape that differs is an error. On an error nothing is loaded
and the message is torch's; on success the number of entries loaded.

```fides
pub fn nn_load_state_dict<M: Module>(m: &mut M, sd: &StateDict, strict: bool) -> Result<i64, str> {
```

**Parameters:**

- `m`: `&mut M`
- `sd`: `&StateDict`
- `strict`: `bool`

**Returns:** `Result<i64, str>`

*Defined at line 505*

---

## nn_train

Training mode (dropout drops, batch norm uses the batch's statistics).

```fides
pub fn nn_train<M: Module>(m: &mut M) {
```

**Parameters:**

- `m`: `&mut M`

*Defined at line 524*

---

## nn_eval

Evaluation mode (dropout is the identity, batch norm uses its running
statistics).

```fides
pub fn nn_eval<M: Module>(m: &mut M) {
```

**Parameters:**

- `m`: `&mut M`

*Defined at line 530*

---

## nn_zero_grad

Sets every gradient to zero.

```fides
pub fn nn_zero_grad<M: Module>(m: &mut M) {
```

**Parameters:**

- `m`: `&mut M`

*Defined at line 535*

---

## nn_parameters

The parameters (not the buffers), end to end in state_dict order: the
vector optim.fd's optim_step updates.

```fides
pub fn nn_parameters<M: Module>(m: &M) -> Vec<f64> {
```

**Parameters:**

- `m`: `&M`

**Returns:** `Vec<f64>`

*Defined at line 541*

---

## nn_grads

The parameters' gradients, laid out as nn_parameters.

```fides
pub fn nn_grads<M: Module>(m: &M) -> Vec<f64> {
```

**Parameters:**

- `m`: `&M`

**Returns:** `Vec<f64>`

*Defined at line 559*

---

## nn_set_parameters

Writes a parameter vector (laid out as nn_parameters) back into the
module; the buffers are unchanged.

```fides
pub fn nn_set_parameters<M: Module>(m: &mut M, p: &Vec<f64>) {
```

**Parameters:**

- `m`: `&mut M`
- `p`: `&Vec<f64>`

*Defined at line 578*

---

## nn_named_parameters

The names of the parameters, in order (torch's named_parameters).

```fides
pub fn nn_named_parameters<M: Module>(m: &M) -> Vec<str> {
```

**Parameters:**

- `m`: `&M`

**Returns:** `Vec<str>`

*Defined at line 603*

---

## nn_named_buffers

The names of the buffers, in order (torch's named_buffers).

```fides
pub fn nn_named_buffers<M: Module>(m: &M) -> Vec<str> {
```

**Parameters:**

- `m`: `&M`

**Returns:** `Vec<str>`

*Defined at line 617*

---

## nn_num_parameters

The number of parameter values.

```fides
pub fn nn_num_parameters<M: Module>(m: &M) -> i64 {
```

**Parameters:**

- `m`: `&M`

**Returns:** `i64`

*Defined at line 631*

---

## nn_param_offset

Where the parameter `name` starts in nn_parameters (-1 when the module
has no such parameter): for optim_add_group.

```fides
pub fn nn_param_offset<M: Module>(m: &M, name: str) -> i64 {
```

**Parameters:**

- `m`: `&M`
- `name`: `str`

**Returns:** `i64`

*Defined at line 637*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

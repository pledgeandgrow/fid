[All modules](index.md)

# nn_layers -- Fides Documentation

`use nn_layers;` — torch.nn's layers as modules of
[nn_module](nn_module.md) (aiml-roadmap AI79), each with its forward pass,
its backward pass and torch's state-dict names.

## Conventions

- `forward(&mut self, x: &NdVec) -> NdVec` keeps what the backward pass
  needs; `backward(&mut self, gy: &NdVec) -> NdVec` returns the input's
  gradient and adds the parameters' gradients to their `grad_*` fields.
- Every layer has a constructor `<Layer>_new(...)` of integers with
  torch's defaults (the form a `model` declaration calls) and a full one
  in lower case.
- Shapes are torch's (batch first, channels at axis 1).
- Initialisation: Linear and Conv weights and biases U(-1/sqrt(fan_in),
  1/sqrt(fan_in)) (torch's kaiming_uniform with a = sqrt(5)), Embedding
  N(0, 1) with the padding row zero, norms' weights 1 and biases 0, from
  nn_module's seeded streams.

## The layers

| Layer | Constructors | Input | State dict |
|---|---|---|---|
| `Linear` | `Linear_new(in, out)`, `linear(in, out, bias)` | [..., in] | weight [out, in], bias [out] |
| `Embedding` | `Embedding_new(num, dim)`, `embedding(num, dim, padding_idx)` | indices: integral f64 (`forward`) or Vec<i64> (`forward_idx`) | weight [num, dim] |
| `Conv1d` | `Conv1d_new(in, out, k)`, `conv1d(in, out, k, stride, padding, dilation, groups, bias)` | [N, C, L] | weight [out, in/groups, k], bias |
| `Conv2d` | `Conv2d_new(in, out, k)`, `conv2d(in, out, kh, kw, sh, sw, ph, pw, dh, dw, groups, bias)` | [N, C, H, W] | weight [out, in/groups, kh, kw], bias |
| `MaxPool1d`, `MaxPool2d` | `MaxPool1d_new(k)`, `max_pool1d(k, stride, padding, dilation, ceil_mode)`; `max_pool2d(...)` per axis | [N, C, L], [N, C, H, W] | — |
| `AvgPool1d`, `AvgPool2d` | `AvgPool1d_new(k)`, `avg_pool1d(k, stride, padding, ceil_mode, count_include_pad)`; `avg_pool2d(...)` | [N, C, L], [N, C, H, W] | — |
| `BatchNorm1d`, `BatchNorm2d` | `BatchNorm1d_new(c)`, `batch_norm1d(c, eps, momentum, affine, track_running_stats)` (momentum < 0: None, the cumulative average) | [N, C] or [N, C, L]; [N, C, H, W] | weight, bias, running_mean, running_var, num_batches_tracked |
| `LayerNorm` | `LayerNorm_new(d)`, `layer_norm(normalized_shape, eps, elementwise_affine, bias)` | [..., *normalized_shape] | weight, bias |
| `RMSNorm` | `RMSNorm_new(d)`, `rms_norm(normalized_shape, eps (< 0: None), elementwise_affine)` | [..., *normalized_shape] | weight |
| `DropoutLayer` | `dropout_layer(p)`, `DropoutLayer_new(percent)` | any | — (masks from nn_reg.fd's stream) |
| `Flatten` | `Flatten_new()`, `flatten_layer(start_dim, end_dim)` | any | — |
| `Activation` | `activation(ACT_*, param)`, `Activation_new(ACT_*)` | any (softmax: last axis) | — |
| `ReLU`, `Tanh`, `Sigmoid`, `GELU`, `SiLU` | `ReLU_new()`, ... | any | — |
| `Sequential` | `Sequential_new()`, then `.add(Layer::Lin(...))` | the first layer's | `0.weight`, `1.running_mean`, ... |

BatchNorm: in training mode (or without running statistics) it normalizes
with the batch's mean and biased variance and updates
`running_mean`/`running_var` (unbiased variance) with `momentum`, and
`num_batches_tracked`; in eval mode it uses the running statistics. Its
backward is the batch-statistics gradient in training mode and the affine
map's in eval mode.

`Layer` is the enum a `Sequential` holds (`Lin`, `Emb`, `C1`, `C2`,
`MaxP1`, `MaxP2`, `AvgP1`, `AvgP2`, `Bn1`, `Bn2`, `Ln`, `Rms`, `Drop`,
`Flat`, `Act`); it has `forward`, `backward` and `impl Module` itself.

Not here: Conv's fast path (AI22: these are direct loops), padding='same'
and padding modes other than zeros, return_indices, divisor_override,
Embedding's max_norm and sparse gradients, a Sequential inside a
Sequential. Dropout's masks are not torch's random numbers (the same
distribution): the test checks it against torch in eval mode and at p = 0.

## Accuracy

`tests/ml/test_nn_<family>.fd` (oracles `nn_<family>.json`, `gen_nn.py`,
the shared checks in `tests/ml/nn_check.fd`) compare every layer with
torch.nn in float64: for each case the state dict's names, kinds and
shapes, a strict load of torch's state dict, the output, the input's
gradient, the parameters' gradients (torch.autograd) and the buffers after
the step, within an absolute 1e-5.

## Contents

- [Linear](#Linear) (struct)
- [linear](#linear) (function)
- [Linear_new](#Linear_new) (function)
- [Linear](#Linear) (impl)
- [Module](#Module) (impl)
- [Embedding](#Embedding) (struct)
- [embedding](#embedding) (function)
- [Embedding_new](#Embedding_new) (function)
- [Embedding](#Embedding) (impl)
- [Module](#Module) (impl)
- [ConvCore](#ConvCore) (struct)
- [ConvCore](#ConvCore) (impl)
- [Conv1d](#Conv1d) (struct)
- [conv1d](#conv1d) (function)
- [Conv1d_new](#Conv1d_new) (function)
- [Conv1d](#Conv1d) (impl)
- [Module](#Module) (impl)
- [Conv2d](#Conv2d) (struct)
- [conv2d](#conv2d) (function)
- [Conv2d_new](#Conv2d_new) (function)
- [Conv2d](#Conv2d) (impl)
- [Module](#Module) (impl)
- [POOL_MAX](#POOL_MAX) (const)
- [POOL_AVG](#POOL_AVG) (const)
- [PoolCore](#PoolCore) (struct)
- [PoolCore](#PoolCore) (impl)
- [MaxPool1d](#MaxPool1d) (struct)
- [max_pool1d](#max_pool1d) (function)
- [MaxPool1d_new](#MaxPool1d_new) (function)
- [MaxPool1d](#MaxPool1d) (impl)
- [MaxPool2d](#MaxPool2d) (struct)
- [max_pool2d](#max_pool2d) (function)
- [MaxPool2d_new](#MaxPool2d_new) (function)
- [MaxPool2d](#MaxPool2d) (impl)
- [AvgPool1d](#AvgPool1d) (struct)
- [avg_pool1d](#avg_pool1d) (function)
- [AvgPool1d_new](#AvgPool1d_new) (function)
- [AvgPool1d](#AvgPool1d) (impl)
- [AvgPool2d](#AvgPool2d) (struct)
- [avg_pool2d](#avg_pool2d) (function)
- [AvgPool2d_new](#AvgPool2d_new) (function)
- [AvgPool2d](#AvgPool2d) (impl)
- [Module](#Module) (impl)
- [Module](#Module) (impl)
- [Module](#Module) (impl)
- [Module](#Module) (impl)
- [BnCore](#BnCore) (struct)
- [BnCore](#BnCore) (impl)
- [BatchNorm1d](#BatchNorm1d) (struct)
- [batch_norm1d](#batch_norm1d) (function)
- [BatchNorm1d_new](#BatchNorm1d_new) (function)
- [BatchNorm1d](#BatchNorm1d) (impl)
- [Module](#Module) (impl)
- [BatchNorm2d](#BatchNorm2d) (struct)
- [batch_norm2d](#batch_norm2d) (function)
- [BatchNorm2d_new](#BatchNorm2d_new) (function)
- [BatchNorm2d](#BatchNorm2d) (impl)
- [Module](#Module) (impl)
- [LayerNorm](#LayerNorm) (struct)
- [layer_norm](#layer_norm) (function)
- [LayerNorm_new](#LayerNorm_new) (function)
- [LayerNorm](#LayerNorm) (impl)
- [Module](#Module) (impl)
- [RMS_EPS_DEFAULT](#RMS_EPS_DEFAULT) (const)
- [RMSNorm](#RMSNorm) (struct)
- [rms_norm](#rms_norm) (function)
- [RMSNorm_new](#RMSNorm_new) (function)
- [RMSNorm](#RMSNorm) (impl)
- [Module](#Module) (impl)
- [DropoutLayer](#DropoutLayer) (struct)
- [dropout_layer](#dropout_layer) (function)
- [DropoutLayer_new](#DropoutLayer_new) (function)
- [DropoutLayer](#DropoutLayer) (impl)
- [Module](#Module) (impl)
- [Flatten](#Flatten) (struct)
- [flatten_layer](#flatten_layer) (function)
- [Flatten_new](#Flatten_new) (function)
- [flatten_shape](#flatten_shape) (function)
- [Flatten](#Flatten) (impl)
- [Module](#Module) (impl)
- [ACT_RELU](#ACT_RELU) (const)
- [ACT_TANH](#ACT_TANH) (const)
- [ACT_SIGMOID](#ACT_SIGMOID) (const)
- [ACT_GELU](#ACT_GELU) (const)
- [ACT_GELU_TANH](#ACT_GELU_TANH) (const)
- [ACT_SILU](#ACT_SILU) (const)
- [ACT_LEAKY_RELU](#ACT_LEAKY_RELU) (const)
- [ACT_ELU](#ACT_ELU) (const)
- [ACT_MISH](#ACT_MISH) (const)
- [ACT_SOFTMAX](#ACT_SOFTMAX) (const)
- [ACT_LOG_SOFTMAX](#ACT_LOG_SOFTMAX) (const)
- [Activation](#Activation) (struct)
- [activation](#activation) (function)
- [Activation_new](#Activation_new) (function)
- [Activation](#Activation) (impl)
- [Module](#Module) (impl)
- [ReLU](#ReLU) (struct)
- [ReLU_new](#ReLU_new) (function)
- [ReLU](#ReLU) (impl)
- [Module](#Module) (impl)
- [Tanh](#Tanh) (struct)
- [Tanh_new](#Tanh_new) (function)
- [Tanh](#Tanh) (impl)
- [Module](#Module) (impl)
- [Sigmoid](#Sigmoid) (struct)
- [Sigmoid_new](#Sigmoid_new) (function)
- [Sigmoid](#Sigmoid) (impl)
- [Module](#Module) (impl)
- [GELU](#GELU) (struct)
- [GELU_new](#GELU_new) (function)
- [GELU](#GELU) (impl)
- [Module](#Module) (impl)
- [SiLU](#SiLU) (struct)
- [SiLU_new](#SiLU_new) (function)
- [SiLU](#SiLU) (impl)
- [Module](#Module) (impl)
- [Layer](#Layer) (enum)
- [Sequential](#Sequential) (struct)
- [Sequential_new](#Sequential_new) (function)
- [Layer](#Layer) (impl)
- [Module](#Module) (impl)
- [Sequential](#Sequential) (impl)
- [Module](#Module) (impl)

## Linear

y = x W^T + b over the last axis: weight [out, in], bias [out].

```fides
pub struct Linear {
```

**Fields:**

| Name | Type |
|------|------|
| `in_features` | `i64` |
| `out_features` | `i64` |
| `has_bias` | `bool` |
| `weight` | `Vec<f64>` |
| `bias` | `Vec<f64>` |
| `grad_weight` | `Vec<f64>` |
| `grad_bias` | `Vec<f64>` |
| `training` | `bool` |
| `x` | `NdVec` |

*Defined at line 110*

---

## linear

A Linear layer (torch.nn.Linear(in, out, bias)).

```fides
pub fn linear(in_features: i64, out_features: i64, bias: bool) -> Linear {
```

**Parameters:**

- `in_features`: `i64`
- `out_features`: `i64`
- `bias`: `bool`

**Returns:** `Linear`

*Defined at line 124*

---

## Linear_new

Linear(in, out) with a bias.

```fides
pub fn Linear_new(in_features: i64, out_features: i64) -> Linear {
```

**Parameters:**

- `in_features`: `i64`
- `out_features`: `i64`

**Returns:** `Linear`

*Defined at line 138*

---

## Linear

```fides
impl Linear {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut Linear, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut Linear, gy: &NdVec) -> NdVec {
```

*Defined at line 142*

---

## Module

```fides
impl Module for Linear {
```

**Methods:**

### visit

```fides
pub fn visit(self: &Linear, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut Linear, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut Linear, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut Linear) {
```

*Defined at line 205*

---

## Embedding

A lookup table: weight [num_embeddings, embedding_dim]; row
`padding_idx` (when >= 0) starts at zero and gets no gradient.

```fides
pub struct Embedding {
```

**Fields:**

| Name | Type |
|------|------|
| `num_embeddings` | `i64` |
| `embedding_dim` | `i64` |
| `padding_idx` | `i64` |
| `weight` | `Vec<f64>` |
| `grad_weight` | `Vec<f64>` |
| `training` | `bool` |
| `idx` | `Vec<i64>` |
| `idx_shape` | `Vec<i64>` |

*Defined at line 235*

---

## embedding

An Embedding (torch.nn.Embedding(num, dim, padding_idx); -1: none).

```fides
pub fn embedding(num_embeddings: i64, embedding_dim: i64, padding_idx: i64) -> Embedding {
```

**Parameters:**

- `num_embeddings`: `i64`
- `embedding_dim`: `i64`
- `padding_idx`: `i64`

**Returns:** `Embedding`

*Defined at line 247*

---

## Embedding_new

Embedding(num, dim) without a padding index.

```fides
pub fn Embedding_new(num_embeddings: i64, embedding_dim: i64) -> Embedding {
```

**Parameters:**

- `num_embeddings`: `i64`
- `embedding_dim`: `i64`

**Returns:** `Embedding`

*Defined at line 267*

---

## Embedding

```fides
impl Embedding {
```

**Methods:**

### forward_idx

The rows of the indices `idx` (of shape `shape`): [..., dim].

```fides
pub fn forward_idx(self: &mut Embedding, idx: &Vec<i64>, shape: &Vec<i64>) -> NdVec {
```

### forward

The same, the indices given as integral f64 values.

```fides
pub fn forward(self: &mut Embedding, x: &NdVec) -> NdVec {
```

### backward

Adds gy's rows to the rows of the weight they came from (not the
padding row); the indices have no gradient (zeros).

```fides
pub fn backward(self: &mut Embedding, gy: &NdVec) -> NdVec {
```

*Defined at line 271*

---

## Module

```fides
impl Module for Embedding {
```

**Methods:**

### visit

```fides
pub fn visit(self: &Embedding, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut Embedding, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut Embedding, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut Embedding) {
```

*Defined at line 332*

---

## ConvCore

The convolution both Conv1d and Conv2d run: input [N, C, H, W],
weight [out, C / groups, kh, kw] (Conv1d: H = kh = 1).

```fides
pub struct ConvCore {
```

**Fields:**

| Name | Type |
|------|------|
| `in_channels` | `i64` |
| `out_channels` | `i64` |
| `kh` | `i64` |
| `kw` | `i64` |
| `sh` | `i64` |
| `sw` | `i64` |
| `ph` | `i64` |
| `pw` | `i64` |
| `dh` | `i64` |
| `dw` | `i64` |
| `groups` | `i64` |
| `has_bias` | `bool` |
| `weight` | `Vec<f64>` |
| `bias` | `Vec<f64>` |
| `grad_weight` | `Vec<f64>` |
| `grad_bias` | `Vec<f64>` |
| `training` | `bool` |
| `x` | `NdVec` |
| `oh` | `i64` |
| `ow` | `i64` |

*Defined at line 353*

---

## ConvCore

```fides
impl ConvCore {
```

**Methods:**

### run

```fides
pub fn run(self: &mut ConvCore, x4: &NdVec) -> NdVec {
```

### back

```fides
pub fn back(self: &mut ConvCore, gy: &Vec<f64>) -> Vec<f64> {
```

### zero

```fides
pub fn zero(self: &mut ConvCore) {
```

*Defined at line 403*

---

## Conv1d

A 1-d convolution over [N, C, L] (torch.nn.Conv1d): weight [out, in /
groups, k], bias [out].

```fides
pub struct Conv1d {
```

**Fields:**

| Name | Type |
|------|------|
| `core` | `ConvCore` |

*Defined at line 539*

---

## conv1d

Conv1d(in, out, kernel, stride, padding, dilation, groups, bias).

```fides
pub fn conv1d(cin: i64, cout: i64, k: i64, stride: i64, padding: i64, dilation: i64, groups: i64, bias: bool) -> Conv1d {
```

**Parameters:**

- `cin`: `i64`
- `cout`: `i64`
- `k`: `i64`
- `stride`: `i64`
- `padding`: `i64`
- `dilation`: `i64`
- `groups`: `i64`
- `bias`: `bool`

**Returns:** `Conv1d`

*Defined at line 544*

---

## Conv1d_new

Conv1d(in, out, kernel): stride 1, no padding, a bias.

```fides
pub fn Conv1d_new(cin: i64, cout: i64, k: i64) -> Conv1d {
```

**Parameters:**

- `cin`: `i64`
- `cout`: `i64`
- `k`: `i64`

**Returns:** `Conv1d`

*Defined at line 551*

---

## Conv1d

```fides
impl Conv1d {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut Conv1d, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut Conv1d, gy: &NdVec) -> NdVec {
```

*Defined at line 555*

---

## Module

```fides
impl Module for Conv1d {
```

**Methods:**

### visit

```fides
pub fn visit(self: &Conv1d, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut Conv1d, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut Conv1d, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut Conv1d) {
```

*Defined at line 577*

---

## Conv2d

A 2-d convolution over [N, C, H, W] (torch.nn.Conv2d): weight [out,
in / groups, kh, kw], bias [out].

```fides
pub struct Conv2d {
```

**Fields:**

| Name | Type |
|------|------|
| `core` | `ConvCore` |

*Defined at line 604*

---

## conv2d

Conv2d with every argument (kernel, stride, padding, dilation per axis).

```fides
pub fn conv2d(cin: i64, cout: i64, kh: i64, kw: i64, sh: i64, sw: i64, ph: i64, pw: i64, dh: i64, dw: i64, groups: i64, bias: bool) -> Conv2d {
```

**Parameters:**

- `cin`: `i64`
- `cout`: `i64`
- `kh`: `i64`
- `kw`: `i64`
- `sh`: `i64`
- `sw`: `i64`
- `ph`: `i64`
- `pw`: `i64`
- `dh`: `i64`
- `dw`: `i64`
- `groups`: `i64`
- `bias`: `bool`

**Returns:** `Conv2d`

*Defined at line 609*

---

## Conv2d_new

Conv2d(in, out, k): a k x k kernel, stride 1, no padding, a bias.

```fides
pub fn Conv2d_new(cin: i64, cout: i64, k: i64) -> Conv2d {
```

**Parameters:**

- `cin`: `i64`
- `cout`: `i64`
- `k`: `i64`

**Returns:** `Conv2d`

*Defined at line 616*

---

## Conv2d

```fides
impl Conv2d {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut Conv2d, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut Conv2d, gy: &NdVec) -> NdVec {
```

*Defined at line 620*

---

## Module

```fides
impl Module for Conv2d {
```

**Methods:**

### visit

```fides
pub fn visit(self: &Conv2d, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut Conv2d, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut Conv2d, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut Conv2d) {
```

*Defined at line 635*

---

## POOL_MAX

Pooling kinds (PoolCore.kind).

```fides
pub const POOL_MAX: i64 = 0;
```

*Defined at line 663*

---

## POOL_AVG

```fides
pub const POOL_AVG: i64 = 1;
```

*Defined at line 664*

---

## PoolCore

The pooling the four pool layers run, over [N, C, H, W].

```fides
pub struct PoolCore {
```

**Fields:**

| Name | Type |
|------|------|
| `kind` | `i64` |
| `kh` | `i64` |
| `kw` | `i64` |
| `sh` | `i64` |
| `sw` | `i64` |
| `ph` | `i64` |
| `pw` | `i64` |
| `dh` | `i64` |
| `dw` | `i64` |
| `ceil_mode` | `bool` |
| `count_include_pad` | `bool` |
| `training` | `bool` |
| `in_shape` | `Vec<i64>` |
| `oh` | `i64` |
| `ow` | `i64` |
| `argmax` | `Vec<i64>` |

*Defined at line 667*

---

## PoolCore

```fides
impl PoolCore {
```

**Methods:**

### run

```fides
pub fn run(self: &mut PoolCore, x4: &NdVec) -> NdVec {
```

### back

```fides
pub fn back(self: &PoolCore, gy: &Vec<f64>) -> Vec<f64> {
```

*Defined at line 712*

---

## MaxPool1d

torch.nn.MaxPool1d over [N, C, L].

```fides
pub struct MaxPool1d {
```

**Fields:**

| Name | Type |
|------|------|
| `core` | `PoolCore` |

*Defined at line 924*

---

## max_pool1d

MaxPool1d(kernel, stride, padding, dilation, ceil_mode); stride 0 is the kernel.

```fides
pub fn max_pool1d(k: i64, stride: i64, padding: i64, dilation: i64, ceil_mode: bool) -> MaxPool1d {
```

**Parameters:**

- `k`: `i64`
- `stride`: `i64`
- `padding`: `i64`
- `dilation`: `i64`
- `ceil_mode`: `bool`

**Returns:** `MaxPool1d`

*Defined at line 929*

---

## MaxPool1d_new

MaxPool1d(kernel): the stride is the kernel.

```fides
pub fn MaxPool1d_new(k: i64) -> MaxPool1d {
```

**Parameters:**

- `k`: `i64`

**Returns:** `MaxPool1d`

*Defined at line 940*

---

## MaxPool1d

```fides
impl MaxPool1d {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut MaxPool1d, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut MaxPool1d, gy: &NdVec) -> NdVec {
```

*Defined at line 944*

---

## MaxPool2d

torch.nn.MaxPool2d over [N, C, H, W].

```fides
pub struct MaxPool2d {
```

**Fields:**

| Name | Type |
|------|------|
| `core` | `PoolCore` |

*Defined at line 954*

---

## max_pool2d

MaxPool2d with every argument per axis; a stride of 0 is the kernel.

```fides
pub fn max_pool2d(kh: i64, kw: i64, sh: i64, sw: i64, ph: i64, pw: i64, dh: i64, dw: i64, ceil_mode: bool) -> MaxPool2d {
```

**Parameters:**

- `kh`: `i64`
- `kw`: `i64`
- `sh`: `i64`
- `sw`: `i64`
- `ph`: `i64`
- `pw`: `i64`
- `dh`: `i64`
- `dw`: `i64`
- `ceil_mode`: `bool`

**Returns:** `MaxPool2d`

*Defined at line 959*

---

## MaxPool2d_new

MaxPool2d(k): a k x k window, stride k.

```fides
pub fn MaxPool2d_new(k: i64) -> MaxPool2d {
```

**Parameters:**

- `k`: `i64`

**Returns:** `MaxPool2d`

*Defined at line 974*

---

## MaxPool2d

```fides
impl MaxPool2d {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut MaxPool2d, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut MaxPool2d, gy: &NdVec) -> NdVec {
```

*Defined at line 978*

---

## AvgPool1d

torch.nn.AvgPool1d over [N, C, L].

```fides
pub struct AvgPool1d {
```

**Fields:**

| Name | Type |
|------|------|
| `core` | `PoolCore` |

*Defined at line 988*

---

## avg_pool1d

AvgPool1d(kernel, stride, padding, ceil_mode, count_include_pad); stride 0 is the kernel.

```fides
pub fn avg_pool1d(k: i64, stride: i64, padding: i64, ceil_mode: bool, count_include_pad: bool) -> AvgPool1d {
```

**Parameters:**

- `k`: `i64`
- `stride`: `i64`
- `padding`: `i64`
- `ceil_mode`: `bool`
- `count_include_pad`: `bool`

**Returns:** `AvgPool1d`

*Defined at line 993*

---

## AvgPool1d_new

AvgPool1d(kernel): stride the kernel, padding counted.

```fides
pub fn AvgPool1d_new(k: i64) -> AvgPool1d {
```

**Parameters:**

- `k`: `i64`

**Returns:** `AvgPool1d`

*Defined at line 1004*

---

## AvgPool1d

```fides
impl AvgPool1d {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut AvgPool1d, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut AvgPool1d, gy: &NdVec) -> NdVec {
```

*Defined at line 1008*

---

## AvgPool2d

torch.nn.AvgPool2d over [N, C, H, W].

```fides
pub struct AvgPool2d {
```

**Fields:**

| Name | Type |
|------|------|
| `core` | `PoolCore` |

*Defined at line 1018*

---

## avg_pool2d

AvgPool2d with every argument per axis; a stride of 0 is the kernel.

```fides
pub fn avg_pool2d(kh: i64, kw: i64, sh: i64, sw: i64, ph: i64, pw: i64, ceil_mode: bool, count_include_pad: bool) -> AvgPool2d {
```

**Parameters:**

- `kh`: `i64`
- `kw`: `i64`
- `sh`: `i64`
- `sw`: `i64`
- `ph`: `i64`
- `pw`: `i64`
- `ceil_mode`: `bool`
- `count_include_pad`: `bool`

**Returns:** `AvgPool2d`

*Defined at line 1023*

---

## AvgPool2d_new

AvgPool2d(k): a k x k window, stride k.

```fides
pub fn AvgPool2d_new(k: i64) -> AvgPool2d {
```

**Parameters:**

- `k`: `i64`

**Returns:** `AvgPool2d`

*Defined at line 1038*

---

## AvgPool2d

```fides
impl AvgPool2d {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut AvgPool2d, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut AvgPool2d, gy: &NdVec) -> NdVec {
```

*Defined at line 1042*

---

## Module

```fides
impl Module for MaxPool1d {
```

**Methods:**

### visit

```fides
pub fn visit(self: &MaxPool1d, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut MaxPool1d, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut MaxPool1d, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut MaxPool1d) {
```

*Defined at line 1051*

---

## Module

```fides
impl Module for MaxPool2d {
```

**Methods:**

### visit

```fides
pub fn visit(self: &MaxPool2d, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut MaxPool2d, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut MaxPool2d, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut MaxPool2d) {
```

*Defined at line 1063*

---

## Module

```fides
impl Module for AvgPool1d {
```

**Methods:**

### visit

```fides
pub fn visit(self: &AvgPool1d, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut AvgPool1d, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut AvgPool1d, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut AvgPool1d) {
```

*Defined at line 1075*

---

## Module

```fides
impl Module for AvgPool2d {
```

**Methods:**

### visit

```fides
pub fn visit(self: &AvgPool2d, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut AvgPool2d, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut AvgPool2d, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut AvgPool2d) {
```

*Defined at line 1087*

---

## BnCore

The batch normalization of BatchNorm1d and BatchNorm2d: channel axis
1, statistics over every other axis.

```fides
pub struct BnCore {
```

**Fields:**

| Name | Type |
|------|------|
| `num_features` | `i64` |
| `eps` | `f64` |
| `momentum` | `f64` |
| `affine` | `bool` |
| `track_running_stats` | `bool` |
| `weight` | `Vec<f64>` |
| `bias` | `Vec<f64>` |
| `grad_weight` | `Vec<f64>` |
| `grad_bias` | `Vec<f64>` |
| `running_mean` | `Vec<f64>` |
| `running_var` | `Vec<f64>` |
| `num_batches_tracked` | `i64` |
| `training` | `bool` |
| `x` | `NdVec` |
| `mean` | `Vec<f64>` |
| `invstd` | `Vec<f64>` |
| `batch_stats` | `bool` |

*Defined at line 1103*

---

## BnCore

```fides
impl BnCore {
```

**Methods:**

### run

```fides
pub fn run(self: &mut BnCore, x: &NdVec) -> NdVec {
```

### back

```fides
pub fn back(self: &mut BnCore, gy: &NdVec) -> NdVec {
```

### visit

```fides
pub fn visit(self: &BnCore, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut BnCore, prefix: str, sd: &StateDict) {
```

### zero

```fides
pub fn zero(self: &mut BnCore) {
```

*Defined at line 1144*

---

## BatchNorm1d

torch.nn.BatchNorm1d over [N, C] or [N, C, L].

```fides
pub struct BatchNorm1d {
```

**Fields:**

| Name | Type |
|------|------|
| `core` | `BnCore` |

*Defined at line 1322*

---

## batch_norm1d

BatchNorm1d(num_features, eps, momentum (< 0: None), affine, track_running_stats).

```fides
pub fn batch_norm1d(c: i64, eps: f64, momentum: f64, affine: bool, track: bool) -> BatchNorm1d {
```

**Parameters:**

- `c`: `i64`
- `eps`: `f64`
- `momentum`: `f64`
- `affine`: `bool`
- `track`: `bool`

**Returns:** `BatchNorm1d`

*Defined at line 1327*

---

## BatchNorm1d_new

BatchNorm1d(c): eps 1e-5, momentum 0.1, affine, running statistics.

```fides
pub fn BatchNorm1d_new(c: i64) -> BatchNorm1d {
```

**Parameters:**

- `c`: `i64`

**Returns:** `BatchNorm1d`

*Defined at line 1334*

---

## BatchNorm1d

```fides
impl BatchNorm1d {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut BatchNorm1d, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut BatchNorm1d, gy: &NdVec) -> NdVec {
```

*Defined at line 1338*

---

## Module

```fides
impl Module for BatchNorm1d {
```

**Methods:**

### visit

```fides
pub fn visit(self: &BatchNorm1d, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut BatchNorm1d, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut BatchNorm1d, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut BatchNorm1d) {
```

*Defined at line 1350*

---

## BatchNorm2d

torch.nn.BatchNorm2d over [N, C, H, W].

```fides
pub struct BatchNorm2d {
```

**Fields:**

| Name | Type |
|------|------|
| `core` | `BnCore` |

*Defined at line 1366*

---

## batch_norm2d

BatchNorm2d(num_features, eps, momentum (< 0: None), affine, track_running_stats).

```fides
pub fn batch_norm2d(c: i64, eps: f64, momentum: f64, affine: bool, track: bool) -> BatchNorm2d {
```

**Parameters:**

- `c`: `i64`
- `eps`: `f64`
- `momentum`: `f64`
- `affine`: `bool`
- `track`: `bool`

**Returns:** `BatchNorm2d`

*Defined at line 1371*

---

## BatchNorm2d_new

BatchNorm2d(c): eps 1e-5, momentum 0.1, affine, running statistics.

```fides
pub fn BatchNorm2d_new(c: i64) -> BatchNorm2d {
```

**Parameters:**

- `c`: `i64`

**Returns:** `BatchNorm2d`

*Defined at line 1378*

---

## BatchNorm2d

```fides
impl BatchNorm2d {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut BatchNorm2d, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut BatchNorm2d, gy: &NdVec) -> NdVec {
```

*Defined at line 1382*

---

## Module

```fides
impl Module for BatchNorm2d {
```

**Methods:**

### visit

```fides
pub fn visit(self: &BatchNorm2d, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut BatchNorm2d, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut BatchNorm2d, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut BatchNorm2d) {
```

*Defined at line 1394*

---

## LayerNorm

torch.nn.LayerNorm over the last axes (normalized_shape): weight and
bias of that shape.

```fides
pub struct LayerNorm {
```

**Fields:**

| Name | Type |
|------|------|
| `normalized_shape` | `Vec<i64>` |
| `eps` | `f64` |
| `elementwise_affine` | `bool` |
| `has_bias` | `bool` |
| `weight` | `Vec<f64>` |
| `bias` | `Vec<f64>` |
| `grad_weight` | `Vec<f64>` |
| `grad_bias` | `Vec<f64>` |
| `training` | `bool` |
| `x` | `NdVec` |
| `mean` | `Vec<f64>` |
| `invstd` | `Vec<f64>` |

*Defined at line 1413*

---

## layer_norm

LayerNorm(normalized_shape, eps, elementwise_affine, bias).

```fides
pub fn layer_norm(normalized_shape: Vec<i64>, eps: f64, elementwise_affine: bool, bias: bool) -> LayerNorm {
```

**Parameters:**

- `normalized_shape`: `Vec<i64>`
- `eps`: `f64`
- `elementwise_affine`: `bool`
- `bias`: `bool`

**Returns:** `LayerNorm`

*Defined at line 1429*

---

## LayerNorm_new

LayerNorm(d) over the last axis: eps 1e-5, weight and bias.

```fides
pub fn LayerNorm_new(d: i64) -> LayerNorm {
```

**Parameters:**

- `d`: `i64`

**Returns:** `LayerNorm`

*Defined at line 1445*

---

## LayerNorm

```fides
impl LayerNorm {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut LayerNorm, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut LayerNorm, gy: &NdVec) -> NdVec {
```

*Defined at line 1465*

---

## Module

```fides
impl Module for LayerNorm {
```

**Methods:**

### visit

```fides
pub fn visit(self: &LayerNorm, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut LayerNorm, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut LayerNorm, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut LayerNorm) {
```

*Defined at line 1560*

---

## RMS_EPS_DEFAULT

The eps torch's RMSNorm takes when it is None: float64's machine epsilon.

```fides
pub const RMS_EPS_DEFAULT: f64 = 0.0000000000000002220446049250313;
```

*Defined at line 1587*

---

## RMSNorm

torch.nn.RMSNorm over the last axes: y = x / sqrt(mean(x^2) + eps) * weight.

```fides
pub struct RMSNorm {
```

**Fields:**

| Name | Type |
|------|------|
| `normalized_shape` | `Vec<i64>` |
| `eps` | `f64` |
| `elementwise_affine` | `bool` |
| `weight` | `Vec<f64>` |
| `grad_weight` | `Vec<f64>` |
| `training` | `bool` |
| `x` | `NdVec` |
| `rinv` | `Vec<f64>` |

*Defined at line 1590*

---

## rms_norm

RMSNorm(normalized_shape, eps (< 0: None, float64's epsilon), elementwise_affine).

```fides
pub fn rms_norm(normalized_shape: Vec<i64>, eps: f64, elementwise_affine: bool) -> RMSNorm {
```

**Parameters:**

- `normalized_shape`: `Vec<i64>`
- `eps`: `f64`
- `elementwise_affine`: `bool`

**Returns:** `RMSNorm`

*Defined at line 1602*

---

## RMSNorm_new

RMSNorm(d) over the last axis: eps None, a weight.

```fides
pub fn RMSNorm_new(d: i64) -> RMSNorm {
```

**Parameters:**

- `d`: `i64`

**Returns:** `RMSNorm`

*Defined at line 1618*

---

## RMSNorm

```fides
impl RMSNorm {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut RMSNorm, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut RMSNorm, gy: &NdVec) -> NdVec {
```

*Defined at line 1622*

---

## Module

```fides
impl Module for RMSNorm {
```

**Methods:**

### visit

```fides
pub fn visit(self: &RMSNorm, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut RMSNorm, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut RMSNorm, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut RMSNorm) {
```

*Defined at line 1696*

---

## DropoutLayer

torch.nn.Dropout as a module over nn_reg.fd's Dropout (its mask stream:
the global seed and the layer's stream id). Train: x * mask / (1 - p);
eval: the identity.

```fides
pub struct DropoutLayer {
```

**Fields:**

| Name | Type |
|------|------|
| `d` | `Dropout` |
| `mask` | `Vec<f64>` |

*Defined at line 1720*

---

## dropout_layer

Dropout(p).

```fides
pub fn dropout_layer(p: f64) -> DropoutLayer {
```

**Parameters:**

- `p`: `f64`

**Returns:** `DropoutLayer`

*Defined at line 1726*

---

## DropoutLayer_new

Dropout with p given in percent (the `model` declaration takes integers).

```fides
pub fn DropoutLayer_new(percent: i64) -> DropoutLayer {
```

**Parameters:**

- `percent`: `i64`

**Returns:** `DropoutLayer`

*Defined at line 1733*

---

## DropoutLayer

```fides
impl DropoutLayer {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut DropoutLayer, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut DropoutLayer, gy: &NdVec) -> NdVec {
```

*Defined at line 1737*

---

## Module

```fides
impl Module for DropoutLayer {
```

**Methods:**

### visit

```fides
pub fn visit(self: &DropoutLayer, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut DropoutLayer, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut DropoutLayer, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut DropoutLayer) {
```

*Defined at line 1757*

---

## Flatten

torch.nn.Flatten(start_dim, end_dim): axes start..end become one.

```fides
pub struct Flatten {
```

**Fields:**

| Name | Type |
|------|------|
| `start_dim` | `i64` |
| `end_dim` | `i64` |
| `in_shape` | `Vec<i64>` |

*Defined at line 1772*

---

## flatten_layer

Flatten(start_dim, end_dim) (negative axes count from the end).

```fides
pub fn flatten_layer(start_dim: i64, end_dim: i64) -> Flatten {
```

**Parameters:**

- `start_dim`: `i64`
- `end_dim`: `i64`

**Returns:** `Flatten`

*Defined at line 1779*

---

## Flatten_new

Flatten(): start_dim 1, end_dim -1.

```fides
pub fn Flatten_new() -> Flatten {
```

**Returns:** `Flatten`

*Defined at line 1786*

---

## flatten_shape

The shape Flatten gives.

```fides
pub fn flatten_shape(shape: &Vec<i64>, start_dim: i64, end_dim: i64) -> Vec<i64> {
```

**Parameters:**

- `shape`: `&Vec<i64>`
- `start_dim`: `i64`
- `end_dim`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 1791*

---

## Flatten

```fides
impl Flatten {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut Flatten, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut Flatten, gy: &NdVec) -> NdVec {
```

*Defined at line 1826*

---

## Module

```fides
impl Module for Flatten {
```

**Methods:**

### visit

```fides
pub fn visit(self: &Flatten, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut Flatten, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut Flatten, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut Flatten) {
```

*Defined at line 1840*

---

## ACT_RELU

Activation kinds (Activation.kind).

```fides
pub const ACT_RELU: i64 = 0;
```

*Defined at line 1854*

---

## ACT_TANH

```fides
pub const ACT_TANH: i64 = 1;
```

*Defined at line 1855*

---

## ACT_SIGMOID

```fides
pub const ACT_SIGMOID: i64 = 2;
```

*Defined at line 1856*

---

## ACT_GELU

```fides
pub const ACT_GELU: i64 = 3;
```

*Defined at line 1857*

---

## ACT_GELU_TANH

```fides
pub const ACT_GELU_TANH: i64 = 4;
```

*Defined at line 1858*

---

## ACT_SILU

```fides
pub const ACT_SILU: i64 = 5;
```

*Defined at line 1859*

---

## ACT_LEAKY_RELU

param: negative_slope

```fides
pub const ACT_LEAKY_RELU: i64 = 6;
```

*Defined at line 1861*

---

## ACT_ELU

param: alpha

```fides
pub const ACT_ELU: i64 = 7;
```

*Defined at line 1863*

---

## ACT_MISH

```fides
pub const ACT_MISH: i64 = 8;
```

*Defined at line 1864*

---

## ACT_SOFTMAX

Over the last axis

```fides
pub const ACT_SOFTMAX: i64 = 9;
```

*Defined at line 1866*

---

## ACT_LOG_SOFTMAX

Over the last axis

```fides
pub const ACT_LOG_SOFTMAX: i64 = 10;
```

*Defined at line 1868*

---

## Activation

One of activations.fd's functions as a layer (no parameters).

```fides
pub struct Activation {
```

**Fields:**

| Name | Type |
|------|------|
| `kind` | `i64` |
| `param` | `f64` |
| `x` | `NdVec` |

*Defined at line 1871*

---

## activation

An activation of a kind (ACT_*) and its parameter (slope, alpha; else ignored).

```fides
pub fn activation(kind: i64, param: f64) -> Activation {
```

**Parameters:**

- `kind`: `i64`
- `param`: `f64`

**Returns:** `Activation`

*Defined at line 1878*

---

## Activation_new

Activation(kind) with torch's default parameter (LeakyReLU 0.01, ELU 1).

```fides
pub fn Activation_new(kind: i64) -> Activation {
```

**Parameters:**

- `kind`: `i64`

**Returns:** `Activation`

*Defined at line 1885*

---

## Activation

```fides
impl Activation {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut Activation, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut Activation, gy: &NdVec) -> NdVec {
```

*Defined at line 1896*

---

## Module

```fides
impl Module for Activation {
```

**Methods:**

### visit

```fides
pub fn visit(self: &Activation, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut Activation, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut Activation, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut Activation) {
```

*Defined at line 1966*

---

## ReLU

torch.nn.ReLU, Tanh, Sigmoid, GELU and SiLU as their own types (the
`model` declaration names a layer by its type: `act: ReLU`).

```fides
pub struct ReLU {
```

**Fields:**

| Name | Type |
|------|------|
| `a` | `Activation` |

*Defined at line 1979*

---

## ReLU_new

```fides
pub fn ReLU_new() -> ReLU {
```

**Returns:** `ReLU`

*Defined at line 1983*

---

## ReLU

```fides
impl ReLU {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut ReLU, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut ReLU, gy: &NdVec) -> NdVec {
```

*Defined at line 1989*

---

## Module

```fides
impl Module for ReLU {
```

**Methods:**

### visit

```fides
pub fn visit(self: &ReLU, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut ReLU, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut ReLU, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut ReLU) {
```

*Defined at line 1998*

---

## Tanh

```fides
pub struct Tanh {
```

**Fields:**

| Name | Type |
|------|------|
| `a` | `Activation` |

*Defined at line 2009*

---

## Tanh_new

```fides
pub fn Tanh_new() -> Tanh {
```

**Returns:** `Tanh`

*Defined at line 2013*

---

## Tanh

```fides
impl Tanh {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut Tanh, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut Tanh, gy: &NdVec) -> NdVec {
```

*Defined at line 2019*

---

## Module

```fides
impl Module for Tanh {
```

**Methods:**

### visit

```fides
pub fn visit(self: &Tanh, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut Tanh, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut Tanh, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut Tanh) {
```

*Defined at line 2028*

---

## Sigmoid

```fides
pub struct Sigmoid {
```

**Fields:**

| Name | Type |
|------|------|
| `a` | `Activation` |

*Defined at line 2039*

---

## Sigmoid_new

```fides
pub fn Sigmoid_new() -> Sigmoid {
```

**Returns:** `Sigmoid`

*Defined at line 2043*

---

## Sigmoid

```fides
impl Sigmoid {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut Sigmoid, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut Sigmoid, gy: &NdVec) -> NdVec {
```

*Defined at line 2049*

---

## Module

```fides
impl Module for Sigmoid {
```

**Methods:**

### visit

```fides
pub fn visit(self: &Sigmoid, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut Sigmoid, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut Sigmoid, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut Sigmoid) {
```

*Defined at line 2058*

---

## GELU

```fides
pub struct GELU {
```

**Fields:**

| Name | Type |
|------|------|
| `a` | `Activation` |

*Defined at line 2069*

---

## GELU_new

```fides
pub fn GELU_new() -> GELU {
```

**Returns:** `GELU`

*Defined at line 2073*

---

## GELU

```fides
impl GELU {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut GELU, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut GELU, gy: &NdVec) -> NdVec {
```

*Defined at line 2079*

---

## Module

```fides
impl Module for GELU {
```

**Methods:**

### visit

```fides
pub fn visit(self: &GELU, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut GELU, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut GELU, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut GELU) {
```

*Defined at line 2088*

---

## SiLU

```fides
pub struct SiLU {
```

**Fields:**

| Name | Type |
|------|------|
| `a` | `Activation` |

*Defined at line 2099*

---

## SiLU_new

```fides
pub fn SiLU_new() -> SiLU {
```

**Returns:** `SiLU`

*Defined at line 2103*

---

## SiLU

```fides
impl SiLU {
```

**Methods:**

### forward

```fides
pub fn forward(self: &mut SiLU, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut SiLU, gy: &NdVec) -> NdVec {
```

*Defined at line 2109*

---

## Module

```fides
impl Module for SiLU {
```

**Methods:**

### visit

```fides
pub fn visit(self: &SiLU, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut SiLU, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut SiLU, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut SiLU) {
```

*Defined at line 2118*

---

## Layer

A layer of a Sequential.

```fides
pub enum Layer {
```

**Variants:**

- `Lin`
- `Emb`
- `C1`
- `C2`
- `MaxP1`
- `MaxP2`
- `AvgP1`
- `AvgP2`
- `Bn1`
- `Bn2`
- `Ln`
- `Rms`
- `Drop`
- `Flat`
- `Act`

*Defined at line 2132*

---

## Sequential

torch.nn.Sequential: the layers in order; child i is named "i"
(`0.weight`, `2.bias`).

```fides
pub struct Sequential {
```

**Fields:**

| Name | Type |
|------|------|
| `layers` | `Vec<Layer>` |

*Defined at line 2152*

---

## Sequential_new

An empty Sequential (add layers with `add`).

```fides
pub fn Sequential_new() -> Sequential {
```

**Returns:** `Sequential`

*Defined at line 2157*

---

## Layer

```fides
impl Layer {
```

**Methods:**

### forward

The layer's forward pass (it keeps what backward needs).

```fides
pub fn forward(self: &mut Layer, x: &NdVec) -> NdVec {
```

### backward

The layer's backward pass.

```fides
pub fn backward(self: &mut Layer, gy: &NdVec) -> NdVec {
```

*Defined at line 2489*

---

## Module

```fides
impl Module for Layer {
```

**Methods:**

### visit

```fides
pub fn visit(self: &Layer, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut Layer, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut Layer, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut Layer) {
```

*Defined at line 2507*

---

## Sequential

```fides
impl Sequential {
```

**Methods:**

### add

Appends a layer.

```fides
pub fn add(self: &mut Sequential, l: Layer) {
```

### count

The number of layers.

```fides
pub fn count(self: &Sequential) -> i64 {
```

### forward

```fides
pub fn forward(self: &mut Sequential, x: &NdVec) -> NdVec {
```

### backward

```fides
pub fn backward(self: &mut Sequential, gy: &NdVec) -> NdVec {
```

*Defined at line 2527*

---

## Module

```fides
impl Module for Sequential {
```

**Methods:**

### visit

```fides
pub fn visit(self: &Sequential, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut Sequential, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut Sequential, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut Sequential) {
```

*Defined at line 2565*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

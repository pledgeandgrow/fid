[All modules](index.md)

# nn_attention -- Fides Documentation

`use nn_attention;` — scaled dot-product attention, its backward pass,
the masks, multi-head and grouped-query attention, self- and
cross-attention (aiml-roadmap AI82), over [nn_module](nn_module.md)'s
`NdVec`.

## Scaled dot-product attention

`sdpa(q, k, v, mask, is_causal, scale, enable_gqa)` is
`torch.nn.functional.scaled_dot_product_attention(q, k, v, attn_mask,
dropout_p=0, is_causal, scale, enable_gqa)`: q [..., L, E], k [..., S, E],
v [..., S, Ev] give [..., L, Ev]; `scale <= 0` is 1/sqrt(E). With
`enable_gqa` the head axis (-3) of k and v may divide q's: query head h
reads key/value head h / (Hq / Hk) (torch's repeat_interleave).
`sdpa_full` also gives the attention weights [..., L, S];
`sdpa_backward(..., go)` gives the gradients of q, k and v.

## Masks

An `AttnMask` is `mask_none()`, `mask_bool(shape, data)` (a nonzero value:
the pair takes part, sdpa's convention) or `mask_additive(shape, data)`
(added to the scores; -inf never attends), of any shape that broadcasts
to [..., L, S].

| Helper | Mask |
|---|---|
| `mask_causal(L, S)` | query i attends keys j <= i (torch's is_causal, aligned top left) |
| `mask_causal_lower_right(L, S)` | j <= i + S - L (the last L of S positions, as with a cache) |
| `mask_padding(lengths, S)` | [N, 1, 1, S]: key j of batch n attended when j < lengths[n] |
| `mask_combine(a, b, out_shape)` | both, as one additive mask |
| `mask_expand(m, out_shape)` | the additive values of a mask over the full shape |
| `mha_bool_to_sdpa(m)` | torch MultiheadAttention's boolean convention (nonzero: NOT attended) to sdpa's |

A row that no key may attend gives zeros and no gradient, as torch's
sdpa does.

## Modules

| Module | Constructors | Names | Forward |
|---|---|---|---|
| `MultiheadAttention` | `MultiheadAttention_new(E, H)`, `multihead_attention(E, H, bias)` | in_proj_weight [3E, E], in_proj_bias [3E], out_proj.weight, out_proj.bias | `forward(query, key, value, key_padding_mask, attn_mask, is_causal)` [N, L, E]; `forward_full` adds the head-averaged weights [N, L, S]; `forward_self(x, ...)`; `backward(gy) -> MhaGrads {dquery, dkey, dvalue}` |
| `GroupedQueryAttention` | `GroupedQueryAttention_new(E, H, Hkv)`, `grouped_query_attention(E, H, Hkv, bias)` | q_proj.weight [H D, E], k_proj.weight and v_proj.weight [Hkv D, E], o_proj.weight [E, H D] (Llama's) | `forward(x, mask, is_causal)`, `forward_cross(x, mem, mask, is_causal)`; `backward(gy) -> MhaGrads` (dquery: x's; dkey + dvalue: mem's) |

MultiheadAttention is torch.nn.MultiheadAttention(batch_first=True): its
key_padding_mask [N, S] and boolean attn_mask ([L, S] or [N H, L, S]) use
torch MHA's convention (nonzero: not attended); a float attn_mask is
added. Hkv = H is multi-head attention, Hkv = 1 multi-query.

Not here: dropout inside attention, the fused kernels of AI21 (this is the
direct computation in f64), add_bias_kv, add_zero_attn, kdim/vdim other
than embed_dim.

## Accuracy

`tests/ml/test_nn_sdpa.fd`, `test_nn_mha.fd`, `test_nn_gqa.fd` (oracles
`nn_sdpa.json`, `nn_mha.json`, `nn_gqa.json`, written by
`gen_nn_attention.py`) compare with torch in float64, gradients by
torch.autograd, within an absolute 1e-5. sdpa: no mask, boolean [L, S],
padding [N, 1, 1, S], boolean [N, H, L, S], additive with and without
-inf, a fully masked row, causal with L = S, L > S and L < S, causal
aligned bottom right, a custom scale, GQA with no mask, causal and
padding. MultiheadAttention: self- and cross-attention, without biases,
key_padding_mask, causal boolean attn_mask, float attn_mask, both masks
together; output, weights, inputs' and parameters' gradients.
GroupedQueryAttention: against Linear projections around sdpa with
enable_gqa: 4/2 heads, multi-query causal, multi-head with biases,
cross-attention with a padding mask.

## Contents

- [MASK_NONE](#MASK_NONE) (const)
- [MASK_BOOL](#MASK_BOOL) (const)
- [MASK_ADD](#MASK_ADD) (const)
- [AttnMask](#AttnMask) (struct)
- [mask_none](#mask_none) (function)
- [mask_bool](#mask_bool) (function)
- [mask_additive](#mask_additive) (function)
- [mask_causal](#mask_causal) (function)
- [mask_causal_lower_right](#mask_causal_lower_right) (function)
- [mask_padding](#mask_padding) (function)
- [mask_expand](#mask_expand) (function)
- [mask_combine](#mask_combine) (function)
- [mha_bool_to_sdpa](#mha_bool_to_sdpa) (function)
- [AttnOut](#AttnOut) (struct)
- [AttnGrads](#AttnGrads) (struct)
- [sdpa_full](#sdpa_full) (function)
- [sdpa](#sdpa) (function)
- [sdpa_backward](#sdpa_backward) (function)
- [MultiheadAttention](#MultiheadAttention) (struct)
- [MhaGrads](#MhaGrads) (struct)
- [multihead_attention](#multihead_attention) (function)
- [MultiheadAttention_new](#MultiheadAttention_new) (function)
- [MultiheadAttention](#MultiheadAttention) (impl)
- [Module](#Module) (impl)
- [GroupedQueryAttention](#GroupedQueryAttention) (struct)
- [grouped_query_attention](#grouped_query_attention) (function)
- [GroupedQueryAttention_new](#GroupedQueryAttention_new) (function)
- [GroupedQueryAttention](#GroupedQueryAttention) (impl)
- [Module](#Module) (impl)

## MASK_NONE

```fides
pub const MASK_NONE: i64 = 0;
```

*Defined at line 39*

---

## MASK_BOOL

```fides
pub const MASK_BOOL: i64 = 1;
```

*Defined at line 40*

---

## MASK_ADD

```fides
pub const MASK_ADD: i64 = 2;
```

*Defined at line 41*

---

## AttnMask

An attention mask: MASK_NONE, MASK_BOOL (nonzero: attend) or MASK_ADD
(added to the scores, -inf: never), broadcast to [..., L, S].

```fides
pub struct AttnMask {
```

**Fields:**

| Name | Type |
|------|------|
| `kind` | `i64` |
| `shape` | `Vec<i64>` |
| `data` | `Vec<f64>` |

*Defined at line 45*

---

## mask_none

No mask.

```fides
pub fn mask_none() -> AttnMask {
```

**Returns:** `AttnMask`

*Defined at line 52*

---

## mask_bool

A boolean mask (nonzero: attend), sdpa's convention.

```fides
pub fn mask_bool(shape: Vec<i64>, data: Vec<f64>) -> AttnMask {
```

**Parameters:**

- `shape`: `Vec<i64>`
- `data`: `Vec<f64>`

**Returns:** `AttnMask`

*Defined at line 59*

---

## mask_additive

An additive mask (a float attn_mask).

```fides
pub fn mask_additive(shape: Vec<i64>, data: Vec<f64>) -> AttnMask {
```

**Parameters:**

- `shape`: `Vec<i64>`
- `data`: `Vec<f64>`

**Returns:** `AttnMask`

*Defined at line 69*

---

## mask_causal

The causal mask [L, S], boolean: query i attends keys j <= i (torch's
is_causal, aligned top left).

```fides
pub fn mask_causal(l: i64, s: i64) -> AttnMask {
```

**Parameters:**

- `l`: `i64`
- `s`: `i64`

**Returns:** `AttnMask`

*Defined at line 80*

---

## mask_causal_lower_right

The causal mask aligned bottom right [L, S]: query i attends keys
j <= i + S - L (the last L of S positions, as with a key/value cache;
torch's causal_lower_right).

```fides
pub fn mask_causal_lower_right(l: i64, s: i64) -> AttnMask {
```

**Parameters:**

- `l`: `i64`
- `s`: `i64`

**Returns:** `AttnMask`

*Defined at line 97*

---

## mask_padding

A padding mask from each batch's number of real keys: [N, 1, 1, S]
boolean, key j of batch n attended when j < lengths[n] (broadcasts over
the heads and the queries of [N, H, L, S]).

```fides
pub fn mask_padding(lengths: &Vec<i64>, s: i64) -> AttnMask {
```

**Parameters:**

- `lengths`: `&Vec<i64>`
- `s`: `i64`

**Returns:** `AttnMask`

*Defined at line 114*

---

## mask_expand

The mask as an additive one of the full shape `out` ([..., L, S]):
0 where attended, -inf where not (boolean), the values (additive).

```fides
pub fn mask_expand(m: &AttnMask, out: &Vec<i64>) -> Vec<f64> {
```

**Parameters:**

- `m`: `&AttnMask`
- `out`: `&Vec<i64>`

**Returns:** `Vec<f64>`

*Defined at line 179*

---

## mask_combine

Two masks as one additive mask of shape `out` (the sum: a pair is
attended only where both attend).

```fides
pub fn mask_combine(a: &AttnMask, b: &AttnMask, out: &Vec<i64>) -> AttnMask {
```

**Parameters:**

- `a`: `&AttnMask`
- `b`: `&AttnMask`
- `out`: `&Vec<i64>`

**Returns:** `AttnMask`

*Defined at line 204*

---

## mha_bool_to_sdpa

torch.nn.MultiheadAttention's boolean mask (nonzero: NOT attended) as
sdpa's (nonzero: attended).

```fides
pub fn mha_bool_to_sdpa(m: &AttnMask) -> AttnMask {
```

**Parameters:**

- `m`: `&AttnMask`

**Returns:** `AttnMask`

*Defined at line 218*

---

## AttnOut

The output of sdpa and the attention weights (the softmax, [..., L, S]).

```fides
pub struct AttnOut {
```

**Fields:**

| Name | Type |
|------|------|
| `out` | `NdVec` |
| `weights` | `NdVec` |

*Defined at line 247*

---

## AttnGrads

The gradients of sdpa's inputs.

```fides
pub struct AttnGrads {
```

**Fields:**

| Name | Type |
|------|------|
| `dq` | `NdVec` |
| `dk` | `NdVec` |
| `dv` | `NdVec` |

*Defined at line 253*

---

## sdpa_full

torch.nn.functional.scaled_dot_product_attention(q, k, v, attn_mask,
dropout_p=0, is_causal, scale (<= 0: 1/sqrt(E)), enable_gqa), and the
attention weights.

```fides
pub fn sdpa_full(q: &NdVec, k: &NdVec, v: &NdVec, mask: &AttnMask, is_causal: bool, scale: f64, enable_gqa: bool) -> AttnOut {
```

**Parameters:**

- `q`: `&NdVec`
- `k`: `&NdVec`
- `v`: `&NdVec`
- `mask`: `&AttnMask`
- `is_causal`: `bool`
- `scale`: `f64`
- `enable_gqa`: `bool`

**Returns:** `AttnOut`

*Defined at line 391*

---

## sdpa

scaled_dot_product_attention: the output [..., L, Ev].

```fides
pub fn sdpa(q: &NdVec, k: &NdVec, v: &NdVec, mask: &AttnMask, is_causal: bool, scale: f64, enable_gqa: bool) -> NdVec {
```

**Parameters:**

- `q`: `&NdVec`
- `k`: `&NdVec`
- `v`: `&NdVec`
- `mask`: `&AttnMask`
- `is_causal`: `bool`
- `scale`: `f64`
- `enable_gqa`: `bool`

**Returns:** `NdVec`

*Defined at line 430*

---

## sdpa_backward

The gradients of q, k and v given the gradient `go` of sdpa's output
(the same arguments as the forward call).

```fides
pub fn sdpa_backward(q: &NdVec, k: &NdVec, v: &NdVec, mask: &AttnMask, is_causal: bool, scale: f64, enable_gqa: bool, go: &NdVec) -> AttnGrads {
```

**Parameters:**

- `q`: `&NdVec`
- `k`: `&NdVec`
- `v`: `&NdVec`
- `mask`: `&AttnMask`
- `is_causal`: `bool`
- `scale`: `f64`
- `enable_gqa`: `bool`
- `go`: `&NdVec`

**Returns:** `AttnGrads`

*Defined at line 436*

---

## MultiheadAttention

torch.nn.MultiheadAttention(embed_dim, num_heads, bias, batch_first=True):
in_proj_weight [3E, E] (q, k, v rows), in_proj_bias [3E],
out_proj.weight [E, E], out_proj.bias [E].

```fides
pub struct MultiheadAttention {
```

**Fields:**

| Name | Type |
|------|------|
| `embed_dim` | `i64` |
| `num_heads` | `i64` |
| `has_bias` | `bool` |
| `in_proj_weight` | `Vec<f64>` |
| `in_proj_bias` | `Vec<f64>` |
| `grad_in_proj_weight` | `Vec<f64>` |
| `grad_in_proj_bias` | `Vec<f64>` |
| `out_proj` | `Linear` |
| `training` | `bool` |
| `xq` | `NdVec` |
| `xk` | `NdVec` |
| `xv` | `NdVec` |
| `qh` | `NdVec` |
| `kh` | `NdVec` |
| `vh` | `NdVec` |
| `mask` | `AttnMask` |

*Defined at line 662*

---

## MhaGrads

The gradients of MultiheadAttention's three inputs (for
self-attention, where one x is all three, add them).

```fides
pub struct MhaGrads {
```

**Fields:**

| Name | Type |
|------|------|
| `dquery` | `NdVec` |
| `dkey` | `NdVec` |
| `dvalue` | `NdVec` |

*Defined at line 684*

---

## multihead_attention

MultiheadAttention(embed_dim, num_heads, bias). The in-projection is
Xavier-uniform and its bias zero, the out-projection's bias zero, as torch.

```fides
pub fn multihead_attention(embed_dim: i64, num_heads: i64, bias: bool) -> MultiheadAttention {
```

**Parameters:**

- `embed_dim`: `i64`
- `num_heads`: `i64`
- `bias`: `bool`

**Returns:** `MultiheadAttention`

*Defined at line 692*

---

## MultiheadAttention_new

MultiheadAttention(embed_dim, num_heads) with biases.

```fides
pub fn MultiheadAttention_new(embed_dim: i64, num_heads: i64) -> MultiheadAttention {
```

**Parameters:**

- `embed_dim`: `i64`
- `num_heads`: `i64`

**Returns:** `MultiheadAttention`

*Defined at line 712*

---

## MultiheadAttention

```fides
impl MultiheadAttention {
```

**Methods:**

### forward_full

query [N, L, E], key and value [N, S, E] -> [N, L, E], with the
attention weights averaged over the heads [N, L, S] (torch's
need_weights=True, average_attn_weights=True). Masks in torch MHA's
convention (see the top of the file); is_causal adds the causal mask.

```fides
pub fn forward_full(self: &mut MultiheadAttention, query: &NdVec, key: &NdVec, value: &NdVec, key_padding_mask: &AttnMask, attn_mask: &AttnMask, is_causal: bool) -> AttnOut {
```

### forward

The output alone (need_weights=False).

```fides
pub fn forward(self: &mut MultiheadAttention, query: &NdVec, key: &NdVec, value: &NdVec, key_padding_mask: &AttnMask, attn_mask: &AttnMask, is_causal: bool) -> NdVec {
```

### forward_self

Self-attention: forward(x, x, x).

```fides
pub fn forward_self(self: &mut MultiheadAttention, x: &NdVec, key_padding_mask: &AttnMask, attn_mask: &AttnMask, is_causal: bool) -> NdVec {
```

### backward

The gradients of the inputs of the last forward; the parameters'
gradients are added to grad_in_proj_* and out_proj's.

```fides
pub fn backward(self: &mut MultiheadAttention, gy: &NdVec) -> MhaGrads {
```

*Defined at line 716*

---

## Module

```fides
impl Module for MultiheadAttention {
```

**Methods:**

### visit

```fides
pub fn visit(self: &MultiheadAttention, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut MultiheadAttention, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut MultiheadAttention, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut MultiheadAttention) {
```

*Defined at line 809*

---

## GroupedQueryAttention

Grouped-query attention (Ainslie et al. 2023; Llama's attention):
num_heads query heads share num_kv_heads key/value heads. Children
q_proj [H * D, E], k_proj and v_proj [Hkv * D, E], o_proj [E, H * D]
(Linear layers, biases optional), D = embed_dim / num_heads.
num_kv_heads = num_heads is multi-head attention, 1 multi-query.

```fides
pub struct GroupedQueryAttention {
```

**Fields:**

| Name | Type |
|------|------|
| `embed_dim` | `i64` |
| `num_heads` | `i64` |
| `num_kv_heads` | `i64` |
| `q_proj` | `Linear` |
| `k_proj` | `Linear` |
| `v_proj` | `Linear` |
| `o_proj` | `Linear` |
| `training` | `bool` |
| `qh` | `NdVec` |
| `kh` | `NdVec` |
| `vh` | `NdVec` |
| `mask` | `AttnMask` |
| `is_causal` | `bool` |
| `n` | `i64` |
| `l` | `i64` |
| `s` | `i64` |

*Defined at line 848*

---

## grouped_query_attention

GroupedQueryAttention(embed_dim, num_heads, num_kv_heads, bias).

```fides
pub fn grouped_query_attention(embed_dim: i64, num_heads: i64, num_kv_heads: i64, bias: bool) -> GroupedQueryAttention {
```

**Parameters:**

- `embed_dim`: `i64`
- `num_heads`: `i64`
- `num_kv_heads`: `i64`
- `bias`: `bool`

**Returns:** `GroupedQueryAttention`

*Defined at line 868*

---

## GroupedQueryAttention_new

GroupedQueryAttention(embed_dim, num_heads, num_kv_heads) without biases.

```fides
pub fn GroupedQueryAttention_new(embed_dim: i64, num_heads: i64, num_kv_heads: i64) -> GroupedQueryAttention {
```

**Parameters:**

- `embed_dim`: `i64`
- `num_heads`: `i64`
- `num_kv_heads`: `i64`

**Returns:** `GroupedQueryAttention`

*Defined at line 879*

---

## GroupedQueryAttention

```fides
impl GroupedQueryAttention {
```

**Methods:**

### forward_cross

x [N, L, E] attends mem [N, S, E] (mem = x: self-attention) ->
[N, L, E]. `mask` is sdpa's (broadcast to [N, H, L, S]); is_causal
as sdpa's.

```fides
pub fn forward_cross(self: &mut GroupedQueryAttention, x: &NdVec, mem: &NdVec, mask: &AttnMask, is_causal: bool) -> NdVec {
```

### forward

Self-attention.

```fides
pub fn forward(self: &mut GroupedQueryAttention, x: &NdVec, mask: &AttnMask, is_causal: bool) -> NdVec {
```

### backward

The gradients of x and mem of the last forward (self-attention: add
them); the projections' gradients accumulate.

```fides
pub fn backward(self: &mut GroupedQueryAttention, gy: &NdVec) -> MhaGrads {
```

*Defined at line 883*

---

## Module

```fides
impl Module for GroupedQueryAttention {
```

**Methods:**

### visit

```fides
pub fn visit(self: &GroupedQueryAttention, prefix: str, sd: &mut StateDict) {
```

### load

```fides
pub fn load(self: &mut GroupedQueryAttention, prefix: str, sd: &StateDict) {
```

### set_training

```fides
pub fn set_training(self: &mut GroupedQueryAttention, flag: bool) {
```

### zero_grad

```fides
pub fn zero_grad(self: &mut GroupedQueryAttention) {
```

*Defined at line 941*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

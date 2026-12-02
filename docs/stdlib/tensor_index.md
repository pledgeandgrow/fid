[All modules](index.md)

# tensor_index -- Fides Documentation

`use tensor_index;` — indexing and selection on the f64 tensors of
`tensor.fd` (aiml-roadmap AI6), NumPy's semantics (PyTorch's where NumPy has
no such function), bit for bit.

## Functions

| Group | Functions |
|---|---|
| element access | `tensor_get_at`, `tensor_set_at` (n indices, negative from the end) |
| slices | `tensor_slice`, `tensor_slice_assign` (Python's `start:stop:step` per dimension, `TENSOR_NONE` for a default), `tensor_select`, `tensor_narrow` |
| index lists | `tensor_index_select`, `tensor_take`, `tensor_gather` (`np.take_along_axis`), `tensor_scatter` (`np.put_along_axis`: the last write of a repeated target stays), `tensor_scatter_add` (`np.add.at`: a repeated target accumulates) |
| advanced indexing | `tensor_index_put(t, index [k, m], values, accumulate)` (`t[idx] = v`, or `np.add.at` with accumulate), `tensor_nonzero` (`np.argwhere`) |
| masks | `tensor_masked_select`, `tensor_masked_fill`, `tensor_masked_assign`, `tensor_mask_error`, `tensor_where` (broadcast) |
| joining | `tensor_concat`, `tensor_stack`, `tensor_split` (sizes), `tensor_split_size`, `tensor_chunk` |
| padding | `tensor_pad` with `PAD_CONSTANT`, `PAD_REFLECT`, `PAD_EDGE`, `PAD_WRAP` (`np.pad`) |
| rearranging | `tensor_flip`, `tensor_expand` (`np.broadcast_to`), `tensor_roll`, `tensor_tile`, `tensor_repeat`, `tensor_permute`, `tensor_squeeze`, `tensor_unsqueeze` |
| triangles | `tensor_tril`, `tensor_triu`, `tensor_diagonal` |
| helpers | `tensor_from_flat`, `tensor_to_flat`, `tensor_shape_text`, `tensor_broadcast_shape`, `tensor_index_of2` |

## Errors

A mask must have the tensor's shape exactly (NumPy's boolean indexing): a
mask of another shape panics with `mask of shape [3, 2] for a tensor of
shape [2, 3]` (`tensor_mask_error` gives the text without panicking). An
index out of range, shapes that do not broadcast or join, an axis out of
range: each panics naming what is wrong.

## Verified

36 oracle files `tests/ml/oracle/tindex_*.json` (`gen_tensor_index.py`:
NumPy, with PyTorch asserted to agree where it has the function), eight
tests `tests/ml/test_tensor_index_*.fd`, and the panics in
`tests/ml/panic/tindex_*.fd` (`python scripts/verify/expect.py ...
tests/ml/panic`).

## Limits

The syntax `t[i, j]` and ranges inside brackets wait for slices
(evolution-roadmap EV12). Every function copies (no views); elements are
read and written through tensor.fd's `get`/`set`, so it is meant for small
tensors and for the semantics, not for speed.

## Contents

- [TENSOR_NONE](#TENSOR_NONE) (const)
- [PAD_CONSTANT](#PAD_CONSTANT) (const)
- [PAD_REFLECT](#PAD_REFLECT) (const)
- [PAD_EDGE](#PAD_EDGE) (const)
- [PAD_WRAP](#PAD_WRAP) (const)
- [tensor_shape_text](#tensor_shape_text) (function)
- [tensor_from_flat](#tensor_from_flat) (function)
- [tensor_to_flat](#tensor_to_flat) (function)
- [tensor_index_of2](#tensor_index_of2) (function)
- [tensor_get_at](#tensor_get_at) (function)
- [tensor_set_at](#tensor_set_at) (function)
- [tensor_slice](#tensor_slice) (function)
- [tensor_slice_assign](#tensor_slice_assign) (function)
- [tensor_select](#tensor_select) (function)
- [tensor_narrow](#tensor_narrow) (function)
- [tensor_index_select](#tensor_index_select) (function)
- [tensor_take](#tensor_take) (function)
- [tensor_gather](#tensor_gather) (function)
- [tensor_scatter](#tensor_scatter) (function)
- [tensor_scatter_add](#tensor_scatter_add) (function)
- [tensor_index_put](#tensor_index_put) (function)
- [tensor_nonzero](#tensor_nonzero) (function)
- [tensor_mask_error](#tensor_mask_error) (function)
- [tensor_masked_select](#tensor_masked_select) (function)
- [tensor_masked_fill](#tensor_masked_fill) (function)
- [tensor_masked_assign](#tensor_masked_assign) (function)
- [tensor_broadcast_shape](#tensor_broadcast_shape) (function)
- [tensor_where](#tensor_where) (function)
- [tensor_expand](#tensor_expand) (function)
- [tensor_concat](#tensor_concat) (function)
- [tensor_stack](#tensor_stack) (function)
- [tensor_split](#tensor_split) (function)
- [tensor_split_size](#tensor_split_size) (function)
- [tensor_chunk](#tensor_chunk) (function)
- [tensor_pad](#tensor_pad) (function)
- [tensor_flip](#tensor_flip) (function)
- [tensor_roll](#tensor_roll) (function)
- [tensor_tile](#tensor_tile) (function)
- [tensor_repeat](#tensor_repeat) (function)
- [tensor_permute](#tensor_permute) (function)
- [tensor_squeeze](#tensor_squeeze) (function)
- [tensor_unsqueeze](#tensor_unsqueeze) (function)
- [tensor_tril](#tensor_tril) (function)
- [tensor_triu](#tensor_triu) (function)
- [tensor_diagonal](#tensor_diagonal) (function)

## TENSOR_NONE

Python's None in a slice: the default start or stop of its dimension.

```fides
pub const TENSOR_NONE: i64 = -9223372036854775807;
```

*Defined at line 46*

---

## PAD_CONSTANT

Modes of tensor_pad: np.pad's "constant", "reflect", "edge", "wrap".

```fides
pub const PAD_CONSTANT: i64 = 0;
```

*Defined at line 49*

---

## PAD_REFLECT

```fides
pub const PAD_REFLECT: i64 = 1;
```

*Defined at line 50*

---

## PAD_EDGE

```fides
pub const PAD_EDGE: i64 = 2;
```

*Defined at line 51*

---

## PAD_WRAP

```fides
pub const PAD_WRAP: i64 = 3;
```

*Defined at line 52*

---

## tensor_shape_text

A shape as text: "[2, 3]", "[]".

```fides
pub fn tensor_shape_text(sh: &Vec<i64>) -> str {
```

**Parameters:**

- `sh`: `&Vec<i64>`

**Returns:** `str`

*Defined at line 86*

---

## tensor_from_flat

A tensor of the shape filled from `data` in row-major order (its
length must be the shape's element count).


*Example -- run as a test by `scripts/doctest.py`:*

```fides
var sh: Vec<i64> = Vec::new();
sh.push(2);
sh.push(2);
var d: Vec<f64> = Vec::new();
d.push(1.0); d.push(2.0); d.push(3.0); d.push(4.0);
val t = tensor_from_flat(sh, d);
assert(tensor_get_at(t, tensor_index_of2(1, 0)) == 3.0);
```

```fides
pub fn tensor_from_flat(sh: Vec<i64>, data: Vec<f64>) -> Tensor {
```

**Parameters:**

- `sh`: `Vec<i64>`
- `data`: `Vec<f64>`

**Returns:** `Tensor`

*Defined at line 190*

---

## tensor_to_flat

The elements in row-major order.

```fides
pub fn tensor_to_flat(t: Tensor) -> Vec<f64> {
```

**Parameters:**

- `t`: `Tensor`

**Returns:** `Vec<f64>`

*Defined at line 214*

---

## tensor_index_of2

[i, j] (an index or a shape of two).

```fides
pub fn tensor_index_of2(i: i64, j: i64) -> Vec<i64> {
```

**Parameters:**

- `i`: `i64`
- `j`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 244*

---

## tensor_get_at

t[i0, i1, ...]: one index per dimension, negative from the end.

```fides
pub fn tensor_get_at(t: Tensor, idx: Vec<i64>) -> f64 {
```

**Parameters:**

- `t`: `Tensor`
- `idx`: `Vec<i64>`

**Returns:** `f64`

*Defined at line 254*

---

## tensor_set_at

t[i0, i1, ...] = v, in place (as tensor.fd's set).

```fides
pub fn tensor_set_at(t: Tensor, idx: Vec<i64>, v: f64) {
```

**Parameters:**

- `t`: `Tensor`
- `idx`: `Vec<i64>`
- `v`: `f64`

*Defined at line 269*

---

## tensor_slice

t[start0:stop0:step0, start1:stop1:step1, ...] (Python's slice rules:
negative positions from the end, clamped to the axis, TENSOR_NONE for
a default, a negative step walks backwards). Lists shorter than the
tensor's dimensions leave the rest whole.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
// t[:, ::-1] of a 2 x 3 tensor
var a: Vec<i64> = Vec::new();
a.push(TENSOR_NONE); a.push(TENSOR_NONE);
var st: Vec<i64> = Vec::new();
st.push(1); st.push(-1);
val r = tensor_slice(t, a, a, st);
```

```fides
pub fn tensor_slice(t: Tensor, starts: Vec<i64>, stops: Vec<i64>, steps: Vec<i64>) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `starts`: `Vec<i64>`
- `stops`: `Vec<i64>`
- `steps`: `Vec<i64>`

**Returns:** `Tensor`

*Defined at line 419*

---

## tensor_slice_assign

A copy of t with t[slices] = src, src broadcast to the slice's shape
(NumPy's assignment to a basic slice).

```fides
pub fn tensor_slice_assign(t: Tensor, starts: Vec<i64>, stops: Vec<i64>, steps: Vec<i64>, src: Tensor) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `starts`: `Vec<i64>`
- `stops`: `Vec<i64>`
- `steps`: `Vec<i64>`
- `src`: `Tensor`

**Returns:** `Tensor`

*Defined at line 437*

---

## tensor_select

t.select(axis, index) / np.take(t, index, axis) with one index: the
axis removed.

```fides
pub fn tensor_select(t: Tensor, axis: i64, index: i64) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `axis`: `i64`
- `index`: `i64`

**Returns:** `Tensor`

*Defined at line 455*

---

## tensor_narrow

torch.narrow: `length` elements of the axis from `start` (negative
from the end).

```fides
pub fn tensor_narrow(t: Tensor, axis: i64, start: i64, length: i64) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `axis`: `i64`
- `start`: `i64`
- `length`: `i64`

**Returns:** `Tensor`

*Defined at line 473*

---

## tensor_index_select

np.take(t, idx, axis) / torch.index_select: the slices at the indices
(negative from the end, repeats allowed), in their order.

```fides
pub fn tensor_index_select(t: Tensor, axis: i64, idx: Vec<i64>) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `axis`: `i64`
- `idx`: `Vec<i64>`

**Returns:** `Tensor`

*Defined at line 517*

---

## tensor_take

np.take(t, idx): elements of the flattened tensor, a 1-D result.

```fides
pub fn tensor_take(t: Tensor, idx: Vec<i64>) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `idx`: `Vec<i64>`

**Returns:** `Tensor`

*Defined at line 531*

---

## tensor_gather

torch.gather / np.take_along_axis: out[p] = t[p with p[axis] =
index[p]], out shaped as index (same number of dimensions as t, no
larger than t off the axis); negative indices from the end.

```fides
pub fn tensor_gather(t: Tensor, axis: i64, index: Tensor) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `axis`: `i64`
- `index`: `Tensor`

**Returns:** `Tensor`

*Defined at line 560*

---

## tensor_scatter

torch.scatter / np.put_along_axis: a copy of t with out[p with p[axis]
= index[p]] = src[p] for every p of index (in row-major order: of a
repeated target the last write stays, as np.put_along_axis).

```fides
pub fn tensor_scatter(t: Tensor, axis: i64, index: Tensor, src: Tensor) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `axis`: `i64`
- `index`: `Tensor`
- `src`: `Tensor`

**Returns:** `Tensor`

*Defined at line 609*

---

## tensor_scatter_add

torch.scatter_add / np.add.at along an axis: like tensor_scatter, the
values added, a repeated target accumulating (in row-major order of
index, the order np.add.at adds in).

```fides
pub fn tensor_scatter_add(t: Tensor, axis: i64, index: Tensor, src: Tensor) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `axis`: `i64`
- `index`: `Tensor`
- `src`: `Tensor`

**Returns:** `Tensor`

*Defined at line 616*

---

## tensor_index_put

t[index] = values with advanced indexing, or with accumulate np.add.at
/ torch.index_put_(accumulate=True): index is [k, m] (row r the
coordinates of the first m dimensions; a 1-D index is [k, 1]), values
broadcast to [k] + shape[m:]. A repeated coordinate keeps the last
value, or with accumulate adds them all, in row order.

```fides
pub fn tensor_index_put(t: Tensor, index: Tensor, values: Tensor, accumulate: bool) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `index`: `Tensor`
- `values`: `Tensor`
- `accumulate`: `bool`

**Returns:** `Tensor`

*Defined at line 625*

---

## tensor_nonzero

np.argwhere / torch.nonzero: the coordinates of the nonzero elements
(a NaN counts), [k, ndim], in row-major order.

```fides
pub fn tensor_nonzero(t: Tensor) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`

**Returns:** `Tensor`

*Defined at line 681*

---

## tensor_mask_error

The error a mask of the wrong shape gives ("" when the shapes are the
same): what tensor_masked_select, tensor_masked_fill and
tensor_masked_assign panic with.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert_eq(tensor_mask_error(zeros(tensor_index_of2(2, 3)), zeros(tensor_index_of2(3, 2))),
          "mask of shape [3, 2] for a tensor of shape [2, 3]");
```

```fides
pub fn tensor_mask_error(t: Tensor, mask: Tensor) -> str {
```

**Parameters:**

- `t`: `Tensor`
- `mask`: `Tensor`

**Returns:** `str`

*Defined at line 712*

---

## tensor_masked_select

t[mask] (NumPy): the elements where mask is nonzero, a 1-D result in
row-major order. The mask must have t's shape.

```fides
pub fn tensor_masked_select(t: Tensor, mask: Tensor) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `mask`: `Tensor`

**Returns:** `Tensor`

*Defined at line 730*

---

## tensor_masked_fill

A copy of t with value where mask is nonzero (t[mask] = value). The
mask must have t's shape.

```fides
pub fn tensor_masked_fill(t: Tensor, mask: Tensor, value: f64) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `mask`: `Tensor`
- `value`: `f64`

**Returns:** `Tensor`

*Defined at line 747*

---

## tensor_masked_assign

A copy of t with t[mask] = values (NumPy): values is 1-D, one per
nonzero of the mask in row-major order, or a single value for all.

```fides
pub fn tensor_masked_assign(t: Tensor, mask: Tensor, values: Tensor) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `mask`: `Tensor`
- `values`: `Tensor`

**Returns:** `Tensor`

*Defined at line 763*

---

## tensor_broadcast_shape

The shape a and b broadcast to (NumPy's rules: dimensions from the
right, equal or one of them 1); panics naming both shapes when they
cannot.

```fides
pub fn tensor_broadcast_shape(a: &Vec<i64>, b: &Vec<i64>) -> Vec<i64> {
```

**Parameters:**

- `a`: `&Vec<i64>`
- `b`: `&Vec<i64>`

**Returns:** `Vec<i64>`

*Defined at line 800*

---

## tensor_where

np.where(cond, a, b): a where cond is nonzero, else b, the three
broadcast together.

```fides
pub fn tensor_where(cond: Tensor, a: Tensor, b: Tensor) -> Tensor {
```

**Parameters:**

- `cond`: `Tensor`
- `a`: `Tensor`
- `b`: `Tensor`

**Returns:** `Tensor`

*Defined at line 875*

---

## tensor_expand

np.broadcast_to / torch.expand: t repeated along its size-1 (or
missing leading) dimensions to the shape; -1 in the shape keeps t's
size (torch).

```fides
pub fn tensor_expand(t: Tensor, sh: Vec<i64>) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `sh`: `Vec<i64>`

**Returns:** `Tensor`

*Defined at line 899*

---

## tensor_concat

np.concatenate / torch.cat along an axis: the shapes equal except on
the axis.

```fides
pub fn tensor_concat(ts: Vec<Tensor>, axis: i64) -> Tensor {
```

**Parameters:**

- `ts`: `Vec<Tensor>`
- `axis`: `i64`

**Returns:** `Tensor`

*Defined at line 920*

---

## tensor_stack

np.stack / torch.stack: the tensors (all of one shape) along a new
axis (in [-(ndim+1), ndim]).

```fides
pub fn tensor_stack(ts: Vec<Tensor>, axis: i64) -> Tensor {
```

**Parameters:**

- `ts`: `Vec<Tensor>`
- `axis`: `i64`

**Returns:** `Tensor`

*Defined at line 983*

---

## tensor_split

torch.split with a list: pieces of the given sizes along the axis
(they must add up to its size).

```fides
pub fn tensor_split(t: Tensor, sizes: Vec<i64>, axis: i64) -> Vec<Tensor> {
```

**Parameters:**

- `t`: `Tensor`
- `sizes`: `Vec<i64>`
- `axis`: `i64`

**Returns:** `Vec<Tensor>`

*Defined at line 1004*

---

## tensor_split_size

torch.split with an int: pieces of `size` along the axis, the last
smaller when the axis does not divide.

```fides
pub fn tensor_split_size(t: Tensor, size: i64, axis: i64) -> Vec<Tensor> {
```

**Parameters:**

- `t`: `Tensor`
- `size`: `i64`
- `axis`: `i64`

**Returns:** `Vec<Tensor>`

*Defined at line 1038*

---

## tensor_chunk

torch.chunk: at most `chunks` pieces of ceil(n / chunks) along the
axis (fewer when the last ones would be empty).

```fides
pub fn tensor_chunk(t: Tensor, chunks: i64, axis: i64) -> Vec<Tensor> {
```

**Parameters:**

- `t`: `Tensor`
- `chunks`: `i64`
- `axis`: `i64`

**Returns:** `Vec<Tensor>`

*Defined at line 1059*

---

## tensor_pad

np.pad: before[k] and after[k] elements added at each end of
dimension k, filled with `value` (PAD_CONSTANT), the mirror image
without the edge (PAD_REFLECT), the edge value (PAD_EDGE) or the
other end (PAD_WRAP).

```fides
pub fn tensor_pad(t: Tensor, before: Vec<i64>, after: Vec<i64>, mode: i64, value: f64) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `before`: `Vec<i64>`
- `after`: `Vec<i64>`
- `mode`: `i64`
- `value`: `f64`

**Returns:** `Tensor`

*Defined at line 1112*

---

## tensor_flip

np.flip / torch.flip over the axes listed.

```fides
pub fn tensor_flip(t: Tensor, axes: Vec<i64>) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `axes`: `Vec<i64>`

**Returns:** `Tensor`

*Defined at line 1165*

---

## tensor_roll

np.roll: the elements shifted `shift` places along the axis (or over
the flattened tensor when axis is TENSOR_NONE), those past the end
coming back at the start.

```fides
pub fn tensor_roll(t: Tensor, shift: i64, axis: i64) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `shift`: `i64`
- `axis`: `i64`

**Returns:** `Tensor`

*Defined at line 1199*

---

## tensor_tile

np.tile: t repeated reps[k] times along dimension k (reps and the
shape aligned from the right, the shorter padded with 1s).

```fides
pub fn tensor_tile(t: Tensor, reps: Vec<i64>) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `reps`: `Vec<i64>`

**Returns:** `Tensor`

*Defined at line 1232*

---

## tensor_repeat

np.repeat / torch.repeat_interleave along an axis: element i repeated
repeats[i] times (one count for all, or one per element of the axis).

```fides
pub fn tensor_repeat(t: Tensor, repeats: Vec<i64>, axis: i64) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `repeats`: `Vec<i64>`
- `axis`: `i64`

**Returns:** `Tensor`

*Defined at line 1285*

---

## tensor_permute

np.transpose(t, axes) / torch.permute: dimension k of the result is
dimension axes[k] of t.

```fides
pub fn tensor_permute(t: Tensor, axes: Vec<i64>) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `axes`: `Vec<i64>`

**Returns:** `Tensor`

*Defined at line 1314*

---

## tensor_squeeze

np.squeeze: the size-1 dimension `axis` removed (panics when it is not
1), or every size-1 dimension when axis is TENSOR_NONE.

```fides
pub fn tensor_squeeze(t: Tensor, axis: i64) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `axis`: `i64`

**Returns:** `Tensor`

*Defined at line 1354*

---

## tensor_unsqueeze

np.expand_dims / torch.unsqueeze: a size-1 dimension inserted at axis
(in [-(ndim+1), ndim]).

```fides
pub fn tensor_unsqueeze(t: Tensor, axis: i64) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `axis`: `i64`

**Returns:** `Tensor`

*Defined at line 1383*

---

## tensor_tril

np.tril: the elements above diagonal k of the last two dimensions set
to 0 (k = 0 the main diagonal, k > 0 above it).

```fides
pub fn tensor_tril(t: Tensor, k: i64) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `k`: `i64`

**Returns:** `Tensor`

*Defined at line 1430*

---

## tensor_triu

np.triu: the elements below diagonal k of the last two dimensions set
to 0.

```fides
pub fn tensor_triu(t: Tensor, k: i64) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `k`: `i64`

**Returns:** `Tensor`

*Defined at line 1436*

---

## tensor_diagonal

np.diagonal(t, offset) (axes 0 and 1): t[i, i + offset, ...] for each
i, the diagonal as the last dimension of the result (the other
dimensions before it, in order).

```fides
pub fn tensor_diagonal(t: Tensor, offset: i64) -> Tensor {
```

**Parameters:**

- `t`: `Tensor`
- `offset`: `i64`

**Returns:** `Tensor`

*Defined at line 1443*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

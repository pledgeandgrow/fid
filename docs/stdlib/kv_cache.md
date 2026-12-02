[All modules](index.md)

# kv_cache -- Fides Documentation

`use kv_cache;` — attention caches for decoding (ML9; aiml-roadmap AI38).

## The paged cache (AI38)

- `KvPool`: blocks of `block_size` positions, each holding every layer's
  key and value rows (`heads * head_dim` f64) for them; allocated once
  (`kvp_new`, or `kvp_new_budget(budget_bytes, ...)`: the largest pool
  within the N of `region kv_cache r with budget(N)`).
- `KvSeq`: a sequence's block table. `kvp_reserve(pool, seq, n)` gives it
  room for n more positions (one for a decode step, the prompt for a
  prefill; false when the pool is out of blocks), `kvp_write(pool, seq,
  layer, pos, k, v)`, `kvp_read_k/v(pool, seq, layer, pos)`.
- Sliding window: with `window` W a query at t sees t - W + 1 .. t, and
  reserving frees the blocks behind the window; `kvp_evict_before`,
  `kvp_free_seq` free explicitly. `kvp_blocks_used`, `kvp_peak_blocks`,
  `kvp_bytes`, `kvp_block_bytes` report the memory.
- `kvp_attend(pool, seq, layer, q, pos)` reads the window's rows and runs
  `kv_attention`, the same kernel an attention without a cache uses, so the
  two give the same bits.

## Verified

`tests/ml/test_kv_cache_paged.fd`: a toy decoder generating with the cache
(prefill, then decode steps) and without it gives the same logits bit for
bit at every step, equal to NumPy's within 1e-12, with and without a
window; two sequences in one pool; freeing; a full pool refusing.
`test_kv_cache_long.fd`: 32,768 positions in a pool sized from
`budget(65536)` with a window of 256: 65,536 bytes of storage, at most 17
blocks (17,408 bytes) in use; the windowed attention from the cache equals
the one computed without it and the full attention masked to the window.

## The ML9 builtins

`kv_cache_new`, `kv_cache_append`, `kv_cache_get`, `kv_cache_len`,
`kv_cache_clear`, `kv_cache_evict`: unchanged (tests/bootstrap/test_kv_cache.fd).

## Contents

- [kv_cache_new](#kv_cache_new) (function)
- [kv_cache_append](#kv_cache_append) (function)
- [kv_cache_get](#kv_cache_get) (function)
- [kv_cache_len](#kv_cache_len) (function)
- [kv_cache_clear](#kv_cache_clear) (function)
- [kv_cache_evict](#kv_cache_evict) (function)
- [KvPool](#KvPool) (struct)
- [KvSeq](#KvSeq) (struct)
- [kvp_block_bytes](#kvp_block_bytes) (function)
- [kvp_new](#kvp_new) (function)
- [kvp_new_budget](#kvp_new_budget) (function)
- [kvp_bytes](#kvp_bytes) (function)
- [kvp_blocks_used](#kvp_blocks_used) (function)
- [kvp_peak_blocks](#kvp_peak_blocks) (function)
- [kvp_seq_new](#kvp_seq_new) (function)
- [kvp_evict_before](#kvp_evict_before) (function)
- [kvp_reserve](#kvp_reserve) (function)
- [kvp_free_seq](#kvp_free_seq) (function)
- [kvp_write](#kvp_write) (function)
- [kvp_read_k](#kvp_read_k) (function)
- [kvp_read_v](#kvp_read_v) (function)
- [kv_window_start](#kv_window_start) (function)
- [kv_attention](#kv_attention) (function)
- [kvp_attend](#kvp_attend) (function)

## kv_cache_new

Create a new KV cache.
num_layers: number of transformer layers
max_seq_len: maximum sequence length (tokens)
window_size: sliding window size (0 = no window)
head_dim: dimension of each attention head


*Example -- run as a test by `scripts/doctest.py`:*

```fides
use tensor;
val c = kv_cache_new(2, 8, 0, 2);
var s: Vec<i64> = Vec::new();
s.push(3); s.push(2);
kv_cache_append(c, 0, ones(s), ones(s));
assert_eq(kv_cache_len(c, 0), 3);
assert_eq(kv_cache_len(c, 1), 0);
kv_cache_clear(c);
assert_eq(kv_cache_len(c, 0), 0);
```

```fides
pub fn kv_cache_new(num_layers: i64, max_seq_len: i64, window_size: i64, head_dim: i64) -> i64 {
```

**Parameters:**

- `num_layers`: `i64`
- `max_seq_len`: `i64`
- `window_size`: `i64`
- `head_dim`: `i64`

**Returns:** `i64`

*Defined at line 39*

---

## kv_cache_append

Append K and V tensors for a given layer.

```fides
pub fn kv_cache_append(cache: i64, layer: i64, k: Tensor, v: Tensor) -> void {
```

**Parameters:**

- `cache`: `i64`
- `layer`: `i64`
- `k`: `Tensor`
- `v`: `Tensor`

**Returns:** `void`

*Defined at line 44*

---

## kv_cache_get

Get K and V for a layer as a concatenated tensor.

```fides
pub fn kv_cache_get(cache: i64, layer: i64) -> Tensor {
```

**Parameters:**

- `cache`: `i64`
- `layer`: `i64`

**Returns:** `Tensor`

*Defined at line 49*

---

## kv_cache_len

Get current sequence length for a layer.

```fides
pub fn kv_cache_len(cache: i64, layer: i64) -> i64 {
```

**Parameters:**

- `cache`: `i64`
- `layer`: `i64`

**Returns:** `i64`

*Defined at line 54*

---

## kv_cache_clear

Clear all layers.

```fides
pub fn kv_cache_clear(cache: i64) -> void {
```

**Parameters:**

- `cache`: `i64`

**Returns:** `void`

*Defined at line 59*

---

## kv_cache_evict

Evict the oldest n tokens from all layers (sliding window).

```fides
pub fn kv_cache_evict(cache: i64, n: i64) -> void {
```

**Parameters:**

- `cache`: `i64`
- `n`: `i64`

**Returns:** `void`

*Defined at line 64*

---

## KvPool

A pool of blocks. Block b holds, for every layer, the keys and the
values of block_size positions, each a row of heads * head_dim f64
(row-major: head, then dimension). The storage is allocated once, at
kvp_new: num_blocks * kvp_block_bytes(..) bytes for keys and values.

```fides
pub struct KvPool {
```

**Fields:**

| Name | Type |
|------|------|
| `num_layers` | `i64` |
| `num_heads` | `i64` |
| `head_dim` | `i64` |
| `block_size` | `i64` |
| `num_blocks` | `i64` |
| `window` | `i64` |
| `k` | `Vec<f64>` |
| `v` | `Vec<f64>` |
| `free` | `Vec<i64>` |
| `used` | `i64` |
| `peak` | `i64` |

*Defined at line 74*

---

## KvSeq

One sequence's view of the pool: positions first .. len - 1 are held,
in blocks[i] for logical block base + i (position p is in logical
block p / block_size, slot p % block_size).

```fides
pub struct KvSeq {
```

**Fields:**

| Name | Type |
|------|------|
| `id` | `i64` |
| `len` | `i64` |
| `first` | `i64` |
| `base` | `i64` |
| `blocks` | `Vec<i64>` |

*Defined at line 94*

---

## kvp_block_bytes

The bytes one block takes: keys and values of block_size positions for
every layer, f64.

```fides
pub fn kvp_block_bytes(num_layers: i64, num_heads: i64, head_dim: i64, block_size: i64) -> i64 {
```

**Parameters:**

- `num_layers`: `i64`
- `num_heads`: `i64`
- `head_dim`: `i64`
- `block_size`: `i64`

**Returns:** `i64`

*Defined at line 104*

---

## kvp_new

A pool of num_blocks blocks.

```fides
pub fn kvp_new(num_layers: i64, num_heads: i64, head_dim: i64, block_size: i64, num_blocks: i64, window: i64) -> KvPool {
```

**Parameters:**

- `num_layers`: `i64`
- `num_heads`: `i64`
- `head_dim`: `i64`
- `block_size`: `i64`
- `num_blocks`: `i64`
- `window`: `i64`

**Returns:** `KvPool`

*Defined at line 109*

---

## kvp_new_budget

The largest pool that fits in budget_bytes (the N of `region kv_cache
r with budget(N)`): budget / kvp_block_bytes blocks. Panics when not
even one block fits, or when the window needs more blocks than fit
(window / block_size + 1 for one sequence).

```fides
pub fn kvp_new_budget(budget_bytes: i64, num_layers: i64, num_heads: i64, head_dim: i64, block_size: i64, window: i64) -> KvPool {
```

**Parameters:**

- `budget_bytes`: `i64`
- `num_layers`: `i64`
- `num_heads`: `i64`
- `head_dim`: `i64`
- `block_size`: `i64`
- `window`: `i64`

**Returns:** `KvPool`

*Defined at line 129*

---

## kvp_bytes

The bytes the pool's storage takes (keys and values).

```fides
pub fn kvp_bytes(p: &KvPool) -> i64 {
```

**Parameters:**

- `p`: `&KvPool`

**Returns:** `i64`

*Defined at line 142*

---

## kvp_blocks_used

Blocks in use now, and the most ever in use at once.

```fides
pub fn kvp_blocks_used(p: &KvPool) -> i64 {
```

**Parameters:**

- `p`: `&KvPool`

**Returns:** `i64`

*Defined at line 147*

---

## kvp_peak_blocks

```fides
pub fn kvp_peak_blocks(p: &KvPool) -> i64 {
```

**Parameters:**

- `p`: `&KvPool`

**Returns:** `i64`

*Defined at line 151*

---

## kvp_seq_new

An empty sequence.

```fides
pub fn kvp_seq_new(id: i64) -> KvSeq {
```

**Parameters:**

- `id`: `i64`

**Returns:** `KvSeq`

*Defined at line 156*

---

## kvp_evict_before

Frees the blocks of s that hold only positions before `pos` (those
positions can no longer be read).

```fides
pub fn kvp_evict_before(p: &mut KvPool, s: &mut KvSeq, pos: i64) {
```

**Parameters:**

- `p`: `&mut KvPool`
- `s`: `&mut KvSeq`
- `pos`: `i64`

*Defined at line 173*

---

## kvp_reserve

Room for n more positions (s.len .. s.len + n - 1): a decode step is
n = 1, a prefill the prompt's length. With a window, the positions no
query from s.len on can see are evicted first. False (and nothing
changed but that eviction) when the pool has too few free blocks: the
caller frees or preempts a sequence.

```fides
pub fn kvp_reserve(p: &mut KvPool, s: &mut KvSeq, n: i64) -> bool {
```

**Parameters:**

- `p`: `&mut KvPool`
- `s`: `&mut KvSeq`
- `n`: `i64`

**Returns:** `bool`

*Defined at line 202*

---

## kvp_free_seq

Gives every block of s back to the pool; s is empty after.

```fides
pub fn kvp_free_seq(p: &mut KvPool, s: &mut KvSeq) {
```

**Parameters:**

- `p`: `&mut KvPool`
- `s`: `&mut KvSeq`

*Defined at line 237*

---

## kvp_write

Writes the key and value rows (heads * head_dim each) of a position of
a layer; the position must be reserved.

```fides
pub fn kvp_write(p: &mut KvPool, s: &KvSeq, layer: i64, pos: i64, k: &Vec<f64>, v: &Vec<f64>) {
```

**Parameters:**

- `p`: `&mut KvPool`
- `s`: `&KvSeq`
- `layer`: `i64`
- `pos`: `i64`
- `k`: `&Vec<f64>`
- `v`: `&Vec<f64>`

*Defined at line 264*

---

## kvp_read_k

The key row of (layer, pos).

```fides
pub fn kvp_read_k(p: &KvPool, s: &KvSeq, layer: i64, pos: i64) -> Vec<f64> {
```

**Parameters:**

- `p`: `&KvPool`
- `s`: `&KvSeq`
- `layer`: `i64`
- `pos`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 279*

---

## kvp_read_v

The value row of (layer, pos).

```fides
pub fn kvp_read_v(p: &KvPool, s: &KvSeq, layer: i64, pos: i64) -> Vec<f64> {
```

**Parameters:**

- `p`: `&KvPool`
- `s`: `&KvSeq`
- `layer`: `i64`
- `pos`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 291*

---

## kv_window_start

The first position a query at `pos` attends to: 0, or pos - window + 1
with a window.

```fides
pub fn kv_window_start(pos: i64, window: i64) -> i64 {
```

**Parameters:**

- `pos`: `i64`
- `window`: `i64`

**Returns:** `i64`

*Defined at line 304*

---

## kv_attention

Multi-head attention of one query over n rows of keys and values
(each row heads * head_dim, row-major), the rows before `lo` masked
out (a -inf score: they take no part): for each head, softmax(q . k /
sqrt(head_dim)) over the rows lo .. n - 1, times the values. The one
kernel of the cached and the uncached paths.

```fides
pub fn kv_attention(q: &Vec<f64>, keys: &Vec<f64>, values: &Vec<f64>, n: i64, heads: i64, dim: i64, lo: i64) -> Vec<f64> {
```

**Parameters:**

- `q`: `&Vec<f64>`
- `keys`: `&Vec<f64>`
- `values`: `&Vec<f64>`
- `n`: `i64`
- `heads`: `i64`
- `dim`: `i64`
- `lo`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 316*

---

## kvp_attend

Attention of the query at position `pos` (a row of heads * head_dim)
over the cached keys and values of a layer: positions
kv_window_start(pos, window) .. pos, read from the blocks, through
kv_attention.

```fides
pub fn kvp_attend(p: &KvPool, s: &KvSeq, layer: i64, q: &Vec<f64>, pos: i64) -> Vec<f64> {
```

**Parameters:**

- `p`: `&KvPool`
- `s`: `&KvSeq`
- `layer`: `i64`
- `q`: `&Vec<f64>`
- `pos`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 367*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

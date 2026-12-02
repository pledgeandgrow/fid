[All modules](index.md)

# safetensors -- Fides Documentation

The safetensors weight-file format (HuggingFace): `u64le header length | JSON header | tensor data` (aiml-roadmap AI25).

- **Reading, checked as the reference checks** (`st_parse(bytes)`, `st_map(path)`): the header length (at most 100,000,000 bytes, inside the file), UTF-8, JSON whose tensor entries have a known dtype, a shape and two `data_offsets` of unsigned integers (other fields ignored, a repeated field refused, a repeated tensor name: the last counts), `__metadata__` an object of strings or null, and `data_offsets` that tile the data with no gap and no overlap — sorted by offset, each the size its shape and dtype give (F4 is 4 bits, the F6 kinds 6), the last ending at the end of the file. A refused file has `ok` false and `err` saying why. Rust safetensors 0.8 (`safetensors.deserialize`) gives the same verdict on the 54 files of `tests/ml/data/safetensors/bad_*.safetensors`.
- **Memory map**: `st_map` opens the file through `fs.fd`'s `FileView`: its pages are mapped where the back end maps files (seen mapped in `tests/ml/test_safetensors_read.fd` on `ccompile` and on `emit` for Windows; fs.fd also maps on native Linux) and read once where it does not (`fid run`); `v.mapped` says which. `st_map_bytes` and `st_map_convert` read one tensor in place.
- **The dtype chosen at load**: `st_convert(&bytes, &t, "F32")` (or `st_map_convert`) gives a tensor's elements in F64, F32, F16 or BF16 from any float, integer or BOOL dtype, rounded to nearest even with integer arithmetic only (the same bits on every back end); NaNs as NumPy and the x86 conversions give them, a NaN to bf16 being the quiet NaN of its sign (ml_dtypes). `st_values` gives f64 values. The bit conversions (`st_f16_to_f32_bits`, `st_f32_to_f16_bits`, `st_f32_to_bf16_bits`, `st_f64_to_f32_bits`, ...) are public.
- **Writing**: `st_writer`, `st_put` (raw bytes), `st_put_f64/f32/f16/bf16` (values rounded to the dtype), `st_put_ints`, `st_put_meta`, then `st_bytes` / `st_save`: tensors sorted by dtype (largest first) then name, the header padded with spaces to a multiple of 8 — byte for byte what `safetensors.numpy.save` / `safetensors.torch.save` write (metadata keys are written sorted; the reference writes them in hash order).
- **The first reader** (`st_open`, `st_tensor`, `st_f32`, `st_int`, ...) is kept unchanged: `st_open` only checks that the header is a JSON object and `st_tensor` checks each tensor on its own; `st_tensor` also takes a file from `st_parse` / `st_map`.

Tests (`bash tests/ml/check.sh safetensors_read safetensors_bad safetensors_write`); `python tests/ml/oracle/check_io_python.py` has Fides write files and loads them with `safetensors.numpy.load_file` and `safetensors.torch.load_file`.

## Contents

- [StFile](#StFile) (struct)
- [st_open](#st_open) (function)
- [st_names](#st_names) (function)
- [st_dtype_size](#st_dtype_size) (function)
- [StTensor](#StTensor) (struct)
- [st_tensor](#st_tensor) (function)
- [st_elems](#st_elems) (function)
- [st_f32bits_f64](#st_f32bits_f64) (function)
- [st_f32](#st_f32) (function)
- [st_f16_f32](#st_f16_f32) (function)
- [st_bf16_f32](#st_bf16_f32) (function)
- [st_f16](#st_f16) (function)
- [st_bf16](#st_bf16) (function)
- [st_f64](#st_f64) (function)
- [st_int](#st_int) (function)
- [st_uint](#st_uint) (function)
- [st_meta](#st_meta) (function)
- [st_f16_to_f32_bits](#st_f16_to_f32_bits) (function)
- [st_bf16_to_f32_bits](#st_bf16_to_f32_bits) (function)
- [st_f32_to_f64_bits](#st_f32_to_f64_bits) (function)
- [st_f64_to_f32_bits](#st_f64_to_f32_bits) (function)
- [st_f64_to_f16_bits](#st_f64_to_f16_bits) (function)
- [st_f32_to_f16_bits](#st_f32_to_f16_bits) (function)
- [st_f32_to_bf16_bits](#st_f32_to_bf16_bits) (function)
- [st_f64_to_bf16_bits](#st_f64_to_bf16_bits) (function)
- [st_dtypes](#st_dtypes) (function)
- [st_dtype_rank](#st_dtype_rank) (function)
- [st_dtype_bits](#st_dtype_bits) (function)
- [ST_MAX_HEADER](#ST_MAX_HEADER) (const)
- [st_index](#st_index) (function)
- [st_check_header](#st_check_header) (function)
- [st_parse](#st_parse) (function)
- [st_meta_get](#st_meta_get) (function)
- [StView](#StView) (struct)
- [st_map](#st_map) (function)
- [st_map_byte](#st_map_byte) (function)
- [st_map_bytes](#st_map_bytes) (function)
- [st_map_convert](#st_map_convert) (function)
- [st_unmap](#st_unmap) (function)
- [StData](#StData) (struct)
- [st_word_at](#st_word_at) (function)
- [st_bits](#st_bits) (function)
- [st_conv](#st_conv) (function)
- [st_convert](#st_convert) (function)
- [st_values](#st_values) (function)
- [StWriter](#StWriter) (struct)
- [st_writer](#st_writer) (function)
- [st_put](#st_put) (function)
- [st_put_f32](#st_put_f32) (function)
- [st_put_f64](#st_put_f64) (function)
- [st_put_f16](#st_put_f16) (function)
- [st_put_bf16](#st_put_bf16) (function)
- [st_put_ints](#st_put_ints) (function)
- [st_put_meta](#st_put_meta) (function)
- [st_bytes](#st_bytes) (function)
- [st_save](#st_save) (function)

## StFile

```fides
pub struct StFile {
```

**Fields:**

| Name | Type |
|------|------|
| `ok` | `bool` |
| `header` | `str` |
| `data_off` | `i64` |
| `names` | `Vec<str>` |
| `err` | `str` |
| `infos` | `Vec<StTensor>` |
| `meta_keys` | `Vec<str>` |
| `meta_vals` | `Vec<str>,  // st_parse / st_map: __metadata__, decoded` |

*Defined at line 37*

---

## st_open

Parse the file bytes. Returns ok=false on any malformed field.

```fides
pub fn st_open(b: Vec<i64>) -> StFile {
```

**Parameters:**

- `b`: `Vec<i64>`

**Returns:** `StFile`

*Defined at line 73*

---

## st_names

Names of all tensors in the file.

```fides
pub fn st_names(st: StFile) -> Vec<str> {
```

**Parameters:**

- `st`: `StFile`

**Returns:** `Vec<str>`

*Defined at line 113*

---

## st_dtype_size

Bytes per element for a safetensors dtype string, or 0 if unknown.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert_eq(st_dtype_size("F32"), 4);
assert_eq(st_dtype_size("BF16"), 2);
assert_eq(st_dtype_size("??"), 0);
assert(st_f32bits_f64(0x3F800000) == 1.0);
assert(st_f32bits_f64(0xC0000000) == -2.0);
assert(st_f16_f32(0x3C00) == 1.0);
assert(st_bf16_f32(0x3F80) == 1.0);
```

```fides
pub fn st_dtype_size(dt: str) -> i64 {
```

**Parameters:**

- `dt`: `str`

**Returns:** `i64`

*Defined at line 129*

---

## StTensor

```fides
pub struct StTensor {
```

**Fields:**

| Name | Type |
|------|------|
| `found` | `bool` |
| `dtype` | `str` |
| `shape` | `Vec<i64>` |
| `data_begin` | `i64` |
| `data_end` | `i64` |

*Defined at line 154*

---

## st_tensor

Look up a tensor by name; found=false when absent or malformed. A
zero-length dimension is an empty tensor (0 elements, no data).

```fides
pub fn st_tensor(b: Vec<i64>, st: StFile, name: str) -> StTensor {
```

**Parameters:**

- `b`: `Vec<i64>`
- `st`: `StFile`
- `name`: `str`

**Returns:** `StTensor`

*Defined at line 189*

---

## st_elems

Element count implied by the shape.

```fides
pub fn st_elems(t: StTensor) -> i64 {
```

**Parameters:**

- `t`: `StTensor`

**Returns:** `i64`

*Defined at line 266*

---

## st_f32bits_f64

Decode IEEE f32 bits to f64 in pure math (the interp has no
f32-from-bits primitive). sign|exp(8)|man(23), normals/subnormals.
inf/nan return the largest finite magnitude with sign.

```fides
pub fn st_f32bits_f64(bits: i64) -> f64 {
```

**Parameters:**

- `bits`: `i64`

**Returns:** `f64`

*Defined at line 289*

---

## st_f32

f32 element i of a tensor whose dtype is F32.

```fides
pub fn st_f32(b: Vec<i64>, t: StTensor, i: i64) -> f64 {
```

**Parameters:**

- `b`: `Vec<i64>`
- `t`: `StTensor`
- `i`: `i64`

**Returns:** `f64`

*Defined at line 311*

---

## st_f16_f32

IEEE f16 bits -> f64 value.

```fides
pub fn st_f16_f32(bits: i64) -> f64 {
```

**Parameters:**

- `bits`: `i64`

**Returns:** `f64`

*Defined at line 347*

---

## st_bf16_f32

bf16 -> f64: it's just the top half of the f32 word.

```fides
pub fn st_bf16_f32(bits: i64) -> f64 {
```

**Parameters:**

- `bits`: `i64`

**Returns:** `f64`

*Defined at line 352*

---

## st_f16

f16 element i.

```fides
pub fn st_f16(b: Vec<i64>, t: StTensor, i: i64) -> f64 {
```

**Parameters:**

- `b`: `Vec<i64>`
- `t`: `StTensor`
- `i`: `i64`

**Returns:** `f64`

*Defined at line 357*

---

## st_bf16

bf16 element i.

```fides
pub fn st_bf16(b: Vec<i64>, t: StTensor, i: i64) -> f64 {
```

**Parameters:**

- `b`: `Vec<i64>`
- `t`: `StTensor`
- `i`: `i64`

**Returns:** `f64`

*Defined at line 362*

---

## st_f64

```fides
pub fn st_f64(b: Vec<i64>, t: StTensor, i: i64) -> f64 {
```

**Parameters:**

- `b`: `Vec<i64>`
- `t`: `StTensor`
- `i`: `i64`

**Returns:** `f64`

*Defined at line 368*

---

## st_int

Integer element i (I8..I64, sign-extended).

```fides
pub fn st_int(b: Vec<i64>, t: StTensor, i: i64) -> i64 {
```

**Parameters:**

- `b`: `Vec<i64>`
- `t`: `StTensor`
- `i`: `i64`

**Returns:** `i64`

*Defined at line 375*

---

## st_uint

Unsigned element i (U8..U32; U64 truncated to lo32 — document it).

```fides
pub fn st_uint(b: Vec<i64>, t: StTensor, i: i64) -> i64 {
```

**Parameters:**

- `b`: `Vec<i64>`
- `t`: `StTensor`
- `i`: `i64`

**Returns:** `i64`

*Defined at line 408*

---

## st_meta

__metadata__ object value for key, or "" — metadata stays a JSON
string the caller interprets.

```fides
pub fn st_meta(st: StFile, key: str) -> str {
```

**Parameters:**

- `st`: `StFile`
- `key`: `str`

**Returns:** `str`

*Defined at line 422*

---

## st_f16_to_f32_bits

f16 bits -> f32 bits, exactly (NumPy's npy_halfbits_to_floatbits).


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert_eq(st_f16_to_f32_bits(0x3C00), 0x3F800000);
assert_eq(st_f16_to_f32_bits(0x0001), 0x33800000);
assert_eq(st_f16_to_f32_bits(0xFC00), 0xFF800000);
assert_eq(st_f32_to_f16_bits(0x33800000), 0x0001);
assert_eq(st_f32_to_f16_bits(0x477FF000), 0x7C00);
assert_eq(st_f32_to_bf16_bits(0x3F808000), 0x3F80);
assert_eq(st_f32_to_bf16_bits(0x3F818000), 0x3F82);
assert_eq(st_f64_to_f32_bits(0x3FF0000010000000), 0x3F800000);
assert_eq(st_f64_to_f32_bits(0x3FF0000030000000), 0x3F800002);
```

```fides
pub fn st_f16_to_f32_bits(h: i64) -> i64 {
```

**Parameters:**

- `h`: `i64`

**Returns:** `i64`

*Defined at line 456*

---

## st_bf16_to_f32_bits

bf16 bits -> f32 bits (the top half of the word).

```fides
pub fn st_bf16_to_f32_bits(h: i64) -> i64 {
```

**Parameters:**

- `h`: `i64`

**Returns:** `i64`

*Defined at line 481*

---

## st_f32_to_f64_bits

```fides
pub fn st_f32_to_f64_bits(f: i64, quiet: bool) -> i64 {
```

**Parameters:**

- `f`: `i64`
- `quiet`: `bool`

**Returns:** `i64`

*Defined at line 488*

---

## st_f64_to_f32_bits

```fides
pub fn st_f64_to_f32_bits(b: i64) -> i64 {
```

**Parameters:**

- `b`: `i64`

**Returns:** `i64`

*Defined at line 594*

---

## st_f64_to_f16_bits

```fides
pub fn st_f64_to_f16_bits(b: i64) -> i64 {
```

**Parameters:**

- `b`: `i64`

**Returns:** `i64`

*Defined at line 604*

---

## st_f32_to_f16_bits

f32 bits -> f16 bits, rounded to nearest even (NumPy's
npy_floatbits_to_halfbits).

```fides
pub fn st_f32_to_f16_bits(f: i64) -> i64 {
```

**Parameters:**

- `f`: `i64`

**Returns:** `i64`

*Defined at line 617*

---

## st_f32_to_bf16_bits

f32 bits -> bf16 bits, rounded to nearest even. A NaN keeps its sign
and the top of its payload, quiet (as ml_dtypes and Eigen do; PyTorch's
scalar path writes 0x7FC0 and its vectorized CPU path 0xFFFF for every
NaN).

```fides
pub fn st_f32_to_bf16_bits(f: i64) -> i64 {
```

**Parameters:**

- `f`: `i64`

**Returns:** `i64`

*Defined at line 632*

---

## st_f64_to_bf16_bits

f64 bits -> bf16 bits, rounded once to nearest even (PyTorch goes
through f32 and rounds twice, which differs in rare ties). A NaN as
st_f32_to_bf16_bits gives it.

```fides
pub fn st_f64_to_bf16_bits(b: i64) -> i64 {
```

**Parameters:**

- `b`: `i64`

**Returns:** `i64`

*Defined at line 642*

---

## st_dtypes

Every dtype name the reference knows, in its order (Rust safetensors
0.8 `Dtype`).

```fides
pub fn st_dtypes() -> Vec<str> {
```

**Returns:** `Vec<str>`

*Defined at line 681*

---

## st_dtype_rank

The rank of a dtype in st_dtypes (-1 if unknown): the writer sorts
tensors by it, largest first, as the reference does.

```fides
pub fn st_dtype_rank(dt: str) -> i64 {
```

**Parameters:**

- `dt`: `str`

**Returns:** `i64`

*Defined at line 710*

---

## st_dtype_bits

Bits per element of a dtype (F4 is 4, the F6 kinds 6), 0 if unknown.

```fides
pub fn st_dtype_bits(dt: str) -> i64 {
```

**Parameters:**

- `dt`: `str`

**Returns:** `i64`

*Defined at line 781*

---

## ST_MAX_HEADER

The largest header the reference reads (100,000,000 bytes).

```fides
pub const ST_MAX_HEADER: i64 = 100000000;
```

*Defined at line 806*

---

## st_index

The index of tensor `name` in st.names, -1 when there is none.

```fides
pub fn st_index(st: &StFile, name: str) -> i64 {
```

**Parameters:**

- `st`: `&StFile`
- `name`: `str`

**Returns:** `i64`

*Defined at line 896*

---

## st_check_header

Check a header as the reference does: `hb` the header's bytes (the
bytes after the 8-byte length), `file_len` the size of the whole file.
A refused header gives `ok` false and `err`.

```fides
pub fn st_check_header(hb: &Vec<i64>, file_len: i64) -> StFile {
```

**Parameters:**

- `hb`: `&Vec<i64>`
- `file_len`: `i64`

**Returns:** `StFile`

*Defined at line 910*

---

## st_parse

Parse and check a whole file held in memory, as the reference does
(see the top of this file). Refused: `ok` false, `err` the reason.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
var w: StWriter = st_writer();
var sh: Vec<i64> = Vec::new();
sh.push(2);
var v: Vec<f64> = Vec::new();
v.push(1.5);
v.push(-2.0);
assert(st_put_f32(&mut w, "w", sh, v));
val b: Vec<i64> = st_bytes(& w);
val f: StFile = st_parse(b);
assert(f.ok);
val t: StTensor = st_tensor(b, f, "w");
assert_eq(t.dtype, "F32");
assert(st_f32(b, t, 1) == -2.0);
```

```fides
pub fn st_parse(b: Vec<i64>) -> StFile {
```

**Parameters:**

- `b`: `Vec<i64>`

**Returns:** `StFile`

*Defined at line 1140*

---

## st_meta_get

The `__metadata__` value for `key` of a file st_parse or st_map
checked; "" when absent.

```fides
pub fn st_meta_get(st: &StFile, key: str) -> str {
```

**Parameters:**

- `st`: `&StFile`
- `key`: `str`

**Returns:** `str`

*Defined at line 1162*

---

## StView

A file opened with st_map: checked as st_parse checks it; its tensor
bytes are read in place where the back end maps files (fs.fd FileView:
the C back end, native Linux; where nothing is mapped, `fid run` among
them, the file is read once instead). `mapped` says which.

```fides
pub struct StView {
```

**Fields:**

| Name | Type |
|------|------|
| `ok` | `bool` |
| `err` | `str` |
| `mapped` | `bool` |
| `file` | `StFile` |
| `view` | `Vec<FileView>,  // the open view (none when the file could not be read)` |

*Defined at line 1179*

---

## st_map

Open and check a safetensors file without copying its tensors.

```fides
pub fn st_map(path: str) -> StView {
```

**Parameters:**

- `path`: `str`

**Returns:** `StView`

*Defined at line 1188*

---

## st_map_byte

The byte at `i` of a mapped file (-1 outside it).

```fides
pub fn st_map_byte(v: &StView, i: i64) -> i64 {
```

**Parameters:**

- `v`: `&StView`
- `i`: `i64`

**Returns:** `i64`

*Defined at line 1228*

---

## st_map_bytes

The raw bytes of one tensor of a mapped file (a copy of that tensor).

```fides
pub fn st_map_bytes(v: &StView, t: &StTensor) -> Vec<i64> {
```

**Parameters:**

- `v`: `&StView`
- `t`: `&StTensor`

**Returns:** `Vec<i64>`

*Defined at line 1236*

---

## st_map_convert

A tensor of a mapped file converted to `to` (as st_convert).

```fides
pub fn st_map_convert(v: &StView, t: &StTensor, to: str) -> StData {
```

**Parameters:**

- `v`: `&StView`
- `t`: `&StTensor`
- `to`: `str`

**Returns:** `StData`

*Defined at line 1250*

---

## st_unmap

Unmap the file (or drop its bytes).

```fides
pub fn st_unmap(v: &mut StView) {
```

**Parameters:**

- `v`: `&mut StView`

*Defined at line 1256*

---

## StData

Elements converted to a chosen dtype: `bytes` little-endian, as the
file would hold them.

```fides
pub struct StData {
```

**Fields:**

| Name | Type |
|------|------|
| `ok` | `bool` |
| `err` | `str` |
| `dtype` | `str` |
| `bytes` | `Vec<i64>` |

*Defined at line 1269*

---

## st_word_at

The little-endian word of `size` (1 to 8) bytes at offset `o` of `b`.

```fides
pub fn st_word_at(b: &Vec<i64>, o: i64, size: i64) -> i64 {
```

**Parameters:**

- `b`: `&Vec<i64>`
- `o`: `i64`
- `size`: `i64`

**Returns:** `i64`

*Defined at line 1298*

---

## st_bits

The raw bits of element i of a tensor (of a whole-byte dtype; a C64
element is one 8-byte word, the real part in its low half).

```fides
pub fn st_bits(b: &Vec<i64>, t: &StTensor, i: i64) -> i64 {
```

**Parameters:**

- `b`: `&Vec<i64>`
- `t`: `&StTensor`
- `i`: `i64`

**Returns:** `i64`

*Defined at line 1314*

---

## st_conv

`n` elements of dtype `from` at b[off..], converted to `to` (F64, F32,
F16 or BF16).

```fides
pub fn st_conv(b: &Vec<i64>, off: i64, n: i64, from: str, to: str) -> StData {
```

**Parameters:**

- `b`: `&Vec<i64>`
- `off`: `i64`
- `n`: `i64`
- `from`: `str`
- `to`: `str`

**Returns:** `StData`

*Defined at line 1461*

---

## st_convert

A tensor's elements converted to `to` (F64, F32, F16 or BF16) from any
float, integer or BOOL dtype, rounded to nearest even: the dtype a
program wants is chosen when it loads, whatever the file holds.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
var w: StWriter = st_writer();
var sh: Vec<i64> = Vec::new();
sh.push(1);
var v: Vec<f64> = Vec::new();
v.push(1.0);
st_put_bf16(&mut w, "x", sh, v);
val b: Vec<i64> = st_bytes(& w);
val f: StFile = st_parse(b);
val t: StTensor = st_tensor(b, f, "x");
val c: StData = st_convert(& b, & t, "F32");
assert(c.ok);
assert_eq(st_word_at(& c.bytes, 0, 4), 0x3F800000);
```

```fides
pub fn st_convert(b: &Vec<i64>, t: &StTensor, to: str) -> StData {
```

**Parameters:**

- `b`: `&Vec<i64>`
- `t`: `&StTensor`
- `to`: `str`

**Returns:** `StData`

*Defined at line 1509*

---

## st_values

A tensor's elements as f64 values (floats widened exactly; integers
rounded to nearest even past 2^53).

```fides
pub fn st_values(b: &Vec<i64>, t: &StTensor) -> Vec<f64> {
```

**Parameters:**

- `b`: `&Vec<i64>`
- `t`: `&StTensor`

**Returns:** `Vec<f64>`

*Defined at line 1515*

---

## StWriter

A file being written: st_writer, st_put*, st_put_meta, st_bytes.

```fides
pub struct StWriter {
```

**Fields:**

| Name | Type |
|------|------|
| `ok` | `bool` |
| `err` | `str` |
| `names` | `Vec<str>` |
| `dtypes` | `Vec<str>` |
| `shape_at` | `Vec<i64>` |
| `shape_len` | `Vec<i64>` |
| `shapes` | `Vec<i64>` |
| `data_at` | `Vec<i64>` |
| `data_len` | `Vec<i64>` |
| `data` | `Vec<i64>` |
| `meta_keys` | `Vec<str>` |
| `meta_vals` | `Vec<str>` |

*Defined at line 1529*

---

## st_writer

```fides
pub fn st_writer() -> StWriter {
```

**Returns:** `StWriter`

*Defined at line 1544*

---

## st_put

Add a tensor from its raw little-endian bytes. False (and the writer
keeps the first error in `err`) for an unknown dtype, a size that does
not match the shape, the name "__metadata__" or a name already added.

```fides
pub fn st_put(w: &mut StWriter, name: str, dtype: str, shape: Vec<i64>, bytes: Vec<i64>) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `dtype`: `str`
- `shape`: `Vec<i64>`
- `bytes`: `Vec<i64>`

**Returns:** `bool`

*Defined at line 1561*

---

## st_put_f32

Add an F32 tensor: each value rounded to f32 (nearest even).

```fides
pub fn st_put_f32(w: &mut StWriter, name: str, shape: Vec<i64>, vals: Vec<f64>) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `shape`: `Vec<i64>`
- `vals`: `Vec<f64>`

**Returns:** `bool`

*Defined at line 1625*

---

## st_put_f64

Add an F64 tensor.

```fides
pub fn st_put_f64(w: &mut StWriter, name: str, shape: Vec<i64>, vals: Vec<f64>) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `shape`: `Vec<i64>`
- `vals`: `Vec<f64>`

**Returns:** `bool`

*Defined at line 1630*

---

## st_put_f16

Add an F16 tensor: each value rounded to f16 (nearest even, once).

```fides
pub fn st_put_f16(w: &mut StWriter, name: str, shape: Vec<i64>, vals: Vec<f64>) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `shape`: `Vec<i64>`
- `vals`: `Vec<f64>`

**Returns:** `bool`

*Defined at line 1635*

---

## st_put_bf16

Add a BF16 tensor: each value rounded to bf16 (nearest even, once).

```fides
pub fn st_put_bf16(w: &mut StWriter, name: str, shape: Vec<i64>, vals: Vec<f64>) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `shape`: `Vec<i64>`
- `vals`: `Vec<f64>`

**Returns:** `bool`

*Defined at line 1640*

---

## st_put_ints

Add an integer or BOOL tensor (I8..I64, U8..U64, BOOL): each value's
low bytes, two's complement (BOOL: 1 for any non-zero value).

```fides
pub fn st_put_ints(w: &mut StWriter, name: str, dtype: str, shape: Vec<i64>, vals: Vec<i64>) -> bool {
```

**Parameters:**

- `w`: `&mut StWriter`
- `name`: `str`
- `dtype`: `str`
- `shape`: `Vec<i64>`
- `vals`: `Vec<i64>`

**Returns:** `bool`

*Defined at line 1646*

---

## st_put_meta

Add (or replace) a `__metadata__` entry.

```fides
pub fn st_put_meta(w: &mut StWriter, key: str, value: str) {
```

**Parameters:**

- `w`: `&mut StWriter`
- `key`: `str`
- `value`: `str`

*Defined at line 1665*

---

## st_bytes

The file's bytes (empty when a st_put failed): tensors sorted by dtype,
largest first, then by name, as the reference writes them.

```fides
pub fn st_bytes(w: &StWriter) -> Vec<i64> {
```

**Parameters:**

- `w`: `&StWriter`

**Returns:** `Vec<i64>`

*Defined at line 1739*

---

## st_save

Write the file to `path`; false when a st_put failed or the write did.

```fides
pub fn st_save(w: &StWriter, path: str) -> bool {
```

**Parameters:**

- `w`: `&StWriter`
- `path`: `str`

**Returns:** `bool`

*Defined at line 1859*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

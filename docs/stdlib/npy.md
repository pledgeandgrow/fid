[All modules](index.md)

# npy -- Fides Documentation

NumPy's `.npy` (format versions 1.0, 2.0 and 3.0) and `.npz` files, read and written (aiml-roadmap AI26).

- **Reading** (`npy_parse(bytes)`, `npy_load(path)`): the magic, the version, the header — a Python dict literal with exactly the keys `descr`, `fortran_order` and `shape` (NumPy's 10000-byte limit; UTF-8 checked in 3.0) — and the data. dtypes: `b1`, `i1`–`i8`, `u1`–`u8`, `f2`, `f4`, `f8`, `c8`, `c16`, `V<n>`, little- and big-endian. Refused with a message: a wrong magic, an unknown version, a header past the file, missing or extra keys, a shape that is not a tuple of non-negative integers, an unknown descr, a non-bool `fortran_order`, an unterminated header, short data; structured, string, object and datetime dtypes are not supported.
- **Fortran order**: the elements are kept as stored and described by NumPy's byte strides (`a.strides`), so a Fortran-ordered array arrives as a strided (transposed) view over the file's bytes, with no copy. `npy_bits` / `npy_f64` / `npy_i64` read element `i` of the logical array in C order through the strides. `npy_c_order` copies into C order; `npy_transpose` gives the C-ordered transpose over the same bytes (a copy of the Vec, as Fides has no shared views until AI4).
- **f16 and bf16 to f32**: `npy_to_f32` (f2 widened exactly; f8 and integers rounded to nearest even), `npy_bf16_to_f32` for a 2-byte array holding bf16 words (NumPy writes ml_dtypes' bfloat16 as `V2`). The conversions are `safetensors.fd`'s integer-only ones, so every back end gives the same bits.
- **Writing**: `npy_from_f64(descr, shape, values)` (rounded as `astype` rounds), `npy_from_i64`, `npy_new`, then `npy_encode(&a, major)` / `npy_save` give byte for byte what `numpy.lib.format.write_array` writes (the same header text, 21 spare spaces for the growth axis, data on a multiple of 64).
- **.npz** (`npz_open`, `npz_load`, `npz_get`, `npz_member`): through `zip.fd`, stored (`np.savez`) or deflated (`np.savez_compressed`), CRC-32 checked; `npz_add` adds an array to a `ZipWriter`.

Tests (`bash tests/ml/check.sh npy npy_bad npy_write`): 43 arrays written by NumPy round-trip bit for bit (`test_npy.fd`), 27 corrupted files are refused exactly when NumPy refuses them (`test_npy_bad.fd`), and the writer gives np.save's bytes (`test_npy_write.fd`); `python tests/ml/oracle/check_io_python.py` loads the files Fides writes with NumPy.

## Contents

- [NpyArray](#NpyArray) (struct)
- [NPY_MAX_HEADER](#NPY_MAX_HEADER) (const)
- [npy_descr_size](#npy_descr_size) (function)
- [npy_parse](#npy_parse) (function)
- [npy_load](#npy_load) (function)
- [npy_count](#npy_count) (function)
- [npy_offset](#npy_offset) (function)
- [npy_offset_at](#npy_offset_at) (function)
- [npy_bits](#npy_bits) (function)
- [npy_bits_part](#npy_bits_part) (function)
- [npy_f64](#npy_f64) (function)
- [npy_i64](#npy_i64) (function)
- [npy_to_f32](#npy_to_f32) (function)
- [npy_bf16_to_f32](#npy_bf16_to_f32) (function)
- [npy_c_order](#npy_c_order) (function)
- [npy_transpose](#npy_transpose) (function)
- [npy_new](#npy_new) (function)
- [npy_from_f64](#npy_from_f64) (function)
- [npy_from_i64](#npy_from_i64) (function)
- [npy_encode](#npy_encode) (function)
- [npy_save](#npy_save) (function)
- [Npz](#Npz) (struct)
- [npz_open](#npz_open) (function)
- [npz_load](#npz_load) (function)
- [npz_get](#npz_get) (function)
- [npz_member](#npz_member) (function)
- [npz_add](#npz_add) (function)

## NpyArray

An array read from (or to be written to) a .npy file.

```fides
pub struct NpyArray {
```

**Fields:**

| Name | Type |
|------|------|
| `ok` | `bool` |
| `err` | `str` |
| `major` | `i64` |
| `minor` | `i64` |
| `descr` | `str` |
| `kind` | `i64` |
| `itemsize` | `i64` |
| `big` | `bool` |
| `fortran` | `bool` |
| `shape` | `Vec<i64>` |
| `strides` | `Vec<i64>` |
| `data` | `Vec<i64>` |

*Defined at line 48*

---

## NPY_MAX_HEADER

NumPy's limit on a header it reads (numpy.lib.format max_header_size).

```fides
pub const NPY_MAX_HEADER: i64 = 10000;
```

*Defined at line 70*

---

## npy_descr_size

The element size a descr names (b1 i1..i8 u1..u8 f2 f4 f8 c8 c16 V<n>,
after a byte-order character), 0 when it is not one npy reads.

```fides
pub fn npy_descr_size(d: str) -> i64 {
```

**Parameters:**

- `d`: `str`

**Returns:** `i64`

*Defined at line 82*

---

## npy_parse

Read a .npy file held in memory. Refused: `ok` false, `err` why.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
var sh: Vec<i64> = Vec::new();
sh.push(2);
var v: Vec<f64> = Vec::new();
v.push(0.5);
v.push(-3.0);
val a: NpyArray = npy_from_f64("<f4", sh, v);
val b: Vec<i64> = npy_encode(& a, 1);
val r: NpyArray = npy_parse(b);
assert(r.ok);
assert_eq(r.descr, "<f4");
assert(npy_f64(& r, 1) == -3.0);
assert_eq(npy_count(& r), 2);
```

```fides
pub fn npy_parse(b: Vec<i64>) -> NpyArray {
```

**Parameters:**

- `b`: `Vec<i64>`

**Returns:** `NpyArray`

*Defined at line 385*

---

## npy_load

Read the .npy file at `path` (refused with a message when it cannot be
read).

```fides
pub fn npy_load(path: str) -> NpyArray {
```

**Parameters:**

- `path`: `str`

**Returns:** `NpyArray`

*Defined at line 599*

---

## npy_count

The number of elements.

```fides
pub fn npy_count(a: &NpyArray) -> i64 {
```

**Parameters:**

- `a`: `&NpyArray`

**Returns:** `i64`

*Defined at line 609*

---

## npy_offset

The byte offset in `data` of element i of the logical array in C
(row-major) order, through the strides (a Fortran-ordered array is read
in place).

```fides
pub fn npy_offset(a: &NpyArray, i: i64) -> i64 {
```

**Parameters:**

- `a`: `&NpyArray`
- `i`: `i64`

**Returns:** `i64`

*Defined at line 639*

---

## npy_offset_at

The byte offset of the element at index `idx` (one index per dimension).

```fides
pub fn npy_offset_at(a: &NpyArray, idx: Vec<i64>) -> i64 {
```

**Parameters:**

- `a`: `&NpyArray`
- `idx`: `Vec<i64>`

**Returns:** `i64`

*Defined at line 653*

---

## npy_bits

The raw bits of element i (C order), byte order resolved. For a
complex dtype: the real part (npy_bits_part for the imaginary one);
for V<n> with n over 8: the first 8 bytes.

```fides
pub fn npy_bits(a: &NpyArray, i: i64) -> i64 {
```

**Parameters:**

- `a`: `&NpyArray`
- `i`: `i64`

**Returns:** `i64`

*Defined at line 666*

---

## npy_bits_part

The raw bits of the real (part 0) or imaginary (part 1) half of a
complex element i; for other dtypes part 0 is the element.

```fides
pub fn npy_bits_part(a: &NpyArray, i: i64, part: i64) -> i64 {
```

**Parameters:**

- `a`: `&NpyArray`
- `i`: `i64`
- `part`: `i64`

**Returns:** `i64`

*Defined at line 672*

---

## npy_f64

Element i (C order) as an f64: floats widened exactly (a complex
element's real part), integers and bools converted (rounded to nearest
even past 2^53).

```fides
pub fn npy_f64(a: &NpyArray, i: i64) -> f64 {
```

**Parameters:**

- `a`: `&NpyArray`
- `i`: `i64`

**Returns:** `f64`

*Defined at line 685*

---

## npy_i64

```fides
pub fn npy_i64(a: &NpyArray, i: i64) -> i64 {
```

**Parameters:**

- `a`: `&NpyArray`
- `i`: `i64`

**Returns:** `i64`

*Defined at line 719*

---

## npy_to_f32

Every element (C order) as f32 bits: f2 widened exactly, f4 as is, f8
and integers rounded to nearest even (a complex array: empty).

```fides
pub fn npy_to_f32(a: &NpyArray) -> Vec<i64> {
```

**Parameters:**

- `a`: `&NpyArray`

**Returns:** `Vec<i64>`

*Defined at line 812*

---

## npy_bf16_to_f32

Every element (C order) of a 2-byte array (V2, u2 or i2: how NumPy
stores ml_dtypes' bfloat16) read as bf16, as f32 bits.

```fides
pub fn npy_bf16_to_f32(a: &NpyArray) -> Vec<i64> {
```

**Parameters:**

- `a`: `&NpyArray`

**Returns:** `Vec<i64>`

*Defined at line 822*

---

## npy_c_order

A copy in C order: the same values, `fortran` false, C strides (the
"transposed by copy" form of a Fortran-ordered array).

```fides
pub fn npy_c_order(a: &NpyArray) -> NpyArray {
```

**Parameters:**

- `a`: `&NpyArray`

**Returns:** `NpyArray`

*Defined at line 838*

---

## npy_transpose

The transpose (dimensions reversed) as a view over the same bytes: a
Fortran-ordered array's transpose is C-ordered (the bytes are copied,
as Fides has no shared views yet; their order is unchanged).

```fides
pub fn npy_transpose(a: &NpyArray) -> NpyArray {
```

**Parameters:**

- `a`: `&NpyArray`

**Returns:** `NpyArray`

*Defined at line 859*

---

## npy_new

An array from its descr, shape, order and stored bytes (checked as a
file's would be).

```fides
pub fn npy_new(descr: str, shape: Vec<i64>, fortran: bool, data: Vec<i64>) -> NpyArray {
```

**Parameters:**

- `descr`: `str`
- `shape`: `Vec<i64>`
- `fortran`: `bool`
- `data`: `Vec<i64>`

**Returns:** `NpyArray`

*Defined at line 877*

---

## npy_from_f64

A C-ordered float array (descr f2, f4 or f8, either byte order) of
values given as f64, each rounded to the dtype (nearest even).

```fides
pub fn npy_from_f64(descr: str, shape: Vec<i64>, vals: Vec<f64>) -> NpyArray {
```

**Parameters:**

- `descr`: `str`
- `shape`: `Vec<i64>`
- `vals`: `Vec<f64>`

**Returns:** `NpyArray`

*Defined at line 919*

---

## npy_from_i64

A C-ordered integer or bool array (b1, i1-i8, u1-u8, either byte
order): each value's low bytes (bool: 1 for non-zero).

```fides
pub fn npy_from_i64(descr: str, shape: Vec<i64>, vals: Vec<i64>) -> NpyArray {
```

**Parameters:**

- `descr`: `str`
- `shape`: `Vec<i64>`
- `vals`: `Vec<i64>`

**Returns:** `NpyArray`

*Defined at line 949*

---

## npy_encode

The .npy file of an array in format version `major`.0 (1, 2 or 3),
byte for byte what numpy.lib.format.write_array(f, a, version=(major,
0)) writes. Empty when the array is not ok, the version is unknown or
the header does not fit version 1.0's 2-byte length.

```fides
pub fn npy_encode(a: &NpyArray, major: i64) -> Vec<i64> {
```

**Parameters:**

- `a`: `&NpyArray`
- `major`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 1014*

---

## npy_save

Write an array to `path` as a version `major`.0 .npy file.

```fides
pub fn npy_save(path: str, a: &NpyArray, major: i64) -> bool {
```

**Parameters:**

- `path`: `str`
- `a`: `&NpyArray`
- `major`: `i64`

**Returns:** `bool`

*Defined at line 1059*

---

## Npz

A .npz archive: its bytes, its zip directory and the array names (the
members' names without ".npy", as numpy.load's NpzFile.files).

```fides
pub struct Npz {
```

**Fields:**

| Name | Type |
|------|------|
| `ok` | `bool` |
| `err` | `str` |
| `bytes` | `Vec<i64>` |
| `zip` | `ZipArchive` |
| `files` | `Vec<str>` |

*Defined at line 1071*

---

## npz_open

Open a .npz archive held in memory.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
var sh: Vec<i64> = Vec::new();
sh.push(3);
var v: Vec<i64> = Vec::new();
v.push(1);
v.push(-2);
v.push(3);
val a: NpyArray = npy_from_i64("<i8", sh, v);
var w: ZipWriter = zip_writer_new();
npz_add(&mut w, "x", & a, true);
val z: Npz = npz_open(zip_finish(&mut w));
assert(z.ok);
assert_eq(z.files.get(0), "x");
val r: NpyArray = npz_get(& z, "x");
assert(r.ok);
assert_eq(npy_i64(& r, 1), -2);
```

```fides
pub fn npz_open(b: Vec<i64>) -> Npz {
```

**Parameters:**

- `b`: `Vec<i64>`

**Returns:** `Npz`

*Defined at line 1097*

---

## npz_load

Open the .npz archive at `path`.

```fides
pub fn npz_load(path: str) -> Npz {
```

**Parameters:**

- `path`: `str`

**Returns:** `Npz`

*Defined at line 1123*

---

## npz_get

The array named `name` (with or without ".npy"); refused with a
message when it is missing, its zip entry is corrupt (a CRC-32 that
differs, a broken deflate stream) or it is not a valid .npy file.

```fides
pub fn npz_get(z: &Npz, name: str) -> NpyArray {
```

**Parameters:**

- `z`: `&Npz`
- `name`: `str`

**Returns:** `NpyArray`

*Defined at line 1130*

---

## npz_member

The raw .npy bytes of member `name` (empty when it cannot be read).

```fides
pub fn npz_member(z: &Npz, name: str) -> Vec<i64> {
```

**Parameters:**

- `z`: `&Npz`
- `name`: `str`

**Returns:** `Vec<i64>`

*Defined at line 1149*

---

## npz_add

Add an array to an archive being written (zip.fd's ZipWriter) as
`name`.npy in format 1.0, deflated when `compressed` (as
np.savez_compressed) or stored (np.savez).

```fides
pub fn npz_add(w: &mut ZipWriter, name: str, a: &NpyArray, compressed: bool) -> bool {
```

**Parameters:**

- `w`: `&mut ZipWriter`
- `name`: `str`
- `a`: `&NpyArray`
- `compressed`: `bool`

**Returns:** `bool`

*Defined at line 1163*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

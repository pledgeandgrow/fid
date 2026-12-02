[All modules](index.md)

# zip -- Fides Documentation

A reader (and a small writer) of ZIP archives held in memory as bytes (`Vec<i64>`, one byte per element), after PKWARE's APPNOTE 6.3.

- **Reading**: `zip_open` finds the end of central directory record from the end of the file (past a comment of up to 65535 bytes), follows the ZIP64 locator and end record when a field is saturated, reads every central directory entry with its ZIP64 extra field, and checks each entry's local header (signature, the same name, data inside the file). `zip_read` / `zip_read_name` give an entry's bytes: stored (method 0) or deflated (method 8, inflated by `compress.fd`'s `inflate_from`), checked against the entry's size and CRC-32. Entries written with data descriptors (flag bit 3) are read from the directory's sizes.
- **Refused with a message** (`ok` false, `err`): no end record, a directory outside the file, a bad signature, an extra field past its end, a local header that names another file, data that runs into the directory, archives split over disks; at read time an encrypted entry, a method other than stored and deflate, a corrupt deflate stream, a size or CRC-32 that differs.
- **Writing**: `zip_writer_new`, `zip_add(w, name, &bytes, ZIP_STORED | ZIP_DEFLATED)`, `zip_finish` — no ZIP64 (an entry or archive of 4 GiB, or 65535 entries, is refused), dates 1980-01-01 00:00. Python's `zipfile.testzip` and NumPy's `np.load` read what it writes (`tests/ml/oracle/check_io_python.py`).

Tests: `tests/ml/test_npy.fd` (numpy's `np.savez` and `np.savez_compressed` archives, with ZIP64 local extra fields, and a `zipfile` stream with data descriptors and a comment), `tests/ml/test_npy_bad.fd` (a CRC-32 that differs, a corrupt deflate stream, a cut archive), `tests/ml/test_npy_write.fd`.

## Contents

- [ZIP_STORED](#ZIP_STORED) (const)
- [ZIP_DEFLATED](#ZIP_DEFLATED) (const)
- [ZipEntry](#ZipEntry) (struct)
- [ZipArchive](#ZipArchive) (struct)
- [ZipData](#ZipData) (struct)
- [zip_open](#zip_open) (function)
- [zip_names](#zip_names) (function)
- [zip_find](#zip_find) (function)
- [zip_read](#zip_read) (function)
- [zip_read_name](#zip_read_name) (function)
- [ZipWriter](#ZipWriter) (struct)
- [zip_writer_new](#zip_writer_new) (function)
- [zip_add](#zip_add) (function)
- [zip_finish](#zip_finish) (function)

## ZIP_STORED

```fides
pub const ZIP_STORED: i64 = 0;
```

*Defined at line 27*

---

## ZIP_DEFLATED

```fides
pub const ZIP_DEFLATED: i64 = 8;
```

*Defined at line 28*

---

## ZipEntry

One entry of the central directory.

```fides
pub struct ZipEntry {
```

**Fields:**

| Name | Type |
|------|------|
| `name` | `str` |
| `method` | `i64` |
| `flags` | `i64` |
| `crc` | `i64` |
| `csize` | `i64` |
| `size` | `i64` |
| `header_off` | `i64` |
| `data_off` | `i64` |

*Defined at line 37*

---

## ZipArchive

An archive: `ok` false and `err` set when the directory is malformed.

```fides
pub struct ZipArchive {
```

**Fields:**

| Name | Type |
|------|------|
| `ok` | `bool` |
| `err` | `str` |
| `entries` | `Vec<ZipEntry>` |

*Defined at line 54*

---

## ZipData

The bytes of one entry, or `ok` false and `err`.

```fides
pub struct ZipData {
```

**Fields:**

| Name | Type |
|------|------|
| `ok` | `bool` |
| `err` | `str` |
| `data` | `Vec<i64>` |

*Defined at line 61*

---

## zip_open

Read the central directory of an archive. Every entry's local header is
checked here too (its signature, its name, its data inside the file), so
zip_read only has to inflate and check the CRC.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
var data: Vec<i64> = Vec::new();
data.push(104);
data.push(105);
var w: ZipWriter = zip_writer_new();
zip_add(&mut w, "hi.txt", & data, ZIP_STORED);
zip_add(&mut w, "z.txt", & data, ZIP_DEFLATED);
val bytes: Vec<i64> = zip_finish(&mut w);
val z: ZipArchive = zip_open(bytes);
assert(z.ok);
assert_eq(z.entries.len(), 2);
assert_eq(zip_find(& z, "z.txt"), 1);
val d: ZipData = zip_read_name(& bytes, & z, "z.txt");
assert(d.ok);
assert_eq(d.data.len(), 2);
assert_eq(d.data.get(1), 105);
```

```fides
pub fn zip_open(b: Vec<i64>) -> ZipArchive {
```

**Parameters:**

- `b`: `Vec<i64>`

**Returns:** `ZipArchive`

*Defined at line 141*

---

## zip_names

The names of the entries, in directory order.

```fides
pub fn zip_names(z: &ZipArchive) -> Vec<str> {
```

**Parameters:**

- `z`: `&ZipArchive`

**Returns:** `Vec<str>`

*Defined at line 288*

---

## zip_find

The index of the entry named `name` (the last one, when a name repeats,
as Python's zipfile takes it), -1 when there is none.

```fides
pub fn zip_find(z: &ZipArchive, name: str) -> i64 {
```

**Parameters:**

- `z`: `&ZipArchive`
- `name`: `str`

**Returns:** `i64`

*Defined at line 300*

---

## zip_read

The uncompressed bytes of entry `i` of archive `z` (read from `b`, the
bytes zip_open was given). Refused: an encrypted entry, a method other
than stored and deflate, a deflate stream that is corrupt or does not
give the entry's size, and a CRC-32 that differs.

```fides
pub fn zip_read(b: &Vec<i64>, z: &ZipArchive, i: i64) -> ZipData {
```

**Parameters:**

- `b`: `&Vec<i64>`
- `z`: `&ZipArchive`
- `i`: `i64`

**Returns:** `ZipData`

*Defined at line 321*

---

## zip_read_name

zip_read of the entry named `name`.

```fides
pub fn zip_read_name(b: &Vec<i64>, z: &ZipArchive, name: str) -> ZipData {
```

**Parameters:**

- `b`: `&Vec<i64>`
- `z`: `&ZipArchive`
- `name`: `str`

**Returns:** `ZipData`

*Defined at line 362*

---

## ZipWriter

An archive being written (zip_writer_new, zip_add, zip_finish).

```fides
pub struct ZipWriter {
```

**Fields:**

| Name | Type |
|------|------|
| `out` | `Vec<i64>` |
| `central` | `Vec<i64>` |
| `count` | `i64` |
| `ok` | `bool` |

*Defined at line 384*

---

## zip_writer_new

```fides
pub fn zip_writer_new() -> ZipWriter {
```

**Returns:** `ZipWriter`

*Defined at line 392*

---

## zip_add

Add an entry: `method` ZIP_STORED, or ZIP_DEFLATED (compress.fd's
deflate at level 6). Returns false (and the writer is spoiled) when the
archive would need ZIP64.

```fides
pub fn zip_add(w: &mut ZipWriter, name: str, data: &Vec<i64>, method: i64) -> bool {
```

**Parameters:**

- `w`: `&mut ZipWriter`
- `name`: `str`
- `data`: `&Vec<i64>`
- `method`: `i64`

**Returns:** `bool`

*Defined at line 411*

---

## zip_finish

The archive's bytes: the entries, the central directory and the end
record. Empty when an entry could not be added.

```fides
pub fn zip_finish(w: &mut ZipWriter) -> Vec<i64> {
```

**Parameters:**

- `w`: `&mut ZipWriter`

**Returns:** `Vec<i64>`

*Defined at line 496*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*

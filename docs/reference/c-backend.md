# The C backend: type lattice and `ccompile` modes

> Merged Dec 20 2026 from codegen-c-types.md (OM169) and
> ccompile-modes.md (OM203); both document the C path.

## The type lattice (OM169)

One map from every IR type to its generated-C representation, storage
representation and conversion rule. The implementation is
`compiler/codegen_c.fd`: `c_type` (line 1230) for values and parameters,
`c_type_global` (line 1304) for global storage, `ir_type_size`
(`compiler/ir.fd` line 218) for byte sizes, `cast_arg` (line 1577) for
argument conversion. This page is the written-down form of those four
functions; `tests/tooling/om169-type-lattice-check.py` checks the table
against the compiler and mutates the generated C to prove the mapping is
load-bearing.

### Value and parameter types (`c_type`)

| IR type (`IrType`, `ir.fd:195`) | Generated C type | Size (bytes) |
|---|---|---|
| `I8` / `U8` / `Bool` | `int8_t` / `uint8_t` / `bool` | 1 |
| `I16` / `U16` | `int16_t` / `uint16_t` | 2 |
| `I32` / `U32` / `F32` | `int32_t` / `uint32_t` / `float` | 4 |
| `I64` / `U64` / `F64` | `int64_t` / `uint64_t` / `double` | 8 |
| `Ptr(_)` | `void*` | 8 |
| `Struct(name)` | `struct name_s*` (pointer) | from the layout, not `ir_type_size` (returns 0) |
| `Array(elem, n)` | `c_type(elem)[n]` | `size(elem) * n` |
| `Void` / `Never` | `void` | 0 |
| `Opaque("String")` / `Generic("String", _)` | `const char*` | 8 (one word; the `str` ABI, [memory-model.md](memory-model.md#the-str-abi-one-word)) |
| `Opaque("Vec")` / `Opaque("HashMap")` and every other `Opaque` / `Generic` | `void*` (the handle) | 8 |

Notes:

- A `str` is one machine word, the address of its first byte, with a
  two-word header behind it (`P_STR_RC + count` / `P_STR_STATIC`, then
  length). In C it is `const char*`; the address passes to C functions
  unchanged.
- `Vec` and `HashMap` are handles (`void*`) pointing at the headered
  block: 40 bytes `{data, len, cap, code, tid}` for a Vec, 56 for a
  HashMap (proposal 0004; [memory-model.md](memory-model.md)). Element
  codes of 16 and up are structs held inline.
- A struct value is passed and returned as `struct name_s*`; aggregate
  returns use a hidden out-parameter (`c_ret_type`, line 1466), so the
  caller allocates `struct name_s` storage and passes `(void*)` to it.
- Globals are the one place storage differs: `c_type_global` emits the
  struct **by value** (`struct name_s`), not a pointer, because a global
  needs inline storage.

### Conversion rules (`cast_arg`, codegen_c.fd:1577)

Applied to every argument whose IR type differs from the parameter's:

| From → To | Emitted |
|---|---|
| `Ptr(inner)` → `Generic`/`Opaque` whose type is exactly `inner` | `*(void**)` + val — load the handle out of the slot (only when the pointee equals the destination type; trap 4) |
| → `Array(elem, _)` parameter | `(c_type(elem)*)` + val — arrays decay to pointers |
| float → pointer | `((union { double d; void* p; }){ .d = val }).p` |
| float → int | `((union { double d; int64_t i; }){ .d = val }).i` |
| int → pointer | `(void*)` + val |
| pointer → int | `(int64_t)` + val |
| → struct return (out-param) | `(void*)` + val |
| anything else | unchanged |

`cast_arg` never dereferences a broader type: the `*(void**)` load happens
only when `ir_type_eq(inner, to)` holds, because a wider version corrupted
`Parser_new` (AGENTS.md trap 4).

### Debug representation

With `-g`, DWARF types come from `cg_dbg_ctype` / `cg_dbg_kind`
(codegen_c.fd lines 952 / 709), which map the same `IrType` lattice onto
DWARF base types and pointer encodings; the storage rule above is what the
debugger sees at runtime.

## `ccompile` mode combinations (OM203)

Which build mode wins when two pull the build apart, and what the output
artifact looks like. Implemented in `compiler/main.fd` `c_mode_check`
(lines 563–598) and `apply_fid_opt`; every combination below was run on
2026-12-06 with `build/ci-audit/fid-final-windows-c/fid.exe` (fid 1.0.0+dev,
tree 9350205a) against `tests/bootstrap/hello.fd` — each accepted pair
prints its note on stderr and exits 0, each refused pair exits 1 with the
error line quoted below (log: `build/om10/om203.log`).

### Accepted combinations: the note and the artifact shape

| Combination | stderr note | Artifact shape |
|---|---|---|
| `--size --debug` / `-g` | `--size with --debug/-g: the C is built for size (-Os) and keeps its debug information and symbols` | `-Os`, DWARF kept, symbols not stripped (no `-s`) |
| `--size --release` | `--size with --release: -Os, not --release's -O2` | `-Os`; `--release`'s `-O2` loses |
| `--size --cc-opt <n>` | `--size with --cc-opt <n>: -O<n> replaces --size's -Os (function sections and the linker's GC stay)` | `-O<n>`; `--size`'s pruning/GC machinery stays |
| `--size --profile` | `--size with --profile: the profiling anchors and tables stay in the program` | `-Os` with the FID_PROF sampler present |
| `--size --leaks` / `--mem` / `--checked-alloc` | `--size with --leaks/--mem/--checked-alloc: the recording allocator stays in the program` | `-Os` with the recording allocator (P_LEAKS / P_CHECKED_ALLOC) present |
| `--debug --release` | `--debug with --release: --debug's -O0 is used` | `-O0` with debug information |

### Refused combinations

| Combination | Exit | Error |
|---|---|---|
| `--fid-opt off --iropt` | 1 | `error: --fid-opt off keeps the program as written; it cannot go with --iropt or --size` |
| `--fid-opt off --size` | 1 | same error |

`--fid-opt off` means "emit the program as written", so any pipeline that
would transform it (`--iropt`, `--size`) is a contradiction and is refused
rather than silently ignored.

### Rules behind the matrix

- `--size` is a size-first *request*, not a hard guarantee: it sets `-Os`
  plus function sections and linker GC, but an explicit `--cc-opt <n>`
  overrides its optimization level, and introspection that has
  its own flag (`--debug`, `--profile`, `--leaks`) is never removed — the
  note says so instead of surprising the build.
- `--debug`/`-g` wins the optimization level over `--release` (`-O0`),
  because debug information is useless at `-O2`.
- Every flag is part of the build/cache key, so two combinations never
  share an artifact (checked by `om-c-prune-modes-check.sh`, OM59).

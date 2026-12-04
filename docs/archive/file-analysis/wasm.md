# wasm.fd — WebAssembly backend

> **compiler/wasm.fd was rewritten on Nov 15 (release F9):** it now lowers like nat_ir, uses i32 addresses, emits only what `_start` reaches, runs the Linux runtime over WASI (stdlib/linux_runtime/wasi.fd) and validates; scripts/wasm-test.sh `ALL=1` matches `fid run` on 316 of 344 tests. The findings below describe the module before the rewrite.
>
> **Dec 4 re-check (build/r4/fid.exe):** `fid wasm d1.fd -o d1.wasm` on a two-function program
> gave a 178,784-byte module that `node scripts/wasm-run.mjs` loads and runs (prints `5`, exit 0).
> Since the rewrite the module also has structured control flow from the dominator tree (TG16;
> the switch loop stays for irreducible CFGs and task-switching functions), null-pointer traps
> through an address bias (XT28, `FID_NAT_OFF=wnull` off), task switching by unwinding and
> rewinding the WASM stack (PL4, asyncify-like), and a MIR-target mode. Status of each Nov 9
> finding: below.

> **Re-audited 2026-11-09.** Since 10-23 the only change is `str_equal(a,b)`
> → `a == b` (commit 34259be). Probes with the latest self-hosted binary
> (s18) and Node's `WebAssembly.Module`.

- **Path:** `compiler/wasm.fd`
- **LOC:** 8,395 (2026-12-04; 4,247 on Nov 21, 1,656 on Nov 9; Rust `src/wasm.rs`: 1,277). Nov 21: imported by
  compiler.fd and main.fd (`fid wasm`), and imports `checks`; `fid wasm` runs no IR optimizer
  (Dec 4: it does now, `iropt_native` at main.fd:5443, XT38, for the wasm vectorizer).
  Fixed Nov 21 (c082ee6, known-bugs 2g.108): a struct returned through a function value
  came back wrong — `CallPtr` now passes the out-pointer first, before the env, as a
  direct call and nat_ir do.
- **Role:** `IrModule` → a WASI preview-1 WASM binary (`generate_wasm`
  :8338, over `wasm_generate`), or a section listing (`dump_wat` :8351).
  Imports are `wasi_snapshot_preview1`'s (the runtime's `wasi_<name>`
  externs); control flow structured from the CFG (TG16).

## Where it's called

| Caller | What |
|---|---|
| `main.fd` | `wasm` → `cmd_wasm` (:5379) |
| `compiler.fd` | `compile_to_wasm`: front end → `lower` → `generate_wasm` / `dump_wat` |

Two WebAssembly routes work: `fid wasm` (this module, no C compiler) and
`ccompile --target wasm32-wasi` (C via zig cc).

## Findings — verified live

### FIXED (Nov 15 rewrite; Dec 4 probe) — every module fails validation

Probe: hello world (`fn add` + `println`) → 129,632-byte module (all of
core is compiled in). `WebAssembly.Module` rejects it: "type error in
constant expression (expected i32, got i64)" — the data segment offset is
`i64.const` (:1536) for a 32-bit memory (limits flag 0x00, :1439).
Patching that byte in a scratch copy gives the next error: "i64.load
expected type i32, found local.get of type i64" — addresses are i64 for a
32-bit memory. Rust's wasm.rs has the same `i64.const` (src/wasm.rs:1182).
So no program compiled by `fid wasm` loads in any engine. Fix: wrap
addresses to i32 (`i32.wrap_i64`) before memory ops and use `i32.const`
offsets, or declare memory64 (limits flag 0x04) everywhere.

## Findings — code inspection

### LOW — `--wat` is a section listing, not WAT (STILL TRUE, Dec 4)

`dump_wat` (:8351) prints section sizes and function names (its doc comment
says "not WAT text"); `cmd_wasm` still prints "Emitted WAT text" (Dec 4
probe).

### FIXED (rewrite) — stubs and silent zeros

- `MakeDyn`, `DynCall` and `CallPtr` are lowered (:4736-4840: table
  indexes, the out-pointer before the env as on nat_ir, 2g.108);
  `StructCopy` copies (:4594).
- `Grad*` and `Backward` call the autograd builtins; `Txn*` and `Unsafe*`
  are markers only, as on the other backends (txn snapshots are made by
  lowering). `Asm` gives 0 (no inline assembly under WASI, as on the C
  path, :5102).
- An unsupported machine operation in MIR-target mode is a build error
  (`wasm MIR backend: unsupported machine operations`, :8188), not a zero.

## Fix order

1. Make `cmd_wasm` say "section listing" for `--wat`, or write WAT text.

## Verification state

Nov 9 probe: `fid wasm` → module → `WebAssembly.validate` false (two errors
found, above). Dec 4: the header (:1-60), `generate_wasm`, `dump_wat` and the
CallPtr/DynCall/MakeDyn/StructCopy/Asm/marker arms read; a two-function
program built and run under Node with build/r4/fid.exe (prints 5, exit 0).

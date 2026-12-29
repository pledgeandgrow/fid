# EV29 sandboxed FFI: the glue compile-and-run gate

Roadmap entry: [EV29](../roadmap/evolution-roadmap.md) in
[docs/roadmap/evolution-roadmap.md](../roadmap/evolution-roadmap.md).
`scripts/evolution_sandbox.py` turns a versioned extern-declaration
document (`fides-sandbox-externs-v1`) into a plan plus wasm2c-style C
thunk glue; this page is the reviewed contract that glue compiles against
and the measured result of running sandboxed code on this machine.

## What was proved

- The generated glue compiles clean (`-std=c11 -O2 -Wall -Wextra
  -Werror`) and its assertions pass under both gcc and clang on this
  machine.
- Sandboxed functions run inside a linear-memory region; a function that
  deliberately reads outside it is refused, counted, and returns a
  bounded result.
- Struct-by-value parameters cross as packed little-endian records,
  callbacks reach the right host function through the host-call table
  (including reentrant glue calls inside a callback), and every glue
  call leaves `allocations_live`, `bytes_live` and the host table empty —
  on success and on every failure path.
- The same `sandbox_lib.c` compiles to wasm (`clang --target=wasm32`,
  linear memory imported) whose import section contains only the sandbox
  helpers and `env.memory`, and the wasm2c translation of that module
  runs and passes the same checks through a thin host shim.

## The ABI contract (`tests/tooling/ev29/sandbox_abi.h`)

- One contiguous region of host memory per `FdSandbox` (default 1 MiB,
  `FD_SANDBOX_DEFAULT_SIZE`). Offset 0 is reserved as
  `FD_SANDBOX_NULL`; `fd_sandbox_alloc` never returns it.
- First-fit heap with a host-side block table (region holds no
  metadata), 16-byte rounding, zeroed allocations, coalescing on free.
  The host can therefore assert `allocations_live`, `bytes_live`,
  `peak_bytes` and `total_allocations` directly.
- Every access is range-checked: `fd_sandbox_range`, `fd_sandbox_read`
  and `fd_sandbox_write` (+ `u8` and `u16/u32/u64_le` variants), and
  `fd_sandbox_memcpy` (overlap-safe). Refusals increment `refused` and
  leave memory untouched. Reads return `bool`; there is no unchecked
  accessor.
- Host raw pointers never enter linear memory. The region base lives in
  the host-side struct; everything the module sees is a `uint64_t`
  offset. Boundary copies (`fd_sandbox_write/read`) take host pointers
  chosen by the host side only.
- Host callbacks go through the table only: the glue calls
  `fd_sandbox_install_host` for each callback parameter, passes the
  module a `uint32_t` index, and `fd_sandbox_remove_host`s the entry on
  success and on failure. `fd_sandbox_call_host` refuses unknown or
  removed indices (`FD_SANDBOX_HOST_REFUSED`, counted in `refused`).
  The table has 16 slots, so nested (reentrant) glue calls take their
  own slots.

## The import policy (`tests/tooling/ev29/wasm_imports.py`)

A module built with `-Wl,--import-memory -nostdlib -Wl,--allow-undefined`
imports its linear memory plus the sandbox helpers and nothing else:
`wasm_imports.py` parses the import and export sections and fails on any
module outside `env`, any `env` name outside the helper set, or an
exported `memory`. No `wasi_snapshot_preview1`, no `wasi_unstable`, no
thread or clock built-ins: a module whose only imports are the sandbox
helpers cannot start threads or make syscalls. On this run the module
imports exactly `env.memory` and six helpers
(`fd_sandbox_read_u8/u16_le/u32_le/u64_le`, `fd_sandbox_call_host`,
`fd_sandbox_memory_size`).

## Running the gate

```
bash tests/tooling/ev29-sandbox-glue-check.sh
```

generates the glue from `tests/tooling/ev29/externs.json`, runs the
focused static-tool tests in
`tests/tooling/evolution-static-tools-test.py`, compiles and runs the
host check under gcc and clang, builds the wasm module and checks its
import policy, and prints one line:

```
ev29 sandbox glue: PASS (gcc, clang)
```

The wasm2c leg additionally needs the wabt tools, fetched by hand (the
gate never downloads). Recipe, into an empty directory so the untrusted
binaries stay quarantined:

```
mkdir -p build/ev29/wabt && cd build/ev29/wabt
curl -L -O https://github.com/WebAssembly/wabt/releases/download/1.0.42/wabt-1.0.42-windows-x64.tar.gz
curl -L -O https://github.com/WebAssembly/wabt/releases/download/1.0.42/wabt-1.0.42-windows-x64.tar.gz.sha256
sha256sum -c wabt-1.0.42-windows-x64.tar.gz.sha256 && tar -xzf wabt-1.0.42-windows-x64.tar.gz
```

The gate picks up `build/ev29/wabt/wabt-*/bin/wasm2c(.exe)` if present,
translates `sandbox_lib.wasm` back to C and runs
`tests/tooling/ev29/wasm2c_host.c` (same policy, same mirrors) against
`tests/tooling/ev29/wasm_rt_shim.c`, a minimal runtime: the module needs
no memory allocation, only init state, a TLS slot and an unreachable
trap, so the untrusted `wasm-rt-impl.lib` is not linked.

## Measured overhead on this machine

AMD Ryzen 7 250 (8 cores, x86-64 Windows), gcc 15.2.0 (MinGW-w64 UCRT)
and clang 21.1.0, both at `-O2`, Dec 29 run. Per call, best of 3 batches
of at least 2,000,000 iterations (0.3 s of work for calls above ~160 ns).
`sandbox_direct` calls the module function directly (helpers still
range-check every access, no marshalling); `glue` goes through the
generated thunk including the copy into linear memory; `host_direct` is
the same work in plain host C.

| bench | gcc | clang |
|-------|-----|-------|
| scalar call, glue | 2.0 ns | 2.1 ns |
| scalar call, direct | 2.6 ns | 2.1 ns |
| glue overhead per scalar call | <= measurement floor (~0.6 ns noise) | ~0 ns |
| 1 KiB buffer through glue (decode) | 685 ns | 680 ns |
| 64-byte string through glue | 55.6 ns | 47.5 ns |
| 256 KiB sum, glue | 20.8 us (1.45x host) | 22.6 us (1.56x host) |
| 256 KiB sum, sandbox_direct | 14.4 us (1.00x host) | 16.3 us (1.13x host) |
| 256 KiB sum, host_direct | 14.4 us | 14.5 us |

The sandboxed execution of the library's own work costs 1.0-1.1x; with
full glue marshalling 1.4-1.6x — inside the 1.2-2x band RLBox reports.
Glue overhead on a scalar call is below the measurement floor. The
per-byte decode cost (~0.67 ns/byte) is dominated by the one range-check
per byte of the strict helper ABI; a wasm2c-style direct-access module
would trade that check for the region bounds alone.

## Not implemented (handled separately)

- extern AST extraction from Fides source: the input document is
  hand-written JSON (`externs.json`), not produced from `extern` blocks.
- `fid audit` reporting which externs run sandboxed.
- A real existing C library (libpng) translated end to end; the module
  here stands in for it.
- Wasm execution on a wasm interpreter/backend: the wasm module is
  checked (imports) and translated (wasm2c), but not executed as wasm.
- The sandboxed module cannot yet be granted its own threads or
  syscalls — by policy it never will be; libraries needing them stay on
  the process-isolation pattern named in the roadmap entry.

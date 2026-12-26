# Fides vs Rust

An honest comparison for people deciding whether to write something new in
Fides or reach for Rust. Both languages bet on ownership + borrows + no
garbage collector; they differ mainly in toolchain ambition, safety model
surface, and maturity.

## Where they overlap

| Concern | Rust | Fides |
|---|---|---|
| Memory safety | ownership + borrow checker | ownership + borrow checker (`--borrowck=on` default) |
| Null | `Option<T>` | `Option<T>` |
| Errors | `Result<T,E>` | `Result`/`Option`, plus `panic` for unrecoverable |
| Generics | monomorphized | monomorphized |
| Traits | `trait`/`impl` | `cap`/`impl` |
| Closures/tasks | `async`/threads | green-thread `task_go`/`task_run` |
| Format strings | `println!("{}", x)` | `f"{x}"` interpolated strings |
| FFI | `extern "C"` | `extern "C" link "lib"` |

For a Rustacean the porting notes are in
[from-rust.md](from-rust.md); the headline is that the model carries over
with simplifications — second-class references, no macros.

## Where Fides is different

**The compiler is written in Fides.** `compiler/*.fd` compiles itself and
the build verifies a stage-2 == stage-3 fixpoint. Rust's compiler is
~1M lines of Rust plus `rustc` bootstrap machinery; Fides's self-hosted
compiler is a few hundred kilolines of the language it compiles.

**No external toolchain for native output.** `fid emit` produces a Windows
PE, Linux ELF (x86-64, AArch64, RISC-V), WASM or a bare-metal/UEFI image
with **no assembler, linker or C compiler**. Rust always needs `cc` for
linking (or a bundled one); Zig bundles everything but is not self-hosted.

**Capability-based sandboxing.** `use m with { IO, FS, Net }` grants what an
imported module may touch, and the checker follows the call graph — a call
that reaches an ungranted capability is a compile error. Rust has `unsafe`
as a per-function escape hatch; Fides makes effects and capabilities
first-class (`!IO` effect annotations, `@crashfree`, `@no-alloc` contracts
the checker enforces).

**One binary.** `fid` is compiler + interpreter + debugger + formatter +
linter + LSP server + test runner + fuzzer. The Rust equivalent is
`rustc` + `cargo` + `rustfmt` + `clippy` + `rust-analyzer` + `miri` + ….

## Performance — the honest part

From `docs/benchmarks.md` (Dec 2, 2026, quiet machine, best of 5; Fides
`pe_ir` vs `rustc -C opt-level=3`):

| Program | Fides / Rust |
|---|---:|
| fib | 1.40× |
| loop (integer arithmetic) | 0.99× |
| spectral | 1.32× |
| nbody | 6.97× |
| fannkuch | 1.99× |
| regex | 2.66× |
| json | 1.70× |
| compiler (self-compile workload) | 1.70× |

Generated code is roughly **1–3× slower than rustc -O3** on compute kernels
and up to ~7× on `nbody` (vector header checks and memory-resident values
are the known gap). Compile speed: `fid check` is within ~3× of rustc at
100k lines; the native `emit` path is slower (iropt dominates). Binary
size: a stripped Fides hello-world is ~153 KB on Linux vs ~375 KB for a
stripped Rust hello — Fides's runtime is smaller, Rust's is more
optimized.

**Rust wins**: runtime performance, ecosystem (crates.io), platform
coverage, hiring pool, stability guarantees, compile speed at scale.

**Fides wins**: zero-toolchain native builds, capability sandboxing,
self-hosted compiler you can read end-to-end in a weekend, one binary for
the whole workflow, and a runtime small enough to ship in a kernel or a
WASM module.

## When to pick which

- Pick **Rust** for production systems work today: you get a decade of
  optimization, a crate for everything, and engineers who already know it.
- Pick **Fides** if you want to *study or extend a whole compiler*, need
  capability-checked modules, are targeting bare metal/UEFI/WASM without a
  C toolchain, or are writing a small trusted tool where a 153 KB static
  binary and readable source beat ecosystem reach.

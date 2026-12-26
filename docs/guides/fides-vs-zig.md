# Fides vs Zig

Both languages reject a garbage collector and a hidden runtime; they
disagree about where safety lives. Zig puts the programmer in charge of
allocators, layouts and build modes; Fides keeps ownership and borrow
checking on by default and moves the sharp edges behind annotations.
For the syntax-level porting notes see [from-zig.md](from-zig.md).

## The big difference: who checks what

| Concern | Zig | Fides |
|---|---|---|
| Memory safety | manual; safety-checked `ReleaseFast`/`ReleaseSmall` off | borrow checker always on (`--borrowck`); `unsafe {}` is the escape |
| Allocation | explicit `Allocator` everywhere | owned values + runtime allocator; `p_malloc`/`p_free` for raw cases |
| Errors | error sets `error{A,B}!T` | `Result`/`Option` values or `panic`; effects checked at `use` boundaries |
| Compile-time | `comptime` is a first-class, powerful evaluator | `comptime` exists but is a smaller evaluator |
| Effects/capabilities | none | `use m with { IO, FS }` — checked module capabilities |
| Self-hosting | no — stage0 is C++ | yes — stage2 == stage3 fixpoint verified |
| Toolchain | `zig` does build+cc+asm | `fid` alone emits PE/ELF/WASM/bare-metal |

Zig's philosophy is "the language is a small honest core; power users opt
into control." Fides's is "safety is the default; you annotate when you
want to go lower." A Zig programmer will find Fides *more* constrained in
the middle (no allocator params, no error sets, references are
second-class) and *less* constrained at the edges (capabilities, effects,
`@repr(C)`/`@packed`/`@simd` where needed).

## Performance — honest numbers

`docs/benchmarks.md`, Dec 2/25 quiet-machine runs (`zig build-exe
-O ReleaseFast` vs `fid emit` pe_ir; Fides also has a `--nat` machine
layer):

| Program | Fides pe_ir | Zig | Note |
|---|---:|---:|---|
| sort | 0.23 s | 0.62 s | Fides's radix sort wins here |
| knucleotide | 2.79 s | 0.45 s | Zig ~6× faster |
| pidigits | 1.82 s | 2.37 s | Fides faster |
| loop | ~1.38 s | ~1.39 s | parity |

Against C (`zig cc -O2`) the pe_ir backend is ~1.3–4× slower on the work
set. The `--nat` machine layer is the newer path and is where active
optimization is happening; treat pe_ir numbers as the current floor, not
the ceiling.

**Zig wins**: peak generated-code performance today, `comptime`
metaprogramming, C-interop depth, mature cross-compilation matrix, a
larger systems community.

**Fides wins**: borrow-checked memory safety without `@cImport` hazards,
capability sandboxing, self-hosted compiler, single-binary toolchain with
no C compiler anywhere in the loop, and WASM/UEFI/bare-metal targets from
the same frontend.

## When to pick which

- Pick **Zig** for performance-critical systems code where you want
  comptime metaprogramming and are comfortable managing memory yourself.
- Pick **Fides** when you want Rust-like safety guarantees with a
  compiler you can audit end-to-end, when modules must declare their
  effects, or when the deliverable is a small static binary for an
  unusual target (UEFI, bare metal, WASM) with zero external toolchain.

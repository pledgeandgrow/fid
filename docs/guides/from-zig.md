# Coming from Zig

Zig and Fides share a goal — honest systems code with explicit control —
and arrive from different directions: Zig exposes allocator and memory-layout
control directly and makes many runtime checks build-mode dependent; Fides
keeps ownership/borrow checking and lets you annotate stricter contracts.

## Syntax map

| Zig | Fides |
|---|---|
| `fn f(a: i64) i64` | `fn f(a: i64) -> i64` |
| `const x = 1` / `var x` | `val x = 1` / `var x` |
| `comptime` | `comptime` — exists, but a smaller evaluator (`compiler/comptime_eval.fd`) |
| `@This()`, `@intCast` | plain casts `x as T` — fewer builtins, more library |
| `struct { ... }` | `struct X { ... }` — nominal, with `impl` blocks |
| `error{...}` + `!T` | `Result`/`Option` + `panic` — errors are values or traps, not error-sets |
| `defer` | `defer { ... }` — at function exit, not block exit; `@zeroize` for secrets |
| `Allocator` params | none — `p_malloc`/`p_free` runtime, ownership inserts frees |
| `std.fmt.print` | `println(...)` |
| `@safety`/`ReleaseSmall` | annotations: `@crashfree`, `@no-alloc`, `@packed`, `@repr(C)`, `@simd` |
| `zig build` | `fid emit` (native PE/ELF), `fid ccompile` (via C) |

## The big inversion

Zig makes allocator plumbing explicit and selects many runtime safety checks
by build mode. Fides borrow-checks by default (`--borrowck=on`), the runtime
owns allocation, and annotations state additional contracts or select defined
low-level behaviour such as wrapping arithmetic.

- `@no-alloc` on a function asserts it doesn't allocate (used by the
  optimizer as a fact; a compile contract, not a runtime check).
- `@wrapping` opts into wrap-around arithmetic for a function.
- `@packed`/`@repr(C)` give exact/`extern` layouts — the Fides answer
  to `packed struct`/`extern struct`.
- Inline assembly (`asm!`) exists with clobber lists: pe_ir and the
  machine layer run its template in the process, a `--bare` build encodes
  50+ x86 instructions (`compiler/pe_ir_stubs.fd` `pe_asm_encode`); see
  `docs/reference/reference.md`.

## Where Fides is lower-level than Zig, and where it isn't

Lower-level / more exposed:
- Direct PE/ELF/Mach-O emission with no C toolchain (`fid emit`),
  bare-metal `fid emit --bare`, `@interrupt`/`@firmware` for OS work,
  `@constant_time` checked again on the generated machine code (pe_ir,
  nat_ir).

Not lower-level:
- No `comptime` metaprogramming parity. Fides runs ordinary functions at
  compile time and provides reflection, `comptime gen`, splice, embed and
  inline loops, but its type-level metaprogramming is smaller than Zig's.
- No allocator parameterization convention — the runtime's allocator
  is fixed (per-thread free lists); if you need arenas, `use arena;`
  explicitly.
- References can't outlive what they borrow (no `&T` in a `Vec`; a
  struct holds one only with a lifetime parameter), which Zig would never
  restrict. Indices and owned containers are the idiom.

## Generics

Both monomorphize. `fn id<T>(x: T) -> T` exists; bounds come from `cap`
requirements rather than trait bounds syntax-heavy generics. The
monomorphizer (`compiler/mono.fd`) stamps per-type copies, same as Zig.

## Porting checklist

- `error{}` unions → `Result` or `panic` (decide: is it recoverable?).
- `defer` → `defer { ... }` (it runs at function exit, so a loop body's
  cleanup becomes an explicit call), or `@zeroize`.
- allocator arguments → delete; use owned `Vec`/stdlib containers.
- `comptime` type-building → generics + `cap`, or Fides reflection and
  `comptime gen`; not every Zig type-level construct has a direct equivalent.
- `@setRuntimeSafety(false)` regions → `@crashfree`/`@wrapping`
  annotations + `fid run --checked-alloc` during debug.

# Writing Fides: a cheat-sheet for AI agents

Fid is a systems language; **Fides** is its compiler (`fid`). This page is the
fast path for generating correct Fid. The canonical rules live in
[reference.md](../reference/reference.md); this page is the map, not the
territory. When in doubt, run `fid check` — it is the oracle.

## The 30-second version

```rust
module hello;

use fs with { FS };              // capabilities: this module may touch the filesystem

fn main() -> i64 {
    val name = "world";          // val: cannot rebind. var: can assign.
    var total = 0;
    for i in 1..=100 {
        total += i;
    }
    println(f"Hello, {name}! total = {total}");
    return 0;
}
```

- One file = one module. `fn name(args) -> Ret !Effects { }`.
- Types are inferred; annotate when the compiler asks or for clarity.
- Strings interpolate with `f"...{expr}..."`. Plain `"..."` is a `str`.
- Comments: `//` and `/* */`. Doc comments `///` feed `scribe`.

## Commands (the verification loop)

```bash
fid check file.fd      # types, borrows, effects — run this first, always
fid run file.fd        # interpret; add --leaks to audit memory
fid test file.fd       # run every test_* function, each in its own process
fid fmt file.fd        # format (fid fmt -w to write)
fid fix file.fd        # apply the compiler's suggested fixes
fid explain-error E110 # what an error code means, with an example and fix
fid emit file.fd -o out.exe   # native executable, no toolchain needed
fid ccompile file.fd -o out   # through C (needs zig cc / gcc / clang)
```

Workflow for generated code: write → `fid check` → `fid run` → `fid test`.
Never claim a Fid program works without having run `fid check` on it.

## Semantics that differ from Rust/Go/Zig

- **Ownership, one rule**: a variable owns its value and drops it at scope
  end. Reading borrows. `var b = a` on a `Vec`/`HashMap`/`str` gives an
  *independent value* (copy-on-write), not a move or a shared reference.
- **References are restricted**: store one in a struct only with a lifetime
  parameter (`struct S<'a, T> { v: &'a Vec<T> }`); returning one must tie it
  to an input (`fn f<'a, T>(v: &'a Vec<T>) -> &'a T`). Lifetimes are usually
  inferred — ordinary code needs no annotations.
- **Capabilities on imports**: `use m with { IO, FS }` grants what the module
  may do; calling something needing an ungranted capability is a compile
  error. `sandbox { }` blocks are checked transitively.
- **Effects in signatures**: `-> i64 !{}` declares purity; `!IO`, `!Net`
  etc. are inferred across the call graph and under-declaring is an error.
- **No macros.** `comptime` runs ordinary Fid at compile time instead.
- **`unsafe { }`** marks blocks the safety rules do not cover; `fid audit`
  lists every unsafe block a program reaches.
- **Annotations**: `@no-alloc`, `@bounded-stack`, `@constant_time`,
  `@secret`, `@grid - safe`, `@shape(...)`. `fid qualify` emits the safety
  evidence as JSON.

## Types and literals

- Integers: `i8 i16 i32 i64 i128`, unsigned `u*`, floats `f32 f64`, `bool`,
  `str`, `void`. Suffixes work: `42u8`, `3.14f32` — a suffix that does not
  fit is an error. Char literal `'A'` is an **integer** (its scalar value).
- `1e-8` is a float (exponent without a decimal point is allowed).
- Collections: `Vec<T>`, `HashMap<K,V>`, `str` (bounds-checked; test for
  null with `(s as i64) == 0` — on a `str`, `s == 0` is a *text* comparison).
- Options/results: `Option<T>` (`Some`/`None`), `Result<T,E>`; `?` propagates.
- Structs `struct P { x: i64 }`, enums with payloads `enum E { A(i64), B }`,
  `impl` blocks, generics with inference and turbofish `f::<i64>(x)`,
  `dyn Trait`.
- Pointers: `&T`, `&mut T`, `*const T`, `*mut T`, `Ptr(T)`. Bit-cast before
  taking field addresses of `Ptr(Struct)` values.

## Control flow

`if/else` (an expression), `match` with patterns (`_`, literals, tuple
patterns `(a, b)`, `Type::Variant(x)`, guards `pat if cond =>`), `for x in
coll { }`, `while`, `loop`, `break`/`continue` with values, `guard c =>
stmt`, `defer { }`, `try { }`, labeled nothing — use `return`.

Concurrency: `spawn expr`, `await`, `task_panicked`, `select { }`,
`parallel { }`, `handle { } with { }` (resumable handlers). A panic in a
task is confined to it on `fid run` and pe_ir executables.

## Common errors and fixes

| Symptom | Meaning | Fix |
|---|---|---|
| `E080 borrow error` | mutating/aliasing while borrowed or iterated | restructure; don't push to a Vec inside `for x in v` |
| `E110 effect error` | function does IO but declares `!{}` | declare the real effect or refactor |
| Capability error | module uses IO/FS/Net without grant | add it to the `use ... with { }` list |
| Lifetime error | returning/storing a reference untethered | add `<'a>` params or return an owned value |
| "cannot change v while a for loop iterates" | same as E080 for loops | collect first, then mutate |
| Ownership/drop errors at scope end | value used after move-like consume | `@linear` types consume; ordinary values copy-on-write |

Every error has a code; `fid explain-error <CODE>` prints the explanation,
a minimal example and the fix. `fid fix` applies machine-applicable fixes.

## Hard rules (the compiler enforces these; do not fight them)

- Bounds, overflow and double-free checks panic in **every** build.
- `Vec`/`HashMap`/`str` are not synchronized across tasks.
- `check` is not proof: it still passes programs that fault at run time.
  Test with `fid run`.
- Generated code is correct-first, not fast: expect it to be slower than
  Rust on numeric hot loops.

## Where to look next

- [reference.md](../reference/reference.md) — every rule, with the compiler
  function that enforces it.
- [language-guide.md](../reference/language-guide.md) — where `fid` and the
  frozen `fidesc` differ.
- [error-codes.md](../reference/error-codes.md) — the full E-code list.
- [cookbook.md](cookbook.md) — files, JSON, HTTP, tasks in 20 lines each.
- [coming-from guides](migrating.md#coming-from-rust) — Rust/Go/Zig/C/Python mappings.

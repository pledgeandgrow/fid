# Coming from Rust

Fides will feel familiar: ownership, borrows, `struct`/`impl`, traits,
generics by monomorphization, no null, `Option`/`Result`, panics for
unrecoverable errors. The differences are mostly simplifications —
and a few genuinely different ideas (effects, `cap`, annotations).

## Syntax map

| Rust | Fides |
|---|---|
| `let x = 1;` / `let mut x` | `val x = 1;` / `var x = 1;` |
| `fn f(a: i32) -> i32` | `fn f(a: i64) -> i64` |
| `impl Foo { fn m(&self) }` | `impl Foo { pub fn m(self: Foo) }` — self type is explicit |
| `trait T { fn m(&self); }` | `cap T { fn m(self) -> i64; }` |
| `impl T for Foo` | same: `impl T for Foo` |
| `Box<dyn T>` / `&dyn T` | `dyn T` — cast with `x as dyn T` |
| `match x { Some(v) => .. }` | `match x { Option::Some(v: i64) => { .. } }` |
| `x.unwrap_or(0)` | `x ?? 0` |
| `println!("{}", v)` | `println(f"{v}")` or `println(int_to_str(v))`; specifiers exist (`f"{x:.2}"`, `f"{n:5}"`, `f"{x:#x}"`) but not `{:?}` |
| `Vec<T>` methods | `Vec::new()`, `v.push`, `v.get`, `v.len` — same idea |
| `s.len()`, `s.trim()`, `s.find("x")`, `s.split(',')`, `s.contains("x")` on `&str` | the same on `str`: `s.len()`, `s.trim()`, `s.find("x")` (`-1` if absent, not `None`), `s.split(",")`, `s.contains("x")`; `s.parse::<i64>()` is `s.parse_int()` (0 if not a number) |
| `for (i, x) in v.iter().enumerate()` | `for i, x in v` (`i` is an `i64`) |
| `usize`, `isize`, `char` | the same names: `u64`, `i64` and `u32` (a char is a Unicode scalar value) |
| `fn f<T>(x: T) where T: Show` | the same |
| `A \| B =>`, `(a, b) =>`, `P { x, .. } =>` | the same patterns |
| `flags & 1 != 0` | write `(flags & 1) != 0`: without the parentheses it is an error, because `&` binds looser than `!=` in Fid |
| `use crate::m` | `use m;` or `use compiler::m;` (path namespaced) |
| `#[derive(Debug, Clone)]` | `@derive(Debug, Clone)` (also `Serialize`, `Deserialize`, `Default`, `PartialEq`); any `#[…]` but `#[test]`, `#[should_panic]`, `#[ignore]` and `#[edition(N)]` is an error |
| `cargo build` | `fid emit file.fd` (native) / `fid run` (interp) |

## Ownership — what carried over

- `&`/`&mut` borrows and the borrow checker (`--borrowck=on|warn|off`,
  default on). `&mut` is exclusive; immutable borrows coexist. Violations
  are compile errors, same as Rust.
- Ordinary assignment does **not** move a value: it creates an independent
  value, with copy-on-write for shared heap buffers. `@linear` structs are
  the exception and must be consumed exactly once.

## What does NOT carry over

- **References are second-class.** A `&T` can be passed, held in a
  local and returned from a function that borrows it from a parameter; it
  can't go into a `Vec`, a task or an escaping closure, and a struct holds
  one only with a lifetime parameter (`struct View<'a> { r: &'a T }`).
  Lifetimes are inferred everywhere else, so most code writes none
  (reference §8.4). Design with indices, copies or owned handles — this is
  the biggest porting adjustment.
- **No macros.** No `macro_rules!`, no proc macros. `println` is a
  builtin, not a macro; `f"{x}"` builds a `str` and takes format
  specifiers — `f"{x:.2}"`, `f"{n:5}"`, `f"{x:#x}"` — but no `{:?}`-style
  debug form.
- **`panic`, not `Result`-everywhere.** Functions that can fail
  recoverably return `Option`/`Result`, and `e?` passes a `None` or `Err`
  up as Rust's `?` does, but the default error path is `panic(...)` with a
  trace.
- **Annotation-driven codegen.** `@crashfree` (may not panic),
  `@no-alloc`, `@wrapping`, `@send`, `@secret`, `@repr(C)`,
  `@packed`, `@simd` — these are *trusted* contracts the compiler uses;
  some are verified, some are trusted (docs/reference/safety-rules.md).
- **Effects are part of the signature.** Every function has an inferred
  effect set (`IO`, `Net`, `Spawn`, `Diverge`, `Alloc`, ...); write
  `!{}` or `!{IO}` after the result type and the body is held to it
  (reference §9.1). The optimizer uses the sets too.

## A Rust program and its Fides port

```rust
// Rust
trait Speak { fn speak(&self) -> i64; }
struct Cat;
impl Speak for Cat { fn speak(&self) -> i64 { 7 } }
fn main() {
    let c: Box<dyn Speak> = Box::new(Cat);
    println!("{}", c.speak());
}
```

```fides
// Fides
cap Speak { fn speak(self) -> i64; }
struct Cat { }
impl Speak for Cat {
    pub fn speak(self: Cat) -> i64 { return 7; }
}
fn main() -> i64 {
    val c = Cat { } as dyn Speak;
    println(int_to_str(c.speak()));
    return 0;
}
```

## Concurrency

| Rust | Fides |
|---|---|
| `thread::spawn(f)` | `task_go("f", arg)` (green threads) or `spawn` |
| `join_handle.join()` | `task_done(t)` / `task_result(t)` / `task_run()` |
| `rayon::join(a,b)` | `parallel { a | b }` |
| `mpsc::channel` | `use channel;` |
| `Mutex<T>` | `Mutex<T>` from `use sync;` (`mutex_new(v)`, `.get()`, `.set(v)`, `.update(f)`) |

Spawned-task arguments must be `@send`-safe — same idea as `Send`.

## Mindset differences

- Fides trades Rust's expressiveness at the edges (stored references,
  macros, trait objects in generics) for a smaller, self-hosted compiler
  you can read end to end. If you find yourself fighting the escape
  check, the intended answer is usually an index or an owned `Vec`.
- The compiler is younger: when you hit a rough edge, check
  `docs/reference/known-bugs.md`.

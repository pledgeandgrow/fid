# Migrating to Fides

> Merged Dec 29, 2026 (docs consolidation) from seven guides:
> `fides-vs-rust.md`, `fides-vs-zig.md`, `from-c.md`, `from-go.md`,
> `from-python.md`, `from-rust.md` and `from-zig.md`. Each former guide is
> one section below; older documents citing those names mean the section
> here. The generated feature-comparison tables live in
> [reference/positioning.md](../reference/positioning.md); every measured
> number lives in [../benchmarks.md](../benchmarks.md) — this guide quotes
> none of its own.

## Fides vs Rust

An honest comparison for people deciding whether to write something new in
Fides or reach for Rust. Both languages bet on ownership + borrows + no
garbage collector; they differ mainly in toolchain ambition, safety model
surface, and maturity.

### Where they overlap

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
the [Coming from Rust](#coming-from-rust) section; the headline is that the model carries over
with simplifications — second-class references, no macros.

### Where Fides is different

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

### Performance — the honest part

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

### When to pick which

- Pick **Rust** for production systems work today: you get a decade of
  optimization, a crate for everything, and engineers who already know it.
- Pick **Fides** if you want to *study or extend a whole compiler*, need
  capability-checked modules, are targeting bare metal/UEFI/WASM without a
  C toolchain, or are writing a small trusted tool where a 153 KB static
  binary and readable source beat ecosystem reach.

## Fides vs Zig

Both languages reject a garbage collector and a hidden runtime; they
disagree about where safety lives. Zig puts the programmer in charge of
allocators, layouts and build modes; Fides keeps ownership and borrow
checking on by default and moves the sharp edges behind annotations.
For the syntax-level porting notes see the [Coming from Zig](#coming-from-zig) section.

### The big difference: who checks what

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

### Performance — honest numbers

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

### When to pick which

- Pick **Zig** for performance-critical systems code where you want
  comptime metaprogramming and are comfortable managing memory yourself.
- Pick **Fides** when you want Rust-like safety guarantees with a
  compiler you can audit end-to-end, when modules must declare their
  effects, or when the deliverable is a small static binary for an
  unusual target (UEFI, bare metal, WASM) with zero external toolchain.

## Coming from C

Fides is what a C programmer reaches for when they want C's output —
a standalone native binary with predictable layout — but not C's
UB-driven debugging sessions. If you write firmware, parsers, or
daemons in C, this is the shortest distance.

### Syntax map

| C | Fides |
|---|---|
| `int f(int a)` | `fn f(a: i64) -> i64` |
| `int x = 1` | `val x = 1` or `var x = 1` |
| `struct P { int x; }` | `struct P { x: i64 }` |
| `p->x` / `p.x` | `p.x` — no `->`; field access is uniform |
| `malloc`/`free` | owned values + `use arena;`/`p_malloc` when you must |
| `char*` | `str` (immutable, length-tagged) or `Vec<u8>`-style buffers |
| `NULL` | `Option::None` — can't deref without checking |
| `return -1` errors | `Option`/`Result`, or `panic` for fatal |
| `switch` | `match x { ... }` |
| `goto cleanup` | `defer { ... }` (runs when the function returns) or early `return` |
| `#include` | `use module;` — real modules, not text inclusion |
| `-DNDEBUG` asserts | `panic` stays in release; checks are semantic |
| `gcc x.c -o x` | `fid emit x.fd` (native) or `fid ccompile x.fd` (via C) |

### What replaces the dangerous idioms

| C idiom | Fides answer |
|---|---|
| `T* out` param | return the value, or `&mut` borrowed out-param |
| buffer + len pairs | `str`/`Vec` carry their length; bounds-checked |
| tagged unions by hand | `enum`/`Option`/`Result` with payload + `match` |
| `void*` polymorphism | generics (`fn f<T>(x: T)`) or `dyn Cap` objects |
| macro generics | real generics, monomorphized |
| vtables by hand | `cap` + `impl Cap for T` + `x as dyn T` |
| `setjmp`/error codes | `panic` (trace + nonzero exit) / `Option`/`Result` |

### The C things that map directly

- `@repr(C)` — exact C ABI layout for FFI/hardware structs.
- `@packed` — `__attribute__((packed))`: field_align=1, no padding.
- `@thread_local var` — C's `_Thread_local`/`__thread` for numbers and
  bools (reference §2.7); `@cpu_local` was removed (CN79).
- Inline `asm!` with clobber lists — pe_ir and the machine layer run its
  template in the process; a `--bare` build encodes 50+ x86 instructions
  (`compiler/pe_ir_stubs.fd` `pe_asm_encode`).
- `fid emit --bare` — bare-metal mode, no stdlib or core.fd: freestanding
  like `-ffreestanding`.
- `p_inb`/`p_outb`/MMIO-style volatile access (`use volatile;`).
- Constant-time enforcement: `@constant_time` code may not branch on,
  divide or index by a secret; the source is checked, then the C path and
  the native backends' code (pe_ir, nat_ir) again (`test_ct_asm.fd`).
- FFI: `fid parse-header <h>` generates bindings from a C header.

### Ownership — the part that isn't C

Fides inserts `free` calls for you, based on ownership: a value has one
owner, dies when the owner does, and `&`/`&mut` borrows are checked so
no use-after-free compiles. Concretely, this rejects:

```fides
var v: Vec<i64> = Vec::new();
var p = &v;            // ok, borrow
// can't put p in a Vec, send it to a task, or return it past v's life
```

References don't escape the values they borrow, so the compiler rules out
dangling pointers without a GC; a struct that holds a reference takes a
lifetime parameter, and nothing else needs one. The C habit
of returning `char*` into a caller's buffer translates to returning
owned `str`/`Vec` or writing into a `&mut` parameter.

### A realistic port

```c
// C
int count_lines(const char* path) {
    FILE* f = fopen(path, "r");
    if (!f) return -1;
    int n = 0; char buf[4096];
    while (fgets(buf, sizeof buf, f)) n++;
    fclose(f); return n;
}
```

```fides
// Fides
use core;
use file;
use string;

fn count_lines(path: str) -> i64 {
    if !file_exists(path) { return -1; }
    var text: str = file_read(path);
    var n: i64 = 0;
    var i: i64 = 0;
    while i < str_len(text) {
        if str_byte_at(text, i) == 10 { n = n + 1; }
        i = i + 1;
    }
    return n;
}
```

No `fclose`, no buffer size, no null check on `text` — `file_read`
returns an owned string that frees itself.

### Watch out for

- `str` is immutable and length-tagged; in-place byte munging uses
  `Vec`/buffer APIs, not pointer arithmetic.
- `i64` is the default integer; narrower/unsigned types exist but the
  idiom is i64-until-you-need-layout (then `@repr(C)`/`@packed`).
- `panic` instead of `assert(false)`+`abort()` — it prints a source
  trace. `@crashfree` marks code that must never panic.

## Coming from Go

The obvious similarities end at "compiles to a native binary fast."
Fides has an ownership type system, generics, and algebraic-ish
`Option`/`Result` — more ceremony than Go, much less than Rust.

### Syntax map

| Go | Fides |
|---|---|
| `func f(a int) int` | `fn f(a: i64) -> i64` |
| `x := 1` | `val x = 1` (immutable) or `var x = 1` |
| `return v, err` | `return Option::Some(v)` / `Result`, or `panic` |
| `if err != nil` | `match r { Result::Ok(v) => .. }`, `r?` (return the error) or `r ?? default` |
| `interface { M() }` | `cap T { fn m(self) -> i64; }` — *explicit* `impl T for X` |
| `struct{}` | `struct X { field: i64 }` |
| `go f()` | `task_go("f", 0)` or `spawn` / `parallel { a | b }` |
| `chan int` | `use channel;` (`i64` values) |
| `defer f()` | `defer { f(); }` — runs when the function returns, last first |
| `nil` | none — `Option::None` |
| `append(v, x)` | `v.push(x)` |
| `map[string]int` | `HashMap::new()` + `m.insert("k", v)` |
| `fmt.Println` | `println(...)` — takes a `str`, not `any`; `f"{x}"` builds one |
| `go build` | `fid emit file.fd` |

### The mental-model changes

- **Ownership, not GC.** Values have one owner; `&`/`&mut` borrows are
  checked at compile time. There is no garbage collector — frees are
  inserted by the compiler (and provably-finished locals free early).
- **Interfaces are explicit.** A type satisfies a `cap` only through an
  `impl Cap for Type` block — no structural/implicit satisfaction.
  Trait objects are `dyn T`, cast explicitly with `x as dyn T`.
- **Errors are typed or fatal.** `panic("msg")` for bugs/invariants
  (prints a trace, nonzero exit); `Option`/`Result` for recoverable
  paths; `??` to unwrap-or-default.
- **No implicit zero-cost abstraction over everything.** `dyn` is a
  real pair (function table + env); closures are `{fn, env}` pairs.
- **Functions are not first-class packages.** `task_go` takes a *name*
  string, not a func value — the runtime resolves it. Closures do
  exist: `fn(x) -> i64 { return x + n; }`.

### Goroutine → task

```go
// Go
go worker(ch)
v := <-ch
```

```fides
// Fides — green threads, see stdlib/task.fd
var t: i64 = task_go("worker", 0);
while !task_done(t) { task_yield(); }
var v: i64 = task_result(t);
```

### What you'll miss, and what replaces it

- `recover()`: none; a panic ends the whole program, also from a task.
- implicit interfaces: explicit `impl` is more boilerplate, but the
  compiler can devirtualize single-impl calls — the explicitness is a
  feature for the optimizer.
- `errors.Is/As` chains: `panic` traces + `Result` variants instead.

### What Go doesn't have that Fides does

- Compile-time effect tracking: a function declared `!{}` (pure),
  `!{Read}`, `!{Alloc}` etc. has its inferred effects checked against the
  declaration (and optimizers exploit it).
- `@crashfree`/`@no-alloc` contracts on functions — closer to MISRA-style
  embedded discipline than anything in Go.
- Borrow-checked mutation: two `&mut` aliases can't exist, and a global
  that a spawned function writes must be a lock type (`Mutex<T>`,
  `Atomic`): a data race on it is a compile error.

## Coming from Python

Fid will feel strict at first. Every variable has one type, decided when
the program is compiled; there is no `None` that can turn up anywhere; a
list holds one kind of thing; and a program is compiled before it runs.
What you get for it is a single native executable that starts instantly,
runs at C speed, has no interpreter or packages to install next to it,
and fails at compile time for most of the mistakes a Python program finds
in production.

Naming: **Fid** is the language, **Fides** the compiler, `fid` the
command.

### Syntax map

| Python | Fid |
|---|---|
| `x = 1` | `var x = 1;` (can change) or `val x = 1;` (can't) |
| `x: int = 1` | `var x: i64 = 1;` |
| `def f(a, b=10):` | `fn f(a: i64, b: i64 = 10) -> i64 { … }` |
| `f(b=2, a=1)` | `f(b: 2, a: 1)` |
| `return a, b` | `return (a, b);` with `-> (i64, i64)`; `val (q, r) = f();` |
| `lambda x: x * x` | `fn(x: i64) => x * x` |
| indentation | `{ }` braces; `;` optional |
| `if … elif … else` | `if c { } else if d { } else { }` |
| `x if c else y` | `if c { x } else { y }` |
| `and`, `or`, `not` | `&&`, `\|\|`, `!` |
| `True`, `False`, `None` | `true`, `false`, `Option::None` |
| `for i in range(n)` | `for i in 0..n { }` |
| `for i in range(1, n + 1)` | `for i in 1..=n { }` |
| `for x in items` | `for x in items { }` |
| `for i, x in enumerate(items)` | `for i, x in items { }` |
| `while c:` | `while c { }`; `loop { }` for `while True` |
| `match x: case 1:` | `match x { 1 => { } _ => { } }` |
| `[]`, `l.append(x)`, `len(l)` | `Vec::new()`, `v.push(x)`, `v.len()` |
| `x in l` | `v.contains(x)` |
| `l[i]` | `v.get(i)` or `v[i]` (bounds-checked: a panic, not an exception) |
| `[x * x for x in l]` | `v.map(fn(x: i64) => x * x)` |
| `[x for x in l if x > 2]` | `v.filter(fn(x: i64) => x > 2)` |
| `{}`, `d[k] = v` | `HashMap::new()`, `m.insert(k, v)` |
| `d.get(k, 0)` | `m.get_or(k, 0)` |
| `k in d` | `m.contains(k)` |
| `len(s)` | `s.len()` (bytes, not characters) |
| `s.upper()`, `s.split(",")`, `s[1:4]` | `s.to_upper()`, `s.split(",")`, `s.slice(1, 4)` |
| `s.strip()`, `s.find("x")`, `"x" in s`, `s.startswith("a")` | `s.trim()`, `s.find("x")` (-1 if absent), `s.contains("x")`, `s.starts_with("a")` |
| `", ".join(parts)` | `str_join(parts, ", ")` (`use string;`) |
| `str(n)`, `int(s)` | `int_to_str(n)`, `s.parse_int()` (0 if `s` is not a number) |
| `f"{name} is {age}"`, `f"{x:.2f}"` | `f"{name} is {age}"`, `f"{x:.2}"` (also `{n:5}`, `{n:#x}`) |
| `print(a, b)` | `println(a + " " + b)`, or `println(f"{a} {b}")` |
| `class P:` + `def m(self)` | `struct P { … }` + `impl P { pub fn m(self: P) … }` |
| `raise ValueError(…)` | `return Result::Err(…)`, or `panic(…)` for a bug |
| `try: … except:` | `match r { Result::Ok(v) => { } Result::Err(e) => { } }` |
| `with open(p) as f:` | `read_file(p)` returns the whole text; `defer { }` for cleanup |
| `import json` | `use json;` |
| `if __name__ == "__main__":` | `fn main() -> i64 { … return 0; }` — the result is the exit status |
| `sys.argv[1]` | `arg_at(1)` (an `Option<str>`) |
| `os.environ["HOME"]` | `env_var("HOME")` (an `Option<str>`) |
| `python app.py` | `fid run app.fd` (interpreter) or `fid emit app.fd` (native executable) |

```fides
// tour.fd
use string;

struct Point { x: i64, y: i64 }

impl Point {
    pub fn norm1(self: Point) -> i64 { return abs(self.x) + abs(self.y); }
}

fn div_mod(a: i64, b: i64) -> (i64, i64) {
    return (a / b, a % b);
}

fn greet(name: str, greeting: str = "hello") -> str {
    return greeting + ", " + name;
}

fn main() -> i64 {
    var nums: Vec<i64> = Vec::new();
    for i in 1..=6 { nums.push(i); }
    val squares = nums.map(fn(x: i64) => x * x);
    val evens = nums.filter(fn(x: i64) => x % 2 == 0);
    println(f"squares {squares}");
    println(f"evens {evens}");
    println(f"has 4? {nums.contains(4)} len {nums.len()}");

    var ages: HashMap<str, i64> = HashMap::new();
    ages.insert("ada", 36);
    ages.insert("alan", 41);
    println(f"ada {ages.get("ada")} bob {ages.get_or("bob", -1)} has bob? {ages.contains("bob")}");

    val (q, r) = div_mod(-7, 2);
    println(f"-7 / 2 = {q}, -7 % 2 = {r}");
    println(greet("ada"));
    println(greet("alan", greeting: "hi"));
    val p = Point { x: 3, y: -4 };
    println(f"norm1 {p.norm1()}");
    println(float_to_str(10.0 / 4.0));
    val words: Vec<str> = str_split("a,b,c", ",");
    println(str_join(words, " | "));
    println(str_to_upper("shout") + " " + str_slice("python", 1, 4));
    return 0;
}
```

```
$ fid run tour.fd
squares [1, 4, 9, 16, 25, 36]
evens [2, 4, 6]
has 4? true len 6
ada 36 bob -1 has bob? false
-7 / 2 = -3, -7 % 2 = -1
hello, ada
hi, alan
norm1 7
2.5
a | b | c
SHOUT yth
```

Look at the `-7 / 2` line: Python says `-4` and `1`. Integer division in
Fid truncates toward zero, like C, and `%` takes the sign of the left
operand.

### Types, for someone used to Python

**Every value has one type, known before the program runs.** You write
types on function parameters and results; inside a function the compiler
infers most of them (`var i = 0;` is an `i64`). A wrong type is a compile
error, not a `TypeError` an hour into a run.

**Integers have a size.** `i64` is the default (also `i8` … `i128`,
`u8` … `u128`). There is no big integer: going past `i64`'s range
*panics* (`Panic: Integer overflow on addition: …`), it doesn't silently
grow or wrap. Functions meant to wrap — hashes, checksums — are marked
`@wrapping`. Floats are `f64` (or `f32`); an integer goes into a float
freely, a float into an integer only with `as`: `x as i64`.

**There is no `None` that can be anything.** A function that might have
no answer says so in its type, `Option<str>`, and the caller has to deal
with both cases before it can use the value:

```fides
fn find_user(id: i64) -> Option<str> {
    if id == 1 { return Option::Some("ada"); }
    return Option::None;
}

fn main() -> i64 {
    val name: str = find_user(7) ?? "nobody";       // `or` with a default
    println(name);
    match find_user(1) {
        Option::Some(n) => { println("found " + n); }
        Option::None => { println("no such user"); }
    }
    return 0;
}
```

**Collections hold one type.** `Vec<str>` is a list of strings,
`HashMap<str, i64>` a dict from strings to integers. A list that mixes
kinds in Python becomes an `enum` in Fid, one variant per kind:

```fides
enum Shape {
    Circle(r: i64),
    Rect(w: i64, h: i64),
}

fn area(s: Shape) -> i64 {
    match s {
        Shape::Circle(r) => { return 3 * r * r; }
        Shape::Rect(w, h) => { return w * h; }
    }
}
```

and a `match` that forgets a variant doesn't compile.

**Strings are bytes.** The string functions exist as methods
(`s.len()`, `s.trim()`, `s.split(",")`) and as free functions (`str_len`,
`str_find`, `str_replace`, `str_to_lower`, …, in core and `use string;`).
Strings are immutable, as in Python, and indexed by **byte**:
`str_byte_at(s, i)` is a number, and `'a'` is the number 97.

**Classes are structs plus functions.** `struct` holds the data, `impl`
holds the methods, and `self` is written with its type. There is no
inheritance and no `__init__`: a constructor is an ordinary function
returning the struct. Duck typing becomes an explicit interface, a
`cap`:

```fides
cap Speaker { fn speak(self) -> str; }

struct Dog { name: str }

impl Speaker for Dog {
    pub fn speak(self: Dog) -> str { return self.name + " says woof"; }
}

fn main() -> i64 {
    val d = Dog { name: "rex" } as dyn Speaker;
    println(d.speak());
    return 0;
}
```

### Ownership, for someone used to Python

There is no garbage collector. Each value has one owner — the variable
that holds it — and is freed when that variable goes out of scope. You
never call `free`, and you rarely think about it. What you *do* notice
is the other side of the same rule:

**Assignment copies.** In Python `b = a` gives a second name for the same
list. In Fid it gives a second list:

```fides
// copy.fd
fn add_item(v: &mut Vec<i64>) -> void {
    v.push(99);
}

fn main() -> i64 {
    var a: Vec<i64> = Vec::new();
    a.push(1);
    var b = a;          // a copy, not a second name for the same list
    b.push(2);
    println(f"a {a}  b {b}");
    add_item(&mut a);
    println(f"a {a}");
    return 0;
}
```

```
$ fid run copy.fd
a [1]  b [1, 2]
a [1, 99]
```

(The copy is cheap: the data is shared until one side writes.)

**A function changes your list only if you let it.** Python functions can
mutate any list they are given. A Fid function that takes `v: Vec<i64>`
gets a value it may not change at all —

```
error: Type error (line 2): 'v' is a by-value parameter of 'add_item' and cannot be changed: the caller would not see the change.
    Fix: take `v: &mut Vec<i64>` and pass `&mut ...`, or change a copy: `var v = v;`.
```

— so a function that is meant to change it says `&mut Vec<i64>`, and the
caller writes `&mut a`. Read-only access is `&Vec<i64>` and `&a`.

**References can't be kept.** A `&` or `&mut` lives for one call or one
local variable. You can't put one in a list or return one to a caller
that outlives what it points to (a struct holds one only with a lifetime
parameter). Where Python code keeps a
reference to an object inside another object, Fid code keeps the object
itself, or an index or key to look it up. Chapter 4 of the book
(`docs/book/04-ownership.md`) is the full story.

### A real port

A Python script that prints the three most frequent words on standard
input:

```python
# topwords.py
import re
import sys

def words(line):
    return re.findall(r"[a-z0-9']+", line.lower())

counts = {}
for line in sys.stdin:
    for w in words(line):
        counts[w] = counts.get(w, 0) + 1

ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
for word, count in ranked[:3]:
    print(f"{count:4} {word}")
```

And in Fid:

```fides
// topwords.fd: the most frequent words on standard input
use string;

struct WordCount {
    word: str,
    count: i64,
}

fn is_word_byte(b: i64) -> bool {
    return (b >= 'a' && b <= 'z') || (b >= '0' && b <= '9') || b == '\'';
}

// The lowercased words of a line, punctuation dropped.
fn words(line: str) -> Vec<str> {
    val lower: str = str_to_lower(line);
    var out: Vec<str> = Vec::new();
    var start: i64 = -1;
    for i in 0..str_len(lower) + 1 {
        var inside: bool = false;
        if i < str_len(lower) {
            inside = is_word_byte(str_byte_at(lower, i));
        }
        if inside && start < 0 {
            start = i;
        } else if !inside && start >= 0 {
            out.push(str_slice(lower, start, i));
            start = -1;
        }
    }
    return out;
}

// True when a ranks above b: more uses first, then alphabetical.
fn ranks_above(a: WordCount, b: WordCount) -> bool {
    if a.count != b.count { return a.count > b.count; }
    return str_compare(a.word, b.word) < 0;
}

fn ranked(counts: &HashMap<str, i64>) -> Vec<WordCount> {
    var out: Vec<WordCount> = Vec::new();
    for w in counts.keys() {
        val item = WordCount { word: w, count: counts.get(w) };
        out.push(item);
        // insertion sort: slide the new item left past everything it outranks
        var j: i64 = out.len() - 1;
        while j > 0 && ranks_above(item, out.get(j - 1)) {
            out.set(j, out.get(j - 1));
            j = j - 1;
        }
        out.set(j, item);
    }
    return out;
}

fn main() -> i64 {
    var counts: HashMap<str, i64> = HashMap::new();
    loop {
        match read_line() {
            Option::Some(line) => {
                for w in words(line) {
                    counts.insert(w, counts.get_or(w, 0) + 1);
                }
            }
            Option::None => { break; }
        }
    }
    var top: Vec<WordCount> = ranked(&counts);
    top.truncate(3);
    for wc in top {
        println(str_pad_left(int_to_str(wc.count), 4, ' ') + " " + wc.word);
    }
    return 0;
}
```

```
$ printf 'The cat sat.\nThe dog sat, and the cat ran!\n' > story.txt
$ CC="zig cc" fid ccompile topwords.fd -o topwords.exe
$ ./topwords.exe < story.txt
   3 the
   2 cat
   2 sat
```

What changed, and why:

- **`re.findall` became a loop.** There is a `regex` module in the
  standard library, but a byte loop is short and has no surprises. Note
  `'a'` is a number: character literals are integers.
- **`sorted(…, key=…)` became an insertion sort.** `v.sort()` sorts
  numbers and strings (strings by bytes); it does not sort structs, and
  there is no `key=`.
  The comparison is a plain function, `ranks_above`, which is also where
  the tie-break lives.
- **The `(word, count)` tuples became a struct.** Tuples exist
  (`(a, b)`, `val (a, b) = t`), but a named struct is clearer once a value
  travels through several functions.
- **`ranked[:3]` became `truncate(3)`.** There are no slices.
- **`ranked` borrows the map** (`&HashMap<str, i64>`) rather than copying
  it; `main` still owns it.
- **`f"{count:4}"` works.** f-strings take format specs
  (`[fill][<|>|^][#][0][+][width][.precision][x|X|b|o]`); `str_pad_left`
  does the same by hand.
- **Nothing is freed by hand**, and `fid run topwords.fd --leaks` (which
  builds through C) reports `every block was freed`.

`fid run` reads standard input too, and so does a built program:
`read_line()` gives `None` at the end of the input.

### What doesn't carry over

- **No REPL workflow.** You edit a file and run `fid run file.fd`. Under
  `fid run` the interpreter can't call C functions (a few libc calls
  aside), and it is much slower than a built program; for anything
  timed or interactive, `fid emit` or `fid ccompile` and run the
  executable. When `fid run` and a build disagree, that is a compiler bug
  worth reporting.
- **No exceptions.** Failures you expect are values (`Option`, `Result`)
  that the caller handles; bugs are panics, which end the program and
  cannot be caught. There is no `try`/`except` around a panic.
- **No big integers, and different division.** Overflow panics;
  `-7 / 2` is `-3`.
- **No `sorted(key=…)`.** Sort records with your own comparison (as in
  the port); `v.sort()` orders numbers and strings only. Don't rely
  on the order of `m.keys()`.
- **Missing dict keys are not errors.** `m.get(k)` on a key that isn't
  there gives a zero value — `0` for numbers, an empty string for `str`
  values in a build — not a `KeyError`. Use `m.contains(k)` or
  `m.get_or(k, default)` when it matters.
- **No `zip`, comprehensions or generators.** `for i, x in v` gives
  the index, and `map`/`filter` cover most comprehensions.
- **No `*args`/`**kwargs`, no decorators, no metaclasses, no
  monkey-patching.** Default and named arguments do exist. The `@` things
  you will see (`@crashfree`, `@wrapping`) are compiler-checked
  annotations, not decorators.
- **`print` takes one value.** `println(x)` prints one string; build it
  with `+` or an f-string.
- **`str_parse_int` is not `int()`.** It returns 0 for text that isn't a
  number instead of raising. Validate first if 0 is a valid input.
- **No pip.** `fid ark` manages dependencies (`ark.toml`), but it is
  young and has few published pacts (the index is
  github.com/pledgeandgrow/pacts); most of what you'd install is in
  `stdlib/` (JSON, TOML, CSV, HTTP, regex, dates, SQLite through C).

### What you get that Python doesn't

- **One file to ship.** `fid emit app.fd --target x86_64-linux -o app`
  writes a static Linux executable from any host — no Python, virtualenv
  or system libraries needed on the server (book chapter 10).
- **Errors before running.** Types, missing `match` cases, `None`
  handling, mutation of something you didn't mean to change, and data
  races on globals are compile errors.
- **Speed.** Built programs run as native code.
- **Real threads.** `spawn f(x)` and `parallel { | a = f() | b = g() }`
  run on several cores at once — no GIL — with the compiler checking what
  may cross between threads (book chapter 8).
- **Effects you can declare.** `fn score(x: i64) -> i64 !{}` promises no
  I/O, and the compiler holds the body (and everything it calls) to it
  (book chapter 5).

### Call Fides from Python: an abi3 extension

For a hot scalar function, `tools/fides_pyext.py` turns exported Fides
functions into a CPython stable-ABI extension. It needs the selected Python's
development headers, a C compiler, and (on Windows) CPython's `python3.lib`
stable-ABI import library.

```fides
// mathdemo.fd
@export
fn add(a: i64, b: i64) -> i64 {
    return a + b;
}

@export
fn greet(name: str) -> str {
    return "hello, " + name;
}
```

With a compiler built from the current source, build a wheel without `-o` so
the tool chooses the canonical name:

```bash
fid build mathdemo.fd --pyext --name mathdemo --wheel
# For an installed fid that predates the --pyext CLI route, call the same
# builder directly:
python tools/fides_pyext.py mathdemo.fd --fid release/fid.exe \
    --name mathdemo --wheel
```

The Windows x64 output is
`dist/mathdemo-0.0.0-cp38-abi3-win_amd64.whl`; other hosts get their own
platform tag. Install the filename printed by the builder:

```bash
python -m pip install dist/mathdemo-0.0.0-cp38-abi3-win_amd64.whl
python -c 'import mathdemo; print(mathdemo.add(20, 22)); print(mathdemo.greet("Python"))'
```

If `-o` is supplied with `--wheel`, it must be the exact canonical
`<distribution>-0.0.0-cp38-abi3-<platform>.whl` filename; pip rejects arbitrary
names such as `demo.whl`. Wheels include RECORD hashes and use CPython's
limited API 3.8 (`cp38-abi3`), not a version-specific CPython ABI.

Supported signatures are `i64`, `u64`, `i32`, `u32`, `f64`, `f32`, `bool`,
`str`, and `void` results. The bridge releases the GIL around the Fides call.
A failed `fides_call`, including a Fides panic, raises Python `RuntimeError`;
returned Fides strings are copied to Python strings and released with
`fides_str_free`. Arrays are deliberately rejected with “arrays require the
buffer/DLPack bridge”: no silent copy is made. NumPy buffer/DLPack ownership
and zero-copy arrays are [AI52](../roadmap/aiml-roadmap.md), not part of this
scalar extension route.

The dependency-free regression suite is
`python -m unittest tests/tooling/test_fides_pyext.py -v`.
`tests/tooling/pyext-wheel-check.py` performs a real offline
`pip install --target`, imports the wheel, and checks integers, floats, bools,
strings, and panic translation. On Dec 25 those checks passed on Windows x64.
Linux x64/ARM64 and macOS x64/ARM64 wheels and CI builds remain unverified, as
does the source-only `fid build --pyext` dispatcher in the installed release.

### Train in PyTorch, run and serve in Fides

There are two implemented routes, for different model kinds:

- **An ONNX graph** can be parsed by `onnx.fd` and executed by `onnx_run.fd`
  in a Fides program. `python/fides-export` can additionally generate Fides
  source and safetensors for a supported exported graph.
- **A supported safetensors or GGUF LLM** can be loaded by `llm.fd` and put
  behind the OpenAI-compatible HTTP server. That server does not execute an
  arbitrary ONNX graph.

**1. Export a small graph in Python.** Keep training in PyTorch, evaluate the
model, and export an input shape your Fides caller will supply:

```python
import torch

model.eval()
dummy_input = torch.randn(1, 3)
torch.onnx.export(model, dummy_input, "model.onnx", opset_version=17,
                  input_names=["input"], output_names=["logits"])
```

The executor supports the operation set recorded in AI29, not every ONNX
operator or opset. Its oracle comparison is
`tests/ml/test_onnx_run.fd`; unsupported operations return an error naming
the node.

**2. Execute the graph in Fides.** `RTen` is a row-major shape plus f64 data.
This complete caller supplies one input and finds the named output in the
result environment:

```fides
use onnx;
use onnx_run;

fn main() -> i64 {
    var shape: Vec<i64> = Vec::new();
    shape.push(1); shape.push(3);
    var data: Vec<f64> = Vec::new();
    data.push(0.1); data.push(0.2); data.push(0.3);
    var names: Vec<str> = Vec::new();
    names.push("input");
    var inputs: Vec<RTen> = Vec::new();
    inputs.push(RTen { shape: shape, data: data });

    val model: OnnxModel = onnx_load("model.onnx");
    if !model.ok { println("could not parse model.onnx"); return 1; }
    val result: RunResult = onnx_run(&model, &names, &inputs);
    if !result.ok { println(result.err); return 1; }
    var i: i64 = 0;
    while i < result.env_names.len() {
        if result.env_names.get(i) == "logits" {
            val output: RTen = result.env_vals.get(i);
            println(f"logits {output.data}");
        }
        i = i + 1;
    }
    return 0;
}
```

For generated Fides source instead of the graph interpreter, the in-tree
package exposes `fides.export(model, (dummy_input,), "model/")`; it writes
`model.fd`, `model.safetensors`, the intermediate ONNX and `config.json`.
`python/fides-export/tests/integration_mlp.py` is the complete runnable
example. That integration matched one MLP on 20 inputs with maximum error
4.12e-8; CNN, ResNet-18, transformer and GPT-2-block acceptance is not
complete, and the package is not yet published as `fides-export` on PyPI.

Training itself also runs in Fides: `use train; use idx;` (the MNIST IDX
reader) trains an MLP or a small CNN on MNIST and logs the metrics as
JSONL lines — see `tests/ml/test_train.fd` for the loops, and the measured
bars on MNIST are in [docs/perf/ml-training-mnist.md](../perf/ml-training-mnist.md).
This is CPU training with the limits recorded in the roadmap, not a claim of
PyTorch-scale device or distributed coverage.

**3. Serve a supported LLM** — save or convert its weights to a model
directory `llm_load` accepts (safetensors or GGUF, with tokenizer data).
`stdlib/openai_server.fd` is an OpenAI-compatible server
(`POST /v1/chat/completions`, `/v1/completions`, `/v1/embeddings`,
`/v1/models`, `/metrics`, streaming via SSE, with limits, timeouts and a
draining shutdown). Load the model once, then serve:

```fides
use openai_server;
use tcp_local;

fn main() -> i64 {
    oai_engine_load("path/to/model-dir");      // safetensors or GGUF
    var cfg: OaiConfig = oai_config_default();
    cfg.api_key = "sk-local";                  // "" asks for no key
    val fd: i64 = tcp_listen_local(0);         // 127.0.0.1, free port
    println("listening on 127.0.0.1:" + int_to_str(tcp_local_port(fd)));
    val n: i64 = oai_serve(fd, cfg);           // until /admin/shutdown or SIGTERM
    println("stopped after " + int_to_str(n) + " requests");
    return 0;
}
```

(`tests/tooling/openai_serve.fd` is this as a command-line program with
`--port`, `--api-key`, `--model` and the other `OaiConfig` knobs.)

**4. Call it with the Python you already have** — any OpenAI client works,
pointed at the local server:

```python
from openai import OpenAI
client = OpenAI(base_url="http://127.0.0.1:8000/v1", api_key="sk-local")
print(client.chat.completions.create(
    model="path/to/model-dir",
    messages=[{"role": "user", "content": "hello"}]).choices[0].message.content)
```

or with curl: `curl 127.0.0.1:8000/v1/chat/completions -d '{"model":
"...", "messages": [{"role": "user", "content": "hello"}]}'`. Because the
API is OpenAI's, switching the Python code from the hosted API to your
local Fid server is the `base_url` line only.

Next: the book's chapters 2–4 (`docs/book/`) for the language itself,
then chapter 6 for the error model, which is the biggest change in habit.

## Coming from Rust

Fides will feel familiar: ownership, borrows, `struct`/`impl`, traits,
generics by monomorphization, no null, `Option`/`Result`, panics for
unrecoverable errors. The differences are mostly simplifications —
and a few genuinely different ideas (effects, `cap`, annotations).

### Syntax map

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

### Ownership — what carried over

- `&`/`&mut` borrows and the borrow checker (`--borrowck=on|warn|off`,
  default on). `&mut` is exclusive; immutable borrows coexist. Violations
  are compile errors, same as Rust.
- Ordinary assignment does **not** move a value: it creates an independent
  value, with copy-on-write for shared heap buffers. `@linear` structs are
  the exception and must be consumed exactly once.

### What does NOT carry over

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

### A Rust program and its Fides port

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

### Concurrency

| Rust | Fides |
|---|---|
| `thread::spawn(f)` | `task_go("f", arg)` (green threads) or `spawn` |
| `join_handle.join()` | `task_done(t)` / `task_result(t)` / `task_run()` |
| `rayon::join(a,b)` | `parallel { a | b }` |
| `mpsc::channel` | `use channel;` |
| `Mutex<T>` | `Mutex<T>` from `use sync;` (`mutex_new(v)`, `.get()`, `.set(v)`, `.update(f)`) |

Spawned-task arguments must be `@send`-safe — same idea as `Send`.

### Mindset differences

- Fides trades Rust's expressiveness at the edges (stored references,
  macros, trait objects in generics) for a smaller, self-hosted compiler
  you can read end to end. If you find yourself fighting the escape
  check, the intended answer is usually an index or an owned `Vec`.
- The compiler is younger: when you hit a rough edge, check
  `docs/reference/known-bugs.md`.

## Coming from Zig

Zig and Fides share a goal — honest systems code with explicit control —
and arrive from different directions: Zig exposes allocator and memory-layout
control directly and makes many runtime checks build-mode dependent; Fides
keeps ownership/borrow checking and lets you annotate stricter contracts.

### Syntax map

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

### The big inversion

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

### Where Fides is lower-level than Zig, and where it isn't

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

### Generics

Both monomorphize. `fn id<T>(x: T) -> T` exists; bounds come from `cap`
requirements rather than trait bounds syntax-heavy generics. The
monomorphizer (`compiler/mono.fd`) stamps per-type copies, same as Zig.

### Porting checklist

- `error{}` unions → `Result` or `panic` (decide: is it recoverable?).
- `defer` → `defer { ... }` (it runs at function exit, so a loop body's
  cleanup becomes an explicit call), or `@zeroize`.
- allocator arguments → delete; use owned `Vec`/stdlib containers.
- `comptime` type-building → generics + `cap`, or Fides reflection and
  `comptime gen`; not every Zig type-level construct has a direct equivalent.
- `@setRuntimeSafety(false)` regions → `@crashfree`/`@wrapping`
  annotations + `fid run --checked-alloc` during debug.


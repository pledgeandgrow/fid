# Fides Language Guide

A tour of the language for programmers who know Rust, C or Python. It shows
how things are written and why; the exact rules (every accepted form, every
error, the tests that pin them) are in the specification,
[reference.md](reference.md), which is right wherever the two differ. The
language is what the self-hosted compiler `fid` accepts; the whole syntax on
one page is [syntax.md](syntax.md).

To install `fid` and run a first program, see [quickstart.md](quickstart.md).
What works on which backend and the current release are in
[status.md](status.md) and [platforms.md](platforms.md).

## Contents

1. [How a program is compiled](#1-how-a-program-is-compiled)
2. [A first look](#2-a-first-look)
3. [Basics](#3-basics)
4. [Functions and closures](#4-functions-and-closures)
5. [Control flow](#5-control-flow)
6. [Structs, enums and patterns](#6-structs-enums-and-patterns)
7. [Traits and generics](#7-traits-and-generics)
8. [Errors: Option and Result](#8-errors-option-and-result)
9. [Memory and ownership](#9-memory-and-ownership)
10. [Effects, capabilities and sandbox](#10-effects-capabilities-and-sandbox)
11. [Safety annotations and secrets](#11-safety-annotations-and-secrets)
12. [Concurrency](#12-concurrency)
13. [Compile-time code](#13-compile-time-code)
14. [Modules and imports](#14-modules-and-imports)
15. [The prelude and the standard library](#15-the-prelude-and-the-standard-library)
16. [Low-level code](#16-low-level-code)
17. [Pitfalls](#17-pitfalls)
18. [Where `fid` and `fidesc` differ](#where-fid-and-fidesc-differ)

---

## 1. How a program is compiled

`fid` lexes and parses the program, merges `stdlib/core.fd` and the modules
it imports, type-checks it (types, effects, capabilities, safety
annotations, borrows, reference escapes, secrets), monomorphizes generics
and lowers it to an SSA IR. From the IR it either interprets the program
(`fid run`), writes C and hands it to a C compiler (`fid ccompile`), or
writes a native executable itself, with no assembler or linker (`fid emit`:
Windows x64, Linux x86-64/AArch64/RISC-V, and more). The stages, modules
and backends are described in [architecture.md](architecture.md).

## 2. A first look

```fides
use file;

struct Config {
    name: str,
    lines: i64,
}

impl Config {
    fn new(name: str) -> Config {
        return Config { name: name, lines: 0 };
    }
}

enum LoadError {
    FileNotFound,
    ParseError(str),
}

fn load_config(path: str) -> Result<Config, LoadError> {
    val content = file_read(path);          // "" when the file cannot be read
    if str_len(content) == 0 {
        return Result::Err(LoadError::FileNotFound);
    }
    var config = Config::new("app");
    for line in str_lines(content) {
        if str_contains(line, "=") {
            config.lines += 1;
        }
    }
    return Result::Ok(config);
}

// `fid test file.fd` runs the functions whose names start with test_
fn test_config() {
    val config = Config::new("test");
    assert_eq(config.lines, 0);
}

fn main() -> i64 {
    match load_config("ark.toml") {
        Result::Ok(c) => { println(f"Loaded: {c.name}, {c.lines} settings"); }
        Result::Err(e) => { println("no config"); }
    }
    return 0;
}
```

Fides looks like Rust with a few changes: `val`/`var` instead of
`let`/`let mut`, `cap` instead of `trait`, `fn(x) => x * 2` closures,
f-strings instead of `format!`, prefix `await`, and `comptime` code instead
of macros. It adds effects, capabilities, safety annotations and secrecy
checks. Lifetimes are usually inferred; stored references and returned
borrows use explicit lifetime parameters where the restricted reference rules
require them.

---

## 3. Basics

### Lexical structure

```fides
// line comment          /* block comment */
/// doc comment          //! module doc comment

42  1_000_000  0xFF  0b1010  0o17      // integers (no suffixes: write `42 as u8`)
3.14  1.5e-3  1e5                      // floats
'a'                                    // a char (a Unicode scalar value)
"text\n"  r"C:\dir"  r#"raw "quotes""#  // strings and raw strings
f"{name} has {n} items"                // f-string
f"{x:.2} {n:5} {m:#x}"                 // with format specifiers
```

Semicolons are optional. Names are `snake_case` for functions and variables,
`PascalCase` for types and traits, `SCREAMING_SNAKE_CASE` for constants.
Keywords, literals and operators in full: [reference §1](reference.md#1-lexical-structure).

### Variables and constants

```fides
val x = 5;                 // cannot be assigned again
var counter = 0;           // can
counter += 1;
val y: i64 = 42;           // with a type
var later: str;            // declared now, assigned before it is read
val (a, b) = pair;         // tuple destructuring
val x = "now a string";    // shadowing, also with another type

const MAX_PLAYERS: i32 = 64;
var COUNTER: i64 = 0;      // a global (top level)
```

`val` does not freeze the value: methods that change a `Vec` may still be
called on a `val`, and its fields assigned ([reference §5.1](reference.md#51-declarations)).

### Types

| Kind | Types |
|---|---|
| Integers | `i8` `i16` `i32` `i64`, `u8` `u16` `u32` `u64`, `usize` `isize` |
| Floats, other scalars | `f32` `f64`, `bool`, `char` |
| Text | `str` (owned), `&str` (borrowed) |
| Nothing, never | `void`, `!` |
| Compound | `[T; N]`, `(A, B)`, `fn(A) -> R`, `&T`, `&mut T`, `*mut T` |
| Library | `Vec<T>`, `HashMap<K, V>`, `Option<T>`, `Result<T, E>`, `Box<T>`, `Rc<T>`, `Arc<T>`, `Future<T>` |

An unannotated integer literal makes an `i64`, a float literal an `f64`. A
value given to a narrower integer type must fit; converting is explicit:

```fides
var a: u8 = 300;           // error: the literal does not fit in u8
var big: i64 = 5000000000;
var b: i32 = big;          // error: an i64 may not fit in i32
var c: i32 = big as i32;   // explicit
```

Integer `+ - *` panic on overflow at the declared width (they wrap in a
`@wrapping` function), and division by zero panics, on every backend. Type
rules, narrowing and casts: [reference §3](reference.md#3-types),
[§4.6](reference.md#4-expressions-and-operators).

---

## 4. Functions and closures

```fides
fn add(x: i64, y: i64) -> i64 {
    return x + y;
}

fn max(a: i64, b: i64) -> i64 {
    if a > b { a } else { b }        // a trailing expression is the value
}

fn greet(name: &str) {               // no return type: void
    println(f"Hello, {name}!");
}

fn scale(v: i64, by: i64 = 10) -> i64 { return v * by; }
val s = scale(by: 2, v: 1);          // default and named arguments

fn fail(msg: str) -> ! { panic(msg); }   // never returns
```

Closures are `fn` expressions; the short form takes one expression after
`=>`. A closure copies the variables it names when it is created:

```fides
val double = fn(x: i64) -> i64 { return x * 2; };
val square = fn(x: i64) => x * x;

fn make_adder(n: i64) -> fn(i64) -> i64 {
    return fn(x: i64) => x + n;
}

type BinOp = fn(i64, i64) -> i64;
```

`x |> f(a)` is `f(x, a)`. Variadic parameters, `given`/`ensure` contracts
and case functions: [reference §2.1](reference.md#21-functions),
[§4.10](reference.md#410-closures).

---

## 5. Control flow

```fides
val sign = if x > 0 { 1 } else if x < 0 { -1 } else { 0 };

for x in nums { println(x); }
for i, x in nums { println(f"{i}: {x}"); }   // with the iteration count
for i in 0..10 { }                           // 0..=10 includes 10
while i < 10 { i += 1; }

'outer: for row in grid {
    for cell in row {
        if cell == 0 { continue 'outer; }
        if cell < 0 { break 'outer; }
    }
}

val found: i64 = loop {                      // a loop with a value
    if done() { break 42; }
};
```

`defer { … }` runs a block when the function returns, last registered
first, and only if the `defer` statement ran; `errdefer { … }` runs only
when the function leaves with an `Err` or `None`:

```fides
fn work() -> i64 {
    println("start");
    defer { println("cleanup"); }
    return 1;                       // prints "cleanup", then returns
}
```

`for` over a `str` is an error: iterate `str_bytes(s)`. Changing a `Vec`
while a `for` loop walks it is an error. Details:
[reference §5.4–§5.5](reference.md#54-control-flow).

---

## 6. Structs, enums and patterns

```fides
struct Point { x: f64, y: f64 }
struct Server { host: str, port: i64 = 8080 }     // a field with a default
struct Color(u8, u8, u8);                          // tuple struct: c.0, c.1
struct Marker;                                     // unit struct

pub struct Config {
    pub name: str,
    internal_hash: u64,            // private to its module
}

val p = Point { x: 3.0, y: 4.0 };
val p2 = Point { x: 5.0, ..p };    // the other fields from p
val s = Server { host: "a", .. };  // the other fields take their defaults
```

Methods live in `impl` blocks. A method takes `self`, `&self` or
`&mut self` (also written `self: &Point`); a function without `self` is
called as `Point::new(...)`:

```fides
impl Point {
    fn new(x: f64, y: f64) -> Point { return Point { x: x, y: y }; }

    fn distance(&self, other: &Point) -> f64 {
        val dx = self.x - other.x;
        val dy = self.y - other.y;
        return math_sqrt(dx * dx + dy * dy);
    }

    fn translate(&mut self, dx: f64, dy: f64) {
        self.x += dx;
        self.y += dy;
    }
}
```

Enums are algebraic; variants are written with the enum's name:

```fides
enum Shape {
    Circle(f64),
    Rect(w: f64, h: f64),          // named payload
    Tri { a: f64, b: f64, c: f64 }, // struct-like variant
    Empty,
}

enum Level { Low = 1, High = 10 }  // explicit discriminants

val s = Shape::Circle(2.0);
```

`match` takes literals, ranges, variants, tuples, struct patterns, `|`
alternatives, nested patterns and guards. A statement `match` has block
arms; a `match` used as a value may have expression arms:

```fides
val desc = match shape {
    Shape::Circle(r) => f"circle {r}",
    Shape::Rect(w, h) if w == h => "square",
    Shape::Rect(w, h) => f"rect {w}x{h}",
    Shape::Tri { a, .. } => f"triangle, side {a}",
    Shape::Empty => "empty",
};

match code {
    0..=9 => { println("digit"); }
    10 | 20 => { println("round"); }
    _ => { println("other"); }
}
```

A `match` on an enum or a `bool` must cover every case (or have `_`); one on
integers or strings is not checked and, used as a value, panics when no arm
matches. `e is Some` tests a variant. Rules:
[reference §2.2–§2.3](reference.md#22-structs), [§6](reference.md#6-patterns-and-match).

---

## 7. Traits and generics

Traits are called caps:

```fides
cap Show {
    fn show(self) -> str;
    fn show_twice(self) -> str {           // a default body
        return self.show() + self.show();
    }
}

impl Show for Point {
    fn show(self) -> str { return f"({self.x}, {self.y})"; }
}

cap Iterator {
    type Item;                             // associated type
    fn next(&mut self) -> Option<Self::Item>;
}

cap Ord: Eq + PartialOrd {                 // supertraits
    fn cmp(&self, other: &Self) -> i64;
}
```

An impl must provide every method without a default, with the trait's
signature. `v as dyn Show` makes a trait object, dispatched at run time.

Generic functions, structs, enums and impls are monomorphized: each set of
type arguments gets its own copy. Type arguments are inferred from the
arguments (or the expected result type), or given with a turbofish; every
bound is checked at the call:

```fides
fn identity<T>(x: T) -> T { return x; }

fn twice<T: Show + Clone>(a: T) -> str { return a.show() + a.show(); }
fn twice2<T>(a: T) -> str where T: Show { return a.show(); }

struct Slot<T> { value: T }
impl<T> Slot<T> {
    fn get(self) -> T { return self.value; }
}
impl<T> Show for Slot<T> { fn show(self) -> str { return "slot"; } }

val z = zero::<i64>();
fn sum<N: i64>(a: [i64; N]) -> i64 { /* ... */ }   // const parameter
```

A reference cannot be a type argument. Rules:
[reference §2.5](reference.md#25-traits-cap), [§7](reference.md#7-generics).

---

## 8. Errors: Option and Result

`Option<T>` and `Result<T, E>` are generic enums in core. `?` returns early
with the `None` or `Err`; `??` gives a default; `?.` reaches into an
`Option`:

```fides
fn parse_num(s: str) -> Result<i64, str> {
    if str_len(s) == 0 { return Result::Err("empty"); }
    return Result::Ok(str_parse_int(s));
}

fn sum2(a: str, b: str) -> Result<i64, str> {
    val x = parse_num(a)?;
    val y = parse_num(b)?;
    return Result::Ok(x + y);
}

val port = find_port() ?? 8080;            // Option<i64> or a default
val name = user?.name;                     // Option of the field

val r = try {                              // Result<i64, i64>
    val a = parse_num(s1)?;
    a + 1
};
```

`?` does not convert error types. A panic (index out of bounds, `unwrap` of
`None`, overflow, an explicit `panic`) prints `Panic: <message> at
<file>:<line>` and a stack trace, and ends the whole program: it is never
caught. Code that must go on returns `Result`. Methods of `Option` and
`Result`: [reference §13.2](reference.md#13-the-prelude); panics:
[§8.2](reference.md#82-run-time-checks).

---

## 9. Memory and ownership

There is no garbage collector. Fides keeps memory safe with value semantics,
an ownership rule the compiler applies for you, and second-class
references.

### Values

Numbers, `bool`, structs, enums, tuples and arrays are copied on assignment.
`Vec`, `HashMap` and `str` behave as values too: assigning one gives an
independent value, whose data is shared until one side writes:

```fides
var a: Vec<i64> = Vec::new();
a.push(1);
var b = a;
b.push(2);          // a.len() is still 1
```

Only `@linear` structs move: a linear value must be used exactly once (for
resource handles and money).

### What is freed for you

A variable owns its `str`, `Vec`, `HashMap` or `Box`; it is dropped when the
variable's scope ends or the variable is assigned again, and a statement's
temporaries are dropped at its end. A local of a struct type with a `drop`
method gets that method called at function exit. Memory from `p_malloc`, and
a value turned into a word (`f() as i64`), are yours to free
([reference §8.1–§8.3](reference.md#8-memory-and-ownership)).

`Rc<T>` and `Arc<T>` are reference-counted with explicit `clone`/`drop`.

### References

`&x` and `&mut x` borrow for the duration of a call or a local. Their escape
is checked, so ordinary code usually needs no lifetime annotations:

```fides
fn norm1(p: &Point) -> i64 { return p.x + p.y; }
fn x_of(p: &Point) -> &i64 { return &p.x; }   // from a reference parameter

fn bump(v: &mut Vec<i64>) { v.push(1); }
```

The compiler rejects:

- returning a reference to a local or a by-value parameter;
- storing a reference: in a field, `Vec`, `Box`, global, or through another
  reference (a struct declared `struct View<'a> { r: &'a T }` may hold one,
  and is then held like a reference itself);
- a reference that outlives the block of what it points to;
- `&&T`, a reference as a generic argument, a reference sent to another task;
- `&mut x` while `x` is borrowed, and changing or (under a `&mut`) reading
  `x` while it is borrowed. A borrow ends at its last use; `&s.x` and
  `&s.y` may coexist.

`str` is owned and `&str` borrowed: a borrowed string can be read, compared,
printed and joined, but not returned as `str` or stored; `str_clone(s)`
makes an owned copy. Explicit lifetimes (`fn first<'a>(x: &'a i64, y: &i64)
-> &'a i64`) can tie a result to selected inputs and are required on structs
that hold references. Rules: [reference §8.4](reference.md#84-references),
[borrowchecker.md](borrowchecker.md).

### Regions

```fides
fn count(data: str) -> i64 {
    var n: i64 = 0;
    region r with budget(1024) {
        val parts: Vec<str> = str_split(data, ",");
        n = parts.len();
    }                            // parts is dropped here
    return n;
}
```

A region is a scope: what is declared in it is not visible after it, and a
reference into it cannot leave it. `with budget(N)` checks at compile time
that its declarations and heap allocations fit in `N` bytes
([reference §8.6](reference.md#86-regions)).

### unsafe

Raw pointers (`*mut T`), `p_malloc`/`p_free`, making a pointer from an
integer, `extern "C"` calls, `@unsafe` functions and `asm!` need an
`unsafe { }` block or an `@unsafe` function. The rule holds in every module
except the trusted base (core and the runtimes); `fid lint` wants a
`// SAFETY:` comment on each block ([reference §8.5](reference.md#85-unsafe-and-raw-pointers),
[safety-rules.md](safety-rules.md#who-needs-unsafe)).

```fides
@unsafe
fn first_word(addr: i64) -> i64 {
    var p: *mut i64 = addr as *mut i64;
    return *p;
}
```

Without `unsafe`, a memory bug is rejected at compile time or stops the
program with a panic; what the compiler cannot prove finished stays
allocated (a leak, never a dangling pointer). Inside `unsafe` that is up to
you, though a double free still panics. The guarantees and their limits:
[memory-model.md](memory-model.md), [the safe-fast contract](safety-rules.md#the-safe-fast-contract).

---

## 10. Effects, capabilities and sandbox

### Effects

Every function has an inferred set of effects (`IO`, `Net`, `Spawn`,
`Diverge`, `Alloc`, and a few domain effects), propagated through calls. A
function may declare them after its return type; an inferred effect it does
not declare is an error:

```fides
fn read_config(path: str) -> str !IO {
    return read_file(path);
}

fn pure_add(a: i64, b: i64) -> i64 !{} {
    return a + b;
}
```

A higher-order function takes, at each call, the effects of the function
passed there, so a `!{}` function may call `apply(pure_fn, x)`.

Effect handlers run user operations with a continuation:

```fides
handle {
    do Log.write(10);
    println("after");            // runs after resume
} with {
    Log.write(v) => {
        println(v);
        resume(cont, 0);
    }
}
```

([reference §9.1, §9.4](reference.md#9-effects-capabilities-and-sandbox)).

### Capabilities and sandbox

```fides
use file with { IO, FS };
use http with { Net };
```

Once any import has a `with` clause, the program is in strict mode: a call
that needs a capability (`IO`, `FS`, `Net`, `Spawn`, `Alloc`, `Crypto`) not
granted is a compile error, also when the need is reached through other
functions (the error names the chain). Inside `sandbox { }` every such call,
and anything with an `IO`, `Net` or `Spawn` effect or reaching C code, is an
error whatever was granted:

```fides
use util with { FS };      // strict mode: only FS granted

fn bad() {
    print("hi");           // error: print() requires the IO capability
}
```

All of this is checked at compile time ([reference §9.2–§9.3](reference.md#92-capabilities)).

---

## 11. Safety annotations and secrets

Annotations go before a function, struct, parameter, method of an `impl`
block or `val`/`var`; an unknown or misplaced one is an error. The main
families:

| Annotation | What the compiler checks |
|---|---|
| `@no-alloc`, `@no-recursion`, `@no-unbounded`, `@no-indirect`, `@no-panic`, `@bounded-stack(N)`, `@firmware` | the function (and everything it calls) has no allocation, recursion, `while`, indirect call, possible panic, deep stack or OS call |
| `@crashfree`, `@medical`, `@safety-critical`, `@autosar` | combinations of the above |
| `@deterministic`, `@conserve`, `@realtime`, `@constant_time`, `@gas(N)` | no IO/floats; money conservation; real-time limits; no secret-dependent branches; a static cost bound |
| `@linear`, `@send`, `@sync` | use-once structs; what may go to or be shared between threads |
| `@wrapping`, `@audit`, `@must_use`, `@deprecated`, `@derive(…)`, `@repr(C)`, `@packed`, `@cfg(…)`, `@test` | arithmetic, logging, warnings, generated code, layout, conditional compilation, tests |

The full table is [reference §11](reference.md#11-annotations); each safety
rule with its tests is in [safety-rules.md](safety-rules.md). `fid qualify
<file.fd> [-o out.json]` writes the evidence (hashes, check results,
annotated functions) with a `QUALIFIED` or `NOT_QUALIFIED` verdict. It is the
compiler's own check, not a certificate: Fides is not suitable for medical,
automotive or avionics use.

### Secrets

`@secret` marks a value that must never reach an output, and the compiler
proves that nothing computed from it does, through helpers, containers,
control flow, globals, tasks, function values, returns and `&mut` writes:

```fides
fn sign(@secret key: str, msg: str) -> i64 { ... }

@secret
fn load_key() -> str { ... }

@declassify                        // an audited release point
fn password_matches(@secret stored: str, attempt: str) -> bool {
    return stored == attempt;
}
```

`@sensitive` is the same check for personal data that may be released with
consent (`privacy::release`). `@zeroize` on a local overwrites it, and the
bytes of a `str` or `Vec` it holds, when the function returns. The analysis
is conservative (a variable once assigned a secret stays secret); timing is
`@constant_time`'s job ([reference §11](reference.md#11-annotations)).

---

## 12. Concurrency

```fides
use task;

fn work(n: i64) -> i64 { return n * n; }

val f = spawn work(7);           // an OS thread; f: Future<i64>
val r = await f;

async fn slow(id: i64) -> Future<i64> {   // a green task on its own stack
    task_sleep(10);
    return id * 2;
}
val sum = (await slow(1)) + (await slow(2));
```

- `spawn` arguments must be `@send`; strings and collections are copied (or
  moved) to the new thread, so threads share no buffer. A spawn's handle
  must be awaited or joined, unless it is in a `spawn scope { }` or written
  `spawn detached f(x)`.
- `parallel { | a = f(n); | b = g(n); }` runs its branches on threads and
  joins them.
- `spawn scope { … }` joins what it started at its end; `cancel scope;`
  cancels its pending tasks. Cancelling is a request a task sees at its next
  cancellable wait; tasks are never killed.
- The `channel` module gives channels, and `select` takes the first ready
  one; the `task` module (`task_go`, `task_yield`, `task_sleep`, …) gives
  green tasks directly.
- A thread may not write a global without a lock (or `@thread_local`,
  atomics); `Arc<Mutex<T>>` shares data.

Rules: [reference §10](reference.md#10-concurrency),
[structured-concurrency.md](tasks.md).

---

## 13. Compile-time code

There are no macros: `comptime` runs ordinary Fides code while compiling.

```fides
comptime fn fib(n: i64) -> i64 {
    if n <= 1 { return n; }
    return fib(n - 1) + fib(n - 2);
}

const FIB_10: i64 = comptime fib(10);       // 55
val name = comptime type_name(Point);       // reflection
val fields = comptime field_names(Point);

fn name_of(comptime T: type, v: T) -> str {
    return comptime type_name(T);       // per instantiation: name_of(p) is "P"
}

inline for i in 0..4 { println(i); }        // unrolled while compiling
```

A `comptime` that cannot be evaluated is an error, not deferred to run time.
`comptime gen { … }` generates declarations from a string, `comptime embed`
reads a project file, and `target_os()`/`target_arch()` let code depend on
the build target ([reference §4.11](reference.md#411-compile-time-evaluation)).
`@cfg(linux)`, `@cfg(arch = "aarch64")` or `@cfg(debug)` keeps a function or
struct only for that target or build ([reference §12](reference.md#12-conditional-compilation)).

---

## 14. Modules and imports

```fides
module net::http;               // names this file's module

use collections;                // all public items
use net::http;                  // net/http.fd, net/http/mod.fd, stdlib, project root
use json as j;                  // j::parse(...)
use math { math_sqrt, math_pi }; // only these names
use file with { IO, FS };       // with capabilities
```

Items are private to their module unless `pub`; so are struct fields. When
two imported modules define the same function, name the one you mean
(`file::file_exists(...)`, `fs::file_exists(...)`); a name only one module
defines needs no prefix. `core` is always loaded
([reference §2.9](reference.md#29-modules-and-use)). Packages and
dependencies are managed with `ark` ([ark.md](ark.md)).

---

## 15. The prelude and the standard library

`stdlib/core.fd` is in every program: `print` (any value), `println`,
`assert`, `assert_eq`, `panic`, `max`, `min`, `abs`, `int_to_str`,
`float_to_str`, `Option`, `Result`, `Vec`, `HashMap`, `Box`, `Rc`, `Arc`,
`StringBuilder` and the string functions:

```fides
val s = "  Hello, world  ";
val t = str_trim(s);                 // also s.trim()
val parts = str_split(t, ", ");
val n = str_len(t);                  // bytes
val sub = str_slice(t, 0, 5);
val up = t.to_upper();

var v: Vec<i64> = Vec::new();
v.push(3); v.push(1);
v.sort();
val zeros = Vec::filled(10, 0);

var m: HashMap<str, i64> = HashMap::new();
m.insert("a", 1);
val a = m.get_or("a", 0);
for k in m.keys() { println(k); }    // keys, in ascending order
```

The full prelude is [reference §13](reference.md#13-the-prelude). Every other
module (collections, text formats, networking, TLS, databases, crypto,
industrial protocols, ML, games, ...) is imported with `use`; the module
index is [docs/stdlib/README.md](../stdlib/README.md).

---

## 16. Low-level code

- `extern "C" link "m" { fn cos(x: f64) -> f64; }` declares C functions
  (called inside `unsafe`); `fid parse-header` turns a C header into
  declarations ([reference §2.10](reference.md#210-extern-c)).
- `asm!("out dx, al", in("dx") port, in("al") v)` is inline x86 assembly
  with `in`, `out` and `clobber` operands, inside `unsafe`.
- `@repr(C)` and `@packed` lay out structs for hardware and FFI;
  `@thread_local var x: i64 = 0;` gives each thread its own global.
- `fid emit kernel.fd --bare` builds a bare-metal image without core;
  `--uefi` builds a UEFI application ([uefi.md](uefi.md),
  [platforms.md](platforms.md)). `@interrupt(N)` declares an interrupt
  handler and `@panic_handler` the function a panic calls.
- Cross-compiling (`--target aarch64-linux`, `wasm32-wasi`, ...):
  [cross-compilation.md](cross-compilation.md).

---

## 17. Pitfalls

- **Accumulators need `var`.** `val result = ""; result = result + "x";` is
  an error; declare it `var`.
- **`str + i64` is not concatenation.** Convert first:
  `s + int_to_str(n)`. `str` and integers are separate types.
- **Bytes are integers.** `str_byte_at(s, i)` gives an `i64`; a
  one-character string is `str_slice(s, i, i + 1)`.
- **A by-value `Vec`, `HashMap` or struct parameter cannot be changed**
  (the caller would not see it): take `&mut Vec<T>`, or copy it with
  `var v = v;`.
- **A panic ends its task or thread, not the program** — on `fid run` and
  in native Windows executables (pe_ir). The other compiled backends still
  end the program at a task's panic (reference §8.2). `await` of a panicked
  task panics in the awaiting task; `task_panicked(t)` reads it instead.
  Return `Result` for failures the program must survive.
- **When unsure about an annotation, leave it out:** the compiler says what
  a function violates when you add it.
- **Testing a runtime `str` for null** (`p_file_read`, `p_getenv` return
  0 on failure): write `(s as i64) == 0`, or use the `Option` wrappers
  `read_file`, `env_var`, `arg_at`.

---

## Where `fid` and `fidesc` differ

`fid` defines the language. The frozen Rust compiler `fidesc` (`src/*.rs`)
runs the Rust test harness and supports the experimental cold-bootstrap proof;
normal builds use a pinned self-hosted stage 0. `fidesc` accepts programs `fid`
rejects and lacks most features added since it froze.
`fid` checks more of generics (inference failures, bounds, turbofish
arity), borrows (iterator invalidation, field assignment while borrowed),
safety annotations, borrowed strings and `@scoped` structs, `spawn`
arguments and capabilities. Each safety rule's status is in
[safety-rules.md](safety-rules.md); `fidesc` also differs in the places
[reference.md](reference.md) marks "Not in `fidesc`".

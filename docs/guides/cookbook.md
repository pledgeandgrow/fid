# Fid Cookbook

> Common tasks, short recipes. Everything here is plain `.fd` source —
> run it with `fid run file.fd` or build it with `fid emit file.fd`.
> API details: `docs/reference/reference.md`; a module's own docs: `fid doc stdlib/<module>.fd`.

## Contents

- [Program shape](#program-shape)
- [Command-line arguments](#command-line-arguments)
- [Files](#files)
- [Collections](#collections)
- [Strings](#strings)
- [JSON](#json)
- [Error handling](#error-handling)
- [HTTP server](#http-server)
- [HTTP client](#http-client)
- [Config files (TOML/INI)](#config-files)
- [Concurrency (tasks)](#concurrency)
- [Time and benchmarking](#time-and-benchmarking)
- [Crypto / hashing](#crypto--hashing)
- [Testing](#testing)
- [FFI: C and C++ libraries](#ffi-c-and-c-libraries)

## Program shape

Every program is a file with `fn main() -> i64` (the exit code):

```fides
use core;

fn main() -> i64 {
    println("Hello, Fides!");
    return 0;
}
```

`val` binds an immutable, `var` a mutable local. Imports are `use <module>;`
— stdlib modules by name (`use json;`), project/compiler modules by path
(`use compiler::ir;`).

## Command-line arguments

```fides
use core;
use args;

fn main() -> i64 {
    // Positional access
    var i: i64 = 0;
    while i < args_len() {
        println(args_get(i));
        i = i + 1;
    }

    // Flags and options: --verbose, --output out.txt, --jobs 4
    if args_flag("-v", "--verbose") { println("verbose on"); }
    var out: str = args_option("-o", "--output", "a.out");
    var jobs: i64 = args_int_in(args_all(), "-j", "--jobs", 1);
    var rest: Vec<str> = args_positionals_in(args_all());
    println(out + " jobs=" + int_to_str(jobs) + " files=" + int_to_str(rest.len()));
    return 0;
}
```

## Files

```fides
use core;
use file;

fn main() -> i64 {
    if file_write("out.txt", "line one\n") != 0 { return 1; }
    if !file_exists("out.txt") { return 1; }
    var text: str = file_read("out.txt");
    print(text);

    // Append, remove, size also live in `use file;`
    // file_append("out.txt", "line two\n");
    return 0;
}
```

For env vars: `use env;` (`env_get`, `env_exists`), or core's
`env_var("NAME")`, an `Option<str>` that is `None` when unset. The raw
`p_getenv` returns 0 when unset (test it with `(s as i64) == 0`).

## Collections

`Vec<T>` for sequences, `HashMap<K,V>` for maps (see `stdlib/vec.fd`,
`stdlib/collections.fd` for Deque/LinkedList/Set variants):

```fides
use core;
use vec;
use collections;

fn main() -> i64 {
    var v: Vec<i64> = Vec::new();
    v.push(1); v.push(2); v.push(3);
    var i: i64 = 0;
    while i < v.len() { println(int_to_str(v.get(i))); i = i + 1; }

    val m = HashMap::new();
    m.insert("alice", 30);
    m.insert("bob", 25);
    if m.contains("alice") { println(int_to_str(m.get("alice"))); }
    m.remove("bob");
    return 0;
}
```

## Strings

`use string;` — `str_len`, `str_slice`, `str_split`, `str_find`,
`str_starts_with`, `str_trim`, `str_replace`, `str_parse_int`,
`str_join`. Strings are immutable; build with `+` or `StringBuilder`
for loops:

```fides
var sb: StringBuilder = StringBuilder::new();
var i: i64 = 0;
while i < 10 {
    sb.append_str("x");
    i = i + 1;
}
var s: str = sb.to_str();
```

## JSON

`use json;` — the API takes/returns JSON text:

```fides
use core;
use json;

fn main() -> i64 {
    var doc: str = "{\"name\":\"fid\",\"stars\":[1,2,3]}";
    if !json_is_valid(doc) { return 1; }
    println(json_get(doc, "name"));        // "fid"
    var stars: str = json_get(doc, "stars"); // [1,2,3] as text
    println(json_at(stars, 0));            // 1 — index into an array
    println(json_pretty(doc));
    var built: str = "{" + json_pair("ok", "true") + "}";
    println(json_dump(built));
    return 0;
}
```

## Error handling

Fallible calls return `Option<T>`/`Result<T,E>` (see `stdlib/result.fd`);
integer arithmetic is checked in every build (overflow panics):

```fides
use core;

fn parse_port(s: str) -> Option<i64> {
    if str_len(s) == 0 { return Option::None; }
    var n: i64 = str_parse_int(s);
    if n <= 0 || n > 65535 { return Option::None; }
    return Option::Some(n);
}

// Callers unwrap with match or the ?? coalesce:
//   val port = parse_port(a) ?? 8080;
```

Annotate functions that must not panic with `@crashfree`, that must not
allocate with `@no-alloc`, and wrapping arithmetic with `@wrapping` —
the compiler enforces/uses them (see `docs/reference/safety-rules.md`).

## HTTP server

From `examples/http_server.fd`:

```fides
use http;

fn route(req: HttpRequest) -> str {
    if req.path == "/" && req.method == "GET" {
        return build_response(200, "text/plain", "Hello!\n");
    }
    if req.path == "/echo" && req.method == "POST" {
        return build_response(200, "text/plain", req.body);
    }
    return build_response(404, "text/plain", "Not Found\n");
}

fn main() -> i64 {
    if !http_serve(8080, route) { println("Cannot open port 8080"); return 1; }
    return 0;
}
```

## HTTP client

`use http_client;` (`stdlib/http_client.fd`) — `http_get`, `http_post`,
`http_request` returning status + headers + body. TLS variants live in
`stdlib/https.fd` / `stdlib/tls_windows.fd` / `stdlib/tls_unix.fd`.

## Config files

- TOML: `use toml;` — `toml_parse`, `toml_get`
- INI: `use ini;` — `ini_parse`, `ini_get`
- YAML/JSON/XML/CSV/protobuf also have modules (`yaml.fd`, `xml.fd`,
  `csv.fd`, `protobuf.fd`).

## Concurrency

Tasks are green threads (`use task;`); `spawn`/`parallel {}` also exist —
see `docs/reference/reference.md` for syntax:

```fides
use core;
use task;

fn worker() -> i64 {
    task_sleep(10);
    return 42;
}

fn main() -> i64 {
    var t: i64 = task_go("worker", 0);
    while !task_done(t) { task_yield(); }
    println(int_to_str(task_result(t)));   // 42
    return task_run();
}
```

For parallelism, `parallel { | a | b }` runs branches on worker threads;
`use channel;`/`use sync;` provide channels and locks.

## Time and benchmarking

```fides
use core;

fn main() -> i64 {
    var t0: i64 = p_clock_now_ms();
    // ... work ...
    println("took " + int_to_str(p_clock_now_ms() - t0) + "ms");
    return 0;
}
```

`fid bench <file> [-n count]` and `fid profile <file>` are built in.

## Crypto / hashing

`use crypto;` — SHA-256/HMAC (NIST and RFC 4231 vectors tested);
`use hash;` for non-crypto hashes; `p_os_random_u64()` for OS randomness.

## Testing

A test file holds `fn test_*()` functions that `assert`; `fid test f.fd`
runs each one and prints `ok`/`FAIL` per test. `fn bench_*()` and
`fn fuzz_*(data: Vec<u8>)` live in the same files
([fuzzing.md](fuzzing.md)); to fake files, the clock or the network in a
test, see [testing.md](../reference/testing.md) (Testing without mocks). The
book's [chapter 7](../book/07-toolchain.md#testing) walks through it.

## FFI: C and C++ libraries

### Call a C library

Bind real C functions with `extern "C" link "lib" { ... }`. Types map
`char*`→`str`, `T*`→`*T`, deeper pointers→`*i64`, enums→`i32`, `long`→`i32`
on Windows / `i64` on LP64. Structs by value, `va_list` and `...` are not
expressible and are skipped (each noted in the bindings).

```fides
use core;

extern "C" link "m" {
    fn cos(x: f64) -> f64;
    fn sqrt(x: f64) -> f64;
}

fn main() -> i64 {
    println("cos(0) = " + int_to_str(cos(0.0) as i64));
    return 0;
}
```

Build through C: `fid ccompile program.fd` (needs `zig cc`; link flags come
from `link "m"`). The interpreter (`fid run`) type-checks the bindings but
cannot call C.

### Pass a struct to C

Lay it out exactly like C with `@repr(C)` (or `@packed`), then pass a
pointer:

```fides
@repr(C)
struct Point { x: i32, y: i32 }

extern "C" link "SDL2" {
    fn SDL_PointInRect(p: *Point, r: *Point) -> i32;
}
```

A field mismatch is a silent miscompile — keep the Fid struct the exact C
layout.

### Pass and return a `str`

A `str` is `const char*` to NUL-terminated data going in; coming back the
Fid side owns it and the C caller frees it with `fides_str_free`. Null-test
with `(s as i64) == 0` (on a `str`, `s == 0` is a text comparison). See
[shared-library-abi.md](shared-library-abi.md) and
[cpp-interop.md](cpp-interop.md).

### Export a Fid library to C

Mark functions `@export`, build a library, and load it from a C host:

```fides
@export
fn add(a: i64, b: i64) -> i64 {
    return a + b;
}

@export
fn greet(name: str) -> str {
    return "hello, " + name;
}
```

```bash
# Linux/Android (machine layer):
fid build mathlib.fd --shared --target x86_64-linux -o libmathlib.so
# any target (through C):
fid ccompile mathlib.fd --lib -o mathlib.dll   # Windows
```

The generated header exposes `fides_init()`, `fides_call(name, caps, nargs,
args, result)`, `fides_last_error()` and `fides_str_free()`, plus `FIDES_CAP_*`
masks. Exported functions take and return words and numbers only (no struct
result — AGENTS trap 4). A full C host example is
[tests/projects/embed](../../tests/projects/embed) (`mathlib.fd`, `host.c`,
`build.sh`): it shows str return/free, capability masks (`FIDES_CAP_FS`,
`FIDES_CAP_ALL`), panics coming back as return codes, and that a panicking
call frees what it allocated.

C++: use [cpp-interop.md](cpp-interop.md) — `extern "C"` functions bind
directly; classes, methods and fields go through generated `extern "C"`
shims built with a C++ compiler (`CC="zig cc"`).

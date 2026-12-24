# Calling C++ from Fid (LG16)

`@import("lib.hpp")` (or `use lib` with `lib.hpp` beside the program) reads a
C++ header with compiler/cparser.fd and binds it in three ways:

- functions with C linkage (`extern "C" { }`, `extern "C" int f(..)`) are
  called directly, as from a C header; a function of `namespace a::b` is
  `a_b_<name>` in Fid (its C symbol unchanged);
- everything else the header itself declares (not the system headers it
  includes) goes through generated `extern "C"` shims: a C++ file written
  to the temporary directory (`fidcpp_<stem>_<hash>.cpp`, the hash of the
  shims and of the header's own files) that the bindings name as
  `extern "C" link "cpp:<file>" { .. }`;
- what cannot cross is listed in a comment of the bindings
  (`fid parse-header lib.hpp` prints them).

## What is bound

| C++ | Fid |
|-----|-------|
| `int a::f(int)` | `a_f(x: i32) -> i32` |
| an overload | `a_f_2`, `a_f_3`, ... (noted in the bindings) |
| `class a::C` | an opaque handle, `i64` |
| a public constructor | `a_C_new(..) -> i64` (`a_C_new_2` ...); a default one when the class declares none; none for an abstract class |
| the destructor | `a_C_delete(h)` (unless it is private or deleted) |
| a public method | `a_C_m(h, ..)`; a static one without `h` |
| a public field | `a_C_get_x(h)`, `a_C_set_x(h, v)` (no setter for a const field) |
| `template <typename T> T f(T)` | `a_f_i32`, `a_f_f64`, `a_f_str`, ...: the instantiations the header names (`template int f<int>(int);`) and the ones the program names |
| `T&` (T a scalar) | `*T` (`&mut v` at the call); `const T&` by value |
| `std::string`, `std::string_view` | `str` (a string result is a copy the program keeps) |
| a class by pointer, reference or value | a handle; a class returned by value is a new object (delete it) |
| a pointer to a struct or typedef | an address (`i64`) |

A program names a template instantiation by calling it: `a_f_` followed by
one Fid type name per template parameter (`i8` .. `u64`, `f32`, `f64`,
`bool`, `str`), so `shapes_biggest_f64(2.5, 1.5)` instantiates
`shapes::biggest<double>`.

## Exceptions

Every shim catches exceptions. A call that threw returns 0 (or `""`, or a
null handle), and until the next call `<stem>_cpp_failed()` is 1 and
`<stem>_cpp_error()` is the exception's `what()` (`<stem>` is the header's
file name without its extension):

```
@import("cppshim.hpp", trusted)

fn main() -> i64 {
    var q: i32 = shapes_checked_div(7, 0);
    if cppshim_cpp_failed() != 0 {
        println("error: " + cppshim_cpp_error());
    }
    return 0;
}
```

## Building

The shims are C++: build with `ccompile` and a C compiler that also
compiles C++, `zig cc` best (`CC="zig cc"`). The link step compiles each
`cpp:` file with the program (`-iquote .`: a header named by a relative path
is found from the directory the build runs in) and links the C++ library
(libc++ with zig and on macOS, libstdc++ otherwise). `<stem>.cpp` beside the
header, when there is one, is compiled with the shims: the definitions of a
library that is not header-only. For a compiled library, link it as usual.

A free function the header declares without a body is called through a weak
reference: a program that never calls it links without its library, and a
call is the error value `<name> is not defined: link the library that
defines it`.

The interpreter (`fid run`) cannot call C or C++; it type-checks a program
that imports a C++ header.

## Not bound (each noted in the bindings)

Class templates, member templates, operators, nested classes, scoped enums'
values, rvalue references, function pointers, variadic functions, standard
containers (`std::vector<T>` ..), a trailing result type (`auto f() -> T`),
templates with non-type parameters. A base class's methods are called on a
derived object through the base's shims (single inheritance: the handle is
the same address). Native backends (`fid emit`) do not compile the shims;
use `ccompile`.

Tests: tests/bootstrap/at_import/test_at_import_cpp*.fd (`cppshim.hpp`,
`cppshim.cpp`, `cppdemo.hpp`, `cppdemo.cpp`).

## Worked examples

### 1. Call a C function that takes a struct by pointer

Declare the struct with `@repr(C)` so its field offsets match C (AGENTS
trap 24: field addresses come from a pointer typed as the struct; offsets
come from the layout's `offset`), then bind it with `extern "C" link`:

```fides
use core;

@repr(C)
struct SDL_Point {
    x: i32,
    y: i32,
}

extern "C" link "SDL2" {
    fn SDL_PointInRect(p: *SDL_Point, r: *SDL_Point) -> i32;
}

fn inside(p: *SDL_Point) -> i64 {
    var r: SDL_Point = SDL_Point { x: 0, y: 0 };
    return SDL_PointInRect(p, &r) as i64;
}
```

`w`/`h` aren't in the Fid struct here — add them if the real C struct has
them; a field mismatch is a silent miscompile, so keep the Fid struct
exactly the C layout (`@packed` when C uses `__attribute__((packed))`).

### 2. Pass a `str` to C and receive one back

A `str` crosses the boundary as `const char*` to NUL-terminated data. On
the way in the Fid side keeps ownership; on the way out the Fid side owns
the result and the C caller frees it with `fides_str_free` (the header a
`--lib` build emits declares it — see [shared-library-abi.md](shared-library-abi.md)).

```fides
use core;

extern "C" link "m" {
    // C: const char* c_strdup(const char* s);
    fn c_strdup(s: *i64) -> *i64;
}

@unsafe
fn dup(s: str) -> str {
    // a str is a pointer to its NUL data; pass the raw word to C
    val p: i64 = cast(s);
    val q: i64 = c_strdup(p);
    return cast(q);   // Fid takes ownership; caller frees with fides_str_free
}
```

Test that the C side sees the bytes you expect (`str_len`/`str_byte_at`),
and null-test with `(s as i64) == 0` (AGENTS trap 18: on a `str`, `s == 0`
is a text comparison).

### 3. C callbacks (function pointers)

`cparser` does not bind C function pointers (`void (*)(...)` — listed
under "Not bound"), so a Fid program cannot hand C a bare `fn` value.
The portable pattern is an `i64` context pointer plus a C trampoline you
write:

- Fid passes an opaque `i64` context (a boxed value or a static pointer)
  to C;
- C stores it and later calls a C trampoline that casts the context back
  and calls the real C function;
- if Fid itself must be called back, expose a Fid `@export` function from
  a `--lib` build and pass *its* address through the same context.

Do not invent a `fn`-typed FFI parameter; it is not expressible.

## Not bound (each noted in the bindings)

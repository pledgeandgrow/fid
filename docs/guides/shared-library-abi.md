# Shared-library ABI: exporting Fid to C

`fid build f.fd --shared --target <triple> [-o lib.so]` writes an ELF shared
library whose dynamic symbols are the program's exported functions — for
Linux and Android targets only (the machine layer). `--target universal` is
not yet a shared library. `fid ccompile f.fd --lib` is the C route: it works
for supported C host/cross targets and is what the embed example uses.

Compiler source also provides `fid emit`/`build`/`ccompile --dll`, `--so`
and `--dylib`. These are format-checked aliases for the C library route, not
native PE/Mach-O/ELF writers: `--dll` requires a Windows target, `--dylib` a
macOS target, and `--so` Linux or Android. Choose only one alias. The
installed `release/fid.exe` used for the Dec 25 checks predates these aliases;
the verified commands below therefore use `ccompile --lib`.

## Build

```bash
# Linux x64, no C compiler:
fid build mathlib.fd --shared --target x86_64-linux -o libmathlib.so

# any target, through C (zig cc):
fid ccompile mathlib.fd --lib -o libmathlib.so    # Linux/macOS
fid ccompile mathlib.fd --lib -o mathlib.dll      # Windows

# equivalent source-tree aliases (a rebuilt fid is required):
fid emit mathlib.fd --dll   --target x86_64-windows -o mathlib.dll
fid emit mathlib.fd --so    --target x86_64-linux   -o libmathlib.so
fid emit mathlib.fd --dylib --target aarch64-macos  -o libmathlib.dylib
```

On Windows the C route writes the DLL, its generated header, and a
`mathlib.lib` import library beside the DLL. Link C or Fides native callers
against that import library and keep the DLL beside the caller or on the
loader's search path. Windows links use Winsock but no separate `libm`;
POSIX builds retain `-lm -lpthread`.

A library needs at least one exported function: mark one with `@export`, or
name functions with `--export a,b`, or mark one `@jni("pkg.Class")`.
`main` cannot be called when the library is loaded — it must return nothing
or a number, and `fid build --shared` refuses a program that exports
nothing. `fid build --shared` refuses non-Linux/Android targets (the
machine layer's `--shared` is ELF only); use `--lib` via C elsewhere.

## What can be exported

An exported function takes and returns **words and numbers only**: `i64`,
`u64`, `i32`, `f32`, `f64`, `bool`, `str`. No struct result, no struct by
value — AGENTS trap 4 (`cast_arg` Ptr→Generic deref applies only when the
pointee type equals the destination type). A `str` parameter is the NUL
data pointer; a `str` result is owned by Fid and freed by the C caller with
`fides_str_free` (null-test with `(s as i64) == 0` — trap 18).

`@export` alone roots the function (it is not dead-code-eliminated). Two
`@jni` functions of one class and method need disambiguating signatures:
`@jni("org.fides.Demo", "sum", "II")`.

The generated header (`.h` beside the library) declares:

```c
#define FIDES_CAP_NONE 0ULL
#define FIDES_CAP_FS 1ULL
#define FIDES_CAP_NET 2ULL
#define FIDES_CAP_PROC 4ULL
#define FIDES_CAP_ENV 8ULL
#define FIDES_CAP_ALL (~0ULL)

FIDES_API int fides_init(void);
FIDES_API int fides_call(const char* name, uint64_t caps,
                         int64_t nargs, const int64_t* args,
                         int64_t* result);
FIDES_API const char* fides_last_error(void);
FIDES_API void fides_str_free(const char* s);
```

plus one `P_EXPORT void <name>(...)` wrapper per `@export` function that
calls `fides_init()` then the Fid function.

## Calling from C

```c
#include "mathlib.h"   // generated next to the library

int main(void) {
    int64_t r = 0;
    fides_init();
    printf("add = %lld\n", (long long)add(2, 3));

    const char* g = greet("C");   // Fid owns it
    printf("%s\n", g);
    fides_str_free(g);            // caller frees

    int64_t args[2] = { 40, 2 };
    int rc = fides_call("add", FIDES_CAP_NONE, 2, args, &r);
    printf("rc=%d r=%lld\n", rc, (long long)r);   // rc=0 r=42

    rc = fides_call("boom", FIDES_CAP_ALL, 1, args, &r);
    printf("panic: rc=%d %s\n", rc, fides_last_error());  // rc=3, message
    return 0;
}
```

`fides_call` returns 0 on success, 3 on panic (the panic message is
`fides_last_error()`), and nonzero for arity / missing-function errors.
A `str` a call returns must be freed with `fides_str_free`; everything the
call allocated and freed is recycled (a panicking call does not leak its
blocks — CI6). `fides_call` narrows capabilities: pass `FIDES_CAP_NONE`
and only `FIDES_CAP_FS` if the code needs the filesystem; a thread or task
started inside a call has the call's mask, also one that runs after the
call returns.

## Capabilities and the thread model

- One thread block per library.
- A `fides_call`'s tasks stay on its thread; the call's capability mask
  narrows what the called code (and anything it spawns) may reach.
- Grants do not propagate through the call graph (sandbox reference § 9.2).
- No unwinding: a panic ends the call and returns to the C caller with
  `rc=3`; the dead task's memory is freed but a mutex it held stays locked
  (AGENTS "limits": task-panic confinement is `fid run`-only on compiled
  backends — the legs are in flight).

## Struct layout shared with C

Use `@repr(C)` (exact C ABI: each field at its alignment, padding between,
size rounded to the largest alignment) or `@packed` (`field_align=1`, no
padding) for structs C and Fid both touch. Reorder fields to minimise size;
a wrong offset shows up as unrelated failures. Numeric layout can be
checked at comptime with `struct_size` and field offsets.

## Reference implementation

The complete, tested example is `tests/projects/embed/`:

- `mathlib.fd` — `@export` functions including `str` in/out, `@unsafe`
  `p_malloc`/`p_free` probes, panic and capability cases.
- `host.c` — C host using `add`, `greet`, `fides_call`, `fides_str_free`,
  `fides_last_error`, and the panic/no-growth probes.
- `build.sh` — `fid ccompile mathlib.fd --lib`, link the C host, diff
  against `expected.txt` (runs on Windows, macOS and Linux).

That project is the source of truth for the ABI; keep this page in step
with it.

## Three-consumer regression check

`tests/tooling/shared-library-check.py` builds that library and loads it from
Python `ctypes`, the C host, and a separate Fides program using
`extern "C" link "mathlib"`. With a C toolchain configured, run:

```bash
python tests/tooling/shared-library-check.py --fid release/fid.exe
```

On Dec 25 this passed on Windows x64: direct `add`, `greet` plus
`fides_str_free`, `fides_call`, the C host's complete `expected.txt`, and the
Fides caller's `add(40, 2) == 42`. Because that installed release still emits
obsolete Windows C flags, the exact local run used the tracked adapter and a
Visual Studio/LLVM environment initializer:

```bash
CC='python C:/Users/pledg/png/fid/p-lang/tests/tooling/cc_clang_windows.py' \
MSYS2_ARG_CONV_EXCL='*' \
cmd.exe /d /c 'build\aiml-open\with-clang.cmd python tests\tooling\shared-library-check.py --fid release\fid.exe'
```

The initializer under `build/` is local scaffolding, not a project deliverable;
a current compiler and normally configured `CC` do not need the adapter. The
new format aliases and Linux/macOS legs were not run, so this is not yet
cross-platform acceptance evidence.

# 1. Introduction & install

Fides is a self-hosted systems language: the compiler ships as a native
binary (`fid.exe`) written in Fides itself. It aims at the space between
Go and Rust — native binaries, predictable memory, an ownership checker —
with a compiler small enough to read.

## What it gives you

- **Native binaries with no toolchain**: `fid emit` writes a Windows PE,
  a Linux ELF (x86-64, AArch64, RISC-V 64) or a macOS Mach-O directly. A
  C path (`fid ccompile` + zig cc/cl/gcc/clang/tcc) covers the rest.
- **Ownership without a GC**: one owner per value, borrows checked at
  compile time, frees inserted for you. References can't outlive what
  they borrow, so most code writes no lifetimes (a struct that holds a
  reference takes one).
- **Effects in the type**: the compiler works out what each function does
  (`IO`, `Net`, `Spawn`, `Diverge`, `Alloc`); write `!{}`, `!IO` or
  `!{IO, Net}` after the result type and the body is held to it
  (chapter 5).
- **Annotation-driven contracts**: `@crashfree`, `@no-alloc`,
  `@wrapping`, `@send`, `@secret`, `@repr(C)`, `@packed`, `@simd`,
  `@interrupt`, `@firmware` — for services, kernels, and crypto alike.
- **Self-hosted and fixpoint-verified**: the release bootstrap checks
  that the compiler compiles itself byte-for-byte identically (stage 2 ==
  stage 3); the current release's `fid.exe` comes from it.

## Install

The [releases page](https://github.com/pledgeandgrow/fid/releases) has
the builds; the latest is v0.8.9-unstable.1. Step-by-step install and a
first build: [quickstart.md](../reference/quickstart.md).

- **Windows installer**: `Fid-Setup-<version>.exe` installs `fid.exe`,
  the frozen Rust compiler `fidesc.exe`, `ark.exe`, `scribe.exe`,
  `veil.exe`, the standard library and the examples, and puts them on
  `PATH`.
- **Linux and macOS**: `fid-<target>.tar.gz` (`x86_64-linux`, ...) holds
  `bin/fid`, `stdlib/` and `runtime/`; unpack it anywhere and put `bin/`
  on `PATH`.
- **From source**: `RELEASE=1 CC="zig cc" ./scripts/bootstrap.sh` builds
  the compiler in three stages from a pinned self-hosted stage 0 and
  checks that stage 2 and stage 3 are the same (`release/fid.exe`);
  `CONTRIBUTING.md` and `AGENTS.md` have the details.

`fid run` and `fid emit` need nothing else. `fid ccompile` (and
`fid run --leaks`) also need a C compiler: `zig cc` works on every host
(`CC="zig cc"`), and `cl` or `tcc` on Windows.

Check the install:

```
$ fid version
fid ...
...
```

The first line is `fid` and the version (`fid 0.8.9-unstable.1` for the
latest release, `fid 0.8.9+dev` for a development build); the next lines
say how the binary was built. Then run a first program: save chapter 2's
`hello.fd` anywhere and `fid run hello.fd`, or run one of the installed
examples (`fid run examples\json_parser.fd` from the install directory).

## Where things are

In a checkout of the repository:

```
compiler/    the self-hosted compiler (the product)
stdlib/      the standard modules (`fid doc stdlib/<m>.fd` documents one)
tools/       standalone tool entry files (ark/scribe/veil)
src/         frozen Rust compiler (test harness; experimental cold bootstrap)
tests/       bootstrap + selfhost suites
docs/        this book, reference, guides, roadmaps
examples/    small programs
```

## What it is not (yet)

- Not stable: the language still moves; `docs/reference/releases.md`
  tracks what is promised.
- Not a cargo-style ecosystem yet: `ark` (chapter 7) installs pacts from
  a path, git or the pacts index (pledgeandgrow/pacts), which has few
  packages yet.
- Not proven-safe for kernels today: bare-metal/`@firmware`/`@interrupt`
  exist and `fides-os` exercises them, but the runtime is young.

## Common mistakes

- **A `fid` that can't find its standard library.** `fid` looks for
  `stdlib/core.fd` in `./stdlib`, then `$FID_HOME/stdlib`, then
  `stdlib/` beside the executable or one directory up (where the
  installer and the Linux archive put it). A `fid` you copied somewhere
  else fails every program with `Stdlib not found: stdlib/core.fd`: set
  `FID_HOME` to the directory that holds `stdlib/`. And because
  `./stdlib` comes first, running from a directory with a `stdlib/` of
  its own (an old checkout) uses that one.
- **`fid ccompile` without a C compiler.** With no `CC` set, `fid` looks
  for `gcc`, `clang`, `tcc` and `cl.exe` (`cc` too on Linux); with none
  of them the build ends with `C compilation failed`. Set
  `CC="zig cc"`, or use `fid emit`, which needs no C compiler.
- **Using `fidesc` for your programs.** `fidesc.exe` is the frozen Rust
  bootstrap compiler. It lacks generics checks, safety annotations,
  borrowed strings and much else this book uses; `fid` is the compiler.
- **Reading the numbers in this book as promises.** The language is not
  stable yet (`docs/reference/releases.md`); when the book and `fid`
  disagree, `fid` and `docs/reference/reference.md` win, and the book is
  wrong: please report it.

## Run something real

After installing, read the five programs of
[`examples/tour/`](../../examples/tour/README.md) — each under 300 lines,
standard library only, with its expected output in a comment at the top.
Start with [`01_cli.fd`](../../examples/tour/01_cli.fd) (a command-line
tool) and [`02_http.fd`](../../examples/tour/02_http.fd) (a service and its
client); chapters 2–5 below each end with the tour program that shows the
chapter's ideas.

# 0026: a precompiled standard library

Status: implemented for pe_ir executables as `fid emit --quick` (Dec 26, 2026;
`compiler/prelib.fd`, [compiler-internals.md](../reference/compiler-internals.md)).

## Problem

`fid emit` of a small program spends its time on the library. Hello-world,
compiled by a C-built fid, takes 1.45 s of processor time; its own code takes
about 10 ms of it. It lowers about 750 functions, all but `main` from the
library, and drops 288 of them again.

What was measured (Dec 25, busy machine, processor time):

| Build of hello | Time |
|---|---|
| `fid check` | 0.17 s |
| `emit --no-cache` | 1.45-1.6 s |
| `emit`, its own caches warm | 1.2-1.3 s |
| `emit`, the lowered-IR, mid-end and code caches warm | 1.25-1.35 s |
| `FID_REACH_CORE=sharp` (23 functions fewer) | 1.4-1.5 s |

So a cache per function does not help: reading an entry costs about what
making it does. The build has to leave library functions alone.

Library code is the same across programs when nothing around it changes: with
hello's code cache, `test_tg21_vec_f32_compact` reused 251 of 289 functions.
Three other programs reused none, because the cache's salt
(`PeirGen_fc_salt`) holds every struct layout of the program.

## The change

1. **`fid prelib`** compiles the non-generic functions of core and of the
   Windows runtime once, into a file beside the compiler. Each record is the
   one the code cache has (`PeirGen_fc_record`: bytes, and references to
   functions, strings, globals and imports by name), and also the function's
   signature and the names it refers to.
2. **`fid emit --quick`** starts from the program's own functions. A name the
   file has is a declaration to it: not lowered, optimized or generated. The
   linker places its record and, in turn, the records that one names.
3. Generic functions (`Vec<T>`, `HashMap<K, V>`) are compiled per program as
   now, except the instances the file holds.

The library is compiled without the passes that look at its callers
(`envtrim`, `paramrange`, `ipcp`, `spec`, `quietcall` and the like), because
its callers are not known; every call to it uses the plain convention. With
them off, hello grows from 223,588 to 225,124 bytes.

`--quick` makes a different executable from a full build, with the same
behaviour. It is for the edit-and-run loop; `--release` and the default stay
as they are until the suite agrees on both.

## When the file is not used

Another compiler or library (the file's key is `inc_compiler_hash` and a hash
of the library's source), `-g`, `--leaks`, `--checked-alloc`, `--cpu`, any
`FID_*_OFF` switch, a target other than x86_64-windows, or a program that
defines a function with a library function's name. The build is then a full
one.

## Open questions

- Globals and their initializers: which run when only part of the library is
  placed.
- Dispatch through `dyn` and functions the machine stubs call by name: the
  names of `pe_stub_deps` have to be followed too.
- The front end takes about 0.3 s more than `fid check`, for the runtime's
  syntax trees; declarations alone should be enough.

## Done when

- hello-world takes at most 0.5 s of processor time with `--quick`;
- every program of the suite gives the same output with and without it;
- a damaged or older file is refused and the build still succeeds.

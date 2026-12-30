# The `fid` command and its tools

`fid` is one executable: compiler, interpreter, test runner, formatter,
linter, debugger, profiler, language server, documentation generator,
coverage tool and package manager. Its command table is
`cli_commands()` in compiler/cli.fd (dispatch in compiler/main.fd `main`);
`fid help` prints it and `fid help <command>` lists one command's flags. An
unknown flag is an error naming the closest known one.

## Commands

**Build and run**

| Command | What it does |
|---|---|
| `run <file> [args]` | Interpret the program. `--leaks` / `--checked-alloc` rebuild it through C with the debug allocator; `--record <trace>` records it for `replay`; `--trace f,g` prints each call of `f` and `g` with arguments and result; `--timeout`, `--max-recursion` |
| `ccompile` (`compile`) `<file> -o <out>` | Through C and a C compiler (`CC`: zig cc, cl, gcc, clang, tcc). `--target`, `--cc-opt 0\|1\|2\|3\|s`, `--debug`, `--release`, `--size`, `--inc` (`--lto` enables cross-unit optimization except on TCC), `--iropt` / `--no-iropt` (the IR optimizer on the C path: on by default), `--lib` (a shared library; `--dll`, `--so`, `--dylib` name the format, and `--lib` writes the import library beside a DLL), `--profile`, `--coverage`, `--leaks`, `--checked-alloc` |
| `emit` / `build <file> -o <out>` | Native, no C compiler: pe_ir on Windows; `--nat` and `--target aarch64-linux\|riscv64-linux\|x86_64-linux\|aarch64-macos\|…` the machine layer (OS-first spellings such as `linux-arm64` also work); `--bare`, `--boot`, `--uefi`, `--elf`; `--via-c` goes through C. `--shared` writes an ELF shared library (machine layer, Linux and Android targets); `--lib` / `--dll` / `--so` / `--dylib` are the C route to one ([shared-library-abi.md](../guides/shared-library-abi.md)); `--pyext [--name N] [--wheel]` an abi3 Python extension; `--obj` an object file; `--quick` a quicker build of a slower program. `-g`, `--profile-use`, `--validate`, `--checked-alloc`, `--leaks` |
| `wasm <file> [-o <out>] [--wat]` | WebAssembly (WASI) |
| `gpu <file> --target spirv\|ptx` | GPU code |
| `build-x86 <file>` | Compatibility alias for `emit --target x86_64-linux` (machine layer) |
| `repl` | Read-eval-print loop; expressions built through C |
| `watch <file> [<command>]` | Run `fid <command> <file>` (default `run`) again each time the file changes |
| `version` (`-V`, `--version`) | The version; `--version` adds `build: exe:<hash>` |

**Check and test**

| Command | What it does |
|---|---|
| `check <file> [--time] [--json]` | Front end only: types, borrows, effects, escapes |
| `test [<file>]` | A file's `test_*`, `@test` and `bench_*` functions, or the whole `tests/bootstrap/` suite. `--filter`, `--jobs`, `-run <test>/<row>`, `--row`, `--update`, `--backends`, `--coverage`, `--fail`; each test runs with `FIDES_TEST_NOW` and `FIDES_TEST_SEED` fixed (`--real-clock` opts out) |
| `fuzz <file> [--seeds N]` | The file's `fuzz_*(data: Vec<u8>)` targets on N inputs (1000), coverage-guided; failing inputs are kept under `testdata/fuzz/<target>/` and replayed by `fid test` ([fuzzing.md](../guides/fuzzing.md)) |
| `doctest <file\|dir> [--emit]` | The `/// Example:` blocks as programs |
| `lint <file> [--perf]` | Unused functions and imports, `unwrap()` outside tests; `--perf`: quadratic loop patterns and avoidable ownership/whole-value copies |
| `fix <file> [--check]` | Apply the suggested fixes, each kept only when it removes an error |
| `fmt <file> [--check] [-w]` | Formatter |
| `explain <file> [<fn>]` | Runtime checks the optimizer removed or kept, and why; `--alloc`: where a function allocates |
| `explain-error <code>` | An error code: meaning, example, fix |
| `audit <file> [--stdlib] [--strict] [--sandbox-plan out.json]` | The unsafe code a program reaches and its `// SAFETY:` comments; with `--sandbox-plan`, which `extern "C"` declarations can run inside a linear-memory sandbox (EV29) and the glue generator's document written to the file; `audit --model <FILE>` audits a model without running it ([internal-tools.md](internal-tools.md)) |
| `qualify <file> [-o out.json]` | Safety evidence as JSON: `QUALIFIED`, or `NOT_QUALIFIED` with the reasons. Not a certificate |
| `privacy-report <file>` | Where its `@sensitive` data goes (a GDPR Article 30 record) |
| `test-rules [--smt <dir>]` | Check the IR rewrite rules on values; with `--smt`, write their SMT-LIB obligations |
| `reduce <file>` | Shrink a failing program (`--fails <backend>` or `--cmd "<c {}>"`); `--crash-report` on any command reports the stage that crashed |
| `ir-fuzz <seed>` | A random IR program through the machine layer, with its expected value |
| `verify <file>` | Verify the IR |
| `serve [--port n]` | Long-lived checker ([incremental.md](incremental.md)) |
| `lsp` | Language server over stdio: diagnostics, completion, hover, definition, rename, references, formatting, signature help, inlay hints, code actions |

**Debug, profile, inspect**

| Command | What it does |
|---|---|
| `debug <file> [--dap]` | Interactive IR debugger (break, step, print) |
| `replay <trace>` | Run again what `run --record` recorded |
| `inspect <crash-report>` | Print a crash report (`run --crash-file`) |
| `profile <file>` | Build with `--profile`, run, print the top functions; `--pid` samples a running program |
| `bench <file> [-n N]` | Run an executable N times |
| `tokens`, `ast` (`--json`), `ir`, `dump-c`, `sourcemap` | Front-end dumps; `dump-*` aliases (`dump-tokens`, `dump-ast`, `dump-ir`) |
| `opt <file> [--fn f] [--pipeline native\|pe\|c\|wasm] [--generics] [--fixpoint]` | The IR after the selected backend's IR optimizer; default `native`; `--generics` reports per-origin instance and IR-instruction costs on stderr; `--fixpoint` runs the optimizer until nothing changes |
| `dump-mir`, `disasm <file\|exe>`, `codegen` | Machine IR after allocation; machine code as instructions; `codegen --elf\|--coff\|--macho <o>` writes an object |
| `emit-ir <f.fir>` | The machine layer on saved IR |
| `split-c <c> <prefix> <n>` | Cut generated C into a header and n units (the bootstrap uses it) |
| `pir`, `dump-pir` | Removed with the PIR path; they print which command replaces each view (`opt`, `dump-mir`, `disasm`) |

**Documents and packages**

| Command | What it does |
|---|---|
| `doc` / `scribe <file\|dir>` | Documentation from `///` comments, HTML or Markdown; a directory becomes a site with an index and search |
| `veil <file>` | Coverage report, text or HTML; `--files` adds a table per file of the program, `--fail-under N` exits 1 under N percent of its lines |
| `notebook <file>` | The file as an HTML page, its `///` comments as text (evaluates nothing) |
| `parse-header <h> [--link lib]` | Fides bindings from a C header |
| `service <file.fd> [--schema out.json] [--client out.fd] [--server out.fd]` | From one top-level `service` declaration: its schema (version 1: unary operations over `i64`, `bool` and `str` with a `str` application error), a typed client and a server |
| `onnx2fd <MODEL.onnx> <OUT.fd> [OUT.safetensors]` | An ONNX model to Fides source (a `model` whose `forward` is the graph as straight-line code over `stdlib/onnx_run.fd`) and its weights; `--ref <MODEL.onnx>` prints what `stdlib/onnx.fd` computes for the same deterministic inputs, to compare byte for byte ([internal-tools.md](internal-tools.md)) |
| `ark <command>` | Package manager (below) |

`fidesc`, the frozen Rust compiler, also has `autopsy` (ptrace debugger,
Linux), `diff-test`, `link`, `sbom` and `spdx`; `fid` has none of them.

## Global flags and environment

- `--borrowck=off|warn|on` (default `on`), `--edition=N`, `--timeout N`
  (`run` enforces it); arguments after `--` go to the program.
- `fid emit --memory=low|auto` (or `FID_MEMORY`) and `--max-memory=<size>`, as
  `2G` or `800M` (or `FID_MAX_MEMORY`): how much memory a build may use (not
  `fid run --max-memory <MB>`, the program's own limit). The output is
  the same in every mode ([compiler-internals.md](compiler-internals.md)).
- `fid emit --quick` (Windows executables) links a precompiled standard
  library instead of compiling it: a quicker build of a slower program, for
  trying things out ([compiler-internals.md](compiler-internals.md)).
- `--no-pass=a,b` turns passes off for one command (the iropt, iropt_me,
  rules and e-graph off lists); the environment switches
  `FID_IROPT_OFF`/`FID_IROPT_ON`/`FID_NAT_OFF`/`FID_RULES_ON` do the same
  ([optimization.md](optimization.md),
  docs/verification/kill-switches.md).
- `CC`, `FIDES_CC_OPT`, `FIDES_CFLAGS`, `FIDES_NO_CACHE`, `FID_HOME`,
  `FID_VERIFY` (IR verifier and allocation checker on the native paths).
- A program built by `fid emit` for Linux profiles itself when run with
  `FID_PROF=1`: a sample per millisecond, a table of functions on stderr at
  exit.

## Builds and caches

`ccompile`, `build` and `emit` keep `<output>.fides-stamp` beside the output:
every file the build read, each import location that was empty, the
compiler's identity, the command line and `CC`.

- Nothing changed and the output exists: the build is skipped.
- The generated C is identical to the last build's: the C compiler is not
  run again.
- A new file that changes what an import resolves to, a rebuilt compiler,
  other flags or another `CC` invalidate the stamp. `--no-cache` or
  `FIDES_NO_CACHE=1` builds from scratch.
- `.fidcache/` keeps artifacts and evicts the least recently used past 64
  files or 1 GB. `stdlib/core.fd` is type-checked once per (compiler,
  core.fd) pair (`FIDES_CHECK_CORE=1` forces the check). More:
  [incremental.md](incremental.md).
- `--cc-opt` (or `FIDES_CC_OPT`): `-O2` by default, `-O0` for a program over
  16 MB of C.
- `--fid-opt off|fast|size|aggressive` on `ccompile` and `dump-c` controls
  Fides's work independently of `--cc-opt`: `off` keeps every function and
  runs no mid-end; `fast` (the default) prunes unreachable code; `size` also
  removes profiling-only C metadata without changing the C compiler flags;
  `aggressive` prunes and runs the Fides mid-end. `off` cannot be combined
  with `--size` or `--iropt`; an unknown level is an error.
- `ccompile --size`: no external-profiling support, `-Os` with function and
  data sections, unused sections dropped by the linker, and symbols stripped
  unless debug information is requested. `--cc-opt` overrides `-Os` without
  disabling section garbage collection. Size mode has its own artifact-cache
  key, so it cannot reuse a default-mode binary. Unreachable functions,
  strings and globals are pruned in every build (`FID_C_PRUNE=0` keeps them).
  How the modes compare: [optimization.md](optimization.md).

## Host builds on Linux and macOS (CB4)

On a Linux or macOS host, `fid build <file.fd> -o <out>` with no `--target`
builds for this machine through the machine layer (compiler/nat_ir.fd and
nat_enc.fd): a static ELF, or an ad-hoc signed Mach-O, written by Fides
itself, with no C compiler and no linker. The host is
`host_native_target()` in compiler/main.fd (`uname -m`; `FID_HOST_ARCH`
overrides it): x86_64/aarch64/riscv64-linux, x86_64/aarch64-macos. The build
prints `[build] Host target: <target>`.

When the machine layer rejects the program (most often a runtime builtin
that its runtime, stdlib/linux_runtime, does not have yet: "not available in
native Linux executables yet: ..."), the build goes on through the C route,
as `--via-c` would, and says so:

```
[build] note: native backend: not available in native Linux executables yet: p_xyz
[build] The machine layer cannot build this program yet: falling back to the C compiler (as --via-c)
```

The second front end runs without the native runtime merged and with `@cfg`
seeing the host (`native_runtime_reset` in compiler/compiler.fd). An
explicit `--target` never falls back. A crash inside the machine layer is
not caught: `--via-c` (or `FIDES_BUILD_VIA_C=1`) takes the C route from the
start.

`FID_NAT_REJECT=1` makes up a rejection of a host build, to test the
fallback with any program.

Checks:

- `tests/tooling/build-no-toolchain-check.sh`: with only shell tools on PATH,
  `fid build hello.fd` runs and prints what `fid run` prints; `--via-c` takes
  the C route; with a C compiler on PATH, a rejected build falls back.
- `tests/tooling/build-host-suite.sh`: `fid build` with no flags over the
  test suite, each executable's output and exit code compared with
  `fid run`'s; it reports how many built natively and how many fell back.
  On Windows run it in WSL with a Linux `fid`.

## Memory and test checks

| Check | What it does |
|---|---|
| `fid run --leaks` | Blocks never freed, reported at exit |
| `fid run --checked-alloc` | Use after free and overruns (debug allocator) |
| `fid emit --checked-alloc` | Every block on its own pages ending at a guard page; freed pages never reused (tests/checked_alloc) |
| `fid emit --target <linux/macos> --leaks` (or `--nat`) | Blocks never freed, by allocation site |
| `bench/run.sh`, `bench/check.sh` | Benchmarks; `check.sh` fails on a slowdown over `LIMIT_PCT` against `BENCH_BASE` |
| `scripts/sanitize.sh` | The tests through C under ASan/UBSan (clang) |

The suites, gates and CI lanes are in [testing.md](testing.md).

## ark, the package manager

`fid ark <command>`, or the `ark` executable built from `tools/ark.fd`.
Manifest `ark.toml`, lock file `ark.lock`, packages ("pacts") installed in
`ark_modules/`. Full reference: [ark.md](ark.md).

```
ark init [name]                       ark.toml ([package] fields: --author, --description, --license)
ark add <dep> --path <p> | --git <url> | --version <v>   [--dev] [--features a,b] [--binary]
ark install [--no-dev] [--binary|--source]
ark list | remove <dep> | lock | update [dep] | vendor | targets
ark audit [--files]                   each pact against ark.lock; unsafe, extern, effects, capabilities
ark build [names] [--release] | test [names]
ark search <query> | publish [--git <url>] | yank <version> [--undo] | api [--against <rev>]
ark prebuild [--target <t>]           the lib as a prebuilt library
```

In a `[workspace]` root, install, list, lock, update, audit, vendor, build
and test run in every member (`--no-workspace`: the root only).
`[capabilities]` in ark.toml limits what each pact may use.

**Signed index.** ark checks its registry index against an Ed25519 key:
`ARK_INDEX_KEY` (64 hex digits), else `~/.ark/index-key`, never one from the
index. With a key, an index file whose `<name>.sig` is missing or wrong is
not used; without one the index is read unsigned unless
`ARK_REQUIRE_SIGNED=1`. The registry signs with `ARK_INDEX_SEED=<hex> ark
index-sign <dir>` (`publish` and `yank` sign what they change when the seed
is set); `ark index-key` prints the public key. Written Dec 4, not yet run.

## The tool names

`ark` (packages), `scribe` (documentation) and `veil` (coverage) are also
separate executables, built from `tools/<name>.fd` by the shipped `fid`
([internal-tools.md](internal-tools.md)). The other names of the toolchain
(forge, sentinel, oracle, probe, pulse, trial) are names only: the tools are
`fid fmt`, `fid lint`, `fid lsp`, `fid debug`, `fid profile` and `fid test`.

# AGENTS.md — Fides compiler working guide

Read this before changing the Fides compiler. It holds working rules and
commands only. For where the project stands, see
[docs/reference/status.md](docs/reference/status.md). Generated counts are in
[docs/reference/counts.md](docs/reference/counts.md), history is in
[docs/reference/changelog.md](docs/reference/changelog.md), and the map of
documents and modules is [INDEX.md](INDEX.md).

- **The compiler is self-hosted.** The primary compiler is `compiler/*.fd`
  (`fid`). The language is what `fid` accepts:
  [docs/reference/reference.md](docs/reference/reference.md).
- **The release compiler is built by `RELEASE=1 ./scripts/bootstrap.sh`.** It
  runs 3 stages and checks the fixpoint (stage 2 C == stage 3 C), giving
  `release/fid.exe`, which the installer ships. `fid` checks more than the
  Rust compiler: generics, borrows, safety annotations and borrowed strings
  ([language-guide.md](docs/reference/language-guide.md#where-fid-and-fidesc-differ)).
- **`src/*.rs` (`fidesc`) is frozen as a language implementation.** It runs
  the Rust test harness and supports the experimental cold-bootstrap proof;
  normal builds use pinned stage 0. Do not extend it. The Dec 5 cold-bootstrap
  repairs in its generated-C runtime and ownership lowering are intentional
  bug fixes, not renewed development.
- **On this dev machine the commit limit, not free RAM, is the build wall.**
  Compare `CommitLimit - CommittedBytes` before a build. `fid emit
  compiler/main.fd` peaks at about 2.7 GB of commit since Dec 25, when it
  began to free syntax trees and IR as it goes (5.4 GiB and 499 s on Dec 4),
  so do not run another large build beside it.
- **Build `fid` from the current tree before you self-compile the tree.** An
  older `fid` can reject it: for example, a fid from before the `unsafe { }`
  exemption for race-checked global reads fails with E082.

## Build and test

### Self-hosted compiler

```bash
# Release: 3 stages, fixpoint checked -> release/fid.exe
RELEASE=1 CC="zig cc" ./scripts/bootstrap.sh
#   Stage 0: STAGE0=<exe>, else release/stage0/fid(.exe) (scripts/stage0.sha256,
#   fetched by scripts/stage0-fetch.sh). bootstrap.sh does not fall back to
#   fidesc. The experimental cold proof is scripts/cold-bootstrap.sh: it reaches
#   stage 2 on Windows x64 with P_GC=1, but is slow and memory-hungry (2g.79).

# One stage (development, no fixpoint): build/selfhost/ C -> release/fid-dev(.exe)
./scripts/build-selfhost.sh
#   Splits the C into units (`fid split-c`) and compiles them at -O2.
#   Read its last line, e.g. "(16 units at -O2)" or
#   "(16 units: 10 at -O2, 6 below it ...)", before timing a build: a unit
#   that fails is retried alone, then at -O1 and -O0.
#   Tight memory: SPLIT_OPT=-O1 JOBS=1 (or SPLIT=16 JOBS=2).
#   Smoke test only: SPLIT=1 CC=tcc.
#   Scheduling lives in scripts/build-units.sh (FID_BUILD_MEM_MB,
#   FID_HEAVY_KB, FID_UNIT_MEM_MB, FID_BUILD_TIGHT).
#   Keep -g0 in the C flags: zig cc adds debug information by itself, and
#   clang then takes over 13 GB for a giant function instead of under 1 GB.
#   The scripts also run on the bash 3.2 of macOS: no "${A[@]}" of an array
#   that may be empty (write ${A[@]+"${A[@]}"}).
#   STAGE0=release/fid.exe is the fast path (an -O2 fid).
#   Windows: .gitattributes pins *.sh (Dec 21) and *.fd (Dec 27) to LF, so
#   a fresh clone is safe. A file checked out before that can still be CRLF
#   in the worktree, and bash then dies with `$'\r'` errors (seen in
#   stage0-check.sh and suite-all.sh). Convert such a file to LF before
#   building; its content is unchanged against the index.
#   Windows: bare `bash` here is WSL's (System32 comes before Git Bash on
#   PATH), and a WSL run dumps Windows-targeted C yet links it with
#   Ubuntu gcc — it dies at the link with undefined GetProcessTimes. Run
#   the build scripts with "C:\Program Files\Git\bin\bash.exe" (MINGW64;
#   there both the WinLibs gcc and zig cc link fine). tcc is not
#   installed, so the script's first choice is missing.

# Native, no C compiler: about 2.5-5 minutes (Dec 25, 150-300 s: docs/benchmarks.md)
# (scripts/native-fixpoint.sh BACKEND=pe: stage 2 == stage 3).
# --memory=low until BG521 is fixed: without it the parallel workers of the
# Windows x64 backend panic on a compiler-sized program (one worker: 97-116 s).
.\release\fid.exe emit compiler/main.fd --memory=low -o build/<dir>/fid.exe

.\release\fid.exe run      tests/bootstrap/hello.fd      # interpreter
.\release\fid.exe ccompile tests/bootstrap/hello.fd -o hello.exe   # needs a C compiler
.\release\fid.exe check    compiler/main.fd              # type/borrow/effect checks
.\release\fid.exe dump-c   compiler/main.fd > c2.c       # self-compile to C
```

### Tests and gates

```bash
./verify.sh                    # Rust harness: build + tests/bootstrap + baseline compare
./verify.sh --save             # save the baseline (only after intentional changes)
./verify-selfhost.sh           # tests/selfhost/*.fd on 3 backends
bash scripts/leak-check.sh     # tests/leaks: output + "every block was freed"
.\release\fid.exe test tests/bootstrap/<name>.fd
NATIVE=1 FID=release/fid.exe JOBS=4 bash scripts/cross-test.sh x86_64-windows
FID=release/fid.exe JOBS=4 bash scripts/cross-test.sh aarch64-linux   # C lane, qemu
NATIVE=1 FID=release/fid.exe JOBS=4 bash scripts/cross-test.sh riscv64-linux
bash scripts/nattools-gates.sh # machine-layer gates (tests/nattools)
bash scripts/miscompile-gate.sh --run   # every fixed miscompile names a passing test
python3 scripts/diag-coverage.py         # every diagnostic: a test, a Fix line, a code
python3 scripts/enc-oracle.py --fid release/fid.exe   # encoders vs clang
bash scripts/rules-smt.sh release/fid.exe             # rewrite rules proved by z3
NATIVE=1 bash scripts/pass-matrix.sh aarch64-linux    # each pass off: same results
python3 scripts/counts.py --write docs/reference/counts.md
python3 scripts/roadmap-check.py
python3 scripts/docs-check.py             # tracked Markdown: UTF-8 + local links
python3 scripts/feature-tables.py --check --report   # positioning tables match features.json
python3 scripts/builtin-coverage.py       # no new silent/unhandled interpreter builtin
python3 scripts/stdlib-lint-gate.py       # stdlib lint ratchet: quadratic/unused counts vs scripts/stdlib-lint-baseline.txt (nightly VF15 job)
```

The suite's reference (`fid run` of FID) is a **C-built** `fid` when a
release is judged. An emit-built one gives the same verdicts on the task
tests (FC74, Dec 30), but the order of many panic traces on stderr is not
stable under it (BG525): compare full stderr only with a C-built one.

### Targets

```bash
.\release\fid.exe emit <f.fd> -o out.exe                     # Windows x64, pe_ir (default)
.\release\fid.exe emit <f.fd> --nat -o out.exe               # Windows x64, machine layer
.\release\fid.exe emit <f.fd> --target x86_64-linux -o out   # also aarch64-linux, riscv64-linux
.\release\fid.exe ccompile <f.fd> --target aarch64-linux -o out   # through C, zig cc
.\release\fid.exe ccompile <f.fd> --target wasm32-wasi -o out.wasm
```

Machine-layer checks:
- `FID_VERIFY=1` runs the IR verifier and the register-allocation checker.
- `FID_NAT_DUMP=<fn>` prints a function's machine IR.
- Every pass can be switched off: `FID_NAT_OFF=`, `FID_PE_OFF=`,
  `FID_IROPT_OFF=` and `FID_IROPT_ON=`. The full list is in
  [docs/verification/kill-switches.md](docs/verification/kill-switches.md),
  and the design is in
  [docs/reference/machine-layer.md](docs/reference/machine-layer.md).
- The C path (`ccompile`, `dump-c`) runs the validated IR optimizer by default;
  `--no-iropt` or `FID_C_IROPT=0` restores the old pipeline for A/B comparison.

### Other commands

```bash
.\release\fid.exe lint <f.fd> [--perf]          # unused code, unwrap(), quadratic loops
.\release\fid.exe explain <f.fd> [--alloc]      # checks removed/kept; allocation sites
.\release\fid.exe audit <f.fd>                  # unsafe code a program reaches
.\release\fid.exe run <f.fd> --leaks            # also --checked-alloc
.\release\fid.exe debug <f.fd>                  # debugger; `fid replay` for --record traces
.\release\fid.exe fmt <f.fd> [--check|-w]       # FID_FMT_WIDTH=0 turns the width rule off
./target/release/fidesc dump-ir|dump-pir|dump-c|codegen <f.fd>   # frozen compiler's stages
cd installer && makensis fides.nsi              # Windows installer (release.yml on v* tags)
```

## Build directories

- **`release/`**: `fid.exe` from the release bootstrap and `fid-dev.exe` from
  one stage. It is gitignored, and other sessions rebuild it. Check which
  stage 0 built a binary (`release/fid-dev.log`, `.cc.log`) before you trust
  or time it.
- **`target/`**: the Rust compiler build (gitignored).
- **`build/`**: scratch builds (gitignored). Agents build in their own folder
  there or in their scratchpad (`CARGO_TARGET_DIR`). Never commit a build
  directory.
- **Generated, not tracked:**
  - `docs/stdlib/<module>.md` and `docs/compiler/`, produced by
    `scripts/stdlib-docs.sh`;
  - `docs/reference/counts.md`, generated but tracked: regenerate it, never
    edit it by hand.
  - `docs/archive/` is history: do not update it.

## High-risk files

Run the gates that cover a file after editing it.

| File | Risk | Why |
|------|------|-----|
| `compiler/nat_ir.fd`, `nat_enc.fd` | HIGH | The machine IR, register allocator and encoders of the Linux targets and `--nat`. Check with `FID_VERIFY=1`, enc-oracle and pass-matrix. |
| `compiler/pe_ir*.fd` | HIGH | The default Windows backend: machine code, imports and the PE writer. One wrong byte gives a corrupt .exe. |
| `compiler/lower.fd` | HIGH | AST to SSA IR, and ownership ([Known traps](#known-traps) 23-25). Affects every backend. |
| `compiler/codegen_c.fd` | HIGH | IR to C99: ABI casts, struct offsets, the C runtime. |
| `compiler/iropt.fd`, `iropt_me.fd`, `ssa.fd`, `rules.fd`, `egraph.fd` | HIGH | The optimizer. A wrong transform silently corrupts output. Rules are proved by `rules-smt.sh`. |
| `compiler/typechecker.fd`, `borrowck.fd`, `escape.fd` | MEDIUM | A wrong rejection breaks code; a wrong acceptance is a silent miscompile. |
| `compiler/interp.fd` | MEDIUM | The reference oracle for `fid run`. If it is wrong, every backend "matches" a wrong result. |
| `stdlib/core.fd` | MEDIUM | Merged into every program. String, Vec and Box layouts (trap 25). |
| `stdlib/pe_runtime/*.fd` | MEDIUM | Runtime of pe_ir executables. Builtin `p_X` runs `pert_X`, and `pert_c_<C name>` overrides a C function. `data.fd` and `tensor.fd` are also merged into nat_ir builds. A type error here breaks those builds. |
| `stdlib/linux_runtime/*.fd` | MEDIUM | Runtime of the machine layer: Linux system calls, plus `win.fd` for `--nat` Windows. |
| `src/*.rs` | frozen | Do not edit. `pe.rs`, `elf64.rs`, `regalloc.rs` and `peephole.rs` were byte-level critical when the frozen compiler was live. |

## Known traps

Do not re-introduce these. Fixed history is in
[known-bugs.md](docs/reference/known-bugs.md) and the
[changelog](docs/reference/changelog.md); the numbers are kept so other
documents can refer to them.

2. **Nondeterministic self-hosted checks.** Regenerating the C from identical
   input has, rarely, failed with different type or borrow errors from run to
   run. Retry once before you assume a regression.
4. **`Vec` argument ABI at `cast_arg`** (`codegen_c.fd`). When a
   `Ptr(inner)` value is passed to a Generic or Opaque parameter of exactly
   that inner type, emit `*(void**)` to load the handle. Do it only when the
   pointee type equals the destination type: a broader version dereferenced
   `str` and corrupted `Parser_new`.
8. **No leftover debug prints** in the compiler or the generated code.
14. **Slow paths that look harmless.**
    - The C runtime prints through `fwrite`, never `printf`: stdout is
      unbuffered, so `printf` writes one byte at a time on Windows.
    - Look up instructions, functions and strings with `inst_at`,
      `fn_index` and `str_index`, never with a list scan. Parameters take
      value ids without instructions, so `id == index` does not hold.
    - Code that replaces `module.functions` must `HashMap_clear(module.fn_index)`.
15. **No per-call bookkeeping in generated C.** No `p_call_stack_push`/`pop`
    and no recursion counter. Traces come from the machine stack, and stack
    overflow from the guard page. Line tracing is written only with `-g`.
    `zig cc` off Windows needs `-lunwind`.
16. **One `Vec` implementation.** Every native `p_vec_*` runs core's `Vec_*`
    (`pe_runtime_alias` in `ir.fd`). Do not add a backend stub with its own
    semantics. The C runtime's `PVec` shares core's layout.
    `test_vec_builtins.fd` checks that every backend agrees.
17. **The counted-loop analysis lives in `compiler/checks.fd`.** If
    `codegen_c.fd` imports `pe_ir`, the C of every program doubles.
18. **Test a runtime `str` for null with `(s as i64) == 0`.** On a `str`,
    `s == 0` is a text comparison.
19. **fidesc bakes `stdlib/core.fd` in** (`include_str!`). Rebuild it after
    you edit core. `fid` reads core at run time.
20. **The debug allocator** (`P_LEAKS`, `P_CHECKED_ALLOC` in `codegen_c.fd`)
    renames the block allocator with `#define`. Code that must call the real
    allocator stays between those defines.
21. **A plain string is not a headered one.** A headered string has
    `P_STR_MAGIC` at `s - 16` and a plausible length at `s - 8`
    (`p_str_len_word` checks both). Checking the magic alone freed the wrong
    block.
22. **The C runtime frees with the allocator it allocated with.** Strings
    from `p_malloc` go back through `p_free`, never `free()`.
23. **Ownership is one rule** (proposal 0004, `LOWER_RC` in `lower.fd`).
    - A variable owns its value and drops it at scope end. Reading borrows.
    - Keeping a value takes an owner (`Lowerer_rc_own_value`).
      Temporaries are dropped at the end of their statement. Parameters
      are borrowed.
    - Copy-on-write and the auto-drop passes are retired: bringing either
      back frees values twice.
    - Never store a str, Vec or map except through these helpers.
    - A value cast to `i64` is the raw word's to free by hand.
24. **Field addresses come from a pointer typed as the struct.** Bit-cast
    to `Ptr(Struct)` first. Field word offsets come from the layout's
    `offset`, because an enum field is `(1 + payload)` words.
25. **Layouts (proposal 0004).**
    - A heap string is `[P_STR_RC + count][len]` bytes NUL; a literal is
      `[P_STR_STATIC][len]`.
    - A Vec header is 40 bytes `{data, len, cap, code, tid}`, a HashMap 56.
      Every creator builds the full header.
    - Free Vec buffers with `vec_buf_free` and boxes with `vec_box_free`,
      never `p_free`.
    - Element codes of 16 and up are structs held inline (`vec_ld`,
      `Vec_push_mem`).
    - A Box is `[P_BOX_RC + owners]` followed by what it holds.
    - The HashMap types word has the `HM_HASHED` bit.
    - `p_file_read`, `p_getenv`, `p_argv`, `p_read_line` and
      `p_read_stdin` are raw `i64` (0 on failure). Use `read_file`,
      `env_var`, `arg_at`, `read_line` and `read_stdin` (Option), or
      `p_str_take`.
26. **Other sessions edit the tree while you build.** Build from a snapshot
    of `compiler/`, `stdlib/` and `scripts/` when files may change, or the
    stage-3 C differs only because a file changed between stages.
27. **Two lowering facts other code relies on.**
    - A struct literal's lowering type stays `i64` unless the struct is
      generic.
    - A function parameter has no instruction: its type is in
      `func.params`, not `IrFunction_get_meta`.
28. **`wsl.exe` exists on every Windows.** Test it with `wsl.exe -e sh -c
    'echo wsl-ok'` before a gate relies on it. Paths written to `fid serve`
    on stdin need `cygpath -m`.
29. **`scripts/build-selfhost.sh` runs under `set -u`.** Every variable must
    exist on every path, and a retry compiles with the first build's flags.
    Run the script to its end before committing a change to it.
30. **A CF32 mark is read by the parameter's index in the source**
    (`checks.fd` `ct_source_param`). The lowered IR puts the result pointer
    and the environment first.
31. **A runtime builtin that core also defines as a Fides function**
    (`p_mem_copy`) gets its arguments with the `__env` word first: read the
    last N.
32. **A runtime function that a pe_ir stub calls by label is kept by three
    hand-written lists**, and by nothing else: the predicate in `reach.fd`
    and the same one in `main.fd` (`pert_panic_tail` is on that line) and
    the roots of `IrModule_dead_function_elimination` (`ir.fd`). A new one
    missing there is never lowered, the stub's
    `HashMap_contains(self.func_labels, ...)` is false, and the build
    succeeds with the call silently left out (the first two tries of BG524).

## Never do these

1. **Never** run `git stash`, `git checkout -- <file>`, `git reset --hard` or
   `git clean`, or any command that discards or hides uncommitted work. To
   see a baseline, use `git diff`, `git show HEAD:<path>` or a separate
   `git worktree`.
2. **Never** force-push, rewrite history or delete branches without the
   user's explicit confirmation for that action.
3. **Never** delete files you did not create, run `rm -rf` on project
   directories, or run other destructive commands, without describing them
   and waiting for approval.

These rules apply to every session and agent, with no exceptions.

## Conventions

- **Compiler errors** are collected and returned (`Result<_, Vec<String>>` in
  Rust; error lists in fid). User-facing errors never panic. Each message has
  a code and a Fix line ([error-codes.md](docs/reference/error-codes.md),
  `scripts/diag-coverage.py`).
- **Tests.** Name them `tests/bootstrap/test_<feature>.fd`; must-fail tests
  are `*_fail.fd` with an `// expect-error` line. Conformance tests, one per
  rule, go in `tests/conformance/`. A new bug repro goes in `tests/verify/`.
- **Language changes** start as a proposal in `docs/proposals/`.
- **Status and numbers** are written in status.md or generated into
  counts.md, never copied into other documents.

## When tests break

1. Find what regressed: the gate's output, or `./verify.sh` for the Rust
   harness.
2. Bisect the layer with the stage dumps: `fid dump-ir`, `dump-mir`,
   `dump-c`, `FID_NAT_DUMP`, and the `*_OFF` switches, one pass at a time
   (`scripts/pass-pairs.py`, `scripts/miscompile-triage.py`).
3. Check whether the old output was wrong. A test that passed for the wrong
   reason gets its expected output fixed.
4. Make the smallest fix: one change, one test. Gate a large change behind a
   switch and test both ways.

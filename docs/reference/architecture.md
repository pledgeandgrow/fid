# Compiler architecture

How `fid`, the self-hosted compiler in `compiler/*.fd`, turns a `.fd` file
into a running program: the pipeline, the IR, the backends and the
compile-time machinery around them. This is the one page for the pipeline;
each stage's own page is linked from its section.

- Module, line and test counts: [counts.md](counts.md) (generated).
- What works today on each backend, test results, the release:
  [status.md](status.md).
- Building `fid` itself (bootstrap stages, fixpoint, build scripts):
  [selfhost.md](selfhost.md).
- The language `fid` accepts: [reference.md](reference.md).

The Rust compiler in `src/*.rs` (`fidesc`) is frozen and runs the Rust test
harness. Normal builds require a pinned self-hosted stage 0; `bootstrap.sh`
does not fall back to `fidesc`. The separate `scripts/cold-bootstrap.sh` is an
experimental Windows x64 provenance proof, not the normal build path. `fidesc`
checks less than `fid` and has its own, older pipeline (the retired PIR path);
nothing on this page describes it.

## Why its own toolchain

No LLVM: the compiler keeps the language's facts (ownership, effects,
reference rules, ranges) all the way to machine code, and owns every pass
it runs. The native paths (pe_ir, the machine layer, WASM) need no
assembler, linker or C compiler: they write the executable bytes
themselves. The C path is the portable one and needs a C compiler (`CC`,
`zig cc`, gcc, clang, cl or tcc).

## Pipeline

```text
source .fd
  │ lexer.fd, token.fd ............ tokens
  │ parser.fd, ast.fd ............. AST
  │ compiler.fd ................... core + runtime, imports, merge
  │ AST passes .................... @cfg, derives, layer/model, comptime gen,
  │                                 turbofish (comptime_eval.fd, mono.fd)
  │ typechecker.fd ................ types, generics, effects, capabilities,
  │                                 safety annotations, races
  │ escape.fd, secrecy.fd ......... second-class references, @secret flow
  │ borrowck.fd ................... borrow rules (--borrowck=on|warn|off)
  │ cowcheck.fd ................... optional copy report (FIDES_COW_CHECK=1)
  │ comptime_eval.fd, mono.fd ..... comptime substitution, monomorphization
  │ reach.fd, lower.fd, ir.fd ..... SSA IR with ownership (proposal 0004)
  │ lockcheck.fd .................. lock-order cycles are errors
  ├─ run ............ interp.fd (IR interpreter)
  ├─ ccompile ....... codegen_c.fd → C compiler            (mid-end opt-in)
  ├─ emit (Windows) . iropt.fd → pe_ir*.fd → PE
  ├─ emit --target *-linux|*-macos, --nat, Cortex-M
  │                 iropt.fd → rules.fd → egraph.fd → machine layer
  └─ wasm ........... iropt.fd (wasm defaults) → wasm.fd → WASI module
```

`compiler/main.fd` parses the command line (its command table is
`cli.fd`) and dispatches; `compiler/compiler.fd`
`build_program_with_path_borrowck` is the front end every command shares,
`lower_to_ir_module_with_path` adds lowering.

### Front end

1. **Core and runtime.** `stdlib/core.fd` is read at every build (it is an
   input like any other; `fidesc` embeds it). A native build first merges
   its runtime into core: `stdlib/pe_runtime/` for pe_ir,
   `stdlib/linux_runtime/` plus pe_runtime's `data.fd` and `tensor.fd` for
   the machine layer. The parsed core+runtime is cached as a binary AST
   artifact (ast_ser.fd, CS2), and the checked-library stamp (D9) skips
   checking core's bodies once a core version checked clean
   (`FIDES_CHECK_CORE=1`: check them).
2. **Lex and parse** the program with core's type names known.
3. **Imports.** `use x;` finds `x.fd` or `x/mod.fd` beside the program,
   in an installed pact (`ark_modules/`), then in the stdlib
   (`$FID_HOME/stdlib`, `<exe dir>/stdlib`, `<exe dir>/../stdlib`);
   `use compiler::x;` reads `compiler/x.fd`. Imports are transitive, a
   cycle is an error, and a `use` of a C header beside the program imports
   generated bindings (cparser.fd, LG15). Modules are merged into one
   program (the user's definitions win). The import cache (CB1) and
   `FID_PAR=N` parallel lexing/parsing ([compiler-internals.md](compiler-internals.md))
   speed this up without changing the result.
4. **AST passes:** the `@cfg` filter, derives, `layer`/`model` desugaring,
   `comptime gen` and comptime expansion, turbofish resolution.
5. **Checks**, each stopping the build with its errors:
   typechecker.fd (types, generics and bounds, effects, capabilities,
   safety annotations, the race check, specialization ties:
   [specialization.md](specialization.md)), escape.fd
   ([memory-model.md](memory-model.md)), secrecy.fd (only when the program
   uses `@secret`), borrowck.fd ([borrowchecker.md](borrowchecker.md)).
   `fid check` stops here; `fid lint` adds its warnings.
6. **Comptime substitution and monomorphization** (comptime_eval.fd,
   mono.fd): generic functions get one instance per type list; instances
   whose code is the same share one body. `FID_MONO_FULL=1` /
   `FID_CT_FULL=1` turn off the skipping of functions these passes cannot
   change (output identical; for comparison).
7. **Lowering** (lower.fd → ir.fd). Every dup, drop and move of the
   ownership rule is inserted here ([memory-model.md](memory-model.md)).
   `emit`, and the C path by default, lower only what reach.fd finds
   reachable (`FID_LOWER_ALL=1`, `FID_C_REACH=0`: everything). lockcheck.fd
   then rejects lock-order cycles across the call graph.

### The IR (`compiler/ir.fd`)

- `IrModule`: `functions` (`IrFunctionEntry {name, func}`), extern
  functions, globals, C callbacks; `fn_index` and `str_index` look names up
  (never scan the list; code that replaces `module.functions` wholesale
  must clear `fn_index`).
- `IrFunction`: parameters (`params`, which take value ids without
  instructions), `insts`, `blocks`, `effects: EffectSet` (Alloc, IO, Net,
  Spawn, Diverge, Read, Write, ...) and flags (`is_crashfree`,
  `is_no_alloc`, `is_constant_time`, `internal_conv`, ...).
- `Inst` includes `Call(name, args, ret, effects)`, `CallPtr`, `DynCall`,
  `MakeDyn`, `ConstFnRef`, constants, `Load`/`Store`, `Alloca`,
  `GlobalAddr`, `Jump`/`Branch` and `Return`. Blocks carry no arguments:
  ssa.fd's phis exist only inside the mid-end and go back to slots before
  any backend reads the IR.

Every value is an instruction id and is defined once, so "the definition
of v" is `IrFunction_get_inst(f, v)` (or `inst_at`). A function's
parameters have no instruction: their types are in `func.params`.
`fid ir` / `dump-ir` print the IR; `fid opt` prints it after the IR
optimizer; `fid verify` and `FID_VERIFY=1` run irverify.fd on it.

### The IR optimizer

iropt.fd, iropt_me.fd and ssa.fd, then rules.fd and egraph.fd on the
machine layer: [optimization.md](optimization.md) owns them (passes,
defaults, switches, the facts they use). The C path leaves the mid-end off
by default and lets the C compiler optimize; `ccompile --iropt`,
`dump-c --iropt`, `FID_C_IROPT=1` or `--fid-opt aggressive` runs the same
pass manager before C generation. checks.fd's range and counted-loop
analysis, which removes bounds and overflow checks it proves cannot fail,
runs on every compiled path.

## Backends

| Command | Path |
|---|---|
| `run` | interp.fd: the IR interpreter over a simulated byte memory; green_thread.fd interleaves tasks ([interp-tasks.md](tasks.md)), tensor.fd holds tensor values. `run --leaks` / `--checked-alloc` run the program through C with the debug allocator |
| `ccompile`, `dump-c`, `split-c` | codegen_c.fd: IR to C99 with an embedded C runtime, then a C compiler; `--target <arch>-<os>` cross-compiles through `zig cc` ([cross-compilation.md](cross-compilation.md)). `split-c` (csplit.fd) cuts the C into units compiled in parallel |
| `emit` / `build` on a Windows host (default) | pe_ir.fd, pe_ir_enc.fd, pe_ir_stubs.fd: machine code and a PE32+ file straight from the IR, the runtime merged from `stdlib/pe_runtime/` |
| `emit --target x86_64-linux \| aarch64-linux \| riscv64-linux \| *-macos`, `--nat`, Cortex-M | the machine layer (mir.fd, nat_ir.fd, nat_enc.fd and the nat_* modules): ELF, Mach-O, or a PE for `--nat` Windows ([machine-layer.md](machine-layer.md)); `--elf` is `--target x86_64-linux` |
| `build` on Linux / macOS, no `--target` | the machine layer for the host; a program it rejects goes on through C; `--via-c` or `FIDES_BUILD_VIA_C=1` takes C directly |
| `emit --bare` (= `--boot`), `emit --uefi` | pe_ir's bootable image (Multiboot, loaded at 0x100000 unless `--load <address>`) / a UEFI application ([uefi.md](uefi.md)); no stdlib |
| `wasm` | wasm.fd: a WASI preview 1 module ([wasi.md](cross-compilation.md)) |
| `gpu` | gpu.fd: SPIR-V / PTX for integer kernels (experimental) |
| `build-x86` | Compatibility alias for `emit --target x86_64-linux`; the old x86.fd/elf64.fd/linker.fd path is no longer imported |
| `codegen`, `disasm`, `dump-mir` | print the machine layer's code (disasm.fd also reads `.exe` files) |

Executable and object files are written by image_writer.fd (ELF, PE/COFF,
Mach-O; [image-writer.md](image-writer.md)); debug info by nat_dwarf.fd
(DWARF) and pdb.fd (PDB, `emit -g`). `asm!` templates are encoded by
asm_x86.fd (x86-64, shared by pe_ir and the machine layer) and nat_asm.fd
(AArch64, RISC-V).

### Runtimes

| Path | Runtime |
|---|---|
| C | the C runtime embedded in codegen_c.fd, plus core |
| pe_ir | `stdlib/pe_runtime/*.fd`: builtin `p_X` / `__X` run `pert_X` |
| machine layer | `stdlib/linux_runtime/*.fd` (system calls; `win.fd` over kernel32/ws2_32 for `--nat`; `darwin.fd` for macOS) |
| interpreter | interp.fd's own builtins |

Every backend's `p_vec_*` runs core's `Vec_*` (`pe_runtime_alias` in
ir.fd): there is one `Vec` implementation. Layouts of strings, Vecs, maps
and Boxes: [memory-model.md](memory-model.md) and [the str ABI](memory-model.md#the-str-abi-one-word).

## Module map

All modules of `compiler/`, grouped by stage.

| Stage | Modules |
|---|---|
| Driver | main.fd (commands), cli.fd (command table), compiler.fd (front end), build_info.fd (`fid version`) |
| Front end | token.fd, lexer.fd, parser.fd, ast.fd, flat_ast.fd (`fid ast`), comptime_eval.fd, cparser.fd (C headers) |
| Checks | typechecker.fd, escape.fd, secrecy.fd, borrowck.fd, cowcheck.fd, lockcheck.fd, mono.fd |
| IR | reach.fd, reach_graph.fd (the one reachability walk, OM110), lower.fd, ir.fd, irverify.fd, checks.fd (range facts, CFG / dominators / loops) |
| IR optimizer | iropt.fd, iropt_me.fd, ssa.fd, rules.fd, egraph.fd, tv.fd (`--validate`), pgo.fd (profiles) |
| Interpreter | interp.fd, green_thread.fd, tensor.fd, debugger.fd (`fid debug`) |
| C | codegen_c.fd, csplit.fd |
| pe_ir | pe_ir.fd, pe_ir_enc.fd, pe_ir_stubs.fd |
| Machine layer | mir.fd, nat_ir.fd, nat_enc.fd, nat_sel_eval.fd, nat_asm.fd, nat_dwarf.fd, nat_obj.fd, nat_thumb.fd (Cortex-M) |
| Shared native | asm_x86.fd, image_writer.fd, disasm.fd, pdb.fd |
| Other backends | wasm.fd, gpu.fd, x86.fd, elf64.fd, linker.fd |
| Caches | inc.fd (build cache, compiler identity), ast_ser.fd, ir_ser.fd |
| Tools | fmt.fd, lsp.fd, json.fd, scribe.fd (`fid doc`), veil.fd, ark.fd |

`tools/ark.fd`, `tools/scribe.fd` and `tools/veil.fd` are `fn main`
wrappers over the modules of the same name. The Nov 9 per-module audits
are archived in [docs/archive/file-analysis/](../archive/file-analysis/).

## Compile time

What `fid` reuses or runs in parallel so a build is faster. None of it is
allowed to change the output, and each mechanism has a switch to compare
against the slow path; known current exceptions are called out below.
Front-end and mid-end speed (parallel imports, mono and comptime
skipping) are in [compiler-internals.md](compiler-internals.md); the build cache,
the import cache, `ccompile --inc` and `fid serve` in
[incremental.md](incremental.md). The IR optimizer's per-function memo
(`FID_IROCACHE`) is in [optimization.md](optimization.md).

### The machine layer's per-function cache

`fid emit` on the machine layer (nat_ir.fd, section "CS6") keeps each
function's bytes, fixups by name and debug rows in a cache file; a later
build replays a function whose key matches instead of compiling it. The
on-disk cache is designed and gated so a replayed image is byte for byte the
image a build without the cache makes. The separate in-memory `fid serve`
path is not there yet: its second memory-cache image differed in the Dec 5
check (see [incremental.md](incremental.md)). pe_ir has its own cache,
`<output>.fides-fncache.pe` (tests/nattools/pe_fncache_check.sh).

Where it is (`nc_path_pick`):

| Setting | Cache |
|---|---|
| `FID_FNCACHE=<file>` | that file |
| `FID_FNCACHE=mem`, or `fid serve` | this process's memory |
| `FID_FNCACHE=0`/`off`/`no`/`none`/`false`, `--no-cache`, `--no-fncache`, `FIDES_NO_CACHE=1` | none |
| an object file, `--stats`, `--remarks`, `dump-mir`, `FID_NAT_DUMP`, `FID_VERIFY` | none unless `FID_FNCACHE` asks |
| otherwise | `<output>.fides-fncache` beside the `-o` output |

An entry is used when the file's salt and the function's key match. The
salt (`nc_cfg_salt`, `nc_mod_salt`) holds the target, `--cpu`, the pass
switches, `--size`, line tables on or off, the library-facts file, the
compiler itself (`inc_compiler_hash`), the `--profile-use` profile and the
module's struct layouts, globals, externs and trait tables. The key
(`nc_key_of`, `nc_fn_hash`) is the function's IR with its source lines, so
a function an edit moves to other lines is compiled again.

A function's bytes also depend on its callees, so each entry records what
it took for granted (`nc_note_deps`): each callee's clobber mask (IPRA)
and struct-result convention, its own result convention, the functions
whose address it takes, the `ng_has_fn` / internal-convention answers in
its label log, and the tail-call escape summaries it read (MI28,
[tail calls](calling-conventions.md#6-tail-calls)). `nc_validate` keeps the entries whose
deps still hold; a callee compiled again is checked at the replay
(`nc_masks_hold`, `nc_ft_hold`), as is a RISC-V short call whose callee
moved out of reach. A failed assumption gives up that entry alone
(`nc_give_up_callers`) and the image is made again, replaying what earlier
attempts compiled (`g_nc_carry`): at most 8 attempts, then one with no
hits. `FID_NAT_OFF=ncnarrow`: the old transitive give-up.

`--stats` prints `[fncache]` lines (entries, hits, compiled, attempts,
stale callees). Checks: tests/nattools/machine_fncache_check.sh (miss/hit
identity per target, an edit compiles few functions and gives the
cache-off image), sp20_fncache_tail_check.sh, machine_batch7_check.sh,
nat_fncache_ct_check.sh, fncache_hit_order_check.sh,
scripts/repro-check.sh.

### Parallel code generation on the machine layer

`FID_NAT_PAR=N` runs MIR preparation and register allocation on N workers.
Without the function cache it also emits functions on those workers; with
the cache, misses are prepared in parallel but replay, capture and emission
stay serial. The image is the serial one byte for byte.

| `FID_NAT_PAR` | What runs |
|---|---|
| unset, empty | 4 workers (the default) |
| `0` | serial preparation and emission |
| `1` | the workers' code on the main thread |
| `2` .. `16` | that many threads |
| anything else | 4 threads |

Preparation uses dependency waves of cache misses whose earlier callees have
already been committed or replayed. Direct calls, closure target sets and
address dependencies are considered; cycles and forward references keep the
serial conservative behavior. Each worker owns its `NatGen`, MIR and
allocation buffers, diagnostics and local label space. Results and clobber
masks are committed at their original serial positions, and worker labels
are remapped there after any intervening cache replay. MIR dump modes and
the split-allocation unit hook keep serial preparation.

Without the cache, `ng_par_finish` makes the tail-call taint marks on the
main thread in placement order, splits emission jobs into chunks of about
equal size (`ng_par_chunks`) and gives each thread its own generator
(`ng_par_gen`). Workers emit into buffers of their own with every other
label unplaced. The main thread joins the buffers in placement order
(`ng_par_join`) and emits again in place a function whose bytes depend on
where it starts (`ng_par_redo`: an x86-64 loop head padded to 16 bytes, a
RISC-V short call). `--stats` prints one `[par]` line.

Rules for code a worker runs: it writes no module global (what one
function's preparation or emission keeps lives in `NatGen`); shared maps are
read-only after the wave starts; the only generator map emission writes is
`pl_keys`, fresh per job. tests/nattools/par_emit_globals.py checks the
first two rules statically (`--self-test` plants violations);
tests/nattools/fc8_par_alloc_check.sh compares 0/1/4-worker images with the
cache off, cold, warm and partially invalidated, including verified
splitting and block-parameter allocation (its `FC8_BENCH=1` mode times a
larger current-source fixture). tests/nattools/par_emit_check.sh compares
emission on every target; tests/bootstrap/test_par_gen_threads.fd checks the
ownership pattern on every backend.

## Checking the compiler's own output

- `FID_VERIFY=1`: irverify.fd after lowering and after each mid-end
  stage, the machine layer's allocation checker and selection evaluator.
- `--validate` (`FID_VALIDATE=1`): translation validation of the mid-end
  (tv.fd, [translation-validation.md](../verification/translation-validation.md)).
- `fid test-rules [--smt]`, `scripts/rules-smt.sh`: the rewrite rules on
  values and proved by z3. `scripts/enc-oracle.py`: the encoders against
  clang's assembler. `scripts/pass-matrix.sh`: each pass off, same results.
- Every pass switch (`FID_IROPT_OFF`/`ON`, `FID_NAT_OFF`/`ON`,
  `FID_PE_OFF`, `--no-pass=`):
  [kill-switches.md](../verification/kill-switches.md).
- [backend-checks.md](../verification/backend-checks.md) and
  [miscompile-log.md](../verification/miscompile-log.md) for what each
  check found.

## Conventions that bite

- **ASCII only in `compiler/*.fd`**: non-ASCII bytes have broken the
  fixpoint before.
- The compiler's `HashMap` is `i64 -> i64`: do not serialize strings or
  values through it; use typed `Vec`s.
- Runtime functions reached by name (`p_*`, `pe_*`, `pert_*`, `nat_*`,
  `__*`, the `Vec_*` stand-ins, callbacks, `Type_method` dyn targets) must
  be roots of every pass that removes or re-signatures functions
  (reach.fd, `ir_dfe_root`). Stand-ins for runtime aliases get an implicit
  null `__env` argument from the backends: never trim their signatures or
  mark them internal-convention.
- `@crashfree` and `@no-alloc` are trusted annotations: the emit path
  does not prove them.
- Test a runtime `str` for null with `(s as i64) == 0`; `s == 0` compares
  text.
- Field addresses come from a pointer typed as the struct (bit-cast an
  enum payload pointer first); field word offsets come from the layout's
  `offset`, not from adding up field sizes.
- A runtime builtin that core also defines as a Fides function receives
  the `__env` word first: read the last N arguments.
- AGENTS.md lists the high-risk files and the known traps in full.

## Where to start reading

1. `compiler/main.fd` `main` and the command table in `cli.fd`, then
   `compiler/compiler.fd` `build_program_with_path_borrowck`.
2. `compiler/ir.fd`: `IrModule`, `Inst`, `EffectSet`.
3. `compiler/iropt.fd` `iropt_native`: its pass order is the best
   overview of the mid-end.
4. `compiler/nat_ir.fd` `nat_generate_image` (IR → MIR → allocation →
   emission), with [machine-layer.md](machine-layer.md).

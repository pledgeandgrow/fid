# Fid Project Index

> Map of the repository: every directory and document, one line each.
> Where the project stands: [status.md](docs/reference/status.md). Generated
> file, line and test counts: [counts.md](docs/reference/counts.md). Working
> rules for the compiler: [AGENTS.md](AGENTS.md).
>
> The primary compiler is `compiler/*.fd` (`fid`, self-hosted; it defines the
> language: [reference.md](docs/reference/reference.md)). `src/*.rs`
> (`fidesc`) is the frozen Rust compiler: it runs the test harness and
> supports the experimental cold-bootstrap proof. Normal builds use stage 0.

---

## Table of Contents

- [Documentation (docs/)](#documentation-docs)
- [Root Files](#root-files)
- [Self-Hosted Compiler (compiler/) — PRIMARY](#self-hosted-compiler-compiler--primary)
- [Source — Compiler Core (src/) — BOOTSTRAP REFERENCE](#source--compiler-core-src--bootstrap-reference)
- [Source — Backends & Codegen (src/)](#source--backends--codegen-src)
- [Source — Object Formats & Linking (src/)](#source--object-formats--linking-src)
- [Source — Advanced / Experimental (src/)](#source--advanced--experimental-src)
- [Standard Library (stdlib/)](#standard-library-stdlib)
- [Tests (tests/)](#tests-tests)
- [Scripts (scripts/)](#scripts-scripts)
- [Examples (examples/)](#examples-examples)
- [Tools (tools/)](#tools-tools)
- [Benchmarks (bench/)](#benchmarks-bench)
- [Build Artifacts & Generated Files](#build-artifacts--generated-files)

---

## Documentation (docs/)

Read [AGENTS.md](AGENTS.md) and [architecture.md](docs/reference/architecture.md) first when working on the compiler.

### Project
| File | What it holds |
|------|---------------|
| [reference/status.md](docs/reference/status.md) | Where things stand: release, self-hosting, last test runs, CI, bugs, limits. |
| [reference/counts.md](docs/reference/counts.md) | Generated file, line, test and roadmap counts (`scripts/counts.py`). |
| [reference/changelog.md](docs/reference/changelog.md) | History, one section per release, newest first. |
| [benchmarks.md](docs/benchmarks.md) | What is measured, how to reproduce it, every result, losses included. |
| [perf/](docs/perf/) | Dated measurement reports behind in-flight roadmap goals (the AI numbers); historical evidence is in [archive/perf/](docs/archive/perf/). |
| [reference/features.md](docs/reference/features.md) | Feature support and implementation notes by area. Comparison tables are generated in `reference/positioning.md`. |
| [reference/platforms.md](docs/reference/platforms.md) | Platforms by tier: what runs where and how it is tested. |
| [reference/vision.md](docs/reference/vision.md) | Design principles, decisions and lessons. |
| [reference/positioning.md](docs/reference/positioning.md) | Fid against Rust, Zig, Go, C++ and others; adoption. |
| [reference/releases.md](docs/reference/releases.md) | Stability promise, releases, language-change rules, and how to cut a release. |
| [reference/stdlib-error-policy.md](docs/reference/stdlib-error-policy.md) | How stdlib functions signal failure: Option vs sentinel vs documented panic, raw-word handle contracts, and the cleanup order. |
| [roadmap/roadmap.md](docs/roadmap/roadmap.md) | Roadmap index: open goals per subject file, next free IDs. Finished goals are in [roadmap/done/](docs/roadmap/done/). |
| [roadmap/optional-roadmap.md](docs/roadmap/optional-roadmap.md) | The 50-language feature scan with verdicts; holds no goals — adopted items are promoted into the subject files. |
| [reference/goal-workflow.md](docs/reference/goal-workflow.md) | How a roadmap goal is worked and closed. |

### The language
| File | What it holds |
|------|---------------|
| [reference/reference.md](docs/reference/reference.md) | **The language reference**: what `fid` accepts, rule by rule, with the compiler function that enforces each (one conformance test per rule). |
| [reference/syntax.md](docs/reference/syntax.md) | Syntax cheat sheet, linking into the reference. |
| [reference/language-guide.md](docs/reference/language-guide.md) | Tutorial-style guide: types, ownership, effects; `fid` vs `fidesc`. |
| [reference/quickstart.md](docs/reference/quickstart.md) | Install and first program. |
| [reference/best-practices.md](docs/reference/best-practices.md) | Rules of thumb for writing Fid. |
| [reference/memory-model.md](docs/reference/memory-model.md) | Threads and atomics (proposal 0003); the `str` ABI. |
| [reference/borrowchecker.md](docs/reference/borrowchecker.md) | The borrow checker: NLL, two-phase borrows, borrows across calls. |
| [reference/safety-rules.md](docs/reference/safety-rules.md) | The 21 safety rules, each with its must-fail test; `unsafe` and the safe/fast contract. |
| [reference/error-codes.md](docs/reference/error-codes.md) | Every error code with an example and its Fix (`fid explain-error`). |
| [reference/tasks.md](docs/reference/tasks.md) | Tasks, structured concurrency, `timeout` blocks, tasks under `fid run`. |
| [reference/rc-cancel.md](docs/reference/rc-cancel.md) | Reference counts and cancellation. |
| [reference/runtime.md](docs/reference/runtime.md) | The runtime: limits, sandbox, reports, notes per backend. |
| [reference/specialization.md](docs/reference/specialization.md), [variadic-packs.md](docs/reference/variadic-packs.md), [comptime-splice.md](docs/reference/comptime-splice.md), [simd-annotation.md](docs/reference/simd-annotation.md), [tensor-parallel.md](docs/reference/tensor-parallel.md) | Single features. |

### The compiler
| File | What it holds |
|------|---------------|
| [reference/architecture.md](docs/reference/architecture.md) | **Start here**: the pipeline, every module, caches, parallel code generation. |
| [reference/selfhost.md](docs/reference/selfhost.md) | How the self-hosted build works: stages, stage 0, scripts, memory. |
| [reference/optimization.md](docs/reference/optimization.md) | Build modes, the optimizer passes, language facts, vectorization, stack locals. |
| [reference/machine-layer.md](docs/reference/machine-layer.md) | The machine layer (nat_ir): MIR, encoders, jump tables, RVC, post-allocation rules. |
| [reference/register-allocation.md](docs/reference/register-allocation.md) | Register allocators: linear scan, greedy, fast; splitting; argument and float registers. |
| [reference/calling-conventions.md](docs/reference/calling-conventions.md) | ABIs per backend, layouts, tail calls. |
| [reference/c-backend.md](docs/reference/c-backend.md) | The C backend: its type lattice (every IR type mapped to its C representation, storage and conversion rule, OM169) and the `ccompile` mode conflict matrix (OM203). |
| [reference/image-writer.md](docs/reference/image-writer.md) | ELF, PE/COFF and Mach-O writers; object files; `fid disasm`. |
| [reference/incremental.md](docs/reference/incremental.md) | Caches, `fid serve`, what names a build of `fid`. |
| [reference/memory-maturity-inventory.md](docs/reference/memory-maturity-inventory.md) | MM81/MM51/MM61/MM31/MM71 baseline: generated-C composition, serialization boundaries, incremental layers, IR ids, duplicate instances; ownership, costs, gaps. |
| [reference/compiler-inplace.md](docs/reference/compiler-inplace.md) | MM42 update-in-place optimizer edits: owned enum reads, payload replacement, metadata retention, speculative rollback and cache invalidation. |
| [reference/compiler-ir-ids.md](docs/reference/compiler-ir-ids.md) | MM32 compact IR identities: value/instruction/block/function/type scopes, ownership, invalidation, serialization exclusion and remaining sparse-metadata work. |
| [reference/compiler-serialization.md](docs/reference/compiler-serialization.md) | MM52 persistent-cache schema registry, common headers, poisoned readers, deterministic replay and remaining whole-artifact costs. |
| [reference/compiler-arenas.md](docs/reference/compiler-arenas.md) | MM22 compiler temporary arenas: marks, retained-result copies, ownership rules and phase boundaries. |
| [reference/compiler-speed.md](docs/reference/compiler-speed.md) | Compile time and parallel checking. |
| [reference/compiler-crash-reports.md](docs/reference/compiler-crash-reports.md) | `--crash-report`, `fid reduce`, `explain --stages`; the retired PIR path. |
| [reference/cross-compilation.md](docs/reference/cross-compilation.md) | Targets through C and native: Linux, macOS, WASI, Cortex-M. |
| [reference/netbsd-port.md](docs/reference/netbsd-port.md) | Unverified XT59–XT61 implementation design; not current platform support. |
| [reference/uefi.md](docs/reference/uefi.md), [tier-checks.md](docs/reference/tier-checks.md) | UEFI images; the tier-check scripts. |
| [reference/known-bugs.md](docs/reference/known-bugs.md) | Open known bugs and the traps developers must know. |
| [reference/testing.md](docs/reference/testing.md) | Test suites, how to run them, how to add a test; testing without mocks. |

### Tools
| File | What it holds |
|------|---------------|
| [reference/tool.md](docs/reference/tool.md) | Every `fid` command, and `ark`, `scribe`, `veil`. |
| [reference/ark.md](docs/reference/ark.md) | Packages: manifests, the pacts index, capabilities per pact. |
| [reference/internal-tools.md](docs/reference/internal-tools.md) | The project's own tools and gates. |
| [reference/c2fd.md](docs/reference/c2fd.md) | C99 to Fid translation. |
| [guides/jupyter.md](docs/guides/jupyter.md) | The Jupyter kernel. |
| [website.md](docs/website.md) | The project website (`tools/site.fd`). |

### Verification, security, proposals
| File | What it holds |
|------|---------------|
| [verification/README.md](docs/verification/README.md) | **Index of what is verified and how**, past runs. Pages: [semantics](docs/verification/semantics.md), [memory-safety-core](docs/verification/memory-safety-core.md), [translation-validation](docs/verification/translation-validation.md), [backend-checks](docs/verification/backend-checks.md), [kill-switches](docs/verification/kill-switches.md), [hidden-inputs](docs/verification/hidden-inputs.md), [miscompile-log](docs/verification/miscompile-log.md), [soak-http](docs/verification/soak-http.md), [signal-safety](docs/verification/signal-safety.md). |
| [verification/ev29-sandbox.md](docs/verification/ev29-sandbox.md) | The EV29 sandbox contract (linear memory, host-call table, range checks), its trust argument, the glue gate and the measured overhead. |
| [security/review-index.md](docs/security/review-index.md) | The package for an independent security review. |
| [security/security-roadmap.md](docs/security/security-roadmap.md), [safety-critical.md](docs/security/safety-critical.md) | Exploit classes and binary hardening; current qualification, information-flow, SBOM and constant-time status. |
| [proposals/](docs/proposals/) | Active language proposals and the template; implemented decision records are in [archive/proposals/](docs/archive/proposals/). |
| [reference/ml-determinism.md](docs/reference/ml-determinism.md), [ml-gradient-rules.md](docs/reference/ml-gradient-rules.md) | ML determinism and gradient rules. |
| [reference/pytorch-exporter.md](docs/reference/pytorch-exporter.md) | The PyTorch exporter (`fides-export`): install, `fides.export`, the wheel and its CI jobs. |
| [archive/perf/](docs/archive/perf/) | Historical performance evidence; new measurement output goes under `build/`. |

### Learning
| File | What it holds |
|------|---------------|
| [book/](docs/book/README.md) | The Fid Book: first program to a network service (code samples checked by `tests/book/check_book.py`). |
| [course/](docs/course/README.md) | University course: 13 weeks of notes and a lab per week. |
| [guides/](docs/guides/) | Coming from Rust, Go, Zig, C or Python; honest comparisons ([fides-vs-rust.md](docs/guides/fides-vs-rust.md), [fides-vs-zig.md](docs/guides/fides-vs-zig.md)); cookbook; debugging and profiling; fuzzing; C++ interop; FFI system dependencies; shared-library ABI; [for-ai-agents.md](docs/guides/for-ai-agents.md) — cheat-sheet for generating correct Fid. |
| [playground/](docs/playground/README.md) | The browser playground and its embed script. |
| [stdlib/README.md](docs/stdlib/README.md) | Curated index of the standard library ([coverage](docs/stdlib/coverage.md) is generated). |

### Generated and archived
- API pages generated by scribe are not tracked. `scripts/stdlib-docs.sh` writes `docs/stdlib/<module>.md`, and release.yml packs them as `fides-stdlib-docs.zip`. `fid doc <dir>` documents any directory, `compiler/` and `tools/` included.
- [archive/](docs/archive/) holds history, not updated: dated verification and performance runs, and the Nov 9 per-module audits (`archive/file-analysis/`).

---

## Root Files

| File | Description |
|------|-------------|
| [README.md](README.md) | Project overview, status, feature matrix, quick start. |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to build, test and send a change. |
| [SECURITY.md](SECURITY.md) | Reporting vulnerabilities privately; what counts as a security bug. |
| [SUPPORT.md](SUPPORT.md) | Where questions, bugs and contributions go. |
| [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) | Code of conduct (Contributor Covenant 2.1, shortened). |
| [LICENSE](LICENSE) | MIT licence. |
| [INDEX.md](INDEX.md) | This index. |
| [AGENTS.md](AGENTS.md) | **Working guide for AI assistants & humans** — build commands, high-risk files, known bugs, conventions. Read before editing. |
| [Cargo.toml](Cargo.toml) | Rust package manifest (`fidesc` v1.0.0). |
| [Cargo.lock](Cargo.lock) | Pinned dependency versions. |
| [verify.sh](verify.sh) | Full verification: build + test + compare to baseline. `--save` updates baseline, `--quick` is build-only. |
| [llms.txt](llms.txt) | Short digest of the project for language models; points at docs/reference/reference.md as the spec. |
| [remaining-goals.md](remaining-goals.md), [remaining-non-end-goals.md](remaining-non-end-goals.md) | Lists of the open and partly done roadmap goals with their source lines. The live files under [docs/roadmap/](docs/roadmap/) are the truth; these two go stale as soon as a roadmap changes. |
| [.gitignore](.gitignore) | Git ignore rules. |
| [.gitattributes](.gitattributes) | Pins `*.sh` and `*.fd` to LF in the worktree (bash and the compiler sources break on CRLF checkouts). |

---

## Self-Hosted Compiler (compiler/) — PRIMARY

The primary compiler: it compiles itself (status: [status.md](docs/reference/status.md);
line counts: [counts.md](docs/reference/counts.md); the pipeline:
[architecture.md](docs/reference/architecture.md)). The release build
(`RELEASE=1 scripts/bootstrap.sh` → `release/fid.exe`) is what the installer
ships as `fid.exe`. The Nov 9 per-module audits are archived in
`docs/archive/file-analysis/`.

| File | Description |
|------|-------------|
| **Driver** | |
| [main.fd](compiler/main.fd) | `fid` entry point: global flags, command dispatch (`run`, `ccompile`, `emit`/`build`, `check`, `fix`, `fmt`, `lint`, `test`, `fuzz`, `bench`, `lsp`, `serve`, `wasm`, `gpu`, `disasm`, `reduce`, `ir-fuzz`, `split-c`, `test-rules`, `debug`, `replay`, …), C compiler invocation, build cache, `--target` handling |
| [cli.fd](compiler/cli.fd) | The command table and command-line check: every command `fid` dispatches, its flags and usage |
| [compiler.fd](compiler/compiler.fd) | Pipeline: core and runtime merge, imports, AST passes, checks, lowering; backend entry points |
| [inc.fd](compiler/inc.fd) | Build stamps, `.fidcache` artifact store, checked-core stamp, in-memory IR cache |
| [csplit.fd](compiler/csplit.fd) | `fid split-c`: the compiler's C as a header plus n units (the -O2 release build) |
| [build_info.fd](compiler/build_info.fd) | Version stamp: `fid_version_base` "1.0.0", `fid version` prints `1.0.0+dev` on dev builds, release version written by `scripts/build-info.sh` |
| **Front end** | |
| [token.fd](compiler/token.fd) | Token kinds, raw-discriminant tags |
| [lexer.fd](compiler/lexer.fd) | Source → tokens (`5e3` still lexes as `5`, `e3`) |
| [parser.fd](compiler/parser.fd) | Tokens → AST: f-strings, turbofish, spawn/cancel scopes, `@secret` flag, `Vec<E..>` sequential-type markers |
| [ast.fd](compiler/ast.fd) | AST types and shared helpers |
| [ast_ser.fd](compiler/ast_ser.fd) | Binary AST codec ("FIDA" + hash): the checked stdlib/runtime artifact in `.fidcache` so later compiles skip lexing/parsing (CS2) |
| [ast_hash.fd](compiler/ast_hash.fd) | Semantic parsed-AST content hashing, excluding formatting and source-line metadata (EV26) |
| [sym.fd](compiler/sym.fd) | Optional process-lifetime canonical compiler symbol strings (MM1–MM10) |
| [ser_index.fd](compiler/ser_index.fd) | Bounded, lazy entry decoding for persistent compiler artifacts (MM53) |
| [semantic_cache.fd](compiler/semantic_cache.fd) | Opt-in parsed-AST identity reuse across exact transitive dependencies (EV26) |
| [comptime_eval.fd](compiler/comptime_eval.fd) | `comptime gen` and compile-time substitution |
| [mono.fd](compiler/mono.fd) | Turbofish resolution and monomorphization |
| **Checks** | |
| [typechecker.fd](compiler/typechecker.fd) | Types, effects, capabilities, safety annotations, generics (bounds, inference), `&str`/`@scoped`, `@linear`, `@send`, sandbox |
| [diagnostic.fd](compiler/diagnostic.fd) | Producer-supplied structured diagnostic codes and source locations (FC67) |
| [abilities.fd](compiler/abilities.fd) | Concrete declared abilities over `do`/`handle`: registry, typed operations, handlers and propagation (EV25) |
| [projection.fd](compiler/projection.fd) | Checked ephemeral projection declarations and explicit lowering plans; not yet connected to top-level parsing (EV7) |
| [multiframe.fd](compiler/multiframe.fd) | Narrow machine-neutral multi-frame error validation and explicit cleanup lowering (EV15) |
| [service.fd](compiler/service.fd) | Versioned unary service schemas and native Fides HTTP/JSON source generation (EV28) |
| [independent.fd](compiler/independent.fd) | Conservative structural verification for contextual `independent for` loops (EV30) |
| [shapecheck.fd](compiler/shapecheck.fd) | Compile-time tensor shape propagation, broadcasting and symbolic dimensions (AI60) |
| [autograd.fd](compiler/autograd.fd) | AST-level compile-time reverse-mode autodiff and checkpoint handling (AI68) |
| [dp_accounting.fd](compiler/dp_accounting.fd) | Annotated DP-SGD source rewriting and RDP accounting (AI61) |
| [comptime_budget.fd](compiler/comptime_budget.fd) | Deterministic logical-memory accounting for comptime evaluation (OM201) |
| [gas.fd](compiler/gas.fd) | Runtime gas-metering state shared by type checking and lowering (proposal 0015) |
| [escape.fd](compiler/escape.fd) | Restricted references: lifetime-tied views, no returns of local borrows or references sent to tasks |
| [secrecy.fd](compiler/secrecy.fd) | `@secret`/`@sensitive` information flow (runs only when a program uses them) |
| [borrowck.fd](compiler/borrowck.fd) | Borrow checker: NLL, field borrows, `for`-loop invalidation (`--borrowck=warn` prints nothing) |
| [cowcheck.fd](compiler/cowcheck.fd) | `FIDES_COW_CHECK=1` report; use/change walkers the ownership lowering uses |
| [lockcheck.fd](compiler/lockcheck.fd) | Lock-order analysis across the call graph (CA4): a held-lock cycle is a compile-time error |
| **IR and lowering** | |
| [lower.fd](compiler/lower.fd) | AST → SSA IR; inserts every ownership dup/drop/move (proposal 0004, `LOWER_*` switches) and lowers the experimental `Vec<E..>` variant-stream calls |
| [reach.fd](compiler/reach.fd) | Functions `emit` lowers: what main reaches, core and runtime, names in strings (`FID_LOWER_ALL=1` lowers everything) |
| [reach_graph.fd](compiler/reach_graph.fd) | The reachability walk that reach.fd, ir.fd and the C path share (OM110) |
| [prelib.fd](compiler/prelib.fd) | The precompiled standard library of `emit --quick`: its file, and linking from it |
| [ir.fd](compiler/ir.fd) | IR types and instructions, `fn_index`/`str_index`/`inst_at`, verify, reachability, dead-function removal |
| [checks.fd](compiler/checks.fd) | Drops proven checks: counted loops, integer ranges, `Vec::filled` bounds (C and native) |
| [irverify.fd](compiler/irverify.fd) | `FID_VERIFY=1`: operands defined, defined before use, dominance, jump targets |
| [ir_ser.fd](compiler/ir_ser.fd) | Binary codec for `IrFunction`: the per-function lowered-IR cache (CS4); names re-intern against the live module tables |
| **Mid-end** | |
| [iropt.fd](compiler/iropt.fd) | IR optimizer and pass manager: inline, gconst, fold, branchfacts, sccp, promote, devirt, dce, tailcall, gvn, licm (`FID_IROPT_OFF`/`ON`) |
| [iropt_me.fd](compiler/iropt_me.fd) | Restructuring passes and the alias query; on by default (`IME_DEFAULT_ON`: loops, sra, loadhoist, forward, matchfacts, inline2, unroll, version, ssa, ...), switch, ivsr, rotate and ipcp opt-in (`FID_IROPT_ON`) |
| [ssa.fd](compiler/ssa.fd) | SSA form inside the mid-end: mem2reg with merges, dead phis/stores, exit values of counted loops (ME3/ME15/ME23) |
| [rules.fd](compiler/rules.fd) | Rewrite rules as data (z3-proved), pure-call merging, `fid test-rules [--smt]` |
| [egraph.fd](compiler/egraph.fd) | E-graph rewriting and store-to-load forwarding of locals (nat_ir path) |
| [opt_semantics.fd](compiler/opt_semantics.fd) | Shared checked/wrapping/proven arithmetic-semantics lattice (OM123) |
| [opt_policy.fd](compiler/opt_policy.fd) | Target-independent inline, switch and C-pass policy (OM22/OM129) |
| [opt_range.fd](compiler/opt_range.fd) | Conservative integer-range lattice and propagation (OM143) |
| [opt_memory.fd](compiler/opt_memory.fd) | Target pointer, stack-alignment and linear-memory rules (OM187/OM192) |
| [opt_motion.fd](compiler/opt_motion.fd) | Conservative block-local store sinking (OM137) |
| [opt_vector.fd](compiler/opt_vector.fd) | Portable SIMD plans with explicit scalar fallbacks (OM191/OM193) |
| [opt_barriers.fd](compiler/opt_barriers.fd) | Shared security and panic-observability transform barriers (OM207/OM208/OM212) |
| [opt_ownership.fd](compiler/opt_ownership.fd) | Conservative interprocedural reference-count cancellation and local copy-on-write removal, run from lowering (OM160/OM161) |
| [region_batch.fd](compiler/region_batch.fd) | Exact-size allocation prefixes of a region share its first arena extent; the reservation only (OM163) |
| [alloc_reuse.fd](compiler/alloc_reuse.fd) | Same-shape reuse, only for a proved-dead, unique raw allocation (OM165) |
| [smallvec.fd](compiler/smallvec.fd) | The LF13 small-`Vec` representation, kept apart from the general containers (OM164) |
| [opt_cache.fd](compiler/opt_cache.fd) | Explicit, order-sensitive inputs of the optimized-artifact caches (OM197; a prototype no pipeline imports yet) |
| [opt_capability.fd](compiler/opt_capability.fd) | Conservative must-analysis of capabilities over an explicit CFG (OM206; a prototype no pipeline imports yet) |
| [opt_concurrency.fd](compiler/opt_concurrency.fd) | One explicit reordering policy for concurrency-aware optimization (OM209; a prototype no pipeline imports yet) |
| [opt_package.fd](compiler/opt_package.fd) | Versioned, typed cross-module optimization package metadata (OM219; a prototype no pipeline imports yet) |
| [opt_parallel.fd](compiler/opt_parallel.fd) | Deterministic merge of function results for parallel optimization (OM198; a prototype no pipeline imports yet) |
| [opt_speculation.fd](compiler/opt_speculation.fd) | Explicit speculative fast/fallback plans with saturating cost accounting (OM218; a prototype no pipeline imports yet) |
| [opt_task.fd](compiler/opt_task.fd) | Explicit task-frame layout from suspension-point liveness (OM210; a prototype no pipeline imports yet) |
| [ownership.fd](compiler/ownership.fd) | Executable ownership-transfer contract used by IR verification (OM156) |
| [tv.fd](compiler/tv.fd) | Translation validation of the mid-end (RL5/VF6): with `--validate`/`FID_VALIDATE=1` the pass manager checks each transform preserves semantics; `.tvp` test pairs in tests/verify/tv/ |
| **Back ends in use** | |
| [interp.fd](compiler/interp.fd) | IR interpreter (`fid run`) over a simulated byte memory, ~270 builtins |
| [codegen_c.fd](compiler/codegen_c.fd) | IR → C99 plus the embedded C runtime (`ccompile`, `dump-c`, `run --leaks`/`--checked-alloc`/`--mem`) |
| [pe_ir.fd](compiler/pe_ir.fd) | Default Windows backend: IR → x86-64 → PE32+ (`emit`/`build`); also `--bare`, `--boot`, `--uefi` and `--elf` |
| [pe_ir_enc.fd](compiler/pe_ir_enc.fd) | x86-64 encoder, imports, `.rdata`, PE writer for pe_ir |
| [pe_ir_stubs.fd](compiler/pe_ir_stubs.fd) | pe_ir's runtime hookup: stub generators, `pe_runtime_alias`, allocator, bare runtime, `asm!` encoder |
| [nat_ir.fd](compiler/nat_ir.fd) | Machine layer: MIR selection, linear-scan + greedy allocators, IPRA, live-range splitting, checker; AArch64/RISC-V/x86-64 Linux ELF, macOS Mach-O and `--nat` PE |
| [nat_enc.fd](compiler/nat_enc.fd) | Machine-layer encoders (A64, RV64, x64, Thumb-2), ELF with `.debug_line`, PE32+, Mach-O (`nat_macho`) |
| [enc_forms.fd](compiler/enc_forms.fd) | Dependency-free fixed instruction words shared by encoders and disassembly |
| [machine_meta.fd](compiler/machine_meta.fd) | Opt-in Windows machine-frame and call metadata sidecars (EV20) |
| [nat_cuda.fd](compiler/nat_cuda.fd) | Experimental CUDA/PTX source generation; external CUDA tooling and device execution are not supplied |
| [nat_opencl.fd](compiler/nat_opencl.fd) | Experimental OpenCL C/SPIR generation; requires an external OpenCL runtime/compiler |
| [nat_obj.fd](compiler/nat_obj.fd) | Image writers of the machine layer: ELF, PE for `--nat` Windows, Mach-O with its ad-hoc code signature |
| [nat_dwarf.fd](compiler/nat_dwarf.fd) | Debug sections of the machine layer: symbols, DWARF info/line/frame, `.eh_frame` |
| [nat_asm.fd](compiler/nat_asm.fd) | `asm!` on the machine-layer targets: AArch64 and RISC-V template encoder, thunks |
| [nat_sel_eval.fd](compiler/nat_sel_eval.fd) | `FID_VERIFY=1` evaluator of instruction selection |
| [nat_thumb.fd](compiler/nat_thumb.fd) | Cortex-M (ARMv7-M, Thumb-2) code generator over nat_enc's `t2_*`/`t_*` encoders (PL5) |
| [mir.fd](compiler/mir.fd) | The machine IR (MIR) nat_ir selects into (Cranelift VCode shape; MI1) |
| [image_writer.fd](compiler/image_writer.fd) | The one writer of executable/object files (TG13): sections, relocations, symbol tables for ELF, PE/COFF and Mach-O |
| [disasm.fd](compiler/disasm.fd) | `fid disasm`: disassembler for the machine layer's output on x86-64, AArch64, RV64; reads .fd through emit and PE/ELF executable files directly, excluding embedded non-code tables (TG5, FC97) |
| [sandbox_plan.fd](compiler/sandbox_plan.fd) | EV29: which `extern "C"` declarations of a file can run inside a linear-memory sandbox (`fid audit`), and the document `--sandbox-plan` writes for scripts/evolution_sandbox.py (format fides-sandbox-externs-v1). |
| [asm_x86.fd](compiler/asm_x86.fd) | x86-64 encoder of `asm!` templates shared by pe_ir and nat_ir |
| [pdb.fd](compiler/pdb.fd) | PDB (MSF 7.00) program databases for Windows images (DB3/N9): `fid emit -g` writes `<out>.pdb` on pe_ir and `--nat` |
| [pgo.fd](compiler/pgo.fd) | Profile-guided optimization (OP30): `fid run --profile out.prof` counts calls; `emit --profile-use` consumes it |
| [linker.fd](compiler/linker.fd) | Static ELF linker, used by the native `--elf` path (image_writer, nat_enc, pe_ir_enc) |
| [green_thread.fd](compiler/green_thread.fd) | Green-thread bookkeeping for the interpreter's `p_gt_*` |
| [tensor.fd](compiler/tensor.fd) | Tensor / KV-cache library used by the interpreter |
| [wasm.fd](compiler/wasm.fd) | IR → WebAssembly (`fid wasm`, `--wat`): valid WASI preview-1 modules, no C compiler; tasks switch stacks |
| [wasm_component.fd](compiler/wasm_component.fd) | Component Model binary primitives; not yet Canonical ABI adapters or component instantiation (XT33) |
| [gpu.fd](compiler/gpu.fd) | SPIR-V / PTX output (`fid gpu --target spirv\|ptx`) |
| [elf64.fd](compiler/elf64.fd) | AT&T assembler + ELF `.o` writer (`--elf` path and object output) |
| [x86.fd](compiler/x86.fd) | IR → stack-machine x86-64 (`build-x86`; MakeDyn/DynCall/TryUnwrap/asm emit a zero return — legacy path) |
| **Tools** | |
| [fmt.fd](compiler/fmt.fd) | `fid fmt` |
| [lsp.fd](compiler/lsp.fd) | `fid lsp`: JSON-RPC over stdio, diagnostics, completion, hover |
| [json.fd](compiler/json.fd) | JSON parse/dump (lsp, interpreter, `qualify`) |
| [cparser.fd](compiler/cparser.fd) | `fid parse-header`: C header → FFI bindings (`--link <lib>`) |
| [scribe.fd](compiler/scribe.fd) | `fid doc`/`fid scribe`: documentation generator |
| [veil.fd](compiler/veil.fd) | `fid veil`: coverage |
| [ark.fd](compiler/ark.fd) | `fid ark`: package manager (init, add, install, lock, workspaces) |
| [debugger.fd](compiler/debugger.fd) | `fid debug`: interactive IR debugger — breakpoints, stepping, `print`; `fid debug --dap` speaks the Debug Adapter Protocol (FC147) |
| **Retired PIR path — deleted from the tree** | |
| pir, opt, regalloc, peephole, codegen_x64/arm64/riscv, coff, macho, pe, arm64_enc, riscv_enc, runtime_linux/arm64/riscv, codegen | | removed; the native path is pe_ir (Windows) and nat_ir (ELF/Mach-O/`--nat`) |
| **Not reached from main.fd** | |
| [flat_ast.fd](compiler/flat_ast.fd) | Flat AST: `fid ast` and the REPL's `:ast` |

---

## Source — Compiler Core (src/) — BOOTSTRAP REFERENCE

> **Note:** The Rust source is the frozen `fidesc` implementation. Normal
> builds do not use it: they start from the pinned self-hosted stage 0. It
> still runs the Rust test harness (`fidesc test`), is shipped by the Windows
> installer as `fidesc.exe`, and is the starting point of the experimental
> cold-bootstrap proof. The tables below describe that frozen implementation's
> own older pipeline, not the self-hosted compiler in `compiler/*.fd`.

The front-end and middle-end pipeline: source → tokens → AST → types → IR.

| File | Description |
|------|-------------|
| [main.rs](src/main.rs) | CLI entry point, command dispatch, external tool invocation (cl.exe/zig link). |
| [token.rs](src/token.rs) | `TokenKind` enum — all Fid keywords and operators. |
| [lexer.rs](src/lexer.rs) | Tokenizer: source text → `Vec<Token>`. |
| [ast.rs](src/ast.rs) | AST node definitions: `Program`, `Func`, `Stmt`, `Expr`, `StructDef`, `EnumDef`, etc. |
| [parser.rs](src/parser.rs) | Recursive descent parser: `Vec<Token>` → `Program`. Error recovery + multiple error collection. |
| [typechecker.rs](src/typechecker.rs) | Type validation, regions, effects, capabilities, traits, lints, @constant_time, Rc/Arc. ⚠️ MEDIUM risk. |
| [borrowck.rs](src/borrowck.rs) | Borrow checker (Phases 1-6): `--borrowck=off\|warn\|on`, field-wise borrows, NLL. |
| [escape.rs](src/escape.rs) | Reference escape analysis — second-class references (session 29). |
| [secrecy.rs](src/secrecy.rs) | `@secret` information-flow check: a secret never reaches an output. |
| [ir.rs](src/ir.rs) | SSA IR definitions: `IrModule`, `IrFunction`, `BasicBlock`, `Inst`, `IrType`, `BorrowKind`. |
| [lower.rs](src/lower.rs) | AST → SSA IR lowering. ⚠️ MEDIUM risk — affects all backends. |
| [mono.rs](src/mono.rs) | Generic monomorphization — specializes generic functions per call site. |
| [comptime.rs](src/comptime.rs) | Compile-time eval: constant folding, reflection, f-string interpolation. |
| [compiler.rs](src/compiler.rs) | Pipeline orchestration, module resolution, stdlib auto-include, CT verify wiring. |
| [lsp.rs](src/lsp.rs) | LSP server: JSON-RPC 2.0 over stdio, diagnostics, no external deps. |
| [json.rs](src/json.rs) | Built-in JSON parser/serializer (used by LSP, no external deps). |
| [cparser.rs](src/cparser.rs) | C header parser → generates Fid FFI bindings (`parse-header` command). |
| [diag.rs](src/diag.rs) | Unified diagnostic system: error codes, source context, colored output, Levenshtein suggestions. |
| [fmt.rs](src/fmt.rs) | Source code formatter (`fmt` command). |
| [seqdiag.rs](src/seqdiag.rs) | `fidesc diagram <file.fd>`: a Mermaid sequence diagram of the calls, with each callee's inferred effects. |

---

## Source — Backends & Codegen (src/)

IR → target output. Multiple backends: interpreter, native ELF64, PE, C, WASM, GPU, multi-arch asm.

| File | Description |
|------|-------------|
| [interp.rs](src/interp.rs) | IR interpreter — the reference oracle. ⚠️ MEDIUM risk. Uses `vec_side_table` for p_vec_* ops. Call stack tracking for panic traces. Rc/Arc runtime via p_rc_incr/p_rc_decr. |
| [pir.rs](src/pir.rs) | PIR multi-level IR (L1/L2/L3) transforms. ⚠️ HIGH risk. |
| [opt.rs](src/opt.rs) | PIR optimizer — 23 passes (const-fold, CSE, GVN, SROA, DSE, DCE, inline, unroll, TCO, etc.). Function-level parallelism. ⚠️ MEDIUM risk. |
| [peephole.rs](src/peephole.rs) | 9-pass peephole optimizer, always on in `build`. ⚠️ CRITICAL. |
| [regalloc.rs](src/regalloc.rs) | Linear scan register allocator with constant rematerialization. ⚠️ CRITICAL. |
| [codegen_x64.rs](src/codegen_x64.rs) | PIR L3 → x86-64 assembly (used by `build` and `codegen`) + post-codegen `verify_constant_time_asm`. LEA instruction selection, System V ABI. ⚠️ HIGH risk. |
| [codegen_c.rs](src/codegen_c.rs) | C codegen backend: IR → C99 source (`ccompile` command). Binary hardening + stack traces + Rc/Arc runtime. `cast_arg` Ptr→Generic deref (session 30). ⚠️ HIGH risk. |
| [codegen_arm64.rs](src/codegen_arm64.rs) | PIR L3 → ARM64 assembly (`codegen --target arm64`). |
| [codegen_riscv.rs](src/codegen_riscv.rs) | PIR L3 → RISC-V assembly (`codegen --target riscv`). |
| [codegen.rs](src/codegen.rs) | Legacy codegen dispatch (unused). |
| [x86.rs](src/x86.rs) | x86-64 MASM codegen: IR → assembly string (legacy `build` path). |
| [wasm.rs](src/wasm.rs) | WASM backend: PIR L3 → WebAssembly binary (`wasm` command). |
| [gpu.rs](src/gpu.rs) | SPIR-V GPU backend: PIR L3 → SPIR-V binary (`gpu` command). |
| [runtime_linux.rs](src/runtime_linux.rs) | Hand-encoded x86-64 Linux runtime (raw syscall bytes, no libc). ⚠️ HIGH risk. |
| [arm64_enc.rs](src/arm64_enc.rs) | ARM64 (AArch64) instruction encoder: assembly text → 4-byte machine code. 17 tests. |
| [runtime_arm64.rs](src/runtime_arm64.rs) | ARM64 Linux runtime using raw SVC syscalls (write, exit, mmap). 9 tests. |
| [riscv_enc.rs](src/riscv_enc.rs) | RISC-V (RV64) instruction encoder: assembly text → 4-byte machine code. 14 tests. |
| [runtime_riscv.rs](src/runtime_riscv.rs) | RISC-V Linux runtime using raw ECALL syscalls (write, exit, mmap). 7 tests. |

---

## Source — Object Formats & Linking (src/)

Binary emitters and the integrated linker. Byte-level correctness is critical.

| File | Description |
|------|-------------|
| [elf64.rs](src/elf64.rs) | ELF64 emitter: PIR L3 → executable + relocatable objects (Linux). ⚠️ HIGH risk. |
| [pe.rs](src/pe.rs) | Direct PE emitter: IR → x86_64 machine code → PE `.exe` (no external tools). ⚠️ HIGH risk. |
| [macho.rs](src/macho.rs) | Mach-O emitter: object files for macOS. ⚠️ HIGH risk. |
| [coff.rs](src/coff.rs) | COFF emitter: object files for Windows. ⚠️ HIGH risk. |
| [linker.rs](src/linker.rs) | Integrated linker: resolves relocations across multiple object files. Target-aware (ARM64, RISC-V, x86-64). ⚠️ MEDIUM risk. |
| [dwarf.rs](src/dwarf.rs) | DWARF debug info emission (started — see roadmap Phase 5). |

---

## Source — Advanced / Experimental (src/)

Specialized subsystems: embedded, hot reload, autograd, tensor, debugger, tools.

| File | Description |
|------|-------------|
| [embedded.rs](src/embedded.rs) | Embedded systems: `FixedBufferAllocator`, `RealTime` effect, HAL abstractions. |
| [hotreload.rs](src/hotreload.rs) | Hot reload: native JIT (ELF64) + function-level change detection (`watch` command). |
| [autograd.rs](src/autograd.rs) | Tape-based reverse-mode autograd for `grad` blocks (mostly stubs — real impl in codegen_c). |
| [tensor.rs](src/tensor.rs) | Tensor type and operations support. |
| [inc.rs](src/inc.rs) | Incremental compilation cache (in-memory, hash-keyed by path+hash+flags). |
| [debugger.rs](src/debugger.rs) | Interactive IR-level debugger (`debug` command): breakpoints, step, locals. |
| [native_debugger.rs](src/native_debugger.rs) | Native ptrace-based debugger (`autopsy` command, Linux only). |
| [ark.rs](src/ark.rs) | Package manager library: init, add, install, remove, list, lock, search, publish. |
| [scribe.rs](src/scribe.rs) | Documentation generator library: HTML/Markdown from .fd source. |
| [veil.rs](src/veil.rs) | Code coverage tool library: function/line/instruction coverage. |
| [flat_ast.rs](src/flat_ast.rs) | Flat AST serialization (`dump-ast-flat` / `diff-test`). |
| [green_thread.rs](src/green_thread.rs) | Green-thread scheduler (interp-backed). |
| [lib.rs](src/lib.rs) | Library crate root — shared by all 4 binaries. |
| [bin/ark.rs](src/bin/ark.rs) | — | `ark` binary entry point. |
| [bin/scribe.rs](src/bin/scribe.rs) | — | `scribe` binary entry point. |
| [bin/veil.rs](src/bin/veil.rs) | — | `veil` binary entry point. |

---

## Standard Library (stdlib/)

Fid source modules ([counts](docs/reference/counts.md)). `core.fd` is
merged into every program; the others are imported with `use`. The table
lists the foundational modules; the curated index of every area is
[docs/stdlib/README.md](docs/stdlib/README.md), and `scripts/stdlib-docs.sh`
generates a page per module. Native runtimes: `stdlib/pe_runtime/` (pe_ir,
Windows) and `stdlib/linux_runtime/` (the machine layer: Linux targets,
`--nat` Windows, `darwin.fd`, `wasi.fd`).
`kernel.fd`/`uefi.fd` moved to the `fides-os` project.
See `docs/reference/features.md` for which are feature-complete.

| File | Description |
|------|-------------|
| [core.fd](stdlib/core.fd) | Core stdlib (auto-included): `Option<T>`, `Result<T,E>`, `println`, `assert`, `assert_eq`. Option/Result combinators: map, and_then, or_else, unwrap_or_else, expect. |
| [vec.fd](stdlib/vec.fd) | `Vec<T>` container, higher-order methods (map, filter, fold), iterator adapters (take, skip, zip, enumerate, flat_map, chunk, window, dedup, sort_by, contains_val). |
| [channel.fd](stdlib/channel.fd) | Bounded MPSC channels: `channel_create`, `channel_send`, `channel_recv`, `channel_try_recv`, `channel_close`, `channel_is_closed`. |
| [math.fd](stdlib/math.fd) | Math functions: sqrt, sin, cos, floor, ceil, pow, fabs, constants. Vec2/3/4, mat4, quat types with operator overloading + swizzle. |
| [ecs.fd](stdlib/ecs.fd) | Entity-Component-System runtime (Phase 8B: F18). |
| [events.fd](stdlib/events.fd) | Event system / handlers (Phase 8B: F20). |
| [parallel.fd](stdlib/parallel.fd) | Auto-parallelization framework (Phase 5C.4). |
| [sync.fd](stdlib/sync.fd) | Concurrency primitives. |
| [db.fd](stdlib/db.fd) | Database driver framework (Phase 5D.4). |
| [http.fd](stdlib/http.fd) | HTTP server (Phase 5D.3). |
| [json.fd](stdlib/json.fd) | JSON parsing/serialization (Phase 5D.2). |
| [shape.fd](stdlib/shape.fd) | Comptime tensor shape verification (Phase 5C.3). |
| [simd.fd](stdlib/simd.fd) | SIMD primitives (Phase 5C.2). |
| [tensor.fd](stdlib/tensor.fd) | Tensor type and ops (Phase 5C.1). |
| [quant.fd](stdlib/quant.fd) | Quantization (Phase 5E.1). |
| [money.fd](stdlib/money.fd) | Fixed-point money type, arithmetic, formatting (Phase 7.5B). |
| [banking.fd](stdlib/banking.fd) | Accounts, transfers, double-credit/lost-money detection (Phase 7.5B). |
| [alloc.fd](stdlib/alloc.fd) | Allocator abstractions (Phase 10A). |
| [file.fd](stdlib/file.fd) | File I/O via file descriptors. |
| [time.fd](stdlib/time.fd) | LogicalTime — deterministic, clock-free date math (Phase 7.5A, F43). |
| [typed_strings.fd](stdlib/typed_strings.fd) | SQLString/ShellString/HTMLString/JSONString/PathString — injection prevention (F67). |
| [memo.fd](stdlib/memo.fd) | Memoization helper: `Memo::new()`, `get_or_compute()`. |
| [privacy.fd](stdlib/privacy.fd) | Private field access test module. |
| [env.fd](stdlib/env.fd) | Environment variable access: `env_get`, `env_exists`. |
| [args.fd](stdlib/args.fd) | Command-line arguments: `args_len`, `args_get`, `args_program_name`. |
| [process.fd](stdlib/process.fd) | Process control: `process_exit`, `process_system`. |
| [regex.fd](stdlib/regex.fd) | Basic wildcard pattern matching. |
| [tilemap.fd](stdlib/tilemap.fd) | Tilemap game stdlib (Phase 8D S1). |
| [sprite.fd](stdlib/sprite.fd) | Sprite game stdlib (Phase 8D S2). |
| [flowfield.fd](stdlib/flowfield.fd) | Flowfield game stdlib (Phase 8D S3). |
| [streaming.fd](stdlib/streaming.fd) | Streaming game stdlib (Phase 8D S4). |
| [scene.fd](stdlib/scene.fd) | Scene graph game stdlib (Phase 8D S5). |
| [physics.fd](stdlib/physics.fd) | Physics game stdlib (Phase 8D S6). |
| [audio.fd](stdlib/audio.fd) | Audio game stdlib (Phase 8D S7). |
| [input.fd](stdlib/input.fd) | Input handling game stdlib (Phase 8D S8). |
| [rc.fd](stdlib/rc.fd) | Reference counting: `rc_new`, `rc_clone`, `rc_drop`, `rc_get`, `rc_count` (and Arc equivalents). |
| `kernel.fd` | *(moved)* — OS kernel primitives live in the `fides-os` project. |
| `uefi.fd` | *(moved)* — UEFI boot services bindings live in the `fides-os` project. |

---

## Tests (tests/)

Counts per directory: [counts.md](docs/reference/counts.md). Last results:
[status.md](docs/reference/status.md). Run the suite with `fid test` (or
`./target/release/fidesc test`); gates are listed in [AGENTS.md](AGENTS.md).

| Directory | Contents |
|-----------|----------|
| [bootstrap/](tests/bootstrap/) | The main suite; `// expect-error` and `*_fail.fd` programs must be rejected. Subdirectories hold multi-file cases (imports, capabilities, effects, races, safety). |
| [conformance/](tests/conformance/) | One program per rule of `docs/reference/reference.md`; `//! error:` means the compiler must reject it. `_modules/` helpers + `known-gaps.txt`. |
| [selfhost/](tests/selfhost/) | Self-hosted components (`verify-selfhost.sh`). |
| [nattools/](tests/nattools/) | Machine-layer programs and check scripts (allocation, splitting, unwinding, encoders). |
| [projects/](tests/projects/) | 52 `.fd` whole-program fixtures: cli, service, game, embed, library, workspace, dep graphs. |
| [verify/](tests/verify/) | Bug reproductions (`bugs/`), soak and interleaving programs, translation-validation pairs (`tv/`). |
| [tooling/](tests/tooling/) | Per-feature tool checks (crash reports, LSP, caches, repl, docs, `serve`, packaging). |
| [leaks/](tests/leaks/) | Leak gate programs + `.expected` (`scripts/leak-check.sh`). |
| [harness.rs](tests/harness.rs) | Rust integration test harness — runs `.fd` tests across backends, holds the skip list (`is_skip_test()`). |
| other dirs | `ark`, `book`, `c2fd`, `cancel`, `cascade`, `checked_alloc`, `course`, `ct`, `ctx_switch`, `db`, `determinism`, `fmt`, `fuzz`, `limits`, `memprof`, `mono_share`, `net`, `par`, `perf`, `prof`, `rc_cancel`, `sched`, `tls`, `tools`, `tp`, `uefi`, `wasm` — domain-specific checks with their own `check.sh`/`run.sh`. |

---

## Scripts (scripts/)

The scripts you reach for first:

| File | Description |
|------|-------------|
| [verify.sh](verify.sh) | *(root)* Full verification: build + test + compare to baseline. `--save` updates baseline, `--quick` is build-only. `--golden` is gone (CN10): it says so and exits 2. |
| [verify-selfhost.sh](verify-selfhost.sh) | *(root)* tests/selfhost/ on 3 backends (interp, in-process C, in-process PE). |
| [bootstrap.sh](scripts/bootstrap.sh) | Multi-stage bootstrap: builds c1…cN and checks the C fixpoint. `RELEASE=1` builds 3 stages, installs `release/fid.exe` and smoke-tests it from an installed layout. |
| [build-selfhost.sh](scripts/build-selfhost.sh) | Builds in ignored `build/selfhost/`, publishes only `release/fid-dev(.exe)`. |
| [docs-check.py](scripts/docs-check.py) | Checks tracked Markdown for valid UTF-8 and resolving local file/anchor links; runs in the main CI gates. |
| [feature-tables.py](scripts/feature-tables.py) | Regenerates positioning.md's comparison tables from docs/reference/features.json and checks their evidence. |
| [builtin-coverage.py](scripts/builtin-coverage.py) | Classifies every interpreter builtin as implemented, refused, silent, core or unhandled; enforced against `scripts/builtin-silent-baseline.txt`. |
| [tier1.sh](scripts/tier1.sh) / [tier2.sh](scripts/tier2.sh) | Platform suites called by `.github/workflows/main.yml` (what each lane checks: `docs/reference/tier-checks.md`). |
| [cross-test.sh](scripts/cross-test.sh) | Build + run the suite for a cross target under qemu/Node; `NATIVE=1` uses `fid emit` instead of C. |
| [leak-check.sh](scripts/leak-check.sh) | tests/leaks: output + "every block was freed" gate. |
| [wasm-test.sh](scripts/wasm-test.sh) | The suite through `fid wasm` under Node (`ALL=1` for everything). |
| [macho-check.py](scripts/macho-check.py) | Structural check of Mach-O executables (native macOS path). |
| [enc-oracle.py](scripts/enc-oracle.py) | Compares nat_enc's encoders against clang's assembler. |
| [pass-matrix.sh](scripts/pass-matrix.sh) | Every native pass off in turn: results must be identical. |
| [crater.sh](scripts/crater.sh) | Bulk-compile a corpus (crater-style regression hunting). |
| `bisect.sh`, `gen_golden.sh`, `test_build.sh` | **Do not exist** — older docs still reference them; bisect manually via `dump-*`/`codegen --peephole` and regenerate golden files by hand. `fid reduce` shrinks a failing program for you. |
| [install.sh](scripts/install.sh) / [install.ps1](scripts/install.ps1) | One-line installers (`curl … \| sh`, `irm … \| iex`): download the latest release, verify SHA256SUMS, put `fid` on PATH. |

Package-manager manifests (winget, scoop, Homebrew, AUR, Chocolatey) are drafts in [packaging/](packaging/README.md), not yet submitted.

---

## Examples (examples/)

Complete programs ([examples/README.md](examples/README.md) describes each):

| File | Description |
|------|-------------|
| [http_server.fd](examples/http_server.fd) | HTTP/1.1 server. |
| [http2_server.fd](examples/http2_server.fd) | HTTP/2 server. |
| [json_parser.fd](examples/json_parser.fd) | JSON parser. |
| [lexer.fd](examples/lexer.fd) | A lexer. |
| [parser.fd](examples/parser.fd) | A parser. |
| [mini_compiler.fd](examples/mini_compiler.fd) | A small compiler front end. |
| [codegen.fd](examples/codegen.fd) | Code generation demo. |
| [neural_network.fd](examples/neural_network.fd) | Neural network forward pass in pure Fid. |
| [minimal_game.fd](examples/minimal_game.fd) | Game loop (SDL2). |
| [sdl_window.fd](examples/sdl_window.fd) | SDL window + rendering. |
| [riscv_blink.fd](examples/riscv_blink.fd) | Bare-metal LED blink for SiFive HiFive1 RISC-V. |
| [rpi_led_blink.fd](examples/rpi_led_blink.fd) | Bare-metal LED blinker for Raspberry Pi 3 ARM64. |

---

## Tools (tools/)

Standalone tools written in Fid. Each builds to its own exe; four are
helper libraries the others import (`fuzz_lib`, `fuzz_programs`,
`py_random`, `target_test_lib`). Ports of scripts each have a
`tests/tools/<name>/check.sh` comparing them with the script they replace
([internal-tools.md](docs/reference/internal-tools.md)).
The self-hosted ark, scribe and veil ship beside `fid`:

| File | Description |
|------|-------------|
| [ark.fd](tools/ark.fd) | `ark` package manager — self-hosted build (`ark-fd.exe`). |
| [apk.fd](tools/apk.fd) | Android APK packaging helper. |
| [app_bundle.fd](tools/app_bundle.fd) | macOS application-bundle packaging helper. |
| [audit_model.fd](tools/audit_model.fd) | Model artifact auditing command. |
| [jupyter_kernel.fd](tools/jupyter_kernel.fd) | Jupyter kernel implementation. |
| [onnx2fd.fd](tools/onnx2fd.fd) | ONNX-to-Fides source conversion helper. |
| [sign_model.fd](tools/sign_model.fd) | Model signing command. |
| [xcframework.fd](tools/xcframework.fd) | Apple XCFramework packaging helper. |
| [fides_pyext.py](tools/fides_pyext.py) | CPython limited-API extension and canonical abi3 wheel builder (AI51). |
| [bare_qemu_test.fd](tools/bare_qemu_test.fd) | Port of `scripts/bare-qemu-test.sh`: bare-metal tests under QEMU. |
| [c2fd.fd](tools/c2fd.fd) | C → Fid source translator (best effort). |
| [cas.fd](tools/cas.fd) | Remote cache server for `.fidcache` (inc-roadmap A11). |
| [chaos.fd](tools/chaos.fd) | Port of `scripts/verify/chaos.py`: children killed, restarted or starved on purpose. |
| [check_stdlib.fd](tools/check_stdlib.fd) | Imports every stdlib module on its own — the stdlib smoke check. |
| [compile_gate.fd](tools/compile_gate.fd) | Port of `scripts/compile-gate.sh` and `bench/compile-check.sh`: per-stage compile times against a baseline. |
| [cov_instrument.fd](tools/cov_instrument.fd) | Port of `scripts/verify/cov_instrument.py`: instruments generated C for coverage. |
| [coverage.fd](tools/coverage.fd) | Port of `scripts/verify/coverage.py` except `--gen`. |
| [cross_test.fd](tools/cross_test.fd) | Port of `scripts/cross-test.sh`: builds the suite for a target and compares with `fid run`. |
| [doctest.fd](tools/doctest.fd) | Extracts `/// Example:` blocks from `.fd` sources and runs them. |
| [enc_oracle.fd](tools/enc_oracle.fd) | Port of `scripts/enc-oracle.py`: the encoders against clang's assembler. |
| [expect.fd](tools/expect.fd) | Port of `scripts/verify/expect.py`: every backend on a test file, checked against what it must do. |
| [fuzz_frontend.fd](tools/fuzz_frontend.fd) | Port of `scripts/fuzz/fuzz_frontend.py`: front-end mutants. |
| [fuzz_gen.fd](tools/fuzz_gen.fd) | Port of `scripts/fuzz/gen_programs.py`; its generator is `fuzz_programs.fd`. |
| [fuzz_lib.fd](tools/fuzz_lib.fd) | Helper library of the fuzz drivers (paths, child runs). |
| [fuzz_nightly.fd](tools/fuzz_nightly.fd) | Port of `scripts/fuzz/nightly.sh`. |
| [fuzz_parsers.fd](tools/fuzz_parsers.fd) | Port of `scripts/fuzz/fuzz_parsers.py`. |
| [fuzz_programs.fd](tools/fuzz_programs.fd) | Helper library: the program generator of `gen_programs.py`. |
| [fuzz_triage.fd](tools/fuzz_triage.fd) | Summarises the failures a fuzz run kept. |
| [fuzz_vs_c.fd](tools/fuzz_vs_c.fd) | Port of `scripts/fuzz/gen_vs_c.py`: generated programs, Fides against C. |
| [gen_brotli_dict.fd](tools/gen_brotli_dict.fd) | Port of `scripts/gen-brotli-dict.py`: a binary file as Fides literals. |
| [interleave.fd](tools/interleave.fd) | Port of `scripts/verify/interleave.py`. |
| [leak_check.fd](tools/leak_check.fd) | Port of `scripts/leak-check.sh`: `run --leaks` against `.expected`. |
| [macho_check.fd](tools/macho_check.fd) | Structural check of a 64-bit Mach-O executable. |
| [me_measure.fd](tools/me_measure.fd) | Port of `scripts/me-measure.sh`. |
| [nat_gate.fd](tools/nat_gate.fd) | Port of `scripts/nat-gate.sh`: native builds with the checkers on. |
| [pass_matrix.fd](tools/pass_matrix.fd) | Port of `scripts/pass-matrix.sh`: the suite with each pass off. |
| [py_random.fd](tools/py_random.fd) | Helper library: Python's `random.Random`, for the fuzz ports. |
| [reduce.fd](tools/reduce.fd) | Port of `scripts/fuzz/reduce.py`. |
| [release_checksums.fd](tools/release_checksums.fd) | SHA-256 checksums of release files. |
| [release_notes.fd](tools/release_notes.fd) | Release notes generated from `docs/reference/changelog.md`. |
| [rules_smt.fd](tools/rules_smt.fd) | Port of `scripts/rules-smt.sh`: z3 on the files `fid test-rules --smt` writes. |
| [sanitize.fd](tools/sanitize.fd) | Port of `scripts/sanitize.sh`: the suite under the C compiler's sanitizers. |
| [scribe.fd](tools/scribe.fd) | `scribe` documentation generator — self-hosted build (`scribe-fd.exe`). |
| [site.fd](tools/site.fd) | The project website, served by a Fid program (AD2). |
| [soak.fd](tools/soak.fd) | Port of `scripts/verify/soak.py`. |
| [stale_cache_test.fd](tools/stale_cache_test.fd) | Port of `scripts/stale-cache-test.sh`: a stale build cache is never reused. |
| [target_test_lib.fd](tools/target_test_lib.fd) | Helper library of the four target test runners. |
| [variants.fd](tools/variants.fd) | Port of `scripts/verify/variants.py` except `--gen`: builds with passes off or broken on purpose. |
| [veil.fd](tools/veil.fd) | `veil` coverage tool (AD1, release N8). |
| [wasm_test.fd](tools/wasm_test.fd) | Port of `scripts/wasm-test.sh`: the suite through `fid wasm`. |

---

## Benchmarks (bench/)

Benchmark programs in Fid, Rust, Zig, C++ and Go, organised by domain
(`alloc`, `coldstart`, `game`, `idle`, `json`, `memops`, `mixed`,
`service`, `size`, `work`; the fib/loop/sieve/hashmap programs in `fides/`,
`rust/`, `zig/`, `cpp/`, `go/`). `bench/run.sh` runs the comparison, `bench/check.sh` gates it,
`bench/compile-speed.sh`/`compile-check.sh` cover compile time.
Results: `docs/benchmarks.md`.

---

## Build Artifacts & Generated Files

These are outputs, not source. Safe to delete; regenerated by builds/tests.
All are gitignored (see `.gitignore`).

| File | Description |
|------|-------------|
| `target/` | Cargo build output (debug + release binaries). |
| `release/fid(.exe)`, `release/fid.exe.stamp` | Shipped self-hosted compiler and freshness stamp; verify with `scripts/release-fresh.sh`, rebuild with `RELEASE=1 ./scripts/bootstrap.sh`. |
| `release/stage0/fid(.exe)` | Pinned bootstrap seed; cross-build intermediates are under ignored `build/stage0/`. |
| `release/fid-dev(.exe)` | Self-hosted dev compiler; generated C and logs are temporary files under ignored `build/selfhost/`. |
| `build/installer/tools/` | Rust/Fides companion-tool binaries staged for the Windows installer; sources remain in `tools/*.fd`. |
| `build/release-archive/` | Archived historical compiler repro binaries and their gate logs. |
| `tests/*.c` | Generated C output from test runs (auto-generated from `.fd` files). |
| `tests/bootstrap/test_async`, `tests/bootstrap/test_float`, `tests/bootstrap/test_generics` | Compiled native test binaries. |
| `tests/selfhost/*` (extensionless) | Compiled self-host probe/harness binaries (built from `.c` sources). |
| `tests/bootstrap/golden/*/` | Per-test golden output subdirectories (regenerate manually — `gen_golden.sh` does not exist). |
| `output.s` | Generated assembly output. |
| `_ast.txt`, `_ir.txt`, `_ir2.txt` | Dumped AST/IR snapshots (debugging artifacts). |

---

## How to Use This Index

- **New to the codebase?** Read [README.md](README.md) → [reference/architecture.md](docs/reference/architecture.md) → [AGENTS.md](AGENTS.md).
- **Looking for a specific feature?** Check [reference/features.md](docs/reference/features.md) and [reference/syntax.md](docs/reference/syntax.md).
- **About to edit the compiler?** Read [AGENTS.md](AGENTS.md) — especially the high-risk file table. Run `./verify.sh` before and after.
- **A test broke?** Bisect manually with `dump-ir` / `opt` / `dump-mir` / `disasm` (no bisect script exists).
- **Adding a new file?** Add a row to the relevant table above so this index stays current.

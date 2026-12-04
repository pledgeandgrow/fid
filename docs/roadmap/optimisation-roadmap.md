# Optimisation Roadmap — only the code a program needs, and a real C mid-end

> Created Dec 1 2026, at the user's request: "How can we only use what we
> need ... optimise C path with pruning and optimisation ... create 100 goals
> for new roadmap file optimisation-roadmap.md".
>
> Scope: generated-code size, generated-code speed, dead-code pruning, the
> `dump-c`/`ccompile` pipeline, and the C runtime it carries. Compile-time
> work belongs mostly to CS/inc/pe goals; native-backend instruction selection
> belongs mostly to llvm-roadmap. This file may depend on those goals, but it
> should not duplicate them. The tier-one evidence hosts are Windows x64 and
> Linux x86_64.
>
> Markers: `[ ]` open, `[~]` partly done, `[x]` done. Sizes are judgments,
> not measurements: S days, M weeks, L months. Every goal needs a dated proof
> before its mark changes. "C path" means `fid dump-c` and `fid ccompile`;
> "minimal hello" means `bench/size/fides/hello.fd`; "suite hello" means
> `tests/bootstrap/hello.fd`.

## Why the current C binary is large

Measured Dec 1 with `build/cn73/fid-cn73.exe` on Windows x64:

| Fact | Evidence |
|---|---:|
| minimal hello executable through `ccompile` | 678,350 B |
| minimal hello generated C | 76,849 lines, 2,446,106 B |
| rough C function definitions in that file | about 1,346 |
| entries in `__p_fns` | 161 |
| CN73 logical-frame pushes | 448 |
| CN73 line-store instructions | 7,143 |
| same generated C, manual normal `zig cc -O2 -s` | 580,096 B |
| same generated C plus function/data sections and linker GC | **201,216 B** |
| Fides native `emit` comparison from the suite-hello measurement | 221,021 B |

The manual normal/GC pair differs only in sectioning and linker garbage
collection; both executables printed `hello` and exited 0. It is a strong
experiment, not yet a supported compiler mode. The compiler-produced binary
is larger than the manual normal binary because the driver also uses hardening
and target flags; that difference does not change the conclusion.

The generated C contains support far outside the program's needs: sockets,
event loops, zero-copy send-file, threads/tasks, bare-metal port I/O and
page-table declarations appear in a hello-world translation unit. Dead code
leaks through three layers:

1. **Lowering reachability is too conservative.** `compiler/reach.fd` roots
   every core function and every `p_`, `pe_`, `nat_` or `__` runtime-looking
   function, so "reachable" still means much of the runtime.
2. **C generation emits every lowered IR function.** `cg_compute_live` already
   computes a smaller live set for `__p_fns`, but `gen_function` is still
   called for every function in the module.
3. **The handwritten C runtime is monolithic.** Its declarations and
   implementations are emitted wholesale, and ordinary linking cannot discard
   individual functions in one object unless section GC is enabled.

In addition, the C path does **not** run `compiler/iropt.fd`; the comment in
`ccompile_source_with_path` says the Rust bootstrap behavior is being matched.
Native backends receive inlining, constant propagation, dead-code elimination,
devirtualization, effect-driven optimizations, rules and the e-graph. The C
backend receives almost none of that before asking the C compiler to rescue
the result.

## The strategy

1. **Precise semantic reachability:** determine observable language functions,
   methods, trait implementations, generics, exports, callbacks, dynamic calls
   and spawn-by-name entries.
2. **Lower less:** use that result before IR construction, but stop treating
   all of core/runtime as automatically reachable.
3. **Optimize the IR:** run the existing mid-end on the C path after proving
   it preserves checked arithmetic, floating-point, panic and ownership
   semantics.
4. **Emit less:** omit unreachable IR functions, globals, strings, metadata,
   forwarders, extern stubs and initialization work from generated C.
5. **Split the runtime by feature:** emit networking, threading, filesystem,
   process, hardware, profiling and bare-metal support only when usable.
6. **Let the linker finish the job:** use function/data sections and linker
   garbage collection portably, without breaking unwinding, panic metadata,
   callbacks or exported symbols.
7. **Generate better C:** fewer fake memory temporaries, redundant memory
   operations, casts, copies, wrapper calls and expensive trace instructions.
8. **Prove correctness continuously:** semantic parity, panic traces, dynamic
   lookup, FFI callbacks, threading, sockets, filesystem, cross-targets,
   reproducibility, performance and compile-time budgets.

A goal that only makes hello smaller while breaking dynamic lookup, panics or
FFI is not done. A goal that is correct but makes optimized code slower
without a documented reason is also not done.

## A. Measurement, correctness and budgets (OM1–OM10)

- [x] OM1. A machine-readable size report exists (S).
      Today: sizes are measured by hand with `ls`, `objdump` and ad-hoc Python.
      Done when: `scripts/size-report.py` accepts an executable and generated
      C, emits JSON and Markdown with file size, sections, largest symbols,
      runtime/generated-code split, metadata cost and toolchain, and works on
      PE and ELF.
      Dec 4: validated locally. `scripts/size-report.py` parsed both
      `build/size/bin/pe-om2_print.exe` (228,856 B PE x86-64) and
      `build/size/bin/elf-om2_print` (415,984 B ELF), accepted generated C
      with `--c`, and emitted JSON plus Markdown containing file size,
      sections, symbols, classification split, metadata, C composition and
      toolchain fields.

- [x] OM2. A standard pruning corpus exists (S).
      Today: hello is the only size probe, and even it has two variants.
      Done when: `tests/opt/corpus/` covers print, integers, floats, Vec,
      str, HashMap, file I/O, processes, sockets, threads, tasks, closures,
      `dyn`, FFI callbacks, panics, exports and one medium realistic program;
      each test names the runtime features it expects.
      Dec 4: validated locally. The corpus has 17 programs covering every
      named feature, including `om2_medium.fd`; every file carries a
      `//@ size-features:` declaration. The recorded corpus build has 67
      rows in `build/size/sizes.tsv`; all Windows rows that ran report `ok`
      (Linux rows are recorded as built but not run on this host, and the two
      unsupported WASI socket/process rows are explicit skips).

- [~] OM3. The language comparison baseline is automated (S).
      Dec 4: scripts/size/lang-baseline.sh records as-built and stripped hello sizes, versions and a dated table; Windows measured (Fides native 215,040 stripped, gcc 19,456, Rust 125,952, Go 1,657,344, ...). Left: Linux.
      Today: one-off stripped-hello measurements are roughly 19 KB C/dynamic
      CRT, 72 KB Zig C, 126 KB Rust, 221 KB native Fides and 678 KB C-backend
      Fides, but are not continuously reproducible.
      Done when: `bench/size.sh` or its successor records comparable stripped
      sizes, toolchain versions and a dated Markdown table on Windows/Linux.

- [~] OM4. Byte attribution identifies the top offenders (S).
      Today: `.text` dominates suite hello, but the top runtime families and
      generated functions are not ranked after optimization.
      Done when: OM1 ranks the top 50 symbols/sections and classifies them as
      user, stdlib, runtime, panic/trace, FFI, CRT or linker overhead in CI
      artifacts for the OM2 corpus.
      Dec 4: partly validated locally. `build/size/reports/` contains OM2
      corpus JSON/Markdown reports whose top-50 symbol tables classify user,
      stdlib, runtime, panic/trace, FFI, CRT/linker and metadata bytes (for
      example `pe-om2_print.md` attributes 196,608/196,608 code bytes). Not
      done as worded: the size workflow has never run in CI, so there are no
      CI artifacts yet.

- [x] OM5. Generated-C composition is measured (S).
      Dec 4: measured from dump-c output only (hello: 1,020 functions defined, 127 reachable; 174 of 176 compiled Fides functions kept only by __p_fns; indirect closure calls are a strcmp chain); the compiler report was then added as evidenced below.
      Today: minimal hello has about 1,346 rough C definitions but only 161
      `__p_fns` entries; the compiler does not report that discrepancy.
      Done when: `--stats` reports lowered, live and emitted functions,
      runtime functions, lines/bytes, strings, trace sites and pruning counts
      without changing output bytes.
      Dec 4: implemented for `dump-c` and `ccompile` in
      `compiler/codegen_c.fd`/`compiler/main.fd`. With the freshly emitted
      `build/om5/fid-om5.exe`, `tests/bootstrap/hello.fd` reports
      `lowered_functions=479 live_functions=175 emitted_functions=175
      runtime_functions=854 lines=28413 bytes=839793 strings=17
      trace_sites=597 pruned_functions=304 pruned_globals=0
      pruned_externs=3 pruned_structs=0`; the line/byte counts match `wc`.
      `tests/tooling/om5-c-stats-check.sh` passed, proving the report fields
      exist and plain versus `--stats` generated C is byte-identical; a
      `ccompile --stats` hello built and ran successfully.

- [~] OM6. A size budget gate exists (S).
      Dec 4: scripts/size/budget-check.sh with tests/opt/size-budget.txt (75 dated lines; fails over +2%, UPDATE=1 needs a REASON); a simulated +2.5% fails it. size.yml gates elf and wasm. Left: a CI run (the budgets were measured on Windows; elf sizes vary by 80 bytes between runs).
      Today: nothing rejected the roughly 167 KB CN73 suite-hello growth.
      Done when: CI builds the OM2 corpus in the default optimized mode,
      records exact sizes, and fails on a regression over 2% unless the entry
      and budget file carry a dated justification.

- [ ] OM7. Optimized and unoptimized C outputs are semantically compared (M).
      Today: one linker-GC hello smoke test passed; that is not a proof.
      Done when: the OM2 corpus and at least 200 suitable bootstrap tests are
      built whole and pruned/optimized on Windows and Linux, comparing stdout,
      stderr and exit status with intentional nondeterminism excluded.

- [ ] OM8. Panic and trace fidelity are gated under optimization (M).
      Today: CN73 passes before C optimization; linker GC, inlining and frame
      elision can each break it differently.
      Done when: the CN73 harness plus nested, foreign-thread and nonzero-line
      panic cases pass in every default optimization mode; any relaxed mode is
      explicit and off by default.

- [ ] OM9. Dynamic and indirect reachability behavior is gated (M).
      Today: spawn-by-name, executors, function references, dynamic trait
      calls, C callbacks, exports, interrupt handlers and string-named
      functions are easy to lose silently.
      Done when: positive and negative tests for each mechanism pass; a
      documented whole-program escape hatch remains for genuinely dynamic
      names.

- [ ] OM10. Optimization performance is measured, not assumed (M).
      Today: no gate compares size and speed across pruning, mid-end,
      linker-GC and combined modes.
      Done when: arithmetic, allocation, string, vector, closure, dispatch and
      I/O benchmarks record runtime, compile time, C-compiler memory and size;
      regressions over 5% require a dated explanation.

## B. Precise reachability (OM11–OM20)

- [ ] OM11. The current reachability set is audited (S).
      Today: no report explains which root or edge admitted each hello
      function.
      Done when: a tool lists each function with its shortest root path,
      generated-C cost and admission rule, and identifies the top 20 incorrect
      or over-conservative admissions.

- [ ] OM12. Language functions and handwritten runtime functions are separated (S).
      Today: `p_*`, `__*`, `pe_*` and `nat_*` prefixes mix runtime primitives,
      generated helpers and stdlib implementations.
      Done when: an inventory assigns every such function to exactly one layer
      and reachability uses the inventory rather than prefixes alone.

- [ ] OM13. Core functions are no longer blanket roots (M).
      Today: every core name is a root, retaining unrelated core code.
      Done when: only entry points and actual uses root core; hello's core
      admission drops measurably and the conformance suite passes.

- [ ] OM14. Runtime features form an explicit dependency graph (M).
      Today: print can drag socket, process, task, event-loop and hardware
      support through broad roots and wholesale emission.
      Done when: one machine-readable table maps language operations to
      runtime feature nodes and feature nodes to their dependencies; lowering,
      codegen and docs use it.

- [ ] OM15. Builtin printing and collection dependencies are precise (S).
      Today: `cg_runtime_root` always roots Vec/HashMap/string printing and
      collection helpers even when unused.
      Done when: those helpers are rooted only by reachable type/use pairs;
      negative tests prove HashMap printing support is absent from programs
      that cannot print or use HashMap.

- [ ] OM16. Spawn-by-name analysis is explicit (M).
      Today: any short string constant can keep a same-named function alive.
      Done when: constants that cannot flow to spawn/executor lookup do not
      root functions; constant, concatenated and external-name cases are
      tested; dynamic external names select a documented fallback.

- [ ] OM17. Trait and closure reachability is precise (M).
      Today: dynamic dispatch keeps every function with a matching method
      suffix, and closure bodies are retained conservatively.
      Done when: receiver types and monomorphized implementations narrow dyn
      targets where proven; closure bodies follow creating/escaping function
      values; unproven cases remain conservative and BG183 stays fixed.

- [ ] OM18. Threads, tasks and async roots are feature-dependent (M).
      Today: scheduler, task-pool and spawn machinery appear even without
      concurrency.
      Done when: a nonconcurrent program contains none of that machinery
      beyond any unavoidable startup stub; each concurrency feature adds only
      its measured dependency closure.

- [ ] OM19. Dead monomorphized instances are pruned (M).
      Today: mono can create instances that later prove unreachable.
      Done when: instances carry provenance, unreachable instances are neither
      lowered nor emitted, and generic-heavy corpus programs shrink without
      semantic change.

- [ ] OM20. `fid explain --reach` answers “why is this here?” (M).
      Today: even compiler developers infer composition from generated C.
      Done when: the command prints the shortest root path, admission rules,
      emitted/address-taken/linker-collectable state and the exact use or
      annotation that made a symbol live.

## C. A real mid-end on the C path (OM21–OM30)

- [ ] OM21. The C path can run iropt behind a flag (S).
      Today: `ccompile_source_with_path` deliberately skips the IR optimizer
      to match the frozen Rust bootstrap.
      Done when: `FID_C_IROPT=1` or `--iropt` runs the same pass manager before
      C generation, records pass timings/statistics, and leaves the default
      byte output unchanged until later goals enable it.

- [ ] OM22. Mid-end passes are audited for C-backend assumptions (M).
      Today: several passes were written for native backends and may rely on
      native-only intrinsics, calling conventions, panic behavior or runtime
      names.
      Done when: every pass is classified safe/unsafe/unknown for C; unsafe
      passes are fixed or explicitly disabled on that path; the audit is in
      docs and enforced by the pass manager.

- [ ] OM23. Checked-arithmetic semantics survive optimization (M).
      Today: known narrow-overflow and NaN hazards exist in parts of the
      mid-end; C flags also forbid some useful type-based assumptions.
      Done when: targeted signed/unsigned/narrow/wrapping/division/NaN tests
      produce identical results before and after optimization, with no lost
      panic or changed IEEE behavior.

- [ ] OM24. C-path inlining is safe and profitable (M).
      Today: the C compiler sees many small Fides helper calls but lacks
      Fides semantic facts; native iropt already inlines some of them.
      Done when: safe small-call and once-called closure inlining run before C
      generation, reduce emitted IR/calls, do not increase size beyond the
      budget, and preserve panic frames according to OM8.

- [ ] OM25. Constant and branch optimization work on the C path (M).
      Today: folding, SCCP, branch folding and branch facts are native-only
      in practice.
      Done when: constants, unreachable branches and redundant comparisons are
      removed before C generation; corpus programs show smaller/simpler C and
      identical behavior.

- [ ] OM26. IR dead code, dead stores and dead functions run before C generation (M).
      Today: the C backend relies on clang and the linker rather than removing
      dead IR early.
      Done when: DCE/DSE/deadf run with correct roots after other passes;
      emitted function count and IR instruction count drop; dynamic/callback
      tests of OM9 pass.

- [ ] OM27. Closure and dynamic-call devirtualization benefit the C path (M).
      Today: closuredevirt, hofspec, dynspec and fielddevirt are effectively
      native-mid-end capabilities.
      Done when: proven closure/trait calls become direct calls in C output;
      indirect-call count and binary size drop; unresolved cases remain
      correct.

- [ ] OM28. Effect-driven optimization is available to the C path (L).
      Today: pure/quiet/nowrite facts drive motion and merging mainly for
      native compilation.
      Done when: effect-safe CSE, call motion and load forwarding apply before
      C generation, with panic ordering and I/O observability preserved;
      failures are added to the miscompile log rather than hidden.

- [ ] OM29. Loop optimizations are validated for C output (M).
      Today: LICM, loop versioning, unrolling and induction-variable work can
      duplicate checked operations or change compile-time/size tradeoffs.
      Done when: loop benchmarks show a measured win or no regression,
      checked arithmetic remains exact, and each pass has an off switch and
      positive/negative semantic test.

- [ ] OM30. The C mid-end becomes default (L).
      Today: the C backend is structurally a naive IR-to-C printer.
      Done when: the validated pipeline runs by default for `dump-c`,
      `ccompile` and incremental C builds; `FID_C_IROPT=0` or a documented
      flag restores the old pipeline for comparison; OM7–OM10 gates are green
      on Windows and Linux.

## D. Emit only reachable Fides IR (OM31–OM40)

- [~] OM31. Unreachable function definitions are omitted (M).
      Today: `cg_compute_live` computes a live set, but every lowered function
      is still emitted.
      Progress Dec 1: unreachable definitions are now skipped from the post-lowered C live graph; a validation compiler was typechecked but the final native rebuild hit machine memory pressure, so the negative/fallback harness is not yet green.
      Done when: definitions not in the correct post-mid-end live set are not
      emitted in executable mode; a negative symbol test proves absence and a
      forced dynamic-registration mode retains them.

- [~] OM32. Prototypes match emitted symbols (S).
      Today: hundreds of prototypes and runtime declarations are emitted even
      when their implementations or users are dead.
      Progress Dec 1: prototypes are filtered with the same cg_is_live predicate as definitions; strict end-to-end C compilation remains to be rerun on the final compiler.
      Done when: prototypes are emitted only for emitted functions, required
      externs and runtime entry points; generated C compiles with strict
      missing-prototype warnings enabled where supported.

- [~] OM33. Dead globals and initialization work are pruned (M).
      Today: global initialization can retain values, functions and runtime
      support even when the globals themselves are unread.
      Progress Dec 1: literal-initialized globals unmentioned by live instructions or inline assembly are omitted, with complex initializers conservatively retained as potentially observable; write-only global analysis is still incomplete.
      Done when: unread mutable/immutable globals and their initializer edges
      are omitted unless observable; initialization order and side effects are
      preserved by construction and tests.

- [~] OM34. Dead string constants are pruned (S).
      Today: string constants both help reachability and consume `.rdata`;
      unused ones can survive because tables or conservative scan rules mention
      them.
      Progress Dec 1: string constants are now collected only from live functions and remain deduplicated through the existing string table; dead-string harness coverage is written but not yet executed against the final compiler.
      Done when: only strings reachable from live code/metadata are emitted;
      duplicate strings are deduplicated; byte reduction is reported.

- [~] OM35. Dead types, vtables and forwarders are pruned (M).
      Today: struct definitions, dyn forwarders and dispatch machinery can be
      generated independently of whether their instances remain reachable.
      Progress Dec 1: struct layouts are filtered through live function signatures/value types, live globals, MakeDyn and field closure; extern interfaces remain conservative, and trait-object validation is pending.
      Done when: unreachable type metadata and forwarders are omitted;
      trait-object tests pass; negative tests prove unused implementations are
      absent.

- [~] OM36. Dead extern declarations, stubs and libraries are pruned (M).
      Today: `cg_unused_link_libs` can omit a `PLINK` library, but declarations
      and panic stubs may still be emitted for compiled-but-dead functions.
      Progress Dec 1: extern includes, declarations, wrappers and library comments are filtered through live call/function-reference/string/assembly edges; FFI validation is pending.
      Done when: unreachable externs and stubs are absent; link libraries are
      selected from the final live graph; FFI callback and include-header cases
      remain correct.

- [~] OM37. Reachability has one implementation and one meaning (M).
      Today: AST reachability, `cg_compute_live`, link-library reachability,
      pe88 pruning and iropt deadf use overlapping but distinct logic.
      Progress Dec 1: C emission now uses one cg_compute_live graph for bodies, prototypes, strings, globals, structs, externs and registration, but AST reachability, link-library scanning, pe88 and iropt deadf remain separate implementations.
      Done when: a shared reachability module or clearly layered interfaces
      define roots, edge kinds and fallback behavior once; tests compare the
      sets expected at each pipeline stage.

- [~] OM38. Library, object, no-main and export modes root correctly (M).
      Today: executable-oriented pruning can destroy functions that are part
      of a library/object ABI or a program without a normal main.
      Progress Dec 1: exports, interrupt and kernel entries, no-main modules, library exports, C callbacks, runtime roots and global initializers are explicit roots; mode-specific integration tests are pending.
      Done when: `--lib`, object-like outputs, exported functions, interrupt
      entry points and no-main modules use explicit external roots; negative
      pruning still applies to their private implementation.

- [~] OM39. Pruning has a safe fallback and useful diagnostics (S).
      Today: overly aggressive pruning is hard to debug because missing code
      appears as link errors, wrong zeros or absent runtime behavior.
      Progress Dec 1: FID_C_PRUNE=0, FID_C_REACH=0 and FID_LOWER_ALL=1 select whole-program emission, FID_C_PRUNE_DIAG=1 reports live totals, and reach environment is part of the IR cache key; fallback behavior is documented but not yet execution-tested.
      Done when: `--whole-program`/`FID_C_REACH=0` style fallback is
      documented and keyed into caches; verbose mode lists dropped symbols;
      internal missing-callee errors name the reachability edge that was
      expected.

- [~] OM40. Emitted Fides-generated code is measurably smaller (M).
      Today: minimal hello generated C is 2.45 MB/76.8k lines before runtime
      splitting or linker GC.
      Progress Dec 1: phase-one hello generated C fell from 2,446,106 bytes/76,849 lines to 1,130,141 bytes/34,142 lines (-53.8% bytes, -55.6% lines), and logical trace frames fell from 447 to 147; final-compiler and medium-program evidence is pending.
      Done when: after OM31–OM39, minimal hello generated C is at least 50%
      smaller and emitted Fides-level functions are within 10% of the final
      live set; a realistic medium program shows at least 30% reduction.

## E. Split the C runtime by feature (OM41–OM50)

- [ ] OM41. The handwritten runtime is inventoried (S).
      Today: runtime implementation is a long monolith covering vectors,
      maps, strings, files, sockets, tasks, process control, hardware access,
      panic, profiling and platform shims.
      Done when: every runtime function/global is assigned to a feature node
      with dependencies, platform constraints, externally visible entry points
      and approximate byte cost.

- [ ] OM42. Runtime declarations are emitted on demand (S).
      Today: the hello translation unit declares even bare-metal port I/O,
      page-table and CPU-control functions.
      Done when: declarations are emitted only for runtime functions that can
      be referenced or must satisfy platform ABI; unused declarations vanish
      without breaking compilation.

- [ ] OM43. Runtime implementations are emitted on demand (M).
      Today: implementations are emitted wholesale after user code.
      Done when: implementations are selected through the OM14 dependency
      graph; unused implementations do not exist in the generated C, rather
      than merely being collectible by the linker.

- [ ] OM44. Networking is a separately selected feature (M).
      Today: socket helpers, event handling and send-file support appear in
      programs with no network use.
      Done when: networkless programs contain no socket/send-file/event-loop
      implementation; socket programs retain exactly their transport/feature
      closure on Windows and Linux.

- [ ] OM45. Concurrency is a separately selected feature (M).
      Today: thread boot, task pools, context switching and lookup tables are
      difficult to separate from startup.
      Done when: single-threaded programs perform minimal startup/finish work
      and carry no scheduler/context-switch implementation; thread/task
      programs pass stress and lookup tests.

- [ ] OM46. Process, filesystem and environment support are split (M).
      Today: broad OS support is present even for print-only programs.
      Done when: file-only, process-only and env-only programs carry distinct
      measured dependency closures; WASI/sandbox failure behavior remains the
      documented kind of failure.

- [ ] OM47. Bare-metal and hardware primitives are absent from hosted programs (S).
      Today: hosted hello declares port I/O, MSR, page-table, interrupt and
      physical-memory primitives.
      Done when: these primitives appear only for targets/configurations that
      expose them; Windows/Linux hosted generated C contains none unless
      explicitly imported.

- [ ] OM48. Profiling and introspection are conditional (S).
      Today: profiling anchors, function tables and lookup machinery can be
      present even when no profiling or reflection is requested.
      Done when: profiling/introspection data is emitted only when enabled or
      observably used, while panic metadata required by default remains small
      and correct.

- [ ] OM49. The always-required runtime core is minimal (M).
      Today: startup, allocator, strings, ownership, panic and termination are
      coupled to unrelated services.
      Done when: the minimal hosted runtime closure is explicitly defined,
      measured and documented; minimal hello carries only that closure plus
      print dependencies.

- [ ] OM50. Runtime splitting is validated feature by feature (M).
      Today: a missing runtime helper may appear only as a C link error.
      Done when: every OM2 feature test compiles/runs with pruning on; an
      internal runtime dependency checker fails at generation time with the
      missing feature and requiring operation, not at the C linker.

## F. Portable linker dead stripping (OM51–OM60)

- [ ] OM51. Linker garbage-collection capability is detected (S).
      Today: the successful experiment used manual flags; the driver has no
      portable model of which linker is in use.
      Done when: the driver detects GNU ld/lld/MSVC/macOS/WASI capability or
      uses conservative compiler-family defaults, exposes the decision with
      `-v`, and never passes unsupported flags silently.

- [ ] OM52. ELF GCC/clang builds use section GC correctly (S).
      Today: Linux builds use hardening and linker flags but not
      `-ffunction-sections -fdata-sections -Wl,--gc-sections`.
      Done when: supported ELF builds use those flags by default or under the
      selected size policy; output is byte-reduced and the Linux OM7/OM8 gates
      pass.

- [ ] OM53. Windows GNU/lld builds use section GC correctly (S).
      Today: the manual Windows zig/lld experiment shrank minimal hello from
      580,096 to 201,216 bytes, but this is not wired into `fid`.
      Done when: supported Windows GNU/lld builds emit sectioned objects and
      GC them; hello and corpus executables shrink and pass behavioral tests.

- [ ] OM54. MSVC uses the equivalent stripping mechanism (S).
      Today: cl.exe flags handle optimization and reproducibility but not
      function-level linking.
      Done when: `/Gy` and `/OPT:REF` (plus appropriate debug variants) are
      used where supported; behavior and size are recorded against zig/lld.

- [ ] OM55. macOS dead stripping is correct when that target is built (S).
      Today: Mach-O uses a different mechanism (`-dead_strip`) and different
      section semantics.
      Done when: macOS cross-builds use the correct compiler/linker options,
      exported symbols survive, and the size/behavior result is documented;
      tier-one status remains Windows/Linux.

- [ ] OM56. WASI/WebAssembly dead stripping is correct (M).
      Today: WASI has special runtime macros and no full process/socket model,
      so aggressive stripping can expose missing or contradictory stubs.
      Done when: wasm builds use appropriate linker GC, retain exported/start
      symbols, pass the wasm corpus, and report size before/after.

- [ ] OM57. Unwinding, exceptions and panic metadata survive GC (M).
      Today: PE `.pdata`/`.xdata`, ELF unwind frames, logical trace tables and
      crash handlers may carry implicit references that naive GC can break.
      Done when: panic, crash, foreign-thread and unwind tests pass with GC;
      required metadata sections are retained or explicitly grouped; failures
      are diagnosed before release.

- [ ] OM58. The driver has a clear stripping policy (S).
      Today: optimization level, debug mode, size mode and stripping are
      independent ad-hoc choices.
      Done when: default, `--debug`, `--release` and `--size` document whether
      sectioning, GC and symbol stripping apply; user `FIDES_CFLAGS` can
      override without cache confusion.

- [ ] OM59. Cache and reproducibility keys include stripping decisions (S).
      Today: incremental artifacts key on some flags already, but new section,
      GC, visibility and LTO flags can otherwise collide.
      Done when: every flag affecting bytes or link behavior is in artifact
      keys; same-input/same-mode builds remain reproducible and different
      modes never reuse each other's artifacts.

- [ ] OM60. Linker GC delivers a sustained size reduction (M).
      Today: the manual minimal-hello experiment is a 65% reduction versus
      manual normal output.
      Done when: compiler-driven default optimized minimal hello is no larger
      than 260 KB on Windows/Linux after GC alone, with correctness gates green;
      further reductions are attributed separately to pruning/runtime work.

## G. Generate better C (OM61–OM70)

- [ ] OM61. Scalar locals stop going through fake memory slots (L).
      Today: simple integer arithmetic in hello is stored into `alloca` slots
      with `memset`, casts and reloads.
      Done when: non-escaping scalars remain ordinary typed C local variables;
      address-taken/ownership cases stay memory-based; generated C is smaller
      and at least as fast.

- [ ] OM62. Redundant stores, reloads and initializations are eliminated (M).
      Today: values are often zeroed, stored and immediately reloaded even when
      dataflow already proves the value.
      Done when: lowering/codegen emits direct SSA-like C temporaries where
      valid; memory operations drop measurably on corpus programs with no
      aliasing or ownership regressions.

- [ ] OM63. C types carry more precise information (L).
      Today: much generated code uses `void*`, `int64_t` and casts even for
      booleans, narrow integers and known object types.
      Done when: generated C uses closer types where ABI and semantics permit;
      casts drop measurably; strict-aliasing safety is either preserved or the
      required flags remain explicitly justified.

- [ ] OM64. Redundant casts and integer widening/narrowing are removed (M).
      Today: generated expressions chain implementation-width and signedness
      casts that obscure optimization.
      Done when: cast insertion follows a written type rule; no-op and
      semantics-preserving casts are omitted; narrowing/panicking cases have
      differential tests.

- [ ] OM65. Control-flow generation is simplified (M).
      Today: simple branches become verbose basic-block jumps, duplicated
      returns and extra temporaries.
      Done when: structured if/while/match shapes are emitted where they
      preserve semantics; duplicate returns and empty jumps are coalesced;
      C compilers produce smaller CFGs without changing line fidelity.

- [ ] OM66. Wrapper chains and runtime indirection are reduced (L).
      Today: printing and collection operations can pass through generated
      stdlib wrappers, runtime compatibility wrappers and helper layers.
      Done when: hot primitive operations lower directly to the runtime entry
      that implements them when semantics permit; each removed wrapper is
      justified and benchmarked.

- [ ] OM67. Copy/drop/ownership code is optimized before C generation (L).
      Today: copy-on-write, owner moves, drops and temporary lifetime work are
      conservative and obscure to a C compiler.
      Done when: ownership facts remove unnecessary copies/drops and enable
      in-place growth where already proven; leak, use-after-free and aliasing
      gates pass.

- [ ] OM68. Functions and data get useful C annotations (M).
      Today: generated/runtime functions lack consistently correct `static`,
      `const`, pure/const-style or restrict-style information.
      Done when: internal linkage, const data and aliasing annotations are
      correct enough to help the C compiler; no annotation is emitted where
      ownership/aliasing cannot prove it.

- [ ] OM69. Match/switch lowering is efficient (S).
      Today: dense matches may become switches, but the surrounding compare
      chains and type/tag handling can still be verbose.
      Done when: dense integer/enum matches become direct C switches after
      mid-end canonicalization; sparse matches use decision trees; behavior
      and size are measured.

- [ ] OM70. C-codegen quality is benchmarked independently of pruning (M).
      Today: size reductions can hide whether live code itself improved.
      Done when: a fixed live corpus compares instruction count, generated-C
      lines, binary `.text`, runtime performance and compile time before/after
      codegen-quality changes; no regression over 5% is unexplained.

## H. Cheap panic, trace and debug metadata (OM71–OM80)

- [ ] OM71. CN73 moves from line stores to compact static line tables (L).
      Today: minimal hello has 7,143 generated line-store instructions; this
      is instruction overhead in every function.
      Done when: C-backend line mapping is table-driven or otherwise compact,
      exact function/file/line panic output is preserved, and most line-store
      instructions disappear.

- [ ] OM72. Line state is updated only where observation is possible (M).
      Today: line updates occur at source-line transitions even in straight-line
      code that cannot panic or call out.
      Done when: updates occur only before potentially panicking operations,
      calls, suspension points or debugger-observable boundaries while exact
      panic lines remain correct.

- [ ] OM73. Logical frame push/pop overhead is reduced (M).
      Today: every generated function pushes and pops a logical frame, even
      leaf functions whose physical frames or callers would suffice.
      Done when: leaf/elidable frames are omitted where trace accuracy is
      preserved, or represented compactly; inline behavior and CN73 tests are
      part of the proof.

- [ ] OM74. Panic metadata strings are deduplicated and compacted (S).
      Today: file/function names can appear in multiple tables and formats.
      Done when: each distinct string is stored once, tables use compact
      indexes/offsets where profitable, and `.rdata` cost is reported.

- [ ] OM75. Panic detail modes are explicit (M).
      Today: full logical traces are effectively mandatory for C programs.
      Done when: documented modes distinguish full exact traces, compact
      function/line traces and minimal panic output; default remains exact
      unless the user chooses size; mode behavior is tested.

- [ ] OM76. Size mode can omit nonessential introspection (S).
      Today: `--size` exists for native code but does not define what C panic
      or profiling metadata may be dropped.
      Done when: C `--size` has documented metadata tradeoffs, preserves basic
      panic correctness, and measures the byte saving separately from linker
      GC.

- [ ] OM77. Trace correctness is independent of inlining choices (M).
      Today: logical frames were introduced because physical C frames are
      unreliable after optimization/inlining.
      Done when: inlining can increase without losing required logical frames;
      tests cover inlined leaf, cross-function panic, callback and optimized
      release modes.

- [ ] OM78. Profiling anchors and lookup tables are conditional (S).
      Today: `__p_prof_anchor` and function lookup support are emitted as part
      of the standard shape.
      Done when: profiling-only structures are omitted unless profiling or an
      observable lookup needs them; binary-size and profiler tests both pass.

- [ ] OM79. Panic/unwind dependencies are minimized (M).
      Today: logical traces coexist with platform unwinding, crash handlers,
      embedded longjmp paths and core-filtering logic.
      Done when: each mechanism's role is documented, unused mechanisms are
      feature-selected, embedded/longjmp resets remain correct, and no target
      links unwinding support it cannot use.

- [ ] OM80. CN73 byte overhead is reduced by at least 80% (M).
      Today: suite hello grew by roughly 167 KB of `.text`; minimal hello
      carries thousands of line stores.
      Done when: exact traces remain but the marginal executable cost of CN73
      metadata is under 20% of the original increase in optimized output, with
      instruction-count evidence.

## I. User controls and toolchain integration (OM81–OM90)

- [ ] OM81. `fid ccompile --size` is a real mode (S).
      Today: `--size` is meaningful for native output; C users can only guess
      at `--cc-opt s` and C flags.
      Done when: `--size` composes Fides-level pruning, `-Os` or equivalent,
      linker GC, metadata policy and cache keys as one documented mode.

- [ ] OM82. Fides optimization level is distinct from C optimization level (S).
      Today: `--cc-opt` controls clang/gcc, but there is no clean user control
      for the Fides mid-end and pruning pipeline.
      Done when: CLI options or config expose off/fast/size/aggressive Fides
      optimization independently of `--cc-opt`; invalid combinations are
      diagnosed; defaults are documented.

- [ ] OM83. LTO is supported where beneficial (M).
      Today: single-translation-unit builds already see everything, but
      incremental/unit builds compile separate objects and cannot optimize
      across them.
      Done when: supported toolchains can use LTO for unit builds; compile-time,
      memory, size and runtime are measured; unsupported combinations fall
      back safely.

- [ ] OM84. Internal symbols have internal linkage/visibility (M).
      Today: generated functions and runtime helpers may be globally visible,
      inhibiting stripping and polluting library ABIs.
      Done when: non-exported definitions are `static` or hidden where legal;
      exported library functions remain visible; symbol counts and dynamic
      lookup behavior are tested.

- [ ] OM85. Incremental units participate in pruning correctly (L).
      Today: `--inc` cuts output per module/unit; explicit object files are
      linked even if unused, and pruning can invalidate unit boundaries.
      Done when: unit keys account for reachability/optimization mode; unused
      object code is not linked or is section-collectable; cache correctness
      and rebuild sharing are measured.

- [ ] OM86. Optimization artifacts are reproducible and cache-safe (M).
      Today: new flags, environment variables and analysis results multiply
      hidden inputs to output bytes.
      Done when: all such inputs enter cache keys; repeated builds are
      byte-identical; cross-host C output remains deterministic within the
      documented target configuration.

- [ ] OM87. Profile-guided optimization has a coherent C story (L).
      Today: native PGO and mid-end profile use exist in pieces, while C
      compiler PGO is a separate toolchain workflow.
      Done when: the compiler can use Fides profile data before C generation
      and document how it composes with clang/gcc PGO; a benchmark shows a
      real win or the feature remains explicitly experimental.

- [ ] OM88. Cross-target optimization is matrix-tested (M).
      Today: Windows host evidence is strong, Linux evidence is partial, and
      other targets add different runtime macros and linker behavior.
      Done when: Windows x64 and Linux x86_64 are continuously green; Linux
      AArch64/RISC-V, macOS and WASI have documented supported/best-effort
      optimization behavior with tests where infrastructure exists.

- [ ] OM89. Packages and libraries do not defeat pruning (L).
      Today: merged programs, pacts and exported libraries can make everything
      look potentially visible.
      Done when: private package functions are pruned when unreachable,
      public API roots are explicit, dependency features propagate through
      ark metadata, and a multi-package integration test proves it.

- [ ] OM90. Users can understand and control the tradeoff (S).
      Today: there is no single documentation page explaining size, speed,
      debuggability, dynamic lookup and panic detail.
      Done when: `docs/reference/optimization.md` documents modes, flags,
      examples, expected sizes, escape hatches and limitations; examples are
      executed by the guide checker.

## J. Verification, architecture and end state (OM91–OM100)

- [ ] OM91. Optimization correctness tests are first-class (M).
      Today: many optimizer tests are scattered across bootstrap, tooling and
      backend-specific harnesses.
      Done when: `tests/opt/` contains positive, negative and mode-matrix
      tests grouped by optimization layer; `fid test` or CI runs them without
      relying on manual shell archaeology.

- [ ] OM92. Differential fuzzing covers optimized C output (L).
      Today: fuzzing exists elsewhere, but optimized/unoptimized C-output
      equivalence is not continuously fuzzed.
      Done when: generated or mutated programs compare whole versus optimized
      C behavior for a fixed large seed corpus, minimize failures, and file
      miscompile rows with reproducing pass modes.

- [ ] OM93. Every optimization has a proof or validator story (L).
      Today: some native passes have translation validation, rules or SMT
      evidence, but the C-path composition does not.
      Done when: each enabled pass has at least one of targeted semantic tests,
      IR verification, translation validation, rule proof or documented manual
      reasoning; the matrix is visible in docs.

- [ ] OM94. Miscompile triage can isolate the optimization layer quickly (M).
      Today: a failure could come from reachability, iropt, codegen, runtime
      selection, linker GC or toolchain flags.
      Done when: one command builds a matrix disabling one layer/pass at a
      time, records the first bad configuration, and emits a reproduction
      bundle suitable for `docs/verification/miscompile-log.md`.

- [ ] OM95. Optimization does not explode compile time or memory (M).
      Today: C compilation of very large units already forces `-O0` fallbacks;
      extra analysis can make self-hosting worse.
      Done when: compile-time/memory budgets exist for the corpus and compiler
      itself; optimized small-program builds stay within 20% of baseline unless
      a measured runtime/size win justifies them; large-program fallback is
      explicit.

- [ ] OM96. Self-hosting uses the optimized pipeline safely (L).
      Today: the compiler itself is the largest and most important C-path
      program, but also the easiest place for memory/time regressions.
      Done when: compiler `dump-c`/bootstrap builds use the validated pipeline
      where beneficial, stage-0 compatibility remains intact, fixpoint evidence
      is recorded, and bootstrap time/memory do not regress without approval.

- [ ] OM97. Stdlib modularization supports pruning (L).
      Today: core/stdlib coupling and merged runtime structure force broad
      dependencies even when language-level reachability is precise.
      Done when: stdlib modules are factored so leaf facilities do not import
      unrelated subsystems; public behavior is unchanged; module dependency
      graphs and binary sizes show the improvement.

- [ ] OM98. Minimal hello reaches the size target (L).
      Today: linker GC alone gives about 201 KB in the manual experiment; the
      current compiler-produced binary is about 678 KB.
      Done when: default optimized minimal hello is under 150 KB stripped on
      Windows x64 and Linux x86_64, or a dated measurement proves a lower
      honest floor; the result includes correct panic behavior and no dynamic
      escape hatch.

- [ ] OM99. Optimized C performance is not sacrificed for size (L).
      Today: size work could easily hide runtime regressions, while mid-end
      work should improve both.
      Done when: the OM10 benchmark suite is within 5% of the pre-roadmap
      optimized C baseline overall and no kernel regresses over 10% without a
      documented size tradeoff; at least allocation/string/vector kernels show
      improvement or a clear explanation.

- [ ] OM100. The optimized C path becomes the trustworthy default (L).
      Today: C output is large because conservative reachability, wholesale
      emission, a monolithic runtime, no Fides mid-end and missing linker GC
      compound each other.
      Done when: default `fid ccompile` emits only justified runtime/stdlib
      code, runs the validated Fides mid-end, uses portable linker stripping,
      preserves semantic/panic/FFI behavior, meets OM98/OM99, passes tier-one
      CI, and this file's measurement tables are regenerated from release
      artifacts.

## K. Pruning validation and hardening (OM101–OM120)

Created Dec 1 2026 after the first OM31–OM40 implementation pass. That pass
typechecked and cut minimal-hello generated C by 53.8%, but every end-to-end
proof was still missing, one root class (runtime-called `Vec_remove`/
`Vec_reverse`/`Vec_truncate`) was caught only by a failed C compile, and the
final validating compiler could not even build under machine memory pressure.
These goals are the difference between "pruning exists" and "pruning is
trustworthy". They close before OM31–OM40 may flip to `[x]`.

- [~] OM101. A low-memory validation compiler path exists (S).
      Today: `fid emit compiler/main.fd` died at backend emission with an out-of-memory
      panic while other large builds ran; without a validating compiler none of
      the pruning harnesses can run at all.
      Done when: a documented command (tcc split build, `-O0` split units, or
      native emit with documented memory) reliably produces a compiler containing
      the pruning changes on this machine and on a 16 GB runner; the command is
      written in AGENTS.md or the roadmap and has been run once end to end.
      Dec 4: partly done. AGENTS.md now documents the native-emit command and
      memory envelope. `build/fc73/fid-fc73.exe emit compiler/main.fd -o
      build/om5/fid-om5.exe` exited 0 end to end in 499 s under parallel load;
      sampled peak working set was 4.09 GiB and peak private/commit bytes
      5.41 GiB. The produced compiler passed `version`, the OM5 harness and a
      `ccompile --stats` smoke test. Not closed as worded because that exact
      tree has not yet been built once on a 16 GB runner.

- [ ] OM102. Strict prototype compilation is gated (S).
      Today: the first pruned hello failed the C compile with implicit declarations
      of `Vec_remove`, `Vec_reverse` and `Vec_truncate`; strictness is currently
      whatever zig cc happens to enforce.
      Done when: corpus generated C compiles with `-Werror=implicit-function-declaration`
      (and `-Wmissing-prototypes` where applicable) in a scripted check on Windows
      and Linux; a failure names the missing symbol and the edge that should have
      kept it.

- [x] OM103. The dynamic-edge harness is green on the final compiler (S).
      Today: `tests/tooling/om31-prune-check.sh` is written but has never run against
      a compiler containing the pruning changes.
      Done when: the harness passes end to end: dead function/string absent, live
      string present, `FID_C_PRUNE=0` restores the dead function, and spawn,
      function-reference and trait-object outputs are exactly correct.
      Dec 4: `tests/tooling/om31-prune-check.sh` passed end to end with both
      `build/fc73/fid-fc73.exe` and the freshly emitted `build/om5/fid-om5.exe`
      (`om31-prune-check: PASS`). The runs proved the dead function and its
      string absent, the live string present, `FID_C_PRUNE=0` restoration, and
      the spawn/function-reference/trait-object outputs.

- [ ] OM104. Root modes have a test matrix (M).
      Today: exports, interrupt/kernel entries, no-main modules and `--lib` are
      rooted in code but completely untested; a mistake here deletes user ABI.
      Done when: automated tests cover `--lib` (exported symbols present, private
      implementations pruned), `@export` in an executable, a no-main module,
      an `@interrupt` entry and an object-like output; each test has a positive
      and a negative symbol assertion.

- [ ] OM105. Runtime-required symbols are audited automatically (M).
      Today: `cg_runtime_root` is a hand-maintained list; the handwritten runtime
      and generated dispatch already reference `Vec_remove`/`Vec_reverse`/
      `Vec_truncate`, and the list was wrong the first time.
      Done when: a script extracts every Fides-level symbol the handwritten runtime
      and generated dispatch can call, compares it with the effective roots, and
      CI fails on any gap; adding a runtime helper cannot silently drop a symbol
      again.

- [ ] OM106. Write-only globals are eliminated precisely (M).
      Today: any `GlobalAddr` mention keeps a global, so a global that is only
      ever stored to is retained; complex initializers are all conservatively kept.
      Done when: store-only scalar globals are pruned; drop, leak-check and
      allocator-observability semantics for heap-typed globals are explicitly
      decided, documented and tested; initialization order is unchanged for the
      globals that remain.

- [ ] OM107. Extern interface types are precise (M).
      Today: one live extern declaration keeps every struct layout in the module
      because AST types are not translated into IR-level struct usage.
      Done when: extern parameter/return types are mapped to exact struct layouts,
      the keep-all fallback is removed, FFI struct-by-value tests pass, and a
      negative test proves an unrelated layout is absent.

- [ ] OM108. Global initializer observability uses effects, not shape (M).
      Today: every non-literal initializer is retained as "potentially observable",
      including pure ones like a Vec constant built at startup.
      Done when: effect information decides observability; pure unused initializers
      are pruned with their edges; effectful ones keep exact ordering; tests cover
      pure, allocating, I/O and panicking initializers.

- [ ] OM109. Dead initializers do not root functions (S).
      Today: every global initializer is scanned for name edges before liveness,
      so a string in an unused global's initializer can keep a function alive.
      Done when: only initializers of globals that survive (or are observable)
      contribute edges; a negative test proves the dead-initializer case; dynamic
      lookup tests still pass.

- [ ] OM110. Reachability has one shared implementation (L).
      Today: `compiler/reach.fd` (AST), `cg_compute_live` (IR), `cg_unused_link_libs`
      (a second IR traversal), pe88 pruning and iropt deadf each encode roots and
      edges separately; they already disagree.
      Done when: one module defines root kinds and edge kinds with per-stage
      configuration, all five consumers use it or a documented layered interface,
      and a test compares expected sets at each stage on the corpus.

- [ ] OM111. Link-library selection consumes the final live graph (S).
      Today: `cg_unused_link_libs` re-implements its own worklist traversal with
      slightly different rules from `cg_compute_live`.
      Done when: library selection reads the same extern-liveness set computed for
      emission; the duplicate traversal is deleted; link-line tests for used and
      unused libraries pass.

- [ ] OM112. Repeated compilation in one process is correct (S).
      Today: `g_cg_live` and the ancillary sets are global mutable state; `fid serve`
      and the LSP compile many programs in one process.
      Done when: a test compiles alternating pruning/fallback/different programs
      repeatedly in one process and the generated outputs are byte-identical to
      fresh-process outputs; no state leaks across compilations.

- [ ] OM113. Incremental and cached C builds prune identically (M).
      Today: `--inc` split units and the IR cache interact with emission order;
      the cache key now includes reach environment but is untested.
      Done when: cache hit and miss produce byte-identical C, `FID_C_PRUNE=0` and
      `1` never share a cache entry, `--inc` unit marks match emitted symbols, and
      an incremental rebuild test passes.

- [ ] OM114. Missing-callee errors are diagnosable (S).
      Today: a pruning mistake surfaces as a C compile error about an undeclared
      function, far from the cause.
      Done when: when a live emitted body references an omitted symbol, the compiler
      itself reports the callee, the caller, the edge kind that should have rooted
      it (string/fnref/dyn/runtime/callback/export/global-init) and the
      `FID_C_PRUNE=0` workaround, before any C compiler runs.

- [ ] OM115. Pruning composes with the future C mid-end (M).
      Today: OM31 speaks of the "post-mid-end live set" but no mid-end runs on the
      C path yet; when OM21–OM30 land the ordering question reopens.
      Done when: with the C mid-end enabled, liveness is computed after the final
      mid-end pipeline, pre- and post-mid-end pruning are both tested, and no test
      shows a function optimized away yet still emitted or vice versa.

- [ ] OM116. Final executable size evidence exists (S).
      Today: only generated-C size is measured; the pruned hello executable has never
      been produced because the validating compiler is missing.
      Done when: compiler-driven minimal hello executable size is measured on Windows
      x64 and Linux x86_64 and recorded in this file's measurement table, before and
      after, with identical program output.

- [ ] OM117. Medium-program reduction is measured (M).
      Today: only minimal hello is measured; OM40 demands at least 30% on a realistic
      program.
      Done when: a chosen realistic program (a compiler subsystem test or an example
      using collections, strings and I/O) has before/after generated-C and binary
      measurements in this file, meeting or explaining the 30% target.

- [ ] OM118. Pruning is tier-one cross-platform (M).
      Today: all pruning evidence is Windows-only; Linux behavior is unmeasured.
      Done when: the same corpus produces identical live sets and semantically
      correct binaries on Windows x64 and Linux x86_64, wired into the tier-one CI
      lanes.

- [ ] OM119. Registration and definition consistency is checked (S).
      Today: `__p_fns`, `p_thread_register` calls, prototypes and definitions are
      filtered by the same predicate, but nothing proves they can never drift apart.
      Done when: a post-generation checker verifies every registered or tabled symbol
      has a definition and every definition has its needed prototype; a mutation
      test proves the checker catches a drift.

- [ ] OM120. OM31–OM40 close only on evidence (S).
      Today: OM31–OM40 are all `[~]` with implementation but incomplete proof.
      Done when: OM101–OM119 are green, each OM31–OM40 entry's own "Done when" is
      re-read and honestly checked, the checkboxes flip to `[x]` with dated evidence
      links, and this file's measurement tables are regenerated.

## L. Mid-end architecture and correctness (OM121–OM132)

These goals come from the shape of `compiler/iropt.fd`, `compiler/ssa.fd`, `compiler/iropt_me.fd` and the fact that the C and native pipelines still use optimizer output differently. They are about making optimization a reliable compiler layer rather than a collection of passes.

- [ ] OM121. Pass pipelines are declarative and inspectable (S).
      Today: pass order and interaction are embedded in imperative driver code and environment kill switches.
      Done when: each backend uses a named pipeline description; `fid explain` can print the exact ordered passes, repetition count and enabled rewrites; tests compare the printed pipeline with execution.

- [ ] OM122. Every pass has an input/output invariant contract (M).
      Today: individual passes document local intent, but SSA form, block parameters, memory representation and terminator validity are not uniform contracts.
      Done when: each pass declares required and preserved invariants; a debug pipeline validates them at pass boundaries; violations name the pass and invariant.

- [ ] OM123. Checked arithmetic has one semantic lattice (M).
      Today: checked overflow, wrapping operations, unchecked hints and removable pure arithmetic are encoded in several places.
      Done when: one representation distinguishes may-panic, wrapping, unchecked-proven and poison-free arithmetic; C, native and interpreter tests all agree on edge cases.

- [ ] OM124. The IR interpreter is the optimization oracle (M).
      Today: backend differential tests are strong, but there is no fast oracle for comparing pre- and post-pass IR on directed inputs.
      Done when: a harness evaluates original and optimized IR on generated inputs, compares results, panics and allocation-visible behavior, and is wired into optimization tests.

- [ ] OM125. Pass effectiveness is measured per pass (S).
      Today: `FID_IROPT_STATS` counts some activity, but there is no standard cost/benefit report.
      Done when: each pass reports instructions removed, instructions added, compile time and peak memory; the report is stable enough for CI regression comparisons.

- [ ] OM126. Optimization reaches deterministic fixed points (M).
      Today: pass repetition is partly heuristic; output can depend on manually chosen iteration counts.
      Done when: iterating a pipeline to a fixed point is deterministic and bounded, with cycle detection; output is byte-identical across platforms and process scheduling.

- [ ] OM127. Pass memory use is bounded by design (M).
      Today: large self-hosted modules already stress commit charge; some analyses clone whole functions or modules.
      Done when: hot passes use indexed bitsets or persistent deltas rather than repeated whole-module copies; a compiler-module benchmark records peak memory before and after.

- [ ] OM128. Generic instances keep useful optimization provenance (M).
      Today: monomorphized functions carry little information about the source generic, type arguments and duplication cost.
      Done when: instances record provenance without affecting correctness; reports can group optimization and size cost by generic origin; dead-instance tests remain green.

- [ ] OM129. Inlining uses one cost model everywhere (M).
      Today: profitability heuristics are spread across inline-related passes and backend assumptions.
      Done when: one cost model accounts for size, panic fidelity, checked operations, ownership traffic, coldness and target; its decisions are explainable and regression-tested.

- [ ] OM130. Pass-order interactions are matrix-tested (M).
      Today: kill switches prove some passes optional, but pairwise order interactions are mostly unknown.
      Done when: a scripted matrix flips selected pass pairs and individually disables passes on a semantic corpus; unexpected output differences are blocking failures.

- [ ] OM131. Optimization explanations are actionable (S).
      Today: `fid explain` exposes selected decisions, but users cannot reliably connect a missed optimization to a cause.
      Done when: for representative missed scalar, branch, copy/drop and inline cases, output names the blocking alias, effect, ownership or panic constraint.

- [ ] OM132. The mid-end has a dedicated regression corpus (S).
      Today: optimization coverage is mixed into broad bootstrap tests.
      Done when: `tests/midend/` or an equivalent corpus contains small directed cases per pass with exact IR or generated-output expectations and runs in normal verification.

## M. Scalar, memory and dataflow optimization (OM133–OM145)

`lower.fd` still represents many scalar locals through alloca/load/store memory even when SSA promotion later removes much of it. These goals close the remaining representation and dataflow gaps without weakening zeroization, persistence or panic behavior.

- [ ] OM133. SSA promotion coverage is complete and reported (M).
      Today: promotion handles plain locals, but unsupported shapes disappear into generic memory behavior with no report.
      Done when: every non-promoted alloca is classified by reason; the common supported cases are promoted; `fid explain --alloc` reports the exact blocker.

- [ ] OM134. Dead allocas are removed after promotion (S).
      Today: optimized IR can retain allocas whose loads and stores were already eliminated.
      Done when: unused stack slots are deleted when not visible to zeroize, persistence, debug or drop machinery; IR tests assert their absence.

- [ ] OM135. Global value numbering is available (M).
      Today: local rewrite rules and CSE catch only part of the redundancy exposed after SSA conversion.
      Done when: pure arithmetic, comparisons, conversions and address calculations participate in scoped or global value numbering; checked/panicking operations are not speculated incorrectly.

- [ ] OM136. Loads forward values across simple CFG joins (M).
      Today: store forwarding is strongest inside a block; values stored on all simple predecessors are reloaded.
      Done when: loads are replaced by block parameters or selected values when every predecessor stores the same SSA value; conflicting predecessors remain memory-based.

- [ ] OM137. Stores sink toward their last use-free interval (M).
      Today: early stores can keep memory traffic alive across calls and branches even when the stored value is not yet observable.
      Done when: non-escaping scalar stores move closer to first reads without crossing panic-observable or debug-observable boundaries; differential tests cover panic paths.

- [ ] OM138. Memory idioms are recognized (M).
      Today: byte loops, repeated stores and small copies can hide `memset`/`memcpy` shapes from both backends.
      Done when: canonical loops lower to explicit memory intrinsics where semantics match; size and alignment preconditions are checked; cross-target output is unchanged.

- [ ] OM139. Stack slots are lifetime-colored (M).
      Today: separate allocas can remain live simultaneously even when their lifetimes do not overlap.
      Done when: non-interfering slots share stack space only when size, alignment, zeroization and debug semantics permit; frame-size measurements improve on directed cases.

- [ ] OM140. Small aggregates are scalarized (L).
      Today: small structs and fixed arrays often stay memory objects even when fields are independently scalar.
      Done when: non-escaping aggregates are split into scalar SSA values; ABI, layout, union/enum and aliasing exceptions are explicit; aggregate-heavy tests show fewer memory operations.

- [ ] OM141. Enum payload access avoids generic memory paths (M).
      Today: enum tags and payloads rely on carefully hand-maintained layout and bitcast paths.
      Done when: direct typed tag/payload accesses are generated where layout permits; niche cases remain correct; endianness and unaligned-access rules are documented and tested.

- [ ] OM142. Bounds-check elimination is generalized (M).
      Today: counted-loop reasoning helps selected Vec accesses, but index relationships outside that shape are not widely used.
      Done when: dominance-based range facts eliminate redundant checks in loops, slices and repeated indexing; every removed check has a machine-checkable proof witness.

- [ ] OM143. Integer range analysis exists as a reusable analysis (L).
      Today: individual passes infer narrow facts locally, with no shared range lattice.
      Done when: ranges propagate through arithmetic, comparisons, casts and loop phis; overflow and wrap semantics are represented exactly; users include bounds, division and conversion optimization.

- [ ] OM144. Division and remainder lowering is systematically optimized (M).
      Today: some constant division is strength-reduced, but zero checks, sign correction and narrow cases remain backend-specific.
      Done when: division by constants uses correct multiply/shift sequences for every integer type and target; division-by-zero semantics remain exact through interpreter/C/native tests.

- [ ] OM145. Zero-initialization elimination is control-flow aware (M).
      Today: clearing memory is locally conservative and can survive even when overwritten on every path.
      Done when: definite-assignment analysis removes provably overwritten zeroing across branches and loops; uninitialized reads, panic paths and `@zeroize` behavior remain correct.

## N. Control flow, calls and dispatch (OM146–OM155)

The IR already forms multiway branches late, while generated C still uses many labels and gotos. These goals make control flow and dispatch smaller without sacrificing line fidelity or constant-time annotations.

- [ ] OM146. CFG canonicalization is a separate verified pass (M).
      Today: empty blocks, duplicate edges and unreachable blocks are handled opportunistically by consumers.
      Done when: one pass canonicalizes unreachable code, edge order and empty blocks; CFG verification passes before and after; downstream passes can rely on the shape.

- [ ] OM147. Jump threading is semantics-preserving (M).
      Today: jumps through empty or forwarding blocks survive into generated code, although some logical line updates may sit in those blocks.
      Done when: forwarding blocks are bypassed only when line, panic, profiling and coverage observations are preserved or proven unobservable; mutation tests cover CN73 interactions.

- [ ] OM148. Branch probabilities are explicit metadata (M).
      Today: hot/cold knowledge is scattered across profile use, panic paths and layout hints.
      Done when: branches and switches carry optional probability metadata with a defined merge/update semantics; C and native layout consume the same facts.

- [ ] OM149. Match lowering uses a density-aware cost model (M).
      Today: compare chains can become switch-like IR, but density, target cost and C/native differences are not unified.
      Done when: dense integer/enum matches become jump-table-friendly switches and sparse matches become balanced trees or hybrid forms according to measured target cost; tests cover boundary densities.

- [ ] OM150. Enum tests avoid repeated tag loads (S).
      Today: nested matches can reload and recompare the same tag through memory or duplicated IR.
      Done when: repeated tag extraction is commoned when aliasing and mutation rules allow; generated output shows one tag read per immutable decision chain.

- [ ] OM151. Guaranteed tail calls are exploited (M).
      Today: tail-position calls generally keep ordinary frame setup and trace behavior.
      Done when: sibling/tail-call optimization is applied where ABI, ownership drops, trace fidelity and target rules permit; recursion and panic tests document the cases that must not tail-call.

- [ ] OM152. Trait-object calls are devirtualized when closed (L).
      Today: dynamic dispatch conservatively roots many method implementations.
      Done when: exact-type, finite-type-set and whole-program devirtualization replace indirect calls where proven; unreachable implementations no longer root merely because of the erased indirect call.

- [ ] OM153. Closure direct calls are propagated (M).
      Today: closure environments and indirect calls obscure simple cases where the callee is constructed and used locally.
      Done when: closure creation/use chains are tracked enough to direct-call known functions; capture layout and ownership behavior remain unchanged; dynamic cases keep the generic path.

- [ ] OM154. Hot/cold block layout is coherent across backends (M).
      Today: panic, cold annotations and profile information influence different backends unevenly.
      Done when: one layout analysis orders hot paths first and cold paths last with target-specific cost input; generated C and native output both expose measurable layout improvements or documented parity.

- [ ] OM155. Structured control flow is recovered for C when safe (L).
      Today: generated C uses labels and gotos even for loops and branches that came from structured source.
      Done when: reducible CFGs can emit nested C control flow without changing line fidelity; irreducible CFGs remain goto-based; readability and compile-time metrics are recorded.

## O. Ownership, copy, drop and allocation (OM156–OM168)

Proposal 0004 and the in-progress owned-call work are central to Fides. These goals turn ownership from a correctness mechanism into a precise optimization input while keeping leak, double-free and aliasing gates red-line requirements.

- [ ] OM156. The ownership transfer contract is machine-checked (M).
      Today: ownership behavior is documented in prose and implemented across lowering/runtime helpers, but the transition matrix is implicit.
      Done when: a written matrix of copy/share/lend/adopt/move/drop transitions is encoded in tests or a checker; violations in IR are rejected with useful diagnostics.

- [ ] OM157. Owned-call rewriting is complete and validated (L).
      Today: EV8-style `x = f(x)` adoption is partial, excludes defer cases and depends on exact shapes.
      Done when: all safe ownership-consuming call shapes are rewritten or classified; leak, use-after-free, aliasing and defer tests pass on every backend; missed cases are explainable.

- [ ] OM158. Drops sink toward last use (M).
      Today: owners are commonly dropped at scope end even when the value is dead much earlier.
      Done when: drops move after final uses without crossing observable panic, region-end, task or aliasing boundaries; peak-memory benchmarks improve and leak gates remain exact.

- [ ] OM159. Adjacent drops are merged into bulk operations (M).
      Today: collections and aggregates often drop fields or elements one at a time through repeated runtime calls.
      Done when: provably homogeneous contiguous drops become bulk memory operations; heterogeneous or externally visible drops remain ordered; timing and correctness tests cover shared ownership.

- [ ] OM160. Reference-count operations cancel across simple call boundaries (M).
      Today: local share/drop pairs can be removed, but pairs separated by calls or ownership transfers often survive.
      Done when: interprocedural ownership summaries eliminate redundant count traffic without changing destruction order; recursive, cyclic and callback cases are tested.

- [ ] OM161. Copy-on-write uniqueness checks are minimized (M).
      Today: shared-until-write collections can repeatedly test ownership state in loops or nested writes.
      Done when: uniqueness facts are cached in IR where mutation cannot invalidate them; repeated writes pay one check; aliasing and snapshot behavior are unchanged.

- [ ] OM162. Region escape proofs become more precise (L).
      Today: region safety is partly runtime/scoped discipline, with compile-time escape checking incomplete.
      Done when: region references have a defined static lifetime relation; common nested-region and return cases are accepted or rejected correctly; no unsafe runtime workaround replaces proof.

- [ ] OM163. Region bulk allocation and release are optimized (M).
      Today: region-backed values may still perform object-by-object allocation and teardown in shapes the region could handle together.
      Done when: size-known groups allocate in batches and release wholesale where constructors/destructors permit; allocator accounting and leak reporting remain exact.

- [ ] OM164. Small collection representations have written semantics (L).
      Today: Vec/string layout is optimized in selected fast paths, but small-object representation is fixed and wrapper-heavy.
      Done when: any small-string/inline-vector representation has explicit layout, aliasing, ownership and ABI rules; threshold choices are measured rather than guessed.

- [ ] OM165. Allocation reuse is recognized safely (M).
      Today: drop-then-allocate patterns usually return memory to general allocator paths even when size and lifetime match.
      Done when: provably dead buffers are reused for same-shape allocations without making reuse observable except through performance; sanitizers and leak tools still see correct ownership.

- [ ] OM166. Allocator size-class selection is compile-time assisted (M).
      Today: allocation size and type information is often dynamic even when statically obvious.
      Done when: constant-size allocations carry size-class/type hints through IR; runtime fallback remains correct; allocator microbenchmarks show reduced metadata or branching.

- [ ] OM167. Leak checking has a zero-cost release architecture (M).
      Today: ownership bookkeeping useful to leak and memory modes can be difficult to separate from normal execution.
      Done when: release binaries omit leak-only bookkeeping where no observable behavior requires it; `--leaks` remains exact through an explicit instrumented mode.

- [ ] OM168. Ownership metadata in runtime objects is minimized (L).
      Today: collection headers and owner metadata carry conservative fields needed by several modes.
      Done when: feature-dependent object layouts are documented; fields used only by debug/leak/region modes are conditional or compacted; ABI consequences are explicit and tested.

## P. C type quality, calls and ABI (OM169–OM178)

Generated C still uses generic word representations in many places because the runtime layout is word-oriented. These goals make C types precise where the representation contract permits, without confusing logical type with storage type.

- [ ] OM169. The generated-C type lattice is written down (S).
      Today: IR types, word-layout types, vector element types and C types are related by local special cases.
      Done when: one document and one implementation map each IR type to canonical C representation, storage representation and conversion rule; codegen mutations test the rule.

- [ ] OM170. Narrow integer arithmetic is exact and economical (M).
      Today: narrow values often widen to `int64_t`, operate, cast back and rely on canonicalization.
      Done when: widen/operate/truncate chains are simplified only under a proven sign, width and overflow rule; exhaustive narrow-integer differential tests pass.

- [ ] OM171. Boolean representation is canonicalized (S).
      Today: bool values can pass through integer-like casts and comparisons in several representations.
      Done when: generated C uses one documented bool invariant; non-canonical input points are explicit; redundant normalization is removed and cross-backend bit tests pass.

- [ ] OM172. Signed and unsigned comparisons are simplified correctly (M).
      Today: comparison emission includes casts and helper selection that can obscure already-correct operand types.
      Done when: redundant same-type casts vanish, signedness conversion chains are algebraically simplified where proven, and boundary-value tests cover every integer pair.

- [ ] OM173. Dead environment parameters are eliminated (L).
      Today: nearly every generated Fides function has a leading environment parameter for ABI uniformity.
      Done when: functions proven neither closures nor dynamically called use signatures without unused environment words internally; public, callback and name-registered ABI remains unchanged.

- [ ] OM174. Internal calling conventions are deliberately chosen (L).
      Today: internal convention support exists, but generated C mostly follows the uniform user-level ABI.
      Done when: static internal functions can use narrower exact C signatures and struct passing where safe; exported/thread/dynamic wrappers convert at boundaries; ABI tests cover every mode.

- [ ] OM175. Constants propagate through runtime wrapper boundaries (M).
      Today: wrappers receive repeated constant layout/type arguments that are invisible to the runtime implementation.
      Done when: specialized wrapper variants or inlined fast paths fold constant element sizes, type ids and flags; ownership and dispatch behavior stay identical.

- [ ] OM176. Function references avoid tables when statically exact (M).
      Today: function values and registration tables preserve flexibility even in direct, known-callee cases.
      Done when: exact function references lower to direct addresses or direct calls; registration is reserved for genuine name lookup and dynamic ownership cases.

- [ ] OM177. Hot string operations have typed fast paths (M).
      Today: many string operations pass through generic word-based runtime helpers even when length/encoding/category is known.
      Done when: length, equality, concat and byte-copy fast paths are specialized safely; UTF-8 and aliasing rules remain explicit; micro and integration tests record improvements.

- [ ] OM178. Printing lowers without generic dispatch where typed (M).
      Today: print special cases exist, but compound values and line locking still go through indirect combinations.
      Done when: statically typed print trees lower to direct primitive writes under one lock acquisition; ordering, flushing, panic behavior and `println` pairing are unchanged.

## Q. Runtime fast paths and fixed overhead (OM179–OM186)

The handwritten runtime is correct but conservative. These goals reduce fixed per-program and per-operation cost only after runtime ownership/layout invariants are explicit.

- [ ] OM179. Every hot runtime helper has an inline-versus-call audit (S).
      Today: some helpers are handwritten C, some are Fides functions, and some are special-cased by codegen without a unified cost rationale.
      Done when: hot helpers are classified as always-inline, compiler-inline, runtime-call or cold; measurements justify each class.

- [ ] OM180. Typed Vec fast paths cover all scalar element kinds (M).
      Today: typed vector inlining is partial and depends on layout-code recognition.
      Done when: all integer, float, bool and pointer-like element kinds have correct fast paths; tagged/owned/compound kinds fall back explicitly; endianness is tested.

- [ ] OM181. Print locking is conditional and composable (M).
      Today: line-lock pairing protects output even for writes that cannot interleave or programs with no concurrency.
      Done when: single-threaded and non-interleaving cases use a proven cheaper path; concurrent output ordering remains exactly defined and stress-tested.

- [ ] OM182. Allocation fast paths are inlined selectively (M).
      Today: small-object allocation crosses generic runtime calls even for obvious size-class cases.
      Done when: fast-path allocation is inlined where allocation semantics and failure behavior are preserved; slow paths remain cold; leak/allocator statistics stay correct.

- [ ] OM183. Trace frames avoid repeated dynamic initialization (M).
      Today: logical frames perform per-entry setup and per-line stores even when static information dominates.
      Done when: immutable frame components are static or table-driven; dynamic state is minimal; recursive, threaded and panic cases keep exact traces.

- [ ] OM184. Panic paths are physically cold (S).
      Today: panic checks and handling are interleaved through ordinary runtime and generated control flow.
      Done when: panic bodies, formatting and metadata are in cold sections/functions on targets that support them; normal-path measurements improve or are unchanged with smaller `.text`.

- [ ] OM185. Thread runtime initialization is lazy but deterministic (M).
      Today: concurrency support can be initialized or retained in programs that never spawn.
      Done when: first-use initialization is race-free and deterministic; non-concurrent programs omit or bypass it; failure ordering is documented.

- [ ] OM186. OS service wrappers cache only provably stable state (S).
      Today: process/environment/time/thread information has wrapper layers whose cacheability is implicit.
      Done when: mutation, thread-safety and capability rules define what may be cached; incorrect caching is impossible by construction; platform tests cover environment mutation.

## R. Native-backend parity and shared lowering (OM187–OM194)

The native backends already run stronger machine-level passes. These goals make native and C share semantics and analyses while preserving target-specific innovation.

- [ ] OM187. Target-independent lowering primitives are shared (M).
      Today: arithmetic legality, checked operations, memory ordering and ABI lowering are rediscovered in separate backends.
      Done when: a shared target-description layer exposes operation costs, widths, alignment and calling constraints; C and native backends consume it consistently.

- [ ] OM188. C/native optimization parity is reported automatically (S).
      Today: it is hard to know whether a missed optimization belongs to the mid-end, C backend or native backend.
      Done when: a report compares normalized IR and final operation counts per backend on the corpus; intentional differences are annotated.

- [ ] OM189. ABI behavior has executable oracle tests (M).
      Today: record/callback ABI bugs show that signatures and layout assumptions can drift by target.
      Done when: generated C FFI oracles call Fides functions with every scalar/record shape on each tier-one target; failures isolate caller, callee or callback conversion.

- [ ] OM190. Backend peepholes run after semantic optimization (S).
      Today: target peepholes can duplicate work that a canonical mid-end form would have eliminated everywhere.
      Done when: machine peepholes consume canonical optimized IR and are reserved for target-specific instructions; duplicated mid-end rewrites are removed.

- [ ] OM191. SIMD lowering has a portable abstraction (L).
      Today: vectorization and `@simd` behavior are split across target-specific encoders and checked-op logic.
      Done when: a small portable vector IR maps to SSE/AVX/NEON/RISC-V/WASM or scalar fallback with identical semantics; lanes, widening and overflow behavior are tested.

- [ ] OM192. WASM memory and type lowering is precise (M).
      Today: pointer width, linear memory, extern thunks and word representation make WASM a special case scattered through codegen.
      Done when: WASM pointer/memory rules are centralized; generated wasm and WASI output use correct widths without blanket casts; Node/browser harnesses cover callbacks.

- [ ] OM193. AArch64 and RISC-V optimization reaches x86 parity (L).
      Today: x86 receives the deepest encoder and peephole attention.
      Done when: instruction selection, addressing modes, conditional operations, division and vector lowering have parity reports; no semantic-only optimization is x86-specific.

- [ ] OM194. Cross-target codegen has a semantic oracle corpus (M).
      Today: cross-target tests compare program outputs, but not always low-level edge behavior.
      Done when: integer edges, float bits, alignment, calling, panic and concurrency cases run under qemu/native/WASM with identical specified outcomes; failures are tiered by backend maturity.

## S. Compile time, incrementality and reproducibility (OM195–OM204)

Optimization must not make the self-hosted compiler too slow or memory-hungry to build itself. These goals protect the development loop.

- [ ] OM195. Whole-program compile time has a hard regression budget (M).
      Today: compile speed is measured in pieces, but optimization additions can regress end-to-end time unnoticed.
      Done when: a fixed source corpus records parse/check/lower/optimize/codegen/link time; CI fails beyond documented percentage budgets per stage.

- [ ] OM196. Optimization memory has a hard budget (M).
      Today: memory pressure is discovered through failed self-hosted builds.
      Done when: pass-level and total peak memory are recorded on compiler-sized input; budgets protect a 16 GB runner and this machine's commit-charge constraint.

- [ ] OM197. Optimization results participate safely in incremental caching (L).
      Today: cache keys and unit splitting are sensitive to pipeline choice but do not model pass-level invalidation precisely.
      Done when: optimization inputs are explicit in cache keys; unchanged units reuse optimized IR safely; fallback and pipeline changes never share stale output.

- [ ] OM198. Parallel optimization is deterministic and race-free (L).
      Today: parallelism exists in parts of the compiler, but optimizer global state and mutable module structures limit safe scaling.
      Done when: function-level passes can run in parallel with deterministic merge order under race checking; output is byte-identical to sequential output.

- [ ] OM199. Function ordering is stable under optimization (S).
      Today: reachability, PGO and inlining can alter emission order in ways that affect reproducibility and cache hit rate.
      Done when: ordering rules are explicit, stable across platforms and included in reproducibility tests; profile ordering is deterministic for tied scores.

- [ ] OM200. Duplicate generic instances are coalesced when legal (M).
      Today: monomorphized copies can differ only by names, provenance or layout-compatible types.
      Done when: identical instances are merged only when type identity, drop behavior and function identity semantics permit; binary size reductions are measured.

- [ ] OM201. Comptime evaluation is memory-disciplined (M).
      Today: comptime expansion can create large temporary structures whose cost is not budgeted separately.
      Done when: comptime has explicit memory/time limits, accounting and cache reuse; failures are deterministic diagnostics rather than machine-dependent OOMs.

- [ ] OM202. PGO can select pass intensity (M).
      Today: profile data mainly affects order/layout, not how much optimization a function receives.
      Done when: hot functions receive deeper optimization and cold functions cheaper size-oriented treatment under a reproducible policy; profile corruption never changes semantics.

- [ ] OM203. Size and speed modes have a conflict matrix (S).
      Today: size, speed, debug, panic-detail and stripping choices interact implicitly.
      Done when: supported combinations are enumerated, invalid combinations diagnosed, and each combination has a documented expected output artifact shape.

- [ ] OM204. The self-host fixpoint includes optimized output (L).
      Today: fixpoint evidence concentrates on compiler correctness and does not necessarily exercise the final optimized pipeline equally.
      Done when: stage 2/stage 3 or an agreed artifact comparison covers the optimized pipeline; unavoidable nondeterminism is isolated and documented.

## T. Semantic security, advanced analysis and end state (OM205–OM220)

Fides' differentiators are effects, capabilities, regions, constant-time/secret annotations and custom semantics. These goals make them optimization inputs rather than annotations that optimization must merely avoid breaking.

- [ ] OM205. Purity inference is interprocedural and conservative-correct (M).
      Today: effects are declared or approximated, but pure/impure knowledge is not fully exploited across calls.
      Done when: purity and effect summaries propagate through direct, generic and closure calls; pure operations can reorder/remove only under explicit effect rules; dynamic dispatch stays conservative.

- [ ] OM206. Capability checks are eliminated after proof (M).
      Today: capability enforcement is necessary security machinery, but repeated checks can be redundant in a straight-line capability flow.
      Done when: dominance-based proof removes duplicate checks without moving capability acquisition or weakening revocation semantics; security tests include adversarial control flow.

- [ ] OM207. Constant-time annotations constrain every optimization (M).
      Today: `@constant_time` is respected by some backend choices, but mid-end rewriting can still alter instruction shape.
      Done when: secret-dependent branches, selects, division, memory indexing and instruction substitution have a written forbidden-transform list; native inspection tests verify it.

- [ ] OM208. Secret and zeroize values are optimization barriers by contract (M).
      Today: `@secret`, `@sensitive` and `@zeroize` exclude selected memory optimizations in scattered logic.
      Done when: one barrier model defines which copies, rematerializations, dead-store removals and register spills are legal; a validator rejects forbidden residual copies.

- [ ] OM209. Concurrency effects bound reordering precisely (L).
      Today: spawn/task/shared-state behavior limits optimization conservatively, but not through one memory/model specification.
      Done when: Fides has a written concurrency memory model sufficient for compiler reordering; atomics, task spawn/join, shared ownership and effects map onto it; litmus tests exist.

- [ ] OM210. Async and task lowering exposes optimization structure (L).
      Today: task and async machinery uses runtime lookup, closures and heap state that obscure direct control flow.
      Done when: state-machine or explicit-frame lowering exposes local control/data flow where possible; dynamic lookup remains only for genuinely dynamic spawn-by-name cases.

- [ ] OM211. Allocator observability is formally defined (M).
      Today: optimization must guess whether allocation order, reuse or failure can be observed by leak tools, statistics or custom allocators.
      Done when: allocation operations carry observability/effect annotations; optimizing allocation order or reuse has precise legal conditions and tests for custom allocators.

- [ ] OM212. Panic observability is formally defined (M).
      Today: line stores, frames, panic messages and abort behavior constrain optimization through accumulated special cases.
      Done when: the exact observable panic contract is written per mode; line/column, stack, output and termination behavior have differential tests before and after each pass.

- [ ] OM213. Generated C is audited for undefined behavior (M).
      Today: casts, aliasing, unaligned access, integer conversion and object lifetime are reviewed manually.
      Done when: generated C passes UBSan/ASan/strict-aliasing lanes on a directed corpus; exceptions are isolated behind documented implementation-defined boundaries.

- [ ] OM214. The compiler warns about optimization pessimizations it cannot fix (S).
      Today: users receive little feedback when source shape defeats ownership, inlining or region optimization.
      Done when: opt-in diagnostics identify common pessimizations with suggested source changes; no diagnostic fires on the standard library or compiler without triage.

- [ ] OM215. Rewrite rules are mined from real missed optimizations (L).
      Today: rewrite rules are hand-authored from known algebraic shapes.
      Done when: corpus mining finds repeated missed expressions; proposed rules are validated by the solver and differential tests before being enabled.

- [ ] OM216. Egraph optimization is terminating and measurable (L).
      Today: equality saturation/rewrite machinery exists but requires careful ordering, cost and blow-up control.
      Done when: eclass extraction has a written cost model, node/fuel limits, deterministic output and proof that exported expressions obey panic/effect ordering.

- [ ] OM217. Solver-proven rewrite coverage expands beyond arithmetic (M).
      Today: solver validation focuses on selected arithmetic/bit rules.
      Done when: integer conversions, comparisons, memory-offset arithmetic and selected ownership-neutral rewrite rules have machine-checked proofs or documented counterexamples.

- [ ] OM218. Speculative optimization uses guards deliberately (L).
      Today: devirtualization, type specialization and value specialization are mostly static-only.
      Done when: profile-directed speculative forms use explicit guards and fallback paths where semantics permit; guard cost and wrong-speculation behavior are measured.

- [ ] OM219. Cross-module optimization uses a stable Fides-IR interface (L).
      Today: whole-program optimization is easiest inside one compilation unit; packages and libraries can hide optimization facts.
      Done when: package artifacts carry enough typed IR/metadata for legal inlining, devirtualization and pruning without exposing unnecessary source; compatibility/versioning rules are defined.

- [ ] OM220. Optimized Fides has public end-state evidence (L).
      Today: performance and size evidence is spread across changelogs, benchmark notes and partial measurements.
      Done when: one reproducible report compares Fides unoptimized, Fides optimized, C, Rust and Zig on fixed semantic benchmarks across tier-one targets, including binary size, runtime, compile time, memory and correctness evidence; the roadmap is updated from that report.


## Immediate order of attack

Do not start all sections in parallel. The safest order is:

1. **OM1–OM10:** build measurement and semantic gates first.
2. **OM51–OM60:** wire linker GC behind an explicit mode. This is the cheapest
   large win and quantifies how much dead code exists, but it must not become
   the excuse for keeping bad reachability.
3. **OM11–OM20 and OM31–OM40:** make reachability honest and stop emitting
   dead Fides IR. **OM101–OM120 run alongside this step:** the pruning already
   written must be validated and hardened before anything else is built on it.
4. **OM41–OM50:** split the runtime. This attacks the fixed cost that remains
   after dead Fides functions are gone.
5. **OM21–OM30:** enable the mid-end once pruning is correct, because a smaller
   IR graph makes optimization faster and easier to validate.
6. **OM61–OM80:** improve the quality and metadata cost of the code that
   remains.
7. **OM81–OM100:** integrate, fuzz, tune and prove the final default.
8. **OM121–OM145:** make the mid-end and dataflow layer a verified foundation
   before adding more backend-local cleverness.
9. **OM146–OM178:** use that foundation for control-flow, ownership, allocation,
   call ABI and generated-C quality improvements.
10. **OM179–OM204:** reduce runtime fixed costs, keep native backends in parity
    and protect compile time, memory and reproducibility.
11. **OM205–OM220:** exploit Fides-specific semantics — effects, capabilities,
    regions and security annotations — and publish end-state evidence.

The first big milestone should be a compiler-driven minimal hello around
**200–260 KB** with correct behavior, primarily through linker GC plus honest
pruning. The second milestone should be **under 150 KB** after runtime feature
splitting and metadata compaction. Chasing under 72 KB (Zig-like C) before
correctness, runtime modularization and panic metadata are understood would
be vanity, not engineering.

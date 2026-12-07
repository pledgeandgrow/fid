# Optimisation Roadmap — only the code a program needs, and a real C mid-end

> Finished goals (5) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/optimisation-roadmap.md](done/optimisation-roadmap.md). This file keeps the open and partly done ones.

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

- [~] OM6. A size budget gate exists (S).
      Dec 4: scripts/size/budget-check.sh with tests/opt/size-budget.txt (75 dated lines; fails over +2%, UPDATE=1 needs a REASON); a simulated +2.5% fails it. size.yml gates elf and wasm. Left: a CI run (the budgets were measured on Windows; elf sizes vary by 80 bytes between runs).
      Today: nothing rejected the roughly 167 KB CN73 suite-hello growth.
      Done when: CI builds the OM2 corpus in the default optimized mode,
      records exact sizes, and fails on a regression over 2% unless the entry
      and budget file carry a dated justification.

- [~] OM7. Optimized and unoptimized C outputs are semantically compared (M).
      Dec 4, sixth batch (written, not yet built or run):
      tests/tooling/om7-c-modes-diff-check.sh builds tests/opt/corpus and up
      to LIMIT=200 suite programs (an `Expected output:` block, none of
      threads, tasks, clocks, random numbers, sockets, processes, the
      environment, files or C libraries) with `fid ccompile` whole
      (FID_C_PRUNE=0, the reference), pruned, FID_C_IROPT=1 and --size, and
      compares stdout, stderr (addresses masked) and the exit status with the
      whole build's. Left: running it on Windows and Linux.
      Today: one linker-GC hello smoke test passed; that is not a proof.
      Done when: the OM2 corpus and at least 200 suitable bootstrap tests are
      built whole and pruned/optimized on Windows and Linux, comparing stdout,
      stderr and exit status with intentional nondeterminism excluded.

- [~] OM8. Panic and trace fidelity are gated under optimization (M).
      Dec 4, sixth batch (written, not yet built or run):
      tests/tooling/om8-panic-modes-check.sh runs, in each C mode (pruned,
      FID_C_PRUNE=0, FID_C_IROPT=1, both, --size), the CN73 harness on the c,
      c0 and cg backends and three new programs in tests/tooling/om8: a panic
      three calls deep (place and every frame's line), a panic on a spawned
      thread (the thread's function and line), and a panicking line far into
      its function after foldable code. No relaxed mode exists. Left: running
      it.
      Today: CN73 passes before C optimization; linker GC, inlining and frame
      elision can each break it differently.
      Done when: the CN73 harness plus nested, foreign-thread and nonzero-line
      panic cases pass in every default optimization mode; any relaxed mode is
      explicit and off by default.

- [~] OM9. Dynamic and indirect reachability behavior is gated (M).
      Dec 4, sixth batch (written, not yet built or run):
      tests/tooling/om9-dynamic-reach-check.sh: positive cases, through `fid
      explain --reach` and a ccompile build compared with `fid run`, for an
      executor spawn by a constant name, a function reference, a dyn trait
      call, a C callback (test_c_callback.fd), an @export, an @interrupt
      handler, a global's initializer and a string seen before a live lookup
      (OM16); negative cases for a dead function and a string with no lookup;
      FID_C_STR_ROOTS=all restores the old rule; FID_C_REGISTER_ALL=1, the
      escape hatch, runs a program that builds a function's name at run time.
      Left: running it; trait objects in a library.
      Today: spawn-by-name, executors, function references, dynamic trait
      calls, C callbacks, exports, interrupt handlers and string-named
      functions are easy to lose silently.
      Done when: positive and negative tests for each mechanism pass; a
      documented whole-program escape hatch remains for genuinely dynamic
      names.

- [~] OM10. Optimization performance is measured, not assumed (M).
      Dec 4, sixth batch (written, not yet built or run):
      tests/tooling/om10-c-modes-bench.sh builds arithmetic, allocation,
      string, vector, map, closure, dispatch and I/O programs (bench/ and
      tests/opt/corpus) in five C modes (whole, pruned, FID_C_IROPT=1, --size,
      both) and records compile ms, the C compiler's peak memory
      (bench/peakmem.py around $CC -c of the program's C), best-of-RUNS run ms
      and bytes, marking output that differs from the whole build; against
      bench/om10-baseline.txt (SAVE=1 writes it) more than 5% worse (compile
      10%) fails unless the baseline line carries a dated `#` note. Left: the
      baseline, a quiet-machine run; zig cc's clang child is not measured.
      Today: no gate compares size and speed across pruning, mid-end,
      linker-GC and combined modes.
      Done when: arithmetic, allocation, string, vector, closure, dispatch and
      I/O benchmarks record runtime, compile time, C-compiler memory and size;
      regressions over 5% require a dated explanation.

## B. Precise reachability (OM11–OM20)

- [x] OM11. The current reachability set is audited (S).
      Verified Dec 4 with build/r15 (two-step build r14 -> r15a -> r15; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23): scripts/reach-audit.py on hello wrote docs/archive/perf/reach-audit-hello.md (175 functions, 364,999 bytes of C, 40 suspect admissions listed with their rule and path).
      Dec 4, sixth batch (written, not yet built or run): `fid explain
      <file.fd> --reach-all` (main.fd `cmd_explain_reach_all`, codegen_c.fd
      `cg_reach_audit`) prints every function in the C with its depth from a
      root, its IR size, the size of what it brings in (its first-discovery
      subtree), the edge that admitted it and its root, then the 20 largest
      admissions other than a call or the entry (string, runtime root, global
      initializer, dyn call, late root) as the suspects.
      scripts/reach-audit.py (another session) turns it into a report with
      generated-C bytes. Left: the report on hello and the hand analysis of
      its top 20.
      Dec 4 (written, not yet built or run with a new fid): scripts/reach-audit.py
      reads `--reach-all`'s table (falls back to one `--reach <fn>` per
      function on an older fid), measures each kept function's C from `fid
      dump-c` (its `static` definition; the `__p_fns` table maps C names
      back), and writes build/reach-audit-hello.md: per-rule totals, the
      top 20 suspects by the C their subtree brings in (runtime roots, late
      roots, strings, dyn calls, global initializers, and edges out of the
      type-id dispatch helpers), every kept function with its path, and a
      kept hand-written analysis. Run on hello with build/r14/fid.exe
      (fallback mode): 175 functions, 367 KB of the 835 KB of C; `main`
      calls no IR function, so all of it comes from the 16 runtime roots
      and the OM15 map root, which fires wrongly on the Vec runtime's own
      `vec_elem_drop -> HashMap_drop` edge (analysis in the report). Paths
      are shortest once the new fid walks breadth first under explain
      (OM20). Left: re-run with a built fid (`--reach-all` mode) and check
      the table matches.
      Today: no report explains which root or edge admitted each hello
      function.
      Done when: a tool lists each function with its shortest root path,
      generated-C cost and admission rule, and identifies the top 20 incorrect
      or over-conservative admissions.

- [~] OM12. Language functions and handwritten runtime functions are separated (S).
      Dec 4, seventh batch (written, not yet built or run):
      tests/tooling/om12-layer-inventory.py puts every function with a runtime
      prefix (p_, __, pe_, nat_, pert_, pet_, ped_, Vec_, HashMap_, Str_,
      Box_) in one layer: the C runtime codegen_c.fd writes, core, pe_runtime,
      linux_runtime or the compiler itself, and lists the names defined in
      more than one (`--table`, `--layer L`). `--check` fails on a name both
      the C runtime and core define without a reason in its KNOWN_SHARED table
      (the __env-word trap of AGENTS.md); it passes today: 2,652 names, none
      in both, 261 implemented by more than one backend runtime. Left:
      reachability reading the inventory instead of prefixes.
      Today: `p_*`, `__*`, `pe_*` and `nat_*` prefixes mix runtime primitives,
      generated helpers and stdlib implementations.
      Done when: an inventory assigns every such function to exactly one layer
      and reachability uses the inventory rather than prefixes alone.

- [ ] OM13. Core functions are no longer blanket roots (M).
      Today: every core name is a root, retaining unrelated core code.
      Done when: only entry points and actual uses root core; hello's core
      admission drops measurably and the conformance suite passes.

- [~] OM14. Runtime features form an explicit dependency graph (M).
      Dec 4, eighth batch (written, not yet built or run):
      `tests/tooling/om41-runtime-inventory.py --json FILE` writes the runtime
      feature graph as data: each feature's name prefixes, size, the features
      it calls into and the generator flags it is written under; each entry
      point (a builtin the lowering or core can call) with its feature; each
      `g_c_X` flag with its features. 23 features, 508 entries; `--check`
      passes. Left: the lowering and the docs reading it (today the codegen
      flags are set from name prefixes of their own).
      Today: print can drag socket, process, task, event-loop and hardware
      support through broad roots and wholesale emission.
      Done when: one machine-readable table maps language operations to
      runtime feature nodes and feature nodes to their dependencies; lowering,
      codegen and docs use it.

- [~] OM15. Builtin printing and collection dependencies are precise (S).
      Dec 4, fourth batch (written, not yet built or run): `HashMap_to_str`
      and `HashMap_new` are C roots only when the live graph has an edge to a
      `HashMap_*` or `p_map_*` function (codegen_c.fd `cg_runtime_root_now`,
      flag set in `cg_live_push`; `cg_om15_late` adds them when the worklist
      runs dry); the OM114 missing-callee check uses the same rule.
      `FID_C_RT_ROOTS=all` roots them always. Vec's roots stay (the C runtime
      builds Vecs). Left: the negative test (no map support in a program
      without maps), the suite on ccompile.
      Today: `cg_runtime_root` always roots Vec/HashMap/string printing and
      collection helpers even when unused.
      Done when: those helpers are rooted only by reachable type/use pairs;
      negative tests prove HashMap printing support is absent from programs
      that cannot print or use HashMap.

- [~] OM16. Spawn-by-name analysis is explicit (M).
      Dec 4, fifth batch (written, not yet built or run): a string constant no
      longer roots the function of the same name unless the program can look a
      function up by name: a live call to a
      `p_thread_`/`p_executor_`/`p_co_`/`p_spawn`/`p_task_`/`p_gt_`/`p_par`/`p_async`/`p_dl`/`p_reflect`
      builtin, `fides_call`, a name holding `spawn`, `by_name` or `_named`, or
      any indirect call (codegen_c.fd `cg_om16_is_lookup`,
      `cg_om16_roots_now`). Strings seen before such a call are kept pending
      and rooted when one appears (`cg_om16_late`, run with OM15's late roots
      when the worklist is dry). FID_C_STR_ROOTS=all is the old rule. Left:
      tests for constant, concatenated and external names, and the documented
      fallback (FID_C_REGISTER_ALL=1) for names built at run time.
      Today: any short string constant can keep a same-named function alive.
      Done when: constants that cannot flow to spawn/executor lookup do not
      root functions; constant, concatenated and external-name cases are
      tested; dynamic external names select a documented fallback.

- [~] OM17. Trait and closure reachability is precise (M).
      Dec 4, seventh batch (written, not yet built or run): a dyn call `.m()`
      keeps only `<T>_m` for the dyn types T on the C path (codegen_c.fd
      `cg_om17_dyn_target`: a trait impl's type or a MakeDyn's, the set
      `cg_collect_dyn_types` builds, now before the live walk), not every
      function ending in `_m` (core's HashMap_grow for a `.grow` dyn call);
      the OM114 missing-callee check filters the same way. FID_C_DYN_ALL=1: as
      before (inc.fd registry, kill-switches.md row). Left: build, the BG183
      tests and the dyn tests on ccompile; closure bodies.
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

- [x] OM20. `fid explain --reach` answers “why is this here?” (M).
      Verified Dec 4 with build/r15 (two-step build r14 -> r15a -> r15; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23): tests/tooling/om20-explain-reach-check.sh PASS (path, exact use, referrers, root reason, emitted/address-taken/collectable states, admission rule, @export root, dead function absent).
      Dec 4, fifth batch (written, not yet built or run): `fid explain
      <file.fd> --reach <function>` (main.fd `cmd_explain_reach`, codegen_c.fd
      `cg_explain_reach`) runs the C path's live graph with a record of who
      admitted each function and why, and prints the path back to its root:
      entry, C runtime root, export, module without main, global initializer,
      callback, call, function reference, string (OM16), dyn call, late root;
      or that pruning is off, or that nothing reaches it. Left: address-taken
      and linker-collectable state, the annotation that made a symbol live, a
      test.
      Dec 4, later (written, not yet built or run): under explain the live
      graph is walked breadth first (cg_live_graph: a queue when
      g_cg_why_on; the set is the same, compilation keeps its stack), so
      the printed path is a shortest root path; each edge prints its exact
      use (`calls f(..) at line N`, the function value, the string, the
      global, the dyn call that keeps every `_m`), a root its annotation
      (@export, @interrupt, @kernel, a --lib export, or the
      cg_runtime_root listing), OM15's late root the edge that set "uses
      maps"; then "shortest root path: N edge(s); admitted by: <rule>",
      every live referrer (cg_why_ref), and the state: emitted (a `static`
      function listed in __p_fns), address taken (function value, callback,
      lookup by name, export, and always __p_fns), linker-collectable (no:
      __p_fns holds every live function's address). The module is lowered
      as ccompile lowers it (compiler.fd set_c_reach_lowering). Test:
      tests/tooling/om20-explain-reach-check.sh (FID=). Left: build, run the
      test.
      Today: even compiler developers infer composition from generated C.
      Done when: the command prints the shortest root path, admission rules,
      emitted/address-taken/linker-collectable state and the exact use or
      annotation that made a symbol live.

## C. A real mid-end on the C path (OM21–OM30)

- [~] OM21. The C path can run iropt behind a flag (S).
      Dec 4, second batch (written, not yet built or run): `ccompile --iropt` and `dump-c --iropt` do what FID_C_IROPT=1 does (compiler.fd `set_c_iropt`); the flag is in the IR cache key.
      Dec 4 (written, not yet built or run): `FID_C_IROPT=1` runs
      `iropt_native` on ccompile's lowered module (compiler.fd, the C
      lowering, `c_iropt_on`), timed as an `iropt` row under `--time`,
      with iropt's own FID_IROPT_OFF/ON and FID_IROPT_STATS; FID_VERIFY=1
      verifies the result. The switch is in the IR cache key and the FC21
      registry. Off by default, so the C is unchanged. Left: `--iropt`
      as a flag, a byte compare of default C before and after, and a
      suite run on ccompile with it on (OM22's audit comes first).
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
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): the forced dynamic-registration mode: FID_C_REGISTER_ALL=1 keeps every function and registers it (`cg_compute_live` sets `g_c_register_all`); tests/tooling/om-c-prune-modes-check.sh checks that a never-called function is absent by default and kept and registered under it.
      Done when: definitions not in the correct post-mid-end live set are not
      emitted in executable mode; a negative symbol test proves absence and a
      forced dynamic-registration mode retains them.

- [x] OM32. Prototypes match emitted symbols (S).
      Verified Dec 6 with build/ci-audit/fid-final-windows-c/fid.exe (fid 1.0.0+dev, tree 9350205a): om-c-prune-modes-check.sh passes "ok om32 hello C compiles with -Werror=missing-prototypes" (log build/om10/om-c-prune2.log).
      Today: hundreds of prototypes and runtime declarations are emitted even
      when their implementations or users are dead.
      Progress Dec 1: prototypes are filtered with the same cg_is_live predicate as definitions; strict end-to-end C compilation remains to be rerun on the final compiler.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): the 28 runtime functions codegen_c.fd defined with no prototype before them get one (the `OM32` comments); om-c-prune-modes-check.sh compiles hello's C with zig cc -Werror=missing-prototypes.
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

- [x] OM34. Dead string constants are pruned (S).
      Verified Dec 6 with build/ci-audit/fid-final-windows-c/fid.exe (fid 1.0.0+dev, tree 9350205a): om-c-prune-modes-check.sh reports hello's C at 680798 bytes pruned vs 1595998 whole (FID_C_PRUNE=0), 915200 bytes saved, and fails when the pruned C is not smaller (log build/om10/om-c-prune2.log).
      Today: string constants both help reachability and consume `.rdata`;
      unused ones can survive because tables or conservative scan rules mention
      them.
      Progress Dec 1: string constants are now collected only from live functions and remain deduplicated through the existing string table; dead-string harness coverage is written but not yet executed against the final compiler.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): om-c-prune-modes-check.sh reports the bytes pruning saves on hello's C (pruned against FID_C_PRUNE=0) and fails when the pruned C is not smaller.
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
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): om-c-prune-modes-check.sh builds a `--lib` module (its exports kept, a private dead function pruned, a private helper of an export kept) and a program with no `main`.
      Done when: `--lib`, object-like outputs, exported functions, interrupt
      entry points and no-main modules use explicit external roots; negative
      pruning still applies to their private implementation.

- [~] OM39. Pruning has a safe fallback and useful diagnostics (S).
      Today: overly aggressive pruning is hard to debug because missing code
      appears as link errors, wrong zeros or absent runtime behavior.
      Progress Dec 1: FID_C_PRUNE=0, FID_C_REACH=0 and FID_LOWER_ALL=1 select whole-program emission, FID_C_PRUNE_DIAG=1 reports live totals, and reach environment is part of the IR cache key; fallback behavior is documented but not yet execution-tested.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): FID_C_PRUNE_DIAG=1 also lists each dropped function (`[c-prune] dropped: <name>`); FID_C_PRUNE_DROP=<name> forces one out of the live set, for testing the OM114 diagnostic; both in docs/verification/kill-switches.md.
      Done when: `--whole-program`/`FID_C_REACH=0` style fallback is
      documented and keyed into caches; verbose mode lists dropped symbols;
      internal missing-callee errors name the reachability edge that was
      expected.

- [>] OM40. Emitted Fides-generated code is measurably smaller (M). → merged into CN38 (cons-roadmap.md), Dec 4 2026; its text is kept there.

## E. Split the C runtime by feature (OM41–OM50)

- [~] OM41. The handwritten runtime is inventoried (S).
      Dec 4, sixth batch (written, not yet built or run):
      tests/tooling/om41-runtime-inventory.py reads codegen_c.fd statically
      and lists each C function and file-scope variable of the runtime with
      its feature (23 features: concurrency, ml, file, process-env, alloc,
      alloc-observability, panic-trace, json, string, profiling, net, db, vec,
      limits, math, map, ecs, secrets, time, runtime-core, bare-metal, print,
      checked-arith), approximate bytes, the generator condition and
      preprocessor guards around it, whether code outside the runtime can call
      it, and the features it calls; `--check` fails on a function with no
      feature (PASS: 573 functions, 153 variables, about 292 KB of C). Left:
      the feature graph is by name prefix, not checked against what each
      feature really needs.
      Today: runtime implementation is a long monolith covering vectors,
      maps, strings, files, sockets, tasks, process control, hardware access,
      panic, profiling and platform shims.
      Done when: every runtime function/global is assigned to a feature node
      with dependencies, platform constraints, externally visible entry points
      and approximate byte cost.

- [x] OM42. Runtime declarations are emitted on demand (S).
      Verified Dec 4 with build/r15 (two-step build r14 -> r15a -> r15; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23): tests/tooling/om42-c-decls-check.sh 0 failures (7 programs build and run as with every declaration; -g keeps every declaration).
      Dec 4, sixth batch (written, not yet built or run): the ECS runtime's
      declarations (and definitions, OM43) are in the C only when a live
      function calls or references an `__ecs_` builtin (codegen_c.fd
      `g_c_ecs`, set by `cg_compute_bare_prims`), as OM47 did for the
      bare-metal primitives; with pruning off they are all there. Left: the
      other runtime declarations of hello, the size measurement.
      Dec 4 (written, not yet built or run): every runtime declaration,
      by use. After the whole C is written, codegen_c.fd
      `cg_om42_prune_decls` drops each one-line prototype of the "Runtime
      function declarations" section whose name nothing else in the C names
      (a prototype or definition header at the start of a line is not a use;
      a call, an address, a macro body, a string, a comment or an inactive
      `#if` branch is, so the rule only errs towards keeping; names a `##`
      paste could form are kept). Not under -g (#line counts), `--inc`
      (shared prelude per unit) or over 64 MB of C. Switch:
      `FID_C_OFF=decls` (docs/verification/kill-switches.md; FID_C_OFF is in
      inc.fd's build key). Measured on build/r14's hello C (834,519 bytes,
      28,371 lines) with a Python copy of the same rule: 309 prototypes
      dropped (port I/O, lgdt, ring 3, context save/restore, PIT/HPET, PCI,
      ATA, ACPI, framebuffer, SIMD, tensor, JSON, HTTP, DB, ...), 12,979
      bytes less; the pruned C of hello and 22 suite programs (closures,
      files, sockets, tasks, process pipes, JSON, regex, tensors, signals)
      compiled with zig cc -Werror=implicit-function-declaration for
      Windows, x86_64-linux-musl and aarch64-macos, and the Windows builds
      ran with the unpruned C's output. Check for the rebuilt compiler:
      tests/tooling/om42-c-decls-check.sh. Left: run it; the definitions
      themselves are OM43's.
      Today: the hello translation unit declares even bare-metal port I/O,
      page-table and CPU-control functions.
      Done when: declarations are emitted only for runtime functions that can
      be referenced or must satisfy platform ABI; unused declarations vanish
      without breaking compilation.

- [~] OM43. Runtime implementations are emitted on demand (M).
      Dec 4, eighth batch (written, not yet built or run): the ML runtime
      (`g_c_ml`: tensors, the autograd tape, KV caches, quantization, DP noise
      and the tensor-parallel ranks of cg_emit_tp_runtime, about 50 KB of C,
      and the __p_tp_boot/__p_tp_finish lines of main) is written only when a
      live function calls or references an ML builtin (`cg_om43_ml_name`), has
      GradBegin/GradEnd/Backward, or holds a Tensor value (`cg_om43_tensor_ty`
      over value metas and parameters: printing one calls p_tensor_to_str).
      Left: build, the tensor/autograd/TP tests on ccompile, hello's C without
      them.
      Dec 4, seventh batch (written, not yet built or run): the JSON and HTTP
      runtime (`g_c_json`: p_json_*, p_http_*, PJson, PJv and the _j* helpers,
      about 15 KB of C; HTTP parses requests with the JSON helpers) goes the
      same way, from a live call or reference to a p_json_ or p_http_ builtin;
      nothing outside its two blocks names it (checked by grep).
      Dec 4, sixth batch (written, not yet built or run): two features'
      implementations are left out of the C when nothing live uses them: the
      ECS runtime (`g_c_ecs`, about 2.6 KB of C) and the in-memory DB runtime
      (`g_c_db`, p_db_*, PDB, PMemDB, about 5.6 KB), each with its
      declarations; tests/tooling/om41-runtime-inventory.py lists the rest by
      feature and size. Left: selection through a dependency graph (OM14) for
      the remaining features.
      Today: implementations are emitted wholesale after user code.
      Done when: implementations are selected through the OM14 dependency
      graph; unused implementations do not exist in the generated C, rather
      than merely being collectible by the linker.

- [~] OM44. Networking is a separately selected feature (M).
      Dec 4, eighth batch (written, not yet built or run): the socket runtime
      (p_socket_*, p_unix_*, the p_co_* coroutine sockets, __p_zc_send_file:
      about 11 KB of C) is written only when a live function calls or
      references such a builtin, p_http_* or p_net_send_file (codegen_c.fd
      `g_c_net`, `cg_om44_net_name`, set by `cg_compute_bare_prims`); the
      JSON/HTTP part answers through p_socket_write, so `g_c_json` forces it.
      Prototypes stay; pruning off or register-all keeps everything.
      tests/tooling/om50-feature-gate-check.py: no gated function named
      outside its gate. Left: build, hello's C with no socket code, a socket
      test and an HTTP test on Windows and Linux; p_net_* (4 functions) is
      still always written.
      Today: socket helpers, event handling and send-file support appear in
      programs with no network use.
      Done when: networkless programs contain no socket/send-file/event-loop
      implementation; socket programs retain exactly their transport/feature
      closure on Windows and Linux.

- [~] OM45. Concurrency is a separately selected feature (M).
      Dec 4, eighth batch (written, not yet built or run): channels go first:
      p_chan_create through p_chan_is_closed (the mutex/condvar channel
      runtime) are written only when a live function calls or references a
      p_chan_ builtin (codegen_c.fd `g_c_chan`). Left: build, a channel test
      and hello's C; thread boot, the task pool and context switching (the
      rest of the 58 KB `om41-runtime-inventory.py --core` lists as always
      written).
      Today: thread boot, task pools, context switching and lookup tables are
      difficult to separate from startup.
      Done when: single-threaded programs perform minimal startup/finish work
      and carry no scheduler/context-switch implementation; thread/task
      programs pass stress and lookup tests.

- [~] OM46. Process, filesystem and environment support are split (M).
      Dec 4, eighth batch (written, not yet built or run): signals (`g_c_sig`:
      p_signal_flags through p_signal_raise, from a live p_signal_ call) and
      memory maps (`g_c_mmap`: the p_mmap_entry_t table, p_mmap_*, p_munmap,
      p_msync) go the same way; their #includes stay. Left: build, a signal
      and an mmap test.
      Dec 4, seventh batch (written, not yet built or run): the subprocess
      runtime (`g_c_proc` in codegen_c.fd: PProc, PChild, the process table,
      p_process_*, __p_child_*, fid_proc_*, about 600 lines of the generator)
      and its five declarations are written only when a live function calls or
      references a p_process_ builtin or a fid_proc_ function
      (stdlib/process.fd calls them by those names); pruning off or
      register-all keeps it. No symbol of the block is named outside it
      (checked by grep). Left: build, a process test and hello's C with and
      without; the file and environment parts.
      Today: broad OS support is present even for print-only programs.
      Done when: file-only, process-only and env-only programs carry distinct
      measured dependency closures; WASI/sandbox failure behavior remains the
      documented kind of failure.

- [~] OM47. Bare-metal and hardware primitives are absent from hosted programs (S).
      Today: hosted hello declares port I/O, MSR, page-table, interrupt and
      physical-memory primitives.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): `cg_compute_bare_prims` (codegen_c.fd) looks for a live call to a bare-metal primitive (port I/O, MSR, page tables, interrupts, physical memory, serial); with none, their declarations and stubs are not emitted (`g_c_bare_prims`); the volatile accessors stay. om-c-prune-modes-check.sh: hosted hello has none, and a program calling `p_serial_putc` still builds and runs.
      Done when: these primitives appear only for targets/configurations that
      expose them; Windows/Linux hosted generated C contains none unless
      explicitly imported.

- [~] OM48. Profiling and introspection are conditional (S).
      Today: profiling anchors, function tables and lookup machinery can be
      present even when no profiling or reflection is requested.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): under `--size`, when no live code calls `p_prof_*`, the `__p_prof_anchor` (attach profiler) and the FID_PROF sampler are left out: `p_prof_start` gives -1, the rest 0 (`cg_size_drops_prof`); a program that calls `p_prof_*` keeps both. Default builds are unchanged, so `fid prof attach` still works there.
      Done when: profiling/introspection data is emitted only when enabled or
      observably used, while panic metadata required by default remains small
      and correct.

- [~] OM49. The always-required runtime core is minimal (M).
      Dec 4, eighth batch (written, not yet built or run): the minimal hosted
      runtime closure is defined in tests/tooling/om41-runtime-inventory.py
      (`MINIMAL_CORE`: runtime-core, alloc, string, vec, map, panic-trace,
      checked-arith, print, process-env, limits, secrets) and `--core`
      measures what the generator writes under no condition of its own (a
      helper called only inside a gate counts as gated): 173,206 bytes of C,
      67,512 in the minimal core and 105,694 in other services (concurrency
      57,879, file 16,711, alloc-observability 16,455, profiling 9,205, math,
      net, time, bare-metal). Left: gate those, and measure hello's built C.
      Today: startup, allocator, strings, ownership, panic and termination are
      coupled to unrelated services.
      Done when: the minimal hosted runtime closure is explicitly defined,
      measured and documented; minimal hello carries only that closure plus
      print dependencies.

- [~] OM50. Runtime splitting is validated feature by feature (M).
      Dec 4, eighth batch (written, not yet built or run):
      tests/tooling/om50-feature-gate-check.py reads codegen_c.fd and, for
      every `if g_c_X {` feature gate (10 today: bare_prims, chan, db, ecs,
      json, ml, mmap, net, proc, sig), finds the C functions the gate defines
      and fails on any `wln` line outside the gate that names one, unless it
      is a prototype, a comment, inside a gate of a flag that implies this one
      (json implies net), inside a generator helper only called under the gate
      (cg_emit_tp_runtime), or listed with the reason the line is written only
      with the feature on. It passes. So a part left out while the C still
      calls it fails here, before the C compiler. Left: the OM2 feature tests
      compiled with pruning on; a check of the detection side (the live calls
      that set each flag).
      Today: a missing runtime helper may appear only as a C link error.
      Done when: every OM2 feature test compiles/runs with pruning on; an
      internal runtime dependency checker fails at generation time with the
      missing feature and requiring operation, not at the C linker.

## F. Portable linker dead stripping (OM51–OM60)

- [~] OM51. Linker garbage-collection capability is detected (S).
      Dec 4, third batch (written, not yet built or run): `ccompile --size -v`
      says what section GC it used (gcc/clang `--gc-sections`, Mach-O
      `-dead_strip`, cl `/Gy /Gw`); with tcc, which has none, `--size` says so
      on stderr instead of skipping it silently. Left: linker detection beyond
      the compiler family, WASI.
      Today: the successful experiment used manual flags; the driver has no
      portable model of which linker is in use.
      Done when: the driver detects GNU ld/lld/MSVC/macOS/WASI capability or
      uses conservative compiler-family defaults, exposes the decision with
      `-v`, and never passes unsupported flags silently.

- [~] OM52. ELF GCC/clang builds use section GC correctly (S).
      Verified Dec 4 with build/r15 (two-step build r14 -> r15a -> r15; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23): tests/tooling/om52-section-gc-check.sh ok: hello 351,744 -> 197,632 bytes on Windows, linux_hello 4,415,248 -> 4,206,768 and runs under WSL; callbacks, --lib exports and panic traces unchanged. Still left: a gcc/GNU ld ELF run and the Linux OM7/OM8 gates.
      Today: Linux builds use hardening and linker flags but not
      `-ffunction-sections -fdata-sections -Wl,--gc-sections`.
      Done when: supported ELF builds use those flags by default or under the
      selected size policy; output is byte-reduced and the Linux OM7/OM8 gates
      pass.
      Dec 4 (written, not yet built or run): compiler/main.fd (ccompile,
      the section-GC block after the --max-mem/--cpu-limit defaults) adds
      `-ffunction-sections -fdata-sections` to the compile and
      `-Wl,--gc-sections` to the link by default, not only under `--size`,
      for tgt_os linux, freebsd, openbsd and android (gcc/clang/zig cc; tcc
      gets none). `--size` keeps `-s` on top. `-v` prints `section GC:
      ...`. FID_C_GC=0 restores the old flags (row in
      docs/verification/kill-switches.md). `--lib` (ccompile_lib) is not
      touched. Measured by hand on the hello C from build/r14/fid.exe with
      zig cc -target x86_64-linux-musl, -O2, -static: 4,530,624 -> 4,296,256
      bytes (text 420,890 -> 195,112); it and a panicking program run the
      same under WSL, trace lines included (clang's `aR` keeps the __p_lt
      rows; with plain `a` lld dropped them, so a gcc build relies on GNU
      ld keeping __start_/__stop_ sections, not tested: no gcc in WSL).
      Left: build fid, run tests/tooling/om52-section-gc-check.sh and the
      Linux OM7/OM8 gates, a gcc/GNU ld ELF run; scripts/bootstrap.sh and
      build-selfhost.sh keep their flags (fid's own 147 MB C under the
      commit-limit wall; not changed).

- [~] OM53. Windows GNU/lld builds use section GC correctly (S).
      Verified Dec 4 with build/r15 (two-step build r14 -> r15a -> r15; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23): the om52 check passes on Windows with zig cc (see OM52). Still left: the Windows C lane of the suite.
      Today: the manual Windows zig/lld experiment shrank minimal hello from
      580,096 to 201,216 bytes, but this is not wired into `fid`.
      Done when: supported Windows GNU/lld builds emit sectioned objects and
      GC them; hello and corpus executables shrink and pass behavioral tests.
      Dec 4 (written, not yet built or run): the same main.fd block turns it
      on by default for tgt_os windows with zig cc (`-ffunction-sections
      -fdata-sections`, `-Wl,--gc-sections` to lld) and with clang on its
      MSVC target (`-Wl,/OPT:REF`: Microsoft's link.exe ignores
      --gc-sections with LNK4044; a CC naming mingw/gnu gets
      --gc-sections). Not for MinGW gcc (GNU ld for PE): measured on hello,
      .text 253,564 -> 253,802 and -fdata-sections put .bss into .data,
      397,388 -> 867,221 bytes; it gets none by default, and `--size` no
      longer asks for it there (only `-s`, with a note). Measured by hand
      on hello (-O2): zig cc 377,856 -> 198,656 bytes (176,640 with
      P_NO_LT), clang 21 + link.exe 508,416 -> 298,496; a panicking program
      prints the same trace with lines on both. Left: build fid, run
      tests/tooling/om52-section-gc-check.sh (CC="zig cc" when zig is
      there) and the Windows C lane of the suite.

- [~] OM54. MSVC uses the equivalent stripping mechanism (S).
      Dec 4, seventh batch (written, not yet built or run): `ccompile` with cl
      gets `/Gy /Gw` by default, not only under `--size` (main.fd, the
      section-GC block: `cl_gc`); link.exe's /OPT:REF is on by default, and a
      `-g` build, whose /DEBUG turns it off, adds `/OPT:REF` after /DEBUG. No
      /OPT:ICF: two __p_fns rows at one address could name the wrong function
      in a trace. The artifact key gets `gc=cl` (the flags are compile flags
      it does not hold). FID_C_GC=0: as before. Left: build, a cl hello and a
      panicking program, sizes against zig/lld.
      Today: cl.exe flags handle optimization and reproducibility but not
      function-level linking.
      Done when: `/Gy` and `/OPT:REF` (plus appropriate debug variants) are
      used where supported; behavior and size are recorded against zig/lld.

- [~] OM55. macOS dead stripping is correct when that target is built (S).
      Dec 4, seventh batch (written, not yet built or run): macOS gets
      function and data sections and `-Wl,-dead_strip` by default (main.fd
      `want_gc`), as `--size` gave it before; ld64 keeps `main`, constructors
      and what a kept function or __p_fns references, and Mach-O has no __p_lt
      rows (P_LT excludes __APPLE__). `--size` still does not add `-s` there.
      FID_C_GC=0: as before. Left: a macOS cross build that runs (hello, a
      panic trace, a C callback), sizes.
      Today: Mach-O uses a different mechanism (`-dead_strip`) and different
      section semantics.
      Done when: macOS cross-builds use the correct compiler/linker options,
      exported symbols survive, and the size/behavior result is documented;
      tier-one status remains Windows/Linux.

- [~] OM56. WASI/WebAssembly dead stripping is correct (M).
      Dec 4, seventh batch (written, not yet built or run): WASI gets function
      and data sections and `-Wl,--gc-sections` by default too (main.fd
      `want_gc`); wasm-ld keeps `_start` and export_name'd functions.
      FID_C_GC=0: as before. Left: the wasm corpus (scripts/cross-test.sh
      wasm32-wasi) and sizes before and after.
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

- [~] OM58. The driver has a clear stripping policy (S).
      Dec 4, third batch (written, not yet built or run): `--size` also strips
      the symbol table (`-s`) on gcc/clang (not Mach-O) unless `-g` or
      `--debug`; panic traces name functions from __p_fns, not symbols. Left:
      the policy written down for default, `--debug`, `--release`, `--size`.
      Today: optimization level, debug mode, size mode and stripping are
      independent ad-hoc choices.
      Done when: default, `--debug`, `--release` and `--size` document whether
      sectioning, GC and symbol stripping apply; user `FIDES_CFLAGS` can
      override without cache confusion.

- [~] OM59. Cache and reproducibility keys include stripping decisions (S).
      Dec 4, second batch (written, not yet built or run): the ccompile artifact key holds `size=sections+gc` under `--size` (main.fd): `-ffunction-sections -fdata-sections` and cl's `/Gy /Gw` were in no key, so `--size --cc-opt 2` could reuse a plain `--cc-opt 2` binary. The stamp key already holds every argument, CC, FIDES_CFLAGS and the FC21 registry. Left: a cache check across the modes, and LTO/visibility flags once they exist.
      Today: incremental artifacts key on some flags already, but new section,
      GC, visibility and LTO flags can otherwise collide.
      Dec 6: om-c-prune-modes-check.sh now proves size/default isolation at the same explicit `--cc-opt 2`, byte-identical same-mode cache hits, and a correct return to the default artifact. The all-flags audit remains open.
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

- [~] OM65. Control-flow generation is simplified (M).
      Dec 4, eighth batch (written, not yet built or run): two C path changes
      (codegen_c.fd). A branch whose two ways go to one block now jumps there
      (before, nothing was written and control fell into the next block, right
      only when that was the target). Jump threading: a jump or branch to an
      empty block, or to a block holding only a jump, goes to where that leads
      (`cg_thread_build`/`cg_thread`, at most 8 steps, a cycle stops it); the
      C path has no phis, so no value is lost; label needs use the same
      threaded targets, so a skipped block loses its label and is still
      written. FID_C_OFF=jumpthread: as before (kill-switches.md). Left:
      build, the suite on ccompile, -g line stepping, C size before and after;
      structured if/while shapes and duplicate returns.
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
      Alias FC99 (compiler-roadmap.md, was [ ]), merged here Dec 4 2026. Its entry, as it was:
        FC99. Jump tables and switch plans on pe_ir (M, perf).
        pe_ir gets `IrFunction_without_switches`; its Switch arm (pe_ir.fd:5067-5090) is a linear mov/cmp/jcc chain, while nat_ir has `ir_switch_plan` trees, bit tests and tables.
        Done when: dense matches show indirect jumps on default `emit`, outputs unchanged, a dense-match microbenchmark faster. Related: MI27, ME28.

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

- [~] OM72. Line state is updated only where observation is possible (M).
      Dec 4, fourth batch (written, not yet built or run): under -g the line
      store (`__p_trace_top->line = N`) waits for an instruction that can see
      it: constants, addresses, address arithmetic, non-trapping casts and
      jumps leave it pending (codegen_c.fd `cg_inst_quiet`), anything else
      (calls, checked BinOps, loads, stores, prints, panics) stores its own
      line first. `FID_C_LINE_ALL=1` stores at every line change. Left: the
      CN73 panic-line tests under -g, a count of stores before and after.
      Today: line updates occur at source-line transitions even in straight-line
      code that cannot panic or call out.
      Done when: updates occur only before potentially panicking operations,
      calls, suspension points or debugger-observable boundaries while exact
      panic lines remain correct.

- [~] OM73. Logical frame push/pop overhead is reduced (M).
      Dec 4, fourth batch (written, not yet built or run): under -g a function
      whose every instruction is quiet (OM72's list), a branch, a switch or a
      return pushes no logical frame and stores no line (codegen_c.fd
      `cg_fn_frameless`, `g_cg_tf` for the push, the three pops and the line
      stores): no trace can stop in it. Builds without -g push none already
      (AGENTS.md #15). `FID_C_LINE_ALL=1` keeps every frame. Left: the CN73
      trace tests under -g, wider elision (leaf functions with loads).
      Today: every generated function pushes and pops a logical frame, even
      leaf functions whose physical frames or callers would suffice.
      Done when: leaf/elidable frames are omitted where trace accuracy is
      preserved, or represented compactly; inline behavior and CN73 tests are
      part of the proof.

- [x] OM74. Panic metadata strings are deduplicated and compacted (S).
      Verified Dec 6 with build/ci-audit/fid-final-windows-c/fid.exe (fid 1.0.0+dev, tree 9350205a): dump-c --stats on hello.fd prints "panic file names: 3 distinct, 41 bytes stored (2551 as one literal per function); index 175 bytes (1400 as pointers)" (log build/om10/om74-stats.log), and om-c-prune-modes-check.sh passes "ok om74 stdlib/core.fd stored once in the panic file table".
      Dec 4, fifth batch (written, not yet built or run): the per-function
      file table is now an index: `__p_ff_tab[]` holds each distinct name once
      and `__p_fn_file_ix[]` a `uint8_t`/`uint16_t`/`uint32_t` index per
      function of `__p_fns` (as few bytes as the count of names needs; was an
      8-byte pointer), read through `__p_fn_file_at(i)`; `--stats` adds `index
      N bytes (M as pointers)`. Left: the function names' table, a build and
      the size comparison.
      Today: file/function names can appear in multiple tables and formats.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): each distinct file name of the panic tables is one `static const char __p_ffN[]` and `__p_fn_files` points at it (tcc does not merge equal literals); `--stats` prints `[c-stats] panic file names: N distinct, B bytes stored (A as one literal per function)`. Compact indexes are not done.
      Done when: each distinct string is stored once, tables use compact
      indexes/offsets where profitable, and `.rdata` cost is reported.

- [~] OM75. Panic detail modes are explicit (M).
      Dec 4, fourth batch (written, not yet built or run): `ccompile --panic
      full|compact|minimal` (main.fd `apply_panic_mode`, codegen_c.fd
      `g_c_panic_mode`): full is the default; compact leaves the call-site
      line rows out (as `--size`, OM76), frames keep function and file;
      minimal defines P_PANIC_MINIMAL, so a panic prints its message and line
      and no frames (a crash report file keeps them); an unknown mode is
      refused. The flag is in the build key (every argument is). Left: tests
      of the three modes, docs.
      Today: full logical traces are effectively mandatory for C programs.
      Done when: documented modes distinguish full exact traces, compact
      function/line traces and minimal panic output; default remains exact
      unless the user chooses size; mode behavior is tested.

- [~] OM76. Size mode can omit nonessential introspection (S).
      Dec 4, third batch (written, not yet built or run): under `--size` the C
      has no call-site line rows (cg_lt_on: one row per call site in __p_lt);
      a panic still prints its message, its own line and each frame's function
      and file. Left: measure the bytes apart from linker GC, document the
      trade.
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

- [~] OM78. Profiling anchors and lookup tables are conditional (S).
      Verified Dec 4 with build/r15 (two-step build r14 -> r15a -> r15; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23): om42-c-decls-check: a --profile C has the sampler and starts it, `fid profile` builds and runs. Still left: the `__p_prof_anchor` decision (kept: `fid profile --pid` needs it) and co5-profile-pid-check.sh.
      Dec 4 (written, not yet built or run): what reads each structure was
      checked. `fid profile`'s sampler (the `#ifdef P_PROFILE` text, 3.5 KB
      of hello's C, and the two P_PROFILE lines of the C main) is written
      only into a `ccompile --profile` C, the one build that defines
      P_PROFILE (codegen_c.fd `cg_om78_sampler_on`,
      `cg_emit_profile_sampler`; emit_runtime_impl is split there, its tail
      is `emit_runtime_impl_rest`). Switch: `FID_C_OFF=profsampler`. Kept,
      each with its reader: `__p_prof_anchor` (and the volatile read of it
      in `__p_fn_name` that keeps it linked) because `fid profile --pid`
      may attach to any running C-built program (CO5;
      co5-profile-pid-check.sh asserts it in a plain build) — it already
      goes with `--size` (OM48); dropping it by default needs CO5's
      contract changed (an opt-in such as a build flag), not a C-generator
      decision. `__p_fns`, `__p_fn_name`, `__p_fn_file_at` and
      `__p_fn_lines` are read by panic traces, the leak report and the
      FID_PROF sampler (DB9, `FID_PROF=1 ./prog`, also documented for every
      build). Check: tests/tooling/om42-c-decls-check.sh (no sampler text in
      a plain build, the sampler and its start in a --profile C, `fid
      profile` samples, the anchor and trace tables stay). Left: run it,
      and co5-profile-pid-check.sh; the anchor decision above.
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

- [x] OM81. `fid ccompile --size` is a real mode (S).
      Verified Dec 6 with build/batch50/fid-batch5.exe: om-c-prune-modes-check.sh passes in full. `--size` produces an 89,088-byte hello versus 138,240 by default with identical output; it removes profiling-only C, retains a sampler that the program itself calls, composes with pruning and linker GC, and uses a distinct artifact-cache key. At the same explicit `--cc-opt 2`, default and size builds do not reuse each other's artifacts; repeating either mode reuses its own byte-identical artifact. docs/reference/tool.md and optimization.md document the combined mode.
      Today: `--size` is meaningful for native output; C users can only guess
      at `--cc-opt s` and C flags.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): `fid ccompile --size` is one mode: the C without the profiling-only parts (OM48), `-Os` unless `--cc-opt` says otherwise, function and data sections with the linker's GC (not with tcc); `dump-c --size` gives the same C; docs/reference/tool.md documents it. om-c-prune-modes-check.sh: the binary is smaller and prints the same. Left: the C cache key.
      Done when: `--size` composes Fides-level pruning, `-Os` or equivalent,
      linker GC, metadata policy and cache keys as one documented mode.

- [x] OM82. Fides optimization level is distinct from C optimization level (S).
      Verified Dec 6 with build/batch50/fid-batch5.exe: `dump-c --fid-opt fast|off|size|aggressive` produced distinct expected shapes (689,578 / 1,600,128 / 661,974 / 706,263 bytes on the FC50 test: off retains all code, size drops the profiling anchor, aggressive changes the mid-end output); an unknown level and off with --size were both refused. Defaults and the four levels are documented in tool.md and optimization.md.
      Dec 4, third batch (written, not yet built or run): `ccompile`/`dump-c
      --fid-opt off|fast|size|aggressive` (main.fd `apply_fid_opt`): off keeps
      every function in the C (as FID_C_PRUNE=0), fast is the default, size is
      `--size`'s Fides half without its C flags, aggressive runs the mid-end
      (`--iropt`); off with `--iropt` or `--size`, and an unknown level, are
      refused. Left: reach in lowering under off, docs.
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

- [~] OM86. Optimization artifacts are reproducible and cache-safe (M).
      Today: new flags, environment variables and analysis results multiply
      hidden inputs to output bytes.
      Done when: all such inputs enter cache keys; repeated builds are
      byte-identical; cross-host C output remains deterministic within the
      documented target configuration.
      Dec 4 (written, scripts/repro-check.sh `repro`): each program is
      built cold, then from another directory with another TEMP and
      environment order, then twice with warm caches, and the outputs
      are compared byte for byte; builds get FID_HOME, since they run
      outside the repository. Run on hello with build/r11/fid.exe:
      ccompile and dump-c identical in every case; emit differs between
      the cold and the warm-cache build (221,688 vs 221,101 bytes, both
      print the right output), so the function cache changes the image.
      The audit of switches found 35 output-affecting variables missing
      from inc_build_env_names (FID_C_GC, FID_LIB_PATH,
      SOURCE_DATE_EPOCH, FID_INCLUDE, FID_MAC_*, FID_THUMB_*,
      FID_TV_INJECT_KIND, FID_SCOPE_EXEC_OFF and others),
      FIDES_NO_REPRO, FID_C_GC and SOURCE_DATE_EPOCH missing from the
      .fidcache C key, FID_ENSURE_OFF from the AST and import caches,
      FID_LIBFACTS_IN from nc_cfg_salt, FID_PE_RULES and
      FID_PE_TEST_UNPLACED from PeirGen_fc_salt; FID_SCOPE_EXEC_OFF is
      also unregistered, and the FC21 registry check cannot see reads
      through nat_obj's nat_env_str (FID_MAC_*).
      tests/tooling/fc21-env-registry-check.sh: FID_DEBUG_DAP,
      FID_FMT_WIDTH, FID_LSP_CACHE, FID_PE_ASLR_STATS,
      FID_PE_RELAX_STATS and FID_TV_LOG added to its list of variables
      that do not change output; FID_C_GC and FID_TV_INJECT_KIND still
      fail it until inc.fd lists them. Still needed: those keys added
      (inc.fd, owned by another session), the warm-cache emit difference
      found and fixed, the check run on the whole program list; then
      [x].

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

- [~] OM90. Users can understand and control the tradeoff (S).
      Today: there is no single documentation page explaining size, speed,
      debuggability, dynamic lookup and panic detail.
      Done when: `docs/reference/optimization.md` documents modes, flags,
      examples, expected sizes, escape hatches and limitations; examples are
      executed by the guide checker.
      Dec 4 (written, not checked): docs/reference/optimization.md has the
      four modes (default, `--debug`, `--size`, `-g`) with what each gives
      up, what every build does (reachability, folding, proven checks),
      panics and traces, size (size-report.py, `--size`, OM40's hello
      numbers), speed (PGO, `--cpu`, `@simd`, `fid explain`), the escape
      hatches and dynamic lookup, and the limitations. Its examples are in
      scripts/guide-check.py's format. Left: run `guide-check.py --guide
      docs/reference/optimization.md`; the page says some C switches it
      names (OM31, OM48, OM39) were not built yet.

## J. Verification, architecture and end state (OM91–OM100)

- [~] OM91. Optimization correctness tests are first-class (M).
      Dec 4, opt-tooling batch: tests/tooling/om91-opt-suite.py discovers the
      existing optimization tests into layer/kind lanes (17 c-backend positive,
      16 midend mode-matrix, 4 reachability structural); `--check` passes over
      37 tests, and a one-file interpreter smoke passed on build/r14/fid.exe.
      Left: negative corpus coverage, CI/`fid test` wiring and a full run.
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

- [~] OM94. Miscompile triage can isolate the optimization layer quickly (M).
      Dec 4, opt-tooling batch: tests/tooling/om94-miscompile-triage.py
      implements the one-command layer/pass matrix and writes a reproduction
      bundle with source, matrix metadata and per-configuration logs. Validation
      on tests/bootstrap/hello.fd with build/r14/fid.exe ran the layer rows plus
      pass-off-fold and isolated `c-iropt` as the first bad configuration: the
      experimental C mid-end emits arity-mismatched vec_* calls and clang rejects
      the C. Bundles: build/om94-hello and build/om94-hello-pass. The matrix is
      therefore end-to-end evidence, but broader runtime-feature rows and a full
      default pass sweep remain unmeasured.
      Today: a failure could come from reachability, iropt, codegen, runtime
      selection, linker GC or toolchain flags.
      Done when: one command builds a matrix disabling one layer/pass at a
      time, records the first bad configuration, and emits a reproduction
      bundle suitable for `docs/verification/miscompile-log.md`.
      Dec 4 (written; one real run): OM94's one command is
      scripts/miscompile-triage.py (documented in
      docs/verification/miscompile-log.md). It builds and runs a program with
      one layer, then one pass, off at a time: front-end shortcuts
      (FID_MONO_FULL, FID_CT_FULL, FID_OWN_MOVE_OFF ...), reachability,
      every default-on iropt pass, rules and e-graph families,
      pe_ir/nat_ir/C-generator passes, the C `-O` level and linker GC
      (FID_C_GC=0), plus FID_VERIFY=each and FID_VALIDATE=1 rows; pass
      lists are read from the source as switch-check.sh reads them. By
      default only whole-layer rows run and a layer whose row fixes the
      output is expanded pass by pass (`--full` runs all, `--only`
      filters, `--jobs`, `--timeout`, `--keep`, `--dry-run`). It names
      the first fixing configuration and pass in matrix order and writes
      a bundle under build/triage/ (the program, expected output, fid
      version and SHA-256, every run's command, environment and output,
      matrix.tsv, results.json, repro.sh and a ready miscompile-log.md
      row). Checked with a stub compiler (layered and full modes, build
      failures, the ccompile `--cc-opt 0` case, the "base right" and
      "nothing fixes" ends), and once with build/r11/fid.exe on emit
      (test_ai97_tinyml_host.fd: "the base build is right", after a fix
      so a relative --fid path works from the per-run folders). Still
      needed: a run on a known pass-sensitive repro on emit, --nat,
      ccompile and a Linux target (the default WSL/qemu runners), and a
      tests/tooling check script with the stub; then [x].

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

- [x] OM104. Root modes have a test matrix (M).
      Today: exports, interrupt/kernel entries, no-main modules and `--lib` are
      rooted in code but completely untested; a mistake here deletes user ABI.
      Done when: automated tests cover `--lib` (exported symbols present, private
      implementations pruned), `@export` in an executable, a no-main module,
      an `@interrupt` entry and an object-like output; each test has a positive
      and a negative symbol assertion.
      Dec 4: the matrix exists — `tests/tooling/om104-root-matrix-check.sh` over
      `tests/opt/roots/om104_{export_exe,interrupt,nomain,lib}.fd`, five rows with
      a positive and a negative assertion each. With `build/om5/fid-om5.exe` it
      fails 3 assertions, exposing two rooting bugs of exactly the kind it exists
      for: (1) `@interrupt(N)` annotation-form handlers were never rooted — the
      parser flags only the `interrupt fn` keyword form, so the keep set pruned
      the handler (fixed in lower.fd: the annotation scan now sets
      `is_interrupt`); (2) a `--lib` build never pruned anything because a library
      has no main and `!main_found` keeps every function (fixed in codegen_c.fd:
      in a lib build with at least one export the export set governs the roots).
      Both fixes are in the working tree. With `build/om104/fid-om104.exe` (the
      first build containing them) four of five rows pass — export_exe,
      interrupt (`on_irq` now rooted: the lowering fix validated), nomain and
      object. The lib row proved the rooting fix the other way: pruning fired
      in a lib build for the first time, and the only failure was the OM114
      verifier's own mirrored `!main_found` assumption false-firing on every
      rightly pruned function; `cg_check_missing_callees` now mirrors the keep
      set's lib rule. Validated Dec 4 with `build/r14/fid.exe`:
      `tests/tooling/om104-root-matrix-check.sh` passes all five rows,
      including the lib row (`lib_add`, `lib_greet` and the live private
      `lib_helper` present, `zz_om104_dead` pruned). The spurious E059
      failures that had blocked this run were not an ed25519 annotation
      regression: an unrelated user method named `get` was merged into the
      secrecy summary of `Vec.get`; receiver-aware method lookup in
      secrecy.fd fixed that imprecision. The object row asserts on the
      object bytes of the C path — native objects (codegen --coff) expose no
      user-level symbols at all, not even live ones, so `@export` means nothing
      there yet; that gap is a native-backend issue of its own.

- [~] OM105. Runtime-required symbols are audited automatically (M).
      Dec 4, fifth batch (written, not yet built or run):
      tests/tooling/om105-runtime-roots-check.sh reads every `pub fn` of
      stdlib/core.fd (not `p_`/`__`), finds each one the C runtime calls by
      name inside the string literals codegen_c.fd writes, and fails on any
      that `cg_runtime_root` does not root (static, no build). Its first run
      found `Vec_sort` (the runtime's `p_vec_sort` calls it) missing; it is
      rooted now, and the check passes with 12 core functions. Left: the
      generated dispatch's callees (OM114 catches them at C generation), the
      CI step.
      Today: `cg_runtime_root` is a hand-maintained list; the handwritten runtime
      and generated dispatch already reference `Vec_remove`/`Vec_reverse`/
      `Vec_truncate`, and the list was wrong the first time.
      Done when: a script extracts every Fides-level symbol the handwritten runtime
      and generated dispatch can call, compares it with the effective roots, and
      CI fails on any gap; adding a runtime helper cannot silently drop a symbol
      again.

- [~] OM106. Write-only globals are eliminated precisely (M).
      Dec 4, fifth batch (written, not yet built or run): a live scalar global
      (integer, float, bool) with a literal initializer whose every GlobalAddr
      in live code is only a Store's pointer leaves the C: the GlobalAddr is
      `0`, the Store nothing (codegen_c.fd `cg_om106_compute`,
      `cg_store_write_only`). Kept: under -g, without main, in a library
      build, under FID_C_REGISTER_ALL, and a global another global's
      initializer, an asm template or a PersistLoad/PersistSave names.
      FID_C_WO_GLOBALS=0 keeps them all. Heap-typed globals are not touched
      (their drop and leak semantics stay as they are). Left: tests, and the
      decision on heap-typed globals.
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

- [~] OM108. Global initializer observability uses effects, not shape (M).
      Today: every non-literal initializer is retained as "potentially observable",
      including pure ones like a Vec constant built at startup.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): the C path never ran these initializers itself: a non-literal one is an assignment at the top of `main`'s IR (lower.fd, 2g.119), so `main` kept every function it calls whatever the C pruning decided. The decision is made in the lowering instead, for every backend: a global that is not `pub` or thread-local, whose type is a word (integer, bool, pointer, str, Vec, HashMap, Box) and that nothing in the program names (compiler/reach.fd `reach_program_mentions`: identifiers, `m::g`, calls, strings, assignment targets, inline assembly words) keeps its zero when its initializer only allocates and cannot panic (`lw_ginit_unobservable`: literals, names, struct/tuple/array/enum literals of such parts, `Vec::new()`, `HashMap::new()`, string concatenation, an f-string of literals). Calls of program functions stay observable: a panic is no effect in Fides (a bounds check or an overflow panics with no `Diverge`), so effects cannot yet prove an initializer panic-free; that is the open half of the done-when. FID_INIT_PRUNE=0 (and FID_LOWER_ALL=1) run every initializer; both are in the IR cache key. om-c-prune-modes-check.sh: unnamed allocating initializers are gone from the C, an I/O initializer still prints before main, a panicking one still panics.
      Done when: effect information decides observability; pure unused initializers
      are pruned with their edges; effectful ones keep exact ordering; tests cover
      pure, allocating, I/O and panicking initializers.

- [~] OM109. Dead initializers do not root functions (S).
      Today: every global initializer is scanned for name edges before liveness,
      so a string in an unused global's initializer can keep a function alive.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): only observable initializers (calls, allocations past a literal) are roots; a global's other initializer edges are followed when a live instruction names the global (`GlobalAddr` in the worklist, once per global). FID_C_INIT_ROOTS=all restores every initializer as a root. om-c-prune-modes-check.sh: a function named only by a dead global's initializer is absent, one named by a live global's is kept.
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

- [~] OM111. Link-library selection consumes the final live graph (S).
      Today: `cg_unused_link_libs` re-implements its own worklist traversal with
      slightly different rules from `cg_compute_live`.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): `cg_unused_link_libs(module, graph_ready)` reads the extern set of the emission graph (`g_cg_live_externs`, `cg_live_graph`); its own worklist (`cg_ul_push`) is deleted. The graph is computed with pruning off too, so FID_C_PRUNE=0 still leaves out the library only dead code calls. `ccompile --inc`'s PLINK summary passes `graph_ready=false` and gets the whole module's graph. A library is now also linked when a live function names one of its functions in a string or in inline assembly (before: only a call or a function reference). om-c-prune-modes-check.sh: the live function's library has its PLINK line, the dead one's not, with pruning on and off.
      Done when: library selection reads the same extern-liveness set computed for
      emission; the duplicate traversal is deleted; link-line tests for used and
      unused libraries pass.

- [~] OM112. Repeated compilation in one process is correct (S).
      Progress Dec 6 (run with build/ci-audit/fid-final-windows-c/fid.exe under Git Bash): om112-serve-repeat-check.sh exits 1 — requests 0, 2, 3, 6 are byte-identical to fresh processes, but all three program-b requests (1, 4, 7) wrote no C even from a fresh ccompile in this environment, and served request 5 (a plain) differs from the fresh process's C only in the panic file-table order (__p_ff1/__p_ff2 swapped: "c.fd" before vs after "stdlib/core.fd"). Gap: the file-table order still depends on serve state (log build/om10/om112.log).
      Today: `g_cg_live` and the ancillary sets are global mutable state; `fid serve`
      and the LSP compile many programs in one process.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): `cg_reset_state()` (codegen_c.fd) empties the live sets and resets register-all, `--size`, the OM47/OM48 flags, the OM114 message and the extern function-parameter casts (g_c_ext_fn_params, which grew across requests before); main.fd `serve_reset_backend_state` calls it, and `iro_set_keep_dbg_slots(false)` (OM134's `-g` switch). With pruning off the live sets are now computed rather than left from the request before. tests/tooling/om112-serve-repeat-check.sh: one `fid serve` builds three programs (dead code, a trait object, a spawn by name) eight times with and without `--size`, and each request's C must equal a fresh `fid ccompile`'s byte for byte.
      Done when: a test compiles alternating pruning/fallback/different programs
      repeatedly in one process and the generated outputs are byte-identical to
      fresh-process outputs; no state leaks across compilations.

- [ ] OM113. Incremental and cached C builds prune identically (M).
      Today: `--inc` split units and the IR cache interact with emission order;
      the cache key now includes reach environment but is untested.
      Done when: cache hit and miss produce byte-identical C, `FID_C_PRUNE=0` and
      `1` never share a cache entry, `--inc` unit marks match emitted symbols, and
      an incremental rebuild test passes.

- [x] OM114. Missing-callee errors are diagnosable (S).
      Verified Dec 6 with build/ci-audit/fid-final-windows-c/fid.exe (fid 1.0.0+dev, tree 9350205a): om-c-prune-modes-check.sh passes "ok om114 missing callee named with caller, edge kind and FID_C_PRUNE=0" (forced with FID_C_PRUNE_DROP) and "ok om114 the same program without the forced omission builds and runs" (log build/om10/om-c-prune2.log).
      Today: a pruning mistake surfaces as a C compile error about an undeclared
      function, far from the cause.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): after the live set is computed, `cg_check_missing_callees` walks every live body and root for an edge (export, runtime, callback, call, fnref, string, dyn) to a function of the module that is not live, and the compiler stops before any C compiler runs: "C pruning left out `X`, which `Y` reaches by a K edge (an internal compiler error; FID_C_PRUNE=0 emits every function as a workaround)" (also an `#error` line in the C). om-c-prune-modes-check.sh forces it with FID_C_PRUNE_DROP.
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

- [~] OM116. Final executable size evidence exists (S).
      Dec 4, sixth batch (written, not yet built or run):
      tests/tooling/om116-hello-size.sh builds hello with `fid ccompile`
      before the size work (FID_C_PRUNE=0 and the three OM switches that
      restore old behavior), pruned, --size, --size then stripped, and with
      `fid emit`, checks each prints what `fid run` prints, and prints
      markdown rows (date, host, build, bytes) for this file's measurement
      table. Left: running it on Windows x64 and Linux x86_64 and recording
      the rows.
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

- [x] OM119. Registration and definition consistency is checked (S).
      Dec 4, second batch (written, not yet built or run): codegen_c.fd records what the prototypes, the definitions, the p_thread_register calls and __p_fns each wrote (`cg_om119_*`), and `cg_om119_check` puts an `#error` (and a stderr line) for any registered or tabled function with no definition or prototype. Mutation hook FID_C_DEF_DROP=<name>[,...] leaves definitions out (FC21 registry). Dec 4, opt-tooling validation: tests/tooling/om119-registration-check.py compiles a control program whose helper is spawned through p_thread_spawn; the control keeps the helper with no consistency #error, and FID_C_DEF_DROP=zz_om119_helper fails in C generation with "`zz_om119_helper` is registered for p_thread_spawn but has no definition" (PASS on build/r14/fid.exe).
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

- [~] OM121. Pass pipelines are declarative and inspectable (S).
      Dec 4, opt-tooling batch: tests/tooling/om121-pipeline-check.py compares
      order-mode and sorted `FID_IROPT_STATS` pass sets, duplicate names and
      repeat determinism. Smoke: PASS on tests/midend/fold.fd with
      build/r14/fid.exe (31 passes, stable first-run order). The declarative
      backend pipelines and `fid explain` surface remain open.
      Dec 4, third batch (written, not yet built or run):
      `FID_IROPT_STATS=order` lists the passes in the order they first ran
      with how many times each ran (iropt.fd `iro_stats_order`). Left: the
      backends' pipelines, `fid explain`, a test comparing the list with
      execution.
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

- [~] OM125. Pass effectiveness is measured per pass (S).
      Dec 4, second batch (written, not yet built or run): under FID_IROPT_STATS=1 each per-function pass's line also gives the instructions it removed and added over the functions it changed ("iropt: pass gvn: 12 ms (840 calls, -3120 +410 instructions)"; iropt.fd `iro_pass_delta`). Left: module-level passes (inline, spec, ...) and peak memory.
      Today: `FID_IROPT_STATS` counts some activity, but there is no standard cost/benefit report.
      Done when: each pass reports instructions removed, instructions added, compile time and peak memory; the report is stable enough for CI regression comparisons.

- [~] OM126. Optimization reaches deterministic fixed points (M).
      Dec 4, opt-tooling batch: tests/tooling/om126-fixedpoint-check.py hashes
      exact `fid opt` output across repeated processes. Smoke: PASS, two
      identical processes on tests/midend/fold.fd with build/r14/fid.exe.
      Left: bounded fixed-point/cycle detection in the pipeline itself and
      cross-platform byte comparison.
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

- [~] OM130. Pass-order interactions are matrix-tested (M).
      Dec 4, opt-tooling batch: tests/tooling/om130-pass-order-matrix.py runs
      native-emitter behavior matrices with single-pass disables and pairwise
      written-order disable combinations. Smoke: PASS on tests/midend/fold.fd
      with `--passes fold,dce` (5 configurations). Left: a real pass-pair
      reordering control and the full semantic corpus matrix.
      Today: kill switches prove some passes optional, but pairwise order interactions are mostly unknown.
      Done when: a scripted matrix flips selected pass pairs and individually disables passes on a semantic corpus; unexpected output differences are blocking failures.
      Dec 4 (written; one small real run): scripts/pass-pairs.py
      (standard-library Python) builds a semantic corpus
      (tests/midend/*.fd and 35 bootstrap programs with Expected blocks:
      loops, both inliners, closures, floats, strings, match, tail
      calls) with each default-on mid-end pass off, with 35 interacting
      pass pairs off together (each pair's reason in the script; PAIRS=
      overrides), and with each opt-in pass on alone and with its
      partners off; every run's output and exit code is compared with
      the program's own Expected block on BACKEND=emit|nat|ccompile
      (FID_C_IROPT=1)|run, and any difference not in KNOWN exits 1; a
      failure only when both passes are off is marked "pair only". Pass
      names are read from the compiler's source (47 default-on, 9
      opt-in) and a name the compiler does not read stops the script. It
      writes results.tsv, matrix.tsv (program x configuration) and
      summary.txt under build/pass-pairs/<backend>/; documented in
      docs/verification/kill-switches.md. The compiler has no pass-order
      switch, so order is exercised by removing what runs between passes
      and adding opt-in ones. Checked with a fake compiler (pair-only
      miscompiles, wrong exit codes, build failures, KNOWN) and once
      with build/r11/fid.exe on emit (LIMIT=2, base and inline+sccp: 4
      of 4 runs as expected, after a fix so a relative FID path works
      from the per-run folders). Still needed: a full run (about 5,600
      builds by default) or a LIMIT/ROUNDS subset as a gate, triage of
      its first failures, and a subset in verify-nightly; then [x].

- [x] OM131. Optimization explanations are actionable (S).
      Verified Dec 4 with build/r16 (two-step build r15 -> r16a -> r16; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23; LSP probes, midend 114 ok, switch-check ok): tests/tooling/om131-explain-reasons-check.sh PASS. Two fixes on the way: its branch cases used functions the mid-end inlines and folds at their only call (nothing missed, so nothing to report): the parameter case is now a function that stays (two calls combined with `-`: a `+` or a self-call is turned into a loop by tail-recursion elimination), the global case a recursive one; and checks.fd explain_slot_param names the parameter when the branch reads a slot whose only store is that parameter.
      Dec 4 (written, not yet built or run): `fid explain <file.fd> --missed [<name>]` (iropt.fd `iropt_explain_missed`; without a name, the program's own functions) prints one line per optimization not made, each naming its constraint (alias, effect, ownership, panic, input, size): scalar replacement of a small local Vec, probed on a copy with LF14's own tests (`iro_vs_dbg` reasons mapped by `iro_vs_constraint`; a Vec that could go says vecsroa is opt-in); each second owner the ownership rule needs (checks.fd `explain_missed_copies`, CP4's reason); each branch iropt_native did not fold, with what its condition depends on (checks.fd `explain_branch_why`: a parameter, a global or slot read, a call, a block parameter); each call it left with the inliner's reason and a `[<kind> constraint]` suffix (`iro_why_constraint`; `iro_not_inlined_why` now names the callee of a blocking call, and a panic call as such); each runtime check kept, with the range analysis' reason. Flag in cli.fd and main.fd fid_known_flags. Test: tests/tooling/om131-explain-reasons-check.sh (FID=; six programs: Vec handed to a call, Vec at an unproved index, branch on a parameter, branch on a global, a Vec copy, a recursive call). Left: build, run the test, fix expectations the build disagrees with.
      Today: `fid explain` exposes selected decisions, but users cannot reliably connect a missed optimization to a cause.
      Done when: for representative missed scalar, branch, copy/drop and inline cases, output names the blocking alias, effect, ownership or panic constraint.

- [x] OM132. The mid-end has a dedicated regression corpus (S).
      Verified Dec 6 with build/batch50/fid-final.exe: scripts/midend-check.sh reports 131 ok, 0 failed over tests/midend, including exact optimized-IR assertions, run, pe_ir emit, emit --nat and pass-off output checks. The final build/batch50/fid-tvstore.exe rerun, including gvn_ops.fd, reports 150 ok, 0 failed. The main workflow runs it as "Directed mid-end corpus and exact IR assertions (OM132)"; scripts/ci-wiring-check.sh accepts that wiring.
      Verified Dec 4 with build/r15 (two-step build r14 -> r15a -> r15; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23): scripts/midend-check.sh 114 ok, 0 failed over tests/midend/. Still left: wiring it into normal verification (verify.sh / a CI workflow).
      Today: optimization coverage is mixed into broad bootstrap tests.
      Done when: `tests/midend/` or an equivalent corpus contains small directed cases per pass with exact IR or generated-output expectations and runs in normal verification.
      Progress Dec 4 (written; corpus run on build/r14/fid.exe, the new tagcse pass not yet built): tests/midend/ holds 16 programs (fold, sccp, gvn, licm, dse, dce, inline, promote, loops (iv/unroll), version, devirt, tailcall, paramrange, forward, matchfacts, tagcse), each with an `// Expected output:` block, a case where its pass fires and edge cases where it must not (aliasing write, `&mut` callee, printing/global-writing call, zero-trip loop with a division by zero, i64 limits, NaN), and `//@ pass: <FID_IROPT_OFF value>` lines; tests/midend/README.md. scripts/midend-check.sh (FID, default release/fid.exe; MIDEND_MODES, MIDEND_OFF) runs each on `run`, `emit` and `emit --nat` (Windows) and rebuilds the native lanes once per `//@ pass:` line with that switch off: 114 ok, 0 failed on r14. Left: run it on a compiler with tagcse built in; hook it into normal verification (verify-nightly / scripts/nattools-gates.sh); IR-level expectations (the corpus checks output only).

## M. Scalar, memory and dataflow optimization (OM133–OM145)

`lower.fd` still represents many scalar locals through alloca/load/store memory even when SSA promotion later removes much of it. These goals close the remaining representation and dataflow gaps without weakening zeroization, persistence or panic behavior.

- [ ] OM133. SSA promotion coverage is complete and reported (M).
      Today: promotion handles plain locals, but unsupported shapes disappear into generic memory behavior with no report.
      Done when: every non-promoted alloca is classified by reason; the common supported cases are promoted; `fid explain --alloc` reports the exact blocker.

- [x] OM134. Dead allocas are removed after promotion (S).
      Verified Dec 6 with build/ci-audit/fid-final-windows-c/fid.exe (fid 1.0.0+dev, tree 9350205a): FID_IROPT_STATS=1 fid emit on the om134 probe reports "dead allocas 82" and "pass dalloca: 124 calls, -507 +0 instructions"; the program prints 90 both with the pass on and with FID_IROPT_OFF=dalloca; om-c-prune-modes-check.sh passes "ok om134 ... same output on and off" (logs build/om10/om134-check2.sh run, build/om10/om-c-prune2.log).
      Today: optimized IR can retain allocas whose loads and stores were already eliminated.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): iropt pass `dalloca` (`iro_dead_allocas`, after dce; FID_IROPT_OFF=dalloca): an `Alloca` no instruction uses is deleted unless `zeroize_locals`, `persist_vars`, `drop_locals` or, under `emit -g`, `dbg_locals` names it; its own bit in the function cache key; FID_IROPT_STATS counts it. om-c-prune-modes-check.sh has the IR test.
      Done when: unused stack slots are deleted when not visible to zeroize, persistence, debug or drop machinery; IR tests assert their absence.

- [x] OM135. Global value numbering is available (M).
      Verified Dec 6 with build/batch50/fid-tvmodel.exe: tests/midend/gvn_ops.fd has 12 passing exact-IR assertions proving that duplicate arithmetic, checked division, comparisons, integer extension, field addresses and array element addresses reuse their dominating values. The second array load reuses the first elemptr while both bounds-check branches and all 29 instructions remain. The program also passes run, emit and emit --nat with gvn and gvn,forward disabled; gvn.fd retains the dominance and mutation edge cases, and tv/dce_gvn.tvp accepts duplicate checked division but rejects unsafe replacements.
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

- [x] OM150. Enum tests avoid repeated tag loads (S).
      Verified Dec 4 with build/r15 (two-step build r14 -> r15a -> r15; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23): tagcse removes 9 tag loads in 3 functions of the midend corpus; midend-check 114 ok; switch FID_IROPT_OFF=tagcse.
      Today: nested matches can reload and recompare the same tag through memory or duplicated IR.
      Done when: repeated tag extraction is commoned when aliasing and mutation rules allow; generated output shows one tag read per immutable decision chain.
      Progress Dec 4 (written, not yet built or run; `fid check compiler/main.fd` with build/r14 says no errors): iropt pass `tagcse` (iropt_me.fd `ime_tag_cse`, run by iropt.fd after gvn; FID_IROPT_OFF=tagcse, kill-switches.md row, function-cache key bit 23). An i64 load of field 0 (the tag word every match/`if let` test reads) in a block reuses the same place's load from the dominating chain: carried into a block from its immediate dominator when the block's only predecessor is it, else when every block between them (at most 64, no path back into the block) has no ime_barrier and nothing ime_writes says may write the place (stores, struct copies, calls by the LF4 alias query); the else chain of a match, `if let` chains, a match nested in an arm and back-to-back matches of one value. FID_IROPT_STATS=1 prints "iropt: tagcse N tag loads removed in M functions". Test: tests/midend/tagcse.fd (the arm assigning the scrutinee, a `&mut` call between matches, a loop changing the value); passes on r14 without the pass. Left: build, run tagcse.fd and the corpus with it on and off, read the stats line and the emitted code for one tag read per chain; the C path runs no IR optimizer, so C output is unchanged.

- [ ] OM151. Guaranteed tail calls are exploited (M).
      Today: tail-position calls generally keep ordinary frame setup and trace behavior.
      Done when: sibling/tail-call optimization is applied where ABI, ownership drops, trace fidelity and target rules permit; recursion and panic tests document the cases that must not tail-call.

- [ ] OM152. Trait-object calls are devirtualized when closed (L).
      Today: dynamic dispatch conservatively roots many method implementations.
      Done when: exact-type, finite-type-set and whole-program devirtualization replace indirect calls where proven; unreachable implementations no longer root merely because of the erased indirect call.

- [ ] OM153. Closure direct calls are propagated (M).
      Today: closure environments and indirect calls obscure simple cases where the callee is constructed and used locally.
      Done when: closure creation/use chains are tracked enough to direct-call known functions; capture layout and ownership behavior remain unchanged; dynamic cases keep the generic path.

- [>] OM154. Hot/cold block layout is coherent across backends (M). → merged into OP15 (competitive-roadmap.md), Dec 4 2026; its text is kept there.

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

- [x] OM169. The generated-C type lattice is written down (S).
      Verified Dec 6: docs/reference/codegen-c-types.md (row added to INDEX.md) maps every IrType to its canonical C type, storage representation and conversion rule, taken from codegen_c.fd (c_type line 1230, c_type_global line 1304, cast_arg line 1577, ir_type_size ir.fd line 218); tests/tooling/om169-type-lattice-check.py run with build/ci-audit/fid-final-windows-c/fid.exe passes 13/13, including a codegen mutation: narrowing the int64_t slot that receives 2^40 to int32_t changes the output 1099511627790 -> 14 (log build/om10/om169.log).
      Today: IR types, word-layout types, vector element types and C types are related by local special cases.
      Done when: one document and one implementation map each IR type to canonical C representation, storage representation and conversion rule; codegen mutations test the rule.

- [ ] OM170. Narrow integer arithmetic is exact and economical (M).
      Today: narrow values often widen to `int64_t`, operate, cast back and rely on canonicalization.
      Done when: widen/operate/truncate chains are simplified only under a proven sign, width and overflow rule; exhaustive narrow-integer differential tests pass.

- [x] OM171. Boolean representation is canonicalized (S).
      Verified Dec 4 with build/r15 (two-step build r14 -> r15a -> r15; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23): test_om171_bool_canon prints its expected output on run, ccompile and emit (om42-c-decls-check). The native backends' own bool handling was not changed.
      Dec 4 (written, not yet built or run): the C path's invariant is
      written down once (codegen_c.fd, comment "OM171: the bool invariant",
      and docs/archive/file-analysis/codegen_c.md): every IR Bool is a C99 `bool`,
      which holds 0 or 1 whatever is stored; the non-canonical entry points
      are named (a word holding a bool: Vec<bool> elements, thunk and task
      word arguments, a callee whose C result is not `bool`; `as bool` from
      a non-bool) and normalize once. Removed: the `(bool)` of a bool stored
      into a bool slot (`v10 = (bool)v9;`), of a bool function's result
      (`v = (bool)is_pos(..)`), of a Bool-to-Bool BitCast, and the
      `(bool)` around `(w != 0)` (`cg_bool_canon`, `cg_word_to_bool`). Every
      removed cast converted a bool to bool, or sat in an assignment to a C
      bool that converts anyway: the generated code means the same. Switch:
      `FID_C_OFF=boolcanon`. On build/r14's C of the new test, the forms
      the check counts number 326. Test: tests/bootstrap/test_om171_bool_canon.fd
      (comparisons, `!`/`!!`, `&&`/`||`, bool fields, Vec<bool>, bool
      arguments and results, bool == bool, `as i64`; expected output
      checked on `run` and r14's `ccompile`), checked by
      tests/tooling/om42-c-decls-check.sh on run, ccompile and emit.
      Left: run it on the rebuilt compiler and the other backends' lanes;
      `!!x` stays two IR negations (an IR-level fold, not the C
      generator's); the native backends' bool handling is not looked at.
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

- [~] OM179. Every hot runtime helper has an inline-versus-call audit (S).
      Dec 4, seventh batch (written, not yet built or run):
      tests/tooling/om179-inline-audit.py gives each hot helper (allocation,
      ownership, strings, Vec, HashMap, printing, trace frames; or `--hot
      FILE`) its class from the source: always-inline, compiler-inline (C
      `static inline`, or a core function codegen_c.fd special-cases by name),
      runtime-call, cold (P_COLD, P_ALLOC_COLD, the noinline macros); with
      `--profile FILE` it adds samples and flags runtime-call helpers in the
      top 20. `--check` passes: 41 helpers, 16 compiler-inline, 25
      runtime-call. Left: the measurements (a profile of the corpus) that
      justify each class.
      Today: some helpers are handwritten C, some are Fides functions, and some are special-cased by codegen without a unified cost rationale.
      Done when: hot helpers are classified as always-inline, compiler-inline, runtime-call or cold; measurements justify each class.

- [ ] OM180. Typed Vec fast paths cover all scalar element kinds (M).
      Today: typed vector inlining is partial and depends on layout-code recognition.
      Done when: all integer, float, bool and pointer-like element kinds have correct fast paths; tagged/owned/compound kinds fall back explicitly; endianness is tested.

- [~] OM181. Print locking is conditional and composable (M).
      Dec 4, fourth batch (written, not yet built or run):
      `p_print_line_begin`/`_end` are no-ops (P_SINGLE_THREAD_PRINT) in a
      program whose live code makes no thread, task, channel, async or
      I/O-worker call, calls through no pointer, registers no C callback and
      declares no extern of its own (codegen_c.fd `cg_compute_bare_prims`,
      `cg_is_thread_call`, `g_c_threads`); without pruning the lock stays.
      Left: a threaded println test and a single-threaded one, the println
      benchmark.
      Today: line-lock pairing protects output even for writes that cannot interleave or programs with no concurrency.
      Done when: single-threaded and non-interleaving cases use a proven cheaper path; concurrent output ordering remains exactly defined and stress-tested.

- [ ] OM182. Allocation fast paths are inlined selectively (M).
      Today: small-object allocation crosses generic runtime calls even for obvious size-class cases.
      Done when: fast-path allocation is inlined where allocation semantics and failure behavior are preserved; slow paths remain cold; leak/allocator statistics stay correct.

- [~] OM183. Trace frames avoid repeated dynamic initialization (M).
      Dec 4, fifth batch (written, not yet built or run): under -g a
      function's name and file are one `static const __p_trace_desc` per
      function and a trace frame holds a pointer to it, the parent and the
      line (codegen_c.fd; `__p_trace_push(&__p_tf, &__p_td)`, readers through
      `P_TF_NAME`/`P_TF_FILE`): one store fewer per call. Left: per-line
      stores, the recursive, threaded and panic trace tests.
      Today: logical frames perform per-entry setup and per-line stores even when static information dominates.
      Done when: immutable frame components are static or table-driven; dynamic state is minimal; recursive, threaded and panic cases keep exact traces.

- [~] OM184. Panic paths are physically cold (S).
      Progress Dec 6 (measured with build/ci-audit/fid-final-windows-c/fid.exe): P_COLD (__attribute__((cold))) is emitted on p_panic, p_panic_ln and __p_panic_do (5 P_COLD sites in hello's generated C); a panic probe's output is byte-identical with and without the attribute (rc=1 both); PE .text is unchanged at every opt level (-O1/-O2/-O3: 295424 vs 295424; -Os: 139776 vs 139776) because lld-link merges .text.unlikely into .text on COFF. Gap: a smaller .text on a target whose linker keeps cold sections separate (ELF .text.unlikely) (logs build/om10/om184-final.sh, build/om10/om184-optlevels.sh).
      Dec 4, third batch (written, not yet built or run): `p_panic`,
      `p_panic_ln` and `__p_panic_do` are declared `__attribute__((cold))`
      (P_COLD, GCC and clang): the compiler moves them and the branches to
      them out of the hot path. Left: the measurement (.text size, a
      benchmark).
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

- [~] OM188. C/native optimization parity is reported automatically (S).
      Dec 4, sixth batch (written, not yet built or run):
      tests/tooling/om188-parity-report.py runs the mid-end on each program of
      tests/opt/corpus and tests/midend on the C path (FID_C_IROPT=1 dump-c)
      and the native path (emit), reads both `iropt:` stat lines into pass ->
      functions changed, and reports each pass whose counts differ, with the C
      object and native executable sizes; tests/opt/parity-notes.txt lists the
      intentional differences (dead functions, envtrim) and `--check` fails on
      an unexplained one. Left: running it; operation counts of the final
      code.
      Today: it is hard to know whether a missed optimization belongs to the mid-end, C backend or native backend.
      Done when: a report compares normalized IR and final operation counts per backend on the corpus; intentional differences are annotated.
      Dec 6: the report now builds and links both paths and prints normalized IR and decoded final-instruction counts. On fold.fd it builds cleanly but reports C IR 145 -> 82 versus native 9042 -> 8011 and 20 unexplained differences. FID_LOWER_ALL=1/FID_PE_PRUNE=0 do not make the populations equivalent: native merges its IR runtime while C links the handwritten C runtime. Whole-module differences therefore remain structural, not evidence of a particular optimizer defect; a common per-function comparison is still needed.

- [~] OM189. ABI behavior has executable oracle tests (M).
      Dec 4, opt-tooling batch: tests/tooling/om189-abi-oracle.py compares
      interpreter, native-emitter and C-backend behavior on the ABI-focused
      bootstrap tests. Smoke: PASS on test_natabi_leaf.fd in both native and C
      lanes with build/r14/fid.exe. Left: generated FFI scalar/record shape
      cases, every tier-one target and caller/callee/callback isolation.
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

- [~] OM194. Cross-target codegen has a semantic oracle corpus (M).
      Dec 4, opt-tooling batch: tests/tooling/om194-target-oracle.py compares
      cross-target stdout/stderr/exit status with the host oracle through qemu
      or Node/WASI. Smoke: PASS on tests/bootstrap/hello.fd for wasm32-wasi
      with build/r14/fid.exe. Left: the directed integer/float/alignment,
      calling, panic and concurrency corpus plus tiered failure policy.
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

- [x] OM199. Function ordering is stable under optimization (S).
      Verified Dec 6 with build/ci-audit/fid-final-windows-c/fid.exe (fid 1.0.0+dev, tree 9350205a): om199-profile-ties-check.sh exits 0 — "both profiled runs preserve program output", "tied profile records are byte-identical", "the profile contains the tied calls" (log build/om10/om199b.log).
      Dec 4, second batch (written, not yet built or run): the profile file breaks equal counts by name (pgo.fd `pgo_order_ties`): its names were in first-call order, which threads and tasks change between runs. Layout ties keep the source order, the same on every build. Left: a reproducibility test with two runs.
      Today: reachability, PGO and inlining can alter emission order in ways that affect reproducibility and cache hit rate.
      Done when: ordering rules are explicit, stable across platforms and included in reproducibility tests; profile ordering is deterministic for tied scores.

- [~] OM200. Duplicate generic instances are coalesced when legal (M).
      Dec 4, opt-tooling batch: tests/tooling/om200-instance-coalesce-audit.py
      hashes normalized generated-C function shapes and reports exact duplicate
      instances without deciding legality. Smoke on build/om119/control.c:
      1022 functions, 6 duplicate groups / 12 candidate instances. Left:
      provenance-aware legality rules, actual coalescing and size measurements.
      Today: monomorphized copies can differ only by names, provenance or layout-compatible types.
      Done when: identical instances are merged only when type identity, drop behavior and function identity semantics permit; binary size reductions are measured.

- [ ] OM201. Comptime evaluation is memory-disciplined (M).
      Today: comptime expansion can create large temporary structures whose cost is not budgeted separately.
      Done when: comptime has explicit memory/time limits, accounting and cache reuse; failures are deterministic diagnostics rather than machine-dependent OOMs.

- [ ] OM202. PGO can select pass intensity (M).
      Today: profile data mainly affects order/layout, not how much optimization a function receives.
      Done when: hot functions receive deeper optimization and cold functions cheaper size-oriented treatment under a reproducible policy; profile corruption never changes semantics.

- [x] OM203. Size and speed modes have a conflict matrix (S).
      Verified Dec 6: the supported combinations, the refused ones and each combination's expected artifact shape are written down in docs/reference/ccompile-modes.md (row added to INDEX.md); run with build/ci-audit/fid-final-windows-c/fid.exe on tests/bootstrap/hello.fd, the five accepted pairs print their note and exit 0, and --fid-opt off with --iropt or --size exits 1 with "error: --fid-opt off keeps the program as written; it cannot go with --iropt or --size" (log build/om10/om203.log).
      Dec 4, fourth batch (written, not yet built or run): `ccompile` says on
      stderr which mode wins when two pull apart (main.fd `c_mode_check`):
      `--size` with `--debug`/`-g`, `--release`, `--cc-opt <n>`, `--profile`,
      `--leaks`/`--mem`/`--checked-alloc`, and `--debug` with `--release`;
      `--fid-opt off` with `--iropt`/`--size` is refused (OM82). Left: the
      expected artifact shape of each combination written down, tests of the
      notes.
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

- [~] OM213. Generated C is audited for undefined behavior (M).
      Dec 4, opt-tooling batch: tests/tooling/om213-c-ub-audit.py statically
      scans generated C for hard UB shapes and separates aliasing casts needing
      review from documented implementation-defined integer-memory boundaries.
      Smoke on build/om119/control.c: 0 hard findings, 7 aliasing review
      findings. Left: UBSan/ASan/strict-aliasing lanes and explicit exception
      boundaries on a directed corpus.
      Today: casts, aliasing, unaligned access, integer conversion and object lifetime are reviewed manually.
      Done when: generated C passes UBSan/ASan/strict-aliasing lanes on a directed corpus; exceptions are isolated behind documented implementation-defined boundaries.

- [~] OM214. The compiler warns about optimization pessimizations it cannot fix (S).
      Dec 4, fourth batch (written, not yet built or run): `fid lint --perf`
      also names two costs the optimizer cannot undo (compiler.fd
      `lint_perf_param_changed`, `lint_perf_ty_owned`): a by-value
      `str`/`Vec`/`HashMap` parameter the body assigns or changes in place
      (push, set, insert, remove, ...), which is copied whole at entry, once
      per parameter; and `x.clone()` in a loop. Each has its Fix line. Left:
      triage on the stdlib and the compiler (`str_names.clone()` in loops will
      show), tests.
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

## Moved here on Dec 4 2026 from competitive-roadmap.md

> These goals kept their IDs and their whole text; competitive-roadmap.md keeps a `[>]` line for each.

### Track BM — Measure honestly (competitive)

- [~] OP15. Block layout for hot paths, using likely branches (M). Native: no jump to
      the block laid out next; a branch inverts its condition to fall through.
      Checked Nov 15 (llvm WP17): nat_ir moves the panic paths of each
      function to its end (`ng_cold_last`) and functions that are only
      panic paths to the end of the image; `--profile-use` puts the
      functions a run called most first (`pgo_apply`, OP30). Nov 16 (not
      yet built): the language's hint: `@cold` on a function and core's
      `cold_path()` (Rust's `std::hint::cold_path`) mark the unlikely side;
      compiler.fd `cc_collect_cold_hints` records the `@cold` functions and
      compiler/ast.fd `is_cold_fn_hint(callee)` answers for any backend
      (test_frontend_cold_hint); pe_ir's `PeirGen_is_cold_fn` asks it, so
      a block that calls one is laid out with the panic blocks
      (`PeirGen_block_cold`). Left: nat_ir `ng_cold_last` asking
      `is_cold_fn_hint` for its calls (it moves only trap segments); a
      block-level profile.
      Nov 16, pe_ir (not run yet): blocks are no longer in IR order — cold
      ones (a panic, a call to a function that only panics or is `@cold`,
      `cold_path()`, Unreachable) go after the rest of their function
      (pe_ir.fd `PeirGen_block_order`; a block moves only when neither it
      nor the block before it falls through), and functions that only
      panic are found first (`PeirGen_find_cold_fns`). `FID_PE_OFF=layout`:
      IR order. Test: test_windows_cold_layout.fd, scripts/pe-win-check.sh.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — test_machine_cold_layout and test_machine_pgo_layout pass on
      run and ccompile and, with NATIVE=1 cross-test, on x86_64, aarch64 and
      riscv64 Linux (also under FID_VERIFY=1); FID_NAT_OFF=coldhint changes
      the image; `run --profile` records block counts. Left: the profile
      layout does not do what its test describes: scale is inlined by
      default, and with inlining off the never-entered block is still the
      fall-through after the branch (only a sub-block moves past the
      epilogue); the mid-end does not use the block counts for layout.
      Alias OM154 (optimisation-roadmap.md, was [ ]), merged here Dec 4 2026. Its entry, as it was:
        OM154. Hot/cold block layout is coherent across backends (M).
        Today: panic, cold annotations and profile information influence different backends unevenly.
        Done when: one layout analysis orders hot paths first and cold paths last with target-specific cost input; generated C and native output both expose measurable layout improvements or documented parity.

## Moved here on Dec 4 2026 from cons-roadmap.md

> These goals kept their IDs and their whole text; cons-roadmap.md keeps a `[>]` line for each.

### C. Generated-code speed (CN21–CN32) (cons)

- [~] CN22. Calls: fib(40) native within 1.25x of Rust (M).
      Dec 2: where the time went: Rust's fib is one call and a loop
      (LLVM's accumulator recursion: `fib(n - 1) + fib(n - 2)` keeps the
      first call and loops on the second), half the calls; fid made both.
      Changed: iropt.fd `iro_tailcalls` turns `return x + f(args)` into a
      loop with an accumulator when it is the same program with checked
      adds: every added and returned value >= 0 (LF10 parameter facts and
      the range analysis, `iro_tacc_nonneg`) and nothing else in f can
      panic or be seen (`iro_tacc_ok`); `FID_IROPT_OFF=tailacc`; tests
      test_cn22_tailacc.fd, test_cn22_tailacc_overflow_fail.fd. pe_ir:
      an Alloca nothing reads gets no address (`FID_PE_OFF=deadalloca`).
      Measured (benchmarks.md, Dec 2; busy machine, interleaved): fib
      pe_ir 0.607 -> 0.297 s, `--nat` 0.564 -> 0.319; against Rust 0.183
      s: 1.47x on pe_ir, 1.67x on `--nat`. Left: the per-call frame (push
      rbp, two callee-saved registers saved and restored, 0xc0 bytes:
      pe_ir saves with movs into a frame it always builds) and a quiet
      machine for the verdict.
      Dec 2 evening, quiet machine (benchmarks.md, "Dec 2, 2026
      (evening)"; fid-cg3 built from the working tree, best of 5): fib
      pe_ir 0.547 -> 0.252 s, `--nat` 0.523 -> 0.296; with tailacc and
      deadalloca off the same compiler gives 0.542. Rust 0.180: 1.40x on
      pe_ir, 1.65x on `--nat`. Not done: 1.25x needs the per-call frame
      made smaller (the leaf-ish recursive call still builds rbp, saves
      two callee-saved registers and reserves 0xc0 bytes) and
      `bench/check.sh` run.
      Today: 0.77 to 0.95 s against Rust's 0.39 to 0.61 s (Nov 28, loaded
      machine); 1.34 against 0.53 on Nov 2. The release roadmap's target
      was 1.0 s. Rust's release build drops the overflow check Fides keeps,
      which explains part of the gap and not all of it.
      Done when: `bench/check.sh` passes with fib native at most 1.25x Rust
      on the quiet machine; this entry says where the time went (`--time`,
      a profile).
- [~] CN23. Float loops: n-body and spectral-norm within 1.5x (M).
      Dec 2: measured with a compiler of HEAD + this day's changes
      (benchmarks.md, Dec 2; busy machine): spectral pe_ir 0.225 s against
      Rust 0.165 (1.36x: within the goal on pe_ir; `--nat` 0.674, 3.9x);
      nbody 1.171 s pe_ir, 1.090 `--nat`, against Rust 0.164 (6-7x).
      Changed: pe_ir emits `math_sqrt` as `sqrtsd` (it called a thunk to
      msvcrt's sqrt; `peir_is_c_sqrt`, `FID_PE_OFF=sqrt`, test
      test_cn23_sqrt_inline.fd): nbody pe_ir 1.439 -> 1.258. Where nbody's
      time goes: per step 170 `Vec<f64>` reads and 75 writes, each with
      its bounds and header checks and its value through the frame, where
      Rust keeps the five bodies in registers; the 1.5x needs the small
      Vecs scalar-replaced (vecsroa rewrites none of them today, CN31) or
      the header checks hoisted out of the loops. Left also: `--nat` still
      calls nat_c_sqrt (a new machine op on three targets) and spectral on
      `--nat`.
      Dec 2 evening, quiet machine (benchmarks.md, "Dec 2, 2026
      (evening)"): spectral 0.211 s pe_ir, 0.621 `--nat`, Rust 0.160:
      1.32x on pe_ir (within the goal), 3.83x on `--nat`; nbody pe_ir
      1.292 -> 1.115 (sqrtsd), `--nat` 1.011, Rust 0.160: 6.97x and
      6.28x. Not done: nbody on both backends and spectral on `--nat`.
      Today: on Nov 17, native 4.17 s and 2.30 s against Rust's 0.55
      and 0.61; through C 2.53 and 0.79. MI14 put floats in float registers on
      every target after those runs; neither was re-measured.
      Done when: nbody and spectral native at most 1.5x Rust on the quiet
      machine. If a current compiler is already there, the entry records
      the measurement and closes.
- [~] CN24. `Vec` index loops and checked arithmetic: within 1.5x (M).
      Dec 2: found and fixed: the `spec` pass (WP14) cloned Vec_get,
      Vec_set, Vec_len and Vec_push per constant argument (`perm.get(0)`
      became a call to `Vec_get_sc2_0`, `is.set(m, 0)` one to
      `Vec_set_sc3_0`), which pe_ir and nat_ir then could not expand at
      the call site; iropt.fd `iro_spec_backend_inline` leaves them alone
      (`FID_IROPT_OFF=specvec`). Measured (benchmarks.md, Dec 2; busy
      machine): fannkuch pe_ir 5.65 -> 4.56 s, `--nat` sieve 0.84 ->
      0.15, regex 2.60 -> 1.48. Against Rust: loop 1.00x on pe_ir (2.3x
      on `--nat`), sieve 2.4x (Rust's 0.061 s had a spread of 1300%: not
      a measurement), fannkuch 2.2x on both. Left: fannkuch's flip loop
      (each get/set re-reads the Vec header and re-checks code, capacity
      and type words: about 45 instructions a swap), `--nat`'s loop, TG11
      and OP22 (not touched).
      Dec 2 evening, quiet machine (benchmarks.md, "Dec 2, 2026
      (evening)"), Rust in the same session: loop pe_ir 1.378 s against
      1.392 (0.99x, within), `--nat` 3.647 (2.57x); fannkuch pe_ir 4.285
      -> 3.634 (1.99x), `--nat` 4.675 -> 4.472 (2.44x); sieve pe_ir 0.128,
      `--nat` 0.731 -> 0.120, Rust 0.045 with a spread of 1422% (2.5 to
      2.8x on the best run). Only the loop on pe_ir meets 1.5x.
      Today: on Nov 17, fannkuch native 11.40 s against Rust 4.85.
      MI14:
      `--nat` is 2.34x slower than pe_ir on the counted loop and 3.56x on
      the sieve. OP22: reductions are never vectorized, and checked `+`
      lanes hold the vectorizer back. TG11: two reductions not vectorized.
      Done when: fannkuch, sieve and the 2-billion-iteration loop are
      native at most 1.5x Rust on the quiet machine; TG11's two reductions
      are vectorized; OP22's "Left" line is gone.
- [~] CN25. `HashMap<i64, i64>`: k-nucleotide within 2x (M).
      Today: on Nov 17, 10.97 s native and 4.57 s through C against
      Rust 1.84: 35 million inserts and lookups. No goal of any roadmap names
      it.
      Done when: k-nucleotide native at most 2x Rust on the quiet machine;
      this entry says what changed (hash function, probing, whether `get`
      and `insert` are inlined).
      Dec 2 (partly): `HashMap_insert_i`, `get_or_i` and `contains_i` of a
      map with integer keys and word values that has control bytes, no
      seed, no sharer and no region probe it in one function
      (stdlib/core.fd `hm_int_fast_find`, `hm_int_fast_put`: the header
      read once, `hm_int_hash` and the SWAR group match written out);
      anything else (an empty or full map, struct or owned values, a
      flood, a reserved key) takes the general path. Hash function and
      probing are unchanged (the multiply-xorshift `hm_int_hash`, 8-slot
      control-byte groups, linear over groups); neither call is inlined
      into the program's loop (iropt inlines one-block callees only), and
      the program still looks each k-mer up twice (`m.insert(key,
      m.get_or(key, 0) + 1)`; Rust's `entry` once). Measured on a busy
      machine (load 74-91%, best of 5, docs/benchmarks.md Dec 2): C 1.92 ->
      1.18 s, pe_ir 5.64 -> 2.79, --nat 4.08 -> 2.78, Rust 0.79: native is
      3.5x, through C 1.5x. Left: an entry-style update (one probe), or the
      backends inlining the fast probe; then the quiet-machine run.
- [~] CN26. Big integers: pidigits within 3x (M).
      Today: 64.57 s native and 67.78 s through C against 3.67 to 5.98 s
      for Rust, Zig, GCC and Go (11 to 18x). `stdlib/bigint.fd` keeps
      base-10^9 limbs in a `Vec`, makes a new `BigInt` for every operation,
      and the spigot's two quotients go through the general long division.
      No goal names it.
      Done when: pidigits at most 3x Rust and Go on the quiet machine with
      the same output hash; the timing is one of `bench/check.sh`'s rows.
      Dec 2 (all but the quiet machine): stdlib/bigint.fd keeps base 2^30
      limbs (a limb product splits with a shift and a mask, no division by
      10^9), its limb loops go through the buffer's address and are
      @wrapping, a quotient the top three limbs fix costs O(1)
      (`bi_quot_top`: the spigot's two quotients no longer run the long
      division), and in-place functions (`bigint_mul_i64_in`,
      `bigint_add_mul_i64_in`, `bigint_copy_in`, `bigint_add_in`,
      `bigint_sub_in`) update a number in its own limbs, which the
      benchmark now uses as the Rust/C++/Zig versions and Go's math/big
      do. Same output hash (1413423979). Busy machine (load 74-91%, best
      of 5): C 16.06 -> 1.17 s, pe_ir 32.61 -> 1.82, --nat 50.62 -> 1.15;
      Rust 2.45, Go 1.50 (at most 1.2x Go, faster than Rust). `bench/check.sh`
      measures `game/fides/pidigits.fd` by default (its `ROWS`). Left: the
      quiet-machine run (CN21).
- [~] CN27. Sorting within 2x (M).
      Today: on Nov 17 (real work), sort of 5 million integers 2.56 s
      through C and 7.07 s native, against 0.46 s (Rust) and 1.35 s
      (Zig).
      Done when: `Vec::sort` at most 2x Rust's `sort_unstable` on the quiet
      machine on both backends; whether it is stable is in its comment and
      in reference §13.3; `test_vec_sort` unchanged.
      Dec 2 (all but the quiet machine): from 512 elements a Vec of words
      is radix sorted (stdlib/core.fd `vec_radix_sort`: 8 bits a pass over
      only the bytes in which the words differ, through a buffer of n
      words), shorter ones heap sorted; not stable (said in `Vec_sort`'s
      comment and reference §13.3). Busy machine (load 87%, best of 5): C
      1.83 -> 0.21 s, pe_ir 4.20 -> 0.23, --nat 5.09 -> 0.24, Rust 0.21:
      1.0-1.14x. There is no `test_vec_sort.fd`; the sort tests
      (test_verify_bm_sort, s13_3_vec_sort_*, test_collections and the
      f64/f32 sorts) are unchanged and pass; test_cn27_vec_sort_radix.fd
      is new (radix against heapsort on signed, top-byte-only, sorted,
      reversed and equal words). Found: `Vec<u64>.sort()` sorts as signed
      on every backend, before and after (the lowering calls `Vec_sort`;
      core's `vec_sort_unsigned` serves only the u64 keys of a map). Left: the quiet-machine run.
      Alias FC129 (compiler-roadmap.md, was [~]), merged here Dec 4 2026. Its entry, as it was:
        FC129. Replace core's heapsort behind `Vec::sort` (M, perf).
        core.fd:4093-4129 is a binary heapsort; the sort benchmark is 5x Rust through C and 8x natively.
        Done when: `SUITE=work ./bench/run.sh sort` is within 2x of Rust through C and every sort test passes on run, ccompile, emit and `--nat`.
        Dec 4: the heapsort no longer runs on a long Vec: `Vec::sort` from 512 elements is core's `vec_radix_sort` (CN27, core.fd `vec_raw_sort`); the heapsort stays below 512 elements and when the buffer cannot be had. Checked with build/shared4 (a compiler built from the tree of Dec 4): the sort tests of tests/bootstrap pass on run, ccompile, emit and `--nat`, but test_cn27_vec_sort_radix on `run`, which timed out under a loaded machine (no wrong result). Left: the benchmark against Rust on a quiet machine, and that `run` leg.
- [~] CN28. File reading within 2x (M).
      Today: fileread (50 MB read three times) 1.43 s through C and 5.07 s
      native, against 0.44 to 0.52 s (Zig, Rust, Go).
      Done when: fileread at most 2x Zig on the quiet machine on both
      backends; this entry says what changed (buffering, the size of one
      read).
      Dec 2 (partly): the read is not the problem: one 50 MB `read_file` is
      one `fread` into a counted string (C runtime), and the three reads
      alone take 0.2 s of the 0.5 s through C on every backend. The scan
      is: `str_byte_at` is a call per byte. `String_byte_at` now checks a
      headered string in one short body (it called `p_str_hdr_len` per
      byte); busy machine (best of 5): C 0.49 -> 0.54 s (noise), pe_ir
      1.79 -> 1.59, --nat 1.37 -> 1.30, Zig 0.23: 2.3x through C, 6-7x
      native. Without its overflow checks (@wrapping) zig cc inlines the
      body into the loop (about 10% through C) but pe_ir got 15-25% slower,
      so it stays checked. Left: the call per byte, a backend matter: an
      intrinsic for `String_byte_at` in pe_ir and nat_ir (as `Vec_get`
      has), or iropt inlining multi-block callees; then the quiet machine.
- [~] CN29. String building within 2x (M).
      Today: strings (2 million numbers through the string builder) 0.96 s
      through C and 1.38 s native, against 0.22 to 0.48 s: 2 to 4x.
      Done when: strings at most 2x the fastest rival on the quiet machine
      on both backends; the JSON scanning table of benchmarks.md is not
      worse than it is today.
      Dec 2 (partly): `StringBuilder.append_int` and `append_char` write
      their bytes straight into the builder's {buf, len, cap} block (the
      C, Windows and Linux runtimes share it; stdlib/core.fd `sb_room`,
      `sb_put_int`, `sb_put_byte`) instead of making, appending and freeing
      a string per call; `fid run`'s numbered handles keep the old path.
      Busy machine (load 91%, best of 5): C 0.30 -> 0.19 s, pe_ir 0.52 ->
      0.26, --nat 0.50 -> 0.27; C++ 0.17, Rust 0.19, Go 0.20: 1.1x through
      C, 1.5-1.6x native. Of the native time about a fifth is the hash
      loop's `str_byte_at` call per byte (see CN28). Left: the JSON table
      was not re-measured (json.fd reads its bytes in place and does not
      use what changed), and the quiet-machine run.
- [~] CN30. Windows `emit` as fast as through C, or replaced (L).
      Dec 2 (benchmarks.md, Dec 2; busy machine, interleaved best of 5):
      pe_ir over through-C on the work set, release fid -> fid with the
      CN22-24 changes: compiler 1.91 -> 1.62, fileread 4.39 -> 4.24, hash
      1.57 -> 1.55, json 1.68 -> 1.49, regex 2.97 -> 1.68 (the spec clones
      of Vec_get/Vec_set, CN24), sort 2.16 -> 2.18, strings 1.92 -> 1.91.
      Far from 1.15x; fileread, sort and strings are the runtime's
      (pe_runtime) and the rest is code generation. MI5/MI14/MI17/RA1 not
      touched.
      Dec 2 evening, quiet machine (benchmarks.md, "Dec 2, 2026
      (evening)"): fid-cg3's `emit` over release fid's `ccompile` (zig
      cc): compiler 1.66, fileread 3.99, hash 1.45, json 1.49, regex 1.66,
      sort 1.26, strings 1.73; none within 1.15. Found: the working tree's
      C generator (codegen_c.fd, uncommitted, not this goal's change) puts
      a trace-frame push/pop and a line store in every function
      (`__p_trace_push`, against AGENTS.md known bug 15), which makes its
      own `ccompile` builds 1.6 to 2.4x slower (fib 0.372 -> 0.838 s) and
      fails tests/conformance/s2_1_never_in_value_position.fd on ccompile
      ("use of undeclared identifier 'v15'"); `ccompile` also picks gcc
      before zig cc when gcc is on the PATH (WinLibs gcc: fib 3.06 s).
      Today: on every program of the real-work set native (pe_ir) is
      slower than through C: compiler 0.97 against 0.63, JSON 2.42 against
      1.62, regex 4.42 against 2.61. MI5: 1,331 programs compared, 1,287
      same. MI14 (the machine layer as the default on Windows) and MI17
      (retire the old lowerings) are partly done and wait on BG248, BG249
      and BG251.
      Done when: on the work set the default Windows backend is within
      1.15x of through C; or MI17 is done, the machine layer is the default
      on Windows and pe_ir's own lowering is retired. Either way the
      programs CN16 finds wrong are fixed or on the miscompile log, and
      MI5, MI14, MI17 and RA1 close or say what is left.
- [~] CN31. The passes that remove the most overhead are on by default (M).
      Today: status.md: `soleown` and `vecsroa` are the two iropt passes
      that remove the most overhead and remain opt-in. LF14 and LF16 are
      done; the suite legs with them on (2,011 of 2,056) cover part of the
      suite.
      Per-pass state (compiler/iropt_me.fd IME_DEFAULT_ON): `vecsroa`'s
      suite leg passes but reads in other blocks are unfinished
      (llvm-roadmap LF14); `soleown`'s suite leg passes yet its measured
      gain on the work set was low, so the honest outcomes are either a
      better measurement or retiring it, not defaulting it for its own
      sake (LF15/LF16 notes). The graduation checklist of
      optimizer-facts.md applies to both.
      Done when: both are on by default; CN4's whole-suite run is
      unchanged with them on; benchmarks.md records before and after on the
      work set.

      Nov 29 measurement notes: a first full-suite leg with
      FID_IROPT_ON=all (build/cn32/leg-all.log, fid-ev12b, run+emit)
      finished 1689 ok / 94 FAIL — but the leg ran while a compiler build
      held the machine, and its compile failures with empty messages are
      memory-contention artifacts, not pass breakage (ret42 passes both
      modes by hand). Of the 94: 16 are library files without a main
      (harness noise) and at least test_bounded_stack_closure's
      "emit: succeeded, but must fail" reproduces with DEFAULT passes —
      pre-existing emit-path divergence, not an opt-in pass. A clean
      pair of legs (all-passes, then default-baseline, back to back on an
      idle machine) is running in build/cn32b/; the diff of the two FAIL
      sets is the graduation evidence.

      Dec 2 measurement (release/fid.exe, v0.8.8-unstable): with
      `FID_IROPT_ON=soleown,vecsroa FID_IROPT_STATS=1`, neither pass
      rewrites anything in any of the 22 programs of bench/ (default, game
      and work sets): "vecsroa 0 Vecs to stack slots, soleown 0 vec_own
      calls removed" on every one (fib, hashmap, loop, sieve, tmpstr,
      binarytrees, fannkuch, fasta, knucleotide, mandelbrot, nbody,
      pidigits, regexredux, revcomp, spectral, compiler, fileread, hash,
      json, regex, sort, strings). The pe_ir binaries with them on and off
      print the same and time the same within the noise (interleaved best
      of 3 on a machine running a compiler build: B/A 0.86 to 1.06, every
      spread over 10%). So turning them on by default would change no
      benchmark: their gain on the work set is zero because their
      preconditions never hold there (why, per program, is not yet
      traced). What is left is the decision the entry names: widen them to
      the shapes these programs have, or retire both; defaulting them as
      they are buys nothing measurable.
      Dec 2 evening: the same with fid-cg3 (the Dec 2 working tree):
      "vecsroa 0 Vecs to stack slots, soleown 0 vec_own calls removed" in
      all 22 programs. Not done: the decision above and CN4's suite run.
- [~] CN32. Profile-guided builds pay, measured (M).
      Today: `run --profile` and `emit --profile-use` exist. OP30 is done
      except "a suite run with a profile and the benchmark gain"; ME24 and
      ME25 are opt-in until a suite run.
      A precondition violation being settled: the audit of iropt_me.fd
      said unmarked raw-pointer parameters must stop counting as disjoint
      `&mut` places *before* `loadhoist`/`forward`/`matchfacts` turn on;
      the three entered IME_DEFAULT_ON without it. The narrowing is now in
      the tree (uncommitted, Nov 28; `fid check` passes, no built compiler
      or suite validation yet — optimizer-facts.md, "Not yet facts"). What
      remains here: the build, the suite with the passes on and off, and a
      measurement of what by-value struct parameters lose in kind 0.
      Dec 2 measurement (release/fid.exe, v0.8.8-unstable; the machine ran
      other compiler builds throughout, so only large effects count): each
      Benchmarks Game program was trained with `fid run --profile` on a
      small input (main's argument cut: trees(4, 10), fannkuch(7),
      fasta(25000), knucleotide(10000), mandelbrot(200), nbody(1000),
      pidigits(300), spectral(100); regexredux's training run passed the
      900 s limit of the interpreter and revcomp was not trained) and the
      full program emitted with and without `--profile-use`. Interleaved
      best of 3, time with the profile over time without: pe_ir
      binarytrees 1.12, fannkuch 0.99, fasta 0.94, knucleotide 1.04,
      mandelbrot 1.00, nbody 1.00, pidigits 0.75 (33.6 s -> 25.2 s,
      spreads 1%), spectral 0.94; `--nat` binarytrees 0.89, fannkuch 0.98,
      fasta 1.00, knucleotide 0.97, mandelbrot 1.03, nbody 0.92, pidigits
      1.01. Every output the same. So: one clear gain, pidigits on pe_ir
      by 25%, where the profile makes inline2 inline 49 sites instead of
      77 (FID_IROPT_STATS: 22 -> 5 once-called, charged 1125 -> 888) and
      spec clone 6 values instead of 3; the rest is within the noise of a
      busy machine. Not done: the suite with `FID_IROPT_ON=all`, a quiet
      machine, and why less inlining makes pidigits faster on pe_ir (a sign
      that inline2 without a profile inlines cold calls that cost pe_ir's
      allocator registers).
      Dec 2 evening, quiet machine (benchmarks.md, "Dec 2, 2026
      (evening)"; fid-cg3, the same profiles, best of 3): pe_ir pidigits
      9.781 -> 6.711 s (0.69, spreads 3-4%), the other eight 0.99 to
      1.03; `--nat` nbody 0.94, mandelbrot 0.97, the rest 0.99 to 1.03.
      So the game set gains on one program of nine (pidigits on pe_ir, by
      31%), and the rest does not move. Not done: the suite with
      `FID_IROPT_ON=all` and the per-pass verdicts.
      Done when: with a profile the game set improves by a stated amount,
      or this entry says that it does not, with numbers; the suite passes
      with every opt-in optimizer pass on (`FID_IROPT_ON=all`); the passes
      that pass it are on by default or listed as off with the reason.

### D. Compile speed and memory (CN33–CN42) (cons)

- [~] CN38. Smaller generated C and through-C binaries (M).
      The targets: generated C for hello under 300 KB, the through-C
      binary under 200 KB.
      Today: about 1.8 MB of C for hello (status.md); 317 KB through C
      against Rust's 123 KB (Nov 17). No goal names either. That C is what
      `ccompile`, `bootstrap.sh` and every CI job compile.
      Done when: the C of `bench/size/hello` is under 300 KB and its binary
      under 200 KB; the time `zig cc` takes on it is recorded before and
      after.
      Dec 2, measured only (docs/archive/perf/compile-speed-2026-12-02.md):
      `release/fid.exe dump-c bench/size/fides/hello.fd` is 2,012,818
      bytes: 1,538,021 of them 1,006 Fides functions (core's, almost all
      unreachable from main: Vec_map, Result_map, HashMap_grow ...), 406,791
      the C runtime text, 68,006 declarations; `ccompile` makes a 488,960
      byte binary (about 10 s of zig cc on a loaded machine). Two things
      are left, and the second alone is over the target: dropping the
      functions main cannot reach on the C path (another session's
      uncommitted OM38/OM39 prune in codegen_c.fd, FID_C_PRUNE, does
      this; not duplicated here), and emitting only the runtime sections a
      program uses (the 407 KB of runtime is written whole today).
      Alias OM40 (optimisation-roadmap.md, was [~]), merged here Dec 4 2026. Its entry, as it was:
        OM40. Emitted Fides-generated code is measurably smaller (M).
        Today: minimal hello generated C is 2.45 MB/76.8k lines before runtime
        splitting or linker GC.
        Progress Dec 1: phase-one hello generated C fell from 2,446,106 bytes/76,849 lines to 1,130,141 bytes/34,142 lines (-53.8% bytes, -55.6% lines), and logical trace frames fell from 447 to 147; final-compiler and medium-program evidence is pending.
        Done when: after OM31–OM39, minimal hello generated C is at least 50%
        smaller and emitted Fides-level functions are within 10% of the final
        live set; a realistic medium program shows at least 30% reduction.

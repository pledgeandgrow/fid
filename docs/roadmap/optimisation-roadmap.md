# Optimisation Roadmap — only the code a program needs, and a real C mid-end

> Finished goals (22) were moved on Dec 4 2026, unchanged and with their IDs,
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
      Dec 18 (a copy of build/wide12/fid-dev.exe, built 10:24): the first run
      of tests/tooling/om8-panic-modes-check.sh, all five modes: 26 ok, 32
      failed (pruned 5, whole 5, iropt 6, iropt-whole 6, size 10). In every
      mode the nested program fails: a panic in `inner`, called through
      middle and outer, is reported as "at nested.fd:16 in main" (the line of
      the first call; the panicking call is on 17), with the frames Vec_get
      and main only. At -O2 zig inlines the three functions, so the machine
      stack has no frame and no place for them (the lane the notes of CN73
      and OM75 name). The line program loses main's line in every mode and
      its own place under iropt and --size. Not new: release/fid.exe
      (0.8.8-unstable) fails the same cases in the pruned mode, and CN73's
      harness besides. Left: a frame and a place for a function the C
      compiler inlines, and the size mode (OM76).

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
      Dec 25 (release/fid.exe): `NO_CC=1 bash tests/tooling/
      om9-dynamic-reach-check.sh` passed every reachability assertion,
      including the new imported-library trait-object case. The Linux GCC
      lane passed all ordinary compiled cases: spawn-by-name, function
      reference, local and imported-library dynamic calls, C callbacks,
      global initialization, negative cases and late string lookup. The sole
      failure was the `FID_C_REGISTER_ALL=1` runtime-built-name build: this
      Dec 24 release emits `_mm_mul_epi64` in `p_simd_i64_mul`, which GCC
      rejects; current `codegen_c.fd` already has the scalar/SSE2 fix, but
      that current-tree change is not in this binary. Left: rerun the full
      escape-hatch lane with a current compiler, and the Windows C lane when
      a Windows C toolchain is available.
      Dec 29 (a compiler emitted from a clean worktree of b3933302,
      build/fc137/fid-head.exe; zig cc on Windows): the gate has 23 ok
      and 0 failed with FID_C_IROPT=0, the Windows C lane and the
      FID_C_REGISTER_ALL=1 escape hatch among them. With the default
      pipeline it has 21 ok and 2 failed. `export`: the mid-end's
      dead-function elimination drops a function that only `@export`
      keeps, and a `--lib` build loses its exports (BG520).
      `global-init`: the mid-end folds the call in the global's
      initializer, the output is right, the function no longer exists,
      and the gate wants it named. The Linux GCC lane was not run
      again. The gate is in no CI workflow. Left: BG520, a decision
      for `global-init`, then both lanes with the default pipeline.

- [>] OM10. Optimization performance is measured, not assumed (M). → moved to end-roadmap.md (partly done; continuing obligation), Dec 20 2026.

## B. Precise reachability (OM11–OM20)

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

- [~] OM13. Core functions are no longer blanket roots (M).
      Dec 18 (written, type-checked with `fid check compiler/main.fd`, not yet built into a suite run): `FID_REACH_CORE=sharp` roots a core function only when a compiler module names it in a string literal (reach.fd `rc_core_named_text`, 246 of core's 467 functions, generated by `scripts/reach-core-names.py --write`, `--check` fails when it is stale) or its name is in a family the compiler builds by concatenation (`rc_core_family`: `__`, `p_`, `Vec_`, `HashMap_`, `String_`, `Str_`, `str_`, `Rc_`, `Arc_`, `Box_`, `Option_`, `Result_`). The switch is in the cache key (inc.fd) and hidden-inputs.py. Off by default: every core function is still a root. Left: build; hello and the conformance suite with the switch on, on emit, `--nat` and ccompile (a missed implicit call shows as an undefined function at lowering or link time); measure hello's core admission; wire `reach-core-names.py --check` into CI; then make it the default.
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
      Dec 26 validation: `om41-runtime-inventory.py --check` now fails because `__p_malloc_known` has no feature assignment. The inventory reports 24 named features plus `(none)`; lowering, codegen and docs consumption remain.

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
      Dec 25: the C implementation-type seed is narrowed to `MakeDyn` types
      only for closed executables; all open entry modes retain the old
      conservative set. The current-source generated-C test passes positive
      dispatch, negative dead-impl/layout and library/export/register-all
      fallback checks (OM35). This advances receiver narrowing but does not
      finish closure-body reachability or the generic BG183 dynamic matrix.

- [~] OM18. Threads, tasks and async roots are feature-dependent (M).
      Today: scheduler, task-pool and spawn machinery appear even without
      concurrency.
      Done when: a nonconcurrent program contains none of that machinery
      beyond any unavoidable startup stub; each concurrency feature adds only
      its measured dependency closure.
      Dec 26 (current-source `codegen_c` units): plain, thread, green, channel
      and whole-runtime fixtures compiled and exited 0 with Zig; the plain C
      omitted task/executor/spawn/thread/channel/mutex/TLS/future symbols. In
      the same module, selected plain C was 190,927 bytes against 457,793 for
      the whole runtime, 266,866 bytes smaller. Left: each selected feature
      still carries the broad combined concurrency closure; integrated and
      corpus evidence remain open.
      Dec 26 two-compiler check: the known-good compiler's plain fixture passes and its generated C builds and exits 0 under WSL/GCC. The rebuilt compiler fails in `CCodeGen_insert_runtime_sigs`/`Vec_push_mem`. Per-feature dependency closures and integrated corpus evidence remain.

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
      Dec 18 (fid-patch/fid-29.exe): --iropt and FID_C_IROPT=1 do the
      same. hello's C is the same bytes by default, twice and with
      FID_C_IROPT=0 (617,115; 616,773 with --iropt). `ccompile --iropt
      --time` has an iropt row (70 ms) with one row per pass, and
      FID_IROPT_STATS=1 prints iropt's statistics (54 lines on hello).
      116 tests of tests/bootstrap (test_opt_, test_midend_, test_vec_,
      test_struct_, test_generic, test_match_ and test_closure) on
      ccompile: 116 pass by default, 114 with FID_C_IROPT=1; the two are
      test_midend_inline2_limits (BG510) and test_midend_memo (BG517,
      filed). Left: the suite run on ccompile with it on once the two are
      built, and OM22's audit.
      Dec 26 validation: with the known-good compiler, two default hello dump-c runs and `FID_C_IROPT=0` are byte-identical (611,124 bytes), while `--iropt` and `FID_C_IROPT=1` are byte-identical (610,707 bytes) and report per-pass timings/statistics under `FID_VERIFY=1`. The rebuilt compiler fails the default/off byte comparison (613,648 versus 614,065 bytes), so this remains partial; the suite and OM22 audit also remain.
      Dec 27 (release/fid.exe, fid 0.8.9+dev built Dec 24 from
      7eb193be+changes): hello dump-c default twice and FID_C_IROPT=0
      byte-identical (608,799 bytes, sha256 equal); --iropt differs
      (608,382) and FID_IROPT_STATS=1 prints one statistics row per
      pass; `ccompile --iropt --time` reports the iropt row. The
      done-when mechanism holds on this binary. The suite subset the
      Dec 18 note named — the 121 opt/midend/vec/struct/generic/match/
      closure tests — on the x86_64-windows C lane with FID_C_IROPT=1:
      119 pass, 2 fail. test_match_float_value fails without iropt too
      (pre-existing C-backend difference). test_midend_vec_data fails
      only with iropt on: the `vecdata` pass miscompiles it — filed
      BG518 with the kill-switch bisect. Left: BG518, the full suite
      on ccompile with iropt, and OM22's audit.
      Dec 27, latest build (build/selfhost-om166-v3/fid-dev.exe, fid
      0.8.9+dev built Dec 27 from 29fd839e+changes): the state moved on
      — iropt is on by default on the C path now (hello dump-c default,
      twice, and --iropt are byte-identical, 614,882 bytes; the
      FID_C_IROPT=0 build differs, 615,299), so the switch works in
      both directions as the done-when describes. The 46-test subset
      on the x86_64-windows C lane (iropt default-on): 12 passed, 0
      failed, 34 expected-rejection did-not-build. The two failures of
      the Dec 27 run do not reproduce: test_midend_vec_data prints the
      reference 256/-6 with iropt on and off (BG518's fix is
      7d7442f7), and test_match_float_value matches `fid run` (the
      C-backend fault is fixed by cf63ae4d). Left: the full suite on
      ccompile (iropt default) and OM22's audit.

- [~] OM23. Checked-arithmetic semantics survive optimization (M).
      Today: known narrow-overflow and NaN hazards exist in parts of the
      mid-end; C flags also forbid some useful type-based assumptions.
      Done when: targeted signed/unsigned/narrow/wrapping/division/NaN tests
      produce identical results before and after optimization, with no lost
      panic or changed IEEE behavior.
      Dec 24: the focused rule batch under OM217 adds only identities that
      cannot remove a checked panic: all-ones AND/OR, remainder by one and
      unsigned zero comparisons. Directed interpreter tests cover signed
      minima, u64's maximum and high-bit unsigned comparisons;
      rules_narrow_exhaustive.fd checks every i8/u8/i16/u16 value. Left: the
      full before/after C differential, wrapping/division corpus and NaN
      behavior; this batch is not evidence for those.

- [~] OM24. C-path inlining is safe and profitable (M).
      Today: the C compiler sees many small Fides helper calls but lacks
      Fides semantic facts; native iropt already inlines some of them.
      Dec 24: `om24_om29_c_midend_unit.fd` passes its structural assertions,
      including removal of the direct `om24_add` call and fewer indirect calls.
      GCC-built unoptimized and optimized C both exited 0 within 10 seconds
      with byte-equal expected stdout and empty stderr. Left: the size budget,
      once-called closure coverage and OM8 logical panic-frame gates.
      Done when: safe small-call and once-called closure inlining run before C
      generation, reduce emitted IR/calls, do not increase size beyond the
      budget, and preserve panic frames according to OM8.
      Dec 26 validation: the known-good compiler reaches the differential output but `om24_om29_c_midend_unit.fd` fails with `integrated C pipeline policy omitted a required safe pass`; the rebuilt compiler fails earlier in interpreter `Memory_put`. No OM24-OM29 completion is claimed from this run.

- [~] OM25. Constant and branch optimization work on the C path (M).
      Today: folding, SCCP, branch folding and branch facts are native-only
      in practice.
      Dec 24: the integrated unit passes and observes fewer branches after the
      C pipeline; its GCC-built normal C differential preserves all eleven
      output lines, stderr and status 0. Left: redundant-comparison coverage
      and corpus evidence for smaller/simpler generated C.
      Done when: constants, unreachable branches and redundant comparisons are
      removed before C generation; corpus programs show smaller/simpler C and
      identical behavior.

- [~] OM26. IR dead code, dead stores and dead functions run before C generation (M).
      Today: the C backend relies on clang and the linker rather than removing
      dead IR early.
      Dec 24: the integrated unit passes: functions fall from 14 to 3 and
      `om26_unused` is absent after the C pipeline. Whole-program IR count
      grows from 207 to 302 because inlining and loop transforms expand IR,
      so this is not evidence for the required instruction-count reduction.
      Left: that reduction, emitted-function measurements and OM9's
      dynamic/callback tests.
      Done when: DCE/DSE/deadf run with correct roots after other passes;
      emitted function count and IR instruction count drop; dynamic/callback
      tests of OM9 pass.

- [~] OM27. Closure and dynamic-call devirtualization benefit the C path (M).
      Today: closuredevirt, hofspec, dynspec and fielddevirt are effectively
      native-mid-end capabilities.
      Dec 24: the integrated C unit passes with fewer indirect calls and the
      same observed program output/status on GCC-built C. Left: direct-call
      assertions in emitted C, unresolved-case coverage and binary-size data.
      Done when: proven closure/trait calls become direct calls in C output;
      indirect-call count and binary size drop; unresolved cases remain
      correct.

- [~] OM28. Effect-driven optimization is available to the C path (L).
      Today: pure/quiet/nowrite facts drive motion and merging mainly for
      native compilation.
      Dec 24: the integrated unit passes its dead-pure-call and repeated-load
      assertions. GCC-built optimized C preserves the `a`, `b` I/O order and
      complete normal output; the checked-division fixture prints `before`,
      then exits 1 with byte-identical unoptimized/optimized stdout and
      stderr. Left: broader CSE/call-motion coverage and miscompile-corpus
      integration.
      Done when: effect-safe CSE, call motion and load forwarding apply before
      C generation, with panic ordering and I/O observability preserved;
      failures are added to the miscompile log rather than hidden.

- [~] OM29. Loop optimizations are validated for C output (M).
      Today: LICM, loop versioning, unrolling and induction-variable work can
      duplicate checked operations or change compile-time/size tradeoffs.
      Dec 24: the integrated C unit passes, and its checked-arithmetic loop
      returns the expected final output line `50` in both GCC-built versions.
      Both finished within the 10-second execution bound, so no optimized-loop
      hang was observed in this fixture. Left: loop benchmarks and complete
      per-pass positive/negative/off-switch semantic coverage.
      Done when: loop benchmarks show a measured win or no regression,
      checked arithmetic remains exact, and each pass has an off switch and
      positive/negative semantic test.

- [~] OM30. The C mid-end becomes default (L).
      Today: the C backend is structurally a naive IR-to-C printer.
      Done when: the validated pipeline runs by default for `dump-c`,
      `ccompile` and incremental C builds; `FID_C_IROPT=0` or a documented
      flag restores the old pipeline for comparison; OM7–OM10 gates are green
      on Windows and Linux.
      Dec 26: `opt_c_midend_enabled` now defaults on, with `--no-iropt`, then
      explicit `--iropt`, then nonempty `FID_C_IROPT` precedence;
      `om22_c_policy_unit.fd` passes the policy matrix. This is source-level
      evidence only. Left: an integrated current compiler and green OM7–OM10
      Windows/Linux gates; no rebuilt default binary or fixpoint is claimed.

## D. Emit only reachable Fides IR (OM31–OM40)

- [~] OM37. Reachability has one implementation and one meaning (M).
      Today: AST reachability, `cg_compute_live`, link-library reachability,
      pe88 pruning and iropt deadf use overlapping but distinct logic.
      Progress Dec 1: C emission now uses one cg_compute_live graph for bodies, prototypes, strings, globals, structs, externs and registration, but AST reachability, link-library scanning, pe88 and iropt deadf remain separate implementations.
      Done when: a shared reachability module or clearly layered interfaces
      define roots, edge kinds and fallback behavior once; tests compare the
      sets expected at each pipeline stage.

- [>] OM40. Emitted Fides-generated code is measurably smaller (M). → merged into CN38 (cons-roadmap.md), Dec 4 2026; its text is kept there.

## E. Split the C runtime by feature (OM41–OM50)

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
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): hello's C has no ML, JSON, ECS or DB runtime (0 hits for
      p_tensor_, p_autograd_, __p_tp_, p_json_, p_db_, p_ecs_); test_ml_full
      has them (p_tensor_ x77, __p_tp_ x116, p_autograd_ x12) and no socket
      or DB code. test_ml_full.fd passes on run and ccompile; test_grad_rules
      and test_tensor_create on ccompile; tests/tp/check.sh: 5 of 5. Left:
      the selection through the OM14 graph, and the Linux half.
      Dec 18 (the same copy, `--target x86_64-linux`): the Linux half. One C
      text for every hosted target: hello's C has 0 of p_tensor_, p_autograd_,
      __p_tp_, p_json_, p_db_ and p_ecs_; test_ml_full's has p_tensor_ (36
      names), p_autograd_ (3) and __p_tp_ (30). test_ml_full.fd passes on
      x86_64-linux (zig cc, run in WSL). Left: the selection through the OM14
      graph.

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
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): the Windows half. hello's C has no p_socket_, p_unix_, p_http_,
      __p_zc_send_file, p_net_send_file or p_co_connect/send/recv; a socket
      program's C keeps its closure (om2_sockets: 23,559 bytes over hello,
      p_socket_ x27). om2_sockets.fd, test_socket_write_closed_peer.fd and
      test_http.fd pass on their backends. Still always written: the four
      p_net_* functions and, ungated in emit_runtime_impl_rest, p_co_accept,
      __p_co_nonblock(_once) and the __p_ft_*/p_io_spawn helpers. Left: that
      residue and the Linux half.
      Dec 18 (the same copy, `--target x86_64-linux`): the Linux half. The C
      path writes one C text for every hosted target (the platforms are `#if`
      blocks in it: 120 `_WIN32`, 26 `__linux__`), so hello's C is on Linux
      what the note above says of Windows. om2_sockets.fd,
      test_socket_write_closed_peer.fd and test_http.fd pass on x86_64-linux
      (zig cc, run in WSL; 3 of 3 files). om2_sockets' C is 23,559 bytes over
      hello's (p_socket_ 10 names, p_unix_ 3, __p_zc_send_file,
      p_co_connect/send/recv). Left: the residue.
      Dec 18 (build/goal-triage-1218/fid-head/fid.exe):
      the nine names that were left are gated with
      the sockets (p_net_*, p_fs_read_async and the
      p_io_* helpers switch g_c_net on as the socket
      names do). hello's C (605,015 bytes) defines
      none of p_net_connect, _read, _write, _close,
      p_co_accept, __p_co_nonblock, p_io_spawn,
      p_io_worker and p_fs_read_async; a socket
      program keeps all 28 functions of the gate;
      om2_sockets.fd, test_http.fd and
      test_socket_write_closed_peer.fd pass on
      ccompile, emit and nat; a program that only
      calls p_net_connect builds and runs.
      om50-detection-check.py: g_c_net clean for
      its probe and for hello. Left: the scheduler's
      event loop is in every program (56 functions
      in hello: __p_ev_*, __p_co_*, p_co_*,
      p_executor_*, p_task_*, p_thread_*), and a
      socket program's closure on Linux.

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
      Dec 18 (the same build; tests/bootstrap/test_channel.fd,
      test_chan_move_last_use.fd and test_chan_one_worker.fd): the
      three pass on run, ccompile, emit and --nat; the C of the
      channel program defines p_chan_create, p_chan_send, p_chan_recv,
      p_chan_try_recv, p_chan_try_recv_into, p_chan_close and
      p_chan_is_closed; hello's C keeps only the prototype of
      p_chan_try_recv. The channel half holds. Still in hello: 12
      p_thread_* names, 5 p_task_* and 6 p_executor_* (thread boot,
      the task pool, context switching): left.
      Dec 26 static validation: `om50-feature-gate-check.py` fails with 31 uses of `g_c_conc` functions outside that gate, including thread registration, task lookup, future polling and coroutine waits. The other feature gates report no outside uses. Stress/lookup tests and the minimal-startup requirement remain.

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
      Dec 26 measurement: `om41-runtime-inventory.py --core` reports 89,115 always-written C bytes: 51,902 in the minimal core and 37,213 in other services. The remaining services still include concurrency and allocation observability, so the minimal-hello requirement is not met.

## F. Portable linker dead stripping (OM51–OM60)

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
      Dec 18 (the same build): tests/tooling/
      om52-section-gc-check.sh: 11 ok, 0 FAIL (hello 166,912 bytes
      with section GC against 250,880 with FID_C_GC=0; linux_hello
      3,565,264 against 3,690,784, run under WSL). The gcc run: the
      same panicking program through gcc 13.3 and GNU ld 2.42 in WSL
      (-ffunction-sections -fdata-sections -Wl,--gc-sections) prints
      what the zig build prints, the trace line included (117,272
      bytes). Left: the Linux OM7/OM8 gates, which need a Linux fid.
      Dec 26 validation: a focused WSL GCC/GNU ld comparison passes with both compilers. Hello shrinks from 200,856 to 117,352 bytes with each compiler; `test_c_callback` shrinks from 205,184 to 117,536 bytes with the known-good compiler and from 205,160 to 117,512 with the rebuilt compiler. GC and non-GC executables have identical stdout, stderr and successful status. The required Linux OM7/OM8 gates remain unrun.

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
      Dec 25 local blocker: no MSVC `cl` is installed on this machine, so the
      cl hello/panic/size lane cannot be executed here.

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
      Dec 25 local blocker: this Windows/WSL machine has no macOS execution
      environment, so the required runnable cross-build lane remains external.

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
      Dec 25 local blocker: neither Zig nor a WASI runtime is installed, so
      the wasm corpus and before/after execution/size lane cannot run here.

- [~] OM57. Unwinding, exceptions and panic metadata survive GC (M).
      Today: PE `.pdata`/`.xdata`, ELF unwind frames, logical trace tables and
      crash handlers may carry implicit references that naive GC can break.
      Done when: panic, crash, foreign-thread and unwind tests pass with GC;
      required metadata sections are retained or explicitly grouped; failures
      are diagnosed before release.
      Dec 25 (release/fid.exe, Linux x86_64 through GCC 13.3.0):
      `tests/tooling/om57-gc-metadata-check.sh` passed with zero failures.
      Nested-panic and spawned-thread panic exit status, stdout and stderr
      were identical with and without GC, including deep `deep`/`work` frames;
      the stack-overflow crash handler retained its report and `deep` frame;
      ELF inspection retained `.eh_frame`, `__p_fns` and `__p_lt`. Left: the
      Windows PE `.pdata`/`.xdata` and execution half, blocked locally by the
      absence of a Windows C toolchain.
      Dec 29 (release/fid-dev.exe built from the tree at 14:07, zig
      cc): the Windows half holds. tests/tooling/
      om57-gc-metadata-check.sh passes 3 of 3: the nested panic, the
      foreign thread's panic and the stack overflow give the same
      status, output and trace with GC and without. The gate's panic
      program built with FID_C_GC=1 and with FID_C_GC=0 has the same
      sections: .pdata 6,336 bytes (528 RUNTIME_FUNCTION entries) and
      .xdata 6,500 bytes, in both. The Linux leg run from Windows
      (TARGET=x86_64-linux, zig cc, WSL) has 3 ok and 1 failed: the
      stack-overflow report of the static musl build has no frame,
      with or without GC (BG522). The C of that build, linked by gcc
      13.3.0 in WSL, prints "deep at overflow.fd:2 (60 times)" with
      and without section GC, and keeps .eh_frame, __p_fns and
      __p_lt, so the Dec 25 GCC result still holds for today's C. The
      gate is in no CI workflow. Left: BG522 for the zig lane, and
      the gate in a workflow.

- [~] OM60. Linker GC delivers a sustained size reduction (M).
      Today: the manual minimal-hello experiment is a 65% reduction versus
      manual normal output.
      Done when: compiler-driven default optimized minimal hello is no larger
      than 260 KB on Windows/Linux after GC alone, with correctness gates green;
      further reductions are attributed separately to pruning/runtime work.
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): the default `fid ccompile` hello is 166,912 bytes on Windows x64
      (before the pruning and GC work: 396,800), under the 260 KB; `--size`
      gives 112,640 (tests/tooling/om116-hello-size.sh). Left: Linux x86_64
      and the correctness gates on that build.
      Dec 18 (the same copy and script): the default `fid ccompile` hello for
      Linux x86_64 is 3,568,160 bytes, over the 260 KB. About 3.3 MB of it is
      DWARF that zig cc's libc and unwinder objects bring into the ELF (the
      compiler passes no -g). Stripped, that build is 169,496 bytes; `--size`
      is 131,592 before stripping. Left: a decision on the default Linux link
      (drop that debug information unless -g is given, or measure the goal
      stripped), and the correctness gates on that build.
      Dec 25 (release/fid.exe, Linux x86_64 through GCC 13.3.0): the default
      compiler-driven optimized hello in `scripts/size/lang-baseline.sh` is
      117,312 bytes before stripping and 100,744 after stripping, and ran
      successfully both ways. This is under 260 KB without relying on the
      strip. Left: Windows C evidence and the OM7/OM8 correctness gates; this
      measurement alone does not close the goal.

## G. Generate better C (OM61–OM70)

- [~] OM63. C types carry more precise information (L).
      Today: much generated code uses `void*`, `int64_t` and casts even for
      booleans, narrow integers and known object types.
      Done when: generated C uses closer types where ABI and semantics permit;
      casts drop measurably; strict-aliasing safety is either preserved or the
      required flags remain explicitly justified.
      Dec 26: `cg_ptr_cast_same` removes only pointer-like BitCasts with the
      same C type; `FID_C_OFF=ptrsame` restores them. The combined current-source
      gate passed positive/negative shapes and O0/O2 behavior with strict
      aliasing both on and off. Left: broader precise types, corpus-wide cast
      reduction and integrated C evidence.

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

- [~] OM66. Wrapper chains and runtime indirection are reduced (L).
      Today: printing and collection operations can pass through generated
      stdlib wrappers, runtime compatibility wrappers and helper layers.
      Done when: hot primitive operations lower directly to the runtime entry
      that implements them when semantics permit; each removed wrapper is
      justified and benchmarked.
      Dec 26: exactly the two-argument, i64-result `Vec_len` call reads header
      word one directly; wrong arity and other Vec operations retain calls,
      with `FID_C_OFF=veclendir` as control. The combined gate passed all C
      behavior checks. Three-run median deltas were +7.78% (O0 strict),
      -18.48% (O0 non-strict), -13.90% (O2 strict) and +4.73% (O2 non-strict):
      focused mixed timings, not a general performance claim. Left: explain
      the O0 strict regression and benchmark other removed wrappers/corpus.

- [~] OM67. Copy/drop/ownership code is optimized before C generation (L).
      Today: copy-on-write, owner moves, drops and temporary lifetime work are
      conservative and obscure to a C compiler.
      Done when: ownership facts remove unnecessary copies/drops and enable
      in-place growth where already proven; leak, use-after-free and aliasing
      gates pass.
      Dec 26: sole-owner provenance crosses transparent word/pointer BitCasts
      and one stored alias; escaped, shared, narrow-cast and other unsafe cases
      retain `vec_own`. On/off live-instruction counts pass. Generated C from
      both arms returns 3 with identical output and `every block was freed`
      under `P_LEAKS`, using an explicitly scoped code-0/word Vec share/drop
      shim. Left: whole-core ownership evidence, full leak/UAF/aliasing gates
      and the in-place-growth clause; no copy-on-write or auto-drop pass was
      revived.

- [~] OM68. Functions and data get useful C annotations (M).
      Today: generated/runtime functions lack consistently correct `static`,
      `const`, pure/const-style or restrict-style information.
      Done when: internal linkage, const data and aliasing annotations are
      correct enough to help the C compiler; no annotation is emitted where
      ownership/aliasing cannot prove it.
      Dec 26: ordinary whole-program `__p_fns` and `__p_fn_count` are
      `static const`; incremental units and shared libraries retain external
      linkage, with `FID_C_OFF=internalconst` as control. The combined C gate
      passed ordinary/off/unit/library contracts. Left: pure/restrict-style
      annotations and evidence that the annotations help on an integrated
      corpus.

- [~] OM69. Match/switch lowering is efficient (S).
      Today: dense matches may become switches, but the surrounding compare
      chains and type/tag handling can still be verbose.
      Done when: dense integer/enum matches become direct C switches after
      mid-end canonicalization; sparse matches use decision trees; behavior
      and size are measured.
      Alias FC99 (compiler-roadmap.md, was [ ]), merged here Dec 4 2026. Its entry, as it was:
        FC99. Jump tables and switch plans on pe_ir (M, perf).
        pe_ir gets `IrFunction_without_switches`; its Switch arm (pe_ir.fd:5067-5090) is a linear mov/cmp/jcc chain, while nat_ir has `ir_switch_plan` trees, bit tests and tables.
        Done when: dense matches show indirect jumps on default `emit`, outputs unchanged, a dense-match microbenchmark faster. Related: MI27, ME28.
      Dec 25 (release/fid.exe, Linux GCC O2):
      tests/tooling/om69-switch-c-check.py passed its C lane. Dense and narrow
      matches emitted direct C switches with `FID_SWITCH` on and compare chains
      with it off; stdout, stderr and status were identical. For
      test_irswitch_match.fd, C/`.text` were 660,578/62,946 bytes as a chain and
      660,199/62,866 as a switch; for test_irswitch_narrow.fd,
      659,082/63,906 against 658,540/63,762. Left: the merged FC99 requirement
      for indirect jumps and a faster dense-match microbenchmark on default
      pe_ir `emit`; this C evidence does not close that alias.
      Dec 26 validation: the known-good compiler passes the complete focused C gate. For `test_irswitch_match`, C/`.text` shrink from 662,964/64,162 to 662,585/64,098 bytes; for `test_irswitch_narrow`, from 661,470/64,658 to 661,139/64,498. The rebuilt compiler preserves behavior/status and reduces sizes, but the gate cannot find `p_small_user` in its generated C and therefore fails its structural assertion. The merged FC99 native requirements remain.

- [~] OM70. C-codegen quality is benchmarked independently of pruning (M).
      Today: size reductions can hide whether live code itself improved.
      Done when: a fixed live corpus compares instruction count, generated-C
      lines, binary `.text`, runtime performance and compile time before/after
      codegen-quality changes; no regression over 5% is unexplained.
      Dec 26: `om70-c-quality-check.py` now defines that fixed-pruning A/B and
      reports IR instructions, C lines/bytes, PE `.text`, C compile time and
      benchmark runtime, flagging deltas over 5%. It is syntax-checked but has
      not been run, so there is no measurement or regression-clearance claim.
      Left: run it and extend the single fixture to the required fixed corpus.

## H. Cheap panic, trace and debug metadata (OM71–OM80)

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
      Dec 18 (the same copy; om8-panic-modes-check.sh in its size mode): 10
      checks fail. As designed, a panic under `--size` has no caller frame.
      Not as the Dec 4 note says, the nested and line programs lose the
      panicking function's own place too: "Panic: Division by zero at line
      12" without " at line.fd:12 in compute" (the four CN73 programs and
      thread.fd keep theirs). The same 10 fail on release/fid.exe
      (0.8.8-unstable). Of the bytes apart from -Os and the linker only the
      profiler part is measured (OM48); the line table's own is not.
      docs/reference/optimization.md no longer says a trace is the same in
      every mode. Left: the place row under --size, the line table's bytes,
      and the trade written down.
      Dec 18 (fid-patch/fid-29.exe, zig cc 0.16.0,
      Windows): tests/tooling/om8-panic-modes-check.sh
      fails in every mode, not only in size: 22
      checks in pruned, whole, iropt and
      iropt-whole, 10 in size; the same with
      release/stage0/fid.exe of Dec 5 and
      build/wide12/fid-dev.exe. The default modes
      lose the place and the frames of a chain of
      one-line functions (BG516). Of the size
      mode's ten, its own are line.fd's place
      (compute, line 12) and main's line; the rest
      are BG516's. Left as before: the place row
      under --size, the line table's bytes, the
      trade written down.
      Dec 25: the byte and documentation halves now have evidence. With linker
      GC on and GCC O2 in both builds, removing only the call-site rows saved
      11,387 bytes of C, 8,008 bytes of ELF and 7,056 bytes of Berkeley-size
      text; the table's own `__p_lt` section was 8,424 bytes. The metadata
      trade and the remaining small-function place failure are explicit in
      docs/reference/optimization.md. Left: the place row under `--size` and
      the basic panic correctness failures; this remains `[~]`.

- [~] OM79. Panic/unwind dependencies are minimized (M).
      Today: logical traces coexist with platform unwinding, crash handlers,
      embedded longjmp paths and core-filtering logic.
      Done when: each mechanism's role is documented, unused mechanisms are
      feature-selected, embedded/longjmp resets remain correct, and no target
      links unwinding support it cannot use.
      Dec 26: `om79-panic-dependency-check.py` records the generated-C logical
      trace/function-table, platform unwind, crash-handler and embedded-longjmp
      dependencies; its Windows panic smoke test passed and observed the panic
      message. This is dependency evidence, not minimization. Left: feature
      selection, nested embedded/longjmp reset tests, linked-symbol audits and
      the cross-target panic matrix.

## I. User controls and toolchain integration (OM81–OM90)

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
      Dec 25 (release/fid.exe): `scripts/repro-check.sh repro` passed all 12
      checks for `emit` and `dump-c` on hello, test_generics, test_hashmap,
      test_closure, test_struct_eq and test_vec_loop. Cold builds from another
      directory with another TEMP and environment order, and warm-cache builds,
      were byte-identical; the old warm-cache emit difference did not reproduce
      on this corpus. The cache-input audit still blocks completion:
      `python3 scripts/hidden-inputs.py --check` reported 344 missing, 9 flag
      findings and 56 unreviewed, and tests/tooling/fc21-env-registry-check.sh
      failed on unregistered `FIDES_PYTHON`. Compiler-driven Windows `ccompile`
      and cross-host runs were not available; this remains `[~]`.

- [~] OM87. Profile-guided optimization has a coherent C story (L).
      Today: native PGO and mid-end profile use exist in pieces, while C
      compiler PGO is a separate toolchain workflow.
      Done when: the compiler can use Fides profile data before C generation
      and document how it composes with clang/gcc PGO; a benchmark shows a
      real win or the feature remains explicitly experimental.
      Dec 25 (release/fid.exe): docs/reference/optimization.md now distinguishes
      Fides text profiles (`--profile-use`) from GCC/Clang profiles
      (`--fdo-profile`), explains their composition and labels C-side Fides
      profile use experimental. tests/tooling/om87-profile-c-check.py passed:
      a recorded version-2 profile changed generated-C `__builtin_expect`
      occurrences from 2 to 30, and the plain/profile GCC builds had identical
      stdout, stderr and status. Left: a C benchmark and profile-content/cache
      separation evidence before making this more than experimental.

- [~] OM88. Cross-target optimization is matrix-tested (M).
      Today: Windows host evidence is strong, Linux evidence is partial, and
      other targets add different runtime macros and linker behavior.
      Done when: Windows x64 and Linux x86_64 are continuously green; Linux
      AArch64/RISC-V, macOS and WASI have documented supported/best-effort
      optimization behavior with tests where infrastructure exists.
      Dec 26: `om88-c-target-matrix.py` distinguishes compiled, executed and
      skipped for Windows, three Linux architectures, macOS and WASI. In the
      last executed run, Windows compiled/ran and macOS compiled; Linux failed
      at unresolved unwind symbols and WASI at undeclared clock/random APIs.
      Subsequent harness flag corrections are syntax-checked but not rerun.
      Left: a passing local matrix, available runners, and continuous tier-one
      CI; local samples do not establish continuous support.

## J. Verification, architecture and end state (OM91–OM100)

- [>] OM91. Optimization correctness tests are first-class (M). → moved to end-roadmap.md (partly done; continuing obligation), Dec 20 2026.

- [>] OM92. Differential fuzzing covers optimized C output (L). → moved to end-roadmap.md (open; continuing obligation), Dec 20 2026.

- [>] OM93. Every optimization has a proof or validator story (L). → moved to end-roadmap.md (open; continuing obligation), Dec 20 2026.

- [>] OM95. Optimization does not explode compile time or memory (M). → moved to end-roadmap.md (open; continuing obligation), Dec 20 2026.

- [~] OM96. Self-hosting uses the optimized pipeline safely (L).
      Today: the compiler itself is the largest and most important C-path
      program, but also the easiest place for memory/time regressions.
      Done when: compiler `dump-c`/bootstrap builds use the validated pipeline
      where beneficial, stage-0 compatibility remains intact, fixpoint evidence
      is recorded, and bootstrap time/memory do not regress without approval.
      Dec 26: the default C policy and its opt-out are source-level and the
      policy unit passes. No compiler rebuild, stage-0 compatibility run,
      bootstrap time/memory measurement or fixpoint was produced; all of those
      clauses remain open.

- [~] OM97. Stdlib modularization supports pruning (L).
      Today: core/stdlib coupling and merged runtime structure force broad
      dependencies even when language-level reachability is precise.
      Done when: stdlib modules are factored so leaf facilities do not import
      unrelated subsystems; public behavior is unchanged; module dependency
      graphs and binary sizes show the improvement.
      Dec 26: `om97-stdlib-dependency-slice.py` defines an import-closure and
      generated-C/PE-size baseline slice. It is syntax-checked but not run; no
      stdlib refactor, measured improvement or public-behavior evidence is
      claimed. Left: execute the baseline, refactor leaf dependencies and show
      before/after graph, size and behavior improvements.

- [~] OM98. Minimal hello reaches the size target (L).
      Today: linker GC alone gives about 201 KB in the manual experiment; the
      current compiler-produced binary is about 678 KB.
      Done when: default optimized minimal hello is under 150 KB stripped on
      Windows x64 and Linux x86_64, or a dated measurement proves a lower
      honest floor; the result includes correct panic behavior and no dynamic
      escape hatch.
      Dec 26 (release/fid-dev.exe, Zig 0.16.0, --no-cache): bench/size/fides/hello.fd
      printed the same output in every build. `--size` (including the driver's
      linker `-s`) is 113,152 bytes on Windows x64 and 132,216 bytes on static
      Linux x86_64, both below 150 KB. The ordinary default build is 168,448
      bytes on Windows and 169,880 bytes on Linux after stripping a copy with
      WSL strip, so the default-build condition remains unmet. A default-C
      division-by-zero program exited 1 on both targets with byte-identical
      stdout/stderr and the exact om98_divide/main source frames. Left: shrink
      the ordinary default stripped binaries below 150 KB (or establish the
      honest floor); the successful explicit --size mode is not a default.

- [~] OM99. Optimized C performance is not sacrificed for size (L).
      Today: size work could easily hide runtime regressions, while mid-end
      work should improve both.
      Done when: the OM10 benchmark suite is within 5% of the pre-roadmap
      optimized C baseline overall and no kernel regresses over 10% without a
      documented size tradeoff; at least allocation/string/vector kernels show
      improvement or a clear explanation.
      Dec 26: the OM10 modes now hold semantics constant (`whole` disables
      pruning and the mid-end, `pruned` disables only the mid-end, and the
      other modes retain the default mid-end). The focused Vec_len results are
      mixed and do not establish an overall win. Left: run the full baseline
      corpus and explain every threshold violation, including allocation,
      string and vector kernels.

- [~] OM100. The optimized C path becomes the trustworthy default (L).
      Today: C output is large because conservative reachability, wholesale
      emission, a monolithic runtime, no Fides mid-end and missing linker GC
      compound each other.
      Done when: default `fid ccompile` emits only justified runtime/stdlib
      code, runs the validated Fides mid-end, uses portable linker stripping,
      preserves semantic/panic/FFI behavior, meets OM98/OM99, passes tier-one
      CI, and this file's measurement tables are regenerated from release
      artifacts.
      Dec 26: source-level feature selection, default-mid-end policy and focused
      C differentials exist, but there is no integrated current default binary.
      Left: OM98's default-size target, OM99's corpus performance, complete
      semantic/panic/FFI evidence, tier-one CI, release-artifact tables and a
      rebuilt fixpoint-checked compiler. This remains partial.

## K. Pruning validation and hardening (OM101–OM120)

Created Dec 1 2026 after the first OM31–OM40 implementation pass. That pass
typechecked and cut minimal-hello generated C by 53.8%, but every end-to-end
proof was still missing, one root class (runtime-called `Vec_remove`/
`Vec_reverse`/`Vec_truncate`) was caught only by a failed C compile, and the
final validating compiler could not even build under machine memory pressure.
These goals are the difference between "pruning exists" and "pruning is
trustworthy". They close before OM31–OM40 may flip to `[x]`.

- [~] OM108. Global initializer observability uses effects, not shape (M).
      Today: every non-literal initializer is retained as "potentially observable",
      including pure ones like a Vec constant built at startup.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): the C path never ran these initializers itself: a non-literal one is an assignment at the top of `main`'s IR (lower.fd, 2g.119), so `main` kept every function it calls whatever the C pruning decided. The decision is made in the lowering instead, for every backend: a global that is not `pub` or thread-local, whose type is a word (integer, bool, pointer, str, Vec, HashMap, Box) and that nothing in the program names (compiler/reach.fd `reach_program_mentions`: identifiers, `m::g`, calls, strings, assignment targets, inline assembly words) keeps its zero when its initializer only allocates and cannot panic (`lw_ginit_unobservable`: literals, names, struct/tuple/array/enum literals of such parts, `Vec::new()`, `HashMap::new()`, string concatenation, an f-string of literals). Calls of program functions stay observable: a panic is no effect in Fides (a bounds check or an overflow panics with no `Diverge`), so effects cannot yet prove an initializer panic-free; that is the open half of the done-when. FID_INIT_PRUNE=0 (and FID_LOWER_ALL=1) run every initializer; both are in the IR cache key. om-c-prune-modes-check.sh: unnamed allocating initializers are gone from the C, an I/O initializer still prints before main, a panicking one still panics.
      Done when: effect information decides observability; pure unused initializers
      are pruned with their edges; effectful ones keep exact ordering; tests cover
      pure, allocating, I/O and panicking initializers.

- [~] OM113. Incremental and cached C builds prune identically (M).
      Today: `--inc` split units and the IR cache interact with emission order;
      the cache key now includes reach environment but is untested.
      Done when: cache hit and miss produce byte-identical C, `FID_C_PRUNE=0` and
      `1` never share a cache entry, `--inc` unit marks match emitted symbols, and
      an incremental rebuild test passes.
      Dec 18 (the same copy): tests/tooling/om113-cache-prune-check.sh with
      tests/tooling/om113/: 13 ok, 3 failed, on this tree. What holds: dump-c
      with the import cache off, warm and warm again is byte-identical C
      (634,803 bytes); FID_C_PRUNE=0 and 1 build apart in one folder and in
      the reverse order in another (397,824 against 170,496 bytes), so no
      entry is shared; under --inc each value regenerates every unit and
      reuses its own key's (FIDES_INC_DEBUG: 3 generated, 0 reused, then 0
      generated, 3 reused); every unit mark has its C file; a dead program
      function is in neither; tests/tooling/inc-ir-units-check.sh passes.
      What fails: under --inc the size is the same with pruning on and off
      (422,400 bytes both ways; hello 421,376), and the units together define
      1,021 functions where the pruned whole-program C defines 489 (the 538
      more are core's API; six ownership helpers are typed-named in the
      units). The C of a unit is written without the pruning. Left: that.

- [~] OM118. Pruning is tier-one cross-platform (M).
      Today: `om118-corpus-check.py` and `om118/corpus.json` define eight
      programs (hello, strings, maps, a global-initializer root, generic
      instances, dynamic dispatch, extern/callback roots and runtime-called Vec
      helpers). Exact sorted generated-C definition sets and exact status,
      stdout and stderr are checked in once and consumed by both the existing
      Windows x64 and Linux x86_64 tier-one jobs. Missing and extra functions
      fail; binary size is not used. The fake-compiler self-test exercises
      those failures and Windows/Linux sidecar naming without claiming target
      execution.
      Dec 26: the current-source OM35 dynamic-dispatch and OM36 extern pruning
      units pass; their generated Linux C builds with GCC and produces exact
      interpreter/expected output (`7` and `5\n432103`). These supplement the
      Windows results recorded in OM35/OM36. For the new corpus, dual-target
      `dump-c` probes with the available `release/fid.exe` (built Dec 24) gave
      equal Windows/Linux live sets for all eight programs: respectively 639,
      641, 683, 640, 641, 644, 645 and 645 functions. The real Linux x86_64/GCC
      driver run with `release/fid-dev` (built Dec 22) passed seven cases;
      the earlier OM36-based extern-callbacks case did not compile because
      that older compiler emitted the dead `om36_dead_only.h` include. `python3
      tests/tooling/om118-corpus-check.py --self-test`, `python3
      scripts/ci-job-count-check.py` (exactly 24 jobs) and `bash
      scripts/ci-wiring-check.sh` pass. A later full Windows Clang run used
      `release/fid-dev.exe` (`exe:4016d4f5321dd162`, built Dec 25). The driver
      now resolves both `hello.c` and `hello.exe.c`; the portable OM118 stdlib
      qsort/bsearch fixture replaces OM36's non-portable `m.lib` edge.
      Extern-callbacks passes with 648 functions, exit 0, stdout `432103` and
      empty stderr. Review of the other seven live-set deltas found that the
      three `p_fc70_vec_*` adapters occur in generated C's conditional
      `FIDES_COLLECTIONS_EXTERNAL` branches; the contract deliberately counts
      generated definitions whether or not the preprocessor selects their
      branch, so all eight shared sets now name them. Removing `Dead_area`
      agrees with OM35's closed-world dynamic-pruning regression. On Dec 26
      the self-test and real Windows Clang driver passed all eight cases with
      exact behavior: 642, 644, 686, 643, 644, 646, 648 and 648 functions.
      The Linux driver with `release/fid-dev` (built Dec 22) fails because
      that older binary lacks the FC70 and OM35 changes, so it is not
      current-source validation. Neither hosted CI lane has run. Left: build
      a current-source Linux compiler and obtain green current-compiler
      Windows and Linux runs; this remains partial.
      Done when: the same corpus produces identical live sets and semantically
      correct binaries on Windows x64 and Linux x86_64, wired into the tier-one CI
      lanes.
      Dec 29 (a compiler emitted from a clean worktree of b3933302,
      build/fc137/fid-head.exe; zig cc): the Windows driver fails 8 of
      8 on live sets alone, with the behavior exact in all 8. Every
      case has 6 extra always-written runtime functions
      (__p_fn_start_at, __p_malloc_known, p_print_bool_line,
      p_print_float_line, p_print_int_line, p_print_str_line) and 1
      to 25 missing ones, because the mid-end (the default since Dec
      26) prunes more: `measure` in dynamic-dispatch, `slot` in
      extern-callbacks, `identity__i64` and `max_value__i64` in
      generic-instances, and 25 `Rc_*`, `Arc_*`, `Clos_*` and `hm_*`
      helpers in global-initializer and runtime-vec-helpers. The
      corpus is the record of Dec 26, made before the mid-end ran
      here. Left: judge the new sets (those four user functions
      first), re-record the corpus, then the Linux x86_64 run with a
      current compiler.

- [ ] OM120. OM31–OM40 close only on evidence (S).
      Today: OM31–OM40 are all `[~]` with implementation but incomplete proof.
      Done when: OM101–OM119 are green, each OM31–OM40 entry's own "Done when" is
      re-read and honestly checked, the checkboxes flip to `[x]` with dated evidence
      links, and this file's measurement tables are regenerated.

## L. Mid-end architecture and correctness (OM121–OM132)

These goals come from the shape of `compiler/iropt.fd`, `compiler/ssa.fd`, `compiler/iropt_me.fd` and the fact that the C and native pipelines still use optimizer output differently. They are about making optimization a reliable compiler layer rather than a collection of passes.

- [~] OM126. Optimization reaches deterministic fixed points (M).
      Dec 4, opt-tooling batch: tests/tooling/om126-fixedpoint-check.py hashes
      exact `fid opt` output across repeated processes. Smoke: PASS, two
      identical processes on tests/midend/fold.fd with build/r14/fid.exe.
      Left: bounded fixed-point/cycle detection in the pipeline itself and
      cross-platform byte comparison.
      Today: pass repetition is partly heuristic; output can depend on manually chosen iteration counts.
      Done when: iterating a pipeline to a fixed point is deterministic and bounded, with cycle detection; output is byte-identical across platforms and process scheduling.
      Dec 18 (read, no change): the pipeline is a fixed schedule (each pass
      once per module or per function, `fid explain --pipeline`), so nothing
      iterates it: it is deterministic and bounded by construction and no
      cycle can arise. Three passes repeat inside themselves under a cap set
      by hand: iro_dce 3 rounds (compiler/iropt.fd), iro_licm 4 and
      iro_dce_more 4. Each stops when a round changes nothing and only
      removes or moves instructions, so it cannot cycle; a pass that still
      changes something in its last round ends short of its fixed point.
      That cap is the "manually chosen iteration counts" of Today. Left: a
      decision, a fixed schedule (then the Done-when's pipeline iteration
      and cycle detection are not wanted, and the goal narrows to the three
      caps) or a pipeline run to a fixed point; then a `fid opt` byte
      comparison with another platform.
      Dec 24: `iropt_fixedpoint` and `fid opt --fixpoint N` now iterate each
      backend pipeline for 1-16 rounds using exact full-module IR states. They
      distinguish fixed points, cycles to any earlier state and round-limit
      exhaustion; ordinary builds retain the original schedule.
      tests/tooling/om126_fixedpoint_unit.fd executed the real pipeline and
      passed a two-round fixed point, deterministic repeated output, cycle
      handling and bound/error statuses. The Python self-test passed exact
      state-machine and source-wiring checks. Left: cross-platform byte
      comparison and wider pipeline coverage.

- [~] OM127. Pass memory use is bounded by design (M).
      Today: large self-hosted modules already stress commit charge; some analyses clone whole functions or modules.
      Done when: hot passes use indexed bitsets or persistent deltas rather than repeated whole-module copies; a compiler-module benchmark records peak memory before and after.
      Dec 26: `iro_zero_init_cfg` now allocates its indexed CFG workspace lazily
      and reuses it across candidates, with epoch-marked visitation and persistent
      DFS stacks instead of per-candidate function-sized arrays. The 24-candidate
      case in `om145_zero_init_cfg_unit.fd` and all four lanes of
      `om145-zero-init-backends-check.sh` pass. Left: convert other hot passes
      and record a compiler-module peak-memory benchmark before and after.

- [~] OM129. Inlining uses one cost model everywhere (M).
      Today: profitability heuristics are spread across inline-related passes and backend assumptions.
      Done when: one cost model accounts for size, panic fidelity, checked operations, ownership traffic, coldness and target; its decisions are explainable and regression-tested.
      Dec 25: `compiler/opt_policy.fd` shares target and inline policy between
      the single-block and `inline2` inliners; `om129_inline_policy_unit.fd`
      passes. Legality remains separate, and the shared numeric model does not
      yet account explicitly for checked operations or ownership traffic.
      Left: those cost inputs, panic-fidelity accounting and decision-level
      regression explanations.

- [>] OM130. Pass-order interactions are matrix-tested (M). → moved to end-roadmap.md (partly done; continuing obligation), Dec 20 2026.

## M. Scalar, memory and dataflow optimization (OM133–OM145)

`lower.fd` still represents many scalar locals through alloca/load/store memory even when SSA promotion later removes much of it. These goals close the remaining representation and dataflow gaps without weakening zeroization, persistence or panic behavior.

- [~] OM133. SSA promotion coverage is complete and reported (M).
      Dec 18 (written, type-checked, not yet built or run): `FID_EXPLAIN_SLOTS=1 fid explain --alloc` lists each function's stack slots and, for one promotion cannot take, the first use that keeps it memory (its type, its address stored, passed to a call, cast, returned, a field or element address taken, an owner dropped at scope end): checks.fd `explain_slots`. It reports the blocker; it promotes nothing new. Left: build and read its output on the compiler and the benchmarks; check the classification against what `promote` and `ssa` actually take; promote the common cases it shows; a test of the report.
      Today: promotion handles plain locals, but unsupported shapes disappear into generic memory behavior with no report.
      Done when: every non-promoted alloca is classified by reason; the common supported cases are promoted; `fid explain --alloc` reports the exact blocker.

- [~] OM138. Memory idioms are recognized (M).
      Today: byte loops, repeated stores and small copies can hide `memset`/`memcpy` shapes from both backends.
      Dec 26: core's canonical `p_zero_words` now handles nonpositive counts and
      otherwise uses the shared `p_memset` intrinsic. `test_om138_memory_intrinsics.fd`
      covers negative, zero and varying positive counts and verifies untouched tails;
      interpreter, generated Linux C, Windows pe_ir and Linux native outputs agree.
      `machine_zero_words_check.sh` also passes with the inline on/off (483 versus
      539 calls in main), both SRA lanes and both Linux images. Left: general
      byte-loop/repeated-store recognition and broader size/alignment cases.
      Done when: canonical loops lower to explicit memory intrinsics where semantics match; size and alignment preconditions are checked; cross-target output is unchanged.

- [~] OM139. Stack slots are lifetime-colored (M).
      Today: separate allocas can remain live simultaneously even when their lifetimes do not overlap.
      Dec 26: `iro_slot_color_linear` conservatively shares disjoint straight-line
      private-alloca lifetimes; `om139_slot_lifetime_unit.fd` passes its positive
      and interference cases. Left: full CFG coloring and directed frame-size
      measurements; debug, zeroization and alignment remain exclusion conditions.
      Done when: non-interfering slots share stack space only when size, alignment, zeroization and debug semantics permit; frame-size measurements improve on directed cases.

- [~] OM141. Enum payload access avoids generic memory paths (M).
      Today: enum tags and payloads rely on carefully hand-maintained layout and bitcast paths.
      Dec 26: typed field-offset helpers in `ir.fd` are consumed by the C, nat
      and pe backends instead of repeating raw layout arithmetic.
      `om141_typed_field_unit.fd` and two interpreter enum regressions pass.
      Left: cross-backend payload/niche execution evidence and explicit endian/
      unaligned-access tests; this is not yet the full direct-access goal.
      Done when: direct typed tag/payload accesses are generated where layout permits; niche cases remain correct; endianness and unaligned-access rules are documented and tested.

- [~] OM142. Bounds-check elimination is generalized (M).
      Today: counted-loop reasoning helps selected Vec accesses, but index relationships outside that shape are not widely used.
      Done when: dominance-based range facts eliminate redundant checks in loops, slices and repeated indexing; every removed check has a machine-checkable proof witness.
      Dec 25: `om142_range_bounds_unit.fd` passes the real unchecked-proof
      flags for a nonnegative masked index and retains the unknown-index check. The shared range analysis supplies a
      machine-checkable interval witness for that shape. Left: slices,
      repeated indexing and broader dominance-based witnesses.

- [~] OM143. Integer range analysis exists as a reusable analysis (L).
      Today: individual passes infer narrow facts locally, with no shared range lattice.
      Done when: ranges propagate through arithmetic, comparisons, casts and loop phis; overflow and wrap semantics are represented exactly; users include bounds, division and conversion optimization.
      Dec 25: `compiler/opt_range.fd` provides conservative inclusive ranges,
      constants, joins, add/sub, casts, negation, nonnegative bit-AND and
      comparison folding. Bounds and conversion simplification consume it;
      `om143_range_unit.fd` and the new OM170 structural unit pass. Arithmetic
      outside the representable result returns unknown rather than guessing
      wrap or panic behavior. Left: loop-phi propagation, multiplication
      ranges and wider division/conversion clients.

- [~] OM144. Division and remainder lowering is systematically optimized (M).
      Today: some constant division is strength-reduced, but zero checks, sign correction and narrow cases remain backend-specific.
      Done when: division by constants uses correct multiply/shift sequences for every integer type and target; division-by-zero semantics remain exact through interpreter/C/native tests.
      Dec 24: signed positive power-of-two division and remainder now lower in
      `iro_simplify` at i8/i16/i32/i64 using a sign-biased shift/add sequence
      at each type's own width; a division-specific constant reader accepts
      narrow typed divisors without widening the other arithmetic folds.
      tests/tooling/om144_divpow_unit.fd executed the real simplify function:
      every signed power-of-two case fired and 3, -2 and 0 stayed unchanged.
      tests/tooling/om144-divpow-oracle.py passed 4,487 model cases and all
      panic/result comparisons. Left: arbitrary magic multipliers and full
      C/native backend differential coverage.
      Dec 25: `om144_divpow_unit.fd`, `om144_signed_divpow.fd` and the oracle
      pass again. Directed coverage now includes positive and negative signed
      divisors, unsigned powers of two and zero divisors; the oracle reports
      8,974 exhaustive/boundary model cases and preserved division-by-zero and
      signed-overflow outcomes. Negative divisors and unsigned lowering are
      therefore no longer missing; arbitrary magic multipliers and complete
      C/native differential coverage remain.

## N. Control flow, calls and dispatch (OM146–OM155)

The IR already forms multiway branches late, while generated C still uses many labels and gotos. These goals make control flow and dispatch smaller without sacrificing line fidelity or constant-time annotations.

- [~] OM146. CFG canonicalization is a separate verified pass (M).
      Dec 18 (written, type-checked, not yet built or run): opt-in pass `cfgcanon` (`FID_IROPT_ON=cfgcanon`, iropt_me.fd `ime_cfg_canon`, first in `ime_function_passes` after `jumpthread`): `Branch(c, t, t)` becomes a jump, unreachable blocks are dropped, a block entered only by the jump ending its one predecessor joins that predecessor, and every predecessor list is rebuilt from the terminators. It leaves a function with block parameters or a Switch alone. Left: build; FID_VERIFY=1 before and after on the suite; edge order is not canonicalized; no downstream pass relies on the shape yet; block-indexed profiles (PGO) recorded without the pass do not match a build with it.
      Today: empty blocks, duplicate edges and unreachable blocks are handled opportunistically by consumers.
      Done when: one pass canonicalizes unreachable code, edge order and empty blocks; CFG verification passes before and after; downstream passes can rely on the shape.

- [~] OM147. Jump threading is semantics-preserving (M).
      Dec 18 (written, type-checked, not yet built or run): opt-in pass `jumpthread` (`FID_IROPT_ON=jumpthread`, iropt_me.fd `ime_jump_thread`): what enters a block holding only a jump enters its target. Kept: the entry, preheaders and latches (a target that heads a loop), loop exits and entries from another loop, and a jump whose source line neither its target's first instruction nor every jump into it carries. Left: build; the mutation tests on CN73 line reporting, coverage and profiling the goal asks for; the suite with the pass on and off; a count of forwarding blocks left by the line rule.
      Today: jumps through empty or forwarding blocks survive into generated code, although some logical line updates may sit in those blocks.
      Done when: forwarding blocks are bypassed only when line, panic, profiling and coverage observations are preserved or proven unobservable; mutation tests cover CN73 interactions.

- [~] OM148. Branch probabilities are explicit metadata (M).
      Today: hot/cold knowledge is scattered across profile use, panic paths and layout hints.
      Dec 26: `IrBranchWeights` gives Branch `[then, else]` and Switch
      `[default, key targets]` validated optional weights, replacement and
      saturating merge. IR files use schema 9; raw-function lowering/optimizer
      caches use schema 6, while the delta-only memo remains schema 1. A real
      post-CFG profile producer feeds explicit unequal C `__builtin_expect`
      hints and pe/native block layout; explicit zero is cold and is distinct
      from absent metadata. `om148_branch_metadata_unit.fd`,
      `om148_branch_profile_unit.fd`, `ev18_redundant_pipeline.fd`, the current
      imported-native-module check and optimizer-cache reload pass. Left:
      cross-backend layout differentials and measurements with a compiler that
      contains these edits; incomplete profiles deliberately leave edges unknown.
      Done when: branches and switches carry optional probability metadata with a defined merge/update semantics; C and native layout consume the same facts.

- [~] OM149. Match lowering uses a density-aware cost model (M).
      Today: compare chains can become switch-like IR, but density, target cost and C/native differences are not unified.
      Done when: dense integer/enum matches become jump-table-friendly switches and sparse matches become balanced trees or hybrid forms according to measured target cost; tests cover boundary densities.
      Dec 25: `compiler/opt_policy.fd` supplies the shared target-aware switch
      density policy and `compiler/ir.fd` forms dense compare chains into
      Switch IR. `om149_switch_formation_unit.fd` passes formation and density
      boundary cases. Left: sparse balanced-tree/hybrid formation and measured
      target-cost calibration.

- [~] OM152. Trait-object calls are devirtualized when closed (L).
      Today: dynamic dispatch conservatively roots many method implementations.
      Dec 26: `iro_devirt` resolves a direct `MakeDyn` receiver or a plain local
      stored exactly once earlier in the same block. Parameters, multiply stored
      locals and cross-block loads stay dynamic. `om152_local_devirt_unit.fd`
      passes; `test_om152_local_devirt.fd` has matching interpreter/generated-C/
      Windows-pe/Linux-native output (those backend binaries are old-driver
      semantic regressions, not proof that the new pass executed there). Left:
      finite-type-set and whole-program devirtualization and root pruning.
      Done when: exact-type, finite-type-set and whole-program devirtualization replace indirect calls where proven; unreachable implementations no longer root merely because of the erased indirect call.

- [>] OM154. Hot/cold block layout is coherent across backends (M). → merged into OP15 (competitive-roadmap.md), Dec 4 2026; its text is kept there.

- [~] OM155. Structured control flow is recovered for C when safe (L).
      Today: generated C uses labels and gotos even for loops and branches that came from structured source.
      Dec 26: a bounded two-return diamond emits C `if`/`else` when its arms are
      the next two blocks, have no parameters or extra incoming edges and hold
      only constants plus Return. Other CFGs retain gotos; constant-time, debug,
      memory-line and coverage modes are excluded. `FID_C_OFF=structured` is
      documented. `om155_structured_return_unit.fd` passes and its current-
      generator C compiles and exits 17; the fallback case retains gotos. Left:
      general reducible CFG recovery, irreducible-CFG coverage, line fidelity,
      and readability/compile-time measurements.
      Done when: reducible CFGs can emit nested C control flow without changing line fidelity; irreducible CFGs remain goto-based; readability and compile-time metrics are recorded.

## O. Ownership, copy, drop and allocation (OM156–OM168)

Proposal 0004 and the in-progress owned-call work are central to Fides. These goals turn ownership from a correctness mechanism into a precise optimization input while keeping leak, double-free and aliasing gates red-line requirements.

- [~] OM157. Owned-call rewriting is complete and validated (L).
      Today: EV8-style `x = f(x)` adoption is partial, excludes defer cases and depends on exact shapes.
      Dec 26: the existing argument/alias guard now also handles
      `return f(.., x, ..)`, including a non-first argument. A return has no
      later source-level use; `rc_try_move` still refuses defer, persist, Drop
      and region moves and retains an owner instead. Duplicate arguments and
      defer-containing functions stay plain. `om157_return_own_unit.fd` checks
      those lowered shapes. `test_om157_return_own.fd` matches on interpreter,
      generated Linux C, Windows pe_ir and Linux native, and its C leak lane
      reports `every block was freed`; those backend runs are old-driver semantic
      regressions, while the imported-module unit tests the new lowering. Left:
      classify the other call shapes and run the new lowering itself on every
      backend with aliasing/use-after-free instrumentation.
      Done when: all safe ownership-consuming call shapes are rewritten or classified; leak, use-after-free, aliasing and defer tests pass on every backend; missed cases are explainable.

- [~] OM158. Drops sink toward last use (M).
      Today: owners are commonly dropped at scope end even when the value is dead much earlier.
      Dec 24: `om158_early_drop_unit.fd` passes with `FID_DROP_EARLY=0` and
      `=1`. Opt-in lowering covers nested statement lists and ordinary
      top-level bodies, with a zeroed-slot scope-exit fallback for early
      exits; branch, loop and exclusion cases are checked. Left: peak-memory
      benchmarks, leak gates and full backend validation.
      Done when: drops move after final uses without crossing observable panic, region-end, task or aliasing boundaries; peak-memory benchmarks improve and leak gates remain exact.

- [~] OM159. Adjacent drops are merged into bulk operations (M).
      Today: collections and aggregates often drop fields or elements one at a time through repeated runtime calls.
      Done when: provably homogeneous contiguous drops become bulk memory operations; heterogeneous or externally visible drops remain ordered; timing and correctness tests cover shared ownership.
      Dec 25: `stdlib/core.fd` `vec_drop_range` specializes homogeneous
      string, Vec and map ranges into one type dispatch and one element-order
      loop. `test_om159_bulk_drop.fd` passes on the interpreter, generated C
      and Windows pe_ir; the instrumented C and native runs both report every
      block freed. Cases cover nested collections, maps, shared owners,
      truncation, copied-out values and empty elements. Left: a reliable
      timing/throughput comparison and proof that every intended contiguous
      shape reaches a bulk-memory operation rather than merely a shared loop.

- [~] OM160. Reference-count operations cancel across simple call boundaries (M).
      Today: local share/drop pairs can be removed, but pairs separated by calls or ownership transfers often survive.
      Done when: interprocedural ownership summaries eliminate redundant count traffic without changing destruction order; recursive, cyclic and callback cases are tested.
      Dec 26: `compiler/opt_ownership.fd` computes per-parameter direct-call
      summaries by DFS, rejecting cycles, callbacks, unknown callees, storage,
      regions and impure operations. It removes a string dup or Vec/map share
      around exactly one proved read-only direct call, rewrites transparent
      casts to the original handle and leaves every other drop in place.
      `lower_finish` runs it after local pair cancellation. The direct-IR unit
      passes `run`, PE and `--nat`; optimized-lowering order/alias semantics
      pass native with `FID_VERIFY=1`, and focused PE/native leak runs report
      every block freed. Left: one intervening direct call in one block only,
      no general ownership-transfer/callback devirtualization, and no rebuilt
      self-hosted integrated backend/fixpoint or generated-C executable gate.
      Dec 26 validation: the ownership runtime fixture passes C/GCC, pe_ir and --nat with both compilers; native builds use FID_VERIFY=1 and every C/PE/native run reports every block freed. The known-good direct-IR unit passes run, PE and --nat. The rebuilt compiler instead fails it with a malformed string header in own_summary_visit, produces a PE executable that panics with invalid memory, and fails the native build. These focused runtime passes do not supply the missing general ownership-transfer, recursive/callback or stable self-host evidence.

- [~] OM161. Copy-on-write uniqueness checks are minimized (M).
      Today: shared-until-write collections can repeatedly test ownership state in loops or nested writes.
      Done when: uniqueness facts are cached in IR where mutation cannot invalidate them; repeated writes pay one check; aliasing and snapshot behavior are unchanged.
      Dec 26: the same module caches an exact Vec SSA handle after an explicit
      `vec_own` within one basic block. Proven reads and same-handle
      `Vec_push`/`Vec_set` preserve the fact; shares (including cast handles),
      stores, unknown calls, snapshots and other barriers invalidate it. Unit
      cases cover repeated writes, aliases, transactions and block boundaries
      on `run`, PE and `--nat`. Left: ordinary mutators still execute their
      internal runtime check, facts do not cross blocks or loops, and broader
      snapshot/backend/self-hosted integration evidence remains open.
      Dec 26 validation: the COW runtime fixture passes C/GCC, pe_ir and --nat with both compilers and exact leak accounting, but the rebuilt direct-IR unit fails in own_summary_visit and its compiled forms fail. Ordinary mutators still perform their runtime check, facts remain block-local, and the required repeated-write/loop/backend/self-host evidence is incomplete.

- [~] OM162. Region escape proofs become more precise (L).
      Today: region safety is partly runtime/scoped discipline, with compile-time escape checking incomplete.
      Dec 26: `esc_expr` preserves reference roots through `Expr::Cast`, so a
      parenthesized `(&x) as *mut T` cannot hide `x` from assignment or return
      checks. The `EscRoot` lexical-depth relation is now explicit: outer
      storage can be borrowed in nested regions, deeper local roots cannot be
      retained by shallower targets or function results, and parameter-tied
      returns remain valid. `om162_region_lifetime_unit.fd` passes against the
      current tree, including `FID_PAR=2`; the valid nested-region fixture
      passes on run, PE and native, the existing rejection fixtures pass the
      conformance checker, and two focused native region leak fixtures pass.
      The new cast-rejection conformance fixture still needs a rebuilt
      compiler for its end-to-end run: the existing C-built driver predates
      this fix and accepts it. No runtime workaround replaces the static
      proof.
      Done when: region references have a defined static lifetime relation; common nested-region and return cases are accepted or rejected correctly; no unsafe runtime workaround replaces proof.

- [~] OM164. Small collection representations have written semantics (L).
      Today: Vec/string layout is optimized in selected fast paths, but small-object representation is fixed and wrapper-heavy.
      Dec 26: `smallvec.fd` makes the existing LF13 contract explicit and is
      used by lowering: the Vec ABI remains five words/40 bytes, stack payload
      is capped at 4096 bytes, and `cap` remains an ordinary capacity. Stack
      provenance comes from lowering plus `Vec_drop_stackbuf`, not a header
      flag. Layout/element-size/boundary units pass normally and with
      `FID_PAR=2`; `test_stack_lower.fd` passed during this slice, although its
      latest rerun is blocked by unrelated in-flight `lower.fd` edits. No new
      representation or threshold is introduced. Left: threshold measurements
      and semantics for any distinct inline/SSO representation.
      Dec 26 validation: `om164_smallvec_layout_unit.fd` passes with both the known-good and rebuilt compilers. This rechecks the existing five-word ABI and boundaries only; no threshold comparison or distinct small-string/inline-vector semantics evidence was added, so Done-when remains unmet.
      Done when: any small-string/inline-vector representation has explicit layout, aliasing, ownership and ABI rules; threshold choices are measured rather than guessed.

- [~] OM165. Allocation reuse is recognized safely (M).
      Today: drop-then-allocate patterns usually return memory to general allocator paths even when size and lifetime match.
      Dec 26: `alloc_reuse.fd` handles only a unique raw uninitialized buffer
      whose sole use is its free, followed in the same block by a same-size
      raw uninitialized allocation with only constants between. It rewrites
      the second result to a cast and removes that free; aliases, zeroed or
      dynamic allocations, other interactions and cross-block cases remain.
      Raw `(size)` and core-style `(env, size)` calls are covered. Units pass
      normally and with `FID_PAR=2`; the real-lowerer fixture reduced two
      pairs to one allocation/free and passed IR verification and interpretation.
      Its current-source rerun and regenerated C/Clang leak runs are blocked
      by unrelated in-flight `lower.fd` errors. Left: broader
      same-shape lifetime proofs, sanitizers and backend coverage.
      Dec 26 validation: the direct unit passes with both compilers. The known-good real-lowerer fixture passes run and, after serial retry with FID_PE_PAR=0/FID_NAT_PAR=0, PE and --nat with FID_VERIFY=1; its initial parallel PE malformed-string failure and native OOM did not reproduce serially. The rebuilt real-lowerer fixture fails in interpreter Memory_put, its PE run has invalid memory, and its native build fails. Sanitizer and broader lifetime-proof requirements remain.
      Done when: provably dead buffers are reused for same-shape allocations without making reuse observable except through performance; sanitizers and leak tools still see correct ownership.

- [~] OM166. Allocator size-class selection is compile-time assisted (M).
      Today: allocation size and type information is often dynamic even when statically obvious.
      Dec 26: C generation recognizes constant raw sizes from 0 through 1016
      bytes and calls `__p_malloc_known` with the allocator's existing class.
      The helper retains size/overflow, heap, region, free-list, zeroing and
      slow-path guards, rejects a mismatched class, and crosses the ordinary
      recording allocator in debug/leak/profile/embed modes. The unit covers
      integer and pointer results and passes normally and with `FID_PAR=2`;
      freshly generated C compiles and runs normally and under `P_LEAKS`, with
      every block freed. Left: IR type hints, non-C paths and allocator
      microbenchmarks showing reduced metadata or branching.
      Dec 26 validation: the unit passes run, serial PE and --nat with both
      compilers, with `FID_VERIFY=1` on the native builds. The rebuilt C lane
      links and runs after `cg_compute_bare_prims` was fixed to retain the
      networking runtime when a live `p_net_send_file` body refers to
      `__p_zc_send_file`. The real `tests/net/send_file.fd` fixture also passes
      C, PE and --nat: 30000 bytes are sent and received intact, with matching
      empty-file and missing-file results. IR-carried hints, non-C paths and
      allocator microbenchmarks remain, so this is not complete.
      Done when: constant-size allocations carry size-class/type hints through IR; runtime fallback remains correct; allocator microbenchmarks show reduced metadata or branching.

- [~] OM168. Ownership metadata in runtime objects is minimized (L).
      Today: collection headers and owner metadata carry conservative fields needed by several modes.
      Dec 26: only the private C debug allocation record is compacted: `base`
      is checked-allocation-only, `span` is checked/leak-only and `at` is
      leak/profile-only. Its unit passes; generated C compiled and ran under
      `P_LEAKS`, `P_CHECKED_ALLOC`, `P_MEMPROF` and combined leak/checked modes,
      with exact leak and profile counts. Public 40-byte Vec and 56-byte
      HashMap layouts are unchanged. Left: cross-runtime object-header
      compaction and explicit ABI consequences beyond this private C record.
      Done when: feature-dependent object layouts are documented; fields used only by debug/leak/region modes are conditional or compacted; ABI consequences are explicit and tested.

## P. C type quality, calls and ABI (OM169–OM178)

Generated C still uses generic word representations in many places because the runtime layout is word-oriented. These goals make C types precise where the representation contract permits, without confusing logical type with storage type.

- [~] OM172. Signed and unsigned comparisons are simplified correctly (M).
      Today: comparison emission includes casts and helper selection that can obscure already-correct operand types.
      Done when: redundant same-type casts vanish, signedness conversion chains are algebraically simplified where proven, and boundary-value tests cover every integer pair.
      Dec 24: stable rule indexes 33-36 rewrite unsigned x < 0 and 0 > x to
      false, and unsigned x >= 0 and 0 <= x to true. RP_UNSIGNED excludes
      signed operands; the SMT generator uses bvult/bvuge/bvugt/bvule.
      rules_unsigned_comparisons.fd covers high-bit u8/u16/u32/u64 values and
      rules_narrow_exhaustive.fd every u8/u16 value. Left: same-type cast and
      signedness conversion chains, every integer pair and backend runs.
      Dec 26 validation: `rules_unsigned_comparisons.fd` and `rules_narrow_exhaustive.fd` pass on run, generated C/GCC, pe_ir and --nat with both compilers. `om170_conversion_chain_unit.fd` also passes with both, covering redundant round trips, monotonic signed/unsigned chains and retention of mixed-sign extensions. The required boundary-value matrix across every signed/unsigned integer type pair remains incomplete, so the goal stays partial.

- [~] OM174. Internal calling conventions are deliberately chosen (L).
      Today: internal convention support exists, but generated C mostly follows the uniform user-level ABI.
      Done when: static internal functions can use narrower exact C signatures and struct passing where safe; exported/thread/dynamic wrappers convert at boundaries; ABI tests cover every mode.
      Dec 26: `cg_thunk_native` now accepts every shape supported by
      `cg_wasi_thunk_ok`, so runtime-named functions receive exact word-ABI
      thunks while direct internal calls retain narrow C signatures.
      `om174_om185_c_vertical_unit.fd` passes; WSL GCC runs its narrow-i8 thread
      target with the expected output/status and clean leak accounting. Left:
      aggregate returns, array/arity exclusions, struct passing and every C ABI
      mode, including exported and dynamic boundary coverage.

- [~] OM175. Constants propagate through runtime wrapper boundaries (M).
      Today: wrappers receive repeated constant layout/type arguments that are invisible to the runtime implementation.
      Done when: specialized wrapper variants or inlined fast paths fold constant element sizes, type ids and flags; ownership and dispatch behavior stay identical.
      Dec 26: constant `Vec_new_typed(code, tid)` calls now construct the full
      40-byte header directly with their constant element code and type id.
      The combined current-source unit, generated-C execution and `P_LEAKS`
      run pass. Left: non-constant and other runtime wrappers, flags and layout
      cases; this is only the constant Vec wrapper specialization.

- [~] OM176. Function references avoid tables when statically exact (M).
      Today: function values and registration tables preserve flexibility even in direct, known-callee cases.
      Done when: exact function references lower to direct addresses or direct calls; registration is reserved for genuine name lookup and dynamic ownership cases.
      Dec 26: `CallPtr` recognizes locally exact closure targets and emits a
      direct typed call while retaining null/name validity checks. A later
      non-function store rejects the exact classification; C-function-pointer
      and unknown cases retain fallback dispatch. The combined unit and
      `om176_om178_lowered_unit.fd` pass; GCC runs the lowered binary with the
      expected output/status. Left: other exact-reference forms and the
      complete registration/ownership audit; no microbenchmark improvement is
      claimed.

- [~] OM177. Hot string operations have typed fast paths (M).
      Today: many string operations pass through generic word-based runtime helpers even when length/encoding/category is known.
      Done when: length, equality, concat and byte-copy fast paths are specialized safely; UTF-8 and aliasing rules remain explicit; micro and integration tests record improvements.
      Dec 26: the core `p_str_equal` body has a typed pointer-alias/null fast
      path followed by `strcmp`, preserving its NUL-terminated semantics. The
      combined unit and generated C exercise equal UTF-8 bytes from distinct
      allocations and pass, including leak accounting.
      Dec 27: that `strcmp` body is removed. A string carries its length and may
      hold zero bytes, so two strings that differ after one compared equal
      through C (test_str_length, test_frontend_str_nul). Core's own body checks
      the length first and then uses `memcmp`. Left: length, concat, byte-copy and other string specializations, plus measured microbenchmark
      improvements.

- [~] OM178. Printing lowers without generic dispatch where typed (M).
      Today: print special cases exist, but compound values and line locking still go through indirect combinations.
      Done when: statically typed print trees lower to direct primitive writes under one lock acquisition; ordering, flushing, panic behavior and `println` pairing are unchanged.
      Dec 26: primitive `println` calls use direct string, integer, boolean and
      float line wrappers, each writing its value and newline under one lock.
      The combined unit and generated-C output/status pass; the lowered-source
      unit also passes and its GCC binary preserves output/status. Left: compound
      print-tree fusion, the complete ordering/flushing/panic matrix and
      measurements; only primitive values use this path.

## Q. Runtime fast paths and fixed overhead (OM179–OM186)

The handwritten runtime is correct but conservative. These goals reduce fixed per-program and per-operation cost only after runtime ownership/layout invariants are explicit.

- [>] OM179. Every hot runtime helper has an inline-versus-call audit (S). → moved to end-roadmap.md (partly done; continuing obligation), Dec 20 2026.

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
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): tests/tooling/om181-print-lock-check.sh: 5 checks ok, 1 failed.
      The threaded case holds (four tasks print one fixed line each: exactly
      defined output, the C keeps the lock). The single-threaded one fails:
      P_SINGLE_THREAD_PRINT is never emitted (empty main, println(42),
      hello): core's drop helpers (Str_drop, vec_own, map_own, HashMap_drop)
      stay live and call p_atomic_*, which cg_is_thread_call matches, so
      g_c_threads is always true. Left: decide in codegen_c.fd whether
      atomics must keep the lock; then the benchmark means something (150000
      lines: 438 ms by default, 521 ms with FID_C_PRUNE=0, same builds).
      Dec 18, the cause: compiler/codegen_c.fd `cg_is_thread_call` counts
      every p_atomic call as a thread call, and core's drop helpers
      (Str_drop, vec_own, map_own, HashMap_drop) call p_atomic_* in every
      program: 25 call sites in the C of tests/tooling/om181/print_single.fd,
      and none of p_thread_, p_co_, p_chan_ or p_task_. So g_c_threads is
      always true and the define is never written. Proposed, not built: take
      p_atomic out of that list (a refcount atomic starts no thread and
      writes no stdout); every other family stays.
      Dec 18 (a compiler built from HEAD bcb61b2d plus the fix, one
      stage with zig cc: build/goal-triage-1218/patchbuild/fid-dev.exe):
      compiler/codegen_c.fd `cg_is_thread_call` no longer counts
      p_atomic. tests/tooling/om181-print-lock-check.sh: 5 ok, 0 failed.
      The C of a single-threaded program now defines
      P_SINGLE_THREAD_PRINT (tests/tooling/om181/bench_lines.fd: one
      define, none with FID_C_PRUNE=0) and the threaded program keeps
      its lock. The gain on that benchmark is small: 150,000 lines, 7
      runs each, 200 ms without the lock and 206 ms with it (minimum 185
      and 190, process start included). Left: a case where the cheaper
      path shows, or the decision that 3% on a stdout-bound benchmark is
      the measure.
      Dec 26 validation: through WSL/GCC, the known-good compiler passes both structural lock checks, single/threaded output checks and 20 additional threaded stress runs. Seven benchmark runs give default median 1000 ms (min 766, max 1594) versus no-prune median 953 ms (min 781, max 1750), so they do not demonstrate a cheaper median path. The rebuilt compiler's single-threaded C lacks P_SINGLE_THREAD_PRINT and fails the gate before stress/timing. The goal remains partial.

- [~] OM182. Allocation fast paths are inlined selectively (M).
      Today: small-object allocation crosses generic runtime calls even for obvious size-class cases.
      Done when: fast-path allocation is inlined where allocation semantics and failure behavior are preserved; slow paths remain cold; leak/allocator statistics stay correct.
      Dec 26: `__p_malloc_uninit40` uses the inline 40-byte allocator in normal
      builds and the recording uninitialized allocator under memcheck, leak,
      checked-allocation, memory-profile and embed-log modes. Both the existing
      fast `Vec_new` body and constant typed-Vec construction use it. Generated-C
      `P_LEAKS` and `P_CHECKED_ALLOC` runs preserve output/status, and the leak
      run reports every block freed. Left: other size
      classes and allocation sites, cold-slow-path audit and all statistics
      modes; this proves only the fixed-header allocation slice.

- [~] OM184. Panic paths are physically cold (S).
      Progress Dec 6 (measured with build/ci-audit/fid-final-windows-c/fid.exe): P_COLD (__attribute__((cold))) is emitted on p_panic, p_panic_ln and __p_panic_do (5 P_COLD sites in hello's generated C); a panic probe's output is byte-identical with and without the attribute (rc=1 both); PE .text is unchanged at every opt level (-O1/-O2/-O3: 295424 vs 295424; -Os: 139776 vs 139776) because lld-link merges .text.unlikely into .text on COFF. Gap: a smaller .text on a target whose linker keeps cold sections separate (ELF .text.unlikely) (logs build/om10/om184-final.sh, build/om10/om184-optlevels.sh).
      Dec 4, third batch (written, not yet built or run): `p_panic`,
      `p_panic_ln` and `__p_panic_do` are declared `__attribute__((cold))`
      (P_COLD, GCC and clang): the compiler moves them and the branches to
      them out of the hot path. Left: the measurement (.text size, a
      benchmark).
      Today: panic checks and handling are interleaved through ordinary runtime and generated control flow.
      Done when: panic bodies, formatting and metadata are in cold sections/functions on targets that support them; normal-path measurements improve or are unchanged with smaller `.text`.
      Dec 18 (build/goal-triage-1218/fid-patch/fid-29.exe, a
      one-stage build of Dec 18 from that day's HEAD plus the first
      batch of fixes; a division loop
      and a panicking program through C for x86_64-linux): the
      objects put p_panic (35 bytes), p_panic_ln (11) and __p_panic_do
      (132) into .text.unlikely.* (llvm-readelf on the zig object),
      so the attribute reaches the code. No linker of this machine
      keeps that section in the executable: zig's linker gives one
      .text of 115,499 bytes with the attribute and 115,515 without
      (it rejects -z keep-text-section-prefix), and GNU ld 2.42's
      default script folds .text.unlikely into .text (gcc 13: .text
      50,226 against 50,130 bytes, but the hot loop function is 91
      bytes instead of 114). Normal path of the loop under WSL, 15
      runs: the same output, 0.01 s both ways. Left: a build whose
      linker keeps the section (lld with that flag; none installed
      here), or the decision that these bytes are the measure.

- [~] OM185. Thread runtime initialization is lazy but deterministic (M).
      Today: concurrency support can be initialized or retained in programs that never spawn.
      Done when: first-use initialization is race-free and deterministic; non-concurrent programs omit or bypass it; failure ordering is documented.
      Dec 26: Windows, TCC and GCC/Clang-style targets now have atomic
      `P_MT_ACTIVE`/`P_MT_PUBLISH` operations. Shared-string count fast paths
      observe the state atomically, all five thread-create sites publish just
      before creation, and the combined unit confirms a genuinely non-threaded
      module does not publish. `om185_thread_init_unit.fd` passes on the real
      shared-string fixture. Left: compiled shared-thread stress and a complete
      lazy-initialization/failure-ordering contract for every runtime facility;
      this changes only the existing first-thread publication path.

- [~] OM186. OS service wrappers cache only provably stable state (S).
      Today: process/environment/time/thread information has wrapper layers whose cacheability is implicit.
      Done when: mutation, thread-safety and capability rules define what may be cached; incorrect caching is impossible by construction; platform tests cover environment mutation.
      Dec 26: `os.fd` environment reads use owned `env_var` snapshots instead of
      direct C `getenv`; external mutation remains serialized, old snapshots stay
      valid, and capability checks still reject sandboxed access.
      `om186-env-cache-check.py` passes four groups: Windows PE and POSIX C observe
      every mutation and preserve snapshots, and existing OS/sandbox checks pass.
      Left: the complete process/time/thread wrapper cacheability, mutation,
      thread-safety and capability contract and its platform coverage.
      Dec 26 validation: `om186-env-cache-check.py` passes all four groups with both compilers: Windows PE and POSIX generated C observe every mutation and preserve snapshots, and the OS/sandbox checks pass. This closes no additional scope: the complete process/time/thread cacheability, thread-safety and capability contract is still absent.

## R. Native-backend parity and shared lowering (OM187–OM194)

The native backends already run stronger machine-level passes. These goals make native and C share semantics and analyses while preserving target-specific innovation.

- [~] OM187. Target-independent lowering primitives are shared (M).
      Today: arithmetic legality, checked operations, memory ordering and ABI lowering are rediscovered in separate backends.
      Done when: a shared target-description layer exposes operation costs, widths, alignment and calling constraints; C and native backends consume it consistently.
      Dec 25: `om192_target_memory_unit.fd` passes shared pointer/value widths,
      stack alignment, overflow-checked addressing and C pointer-cast policy;
      `om202_pgo_policy_unit.fd` passes the shared target cost/policy cases.
      `opt_memory.fd` is consumed by C and WASM, while `opt_policy.fd` is used
      by the common mid-end. Left: prove every native/C consumer uses the same
      operation legality, memory ordering and calling constraints.

- [~] OM189. ABI behavior has executable oracle tests (M).
      Dec 4, opt-tooling batch: tests/tooling/om189-abi-oracle.py compares
      interpreter, native-emitter and C-backend behavior on the ABI-focused
      bootstrap tests. Smoke: PASS on test_natabi_leaf.fd in both native and C
      lanes with build/r14/fid.exe. Left: generated FFI scalar/record shape
      cases, every tier-one target and caller/callee/callback isolation.
      Today: record/callback ABI bugs show that signatures and layout assumptions can drift by target.
      Done when: generated C FFI oracles call Fides functions with every scalar/record shape on each tier-one target; failures isolate caller, callee or callback conversion.
      Dec 18 (the same copy): tests/tooling/om189-more-shapes-check.py
      (Windows x64, ccompile): a generated C oracle calls Fides functions
      through C function pointers and checks each value against C's own
      arithmetic; --self-test passes. Agree: i8 to i64, u8 to u64 (both
      wrapping), f32 bit for bit, f64, bool in and out, pointers (read and
      write-back), arrays, and structs of word-sized fields by value (one to
      four fields, f64 with i64, i64 with f32) and returned by value. Three
      breaks, each with its least case in the check: a `char` callback
      parameter is emitted as C `char` (0x1F600 arrives as 0; the interpreter
      says 128512; lower.fd holds a char in a word, CN66); a struct of narrow
      fields by value is read word-strided where the C struct is packed
      ({a: i32, b: i32}: b is 0, want 22136); a struct-by-value callback
      argument is accepted, and its C does not compile (the adapter passes
      the struct where the C takes a pointer). A struct returned by value
      through a callback is refused (E079): not applicable. Left: the three
      fixes, then every tier-one target.

- [~] OM190. Backend peepholes run after semantic optimization (S).
      Today: target peepholes can duplicate work that a canonical mid-end form would have eliminated everywhere.
      Done when: machine peepholes consume canonical optimized IR and are reserved for target-specific instructions; duplicated mid-end rewrites are removed.
      Dec 16 investigation: both native drivers already run `iropt` before MIR
      lowering, and `test_machine_isel.fd` has identical output with `mirfold`
      on/off under FID_VERIFY=1 using `build/goal-om15/fid-linux5`. However,
      `ng_peep_fold`'s constant compare/branch/check and extension folds are
      also the completed TG18 behavior. Removing them merely to satisfy this
      wording would regress that feature; separating mid-end-duplicated folds
      from folds of constants introduced by MIR lowering remains necessary.
      Dec 26: `nat_ir.fd ng_peep_fold` no longer repeats generic add/sub/mul/div
      algebraic identities; those belong to the canonical mid-end. It retains
      MIR-lowering compare, taken/untaken branch and jump, known-zero PANICIF,
      redundant extension and architectural zero-register folds, followed by
      the target-specific peepholes. `tests/nattools/om190_mir_fold_unit.fd`
      passes both `fid run` and generated-C execution with FID_VERIFY=1. The
      existing fid-dev.exe also passes the native `test_machine_isel.fd`
      mirfold on/off differential, but that emit lane predates this source edit.
      Left: rerun the differential with the serial rebuilt compiler and compare
      complete suite verdicts before [x].

- [~] OM191. SIMD lowering has a portable abstraction (L).
      Today: vectorization and `@simd` behavior are split across target-specific encoders and checked-op logic.
      Done when: a small portable vector IR maps to SSE/AVX/NEON/RISC-V/WASM or scalar fallback with identical semantics; lanes, widening and overflow behavior are tested.
      Dec 25: `om191_portable_vector_unit.fd`, `vectorize_plan_unit.fd` and
      `tg16_wasm_simd_unit.fd` pass lane selection, overflow legality, scalar
      fallback and WASM MIR encoding. Generated-WASM differential runs pass
      6/6 built cases under Node/WASI and 5/5 under the browser harness,
      including `test_vectorize`; the two long interpreter-reference loop
      cases were skipped by the existing runner. Left: SSE/AVX/NEON/RISC-V
      execution parity and a complete widening/overflow matrix.

- [~] OM193. AArch64 and RISC-V optimization reaches x86 parity (L).
      Today: x86 receives the deepest encoder and peephole attention.
      Done when: instruction selection, addressing modes, conditional operations, division and vector lowering have parity reports; no semantic-only optimization is x86-specific.
      Dec 25: `om191_portable_vector_unit.fd` passes x86/AVX, AArch64 and
      RISC-V portable planning and fallback cases. No AArch64/RISC-V runner
      is installed here; instruction-selection, addressing, conditional,
      division and vector execution parity reports remain required.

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

- [>] OM195. Whole-program compile time has a hard regression budget (M). → moved to end-roadmap.md (open; continuing obligation), Dec 20 2026.

- [>] OM196. Optimization memory has a hard budget (M). → moved to end-roadmap.md (open; continuing obligation), Dec 20 2026.

- [~] OM197. Optimization results participate safely in incremental caching (L).
      Today: cache keys and unit splitting are sensitive to pipeline choice but do not model pass-level invalidation precisely.
      Done when: optimization inputs are explicit in cache keys; unchanged units reuse optimized IR safely; fallback and pipeline changes never share stale output.
      Dec 26: `compiler/opt_cache.fd` implements versioned domain-separated keys,
      exact enabled-pass ordering/repetition, dependency/unit/pipeline/artifact
      stamps, verification-forced recomputation and distinct fallback provenance.
      `om197_198_cache_parallel_unit.fd` passes `run`, Linux generated C/GCC,
      PE and `--nat` with `FID_VERIFY=1`. Left: consume these keys in the real
      incremental optimizer and mix every actual configuration/PGO input,
      including inplace folding and complete block/site profiles; focused key
      tests do not prove that unchanged production units reuse optimized IR.

- [~] OM198. Parallel optimization is deterministic and race-free (L).
      Today: parallelism exists in parts of the compiler, but optimizer global state and mutable module structures limit safe scaling.
      Done when: function-level passes can run in parallel with deterministic merge order under race checking; output is byte-identical to sequential output.
      Dec 26: `compiler/opt_parallel.fd` commits disjoint function results only
      by original module ordinal, excludes worker/completion order from output
      bytes and rejects missing, duplicate, out-of-range and failed units. The
      shared OM197/OM198 unit passes all four focused backends with schedule
      permutations. Left: production function-level parallel execution, race
      checking of optimizer globals and byte comparison against that sequential
      pipeline; the merge algorithm alone is not a parallel optimizer.

- [~] OM200. Duplicate generic instances are coalesced when legal (M).
      Dec 4, opt-tooling batch: tests/tooling/om200-instance-coalesce-audit.py
      hashes normalized generated-C function shapes and reports exact duplicate
      instances without deciding legality. Smoke on build/om119/control.c:
      1022 functions, 6 duplicate groups / 12 candidate instances. Left:
      provenance-aware legality rules, actual coalescing and size measurements.
      Today: monomorphized copies can differ only by names, provenance or layout-compatible types.
      Done when: identical instances are merged only when type identity, drop behavior and function identity semantics permit; binary size reductions are measured.

- [~] OM201. Comptime evaluation is memory-disciplined (M).
      Today: comptime expansion can create large temporary structures whose cost is not budgeted separately.
      Done when: comptime has explicit memory/time limits, accounting and cache reuse; failures are deterministic diagnostics rather than machine-dependent OOMs.
      Dec 25: `om201_comptime_memory_unit.fd` passes logical-byte limits,
      failed-charge stability, overflow/negative guards and deterministic
      reset/retry. The source evaluator charges activations, strings, vectors,
      arrays and tuples separately from fuel. `release/fid.exe` predates that
      integration: three `FID_CT_MEMORY=1` runs of `test_comptime_basic.fd`
      all exited 0 and printed 423042, so no integrated diagnostic is claimed.
      Left: rebuilt-compiler diagnostics/accounting reports and cache-reuse
      evidence beyond the existing per-pass memo.
      Dec 18 (a copy of build/wide12/fid-dev.exe, read and run): what exists
      is a step budget, g_ct_fuel in compiler/comptime_eval.fd: 100 million
      steps by default, FID_CT_FUEL=N. Past it an evaluation ends in
      "comptime evaluation ran past its fuel budget of N steps (FID_CT_FUEL
      raises it; compute less at compile time)", the same on three runs of
      test_comptime_basic.fd with FID_CT_FUEL=5 (exit 1). A step budget
      bounds time machine by machine the same, which a clock cannot. Still
      missing: a memory budget (the evaluator allocates through core's Vec
      and HashMap, 122 Vec::new sites, and counts no byte), a report of
      what a pass used, an error code on the message, and a result kept
      between builds (the memo lasts one pass).

- [~] OM202. PGO can select pass intensity (M).
      Today: profile data mainly affects order/layout, not how much optimization a function receives.
      Done when: hot functions receive deeper optimization and cold functions cheaper size-oriented treatment under a reproducible policy; profile corruption never changes semantics.
      Dec 25: `om202_pgo_policy_unit.fd` passes deterministic cold/warm/hot/
      very-hot policy, C/Wasm target limits, cold-ratio boundaries, negative
      inputs, i64-max counts and saturated weights through the public profile-
      loading/block-weight path as well as the arithmetic helpers. `pgo_cold_at_ratio` and
      `pgo_weight_at_ratio` avoid overflow; both the public block-weight path
      and native cold-block layout now use the shared arithmetic. Existing
      native gates pass 7/7 inline-profile and 18/18 block-profile checks.
      Left: rebuild a compiler containing the new arithmetic and run the
      corrupted-profile semantic differential through that integrated binary;
      the source unit and old-binary valid-profile gates are not that proof.

- [~] OM204. The self-host fixpoint includes optimized output (L).
      Today: fixpoint evidence concentrates on compiler correctness and does not necessarily exercise the final optimized pipeline equally.
      Done when: stage 2/stage 3 or an agreed artifact comparison covers the optimized pipeline; unavoidable nondeterminism is isolated and documented.
      Dec 26: `tests/tooling/om204-optimized-determinism-check.py` runs
      `dump-c --iropt` in independent processes and compares every artifact
      byte. `test_midend_inline2_limits.fd` (648177 bytes) and
      `test_midend_icf.fd` (632195 bytes) each produced two identical artifacts.
      Left: run an actual optimized self-host stage-2/stage-3 comparison and
      isolate any nondeterminism; two focused repeatability checks are not a
      compiler fixpoint.

## T. Semantic security, advanced analysis and end state (OM205–OM220)

Fides' differentiators are effects, capabilities, regions, constant-time/secret annotations and custom semantics. These goals make them optimization inputs rather than annotations that optimization must merely avoid breaking.

- [~] OM205. Purity inference is interprocedural and conservative-correct (M).
      Dec 24: `iro_effect_masks_in` now gives an instruction-free declaration
      every effect instead of mistaking its empty entry block for a pure body.
      New `iro_pure_fns` adds a deterministic least fixed point for motion
      purity over the existing transitive masks: direct generic instances and
      devirtualized closures propagate, while recursive SCCs, unknown/runtime
      targets, bodyless declarations and unresolved indirect/dynamic calls do
      not enter the guarded-call set. Panic remains distinct from quietness;
      each motion consumer keeps its own panic rule. The existing guarded-loop
      consumer now reads this stricter set. `om205_interprocedural_purity_unit.fd`
      passed determinism, transitive direct/generic/closure, read/write,
      absent-target, recursion, declaration, indirect/dynamic and panic cases;
      `check compiler/main.fd` passed. Left: exercise the strengthened facts
      through real C/native/Wasm loop-motion and removal matrices, and specify
      the remaining effect/reordering rules for unresolved dispatch.
      Today: effects are declared or approximated, but pure/impure knowledge is not fully exploited across calls.
      Done when: purity and effect summaries propagate through direct, generic and closure calls; pure operations can reorder/remove only under explicit effect rules; dynamic dispatch stays conservative.

- [~] OM206. Capability checks are eliminated after proof (M).
      Today: capability enforcement is necessary security machinery, but repeated checks can be redundant in a straight-line capability flow.
      Done when: dominance-based proof removes duplicate checks without moving capability acquisition or weakening revocation semantics; security tests include adversarial control flow.
      Dec 26: `compiler/opt_capability.fd` implements a forward CFG
      must-analysis: joins intersect facts, checks/acquires establish them for
      successors, and revocation, unknown calls and sandbox transitions
      invalidate them. `om206_209_210_218_219_optimizer_unit.fd` covers branch
      joins and loop back edges with revocation/calls/restoration and passes
      `run`, generated C/GCC, PE and `--nat` with `FID_VERIFY=1`. Left: connect
      the elimination plan to real capability-check IR and prove production
      security behavior; this isolated planner removes no runtime check yet.

- [~] OM208. Secret and zeroize values are optimization barriers by contract (M).
      Today: `@secret`, `@sensitive` and `@zeroize` exclude selected memory optimizations in scattered logic.
      Done when: one barrier model defines which copies, rematerializations, dead-store removals and register spills are legal; a validator rejects forbidden residual copies.
      Dec 25: `om207_transform_barrier_unit.fd` passes the shared secret/
      zeroize copy, rematerialization, dead-store and memory-rewrite policy;
      the optimization reference now records annotated caller/callee and
      wiped-frame spill boundaries. Left: implement and test the validator
      that rejects forbidden residual copies.

- [~] OM209. Concurrency effects bound reordering precisely (L).
      Today: spawn/task/shared-state behavior limits optimization conservatively, but not through one memory/model specification.
      Done when: Fides has a written concurrency memory model sufficient for compiler reordering; atomics, task spawn/join, shared ownership and effects map onto it; litmus tests exist.
      Dec 26: `compiler/opt_concurrency.fd` provides one executable adjacent-
      reorder policy for plain/relaxed/acquire/release/seq-cst events, conflicting
      locations, nonzero effects and spawn/join/shared-ownership barriers. The
      shared optimizer unit exercises that matrix on four backends; the existing
      memory-model reference supplies the happens-before contract. Left: route
      every reordering pass through the policy and add runtime concurrency
      litmus executions, rather than relying on the policy unit alone.

- [~] OM210. Async and task lowering exposes optimization structure (L).
      Today: task and async machinery uses runtime lookup, closures and heap state that obscure direct control flow.
      Done when: state-machine or explicit-frame lowering exposes local control/data flow where possible; dynamic lookup remains only for genuinely dynamic spawn-by-name cases.
      Dec 26: `compiler/opt_task.fd` classifies static versus genuinely dynamic
      entries and plans deterministic explicit-frame slots from suspension-point
      liveness, with alignment checks and reuse only for values never colive.
      The shared unit tests invalid entries/liveness, overlap and slot reuse on
      four backends. Left: make `Lowerer_spawn_call_ex` and the runtime ABI use
      direct entries and this frame plan; static spawns still carry runtime name
      lookup in production lowering.

- [~] OM211. Allocator observability is formally defined (M).
      Today: optimization must guess whether allocation order, reuse or failure can be observed by leak tools, statistics or custom allocators.
      Dec 24: named allocators have identity distinct from their names, live
      requested-byte accounting and defined null/foreign/repeated-free and
      zero/negative/failure behavior in the interpreter, C and native runtime
      paths. The memory-model documentation records synchronization and
      no-`p_free`-mixing limits. `om211_allocator_observability_unit.fd` (20
      calls) and `om211_allocator_native.fd` pass; optimizer-visible effect
      annotations are in place. Left: allocation-order/reuse transformation
      legality tests and the broader custom-allocator/backend gates.
      Done when: allocation operations carry observability/effect annotations; optimizing allocation order or reuse has precise legal conditions and tests for custom allocators.

- [~] OM212. Panic observability is formally defined (M).
      Today: line stores, frames, panic messages and abort behavior constrain optimization through accumulated special cases.
      Dec 24: `opt_barriers.fd` defines the shared full/compact/minimal policy;
      store motion and C trace emission consume it. The focused unit passes
      exact interpreter message/stack differentials for explicit panic,
      checked overflow and division around store motion. GCC-built C probes
      all exit 1 and retain `om212_contract.fd:21`; full includes the caller's
      line 40, compact retains frames without call-site rows, and minimal has
      no frames. Explicit C `Inst::Panic` now forwards its source line to
      `p_panic_ln`. Left: line/stack/output/termination differentials for
      every pass and relevant backend, plus the existing OM8 deviations.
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

- [~] OM215. Rewrite rules are mined from real missed optimizations (L).
      Today: rewrite rules are hand-authored from known algebraic shapes.
      Done when: corpus mining finds repeated missed expressions; proposed rules are validated by the solver and differential tests before being enabled.
      Dec 24: tests/tooling/om215-mine-gate.py turns residual-expression TSV
      into candidate rewrites, emits SMT-LIB obligations, exhaustively decides
      i8 proposals and runs generated Fides differential tests before accepting
      one. An observed `fid opt` corpus produced two validated proposals and
      rejected eight candidates; `(x & 3) & x = x & 3` and
      `(x & 7) & x = x & 7` are enabled at stable indexes 37/38 with an i8-only
      guard. tests/tooling/om215_mined_rules_unit.fd executed all 39 real rule
      self-tests and the real IR matcher: both nested rules fired and the i16
      guard did not. The self-test also covered i64 MIN and rejected an injected
      wrong rewrite. A full modified-source corpus-miner invocation was also
      attempted with rules 37/38 disabled; it timed out after 900 seconds in
      type checking and emitted no TSV, so it supplies no additional mining
      evidence. Left: a clean full-corpus run, wider-type execution proof and
      additional enabled rule families.

- [~] OM216. Egraph optimization is terminating and measurable (L).
      Today: equality saturation/rewrite machinery exists but requires careful ordering, cost and blow-up control.
      Done when: eclass extraction has a written cost model, node/fuel limits, deterministic output and proof that exported expressions obey panic/effect ordering.
      Dec 24: FID_EGRAPH_MAX_ROUNDS controls saturation (zero extracts the seed,
      values above eight clamp, negative restores the default), and the round
      ceiling participates in memoization. Extraction iterations and cap stops
      are counted in `egraph_stats` and FID_EGRAPH_STATS output; source comments
      specify cost, strict ties and finite-cost fallback.
      tests/tooling/om216-egraph-termination.py and the source/static portion of
      tests/tooling/egraph-cap-check.sh passed; `fid check compiler/egraph.fd`
      passed. Left: execute the optional native zero/one-round and statistics
      lanes, and prove exported panic/effect ordering.

- [~] OM217. Solver-proven rewrite coverage expands beyond arithmetic (M).
      Today: solver validation focuses on selected arithmetic/bit rules.
      Dec 24, XOR-complement batch: `compiler/rules.fd` appends
      `x ^ -1 = ~x` and `-1 ^ x = ~x` at stable rule indexes 27/28 for
      i8/i16/i32/i64/u64. `tests/midend/rules_bitnot.fd` covers both directions
      and the u8/u16/u32 non-firing guard: narrow unsigned all-ones masks are
      positive low-bit masks, not a whole-word -1. Modified source
      `test-rules --smt` printed 29 rules, 0 failed and wrote all 116 rule
      obligations; z3 5.5.0 proved all 129 available obligations unsat,
      including the eight new ones and 13 e-graph obligations. The command
      exited 127 during later e-graph generation, so this is focused proof
      evidence, not a clean full SMT gate. Directed interpreter output matched
      expected semantics. Source `opt` produced no IR (the verified attempt
      timed out and the retry exited 127), so firing assertions and modified
      source-backend validation remain unrun. No performance claim.
      Dec 24, all-ones/remainder/unsigned-comparison batch: stable indexes
      29-36 add `-1 & x = x`, both `x | -1 = -1` operand orders, `x % 1 = 0`
      and the four unsigned zero comparisons. The OR forms retain the narrow
      unsigned non-firing guard; the comparisons have an explicit RP_UNSIGNED
      precondition and unsigned SMT predicates. Modified-source `test-rules
      --smt` printed 37 rules, 0 failed and wrote 148 rule obligations. z3
      5.3.3 proved all 148 and all 13 generated e-graph obligations unsat
      (161/161). The interpreted wrapper stalled after generation and was
      stopped, so this is not a clean full-gate exit. Directed output matched
      exactly (28, 16 and 39 lines); the exhaustive narrow test passed every
      i8/u8/i16/u16 value. A combined modified-source mutation run of rule29
      through rule36 failed exactly those eight mutants and no earlier rule
      (exit 8: 37 rules, 8 failed). The focused modified-source Windows x64
      `opt` statistics run timed out after 1,200 seconds with empty IR and log
      files, so all-rule firing in that pipeline is not established; native/C
      backend execution remains unrun. Integer conversions and memory-offset
      arithmetic remain uncovered, and no performance claim is made.
      Done when: integer conversions, comparisons, memory-offset arithmetic and selected ownership-neutral rewrite rules have machine-checked proofs or documented counterexamples.

- [~] OM218. Speculative optimization uses guards deliberately (L).
      Today: devirtualization, type specialization and value specialization are mostly static-only.
      Done when: profile-directed speculative forms use explicit guards and fallback paths where semantics permit; guard cost and wrong-speculation behavior are measured.
      Dec 26: `compiler/opt_speculation.fd` represents distinct guard/fast/
      fallback/merge blocks, overflow-safe sample thresholds and saturating
      expected-cost accounting. Its execution model always returns the fallback
      value on a false guard and charges no guard when speculation is disabled.
      The shared unit covers all three speculation kinds' common contract,
      wrong guesses and overflow on four backends. Left: real profile-directed
      IR devirtualization/specialization and measured runtime guard/miss costs;
      the model is not a production speculative transform.

- [~] OM219. Cross-module optimization uses a stable Fides-IR interface (L).
      Today: whole-program optimization is easiest inside one compilation unit; packages and libraries can hide optimization facts.
      Done when: package artifacts carry enough typed IR/metadata for legal inlining, devirtualization and pruning without exposing unnecessary source; compatibility/versioning rules are defined.
      Dec 26: `compiler/opt_package.fd` implements deterministic length-prefixed
      typed package metadata, canonical integer/bool decoding, ABI/IR/format
      compatibility and explicit inline/devirtualize/prune legality. The shared
      unit roundtrips metadata, rejects every truncated prefix and trailing data,
      and tests version/type/visibility restrictions on four backends. Left:
      emit and consume these artifacts in the package loader and real optimizer;
      compatibility must also be checked against actual packaged typed IR.

- [>] OM220. Optimized Fides has public end-state evidence (L). → moved to end-roadmap.md (open; strict-end evidence), Dec 20 2026.

- [~] OM221. Migrate the remaining quadratic string builders to StringBuilder (L, quality).
      Today (Dec 21, 2026): scripts/stdlib-lint-gate.py baselines
      `fid lint --perf` at quadratic=925 (first sweep 1181; tranches
      banked: hc_chunked, json's three builders, datetime 45, graphql 49,
      and 96 across markdown/deep_link/sql_builder/yaml/xml/css/i18n).
      The CP9 check is self-accumulation-aware: it flags `x = x + ...`
      into a str-typed variable inside a loop — not fresh concats and not
      the `var addr: i64 = s + i` byte-access idiom. Worst clusters left:
      deep_link 23, the yaml parsers ~20, markdown's md_to_html 16,
      sql_build 14. Structural cases (reset-per-iteration buffers,
      post-loop reads like `str_len(out)`) need per-function design.
      Done when: the baseline's quadratic count is below 400 with the
      nightly gate green, every tranche banked via --update, and every
      touched module's tests pass on run and ccompile.
      Dec 26: html 20, csv 18, encoding 17 and url 17 quadratic warnings were
      migrated to `StringBuilder`, preserving CSV field resets/CRLF handling,
      URL decoder flushes and post-loop length behavior. The expanded
      `om221-builder-check.py` passes six modules (also deep_link and
      sql_builder) on `run`, Linux generated C/GCC, PE and `--nat` with
      `FID_VERIFY=1`; every selected module is lint-clean. Fresh full lint is
      quadratic=814, down 72 from 886. unused=131 remains above baseline 92;
      total=1240 is below the recorded total baseline 1285, but the gate is not
      green while the unused regression remains. No baseline was banked. Left:
      resolve the unused regression, remove at least 415 more quadratic warnings
      to reach the <400 goal and bank only a green nightly gate.

## Measurement table: the minimal hello executable (OM116, OM60)

`tests/tooling/om116-hello-size.sh` prints these rows. Each build
printed what `fid run` prints.

| date | host | build | bytes | output vs fid run | how |
|---|---|---|---|---|---|
| 2026-12-18 | Windows x64 | before | 396800 | same | FID_C_PRUNE=0 FID_C_RT_ROOTS=all FID_C_STR_ROOTS=all FID_C_WO_GLOBALS=0 fid ccompile |
| 2026-12-18 | Windows x64 | pruned | 166912 | same | fid ccompile |
| 2026-12-18 | Windows x64 | size | 112640 | same | fid ccompile --size |
| 2026-12-18 | Windows x64 | size-s | 112640 | same | fid ccompile --size, then strip |
| 2026-12-18 | Windows x64 | native | 221543 | same | fid emit |
| 2026-12-18 | x86_64-linux | before | 6911328 | same | FID_C_PRUNE=0 FID_C_RT_ROOTS=all FID_C_STR_ROOTS=all FID_C_WO_GLOBALS=0 fid ccompile |
| 2026-12-18 | x86_64-linux | pruned | 3568160 | same | fid ccompile |
| 2026-12-18 | x86_64-linux | size | 131592 | same | fid ccompile --size |
| 2026-12-18 | x86_64-linux | size-s | 131592 | same | fid ccompile --size, then wsl strip |
| 2026-12-18 | x86_64-linux | native | 424944 | same | fid emit --target x86_64-linux |

The Windows rows come from a copy of build/wide9/fid-dev.exe (Dec 18,
03:17, `fid 0.8.9+dev`); the Linux x86_64 ones from a copy of
build/wide12/fid-dev.exe (Dec 18, 10:24) with `TARGET=x86_64-linux`:
zig cc builds for that target on Windows, and WSL runs the executables
and strips the last row.

### A realistic program (OM117)

The same build, host and script for tests/opt/corpus/om2_medium.fd (word
frequencies: split, a HashMap, a Vec of records sorted by hand, formatted
output). Its generated C is 1,810,375 bytes before and 819,109 after.

| date | host | build | bytes | output vs fid run | how |
|---|---|---|---|---|---|
| 2026-12-18 | Windows x64 | before | 405504 | same | FID_C_PRUNE=0 FID_C_RT_ROOTS=all FID_C_STR_ROOTS=all FID_C_WO_GLOBALS=0 fid ccompile |
| 2026-12-18 | Windows x64 | pruned | 208896 | same | fid ccompile |
| 2026-12-18 | Windows x64 | size | 141824 | same | fid ccompile --size |
| 2026-12-18 | Windows x64 | size-s | 141824 | same | fid ccompile --size, then strip |
| 2026-12-18 | Windows x64 | native | 266332 | same | fid emit |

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

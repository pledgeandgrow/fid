# Optimisation Roadmap — only the code a program needs, and a real C mid-end — finished goals

> Archived Dec 4 2026 from [../optimisation-roadmap.md](../optimisation-roadmap.md): every finished (`[x]`) entry,
> unchanged, with its ID, under the headings it had there. Open and
> partly done goals stay in the live file. IDs cited in code, tests and
> scripts/ci-wiring-check.sh are found here.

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

## B. Precise reachability (OM11–OM20)

- [x] OM15. Builtin printing and collection dependencies are precise (S).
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
      Verified Dec 16 with the explicit x86_64-linux native build
      `build/goal-om15/fid-linux`: `om15-map-roots-check.sh` passed every
      negative/positive rooting and execution check, including map-free Vec
      construction/printing/pop, map use without printing, direct map printing,
      empty Vec<HashMap> pop and `FID_C_RT_ROOTS=all`; `check compiler/main.fd`
      and `om105-runtime-roots-check.sh` passed.

## D. Emit only reachable Fides IR (OM31–OM40)

- [x] OM39. Pruning has a safe fallback and useful diagnostics (S).
      Today: overly aggressive pruning is hard to debug because missing code
      appears as link errors, wrong zeros or absent runtime behavior.
      Progress Dec 1: FID_C_PRUNE=0, FID_C_REACH=0 and FID_LOWER_ALL=1 select whole-program emission, FID_C_PRUNE_DIAG=1 reports live totals, and reach environment is part of the IR cache key; fallback behavior is documented but not yet execution-tested.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): FID_C_PRUNE_DIAG=1 also lists each dropped function (`[c-prune] dropped: <name>`); FID_C_PRUNE_DROP=<name> forces one out of the live set, for testing the OM114 diagnostic; both in docs/verification/kill-switches.md.
      Done when: `--whole-program`/`FID_C_REACH=0` style fallback is
      documented and keyed into caches; verbose mode lists dropped symbols;
      internal missing-callee errors name the reachability edge that was
      expected.
      Verified Dec 16 with `build/goal-om15/fid-linux`:
      `om39-prune-diagnostics-check.sh` passed. The report now includes symbols
      removed by sharp reachability before lowering as well as backend-dropped
      symbols; both whole-program fallbacks restored the dead body, repeated
      served C was byte-identical, cache keys covered the switches, and the
      forced missing-callee error named caller, callee, edge and fallback.

## F. Portable linker dead stripping (OM51–OM60)

- [x] OM51. Linker garbage-collection capability is detected (S).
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
      Verified Dec 16 with `build/goal-om15/fid-linux`:
      `om51-linker-gc-check.sh` passed. A real cc build linked and ran with
      `--gc-sections`; recorded driver invocations verified Mach-O
      `-dead_strip`, WASI `--gc-sections` and Microsoft-linker `/OPT:REF`.
      GNU-PE and tcc received no unsupported flags and printed explicit notes;
      `FID_C_GC=0` was both honored and reported.

- [x] OM59. Cache and reproducibility keys include stripping decisions (S).
      Dec 4, second batch (written, not yet built or run): the ccompile artifact key holds `size=sections+gc` under `--size` (main.fd): `-ffunction-sections -fdata-sections` and cl's `/Gy /Gw` were in no key, so `--size --cc-opt 2` could reuse a plain `--cc-opt 2` binary. The stamp key already holds every argument, CC, FIDES_CFLAGS and the FC21 registry. Left: a cache check across the modes, and LTO/visibility flags once they exist.
      Today: incremental artifacts key on some flags already, but new section,
      GC, visibility and LTO flags can otherwise collide.
      Dec 6: om-c-prune-modes-check.sh now proves size/default isolation at the same explicit `--cc-opt 2`, byte-identical same-mode cache hits, and a correct return to the default artifact. The all-flags audit remains open.
      Done when: every flag affecting bytes or link behavior is in artifact
      keys; same-input/same-mode builds remain reproducible and different
      modes never reuse each other's artifacts.
      Verified Dec 16 with `build/goal-om15/fid-linux2`:
      `om59-artifact-key-check.sh` passed. The artifact key now explicitly
      includes C debug flags, linker debug flags, reproducibility and
      `SOURCE_DATE_EPOCH`, alongside the existing source hash, compiler,
      target, optimization, section/GC, link, CPU, unwind and limit keys.
      Same-mode builds were byte-identical and cache-reused; size/default,
      GC, user C flags, CPU, resource limits, debug, no-repro and epoch modes
      never reused one another's artifacts, and the default bytes were restored.

## G. Generate better C (OM61–OM70)

- [x] OM62. Redundant stores, reloads and initializations are eliminated (M).
      Done Dec 17: non-escaping scalar slots use typed C values; block-local value state removes redundant stores/reloads, liveness removes overwritten stores, and zero initialization is emitted only when a read needs it. Address-taken, owned, drop/zeroize, persistent and secret slots stay memory-based. `tests/tooling/om62-scalar-memory-check.py` passed with `build/goal-om15/fid-linux12`: five fixture/corpus programs produced identical normal and `-g` output. Since `-g` disables scalar promotion, it supplies the memory-based comparison; the gate counts only memset and typed pointer loads/stores in generated Fides functions, not whole-file debug overhead. Aggregate operations dropped 13,738 -> 3,881 (71.7%); the loop specifically lost loads/stores, the overwritten function retained none, and alias/zeroize functions retained theirs. `tests/leaks/deref_assign.fd`, `deref_assign_enum.fd` and `ownership.fd` all passed with every block freed. The gate is wired in main.yml selfhost and ci-wiring-check.sh.
      Today: values are often zeroed, stored and immediately reloaded even when
      dataflow already proves the value.
      Done when: lowering/codegen emits direct SSA-like C temporaries where
      valid; memory operations drop measurably on corpus programs with no
      aliasing or ownership regressions.

- [x] OM84. Internal symbols have internal linkage/visibility (M).
      Done Dec 17: `tests/tooling/om84-linkage-check.py` passed with
      `build/goal-om15/fid-linux12`. Its generated shared library gives the
      live helper, internal implementation and dynamic lookup table internal
      linkage, keeps the public wrapper exported, and omits a dead private
      function. `ctypes` resolved and called `om84_add(20, 21) == 42` but could
      not resolve `om84_helper`; `nm` confirmed that the global symbol table
      contains the export and no private fixture symbols. The observed global
      symbol-row count was 273. The gate is wired in main.yml selfhost and
      ci-wiring-check.sh.
      Today: generated functions and runtime helpers may be globally visible,
      inhibiting stripping and polluting library ABIs.
      Done when: non-exported definitions are `static` or hidden where legal;
      exported library functions remain visible; symbol counts and dynamic
      lookup behavior are tested.

## H. Cheap panic, trace and debug metadata (OM71–OM80)

- [x] OM73. Logical frame push/pop overhead is reduced (M).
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
      Verified Dec 17 with `build/goal-om77/fid-linux14`, after a clean full
      compiler type/borrow check. `om77-trace-inlining-check.py` confirmed that
      a quiet leaf has no logical frame under `-g`, a panicking function keeps
      its frame, and `FID_C_LINE_ALL=1` restores the quiet frame. Plain release
      output has no per-call logical-frame bookkeeping. All four CN73 programs
      passed under `-O2`, `-O3`, `-O0` and `-g`, including exact inline-leaf,
      caller and callback lines. The original CN73 C/C0/debug matrix also
      passed. The focused gate is wired into selfhost CI.

- [x] OM77. Trace correctness is independent of inlining choices (M).
      Today: logical frames were introduced because physical C frames are
      unreliable after optimization/inlining.
      Done when: inlining can increase without losing required logical frames;
      tests cover inlined leaf, cross-function panic, callback and optimized
      release modes.
      Verified Dec 17 with `build/goal-om77/fid-linux14`. Static trace rows now
      retain the source function of GCC/Clang cold panic partitions; the Vec
      bounds-failure row moves with its branch. Function-value targets and
      indirect-call dispatchers alone receive `P_NOINLINE`, while direct leaves
      remain inlineable, and trace-table GCC/Clang builds use
      `-fno-optimize-sibling-calls` so an indirect caller cannot disappear into
      a tail jump. The gate passed all 20 trace runs, exact callback/apply/main
      frames, boundary attributes and direct-leaf eligibility. Its previous-
      compiler control failed only the four intended callback/boundary checks.
      The original CN73 C matrix and FC58's ccompile/build-`--via-c` driver
      check passed. GCC was the local C compiler; the CI gate selects `zig cc`.

- [x] OM78. Profiling anchors and lookup tables are conditional (S).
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
      Verified Dec 16 with `build/goal-om15/fid-linux`:
      `om78-profile-metadata-check.sh` passed. Plain C omitted the sampler and
      retained the attach/panic tables; `--profile` emitted and started it;
      the kill switch restored it. Conditional emission reduced generated C
      from 622,586 to 618,918 bytes with identical linked size and output.
      A real `profile --pid` attach named both service functions and detached
      without stopping the service.

## I. User controls and toolchain integration (OM81–OM90)

- [x] OM83. LTO is supported where beneficial (M).
      Today: single-translation-unit builds already see everything, but
      incremental/unit builds compile separate objects and cannot optimize
      across them.
      Done when: supported toolchains can use LTO for unit builds; compile-time,
      memory, size and runtime are measured; unsupported combinations fall
      back safely.
      Verified Dec 17 with `build/goal-om83/fid-linux15`, built after a clean
      full compiler type/borrow check. `ccompile --inc --lto` now adds `-flto`
      to GCC/Clang/`zig cc` unit compilation and final linking; the flags are
      part of both object-cache keys. TCC prints a diagnostic and performs a
      safe ordinary unit build. `om83-lto-units-check.py` passed normal IR-unit
      builds, exact `42` output, plain/LTO cache separation, byte-identical
      restored plain objects, warm reuse and the TCC fallback. Its repeatable
      `om83-lto-bench.py` cross-unit benchmark (20,000,000 iterations, seven
      alternating runtime samples, GCC) measured plain versus LTO as follows:
      cold build 9.153 versus 7.280 seconds; peak RSS 150.9 versus 96.7 MiB;
      executable 398,992 versus 381,656 bytes; median runtime 68.563 versus
      60.459 ms. Thus this sample ran 1.134x as fast and was 4.3% smaller, with
      lower measured build time and memory; these are local measurements, not
      a guaranteed improvement for every program.
      The validation also fixed a pre-existing incremental-linkage bug:
      ordinary functions must have external linkage across generated C units,
      while deliberate generic copies remain `static`. The comprehensive
      `inc-ir-units-check.sh`, all 20 OM73/OM77 trace cases and the strengthened
      FC58 driver gate passed. The focused gate is wired into selfhost CI.

## K. Pruning validation and hardening (OM101–OM120)

- [x] OM102. Strict prototype compilation is gated (S).
      Today: the first pruned hello failed the C compile with implicit declarations
      of `Vec_remove`, `Vec_reverse` and `Vec_truncate`; strictness is currently
      whatever zig cc happens to enforce.
      Done when: corpus generated C compiles with `-Werror=implicit-function-declaration`
      (and `-Wmissing-prototypes` where applicable) in a scripted check on Windows
      and Linux; a failure names the missing symbol and the edge that should have
      kept it.
      Dec 4: `tests/tooling/om102-strict-proto-check.sh` generates the C of every
      OM2 corpus program per target (`fid dump-c --target x86_64-windows` /
      `x86_64-linux`) and compiles it with zig cc under
      `-Werror=implicit-function-declaration -Wmissing-prototypes` — zig ships
      both targets' headers on every host, so the one script is the check on
      Windows and on Linux. First run (`FID=build/om5/fid-om5.exe`): PASS, 34 of
      34 target compiles with zero implicit declarations; the missing-prototype
      warning count is reported per program (27–28, all runtime helpers of the
      single-file amalgamation, so the warning stays non-fatal as the roadmap
      words it). A failure names the missing symbol read from clang's error and
      the edge that should have kept it (the generated-C function whose body
      calls it).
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

- [x] OM105. Runtime-required symbols are audited automatically (M).
      Today: `cg_runtime_root` is a hand-maintained list; the handwritten runtime
      and generated dispatch reference Fides functions that have no ordinary IR
      call edge. The checker initially found the missing `Vec_sort` root.
      Done when: a script extracts every Fides-level symbol the handwritten runtime
      and generated dispatch can call, compares it with the effective roots, and
      CI fails on any gap; adding a runtime helper cannot silently drop a symbol
      again.
      Verified Dec 16: `tests/tooling/om105-runtime-roots-check.sh` audits all
      literal core-function calls in generated C against `cg_runtime_root` (12
      call sites' names), verifies that CallPtr candidates are restricted to
      `cg_is_live`, and verifies the DynCall reachability edges and emission
      predicate for generated `<Type>_<method>` calls. Its `SELFTEST=1` mode
      proved that removing `Vec_sort` from the roots or removing the CallPtr
      liveness guard is fatal. Both normal and self-test runs passed, and
      `scripts/ci-wiring-check.sh` passed with the normal gate and self-test
      wired into `.github/workflows/main.yml`'s tree-only `gates` job.


- [x] OM107. Extern interface types are precise (M).
      Today: one live extern declaration keeps every struct layout in the module
      because AST types are not translated into IR-level struct usage.
      Done when: extern parameter/return types are mapped to exact struct layouts,
      the keep-all fallback is removed, FFI struct-by-value tests pass, and a
      negative test proves an unrelated layout is absent.
      Verified Dec 17 with `build/goal-om83/fid-linux15`. Live extern declarations
      now resolve their lowered IR signatures and root only struct types in their
      parameters and return values; the nested-field closure runs afterward.
      The old keep-all-structs fallback is removed. `om107-extern-layouts-check.py`
      passed with a real GCC static library: a by-value `Pair` parameter and result
      retained `Pair`, omitted unrelated `UnusedLayout`, preserved both C adapter
      shapes, and printed `42` and `82` in both single-unit and incremental modes.
      The previous compiler failed the intended negative control by retaining the
      unrelated layout. The comprehensive incremental regression and OM77/FC58
      gates also passed. The focused gate is wired into selfhost CI.


- [x] OM109. Dead initializers do not root functions (S).
      Today: every global initializer is scanned for name edges before liveness,
      so a string in an unused global's initializer can keep a function alive.
      Done when: only initializers of globals that survive (or are observable)
      contribute edges; a negative test proves the dead-initializer case; dynamic
      lookup tests still pass.
      Verified Dec 17 with `build/goal-om109/fid-linux16`, built after a clean
      full compiler type/borrow check. The C live graph roots observable global
      initializers immediately and follows a literal initializer's edges only
      when live code takes that global's address. `om109-dead-init-check.py`
      passed: a function named only by a dead global is absent, live and
      observable globals retain theirs, and `FID_C_INIT_ROOTS=all` restores all
      edges. Runtime-computed names execute correctly under
      `FID_C_REGISTER_ALL=1`; the current spawn/function-value/trait-object
      program prints `spawned 42`, `twice 14`, `area 12` and `done`.
      The full `om9-dynamic-reach-check.sh` suite passed with zero failures,
      including callbacks, exports, interrupts, late string lookup and the
      runtime-name fallback. Its stale pre-`cap` trait fixture was updated, and
      the native interpreter's task-order diagnostic is excluded through its
      documented quiet switch rather than treated as program output.
      Validation also fixed the register-all escape hatch: C lowering now keeps
      every function when it is selected, instead of letting reachability remove
      targets before C registration, and the switch participates in the IR cache
      key. The previous compiler failed the focused gate at exactly this step.
      All eight OM112 repeated-compilation requests remained byte-identical to
      fresh processes, and the comprehensive incremental-unit gate passed. The
      focused gate is wired into selfhost CI.


- [x] OM111. Unused link libraries are pruned with the same liveness graph (S).
      Today: `cg_unused_link_libs` scans every lowered function's calls instead
      of consuming the emission graph's extern set, duplicating traversal and
      risking disagreement about which external libraries the emitted C needs.
      Done when: the link-library decision consumes the shared extern liveness
      set; used libraries remain, unused libraries disappear, and both fallback
      modes preserve the behavior required by their contracts.
      Verified Dec 17 with `build/goal-om109/fid-linux16`: the implementation
      uses `g_cg_live_externs` directly and has no duplicate `cg_ul_push`
      traversal. `om111-link-libs-check.py` passed with fictitious used and dead
      libraries: normal pruning retains only the used library,
      `FID_C_PRUNE=0` retains only the used lowered function's library, and
      `FID_C_REGISTER_ALL=1` retains and links both functions and libraries.
      The broad pruning harness's fallback expectation was corrected because
      disabling C pruning cannot restore a function already removed during
      lowering. Both OM111 assertions in that broader harness passed; its
      unrelated pre-existing OM38 no-main case remains a failure. The focused
      gate is wired into selfhost CI.


- [x] OM112. Repeated compilation in one process is correct (S).
      Progress Dec 6 (run with build/ci-audit/fid-final-windows-c/fid.exe under Git Bash): om112-serve-repeat-check.sh exits 1 — requests 0, 2, 3, 6 are byte-identical to fresh processes, but all three program-b requests (1, 4, 7) wrote no C even from a fresh ccompile in this environment, and served request 5 (a plain) differs from the fresh process's C only in the panic file-table order (__p_ff1/__p_ff2 swapped: "c.fd" before vs after "stdlib/core.fd"). Gap: the file-table order still depends on serve state (log build/om10/om112.log).
      Today: `g_cg_live` and the ancillary sets are global mutable state; `fid serve`
      and the LSP compile many programs in one process.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): `cg_reset_state()` (codegen_c.fd) empties the live sets and resets register-all, `--size`, the OM47/OM48 flags, the OM114 message and the extern function-parameter casts (g_c_ext_fn_params, which grew across requests before); main.fd `serve_reset_backend_state` calls it, and `iro_set_keep_dbg_slots(false)` (OM134's `-g` switch). With pruning off the live sets are now computed rather than left from the request before. tests/tooling/om112-serve-repeat-check.sh: one `fid serve` builds three programs (dead code, a trait object, a spawn by name) eight times with and without `--size`, and each request's C must equal a fresh `fid ccompile`'s byte for byte.
      Done when: a test compiles alternating pruning/fallback/different programs
      repeatedly in one process and the generated outputs are byte-identical to
      fresh-process outputs; no state leaks across compilations.
      Verified Dec 16 with `build/goal-om15/fid-linux2`:
      `om112-serve-repeat-check.sh` passed all eight alternating requests
      byte-for-byte against fresh processes, covering dead code, trait objects,
      spawn-by-name, pruning and `--size`. Incremental cache entries now snapshot
      and restore each function's effective source path, so cached `main` no
      longer retains the preceding program's filename; dead-code pruning and
      size-mode state isolation also passed.


## L. Mid-end architecture and correctness (OM121–OM132)

- [x] OM121. Pass pipelines are declarative and inspectable (S).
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
      Verified Dec 16 with the x86_64-linux native build
      `build/goal-om15/fid-linux3`: the focused and default
      `om121-pipeline-check.py` gates passed on `fold.fd`, `dce.fd`,
      `devirt.fd` and `dse.fd`. Each reported 33 passes in stable first-run
      order, byte-for-byte equal to the unique pass sequence observed under
      `FID_IROPT_STATS=order`; disabling `fold,dce` changed both views alike.
      Native, PE, C and Wasm descriptions reported their own ordered stages,
      scopes, repetitions and enabled rules/e-graph families, including C ABI
      preservation, Wasm overrides and inactive C. Invalid names were rejected.
      The full compiler type/borrow check, `run-cli-check.sh`,
      `doc-cli-check.sh` and native `fold.fd` output comparison also passed.


- [x] OM122. Every pass has an input/output invariant contract (M).
      Today: individual passes document local intent, but SSA form, block parameters, memory representation and terminator validity are not uniform contracts.
      Done when: each pass declares required and preserved invariants; a debug pipeline validates them at pass boundaries; violations name the pass and invariant.
      Verified Dec 16 with `build/goal-om15/fid-linux8`: every native, PE,
      C and Wasm `pipeline-pass` and `pipeline-midend` row declares equal
      required/preserved invariants appropriate to its module/function scope.
      The contracts name only verifier-backed rules: values, CFG, terminators,
      memory types and, at module scope, call arity. `FID_VERIFY=each` now
      checks the pipeline input as well as pass outputs; diagnostics classify
      every structural verifier error by invariant and retain the pass name.
      `om122-contract-check.py` passed all four backend reports, clean boundary
      verification and injected-fault naming. The strengthened FC24 injection
      gate passed for `midend` and `fold`, including inertness without `each`.
      OM121 pipeline/execution and OM125 effectiveness regressions passed;
      fold/devirt optimized IR was unchanged from `fid-linux7`, and a native
      `FID_VERIFY=1` hello build ran successfully. The gate is wired into
      selfhost CI and its wiring assertion passes.


- [x] OM125. Pass effectiveness is measured per pass (S).
      Dec 4, second batch (written, not yet built or run): under FID_IROPT_STATS=1 each per-function pass's line also gives the instructions it removed and added over the functions it changed ("iropt: pass gvn: 12 ms (840 calls, -3120 +410 instructions)"; iropt.fd `iro_pass_delta`). Left: module-level passes (inline, spec, ...) and peak memory.
      Today: `FID_IROPT_STATS` counts some activity, but there is no standard cost/benefit report.
      Done when: each pass reports instructions removed, instructions added, compile time and peak memory; the report is stable enough for CI regression comparisons.
      Verified Dec 16 with the x86_64-linux native build
      `build/goal-om15/fid-linux4`: ordinary, hand-timed function passes and
      module passes share instruction sampling. Every row reports net
      removed/added instructions, compile time and `peak-rss`, the greatest OS
      resident size sampled at that pass's entry/exit boundaries (`-1` means
      unavailable), rather than misattributing a whole-process peak to one pass.
      `om125-pass-effectiveness-check.py` passed on `fold.fd` and `devirt.fd`:
      33 complete rows each, deterministic order/calls/deltas and unchanged
      optimized IR; the module-level `spec` row reported its real +42 net delta.
      The full compiler type/borrow check passed. The selected `dce` pass
      on/off suite passed on `fold.fd`, `dce.fd` and `devirt.fd` (3 same, 0
      failures), and native `fold.fd` passed with IR verification and its
      expected 12-line output.

- [x] OM128. Generic instances keep useful optimization provenance (M).
      Today: monomorphized functions carry little information about the source generic, type arguments and duplication cost.
      Done when: instances record provenance without affecting correctness; reports can group optimization and size cost by generic origin; dead-instance tests remain green.
      Verified Dec 17 with `build/goal-om15/fid-linux9`, built after a clean
      full compiler type/borrow check. Monomorphization attaches the requested
      generic origin and source-ordered type arguments to each instance;
      lowering, translation-validation snapshots, IR serialization and the
      optimizer memo hash preserve them. Function and method specializations
      retain the original request rather than the specialized body's name.
      `fid opt --generics` reports per-instance and per-origin before/after IR
      instruction counts, deltas, instance counts and pruned state on stderr;
      stdout is unchanged. `om128-generic-provenance-check.py` passed live,
      specialized, method and pruned instances, exact group accounting, default
      pipeline inertness, translation validation, and cold/warm lowered-IR and
      optimizer caches with warm memo verification. Six generic/specialization
      programs, including separate-copy conformance and the dead-instance
      fixture, passed interpreter and `FID_VERIFY=1` native execution. OM121,
      OM122, OM125 and FC24 regressions passed; fold/devirt optimized IR is
      byte-identical to `fid-linux8`. The focused gate is wired into selfhost CI.


## R. Native-backend parity and shared lowering (OM187–OM194)

- [x] OM188. C/native optimization parity is reported automatically (S).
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
      Verified Dec 16 with `build/goal-om15/fid-linux5`, built after a clean
      full compiler type/borrow check. `fid opt` now selects native, PE, C or
      Wasm through their real entry points; invalid names are rejected. Default
      native and PE output is byte-identical to the previous compiler. The
      reporter compares equivalent `opt` modules with envtrim disabled on both
      paths, pass activity and OM125 instruction deltas, exact normalized IR,
      per-function operation counts and missing-function populations. Final
      linked-image instruction counts remain separate because C and native
      runtimes differ. Focused fold/devirt and the full 34-program corpus passed
      `--check`: 0 differences, 0 unexplained, 0 build/disassembly failures;
      every whole module compared equal. `om121-pipeline-check.py`,
      `run-cli-check.sh`, `doc-cli-check.sh`, the 149-flag table check and the
      reporter's parser/malformed-IR self-tests also passed.


## T. Source-level optimization diagnostics (OM213–OM214)

- [x] OM214. The compiler warns about optimization pessimizations it cannot fix (S).
      Today: users receive little feedback when source shape defeats ownership,
      inlining or region optimization.
      Done when: opt-in diagnostics identify common pessimizations with suggested
      source changes; no diagnostic fires on the standard library or compiler
      without triage.
      Verified Dec 16 with `build/goal-om15/fid-linux7`, built after a clean full
      `check compiler/main.fd`. `fid lint --perf` now reports assignment to a
      by-value `str` parameter, explicit whole-value copies of by-value
      `str`/`Vec`/`HashMap` parameters, and `clone()` in a loop, each with a Fix
      line. Direct by-value Vec/HashMap mutation is rejected by E079; the valid
      expensive idiom is `var local = parameter` followed by mutation. A known
      non-owned destination, such as core's raw `i64` Vec word, is excluded.
      `tests/tooling/om214-perf-lint-check.py` passed all positive, negative and
      opt-in cases and is wired into CI's selfhost job. The final scan covered
      all 531 top-level compiler/stdlib files: 256 warnings were individually
      classified in `tests/tooling/om214-triage.md` (209 mutable owned copies,
      12 ownership rebinding helpers, 26 loop clones and 9 read-only cases), with
      no suppressions. The report also records 14 unrelated standalone-file lint
      failures rather than presenting those files as clean.

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## E. Split the C runtime by feature (OM41–OM50)

- [x] OM41. The handwritten runtime is inventoried (S).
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
      Dec 18: `python tests/tooling/om41-runtime-inventory.py --check` on the
      current tree: PASS, every runtime function has a feature. The inventory
      lists 581 functions, 157 variables, about 305,703 bytes of C, each with
      its feature, bytes, generator condition, guards, whether code outside
      the runtime calls it and the features it calls. [x]. The feature graph
      stays by name prefix; OM14 is the precise one.

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## F. Portable linker dead stripping (OM51–OM60)

- [x] OM58. The driver has a clear stripping policy (S).
      Dec 4, third batch (written, not yet built or run): `--size` also strips
      the symbol table (`-s`) on gcc/clang (not Mach-O) unless `-g` or
      `--debug`; panic traces name functions from __p_fns, not symbols. Left:
      the policy written down for default, `--debug`, `--release`, `--size`.
      Today: optimization level, debug mode, size mode and stripping are
      independent ad-hoc choices.
      Done when: default, `--debug`, `--release` and `--size` document whether
      sectioning, GC and symbol stripping apply; user `FIDES_CFLAGS` can
      override without cache confusion.
      Dec 18: the policy is written down: docs/reference/optimization.md,
      section 4, "Linker GC and symbols, per mode" (default, `--debug`,
      `--release`, `--size`: sections and linker GC, symbol table; where it
      pays; `FID_C_GC=0`; `-v`), and `FIDES_CFLAGS` as the driver has it
      (compiler/main.fd: first on the command line of a whole-program build and
      in the key of the artifact a later build reuses; not applied to the units
      of `ccompile --inc`, which the page says). scripts/guide-check.py on the
      page: PASS. [x].

## I. User controls and toolchain integration (OM81–OM90)

- [x] OM90. Users can understand and control the tradeoff (S).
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
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): `python scripts/guide-check.py --fid <fid> --guide
      docs/reference/optimization.md`: PASS (FID_HOME must name the repository
      root when the compiler is not in release/). The page no longer calls
      OM75 and OM76 "not built": `--panic compact|minimal` and the smaller line
      table of `--size` are in the compiler, without mode tests (OM75).
      Section 4 has the measured hello sizes (Windows x64, `zig cc`: 396,800
      before, 166,912 default, 112,640 `--size`, 221,543 `fid emit`).
      scripts/docs-check.py: clean. [x].

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## K. Pruning validation and hardening (OM101–OM120)

- [x] OM101. A low-memory validation compiler path exists (S).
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
      Dec 18: the 16 GB runner half has its run. The weekly workflow's
      native-fixpoint job (scripts/native-fixpoint.sh: stage 2 is
      `fid emit compiler/main.fd`, stage 3 the same by stage 2, and the two
      must be equal byte for byte) passed on run 48995222855 (Dec 12, ef0cc974):
      ubuntu-latest with the linux backend (40 min), windows-latest with pe
      (44 min) and windows-latest with nat (49 min); those runners have 16 GB.
      With the Dec 4 run on this machine (AGENTS.md: about 5.4 GiB of commit,
      499 s), the command is written down and has run end to end on both. [x].
      The run of Dec 5 (47505864514) failed early in all three lanes.

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## A. Measurement, correctness and budgets (OM1–OM10)

- [x] OM4. Byte attribution identifies the top offenders (S).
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
      Dec 18: the size workflow has run in CI, green twice: size.yml, run
      50175848893 (Dec 17, 7ecb4894) and 49312298448 (Dec 14, becefc4c). The
      artifact of the first (size-50175848893) holds sizes.tsv, summary.md and
      98 reports of the OM2 corpus on Linux x86_64 that classify the bytes as
      user, stdlib, runtime, panic/trace and crt. [x].
- [x] OM6. A size budget gate exists (S).
      Dec 4: scripts/size/budget-check.sh with tests/opt/size-budget.txt (75 dated lines; fails over +2%, UPDATE=1 needs a REASON); a simulated +2.5% fails it. size.yml gates elf and wasm. Left: a CI run (the budgets were measured on Windows; elf sizes vary by 80 bytes between runs).
      Today: nothing rejected the roughly 167 KB CN73 suite-hello growth.
      Done when: CI builds the OM2 corpus in the default optimized mode,
      records exact sizes, and fails on a regression over 2% unless the entry
      and budget file carry a dated justification.
      Dec 18: the CI run it waited for: size.yml passed its budget check on
      elf and wasm on Dec 14 (run 49312298448) and on Dec 17 (run 50175848893,
      7ecb4894). [x].

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## K. Pruning validation and hardening (OM101–OM120)

- [x] OM117. Medium-program reduction is measured (M).
      Today: only minimal hello is measured; OM40 demands at least 30% on a realistic
      program.
      Done when: a chosen realistic program (a compiler subsystem test or an example
      using collections, strings and I/O) has before/after generated-C and binary
      measurements in this file, meeting or explaining the 30% target.
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree, `zig cc`, Windows x64): the chosen program is
      tests/opt/corpus/om2_medium.fd (word frequencies: split, a HashMap, a
      Vec of records sorted by hand, formatted output), measured with
      `SRC=... tests/tooling/om116-hello-size.sh`. Generated C: 1,810,375
      bytes before, 819,109 after (45% smaller). Executable: 405,504 before,
      208,896 by default (48% smaller), 141,824 with `--size` (65% smaller),
      266,332 through `fid emit`; each prints what `fid run` prints. The rows
      are in the measurement table at the end of this file. [x].

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## H. Cheap panic, trace and debug metadata (OM71–OM80)

- [x] OM72. Line state is updated only where observation is possible (M).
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
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): tests/tooling/cn73-panic-place-check.sh with BACKENDS=cg: 20
      of 20 ok (message, place and frame lines exact under -g). Line stores
      in the kept C of `ccompile -g`: div 1,915 against 2,359 with
      FID_C_LINE_ALL=1 (444 fewer), hello 1,829 against 2,262 (433 fewer);
      each store sits right before a call, a print or another observable
      instruction. [x].
- [x] OM75. Panic detail modes are explicit (M).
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
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): tests/tooling/om75-panic-modes-check.sh, `fid ccompile`
      throughout: 29 checks, 0 failed. full keeps every frame with its
      call-site row (asserted with `--cc-opt 0`: at -O2 zig inlines the small
      frames into main, CN73's lane), compact keeps function and file with no
      line, minimal prints the message and its line and no stack trace, no
      flag is byte-identical to `--panic full`, and an unknown mode is refused
      and builds nothing. The modes are documented in
      docs/reference/optimization.md, section 3. [x].

## Q. Runtime fast paths and fixed overhead (OM179–OM186)

- [x] OM183. Trace frames avoid repeated dynamic initialization (M).
      Dec 4, fifth batch (written, not yet built or run): under -g a
      function's name and file are one `static const __p_trace_desc` per
      function and a trace frame holds a pointer to it, the parent and the
      line (codegen_c.fd; `__p_trace_push(&__p_tf, &__p_td)`, readers through
      `P_TF_NAME`/`P_TF_FILE`): one store fewer per call. Left: per-line
      stores, the recursive, threaded and panic trace tests.
      Today: logical frames perform per-entry setup and per-line stores even when static information dominates.
      Done when: immutable frame components are static or table-driven; dynamic state is minimal; recursive, threaded and panic cases keep exact traces.
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): under -g each traced function is one `static const
      __p_trace_desc __p_td` and one `__p_trace_push(&__p_tf, &__p_td)`
      (div's C: 119 of each; the frame holds the parent, the descriptor and
      the line). cn73-panic-place-check.sh: 20 of 20 (panic traces exact). A
      401-deep recursion prints `down at ...:5 (401 times)` and main at its
      call line; a task panic prints its frame at its line and `task chain:
      b <- a <- main`; test_task_chain_fail.fd passes on run, ccompile and
      emit. [x].

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## B. Precise reachability (OM11–OM20)

- [x] OM16. Spawn-by-name analysis is explicit (M).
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
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): tests/tooling/om16-string-roots-check.sh: 19 checks, 0 failed.
      A constant name roots nothing without a live lookup and roots its
      function with one (also when the string is seen first); a name
      concatenated from constant parts is not provable (absent even under
      FID_C_STR_ROOTS=all) and takes the documented FID_C_REGISTER_ALL=1
      fallback (kept, registered, right output); an extern "C" name in a
      string keeps the extern declaration while an unmentioned extern is
      pruned; a name built from run-time data takes the same fallback. With
      FID_C_STR_ROOTS=all one check fails, as it should. [x].

## D. Emit only reachable Fides IR (OM31–OM40)

- [x] OM33. Dead globals and initialization work are pruned (M).
      Today: global initialization can retain values, functions and runtime
      support even when the globals themselves are unread.
      Progress Dec 1: literal-initialized globals unmentioned by live instructions or inline assembly are omitted, with complex initializers conservatively retained as potentially observable; write-only global analysis is still incomplete.
      Done when: unread mutable/immutable globals and their initializer edges
      are omitted unless observable; initialization order and side effects are
      preserved by construction and tests.
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): tests/tooling/om33-dead-globals-check.sh: 21 checks, 0 failed.
      Unread literal globals (immutable and mutable) and unread
      only-allocating ones (HashMap, Vec) leave the C with their initializer
      edges (HashMap_new goes with the unread map); observable initializers
      (I/O, calls of program functions) stay with their callees;
      initialization order is source order before main and the C build
      prints what `fid run` prints; FID_C_PRUNE=0 and FID_LOWER_ALL=1
      restore the omitted globals and edges (5 checks fail with
      FID_C_PRUNE=0, as they should). A global that inline assembly or a
      Persist load names stays, as observable. [x].

## K. Pruning validation and hardening (OM101–OM120)

- [x] OM106. Write-only globals are eliminated precisely (M).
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
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): tests/tooling/om106-write-only-globals-check.sh: 15 checks, 0
      failed (4 with FID_C_WO_GLOBALS=0, as they should). Store-only i64, f64
      and bool globals leave the C (each store becomes an "OM106: ... is
      never read" comment); read, heap-typed and initializer-named globals
      stay. Heap-typed globals: cg_om106_compute eliminates scalar types
      only, so a str, Vec, HashMap or Box global stays in the C untouched,
      its stores, drop and leak semantics as they were. With `-g` the global
      stays too: `ccompile -g` of a store-only global keeps its definition,
      the plain build has none. [x].
- [x] OM115. Pruning composes with the future C mid-end (M).
      Today: OM31 speaks of the "post-mid-end live set" but no mid-end runs on the
      C path yet; when OM21–OM30 land the ordering question reopens.
      Done when: with the C mid-end enabled, liveness is computed after the final
      mid-end pipeline, pre- and post-mid-end pruning are both tested, and no test
      shows a function optimized away yet still emitted or vice versa.
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): tests/tooling/om115-c-iropt-prune-check.sh: 15 checks, 0
      failed. Pre- and post-mid-end pruning both hold (FID_C_IROPT=1 and
      dump-c --iropt): a dead function is out in both modes, and a helper
      whose only call the mid-end removes (inline, dce) is out too, with no
      dangling reference; hello keeps main in both modes, and `fid run` and
      the three C builds agree. Negative: FID_IROPT_OFF=inline,dce,
      quietcall,inline2 fails 3 checks, FID_C_REACH=0 the pre-mid-end one.
      [x].

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## D. Emit only reachable Fides IR (OM31–OM40)

- [x] OM31. Unreachable function definitions are omitted (M).
      Today: `cg_compute_live` computes a live set, but every lowered function
      is still emitted.
      Progress Dec 1: unreachable definitions are now skipped from the post-lowered C live graph; a validation compiler was typechecked but the final native rebuild hit machine memory pressure, so the negative/fallback harness is not yet green.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): the forced dynamic-registration mode: FID_C_REGISTER_ALL=1 keeps every function and registers it (`cg_compute_live` sets `g_c_register_all`); tests/tooling/om-c-prune-modes-check.sh checks that a never-called function is absent by default and kept and registered under it.
      Done when: definitions not in the correct post-mid-end live set are not
      emitted in executable mode; a negative symbol test proves absence and a
      forced dynamic-registration mode retains them.
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): its checks in tests/tooling/om-c-prune-modes-check.sh pass (24
      ok; the 3 failures are OM38's): FID_C_REGISTER_ALL=1 keeps and
      registers a dead function, FID_C_PRUNE_DIAG=1 lists the dropped symbols,
      and hello's C is 619,313 bytes pruned against 1,771,700 whole. Not seen
      in the script: a symbol test that proves a dead definition is absent
      from the executable.
      Dec 18 (a copy of build/wide12/fid-dev.exe, built 10:24 from the
      working tree): tests/tooling/om31-dead-symbol-check.sh: 4 ok, 0 failed
      (2 fail with FID_LOWER_ALL=1, as they should). The C of a program with
      a live recursive function and a dead one defines the live function and
      never names the dead one; llvm-nm on the executable of the same program
      built for x86_64-linux (zig cc's PE has no symbol table to read) shows
      the live symbol present and the dead one absent; FID_C_REGISTER_ALL=1
      keeps the dead function in the C, registers it, and both symbols are in
      the executable. A program's own dead function is left out at lowering
      (reach.fd), so FID_C_PRUNE=0 alone does not bring it back. [x].

## E. Split the C runtime by feature (OM41–OM50)

- [x] OM48. Profiling and introspection are conditional (S).
      Today: profiling anchors, function tables and lookup machinery can be
      present even when no profiling or reflection is requested.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): under `--size`, when no live code calls `p_prof_*`, the `__p_prof_anchor` (attach profiler) and the FID_PROF sampler are left out: `p_prof_start` gives -1, the rest 0 (`cg_size_drops_prof`); a program that calls `p_prof_*` keeps both. Default builds are unchanged, so `fid prof attach` still works there.
      Done when: profiling/introspection data is emitted only when enabled or
      observably used, while panic metadata required by default remains small
      and correct.
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): its two checks in tests/tooling/om-c-prune-modes-check.sh pass:
      under `--size` the C has no profiler anchor or FID_PROF sampler, and a
      program that calls p_prof_* keeps the sampler. Left: the byte
      measurement of what `--size` saves here, and its doc row.
      Dec 18 (the same copy): tests/tooling/om48-size-bytes-check.sh: 9 ok,
      0 failed (3 fail with FID_C_PRUNE=0, as they should). Under `--size` a
      program that calls no p_prof_* has no attach anchor and no FID_PROF
      sampler in its C: 596,103 bytes against 619,196, and a 112,640-byte
      executable against 167,424. A program that calls p_prof_start and
      p_prof_stop keeps both: 607,513 bytes of C and a 116,224-byte
      executable; both `--size` executables run. The cut leaves the default
      mode's panic metadata as it was (tests/tooling/om8-panic-modes-check.sh
      is OM8's). The row is in docs/reference/optimization.md, section 4. [x].
- [x] OM50. Runtime splitting is validated feature by feature (M).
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
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): om50-feature-gate-check.py PASS (10 flags, no use outside a
      gate). The 17 OM2 feature tests pass on ccompile and on emit with
      pruning on. FID_C_PRUNE_DROP=<name> refuses at generation time, naming
      the callee, the caller, the edge kind and FID_C_PRUNE=0. Left: a check
      of the detection side for the flags no OM2 test switches on (json, ml,
      db, ecs, mmap, sig, bare_prims, chan).
      Dec 18 (the same copy): the detection side has its check.
      tests/tooling/om50-detection-check.py: 10 flags, PASS. For each gate of
      codegen_c.fd a smallest probe in tests/tooling/om50/ (one live call of
      a builtin its detector matches) puts every function the gate defines
      into the probe's C (4 to 73 per flag) and none into hello's C; with
      FID_C_PRUNE=0 it reports 10 problems. With the gate check (no use
      outside a gate), the 17 OM2 feature tests on ccompile and emit and
      FID_C_PRUNE_DROP's refusal at generation time (Dec 18, above), the
      Done-when holds. [x].

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## K. Pruning validation and hardening (OM101–OM120)

- [x] OM116. Final executable size evidence exists (S).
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
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): tests/tooling/om116-hello-size.sh: 0 failed on Windows x64; the
      rows are in the measurement table at the end of this file (before
      396,800; pruned 166,912; `--size` 112,640; stripped 112,640; native
      `emit` 221,543 bytes; each prints what `fid run` prints). Left: the
      Linux x86_64 rows.
      Dec 18 (a copy of build/wide12/fid-dev.exe, built 10:24 from the working
      tree; tests/tooling/om116-hello-size.sh with its new `TARGET=x86_64-linux`
      option: zig cc builds for that target, WSL runs and strips): 0 failed.
      The Linux x86_64 rows are in the measurement table (before 6,911,328;
      pruned 3,568,160; `--size` 131,592; stripped 131,592; native
      `emit --target x86_64-linux` 424,944 bytes; each prints what `fid run`
      prints). With no TARGET the Windows rows are as before (396,800 /
      166,912 / 112,640 / 112,640 / 221,543).

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## D. Emit only reachable Fides IR (OM31–OM40)

- [x] OM38. Library, object, no-main and export modes root correctly (M).
      Today: executable-oriented pruning can destroy functions that are part
      of a library/object ABI or a program without a normal main.
      Progress Dec 1: exports, interrupt and kernel entries, no-main modules, library exports, C callbacks, runtime roots and global initializers are explicit roots; mode-specific integration tests are pending.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): om-c-prune-modes-check.sh builds a `--lib` module (its exports kept, a private dead function pruned, a private helper of an export kept) and a program with no `main`.
      Done when: `--lib`, object-like outputs, exported functions, interrupt
      entry points and no-main modules use explicit external roots; negative
      pruning still applies to their private implementation.
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): the om38 part of tests/tooling/om-c-prune-modes-check.sh: 3
      failed: the `--lib` C (none) is wrong, the `--lib` header misses the
      export, and a no-main module lost functions. The other 24 checks pass.
      So the library and no-main roots do not hold on the current tree: a
      compiler fix (codegen_c.fd or main.fd, library mode).
      Dec 18 (a copy of build/wide12/fid-dev.exe, built 10:24): the two --lib
      checks pass now (om38lib.c keeps om38_add and its private helper and
      prunes the dead one; om38lib.h declares om38_add);
      tests/tooling/om-c-prune-modes-check.sh: 24 ok, 1 FAIL (no-main module
      lost functions). The cause: compiler/reach.fd `reach_keep_set` has no
      rule for a module without main, so a function nobody names
      (om38_nomain_b) is dropped before lowering and the C backend's
      nomain_keeps_all never sees it. Proposed, not built: in compiler.fd
      `c_reach_keep_set`, a module without main and without --lib exports
      keeps everything, as the backend does. The native path (main.fd
      lw_keep_set) has the same gap.
      Dec 18 (a compiler built from HEAD bcb61b2d plus the fix, one
      stage with zig cc: build/goal-triage-1218/patchbuild/fid-dev.exe):
      compiler/compiler.fd `c_reach_keep_set` lowers everything for a
      module without main and without --lib exports, as the C backend
      and the native path's lw_keep_set (WP20) already do.
      tests/tooling/om-c-prune-modes-check.sh: PASS, 28 ok (the --lib C
      keeps its export and the export's callee and prunes the private
      dead function, the header declares the export, the no-main module
      keeps its functions). tests/tooling/om104-root-matrix-check.sh:
      PASS (export_exe, interrupt, nomain, lib and object: each keeps
      its entry and prunes the dead function);
      om20-explain-reach-check.sh: PASS; om9-dynamic-reach-check.sh: 0
      failed.

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## E. Split the C runtime by feature (OM41–OM50)

- [x] OM47. Bare-metal and hardware primitives are absent from hosted programs (S).
      Today: hosted hello declares port I/O, MSR, page-table, interrupt and
      physical-memory primitives.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): `cg_compute_bare_prims` (codegen_c.fd) looks for a live call to a bare-metal primitive (port I/O, MSR, page tables, interrupts, physical memory, serial); with none, their declarations and stubs are not emitted (`g_c_bare_prims`); the volatile accessors stay. om-c-prune-modes-check.sh: hosted hello has none, and a program calling `p_serial_putc` still builds and runs.
      Done when: these primitives appear only for targets/configurations that
      expose them; Windows/Linux hosted generated C contains none unless
      explicitly imported.
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): its two checks in tests/tooling/om-c-prune-modes-check.sh pass on
      Windows: the hosted hello C has no port I/O, MSR, APIC or
      physical-memory primitive, and a program that calls p_serial_putc still
      builds and runs. Left: the Linux side (no Linux on this machine).
      Dec 18 (the same copy): the Linux side. One C text for every hosted
      target, so the hello C without port I/O, MSR, APIC or physical-memory
      primitives is Linux's too; of the primitives `cg_is_bare_prim` names
      none is in it (0 call or definition sites of its 18 names and 10
      families). A program that calls `p_serial_putc` builds for
      `--target x86_64-linux` and prints `sent` in WSL; WSL works on this
      machine now, and om-c-prune-modes-check.sh runs that check where WSL
      answers. Not done: a second group of kernel and hardware stubs is still
      written into every hosted program, outside the list the gate knows:
      p_lgdt, p_enter_user_mode, p_pit_set_frequency, p_hpet_read,
      p_hpet_write, p_syscall_set_handler, p_ring3_enter, p_context_save,
      p_context_restore, p_pci_read, p_pci_write, p_ata_read, p_ata_write,
      p_acpi_shutdown, p_fb_init, p_fb_plot, p_fb_fill (17 stubs after the
      p_sensitive_* ones). Left: the gate for those.
      Dec 18 (a compiler built from HEAD bcb61b2d plus the fix, one
      stage with zig cc: build/goal-triage-1218/patchbuild/fid-dev.exe):
      compiler/codegen_c.fd writes the 17 kernel and hardware stubs
      (p_lgdt to p_fb_fill) and the eight volatile accessors only under
      `g_c_bare_prims`, and `cg_is_bare_prim` names them, so a program
      that calls one still gets them.
      tests/tooling/om-c-prune-modes-check.sh: PASS, 28 ok: hello's C
      has none of the port I/O, MSR, APIC, physical-memory, kernel,
      device or volatile-access primitives, and a program that calls
      p_serial_putc and p_pci_read builds and prints `sent 0` on Windows
      and for x86_64-linux in WSL. The C path writes one C text for
      every hosted target, so Linux's C is the same.

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## J. Verification, architecture and end state (OM91–OM100)

- [x] OM94. Miscompile triage can isolate the optimization layer quickly (M).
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
      Dec 18 (build/goal-triage-1218/fid-patch/fid-final.exe,
      a build of Dec 18 whose default-on list holds the six opt-in
      passes; its source tree given as --src): the known repro is
      BG510, tests/bootstrap/test_midend_inline2_limits.fd. On emit
      (126 s, 60 rows), --nat (136 s, 61 rows), x86_64-linux through
      the tool's own WSL runner (144 s) and ccompile with the C
      optimizer on (--env FID_C_IROPT=1, 349 s) the tool names the
      iropt layer and a pass each time: iropt-inline2 is the first
      row in matrix order that prints 2048 again and iropt-switch
      the one after it (both RIGHT, the FID_VALIDATE=1 row too: the
      validator rejects the switch pass). Without FID_C_IROPT=1 the
      C build is right, and the tool says so and stops. The stub
      check is tests/tooling/om94-triage-stub-check.py: 9 ok in
      28 s (the layer and the pass in layered mode and in --full, a
      build that fails in three FID_C_GC=0 rows while the pass is
      still named, the C compiler's -O level, the base-right and the
      nothing-fixes ends).

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## E. Split the C runtime by feature (OM41–OM50)

- [x] OM46. Process, filesystem and environment support are split (M).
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
      Dec 18 (a copy of build/wide12/fid-dev.exe, built 10:24 from the
      working tree, so the batches of Dec 4 are in it): the process, signal
      and mmap parts hold. hello's C (619,313 bytes) has no p_process_,
      fid_proc_, __p_child_, p_signal_ or p_mmap_ function. test_process has
      the 24 process functions (+68 KB) and test_process_pipes the same,
      test_signal_flags its 4 signal functions (+15 KB), test_cn91_mmap its
      6 mmap functions (+115 KB); none has another part's. The four pass on
      ccompile and emit. Still in hello: the 14 p_file_* functions and
      p_getenv. Left: the file and environment parts.
      Dec 18 (build/goal-triage-1218/fid-head/fid.exe):
      the file and environment parts are gated as
      the others were (g_c_file: the 14 p_file_*
      functions; g_c_env: p_getenv; each switched
      on by a live call or reference of one of its
      builtins; the declarations stay).
      tests/tooling/om46-closures-check.py, new:
      each probe carries its own part and no other,
      and hello none. C bytes: hello 605,015; a
      file program 610,504 (14 p_file_*); an env
      program 617,525 (p_getenv); a process program
      626,915 (24); a signal program 604,922 (4);
      an mmap program 608,189 (7). The check fails
      on fid-patch/fid-29.exe (10 findings: the
      file and env parts were in every program).
      om50-detection-check.py: g_c_file and g_c_env
      on for their probes, hello without. The file,
      env and sandbox tests pass on ccompile
      (test_fs, test_fs_handles, test_fs_stream,
      test_lib_fs, _copy, _view, test_files_spec,
      test_env_var_unset, test_bg465_env_var_case;
      test_capabilities and the nine test_sandbox
      programs); tests/projects/embed passes (a call
      without the FS capability fails as on a
      missing file, with it reads: on the main
      thread, a thread and a task); through the C
      path to wasm32-wasi the file and env probes
      run under wasmtime.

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
<!-- archived Dec 7 2026 by scripts/roadmap-archive.py -->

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

## D. Emit only reachable Fides IR (OM31–OM40)

- [x] OM32. Prototypes match emitted symbols (S).
      Verified Dec 6 with build/ci-audit/fid-final-windows-c/fid.exe (fid 1.0.0+dev, tree 9350205a): om-c-prune-modes-check.sh passes "ok om32 hello C compiles with -Werror=missing-prototypes" (log build/om10/om-c-prune2.log).
      Today: hundreds of prototypes and runtime declarations are emitted even
      when their implementations or users are dead.
      Progress Dec 1: prototypes are filtered with the same cg_is_live predicate as definitions; strict end-to-end C compilation remains to be rerun on the final compiler.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): the 28 runtime functions codegen_c.fd defined with no prototype before them get one (the `OM32` comments); om-c-prune-modes-check.sh compiles hello's C with zig cc -Werror=missing-prototypes.
      Done when: prototypes are emitted only for emitted functions, required
      externs and runtime entry points; generated C compiles with strict
      missing-prototype warnings enabled where supported.
- [x] OM34. Dead string constants are pruned (S).
      Verified Dec 6 with build/ci-audit/fid-final-windows-c/fid.exe (fid 1.0.0+dev, tree 9350205a): om-c-prune-modes-check.sh reports hello's C at 680798 bytes pruned vs 1595998 whole (FID_C_PRUNE=0), 915200 bytes saved, and fails when the pruned C is not smaller (log build/om10/om-c-prune2.log).
      Today: string constants both help reachability and consume `.rdata`;
      unused ones can survive because tables or conservative scan rules mention
      them.
      Progress Dec 1: string constants are now collected only from live functions and remain deduplicated through the existing string table; dead-string harness coverage is written but not yet executed against the final compiler.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): om-c-prune-modes-check.sh reports the bytes pruning saves on hello's C (pruned against FID_C_PRUNE=0) and fails when the pruned C is not smaller.
      Done when: only strings reachable from live code/metadata are emitted;
      duplicate strings are deduplicated; byte reduction is reported.

## E. Split the C runtime by feature (OM41–OM50)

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

## H. Cheap panic, trace and debug metadata (OM71–OM80)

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

## K. Pruning validation and hardening (OM101–OM120)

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
- [x] OM114. Missing-callee errors are diagnosable (S).
      Verified Dec 6 with build/ci-audit/fid-final-windows-c/fid.exe (fid 1.0.0+dev, tree 9350205a): om-c-prune-modes-check.sh passes "ok om114 missing callee named with caller, edge kind and FID_C_PRUNE=0" (forced with FID_C_PRUNE_DROP) and "ok om114 the same program without the forced omission builds and runs" (log build/om10/om-c-prune2.log).
      Today: a pruning mistake surfaces as a C compile error about an undeclared
      function, far from the cause.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): after the live set is computed, `cg_check_missing_callees` walks every live body and root for an edge (export, runtime, callback, call, fnref, string, dyn) to a function of the module that is not live, and the compiler stops before any C compiler runs: "C pruning left out `X`, which `Y` reaches by a K edge (an internal compiler error; FID_C_PRUNE=0 emits every function as a workaround)" (also an `#error` line in the C). om-c-prune-modes-check.sh forces it with FID_C_PRUNE_DROP.
      Done when: when a live emitted body references an omitted symbol, the compiler
      itself reports the callee, the caller, the edge kind that should have rooted
      it (string/fnref/dyn/runtime/callback/export/global-init) and the
      `FID_C_PRUNE=0` workaround, before any C compiler runs.
- [x] OM119. Registration and definition consistency is checked (S).
      Dec 4, second batch (written, not yet built or run): codegen_c.fd records what the prototypes, the definitions, the p_thread_register calls and __p_fns each wrote (`cg_om119_*`), and `cg_om119_check` puts an `#error` (and a stderr line) for any registered or tabled function with no definition or prototype. Mutation hook FID_C_DEF_DROP=<name>[,...] leaves definitions out (FC21 registry). Dec 4, opt-tooling validation: tests/tooling/om119-registration-check.py compiles a control program whose helper is spawned through p_thread_spawn; the control keeps the helper with no consistency #error, and FID_C_DEF_DROP=zz_om119_helper fails in C generation with "`zz_om119_helper` is registered for p_thread_spawn but has no definition" (PASS on build/r14/fid.exe).
      Today: `__p_fns`, `p_thread_register` calls, prototypes and definitions are
      filtered by the same predicate, but nothing proves they can never drift apart.
      Done when: a post-generation checker verifies every registered or tabled symbol
      has a definition and every definition has its needed prototype; a mutation
      test proves the checker catches a drift.

## L. Mid-end architecture and correctness (OM121–OM132)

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

- [x] OM134. Dead allocas are removed after promotion (S).
      Verified Dec 6 with build/ci-audit/fid-final-windows-c/fid.exe (fid 1.0.0+dev, tree 9350205a): FID_IROPT_STATS=1 fid emit on the om134 probe reports "dead allocas 82" and "pass dalloca: 124 calls, -507 +0 instructions"; the program prints 90 both with the pass on and with FID_IROPT_OFF=dalloca; om-c-prune-modes-check.sh passes "ok om134 ... same output on and off" (logs build/om10/om134-check2.sh run, build/om10/om-c-prune2.log).
      Today: optimized IR can retain allocas whose loads and stores were already eliminated.
      Progress Dec 4 (written, not yet built or run: no build since the stop of Dec 4): iropt pass `dalloca` (`iro_dead_allocas`, after dce; FID_IROPT_OFF=dalloca): an `Alloca` no instruction uses is deleted unless `zeroize_locals`, `persist_vars`, `drop_locals` or, under `emit -g`, `dbg_locals` names it; its own bit in the function cache key; FID_IROPT_STATS counts it. om-c-prune-modes-check.sh has the IR test.
      Done when: unused stack slots are deleted when not visible to zeroize, persistence, debug or drop machinery; IR tests assert their absence.
- [x] OM135. Global value numbering is available (M).
      Verified Dec 6 with build/batch50/fid-tvmodel.exe: tests/midend/gvn_ops.fd has 12 passing exact-IR assertions proving that duplicate arithmetic, checked division, comparisons, integer extension, field addresses and array element addresses reuse their dominating values. The second array load reuses the first elemptr while both bounds-check branches and all 29 instructions remain. The program also passes run, emit and emit --nat with gvn and gvn,forward disabled; gvn.fd retains the dominance and mutation edge cases, and tv/dce_gvn.tvp accepts duplicate checked division but rejects unsafe replacements.
      Today: local rewrite rules and CSE catch only part of the redundancy exposed after SSA conversion.
      Done when: pure arithmetic, comparisons, conversions and address calculations participate in scoped or global value numbering; checked/panicking operations are not speculated incorrectly.

## N. Control flow, calls and dispatch (OM146–OM155)

- [x] OM150. Enum tests avoid repeated tag loads (S).
      Verified Dec 4 with build/r15 (two-step build r14 -> r15a -> r15; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23): tagcse removes 9 tag loads in 3 functions of the midend corpus; midend-check 114 ok; switch FID_IROPT_OFF=tagcse.
      Today: nested matches can reload and recompare the same tag through memory or duplicated IR.
      Done when: repeated tag extraction is commoned when aliasing and mutation rules allow; generated output shows one tag read per immutable decision chain.
      Progress Dec 4 (written, not yet built or run; `fid check compiler/main.fd` with build/r14 says no errors): iropt pass `tagcse` (iropt_me.fd `ime_tag_cse`, run by iropt.fd after gvn; FID_IROPT_OFF=tagcse, kill-switches.md row, function-cache key bit 23). An i64 load of field 0 (the tag word every match/`if let` test reads) in a block reuses the same place's load from the dominating chain: carried into a block from its immediate dominator when the block's only predecessor is it, else when every block between them (at most 64, no path back into the block) has no ime_barrier and nothing ime_writes says may write the place (stores, struct copies, calls by the LF4 alias query); the else chain of a match, `if let` chains, a match nested in an arm and back-to-back matches of one value. FID_IROPT_STATS=1 prints "iropt: tagcse N tag loads removed in M functions". Test: tests/midend/tagcse.fd (the arm assigning the scrutinee, a `&mut` call between matches, a loop changing the value); passes on r14 without the pass. Left: build, run tagcse.fd and the corpus with it on and off, read the stats line and the emitted code for one tag read per chain; the C path runs no IR optimizer by default, so default C output is unchanged.

## P. C type quality, calls and ABI (OM169–OM178)

- [x] OM169. The generated-C type lattice is written down (S).
      Verified Dec 6: docs/reference/codegen-c-types.md (row added to INDEX.md) maps every IrType to its canonical C type, storage representation and conversion rule, taken from codegen_c.fd (c_type line 1230, c_type_global line 1304, cast_arg line 1577, ir_type_size ir.fd line 218); tests/tooling/om169-type-lattice-check.py run with build/ci-audit/fid-final-windows-c/fid.exe passes 13/13, including a codegen mutation: narrowing the int64_t slot that receives 2^40 to int32_t changes the output 1099511627790 -> 14 (log build/om10/om169.log).
      Today: IR types, word-layout types, vector element types and C types are related by local special cases.
      Done when: one document and one implementation map each IR type to canonical C representation, storage representation and conversion rule; codegen mutations test the rule.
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

## S. Compile time, incrementality and reproducibility (OM195–OM204)

- [x] OM199. Function ordering is stable under optimization (S).
      Verified Dec 6 with build/ci-audit/fid-final-windows-c/fid.exe (fid 1.0.0+dev, tree 9350205a): om199-profile-ties-check.sh exits 0 — "both profiled runs preserve program output", "tied profile records are byte-identical", "the profile contains the tied calls" (log build/om10/om199b.log).
      Dec 4, second batch (written, not yet built or run): the profile file breaks equal counts by name (pgo.fd `pgo_order_ties`): its names were in first-call order, which threads and tasks change between runs. Layout ties keep the source order, the same on every build. Left: a reproducibility test with two runs.
      Today: reachability, PGO and inlining can alter emission order in ways that affect reproducibility and cache hit rate.
      Done when: ordering rules are explicit, stable across platforms and included in reproducibility tests; profile ordering is deterministic for tied scores.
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
- [x] OM115. Pruning composes with the opt-in C mid-end (M).
      Today: `--iropt`, `FID_C_IROPT=1` and `--fid-opt aggressive` can run the
      mid-end before C generation, but the ordering question is not fully tested:
      liveness must be computed from the final mid-end output, not merely from
      the lowered module.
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

## M. Scalar, memory and dataflow optimization (OM133–OM145)

- [x] OM140. Small aggregates are scalarized (L).
      Today: small structs and fixed arrays often stay memory objects even when fields are independently scalar.
      Done when: non-escaping aggregates are split into scalar SSA values; ABI, layout, union/enum and aliasing exceptions are explicit; aggregate-heavy tests show fewer memory operations.
      Dec 18 (build/goal-vec-native/fid-final-opt.exe): tests/midend/sra.fd
      covers local structs, constant-index arrays, mutable-array reference
      temporaries and aggregate copy chains. Dynamic indices, escaped or owned
      aggregates, zeroization, pointer-bearing copies and enum/union storage
      retain allocations explicitly. The full mid-end corpus passes 178 of 178;
      the focused pass matrix has no difference with sra off. The directed
      benchmark drops from 62 to 46 memory/address/allocation operations and
      133 to 117 instructions. Seven-run implementation benchmarks before the
      final correctness rebuild give medians of 0.013804 -> 0.012934 s on PE
      and 0.014590 -> 0.014876 s on --nat (parity). [x].

## N. Control flow, calls and dispatch (OM146–OM155)

- [x] OM151. Guaranteed tail calls are exploited (M).
      Today: tail-position calls generally keep ordinary frame setup and trace behavior.
      Done when: sibling/tail-call optimization is applied where ABI, ownership drops, trace fidelity and target rules permit; recursion and panic tests document the cases that must not tail-call.
      Dec 18: the frame-address gate passes on Windows, x86-64 Linux, AArch64
      and RISC-V, including three-million-level recursion, stack arguments and
      the tailcall/tailframe kill switches; all 16 narrow/mutual deep-recursion
      lanes pass. The final compiler's eight-test focused suite passes on PE,
      --nat and C, covering self/mutual recursion, ownership-heavy locals and
      accumulator overflow. tests/tooling/om151-tailcall-trace-check.sh passes
      on run, PE, --nat and C, plus all three Linux native targets: optimized
      PE/native sibling calls elide the tail caller, FID_PE_OFF=tail and
      FID_NAT_OFF=tailcall restore it, and a caller that uses the result keeps
      its frame on every backend. The focused pass matrix reports no switch
      differences. [x].

## Q. Runtime fast paths and fixed overhead (OM179–OM186)

- [x] OM180. Typed Vec fast paths cover all scalar element kinds (M).
      Today: typed vector inlining is partial and depends on layout-code recognition.
      Done when: all integer, float, bool and pointer-like element kinds have correct fast paths; tagged/owned/compound kinds fall back explicitly; endianness is tested.
      Dec 18 (build/goal-vec-native/fid-final-opt.exe):
      test_om180_typed_vec_scalars.fd covers every integer width, f32/f64,
      bool, pointers, functions and strings, aliasing, compound fallback and
      endianness through element addresses. Negative indices and out-of-bounds
      set still panic. The eight-test focused suite passes on PE, --nat and C;
      the four Vec tests also pass on x86-64 Linux, AArch64 and RISC-V with
      FID_VERIFY=1. The pass matrix reports no vecinline differences.
      Seven-run implementation benchmarks (fid-om180.exe, before the final
      correctness rebuild) give medians of 0.325216 -> 0.061144 s on PE and
      0.281838 -> 0.039281 s on --nat; C is 0.095100 -> 0.096256 s (parity).
      [x].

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

<!-- archived Dec 26 2026 by scripts/roadmap-archive.py -->

## A. Measurement, correctness and budgets (OM1–OM10)

- [x] OM3. The language comparison baseline is automated (S).
      Dec 25: `scripts/size/lang-baseline.sh` now passes the explicit host-matching
      `--target` to both Fides lanes, fixing a run that otherwise emitted Mach-O
      on the Windows host. Fresh Windows and Linux tables, versions, as-built and
      stripped sizes, and execution checks are recorded in docs/benchmarks.md.
      Windows: native Fides 233,964 B, Go 1,657,344 B stripped. Linux: native
      Fides 152,616 B, C-backend Fides 100,744 B, C 14,472 B, C++ 14,472 B and
      Rust 375,192 B stripped; every available row printed hello before and after
      stripping. Missing host toolchains remain explicit `-` rows.
      Dec 4: scripts/size/lang-baseline.sh records as-built and stripped hello sizes, versions and a dated table; Windows measured (Fides native 215,040 stripped, gcc 19,456, Rust 125,952, Go 1,657,344, ...). Left: Linux.
      Today: one-off stripped-hello measurements are roughly 19 KB C/dynamic
      CRT, 72 KB Zig C, 126 KB Rust, 221 KB native Fides and 678 KB C-backend
      Fides, but are not continuously reproducible.
      Done when: `bench/size.sh` or its successor records comparable stripped
      sizes, toolchain versions and a dated Markdown table on Windows/Linux.

## B. Precise reachability (OM11–OM20)

- [x] OM19. Dead monomorphized instances are pruned (M).
      Today: mono can create instances that later prove unreachable.
      Done when: instances carry provenance, unreachable instances are neither
      lowered nor emitted, and generic-heavy corpus programs shrink without
      semantic change.
      Dec 26: reach.fd now treats mono's internal `__generic_origin` and
      `__generic_args` as property metadata instead of unknown entry annotations;
      those annotations previously made every dead instance root itself before
      lowering. With release/fid-dev.exe and Zig 0.16.0,
      tests/tooling/om19-generic-pruning-check.py passed. Its current-source
      reach/lower unit retained main and an explicit export but omitted the
      provenance-bearing dead instance from the actual IrModule. The provenance
      report retained live function/method origins and marked om128_pruned__i64
      pruned. Generated C omitted that instance; generic_provenance.fd C shrank
      from 1,848,829 to 619,483 bytes and test_generics.fd from 1,831,795 to
      611,854 against the FID_C_REACH=0/FID_C_PRUNE=0 controls, with identical
      executable stdout/stderr/status in both modes.

## C. A real mid-end on the C path (OM21–OM30)

- [x] OM22. Mid-end passes are audited for C-backend assumptions (M).
      Today: several passes were written for native backends and may rely on
      native-only intrinsics, calling conventions, panic behavior or runtime
      names.
      Dec 24: `iropt_pipeline_passes` now queries each policy with an explicit
      backend-local `keep_c_env`, rather than depending on the global native
      environment. This removed the concrete erroneous `licmcall` row from the
      described C pipeline; `om22_c_policy_unit.fd` passes and checks that C
      excludes it while native includes it. The integrated C fixture also
      checks the safe-pass rows. Left: finish the per-pass safe/unsafe/unknown
      documentation and its complete enforcement audit.
      Done when: every pass is classified safe/unsafe/unknown for C; unsafe
      passes are fixed or explicitly disabled on that path; the audit is in
      docs and enforced by the pass manager.
      Dec 25: `compiler/opt_policy.fd` is the documented single classification
      point: its explicit safe allowlist, reasoned unsafe rows and
      deny-by-default unknown fallback are now recorded in optimization.md.
      `om22_c_policy_unit.fd` checks every emitted C pipeline row for a
      non-unknown classification and denies the unclassified `licmcall` even
      under `FID_IROPT_ON=all`, while native retains it. Both the default and
      all-opt-in unit runs passed.

## D. Emit only reachable Fides IR (OM31–OM40)

- [x] OM35. Dead types, vtables and forwarders are pruned (M).
      Today: struct definitions, dyn forwarders and dispatch machinery can be
      generated independently of whether their instances remain reachable.
      Progress Dec 1: struct layouts are filtered through live function signatures/value types, live globals, MakeDyn and field closure; extern interfaces remain conservative, and trait-object validation is pending.
      Done when: unreachable type metadata and forwarders are omitted;
      trait-object tests pass; negative tests prove unused implementations are
      absent.
      Dec 25: closed C executables now seed dynamic dispatch from `MakeDyn`
      types instead of every declared trait implementation. Libraries,
      exported/interrupt entries, no-main modules, disabled pruning and
      register-all retain the conservative all-implementation fallback.
      `om35-dyn-pruning-check.sh` passed on current source and GCC-built C:
      `Live_area` remained and printed 7, while `Dead_area` and `struct
      Dead_s` were absent; library, exported-entry and register-all generation
      retained `Dead_area` as required.
      Dec 26: raw C Vec adapters now follow the same closed/open contract as
      their core bodies; the unit also checks the complete public C API in all
      open modes. The full Windows Clang and Linux GCC gates pass with output
      identical to `fid run`.
- [x] OM36. Dead extern declarations, stubs and libraries are pruned (M).
      Today: `cg_unused_link_libs` can omit a `PLINK` library, but declarations
      and panic stubs may still be emitted for compiled-but-dead functions.
      Progress Dec 1: extern includes, declarations, wrappers and library comments are filtered through live call/function-reference/string/assembly edges; FFI validation is pending.
      Done when: unreachable externs and stubs are absent; link libraries are
      selected from the final live graph; FFI callback and include-header cases
      remain correct.
      Dec 25: extern headers now use the same live-declaration filter as the
      declarations themselves; previously an unused block's private header
      still leaked into C. `om36-extern-pruning-check.sh` passed on current
      source and GCC-built C: the dead extern/caller, private header and PLINK
      edge were absent; live math/stdlib headers, `sqrt` and `m` remained; and
      qsort/bsearch callbacks produced the exact expected output.
      Dec 26: the current-source unit and Windows Clang plus Linux GCC build/run
      gates pass; the direct-C harness supplies the target's socket/math libraries.

## G. Generate better C (OM61–OM70)

- [x] OM61. Scalar locals stop going through fake memory slots (L).
      Today: simple integer arithmetic in hello is stored into `alloca` slots
      with `memset`, casts and reloads.
      Done when: non-escaping scalars remain ordinary typed C local variables;
      address-taken/ownership cases stay memory-based; generated C is smaller
      and at least as fast.
      Dec 25 (release/fid.exe, Linux x86_64 GCC 13.3.0 at O2):
      tests/tooling/om61-scalar-slots-check.py passed. In the behavior fixture,
      `sum`'s fake-slot memory operations went from 11 to 0 and `overwritten`'s
      from 5 to 0; aliased, zeroized and owning cases retained theirs, and both
      executables printed the expected result. C/ELF/raw-`.text` sizes were
      1,074,773/211,264/117,986 bytes memory-based against
      634,472/122,008/52,898 promoted. The 20-million-iteration scalar loop
      shrank from 1,019,716/201,392/109,698 to 608,651/117,280/50,274 bytes.
      Seven alternating runs gave medians of 0.240717 s memory-based and
      0.239496 s promoted (no runtime regression). The memory comparison uses
      `-g`, which deliberately disables promotion and also adds the documented
      debug instrumentation; the gate states that limitation.
- [x] OM64. Redundant casts and integer widening/narrowing are removed (M).
      Dec 18 (written, type-checked, not yet built or run): `FID_C_ON=castsame` writes an IntExtend, IntTrunc or BitCast of an integer to the C type it already has as a plain assignment (codegen_c.fd `cg_cast_same`); floats, pointers and bools keep their conversions (OM171 has bool to bool). `FID_C_ON` is a new opt-in list, in the cache key and hidden-inputs.py. This is only the no-op case. Left: build; byte-compare the suite's C and outputs with it on and off; the written type rule for cast insertion; conversion chains (`(int64_t)(int32_t)x` where the value is known to fit) and the differential tests for narrowing and panicking cases.
      Today: generated expressions chain implementation-width and signedness
      casts that obscure optimization.
      Done when: cast insertion follows a written type rule; no-op and
      semantics-preserving casts are omitted; narrowing/panicking cases have
      differential tests.
      Dec 25 (release/fid.exe): the type rule is written in
      docs/reference/optimization.md. tests/tooling/om64_cast_codegen_unit.fd
      and om64-cast-codegen-check.py passed: three hand-built same-C-type
      IntExtend/IntTrunc/BitCast operations became plain assignments with
      `FID_C_ON=castsame`, while real I64->I8 narrowing and I8->I64 extension
      kept their casts. The OM170 IR unit passed for round-trip and monotonic
      chains and retained the unproven mixed-sign chain. GCC O2 differentials
      with the switch off/on had identical stdout, stderr and status for
      same-width signedness casts, narrow module casts, overflow-safe
      arithmetic and division by zero (the last exits 1 in both modes).

## H. Cheap panic, trace and debug metadata (OM71–OM80)

- [x] OM71. CN73 moves from line stores to compact static line tables (L).
      Today: minimal hello has 7,143 generated line-store instructions; this
      is instruction overhead in every function.
      Done when: C-backend line mapping is table-driven or otherwise compact,
      exact function/file/line panic output is preserved, and most line-store
      instructions disappear.
      Dec 25 (release/fid.exe, Linux GCC 13.3.0):
      tests/tooling/om71-line-table-check.py passed. All four CN73 programs
      (overflow, bounds, explicit panic and division) plus the OM77 inlined
      callback/indirect-call case preserved the exact panic place and all
      logical caller lines at O0, O2 and O3: 15 passing traces. Minimal hello
      had 543 static `P_L` assembly rows and zero executable per-line stores;
      disabling rows removed all 543 and the `__p_lt` section. The row build
      had 13,664 disassembled instructions against 14,158 without rows, rather
      than thousands of line-store instructions.
- [x] OM80. CN73 byte overhead is reduced by at least 80% (M).
      Today: suite hello grew by roughly 167 KB of `.text`; minimal hello
      carries thousands of line stores.
      Done when: exact traces remain but the marginal executable cost of CN73
      metadata is under 20% of the original increase in optimized output, with
      instruction-count evidence.
      Dec 25 (release/fid.exe, minimal hello, Linux GCC O2 with section GC in
      both builds): tests/tooling/om71-line-table-check.py measured no rows ->
      rows as C 596,702 -> 608,089 bytes (+11,387), ELF 109,264 -> 117,272
      (+8,008), and Berkeley-size text 81,108 -> 88,164 (+7,056). The 7,056-byte
      marginal cost is 4.23% of the original roughly 167 KB increase, below the
      33,400-byte ceiling. Raw `.text` was 52,306 -> 50,162; the static table
      itself is in `__p_lt`. Disassembled instructions were 14,158 -> 13,664
      (-494), with 0 -> 543 static row sites and no executable line stores.
      The same gate's 15 exact traces at O0/O2/O3 passed (OM71).

## I. User controls and toolchain integration (OM81–OM90)

- [x] OM85. Incremental units participate in pruning correctly (L).
      Today: `--inc` cuts output per module/unit; explicit object files are
      linked even if unused, and pruning can invalidate unit boundaries.
      Done when: unit keys account for reachability/optimization mode; unused
      object code is not linked or is section-collectable; cache correctness
      and rebuild sharing are measured.
      Dec 26 (release/fid-dev.exe, Zig 0.16.0, Windows x64): scripts/inc-check.sh,
      tests/tooling/inc-ir-units-check.sh and inc-seed-store-check.sh all passed,
      including one-unit live rebuilds, cross-program seeded-core reuse and
      single-TU output parity. The new om85-incremental-pruning-check.sh passed
      all nine checks: dead code was absent from its unit/object; a dead-only
      edit reused every object; a live edit rebuilt only lib; whole-program and
      FID_C_IROPT=1 modes invalidated the pruned/non-iropt keys; and returning
      to pruning restored the exact original object hash with unchanged output.
- [x] OM89. Packages and libraries do not defeat pruning (L).
      Today: merged programs, pacts and exported libraries can make everything
      look potentially visible.
      Done when: private package functions are pruned when unreachable,
      public API roots are explicit, dependency features propagate through
      ark metadata, and a multi-package integration test proves it.
      Dec 26 (release/fid-dev.exe, Zig 0.16.0, Windows x64):
      tests/tooling/om89-package-pruning-check.sh passed all 16 checks. Its
      local app -> mid -> leaf path-pact graph propagated mid's default
      `leaf/boost` through both ark_modules/.features and ark.lock; the built
      executable printed 42 through the gated leaf API. Live public/private
      helpers survived while unused public and private functions of both pacts
      were absent from C. A separate package-library build retained its explicit
      @export and dependency but pruned unreferenced private and package-public
      functions.

## L. Mid-end architecture and correctness (OM121–OM132)

- [x] OM123. Checked arithmetic has one semantic lattice (M).
      Today: checked overflow, wrapping operations, unchecked hints and removable pure arithmetic are encoded in several places.
      Done when: one representation distinguishes may-panic, wrapping, unchecked-proven and poison-free arithmetic; C, native and interpreter tests all agree on edge cases.
      Dec 25: `compiler/opt_semantics.fd` defines Checked, Wrapping,
      UncheckedProven and PoisonFree; DCE and simplify consume that shared
      classification. `om123_arithmetic_semantics_unit.fd` passes the lattice,
      consumer and constant-time-barrier checks. The four-lane gate
      `om123-arithmetic-backends-check.sh` passes on the interpreter,
      generated C (WSL GCC), pe_ir and the Linux machine layer: normal
      wrapping add/mul, proved non-overflow arithmetic and poison-free bit
      operations agree, while checked overflow and wrapping division by zero
      retain their nonzero status and stable panic messages.

## M. Scalar, memory and dataflow optimization (OM133–OM145)

- [x] OM136. Loads forward values across simple CFG joins (M).
      Dec 18 (written, type-checked, not yet built or run): opt-in pass `joinfwd` (`FID_IROPT_ON=joinfwd`, iropt_me.fd `ime_join_forward`, through `ime_tv_run` so `--validate` checks it): a load of a plain i64 local before any store in a block with two or more predecessors becomes the value every predecessor stored last, when that is one SSA value whose definition dominates the block. Different values on the way in stay memory (no block parameter is made: the SSA round trip is what gives those a phi). Left: build; tests/midend cases (same value, different values, a loop header, a store before the load); the suite with the pass on and off on emit and `--nat` under FID_VERIFY=1; how many loads it takes that `ssa` does not.
      Today: store forwarding is strongest inside a block; values stored on all simple predecessors are reloaded.
      Done when: loads are replaced by block parameters or selected values when every predecessor stores the same SSA value; conflicting predecessors remain memory-based.
      Dec 25: `tests/midend/joinfwd.fd` passes its exact optimized-IR
      assertion and interpreter output. With `FID_VERIFY=1`, pass-on/pass-off
      Windows pe_ir and Linux `--nat` builds all produce that same output.
      The cases cover one incoming value, conflicting values, a missing
      predecessor store, a store before the load and a loop header. The pass
      remains opt-in; default enablement is not part of this entry's Done
      condition.
- [x] OM137. Stores sink toward their last use-free interval (M).
      Dec 24: opt-in `storesink` (`compiler/opt_motion.fd`, after `forward`
      and before `joinfwd`/SSA) sinks whole-value scalar stack stores within
      one block. A fresh use proof admits only slots used by direct loads and
      stores; derived/escaped addresses, drop/persist/debug/secret metadata,
      zeroized or constant-time frames stay unchanged. Stores stop before a
      same-slot access, call, potentially trapping operation, source-line or
      region/CFG boundary; quiet prefixes and nontrapping word operations may
      be crossed. `ime_store_sink_pass` retains validation, and C classifies
      the pass as safe. `om137_store_sink_unit.fd` passed positive motion,
      quiet-prefix, store-order and alias/call/panic/trap/region/branch/
      ownership/security/debug negative cases; `check compiler/main.fd`
      passed. Left: execute panic-path differential tests and the pass matrix
      on C/native/Wasm, measure memory traffic, and consider default enabling.
      Stores do not yet sink between blocks.
      Today: early stores can keep memory traffic alive across calls and branches even when the stored value is not yet observable.
      Done when: non-escaping scalar stores move closer to first reads without crossing panic-observable or debug-observable boundaries; differential tests cover panic paths.
      Dec 25: `om137_store_sink_unit.fd` passes again, and
      `om212_panic_observability_unit.fd` executes the real store-sinking pass
      and compares explicit-panic, checked-overflow and division-by-zero
      messages, logical stacks, panic lines and caller lines before/after the
      rewrite. This closes the entry's panic-path differential requirement.
      Motion remains deliberately block-local; cross-block motion and default
      enablement are separate work, not missing conditions of this entry.
- [x] OM145. Zero-initialization elimination is control-flow aware (M).
      Today: clearing memory is locally conservative and can survive even when overwritten on every path.
      Done when: definite-assignment analysis removes provably overwritten zeroing across branches and loops; uninitialized reads, panic paths and `@zeroize` behavior remain correct.
      Dec 26: `iro_zero_init_cfg` proves definite overwrite from each eligible
      entry zero store with an iterative CFG traversal; loads, unwritten exits,
      unresolved cycles and backend-owned slots retain initialization.
      `om145_zero_init_cfg_unit.fd` covers branch diamonds, loops, early reads,
      panic paths, `@zeroize`, drop ownership and workspace reuse.
      `om145-zero-init-backends-check.sh` passes the interpreter, generated
      Linux C, Windows pe_ir and Linux machine-layer lanes with exact output
      agreement and native IR verification; `om137_store_sink_unit.fd` also passes.

## N. Control flow, calls and dispatch (OM146–OM155)

- [x] OM153. Closure direct calls are propagated (M).
      Today: closure environments and indirect calls obscure simple cases where the callee is constructed and used locally.
      Done when: closure creation/use chains are tracked enough to direct-call known functions; capture layout and ownership behavior remain unchanged; dynamic cases keep the generic path.
      Dec 25: `om153-closure-devirt-check.py` proves a captured local closure
      becomes a direct `__closure_*` call while a reassigned local and the
      generic higher-order parameter retain CallPtr. The runtime fixture
      covers local, copied, reassigned and escaping closures; interpreter
      output and pass-on/pass-off behavior agree, and the Windows native
      `--leaks` run prints `every block was freed`. Copied and escaping
      ownership shapes are not claimed to become direct calls universally;
      unresolved cases deliberately retain generic dispatch.

## O. Ownership, copy, drop and allocation (OM156–OM168)

- [x] OM156. The ownership transfer contract is machine-checked (M).
      Today: ownership behavior is documented in prose and implemented across lowering/runtime helpers, but the transition matrix is implicit.
      Done when: a written matrix of copy/share/lend/adopt/move/drop transitions is encoded in tests or a checker; violations in IR are rejected with useful diagnostics.
      Dec 25: `compiler/ownership.fd` encodes the six states and six
      transitions, including the source-handle meaning of copy/share and call
      classification. `om156_ownership_transition_unit.fd` passes.
      `test_ownverify_negative.fd` passes with exactly one definite
      use-after-drop, one double-drop and no valid-shape errors; diagnostics
      name the dropped SSA owner and bad instruction. The opt-in
      `FID_OWN_VERIFY=1` checker also rejects bad drop arity and literal/null
      drops. This is the stated scalar-handle IR protocol check, not a claim
      that all type-level ownership or aggregate-slot state is verified.
- [x] OM167. Leak checking has a zero-cost release architecture (M).
      Today: ownership bookkeeping useful to leak and memory modes can be difficult to separate from normal execution.
      Done when: release binaries omit leak-only bookkeeping where no observable behavior requires it; `--leaks` remains exact through an explicit instrumented mode.
      Dec 25: `om167-leak-modes-check.sh` passes on generated C, Windows pe_ir
      and the Linux machine layer. Ordinary generated C has no active
      `P_LEAKS`; ordinary C/native runs have identical program output and no
      leak report. Explicit instrumented runs report `every block was freed`.
      The directed leaky pe_ir run also retains exactly two outstanding
      blocks and 128 bytes. C recording allocation remains under the
      compile-time `P_MEMCHECK` branch, and native runtimes select their leak
      allocators only in instrumented mode.

## P. C type quality, calls and ABI (OM169–OM178)

- [x] OM173. Dead environment parameters are eliminated (L).
      Today: nearly every generated Fides function has a leading environment parameter for ABI uniformity.
      Done when: functions proven neither closures nor dynamically called use signatures without unused environment words internally; public, callback and name-registered ABI remains unchanged.
      Dec 25: `tests/tooling/om173_envtrim_unit.fd` exercises `iro_env_trim`
      on closed direct functions and proves the uniform ABI remains for
      references, registered names, C callbacks, externs, `main`, runtime
      functions and interrupt handlers. `om173-envtrim-check.sh`: 24/24
      checks pass; default statistics report `envtrim fires (652 calls)`
      versus zero with `FID_IROPT_OFF=envtrim`; five dynamic/name/callback/
      reference programs have identical output with the pass on and off on
      both `pe_ir` and `--nat` under `FID_VERIFY=1`, and the C pass manager
      excludes this native-ABI-only transform.

## R. Native-backend parity and shared lowering (OM187–OM194)

- [x] OM192. WASM memory and type lowering is precise (M).
      Today: pointer width, linear memory, extern thunks and word representation make WASM a special case scattered through codegen.
      Done when: WASM pointer/memory rules are centralized; generated wasm and WASI output use correct widths without blanket casts; Node/browser harnesses cover callbacks.
      Dec 25: `om192_target_memory_unit.fd` passes the centralized pointer,
      linear-memory, alignment, overflow and C-cast rules. Native `fid wasm`
      output passes six Node/WASI cases (`test_vectorize`, narrow casts,
      array indexing, dispatch, signed truncation and function-pointer
      arrays) and five browser cases (the same set except signed truncation),
      0 failures/skips among those built cases. The separate `xt33` gate also
      passes its source units and independent Node loader/worker fixtures.

## T. Semantic security, advanced analysis and end state (OM205–OM220)

- [x] OM207. Constant-time annotations constrain every optimization (M).
      Today: `@constant_time` is respected by some backend choices, but mid-end rewriting can still alter instruction shape.
      Done when: secret-dependent branches, selects, division, memory indexing and instruction substitution have a written forbidden-transform list; native inspection tests verify it.
      Dec 25: `docs/reference/optimization.md` now writes the layered forbidden-
      transform contract, including legal checked direct devirtualization.
      `om207_residual_ct_unit.fd` rejects residual secret branches, integer/
      float division and indirect calls while accepting a checked direct call.
      `om207-ct-barrier-check.sh` passes 9/9 groups: both policy units, three
      E098 source cases, `pe-ct-check.sh`, and `--nat` positive/negative
      inspection. The old indirect-call fixture is now correctly a positive
      control because higher-order specialization removes its dispatch.

<!-- archived Dec 26 2026 by scripts/roadmap-archive.py -->

## K. Pruning validation and hardening (OM101–OM120)

- [x] OM110. Reachability has one shared implementation (L).
      Today: `compiler/reach.fd` defines typed root/edge kinds, per-stage
      configuration and the indexed breadth-first `reach_compute` closure. AST
      keep-set construction, native IR reachability/deadf, pe88 pruning and
      generated-C `cg_compute_live`/`cg_live_graph` consume it;
      `cg_unused_link_libs` remains a consumer of the completed C live graph.
      C builds OM15/OM16 deferred map/string rows up front and monotonically
      enables their typed roots/edges, recomputing the shared closure to a
      fixpoint. Runtime/generated-body roots, callbacks, dynamic dispatch,
      global initializers, unknown-target filtering and whole-emission
      fallbacks retain their stage contracts; explain still reports BFS paths.
      Dec 26: `om110_reach_unit.fd` adds an independent monotone-rescan oracle,
      three AST programs and eight exact native/pe88/deadf/C corpus rows:
      direct/ref/string/dyn calls, callbacks, generated bodies, generic and
      real map use, map printing, globals and no-main fallback. Generated-C
      emission, shortest-path explanations, register-all/prune-off and the
      OM15/OM16 compatibility switches are exercised against current sources.
      `om110-reach-check.sh` also runs the existing OM19 unit and OM105
      runtime-root guards; OM105 SELFTEST verifies that those guards fail on
      missing roots, generated callees and unguarded dispatch.
      Done when: one module defines root kinds and edge kinds with per-stage
      configuration, all five consumers use it or a documented layered interface,
      and a test compares expected sets at each stage on the corpus.

<!-- archived Dec 26 2026 by scripts/roadmap-archive.py -->

## L. Mid-end architecture and correctness (OM121–OM132)

- [x] OM124. The IR interpreter is the optimization oracle (M).
      Today: backend differential tests are strong, but there is no fast oracle for comparing pre- and post-pass IR on directed inputs.
      Done when: a harness evaluates original and optimized IR on generated inputs, compares results, panics and allocation-visible behavior, and is wired into optimization tests.
      Dec 26 validation: both `release/fid-dev.exe` and the rebuilt compiler pass all 25 cases with 5 nonzero-status cases, one FID_MEM_LIMIT case and 0 differences. The harness compares status, stdout, stderr and allocation-visible behavior and is included by `scripts/midend-check.sh`; the complete Done-when condition holds.
      Dec 24: tests/midend/om124_ir_oracle.fd and tests/tooling/om124-ir-oracle.py
      evaluate original and optimized IR through the interpreter, compare
      results, exit status, panic output and allocation counts, and generate
      seeded programs; scripts/midend-check.sh includes the focused lane. A
      clean generated run (`--count 4`) passed 25/25 cases with five nonzero
      statuses and one memory-limit case; the directed run also passed all 13
      cases, including retained-allocation detection at FID_MEM_LIMIT=32K
      (exit 125). Left: broaden generated coverage and backend/allocation-
      observation coverage.

<!-- archived Dec 26 2026 by scripts/roadmap-archive.py -->

## P. C type quality, calls and ABI (OM169–OM178)

- [x] OM170. Narrow integer arithmetic is exact and economical (M).
      Today: narrow values often widen to `int64_t`, operate, cast back and rely on canonicalization.
      Done when: widen/operate/truncate chains are simplified only under a proven sign, width and overflow rule; exhaustive narrow-integer differential tests pass.
      Dec 24: the OM217 batch adds all-ones AND/OR and remainder-by-one rules;
      tests/midend/rules_narrow_exhaustive.fd checks them on every value of
      i8/u8/i16/u16, and rules_word_identities.fd includes the signed minima
      and u64 maximum. The widen/operate/truncate chains themselves are not
      changed, and modified-source C/native differential runs remain left.
      Dec 25: `iro_simplify` now recognizes two same-signedness extensions
      feeding one wide BinOp and truncation. Bit AND/OR/XOR move to the narrow
      width; add/sub/mul do so in wrapping functions; checked add/sub require
      a shared range proof that the narrow result fits. Unproven checked
      arithmetic, division, shifts and mixed-signedness cases stay unchanged.
      `om170_narrow_arithmetic_unit.fd` executes the modified pass and passes
      positive and negative structural cases. The exhaustive fixture checks
      every i8/u8 pair and every i16/u16 value against directed extrema and
      constants for six operations on the interpreter and pe_ir. Full
      `check compiler/main.fd` passes. `release/fid.exe` predates this source
      edit and no self-host was run, so modified-source C/native integration
      remains the final evidence gap.
      Dec 26 validation: `om170_narrow_arithmetic_unit.fd` passes with both the known-good and rebuilt compilers, including the checked-overflow, wrapping, division/shift and mixed-sign negative cases. The exhaustive runtime fixture passes `run` with both compilers (264.8 s and 267.0 s respectively), and passes generated C/GCC, pe_ir and --nat with both. `rules_narrow_exhaustive.fd` also passes run/C/PE/native with both, and `om170_conversion_chain_unit.fd` passes with both. The complete Done-when condition is now satisfied.

<!-- archived Dec 29 2026 by scripts/roadmap-archive.py -->

## O. Ownership, copy, drop and allocation (OM156–OM168)

- [x] OM163. Region bulk allocation and release are optimized (M).
      Today: region-backed values may still perform object-by-object allocation and teardown in shapes the region could handle together.
      Dec 26: `region_batch.fd` reserves the exact first arena extent for a
      straight-line, budget-free region containing at least two constant-size
      raw allocations. Each object keeps its header and allocation; only the
      region reservation changes. A complete prefix may end at a dynamic
      allocation, destructor, unknown/indirect call or print; that boundary
      and all later instructions retain the ordinary growth policy. Nested
      regions, explicit budgets, incomplete prefixes, unclosed regions and
      groups over 4 MiB stay unchanged. The unit passes normally and with
      `FID_PAR=2`; a real-lowerer fixture proves the 80-byte budget, IR
      verification and interpreter result. `lower_finish` applies batching
      whenever lowered arena opens exist, including a `Lowerer` with `rg_on`
      set directly rather than only through `FID_REGION_ARENA=1`.
      Dec 27 validation with build/selfhost-fc26-om163/fid-dev.exe: both units
      pass normally and with FID_PAR=2. `regions`, `region_escapes` and
      `region_batch` match expected output on C, PE and --nat, with native IR
      verification. The region runtime fixture passes all three backends;
      scripts/region-check.sh and the full C and focused native region leak
      gates pass. Checked allocation and memory profiling also pass: one
      ordinary 8-byte allocation is paired with its free, while two regions
      account for five allocations and 8288 bytes (8256 raw bytes in three
      allocations plus 32 constructor bytes in two), with exact peak/live
      totals and no residual blocks. Size-known groups therefore share the
      first reservation and the existing region close releases them wholesale;
      accounting and leak reporting remain exact.
      Done when: size-known groups allocate in batches and release wholesale where constructors/destructors permit; allocator accounting and leak reporting remain exact.

<!-- archived Dec 29 2026 by scripts/roadmap-archive.py -->

## A. Measurement, correctness and budgets (OM1–OM10)

- [x] OM9. Dynamic and indirect reachability behavior is gated (M).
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
      Dec 29, later, done, with BG520 fixed. tests/tooling/
      om9-dynamic-reach-check.sh with a compiler emitted from the tree
      (build/int/fid.exe): 24 ok and 0 failed on Windows x64 with zig
      cc, with the default pipeline and with FID_C_IROPT=0; 24 ok for
      x86_64-linux from Windows with zig cc (static musl, run in WSL)
      and with gcc 13.3.0 (the C compiled in WSL). The `global-init`
      decision: the mid-end inlines a small straight-line seed into
      the global's initializer and the program prints the right value,
      so the case now uses a recursive seed, which cannot be inlined
      and has to be kept by name, and a second case
      (`global-init-small`) asks only for the inlined one's output.
      The escape hatch, FID_C_REGISTER_ALL=1, is documented in
      docs/reference/optimization.md and is one of the gate's cases.
      The gate runs in CI since Dec 29 (main.yml: linux-core and
      windows-core).

## F. Portable linker dead stripping (OM51–OM60)

- [x] OM57. Unwinding, exceptions and panic metadata survive GC (M).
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
      Dec 29, later, done, with BG522 fixed. tests/tooling/
      om57-gc-metadata-check.sh with a compiler emitted from the tree
      (build/int/fid.exe), 0 failed on each run: Windows x64 (nested
      panic, foreign thread, stack overflow: same status, output and
      trace with GC and without; .pdata 6,336 bytes and .xdata 6,500
      bytes in both builds of the gate's panic program), x86_64-linux
      from Windows with zig cc (static musl) and with gcc 13.3.0
      (.eh_frame, __p_fns and __p_lt kept in both). The gate is wired
      into main.yml (linux-core and windows-core after the
      memory-maturity step, and both macOS C lanes), so a failure is
      diagnosed before a release. Not run anywhere yet: the two macOS
      lanes (no result from CI so far), Linux aarch64 and riscv64.
      Dec 30: the two macOS steps are out of main.yml again. In CI run
      52635353730 (main at 30a664e5) the gate stopped at its first
      build in the macOS arm64 C lane: macOS has bash 3.2, where an
      empty array under `set -u` is `target_flags[@]: unbound
      variable`, and the script had two more forms for GNU tools only
      (`sed -i` without a suffix, `\+` in a regex). The script has the
      portable forms now (the other lane did not get that far). With
      the C-built compiler of 1f29f594 (build/cbuild/out/fid-dev.exe)
      it passes again: Windows x64 with zig cc, 0 failed; x86_64-linux
      static musl with zig cc from Windows, 0 failed. What the macOS
      linker's dead stripping does to the traces, the crash handler
      and the unwind data is not known: no macOS was at hand. The gate
      is wired where it was run, linux-core and windows-core. Left: a
      run of the gate on a Mac, then its two steps back.

## K. Pruning validation and hardening (OM101–OM120)

- [x] OM118. Pruning is tier-one cross-platform (M).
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
      Dec 29, later, done. The driver has a `--record` mode (the live
      set of each case is rewritten from the compiler's C; the behavior
      is still checked). The corpus was recorded on Windows x64 with a
      compiler emitted from the tree after BG520's fix, then run
      without `--record` on Linux x86_64: natively in WSL, with a
      Linux compiler cross-emitted from the same tree and gcc 13.3.0.
      Both lanes pass 8 of 8 cases with the same live sets (hello 648,
      strings 648, maps 663, global-initializer 624, generic-instances
      648, dynamic-dispatch 649, extern-callbacks 653,
      runtime-vec-helpers 634 functions) and the checked-in behavior.
      The new sets, judged case by case: six runtime functions are now
      always written (__p_fn_start_at, __p_malloc_known and the four
      p_print_*_line); the mid-end inlines the small user functions
      nothing else calls (`measure` and the dyn object's drop of
      dynamic-dispatch, `slot` of extern-callbacks) and removes the
      instantiations the program never calls (`identity__i64` and
      `max_value__i64`: its literals are i32), and with them 1 to 25
      dead `Rc_*`, `Arc_*`, `Clos_*` and `hm_*` helpers. Every
      executable prints what the corpus says. The two lanes are in
      main.yml (linux-core and windows-core); neither has run green
      in CI yet, for reasons outside this corpus (linux-build's
      aarch64-windows lane; the OM132 step before it in windows-core).

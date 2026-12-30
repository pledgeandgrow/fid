# End Roadmap — Final-Gate Goals

> Finished goals are moved unchanged and with their IDs to
> [done/end-roadmap.md](done/end-roadmap.md) (1 on Dec 4 2026, CN7 on Dec 7).
> This file keeps the open and partly done ones.

> Goals moved here on Nov 22 because they are best done at the very end,
> once the compiler and stdlib stop changing: release cadence and LTS
> machinery, crater-style builds, soak tests, CI slowdown gates, docs and
> benchmark publishing, and hardware validation. Doing them earlier wastes
> the run — a soak or a reproducible-build record of a moving tree ages
> immediately.
>
> Each entry names the roadmap it came from; the source keeps a `[>]`
> pointer. When the tree freezes for a stable release, work the final-gate
> entries top to bottom. Continuing obligations run throughout development
> and across releases.

## Continuing obligations

These goals concern practices that must continue rather than features that can
be delivered once. ST4 and ST5 came from `competitive-roadmap.md`; CN3 came
from `cons-roadmap.md`. Their source roadmaps keep `[>]` pointers. The first
dated release, first LTS release or one all-green commit supplies the initial
evidence; the obligation then continues from release to release and commit to
commit. Keep their status and evidence here rather than duplicating them in
subject roadmaps.

- [~] ST4. A release every six weeks, on a date, whatever is ready (M).
      Nov 22 audit: PROCESS/FUTURE — the policy is written
      (stability.md:101-102) and four dated prereleases exist (v0.7
      through v0.8.2-unstable), but none demonstrates the cadence (9-week
      gap, then same-day tags) and release.yml (which would mechanize it)
      has 0 runs. Cannot be code-done.
      Done: the policy. Left: the first dated release.

- [~] ST5. Long-term support releases with security fixes (M).
      Nov 22 audit: PROCESS/FUTURE — the LTS policy exists
      (stability.md:103) but no LTS release can exist until releases
      accumulate; nothing to verify yet.
      Done: the policy. Left: the first LTS release.

- [ ] CN3. Every workflow green on one commit (M).
      Today: on e1115799 (Nov 28) `CI`, `Tier 1`, `Suite on every lane`,
      `Bare metal`, `Pages` and `Editors` failed, and `Tier 2`, `Cross` and
      `macOS native` had no result; only the `rust` job of `CI` passed.
      The runs started on 95f10537 had no result when this was written.
      PL2: 33 runs of `tier1.yml`, 0 success. PL3: 31 runs, 0 success. A3,
      N1, N2, N4 and N11 are marked done with "Left: a green CI run". After
      CN1 the steps known to be red are the formatter, the lint gate's
      baseline and the doc examples (CN86, CN89); `gates` fails on
      "Kill switches documented (RL19)" (CN17).
      Done when: `gh run list` shows every workflow in `.github/workflows/`
      green on one commit; the hash and the date are in this entry; PL2,
      PL3, A3, N1, N2, N4 and N11 close by it.

      Dec 1-2: every failing job of 53c6e0cf was traced to five causes:
      `stage0-check.sh` checked every host's seed against the Windows pin
      (fixed in the tree: per-host pin files); the seeds were too old to
      type-check the tree (re-pinned, CN1); `stdlib/optim.fd` named a
      variable `grad`, which fidesc cannot parse (renamed); `FID_NAT_OFF=
      dbginl` was missing from kill-switches.md (added); the `macos` job of
      `cross.yml` had no GNU `timeout` ("1560 did not build"; coreutils
      step added). The rest of the red jobs followed from `fid` not
      building. None of this is pushed yet; the next layer (suite failures,
      runner memory) shows only once `fid` builds in CI.

      Dec 5: the next layer is named. The committed tree does not pass
      its own secrecy analysis under ANY compiler (reproduced with the
      Nov 30 stage0 and with build/shared4 of Dec 3-4): since 095e215c
      ed25519_public_key (@declassify) passes its @secret seed by reference
      to ed_check_seed/ed_expand, and E059 forbids a secret reaching a
      reference parameter — `@declassify` declassifies the return edge only,
      it does not relax flows INSIDE the audited function, yet the E059 fix
      line itself says 'call X from a function marked @declassify'.
      Annotating the helpers is impossible: the taint then cascades through
      sha512_bytes, ed_slice and even Vec.get/set (verified). The fix is in
      compiler/secrecy.fd: a @declassify function must be an audited zone
      whose internal secret flows are unreported, with only the return edge
      declassified — or the ed25519/x25519 restructure the analysis demands.
      Until then every workflow fails at the same step: Build fid (one stage),
      E059 in ed25519_public_key lines 424-425. The qemu-kvm ubuntu-24.04
      failure of android.yml was fixed the same day (qemu-system-x86).
      Dec 5 addition — THE BOOTSTRAP PARADOX: the audited-zone fix was
      applied to compiler/secrecy.fd (the missing `!self.declassify` guard
      in sec_apply_summary, matching the guards sec_ret and the
      write-through-reference check already had) — and the verification
      build still failed with the same E059s. Reason: the secrecy analysis
      is frozen INTO the stage0 binary; the fixed secrecy.fd only takes
      effect in a compiler built FROM it, which stage0 can never produce
      because its own frozen analysis rejects the tree first. The fix
      cannot bootstrap itself. Escape paths, in order of preference:
      (1) strip the @secret/@declassify annotations from stdlib crypto
      LOCALLY (uncommitted), build stage1 with stage0 — no annotations, no
      analysis — then restore them and let the fixed stage1 build the real
      tree; annotations affect checking only, not codegen;
      (2) pin an older stage0 from before the secrecy analysis existed, if
      the tree still compiles under it (unlikely, the tree moves fast);
      (3) a compiler flag/env switch that disables secrecy analysis, if
      one is ever added — worth adding now exactly for this.
      The verification script is build/cnfix/sweep-native.sh; the failed
      build log is build/cnfix/verify-build.log.
      Dec 5 evening — PARADOX ESCAPED LOCALLY: escape path (1) works.
      A snapshot of compiler/+stdlib/ with every annotation token stripped
      (build/cnfix/snap) compiles under the pinned stage0 (EMIT_EXIT=0),
      giving build/cnfix/fid-fixed.exe — a binary whose secrecy analysis
      is the fixed audited-zone one. Gate result: `fid-fixed.exe check
      compiler/main.fd` on the REAL annotated tree prints `no errors`,
      zero E059 — the tree compiles for the first time since 095e215c.
      What remains is mechanical and cross-compilable from one machine
      (scripted in build/cnfix/verify-and-repin.sh): dump-c the real tree
      with fid-fixed, wrap, stage0-build-all.sh -> all six seeds (the
      macOS pair CN1 lacks included), upload to the `stage0` release,
      update the sha256 pins. CI then compiles the tree again.


### From compiler-roadmap.md

- [~] FC17. Run the machine-layer gate scripts in CI (M, test).
      tests/nattools has 105 gate scripts; only 8 are named by a workflow or script, so the allocator, splitting, argument-register and relink gates run by hand.
      Done when: a (nightly) workflow job runs every Linux-hostable gate, prints skips, and fails on any failure. Related: RL7, RL16.
      Dec 4 (written, not run): scripts/nattools-gates.sh runs every tests/nattools/*_check.sh, *_parity.sh and *_time.sh as `bash <gate> <fid>`, with a time limit each, prints PASS/FAIL/SKIP/TIMEOUT per gate and the totals, keeps each log, and exits 1 on a failure or timeout; tests/nattools/linux-skips.txt lists the 27 Windows, macOS/iOS and VM-only gates with the reason. verify-nightly.yml's `gates` job runs it on ubuntu with qemu-user and qemu-system, and uploads the logs; scripts/ci-wiring-check.sh requires it. Left: the first nightly run, and fixing or listing what it finds (gates written for a Windows host may assume WSL paths).
      Dec 18: the nightly `gates` job (scripts/nattools-gates.sh) failed on
      run 50012410373 (Dec 17) and 49809596591 (Dec 16). Its first runs exist;
      which gate fails is in the run's log.
      Dec 18: the nightly run 50257846974 (7ecb4894) names them: 36
      gates pass, 24 are skipped by the list, 2 time out and 43
      fail (argreg_dead_def, cb9_native_link, db6_eh, dbg_ct6,
      dbg_gdb, dbg_scopes, fc100_relax, fc95_aslr,
      fncache_hit_order, frame_values, image_same, isel_rules,
      isel_table, isel_tg1b, machine_batch4, 5, 7, 9 and 12,
      machine_bparams, machine_fcallee, machine_fncache,
      machine_fregs, machine_goals, machine_jtab, machine_mi14,
      machine_ra3, machine_ra7, machine_ra12_ra19, machine_sel,
      machine_sp16, machine_split, machine_switch_narrow,
      machine_tg17, par_emit, rl9_writer, rl9_writer_fixes,
      simd, simd_i64, simd_native, vectorize, vectorize_spill
      and wp6_args). Three were the runner's: fc100_relax and
      fc95_aslr need a Windows host and are now in
      tests/nattools/linux-skips.txt; dbg_gdb took the compiler
      the runner hands it for a target name (fixed), and a gate
      that prints a SKIP line and exits 2 is now skipped, not
      failed. Checked here with the Linux list: 3 skipped, 0
      failed. Left: the other 40 on a Linux fid (several stop in
      the C build under the runner's zig 0.16).

- [~] CN89. The formatter and the linter are clean on the tree (M).
      Finishes BG484.
      Today: CI's formatter step flags 9 to 17 files that sessions edit;
      BG484's new formatter style flags 67 existing lines; the lint gate
      needs a baseline of 62 modules to pass.
      Done when: `fid fmt --check` on `compiler`, `stdlib`, `tools`,
      `tests` and `examples` prints nothing; `fid lint` on the tree reports
      nothing without a baseline file; both steps are green on three pushes
      in a row.
      Nov 28 (measured with the tree's `fid emit` build, LIMIT=0): worse
      than the entry's "9 to 17" — 55 of 502 files would reformat, most of
      them files sessions are editing right now (reformatting them is
      merge noise; sequence after the in-flight batches land). Two
      findings beyond churn: tests/fmt/deref_after_block.fd — the
      formatter's own fixture — is NOT STABLE (formats differently from
      its _in file, and the two print different things), a formatter bug
      independent of the tree; and lint of stdlib completed at 247
      clean / 185 warnings / 5 unchecked of 437 modules — the gate's FAILs
      dominated by "new module" entries, because the baseline file has
      201 lines against a stdlib that has since more than doubled: the
      redness is a stale baseline more than a regression. Re-baselining
      accepts the warnings wholesale (the script warns: only after
      fixing, or as the state a release starts from); the honest order is
      fix first, baseline what remains deliberately.
      Nov 28 (late): the deref_after_block "formatter bug" was no bug —
      the fixture's expected file was never written (the BG494 session
      stopped mid-fixture); the input formats to itself and runs right,
      so the expected file is the input, now created — that cluster of
      fmt-check failures is gone. And the lint warnings turned out to be
      dominated by one honest pattern: redundant `use string;` / `use
      vec;` (auto-imported modules; the linter verifies the module still
      compiles without them) — 82 modules swept of them, each verified
      warning-free after removal (build/lint-sweep.log). What remains is
      the harder class: unused private functions (e.g. acme_cat), which
      are per-module judgment calls, not a sweep.

      Nov 29 sweep, second round: the gate-failing modules are fixed in
      the tree. vec is checked again — its standalone-check failure was a
      name collision: vec.fd's private vec_sift_down shadowed nothing
      because the resolver preferred core's private same-named helper
      (renamed to vec_sort_sift; the resolution-order bug is real and
      unfixed — a module's own private function should win over every
      import, and core's private names should not be visible at all).
      vfs's 23 warnings were interface-stub parameters (now underscored,
      the lint's own prescription), x509 and ~60 more modules were
      import ordering (the rule: core/vec/string first in that order,
      then alphabetical), dead private helpers removed (audio, jni),
      unused locals removed (haptics, iec61850). Two judgment calls
      stay warning-carrying by design: blas_cblas's CblasRowMajor-style
      constants and openadr's camelCase parameters mirror the external
      APIs those modules implement — renaming them would make the
      bindings lie about the spec they bind. The mechanical fixes are
      verify-checked per module; no reverts needed.
      Result: 392 clean / 41 warnings / 4 unchecked of 437 (was
      247/185/5 before the sweeps), and the gate's own comparison shows
      no module worse than the baseline — the gate passes without
      re-baselining. The 41 remaining warnings are the grandfathered
      baseline state; the 4 unchecked fail `fid check` standalone for real per-module
      reasons. Nov 29: two are fixed — math (the free vec3_sub was a
      real soundness hole of the stdlib-agent-bugs-1 class: the method
      vec3.sub mangles to the same name, so one silently replaced the
      other; the method covers the operation, the free function is gone,
      look_at uses it) and crypto_bind_unix (i32-vs-i64 comparisons of
      the BN_bn2binpad result, real type errors in dead-path code, now
      converted). train and nn_module are not small fixes: their E058s
      are trait-method calls through a type parameter (`m.logits(&x)`,
      `m.visit(&x)`), the generic-dispatch escape problem — the same
      epic as EV12's general case, and they compile fine in real
      programs because instantiation is monomorphic enough for the
      checker there. They stay unchecked, which the gate accepts.

      Dec 26, unused-import precision: typechecker.fd now collects marked
      type/value references throughout declarations and expressions, records
      generic-receiver method targets, registers trait ownership, and resolves
      method calls by receiver owner rather than bare method name. The focused
      regression is tests/tooling/lint-import-semantics-check.sh (methods,
      generic methods, types, generic types, constants, static methods and enum
      patterns must count; an actually unused import and a same-named local
      method must still warn). A narrow run loading the current checker source
      passed all nine fixture cases: seven semantic uses produced no
      semantic_def import warning, and each negative produced exactly one.
      The narrow os.fd source check also passed with zero type errors and zero
      typed_strings import warnings (514.460 s after an initial 300 s timeout).
      The old fid-dev control failed the six intended false-positive cases
      (4/10 including os.fd), confirming that the fixtures distinguish the fix.
      `release/fid-dev.exe check compiler/typechecker.fd`: no errors (5567 ms).
      Left: run the focused shell test with a compiler rebuilt from this tree,
      then measure `scripts/stdlib-lint-gate.py` against the unchanged baseline.
      The pre-change gate supplied with this batch was 487 modules,
      quadratic=814, unused=129, total=1238 against 925/92/1285: only unused was
      red. A source-CLI os.fd lint did not finish within 900 s, and rebuilding
      the compiler is outside this batch. Still needed after the fresh-binary
      focused test and measured gate: baseline-free lint and fmt across the
      tree, then three consecutive green pushes; do not re-baseline warnings.

      Dec 26, SAFE formatter sweep (existing fid-dev, FID_FMT_WIDTH=0): 6,311
      initially clean tracked files were checked; 3,420 were clean, 2,750 would
      reformat and 141 had formatter parse/lex errors (overwhelmingly intentional
      rejection fixtures). Retained changes are exactly 2,726 files: compiler 27,
      stdlib 38, tools 41, tests 2,600 and examples 20. Every retained file passed
      an immediate check and the final check, retained its verified hash and kept
      its comments (2,726/2,726); no file changed after verification. All 17
      tests/fmt write candidates were deliberately excluded: fixture-native
      validation passed 15/15 without formatting fixture inputs in place. Seven
      writes passed fmt -w but failed immediate reparse (test_i128_forms plus six
      numeric-suffix conformance files); all seven were restored to HEAD with hash
      guards, so they are not retained changes. Positive behavior checks passed
      6/6. Negative diagnostic checks passed 5/6: test_ai62_method_return_fail.fd
      unexpectedly compiled under the old binary (rc 0), while its formatter diff
      is whitespace-only, so this is not counted as a formatter regression. The
      current modified/untracked source set was checked read-only and never
      written: 96 remain non-clean (30 dirty and 65 untracked would reformat; one
      dirty parse error). No lint baseline changed. CN89 remains incomplete:
      baseline-free lint and three consecutive green pushes are still required,
      and the restored formatter defects and protected in-flight files remain.
      Dec 26 dual-compiler validation: `LIMIT=0 scripts/fmt-check.sh` fails with both compilers; 43 of 593 compiler/stdlib files would reformat in each run. The known-good compiler also makes `suffix_literals.fd` non-idempotent (`2i16` becomes `2 i16`), while the rebuilt compiler passes that fixture. Baseline-free lint and three consecutive green pushes remain unmet.

- [~] CN91. Every standard-library module is tested on every backend (M).
      Finishes LG3.
      Today: B11 (CI imports every module) and B12 (a test and a docs page
      per module) are marked done; LG3 records `check-stdlib.sh` at 390 of
      403 modules building; status.md: coverage is Windows x64 and Linux
      through C. The depth of the 403 modules was never measured.
      Done when: `scripts/check-stdlib.sh` reports 403 of 403 importable;
      each module's test file runs on `run`, `ccompile` and `emit` in CI;
      `veil` prints function coverage per module and the pages are
      published; this entry names the ten largest modules where no test
      calls half of the public functions.
      Dec 4 (written; run on `fid run` only): scripts/stdlib-coverage.py
      measures by a static scan (calls matched by name, so an upper
      bound; direct imports only) how many of each stdlib module's
      public functions the tests importing it call, and writes
      docs/stdlib/coverage.md (and build/stdlib-coverage.json). On the
      tree of Dec 4: 454 of 459 modules imported by a test, 8,252 of
      12,008 public functions (68.7%) called, 66 modules under half; the
      largest of those are core, units, ros2_msg, aarch64_sys, exi,
      ext4, nn_module, python, fat32 and rsa. The ten largest modules no
      test imported (term, conv, mmap, derive_json, async, slice, diff,
      https, wss, sha256) got tests/bootstrap/test_cn91_*.fd (136 of
      their 153 public functions called); 9 match their Expected block
      on `run` with build/r11/fid.exe, mmap is for the compiled backends
      only and not yet run. scripts/stdlib-backend-check.sh runs every
      test that imports a module on run/ccompile/emit/nat and writes
      build/stdlib-backends/results.tsv per module and backend; only a
      3-test smoke run on `run` was done (3/3). The scan found BG508.
      Still needed: the full backend run and its CI lane, the mmap test
      on the compiled backends, tests for png, jpeg, unicode_data and
      brotli_dict, veil per-module pages, `check-stdlib.sh` at every
      module; then [x].

### From llvm-roadmap.md

- [~] RL22. Two independent paths kept on purpose: our backend and the C path. A
      release ships only when both agree on the suite (S).
      Both paths exist (`ccompile`, `emit`). Nov 15: `AGREE=1
      scripts/suite-all.sh` fails when a test passes on one lane and fails
      or does not build on another; docs/reference/releasing.md step 2 now
      requires it. Left: a release run with it.

- [~] VF2. Random programs compared with an equivalent C program, built by Clang and
      GCC (L).
      Done (Nov 7): `scripts/fuzz/gen_vs_c.py` writes each program twice from
      one tree, in Fides and in C (the eight integer types with checked and
      `@wrapping` arithmetic, casts, shifts, the §4.1 precedence printed with
      the fewest parentheses, if/while/for/match, `if` values, structs,
      `Vec<i64>`, helper calls); the C is built with Clang (`zig cc` -O0/-O2)
      and GCC 15 (WSL, -O0/-O2), which must agree, then `run`, `ccompile` and
      `emit` must match. `triage.py` groups failures, `reduce.py` shrinks one.
      Run (seed 100, 60 programs): 47 agree, 12 differ, 1 C-oracle flake.
      Found M1 (same-width casts are the identity in run/emit), M7 (emit
      does not sign-extend a narrowing cast; seeds 103 and 137), M2 (nested
      `if` value typed void), M3 (println of a u64), E1, and the unreduced V1
      class (spurious and missed overflow panics in run/emit); see
      docs/verification/miscompile-log.md. Nov 15: GCC is the host's own on
      Linux and macOS (it was WSL only), and verify-nightly.yml runs 150
      programs a night against Clang and GCC on `run`, `ccompile`,
      `ccompile-O2` and the machine layer. Nov 17: V1 reduced (V1a-V1e
      filed), `--ext2` (`ffix` fixed-precision floats, `str_slice`/
      `str_byte_at`/str `==`/f-strings, a `_` arm), `--jobs`/`--log`,
      `scripts/fuzz/vf2_long_run.sh`; long run of 1002 programs on `run`
      against clang and gcc at -O0/-O2: 19 differ, all attributed. Left: the
      long run on `ccompile`, `ccompile-O2`, `--nat` and
      `emit:x86_64-linux` (docs/archive/verification/vf2-v1-long-run-2026-11-17.md).
      Alias RL1 (llvm-roadmap.md, was [~]), merged here Dec 4 2026. Its entry, as it was:
        RL1. Differential testing against LLVM: random programs (release VF1/VF2)
        built by every backend and by the C path through clang must agree on output
        and exit status (M).
        `scripts/fuzz/gen_vs_c.py` (VF2): each random program has an equal C
        program built by clang (`zig cc` -O0/-O2) and GCC; `run`, `ccompile`,
        `emit` must match it. Nov 15: `--backends all` adds `ccompile-O2`,
        `nat` (`emit --nat`), `emit:<target>` and `ccompile:<target>` for the
        three Linux targets (run under qemu-user, or WSL on Windows). Left: a
        recorded run with every backend (not run since this change).
        Nov 23 audit (fid-nov22.exe): the default run — 45 seeds, backends
        run/ccompile/emit — every seed ok serially (`CC="zig cc"`; the first
        run's 3 "differs" were OOM build failures under parallel load, all
        seeds' `run` output matches the C oracle). Left: the recorded
        `--backends all` run (nat + per-target lanes).
        Nov 29: a recorded `--backends all` run (all 11 backends, 16 seeds from
        1129, clang oracle, build/cn-surface/fid-cn4.exe, WSL Ubuntu-24.04 for
        the Linux lanes; build/cn-surface/rl1/rl1.log): 15 of 16 agree with C on
        every backend. Seed 1129 does not build on any backend: fid rejects it
        ("cannot compare i8 with i64" at `k8 >= v7 as i64`, where k8 is the
        variable of `for k8 in 0..4`), and `run` only "agreed" because its
        compile error and the C program both exit 1. Every fid back to 0.8.7
        rejects it: a range loop over literals types its variable i8, against
        the rule that a literal naming no type is an i64. Left: that typing (or
        the generator avoiding it), and a run with no seed that fails to build.
        Dec 4: the typing is fixed in the tree and in every compiler built since
        (fid-cn7, build/shared4): the variable of a range over literals (`for k8
        in 0..4`) is an `i64`, as the reference says, so seed 1129 type-checks.
        Left: the recorded 16-seed `--backends all` run again with such a
        compiler (stopped Dec 4 before it finished), with no seed that fails to
        build.
      Related, not merged (Dec 4 2026 review of overlaps): VF1 (this file).

- [~] VF3. Coverage-guided fuzzing of the lexer, parser, typechecker and every
      optimizer pass; no input may crash the compiler (L).
      Done (Nov 7): `scripts/fuzz/fuzz_frontend.py` mutates the suite (token
      edits, splices, cuts, deep nesting, odd bytes) through `fid check`; a
      crash, internal panic or hang is a finding (re-run to confirm); with
      `--cov-fid` (a compiler with VF8's counters) it keeps inputs that reach
      new IR blocks. Run: 1200 inputs, mutational (no coverage compiler built
      yet): one bug, F1 — no nesting limit in the parser, ~3000 nested
      brackets crash `fid` with a stack overflow. Nov 15: `--mode emit
      [--target x86_64-linux|nat]` gives the mutants to the whole native
      pipeline (the IR optimizer's passes and the machine layer's), and
      verify-nightly.yml runs `check` (1500) and `emit` (400) every night.
      Left: the coverage-guided run, long runs.
      Left: the coverage-guided run, long runs.
      Nov 22 assessment: `vf3-cov-run.sh` needs a fid built with the
      coverage counters (`--fuzz-cov`); SL13's note records that path
      still panicking on a double free in ccompile --fuzz-cov — blocked on
      that fix, not on effort. Not run today.

- [~] VF4. Run every optimizer pass on and off over the whole suite: output must not
      change (M).
      Done (Nov 7–8): `scripts/verify/variants.py toggle` — the iropt passes
      off at run time (`FID_IROPT_OFF`), the `PEIR_*` constants off in
      compilers rebuilt by `scripts/verify/build-variant.sh`; each test is
      built by both compilers, run when the binaries differ, and compared.
      Run (emit): inline, fold, dce, tailcall, gvn, licm each off over 53
      programs (the VF5 tests, 24 sampled suite tests, 20 generated): no
      output changed (two "builds with one compiler only" were a build
      flake under load, identical when rebuilt alone). Not run: the six
      `PEIR_*`/`PEIR_RANGES` variants — `dump-c compiler/main.fd` with the
      Nov 7 compiler ran out of memory each time it was tried beside the
      other sessions' work. Nov 15: `variants.py` exits 1 when an output
      changed (2 when a variant does not build), on Linux `emit` is the
      machine layer (a plain `emit` there is the C path, which runs no IR
      optimizer), and `.github/workflows/verify-weekly.yml` runs every
      run-time switch the source reads, and the ranges constant, off over
      120 sampled tests and 20 generated ones each week. Left: the five
      `PEIR_*` variants (pe_ir is Windows-only, the weekly job is Linux), the
      whole suite, a recorded run.
      the whole suite, a recorded run.
      Nov 22 assessment: the run-time-switch half is covered weekly; the
      recorded-run item still wants the five `PEIR_*` variant compilers
      (Windows-only pe_ir, so this host is the right one — one
      build-variant.sh build each). Not run today (host memory budget
      after the day's builds); the emit-lane suite result above
      (1631/1791 with fid-nov22) is the current pass-matrix datapoint.

- [~] VF7. Mutation testing of the compiler: a broken pass must fail a test (L).
      Verified Nov 15: the tool exists, `scripts/verify/variants.py mutate`
      (Nov 7; backend mutants added under RL11): eleven mutants (fold,
      gvn, dce, inline, ranges; two rules, two x86-64 encodings, the
      allocator's clobber sets), each a compiler built by
      `scripts/verify/build-variant.sh`; a mutant no test notices is
      reported SURVIVED. Nov 15: exit status 1 on a survivor, and
      verify-weekly.yml runs it over the VF5 and `test_verify_*` tests and
      20 generated programs each week. Left: a recorded run; mutants of the
      other passes.
      other passes.
      Nov 22 assessment: a recorded `variants.py mutate` run needs each
      mutant compiler built by build-variant.sh (one dump-c + C compile of
      the whole compiler per mutant — several GB and minutes each); the
      iropt-switch mutants need no build but the recorded run covers the
      built mutants. Not run today (host memory budget after the day's
      self-hosted builds); the weekly job keeps covering it.
      Alias RL11 (llvm-roadmap.md, was [~]), merged here Dec 4 2026. Its entry, as it was:
        RL11. Mutation testing of the backend: a deliberately broken rule or pass
        must fail a test (L).
        `scripts/verify/variants.py mutate` (VF7) had mid-end mutants only, two
        of them dead since the reformat (their text no longer matched). Nov 15:
        fixed, and five backend mutants added on the `nat` backend (`emit
        --nat` / `--target x86_64-linux`): a wrong rule `0 - x = x`, `x < x`
        true, x86-64 disp8 accepting 128, `cqo` as a nop, calls clobbering no
        register; `toggle` also tries every run-time switch from the source.
        Left: a recorded run (each mutant is a compiler build).

- [~] VF8. Line and branch coverage of `compiler/*.fd` over 90%, reported in CI (L).
      Verified Nov 15: `scripts/verify/cov_instrument.py` (a counter at
      every function and IR block of the compiler's C) and
      `scripts/verify/coverage.py` (per-module block coverage, which is
      branch coverage at the IR level; `--goal`) exist (Nov 7, RL12).
      Nov 15: verify-weekly.yml builds the instrumented compiler and puts
      the per-module report in the run's summary each week. Left: a
      recorded run, the 90%, line coverage (the generated C has no source
      lines).
      Nov 18: line coverage from the IR's source lines (FID_C_LINE_MARKS
      marks or -g #line, a counter per line, cov_instrument.py/coverage.py
      --goal-lines), the whole run in scripts/verify/vf8-run.sh with
      results in docs/archive/verification/vf8-coverage.md, check
      tests/tooling/vf8-coverage-check.sh. Left: the first recorded run,
      and the tests that bring each reached module to 90%.
      and the tests that bring each reached module to 90%.
      Nov 22 assessment: `vf8-run.sh` needs a fid built with the
      FID_C_LINE_MARKS instrumentation — another dedicated compiler
      build; not run today (host memory budget).
      Alias RL12 (llvm-roadmap.md, was [~]), merged here Dec 4 2026. Its entry, as it was:
        RL12. Line and branch coverage of `compiler/mir*.fd` and every target over
        90% from the suite and the fuzzers (M).
        `scripts/verify/coverage.py` (VF8): IR-block (branch) coverage of
        compiler/*.fd per module from an instrumented compiler. Nov 15: modes
        `emit:<target>` and `nat`, `--gen N` (the fuzzers' programs), and
        `--goal 90` failing below the goal for the machine layer (nat_ir.fd,
        nat_enc.fd, rules.fd, egraph.fd; there is no mir*.fd). Left: a run;
        the 90% itself; line coverage (the C carries no source lines).

- [~] VF14. AddressSanitizer, UBSan and ThreadSanitizer through the C path, in CI
      (release M8 is the start) (M).
      `scripts/sanitize.sh` (the tests through C under ASan and UBSan; needs
      clang with ASan, Linux or macOS) written Nov 4, not run. Nov 15:
      `SAN=thread` runs the programs that use threads, tasks and channels
      under ThreadSanitizer (a race report is a finding), and the
      `sanitize` job of verify-nightly.yml runs both every night. Left: the
      first runs and what they find.
      Nov 17: the first whole-suite run (1,118 programs under ASan + UBSan,
      90 under ThreadSanitizer: every program with threads, tasks, channels
      or atomics), with a one-stage build of the Nov 16 tree in WSL:
      docs/archive/verification/sanitizers-2026-11-17.md (findings, what was fixed,
      what is left).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      validated — sanitize-wsl.sh (gcc ASan + UBSan, JOBS=2) on the 18
      targeted tests: 16 clean; test_deref_minimal fails by design (a
      deliberate null store); test_fix_fnval_c_ptr prints the expected
      7/12/5 through C, but `fid run` prints nothing. Left: the whole-suite
      ASan and TSan runs were not repeated with this compiler.
      Alias RL15 (llvm-roadmap.md, was [~]), merged here Dec 4 2026. Its entry, as it was:
        RL15. Sanitizer runs of the compiler itself through the C path (ASan,
        UBSan), finding its own memory errors (M).
        Done (Nov 15): `COMPILER=1 scripts/sanitize.sh` builds fid's C with
        the sanitizers (build-variant.sh `EXTRA_CFLAGS`), then has it check,
        lower to C and interpret each test (`SELF=1`: compile itself); a
        report, or C text different from the plain compiler's, fails. Left: a
        run (Linux or macOS clang).
      Dec 18: the nightly run 50012410373 (Dec 17, becefc4c): sanitize-thread
      passes and fuzz passes; sanitize-asan shard 0 fails and shards 1 to 3
      are cancelled. The whole-suite sanitizer run has happened with a current
      compiler; the run's report tells whether shard 0 found something or its
      tooling failed.
      Dec 18: the nightly run 50257846974 (Dec 18, 7ecb4894): all
      four sanitize-asan shards ran to their end; 1,628 clean, 74
      failed, 903 skipped. The tooling worked. Of the 74: 64 differ
      from `fid run` in a plain C build as well (the interpreter is
      the reference: task order, and the native-only tests); 4 are
      sanitizer reports, three by design of the test (test_deref_minimal
      stores through a null pointer on purpose, test_span_double_free
      frees twice on purpose, test_alloc_oom_panic asks for
      0x4000000000000018 bytes) and one real, filed as BG513 (a string
      literal written without its header); 6 differ only under the
      sanitizers (test_alloc_owner_return, test_pe_alloc_owner_return
      and test_alloc_thread_heaps: the allocator under ASan's;
      test_async_caller_before_resume, test_mem_return and test_gat:
      not read). sanitize-thread, fuzz and soak pass; the gates job
      fails (FC17). Left: the three tests not read, and the reports
      the tests ask for on purpose listed as expected.

- [~] VF18. Sharded tests on thousands of task and thread interleavings (L).
      Done (Nov 7): `scripts/verify/interleave.py` runs
      `tests/verify/interleave.fd` (atomics, a mutex, a channel pipeline,
      parallel branches) on random CPU sets, with and without load, sharded
      over workers. Run: 300 runs each on ccompile and emit, one result, all
      totals right. Nov 15: the `interleave` job of verify-weekly.yml runs
      3000 runs on 4 shards each week. Left: that run recorded, async
      tasks, a controlled scheduler (it perturbs the OS scheduler; it does
      not choose switches).
      Nov 22 (run of record, build/interleave-linux/record-nov22.md):
      3000 runs on 4 shards each on ccompile and emit in WSL (kali,
      fid-nov22-linux): one distinct result each, PASS — 465 s and 422 s.
      The earlier Windows attempt's four "divergent" seeds were the
      host's page-file exhaustion (`Panic: could not start a thread`,
      WinError 1455 while spawning), not schedule faults; under WSL's
      memory budget none recurred. Left as before: async tasks, a
      controlled scheduler.

- [~] CN11. Conformance on every backend, in CI (M).
      Today: 1,618 of 1,618 conformance programs pass on `run` (Nov 28,
      the Nov 27 binary, 10 minutes at `-j 2`); 162 of 162 sampled programs
      on `emit`. The whole suite has no recorded run on `ccompile`, `emit`,
      `nat` or a Linux target, and the documents report `run` only.
      Done when: `python scripts/verify/expect.py --fid <release> --backends
      run,ccompile,emit,nat tests/conformance` reports 1,618 of 1,618 on
      each backend; it runs in `suite-all.yml` on every push; the four
      counts are in status.md.
      Dec 4 (written, not run): suite-all.yml has a `conformance` job on
      windows-latest (nat is `emit --nat`, Windows only, so the four
      backends run on one host): fid built in one stage, then
      `expect.py --backends run,ccompile,emit,nat -j 4 -q --summary`,
      the table in the run's summary and as an artifact; a failure fails
      the job. Wired in scripts/ci-wiring-check.sh. Left: the first run,
      and the four counts in status.md.
      Dec 18 (fid-patch/fid-29.exe; the tree of the moment, 1,930
      files): the `run` leg, `expect.py --backends run -j 4
      tests/conformance`, 1,897 of 1,930 in 136 s. The 18 are
      12 untracked files of other sessions (s3_2_shape_*,
      s4_2_tensor_*, s5_6_grad_of, s8_2_panic_confined_to_task,
      s10_1_spawn_closure_nonsend, s11_jni_annotation,
      ra_graphcolor), 5 files other sessions modified in the
      tree (the four i128 and u128 files and
      s10_1_spawn_closure_value_rejected) and
      s6_match_int_partial_rejected (FC39, a known gap: the
      same with release/stage0/fid.exe and fid-1308). Left: the
      ccompile, emit and nat legs on a quiet machine, then the
      four counts in status.md.
      Dec 26 validation: CI run 51953998225 on commit fce017f4 fails before the conformance stage; `windows-core` is red and 16 downstream jobs are skipped. There is still no passing four-backend run or four counts in status.md.

- [~] CN16. The backends agree on every program of the suite (M).
      Today: each suite program is compared with its expected text on each
      backend; no run compares the backends' outputs program by program.
      MI5's whole-suite comparison (Nov 27): 1,287 same, pe_ir wrong on 6,
      `--nat` wrong on 6, neither builds 21. On Nov 23 the interpreter was
      the wrong one on 10 of 44 known gaps.
      Done when: `fidesc test --compiler <fid>` (or `suite-all.sh`) prints,
      for every program, which backends disagree; on the release compiler
      the count outside `tests/conformance/known-gaps.txt` is zero; the
      table is kept with the release.
      Dec 26: a three-program `suite-all.sh` comparison with the release
      compiler found 3/3 `--nat` passes, 0/3 pe_ir passes and 3 disagreements
      (`build/end-suite-smoke/report.md`); every pe_ir process exited 126.
      `file` identified its default `emit` output as Mach-O x86_64, not PE.
      The fid-dev control passed 3/3 on both lanes with no disagreement
      (`build/end-suite-dev-smoke/report.md`). Left: repair/rebuild the stale
      release compiler and run the complete suite with a fresh release
      compiler; these smokes are not whole-suite evidence.

- [~] CN18. The miscompile log has no open row (M).
      Today: `docs/verification/miscompile-log.md` lists 14 of its 22
      wrong-code rows as open (M1, M3, M4, M7, E1, M12 to M14, M20 to M25),
      several "fix written" and none of those in a built compiler; 3 of 5
      wrong rejections, 5 of 6 rows where the reference and the compiler
      disagree, 6 of 7 under failure, and one compiler crash. VF10 lists
      D21 and D22 as open, and both tests pass on `run` and `emit` on Nov
      28, while reference.md still says the compiler "does not do this
      yet" (§4.6) and sorts string keys "as words for now" (§13.3).
      Done when: every row has a test that passes on every backend or is
      reclassified with the reason; no row says open; VF10, VF19 and RL18
      close; the two sentences of the reference are corrected (CN83).
      Dec 3: partly. One row stays open: D20, `i128`/`u128` computed on
      64 bits (`compiler/ir.fd` maps them to `IrType::I64`, known-bugs
      2c.10; every backend works on one word), a redesign. Every other row
      is fixed with a named test or closed with the reason; the RL4 gate
      checks 90 fixed entries, 0 without a test. With build/tf-fix the
      repros of all rows and the 111 conformance/bootstrap tests the log
      names were run on run, ccompile, emit and `--nat` first; the rows
      that still failed were fixed: M20 (`as dyn` copies the struct,
      lower.fd), OW4 (a bare `{ }` block drops its variables, lower.fd), N1
      (a shadowed module function read as a value is renamed too,
      compiler.fd/mono.fd), `for` over a `str` (ran no iteration; now a
      type error, typechecker.fd; M13's repro used one), C5 (region
      arena out of memory: panic, exit 1, codegen_c.fd), C7 (pe_runtime
      connect cut by a timeout block; https.fd bounds its connect).
      Checked with build/shared/fid-dev.exe (tree of Dec 3 20:47):
      tests/verify/bugs plus the five test_cn18_* tests 48 of 49 on the
      four backends (d20 fails); c7_connect_blackhole.fd on ccompile, emit
      and nat (cut at 2.0 s; emit took 21 s before); leak gate 21 of 22
      (rc_auto fails the same with build/tf-fix; ow2, ow3, ow4, ow6 new and
      pass); conformance on run 1,853 of 1,856 (no new failure);
      tests/bootstrap on run 2,571 of 2,648, 14 fixed and 1 new failure
      (test_lang_features walked a str, changed to `str_bytes`); `fid
      check` of tests/bootstrap: no test newly rejected but
      test_cn18_for_str_fail and test_sandbox_crypto_fail (another goal's
      capability check); `check compiler/main.fd` clean. VF10 closed, VF19
      and RL18 notes; reference §4.6 and §13.3 corrected (D21, D22), §5.4,
      §5.1 and the dyn bullet of §2 updated. Not run: C6's clock jump and
      C7's Linux partition (no C compiler in WSL here). Left: D20; dyn
      values are not freed (proposal 0009: test_trait_object --leaks 4
      blocks, was 2).
      Dec 4 (build/shared4): dyn values are freed (proposal 0009): `RC_DYN` in
      lower.fd gives a `dyn` variable an owner that is dropped at its scope's
      end (core `Dyn_drop_box`, the interpreter's no-op replaced), and a `dyn`
      method's owned result is dropped at the end of its statement.
      `test_trait_object --leaks` frees every block; tests/leaks/dyn_values is
      new; leak gate 23 of 23 (rc_auto passes now too); s8_3_dyn_value_owned
      on the four backends. Two older miscompiles found by CN51 are fixed
      (miscompile log M27, M28) and one on `--nat` written (M29, not yet
      built). Left: D20 (`i128`/`u128` on 64 bits), a redesign.
      Dec 4 (written, not yet built or run): D20's runtime half,
      `stdlib/wide.fd` (a two-word `W128`; checked, wrapping, division,
      shifts, compares, decimal text) with `test_d20_wide_lib.fd`, and the
      lowering design in docs/proposals/0010-wide-integers.md (lower a
      128-bit value to that struct and each operator to a core call, so
      the four backends need no change). The lowering itself is not
      written; D20 stays open.
      Dec 26 validation: the static miscompile gate passes: 100 fixed entries have tests, none lacks one, and all 10 earlier entries name tests. D20 is now marked fixed with directed four-backend evidence, but its entry still lacks full suite, leak and fixpoint runs; CN18's every-backend/every-row condition and its related goals therefore remain unclosed.

- [~] CN39. Compile memory is measured and bounded (M).
      Today: no goal measures it. `fid check` about 550 MB (SP17); the
      arena build peaks at about 14.3 GB against 6.5 GB plain (SP11); the
      function-cache writer holds a 1 GiB vector (RL14); a `fid` built by
      `fidesc` needs more than 16 GB to self-compile (CB8).
      Done when: the peak commit of `check`, `dump-c` and `emit` on
      `compiler/main.fd` and on the 1M-line program is in `docs/perf/`,
      each under 8 GB; a check fails CI when one grows by more than 25%.
      Dec 2: partly (docs/archive/perf/compile-speed-2026-12-02.md). New
      `bench/compile-mem.sh` (peak commit on Windows through `bench/peakmem.py
      --commit`, peak resident size elsewhere; fails over CAP_MB, default
      8192, or on growth over LIMIT_PCT, default 25, against
      bench/compile-mem-baseline.txt or, with `--ab`, against BASE_FID on
      the same machine); bench.yml runs it `--ab` (base and head fid in
      turn). Two causes fixed: `fid check` no longer lowers a program that
      cannot take a lock (CN34), and ICF (iropt.fd iro_fold_identical) no
      longer keeps every candidate's serialized IR, one i64 per byte. Peak
      commit, HEAD snapshot, before (release/fid.exe) -> after: `check
      compiler/main.fd` 2,708 -> 1,150 MB; `dump-c compiler/main.fd` 3,220
      MB; `emit compiler/main.fd` 4,190 MB; `emit` 25k lines 1,606 -> 711
      MB; 100k lines: check 664 -> 556, dump-c 755, emit 5,371 -> 1,723 MB;
      1M lines: check 2,922 -> 2,915 MB, dump-c 4,451 MB. Left: `emit` of the
      1M-line program, not measured: at 13.5 MB per 1,000 lines it would
      take about 14 GB, more than this machine had free (47 GB limit, 36 GB
      committed by other sessions) and over the 8 GB bound; what holds it is
      the lowered IR of the whole program through iropt and pe_ir, and the
      checked AST, which cmd_build keeps alive to the end (main.fd: the PE88
      fallback lowers `program` again). The `--ab` step has not run in CI
      yet.

### From optimisation-roadmap.md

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
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): tests/tooling/om91-opt-suite.py --run --modes run,emit: 110 ok,
      0 failed. The first run had 3 failures, both in the tooling: the runner
      did not honour `// Expected exit:` (om2_panic.fd ends in its panic, exit
      1) and had no way to keep a test off the interpreter (om2_sockets.fd:
      `fid run` opens no TCP socket since FC77). It now does (`//@
      needs-native: yes`). Wired as the `opt` job of
      .github/workflows/verify-nightly.yml; scripts/ci-wiring-check.sh: every
      gate is wired. Left: the first nightly run after a push, then [x].
      Dec 26 validation: nightly run 51924262212's `opt` job passes, so the scheduled execution requirement now has positive evidence. The current inventory discovers 51 tests (17 C-backend positive, 24 midend mode-matrix, 6 midend positive and 4 reach structural), but zero negative tests. The required positive/negative/mode-matrix corpus is therefore still incomplete; a green nightly alone does not satisfy Done-when.
      Dual-compiler corpus run: known-good and rebuilt each report 88 ok and
      1 failed; the sole failure in each is the harness timeout on
      `om170_narrow_arithmetic.fd`. Its focused interpreter run passes with both
      compilers (known-good 264.8 s, rebuilt 267.0 s), as recorded under OM170.
      The corpus therefore has no demonstrated compiler-specific difference,
      but OM91 stays partial because the required negative corpus is absent.

- [~] OM92. Differential fuzzing covers optimized C output (L).
      Today: fuzzing exists elsewhere, but optimized/unoptimized C-output
      equivalence is not continuously fuzzed.
      Done when: generated or mutated programs compare whole versus optimized
      C behavior for a fixed large seed corpus, minimize failures, and file
      miscompile rows with reproducing pass modes.
      Dec 23: `scripts/fuzz/end_om92_c_fuzz.py` gives each deterministic
      `gen_programs` seed a whole-C reference and an `--iropt` lane with the
      same pruning and C optimization settings, compares stdout and exit
      status, and retains build/program results for every difference. It can
      rerun named `FID_IROPT_OFF` modes to identify passes that mask a failure
      and shrink the program while preserving both sides' original results.
      Findings keep source, commands, per-mode logs, a JSON manifest, pass
      attribution and the optional reduced repro.
      `scripts/fuzz/test_end_om92_c_fuzz.py`: 6/6 offline tests pass;
      `py_compile` and `git diff --check` pass. There is no real corpus result
      yet: this host has no zig, gcc or clang on PATH, which the driver now
      rejects up front rather than reporting every seed as invalid. Left: run
      fixed large plain/rich corpora with a C toolchain, triage and file any
      findings with their reproducing pass modes, and keep the reduced cases.

- [~] OM95. Optimization does not explode compile time or memory (M).
      Today: C compilation of very large units already forces `-O0` fallbacks;
      extra analysis can make self-hosting worse.
      Done when: compile-time/memory budgets exist for the corpus and compiler
      itself; optimized small-program builds stay within 20% of baseline unless
      a measured runtime/size win justifies them; large-program fallback is
      explicit.
      Dec 26: `scripts/end_om95_budget.py`, integrated into
      `tests/tooling/om10-c-modes-bench.sh`, compares pruned, iropt, size and
      all with whole, enforces the 20% compile-time/C-compiler-memory limit or
      a measured runtime/size win or dated explanation, and checks the explicit
      -O1/-O0 large-unit retry ladder. All 10 offline acceptance/rejection
      tests pass. Left: the first real nine-program C-mode and weekly runs;
      the full corpus was not run in this batch, so no real corpus result is
      claimed.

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
      Dec 18 (the same build; `fid profile` of bench/fides: fib,
      loop and sieve, 2,349 samples; hashmap and tmpstr ran under a
      millisecond and gave none): the samples sit in main (1,973),
      fib (360), vec_fill_at (15) and Vec_drop_inplace (1);
      counting a sample for every frame of its stack adds only
      Vec_init_filled (15). No runtime-call helper of the hot list
      is in the samples: the hot helpers are folded into their
      callers (Vec_get, Vec_push and the rest the C generator
      writes inline), and the runtime-call class of HashMap_get,
      HashMap_insert, HashMap_contains, p_print_* and p_to_str has
      nothing to answer to in this corpus. Left: a profile of a
      program that calls them (a HashMap or string bench long
      enough to sample).

- [~] OM196. Optimization memory has a hard budget (M).
      Today: memory pressure is discovered through failed self-hosted builds.
      Done when: pass-level and total peak memory are recorded on compiler-sized input; budgets protect a 16 GB runner and this machine's commit-charge constraint.
      Dec 26: `scripts/end_om196_memory.py` records resumable JSON, TSV and
      Markdown measurements through `bench/peakmem.py --commit`, with an 8192
      MiB default hard cap and 25%/64 MiB attribution and regression limits.
      On/off deltas are explicitly whole-process attribution, not literal
      in-pass allocator high-water marks. All 8 offline tests pass. A real
      hello/fold smoke passed with base 135364 KB, fold on 138956 KB, fold off
      138944 KB and a 12 KB delta. Left: the compiler-sized full-pass run and
      its first weekly hosted result.

### From target-roadmap.md

- [~] PL2. Tier 1: Windows x64, Linux x64, macOS ARM64, Linux ARM64 (release F4–F8)
      Nov 22 audit: the three Nov 22 blocker fixes are in the tree
      (cross-test HOST_ARCH; native_debugger PTRACE_GETREGSET;
      pe_win_stat st_dev/st_ino). Precise gap: a green tier1.yml run has
      never happened (33 runs: 30 cancelled, 2 failed, 0 success) and
      macOS ARM64's self-hosted fid dies in the 3-stage fixpoint
      (CB8/2g.79) — the single blocker also behind PL7 and PL6's iOS.
      (XL).
      Nov 17: scripts/tier1.sh (lanes, expected-fail, binaries) per
      platform; .github/workflows/tier1.yml on windows-latest,
      ubuntu-latest, ubuntu-24.04-arm, macos-15; scripts/lane-skips.txt
      for tests a target cannot run; dynamic binaries without a qemu
      loader are SKIP; bin-target-check.py fails runtime names imported
      from a shared library (docs/reference/tier-checks.md). Left: green
      full runs on all four (validation run and CI).
      Nov 22: two blockers fixed on this machine. pl2-lane-skips-check
      failed on a real aarch64 host (ubuntu-24.04-arm): cross-test.sh
      dropped the qemu runner on `uname -m`, ignoring HOST_ARCH, so the
      stand-in ELFs were exec'd directly (rc 126); the runner now follows
      HOST_ARCH and the check forces x86_64 — PASS in WSL. A smoke tier1
      (c and pe lanes PASS on Windows) exposed an `--nat` lane bug:
      fs_copy_file onto itself returned 0 and emptied the file —
      pe_win_stat never filled st_dev/st_ino, so pe_zc_same_file always
      said different files; pe_win_stat now fills them through
      GetFileInformationByHandle (import slot 80); `self: 27 true` on
      the --nat lane with a fid-dev rebuilt with the new import, and
      the focused tier1 lane passes. Third blocker: the arm64 runner
      itself failed cargo build — src/native_debugger.rs used the
      x86-only PTRACE_GETREGS; it now uses PTRACE_GETREGSET/NT_PRSTATUS
      on aarch64 (cargo check --target aarch64-unknown-linux-gnu PASS,
      in the worktree). Left: green full runs
      on all four; macos-arm64 has no machine here (CI's macos-15).
      Dec 29, triage: tier1.yml no longer exists (merged into main.yml
      on Dec 5, 7e707bac); the tier-one runs are its jobs, and no tier
      has a green full run. On main at d7df3543 (run 52610193191):
      windows-core stops at its 14th step, the mid-end corpus (OM132):
      209 ok, 12 failed, every failure an exact-IR assertion whose
      block and instruction counts moved since Dec 26 (dce, devirt,
      dse, fold, gvn, inline, licm, paramrange, and two `alloca` lines
      of sra) while every program prints its expected output; the 22
      steps after it, the suite among them, have not run since.
      linux-build stops at its aarch64-windows lane (4 programs did
      not build), and that skips linux-core and the lanes that need
      it. linux-arm64 runs the whole suite: on the native backend 8
      programs fail (test_bg228_task_arg_owners,
      test_bg386_fnvalue_array, test_bg418_c_global_array,
      test_bg421_wasm_callptr_array, test_fix_fnval_result,
      test_i128_basic, test_isel_fnval_sret,
      test_midend_inline_closure) and on the C lane 3 more
      (test_bg354_ws_handshake_reply, test_lib_ws, test_ws), which
      pass on the native backend. The two macOS C lanes were
      cancelled by the next push each time, before they finished.
      First items, in order: judge and re-record the 12 IR
      assertions, then see what the rest of windows-core does; the 4
      aarch64-windows build failures; the eight aarch64-linux native
      failures (five are function-value and i128 code generation);
      then one uninterrupted run for the macOS lanes.
      Dec 30: the first run with the OM9 and OM57 steps (52635353730)
      showed two regressions of that wiring: the OM57 step stopped in
      both macOS C lanes (bash 3.2; the step is out of those lanes
      again, OM57's entry says why), and the Editors job's last step
      failed on Emacs 30.2 (fixed; probe run 52643866644 is green).
      Found locally, not in CI: the emit lane (`fid emit`) fails
      test_task_panic_many with a C-built reference as with an
      emit-built one, because the built program's stderr is garbled
      (BG524); windows-core runs its suite 19 steps after OM132, so CI
      has not shown it since Dec 26.
      Dec 30, later: windows-core runs its OM9 and OM57 steps green
      now (run 52647373194, steps 14 and 15) and stops at OM132 as
      before; linux-core needs linux-build, which fails at its
      aarch64-windows suite step, so its OM9 and OM57 steps have not
      run in CI. BG524 is fixed on the Windows emit lane (its entry);
      on x86_64-linux the same test garbles its reports and exits 1
      without "after scope". verify-selfhost.sh against its baseline,
      on the committed tree with either compiler: 10 regressions, all
      stale tests. test_irverify: the IR verifier's messages carry a
      phase prefix its strings lack (15 of 20 sub-checks). test_lower
      and test_mut: they call Lowerer_add_extern_1, gone from lower.fd
      since Dec 17. test_parse_par: it times out under the interpreter.
      The comptime oracle is 40/40 twice.
      Dec 30, 04:05, the whole of run 52647373194 (1ce5bb93), its
      names in that run's logs: c:x86_64-macos 1679 passed, 14 failed,
      4 did not build; c:aarch64-macos 1679 passed, 12 failed, 4 did
      not build; native:aarch64-macos 1627 passed, 9 failed;
      c:aarch64-linux 1677 passed, 11 failed, 4 did not build;
      native:aarch64-linux 1643 passed, 8 failed; c:aarch64-windows 4
      did not build. Three tests fail in all three of those jobs:
      test_bg418_c_global_array (it fails under a Windows `fid emit`
      here too), test_i128_basic and test_midend_inline_closure; the
      four function-value tests (test_bg386_fnvalue_array,
      test_fix_fnval_result, test_isel_fnval_sret,
      test_bg421_wasm_callptr_array) on the two aarch64 jobs.

Dec 30, after the notes above: `test_bg418_c_global_array` is fixed
(BG526): an array literal whose first element is negative was copied as
the bytes of an `[i8; N]`, on every lane, `fid run` included; it passes
on run, ccompile and emit here now, and the emit lane's other verdicts
are unchanged (151 of 156, the same 3 failed). `test_i128_basic`,
`test_midend_inline_closure` and the four function-value tests are as
above.
### From external-roadmap.md

- [ ] **AD18. A bug bounty** (from competitive "Set aside").

- [ ] **AD19. A qualified toolchain process** per IEC 62304, ISO 26262 or DO-178C,
      through a certification body (from release L5, competitive "Set aside";
      XL, external).

- [ ] **AD5. A real production service of ours**, on Fides, with its incidents
      written up (from competitive AD5; L).

- [ ] **AD20. A community forum** (Discourse or similar) and **Discord/Matrix** for
      real-time chat (from roadmap.md L10F). GitHub Discussions exists
      (competitive AD9).
  - [ ] Exit criterion (roadmap.md L10): an active community, forum and chat.

- [ ] **AD23. A foundation, full-time staff, conferences** (from competitive "Set
      aside").

## Strict-end verification and evidence

These are one-time assurance gates for a release or production claim, not
continuing obligations. Their full source entries and nested actions are
preserved here. CN20 and OM220 are 1.0 evidence; AD17 gates production-ready
wording and keeps the former external roadmap's non-blocking status for stable
1.0 itself.

### From external-roadmap.md

- [ ] **AD17. Independent security review** of the compiler and the runtime before
      anything is called production ready (from release J9, competitive "Set
      aside"). The internal evidence index is prepared at
      `docs/security/review-index.md`; the review itself needs an outside
      party: not done and not claimed.
  - [ ] External security audit of the compiler (from roadmap.md L10G).
  - [ ] Audit region safety: can it be bypassed? Our own evidence: competitive
        VF11, release M.
  - [ ] Audit capability security: can unprivileged code reach IO/FS/Net?
  - [ ] Audit the effect system: can effects be hidden?
  - [ ] Audit FFI: can unsafe C code bypass Fides safety? `fid audit` lists what
        a program reaches (release M10).
  - [ ] Publish the audit report.

### From llvm-roadmap.md

- [~] CN20. Twenty-four hours of fuzzing, nothing found (M).
      Today: VF1 to VF7, VF15, VF17 and VF18 are partly done. The former VF3
      blocker, a double free in `ccompile --fuzz-cov`, did not reproduce with
      the Dec 25 C-built `release/fid-dev.exe` (`fid 0.8.9+dev`, source
      `e77935f769cf+changes`). The current compiler source's existing 2g.83 fix
      refills `program.funcs` and `program.impls` in place through
      `fzc_refill_funcs`/`fzc_refill_impls`; no duplicate compiler change was
      made. `tests/tooling/cn20_fuzz_cov.fd` exercises both lists: seven blocks
      were instrumented and C generation completed before the deliberately
      unavailable C compiler was reported, with no double free. The generated C
      contains coverage-hit calls.
      Dec 26: `scripts/fuzz/cn20_release.py` defaults to 86400 seconds after a
      real preflight (fresh release compiler, `fid fuzz`, reduce/replay, three
      IR seeds and C builds of the three Fides tools), gives every nightly/IR
      round distinct seeds and artifacts, and fails closed on short, aborted,
      incomplete, zero-round and finding-bearing runs. Its 9 offline acceptance
      checks pass. `tests/tooling/cn20-fuzz-smoke.sh` also passes: reduction
      preserved `CN20_REDUCE_KEEP` on replay, IR seeds 1..3 passed on Windows
      x64, and all three tools built with `--nat` before a one-seed plain/rich
      interpreter-only nightly reported zero disagreements. The nightly tools
      now share the 180-second program timeout, sanitizer build failures are
      findings rather than silent skips, and the native tools no longer need
      libc `getcwd` (Git Bash cwd paths are normalized for Windows).
      Strict release command:
      `python3 scripts/fuzz/cn20_release.py --fid release/fid.exe --out build/fuzz/cn20-release-YYYYMMDD`.
      `summary.json`, `report.md`, command logs and per-round artifacts record
      the evidence; a short or local no-C smoke can never close CN20.
      Done when: `tools/fuzz_nightly` runs 24 hours against the release
      compiler on the three backends with zero crashes, zero programs whose
      output differs between backends and zero accepted programs that then
      fault; the corpus is kept under `tests/fuzz/`; a reduced case of
      every finding is a bug entry; RL11 and VF3 close.
      Left: no release campaign has been started. A fresh release compiler
      must complete the exact 86400-second command above with zero findings;
      retain the accepted corpus, reduce/file every finding, and record the
      full RL11 run. Elapsed release evidence, corpus retention and any finding
      handling remain open.

### From optimisation-roadmap.md

- [~] OM220. Optimized Fides has public end-state evidence (L).
      Today: performance and size evidence is spread across changelogs, benchmark notes and partial measurements.
      Done when: one reproducible report compares Fides unoptimized, Fides optimized, C, Rust and Zig on fixed semantic benchmarks across tier-one targets, including binary size, runtime, compile time, memory and correctness evidence; the roadmap is updated from that report.
      Dec 26: `scripts/end_om220_report.py` fixes and hashes the hello, fib,
      loop and sieve corpus, records exact commands and toolchains, and compares
      native and C-route Fides unoptimized/optimized with C, Rust and Zig. It
      records correctness, compile time/memory, binary bytes and three-run
      runtime/memory/spread; `scripts/end_om220_wsl_cc.sh` is the Linux-GCC
      adapter, and native macOS ARM64/Linux ARM64 result documents can be merged.
      The public report is `docs/verification/om220-end-state.md`; its 21 offline
      acceptance/rejection tests pass. On Windows x64 and WSL Linux x86_64 with
      the same fid (commit e77935f7, SHA-256 e48ca10c...), 56 lane rows contain
      44 correct measured rows (132 runtime samples), 12 explicit unavailable
      rows and no failed or wrong-output row. Left: Zig on both hosts, native
      Linux Rust, and the macOS ARM64 and Linux ARM64 runs. The report therefore
      says INCOMPLETE with 14 blockers; no end-state completion is claimed.

## Outside parties, adoption and organisation (from external-roadmap.md)

These goals need an outside party, money, or people using Fides. As in the
former external roadmap, they do not block a release unless an entry says
otherwise. Their IDs, alias notes and nested actions are preserved.

### Production use

- [ ] **AD16. A first company running Fides in production** (from competitive
      AD16; XL, not only effort).
  - [ ] Find 3 companies willing to pilot Fides in production (from roadmap.md
        L10H).
  - [ ] Document use case, results, lessons learned.
  - [ ] Publish the case studies.
  - [ ] Exit criterion (roadmap.md L10): at least 3 production case studies.

### Community and adoption

- [ ] **AD14. Ten external projects** built on Fides (from competitive AD14; XL,
      not only effort).
      Alias CN96 (cons-roadmap.md, was [ ]), merged here Dec 4 2026. Its entry, as it was:
        CN96. Ten packages that are not the author's demos (M).
        Part of AD14.
        Today: the `pacts` index holds one package, `textkit` (Nov 21). AD14
        "Ten external projects" is not started; ST6: no public Fides project
        is known besides this repository's fixtures.
        Done when: the index lists at least ten packages, at least five by
        other people, each with CI that builds with the release compiler;
        `ark install` of all ten works on Windows, Linux and macOS in CI.

- [ ] **AD15. Ten contributors** outside the core (from competitive AD15; XL,
      not only effort).

- [ ] **AD12. A public launch** once the beta gate is met, with honest limits
      (from competitive AD12; M).
      Alias CN98 (cons-roadmap.md, was [ ]), merged here Dec 4 2026. Its entry, as it was:
        CN98. A launch that can be checked (M). Part of AD12.
        Today: 35 stars, 0 forks, 1 to 6 downloads per prerelease (Nov 28).
        AD12 "public launch" is not started. benchmarks.md invites
        corrections, and no post points to it.
        Done when: one post on the website, then one on an aggregator, states
        the language's rules with links to the conformance tests and to the
        benchmark tables reproduced by `bench/run.sh` on a quiet machine; it
        names the open goals of this outside-parties section as they are; this
        entry records stars, forks and downloads a week later.

### Teaching and the book

- [ ] **AD21. University course** (from roadmap.md L10I):
  - [ ] Course materials at university level.
  - [ ] Topics: systems programming, memory safety, capability security, effect
        systems.
  - [ ] Lab exercises, using the playground.
  - [ ] Partner with at least one university to teach it (also the L10 exit
        criterion).
  Dec 7: the repo side is verified — `python3 tests/course/check_labs.py
        --structure-only` passes 13/13 labs, and lab01 runs clean with
        release/fid.exe (13 weeks of notes in docs/course/, 13 labs with
        starter/solution/expected.txt). Still open: a university partner
        (external).

- [ ] **AD22. The book in print**: free online, paid print and ebook (from
      roadmap.md L10B). The book itself, `docs/book/`, is code-side work
      (competitive AD6).

### Infrastructure

- [ ] AD24. Dedicated benchmark and fuzzing machines (from competitive "Set aside").
      Provisioning and funding require an external owner; the repository can
      prepare repeatable workloads, but cannot supply dedicated hardware.

### Contributor evidence (from cons-roadmap.md)

- [ ] CN99. A contributor who is not the author gets a patch merged (M).
      Today: the repository has two contributor names, the author's and a
      bot's; 0 forks; four issues carry `good first issue`, all four the
      author's internal to-dos; CONTRIBUTING.md exists and no workflow
      follows it.
      Done when: the steps of CONTRIBUTING.md (install, build the compiler
      from source, run one test, send a change) are followed verbatim by a
      workflow on a clean runner; ten issues carry `good first issue` with
      the test that must pass; one pull request from someone who is not
      the author is merged, and this entry links it.

## Release commitment: 0.9.0, then stable 1.0

The next release, **0.9.0**, is the hardening release for the gaps identified
in the December 1.0-readiness review. Its scope is: all required hosted CI
and release-candidate gates green; deterministic bootstrap and caches;
24-hour and week-long service soaks; independent-project compatibility runs;
compiler memory and incremental-build improvements; generated-code
performance with published comparisons; real platform validation for every
platform advertised as supported; signed and verifiable release artifacts;
complete public documentation examples; and external pilots with their
resulting correctness and usability fixes.

**Stable 1.0 does not ship with silently unresolved open or partial one-time
final-gate goals.** Every such goal included in the 1.0 contract, whether in
this file or another roadmap, must be completed with its acceptance evidence,
or be explicitly and publicly descoped from 1.0 with the reason and the release
that will own it. Continuing obligations stay visible with their current evidence
and next action; their continuing nature does not itself block a release. Goals
in the outside-parties section retain their original non-blocking status unless
an entry explicitly says otherwise. This file remains the checklist; moving a
one-time item to `done/` needs the evidence its own Done-when clause requires,
not merely an implementation.

## From competitive-roadmap.md

- [~] ST6. Before each release, build every known public Fides project, as Rust's
      Nov 22 audit: mostly done — scripts/crater.sh + projects.txt +
      baseline.txt (saved Nov 17 from the 0.8.0 fid; the "no baseline"
      Left is stale) + the crater job in release.yml:222-254. Precise
      gaps: projects.txt holds only this repo's own fixtures (no known
      external project yet), and release.yml has ZERO runs ever — all
      four tags were cut without the gate.
      crater does (L).
      Done: the rule. Nov 15: the list, `scripts/crater/projects.txt` (local or
      git source, command, files), and `scripts/crater.sh`, which copies or
      clones each, runs `ark install` where there is an ark.toml, builds each
      file (`check`, `run` or `ccompile`) and fails on a file that built with
      the last release (`scripts/crater/baseline.txt`) and does not now; the
      `crater` job of `.github/workflows/release.yml` runs it with the new fid.
      Left: no public project outside this repository is known, so the list
      holds this repository's examples and tests/projects; the first baseline
      (`scripts/crater.sh --save` with a release's fid).

- [~] ST10. Signed checksums for every download (S).
      Nov 22 audit: mostly done — release.yml:278-299 makes SHA256SUMS
      over installer+tar.gz+docs and attests provenance per file; the
      root SHA256SUMS is tracked (1fee238) and v0.8.2 carries the asset.
      Precise gaps: never proven on a real release (release.yml 0 runs;
      nothing signed to verify), and Authenticode still has no
      certificate (FIDES_SIGN_PFX).
      Done: `SHA256SUMS` and a Sigstore build provenance attestation per archive in `release.yml`. Left: proven on a real release.
      Nov 15 (checked): that release.yml was gone — commit 9f2ba40 (Nov 2)
      deleted it and build-installer.yml, and it never had an attestation
      step. A new `.github/workflows/release.yml` builds the installer and the
      Linux archive, writes `SHA256SUMS` over both and one
      `actions/attest-build-provenance` attestation per file, and attaches
      them to a draft release of the tag; `scripts/release-checksums.sh`
      stays for a local build. Left: proven on a real release; Authenticode
      signing of the installer needs a certificate (installer/build-installer.sh
      `FIDES_SIGN_PFX`).
      Alias CN8 (cons-roadmap.md, was [ ]), merged here Dec 4 2026. Its entry, as it was:
        CN8. Signed, checkable downloads (M).
        Today: ST10: `SHA256SUMS` and a Sigstore attestation are written into
        `release.yml` and were never produced on a real release; there is no
        Authenticode certificate. BG366 (installer), BG323 (`.fd`
        association) and BG485 (the Linux archive ships no docs) are partly
        done. ST4, ST5 and ST6 wait for a dated release, an LTS release and
        a public project to build.
        Done when: one release carries `SHA256SUMS` and an attestation that
        `gh attestation verify` accepts; the Linux archive carries the docs;
        BG366, BG323 and BG485 close; status.md says in one line that the
        installer is unsigned, or it is signed; ST10 closes.

**Acceptance:** two years of releases with no unannounced break.

## Track AD — Real use

Only this produces true production years. It starts now, at small scale.

**Using it ourselves**

- [~] BM9. CI fails on a slowdown over 5%, per benchmark (release D7, tighter) (M).
      Done (Nov 4): `bench/check.sh` fails on a slowdown over `LIMIT_PCT` against
      `bench/baseline.txt`. Verified Nov 15: `.github/workflows/bench.yml`
      already ran it in CI (base commit records, head checked, 10%). Nov 15:
      `check.sh --ab` runs the base and head executables in turn on the
      runner and re-measures a program over the limit before failing;
      bench.yml now uses it with `LIMIT_PCT=5`. Left: CI runs to show 5%
      holds without false failures; the BM3/BM4 sets in the gate
      (`SUITES="game work"`) once they have built.

- [~] BM10. A public page of results over time, losses included (M).
      Verified Nov 15: docs/benchmarks.md is that page (Nov 2, 3 and 15
      runs, weak spots, a corrections policy). Nov 15: `bench/history.sh`
      adds a run's tables to it unchanged, newest first. Left: on the
      website, and kept up (the weekly Linux tables are artifacts, added by
      hand).

**Acceptance:** anyone can reproduce every number with one command.

## Track OP — Optimizer

Today the native path keeps most values in stack slots (seven callee-saved
registers hold the hottest values), runs a small IR optimizer and leaves floats
in memory. This track is where most of the speed is.

**Foundations**

- [~] AD13. Publish the benchmarks (BM10), and invite corrections (S).
      Done (Nov 15): `docs/benchmarks.md` (a page of the site): what is
      measured and how to reproduce it, every result in the repo (Nov 2,
      Nov 3, a Nov 15 run through C on a busy machine), where Fides loses,
      and a corrections section pointing to GitHub issues. Left: putting it
      online (AD2's hosting), a quiet-machine run with native numbers and
      the spread (BM8), results kept over time (BM10).

- [~] SL19. Every public function documented with an example that runs in CI (L).
      Nov 22 audit: mostly done — scripts/doctest.py + tools/doctest.fd,
      CI-wired (ci.yml:123,:128, enforced by ci-wiring-check.sh CU7);
      737 /// Example: blocks over 147 files (was 528/31). Precise gap:
      examples on the rest (quic.fd 0, fs.fd 1, ~6000 pub items) —
      mechanical writing, no code or CI work left.
      Dec 7: added `/// Example:` blocks to the fs.fd functions that lacked
      them (fs_exists, fs_file_size, fs_read_bytes) and to 6 quic.fd
      functions (quic_slice, quic_varint_encode, quic_varint_decode,
      quic_pn_length, quic_version_supported, quic_aead_key_len). All pass
      `python3 scripts/doctest.py stdlib` with release/fid.exe (fs.fd #0-#3
      and quic.fd #0-#5 all "ok"). The 4 doctest failures (channel.fd,
      half.fd #11, tensor_index.fd) are pre-existing and unrelated.
      Done: `scripts/doctest.py` extracts `/// Example:` code blocks from
      .fd sources and runs each as a program through `fid run` — CI-gatable
      (exit 1 on any failure); `(native only)` marker skips FFI examples on
      the interpreter. Nov 15: 528 examples (519 run, 0 fail, 9 native
      only) over 6706 pub items; each checks its result with `assert` or
      `assert_eq` (doctest.py looks only at the exit code). The 31 most used
      modules have an example for nearly every public function: string, vec,
      collections, iter, fmt, math, json, encoding, path, time, datetime,
      sort, set, queue, stack, bigint, decimal, regex, hash, random, result,
      csv, uuid, semver, url, log, metrics, bits, bitset, args, env. Writing
      them fixed `utf8_encode` for U+0080-U+00FF, `random`'s state (a `pub
      const` never advanced: every `uuid_v4()` was the same), `bit_mask(63)`,
      `fmt_bytes`, and the smallstr and rope lengths. Left: the other
      modules; examples on methods (doctest.py reads `/// Example:` at
      column 0 only); doctest.py's failure line is the first `[build]`
      line rather than the error.
      examples (`scribe` renders docs only).
      Alias CN86 (cons-roadmap.md, was [ ]), merged here Dec 4 2026. Its entry, as it was:
        CN86. Every example in the documentation runs (M). Part of SL19.
        Today: CI's doc-examples step is red on recent runs. SL19 is partly
        done: `quic.fd` has 0 examples, `fs.fd` 1, about 6,000 public items
        in all; `tools/doctest` runs the `/// Example:` blocks.
        Done when: every fenced Fides block in README.md, `docs/guides`,
        `docs/reference` and the book compiles with the release compiler,
        and each block with a stated output prints it; the step is green in
        CI; SL19 covers the 50 most used modules.

- [~] VF16. Week-long soak tests of a service under load, with flat memory (release
      I6 is 24 hours) (M).
      Done (Nov 7): `scripts/verify/soak.py` runs `tests/verify/soak_service.fd`
      (HTTP head parse, JSON, a bounded cache) and fits the memory slope of
      the second half. Run: fails at once — L1, ~3.9 KB leaked per request on
      the C path, out of memory after ~1 M requests (15 s); `fid run --leaks`
      names the sites. Checked Nov 16 by reading: L1 was measured on Nov 7,
      before ownership (proposal 0004, Nov 8) made the lowering drop every
      string, Vec and map it names (the sites `--leaks` listed are core's
      and the lowering's: String_slice, concatenation, int_to_str, the Vecs
      of http_parse_head and json_get_*); http.fd and json.fd keep no string
      outside it, and core's HashMap_remove and Vec_clear drop what they
      remove. Nov 16-17, a real socket server under load
      (`scripts/verify/soak_http.py`, docs/verification/soak-http.md): it
      leaked per request on kept-alive connections; found and fixed Nov 17
      (docs/verification/soak-http.md: a handler's result called
      through a function value, and `hc_text`, each kept a second owner).
      After it `soak.py` and `soak_http.py` are flat; a 30-minute socket
      soak took 10.1 million requests, 0 failed, at 6.0 MB (slope -0.04
      MB/hour). Left: the 24-hour run (started Nov 17 16:46,
      build/soak-http-24h/) and the week-long run.

## From release-roadmap.md

- [~] G4. `fides-os` builds with the released compiler, in its own CI (M).
      Nov 15: fides-os builds with `fid` (`emit --boot --load 0x1000000`):
      minimal.fd prints "Hello from Fides OS!" and the shell kernel reaches
      its prompt under QEMU. Its CI (fides-os .github/workflows/build.yml)
      builds fid from pledgeandgrow/fid and boots both; done when it has run
      green there. GRUB from an ISO, user mode, disk and network are not
      tested.
      Nov 22: the released `release/fid.exe` emitted the current shell kernel
      (439,736 bytes); QEMU booted it and printed `Fides OS v0.1` and the
      shell prompt. The public `pledgeandgrow/fides-os` repository currently
      has no GitHub Actions workflows, so the required own-CI run is absent;
      this used the current worktree with uncommitted kernel edits, not a
      clean checkout. Leave partly.

**Acceptance:** a kernel boots and prints under QEMU, from a clean checkout.

## Track H — Concurrency

- [~] I6. A sample service survives a 24-hour load test (M). A short run:
      160,000 requests stay at 5.2 MB with `http_serve_scoped`. The harness
      exists: `scripts/verify/soak.py` (--duration 86400) samples memory and
      heartbeats of `tests/verify/soak_service.fd`, an in-process request
      loop (no socket). Nov 16-17: `scripts/verify/soak_http.py` soaks the
      service over real sockets (docs/verification/soak-http.md); its
      per-request leak on kept-alive connections is fixed
      (docs/verification/soak-http.md), and a 30-minute socket soak
      passed flat: 10.1 million requests, 0 failed, 6.0 MB, slope -0.04
      MB/hour. Nov 22 audit: the recorded `build/soak-http-24h/` result
      directory is absent, so there is no 24-hour result to verify. Left:
      a 24-hour run and a rerun with the release compiler of this tree.
      Keep partial.

## From roadmap.md

- [>] Real hardware testing (QEMU ARM64, QEMU RISC-V, real UEFI firmware) → merged into CN15 (cons-roadmap.md), Dec 4 2026; its text is kept there.

## Moved here on Dec 4 2026 from competitive-roadmap.md

> These goals kept their IDs and their whole text; competitive-roadmap.md keeps a `[>]` line for each.

### Track BM — Measure honestly (competitive)

- [~] BM5. Service benchmarks in the TechEmpower style: plaintext, JSON, database,
      with the client on a separate machine (M).
      Nov 22: the suite exists — bench/service/ (plaintext, json, db,
      queries; Fides native and through C, Go, Node; load client wrk or
      load.py; `serve`/`load` split for a client on another machine over
      HOST/PORT). Verified locally: scripts/service-bench-check.sh PASS
      (selftests agree; fides-c, go and node answered every test right,
      2 s each: plaintext/json/db/queries ~33k/30k/29k/20k req/s for
      fides-c on a busy Windows machine). Separate-machine client
      verified Nov 22: load.py in WSL drove the Windows fides-c server
      over TCP — plaintext/json/db/queries
      17.8k/24.4k/14.9k/15.9k req/s, every reply checked. Weekly CI step
      exists (verify-weekly.yml under wrk on Linux) but has no run yet.
      Left: a real database server (the documented deviation — the
      World table is in memory) and native fides on Windows (pe_ir
      lacks p_signal_check/p_signal_register).
- [~] BM6. Compile-speed benchmarks: hello world, 10k, 100k and 1M lines, clean and
      one-line change (M).
      Done (Nov 15): `bench/compile-speed.sh` with `bench/gen_lines.py` (the
      same program of N lines in Fides, Rust, Go, C++ and Zig, every
      function reachable): `fid check`, Fides native and through C, and each
      rival in debug mode, clean and after a one-line change; `SIZES` up to
      1M; weekly on Linux (hello, 10k, 100k). Left: a recorded run, the 1M
      size measured. Nov 17: 1M measured in part (docs/benchmarks.md): fid
      check 3422 s, rivals 82-185 s, the native build stopped after 5.5 h;
      through C and the change row not run.
- [~] BM8. Runs on Windows and Linux, on a quiet machine, several runs, with spread
      reported (M).
      Done (Nov 15): run.sh gives the spread of the runs beside each best
      time and the load average before and after; on Linux "Fides native"
      is the machine layer (`--target x86_64-linux`; it was the C path
      there); `.github/workflows/verify-weekly.yml` runs every set on Linux,
      best of 5, tables kept as artifacts. Left: a quiet-machine Windows run
      and the first Linux run, published.

### Track ST — Stability and process (competitive)

- [~] AD3. `fides-os` as a standing test of bare-metal work (release G4) (M).
      Nov 22 audit: mostly done — bare-metal.yml's fides-os job (weekly
      + dispatch) + scripts/fides-os-boot.sh + the Nov 17 boot doc exist;
      the standing test works as designed (the first dispatch reported
      drift correctly). Precise gap (external): pledgeandgrow/fides-os
      @main no longer compiles against current fid (fat32/proc/p_malloc
      signatures) — a green run waits on that repo catching up.
      Nov 17: scripts/fides-os-boot.sh boots minimal, shell (banner,
      command list, prompt) and shell-input (echo and mem typed through
      the PS/2 keyboard via QEMU sendkey, timer ticking); bare-metal.yml
      fides-os job on push, PR and weekly, its stage-0 step scoped to what
      building fid reads (FROM=compiler/main.fd); 3/3 locally
      (docs/archive/verification/fides-os-boot-2026-11-17.md). The 4 `guard`
      statements in compiler/ that stopped stage 0 are renamed
      (`FROM=compiler/main.fd scripts/stage0-names-check.sh`: PASS, Nov 18).
      Nov 22: in CI the fides-os job is correctly skipped on push events
      (weekly/dispatch only). The `qemu` job is green again (bare tests
      build — run 44974093228). The fides-os job ran for the first time
      on dispatch run 44974711969 and correctly reported fides-os's own
      drift: pledgeandgrow/fides-os@main no longer compiles against this
      fid — vfs fat32_read_file/fat32_create_file signature changes,
      sched proc_set_priority/PROC_ZOMBIE/PROC_STOPPED/SIGKILL gone, and
      new `p_malloc needs unsafe` safety errors. The standing test works
      as designed; a green run now waits on fides-os catching up to the
      current compiler (work in that repo), plus FIDES_OS_TOKEN if it is
      private.
- [~] AD4. Every internal tool that can be in Fides is (M).
      Nov 22 audit: mostly done — 12 tools/*.fd; ported per
      docs/reference/internal-tools.md: release_notes, release_checksums,
      macho_check, fuzz_triage, doctest + ark/scribe/veil (+ the installer
      flip, AD1). Precise gaps: doctest.fd differs from doctest.py in
      --emit mode (no "native:" summary line, 2/3 differ), and ~20
      drivers remain (scripts/fuzz/*, scripts/verify/*, enc-oracle,
      tests/harness.rs, verify.sh family).
      Done (Nov 15): `docs/reference/internal-tools.md` lists every script and tool
      and what keeps it out of Fides. Ported, with the same output as the
      originals (kept): `tools/release_notes.fd` (scripts/release-notes.py)
      and `tools/release_checksums.fd` (scripts/release-checksums.sh); Nov 16,
      `tools/macho_check.fd` (scripts/macho-check.py) and
      `tools/fuzz_triage.fd` (scripts/fuzz/triage.py). Left:
      most drivers need a process API with timeouts, kill and parallel
      children; the
      shipped ark, scribe and veil are still the Rust ones (AD1).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — the process API with time limits (stdlib/process.fd
      process_spawn, process_wait with a timeout, process_run_argv) is
      there: test_process_spawn matches its 13 lines on run, ccompile,
      pe_ir, --nat and x86_64-linux (WSL). Left: the doctest driver port
      fails tests/tools/doctest/check.sh (1 same, 2 differ: in --emit mode
      tools/doctest.fd lacks scripts/doctest.py's 'native: ...' summary
      line); only 2 of about 25 drivers are ported; the shipped ark, scribe
      and veil are still Rust; WASI and macOS not run.
      Nov 24: the check is clean — tools/doctest.fd tracks each native
      example's build route (emit, or the C-route fallback with emit's
      error) and prints the 'native: N built by emit, M by the C route
      after emit failed' summary, '  C ROUTE' lines and the verbose
      '(native, <route>)' tag, like doctest.py. check.sh: 3 same, 0
      differ. Nov 25: scripts/verify/cov_instrument.py is ported as
      tools/cov_instrument.fd and tests/tools/cov_instrument/check.sh
      passes against Python — plain generated C, line-marked C, #line
      form, sparse-#line form, --self-test and the missing-argument exit:
      6 same, 0 differ. Left of the audit: the remaining drivers to port;
      the shipped ark/scribe/veil are still Rust until a release rebuild.
      Nov 25 evening: 25 more ports, each with a tests/tools/<name>/check.sh
      that runs the original and the port with the same arguments and
      compares stdout, exit status and the files written (all pass, built
      with `fid ccompile`; docs/reference/internal-tools.md has a paragraph
      per tool). Gate and verify: expect, leak_check, stale_cache_test,
      rules_smt, compile_gate (+ bench compile-check), me_measure,
      nat_gate, pass_matrix, variants, coverage, chaos, soak, interleave,
      enc_oracle, gen_brotli_dict. Fuzzing: fuzz_gen (802 programs
      byte-identical; tools/py_random.fd is CPython's MT19937, so a seed
      names the same program), fuzz_vs_c, fuzz_frontend, fuzz_parsers,
      reduce, fuzz_nightly. Target runners: cross_test, wasm_test,
      bare_qemu_test, sanitize. Left: tools/fuzz_triage.fd predates
      triage.py's Nov 19 changes (majority result without a .want, the
      "environment?" group, M24/M25 hints), so fuzz_nightly's check is 1
      same, 1 differ; `--gen` in variants and coverage; the lanes this
      Windows machine cannot run (qemu-user, WSL, QEMU boots, ASan/TSan,
      the @cfg(unix) code of chaos/soak/interleave); clean-bootstrap,
      build-variant, repro, verify.sh/verify-selfhost.sh, tests/harness.rs
      and bench/run.sh, which internal-tools.md lists as not ported and
      why. Eight tools reach getcwd, local time, sockets or affinity
      through their own extern "C" blocks (no stdlib call yet), so they
      build with ccompile, not `fid run`.
      Dec 4 (written, not built or run): tools/fuzz_triage.fd has
      triage.py's Nov 19 changes: a seed without a .want is compared with
      the majority of its backends (else the most common finished result,
      else run's), machine-side failures (timeout, out of memory, a C
      compiler that could not start) are grouped as "environment?" and
      listed at the end, the M24/M25 and q4/q8 hints, addresses as 0x in
      the stderr key line, "want"/"expected" in place of "C". Left:
      tests/tools/fuzz_nightly/check.sh (1 same, 1 differ before) to
      show 2 same.
      Dec 18 (build/goal-triage-1218/fid-patch/fid-29.exe):
      tests/tools/fuzz_nightly/check.sh: 1 same, 1 differ. The runs
      and the kept files are the same (seeds 7 and 8, plain and
      rich); the triage step differs on seed 8, whose program the
      compiler refuses (`if 87 > 214 {`, BG514): triage.py groups it
      with seed 7 under `...: no errors (N ms)` and prints want
      '15822'; the port prints the error's text and want ''. Left:
      which of the two is right for a seed that does not compile,
      then the port or the script; and `--gen` in the variants and
      coverage ports.

## Moved here on Dec 4 2026 from release-roadmap.md

> These goals kept their IDs and their whole text; release-roadmap.md keeps a `[>]` line for each.

### Track A — Release foundations (release)

- [~] A4. The suite runs on the self-hosted compiler too, not only `fidesc` (M).
      Done: `fidesc test --compiler release/fid.exe`. Nov 16: in CI weekly
      (verify-weekly.yml `suite-fid`, Linux and Windows, normal and
      expected-fail). Left: its first results; on every push it is too slow.
      `tests/` parity is a local script today.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — the midend group's stage-0 part holds:
      `scripts/stage0-names-check.sh` passes on its 14 files (and on all
      494), and the frozen fidesc's `dump-ast` parses all 14 (ir_ser.fd
      builds ExternDecl with ExternDecl_new). Left: A4 itself, the suite
      run by fidesc's harness with fid as the compiler (normal and
      expected-fail), still has no first result (not run: a multi-hour
      job on a shared machine); the other groups' stage-0 blockers were
      not checked.
      Dec 18: the weekly suite-fid job has run: on Dec 12 (run 48995222855)
      windows-latest fails and ubuntu-latest is cancelled; on Dec 5 (run
      47505864514) both fail. So the suite on the self-hosted compiler runs in
      CI and does not pass yet.
- [~] A11. `verify-selfhost.sh` baseline restored (S). Saved at 36/47 on all three
      backends. Left: the 11 others are old debugging probes (`probe_*`, removed names,
      the old `str` rule) or run the compiler inside the interpreter, which is slow.
      Nov 18 (stage 0 of Nov 16): survey with `scripts/verify/selfhost-survey.sh`;
      two stale tests fixed (test_mono, test_compiler), the others pass on the
      working tree; the five slow in the interpreter are listed in
      `tests/selfhost/interp-slow.txt` and get `LIMIT_SLOW` (1200 s) in
      verify-selfhost.sh (docs/archive/verification/a11-m7-lint-mixed-2026-11-18.md).
      Left: with the final compiler, `LIMIT=1200 ./verify-selfhost.sh`, then
      `--save` the baseline.
      Dec 26 validation: the full dual-compiler gate was not run because its Windows C lane requires the unavailable zig toolchain. The latest weekly `suite-fid` jobs (run 51917622033) fail on both Linux and Windows; no final-compiler 47/47 baseline or `--save` evidence exists.

### Track D — Native performance (release)

- [~] D9. `emit` of hello world under 0.5 s: stop re-checking the stdlib on each
      build, by caching its checked form (L).
      Done Nov 4: core.fd is checked once per (compiler, core.fd) pair, a stamp
      in the temp directory skips its bodies after. Hello-world timing not
      re-measured.
      Measured Nov 6: 3.2–3.7 s (front end 2.2 s, then lowering and codegen of
      the whole stdlib). Left: the checked stdlib cached in a binary form
      (competitive CS2) and lowering only what is reached.
      Dec: `fid emit hello.fd` = 2.57 s on this machine (fid built from
      this tree) — improved but still 5x the goal.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — `d9-emit-time-check.sh` (RUNS=3) passes: the cache key is
      the executable's hash on a development build, and pruned and
      unpruned emits match `fid run` on 5 programs. On a busy machine: a
      fresh emit of hello 1.6 s, a rebuild after an edit 1.3 s, up to date
      0.28 s. Left: the 0.5 s target (the lowered stdlib is not cached); a
      RELEASE=1 build (the `src-` cache key); cross-test x86_64-windows and
      x86_64-linux against FID_PE_PRUNE=0.
      Nov 22: the lowered-IR cache was built out and measured, and stays
      OFF by default. Best of 5 (loaded machine, -O2 fid, `emit --nat`):
      plain hello 3403 ms warm vs 3321 no-cache, a `use vec` hello 3433 vs
      3373 — replaying a lowered IrFunction costs about what lowering it
      does (both build the same Vec/Inst objects), and the declaration
      salt, the per-function AST keys and the rewrite of core's 11.4 MB IR
      eat the rest. Landed while measuring: FID_IRCACHE=off/0/no/none/
      false really turn it off (they were read as file paths),
      FID_IRCACHE=auto picks <TEMP>/fid-irc[p]-<hash>.bin with pruned
      (emit) and full (run/dump-c/ccompile) builds in separate files, a
      per-entry check word (format ver 3) stops a torn or damaged file
      from replaying silently wrong IR, FID_IRCACHE_STATS=1 counts
      (tests/tooling/ircache-check.sh gates it). The 0.5 s target needs a
      cheaper artifact than lowered IR, or a faster lower().
      Alias SP3 (llvm-roadmap.md, was [~]), merged here Dec 4 2026. Its entry, as it was:
        SP3. `fid emit` of hello world under 0.5 s, then under 0.1 s (release D9):
        today the front end takes most of it (M).
        Measured under competitive CS1: 631 ms with the binary stdlib and
        the function cache warm (-O2 compiler; front end 138, lower 185,
        mid-end 256, native 43 ms). Left: both targets; lowering and the
        mid-end are now most of it.
        Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
        partly — the whole mid-end works only on what main reaches (e-graph
        functions on hello `--nat`: 152 of 834; a sample 58/54 same), but an
        uncached `emit hello --time` takes 1.0–1.2 s on a loaded machine
        (iropt ~180 ms, lowering ~270, native code ~300). The check script's
        "4 ms" was a cache hit, and its hello expectation is wrong. Left:
        0.5 s, then 0.1 s.
        Nov 23 audit (fid-nov22.exe): 1761 ms total — front end 730
        (typecheck 271, mono 340), lower 259, iropt 177, native code 503.
        Both targets unmet.
        Nov 27 gate (stopped part way; gcc -O2 builds of the Nov 25 and Nov 27 trees,
        scratchpad fb3/fb4 fidg.exe, measured on the same machine):
        `emit hello --no-cache`: total 891-1071 ms, wall 1057-1228 ms (before
        997-1086 / 1322-1405); mono 37 -> 10-13 ms (mono.fd skips bodies it
        cannot change), native code ~240 -> 170-205 ms; build/emit exit right
        after the image is written (main.fd g_main_fast_exit, FID_NO_FAST_EXIT=1
        off). Image identical with FID_MONO_FULL=1. Left: 0.5 s; lowering
        (280-420 ms) and iropt (~200 ms) are most of it.
      Alias CN33 (cons-roadmap.md, was [~]), merged here Dec 4 2026. Its entry, as it was:
        CN33. Hello `emit` under 0.5 s (M). Finishes D9, CS1, SP3.
        Today: 0.93 to 0.96 s on Nov 28 (loaded machine), 0.89 to 1.07 s
        `--no-cache` in the Nov 27 entry of benchmarks.md; D9's Nov 27 note
        puts about 0.6 s of a fresh emit inside the compiler's own timing
        instrumentation. The targets are 0.5 s cold and 0.1 s warm.
        Done when: `bench/compile-check.sh` and the D9 check pass on the
        quiet machine: cold under 0.5 s, a second emit under 0.1 s; the
        stage times are in this entry.
        Dec 2: not met; measured (docs/archive/perf/compile-speed-2026-12-02.md).
        `FID=release/fid.exe tests/tooling/d9-emit-time-check.sh` (RUNS=5):
        fresh emit of hello 684 ms (FAIL against 500), a rebuild after an
        edit 626 ms, an up-to-date emit 79 ms (the "second emit" half holds).
        Best stage times of that run: front end 114 ms (typecheck 50, stdlib
        34, mono 6), lower 152, prune 10, iropt 192 (paramrange 75 of it on
        an earlier run: the range analysis of every function that calls an
        internal one, about 950 core functions for hello), native code 137,
        write 1; about 80 ms of process start and exit outside them. This
        work's changes do not touch hello's emit (a build with them, part -O1
        part -O0, takes 713 to 765 ms against 656 to 670 ms for
        release/fid.exe in the same minutes). Left: lowering and iropt
        re-do the ~1,100 functions of core on every build (CS1's note: a
        lowered-IR cache measured slower than lowering on Nov 22), and
        paramrange could look only at the functions the build keeps.

## Moved here on Dec 4 2026 from cons-roadmap.md

> These goals kept their IDs and their whole text; cons-roadmap.md keeps a `[>]` line for each.

### A. Truth first: bootstrap, CI, release (CN1–CN10) (cons)

- [~] CN1. A stage 0 that builds the current source, on every host (M).
      The pinned stage 0 (the `stage0` release: `fid-linux-x64` of Nov 22,
      the five others of Nov 26 and 27) stops at `dump-c` on
      `compiler/typechecker.fd:19789`,
      `self.scope_linear_vars.get(si).len()`, with "no method 'len' on
      struct 'LinearVarStack'":
      `type LinearVarStack = Vec<LinearVar>` (`typechecker.fd:780`), an
      alias nested in a `Vec`, in BG416's code (e1115799). `Build fid (one
      stage)` dies there on Linux and on Windows. Not filed in any roadmap.
      Two things, both: re-pin, and find why the Nov 21 compiler does not
      resolve an alias nested in a `Vec` at a method call.
      Today: `scripts/stage0-build-all.sh` cross-builds the six seeds
      `scripts/stage0-fetch.sh` expects (`fid.exe`, `fid-windows-arm64.exe`,
      `fid-linux-x64`, `fid-linux-arm64`, `fid-macos-x64`,
      `fid-macos-arm64`); BG359 (after a pin update `bootstrap.sh` keeps the
      old stage 0) is partly done.
      Done when: the six hashes in `scripts/stage0.sha256` are those of a
      new `stage0` release; in CI on Linux, Windows and macOS
      `[1/3] release/stage0/fid dump-c compiler/main.fd` completes on the
      commit that is HEAD when the pin is made; BG359 closes; this entry
      says which fid built the seeds and links its fixpoint log.

      Dec 2: partly done. Four of the six seeds were replaced on the
      `stage0` release and their pins updated (`scripts/stage0.sha256`,
      `scripts/fid-linux-x64.sha256`, `fid-linux-arm64.sha256`,
      `fid-windows-arm64.exe.sha256`): `fid.exe` is the v0.8.8-unstable
      release compiler (3-stage bootstrap, fixpoint checked, built Nov 30
      from 187310fe+changes); the other three were cross-built from the
      v0.8.8 tag (3146c3ce) with it (`ccompile --target` C, 256 MB-stack
      wrapper, `split-c` 16, zig cc 0.16 -O1 -g0 units). Each runs: the
      Linux x64 seed type-checks the Dec 1 tree under WSL in 29 s (`fid
      check compiler/main.fd`: no errors), the Linux ARM64 seed runs under
      qemu, `stage0-check.sh` passes locally with the new Windows pin. The
      old seeds are kept in a local backup. Left: the two macOS seeds (the
      Nov 27 ones still build the tree: the macOS Cross job reached
      FIXPOINT OK on Dec 1); the CI check of the done-when on the commit
      that carries the new pins (not pushed yet); the Nov 21 compiler's
      alias-in-a-Vec gap is moot once no seed predates it. Re-seed with
      each release from now on, so the seed is never older than the last
      release.
- [~] CN4. The suite completes on every lane, with the release compiler (L).
      Today: the whole bootstrap suite (2,433 programs) has completed only
      on the interpreter: 1,897 of 1,983 on Nov 25. On `emit` and `--nat`,
      2,011 of 2,056 (Nov 27), not the whole suite; the C lane has never
      completed; on the v0.8.7 compiler it was not rerun (status.md). A4,
      EV0 and RL2 stand; `scripts/suite-all.sh` exists and has no recorded
      run.
      Done when: one run of `scripts/suite-all.sh` on `run`, `ccompile`,
      `emit` and `nat` with the release compiler finishes; every failure is
      fixed, filed with an ID, or expected; the four counts are in this
      entry and in status.md; A4 and EV0 close.
      Dec 26: the release-compiler smoke ran three programs on two native
      lanes: `--nat` 3/3, pe_ir 0/3; all pe_ir failures exited 126 and its
      default output was Mach-O x86_64 rather than PE
      (`build/end-suite-smoke/report.md`). The fid-dev control passed 3/3 on
      both lanes (`build/end-suite-dev-smoke/report.md`). Left: rebuild a
      current release compiler and complete the full run/C/emit/nat suite;
      the C lane also needs a C toolchain. No full suite was run.
- [~] CN5. A release says only what its artifacts show (S).
      Today: the documents (95f10537, Nov 28) say v0.8.7-unstable comes
      from a fixpoint-checked 3-stage release build and that `fid version`
      prints `fid 0.8.7-unstable`. The tag is on e1115799; its release is
      a draft holding one `SHA256SUMS.txt` and no binary; the Release
      workflow's run on the tag was cancelled. On the dev machine
      `release/fid.exe` is still the Nov 27 17:05 build, which
      `scripts/release-fresh.sh` calls stale, and there is no
      `Fid-Setup-0.8.7.exe`. Until that commit the six documents held 16
      lines with `@@FIXBYTES@@` or `@@VERSIONLINE@@`, filled in by hand:
      nothing in `release.yml` or `scripts/release-notes.py` checks a
      token, a version or a freshness.
      Done when: `release.yml` refuses to publish when the notes or the
      documents they name hold `@@…@@`, when `fid version` of the
      installer's `fid.exe` is not the tag, when `release-fresh.sh` fails
      on that binary, or when the README's release link is not the newest
      release; v0.8.7 is published with its installer and archives, or
      this entry says why it was withdrawn; this entry links the release.
      Nov 28 (in the tree): the refusals exist — scripts/release-gate.sh
      (placeholders in the eight release documents and the generated
      notes, the binary's first version line against the release's
      version, the README's `releases/tag/<tag>` link) wired into
      release.yml's windows and linux jobs after release-fresh and into
      the publish job before the checksums; verified locally in both
      directions (passes the tree as it is, refuses a wrong version and a
      stale tag link). Not yet run by CI on a real release; the v0.8.7
      publication question stands as written.

      Dec 1 evidence: `bash scripts/release-gate.sh 0.8.8-unstable --fid release/fid.exe --tag v0.8.8-unstable` passes locally. GitHub now shows both v0.8.7-unstable and v0.8.8-unstable as public prereleases with a Windows installer and SHA256SUMS.txt, but no Linux/macOS archives; the v0.8.8 release notes name only the installer truthfully. Not done: the release workflow evidence is still bad/skipped for the missing artifacts, v0.8.7 has not been withdrawn or given its archives, and this entry cannot honestly link a complete release.

      Dec 1 release-run inspection: GitHub run 46606521952 for v0.8.8-unstable failed before packaging because the pinned stage 0 could not compile the tagged typechecker (`LinearVarStack` method resolution). The current worktree's one-line typechecker compatibility change fixes that input: `release/stage0/fid.exe dump-c compiler/main.fd` now exits 0 on this machine (137 MB of C in build/cn1-probe/stage0.c). That removes the observed bootstrap-compatibility failure for a future tagged tree, but it does not repair the already published v0.8.8 release: Linux and macOS artifacts are still absent, and replacing/withdrawing published assets remains a maintainer decision.
      Dec 26 validation: the public v0.8.7 and v0.8.8 releases still contain only their Windows installer and checksums. The latest tag-triggered release run, 50932851263, failed; the successful Dec 10 dispatch did not produce a newer public release. The complete artifact/release-link condition remains unmet.

- [~] CN101. Version-chain bootstrapping: a release builds the next release (L).
      The structural answer to the frozen-bootstrap drift tax, the rustc
      model. Today's design keeps a frozen foreign compiler (src/*.rs) as
      the permanent root of trust and expects it to compile a moving tree
      forever; every hardening of the runtime or the language (the Nov 22
      counted strings, Vec::filled, future ownership work) silently breaks
      that expectation, and each break costs a rediscovery like the Dec 4
      one. The alternative: the frozen bootstrap's only job is to build
      the FIRST self-hosted release, once in history; from then on each
      tagged release is built by the previous tagged release, and the cold
      chain a skeptic replays is a documented sequence of source-auditable
      steps (v0.x -> v0.y -> ... -> current), each step's compiler
      understanding its own tree by construction. Most of the machinery
      exists: the pinned stage 0 in scripts/stage0.sha256 is already "the
      last release builds the next", CN1 already re-seeds it with each
      release, and the fixpoint check is already run per stage.
      Left: write the chain down per release (which binary built it, its
      fixpoint log), keep the per-release seeds available so any link can
      be replayed, extend the cross-check so two independent lineages
      (the fidesc chain and the release chain) must agree byte-for-byte
      where they overlap — Wheeler's diverse double-compiling, for which
      the project accidentally already has both implementations — and
      decide what then happens to src/*.rs (kept frozen as the historical
      root, or retired per CN7's second horn). Note the honest limit:
      this makes the trust root "auditable source plus rustc, once"
      instead of a permanent foreign implementation; a hex0-style
      full-source bootstrap is the only stronger answer and is not worth
      its years.
      Done when: docs/reference/selfhost.md (or a doc it links) carries
      the chain from the first self-hosted release to the current one,
      each link naming its seed binary and its fixpoint evidence; the
      weekly lane (verify-weekly.yml bootstrap) or a sibling replays one
      link end to end; CN7 closes in one of its two directions.
      Dec 26: `scripts/release_chain.py` records, verifies, merges and
      replays immutable evidence binding both tags, full source commit, seed
      URL/hash/version, compiler hash/version and fixpoint-log hash. Replay
      uses a fresh clone, checks out that commit, downloads and checks the
      seed, runs the release bootstrap, requires `FIXPOINT OK`, and requires
      the rebuilt compiler hash to match. The seed and compiler version lines
      must exactly match their previous/current tags. All 6 fixture tests pass,
      including tampering, wrong release versions and immutable-chain conflicts.
      Tagged release jobs now record per-target links, publish the five-link
      package, and the weekly workflow has a replay job with full Git history;
      `docs/verification/bootstrap-chain.md` is linked from
      selfhost.md and honestly contains zero historical links. Left: real
      tagged links, a successful end-to-end weekly replay, and the independent
      fidesc/release diverse-double-compiling overlap. No real replay occurred.
- [~] CN9. A clean clone builds `fid` with one command, in CI (M).
      On three systems.
      Today: the release bootstrap is run by hand. The local `release/`
      holds eight differently named binaries (`fid.exe`, `fid-dev.exe`,
      `fid-night.exe`, …), and AGENTS.md warns to check which stage 0 built
      one before trusting or timing it.
      Done when: a workflow checks the tag out into an empty directory,
      runs only `RELEASE=1 ./scripts/bootstrap.sh`, and the binary passes
      `scripts/release-fresh.sh`, `fid version` and the smoke test, on
      ubuntu, windows and macos; the release has one binary per host and
      nothing else.
      Dec 4 (written, not run): .github/workflows/clean-clone.yml, on a v*
      tag or by hand with any ref: checks out into an empty directory
      (fails if release/, target/ or build/ exists), runs only `RELEASE=1
      ./scripts/bootstrap.sh` (stage 0 fetched by stage0-fetch.sh), then
      release-fresh.sh, `fid version`, hello on run and ccompile from a
      directory with no stdlib, and fails if release/ holds anything but
      the host's binary, its stamp and the stage-0 directory; ubuntu,
      windows and macos. Wired in scripts/ci-wiring-check.sh. Left: a run
      on all three (needs a push or a dispatch).
      Dec 18: clean-clone.yml ran once, on Dec 10 (run 48466240039, eadc5bce):
      the bootstrap fails on ubuntu-latest, windows-latest and macos-latest.
      Dec 26 validation: the newer clean-clone run 50932851281 also fails all three bootstrap jobs (Ubuntu, Windows and macOS), so the one-command/three-system requirement remains unmet.

### C. Generated-code speed (CN21–CN32) (cons)

- [~] CN21. A quiet-machine scoreboard, kept current (S).
      Today: the tables are Nov 17, on a machine with load average 8 to
      44, spreads ±8% to ±136%. BM8 (quiet-machine runs) and BM10 (a
      public page of results) are partly done. fib(40) on Nov 28 on a
      loaded machine: Fides native 0.77 to 0.95 s, Rust 0.39 to 0.61 s.
      Done when: `bench/run.sh` (the core, work and game sets) runs with
      every other process stopped: spreads under 10%; benchmarks.md's first
      table names the commit and the binary; `bench.yml` re-runs it on each
      release and fails on a slowdown over 5% (BM9); BM8 and BM10 close.
      Dec 4 (written; checked with fake result files only): bench/run.sh
      runs each program RUNS times and reports the median and spread
      ((slowest - fastest) / median, "!" over 10%; STAT=best for the old
      cell); bench/quiet.sh samples how busy the CPU is (/proc/stat, the
      Windows processor counter, top) before, between and after
      programs, never while one is timed; QUIET=mark (default) marks a
      busy run, QUIET=refuse will not start one and exits 3. Every run
      writes bench/out/results-<set>.json (each run's time, the commit,
      the fid binary's SHA-256 and `fid version`, toolchains, the quiet
      samples). bench/compare.py fails on a Fides program more than 5%
      slower beyond the larger spread, or newly wrong (BM9);
      bench/scoreboard.py writes docs/benchmarks.md's new Scoreboard
      section between marker comments, quiet runs only (BM10);
      bench/quiet-run.sh runs the core, work and game sets in one
      command. bench.yml gains a `scoreboard` job on v* tags (and a
      dispatch input) that builds this and the previous tag's fid,
      compares them per set and keeps the results as an artifact. Still
      needed: a quiet-machine run of bench/quiet-run.sh on Windows and
      Linux with every spread under 10% and its scoreboard written into
      the page, a first run of the scoreboard job on a tag, a
      ci-wiring-check.sh entry for it; then CN21, BM8 and BM10 close.
      Dec 26 validation: `ci-wiring-check.sh` reports every gate wired, but no quiet-machine core/work/game run or under-10% spread evidence was produced. Recent hosted benchmark runs are pull-request failures, not a qualifying release scoreboard; the scoreboard and related goals stay open.

### J. Ecosystem and the proof that the weaknesses are gone (CN96–CN100) (cons)

- [~] CN97. Five examples a newcomer can read and run end to end (M).
      Today: `examples/` has 12 programs; `tests/projects/` has 52
      fixtures; there is no tour; the games need SDL2.
      Done when: five programs in `examples/tour/` (a command-line tool,
      an HTTP service with its test client, a file-format converter, a
      small game with no external library, a program that uses effects,
      capabilities and one safety annotation) each build with `fid emit`
      on three systems, are tested in CI, are each under 300 lines, and
      are the first five chapters of the book.
      Dec 4 (written; run on `fid run` only): five tour programs in examples/tour/ (01_cli word counter with options, 02_http a notes service and its client on 127.0.0.1 port 0 in one program, 03_convert CSV to JSON and back, 04_game 2048 with a scripted demo and `--play`, 05_effects effects, a capability grant, `sandbox`, `@crashfree` and a user effect), each under 300 lines, stdlib only, with a deterministic demo and an `// Expected output:` block; examples/tour/README.md; scripts/tour-check.sh compares output on `run` and, with EMIT=1, on `fid emit` builds. With build/r11/fid.exe all five pass `fid check` and tour-check passes 5 of 5 on `run` (02_http goes through module world's test network there: `fid run` has no sockets). Still needed: the EMIT=1 run on Windows, Linux and macOS (02_http's socket path has never run natively), then the CI step `FID=release/fid${EXE} EMIT=1 bash scripts/tour-check.sh` in the three jobs, the book's first five chapters pointing to these programs, and the lint false positives (unused parameters of functions with declared effects, 05_effects); then [x].
      Dec 26 validation: all five pass `run` with both compilers. The known-good compiler's initial `EMIT=1` run gives 9/10 because 02_http hits parallel pe_ir malformed-string failures; its serial retry passes, making 10/10. The rebuilt compiler gives 6/10 (01_cli, 02_http, 03_convert and 04_game fail). No three-system native CI run exists, so the local interpreter and known-good PE passes do not close this goal.
- [~] CN100. The weaknesses are measured gone (S).
      Today: the weaknesses this file answers were found by reading and by
      hand on Nov 28. Nothing measures them again, so each can come back
      unnoticed: a red CI, a stale stage 0, a noisy `fid run`, a slower
      benchmark.
      Done when: `scripts/cons-check.sh` prints one line per goal of this
      file from live data: the colour of CI, `release-fresh.sh`, the
      stage-0 check, what `fid run` prints on stderr, hello's `emit` time,
      each benchmark ratio, the suite counts, the `@@…@@` lines in the
      documents; it exits non-zero on any open one; it runs in
      `verify-weekly.yml` and its output is on the website. This file
      closes when it prints zero.
      Dec 26: `scripts/cons_check.py` and `scripts/cons-check.sh` now check
      exact-commit CI colour, release freshness, stage 0, hello run output
      and cold emit time, all three benchmark comparisons, suite counts and
      document placeholders. Missing evidence is OPEN, JSON/Markdown are
      always written, weekly artifacts feed Pages, and all 7 offline tests
      pass. The real local report is `build/end-cons-smoke/report.md`: 8 OPEN
      / 10 checks. Hello run and placeholders are OK; hosted CI, release
      freshness, stage-0 pin, cold emit (2718 ms versus <500 ms), all three
      benchmark comparisons and suite evidence are OPEN. Left: a hosted run
      whose published report prints zero; this goal remains partly done.
      Dec 26 validation: all 7 offline report fixtures pass, and CI wiring is present. The latest weekly run 51917622033 fails and has no successful zero-OPEN published report; the live report's missing CI, freshness, benchmark and suite evidence remains blocking.

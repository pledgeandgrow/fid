# Compiler roadmap: 150 goals from the Dec 1 review of compiler/

> Finished goals (84) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/compiler-roadmap.md](done/compiler-roadmap.md). This file keeps the open and partly done ones.

This roadmap comes from a review of every module in `compiler/` on
Dec 1, 2026: 65 modules, about 383K lines. The modules were split into
eight areas by subsystem and read against their docs/file-analysis pages,
known-bugs §2g and the other roadmaps. Each goal rests on code that was
read: it cites the file and line, or the function. Where it says "a
probe", a small program was compiled with the release `fid.exe` (Nov 30)
to confirm the behaviour.

Ideas already on another roadmap as an open or partly done entry were
left out. The CI and stage-0 work is cons-roadmap CN1–CN4. "Related:"
names the nearest existing entry when there is one. About 196 candidates
were found; duplicates were merged and the weakest dropped to reach 150.

Format, as in the other roadmaps: `- [ ] FCn. Title (size, kind).`
- **Size:** S is a day or less, M a few days, L a week or more.
- **Kind:** bug, feature, perf, health, test or docs.

Each goal gives its evidence and a "Done when" test that decides it.
Line numbers are those of Dec 1 and will drift. Search for the function
named next to them.

## Status

Dec 2: 52 done, 1 partly done (FC107), 97 open. Fixed in two rounds
on Dec 1-2 (25, then 28 more), each with its regression test, checked
with a compiler built from the tree on the backends the test names.
Each entry's "Fixed Dec 2" line says what changed and what is left.
The "Start here" list below is as written on Dec 1: most of it is done.

## Start here

These goals make the compiler produce wrong results or accept wrong
programs today. Fix them first.

- **Wrong code.**
  - FC1: SHA and HMAC are wrong on both native backends.
  - FC2: records through C callbacks.
  - FC56: an imported `impl` is dropped when the user adds one for the same struct.
  - FC66: `persist` on the C path.
  - FC112: the ipcp/gconst `+2` sentinel.
- **Programs that should be rejected.**
  - FC37: arithmetic on `str`.
  - FC38: `[T; N]` against anything.
  - FC39: a partial integer `match`.
  - FC40: a `&mut` method named `get`.
  - FC45: dangling references through builtins.
  - FC46: type parameters.
- **Memory.**
  - FC18: `*p = v` leaks.
  - FC19: `@zeroize` skips structs.
  - FC20: arrays of structs get a 0-byte block.
  - FC27: deliberate leaks.
  - FC59: the 8,192-function spawn limit.
- **Silent wrong output in `fid run`, the reference every backend is compared with.**
  - FC74: task order depends on how fid was built.
  - FC75: printf.
  - FC76: str builtins.
  - FC77: faked SQLite and sockets.
## The machine layer (nat_ir, mir, nat_thumb, reach, pgo)

- [~] FC3. Give each failure of the Dec 1 `--nat` Windows lane a bug entry, then fix them (M, bug).
      bugs-roadmap.md:9976-9977: after BG499 the lane gave 8 failures and 2 programs that did not build, none with a BG entry, while the roadmap says 0 open.
      Done when: the `--nat` lane builds every program and every remaining failure has a BG id. Related: CN4, CN16.
      Dec 25: no full `--nat` Windows lane was run in this lane (full native suites were explicitly out of scope), and no failure was given a BG id. The directed CN52 native regressions below are not FC3 lane evidence. This remains open: run the lane with a current-tree compiler, triage every failure into its own entry, and fix or explicitly account for each one.
      Dec 26: a JOBS=4 attempt failed in Git Bash with fork/resource errors (`Resource temporarily unavailable`, `unable to load advapi32.dll, Win32 error 1455`, `CreateProcessW failed ... errno 11`) and produced no test results. A serial `NATIVE=1 FID=release/fid-dev.exe JOBS=1 REUSE=1 OUT=build/fc3-windows bash scripts/cross-test.sh x86_64-windows` lane was then started; its artifacts go to `build/fc3-windows-native`. The serial lane discovered 1,668 tests (55 target skips) but hit its 3,600-second timeout before completing the build phase; its detached script/compiler children were then stopped. At that point 501 tests had a `*.build_rc`, all zero, so no build failure was observed among those completed tests. `build/fc3-lane-j1.log` contains only the lane header and `results.txt` does not exist: no runtime comparison, complete-lane verdict, failure triage or BG entry is claimed. This uses the prebuilt `fid-dev`, not a current-tree compiler. Left: finish the lane, triage every BUILD/FAIL into a BG entry and fix or account for each, then repeat with a current-tree compiler.
- [~] FC6. Give x86-64 a caller-saved register pool (r10, r11) on the machine layer (L, perf).
      nat_ir.fd:449-470 allocates only rbx and r12-r15 on x86-64; rax, rcx, rdx, r8, r10, r11 are generator temporaries, so IPRA gains nothing there, while pe_ir (to be retired) already uses r10/r11 and xmm2-7.
      Done when: machine_* checks pass under FID_VERIFY=1 on x86_64-linux and `--nat`, and `--stats` spills and reloads drop on the benchmark set, fib and the CN24 loops measured. Related: RA3, CN22, CN24, MI17.
      Dec 25 source audit: `nat_target_desc` still gives x86-64 an empty `int_caller` pool and reserves r10/r11 as `ad`/`ad2`; instruction selection and emission still use those registers as generator temporaries. Adding two pool entries alone would corrupt generated code, so no partial register-pool change was made. The scratch-register redesign, FID_VERIFY target gates and spill/reload benchmarks remain.
      Dec 26: implemented the r10/r11 pool behind `FID_NAT_OFF=x64caller`, with ordered clobber sites for calls and every audited x86-64 ad/ad2 emission family, entry/exit callee-mask accounting, float-call separation and allocation-checker rejection of live or current operands at scratch sites. `release/fid-dev.exe check tests/nattools/fc6_caller_pool_unit.fd` and `release/fid-dev.exe check compiler/nat_ir.fd` report no errors. A native executable emitted from that current-source test passes with the pool on and off: high-pressure MIR really uses the new pool, COPY/unsigned-I2F/ALUM/JTAB and large-shift-LDX/STX allocations verify and avoid clobbered registers, forced bad assignments are rejected, and AArch64/RISC-V pools are unchanged. Current-source `split_alloc_unit.fd`, natively emitted and run in both modes, passes all directed and 24-random-program cases on all three targets with 0 rejected and 0 differing. On its synthetic x86-64 random set the estimated default cost is 11957 -> 10143 with FC6 versus 12829 -> 11119 with it off; this is not the required benchmark evidence. These test executables were emitted by the prebuilt `fid-dev`, not by a current-tree compiler. Left: the required `FID_VERIFY=1` machine_* gates on x86_64-linux and `--nat` with a current-tree compiler, and benchmark/fib/CN24 spill/reload measurements.
- [~] FC8. Run MIR passes and allocation in parallel by default, with the function cache (L, perf).
      `ng_par_workers` defaults to 4 (0: serial, 1: worker code on the main thread, 2..16: workers). Cache misses run MIR passes and allocation in dependency waves with worker-local `NatGen` allocation/split state, diagnostics and labels; serial-position commits and label relocation preserve cache replay and image order. Cache hits/replay/capture and cache-enabled emission stay serial; cache-off emission also uses the existing ordered worker buffers. `ng_prep_on` keeps MIR dumps and the split unit hook serial, and `nc_path_pick` no longer disables the cache for `FID_NAT_PAR`.
      Done when: native-code time of `fid emit compiler/main.fd --target x86_64-linux` drops by a measured factor on 4+ threads, with identical images for 1 and N threads, cache on and off. Related: SP5, SP12, CN37.
      Dec 26 implementation and focused evidence: `release/fid-dev.exe check compiler/nat_ir.fd` and the current-source `fc8_par_alloc_unit.fd` harness check pass. `tests/nattools/fc8_par_alloc_check.sh` natively emits that harness (which calls the imported `nat_generate_elf`) and passes 0/1/4/default-worker identity with the cache off, cold/warm identity at 1 and 4 workers, partially invalidated and rewarmed variant caches, and `FID_VERIFY=1 FID_NAT_ON=splitall,bparams`. The 71,608-byte cache-off image has SHA-256 `bd03950910199a7c54aeaeca91f415fcf9c415ea48def7083669d79e6328cc9d`; the 71,608-byte variant/mixed-cache image has `013eaa72f3560f18225a14d98d2a441af2899d6b4da8b3b00c56bccdea2fa77d`; the 67,528-byte verified split/bparam image has `5705dda529ab0dc0a80e86e7ed00ece01c761cd32006948e388795feb68d05a4`. The global-write scan and planted-violation self-test pass over 1,482 reached functions.
      Dec 26 timing: 64 independent leaf/work pairs at 500 operations, cache off, three interleaved rounds. `native_ms` excludes fixture construction: 0 workers 28,719 / 29,995 / 29,011 (median 29,011), 1 worker 30,545 / 31,483 / 27,833 (median 30,545), 4 workers 9,138 / 9,590 / 8,066 (median 9,138): 3.175x versus serial and 3.343x versus one worker. A dependency-heavy control instead had 0/1/4 medians 38,109 / 34,726 / 34,870 ms, so the gain is workload-dependent. This is synthetic current-source backend evidence, not the required full-compiler measurement. `fid emit compiler/main.fd --target x86_64-linux` was explicitly not run in this lane, so FC8 stays [~]. The separate `split_alloc_unit.fd` regression did not build: the prebuilt `fid-dev` reported E082 race-check reachability errors after allocation entered the preparation-worker graph, so no runtime verdict is claimed. Full self-host, cross-target and pass-matrix gates remain unrun.
- [~] FC10. Delete nat_ir's direct (non-MIR) path and `ng_regalloc` (M, health).
      `FID_NAT_OFF=mir` still runs the 459-line `ng_regalloc` (:8768) and `!mir_on` branches (:32644, :35093, :41110) on AArch64 and RISC-V; it does not depend on pe_ir.
      Done when: no NG_REGALLOC or `ng_on("mir")` remains and pass-matrix.sh and cross-test NATIVE=1 pass on aarch64 and riscv64. Related: MI17.
      Dec 4 (written, not yet built or run): deleted from nat_ir.fd `ng_regalloc` (and its `ng_touch`, `NG_REGALLOC`), `NG_MIR`, `ng_vreg` and the slot-register branches of `ng_ld_val` / `ng_st_val`, the `!mir_on` branches of `ng_gen_function` (direct placement, `ng_regalloc` call and save area, the DB4 position marks), the direct path's debug variables (`ng_dbg_vars_direct`, `ng_dbg_dpos_mark`, `g_ng_dbg_dpos`), and the `ng_on("mir")` tests in nat_generate_image1 and nc_start (about 530 lines). Every target records machine IR. `FID_NAT_OFF=mir` is gone from kill-switches.md (and so from the pass matrix's and nat-coverage.py's lists, which read that table; nat-coverage.py's self-test now names `promote`), AGENTS.md's switch list, tests/nattools/dbg_scopes_check.sh (its direct-path builds), test_machine_dbg_scopes.fd, file-analysis/nat_ir.md, debugging-and-profiling.md and jump-tables.md. `NatGen.vreg` stays (empty; the SP5 worker copy reads it). Left: build, `check compiler/main.fd`, then `NATIVE=1 bash scripts/pass-matrix.sh aarch64-linux` (and riscv64-linux) and `NATIVE=1 FID=<fid> bash scripts/cross-test.sh aarch64-linux` / `riscv64-linux`; also tests/nattools/dbg_scopes_check.sh and machine_* gates on aarch64/riscv64.
      Dec 25: added `tests/nattools/fc10_direct_path_check.py` and wired its static check into main.yml. With the existing Dec 24 release/fid.exe (not a new current-tree compiler), the full focused gate passed: executable source has no `ng_regalloc`, `NG_REGALLOC`, `NG_MIR`, `ng_vreg` or `ng_on("mir")`; `check compiler/nat_ir.fd` reported no errors; FID_VERIFY=1 emitted non-empty hello images for x86_64-windows (`--nat`), x86_64-linux, aarch64-linux and riscv64-linux; the Windows image ran successfully. `docs/reference/machine-layer.md` now names the MIR-only pipeline and the gate. Left unchanged: the pass matrices, AArch64/RISC-V native suites, debug-scope and machine_* gates above, so this is [~], not [x].
      Dec 26 validation: the focused gate passes with both `release/fid-dev.exe` and the rebuilt compiler. The known-good compiler's first attempt ran out of memory during `check` beside another large check, then passed on a serial retry. All required cross-target suites and machine gates remain.
- [~] FC12. Add a thumbv7m-linux suite lane under qemu-arm (M, test).
      Only test_thumb_core.fd (23 checks) and thumb_check.sh exercise nat_thumb's 3,213 lines; cross-test.sh has no thumb target.
      Done when: cross-test.sh thumbv7m-linux reports pass/skip/fail with a documented skip list and every failure triaged. Related: PL5.
      Dec 4 (written, not run): `scripts/cross-test.sh thumbv7m-linux` is a lane: always the native backend (`emit --target thumbv7m-linux`), run under qemu-arm. Tests are skipped by their text for what nat_thumb does not generate (floats until FC13, threads and tasks, C calls, autograd/tensors), each with its reason; `THUMB_ALL=1` builds them all; scripts/lane-skips.txt has a FC12 section for target-specific skips (none yet). Left: run it (Linux or WSL with qemu-user) and triage every failure.
- [~] FC14. Make `reach_keep_set` a worklist instead of a rescan per round (S, perf).
      Dec 4 (written, not yet built or run): reach has its own `--time` row: compiler.fd `c_reach_keep_set` marks "reach (in lower)" around `reach_keep_set`. Left: a quiet `ccompile --time compiler/main.fd` before and after the worklist.
      Dec 4: reach_keep_set indexes the definitions once and handles each new name once (g_rc_new). Verified Dec 4 with a compiler built from the tree (build/r5): the kept set is identical (FID_REACH_ANN_ALL=1: 12,413 functions on compiler/main.fd, 1,186 on hello+crypto, as r4). Left: reach time is inside `lower` and was not shown lower (26.2 s vs 21.2 s on a loaded machine); needs a separate reach timer and a quiet run.
      reach.fd:96-143 rescans every function and impl method each round, building "fn:"/"impl:" key strings; it runs on the C path too since CD3 (compiler.fd:9435-9442).
      Done when: the kept set is identical on the suite and reach time on compiler/main.fd is measured lower.
      Dec 4 measurement (`emit compiler/main.fd --no-cache --time`, two runs each, the machine shared with other builds): the rescan reach of 2b0eacaf in an otherwise identical tree, 351 and 458 ms; the worklist, 338 and 472 ms; both drop 927 functions. NOT met: on this program the rescan converges in few rounds and reach is under 0.5 s of a several-minute build, so the worklist is not measurably faster. It stays for its linear worst case; a lower time needs a program with long call chains discovered one round at a time.
- [>] FC17. Run the machine-layer gate scripts in CI (M, test). → moved to end-roadmap.md (partly done; continuing obligation), Dec 20 2026.

## Lowering and the IR (lower, ir, ssa, irverify, ir_ser)

- [~] FC23. One IR verifier that checks types and terminators too (M, test).
      Verified Dec 4 with build/r14 (a two-step build of the tree): tests/selfhost/test_irverify 20 ok. Left: the --nat suite under FID_VERIFY=1 against the run without it.
      Dec 4 (written, not yet built or run): `ir_verify` now also rejects an empty reachable block, an instruction after a terminator, a reachable block with no terminator, a Store of a float as a word or a word as a float (by the store's type or the pointer's pointee), and a call to a module function with the wrong argument count (`p_`/`__` builtins skipped); the checks are kept narrow so that real IR does not trip them. New `ir_verify_function`, `ir_verify_on`, `ir_verify_each_on`; irverify.fd no longer imports iropt. tests/selfhost/test_irverify.fd: the four classes it asserted silent are now asserted caught (test_fc23). Left: run test_irverify on run and C, and the `--nat` suite under FID_VERIFY=1 against the run without it.
      `ir_verify` (irverify.fd:41-169) checks membership, def-before-use, dominance and targets; terminator rules live in a second verifier, `IrModule_verify` (ir.fd:4302), reached only by `fid verify`; neither checks operand types. ME4 is marked done for "types, dominance, terminators, block parameters".
      Done when: FID_VERIFY=1 rejects a missing terminator, an instruction after one, a Store type mismatch and a wrong call arity, and the `--nat` suite under FID_VERIFY=1 matches the run without it. Related: ME4.
      Dec 26 validation: both compilers reject all 15 malformed-IR cases, but `test_irverify.fd` reports 5 ok and 15 failed because current diagnostics add category text such as `invariant cfg:` and `invariant terminators:` that the fixture's exact strings do not expect. The fixture and the required `--nat` verifier differential suite remain.
- [~] FC26. Lower from the type checker's expression types instead of re-inferring them (L, health).
      `Lowerer_infer_expr_type` and `Lowerer_infer_expr_ast_type` are removed. Checked expression metadata now drives lowering consumers without the old syntax-based I64 fallback; declaration types cover identifiers and intrinsic literal types cover freshly synthesized literals.
      Done when: the fixpoint and conformance hold, and the leak gate passes.
      Dec 26 implementation: `typed_expr_*` in ast.fd records checker expression types and pins checked AST allocations against address reuse. Child-box and collection identities carry types through comptime substitution and monomorphization. Ownership queries, Rc/Arc arguments, indexed references, operator lowering and dynamic method returns consult those checked types before their narrow legacy fallbacks. Synthesized structural-equality Binary and Match nodes are explicitly typed Bool, fixing the generic Option equality regression covered by test_bg181_eq_parts.fd.
      Focused evidence from build/selfhost-fc26-equality/fid-dev.exe: serial and FID_PAR=2 `check compiler/main.fd` pass; test_fc26_typed_expr.fd, test_fc26_typed_expr_handoff.fd, test_fc26_checked_consumers.fd and test_bg181_eq_parts.fd all pass on `run`. On compiled backends, the AST identity test passes on C and pe_ir, the handoff and generic-equality tests pass on C, pe_ir and --nat, and the consumer test passes on C and --nat. The consumer pe_ir invalid-memory panic is also reproduced with release/fid-dev.exe and is not newly introduced by the equality fix.
      Remaining integration work: the rebuilt compiler's --nat build of the AST identity test reports an unresolved `sub` runtime call, and a large inspector compiled by that compiler exposed invalid pointer/integer bitwise C. The same inspector built by release/fid-dev.exe runs the current source pipeline and shows ordinary integer IR for pe_wep_create, so this is a self-host integration/miscompile blocker, not evidence that the source-level runtime lowering is wrong. The separate large-harness global-initialization crash remains. Full conformance, fixpoint and leak gates are still unrun; the goal stays partial.

- [~] FC33. Make lowering re-entrant so functions can be lowered in parallel (L, perf).
      About 55 `g_lw_*` globals are written while lowering (:8639-9410, :7553-7566, :24954-24981, …) plus `g_irc_*` in ir_ser.fd; lowering is the biggest front-end phase (11.8 of 43.5 s of self dump-c) and the only one SP9 does not parallelize.
      Done when: no `g_lw_` global is written during `Lowerer_lower_func`, and FID_PAR=4 lowering gives byte-identical C. Related: CS5, SP9.
      Dec 24: reference-taking and closure depth moved from g_lw_ref_taken, g_lw_roots_loop and g_lw_closure_depth into Lowerer fields. Reference/await traversal carries loop depth in its result map, restores it after nested loops, and retains the +2 loop / +1 non-loop await accounting; nested closure names use per-lowerer depth. `tests/tooling/fc33_lower_state_unit.fd`: PASS (independent analyses, loop-depth restoration, await count 5 versus 1, root isolation); `check compiler/lower.fd`: no errors. Left: migrate the other mutable lowering globals, add a nested-closure naming assertion, then compare FID_PAR=4 C byte-for-byte.
      Dec 29 (release/fid-dev.exe built from the tree at 14:07, caches
      off): `Lowerer_lower_func` (compiler/lower.fd 7168-7228) writes
      no `g_lw_` global, so the first clause holds as written. The
      second does not: with FID_PAR=4 the C of 2 of 7 programs differs
      from FID_PAR=1 (tools/onnx2fd.fd and tests/ml/test_qmatmul.fd:
      temporaries renumbered, some `void*` where `int64_t` stood; the
      other 5 are byte-identical), and two FID_PAR=4 runs agree with
      each other, so the order of parallel lowering leaks into the
      names. Left: a naming rule that does not depend on that order
      (or a per-function sort before codegen), then compare again.

## The checkers (typechecker, borrowck, escape, secrecy, cowcheck, lockcheck, mono, checks)

Probes: a small program run with the release `fid.exe` (Nov 30); "accepted" means it compiled.

- [~] FC49. Replace the type checker's linear name scans with indexes (M, perf).
      Dec 4: tc_enum_next_ro read ename_next past its end when TypeChecker_enum_is_send ended its walk by setting `after` to the last position (a panic type-checking any spawn of an enum, s10_1_spawn_*_owned and the leak gate's spawn_structs); it returns -1 there now (build/r14).
      Dec 4, fifth batch (written, not yet built or run): the type checker
      keeps a chain of the positions of each enum name (`ename_next`,
      `ename_tail`, filled where `ename_index` is) and `tc_enum_next_ro` walks
      it (the scan when the index does not cover every enum); eight more of
      the 13 remaining `enum_variants` scans walk the chain, duplicates of a
      name visited in the same order. Left: the other scans,
      `tc_str_vec_contains`, `g_tc_must_use`, `verify_method_calls`, the
      timing and the 2,000-enum test.
      Dec 4, third batch (written, not yet built or run): the type checker
      finds enums through `ename_index` in `TypeChecker_type_is_enum`,
      `check_exhaustive`, `bare_pattern_is_unit_variant` and
      `resolve_pattern_enum` (three scans); read-only callers use
      `tc_enum_pos_ro` (the index when it covers every enum, else the scan).
      Left: the other 13 enum scans, `tc_str_vec_contains`, `g_tc_must_use`,
      `verify_method_calls`, the timing and the 2,000-enum test.
      16 loops over `self.enum_variants` though `ename_index` exists (:834); 41 `tc_str_vec_contains` calls on Vec-held sets; `g_tc_must_use` scanned per call (:1574); `verify_method_calls` (:4888-4905) copies every function each check.
      Done when: `check compiler/main.fd --time` shows less typecheck time with identical diagnostics, and a 2,000-enum scaling test stays under ratio 3.5. Related: CN34, CN42.
      Dec 17: enum/qualified-scrutinee lookups, enum-name membership, `@must_use` membership and method-call sites now use indexes or integer coordinates; three compatibility/cold unique-variant scans remain. `tests/tooling/fc49-typecheck-index-check.py` passes on `build/goal-om15/fid-linux12`: eight diagnostic comparisons are identical, and 200/2,000 enums take 71/692 ms (linear-normalized ratio 0.975). Three interleaved full checks against `fid-linux10` give baseline typecheck times 9,390/10,404/10,098 ms and indexed times 9,346/10,130/10,321 ms (medians 10,098 vs 10,130 ms); no consistent compiler-time improvement is demonstrated, so this stays partial. The scaling/diagnostic gate is wired in main.yml.
      Dec 24: the remaining unique-variant lookup now has a lazy index. variant_enum_at, variant_ambiguous and variant_indexed rebuild with the enum maps, resolve_pattern_enum/pattern_binding_types take mutable checkers, and the read-only enum cursors walk the indexed prefix and only the unindexed suffix. Repeated variants within one enum stay distinct from genuinely ambiguous variants in a second enum. fc49_enum_index_unit.fd and fc49-typecheck-index-check.py pass; `check compiler/typechecker.fd`: no errors. This adds correctness coverage, not a new compiler performance claim.
- [~] FC50. Prove counted loops through ownership helpers and pure calls (M, perf).
      Dec 4, third batch (written, not yet built or run): `peir_may_shorten`
      (checks.fd) treats Str_dup, Vec_share, HashMap_share and `__own_dup_N`
      as calls that shorten no Vec. Left: pure user functions, the `fid
      explain` check, the CN24 benchmark.
      `peir_may_shorten` (checks.fd:84-107) treats any call off a fixed list as shortening a Vec, including `Str_dup`, `Vec_share`, `HashMap_share` and pure user functions, so such loops keep their bounds checks.
      Done when: `fid explain` on a loop with a string temporary and a pure helper call shows the checks removed, and the CN24 benchmark improves with FID_VERIFY clean. Related: CN24.
      Dec 6: the explain/runtime half passes on run, ccompile, emit and --nat with FID_VERIFY=1, and fc50-loop-calls-check.sh passes. The performance criterion fails: seven interleaved runs of the CN24 shape give best 198 -> 200 ms and median 205 -> 218 ms (old -> new), so this stays partial.

## The C backend and the driver (codegen_c, compiler, main, csplit, inc, json, diag)

- [~] FC61. Save the CN73 trace-frame chain across task switches, and measure its cost (M, bug).
      Dec 4, fourth batch (written, not yet built or run): a task keeps its
      own CN73 frame chain: `__p_co` has a `trace` field (calloc: a new task
      starts with none), and `__p_co_enter` swaps `__p_trace_top` in and out
      around the switch, as it does `__p_caps` and `__p_rs` (codegen_c.fd);
      frames are pushed only under -g, so other builds are unchanged. Left:
      the ASan test of a task that yields twice, the fib(35) measurement.
      Generated functions push onto the thread-local `__p_trace_top` (codegen_c.fd:4021-4025, 7582-7583, 13637) but no `p_co_*` switch saves it, so a yielding task's frames chain under another task's and a finished task's stack can stay linked; AGENTS.md #15 forbids per-call bookkeeping (uncommitted work).
      Done when: a panic in a task that yielded twice prints only its frames under ASan, and fib(35) through C is within 5% of pre-CN73 time or the gap is recorded and accepted. Related: CN73.
- [~] FC65. Dispatch `dyn` calls through a type-id table, not a strcmp chain (M, perf).
      Dec 4, third batch (written, not yet built or run): C generation finds a
      dyn call's candidates through an index of function-name tails built once
      per module (codegen_c.fd `cg_dyn_names`), not a scan of every function
      per call site. Left: the type-id table at run time and the 2x benchmark.
      Dec 4 (written, not yet built or run): an unmatched dyn call panics on C whatever its return type (codegen_c.fd DynCall: `p_panic("dyn call T::m: no implementation for this value's type")`; a void call did nothing). Left: the type-id table, the 2x benchmark, linear C generation.
      `Inst::DynCall` (codegen_c.fd ~9014-9054) rescans all functions per call site at compile time and emits an `if strcmp(_t, "Type")` chain at run time; an unmatched void call does nothing; every MakeDyn mallocs a box.
      Done when: a dyn-heavy benchmark is at least 2x faster through C, an unmatched void dyn call panics, and C generation of a 1,000-impl program is linear.
      Dec 24: generated C now uses a static open-addressed type-id table per dynamic call, with at least twice as many slots as candidates. A 32-bit FNV-1a hash selects the probe, and an exact type-name comparison on equal hashes prevents collisions from selecting the wrong implementation; valued and void unmatched calls retain their panic. The dispatch emitter is extracted as cg_emit_dyn_call. fc65_dyn_table_unit.fd passes and its generated C passes WSL cc -fsyntax-only; with unrelated unused runtime sections garbage-collected, the generated Alpha/Beta program executes and returns 42. `check compiler/codegen_c.fd`: no errors. Left: the required dyn-heavy >=2x timing and 1,000-implementation linear C-generation evidence.
- [~] FC67. Carry error codes and spans as data, not text to re-parse (L, health).
      `enrich_errors` (compiler.fd:1710) recovers line and column by parsing "(line N)", and `classify_error` (:2365, 144 lines) assigns E-codes by message prefix, so rewording a message changes its code.
      Done when: `classify_error` is gone, every message keeps its code (diag-coverage), and `fid check --error-format=json` output parses.
      Dec 24: added compiler/diagnostic.fd with Diagnostic { code, message, line, column }, typed constructors, JSON rendering and a temporary explicit producer envelope. compiler.fd consumes that metadata before legacy classification and strips it before human enrichment; five real typechecker producers now supply E040/E041 directly. `fc67_diagnostic_unit.fd` passes typed-code independence, legacy and producer spans, exact JSON/escaping and human-prefix compatibility; `fc67_producer_unit.fd` passes envelope decoding, exact JSON parsing and inspection of the five migrated call sites. `scripts/diag-coverage.py`: 705 messages, 699 with a test, 705 with a Fix line, 705 with a code, and OK against the existing baseline. The driver metadata remains in step with the parser (`fc69-flag-table-check.sh`: all 167 flags). Left: migrate the remaining producers so diagnostic_from_legacy/classify_error can be removed, then validate the JSON command with a current-tree compiler.

- [~] FC70. Move the C runtime out of `wln` strings into C files, compiled and cached once (L, perf).
      `emit_runtime_impl` is one 7,368-line function of `wln("…")` lines (codegen_c.fd:12803), plus 730 and 612 more; it cannot be checked as C, and every plain `ccompile` recompiles it within hello's 1.97 MB of C.
      Done when: a second `ccompile` of another program does not recompile the runtime (measured), and the runtime files pass `clang -fsyntax-only` alone. Related: CN38.
      Dec 24: extracted the contiguous vector/map runtime into `runtime/c/collections.c`, with `collections_prelude.h` for standalone compilation. Ordinary generated C still embeds the exact source at compiler build time; `FIDES_COLLECTIONS_EXTERNAL` omits it and exports adapters for private Vec load/store/pop. `fc70_collections_unit.fd`: PASS. WSL cc compiled the standalone object once and linked two genuinely different generated programs against it; both ran with `P_LEAKS=1` and reported `every block was freed`, the first printed true/30/3/9/2/true, and the object SHA-256 stayed `8031354b5491c99875d42183bb483b70a7c956b15358429cbee89d322ef091c2` before and after both links. `compiler/main.fd` also implements opt-in `FIDES_COLLECTIONS_CACHE=1` object caching keyed by exact source/prelude bytes and compiler/target/flags. Left: exercise and measure that integrated CLI cache with a current-tree compiler, and run the requested standalone `clang -fsyntax-only` check (Clang remains unavailable here).

## Front end and interpreter (interp, parser, lexer, token, ast, ast_ser, flat_ast, fmt, comptime_eval)

- [~] FC74. Make `fid run` task interleaving independent of how fid itself was built (M, bug).
      Dec 4, second batch (written, not yet built or run): when the interpreter cannot interleave tasks (a natively built fid's runtime answers -2 for task stacks, or tasks already run on several workers) it says so once on stderr, that tasks run to their end and order-dependent output can differ from a C-built fid (interp.fd `itask_eager_warn`; FID_ITASK_QUIET=1 silences it). Left: the interleaving itself under an emit-built fid.
      `itask_mode` (interp.fd:12186-12217) interleaves only when the host answers `p_thread_spawn("__p_co_stack")`; the native runtimes return -2 (stdlib/pe_runtime/conc.fd:2303-2309), so an `emit`-built fid runs every interpreted task to its end and the reference oracle prints different output for test_task_interleave, test_chan_send_waits_full and test_async_first_wait.
      Done when: test_task_interleave prints the same under a C-built and an emit-built fid (the suite reference no longer has to be C-built), and any eager fallback warns on stderr.
      Dec 24: the PE and Linux native runtimes now answer the interpreter's worker/stack handshake. `fc74_native_handshake.fd` was emitted and executed on Windows x86-64 and Linux x86-64 (under WSL), with identical results: workers before 1, stack 0, task output a1/b1/a2, workers after 1, stack again 268435456; with `FC74_MULTI=1 FIDES_WORKERS=2`, stack multi was -2 and workers multi was 2. Left: compare `test_task_interleave` under C-built and emit-built fid; no full compiler was built in this lane.
      Dec 29: a full compiler was built both ways from b3933302, and
      the comparison fails before any order of tasks is judged: the
      emit-built one (release/fid-dev.exe emit compiler/main.fd
      --memory=low, build/fc137/fid-head.exe, 98 s) prints `a1`, `b1`,
      `a2` and then "Panic: Vec index out of bounds at
      compiler/interp.fd:898 in Memory_alloc_in", and stays alive; the
      C-built one (release/fid-dev.exe of 14:07) prints the 11 lines
      and exits 0. That is BG523. Left: BG523, then this comparison.
- [~] FC78. Call `extern "C"` functions under `fid run` through the host loader (L, feature).
      Any extern without a stub is the FFI panic (interp.fd:9680-9700); `p_dl_call` (:13430) takes one integer argument while `p_dl_load`/`p_dl_find` already reach the host loader (:13446-13470).
      Done when: `sys_cpu_count()` and a libm call give native results under `fid run`, the panic left only for by-value struct signatures.
      Dec 24: interpreter host handles now retain their verified symbol names. Interpreter_dl_typed_call dispatches zero/one-word integer loader calls, refuses simulated pointers, and supports typed sqrt(f64) and pow(f64,f64); typed __fid_c_fnptr CallPtr values use it when their real loader symbol is recoverable. libc shams add POSIX sysconf/getpagesize, GetCurrentProcessId and the GetSystemInfo fields read by stdlib/sys.fd. fc78_host_loader_unit.fd passes llabs, sqrt, pow, page-size and processor-count checks; `check compiler/interp.fd`: no errors. This is not a general floating/multiword ABI trampoline. Left: arbitrary extern signatures, additional libm functions and actual lowered end-to-end execution; the current-source nested harness remained in type checking beyond the focused run budget, so no end-to-end PASS is claimed.
- [~] FC85. Dispatch interpreter builtins through a table resolved once (M, perf).
      Dec 4, fourth batch (written, not yet built or run): the interpreter's
      Vec side table is indexed by address and by handle (interp.fd
      `vst_by_addr`/`vst_by_handle`, kept by `interp_vst_push`, the four
      pushes); `Interpreter_lookup_vec_value` and `Interpreter_find_vec_addr`
      look up through `interp_vst_at_addr`/`interp_vst_at_handle`, which fall
      back to the scan when a position does not hold the key, so the answer is
      the scan's. Left: the builtin dispatch table itself, run on Vec-heavy
      tests, the timing.
      `Interpreter_call_runtime` (interp.fd:6692) is 3,072 lines and `call_runtime2` 1,452, with 449 `if name == "…"` tests per call; `lookup_vec_value` (:10661-10690) scans linearly; every instruction re-runs the 2g.60 late-alloca probe (:3250-3290).
      Done when: a builtin-heavy loop runs at least 3x faster on `fid run` with identical output. Related: CN93.
      Dec 17: 20 Vec builtins now resolve once to cached integer opcodes and dispatch through `Interpreter_call_vec_runtime`; every other builtin keeps its existing fallback. `fc85-builtin-dispatch-check.py` and `test_vec_builtins` pass on run, ccompile and native emit with identical output, but five interleaved runs of the builtin-heavy loop give median 1.301 s before and 0.973 s after: only 1.34x, below the required 3x, so this stays partial. The correctness gate is wired in main.yml.
- [~] FC92. Teach `fid fmt` to wrap long lines (L, feature).
      fmt.fd has no width rule (`format_source`, :1887-2390); compiler/*.fd has 1,006 lines over 200 columns (interp.fd:2083 is a ~90-field struct literal on one line) that `fmt --check` accepts.
      Done when: `fid fmt` leaves no line over 100 columns except strings and comments in compiler/*.fd, is idempotent, and the tests/fmt fixtures pass. Related: CN89.
      Dec 4 (written, not run with the new formatter): compiler/fmt.fd
      has a width rule: `format_source` prints as before
      (`fmt_print_flat`), then `fmt_wrap_lines`/`fmt_wrap_line` break
      each line over 100 columns between tokens: after `,` (not inside
      generics), after `(`/`[`, or before a binary `&&`/`||`/`+`,
      choosing the fewest enclosing brackets, then the loosest operator,
      then the rightmost place past a third of the line; the next piece
      is one level deeper, two for an `if`/`while`/`fn` header, the same
      level between struct-literal fields; strings, comments and lines
      inside multi-line strings are never touched; if a token cannot be
      found in the printed line the line is left alone;
      `FID_FMT_WIDTH=<n>` sets the width, 0 turns the rule off. It is
      stable because the printer joins every one of those breaks back:
      checked Dec 4 with build/r11/fid.exe (the old printer) on the
      seven new fixtures (tests/fmt/wrap_call, struct, signature, binop,
      if, keep, idem), each rejoined to its flat form. The expected
      files come from a Python port of the code (scratchpad
      wrap_sim.py), not from fid; `fid check compiler/fmt.fd` passes.
      compiler/*.fd has 7,754 code lines over 100 columns today (1,099
      over 200); the port leaves 1,658, all but 27 because of long
      strings. So that `fmt --check` does not reject most
      compiler/stdlib files once built, scripts/fmt-check.sh's step 1
      (the tree, CI's fmt step) runs with FID_FMT_WIDTH=0
      (TREE_FMT_WIDTH overrides it), decided Dec 4; the fixtures and
      steps 2-4 use the rule. Still needed: build fid, run `SKIP_TREE=1
      scripts/fmt-check.sh`, reformat the tree with CN89 and drop
      TREE_FMT_WIDTH's default of 0, handle deep indentation and lines
      ending inside a multi-line string, docs/reference/tool.md; then
      [x].
      Dec 24: `release/fid.exe run tests/tooling/fc92_formatter_unit.fd --target x86_64-windows` executes the current fmt.fd directly and passes all seven wrap fixtures (input equals expected, formatting expected is stable, and a second format is idempotent). This replaces the old Python-port-only evidence for those fixtures; tree reformatting, deep indentation, multiline-string edges and the full fmt-check lanes remain.
      Dec 27 (release/fid.exe): `fid run tests/tooling/fc92_formatter_unit.fd`: PASS (7 fixtures). A raw line sweep of compiler/*.fd counts 8,478 lines over 100 columns in 91 files — the tree reformat (CN89) and `SKIP_TREE=1 scripts/fmt-check.sh` are still the unfinished part, so the done-when is not met.
      Dec 27, latest build (build/selfhost-om166-v3/fid-dev.exe, built
      Dec 27 from 29fd839e+changes): the same unit — PASS (7 fixtures).
      The tree-reformat blocker is unchanged.

## Encoders, object writers and the Windows backend (pe_ir)

- [>] FC99. Jump tables and switch plans on pe_ir (M, perf). → merged into OM69 (optimisation-roadmap.md), Dec 4 2026; its text is kept there.
- [~] FC100. Branch relaxation (short jumps) in pe_ir (M, perf).
      Verified Dec 4 with build/r16 (two-step build r15 -> r16a -> r16; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23; LSP probes, midend 114 ok, switch-check ok): tests/nattools/fc100_relax_check.sh: 8 of 8 programs the same with and without FID_PE_OFF=relax (output, exit code, panic lines); .text 1,567,744 -> 1,518,592 bytes over the 8 (hello 186,880 -> 181,248; 48,871 bytes of jumps taken out). Not done: the compiler's own .text (SELF=1) and the whole suite on/off.
      `PeirEnc_jmp_label`/`jcc_label` (pe_ir_enc.fd:1061-1081) always emit rel32; nat_ir has short forms (TG6).
      Done when: hello's and the compiler's .text shrink by a measured amount and the suite is unchanged with `FID_PE_OFF=relax` on and off. Related: TG6.
      Dec 4 (written, not yet built or run): per function, after its body,
      cold paths and cold panic blocks and before its line trailer
      (pe_ir.fd `PeirGen_relax_fn`), `PeirEnc_relax` (pe_ir_enc.fd) takes
      the jmp/jcc rel32 that jmp_label/jcc_label noted since
      `PeirEnc_relax_begin` whose target label is placed inside the
      function, shortens those whose displacement fits a signed byte (EB d8,
      7x d8) to a fixed point (pe_ir puts no padding inside a function, so
      removing bytes only brings code closer and a short jump stays in
      reach), checks every short displacement in the final layout (any
      surprise: nothing changes), rewrites the bytes and moves what points
      into them: the labels placed in the function, its label and .rdata
      references (the short jumps' own are resolved and dropped) and the
      CN73 panic rows (`PeirEnc_relax_map`). Calls stay rel32 (no short
      form). All of that happens before the B5 function cache captures the
      bytes, and the cache key holds FID_PE_OFF. Not relaxed: bare images,
      functions with debug rows (`-g`: their line rows, inlined runs and
      variable ranges are taken as they are emitted) and functions with
      asm!. Raw hand-coded short jumps in pe_ir.fd (u64->float, fprem
      loop) span no label jump. Switch FID_PE_OFF=relax;
      FID_PE_RELAX_STATS=1 prints each function's bytes before and after.
      Check written: tests/nattools/fc100_relax_check.sh (hello,
      tests/nattools/fc100_relax_prog.fd and six suite programs: loops, a
      match, closures, tasks, an overflow panic; same stdout, stderr with
      the panic lines, and exit code both ways, the bytes taken out; SELF=1
      also emits compiler/main.fd both ways for the compiler's .text).
      Left: build, run the check and the Windows emit lane with and without
      the switch, measure hello's and the compiler's .text; relaxing `-g`
      functions (remap lrows, dbg_ends, the inlined runs) is a follow-up.
      Dec 18 (the same copy): tests/nattools/fc100_relax_check.sh: 8
      same, 0 differ, 0 build failures; hello's .text 1,588,736 ->
      1,540,096 bytes (raw), 88,892 bytes of jumps taken out; the panic
      lines are the same both ways. Left: SELF=1 (the compiler's own
      .text both ways, two native self-compiles) and the Windows emit lane
      with FID_PE_OFF=relax on and off.
      Dec 26 validation: the known-good compiler passes all 8 focused comparisons; total `.text` is 1,661,952 -> 1,608,704 bytes and 52,493 bytes of jumps are removed. The rebuilt compiler also shrinks all 8 images (1,667,072 -> 1,614,336 bytes), but `test_match_nested` segfaults in both modes. The script initially called identical exit-139 outcomes `SAME`; it now checks expected statuses and correctly reports this case as `DIFF`. SELF=1 and the Windows emit lane remain.
- [~] FC103. Retire `fid build-x86` and its x86.fd, elf64.fd and linker.fd (M, health).
      Only `build-x86` reaches them (compiler.fd:46-48, 9662; main.fd:253, ~6.6K lines); x86.fd emits placeholders for MakeDyn/DynCall/TryUnwrap/asm (:858-941), elf64 turns unknown instructions into NOPs (:1787, :2128), the linker drops RELA addends (:729, :768).
      Done when: the modules are deleted, `fid build-x86` names `emit --target x86_64-linux`, and the fixpoint holds. Related: MI18.
      Dec 24: build-x86 is now a compatibility redirect to cmd_build with an x86_64-linux machine-layer target and an explanatory note. compiler.fd no longer imports elf64/linker/x86 and build_x86_linux is removed, so the unsafe placeholder backend is unreachable; CLI help and current reference documents name the alias. Left: delete the three unused source modules with approval, execute the redirect with a current-tree compiler, and run the fixpoint.

- [~] FC109. Pass debug info to the DWARF and PDB writers as typed records (M, health).
      Variables, inlined calls and types travel as tab-separated `Vec<str>` globals (`g_nat_dbg_vars` :4528, `g_nat_dbg_inl` :4541, `g_nat_dbg_types` :4318) that nat_enc parses back (:5154); nat_enc has 43 globals.
      Done when: the globals are gone, pe_dwarf_vars and pe_pdb_check pass, and hello -g's DWARF is byte-identical.
      Dec 24: g_nat_dbg_vars, g_nat_dbg_inl and g_nat_dbg_types now hold NatDbgVars/NatDbgInline/NatDbgType records, including typed lexical scopes, location places and numeric code ranges. Legacy producer text is decoded once by explicit handoff adapters; the DWARF writer no longer splits records or reparses locations/runs, and PE saves/restores the typed globals. pe_dwarf_vars_unit + pe_dwarf_vars_check.py and pe_dwarf_inl_unit + pe_dwarf_inl_check.py pass (including llvm-dwarfdump --verify). Left: construct records directly in nat_ir/pe_ir and remove the legacy adapters, run pe_pdb_check, and compare hello -g DWARF byte-for-byte with a current-tree compiler.
      Dec 26 validation: the known-good compiler passes both DWARF checks and `pe_pdb_check.py --unit` (242 procedures, 241 publics, 16 line rows, including dbghelp). The rebuilt compiler fails `pe_dwarf_vars_unit` with invalid memory in `nat_dwarf_build` and fails the PDB unit with invalid memory. Legacy adapter removal and byte-identical hello `-g` DWARF remain.
- [~] FC110. Split nat_enc.fd and move the selection evaluator out (M, health).
      13,818 lines: three ISAs' encoders (:238-2670), ELF/PE/Mach-O, DWARF, SHA-256 (:8090) and ~3,100 lines of the FID_VERIFY-only evaluator (`nsel_*`, :10685-13818) linked into every fid.
      Done when: no file is over ~5K lines, emit output is byte-identical and the fixpoint holds.
      Dec 4 (written, not run): compiler/nat_enc.fd (14,031 lines) was split by pure move into nat_enc.fd (4,243: the code buffer and the A64/RV/RVC/x86-64/vector/Thumb encoders), nat_obj.fd (3,284: ELF/PE/Mach-O/COFF writers, SHA-256, hot order, line files), nat_dwarf.fd (2,638: debug sections, eh_frame), nat_asm.fd (774: asm! thunks) and nat_sel_eval.fd (3,145: the FID_VERIFY selection evaluator). nat_enc.fd imports the four, so its importers see every moved function as before; the new modules call nat_enc's `pub` items without importing it, as iropt_me does iropt's. Eleven helpers became `pub` (now called across a module boundary). A line-by-line check found every original line present and in order; `fid check compiler/nat_enc.fd` passes. Still needed: a build, byte-identical emit output on the Linux targets, `--nat`, Mach-O and objects (and -g), the 3-stage fixpoint, the four files added to the coverage goal list (scripts/verify/coverage.py, tools/coverage.fd), and the module count (64) in counts.md and AGENTS.md; then [x].
      Dec 24: both coverage goal defaults now include nat_obj.fd, nat_dwarf.fd, nat_asm.fd and nat_sel_eval.fd alongside nat_ir/nat_enc/rules/egraph. The build, byte-identity/fixpoint and generated module-count updates remain.

## Optimizer, translation validation, WebAssembly and GPU

- [~] FC114. Run rules and the e-graph on the default Windows `emit` (M, perf).
      Dec 4, fourth batch (written, not yet built or run): `FID_PE_RULES=1`
      runs `rules_run` and `egraph_run` on the default Windows `emit` after
      iropt (main.fd `pe_rules_on`, `pe_rules_egraph`; also on PE88's unpruned
      retry), each checked by the IR verifier under FID_VERIFY, with a `[prof]
      pe_ir rules+egraph` line; the switch is in inc.fd's build key. Off by
      default. Left: the suite on emit with it on, the `SUITE=game` geomean,
      then default on.
      pe_ir (main.fd:9776-9778) calls only `iropt_native`; nat_ir also runs `rules_run` and `egraph_run` (main.fd:9470-9488), so the backend the benchmarks measure gets no pure-call CSE, readcse, float folding or placement.
      Done when: the suite verdicts on emit are unchanged with them on, and the native geomean of `SUITE=game` does not regress.
- [~] FC116. Prove counted loops over a Vec reached through a struct field (M, perf).
      Verified Dec 4 with build/r16 (two-step build r15 -> r16a -> r16; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23; LSP probes, midend 114 ok, switch-check ok): tests/tooling/fc116-regexredux-check.sh: find_at keeps 2 bounds checks, was 4 (removed 3 -> 5); field_replace_via_call keeps its check, field_sum loses it; 254 functions found that keep their callers' Vecs; native regexredux output identical on/off (2268963707), test_verify_bm_regexredux 1744902037. Not met yet: a quiet-machine timing (one busy run: 1468 ms on, 1392 ms off, noise).
      The old `pidigits` target is stale: it now updates BigInts in place, and `bi_mul_small_limbs`/`bi_mul_small_at` use raw-pointer loops, not bounds-checked Vec reads (stdlib/bigint.fd:458-483, 700-714). `test_fc116_vec_field` proves the local field case, but does not measure a real workload.
      Retarget measurement to `regexredux`: its `Pat` stores `sets`, `star`, `alts`, and `first` Vecs in struct fields; `match_at` and `find_at` access them (bench/game/fides/regexredux.fd:19-28, 161-200). Current explain keeps 13 checks in `match_at` and 4 in `find_at`.
      Done when: explain removes a field-Vec bounds check on this workload and native regexredux improves on a quiet machine with identical output.
      Dec 26 validation: `fc116-fc117-check.sh` passes all six focused explain assertions with both compilers. No new quiet-machine regexredux timing was collected, so the performance requirement remains unmet.
      Dec 4 (written, not yet built or run): the field identity already
      held (peir_same_vec follows GetFieldPtr chains); what kept find_at's
      two `p.alts.get(a)` / `p.alts.get(a + 1)` checks (counted loop `a <
      p.alts.len() - 1`) was the call to match_at in the body: any call but
      peir_call_keeps_lens's names counted as shortening every Vec.
      checks.fd `peir_note_vec_safe` now finds the functions that,
      transitively, store and struct-copy only into their own Allocas (or
      fields of them), have no CallPtr/DynCall/asm/region/persist/txn/grad
      instruction and call only keeps-lens names or such functions (a
      greatest fixpoint over the call graph, so match_at's recursion is
      fine); `peir_may_shorten` lets a call to one through. It is computed
      at the end of iropt_native (cleared at its start, so the passes see
      none; the backends' peir_unchecked_ops see it) and by explain_checks;
      `iropt: vsafecall N functions ...` under FID_IROPT_STATS. Switch:
      FID_IROPT_OFF=vsafecall. Expected: find_at 4 kept -> 2 kept;
      match_at's 13 are not loop-over-field cases (its index `it` and `pos`
      have no range: LF10 gets nothing through match_at's self-recursion,
      a fixpoint over recursive calls would be its own goal). Check:
      tests/tooling/fc116-regexredux-check.sh (explain counts on and off,
      test_fc116_vec_field's negative case, native output on/off with a
      timing, test_verify_bm_regexredux's value). Risk: like LF10's facts
      the set is a global that a later C build in the same process (fid
      serve) would still read. Left: build, run the check, the suite on
      emit and --nat, a quiet-machine timing of native regexredux; then [x].

- [~] FC120. Cut the cost of paramrange (about 30% of the optimizer) (M, perf).
      Verified Dec 4 with build/r16 (two-step build r15 -> r16a -> r16; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23; LSP probes, midend 114 ok, switch-check ok): tests/tooling/fc120-paramrange-check.sh: paramrange 333 -> 113 ms on json.fd (35% -> 17.8% of iropt), 274 -> 111 ms on compiler.fd (32% -> 19.9%); images identical with prmfast, rangerows and both off on json, compiler.fd and regexredux, explain output identical. Not met: under 10% (next: a cheaper scan, as noted above).
      `FID_IROPT_STATS=1 emit`: paramrange 126 of 421 ms on bench/work/json.fd and 191 of 628 ms on compiler.fd; the optimizer takes longer than native code generation.
      Done when: paramrange is under 10% of iropt on both programs with an identical image. Related: LF10.
      Dec 4 (written, not yet built or run). Measured with build/r15 (13:19,
      busy machine, least of 3): json.fd paramrange 333 of 939 ms (35%),
      compiler.fd 274 of 852 ms (32%). A stack sample of r15 (frame-pointer
      walk, 629 samples in paramrange) puts 92% of it in peir_range_ops (the
      whole range analysis of every caller, twice); inside that 81% is
      peir_range_scan, ~10% making and freeing nvals x 3 empty id lists, ~6%
      reading FID_IROPT_OFF/argv four times per call. Changes, all giving
      the same facts: (1) round 2 replays round 1's joins and return range
      for a function whose analysis cannot change (no own parameter fact,
      no call to a function with a return range: the only inputs that
      differ between rounds); (2) a caller wanting no return range whose
      calls reach only parameters already at [MIN, MAX] this round is not
      analysed; (3) the range switches are read once per batch (one off-list
      read per peir_range_ops elsewhere); switch FID_IROPT_OFF=prmfast for
      1-3; (4) the per-value id lists are made on first use
      (FID_IROPT_OFF=rangerows); (5) peir_filled_vecs and peir_range_ops
      match instructions in place instead of copying them. (4), (5) and the
      single off-list read also speed up the backends' range analysis.
      Not known until built: how many functions round 2 still analyses; if
      that is most of them, paramrange lands near 15-20%, not under 10%, and
      the next step is making peir_range_scan itself cheaper (peir_edge_fact
      / peir_range_refine, peir_join_set). Check:
      tests/tooling/fc120-paramrange-check.sh (share on json and compiler.fd,
      LIMIT=10; identical image with prmfast, rangerows and both off on
      json, compiler and regexredux; identical explain output). Every build
      it compares sets FID_IROPT_OFF (to a dummy name at least): with r15
      any non-empty value gave another image than an unset one, whatever
      the names. Left: build, run it; then [x] if the share is met.
- [~] FC121. Cover the remaining optimizer passes with translation validation (M, test).
      The hooks now cover envtrim, dynspec, closuredevirt, fielddevirt, deadf, vecsroa/soleown, `iro_version`, rules.fd and egraph.fd in addition to the earlier module passes.
      Done when: `FID_TV_INJECT=<pass>` faults are caught for each in tv-check.sh. Related: RL5, VF6.
      Dec 6: build/batch50/fid-tvstore.exe passes the complete directed
      tv-check.sh gate with 0 failures. tvm_dyn after dynspec and tvm_field
      after fielddevirt are now accepted: struct-typed Store and StructCopy
      use the module's layouts and copy whole words as the backends do.
      tv_passes.fd keeps its nine-line output, with 419 checked, 0 rejected,
      plus 27 checked and 0 rejected after the mid-end. All ten injections
      (closuredevirt, dynspec, fielddevirt, vecsroa, envtrim, quietcall,
      version, deadf, rules and egraph) are caught with none missed.
      Still needed: the SUITE=1 false-rejection lane; then [x].
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree, `fid 0.8.9+dev`): tests/tooling/tv-check.sh: 25 OK, 0 failed; the
      ten injections are caught, none missed. The Done-when holds. Still
      needed before [x]: the SUITE=1 false-rejection lane.
      Dec 26 validation: both compilers pass the directed gate: all ten injected pass faults are caught, `tv_passes` has 0 rejected results, and expected output is unchanged. Both runs still report the same three unrelated gate failures (two unavailable C builds and no z3); neither directed FC121 check fails. The SUITE=1 lane remains required.
- [~] FC122. Evaluate floats and u64 mul/div in the translation validator (M, test).
      The evaluator models f64/f32, conversions and exact u64 multiply/divide/remainder; it now also handles ConstFloat and C-style float remainder in constant folding.
      Done when: `FID_VALIDATE=1 emit` of nbody checks its functions and rejects an injected float fault. Related: VF6.
      Dec 6: build/batch50/fid-tvstore.exe passes the complete directed
      tv-check.sh gate with 0 failures. The standalone and in-compiler
      self-tests pass 26/26 cases, including correct and deliberately wrong
      float-remainder folds. tv_float_nbody.fd keeps its expected eight-line
      output, with 35 tvf_ and 9 nbody results accepted, 0 rejected, and all
      9 injected float faults caught. Spectral (8 accepted results) and
      mandelbrot (4) also keep their expected output with 0 rejected.
      Still needed: the SUITE=1 false-rejection lane; then [x].
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree, `fid 0.8.9+dev`): `FID_VALIDATE=1 emit
      tests/verify/tv_float_nbody.fd`: 850 pass results checked, 0 rejected,
      752 not checkable; tv-check.sh: tv_float_nbody keeps its output (70 tvf_
      and 18 nbody results accepted) and 18 injected float faults are caught,
      none missed. The Done-when holds. Still needed before [x]: the SUITE=1
      lane.
      Dec 26 validation: both compilers preserve nbody output, accept the nbody/tvf results with 0 rejected, and catch all 9 injected float faults; spectral and mandelbrot also pass with 0 rejected. The same three unrelated C/z3 gate failures remain, and the SUITE=1 false-rejection lane is still required.
- [~] FC123. Settle the six passes marked done but still opt-in (M, health).
      branchfold, simplify, ipcp and rotate need `FID_IROPT_ON` (iropt.fd:224-260); switch and ivsr are missing from `IME_DEFAULT_ON` (iropt_me.fd:206); their entries ME12, ME14, ME23, ME28, WP13 are marked done.
      Done when: each is default-on with a suite run recorded, or deleted. Related: RL3.
      Dec 18 (the same copy; the passes switched on with FID_IROPT_ON, no
      build): tests/tooling/midend-optin-check.sh with
      IME=branchfold,simplify,ipcp,rotate,switch,ivsr over its 37 programs
      (pe_ir, FID_VERIFY=1): 32 print the same with the passes on and off, 1
      does not. The one is ipcp: with FID_IROPT_ON=ipcp alone,
      tests/bootstrap/test_vec_builtins.fd prints `[] len 0` where it prints
      `[1 5] len 2`, the &mut Vec miscompile the note at iropt.fd (WP13)
      describes; each of the other five alone leaves it unchanged. So five
      can go into IME_DEFAULT_ON, with a build and a suite run to record, and
      ipcp has to be fixed or deleted.
      Dec 20 (perf batch): the six are in IME_DEFAULT_ON now
      (iropt_me.fd, evidence and gate written at the list): BG510-512 are
      fixed and the four repro tests are right on run, ccompile, emit and
      nat with all six on. Measured (build/perfbatch/fid-promoted, 16
      units at -O2; the work set with the six on and off, interleaved
      best-of-3, build/perfbatch/TOUCHED.md): compiler 0.955, hash 0.967,
      fileread 1.001, json 1.007, regex 0.992 — the long programs are
      neutral to slightly faster with them on; sort and strings (~0.12-0.2 s)
      are below this machine's noise floor that night (the same OFF binary
      measured 0.116 and 0.140 s in different windows; another session was
      building), and best-of-7 interleaved on sort shows no reproducible
      harm (on 0.135, off 0.140). FID_IROPT_STATS on json: branchfold -25
      instructions, ivsr 8-15 strength reductions, rotate 37 loops.
      Dec 20 (the two gates on build/perfbatch/fid-promoted):
      tests/tooling/midend-optin-check.sh, IME=the six, FID_VERIFY=1: 37 of
      37, 0 differ or fail to build, pe_ir and nat rounds, the four BG
      repros included (build/perfbatch/optin-check.log). The emit lane
      (scripts/suite-all.sh native:x86_64-windows-pe, JOBS=4): 1,641 passed,
      0 failed with the six default-on; its one "did not build" was
      test_str_bytes_bulk.fd (new that night) in test_* shape, which
      tests/bootstrap does not take — converted to program format and
      re-run on the lane: 1 passed, 0 failing
      (build/perfbatch/suite-fc123*, logs there). The leak gate: 27 of 28,
      the one failure arc_vec_shared pre-existing on the Dec 18 binary and
      in the untracked arc_vec.fd WIP (build/perfbatch/BUGS-found-in-tree.md
      3), not these passes. Left before [x]: the quiet-harness rows
      (bench/quiet-run.sh; optimization.md section 6).
      Dec 18 (a compiler built from HEAD bcb61b2d with the six passes on
      by default, one stage with zig cc:
      build/goal-triage-1218/fid-patch/fid-final.exe; and the 13:08
      build of build/goal-vec-native without them): not default-on. The
      emit lane of the suite (scripts/suite-all.sh
      native:x86_64-windows-pe, 1,473 tests reached before the 90-minute
      cap: 1,415 passed, 46 skipped by the lane, 7 not built on this
      backend for reasons of their own) failed four tests, and each
      passes with FID_IROPT_OFF naming one pass: switch miscompiles
      tests/bootstrap/test_midend_inline2_limits.fd, test_machine_rvc.fd
      and test_std_haptics.fd; simplify miscompiles
      test_ssa_exit_bound.fd; ipcp shares the last two with switch
      (BG510, BG511, BG512). The first two fail the same way with only
      that pass on, on the 13:08 build too. branchfold, rotate and ivsr
      broke nothing in that lane, but the 37 programs of
      tests/tooling/midend-optin-check.sh were not enough to see these
      four: the passes stay opt-in until their bugs are fixed. Kept:
      ipcp no longer takes a candidate among the functions machine code
      calls by name (iropt.fd: !ir_dfe_root), which was the miscompile
      of test_vec_builtins.fd; with only ipcp on, that test,
      test_machine_rvc.fd, test_std_haptics.fd and
      test_midend_inline2_limits.fd pass.
- [~] FC124. Keep one inliner, one forwarder and one induction-variable pass (L, health).
      `iropt_me.fd ime_inline_with` is now the one general inliner, including
      the closure-only mode; `iro_inline` and `iro_inline_in` are compatibility
      wrappers. `ime_forward` is the one store-to-load forwarder and
      `egraph.fd eg_forward` only adapts its live-load statistics. `iropt.fd
      iro_iv` is the one IV transform, with `ivsr` retained as a compatibility
      switch and statistics label. `iro_promote` deliberately remains the
      non-SSA mem2reg fallback, not another general store-to-load forwarder.
      Done when: one of each remains with identical suite verdicts and no `SUITE=game` regression.
      Dec 26: removed the legacy `iro_inline_function`,
      `ime_strength_reduce`/`ime_reduce_one` and their duplicate dispatch.
      `tests/tooling/fc124_consolidation_unit.fd` passes under `fid run` with
      FID_VERIFY=1 in the default, `ivsr`-compatibility and closure-only
      configurations; the default source unit also passes through generated C.
      It covers constant-argument/once-called and closure-only inlining, local
      and element forwarding, the e-graph adapter, non-SSA promotion, bounded
      and wrapping IV reduction, and pipeline uniqueness. The existing
      fid-dev.exe also passes native base/off differentials for inline, forward,
      promote, both bounded IV fixtures and both panic fixtures; its emit lane
      predates these source edits and is supplementary only. Left: a serial
      rebuilt-compiler run, full-suite verdict equivalence and the SUITE=game
      comparison before [x].
- [~] FC127. Emit structured control flow in SPIR-V (M, feature).
      gpu.fd:296-299: no OpSelectionMerge/OpLoopMerge, so Vulkan's validator rejects any kernel with a branch or loop.
      Done when: a kernel with an if and a loop passes `spirv-val --target-env vulkan1.0`. Related: AI87.
      Dec 26 validation: `release/fid-dev.exe` and the rebuilt `build/selfhost-fc26-equality/fid-dev.exe` both pass the focused run, C, `pe_ir` and `--nat` comparisons and every structural PTX/SPIR-V assertion in `gpu-spirv-val-check.sh`. Both hosts still report `skip spirv-val: not on PATH`; the required Vulkan 1.0 validation was not run, so this remains partial.
      Dec 4 (written, not run): compiler/gpu.fd writes structured SPIR-V: each loop gets its own header with OpLoopMerge and its own continue block (every back edge goes through it), each loop's single exit becomes its merge block, every two-way branch that is not a break or continue gets OpSelectionMerge at its post-dominator inside the loop, merge blocks are split off when one would serve two constructs, and blocks are written in reverse postorder (`gpu_cfg_build`, `gpu_dom`, `gpu_cfg_sel_merge`, `gpu_cfg_structure`). An irreducible flow, a loop with two exits or a break across two loops keeps the old output with the warning "the control flow is not structured". Every `@kernel` is now an entry point. Test: tests/bootstrap/test_fc127_gpu_structured.fd (an if/else, an if in a loop, a loop in a loop with a break), checked by tests/tooling/gpu-spirv-val-check.sh (spirv-val --target-env vulkan1.0 when installed). `fid check compiler/gpu.fd` and of the test pass. Still needed: a fid built from the tree, the check run with spirv-val installed, and the test on `run`; then [x].
- [>] FC129. Replace core's heapsort behind `Vec::sort` (M, perf). → merged into CN27 (cons-roadmap.md), Dec 4 2026; its text is kept there.

## Tools: ark, lsp, debugger, scribe, veil, cparser

- [~] FC137. Run the LSP, debugger and coverage checks in CI (S, test).
      Dec 4: editors.yml runs lsp_tl4_features, lsp_tl4_gaps (inlay hints), lsp_bug_fixes, lsp_fc134_dependents, fid-debug-session-check, test-coverage-check and scribe-annotations-check, each its own step; all 7 pass locally. Left: a CI run, and a deliberate break in handle_inlay_hints turning it red.
      scripts/tl/lsp_tl4_features.py, lsp_tl4_gaps.py, lsp_bug_fixes.py, tests/tooling/fid-debug-session-check.sh and test-coverage-check.sh are in no workflow and neither tier script; only lsp_probe.py runs (editors.yml).
      Done when: a deliberate regression in `handle_inlay_hints` fails a CI job.
      Dec 7: editors.yml now runs all 7 FC137 checks as separate CI steps (editors.yml:96-122) on a built release/fid-dev — the CI run exists. The deliberate-regression confirmation (modify handle_inlay_hints, confirm the job goes red, revert) needs a compiler build and is deferred so it does not share the commit limit with the other session's build.
      Dec 29: the regression half is proved; the job still cannot run
      it. Two compilers emitted from a clean worktree of b3933302
      (--memory=low, into build/fc137): fid-head.exe (98 s) passes
      scripts/tl/lsp_tl4_gaps.py with 5 ok and exit 0; the same tree
      with one token of `handle_inlay_hints` regressed (its type-hint
      call gets an empty statement list; in the scratch copy only, the
      working tree untouched) gives fid-reg.exe (105 s), and the CI
      step's own command prints 2 FAIL and exits 1, which fails a step
      that has no continue-on-error. The job: editors.yml runs on
      workflow_dispatch only and had not run since Dec 20. Dispatched
      twice: 52605320080 stopped at the static step, on a check stale
      since Dec 26 (the Emacs eglot entry; fixed in cba3d75c);
      52608188584, on cba3d75c, stopped at the Zed check: the
      committed grammar src is tree-sitter 0.25.10's (3acf7ebf, Dec
      20) and the workflow pins tree-sitter-cli 0.27.2, which
      zed-check.sh diffs it against. No FC137 step has run in CI
      since Dec 20. Left: regenerate editors/tree-sitter-fides/src
      with 0.27.2 and commit it, a dispatched run that is green
      through the seven steps, and a trigger for the job.
- [~] FC144. Sign and verify the ark registry index (M, feature).
      `ark_update_index` (ark.fd:1474-1486) trusts whatever git returns; index lines (`ark_index_line`, :1510) carry no signature.
      Done when: a fixture with one tampered line is rejected with a clear error and a signed fixture passes. Related: N6, CD6.
      Dec 4 (written, not run): an index file <name> is signed by <name>.sig, the Ed25519 signature (stdlib/ed25519.fd) of its bytes in hex. ark trusts the key in ARK_INDEX_KEY, else ~/.ark/index-key, never one from the index; with a key every read (ark_index_lookup, ark_index_has, ark_index_versions, through ark_index_read) fails on a missing or wrong signature with an error naming the file; with none the index reads as before unless ARK_REQUIRE_SIGNED=1. `ark index-sign <dir> [name...]` signs with ARK_INDEX_SEED, `ark index-key` prints its public key, and publish/yank re-sign the file they change when the seed is set. Test: tests/bootstrap/test_fc144_ark_index_sig.fd (RFC 8032 test 1, a signed file passes, one changed line and an unsigned file rejected, no key, required key). Still needed: run the test and tests/ark/ark-safety.sh; sign the default registry (pledgeandgrow/pacts) and ship its public key with fid, so the default index is checked without setting anything; then [x].
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree, `fid 0.8.9+dev`): tests/bootstrap/test_fc144_ark_index_sig.fd: 4
      of 4 (tampered error, unsigned rejected, no key reads, required no key
      rejected); tests/ark/ark-safety.sh: 8 of 8. The Done-when holds. Left
      before [x]: sign the default registry and ship its public key with fid
      (ARK_INDEX_SEED is the maintainer's).

## Across the compiler

      Dec 4 (written, not run): cparser.fd binds `struct T {..};`, `typedef struct [T] {..} N;` as `@repr(C) pub struct` (cp_struct_body: scalars, pointers as i64, char* as str, structs bound before by value, `float x, y;` as two fields); a bit-field, an array, a nested body or an unknown type leaves the struct out, listed with the reason. Float #defines become `pub const N: f64`, string ones (adjacent literals joined) `pub const N: str`; the other object-like #defines are listed under "#defines not bound" (at most 100). Test: test_fc148_parse_header_structs.fd on at_import/fc148_structs.h (SDL_Point, SDL_FRect, an sqlite3_vfs-like struct, nested and skipped structs). Still needed: run it; parse-header of the real SDL_rect.h and sqlite3.h with `fid check` on the output; a test that compares a field offset with the C compiler's offsetof (ccompile); then [x].

- [~] FC149. Split the giant functions that dominate compile time and review risk (L, health).
      Function sizes:
      - typechecker.fd: `TypeChecker_check_expr_inner` 1,876 lines, `check_stmt_inner` 1,191, `check_method_call` 1,136.
      - lower.fd: `Lowerer_lower_expr` 2,111 (302 vars, recursive, ~16K lines of C), `lower_stmt_inner` 1,560.
      - pe_ir.fd: `PeirGen_gen_inst` 1,448.
      - main.fd: `cmd_build` 1,197 (44 flag scans).
      - compiler.fd: `build_program_with_path_borrowck` ~1,146.
      - codegen_c.fd: `gen_inst` 1,154.
      - nat_ir.fd: `ng_mir_alloc_body` 984, `ng_gen_inst` 583, `nat_generate_image1` 552.
      The C build has to compile units holding a function over 500 KB of C one at a time (AGENTS.md).
      Done when: no function in these files exceeds 400 lines; self dump-c, `check compiler/main.fd`, conformance output and native images are byte-identical before and after each split; lowering and type-check times are not worse.
      Dec 24: extracted codegen_c.fd's dynamic-call emission from gen_inst into cg_emit_dyn_call as part of FC65, reducing one listed giant function while preserving its behavior through the generated-C execution test above. The other listed functions and the <=400-line criterion remain open; this is a small increment, not FC149 closure.
      Dec 25: no additional function split is claimed. The <=400-line criterion is still unmet, and this lane had no current-tree compiler with which to prove the required per-split dump-C/native-image byte identity and unchanged lowering/typecheck times. The entry is [~] solely for the recorded FC65 extraction, not for new Dec 25 compiler code.

- [~] FC151. Stdlib coverage debt: the modules whose tests call under half their public functions (L, quality).
      Today (Dec 21, 2026): scripts/stdlib-coverage.py counts 8,573 of
      12,409 pub fns called (69.1%), 59 modules under half. Tranches
      banked: units 12.8->73.0 (test_units_api.fd), ros2_msg
      32.5->83.1 (test_ros2_cdr.fd), exi 44.6->71.6 (test_exi_bits.fd),
      rsa 35.6->71.1 (test_rsa_math.fd), png/jpeg helpers pinned
      (test_png_jpeg_helpers.fd). Worst left: core itself (355 pub fns,
      200 uncalled — the scan undercounts core's internal use; read the
      table as a signal, not a verdict), wide 21.0%, vec 13.6%,
      serialize 14.3%, metal 27.9%, fat32 37.8%, aarch64_sys 46.2%,
      http 46.5%, nn_module 47.9%; python waits on a CPython test seam.
      Done when: fewer than 30 modules under half and core, wide, vec and
      serialize each above 50%; every tranche is a test file passing on
      run and ccompile.
      Dec 24: tests/bootstrap/test_serialize_api.fd covers all 42 public serialize functions and passes on `run`, generated C compiled/executed by WSL cc, and Windows `emit --target x86_64-windows`. scripts/stdlib-coverage.py reports serialize 42/42 (100.0%, up from 6/42, 14.3%). tests/bootstrap/test_vec_api.fd then covered every extended vector API; it exposed vec_find_opt_value returning the matching index instead of the matching value, now corrected in stdlib/vec.fd (vec_find_index remains the index lookup). The vector test passes on run, generated C and Windows emit; focused coverage reports vec 59/59 (100.0%). Core, wide and the remaining under-half modules are still open.

- [~] FC152. Converge the stdlib error model on docs/reference/stdlib-error-policy.md (L, quality).
      Today (Dec 21, 2026): of 11,697 typed pub fns, 81 return Result and
      68 Option; 48 document "0 on failure" sentinels; `_safe` variants
      exist in 4 of 468 modules; 1,081 panic(/assert( calls. The policy
      (rules 1-7) fixes the convention and lists the deviations; the Dec
      21 tranche documented the lenient contracts of csv_parse,
      xml_parse and toml_parse (http_client's status-0 was already
      documented), and game.fd's load_asset was the first repair
      (sentinel, p_str_free contract, text-only warning).
      Done when: every pub fn of the modules the book and examples
      exercise carries a /// contract line for its sentinel or panic
      paths, the policy doc's audit table has no undocumented row, and
      convergence proceeds per module — old entry points staying until
      the changelog says otherwise.
      Dec 24: repaired serialize without changing its entry points. serialize_save now writes the actual byte vector and returns false on write failure; serialize_load returns real file bytes and documents its empty-reader missing/unreadable/empty sentinel. f64 conversion uses p_f64_to_bits/p_f64_from_bits, and the nonexistent pledge_serialize.h dependency and null-pointer save/load calls are gone. The 42-function run/C/emit regression above verifies the contracts. Other modules and undocumented audit rows remain.

## Moved here on Dec 4 2026 from competitive-roadmap.md

> These goals kept their IDs and their whole text; competitive-roadmap.md keeps a `[>]` line for each.

### Track LG — Language depth (competitive)

- [~] LG3. Lifetimes the borrow checker can prove across functions, without
      Nov 22 audit: mostly done — signature-derived summaries
      (borrowck.fd:529-568), NLL last-use (:2335-2353), escape check
      (escape.fd:1043-1062). Precise gap: reads are not checked against
      an active `&mut` (only `&path` creation borrowck.fd:2324-2331 and
      mutations :2396-2408 are; using `m` while `r = id_mut(m)` is live
      passes); struct lifetime args are matched positionally, generic
      structs are not instantiated by lifetime (parser.fd:3864-3873).
      second-class limits where that matters (XL).
      Done (Nov 13 check): `fn f(p: &i64) -> &i64` — parameter-derived borrow
      returns are inferred and check clean.
      Done (Nov 15, `fid`): named lifetimes. `fn f<'a>(x: &'a T, y: &T) ->
      &'a T` lexes (`TokenKind::Lifetime`, lexer `read_lifetime`), parses
      (declared in `<...>`, `'b: 'a` accepted, `'static` free; an undeclared
      lifetime or a result lifetime no parameter carries is a parse error,
      `pd_check_lifetimes`) and is kept as `@lifetime` annotations (the type
      stays `Ref`). The escape check (`esc_analyze_func`) makes the signature
      the summary callers see and rejects a body returning a borrow of an
      untied parameter; the borrow checker (`bc_record_call_borrow`) makes
      `val r = f(&a, &b)` a borrower of `a`, so the borrow rules hold across
      the call. Tests: `test_frontend_lifetime`, `_lifetime_body_fail`,
      `_lifetime_borrow_fail`, `_lifetime_undeclared_fail`; reference.md §8.4.
      Done since (docs/reference/borrowchecker.md): every tied
      argument is its own borrow (`r`, `r#1`, ...), also for a call to a
      function without lifetimes whose result is a reference (every
      reference parameter); a mutable borrow passed on is handed over and
      comes back when the result ends (`bc_hand_over_mut`); method calls
      tie the receiver, and a user method is judged by its receiver (`&`
      or by value: a read, `bc_user_read_method`); lifetimes on trait
      methods are kept, an impl's ties are compared with the trait's
      (`TypeChecker_check_impl_lifetimes`) and calls through the trait use
      them; `struct View<'a> { r: &'a T }` may hold a reference and is held
      like one (escape.fd `g_esc_lt_structs`, `bc_record_struct_borrow`).
      Left: reads are not checked against a mutable borrow (using `m` while
      `r = id_mut(m)` lives is not an error); a struct's lifetime parameters
      are not matched by name against a signature's (one lifetime each, by
      the parameter's position); generic structs with lifetimes are not
      instantiated by lifetime.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      validated — the 24 test_frontend_lifetime*, test_frontend_method_*
      and test_frontend_trait_lifetime* files pass on run, ccompile and
      emit, and each _fail test's error matches its expect-error (a
      mutable borrow still active; an impl method tying its result to
      another parameter than the trait's). Left: as above;
      test_frontend_lifetime_struct_store_fail gives 2 errors (the first
      matches); not run on the Linux targets.
      Nov 27 (night): the read rule is in the tree, NOT yet validated by
      a built compiler. `check_read` (borrowck.fd): a read of a variable
      or of a field path of one while a mutable borrow of it, of a field
      under it or of a path above it is active is a borrow error
      (reference §8.4 rule 4); field-wise (`&mut s.y` does not stop a
      read of `s.x`); a borrower ends at its last use. Three commits:
      7b06ce65 (the rule; test_lg3_read_during_mut_borrow and the
      conformance file s8_4), 21e16421 (a temporary of the call being
      evaluated does not block a read of a later argument:
      `f(&mut g.e, read(g))`, also once a nested call activated it),
      4d7dcd55 (a released borrow stays in the table without a borrower
      and was counted as a named one; it rejected the compiler's own
      source at nat_ir.fd ng_mir_finish; test_lg3_read_after_released_
      mut). The stage-0 check is clean. The build of 06:35 (before
      4d7dcd55) rejects `check compiler/main.fd` at that one place; the
      build of 07:10 could not be used (its BG201 check rejected every
      plain float assignment; 647b4368 corrects it). To do with the next
      build, in this order: `STEPS="0 2 6" bash build/verify-nov27/
      validate-batch3.sh`, then steps 1, 3, 4, 5, 7 and 8 side by side
      (step 8: the test_frontend_lifetime* files, tests/conformance/s8_*
      and the LG3 tests). Then what is left of this entry: a struct's
      lifetime parameters are matched by position, not by name; generic
      structs with lifetimes are not instantiated by lifetime; the Linux
      targets.
      Nov 27 (night), 08:00: validated with the build of 07:41 (16 units
      at -O2, release/fid-night.exe): the three rejections (E080), the
      accepted tests, the compiler's own tree (`check compiler/main.fd`:
      no errors, 26 s) and LG3's gate: 154 of the 155 test_frontend_
      lifetime*, tests/conformance/s8_* and test_lg3_* files pass on run,
      ccompile and emit (s8_2_null_deref_panics fails with the compiler
      of Nov 25 as well). scripts/check-stdlib.sh: 390 of 403 modules
      build on their own; the 11 others fail the same with the compiler
      of Nov 25 (BG254, BG255, BG256; none a borrow error). The read rule
      is done; left of this entry: the line above.
- [~] LG4. Traits: bounds checked, associated types, default methods, trait objects
      Nov 22 audit: mostly done — bounds at calls (typechecker.fd:15699,
      :21798), associated types (:2440-2573, :2919-2962), default methods
      (compiler.fd:10858), trait objects on every backend (DynCall).
      Precise gap: the artifact cache drops generic trait methods'
      metadata (ast_ser.fd:2138-2143 skips annotations/type_params/
      is_async deliberately); GATs and generic impls stay uncompared
      (tc_impl_view_subst returns empty :2921-2923).
      (release K9 is the start) (L).
      Done (release K9, in `fid`): every bound of `T: A + B` is checked at the
      call; a type parameter is inferred or an error; turbofish with an arity
      check (`test_generic_bound_fail`, `test_generic_infer_fail`,
      `test_diag_turbofish_count_fail`). Left: associated types, default methods
      and trait objects, not checked against this goal.
      Nov 15: an impl method is checked against the trait's (parameter
      count, `self`, and every parameter and return type the trait writes
      concretely; `test_trait_sig_fail`, `test_trait_arity_fail`); `v as dyn
      Tr` needs v's type to implement Tr (`test_dyn_not_impl_fail`; it found
      no method at run time before), and `val d = v as dyn Tr` is a `dyn Tr`
      (its calls dispatch; untyped they looked for `dyn_<method>`);
      `impl<T> Tr for Slot<T>` parses, and a bare `self` in a generic impl is
      `Slot<T>` (it read the field after a `T` field from the wrong word, in
      plain generic impls too); `test_trait_generic_impl.fd` (defaults,
      overrides, bounds, trait objects) on the interpreter and C.
      Done (Nov 15, `fid`): a trait type naming `Self` or an associated
      type is compared too, as the impl must write it (`tc_impl_view_type`:
      `Self` the implementing type, `Item`/`Self::Item` the impl's binding;
      GATs and generic impls stay uncompared; `test_frontend_trait_self_fail`,
      `test_frontend_trait_assoc_fail`). Trait objects are sound at the type
      level: a struct, enum, string, bool or number where a `dyn T` is wanted
      (or the reverse) is a type error, since the object exists only where `v
      as dyn T` made it (`TypeChecker_dyn_incompatible`; it was "compatible
      with anything" and the call read the struct as an object;
      `test_frontend_dyn_coerce_fail`, `test_frontend_dyn_unwrap_fail`); a
      default method dispatches through `dyn` (`test_frontend_dyn_default`).
      Nov 17: generic methods on traits (`fn m<U: B>(..)`): a call binds the
      method's type parameters from its arguments and is monomorphized per
      type; bounds on them are checked at the call; an impl must declare as
      many type parameters and no extra bounds; a default body an impl does
      not override keeps them (compiler.fd fill_default_trait_methods); a
      generic method cannot be called through `dyn Trait` (not object-safe),
      the other methods still can (`test_trait_generic_method`,
      `test_trait_generic_method_generic_impl`,
      `test_trait_generic_default_method`, and the `_arity_fail`,
      `_bound_fail`, `_impl_bound_fail`, `_dyn_fail` tests).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      validated — test_trait_generic_method, _generic_impl, _dyn_fail,
      _arity_fail, _bound_fail and _impl_bound_fail pass on run, ccompile
      and emit, with the expected errors (type-parameter count, a missing
      bound, no call of a generic method through `dyn`). Left: ast_ser.fd
      does not serialize generic trait methods; _impl_bound_fail gives 2
      errors (the first matches); GATs and generic impls are still not
      compared with the trait.
- [~] LG16. C++ interop for the common cases (XL).
      Nov 22 audit: far more than the roadmap suggested — extern "C++"
      shim generation with classes as opaque handles, method/get/set
      wrappers, function-template instantiation, std::string crossing and
      exception catch (cparser.fd:2472-2498; tests at_import/
      test_at_import_cpp*, _tmpl). Precise gap (self-declared :2496-2498):
      class templates, operators, rvalue references, function pointers,
      variadics, std containers; and `fid emit` does not compile shims
      (the cpp: link marker is ccompile-only, main.fd:4658-4673).
      Nov 16 (not yet built), the first step: a C++ header (`.hpp`, `.hh`,
      `.hxx`, or one with `namespace`) imports through compiler/cparser.fd
      like a C one (`use lib` finds `lib.hpp`; `@import("lib.hpp")`).
      Functions with C linkage are bound (`extern "C" { }`, `extern "C" int
      f(..)`; `__cplusplus` is defined, so the usual guards hold); a function
      of `namespace a::b` is `a_b_<name>` in Fides (`fn f as a_b_f`, the C
      symbol unchanged); classes, templates, `using`, `friend` and operators
      are skipped, and so is a function with C++ linkage (a mangled symbol),
      each with a note in the generated bindings. Tests in
      tests/bootstrap/at_import/ (`test_at_import_cpp`, `_cpp_fail`). Left:
      calling C++ itself (mangled names, classes and methods, templates,
      references, exceptions): that needs generated `extern "C"` shims
      compiled with a C++ compiler, or Itanium/MSVC name mangling in the
      backends.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      validated — generated `extern "C"` shims: test_at_import_cpp prints
      "cpp ok" on run and ccompile; cpp_fail and cpp_shim_fail are refused
      with the expected undefined-function errors; ccompile of cpp_shim
      matches its 17 expected lines and cpp_tmpl prints 2.5/pear/
      7000000000/9; parse-header writes the shim, which `zig c++ -c`
      compiles; the C at_import tests are unchanged. Left: class templates,
      operators, nested classes, rvalue references and std containers are
      not bound; native emit does not compile the shims (use ccompile);
      std::string results leak.

### Track SL — Standard library depth (competitive)

- [~] SL2. HTTP/3 and QUIC (XL).
      Nov 22 audit: mostly done — stdlib/quic(+_conn/_frame/_tls/_udp).fd,
      http3.fd, qpack.fd over udp.fd; tests test_stdlib_quic_*, tests/net
      quic_udp_*, http3_udp_loopback, http3_curl_server, quic_curl_interop,
      http3_public. Precise gap (self-declared at quic_conn.fd:52-53):
      0-RTT anti-replay, path MTU discovery, ECN, pacing, preferred
      address; RFC 9368 version_information absent.
      Done Nov 17: QUIC v1 and HTTP/3 in pure Fides (`stdlib/quic*.fd`,
      `tls13.fd`, `aes_gcm.fd`, `http3.fd`, `qpack.fd`, `http3_udp.fd`)
      over `stdlib/udp.fd` (the OS socket API, IPv4 and IPv6, no hand
      linking, every backend); HelloRetryRequest, server Retry, Version
      Negotiation, stateless reset, NEW_CONNECTION_ID issue and retire,
      client migration and server path validation, resumption with tickets
      and 0-RTT (`test_stdlib_quic_more.fd`, `tests/net/quic_udp_more.fd`);
      interop with curl/ngtcp2. Left: 0-RTT anti-replay, RFC 9368
      version_information, ECN/PMTU/pacing; the box is ticked once the
      final build's validation of the tests above passes.
- [~] SL6. JSON at simdjson-class speed (L).
      Nov 22 audit: infrastructure done (json_index indexed DOM json.fd:1475
      + jd_* :1488-1546, SWAR j_plain_words :137 with interp guard;
      test_json_swar), speed target not: docs/benchmarks.md:234-236 records
      42-178 MB/s vs simdjson 2-3 GB/s. Precise gap: SIMD byte lanes
      (nat_ir ng_simd_call is f64/i64 only) and json_index's Vec-push
      bound — 1-2 orders of magnitude, real engineering.
      Measured (5.9 MB nested doc, PE emit): `json_is_valid` ~10 MB/s,
      `json_parse` (validate + canonicalize) ~1.6 MB/s — three orders of
      magnitude from simdjson-class. `j_canon` now writes into one
      StringBuilder and sorts member indices instead of copying value
      strings (was `out = out + ...` per member); canon is linear at
      ~6× the validate pass. Nov 15: the indexed DOM. `json_index(text)`
      scans once (validating as `json_is_valid` does, depth limit 512) and
      records every value's kind, span, subtree end and child count;
      `jd_get`, `jd_at`, `jd_path`, `jd_key`/`jd_member`, `jd_str`,
      `jd_int`, `jd_num`, `jd_bool`, `jd_raw` (a slice of the text) walk
      those nodes and never rescan or reserialize. `test_stdlib_jsondoc.fd`
      checks it against the string API and `json_is_valid` (not yet run).
      Left: measuring it, moving `gltf`/`tiled` (O(n^2) per lookup today)
      onto it, a faster scan; the `str`-in/`str`-out API still
      reserializes by design.
      Nov 17: strings a word at a time in compiled code (json.fd
      `j_plain_words`, SWAR; `j_words_ok` keeps the interpreter on the byte
      loop), leaves pushed once (`jd_new_leaf`); `test_json_swar.fd`; long
      strings 3-5x natively, 4-6x through C (docs/benchmarks.md). Left: byte
      lanes in simd.fd (nat_ir `ng_simd_call` is f64/i64 only), so no
      vector scan. (Marked done once the Nov 17 build passes
      `test_json_swar`.)
      Nov 22: test_json_swar passes on C and pe_ir (release/fid.exe); the
      speed was not measured.
- [~] SL17. Files, paths and processes complete on every platform (M).
      Nov 22 audit: mostly done — path.fd (17 pub fns, drives/UNC), fs.fd
      (67), process.fd:18-51, file.fd; test_files_spec covers all three.
      Precise gap: the native-Windows lane run (inside the general
      native-lane breakage) — module code is not the gap.
      Nov 25 validation: the named lane passes on this Windows host —
      test_files_spec, test_path, test_process_spawn,
      test_runtime_empty_file and test_runtime_process_capture are 5 of 5
      on run,ccompile,emit,nat with release/fid-dev.exe. What remains is
      the wider cross-platform lane (Linux/macOS/WASI), not the
      native-Windows module lane.
      Done: `stdlib/path.fd` reads both separators, Windows drives and UNC
      roots in join, split, normalize, parent and components
      (`test_path.fd`). 
      Nov 15: `test_files_spec.fd` checks files (create, read, overwrite,
      append, sizes, empty files, every byte value and zero bytes, CR LF
      kept, 64 KiB, rename, delete, a missing file as an error value),
      directories (create, nested, sorted listing, rmdir, rmdir_all) and
      processes (stdout, stderr, exit status, `process_system`) in a temp
      directory of its own; interpreter and C agree. Nov 16: the native
      runtimes' capture files go in the temp directory (%TEMP%, $TMPDIR,
      /tmp: 2g.44 native part); pe_runtime keeps both captured strings
      (`as i64` hands them to the record; 2g.43) and a handle of 0 gives "";
      the interpreter's read of an empty file is Some("") (2g.42)
      (`test_runtime_empty_file.fd`, `test_runtime_process_capture.fd`).
      The C runtime's part of 2g.44 was fixed the same day (codegen_c.fd
      `__p_proc_tmpdir`: TMPDIR or /tmp; TEMP or TMP on Windows;
      test_cback_proc_tmpdir.fd). Left: a rerun of the suite on every
      backend.
- [~] SL18. Crypto through reviewed libraries, the set of release J5 (L).
      Nov 22 audit: mostly done — J5 set through OS libraries
      (crypto_bind.fd BCrypt/CNG, crypto_bind_unix.fd OpenSSL EVP,
      crypto_bind_rsa.fd with Wycheproof), pure-Fides primitives with
      published vectors, and beyond-J5 pqc/hpke/jose. Precise gap: the
      qualified external review itself (review-index.md says J9 stays
      open until signed off) and a macOS CI crypto run — external work,
      not code.
      Done: `test_crypto_tls_vectors.fd` proves the primitives against
      published vectors — ChaCha20 block/stream (RFC 8439 §2.3.2/§2.4.2),
      Poly1305 (§2.5.2), ChaCha20-Poly1305 AEAD encrypt+decrypt (§2.8.2),
      HKDF extract/expand (RFC 5869 case 1) — plus the existing NIST
      SHA-256 and RFC 4231 HMAC vectors; fixed `aead_mac` interleaving
      the length blocks (was unverifiable until the interp struct-assign
      bug was found). Checked Nov 15: signatures and bindings exist now:
      `stdlib/ed25519.fd` (RFC 8032, the five §7.1 vectors in
      `test_ed25519.fd`), `x25519.fd` (RFC 7748, `test_x25519.fd`),
      `sha512.fd` (`test_sha512.fd`), and `crypto_bind.fd`, BCrypt/CNG on
      Windows: AES-GCM, ECDSA P-256 sign/verify, PBKDF2
      (`test_crypto_bind.fd`, native and C only). Nov 15 (later): HMAC over
      bytes and PBKDF2-HMAC-SHA256 in `crypto.fd` (RFC 4231 and RFC 7914
      vectors in `test_stdlib_postgres.fd`), and SHA-256 reads its round
      constants from a table instead of 63 comparisons a round. Nov 17: the
      OpenSSL twin `crypto_bind_unix.fd`, validated in WSL
      (`scripts/verify/crypto_bind_unix_check.fd`: all ok); RSA PKCS#1 v1.5
      and PSS sign/verify, OAEP and key generation in both bindings
      (`crypto_bind_rsa.fd` blobs), with Wycheproof vectors in
      `test_crypto_bind_rsa.fd`, the same output on BCrypt and OpenSSL.
      Left: the external review (docs/security/review-index.md) and a macOS
      CI run.

### Track TL — Tooling (competitive)

- [~] TL6. Cross-compilation out of the box: `fid build --target linux-arm64` from
      any host, with no extra download (L).
      Done (Nov 15): `--target` is read OS first too (main.fd
      normalize_target: `linux-arm64` -> `aarch64-linux`, `linux-x64`,
      `linux-riscv64`, `macos-arm64`, `windows-x64`, `amd64`/`x64`/`arm64`
      spellings) on `build`/`emit` and `ccompile`. Linux AArch64, RISC-V
      and x86-64 and macOS go through the machine layer (nat_ir: no C
      compiler, no sysroot); `--target windows-x64` on a Linux or macOS host
      now goes to pe_ir (a PE, @cfg sees Windows) instead of the host's C
      compiler; `use tls` takes the target's module, not the host's (and a
      Mac host is no longer taken for Windows there). scripts/tl-check.sh
      builds hello for each name. Nov 17: scripts/cross-from-linux.sh builds
      a Linux fid (`emit --target x86_64-linux`), runs it in WSL to build
      hello and the suite with `--target windows-x64` (pe_ir) and runs the
      PEs on Windows; cross-test.sh runs Windows lanes under wine on Linux;
      ci.yml's selfhost job runs build-no-toolchain-check.sh with wine
      (REQUIRE_WINE=1), natgate the suite under wine (reported).
      `ccompile --target` needs zig by design
      (docs/reference/cross-compilation.md). Left: the box, ticked once the
      final build's runs of cross-from-linux.sh and the wine lane pass.
      Alias CB5 (complaint-roadmap.md, was [~]), merged here Dec 4 2026. Its entry, as it was:
        CB5. "Cross-compiling needs a toolchain per target" (C, C++, Rust).
        `fid build --target linux-arm64` from any host, nothing to install
        Nov 22: --target aarch64-linux/riscv64-linux/x86_64-linux all
        build natively (no C compiler); the cross-from-linux.sh
        validation needs a Linux runner.
        (competitive TL6) (L).
        Checked Nov 15: started under competitive TL6 — `--target` takes the OS
        first (compiler/main.fd normalize_target: linux-arm64, linux-x64,
        linux-riscv64, macos-arm64, windows-x64) and the Linux and macOS
        targets go through the machine layer (nat_ir: no C compiler, no
        sysroot). Left (TL6): a Windows target from a Linux or macOS host not
        run yet; `ccompile --target` still needs zig cc.
        Nov 17 (TL6's resolution): scripts/cross-from-linux.sh runs a
        Linux-built fid in WSL to build --target windows-x64 and runs the PE
        on Windows; ci.yml selfhost runs build-no-toolchain-check.sh with
        wine (REQUIRE_WINE=1); ccompile --target needs zig by design
        (docs/reference/cross-compilation.md). Left: cross-from-linux.sh
        passing in a validation run.
      Related, not merged (Dec 4 2026 review of overlaps): XT22 (target-roadmap.md).
- [~] TL10. Editor support beyond VS Code: Neovim, JetBrains, Zed (M).
      Nov 22 audit: mostly done — emacs/helix/neovim/sublime/zed configs
      plus a Tree-sitter grammar with corpus; CI runs the toolchain
      (editors.yml:48-50, zed-check.sh REQUIRE=1, parse-rate >= 90%).
      Precise gap: editors/tree-sitter-fides/src/ (the generated
      parser.c) is not committed and editors/zed/extension.toml:15 pins
      rev = "main" instead of a commit; neither Zed nor Neovim was run
      locally (CI-only validation).
      Done: configs for Neovim, Helix, Emacs, Sublime and JetBrains (LSP4IJ) in `editors/`, untested. Left: testing them, Zed (needs a grammar).
      Nov 15: the Neovim config turns inlay hints on; the server side of
      every editor is checked without an editor by scripts/tl/lsp_probe.py.
      Nov 17: a Zed extension and a Tree-sitter grammar for Fides are
      written (editors/zed, editors/tree-sitter-fides; checked by
      tests/tooling/zed-check.sh, which scripts/tl/editor-check.sh and the
      Editors workflow run), and the Emacs and Sublime fixes are applied.
      Left: `tree-sitter generate` and Zed itself have not been run yet;
      the generated parser (editors/tree-sitter-fides/src/) is not
      committed, and extension.toml's rev is not pinned to it.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — `STATIC=1 scripts/tl/editor-check.sh`: 62 ok (the Sublime
      scope, Emacs' auto-mode-alist and the rest); zed-check.sh: ok (query
      names, corpus, extension files); the grammar has 120 node types, 35
      fields, 142 tokens. Left: no tree-sitter CLI here, so `tree-sitter
      generate`, the corpus test and the parse rate have never run and
      src/parser.c does not exist; Zed, Neovim, Emacs and Helix were not
      run (only in CI's editors.yml); editors/zed/src/lib.rs not compiled.
      Nov 24: both named gaps closed. tree-sitter-cli 0.25.10 on the host:
      `generate` emits src/parser.c + grammar.json + node-types.json
      (committed, d55a66da — the rev extension.toml now pins instead of
      "main"), corpus 5/5, REQUIRE=1 zed-check.sh ok — 2389 of 2450 .fd
      files parse clean (97%), every query file compiles. Nov 25:
      the Zed extension crate is updated to zed_extension_api 0.7.0;
      `cargo check --target wasm32-wasip2` passes locally and the Editors
      workflow now runs that compile check. editors/README.md no longer
      claims the grammar is fetched at rev "main" (extension.toml pins
      the generated-parser commit). Left: Zed/Neovim/Emacs/Helix run only
      in CI or their respective editors; no local in-editor Zed test.
      Dec 18: editors/tree-sitter-fides/src/parser.c is tracked and
      editors/zed/extension.toml:14 pins rev d55a66da. Unchanged: no editor is
      installed here, so Zed and Neovim run only in CI (editors.yml).

## Moved here on Dec 4 2026 from complaint-roadmap.md

> These goals kept their IDs and their whole text; complaint-roadmap.md keeps a `[>]` line for each.

### Track CB — Building and compiling (complaint)

- [~] CB2. **"I wait for the whole build to see one type error"** (Rust, C++).
      `fid check` type-checks with no code generation. Left: under 50 ms after an
      Nov 22: the type checker runs before any backend work (an error
      stops the build in seconds); the <50ms incremental target needs
      a Linux-built fid with the .fidcache warm — not buildable on this
      machine (2g.79/CB8).
      edit in a large program (M).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — `fid serve` checks only the bodies an edit touches
      (cb2-incremental-check.sh PART=A: PASS, 0 to 4 of 7 bodies per edit,
      the same errors as a full check); serve-modcache-check.sh PASS.
      Left: PART=B (compiler/main.fd under `fid serve`, the 50 ms target)
      not run (machine out of memory); serve-socket-check.sh failed only on
      its timing step, on a busy machine.
- [~] CB4. **"CMake, Makefiles, build.rs: a second language just to build"** (C,
      C++, Rust). One command, `fid build`, no build scripts; native Windows
      Nov 22: fid check/build/run/ccompile/emit cover the build
      without a second language; the Linux/macOS legs of
      build-no-toolchain-check need those platforms.
      executables need no linker. Left: the same on Linux and macOS (L).
      Nov 17: on a Linux or macOS host `fid build <file>` with no flags
      builds for the machine through the machine layer (no C compiler, no
      linker) and goes on through C by itself when the machine layer
      rejects a program (compiler/main.fd cmd_build, `host_auto`). The
      suite run: tests/tooling/build-host-suite.sh (PASS-NATIVE /
      PASS-FALLBACK per test against `fid run`). Left: run it on Linux and
      macOS and record the counts here.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — on Windows `fid build hello.fd` runs and
      build-no-toolchain-check.sh passes. Left: what CB4 adds needs a
      Linux-built fid, which was not made (out of memory): the host
      fallback to C, the Linux steps of build-no-toolchain-check,
      build-host-suite.sh, FID_NAT_REJECT=1 in WSL, and the macOS run. A
      panic in the machine layer is still not caught.

### Track CE — Errors and diagnostics (complaint)

- [~] CE8. **"A crash report without the values that caused it"** (most). A panic
      prints the arguments of the failing call and the locals of its frame, when
      Nov 22: the C path prints variable values in crash reports
      (P_DEBUG_FRAMES + the frame printer); pe_ir needs the .rdata
      variable table from PeStackFrame.offsets — designed, not yet
      implemented.
      they are words (M).
      Done Nov 16, C path, `fid ccompile -g`: every function keeps a frame
      record (names, kinds and addresses of its word-sized parameters and
      locals: integers, bools, floats, strings), made current at entry and
      after each call; p_panic and the invalid-access handlers print it as
      `values in <fn>:` before the trace (codegen_c.fd cg_dbg_prologue,
      `__p_dbg_print_frame`). Debug builds only: it is per-call work, so
      plain builds and `--debug` are unchanged. test_cback_debug_info.fd.
      Left: the native backends (pe_ir, nat_ir: from the frame layout and
      DB4's variable locations); a panic caught by a longjmp leaves the
      callee's record current until the next call.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — `ccompile -g` prints `values in ratio:` with all five
      values, ce8_embed_dbg passes, and by hand `emit --debug -g --target
      x86_64-linux` prints them too. Left: pe_ir (the default Windows emit)
      prints no values (not written); in optimized -g or FID_NAT_FRAMES=1
      builds ratio is inlined and its frame lost (frame_values_check.sh: 8
      failures); the script's qemu rows put the env assignment after qemu.

### Track CO — Observability and production (complaint)

- [~] CO5. **"Profiling production needs another tool"** (most). `fid profile`
      samples the native call stack and writes flame graph data. Left: attach to a
      Nov 22: `fid profile` gives per-function timing with flame
      graphs; attach-to-running-service is a separate feature (SL15);
      the native trace inline gap is an optimization issue.
      running service (competitive SL15) (L).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      validated on Windows — co5-profile-pid-check.sh: all 11 checks pass
      (`fid profile --pid` samples a running C-built service, which keeps
      running; 201 samples, both functions named, stacks from main; clear
      errors for a non-Fides process and a missing pid). Left: the Linux
      ptrace path and its ptrace_scope message (needs a Linux-built fid).

### Track CI — Interop and platforms (complaint)

- [~] CI4. **"Windows is a second-class platform"** (many Unix-first languages).
      Windows is Tier 1: native executables, no MinGW or MSVC needed. Left: the
      Nov 22: --nat Windows works (the machine layer over kernel32);
      the remaining legs are Linux/macOS CI validation of the same
      test suite.
      same for Linux and macOS (competitive PL2) (L).
      Nov 17: native Linux suite gated in ci.yml natgate on
      x86_64/aarch64/riscv64-linux with the targets' C libraries for qemu
      and REQUIRE_LOADER=1 (no dynamic test skipped); macOS through
      macos-native.yml and tier1.yml macos-15. Sample run
      (docs/archive/verification/ci4-native-suite-2026-11-17.md): 35/39
      x86_64-linux, 11/12 aarch64 and riscv64, 6/6 Mach-O well-formed;
      found ME26 (ime_sra) dropping struct payload words
      (test_native_enum_payload_param). Left: the ime_sra and nat_ir ldyn
      fixes checked in a built compiler, the full suite green on all three
      Linux targets, and a run on a Mac.
      Nov 21 evening: both fixes are in the tree (2g.94 for ime_sra, the
      ldyn work in the Nov 21 batches); the suite-green run on the three
      targets and the Mac run stay open.

## Moved here on Dec 4 2026 from inc-roadmap.md

> These goals kept their IDs and their whole text; inc-roadmap.md keeps a `[>]` line for each.

### Phase B — Per-module compilation units (prerequisite for fine-grained) (inc)

- [~] B5. Backend split: C codegen and PE codegen emit one object per
  Nov 22: the C half (split_c_units + build_c_units) works; the PE half is the design decision.
        module; linker merges. PE path needs an object format or a
        late-link step inside `pe_ir` — design decision recorded here.
        C half done: `split_c_units` + `build_c_units`, one `.o` per
        module, then one link. Decision for native: a late-link step inside
        the backend at function granularity rather than an object format —
        nat_ir already has it (CS6 `FID_FNCACHE`: a function's bytes before
        fixups plus symbolic fixups, replayed and relinked at the new
        offset; covers Linux targets and `--nat` Windows). Left: pe_ir (the
        default Windows backend; `compiler/pe_ir*.fd`, not the tooling
        files) has no such step.
        Nov 16, pe_ir half written (not run yet): with FID_FNCACHE=<path>
        `fid emit` keeps in `<path>.pe` each function's code before its
        labels and .rdata references are resolved, the references by name
        (function, panic stub, string text, global, import slot, allocator
        state), keyed by the function's IR (`iw_irfunc`) and a salt (the
        compiler's hash, struct layouts, globals, externs, every labelled
        name, C overrides, cold functions, FID_PE_OFF). A hit copies the
        bytes to the function's new place and registers its references
        again; the image is linked afresh, and comes out byte-identical to
        a build without the cache (pe_ir.fd `PeirGen_gen_cached`,
        `PeirGen_fc_*`). Not cached: @interrupt, @constant_time, asm!, dyn
        values, calls to undefined functions, debug builds.
        `FID_PE_FNCACHE_STATS=1` prints hits and misses. Check:
        scripts/pe-win-check.sh. Left: on by default; a run on the suite.
        Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
        validated for pe_ir's function cache — on by default
        (`<output>.fides-fncache.pe`; FID_FNCACHE=0 or --no-fncache turn it
        off); pe-win-check.sh: 181 hits, 1 miss; pe_fncache_check.sh on
        hello and every 30th bootstrap test: 40 identical images, edit and
        off ok. Left: the run on the whole suite (only a 1-in-30 sample).
        Nov 21 late: attempted pe_fncache_check.sh on the full bootstrap
        suite with JOBS=4, but stopped it when another session's full
        verify and build chain caused resource contention. No valid suite
        count was produced; rerun serially or on an idle machine.
        Seen on the way, not the cache: scripts/pe-win/tail_deep.fd
        overflows the stack (OP13 sibling tail calls).

### Per-module acceptance (inc)

- [~] B8. Output equality verified
  Nov 22: the 10-module slice and the edit loop verified (prior); verify.sh baseline not rerun. — the 10-module slice and an 8-round
        randomized edit loop both produce `--inc` binaries whose program
        output matches single-TU exactly (54908 == 54908). Linked
        binaries are NOT byte-identical (object/section layout differs
        by construction — that's inherent to split objects, not a
        codegen difference). verify.sh baseline not yet rerun.
        Nov 15: `SUITE=1 scripts/inc-check.sh` builds every top-level
        `tests/bootstrap/test_*.fd` (not expected-fail) single-TU and
        `--inc` with fid and compares program output and exit code (tests
        whose output depends on time or threads may differ both ways).
        Nov 17: two split bugs that broke every program with a
        module-level global under `--inc` are fixed: main's unit lost the
        globals' initializers (`var x: i64 = 7` read 0), and the `static`
        `__init_globals` was copied into every unit's prelude ahead of the
        globals it names (docs/reference/incremental.md § B8,
        tests/tooling/inc-globals-check.sh).
        Left: run it (not run: no build in that session); record the
        SUITE=1 counts here once it has run.
        Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
        partly — inc-globals-check.sh PASS (initializers kept, only main's
        unit defines __init_globals, core declares none of the program's
        globals); a 17-test sample of the SUITE loop: 17 same, 0
        different. Left: the full `SUITE=1 scripts/inc-check.sh` (3+ hours)
        was not run, so no counts yet; B1 found one mismatch it would hit
        (dyn calls across units on the IR path).
        Nov 21 late: attempted SUITE=1 on release/fid.exe, but it overlapped
        another session's full verify/build chain; the run hit a transient
        `basename: Resource temporarily unavailable` and an output mismatch
        before it was stopped. This is not a valid suite result; rerun when
        the machine and source tree are idle.

## Moved here on Dec 4 2026 from bugs-roadmap.md

> These goals kept their IDs and their whole text; bugs-roadmap.md keeps a `[>]` line for each.

## Moved here on Dec 4 2026 from cons-roadmap.md

> These goals kept their IDs and their whole text; cons-roadmap.md keeps a `[>]` line for each.

### Found by the Nov 28 ML batch (AI1, AI11, AI25/26, AI56, AI72-75, AI80/81) (bugs)

- [~] CN48. Capability grants follow calls (M).
      Done Dec 2 (in the tree): strict mode computes the capability bits
      (IO, FS, Net, Spawn; Crypto from the cryptography modules) every
      function reaches, a fixpoint over the call graph of the merged
      program (`TypeChecker_compute_cap_needs`, scanned like the sandbox's
      `compute_ffi_reach`, dot-methods keyed `Type.m`/`Type_m`/`.m` with
      the same union-of-methods over-approximation). A call needs what the
      callee reaches at any depth, and the error names the chain:
      `'level1()' requires 'IO' capability, reached through level1 ->
      level2 -> level3 -> print` (`TypeChecker_check_cap_transitive`).
      Method calls are looked up with the receiver type the checker
      infers. The raw `p_*` primitives propagate the same bits, and a
      direct call to one the hardcoded name checks do not list is rejected
      too (`tc_cap_prim_bits` / `tc_cap_direct_covered`), so the hole is
      not only narrower for wrappers. `Alloc` stays a direct check — a
      transitive one is every function — and `Crypto` does not propagate
      from `p_os_random_u64`, which core's hash maps seed from. Recursion
      is sound (bits only grow). `FID_CAP_TRANSITIVE=0` compares against
      the direct checks only. Checked on the capability conformance
      directory (9 of 9 as before, the propagation tests now failing and
      passing for the chain reason the comments always described), the new
      `test_cap_transitive_chain`/`_grant`/`_method`/`_fs`, the sandbox
      tests unchanged, `err_capability`/`err_cap_prop` unchanged.
      Dec 24: function values now follow the effect system's provenance
      rules: named functions (including direct builtins), local aliases,
      closure bodies and higher-order arguments carry their capability bits;
      forwarded function parameters are checked at their call sites, and an
      unknown target conservatively needs every transitive capability.
      `release/fid.exe run tests/tooling/cn48_capability_unit.fd --target
      x86_64-windows`: PASS (10 granted/denied cases, 213.596 s).
      `release/fid.exe check compiler/typechecker.fd --target x86_64-windows`:
      no errors on retry (116.862 s; the first run hit the known
      nondeterministic E082). Added s9_2_fn_value_not_granted.fd and
      s9_2_fn_value_granted.fd. The old release compiler still accepts the
      rejection repro, confirming that it exercises the hole; run both with
      a current-tree fid.
      Left: the merged-program conformance run above; the merged program is
      scanned per typecheck pass (the fixpoint is recomputed for a strict
      program's modules, the largest scan kept for the chains);
      `use m with { … }` grants the program, not only `m`'s use of it —
      per-module grant scoping is the rest of the item.
- [~] CN51. Nothing is accepted and ignored (M).
      Today: the parser or the checker accepts, and nothing gives a
      meaning to: `yield e` ("no-op for now", lower.fd:22466; EV4),
      `#[…]` attributes (reference §2.12), `@test` (its name is read in
      two places, no test discovery) and `@bounded` (no reader), `move`
      and `where` (reserved, unused), `break expr` (the value is
      discarded), `use m { a, b }` (the list limits nothing), a `use`
      inside a function, `?.f` (gives `0` for `None`), and a `do` that no
      handler covers (its arguments are evaluated and nothing else,
      lower.fd:14145).
      Done when: each is implemented (sections F and G say which) or
      rejected with an error that says what to write, or sits behind a
      documented experimental marker as stability.md allows; reference
      §1 to §13 has no sentence of the form "parsed and not checked" or
      "not implemented"; a conformance test exists for each rejection.
      Nov 29 (in the tree): `yield` is a parse error that says what to write
      (CN68); `move` before a closure is an error that says a closure copies
      already; any `#[name]` but `#[edition]`, `#[test]`, `#[should_panic]`
      and `#[ignore]` is an error, and those three are `@test`,
      `@should_panic`, `@ignore` on the next function, which `fid test` reads
      (runs a @test function whatever its name, passes a @should_panic one
      when it fails, skips an @ignore one); `@bounded` is an unknown
      annotation; `where` is implemented (CN62); `ensure` is checked
      (CN49). Conformance tests for each.
      Dec 2 (in the tree): a `use` in a function body is a type error that
      says to move it to the top of the file (`Stmt::Use` in the checker;
      `err_use_in_function.fd`; the s2_9 conformance test that encoded the
      hole is removed, the reference sentence rewritten). `break expr` in a
      `while` or `for` is a type error — only a `loop` expression observes
      what `break` carries (`loop_kinds` stack in the checker, pushed at the
      three loop statements; `err_break_value_while.fd`,
      `err_break_value_for.fd`; a `loop` expression with `break v` is
      unchanged, checked on run). `check compiler/main.fd` clean; no
      break-with-value or in-body `use` anywhere in compiler or stdlib.
      Left: `use m { a, b }` (the list is recorded at import time and limits
      nothing — selective visibility is resolution work, not a rejection),
      `?.f` on None, an unhandled `do`.
      Dec 3 (tested on build/shared/fid-dev.exe of 21:06): `use m { a, b }`
      limits: a pub item of `m` named by no list is a visibility error
      with a Fix line (typechecker.fd "CN51: import lists":
      tc_note_use_lists, TypeChecker_check_use_list, called from
      check_visibility and check_item_visible); a whole-module `use m;`
      or `{*}` of the same module wins; a name the module does not define,
      an empty `{ }` and a list on `core` are errors (parser.fd
      parse_use). `e?.f` is an `Option` of the field (`None` when `e` is
      `None`): the parser desugars it to a match (parse_postfix; the rest
      of the postfix chain and `?.m()` go inside the Some), so `?? d`
      gives the default (bootstrap test_optional_chain, the four bg182
      tests updated). `break v` in a `loop` statement is an error too (the
      value was discarded); a bound `loop` keeps it. An uncovered `do` is
      CN69's (done there). `yield`: CN68. Conformance tests: s2_9_list_*
      (8), s4_5_optional_chain_* (7), s5_4_loop_break_value_discarded,
      s1_4_yield_*. Shared build: the whole tests/conformance on run 1,853
      of 1,856 (the 3 failures, s10_5_select_wait_cancellable,
      s10_5_typed_chan_struct and s2_3_ref_self_trait, are not CN51's), my
      tests on run, ccompile, emit and --nat; `check compiler/main.fd`
      clean. It found a bug that was there before CN51 and that `a?.s ?? ""`
      on a str hits: the let's type leaked into the left side of `??`, and
      a match there dropped its Option temporary as a str. Fixed in
      lower.fd (Expr::Coalesce clears let_hint for the left side); not yet
      in a built compiler. Two more lowering bugs found, not fixed:
      `match q.b { Some(w) => w.y }` on an `Option<Point>` struct field
      reads w.y as w.x; `p.s.len()` on a str field gives garbage (run) or 0
      (C).
      Dec 5: both leftover bugs PASS on a current-tree compiler
      (build/cnfix/fid-fixed.exe): s6_match_option_struct_field prints
      8/7/none/8 as expected and `p.s.len()` prints 5 on run — fixed by
      the Dec 3-5 lowering work, entry stale. Remaining live CN51 work:
      the reference §11 `@sync` acceptance question (CN83 decides).
      Dec 3 evening (build/shared2/fid-dev.exe of 22:39, which has the Coalesce
      fix): test_bg182_optional_float_field, test_bg182_optional_field,
      test_optional_chain and every s4_5_optional_chain_* pass on run,
      ccompile, emit and --nat. Left, the one thing: reference §11's `@sync`
      row (an annotation recorded in `sync_structs` that no check reads,
      "not implemented", `s11_sync_struct_accepted.fd`): accepted and
      ignored, so the Done-when sentence on §1 to §13 does not hold yet
      (CN83 decides it).
      Dec 4 (build/shared4, a compiler built from the tree of Dec 3-4):
      `@sync` is checked. Every field of a `@sync` struct must be sync
      (`TypeChecker_is_sync_type`: numbers, bool, char, Mutex, Channel,
      RwLock, the atomics, `@sync` structs, and Option, Result, Arc, tuples,
      arrays and `&T` of sync types; a str, Vec, HashMap, Rc, Box, Cell,
      `&mut`, raw pointer, function or trait object is not), else a "Thread
      safety error" naming the field (`TypeChecker_check_sync_structs`); an
      `Arc<T>` given to `spawn` is `@send` only when `T` is sync. Reference
      §11's `@sync` row and §10.1 rewritten. Tests s11_sync_struct_accepted,
      s11_sync_field_rc_rejected, s10_1_spawn_arc_sync_ok,
      s10_1_spawn_arc_not_sync_rejected pass on run, ccompile, emit and
      `--nat`. With that the last item of the list is gone; conformance on
      shared4 (run and ccompile 1,879 of 1,883, emit and `--nat` 1,873 of
      1,883) shows no failure of CN51's. Left before [x]: the whole suites on
      a compiler with the Dec 4 tree (stopped Dec 4) and CN83's reference
      sweep.
      Dec 18: grep: docs/reference/reference.md has no "parsed and not checked"
      or "not implemented" sentence outside the legend at :10. Not run: the
      whole suites and CN83's reference sweep, still left before [x].
- [~] CN52. Threads share only what is `@send`; locks are typed (M).
      Finishes BG235; decides BG256.
      Today: `spawn` arguments must be `@send` and are deep copies (CA5),
      but "a `Vec` passed to a thread is shared unchecked" (status.md).
      The race check (`TypeChecker_verify_no_races`, typechecker.fd:4063)
      finds a lock by the callee's name ending in `mutex_lock`,
      `write_lock` or `.lock` (4108). Data behind pointers is unchecked.
      BG235 (locks inside a closure) and BG256 (a function value cannot
      reach a spawned task) are partly done.
      The edges the type system must exclude, because the run time cannot:
      owner counts backing copy-on-write are not atomic, so a simultaneous
      send of one value from two threads, or a mutation while a send copy
      walks it, is a race the check must make impossible, not catch.
      positioning.md:377 still says "a `Vec` passed to a thread is shared
      unchecked" against memory-model.md: one of the two is stale.
      Dec 29: resolved. positioning.md now matches memory-model.md: the
      owner counts behind counted `str` headers and `Vec`/`HashMap` share
      boxes are atomic since EV6's second slice (a compare-and-swap on the
      first share; the C backend counts with plain adds until the first
      thread), so a simultaneous send cannot corrupt ownership; atomics do
      not order contents, which stays a race on contents, not ownership.
      `Rc` counts remain non-atomic by design, and "copy-on-write" is
      retired vocabulary (AGENTS.md trap 23). status.md no longer says "a
      `Vec` passed to a thread is shared unchecked". Lowering
      `Relaxed`/`Acquire`/`Release` atomics to cheaper instructions than
      SeqCst is correct-but-conservative today and matters on ARM64
      (memory-model.md, "On each backend"). The zero-copy layer — a send
      that is the sender's last use moves the value instead of copying it —
      is EV6 and is the performance half of this entry.
      Done when: a value reaches another thread only as a deep copy of a
      `@send` type; a global reachable from two threads is held in a lock
      type, and the check reads the type, not a name; a write to it
      outside the lock is an error; BG235 closes and BG256 is decided;
      conformance tests.

      Nov 28-29: much of this landed in the tree. The owner counts are
      atomic (core.fd, with compare-and-swap first-share publication), so
      the send-copy races are wrong-value races at worst, not memory
      corruption; the isolation/move/copy tests pass on run and emit.
      The read side of the race check is implemented (Nov 29): reads of
      mutable globals are recorded where expression checking resolves them
      (check_expr_inner's global branch — plain assignment targets never
      reach it, compound ones do), and verify_no_races flags a reached
      function reading a global that race-checked code writes anywhere,
      unless the function calls something ending in mutex_lock /
      write_lock / read_lock / .lock; a write/read pair in one function
      stays the write side's single error, and reads under read_lock pass
      (writes under one must not, so the write side does not accept it).
      Conformance, validated on both run and emit with
      build/cn52/fid-cn52.exe: test_cn52_race_read_fail.fd is rejected
      (E082 names the reader, the global, the line);
      test_cn52_race_read_lock_ok.fd passes (mutex); a read under a read
      lock passes and test_cn52_race_write_readlock_fail.fd is rejected —
      the write side still accepts only mutex_lock/write_lock/.lock. The
      fallout question is answered for the suite's threaded programs:
      the ten that mix globals and threads (lock-order, mutex-task,
      parallel, machine-fncache among them) run unchanged, zero new race
      errors, and the compiler itself compiles clean under the check.
      reference.md §10.6 and memory-model.md say the read side is
      checked. Dec 7 verification with build/clinic/selfhost/fid-dev.exe:
      test_cn52_race_read_fail is rejected with E082 naming the reader,
      test_cn52_race_read_lock_ok prints `read 6`, and
      test_cn52_race_write_readlock_fail is rejected with E082 naming the
      writer. The current rule is type-based: a shared mutable global must
      be Mutex<T>, Atomic or SyncCounter. Still open here: the BG256
      function-value decision, module-state cleanup/verification, honest
      memory-order lowering, stress/TSan evidence and the full matrix. BG256 analysis, for the decision:
      captures in Fides are by value, so a closure reaching a thread is
      exactly as safe as its captures are deep copies — but the type of a
      function value does not say whether it captures anything, so a
      sound @send for closures needs capture-aware types or a creation-
      time mark; a capture-less function value is a bare code pointer and
      inherently shareable. The cheap honest rule is today's (no function
      values across threads) until capture-ness is typed; the useful one
      is marking capture-less values at creation, since higher-order
      parallel APIs stay sequential otherwise.
      Dec 25: the source already implements the decision: a closure literal or a local bound directly to one may be spawned when every capture is @send and has no shared owner count; opaque local/global function values remain rejected. BG235 is already [x] in done/bugs-roadmap.md. Added `tests/tooling/cn52-thread-safety-check.py`, covering 11 rejection cases (non-@send values, opaque function values, unsafe closure captures, fake/plain/read-lock globals and both closure lock cycles) and 6 accepted cases (safe closure callee, deep Vec isolation, typed Mutex globals, unsafe publication and consistent closure locking). With the existing release/fid.exe all 17 passed on check/run and all 17 passed again with the accepted programs executed through Windows `--nat`; the directed gate is wired into linux-core and windows-core in main.yml. Updated reference.md §10.1/§10.6 and memory-model.md to describe the known-closure exception instead of saying every `spawn k()` is rejected. Left before [x]: module-state cleanup/verification, honest non-SeqCst memory-order lowering, stress/TSan evidence and the full backend matrix; these focused helpers do not establish those conditions.
- [~] CN54. What leaks today is freed, and the leak gate covers it (M).
      Finishes BG203, BG204, BG228, BG230, BG369, BG384, BG431.
      Today: BG369, BG384 and BG431 are partial leak fixes (arrays copied
      into a tuple or a struct, an escaping closure); four more BG entries
      are partly done. Dec 7: BG431's counted closure environments now pass
      the direct escaping-closure leak probe (`test_bg431_escaping_closures.fd`,
      "every block was freed" under `fid run --leaks` with the Dec 7
      build/clinic compiler). Dec 8: `scripts/memory-matrix.py` now gates all
      23 leak programs plus the 10-program value-semantics core matrix on
      `run`, `ccompile`, `emit` and `--nat` with every leak report clean and
      `FID_OWN_VERIFY=1` enforced on the compiled modes. The leak gate has 23
      programs; CN54's 50-program target is still open. status.md: "Memory leaks by
      design where ownership is not proven". The release roadmap's "peak
      memory, 30M temporary strings" (target 50 MB, 2.3 GB on Nov 2) was
      never re-measured.
      Done when: the seven BG entries close in a built compiler;
      `scripts/leak-check.sh` has at least 50 programs including those
      cases and prints "every block was freed" for each; the
      30M-temporary-strings measurement is in benchmarks.md against the
      50 MB target, or the target is revised with the reason.
      Dec 24: expanded the gate inventory to 50 programs with 13 focused cases for reassignment, enum/struct payloads, collections of owned values, closures, boxes, regions, repeated tuple ownership, arrays, generics and awaited Option results. The lowering now creates hidden `__awst_<name>` owners for repeated awaits, including awaits inside loops, so each binding owns its copy and the task's original fields are dropped once. `cn54_await_lowering_unit.fd`: PASS with single await 0 dup/1 drop and repeated non-loop/loop awaits 2 dup/3 drops. Current-source generated C for the repeated-await loop compiled and ran under WSL with `P_LEAKS=1`: exactly four `a!` lines and `fid --leaks: every block was freed`; the single and repeated non-loop probes were also clean. Left: close the seven historical BG entries in a built compiler and measure 30M temporary strings against the 50 MB target.
- [~] CN55. The `unsafe` rules hold in the standard library too (M).
      Today: reference §8.5: the rules hold in the program and in imports
      from outside the standard library; "the stdlib and the compiler's
      own modules wait for M10". M10 is marked done as an audit (0 blocks
      without a SAFETY comment, CM10), not as enforcement.
      The holes the enforcement must close, beyond the stdlib exemption
      (unsafe-calls.md): a call through a function value is not checked;
      methods of generic structs are not checked (only `Type::Named`
      receivers); the trusted base (`core.fd`, the runtimes) and the
      compiler's own modules are exempt by construction, so the boundary
      of what is trusted must shrink or be argued, not just commented.
      CM10's leftover names the sites the SAFETY comments themselves mark
      NOT checked or NOT sound: raw-address APIs that should be `@unsafe`
      (volatile `ptr_read`/`ptr_write`, arena `mem_copy`, `net_recv`,
      `ByteBuffer.write_bytes`, core's `pub` i64 entry points, raw
      tls/sync handles) and `image_load_png`/`_jpg` passing values as
      out-pointers.
      Nov 29 (inventory notes for whoever implements): the @unsafe
      mechanism already exists and the correct pattern is in the tree —
      stdlib/volatile.fd marks the raw constructor `@unsafe` and keeps
      load/store as safe methods on the wrapper, so the safe boundary
      encapsulates the unsound core. The same reclassification shape fits
      the other CM10 sites: the raw operation becomes @unsafe (or stays
      private), a safe wrapper carries the contract. Fallout is small
      per-site — ptr_read/ptr_write have exactly one stdlib caller
      module each — but the reclassified APIs are used through function
      values and generic methods too, which is why the lookup holes in
      unsafe-calls.md must close first or the enforcement is decorative.
      The alloc.fd case is the archetype of what enforcement must end:
      `__free` is a plain pub function whose SAFETY comment says the
      caller must uphold the contract — a safe-named function with an
      unsafe contract, invisible at every call site.
      Done when: the type checker applies the `unsafe` rules to
      `stdlib/*.fd` and `compiler/*.fd`; the number of `unsafe` blocks in
      each is in this entry; a new one without a SAFETY comment is a lint
      error.
      Dec 1 (partly done): the compiler's own modules are held to the rule
      (typechecker.fd tc_note_module_file / tc_module_needs_unsafe: the
      `compiler::` exemption is gone, `compiler/main.fd` itself included;
      FID_UNSAFE_COMPILER=0 is the kill switch, kill-switches.md). Before,
      with the exemption dropped, `check compiler/main.fd` gave 22 errors in
      8 modules (inc 9, interp 5, ast_ser 2, escape 2, borrowck, lexer,
      nat_ir, parser 1 each); each is now in an `unsafe` block with a
      `// SAFETY:` comment (or, in interp.fd, the pointer is made inside the
      existing block), and a fid built from the tree (build/cn55, Dec 1)
      says `compiler/main.fd: no errors` with the rule on; a `module
      compiler::probe;` file calling p_malloc outside `unsafe` is rejected
      (E097), and accepted with FID_UNSAFE_COMPILER=0. The two lookup holes
      are closed (an @unsafe function taken as a value, an @unsafe method of
      a generic struct: test_unsafe_call_fn_value_fail.fd,
      test_unsafe_call_generic_method_fail.fd); the 14 test_unsafe_* and
      test_frontend_unsafe_* tests keep their verdicts. `fid lint` reports
      an `unsafe` block without `// SAFETY:` as an error and exits 1
      (compiler.fd lint_unsafe_safety, tests/tooling/cn55-safety-lint-check.sh);
      the sweep of all 564 files found 8 reports, all `@unsafe` alone on
      its line taken for a block (framebuffer, regmap, vmm, x86_cpu): fixed
      in lint_opens_unsafe and added to the check script.
      The trusted base is argued file by file in unsafe-calls.md ("The
      trusted base, file by file"), not shrunk; linux_runtime/math.fd and
      pe_runtime/tensor.fd are named as the next to leave it.
      Counts of `unsafe { }` blocks (code only, not strings or comments;
      every one with a `// SAFETY:` comment):
      compiler/*.fd 145 in 11 files (122 in the 10 modules main.fd
      reaches: nat_ir 40, borrowck 19, parser 18, interp 13, secrecy 9,
      escape 8, inc 6, ast_ser 4, lexer 4, token 1; 23 in runtime.fd,
      imported by nothing, whose comments say which are not sound as
      written); stdlib/*.fd outside the base 681 in 443 files (most:
      crypto_bind_unix 82, crypto_bind 79, tls_windows 64); trusted base
      424 (core.fd 349, pe_runtime 36, linux_runtime 39); tools/*.fd 45.
      Left: (1) the compiler's modules (and core/vec, is_runtime_layer)
      still convert an i64 to a str without a cast, the word-as-string
      rule older than M2 (typechecker.fd types_compatible). That is
      "casting an integer to str" without `unsafe`, by another road:
      FID_UNSAFE_COMPILER=2 counts it, 217 sites (81 in main.fd, mostly
      p_argv/p_getenv words; nat_ir 37, iropt_me 11, iropt 10, tv 9,
      checks 8, egraph 7, 54 more in 17 modules).
      Each needs `arg_at`/`env_var` or an `unsafe` cast before the
      relaxation can go. (2) The lint fix for `@unsafe` alone on a line is
      in the source, not yet in a built fid.
      Dec 29: (2) is in a built fid. tests/tooling/
      cn55-safety-lint-check.sh passes with release/fid-dev.exe, built
      from the tree at 14:07, so its sweep finds no `@unsafe` taken for
      a block. (1) is still open: `FID_UNSAFE_COMPILER=2 release/
      fid-dev.exe check compiler/main.fd` reports word-as-string sites
      (the first at compiler/parser.fd:13958, `val ev: str =
      p_getenv("FID_ENSURE_OFF")`), so the relaxation cannot go and
      the count above was not taken again. Left: (1).

### H. Developer experience (CN81–CN90) (cons)

- [~] CN82. From zero to a passing test in under a minute (S).
      Today: `ark init [name]` exists; `fid new` answers "Unknown command"
      (Nov 28); getting-started.md exists (N2); no workflow follows the
      document's steps.
      Done when: one command (`fid new hello`, or `ark init hello`) makes
      `ark.toml`, `src/main.fd`, a test and a CI file that builds on three
      systems; `fid test` passes in it in under 2 s with the installed
      compiler; a workflow follows getting-started.md line by line on a
      clean runner and fails when a step breaks.

      Dec 1 progress: `ark init` now scaffolds `src/main.fd`, `tests/test_add.fd` and `.github/workflows/ci.yml` without overwriting existing files (compiler/ark.fd); scripts/ark-check.sh checks those files and runs the scaffold test; docs/reference/quickstart.md has a project-and-test section followed by scripts/guide-check.py. A compiler built from this tree created the scaffold and its test passed in 11.9 s on a cold project (well under the minute; warm-cache runs are about 0.2-0.3 s). `python scripts/guide-check.py --fid release/fid-cn81.exe` passes all 8 runnable steps, including the new scaffold and test. Not done: the strict under-2-s cold `fid test` clause is not met (a second fresh project still took >10 s; only a repeated run in one project is subsecond), and the generated CI is only a skeleton because the project does not yet publish a three-system compiler artifact it can install.

      Dec 1 verification: with the compiler arranged as the installer arranges it (`build/cn82/install-sim/fid.exe` with `stdlib/` beside it), `bash scripts/ark-check.sh build/cn82/install-sim/fid.exe` passes end to end, including the scaffold files and scaffold test; `python scripts/guide-check.py --guide docs/reference/quickstart.md --fid build/cn6b/fid-dev-stamped.exe` passes all 8 steps when FID_HOME names this checkout. The strict timing/hosting requirements remain unmet.
- [~] CN87. The playground runs `fid` (M).
      Today: the playground now packages and loads a self-hosted `fid.wasm`,
      never a renamed frozen `fidesc.wasm`; it names the exact commit and
      source/WASM hashes, uses the pinned local WASI shim, and exposes the
      current `run`, `tokens`, `ast` and `ir` commands. The build refuses
      dirty deployment inputs unless explicitly overridden for a labeled
      development artifact.
      Done when: the playground builds the visitor's program with the
      self-hosted `fid` compiled to WebAssembly, so every conformance
      program gives the same output in the browser as `fid run`; the page
      names the commit it runs; a headless-browser check in `pages.yml`
      builds hello and compares the output.
      Dec 26 implementation and offline evidence: `scripts/playground-build.py` emitted a 108,824,657-byte compiler from a frozen dirty snapshot based on `1ef0750419eeb91cecf61a37dcca963294b9fd6d`; its metadata is honestly labeled `1ef0750419ee+dirty`, with source SHA-256 `88713c709c7789e06822765e2f77b8c0b0c38a8af3551edd97b27370ddb50957` and WASM SHA-256 `308c9d11b01bd9731a7eb5f4fc7d22a67dc2a15cef44f8e2781733d6ede77348`. The two required WASI target cases provide the interpreter clock and an unknown host commit limit. Initial persistent-worker runs passed once and later terminated with native status 127 at varying checks. With the unchanged artifact, Node's built-in WASI reproduced status 127 on the main thread after hello succeeded and `wasi.start()` returned 0 (66 MiB of linear memory); explicit process exit avoided that cleanup failure. The browser shim and a compiler error exit are therefore not the cause. The offline gate now gives each job an isolated IPC child with the same workerMain, shim and 64 MiB stack, and reaps it after its result arrives. Three consecutive complete 15-check runs passed (78.1 s for the first, 157.7 s for two repeats). No compiler change was needed. Both `pages.yml` and the main push-deployment path wire bundle building, the offline gate and browser hello before upload.
      Dec 26 bounded browser diagnosis: stage telemetry and a 180-s evaluation cap replaced the unbounded startup wait, and resolving the shim URL against the loading script fixed the blob worker's relative-import failure. With the dirty-base artifact, real Chrome then completed WASM streaming compilation in about 0.75 s, loaded the shim, delivered init/ready/job messages and instantiated with 10 MiB of linear memory. The persistent worker failed inside `_start` with `Maximum call stack size exceeded` about 2.05 s after start (64 MiB V8 setting); 128 MiB behaved the same. Main-thread diagnostic runs remained inside `_start` for 30 s and 150 s. No `poll_oneoff`, `random_get` or `proc_exit` call occurred before either outcome, so the browser shim's blocking waits and worker messaging are not the stall; no post-start memory sample is available. Browser hello and conformance still do not pass, no Pages run has been observed, and this artifact does not represent the final integrated tree. Left: a browser-executable compiler artifact with a viable stack/runtime path, full browser conformance, a clean integrated-tree build and an observed Pages run.
- [>] CN89. The formatter and the linter are clean on the tree (M). → moved to end-roadmap.md (open; continuing obligation), Dec 20 2026.

### I. Standard library and interpreter (CN91–CN95) (cons)

- [>] CN91. Every standard-library module is tested on every backend (M). → moved to end-roadmap.md (partly done; continuing obligation), Dec 20 2026.

- [~] CN92. `fid run` runs every suite program (M). Finishes BG229.
      Today: the interpreter holds at most 127 MB of simulated memory
      (`INTERP_MEM_LIMIT`, interp.fd:368), about 1 GB of the host's; the
      ecdsa and rsa tests run out of it after about 500 s; 83 of 1,899
      sampled programs were too slow for `run` on Nov 23; test_lex_par and
      test_parse_par exceed 1,200 s. BG229: each `txn` keeps a copy of the
      interpreter's memory.
      Done when: no suite program runs out of memory or over the suite's
      time limit on `run`; the limit is a flag (`--heap MB`) whose default
      is what the suite needs; the 20 slowest programs on `run` are listed
      with their times.
      Dec 24: added the requested `--heap MB` run flag, parsed as a positive value capped at 1,048,576 MiB and removed before program-argument forwarding. Memory.heap_max now controls allocation checks and OOM diagnostics; the default setter and per-interpreter setter propagate the limit. Zero internally restores the historical 127 MiB default, deliberately retained until suite needs are measured. cn92_heap_unit.fd passes default, refusal, propagation, setter and reset checks; `check` is clean for interp.fd, compiler.fd and main.fd. Left: suite-wide OOM/time results, a measured suite-sufficient default, and the 20 slowest programs with times.
- [~] CN93. The interpreter is ten times faster (L).
      Today: a loop of 300,000 iterations (one multiplication, one
      remainder, two additions) takes 1.8 to 2.0 s on `fid run` (Nov 28,
      loaded machine); the native build's time for it was below what that
      machine could measure. `fid test` on the interpreter is the slowest
      lane of CI.
      Done when: a fixed set of 20 suite programs runs at least 10x faster
      on `run` than with the Nov 27 compiler, recorded in benchmarks.md;
      `fid test` on the interpreter finishes in under 30 minutes; the
      output is identical to native on CN16's comparison.
      Nov 30 first slice (fid11): Memory_load_i64/store_i64 looped 8
      single-byte calls with a bounds check each; the in-bounds path is
      now one range check with the bytes read/written directly (the
      edge cases keep the byte loop; inside a txn the byte loop keeps
      Memory_put's rollback tracking). Measured on the loaded dev
      machine: pure arithmetic unchanged (5.25 vs 5.46 s, noise --
      arithmetic does not touch memory); a Vec push/get loop of
      20,000 (memory-heavy) 7.66 -> 6.34 s and 6.09 -> 5.49 s in
      paired runs, ~10-20%. Correctness exact on both benchmarks.
      The 10x needs the dispatch/value representation work, untouched.
      Dec 24: integer `Inst::BinOp` now dispatches directly to `Interpreter_eval_int_binop` when both operands are `Value::Int` and the result is a plain integer, avoiding two metadata lookups per arithmetic instruction. `Interpreter_finish_binop` shares the existing overflow diagnostics and f32 rounding with the general path; Bool-result comparisons still use metadata for string and erased-u64 semantics. `cn93_integer_dispatch_unit.fd`: PASS, covering arithmetic, narrow-integer overflow, division by zero, wrapping, f32, pointers, ordinary/erased-u64 comparisons and string-address content comparison. No performance measurement was made: the 20-program 10x benchmark, sub-30-minute interpreter `fid test`, and native-output identity remain open.

## Found by the Dec 18 pass on the small roadmap goals

While closing small goals with a compiler built from the working tree
(build/wide12, 10:24). The reproducer is in the entry.

- [~] BG516. A panic inside a chain of one-line functions is placed
  in the outermost one, without the lines of the others (M, wrong
  output). tests/tooling/om8/nested.fd (inner, middle, outer, main)
  built with `fid ccompile` (zig cc 0.16.0, -O2, Windows) prints
  "Panic: Vec index out of bounds at tests/tooling/om8/nested.fd:16
  in main", then "Vec_get (stdlib/core.fd)" and "main at
  tests/tooling/om8/nested.fd:16". Wanted: the place nested.fd:4 in
  inner, then middle at :8, outer at :12 and main at :20. The C has
  the rows (P_L(-1,0) for inner, P_L(8,1), P_L(12,2), P_L(20,3)):
  clang inlines the three static functions into main_entry and moves
  the slow branch (the call of Vec_get) after main's last row, so the
  walk from the panic's address meets a row of main first.
  line.fd loses main's line the same way, and under FID_C_IROPT=1 the
  place of compute. thread.fd and CN73's 60 checks pass. The same
  with release/stage0/fid.exe (Dec 5), build/wide12/fid-dev.exe and
  the builds of Dec 18: tests/tooling/
  om8-panic-modes-check.sh, MODES="pruned whole iropt iropt-whole",
  fails 22 checks; in its size mode 10. Not a regression of Dec 18,
  and the check runs in no gate. Found Dec 18 while measuring OM76.
  Dec 24: `__p_lt_walk` now preserves an inline start row when it is
  the only row above the panic PC and no positive row for that function
  follows at the same address. A one-line function gets its exact line
  from `__p_fn_lines`; a larger one gets line 0 instead of a guess. No
  blanket `noinline` or production `always_inline` was added. The
  current-source `bg516_trace_rows_unit.fd` probe and reusable WSL
  `bg516-trace-rows-check.sh` pass: nonzero panic status and exactly
  `Panic: bg516 cold inline at tests/tooling/om8/nested.fd:4 in inner`,
  then inner :4, middle :8, outer :12 and main :20. The original nested
  reproduction's generated artifact, patched only with the same emitted
  runtime block, likewise gives the Vec panic at inner :4 and those four
  exact frames. Left: run the complete OM8 mode matrix and add the check
  to a gate.

      Dec 26 validation: the known-good compiler passes `bg516-trace-rows-check.sh` under WSL/GCC with the exact panic and four frames. The rebuilt compiler instead panics with `Integer overflow on addition` in `trace_state_new` while running the unit, before generating the probe. The complete OM8 matrix and gate wiring remain, so this stays partial.

- [ ] BG519. The machine layer's register allocator is quadratic in the
  size of one function (M, bug). Found Dec 29 through AI31's model
  comparison: its runner was one `main` of 61,440 `push` statements
  (one per input value), and `fid emit --target x86_64-linux` of it
  (fid-dev of Dec 29, Windows host, cold, --no-cache) reached a peak
  commit of 34 GiB in 48 s and then stopped with "Panic: out of
  memory (17179869192 bytes requested)": one block of 16 GiB, and a
  panic, not an error with a code and a Fix line. GitHub's 16 GB
  runner lost its agent at that point in three runs (exit 143, "The
  runner has received a shutdown signal"). The default Windows
  backend compiles the same program in 2.2 s at 0.25 GiB. One
  function of N `Vec::push` calls
  (tests/verify/bugs/bg519_nat_ra_quadratic.py writes it), x86_64-linux:
  N = 4,000 in 3.4 s at 0.89 GiB, N = 8,000 in 8.6 s at 1.62 GiB,
  N = 16,000 in 28.3 s at 4.36 GiB; pe_ir for the same three: 1.1, 1.4
  and 2.2 s at 0.11, 0.18 and 0.25 GiB. For N = 16,000 the compiler's
  own profile puts 23.7 s of the 27.9 s in "native allocation:
  default allocator"; lexing, parsing, checking and the mid-end take
  under 1.5 s together.
  Done when: those three programs compile for x86_64-linux in time
  and memory that grow linearly with N (16,000 statements under
  1 GiB), the 61,440-statement runner compiles on a 16 GB machine,
  and a compiler that cannot get memory reports an error with a code
  and a Fix line.
  Related: RA1 and RA9 (the allocator's ranges and segments in
  llvm-roadmap.md), AI31 (its runner reads its inputs from a file
  since Dec 29, so it no longer meets this).
- [ ] BG520. A library build emits none of its `@export` functions
  (S, bug, a regression of Dec 26). Found Dec 29 by running
  tests/tooling/om9-dynamic-reach-check.sh with a compiler built
  from the tree: its `export` case fails (`zz_om9_exported` is not
  in the C) where the Dec 24 release and the pinned stage 0 keep
  it. Since the validated mid-end runs by default on the C path
  (5edac635, the first bad commit that builds from a clean
  checkout; bd656f96 of Dec 26 07:12 is good),
  `IrModule_dead_function_elimination` (compiler/ir.fd) removes
  every function that only `@export` keeps: its roots are main,
  the interrupt and kernel entries, runtime names, C callbacks,
  externs and the functions the module's data names. reach.fd
  still roots the export (`[reach] root zz_om9_exported`) and
  lowering still records it in `g_ir_exports`; the pass runs
  before codegen's own export root rule sees either. So
  `fid ccompile <f> --lib` on a program with one uncalled `@export`
  function writes a library whose C does not define it (0
  occurrences; 16 with the Dec 24 release) and a header that does
  not declare it. tests/verify/bugs/bg520_export_dropped.py prints
  FAIL. FID_C_IROPT=0 is the workaround: 14 occurrences and
  `FIDES_API int64_t zz_bg520_exported(int64_t a);` in the header.
  The same gate's `global-init` case fails for a second reason
  that is not a miscompile: the mid-end folds the call in the
  global's initializer, the function no longer exists, `explain
  --reach` says so, and the program prints the right value.
  Done when: a `--lib` build defines and declares every `@export`
  function with the mid-end on and with it off, the repro prints
  PASS, and om9-dynamic-reach-check.sh passes with the default
  pipeline (its `global-init` case then names what it expects).
  Fix, one of two: give IrFunction an `is_export` flag set beside
  `g_ir_exports` in lower.fd and root it as REACH_ROOT_EXPORT (the
  flag must survive IR serialization, or a warm cache prunes
  differently from a cold one); or have the mid-end keep every
  name in `g_ir_exports`. A `--lib` build should then be checked
  in CI for exporting what its header declares.
  Related: OM9 (its gate), OM30 (the mid-end by default), CI7
  (`@export` names), XT69 and XT70 (library and JNI exports).
- [ ] BG521. The default (parallel) Windows self-emit panics in the
  PE generator (S, bug). `release/fid-dev.exe emit compiler/main.fd
  --no-cache` (the Windows x64 backend, its parallel workers on)
  stops after about 90 s with exit 1 and "Panic: a str without a
  string header (a C string or a raw word made a str without
  p_str_from_ptr; `as str` needs unsafe)", from every worker at
  once: Str_dup <- __own_dup_221 <- PeirGen_resolve_call__own1
  (compiler/pe_ir_stubs.fd:908) <- PeirGen_gen_inst
  (compiler/pe_ir.fd:5879) in PeirGen_gen_function,
  PeirGen_par_job and pe_par_worker. Two of two runs on Dec 29
  (fid-dev built from the tree at 14:07), and again in the repro
  below (91 s). `--memory=low` (one worker) builds the same
  compiler in 103 to 116 s. AGENTS.md tells every session to build
  `fid emit compiler/main.fd` this way, and the panic has no error
  code.
  Done when: the default emit of compiler/main.fd succeeds on
  this machine in repeated runs, a raw word that reaches a str is
  reported with a code and a Fix line (or accepted as the C string
  it is), and the repro prints "not reproduced".
  Repro: `bash tests/verify/bugs/bg521_par_emit_panic.sh
  release/fid-dev.exe` (and `--serial` for the working path).
  Related: MI14 (pe_ir through MIR), BG519 (the other backend's
  allocator).
- [ ] BG522. A Linux cross build linked by zig cc reports a stack
  overflow without a frame (S, bug). `fid ccompile <f> --target
  x86_64-linux` from Windows links a static musl executable; when
  it overflows its stack the guard-page handler prints "Panic:
  Stack overflow" and nothing else (one line, exit 1), so the
  report does not name the recursion. The same C linked against
  glibc prints "stack trace:" and "deep at overflow.fd:2 (60
  times)": with gcc 13.3.0 in WSL, and with zig cc -target
  x86_64-linux-gnu -pie. Both walkers lose the frames in the
  static build, the signal-context one (-DP_HAVE_LIBUNWIND=1,
  unw_init_local) and the `_Unwind_Backtrace` fallback;
  -Wl,--eh-frame-hdr does not help. Not section GC (FID_C_GC=0 is
  the same) and not new (the Dec 24 release builds the same), but
  tests/tooling/om57-gc-metadata-check.sh's Linux leg needs
  `deep` in that report and fails on it with zig cc, where it
  passed with GCC on Dec 25.
  Done when: the static cross build names the recursive function
  in its stack-overflow report, the repro prints PASS, and
  om57-gc-metadata-check.sh passes for x86_64-linux from Windows
  with the default CC.
  Repro: `python tests/verify/bugs/
  bg522_static_musl_overflow_frames.py --fid release/fid-dev.exe`
  (`--gcc-control` shows the frames glibc gives).
  Related: OM57 (its gate).
- [ ] BG523. The interpreter of an emit-built fid panics on
  test_task_interleave, and then does not exit (S, bug). `fid run
  tests/bootstrap/test_task_interleave.fd` under a compiler built
  with `fid emit compiler/main.fd` prints `a1`, `b1`, `a2` and then
  "Panic: Vec index out of bounds at compiler/interp.fd:898 in
  Memory_alloc_in" (Interpreter_execute_inst at interp.fd:4041,
  Interpreter_run_function at interp.fd:3410), and the process
  stays alive after its trace. The C-built fid of the same tree
  prints the 11 interleaved lines and exits 0. Dec 29 with two
  compilers of b3933302: emit-built in 98 s with --memory=low
  (build/fc137/fid-head.exe), and release/fid-dev.exe, C-built from
  the tree at 14:07; the same panic with an emit of the tree at
  19:00. FC74 is built on this comparison and cannot close while
  it holds, and AGENTS.md's rule that the suite's reference must be
  a C-built fid rests on it.
  Done when: the emit-built fid runs the test to the end with the
  C-built fid's 11 lines, the repro prints "not reproduced", and a
  panicking interpreter exits with status 1.
  Repro: `bash tests/verify/bugs/bg523_emit_fid_interp_oob.sh
  <emit-built fid> release/fid-dev.exe`.
  Related: FC74 (task interleaving under `fid run`).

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

- [ ] FC3. Give each failure of the Dec 1 `--nat` Windows lane a bug entry, then fix them (M, bug).
      bugs-roadmap.md:9976-9977: after BG499 the lane gave 8 failures and 2 programs that did not build, none with a BG entry, while the roadmap says 0 open.
      Done when: the `--nat` lane builds every program and every remaining failure has a BG id. Related: CN4, CN16.
- [ ] FC6. Give x86-64 a caller-saved register pool (r10, r11) on the machine layer (L, perf).
      nat_ir.fd:449-470 allocates only rbx and r12-r15 on x86-64; rax, rcx, rdx, r8, r10, r11 are generator temporaries, so IPRA gains nothing there, while pe_ir (to be retired) already uses r10/r11 and xmm2-7.
      Done when: machine_* checks pass under FID_VERIFY=1 on x86_64-linux and `--nat`, and `--stats` spills and reloads drop on the benchmark set, fib and the CN24 loops measured. Related: RA3, CN22, CN24, MI17.
- [ ] FC7. Make indirect-call clobber masks (WP5) take effect for closures (M, perf).
      Every MO_CALLR comes from CallPtr loading the closure's word 0 (nat_ir.fd:32362-32363), which `ng_trace_label` (:13018) cannot follow, so every closure call takes the full mask although WP5 is marked done.
      Done when: `--stats` reports narrowed masks on closure calls in a closure-heavy test and FID_VERIFY=1 passes. Related: WP5.
      Dec 4 (written, not yet built or run): selection resolves a CallPtr's callee on the IR (nat_ir.fd `ng_clo_set_id` / `ng_clo_resolve`): through BitCasts and through a local slot whose every store resolves (ssa's out-of-SSA phis are such slots), to an env made in the caller (Clos_alloc, p_malloc, a stack env's Alloca: every store that may reach word 0 must be a ConstFnRef) or a capture-less closure's `__fnenv_<f>` global (its ConstFnRef in the caller too, so the cache entry's deps hold the target's mask). The sorted names are interned under their text's hash, the id goes in the MO_CALLR's i1; `ng_call_mask_i` takes the union of the targets' masks (`ng_clo_set_mask`, full when one is not allocated yet), and ng_mir_finish's post-order allocates the targets before the caller. `FID_NAT_OFF=cloclobber` (kill-switches.md row); `--stats` prints `[cloclobber] N indirect calls, K with known closure targets, M with a narrowed clobber mask, R with every target's mask known`. Gate: tests/nattools/fc7_closure_clobber_check.sh (FID=<new fid>; --nat, x86_64-linux and aarch64-linux through WSL/qemu, plain / FID_VERIFY=1 / cloclobber off, default mid-end and FID_IROPT_OFF=closuredevirt,hofspec). Found while writing it (pre-existing, every native backend): iropt's closuredevirt made `var g = sq; if c1 { g = neg; } if c2 { g = tri; } g(i)` (capture-less closures) always call `tri`; fixed (iro_cdev_env_of, iro_cdev_scan; test_closuredevirt_reassign.fd, checked on r17). r16: nothing resolved (the slots' null stores: ng_clo_is_null); r17: AArch64 passes; --nat Windows resolved nothing because the module makes C function pointers there and every CallPtr went through the L6C stub (left so: skipping the stub would gain nothing on x86-64, below; ng_clo_set_id also refuses `__fid_c_fnptr`); x86-64 resolves but cannot narrow: its allocator has no caller-saved integer pool register (full call mask 0) and every call clobbers the float registers, so FC7 gains nothing there until the pool changes (FC6). `--stats` adds `R with every target's mask known`; the gate wants M > 0 on AArch64 and K, R > 0 on x86_64-linux (--nat Windows: a note). Left: build, run the gate, measure on a closure-heavy benchmark. Closures passed in as parameters (made in another function) still take the full mask.
- [ ] FC8. Run MIR passes and allocation in parallel by default, with the function cache (L, perf).
      `ng_par_on` (nat_ir.fd:24768) is off unless FID_NAT_PAR is set, and always off with the (default) function cache; ~15 MIR passes and allocation run serially (:25656-25760); the allocator writes module globals (`g_ng_live_err` :13160, `g_ng_split_*` :16758-16776).
      Done when: native-code time of `fid emit compiler/main.fd --target x86_64-linux` drops by a measured factor on 4+ threads, with identical images for 1 and N threads, cache on and off. Related: SP5, SP12, CN37.
- [ ] FC10. Delete nat_ir's direct (non-MIR) path and `ng_regalloc` (M, health).
      `FID_NAT_OFF=mir` still runs the 459-line `ng_regalloc` (:8768) and `!mir_on` branches (:32644, :35093, :41110) on AArch64 and RISC-V; it does not depend on pe_ir.
      Done when: no NG_REGALLOC or `ng_on("mir")` remains and pass-matrix.sh and cross-test NATIVE=1 pass on aarch64 and riscv64. Related: MI17.
      Dec 4 (written, not yet built or run): deleted from nat_ir.fd `ng_regalloc` (and its `ng_touch`, `NG_REGALLOC`), `NG_MIR`, `ng_vreg` and the slot-register branches of `ng_ld_val` / `ng_st_val`, the `!mir_on` branches of `ng_gen_function` (direct placement, `ng_regalloc` call and save area, the DB4 position marks), the direct path's debug variables (`ng_dbg_vars_direct`, `ng_dbg_dpos_mark`, `g_ng_dbg_dpos`), and the `ng_on("mir")` tests in nat_generate_image1 and nc_start (about 530 lines). Every target records machine IR. `FID_NAT_OFF=mir` is gone from kill-switches.md (and so from the pass matrix's and nat-coverage.py's lists, which read that table; nat-coverage.py's self-test now names `promote`), AGENTS.md's switch list, tests/nattools/dbg_scopes_check.sh (its direct-path builds), test_machine_dbg_scopes.fd, file-analysis/nat_ir.md, debugging-and-profiling.md and jump-tables.md. `NatGen.vreg` stays (empty; the SP5 worker copy reads it). Left: build, `check compiler/main.fd`, then `NATIVE=1 bash scripts/pass-matrix.sh aarch64-linux` (and riscv64-linux) and `NATIVE=1 FID=<fid> bash scripts/cross-test.sh aarch64-linux` / `riscv64-linux`; also tests/nattools/dbg_scopes_check.sh and machine_* gates on aarch64/riscv64.
- [~] FC12. Add a thumbv7m-linux suite lane under qemu-arm (M, test).
      Only test_thumb_core.fd (23 checks) and thumb_check.sh exercise nat_thumb's 3,213 lines; cross-test.sh has no thumb target.
      Done when: cross-test.sh thumbv7m-linux reports pass/skip/fail with a documented skip list and every failure triaged. Related: PL5.
      Dec 4 (written, not run): `scripts/cross-test.sh thumbv7m-linux` is a lane: always the native backend (`emit --target thumbv7m-linux`), run under qemu-arm. Tests are skipped by their text for what nat_thumb does not generate (floats until FC13, threads and tasks, C calls, autograd/tensors), each with its reason; `THUMB_ALL=1` builds them all; scripts/lane-skips.txt has a FC12 section for target-specific skips (none yet). Left: run it (Linux or WSL with qemu-user) and triage every failure.
- [ ] FC13. Give Cortex-M floats, and make `--cpu cortex-m4/m7` mean something (L, feature).
      `nat_cpu_check` (nat_ir.fd ~34573) accepts cortex-m4/m7 but nat_thumb never reads `g_nat_cpu`; every float operation is a `th_unsupported` panic (nat_thumb.fd:864, 994, 1477, 1533-1537, 1579).
      Done when: a float test prints the run output under qemu-arm on both thumb targets, and `--cpu cortex-m4` changes the code (VFP), or FPU cores are rejected. Related: PL5.
- [~] FC14. Make `reach_keep_set` a worklist instead of a rescan per round (S, perf).
      Dec 4 (written, not yet built or run): reach has its own `--time` row: compiler.fd `c_reach_keep_set` marks "reach (in lower)" around `reach_keep_set`. Left: a quiet `ccompile --time compiler/main.fd` before and after the worklist.
      Dec 4: reach_keep_set indexes the definitions once and handles each new name once (g_rc_new). Verified Dec 4 with a compiler built from the tree (build/r5): the kept set is identical (FID_REACH_ANN_ALL=1: 12,413 functions on compiler/main.fd, 1,186 on hello+crypto, as r4). Left: reach time is inside `lower` and was not shown lower (26.2 s vs 21.2 s on a loaded machine); needs a separate reach timer and a quiet run.
      reach.fd:96-143 rescans every function and impl method each round, building "fn:"/"impl:" key strings; it runs on the C path too since CD3 (compiler.fd:9435-9442).
      Done when: the kept set is identical on the suite and reach time on compiler/main.fd is measured lower.
      Dec 4 measurement (`emit compiler/main.fd --no-cache --time`, two runs each, the machine shared with other builds): the rescan reach of 2b0eacaf in an otherwise identical tree, 351 and 458 ms; the worklist, 338 and 472 ms; both drop 927 functions. NOT met: on this program the rescan converges in few rounds and reach is under 0.5 s of a several-minute build, so the worklist is not measurably faster. It stays for its linear worst case; a lower time needs a program with long call chains discovered one round at a time.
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

## Lowering and the IR (lower, ir, ssa, irverify, ir_ser)

- [~] FC23. One IR verifier that checks types and terminators too (M, test).
      Verified Dec 4 with build/r14 (a two-step build of the tree): tests/selfhost/test_irverify 20 ok. Left: the --nat suite under FID_VERIFY=1 against the run without it.
      Dec 4 (written, not yet built or run): `ir_verify` now also rejects an empty reachable block, an instruction after a terminator, a reachable block with no terminator, a Store of a float as a word or a word as a float (by the store's type or the pointer's pointee), and a call to a module function with the wrong argument count (`p_`/`__` builtins skipped); the checks are kept narrow so that real IR does not trip them. New `ir_verify_function`, `ir_verify_on`, `ir_verify_each_on`; irverify.fd no longer imports iropt. tests/selfhost/test_irverify.fd: the four classes it asserted silent are now asserted caught (test_fc23). Left: run test_irverify on run and C, and the `--nat` suite under FID_VERIFY=1 against the run without it.
      `ir_verify` (irverify.fd:41-169) checks membership, def-before-use, dominance and targets; terminator rules live in a second verifier, `IrModule_verify` (ir.fd:4302), reached only by `fid verify`; neither checks operand types. ME4 is marked done for "types, dominance, terminators, block parameters".
      Done when: FID_VERIFY=1 rejects a missing terminator, an instruction after one, a Store type mismatch and a wrong call arity, and the `--nat` suite under FID_VERIFY=1 matches the run without it. Related: ME4.
- [ ] FC26. Lower from the type checker's expression types instead of re-inferring them (L, health).
      `Lowerer_infer_expr_type` (421 lines) and `Lowerer_infer_expr_ast_type` (394) re-infer types, falling back to I64 (lower.fd:2768-2782; `Expr::Index` treats any I64 as a Vec, :17865, :22828); this caused bugs-roadmap entries at :1745, :3670, :3703, :9798 and the dyn-call leak (:16254).
      Done when: both functions are gone, the fixpoint and conformance hold, and the leak gate passes.
- [ ] FC27. Close the leaks lowering documents as deliberate (M, bug).
      lower.fd:16254-16257 (a dyn call's struct result), :21491-21496 (an untyped Result at a region exit keeps its regions forever), :24118-24121 (a future awaited twice).
      Done when: three new tests/leaks programs covering them free every block. Related: CN54.
- [x] FC28. Reject or implement i128/u128 instead of narrowing them to 64 bits (M, bug).
      Verified Dec 4 with build/r14 (a two-step build of the tree): test_fc28_i128_rejected_fail and test_fc28_i128_cast_rejected_fail are rejected with E020 on run, ccompile, emit and --nat; conformance s3_1_type_{i128,u128}_{rejected,holds} pass; reference Â§3.1 says i128/u128 are rejected until proposal 0010.
      `lower_type` maps I128 to I64 and U128 to U64 (ir.fd:2966, :2981), known-bugs 2c.10, while reference.md:544-545 lists both without caveat.
      Done when: `val x: u128 = 1 << 100; println(x >> 99);` prints 2 or is rejected with a coded error on every backend, and reference.md says which.

- [ ] FC33. Make lowering re-entrant so functions can be lowered in parallel (L, perf).
      About 55 `g_lw_*` globals are written while lowering (:8639-9410, :7553-7566, :24954-24981, …) plus `g_irc_*` in ir_ser.fd; lowering is the biggest front-end phase (11.8 of 43.5 s of self dump-c) and the only one SP9 does not parallelize.
      Done when: no `g_lw_` global is written during `Lowerer_lower_func`, and FID_PAR=4 lowering gives byte-identical C. Related: CS5, SP9.

## The checkers (typechecker, borrowck, escape, secrecy, cowcheck, lockcheck, mono, checks)

Probes: a small program run with the release `fid.exe` (Nov 30); "accepted" means it compiled.

- [x] FC35. Register `spawn` inside `spawn scope` with the scope's executor (M, feature).
      Verified Dec 6 with build/batch50/c-built/fid-dev.exe (C-built, so interpreted tasks keep their scheduling): test_fc35_scope_own_tasks.fd passes on run and ccompile, as do test_spawn_scope.fd, test_spawn_scope_detached_thread.fd, test_spawn_scope_outer_thread.fd, test_spawn_detached.fd, test_cancellation.fd, test_bg196_scope_own_tasks.fd, test_bg199_spawn_scope_exit.fd and seven async tests (async, async_executor, async_interleave, async_threads, async_state, async_suspend, cn91_async) on both lanes. This covers the goal's C and interpreter requirement; the native runtimes remain outside it.
      Verified Dec 4 with build/r16 (two-step build r15 -> r16a -> r16; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23; LSP probes, midend 114 ok, switch-check ok): test_fc35_scope_own_tasks.fd on ccompile prints the expected output 5 of 5 runs (it hung with r15). Not checked: the interpreter half, which needs a C-built fid as the reference (a natively built fid runs interpreted tasks to completion and the test times out); the native runtimes are unchanged.
      `p_executor_spawn` is declared (lower.fd:4172) but never emitted; spawns in a scope still emit `p_thread_spawn` (:11139), and the join scans slots from the executor's start (codegen_c.fd:17293), catching tasks spawned by other threads.
      Done when: a test where another thread spawns during an open scope shows the scope joins only its own tasks, on C and the interpreter.
      Dec 4 (written, not yet built or run): lower.fd `Lowerer_spawn_call_ex`: a `spawn f(x)` expression inside a `spawn scope` opened in the same function (`Lowerer_ss_exec_here`: the top of scope_executor_stack and g_lw_ss_fn; not in a closure, not `spawn detached`, which sets g_lw_spawn_unscoped) is `p_executor_spawn(exec, entry, n, args..)`; `parallel` branches and raw p_thread_spawn calls are unchanged. C runtime (codegen_c.fd): a future-table slot records `owner` (the executor, 0 for p_thread_spawn) and `spawner` (a per-thread number, `__p_ft_self`); `p_executor_new` returns `P_EX_MAKE(serial, first slot)` (unique per executor); `__p_ft_scan` joins from the first slot only the slots whose owner is the executor or that the scanning thread spawned untagged (functions the scope calls), and keeps `__p_ft_lo` below the others; an executor value with no serial scans as before. Interpreter (interp.fd): p_executor_spawn is a task like p_thread_spawn's (it ran eagerly), marked with its executor (`g_itask_exec`, cleared by p_co_detach); p_executor_run_all/cancel/poll_all await, drop or count that executor's tasks only (run_all used to wait for nothing). Switch: `FID_SCOPE_EXEC_OFF=1` (lowering only). Test: tests/bootstrap/test_fc35_scope_own_tasks.fd (`//@ backends: run,ccompile`): `starter`, started before the scope, starts `blocker` while it is open; blocker ends only after the scope. With build/r15 the ccompile build hangs (the bug); the dumped C patched by hand with the new runtime and p_executor_spawn printed the expected output 6 of 6 times. Left: a two-step build; the test on run (a C-built fid: a natively built one runs tasks to their end at spawn and hangs here) and ccompile; test_spawn_scope*, test_bg196, test_bg199, test_cancellation, test_spawn_detached and the async.fd users on all backends (p_executor_spawn now reaches pe_ir's and nat_ir's varargs stubs from scopes); the native runtimes (pert_executor_run_all) still join every thread started since the scope opened.

- [x] FC41. Make `@gas` hold, or document what it does not cover (M, bug).
      Verified Dec 4 with build/r14 (a two-step build of the tree): the six test_fc41_gas_* tests (five rejected with E093, test_fc41_gas_counted runs) and test_gas pass on run, ccompile, emit and --nat; conformance s11_gas_* pass; SR-9 and reference Â§11 describe the bound.
      `gas_trips_while` (typechecker.fd:6471-6491) counts a non-literal loop once, `gas_total` (:6288-6290) charges recursion once, and the "runtime gas meter" safety-rules.md:45 cites does not exist (only nat_ir.fd:39927 hashes the limit): `@gas(50)` with `while i < n` runs a million iterations.
      Done when: the probe is rejected or traps, SR-9 and reference Â§11 match the code, and both cases have negative tests. Related: SR-9.

- [x] FC42. Derive secrecy sinks from the effect classification, not a name list (M, bug).
      Verified Dec 4 with build/r14 (a two-step build of the tree): test_fc42_secret_serial_fail and test_fc42_secret_phys_write_fail are rejected and test_fc42_sink_table passes on run, ccompile, emit and --nat. The wider sink set exposed a secrecy imprecision: a method call took every method of that name, so `v.get(i)` on a Vec in stdlib's ed25519/x25519 took some other type's `get` and the compiler rejected itself (55 E059 once ark.fd imported ed25519); secrecy.fd sec_method_keys_for now takes the receiver type's method when the type is known (Vec, str and other builtins: none), and `check compiler/main.fd` is clean.
      `sec_is_output_sink` (secrecy.fd:173-181) is a hand list: a `@secret` value passed to `p_serial_putc` or `p_phys_write8` checks clean.
      Done when: both probes are rejected and a test asserts every `!IO`/`!Net` builtin is a sink or explicitly exempt. Related: BG98.
      Dec 4 (written, not run): `sec_is_output_sink` now takes every builtin whose effect (`sec_builtin_effect`, the type checker's K7 table plus the hardware families p_serial_, p_outb/w/l, p_phys_, p_mmio_, p_volatile_, p_fb_, p_vga_, p_uart_, p_gpio_ and p_log_/p_db_/p_sqlite3_/p_audio_) is IO or Net, unless `sec_effect_exempt` lists it as read-only (read_line, getenv, clock, file and socket reads, serial/port/phys/mmio reads); the Fides-level names stay. Tests: test_fc42_secret_serial_fail.fd, test_fc42_secret_phys_write_fail.fd, test_fc42_sink_table.fd (12 sinks, 8 exempt, 4 not IO). Still needed: run the three tests and the secrecy tests already in the suite (a new sink may reject a program that passed), then [x]. The effect table is a copy of the type checker's: FC31 would make it one.

- [ ] FC48. Merge the two lock-order analyses (M, health).
      typechecker.fd:11921-12656 (`lo_*`, AST) and lockcheck.fd (IR) both find lock cycles and name field locks differently (lockcheck merges a struct's mutex fields, lockcheck.fd:248-251).
      Done when: one code path reports "Deadlock error", every lock-order test passes, and a field-lock cycle test passes on it. Related: CA4, BG413, CN52.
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
- [ ] FC67. Carry error codes and spans as data, not text to re-parse (L, health).
      `enrich_errors` (compiler.fd:1710) recovers line and column by parsing "(line N)", and `classify_error` (:2365, 144 lines) assigns E-codes by message prefix, so rewording a message changes its code.
      Done when: `classify_error` is gone, every message keeps its code (diag-coverage), and `fid check --error-format=json` output parses.
- [x] FC69. Parse the command line once and reject unknown flags (M, health).
      Verified Dec 4 with build/r14 (a two-step build of the tree): tests/tooling/fc69-cli-flags-check.sh all passed (cli.fd: 50 commands, help from the table, unknown flags rejected with a suggestion, `run -v x.fd`), fc69-flag-table-check.sh PASS (146 flags), doc-cli-check all passed. Two flag checks run (cli.fd cli_check first, main.fd fid_flags_ok after it): keeping only cli.fd's is left as cleanup.
      Dec 4, fifth batch (written, not yet built or run): `fid_flags_ok` stops
      at a bound: `run` checks only the flags before the first `.fd` argument
      (`fid_first_file_arg`; what follows is the program's), and the check now
      also covers `test`, `lint`, `fmt`, `explain`, `audit`, `doc`, `fix` and
      `qualify`. Left: whether `fid run -v x.fd` then runs x.fd (the 161 scans
      from `start+2`), help from a command table.
      Dec 4, third batch (written, not yet built or run): `ccompile`, `build`,
      `emit`, `check` and `dump-c` check their `--` arguments against
      `fid_known_flags` (main.fd; every flag compiler/*.fd reads): within two
      edits of a known flag the command stops with "did you mean", any other
      unknown flag is a warning; arguments after `--` are the program's.
      tests/tooling/fc69-flag-table-check.sh keeps the table complete (static,
      PASS with 144 flags). Left: `fid run -v x.fd`, help from a command
      table, the other commands.
      `main` is a 343-line `if command ==` chain; 161 flag scans start at `start+2`, so `fid run -v x.fd` reads `-v` as the file; typos like `--relase` are silently ignored.
      Done when: `fid run -v x.fd` works, `fid ccompile x.fd --relase` fails suggesting `--release`, and help is generated from the command table.

- [ ] FC70. Move the C runtime out of `wln` strings into C files, compiled and cached once (L, perf).
      `emit_runtime_impl` is one 7,368-line function of `wln("…")` lines (codegen_c.fd:12803), plus 730 and 612 more; it cannot be checked as C, and every plain `ccompile` recompiles it within hello's 1.97 MB of C.
      Done when: a second `ccompile` of another program does not recompile the runtime (measured), and the runtime files pass `clang -fsyntax-only` alone. Related: CN38.

## Front end and interpreter (interp, parser, lexer, token, ast, ast_ser, flat_ast, fmt, comptime_eval)

- [~] FC74. Make `fid run` task interleaving independent of how fid itself was built (M, bug).
      Dec 4, second batch (written, not yet built or run): when the interpreter cannot interleave tasks (a natively built fid's runtime answers -2 for task stacks, or tasks already run on several workers) it says so once on stderr, that tasks run to their end and order-dependent output can differ from a C-built fid (interp.fd `itask_eager_warn`; FID_ITASK_QUIET=1 silences it). Left: the interleaving itself under an emit-built fid.
      `itask_mode` (interp.fd:12186-12217) interleaves only when the host answers `p_thread_spawn("__p_co_stack")`; the native runtimes return -2 (stdlib/pe_runtime/conc.fd:2303-2309), so an `emit`-built fid runs every interpreted task to its end and the reference oracle prints different output for test_task_interleave, test_chan_send_waits_full and test_async_first_wait.
      Done when: test_task_interleave prints the same under a C-built and an emit-built fid (the suite reference no longer has to be C-built), and any eager fallback warns on stderr.
- [ ] FC78. Call `extern "C"` functions under `fid run` through the host loader (L, feature).
      Any extern without a stub is the FFI panic (interp.fd:9680-9700); `p_dl_call` (:13430) takes one integer argument while `p_dl_load`/`p_dl_find` already reach the host loader (:13446-13470).
      Done when: `sys_cpu_count()` and a libm call give native results under `fid run`, the panic left only for by-value struct signatures.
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
- [~] FC87. Prove every builtin is run by `fid run` or refused loudly (M, test).
      `tc_builtin_names` (typechecker.fd:15911) lists every builtin; the interpreter has its own lists and silent stubs (bare metal :14186-14200, audio :13562-13580, `pledge_fgets` returning 0).
      Done when: a CI check classifies every builtin as implemented, refused or silent default, and fails on any new silent default.
      Dec 4 (written, not run): scripts/builtin-coverage.py reads tc_builtin_names and interp.fd's dispatch blocks and puts each builtin in implemented, refused, silent (a block whose body is one constant return), core (a core.fd function) or unhandled; it fails on a silent or unhandled builtin missing from scripts/builtin-silent-baseline.txt and reports baseline lines that are fixed. ci.yml runs it after the ASCII check. Still needed: run it once, read the classification (a static reading: a block that computes its constant through a helper counts as implemented), write the baseline with --write-baseline and commit it (without one the step only prints), then [x].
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

## Encoders, object writers and the Windows backend (pe_ir)

- [~] FC95. ASLR and NX for Windows executables from both PE writers (M, feature).
      Verified Dec 4 with build/r16 (two-step build r15 -> r16a -> r16; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23; LSP probes, midend 114 ok, switch-check ok): tests/nattools/fc95_aslr_check.sh: 0 header checks failed (DYNAMIC_BASE, HIGH_ENTROPY_VA, NX_COMPAT, a .reloc directory on emit and --nat; DYNAMIC_BASE gone with the switches), 18 builds the same on/off, a string literal at 4 different addresses over 4 runs on both backends (pe_ir: 880 base relocations on the test program). Not done: the Windows suite lanes; read-only .rdata (above).
      Dec 4, seventh batch (written, not yet built or run): pe_ir's PE header
      (pe_ir_enc.fd `pe_dll_chars`) sets NX_COMPAT and TERMINAL_SERVER_AWARE
      (0x8100), as nat_ir's `--nat` PE already did; on x64 Windows DEP is
      always on, so the flag changes no behavior. FID_PE_NX=0: 0, as before.
      Left: DYNAMIC_BASE and HIGH_ENTROPY_VA, which need a .reloc section from
      pe_ir; a built hello with `dumpbin /headers`.
      Dec 4, eighth batch (written, not yet built or run): ASLR on both
      writers. pe_ir (pe_ir.fd step 11b): a DIR64 base relocation for every
      absolute word the image holds, which reading pe_ir, pe_ir_stubs and
      pe_runtime found to be two kinds: the str-literal global slots in
      .rdata (`global_str_patches`, patched with PE_IMAGE_BASE + RVA) and
      the nat_fn_names / nat_fn_table words in .text (`PeirGen_nat_abs`,
      MI20: function and name addresses a panic's trace reads). Everything
      else is RIP-relative (labels, .rdata, the IAT, `lea` of function
      addresses at run time); the import tables hold RVAs; no TLS or load
      config directory. The table (`pe_ir_base_relocs`) goes at the end of
      .rdata, directory 5 (`g_pe_reloc_rva/size` read by
      `pe_build_file_img`), so the image keeps two sections and the
      DWARF/PDB/COFF-symbol writers see the layout they expect;
      `pe_dll_chars` adds DYNAMIC_BASE | HIGH_ENTROPY_VA (0x8160).
      `--nat` (nat_ir.fd's Windows path, nat_obj.fd `nat_pe_aslr` /
      `nat_pe_img_rel`; nat_pe lives in nat_obj.fd, not nat_enc.fd): a DIR64
      entry per NATFIX_ABS64 fixup (the machine layer's only absolute kind:
      tables, string and global addresses in data, import slot addresses),
      the table after the image at the end of .data, RELOCS_STRIPPED dropped,
      0x8160. Switches: FID_PE_OFF=aslr, FID_NAT_OFF=aslr (the fixed bases,
      as before; `nat_pe` itself unchanged, so its unit tests keep their
      bytes). Check written: tests/nattools/fc95_aslr_check.sh (llvm-readobj
      flags and table on hello both ways; nine programs, tasks, closures,
      fn values, dyn, globals, a panic trace, run from several copies of
      each image against the switch-off build; fc95_aslr_prog.fd prints a
      literal's run-time address, which must move with ASLR and sit in the
      fixed image without). Left: build, run the check, the Windows lanes
      (emit and --nat) with ASLR on; `.rdata` stays writable: it holds the
      globals, the allocator state and persist slots, and the `link` DLL
      loader writes IAT slots at run time (pe_ir_stubs.fd
      PeirGen_gen_dll_loader), so a read-only .rdata needs the data split
      into a read-only and a writable section (the IAT among the writable,
      or VirtualProtect around the loader's writes).
      `pe_build_file_img` (pe_ir_enc.fd:2914) sets `dll_chars: 0`, `.rdata` is writable, the base is fixed with no .reloc (pe_ir.fd:1548, 1862); `nat_pe` (nat_enc.fd:3672, :2822) strips relocations. `img_pe_base_relocs` already exists for EFI (pe_ir_enc.fd:2870-2883).
      Done when: llvm-readobj shows DYNAMIC_BASE, HIGH_ENTROPY_VA, NX_COMPAT and a .reloc directory on hello built both ways, two runs load at different bases, and the Windows lanes are unchanged. Related: TG14.
      Dec 18 (the same copy): tests/nattools/fc95_aslr_check.sh: 0 header
      checks failed, 18 same, 0 differ, 0 build failures, 2 of 2 backends
      with moving bases (llvm-readobj: DYNAMIC_BASE, HIGH_ENTROPY_VA,
      NX_COMPAT and a .reloc directory on emit and --nat; a string literal
      at 4 different addresses over 4 runs on each, 1 in the fixed image).
      Left: the Windows lanes, emit and --nat, with ASLR on.
- [x] FC96. A byte oracle for pe_ir's x86-64 encoder (M, test).
      Verified Dec 6 with build/batch50/fid-batch5.exe: scripts/enc-oracle.py --pe compares 824 forms in individual ELF sections against Clang and reports 0 mismatches (7 accepted one-byte-longer empty-REX forms); the natgate job in .github/workflows/main.yml runs the check. Accumulator-specific ALU forms, cmp operand order and redundant movsd REX.W prefixes were corrected on the way.
      The enc-oracle scripts call nat_enc only; pe_ir_enc's 158 `PeirEnc_*` encoders have none, and BG88-BG92 (REX, VEX, rbp-as-RIP) were found by reading.
      Done when: `enc-oracle.py --pe` reports its forms with 0 mismatches and runs in the natgate job.
      Dec 4 (written, not run): `enc-oracle.py --pe` encodes 824 forms of 70 PeirEnc_* encoders (ALU, shifts, moves of every immediate size, setcc, movzx/movsx, memory operands with the rsp/r12 SIB and rbp/r13 displacement cases, lea with index and scale, rsp adjustments, scalar SSE, movq and conversions) with `fid run` and compares each with clang's bytes (`zig cc -c`, one instruction per 16 bytes). An empty REX prefix in front of clang's bytes (PeirEnc_rex always writes one: `call rax` is 40 FF D0) is reported as "longer", not failed; --strict fails it. ci.yml runs it after the nat_enc oracle. Still needed: run it and read the mismatches (the expected assembly of a form may be wrong as well as the encoder); forms taking labels, RIP-relative references and the 158th-encoder long tail are not covered; then [x].

- [x] FC97. Round-trip pe_ir images through the disassembler (M, test).
      scripts/disasm-check.sh covers x86_64-windows-pe (pe_ir, the default `emit` of a Windows host): the .exe goes through `fid disasm`, the round trip through clang and llvm-objdump as the Linux targets do, and any `.byte` line left in the listing fails. SUBSET=n selects n programs spread over tests/bootstrap.
      Verified Dec 6 with the final native compiler: the exact `TARGETS=x86_64-windows-pe SUBSET=40` gate passed all 40 programs, with 0 undecoded instructions, 0 byte differences, 0 assembler rejections and LLVM agreement on every compared instruction start. Embedded non-code data and padding are excluded from instruction decoding. Related: TG5.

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
- [ ] FC103. Retire `fid build-x86` and its x86.fd, elf64.fd and linker.fd (M, health).
      Only `build-x86` reaches them (compiler.fd:46-48, 9662; main.fd:253, ~6.6K lines); x86.fd emits placeholders for MakeDyn/DynCall/TryUnwrap/asm (:858-941), elf64 turns unknown instructions into NOPs (:1787, :2128), the linker drops RELA addends (:729, :768).
      Done when: the modules are deleted, `fid build-x86` names `emit --target x86_64-linux`, and the fixpoint holds. Related: MI18.
- [~] FC107. Correct the PE import directory size and import only used names (S, bug).
      Verified Dec 4 with build/r14 (a two-step build of the tree): hello imports 82 names in 20 descriptors instead of 141 in 2, directory size (20+1)*20 = 420; tests/nattools/fc107_pe_imports_check.py --exports --compare (FID_PE_OFF=impprune) ok and hello runs. Left: llvm-readobj on the r14 image and the Windows emit lane.
      Partly done Dec 2: the import directory size is (descriptors + 1) * 20. Left: importing only the names a program uses (IAT slots are indexed statically).
      `img_pe_dir(&mut dirs, 1, import_dir_rva, 20)` (pe_ir_enc.fd:2915) declares one descriptor though there are three; all 59 kernel32 and 82 msvcrt names go into every executable (:2085, :2164, :2371-2374).
      Done when: llvm-readobj agrees with the descriptor count, hello's import table shrinks, and the Windows lane is unchanged.
      Dec 18 (a copy of build/goal-vec-native/fid-final-opt.exe, built
      13:08 from the working tree): the import table of hello as
      tests/nattools/fc107_pe_imports_check.py reads it: 20 descriptors
      (kernel32.dll, msvcrt.dll), 81 names, directory 420 bytes; with
      FID_PE_OFF=impprune 2 descriptors, 141 names, 60 bytes.
      llvm-readobj --coff-imports lists the same 20 descriptors and 81
      symbols of that image. Left: the Windows emit lane.
- [x] FC108. Fix by-value fixed arrays past ~28 KB on pe_ir (known-bugs 2g.23) (M, bug).
      Verified Dec 6 with build/batch50/fid-batch3.exe: test_fc108_large_array_value.fd passes a 4,000-element `[i64; 4000]` by value and prints 210 on run, ccompile, emit and --nat.
      known-bugs.md:1422: `[i64; N]` passed by value truncates past index ~3500 and reads out of bounds; no fix note, no roadmap entry.
      Done when: a 4,000-element by-value array test prints the same on run, ccompile, emit and `--nat`.

- [ ] FC109. Pass debug info to the DWARF and PDB writers as typed records (M, health).
      Variables, inlined calls and types travel as tab-separated `Vec<str>` globals (`g_nat_dbg_vars` :4528, `g_nat_dbg_inl` :4541, `g_nat_dbg_types` :4318) that nat_enc parses back (:5154); nat_enc has 43 globals.
      Done when: the globals are gone, pe_dwarf_vars and pe_pdb_check pass, and hello -g's DWARF is byte-identical.
- [~] FC110. Split nat_enc.fd and move the selection evaluator out (M, health).
      13,818 lines: three ISAs' encoders (:238-2670), ELF/PE/Mach-O, DWARF, SHA-256 (:8090) and ~3,100 lines of the FID_VERIFY-only evaluator (`nsel_*`, :10685-13818) linked into every fid.
      Done when: no file is over ~5K lines, emit output is byte-identical and the fixpoint holds.
      Dec 4 (written, not run): compiler/nat_enc.fd (14,031 lines) was split by pure move into nat_enc.fd (4,243: the code buffer and the A64/RV/RVC/x86-64/vector/Thumb encoders), nat_obj.fd (3,284: ELF/PE/Mach-O/COFF writers, SHA-256, hot order, line files), nat_dwarf.fd (2,638: debug sections, eh_frame), nat_asm.fd (774: asm! thunks) and nat_sel_eval.fd (3,145: the FID_VERIFY selection evaluator). nat_enc.fd imports the four, so its importers see every moved function as before; the new modules call nat_enc's `pub` items without importing it, as iropt_me does iropt's. Eleven helpers became `pub` (now called across a module boundary). A line-by-line check found every original line present and in order; `fid check compiler/nat_enc.fd` passes. Still needed: a build, byte-identical emit output on the Linux targets, `--nat`, Mach-O and objects (and -g), the 3-stage fixpoint, the four files added to the coverage goal list (scripts/verify/coverage.py, tools/coverage.fd), and the module count (64) in counts.md and AGENTS.md; then [x].

## Optimizer, translation validation, WebAssembly and GPU

- [x] FC113. Turn the optimizer memo back on by default (M, perf).
      Verified Dec 4 with build/r16 (two-step build r15 -> r16a -> r16; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23; LSP probes, midend 114 ok, switch-check ok): tests/tooling/fc113-memo-check.sh all ok: with paramrange on, the second emit hits the memo for every function (hello 124/124, json 149/149, regexredux 146/146; 0 misses, 0 unkeyed), images identical, FID_IROCACHE_VERIFY=1 0 mismatches, FID_IROCACHE_PRM=0 turns it off with the same image.
      Dec 4, seventh batch (written, not yet built or run): the memo runs with
      paramrange on (iropt.fd: `!peir_prm_wanted()` left the condition); the
      key of each function folds in, for every member of its closure, the LF10
      facts the passes read (checks.fd `peir_prm_facts`: the parameters' value
      ids and ranges, the return's range), which come from callers outside the
      closure. FID_IROCACHE_PRM=0: off with paramrange, as before. Left:
      build, a second `fid emit` of an unchanged program (every reached
      function a hit, image byte-identical), FID_IROCACHE_VERIFY=1 on the
      corpus.
      Dec 4 (written, not yet built or run): the seventh batch's code is
      unchanged; build/r15 (13:19) predates it (with paramrange on it prints
      no `[irocache]` line; with FID_IROPT_OFF=paramrange it gives 149 of 149
      hits on json.fd and an identical image, iropt 667 -> 238 ms). The
      check is tests/tooling/fc113-memo-check.sh (hello, json, regexredux:
      first build records, second build H hits / 0 misses / 0 unkeyed and
      the same image, FID_IROCACHE_VERIFY=1 0 mismatches,
      FID_IROCACHE_PRM=0 turns it off with the same image, an edited
      program still hits); its mechanics were tried on r15 with paramrange
      off (all pass but the PRM=0 rows, expected there). Note: a hit still
      pays paramrange (its facts are in the key; FC120 makes that cheaper),
      and ir_ser.fd's header comment (:2925) still lists paramrange among
      what turns the memo off. Left: build, run the check, then [x].
      iropt.fd:469 enables the memo only when `!peir_prm_wanted()`, which is true whenever paramrange is on (the default, checks.fd:5420), so the memo documented as default (iropt.fd:461) never runs.
      Done when: a second `fid emit` of an unchanged program hits the memo for every reached function under default switches, with a byte-identical image. Related: CS6.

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
- [x] FC119. One-probe HashMap update for `m.insert(k, m.get_or(k, d) + x)` (M, perf).
      Verified Dec 4 with build/r17 (two-step build r16 -> r17a -> r17; `check compiler/main.fd` clean; leak gate 23/23; midend 114 ok): tests/tooling/fc119-upsert-ir-check.sh all ok with BENCH=1: one HashMap_upsert_slot(_i) call and no call on the hit path for int and str keys, a key with a call not merged, FID_UPSERT_OFF=1 gives the two probes back, same output; knucleotide native 2,391 -> 1,825 ms (one run each, busy machine), same output. test_fc119_upsert passes on run, ccompile and emit.
      knucleotide's hot loop does two probes per element; core has `HashMap_get_or` (core.fd:7099) and `HashMap_insert` (:6203) but no upsert. knucleotide is 6x Rust natively.
      Done when: the pattern compiles to one probe call in the IR dump, and knucleotide native time drops.
      Dec 4 (written, not yet built or run): core.fd has `HashMap_upsert_slot_i(m, k)` (after `HashMap_get_or_i`; through `hm_int_fast_find`) and `HashMap_upsert_slot(m, k)` (string keys; `hm_ctrl_lookup` or `HashMap_find_slot_h`): the address of k's value word when the map holds k and the word can be written in place (not shared, plain word values, no struct keys or values), 0 when k is absent, -1 otherwise. lower.fd `Lowerer_fc119_upsert` (the `Stmt::Expr` arm) lowers `m.insert(k, m.get_or(k, d) <op> x)` and `m.insert(k, x <op> m.get_or(k, d))` (op + - * & | ^; map of i64 values with str/i64/i32/u32/u64 keys; the map a name or a field chain, the same in both calls; key, default and operand only literals, names, fields, and for integers unary/binary operations of those, so no call, index or string concatenation) as one `upsert_slot[_i]` call through the method path (so the `_i` choice is insert's), then `> 0`: load the word, the operation lowered as the statement's own binary expression (its checks), store; `== 0`: `m.insert(k, d <op> x)`; `< 0`: the statement as written. Every backend runs core's HashMap (the C runtime has no HashMap bodies of its own). Switch: `FID_UPSERT_OFF=1` (kill-switches.md, IR cache key in inc.fd). `fid dump-ir` prints no callee names, so the check reads `fid explain <f> --stages <fn>` ("IR after lowering"): tests/tooling/fc119-upsert-ir-check.sh (one upsert call and no call on the hit path for int and str keys, a key with a call not merged, two probes with the switch, same output; `BENCH=1` times knucleotide on `emit` on and off). tests/bootstrap/test_fc119_upsert.fd (int and str keys, + - * | ^, the operand on either side, field and literal keys, a key with a call, a map through `&mut` and in a field, a map shared with a copy, absent keys) prints its expected output with build/r15 on `run` (the old lowering: the output must not change); the two core functions were run directly on `run` and `ccompile`. Left: a two-step build, the test on run, ccompile, emit and --nat (and with FID_UPSERT_OFF=1), the check script, knucleotide native time before/after; `check compiler/main.fd`.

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
- [ ] FC124. Keep one inliner, one forwarder and one induction-variable pass (L, health).
      Two IV strength reductions (`iro_iv` iropt.fd:2550; `ime_strength_reduce` iropt_me.fd:1675, "0 products"), three store-to-load forwarders (`iro_promote` :5777, `ime_forward`, `eg_forward` egraph.fd:1942), two inliners.
      Done when: one of each remains with identical suite verdicts and no `SUITE=game` regression.
- [~] FC127. Emit structured control flow in SPIR-V (M, feature).
      gpu.fd:296-299: no OpSelectionMerge/OpLoopMerge, so Vulkan's validator rejects any kernel with a branch or loop.
      Done when: a kernel with an if and a loop passes `spirv-val --target-env vulkan1.0`. Related: AI87.
      Dec 4 (written, not run): compiler/gpu.fd writes structured SPIR-V: each loop gets its own header with OpLoopMerge and its own continue block (every back edge goes through it), each loop's single exit becomes its merge block, every two-way branch that is not a break or continue gets OpSelectionMerge at its post-dominator inside the loop, merge blocks are split off when one would serve two constructs, and blocks are written in reverse postorder (`gpu_cfg_build`, `gpu_dom`, `gpu_cfg_sel_merge`, `gpu_cfg_structure`). An irreducible flow, a loop with two exits or a break across two loops keeps the old output with the warning "the control flow is not structured". Every `@kernel` is now an entry point. Test: tests/bootstrap/test_fc127_gpu_structured.fd (an if/else, an if in a loop, a loop in a loop with a break), checked by tests/tooling/gpu-spirv-val-check.sh (spirv-val --target-env vulkan1.0 when installed). `fid check compiler/gpu.fd` and of the test pass. Still needed: a fid built from the tree, the check run with spirv-val installed, and the test on `run`; then [x].
- [>] FC129. Replace core's heapsort behind `Vec::sort` (M, perf). → merged into CN27 (cons-roadmap.md), Dec 4 2026; its text is kept there.

## Tools: ark, lsp, debugger, scribe, veil, cparser

- [x] FC131. Resolve `use` in the language server the way the compiler does (M, bug).
      Verified Dec 4 with build/r14 (a two-step build of the tree): scripts/tl/lsp_fc131_136.py all passed; lsp_probe, lsp_tl4_features, lsp_tl4_gaps and lsp_bug_fixes all ok.
      lsp.fd:381 `handle_initialize` ignores rootUri/workspaceFolders; `lsp_workspace_files` (lsp.fd:4245-4340) resolves `use a::b` as `<document dir>/a/b.fd`, so `use compiler::lexer` in compiler/main.fd looks for compiler/compiler/lexer.fd, and ark_modules/ and stdlib/ are never searched.
      Done when: an lsp_probe check gets a definition Location for a `compiler::lexer` function called from compiler/main.fd, for a stdlib function and for a pact function. Related: TL4.

- [x] FC132. Reuse the last checked program across LSP requests (M, perf).
      Verified Dec 4 with build/r16 (two-step build r15 -> r16a -> r16; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23; LSP probes, midend 114 ok, switch-check ok): scripts/tl/lsp_fc132_cache.py on compiler/main.fd: builds 1 with 20 hovers (20 cache hits, 1.02 s for all 20), probe wall 315.1 s (r15) -> 84.2 s; FID_LSP_CACHE=0: one build per hover (~23 s each). lsp_fc131_136, lsp_probe, lsp_tl4_features, lsp_tl4_gaps, lsp_bug_fixes and lsp_fc134_dependents pass.
      completion (lsp.fd:996), hover (:1193) and signatureHelp (:2108) each rebuild the program on unchanged text; `lsp_workspace_files` re-reads up to 500 files per definition/references/rename (:4262-4285).
      Done when: didOpen on compiler/main.fd plus 20 hovers runs one build, not 21, with the wall time recorded before and after. Related: SP19.
      Dec 4 (written, not yet built or run): compiler/lsp.fd keeps, per document URI (8 at most), the text, the default edition, the files the build loaded (`module_file_path_at` from the build's first new record on, plus core.fd; each with its time of last write and size), the program (or the parsed fallback), the errors and the check's time (`LspProgEntry`, `lsp_program_entry`). The diagnostics check (as check_text_errors: CB2 request, or `fid serve` when FID_SERVE names one, then not kept), completion, hover, rename, signatureHelp and codeAction reuse it while the text is the same and no loaded file changed. didChange and didClose drop the document's entry; didSave drops the entries whose build loaded a file of the saved file's name and those of builds with errors. Workspace file texts (`lsp_file_text`: lsp_workspace_files, lsp_import_files, ih_imported_funcs) and directory listings (`lsp_dir_list`) are kept by time of last write and size; didOpen/didSave/didClose forget the listings. Kill switch FID_LSP_CACHE=0 (docs/verification/kill-switches.md); `$/fid/stats` answers builds, cacheHits, fileReads, fileCacheHits, lastDeps. Probe: scripts/tl/lsp_fc132_cache.py <fid> (FAIL unless builds is 1, or 21 with FID_LSP_CACHE=0). Before, with build/r15/fid.exe (no counter; log build/fc132/before-r15.log): didOpen + diagnostics 116.5 s, 20 hovers 198.6 s (hovers 1-6 about 28 s each, each a full build; hovers 7-20 about 2 s each and 11 of them answered null: those builds failed fast and hover fell back to the parse, a separate bug of repeated builds in one process), wall 315.1 s. Still needed: a fid built from the tree, the probe both ways (after numbers), and lsp_fc131_136, lsp_probe, lsp_tl4_features, lsp_tl4_gaps, lsp_bug_fixes, lsp_fc134_dependents passing; then [x].

- [x] FC133. Give LSP diagnostics their severity, code and real range, and publish warnings (M, feature).
      Verified Dec 4 with build/r14 (a two-step build of the tree): scripts/tl/lsp_fc131_136.py all passed (severity 2 unused-import warning, E-code, multi-column range).
      `diagnostics_json` (lsp.fd:680-726) sends severity 1 for everything, no `code`, a one-column range; `check_text_errors_here` (compiler.fd:9745) returns errors only, so lint and `@deprecated` warnings never reach the editor.
      Done when: lsp_probe sees an unused-import warning with severity 2, an error with its E-code, and a range wider than one column. Related: TL2.

- [x] FC135. Make rename resolve the receiver type and reject bad names (M, bug).
      Verified Dec 4 with build/r14 (a two-step build of the tree): scripts/tl/lsp_fc131_136.py all passed (two structs with `fn sum`: renaming one leaves the other; renaming to `fn` is an error).
      `handle_rename` (lsp.fd:1554-1725) matches method names by text, so renaming `Pair.sum` renames every `.sum(`; `new_name` is never validated; no `prepareRename`.
      Done when: with two structs that both have `fn sum`, renaming one leaves the other's calls alone, and renaming to `fn` is an error. Related: TL4, BG325.

- [x] FC136. Show doc comments, local types and the right overload in hover (M, feature).
      Verified Dec 4 with build/r14 (a two-step build of the tree): scripts/tl/lsp_fc131_136.py all passed (hover on a local gives its type, on a documented function its doc text).
      `handle_hover` (lsp.fd:1184-1341) shows the signature only, nothing for locals, the first same-named method regardless of receiver, and labels capabilities "trait" (:1300) though the keyword is `cap`.
      Done when: lsp_probe hovers over a local and over a documented function and gets the type and the doc text. Related: TL4.

- [~] FC137. Run the LSP, debugger and coverage checks in CI (S, test).
      Dec 4: editors.yml runs lsp_tl4_features, lsp_tl4_gaps (inlay hints), lsp_bug_fixes, lsp_fc134_dependents, fid-debug-session-check, test-coverage-check and scribe-annotations-check, each its own step; all 7 pass locally. Left: a CI run, and a deliberate break in handle_inlay_hints turning it red.
      scripts/tl/lsp_tl4_features.py, lsp_tl4_gaps.py, lsp_bug_fixes.py, tests/tooling/fid-debug-session-check.sh and test-coverage-check.sh are in no workflow and neither tier script; only lsp_probe.py runs (editors.yml).
      Done when: a deliberate regression in `handle_inlay_hints` fails a CI job.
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
- [x] FC145. Report the user's own code per file in veil, with `--fail-under` (M, feature).
      Verified Dec 6 with build/batch50/fid-batch3.exe: tests/tooling/fc145-veil-files-check.sh passes all seven assertions; both user modules appear with their own percentages, stdlib/core are absent, and --fail-under 100 exits 1 on partial coverage.
      `vl_cover_module` (veil.fd:572-616) reports every lowered function (mostly core); reports take one source text; no threshold flag.
      Done when: veil of a two-module program lists both files with their own percentages, core absent; `--fail-under 100` exits 1 on partial coverage. Related: CT8, AD1.
      Dec 4 (written, not run): `fid veil --files` (and tools/veil.fd) adds a Per-File Coverage table, one row per file of the program's own (ir_fn_src_file; the stdlib directory, /stdlib/ and /ark_modules/ left out) with its functions and lines, and a total of those files; in HTML the same table before </body>. `--fail-under N` implies --files and exits 1 when the user files' line coverage is under N percent. The default report is unchanged (AD1 parity with src/veil.rs). Still needed: run veil on a two-module program (both files listed, core absent) and `--fail-under 100` on partial coverage (exit 1), add that as a tests/tooling check, then [x].

## Across the compiler

      Dec 4 (written, not run): cparser.fd binds `struct T {..};`, `typedef struct [T] {..} N;` as `@repr(C) pub struct` (cp_struct_body: scalars, pointers as i64, char* as str, structs bound before by value, `float x, y;` as two fields); a bit-field, an array, a nested body or an unknown type leaves the struct out, listed with the reason. Float #defines become `pub const N: f64`, string ones (adjacent literals joined) `pub const N: str`; the other object-like #defines are listed under "#defines not bound" (at most 100). Test: test_fc148_parse_header_structs.fd on at_import/fc148_structs.h (SDL_Point, SDL_FRect, an sqlite3_vfs-like struct, nested and skipped structs). Still needed: run it; parse-header of the real SDL_rect.h and sqlite3.h with `fid check` on the output; a test that compares a field offset with the C compiler's offsetof (ccompile); then [x].
- [x] FC147. Add a Debug Adapter Protocol server (`fid debug --dap`) and register it in VS Code (L, feature).
      Verified Dec 6 with build/batch50/fid-batch3.exe: tests/tooling/fid-dap-check.py drives bare/file --dap, initialize, launch, breakpoints, continue, stackTrace, scopes/variables, evaluate, stepping, output events and lifecycle to the expected line and locals; the interactive debugger session check also passed with batch2.
      `fid debug` reads stdin commands only (debugger.fd:3-6); editors/vscode contributes no debugger.
      Done when: a script drives initialize, launch, setBreakpoints, continue, stackTrace and variables and gets the expected stop line and locals. Related: TL10.
      Dec 4 (written, not run): compiler/debugger.fd has a Debug Adapter Protocol server (`Debugger_run_dap`, `Debugger_dap_stop`), started by `fid debug <file.fd> --dap` or FID_DEBUG_DAP=1. It drives the existing stepping engine for initialize, launch, setBreakpoints (with conditions), configurationDone, threads, stackTrace, scopes (Locals, Arguments), variables, evaluate, continue, next, stepIn, stepOut and disconnect, and sends stopped, output, exited and terminated events. editors/vscode contributes a "fid" debugger whose adapter runs `fid debug <program> --dap` (the .vsix not rebuilt). tests/tooling/fid-dap-check.py drives a session: a conditional breakpoint, stackTrace, an argument, a local after `next`, the exit code. `fid check compiler/debugger.fd` passes. Still needed: run the check and fid-debug-session-check.sh with a fid built from the tree; bare `fid debug --dap` needs a branch in main.fd's `cmd_debug` and `--dap` in cli.fd's `cli_known_flags` and main.fd's `fid_known_flags` (fc69-flag-table-check.sh flags the literal until then); the program's own output reaches stdout outside the protocol framing and is not shown as output events (needs an output hook in interp.fd); then [x].

- [x] FC148. Emit `@repr(C)` structs and float/string macros from parse-header (M, feature).
      Verified Dec 6 with build/batch50/fid-batch3.exe: tests/tooling/fc148-real-headers-check.sh parses real SDL2 SDL_rect.h and SQLite sqlite.h.in, fid check accepts the generated bindings, and the C/Fides field-offset and layout probes agree.
      The output (cparser.fd:2850-2893) has integer consts and functions only; by-value struct functions are skipped (:1943); float and string #defines are dropped without being listed.
      Done when: parse-header of SDL_rect.h and sqlite3.h yields structs `fid check` accepts, and a test checks a field offset against the C compiler. Related: LG15.

- [ ] FC149. Split the giant functions that dominate compile time and review risk (L, health).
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

### Found while fixing the Nov 25 batch (TL2/TL4/TL5, the six bugs) (bugs)

- [~] BG243. **`tests/tooling/dbg_decl_lines_check` fails: an inlined
      function has no DWARF subprogram**, so its declaration line is missing
      from the debug info. Found Nov 25 (TL5). Same cause on pe_ir: `fid emit
      -g` without `--debug` inlines `scale`/`area` in test_pe_dbg_vars.fd,
      so lines 29, 30 and 35 have no `.debug_line` row and a breakpoint
      there is never hit (pe_dbg_vars_check.sh: 10 passed, 1 failed, the
      same with the Nov 25 stage 0, so not new). `--debug -g` passes every
      check (25/25 values through the DWARF, 22/22 through the PDB).
      Confidence: high.
      Dec: `dbg_decl_lines_check.py` passes on a fid built from this
      tree ? 5 targets (x86_64/aarch64/riscv64-linux, aarch64/x86_64-macos)
      x 5 functions, 0 failed, plus the FID_NAT_OFF=declline fallback.
      Still open below: nat_ir/inline2 inline recording, PDB S_INLINESITE.
      Nov 27 evening batch: iropt.fd records inline sites (g_iro_inl_sites);
      pe_ir.fd nops with line rows for folded inlined lines,
      DW_TAG_inlined_subroutine (pe_ir_enc.fd/nat_enc.fd abbrevs 21-22);
      FID_PE_OFF=dbginl; pe_dbg_vars_check.sh extended. Left: nat_ir and
      inline2 do not record inlines; no PDB S_INLINESITE. Not verified: the
      compiler with these changes was not built (stopped; another agent takes
      it over), so compiler-side fixes have not run.
      Nov 29: the pe_ir half verified with the fid built from the tree
      (build/cur/fid.exe): tests/nattools/pe_dbg_vars_check.sh is 18
      passed, 1 failed — the one failure is unrelated (fid run of
      pe_inl_nops_unit.fd trips the interpreter's race check on the
      compiler's own lexer parallel workers). Every debug-info check
      passes: gdb breaks at line 29 of the inlined scale with the
      backtrace showing it inlined in main, llvm-dwarfdump --verify
      accepts the -g build with the inlined call described, the
      abstract subprogram plus DW_TAG_inlined_subroutine per call
      decode, and FID_PE_OFF=dbginl reproduces the pre-fix absence
      of rows exactly. Still left: nat_ir and inline2 do not record
      inlines; no PDB S_INLINESITE.
      Nov 29: inline2 now records its inlined calls as well —
      iropt_me.fd ime_inline_site notes each site (caller, callee,
      call line, the copies' id:line list, what follows) into
      g_iro_inl_sites through iro_inl_note (iro_line_of/iro_inl_note
      are pub now), so both inliners feed the pe_ir debug records.
      Still left: nat_ir records nothing (the machine layer): the
      consumer side is complete (nat_enc.fd g_nat_dbg_inl, abbrevs
      21-22, offsets relative to the function start) and nat_ir does
      iterate lowering with the source IR instruction ids in hand
      (nat_ir.fd ~8791), so a precise port exists: tag mir
      instructions with their inline record when the source id is in
      the copy lists, carry it through selection and the allocator to
      emission, and write the byte ranges as pe_ir does. No PDB
      S_INLINESITE either.
      Nov 30: the nat_ir work for it (ng_inl_setup/ng_inl_load/
      ng_inl_note) failed the race check (E082): ng_inl_decl_line built
      g_ng_decl_map lazily from a worker's generator. The map is now
      built by ng_inl_decl_init on the main thread (from ng_inl_setup),
      and the workers read g_ng_decl_map and g_ng_inl_fndata inside
      `unsafe` with a SAFETY note, as nat_ir's other read-only globals.
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree, `fid 0.8.9+dev`): tests/nattools/dbg_decl_lines_check.py: 5
      targets, 0 failed (the machine layer). tests/nattools/pe_dbg_vars_check.sh:
      19 passed, 1 failed, the `-g` debugger run: `@main_print` (line 55) and
      `@main_sum` (line 60) have no row in .debug_line, are hit 0 times, 0 of
      14 expected values. The Dec 8 release/fid-dev.exe on the same script:
      14 passed, 2 failed (`emit -g` stops in iropt_native). So the pe_ir `-g`
      half fails on the current tree; it passed on Nov 29 (build/cur/fid.exe).
      Left: find what changed (pe_ir.fd, the inliner's line rows), then PDB
      S_INLINESITE.
      Dec 18, the cause (tests/nattools/pe_dbg_vars_check.sh fails one
      check): lines 55 and 60 of test_pe_dbg_vars.fd are copy statements
      (`var shown: i64 = total;`). pe_ir writes a .debug_line row only where
      an instruction of a new source line generated code, and the mid-end's
      `ssa` pass folds those single-use copies away, so no instruction
      carries lines 54, 55 or 60. Not the row logic and not ssa.fd: the
      binaries of Nov 28 (fid-0.8.7-backup.exe) and Dec 1 (fid-cn81.exe) pass
      the check, those of Dec 5 (fid-ci-current.exe, fid-ci-chan-fix.exe)
      fail with the same three lines, so a pass before ssa changed its input
      between the two (a5f5cfe2 is the likely commit). With FID_IROPT_OFF=ssa
      the whole check passes (20 ok). Proposed, not built: under -g `ssa`
      stays off (a g_ime_dbg_build flag main.fd sets), as dalloca already
      does for a named local.
      Dec 18 (a compiler built from HEAD bcb61b2d plus the fix, one
      stage with zig cc: build/goal-triage-1218/patchbuild/fid-dev.exe):
      under -g (or FID_PE_DEBUG) the mid-end's ssa pass stays off
      (iropt_me.fd g_ime_dbg_build, which main.fd sets;
      FID_IROPT_OFF=ssa does the same by hand), so a statement that is
      only a copy keeps the store its .debug_line row needs.
      tests/nattools/pe_dbg_vars_check.sh: 20 passed, 0 failed, the -g
      debugger run included. tests/nattools/dbg_decl_lines_check.py: 5
      targets, 0 failed. Left: what the notes above still name, the
      PDB's inline sites.

## Moved here on Dec 4 2026 from cons-roadmap.md

> These goals kept their IDs and their whole text; cons-roadmap.md keeps a `[>]` line for each.

### Found by the Nov 28 ML batch (AI1, AI11, AI25/26, AI56, AI72-75, AI80/81) (bugs)

- [x] BG507. **A string literal that spans a raw line break did not act as
      `\n` in an imported compiler module.** Found Dec 3 behind BG505:
      Verified Dec 6 with build/batch50/fid-batch5.exe and the batch3 import/cache check: plain, raw and f-string multiline literals in an imported module print the same on run, ccompile, emit and --nat, with both import-cache miss and hit; CRLF input also passes on all four.
      commit 2b0eacaf left `nat_dbg_put_inl` (compiler/nat_enc.fd) with a raw
      newline and a raw tab inside two literals where `"\n"` and `"\t"` had
      been; built into fid, the debug-info note then held one line, not one
      per inlined call (proved on a scratch copy; restoring the escapes fixed
      it). The same pattern was found and turned back into escapes on Dec 3
      at compiler/ast.fd:321, typechecker.fd:16900, compiler.fd:3798 and
      comptime_eval.fd:1272. About 75 other literals in compiler/ and
      stdlib/ still span a raw line break (most since before 2b0eacaf; a
      scan is the scratch script scan_raw.py of this session), and most
      of them only print. Left: find why the line break was not a newline
      there (a CRLF checkout giving `\r\n`, or how imported modules are
      read or cached), then either make a raw line break in a literal
      always mean `\n`, or reject it with a Fix line and convert the rest.
      Dec 4 (written, not yet built or run): the lexer reads a raw CR LF inside a
      plain, raw or f-string literal as one `\n` (lexer.fd
      `read_text_piece`; `read_plain_run` stops before a CR LF), so a CRLF
      checkout no longer gives `\r\n`. Test test_bg507_crlf_literal.fd
      (saved with CRLF). Left: run it on 4 backends; nat_enc.fd is an LF
      file, so its lost newline is not explained by CR LF yet.

- [x] BG508. **A method of a Slice whose type was inferred panics on `fid run`**
      (S, bug). Verified Dec 6 with build/batch50/fid-batch5.exe: the repro prints 3 and 2 on run, ccompile, emit and --nat. Monomorphization now infers direct generic result types, carries refined let types through later expressions and collects specializations in that same sequential context. Seven broader generic/Slice tests plus test_ev12_slice_after_use also pass on all four; test_ev12_slices now passes after correcting its tail-length expectation from 3 to 2.
      Found Dec 4 by CN91's slice test: with `val s =
      slice_of(&v, 0, 3);`, `s.len()` works but `s.sub(1, 3)` stops with
      "Panic: Arithmetic error (void, int) at stdlib/slice.fd:25 in
      slice_bounds_check" (reproduced with build/r11/fid.exe); with the
      type written, `val s: i64[:] = ...`, every method works, so the
      inferred type reaches the method call without its element type or
      as void. Repro: tests/verify/bg508_slice_infer_method.fd (Expected
      output 3, 2). test_cn91_slice.fd uses the written type until this
      is fixed. Done when: the repro prints 3 and 2 on run, ccompile,
      emit and --nat.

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
      Left: the merged program is scanned per typecheck pass (the fixpoint
      is recomputed for a strict program's modules, the largest scan kept
      for the chains); a call through a function value carries no bits
      (the effects system knows them — wiring the two is CN48b);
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
- [ ] CN52. Threads share only what is `@send`; locks are typed (M).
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
      unchecked" against memory-model.md: one of the two is stale. Lowering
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
      checked. Still open here: typed locks (the check still reads
      callee-name suffixes, not types, and cannot tell whether the lock
      taken is the one guarding the global) and the BG256 decision. BG256 analysis, for the decision:
      captures in Fides are by value, so a closure reaching a thread is
      exactly as safe as its captures are deep copies — but the type of a
      function value does not say whether it captures anything, so a
      sound @send for closures needs capture-aware types or a creation-
      time mark; a capture-less function value is a bare code pointer and
      inherently shareable. The cheap honest rule is today's (no function
      values across threads) until capture-ness is typed; the useful one
      is marking capture-less values at creation, since higher-order
      parallel APIs stay sequential otherwise.
- [ ] CN54. What leaks today is freed, and the leak gate covers it (M).
      Finishes BG203, BG204, BG228, BG230, BG369, BG384, BG431.
      Today: BG369, BG384 and BG431 are partial leak fixes (arrays copied
      into a tuple or a struct, an escaping closure); four more BG entries
      are partly done. The leak gate has 11 programs. status.md: "Memory
      leaks by design where ownership is not proven". The release
      roadmap's "peak memory, 30M temporary strings" (target 50 MB, 2.3 GB
      on Nov 2) was never re-measured.
      Done when: the seven BG entries close in a built compiler;
      `scripts/leak-check.sh` has at least 50 programs including those
      cases and prints "every block was freed" for each; the
      30M-temporary-strings measurement is in benchmarks.md against the
      50 MB target, or the target is revised with the reason.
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
- [ ] CN87. The playground runs `fid` (M).
      Today: fid-lang.org/playground says it runs "the real fidesc
      compiler, compiled to WebAssembly": the frozen Rust compiler, which
      has no generics, no `cap`, none of `fid`'s annotation rules and none
      of the November fixes. TL8 is marked done with that state. The
      README sends a newcomer there ("Nothing to install").
      Done when: the playground builds the visitor's program with the
      self-hosted `fid` compiled to WebAssembly, so every conformance
      program gives the same output in the browser as `fid run`; the page
      names the commit it runs; a headless-browser check in `pages.yml`
      builds hello and compares the output.
- [ ] CN89. The formatter and the linter are clean on the tree (M).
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

### I. Standard library and interpreter (CN91–CN95) (cons)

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
- [ ] CN92. `fid run` runs every suite program (M). Finishes BG229.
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
- [ ] CN93. The interpreter is ten times faster (L).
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

## Found by the Dec 18 pass on the small roadmap goals

While closing small goals with a compiler built from the working tree
(build/wide12, 10:24). The reproducer is in the entry.

- [ ] BG510. `FID_IROPT_ON=switch` miscompiles
  tests/bootstrap/test_midend_inline2_limits.fd (S, wrong result).
  With only that mid-end pass on, `fid emit` of the test prints `23`
  where line 4 of its expected output is `2048`; with the pass off the
  test passes. The same on the 13:08 build of the working tree
  (build/goal-vec-native/fid-final-opt.exe) and on a build of HEAD
  bcb61b2d. Found Dec 18 by the emit lane of the suite, in the attempt
  to close FC123; the pass stays opt-in. Repro:
  `FID_IROPT_ON=switch python scripts/verify/expect.py --fid <fid>
  --backends emit tests/bootstrap/test_midend_inline2_limits.fd`.
- [ ] BG511. `FID_IROPT_ON=simplify` miscompiles
  tests/bootstrap/test_ssa_exit_bound.fd (S, wrong result). With only
  that pass on, `fid emit` of the test prints a garbage word where line
  5 of its expected output is `4 0` (after a loop); with the pass off
  it passes. The same on the 13:08 build and on a build of HEAD
  bcb61b2d. Found Dec 18 by the emit lane of the suite (FC123). Repro:
  `FID_IROPT_ON=simplify python scripts/verify/expect.py --fid <fid>
  --backends emit tests/bootstrap/test_ssa_exit_bound.fd`.
- [ ] BG512. ipcp and switch on together miscompile two tests that
  each leaves right (M, wrong result). With branchfold, simplify,
  rotate, switch, ivsr and ipcp all on, `fid emit` of
  tests/bootstrap/test_machine_rvc.fd prints `zero` where line 7
  expects `other`, and of test_std_haptics.fd `11 ms amp 102` where
  line 13 expects `12 ms amp 179`; with only ipcp on, only switch on,
  or all six but either of the two, both pass. Measured Dec 18 on a
  build of HEAD bcb61b2d with the six on by default. Repro:
  `FID_IROPT_ON=ipcp,switch python scripts/verify/expect.py --fid <fid>
  --backends emit tests/bootstrap/test_machine_rvc.fd
  tests/bootstrap/test_std_haptics.fd`.
- [ ] BG513. A string literal that spells a function's name is
  written without its header in the C path (S, wrong result
  possible). `emit_string_consts` (compiler/codegen_c.fd) keeps
  string literals and function references (ConstFnRef) in one
  table keyed by text. A literal is written as a struct with
  [P_STR_STATIC_C][length] before its bytes, a function name as a
  plain `static const char _strN[]`. When both have the same text,
  the one emitted second reuses the first: in
  tests/bootstrap/test_std_grpc.fd `_str59` is "sum" as a
  function name, and the literal "sum" takes the plain array, so
  `p_str_length` reads the header 16 bytes in front of a global.
  ASan in the nightly run 50257846974 (Dec 18):
  global-buffer-overflow in p_str_hdr_len from Str_concat_into,
  p_round_user. Without ASan the read lands in the neighbouring
  global and the length comes from the fallback; a header that
  happens to lie there would be believed. Found Dec 18 reading
  the sanitizer shard's report for VF14. Repro: `fid dump-c
  tests/bootstrap/test_std_grpc.fd | grep -n '_str59'` shows the
  plain array and its two uses as a `str`.
- [ ] BG514. A comparison of two integer literals is typed by the
  narrower one (S, wrong rejection). `fn main() { if 87 > 214 {
  println(1); } }` does not compile: error[E079], "the literal
  does not fit in i8" (`if 200 > 100000`: i16), while `87 > 100`
  and `87 + 214` do. reference.md 3.4 says a literal without a
  context takes the smallest type that holds it, and that an
  expression of only literals is an i64; for a comparison the
  compiler applies the first. Found Dec 18 by
  tests/tools/fuzz_nightly/check.sh (seed 8 of its `kept` run:
  the generator's model prints 15822, the compiler refuses the
  program), the same on release/fid.exe (0.8.8) and two builds
  of Dec 18. Repro: the line above under `fid check`. Left: the
  rule first (i64 for a comparison of two literals, as for `+`),
  then the comparison's typing in the type checker.
- [ ] BG515. A file read into bytes costs one word per byte in a
  vector that doubles (M, slow and large). `fs_read_bytes`
  gives a `Vec<i64>` with one element per byte: 8 bytes for
  each byte of the file, in a vector whose capacity is the
  next power of two. Measured Dec 18
  (tests/ml/parquet-load.sh, bench/peakmem.py) on a
  100,036,571-byte Parquet file: reading it and nothing else
  peaks at 1,608.4 MiB on ccompile and 1,545.6 MiB on emit
  (1,024 MiB for the final capacity, and the half-size buffer
  it grew from), and the load of its columns peaks at the
  same. compiler/main.fd (527,425 bytes) is read into 8 MiB.
  The C runtime's `p_file_read_bytes` also read one byte at
  a time (`fgetc`, then `p_vec_push`: a lock and a call per
  byte): 1,246 ms, against 619 on emit, whose runtimes read
  64 KB blocks. pyarrow reads the file in 1,061 ms with
  849.2 MiB. Dec 18: the time half is written (64 KB blocks
  in the C runtime, as `p_file_read_at` reads; with the
  build of build/goal-triage-1218, not yet run). Left: the
  memory half, a way to size a Vec before filling it (core
  has no `Vec_reserve`, and the C runtime's `__p_vec_grow`
  owns the layout) or a byte buffer for the readers; then
  the time and the peak in a test.
- [ ] BG516. A panic inside a chain of one-line functions is placed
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
  Left: the walk from a cold block (start at the row of the code the
  panicking function was inlined from), then the check in a gate.
- [ ] BG517. The C liveness leaves out a function that the generator's
  own body calls (M, the C does not build). With FID_C_IROPT=1,
  tests/bootstrap/test_midend_memo.fd does not compile: "call to
  undeclared function 'rg_vec_fit'" (the same on fid-1308 and on
  fid-patch/fid-29.exe). fast_core_vec_body writes the bodies of
  Vec_push and Vec_set itself and names rg_vec_fit in them; iropt
  inlines rg_vec_fit into Vec_push, no IR call reaches it any more,
  and cg_live_graph, which follows IR calls, leaves its definition
  out of the C. FID_C_PRUNE=0 builds, and so does
  FID_IROPT_OFF=inline2. Found Dec 18 with the 116-program sample of
  the OM21 note. Written the same day, with the build of
  build/goal-triage-1218 (not yet run): cg_live_graph adds the
  callees of the bodies fast_core_vec_body writes (Vec_push, Vec_set,
  Vec_pop and Vec_filled_typed: cg_fast_body_callees). Left: that
  build and its run; the same names among deadf's roots if a program
  loses one there; a check that keeps the table whole.

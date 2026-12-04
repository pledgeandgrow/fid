# Compiler roadmap: 150 goals from the Dec 1 review of compiler/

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

- [x] FC1. Find and fix the native miscompile behind wrong SHA and HMAC results (known-bugs 2g.118) (M, bug).
      Done Dec 2: the cause was ssa.fd ssa_materialize (the native-only SSA round trip re-loaded a phi's slot after the loop tail had overwritten it, in loops that rotate variables as SHA's round does), fixed by 0dcfe61a (Nov 24); every compiler from Nov 27 on is right. Test test_fc1_sha256_native on run, ccompile, emit, --nat, x86_64-linux, aarch64-linux, riscv64-linux.
      known-bugs.md:1469 (2g.118) is open: `crypto_sha256_hex_str("abc")` gives `0e55ec8a…` on emit and `--nat` but the right `ba7816bf…` on run and ccompile; sha1, hmac, prf, hpke, dsp, apriltag and geolocation tests are wrong natively too, with or without the optimizer. It has no roadmap id.
      Done when: test_std_cookie, test_std_dtls, test_std_hpke and a new test_sha256_native print the run output on emit, `--nat`, x86_64-linux and aarch64-linux.
- [x] FC2. Pass records to and from C callbacks correctly on the native backends (known-bugs 2g.120) (M, bug).
      Done Dec 2: rl25_abi_lanes_check passes its record lanes (8 pass, 2 skipped where no target glibc exists); the BG248 change fixed it. Left: a callback that returns a struct still gets no adapter in ng_cbx_sig (no libc function takes one).
      test_verify_abi_c_records returns `1:10 1:10…` on `--nat` and x86_64-linux; `ng_cbx_sig` (nat_ir.fd:797) gives struct-returning callbacks no adapter.
      Done when: rl25_abi_lanes_check's record lanes pass on `--nat` and x86_64-linux (and AArch64/RISC-V where glibc is available). Related: RL25.
- [ ] FC3. Give each failure of the Dec 1 `--nat` Windows lane a bug entry, then fix them (M, bug).
      bugs-roadmap.md:9976-9977: after BG499 the lane gave 8 failures and 2 programs that did not build, none with a BG entry, while the roadmap says 0 open.
      Done when: the `--nat` lane builds every program and every remaining failure has a BG id. Related: CN4, CN16.
- [x] FC4. Stop dataflow fixpoints from stopping silently after 1000 rounds (S, bug).
      Fixed Dec 2: the 1000-round caps are gone from mi_liveness and nat_ir's liveness and ng_ra7_info fixpoints (monotone dataflow); the split checker's must-analysis already reports when it does not settle.
      `while changed && rounds < 1000` in mir.fd:533 (`mi_liveness`) and nat_ir.fd:14712, 14772 (`ng_ra7_info`, behind the default argument-register hints), 8964 and 18615 return unconverged liveness without a word.
      Done when: no `rounds < 1000` remains, or each cap is an internal compiler error naming the function; a deep-loop-nest unit test allocates correctly under FID_VERIFY=1.
- [x] FC5. Reset all image-scoped state at the start of each `nat_generate_image1` (M, bug).
      Fixed Dec 2: ng_image_reset() at the start of nat_generate_image1 clears the image-scoped globals (inlining records, label map, debug, secrets, callbacks, asm errors, parallel state); g_nc_*/g_nl_* carry state across attempts on purpose.
      The cache retry (nat_ir.fd:34849), the relink retry (:35248) and `fid serve` generate several images per process; `g_ng_label_block` (:38962-38972), `g_ng_decl_map` (:22580) and `g_ng_inl_index` (:22603) are never cleared, so a retry can read the previous attempt's label map; 2g.82 is still partly open.
      Done when: a forced retry and a `fid serve` rebuild are byte-identical to a fresh emit, with and without --debug and --profile-use. Related: SP20.
- [ ] FC6. Give x86-64 a caller-saved register pool (r10, r11) on the machine layer (L, perf).
      nat_ir.fd:449-470 allocates only rbx and r12-r15 on x86-64; rax, rcx, rdx, r8, r10, r11 are generator temporaries, so IPRA gains nothing there, while pe_ir (to be retired) already uses r10/r11 and xmm2-7.
      Done when: machine_* checks pass under FID_VERIFY=1 on x86_64-linux and `--nat`, and `--stats` spills and reloads drop on the benchmark set, fib and the CN24 loops measured. Related: RA3, CN22, CN24, MI17.
- [ ] FC7. Make indirect-call clobber masks (WP5) take effect for closures (M, perf).
      Every MO_CALLR comes from CallPtr loading the closure's word 0 (nat_ir.fd:32362-32363), which `ng_trace_label` (:13018) cannot follow, so every closure call takes the full mask although WP5 is marked done.
      Done when: `--stats` reports narrowed masks on closure calls in a closure-heavy test and FID_VERIFY=1 passes. Related: WP5.
- [ ] FC8. Run MIR passes and allocation in parallel by default, with the function cache (L, perf).
      `ng_par_on` (nat_ir.fd:24768) is off unless FID_NAT_PAR is set, and always off with the (default) function cache; ~15 MIR passes and allocation run serially (:25656-25760); the allocator writes module globals (`g_ng_live_err` :13160, `g_ng_split_*` :16758-16776).
      Done when: native-code time of `fid emit compiler/main.fd --target x86_64-linux` drops by a measured factor on 4+ threads, with identical images for 1 and N threads, cache on and off. Related: SP5, SP12, CN37.
- [x] FC9. Cut nat_ir's dependence on pe_ir_stubs.fd (S, health).
      Done Dec 4: the asm! encoder moved to compiler/asm_x86.fd, prim_interface_names/g_pe_checked_alloc/pe_persist_* to checks.fd; nat_ir.fd and wasm.fd no longer import pe_ir_stubs. Verified Dec 4 with a compiler built from the tree (build/r5): `check compiler/main.fd` clean, enc-oracle 1,249 forms 0 mismatches.
      nat_ir.fd:29 imports the 10,904-line pe_ir_stubs for `prim_interface_names`, `pe_asm_privileged`, `pe_asm_encode` and `g_pe_checked_alloc` (:296) only.
      Done when: nat_ir.fd has no `use compiler::pe_ir_stubs`, and `check compiler/main.fd` and enc-oracle pass. Related: MI17.
- [ ] FC10. Delete nat_ir's direct (non-MIR) path and `ng_regalloc` (M, health).
      `FID_NAT_OFF=mir` still runs the 459-line `ng_regalloc` (:8768) and `!mir_on` branches (:32644, :35093, :41110) on AArch64 and RISC-V; it does not depend on pe_ir.
      Done when: no NG_REGALLOC or `ng_on("mir")` remains and pass-matrix.sh and cross-test NATIVE=1 pass on aarch64 and riscv64. Related: MI17.
- [x] FC11. Check the `--nat` Windows import table against win.fd's PE_W_* constants (S, test).
      Done Dec 4: tests/nattools/fc11_win_imports_check.py (83 imports = 83 PE_W_* constants, each index names its function; 85 ok); swapping WriteFile/ReadFile or sendto/recvfrom, or a duplicate constant, fails it. In ci.yml (gates); not yet run in CI.
      `ng_win_imports` (nat_ir.fd:38405-38520) lists 85 entries by hand whose index must equal win.fd's 83 `PE_W_*` constants; nothing compares them, and BG499 reached a release this way.
      Done when: a CI check passes and fails when one entry is reordered.
- [ ] FC12. Add a thumbv7m-linux suite lane under qemu-arm (M, test).
      Only test_thumb_core.fd (23 checks) and thumb_check.sh exercise nat_thumb's 3,213 lines; cross-test.sh has no thumb target.
      Done when: cross-test.sh thumbv7m-linux reports pass/skip/fail with a documented skip list and every failure triaged. Related: PL5.
- [ ] FC13. Give Cortex-M floats, and make `--cpu cortex-m4/m7` mean something (L, feature).
      `nat_cpu_check` (nat_ir.fd ~34573) accepts cortex-m4/m7 but nat_thumb never reads `g_nat_cpu`; every float operation is a `th_unsupported` panic (nat_thumb.fd:864, 994, 1477, 1533-1537, 1579).
      Done when: a float test prints the run output under qemu-arm on both thumb targets, and `--cpu cortex-m4` changes the code (VFP), or FPU cores are rejected. Related: PL5.
- [~] FC14. Make `reach_keep_set` a worklist instead of a rescan per round (S, perf).
      Dec 4: reach_keep_set indexes the definitions once and handles each new name once (g_rc_new). Verified Dec 4 with a compiler built from the tree (build/r5): the kept set is identical (FID_REACH_ANN_ALL=1: 12,413 functions on compiler/main.fd, 1,186 on hello+crypto, as r4). Left: reach time is inside `lower` and was not shown lower (26.2 s vs 21.2 s on a loaded machine); needs a separate reach timer and a quiet run.
      reach.fd:96-143 rescans every function and impl method each round, building "fn:"/"impl:" key strings; it runs on the C path too since CD3 (compiler.fd:9435-9442).
      Done when: the kept set is identical on the suite and reach time on compiler/main.fd is measured lower.
- [~] FC15. Root only entry-like annotations in reach (S, perf).
      Dec 4: rc_root roots only entry-like annotations (property annotations listed in rc_property_annotation; FID_REACH_ANN_ALL=1 restores the old rule). Verified Dec 4 with a compiler built from the tree (build/r5): hello+crypto still lowers 1,186 functions, x25519+ed25519 1,262 -> 1,260. Finding: an unused function with no annotation at all is lowered too (a 3-line program with one: 1,163 vs 1,162), and every function of an imported module is lowered (crypto+sha256 add all 24); pe88 drops them after lowering. So annotations were not what kept them: the next step is finding why reach keeps unreferenced functions.
      `rc_root` (reach.fd:150-152) keeps any annotated function: 255 @wrapping, 64 @declassify, 35 @constant_time … stdlib functions are lowered whether called or not.
      Done when: hello plus `use crypto` lowers measurably fewer functions, and the suite and conformance pass on emit and ccompile. Related: OM13.
- [x] FC16. Confirm identical-function folding with an exact compare (S, bug).
      Fixed Dec 2: a fold needs an exact MIR match (ng_mir_canon/ng_mir_same), serial and parallel paths; FID_NAT_ON=foldcollide forces collisions (tests/nattools/fc16_fold_collide_check.sh). Left: a fold onto a function replayed from the function cache still trusts the hash.
      `ng_mir_key` (nat_ir.fd:23259-23318) reduces a function to two 64-bit hashes plus sizes, and `ng_mir_finish` (:25894-25897) folds on a key match without comparing the MIR; a collision would swap function bodies.
      Done when: a forced-collision unit test does not fold different functions and the suite's fold counts are unchanged.
- [ ] FC17. Run the machine-layer gate scripts in CI (M, test).
      tests/nattools has 105 gate scripts; only 8 are named by a workflow or script, so the allocator, splitting, argument-register and relink gates run by hand.
      Done when: a (nightly) workflow job runs every Linux-hostable gate, prints skips, and fails on any failure. Related: RL7, RL16.

## Lowering and the IR (lower, ir, ssa, irverify, ir_ser)

- [x] FC18. Drop the old value in `*p = v` through `&mut S` (M, bug).
      Fixed Dec 2: the root cause was match bindings that own nothing being read after their arm replaced the scrutinee; such bindings are now owned copies, and `*p = v` drops the old value of struct and enum places. Tests tests/leaks/deref_assign_enum, test_fc18_binding_after_replace.
      `Stmt::DerefAssign` (lower.fd:15000-15046) stores a new owning struct without dropping the old one; the comment at :15039 says "it leaks" (a compiler built with the drop crashed in `aggressive_comptime_expr`), while :15020 claims the old value is dropped.
      Done when: `fn set(p: &mut S) { *p = S{ s: f"x{1}", v: Vec::new() }; }` called twice under `fid run --leaks` frees every block, the program joins tests/leaks, and `check compiler/main.fd` stays clean. Related: CN54.
- [x] FC19. Make `@zeroize` wipe struct and fixed-array locals (S, bug).
      Fixed Dec 2: a struct or array local is wiped (sized through the module); one that owns heap fields is refused (the wipe runs before the drops). Tests test_fc19_zeroize_struct, test_fc19_zeroize_owning_struct_fail.
      lower.fd:12897 and :14258 register a zeroize local only if `ir_type_size(ty) > 0`, and `ir_type_size` is 0 for `IrType::Struct` (ir.fd:256), so `@zeroize var k: Key` is never wiped, silently; every zeroize test uses scalars or Vecs.
      Done when: a new test_zeroize_struct.fd (a struct and `[S; 2]`) shows the bytes zeroed after the scope on run, ccompile, emit and `--nat`, and an unknown-size `@zeroize` is an error.
- [x] FC20. Size arrays of structs correctly, and make `ir_type_size` of a struct an internal error (S, bug).
      Fixed Dec 2: IrModule_type_size learned Array; the C generator sizes arrays of structs through the module (cg_type_size); an inline struct element is read by its address, not loaded (that crashed `a[i].x` on C and native). Test test_fc20_array_of_struct_result on run, ccompile and emit.
      The sret block of an array result is `p_malloc(ir_type_size(ret_ty))` (lower.fd:5277, :20469): 0 bytes for `[P; 3]` with P a struct, into which the callee writes 3 structs; `IrModule_type_size` has no Array case; no test returns an array of structs.
      Done when: `fn mk() -> [P; 3]` returns the right values on all four backends under `--checked-alloc`, and no aggregate reaches the plain `ir_type_size`.
- [x] FC21. One registry of build-affecting environment variables, used by the build stamp and the IR-cache salt (S, bug).
      Fixed Dec 2: inc_build_env_names() (63 names) feeds the build stamp and the IR-cache salt; tests/tooling/fc21-env-registry-check.sh fails on an unregistered FID*/FIDES* read (132 variables classified).
      Lowering reads FID_OWN_MOVE_OFF (lower.fd:5418), FID_RC_SLOTS_OFF (:35528), FID_EV6_STATIC (:10679), FID_REGION_ARENA (:13317) and ir.fd:5402 FID_SWITCH; `inc_key_env` (inc.fd:507-527) also lacks FID_VERIFY (2g.15), FID_RULES_ON, FID_NAT_ON, FID_LIBFACTS, FIDES_COW_CHECK, FIDES_CFLAGS (in the artifact key, main.fd:6297, not the stamp) and FID_CT_FALLBACK; `irc_salt` (ir_ser.fd:1329) has none. The compiler reads 85 `FID*` variables, so stamp and cache hits replay output built under other switches.
      Done when: changing each variable between two `emit -o` runs rebuilds and misses FID_IRCACHE (a second emit with FID_VERIFY=1 runs the verifier), and a check fails when a new `env_or_empty("FID_…")` is missing from the registry.
- [x] FC22. Give lowering's direct runtime calls their real effects (S, bug).
      Fixed Dec 2: every direct runtime call goes through lw_rt_call with real effects (Read, Alloc, Write, IO); none keeps an empty set except the pure bit casts. Test test_fc22_spawn_twice.
      78 `Inst::Call("<name>", …, EffectSet_new())` sites, including `p_thread_spawn` (:11139), `p_future_poll`, the executor calls (:15744-15763), `p_chan_try_recv` (:13209), `p_vec_get` (:22876) and `Vec_set`; `inst_effects` (ir.fd:1877) passes the empty set to iropt, rules and tv, so a spawning function looks pure.
      Done when: no such call has an empty effect set, and two calls of `start() { spawn work(); }` both survive `purecse` on aarch64 and x86_64.
- [ ] FC23. One IR verifier that checks types and terminators too (M, test).
      `ir_verify` (irverify.fd:41-169) checks membership, def-before-use, dominance and targets; terminator rules live in a second verifier, `IrModule_verify` (ir.fd:4302), reached only by `fid verify`; neither checks operand types. ME4 is marked done for "types, dominance, terminators, block parameters".
      Done when: FID_VERIFY=1 rejects a missing terminator, an instruction after one, a Store type mismatch and a wrong call arity, and the `--nat` suite under FID_VERIFY=1 matches the run without it. Related: ME4.
- [ ] FC24. Verify the IR on the C path, after each pass, and after switch forming (M, test).
      `ir_verify` runs only on the native paths (main.fd:7787, :9458-9490, :9766-9785, :10751); never for ccompile, dump-c or run, never after individual iropt passes or `IrFunction_form_switches`/`without_switches` (ir.fd:5653).
      Done when: `FID_VERIFY=each` names the pass of an injected bad rewrite, and the ccompile lane runs with FID_VERIFY=1 in suite-all.yml. Related: ME4.
- [x] FC25. Negative tests that prove the IR verifier catches each error class (S, test).
      Done Dec 4: tests/selfhost/test_irverify.fd, 11 error classes each caught with exactly one message (dropped def, swapped blocks, missing jump/branch/switch target, duplicate switch key, key/target count, undominated use, use before def, value in two blocks, non-instruction id); missing terminator, instruction after a terminator, Store type and call arity are asserted silent (FC23). Verified Dec 4 with a compiler built from the tree (build/r5): 19 ok on run; 19 ok on C and emit with build/r4.
      No test builds broken IR; the Switch rules (irverify.fd:120-137) never fire in a test.
      Done when: tests/selfhost/test_irverify.fd mutates valid functions (dropped def, swapped blocks, bad target, duplicate switch key, undominated use) and gets exactly one message for each, on run and C.
- [ ] FC26. Lower from the type checker's expression types instead of re-inferring them (L, health).
      `Lowerer_infer_expr_type` (421 lines) and `Lowerer_infer_expr_ast_type` (394) re-infer types, falling back to I64 (lower.fd:2768-2782; `Expr::Index` treats any I64 as a Vec, :17865, :22828); this caused bugs-roadmap entries at :1745, :3670, :3703, :9798 and the dyn-call leak (:16254).
      Done when: both functions are gone, the fixpoint and conformance hold, and the leak gate passes.
- [ ] FC27. Close the leaks lowering documents as deliberate (M, bug).
      lower.fd:16254-16257 (a dyn call's struct result), :21491-21496 (an untyped Result at a region exit keeps its regions forever), :24118-24121 (a future awaited twice).
      Done when: three new tests/leaks programs covering them free every block. Related: CN54.
- [ ] FC28. Reject or implement i128/u128 instead of narrowing them to 64 bits (M, bug).
      `lower_type` maps I128 to I64 and U128 to U64 (ir.fd:2966, :2981), known-bugs 2c.10, while reference.md:544-545 lists both without caveat.
      Done when: `val x: u128 = 1 << 100; println(x >> 99);` prints 2 or is rejected with a coded error on every backend, and reference.md says which.
- [x] FC29. Handle `Inst::Switch` in ssa.fd, or refuse functions that contain one (S, bug).
      Fixed Dec 2: ssa_has_unhandled refuses a function with a Switch. Test test_fc29_ssa_switch.
      `ssa_remap` (:276-355) leaves a Switch's scrutinee unrenamed and `ssa_is_jump` (:160) would place phi stores after it; latent until switches form before the mid-end (`LOWER_SWITCH`, lower.fd:5400; ME28 note ir.fd:5384-5392).
      Done when: with `LOWER_SWITCH = true`, a 5-arm match on a loop variable gives the same output with ssa on and off, clean under FID_VERIFY=1 and --validate. Related: ME28.
- [x] FC30. Make `IrModule_get_function` check the name it finds (S, bug).
      Fixed Dec 2: IrModule_get_function goes through IrModule_fn_pos. Test test_fc30_get_function_checks_name.
      ir.fd:2863-2878 returns `functions[at-1]` without comparing names, and its index never catches up once a name is duplicated; `IrModule_fn_pos` already does it right (ir.md fix #1 since Nov 9).
      Done when: a unit test that replaces `functions` without clearing the index still gets the right function, and self dump-c is byte-identical.
- [ ] FC31. One table of runtime builtins: signature, effects and backend names (M, health).
      `Lowerer_register_runtime` is 426 lines of `add_extern` calls with 7 names registered twice (p_clock_now :4030/:4138, p_intern_str, p_region_word, …); `IrModule_add_extern` does not dedupe; `runtime_effects` (lower.fd:580) is a separate 291-line chain of string compares.
      Done when: no builtin is registered twice, effects come from the table, and test_vec_builtins and test_bg493 pass.
- [x] FC32. Delete the ownership-off paths in lower.fd (S, health).
      Fixed Dec 3: about 1,340 lines of ownership-off code deleted from lower.fd (the auto-drop passes and helpers, Lowerer_emit_struct_share, the copy-on-write leftovers, LOWER_SWITCH, LOWER_ARG_SHARE); `check compiler/main.fd` clean. Verified Dec 3 with a compiler built from the tree (build/r4, 23:27): leak gate and conformance unchanged.
      `LOWER_RC` is const true (:30526), so `lw_auto_drop_vecs/strs` and ~1,000 lines of helpers (:6035-7470) never run; `Lowerer_emit_struct_share` (:2664) only calls itself; `LOWER_ARG_SHARE` (:18187) and `LOWER_SWITCH` are fixed false.
      Done when: lower.fd shrinks by about 1,000 lines with byte-identical self-compile C.
- [ ] FC33. Make lowering re-entrant so functions can be lowered in parallel (L, perf).
      About 55 `g_lw_*` globals are written while lowering (:8639-9410, :7553-7566, :24954-24981, …) plus `g_irc_*` in ir_ser.fd; lowering is the biggest front-end phase (11.8 of 43.5 s of self dump-c) and the only one SP9 does not parallelize.
      Done when: no `g_lw_` global is written during `Lowerer_lower_func`, and FID_PAR=4 lowering gives byte-identical C. Related: CS5, SP9.
- [x] FC34. Import compiler::checks, not compiler::pe_ir, in lower.fd (S, health).
      Fixed Mar 12: lower.fd no longer imports pe_ir. It no longer uses `peir_inst_operands`, so no replacement compiler::checks import was needed. Verified with build/fc-optimize/fid-current10.exe: `check compiler/main.fd` no errors; tests/selfhost/test_codegen_c.fd still prints `codegen_c basic OK`. Its generated C was byte-identical (19,547,686 bytes both ways): that test does not import lower, so the old shrink half of the criterion was stale; AGENTS.md #17's size regression was codegen_c's own former pe_ir import.
      lower.fd:27 imported pe_ir only for `peir_inst_operands`, defined in checks.fd:2368; AGENTS.md #17 records that the same import doubled codegen_c's C.
      Done when: lower.fd has no pe_ir import and test_codegen_c's output is unchanged.
- [ ] FC35. Register `spawn` inside `spawn scope` with the scope's executor (M, feature).
      `p_executor_spawn` is declared (lower.fd:4172) but never emitted; spawns in a scope still emit `p_thread_spawn` (:11139), and the join scans slots from the executor's start (codegen_c.fd:17293), catching tasks spawned by other threads.
      Done when: a test where another thread spawns during an open scope shows the scope joins only its own tasks, on C and the interpreter.
- [x] FC36. Turn silent placeholder lowerings into internal errors (S, bug).
      Fixed Dec 2: both arms report error[E999] internal compiler error with the line (Lowerer_internal_error). Test test_fc36_comptime_reflect_no_ice.
      `Expr::ComptimeReflect` lowers to `ConstInt(0)` (lower.fd:24302-24304) and `Lowerer_lower_expr` ends in a catch-all `ConstInt(0)` (:24340).
      Done when: reaching either arm is a coded internal-compiler-error with the source line, and the suite is unchanged.

## The checkers (typechecker, borrowck, escape, secrecy, cowcheck, lockcheck, mono, checks)

Probes: a small program run with the release `fid.exe` (Nov 30); "accepted" means it compiled.

- [x] FC37. Reject arithmetic on `str` outside the runtime layer (known-bugs 2g.75) (S, bug).
      Fixed Dec 2: arithmetic with a str operand is E079 with a Fix line outside the runtime layer and compiler modules. Tests test_fc37_*.
      typechecker.fd:25293-25304 ("Treat str as i64 for arithmetic") applies in every module: `val k = "n = " + 5;` compiles and panics at run time with "a str without a string header"; `"abc" * 2` is accepted. reference §4.2 allows `+` only on two strs.
      Done when: the probe is rejected with a code and a Fix line (`int_to_str(n)` or an f-string), with conformance tests for `+`, `*` and `-`, and the compiler and stdlib still check clean.
- [x] FC38. Make `[T; N]` compatible only with arrays (S, bug).
      Fixed Dec 2: ArrayConst matches only arrays of a compatible element type; an undeclared length is an error. Tests test_fc38_*. Struct field types are not checked yet.
      `types_compatible` (typechecker.fd:18459-18472) accepts `Type::ArrayConst` against anything: `val x: [i64; N] = "hello";` with N never declared compiles and runs.
      Done when: the probe is rejected (an undeclared N too), with conformance tests, and the const-generic tests pass.
- [x] FC39. Require a total value-producing `match` on integers and strings (S, bug).
      Fixed Dec 2 at run time: a value match on an integer, string or range with no arm for the value panics "no arm matched" (it gave garbage); no compile-time rejection, so existing code is unaffected. Test test_fc39_match_value_no_arm.
      `TypeChecker_check_exhaustive` (typechecker.fd:4754-4884) checks enums and bool only (reference.md:1133): `val s: str = match n { 1 => "one", 2 => "two" };` with n = 3 yields garbage with no panic.
      Done when: the probe is rejected (or panics "no arm matched"), with a conformance test and reference §6 updated.
- [x] FC40. Stop treating a user `&mut self` method named `get`, `first`, `eq`… as a read (S, bug).
      Fixed Dec 2: bc_user_mut_method makes a `&mut self` user method a mutation whatever its name. Tests test_fc40_*.
      borrowck.fd:3366 consults the builtin read-method name list (`bc_read_method`, :2807) before `g_bc_meth_kind`, which already knows the user method takes `&mut self` (:598-617): such a call under a live `&s` compiles and the reference reads a stale value.
      Done when: the probe is rejected under rule 3 with a negative test, and the borrow tests are unchanged.
- [ ] FC41. Make `@gas` hold, or document what it does not cover (M, bug).
      `gas_trips_while` (typechecker.fd:6471-6491) counts a non-literal loop once, `gas_total` (:6288-6290) charges recursion once, and the "runtime gas meter" safety-rules.md:45 cites does not exist (only nat_ir.fd:39927 hashes the limit): `@gas(50)` with `while i < n` runs a million iterations.
      Done when: the probe is rejected or traps, SR-9 and reference §11 match the code, and both cases have negative tests. Related: SR-9.
- [ ] FC42. Derive secrecy sinks from the effect classification, not a name list (M, bug).
      `sec_is_output_sink` (secrecy.fd:173-181) is a hand list: a `@secret` value passed to `p_serial_putc` or `p_phys_write8` checks clean.
      Done when: both probes are rejected and a test asserts every `!IO`/`!Net` builtin is a sink or explicitly exempt. Related: BG98.
- [x] FC43. Apply `@tainted`, `@dp`, `@shard`, `@adapter` and `@allocator` checks to impl methods (S, bug).
      Fixed Dec 2: the five verifiers also walk impl and trait-impl methods. Tests test_fc43_*.
      `verify_tainted` (:11082), `verify_dp` (:10746), `verify_shard` (:10942), `verify_adapter` (:10974) and `verify_allocator_params` (:14558) walk `program.funcs` only: a method with a `@tainted` parameter that prints it compiles.
      Done when: the probe is rejected, with a negative test per annotation on a method. Related: SR-12.
- [x] FC44. Report an unknown trait in a generic bound (S, bug).
      Fixed Dec 2: an undeclared trait in a bound or where clause is an error with a did-you-mean Fix. Tests test_fc44_*. Bounds on impl blocks and trait method declarations are not checked yet.
      Bound checks skip undeclared traits (typechecker.fd:19439, :27038): `fn pr<T: Shwo>(x: T) -> T` compiles and runs.
      Done when: it is rejected at the declaration with a did-you-mean Fix (`tc_edit_distance` exists), with a conformance test.
- [x] FC45. Check references passed to builtins in the escape check (S, bug).
      Fixed Dec 2: a reference to a local passed to a builtin that keeps it (vec push/set/insert, map insert, chan send, spawn, …) is rejected. Tests test_fc45_*.
      `esc_call` (escape.fd:2184-2186) checks no argument of a non-program callee: `p_vec_push(v, &y)` with `y` a local stores a dangling address in the caller's Vec.
      Done when: the probe is rejected with a negative test, and the stdlib and compiler check clean.
- [x] FC46. Keep distinct type parameters distinct in a generic body (S, bug).
      Fixed Dec 2: two different type parameters are no longer compatible in strict modules (core/vec and FID_TC_LOOSE=1 keep the old rule). Tests test_fc46_*, conformance s3_2_type_param_other_rejected.
      `types_compatible` returns true for any two type parameters (typechecker.fd:18399): `fn conv<T, U>(x: T) -> U { return x; }` checks clean, and the error appears only per instance under a mangled name.
      Done when: the body is rejected at its declaration with a conformance test, and the stdlib and compiler pass. Related: CN46.
- [x] FC47. Reset the type checker's global state per check (M, bug).
      Fixed Dec 2: tc_globals_reset() at the start of each check; tests/tooling/fc47-tc-globals-check.sh lists every g_tc_ global as reset or left on purpose (61).
      `g_tc_must_use` (:1548), `g_tc_dyn_callers`/`targets` (:4535) and `g_cn75_*` (:32875-32884) are never cleared, so `fid serve` and `fid lsp` keep reporting a removed `@must_use`, dyn call or async fn.
      Done when: a serve/LSP test that removes `@must_use` and re-checks sees no warning, and a gate lists every `var g_tc_` with its reset.
- [ ] FC48. Merge the two lock-order analyses (M, health).
      typechecker.fd:11921-12656 (`lo_*`, AST) and lockcheck.fd (IR) both find lock cycles and name field locks differently (lockcheck merges a struct's mutex fields, lockcheck.fd:248-251).
      Done when: one code path reports "Deadlock error", every lock-order test passes, and a field-lock cycle test passes on it. Related: CA4, BG413, CN52.
- [ ] FC49. Replace the type checker's linear name scans with indexes (M, perf).
      16 loops over `self.enum_variants` though `ename_index` exists (:834); 41 `tc_str_vec_contains` calls on Vec-held sets; `g_tc_must_use` scanned per call (:1574); `verify_method_calls` (:4888-4905) copies every function each check.
      Done when: `check compiler/main.fd --time` shows less typecheck time with identical diagnostics, and a 2,000-enum scaling test stays under ratio 3.5. Related: CN34, CN42.
- [ ] FC50. Prove counted loops through ownership helpers and pure calls (M, perf).
      `peir_may_shorten` (checks.fd:84-107) treats any call off a fixed list as shortening a Vec, including `Str_dup`, `Vec_share`, `HashMap_share` and pure user functions, so such loops keep their bounds checks.
      Done when: `fid explain` on a loop with a string temporary and a pure helper call shows the checks removed, and the CN24 benchmark improves with FID_VERIFY clean. Related: CN24.
- [x] FC51. Make cowcheck's walkers fail closed (S, health).
      Done Dec 4: the four walkers match all 33 Stmt and 40 Expr variants with no default; a block's last expression is a use; line 0 maps to 1. Verified Dec 4 with a compiler built from the tree (build/r5): test_fc51_cow_match_defer on run, ccompile, emit; leak gate results identical to r4's (its 10 failures are other work's new tests in tests/leaks/). Not seen yet: a `&mut self` user method called on the copy.
      `cow_first_change` (cowcheck.fd:262-400) handles 14 statement kinds and `cow_expr_changes` (:415-484) 11 expression kinds; Match, Closure, StructLit, FString, Try, Defer, Select and others fall to `_ => {}` ("unchanged"), which lower.fd:2319 and :18876 rely on to let a copy borrow its source; the report text (:5, :63) still describes copy-on-write.
      Done when: no default returns "unchanged", the leak gate passes, and a change inside a match or defer prints correct values on run, C and emit.
- [x] FC52. Fail closed in `sec_expr` and check the secrecy fixpoint converged (S, bug).
      Fixed Dec 2: sec_expr labels asm!, yield and comptime forms and fails closed; the analysis runs to convergence (cap 256 passes, then an internal error). Tests test_fc52_*.
      `sec_expr`'s catch-all (secrecy.fd:1685-1687) gives `yield`, `asm!` and comptime expressions no label; `sec_analyze_func` stops after 8 passes (:1030-1046) without checking convergence.
      Done when: a secret through `yield` and through `asm!` is rejected, and non-convergence is an internal error. Related: CN68.
- [~] FC53. Bring reference.md and safety-rules.md in line with the checkers (S, docs).
      Dec 4: reference.md (named arguments, §3.2, §4.2, §5.6 unsafe, §6, §7.1, §8.4, §9.1, §11) and safety-rules.md (gas, SR-12, SR-13, SR-17) rewritten from probes and the checkers. Left: several sentences cite tests/bootstrap test_fc* tests, not conformance tests.
      reference.md:1529 says effect names are not validated (CN47 rejects unknown ones); :1328 says `unsafe` code is unchecked; :242 says named method arguments are unchecked (they are a parse error); safety-rules.md:45 cites a gas meter that does not exist.
      Done when: each sentence matches the code and is backed by a conformance test. Related: CN83.
- [x] FC54. Rename generic calls inside `resume`, uninitialized `let` and cancel scopes in mono (S, bug).
      Fixed Dec 2: Resume is renamed and the catch-all is gone. Test test_fc54_resume_generic_call.
      `fixup_generic_calls_stmt` (mono.fd:4173-4590) has no arm for `Stmt::Resume`, `LetUninit` or `CancelScope` and ends in `other => return other`, so `resume f(x)` with generic f keeps an unmangled name.
      Done when: a handler test whose `resume` value is a generic call runs on run, C and emit, and the catch-all default is gone.
- [x] FC55. Add a failing conformance test for each checker hole above, before its fix (S, test).
      Done Dec 4: 15 `_rejected` conformance files (FC37, 38, 40, 43, 44, 45, 52; FC46 already had one) plus s6_match_int_no_arm_panics; the three open holes (FC39 s6_match_int_partial_rejected, FC41 s11_gas_nonliteral_loop_rejected, FC42 s11_secret_serial_putc_rejected) are in known-gaps.txt by id. Verified Dec 4 with a compiler built from the tree (build/r5): 18 of 21 pass, the 3 failures are exactly the known gaps.
      None exists for str arithmetic, `[T; N]` against a non-array, a partial int match, a `&mut` method named `get`, a non-literal `@gas` loop, a secret to `p_serial_putc`, `@tainted` on a method, an unknown bound trait, `p_vec_push(v, &local)` or `T` returned as `U`; every probe passed silently.
      Done when: one `_rejected` file per rule exists and known-gaps.txt lists the unfixed ones by id. Related: CN11.

## The C backend and the driver (codegen_c, compiler, main, csplit, inc, json, diag)

- [x] FC56. Keep imported `impl S` methods when another module adds its own `impl S` (S, bug).
      Fixed Dec 2: impl blocks of the same struct from several modules are merged; a method defined in two of them is E060. Tests test_fc56_*, conformance s2_4_impl_*_two_modules*.
      `merge_programs` (compiler.fd:10383-10401) drops every earlier `impl` block of a struct the later program also extends: geo.fd with `impl Point { fn sum }` plus main.fd adding `impl Point { fn twice }` checks clean, then `fid run` panics "Unknown function 'Point_sum'" and dump-c calls an undefined function.
      Done when: the two-file probe prints its values on run, ccompile and emit, with a conformance test; only a duplicate method name is an error.
- [x] FC57. Make the generated C build with MSVC-target compilers, or stop choosing them (S, bug).
      Fixed Dec 2: the runtime header defines _USE_MATH_DEFINES, includes malloc.h and gives ssize_t on MSVC targets; plain clang builds on Windows (no -fPIE); cl.exe and clang-cl are refused with a Fix line (cl lacks the __atomic builtins). tests/tooling/fc57-msvc-clang-check.sh. Left: --inc with clang's MSVC target.
      `clang -fsyntax-only` (MSVC target) on hello's C gives 9 errors: `alloca` before `<malloc.h>` (line 1391 vs 57303), `ssize_t` in the IO worker, `M_PI` without `_USE_MATH_DEFINES`; yet `cmd_ccompile` picks plain clang on Windows (main.fd:6027) and claims cl.exe support (main.fd:6104, 6245, 6313).
      Done when: hello and test_threads build and run with `CC=clang` and `CC=cl` on Windows, or fid says the toolchain is unsupported.
- [ ] FC58. One C-toolchain driver for ccompile, build --via-c, test, lib and repl (M, bug).
      The compiler-detection ladder is written four times (main.fd:3466, 6006-6036, 9866-9874, 10933-10943); the `build --via-c` fallback runs `gcc -O2 … -lm 2>/dev/null` without `-fno-strict-aliasing`, pthread, PLINK libraries or `-lunwind`, ignores CC and hides errors.
      Done when: one detection function remains, and a program needing `-fno-strict-aliasing` and a PLINK library builds the same through `build --via-c` and `ccompile`.
- [x] FC59. Lift the 8,192-entry spawn registry limit and its linear lookup (S, bug).
      Fixed Dec 2: the spawn registry is a growing hash table (p_thread_find); no registration is dropped.
      `p_thread_entries[8192]` ignores later registrations (codegen_c.fd ~14998-15005) and each spawn looks names up with a `strcmp` loop (~15540, ~16703, ~17244, ~17469); the compiler's own C registers 9,355 functions, so 1,163 cannot be spawned ("task: no such function").
      Done when: a 9,000+ function program spawns its last-registered function, and spawn cost no longer depends on the function count.
- [x] FC60. Make channel `try_recv` tell "closed" from "nothing yet" (S, bug).
      Fixed Dec 3: try_recv gives CHAN_PENDING() on an open empty channel and CHAN_CLOSED() once closed and empty, on run, C, pe_runtime and linux_runtime (task.fd and sync.fd follow). Verified Dec 3 with a compiler built from the tree (build/r4, 23:27): test_fc60_try_recv_closed.
      The C `p_chan_try_recv` returns `closed ? 0 : P_CHAN_PENDING` (codegen_c.fd ~17948), and P_CHAN_PENDING equals channel.fd:29's `CHAN_CLOSED()`, which it is documented to return when closed (channel.fd:61-63); task.fd:379-382's workaround misreads a real 0 sent before close.
      Done when: send 0, close, try_recv twice gives 0 then CLOSED on all backends.
- [ ] FC61. Save the CN73 trace-frame chain across task switches, and measure its cost (M, bug).
      Generated functions push onto the thread-local `__p_trace_top` (codegen_c.fd:4021-4025, 7582-7583, 13637) but no `p_co_*` switch saves it, so a yielding task's frames chain under another task's and a finished task's stack can stay linked; AGENTS.md #15 forbids per-call bookkeeping (uncommitted work).
      Done when: a panic in a task that yielded twice prints only its frames under ASan, and fib(35) through C is within 5% of pre-CN73 time or the gap is recorded and accepted. Related: CN73.
- [ ] FC62. Give the no-std front end the hosted one's passes and borrow mode (M, bug).
      `--elf`, `--boot` and `--bare` use `build_program_no_std` (main.fd:8974, 9016, 9071), which hard-codes borrowck off (compiler.fd:3493-3498) and skips `apply_cfg_filter`, `process_derive`, eq synthesis, turbofish resolution and comptime substitution; its merge lets imports win though the comment says the user wins.
      Done when: a borrow error in a `--bare` program is rejected, and `@cfg`, `@derive` and turbofish work under `--bare`, each tested.
- [x] FC63. Stop declaring a C variable for every void value (S, perf).
      Fixed Dec 3: only a void value something reads gets a C variable. Verified Dec 3 with a compiler built from the tree (build/r4, 23:27): hello's C has 0 placeholder lines (8,702 before).
      `gen_function` (codegen_c.fd ~7584-7606) declares every value up front: the compiler's own C has 565,509 `/* placeholder for void */` lines (27.7 MB of 125 MB) and 1.95 M up-front declarations (45%).
      Done when: self dump-c shrinks by at least 20% with an unchanged suite, and the largest unit's `zig cc` time is recorded before and after. Related: CN38.
- [x] FC64. Replace constant-size `alloca` slots with fixed locals (S, perf).
      Fixed Dec 3: constant-size slots are fixed local arrays. Verified Dec 3 with a compiler built from the tree (build/r4, 23:27): hello's C has 0 `alloca(` (1,899 before); with FC63, hello's C is 839,793 bytes (2,093,499 before).
      The prologue emits `vN = alloca(size)` for every Alloca (codegen_c.fd ~7675-7700): 92,505 in the compiler's C, 1,753 in hello; GCC will not inline a function that calls alloca, and it is the first MSVC error.
      Done when: hello's C has no `alloca(`, gcc `-Winline` stops refusing for it on the self C, and benchmarks through gcc are not slower. Related: CN38.
- [ ] FC65. Dispatch `dyn` calls through a type-id table, not a strcmp chain (M, perf).
      `Inst::DynCall` (codegen_c.fd ~9014-9054) rescans all functions per call site at compile time and emits an `if strcmp(_t, "Type")` chain at run time; an unmatched void call does nothing; every MakeDyn mallocs a box.
      Done when: a dyn-heavy benchmark is at least 2x faster through C, an unmatched void dyn call panics, and C generation of a 1,000-impl program is linear.
- [x] FC66. Make the C path keep `persist` variables like the interpreter (S, bug).
      Fixed Dec 2: integer, float and bool persist values are kept across calls on C (a static slot per function), pe_ir (16 bytes of data: value and saved flag), nat_ir (two data words, a branch-free select) and wasm; specialized clones share the original's slot. Test test_fc66_persist_calls on run, ccompile, emit and --nat. Left: str, Vec and struct persists still start from their default.
      PersistLoad writes the default and PersistSave emits nothing (codegen_c.fd ~9207-9212); the interpreter keeps values (interp.fd:5219-5245): `persist var c` incremented twice prints 1 2 on run, 1 1 through ccompile.
      Done when: the probe prints the same on run, ccompile and emit as a suite test, or `persist` is rejected outside the interpreter.
- [ ] FC67. Carry error codes and spans as data, not text to re-parse (L, health).
      `enrich_errors` (compiler.fd:1710) recovers line and column by parsing "(line N)", and `classify_error` (:2365, 144 lines) assigns E-codes by message prefix, so rewording a message changes its code.
      Done when: `classify_error` is gone, every message keeps its code (diag-coverage), and `fid check --error-format=json` output parses.
- [ ] FC68. Make `fid test` compare output and run real backends (M, test).
      `cmd_test` (main.fd:3177) lists files through `ls`/`dir`, keeps a hard-coded 74-name expected-fail list (:3589), passes a test on exit code 0 alone (~3488), and its "PE" column only checks that the program builds (~3498).
      Done when: a test printing a wrong value fails `fid test`, the hard-coded list is gone, and the summary names run, ccompile and emit. Related: release A4.
- [ ] FC69. Parse the command line once and reject unknown flags (M, health).
      `main` is a 343-line `if command ==` chain; 161 flag scans start at `start+2`, so `fid run -v x.fd` reads `-v` as the file; typos like `--relase` are silently ignored.
      Done when: `fid run -v x.fd` works, `fid ccompile x.fd --relase` fails suggesting `--release`, and help is generated from the command table.
- [ ] FC70. Move the C runtime out of `wln` strings into C files, compiled and cached once (L, perf).
      `emit_runtime_impl` is one 7,368-line function of `wln("…")` lines (codegen_c.fd:12803), plus 730 and 612 more; it cannot be checked as C, and every plain `ccompile` recompiles it within hello's 1.97 MB of C.
      Done when: a second `ccompile` of another program does not recompile the runtime (measured), and the runtime files pass `clang -fsyntax-only` alone. Related: CN38.
- [x] FC71. Use private temp files, and pass program arguments in `run --leaks` (S, bug).
      Fixed Dec 2: scratch files go to a per-process temp directory, cleaned up; `run --leaks -- a b` passes its arguments. tests/tooling/fc71-private-scratch-check.sh.
      14 fixed scratch names in the working directory (`_fides_memcheck_tmp`, `_fides_bench_tmp`, …) collide between concurrent runs; `run --leaks/--mem/--checked-alloc` passes no program arguments (main.fd:1638-1649) and leaves the stamp and C behind.
      Done when: two parallel `fid run --leaks` in one directory both pass, nothing is left in cwd, and `--leaks -- a b` passes `a b`.
- [x] FC72. Make `p_intern_str` copy its key and take a lock (S, bug).
      Fixed Dec 2: p_intern_str copies its key into a persistent block under its own lock. Test test_fc72_intern_str_copy (ccompile; the builtin exists only in the C runtime).
      `p_intern_str` (codegen_c.fd ~14859-14873) stores the caller's pointer without copying and grows the table without a lock: a dropped temporary leaves a dangling key, and two threads can corrupt the table.
      Done when: an ASan test interning a dropped temporary twice and a TSan test interning from 4 threads are clean.
- [x] FC73. Make the C generator reject IR it cannot express (S, health).
      Fixed Dec 4: `gen_inst` has an explicit arm for each of the 43 `Inst` variants and no top-level catch-all; the intentionally empty transaction/unsafe arms and the region/persist limitations are documented. `Inst::Panic` messages use `escape_c_string`, and `Backward` passes pointer/integer loss handles rather than always NULL. tests/selfhost/test_codegen_c.fd covers direct `Inst::Panic` quote/backslash/newline escaping and the `Backward` operand on run, ccompile and emit; tests/bootstrap/test_fc73_panic_quote.fd passes end-to-end, and test_fc66_persist_calls, test_autodiff_grad and test_fc128_mul_matmul_grad pass through ccompile. A full `fid emit compiler/main.fd` self-build completed in 424 s.
      `Inst::Panic` writes its message into a C string unescaped (codegen_c.fd ~9192; ir_ser.fd:992 and tv.fd:5997 can produce one), `Backward` becomes `p_autograd_backward(NULL)`, `PersistSave` emits nothing.
      Done when: `gen_inst` has no silent empty arm except documented ones, and a panic message containing a quote compiles.

## Front end and interpreter (interp, parser, lexer, token, ast, ast_ser, flat_ast, fmt, comptime_eval)

- [ ] FC74. Make `fid run` task interleaving independent of how fid itself was built (M, bug).
      `itask_mode` (interp.fd:12186-12217) interleaves only when the host answers `p_thread_spawn("__p_co_stack")`; the native runtimes return -2 (stdlib/pe_runtime/conc.fd:2303-2309), so an `emit`-built fid runs every interpreted task to its end and the reference oracle prints different output for test_task_interleave, test_chan_send_waits_full and test_async_first_wait.
      Done when: test_task_interleave prints the same under a C-built and an emit-built fid (the suite reference no longer has to be C-built), and any eager fallback warns on stderr.
- [x] FC75. Format `printf` in the interpreter, or refuse it (known-bugs 2g.20) (S, bug).
      Fixed Dec 2: the interpreter formats printf, fprintf, sprintf and snprintf (Interpreter_c_format). Test test_fc75_interp_printf on run, ccompile and emit.
      interp.fd:13396 prints the format raw and :16096 prints the last argument: `printf("value=%d\n", 42)` gives `value=%d` on run, `value=42` natively.
      Done when: a test of `%d %i %u %x %s %c %f %%` with width and precision prints the same on run, ccompile and emit; other conversions panic with the FFI message.
- [x] FC76. Accept `str` parameters in the interpreter's string builtins (known-bugs 2g.45) (S, bug).
      Fixed Dec 2: the interpreter's p_string_* builtins read str parameters (Interpreter_str_text) and panic on a bad argument. Tests test_fc76_*.
      `p_string_len` (interp.fd:8513), `p_string_is_empty` (:8525) and `p_string_from` (:8485) match only `Value::Str` and fall back to 0, true and "": `fn slen(s: str) -> i64 { return p_string_len(s); }` gives 0 on run, 5 natively.
      Done when: a 2g.45 test passes on run, ccompile and emit, and no `p_string_*` handler silently returns a default.
- [ ] FC77. Stop faking SQLite and TCP sockets under `fid run` (M, bug).
      `p_sqlite3_*` return SQLITE_OK/DONE with no rows (interp.fd:14160-14183); listen and accept return 1 and 2, reads are empty (:13914-13935); `p_net_read` always yields 13 bytes (:13020-13060); `p_process_*` already calls the host runtime (:9660-9675).
      Done when: tests/net and test_sqlite give the ccompile output on run or fail loudly with "needs a native build", and no handler returns a made-up success. Related: CN92.
- [ ] FC78. Call `extern "C"` functions under `fid run` through the host loader (L, feature).
      Any extern without a stub is the FFI panic (interp.fd:9680-9700); `p_dl_call` (:13430) takes one integer argument while `p_dl_load`/`p_dl_find` already reach the host loader (:13446-13470).
      Done when: `sys_cpu_count()` and a libm call give native results under `fid run`, the panic left only for by-value struct signatures.
- [x] FC79. Fix `p_gt_yield` twice losing the next green thread (S, bug).
      Fixed Dec 2 on the interpreter: a yield runs the next new thread to its end, then resumes the yielder. Test test_fc79_gt_yield_twice (run only: no backend but the interpreter has the p_gt_* builtins).
      `yield_current` (green_thread.fd:97-122) marks the next thread RUNNING without running it, and `p_gt_run_all` (interp.fd:7777-7830) runs only READY/SUSPENDED threads (2g.20).
      Done when: a test where w1 yields twice sees w2 finish with the right result on every backend.
- [x] FC80. Give every parse error its own code, location and caret (S, feature).
      Done Dec 4: the parser keeps each error (parse_error_list) and compiler.fd reports each through enrich_errors. Verified Dec 4 with a compiler built from the tree (build/r5): tests/tooling/fid-ast-check.sh, two error[E020] blocks with their own --> lines (2 and 6); tests/selfhost/test_flat_ast.fd; check-diff over 2,559 tests: 0 verdict changes. lint and the REPL still report one joined error.
      parser.fd:1071 joins all errors into one string that compiler.fd:3537 reports as one `error[E020]` with one caret; the second error appears as raw text.
      Done when: a two-error file prints two `error[E020]` blocks, each with its `-->` line and caret, and the expect-error suite is unchanged.
- [x] FC81. Parse f-string expressions with the program's names and real positions (S, bug).
      Fixed Dec 2: f-string expressions are parsed at the brace's line and column with the program's names. Tests test_fc81_*, conformance s1_8_fstring_*.
      parser.fd:11096 uses a fresh `Parser::new(sub_tokens)` (no user struct/enum names, lines restart at 1): `println(f"{p.x + }")` on line 4 reports 1:7 with a caret on line 1; `parse_expression_source` (:12654) already does it right.
      Done when: the probe points inside the f-string on line 4, `f"{P { x: 3 }.x}"` still prints 3, with a conformance test.
- [x] FC82. Substitute `comptime` inside impl and trait methods (S, bug).
      Fixed Dec 2: substitute walks impl and trait-impl methods in every phase. Test test_fc82_comptime_in_methods.
      `substitute` (comptime_eval.fd:2073, loops ~:2098-2170) walks only functions and consts: `impl P { fn m(self: P) -> i64 { return comptime sq(6); } }` still calls sq at run time.
      Done when: P_m's IR has no call to sq, with a conformance test.
- [x] FC83. Make an unfoldable `comptime` expression an error (S, bug).
      Fixed Dec 2: comptime tuple, array, enum and struct literals fold element-wise; a comptime that is not a value is "comptime error (line N)" (FID_CT_FALLBACK=1 keeps the old fallback). Tests test_fc83_*, conformance s4_11_comptime_*.
      `evaluate` (comptime_eval.fd:4366-4368) returns an unknown kind unevaluated: `val (a, b) = comptime (sq(2), 1);` runs sq at run time, against the Nov 21 rule.
      Done when: tuple, array and struct literals fold element-wise, and anything else is "comptime error (line N)", with a conformance test.
- [x] FC84. Support float `%` in comptime (S, bug).
      Fixed Dec 2: float % at comptime. Test test_fc84_comptime_float_mod.
      `eval_binop` (comptime_eval.fd:6169, float arms ~:6300-6334) errors on float Mod: `comptime (7.5 % 2.0)` fails to compile while `println(7.5 % 2.0)` prints 1.5.
      Done when: it folds to 1.5, and a conformance test runs every binary operator at comptime and at run time.
- [ ] FC85. Dispatch interpreter builtins through a table resolved once (M, perf).
      `Interpreter_call_runtime` (interp.fd:6692) is 3,072 lines and `call_runtime2` 1,452, with 449 `if name == "…"` tests per call; `lookup_vec_value` (:10661-10690) scans linearly; every instruction re-runs the 2g.60 late-alloca probe (:3250-3290).
      Done when: a builtin-heavy loop runs at least 3x faster on `fid run` with identical output. Related: CN93.
- [x] FC86. Lex string literals in linear time (S, perf).
      Fixed Dec 3: string, f-string and raw literals are copied in runs and joined once. Verified Dec 3 with a compiler built from the tree (build/r4, 23:27): tests/tooling/fc86-long-literal-check.sh, a 1.6 MB literal tokenized in 300 ms (did not finish before), check 920 ms; test_fc86_long_string_literals.
      `read_string` (lexer.fd ~700-766), `read_fstring` and `read_raw_string` append one character at a time: a 400 KB literal takes 6.8 s and a 1.6 MB one did not finish in 120 s; `parse_fstring_parts` (parser.fd:11027, 11143) does the same.
      Done when: a 1.6 MB literal lexes in under 1 s and dump-tokens output is unchanged on the suite.
- [ ] FC87. Prove every builtin is run by `fid run` or refused loudly (M, test).
      `tc_builtin_names` (typechecker.fd:15911) lists every builtin; the interpreter has its own lists and silent stubs (bare metal :14186-14200, audio :13562-13580, `pledge_fgets` returning 0).
      Done when: a CI check classifies every builtin as implemented, refused or silent default, and fails on any new silent default.
- [x] FC88. Make `asm!` under `fid run` refuse instead of returning 0 (S, bug).
      Fixed Dec 2: asm! under fid run panics "asm! needs a native build"; the asm tests carry `//@ backends:` lines. Test test_fc88_asm_run_refused.
      `Inst::Asm` returns 0/Void in the interpreter (interp.fd:5192-5200).
      Done when: an expect-fail run test shows "asm! needs a native build" and native output is unaffected.
- [x] FC89. Make `fid ast` dump the AST: wire flat_ast and drop the REPL copy (S, feature).
      Done Dec 4: `fid ast [--json]` (and dump-ast-flat/dump-ast-raw) print flat_ast's tree; the REPL's rast_* copy (about 620 lines) is gone, :ast uses expr_flat/stmt_flat. Verified Dec 4 with a compiler built from the tree (build/r5): fid-ast-check.sh, repl-exit-check and repl-inspect-check pass; tests/selfhost/test_flat_ast.fd golden passes.
      `ast`, `dump-ast`, `dump-ast-raw` and `dump-ast-flat` all run `cmd_ast`, which prints counts and names only (main.fd:265-276, :1293 "no full AST formatter yet"); flat_ast.fd (1,481 lines) is unwired because its `int_to_hex` (:66) clashes with string.fd's; compiler.fd:7064-7300 (`rast_*`) re-implements it for the REPL.
      Done when: `fid ast hello.fd` and `fid dump-ast-flat` print the full tree (with a `--json` form), the aliases are listed in help or removed, `rast_` is gone, and tests/selfhost has a golden for it.
- [x] FC90. Reset the parser's module globals per parse (S, bug).
      Fixed Dec 2: parser_reset_build() at the start of every build (compiler.fd imp_build_start).
      `g_turbofish_types` (parser.fd:233, append-only), `g_saw_secret` (:12636) and `g_saw_splice` (:12643) are never reset, so in `fid serve`/`lsp` turbofish numbering grows and one `@secret` keeps the secrecy pass on for every later request.
      Done when: 100 alternating serve requests keep memory flat, and `parser_saw_secret()` is false for a request without `@secret`.
- [x] FC91. Round-trip the AST cache over the whole corpus (S, test).
      Done Dec 4: tests/tooling/fc91-ast-cache-roundtrip-check.sh: 2,272 files identical before and after the cache, 0 differ, 65 conformance parse-rejection files skipped; an ar_program that drops Program.module makes 50 of 50 differ. In ci.yml (MUTATE=0); not yet run in CI.
      The only test is test_ast_ser_words.fd; `aw_program`/`ar_program` feed the checked-library and import caches (compiler.fd:1299-1340, :5292), where a dropped field loses meaning silently (BG35); `ast_ser_program`/`ast_deser_program`/`ast_deser_ok` (ast_ser.fd:2667-2697) are unused and the header (:3) is wrong.
      Done when: a CI check gets identical flat ASTs before and after the cache for 1,600+ files, and an unserialized new field makes it fail.
- [ ] FC92. Teach `fid fmt` to wrap long lines (L, feature).
      fmt.fd has no width rule (`format_source`, :1887-2390); compiler/*.fd has 1,006 lines over 200 columns (interp.fd:2083 is a ~90-field struct literal on one line) that `fmt --check` accepts.
      Done when: `fid fmt` leaves no line over 100 columns except strings and comments in compiler/*.fd, is idempotent, and the tests/fmt fixtures pass. Related: CN89.
- [x] FC93. Report an unterminated block comment (S, bug).
      Fixed Dec 2: unterminated block comment (opened at L:C) with a Fix line. Test test_fc93_unterminated_block_comment_fail.
      `skip_block_comment` (lexer.fd:356-370) runs to end of file silently: a file ending in `/* forgot to close` then `fn other() {}` compiles and `other` vanishes.
      Done when: an expect-error test is rejected with "unterminated block comment (opened at L:C)".

## Encoders, object writers and the Windows backend (pe_ir)

- [x] FC94. Make unplaced labels and unknown fixups hard errors, and fix 2g.114 (M, bug).
      Fixed Dec 2: the six references were pert_leak_malloc/free calling pe_lk_raw_malloc/free, placed only under --leaks; without it those labels are p_malloc/p_free. Unplaced labels are now a hard error naming the function. The self-emit prints none. Tests test_fc94_named_leak_fns, tests/tooling/fc94-unplaced-label-check.sh.
      `PeirEnc_resolve_labels` (pe_ir_enc.fd:2037-2057) prints a warning and leaves rel32 = 0, so the jump falls through; `PeirGen_nat_patch_abs` (pe_ir.fd:1855-1866) writes VA 0 for an unplaced label; `NatEnc_resolve` (nat_enc.fd:147-232) skips an unknown fixup kind silently. known-bugs 2g.114's six label 8577/8578 references remain.
      Done when: `fid emit compiler/main.fd` prints no unresolved label, and a test that drops a label fails `emit` with exit 1.
- [ ] FC95. ASLR and NX for Windows executables from both PE writers (M, feature).
      `pe_build_file_img` (pe_ir_enc.fd:2914) sets `dll_chars: 0`, `.rdata` is writable, the base is fixed with no .reloc (pe_ir.fd:1548, 1862); `nat_pe` (nat_enc.fd:3672, :2822) strips relocations. `img_pe_base_relocs` already exists for EFI (pe_ir_enc.fd:2870-2883).
      Done when: llvm-readobj shows DYNAMIC_BASE, HIGH_ENTROPY_VA, NX_COMPAT and a .reloc directory on hello built both ways, two runs load at different bases, and the Windows lanes are unchanged. Related: TG14.
- [ ] FC96. A byte oracle for pe_ir's x86-64 encoder (M, test).
      The enc-oracle scripts call nat_enc only; pe_ir_enc's 158 `PeirEnc_*` encoders have none, and BG88-BG92 (REX, VEX, rbp-as-RIP) were found by reading.
      Done when: `enc-oracle.py --pe` reports its forms with 0 mismatches and runs in the natgate job.
- [ ] FC97. Round-trip pe_ir images through the disassembler (M, test).
      scripts/disasm-check.sh:37 targets Linux only; pe_ir_stubs.fd has 507 raw `pe_emitN` byte sequences no encoder checks (`pe_ctx_swap_code` :502).
      Done when: disasm-check on pe_ir reports 0 undecoded bytes and 0 round-trip mismatches on a suite subset. Related: TG5.
- [x] FC98. Range-check the unchecked nat_enc fixups (S, bug).
      Fixed Dec 2: ADRP_ADD, RV_AUIPC_I, X64_REL32 and RVA32 fixups are range-checked, an unknown kind is an error. tests/nattools/fc98_fixup_range_unit.fd.
      `NatEnc_resolve` patches ADRP_ADD (:166-170), RV_AUIPC_I (:176-180), X64_REL32 (:181-188) and RVA32 (:189-195) without the range check the other kinds have.
      Done when: a tests/nattools unit test with a far label gets an "out of range" error for each kind.
- [ ] FC99. Jump tables and switch plans on pe_ir (M, perf).
      pe_ir gets `IrFunction_without_switches`; its Switch arm (pe_ir.fd:5067-5090) is a linear mov/cmp/jcc chain, while nat_ir has `ir_switch_plan` trees, bit tests and tables.
      Done when: dense matches show indirect jumps on default `emit`, outputs unchanged, a dense-match microbenchmark faster. Related: MI27, ME28.
- [ ] FC100. Branch relaxation (short jumps) in pe_ir (M, perf).
      `PeirEnc_jmp_label`/`jcc_label` (pe_ir_enc.fd:1061-1081) always emit rel32; nat_ir has short forms (TG6).
      Done when: hello's and the compiler's .text shrink by a measured amount and the suite is unchanged with `FID_PE_OFF=relax` on and off. Related: TG6.
- [~] FC101. Replace pe_ir's string-keyed block-label map (S, perf).
      Dec 4: block labels are a Vec indexed by block id (PeirGen_block_label). Verified Dec 4 with a compiler built from the tree (build/r5): images byte-identical with r4 on hello, hello+crypto, test_collections, test_match_range, test_vec_builtins; self-emit native code 117.6 s -> 111.3 s on a loaded machine. Left: the self-emit images differ by 4 KB (other changes since r4 also in r5), so the byte-identical check on compiler/main.fd needs a build differing only by FC101.
      `pe_block_key` (pe_ir.fd:326) builds `func + ":" + block` strings for every block and branch; `block_labels` (pe_ir_stubs.fd:160) is never cleared; the self-emit's code phase took 188 s.
      Done when: `fid emit compiler/main.fd --time` shows less native-code time with a byte-identical image.
- [x] FC102. Delete pe_ir's dead machine p_vec_* and p_map_* stubs (S, health).
      Fixed Dec 3: the 23 machine p_vec_*/p_map_* generators and their labels are gone; a direct p_map_* call is refused as on nat_ir. Verified: hello.exe 232,109 -> 228,856 bytes, the emit tests unchanged.
      `PeirGen_gen_runtime_stubs` (pe_ir_stubs.fd:2384-2410, bodies ~6568-7850) still generates them; `gen_vec_new` makes a 32-byte header, not the 40-byte one; every p_vec_* call is aliased to core (AGENTS #16, #25).
      Done when: the generators and labels are gone, hello's .text is smaller, test_vec_builtins and the Windows emit lane unchanged.
- [ ] FC103. Retire `fid build-x86` and its x86.fd, elf64.fd and linker.fd (M, health).
      Only `build-x86` reaches them (compiler.fd:46-48, 9662; main.fd:253, ~6.6K lines); x86.fd emits placeholders for MakeDyn/DynCall/TryUnwrap/asm (:858-941), elf64 turns unknown instructions into NOPs (:1787, :2128), the linker drops RELA addends (:729, :768).
      Done when: the modules are deleted, `fid build-x86` names `emit --target x86_64-linux`, and the fixpoint holds. Related: MI18.
- [x] FC104. Retire pe_ir's ELF path (`FID_ELF_PEIR`) (S, health).
      Fixed Dec 3: pe_ir_generate_elf, g_pe_elf and FID_ELF_PEIR are gone; `--elf` builds through nat_ir (an ELF64 PIE that runs under WSL). Verified Dec 3 with a compiler built from the tree (build/r4, 23:27): no g_pe_elf left in compiler/.
      `pe_ir_generate_elf` (pe_ir.fd:9712-9798) hand-writes one RWX segment; 7 `g_pe_elf` branches in pe_ir_stubs; nothing sets the switch (main.fd:8963-8988).
      Done when: `grep g_pe_elf compiler/` is empty and `emit --elf` is unchanged.
- [x] FC105. Make an unknown `asm!` instruction a compile error (S, bug).
      Fixed Dec 2: an unknown instruction or register in asm! is a compile error with the line and a Fix line on pe_ir, --nat and the Linux targets (clobbers are checked, not passed); privileged templates still give 0 in a process. pe_asm_one learned `imul r64, r64` and `lea`. tests/nattools/fc105_asm_check.sh (17 ok).
      pe_ir.fd:6027-6032 and nat_enc.fd:9921-9926 turn an unknown template into 0; `pe_asm_one` (pe_ir_stubs.fd:10412) already returns a reason that is dropped; nat_ir's `ng_gen_asm` (nat_ir.fd:44971-45009) computes an error for unknown templates and registers, then stores 0.
      Done when: expect-error tests with `asm!("frobnicate rax")` and an unknown `in("xyz")` register are rejected on emit, `--nat`, x86_64-linux and aarch64-linux, and test_asm still passes. Related: LG13, CN51.
- [x] FC106. Oracle rows for the live nat_enc encoders that have none (S, test).
      Done Dec 4: rows for scvtf/ucvtf (s), fcvt.s.l/lu, cvtsi2ss, lea with index (rbp/r13 bases, every scale), fs/gs loads and stores, and x64_bit_cc (as test/bt + setcc), in enc-oracle.py and tools/enc_oracle.fd. Verified Dec 4 with a compiler built from the tree (build/r5): 1,249 forms, 0 mismatches.
      `a64_scvtf_s`/`a64_ucvtf_s` (:877, :880), `rv_fcvt_sl`/`slu` (:1296, :1299), `x64_cvtsi2ss` (:7929), `x64_lea_idx` (:6938), `x64_load_gs`/`store_fs`/`store_gs` (:7054-7074), `x64_bit_cc` (:6868) are untested.
      Done when: enc-oracle covers them with 0 mismatches.
- [~] FC107. Correct the PE import directory size and import only used names (S, bug).
      Partly done Dec 2: the import directory size is (descriptors + 1) * 20. Left: importing only the names a program uses (IAT slots are indexed statically).
      `img_pe_dir(&mut dirs, 1, import_dir_rva, 20)` (pe_ir_enc.fd:2915) declares one descriptor though there are three; all 59 kernel32 and 82 msvcrt names go into every executable (:2085, :2164, :2371-2374).
      Done when: llvm-readobj agrees with the descriptor count, hello's import table shrinks, and the Windows lane is unchanged.
- [ ] FC108. Fix by-value fixed arrays past ~28 KB on pe_ir (known-bugs 2g.23) (M, bug).
      known-bugs.md:1422: `[i64; N]` passed by value truncates past index ~3500 and reads out of bounds; no fix note, no roadmap entry.
      Done when: a 4,000-element by-value array test prints the same on run, ccompile, emit and `--nat`.
- [ ] FC109. Pass debug info to the DWARF and PDB writers as typed records (M, health).
      Variables, inlined calls and types travel as tab-separated `Vec<str>` globals (`g_nat_dbg_vars` :4528, `g_nat_dbg_inl` :4541, `g_nat_dbg_types` :4318) that nat_enc parses back (:5154); nat_enc has 43 globals.
      Done when: the globals are gone, pe_dwarf_vars and pe_pdb_check pass, and hello -g's DWARF is byte-identical.
- [ ] FC110. Split nat_enc.fd and move the selection evaluator out (M, health).
      13,818 lines: three ISAs' encoders (:238-2670), ELF/PE/Mach-O, DWARF, SHA-256 (:8090) and ~3,100 lines of the FID_VERIFY-only evaluator (`nsel_*`, :10685-13818) linked into every fid.
      Done when: no file is over ~5K lines, emit output is byte-identical and the fixpoint holds.
- [x] FC111. Remove `Inst::TryUnwrap` from the IR, or make every backend honest about it (S, health).
      Done Dec 4: Inst::TryUnwrap is removed from ir.fd and every backend and pass; ir_ser drops tag 27 and IR_FILE_VERSION is 4. Verified Dec 4 with a compiler built from the tree (build/r5): check-diff over 2,559 tests 0 verdict changes, conformance unchanged; a 200-test run/ccompile/emit comparison with r4 was still running when marked.
      pe_ir.fd:5977-5980 emits a nop ("Not fully implemented"), the interpreter jumps without checking the tag (interp.fd:5067), and lower.fd never builds one, yet iropt, iropt_me, ssa and nat_ir all carry arms for it.
      Done when: no backend silently emits a nop for it (internal error, or the instruction removed from the IR) and the suite is unchanged.

## Optimizer, translation validation, WebAssembly and GPU

- [x] FC112. Replace the "+2" constant sentinel in ipcp and gconst (S, bug).
      Fixed Dec 2: ipcp and gconst keep a state apart from the raw value. Tests test_fc112_ipcp_negative_arg (FID_IROPT_ON=ipcp), test_fc112_gconst_extremes.
      `iro_ipcp` stores a constant argument as `cval + 2`, 0 meaning unseen (iropt.fd:6131-6133, 6199-6205): a call passing -2 leaves the slot "unseen" and a later f(5) makes 5 the constant for every call (miscompile, opt-in pass). `iro_const_globals_in` (iropt.fd:8096, default on) computes `iv + 2`, overflowing on an `i64::MAX` initializer and never folding globals of -2 or -3.
      Done when: with `FID_IROPT_ON=ipcp`, f(-2) and f(5) print -2 and 5 on emit and `--nat`, and a global `= 9223372036854775807` builds and folds. Related: WP13, WP18.
- [ ] FC113. Turn the optimizer memo back on by default (M, perf).
      iropt.fd:469 enables the memo only when `!peir_prm_wanted()`, which is true whenever paramrange is on (the default, checks.fd:5420), so the memo documented as default (iropt.fd:461) never runs.
      Done when: a second `fid emit` of an unchanged program hits the memo for every reached function under default switches, with a byte-identical image. Related: CS6.
- [ ] FC114. Run rules and the e-graph on the default Windows `emit` (M, perf).
      pe_ir (main.fd:9776-9778) calls only `iropt_native`; nat_ir also runs `rules_run` and `egraph_run` (main.fd:9470-9488), so the backend the benchmarks measure gets no pure-call CSE, readcse, float folding or placement.
      Done when: the suite verdicts on emit are unchanged with them on, and the native geomean of `SUITE=game` does not regress.
- [x] FC115. Remove division and modulo checks whose divisor range excludes 0 and -1 (S, perf).
      Fixed Dec 3: a Div/Mod whose divisor range excludes 0 and (-1, or MIN for the dividend) is check-free on nat_ir and C; explain gives the true reason. Verified Dec 3 with a compiler built from the tree (build/r4, 23:27): `fid explain test_fc115_div_range.fd _div` lists the div and mod checks removed by range analysis. (pidigits' bigint_mul_i64 no longer divides, so the original evidence is moot.) pe_ir still emits its zero check.
      `peir_range_scan`'s Div/Mod arms (checks.fd:3663-3683) never mark the op check-free; `fid explain` on pidigits' `bigint_mul_i64` keeps a mod check on a divisor proved to be 1e9, with a false reason.
      Done when: explain lists those checks as removed, and `fid disasm` of a divisor in [1, 10] shows no zero check.
- [ ] FC116. Prove counted loops over a Vec reached through a struct field (M, perf).
      The old `pidigits` target is stale: it now updates BigInts in place, and `bi_mul_small_limbs`/`bi_mul_small_at` use raw-pointer loops, not bounds-checked Vec reads (stdlib/bigint.fd:458-483, 700-714). `test_fc116_vec_field` proves the local field case, but does not measure a real workload.
      Retarget measurement to `regexredux`: its `Pat` stores `sets`, `star`, `alts`, and `first` Vecs in struct fields; `match_at` and `find_at` access them (bench/game/fides/regexredux.fd:19-28, 161-200). Current explain keeps 13 checks in `match_at` and 4 in `find_at`.
      Done when: explain removes a field-Vec bounds check on this workload and native regexredux improves on a quiet machine with identical output.
- [x] FC117. Track Vec lengths built by N pushes onto `Vec::new()` (M, perf).
      `Vec_new`/`Vec_push_mem` facts now cover the five-push Vecs in nbody. Current `fid explain` removes all 44 bounds checks (0 kept); the positive push test and conditional/insufficient-push negatives pass across Windows native, C, and PE.
      Done when: explain on nbody shows the step loop's get/set checks removed.
- [x] FC118. Stop `fid explain` counting float and @wrapping operations as overflow checks (S, bug).
      Fixed Dec 2: explain counts only integer ops outside @wrapping, and only divisions that check. Test test_fc118_explain_float_checks.
      `explain_check_kind` (checks.fd:5806-5840) ignores the operand type: nbody's "99 kept" is mostly f64 arithmetic.
      Done when: explain on nbody reports no check on any f64 operation (tooling test). Related: CP3, DB8.
- [ ] FC119. One-probe HashMap update for `m.insert(k, m.get_or(k, d) + x)` (M, perf).
      knucleotide's hot loop does two probes per element; core has `HashMap_get_or` (core.fd:7099) and `HashMap_insert` (:6203) but no upsert. knucleotide is 6x Rust natively.
      Done when: the pattern compiles to one probe call in the IR dump, and knucleotide native time drops.
- [ ] FC120. Cut the cost of paramrange (about 30% of the optimizer) (M, perf).
      `FID_IROPT_STATS=1 emit`: paramrange 126 of 421 ms on bench/work/json.fd and 191 of 628 ms on compiler.fd; the optimizer takes longer than native code generation.
      Done when: paramrange is under 10% of iropt on both programs with an identical image. Related: LF10.
- [ ] FC121. Cover the remaining optimizer passes with translation validation (M, test).
      Only inline, inline2, inlineclo, hofspec, ipcp, spec, gconst and icf are validated; envtrim, dynspec, closuredevirt, fielddevirt, deadf, vecsroa, soleown, `iro_version`, rules.fd and egraph.fd are not.
      Done when: `FID_TV_INJECT=<pass>` faults are caught for each in tv-check.sh. Related: RL5, VF6.
- [ ] FC122. Evaluate floats and u64 mul/div in the translation validator (M, test).
      `tv_binop` gives up on any float operand (tv.fd:507-509) and the eligibility scan rejects float functions (:869-899), so nbody, spectral and mandelbrot are "not checkable".
      Done when: `FID_VALIDATE=1 emit` of nbody checks its functions and rejects an injected float fault. Related: VF6.
- [ ] FC123. Settle the six passes marked done but still opt-in (M, health).
      branchfold, simplify, ipcp and rotate need `FID_IROPT_ON` (iropt.fd:224-260); switch and ivsr are missing from `IME_DEFAULT_ON` (iropt_me.fd:206); their entries ME12, ME14, ME23, ME28, WP13 are marked done.
      Done when: each is default-on with a suite run recorded, or deleted. Related: RL3.
- [ ] FC124. Keep one inliner, one forwarder and one induction-variable pass (L, health).
      Two IV strength reductions (`iro_iv` iropt.fd:2550; `ime_strength_reduce` iropt_me.fd:1675, "0 products"), three store-to-load forwarders (`iro_promote` :5777, `ime_forward`, `eg_forward` egraph.fd:1942), two inliners.
      Done when: one of each remains with identical suite verdicts and no `SUITE=game` regression.
- [x] FC125. Run the IR optimizer before `fid wasm` (S, perf).
      Done (XT38, commit 2b0eacaf): cmd_wasm runs iropt_native before wasm_generate; confirmed Dec 3 in compiler/main.fd (now main.fd:5443). Evidence Mar 12 with build/fc-optimize/fid-current10.exe: the ALL=1 wasm lane had 1,432 PASS, 79 FAIL, 9 BUILD and 103 SKIP over the current expanded corpus (1,549 runnable before run-time/reference skips); the fast aggregation matched the shell aggregator on all 221 overlapping verdicts. This is far above the old absolute 316-pass floor, but not a clean lane. nbody before/after artifacts were valid and output-identical (-169083133): 405,520 bytes with named optimizer passes off vs 461,950 optimized (+13.9%); one busy-machine Node run was 50.816 s vs 75.932 s, so the first performance evidence is negative, not a win.
      `cmd_wasm` (main.fd:5277-5291) lowered and generated with no `iropt_native`.
      Done when: wasm-test.sh ALL=1 passes at least 316/344 with it on, and size or run time of a benchmark is recorded before and after. Related: PL4, TG16.
- [x] FC126. Inline before `fid gpu` and fail on untranslated instructions (S, bug).
      Fixed Dec 2: fid gpu inlines small helpers (iro_inline, 4 rounds) and stops on anything untranslated; --allow-untranslated keeps the old warning. tests/tooling/fc126-gpu-inline-check.sh. Left: helpers with branches are not inlined.
      `cmd_gpu` (main.fd:6618-6659) runs no optimizer; calls, memory and floats become 0 with only a warning (gpu.fd:294-296, 1358, 1374), so a kernel calling a helper computes 0.
      Done when: a kernel calling a one-line helper gives correct SPIR-V and PTX, and anything left untranslated exits non-zero. Related: AI87.
- [ ] FC127. Emit structured control flow in SPIR-V (M, feature).
      gpu.fd:296-299: no OpSelectionMerge/OpLoopMerge, so Vulkan's validator rejects any kernel with a branch or loop.
      Done when: a kernel with an if and a loop passes `spirv-val --target-env vulkan1.0`. Related: AI87.
- [x] FC128. Fix the multiply and matmul gradients (M, bug).
      Fixed Dec 2: the tape keeps the forward inputs of mul and matmul (interpreter and C runtime); grad x*y and a 2x2 matmul match hand values and finite differences. Test test_fc128_mul_matmul_grad (run, ccompile).
      interp.fd:14671-14673 passes `grad_out` unchanged to both multiply inputs, :14683-14685 gives matmul inputs all-ones; the C runtime's AG_MUL does the same (codegen_c.fd ~19195).
      Done when: grad of x*y at (2, 3) is (3, 2), a finite-difference check of a 2x2 matmul passes on run and ccompile, and roadmap.md:474's "full reverse-mode AD for mul/matmul" is true. Related: AI66.
- [ ] FC129. Replace core's heapsort behind `Vec::sort` (M, perf).
      core.fd:4093-4129 is a binary heapsort; the sort benchmark is 5x Rust through C and 8x natively.
      Done when: `SUITE=work ./bench/run.sh sort` is within 2x of Rust through C and every sort test passes on run, ccompile, emit and `--nat`.
- [x] FC130. Divide by constants with multiply-high on the machine layer (S, perf).
      Fixed Dec 3: ng_gen_divmod_const (multiply-high and shifts, signed and unsigned, shared magic numbers in checks.fd ck_div_magic/ck_udiv_magic; FID_NAT_OFF=divmagic). Verified Dec 3 with a compiler built from the tree (build/r4, 23:27): `fid disasm` of x / 7 shows imul/sar/shr on x86_64-linux and smulh/asr/lsr on aarch64-linux, no divide; test_fc130_div_const on run, ccompile, emit, --nat.
      Only pe_ir has `peir_div_magic` (pe_ir.fd:4555, 7411-7461); nat_ir's `ng_gen_divmod` (nat_ir.fd:31483) always emits a hardware divide.
      Done when: `fid disasm` of `x / 7` on x86_64-linux and aarch64-linux shows no divide, with the pass matrix unchanged. Related: D2.

## Tools: ark, lsp, debugger, scribe, veil, cparser

- [ ] FC131. Resolve `use` in the language server the way the compiler does (M, bug).
      lsp.fd:381 `handle_initialize` ignores rootUri/workspaceFolders; `lsp_workspace_files` (lsp.fd:4245-4340) resolves `use a::b` as `<document dir>/a/b.fd`, so `use compiler::lexer` in compiler/main.fd looks for compiler/compiler/lexer.fd, and ark_modules/ and stdlib/ are never searched.
      Done when: an lsp_probe check gets a definition Location for a `compiler::lexer` function called from compiler/main.fd, for a stdlib function and for a pact function. Related: TL4.
- [ ] FC132. Reuse the last checked program across LSP requests (M, perf).
      completion (lsp.fd:996), hover (:1193) and signatureHelp (:2108) each rebuild the program on unchanged text; `lsp_workspace_files` re-reads up to 500 files per definition/references/rename (:4262-4285).
      Done when: didOpen on compiler/main.fd plus 20 hovers runs one build, not 21, with the wall time recorded before and after. Related: SP19.
- [ ] FC133. Give LSP diagnostics their severity, code and real range, and publish warnings (M, feature).
      `diagnostics_json` (lsp.fd:680-726) sends severity 1 for everything, no `code`, a one-column range; `check_text_errors_here` (compiler.fd:9745) returns errors only, so lint and `@deprecated` warnings never reach the editor.
      Done when: lsp_probe sees an unused-import warning with severity 2, an error with its E-code, and a range wider than one column. Related: TL2.
- [x] FC134. Re-check open documents when a module they import changes (S, bug).
      Fixed Dec 2: after didChange and didSave, every open document that imports the changed module (through chains) is re-checked. scripts/tl/lsp_fc134_dependents.py. Left: unsaved edits of an imported module are not seen (imports are read from disk).
      didChange (lsp.fd:151-160) republishes diagnostics for the changed document only.
      Done when: a probe opens a.fd and b.fd (b uses a), removes a function from a, and gets an error for b.fd without editing it.
- [ ] FC135. Make rename resolve the receiver type and reject bad names (M, bug).
      `handle_rename` (lsp.fd:1554-1725) matches method names by text, so renaming `Pair.sum` renames every `.sum(`; `new_name` is never validated; no `prepareRename`.
      Done when: with two structs that both have `fn sum`, renaming one leaves the other's calls alone, and renaming to `fn` is an error. Related: TL4, BG325.
- [ ] FC136. Show doc comments, local types and the right overload in hover (M, feature).
      `handle_hover` (lsp.fd:1184-1341) shows the signature only, nothing for locals, the first same-named method regardless of receiver, and labels capabilities "trait" (:1300) though the keyword is `cap`.
      Done when: lsp_probe hovers over a local and over a documented function and gets the type and the doc text. Related: TL4.
- [~] FC137. Run the LSP, debugger and coverage checks in CI (S, test).
      Dec 4: editors.yml runs lsp_tl4_features, lsp_tl4_gaps (inlay hints), lsp_bug_fixes, lsp_fc134_dependents, fid-debug-session-check, test-coverage-check and scribe-annotations-check, each its own step; all 7 pass locally. Left: a CI run, and a deliberate break in handle_inlay_hints turning it red.
      scripts/tl/lsp_tl4_features.py, lsp_tl4_gaps.py, lsp_bug_fixes.py, tests/tooling/fid-debug-session-check.sh and test-coverage-check.sh are in no workflow and neither tier script; only lsp_probe.py runs (editors.yml).
      Done when: a deliberate regression in `handle_inlay_hints` fails a CI job.
- [x] FC138. Keep the docs of annotated items in scribe (S, bug).
      Fixed Dec 2 in compiler/scribe.fd and src/scribe.rs: annotation lines between a doc block and its item keep the doc and show in the signature. Test test_fc138_scribe_annotations, tests/tooling/scribe-annotations-check.sh.
      `extract_docs` (scribe.fd:94-205) drops the `///` block when an `@annotation` line sits between it and the item; 353 stdlib doc blocks are followed by one (docs/stdlib/aes_gcm.md `aes_key_expand` has no description though aes_gcm.fd:165-166 has one).
      Done when: a test with `/// doc` + `@pure` + `pub fn f` gets doc "doc", and aes_gcm.md describes aes_key_expand. Related: BG360.
- [x] FC139. Split scribe parameters at top-level commas only (S, bug).
      Fixed Dec 2: parameters split at top-level commas only, annotations kept apart from the name (scribe.fd and src/scribe.rs). tests/tooling/scribe-annotations-check.sh.
      `extract_params_and_return` (scribe.fd:685-750) splits at every comma: docs/stdlib/plc.md:536 publishes `` `mem`: `&HashMap<str` ``; function-typed parameters break; annotations land in the name (`` `@secret key` ``).
      Done when: scribe of `fn f(m: HashMap<str, i64>, g: fn(i64, i64) -> i64)` lists both parameters with full types. Related: BG360.
- [x] FC140. Hash path pacts with SHA-256 over every file (S, bug).
      Fixed Dec 2: path pacts hash every file (except .git and .fidcache) with SHA-256 (stdlib/sha256.fd, split out of crypto so the compiler does not import crypto's @secret code); old fnv: locks are accepted with a warning. tests/ark/ark-hash-index.sh.
      `ark_tree_hash` (ark.fd:1033-1050) sums FNV-1a hashes (not collision-resistant) of `.fd` files only (`ark_collect_fd`, :993-1010), so C sources, data files and the pact's ark.toml change unnoticed.
      Done when: changing a non-.fd file of a path pact makes `ark install` report a hash mismatch; old "fnv:" locks are accepted with a warning. Related: TL9.
- [x] FC141. Delete the dead modules: hotreload, native_debugger, embedded, runtime, autograd, and wire or delete diag (S, health).
      Fixed Dec 3: hotreload, native_debugger, embedded, runtime, autograd and diag deleted (59 modules), nothing imported them; test_diag.fd removed with diag; AGENTS.md, INDEX.md, the file-analysis and docs/compiler pages updated. Edit distance stays duplicated (compiler.fd, lsp, typechecker, main).
      Nothing in compiler/, tools/ or tests/ imports the first five: `fid watch` is `cmd_watch` (main.fd:3790), Cortex-M is nat_thumb.fd, the Linux runtime is stdlib/linux_runtime/, autograd.fd is a 38-line no-op; main.fd:11459 keeps a dangling `cmd_native_debug` comment. diag.fd is used only by two selfhost tests and carries its own 37 error codes and edit distance while compiler.fd has `edit_distance` (:2672) and lsp, typechecker and main their own.
      Done when: the five files and the comment are gone, diag.fd is either the one diagnostic and edit-distance module or deleted with its tests, `fid check compiler/main.fd` is clean, and AGENTS.md, INDEX.md, counts.md and the file-analysis pages give the new module count. Related: AI68.
- [x] FC142. Make the ark index directory follow ARK_INDEX (S, bug).
      Fixed Dec 2: each ARK_INDEX URL gets its own local copy (~/.ark/index-<hash>). tests/ark/ark-hash-index.sh.
      `ark_index_dir` (ark.fd:1403-1409) is always ~/.ark/index and `ark_update_index` (:1458-1487) only reads ARK_INDEX when cloning, so switching registries keeps pulling the old one.
      Done when: a tests/ark script resolves from index A, sets ARK_INDEX=B, and gets B's versions. Related: N6.
- [x] FC143. Add `ark install --locked` (S, feature).
      Done Dec 4: `ark install --locked` compares the resolution and the would-be lock with ark.lock and fails without writing it (missing lock, pact added or removed, changed path or files). tests/ark/ark-locked.sh 24 ok; ark-hash-index.sh and ark-paths.sh pass. Not caught: a pact whose effects ark.lock never recorded.
      `ark_cmd_install` (ark.fd:3808-3818) knows only `--no-dev`, and resolution may rewrite ark.lock silently.
      Done when: after a requirement edit in ark.toml, `ark install --locked` fails without writing the lock. Related: CU5.
- [ ] FC144. Sign and verify the ark registry index (M, feature).
      `ark_update_index` (ark.fd:1474-1486) trusts whatever git returns; index lines (`ark_index_line`, :1510) carry no signature.
      Done when: a fixture with one tampered line is rejected with a clear error and a signed fixture passes. Related: N6, CD6.
- [ ] FC145. Report the user's own code per file in veil, with `--fail-under` (M, feature).
      `vl_cover_module` (veil.fd:572-616) reports every lowered function (mostly core); reports take one source text; no threshold flag.
      Done when: veil of a two-module program lists both files with their own percentages, core absent; `--fail-under 100` exits 1 on partial coverage. Related: CT8, AD1.
- [ ] FC146. Step into imported modules in `fid debug`, with conditional breakpoints and frames (M, feature).
      debugger.fd:21-22: stepping covers the input file only; `Debugger_parse_bp_spec` (:93-106) has no conditions; no `up`/`down`/`frame` (:1386-1470); `print` takes a name only (:1107).
      Done when: fid-debug-session-check.sh breaks in an imported module under a condition and prints `p.a` from a parent frame. Related: TL5.
- [ ] FC147. Add a Debug Adapter Protocol server (`fid debug --dap`) and register it in VS Code (L, feature).
      `fid debug` reads stdin commands only (debugger.fd:3-6); editors/vscode contributes no debugger.
      Done when: a script drives initialize, launch, setBreakpoints, continue, stackTrace and variables and gets the expected stop line and locals. Related: TL10.
- [ ] FC148. Emit `@repr(C)` structs and float/string macros from parse-header (M, feature).
      The output (cparser.fd:2850-2893) has integer consts and functions only; by-value struct functions are skipped (:1943); float and string #defines are dropped without being listed.
      Done when: parse-header of SDL_rect.h and sqlite3.h yields structs `fid check` accepts, and a test checks a field offset against the C compiler. Related: LG15.

## Across the compiler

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
- [x] FC150. Refresh the module headers and file-analysis pages against the code (S, docs).
      Done Dec 4: headers of nat_ir, nat_enc, reach, lower, cparser, iropt, iropt_me, pe_ir_enc and irverify brought to the code; file-analysis pages debugger, veil, lsp, wasm, irverify, ir, iropt, egraph, rules, lower, nat_ir, iropt_me, cparser, reach, nat_enc refreshed; every page's LOC line regenerated; scripts/docs/file-analysis-counts-check.py: 58 match, 0 differ.
      Stale against the code (each is listed in the review notes):
      - nat_ir.fd:1-21 ("every IR value has a stack slot", "nothing calls C").
      - nat_enc.fd's header (one RWX segment, though W^X and PIE exist).
      - reach.fd:16 (emit only, though the C path uses it since CD3).
      - The lower.fd header (describes the Rust port).
      - Seven collapsed declaration lines in lower.fd that hide functions from grep.
      - cparser.fd:13-14 (#if "not evaluated").
      - iropt.fd:226 and iropt_me.fd:44-47 (passes "opt-in", "never run on the suite").
      - pe_ir_enc.fd:2908 (the 4 GB stack reason).
      - docs/file-analysis pages for lower, nat_ir, irverify, ir, debugger ("DEAD", 978 lines), veil ("broken"), lsp, iropt (Nov 9 pass table), egraph and rules (fixed findings listed open), and wasm.
      Done when: each page's status, line count and findings match the code (a script compares the counts with `wc -l`), no header claims a limit the code has removed, and every pass in `FID_IROPT_STATS` output appears in iropt.md with its real default. Related: CN84.

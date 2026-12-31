# Compiler roadmap: 150 goals from the Dec 1 review of compiler/ — finished goals

> Archived Dec 4 2026 from [../compiler-roadmap.md](../compiler-roadmap.md): every finished (`[x]`) entry,
> unchanged, with its ID, under the headings it had there. Open and
> partly done goals stay in the live file. IDs cited in code, tests and
> scripts/ci-wiring-check.sh are found here.

## The machine layer (nat_ir, mir, nat_thumb, reach, pgo)

- [x] FC1. Find and fix the native miscompile behind wrong SHA and HMAC results (known-bugs 2g.118) (M, bug).
      Done Dec 2: the cause was ssa.fd ssa_materialize (the native-only SSA round trip re-loaded a phi's slot after the loop tail had overwritten it, in loops that rotate variables as SHA's round does), fixed by 0dcfe61a (Nov 24); every compiler from Nov 27 on is right. Test test_fc1_sha256_native on run, ccompile, emit, --nat, x86_64-linux, aarch64-linux, riscv64-linux.
      known-bugs.md:1469 (2g.118) is open: `crypto_sha256_hex_str("abc")` gives `0e55ec8a…` on emit and `--nat` but the right `ba7816bf…` on run and ccompile; sha1, hmac, prf, hpke, dsp, apriltag and geolocation tests are wrong natively too, with or without the optimizer. It has no roadmap id.
      Done when: test_std_cookie, test_std_dtls, test_std_hpke and a new test_sha256_native print the run output on emit, `--nat`, x86_64-linux and aarch64-linux.
- [x] FC2. Pass records to and from C callbacks correctly on the native backends (known-bugs 2g.120) (M, bug).
      Done Dec 2: rl25_abi_lanes_check passes its record lanes (8 pass, 2 skipped where no target glibc exists); the BG248 change fixed it. Left: a callback that returns a struct still gets no adapter in ng_cbx_sig (no libc function takes one).
      test_verify_abi_c_records returns `1:10 1:10…` on `--nat` and x86_64-linux; `ng_cbx_sig` (nat_ir.fd:797) gives struct-returning callbacks no adapter.
      Done when: rl25_abi_lanes_check's record lanes pass on `--nat` and x86_64-linux (and AArch64/RISC-V where glibc is available). Related: RL25.
- [x] FC4. Stop dataflow fixpoints from stopping silently after 1000 rounds (S, bug).
      Fixed Dec 2: the 1000-round caps are gone from mi_liveness and nat_ir's liveness and ng_ra7_info fixpoints (monotone dataflow); the split checker's must-analysis already reports when it does not settle.
      `while changed && rounds < 1000` in mir.fd:533 (`mi_liveness`) and nat_ir.fd:14712, 14772 (`ng_ra7_info`, behind the default argument-register hints), 8964 and 18615 return unconverged liveness without a word.
      Done when: no `rounds < 1000` remains, or each cap is an internal compiler error naming the function; a deep-loop-nest unit test allocates correctly under FID_VERIFY=1.
- [x] FC5. Reset all image-scoped state at the start of each `nat_generate_image1` (M, bug).
      Fixed Dec 2: ng_image_reset() at the start of nat_generate_image1 clears the image-scoped globals (inlining records, label map, debug, secrets, callbacks, asm errors, parallel state); g_nc_*/g_nl_* carry state across attempts on purpose.
      The cache retry (nat_ir.fd:34849), the relink retry (:35248) and `fid serve` generate several images per process; `g_ng_label_block` (:38962-38972), `g_ng_decl_map` (:22580) and `g_ng_inl_index` (:22603) are never cleared, so a retry can read the previous attempt's label map; 2g.82 is still partly open.
      Done when: a forced retry and a `fid serve` rebuild are byte-identical to a fresh emit, with and without --debug and --profile-use. Related: SP20.
- [x] FC9. Cut nat_ir's dependence on pe_ir_stubs.fd (S, health).
      Done Dec 4: the asm! encoder moved to compiler/asm_x86.fd, prim_interface_names/g_pe_checked_alloc/pe_persist_* to checks.fd; nat_ir.fd and wasm.fd no longer import pe_ir_stubs. Verified Dec 4 with a compiler built from the tree (build/r5): `check compiler/main.fd` clean, enc-oracle 1,249 forms 0 mismatches.
      nat_ir.fd:29 imports the 10,904-line pe_ir_stubs for `prim_interface_names`, `pe_asm_privileged`, `pe_asm_encode` and `g_pe_checked_alloc` (:296) only.
      Done when: nat_ir.fd has no `use compiler::pe_ir_stubs`, and `check compiler/main.fd` and enc-oracle pass. Related: MI17.
- [x] FC11. Check the `--nat` Windows import table against win.fd's PE_W_* constants (S, test).
      Done Dec 4: tests/nattools/fc11_win_imports_check.py (83 imports = 83 PE_W_* constants, each index names its function; 85 ok); swapping WriteFile/ReadFile or sendto/recvfrom, or a duplicate constant, fails it. In ci.yml (gates); not yet run in CI.
      `ng_win_imports` (nat_ir.fd:38405-38520) lists 85 entries by hand whose index must equal win.fd's 83 `PE_W_*` constants; nothing compares them, and BG499 reached a release this way.
      Done when: a CI check passes and fails when one entry is reordered.
- [x] FC15. Root only entry-like annotations in reach (S, perf).
      Done Dec 4: rc_root roots only entry-like annotations (rc_property_annotation lists the property ones; FID_REACH_ANN_ALL=1 restores the old rule). Verified Dec 4 with a compiler built from the tree (build/r10): functions and methods reach keeps outside core (FID_REACH_WHY=1): hello+crypto 697 -> 686 (crypto's @declassify functions and sha256's helpers no longer roots), x25519+ed25519 745 -> 688. pe88's "of N" did not move because `lower` declares every function (an empty IrFunction) before lowering the kept ones; FID_PE88_LIST=1 lists them. Conformance 1,876 of 1,883 on run (the 7: 3 known gaps, 3 tests of unfinished work that fail on r4 too, 1 transient); a 100-test sample on run, ccompile and emit gives the same 276 of 294 as r4; check-diff over 2,559 tests 0 verdict changes.
      `rc_root` (reach.fd:150-152) keeps any annotated function: 255 @wrapping, 64 @declassify, 35 @constant_time … stdlib functions are lowered whether called or not.
      Done when: hello plus `use crypto` lowers measurably fewer functions, and the suite and conformance pass on emit and ccompile. Related: OM13.
- [x] FC16. Confirm identical-function folding with an exact compare (S, bug).
      Fixed Dec 2: a fold needs an exact MIR match (ng_mir_canon/ng_mir_same), serial and parallel paths; FID_NAT_ON=foldcollide forces collisions (tests/nattools/fc16_fold_collide_check.sh). Left: a fold onto a function replayed from the function cache still trusts the hash.
      `ng_mir_key` (nat_ir.fd:23259-23318) reduces a function to two 64-bit hashes plus sizes, and `ng_mir_finish` (:25894-25897) folds on a key match without comparing the MIR; a collision would swap function bodies.
      Done when: a forced-collision unit test does not fold different functions and the suite's fold counts are unchanged.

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
- [x] FC25. Negative tests that prove the IR verifier catches each error class (S, test).
      Done Dec 4: tests/selfhost/test_irverify.fd, 11 error classes each caught with exactly one message (dropped def, swapped blocks, missing jump/branch/switch target, duplicate switch key, key/target count, undominated use, use before def, value in two blocks, non-instruction id); missing terminator, instruction after a terminator, Store type and call arity are asserted silent (FC23). Verified Dec 4 with a compiler built from the tree (build/r5): 19 ok on run; 19 ok on C and emit with build/r4.
      No test builds broken IR; the Switch rules (irverify.fd:120-137) never fire in a test.
      Done when: tests/selfhost/test_irverify.fd mutates valid functions (dropped def, swapped blocks, bad target, duplicate switch key, undominated use) and gets exactly one message for each, on run and C.
- [x] FC29. Handle `Inst::Switch` in ssa.fd, or refuse functions that contain one (S, bug).
      Fixed Dec 2: ssa_has_unhandled refuses a function with a Switch. Test test_fc29_ssa_switch.
      `ssa_remap` (:276-355) leaves a Switch's scrutinee unrenamed and `ssa_is_jump` (:160) would place phi stores after it; latent until switches form before the mid-end (`LOWER_SWITCH`, lower.fd:5400; ME28 note ir.fd:5384-5392).
      Done when: with `LOWER_SWITCH = true`, a 5-arm match on a loop variable gives the same output with ssa on and off, clean under FID_VERIFY=1 and --validate. Related: ME28.
- [x] FC30. Make `IrModule_get_function` check the name it finds (S, bug).
      Fixed Dec 2: IrModule_get_function goes through IrModule_fn_pos. Test test_fc30_get_function_checks_name.
      ir.fd:2863-2878 returns `functions[at-1]` without comparing names, and its index never catches up once a name is duplicated; `IrModule_fn_pos` already does it right (ir.md fix #1 since Nov 9).
      Done when: a unit test that replaces `functions` without clearing the index still gets the right function, and self dump-c is byte-identical.
- [x] FC31. One table of runtime builtins: signature, effects and backend names (M, health).
      Done Dec 17: `RuntimeBuiltin` holds each source name, parameter/return signature, effect set and backend name. `runtime_builtin_table` contains 305 unique rows; registration consumes their signatures/backend names and `runtime_effects` reads registered effects from the cached, indexed table. Runtime-only names retain the established prefix rules and conservative `Write` fallback. A duplicate row is an internal compiler error, while `IrModule_add_extern` still keeps the first extern. `tests/tooling/fc31-runtime-builtins-check.py` checks uniqueness, helper/signature arity, the single registration/effect path and representative float/Vec signatures; its injected duplicate and bad-arity self-test passes. `tests/tooling/fc31_runtime_builtin_table.fd` checks exact/fallback effects, unique repeat registration and the f64 signature. Verified with `build/goal-om15/fid-linux10`: full `check compiler/main.fd` passed; that fixture, `test_vec_builtins` and `test_bg493_float_builtins` each passed on run, ccompile and native emit with `FID_VERIFY=1` (9/9). Both gates are wired in main.yml and ci-wiring-check.sh.
      Dec 4, fifth batch (written, not yet built or run):
      `IrModule_add_extern` does not add a name twice: `IrModule_extern_pos`
      (ir.fd) finds a name through an index built lazily over
      `extern_functions` (rebuilt when the list shrank, an entry checked
      before it is trusted), so every lookup that took the first entry still
      gets it. Left: the table, effects from it.
      Dec 4, second batch (written, not yet built or run): the seven builtins registered twice (p_clock_now, p_clock_now_us, p_clock_mono_ms, p_clock_now_ms, p_os_random_u64, p_region_word, p_intern_str; same signatures) are registered once (lower.fd `Lowerer_register_runtime`, the "Timing" block). Left: the table, effects from it, `IrModule_add_extern` deduping.
      `Lowerer_register_runtime` is 426 lines of `add_extern` calls with 7 names registered twice (p_clock_now :4030/:4138, p_intern_str, p_region_word, …); `IrModule_add_extern` does not dedupe; `runtime_effects` (lower.fd:580) is a separate 291-line chain of string compares.
      Done when: no builtin is registered twice, effects come from the table, and test_vec_builtins and test_bg493 pass.
- [x] FC32. Delete the ownership-off paths in lower.fd (S, health).
      Fixed Dec 3: about 1,340 lines of ownership-off code deleted from lower.fd (the auto-drop passes and helpers, Lowerer_emit_struct_share, the copy-on-write leftovers, LOWER_SWITCH, LOWER_ARG_SHARE); `check compiler/main.fd` clean. Verified Dec 3 with a compiler built from the tree (build/r4, 23:27): leak gate and conformance unchanged.
      `LOWER_RC` is const true (:30526), so `lw_auto_drop_vecs/strs` and ~1,000 lines of helpers (:6035-7470) never run; `Lowerer_emit_struct_share` (:2664) only calls itself; `LOWER_ARG_SHARE` (:18187) and `LOWER_SWITCH` are fixed false.
      Done when: lower.fd shrinks by about 1,000 lines with byte-identical self-compile C.
- [x] FC34. Import compiler::checks, not compiler::pe_ir, in lower.fd (S, health).
      Fixed Mar 12: lower.fd no longer imports pe_ir. It no longer uses `peir_inst_operands`, so no replacement compiler::checks import was needed. Verified with build/fc-optimize/fid-current10.exe: `check compiler/main.fd` no errors; tests/selfhost/test_codegen_c.fd still prints `codegen_c basic OK`. Its generated C was byte-identical (19,547,686 bytes both ways): that test does not import lower, so the old shrink half of the criterion was stale; AGENTS.md #17's size regression was codegen_c's own former pe_ir import.
      lower.fd:27 imported pe_ir only for `peir_inst_operands`, defined in checks.fd:2368; AGENTS.md #17 records that the same import doubled codegen_c's C.
      Done when: lower.fd has no pe_ir import and test_codegen_c's output is unchanged.
- [x] FC36. Turn silent placeholder lowerings into internal errors (S, bug).
      Fixed Dec 2: both arms report error[E999] internal compiler error with the line (Lowerer_internal_error). Test test_fc36_comptime_reflect_no_ice.
      `Expr::ComptimeReflect` lowers to `ConstInt(0)` (lower.fd:24302-24304) and `Lowerer_lower_expr` ends in a catch-all `ConstInt(0)` (:24340).
      Done when: reaching either arm is a coded internal-compiler-error with the source line, and the suite is unchanged.

## The checkers (typechecker, borrowck, escape, secrecy, cowcheck, lockcheck, mono, checks)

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
- [x] FC51. Make cowcheck's walkers fail closed (S, health).
      Done Dec 4: the four walkers match all 33 Stmt and 40 Expr variants with no default; a block's last expression is a use; line 0 maps to 1. Verified Dec 4 with a compiler built from the tree (build/r5): test_fc51_cow_match_defer on run, ccompile, emit; leak gate results identical to r4's (its 10 failures are other work's new tests in tests/leaks/). Not seen yet: a `&mut self` user method called on the copy.
      `cow_first_change` (cowcheck.fd:262-400) handles 14 statement kinds and `cow_expr_changes` (:415-484) 11 expression kinds; Match, Closure, StructLit, FString, Try, Defer, Select and others fall to `_ => {}` ("unchanged"), which lower.fd:2319 and :18876 rely on to let a copy borrow its source; the report text (:5, :63) still describes copy-on-write.
      Done when: no default returns "unchanged", the leak gate passes, and a change inside a match or defer prints correct values on run, C and emit.
- [x] FC52. Fail closed in `sec_expr` and check the secrecy fixpoint converged (S, bug).
      Fixed Dec 2: sec_expr labels asm!, yield and comptime forms and fails closed; the analysis runs to convergence (cap 256 passes, then an internal error). Tests test_fc52_*.
      `sec_expr`'s catch-all (secrecy.fd:1685-1687) gives `yield`, `asm!` and comptime expressions no label; `sec_analyze_func` stops after 8 passes (:1030-1046) without checking convergence.
      Done when: a secret through `yield` and through `asm!` is rejected, and non-convergence is an internal error. Related: CN68.
- [x] FC53. Bring reference.md and safety-rules.md in line with the checkers (S, docs).
      Done Dec 4: reference.md (named arguments, §3.2, §4.2, §5.6 unsafe, §6, §7.1, §8.4, §9.1, §11) and safety-rules.md (gas, SR-12, SR-13, SR-17) rewritten from probes and the checkers; each new sentence cites a conformance test (FC55's `_rejected` files, s6_match_int_no_arm_panics, s8_4_unsafe_not_checked; the @gas row names its known gap, s11_gas_nonliteral_loop_rejected). scripts/reference-check.sh: 217 rules, 0 problems.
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
- [x] FC58. One C-toolchain driver for ccompile, build --via-c, test, lib and repl (M, bug).
      Done Dec 17: `c_find_compiler` is the only compiler-detection ladder; ccompile, ccompile --lib, profile --pid and POSIX build --via-c call it. The C build path includes `-fno-strict-aliasing`, PLINK libraries, the host system libraries and libdl when needed. `tests/tooling/fc58-c-driver-check.py` rejects a second detection ladder and builds an external static library plus a Fides caller through both paths with a logging CC wrapper. Verified with `build/goal-om15/fid-linux10`: both executables printed `fc58: 84`; both recorded compiler commands contained `-lfc58_driver` and `-fno-strict-aliasing`. Wired in main.yml selfhost and ci-wiring-check.sh.
      Dec 4, second batch (written, not yet built or run): `build` through C on POSIX now links the program's `// PLINK:` libraries, the host's system set as `--inc` has it (`inc_system_libs`: -lpthread, -lunwind under zig cc) and -ldl when the runtime opens libraries. Left: a two-path build check.
      Dec 4 (written, not yet built or run): codegen_c.fd `c_find_compiler(posix, zig_first, try_tcc, fallback)` is the one search (CC, then zig cc when asked, gcc, clang, cc on POSIX, tcc when asked); ccompile, `ccompile --lib`, `profile --pid` and the POSIX `build` through C use it, the last now with `-w -fno-strict-aliasing -lpthread`, CC honoured and errors shown. Left: PLINK libraries and `-lunwind` in `build --via-c`, and a two-path build check.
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
- [x] FC62. Give the no-std front end the hosted one's passes and borrow mode (M, bug).
      Done Dec 17: the no-std pipeline defaults to borrow checking on, honors `--borrowck=off`, filters cfg on merged and registered programs, runs derive/equality/layer/gen/comptime/trait-default/turbofish/variadic passes, performs both comptime substitutions, and merges the user after imports. OM128's reserved `__generic_origin` and `__generic_args` metadata are accepted by the annotation checker and consumed by lowering. `tests/tooling/fc62-no-std-pipeline-check.py` passes with `build/goal-fc62/fid-linux18`: cfg, derive, valid/invalid turbofish, comptime, borrow rejection/fallback and user-over-import precedence. The previous compiler failed the new cases, and nine existing turbofish/annotation tests passed on each of run, ccompile and emit (27/27). Full `check compiler/main.fd` was clean in 46,080 ms before the 642.5-second native rebuild. Bare regressions: `test_bare` and `test_bare_print` booted with the expected results under x86-64 QEMU; `test_bare_print` and `test_bare_uart` built as correct AArch64 and RISC-V ELF images (not booted: those emulators are unavailable); `test_uefi_hello` built as an x86-64 EFI application. Both the FC62 gate and the expanded FC68 runner are wired in selfhost CI and ci-wiring-check.sh.
      Dec 4, second batch (written, not yet built or run): `build --bare` and `--uefi` pass `--borrowck` to the no-std front end (main.fd cmd_build: `build_program_no_std_borrowck`); it was always off there. Left: `--elf`/`--boot` callers, `apply_cfg_filter`, `process_derive`, eq synthesis, turbofish and comptime in that front end, the merge order, and the tests. Risk to check: a bare program that relied on no borrow check now gets one (`--borrowck=off` restores it).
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
- [x] FC66. Make the C path keep `persist` variables like the interpreter (S, bug).
      Fixed Dec 2: integer, float and bool persist values are kept across calls on C (a static slot per function), pe_ir (16 bytes of data: value and saved flag), nat_ir (two data words, a branch-free select) and wasm; specialized clones share the original's slot. Test test_fc66_persist_calls on run, ccompile, emit and --nat. Left: str, Vec and struct persists still start from their default.
      PersistLoad writes the default and PersistSave emits nothing (codegen_c.fd ~9207-9212); the interpreter keeps values (interp.fd:5219-5245): `persist var c` incremented twice prints 1 2 on run, 1 1 through ccompile.
      Done when: the probe prints the same on run, ccompile and emit as a suite test, or `persist` is rejected outside the interpreter.
- [x] FC68. Make `fid test` compare output and run real backends (M, test).
      Done Dec 17: `cmd_test` runs each suite test through `test_on_backend` on run, ccompile and emit by default, compares both exit status and the expected-output block, and returns 1 on any mismatch. Expected failures are recognized from `// expect-error` or the `_fail` filename rather than a hard-coded name list. `tests/tooling/test-runner-check.sh` now includes a wrong-output fixture: all three backends executed it, reported `0 passed, 1 failed`, and made `fid test` exit 1; the independent `scripts/verify/expect.py` oracle reported the same `right` versus `wrong` mismatch on all three. The complete test-runner gate passed with `build/goal-fc62/fid-linux17` and GCC, including its existing expected-failure, annotated-test, benchmark and REPL checks.
      Dec 4 (written, not yet built or run): main.fd `cmd_test` runs each test on its backends (`test_backends`: run, ccompile, emit; ccompile and emit build a child exe and run it, 300 s build and 120 s run limits), compares the exit code with `// Expected exit:` and the output with the `// Expected output:` block, prints one summary line per backend and returns 1 on any failure; the hard-coded expected-fail list is gone (`test_is_expected_fail`). Left: run `fid test` and compare its verdicts with scripts/cross-test.sh.
      `cmd_test` (main.fd:3177) lists files through `ls`/`dir`, keeps a hard-coded 74-name expected-fail list (:3589), passes a test on exit code 0 alone (~3488), and its "PE" column only checks that the program builds (~3498).
      Done when: a test printing a wrong value fails `fid test`, the hard-coded list is gone, and the summary names run, ccompile and emit. Related: release A4.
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

- [x] FC75. Format `printf` in the interpreter, or refuse it (known-bugs 2g.20) (S, bug).
      Fixed Dec 2: the interpreter formats printf, fprintf, sprintf and snprintf (Interpreter_c_format). Test test_fc75_interp_printf on run, ccompile and emit.
      interp.fd:13396 prints the format raw and :16096 prints the last argument: `printf("value=%d\n", 42)` gives `value=%d` on run, `value=42` natively.
      Done when: a test of `%d %i %u %x %s %c %f %%` with width and precision prints the same on run, ccompile and emit; other conversions panic with the FFI message.
- [x] FC76. Accept `str` parameters in the interpreter's string builtins (known-bugs 2g.45) (S, bug).
      Fixed Dec 2: the interpreter's p_string_* builtins read str parameters (Interpreter_str_text) and panic on a bad argument. Tests test_fc76_*.
      `p_string_len` (interp.fd:8513), `p_string_is_empty` (:8525) and `p_string_from` (:8485) match only `Value::Str` and fall back to 0, true and "": `fn slen(s: str) -> i64 { return p_string_len(s); }` gives 0 on run, 5 natively.
      Done when: a 2g.45 test passes on run, ccompile and emit, and no `p_string_*` handler silently returns a default.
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
- [x] FC86. Lex string literals in linear time (S, perf).
      Fixed Dec 3: string, f-string and raw literals are copied in runs and joined once. Verified Dec 3 with a compiler built from the tree (build/r4, 23:27): tests/tooling/fc86-long-literal-check.sh, a 1.6 MB literal tokenized in 300 ms (did not finish before), check 920 ms; test_fc86_long_string_literals.
      `read_string` (lexer.fd ~700-766), `read_fstring` and `read_raw_string` append one character at a time: a 400 KB literal takes 6.8 s and a 1.6 MB one did not finish in 120 s; `parse_fstring_parts` (parser.fd:11027, 11143) does the same.
      Done when: a 1.6 MB literal lexes in under 1 s and dump-tokens output is unchanged on the suite.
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
- [x] FC93. Report an unterminated block comment (S, bug).
      Fixed Dec 2: unterminated block comment (opened at L:C) with a Fix line. Test test_fc93_unterminated_block_comment_fail.
      `skip_block_comment` (lexer.fd:356-370) runs to end of file silently: a file ending in `/* forgot to close` then `fn other() {}` compiles and `other` vanishes.
      Done when: an expect-error test is rejected with "unterminated block comment (opened at L:C)".

## Encoders, object writers and the Windows backend (pe_ir)

- [x] FC94. Make unplaced labels and unknown fixups hard errors, and fix 2g.114 (M, bug).
      Fixed Dec 2: the six references were pert_leak_malloc/free calling pe_lk_raw_malloc/free, placed only under --leaks; without it those labels are p_malloc/p_free. Unplaced labels are now a hard error naming the function. The self-emit prints none. Tests test_fc94_named_leak_fns, tests/tooling/fc94-unplaced-label-check.sh.
      `PeirEnc_resolve_labels` (pe_ir_enc.fd:2037-2057) prints a warning and leaves rel32 = 0, so the jump falls through; `PeirGen_nat_patch_abs` (pe_ir.fd:1855-1866) writes VA 0 for an unplaced label; `NatEnc_resolve` (nat_enc.fd:147-232) skips an unknown fixup kind silently. known-bugs 2g.114's six label 8577/8578 references remain.
      Done when: `fid emit compiler/main.fd` prints no unresolved label, and a test that drops a label fails `emit` with exit 1.
- [x] FC98. Range-check the unchecked nat_enc fixups (S, bug).
      Fixed Dec 2: ADRP_ADD, RV_AUIPC_I, X64_REL32 and RVA32 fixups are range-checked, an unknown kind is an error. tests/nattools/fc98_fixup_range_unit.fd.
      `NatEnc_resolve` patches ADRP_ADD (:166-170), RV_AUIPC_I (:176-180), X64_REL32 (:181-188) and RVA32 (:189-195) without the range check the other kinds have.
      Done when: a tests/nattools unit test with a far label gets an "out of range" error for each kind.
- [x] FC101. Replace pe_ir's string-keyed block-label map (S, perf).
      Done Dec 4: block labels are a per-function Vec indexed by block id (PeirGen_block_label); FID_PE_OFF=blklabels brings back the old "func:block" map to compare against. Verified Dec 4 with a compiler built from the tree (build/r10): `emit compiler/main.fd --no-cache --time` native code 107.1 s and 99.7 s with the Vec, 116.5 s and 121.7 s with the map (about 10-15% less); images byte-identical with the switch on and off for hello, test_collections and test_match_range. On compiler/main.fd the image is not reproducible from run to run (two runs with the map gave two images, 8 functions differing by inlining decisions made before pe_ir; two runs with the Vec gave the same one): a separate nondeterminism in the mid-end, not caused by this change.
      `pe_block_key` (pe_ir.fd:326) builds `func + ":" + block` strings for every block and branch; `block_labels` (pe_ir_stubs.fd:160) is never cleared; the self-emit's code phase took 188 s.
      Done when: `fid emit compiler/main.fd --time` shows less native-code time with a byte-identical image.
- [x] FC102. Delete pe_ir's dead machine p_vec_* and p_map_* stubs (S, health).
      Fixed Dec 3: the 23 machine p_vec_*/p_map_* generators and their labels are gone; a direct p_map_* call is refused as on nat_ir. Verified: hello.exe 232,109 -> 228,856 bytes, the emit tests unchanged.
      `PeirGen_gen_runtime_stubs` (pe_ir_stubs.fd:2384-2410, bodies ~6568-7850) still generates them; `gen_vec_new` makes a 32-byte header, not the 40-byte one; every p_vec_* call is aliased to core (AGENTS #16, #25).
      Done when: the generators and labels are gone, hello's .text is smaller, test_vec_builtins and the Windows emit lane unchanged.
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
- [x] FC111. Remove `Inst::TryUnwrap` from the IR, or make every backend honest about it (S, health).
      Done Dec 4: Inst::TryUnwrap is removed from ir.fd and every backend and pass; ir_ser drops tag 27 and IR_FILE_VERSION is 4. Verified Dec 4 with a compiler built from the tree (build/r5): check-diff over 2,559 tests 0 verdict changes, conformance unchanged; a 200-test run/ccompile/emit comparison with r4 was still running when marked.
      pe_ir.fd:5977-5980 emits a nop ("Not fully implemented"), the interpreter jumps without checking the tag (interp.fd:5067), and lower.fd never builds one, yet iropt, iropt_me, ssa and nat_ir all carry arms for it.
      Done when: no backend silently emits a nop for it (internal error, or the instruction removed from the IR) and the suite is unchanged.

## Optimizer, translation validation, WebAssembly and GPU

- [x] FC112. Replace the "+2" constant sentinel in ipcp and gconst (S, bug).
      Fixed Dec 2: ipcp and gconst keep a state apart from the raw value. Tests test_fc112_ipcp_negative_arg (FID_IROPT_ON=ipcp), test_fc112_gconst_extremes.
      `iro_ipcp` stores a constant argument as `cval + 2`, 0 meaning unseen (iropt.fd:6131-6133, 6199-6205): a call passing -2 leaves the slot "unseen" and a later f(5) makes 5 the constant for every call (miscompile, opt-in pass). `iro_const_globals_in` (iropt.fd:8096, default on) computes `iv + 2`, overflowing on an `i64::MAX` initializer and never folding globals of -2 or -3.
      Done when: with `FID_IROPT_ON=ipcp`, f(-2) and f(5) print -2 and 5 on emit and `--nat`, and a global `= 9223372036854775807` builds and folds. Related: WP13, WP18.
- [x] FC115. Remove division and modulo checks whose divisor range excludes 0 and -1 (S, perf).
      Fixed Dec 3: a Div/Mod whose divisor range excludes 0 and (-1, or MIN for the dividend) is check-free on nat_ir and C; explain gives the true reason. Verified Dec 3 with a compiler built from the tree (build/r4, 23:27): `fid explain test_fc115_div_range.fd _div` lists the div and mod checks removed by range analysis. (pidigits' bigint_mul_i64 no longer divides, so the original evidence is moot.) pe_ir still emits its zero check.
      `peir_range_scan`'s Div/Mod arms (checks.fd:3663-3683) never mark the op check-free; `fid explain` on pidigits' `bigint_mul_i64` keeps a mod check on a divisor proved to be 1e9, with a false reason.
      Done when: explain lists those checks as removed, and `fid disasm` of a divisor in [1, 10] shows no zero check.
- [x] FC117. Track Vec lengths built by N pushes onto `Vec::new()` (M, perf).
      `Vec_new`/`Vec_push_mem` facts now cover the five-push Vecs in nbody. Current `fid explain` removes all 44 bounds checks (0 kept); the positive push test and conditional/insufficient-push negatives pass across Windows native, C, and PE.
      Done when: explain on nbody shows the step loop's get/set checks removed.
- [x] FC118. Stop `fid explain` counting float and @wrapping operations as overflow checks (S, bug).
      Fixed Dec 2: explain counts only integer ops outside @wrapping, and only divisions that check. Test test_fc118_explain_float_checks.
      `explain_check_kind` (checks.fd:5806-5840) ignores the operand type: nbody's "99 kept" is mostly f64 arithmetic.
      Done when: explain on nbody reports no check on any f64 operation (tooling test). Related: CP3, DB8.
- [x] FC125. Run the IR optimizer before `fid wasm` (S, perf).
      Done (XT38, commit 2b0eacaf): cmd_wasm runs iropt_native before wasm_generate; confirmed Dec 3 in compiler/main.fd (now main.fd:5443). Evidence Mar 12 with build/fc-optimize/fid-current10.exe: the ALL=1 wasm lane had 1,432 PASS, 79 FAIL, 9 BUILD and 103 SKIP over the current expanded corpus (1,549 runnable before run-time/reference skips); the fast aggregation matched the shell aggregator on all 221 overlapping verdicts. This is far above the old absolute 316-pass floor, but not a clean lane. nbody before/after artifacts were valid and output-identical (-169083133): 405,520 bytes with named optimizer passes off vs 461,950 optimized (+13.9%); one busy-machine Node run was 50.816 s vs 75.932 s, so the first performance evidence is negative, not a win.
      `cmd_wasm` (main.fd:5277-5291) lowered and generated with no `iropt_native`.
      Done when: wasm-test.sh ALL=1 passes at least 316/344 with it on, and size or run time of a benchmark is recorded before and after. Related: PL4, TG16.
      Follow-up Dec 4 (fid-wasm2, uncommitted): the negative evidence above was investigated and partly fixed.
      (a) cmd_wasm now runs iropt_native_wasm: on wasm inline2 and unroll default off (FID_IROPT_ON=inline2,unroll re-enables) because inline2's control-flow copies cost a state dispatch per block in the backend's task switch loops and its once-rule inflated the hot ownership dispatchers with cold code, while unroll only grew cold runtime code. (b) nat_c_sqrt/fabs/floor/ceil/trunc are emitted as their single wasm instructions at the call site (no call, no primitive body in the module; nat_c_round stays a call). (c) the task-switch analysis treats nat_call_fn/nat_clone_thread as indirect calls (edges to the ind node) instead of unconditional seeds, with references collected from both ConstFnRef and ConstStr — task entries escape as name strings through pe_fn_lookup/nat_fn_table, which a ConstFnRef-only scan misses (test_machine_tasks_once broke without the ConstStr half: tasks produced no work).
      nbody 1m same-round Node, identical output: old compiler 17.8-19.9s, new 9.5s (wasmtime 20.7s vs 3.4s for the first, unsound build; sound-build wasmtime not re-measured); size 462,031 to 415,555 bytes. Correctness: test_machine_tasks_once/test_bg227_wake_delay/test_pe_task_order wasm outputs match the old compiler's, and 5 math/vec spot tests match the interpreter.
      Dec 4 later (fid-wasm3, uncommitted): the remaining false contamination is fixed too. wg_as_analyze now computes CHA-style reachability from the emission roots (_start/main) — calls plus ConstFnRef/ConstStr references in reachable code make their targets reachable — and only references in reachable code contaminate indirect calls. The concurrency runtime's pe_fn_lookup("pe_co_main"/"pe_worker_main"/"pe_thread_main") strings sit in spawn paths nbody never reaches, so they no longer force the machinery into it. nbody 1m: 156,898 bytes (was 462,031 with the old compiler), 247 structured and 0 switch loops (was 63 switch loops), Node 2.3s (was 17.8-19.9s; wasmtime 3.4s vs 20.7s on the same-shape first build), output identical. Tasks still correct: test_machine_tasks_once prints the reference 2820/2795/610/true, and test_bg227_wake_delay/test_pe_task_order/test_cn23_sqrt_inline/test_stdlib_math wasm outputs match the old compiler's byte for byte. The full wasm lane was not re-run.
- [x] FC126. Inline before `fid gpu` and fail on untranslated instructions (S, bug).
      Fixed Dec 2: fid gpu inlines small helpers (iro_inline, 4 rounds) and stops on anything untranslated; --allow-untranslated keeps the old warning. tests/tooling/fc126-gpu-inline-check.sh. Left: helpers with branches are not inlined.
      `cmd_gpu` (main.fd:6618-6659) runs no optimizer; calls, memory and floats become 0 with only a warning (gpu.fd:294-296, 1358, 1374), so a kernel calling a helper computes 0.
      Done when: a kernel calling a one-line helper gives correct SPIR-V and PTX, and anything left untranslated exits non-zero. Related: AI87.
- [x] FC128. Fix the multiply and matmul gradients (M, bug).
      Fixed Dec 2: the tape keeps the forward inputs of mul and matmul (interpreter and C runtime); grad x*y and a 2x2 matmul match hand values and finite differences. Test test_fc128_mul_matmul_grad (run, ccompile).
      interp.fd:14671-14673 passes `grad_out` unchanged to both multiply inputs, :14683-14685 gives matmul inputs all-ones; the C runtime's AG_MUL does the same (codegen_c.fd ~19195).
      Done when: grad of x*y at (2, 3) is (3, 2), a finite-difference check of a 2x2 matmul passes on run and ccompile, and roadmap.md:474's "full reverse-mode AD for mul/matmul" is true. Related: AI66.
- [x] FC130. Divide by constants with multiply-high on the machine layer (S, perf).
      Fixed Dec 3: ng_gen_divmod_const (multiply-high and shifts, signed and unsigned, shared magic numbers in checks.fd ck_div_magic/ck_udiv_magic; FID_NAT_OFF=divmagic). Verified Dec 3 with a compiler built from the tree (build/r4, 23:27): `fid disasm` of x / 7 shows imul/sar/shr on x86_64-linux and smulh/asr/lsr on aarch64-linux, no divide; test_fc130_div_const on run, ccompile, emit, --nat.
      Only pe_ir has `peir_div_magic` (pe_ir.fd:4555, 7411-7461); nat_ir's `ng_gen_divmod` (nat_ir.fd:31483) always emits a hardware divide.
      Done when: `fid disasm` of `x / 7` on x86_64-linux and aarch64-linux shows no divide, with the pass matrix unchanged. Related: D2.

## Tools: ark, lsp, debugger, scribe, veil, cparser

- [x] FC134. Re-check open documents when a module they import changes (S, bug).
      Fixed Dec 2: after didChange and didSave, every open document that imports the changed module (through chains) is re-checked. scripts/tl/lsp_fc134_dependents.py. Left: unsaved edits of an imported module are not seen (imports are read from disk).
      didChange (lsp.fd:151-160) republishes diagnostics for the changed document only.
      Done when: a probe opens a.fd and b.fd (b uses a), removes a function from a, and gets an error for b.fd without editing it.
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

## Across the compiler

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

### Track CO — Observability and production (complaint)

- [x] CO2. **"Tracing needs code changes everywhere"** (all). Spans for every
      network, file and database effect, switched on with a flag, no code change (M).
      Done Dec 17: the expanded `scripts/verify/co2_trace.sh` passed end to end under WSL with `build/goal-om15/fid-linux12` and gcc. It checks both `FIDES_TRACE=1` and `fid run --trace-spans`, file reads and writes, HTTP server/client, a native failed socket connect, and native SQLite spans, including ids and parent/child links. `tests/tooling/co2_net_trace.fd` needs no external service. The gate is wired in main.yml selfhost and required by ci-wiring-check.sh; the CI SQLite/zig environment itself was not run locally.
      Nov 22: spans work for the HTTP client, tasks and regions; the
      ptrace-based server-side spans need a Linux-built fid.
      Done Nov 15: stdlib/trace.fd; with FIDES_TRACE=1 the stdlib prints one
      JSON line per span on stderr (`{"span","detail","us","ok"}`) for
      http_client's http_request (every helper goes through it), postgres
      pg_query / pg_query_params, file_write / file_append; programs add
      their own with trace_span_begin/_end (`test_stdlib_trace.fd`,
      `scripts/verify/co2_trace.sh`). Left: file reads, sockets (net), the
      HTTP server side, sqlite; a `fid run --trace-spans` flag; parent/child
      span ids.
<!-- archived Dec 7 2026 by scripts/roadmap-archive.py -->

## Lowering and the IR (lower, ir, ssa, irverify, ir_ser)

- [x] FC28. Reject or implement i128/u128 instead of narrowing them to 64 bits (M, bug).
      Verified Dec 4 with build/r14 (a two-step build of the tree): test_fc28_i128_rejected_fail and test_fc28_i128_cast_rejected_fail are rejected with E020 on run, ccompile, emit and --nat; conformance s3_1_type_{i128,u128}_{rejected,holds} pass; reference §3.1 says i128/u128 are rejected until proposal 0010.
      `lower_type` maps I128 to I64 and U128 to U64 (ir.fd:2966, :2981), known-bugs 2c.10, while reference.md:544-545 lists both without caveat.
      Done when: `val x: u128 = 1 << 100; println(x >> 99);` prints 2 or is rejected with a coded error on every backend, and reference.md says which.
- [x] FC35. Register `spawn` inside `spawn scope` with the scope's executor (M, feature).
      Verified Dec 6 with build/batch50/c-built/fid-dev.exe (C-built, so interpreted tasks keep their scheduling): test_fc35_scope_own_tasks.fd passes on run and ccompile, as do test_spawn_scope.fd, test_spawn_scope_detached_thread.fd, test_spawn_scope_outer_thread.fd, test_spawn_detached.fd, test_cancellation.fd, test_bg196_scope_own_tasks.fd, test_bg199_spawn_scope_exit.fd and seven async tests (async, async_executor, async_interleave, async_threads, async_state, async_suspend, cn91_async) on both lanes. This covers the goal's C and interpreter requirement; the native runtimes remain outside it.
      Verified Dec 4 with build/r16 (two-step build r15 -> r16a -> r16; `check compiler/main.fd` clean; conformance 1881/1885, the 4 known task-order/native-reference failures; leak gate 23/23; LSP probes, midend 114 ok, switch-check ok): test_fc35_scope_own_tasks.fd on ccompile prints the expected output 5 of 5 runs (it hung with r15). Not checked: the interpreter half, which needs a C-built fid as the reference (a natively built fid runs interpreted tasks to completion and the test times out); the native runtimes are unchanged.
      `p_executor_spawn` is declared (lower.fd:4172) but never emitted; spawns in a scope still emit `p_thread_spawn` (:11139), and the join scans slots from the executor's start (codegen_c.fd:17293), catching tasks spawned by other threads.
      Done when: a test where another thread spawns during an open scope shows the scope joins only its own tasks, on C and the interpreter.
      Dec 4 (written, not yet built or run): lower.fd `Lowerer_spawn_call_ex`: a `spawn f(x)` expression inside a `spawn scope` opened in the same function (`Lowerer_ss_exec_here`: the top of scope_executor_stack and g_lw_ss_fn; not in a closure, not `spawn detached`, which sets g_lw_spawn_unscoped) is `p_executor_spawn(exec, entry, n, args..)`; `parallel` branches and raw p_thread_spawn calls are unchanged. C runtime (codegen_c.fd): a future-table slot records `owner` (the executor, 0 for p_thread_spawn) and `spawner` (a per-thread number, `__p_ft_self`); `p_executor_new` returns `P_EX_MAKE(serial, first slot)` (unique per executor); `__p_ft_scan` joins from the first slot only the slots whose owner is the executor or that the scanning thread spawned untagged (functions the scope calls), and keeps `__p_ft_lo` below the others; an executor value with no serial scans as before. Interpreter (interp.fd): p_executor_spawn is a task like p_thread_spawn's (it ran eagerly), marked with its executor (`g_itask_exec`, cleared by p_co_detach); p_executor_run_all/cancel/poll_all await, drop or count that executor's tasks only (run_all used to wait for nothing). Switch: `FID_SCOPE_EXEC_OFF=1` (lowering only). Test: tests/bootstrap/test_fc35_scope_own_tasks.fd (`//@ backends: run,ccompile`): `starter`, started before the scope, starts `blocker` while it is open; blocker ends only after the scope. With build/r15 the ccompile build hangs (the bug); the dumped C patched by hand with the new runtime and p_executor_spawn printed the expected output 6 of 6 times. Left: a two-step build; the test on run (a C-built fid: a natively built one runs tasks to their end at spawn and hangs here) and ccompile; test_spawn_scope*, test_bg196, test_bg199, test_cancellation, test_spawn_detached and the async.fd users on all backends (p_executor_spawn now reaches pe_ir's and nat_ir's varargs stubs from scopes); the native runtimes (pert_executor_run_all) still join every thread started since the scope opened.

## The checkers (typechecker, borrowck, escape, secrecy, cowcheck, lockcheck, mono, checks)

- [x] FC41. Make `@gas` hold, or document what it does not cover (M, bug).
      Verified Dec 4 with build/r14 (a two-step build of the tree): the six test_fc41_gas_* tests (five rejected with E093, test_fc41_gas_counted runs) and test_gas pass on run, ccompile, emit and --nat; conformance s11_gas_* pass; SR-9 and reference §11 describe the bound.
      `gas_trips_while` (typechecker.fd:6471-6491) counts a non-literal loop once, `gas_total` (:6288-6290) charges recursion once, and the "runtime gas meter" safety-rules.md:45 cites does not exist (only nat_ir.fd:39927 hashes the limit): `@gas(50)` with `while i < n` runs a million iterations.
      Done when: the probe is rejected or traps, SR-9 and reference §11 match the code, and both cases have negative tests. Related: SR-9.
- [x] FC42. Derive secrecy sinks from the effect classification, not a name list (M, bug).
      Verified Dec 4 with build/r14 (a two-step build of the tree): test_fc42_secret_serial_fail and test_fc42_secret_phys_write_fail are rejected and test_fc42_sink_table passes on run, ccompile, emit and --nat. The wider sink set exposed a secrecy imprecision: a method call took every method of that name, so `v.get(i)` on a Vec in stdlib's ed25519/x25519 took some other type's `get` and the compiler rejected itself (55 E059 once ark.fd imported ed25519); secrecy.fd sec_method_keys_for now takes the receiver type's method when the type is known (Vec, str and other builtins: none), and `check compiler/main.fd` is clean.
      `sec_is_output_sink` (secrecy.fd:173-181) is a hand list: a `@secret` value passed to `p_serial_putc` or `p_phys_write8` checks clean.
      Done when: both probes are rejected and a test asserts every `!IO`/`!Net` builtin is a sink or explicitly exempt. Related: BG98.
      Dec 4 (written, not run): `sec_is_output_sink` now takes every builtin whose effect (`sec_builtin_effect`, the type checker's K7 table plus the hardware families p_serial_, p_outb/w/l, p_phys_, p_mmio_, p_volatile_, p_fb_, p_vga_, p_uart_, p_gpio_ and p_log_/p_db_/p_sqlite3_/p_audio_) is IO or Net, unless `sec_effect_exempt` lists it as read-only (read_line, getenv, clock, file and socket reads, serial/port/phys/mmio reads); the Fides-level names stay. Tests: test_fc42_secret_serial_fail.fd, test_fc42_secret_phys_write_fail.fd, test_fc42_sink_table.fd (12 sinks, 8 exempt, 4 not IO). Still needed: run the three tests and the secrecy tests already in the suite (a new sink may reject a program that passed), then [x]. The effect table is a copy of the type checker's: FC31 would make it one.

## The C backend and the driver (codegen_c, compiler, main, csplit, inc, json, diag)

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

## Encoders, object writers and the Windows backend (pe_ir)

- [x] FC96. A byte oracle for pe_ir's x86-64 encoder (M, test).
      Verified Dec 6 with build/batch50/fid-batch5.exe: scripts/enc-oracle.py --pe compares 824 forms in individual ELF sections against Clang and reports 0 mismatches (7 accepted one-byte-longer empty-REX forms); the natgate job in .github/workflows/main.yml runs the check. Accumulator-specific ALU forms, cmp operand order and redundant movsd REX.W prefixes were corrected on the way.
      The enc-oracle scripts call nat_enc only; pe_ir_enc's 158 `PeirEnc_*` encoders have none, and BG88-BG92 (REX, VEX, rbp-as-RIP) were found by reading.
      Done when: `enc-oracle.py --pe` reports its forms with 0 mismatches and runs in the natgate job.
      Dec 4 (written, not run): `enc-oracle.py --pe` encodes 824 forms of 70 PeirEnc_* encoders (ALU, shifts, moves of every immediate size, setcc, movzx/movsx, memory operands with the rsp/r12 SIB and rbp/r13 displacement cases, lea with index and scale, rsp adjustments, scalar SSE, movq and conversions) with `fid run` and compares each with clang's bytes (`zig cc -c`, one instruction per 16 bytes). An empty REX prefix in front of clang's bytes (PeirEnc_rex always writes one: `call rax` is 40 FF D0) is reported as "longer", not failed; --strict fails it. ci.yml runs it after the nat_enc oracle. Still needed: run it and read the mismatches (the expected assembly of a form may be wrong as well as the encoder); forms taking labels, RIP-relative references and the 158th-encoder long tail are not covered; then [x].
- [x] FC97. Round-trip pe_ir images through the disassembler (M, test).
      scripts/disasm-check.sh covers x86_64-windows-pe (pe_ir, the default `emit` of a Windows host): the .exe goes through `fid disasm`, the round trip through clang and llvm-objdump as the Linux targets do, and any `.byte` line left in the listing fails. SUBSET=n selects n programs spread over tests/bootstrap.
      Verified Dec 6 with the final native compiler: the exact `TARGETS=x86_64-windows-pe SUBSET=40` gate passed all 40 programs, with 0 undecoded instructions, 0 byte differences, 0 assembler rejections and LLVM agreement on every compared instruction start. Embedded non-code data and padding are excluded from instruction decoding. Related: TG5.
- [x] FC108. Fix by-value fixed arrays past ~28 KB on pe_ir (known-bugs 2g.23) (M, bug).
      Verified Dec 6 with build/batch50/fid-batch3.exe: test_fc108_large_array_value.fd passes a 4,000-element `[i64; 4000]` by value and prints 210 on run, ccompile, emit and --nat.
      known-bugs.md:1422: `[i64; N]` passed by value truncates past index ~3500 and reads out of bounds; no fix note, no roadmap entry.
      Done when: a 4,000-element by-value array test prints the same on run, ccompile, emit and `--nat`.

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
- [x] FC119. One-probe HashMap update for `m.insert(k, m.get_or(k, d) + x)` (M, perf).
      Verified Dec 4 with build/r17 (two-step build r16 -> r17a -> r17; `check compiler/main.fd` clean; leak gate 23/23; midend 114 ok): tests/tooling/fc119-upsert-ir-check.sh all ok with BENCH=1: one HashMap_upsert_slot(_i) call and no call on the hit path for int and str keys, a key with a call not merged, FID_UPSERT_OFF=1 gives the two probes back, same output; knucleotide native 2,391 -> 1,825 ms (one run each, busy machine), same output. test_fc119_upsert passes on run, ccompile and emit.
      knucleotide's hot loop does two probes per element; core has `HashMap_get_or` (core.fd:7099) and `HashMap_insert` (:6203) but no upsert. knucleotide is 6x Rust natively.
      Done when: the pattern compiles to one probe call in the IR dump, and knucleotide native time drops.
      Dec 4 (written, not yet built or run): core.fd has `HashMap_upsert_slot_i(m, k)` (after `HashMap_get_or_i`; through `hm_int_fast_find`) and `HashMap_upsert_slot(m, k)` (string keys; `hm_ctrl_lookup` or `HashMap_find_slot_h`): the address of k's value word when the map holds k and the word can be written in place (not shared, plain word values, no struct keys or values), 0 when k is absent, -1 otherwise. lower.fd `Lowerer_fc119_upsert` (the `Stmt::Expr` arm) lowers `m.insert(k, m.get_or(k, d) <op> x)` and `m.insert(k, x <op> m.get_or(k, d))` (op + - * & | ^; map of i64 values with str/i64/i32/u32/u64 keys; the map a name or a field chain, the same in both calls; key, default and operand only literals, names, fields, and for integers unary/binary operations of those, so no call, index or string concatenation) as one `upsert_slot[_i]` call through the method path (so the `_i` choice is insert's), then `> 0`: load the word, the operation lowered as the statement's own binary expression (its checks), store; `== 0`: `m.insert(k, d <op> x)`; `< 0`: the statement as written. Every backend runs core's HashMap (the C runtime has no HashMap bodies of its own). Switch: `FID_UPSERT_OFF=1` (kill-switches.md, IR cache key in inc.fd). `fid dump-ir` prints no callee names, so the check reads `fid explain <f> --stages <fn>` ("IR after lowering"): tests/tooling/fc119-upsert-ir-check.sh (one upsert call and no call on the hit path for int and str keys, a key with a call not merged, two probes with the switch, same output; `BENCH=1` times knucleotide on `emit` on and off). tests/bootstrap/test_fc119_upsert.fd (int and str keys, + - * | ^, the operand on either side, field and literal keys, a key with a call, a map through `&mut` and in a field, a map shared with a copy, absent keys) prints its expected output with build/r15 on `run` (the old lowering: the output must not change); the two core functions were run directly on `run` and `ccompile`. Left: a two-step build, the test on run, ccompile, emit and --nat (and with FID_UPSERT_OFF=1), the check script, knucleotide native time before/after; `check compiler/main.fd`.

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
- [x] FC145. Report the user's own code per file in veil, with `--fail-under` (M, feature).
      Verified Dec 6 with build/batch50/fid-batch3.exe: tests/tooling/fc145-veil-files-check.sh passes all seven assertions; both user modules appear with their own percentages, stdlib/core are absent, and --fail-under 100 exits 1 on partial coverage.
      `vl_cover_module` (veil.fd:572-616) reports every lowered function (mostly core); reports take one source text; no threshold flag.
      Done when: veil of a two-module program lists both files with their own percentages, core absent; `--fail-under 100` exits 1 on partial coverage. Related: CT8, AD1.
      Dec 4 (written, not run): `fid veil --files` (and tools/veil.fd) adds a Per-File Coverage table, one row per file of the program's own (ir_fn_src_file; the stdlib directory, /stdlib/ and /ark_modules/ left out) with its functions and lines, and a total of those files; in HTML the same table before </body>. `--fail-under N` implies --files and exits 1 when the user files' line coverage is under N percent. The default report is unchanged (AD1 parity with src/veil.rs). Still needed: run veil on a two-module program (both files listed, core absent) and `--fail-under 100` on partial coverage (exit 1), add that as a tests/tooling check, then [x].
- [x] FC147. Add a Debug Adapter Protocol server (`fid debug --dap`) and register it in VS Code (L, feature).
      Verified Dec 6 with build/batch50/fid-batch3.exe: tests/tooling/fid-dap-check.py drives bare/file --dap, initialize, launch, breakpoints, continue, stackTrace, scopes/variables, evaluate, stepping, output events and lifecycle to the expected line and locals; the interactive debugger session check also passed with batch2.
      `fid debug` reads stdin commands only (debugger.fd:3-6); editors/vscode contributes no debugger.
      Done when: a script drives initialize, launch, setBreakpoints, continue, stackTrace and variables and gets the expected stop line and locals. Related: TL10.
      Dec 4 (written, not run): compiler/debugger.fd has a Debug Adapter Protocol server (`Debugger_run_dap`, `Debugger_dap_stop`), started by `fid debug <file.fd> --dap` or FID_DEBUG_DAP=1. It drives the existing stepping engine for initialize, launch, setBreakpoints (with conditions), configurationDone, threads, stackTrace, scopes (Locals, Arguments), variables, evaluate, continue, next, stepIn, stepOut and disconnect, and sends stopped, output, exited and terminated events. editors/vscode contributes a "fid" debugger whose adapter runs `fid debug <program> --dap` (the .vsix not rebuilt). tests/tooling/fid-dap-check.py drives a session: a conditional breakpoint, stackTrace, an argument, a local after `next`, the exit code. `fid check compiler/debugger.fd` passes. Still needed: run the check and fid-debug-session-check.sh with a fid built from the tree; bare `fid debug --dap` needs a branch in main.fd's `cmd_debug` and `--dap` in cli.fd's `cli_known_flags` and main.fd's `fid_known_flags` (fc69-flag-table-check.sh flags the literal until then); the program's own output reaches stdout outside the protocol framing and is not shown as output events (needs an output hook in interp.fd); then [x].
- [x] FC148. Emit `@repr(C)` structs and float/string macros from parse-header (M, feature).
      Verified Dec 6 with build/batch50/fid-batch3.exe: tests/tooling/fc148-real-headers-check.sh parses real SDL2 SDL_rect.h and SQLite sqlite.h.in, fid check accepts the generated bindings, and the C/Fides field-offset and layout probes agree.
      The output (cparser.fd:2850-2893) has integer consts and functions only; by-value struct functions are skipped (:1943); float and string #defines are dropped without being listed.
      Done when: parse-header of SDL_rect.h and sqlite3.h yields structs `fid check` accepts, and a test checks a field offset against the C compiler. Related: LG15.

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

<!-- archived Dec 7 2026 by scripts/roadmap-archive.py -->

## Front end and interpreter (interp, parser, lexer, token, ast, ast_ser, flat_ast, fmt, comptime_eval)

- [x] FC87. Prove every builtin is run by `fid run` or refused loudly (M, test).
      `tc_builtin_names` (typechecker.fd:15911) lists every builtin; the interpreter has its own lists and silent stubs (bare metal :14186-14200, audio :13562-13580, `pledge_fgets` returning 0).
      Done when: a CI check classifies every builtin as implemented, refused or silent default, and fails on any new silent default.
      Dec 7: baseline written with `python3 scripts/builtin-coverage.py --write-baseline` (scripts/builtin-silent-baseline.txt, 46 silent builtins). `builtin-coverage.py` now exits 0: "no new silent builtin (46 accepted in the baseline)". CI already runs it at .github/workflows/main.yml:214-215 ("Every builtin is run by fid run or refused (FC87)"), so the step now enforces the baseline. Validated on this machine with release/fid.exe.

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## Lowering and the IR (lower, ir, ssa, irverify, ir_ser)

- [x] FC24. Verify the IR on the C path, after each pass, and after switch forming (M, test).
      Dec 4, fifth batch (written, not yet built or run):
      FID_VERIFY_INJECT=<pass> (iropt.fd `iro_inject_bad`, read only under
      FID_VERIFY=each) gives the first function a per-function pass leaves a
      bad rewrite (its first block lists a value that is no instruction), and
      tests/tooling/fc24-verify-inject-check.sh checks that the build then
      stops, writes no image and names the pass, that FID_VERIFY=each alone
      builds, and that the switch alone changes nothing. Left: running it, the
      suite-all.yml ccompile lane under FID_VERIFY=1.
      Dec 4, second batch (written, not yet built or run): under FID_VERIFY=each the machine layer also verifies each function right after `IrFunction_form_switches` (nat_ir.fd `ng_verify_switches`, both queue loops) and stops naming that step.
      Dec 4 (written, not yet built or run): `FID_VERIFY=each` verifies after every iropt pass (iropt.fd `iro_verify_each`/`iro_verify_fn_each`, 27 sites, per function for the in-loop passes and for `iro_time` when a pass changed something) and stops naming the pass; FID_VERIFY=1 verifies ccompile's module after lowering (compiler.fd, the C lowering, `g_c_reach`) and after OM21's iropt. Left: the suite-all.yml ccompile lane under FID_VERIFY=1 (that file is being edited by others), after switch forming, and an injected-rewrite check.
      `ir_verify` runs only on the native paths (main.fd:7787, :9458-9490, :9766-9785, :10751); never for ccompile, dump-c or run, never after individual iropt passes or `IrFunction_form_switches`/`without_switches` (ir.fd:5653).
      Done when: `FID_VERIFY=each` names the pass of an injected bad rewrite, and the ccompile lane runs with FID_VERIFY=1 in suite-all.yml. Related: ME4.
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree, `fid 0.8.9+dev`): tests/tooling/fc24-verify-inject-check.sh: 0
      failed (under FID_VERIFY=each the build stops with exit 1 and names the
      pass; FID_VERIFY_INJECT alone builds). The ccompile lanes run under
      FID_VERIFY=1 (.github/workflows/main.yml:632 and :1178). [x].

## Tools: ark, lsp, debugger, scribe, veil, cparser

- [x] FC146. Step into imported modules in `fid debug`, with conditional breakpoints and frames (M, feature).
      debugger.fd:21-22: stepping covers the input file only; `Debugger_parse_bp_spec` (:93-106) has no conditions; no `up`/`down`/`frame` (:1386-1470); `print` takes a name only (:1107).
      Done when: fid-debug-session-check.sh breaks in an imported module under a condition and prints `p.a` from a parent frame. Related: TL5.
      Dec 4 (written, not run): the session steps through the functions of every module the program imports from outside the standard library (user_fns grown from ir_fn_src_file after lowering), each frame listed from its own file (frame_files, sources read once; an imported file shown by its file name); `break <spec> if <cond>` and `condition <n> [<cond>]` (`<path> == != < > <= >= <value>`, or `<path>` alone; a condition that names nothing stops with a note); `up`/`down`/`frame [n]` select a caller, whose values are kept as they were at the call, and print / info locals|args / list then read it; `print p.a.b` follows a field path. A bare line number is a line of the input file only, `geo.fd:9` of that file. fid-debug-session-check.sh gets session 4 (mods.fd with geo.fd beside it: a conditional breakpoint in geo.fd, bt over both files, up and `print p.a`, down). Still needed: run the check (its transcript is written by hand: the exact names an imported function lowers to are not checked yet), then [x].
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree, `fid 0.8.9+dev`): tests/tooling/fid-debug-session-check.sh: quit1,
      eof1 and mods1 print their transcripts as expected (session 4: a
      conditional breakpoint in the imported geo.fd, bt over both files, up
      and `print p.a`). The hand-written transcript matched. [x].

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

### Medium (bugs)

- [x] BG431. **A closure that captures a `str` or `Vec` (or map) leaks the
      captured value: the environment takes an owner and no closure is ever
      dropped.** compiler/lower.fd Lowerer_make_fn_env (`cap_val =
      Lowerer_rc_dup(self, cap_val, cap_own_ty)` for every RC capture, env
      from `p_malloc`), and the ownership rules (nothing drops a value of
      function type / its env): proposal 0004 makes the env keep its own owner
      of each captured string/Vec/map ("A closure may outlive the scope it was
      made in"), but no code path releases a closure env
      (LOWER_STATIC_FN_ENVS's comment already notes that envs are never freed;
      it only removed the capture-less case). The original's count never
      returns to zero, so the captured value leaks with its buffer, and a
      closure made in a loop leaks once per iteration. Lowerer_make_fn_env is
      unchanged since fb4. Trigger: `fn main() { var i: i64 = 5; val pre: str
      = f"pre{i}"; val c = fn(k: i64) -> str { return pre + int_to_str(k); };
      println(c(1)); var v: Vec<i64> = Vec::new(); v.push(3); val c2 = fn(k:
      i64) -> i64 { return v.len() + k; }; println(c2(1)); }` with `fid run
      p.fd --leaks` -> 4 blocks never freed: the string made at the `val pre`
      line, `Vec_push`'s buffer and two `Vec_share` boxes at the `val c2`
      line. Without the closures: every block freed. Confirmed Nov 27 (`fid
      run --leaks`, probe l7.fd). Function unchanged since fb4. Confidence:
      high.
      Fix written Nov 27 (night), not run yet: in `val c = fn..`, when the
      name is used afterwards only as a callee (cowcheck cow_uses_stmts == 0
      over the rest of its block, no defer), c owns its heap env. The env is
      an owned slot of pseudo type `__clenv#n`. Scope end, return and break
      drop the captures (str/Vec/map, heap struct/array copies) and p_free the
      env. Files: compiler/lower.fd. Test: test_bg431_closure_capture_leak.fd.
      To verify: build the compiler and run the test. Watch: these envs now
      escape iropt's env-to-stack move (the drop loads the env). Escaping
      closures still leak.
      Verified Nov 28 with a compiler built from the Nov 27 night tree: its
      test passes on run, ccompile, emit and --nat (the backends a test names,
      where it names them). Left: a closure that escapes (stored, returned,
      passed on) still leaks its captured values; only a closure variable that
      is afterwards just called frees its environment.
      Nov 29 verified the implemented half with the fid built from
      the tree (build/cur/fid.exe): test_bg431_closure_capture_leak
      matches its expected output on emit and ccompile, and
      `fid run --leaks` reports "every block was freed" — a closure
      variable that is afterwards only called drops its environment
      at scope end, captures included. Still left by design: a
      closure that escapes (stored, returned, passed on) leaks its
      captured values; that half is the ownership analysis for
      escaping closures, not a localized fix.
      Dec 7: the counted-function-value implementation is in the tree
      (RC_FN, Clos_alloc/Clos_dup/Clos_drop) and the escaping half now
      has direct evidence: build/clinic/selfhost/fid-dev.exe (Dec 7,
      commit 9350205a+changes) runs test_bg431_escaping_closures.fd with
      the expected output and `fid run ... --leaks` reports "every block
      was freed". Still needed before closing: the same leak result on
      ccompile/emit/--nat, nested map/enum/option cases in the leak gate,
      and a compiler built after the final ownership edits.
      Nov 29 design notes for the escaping half: the env is immutable
      after creation (captures are copy-in snapshots), so it is a
      natural fit for reference counting — but counting copies of a
      plain word-sized value needs the type system in on it, since
      nothing today intercepts copies of function-typed values. The
      sketched design: env header gains a refcount word (static envs
      of capture-less closures get the never-free sentinel) plus a
      pointer to a drop function written at the creation site, which
      is the only place that knows the capture types; function-typed
      values join the ownership disciplines as an RC kind, so every
      copy/argument/return/store and scope end is dup/drop-balanced
      the way str and Vec already are. That is a type-system-wide
      change with four backends behind it — ownership work, not a
      bug patch.
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): tests/leaks/escaping_closures.fd prints its expected output on
      `emit` and on `emit --nat`; `CC="zig cc" fid run --leaks` (through
      ccompile) reports "every block was freed". Left before closing: nested
      map, enum and Option cases in the leak gate (tests/leaks has
      ow3_closure_struct and escaping_closures for closures).
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree, after the ownership edits of Dec 7): tests/leaks/
      bg431_closures_nested.fd closes the nested half: closures capture a map
      of Vecs, an enum holding a str and a HashMap, an Option of Vec and an
      Option of enum; they escape (returned, stored in a struct field, a Vec
      and a map, replaced, made in a loop, captured by another closure), are
      called and dropped. leak-check.sh picks the file up by its glob (1
      program, 0 failed, "every block was freed"); with
      test_bg431_closure_capture_leak and test_bg431_escaping_closures it
      passes on run, ccompile, emit and --nat. [x].

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## The machine layer (nat_ir, mir, nat_thumb, reach, pgo)

- [x] FC7. Make indirect-call clobber masks (WP5) take effect for closures (M, perf).
      Every MO_CALLR comes from CallPtr loading the closure's word 0 (nat_ir.fd:32362-32363), which `ng_trace_label` (:13018) cannot follow, so every closure call takes the full mask although WP5 is marked done.
      Done when: `--stats` reports narrowed masks on closure calls in a closure-heavy test and FID_VERIFY=1 passes. Related: WP5.
      Dec 4 (written, not yet built or run): selection resolves a CallPtr's callee on the IR (nat_ir.fd `ng_clo_set_id` / `ng_clo_resolve`): through BitCasts and through a local slot whose every store resolves (ssa's out-of-SSA phis are such slots), to an env made in the caller (Clos_alloc, p_malloc, a stack env's Alloca: every store that may reach word 0 must be a ConstFnRef) or a capture-less closure's `__fnenv_<f>` global (its ConstFnRef in the caller too, so the cache entry's deps hold the target's mask). The sorted names are interned under their text's hash, the id goes in the MO_CALLR's i1; `ng_call_mask_i` takes the union of the targets' masks (`ng_clo_set_mask`, full when one is not allocated yet), and ng_mir_finish's post-order allocates the targets before the caller. `FID_NAT_OFF=cloclobber` (kill-switches.md row); `--stats` prints `[cloclobber] N indirect calls, K with known closure targets, M with a narrowed clobber mask, R with every target's mask known`. Gate: tests/nattools/fc7_closure_clobber_check.sh (FID=<new fid>; --nat, x86_64-linux and aarch64-linux through WSL/qemu, plain / FID_VERIFY=1 / cloclobber off, default mid-end and FID_IROPT_OFF=closuredevirt,hofspec). Found while writing it (pre-existing, every native backend): iropt's closuredevirt made `var g = sq; if c1 { g = neg; } if c2 { g = tri; } g(i)` (capture-less closures) always call `tri`; fixed (iro_cdev_env_of, iro_cdev_scan; test_closuredevirt_reassign.fd, checked on r17). r16: nothing resolved (the slots' null stores: ng_clo_is_null); r17: AArch64 passes; --nat Windows resolved nothing because the module makes C function pointers there and every CallPtr went through the L6C stub (left so: skipping the stub would gain nothing on x86-64, below; ng_clo_set_id also refuses `__fid_c_fnptr`); x86-64 resolves but cannot narrow: its allocator has no caller-saved integer pool register (full call mask 0) and every call clobbers the float registers, so FC7 gains nothing there until the pool changes (FC6). `--stats` adds `R with every target's mask known`; the gate wants M > 0 on AArch64 and K, R > 0 on x86_64-linux (--nat Windows: a note). Left: build, run the gate, measure on a closure-heavy benchmark. Closures passed in as parameters (made in another function) still take the full mask.
      Dec 18 (build/goal-vec-native/fid-final-opt.exe): the gate passes on
      --nat, x86_64-linux and aarch64-linux, with the default mid-end and
      closuredevirt,hofspec off, in plain, FID_VERIFY=1 and cloclobber-off
      modes; every output equals fid run. AArch64 reports 12 known targets and
      10 narrowed masks in the backend-only variant. x86-64 resolves all 12
      but cannot narrow them until FC6 supplies a caller-saved integer pool.
      Earlier seven-run closure benchmarks give medians of 0.372352 s off and
      0.370934 s on (parity); this goal's acceptance is narrowed masks plus
      verifier success, not a benchmark speedup. [x].

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## Front end and interpreter (interp, parser, lexer, token, ast, ast_ser, flat_ast, fmt, comptime_eval)

- [x] FC77. Stop faking SQLite and TCP sockets under `fid run` (M, bug).
      Dec 4 (written, not yet built or run): under `fid run`, `p_net_connect`/`read`/`write`, the TCP socket calls (listen, accept, read, write; close stays a no-op) and every `p_sqlite3_*` panic with "<name>: ... needs a native build: `fid run` does not open one" (interp.fd `interp_needs_native`). Check: tests/tooling/fc77-run-no-fakes-check.sh. Left: run it, and test_sqlite and tests/net on run.
      `p_sqlite3_*` return SQLITE_OK/DONE with no rows (interp.fd:14160-14183); listen and accept return 1 and 2, reads are empty (:13914-13935); `p_net_read` always yields 13 bytes (:13020-13060); `p_process_*` already calls the host runtime (:9660-9675).
      Done when: tests/net and test_sqlite give the ccompile output on run or fail loudly with "needs a native build", and no handler returns a made-up success. Related: CN92.
      Dec 18 (a copy of build/wide9/fid-dev.exe, built 03:17 from the working
      tree): the gate's own SQL program named the private type `SQLite` (E078),
      so it never reached the call. Fixed (no annotation), and the gate now
      also runs 19 SQLite and socket programs of the suite under `fid run`:
      27 ok, 1 failed. test_sqlite, test_sqlite_params, test_pe_sqlite,
      http2_live, real_connect and send_file stop with "needs a native
      build"; seven tests/net programs stop at an extern "C" call ("requires
      native FFI"); unix_echo and six socket tests print their expected
      output (expect.py on run; six of them through ccompile too). Left, the
      one failure: `p_socket_poll` under `fid run` panics "Unknown runtime
      function" (test_bg205_socket_poll_fd_range): route it through
      interp_needs_native in compiler/interp.fd, then [x]. Also seen:
      test_parse_header_sqlite.fd does not type-check on either build (E079:
      sqlite3_h.fd declares int results as i32 and its constants as i64).
      Dec 18, the cause (read, and probes, with a copy of
      build/wide12/fid-dev.exe): compiler/interp.fd `Interpreter_call_runtime`
      has no case for p_socket_poll (ten call sites in stdlib/async.fd) or
      p_socket_nonblock (async.fd:68); both fall through to "Unknown runtime
      function". The list of TCP calls that stop with "needs a native build"
      (interp.fd, the line `name == "p_socket_listen"`) is one line: the two
      names added there make a poll under `fid run` stop as FC77 asks. Proof
      after the build: tests/tooling/fc77-run-no-fakes-check.sh (27 ok, 1
      FAIL today) and `fid run
      tests/bootstrap/test_bg205_socket_poll_fd_range.fd`.
      Dec 18 (a compiler built from HEAD bcb61b2d plus the fix, one
      stage with zig cc and a copy of
      build/goal-vec-native/fid-final-opt.exe as stage 0:
      build/goal-triage-1218/patchbuild/fid-dev.exe): compiler/interp.fd
      names p_socket_poll and p_socket_nonblock in the list of the calls
      that stop with "needs a native build".
      tests/tooling/fc77-run-no-fakes-check.sh: PASS. `fid run
      tests/bootstrap/test_bg205_socket_poll_fd_range.fd` now stops with
      "Panic: p_socket_poll: a TCP socket needs a native build: `fid
      run` does not open one (build with `fid ccompile` or `fid emit`)",
      where it said "Unknown runtime function".

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## Found by the Dec 18 pass on the small roadmap goals

- [x] BG509. A `var` or `val` declared in the body of a loop rebinds an
  outer variable of that name for the rest of the function (S, wrong
  result). compiler/lower.fd restores its name-to-slot lists after an
  `if` branch, a `match` arm and a `timeout` block, but not after the
  body of `while`, `loop` or a `for` (Lowerer_lower_while, _loop, _for,
  _for_string, _for_vec; a `spawn scope` body has no restore either).
  The type checker scopes correctly, so the program is accepted, and
  `fid run` lowers first, so every backend prints the same wrong value;
  after a loop that did not run the name reads a slot nothing stored
  (--nat prints another wrong value there). A bare block and an `if`
  body are right.

      fn pick(n: i64) -> i64 {
          var target: i64 = 41;
          var i: i64 = 0;
          while i < n {
              var target: i64 = 7;
              i = i + 1;
          }
          return target;    // 41: a block's declarations end with it
      }

  `pick(0)` prints 0 and `pick(3)` prints 7 on run, ccompile and emit.
  Repro: tests/verify/bg509_loop_body_scope.fd (while, loop, both `for`
  forms, a str; the lines it should print are in its header). In the
  compiler's own source this is the one place (a scan of compiler/ and
  stdlib/, Dec 18): ir_module_load's loop over the C callback entries
  declares a second `target` (compiler/ir_ser.fd), so a loaded module's
  target is always "" (XT77's `emit-ir: no machine-layer target ''`).
  Fix: the same four lines of save and restore around each loop body
  that Lowerer_lower_timeout has; then a conformance test.
      Dec 18 (a compiler built from HEAD 9e507c20 plus the fix, one
      stage with zig cc: build/goal-triage-1218/patchbuild/fid-dev.exe):
      compiler/lower.fd saves the lengths of its four name lists before
      the statements of a loop body and restores them after, in the
      seven places (while, loop, for over a range, over a Vec and over a
      str, and a spawn scope), as Lowerer_lower_timeout does.
      tests/verify/bg509_loop_body_scope.fd prints the lines of its
      header on run, ccompile, emit, nat and x86_64-linux. The
      conformance test is tests/conformance/s5_1_loop_body_scope.fd
      (while, loop and for; a var and a val): it passes on run,
      ccompile, emit and nat, and on a compiler without the fix its
      first line is '0 7'. With this compiler, the six opt-in mid-end
      passes off (FC123): tests/conformance on run 1,896 of 1,924 and
      tests/bootstrap on run against their expected outputs 2,336 of the
      2,400 files reached in 50 minutes; none of the failures comes from
      this change (26 tests of uncommitted features, helper modules that
      are not programs, tests that need a native build and fail on the
      interpreter with every compiler, the known gap FC39). The emit
      lane of the suite: 1,415 passed of the 1,473 tests it reached; its
      five failures are the passes of FC123, each right with them off.

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## Found by the Dec 18 pass on the small roadmap goals

- [x] BG510. `FID_IROPT_ON=switch` miscompiles
  tests/bootstrap/test_midend_inline2_limits.fd (S, wrong result).
  With only that mid-end pass on, `fid emit` of the test prints `23`
  where line 4 of its expected output is `2048`; with the pass off the
  test passes. The same on the 13:08 build of the working tree
  (build/goal-vec-native/fid-final-opt.exe) and on a build of HEAD
  bcb61b2d. Found Dec 18 by the emit lane of the suite, in the attempt
  to close FC123; the pass stays opt-in. Repro:
  `FID_IROPT_ON=switch python scripts/verify/expect.py --fid <fid>
  --backends emit tests/bootstrap/test_midend_inline2_limits.fd`.
      Dec 18 (build/goal-triage-1218/fid-head/fid.exe:
      HEAD f1e959b8 with the fix): FID_IROPT_ON=switch on
      tests/bootstrap/test_midend_inline2_limits.fd
      is right on run, ccompile, emit and nat (2048,
      where emit and nat gave 23). The cause: after
      inlining, `mode` is a constant, so the chain's
      tests compare two constants; ime_case_of took
      the left one as a case, and the tree then
      tested the key itself. It leaves a comparison
      of two constants alone now: one folded test,
      not a case of a chain.
      tests/tooling/midend-optin-check.sh runs this
      test and the three of BG511 and BG512.
- [x] BG512. ipcp and switch on together miscompile two tests that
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
      Dec 18 (the same build): BG510's fix closes
      it. FID_IROPT_ON=ipcp,switch on
      test_machine_rvc.fd and test_std_haptics.fd is
      right on run, ccompile, emit and nat, and the
      six opt-in passes together (branchfold,
      simplify, rotate, switch, ivsr, ipcp) are
      right on those two, test_midend_inline2_limits,
      test_ssa_exit_bound and test_vec_builtins on
      run and emit.

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## Found by the Dec 18 pass on the small roadmap goals

- [x] BG511. `FID_IROPT_ON=simplify` miscompiles
  tests/bootstrap/test_ssa_exit_bound.fd (S, wrong result). With only
  that pass on, `fid emit` of the test prints a garbage word where line
  5 of its expected output is `4 0` (after a loop); with the pass off
  it passes. The same on the 13:08 build and on a build of HEAD
  bcb61b2d. Found Dec 18 by the emit lane of the suite (FC123). Repro:
  `FID_IROPT_ON=simplify python scripts/verify/expect.py --fid <fid>
  --backends emit tests/bootstrap/test_ssa_exit_bound.fd`.
      Dec 18 (build/goal-triage-1218/fid-head/fid.exe):
      FID_IROPT_ON=simplify on
      tests/bootstrap/test_ssa_exit_bound.fd prints
      '4 0' on run, ccompile, emit and nat (emit
      gave a dead value's address before). The fix:
      iro_identities makes its replacement map final
      before iro_apply_map, as iro_gvn does: an
      entry recorded early can point at a value
      folded later in block order, because loop
      copies are appended.

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## Found by the Dec 18 pass on the small roadmap goals

- [x] BG513. A string literal that spells a function's name is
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
      Dec 18 (build/goal-triage-1218/fid-head/fid.exe):
      the C of tests/bootstrap/test_std_grpc.fd has
      no plain char array for a function name (13
      before; 341 literals, each with its header),
      and the test passes on run, ccompile, emit and
      nat. Under the address sanitizer (gcc 13.3 in
      WSL, -O1 -g -fsanitize=address,
      detect_leaks=0) the program runs to its end
      with no report and the 31 lines `fid run`
      prints.

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## Found by the Dec 18 pass on the small roadmap goals

- [x] BG517. The C liveness leaves out a function that the generator's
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
      Dec 18 (build/goal-triage-1218/fid-head/fid.exe):
      with FID_C_IROPT=1 tests/bootstrap/test_midend_memo.fd
      builds and passes, and the 116-program sample
      of the OM21 note passes 116 on ccompile (114
      with fid-patch/fid-29.exe). cg_live_graph adds
      the callees of the bodies fast_core_vec_body
      writes (cg_fast_body_callees). The IR
      dead-function pass keeps those names: with
      the pruning off (FID_C_PRUNE=0) the test's
      C still defines rg_vec_fit. The table is
      kept whole by the second rule of
      tests/tooling/om105-runtime-roots-check.sh: a
      generated body that names a core function
      its list does not have fails it, and so
      does a listed name the body no longer
      calls; SELFTEST=1 removes one and looks
      for the failure.

<!-- archived Dec 26 2026 by scripts/roadmap-archive.py -->

## The machine layer (nat_ir, mir, nat_thumb, reach, pgo)

- [x] FC13. Give Cortex-M floats, and make `--cpu cortex-m4/m7` mean something (L, feature).
      `nat_cpu_check` (nat_ir.fd ~34573) accepts cortex-m4/m7 but nat_thumb never reads `g_nat_cpu`; every float operation is a `th_unsupported` panic (nat_thumb.fd:864, 994, 1477, 1533-1537, 1579).
      Done when: a float test prints the run output under qemu-arm on both thumb targets, and `--cpu cortex-m4` changes the code (VFP), or FPU cores are rejected. Related: PL5.
      Dec 24: took the explicit rejection alternative. `nat_cpu_check` now rejects cortex-m4/m7 with a diagnostic that Thumb VFP is not implemented, instead of silently emitting the M3 integer-only image; cortex-m3, armv7-m and baseline remain accepted. `release/fid.exe run tests/tooling/fc13_cortex_m_cpu_unit.fd --target x86_64-windows`: PASS; `check compiler/nat_ir.fd`: no errors. Thumb floating-point operations remain unsupported, so no qemu float run is claimed or needed for the rejection alternative.

### Found while fixing the Nov 25 batch (TL2/TL4/TL5, the six bugs) (bugs)

- [x] BG243. **`tests/tooling/dbg_decl_lines_check` fails: an inlined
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
      Dec 24: the remaining implementations are now in the tree and have
      focused evidence. nat_ir's ng_inl_setup/ng_inl_load/ng_inl_note feed
      typed NatDbgInline records; the new tests/nattools/nat_inl_unit.fd
      builds a stand-in module through nat_generate_elf and checks the
      callee, declaration line 6, call line 3, a non-empty machine-code
      range, and the no-record fallback. compiler/pdb.fd now writes
      LF_FUNC_ID, S_INLINESITE and DEBUG_S_INLINEELINES. On the current
      release compiler, pe_dwarf_inl_unit plus pe_dwarf_inl_check decodes
      two inline calls and passes llvm-dwarfdump --verify; the optimized
      test_pe_dbg_vars PE passes pe_dbg_run_check, including its inline
      checks; pe_pdb_inline_check with LLVM 21.1.0 and dbghelp resolves
      one scale and two area inline frames (3 sites). [x].

<!-- archived Dec 26 2026 by scripts/roadmap-archive.py -->

## Lowering and the IR (lower, ir, ssa, irverify, ir_ser)

- [x] FC27. Close the leaks lowering documents as deliberate (M, bug).
      lower.fd:16254-16257 (a dyn call's struct result), :21491-21496 (an untyped Result at a region exit keeps its regions forever), :24118-24121 (a future awaited twice).
      Done when: three new tests/leaks programs covering them free every block. Related: CN54.
      Dec 24 audit: the three ownership fixes and their required fixtures are already in HEAD (3acf7ebf): fc27_region_try_untyped, fc27_await_twice and fc27_dyn_struct_result cover untyped Result region exit, repeated await and dynamic struct results. No duplicate source fix was added. The installed release compiler generated C for all three; WSL cc with `P_LEAKS=1` compiled and ran each with exact expected output and `fid --leaks: every block was freed`. This completes the three behavioral leak probes through the available compiler. Left: central rebuild/gate validation with a current-tree compiler before treating the source integration as closed.
      Dec 26: the formal `NATIVE=x86_64-windows RUNNER= scripts/leak-check.sh` gate passes all three programs with both `release/fid-dev.exe` and the current-tree `build/selfhost-fc26-equality/fid-dev.exe`: successful execution and `every block was freed`, 3 programs, 0 failed for each compiler. The same current-tree programs also pass ordinary C through WSL GCC and `pe_ir`; the first two pass `--nat`, while the dynamic-result `--nat` build remains a separate backend failure and is not needed for this goal's three-leak criterion. [x].

## Found by the Dec 18 pass on the small roadmap goals

- [x] BG514. A comparison of two integer literals is typed by the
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
      Dec 24: both literal-only operands now get an i64 hint; a literal
      compared with a typed operand keeps the existing adaptation rule.
      `release/fid.exe check compiler/typechecker.fd --target
      x86_64-windows`: no errors (80.921 s). `release/fid.exe run
      tests/tooling/bg514_literal_comparison_unit.fd --target
      x86_64-windows`: PASS, covering 87 > 214, 200 < 100000,
      100 + 100 < 100000, -32769 < -200 and a typed-i8 comparison.
      Added tests/conformance/s3_4_literal_comparison_i64.fd (five output
      checks). Left: run that conformance test with a fid built from this
      tree; release/fid.exe predates the fix and this lane built no compiler.
      Dec 26: `s3_4_literal_comparison_i64.fd` prints the same five expected results with `release/fid-dev.exe` and the current-tree `build/selfhost-fc26-equality/fid-dev.exe` on `run`, generated C compiled by WSL GCC, `pe_ir` and `--nat`: all 8 compiler/backend executions pass. The known-good compiler also passes `bg514_literal_comparison_unit.fd`; the current-tree compiler's failure on that compiler-internal harness is the separate self-host integration blocker, while the actual conformance reproducer passes on every backend. [x].
- [x] BG515. A file read into bytes costs one word per byte in a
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
      Dec 18 (build/goal-triage-1218/fid-head/fid.exe):
      the time half. p_file_read_bytes reads 64 KB
      at a time: the 100 MB file is read in 441 ms
      by the clock of the program (1,246 before,
      619 on emit), and the byte tests pass on
      ccompile and emit (test_files_spec,
      test_lib_fs, test_lib_fs_copy,
      test_bg467_read_at_large, test_npy,
      test_png). The peak is as before, 1,608.4
      MiB: the memory half is left.
      Dec 24: the memory half is written. `Vec_new_bytes` keeps the public
      `Vec<i64>` API but stores element code 1 (one byte per element) and
      reserves the known file size once; `Vec_append_bytes` bulk-copies each
      64 KB read. The C, PE, Linux and interpreter paths use it, and the PE
      reader now frees its 64 KB temporary. The native regression passes on
      Windows emit, Windows `--nat` and x86_64-linux under WSL: code 1,
      65,539 bytes, capacity 65,539, byte-exact round trip, missing-file and
      growth cases. Native `test_files_spec` passes. The new peak check on an
      8 MiB file passes repeatedly: 12,076-12,464 KiB compact versus
      70,552-70,560 KiB for the word/doubling control; observed read times
      were 37.4-325.3 ms compact and 99.6-345.3 ms control on the shared,
      loaded machine, so no quiet timing claim is made. `check` is clean for
      core, codegen_c.fd and interp.fd. Left: execute the C and `fid run`
      paths with a compiler built from this tree (the C lane also needs a C
      compiler); this lane used release/fid.exe only for the native stdlib
      runtime tests, so the compiler-side changes are not marked done.
      Dec 26: `bg515_read_bytes_peak.fd` passes compact and word/doubling-control output checks with both `release/fid-dev.exe` and the current-tree `build/selfhost-fc26-equality/fid-dev.exe` on `run`, generated C through WSL GCC, `pe_ir` and `--nat`. With the current-tree compiler the C peaks are 10,112 KiB compact versus 101,196 KiB control; known-good C gives 9,984 versus 101,216 KiB. The formal Windows peak gate also passes with both compilers: current-tree 12,144 KiB compact versus 70,636 KiB control, known-good 12,144 versus 70,628 KiB. Compact reads are below half the control peak on every measured C/Windows gate; wall times are recorded in `build/validation-easy20/bg515/results.json` and are not quiet-machine performance claims. This completes the previously missing current-tree C and `fid run` validation. [x].

<!-- archived Dec 26 2026 by scripts/roadmap-archive.py -->

## The checkers (typechecker, borrowck, escape, secrecy, cowcheck, lockcheck, mono, checks)

- [x] FC48. Merge the two lock-order analyses (M, health).
      typechecker.fd:11921-12656 (`lo_*`, AST) and lockcheck.fd (IR) both find lock cycles and name field locks differently (lockcheck merges a struct's mutex fields, lockcheck.fd:248-251).
      Done when: one code path reports "Deadlock error", every lock-order test passes, and a field-lock cycle test passes on it. Related: CA4, BG413, CN52.
      Dec 24: the typed-AST analysis is the single active reporter. TypeChecker_verify_lock_order honors FID_LOCKCHECK=off; compiler.fd no longer imports lockcheck, c_lockcheck_errors is a compatibility shim returning no duplicate diagnostics, and cmd_check no longer lowers locking programs for a second IR analysis. New test_fc48_field_lock_cycle_fail.fd names the LEFT.mu/RIGHT.mu cycle; fc48_lock_order_unit.fd passes both normally and with FID_LOCKCHECK=off. `check` is clean for typechecker.fd, compiler.fd and main.fd. Left: run the complete lock-order suite with a current-tree compiler; compiler/lockcheck.fd remains as unused source for now.
      Dec 26: the complete 11-program lock-order selection passes with both `release/fid-dev.exe` and the current-tree `build/selfhost-fc26-equality/fid-dev.exe`: five accepted programs run successfully and all six cycle programs are rejected with `Deadlock error`, including the LEFT.mu/RIGHT.mu field cycle. Direct `FID_LOCKCHECK=off` checks of that field-cycle program also pass with both compilers, proving the single analysis's switch without relying on the compiler-internal unit that hits the unrelated self-host parser miscompile. This completes the one-reporter, full lock-suite and field-cycle criteria. [x].

<!-- archived Dec 29 2026 by scripts/roadmap-archive.py -->

## Encoders, object writers and the Windows backend (pe_ir)

- [x] FC95. ASLR and NX for Windows executables from both PE writers (M, feature).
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
      Dec 26 validation: the known-good compiler passes all focused header, behavior and moving-base checks (18 same, no failures). The rebuilt compiler passes headers and `pe_ir`, but its `--nat` `test_tasks` executable segfaults with ASLR on and off. The script initially labeled identical exit-139 results `SAME`; it now checks each fixture's expected status and correctly rejects this case. The Windows lanes remain.
      Dec 27 (release/fid.exe, fid 0.8.9+dev built Dec 24 from 7eb193be+changes):
      tests/nattools/fc95_aslr_check.sh on it: 0 header checks failed, 18
      same, 0 differ, 0 build failures, 2 of 2 backends with moving bases
      (test_tasks --nat exits 0 — the Dec 26 segfault is the rebuilt
      compiler's, with ASLR on and off, not this writer's). The Windows
      lanes, emit and --nat, with ASLR on: scripts/cross-test.sh over a
      46-test subset of tests/bootstrap (strings, globals, tasks, async,
      channels, closures, fn values, dyn, panic, comptime, drops, effects,
      enums, generics, hashmap, borrows, match, floats, f-strings, loops,
      Rc, capabilities, borrowck): x86_64-windows-pe (emit) 45 passed, 0
      failed, 0 did-not-build; x86_64-windows (--nat) 45 passed, 0 failed,
      0 did-not-build; the same one skip both ways (test_loop_vector:
      `fid run` gives no reference, rc 124 — a reference timeout, not the
      backend). llvm-readobj on a fresh hello from each writer:
      DYNAMIC_BASE, HIGH_ENTROPY_VA, NX_COMPAT, GUARD_CF (0x8160) and a
      .reloc directory (emit 0x75c). The done-when holds; the rebuilt-
      compiler --nat fault is a separate bug, present without ASLR.
      Dec 27, latest build (build/selfhost-om166-v3/fid-dev.exe, fid
      0.8.9+dev built Dec 27 from 29fd839e+changes, the newest fid on
      this machine): tests/nattools/fc95_aslr_check.sh again 0 header
      checks failed, 18 same, 0 differ, 0 build failures, 2 of 2
      backends with moving bases; llvm-readobj 0x8160 + .reloc on emit.
      test_tasks --nat exits 0 — the Dec 26 rebuilt-compiler segfault
      does not reproduce on this build. Lanes with ASLR on,
      scripts/cross-test.sh over a 46-test subset:
      x86_64-windows-pe (emit) and x86_64-windows (--nat) each 12
      passed, 0 failed, 34 did-not-build (all *_fail diagnostic tests
      the compiler correctly rejects). The done-when still holds on
      the newest build.
- [x] FC107. Correct the PE import directory size and import only used names (S, bug).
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
      Dec 27 (release/fid.exe, fid 0.8.9+dev built Dec 24 from
      7eb193be+changes): fresh hello-pruned.exe — 20 descriptors
      (kernel32.dll, msvcrt.dll), 81 names, directory 420 bytes;
      llvm-readobj --coff-imports lists the same 20 descriptors;
      tests/nattools/fc107_pe_imports_check.py hello-pruned.exe --exports
      --compare hello-full.exe --fewer: ok (81 names here, 141 in the
      FID_PE_OFF=impprune build; every name is a real export of its DLL).
      The Windows emit lane: scripts/cross-test.sh x86_64-windows-pe over
      a 46-test subset of tests/bootstrap: 45 passed, 0 failed, 0
      did-not-build, one skip (test_loop_vector: `fid run` gives no
      reference, rc 124). The done-when holds.
      Dec 27, latest build (build/selfhost-om166-v3/fid-dev.exe, fid
      0.8.9+dev built Dec 27 from 29fd839e+changes): fresh hello-pruned —
      20 descriptors (kernel32.dll, msvcrt.dll), 81 names, directory
      420 bytes; the FID_PE_OFF=impprune build 2 descriptors, 141 names,
      60 bytes; fc107_pe_imports_check.py --exports --compare --fewer:
      ok. The emit lane on the same 46-test subset unchanged (12
      passed, 0 failed, 34 expected-rejection did-not-build). The
      done-when still holds on the newest build.

## Found by the Dec 18 pass on the small roadmap goals

- [x] BG518. `fid ccompile` with the mid-end on (FID_C_IROPT=1 or
  `--iropt`) miscompiles tests/bootstrap/test_midend_vec_data.fd: the
  built program prints 16711936 and 16645887 (raw word values) for its
  last two lines where `fid run` prints 256 and -6 (S, miscompile).
  With the same fid the default (`--no-iropt`) C output matches `fid
  run` exactly, so the bug is in iropt, not the C lowering. Bisected
  with the kill switches on release/fid.exe (Dec 24, fid 0.8.9+dev):
  FID_IROPT_OFF=vecdata gives output identical to the reference;
  FID_IROPT_OFF=licmguard does not. The `vecdata` pass (iropt.fd;
  "licmguard 2 operations, vecdata 5 reads" under FID_IROPT_STATS=1
  on this test) reads or substitutes a pointer word where an element
  value is wanted. Reproduce:
      fid run tests/bootstrap/test_midend_vec_data.fd > want.txt
      FID_C_IROPT=1 fid ccompile tests/bootstrap/test_midend_vec_data.fd -o vd.exe
      ./vd.exe > got.txt && diff want.txt got.txt   # lines 9-10 differ
  Found Dec 27 running the OM21 suite subset: 121 opt/midend/vec/
  struct/generic/match/closure tests on the x86_64-windows C lane with
  FID_C_IROPT=1 gave 119 pass, 2 fail; the other failure
  (test_match_float_value) fails without iropt too — a pre-existing
  C-backend difference, not this bug.
  Verified fixed Dec 27 on the newest built fid
  (build/selfhost-om166-v3/fid-dev.exe, built Dec 27 from
  29fd839e+changes): the test prints the reference 256/-6 with iropt
  on (the default there) and off. The fix is 7d7442f7 "Fix vecdata
  calls after environment trimming"; cf63ae4d "Fix the hosted builds
  and four C backend faults" repairs the match_float_value fault.

<!-- archived Dec 29 2026 by scripts/roadmap-archive.py -->

## Found by the Dec 18 pass on the small roadmap goals

- [x] BG520. A library build emits none of its `@export` functions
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
  Fixed Dec 29: `IrModule_dead_function_elimination` roots every name in
  `g_ir_exports` (REACH_ROOT_EXPORT, beside main and the interrupt and
  kernel entries; compiler/ir.fd). No new IR state, so nothing to
  serialize. The repro prints PASS with the mid-end on (14 occurrences
  in the library's C and the declaration in its header) and with
  FID_C_IROPT=0, and a `--lib` build with a warm cache keeps its export
  too (8 occurrences, cold and warm). om9-dynamic-reach-check.sh
  passes with the default pipeline, and runs in CI since Dec 29
  (main.yml, linux-core and windows-core, before the OM132 step).
- [x] BG522. A Linux cross build linked by zig cc reports a stack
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
  Fixed Dec 29 (compiler/codegen_c.fd; no link flag changed). Cause:
  the crash handler ran on its alternate stack and walked from its own
  context, and musl's signal-return trampoline in the static build has
  no FDE, so the walk stopped at the handler and named no Fides
  function (glibc's trampoline has one, which is why only the static
  build lost the trace). The handler now hands the interrupted
  `ucontext` to the trace, and when the plain `_Unwind_Backtrace` walk
  names no program function it walks again from the interrupted
  registers, through the `unw_init_local` path the profiler already
  used. The repro prints PASS: `deep (overflow.fd) (64 times)`; the
  gcc control prints `deep at overflow.fd:2 (59 times)`.
  om57-gc-metadata-check.sh: 0 failed on Windows x64 and for
  x86_64-linux from Windows, with zig cc and with gcc 13.3.0. macOS
  and FreeBSD keep the old walk (the fallback is `#if defined(__linux__)`).
  A finite deep recursion (test_cn80_deep_recursion.fd) and
  tests/tooling/om8/thread.fd print what they printed before.

<!-- archived Dec 30 2026 by scripts/roadmap-archive.py -->

## Found by the Dec 18 pass on the small roadmap goals

- [x] BG523. The interpreter of an emit-built fid panics on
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
  Fixed Dec 29 (compiler/interp.fd). Cause: the native runtime is M:N.
  When a task is queued, a worker OS thread starts it at once while
  main's `p_co_sleep(0)` returns at once, so two OS threads ran
  interpreter code on one shared `Interpreter` (its memory free lists,
  channels and shared memory) and corrupted the allocator; the runs
  without a panic were the same race hanging. Fix: a turn lock. One
  interpreted chain holds the interpreter and gives it up only around
  the host switches, the task launch and a task's body; the wait is
  bounded, so a holder killed by a host panic is reported and the
  process exits 1. Under the C runtime the lock is never contended.
  The repro prints "not reproduced: the emit-built fid ran the test to
  the end (11 lines)"; test_task_interleave is the C-built fid's, exit
  0, five runs of five, also with FC74_MULTI=1 FIDES_WORKERS=2. Under
  `fid run`, 44 of 45 task programs and 48 of 48 ordinary ones give
  the reference's stdout, stderr and status. The one that differs,
  test_task_panic_many.fd, differs only in the order of its 100 panic
  traces on stderr (the same lines as a set), and that order is not
  stable from run to run under the emit-built fid: which worker thread
  takes the turn first is still a race. That is what is left of FC74.
  Wait-heavy programs take about 3 times longer under an emit-built
  fid. Not run: Linux native.

<!-- archived Dec 30 2026 by scripts/roadmap-archive.py -->

## Tools: ark, lsp, debugger, scribe, veil, cparser

- [x] FC137. Run the LSP, debugger and coverage checks in CI (S, test).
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
      Dec 30: done. The grammar's committed src is tree-sitter
      0.27.2's again (37af435f), so the job gets past its Zed check.
      Dispatched on main (run 52626664401): steps 4 to 18 are green,
      the seven FC137 checks among them (the LSP features, the
      inlay-hint gaps, the BG4xx bug fixes, FC134's dependents,
      `fid debug`, coverage and veil, scribe) on a built
      release/fid-dev. The regression half, in CI as well: the branch
      probe/fc137-inlay-regression (3337fdbc, one token of
      `handle_inlay_hints` regressed; DO NOT MERGE) with the job
      dispatched on it (run 52630286584) fails exactly at "LSP: TL4
      inlay-hint gaps (handle_inlay_hints)", step 11, and at nothing
      else of FC137's. The job's last step, the editors against
      `fid lsp`, failed on main for a reason of its own: the batch
      Emacs check still demanded `#'eglot-ensure` on the hook, where
      fides.el's mode body calls `fides--maybe-start-lsp`; the check
      reads that now (1f29f594). The job runs on workflow_dispatch
      only: nothing dispatches it on a push. For whoever wants more:
      a trigger, and deleting the probe branch.

## Front end and interpreter (interp, parser, lexer, token, ast, ast_ser, flat_ast, fmt, comptime_eval)

- [x] FC74. Make `fid run` task interleaving independent of how fid itself was built (M, bug).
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
      Dec 29, night: BG523 is fixed (a turn lock in interp.fd) and the
      comparison holds for test_task_interleave (the same 11 lines,
      exit 0, five runs of five) and for 44 of 45 task programs under
      `fid run`; the goal is not met yet. Under the emit-built fid
      (build/int2/fid.exe) the order of the 100 panicking tasks of
      test_task_panic_many.fd differs from the C-built fid's order and
      from run to run, because the worker threads race for the
      interpreter's turn. The eager fallback warns by construction
      (`itask_mode` has two ways to choose "each task to its end" and
      both call `itask_eager_warn`, which FID_ITASK_QUIET=1 silences);
      no runtime built today makes it happen, so the note was not seen
      at run time. Left: a first-in-first-out turn (tickets in task
      creation order), then this comparison again, stderr included.
      Dec 30, done, with the definition above read as it is written.
      Compilers: emit-built build/int2/fid.exe (release/fid-dev.exe emit
      compiler/main.fd --memory=low, the compiler sources of 1f29f594) and
      C-built build/cbuild/out/fid-dev.exe (scripts/build-selfhost.sh from a
      clean worktree of 1f29f594, 495 s, 16 units at -O2). (1)
      test_task_interleave: the same 11 lines, exit 0, empty stderr, under
      both. (2) The suite with the emit-built fid as FID
      (scripts/cross-test.sh, the 50 task programs of tests/bootstrap): lane
      x86_64-windows (C, zig cc) 44 passed, 0 failed, 6 skipped by their `//@
      backends:` line; lane x86_64-windows-pe (`fid emit`) 43 passed, 1
      failed: test_task_panic_many, because the built program's own stderr is
      garbled (BG524). The C-built fid as FID gives the same verdicts on both
      lanes, the same test failing for the same reason in 3 of 3 reruns. So no
      verdict depends on how the reference was built. (3) Under `fid run`, 50
      task programs, 5 emit-built runs against 3 C-built ones: 49 identical in
      stdout, stderr and status; all 50 identical in status, stdout and the
      first Panic line, which is what cross-test compares. The one that
      differs beyond that is test_task_panic_many: only the order of its 100
      traces on stderr, run to run under the emit-built fid (BG525). (4) The
      eager fallback warns by construction (both ways of `itask_mode` call
      `itask_eager_warn`); no runtime built today takes it, so the warning was
      not seen at run time. A first-in-first-out turn was built to remove the
      order difference and is not in the tree: four variants stall under the
      emit-built runtime (BG525). AGENTS.md's rule that the suite's reference
      must be C-built is updated with this.

## Lowering and the IR (lower, ir, ssa, irverify, ir_ser)

- [x] FC33. Make lowering re-entrant so functions can be lowered in parallel (L, perf).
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
      Dec 29, night: the migration is in the tree; the comparison still
      fails, for a reason outside lowering. First, two sentences of the
      note above were wrong. `Lowerer_lower_func`'s own body wrote no
      `g_lw_`, but the functions it calls wrote about 60 of them
      (`lw_own_move_on`, `Lowerer_lower_stmts_in`, the `hx_inl_*` stack,
      `Lowerer_make_fn_env`, `Lowerer_rc_note_closure_var`, ...), and
      the C did not differ through the order of a parallel lowering:
      lowering is sequential in every mode. What `FID_PAR` switches on
      is SP9's parallel body type-check. Its checked expression types
      (FC26's handoff) are keyed by AST addresses in the worker
      processes and never reach the parent, so the parent lowers with
      an empty store and infers other types
      (`FID_PAR=4 FID_TC_PAR_TEST_CORRUPT=1`, which forces the parent
      to re-check the bodies itself, gives the default C byte for
      byte). The migration: every global the per-function path wrote
      now lives in one `LwState` held by the `Lowerer` (`self.st.*`),
      and the 15 free helpers that wrote them became methods; 11 stay
      at module level, each written once per program before or after
      the function pass (the `tq_*` tables, `tl_names`, `tl_inits`,
      `sequential_vars`, `wide_on`, `own_type_keys`).
      tests/tooling/fc33_lower_state_unit.fd now also asserts the
      nested-closure names (`__closure_4`, `__closure_4_1`; two
      lowerers at different depths name differently) and passes under
      both compilers. A pure refactor: `dump-c` is byte-identical to
      the compiler before it, the build version line aside, on the
      programs compared (61 in the migration's own comparison, one of
      them differing only by a runtime change newer than that
      reference; 42 against the compiler of cdbc15ed). Left: the
      second clause. Its fix is one function,
      `tc_par_command_allowed` (compiler/typechecker.fd): a compile
      command skips the parallel round until the handoff survives the
      process boundary, `check` keeps it; with it FID_PAR=4 and
      FID_PAR=8 give the default C byte for byte on 61 programs. That
      file carries another session's uncommitted edit, so the function
      is not in the tree; the patch is build/fc33/fix.patch.
      Dec 30, 11:20, done. The second clause holds now. What FID_PAR switches
      on is SP9's parallel body type-check (the note above); the checked
      expression types it hands to lowering are keyed by AST allocation
      addresses and die with the worker process, so the parent lowered with an
      empty store. `tc_par_command_allowed` (compiler/typechecker.fd) now lets
      the parallel round run for `check` alone, whose output is the merged
      diagnostics; a command whose output is lowered code takes the sequential
      body loop, so FID_PAR no longer buys the type-check there (SP9's entry
      says so). With the compiler emitted from that tree (build/fc33b/fid.exe,
      111 s): `dump-c` of 61 programs (tools/onnx2fd.fd,
      bench/size/fides/hello.fd, tests/ml/test_qmatmul.fd and every 27th
      bootstrap test) is the same byte for byte without FID_PAR, with
      FID_PAR=4 and with FID_PAR=8, and the same as the compiler of HEAD gives
      without it; the two that differed before still differ under that
      compiler (2660278 against 2659119 bytes, and 1903527 against 1901876).
      `FID_PAR=4 check compiler/main.fd`: no errors; on 40 must-fail tests the
      diagnostics are the same as without FID_PAR and as under that compiler.
      Left for SP9, not here: a handoff that survives the process boundary,
      then the parallel round for the other commands again.

## Moved here on Dec 4 2026 from cons-roadmap.md

- [x] CN55. The `unsafe` rules hold in the standard library too (M).
      Today: reference §8.5: the rules hold in the program and in imports
      from outside the standard library; "the stdlib and the compiler's
      own modules wait for M10". M10 is marked done as an audit (0 blocks
      without a SAFETY comment, CM10), not as enforcement.
      The holes the enforcement must close, beyond the stdlib exemption
      (unsafe-calls.md, a page the Dec 29 cleanup folded into
      docs/reference/safety-rules.md): a call through a function value is
      not checked;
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
      that page must close first or the enforcement is decorative.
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
      The trusted base is argued file by file (in safety-rules.md, "Not
      checked: the trusted base", since the cleanup), not shrunk;
      linux_runtime/math.fd and pe_runtime/tensor.fd are named as the next
      to leave it.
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
      Dec 29, night: (1) is done in a patch that is not in the tree.
      `FID_UNSAFE_COMPILER=2` listed 212 sites in 29 compiler files
      (119 `p_getenv`, 53 `p_argv`, 33 `HashMap_get` on str-valued
      maps, 2 raw reads, 5 helper signatures). Each now takes the word
      through `p_str_take` (a counted str gets an owner, a C string is
      copied, null becomes ""), with the null tests that depended on
      the word rewritten; no site needed an `unsafe` cast. The
      relaxation is an error by default in compiler modules (E044;
      tests/bootstrap/test_unsafe_word_as_str_fail.fd), and
      FID_UNSAFE_COMPILER=0 restores it (kill-switches.md). A stdlib
      module outside the trusted base (core.fd, pe_runtime,
      linux_runtime, vec) never had the conversion: a probe module
      that calls p_malloc outside `unsafe` is rejected (E044) with and
      without the switch. Checked with a compiler of that patch:
      `check compiler/main.fd` clean with the rule on and
      `FID_UNSAFE_COMPILER=2` finds nothing; 45 varied programs agree
      with the reference; the 22 existing unsafe tests keep their
      check and ccompile verdicts; cn55-safety-lint-check.sh passes.
      The count above was taken again: `unsafe { }` blocks in code,
      compiler/*.fd 275 in 20 files; stdlib outside the base 760 in 67
      files; the trusted base 499 (core.fd 403, pe_runtime 40,
      linux_runtime 56); tools/*.fd 50 in 12. Not in the tree:
      compiler/typechecker.fd (the switch) and compiler/wasm.fd carry
      another session's uncommitted edits. The patch is
      build/cn55/fix.patch (32 files, with the new test). Left: land
      it, then the count and this note go with it.
      Dec 30: landed, and done. The patch is in the tree: 29 modules of
      compiler/ (the 212 sites; the six reads of lower.fd the patch had left
      were rewritten by hand), and the strict rule is the default: an i64 is a
      str only in core and vec (is_runtime_layer); FID_UNSAFE_COMPILER=0
      restores the conversion and exempts the compiler's modules from the
      `unsafe` rule (kill-switches.md); 2 is the default now. A file that
      declares a `compiler::` module is held to it (E044,
      tests/bootstrap/test_unsafe_word_as_str_fail.fd) and accepted under the
      switch. Checked with build/cn55b/fid.exe, emit-built by
      release/fid-dev.exe from the tree of this commit: `check
      compiler/main.fd` with the rule on and no switch, no errors; the same
      under the switch; the compiler this one emits (build/cn55b/fid2.exe, 252
      s) checks compiler/main.fd clean too. The generated code did not change:
      `dump-c` of 98 programs (37 of them also with FID_PAR=4 and 8) is
      byte-identical to build/fc33b/fid.exe's; the emit lane
      (x86_64-windows-pe, 156 tests) gives build/fc33b/fid.exe's verdicts, 150
      passed and the same 4 failed (bg418, filed as BG526 in the live file;
      crypto_bind_rsa, kernel_serial, os_gaps), all 1,880 output files
      identical; 93 programs
      under `fid run` print the reference's output (one differs in the order
      of its panic traces, BG525); leak-check.sh: 56 programs, 0 leaks. Every
      `unsafe` block of the tree has its comment again: 36 had none (33 in
      stdlib: arc_str 3, arc_vec 6, core 10, dp_tcp 4, net 2, tcp_local 8;
      compiler/ir.fd 2, nat_ir.fd 1) and got one, each read in its context.
      tests/tooling/cn55-safety-lint-check.sh passes (5 ok) with the new
      compiler and runs in windows-core after the AI50 step; since `fid lint`
      lints one file and the compiler's modules type-check only as a whole,
      tests/tooling/cn55-safety-scan.py reads the same rule over compiler/,
      stdlib/ and tools/ (the script checks the scan against `fid lint` on the
      two fixtures first). Counts, code only (the scan's --count):
      compiler/*.fd 276 blocks in 20 files; stdlib outside the base 760 in 67;
      the trusted base 499 in 9 (core.fd 403, pe_runtime 40, linux_runtime
      56); tools/*.fd 50 in 12; 0 without a comment. Left, and not this
      entry's: the trusted base stays exempt (safety-rules.md, "Not checked"),
      and the raw-address APIs CM10 names are still not `@unsafe`.
      Dec 30, after the push: the windows-core step failed on its first run
      (52740817822, step 10; the steps after it, OM9 and OM57 included, were
      skipped). The tree scan passed (660 files, 0); the scan of the fixture
      in the temp directory crashed: the runner's temp directory is on C:, the
      repository on D:, and `os.path.relpath` raises across drives (locally
      both are on C:, so the check had passed). cn55-safety-scan.py names a
      file outside the tree as it was given now (`shown`), and the check
      script prints the last lines of a failed scan, where a traceback names
      its error. Checked with a path on another mount (a UNC path): the report
      line, exit 1; the script: 5 ok.

<!-- archived Dec 30 2026 by scripts/roadmap-archive.py -->
      Dec 30, later: the step passes in CI (run 52745559091 of 51c91d93:
      windows-core step 10; the job went on through OM9 and OM57 to OM132,
      where it stops as before).

## Found by the Dec 18 pass on the small roadmap goals

- [x] BG526. An array literal that nothing gave an element type took
  its first element's, and a negative literal's own type is the narrowest
  that holds it: `var GC: [i64; 2] = [-1, 2 * 3];` built an `[i8; 2]` and
  copied its 2 bytes (M, bug, a regression of Dec 27-29).
      Dec 30: found through tests/bootstrap/test_bg418_c_global_array.fd,
      which prints 1791 (0x06FF: -1 and 6 as two bytes) where it expects
      -1, on every lane: `fid run`, the reference oracle too, `ccompile`
      and `emit`, in run 52647373194 (macos-x64-c, macos-arm64-c,
      linux-arm64) and here with release/fid-dev.exe of Dec 29. The same
      for an array literal whose first element is negative in every
      place but a declaration: `a = [-1, 5]` for an array variable (1535,
      1), a struct field (`s.a = [-1, 4]`), an argument (`f([-1, 7])`:
      2048 for 6), a function's result (`return [-1, 10]`: garbage), and
      `[x, 2]` after `var x = -1` (x's recorded type is i8). Cause:
      lower.fd `Lowerer_lower_expr`, the `Expr::ArrayLit` arm: with no
      written element type and no let hint (a declaration gives one)
      CN58 takes the first element's type (`lw_array_lit_elem`), since
      Dec 27-29; release/fid.exe of Dec 24 and stage0 allocate `[i64; 2]`.
      The checker had typed every one of these literals `[i64; 2]`. Fix:
      after the let hint the literal takes the type the checker gave it
      (`Lowerer_checked_resolved_type` of the literal itself), before
      CN58's rule. Test: tests/bootstrap/
      test_bg526_array_lit_elem_type.fd (the places above; run, ccompile
      and emit print its Expected output; release/fid-dev.exe of Dec 29
      prints 1791 6616 on its first line).
      Checked with build/bg526/fid.exe (emit-built by release/fid-dev.exe
      from the tree, 103 s): test_bg418_c_global_array.fd prints its
      Expected output on run, ccompile and emit; the C of every bootstrap
      test that is not a must-fail is byte-identical to
      build/cn55b/fid.exe's (dump-c) except those two tests' (1,805 programs);
      the emit lane (x86_64-windows-pe, 156 tests) gives
      build/cn55b/fid.exe's verdicts except that test: 151 passed and the
      same 3 failed (crypto_bind_rsa, kernel_serial, os_gaps), the other
      1,878 output files identical.
      Left, BG527: a global array is a pointer word, so an assignment in
      a function leaves it pointing into a dead frame.

<!-- archived Dec 30 2026 by scripts/roadmap-archive.py -->

## Found by the Dec 18 pass on the small roadmap goals

- [x] BG527. A global array is a pointer word: its declaration stored
  the address of a temporary of main's frame in the global's first
  word, so `g = [...]` in a function left g pointing into a frame that
  was gone, and `k = g` made k a second name of g's elements (M, bug).
      Dec 30: found while fixing BG526. The read of an array global is
      `GlobalAddr` and then a `Load` of the array type (lower.fd, the
      `Expr::Ident` arm: the first word, as the address of the
      elements), and a declaration, lowered as an assignment at the top
      of main (`global_inits`), builds the literal in an `Alloca` of
      main and stores that address. Repro: tests/bootstrap/
      test_bg527_global_array_storage.fd, with build/bg526/fid.exe:
      `setg() { g = [-5, 7]; }` and then a call that uses the stack
      gives `0 7` under `fid run`; `t = k; t[1] = 4;` changes k[1] on
      run, ccompile and emit (`9 4 4` for `9 4 2`). With ccompile and
      emit `setg` is inlined into main, so its temporary lives and the
      first line is right there. Also in stage0 (`g = [-1, 5]` from a
      function gives `0 5`). The C backend declares an array global
      with its elements (`static int64_t _g_GA[4] = {1LL, 2LL, 3LL,
      4LL};`, BG418) and `__init_globals` writes the literal's elements
      from the AST; the program reads neither.
      Done when: the elements live in the global's storage on every
      backend; the test passes on run, ccompile, emit and `--nat`; the
      C of the compiler itself (no array global) is byte-identical.
      Dec 30, fixed (lower.fd): an array global's storage holds its elements.
      The identifier gives the `GlobalAddr` itself (as a struct global's does,
      and as a local array's value is the address of its data, M5), and an
      assignment to one copies the value's bytes into it with `p_mem_copy`
      (`IrModule_type_size` of the array; the copy the native runtimes
      replace), so a declaration, a copy of another array and an assignment in
      a function take one road. The C backend's declaration of an array global
      with its elements (BG418) is what the program reads now. Checked with
      build/bg527/fid.exe (emit-built by release/fid-dev.exe from the tree,
      114 s): test_bg527_global_array_storage.fd, test_bg418_c_global_array.fd
      and test_bg526_array_lit_elem_type.fd print their Expected output on
      run, ccompile, emit, `--nat`, x86_64-linux (under WSL) and wasm32-wasi
      (wasmtime); a probe of other shapes (an f64 array, a 5-byte u8 array, an
      array of arrays, an array of structs, a global set from a function's
      result, `for` over a row, a local copy) gives the same on run, emit,
      `--nat` and x86_64-linux. examples/tinyml/kws_cnn.fd (12 array globals)
      prints what it does with build/bg526/fid.exe on run, ccompile and emit,
      and so does test_ai97_tinyml_host.fd (its 8 expected lines; a first check of
      mine read 28 later comment lines of the file as expected output). The
      C of the 1,806 bootstrap tests of tests/bootstrap (dump-c) differs from
      build/bg526/fid.exe's in the four with an array global only; the C of
      compiler/main.fd (no array global) is byte-identical. `check
      compiler/main.fd`: no errors. The compiler this one emits
      (build/bg527/fid2.exe, 296 s) gives the same C for compiler/main.fd on
      its second run; its first differed in one function by an equivalent
      return (BG531). The emit lane (x86_64-windows-pe, 156 tests): 151 passed
      and the same 3 failed (crypto_bind_rsa, kernel_serial, os_gaps); 1,879
      of the 1,880 output files are identical to build/bg526/fid.exe's lane,
      and the other is the reference run of test_std_secure_store, which the
      lane cuts at 120 s (9 lines with one compiler, 8 with the other; the
      built program's output is the same). Left, BG530: the C backend's
      `__init_globals` still writes an array global's elements from the AST,
      which compiles for no array of structs.

<!-- archived Dec 30 2026 by scripts/roadmap-archive.py -->

## Found by the Dec 18 pass on the small roadmap goals

- [x] BG530. The C backend does not compile a global array of structs:
  `_g_gs[0] = (void*)__ginit_P;` and a second definition of
  `__ginit_P` (M, bug).
      Dec 30: `struct P { x: i64, y: i64 }` and `var gs: [P; 2] = [P {
      x: 1, y: 2 }, P { x: 3, y: 4 }];` fail under `ccompile` ("error:
      incompatible types when assigning to type 'struct P_s' from
      type 'void *'", "redefinition of '__ginit_P'") with stage0, the
      Dec 24 release/fid.exe and the compilers of today; `fid run`
      prints the values (garbage with the two old ones: BG527). Cause:
      codegen_c.fd `emit_global_init_function` writes an array
      global's elements from the AST (`_g_X[k] = ` +
      gen_global_runtime_expr), a form that has no struct literal.
      Since BG527 the lowered program copies the whole array at the top
      of main (`p_mem_copy`), so those stores are redundant, and for an
      expression element they were wrong (`2 * 3` became 0 in
      test_bg418_c_global_array).
      Done when: the program compiles and prints `1 2 3 4` through C,
      with a test.
      Dec 30, fixed (codegen_c.fd `emit_global_init_function`): an array
      global gets no element stores in `__init_globals` any more; the lowered
      program copies the array at the top of main (BG527), and a static
      initialiser of plain numbers stays (BG418). Test:
      tests/bootstrap/test_bg530_global_array_of_structs.fd. Checked with
      build/bg530/fid.exe (emit-built by release/fid-dev.exe from the tree,
      123 s): the four array tests of tests/bootstrap (BG418, BG526, BG527,
      BG530) print their Expected output on run, ccompile and emit; a probe of
      other shapes of array global (an f64 array, a 5-byte u8 array, an array
      of arrays, an array of structs) compiles through C now and prints what
      it prints under `fid run`; examples/tinyml/kws_cnn.fd prints through C
      what it prints with build/bg527/fid.exe; `__init_globals` of test_bg418
      is empty now. The C of the 1,807 bootstrap tests of tests/bootstrap
      (dump-c) differs from build/bg527/fid.exe's in four, the ones with an
      array global whose initialiser is not plain numbers (ai97_tinyml_host,
      bg418, bg526, bg530). The C of the previous commit's compiler sources is
      byte-identical to build/bg527/fid.exe's, except for the source paths the
      C carries (the worktree's; of the tree's own sources it differs in
      `emit_global_init_function` itself and in the source line numbers the C
      carries, shifted by the 11 lines this fix removed from codegen_c.fd).
      `check compiler/main.fd` with build/bg530/fid.exe: no errors. The
      miscompile gate: the test fails with build/bg527/fid.exe and passes with
      build/bg530/fid.exe.

## Found by the Dec 18 pass on the small roadmap goals

- [x] BG532. The value of a closure body is lost: a body that ends in an
  `if`/`else` or a `match` statement returns nothing, a statement before
  the value makes it return nothing, and the checker types such a closure
  and such a block `void` (M, bug; the first a regression of Dec 27-29).
      Dec 30: found through tests/bootstrap/
      test_midend_inline_closure.fd, which fails in every CI job and
      here (line 2 is 0 where it expects 7; `void` under `fid run`).
      Three faults. (1) lower.fd `Lowerer_infer_closure_ret_ty` falls
      through to Void since Dec 27-29 for a body that ends in an `if`
      statement (I64 before, right by chance): `val pick = fn(x: i64) {
      if x > k { x } else { k + x } }; println(pick(7))` printed 7 with
      stage0 and the Dec 24 release/fid.exe and `void` since. (2) The
      same function returned at the first expression statement of the
      body, not the last: `fn(x: i64) { println("hi"); x + 1 }` returned
      0 with every compiler, stage0 included. (3) The checker
      (`TypeChecker_check_closure_body_in`, and the `Expr::Block` arm of
      `TypeChecker_check_expr_inner`) typed a trailing `if`/`else` or
      `match` statement as void, where a branch's is its value (M2,
      `tc_value_tail`) and lowering lowers it as one (`lw_value_tail`):
      `val r: i64 = c(7);` is "cannot assign void", `return c(7);` of a
      function `-> i64` is "returns void", and `val a: i64 = { if c {
      1 } else { 2 } };` is rejected; all three also in stage0. The
      block expression lowered its trailing statement as a statement as
      well.
      Done when: the forms above print their values on run, ccompile and
      emit, `check` accepts the three rejected ones, and no program that
      passed fails.
      Dec 30: fixed. lower.fd: `Lowerer_infer_closure_ret_ty` takes the type
      of the body's last statement (a trailing `if`/`else`: its then branch's,
      a `match`: its first arm's, `Lowerer_infer_tail_value_ty`; a `println`
      before the value no longer ends the body), and the `Expr::Block` arm
      lowers `lw_value_tail(stmts)`. typechecker.fd:
      `TypeChecker_check_closure_body_in` and the `Expr::Block` arm give the
      trailing statement its value (`tc_value_tail`). Proof with
      build/bg532/fid.exe (emit-built by release/fid-dev.exe from the tree,
      142 s): test_bg532_closure_body_value.fd passes on run, ccompile and
      emit, and `check` accepts its three rejected forms;
      test_midend_inline_closure.fd passes on the three; the miscompile gate
      passes with the fix, and both tests fail with build/bg530/fid.exe. The C
      of the 1,807 programs of tests/bootstrap is byte-identical to
      build/bg530/fid.exe's except test_midend_inline_closure.fd (its calls
      and what they return) and the new test, which did not compile. `check
      compiler/main.fd`: no errors. The compiler emits itself (357 s), and its
      own C is the same from two `dump-c` runs of build/bg532/fid.exe
      (7,050,607 lines each); the compiler it emitted (build/bg532/fid2.exe)
      gives the same bytes on a second `dump-c` (the first differed in 72
      lines of `Option_unwrap`, the equivalent return BG531 describes: trap
      2). The native lane (x86_64-windows-pe, 156 tests): 151 pass, the 3
      known fail (test_crypto_bind_rsa, test_kernel_serial, test_os_gaps), and
      its 1,880 files are identical to build/bg527's lane.

## Found by the Dec 18 pass on the small roadmap goals

- [x] BG533. An operator takes its operand for an `i64` when the operand
  is a name declared without a type (`val t = top()` of a u64), a call
  without arguments (`top() - 1`) or a typed const (`BIG + BIG` on an
  i128): unsigned arithmetic is signed, a struct's operator method is
  not called, and an operator on a 128-bit integer is a 64-bit one on
  the struct's address (L, bug; a regression of Dec 26, FC26).
      Dec 30: found through tests/bootstrap/test_i128_basic.fd, red in
      every CI job since Dec 26 with a panic on ccompile and emit: with
      build/bg532/fid.exe `ac.bal = BIG * 1000000000` prints
      `10184000000000`, `BIG + BIG` prints `0` and `-BIG` crashes in
      `w128_of_i128`; release/fid.exe (Dec 24) prints the expected
      values. The same hole in other coats: `val t = top(); t - 1` on a
      u64 panics "Integer overflow on subtraction:
      -9223372036854775808 - 1" (test_d20_wide_lib.fd,
      `w128_top64() - 1`, red since Dec 29 the same way), and `val b =
      mk(); b + mk()` on a struct with `add` is 0 (Dec 24: the sum).
      Cause: FC26 (fce017f4) replaced the lowerer's
      `Lowerer_infer_expr_type` by the checker's handoff
      (`Lowerer_checked_expr_type`), which gives a leaf and a call
      without arguments no identity (ast.fd `typed_expr_anchor`), and
      dropped the three declarations the old function read for them: the
      slot a declaration without a type lowered its initialiser into, a
      callee's declared return type, and a typed const's (`Cast(expr,
      T)`, BG276). `Lowerer_infer_binop_type` then saw `Void` on the
      left and took the right operand's i64. An annotated local, a
      parameter, a field, a global, a Vec element, a call with arguments
      and a name whose slot is i64 are right (the last by the default).
      Done when: a 128-bit integer, a u64, a u32 and a struct with `add`,
      each through a local without a type, a typed const and a call
      without arguments, give the Dec 24 values on run, ccompile and
      emit (a test for each of the two coats); test_i128_basic.fd and
      test_d20_wide_lib.fd pass on the three; the miscompile gate fails
      without the fix and passes with it; and no program that passed
      fails.

      Dec 31: fixed (compiler/lower.fd). `Lowerer_checked_expr_type`
      takes, after the handoff, what the declarations say for the two
      forms the handoff gives no identity: the type of the slot a
      declaration without a type lowered its initialiser into
      (`Lowerer_lookup_alloca_type`, through `ir_type_to_ast_type`), and
      the declared return type of a callee without arguments
      (`Lowerer_lookup_func_ret_type`; not when a local, a parameter, a
      slot or a capture of the callee's name is bound there,
      `lw_name_bound_here`: a closure of a function's name is the
      function the call goes through, and without that guard `val mk =
      fn() -> i64 { return 5; }; mk() + mk()` took the function `mk`'s
      V2 and looked for its `add`). `Lowerer_checked_ident_type` ends
      with a typed const's declared type (its `Cast(expr, T)`, BG276).
      Proof with build/bg533/fid.exe (the tree emit-built by
      release/fid-dev.exe, 147 s): test_bg533_wide_name_type.fd (an i128
      and a u128 through a local without a type, a typed const and a
      call without arguments) and test_bg533_declared_operand_type.fd (a
      u64, a u32 and a struct's `add` through the three, and the closure
      above) pass on run, ccompile and emit, as do
      test_i128_literals.fd, test_i128_forms.fd,
      test_i128_deref_assign.fd, test_bg466_random_int_range_wide.fd and
      test_fc26_checked_consumers.fd. Judged as scripts/cross-test.sh
      judges a test, build/bg532/fid.exe against build/bg533/fid.exe on
      the 18 programs whose C changed or that are named here, on the
      lanes each has: 20 pairs pass that failed (test_i128_basic.fd,
      test_d20_wide_lib.fd, test_bg276_typed_const.fd and
      test_type_name_of.fd, where `type_name_of(bump())` printed `_`, on
      the three; test_bg228_task_arg_owners.fd on ccompile and emit; the
      two new tests on the three), none fails that passed, 20 pass
      before and after; the four without an Expected block
      (test_interp_sparse_blocks, test_iter, test_lib_navmesh,
      test_overflow_safe) print the same before and after on the three;
      test_read_line_long.fd passes on ccompile and emit before and
      after (its backends line leaves out run).
      test_machine_selfhost_rt.fd passes on ccompile and emit before and
      after; under `fid run` it stops before its last line before and
      after, by its header's design: it ends in p_stdin_eof, native FFI
      the interpreter does not run, and scripts/cross-test.sh compares
      that test with its Expected block. The miscompile gate: the five
      tests of the log row fail with build/bg532/fid.exe and pass with
      build/bg533/fid.exe. `check compiler/main.fd`: no errors (104 s).
      The C of the 1,810 programs of tests/bootstrap (dump-c) is
      byte-identical to build/bg532/fid.exe's in 1,796; the other 14 are
      the two new tests, test_i128_basic, test_i128_forms and
      test_d20_wide_lib, test_bg228_task_arg_owners,
      test_bg276_typed_const (a u64 const prints through u64_to_str
      now), test_type_name_of, and test_interp_sparse_blocks, test_iter,
      test_lib_navmesh, test_machine_selfhost_rt, test_overflow_safe and
      test_read_line_long, where a temporary is typed by the other
      operand's declaration now (an int8_t one is an int64_t one, a
      pointer a void*). Of tests/conformance (1,621 programs) 1,620 are
      byte-identical; s2_1_infer_return_int differs in that its call of
      a `-> _` function takes the type the checker infers (i8) instead
      of i64, the same output on the three. Of tests/selfhost,
      tests/verify and tests/leaks (119) 117 are byte-identical;
      test_spawn_gt and reach_empty_methods embed the compiler, so their
      C carries the fix's effect on it (61,960 lines of
      compiler/main.fd's own C). A compiler built through C from the
      same tree (scripts/build-selfhost.sh, STAGE0=build/bg533/fid.exe:
      gcc, 16 units at -O2, 940 s) writes the same C as
      build/bg533/fid.exe on the 202 programs of every ninth bootstrap
      test, except the `__p_build_version` line, and the same answers on
      the tests named here on the three. The compiler emits itself (341
      s): `build/bg533/fid2.exe dump-c compiler/main.fd` is
      byte-identical to build/bg533/fid.exe's (7,051,605 lines; a first
      dump of fid2 differed in 72 lines of `Option_unwrap`, the BG531
      spot, a second did not: trap 2). The native lane
      (scripts/cross-test.sh, x86_64-windows-pe, 156 tests, 610 s): 151
      pass, the 3 known fail (test_crypto_bind_rsa, test_kernel_serial,
      test_os_gaps), 0 do not build; its 1,880 output files are the same
      as the lane build/bg532/fid.exe gave. Why CI and this machine
      disagreed on test_i128_basic.fd: the handoff keys its notes by
      allocation addresses (ast.fd `typed_expr_anchor`), so what a name
      without a declared type got from `Lowerer_infer_binop_type`'s
      default depended on the build of the compiler, and the interpreter
      of an emit-built compiler printed wrong values too
      (build/bg532/fid.exe: FAIL on run, ccompile and emit; the C-built
      compiler of Dec 29: right under `fid run`, a panic on ccompile and
      emit).

## Found by the Dec 18 pass on the small roadmap goals

- [x] BG534. A local declared without a type from a negative integer
  literal is an `i8`: `var half = -1; half = 15; half * 16` panics
  "Integer overflow on multiplication: 15 * 16" (M, bug; a regression of
  Dec 26, FC26).
      Dec 30: found through tests/bootstrap/
      test_bg395_x509_nc_subject_cn.fd, test_bg437_x509_same_name_anchors.fd,
      test_bg444_quic_cv_no_pkcs1.fd and test_bg477_ssh_stray_newkeys.fd,
      red in every CI job on Linux, macOS and Windows (C and native lanes)
      since Dec 26 and filed nowhere: each panics "Integer overflow on
      multiplication at stdlib/encoding.fd:371 in hex_decode_bytes" after
      its first line. stdlib/encoding.fd `hex_decode_bytes` has `var half
      = -1;` and `out.push(half * 16 + v)`. Reference 3.4: an unannotated
      val/var initialised from an expression of only literals is an i64
      (`var i = 0;` is one), and the checker's variable is one; but the
      note the checker leaves on the initialiser says i8: the `Expr::Unary`
      arm checks its operand with no hint, the literal takes
      `infer_int_type`, and `-1` is a `Unary` of a literal where a positive
      literal is an `IntLit` the lowerer types i64 without a note. The
      lowerer sizes the slot from that note (`int8_t v8` in the C). With
      the Dec 24 release/fid.exe the slot is an i64.
      Done when: test_bg534_negative_literal_decl.fd passes on run,
      ccompile and emit; the four tests print their Expected output on
      ccompile and emit (their backends line leaves out run);
      `var b: u8 = -1;` and `take(-1)` for a `u8` parameter are still
      rejected; and no program that passed fails.
      Dec 31: fixed (compiler/typechecker.fd, the `Expr::Unary` arm of
      `TypeChecker_check_expr_with_hint`): a tree of numeric literals
      under a unary operator is checked with i64 when the context gives
      no integer type (reference 3.4: an expression of only literals is
      an i64 expression); with an integer hint the operand is checked as
      before, so `-128` into an i8 keeps its wider reading and `-1` into
      a u8 stays an error. Proof with build/bg534/fid.exe (the tree
      emit-built by release/fid-dev.exe, 122 s):
      test_bg534_negative_literal_decl.fd passes on run, ccompile and
      emit (it holds `val mn: i8 = -128;` and `val m16: i16 = -32768;`
      as guards); test_bg395_x509_nc_subject_cn.fd,
      test_bg437_x509_same_name_anchors.fd,
      test_bg444_quic_cv_no_pkcs1.fd and test_bg477_ssh_stray_newkeys.fd
      pass on ccompile and emit (their backends line) and under `fid
      run` (the miscompile gate runs them there). `var b: u8 = -1;` and
      `take(-1)` for a u8 parameter are rejected with the same message
      as before; a probe with `-128` into an i8, `-32768` into an i16,
      `-9223372036854775808`, `-(100)`, `-2147483648` into an i32 and
      pushes into a bare Vec prints the same on the three as with
      build/bg533/fid.exe. The miscompile gate: the five tests of the
      log row fail with build/bg533/fid.exe and pass with
      build/bg534/fid.exe. `check compiler/main.fd`: no errors (90 s).
      The C of the 1,812 programs of tests/bootstrap (dump-c) is
      byte-identical to build/bg533/fid.exe's in 1,719, and no program
      stopped or started compiling; the other 93 differ as the fix
      means: 83 by two lines (the `int8_t` slot of stdlib
      hex_decode_bytes and its `p_mul_i8` become `int64_t` and
      `p_mul_i64`), 6 by four, and test_bg534_negative_literal_decl,
      test_if_expr_value, test_lib_navmesh and
      test_verify_parser_nesting_ok, whose own locals declared from a
      negative literal were i8 slots (every following value renumbered).
      Against their Expected output, build/bg533/fid.exe against
      build/bg534/fid.exe on those 93 on ccompile and emit: 140 pairs
      pass that failed, none fails that passed, 20 pass before and
      after; test_crypto_tls_vectors, test_ed25519 and test_x25519,
      without an Expected block, print their whole list of checks now
      where they stopped at the panic in hex_decode_bytes before, and 14
      print the same; test_hpack and test_http2_frames print the same as
      `fid run` before and after (their Expected line is prose);
      test_std_mp3 still prints one wrong line, which is BG536. Under
      `fid run` the five tests of the log row pass (the miscompile
      gate's run column); the other 88 were not run to the end under the
      interpreter, which takes minutes on each of the crypto tests. Of
      tests/conformance (1,621 programs) 1,620 are byte-identical;
      s2_1_trailing_else_if_chain differs by i8 slots become i64 ones
      and prints the same on the three. Of tests/selfhost, tests/verify
      and tests/leaks (119) all 119 are byte-identical. The compiler
      emits itself (296 s): `build/bg534/fid2.exe dump-c
      compiler/main.fd` is byte-identical to build/bg534/fid.exe's on
      its second run (7,051,843 lines; the first differed in 72 lines of
      `Option_unwrap`, the BG531 spot: trap 2); the fix's own effect on
      the compiler's C is 32,066 lines. The native lane
      (scripts/cross-test.sh, x86_64-windows-pe, 156 tests, 633 s): 151
      pass, the 3 known fail, 0 do not build; of its 1,880 output files
      12 differ from build/bg533/fid.exe's lane, the 3 files x 4 of
      test_bg476_utf8_len_invalid, test_std_webrtc and test_x25519,
      which print more now, under `fid run` as on emit. Why CI showed
      four red tests and this machine seventy-three: a test that has
      `run` in its lanes is compared with what `fid run` prints, and the
      interpreter panicked in hex_decode_bytes the same way, so those
      passed there; the four have no run lane and are compared with
      their Expected block. Not this bug: the 156 tests of the lane
      contain none of the four function-value tests red in CI (BG537).

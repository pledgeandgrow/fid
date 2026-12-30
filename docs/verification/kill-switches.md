# Kill switches (own-backend roadmap RL19)

Every optimization pass and rule group of the self-hosted compiler can be
turned off for one build, without rebuilding the compiler, so a user can
work around a miscompile on the day it is found and a developer can bisect
it to one pass. The switches are environment variables holding a comma
list of names. They are part of the build-cache key (`compiler/inc.fd`,
`compiler/nat_ir.fd` `nc_start`), so a build with a switch never reuses
code built without it.

    FID_IROPT_OFF=licm,gvn fid emit prog.fd -o prog     # two mid-end passes off
    FID_NAT_OFF=rules fid emit prog.fd --target aarch64-linux -o prog
    FID_IROPT_ON=all FID_IROPT_OFF=sra fid emit prog.fd -o prog

To find the pass behind a wrong result: build the program with each switch
of the tables below off in turn (`scripts/pass-matrix.sh <target> prog.fd`
does it for the native targets) and look for the one that makes the output
right; then shrink the program (`scripts/fuzz/reduce.py`) and log it
([miscompile-log.md](miscompile-log.md)).

`scripts/switch-check.sh` reads the compiler's source for every switch it
tests (`iro_pass_on`, `ime_on`, `ng_on`, `ru_on`, `eg_on`, `ru_opt_in`) and
fails when one is missing from this page, or when this page names one the
compiler no longer reads; CI runs it on every push. `scripts/pass-matrix.sh`
takes its lists from the same place.

Which paths read them: the mid-end (`compiler/iropt.fd`, `iropt_me.fd`,
`rules.fd`, `egraph.fd`) runs on the native paths (`fid emit`: pe_ir on
Windows, nat_ir for the Linux and macOS targets and `--nat`) and by default on
the C path (`ccompile`, `dump-c`). `--no-iropt` or `FID_C_IROPT=0` restores the
old C pipeline; an explicit `--iropt` overrides the environment opt-out. The
interpreter (`run`) has no IR optimizer.

The `--no-pass=a,b` flag (or `--no-pass a,b`; `compiler/checks.fd`
`iro_cli_off`) adds names to the off lists that `iro_named_off` reads:
the mid-end's, the rules' (`ru_on`) and the e-graph's (`eg_on`). nat_ir's
own `ng_on` reads `FID_NAT_OFF` only.

## Pass pairs against the expected output (OM130)

`scripts/pass-pairs.py` (Python, standard library only) tests how the
mid-end's passes depend on each other. Where `pass-matrix.sh` compares a
build with one switch off against the build with all on, this script
compares every build with the program's own `// Expected output:` block
(and `// Expected exit: N`), the same comparison as `cross-test.sh`. Its
rounds: `base` (all as shipped), `singles` (each default-on pass off),
`pairs` (two passes that feed each other both off: inline and sccp, gvn
and licm, dse and promote, iv and unroll, ... the list and why each pair
is in it are at the top of the script) and `on` (each opt-in pass of
`FID_IROPT_ON` alone and with each of its partners off, e.g. rotate with
licm, loops or version off). The compiler has no switch for the order of
its passes, so order is exercised by taking out what runs between two
passes and by putting opt-in passes into the pipeline. The pass lists come
from the compiler's source (`iro_pass_on`, `ime_on`, `IME_DEFAULT_ON`), so
a new pass is in the singles round at once.

    FID=release/fid.exe python scripts/pass-pairs.py              # default corpus, emit
    BACKEND=nat JOBS=2 LIMIT=10 python scripts/pass-pairs.py
    PAIRS="gvn,licm +ipcp,inline" ROUNDS="pairs" python scripts/pass-pairs.py tests/midend/licm.fd
    python scripts/pass-pairs.py --dry-run                         # the plan; nothing runs

The corpus is `tests/midend/*.fd` and 35 programs of `tests/bootstrap`
(loops, both inliners, closures, floats, strings, struct and enum
payloads, tail calls), or the files given. `BACKEND=emit|nat|ccompile|run`.
`ccompile` explicitly sets `FID_C_IROPT=1` (also the shipped default); use
`FID_C_IROPT=0` in a separate control run for the old no-mid-end pipeline.
`run` has no optimizer, so only the base round runs there.
`PAIRS`, `ON`, `SINGLES` replace a round's list (a word is a comma list of
passes off; `+name` turns one on); `ON_PARTNERS=all` pairs every opt-in
pass with every default-on pass; `ROUNDS`, `JOBS`, `LIMIT`, `TIMEOUT`,
`EMIT_ARGS`, `RUNNER` (e.g. a qemu for `EMIT_ARGS="--target
aarch64-linux"`), `KNOWN` (expected failures, `<config> <program>` per
line, `*` for any config). A pass name the compiler does not read, or an
opt-in pass named as off, is a usage error (exit 2), since it would test
nothing. Results: `build/pass-pairs/<backend>/results.tsv` (a row per
run), `matrix.tsv` (program x configuration verdicts), `summary.txt` (a
line per configuration; a failing pair whose passes each pass alone is
marked "pair only") and the output of every failing run under `out/`. A
program that fails with every pass on is reported once (`base`) and not
again for each configuration failing the same way. Exit status 1 on any
other difference. The default plan is about 110 configurations x 51
programs (some 5,600 builds): use `LIMIT`, `ROUNDS` or a file list for a
quick run.

## Language checks

These turn off a check of the front end for one build, to compare against
or to work around it; every backend reads them (they act before lowering).

| Switch | What it turns off |
|---|---|
| `FID_ENSURE_OFF=1` | the run-time checks of `given` conditions on entry (CN50) and of `ensure` conditions at each return (CN49, parser.fd `pd_ensure_off`) |
| `FID_UPSERT_OFF=1` | FC119 (Dec 4, every backend): `m.insert(k, m.get_or(k, d) <op> x)` (op + - * & \| ^, i64 values, string or integer keys, key/default/operand only reading) is lowered as written again, two probes. By default lower.fd `Lowerer_fc119_upsert` calls core's `HashMap_upsert_slot[_i](m, k)` once and writes the value word in place; the statement as written runs only when the key is absent (`m.insert(k, d <op> x)`) or the map cannot be written in place. Part of the IR cache key. tests/tooling/fc119-upsert-ir-check.sh |
| `FID_SCOPE_EXEC_OFF=1` | FC35 (Dec 4): a `spawn f(x)` inside a `spawn scope { }` of the same function starts with `p_thread_spawn` again. By default lower.fd `Lowerer_spawn_call_ex` emits `p_executor_spawn(exec, ..)` with the scope's executor, and the C runtime's scope end (`__p_ft_scan`) and the interpreter's (`p_executor_run_all`) join that executor's tasks (and, in C, the threads the scope's own thread started), not threads other threads started meanwhile. The C runtime's side has no switch. Part of the IR cache key. tests/bootstrap/test_fc35_scope_own_tasks.fd |
| `FID_OWN_MOVE_OFF=1` | EV8: `x = f(x)` calls an owned variant of f that adopts the caller's owner (lower.fd `lw_own_variants`); off: the plain call, which copies the buffer the first time f changes it |
| `FID_OWN_PAYLOAD=0` | an enum whose type parameter holds a plain struct (`Option<P>`, `Result<P, E>`, `Option<i128>`) owns the heap copy its payload word points at and frees it (lower.fd `lw_own_payload_on`, `Lowerer_rc_boxed_payload`); this switch turns that off, and the copy is then never freed. On by default since Dec 18: `verify-selfhost.sh` fails the same tests with it on and off (29/36, 32/36, 32/36 on the tree of that day), and the leak gate and a self-build pass with it on |
| `FID_MATCH_TAG_ONCE=0` | each arm of a `match` on an enum reads the tag again, as before OM141 (lower.fd `lw_match_tag_once`); default: the tag is read once for the match, so the arms compare one value and the chain can become a switch |
| `FID_DROP_EARLY=1` | a local that owns a str, a Vec or a map is dropped after the statement of its block that uses it last, not at the block's end (OM158; lower.fd section "drops after the last use", which lists where it applies: no `&`, cast, closure, slice, `unsafe`, `defer` or region on the name). The same lowering now covers ordinary top-level function bodies and nested statement lists; a zeroed-slot scope-exit fallback remains for early exits. Opt-in: `tests/tooling/om158_early_drop_unit.fd` checks on/off IR for last use, no use, branches, loops and each exclusion. Peak-memory benchmarks, leak gates and full backend suites have not run with it |
| `FID_TC_LOOSE=1` | CN43/CN46: type parameters, associated types and `dyn` of another trait are compatible with anything again, as before Nov 29 (typechecker.fd `tc_strict_generics`) |
| `FID_INFER_TIES=0` | 0018 (steps 0-2): by default the borrow checker takes the parameters a result borrows from from the escape check's fixpoint summaries (escape.fd `esc_publish_ties`, read by borrowck.fd `bc_sig_ties_keyed`) instead of assuming every reference parameter; this restores the elided rule. A signature with declared lifetimes keeps its declared ties; a signature without a body (a trait method) and a compilation without the escape check keep the coarse rule either way. On by default since the Dec 23 gate: `scripts/infer-ties-diff.sh` showed 0 of 4643 tests differing between the two rules |
| `FID_UNSAFE_COMPILER=0` | CN55: the compiler's own modules (`compiler::*`) are exempt from the `unsafe` rule again, as before Dec 1, and an i64 becomes a str in them without a cast again (the compiler's old "a str is a word" conversion, typechecker.fd `types_compatible`), as before Dec 29 (typechecker.fd `tc_unsafe_compiler_mode`). Unset or 1 (the default): the compiler's modules are held to the `unsafe` rule and a word becomes a str in them only through an explicit `unsafe` cast or core's wrappers (`arg_at`, `env_var`, `read_file`, `read_line`, `p_str_take`); every stdlib module outside the trusted base (core, vec, the runtimes) was never given the conversion and errors on it either way. `FID_UNSAFE_COMPILER=2` is an accepted alias of the default (until Dec 29 it was the mode that counted the word-as-string sites) |

## Mid-end passes, on by default: `FID_IROPT_OFF`

| Switch | Pass (compiler/iropt.fd unless named) |
|--------|---------------------------------------|
| `FID_IROPT_OFF=closuredevirt` | closure-environment indirect calls resolved to direct calls before inlining (LG5/LG6) |
| `FID_IROPT_OFF=hofspec` | higher-order functions cloned per known closure (LG5) |
| `FID_IROPT_OFF=fold` | constant folding |
| `FID_IROPT_OFF=dce` | dead-code elimination |
| `FID_IROPT_OFF=tailcall` | self tail calls become loops (also off when `IRO_TAILCALL` is false) |
| `FID_IROPT_OFF=specvec` | CN24: `spec` (WP14) leaves Vec_get, Vec_set, Vec_len and Vec_push alone, which pe_ir and nat_ir expand at the call site by name (`iro_spec_backend_inline`); off: they are cloned per constant argument (`Vec_get_sc2_0`), a whole call each |
| `FID_IROPT_OFF=tailacc` | CN22: `return x + f(args)` in f becomes a loop with an accumulator (fib), only when every added and returned value is >= 0 and nothing else in f can panic (`iro_tacc_ok`); also off when `IRO_TAILACC` is false or `tailcall` is off. Tests: test_cn22_tailacc.fd, test_cn22_tailacc_overflow_fail.fd |
| `FID_IROPT_OFF=gvn` | global value numbering (also `IRO_GVN`) |
| `FID_IROPT_OFF=licm` | loop-invariant code motion (also `IRO_LICM`) |
| `FID_IROPT_OFF=iv` | induction variables (also `IRO_IV`) |
| `FID_IROPT_OFF=branchfacts` | facts from branch conditions used in the blocks they dominate |
| `FID_IROPT_OFF=sccp` | sparse conditional constant propagation |
| `FID_IROPT_OFF=promote` | locals promoted from memory to values (mem2reg), in the functions `ssa` does not take (ME3, `iro_promote_here`) |
| `FID_IROPT_OFF=devirt` | a dynamic call whose receiver is a `MakeDyn` of a known type made direct (WP16) |
| `FID_IROPT_OFF=gconst` | never-written globals folded to their initializer (WP18) |
| `FID_IROPT_OFF=icf` | identical-function folding: equal IR functions (generic instances, specialized clones) call through the first (WP19; whole program only) |
| `FID_IROPT_OFF=quietcall` | unused calls that end, never panic and write nothing removed; quiet calls out of any loop block (OP25, iropt.fd iro_quiet_fns) |
| `FID_IROPT_OFF=guardcall` | calls with no effect but a panic moved out of loops by the licmguard guard (OP25, iropt_me.fd ime_guard_moves) |
| `FID_IROPT_OFF=nowritecall` | memory facts kept across calls that write nothing (OP25, LF5/LF6, iropt_me.fd ime_writes) |
| `FID_IROPT_OFF=dse` | dead-store elimination (OP8: on by default since Nov 15; opt-in through FID_IROPT_ON before) |
| `FID_IROPT_OFF=dalloca` | OM134 (Dec 4): stack slots nothing uses after promote, dse and dce are deleted (not those @zeroize, @persist or a scope-end drop names, nor, under `-g`, a named local); on by default, counted as "dead allocas" under FID_IROPT_STATS=1 |
| `FID_IROPT_OFF=tagcse` | OM150 (Dec 4): an enum's tag word (an i64 load at field 0) loaded again in a block the first load dominates (the else chain of a match, `if let` chains, a match nested in an arm, a later match of the same value) reuses the first load when no store, struct copy or call on any path between them may write it (iropt_me.fd `ime_tag_cse`, after gvn); on by default, "iropt: tagcse N tag loads removed" under FID_IROPT_STATS=1 |
| `FID_IROPT_OFF=deadf` | dead functions removed after the mid-end when the module has a main (roots: main and `p_*` only; on by default, opt-in through FID_IROPT_ON before; tests/tooling/wp-defaults-check.sh runs the suite both ways) |
| `FID_IROPT_OFF=envtrim` | unused closure-environment parameters removed (WP7; changes calling conventions; on by default since Nov 17, opt-in through FID_IROPT_ON before) |
| `FID_IROPT_OFF=spec` | functions with mixed constant/varying parameters cloned per hot constant (WP14, `iro_call_weights`; each clone checked by `tv_spec_witness` under `--validate`; on by default since Nov 17, opt-in through FID_IROPT_ON before) |
| `FID_IROPT_OFF=dynspec` | a function taking a `dyn` parameter cloned per concrete type its callers pass, so its trait calls on it become direct (inlinable) calls |
| `FID_IROPT_OFF=fielddevirt` | a trait or closure call on a value read from a struct field, every store of which stores one dyn type or one closure target, made direct (OP14) |
| `FID_IROPT_OFF=licmcall` | calls moved out of loops by LICM (whole program only, with the callees' clobber masks); off: calls stay where they are |
| `FID_IROPT_OFF=vecguard` | pe_ir only: a loop over lists copied behind one test of the lists' headers, so the copy tests no header per element; its bounds checks stay (`iro_vecguard_module`). Tests: test_pe_vec_guard.fd, test_pe_vec_guard_oob_fail.fd |
| `FID_IROPT_OFF=midreach` | the mid-end works only on the functions main reaches (`iro_mid_reach`, pe_ir_reachable_functions); off: every function |

`FID_IROPT_STATS=1` prints how many functions each pass changed.

## Mid-end passes of `ime_on`, opt-in or on by default: `FID_IROPT_ON`

Read by `ime_on` (compiler/iropt_me.fd). A pass is opt-in
(`FID_IROPT_ON=all` or a comma list) until the suite has run with it on
and off; then it goes into `IME_DEFAULT_ON` and is on unless
`FID_IROPT_OFF` names it. On Nov 21, 15 of the 27 are on by default:
loops, sra, loadhoist, forward, matchfacts, inline2, ssa, ssaexit (since
Nov 16) and unroll, linear, placefwd, vecalias, version, inlineclo,
lendref (since Nov 17). `FID_IROPT_OFF=<name>` still turns one off when
`all` turned it on.

| Switch | Pass |
|--------|------|
| `FID_IROPT_ON=branchfold` | branches on known conditions folded (ME12) |
| `FID_IROPT_ON=ipcp` | interprocedural constant propagation (WP13; miscompile M9 before its fix) |
| `FID_IROPT_ON=simplify` | algebraic identities and reassociation of constant steps (`iro_simplify`) |
| `FID_IROPT_ON=inline2` | inlining with a cost model, bottom-up over the call graph (ME20, ME21; iropt_me.fd). On by default since Nov 16 (`IME_DEFAULT_ON`): `FID_IROPT_OFF=inline2` |
| `FID_IROPT_ON=loops` | loops in canonical form (ME22). On by default since Nov 16 (`IME_DEFAULT_ON`): `FID_IROPT_OFF=loops` |
| `FID_IROPT_ON=ivsr` | induction-variable strength reduction in `@wrapping` code (ME23) |
| `FID_IROPT_ON=unroll` | full unrolling of short one-block loops (ME24; `--size` turns it off). On by default since Nov 17 (`IME_DEFAULT_ON`): `FID_IROPT_OFF=unroll` |
| `FID_IROPT_ON=sra` | scalar replacement of struct locals (ME26). On by default since Nov 16 (`IME_DEFAULT_ON`): `FID_IROPT_OFF=sra` |
| `FID_IROPT_ON=switch` | a chain of `x == k` tests lowered to a balanced tree (ME28) |
| `FID_IROPT_ON=loadhoist` | loads moved out of loops that cannot change them (LF5). On by default since Nov 16 (`IME_DEFAULT_ON`): `FID_IROPT_OFF=loadhoist` |
| `FID_IROPT_ON=forward` | store-to-load forwarding and repeated loads removed (LF6). On by default since Nov 16 (`IME_DEFAULT_ON`): `FID_IROPT_OFF=forward` |
| `FID_IROPT_ON=storesink` | OM137: nonescaping scalar stores sink within their block toward the first read, without crossing slot accesses, calls, trapping/debug/region or CFG boundaries (`compiler/opt_motion.fd`; `ime_store_sink_pass`) |
| `FID_IROPT_ON=matchfacts` | in a match arm, the scrutinee's tag is a constant (LF23). On by default since Nov 16 (`IME_DEFAULT_ON`): `FID_IROPT_OFF=matchfacts` |
| `FID_IROPT_ON=ssa` | the SSA round trip (`compiler/ssa.fd`, ME3/ME15): locals become values with phis, dead phis and stores go, phis go back to slots before any backend reads the IR. On by default since Nov 16 (iropt_me.fd `IME_DEFAULT_ON`): `FID_IROPT_OFF=ssa` turns it off |
| `FID_IROPT_ON=ssaexit` | with `ssa`: after a counted loop with constant bounds, its variable is a constant (ME23 exit values). On by default since Nov 16 (`IME_DEFAULT_ON`): `FID_IROPT_OFF=ssaexit` turns it off |
| `FID_IROPT_ON=inlineclo` | inline2's once-called rule for closures alone, when inline2 is off (WP16). On by default since Nov 17 (`IME_DEFAULT_ON`): `FID_IROPT_OFF=inlineclo`; tests/tooling/inlineclo-check.sh |
| `FID_IROPT_ON=lendref` | with dse, loadhoist, forward or matchfacts: what a call lent by reference cannot change kept known across it (whole program only). On by default since Nov 17 (`IME_DEFAULT_ON`): `FID_IROPT_OFF=lendref`; tests/tooling/lendref-check.sh |
| `FID_IROPT_ON=licmguard` | calls with no effect but a panic moved out of loops behind a guard (OP25, `ime_guard_moves`; with `FID_IROPT_OFF=guardcall` not); tests/tooling/licmguard-check.sh |
| `FID_IROPT_ON=linear` | a `@linear` struct parameter (held by this function alone, reference §8.7) checked for aliasing as a local is (OP26). On by default since Nov 17 (`IME_DEFAULT_ON`): `FID_IROPT_OFF=linear` |
| `FID_IROPT_ON=placefwd` | forwarding (LF6) of a second read of the same element (`ime_same_elem`: another GetElemPtr of the same data and index). On by default since Nov 17 (`IME_DEFAULT_ON`): `FID_IROPT_OFF=placefwd` |
| `FID_IROPT_ON=promote` | the old promotion of locals to values in every function, also where `ssa` runs (ME3: retired there, `iro_promote_here`; with `FID_IROPT_OFF=ssa` it runs everywhere anyway) |
| `FID_IROPT_ON=rotate` | loop rotation on the IR (ME23, `ime_rotate`), last on each function |
| `FID_IROPT_ON=soleown` | `vec_own` on a Vec nothing shares removed (LF16, `iro_vec_locals`), before inlining. On by default (`IME_DEFAULT_ON`): `FID_IROPT_OFF=soleown` |
| `FID_IROPT_ON=vecalias` | the alias rules of an owned Vec's elements (LF3: elements of two owners never overlap; a call writes a home slot's elements only when given something derived from it); `FID_IROPT_STATS` prints `iropt: vecalias N`; tests/tooling/vecalias-check.sh. On by default since Nov 17 (`IME_DEFAULT_ON`): `FID_IROPT_OFF=vecalias` |
| `FID_IROPT_ON=vecdata` | the data pointer and runtime element code of a `Vec<i64>` a loop only reads moved out of the loop; proven-in-bounds reads become `vec_ld` calls, preserving byte/word width and signedness (OP9), then forwarding again (OP26) |
| `FID_IROPT_ON=vecloop` | counted `Vec<f64>` elementwise loops and eligible reductions replaced by packed `p_simd_*` calls, with a scalar remainder (OP26, `ime_vec_loop_try`). On by default (`IME_DEFAULT_ON`): `FID_IROPT_OFF=vecloop` |
| `FID_IROPT_ON=slp` | groups of 2-4 independent same-operation f64 expressions packed into `p_simd_*` calls, then extracted back to their scalar uses (`ime_slp`). On by default (`IME_DEFAULT_ON`): `FID_IROPT_OFF=slp` |
| `FID_IROPT_ON=vecsroa` | a small local Vec of words becomes stack slots (LF14, `iro_vec_locals`), before inlining. On by default (`IME_DEFAULT_ON`): `FID_IROPT_OFF=vecsroa` |
| `FID_IROPT_ON=version` | loops versioned: a copy without the checks a counted loop proves, the original kept for the other case (ME25). On by default since Nov 17 (`IME_DEFAULT_ON`): `FID_IROPT_OFF=version` |

## Backend passes and rule groups: `FID_NAT_OFF`

Read by the machine layer (`compiler/nat_ir.fd` `ng_on`: the Linux and
macOS targets and `--nat` Windows) and by the rule passes it runs
(`rules.fd` `ru_on`, `egraph.fd` `eg_on`).

| Switch | What turns off |
|--------|----------------|
| `FID_NAT_OFF=promote` | locals kept in registers (they stay in frame slots) |
| `FID_NAT_OFF=ipra` | interprocedural clobber sets: every call clobbers every caller-saved register |
| `FID_NAT_OFF=x64caller` | FC6: x86-64 allocates r10/r11 as caller-saved registers where calls and ad/ad2 emission scratches do not clobber them; off: the integer pool is empty again (tests/nattools/fc6_caller_pool_unit.fd) |
| `FID_NAT_OFF=cloclobber` | FC7: a closure call (`CallPtr` through word 0 of an environment whose function is known) takes the union clobber mask of its possible targets; off: every closure call clobbers every caller-saved register (`ng_clo_set_id`, `ng_clo_set_mask`) |
| `FID_NAT_OFF=fold` | identical-function folding |
| `FID_NAT_OFF=hint` | move-coalescing hints to the allocator |
| `FID_NAT_OFF=coalesce` | copies between virtual registers merged |
| `FID_NAT_OFF=remat` | spilled constants rematerialised instead of reloaded (a spilled rematerialized value takes no slot) |
| `FID_NAT_OFF=rematmov` | a move between two vregs of one copy class not counted as a definition, so `val k = C` is rematerialized (MI8; off: every move counts) |
| `FID_NAT_OFF=uselive` | the allocator's block liveness from use lists (RA2, `ng_use_liveness`; off: the block fixed point, `mi_liveness`; `FID_VERIFY=1` runs both and compares) |
| `FID_NAT_OFF=holes` | live ranges as exact segment lists with holes (RA2, `ng_class_segs`; off: hulls throughout) |
| `FID_NAT_OFF=segscan` | the linear scan over segment lists (RA2, `ng_seg_scan`; off: the scan over hulls) |
| `FID_NAT_OFF=split` | live-range splitting (RA4, `ng_mir_alloc_split`: a spilled value kept in a register between its uses and stored and reloaded at the split places) |
| `FID_NAT_OFF=splitprune` | the second split without the values whose pieces all spilled (RA4) |
| `FID_NAT_OFF=splitfloat` | splitting of float values (RA4/MI14; off: only integer values are split) |
| `FID_NAT_OFF=arghint` | argument-register hints (RA7, `ng_arghint_on`: a value passed as an argument allocated in that argument register; on by default since Nov 17) |
| `FID_NAT_OFF=argfree` | RA3: argument registers (rdi, rsi, rdx, rcx on x86-64) for spilled ranges no call crosses, and the trade of callee-saved registers (`ng_arg_free`; docs/reference/register-allocation.md) |
| `FID_NAT_OFF=argtrade` | RA3: the trade only (callee-saved registers whose ranges all fit argument registers give them up) |
| `FID_NAT_OFF=fcallee` | RA18: floats across calls in callee-saved float registers (d8..d15 on AArch64, fs0..fs11 on RISC-V), saved by the function; off: they spill |
| `FID_NAT_OFF=fregs` | floats in float registers (MI25: xmm, v or f registers on every target, `--nat` Windows included; off: every float in a general register) |
| `FID_NAT_OFF=winfregs` | the float register class on `--nat` Windows only (MI14, `ng_fregs_on`; `FID_NAT_ON=fregs` asks for it whatever this says) |
| `FID_NAT_OFF=coldhint` | blocks that call an `@cold` function, `cold_path()`, panic or a function that never returns laid out after the hot code (OP15, `ng_cold_call_labels`) |
| `FID_NAT_OFF=weights` | loop-weighted spill choice (the range ending last is spilled) |
| `FID_NAT_OFF=vecinline` | `Vec_len`/`get`/`set`/`push` inlined (every one becomes a call) |
| `FID_NAT_OFF=unchecked` | overflow and bounds checks removed where `compiler/checks.fd` proves them (every check stays) |
| `FID_NAT_OFF=panicline` | " at line N" in division panics (only with `rtlines` off: the place comes from the line table) |
| `FID_NAT_OFF=rtlines` | CN73: line rows in every function and the image's line table, which a panic's place and trace read (off: rows only with -g; the trace names functions only) |
| `FID_NAT_OFF=pairs` | AArch64: callee-saved registers saved and restored two at a time with `stp`/`ldp` (RA13) |
| `FID_NAT_OFF=probe` | stack probing of frames larger than a page (MI29: one page at a time; off: one subtraction) |
| `FID_NAT_OFF=coldpanic` | panic checks branching to cold blocks per function (MI6; off: each check calls its stub inline) |
| `FID_NAT_OFF=xmmcache` | x86-64: remembering which register xmm0/xmm1 mirror |
| `FID_NAT_OFF=peep` | the peephole pass over recorded machine IR |
| `FID_NAT_OFF=mirfold` | constant compares and double extensions folded in the peephole (TG18) |
| `FID_NAT_OFF=brfuse` | compare + conditional branch fused into one MO_BRCC (MI23; off: SETCC + BNEZ) |
| `FID_NAT_OFF=brext` | RA19: an EXT in a fused branch's chain followed like a copy |
| `FID_NAT_OFF=addshl` | element addresses as one add-shifted / scaled lea (MI3/MI22; off: li + mul/shl + add) |
| `FID_NAT_OFF=relax` | branch relaxation: short branches where the target is in reach (TG6; off: every branch in its long form) |
| `FID_NAT_OFF=lea` | x86-64: three-operand adds as one LEA (TG7; off: MOV + ADD) |
| `FID_NAT_OFF=memop` | x86-64: an ALU operand read from its slot (TG7) |
| `FID_NAT_OFF=cmpslot` | x86-64: a compare with a spilled operand's slot (TG7) |
| `FID_NAT_OFF=rmwslot` | x86-64: a read-modify-write on a spilled slot (TG7) |
| `FID_NAT_OFF=blsmsk` | x86-64 under `--cpu x86-64-v3\|v4`: `x ^ (x - 1)` as one BLSMSK (TG7, `ng_fuse_bits`) |
| `FID_NAT_OFF=blsi` | x86-64 under `--cpu x86-64-v3\|v4`: `x & -x` as one BLSI (TG7, `ng_fuse_bits`) |
| `FID_NAT_OFF=wbidx` | AArch64: a pointer step next to its load or store in a loop as one pre/post-indexed `ldr`/`str` (TG8, `ng_wb_pair` / `ng_a64_wb_fuse`) |
| `FID_NAT_OFF=jtab` | MI27: no jump tables; every Switch becomes `ir_switch_plan`'s compare tree (docs/reference/machine-layer.md) |
| `FID_NAT_OFF=vzsimd` | K10: in a `@simd` function, checked `+`/`-` on i64 vectorized after a run-time pre-scan (off: such loops stay scalar, as outside `@simd`; docs/reference/language-extras.md) |
| `FID_NAT_OFF=vzunroll` | K10: a `@simd` function's vector loops unrolled twice (off: once) |
| `FID_NAT_OFF=vzspill` | TG11: vector spill slots for a vectorized loop with more vector values than the vector registers hold (`ng_vz_pins` / `ng_vz_vslot`; off: such a loop stays scalar) |
| `FID_NAT_OFF=ldfwd` | a spilled value read right after its store is a register move, not a slot load (TG17) |
| `FID_NAT_OFF=ldfwdmov` | the same past register moves that leave the stored register alone (TG17) |
| `FID_NAT_OFF=asm` | `asm!` templates run in a process, each in a thunk of its own (LG13, pe_ir's rule: privileged or unknown instructions give 0; off: every `asm!` gives 0, as before) |
| `FID_NAT_OFF=leaf` | frameless leaf functions: no call, no panic, nothing on the stack (WP8; off: every function has a frame record) |
| `FID_NAT_OFF=tailcall` | sibling calls in tail position as a jump after the epilogue (OP13; off: call, then return) |
| `FID_NAT_OFF=tailframe` | MI28: tail jumps in a function that takes its frame's address when no such address reaches the call (`ng_tail_fn_ok` / `ng_tail_taint`; off: no tail jumps in such a function, the rule before Nov 17) |
| `FID_NAT_OFF=retregs` | one- and two-word struct results (Option, Result of a word) in two registers for functions only called directly (ME27/LF24; off: through the hidden result pointer) |
| `FID_NAT_OFF=cbadapt` | the C-convention entry adapters for program functions an `extern "C"` call may invoke (BG166, `ng_cbx_label`; off: the function's own address, as before) |
| `FID_NAT_OFF=wipe` | the frame of a function holding a `@secret`/`@sensitive`/`@zeroize` value zeroed at every return (LF20; off: left as it is) |
| `FID_NAT_OFF=ctir` | the IR-level `@constant_time` check in the native backend (J7, `peir_ct_check`; off: only the machine-level check) |
| `FID_NAT_OFF=debug` | line tables and debug sections in the image |
| `FID_NAT_OFF=rules` | the rewrite rules of `rules.fd` (`fid test-rules` checks each on values) |
| `FID_NAT_OFF=purecse` | equal calls of pure functions merged (`rules.fd`) |
| `FID_NAT_OFF=readcse` | read-only calls merged (WP10, compiler/rules.fd; on by default since Nov 17, OP25; FID_IROPT_OFF=readcse too) |
| `FID_NAT_OFF=pgolayout` | with `--profile-use`, blocks a profiled run never or rarely entered laid out with the panic paths (OP15/OP30, ng_pgo_cold_labels) |
| `FID_NAT_OFF=pgoweights` | with `--profile-use`, uses and definitions in blocks a profiled run never or rarely entered weigh 1 in the spill choice whatever their loop depth (OP30, ng_spill_weights) |
| `FID_NAT_OFF=egraph` | equality saturation over pure integer values (`egraph.fd`) |
| `FID_NAT_OFF=egplace` | placement of the e-graph's values (`egraph.fd` `eg_place`, ME8: Click's global code motion, hoisted out of loops and sunk toward their uses); on by default since Nov 17; `egplace` in FID_IROPT_OFF (read by `eg_place_on` through `iro_named_off`, not `iro_pass_on`) or `--no-pass egplace` turns it off too |
| `FID_NAT_OFF=forward` | store-to-load forwarding for locals (`egraph.fd`) |
| `FID_NAT_OFF=isel` | the instruction-selection table (`ng_isel_on`, rows by target and operation in cost order); off: the hand-written selection |
| `FID_NAT_OFF=deadmir` | machine operations whose value nothing reads removed before branch fusion (RA19, `ng_dead_mir`) |
| `FID_NAT_OFF=brgap` | a compare fused with a branch up to `NG_BRFUSE_GAP` instructions after it (RA19); off: adjacent only |
| `FID_NAT_OFF=brnot` | `!` of a compared value followed in branch fusion (the branch tests the other way, RA19) |
| `FID_NAT_OFF=brandor` | `&&` / `\|\|` of two compares as two compare-and-branches (RA19, `ng_fuse_andor`) |
| `FID_NAT_OFF=brxblock` | a compare in another block whose value only a branch reads made at the branch (RA19, `ng_fuse_xblock`) |
| `FID_NAT_OFF=extstate` | extensions of a value already extended removed across blocks (`ng_fold_ext_state`) |
| `FID_NAT_OFF=addi` | ADD / SUB of a register and a constant that fits as one ADDI (RA6, `ng_fuse_addi`) |
| `FID_NAT_OFF=shi` | shifts by a constant as one shift-immediate (TG1, `ng_fuse_addi`) |
| `FID_NAT_OFF=madd` | AArch64: a MUL and the ADD / SUB that uses it as one MADD / MSUB (MI3/TG8) |
| `FID_NAT_OFF=andn` | x86-64 BMI1 ANDN of `a & !b` (TG7, `ng_fuse_bits`, `--cpu x86-64-v3\|v4`) |
| `FID_NAT_OFF=blsr` | x86-64 BMI1 BLSR of `a & (a - 1)` (TG7, `ng_fuse_bits`; `blsmsk` and `blsi` are the other two forms) |
| `FID_NAT_OFF=csel` | small if/else of values as conditional selects (`ng_fuse_select`; not in a function with a jump table) |
| `FID_NAT_OFF=tbz` | a branch on one bit as one test-bit branch (TG8/TG7, `ng_fuse_tbz`) |
| `FID_NAT_OFF=opw` | RISC-V: a wrapping i32 add / sub / mul and its sign extension as one ADDW / SUBW / MULW (TG9, `ng_fuse_opw`) |
| `FID_NAT_OFF=ldx` | address arithmetic folded into the access: index * scale and constant offsets as the displacement (`ng_fuse_addr`) |
| `FID_NAT_OFF=ldext` | a load followed by a narrower extension as one narrow load with that extension (`ng_fuse_ldext`) |
| `FID_NAT_OFF=ldop` | x86-64 memory operands: a load whose only reader is an ALU operation folded into it (OP18, `ng_fuse_ldop`) |
| `FID_NAT_OFF=rmw` | x86-64 read-modify-write: `p.f = p.f op x` as one `op [base + disp], x` (`ng_fuse_rmw`) |
| `FID_NAT_OFF=memcmp` | x86-64: a load compared with a register or constant as a compare with memory (`ng_fuse_memcmp`) |
| `FID_NAT_OFF=livecoal` | the allocator's second coalescing round over exact liveness (RA6) |
| `FID_NAT_OFF=frameslots` | spill slots only for spilled vregs (MI8); off: every IR value has its own frame slot, as before |
| `FID_NAT_OFF=deadalloca` | frame bytes for an `Alloca` nothing addresses after promotion (MI8, `ng_gen_function`; off: every `Alloca` keeps its bytes) |
| `FID_NAT_OFF=retfwd` | the result slots of calls returning in two registers kept in vregs (OP12 / LF24, `ng_rf_promote`) |
| `FID_NAT_OFF=secretregs` | secret values given the highest spill weight, so they stay out of memory (LF20, `ng_secret_weights`) |
| `FID_NAT_OFF=wiperegs` | with `wipe`: clearing the registers a function holding secrets used (LF20, `ng_wipe_setup`) |
| `FID_NAT_OFF=shrinkwrap` | callee-saved registers saved where first needed instead of in the prologue (`ng_shrinkwrap`; not with a jump table) |
| `FID_NAT_OFF=swrestore` | with shrinkwrap: restores before the exits of a part a save dominates (`ng_sw_rest`); off: not tried |
| `FID_NAT_OFF=swcfi` | the CFI rows of shrink-wrapped saves and early restores (DB6, `ng_dbg_sw_to`); off: only the prologue's |
| `FID_NAT_OFF=zerowords` | `p_zero_words(p, n)` with a small constant n as n stores of zero (SP16); off: the call |
| `FID_NAT_OFF=divmagic` | a division or remainder by a constant (not 0, -1 or i64's MIN) as a multiply-high and shifts, every integer width (FC130, `ng_gen_divmod_const`; magic numbers from checks.fd `ck_div_magic` / `ck_udiv_magic`); off: the divide |
| `FID_NAT_OFF=simd` | vector code for core's block copies and the vectorizable builtins (`ng_vblk_call`; not with `--size`) |
| `FID_NAT_OFF=vectorize` | loop vectorization (OP22, `g_vz_on`) |
| `FID_NAT_OFF=dbgvars` | the source variables in the debug info (DB2/DB4) |
| `FID_NAT_OFF=dbgscopes` | lexical scopes in the debug info for a name bound more than once (DB4) |
| `FID_NAT_OFF=dbgbraces` | a scope runs to its block's `}` (DB4); off: only the lines that define or read it |
| `FID_NAT_OFF=dbgranges` | the code ranges where each variable is live (CT6); off: the whole function |
| `FID_NAT_OFF=dbghold` | a value held in a register stays in the location lists past its last use, until the register is written (BG245); off: where it is live only |
| `FID_NAT_OFF=dbginl` | a debug build's inlined calls on the machine layer (BG243): the line rows of an inlined body and its DW_TAG_inlined_subroutine entries, as `FID_PE_OFF=dbginl` on pe_ir; off: none |
| `FID_NAT_OFF=unwind` | `--nat` Windows: .pdata / .xdata, the exception directory debuggers, profilers and the dispatcher walk (DB6) |
| `FID_NAT_OFF=wxsplit` | Linux: the data on pages of its own (read/execute .text, read/write .data) instead of one RWX segment |
| `FID_NAT_OFF=aslr` | FC95 (Dec 4, written, not yet run): `--nat` Windows images with a base relocation table (a DIR64 entry per NATFIX_ABS64 word, at the end of .data, directory 5), DYNAMIC_BASE and HIGH_ENTROPY_VA, RELOCS_STRIPPED dropped (nat_obj.fd `nat_pe_aslr`); off: the fixed base 0x400000, as before. Checked by `tests/nattools/fc95_aslr_check.sh` |
| `FID_NAT_OFF=ldyn` | C functions imported through the dynamic linker (TG15: ELF dynamic section, dyld GOT slots, `--nat` Windows IAT) |
| `FID_NAT_OFF=pie` | a position-independent Linux executable (TG14); wins over `--pie` and `FID_NAT_ON=pie` |
| `FID_NAT_OFF=rvc` | RISC-V 2-byte instructions (TG9/TG19; on by default with every `--cpu` but `rv64g`) |
| `FID_NAT_OFF=relink` | the function cache (SP7): functions put back in the kept layout; off: the layout is not kept. Since Nov 27 relinking is asked for (`fid serve --relink` or `FID_NAT_ON=relink`): a kept layout is not the image a one-shot build makes (SP8) |
| `FID_NAT_OFF=fnalign` | the function cache (SP6): a function with a padded loop head starts on the loop alignment, so its bytes do not depend on where it lands (compiler/nat_ir.fd `ng_fn_start_align`); off: every function on the function alignment, and the cache gives up a hit placed at another phase (`nc_pos16`) |
| `FID_NAT_OFF=ncnarrow` | the function cache (SP6): a hit that no longer fits is given up alone, its callers checked against it in the next attempt (up to 8, each replaying what the earlier ones compiled); off: it and every entry that recorded anything of it are given up, transitively, in at most two attempts |

Note `forward` is two passes: egraph.fd's (`FID_NAT_OFF=forward`) and
iropt_me.fd's LF6 (`FID_IROPT_OFF=forward`); both are on by default.

## pe_ir passes: `FID_PE_OFF`

The pe_ir backend (default `fid emit` on Windows) reads `FID_PE_OFF`
(a comma-separated list, `peir_on` in `compiler/pe_ir_stubs.fd`; part of
its per-function cache key):

| Variable | What it turns off |
|----------|-------------------|
| `FID_PE_OFF=ra` | pe_ir's own register allocator (RA1: `peir_pick_reg_vars`, `peir_global_ra`, coalescing, volatile ranges); every value in its frame slot, as a bare build and an `asm!` function do. Checked by `tests/nattools/ra1_pe_ra_off_check.sh` |
| `FID_PE_OFF=panicsite` | CN73: each function's line rows after its code and the checks' cold blocks per line (off: a check jumps to the shared stub; the trace names functions only) |
| `FID_PE_OFF=r89` | r8 and r9 as value registers (D4) |
| `FID_PE_OFF=cprop` | leaving out repeated register moves (D13) |
| `FID_PE_OFF=cswap` | a constant left operand moved right (`5 < x` as `x > 5`, D13) |
| `FID_PE_OFF=asm` | `asm!` templates run in a process (LG13; off: every `asm!` gives 0) |
| `FID_PE_OFF=wipe` | clearing the frame and scratch registers of a function holding secrets (LF20) |
| `FID_PE_NX=0` | FC95 (Dec 4): pe_ir's PE header without NX_COMPAT and TERMINAL_SERVER_AWARE (0x8100, as nat_ir's `--nat` PE); DYNAMIC_BASE and HIGH_ENTROPY_VA follow `FID_PE_OFF=aslr` |
| `FID_PE_OFF=aslr` | FC95 (Dec 4, written, not yet run): a base relocation table at the end of .rdata (directory 5; a DIR64 entry for each str-literal global slot and each nat_fn_names / nat_fn_table word), DYNAMIC_BASE and HIGH_ENTROPY_VA (0x8160), so the image loads at a random base; off: no table, the fixed base 0x140000000, as before. `FID_PE_ASLR_STATS=1` prints the count. Checked by `tests/nattools/fc95_aslr_check.sh` |
| `FID_PE_OFF=relax` | FC100 (Dec 4, written, not yet run): branch relaxation, `jmp`/`jcc` rel8 (EB/7x d8) where a function's jump reaches its target inside the function, to a fixed point (`PeirEnc_relax`, `PeirGen_relax_fn`; not in bare images, `-g` functions or functions with `asm!`); off: every label jump rel32, as before. `FID_PE_RELAX_STATS=1`: a line per function. Checked by `tests/nattools/fc100_relax_check.sh` |
| `FID_PE_OFF=tail` | sibling tail calls (OP13) |
| `FID_PE_OFF=layout` | block layout with cold blocks last (OP15) |
| `FID_PE_OFF=dbgvars` | variables, types and frames in the debug information (N9; line tables and functions stay) |
| `FID_PE_OFF=dbginl` | a debug build's inlined calls (BG243): the nops that keep line rows for an inlined body folded away, and the DW_TAG_inlined_subroutine entries |
| `FID_PE_OFF=sqrt` | CN23: the C library's `sqrt` of an f64 (math_sqrt) as the `sqrtsd` instruction (`peir_is_c_sqrt`); off: the call through the msvcrt thunk. Test: test_cn23_sqrt_inline.fd |
| `FID_PE_OFF=deadalloca` | CN22: an `Alloca` no instruction reads (its loads and stores promoted) gets no address in its slot; off: `lea` + store as before |
| `FID_PE_OFF=blklabels` | FC101: block labels in a per-function vector indexed by block id; off: the old module-wide map keyed "func:block" (same image, to compare time against) |
| `FID_PE_OFF=impprune` | FC107: only the kernel32/msvcrt names the code reads an IAT slot of are imported (`PeirRdata_used_slots`; one descriptor per run of used slots); off: all 141 names, one descriptor per DLL. Checked by `tests/nattools/fc107_pe_imports_check.py` |
| `FID_PE_OFF=slotdirect` | a value in the frame read and written with its own width at `[rbp-n]`; off: through its address in a register. Test: test_pe_slot_direct.fd |
| `FID_PE_OFF=vecindex` | a list element read and written at `[base+index*size]`; off: the address computed first. Test: test_pe_vec_index.fd |
| `FID_PE_OFF=xmmhigh` | xmm8 to xmm15 as value registers for floats, saved by the function that uses them; off: xmm6 and xmm7 only. Test: test_pe_xmm_high.fd |
| `FID_PE_OFF=vecxmm` | an f64 list element straight to or from its xmm register; off: through a general register. Test: test_pe_xmm_high.fd |
| `FID_PE_OFF=stosb` | a fill of 64 bytes or more as `rep stosb`; off: the byte loop. Test: test_vec_filled_bulk.fd |

## Opt-in parts of the backend

| Switch | What turns on |
|--------|---------------|
| `FID_NAT_ON=rvc` | RISC-V 2-byte instructions reported on stderr (they are on by default; `FID_NAT_OFF=rvc` wins) |
| `FID_NAT_ON=bparams` | MI1: each function's machine IR into block-parameter form and out again, checked under `FID_VERIFY=1` (`ng_bparams_round`) |
| `FID_NAT_ON=vzdump` | a `[vectorize]` line per counted loop on stderr, taken or why not (as `--stats`) |
| `FID_NAT_ON=pie` | a position-independent Linux executable (TG14; not yet run on the whole suite) |
| `FID_NAT_ON=splitall` | every integer value split and kept (RA4: a stress test of the split places and their parallel moves) |
| `FID_NAT_ON=fregs` | the float register class asked for, also on `--nat` Windows with `FID_NAT_OFF=winfregs` |
| `FID_NAT_ON=greedy` | RA9: the greedy allocator (`ng_greedy_assign`) in place of the linear scan (docs/reference/register-allocation.md) |
| `FID_NAT_ON=greedycmp` | RA9: with `--stats`, an `[ra9]` line per function comparing the scan's spills with the greedy assignment's |

Mutations the checkers must reject (`FID_NAT_MUTATE=<name>`; each check
script builds with one and expects `FID_VERIFY=1` to fail):
`FID_NAT_MUTATE=split` leaves out the stores at loop exits of a split
value (the split checker `ng_split_check` must reject it;
tests/nattools/machine_split_check.sh), `FID_NAT_MUTATE=arghint` makes
the allocator ignore implicit uses of argument registers (the
register-allocation checker must reject it; machine_ra7_check.sh),
`FID_NAT_MUTATE=iseldiv` makes the division rules take the other result
register or signedness (TG1; nat_isel_tg1b_check must reject it under
`FID_VERIFY=1`). nat_ir.fd's `ng_mutant` also reads addi, andn, argfree,
blsx, brandor, brgap, brnot, brxblock, cmpslot, fcallee, isel, iselcc,
iselimm, ldext, ldfwdmov, ldop, memcmp, memop, opw, par, rmw, rmwslot,
shi, tbz and wbidx; rules.fd reads `rule<N>` / `rulec<N>` (RL11) and
egraph.fd `egcomm`, `egflip`, `egfold`, `egident`, `egzero`, `egdouble`
and `egsame`.

`FID_NAT_ON=crashfree` is no longer read (Nov 21): no check is dropped on
the annotation's word; the checks of a `@crashfree` function left after
the MIR folds are verified (`ng_crashfree_check`), and an overflow check
left there rejects the build.

## Single rules: `FID_EGRAPH_OFF`, `FID_RULES_OFF`

`FID_NAT_OFF=rules` and `FID_NAT_OFF=egraph` turn a whole rule pass off.
These two turn off one part of it: the pass still runs and only the
equalities that part gives are missing, so the output must not change.
The pass matrix (`scripts/pass-matrix.sh`, RL3) turns each off in turn,
round 4 the e-graph's families and round 5 the rules of rules.fd, and
reads both lists from the source. Both variables are in nat_ir's cache key
(`nc_start`) and in the mid-end memo's key (CS1, compiler/ir_ser.fd
`mec_*`: `cfg_h` of `rules_run` and of `egraph_run`), so a build with one
never reuses code or rewrites made without it.
`tests/tooling/rl3-rules-off-check.sh` checks each switch on
`tests/bootstrap/test_verify_rl3_rule_identities.fd`, which uses every
rule.

`FID_EGRAPH_OFF=<family>,...` (compiler/egraph.fd `eg_rules_off_mask`;
`all`: every family):

| Switch | Rules of the family |
|--------|---------------------|
| `FID_EGRAPH_OFF=comm` | a + b = b + a for add, multiply, and, or, xor, `==`, `!=` |
| `FID_EGRAPH_OFF=flip` | a < b = b > a (and `<=`, `>=`) |
| `FID_EGRAPH_OFF=fold` | a binary operation of two constants |
| `FID_EGRAPH_OFF=ident` | x + 0, x - 0, x or 0, x xor 0, x << 0, x >> 0, x * 1, x / 1, x and -1 = x |
| `FID_EGRAPH_OFF=zero` | x * 0 = 0, x and 0 = 0 |
| `FID_EGRAPH_OFF=double` | x * 2 = x + x |
| `FID_EGRAPH_OFF=shift` | `@wrapping` x * 2^s = x << s |
| `FID_EGRAPH_OFF=reassoc` | `@wrapping` (x + c1) + c2 = x + (c1 + c2) |
| `FID_EGRAPH_OFF=same` | x - x, x xor x = 0; x and x, x or x = x; x == x ... |
| `FID_EGRAPH_OFF=unaryfold` | -c, ~c, !c of a constant |
| `FID_EGRAPH_OFF=invol` | !!b = b, ~~x = x, `@wrapping` -(-x) = x |
| `FID_EGRAPH_OFF=castfold` | a cast of a constant |
| `FID_EGRAPH_OFF=idcast` | a bit cast to its own type is its operand |
| `FID_EGRAPH_OFF=float` | the IEEE-exact float rules (`eg_float_rules`) |

`FID_RULES_OFF=<index>,...` (compiler/rules.fd `ru_rules_off`; `all`:
every rule) names rules by their index in `ru_rules`, from 0, in the order
`fid test-rules` and `FID_RULE_STATS=1` list them. A rule switched off
keeps its place (`FID_RULE_STATS=1` lists it with 0 hits) and never
matches; `fid test-rules`, `fid test-rules --smt` and `FID_NAT_MUTATE`
still see every rule. The indexes on Nov 18 (27 rules):

    0  x + 0 = x     7  0 * x = 0    14  0 | x = x    21  x == x
    1  0 + x = x     8  x / 1 = x    15  x | x = x    22  x != x
    2  x - 0 = x     9  x & 0 = 0    16  x ^ 0 = x    23  x < x
    3  x - x = 0    10  0 & x = 0    17  0 ^ x = x    24  x <= x
    4  x * 1 = x    11  x & -1 = x   18  x ^ x = 0    25  x > x
    5  1 * x = x    12  x & x = x    19  x << 0 = x   26  x >= x
    6  x * 0 = 0    13  x | 0 = x    20  x >> 0 = x

    FID_RULES_OFF=3,18 fid emit prog.fd --nat -o prog.exe   # x - x and x ^ x off

## Names read outside the pass lists

These names are read with `iro_named_off` or a list test of their own, not
through the readers `scripts/switch-check.sh` scans, so the script does
not check them (Nov 21):

| Variable | Name | What it turns off or on |
|----------|------|-------------------------|
| `FID_IROPT_OFF` | `rangejoin` | range facts met at joins (checks.fd; off also turns `rangeset` and `rangeloop` off) |
| `FID_IROPT_OFF` | `rangeset` | several range facts per block (LF8) |
| `FID_IROPT_OFF` | `rangedom` | facts of dominating blocks reaching loads (OP24) |
| `FID_IROPT_OFF` | `rangeloop` | facts over loops' back edges in the final scan (LF8) |
| `FID_IROPT_OFF` | `retrange` | a call's result narrowed to the range its callee returns (LF10) |
| `FID_IROPT_OFF` | `cfgcache` | the cached CFG, dominator and loop trees and use lists (OP3) |
| `FID_IROPT_OFF` | `readcse`, `egplace` | the same as in `FID_NAT_OFF` (rules.fd, egraph.fd) |
| `FID_IROPT_OFF` | `paramrange` | parameters start at the ranges every call gives them (LF10) |
| `FID_IROPT_OFF` | `prmfast` | FC120 (Dec 4): paramrange's shortcuts (checks.fd `peir_note_param_ranges`): round 2 replays round 1's result for a function whose range analysis cannot change, a caller whose calls reach only parameters already at [MIN, MAX] is not analysed, the range switches are read once per batch. Off: every caller analysed in both rounds, as before. The facts, and so the image, are the same either way (tests/tooling/fc120-paramrange-check.sh) |
| `FID_IROPT_OFF` | `rangerows` | FC120 (Dec 4): the range analysis makes its per-value id lists (`vzero_stores`, `vpushes`, `vbad`) on first use; off: nvals empty lists up front, as before. Same result |
| `FID_IROPT_OFF` | `vsafecall` | FC116 (Dec 4): a call to a function that writes only its own locals and calls only such functions or Vec-length-keeping builtins (checks.fd `peir_note_vec_safe`, computed at the end of iropt and by `fid explain`) does not end a counted loop's bounds proof (`peir_may_shorten`) |
| `FID_NAT_OFF` | `egskel` (`FID_NAT_OFF=egskel`) | the e-graph's side-effect skeleton (ME7, opt-in) |
| `FID_NAT_OFF` | `declline` | DB2: a function's declaration line is its `fn` line in the debug info (nat_enc.fd); off: the first row's line |
| `FID_NAT_OFF` | `ehframe` | DB6: `.eh_frame` and `.eh_frame_hdr` in Linux images (nat_enc.fd) |

`FID_RULES_ON` names no rule today: nothing calls `ru_opt_in` (readcse,
its last name, is on by default since Nov 17). nat_ir still keeps it in
its cache key.

Other run-time switches:

| Variable | What it does |
|----------|--------------|
| `FID_SWITCH=off` (or `0`) | no `Switch` instructions are formed from compare chains (compiler/ir.fd `ir_switch_on`) |
| `FID_AUTOGRAD=tape` | AI68: no `grad` block is rewritten at compile time (compiler/autograd.fd); each runs on the run-time tape, as before. `FID_AUTOGRAD_DUMP=1` (diagnostic, changes nothing) prints each block's fate and the reason a block kept the tape |
| `FID_WASM_SWITCH=1` | `fid wasm`: every function keeps the switch loop instead of structured control flow (TG16) |
| `FID_NAT_OFF=wpromote` | `fid wasm`: every Alloca stays in the frame (XT39 keeps an Alloca only loaded and stored, at one width, in a local; compiler/wasm.fd "Allocas in locals") |
| `FID_NAT_OFF=wnoop` | `fid wasm`: the runtime functions that do nothing under WASI (the profiler's start, the stack limit, the signal stack and handlers, a panic's frame values; wasm.fd `wg_wasi_noop`) are compiled as they are (XT39) |
| `FID_WASM_MEMSTAT=1` | scripts/wasm-run.mjs: the linear memory's size at exit on stderr (its peak; tests/wasm/memory-check.sh, XT31) |
| `FID_NAT_FAST=1` | the fast allocator of debug builds (RA14), as `--fast-alloc` |
| `FID_NAT_PAR=<n>` | SP5/FC8: nat_ir's MIR preparation/allocation on n threads (1..16), and emission too when the function cache is off; unset: 4, 0: serial, 1: worker code on the main thread. Cache hits replay serially (tests/nattools/fc8_par_alloc_check.sh) |
| `FID_PE_PAR=<n>` | pe_ir's functions generated on n threads (at most 16), the same bytes; 0: one thread. Unset: half the processors, at most 8, for a large module |
| `FID_MEM_EARLY=0` | `fid emit` keeps its syntax trees and the IR of functions already generated until it ends; the same bytes, more memory (tests/tooling/mem-early-check.sh) |
| `FID_MEMORY=low\|auto`, `FID_MAX_MEMORY=<size>` | as `--memory` and `--max-memory`: how much memory a build uses; the same bytes (tests/tooling/mem-modes-check.sh) |
| `FID_CACHE_SPILL=<bytes>` | how many bytes of new cache records a build keeps before it writes them out (4,000,000); for the tests |
| `FID_PE_FNCACHE_VERIFY=1` | pe_ir's function cache: every hit is generated again and compared (`[pe] fncache MISMATCH <function>`) |
| `FID_PE_CT_OFF=1` | pe_ir's machine-code `@constant_time` check off |
| `FID_C_CT_OFF=1` | the C path's `@constant_time` check off (LF18) |
| `FID_C_LT_OFF=1` | the C path writes no call-site rows (`P_L`, section `__p_lt`; CN73): a panic's trace shows each frame with its file only, the place keeps its line |
| `FID_C_GC=0` | OM52/OM53 (Dec 4): `ccompile` asks for no section garbage collection unless `--size` does, as before. By default ELF targets (linux, freebsd, openbsd, android) and Windows through zig cc or clang compile with `-ffunction-sections -fdata-sections` and link with `-Wl,--gc-sections` (clang with Microsoft's linker: `-Wl,/OPT:REF`); cl gets `/Gy /Gw` (OM54; with `-g` the link adds `/OPT:REF`, which `/DEBUG` turns off), macOS `-Wl,-dead_strip` (OM55) and WASI `-Wl,--gc-sections` (OM56); tcc and MinGW gcc (GNU ld for PE) get none. `-v` prints the decision (`section GC: ...`). Not `--lib` builds. tests/tooling/om52-section-gc-check.sh |
| `FID_C_PRUNE=0` | the C backend emits every lowered function, global, struct and extern again (OM31–OM40). `FID_C_REACH=0` and `FID_LOWER_ALL=1` select the same conservative fallback; `FID_C_PRUNE_DIAG=1` prints the live/total function count and (OM39, Dec 4) one `[c-prune] dropped: <name>` line per function left out |
| `FID_C_REGISTER_ALL=1` | OM31 (Dec 4): the forced dynamic-registration mode: the C path lowers every function and registers each by name (p_thread_register), for a program that builds function names at run time. The switch is part of the IR and artifact cache keys |
| `FID_C_INIT_ROOTS=all` | OM109 (Dec 4): every global initializer roots the functions it names, as before; by default only the initializers of globals that survive (kept as observable, or used by a live function) do |
| `FID_INIT_PRUNE=0` | OM108 (Dec 4, every backend): every global initializer runs at startup again. By default the lowering (lower.fd `lw_ginit_candidate`) does not run the initializer of a global nothing in the program names (reach.fd `reach_program_mentions`: identifiers, calls, strings, assignment targets, inline assembly words) when it is not `pub` or thread-local, its type is a word and the initializer only allocates and cannot panic (literals, names, struct/tuple/array/enum literals, `Vec::new()`, `HashMap::new()`, string concatenation); the global keeps its zero. `FID_LOWER_ALL=1` does the same as `=0`; both are in the IR cache key |
| `FID_C_PRUNE_DROP=<name>[,<name>]` | OM114 (Dec 4), a test hook: takes live functions out of the C live set, so the compiler's missing-callee check fires: "C pruning left out `f`, which `g` reaches by a call edge ... FID_C_PRUNE=0 ..." before any C compiler runs (edge kinds: call, fnref, string, dyn, runtime, callback, export) |
| `FID_RC_SLOTS_OFF=1` | lower.fd: copies into parameter slots stay counted (LF15, to compare) |
| `FID_MONO_SHARE_OFF=1` | generic instances keyed by their spelled types, not shared (mono.fd) |
| `FID_PE_PRUNE=0` | `emit` keeps every function before pe_ir or nat_ir (PE88) |
| `FID_C_IROPT=0` (or `ccompile --no-iropt`) | OM30/OM21: restore the old C pipeline without the Fides mid-end. The validated mid-end (`iropt_native`, with `FID_IROPT_OFF`/`ON`, `FID_IROPT_STATS` and an `iropt` row under `--time`) runs by default on `ccompile`/`dump-c`; explicit `--iropt` or `FID_C_IROPT=1` enables it, with `--no-iropt` highest precedence and explicit `--iropt` overriding the environment opt-out. The mode is part of the IR cache key and FC21 stamp |
| `FID_C_OFF=decls` | OM42 (Dec 4): the C declares every runtime function again. By default a one-line prototype of the "Runtime function declarations" section is left out when nothing else in the C names it (codegen_c.fd `cg_om42_prune_decls`; never under `-g` or `--inc`, nor for C over 64 MB). `FID_C_OFF` takes a comma list (`decls,boolcanon`; `all`: every one), is read once per process and is part of the build-cache key |
| `FID_C_OFF=profsampler` | OM78 (Dec 4): the `fid profile` sampler (the `#ifdef P_PROFILE` text) is written into every C again; by default only a `ccompile --profile` build has it (`cg_om78_sampler_on`). The `__p_prof_anchor` of `fid profile --pid` is not this switch's: it stays in every build but `--size` (OM48) |
| `FID_C_OFF=jumpthread` | OM65 (Dec 4): jumps and branches go to their written target again. By default a jump or branch to an empty block, or to one holding only a jump, goes straight to where that leads (codegen_c.fd `cg_thread_build`/`cg_thread`, at most 8 steps); the fix that a branch with both ways to one block jumps there is not under the switch |
| `FID_C_OFF=structured` | OM155 (Dec 26): simple two-return diamonds use labels and gotos again. By default, when the arms are the next two blocks, contain only constants and a return, and have no other incoming edge, C emits `if`/`else` (`cg_structured_return_blocks`). Debug, memory-line and coverage modes, constant-time functions and every other CFG retain goto emission |
| `FID_C_OFF=ptrsame` | OM63 (Dec 26): retain a pointer-to-pointer BitCast whose source and destination already have exactly the same C type. By default that cast is a plain assignment; pointer/integer, float, array, void and narrowing conversions are unchanged. `om63-66-68-c-check.py` checks both strict-aliasing modes |
| `FID_C_OFF=veclendir` | OM66 (Dec 26): retain the direct two-argument, i64-result `Vec_len` wrapper call. By default that call reads header word one directly; wrong arities and every other Vec operation retain their calls. The focused gate benchmarks O0 and O2 |
| `FID_C_OFF=internalconst` | OM68 (Dec 26): restore external linkage for `__p_fns` and `__p_fn_count`. Ordinary whole-program C defines both `static const`; incremental units and shared libraries always retain the external contract |
| `FID_C_ON=castsame` | OM64 (Dec 18, opt-in, not yet run on the suite): an IntExtend, IntTrunc or BitCast of an integer to the C type it already has is written as a plain assignment (codegen_c.fd `cg_cast_same`); floats, pointers and bools keep their conversions. `FID_C_ON` takes a comma list (`all`: every one), is read once per process and is part of the build-cache key |
| `FID_REACH_CORE=sharp` | OM13 (Dec 18, opt-in, not yet run on the suite): a core function is a reachability root only when a compiler module names it in a string literal (reach.fd `rc_core_named_text`, kept current by `scripts/reach-core-names.py --write`/`--check`) or its name is in a family the compiler builds by concatenation (`rc_core_family`); every other core function is kept when a kept body names it. Unset: every core function is a root, as before |
| `FID_IROPT_ON=cfgcanon` | OM146 (Dec 18, opt-in, not yet run on the suite): the CFG in one shape before the loop passes: `Branch(c, t, t)` is a jump, unreachable blocks go, a block entered only by its predecessor's jump joins it, predecessor lists are rebuilt (iropt_me.fd `ime_cfg_canon`) |
| `FID_IROPT_ON=jumpthread` | OM147 (Dec 18, opt-in, not yet run on the suite): a block that only jumps on is passed over, except preheaders, latches, loop exits and a jump whose source line would no longer be recorded (iropt_me.fd `ime_jump_thread`) |
| `FID_IROPT_ON=joinfwd` | OM136 (Dec 18, opt-in, not yet run on the suite): a load of a plain i64 local at a join reads the value every predecessor stored last, when that is one SSA value (iropt_me.fd `ime_join_forward`) |
| `FID_EXPLAIN_SLOTS=1` | OM133 (Dec 18): `fid explain --alloc` also lists each function's stack slots and, for one promotion cannot take, the first use that keeps it memory (checks.fd `explain_slots`). Changes no generated code |
| `FID_C_OFF=boolcanon` | OM171 (Dec 4): the bool-to-bool conversions are written again (`(bool)v` of a bool into a bool slot, of a bool function's result, a Bool-to-Bool BitCast, `(bool)(w != 0)`); the invariant they break nothing of is in codegen_c.fd "OM171: the bool invariant" |

| `FID_EGRAPH_MAX_NODES=<n>` | SP14 / proposal 0011: the ceiling of nodes a function's e-graph may make, over the `EG_MAX_NODES` constant (the default; an unset, unparsable or non-positive value keeps the constant, one above it keeps the constant). A run's ceiling, read once per run by `compiler/egraph.fd`, and mixed into the mid-end memo's key (CS1) because it changes what the e-graph rewrites |
| `FID_EGRAPH_MAX_WORK=<n>` | SP14 / proposal 0011: the ceiling of work units a function's e-graph may spend, over the `EG_MAX_WORK` constant (the default; same default rule). A round stops at the first of the ceilings, as at the round limit |
| `FID_EGRAPH_MAX_ROUNDS=<n>` | OM216: the ceiling of saturation rounds per function, over `EG_MAX_ROUNDS` (8). Zero skips saturation but still extracts the seeded graph; a negative value keeps the default and one above 8 is clamped. Read once per run and mixed into the mid-end memo key |

## Checks, not optimizations

| Variable | What it does |
|----------|--------------|
| `FID_VERIFY=1` | the IR verifier after each mid-end stage (`irverify.fd`), the MIR verifier and the register-allocation checker (`nat_ir.fd` `ng_mir_verify`, `ng_mir_check`), and the instruction-selection check (RL6: `nat_sel_check`, each integer MIR operation's selected code run on edge and random values by `nat_enc.fd`'s evaluator) |
| `FID_VERIFY=each` | everything `FID_VERIFY=1` does, and the IR verifier before the optimizer pipeline and after every iropt pass that ran (FC24/OM122, iropt.fd `iro_verify_each`): the first malformed boundary stops the build (exit 1), and the diagnostic names the pass and violated invariant (`values`, `cfg`, `terminators`, `memory-types`, or module-only `call-arity`). The stage also prints the required/preserved contract. `fid explain --pipeline` exposes the same contracts; tests/tooling/om122-contract-check.py checks all four backend descriptions and an injected `values` violation. `FID_VERIFY=1` (or `each`) also verifies the C path's module after lowering and, under `FID_C_IROPT=1`, after iropt (compiler.fd) |
| `FID_OWN_VERIFY=1` | the ownership-shape verifier (`irverify.fd` `own_verify`) after lowering, on the machine-layer and C paths: wrong drop arity, a literal/null owner dropped, an SSA owner used after its drop must have run, or one owner dropped twice on a path that runs both. `__own_drop_*` aggregate memory drops are arity-checked only; runtime implementation functions (`Vec_*`, `hm_*`, `str_*`, `pert_*`, ...) are trusted and skipped. Opt-in while the suite is measured against it |
| `FID_VERIFY_INJECT=<pass>` | FC24 test hook, read only under `FID_VERIFY=each` (iropt.fd `iro_inject_bad`): the first function the per-function pass `<pass>` leaves gets a bad rewrite, so the verifier must stop the build naming `<pass>` (tests/tooling/fc24-verify-inject-check.sh). Never set in a real build |
| `FID_IROPT_STATS=order` | OM121 (Dec 4): the iropt statistics list the passes in the order they first ran, with how many times each ran (iropt.fd `iro_stats_order`) |
| `FID_ITASK_QUIET=1` | FC74 (Dec 4): no note on stderr when the interpreter runs tasks eagerly (interp.fd `itask_eager_warn`) |
| `FID_LOCKCHECK=off` | FC48 (Dec 24): skip the typed-AST lock-order analysis. This is now the only active analysis; `full` no longer forces a second IR pass, and the compatibility `c_lockcheck_errors` entry point returns no duplicate diagnostics |
| `FID_C_DEF_DROP=<names>` | OM119 (Dec 4), a test hook: leaves those functions' definitions out of the C so the drift check (`cg_om119_check`) fires with `#error` |
| `--fid-opt off\|fast\|size\|aggressive` | OM82 (Dec 4): the Fides optimization level of `ccompile`/`dump-c`; `off` keeps every function in the C (as `FID_C_PRUNE=0`) |
| `FID_PE_RULES=1` | FC114 (Dec 4): the rewrite rules and the e-graph also run on the default Windows `emit` (pe_ir), after iropt. Off by default; part of the build key |
| `FID_C_RT_ROOTS=all` | OM15 (Dec 4): `HashMap_to_str`/`HashMap_new` are C roots in every program, not only one whose live graph touches a map |
| `FID_C_STR_ROOTS=all` | OM16 (Dec 4): every string constant in live code roots the function of the same name, as before; by default only a program that can look a function up by name (spawn/executor/dl/reflect builtins, `fides_call`, an indirect call) roots them |
| `FID_C_WO_GLOBALS=0` | OM106 (Dec 4): a scalar global live code only stores to stays in the C (by default it leaves it, its stores with it) |
| `FID_C_DYN_ALL=1` | OM17 (Dec 4): a dyn call `.m()` keeps every function whose name ends in `_m` live on the C path, as before; by default only `<T>_m` for the dyn types T (a trait impl's type or a MakeDyn's, `cg_collect_dyn_types`), the only names DynCall's dispatch compares a receiver with |
| `FID_IROCACHE_PRM=0` | FC113 (Dec 4): the IR optimizer's memo (CS6) is off whenever paramrange is on, as before; by default it runs with paramrange, its key holding each closure member's LF10 parameter and return ranges (checks.fd `peir_prm_facts`). Output unchanged either way; FID_IROCACHE_VERIFY=1 compares a hit with the passes' result |
| `FID_C_LINE_ALL=1` | OM72/OM73 (Dec 4): under -g the C stores the line at every source-line change and every function pushes its logical frame (no deferral, no frameless functions) |
| `--panic full\|compact\|minimal` | OM75 (Dec 4): how much a `ccompile` program's panic prints; compact drops call-site line rows, minimal drops the frames (P_PANIC_MINIMAL) |
| `FID_NAT_DUMP=<function>` | prints that function's machine IR after selection, after each MIR pass and after allocation (`*`: every function; `fid explain --stages` sets it too, DB7) |
| `FID_RULE_STATS=1` | how often each rule fired |
| `FID_VALIDATE=1` (or `--validate`) | translation validation (RL5/VF6, `compiler/tv.fd`): each iropt pass that changes a function, and the SSA round trip, is checked against the function before it; a rejected result is undone and reported on stderr (`tv: ...`) |

## Compile-time shortcuts (the output does not change)

| Variable | Turns off |
|----------|-----------|
| `FIDES_CHECK_CORE=1` | the checked-library stamp: core and the merged runtime are checked again |
| `FID_CT_FULL=1` | comptime substitution's skipping of functions it cannot change |
| `FID_CT_FALLBACK=1` | fatal comptime errors: a `comptime` that cannot be evaluated warns and runs when the program does, as before the hardening (reference.md §4.11, `s4_11_fallback_env_runs.fd`) |
| `FID_CT_FUEL=N` | the comptime fuel budget (100 million steps by default; `<1` means a billion): the total work one evaluation pass may do, so a runaway comptime is an error, never a hang |
| `FID_LOWER_ALL=1` | `emit` lowering only what `compiler/reach.fd` finds reachable |
| `FID_REACH_ANN_ALL=1` | FC15: reach roots only functions with an entry-like annotation (`rc_entry_annotations`); on: every annotated function is a root, as before Dec 4 |
| `FID_REACH_WHY=1` | (diagnostic, changes nothing) reach prints each non-core root and the name that keeps each other function |
| `FID_PE88_LIST=1` | (diagnostic, changes nothing) the pe88 prune prints each function it drops; `lower` declares every function, so this lists declarations as well as lowered bodies |
| `FID_LSP_CACHE=0` | FC132 (Dec 4): the language server's kept program per document (lsp.fd `lsp_program_entry`): with it, completion, hover, rename, signatureHelp, codeAction and the diagnostics reuse the last build while the document's text and the files that build loaded (time of last write and size) are unchanged, and the workspace's file texts and directory listings are kept by time of last write (`lsp_file_text`, `lsp_dir_list`); `0` or `off`: every request builds and reads again, as before. `$/fid/stats` answers the counts; scripts/tl/lsp_fc132_cache.py compares the two |
| `FID_PARSE_AHEAD=off` | with `FID_PAR=N`: the parse ahead of the import closure in N threads (SP9, compiler.fd pp_parse_ahead); the closure is still lexed ahead. `FID_PP_VERIFY=1` keeps the parse ahead but has the import loop parse every module itself too, keep its own parse and report each one it would have taken that differs (`[pp] verify:`; the `--time` row counts them) |

## Switches that need a rebuilt compiler

Some passes are turned off by a constant in the source, not at run time:
the `LOWER_*` constants of `compiler/lower.fd`, `IRO_TAILCALL`, `IRO_GVN`,
`IRO_LICM`, `IRO_IV` of `iropt.fd`, `PEIR_*` of `pe_ir.fd` and
`PEIR_RANGES` of `checks.fd`. `scripts/verify/variants.py toggle` builds a
compiler per constant (`scripts/verify/build-variant.sh`) and compares.
pe_ir's newer passes have run-time switches (`FID_PE_OFF`, above); its
older ones are these constants.

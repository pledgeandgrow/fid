# iropt.fd — IR mid-end for the native backends

> **New doc 2026-11-09.** Written from the file as it stood on Nov 9 (3,656 lines; another
> session was editing it during the read: deadf became opt-in, gconst got two phases, envtrim /
> ipcp / spec now skip functions named by a string constant). Line numbers are of that state.

> **Nov 21:** 11,145 lines. Fixed Nov 15: SCCP folds only when the result
> fits the operands' type, and leaves u64 above the i64 range and
> over-wide shifts alone (known-bugs 2g.11; the first two HIGH findings
> below); branchfacts settles a float comparison on its true edge only
> (2g.12, NaN; the third). The pass table below is of Nov 9; since then
> `envtrim`, `spec` and `deadf` are on by default (`iro_pass_on`), `ipcp`
> is still opt-in, the iropt_me passes in `IME_DEFAULT_ON` are on (see
> iropt_me.md), and new passes exist (hofspec, icf, devirt, closuredevirt,
> fielddevirt, dynspec, licm, licmcall, rotate, tailcall, dse, guardcall,
> quietcall, nowritecall, soleown, vecsroa, version, midreach, ...). The
> per-function passes are memoized (CS6, `FID_IROCACHE`, ir_ser.md) and
> checked by translation validation with `--validate` (tv.md). Callers:
> `build_executable` is gone (MI18); `fid opt`, `emit-ir --mid-end` and
> `:opt` in `fid repl` run `iropt_native` too. New open: `fid emit
> compiler/main.fd` panics with an overflow in `iro_sccp` (2g.89), the memo
> reports mismatches on most hits (2g.93), `FID_VERIFY=1` rejects two suite
> programs after iropt (2g.109).
>
> **Nov 21 (5fb5516) — 2g.89 and 2g.109 fixed.** `iro_sccp`'s BitNot
> fold was `0 - av - 1`, which overflows on `av = i64::MIN` (`~(1 << 63)`);
> it is `av ^ (0 - 1)` now (:4486-4489). The `fid emit compiler/main.fd`
> overflow is gone. 2g.109's two causes were fixed where they lived: the
> select-statement slots a dominated block found by name move to the entry
> block (lower.fd `Lowerer_txn_raw_slot`), and `ime_remap` covers
> `PersistLoad`/`PersistSave`/`Backward` with `ime_unrenamed_uses` keeping
> the values remap cannot rename (iropt_me.fd). 2g.93 fixed Nov 21
> (c082ee6): `imc_verify_post` (ir_ser.fd) hashes the post-pass bytes of a
> verified hit — comparing the recorded bytes-hash with `mec_fn_hash`
> reported every changed function as a mismatch. Line numbers below are from Nov 9.
>
> **Dec 4:** 12,088 lines. The pass table is regenerated from the code
> (below, "Passes and their defaults"). All five Nov 9 findings are fixed:
> SCCP (2g.11, and `iro_sccp_eval` bounds before it computes, so it cannot
> panic the compiler), branchfacts on floats (2g.12), gconst's `iv + 2`
> (FC112: a candidate flag and the value apart), and the facts file (it is
> read back by iropt.fd's own `iro_parse_effects_field`, which strips the
> `!`; rules.fd no longer reads it). Callers: see the table.

- **Path:** `compiler/iropt.fd`
- **LOC:** 12,070 (2026-12-04; 3,656 on Nov 9, 11,145 on Nov 21)
- **Role:** the IR optimizer that runs on `IrModule` before the own native backends (pe_ir and
  nat_ir). Pass manager `iropt_native` (:42), shared CFG facts (`IroCfg`, `iro_cfg` :985,
  `iro_dominates` :1105), use lists (`IroUses`, `iro_uses` :1580), per-function and whole-program
  passes, a library-facts writer. The restructuring passes live in `iropt_me.fd`.

## Where it is called

| Caller | Site | Mechanism |
|---|---|---|
Dec 4 (main.fd line numbers of that day):

| Caller | Site | Mechanism |
|---|---|---|
| `main.fd` `cmd_build` (`build`/`emit`, Windows default, pe_ir) | :9996, :10031 | `if do_opt { iropt_native }` — skipped by `--no-opt` and `--debug` (:10031: the retry after a pe88 pruning failure) |
| `main.fd` `cmd_build` (nat_ir: Linux targets, `--elf`, `--nat`, macOS) | :9683, :9771 | `if nat_mid { iropt_native; rules; e-graph }`, `nat_mid = !debug_mode && (!irfuzz \|\| --mid-end)` — **`--no-opt` does not turn it off**, only `--debug` |
| `main.fd` `cmd_wasm` | :5443 | always (XT38: so the wasm vectorizer sees Vec reads and writes as memory operations) |
| `main.fd` `fid opt` | :1548 | always |
| `main.fd` `emit-ir --mid-end` | :10981 | with the flag |
| `compiler.fd` `fid repl` `:opt` | :7516 | on request |
| `egraph.fd`, `rules.fd`, `irverify.fd` | — | CFG facts only (`iro_cfg` / `iro_dominates`, in checks.fd since Nov 15) |

`build_executable` (the old PIR route) is gone (MI18). Not reached from: the C path
(`ccompile`, `dump-c`: C generation runs no IR optimizer), `run` (interpreter).

## Passes and their defaults (regenerated Dec 4 from the code)

From `iropt_native` (iropt.fd:84-780) as of Dec 4. A pass gated by `iro_pass_on("x")` alone is
**on** (off with `FID_IROPT_OFF=x`); one also gated by `ime_on("x")` is on only if `x` is in
`IME_DEFAULT_ON` (iropt_me.fd:206), else **opt-in** (`FID_IROPT_ON=x` or `all`). Module passes
marked "main" run only when the module has `main`. Checked against the `FID_IROPT_STATS=1`
output of `fid emit` (build/r4/fid.exe, Dec 4): every pass name it printed is in this table.

| Order | Name (`FID_IROPT_OFF`/`_ON` name) | Function | Default | What it does |
|---|---|---|---|---|
| module | midreach | `iro_mid_reach` | on | the module passes work only on what main reaches (SP3) |
| module | closuredevirt (stats: cdevirt) | `iro_closure_devirt` | on | closure-env `CallPtr`s to direct calls, before inlining; again per function |
| module | hofspec | `iro_hof_specialize_in` | on | a higher-order function cloned per known closure (LG5) |
| module | dynspec | `iro_dyn_specialize` | on | a function cloned per concrete `dyn` argument type (OP14) |
| module | fielddevirt | `iro_field_devirt` | on | trait/closure calls on a field with one stored type become direct (OP14) |
| module | soleown, vecsroa | `iro_vec_locals` | opt-in | `vec_own` on an unshared Vec dropped (LF16); small local Vecs to stack slots (LF14) |
| module | inline | `iro_inline` | on | one-block callees of at most `IRO_INLINE_MAX` plain instructions |
| module | inline2 | `ime_inline` (iropt_me) | on (IME_DEFAULT_ON) | multi-block, bottom-up, cost model (ME20/21) |
| module | inlineclo | `ime_inline_closures` | on (IME_DEFAULT_ON; runs when inline2 is off) | closures inlined |
| module, main | envtrim | `iro_env_trim` | on (since Nov 17) | unused `__env` parameters and arguments dropped (WP7) |
| module, main | ipcp | `iro_ipcp` | opt-in | constant arguments into callees (WP13) |
| module, main | spec (specvec inside) | `iro_specialize` | on (since Nov 17) | clones for hot constant arguments (WP14) |
| module, main | gconst | `iro_const_globals_in` | on | never-written globals fold to their initializer (WP18) |
| module, main | paramrange (retrange inside) | `peir_note_param_ranges` (checks.fd) | on | parameter and return ranges for the range analysis (LF10) |
| module, main | licmcall | `iro_effect_masks_in` | on (with licm) | transitive effect masks, so licm may move a call that only computes (OP25) |
| module, main | quietcall | `iro_dead_calls` | on | calls of functions with no observable effect and an unused result removed; per function below |
| module, main | callfacts: guardcall, nowritecall | `ime_set_call_facts` | on (guardcall needs licmguard) | guard calls out of a loop's first block; no-write calls keep memory facts |
| module, main | lendref | — | on (IME_DEFAULT_ON) | reference parameters no callee keeps, for the alias query (LF2) |
| module | irocache | `iro_imc_*` | on for `emit -o` (CB3; off with stats, `--validate`, PGO, paramrange) | memo of the per-function passes (CS6, `FID_IROCACHE`) |
| function | midend: sra, switch, loops, ivsr, unroll, loadhoist, licmguard, forward, matchfacts, vecdata, ssa, ssaexit | `ime_function_passes` | on: sra, loops, unroll, loadhoist, licmguard, forward, matchfacts, vecdata, ssa, ssaexit; opt-in: switch, ivsr | see iropt_me.md |
| function | fold | `iro_fold` | on | i64 constant arithmetic without overflow, comparisons |
| function | simplify | `iro_simplify` | opt-in | identities, reassociation, `*2^k`, `/2^k`, `%2^k` |
| function | branchfold | `iro_branch_fold` | opt-in | constant / same-target branch to jump (ME12) |
| function | branchfacts | `iro_branch_facts` | on | condition known on single-entry edges (floats: true edge only, 2g.12) |
| function | sccp | `iro_sccp` | on | sparse conditional constant propagation (fits-the-type folds only, 2g.11) |
| function | promote | `iro_promote` | on where `ssa` does not run (`iro_promote_here`); FID_IROPT_ON=promote names it on anyway | load with one reaching store becomes that value |
| function | devirt | `iro_devirt` | on | `DynCall` on a `MakeDyn` becomes a direct call (WP16) |
| function | dse | `iro_dse` | on (since Nov 15) | dead stores to plain locals |
| function | dce | `iro_dce` | on | unused pure values |
| function | tailcall (tailacc inside) | `iro_tailcalls` | on (`IRO_TAILCALL`, `IRO_TAILACC`) | self tail call into a jump; an accumulator for `return f(..) + x` |
| function | gvn | `iro_gvn` | on (`IRO_GVN`) | dominating equal pure value reused |
| function | licm | `iro_licm` | on (`IRO_LICM`) | loop-invariant loads, `Vec_len`, pure operations and calls to the preheader |
| function | iv | (iropt.fd "Induction-variable strength reduction") | on (`IRO_IV`) | induction-variable strength reduction (OP10) |
| function | version | `iro_version` | on (IME_DEFAULT_ON) | loop versioning (ME25) |
| function | rotate | `ime_rotate` | opt-in | loop rotation, last on each function (ME23) |
| module, main | icf | `iro_fold_identical` | on | identical functions folded |
| module, main | deadf | `IrModule_dead_function_elimination` | on | dead functions and globals after optimization |
| — | libfacts | `iro_libfacts` | when `FID_LIBFACTS=<path>` | writes the facts file (WP20) |

The iropt_me passes `linear`, `vecalias` and `placefwd` (IME_DEFAULT_ON) run inside the passes
above (iropt_me.fd). After iropt, the machine layer also runs rules.fd (`rules`, `purecse`,
`readcse`) and egraph.fd (`forward`, `egraph`, `egplace`, `egskel`), switched by `FID_NAT_OFF`.

### The Nov 9 table (historical)

The pass list of Nov 9, with the defaults of that day ("opt-in" then meant `ime_on`,
iropt_me.fd:51 at that time). Superseded by the table above.

| # | Name | Function | Default | What it does |
|---|---|---|---|---|
| 1 | inline | `iro_inline` :375 | on | one-block callee, <= `IRO_INLINE_MAX` = 16 plain insts, scalar result, same `@wrapping`, no drops/zeroize/persist |
| 2 | inline2 | `ime_inline` (iropt_me) | opt-in | multi-block, bottom-up, cost model |
| 3 | envtrim | `iro_env_trim` :3310 | opt-in (since Nov 9 evening: a caller still passes the trimmed slot, test_brotli) | drops unused `__env` param and call args (WP7) |
| 4 | ipcp | `iro_ipcp` :2894 | opt-in | constant arguments into callees (WP13) |
| 5 | spec | `iro_specialize` :3422 | opt-in | clones for constant arguments some sites pass (WP14) |
| 6 | gconst | `iro_const_globals` :3134 | on | loads of never-written `IntLit` globals become constants (WP18), two phases |
| 7 | (ime) sra, switch, loops, ivsr, unroll, loadhoist, forward, matchfacts | `ime_function_passes` | opt-in | see iropt_me.md |
| 8 | fold | `iro_fold` :489 | on | i64 constant arithmetic without overflow, comparisons |
| 9 | simplify | `iro_simplify` (+ `iro_identities` :2467) | opt-in | identities, reassociation, `*2^k`, `/2^k`, `%2^k` |
| 10 | branchfold | `iro_branch_fold` :1664 | opt-in | constant / same-target branch to jump (made 10 suite programs wrong, roadmap ME12) |
| 11 | branchfacts | `iro_branch_facts` :1803 | on | condition known on single-entry edges; same-operand comparisons settled |
| 12 | sccp | `iro_sccp` :1997 | on | sparse conditional constant propagation, dead edges dropped |
| 13 | promote | `iro_promote` :2728 | on | load with one reaching store becomes that value (ME3 partial) |
| 14 | devirt | `iro_devirt` :3078 | on | `DynCall` on a `MakeDyn` becomes a direct call (WP16) |
| 15 | dse | `iro_dse` :2199 | opt-in | dead stores to plain locals |
| 16 | dce | `iro_dce` :578 | on | unused pure values (3 rounds) |
| 17 | tailcall | `iro_tailcalls` :1382 | on (`IRO_TAILCALL`) | self tail call into a jump |
| 18 | gvn | `iro_gvn` :1276 | on (`IRO_GVN`) | dominating equal pure value reused; repeated local loads in a block |
| 19 | licm | `iro_licm` :687 | on (`IRO_LICM`) | loads of locals the loop never stores, `Vec_len`, comparisons/bit ops, moved to the preheader |
| 20 | deadf | `IrModule_dead_function_elimination` | opt-in (since Nov 9) | dead functions after optimization (dropped runtime entry points and task bodies when on) |
| 21 | — | `iro_libfacts` :3637 | when `FID_LIBFACTS=<path>` | writes `fn <name> params=N effects=<..> @flags` lines (WP20) |

One sequence per function, no fixpoint. Passes 1-6 and 20 need `main` in the module.

## Switches

- `FID_IROPT_OFF=a,b` (or `--no-pass`) — turns any pass of the Dec 4 table off.
- `FID_IROPT_ON=a,b|all` — turns the opt-in ones on.
- `FID_IROPT_STATS=1` — counts per pass, instruction count before/after, and per-pass ms for
  every pass, module passes included (`iro_time_note`, ME5); it turns the memo off.
- `FID_LIBFACTS=<path>` writes the facts file; `FID_LIBFACTS_IN=<path>` reads one
  (`iro_parse_effects_field`).
- Consts (Dec 4): `IRO_LICM`, `IRO_GVN`, `IRO_TAILCALL`, `IRO_TAILACC`, `IRO_IV` = true.
- inc.fd (Dec 4 :536-537) puts `FID_IROPT_OFF`/`FID_IROPT_ON` in the build key, with
  `FID_NAT_OFF` and the other switches.

## Findings

### Code inspection

All five findings of Nov 9 below are fixed (status lines added Dec 4).

#### FIXED (2g.11, Nov 15) — SCCP folds narrow and unsigned types with i64 arithmetic

`iro_sccp` (:2031-2036) evaluates every integer BinOp whose result type passes `iro_int_ty`
(:2427: i8..u64 and bool) with `iro_sccp_eval` (:1944), which computes in signed i64 and checks
overflow only at 64 bits. For `i32` `2147483647 + 1` it gives the constant 2147483648 with type
i32: the overflow panic is lost and the value does not fit the type. Unsigned u64 values at or
above 2^63 compare and divide as negative numbers; `>>` is arithmetic for unsigned types.
Reachable after inlining: literal arguments are `ConstInt(_, i64)` (seen in `fid ir`), so
`add32(2147483647, 1)` inlined gives exactly this BinOp. On by default on pe_ir and nat_ir.
Not shown live: the probe binary (s18) predates sccp (its `FID_IROPT_STATS` lists only
fold/dce/tailcall/gvn/licm). Roadmap ME14 says "a fold that would panic stays varying": true at
64 bits only. Fix: fold only I64 (as `iro_fold` and `iro_step` do), or narrow and range-check.

#### FIXED (2g.89, Nov 21; Dec 4 iropt.fd:4734) — SCCP evaluation can panic the compiler

Dec 4: `iro_sccp_eval` bounds the operands first and computes only a result provably in range;
BitNot is `av ^ (0 - 1)`. Nov 9 text: `iro_sccp_eval` computes `r = a + b`, `a - b`, `a * b` before testing for overflow, and the
UnaryOp arm computes `0 - av - 1` for BitNot (:2044). The function is not `@wrapping` (only
egraph's `eg_fold` is), and the compiler runs with checked arithmetic (s18 panicked "Integer
overflow on multiplication" in nat_ir's `ng_mir_key` in another probe). A program with
`9223372036854775807 + 1` on constants, or `~(-9223372036854775808)`, should panic at run time;
instead `fid build` itself panics. Fix: mark `iro_sccp_eval` `@wrapping` (the checks after the
operation are already written for wrapped results), same for the BitNot arm.

#### FIXED (2g.12, Nov 15: floats on the true edge only) — branchfacts settles float comparisons as if they were total

`iro_branch_facts` (:1803) takes the mask of any comparison (`iro_cmp_mask` :1744) without
looking at the operand type. On the false edge of `a < b` it treats `a >= b` as true (and
`a <= b` false → `a > b` true, etc.). With a NaN operand both are false. `fn f(a: f64, b: f64)
{ if a < b { return 1; } if a >= b { return 2; } return 3; }` returns 2 for NaN instead of 3
(parameters are used as values directly, so both comparisons share operands). On by default.
Fix: skip when the comparison's operands are floats (or only use the true edge for floats).

#### FIXED (FC112; Dec 4 iropt.fd:8404-8410: a candidate flag `cfold` and the value `cval`) — gconst encodes the initializer as `iv + 2`

`iro_const_globals` (:3144) stores `v = iv + 2` (0 / -1 mean "not a constant" / "excluded"):
an `IntLit` initializer of `i64::MAX - 1` or `MAX` overflows in the compiler (panic), and a
global initialized to -2 is never folded. Folded loads take the load's type even for bool or
narrow loads. Use a separate flag vector.

#### FIXED — `FID_LIBFACTS` output does not match its reader

Dec 4: the reader is iropt.fd's `iro_parse_effects_field` (:10237), which strips the leading
`!`; rules.fd no longer reads the file (rules.fd:1158). Whether `f.effects` still counts local
stores was not re-checked. Nov 9 text:

`iro_libfacts` writes `effects=` with `EffectSet_to_str` (ir.fd:889): `pure` or `!read,diverge`.
The reader in rules.fd (`ru_lib_load`) accepts `read`/`diverge` pieces without the `!`, so the
first piece `!read` never matches: read-only facts are never loaded (pure ones are). It also
writes `f.effects`, which counts local stores, so few functions come out `pure`. Missed
optimization only. The file is built with `out = out + line` per function (quadratic).

#### LOW — the pass sequence runs once

No fixpoint: what promote exposes (constants) is not seen by fold/sccp of the same function, and
dce runs before gvn/licm leave values dead. Intended for compile time; noted for ME work.

#### INFO — checked, no defect found

- inline: callee copy renames through a map, keeps source lines, refuses drops, zeroize, persist,
  interrupt and `@wrapping` mismatch; `Alloca`s land in the caller's block, not its entry.
- fold: I64 only for arithmetic; Mul folded only within sqrt(MAX); Div/Mod never.
- licm: single preheader ending in a Jump required; Vec_len hoisted only if the loop calls nothing
  but Vec_get/set/len; loads only of plain locals the loop does not store.
- gvn: dominance-based reuse; repeated loads only of plain locals with no store between.
- simplify (opt-in): reassociation and strength reduction limited to I64/unsigned with fit checks.
- promote: reaching-store dataflow, loads read by TryUnwrap/Asm kept (fix of Nov 9, log M8).
- not re-checked in depth: tailcalls, ipcp, specialize, env_trim, devirt, dse.

## Fix order

Nothing open from the Nov 9 findings. Opt-in passes still waiting for a default: ipcp, simplify,
branchfold, rotate, soleown, vecsroa (and switch, ivsr in iropt_me).

## Verification state

- Dec 4: the gates of every pass in `iropt_native` read and tabulated; `FID_IROPT_STATS=1 fid
  emit` run on a two-function program with build/r4/fid.exe; the five findings' code re-read.

- Read: header, pass manager, inline, fold, dce, licm, gvn, sccp eval and lattice step, branch
  facts, simplify, promote start, gconst, libfacts. Not read in depth: the rest.
- Live: s18 (latest binary given) is older than this file (no sccp/branchfacts/promote), so the
  three HIGH findings are code inspection only. Probes ov32/ov64/shr8 gave correct results on s18.

## Nov 21 evening (optimizer batch, 5bb97b3)

- icf (`iro_fold_identical`) is on by default now: gated on
  `iro_pass_on("icf")` alone (FID_IROPT_OFF=icf off). Its test's bodies
  were rebuilt over inline2's callee budget so the fold survives the
  default inliner (test_midend_icf: 1 folded, interp == folded native).
- Added `FID_VERSION_WHY[=<substr>]`: prints why `iro_version_one` refused
  a loop (named per function), a diagnostic of ME25.
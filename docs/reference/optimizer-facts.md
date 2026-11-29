# Language facts the optimizer uses

Fides promises things about programs that C does not: a reference cannot
escape, a value has one owner, a counted loop's index is in bounds. The
compiler turns some of these promises into facts it optimizes with. Each
fact below says what the optimizer assumes, which rule of the language or
the compiler makes it true, where the code is, and the test that fails if
the rule stops holding. A fact without a rule that enforces it is a
miscompilation waiting to happen, so a fact is listed here only once its
rule exists. (docs/roadmap/llvm-roadmap.md, Track LF, LF25.) The governing
invariant — a check disappears only through a proved fact, never by erasing
it — is [safe-fast-contract.md](safe-fast-contract.md).

| Fact | Guaranteed by | Used in | Breaks |
|------|---------------|---------|--------|
| A reference never outlives its target and is never stored, returned from a local or sent to a task (LF2) | the escape check, `compiler/escape.fd` (session 29) | reasoning about loads through references | `test_escape_*_fail.fd` (rejected), `test_free_escape.fd` |
| `v.get(i)` / `v.set(i, x)` inside `while i < v.len()` or `for i in 0..v.len()` is in bounds (LF7) | the counted-loop analysis, `compiler/checks.fd` `peir_counted_loop` | bounds checks dropped (C, native) | `test_counted_loop.fd` |
| An add, sub or mul whose operands' ranges keep the result inside i64 cannot overflow (LF8) | integer ranges, `checks.fd` `peir_range_ops` (constants, `% c`, `& c`, narrow types, locals' stores) | overflow checks dropped (C, native) | `test_opt_ranges.fd`, `test_opt_ranges_pop_fail.fd` |
| Inside a block entered only from a branch on `x < n`, `x <= n - 1`; the fact holds through jumps to blocks with that single way in (LF9), through branches that say nothing about it, and after a join all of whose ways in carry a fact on the same local or value (their hull; Nov 15) | `checks.fd` `peir_range_refine`, `peir_range_scan`, `peir_edge_fact`, `peir_join_fact` (a store to the local ends its fact; back edges not seen yet give none) | as LF8 (`n - 1` after `if n < 2 { return }`; `FID_IROPT_OFF=rangejoin` turns the join part off) | `test_opt_ranges.fd`, `test_midend_range_join.fd`, `test_midend_range_join_fail.fd` |
| A widening of a `u8`/`i16`/... value lies in its type's range (LF12) | `checks.fd` `peir_type_range` on loads and `IntExtend` | as LF8 | `test_opt_ranges.fd` |
| A Vec only ever filled with `Vec::filled(n, x)` and never shortened has at least `n` elements (LF8) | `checks.fd` `peir_filled_vecs` / `peir_filled_lengths` (stores and uses checked) | bounds checks dropped (sieve) | `test_vec_filled.fd`, `bench/fides/sieve.fd` |
| A value has one owner, dropped at its scope's end; reading borrows (LF15) | ownership lowering, proposal 0004, `compiler/lower.fd` "Ownership" | a share or count immediately undone is not made: Str/Box dup-drop pairs, a Vec or map shared only to be read (`lw_rc_cancel_pairs`, `LOWER_CANCEL_SHARES`), across blocks along straight chains (`LOWER_CANCEL_ACROSS`) and across if/else joins, branches and loops for copies of parameters and of local variables that are only read (`lw_rc_cancel_param_slots`: `LOWER_CANCEL_PARAM_SLOTS`, `LOWER_CANCEL_LOCAL_SLOTS`; docs/reference/rc-cancel.md) | `tests/leaks/*.fd` (`scripts/leak-check.sh`), `tests/rc_cancel/check.sh` |
| A string variable only ever assigned literals holds nothing counted (LF17) | literals are `[P_STR_STATIC][len]`; `Str_dup`/`Str_drop` leave them alone (`stdlib/core.fd`) | its counts and drop removed (`lw_rc_literal_slot_counts`, `LOWER_LITERAL_SLOTS`) | `tests/leaks/ownership.fd` |
| A local Vec whose value only reaches core's Vec functions never leaves its function (LF13) | every keep of a Vec goes through `Vec_share` (a new header); the pass checks every store and use of the slot (`lw_rc_stack_vecs_fn`) | its header lives on the stack (`Vec_init_typed`, `Vec_drop_inplace`; `LOWER_STACK_VECS`) | `test_vec_filled.fd` (`local_sum`), `tests/leaks/value_semantics.fd` |
| A `@constant_time` function's code is checked by the backend, function by function (LF18) | `pe_ir.fd` `peir_ct_check`, `nat_ir.fd` `ng_ct_check` (not the C path) | iropt never inlines a `@constant_time` function into one without the annotation (`iro_body`, `ime_inline_function`) and never lowers switches in one (`ime_function_passes`) | `test_midend_ct_inline.fd`, `test_constant_time_*_fail.fd` |
| A `@zeroize` local's clearing store is kept (LF19) | the lowering emits it at scope exit; iropt's `dse` (opt-in, `FID_IROPT_ON=dse`) never touches `zeroize_locals`; rules.fd and the e-graph never remove a store | dead-store elimination skips it | `test_return_order.fd` (`@zeroize`) |
| A call to a function that, with everything it calls, reads, writes, allocates and prints nothing gives the same value for the same arguments, and changes nothing (WP9, OP25) | computed from the IR, not trusted from annotations: `iropt.fd` `iro_effect_masks` (each function's own effects outside its frame joined with its callees', a fixpoint over recursion; `@crashfree`/`@no-alloc` take away a panic/allocation under the @wrapping trust model) | merged under dominance (`rules.fd` `ru_pure_cse`); moved out of a loop's header when only quiet instructions come before it there, a panic included (`iro_licm_pure_call`, `iro_licm_loop`; `FID_IROPT_OFF=licmcall`) | `test_midend_effects_deep.fd`, `test_midend_licm_header.fd`, `test_midend_licm_header_fail.fd` |
| A place behind a `&mut` parameter is reached through no other live name; a `&` parameter's place is never written (LF1); what a parameter refers to is never one of the function's own locals, because a reference cannot be stored and outlives the call (LF2); a local whose address goes nowhere but loads, stores and field addresses — or only to calls that lend it onward — overlaps nothing else (LF2, `lendref`) | the borrow checker (`compiler/borrowck.fd`) and the escape check (`compiler/escape.fd`); the lowering marks reference parameters (`borrow_kind`, lower.fd) | the alias query `ime_addr`/`ime_may_alias` (`compiler/iropt_me.fd`): `loadhoist`, `forward`, `matchfacts` and `linear` are on by default (IME_DEFAULT_ON since Nov 16/17); `vecalias` extends it to the elements of an owned `Vec<i64>`'s buffer (LF3). **Residue, not a fact:** an unmarked typed raw-pointer parameter still counts as a written, disjoint `&mut` place — see "Not yet facts" | `tests/tooling/lendref-check.sh`, `tests/tooling/vecalias-check.sh`, the suite legs of Nov 16/17/22 |
| In a function only direct internal calls reach, an i64 parameter starts at the join of its arguments' ranges over every call, and its i64 result at the join of its returns' ranges; two rounds, so recursion is sound without a fixpoint (LF10) | whole-program visibility (WP13): `checks.fd` `peir_note_param_ranges` / `peir_prm_seed` / `peir_ret_join`, seeded after ipcp/spec | range analysis as LF8 (`FID_IROPT_OFF=paramrange`, `=retrange`; on by default since Nov 25) | `test_midend_range_args.fd`, `test_midend_param_range_fail.fd`, `tests/tooling/param-range-check.sh` |
| A versioned loop's fast copy needs one bounds test before the loop, not one per iteration, and the counted-loop proof requires the Vec's slot not re-stored between its `len` and the loop (LF11, ME25) | loop versioning: `checks.fd` `peir_entry_guard`, `iropt.fd` `iro_version` | bounds checks hoisted in the fast copy (on by default with `version` since Nov 27) | `tests/tooling/version-default-check.sh`, `test_version_negstart_fail.fd` |

## Rules for adding a fact

1. The rule comes first: a check that rejects programs breaking it, or a
   lowering that makes it true by construction.
2. A test that fails when the rule is broken (a `_fail` test for a rejected
   program, a leak program for ownership), named in the table.
3. A switch to turn the use off (`LOWER_*` in `lower.fd`, `FID_IROPT_OFF`,
   `FID_NAT_OFF`), so a wrong fact can be bisected.

## Graduating a fact

A pass that uses a fact may turn on by default only when every row holds:

1. a positive test (the optimization fires, the output is unchanged) and a
   negative test (it does not fire where the rule does not hold);
2. the kill switch named here and in docs/verification/kill-switches.md;
3. the full suite with the pass on and off, compared test by test — not by
   count — on every backend that runs it (CN16's comparison);
4. the leak gate and the checked-alloc programs unchanged;
5. a before/after row in docs/benchmarks.md on the work set; a pass with no
   measurable gain stays off with the reason recorded, because it adds
   compile time and miscompile surface for nothing;
6. every miscompile the pass ever caused in the log with a regression test
   (CN18), and the precondition of any audit of the pass met — not bypassed.

An opt-in pass is unfinished work, not an asset. CN31 and CN32 track
graduating or retiring each one: `soleown`, `vecsroa`, `dse`, `envtrim`,
`ipcp`/`spec` leftovers, `deadf`, `icf` and the PGO legs. The default-on set
lives in `compiler/iropt_me.fd` `IME_DEFAULT_ON`; this document must say the
same thing it does.

## Not yet facts

**Soundness debt being settled — unmarked raw-pointer parameters.**
`ime_addr` classified an unmarked typed-pointer parameter (not `*u8`, no
`borrow_kind`) as a written, disjoint `&mut` place (LF1's entry: "Unmarked
typed-pointer parameters still count as written"). The audit of
docs/file-analysis/iropt_me.md said to narrow such a parameter to kind 0
(unknown) *before* turning the query's users on, and `loadhoist`,
`forward` and `matchfacts` entered IME_DEFAULT_ON without the narrowing.
The narrowing is now in the tree (uncommitted, Nov 28: the branch is gone,
an unmarked parameter is kind 0; `fid check compiler/main.fd` passes) —
**not yet validated by a built compiler or a suite run**, and the cost is
unmeasured: by-value struct parameters lower to typed pointers and land in
kind 0 too, losing disjointness they arguably owned (safe code cannot
write through them; a refinement that classes them read-only, distinct
from raw-pointer parameters, is the recorded follow-up). In safe code the
original hole was unreachable — making the aliasing raw pointers needs
`unsafe` — but a safe function taking two `*mut T` parameters was
optimized on a disjointness its callers never promised.

**Still opt-in** (`FID_IROPT_ON`, not in IME_DEFAULT_ON): `dse` (whose
candidate selection does require a lowering-marked `&mut`, unlike the
query's general rule), `envtrim` (WP7, a caller still passes the trimmed
environment slot), `spec` (WP14, the IPCP miscompile history), `deadf`
(folds nothing in practice), `icf` (only an 82-test sample ever run),
`soleown` and `vecsroa` (CN31: the two that remove the most overhead;
suite legs pass, the gain of `soleown` was low on the work set). Each
graduates or is retired under the checklist above.

**Not carried:** relational facts through function boundaries (`i <
v.len()` of a parameter Vec — LF10 carries intervals only); range facts
that need a relation domain over a back edge (the sieve's `m < n`);
interprocedural check hoisting. `Option`/`Result` in registers (LF24) is
done and validated on the machine layer — it is a representation choice,
not a language fact, so it is not in the table.

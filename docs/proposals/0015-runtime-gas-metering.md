# 0015: Runtime gas metering for @gas — the second tier

- **Status:** proposed 2026-12-21; implemented and verified in the same
  tree behind `FID_GAS_METER=1` — **off by default** until this proposal
  is adopted. Verified Dec 21 (build/fid-gas4, zig cc, 16 units):
  tests/tooling/gas/gas-meter-check.sh 0 failures — on all four backends
  (run, ccompile, emit, --nat) the within-budget fixture prints its sum and
  the over-budget one panics "gas budget exhausted in <fn>" at the loop's
  line with the usual trace and exit status 1; with the switch unset or 0
  both fixtures are the FC41 compile error again. Regression: s11_gas_within
  / s11_gas_exceeded / s11_gas_nonliteral_loop_rejected / test_gas_fail /
  test_gas_loop_fail all unchanged on run, ccompile and emit; leak gate
  27 of 28 (the one failure arc_vec_shared pre-dates this work);
  stdlib-lint-gate OK. Two implementation bugs were found and fixed by the
  fixture itself before this: the hook ran after the module had taken its
  own copy of the function (edited a stale copy), and the burn subtracted
  the comparison's zero constant instead of one (the C dump showed it).
- **Decision:** two tiers of `@gas(N)`: the static proof stays the fast,
  zero-cost tier; a function whose only unprovability is an unbounded loop
  in its own body is accepted and metered at runtime instead of rejected.

**Why the default is off:** the relaxation flips a rule the conformance
suite codifies — `tests/conformance/s11_gas_nonliteral_loop_rejected.fd`
asserts that a non-literal loop bound under `@gas` is a compile error (the
FC41 fix: "such a loop was counted as one trip: @gas(50) ran a million").
Adoption means updating that conformance program (the runtime panic is the
stronger guarantee: the million iterations become fifty and a panic), the
`@gas` entry in reference.md and the annotation table, and the other
sessions' knowledge of the rule change — decisions for the language owner,
not for an implementation session. With `FID_GAS_METER` unset or `0` the
tree behaves exactly as FC41 did, byte for byte.

## Problem

`@gas(N)` is static only: the function's AST-node cost plus everything it
calls must not exceed N, and since FC41 a loop with no static trip count or
a recursion under `@gas` is a compile error — FC41 exists because "such a
loop was counted as one trip: @gas(50) ran a million"
(typechecker.fd `gas_bound_problem`). The fix was to forbid the shapes that
escape, which means the functions that most want a runtime budget — data-
dependent iteration counts in parsing, sensor loops, the finance and
industrial angles `@realtime`/`@gas` target — cannot use `@gas` at all.
EVM-style runtime metering is the standard answer to exactly this.

## Change

**Tier 1 (unchanged).** A statically bounded `@gas(N)`: compile-time check,
zero run-time cost, no counter emitted.

**Tier 2 (new).** A function whose only problem is an unbounded loop in its
**own body** — nothing recursive anywhere in its call graph, no unbounded
callee, no hard annotation — is accepted and metered at run time:

- the lowering (`lower.fd lw_gas_meter`, run after the body is complete)
  puts a counter in the frame, initialized to N;
- every loop backedge (a terminator jumping to its own or an earlier block)
  burns one gas;
- when the budget is gone the function panics: `gas budget exhausted in
  <fn>` — a panic like every Fides panic: it ends the program, never caught.

The burn is pure IR (load, subtract, store, compare, branch, `p_panic`), so
the interpreter and every backend get it with no backend change.

**Switch.** `FID_GAS_METER=1` enables metering; unset or `0` (the default)
rejects Tier-2 shapes with the FC41 error and the lowering emits nothing.
Registered in `inc_build_env_names` so no cache mixes the two builds.

## Semantics, decided

- **Unit:** one gas = one loop-backedge traversal (one iteration). Calls are
  not metered: every callee of a Tier-2 function is statically bounded
  (recursion and unbounded callees stay errors), so each call costs a
  bounded amount and the loops are the only unbounded work.
- **Per invocation:** the counter is fresh per call, matching the static
  tier's per-function guarantee. A caller that loops over a metered function
  gets N per call — the guarantee is about the function, not the tree.
- **`break`** skips the burn of its last iteration; a **nested loop** burns
  at each of its levels (total = the sum of iterations over all loops).
- **Hard annotations are refused** with a compile error: `@crashfree`,
  `@medical`, `@safety-critical`, `@autosar`, `@dal-a`, `@constant_time`,
  `@no-panic` — metering can panic, and `@constant_time` forbids the extra
  branch.
- **Recursion stays an error** even with metering on: a per-invocation
  budget bounds the depth but not the total work of a recursive tree.
- **An unbounded loop in a callee stays an error**: the callee's iterations
  would run outside the caller's counter. Put `@gas` on the function that
  owns the loop.

## Known limits (written down so they are not discovered late)

- **Closures:** an unbounded loop inside a closure declared in a metered
  function is invisible to the checker (closures are separate IR functions,
  not named functions in the gas graph) and runs unmetered. The function is
  still accepted as Tier 2. A follow-up must name closures in the graph or
  refuse closures with unbounded loops under `@gas`.
- **Method and instance naming:** the checker names free functions `func.name`
  and methods `Type_method`; the lowering matches exactly, plus a `__`
  suffix for monomorphized/specialized instances. Tests cover free functions;
  method coverage is owed (a method whose loop is unbounded must meter).
- **`spec` clones** (iropt's hot-constant specialization) are made from the
  lowered IR and inherit the burns — consistent by construction.
- The burn rows reuse the loop terminator's source line for debug info;
  the function-level effect mask is recomputed downstream (`iro_effect_masks`
  is a fixpoint over the IR), so the added `p_panic` IO effect propagates.

## What it breaks

Nothing for existing programs. Tier 1 is untouched; Tier-2 shapes did not
compile before (FC41 error), so no shipped program changes behavior — they
now compile and are metered. `FID_GAS_METER=0` restores the old behavior
byte for byte.

## Alternatives

- **A global gas pool across calls (EVM's model):** one budget flowing
  through the call tree instead of per-invocation counters. Bounds recursive
  trees too, but it is a larger semantics change (who refills, what a nested
  `@gas` means) — deferred (D3).
- **Metering every `@gas` function (both tiers):** defense in depth against
  a static-analysis bug, at the cost of a counter and a branch per backedge
  in every annotated function, and a false-panic risk if the runtime unit
  and the static unit ever disagree. Rejected: Tier 1's proof is the
  guarantee; the counter would only fire on a compiler bug.
- **Keep rejecting (FC41 status quo):** loses the whole use case.

## Implementation

1. `compiler/typechecker.fd`: `gas_meter_on()` (FID_GAS_METER), the
   `g_gas_metered` list, hard-annotation collection in `gas_collect`, the
   relaxation in `TypeChecker_verify_gas` (re-walk with `g_gas_skip_unb` so
   an own-body loop cannot hide a recursion below it), and the
   `gas_bound_problem` skip flag.
2. `compiler/lower.fd`: `lw_gas_meter` + `lw_gas_is_metered`, hooked after
   `Lowerer_lower_func_body` (the IR is complete there; the pass edits it in
   place: entry counter splice, per-backedge burn + continuation block +
   panic block, terminator moved into the continuation).
3. `compiler/inc.fd`: `FID_GAS_METER` in `inc_build_env_names`.
4. Tests: `tests/tooling/gas/test_gas_meter.fd` (within budget) and
   `tests/tooling/gas/test_gas_meter_exceed_fail.fd` (over budget panics) —
   fixtures beside their driver, not in `tests/bootstrap`: with the default
   environment they are compile errors, and the suite globs that directory
   (the `tests/projects/cb1_impcache` fixture precedent).
   `tests/tooling/gas/gas-meter-check.sh` runs both on run, ccompile, emit
   and emit --nat with `FID_GAS_METER=1`, and with the variable unset
   checks the FC41 compile error returns.

## Done when (adoption)

- `FID_GAS_METER` default flips to on (or the switch stays and the docs
  say so), `tests/conformance/s11_gas_nonliteral_loop_rejected.fd` is
  rewritten for the new rule (compiles, panics at the budget, "the million
  iterations become fifty and a panic"), and reference.md's `@gas` entry
  and the annotation table describe both tiers and the switch.
- `tests/tooling/gas/gas-meter-check.sh` is green on all four backends in
  both switch positions.
- The suite is otherwise unchanged (Tier-1 programs are untouched by
  construction; verified on a subset, the full lanes owed before 1.0).
- A method and a closure test exist for the two naming/visibility limits
  above (or the limits are closed).

## Post-merge checklist

1. `docs/reference/features.json` + positioning tables: the `@gas` row
   ("a static cost bound") becomes "static bound, or runtime-metered".
2. changelog entry; counts.md regeneration if the compiler counts moved.
3. The kill-switch row in docs/verification/kill-switches.md.

## Decisions to make

- **D1.** Default on with the kill switch (chosen — the repo's "checks that
  stay on" culture) vs default off until 1.0.
- **D2.** Closures: name them in the gas graph, refuse unbounded-loop
  closures under `@gas`, or keep the documented hole.
- **D3.** A global pool (EVM model) as a third tier, after Tier 2's evidence.
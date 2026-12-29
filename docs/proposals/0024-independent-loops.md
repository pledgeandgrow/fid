# 0024: Verified independent counted loops

- **Status:** proposed; `independent for` is parsed and verified for one
  plain `out[i] = value` statement over a direct counted range
  (`compiler/independent.fd`, `tests/tooling/ev30_independent_unit.fd`);
  other loop shapes are refused, not yet verified
- **Decision:** (pending)

## Problem

The native vectorizer cannot see through per-element bounds checks and checked
arithmetic control flow, and it must preserve loop-carried dependencies. The
programmer often knows that iterations write disjoint elements, but a Fortran-
style unchecked `do concurrent` would turn a mistake into undefined behavior.
Fides should accept the contract only when the compiler proves it.

The first goal is a sound frontend contract and verifier. Vectorization of
checked arithmetic is a later backend consumer, not something the annotation
may assume.

## Change

Permit `independent` as a contextual word in a counted loop:

```fides
independent for i in 0..n {
    out[i] = a[i] * 2.0 + 1.0;
}
```

This is a **verify-and-reject** declaration. It does not grant permission for
an unproved loop and never makes a violating program undefined behavior. If
the proof fails, compilation reports the dependency or unknown fact and the
program is rejected until the loop is rewritten or `independent` is removed.

The first version accepts only a counted integer induction variable with one
constant step, a finite proved trip count, and a body whose memory and control
flow meet all of these rules:

- writes are to places proved disjoint for distinct iterations (initially one
  local `Vec` at an affine index `base + step * i` with nonzero constant step);
- the complete index range is in bounds before any vector/reordered execution;
- no other write may alias the written range, and reads may not observe a
  value written by a different iteration;
- no scalar reduction, outer-variable write, mutable global, atomic, task,
  thread, channel, allocation that can fail, panic, early `break`, `continue`,
  `return`, `errdefer`, nonlocal error or iterator-side effect is present;
- calls are direct, pure, crashfree and have no hidden mutable-global or
  function-value route;
- checked arithmetic is proved non-overflowing, or uses explicit `@wrapping`
  semantics that are identical under reordering.

The restrictions are deliberately narrower than the eventual feature. A later
reduction verifier can associate explicit commutative/associative operations;
a later memory prover can handle multiple arrays and slices. Neither belongs
in the first version without proofs.

### Meaning

Once accepted, iterations have no observable data or control dependency on
one another. The compiler may evaluate them in any order or in parallel, but
it must preserve ordinary deterministic results and any trap/panic behavior
that the verifier did not rule out. The initial verifier rules out exceptional
behavior rather than changing which error is observed.

The marker itself changes no runtime behavior. A build with every vectorizer
and optimizer disabled must produce exactly the same output as the ordinary
loop. `independent` is not an `unsafe` assertion and has no “trust the
programmer” mode.

### Later speculative widening

A separate later proposal may allow run-time overlap tests with a scalar
fallback. Those tests must include all checked arithmetic and bounds behavior
and must execute the scalar original whenever any assumption is not proved at
run time. That widening is not enabled by this proposal.

## What it breaks

The syntax is additive. `independent` remains an ordinary identifier outside
the counted-loop header, so no edition change is required.

A build that previously accepted the unmarked loop can reject the marked loop;
this is intentional proof feedback, not a new runtime restriction. Optimized
output may differ in performance but not in program results.

## Alternatives

- **Unchecked `do concurrent`.** Rejected: a single missed dependency becomes
  undefined behavior, contrary to Fides' safety model.
- **`restrict`/noalias pointers.** Helps alias analysis but does not express
  cross-iteration control and reduction dependencies.
- **Parallel iterators only.** Useful for explicitly parallel code, but do not
  improve ordinary counted-loop benchmarks or guarantee sequential-source
  equivalence.
- **Depend only on autovectorization.** No source change, but the existing
  checked control flow and conservative alias information remain barriers.

## Implementation

**Implementation note (Dec 24).** Current source implements a preliminary,
much narrower verifier: contextual `independent for`, direct counted `lo..hi`
or `lo..=hi` loops with literal/name endpoints, and exactly one
`out[i] = literal-or-i` statement. Other expressions, reads, calls, compound
assignment, extra statements/control flow, slice/indexed loops and effectful
bounds reject. Success now produces a versioned IR fact: a private parser
marker is consumed by lowering, which records the verified condition, body,
increment and exit blocks on `IrFunction`. Codec round-trips, semantic hashes,
clones and translation-validation snapshots preserve the fact. CFG
revalidation at mid-end pipeline entry/exit drops a fact if those block IDs no
longer have the proved terminator shape. The focused `ev30_independent_unit`
and `ev30_independent_ir` tests pass, including marker-forgery rejection and
terminator tampering. No vectorizer consumes the fact, no checks are removed,
and the steps and differential tests below remain open.

1. **Surface and AST.** Parse contextual `independent` in counted `for` loops;
   serialize/hash/format the marker. Reject it on non-counted loops.
2. **Frontend verifier.** Add an analysis in the checked-loop/safety layer,
   before optimization. Use the existing range facts for trip counts, affine
   indexes, bounds and overflow. Start with one owned local Vec and direct pure
   calls; unknown means reject.
3. **IR fact.** Attach a versioned independence fact to the loop/backedges only
   after verification. IR verification must reject the fact if its recorded
   proof premises no longer match the loop.
4. **No-backend-change control.** Run accepted loops with every optimization
   disabled and compare against the unmarked original. Add negative tests that
   mutate a dependency after the fact and require re-verification.
5. **Vectorizer consumer.** OP22/TG11 may use the fact for reordering. Masked
   checked arithmetic needs its own backend proof and scalar exceptional-lane
   fallback; it is not part of the surface milestone.
6. **Review switch.** `FID_INDEPENDENT_LOOPS=0` rejects the marker. No compiler
   source uses it until stage 0 supports it and the differential gate passes.

**Tests.** One conformance test per accepted affine shape and per rejected
dependency/control/effect form: `i+1` and `2*i` writes; overlapping `i`/`i+1`
ranges; reversed and zero steps; out-of-bounds and overflow; scalar reduction;
read-after-write across iterations; aliases; calls with globals; break/
continue/return/panic; unknown trip counts. Differential tests compare marked
and unmarked outputs on `run`, C, pe_ir and nat. Backend vectorization tests
are additional and cannot substitute for frontend soundness tests.

# 0016: Bit-exact deterministic floats — reproducible floating point as a language guarantee

- **Status:** proposed 2026-12-22. Design + staged plan; not yet implemented.
  Grounded in a read of the current float path (typechecker, iropt, codegen_c).
- **Decision:** a `@deterministic_floats` annotation (and a program-wide mode)
  under which a function's floating-point arithmetic is guaranteed **bit-exact
  reproducible**: same inputs → same bits, on every Fides backend (interpreter,
  C, pe_ir, nat_ir) and every run. Rollback netcode, replays and deterministic
  sims become language guarantees instead of platform luck.

**Why this is a Fides-only guarantee.** C++/Rust cannot promise bit-exact
floats: their compilers (and LLVM) may reassociate under fast-math, contract
`a*b+c` into an FMA, differ across CPUs and backends, and nothing lets you
*verify* a function is reproducible. Fides controls the whole pipeline (parse →
IR → optimizer → every backend) and already keeps its SIMD sums in sequential
order, so it can add a per-function determinism contract, forbid the transforms
that break bit-exactness, and **check** the result. The checkable report is the
part no mainstream toolchain offers.

## Problem

`@deterministic` (typechecker.fd:`TypeChecker_verify_deterministic`) is the
closest existing annotation but it **forbids** floating point: "@deterministic
functions must be reproducible ... Floating-point results vary across CPUs
(different rounding, FMA contraction, etc.). Fix: use integer arithmetic
(fixed-point with i64)." Right warning, wrong answer for games and 3D:
simulation, physics and netcode are full of floats, and forcing fixed-point
everywhere is a large precision and ergonomic cost. So a Fides game sim has
**no** determinism guarantee today — two runs or two backends can diverge in the
last bits, which is exactly what breaks lockstep netcode, rollback and replay.

## What already helps (and the gaps this must close)

Fides is nearer bit-exactness than a typical toolchain, which is what makes this
tractable:

- The C path builds with plain `-O2` and **no** `-ffast-math` (codegen_c.fd), so
  the C compiler does not reassociate floats.
- `p_simd_sum`/`p_simd_dot` deliberately keep **sequential** float order —
  "the suite's reference — a vectorized pairwise sum would reassociate"
  (codegen_c.fd:25234). They are already deterministic.
- The machine layer vectorizes counted loops over `Vec<i64>`/`Vec<f64>` but
  **never an f64 reduction** (optimization.md §8), so it does not reassociate
  float sums either.

The gaps, in the order this proposal closes them:

1. **FMA contraction.** At `-O2` the C compiler's default `-ffp-contract=fast`
   may fuse `a*b+c` into one `fma` on an FMA-capable target, changing the
   rounding. Deterministic functions must build with `-ffp-contract=off`.
2. **Optimizer float transforms.** ME12 reassociates constants and turns
   `* / %` by powers of two into shifts/masks (iropt.fd:24). It reads as
   integer-focused, but stage 1 must **measure** and the implementation must
   **gate** any pass that reorders, reassociates or constant-folds an
   `f32`/`f64` op inside a deterministic function.
3. **Cross-backend agreement.** Interpreter, C, pe_ir and nat_ir must evaluate
   the same float expression to the same bits. This needs an explicit test, not
   an assumption.

## Change

**Scope.** A function annotated `@deterministic_floats` — and everything it
calls, transitively like `@deterministic` — gets the guarantee. A program-wide
`--deterministic-floats` (or `FID_DETERMINISTIC_FLOATS=1`) applies it to the
whole program for sims that want it everywhere.

**The guarantee.** Within such a function and its call graph:

- every `f32`/`f64` `+ - * /` and the deterministic math builtins are evaluated
  in source order, once, IEEE-754 round-to-nearest-even;
- no reassociation, no vectorized reduction, no FMA contraction, no fast-math;
- the result is the same bits on every backend and every run.

**Enforcement (the real work):**

1. **Typechecker.** `@deterministic_floats` is accepted where `@deterministic`
   is (fn/method), records the contract, checks transitivity. It does **not**
   forbid floats. A function that is both `@deterministic` and uses floats is
   still an error — the two are alternatives: integers-only, or floats-but-bit-exact.
2. **Optimizer.** Passes that could reorder/contract/fold floats are gated off
   inside a deterministic function (a per-function flag the passes read, finer
   than the build-wide kill switches). ME12 and any float constant folding first.
3. **C backend.** Deterministic translation units build with `-ffp-contract=off`
   and never `-ffast-math`.
4. **Backends.** pe_ir/nat_ir/interpreter evaluate float ops in the same order;
   a conformance test pins it across run, ccompile, emit and --nat.

**Verification (the differentiator).** `fid explain` / a new
`fid verify-determinism` reports, per function, whether the guarantee holds and
why (which transform was gated). "The compiler proves it" is the feature.

## Known limits (written down so they are not discovered late)

- **Cross-platform libm.** `sin`/`exp`/... come from the platform libm, which is
  **not** bit-exact across OSes. The guarantee covers Fides' own `+ - * /` and
  the deterministic ops; transcendental libm calls are excluded (a Fides
  bit-exact libm is a follow-up tier, D2). Nobody should expect cross-OS `sin`
  reproducibility from this.
- **MXCSR / denormals.** Bit-exactness of NaN payloads and denormal flushing
  depends on MXCSR; the guarantee assumes default MXCSR and no FTZ/DAZ. A
  function that changes those opts out.
- **x87.** Only a 32-bit concern; Fides targets x64 (SSE2), where single ops are
  already deterministic. Noted, not handled.

## What it breaks

Nothing existing. `@deterministic` keeps forbidding floats (the integer-only
route stays). The annotation, the optimizer gates and `-ffp-contract=off` apply
only to annotated functions / the mode. `FID_DETERMINISTIC_FLOATS` unset = today's
behavior byte for byte.

## Alternatives

- **Fixed-point only (today's `@deterministic` advice):** correct, but pushes
  all the precision/ergonomic cost on the user; games do not want it.
- **A global "no fast math" flag:** simpler, but program-wide (no per-function
  control) and removes only one threat (fast-math), not FMA contraction or
  optimizer transforms, and verifies nothing.
- **Rely on `-O2`-no-fast-math being enough:** it is not — FMA contraction and
  the optimizer remain, and nothing pins cross-backend agreement.

## Implementation (staged — measure before building)

1. **A sensitive test first.** A conformance test whose float result *changes*
   under reassociation or FMA (e.g. `(1.0 + 1e16) + -1e16` vs `1.0 + (1e16 + -1e16)`,
   and an `a*b+c` where FMA differs), run on run/ccompile/emit/--nat. This
   measures the real gap today and is the target the rest closes. If the backends
   already agree, stage 1 says so and the feature is purely guarantee+verify.
2. **Annotation + typechecker.** `@deterministic_floats`, transitivity, the
   "not both `@deterministic` and floats" rule. Must-fail tests.
3. **C backend `-ffp-contract=off`** for annotated functions; confirm the test's
   FMA sensitivity is gone on ccompile.
4. **Optimizer gates.** Gate ME12 / float folding in annotated functions; confirm
   on the native backends.
5. **Cross-backend conformance + the verify report.** Stage-1 test bit-identical
   on all four backends across repeated runs; `verify-determinism` explains it.
6. **Program-wide mode** (`--deterministic-floats`).

## Done when

- The sensitive test is bit-identical on run, ccompile, emit and --nat, across
  repeated runs.
- `@deterministic_floats` + transitivity + must-fail tests land;
  `@deterministic`-with-floats is still rejected.
- An annotated function builds with `-ffp-contract=off` and the gated optimizer;
  `fid verify-determinism` (or `explain`) reports the guarantee.
- reference.md's annotation table gains the row; the limits (libm, MXCSR) are
  documented.
- No regression: `@deterministic` unchanged; the suite green; the mode/kill
  switch restores old behavior.

## Decisions to make

- **D1.** Per-function annotation as the primary surface with the program-wide
  mode as sugar — or mode-only first?
- **D2.** Transcendentals: exclude libm (this proposal) or commit to a Fides
  bit-exact libm as a follow-up tier?
- **D3.** Name: `@deterministic_floats` vs `@reproducible` vs `@bitexact`.

# Optional roadmap — the 50-language scan

> Written Dec 17 2026. **This file holds no goals.** It is a survey of
> features other languages have and Fides does not, each with a verdict,
> plus a detailed treatment of the five the maintainer picked as the first
> batch. When anything here is adopted it becomes a goal in the subject
> file of [roadmap.md](roadmap.md) (or a proposal in
> [docs/proposals/](../proposals/), which is where language changes start),
> not an entry here. Nothing in this file is part of the 1.0 contract.
>
> The existing home for adopted ideas from other languages is
> [evolution-roadmap.md](evolution-roadmap.md) (EV1–EV29). This file does
> not duplicate it: where an idea is already tracked, the scan says so and
> points at the goal; the detailed text lives there.

## Read this first: the complexity budget

Fides already has more surface than almost any language in the scan:
ownership with inferred lifetimes, value semantics, regions with budgets,
effects with resumable handlers, capabilities, `comptime`, `txn { }`,
generics with const parameters, tensors with compile-time shapes, four
backends and a toolchain in one binary. Meanwhile the project's own
direction is *reduction*: CN71 audits every keyword for removal and CN57
fixes precedence warts in edition 2027. Every feature below costs surface,
compiler complexity in `compiler/*.fd`, and test-cycle time on four
backends; [evolution-roadmap.md](evolution-roadmap.md) prices the test
cycle alone at a few verified iterations a day. The scan is a menu with
verdicts, not a queue. Roughly half of it is marked NO, and that half is
as valuable as the rest: a written-down refusal is what keeps the next
scan from re-litigating.

Verdicts used below:

- **HAS** — Fides has it already (the row exists so the scan is complete).
- **TRACKED** — an open or partly done goal covers it; the reference is given.
- **NEW** — not tracked anywhere; the case for it is sketched in one line.
- **INTERNAL** — not a language feature; belongs to a backend or optimizer
  goal, named where known.
- **NO** — considered and rejected, with the reason. Revisit only with new
  evidence, not new enthusiasm.
- **OPEN** — a genuine question the project has not answered either way.

## Batch 1 — the five picked on Dec 17 2026

Ordered by leverage against *measured* problems, not by size. Each entry
says what exists today, what the work is, and what adopting it would mean.
Sizes use the roadmap's units (S hours–days, M weeks, L months) and are
consistent with the estimates in evolution-roadmap.md, whose "test cycle"
and "stage 0" warnings apply to every one of these.

### B1.1 Supervised tasks — decided first, built second

**Status: TRACKED — EV10 (supervised tasks, L) and CN74 (panic at task
boundary, L) are the same problem cut at two places.** Neither is started.

What is true today: a panic is never caught and never confined — a panic in
a spawned task ends the whole program exactly as one in `main` does
(reference §8.2; RT15 records it as the decision; [positioning.md](../reference/positioning.md)
lists panic recovery as ❌). For a language whose stdlib ships HTTP/2,
HTTP/3, QUIC and TLS servers, this is the largest semantic hole: one bad
request kills the service. CN74 frames the decision that must come first —
either a panic in a spawned task stops that task, its `Future` yields an
error at the `await` and the enclosing spawn scope cancels its siblings,
or the abort rule stays and status.md says what a service must do instead.

The hard part is not the supervisor trees (restart strategies, intensity
limits — a week of design at most). The hard part is what EV10 names: a
dead task leaves memory, owner counts and held locks behind, on four
backends. Three observations that shape the design:

1. **EV6's second slice is already load-bearing for this.** Atomic owner
   counts (implemented, at ~8–9% cost on copy-heavy code) mean a dying
   task cannot corrupt the counts of shared values. Without that, task
   isolation would be unsound before it started.
2. **Per-task regions are the cheap teardown.** A task whose heap is one
   arena (proposal 0005's arenas are per-task by decision D2) can be
   torn down in one step, locks included if they are arena-scoped. This
   is the PHP lesson (scan row 6) applied inside the language: wholesale
   free beats exact free exactly when the dying context is
   half-mutated and nothing it built may outlive it.
3. **CL-style restarts are the wrong model here.** Common Lisp's
   conditions recover at the point of error, which fits a no-unwinding
   language syntactically — but restarts repair *errors*, and what a
   supervision tree repairs is *corruption*: a task that panicked
   mid-mutation cannot be trusted to continue from anywhere. Restarts
   stay available as a later error-ergonomics feature; they do not
   substitute for isolation.

Suggested order: CN74's decision and reference text first (it is a
semantic contract every backend must implement identically), then
panic containment for green tasks on one backend, then supervision as
mostly-stdlib. First version (EV10's estimate): 3–4 weeks after the
decision; solid: 2–3 months. **This is the highest-leverage item in
the batch because it is a prerequisite for credible services, and
because pieces it needs (EV6) are already half-built.**

### B1.2 A loop-independence contract — Fortran's `do concurrent`

**Status: TRACKED since Dec 17 — added as EV30 in
[evolution-roadmap.md](evolution-roadmap.md) the day this scan was
written** (no goal named it before). The language contract lives there;
the heavy lifting belongs to [llvm-roadmap.md](llvm-roadmap.md)'s
vectorization tracks.

The measured problem: `nbody` loses ~7x and `spectral` ~3.8x to Rust on
the native backends ([benchmarks.md](../benchmarks.md), known weak spots),
and the optimisation roadmap records why in one line: "OP22: reductions
are never vectorized, and checked `+` lanes hold the vectorizer back."
Fides checks every addition for overflow and every index for bounds, in
every build, forever. Each check is control flow, and control flow is what
vectorizers cannot see through. Rust pays the same checks in theory but
LLVM's decades of vectorization work paper over much of it; Fides's young
machine layer cannot.

Fortran's answer since 2008 is `do concurrent`: the programmer declares
the iterations independent, and the compiler may reorder, vectorize and
parallelize freely. Two properties make it interesting for Fides rather
than just another pragma:

- **It is a semantic contract, not a hint.** The compiler may rely on it
  without proving it. That is the exact missing input: today the
  vectorizer must *prove* independence against `Vec` header re-reads,
  aliasing owner counts and checked arithmetic, and mostly fails.
- **Fides cannot copy Fortran's unsoundness.** In Fortran a violating
  loop is undefined behavior; Fides is memory-safe everywhere, including
  `unsafe`-free misuse. Two sound designs exist:
  1. *Verify and reject*: the compiler proves independence (no two
     iterations write the same location, no iteration reads what a later
     one writes) and rejects loops it cannot prove — the borrow-checker
     philosophy applied to loops. Restrictive, simple, honest.
  2. *Speculate and bail*: vectorize with run-time overlap tests and a
     scalar fallback path, as LLVM already does for aliasing. More
     coverage, more machinery, no user-visible rejection.
  The honest first version is (1) for the patterns that dominate the
  lost benchmarks — counted loops over disjoint `Vec` index ranges —
  which is a small checker, not a research project.

The second half of the problem is arithmetic: even with independence
proven, checked `+` still carries per-lane overflow control flow.
Vectorizing checked arithmetic means masking the overflow lanes and
re-running scalar on detection — implementable (unsigned-wraparound
vector arithmetic plus a horizontal carry test), but it is the bulk of
the work and it is backend work, not language work.

Why batch 1: the surface is tiny (one annotation or loop form), the
measured loss it attacks is the worst in the benchmark suite, and every
other item in this batch is semantic infrastructure while this one is
user-visible speed. Size: language surface S; the vectorizer work is M–L
and belongs to OP22/TG11's goals, which this contract unblocks rather
than replaces.

### B1.3 Static uniqueness — finishing what EV6 started

**Status: TRACKED — EV6 (isolated values across threads) is partly done;
the remaining piece is exactly this.** Its own words: "Left for the solid
version: static region/unique types rather than a run-time uniqueness
scan."

What exists: a value sent to `spawn` or a channel on its provable last
use is consumed; `p_send_move` moves it without a copy when every owner
count it reaches is one — a *run-time* scan, with a copy as the fallback.
What Pony's `iso` adds is making uniqueness a *static type fact*: the
compiler knows at the type level that a value is the only reference, so
the move needs no scan, the fallback needs no copy, and — the bigger
win — aggregates in struct fields become sendable, which today they are
not ("Channels and raw thread spawns no longer accept structs, enums,
tuples…").

The key design observation: **Fides already has `@linear` types (§8.7),
and linearity is most of uniqueness.** A `@linear` value moves rather
than copies and must be consumed exactly once. What separates it from
Pony's `iso` is not the moving but the aftermath: linearity is about the
type, uniqueness is about this value *right now* — a unique value can be
lent out and become unique again when the borrow ends. The design
question to answer in a proposal is whether `unique` is a mode on
ordinary types (a qualifier like `&mut` is) or a wrapper type in the
spirit of `Mutex<T>`'s guarded state — the sync.fd precedent. Either
way it interacts with the restricted-reference rules of §8.4, and the
interaction is the work.

Why batch 1: the run-time half exists and is paid for (the atomic counts
cost is already being spent on every copy and drop); making uniqueness
static converts a run-time cost into compile-time knowledge and unblocks
typed channels of aggregates. Size: M–L by EV6's own estimate (1–2 months
for the solid version it names).

### B1.4 Range types — Ada's subtypes, the project's own philosophy

**Status: TRACKED since Dec 17 — added as EV31 in
[evolution-roadmap.md](evolution-roadmap.md) the day this scan was
written** (no goal named it before). Adjacent to EV5 (proved contracts)
but different: EV5 proves properties of programs; this puts the
properties in the types.

The observation that makes this cheap rather than huge: **the compiler
already computes value ranges.** `compiler/checks.fd` runs a range
analysis that drops bounds and overflow checks it proves dead — EV5
step 1 proposes using exactly that analysis to prove `@crashfree`'s
arithmetic properties. Range types expose the same information at the
surface:

```
type Percent = i64 in 0..100       // syntax to be designed
fn set_level(p: Percent) { ... }   // the callee needs no check, ever
```

What it buys, in order of importance:

1. **Compile-time errors instead of run-time panics** — the project's
   stated philosophy and the honest reading of "What these do not give"
   in positioning.md ("Bounds, overflow and double-free errors are
   run-time panics, not compile-time errors"). A value of type
   `i64 in 0..100` *cannot* be out of range; construction is the only
   checked point.
2. **Check elimination the user can rely on.** Indexing a `Vec` with an
   index typed `i64 in 0..n` is provably in bounds — the check disappears
   because the type says so, not because the optimizer got lucky. This
   compounds with B1.2: the benchmarks lost to bounds checks are lost in
   part because the *type system cannot say* what the programmer knows.
3. **Self-documenting interfaces** — the Ada lesson of 40 years: most of
   the value is programmers reading each other's types.

The design questions a proposal must answer: the conversion rules
(widening is free, narrowing needs a check — where exactly?); whether
arithmetic on ranged values propagates ranges (`Percent + Percent` is
`0..200` — Ada does exactly this) or falls back to the base type; and the
ergonomics question — a library form `Ranged<i64, 0, 100>` is nearly
possible today over const generics *except* that operators cannot be
overloaded, so the library version is unergonomic by construction. That
tension (language feature vs. library plus the operator-overloading open
question, scan row 50) is a real design decision, not a detail.

Why batch 1: it converts the language's central cost (always-on checks)
into the language's central asset (compile-time proof), the analysis
infrastructure exists, and it is the only item in the batch that makes
programs *more* portable across backends rather than implementing
semantics backend-by-backend. Size: M for the typechecker surface and
conversions; the check-elimination payoff arrives free through checks.fd.

### B1.5 Hash-addressed semantic artifacts — with an honest scope warning

**Status: TRACKED — EV26 (hash-addressed semantic artifacts, M–L),
unstarted.** Cheapest item in the batch and the only one that is pure
compiler infrastructure with no language surface.

Why it was picked: compile speed is an admitted weakness
(positioning.md: "Compiling is slower too"), and the Dec 5 mm-baseline
measurements showed cache machinery that hits-but-misses strangely — the
iropt memo reporting the same 839 hits / 137 misses on identical input as
on edited input, "a fixed unstable-key set, not change-driven reuse."
EV26's normalization contract — hash what a module *means*, not what it
parses to — is the principled fix for key stability: skip work when only
formatting or comments change, key pure-test caches semantically, record
dependency identity in `ark.lock`.

The honest scope warning, because the scan's business is refusing
conflation: **content addressing fixes identity, not determinism.** If
serialization of identical input produces different bytes run-to-run —
the byte-instability `serve-fncache-check.sh` showed — that is a
correctness bug in the writers, and no amount of semantic keying repairs
it. [ml-determinism.md](../reference/ml-determinism.md) and the cache
work in mature-roadmap.md own that half. EV26 is the other half: given
deterministic serialization, stop invalidating work for reasons that are
not semantic. Both are needed; neither substitutes for the other. First
version per EV26: 2–3 weeks (module hashes in stamps and the pure-test
cache); solid: 1–2 months.

### What batch 1 deliberately excludes

Goose-style data stacks as a memory model (scan row 1) — the contiguous-
data proposal 0008 is already in progress and evolution-roadmap.md states
plainly that adopting the model wholesale "would replace Fides' ownership
model, so it is not proposed." Batch 1 takes none of the L-sized type-
system adventures (EV7 projections, EV25 abilities) because three of its
five items already have L-sized estimates inside them. If batch 1 has a
theme it is this: **finish or exploit what is already half-built** —
EV6's isolation, checks.fd's range analysis, the arenas of 0005, the
cache machinery of the MM track — before buying anything new.

## The scan: 50 languages, one feature each, with verdicts

Order follows the scan of Dec 17 2026. "Has" rows exist so that the next
scan does not re-propose them.

| # | Language | Feature | Verdict | Where / why |
|---|----------|---------|---------|-------------|
| 1 | Goose | Compiler-managed data stacks, growth-stable references | **TRACKED (partially) / NO (wholesale)** | The model wholesale: rejected in evolution-roadmap.md (replaces ownership). The pieces: proposal [0008](../proposals/0008-contiguous-data.md) (contiguous data, part 1 implemented), EV14 (variable-size enums), EV12 (slices), EV9 (struct-of-arrays) |
| 2 | Vale | Generational references | **TRACKED** | EV11 — deliberately last priority in its own text |
| 3 | Pony | Reference capabilities (`iso`) | **TRACKED** | EV6, partly done — batch 1.3 |
| 4 | Zig | Allocators as explicit parameters | **NEW** | Composes with regions (0005): per-subsystem arenas, leak accounting per module; no type-system work |
| 5 | Odin | Implicit `context` (ambient allocator/logger) | **NO** | Invisible ambient state is exactly what capabilities (§9.2) exist to *prevent*; the Zig row covers the legitimate need explicitly |
| 6 | PHP | Shared-nothing per-request heap, wholesale free | **HAS (partially) / NEW (small)** | Regions and `--entry` exist; a *guaranteed* arena-per-request runtime mode for services does not. Feeds directly into batch 1.1's task-teardown design |
| 7 | Clojure | Persistent data structures (structural sharing) | **NEW (stdlib-only)** | Pure library work — HAMT vector/map types; no compiler changes. Softens the cost of value semantics for large collections |
| 8 | Smalltalk | Image persistence of the whole program state | **OPEN** | `persist val` is accepted but nothing reloads into it (positioning.md admits); either finish it or delete it — the half-state is the worst state |
| 9 | COBOL | Decimal fixed-point as a primitive type | **NEW (small)** | stdlib has a decimal *library*; type-level scale (`decimal(10,2)`) is the feature. Money is the most-reinvented wheel in every stdlib |
| 10 | Erlang | Supervision trees | **TRACKED** | EV10 + CN74 — batch 1.1 |
| 11 | Elixir | Bit syntax (binary pattern matching) | **NEW** | `<<version::4, ihl::4, rest::binary>>` as match syntax; a systems language writing TLS/QUIC/PNG parsers by hand is the exact user. Medium surface, all of it in patterns (§6) |
| 12 | Swift | Actors (compile-time data isolation) | **NEW** | Depends on batch 1.3 (static uniqueness) for anything but the copy-everything version; queue after it, not beside it |
| 13 | Lua | Stackful coroutines (no function coloring) | **NO** | Fides committed to `async`/`await`; the infrastructure insight is already banked — green tasks switch stacks on every backend, which is what makes EV4 generators cheap |
| 14 | Oz | Dataflow variables | **NEW (minor)** | Variables that block readers until bound; composes with channels. Niche but genuinely deterministic concurrency |
| 15 | Haskell | STM — composable memory transactions | **NO** | `txn { }` covers local rollback. Full STM in an ownership language without a GC is research-grade difficulty (transactional ownership of nested counted values) for a payoff Fides's channels already cover |
| 16 | Chapel | `forall` / locales — first-class parallelism | **HAS (partially)** | `parallel { \| … }` and `par_map` exist; locales (distributed memory) are out of scope for a systems language. The real gap — parallel iterators beyond `Vec<i64>` — belongs to compiler-roadmap, not here |
| 17 | Idris | Dependent types | **NO** | Tensor shapes (`Tensor<f32, [784, 128]>`) already cover the motivating case at 5% of the complexity; full dependent types are a different language |
| 18 | Ada | Range-constrained subtypes | **TRACKED — EV31, batch 1.4** | Goal added Dec 17; see the detailed section |
| 19 | TypeScript | Control-flow narrowing | **NEW (small)** | After `if x is Foo`, `x` is `Foo` in the branch. `is` exists; the type system remembering it is a typechecker-local feature |
| 20 | OCaml | Functors (parameterized modules) | **NO** | Generics + traits cover the motivating cases; module-level parameterization is large machinery for a language whose packages are just forming |
| 21 | Scala | Type-directed implicits | **NO** | Invisible argument insertion is the opposite of capabilities' explicitness; Scala's own community retreated from it |
| 22 | Julia | Multiple dispatch | **NO (revisit for ML)** | Rewrites method resolution everywhere for a numerics-first benefit. Revisit only if the aiml roadmap hits the operator-matrix wall in practice |
| 23 | Go | Implicit interface satisfaction | **NO** | Explicit `impl` is deliberate; coherence questions land as soon as ark has real packages, and implicit satisfaction makes them worse |
| 24 | Kotlin | Implementation by delegation (`I by x`) | **NO** | Composition boilerplate is real but small; the feature adds a resolution rule every reader must know. Traits with default methods carry most of it |
| 25 | Rust | `impl Trait` in return position | **NEW (small-medium)** | Static-dispatch opacity: return "some iterator" without boxing or exposing the type. `dyn Trait` exists; the zero-cost static version does not |
| 26 | Lean | In-language proofs about programs | **TRACKED (the valuable slice)** | Full Lean-scale proving: NO. The slices worth having are already EV5 (proved contracts) and EV19 (proof-carrying binaries) |
| 27 | Agda | Typed holes | **NEW (small)** | `?` in an expression, the compiler reports the needed type; LSP already exists to surface it. Typechecker-local, high ergonomics-per-cost |
| 28 | Dhall | Totality (guaranteed termination) | **NO (as a language rule)** | `@gas(N)` already bounds execution dynamically; static totality excludes too much ordinary code. Termination *analysis* as a lint is different and untracked — note, not a feature |
| 29 | Eiffel | Struct invariants + contract inheritance rules | **NEW (small-medium)** | `given`/`ensure` exist; invariants over struct state and the weaken/strengthen rules for inherited contracts do not. The natural completion of the contract feature |
| 30 | Nim | User-defined term-rewriting optimizations | **NO** | User rewrite rules can silently miscompile — the project's own rules are z3-proved (rules-smt.sh) precisely because unproved rewrites are unacceptable. The correct version (user rules admitted only with a machine proof) is a research project |
| 31 | Scheme | Hygienic syntax-transform macros | **OPEN** | Unanswered question, not a feature request: does `comptime` + reflection already cover the legitimate use cases? Audit before deciding; do not add a second metaprogramming system on a hunch |
| 32 | Raku | Grammars (first-class PEG parsing) | **NEW (minor)** | Parser combinators exist as a library everywhere; grammars as a *language* feature pay off mostly for a tooling ecosystem — plausible for a project that ships a compiler, an LSP and a formatter |
| 33 | C# | Expression trees (lambdas as inspectable ASTs) | **NEW (medium)** | The enabling feature for compiling Fides logic to SQL/GPU/tensor plans; aiml-roadmap's "GPU kernels from tensor code" gap is exactly this. Comptime-adjacent machinery exists |
| 34 | F# | Type providers (schema-driven types) | **NEW (small-medium)** | `comptime embed()` already reads files at compile time; generating types from a JSON/CSV/SQL schema is a stdlib-plus-incremental-caching question more than a compiler one |
| 35 | Python | User-defined decorators | **NO** | Closures and comptime cover the honest use cases; the rest is implicitness |
| 36 | CLU | Generators (`yield` as producer) | **TRACKED** | EV4 — green tasks already switch stacks; first version a week, solid 2–3. Note: `yield` the keyword is task-scheduling today, so syntax must be designed |
| 37 | Prolog | Unification / backtracking search | **NO (as a language feature)** | As implementation technology inside the compiler (type inference, constraint solving): the compiler's business, not the language's |
| 38 | Icon | Goal-directed evaluation | **NO** | Failure-as-control-flow collides with explicit `Result`/`?`; charming, wrong century for it |
| 39 | Common Lisp | Conditions and restarts | **NO (for isolation) / OPEN (for ergonomics)** | Rejected as the answer to panics — see batch 1.1, where the reasoning lives. Possible later error-ergonomics feature; not now |
| 40 | Fortran | `do concurrent` — loop-independence contract | **TRACKED — EV30, batch 1.2** | Goal added Dec 17; see the detailed section |
| 41 | APL | Rank polymorphism | **HAS (in spirit) / INTERNAL** | The tensor system is where broadcasting semantics belong; the question of whether tensor ops follow a principled rank algebra belongs to aiml-roadmap, not the language surface |
| 42 | SQL | Declarative pipelines, planner-optimized | **INTERNAL** | Not a language feature — but the optimizer lesson is real: collection pipelines (`filter`/`map`/`sort` chains) are a relational algebra the egraph could rewrite. Belongs to optimisation-roadmap if anywhere |
| 43 | K/Q | Columnar tables as first-class values | **NO** | A library type, not a language feature; nothing in the language blocks writing it today |
| 44 | C | `restrict` / noalias information | **INTERNAL** | Not a surface feature at all: the borrow checker *already proves* `&mut` exclusivity — the work is exploiting it in native codegen. Belongs to the optimisation/llvm roadmaps |
| 45 | Self | Polymorphic inline caches | **INTERNAL** | Runtime technology for `dyn Trait` dispatch and the interpreter; not a feature. The interpreter is the correctness oracle, not a hot path — low value |
| 46 | Unison | Hash-addressed semantic artifacts | **TRACKED** | EV26 — batch 1.5 |
| 47 | Elm | Machine-enforced semantic versioning | **NEW (small-medium)** | The package manager diffs types and refuses breaking minor bumps. Belongs to ark's roadmap when the registry exists; premature now, write it down so it is not lost |
| 48 | Java | Always-on production telemetry (JFR-style) | **NEW (medium)** | `fid profile` is a tool you run; continuous ~1%-overhead recording is a property of the runtime. A runtime feature, no language surface |
| 49 | Dart | Stateful hot reload | **OPEN** | Admitted gap (positioning.md ❌) with `persist` as a half-built mechanism — same verdict as row 8, because they are the same mechanism |
| 50 | Ruby | Fluent internal-DSL ergonomics | **NO** | Domain declarations (`layer`, `model`, `query`) already exist; syntax ergonomics is not what blocks their use |
| +1 | C++ | User-defined operator overloading | **OPEN** | The genuine dilemma of the scan: `Tensor`, `vec2/3/4`, `Money` and decimal all want it, CN71 is simultaneously auditing the surface *down*, and batch 1.4's library-vs-language question depends on it. Deserves a proposal that argues both sides, not a verdict from a scan |

## The shape of the menu, honestly

Counting the rows: 6 already tracked, 8 rejected-for-cause inside other
tracking, about 17 NO, about 15 NEW (most of them small or minor), 5 OPEN
or INTERNAL. The NOs cluster on one theme — *implicitness* (Odin's
context, Scala's implicits, Python's decorators, Go's implicit
satisfaction, Icon's failure-as-control-flow) — because Fides's central
bet is the opposite: capabilities, effects and ownership that a reader
can see. Any future scan item whose mechanism is invisible should expect
the same verdict. The NEWs cluster on another: *making explicit in types
what the compiler already knows* (range types, narrowing, uniqueness,
independence contracts) — which is the same bet, doubled.

## Promotion rules

1. Anything adopted from this file becomes a goal in its subject file
   per [roadmap.md](roadmap.md)'s "How to add a goal", or a proposal in
   docs/proposals/ per the conventions in [AGENTS.md](../../AGENTS.md);
   this file then records the verdict as TRACKED with the goal ID.
2. Batch-1 items B1.2 and B1.4 became goals EV30 and EV31 in
   evolution-roadmap.md on Dec 17, the day this file was written; B1.1,
   B1.3 and B1.5 advance existing goals (EV10/CN74, EV6, EV26), which
   carry dated notes pointing back here.
3. A NO row is overturned only by writing the new evidence into this
   file beside the verdict — never by silently re-proposing.

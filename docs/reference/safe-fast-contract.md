# The safe-fast contract

The one rule the compiler, the optimizer and the roadmap answer to. Where a
roadmap entry, a pass or a reference page disagrees with this document, the
disagreement is a bug in one of them, not a matter of taste.

## The contract

In safe code — a program that reaches no `unsafe` block and no `@unsafe`
function outside the trusted base it is audited under:

1. **Memory safety.** No use after free, no out-of-bounds access, no write
   through an alias the compiler cannot see. Each of these is excluded
   statically or caught by a run-time check that panics; it is never silent.
2. **Data-race freedom.** Two threads cannot touch the same location, at
   least one writing, with nothing ordering them (memory-model.md).
3. **Checks disappear only through proof.** The optimizer may remove a
   bounds, overflow, division, owner-count or drop check only when a fact of
   the language proves it cannot fire. A fact is a rule the compiler enforces
   elsewhere — never an assumption (optimizer-facts.md).

For any operation that could violate the contract, exactly one of four
things happens:

- **the compiler proves it cannot happen** — no run-time cost;
- **the programmer proves or declares it** (`given`/`ensure`, `@crashfree`,
  `@no-alloc`, a counted loop) — low cost, some annotation;
- **the run time checks it** — a panic on violation, the cost is paid;
- **the language forbids the pattern** — zero cost, less expressiveness.

There is no fifth outcome. "Very fast while remaining safe" means moving
operations up this list, never pretending the list is shorter than it is.

## Ownership bookkeeping

There is no tracing garbage collector and no object graph the run time
walks. That does not mean there are no owner counts: under value semantics
(proposals 0004, 0006) `str`, `Vec` and `HashMap` share buffers counted at
run time, so that `var b = a` stays an O(1) independent copy. The rule is:

- counted sharing is allowed only where the value semantics require it;
- the compiler must remove the count, the copy-on-write check, the share or
  the drop whenever it proves the value has one owner, is at its last use,
  or never escapes (rc-cancel.md, LF13–LF17);
- what it cannot prove dead lives until exit, reported by `fid run --leaks`,
  never freed twice and never freed early.

So the goal is not "no reference counting". It is: **no tracing GC, and no
owner-count operation a proof could have removed.** How much of the count
and copy overhead normal programs actually pay is a measurement question
(CN31, CN32), answered with numbers, not with the design.

## What the optimizer may assume

Each fact the optimizer uses is listed in optimizer-facts.md with the rule
that guarantees it, the test that fails when the rule breaks, and the switch
that turns its use off. The discipline, restated:

1. the enforcing rule or the lowering comes first;
2. a test that fails when the rule breaks comes with it;
3. a kill switch (`LOWER_*`, `FID_IROPT_OFF`, `FID_NAT_OFF`) allows bisecting
   a wrong fact;
4. a fact graduates to default-on only through the checklist in
   optimizer-facts.md § "Graduating a fact" — full suite on and off, backend
   differential agreement, and a benchmark record. An opt-in pass that never
   graduates is a liability, not an asset: it must either graduate or be
   recorded as off with the reason (CN31, CN32).

Safety restrictions exist to be exploited: second-class references cannot
escape, `&mut` is exclusive, owned values have one owner, effects are
inferred across the whole program. A C compiler cannot assume any of this.
That is the leverage that makes safety a speed feature rather than a tax —
and it is only leverage while the rules underneath are actually enforced,
which is why the holes below come before new optimization work.

## Where the contract does not hold today

Honest list, in priority order. Until these close, claims about safe code
carry an asterisk:

- **Threads** (CN52): the race check reads a lock by the callee's *name*,
  not its type; data behind raw pointers is unchecked; locks taken inside a
  closure body are not part of lock-order checking (BG235); a function
  value cannot yet be proven `@send` (BG256); owner counts backing
  copy-on-write are not atomic, so simultaneous sends of one value, or a
  mutation while a send copy walks it, are the edges the type system must
  exclude rather than the run time.
- **Regions** (CN53, Dec 1): a reference into a region cannot leave it
  (escape rules), a handle made in a region needs `unsafe`, and a value
  kept outside a region gets an owner of its own (copied out of the arena
  where there is one; same output and no leaks on run, C with and without
  arenas, pe_ir, `--nat` and the Linux targets). Arenas exist only behind
  `FID_REGION_ARENA=1` on the C path; elsewhere a region allocates nothing
  of its own, which is why it needs no copy-out (reference §8.6).
- **The trusted base** (CN55): the `unsafe` rules are enforced in user
  code, while `stdlib/core.fd`, the runtimes and the compiler's own modules
  are exempt; calls through function values and methods of generic structs
  are not checked (unsafe-calls.md). `fid audit` lists and justifies unsafe
  code; it does not yet prove the rules hold inside it.
- **Optimizer trust** (CN16–CN20, CN31, CN32): backends do not agree on
  every suite program, wrong-code rows of the miscompile log are open,
  opt-in passes that remove the most overhead are not graduated. A proof
  the optimizer exploits is worth nothing while the optimizer itself is
  suspect.

## Measurement

The contract is only worth what it costs. The numbers live in
docs/benchmarks.md and the competitive scoreboard; the acceptance target of
Track OP stands: native within 5% of Rust on the measured set, and the
overhead of the safety checks that remain under 2% where Rust's equivalent
is measured higher. A check removed by proof costs nothing and is the
preferred way there; a check removed by erasing it is a contract violation,
whoever writes the pass.

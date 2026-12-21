# 0014: Uninitialized allocation by default, with definite-assignment proof

- **Status:** proposed on 2026-12-20 (perf batch); no mechanism implemented.
- **Decision:** ship the proof-gated half (OM145) first; decide the
  defined-behavior half on its evidence.

## Problem

Zeroed allocation is the single most measurable allocator cost
(benchmarks.md, Nov 22; competitive-roadmap RT track): fid's `p_malloc`
(zeroed) is 1.4-1.8x `mi_malloc` on the small/churn/threads programs and
4-6x on sizes/large — "the zeroing itself" — while the uninit path is at or
below mimalloc (small 148 vs 147, churn 120 vs 126, threads 53 vs 89,
sizes_uninit 212 vs 267; native x86_64-linux small 796 -> 582 with the Nov
22 batch).

The producers that write every byte already bypass the zeroing through
`p_malloc_uninit` (landed Nov 22, core-only, E079 elsewhere). What is left:

1. zeroing that a later write makes dead (a buffer fully written by the
   caller, zero clearing that survives into branches that overwrite it), and
2. the default itself: Fides memory today "reads as zero" (competitive-
   roadmap RT notes). No document promises it — memory-model.md and
   reference.md are silent — but programs and checks lean on it, and it is
   the answer to "what does a read of never-written memory give?".

## Change

Two parts, independently shippable.

**Part 1 — definite-assignment elimination (OM145, optimisation-roadmap).**
The compiler proves, per allocation, that every byte is written before any
read on every path — through branches, loops, panic paths and calls that
receive the buffer. Where the proof holds, the allocation is uninit and the
clearing is removed; where it does not, today's behavior is unchanged. This
is a pure win under the safe-fast contract: a check (or a cost) disappears
only through a proved fact, and the fact here is "no read can observe the
zeroing".

**Part 2 — the default for unproven memory (the decision).** Once part 1's
analysis exists, the options for what remains are:

- **(a) keep zeroing (status quo).** Safe, deterministic, and the cost stays
  on the producers the proof cannot cover.
- **(b) uninit + a trap on reading a never-written byte.** Defined behavior
  without a cost on written memory, but it needs poison tracking (a shadow
  region or per-block flags) — an allocator and runtime change on every
  backend, and a new panic class to design (traces, `@crashfree`, tasks).
- **(c) uninit + reads give an indeterminate value (Rust-like).** Fastest,
  but it breaks determinism (`@deterministic`, ml-determinism.md), weakens
  `@secret` (freed memory can hold earlier secrets — the zeroing today is
  itself a wipe), and makes "reads as zero" a lie programs may already
  rely on. Not recommended without (b)'s tracking.

The recommendation is (a) today — part 1 removes the provably dead zeroing,
which is where the measured cost concentrates — and to revisit (b) only with
measurements showing the remaining producers matter.

## What it breaks

Part 1: nothing by construction — a removed clearing is one no read can
observe; the leak gate, checked-alloc and `@zeroize` tests must be unchanged
(`@zeroize` clears explicitly and stays). Part 2 option (b) adds a panic
class; option (c) changes observable behavior and is rejected above.

## Alternatives

- **Speed up the zeroing** (the Nov 22 fast path and uninit producers did
  this): done, and at parity where every byte is written.
- **Per-call-site opt-out beyond core** (`p_malloc_uninit` is core-only,
  E079 elsewhere): widens the unsafe surface; part 1 does the same work
  inside the proof instead.
- **Do nothing**: the 4-6x on sizes/large stays.

## Implementation (part 1)

1. OM145's definite-assignment analysis in the lowering/iropt (the buffer
   of `Vec::filled`-style allocations, `StringBuilder` buffers, `str`
   assembly, mono instances) with the fact recorded where `fid explain` can
   show it.
2. The clearing removed only under the fact; a kill switch
   (`FID_IROPT_OFF=` the pass, per the graduation checklist).
3. Bench rows: `bench/alloc` sizes/large and the work set before/after
   (benchmarks.md), the leak gate and checked-alloc unchanged.

## Done when

- OM145's done-when holds: "definite-assignment analysis removes provably
  overwritten zeroing across branches and loops; uninitialized reads, panic
  paths and `@zeroize` behavior remain correct."
- benchmarks.md records sizes/large and small/churn before/after; no
  program slower by more than the 5% gate without a dated note.
- The decision on part 2 is written here, dated, with the measurements.

## Post-merge checklist

1. memory-model.md: state what a read of never-written memory gives (today
   it says nothing; part 1 keeps "zero" true for unproven memory, and that
   should be written down either way).
2. competitive-roadmap RT track: the "next batch" line (uninit everywhere
   the proof allows) points here.
3. Regenerate counts if the analysis lands as compiler modules.

## Decisions to make

- **D1.** Part 2: defer with measurements (recommended) or design (b) now?
- **D2.** Should "unproven memory reads as zero" be documented as a
  guarantee before part 1 lands, so the elimination is provably within it?
  (Recommended: yes — memory-model.md, one paragraph.)
- **D3.** Scope of part 1's first landing: core producers only (Vec growth,
  string assembly, builders) or the whole lowering? (Recommended: core
  producers first, measured.)
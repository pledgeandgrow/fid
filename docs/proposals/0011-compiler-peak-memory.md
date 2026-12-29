# 0011: Peak memory of the compiler on big programs

- **Status:** proposed on 2026-12-06; mechanism 2 (the e-graph ceilings) is
  implemented behind `FID_EGRAPH_MAX_NODES` / `FID_EGRAPH_MAX_WORK`, the rest
  stay open. Update Dec 29: the Dec 25 early-free work brought the self-emit
  to 112-153 s at 2.4-2.8 GB peak commit (../benchmarks.md, Dec 25); the
  problem statement below keeps its Dec 4-6 baseline.
- **Decision:** proposed; mechanism 2 is the first implementation because it is
  the smallest change with a large memory share, and it needs no new switch
  family or backend.

## Problem

On the dev machine, `fid emit compiler/main.fd` peaks at about 5.4 GiB of
commit (self-emit, Dec 4, 2026: 499 s) and a 1M-line program through `fid check`
aborts near 14 GiB. The available knobs today (split-C, one-stage dev build,
`FID_IROPT_OFF=1`, native `--nat`, the lowered-IR cache, `FIDES_BUILD_VIA_C=1`)
mitigate *when* a build happens; none of them change how much mid-end memory a
single build takes on a big program.

The mid-end e-graph already carries a bound (SP14, `compiler/egraph.fd`):
`EG_MAX_NODES = 20000`, `EG_MAX_WORK = 4000000`, with the seed-proportional
budgets (`EG_GROW_PER_SEED`, `EG_WORK_PER_SEED`) so the pass stays linear in
the size of a function and release mode stays within 2x of debug mode
(`scripts/egraph-budget-check.sh`). What the bound does not have is a
*per-run* override: a 1M-line compiler-sized program lowers far more instructions
per function than any constant, and an operator on a 16 GB runner who wants to
compile one of them cannot ask for less graph today.

Lowering (`compiler/lower.fd`) materialises the whole IR module before the
mid-end runs, and the caches keep whole byte vectors (see
`docs/reference/memory-maturity-inventory.md`). Both are candidates for later
mechanisms, not for this one.

## Change

Mechanism 2, implemented: the e-graph's ceilings become per-run, through two new
environment switches, and the constants stay the defaults.

- `FID_EGRAPH_MAX_NODES=<n>` — the ceiling of nodes a function's e-graph may
  make (the `EG_MAX_NODES` of the constants, default). Unset, or a value that
  does not parse or is not positive, keeps the constant.
- `FID_EGRAPH_MAX_WORK=<n>` — the ceiling of work units (the `EG_MAX_WORK` of
  the constants, default). Same default rule.

They are read in `compiler/egraph.fd` (`egraph_run` reads the two names into
`g_eg_max_nodes` / `g_eg_max_work`, `eg_budget` applies the ceiling over the
seed-proportional growth), and the default behaviour is the SP14 budgets and
nothing else.

They are registered in `compiler/inc.fd` `inc_build_env_names` (FC21), so the
build stamp and the IR-cache salt hold them: a cached IR made under one ceiling
is never replayed under another.

## What it breaks

Nothing with the switches unset (the constants are the ceilings). With a small
ceiling the e-graph stops earlier, the last rounds keep the best node of each
class as before, and the build proceeds with fewer rewrites; the stop is
recorded in the `[egraph]` line of `FID_EGRAPH_STATS=1` (`stopped by nodes`, `by
work`) and in the counters of `tests/bootstrap/test_egraph_budget.fd`.

The result is valid, just less optimized; the conformance suite must not see a
*difference* for programs whose graph stayed under the ceiling.

## Alternatives

- **Raise the constants** (`compiler/egraph.fd`): cannot express a per-program
  ceiling and stays a constant for everyone.
- **A CLI flag** on `fid emit` / `fid check` / `fid test`: plausible, but the
  switch vocabulary is already environment-based for exactly this
  (`FID_IROPT_OFF`, `FID_NAT_OFF`, `FID_EGRAPH_OFF`, `FID_RULES_OFF`), and an env
  name reaches the server and the cache salt for free.
- **Mechanism 1, lazy IR materialisation**: the largest memory share is the
  IR itself, not the e-graph. Deferred to its own proposal; it subsumes the
  effect of this one for lowering-heavy programs.

## Implementation

1. `compiler/egraph.fd`: `egraph_run` reads the two names into
   `g_eg_max_nodes` / `g_eg_max_work`; `eg_budget` applies the ceiling over the
   seed-proportional growth; the seed loop takes the node ceiling from the
   graph.
2. `compiler/inc.fd`: the two registry names.
3. `tests/tooling/fc21-env-registry-check.sh` keeps the registry honest
   automatically; a new tooling check (`tests/tooling/egraph-cap-check.sh`) proves
   the ceilings bind and that the default is untouched.
4. Docs: `docs/verification/kill-switches.md` (the switches), the roadmap
   memory items.

## Done when

- `fid check compiler/main.fd` is clean, and the compiler self-check passes.
- `scripts/egraph-budget-check.sh` passes unchanged (the defaults).
- The new tooling check passes, and `tests/tooling/fc21-env-registry-check.sh`
  passes with the two new names registered.
- The three-stage fixpoint is unchanged and the leak gate is exact.

## Post-merge checklist

1. Regenerate `docs/reference/counts.md` if the compiler's counts moved (they
   should not: no language, type or borrow change).
2. Update `docs/reference/status.md` and the roadmap memory items with the new
   switches and the next mechanism (lazy IR).
3. Record the measured peak-memory win of the cap on a compiler-sized input.

## Decisions to make

- **D1.** The ceilings are hard caps or soft guides (a round that would pass the
  cap stops)? Today they are hard caps (`eg_room`), which is what makes the peak
  bounded deterministically; keep it.
- **D2.** Do the lowering and the IR materialisation get their own proposal
  before any flag is added there?

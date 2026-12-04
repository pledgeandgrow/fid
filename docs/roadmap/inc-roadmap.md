# Incremental Compilation Roadmap (self-hosted)

> Finished goals (29) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/inc-roadmap.md](done/inc-roadmap.md). The open and partly done ones moved too (below).

> Closed Dec 4 2026: no goals are added here. Its open and partly done goals
> moved, with their IDs and whole text, to their subject files; each `[>]` line
> says where. See [roadmap.md](roadmap.md).

> Goal: rebuilds cost what changed, not what exists. Stdlib and unchanged
> modules never recompile; semantic (effect-scoped) dependencies skip work
> that a call graph alone would demand.
>
> Created: Oct 30, 2026. Status (Nov 21 late): Phase A done on both compilers —
> including A11's remote CAS end-to-end; Phase B done at the C level. On the
> v0.8.2 release binary, targeted checks pass for the default IR-unit path
> (B1–B3) and seed-store reuse (2g.91/B6); cross-unit dyn/function-value
> dispatch (2g.92) is fixed. The v0.8.2 installer matches the published
> SHA-256 and includes the generated seed cache. The whole-suite runs (B5,
> B8) and a current-source incremental bootstrap fixpoint (B9) remain open.

## Where it stands

- **Already exists (`src/inc.rs`):**
  - `IncrementalCache` — in-memory `(path, source_hash) → L2Module`, used
    per process (LSP, watch, test harness). Dies with the process.
  - `BuildCache` — `<output>.fides-stamp` files recording every file read
    (content hashes), missing import candidates, compiler identity, and
    command line. `build`/`emit`/`ccompile` short-circuit whole-program
    when nothing changed (`src/main.rs`). `--no-cache` / `FIDES_NO_CACHE`
    opt out.
  - `deps_snapshot()` — the deps recorded during a build feed the
    in-memory cache key, so a changed import can't reuse stale L2.
- **The gap:** any dep change → full rebuild of the whole program (stdlib
  + all modules + user code). L2 is whole-program; there is no per-module
  unit to cache.
- **Not doing:** delta-through-pipeline compilation and speculative builds
  are research directions, not roadmap items (see last section).

## Phase A — Semantic-hash artifacts (dedupe, not skip)

Hash the *canonicalized* compiled artifact instead of source text, so
comment/format/reorder edits never invalidate, and identical outputs
share one artifact.

**Implemented Oct 30 (Rust side):** `canonicalize_c` + `ArtifactStore` in
`src/inc.rs`; wired into `ccompile` (`src/main.rs`). Findings vs. the
original plan are noted inline.

### Corrections (Nov 1)

Renaming every identifier was unsound: two programs differing only in which
external C function they call got one artifact, so a build could reuse the
wrong binary. Only functions the unit defines are renamed now, and `// PLINK:`
lines stay. Stamps record the output's hash, the key includes `FID_HOME`, and
`fid emit` has stamps too.

## Phase B — Per-module compilation units (prerequisite for fine-grained)

Today L2 is whole-program because lowering + monomorphization + opt merge
everything. Splitting is the real work; hashing just exploits it.

**Status (in progress):** the *C-codegen-level* split is implemented and
opt-in via `fidesc ccompile --inc` — front-end stays whole-program, then
`generate_c_units` emits one TU per module (shared prelude/`core` + per-fn
chunks by `func_modules` provenance), each compiled to a content-keyed `.o`
in `.fidcache/` and linked. Verified: single-function edits rebuild one
unit; imported-module edits rebuild only that module; 20/20 bootstrap tests
match single-TU output. `FIDES_INC_FLAT=1` forces a single unit for
bisecting. Open items: per-*module-IR* split (below) is still needed for
front-end incrementality; `--inc` is experimental until the full suite
passes.

Bugs found by `--inc` so far (both fixed):
- Unit compiles lacked `-fno-strict-aliasing`/`-fno-strict-overflow` — the
  generated C type-puns via pointer casts; strict aliasing at -O miscompiled
  `HashMap_find_slot`. Unit flags now match the single-TU path and are part
  of the artifact key.
- `Expr::Ref` on an lvalue (`&p.x`) lowered to *copying the referent into a
  fresh alloca* — returning the pointer escaped dead stack memory (latent UB
  that single-TU survived by frame-layout luck) and broke write-back
  semantics. Now emits `GetFieldPtr` for `FieldAccess` and the pointer
  itself for `Deref` (src/lower.rs + compiler/lower.fd parity). Same
  alloca-escape hazard remains for `&rvalue` (`&(x+1)`) returns.

Found Nov 15 (fixed in fid; fidesc is frozen and keeps them):
- A unit's object was keyed by the *canonical* hash, which alpha-renames
  every function the unit defines. Only the owner unit holds strings that
  name its functions (`__p_fns`), so renaming an exported function of
  another module reused its old object (link: undefined symbol), and two
  modules whose code differed only in function names shared one object
  (link: duplicate and undefined symbols). fid keys objects by
  `inc_unit_hash` (`compiler/inc.fd`): non-`static` definitions keep their
  names and are always live.
- Unit files were named after the module (`compiler::lexer.c`): `:` is not
  allowed in a Windows file name, so `--inc` failed on any program with
  `a::b` modules (the compiler itself). Files are now `<index>_<sanitized>`.
- String literals (`static const struct {..} _strN_h` + `#define _strN`,
  since D16) stayed in the shared prelude, so every literal edit rebuilt
  every unit; only the old `static const char _strN[]` form was scoped.
  `split_c_units` (`c_str_decl_key`) now gives each unit only the literals
  it names. A literal added in one module still renumbers the later
  modules' literals (`_strN` is a whole-program number), so those rebuild.
- fid's `Compiling n of m units` did not name the units (fidesc did); it
  does now, and `FIDES_INC_DEBUG=1` prints the per-unit proto table on fid
  too (C1).
Checks: `scripts/inc-check.sh` (fixture: cold build with two same-body
modules, a one-unit body edit, an exported-fn rename, a new literal,
the debug table; `SUITE=1` for B8, `FIXPOINT=1` for B9). Not run yet
(written Nov 15, no build in that session).

- [>] B5. Backend split: C codegen and PE codegen emit one object per → moved to compiler-roadmap.md (partly done), Dec 4 2026.

### Per-module acceptance

- [>] B8. Output equality verified → moved to compiler-roadmap.md (partly done), Dec 4 2026.

## Phase C — Effect-scoped invalidation (the novel part)

Use the effect system to shrink dependency edges below the call graph.
A function's compiled unit depends only on what it can *observe*.

**Status (Nov 15):** implemented as *per-unit prototype scoping*. The C
backend is the level where edges exist, and at that level the
signature-vs-body split is exact: a fn's *signature* is its C prototype,
its *body* lives entirely inside its own module's unit. Each unit now
emits only the prototypes its text names (one ident pass over the unit
body; `FIDES_INC_DEBUG=1` dumps the per-unit edge table). Result: a body
edit — IO or pure — can never invalidate another unit (C8), and a
signature edit rebuilds exactly the units that name the fn (C2/C9).
Effects and capability annotations are erased before codegen, so they
cannot create cross-unit edges — the conservative direction the roadmap
asks for is guaranteed by construction (C3/C4), not by a table that
could drift.

## Deferred (research, not roadmap)

- **Delta-through-pipeline:** propagate edit deltas as first-class values
  through parse → typecheck → lower → opt → codegen. Requires stable
  per-node IDs across stages; the current pipeline is not delta-shaped.
- **Speculative builds:** precompile predicted next-states from IDE
  context. Only cheap once A1–A6 exist (speculated work hits the artifact
  cache); revisit after Phase B.
- **Whole-program opt + incremental conflict:** LTO/monomorphization want
  whole-program visibility; incremental wants isolation. Likely answer:
  `--inc` for dev builds, whole-program for release — but record the
  decision when B4 is done. Recorded Nov 15 (B4): that is the decision.

## Notes

- Order matters: A before B before C. A is useful standalone; B is the
  structural change; C is only worth it once per-module units exist to
  be selectively invalidated.
- The `.fides-stamp` format is versioned (`fides-stamp 1`); A5 bumps it.
- Reference points: Bazel content-addressed actions (Phase A),
  rustc/salsa red-green edges (Phase C's dep-graph versioning, C3),
  Unison semantic content addressing (A1's canonical form idea).

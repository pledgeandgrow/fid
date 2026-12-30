# Fides Roadmap — Index

> Rewritten Dec 4 2026. The old consolidated roadmap (history up to Nov 20)
> moved whole to [done/roadmap.md](done/roadmap.md). Every finished goal of
> every file moved to `done/<file>`, unchanged and with its ID: IDs that code,
> tests and `scripts/ci-wiring-check.sh` cite are found there. Generated
> totals per file (live plus archived): [counts.md](../reference/counts.md).

Markers: `[ ]` not started, `[~]` partly done, `[x]` done and verified (then
moved to `done/`), `[>]` a pointer to where the goal lives now. Sizes are
effort, not dates: S hours, M days, L weeks, XL months.

## Open work by subject

Each subject has one file. This table owns only the file mapping and next-free
IDs; current open, partly-done, pointer and archived totals are generated in
[counts.md](../reference/counts.md). A new goal uses the next free ID for its
subject. Goals moved in from other files keep their IDs (CN, VF, CS, PL, BG,
...), under a "Moved here on Dec 4 2026 from ..." section.

| Subject | File | New IDs: next free |
|---------|------|--------------------|
| Compiler: front end, checks, language depth, stdlib, tools, interop, and bugs | [compiler-roadmap.md](compiler-roadmap.md) | **FC153**; a bug: **BG526** |
| Speed of generated code | [optimisation-roadmap.md](optimisation-roadmap.md) | **OM222** |
| Native backends, machine layer, compile speed, debug info, verification | [llvm-roadmap.md](llvm-roadmap.md) | per track: MI31, ME31, LF26, TG24, RA21, WP21, SP21, DB11; verification **RL26** |
| Compiler memory use, incremental compilation and implementation scalability | [mature-roadmap.md](mature-roadmap.md) | **MM101** |
| Targets and platforms, hardware | [target-roadmap.md](target-roadmap.md) | **XT101** |
| AI and ML | [aiml-roadmap.md](aiml-roadmap.md) | **AI103** |
| Language evolution and editions | [evolution-roadmap.md](evolution-roadmap.md) | **EV32** |
| Final gate, continuing obligations, and outside parties | [end-roadmap.md](end-roadmap.md) | **ST11**, **AD25** |

**The order of work** is the cons section of [closed.md](closed.md): the
weaknesses the Nov 28 analysis found, section by section, each line a `[>]`
to the goal in its subject file (with its status when it moved). It holds no
goals.

**Closed files** hold only `[>]` lines and take no new goals. On Dec 29 2026
the six of them — cons-, competitive- (Nov 2), complaint- (Nov 2), release-
(Oct 23), inc- and bugs-roadmap.md — were merged into [closed.md](closed.md),
one section each, content unchanged; `scripts/roadmap-check.py` resolves a
pointer that still names an old file through it and that file's `done/`
archive. New bugs go to compiler-roadmap.md with a BG ID. Their intros,
scoreboards and notes stay for history. pe-roadmap.md held no goal or
pointer left, so on Dec 20 2026 its narrative moved to
[done/pe-roadmap.md](done/pe-roadmap.md) and the live file is gone.
external-roadmap.md's live and archived goals were merged into
[end-roadmap.md](end-roadmap.md) and [done/end-roadmap.md](done/end-roadmap.md)
on Dec 20 2026, and both external files were removed.

**Checks:** `python3 scripts/roadmap-check.py` (CI) fails on a goal in a
closed file, an ID used twice, a `[>]` to nothing, or a stale next-free ID in
the table above; it warns on a finished goal left in a live file.
`python3 scripts/roadmap-archive.py` moves finished goals to `done/`.

### Still partly done in the old roadmap

Two entries of [done/roadmap.md](done/roadmap.md) are not finished; they stay
there as they were:

- Serverless — `@serverless`, cold-start optimization: the cold-start
  measurement is pending.
- Embeddable (like Rust Playground): embed.html and embed.js still need
  deploying.

## How to add a goal

1. **Search first.** `grep -rn "<key word>" docs/roadmap/*.md docs/roadmap/done/*.md`.
   If a goal already covers it, add a dated note to that entry instead.
2. **Pick the subject** in the table above and open its file. Never add a
   goal to a closed file.
3. **Take the next free ID** from the table and raise the table's number in
   the same change (`scripts/roadmap-check.py` fails otherwise). IDs are
   never reused, renumbered or moved to another prefix; a goal moved to
   another file keeps its ID.
4. **Write the entry** in the file's form. Usually:
   `- [ ] FC153. <What, in one line> (<size>, <kind>).`, then indented lines:
   what is true today, with file:line where it helps, and
   `Done when: <the check that proves it>`. Name related goals by ID.
   `mature-roadmap.md` instead supplies the shared lifecycle and completion
   contract once; add only entry-specific criteria and dated evidence there.
5. **Mark progress** with dated notes under the entry, e.g.
   `Dec 4 (written, not run): ...` or `Checked Dec 5: ...`, and `[~]` once
   part of it is in.
6. **When it is done and verified**, mark it `[x]` with what was checked,
   then run `python3 scripts/roadmap-archive.py`: it moves the entry to
   `done/<file>` under the same heading (the ID stays, so nothing in code or
   tests changes).

## Overlaps merged on Dec 4 2026

Each pair below described one goal. The older ID is kept; the other entry is
now a `[>]` pointer, and its whole text, as it was, sits under the keeper
("Alias ..., merged here Dec 4 2026"). The keeper's file is where it
lives now, after the moves to subject files.

| Keeper | Aliases |
|--------|---------|
| CN15 (target) real hardware | end-roadmap "Real hardware testing" (no ID) |
| VF2 (llvm) differential testing | RL1 (llvm) |
| VF7 (llvm) mutation testing | RL11 (llvm) |
| VF8 (llvm) coverage | RL12 (llvm) |
| VF14 (llvm) sanitizers | RL15 (llvm) |
| D9 (end) hello `emit` speed | SP3 (llvm), CN33 (cons) |
| CS6 (llvm) incremental builds | CB3 (complaint), CN36 (cons) |
| CS3 (llvm) compile speed at scale | CN35 (cons) |
| TL6 (compiler) cross-compiling | CB5 (complaint) |
| LF21 (llvm) regions | CN53 (cons) |
| OP15 (optimisation) hot/cold layout | OM154 (optimisation) |
| CN38 (optimisation) smaller generated C | OM40 (optimisation) |
| OM69 (optimisation) jump tables, switch lowering | FC99 (compiler) |
| CN27 (optimisation) sorting | FC129 (compiler) |
| AD14 (end) ten outside projects | CN96 (cons) |
| AD12 (end) launch | CN98 (cons) |
| SL19 (end) documentation examples | CN86 (cons) |
| ST10 (end) signed downloads | CN8 (cons) |
| EV12 (evolution) slices | CN65 (cons) |
| EV17 (evolution) OS sandbox | XT57 (target) |

Related but kept apart (each names the other): CN14 macOS confirmed and XT11
native self-host on a Mac; CN88 native debugging and XT74 debugging on
Android; CN15 and XT98/XT100; TL6 and XT22; VF1 and VF2.

## ID prefixes that mean different things

`A`, `B` and `C` are used by both the inc and release sections of
[closed.md](closed.md) (and `N` by release and external): cite them with the
section, e.g. "inc B3", "release B3". Both sections are closed, so no new
clash can appear. inc's B5 and B8 now sit in compiler-roadmap.md
and release's A4, A11 and D9 in end-roadmap.md, each under a heading that
names the file it came from. Moved IDs (ST, BM, AD, SL, VF, CS, PL, LG, TL,
CN, BG, G, I, N) keep their original numbers; new IDs of a prefix count on
from the highest anywhere (roadmap-check.py checks the table).

## Not roadmaps

Working notes and guides that used to sit here moved on Dec 4 2026:
[goal-workflow.md](../reference/goal-workflow.md) to `docs/reference/`,
[ai-next-10-briefs.md](../archive/notes/ai-next-10-briefs.md) to `docs/archive/notes/`,
the security hardening guide to
[docs/security/security-roadmap.md](../security/security-roadmap.md) with
the salvaged constant-time verifier ([ct-verify-salvage/](../security/ct-verify-salvage/)),
and the safety-critical plan to
[docs/security/safety-critical.md](../security/safety-critical.md).

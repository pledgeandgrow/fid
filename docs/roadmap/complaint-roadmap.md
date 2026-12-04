# Complaint Roadmap

> Finished goals (92) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/complaint-roadmap.md](done/complaint-roadmap.md). The open and partly done ones moved too (below).

> Closed Dec 4 2026: no goals are added here. Its open and partly done goals
> moved, with their IDs and whole text, to their subject files; each `[>]` line
> says where. See [roadmap.md](roadmap.md).

> Goal: fix what developers complain about in the languages they use today.
> Each goal starts from a real, recurring complaint, names the languages it is
> made about, and says how Fides answers it.
>
> Created: Nov 2, 2026. Update it in the same commit as the work.
> `[x]` done and verified, `[~]` partly done, `[ ]` not started. Sizes are effort,
> not dates: S = hours, M = days, L = weeks, XL = months.

This sits beside [release-roadmap.md](release-roadmap.md) (what 1.0.0 promises)
and [competitive-roadmap.md](competitive-roadmap.md) (catching up with mature
languages). Those roadmaps ask what Fides lacks; this one asks what hurts
people elsewhere, and whether Fides can make it stop hurting. Goals that already
exist in the other two are named here, not repeated.

A complaint counts when it is common and lasting: it shows up year after year in
surveys (the Rust, Go, Stack Overflow and JetBrains developer surveys), issue
trackers and post-mortems, not as one person's taste.

## Priorities

The ten that matter most, in order:

1. CB1 compile speed: otherwise Fides inherits Rust's and C++'s worst complaint.
2. CT1 tests without mocks: no mainstream language can do it; effects make it possible.
3. CA1 no coloured functions, finished.
4. CD1 per-dependency capabilities against supply-chain attacks.
5. CO1 secrets that cannot reach logs, adopted across the stdlib.
6. CE1 error context without boilerplate.
7. CL1 `@derive(Deserialize)`.
8. CA4 deadlocks found at compile time.
9. CP1 debug builds that are not unusably slow.
10. CU1 `fid fix`: upgrades that migrate the code.

## Track CB — Building and compiling

- [>] CB2. "I wait for the whole build to see one type error" (Rust, C++). → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] CB3. "Incremental builds are not incremental" (C++, Rust). A one-line → merged into CS6 (competitive-roadmap.md), Dec 4 2026; its text is kept there.
- [>] CB4. "CMake, Makefiles, build.rs: a second language just to build" (C, → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] CB5. "Cross-compiling needs a toolchain per target" (C, C++, Rust). → merged into TL6 (competitive-roadmap.md), Dec 4 2026; its text is kept there.

## Track CE — Errors and diagnostics

- [>] CE8. "A crash report without the values that caused it" (most). A panic → moved to compiler-roadmap.md (partly done), Dec 4 2026.

## Track CO — Observability and production

- [>] CO2. "Tracing needs code changes everywhere" (all). Spans for every → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] CO5. "Profiling production needs another tool" (most). `fid profile` → moved to compiler-roadmap.md (partly done), Dec 4 2026.

## Track CI — Interop and platforms

- [>] CI4. "Windows is a second-class platform" (many Unix-first languages). → moved to compiler-roadmap.md (partly done), Dec 4 2026.

## Summary

100 goals: 92 done, 8 partly done, 0 not started (Nov 27 checkbox count, be36317).
Nov 22 checkbox count: 77 done, 23 partly done, 0 not started.
Historical snapshot, Nov 21, after a fresh check of 29 goals: 62 done,
30 partly done, 8 not started; Nov 15: stdlib: CO1 keys
`@secret` across the crypto modules plus env_secret/config_secret, CM10
SAFETY comments on every stdlib block, CT3/CL10/CO2 partly; frontend: CL4 named
arguments checked, CL5 struct field defaults, CL8 f-string values checked, CU3
`@deprecated` partly, CM2/CL2 verified done, CA6–CA8/CL6/CL7 verified partly;
CE3 verified, CT4/CT5
fuzz and snapshots in `fid test`, CB8 stale-cache script, CD6 typosquat warnings,
CU4 nightly policy, CU6 release-notes script, CU7 doctests in CI; Nov 11: CP1/CP7/CP8 verified
by measurement, CP9 `fid lint --perf`, CP2/CP3 `fid explain` implemented, CP6
done — counted-loop, range, and `if i < v.len()` guard facts all remove checks;
CP4 partly — `--alloc` shows COW copies). The first done ones were
where the language's design already answers the complaint: no lifetime
annotations, defined integers, no undefined behaviour in safe code, traces in
every build, `@secret`, debug and release in one flag, and a written stability
promise. CO7 added `@sensitive` on the same machinery: personal data reaches
outputs only through `privacy::release`'s runtime consent check. Tracks CM and
CE added: no null `str` from the stdlib, error context, the `unwrap` lint, and
partly borrow-error explanations, the leak report, the checked allocator,
`fid audit` and cascade suppression. Nov 4–6 added owned and borrowed strings
(CL3), `==` by content (CL9) and the compiler-inserted frees of CM7.

Complaints about learning and day-to-day tooling (out-of-date guides, editor
support, a playground) are goals of the other roadmaps: release N2, competitive
TL8 and TL10.

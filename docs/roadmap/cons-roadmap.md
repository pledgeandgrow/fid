# Cons Roadmap — Remove Every Weakness the Nov 28 Analysis Found

> Finished goals (41) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/cons-roadmap.md](done/cons-roadmap.md). The open and partly done ones moved too (below).

> Dec 4 2026: this file holds no goals any more. Each of its goals moved, with
> its CN ID and whole text, to the subject file the `[>]` line names; what is
> left is the order of work against the Nov 28 weaknesses, section by section.
> Add new goals to their subject file (see [roadmap.md](roadmap.md)).

> Goal: someone who reads the README, installs Fides and builds something
> meets none of the weaknesses found on Nov 28, 2026: the compiler rebuilds
> from its published seed and CI says so, the language's rules hold on every
> backend, generated code is within reach of Rust's, the tools are quiet and
> exact, and the documents say what is true.
>
> Created Nov 28 2026, at the user's request ("create cons-roadmap with all
> goals to resolve all these issues so we don't have these cons, 100 goals").
> Every "Today" line was read in the tree, looked up with `gh`, or run that
> day with `release/fid.exe` (built Nov 27 17:05, `f91acf7f+changes`) on a
> machine at its commit limit; an entry says so when a number depends on it.
> The tree changed while this file was written: commit 95f10537 landed,
> and `compiler/ast.fd`, `compiler.fd`, `parser.fd` and `typechecker.fd`
> are modified by another session; where that matters the entry says so.
> 100 goals, CN1 to CN100.
>
> Not in scope: the AI/ML stack (`aiml-roadmap.md`), new platforms
> (`target-roadmap.md`), features from other languages beyond the warts
> named here (`evolution-roadmap.md`), and any rewrite of history.
>
> The 1.0 gate. `release-roadmap.md`'s tracks A to N are the gate today
> (138 done, 3 partly, 0 open). The analysis of Nov 28 said that is not what
> a 1.0 promises. **Proposal, for the user to decide:** make sections A, B
> and E of this file part of the gate (CN1 to CN20, CN43 to CN56). C, D and
> G to J may land after 1.0. F changes the language: it must land before the
> stability promise freezes edition 2026, as edition 2027 (CN72).
>
> Markers: `[ ]` open, `[~]` partly done, `[x]` done. Sizes are judgments,
> not measurements: S days, M weeks, L months. Each goal says what checks
> it, and which goal of another roadmap it finishes or depends on.
>
> Words used in every entry:
> - **The three backends**: `run`, `ccompile` and `emit`, through
>   `python scripts/verify/expect.py --fid <fid> --backends run,ccompile,emit
>   <test>`; `nat` is `emit --nat`, the machine layer on Windows.
> - **Quiet machine**: no other build or test running. AGENTS.md: a number
>   taken while another session compiles is not a result.
> - **Release compiler**: the binary `RELEASE=1 ./scripts/bootstrap.sh`
>   makes, which `scripts/release-fresh.sh` accepts.
> - **Done means proved** ([goal-workflow.md](../reference/goal-workflow.md) rule 4): a dated note in the
>   entry with the numbers and the binary that gave them.

## The state it starts from (Nov 28)

| Weakness | Where | State on Nov 28 |
|---|---|---|
| Bootstrap from the published seed | `scripts/stage0.sha256`, the `stage0` release | The pinned stage 0 stops at `dump-c` on `compiler/typechecker.fd:19789` ("no method 'len' on struct 'LinearVarStack'"); every CI build dies there, 10 s in |
| CI | `.github/workflows/` (14 workflows) | On e1115799 six workflows failed and three had no result; only the `rust` job passes; no green `ci.yml` or `tier1.yml` since Nov 21; the runs on 95f10537 had no result when this was written |
| Release | the six documents of 95f10537, the `v0.8.7-unstable` release | The documents say a fixpoint-checked 3-stage build; the release is a draft with one `SHA256SUMS.txt` and its Release workflow run was cancelled; on the dev machine `release/fid.exe` is still the Nov 27 build, which `release-fresh.sh` calls stale |
| Suite | `tests/bootstrap` (2,433 programs) | Completed on `run` only (1,897 of 1,983, Nov 25); the C lane never completed; not rerun on the v0.8.7 compiler |
| Native backends | `tests/conformance`, miscompile log | 1,618 of 1,618 on `run`. Stale when written, corrected Dec 5: CF33 to CF36 were fixed by CN18 on Dec 1-3 and re-verified on Dec 5 (a closure capturing a `str` prints it, capture-by-reference exits 0, `main` without `return` exits 0, `comptime if` in a generic prints both branches); every wrong-code row of the miscompile log is fixed except D20 (`i128`, a redesign — rejected with E020 since FC28, so a controlled rejection, not a miscompile). Left for CN12: a full native conformance sweep green in CI |
| Speed of generated code | `docs/benchmarks.md`, Nov 28 | fib(40) 2x Rust; n-body and spectral-norm 3 to 9x; k-nucleotide 4 to 7x; pidigits 11 to 18x |
| Compile speed | CS1, CS4, CS6, BM6 | hello `emit` 0.93 to 0.96 s (target 0.5), `check` 0.33 to 0.40 s; self `dump-c` 43.5 s; a one-line edit about 700 ms; the 1M-line build never completed |
| Type checker | `compiler/typechecker.fd` | `T::Item`, `dyn T`, a type parameter and `_` are compatible with everything; narrowing is checked in `main` only; effect names are not validated; a capability is decided by the callee's name |
| Accepted and ignored | `compiler/parser.fd`, `compiler/lower.fd` | `yield`, `ensure`, `#[…]`, `@test`, `@bounded`, `@cpu_local`, `move`, `where`, `use m { a, b }`, a `do` no handler covers |
| Warts | `docs/reference/reference.md` | precedence of `&`, `|`, `<<` against `==`; `[1.5, 2.5]` is an error; `v[i][j] = x` is a parse error; `str` has no methods; no slices, `char` or `usize` |
| Runtime | `compiler/pe_ir_stubs.fd:4066`, reference §8.2 | a panic prints raw addresses natively and always ends the program; `select` polls once; an `async fn` with a reference runs on the caller's stack |
| Developer experience | `compiler/compiler.fd`, `compiler/main.fd`, fid-lang.org | `fid run` prints 20 trace lines to stderr, no quiet switch; the playground runs `fidesc`; positioning.md's tables contradict its own header |
| Interpreter | `compiler/interp.fd:368` | 127 MB of simulated memory; 300,000 loop iterations in 1.8 to 2.0 s; crypto programs run out of memory |
| Ecosystem | GitHub, `pledgeandgrow/pacts` | 35 stars, 0 forks, one package, 1 to 6 downloads per prerelease |

## Which goals close which weakness

| Weakness of the analysis | Closed by |
|---|---|
| The published stage 0 cannot build the source; CI red everywhere | CN1, CN2, CN3, CN41, CN89 |
| v0.8.7 a draft with no binary; the fixpoint build not on the dev machine; binaries nobody can tell apart | CN5, CN6, CN9, CN85 |
| The suite completed on one backend only; nothing confirmed on Linux or a Mac | CN4, CN13, CN14, CN15, CN90 |
| Native backends wrong on closures and more; miscompile log open | CN11, CN12, CN16, CN18, CN19, CN20 |
| Generated code slower than Rust | CN21 to CN32 |
| Compile speed and memory | CN33 to CN42 |
| Safety pragmatic, not proven | CN43 to CN52, CN55, CN56 |
| Leaks and region memory | CN53, CN54 |
| Dead constructs | CN49, CN50, CN51, CN68, CN69, CN79 |
| Warts: precedence, arrays, index assignment, `str`, patterns | CN57 to CN67 |
| Large surface | CN71, CN72 |
| Noisy `fid run`; raw panic traces; `select` polls once | CN70, CN73, CN81 |
| Panics end the program; silent `async`; spawn restrictions | CN74, CN75, CN76 |
| Docs uneven; the playground runs the old compiler | CN83, CN84, CN86, CN87 |
| Standard library and interpreter | CN91 to CN95 |
| Ecosystem | CN96 to CN99 |
| The whole list, measured again | CN100 |
| Repository and script hygiene, found while grounding the goals | CN7, CN8, CN10, CN17, CN77, CN78, CN80, CN82, CN88 |

## Costs that come on top of every goal

- **The test cycle.** A build of the compiler is 15 to 30 minutes with the
  machine shared (AGENTS.md). A goal that touches `compiler/*.fd` (E, F,
  G, CN17, CN81) costs a build per iteration.
- **The commit limit is the wall on the dev machine.** 44 of 48 GB were
  taken on Nov 27; `SPLIT_OPT=-O1 JOBS=1 ./scripts/build-selfhost.sh` builds
  every unit where -O2 does not fit.
- **Stage 0 pins the language, and the pin is broken.** Until CN1 lands no
  change to `compiler/*.fd` is checked by CI, and every proof in this file
  is by hand.
- **Another session edits the tree.** [goal-workflow.md](../reference/goal-workflow.md) rule 2: run
  `git status --porcelain -- <file>` before touching a file. While this
  file was written on Nov 28, another session committed seven documents
  (95f10537) and modified four files of `compiler/`.
- **A number needs a quiet machine.** On Nov 28 process start-up alone
  measured about 200 ms on the loaded machine; the fib and interpreter
  numbers of this file carry that.
- **The suite takes hours.** The Windows interpreter lane ran 2 h 40 min in
  CI before it failed.
- **A language change needs a compiler that knows it first.** Section F
  waits for a stage 0 pinned after CN1, and then for one that has each new
  form.

## A. Truth first: bootstrap, CI, release (CN1–CN10)

Proof at the end: one commit on which every workflow is green, built from
the published stage 0, with a release whose notes, its binary and the
documents agree.

- [>] CN1. A stage 0 that builds the current source, on every host (M). → moved to end-roadmap.md (partly done), Dec 4 2026.

- [>] CN3. Every workflow green on one commit (M). → moved to end-roadmap.md (open; continuing obligation), Dec 4 2026.

- [>] CN4. The suite completes on every lane, with the release compiler (L). → moved to end-roadmap.md (open), Dec 4 2026.

- [>] CN5. A release says only what its artifacts show (S). → moved to end-roadmap.md (partly done), Dec 4 2026.

- [>] CN7. The bootstrap from fidesc works, or is not offered (M). → moved to end-roadmap.md (open), Dec 4 2026.

- [>] CN8. Signed, checkable downloads (M). → merged into ST10 (end-roadmap.md), Dec 4 2026; its text is kept there.

- [>] CN9. A clean clone builds `fid` with one command, in CI (M). → moved to end-roadmap.md (partly done), Dec 4 2026.

## B. Test truth: conformance, platforms, oracles (CN11–CN20)

Proof at the end: the same programs pass on every backend in CI, a Linux
run and a Mac run are recorded, and no row of the miscompile log is open.

- [>] CN11. Conformance on every backend, in CI (M). → moved to llvm-roadmap.md (partly done), Dec 4 2026.

- [>] CN13. Linux runs, not only builds (M). → moved to target-roadmap.md (open), Dec 4 2026.

- [>] CN14. macOS confirmed (M). → moved to target-roadmap.md (open), Dec 4 2026.

- [>] CN15. Real hardware (M). → moved to target-roadmap.md (open), Dec 4 2026.

- [>] CN16. The backends agree on every program of the suite (M). → moved to llvm-roadmap.md (open), Dec 4 2026.

- [>] CN18. The miscompile log has no open row (M). → moved to llvm-roadmap.md (partly done), Dec 4 2026.

- [>] CN20. Twenty-four hours of fuzzing, nothing found (M). → moved to llvm-roadmap.md (open), Dec 4 2026.

## C. Generated-code speed (CN21–CN32)

Proof at the end: benchmarks.md has a quiet-machine table, taken with a
release compiler, in which Fides native is within the ratios named below
of Rust on every program, with spreads under 10%.

- [>] CN21. A quiet-machine scoreboard, kept current (S). → moved to end-roadmap.md (open), Dec 4 2026.

- [>] CN22. Calls: fib(40) native within 1.25x of Rust (M). → moved to optimisation-roadmap.md (partly done), Dec 4 2026.

- [>] CN23. Float loops: n-body and spectral-norm within 1.5x (M). → moved to optimisation-roadmap.md (partly done), Dec 4 2026.

- [>] CN24. `Vec` index loops and checked arithmetic: within 1.5x (M). → moved to optimisation-roadmap.md (partly done), Dec 4 2026.

- [>] CN25. `HashMap<i64, i64>`: k-nucleotide within 2x (M). → moved to optimisation-roadmap.md (partly done), Dec 4 2026.

- [>] CN26. Big integers: pidigits within 3x (M). → moved to optimisation-roadmap.md (partly done), Dec 4 2026.

- [>] CN27. Sorting within 2x (M). → moved to optimisation-roadmap.md (partly done), Dec 4 2026.

- [>] CN28. File reading within 2x (M). → moved to optimisation-roadmap.md (partly done), Dec 4 2026.

- [>] CN29. String building within 2x (M). → moved to optimisation-roadmap.md (partly done), Dec 4 2026.

- [>] CN30. Windows `emit` as fast as through C, or replaced (L). → moved to optimisation-roadmap.md (partly done), Dec 4 2026.

- [>] CN31. The passes that remove the most overhead are on by default (M). → moved to optimisation-roadmap.md (partly done), Dec 4 2026.

- [>] CN32. Profile-guided builds pay, measured (M). → moved to optimisation-roadmap.md (partly done), Dec 4 2026.

## D. Compile speed and memory (CN33–CN42)

Proof at the end: hello emits in under 0.5 s cold, a 100k-line project
checks in under 3 s and builds in under 30 s, a one-line change costs a
quarter of a clean build, and the compile-speed benchmark runs in CI.

- [>] CN33. Hello `emit` under 0.5 s (M). Finishes D9, CS1, SP3. → merged into D9 (release-roadmap.md), Dec 4 2026; its text is kept there.

- [>] CN35. The compile-speed benchmark at 10k, 100k and 1M lines (M). → merged into CS3 (competitive-roadmap.md), Dec 4 2026; its text is kept there.

- [>] CN36. A one-line change costs a quarter of a clean build (M). → merged into CS6 (competitive-roadmap.md), Dec 4 2026; its text is kept there.

- [>] CN37. The compiler builds itself in 20 s to C, 2 min natively (L). → moved to llvm-roadmap.md (partly done), Dec 4 2026.

- [>] CN38. Smaller generated C and through-C binaries (M). → moved to optimisation-roadmap.md (partly done), Dec 4 2026.

- [>] CN39. Compile memory is measured and bounded (M). → moved to llvm-roadmap.md (partly done), Dec 4 2026.

- [>] CN41. Stage 1 fits the CI runner (M). → moved to llvm-roadmap.md (open), Dec 4 2026.

- [>] CN42. Diagnostics after an edit in under 200 ms at 100k lines (M). → moved to llvm-roadmap.md (partly done), Dec 4 2026.

## E. Type soundness and the safety model (CN43–CN56)

Proof at the end: the reference no longer lists a rule that accepts
anything, every rule has a rejected test on every backend, and `fid
qualify` can say QUALIFIED for a program that meets every rule.

- [>] CN48. Capability grants follow calls (M). → moved to compiler-roadmap.md (partly done), Dec 4 2026.

- [>] CN51. Nothing is accepted and ignored (M). → moved to compiler-roadmap.md (partly done), Dec 4 2026.

- [>] CN52. Threads share only what is `@send`; locks are typed (M). → moved to compiler-roadmap.md (open), Dec 4 2026.

- [>] CN53. Memory is not used after its region ends (M). → merged into LF21 (llvm-roadmap.md), Dec 4 2026; its text is kept there.

- [>] CN54. What leaks today is freed, and the leak gate covers it (M). → moved to compiler-roadmap.md (open), Dec 4 2026.

- [>] CN55. The `unsafe` rules hold in the standard library too (M). → moved to compiler-roadmap.md (partly done), Dec 4 2026.

## F. The language surface: warts, dead constructs, size (CN57–CN72)

A change that alters the meaning of a 2026 program goes into edition 2027
(ST3 is done: `#[edition(N)]`), and `fid fix` rewrites what is mechanical
(CN72). A new form can enter the compiler's own source only after a stage
0 that knows it is pinned.

Proof at the end: reference §15 is empty, the parser accepts nothing that
it ignores, and a program written the obvious way parses the way C, Rust,
Go and Zig programmers expect.

- [>] CN57. Operator precedence as everywhere else, in edition 2027 (M). → moved to evolution-roadmap.md (open), Dec 4 2026.

- [>] CN65. Slices (L). Finishes EV12. → merged into EV12 (evolution-roadmap.md), Dec 4 2026; its text is kept there.

- [>] CN71. Every keyword earns its place (M). → moved to evolution-roadmap.md (open), Dec 4 2026.

- [>] CN72. `fid fix` carries a 2026 program to 2027 (M). → moved to evolution-roadmap.md (open), Dec 4 2026.

## G. Runtime behaviour: panics, tasks, errors (CN73–CN80)

Proof at the end: a panic names its place on every backend, a failing
task is reported to whoever awaits it, and no construct makes a function
run somewhere else without the source saying so.

- [>] CN74. A task that panics is an error at its `await` (L). → moved to evolution-roadmap.md (open), Dec 4 2026.

## H. Developer experience (CN81–CN90)

Proof at the end: `fid run hello.fd` prints its output and nothing else;
every document is checked against the compiler by a script; the
playground runs the compiler people install.

- [>] CN82. From zero to a passing test in under a minute (S). → moved to compiler-roadmap.md (partly done), Dec 4 2026.

- [>] CN84. positioning.md and the feature tables say what is true (M). → moved to end-roadmap.md (open), Dec 4 2026.

- [>] CN86. Every example in the documentation runs (M). Part of SL19. → merged into SL19 (end-roadmap.md), Dec 4 2026; its text is kept there.

- [>] CN87. The playground runs `fid` (M). → moved to compiler-roadmap.md (open), Dec 4 2026.

- [>] CN88. Debugging native builds with the standard tools (M). → moved to llvm-roadmap.md (open), Dec 4 2026.

- [>] CN89. The formatter and the linter are clean on the tree (M). → moved to compiler-roadmap.md (open), Dec 4 2026.

## I. Standard library and interpreter (CN91–CN95)

Proof at the end: every standard-library module's tests run on every
backend, `fid run` runs every suite program, and the containers hold every
element type.

      Dec 1: implemented. `scripts/suite-all.sh` still writes
      `report.md`/`report.txt` through scripts/verify/suite-all-report.py
      and now also copies every FAIL/BUILD test's expected/actual output,
      stderr, exit-code files and available build logs into
      `build/suite-all/failures/<lane>/`. `.github/workflows/suite-all.yml`
      puts the report in the job summary and uploads the report plus that
      failures directory. `fidesc test` writes
      `build/fidesc-test-summary.txt` (src/main.rs; `cargo check` passes),
      and verify-weekly copies the normal/expected-fail summaries into the
      uploaded suite-fid artifact and the GitHub job summary. Shell syntax
      and workflow YAML parse checks pass.
 A synthetic COMPARE_ONLY=1 failing lane also verified the artifact path itself: suite-all exited 1, copied hello.expected/actual/rc/stderr files under build/cn90-fail/failures/c_x86_64-windows/, and report.md grouped the failure under "output differs from the interpreter's".

- [>] CN91. Every standard-library module is tested on every backend (M). → moved to compiler-roadmap.md (open), Dec 4 2026.

- [>] CN92. `fid run` runs every suite program (M). Finishes BG229. → moved to compiler-roadmap.md (open), Dec 4 2026.

- [>] CN93. The interpreter is ten times faster (L). → moved to compiler-roadmap.md (open), Dec 4 2026.

## J. Ecosystem and the proof that the weaknesses are gone (CN96–CN100)

Proof at the end: ten packages, five examples that run end to end, a
contributor who is not the author, and `scripts/cons-check.sh` printing
zero open lines.

- [>] CN96. Ten packages that are not the author's demos (M). → merged into AD14 (end-roadmap.md), Dec 4 2026; its text is kept there.

- [>] CN97. Five examples a newcomer can read and run end to end (M). → moved to end-roadmap.md (open), Dec 4 2026.

- [>] CN98. A launch that can be checked (M). Part of AD12. → merged into AD12 (end-roadmap.md), Dec 4 2026; its text is kept there.

- [>] CN99. A contributor who is not the author gets a patch merged (M). → moved to end-roadmap.md (open), Dec 4 2026.

- [>] CN100. The weaknesses are measured gone (S). → moved to end-roadmap.md (open), Dec 4 2026.

## Order

1. CN1 and CN2 first. Until the published stage 0 builds the tree, CI
   tests nothing and every other proof in this file is by hand.
2. CN3 to CN6 and CN17: one green run on one commit, the suite's lanes
   started (CN4), a release that is true.
3. CN12 before any other language work: four conformance programs are
   wrong natively today, three of them closures.
4. E, CN43 to CN56: the rules the language is sold on, made true and
   checked. They change which programs are accepted, so they land before
   the surface changes.
5. F with CN72 as its first goal, in edition 2027, after a stage 0 that
   knows each form is pinned.
6. C and D with CN21 first: nothing else in them can be proved without a
   quiet scoreboard.
7. G, H and I as their base exists. CN81 is small and can go first.
8. J last; CN100 as soon as CN3 is done, so that the list measures
   itself.

Goals of other roadmaps these depend on: A4, A11, D9 (release); PL2, PL3,
PL7, BM5 to BM10, CS1 to CS8, LG3, LG4, TL3, TL5, VF3 to VF10, VF12, VF19
(competitive); SP3, SP8, SP12, MI5, MI14, MI17, RL11, RL18 (llvm); ST10,
BM9, SL19, VF16, N9 and real hardware (end); EV0, EV3, EV4, EV5, EV12,
EV25 (evolution); BG183, BG203, BG204, BG228, BG229, BG230, BG235, BG241,
BG243 to BG245, BG256, BG359, BG366, BG369, BG384, BG431, BG484, BG485
(bugs); AD12, AD14, J9 (end).

Count on Nov 28 2026: 100 goals, CN1 to CN100, all open.

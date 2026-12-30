# Closed roadmaps

> Merged Dec 29, 2026 (docs consolidation): the six closed roadmap files —
> `cons-roadmap.md`, `competitive-roadmap.md`, `complaint-roadmap.md`,
> `inc-roadmap.md`, `release-roadmap.md` and `bugs-roadmap.md` — are now one
> file with one section each, content unchanged. They hold only `[>]`
> pointers to the subject files where each goal lives now; finished goals
> stay in `done/<file>`. `scripts/roadmap-check.py` resolves a pointer that
> still names an old file through this file and that file's `done/` archive.
> New goals go to the subject files listed in [roadmap.md](roadmap.md);
> new bugs go to compiler-roadmap.md with a BG ID.

## Cons Roadmap — Remove Every Weakness the Nov 28 Analysis Found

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

### The state it starts from (Nov 28)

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

### Which goals close which weakness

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

### Costs that come on top of every goal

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

### A. Truth first: bootstrap, CI, release (CN1–CN10)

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

### B. Test truth: conformance, platforms, oracles (CN11–CN20)

Proof at the end: the same programs pass on every backend in CI, a Linux
run and a Mac run are recorded, and no row of the miscompile log is open.

- [>] CN11. Conformance on every backend, in CI (M). → moved to llvm-roadmap.md (partly done), Dec 4 2026.

- [>] CN13. Linux runs, not only builds (M). → moved to target-roadmap.md (open), Dec 4 2026.

- [>] CN14. macOS confirmed (M). → moved to target-roadmap.md (open), Dec 4 2026.

- [>] CN15. Real hardware (M). → moved to target-roadmap.md (open), Dec 4 2026.

- [>] CN16. The backends agree on every program of the suite (M). → moved to llvm-roadmap.md (open), Dec 4 2026.

- [>] CN18. The miscompile log has no open row (M). → moved to llvm-roadmap.md (partly done), Dec 4 2026.

- [>] CN20. Twenty-four hours of fuzzing, nothing found (M). → moved to llvm-roadmap.md (open), Dec 4 2026.

### C. Generated-code speed (CN21–CN32)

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

### D. Compile speed and memory (CN33–CN42)

Proof at the end: hello emits in under 0.5 s cold, a 100k-line project
checks in under 3 s and builds in under 30 s, a one-line change costs a
quarter of a clean build, and the compile-speed benchmark runs in CI.

- [>] CN33. Hello `emit` under 0.5 s (M). Finishes D9, CS1, SP3. → merged into D9 (end-roadmap.md), Dec 4 2026; its text is kept there.

- [>] CN35. The compile-speed benchmark at 10k, 100k and 1M lines (M). → merged into CS3 (llvm-roadmap.md), Dec 4 2026; its text is kept there.

- [>] CN36. A one-line change costs a quarter of a clean build (M). → merged into CS6 (llvm-roadmap.md), Dec 4 2026; its text is kept there.

- [>] CN37. The compiler builds itself in 20 s to C, 2 min natively (L). → moved to llvm-roadmap.md (partly done), Dec 4 2026.

- [>] CN38. Smaller generated C and through-C binaries (M). → moved to optimisation-roadmap.md (partly done), Dec 4 2026.

- [>] CN39. Compile memory is measured and bounded (M). → moved to llvm-roadmap.md (partly done), Dec 4 2026.

- [>] CN41. Stage 1 fits the CI runner (M). → moved to llvm-roadmap.md (open), Dec 4 2026.

- [>] CN42. Diagnostics after an edit in under 200 ms at 100k lines (M). → moved to llvm-roadmap.md (partly done), Dec 4 2026.

### E. Type soundness and the safety model (CN43–CN56)

Proof at the end: the reference no longer lists a rule that accepts
anything, every rule has a rejected test on every backend, and `fid
qualify` can say QUALIFIED for a program that meets every rule.

- [>] CN48. Capability grants follow calls (M). → moved to compiler-roadmap.md (partly done), Dec 4 2026.

- [>] CN51. Nothing is accepted and ignored (M). → moved to compiler-roadmap.md (partly done), Dec 4 2026.

- [>] CN52. Threads share only what is `@send`; locks are typed (M). → moved to compiler-roadmap.md (open), Dec 4 2026.

- [>] CN53. Memory is not used after its region ends (M). → merged into LF21 (llvm-roadmap.md), Dec 4 2026; its text is kept there.

- [>] CN54. What leaks today is freed, and the leak gate covers it (M). → moved to compiler-roadmap.md (open), Dec 4 2026.

- [>] CN55. The `unsafe` rules hold in the standard library too (M). → moved to compiler-roadmap.md (partly done), Dec 4 2026.

### F. The language surface: warts, dead constructs, size (CN57–CN72)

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

### G. Runtime behaviour: panics, tasks, errors (CN73–CN80)

Proof at the end: a panic names its place on every backend, a failing
task is reported to whoever awaits it, and no construct makes a function
run somewhere else without the source saying so.

- [>] CN74. A task that panics is an error at its `await` (L). → moved to evolution-roadmap.md (open), Dec 4 2026.

### H. Developer experience (CN81–CN90)

Proof at the end: `fid run hello.fd` prints its output and nothing else;
every document is checked against the compiler by a script; the
playground runs the compiler people install.

- [>] CN82. From zero to a passing test in under a minute (S). → moved to compiler-roadmap.md (partly done), Dec 4 2026.

- [>] CN84. positioning.md and the feature tables say what is true (M). → moved to end-roadmap.md (open), Dec 4 2026.

- [>] CN86. Every example in the documentation runs (M). Part of SL19. → merged into SL19 (end-roadmap.md), Dec 4 2026; its text is kept there.

- [>] CN87. The playground runs `fid` (M). → moved to compiler-roadmap.md (open), Dec 4 2026.

- [>] CN88. Debugging native builds with the standard tools (M). → moved to llvm-roadmap.md (open), Dec 4 2026.

- [>] CN89. The formatter and the linter are clean on the tree (M). → moved to compiler-roadmap.md (open), Dec 4 2026.

### I. Standard library and interpreter (CN91–CN95)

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

### J. Ecosystem and the proof that the weaknesses are gone (CN96–CN100)

Proof at the end: ten packages, five examples that run end to end, a
contributor who is not the author, and `scripts/cons-check.sh` printing
zero open lines.

- [>] CN96. Ten packages that are not the author's demos (M). → merged into AD14 (end-roadmap.md), Dec 4 2026; its text is kept there.

- [>] CN97. Five examples a newcomer can read and run end to end (M). → moved to end-roadmap.md (open), Dec 4 2026.

- [>] CN98. A launch that can be checked (M). Part of AD12. → merged into AD12 (end-roadmap.md), Dec 4 2026; its text is kept there.

- [>] CN99. A contributor who is not the author gets a patch merged (M). → moved to end-roadmap.md (open), Dec 4 2026.

- [>] CN100. The weaknesses are measured gone (S). → moved to end-roadmap.md (open), Dec 4 2026.

### Order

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

## Competitive Roadmap

> Finished goals (117) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/competitive-roadmap.md](done/competitive-roadmap.md). The open and partly done ones moved too (below).

> Closed Dec 4 2026: no goals are added here. Its open and partly done goals
> moved, with their IDs and whole text, to their subject files; each `[>]` line
> says where. See [roadmap.md](roadmap.md).

> Goal: reach the maturity of Rust, Go, Zig and C++, and beat them on measured
> benchmarks where the language gives us a real advantage.
>
> Created: Nov 2, 2026. Update it in the same commit as the work.
> `[x]` done and verified, `[~]` partly done, `[ ]` not started. Sizes are effort,
> not dates: S = hours, M = days, L = weeks, XL = months.

This starts where the release section of this file stops. That roadmap
makes every promise of 1.0.0 true. This one asks a harder question: why would
someone choose Fides over a language with fifteen years of production use?
Goals already in the release roadmap are named here, not repeated.
the complaint section of this file starts from the other side: what
developers complain about in the languages they use today.
[end-roadmap.md](end-roadmap.md) holds the final-gate goals moved out of the
roadmaps: do them at the very end, once the code stops moving.

### What maturity is

Maturity is not a feature. It is what remains after years of real programs have
failed in every way they can. We cannot compress the years, but we can make each
one count more, and we can replace part of the evidence they give.

| What rivals have | What it gives them | What replaces it here | Track |
|---|---|---|---|
| Billions of lines compiled | Compiler bugs found | Fuzzing, differential testing, proofs | VF |
| Years of optimizer work | Fast code | A real optimizer, aimed at what we can prove | OP |
| Production incidents | Runtime hardened | Soak tests, chaos tests, our own services | VF, AD |
| Thousands of libraries | Nothing to write | A deep stdlib, painless C interop | SL, LG |
| Users on every platform | Portability | Tiers we test, not tiers we claim | PL |
| Stability record | Trust | A promise, then keeping it | ST |
| Community | Answers, tools, people | Docs, a book, being easy to contribute to | AD |

**What cannot be shortcut:** being trusted takes years of not breaking people.
Only real users find some bugs. Nothing here makes that untrue.

### The scoreboard

Measured on Nov 2 (Windows x64, seconds, lower is better, best of 3, every
column in the same run). BM1 makes this a published, repeatable harness.

| Benchmark | Fides native | Fides via C | Rust | Zig | Go | C++ |
|---|---|---|---|---|---|---|
| fib(40) | 1.34 | 0.81 | 0.53 | not measured | not measured | not measured |
| Arithmetic loop, 2 billion | 7.59 | 3.53 | 5.36 | not measured | not measured | not measured |
| Sieve, 20M | 0.82 | 0.48 | 0.40 | not measured | not measured | not measured |
| HashMap, 1M strings | 1.04 | 0.80 | 1.12 | not measured | not measured | not measured |

What changed on Nov 2: through C, fib went from 3.0 s to 0.81 s (no
call-stack bookkeeping per call) and the sieve from 0.64 s to 0.48 s (`push`
inlines to a store); natively, from 1.63 s to 1.34 s on fib and 1.47 s to 1.04 s
on the map. The remaining fib gap is the overflow check: Rust's release mode
drops it, which lets LLVM turn one of the two recursive calls into a loop.

Compile speed: `fid` compiles itself (158,516 lines of Fides, 67 MB of C out) in
74 s on Nov 9 when built at -O2 (229 s at -O0), about 2,100 lines a second;
about 133 s on Nov 6; `fidesc` (Rust) does it in about 21 s. Go and Zig
compile on the order of 100,000 lines a second or more, so this is the widest gap
on the board: CS1–CS7.

Also measured: an HTTP server of 285 KB with no runtime dependency, 28,000
requests/s on one thread with the client on the same machine, 5.2 MB after 160,000
requests in scoped mode. No rival has been measured on these yet.

**Where we aim to win, tie, and hold our ground:**

| Area | Aim | Why it is credible |
|---|---|---|
| Compile speed | Beat Rust and C++ clearly, match Go | No LLVM, whole design is ours |
| Binary size | Beat Go and Rust | No runtime, unused code left out |
| Build setup | Beat all four | One file, no linker, no C toolchain |
| Startup and memory | Beat Go, match Rust | No GC, no runtime to start |
| Runtime speed | Beat Go, within 5% of Rust, Zig and C++ | Needs track OP in full |
| Safety-checked speed | Beat Rust in safe code | Effects and linearity prove more; see OP |
| Peak optimization on hand-tuned C++ | Do not expect to win | LLVM and GCC hold decades of work |

A benchmark only counts if it is published with its code, compiler versions and
flags, and if each rival is written the way a good programmer of that language
would write it.

### Track BM — Measure honestly

Nothing below means anything until this exists.

- [>] BM5. Service benchmarks in the TechEmpower style: plaintext, JSON, database, → moved to end-roadmap.md (partly done), Dec 4 2026.
- [>] BM6. Compile-speed benchmarks: hello world, 10k, 100k and 1M lines, clean and → moved to end-roadmap.md (partly done), Dec 4 2026.
- [>] BM8. Runs on Windows and Linux, on a quiet machine, several runs, with spread → moved to end-roadmap.md (partly done), Dec 4 2026.
- [>] BM9. CI fails on a slowdown over 5%, per benchmark (release D7, tighter) (M).: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

- [>] BM10. A public page of results over time, losses included (M).: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

**Classic passes**

- [>] OP15. Block layout for hot paths, using likely branches (M). Native: no jump to → moved to optimisation-roadmap.md (partly done), Dec 4 2026.

**Back end**

**Vectorization**

**Where Fides can beat them: what the language proves**

**Acceptance:** native within 5% of Rust on BM3 and BM4; ahead of Go; the
overhead of safety checks under 2% where Rust's is measured higher. The
rules of the game are `docs/reference/safety-rules.md`: a check may
disappear only through a proved language fact, never by erasing it.

### Track RT — Runtime and data layout

Some of the largest costs are in how data is laid out, not in the optimizer.

"Nov 21 (P2 fix)" one (the C runtime's):

      Nov 21 (P2 fix, in the tree Nov 22, native runtime): the native allocator (stdlib/linux_runtime/base.fd:
      Linux x86-64/AArch64/RISC-V, --nat Windows, macOS, WASI) gives each
      thread a heap of its own ("Per-thread heaps"): free lists, the chunk
      it bumps blocks from, a span cache, in pages of their own, reached
      through the thread's block (word 88, read from the thread pointer at
      each call, so a task that resumes on another thread uses that
      thread's heap; before a second thread starts there is one heap and
      the thread pointer is not read). p_malloc and p_free of class blocks
      take no lock and no atomic; the heap lock is left to what threads
      share: the chunk table (a new chunk, a trim), the pool, --leaks'
      list, the memory profile; FID_MEM_LIMIT's count has a lock of its
      own (pe_lim_take_mt). A block freed by a thread that did not make it
      goes on the freeing thread's lists, as in the C runtime and pe_ir. A
      chunk's table entry says whether a thread still bumps from it; a trim
      unmaps a chunk no thread bumps from whose every handed-out byte is on
      the trimming thread's lists (then no block of it is in use or on
      another list). A thread that ends (pe_heap_thread_end: conc.fd
      pe_thread_main on Linux, win.fd / darwin.fd after their thread's last
      free) unmaps its cached spans, cuts the rest of its chunk into its
      lists, unmaps its empty chunks and gives its lists to a pool; a
      thread whose list of a class is empty takes the pool's list of that
      class (only that class: the main thread joining does not take the
      workers' blocks), a trim takes them all. Large blocks (over 1 MB)
      have the C runtime's span cache, same rules: per thread, at most 16
      spans of 8 MB each and 64 MB in all, kept only while the thread made
      8 large allocations within a second, unmapped after 250 ms unused
      (at the next large block or trim) or at the thread's end,
      FID_SPAN_CACHE=0 off; a cached span's header reads freed, so a
      second free of its block panics "Double free" (before: an invalid
      access on the unmapped pages). pe_zero stores four words a turn
      through pointers, not a pe_st call per word (a reused span is
      zeroed in the bytes asked for). Fixed on the way: a thread going past
      FID_MEM_LIMIT on --nat Windows hung (its report allocates and the
      allocation waited for the heap lock its own thread held); now the
      report runs outside the lock, one thread reports, exit 125.
      bench/alloc/fides (team B's programs), before (team B's base.fd) and
      after interleaved, median of 3, ms, on a machine loaded by other
      builds (Linux: timed inside WSL 2):
        program   --nat Windows        x86_64-linux (WSL)
                  before   after       before   after
        small      1336     1292        1222     1017
        churn      1821     2003        1343     1335   (nat: 1625-2981
                                                       after, 1706-2142
                                                       before: noise)
        sizes      7415     4024        8432     5336
        threads    3269      862        3744      490
        large      5694     3748       25432    10641
      Tests (every one also with team B's base.fd, same output and exit
      code unless said): on --nat Windows and x86_64-linux the allocator
      tests test_alloc, test_allocator, test_alloc_reuse_zero,
      test_alloc_threads_stress, test_mem_return, test_alloc_zero_paths
      (team B), test_mem_return_reuse (team C) and two new ones:
      test_alloc_thread_heaps (blocks made on four threads freed on four
      others and reused zeroed; sixteen threads of 32 MB one after another
      reuse the memory, 8 -> 7 MB resident on Linux, 13 -> 10 on Windows;
      four threads of 40 large blocks each through the span cache, zeroed
      and intact) and test_span_double_free (exit 1, "Panic: Double
      free"); test_threads, test_spawn_{deep_copy,detached,mutate_both,
      scope,vec_copy}, test_channel, test_channels_select, test_tasks,
      test_tasks_10k, test_collections, test_collections_btree,
      test_hashmap, test_hashmap_int_keys, test_json, test_json2; the 11
      tests/leaks programs match their .expected output, with --leaks the
      same leak reports as before (4 freed every block, 7 report the same
      blocks with both runtimes: a lowering matter, not the allocator's);
      --checked-alloc on ownership, test_alloc_threads_stress,
      test_threads, test_tasks, test_alloc_thread_heaps (whose 16x32 MB
      line says "added up" with both runtimes: checked blocks are never
      reused); tests/limits/check-native.sh passes on nat and
      x86_64-linux; FID_MEM_LIMIT=2G / 40M (exit 125, one message),
      FID_MEM_RETURN=0 (test_mem_return's small blocks false, as
      documented) and FID_SPAN_CACHE=0 runs of four allocator tests. Under
      qemu-user (WSL) on aarch64-linux and riscv64-linux: the allocator
      tests, the two new ones, test_threads, test_tasks, test_channel,
      test_collections, test_hashmap, the same output as x86_64-linux.
      Left: macOS (darwin.fd's hook) and WASI not run here; the native
      allocator still decommits a free block of 256 KB or more at its
      free (team B's delayed decommit is the C runtime's only); a remote
      free still lands on the freeing thread's lists in all three
      runtimes (no return to the owner).
      Nov 22 (landed; compiler built from the merged tree): the C and native
      allocator changes above are in; test_alloc_zero_paths,
      test_alloc_thread_heaps and test_alloc_reuse_zero pass on ccompile and
      pe_ir emit. Not mimalloc parity: the next batch is allocation without
      zeroing where every byte is written anyway (p_malloc_uninit), a
      mimalloc-style fast path and frees returned to their owner thread. The
      machine layer (--nat, Linux targets) is not checked in the merged tree:
      main's nat_ir miscompiles test_hashmap, test_json and test_mem_return
      there with main's own runtime too (known-bugs 2g.115). With these
      changes test_threads also hangs on --nat; it passes with
      FID_NAT_OFF=frameslots.
      Nov 22: marked done. The allocator batch is in (1fee238):
      p_malloc_uninit (core-only, E079 elsewhere) for the producers that
      write every byte (strings, Vec growth), a table-driven inline fast path
      in the C and native runtimes (the M:N heap read through the thread
      pointer, replacing P_MN_NOINLINE), and frees returned to their owner
      thread (an atomic remote-free list per heap; abandoned heaps adopted).
      Team numbers (loaded machine, ms, median of 5-7): C runtime small 271 /
      uninit 148 vs mi_malloc 147, churn 192 / 120 vs 126, threads 127 / 53
      vs 89, sizes_uninit 212 vs 267; native x86_64-linux small 796 -> 582,
      churn 1269 -> 744 (mi 144, 126). Still true: zeroed allocation is
      1.4-1.8x mi_malloc on small/churn/threads and sizes/large 4-6x (Fides
      memory reads as zero); the native runtime gets no iropt. The merged
      tree was only built and run on hello and test_alloc (C, pe_ir): the
      batch's tests, the leak gate and the benchmarks were not rerun on it.

**Acceptance:** binary-trees and k-nucleotide ahead of Go; 1M idle connections on
one machine; 100,000 requests/s on one core.

### Track CS — Compile speed

This is the race we can win outright, since no rival's speed comes for free.

- [>] CS1. `emit` of hello world under 0.5 s (release D9), then under 0.1 s (L). → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] CS3. Borrow checking linear in program size (release D8) (M). On the → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] CS4. Self-compile under 60 s (release), then under 10 s (L). Nov 9: 74 s → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] CS5. Parallel front end and code generation on all cores (L). → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] CS6. Incremental native builds per function, under 100 ms for a one-line → moved to llvm-roadmap.md (partly done), Dec 4 2026.
### Track VF — Verification, in place of years

This track is what replaces production years. It runs for as long as the
language lives.

**Finding compiler bugs**

- [>] VF1. A random program generator in the spirit of Csmith: all three backends → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF2. Random programs compared with an equivalent C program, built by Clang and → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF3. Coverage-guided fuzzing of the lexer, parser, typechecker and every → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF4. Run every optimizer pass on and off over the whole suite: output must not → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF5. Each optimization has a test that fails if the pass is wrong (M). → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF6. Translation validation: a checker proves each optimized function matches → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF7. Mutation testing of the compiler: a broken pass must fail a test (L). → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF8. Line and branch coverage of `compiler/*.fd` over 90%, reported in CI (L). → moved to llvm-roadmap.md (partly done), Dec 4 2026.

**Proving behaviour**

- [>] VF9. A written formal semantics of the core language (XL). → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF11. A proof of the memory-safety claim on a small core calculus (XL). → moved to llvm-roadmap.md (partly done), Dec 4 2026.

**Hardening the runtime**

- [>] VF14. AddressSanitizer, UBSan and ThreadSanitizer through the C path, in CI → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF16. Week-long soak tests of a service under load, with flat memory (release: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).
      Done Nov 29: the long run. `python scripts/fuzz/fuzz_parsers.py -n 50000
      --seed 1129` with the fid built from the tree (build/cn-surface/fid-
      cn2.exe), through C: 50,000 inputs (json, regex, http, csv, toml 5,556
      each; xml, url, uuid, tls 5,555 each), 0 distinct findings (build/cn-
      surface/vf15/run.log).

- [>] VF17. Chaos tests: dropped connections, full disks, out of memory, clock jumps → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF18. Sharded tests on thousands of task and thread interleavings (L). → moved to llvm-roadmap.md (partly done), Dec 4 2026.

**Learning from every bug**

**Acceptance:** a month of fuzzing on all cores finds no miscompile.

### Track LG — Language depth

Reach what Rust, Go, Zig and C++ programmers expect on day one.

- [>] LG3. Lifetimes the borrow checker can prove across functions, without → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] LG4. Traits: bounds checked, associated types, default methods, trait objects → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] LG16. C++ interop for the common cases (XL). → moved to compiler-roadmap.md (partly done), Dec 4 2026.

**Acceptance:** each feature in the comparison table has a conformance test.

### Track SL — Standard library depth

Go's lesson: a deep stdlib replaces a thousand packages. It suits our rule of
owning what we ship.

- [>] SL2. HTTP/3 and QUIC (XL). → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] SL6. JSON at simdjson-class speed (L). → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] SL17. Files, paths and processes complete on every platform (M). → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] SL18. Crypto through reviewed libraries, the set of release J5 (L). → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] SL19. Every public function documented with an example that runs in CI (L).: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

**Acceptance:** a real web service needs no package outside the stdlib.

### Track TL — Tooling

Go and Rust won developers with tools as much as with languages.

- [>] TL5. Debugger support with line tables on every platform (release N9) (L). → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] TL6. Cross-compilation out of the box: `fid build --target linux-arm64` from → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] TL10. Editor support beyond VS Code: Neovim, JetBrains, Zed (M). → moved to compiler-roadmap.md (partly done), Dec 4 2026.

**Acceptance:** a new user is productive within an hour, on any supported system.

### Track PL — Platforms

Every platform gets a tier, and a tier means CI, not a hope.

- [>] PL2. Tier 1: Windows x64, Linux x64, macOS ARM64, Linux ARM64 (release F4–F8) → moved to target-roadmap.md (partly done), Dec 4 2026.
- [>] PL3. Tier 2: Windows ARM64, macOS x64, FreeBSD, RISC-V (L). → moved to target-roadmap.md (partly done), Dec 4 2026.
- [>] PL4. WebAssembly with WASI (release F9) (L). → moved to target-roadmap.md (partly done), Dec 4 2026.
- [>] PL5. Freestanding and embedded: Cortex-M, RISC-V boards, with no OS (release G) → moved to target-roadmap.md (partly done), Dec 4 2026.
- [>] PL6. Android and iOS (XL). → moved to target-roadmap.md (partly done), Dec 4 2026.
- [>] PL7. Native backends for ELF and Mach-O, sharing one encoder (L). → moved to target-roadmap.md (partly done), Dec 4 2026.

**Acceptance:** Tier 1 passes the whole suite on each commit.

### Track ST — Stability and process

Trust is built by what we do not break.

- [>] ST4. A release every six weeks, on a date, whatever is ready (M).: moved to end-roadmap.md (Nov 22 — continuing obligation).

- [>] ST5. Long-term support releases with security fixes (M).: moved to end-roadmap.md (Nov 22 — continuing obligation).

- [>] ST6. Before each release, build every known public Fides project, as Rust's: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

- [>] ST10. Signed checksums for every download (S).: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

- [>] AD3. `fides-os` as a standing test of bare-metal work (release G4) (M). → moved to end-roadmap.md (partly done), Dec 4 2026.
- [>] AD4. Every internal tool that can be in Fides is (M). → moved to end-roadmap.md (partly done), Dec 4 2026.
- [>] AD5. A real production service of ours, with its incidents written up: moved to end-roadmap.md (Nov 21).

**Being reachable**

**Earning users**

- [>] AD12. A public launch once the beta gate is met: moved to end-roadmap.md (Nov 21).
- [>] AD13. Publish the benchmarks (BM10), and invite corrections (S).: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

- [>] AD14. Ten external projects built on Fides: moved to end-roadmap.md (Nov 21).
- [>] AD15. Ten contributors outside the core: moved to end-roadmap.md (Nov 21).
- [>] AD16. A first company running Fides in production: moved to end-roadmap.md (Nov 21).

**Acceptance:** real incidents from real users, handled in public.

### Order of work

1. **Release beta gate first.** No one can use what they cannot rely on.
2. **ST1, BM1–BM8.** Stop writing everything twice, and start measuring.
3. **VF1, VF3, VF14, VF20.** Before the optimizer grows, so new passes are checked
   from their first day.
4. **RT1, RT2, RT6, OP2, OP16, OP17.** Data layout and SSA: the largest gains, and
   the hardest to change later.
5. **OP5–OP19, CS1–CS4.** The speed most programs will feel.
6. **OP24–OP29, the proofs only we have.** Where we can beat them, not only match.
7. **AD1–AD5, ST2–ST10.** Run on it ourselves, and start the release rhythm.
8. **LG, SL, TL, PL in parallel,** led by what real use asks for.
9. **AD12 onward.** Launch, listen, repeat. This never ends.

### Set aside

These cost money and do not block anything above.

- [>] Paid security audits, toolchain certification, a bug bounty, a foundation,
      full-time staff, conferences: moved to end-roadmap.md (Nov 21).
- [>] Dedicated benchmark and fuzzing machines: moved to end-roadmap.md
      (Nov 22); provisioning requires funded, dedicated runners outside this
      code-only work.

## Complaint Roadmap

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

This sits beside the release section of this file (what 1.0.0 promises)
and the competitive section of this file (catching up with mature
languages). Those roadmaps ask what Fides lacks; this one asks what hurts
people elsewhere, and whether Fides can make it stop hurting. Goals that already
exist in the other two are named here, not repeated.

A complaint counts when it is common and lasting: it shows up year after year in
surveys (the Rust, Go, Stack Overflow and JetBrains developer surveys), issue
trackers and post-mortems, not as one person's taste.

### Priorities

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

### Track CB — Building and compiling

- [>] CB2. "I wait for the whole build to see one type error" (Rust, C++). → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] CB3. "Incremental builds are not incremental" (C++, Rust). A one-line → merged into CS6 (llvm-roadmap.md), Dec 4 2026; its text is kept there.
- [>] CB4. "CMake, Makefiles, build.rs: a second language just to build" (C, → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] CB5. "Cross-compiling needs a toolchain per target" (C, C++, Rust). → merged into TL6 (compiler-roadmap.md), Dec 4 2026; its text is kept there.

### Track CE — Errors and diagnostics

- [>] CE8. "A crash report without the values that caused it" (most). A panic → moved to compiler-roadmap.md (partly done), Dec 4 2026.

### Track CO — Observability and production

- [>] CO2. "Tracing needs code changes everywhere" (all). Spans for every → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] CO5. "Profiling production needs another tool" (most). `fid profile` → moved to compiler-roadmap.md (partly done), Dec 4 2026.

### Track CI — Interop and platforms

- [>] CI4. "Windows is a second-class platform" (many Unix-first languages). → moved to compiler-roadmap.md (partly done), Dec 4 2026.

### Summary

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

## Incremental Compilation Roadmap (self-hosted)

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

### Where it stands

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

### Phase A — Semantic-hash artifacts (dedupe, not skip)

Hash the *canonicalized* compiled artifact instead of source text, so
comment/format/reorder edits never invalidate, and identical outputs
share one artifact.

**Implemented Oct 30 (Rust side):** `canonicalize_c` + `ArtifactStore` in
`src/inc.rs`; wired into `ccompile` (`src/main.rs`). Findings vs. the
original plan are noted inline.

#### Corrections (Nov 1)

Renaming every identifier was unsound: two programs differing only in which
external C function they call got one artifact, so a build could reuse the
wrong binary. Only functions the unit defines are renamed now, and `// PLINK:`
lines stay. Stamps record the output's hash, the key includes `FID_HOME`, and
`fid emit` has stamps too.

### Phase B — Per-module compilation units (prerequisite for fine-grained)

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

#### Per-module acceptance

- [>] B8. Output equality verified → moved to compiler-roadmap.md (partly done), Dec 4 2026.

### Phase C — Effect-scoped invalidation (the novel part)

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

### Deferred (research, not roadmap)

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

### Notes

- Order matters: A before B before C. A is useful standalone; B is the
  structural change; C is only worth it once per-module units exist to
  be selectively invalidated.
- The `.fides-stamp` format is versioned (`fides-stamp 1`); A5 bumps it.
- Reference points: Bazel content-addressed actions (Phase A),
  rustc/salsa red-green edges (Phase C's dep-graph versioning, C3),
  Unison semantic content addressing (A1's canonical form idea).

## Release Roadmap

> Finished goals (138) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/release-roadmap.md](done/release-roadmap.md). The open and partly done ones moved too (below).

> Closed Dec 4 2026: no goals are added here. Its open and partly done goals
> moved, with their IDs and whole text, to their subject files; each `[>]` line
> says where. See [roadmap.md](roadmap.md).

> Goal: a public beta people can build real programs on, then a stable 1.0.0
> whose promises are all true and all tested. Every track below is part of 1.0.0,
> and all of it is work we can do ourselves. What needs a certifier or money is
> set aside, at the end.
>
> Created: Nov 1, 2026. Update it in the same commit as the work.
> `[x]` done and verified, `[~]` partly done (the note says what is left),
> `[ ]` not started. Sizes are effort, not dates: S = hours, M = days,
> L = weeks, XL = months.

### Where it stands (Nov 2, 2026)

**Works today (tested):** native Windows `.exe` files with no C compiler; the
self-hosted compiler reproduces itself byte for byte; one integer meaning on
the interpreter, C and native paths; sound incremental builds; a real
allocator; local `Vec`s and strings freed by the compiler, a `Vec` passed to
functions that keep nothing included; `@secret`; native threads; `async` that
really suspends; sockets on the native path; HTTP/1.1 and HTTPS, client and
server, 28,000 requests/s on one thread; TLS through Schannel and OpenSSL; C
callbacks and small structs by value; a stdlib with typed `Vec`s and a test for
every module; language support running inside VS Code.
Suite: interpreter 339/339, C 343/343, native 345/345, expected-fail 89/89.
The self-hosted compiler reproduces itself from its second generation on.

**Measured starting point** (Windows x64, seconds):

| Benchmark | fid native | fid via C -O2 | Rust -O | Target for 1.0 |
|---|---|---|---|---|
| fib(40) | 1.77 | 2.95 | 0.46 | ≤ 1.0 |
| Arithmetic loop, 2 billion | 14.0 | 3.51 | 3.89 | ≤ 5.0 |
| Sieve, 20M | 2.63 | 0.42 | 0.31 | ≤ 0.6 |
| HashMap, 1M strings | 1.65 | 0.78 | 1.09 | ≤ 1.0 |
| Peak memory, 30M temporary strings | 2.3 GB | 3.4 GB | 5 MB on 3M | ≤ 50 MB |

**Now** (Nov 2, same machine, best of 3, Rust re-measured in the same run):

| Benchmark | fid native | fid via C -O2 | Rust -O | Target for 1.0 |
|---|---|---|---|---|
| fib(40) | 1.34 | 0.81 | 0.53 | ≤ 1.0 |
| Arithmetic loop, 2 billion | 7.59 | 3.53 | 5.36 | ≤ 5.0 |
| Sieve, 20M | 0.82 | 0.48 | 0.40 | ≤ 0.6 |
| HashMap, 1M strings | 1.04 | 0.80 | 1.12 | ≤ 1.0 |
| Peak memory, 30M temporary strings | not re-measured | not re-measured | 5 MB on 3M | ≤ 50 MB |

Through C, three of four targets are met and two benchmarks beat Rust; fib is
left, where Rust's release mode drops the overflow check Fides keeps. Native
meets the sieve target and is behind on the others: release D6, D13.

Self-compile (`fid dump-c compiler/main.fd`, the compiler built through C):
112–137 s on Nov 2, down from 601 s; 21 s with `fidesc`. See D10, D11.

**Which gap is handled where:**

| Gap | Track |
|---|---|
| `use sqlite` and `use sdl` are untested through `emit` | E |
| A server's request strings stay allocated unless its handler promises to keep none | M, C |
| Native builds are about twice as slow as C on tight loops | D |
| Bare-metal tests only run hosted, where they fault | G |
| Linux has not had a green CI run yet; the last failure was in the test harness | F |
| The 24-hour load test has not been run | I |
| Only SHA-256 and HMAC, unreviewed | J |
| macOS, ARM64, RISC-V and WASM are partial | F |
| Safety annotations are not certified or fully enforced | K, L |
| Safe code can still corrupt memory | M, K |
| The package index is not public | N |

### Release gates

**Public beta** needs: all of tracks A and B; C1–C4; D1–D3; E1–E3; F1–F3;
H1–H2; K1–K3; M1–M3, M6; N1–N2 and N4–N5. N3 Marketplace publication is
external and does not block the beta; any other gap must be documented.

**Stable 1.0.0** needs: every in-house item of every track, A to N, plus every
guide and feature table matching what the compiler does. Items in the outside-parties section of
end-roadmap.md are excluded from the release gate. That includes bare metal
(G), native macOS, ARM64, RISC-V and WASM (F7–F9), crypto verification (J7–J8)
and the safety-critical evidence (L1–L4).

What needs an outside party or money is set aside (see the end) and does not
block 1.0.0. Until those items are done, crypto stays marked "not for production"
and Fides is not described as suitable for medical, automotive or avionics use.

### Decisions needed

Each changes the work below. Recommendations first; none is taken yet.

1. **Native speed:** write a register allocator for the PE backend (recommended
   for 1.0: no dependencies, keeps "no C, no LLVM"), or lean on the C path or
   `llvm-roadmap.md` for release builds.
2. **TLS and crypto:** bind reviewed libraries (done: Schannel on Windows, the
   system's OpenSSL elsewhere). Writing our own TLS is
   not an option for a first release.
3. **Memory model:** compiler-inserted frees with escape analysis (recommended:
   matches "no GC"), or real ownership with moves checked everywhere. A garbage
   collector contradicts `docs/reference/positioning.md`. Precisely: no tracing
   GC and no object-graph walking; counted sharing under value semantics is
   allowed only where the semantics require it, and the compiler must remove
   the count, share or drop it can prove unnecessary
   (`docs/reference/safety-rules.md`).
4. **`async`:** stackful green threads (recommended: simplest, no function
   colouring, matches the existing `test_no_coloring`), or compiled state
   machines.
5. **Platform order:** Linux first (recommended), then macOS, then ARM64.
6. **Package registry:** an index in a Git repository (recommended: cheap to run
   and easy to mirror), or a hosted service.

### Track A — Release foundations

Everything else relies on these.

- [>] A4. The suite runs on the self-hosted compiler too, not only `fidesc` (M). → moved to end-roadmap.md (partly done), Dec 4 2026.
- [>] A11. `verify-selfhost.sh` baseline restored (S). Saved at 36/47 on all three → moved to end-roadmap.md (partly done), Dec 4 2026.

**Acceptance:** a red test blocks a merge, on both compilers.

### Track B — Standard library

On Nov 1, 13 of 108 modules did not compile when imported on their own. All do
now, and `test_stdlib_repaired` runs them. Running them found what compiling
could not: `template` printed JSON quotes, `csv_get` returned them, `replay`
could not read its own files, and `skel` stored the wrong type in a track.
Most modules still have no test, so expect more of this (B12).

**Acceptance:** every stdlib module compiles and has a passing test.

### Track C — Memory

**Acceptance:** a 24-hour text-processing soak test keeps a flat memory profile;
30M temporary strings peak under 50 MB.

### Track D — Native performance

"Faster than everything" cannot be measured, so the aim is two things that can:
the fastest build-to-native among compiled languages, and native code within
1.5× of C on the benchmarks above with no C compiler installed.

- [>] D9. `emit` of hello world under 0.5 s: stop re-checking the stdlib on each → moved to end-roadmap.md (partly done), Dec 4 2026.

**Acceptance:** the Target column above; self-compile under 60 s.

### Track E — C interop

**Acceptance:** one SDL2 and one SQLite example build with `fid emit` and no C
compiler.

### Track F — Platforms

**Acceptance:** Windows, Linux and macOS are fully supported at 1.0.0, on x64 and
ARM64 where the system runs there; RISC-V and WASM pass the suite.

### Track G — Bare metal

- [>] G4. `fides-os` builds with the released compiler, in its own CI (M).: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

**Acceptance:** a race test is rejected; 10,000 concurrent tasks run on a few
threads.

### Track I — Networking

Depends on B, C, H5 and J.

- [>] I6. A sample service survives a 24-hour load test (M). A short run: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

**Acceptance:** an HTTPS service runs for 24 hours under load, with flat memory.

### Track J — Cryptography

Nothing here is ready to protect real data yet. Do not write new primitives.

**Acceptance:** vectors pass in CI; the documented claims match the tests.

### Track K — Language soundness

**Acceptance:** every line of the feature status table in
`docs/reference/positioning.md` has a test proving it,
and a test proving what it rejects.

### Track L — Safety-critical

Fides must not be described as suitable for medical, automotive or avionics use
until this track and L5 (set aside) are complete.

**Acceptance:** every rule has its negative test and traces to its requirement.
This is our evidence, not a certificate: see "Set aside".

### Track M — Memory safety

The goal: **a program with no `unsafe` block cannot corrupt memory.** A memory
bug is rejected at compile time or stops with a panic. It never reads freed
memory or silently damages other data.

Track C makes this more urgent: every compiler-inserted free is a new way to
free too early. M3 and M6 must land before C1 and C2.

Tested on Nov 1, native build:

| Error | What happens today | Fixed by |
|---|---|---|
| `Vec` index out of bounds | Panics | Done |
| Wild or null pointer read | Rejected outside `unsafe`; inside, panics only if unmapped | K1, M2 |
| Double free | Rejected outside `unsafe`; inside, panics, unless the block has been reused | M2, M5, M7 |
| Free of a pointer that is not a block | Panics, on the interpreter, C and native paths | Done (M3) |
| Use after free | Needs `unsafe` to read, but nothing detects it: it read 0 | M7, M8 |
| Two names for one `Vec` | `var b = a` shares it, with no move check | M4, M5 |
| `push` during `for` over the same `Vec` | Rejected in `fid` (Nov 4) | Done (K4) |

K1, K4, K5, K6, C5, C6 and H3 count towards this goal.

M3 found a real leak on its first run: shared slots on the C path came from plain
`malloc`, so `p_free` had ignored every one of them. Any other pointer the
runtime hands out from `malloc` will now panic if freed, rather than leak.

**Acceptance:** every row of the table is rejected or panics, with a test;
sanitizer runs and a week of fuzzing find no memory error in programs without
`unsafe`. Until then the docs must not call Fides memory-safe.

### Track N — Tooling and packages

Some tools exist, but a new user cannot yet get from install to a working
project with packages and editor help. Checked Nov 1:

| Tool | Works today | Missing |
|---|---|---|
| `ark` | `init`, `add`, `install`, `list`, `lock` for path and git packages | No registry: `search` and `publish` only print "not yet implemented" |
| LSP | Completion, go to definition, hover, rename, diagnostics | References, formatting, signature help; not tested in CI |
| VS Code extension | Syntax highlighting | Does not use the LSP; not on the Marketplace |
| `fmt`, `lint`, `test`, `bench`, `profile` | On both compilers | Not run in CI |
| `ark`, `scribe`, `veil` | Rust binaries; since Nov 15 also `fid ark`, `fid doc`, `fid veil` (N8) | The installer still ships the Rust builds |
| Debugging | `debug` and `replay`; `autopsy` on Linux; `emit -g` adds DWARF line tables to the PE (Rust bootstrap only) | DWARF emission in the self-hosted `fid`; variable DIEs |

- [>] N3. VS Code Marketplace publication: moved to end-roadmap.md (Nov 22).
      The extension starts the LSP and provides diagnostics, hover, go to
      definition, completion and rename; only the third-party listing remains.
- [>] N9. Source-level debugging of native Windows builds: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

**Acceptance:** on a clean Windows or Linux machine, a new user follows only the
guide to install Fides, create a project, add a registry package, get completion
and go to definition in VS Code, then format, test and build it.

### Order of work

1. **A, B:** quick, and every other track relies on them.
2. **M1–M3, M6, then C1–C4, D1–D3, E1–E3:** the cheap wins with the most visible
   effect, with the safety checks first so new frees cannot go unnoticed.
3. **F1–F3, H1–H2, K1–K3, N1–N2, N4–N5:** the rest of the beta gate.
   N3 Marketplace publication is external. **→ Public beta**
4. **D4, H3, J, M4–M5, N6:** the large projects, after decisions 1–4 and 6.
5. **K, remaining F4–F6, M and N, docs.**
6. **G, F7–F9, J7–J8, L1–L4:** bare metal, the other platforms, and the safety
   evidence. **→ Stable 1.0.0**

### Set aside

These need an outside party or money, so they wait, and they do not block 1.0.0.

- [>] J9. Independent security review (internal evidence index:
      `docs/security/review-index.md`): moved to end-roadmap.md (Nov 21).
- [>] L5. A qualified toolchain process per IEC 62304, ISO 26262 or DO-178C:
      moved to end-roadmap.md (Nov 21).

### Notes

- Library policy (decided Nov 1): the standard library is pure Fides wherever it
  can be. System libraries serve what only the OS provides (sockets, secure
  random numbers, Schannel). TLS and cryptography bind reviewed libraries. SQLite
  and SDL2 stay optional bindings.
- Keep `src/` and `compiler/` in step: a change to one is not done until the
  other matches and both pass.
- Do not claim a feature in `README.md` or `positioning.md` until its track says
  `[x]`. Several current claims are ahead of the code.
- Related roadmaps: `inc-roadmap.md`, `pe-roadmap.md`, `llvm-roadmap.md`,
  `security-roadmap.md` and `safety-critical.md` (both now in docs/security/).

## Bugs roadmap

> Finished goals (504) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/bugs-roadmap.md](done/bugs-roadmap.md). The open and partly done ones moved too (below).

> Closed Dec 4 2026: no goals are added here. Its open and partly done goals
> moved, with their IDs and whole text, to their subject files; each `[>]` line
> says where. See [roadmap.md](roadmap.md).

A list of defects in the self-hosted compiler (`compiler/*.fd`), found by
reading the code on Nov 22 2026: ten review passes over the 56 modules that
`compiler/main.fd` reaches (the 24 modules nothing reaches were left out).
Each entry names the place, what is wrong, and an input that triggers it.

How far to trust it:
- **Not run.** Every entry comes from reading the source; none was
  confirmed by building or running a program, except where an entry says so.
  "Confidence" says how sure the reviewer was.
- **New only.** Entries already in `docs/reference/known-bugs.md` (§2g) or
  in `docs/archive/file-analysis/` were left out, and so were the bugs fixed in the
  working tree on Nov 22 (strict string headers, M10 in the stdlib, the
  generic-struct Vec push, the nat `@constant_time` and DLL fixes).
- **Line numbers** are those of Nov 22 evening; `lower.fd` was being edited
  during the review, so its function names are the reliable reference.

Severity: **critical** = silent wrong code or a safety guarantee broken;
**high** = a crash or wrong result on a plausible program, or a check that
accepts an unsafe program; **medium** = narrower conditions; **low** =
latent (no current caller) or minor.

Counts at the review: 17 critical, 38 high, 34 medium, 17 low (106 open
entries), plus one found and fixed during the review (BG100).

Status Nov 24 (after the Nov 22-24 fix batches, built and run on run, C,
emit, nat and the tooling checks): 127 entries, 127 done `[x]`, 0 open.
The Nov 24 batch closed the last of the review list: BG85, BG108 (in
ssa.fd `ssa_materialize`), BG115, BG116 (already consistent), BG121,
BG123, and BG126 (fixed-array returns routed through sret) — and the
last three partly-done marks: BG40's remaining `p_vec_clone` and
`p_vec_zeroize` element-code gaps, BG45 and BG46.

Nov 24 review: 114 new entries, BG128-BG241 (22 critical, 51 high, 29
medium, 12 low); see "Found by the Nov 24 whole-repo review" below.
Status Nov 25 (the Nov 24 and Nov 25 fixes, run with the Nov 25 fid on
run, C, emit, and --nat / `fid wasm` where an entry names them): 71 done
`[x]`, 8 partly done `[~]` (BG159, BG165, BG166, BG182, BG183, BG185,
BG204, BG227), 35 open. BG242-BG246, found Nov 25, are open.
Status Nov 27 (checkbox count at be36317, the v0.8.5-unstable commit):
BG128-BG241: 80 done `[x]`, 3 partly done `[~]` (BG183, BG204, BG227), 31
open; BG242-BG246 open. The whole file: 207 `[x]`, 3 `[~]`, 36 `[ ]`.
Status Nov 27 (night run, 10:15): BG128-BG241: 97 done `[x]`, 3
partly `[~]` (BG183, BG204, BG227), 14 open; BG242 done, BG243-BG246
open; BG247 done; BG248-BG257: BG253, BG254, BG255 and BG257 done, 6
open. The whole file: 230 `[x]`, 3 `[~]`, 24 `[ ]`.
Nov 27 review: 109 new entries, BG258-BG366 (3 critical, 25 high, 46
medium, 35 low), all open; see "Found by the Nov 27 whole-repo review"
below.
Checkbox count over the whole file, Nov 27 evening: **230 `[x]`, 27
`[~]`, 232 `[ ]`** (the [~] count grew as entries were split during
triage; BG489 was added after the count).
Nov 27 second run: 122 new entries, BG367-BG488 (4 critical, 41 high,
51 medium, 26 low), all open; see "Found by the Nov 27 whole-repo
review, second run" below.
Status Nov 27 (night): every open entry has a fix written; the whole file
is 321 done `[x]`, 169 partly `[~]`, 0 open. Of BG258-BG490, 89 are `[x]`: the
fixed code is stdlib, a runtime, a script or a tool, and its test passes
when run with the fid of Nov 27 01:25. 142 are `[~]`: the fix and its test
are written, but the fix is compiler code (or has a C-runtime half), so it
waits for a rebuilt compiler. `fid check compiler/main.fd` with the old fid
finds no errors in the tree with all of them. Each entry's note names the
files, the test and what to watch. BG489 is BG393 filed again.
Status Nov 28 (verified): a compiler built from that tree, in three stages
from the Nov 27 01:25 fid (so its own C runtime is new too), passes all
302 bug tests of BG258-BG490 on run, ccompile, emit and --nat, plus the new
tool and LSP checks. It also passes `check compiler/main.fd` with no errors,
conformance on run (1,618 of 1,618; 8 failed only under memory pressure and
pass rerun alone) and the leak gate (11 of 11). The whole file is 453 done
`[x]`, 37 partly `[~]`, 0 open. The 37 partly done are another session's
BG183-BG256 batch (27) and ten of these: BG369, BG384 and BG431 (partial
fixes), BG323 and BG366 (the installer), BG359 (stage-0 pin), BG485
(release.yml), BG435 (a race), BG438 (a failure path) and BG475 (a 512 MiB
input), each with what is left. Not run: the whole bootstrap suite on the
new compiler, and the Linux targets.
Status Nov 29: the BG183-BG256 batch and BG491-BG494 were verified with
compilers built from the tree (build/cn-surface/fid-cn2/3/4.exe, `fid
emit` builds), each test run on run, emit, --nat and ccompile where it
names them, the leak tests under `run --leaks`; four needed one more fix
the tests showed (BG244, BG252, BG493: compiler; BG244: its check script).
The whole file is 482 done `[x]`, 13 partly `[~]`, 0 open, of 495. The 13:
BG205 (a Linux C build), BG229 (a txn still costs about 0.8 s next to a
large heap under `fid run`), BG243 (the inline sites of nat_ir and the PDB),
and the ten above (BG323, BG359, BG366, BG369, BG384, BG431, BG435, BG438,
BG475, BG485).
Status Dec 1: the three Windows lanes of the suite (scripts/suite-all.sh:
C, emit, --nat) ran on the v0.8.8-unstable fid.exe and found BG499-BG502,
all fixed the same day. The file is 502 entries: 499 done, 3 partly
(BG229, BG243, BG431), 0 open.

Status markers as in the other roadmaps: `[ ]` open, `[~]` partly done,
`[x]` done.

### Found by the Nov 24 whole-repo review

Found on Nov 24 by fifteen review passes over the compiler, the three
runtimes and the standard library (two rounds; each pass checked its
findings against this file, known-bugs.md §2g and docs/archive/file-analysis/),
with the self-hosted compiler built that day (release/fid-dev.exe). Unlike
the Nov 22 review, nearly every entry was confirmed by running a program:
"Confirmed Nov 24" names how; "Read only" marks the few that were not.
Probe programs are not in the repo. Line numbers move: the function
names are the reference.

#### Low
      Nov 29 deepened analysis (build/cur probes): an idle txn next to
      the 20,000-element Vec costs 0 ms — the snapshot share itself is
      free. The cost is the copy-on-write copy the first mutation of a
      shared owned value pays inside the txn: one element write copies
      the whole vector, about 1.4 s in the interpreter (a bare 20,000-
      element clone is 6.7 s there; the stdlib copy loops are
      interpreted word loops). Two redesigns were weighed and one was
      tried and reverted: (1) write-log rollback instead of snapshots —
      implemented (lower.fd g_lower_interp, p_txn_rollback) and then
      reverted Nov 29, because reference.md §5.6 requires that data
      reached through &mut parameters or pointers is NOT rolled back,
      and a memory write log cannot distinguish those writes from
      writes to the txn function's own locals (a struct field write
      must roll back, a write through a reference must not, and both
      are plain memory stores). The write log is memory-scoped; the
      txn semantics are ownership-scoped. (2) making the interpreter's
      copy fast: the copy-on-write copy is the only cost, so a bulk
      memory fast path in interp.fd (as p_vec_push and friends already
      have) or a copy that skips write-log noting for memory allocated
      inside the txn itself (its bytes never need rollback: the
      allocator state is restored) is the semantics-preserving fix.
      Note the write-log's per-byte noting is itself a floor on the
      cost while big copies are logged.

      Nov 29 final measurements (fid5, the fixes below in tree): one write-txn
      next to a 20,000-word Vec costs 799ms, next to 2,000 words 85ms — linear
      at ~40ns per copied byte, the cost of one bounds-checked byte load+store
      in the compiled interpreter's Vec-of-bytes memory; idle txns are free.
      In the tree, verified semantics-preserving (all 12 conformance
      s5_6_txn/s5_6_abort tests pass incl. mut-ref-not-rolled-back): (1)
      interp_vec_own's copy skips write-log notes for memory allocated inside
      the txn (sound: new memory vanishes with the heap-end rollback; reused
      memory is already byte-noted by the reuse zeroing, earliest note wins
      the reverse-order restore); (2) the reuse zeroing skips notes for memory
      free since before the txn (tx_freed tracks the rest); (3) p_mem_copy has
      a native fast path with the same skip; (4) stdlib vec_own bulk-copies
      with vec_copy_bytes. None of it helps measurably — the residual cost is
      the byte-wise memory access itself, not the write log. THE FIX THAT
      WOULD WORK: copy memory.data ranges at native speed (a memmove-style
      primitive or the compiled runtime's Vec range copy) in interp_vec_own
      and the p_mem_copy fast path, instead of per-byte loops; the note
      skipping here is the necessary companion. One more build+verify cycle
      than this session had left.
      Nov 30 — found why the p_mem_copy fast path never helped: it was
      dead code. `p_mem_copy` is not in `Interpreter_is_runtime_func`
      (p_memset and p_mem_resident are), so every guest call ran
      core.fd's interpreted word loop — ~640 ms for a write-txn's
      copy-on-write of a shared 20,000-word Vec (a bare interpreted
      clone takes 4.6 s). Registered it, and `Memory_bulk_copy` (new)
      does the range move with the compiled fid's `p_mem_copy` over the
      Vec's data buffer, in interp_vec_own, Memory_copy and the
      p_mem_copy handler. Note semantics preserved: the handler still
      byte-notes a dst not in tx_allocs; interp_vec_own's copy relies on
      the heap-end rollback. Timing verification pending (the fid with
      it built; a suite leg has not run).
      Nov 30 regression, fixed: core defines p_mem_copy as a Fides
      function, so its calls are lowered with the `__env` word first
      (env, dst, src, n), and the new handler took the first three
      arguments: it copied `src` bytes from dst to address 0, over the
      caller's locals, on every copy-on-write of a Vec under `fid run`
      ("Invalid memory access" in vec_own; 18 conformance tests, s8_1_*
      and others). It also matched only Value::Int, and p_malloc gives a
      Value::Ptr. The handler now reads the last three arguments, each a
      word of either kind (tensor_addr_of).
### Found while fixing the Nov 25 batch (TL2/TL4/TL5, the six bugs)

- [>] BG243. `tests/tooling/dbg_decl_lines_check` fails: an inlined → moved to compiler-roadmap.md (partly done), Dec 4 2026.

### Found by the Nov 27 whole-repo review

Found on Nov 27 by five review passes, one per area: the front end (lexer,
parser, typechecker, borrowck, escape, mono, comptime); the backends
(lowering, iropt, e-graph, C, pe_ir, the machine layer), compared against
`fid run`; the runtime (core.fd, interp.fd, the pe_ir and machine-layer
runtimes, the C runtime); the standard library; and the tools (main.fd
commands, fmt, LSP, scribe/veil/ark, tools/, scripts/, CI workflows, the
installer). Each pass checked its findings against this file (BG1-BG257),
known-bugs.md §2g and the bugs being fixed at the time. Where two passes
found the same bug, their findings are merged into one entry ("found by two
passes").

Probes used the zig build of the Nov 27 tree from 01:25. Its sources are
older than the working tree in 26 compiler/*.fd files, so each entry's
function was diffed against the working tree, and an entry is kept only
where that code is unchanged. Borrow-read findings were dropped for this
reason, since the LG3 commits came after that build. "Confirmed Nov 27"
names the backends a probe ran on: run = `fid run`, ccompile = C,
emit = pe_ir, --nat = `emit --nat`. Linux targets were not run. "Read only"
marks the few entries no probe could reach. The probe programs are not in
the repo. Function names are the reference; line numbers move.

### Found by the Nov 27 whole-repo review, second run

Found later on Nov 27 by six more review passes. Each covered an area the
first run touched lightly or not at all:
- the deeper checkers: traits, generics, safety annotations, sandbox,
  locks, patterns and `?`;
- the backends on features other than f32 and narrow integers: arrays,
  spawn, default and named arguments, variadics, the optimizer switches,
  wasm;
- the system builtins of the four runtimes: files, environment,
  processes, stdin, and leaks in common patterns;
- stdlib crypto, encodings and compression;
- stdlib protocols and domain modules: network, industrial, databases,
  formats, math, physics, media;
- the remaining commands and tools: `fid test`, ark, repl, audit,
  notebook, LSP hover, fmt, scripts.

Same rules as the first run:
- **New only.** Every pass checked its findings against BG1-BG366 and
  known-bugs.md §2g. Where two passes found the same bug, it is one entry
  ("found by two passes").
- **Stale probe compiler.** The probe compiler is the 01:25 build. A
  compiler entry cites only functions that are unchanged in the working
  tree.
- **Current stdlib.** Stdlib and runtime code is read from the repo at
  run time, so those probes are current.
- **Backend names.** run = `fid run`, ccompile = C, emit = pe_ir,
  --nat = `emit --nat`, wasm = `fid wasm` under Node. Linux targets were
  not run.
- **Line numbers.** Line numbers move; function names are the reference.

#### Medium

- [>] BG431. A closure that captures a `str` or `Vec` (or map) leaks the → moved to compiler-roadmap.md (partly done), Dec 4 2026.

### Found by the Nov 28 ML batch (AI1, AI11, AI25/26, AI56, AI72-75, AI80/81)

Found while writing stdlib modules against the tests/ml oracles, with a fid
built from the Nov 28 tree (fb8/fb9). Reproducers are in the entries.

- [>] BG507. A string literal that spans a raw line break did not act as → moved to compiler-roadmap.md (open), Dec 4 2026.


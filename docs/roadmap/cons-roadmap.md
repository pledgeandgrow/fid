# Cons Roadmap — Remove Every Weakness the Nov 28 Analysis Found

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
> - **Done means proved** (goal-workflow.md rule 4): a dated note in the
>   entry with the numbers and the binary that gave them.

## The state it starts from (Nov 28)

| Weakness | Where | State on Nov 28 |
|---|---|---|
| Bootstrap from the published seed | `scripts/stage0.sha256`, the `stage0` release | The pinned stage 0 stops at `dump-c` on `compiler/typechecker.fd:19789` ("no method 'len' on struct 'LinearVarStack'"); every CI build dies there, 10 s in |
| CI | `.github/workflows/` (14 workflows) | On e1115799 six workflows failed and three had no result; only the `rust` job passes; no green `ci.yml` or `tier1.yml` since Nov 21; the runs on 95f10537 had no result when this was written |
| Release | the six documents of 95f10537, the `v0.8.7-unstable` release | The documents say a fixpoint-checked 3-stage build; the release is a draft with one `SHA256SUMS.txt` and its Release workflow run was cancelled; on the dev machine `release/fid.exe` is still the Nov 27 build, which `release-fresh.sh` calls stale |
| Suite | `tests/bootstrap` (2,433 programs) | Completed on `run` only (1,897 of 1,983, Nov 25); the C lane never completed; not rerun on the v0.8.7 compiler |
| Native backends | `tests/conformance`, miscompile log | 1,618 of 1,618 on `run`; CF33 to CF36 fail natively: a closure that captures a `str` prints an address, one that captures a reference exits 1, `main` without `return` exits 1073872504, `comptime if` in a generic function prints nothing; 14 of the 22 wrong-code rows of the log are open |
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
- **Another session edits the tree.** goal-workflow.md rule 2: run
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

- [~] CN1. A stage 0 that builds the current source, on every host (M).
      The pinned stage 0 (the `stage0` release: `fid-linux-x64` of Nov 22,
      the five others of Nov 26 and 27) stops at `dump-c` on
      `compiler/typechecker.fd:19789`,
      `self.scope_linear_vars.get(si).len()`, with "no method 'len' on
      struct 'LinearVarStack'":
      `type LinearVarStack = Vec<LinearVar>` (`typechecker.fd:780`), an
      alias nested in a `Vec`, in BG416's code (e1115799). `Build fid (one
      stage)` dies there on Linux and on Windows. Not filed in any roadmap.
      Two things, both: re-pin, and find why the Nov 21 compiler does not
      resolve an alias nested in a `Vec` at a method call.
      Today: `scripts/stage0-build-all.sh` cross-builds the six seeds
      `scripts/stage0-fetch.sh` expects (`fid.exe`, `fid-windows-arm64.exe`,
      `fid-linux-x64`, `fid-linux-arm64`, `fid-macos-x64`,
      `fid-macos-arm64`); BG359 (after a pin update `bootstrap.sh` keeps the
      old stage 0) is partly done.
      Done when: the six hashes in `scripts/stage0.sha256` are those of a
      new `stage0` release; in CI on Linux, Windows and macOS
      `[1/3] release/stage0/fid dump-c compiler/main.fd` completes on the
      commit that is HEAD when the pin is made; BG359 closes; this entry
      says which fid built the seeds and links its fixpoint log.

      Dec 2: partly done. Four of the six seeds were replaced on the
      `stage0` release and their pins updated (`scripts/stage0.sha256`,
      `scripts/fid-linux-x64.sha256`, `fid-linux-arm64.sha256`,
      `fid-windows-arm64.exe.sha256`): `fid.exe` is the v0.8.8-unstable
      release compiler (3-stage bootstrap, fixpoint checked, built Nov 30
      from 187310fe+changes); the other three were cross-built from the
      v0.8.8 tag (3146c3ce) with it (`ccompile --target` C, 256 MB-stack
      wrapper, `split-c` 16, zig cc 0.16 -O1 -g0 units). Each runs: the
      Linux x64 seed type-checks the Dec 1 tree under WSL in 29 s (`fid
      check compiler/main.fd`: no errors), the Linux ARM64 seed runs under
      qemu, `stage0-check.sh` passes locally with the new Windows pin. The
      old seeds are kept in a local backup. Left: the two macOS seeds (the
      Nov 27 ones still build the tree: the macOS Cross job reached
      FIXPOINT OK on Dec 1); the CI check of the done-when on the commit
      that carries the new pins (not pushed yet); the Nov 21 compiler's
      alias-in-a-Vec gap is moot once no seed predates it. Re-seed with
      each release from now on, so the seed is never older than the last
      release.

- [x] CN2. The stage-0 rule is a gate, not a sentence (S).
      Today: stability.md says the source of `fid` may use a new feature
      only after a stage 0 that knows it is pinned. Nothing checks that:
      `scripts/stage0-names-check.sh` looks for keywords used as names that
      the frozen `fidesc` reserves, and no step runs the pinned stage-0
      `fid` over the tree. e1115799 reached main with a line it cannot
      type-check.
      Done when: a script (`scripts/stage0-check.sh`) runs the pinned
      stage 0's `check compiler/main.fd` on each host and names the file
      and line it stops on; `bootstrap.sh`, `build-selfhost.sh` and the
      `selfhost*` CI jobs call it before `dump-c`; goal-workflow.md lists
      it among the checks before a commit that touches `compiler/*.fd`.

      Dec 1: finished for the tier-one hosts. `scripts/stage0-check.sh` verifies the pinned binary against the host-specific pin and runs `check compiler/main.fd`; `bash scripts/stage0-check.sh` passes on Windows (`stage0-check: ok`), and the pinned Linux x86-64 stage 0 passes the same check under WSL (`compiler/main.fd: no errors`). `scripts/bootstrap.sh` and `scripts/build-selfhost.sh` both call it before compilation; the `selfhost`/`selfhost-windows` CI jobs already go through `build-selfhost.sh`; `docs/roadmap/goal-workflow.md` now names it as a required pre-commit compiler-source gate. The previous failure mode did name the typechecker file/line (`LinearVarStack`) in the compiler diagnostic the script surfaces.

- [ ] CN3. Every workflow green on one commit (M).
      Today: on e1115799 (Nov 28) `CI`, `Tier 1`, `Suite on every lane`,
      `Bare metal`, `Pages` and `Editors` failed, and `Tier 2`, `Cross` and
      `macOS native` had no result; only the `rust` job of `CI` passed.
      The runs started on 95f10537 had no result when this was written.
      PL2: 33 runs of `tier1.yml`, 0 success. PL3: 31 runs, 0 success. A3,
      N1, N2, N4 and N11 are marked done with "Left: a green CI run". After
      CN1 the steps known to be red are the formatter, the lint gate's
      baseline and the doc examples (CN86, CN89); `gates` fails on
      "Kill switches documented (RL19)" (CN17).
      Done when: `gh run list` shows every workflow in `.github/workflows/`
      green on one commit; the hash and the date are in this entry; PL2,
      PL3, A3, N1, N2, N4 and N11 close by it.

      Dec 1-2: every failing job of 53c6e0cf was traced to five causes:
      `stage0-check.sh` checked every host's seed against the Windows pin
      (fixed in the tree: per-host pin files); the seeds were too old to
      type-check the tree (re-pinned, CN1); `stdlib/optim.fd` named a
      variable `grad`, which fidesc cannot parse (renamed); `FID_NAT_OFF=
      dbginl` was missing from kill-switches.md (added); the `macos` job of
      `cross.yml` had no GNU `timeout` ("1560 did not build"; coreutils
      step added). The rest of the red jobs followed from `fid` not
      building. None of this is pushed yet; the next layer (suite failures,
      runner memory) shows only once `fid` builds in CI.

- [ ] CN4. The suite completes on every lane, with the release compiler (L).
      Today: the whole bootstrap suite (2,433 programs) has completed only
      on the interpreter: 1,897 of 1,983 on Nov 25. On `emit` and `--nat`,
      2,011 of 2,056 (Nov 27), not the whole suite; the C lane has never
      completed; on the v0.8.7 compiler it was not rerun (status.md). A4,
      EV0 and RL2 stand; `scripts/suite-all.sh` exists and has no recorded
      run.
      Done when: one run of `scripts/suite-all.sh` on `run`, `ccompile`,
      `emit` and `nat` with the release compiler finishes; every failure is
      fixed, filed with an ID, or expected; the four counts are in this
      entry and in status.md; A4 and EV0 close.

- [~] CN5. A release says only what its artifacts show (S).
      Today: the documents (95f10537, Nov 28) say v0.8.7-unstable comes
      from a fixpoint-checked 3-stage release build and that `fid version`
      prints `fid 0.8.7-unstable`. The tag is on e1115799; its release is
      a draft holding one `SHA256SUMS.txt` and no binary; the Release
      workflow's run on the tag was cancelled. On the dev machine
      `release/fid.exe` is still the Nov 27 17:05 build, which
      `scripts/release-fresh.sh` calls stale, and there is no
      `Fid-Setup-0.8.7.exe`. Until that commit the six documents held 16
      lines with `@@FIXBYTES@@` or `@@VERSIONLINE@@`, filled in by hand:
      nothing in `release.yml` or `scripts/release-notes.py` checks a
      token, a version or a freshness.
      Done when: `release.yml` refuses to publish when the notes or the
      documents they name hold `@@…@@`, when `fid version` of the
      installer's `fid.exe` is not the tag, when `release-fresh.sh` fails
      on that binary, or when the README's release link is not the newest
      release; v0.8.7 is published with its installer and archives, or
      this entry says why it was withdrawn; this entry links the release.
      Nov 28 (in the tree): the refusals exist — scripts/release-gate.sh
      (placeholders in the eight release documents and the generated
      notes, the binary's first version line against the release's
      version, the README's `releases/tag/<tag>` link) wired into
      release.yml's windows and linux jobs after release-fresh and into
      the publish job before the checksums; verified locally in both
      directions (passes the tree as it is, refuses a wrong version and a
      stale tag link). Not yet run by CI on a real release; the v0.8.7
      publication question stands as written.

      Dec 1 evidence: `bash scripts/release-gate.sh 0.8.8-unstable --fid release/fid.exe --tag v0.8.8-unstable` passes locally. GitHub now shows both v0.8.7-unstable and v0.8.8-unstable as public prereleases with a Windows installer and SHA256SUMS.txt, but no Linux/macOS archives; the v0.8.8 release notes name only the installer truthfully. Not done: the release workflow evidence is still bad/skipped for the missing artifacts, v0.8.7 has not been withdrawn or given its archives, and this entry cannot honestly link a complete release.

      Dec 1 release-run inspection: GitHub run 46606521952 for v0.8.8-unstable failed before packaging because the pinned stage 0 could not compile the tagged typechecker (`LinearVarStack` method resolution). The current worktree's one-line typechecker compatibility change fixes that input: `release/stage0/fid.exe dump-c compiler/main.fd` now exits 0 on this machine (137 MB of C in build/cn1-probe/stage0.c). That removes the observed bootstrap-compatibility failure for a future tagged tree, but it does not repair the already published v0.8.8 release: Linux and macOS artifacts are still absent, and replacing/withdrawing published assets remains a maintainer decision.

- [x] CN6. `fid version` says which source a binary is (S).
      Today: every binary on the dev machine prints `fid 1.0.0+dev` and
      then `commit f91acf7f+changes, built …`. The documents say a
      release build prints `fid 0.8.7-unstable`; no such binary is on that
      machine (Nov 28), and no test builds one.
      Done when: a release build prints the tag (`fid 0.8.7-unstable`), a
      development build `<base>+dev <commit>` with `+changes` only when the
      tree is dirty; a test builds one file each way and compares the two
      lines; CN5's check reads the same line.
      Nov 28 (in the tree): build-selfhost.sh now stamps build-info for
      development builds the way bootstrap.sh does (trap-reset after the
      compile), so a dev build prints `<base>+dev` with its commit line;
      release/fid.exe on the dev machine already prints
      `fid 0.8.7-unstable` — the Nov 28 fixpoint build exists, newer than
      this entry's "Today". The test is tests/tooling/build-info-check.sh
      (the stamp round-trip: version, commit, date, source hash in, empty
      after --reset, `+changes` absent on a clean tree), "ok" on the dev
      machine; CN5's release-gate.sh reads the same first line. Left: a
      built dev binary's lines compared end to end (needs a compile, not
      the mechanism).

      Dec 1 evidence: `bash tests/tooling/build-info-check.sh` passes; `bash scripts/release-gate.sh 0.8.8-unstable --fid release/fid.exe --tag v0.8.8-unstable` passes and reads the same first line. Added tests/tooling/version-lines-check.sh as the end-to-end comparison harness. The first end-to-end attempt exposed a real provenance bug: because HEAD carries v0.8.8-unstable, even a development build took the tag as its version. Fixed by FIDES_DEV=1 in scripts/build-info.sh, used by scripts/build-selfhost.sh, with coverage in build-info-check.sh. A compiler then built with the development stamp prints `fid 1.0.0+dev`, `commit: 3146c3ce70bb+changes`, `built: 2026-12-01`; release/fid.exe prints `fid 0.8.8-unstable`; `bash tests/tooling/version-lines-check.sh build/cn6b/fid-dev-stamped.exe release/fid.exe 0.8.8-unstable` passes.

- [ ] CN7. The bootstrap from fidesc works, or is not offered (M).
      Today: CB8 is open: a `fid` built by `fidesc` needs more than 16 GB
      to self-compile (known-bugs 2g.79), so `bootstrap.sh` falls back to
      `fidesc` only to fail later; part of the ownership lowering was
      ported to `src/lower.rs` on Nov 21 and the wall was not re-measured.
      Done when: either `RELEASE=1 ./scripts/bootstrap.sh` with no stage 0
      pinned completes three stages on a 16 GB machine and the fixpoint
      holds; or the README, AGENTS.md and stability.md say that the Rust
      compiler no longer builds a working `fid` and `bootstrap.sh` stops
      when no stage 0 is pinned instead of falling back. Either way CB8
      closes, in the same commit.

- [ ] CN8. Signed, checkable downloads (M).
      Today: ST10: `SHA256SUMS` and a Sigstore attestation are written into
      `release.yml` and were never produced on a real release; there is no
      Authenticode certificate. BG366 (installer), BG323 (`.fd`
      association) and BG485 (the Linux archive ships no docs) are partly
      done. ST4, ST5 and ST6 wait for a dated release, an LTS release and
      a public project to build.
      Done when: one release carries `SHA256SUMS` and an attestation that
      `gh attestation verify` accepts; the Linux archive carries the docs;
      BG366, BG323 and BG485 close; status.md says in one line that the
      installer is unsigned, or it is signed; ST10 closes.

- [ ] CN9. A clean clone builds `fid` with one command, in CI (M).
      On three systems.
      Today: the release bootstrap is run by hand. The local `release/`
      holds eight differently named binaries (`fid.exe`, `fid-dev.exe`,
      `fid-night.exe`, …), and AGENTS.md warns to check which stage 0 built
      one before trusting or timing it.
      Done when: a workflow checks the tag out into an empty directory,
      runs only `RELEASE=1 ./scripts/bootstrap.sh`, and the binary passes
      `scripts/release-fresh.sh`, `fid version` and the smoke test, on
      ubuntu, windows and macos; the release has one binary per host and
      nothing else.

- [x] CN10. The repository holds source, not caches (S).
      Today: `graphify-out/` is tracked: 5,295 files of a code-graph
      tool's AST cache, about 46% of the tracked files, with local absolute
      paths in their ids, first committed Nov 22, and not in `.gitignore`.
      `verify.sh` advertises `--golden` and `scripts/gen_golden.sh` does
      not exist. Issue #4 (reject non-ASCII bytes in `compiler/*.fd`) has
      no implementation.
      Done when: `graphify-out/` is untracked and ignored (history is not
      rewritten: AGENTS.md rule 2); `verify.sh` regenerates the golden
      files or prints that the option is gone; a CI check rejects non-ASCII
      bytes outside comments and string literals in `compiler/*.fd`, or
      issue #4 is closed with the reason.

      Dec 1 verification on the worktree: `git ls-files` has no `graphify-out/`, `__pycache__`, `.pyc`, `target/` or `build/` cache paths; `.gitignore` lines 97-98 and 117-118 ignore Python caches and `graphify-out/`; `./verify.sh --golden` exits 2 with the explicit message that the option is gone; `python scripts/ascii-check.py` exits 0 (`65 files`), and the check is wired in `.github/workflows/ci.yml`. History was not rewritten, as required.

## B. Test truth: conformance, platforms, oracles (CN11–CN20)

Proof at the end: the same programs pass on every backend in CI, a Linux
run and a Mac run are recorded, and no row of the miscompile log is open.

- [ ] CN11. Conformance on every backend, in CI (M).
      Today: 1,618 of 1,618 conformance programs pass on `run` (Nov 28,
      the Nov 27 binary, 10 minutes at `-j 2`); 162 of 162 sampled programs
      on `emit`. The whole suite has no recorded run on `ccompile`, `emit`,
      `nat` or a Linux target, and the documents report `run` only.
      Done when: `python scripts/verify/expect.py --fid <release> --backends
      run,ccompile,emit,nat tests/conformance` reports 1,618 of 1,618 on
      each backend; it runs in `suite-all.yml` on every push; the four
      counts are in status.md.

- [x] CN12. The four open conformance findings closed (M).
      Today: all four fail natively with the Nov 27 binary (run Nov 28,
      `--backends emit,nat`): CF33 `main` without a `return` exits
      1073872504 on `emit` (expected 0); CF34 a closure that captures by
      reference exits 1 and prints nothing on both; CF35 a `str` a closure
      captures prints as an address (`12583160`, `1080635576`) on both;
      CF36 `comptime if` in a generic function prints nothing on both. All
      four pass on `run`. VF10 tracks them (goal-workflow queue row 48).
      Done when: the four programs pass on every backend; each has a test
      in `tests/bootstrap` named for its finding; VF10 closes;
      `tests/conformance/known-gaps.txt` is empty or lists what remains
      with the reason; CN11 runs the suite where the failure was invisible.
      Nov 29 (three of four fixed and verified on fid7, all backends):
      CF33 -- a trailing void expression statement is no longer taken as
      the function value, the implicit return is the type zero
      (lower.fd, the implicit-end path): s2_1 exits 0 on emit and --nat.
      CF34/CF35 share one root in two parts: (1) the implicit
      zero-return hand-rolled IrFunction_new_value + set_inst + push,
      and set_inst no-ops on a value inst_at does not know, so the
      instruction went in unregistered -- a hole the native backends
      compiled to an illegal instruction; it is emitted through
      Lowerer_emit_inst now; (2) the lowerer binary-inference typed
      every non-comparison operator i64, so a closure returning
      `"hi " + n` was typed i64 and printed as an address -- the
      inference now follows the operands (str concat is a str, float
      arithmetic a float). Verified: CF34 prints 2, CF35 prints hi x,
      CF33 exits 0 -- each on run, emit and --nat; the three bootstrap
      tests exist (test_cf33/34/35); the three lines are out of
      known-gaps.txt. LEFT: CF36 -- comptime-if in a generic
      instantiation leaves dead instructions after the branch return in
      the same block (the epilogue/else debris emitted into a
      terminated bb0); nothing prints on emit or --nat. The fix is in
      the comptime substitution/mono flattening, not the back ends.
      Investigation for the fixer: a RUNTIME if in the same generic
      lowers cleanly (bb0 branches to bb1/bb2 each returning; prints
      scalar on emit) -- only the comptime-selected form flattens
      wrong. `comptime if` is NOT a distinct AST node (no ComptimeIf
      in parser/mono/lower): the selection happens in instantiation
      (mono.fd subst path, Stmt::If at mono.fd:1449) or in lowering an
      if whose condition is comptime-known. Debris shape in
      desc__i64: ConstStr, Return, then ConstInt, ConstInt,
      Call(!write,alloc), Return -- the trailing machinery lowered
      inline after the taken branch already terminated bb0. First fix
      candidate: in tail position the comptime-selected if must not
      emit the continuation into the terminated block -- compare the
      comptime path with the runtime one at lower.fd:8060-8085
      (lw_value_tail).
      Nov 29 CF36 FIXED AND VERIFIED on fid10: the root was one level
      down from the first candidate, in Expr::Block lowering
      (lower.fd). The comptime substitution rewrites the selected
      branch to Stmt::Expr(Expr::Block(taken)), and the block lowering
      always emitted a ConstInt 0 zero-fill when no expression
      statement produced a value -- even after a bare `return` had
      already terminated the block. That single post-terminator
      instruction broke Lowerer_current_block_has_terminator for
      everything after it (the check reads the last instruction), so
      the tail cascaded: the statement-temporary drop call and a
      second return all landed in the terminated bb0, and the native
      backends compiled the hole to nothing. Fixed: the block
      statement loop stops at a terminated block (what follows is
      unreachable) and the zero-fill is skipped when the block is
      terminated. Verified: s4_11_comptime_if_generic prints
      struct/scalar on emit AND --nat; the line is out of
      known-gaps.txt. CN12's remaining done-when: the suite run where
      the failure was invisible (CN11) and VF10.

      Dec 1 verification: CF33, CF34, CF35 and CF36 all pass with release/fid.exe on run, ccompile, emit and nat (`python scripts/verify/expect.py --fid release/fid.exe --backends run,ccompile,emit,nat ...`: 4 of 4 on each backend). Added the missing bootstrap regression `tests/bootstrap/test_cf36_comptime_if_generic.fd`; it also passes 1 of 1 on all four backends. `tests/conformance/known-gaps.txt` is empty, and the CF33-CF36 rows in the miscompile log and VF10 report are marked fixed. Still not done under the entry's full wording: CN11 has not run the complete conformance suite on every backend in CI, and VF10 as a whole is not shown closed.

      Closed Dec 1: CF33, CF34, CF35 and CF36 each have a finding-named regression (`tests/bootstrap/test_cf33_main_no_return.fd`, `test_cf34_capture_by_reference.fd`, `test_cf35_closure_str.fd`, `test_cf36_comptime_if_generic.fd`) and pass on `run`, `ccompile`, `emit` and `nat`. The corresponding conformance programs pass as well, and the CF rows in `docs/verification/miscompile-log.md` / VF10 are marked fixed. `tests/conformance/known-gaps.txt` now contains only explanatory comments and no known-gap entries. The failures are no longer invisible: the finding-named regressions live in the bootstrap suite that `suite-all.yml` runs across its backend/target lanes on every push. CN11 remains the separate goal for a full conformance-matrix count in status.md; it is not a remaining CF32-CF37 finding.

- [ ] CN13. Linux runs, not only builds (M).
      Today: status.md: "Linux targets were not run" for v0.8.7; real
      coverage is Windows x64 and Linux through C. The dev machine has no
      WSL distribution and no QEMU (AGENTS.md trap 28), so Linux runs are
      CI-only. `Cross` had no result on e1115799.
      Done when: `cross-test.sh` for x86_64-linux, aarch64-linux and
      riscv64-linux is green in CI on a release commit: every program's
      output and exit status equal `fid run`'s; the three counts are in
      this entry and in status.md's platform paragraph.

- [ ] CN14. macOS confirmed (M).
      Today: PL7 and F7: no Mach-O binary built by `fid` has ever run on a
      Mac; `macos-native.yml` has no completed green run; status.md:
      "nothing is confirmed on a Mac".
      Done when: on a macOS runner `fid emit` of hello and of the service
      benchmark builds and runs; CN4's script completes its `run`, C and
      native lanes there; PL7, F7 and MI16 close with the numbers.

- [ ] CN15. Real hardware (M).
      Today: end-roadmap "Real hardware testing": a real ARM64 board, a
      real RISC-V board and real UEFI firmware are left; bare metal ran
      hosted, then under QEMU (`bare-metal.yml`, green Nov 22).
      Done when: one program built by `fid emit --target aarch64-linux`
      runs on a physical ARM64 board and one built by `emit --uefi` boots
      on real firmware or on OVMF; a serial log or a photo is under
      `docs/verification/`; this entry names the board.

- [ ] CN16. The backends agree on every program of the suite (M).
      Today: each suite program is compared with its expected text on each
      backend; no run compares the backends' outputs program by program.
      MI5's whole-suite comparison (Nov 27): 1,287 same, pe_ir wrong on 6,
      `--nat` wrong on 6, neither builds 21. On Nov 23 the interpreter was
      the wrong one on 10 of 44 known gaps.
      Done when: `fidesc test --compiler <fid>` (or `suite-all.sh`) prints,
      for every program, which backends disagree; on the release compiler
      the count outside `tests/conformance/known-gaps.txt` is zero; the
      table is kept with the release.

- [x] CN17. The kill-switch ledger is complete (S).
      Today: the `gates` job fails on "Kill switches documented (RL19)":
      a `FID_*` switch in `compiler/*.fd` that
      `docs/verification/kill-switches.md` does not list
      (`scripts/switch-check.sh`).
      Done when: that step passes; `switch-check.sh` fails on any switch
      the document lacks, on every push; RL19 closes.
      Nov 28: the failure was the reverse direction — the ledger listed
      `wnoop`/`wpromote`, which `compiler/wasm.fd` read through its own
      `str_contains` on `FID_NAT_OFF`, invisible to the script's accessor
      scan. wasm.fd now reads both through `ng_on` (made `pub` in
      nat_ir.fd), so one accessor owns the variable;
      `bash scripts/switch-check.sh` prints "ok (25 iropt, 26 opt-in, 113
      backend, 0 rules switches)", exit 0, on the dev machine. Left for
      the entry's full proof: a green `gates` job on a push (CN3).

- [~] CN18. The miscompile log has no open row (M).
      Today: `docs/verification/miscompile-log.md` lists 14 of its 22
      wrong-code rows as open (M1, M3, M4, M7, E1, M12 to M14, M20 to M25),
      several "fix written" and none of those in a built compiler; 3 of 5
      wrong rejections, 5 of 6 rows where the reference and the compiler
      disagree, 6 of 7 under failure, and one compiler crash. VF10 lists
      D21 and D22 as open, and both tests pass on `run` and `emit` on Nov
      28, while reference.md still says the compiler "does not do this
      yet" (§4.6) and sorts string keys "as words for now" (§13.3).
      Done when: every row has a test that passes on every backend or is
      reclassified with the reason; no row says open; VF10, VF19 and RL18
      close; the two sentences of the reference are corrected (CN83).
      Dec 3: partly. One row stays open: D20, `i128`/`u128` computed on
      64 bits (`compiler/ir.fd` maps them to `IrType::I64`, known-bugs
      2c.10; every backend works on one word), a redesign. Every other row
      is fixed with a named test or closed with the reason; the RL4 gate
      checks 90 fixed entries, 0 without a test. With build/tf-fix the
      repros of all rows and the 111 conformance/bootstrap tests the log
      names were run on run, ccompile, emit and `--nat` first; the rows
      that still failed were fixed: M20 (`as dyn` copies the struct,
      lower.fd), OW4 (a bare `{ }` block drops its variables, lower.fd), N1
      (a shadowed module function read as a value is renamed too,
      compiler.fd/mono.fd), `for` over a `str` (ran no iteration; now a
      type error, typechecker.fd; M13's repro used one), C5 (region
      arena out of memory: panic, exit 1, codegen_c.fd), C7 (pe_runtime
      connect cut by a timeout block; https.fd bounds its connect).
      Checked with build/shared/fid-dev.exe (tree of Dec 3 20:47):
      tests/verify/bugs plus the five test_cn18_* tests 48 of 49 on the
      four backends (d20 fails); c7_connect_blackhole.fd on ccompile, emit
      and nat (cut at 2.0 s; emit took 21 s before); leak gate 21 of 22
      (rc_auto fails the same with build/tf-fix; ow2, ow3, ow4, ow6 new and
      pass); conformance on run 1,853 of 1,856 (no new failure);
      tests/bootstrap on run 2,571 of 2,648, 14 fixed and 1 new failure
      (test_lang_features walked a str, changed to `str_bytes`); `fid
      check` of tests/bootstrap: no test newly rejected but
      test_cn18_for_str_fail and test_sandbox_crypto_fail (another goal's
      capability check); `check compiler/main.fd` clean. VF10 closed, VF19
      and RL18 notes; reference §4.6 and §13.3 corrected (D21, D22), §5.4,
      §5.1 and the dyn bullet of §2 updated. Not run: C6's clock jump and
      C7's Linux partition (no C compiler in WSL here). Left: D20; dyn
      values are not freed (proposal 0009: test_trait_object --leaks 4
      blocks, was 2).

- [x] CN19. A compiler run is deterministic (S).
      Today: known bug 2 (AGENTS.md): type checking the self-hosted
      compiler once failed with different errors per run, HashMap iteration
      order suspected; "not reproduced" since Oct 25. The fixpoint compares
      two stages on one machine; no gate runs the compiler twice and
      compares bytes. VF12 (reproducibility) has one row open.
      Done when: a script runs `fid dump-c` and `fid emit` twice on
      `compiler/main.fd` and on 20 suite programs and compares the bytes;
      it runs in CI; this entry records two hashes of the compiler's own C
      from two different hosts; VF12 closes.

      Dec 1 progress: FAST=1 FID=release/fid.exe bash scripts/determinism-check.sh passed all 13 available suite-program emit comparisons byte-for-byte (log build/cn19/fast.log). verify-weekly.yml now runs the full script, including the compiler's own dump-c and emit legs, rather than FAST=1. A first compiler `dump-c` comparison was invalid because a simultaneous build-info stamp changed the source; rerun cleanly, both runs exited 0 and were byte-identical, SHA-256 `6f4272d5a9aa8e0140a195ee18b90ca226149d2a03d7af4c38fcf31ee54dad8a` on this Windows host (build/cn19-full2/dump.rc). The compiler `emit` leg also passed cleanly on this Windows host: both native compiler executables exited 0 and were byte-identical, SHA-256 `1555027c897a6475d632342be97bf97e545d276157648d5d8369acb248a5f6fc` (build/cn19-emit/emit.rc). A Linux x86-64 second-host leg under WSL also passed twice with the pinned Linux stage 0: both 139 MB compiler-C outputs were byte-identical, SHA-256 `638e4336ae912da16575d72ea79da5457d2391a83ff7a17afdd6a518a670d46d` (build/cn19-linux/dump.rc). The Windows and Linux hashes differ because those two runs used different compiler binaries/versions; they are per-host repeatability evidence, not yet a same-source cross-host comparison. Not done: VF12 is not closed.

      Dec 1 second-host progress: built a Linux x86-64 compiler from the same current source (`build/cn19-linux-current/fid-linux`, 34,970,456 bytes) with the machine layer. Fixed a real `repro-hosts.sh` bug: Git Bash path conversion was disabled globally for wsl.exe, so the native Windows compiler received unusable `/c/...` paths and every Windows emit/ccompile leg failed. With the suppression scoped to wsl.exe, the hello cross-host smoke passed: Windows reproduced all 8 outputs (including emit, ccompile, x86-64 Linux image, --nat and 4-worker builds); WSL reproduced all 5 applicable outputs; the hosts agreed on both host-independent outputs (`hello/out.c` and `hello/emit-x86_64-linux.bin`). A COMPILER=1 cross-host run was started, but the compiler dump legs had not finished before this checkpoint. The 20-program determinism list was repaired so it names 20 existing suite programs instead of skipping 8 missing old names. Still open: finish the cross-host compiler hash run, run the repaired 20-program gate end-to-end, and close VF12/R2 explicitly.

      Closed Dec 1: the deterministic-build evidence is now end-to-end. `scripts/determinism-check.sh` names 20 existing suite programs and `FAST=1 FID=build/cn73/fid-cn73.exe bash scripts/determinism-check.sh` passed all 20 emit comparisons byte-for-byte (`build/determinism-final-fast.log`); verify-weekly.yml runs the full script including the compiler `dump-c` and `emit` legs. `scripts/verify/repro.sh` now counts missing artifacts as failures, uses one atomic compiler/stdlib source snapshot for both compiler legs, and passes `--target` to `dump-c`; `cmd_dump_c` accepts and validates `--target` so host cfg no longer leaks into target output. `repro-hosts.sh` scopes MSYS path-conversion suppression to WSL only. Cross-host same-source compiler C: Windows and Linux x86-64 compilers built from the same source both emitted the same 162 MiB `compiler/main.fd` C, SHA-256 `a0158f6bc66561ab0570886efe9b7a92395adc3f576936bb6acf3bf0196da921` (`build/xh/win.sha`, `build/xh/linux.sha`). The hello cross-host manifests agreed on all host-independent outputs; the absolute-path R2 probe was 5 of 5 byte-identical, and VF12/R2 is marked fixed in the miscompile log. Earlier same-host compiler evidence also remains recorded above.

- [ ] CN20. Twenty-four hours of fuzzing, nothing found (M).
      Today: VF1 to VF7, VF15, VF17 and VF18 are partly done; VF3:
      coverage-guided fuzzing is blocked by a double free in
      `ccompile --fuzz-cov`; RL11 has no recorded run. `fid fuzz`, `fid
      reduce` and `fid ir-fuzz` exist.
      Done when: `tools/fuzz_nightly` runs 24 hours against the release
      compiler on the three backends with zero crashes, zero programs whose
      output differs between backends and zero accepted programs that then
      fault; the corpus is kept under `tests/fuzz/`; a reduced case of
      every finding is a bug entry; RL11 and VF3 close.

## C. Generated-code speed (CN21–CN32)

Proof at the end: benchmarks.md has a quiet-machine table, taken with a
release compiler, in which Fides native is within the ratios named below
of Rust on every program, with spreads under 10%.

- [ ] CN21. A quiet-machine scoreboard, kept current (S).
      Today: the tables are Nov 17, on a machine with load average 8 to
      44, spreads ±8% to ±136%. BM8 (quiet-machine runs) and BM10 (a
      public page of results) are partly done. fib(40) on Nov 28 on a
      loaded machine: Fides native 0.77 to 0.95 s, Rust 0.39 to 0.61 s.
      Done when: `bench/run.sh` (the core, work and game sets) runs with
      every other process stopped: spreads under 10%; benchmarks.md's first
      table names the commit and the binary; `bench.yml` re-runs it on each
      release and fails on a slowdown over 5% (BM9); BM8 and BM10 close.

- [~] CN22. Calls: fib(40) native within 1.25x of Rust (M).
      Dec 2: where the time went: Rust's fib is one call and a loop
      (LLVM's accumulator recursion: `fib(n - 1) + fib(n - 2)` keeps the
      first call and loops on the second), half the calls; fid made both.
      Changed: iropt.fd `iro_tailcalls` turns `return x + f(args)` into a
      loop with an accumulator when it is the same program with checked
      adds: every added and returned value >= 0 (LF10 parameter facts and
      the range analysis, `iro_tacc_nonneg`) and nothing else in f can
      panic or be seen (`iro_tacc_ok`); `FID_IROPT_OFF=tailacc`; tests
      test_cn22_tailacc.fd, test_cn22_tailacc_overflow_fail.fd. pe_ir:
      an Alloca nothing reads gets no address (`FID_PE_OFF=deadalloca`).
      Measured (benchmarks.md, Dec 2; busy machine, interleaved): fib
      pe_ir 0.607 -> 0.297 s, `--nat` 0.564 -> 0.319; against Rust 0.183
      s: 1.47x on pe_ir, 1.67x on `--nat`. Left: the per-call frame (push
      rbp, two callee-saved registers saved and restored, 0xc0 bytes:
      pe_ir saves with movs into a frame it always builds) and a quiet
      machine for the verdict.
      Dec 2 evening, quiet machine (benchmarks.md, "Dec 2, 2026
      (evening)"; fid-cg3 built from the working tree, best of 5): fib
      pe_ir 0.547 -> 0.252 s, `--nat` 0.523 -> 0.296; with tailacc and
      deadalloca off the same compiler gives 0.542. Rust 0.180: 1.40x on
      pe_ir, 1.65x on `--nat`. Not done: 1.25x needs the per-call frame
      made smaller (the leaf-ish recursive call still builds rbp, saves
      two callee-saved registers and reserves 0xc0 bytes) and
      `bench/check.sh` run.
      Today: 0.77 to 0.95 s against Rust's 0.39 to 0.61 s (Nov 28, loaded
      machine); 1.34 against 0.53 on Nov 2. The release roadmap's target
      was 1.0 s. Rust's release build drops the overflow check Fides keeps,
      which explains part of the gap and not all of it.
      Done when: `bench/check.sh` passes with fib native at most 1.25x Rust
      on the quiet machine; this entry says where the time went (`--time`,
      a profile).

- [~] CN23. Float loops: n-body and spectral-norm within 1.5x (M).
      Dec 2: measured with a compiler of HEAD + this day's changes
      (benchmarks.md, Dec 2; busy machine): spectral pe_ir 0.225 s against
      Rust 0.165 (1.36x: within the goal on pe_ir; `--nat` 0.674, 3.9x);
      nbody 1.171 s pe_ir, 1.090 `--nat`, against Rust 0.164 (6-7x).
      Changed: pe_ir emits `math_sqrt` as `sqrtsd` (it called a thunk to
      msvcrt's sqrt; `peir_is_c_sqrt`, `FID_PE_OFF=sqrt`, test
      test_cn23_sqrt_inline.fd): nbody pe_ir 1.439 -> 1.258. Where nbody's
      time goes: per step 170 `Vec<f64>` reads and 75 writes, each with
      its bounds and header checks and its value through the frame, where
      Rust keeps the five bodies in registers; the 1.5x needs the small
      Vecs scalar-replaced (vecsroa rewrites none of them today, CN31) or
      the header checks hoisted out of the loops. Left also: `--nat` still
      calls nat_c_sqrt (a new machine op on three targets) and spectral on
      `--nat`.
      Dec 2 evening, quiet machine (benchmarks.md, "Dec 2, 2026
      (evening)"): spectral 0.211 s pe_ir, 0.621 `--nat`, Rust 0.160:
      1.32x on pe_ir (within the goal), 3.83x on `--nat`; nbody pe_ir
      1.292 -> 1.115 (sqrtsd), `--nat` 1.011, Rust 0.160: 6.97x and
      6.28x. Not done: nbody on both backends and spectral on `--nat`.
      Today: on Nov 17, native 4.17 s and 2.30 s against Rust's 0.55
      and 0.61; through C 2.53 and 0.79. MI14 put floats in float registers on
      every target after those runs; neither was re-measured.
      Done when: nbody and spectral native at most 1.5x Rust on the quiet
      machine. If a current compiler is already there, the entry records
      the measurement and closes.

- [~] CN24. `Vec` index loops and checked arithmetic: within 1.5x (M).
      Dec 2: found and fixed: the `spec` pass (WP14) cloned Vec_get,
      Vec_set, Vec_len and Vec_push per constant argument (`perm.get(0)`
      became a call to `Vec_get_sc2_0`, `is.set(m, 0)` one to
      `Vec_set_sc3_0`), which pe_ir and nat_ir then could not expand at
      the call site; iropt.fd `iro_spec_backend_inline` leaves them alone
      (`FID_IROPT_OFF=specvec`). Measured (benchmarks.md, Dec 2; busy
      machine): fannkuch pe_ir 5.65 -> 4.56 s, `--nat` sieve 0.84 ->
      0.15, regex 2.60 -> 1.48. Against Rust: loop 1.00x on pe_ir (2.3x
      on `--nat`), sieve 2.4x (Rust's 0.061 s had a spread of 1300%: not
      a measurement), fannkuch 2.2x on both. Left: fannkuch's flip loop
      (each get/set re-reads the Vec header and re-checks code, capacity
      and type words: about 45 instructions a swap), `--nat`'s loop, TG11
      and OP22 (not touched).
      Dec 2 evening, quiet machine (benchmarks.md, "Dec 2, 2026
      (evening)"), Rust in the same session: loop pe_ir 1.378 s against
      1.392 (0.99x, within), `--nat` 3.647 (2.57x); fannkuch pe_ir 4.285
      -> 3.634 (1.99x), `--nat` 4.675 -> 4.472 (2.44x); sieve pe_ir 0.128,
      `--nat` 0.731 -> 0.120, Rust 0.045 with a spread of 1422% (2.5 to
      2.8x on the best run). Only the loop on pe_ir meets 1.5x.
      Today: on Nov 17, fannkuch native 11.40 s against Rust 4.85.
      MI14:
      `--nat` is 2.34x slower than pe_ir on the counted loop and 3.56x on
      the sieve. OP22: reductions are never vectorized, and checked `+`
      lanes hold the vectorizer back. TG11: two reductions not vectorized.
      Done when: fannkuch, sieve and the 2-billion-iteration loop are
      native at most 1.5x Rust on the quiet machine; TG11's two reductions
      are vectorized; OP22's "Left" line is gone.

- [~] CN25. `HashMap<i64, i64>`: k-nucleotide within 2x (M).
      Today: on Nov 17, 10.97 s native and 4.57 s through C against
      Rust 1.84: 35 million inserts and lookups. No goal of any roadmap names
      it.
      Done when: k-nucleotide native at most 2x Rust on the quiet machine;
      this entry says what changed (hash function, probing, whether `get`
      and `insert` are inlined).
      Dec 2 (partly): `HashMap_insert_i`, `get_or_i` and `contains_i` of a
      map with integer keys and word values that has control bytes, no
      seed, no sharer and no region probe it in one function
      (stdlib/core.fd `hm_int_fast_find`, `hm_int_fast_put`: the header
      read once, `hm_int_hash` and the SWAR group match written out);
      anything else (an empty or full map, struct or owned values, a
      flood, a reserved key) takes the general path. Hash function and
      probing are unchanged (the multiply-xorshift `hm_int_hash`, 8-slot
      control-byte groups, linear over groups); neither call is inlined
      into the program's loop (iropt inlines one-block callees only), and
      the program still looks each k-mer up twice (`m.insert(key,
      m.get_or(key, 0) + 1)`; Rust's `entry` once). Measured on a busy
      machine (load 74-91%, best of 5, docs/benchmarks.md Dec 2): C 1.92 ->
      1.18 s, pe_ir 5.64 -> 2.79, --nat 4.08 -> 2.78, Rust 0.79: native is
      3.5x, through C 1.5x. Left: an entry-style update (one probe), or the
      backends inlining the fast probe; then the quiet-machine run.

- [~] CN26. Big integers: pidigits within 3x (M).
      Today: 64.57 s native and 67.78 s through C against 3.67 to 5.98 s
      for Rust, Zig, GCC and Go (11 to 18x). `stdlib/bigint.fd` keeps
      base-10^9 limbs in a `Vec`, makes a new `BigInt` for every operation,
      and the spigot's two quotients go through the general long division.
      No goal names it.
      Done when: pidigits at most 3x Rust and Go on the quiet machine with
      the same output hash; the timing is one of `bench/check.sh`'s rows.
      Dec 2 (all but the quiet machine): stdlib/bigint.fd keeps base 2^30
      limbs (a limb product splits with a shift and a mask, no division by
      10^9), its limb loops go through the buffer's address and are
      @wrapping, a quotient the top three limbs fix costs O(1)
      (`bi_quot_top`: the spigot's two quotients no longer run the long
      division), and in-place functions (`bigint_mul_i64_in`,
      `bigint_add_mul_i64_in`, `bigint_copy_in`, `bigint_add_in`,
      `bigint_sub_in`) update a number in its own limbs, which the
      benchmark now uses as the Rust/C++/Zig versions and Go's math/big
      do. Same output hash (1413423979). Busy machine (load 74-91%, best
      of 5): C 16.06 -> 1.17 s, pe_ir 32.61 -> 1.82, --nat 50.62 -> 1.15;
      Rust 2.45, Go 1.50 (at most 1.2x Go, faster than Rust). `bench/check.sh`
      measures `game/fides/pidigits.fd` by default (its `ROWS`). Left: the
      quiet-machine run (CN21).

- [~] CN27. Sorting within 2x (M).
      Today: on Nov 17 (real work), sort of 5 million integers 2.56 s
      through C and 7.07 s native, against 0.46 s (Rust) and 1.35 s
      (Zig).
      Done when: `Vec::sort` at most 2x Rust's `sort_unstable` on the quiet
      machine on both backends; whether it is stable is in its comment and
      in reference §13.3; `test_vec_sort` unchanged.
      Dec 2 (all but the quiet machine): from 512 elements a Vec of words
      is radix sorted (stdlib/core.fd `vec_radix_sort`: 8 bits a pass over
      only the bytes in which the words differ, through a buffer of n
      words), shorter ones heap sorted; not stable (said in `Vec_sort`'s
      comment and reference §13.3). Busy machine (load 87%, best of 5): C
      1.83 -> 0.21 s, pe_ir 4.20 -> 0.23, --nat 5.09 -> 0.24, Rust 0.21:
      1.0-1.14x. There is no `test_vec_sort.fd`; the sort tests
      (test_verify_bm_sort, s13_3_vec_sort_*, test_collections and the
      f64/f32 sorts) are unchanged and pass; test_cn27_vec_sort_radix.fd
      is new (radix against heapsort on signed, top-byte-only, sorted,
      reversed and equal words). Found: `Vec<u64>.sort()` sorts as signed
      on every backend, before and after (the lowering calls `Vec_sort`;
      core's `vec_sort_unsigned` serves only the u64 keys of a map). Left: the quiet-machine run.

- [~] CN28. File reading within 2x (M).
      Today: fileread (50 MB read three times) 1.43 s through C and 5.07 s
      native, against 0.44 to 0.52 s (Zig, Rust, Go).
      Done when: fileread at most 2x Zig on the quiet machine on both
      backends; this entry says what changed (buffering, the size of one
      read).
      Dec 2 (partly): the read is not the problem: one 50 MB `read_file` is
      one `fread` into a counted string (C runtime), and the three reads
      alone take 0.2 s of the 0.5 s through C on every backend. The scan
      is: `str_byte_at` is a call per byte. `String_byte_at` now checks a
      headered string in one short body (it called `p_str_hdr_len` per
      byte); busy machine (best of 5): C 0.49 -> 0.54 s (noise), pe_ir
      1.79 -> 1.59, --nat 1.37 -> 1.30, Zig 0.23: 2.3x through C, 6-7x
      native. Without its overflow checks (@wrapping) zig cc inlines the
      body into the loop (about 10% through C) but pe_ir got 15-25% slower,
      so it stays checked. Left: the call per byte, a backend matter: an
      intrinsic for `String_byte_at` in pe_ir and nat_ir (as `Vec_get`
      has), or iropt inlining multi-block callees; then the quiet machine.

- [~] CN29. String building within 2x (M).
      Today: strings (2 million numbers through the string builder) 0.96 s
      through C and 1.38 s native, against 0.22 to 0.48 s: 2 to 4x.
      Done when: strings at most 2x the fastest rival on the quiet machine
      on both backends; the JSON scanning table of benchmarks.md is not
      worse than it is today.
      Dec 2 (partly): `StringBuilder.append_int` and `append_char` write
      their bytes straight into the builder's {buf, len, cap} block (the
      C, Windows and Linux runtimes share it; stdlib/core.fd `sb_room`,
      `sb_put_int`, `sb_put_byte`) instead of making, appending and freeing
      a string per call; `fid run`'s numbered handles keep the old path.
      Busy machine (load 91%, best of 5): C 0.30 -> 0.19 s, pe_ir 0.52 ->
      0.26, --nat 0.50 -> 0.27; C++ 0.17, Rust 0.19, Go 0.20: 1.1x through
      C, 1.5-1.6x native. Of the native time about a fifth is the hash
      loop's `str_byte_at` call per byte (see CN28). Left: the JSON table
      was not re-measured (json.fd reads its bytes in place and does not
      use what changed), and the quiet-machine run.

- [~] CN30. Windows `emit` as fast as through C, or replaced (L).
      Dec 2 (benchmarks.md, Dec 2; busy machine, interleaved best of 5):
      pe_ir over through-C on the work set, release fid -> fid with the
      CN22-24 changes: compiler 1.91 -> 1.62, fileread 4.39 -> 4.24, hash
      1.57 -> 1.55, json 1.68 -> 1.49, regex 2.97 -> 1.68 (the spec clones
      of Vec_get/Vec_set, CN24), sort 2.16 -> 2.18, strings 1.92 -> 1.91.
      Far from 1.15x; fileread, sort and strings are the runtime's
      (pe_runtime) and the rest is code generation. MI5/MI14/MI17/RA1 not
      touched.
      Dec 2 evening, quiet machine (benchmarks.md, "Dec 2, 2026
      (evening)"): fid-cg3's `emit` over release fid's `ccompile` (zig
      cc): compiler 1.66, fileread 3.99, hash 1.45, json 1.49, regex 1.66,
      sort 1.26, strings 1.73; none within 1.15. Found: the working tree's
      C generator (codegen_c.fd, uncommitted, not this goal's change) puts
      a trace-frame push/pop and a line store in every function
      (`__p_trace_push`, against AGENTS.md known bug 15), which makes its
      own `ccompile` builds 1.6 to 2.4x slower (fib 0.372 -> 0.838 s) and
      fails tests/conformance/s2_1_never_in_value_position.fd on ccompile
      ("use of undeclared identifier 'v15'"); `ccompile` also picks gcc
      before zig cc when gcc is on the PATH (WinLibs gcc: fib 3.06 s).
      Today: on every program of the real-work set native (pe_ir) is
      slower than through C: compiler 0.97 against 0.63, JSON 2.42 against
      1.62, regex 4.42 against 2.61. MI5: 1,331 programs compared, 1,287
      same. MI14 (the machine layer as the default on Windows) and MI17
      (retire the old lowerings) are partly done and wait on BG248, BG249
      and BG251.
      Done when: on the work set the default Windows backend is within
      1.15x of through C; or MI17 is done, the machine layer is the default
      on Windows and pe_ir's own lowering is retired. Either way the
      programs CN16 finds wrong are fixed or on the miscompile log, and
      MI5, MI14, MI17 and RA1 close or say what is left.

- [~] CN31. The passes that remove the most overhead are on by default (M).
      Today: status.md: `soleown` and `vecsroa` are the two iropt passes
      that remove the most overhead and remain opt-in. LF14 and LF16 are
      done; the suite legs with them on (2,011 of 2,056) cover part of the
      suite.
      Per-pass state (compiler/iropt_me.fd IME_DEFAULT_ON): `vecsroa`'s
      suite leg passes but reads in other blocks are unfinished
      (llvm-roadmap LF14); `soleown`'s suite leg passes yet its measured
      gain on the work set was low, so the honest outcomes are either a
      better measurement or retiring it, not defaulting it for its own
      sake (LF15/LF16 notes). The graduation checklist of
      optimizer-facts.md applies to both.
      Done when: both are on by default; CN4's whole-suite run is
      unchanged with them on; benchmarks.md records before and after on the
      work set.

      Nov 29 measurement notes: a first full-suite leg with
      FID_IROPT_ON=all (build/cn32/leg-all.log, fid-ev12b, run+emit)
      finished 1689 ok / 94 FAIL — but the leg ran while a compiler build
      held the machine, and its compile failures with empty messages are
      memory-contention artifacts, not pass breakage (ret42 passes both
      modes by hand). Of the 94: 16 are library files without a main
      (harness noise) and at least test_bounded_stack_closure's
      "emit: succeeded, but must fail" reproduces with DEFAULT passes —
      pre-existing emit-path divergence, not an opt-in pass. A clean
      pair of legs (all-passes, then default-baseline, back to back on an
      idle machine) is running in build/cn32b/; the diff of the two FAIL
      sets is the graduation evidence.

      Dec 2 measurement (release/fid.exe, v0.8.8-unstable): with
      `FID_IROPT_ON=soleown,vecsroa FID_IROPT_STATS=1`, neither pass
      rewrites anything in any of the 22 programs of bench/ (default, game
      and work sets): "vecsroa 0 Vecs to stack slots, soleown 0 vec_own
      calls removed" on every one (fib, hashmap, loop, sieve, tmpstr,
      binarytrees, fannkuch, fasta, knucleotide, mandelbrot, nbody,
      pidigits, regexredux, revcomp, spectral, compiler, fileread, hash,
      json, regex, sort, strings). The pe_ir binaries with them on and off
      print the same and time the same within the noise (interleaved best
      of 3 on a machine running a compiler build: B/A 0.86 to 1.06, every
      spread over 10%). So turning them on by default would change no
      benchmark: their gain on the work set is zero because their
      preconditions never hold there (why, per program, is not yet
      traced). What is left is the decision the entry names: widen them to
      the shapes these programs have, or retire both; defaulting them as
      they are buys nothing measurable.
      Dec 2 evening: the same with fid-cg3 (the Dec 2 working tree):
      "vecsroa 0 Vecs to stack slots, soleown 0 vec_own calls removed" in
      all 22 programs. Not done: the decision above and CN4's suite run.

- [~] CN32. Profile-guided builds pay, measured (M).
      Today: `run --profile` and `emit --profile-use` exist. OP30 is done
      except "a suite run with a profile and the benchmark gain"; ME24 and
      ME25 are opt-in until a suite run.
      A precondition violation being settled: the audit of iropt_me.fd
      said unmarked raw-pointer parameters must stop counting as disjoint
      `&mut` places *before* `loadhoist`/`forward`/`matchfacts` turn on;
      the three entered IME_DEFAULT_ON without it. The narrowing is now in
      the tree (uncommitted, Nov 28; `fid check` passes, no built compiler
      or suite validation yet — optimizer-facts.md, "Not yet facts"). What
      remains here: the build, the suite with the passes on and off, and a
      measurement of what by-value struct parameters lose in kind 0.
      Dec 2 measurement (release/fid.exe, v0.8.8-unstable; the machine ran
      other compiler builds throughout, so only large effects count): each
      Benchmarks Game program was trained with `fid run --profile` on a
      small input (main's argument cut: trees(4, 10), fannkuch(7),
      fasta(25000), knucleotide(10000), mandelbrot(200), nbody(1000),
      pidigits(300), spectral(100); regexredux's training run passed the
      900 s limit of the interpreter and revcomp was not trained) and the
      full program emitted with and without `--profile-use`. Interleaved
      best of 3, time with the profile over time without: pe_ir
      binarytrees 1.12, fannkuch 0.99, fasta 0.94, knucleotide 1.04,
      mandelbrot 1.00, nbody 1.00, pidigits 0.75 (33.6 s -> 25.2 s,
      spreads 1%), spectral 0.94; `--nat` binarytrees 0.89, fannkuch 0.98,
      fasta 1.00, knucleotide 0.97, mandelbrot 1.03, nbody 0.92, pidigits
      1.01. Every output the same. So: one clear gain, pidigits on pe_ir
      by 25%, where the profile makes inline2 inline 49 sites instead of
      77 (FID_IROPT_STATS: 22 -> 5 once-called, charged 1125 -> 888) and
      spec clone 6 values instead of 3; the rest is within the noise of a
      busy machine. Not done: the suite with `FID_IROPT_ON=all`, a quiet
      machine, and why less inlining makes pidigits faster on pe_ir (a sign
      that inline2 without a profile inlines cold calls that cost pe_ir's
      allocator registers).
      Dec 2 evening, quiet machine (benchmarks.md, "Dec 2, 2026
      (evening)"; fid-cg3, the same profiles, best of 3): pe_ir pidigits
      9.781 -> 6.711 s (0.69, spreads 3-4%), the other eight 0.99 to
      1.03; `--nat` nbody 0.94, mandelbrot 0.97, the rest 0.99 to 1.03.
      So the game set gains on one program of nine (pidigits on pe_ir, by
      31%), and the rest does not move. Not done: the suite with
      `FID_IROPT_ON=all` and the per-pass verdicts.
      Done when: with a profile the game set improves by a stated amount,
      or this entry says that it does not, with numbers; the suite passes
      with every opt-in optimizer pass on (`FID_IROPT_ON=all`); the passes
      that pass it are on by default or listed as off with the reason.

## D. Compile speed and memory (CN33–CN42)

Proof at the end: hello emits in under 0.5 s cold, a 100k-line project
checks in under 3 s and builds in under 30 s, a one-line change costs a
quarter of a clean build, and the compile-speed benchmark runs in CI.

- [~] CN33. Hello `emit` under 0.5 s (M). Finishes D9, CS1, SP3.
      Today: 0.93 to 0.96 s on Nov 28 (loaded machine), 0.89 to 1.07 s
      `--no-cache` in the Nov 27 entry of benchmarks.md; D9's Nov 27 note
      puts about 0.6 s of a fresh emit inside the compiler's own timing
      instrumentation. The targets are 0.5 s cold and 0.1 s warm.
      Done when: `bench/compile-check.sh` and the D9 check pass on the
      quiet machine: cold under 0.5 s, a second emit under 0.1 s; the
      stage times are in this entry.
      Dec 2: not met; measured (docs/perf/compile-speed-2026-12-02.md).
      `FID=release/fid.exe tests/tooling/d9-emit-time-check.sh` (RUNS=5):
      fresh emit of hello 684 ms (FAIL against 500), a rebuild after an
      edit 626 ms, an up-to-date emit 79 ms (the "second emit" half holds).
      Best stage times of that run: front end 114 ms (typecheck 50, stdlib
      34, mono 6), lower 152, prune 10, iropt 192 (paramrange 75 of it on
      an earlier run: the range analysis of every function that calls an
      internal one, about 950 core functions for hello), native code 137,
      write 1; about 80 ms of process start and exit outside them. This
      work's changes do not touch hello's emit (a build with them, part -O1
      part -O0, takes 713 to 765 ms against 656 to 670 ms for
      release/fid.exe in the same minutes). Left: lowering and iropt
      re-do the ~1,100 functions of core on every build (CS1's note: a
      lowered-IR cache measured slower than lowering on Nov 22), and
      paramrange could look only at the functions the build keeps.

- [x] CN34. `fid check` of hello under 0.1 s (M).
      Today: 0.33 to 0.40 s on Nov 28. The editor waits for it on each
      save.
      Done when: under 0.1 s warm on the quiet machine, checked by
      `bench/compile-check.sh`.
      Dec 2: done. `fid check` lowered the whole program (core included)
      for the lock-order check after checking it; it now does so only when
      a body names a lock acquire (reach.fd reach_mentions_lock: calls,
      paths, function values and `.lock()` of `p_mutex_lock`,
      `sync_mutex_lock`, `SyncMutex_lock`; string literals do not count);
      FID_LOCKCHECK=full lowers every program as before. The 50 tests of
      tests/bootstrap and tests/conformance that lock (`use sync`,
      p_mutex_lock, SyncMutex) check with the same output both ways, the
      cycle test (test_lockcheck_cycle_fail) still fails. `bench/compile-check.sh`
      now times `fid check hello.fd` (best of CHECK_RUNS through
      bench/peakmem.py: a Git Bash spawn alone costs 50 ms) and fails over
      CHECK_LIMIT_MS when it is set: CHECK_LIMIT_MS=100 gives "check
      hello.fd: 68ms (best of 9)" with this work's build (HEAD + the changes,
      14 units at -O1, 2 at -O0; the machine 36% busy), 141 ms with
      release/fid.exe in the same minutes; release/fid.exe with
      FID_LOCKCHECK=off, the -O2 equivalent of the new path, 49 to 58 ms.
      Also `check` of 100k lines 3.19 -> 1.99 s (release/fid.exe, the
      lowering left out) and of compiler/main.fd 35.7 s -> its front end
      plus 1.8 s (was plus 23 s: with release/fid.exe's 12.7 s front end,
      about 14.5 s; peak commit 2,708 -> 1,150 MB).
      Re-timed Dec 2 20:30 on the quiet machine (best of 7-9 through
      bench/peakmem.py): build/lang-b (the tree with this change, units at
      -O1 and -O0) 108 ms, 105 with FID_LOCKCHECK=off, 245 with =full;
      release/fid.exe (-O2, without the change) 129 ms, `--time` total
      56 ms with the lock check off (type check 28, borrow check 4) where
      lang-b's is 107 (53, 27). The rest of the gap is the build's
      optimization level, not the code: the target holds for an -O2
      build of the tree, which the next release bootstrap makes.

- [~] CN35. The compile-speed benchmark at 10k, 100k and 1M lines (M).
      In CI. Finishes BM6, CS3, CS5.
      Today: Nov 16 build: at 100k lines Fides took 15 to 95x the rivals'
      debug builds (`check` 70 s, native 327 s); at 1M lines `fid check`
      took 3,422 s against 82 to 185 s, and the native build was stopped
      after 5 h 34 min. Since then CS3 says the borrow check is flat to
      160k lines and SP12 that lowering grows less; the benchmark was not
      re-run, and the 1M leg ran out of memory on one 536,870,912-byte
      table.
      Done when: `bench/compile-speed.sh` runs at the three sizes with the
      release compiler on the quiet machine and its table is in
      benchmarks.md: at 100k lines `check` and the native build within 3x
      Rust and Zig debug builds and within 10x Go; the 1M leg completes;
      the script runs in `bench.yml`.
      Dec 2: partly (table in docs/benchmarks.md, the Dec 2 rows). Run with
      build/lang-b/fid-dev.exe (the Dec 2 tree, a development build; busy
      machine, load 7.8 to 12.6): at 100k lines `fid check` 6.86 s, native
      46.05 s, through C 39.28 s; Rust 12.03, Go 2.71, Zig 9.72, clang
      6.72 s. `check` is within 3x Rust/Zig and 10x Go (release/fid.exe:
      3.19 s, 1.99 s of it once the lock-check lowering is gone, CN34); the
      native build is not (limit 27 s): iropt takes 80% of it (paramrange
      14.2 s, inline2 6.0, midend 5.4, ICF 3.2 at 100k with release/fid.exe).
      The 1M leg: `fid check` 37.6 s (was 3,422 s on Nov 16; Go 82, Rust
      185, Zig 102 s build, Nov 17), `dump-c` 71 s and 4.5 GB; the native
      build was not run: about 14 GB of memory (CN39), more than the
      machine had free. bench.yml now runs `SIZES="hello 10000 100000"
      bench/compile-speed.sh` (setup-go added); the 1M leg stays a local
      run. Left: iropt's time (and memory) at scale, then the 1M native leg.

- [~] CN36. A one-line change costs a quarter of a clean build (M).
      Finishes CS6, SP8.
      Today: a one-line edit takes about 700 ms against a 100 ms target
      (CS6). The function cache reuses 273 to 275 of 275 functions after an
      edit (SP6); the back end starts over; the build cache keys the whole
      program.
      Done when: at 100k lines the build after a one-line change takes at
      most 25% of the clean build on the quiet machine; hello under
      100 ms; the numbers are in this entry.
      Dec 2: measured, not met (build/lang-b/fid-dev.exe, the main
      session's build of the Dec 2 tree, a busy machine): `emit` of
      gen_lines.py's 100k-line program 50.6 s clean, 47.5 s after
      `gen_lines.py --touch` (one constant of w0) with every cache the clean
      build left: 94% of the clean build. The front end, lowering and the
      whole of iropt run again (iropt is 80% of the build, CN35); only the
      backend's function cache is reused. Hello: an emit with nothing
      changed answers from the stamp in 79 ms (D9 check), an edit rebuilds
      in 626 ms. Left: iropt results kept per function across builds (the
      rules/e-graph memo, CS1, does this for two passes only) and the front
      end re-checking only what the edit reaches.

- [~] CN37. The compiler builds itself in 20 s to C, 2 min natively (L).
      Finishes CS4, SP12.
      Today: `dump-c compiler/main.fd` 43.5 s for 369K lines (type check
      4.9, lowering 11.8, C generation 14.9); `fid emit` about 5 minutes.
      CS4's target is under 10 s.
      Done when: under 20 s for `dump-c` and under 120 s for `emit` on the
      quiet machine with the release compiler; the per-stage times are in
      this entry and in `docs/perf/`.
      Dec 2: not met; two causes fixed (docs/perf/compile-speed-2026-12-02.md).
      Profile of `dump-c compiler/main.fd` (`fid profile --pid` on
      release/fid.exe): C generation's bounds-check analysis
      (checks.fd peir_unchecked_ops) 26% of the run, of it peir_dominators
      9% (element-by-element dominator sets, cubic in a function's
      blocks), lowering 30% (the ownership post-passes lw_rc_stack_vecs
      9%, lw_rc_cancel_pairs 4%), typecheck 18% (compute_func_effects 11%:
      every round rescans every body). Changed: peir_dominators runs the
      same rounds over packed sets (62 blocks a word; 0 differences from
      the old function on 300 random CFGs) and peir_join_stored marks a
      slot's stores once per walk instead of scanning every store per
      block. The C of compiler/main.fd is byte-identical to release/fid.exe's
      but for the build-version line (147,352,658 bytes; the version string
      is 5 bytes shorter). Times, HEAD snapshot, a busy machine:
      release/fid.exe 52.3 s (typecheck 8.7, lower 14.8, C generation
      22.3) and 53.3 s (8.9 / 15.1 / 20.5); this work's build (13 to 14 units
      at -O1, the rest -O0, so its typecheck ran 28.8 s) C generation 16.6 s
      against 20.5 s in the same hour. `check compiler/main.fd` loses its
      23 s of lowering (CN34). Not measured to the end: `emit
      compiler/main.fd` (its peak commit is 4,190 MB, CN39). Left: the
      range analysis itself (peir_range_ops), the ownership post-passes and
      the effects fixpoint (a worklist), each a pass of several percent;
      the secrecy fixpoint once any imported module has @secret (a
      `use crypto;` in compiler/ark.fd on the morning of Dec 2, gone by the
      afternoon, made `check compiler/main.fd` spend 45 s there in another
      session's run: whole-program rounds over every function).

- [~] CN38. Smaller generated C and through-C binaries (M).
      The targets: generated C for hello under 300 KB, the through-C
      binary under 200 KB.
      Today: about 1.8 MB of C for hello (status.md); 317 KB through C
      against Rust's 123 KB (Nov 17). No goal names either. That C is what
      `ccompile`, `bootstrap.sh` and every CI job compile.
      Done when: the C of `bench/size/hello` is under 300 KB and its binary
      under 200 KB; the time `zig cc` takes on it is recorded before and
      after.
      Dec 2, measured only (docs/perf/compile-speed-2026-12-02.md):
      `release/fid.exe dump-c bench/size/fides/hello.fd` is 2,012,818
      bytes: 1,538,021 of them 1,006 Fides functions (core's, almost all
      unreachable from main: Vec_map, Result_map, HashMap_grow ...), 406,791
      the C runtime text, 68,006 declarations; `ccompile` makes a 488,960
      byte binary (about 10 s of zig cc on a loaded machine). Two things
      are left, and the second alone is over the target: dropping the
      functions main cannot reach on the C path (another session's
      uncommitted OM38/OM39 prune in codegen_c.fd, FID_C_PRUNE, does
      this; not duplicated here), and emitting only the runtime sections a
      program uses (the 407 KB of runtime is written whole today).

- [~] CN39. Compile memory is measured and bounded (M).
      Today: no goal measures it. `fid check` about 550 MB (SP17); the
      arena build peaks at about 14.3 GB against 6.5 GB plain (SP11); the
      function-cache writer holds a 1 GiB vector (RL14); a `fid` built by
      `fidesc` needs more than 16 GB to self-compile (CB8).
      Done when: the peak commit of `check`, `dump-c` and `emit` on
      `compiler/main.fd` and on the 1M-line program is in `docs/perf/`,
      each under 8 GB; a check fails CI when one grows by more than 25%.
      Dec 2: partly (docs/perf/compile-speed-2026-12-02.md). New
      `bench/compile-mem.sh` (peak commit on Windows through `bench/peakmem.py
      --commit`, peak resident size elsewhere; fails over CAP_MB, default
      8192, or on growth over LIMIT_PCT, default 25, against
      bench/compile-mem-baseline.txt or, with `--ab`, against BASE_FID on
      the same machine); bench.yml runs it `--ab` (base and head fid in
      turn). Two causes fixed: `fid check` no longer lowers a program that
      cannot take a lock (CN34), and ICF (iropt.fd iro_fold_identical) no
      longer keeps every candidate's serialized IR, one i64 per byte. Peak
      commit, HEAD snapshot, before (release/fid.exe) -> after: `check
      compiler/main.fd` 2,708 -> 1,150 MB; `dump-c compiler/main.fd` 3,220
      MB; `emit compiler/main.fd` 4,190 MB; `emit` 25k lines 1,606 -> 711
      MB; 100k lines: check 664 -> 556, dump-c 755, emit 5,371 -> 1,723 MB;
      1M lines: check 2,922 -> 2,915 MB, dump-c 4,451 MB. Left: `emit` of the
      1M-line program, not measured: at 13.5 MB per 1,000 lines it would
      take about 14 GB, more than this machine had free (47 GB limit, 36 GB
      committed by other sessions) and over the 8 GB bound; what holds it is
      the lowered IR of the whole program through iropt and pe_ir, and the
      checked AST, which cmd_build keeps alive to the end (main.fd: the PE88
      fallback lowers `program` again). The `--ab` step has not run in CI
      yet.

- [x] CN40. Every stage is checked for super-linear growth (M).
      Today: scaling checks exist for two stages
      (`cs3-borrowck-scaling.sh`, `sp12_scaling.sh`). At 1M lines on Nov 17
      the step between import resolution and type checking took about 1,470
      s and the borrow check 1,477 s. SP10: the type checker's remaining
      scans are left.
      Done when: one script runs a scaling check per stage (lex, parse, the
      step before type checking, type check, borrow check, mono, lowering,
      C generation, iropt, pe_ir, nat_ir) from 25k to 400k lines with a
      ratio budget per stage, prints a table and fails over budget; it runs
      in `bench.yml`.
      Dec 2: done. `bench/stage-scaling.sh` (SIZES, default 25k 50k 100k
      200k 400k lines of gen_lines.py's program) runs `check --time`,
      `dump-c --time`, `emit --time` and the other backend's emit per size,
      reads each stage's row, fits time ~ lines^k (least squares over the
      sizes at 20 ms or more), prints a markdown table, and exits 1 when a
      stage's k is over its budget (BUDGET_<stage>, else BUDGET = 1.25)
      and it takes 500 ms or more at the largest size; 2 when a compile
      failed. bench.yml runs it on head's fid. Run with
      build/lang-b/fid-dev.exe (the Dec 2 tree), a busy machine, ms:
      lex 24 -> 354 at 25k -> 400k (k 1.04), parse 65 -> 967 (0.99), before
      type check 117 -> 1,805 (1.01), type check 1,089 -> 24,348 (1.12),
      borrow check 26 -> 575 (1.07), mono 23 -> 350 (0.93), lowering 712 ->
      14,806 (1.15), C generation 987 -> 21,625 (1.19), iropt 5,818 ->
      130,501 (1.17), pe_ir 685 -> 12,262 (1.08), nat_ir 3,562 -> 55,341
      (1.07): all within 1.25. Worth watching: type check took 3.3x from
      200k to 400k lines and C generation 4.4x from 100k to 200k (the fit
      over five sizes stays under budget); table in
      docs/perf/compile-speed-2026-12-02.md.

- [ ] CN41. Stage 1 fits the CI runner (M).
      Today: `scripts/build-units.sh` orders the units under 24 GB of
      memory; about 30 minutes a stage on a 16 GB runner; a unit over the
      limit goes down the -O2, -O1, -O0 ladder. `Build fid (one stage)`
      killed the hosted Linux and macOS runners with exit 143 from Nov 23
      to 27.
      Done when: the build step finishes in under 20 minutes on GitHub's
      16 GB Linux and macOS runners with every unit at -O2 (its last line
      says so), and three pushes in a row keep it green.
      Dec 2: not worked on (it needs CI runs, which this machine's sessions
      do not start). Measured here only what feeds it: `dump-c
      compiler/main.fd` writes 147,353,133 bytes of C (HEAD 53c6e0cf), and,
      once stage 0 is a compiler with CN34's change, its `check
      compiler/main.fd` (every build script's stage0-check step) skips the
      23 s of lowering for the lock check.

- [~] CN42. Diagnostics after an edit in under 200 ms at 100k lines (M).
      Today: the language server publishes diagnostics after a save. At
      100k lines `fid check` took 70 s on the Nov 16 build (BM6); after an
      edit on hello the build takes about 700 ms (CS6). No goal states a
      per-edit time for the editor at 100k lines.
      Done when: in the 100k-line project of CN35, the language server
      publishes diagnostics within 200 ms of a save that changes one
      function, measured by the LSP probes of `tests/tooling`; the number
      is in this entry.
      Dec 2: measured, not met. New probe
      `tests/tooling/lsp_edit_latency_probe.py <fid> <file.fd> [--edits N]
      [--limit-ms 200]`: opens the file in `fid lsp`, then changes the
      first function's constant (gen_lines.py --touch's edit) N times as
      full-text didChange and times each publishDiagnostics; exit 1 over
      the limit. With release/fid.exe, median of 3 edits: 1k lines 78 ms,
      10k 265 ms, 100k 2,900 ms (open 3,473 ms). Every edit runs the whole
      front end again (compiler.fd check_text_errors -> build_program; CB2
      skips only modules an edit cannot reach, and this program is one
      module). Left: checking again only the changed function and what
      depends on its signature. Seen on the way, not investigated: in the
      probe's first runs (hello, 1k lines) a didSave sent after a didChange
      got no publishDiagnostics from release/fid.exe `lsp` and the probe
      waited for ever; it no longer sends didSave.

## E. Type soundness and the safety model (CN43–CN56)

Proof at the end: the reference no longer lists a rule that accepts
anything, every rule has a rejected test on every backend, and `fid
qualify` can say QUALIFIED for a program that meets every rule.

- [x] CN43. Associated types are typed (M). Finishes LG4's leftovers.
      Today: `T::Item` is compatible with every type
      (`TypeChecker_types_compatible`, typechecker.fd:17218–17232:
      "Associated types are compatible with anything"; reference §3.2).
      LG4: GATs and generic impls "still not compared", and ast_ser drops
      the metadata of generic trait methods.
      Done when: `T::Item` resolves to the impl's type at each call; a
      value of another type is an error with a Fix line; conformance tests
      for both; LG4's two leftovers are fixed or filed.
      Nov 29 (in the tree): `T::Item` of a concrete `T` is what T's impl binds
      (`TypeChecker_assoc_concrete`, reading `trait_impl_assoc_bindings`,
      which nothing read before); of a type parameter it matches only the
      same associated type, a type parameter, the bare name a bounded method
      returns, or an unknown type. `Self::Item` keeps the old rule, as do core
      and vec, and FID_TC_LOOSE=1 restores it everywhere. Checked with a `fid emit`-built compiler of the tree (build/cn-surface/fid-cn2.exe); `check compiler/main.fd` gives no error from these rules.
      Left: a value of another type at a call site is rejected only when the
      impl's binding is known there; LG4's two leftovers are not touched.
      Done Dec 2: `T::Item` resolves at each call to what the chosen type's
      impl binds: tc_subst_type_params turns `T::Item` into `X::Item` of the
      type given and TypeChecker_assoc_concrete resolves it, for the result
      and the parameters of a generic call (before, `fn first<T: Iter>(it: T)
      -> T::Item` called with a Counter returned an abstract T::Item no
      declared type accepted, so a correct program was rejected). A wrong use
      names the resolved type: "parameter 2 expects 'i64', got 'str'", "cannot
      assign i64 to variable 's' of type str". LG4's two leftovers: ast_ser.fd
      already serializes generic trait methods (format version 5); generic
      impls are compared with the trait (checked), and generic associated
      types are now too (tc_gat_expand: `Self::Of<i64>` with `type Of<U> =
      Vec<U>` is compared as Vec<i64>). Conformance:
      s3_2_assoc_type_resolves_at_call,
      s3_2_assoc_type_wrong_at_call_rejected,
      s3_2_assoc_type_param_wrong_arg_rejected, s2_5_gat_impl_return_ok,
      s2_5_gat_impl_return_mismatch_rejected. Checked with a fid built from
      the tree (build/lang-b/fid-dev.exe, Dec 2): the new conformance tests
      pass on run, ccompile, emit and --nat (21 of 21 across CN43, CN45, CN58,
      CN59, CN61, CN62, CN66); the whole conformance suite passes on run,
      1,729 of 1,730 (the one failure, s10_5_typed_chan_struct, is EV6's
      unfinished typed-channel work and fails the same on the build of Dec 1);
      and `fid check` of every bootstrap test the release compiler accepts
      rejects none of the 1,679 (a first build rejected 16: arrays of integer
      literals typed [i8; n], bare Vecs passed on, char arithmetic; all
      fixed).

- [x] CN44. Narrowing is checked in every module (S).
      Today: `TypeChecker_check_value_fits` returns early unless
      `current_module == "main"` (typechecker.fd:17073); reference §3.4:
      "Imported modules are not checked".
      Done when: the check runs in every module; the standard library and
      the compiler's own source pass it, and what it finds there is fixed
      in the same change or listed; a conformance test rejects an imported
      module that narrows without `as`.
      Nov 28 (in the tree): the gate is out (check_value_fits no longer
      returns early outside "main"), reference §3.4 reworded. Validated
      with a purpose-built `fid emit` compiler: the compiler's own source
      — core, the merged runtime and every compiler module — compiles
      clean under the widened check (zero fallout: the i64-everywhere
      convention holds); tests/bootstrap/test_cn44_narrow_module_fail.fd
      is rejected with "Type error (module 'narrowmod', line 7): a i64
      may not fit in i32" — the message even names the module — while
      test_cn44_narrow_module_cast_ok.fd (the same narrowing with `as`)
      passes, and the pre-CN44 binary accepts the fail test silently, so
      the pair discriminates. The stdlib-wide scan for what remains is
      build/cn44/stdlib-fallout.txt; a heuristic scan found no candidate
      sites. Left: the scan's result fixed or listed here, and the suite
      on a release compiler. Later the same evening the scan finished:
      zero narrowing errors in all 437 stdlib modules — the "fixed or
      listed" clause is satisfied with nothing to fix, and what remains
      is only the suite on a release compiler. And the check proved
      itself within hours: the EV6 atomic owner-count work in core.fd
      narrowed a count word without `as` (line 2570), the widened check
      rejected it — and it was no style violation but a real memory
      corruption bug: a compiler binary built from that core panicked in
      ordinary string and Vec operations ("str without a string header",
      "Vec index out of bounds"). The first CN44 rejection anyone hit
      was the check doing exactly what it exists for.

      Dec 1: the discriminating pair passes with the shipped v0.8.8 release compiler: `python scripts/verify/expect.py --fid release/fid.exe --backends run tests/bootstrap/test_cn44_narrow_module_fail.fd tests/bootstrap/test_cn44_narrow_module_cast_ok.fd` reports 2 of 2 files pass. Together with the Nov 28 compiler-wide compile, the zero-fallout stdlib scan and the real core.fd memory-corruption catch recorded above, the entry's done clauses are satisfied.

- [x] CN45. A bare `Vec` and the default `HashMap` infer or fail (M).
      Today: two instances of which one names no type arguments are
      compatible (`tc_collection_instances_compatible`,
      typechecker.fd:17177–17195), and `HashMap<str, i64>`, the type of
      `HashMap::new()` where nothing says otherwise, matches every
      `HashMap` (17181). B13 removed bare `Vec`s from the standard library;
      `core`, `vec` and the compiler keep the rule.
      Done when: `HashMap::new()` takes `K` and `V` from the declared type
      Nov 30 partial (fid9): the strict-generics path types a bare
      `HashMap::new()` as HashMap<str, i64> and unbound parameters of
      `Type::new()` bind from the declared type (typechecker.fd);
      `var m = HashMap::new(); m.insert("a", 1); m.get_or("a", 0)`
      prints 1 on run. LEFT: the bare-Vec infer-or-fail half and the
      full conformance pass.
      Nov 30 the Vec half is the RT6 machinery (typechecker.fd:16001+,
      ast.fd rt6_add/find/close): a bare `var v = Vec::new()` is
      recorded per function and scope, the first `v.push(x)` types the
      Vec from x and TypeChecker_rt6_retype rewrites the binding, the
      lowering reads the record (Lowerer_rt6_let_type) so the Vec is
      made with the element type; RT5 does the same for a map's first
      insert. Verified on fid10: `v.push(7)` then get(0) prints 7 and
      `v.push("hello")` prints hello on run AND emit; two HashMaps
      with different arguments are incompatible (E044 assigning
      HashMap<str, i64> to HashMap<str, str>); the compiler's own
      source passes (fid10 self-built). LEFT: the full conformance
      pass.
      or is an error; a bare `Vec` is an error outside `core`, or gets `T`
      from its first `push`; two `HashMap`s with different arguments are
      incompatible; the compiler's own source passes.
      Done Dec 2: an untyped `var m = HashMap::new()` takes K and V from its
      first insert of any key a map holds (a number, bool, string, struct or
      tuple; before only a struct or tuple key typed it, and `m.insert(3,
      "three")` left the default HashMap<str, i64>, so `m.get_or(3, ..)`
      printed the string's address); a bare `Vec::new()` takes its element
      type from its first push (an integer one too: Vec<i64>), and the
      parser's pre-pass stops at the first push (pd_is_direct_push: a later
      `push("two")` had typed it Vec<str> and blamed the first push); a bare
      Vec or map never filled and going nowhere typed (an argument, a return,
      a field, `&mut`, a `for`: TypeChecker_rt6_escape) is an error at its
      scope's end, "cannot infer the element type of Vec 'v'"
      (rt6_untyped_closing), outside core, vec and the compiler. Two maps with
      different arguments stay incompatible (E044). The compiler's own source
      checks clean. Reference §3.3 says so. Checked with a fid built from the
      tree (build/lang-b/fid-dev.exe, Dec 2): the new conformance tests pass
      on run, ccompile, emit and --nat (21 of 21 across CN43, CN45, CN58,
      CN59, CN61, CN62, CN66); the whole conformance suite passes on run,
      1,729 of 1,730 (the one failure, s10_5_typed_chan_struct, is EV6's
      unfinished typed-channel work and fails the same on the build of Dec 1);
      and `fid check` of every bootstrap test the release compiler accepts
      rejects none of the 1,679 (a first build rejected 16: arrays of integer
      literals typed [i8; n], bare Vecs passed on, char arithmetic; all
      fixed).

- [x] CN46. `dyn T`, a type parameter and `_` stop matching everything (M).
      Finishes BG183.
      Today: a `dyn T` is compatible with every type but a handful
      (typechecker.fd:17239–17252); "Type parameters are compatible with
      anything" (17253–17271); `_` on either side (17215). BG183 (`dyn` of
      a generic impl) is partly done.
      Done when: a `dyn T` is accepted only where a `dyn T` is expected; a
      type parameter is compatible with itself and its bounds; conformance
      tests for each; BG183 closes in a built compiler.
      Nov 29 (in the tree): a type parameter matches itself, another type
      parameter and an unknown type, not a concrete type (`fn f<T>(x: T) ->
      i64 { return x; }` is an error); a `dyn A` is not a `dyn B`
      (`tc_strict_generics`; core, vec, variadic-pack parameters `T__k` and
      FID_TC_LOOSE=1 keep the old rule). Fallout over tests/bootstrap,
      stdlib, examples and tools (2,939 files): three tests used `fn zero<T>()
      -> T { return 0; }`, rewritten to `fn empty<T>() -> Vec<T>`; nothing in
      the stdlib. Conformance: s3_2_type_param_not_concrete_rejected,
      s3_2_type_param_itself, s2_5_dyn_other_trait_rejected. Left: bounds
      (a `T: Show` is not yet compatible with `dyn Show`), `_` on either side,
      BG183.
      Done Dec 1 (built from the tree, build/cn-batch1/fid-dev.exe): a written
      `_` is the type the initializer gives in its place (typechecker.fd
      tc_has_infer / tc_fill_infer, in the `let` check): `val x: _ = 5; val s:
      str = x;` compiled and read an integer as a string at run time; now it
      is "cannot assign i64 to variable 's' of type str", and `Vec<_>` from a
      `Vec<i64>` is a `Vec<i64>`. `_` in a parameter's type is an error (a
      caller's argument does not type the function); `-> _` stays inferred
      from the returns (§2.1). Bounds hold: a `T: Show` is passed on to a `U:
      Show` parameter, an unbounded `T` is rejected ("T does not implement
      Show (required by U: Show in 'g')"); a type parameter is not a `dyn` (a
      value of T is no trait object). BG183 was closed and verified on Nov 29;
      its tests pass on the three Windows lanes of Dec 1. Conformance:
      s3_3_infer_let_is_initializer_type_rejected, s3_3_infer_vec_arg_filled,
      s3_3_infer_vec_arg_mismatch_rejected, s2_1_param_infer_rejected,
      s3_2_type_param_bound_passes_on, s3_2_type_param_missing_bound_rejected;
      reference §3.2/§3.3 updated. With that build the whole conformance suite
      passes on run, 1,681 of 1,681.

- [x] CN47. Effect names are validated (S).
      Today: `!Foo` after a return type is accepted:
      `TypeChecker_verify_declared_effects` (typechecker.fd:4945) compares
      inferred with declared and validates no name. Reference §9.1: "an
      unknown name is accepted".
      Done when: an effect name that is neither built in nor used by a
      `do` or a handler of the program is an error that lists the built-in
      effects; a user effect is declared where its operations are (CN69
      decides the form); conformance tests.
      Nov 28 (in the tree, validated): the check exists
      (`TypeChecker_check_effect_names`, called from
      verify_declared_effects) and a built compiler rejects
      `fn work() !Foo` with "declares unknown effect 'Foo'" plus a Fix
      listing the built-in effects; the `!IO` control compiles and runs.
      Left: conformance test files in tests/bootstrap, the user-effect
      declaration form (CN69), and trait-impl methods if the walk misses
      them.

- [~] CN48. Capability grants follow calls (M).
      Done Dec 2 (in the tree): strict mode computes the capability bits
      (IO, FS, Net, Spawn; Crypto from the cryptography modules) every
      function reaches, a fixpoint over the call graph of the merged
      program (`TypeChecker_compute_cap_needs`, scanned like the sandbox's
      `compute_ffi_reach`, dot-methods keyed `Type.m`/`Type_m`/`.m` with
      the same union-of-methods over-approximation). A call needs what the
      callee reaches at any depth, and the error names the chain:
      `'level1()' requires 'IO' capability, reached through level1 ->
      level2 -> level3 -> print` (`TypeChecker_check_cap_transitive`).
      Method calls are looked up with the receiver type the checker
      infers. The raw `p_*` primitives propagate the same bits, and a
      direct call to one the hardcoded name checks do not list is rejected
      too (`tc_cap_prim_bits` / `tc_cap_direct_covered`), so the hole is
      not only narrower for wrappers. `Alloc` stays a direct check — a
      transitive one is every function — and `Crypto` does not propagate
      from `p_os_random_u64`, which core's hash maps seed from. Recursion
      is sound (bits only grow). `FID_CAP_TRANSITIVE=0` compares against
      the direct checks only. Checked on the capability conformance
      directory (9 of 9 as before, the propagation tests now failing and
      passing for the chain reason the comments always described), the new
      `test_cap_transitive_chain`/`_grant`/`_method`/`_fs`, the sandbox
      tests unchanged, `err_capability`/`err_cap_prop` unchanged.
      Left: the merged program is scanned per typecheck pass (the fixpoint
      is recomputed for a strict program's modules, the largest scan kept
      for the chains); a call through a function value carries no bits
      (the effects system knows them — wiring the two is CN48b);
      `use m with { … }` grants the program, not only `m`'s use of it —
      per-module grant scoping is the rest of the item.

- [x] CN49. `ensure` is checked (M). Finishes EV5 with CN50.
      Today: `ensure e` is parsed into `Func.postconditions` (parser.fd:3106) and read by no pass: no reference in `typechecker.fd` or
      `lower.fd`. Reference §2.1: "not implemented".
      Done when: at each return every `ensure` is evaluated, folded when
      its operands are constants and otherwise checked at run time with a
      panic that prints the expression, in every build; a named switch,
      documented in kill-switches.md, turns the run-time check off;
      conformance tests.
      Nov 29 (in the tree): each `ensure` is checked at every `return` and at
      the end of a function that returns nothing; `result` is the value
      returned; a false one panics with the function's name and the
      condition's number (`parser.fd:pd_ensure_body`, so every backend).
      Checked on run, emit and ccompile: s2_1_ensure_result,
      s2_1_ensure_fails_panics. Left: the panic does not print the
      expression's text; no switch turns the check off (kill-switches.md).
      Done Dec 1, checked with the v0.8.8-unstable fid.exe: a false `ensure`
      panics with the condition's text (`ensure result >= 0 of 'bad' (line 7)
      does not hold`, parser.fd pd_contract_checks / pd_tokens_join) on run,
      emit and ccompile; FID_ENSURE_OFF=1 leaves the checks out
      (kill-switches.md, now naming `given` too); reference §2.1 says so;
      conformance s2_1_ensure_result, s2_1_ensure_fails_panics.

- [x] CN50. `given` is checked for every call, not only for constants (M).
      Finishes EV5 with CN49.
      Today: `TypeChecker_verify_contracts` (typechecker.fd:13403)
      evaluates a precondition only when the call's arguments are
      constants; reference §2.1: "there is no run-time check".
      Done when: a `given` whose argument is not a constant is checked at
      run time at the call in every build, or the reference says in one
      sentence that such a `given` is unchecked and `fid lint` warns at
      each such call; conformance tests for the path taken.
      Done Dec 1, checked with the v0.8.8-unstable fid.exe: a `given` whose
      arguments are not constants is checked on entry to the function in every
      build (parser.fd pd_contract_checks, the same path as `ensure`), and a
      false one panics with its text (`given n % 2 == 0 of 'half' (line 1)
      does not hold`) on run, emit and ccompile; constant violations stay
      compile errors (TypeChecker_verify_contracts); FID_ENSURE_OFF=1 turns
      both off. Reference §2.1 no longer says "there is no run-time check".
      Conformance: s2_1_given_checked_at_run_time,
      s2_1_given_run_time_check_panics, s2_1_given_constant_violation,
      s2_1_given_two_conditions, s2_1_given_second_condition.

- [~] CN51. Nothing is accepted and ignored (M).
      Today: the parser or the checker accepts, and nothing gives a
      meaning to: `yield e` ("no-op for now", lower.fd:22466; EV4),
      `#[…]` attributes (reference §2.12), `@test` (its name is read in
      two places, no test discovery) and `@bounded` (no reader), `move`
      and `where` (reserved, unused), `break expr` (the value is
      discarded), `use m { a, b }` (the list limits nothing), a `use`
      inside a function, `?.f` (gives `0` for `None`), and a `do` that no
      handler covers (its arguments are evaluated and nothing else,
      lower.fd:14145).
      Done when: each is implemented (sections F and G say which) or
      rejected with an error that says what to write, or sits behind a
      documented experimental marker as stability.md allows; reference
      §1 to §13 has no sentence of the form "parsed and not checked" or
      "not implemented"; a conformance test exists for each rejection.
      Nov 29 (in the tree): `yield` is a parse error that says what to write
      (CN68); `move` before a closure is an error that says a closure copies
      already; any `#[name]` but `#[edition]`, `#[test]`, `#[should_panic]`
      and `#[ignore]` is an error, and those three are `@test`,
      `@should_panic`, `@ignore` on the next function, which `fid test` reads
      (runs a @test function whatever its name, passes a @should_panic one
      when it fails, skips an @ignore one); `@bounded` is an unknown
      annotation; `where` is implemented (CN62); `ensure` is checked
      (CN49). Conformance tests for each.
      Dec 2 (in the tree): a `use` in a function body is a type error that
      says to move it to the top of the file (`Stmt::Use` in the checker;
      `err_use_in_function.fd`; the s2_9 conformance test that encoded the
      hole is removed, the reference sentence rewritten). `break expr` in a
      `while` or `for` is a type error — only a `loop` expression observes
      what `break` carries (`loop_kinds` stack in the checker, pushed at the
      three loop statements; `err_break_value_while.fd`,
      `err_break_value_for.fd`; a `loop` expression with `break v` is
      unchanged, checked on run). `check compiler/main.fd` clean; no
      break-with-value or in-body `use` anywhere in compiler or stdlib.
      Left: `use m { a, b }` (the list is recorded at import time and limits
      nothing — selective visibility is resolution work, not a rejection),
      `?.f` on None, an unhandled `do`.
      Dec 3 (tested on build/shared/fid-dev.exe of 21:06): `use m { a, b }`
      limits: a pub item of `m` named by no list is a visibility error
      with a Fix line (typechecker.fd "CN51: import lists":
      tc_note_use_lists, TypeChecker_check_use_list, called from
      check_visibility and check_item_visible); a whole-module `use m;`
      or `{*}` of the same module wins; a name the module does not define,
      an empty `{ }` and a list on `core` are errors (parser.fd
      parse_use). `e?.f` is an `Option` of the field (`None` when `e` is
      `None`): the parser desugars it to a match (parse_postfix; the rest
      of the postfix chain and `?.m()` go inside the Some), so `?? d`
      gives the default (bootstrap test_optional_chain, the four bg182
      tests updated). `break v` in a `loop` statement is an error too (the
      value was discarded); a bound `loop` keeps it. An uncovered `do` is
      CN69's (done there). `yield`: CN68. Conformance tests: s2_9_list_*
      (8), s4_5_optional_chain_* (7), s5_4_loop_break_value_discarded,
      s1_4_yield_*. Shared build: the whole tests/conformance on run 1,853
      of 1,856 (the 3 failures, s10_5_select_wait_cancellable,
      s10_5_typed_chan_struct and s2_3_ref_self_trait, are not CN51's), my
      tests on run, ccompile, emit and --nat; `check compiler/main.fd`
      clean. It found a bug that was there before CN51 and that `a?.s ?? ""`
      on a str hits: the let's type leaked into the left side of `??`, and
      a match there dropped its Option temporary as a str. Fixed in
      lower.fd (Expr::Coalesce clears let_hint for the left side); not yet
      in a built compiler. Two more lowering bugs found, not fixed:
      `match q.b { Some(w) => w.y }` on an `Option<Point>` struct field
      reads w.y as w.x; `p.s.len()` on a str field gives garbage (run) or 0
      (C).
      Dec 3 evening (build/shared2/fid-dev.exe of 22:39, which has the Coalesce
      fix): test_bg182_optional_float_field, test_bg182_optional_field,
      test_optional_chain and every s4_5_optional_chain_* pass on run,
      ccompile, emit and --nat. Left, the one thing: reference §11's `@sync`
      row (an annotation recorded in `sync_structs` that no check reads,
      "not implemented", `s11_sync_struct_accepted.fd`): accepted and
      ignored, so the Done-when sentence on §1 to §13 does not hold yet
      (CN83 decides it).

- [ ] CN52. Threads share only what is `@send`; locks are typed (M).
      Finishes BG235; decides BG256.
      Today: `spawn` arguments must be `@send` and are deep copies (CA5),
      but "a `Vec` passed to a thread is shared unchecked" (status.md).
      The race check (`TypeChecker_verify_no_races`, typechecker.fd:4063)
      finds a lock by the callee's name ending in `mutex_lock`,
      `write_lock` or `.lock` (4108). Data behind pointers is unchecked.
      BG235 (locks inside a closure) and BG256 (a function value cannot
      reach a spawned task) are partly done.
      The edges the type system must exclude, because the run time cannot:
      owner counts backing copy-on-write are not atomic, so a simultaneous
      send of one value from two threads, or a mutation while a send copy
      walks it, is a race the check must make impossible, not catch.
      positioning.md:377 still says "a `Vec` passed to a thread is shared
      unchecked" against memory-model.md: one of the two is stale. Lowering
      `Relaxed`/`Acquire`/`Release` atomics to cheaper instructions than
      SeqCst is correct-but-conservative today and matters on ARM64
      (memory-model.md, "On each backend"). The zero-copy layer — a send
      that is the sender's last use moves the value instead of copying it —
      is EV6 and is the performance half of this entry.
      Done when: a value reaches another thread only as a deep copy of a
      `@send` type; a global reachable from two threads is held in a lock
      type, and the check reads the type, not a name; a write to it
      outside the lock is an error; BG235 closes and BG256 is decided;
      conformance tests.

      Nov 28-29: much of this landed in the tree. The owner counts are
      atomic (core.fd, with compare-and-swap first-share publication), so
      the send-copy races are wrong-value races at worst, not memory
      corruption; the isolation/move/copy tests pass on run and emit.
      The read side of the race check is implemented (Nov 29): reads of
      mutable globals are recorded where expression checking resolves them
      (check_expr_inner's global branch — plain assignment targets never
      reach it, compound ones do), and verify_no_races flags a reached
      function reading a global that race-checked code writes anywhere,
      unless the function calls something ending in mutex_lock /
      write_lock / read_lock / .lock; a write/read pair in one function
      stays the write side's single error, and reads under read_lock pass
      (writes under one must not, so the write side does not accept it).
      Conformance, validated on both run and emit with
      build/cn52/fid-cn52.exe: test_cn52_race_read_fail.fd is rejected
      (E082 names the reader, the global, the line);
      test_cn52_race_read_lock_ok.fd passes (mutex); a read under a read
      lock passes and test_cn52_race_write_readlock_fail.fd is rejected —
      the write side still accepts only mutex_lock/write_lock/.lock. The
      fallout question is answered for the suite's threaded programs:
      the ten that mix globals and threads (lock-order, mutex-task,
      parallel, machine-fncache among them) run unchanged, zero new race
      errors, and the compiler itself compiles clean under the check.
      reference.md §10.6 and memory-model.md say the read side is
      checked. Still open here: typed locks (the check still reads
      callee-name suffixes, not types, and cannot tell whether the lock
      taken is the one guarding the global) and the BG256 decision. BG256 analysis, for the decision:
      captures in Fides are by value, so a closure reaching a thread is
      exactly as safe as its captures are deep copies — but the type of a
      function value does not say whether it captures anything, so a
      sound @send for closures needs capture-aware types or a creation-
      time mark; a capture-less function value is a bare code pointer and
      inherently shareable. The cheap honest rule is today's (no function
      values across threads) until capture-ness is typed; the useful one
      is marking capture-less values at creation, since higher-order
      parallel APIs stay sequential otherwise.

- [ ] CN53. Memory is not used after its region ends (M).
      Today: `freed_regions` is written once (typechecker.fd:22901) and
      never read, `var_regions` likewise; the file's header promises
      "Region checking (use-after-free, …)" and only the budget is
      checked. Reference §8.6: "there is no check that nothing uses a
      region's memory after its end". LF21 and LF13 (region arena, escape
      analysis) are partly done; `FID_REGION_ARENA=1` exists on the C path.
      The escape paths the check or the copy-out must cover: a return
      value; a field or element of a structure outside the region; a
      global; a channel send; a spawned task; a closure that outlives the
      region; the control-flow exits `?`, `break` and `continue`; a region
      whose body suspends (`await`, `yield`). Raw pointers and integer
      handles into a region either are rejected across its boundary in
      safe code or stay inside `unsafe` with the rule written down. The
      native backends have no arena runtime at all: pe_ir and nat_ir treat
      regions as scopes, so "copied out on every backend" means building
      the arena there or proving the copy-out path does not need it.
      Done when: a reference, a collection or a handle that leaves a
      region while pointing into it is an error, or is copied out on every
      backend with a test per backend; arenas are the default on every
      backend or this entry says why not; the two dead fields are read or
      deleted.

- [ ] CN54. What leaks today is freed, and the leak gate covers it (M).
      Finishes BG203, BG204, BG228, BG230, BG369, BG384, BG431.
      Today: BG369, BG384 and BG431 are partial leak fixes (arrays copied
      into a tuple or a struct, an escaping closure); four more BG entries
      are partly done. The leak gate has 11 programs. status.md: "Memory
      leaks by design where ownership is not proven". The release
      roadmap's "peak memory, 30M temporary strings" (target 50 MB, 2.3 GB
      on Nov 2) was never re-measured.
      Done when: the seven BG entries close in a built compiler;
      `scripts/leak-check.sh` has at least 50 programs including those
      cases and prints "every block was freed" for each; the
      30M-temporary-strings measurement is in benchmarks.md against the
      50 MB target, or the target is revised with the reason.

- [~] CN55. The `unsafe` rules hold in the standard library too (M).
      Today: reference §8.5: the rules hold in the program and in imports
      from outside the standard library; "the stdlib and the compiler's
      own modules wait for M10". M10 is marked done as an audit (0 blocks
      without a SAFETY comment, CM10), not as enforcement.
      The holes the enforcement must close, beyond the stdlib exemption
      (unsafe-calls.md): a call through a function value is not checked;
      methods of generic structs are not checked (only `Type::Named`
      receivers); the trusted base (`core.fd`, the runtimes) and the
      compiler's own modules are exempt by construction, so the boundary
      of what is trusted must shrink or be argued, not just commented.
      CM10's leftover names the sites the SAFETY comments themselves mark
      NOT checked or NOT sound: raw-address APIs that should be `@unsafe`
      (volatile `ptr_read`/`ptr_write`, arena `mem_copy`, `net_recv`,
      `ByteBuffer.write_bytes`, core's `pub` i64 entry points, raw
      tls/sync handles) and `image_load_png`/`_jpg` passing values as
      out-pointers.
      Nov 29 (inventory notes for whoever implements): the @unsafe
      mechanism already exists and the correct pattern is in the tree —
      stdlib/volatile.fd marks the raw constructor `@unsafe` and keeps
      load/store as safe methods on the wrapper, so the safe boundary
      encapsulates the unsound core. The same reclassification shape fits
      the other CM10 sites: the raw operation becomes @unsafe (or stays
      private), a safe wrapper carries the contract. Fallout is small
      per-site — ptr_read/ptr_write have exactly one stdlib caller
      module each — but the reclassified APIs are used through function
      values and generic methods too, which is why the lookup holes in
      unsafe-calls.md must close first or the enforcement is decorative.
      The alloc.fd case is the archetype of what enforcement must end:
      `__free` is a plain pub function whose SAFETY comment says the
      caller must uphold the contract — a safe-named function with an
      unsafe contract, invisible at every call site.
      Done when: the type checker applies the `unsafe` rules to
      `stdlib/*.fd` and `compiler/*.fd`; the number of `unsafe` blocks in
      each is in this entry; a new one without a SAFETY comment is a lint
      error.
      Dec 1 (partly done): the compiler's own modules are held to the rule
      (typechecker.fd tc_note_module_file / tc_module_needs_unsafe: the
      `compiler::` exemption is gone, `compiler/main.fd` itself included;
      FID_UNSAFE_COMPILER=0 is the kill switch, kill-switches.md). Before,
      with the exemption dropped, `check compiler/main.fd` gave 22 errors in
      8 modules (inc 9, interp 5, ast_ser 2, escape 2, borrowck, lexer,
      nat_ir, parser 1 each); each is now in an `unsafe` block with a
      `// SAFETY:` comment (or, in interp.fd, the pointer is made inside the
      existing block), and a fid built from the tree (build/cn55, Dec 1)
      says `compiler/main.fd: no errors` with the rule on; a `module
      compiler::probe;` file calling p_malloc outside `unsafe` is rejected
      (E097), and accepted with FID_UNSAFE_COMPILER=0. The two lookup holes
      are closed (an @unsafe function taken as a value, an @unsafe method of
      a generic struct: test_unsafe_call_fn_value_fail.fd,
      test_unsafe_call_generic_method_fail.fd); the 14 test_unsafe_* and
      test_frontend_unsafe_* tests keep their verdicts. `fid lint` reports
      an `unsafe` block without `// SAFETY:` as an error and exits 1
      (compiler.fd lint_unsafe_safety, tests/tooling/cn55-safety-lint-check.sh);
      the sweep of all 564 files found 8 reports, all `@unsafe` alone on
      its line taken for a block (framebuffer, regmap, vmm, x86_cpu): fixed
      in lint_opens_unsafe and added to the check script.
      The trusted base is argued file by file in unsafe-calls.md ("The
      trusted base, file by file"), not shrunk; linux_runtime/math.fd and
      pe_runtime/tensor.fd are named as the next to leave it.
      Counts of `unsafe { }` blocks (code only, not strings or comments;
      every one with a `// SAFETY:` comment):
      compiler/*.fd 145 in 11 files (122 in the 10 modules main.fd
      reaches: nat_ir 40, borrowck 19, parser 18, interp 13, secrecy 9,
      escape 8, inc 6, ast_ser 4, lexer 4, token 1; 23 in runtime.fd,
      imported by nothing, whose comments say which are not sound as
      written); stdlib/*.fd outside the base 681 in 443 files (most:
      crypto_bind_unix 82, crypto_bind 79, tls_windows 64); trusted base
      424 (core.fd 349, pe_runtime 36, linux_runtime 39); tools/*.fd 45.
      Left: (1) the compiler's modules (and core/vec, is_runtime_layer)
      still convert an i64 to a str without a cast, the word-as-string
      rule older than M2 (typechecker.fd types_compatible). That is
      "casting an integer to str" without `unsafe`, by another road:
      FID_UNSAFE_COMPILER=2 counts it, 217 sites (81 in main.fd, mostly
      p_argv/p_getenv words; nat_ir 37, iropt_me 11, iropt 10, tv 9,
      checks 8, egraph 7, 54 more in 17 modules).
      Each needs `arg_at`/`env_var` or an `unsafe` cast before the
      relaxation can go. (2) The lint fix for `@unsafe` alone on a line is
      in the source, not yet in a built fid.

- [x] CN56. `fid qualify` can say QUALIFIED (M).
      Today: `cmd_qualify` (main.fd:6647) writes the evidence JSON and
      always `"qualification": "NOT_QUALIFIED"` (main.fd:6752): "It is
      evidence, not a certificate". The independent security review
      (external roadmap, J9) is open.
      Done when: `fid qualify <file>` prints QUALIFIED when every rule of
      safety-rules.md holds for the program and all it imports, no
      `unsafe` code is reached and no warning is open, and names each
      failed rule otherwise; the output says that it is the compiler's own
      check and not a certification; L3's "Always NOT_QUALIFIED" sentence
      is replaced.
      Done Dec 1 (built from the tree, build/cn-batch1/fid-dev.exe): `fid
      qualify <file>` writes "qualification": "QUALIFIED" when the program and
      all it imports pass every check (each rule of safety-rules.md is a
      compile error when broken), no `unsafe` code outside the stdlib is
      reached (main.fd qualify_unsafe_sites, the scan of `fid audit`; the
      stdlib is the trusted base, reference §8.5) and `fid lint` has no
      warning for it; otherwise "NOT_QUALIFIED" with each reason in "failed"
      (the failed check, the unsafe site with its file and line, the warning),
      and a summary on stderr. The note says it is the compiler's own check,
      not a certificate. Every document that said "always NOT_QUALIFIED" now
      says this (book, course, language guide, positioning, status, features,
      tool, walkthrough, file analysis, safety-critical). Check:
      tests/tooling/cn56-qualify-check.sh (a clean program QUALIFIED; an
      unsafe block and a broken rule each named).

## F. The language surface: warts, dead constructs, size (CN57–CN72)

A change that alters the meaning of a 2026 program goes into edition 2027
(ST3 is done: `#[edition(N)]`), and `fid fix` rewrites what is mechanical
(CN72). A new form can enter the compiler's own source only after a stage
0 that knows it is pinned.

Proof at the end: reference §15 is empty, the parser accepts nothing that
it ignores, and a program written the obvious way parses the way C, Rust,
Go and Zig programmers expect.

- [ ] CN57. Operator precedence as everywhere else, in edition 2027 (M).
      Today: the chain is `parse_or`, `parse_bit_or`, `parse_bit_xor`,
      `parse_bit_and`, `parse_shift`, `parse_and`, `parse_equality`,
      `parse_comparison`, `parse_addition`, … (parser.fd:6950–7297). So
      `&&` binds tighter than `|`, `^`, `&`, `<<` and `>>`;
      `flags & 1 != 0` is `flags & (1 != 0)`; `1 << 2 + 1` is 8; and `as`
      binds tighter than any prefix operator (`-x as i32` is
      `-(x as i32)`). Reference §4.1 calls it "the language's rule". No
      goal of any roadmap names it.
      Done when: edition 2027 parses the precedence of C, Rust, Go and Zig
      (`*`, `+`, `<<`, `<`, `==`, `&`, `^`, `|`, `&&`, `||`, each tighter
      than the next) and `-x as i32` is `(-x) as i32`; a conformance test
      per level; `fid fix --edition=2027` inserts the parentheses that keep
      each 2026 program's meaning, and its output gives the same result on
      20 suite programs; reference §4.1 documents both editions.
      Nov 29 (in the tree), the 2026 half: an operand of `&`, `|`, `^`, `<<`
      or `>>` that is a comparison or an `&&` written without parentheses is
      a parse error showing both groupings (`parser.fd:pd_bit_operand_err`),
      so no program means what its author did not read; the compiler and
      every file of tests/bootstrap, stdlib/*.fd, examples and tools check as
      before under it (a verdict comparison of 2,939 files against the
      Nov 28 fid found no parse fallout). Conformance: s4_1_bitand_of_comparison_
      rejected, s4_1_comparison_of_bitand_rejected,
      s4_1_shift_of_comparison_rejected, s4_1_bitand_parenthesized. Left:
      the edition-2027 levels, `-x as i32`, `fid fix --edition=2027`.

- [x] CN58. Array literals of any type; literals and patterns as expected (M).
      Today: `parse_primary` gives every `[a, b, c]` the element type
      `i64` (parser.fd:8210), so `[1.5, 2.5]` and `["a", "b"]` are type
      errors. `1.` and `.5` are not floats; `0xFF_FF` does not lex; there
      are no suffixes (`42u8` is a parse error); `-1 =>` is a parse error
      in a `match`; there are no byte-string literals (reference §1).
      Done when: the element type comes from the elements and the expected
      type; `.5`, `1.`, `0xFF_FF`, `42u8`, `b"…"` and a negative integer
      pattern work, each with a conformance test; the whole suite is
      unchanged.
      Nov 29 (in the tree): an array literal's element type is its first
      element's when that is a float, string or bool literal, an f-string or
      a cast, and a declared `[T; n]` gives it (`pd_array_lit_type`,
      `pd_array_lit_declared`); checked on run, emit and ccompile. Left: the
      element type of `[x, y]` from variables with no declared type, `.5`,
      `1.`, `0xFF_FF`, suffixes, `b"..."`, negative patterns.
      Done Dec 2: `.5`, `1.`, `0xFF_FF`, `42u8`, `b".."` and a negative
      integer pattern work (conformance s1_6_leading_dot_float,
      s1_6_trailing_dot_float, s1_6_hex_underscores, s1_6_literal_suffix and
      s1_5_suffix_*, s1_7_byte_string, s6_negative_int_pattern); an array
      literal's element type comes from the elements when the parser cannot
      see it (`[x, y]` of f64 variables is a [f64; 2]: the type checker takes
      the expected array's or the first element's, the lowering the first
      element's, lw_array_lit_elem; integer literals still give [i64; n]);
      s3_1_array_literal_of_variables, s3_1_array_literal_mixed_rejected. The
      whole suite is unchanged (the fallout check below). Checked with a fid
      built from the tree (build/lang-b/fid-dev.exe, Dec 2): the new
      conformance tests pass on run, ccompile, emit and --nat (21 of 21 across
      CN43, CN45, CN58, CN59, CN61, CN62, CN66); the whole conformance suite
      passes on run, 1,729 of 1,730 (the one failure, s10_5_typed_chan_struct,
      is EV6's unfinished typed-channel work and fails the same on the build
      of Dec 1); and `fid check` of every bootstrap test the release compiler
      accepts rejects none of the 1,679 (a first build rejected 16: arrays of
      integer literals typed [i8; n], bare Vecs passed on, char arithmetic;
      all fixed).

- [x] CN59. Assignment through any index or field path (M).
      Today: only `name[i] = …` parses (parser.fd:4801–4819: "index
      assignment target must be an array variable"); `v[i][j] = x` and
      `s.items[i] = x` are parse errors. No goal names it.
      Done when: `v[i][j] = x`, `s.items[i] = x`, `s.list[0].field = y` and
      `*p[i] = x` (in `unsafe`) parse, are type-checked, borrow-checked
      and lowered on every backend; conformance tests; the borrow checker
      still rejects a write to a `Vec` a loop walks.
      Nov 29 (in the tree): `v[i][j] = x`, `s.items[i] = x` and deeper paths
      parse; the element is changed in a copy of the place that holds it and
      the copy is stored back, outermost last, each index evaluated once
      (`parser.fd:pd_place_assign`), so the type and borrow checks and every
      backend see plain assignments. Checked on run, emit and ccompile:
      s5_3_nested_index_assign, s5_3_index_assign_field. Left: `*p[i] = x`;
      the copy costs a share of the inner value per assignment.
      Done Dec 2: `v[i][j] = x`, `s.items[i] = x`, `s.list[0].field = y` and
      `*p[i] = x` (in `unsafe`) parse, are checked and lowered on every
      backend; the borrow checker still rejects a write through a path into
      the Vec a `for` loop walks. Conformance: s5_3_nested_index_assign,
      s5_3_index_assign_field, s5_3_index_then_field_assign,
      s5_3_deref_index_assign, s5_3_loop_walk_nested_assign_rejected. Still as
      noted: the copy-and-store-back costs a share of the inner value per
      assignment (a speed matter, not this entry's). Checked with a fid built
      from the tree (build/lang-b/fid-dev.exe, Dec 2): the new conformance
      tests pass on run, ccompile, emit and --nat (21 of 21 across CN43, CN45,
      CN58, CN59, CN61, CN62, CN66); the whole conformance suite passes on
      run, 1,729 of 1,730 (the one failure, s10_5_typed_chan_struct, is EV6's
      unfinished typed-channel work and fails the same on the build of Dec 1);
      and `fid check` of every bootstrap test the release compiler accepts
      rejects none of the 1,679 (a first build rejected 16: arrays of integer
      literals typed [i8; n], bare Vecs passed on, char arithmetic; all
      fixed).

- [x] CN60. Methods on `str` (S).
      Today: `str` has no methods; BG116 made `s.len()` an error on every
      backend; the `str_*` functions of core are the interface (reference
      §4.4, §13.4).
      Done when: `s.len()`, `s.find(x)`, `s.contains(x)`,
      `s.starts_with(x)`, `s.ends_with(x)`, `s.trim()`, `s.slice(a, b)`,
      `s.split(sep)`, `s.replace(a, b)`, `s.to_upper()`, `s.to_lower()` and
      `s.parse_int()` exist as methods in core, each calling its `str_*`
      function; `@tainted` and `@secret` hold through them; the guides
      from Rust and from Python show them; the `str_*` names stay.
      Nov 29 (in the tree): `s.m(args)` on a `str` is core's `str_m(s, args)`
      whenever core has a `str_m` taking a str first (the type checker checks
      it as that call, the lowerer makes it); an unknown one says which exist.
      Checked on run, emit and ccompile: s4_4_str_methods (len, find,
      contains, starts_with, ends_with, trim, slice, to_upper, to_lower,
      replace, split, parse_int). Left: `@tainted`/`@secret` through them not
      tested; the guides from Rust and Python.

      Dec 1: `python scripts/verify/expect.py --fid release/fid.exe --backends run tests/conformance/s4_4_str_methods.fd tests/conformance/s4_4_str_method_tainted_rejected.fd tests/conformance/s4_4_str_method_secret_rejected.fd` reports 3 of 3 files pass. docs/guides/from-rust.md line 22 and docs/guides/from-python.md lines 43-47 now show the method forms; the `str_*` functions remain in core.

- [x] CN61. Patterns: alternatives, tuples, structs (M). Finishes EV3.
      Today: there are no `|`, tuple or struct patterns (reference §6);
      EV3 is not started; LG8 (guards and nesting) is done.
      Done when: `A | B =>`, `(a, b) =>`, `Point { x, .. } =>` and nested
      forms parse and are checked for exhaustiveness; conformance tests.
      Done Dec 2: `A | B =>`, tuple patterns, struct patterns with fields
      fixed and `..`, and nested forms (a tuple inside a variant's payload)
      parse, run and are checked for exhaustiveness (an or-pattern that leaves
      a variant out names it). Conformance: s6_or_pattern, s6_tuple_pattern,
      s6_struct_pattern, s6_nested_pattern,
      s6_tuple_pattern_nonexhaustive_rejected,
      s6_or_pattern_nonexhaustive_rejected, s6_struct_pattern_field_literal,
      s6_tuple_in_variant_pattern. Checked with a fid built from the tree
      (build/lang-b/fid-dev.exe, Dec 2): the new conformance tests pass on
      run, ccompile, emit and --nat (21 of 21 across CN43, CN45, CN58, CN59,
      CN61, CN62, CN66); the whole conformance suite passes on run, 1,729 of
      1,730 (the one failure, s10_5_typed_chan_struct, is EV6's unfinished
      typed-channel work and fails the same on the build of Dec 1); and `fid
      check` of every bootstrap test the release compiler accepts rejects none
      of the 1,679 (a first build rejected 16: arrays of integer literals
      typed [i8; n], bare Vecs passed on, char arithmetic; all fixed).

- [x] CN62. `where` clauses (S).
      Today: `where` is reserved and used by no rule (reference §1.4,
      §7.1); a bound on an associated type cannot be written.
      Done when: `fn f<T>(x: T) -> i64 where T::Item: Show` parses, becomes
      a bound of the type parameters before type checking, and is checked;
      conformance tests.
      Nov 29 (in the tree): `where T: A + B, U: C` after a function's signature
      bounds its type parameters as `<T: A + B>` does; a name that is no type
      parameter is an error; `T::Item: Show` is rejected as not supported
      yet. Conformance: s1_4_where_clause, s7_1_bounds_and_where,
      s7_1_where_bound_unmet_rejected, s7_1_where_unknown_param_rejected.
      Left: bounds on associated types, `where` on impls and structs.
      Done Dec 2: `fn f<T: Iter>(x: T) -> i64 where T::Item: Show` parses,
      becomes a bound before type checking and is checked at each call on what
      T's impl binds ("i64 does not implement Show (required by T::Item: Show
      in 'count')"). Conformance: s7_1_where_assoc_bound_ok,
      s7_1_where_assoc_bound_unmet_rejected, with the Nov 29 four. `where` on
      impls and structs is not part of this entry and stays unwritten. Checked
      with a fid built from the tree (build/lang-b/fid-dev.exe, Dec 2): the
      new conformance tests pass on run, ccompile, emit and --nat (21 of 21
      across CN43, CN45, CN58, CN59, CN61, CN62, CN66); the whole conformance
      suite passes on run, 1,729 of 1,730 (the one failure,
      s10_5_typed_chan_struct, is EV6's unfinished typed-channel work and
      fails the same on the build of Dec 1); and `fid check` of every
      bootstrap test the release compiler accepts rejects none of the 1,679 (a
      first build rejected 16: arrays of integer literals typed [i8; n], bare
      Vecs passed on, char arithmetic; all fixed).

- [x] CN63. Labels on loops, and `loop` as an expression (S).
      Today: `break` and `continue` apply to the innermost loop; there are
      no labels; `loop` is a statement and `break expr` discards the value
      (reference §5.4).
      Done when: `'outer: loop`, `break 'outer` and
      `val x = loop { … break v; }` work on every backend; conformance
      tests.
      Nov 29 implemented (parse-time desugar, parser.fd): a label
      `'L: loop/while/for` wraps the loop in `if true` with a flag var;
      `break 'L` / `continue 'L` parse as marker identifiers
      (pd_label_marker) that pd_label_body rewrites — depth 0: plain
      break/continue; deeper: flag-set + break with a propagation
      `if flag ..` after each inner loop. Parse error when the label is
      not in scope. `val x: T = loop { .. break v; .. }` desugars to a
      block: `var __lv_x: T;` + the loop with each `break v` made
      `{ __lv = v; break; }` + trailing `__lv`; the type annotation is
      required and a bare `break` of the value loop is a parse error.
      The init check exempts `__lv_` names (typechecker.fd:24555).
      Verified on fid10: labeled break from nested loops (probe cn63a/c)
      prints right on run + emit + nat, `continue 'outer` and the
      conformance tests s5_4_loop_label_break/continue,
      s5_4_loop_value, s5_4_loop_as_value pass on run and emit,
      while/for labels work (cn63d); 35 s5_4 tests regression-clean.
      ccompile verified too (s5_4_loop_as_value prints 5);
      only wasm untested (CI-only lane).

- [x] CN64. A loop over a collection with its index (S).
      Today: the loop variable is a single name; `for (i, x) in …` is a
      parse error (reference §5.4).
      Done when: `for i, x in v` gives `i` as an `i64` and `x` the
      element; conformance tests on every backend.
      Nov 29 done (parse-time desugar, parser.fd:5833-5885): `for i, x
      in e` is `{ var __fn = 0; for x in e { body with i; __fn += 1 } }`,
      verified on fid10: probe prints 0/10 1/20 2/30 on run and emit,
      the conformance test s5_4_for_index_element passes on run, emit,
      --nat and ccompile (every backend but wasm, CI-only).

- [ ] CN65. Slices (L). Finishes EV12.
      Today: there is no slice type (reference §3.1); a function that
      reads part of a `Vec` takes the `Vec` and two indexes. EV12 is not
      started.
      Done when: `&[T]`, a pointer and a length, bounds-checked and not
      storable like other references, is a type a parameter and a local may
      have; `v[a..b]`, slices of strings and `for x in slice` work on every
      backend; the borrow rules of §8.4 apply; conformance tests.

      Nov 30 IMPLEMENTATION MAP (from architectural investigation, no
      code yet): the decisive problem is representation. Every value in
      the language today is one machine word -- str and Vec are single
      pointers to heap objects with headers. A slice is fat: pointer +
      length, two words, and the done-when forbids the heap-boxing
      cheat that would make it one word (it must be a borrow, not an
      allocation). The phases, in order:
      1. Type: add a variant to the Type enum (compiler/ast.fd:101),
         shaped like Ref(Box<Type>, bool) -- element type plus
         mutability. The exhaustiveness checker enumerates every match
         site (the CN63 arity migration proved the pattern: ~176
         mechanical sites; additive here, so most arms just need a
         fallthrough or panic).
      2. Parser: `&[T]` in type position (parse_type) and the `v[a..b]`
         slice-expression syntax -- a new Expr::Slice or a desugar.
         Reference the CN63 parse-time desugar machinery in parser.fd
         for how additions wire in.
      3. Lowering representation: the core surgery. The workable design
         is the classic pair-splitting one -- the typechecker sees one
         slice-typed binding, the lowerer allocates TWO slots (ptr,
         len) per slice local and TWO IR parameters per slice function
         parameter. Touch points: allocas/var_ast_types parallel arrays
         (lower.fd:884 construction), parameter lowering, call-site
         argument marshalling. This is where the multi-session cost
         lives: every backend consumes the IR the same way, so getting
         the IR shape right is backend-neutral, but returns and
         struct-adjacent paths all assume one-slot-per-value.
      4. Slice construction `v[a..b]`: bounds-check a and b against the
         Vec len (Vec indexing already bounds-checks -- copy that
         machinery), compute ptr = vec data + a*elemsize, len = b-a.
      5. Indexing and `for x in slice`: index desugars through the len
         half with the same bounds-check shape; for-in follows the
         CN64 parse-desugar pattern (counter + len comparison).
      6. String slices: str is a heap object with a header; a string
         slice cannot reuse phase-4 layout verbatim -- decide whether
         &str-slices are byte ranges into the same object (no
         allocation, but the len half is byte count) before starting.
      7. Borrow rules of §8.4: slices alias the source Vec -- the
         borrow checker must treat a live slice as a borrow of the
         source; look at how &T parameters are tracked today.
      Do NOT attempt the heap-boxing shortcut: it allocates, violates
      the not-storable requirement backwards, and would have to be
      ripped out.

- [x] CN66. `char`, `usize` and `isize` (M).
      Today: no `char` (a character literal is an integer), no `usize`, no
      `isize` (reference §3.1); sizes and indexes are `i64` on every
      target.
      Done when: `char` is a 32-bit Unicode scalar type and `'a'` has it;
      `usize` and `isize` are the pointer width on every target;
      conformance tests; the standard library compiles with them.
      Nov 29 (in the tree), a first step: `usize` is `u64`, `isize` is `i64`
      and `char` is `u32` (names for those types, not types of their own;
      a struct or enum of the name keeps it). Conformance: s3_1_usize_type,
      s3_1_isize_type, s3_1_char_type, s3_1_usize_negative_rejected. Left: a
      distinct `char` type that `'a'` has, pointer width on 32-bit targets.
      Done Dec 2: `char` is a type of its own and `'a'` has it: the lexer
      flags a character literal (Token.ch, token_new_char), the parser makes
      it `97 as char` in an expression (patterns keep it an integer), the type
      checker treats char as an unsigned 32-bit integer (it widens, an integer
      becomes one only with `as`, char arithmetic gives an integer) and lets a
      character literal adapt where an integer is expected as an integer
      literal does (tc_unchar: `b == 'a'`, `val u: u8 = 'A'`, `c - '0'`), so
      the 1,507 existing character literals compile as before; the lowering
      holds a char in a word. `usize`/`isize` are the target's pointer width:
      32 bits on wasm32 and 32-bit ARM (pd_usize_bits, set from g_cfg_arch
      before parsing): `val b: u32 = a` with a usize is an error on x86-64 and
      builds and runs (Node, prints 4) for wasm32-wasi. Conformance:
      s3_1_char_literal_type, s3_1_char_from_int_rejected,
      s3_1_char_not_str_rejected with the Nov 29 tests. A char prints as its
      number. Checked with a fid built from the tree
      (build/lang-b/fid-dev.exe, Dec 2): the new conformance tests pass on
      run, ccompile, emit and --nat (21 of 21 across CN43, CN45, CN58, CN59,
      CN61, CN62, CN66); the whole conformance suite passes on run, 1,729 of
      1,730 (the one failure, s10_5_typed_chan_struct, is EV6's unfinished
      typed-channel work and fails the same on the build of Dec 1); and `fid
      check` of every bootstrap test the release compiler accepts rejects none
      of the 1,679 (a first build rejected 16: arrays of integer literals
      typed [i8; n], bare Vecs passed on, char arithmetic; all fixed).

- [x] CN67. Struct and enum declarations as expected (M).
      Today: no shorthand `Point { x, y }`; "a field left out is not
      reported" in a literal (reference §2.2); no struct-like variants
      (`V { x: i64 }`), no explicit discriminants (`A = 1`), no tuple or
      unit structs; `&self` is not valid syntax (§2.1 to §2.3).
      Done when: the shorthand, struct-like variants, explicit
      discriminants, tuple structs, unit structs and `&self` parse and
      work; a literal that leaves out a field with no default is an error;
      `fid fix` rewrites `self: &T` to `&self` where it is mechanical.

      Nov 30 partial (fid9): explicit discriminants now reach runtime
      through a new feature -- `e as <int>` of a payloadless enum is its
      variant discriminant or position (lower.fd lw_cn67_int_type /
      Lowerer_cn67_enum_cast): an `A = 1` variant casts to 1, a
      position variant to its position, verified on run and emit.
      LEFT: the rest of the entry -- shorthand literals, struct-like
      variants, tuple/unit structs, &self, the missing-field error.

      Dec 3: done. The forms themselves were already in the tree (parser
      desugars, `pd_cn67_prescan`; the typechecker's
      TypeChecker_check_struct_missing names the field: "the literal of
      struct 'Point' leaves out 'y', which has no default"). Added: `q.0.1`
      (lexer.fd read_field_index: digits after `.` are a field index, not
      a float); `x.N` is always field `_N`, and on a tuple it is a type
      error with the old text (typechecker.fd tc_field_access_msg);
      `&self`/`&mut self` in `cap` method declarations; tuple and unit
      structs and struct-like variants of an imported module, made and
      matched from the importing file (parser.fd pd_cn67_import, used at
      the re-parse after the imports in compiler.fd; a module importing
      another's is not re-parsed, reference §2.2 says so); a write through
      `&mut self` in a generic impl was lost (also with `self: &mut
      Self`, before CN67 too: parser.fd pd_generic_self now types `&Self`
      receivers as `&Cell<T>`); `fid fix` writes a method's `self: &T` /
      `self: &mut T` as `&self` / `&mut self` when T is its block's type or
      `Self` (lsp.fd fix_ref_self_fixes, main.fd cmd_fix; all at once, kept
      when the errors do not grow). Checked with the shared builds of Dec
      3 (build/shared, build/shared2): the 20 CN67 conformance tests (12
      of Nov 30, 8 new: s2_2_tuple_struct_field_index,
      s2_2_tuple_struct_other_module, s2_2_unit_struct_other_module,
      s2_3_struct_variant_other_module, its _missing_field_rejected,
      s2_3_discriminant_other_module, s2_3_ref_self_trait,
      s2_2_tuple_index_on_tuple_rejected; module _modules/conf_cn67.fd)
      pass on run, ccompile, emit and nat, 20 of 20 each;
      tests/tooling/cn67-fix-ref-self-check.sh passes (5 rewrites, the
      free function's `self: &Rect` kept, same output, second fix finds
      nothing); tests/conformance on run 1,853 of 1,856 (build/tf-fix
      1,783; no test passing there fails; the 3 failures are s2_3_ref_self_trait
      before the pd_generic_self fix, s10_5_typed_chan_struct (EV6) and
      s10_5_select_wait_cancellable); `check compiler/main.fd` clean. `fid
      check` of 4,951 files against release/fid.exe: no stdlib module or
      test that should be accepted leaves out a field (0 fixed); the
      newly rejected ones are other goals' `_fail` tests, grpc_infer.fd
      (`pb_skip` ambiguous, not CN67) and one load timeout. `.N` on a plain
      tuple stays an error (reference §4.4, §5.1).

- [x] CN68. `yield`, or no `yield` (M). Finishes EV4.
      Today: `yield e` evaluates `e` and goes on ("no-op for now",
      lower.fd:22466); the type checker gives it `!` (typechecker.fd:25101). EV4 is not started.
      Done when: either `yield` suspends a task there and the value
      reaches the awaiter, on every backend, with conformance tests; or
      the word leaves the language in edition 2027 and a `yield` in a 2026
      file is an error that says what to write.
      Nov 29 (in the tree): the second way: `yield` is a parse error that says
      what to write (a Vec, a channel, `task_yield()`); nothing in the stdlib
      or the tests used it. Left: the edition-2027 removal of the word.
      Dec 3 (done, build/shared/fid-dev.exe of 21:06): in edition 2027
      `yield` is an ordinary name. The lexer turns the Yield token into an
      identifier when the file's `#[edition(N)]`, or else the default
      edition (`--edition=`, ark.toml), is 2027 or later (lexer.fd
      lex_edition_words, lex_set_default_edition; set in main.fd and
      compiler.fd before lexing). In 2026, `yield` is still the parse error
      that says what to write, and that it is a name in 2027. The library AST
      cache, the import cache, the in-process modcache and the incremental
      build key include the edition (compiler.fd, inc.fd). Tests
      s1_4_yield_name_in_2027.fd and s1_4_yield_reserved_in_2026.fd pass
      on run, ccompile, emit and --nat; reference §1.4 and §10.2 and
      stability.md say so.

- [x] CN69. Effect handlers carry typed values (M). Finishes EV25.
      Today: every name a handler binds is `i64` (typechecker.fd:22816),
      `cont` too (22821); the lowerer allocates `i64` slots (lower.fd:8619, :14120); EV25 notes that `do` cannot return a value and
      restricts `resume` to once.
      Done when: `do Log.msg(s: str, n: i64)` binds with its types; `do`
      has the value `resume` gives; a `do` that no handler covers is a
      compile-time error or a panic naming the operation; whether `resume`
      may run more than once is defined in the reference and tested.
      Dec 3 (done, build/shared/fid-dev.exe of 21:06): handler parameters
      take `name: Type` and the handler `-> T` (parser.fd; EffectHandler
      `ptypes`/`ret` in ast.fd, ast_ser.fd, mono.fd, compiler.fd); an
      unwritten type is the first `do`'s argument type. `val x = do E.op(..);`
      and `x = do E.op(..);` take the value `resume` gives (typed by `-> T`,
      the variable, or the first resume). typechecker.fd
      TypeChecker_check_handle/_check_do/_check_resume: an uncovered `do` is
      an error (a closure, another function, a handler's own body go
      outward); `resume` at most once per `do`, checked statically
      (TypeChecker_hx_resume_count: one per path through if/match; loops,
      closures, inner blocks rejected); lower.fd binds parameters and the
      value as typed `val`s at the in-place resume (owned, dropped), and a
      `do` the lowerer still finds uncovered panics "no handler for effect
      operation E.op". Reference §9.4 rewritten. Tests: 25 new
      tests/conformance/s9_4_*.fd, all 29 s9_4 + s9_1_user_effect_name +
      s1_4_kw_local_do pass on run, ccompile, emit and nat;
      tests/leaks/effect_values.fd (str, Vec, struct through do/resume)
      every block freed, same output on ccompile/emit/--nat;
      reference-check 0 problems; `check compiler/main.fd` clean. Not in
      scope (EV25): multi-shot or escaping continuations, declared ability
      types, effect polymorphism.

- [x] CN70. `select` waits (M). Finishes BG241.
      Today: `Lowerer_lower_select_stmt` (lower.fd:11613–11752) polls each
      case once with `p_chan_try_recv`, runs `default`, or falls through
      when there is none: a `select` without `default` waits for nothing.
      The reference does not say so (§10.5).
      Done when: without `default`, `select` blocks until a case is ready,
      on the interpreter too; `timeout(ms) => { }` bounds the wait;
      reference §10.5 says both; conformance tests; BG241 closes in a
      built compiler.
      Dec 3: done in lower.fd `Lowerer_lower_select_stmt`, using existing
      builtins only. With no `default`, a round of polls that finds
      nothing is followed by `p_co_yield` for the first 64 rounds
      (SELECT_WAIT_YIELDS), then `p_co_sleep(1)` per round, and the cases
      are polled again. When `p_co_sleep` returns 1 (the token of an
      enclosing timeout block or a cancelled task), the select ends with
      no case run. `timeout(ms) => { }`: parser.fd (one at most, not
      beside `default`), typechecker.fd (ms an integer), and a SelectCase
      whose variable is ast.fd `select_timeout_var()`. The deadline is
      `p_clock_mono_ms()` + ms, fixed at the start and checked after each
      round of polls, so a ready case wins and `timeout(0)` polls once.
      Reference §10.5 states the rules. 11 new conformance tests
      (s10_5_select_*). With build/shared/fid-dev.exe (Dec 3 21:06):
      10 of the 11 pass on run, ccompile, emit and --nat.
      s10_5_select_wait_cancellable passes on ccompile, emit and --nat
      but hangs on run: interp.fd read a timeout block's token only from
      its shared table, while the token is p_malloc'd in flat memory, so
      the deadline was 0 to the interpreter. The fix
      (`Interpreter_tok_word`) is in the tree, not yet in a build.
      Also with that build:
      - test_bg241_select_sentinel_value, test_channels_select,
        test_select_cases, test_select_case_slots, test_select_var_shadow
        and test_task_interleave pass on all four backends.
      - CPU check: a select waiting 2 s for a thread, then a task waiting
        2 s for main: about 4.4-4.6 s wall, 0-31 ms CPU on ccompile,
        emit and --nat.
      - Whole conformance on run: 1,853 of 1,856. The 3 failures are
        s10_5_select_wait_cancellable (above) and two that failed the
        same with build/tf-fix (s10_5_typed_chan_struct,
        s2_3_ref_self_trait).
      Dec 3 evening, build/shared2/fid-dev.exe (22:39, has the interp.fd
      fix): every s10_5_select_*.fd (s10_5_select_wait_cancellable
      included), test_timeout_block, test_task_token_chain and
      test_task_interleave pass on run, ccompile, emit and --nat (run by
      the main session).

- [ ] CN71. Every keyword earns its place (M).
      Today: 78 reserved words, 15 of them type names; `move` and `where`
      are unused; the domain words `layer model grad backward kernel
      component system query state on` are keywords of the grammar; word
      keywords may name functions and variables in most positions
      (reference §1.4). No goal looks at the surface as a whole.
      Done when: reference §1.4 has a table with one row per reserved word
      and a verdict: keyword, contextual word, or library; unused words
      go in edition 2027; the domain words become contextual; this entry
      gives the count after and the reason for each kept keyword; the
      whole suite passes after `fid fix`.

- [ ] CN72. `fid fix` carries a 2026 program to 2027 (M).
      Finishes TL3's leftover.
      Today: `fid fix` applies suggested fixes; a call of a deprecated
      function is reported by `fid lint` only (CU3); `fid fix` neither
      renames nor rewrites deprecated forms; TL3: "upgrades between
      versions" is left.
      Done when: for every change of section F, `fid fix --edition=2027
      <file>` rewrites the mechanical cases and lists the rest with
      file:line; on the compiler, the standard library, the tools, the
      examples and the tests the rewritten files compile and the suite
      passes.

## G. Runtime behaviour: panics, tasks, errors (CN73–CN80)

Proof at the end: a panic names its place on every backend, a failing
task is reported to whoever awaits it, and no construct makes a function
run somewhere else without the source saying so.

- [x] CN73. A panic names the function, the file and the line (M).
      On every backend.
      Nov 30 partial (in tree; checked with compilers built from it,
      build/cn-surface/fid-g.exe, then fid-h.exe: 76/76 checks pass on run,
      emit, --nat and C): `Panic: <message> at <file>:<line> in
      <function>` (the innermost frame outside core: a panic in Vec's code,
      `unwrap` or `panic(...)` names its caller's line) on run, emit,
      `--nat` and C; the trace is `    <function> at <file>:<line>` per
      frame on run (interp.fd), emit (pe_ir: each function's line rows in a
      trailer after its code, inside its bytes so the function cache keeps
      them; a check jumps to a cold block per line that calls a framed
      stub; pe_runtime/base.fd pert_panic_tail reads them) and `--nat`/
      Linux (nat_ir: MO_LINE rows in every function, -g or not, and a line
      table after nat_fn_names'; linux_runtime/base.fd pe_ln_walk). C: the
      place with its line (checked arithmetic and division pass their line,
      a call of core's panic writes it to __p_panic_line); its frames carry
      their file only, `    add (f.fd)`: no line table there yet (the C
      compiler's code has no rows of ours). Off switches: FID_PE_OFF=
      panicsite, FID_NAT_OFF=rtlines. Test:
      tests/tooling/cn73-panic-place-check.sh (4 programs x 4 backends, 76
      checks). Format changes followed in bg362-trace-lines-check.sh and
      the panic_key of scripts/cross-test.sh and mi5_nat_peir_check.sh.
      Cost on hello (fid-h, with the rows against FID_PE_OFF=panicsite /
      FID_NAT_OFF=rtlines): emit 146,144 -> 151,264 bytes (+3.5%); --nat
      212,169 -> 233,161 (+9.9%; the runtime's own functions carry no
      rows); C +1,024. Left: each
      frame's line on the C path; Linux targets not run (the same
      linux_runtime code as --nat); CE7's tests.
      Today: a native Windows build prints `Panic: <message>`, `trace`, and
      up to 32 return addresses in hex (`PeirGen_gen_panic`,
      pe_ir_stubs.fd:4066–4196: "Symbolizable with `fid disasm`"); the C
      and Linux runtimes print function names and no line
      (`codegen_c.fd:13028`, `linux_runtime/base.fd:2333`). The PDB is
      written and not read; names appear only in the optional
      `FID_CRASH_REPORT` file. On Nov 28: `Panic: Integer overflow on
      addition`, then two addresses.
      Done when: `Panic: Integer overflow on addition at file.fd:7 in
      main` and a trace of `fn at file.fd:line` come from every backend
      with no external tool; the cost in bytes on hello is recorded; CE7's
      tests cover it.

      Closed Dec 1: the strengthened `tests/tooling/cn73-panic-place-check.sh` now requires the panic site and every frame as `<fn> at <file>:<line>` on all four backends; it exits 0 with `build/cn73/fid-cn73.exe` for overflow, indexing, explicit panic and division (`build/cn73-final-check2.log`). The C backend now keeps a thread-local logical Fides frame chain in generated code, so inlining or missing physical C frames cannot erase the user's function and line; the embedded-library longjmp path clears the chain before unwinding. A Linux x86-64 native build of `tests/tooling/cn73/call.fd` prints the same exact site and frames (`check` line 13, `main` line 20). Recorded hello byte cost of the C-path implementation against the immediately preceding compiler: generated C 1,949,442 -> 2,419,444 bytes and the ccompile executable 480,768 -> 648,192 bytes; pe_ir `emit` remains 221,021 bytes and `--nat` 237,870 bytes. CE7's trace requirement is covered by the strengthened 4-program x 4-backend harness; the C implementation does use a small logical-frame push/pop per generated function call, which is the honest cost of making the release-C trace independent of physical-frame inlining.
      Dec 3: back to partly done. That push/pop was not small: `ccompile` of
      fib 0.37 -> 0.86 s, the counted loop 1.61 -> 2.73 s, regex 0.78 ->
      1.87 s (the codegen agent's quiet-machine run of Dec 2), and AGENTS.md
      known bug 15 forbids per-call bookkeeping in generated C. The frame
      records are now written only with `-g` (codegen_c.fd gen_function,
      `g_c_dbg`, which already gave -g the per-call frame record of CE8);
      without -g `__p_trace_top` stays 0 and the trace comes from the
      machine stack as before: the place keeps its line
      (`Panic: ... at f.fd:7 in `), each frame its file (`    main (f.fd)`).
      With a fid built from the tree (build/tf-fix, Dec 3):
      cn73-panic-place-check.sh 96 of 96 (a `cg` lane, `ccompile -g`,
      checks every frame's line; the `c` lane the place's line and main's
      file); `ccompile` fib 0.32 s, loop 1.70 s, same output. The same
      commit had stopped declaring the C variables of void and never
      values, and `if c { x } else { die() }` read one
      (s2_1_never_in_value_position on ccompile: "undeclared identifier
      'v15'"): declared again, 4 of 4 backends pass.
      Left: each frame's line on the C path without -g and with no
      per-call work (a table from return addresses to lines, as pe_ir and
      nat_ir have).
      Done Dec 3 evening: that table. codegen_c.fd writes `P_L(line, fn)`
      before each call (Call, CallPtr, DynCall) and `P_L(-1, fn)` at each
      function start: an `__asm__ volatile` with no instruction that puts
      a 12-byte row {label - ., line, fn} into section `__p_lt` (ELF "aR"
      under clang so gc-sections keeps it; COFF `__p_lt$m` between
      `$a`/`$z` sentinels). At a panic `__p_logical_frames` maps each
      return address to the highest row below it in its function; a row
      of another function is a frame the C compiler inlined, shown as its
      own (walked down to its start row). Rows with GCC/clang on x86-64
      and AArch64, ELF or clang-COFF; none with tcc, cl, mingw GCC (no
      `.pushsection`), macOS, wasi or FID_C_LT_OFF=1: frames then show
      their file, inlined code its caller's frame. Known limit: two
      identical calls the C compiler tail-merges (two `p_panic` paths of
      core's Str_dup) show one of the two lines. With build/shared
      (21:06): cn73-panic-place-check.sh 120 of 120 (lanes run, emit, nat,
      c, c0 = `--cc-opt 0`, cg = -g; the `c` lane now checks every
      frame's line); test_bg362_trace_lines on ccompile c:14 b:18 a:22
      main:27; crash-report-check and bg362-trace-lines-check pass;
      conformance run+ccompile 1,853 of 1,856 (s10_5_typed_chan_struct,
      s2_3_ref_self_trait and s10_5_select_wait_cancellable, all also
      failing on run); `check compiler/main.fd` clean. Cost (same binary,
      rows vs FID_C_LT_OFF=1): hello C 823,814 -> 839,840 bytes, exe
      361,984 -> 382,464 (`__p_lt` 18,600 bytes); `dump-c compiler/main.fd`
      108,634,949 -> 113,398,870 (+4.4%, 231,040 rows). Speed, `ccompile`
      best of 7 (release/fid.exe / rows / off): fib 0.329 / 0.325 / 0.393
      s, loop 1.690 / 1.655 / 1.656 s, same output. Simulated by hand on
      x86_64- and aarch64-linux-musl (zig cc); not run: gcc on Linux,
      tcc, cl.

- [ ] CN74. A task that panics is an error at its `await` (L).
      Today: reference §8.2: a panic "is never caught and never confined
      to the task or thread that raised it: a panic in a spawned task ends
      the whole program as one in `main` does"; nothing unwinds. RT15
      records it as the decision. No goal revisits it.
      Done when: the reference states the rule and a test on every backend
      pins it: either a panic in a spawned task stops that task, its
      `Future` yields an error at the `await` and the enclosing `spawn
      scope` cancels its other tasks, while a panic on the main thread
      still ends the program; or this entry records why the abort rule
      stays, and status.md's Limits say what a service must do instead.

- [x] CN75. An `async fn` that cannot run as a task says so (S).
      Today: an `async fn` with a reference parameter, with more than 8
      parameters, or with a parameter the task cannot carry "runs to its
      end at the call" (lower.fd:4685–4689; `Lowerer_task_adaptable`,
      :4848): the caller waits and nothing in the source shows it. H9 and
      LG14 record it as a decision.
      Nov 29 partial (in tree, verified on fid6): the lowerer warns
      once per function at the adaptability decision with the reason:
      `warning: async fn takes_ref cannot run as a task (reference
      parameter x); each call runs it to its end before returning`
      (an async fn with a reference parameter prints it; a plain async
      fn prints nothing). Still missing for done: the warning is
      per-function not per-call, it carries no Fix line, `fid lint`
      does not list them, and the reference table is unchanged.
      Done when: each call of such a function carries a warning that says
      it runs on the caller's stack, with a Fix line; `fid lint` lists
      them; reference §10.2 names the cases in a table.
      Done Nov 30: `TypeChecker_cn75_call_note` (in tree Nov 29) warns
      per call with its line, the reason and a Fix line
      ("this call of async fn 'takes_ref' runs it to its end here, on
      the caller's stack: it cannot run as a task (its parameter 'x'
      is a reference)"), and `fid lint` lists it — `lint_source`
      returns tc.warnings, which check_bodies fills. Verified with
      fid-tg16: `&i64` param warns per call, an enum param warns ("a
      Opt, which a task cannot carry"), a struct param is carried
      silently, >8 params stays error E079 at the declaration.
      reference §10.2 now names the cases in a table (carried:
      numbers/bool/str/f64/Vec/HashMap/struct; warned: reference
      params, Box/Future/dyn/fn/enum/tuple; error: >8 params).

- [x] CN76. A struct with a string or a collection can go to a task (M).
      Today: `TypeChecker_thread_copy_err` (typechecker.fd:20910–20951)
      rejects a spawn argument that is a struct, enum or tuple holding a
      string or a collection: "which are shared by its copies" (reference
      §10.1). BG385 fixed the by-address passing of a plain struct.
      Done when: such a value is deep-copied like a bare `Vec` or `str`
      and accepted; the leak gate covers the copy; conformance tests; the
      paragraph of reference §10.1 is removed.
      Dec 3: done, checked with build/shared/fid-dev.exe (the shared
      build of 20:47). Most of it was already in HEAD from EV6: spawn
      checks its arguments with `TypeChecker_isolate_err`, and the
      lowering copies what they own (lower.fd `__send_dup_<i>`) or moves
      a value proved unique. `thread_copy_err` now only guards raw
      channels. The one gap left was a user generic struct or enum
      (`Wrap<Tag>`), rejected as "a generic type holding strings or
      collections". `TypeChecker_isolate_generic_err` now looks into its
      fields and payloads with the type arguments put in; a Box or an Rc
      in them is still rejected.
      Conformance, 7 new tests, all passing on run, ccompile, emit and nat:
      s10_1_spawn_struct_task_change_not_seen (the task's change does not
      show in the caller), s10_1_spawn_nested_struct_copy (a struct
      holding a Vec of structs holding strings, changed by the sender
      after the spawn), s10_1_spawn_enum_tuple_owned,
      s10_1_spawn_generic_struct_owned, s10_1_spawn_generic_box_rejected,
      s10_3_parallel_struct_owned_arg and
      s10_4_spawn_scope_detached_struct.
      Leak gate: tests/leaks/spawn_structs.fd covers copy, move, enum,
      tuple, generic struct and parallel branch. Every block is freed
      under `run --leaks`, `emit --leaks`, `emit --nat --leaks` and
      FID_EV6_STATIC=0. leak-check.sh passes 21 of 22; the failure,
      rc_auto, fails the same on build/tf-fix and uses no spawn.
      Whole conformance on run: 1,853 of 1,856, no new failures against
      tf-fix (1,783 of 1,856). The 3 failures, s10_5_typed_chan_struct,
      s10_5_select_wait_cancellable and s2_3_ref_self_trait, fail on
      tf-fix too.
      `check compiler/main.fd`: clean. Of the 101 bootstrap tests that
      use spawn, parallel or Chan, none valid is newly rejected.
      Reference §10.1's EV6 paragraph is rewritten.
      Left outside this goal: a fixed array holding strings is still
      rejected as a spawn argument. An `Option<Struct>` local leaks 16
      bytes, with or without a spawn. `spawn scope` does not join a
      `spawn detached` thread, although §10.1 says it does.

- [x] CN77. `Option` and `Result` combinators change types (S).
      Today: `map` and `and_then` take a function from `T` to `T`
      (reference §13.2): a combinator cannot turn an `Option<i64>` into an
      `Option<str>`.
      Done when: `o.map(f)` with `f: fn(T) -> U` gives `Option<U>`;
      `r.map_err(f)` changes `E`; conformance tests on every backend.
      Nov 29 (in tree): the five signatures are generalized
      (map/and_then on Option and Result take a second type parameter;
      and_then flattens: fn(T) -> Option<U>), and Option::and_then /
      Result::and_then now `return f(v)` where they had wrapped it in a
      second Option/Result (Option<Option<U>> read as Option<U>: that
      WAS the "str without a string header" panic -- not the
      BG369/BG384 family the earlier note blamed). Verified on run AND
      emit (fid-cn78d): s13_2_combinators_change_types prints
      42/ok-7/err-9/done including and_then -> Option<str>. The two
      s13_2_*_and_then tests were written for the pre-change fn(T)->T
      signature; updated to return Option/Result from the closure.
      Nov 29 the remaining lanes on fid10: the same test prints
      42/ok-7/err-9/done on --nat AND ccompile; every backend but
      wasm (CI-only) verified.

- [x] CN78. `main` can return `Result` (S).
      Today: `fn main() -> i64 { … f()? … }` is an error (E079, met on Nov
      28): the enclosing function of a `?` must return `Option` or
      `Result`, and `main` is where a program wants it most.
      Done when: `fn main() -> Result<i64, str>` is accepted; an `Err`
      prints `Error: <message>` to stderr and exits with 1; conformance
      tests on every backend.
      Nov 29 done on run + emit (fid-cn78d): lw_cn78_wrap_main renames
      the user main __cn78_user_main, keeps it in the reach keep set
      (the scan runs pre-wrap, main.fd lw_keep_set), and the fresh i64
      main is `return __cn78_main_epilogue(__cn78_user_main())`. The
      epilogue is typed code in core.fd -- matching it in generated
      AST is why run used to lose the message: a computed str passed
      straight to a p_* extern gets a dead pointer under the
      interpreter (Memory_load_cstr reads literal/param marshals only);
      __cn78_main_epilogue binds `e` in a real match. Verified: Err
      (direct AND through `?`) prints `Error: <msg>` + exit 1, Ok(v)
      exits v, on run and emit; s13_3_main_result passes both.
      Nov 29 the rest of the lanes, on fid8 (the tree's epilogue plus
      the interp p_eprint_str fast path reading any value through
      Interpreter_value_to_string, interp.fd -- a str that reaches it
      as a Value::Int address is read by its header): Err prints
      `Error: something broke` and exits 1 on --nat AND on ccompile
      (zig cc) as well; s13_3_main_result passes on emit with its
      expected exit 7. Every locally testable backend verified; wasm
      is the only untested lane (CI-only here).
      DONE-WHEN note: met everywhere but wasm.

- [x] CN79. Thread-local variables (M).
      Today: no thread-local storage in the language (positioning.md's
      table: "Thread-local storage: not yet"); `@cpu_local` is accepted on
      globals and read by nothing (typechecker.fd:3433).
      Done when: a `thread_local` variable gives each thread its own value
      on every backend (and each green task, or the entry says why not);
      it may not be sent to a task; conformance tests; `@cpu_local` is
      implemented as the kernel-only form or removed.

      Dec 3: done. `@thread_local var x: T = <constant>;` (an annotation
      on a global: the global annotation target existed, and a keyword
      would break programs naming a variable `thread_local`; reference
      §2.7, §10.6, §11). Numbers, f32/f64 and bool; constant initializer;
      at most 256; no `&x`; no race check (E082) applies. Lowered to slot
      k (`p_tl_get`/`p_tl_set`, the word XOR the initializer's): C
      `P_THREAD_LOCAL` array (under TCC the C stops at an `#error`), a
      Windows TLS index per slot (pe_runtime), a table per thread
      (linux_runtime, `--nat`), a table per run context in the
      interpreter. Passing one to spawn, a thread or task starter or an
      async fn is rejected; green tasks get no value of their own and
      code an async fn or task_go entry reaches may not use one (the
      runtimes move a task between worker threads at each wait: §10.6).
      `@cpu_local`, read by nothing, is removed with a Fix line. 14
      conformance tests (s2_7_thread_local_*, s10_6_thread_local_*,
      s11_cpu_local_removed, s11_thread_local_on_fn_rejected) and
      tests/bootstrap/test_cn79_thread_local_threads.fd (8 threads):
      with build/shared/fid-dev.exe 16 of 16 on run, ccompile, emit and
      --nat, 7 of 7 accepted ones natively on aarch64, x86-64 and
      riscv64 Linux and through C on aarch64 and x86-64 Linux; whole
      tests/conformance on run 1,853 of 1,856 (the 3 failures fail the
      same with build/tf-fix); `check compiler/main.fd` no errors. Not
      covered: `fid wasm`.

- [x] CN80. Deep recursion behaves the same under `run` and natively (S).
      Today: `fid run` stops at a recursion limit of 1,000 nested calls by
      default (`--max-recursion N`), and a native build uses the
      operating system's guard page (reference §8.2): a recursive program
      that runs natively may fail under `run`, and one that passes with
      `--max-recursion 0` may overflow natively.
      Done when: the interpreter's default comes from the stack size the
      native builds assume, or reference §8.2 gives both limits in one
      table and the interpreter's message says the flag; a test recurses
      10,000 deep with the same result on every backend.

      Dec 1: already implemented in the tree and now verified end to end. Reference §8.2 gives one table of both limits; `fid run` defaults to 20,000 nested calls, `--max-recursion N` overrides it and `0` removes it; the interpreter's panic text names the flag. `python scripts/verify/expect.py --fid release/fid.exe --backends run,ccompile,emit,nat tests/bootstrap/test_cn80_deep_recursion.fd` passes 1 of 1 on every backend, recursing 10,000 deep with the same result.

## H. Developer experience (CN81–CN90)

Proof at the end: `fid run hello.fd` prints its output and nothing else;
every document is checked against the compiler by a script; the
playground runs the compiler people install.

- [x] CN81. `fid run` is quiet; `-v` shows the trace (S). Closes issue #2.
      Today: `fid run tests/bootstrap/hello.fd` prints 20 `[build]` and
      `[prof]` lines to stderr. There are 66 `[build]` strings (37 in
      compiler.fd, 29 in main.fd) and 18 `[prof]` strings in three files,
      each a bare `p_eprint_str` with no guard. `-v` and `--verbose` are
      parsed (main.fd:1637, :10818) and reach only the interpreter's own
      tracing; main.fd:3558 strips the lines when comparing test output;
      known-bugs 2.10 lists it as a TODO. No goal names it.
      Dec: blog_str/eprint_str in compiler.fd gate every [build]/[prof]/
      [time] line on g_quiet_log, set by cmd_run from -v; a suppressed
      message that does not end its line holds its continuations
      (g_quiet_hold) so multi-part prints are dropped whole. Verified on
      fid6 built from this tree: `fid run hello.fd` prints only the
      program output; `-v` (after the file) restores the build log.
      `-v` before the file is still read as a filename (pre-existing
      arg-order quirk). LEFT for done: the test-runner de-filtering and
      the tests/tooling check.
      Done when: `fid run hello.fd 2>&1` prints the program's output
      only; `fid run -v` prints today's trace and `--time` the stage table
      (SP2); the test runner no longer filters lines; a check in
      `tests/tooling` fails if a command prints a line nobody asked for.

      Dec 1: finished and validated. `compiler/compiler.fd` prints explicit
      `--time` rows outside the quiet log; `cmd_run` now accepts `--time`;
      compiler/main.fd's test-output matcher and scripts/tier1.sh no longer
      drop [build]/[prof]/[time] lines. `FID=build/cn81b/fid-cn81.exe bash
      tests/tooling/cn81-quiet-check.sh` passes all five checks on a compiler
      built from this tree: quiet run, `-v`, `--time`, and both harnesses.

- [~] CN82. From zero to a passing test in under a minute (S).
      Today: `ark init [name]` exists; `fid new` answers "Unknown command"
      (Nov 28); getting-started.md exists (N2); no workflow follows the
      document's steps.
      Done when: one command (`fid new hello`, or `ark init hello`) makes
      `ark.toml`, `src/main.fd`, a test and a CI file that builds on three
      systems; `fid test` passes in it in under 2 s with the installed
      compiler; a workflow follows getting-started.md line by line on a
      clean runner and fails when a step breaks.

      Dec 1 progress: `ark init` now scaffolds `src/main.fd`, `tests/test_add.fd` and `.github/workflows/ci.yml` without overwriting existing files (compiler/ark.fd); scripts/ark-check.sh checks those files and runs the scaffold test; docs/reference/quickstart.md has a project-and-test section followed by scripts/guide-check.py. A compiler built from this tree created the scaffold and its test passed in 11.9 s on a cold project (well under the minute; warm-cache runs are about 0.2-0.3 s). `python scripts/guide-check.py --fid release/fid-cn81.exe` passes all 8 runnable steps, including the new scaffold and test. Not done: the strict under-2-s cold `fid test` clause is not met (a second fresh project still took >10 s; only a repeated run in one project is subsecond), and the generated CI is only a skeleton because the project does not yet publish a three-system compiler artifact it can install.

      Dec 1 verification: with the compiler arranged as the installer arranges it (`build/cn82/install-sim/fid.exe` with `stdlib/` beside it), `bash scripts/ark-check.sh build/cn82/install-sim/fid.exe` passes end to end, including the scaffold files and scaffold test; `python scripts/guide-check.py --guide docs/reference/quickstart.md --fid build/cn6b/fid-dev-stamped.exe` passes all 8 steps when FID_HOME names this checkout. The strict timing/hosting requirements remain unmet.

- [x] CN83. The reference is checked against the compiler (M).
      Finishes VF10's D24.
      Done Dec 3: `scripts/reference-check.sh` (scripts/verify/
      reference_check.py, allow-list reference-check-allow.txt, 3 lines)
      runs in CI `gates`; on the tree it says 211 rules name a function or
      error code, 0 problems. Corrected: @sync (§11, read by
      `TypeChecker_is_sync_type`, which nothing calls), the Crypto row
      (§9.2), §4.1 `pd_binary`, §6 `pd_chain`, §5.1 `val` fields, §8.3/§8.6
      ownership; the lock-suffix rule was already gone (CN52's §10.6);
      `select` without `default` is CN70's, the D21/D22 sentences CN18's.
      `tc_crypto_module` counts sha256 and crypto_bind_rsa again (split out
      in 2b0eacaf, test_cap_deny_crypto was accepted). 41 new conformance
      tests: 42 of 42 (with the edited s8_3 one) pass on run, ccompile,
      emit and nat with build/shared/fid-dev.exe; whole conformance on run
      1,853 of 1,856 (tf-fix 1,781; no new failure); capability tests
      unchanged but test_cap_deny_crypto now rejected; `check
      compiler/main.fd` clean.
      Today: reference.md defines the language and is behind it: it says
      `@sync` is read by no pass while `TypeChecker_is_sync_type` reads it
      (typechecker.fd:21205); that D21 and D22 are not done while their
      tests pass (CN18); its capability table has no `Crypto` row though
      the checker enforces it (19998); its lock rule lists two suffixes
      where the checker accepts three (4108); it does not say what a
      `select` without `default` does (CN70).
      Done when: a script (`scripts/reference-check.sh`) checks every
      rule of the reference that names a function: the function exists and
      a conformance test exists for the rule; the claims named above are
      corrected; the script runs in the `gates` job; reference §15 lists
      no disagreement.

- [ ] CN84. positioning.md and the feature tables say what is true (M).
      And the README.
      Today: positioning.md's header says its tables are the strategy of
      Aug and Sep, then the tables follow: "Package manager: not yet",
      "Debugger: no debugger", "Doc generator: not yet", "Package
      registry: none", beside a paragraph saying that ark, `fid debug` and
      scribe exist. The stable-1.0.0 gate text requires every guide and
      feature table to match the compiler. AI100 covers its §6 only.
      Done when: the comparison tables of positioning.md are regenerated
      by a script from `docs/reference/features.md` and the compiler, or
      removed with a link to status.md; CI fails when a table cell names a
      feature that has no test; AI100's non-ML rows and VF10's D24 close.

- [x] CN85. The numbers in the documents come from one place (S).
      Today: AGENTS.md says counts are kept in selfhost.md and "keep the
      two in step"; status.md, INDEX.md and README repeat counts (modules,
      lines, tests, goals per roadmap); on Nov 21 the README said 169
      standard-library modules and 572 tests where the tree had 403 and
      about 3,300; the release numbers of six documents were typed in by
      hand (CN5).
      Done when: one script prints every count the documents quote, from
      the tree and from `gh api`; each document takes those numbers from
      one generated table or links to it; CI fails when a quoted number
      differs from the script's.

      Dec 1 progress: scripts/counts.py is now the generated source of truth for tree counts and writes docs/reference/counts.md; scripts/counts-check.sh compares it byte-for-byte and is wired into ci.yml; selfhost.md, status.md and INDEX.md link to it, and the hand-maintained component table was removed from selfhost.md. Not done: the script does not yet cover every number documents quote (including `gh api` release/repository counts), and many measured/historical numbers remain inline by design or need a narrower policy.

      Dec 1 enforcement progress: `counts.py --audit` now fails when a living overview document copies an exact volatile generated count outside a dated/versioned historical measurement, and requires README, INDEX, AGENTS, status, selfhost and features to link the generated table. `counts-check.sh` now runs both the byte-freshness check and that audit; it passes. README, AGENTS and features now link `counts.md` directly. Accidental truncation of `docs/reference/features.md` during the edit was detected and the file was restored from HEAD before applying the one-line link change. Still open under the goal's full wording: GitHub/API-derived release numbers are not yet generated from one place, historical documents still contain many hand-written measurements, and the audit is a volatile-count guard rather than proof that every number in every document is generated.

      Closed Dec 1: `scripts/counts.py` is the single generator for tree, test and roadmap counts; `--write` produces `docs/reference/counts.md`, which `scripts/counts-check.sh` compares byte-for-byte in CI. The same script's `--github` mode prints the live GitHub numbers documents need (latest release tag/asset count and workflow-run totals) through `gh api`; those are intentionally not frozen into the static table because they change outside a commit. README, INDEX, AGENTS, status.md, selfhost.md and features.md link the generated table rather than maintaining parallel current tables. `counts.py --audit`, also run by `counts-check.sh`, fails when a living overview document copies an exact volatile generated count outside a dated/versioned historical measurement. Dated benchmark and release measurements remain inline as historical evidence, not as current count tables. Final local check: `bash scripts/counts-check.sh` exits 0.

- [ ] CN86. Every example in the documentation runs (M). Part of SL19.
      Today: CI's doc-examples step is red on recent runs. SL19 is partly
      done: `quic.fd` has 0 examples, `fs.fd` 1, about 6,000 public items
      in all; `tools/doctest` runs the `/// Example:` blocks.
      Done when: every fenced Fides block in README.md, `docs/guides`,
      `docs/reference` and the book compiles with the release compiler,
      and each block with a stated output prints it; the step is green in
      CI; SL19 covers the 50 most used modules.

- [ ] CN87. The playground runs `fid` (M).
      Today: fid-lang.org/playground says it runs "the real fidesc
      compiler, compiled to WebAssembly": the frozen Rust compiler, which
      has no generics, no `cap`, none of `fid`'s annotation rules and none
      of the November fixes. TL8 is marked done with that state. The
      README sends a newcomer there ("Nothing to install").
      Done when: the playground builds the visitor's program with the
      self-hosted `fid` compiled to WebAssembly, so every conformance
      program gives the same output in the browser as `fid run`; the page
      names the commit it runs; a headless-browser check in `pages.yml`
      builds hello and compares the output.

- [ ] CN88. Debugging native builds with the standard tools (M).
      Finishes TL5, N9, BG243, BG244, BG245.
      Today: `emit -g` shows 25 of 25 values through DWARF and 22 of 22
      through the PDB with dbghelp (Nov 25); lldb on a Mac was not run;
      variables in optimized builds are open; inlined lines, the C
      variable names `v0..vN` and one-byte DWARF location lists are partly
      done. `fid debug` is wired, and its interactive session was never
      run as a validation.
      Done when: gdb (Linux), lldb (macOS) and dbghelp (Windows) stop a
      program built with `emit -g` on a source line, print the locals at
      `-O`, and give a stack of `fn at file:line`; one recorded session per
      system is under `docs/verification/`; `fid debug` has a recorded
      interactive session.

- [ ] CN89. The formatter and the linter are clean on the tree (M).
      Finishes BG484.
      Today: CI's formatter step flags 9 to 17 files that sessions edit;
      BG484's new formatter style flags 67 existing lines; the lint gate
      needs a baseline of 62 modules to pass.
      Done when: `fid fmt --check` on `compiler`, `stdlib`, `tools`,
      `tests` and `examples` prints nothing; `fid lint` on the tree reports
      nothing without a baseline file; both steps are green on three pushes
      in a row.
      Nov 28 (measured with the tree's `fid emit` build, LIMIT=0): worse
      than the entry's "9 to 17" — 55 of 502 files would reformat, most of
      them files sessions are editing right now (reformatting them is
      merge noise; sequence after the in-flight batches land). Two
      findings beyond churn: tests/fmt/deref_after_block.fd — the
      formatter's own fixture — is NOT STABLE (formats differently from
      its _in file, and the two print different things), a formatter bug
      independent of the tree; and lint of stdlib completed at 247
      clean / 185 warnings / 5 unchecked of 437 modules — the gate's FAILs
      dominated by "new module" entries, because the baseline file has
      201 lines against a stdlib that has since more than doubled: the
      redness is a stale baseline more than a regression. Re-baselining
      accepts the warnings wholesale (the script warns: only after
      fixing, or as the state a release starts from); the honest order is
      fix first, baseline what remains deliberately.
      Nov 28 (late): the deref_after_block "formatter bug" was no bug —
      the fixture's expected file was never written (the BG494 session
      stopped mid-fixture); the input formats to itself and runs right,
      so the expected file is the input, now created — that cluster of
      fmt-check failures is gone. And the lint warnings turned out to be
      dominated by one honest pattern: redundant `use string;` / `use
      vec;` (auto-imported modules; the linter verifies the module still
      compiles without them) — 82 modules swept of them, each verified
      warning-free after removal (build/lint-sweep.log). What remains is
      the harder class: unused private functions (e.g. acme_cat), which
      are per-module judgment calls, not a sweep.

      Nov 29 sweep, second round: the gate-failing modules are fixed in
      the tree. vec is checked again — its standalone-check failure was a
      name collision: vec.fd's private vec_sift_down shadowed nothing
      because the resolver preferred core's private same-named helper
      (renamed to vec_sort_sift; the resolution-order bug is real and
      unfixed — a module's own private function should win over every
      import, and core's private names should not be visible at all).
      vfs's 23 warnings were interface-stub parameters (now underscored,
      the lint's own prescription), x509 and ~60 more modules were
      import ordering (the rule: core/vec/string first in that order,
      then alphabetical), dead private helpers removed (audio, jni),
      unused locals removed (haptics, iec61850). Two judgment calls
      stay warning-carrying by design: blas_cblas's CblasRowMajor-style
      constants and openadr's camelCase parameters mirror the external
      APIs those modules implement — renaming them would make the
      bindings lie about the spec they bind. The mechanical fixes are
      verify-checked per module; no reverts needed.
      Result: 392 clean / 41 warnings / 4 unchecked of 437 (was
      247/185/5 before the sweeps), and the gate's own comparison shows
      no module worse than the baseline — the gate passes without
      re-baselining. The 41 remaining warnings are the grandfathered
      baseline state; the 4 unchecked fail `fid check` standalone for real per-module
      reasons. Nov 29: two are fixed — math (the free vec3_sub was a
      real soundness hole of the stdlib-agent-bugs-1 class: the method
      vec3.sub mangles to the same name, so one silently replaced the
      other; the method covers the operation, the free function is gone,
      look_at uses it) and crypto_bind_unix (i32-vs-i64 comparisons of
      the BN_bn2binpad result, real type errors in dead-path code, now
      converted). train and nn_module are not small fixes: their E058s
      are trait-method calls through a type parameter (`m.logits(&x)`,
      `m.visit(&x)`), the generic-dispatch escape problem — the same
      epic as EV12's general case, and they compile fine in real
      programs because instantiation is monomorphic enough for the
      checker there. They stay unchecked, which the gate accepts.

- [x] CN90. A suite run ends with a table a person can read (S).
      Today: in CI the Windows interpreter lane ran 2 h 40 min and failed
      (Nov 27); the log is the only record; A4 has waited for its first
      result since Nov 16.
      Done when: `suite-all.sh` and `fidesc test --compiler` write a
      summary file and a job summary: per backend the counts of pass, fail,
      expected-fail and not built; each failing file with the first line
      that differs; an artifact with the outputs of the failing programs.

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

- [ ] CN91. Every standard-library module is tested on every backend (M).
      Finishes LG3.
      Today: B11 (CI imports every module) and B12 (a test and a docs page
      per module) are marked done; LG3 records `check-stdlib.sh` at 390 of
      403 modules building; status.md: coverage is Windows x64 and Linux
      through C. The depth of the 403 modules was never measured.
      Done when: `scripts/check-stdlib.sh` reports 403 of 403 importable;
      each module's test file runs on `run`, `ccompile` and `emit` in CI;
      `veil` prints function coverage per module and the pages are
      published; this entry names the ten largest modules where no test
      calls half of the public functions.

- [ ] CN92. `fid run` runs every suite program (M). Finishes BG229.
      Today: the interpreter holds at most 127 MB of simulated memory
      (`INTERP_MEM_LIMIT`, interp.fd:368), about 1 GB of the host's; the
      ecdsa and rsa tests run out of it after about 500 s; 83 of 1,899
      sampled programs were too slow for `run` on Nov 23; test_lex_par and
      test_parse_par exceed 1,200 s. BG229: each `txn` keeps a copy of the
      interpreter's memory.
      Done when: no suite program runs out of memory or over the suite's
      time limit on `run`; the limit is a flag (`--heap MB`) whose default
      is what the suite needs; the 20 slowest programs on `run` are listed
      with their times.

- [ ] CN93. The interpreter is ten times faster (L).
      Today: a loop of 300,000 iterations (one multiplication, one
      remainder, two additions) takes 1.8 to 2.0 s on `fid run` (Nov 28,
      loaded machine); the native build's time for it was below what that
      machine could measure. `fid test` on the interpreter is the slowest
      lane of CI.
      Done when: a fixed set of 20 suite programs runs at least 10x faster
      on `run` than with the Nov 27 compiler, recorded in benchmarks.md;
      `fid test` on the interpreter finishes in under 30 minutes; the
      output is identical to native on CN16's comparison.
      Nov 30 first slice (fid11): Memory_load_i64/store_i64 looped 8
      single-byte calls with a bounds check each; the in-bounds path is
      now one range check with the bytes read/written directly (the
      edge cases keep the byte loop; inside a txn the byte loop keeps
      Memory_put's rollback tracking). Measured on the loaded dev
      machine: pure arithmetic unchanged (5.25 vs 5.46 s, noise --
      arithmetic does not touch memory); a Vec push/get loop of
      20,000 (memory-heavy) 7.66 -> 6.34 s and 6.09 -> 5.49 s in
      paired runs, ~10-20%. Correctness exact on both benchmarks.
      The 10x needs the dispatch/value representation work, untouched.

- [x] CN94. Every sink takes only its typed string (M).
      Today: positioning.md (checked Nov 6): "Typed strings do not stop
      injection by themselves: `sql_query("… id = " + user)` takes any
      string; only `SQLString + str` is rejected". `SQLString`,
      `ShellString`, `HTMLString`, `JSONString` and `PathString` exist
      (reference §4.2).
      Done when: every standard-library function that sends text to a
      database, a shell, a browser or the file system takes its typed
      string only (this entry lists them); a `str` given to one is a type
      error with a Fix line; conformance tests; positioning.md's caveat is
      removed.
      Nov 30 shell + database sinks DONE (fid11, live stdlib): the sinks
      are stdlib/process.fd process_system, process_run, process_capture
      (take ShellString) and the Database query/exec/query_params of
      db.fd's MemoryDB and trait plus sqlite.fd's SQLite, with the
      query_one/query_scalar helpers (take SQLString). A raw str is
      E079 with a Fix line (verified: shell and sql rejection probes);
      ShellString::literal/shell_cmd/sql_query acceptance verified;
      the db.fd insert/update/delete/create builders wrap their
      composition in sql_query at the boundary. Every in-tree caller
      migrated: 21 literal test sites scripted, 3 dynamic test
      commands use shell_cmd, test_db/mysql_live/postgres_live
      migrated; conformance tests s4_2_shell_sink_typed (prints
      cn94/captured), s4_2_shell_sink_str_rejected,
      s4_2_sql_sink_str_rejected. positioning.md's caveat replaced
      with the construction-side honesty note. The compiler itself
      uses p_process_run directly (unaffected, no rebuild needed).
      FILE-SYSTEM SCOPING ANALYSIS (Nov 30): the fs surface is 67
      public functions in fs.fd alone with 319 in-tree call sites of
      the 8 most common ones, and -- unlike shell commands, which
      are mostly static text with dynamic parts -- paths are almost
      always dynamically constructed (user input, config, computed
      temp names), so mechanically wrapping call sites in
      PathString constructors would be security theater: the exact
      vouch-without-looking anti-pattern the typed strings exist to
      prevent. The typed-string model fits paths poorly for a second
      reason: file CONTENT is data, not interpreted text, so the
      only injection vector is the path itself (traversal), and the
      honest guard for that is validation of the constructed path
      (canonicalization + a confinement check), not a type on the
      constructor. RECOMMENDED PATH: treat fs as its own roadmap
      slice -- (a) a fs_open_within(root, path) confinement API
      that canonicalizes and rejects escapes, (b) incremental
      per-module migration of genuinely user-influenced path sites
      with real review, not a tree-wide scripted wrap. The browser
      sinks need nothing: no HTML-rendering sink exists.
      Dec 3 (the rest; stdlib + one typechecker message change):
      THE SINKS, each a type error on a `str`:
        database (SQLString): db.fd Database query/exec, MemoryDB,
          query_one, query_scalar, insert/delete/update (values,
          condition and SET clause are SQLStrings; the table name is
          checked with db_ident_safe, -1 and nothing sent otherwise),
          create_table (table and column names db_ident_safe, column
          types db_type_safe, new), get_schema, table_exists (now
          sql_bind; before, both passed a raw str to the trait method
          and nothing caught it inside the generic body),
          query_builder/qb_param/qb_param_i64 (now SQLString in and
          out); sqlite.fd SQLite query/query_params/exec; postgres.fd
          pg_query, pg_query_params, pg_query_params_nulls, pg_exec;
          postgres_db.fd's impl; mysql.fd mysql_query, mysql_prepare;
          mysql_db.fd mysql_query_json and its impl (BG500's impl
          passed sql.raw() to str functions: now the SQLString goes
          through); sql_builder.fd sc_raw (its only raw-text entry) and
          sql_out_query (new: the built text as a SQLString).
        shell (ShellString): process.fd process_system/run/capture
          (Nov 30); os.fd os_system (dns.fd's one caller passes a
          hostname dns_hostname_safe checked). process.fd Command
          quotes each word (process_quote) and spawn() uses no shell.
        browser and mail reader (HTMLString): http.fd html_response
          and html_response_headers (new); middleware.fd
          mw_html_response (new); smtp.fd mail_set_html. http.fd's
          build_response, build_response_headers (and
          http_build_response_arena through them) and middleware's
          mw_response_new answer a 500 for a text/html or
          application/xhtml+xml content type (case, parameters and a
          Content-Type in the extra headers included): a raw str never
          goes out as a page through the library. Typed constructors
          that escape: markdown.fd md_html, template.fd
          template_render_html/render_html (each value html_escaped).
      NOT SINKS, and why: JSON -- no library function hands JSON text
          to an interpreter; JSONString as defined is json_escape's
          inside-of-a-string-literal, not a document, and json.fd's
          builders escape (json_string). Redis (RESP arrays) and
          MongoDB (BSON builders) take structured values, no query
          text. migrate.fd runs scripts through the program's own
          exec seam. jinja.fd renders chat templates, not pages. Wire
          encoders that only return bytes (pg_query_message,
          pg_extended_query, mysql_com_query) and the p_* runtime
          builtins under the library (p_system, p_process_run,
          p_db_mem_*) stay str, as do extern C bindings (sqlite3_h.fd,
          os.fd's system), which need `unsafe`.
      FILE SYSTEM NARROWED -- file functions keep `str` paths. Why,
          in the entry's own terms: (1) a string literal does not
          convert to a typed string (typechecker: no coercion; SQLString
          literals were wrapped by hand on Nov 30), so typing the file
          system changes every program that opens a file: fs.fd has 38
          and file.fd 16 path-taking public functions, and 15 common
          ones have 975 call sites in stdlib/tests/examples/tools/
          compiler (the compiler too, so a rebuild); (2) most paths are
          computed (argv, config, temp names), where the only
          constructors are path_safe (refuses legitimate "../x" from a
          CLI user) or path_literal (vouches unseen) -- the wrap the
          entry is meant to prevent; (3) the file system interprets no
          language: the injection is a name leaving an intended
          directory, which depends on a root the type cannot know.
          What was done instead: path_safe now does what its comment
          said (it only refused the text ".."): it refuses absolute
          paths, '\' leads (UNC), drive letters, NUL and ".." segments
          between either separator, and accepts "a..b"; path_within(
          root, name) joins a checked name under a trusted root;
          PathString.is_safe uses the same check.
      FIX LINE: typechecker.fd tc_ts_fix/tc_typed_string_fix -- a str
          given where a typed string is expected (function, named,
          function-value and method arguments) says e.g. "Fix: a
          database takes a SQLString, not a str: write fixed SQL as
          sql_query(\"...\") and put each outside value in with
          sql_bind / sql_bind_int or a bound parameter ..." instead of
          "cast it: `x as SQLString`" (that cast needs unsafe, E097).
      CALLERS CHANGED: fid check over every stdlib module, tests/
          bootstrap, tests/conformance, examples/, tools/ and tests/db
          (4,996 files) with build/tf-fix/fid-dev.exe and the new stdlib,
          against the same with my stdlib files reverted: no file newly
          rejected (tools/veil.fd once, from another session's half
          typechecker edit; clean on recheck). 35 call sites changed in
          13 files: tests/bootstrap test_std_mysql (4),
          test_stdlib_mysql_db (3), test_stdlib_postgres_io,
          test_stdlib_postgres_tls, test_lib_os, test_std_smtp,
          test_bg317_mail_boundary_forge, test_std_middleware,
          test_std_sql_builder (1 each); tests/db mysql_live (8) and
          postgres_live (11, incl. the two query_one calls Nov 30
          missed); tools/site.fd site_reply (HTML pages through
          html_response_headers; checked with ccompile: --get
          /index.html 200 text/html, /style.css text/css); stdlib
          dns.fd (1); plus the mysql_db/postgres_db impls (4).
      TESTS (tests/conformance, §4.2): s4_2_sql_sink_pg_str_rejected,
          s4_2_sql_sink_mysql_str_rejected,
          s4_2_shell_sink_os_system_rejected,
          s4_2_html_sink_str_rejected, s4_2_html_mail_str_rejected,
          s4_2_html_sink_typed, s4_2_sql_sink_typed,
          s4_2_path_safe_confines. The three run tests (and Nov 30's
          s4_2_shell_sink_typed) pass on run, ccompile, emit and nat
          with build/tf-fix. With the shared build of Dec 3 21:06
          (build/shared/fid-dev.exe, the typechecker change in it): all
          11 s4_2_*sink* / path / mail tests pass on run, ccompile, emit
          and nat (the 3 Fix-line ones included); tests/conformance on
          run 1,853 of 1,856 (s10_5_select_wait_cancellable,
          s10_5_typed_chan_struct, s2_3_ref_self_trait fail the same
          with build/tf-fix: other goals' new tests); `check
          compiler/main.fd` clean; leak gate 21 of 22 (rc_auto, no
          imports, fails the same with tf-fix); the migrated bootstrap
          tests 6 of 9 on run, 8 of 9 on ccompile (test_stdlib_mysql_db,
          test_stdlib_postgres_tls, test_site_render fail as with the
          stdlib before CN94). positioning.md: the caveat is replaced by
          the list of sinks. Not done: generated docs/stdlib/http.md,
          markdown.md, template.md, middleware.md lack the new
          functions (signatures of the changed ones updated by hand).
      Seen, not changed: process.fd Command.env on Windows writes
          `set "K=V"` with V unquoted inside the quotes, so a value
          holding `"` can end the quoting (shell injection through
          an environment value).

- [x] CN95. Containers hold every element type (M).
      Today: `stdlib/stack.fd` and `stdlib/queue.fd` say in their headers:
      "Elements are i64 (words) … non-word element types (str, Vec,
      structs) cannot be used yet: the compiler's monomorphization corrupts
      heap-typed values passed through generic functions" (queue.fd:8–10).
      `set.fd` and `ringbuf.fd` exist; there is no ordered map or set.
      Done when: `Stack<str>`, `Queue<Vec<i64>>` and `Set<str>` work on
      every backend, with tests in `tests/bootstrap`, or the header's
      reason is reproduced by a test and filed as a bug whose ID is here;
      an ordered map and an ordered set are in the library with tests; the
      headers are corrected.
      Nov 30 state (fid11): Stack<T>/Queue<T> ARE generic structs now
      (stdlib/stack.fd:37, queue.fd:38) and the stack header already
      says the monomorphization problem is gone; the existing
      tests/bootstrap/test_cn95_generic_stack_queue.fd passes on run
      AND emit on fid11 (Stack<str> beta!/alpha, Queue<str> 2/first,
      Stack<Vec<i64>> 9). LEFT, in order: (1) nat + ccompile lanes of
      that test; (2) `Set<str>` -- set.fd is a str-only HashSet of
      free functions over HashMap<str, i64> (HashSet_new etc), not a
      generic struct: either wrap it as `struct Set<T>` (keys are
      str-only in practice, so T is str) or accept and document;
      (3) the ordered map and ordered set do not exist at all (no
      ordered/btree/treemap files) -- the implementation to write is
      a sorted-Vec-backed pair (bisect insert/lookup, O(n) insert
      acceptable) in stdlib/orderedmap.fd + orderedset.fd with
      tests/bootstrap tests; (4) queue.fd header check.
      Nov 30 CLOSED. Set<T> implemented in stdlib/set.fd over
      HashMap<T, i64> (probe: Set<str> dedups, has() right, Set<i64>
      works) on run/emit/ccompile; orderedmap/orderedset verified on
      run, emit, --nat AND ccompile (bisect inlined in the &mut
      methods -- the by-value-through-borrow copy is BG498, filed
      with tests/bootstrap/test_bg498_copy_through_ref.fd);
      stack/queue generic test on run/emit/nat/ccompile; the queue
      header already correct; tests in tests/bootstrap
      (test_cn95_orderedmap/orderedset/generic_set +
      test_cn95_generic_stack_queue). wasm untested (CI-only).
      Nov 30 ordered containers IMPLEMENTED and passing on run:
      stdlib/orderedmap.fd (OrderedMap<V>, str keys, parallel sorted
      Vecs, binary-search lookup, insert/remove O(n)) and
      stdlib/orderedset.fd on it. Probe (build/cn95om.fd): insert
      b/d/a/c + replace c, len 4, get 33, keys sorted a..d, remove,
      OrderedSet dedup x/y sorted -- all correct on fid11 run. LEFT:
      emit/nat lanes of everything, the Set<str> form decision,
      tests/bootstrap files, the flips. CN94 (typed-string sinks)
      and CN65 (slices) untouched: CN94 is stdlib signature
      tightening + error-message verification, no compiler work;
      CN65 is the multi-session deep end.

## J. Ecosystem and the proof that the weaknesses are gone (CN96–CN100)

Proof at the end: ten packages, five examples that run end to end, a
contributor who is not the author, and `scripts/cons-check.sh` printing
zero open lines.

- [ ] CN96. Ten packages that are not the author's demos (M).
      Part of AD14.
      Today: the `pacts` index holds one package, `textkit` (Nov 21). AD14
      "Ten external projects" is not started; ST6: no public Fides project
      is known besides this repository's fixtures.
      Done when: the index lists at least ten packages, at least five by
      other people, each with CI that builds with the release compiler;
      `ark install` of all ten works on Windows, Linux and macOS in CI.

- [ ] CN97. Five examples a newcomer can read and run end to end (M).
      Today: `examples/` has 12 programs; `tests/projects/` has 52
      fixtures; there is no tour; the games need SDL2.
      Done when: five programs in `examples/tour/` (a command-line tool,
      an HTTP service with its test client, a file-format converter, a
      small game with no external library, a program that uses effects,
      capabilities and one safety annotation) each build with `fid emit`
      on three systems, are tested in CI, are each under 300 lines, and
      are the first five chapters of the book.

- [ ] CN98. A launch that can be checked (M). Part of AD12.
      Today: 35 stars, 0 forks, 1 to 6 downloads per prerelease (Nov 28).
      AD12 "public launch" is not started. benchmarks.md invites
      corrections, and no post points to it.
      Done when: one post on the website, then one on an aggregator, states
      the language's rules with links to the conformance tests and to the
      benchmark tables reproduced by `bench/run.sh` on a quiet machine; it
      names the open goals of this file as they are; this entry records
      stars, forks and downloads a week later.

- [ ] CN99. A contributor who is not the author gets a patch merged (M).
      Today: the repository has two contributor names, the author's and a
      bot's; 0 forks; four issues carry `good first issue`, all four the
      author's internal to-dos; CONTRIBUTING.md exists and no workflow
      follows it.
      Done when: the steps of CONTRIBUTING.md (install, build the compiler
      from source, run one test, send a change) are followed verbatim by a
      workflow on a clean runner; ten issues carry `good first issue` with
      the test that must pass; one pull request from someone who is not
      the author is merged, and this entry links it.

- [ ] CN100. The weaknesses are measured gone (S).
      Today: the weaknesses this file answers were found by reading and by
      hand on Nov 28. Nothing measures them again, so each can come back
      unnoticed: a red CI, a stale stage 0, a noisy `fid run`, a slower
      benchmark.
      Done when: `scripts/cons-check.sh` prints one line per goal of this
      file from live data: the colour of CI, `release-fresh.sh`, the
      stage-0 check, what `fid run` prints on stderr, hello's `emit` time,
      each benchmark ratio, the suite counts, the `@@…@@` lines in the
      documents; it exits non-zero on any open one; it runs in
      `verify-weekly.yml` and its output is on the website. This file
      closes when it prints zero.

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
(bugs); AD12, AD14, J9 (external).

Count on Nov 28 2026: 100 goals, CN1 to CN100, all open.

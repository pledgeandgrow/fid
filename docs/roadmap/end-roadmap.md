# End Roadmap — Final-Gate Goals

> Finished goals (1) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/end-roadmap.md](done/end-roadmap.md). This file keeps the open and partly done ones.

> Goals moved here on Nov 22 because they are best done at the very end,
> once the compiler and stdlib stop changing: release cadence and LTS
> machinery, crater-style builds, soak tests, CI slowdown gates, docs and
> benchmark publishing, and hardware validation. Doing them earlier wastes
> the run — a soak or a reproducible-build record of a moving tree ages
> immediately.
>
> Each entry names the roadmap it came from; the source keeps a `[>]`
> pointer. When the tree freezes for a stable release, work this file top
> to bottom.

## Release commitment: 0.9.0, then stable 1.0

The next release, **0.9.0**, is the hardening release for the gaps identified
in the December 1.0-readiness review. Its scope is: all required hosted CI
and release-candidate gates green; deterministic bootstrap and caches;
24-hour and week-long service soaks; independent-project compatibility runs;
compiler memory and incremental-build improvements; generated-code
performance with published comparisons; real platform validation for every
platform advertised as supported; signed and verifiable release artifacts;
complete public documentation examples; and external pilots with their
resulting correctness and usability fixes.

**Stable 1.0 does not ship with silently unresolved open or partial goals.**
Every open and partial goal in this final gate and every other roadmap included
in the 1.0 contract must be completed with its acceptance evidence, or be
explicitly and publicly descoped from 1.0 with the reason and the release that
will own it. This file remains the checklist; moving an item to `done/` needs
the evidence its own Done-when clause requires, not merely an implementation.

## From competitive-roadmap.md

- [~] ST4. A release every six weeks, on a date, whatever is ready (M).
      Nov 22 audit: PROCESS/FUTURE — the policy is written
      (stability.md:101-102) and four dated prereleases exist (v0.7
      through v0.8.2-unstable), but none demonstrates the cadence (9-week
      gap, then same-day tags) and release.yml (which would mechanize it)
      has 0 runs. Cannot be code-done.
      Done: the policy. Left: the first dated release.

- [~] ST5. Long-term support releases with security fixes (M).
      Nov 22 audit: PROCESS/FUTURE — the LTS policy exists
      (stability.md:103) but no LTS release can exist until releases
      accumulate; nothing to verify yet.
      Done: the policy. Left: the first LTS release.

- [~] ST6. Before each release, build every known public Fides project, as Rust's
      Nov 22 audit: mostly done — scripts/crater.sh + projects.txt +
      baseline.txt (saved Nov 17 from the 0.8.0 fid; the "no baseline"
      Left is stale) + the crater job in release.yml:222-254. Precise
      gaps: projects.txt holds only this repo's own fixtures (no known
      external project yet), and release.yml has ZERO runs ever — all
      four tags were cut without the gate.
      crater does (L).
      Done: the rule. Nov 15: the list, `scripts/crater/projects.txt` (local or
      git source, command, files), and `scripts/crater.sh`, which copies or
      clones each, runs `ark install` where there is an ark.toml, builds each
      file (`check`, `run` or `ccompile`) and fails on a file that built with
      the last release (`scripts/crater/baseline.txt`) and does not now; the
      `crater` job of `.github/workflows/release.yml` runs it with the new fid.
      Left: no public project outside this repository is known, so the list
      holds this repository's examples and tests/projects; the first baseline
      (`scripts/crater.sh --save` with a release's fid).

- [~] ST10. Signed checksums for every download (S).
      Nov 22 audit: mostly done — release.yml:278-299 makes SHA256SUMS
      over installer+tar.gz+docs and attests provenance per file; the
      root SHA256SUMS is tracked (1fee238) and v0.8.2 carries the asset.
      Precise gaps: never proven on a real release (release.yml 0 runs;
      nothing signed to verify), and Authenticode still has no
      certificate (FIDES_SIGN_PFX).
      Done: `SHA256SUMS` and a Sigstore build provenance attestation per archive in `release.yml`. Left: proven on a real release.
      Nov 15 (checked): that release.yml was gone — commit 9f2ba40 (Nov 2)
      deleted it and build-installer.yml, and it never had an attestation
      step. A new `.github/workflows/release.yml` builds the installer and the
      Linux archive, writes `SHA256SUMS` over both and one
      `actions/attest-build-provenance` attestation per file, and attaches
      them to a draft release of the tag; `scripts/release-checksums.sh`
      stays for a local build. Left: proven on a real release; Authenticode
      signing of the installer needs a certificate (installer/build-installer.sh
      `FIDES_SIGN_PFX`).
      Alias CN8 (cons-roadmap.md, was [ ]), merged here Dec 4 2026. Its entry, as it was:
        CN8. Signed, checkable downloads (M).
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

**Acceptance:** two years of releases with no unannounced break.

## Track AD — Real use

Only this produces true production years. It starts now, at small scale.

**Using it ourselves**

- [~] BM9. CI fails on a slowdown over 5%, per benchmark (release D7, tighter) (M).
      Done (Nov 4): `bench/check.sh` fails on a slowdown over `LIMIT_PCT` against
      `bench/baseline.txt`. Verified Nov 15: `.github/workflows/bench.yml`
      already ran it in CI (base commit records, head checked, 10%). Nov 15:
      `check.sh --ab` runs the base and head executables in turn on the
      runner and re-measures a program over the limit before failing;
      bench.yml now uses it with `LIMIT_PCT=5`. Left: CI runs to show 5%
      holds without false failures; the BM3/BM4 sets in the gate
      (`SUITES="game work"`) once they have built.

- [~] BM10. A public page of results over time, losses included (M).
      Verified Nov 15: docs/benchmarks.md is that page (Nov 2, 3 and 15
      runs, weak spots, a corrections policy). Nov 15: `bench/history.sh`
      adds a run's tables to it unchanged, newest first. Left: on the
      website, and kept up (the weekly Linux tables are artifacts, added by
      hand).

**Acceptance:** anyone can reproduce every number with one command.

## Track OP — Optimizer

Today the native path keeps most values in stack slots (seven callee-saved
registers hold the hottest values), runs a small IR optimizer and leaves floats
in memory. This track is where most of the speed is.

**Foundations**

- [~] AD13. Publish the benchmarks (BM10), and invite corrections (S).
      Done (Nov 15): `docs/benchmarks.md` (a page of the site): what is
      measured and how to reproduce it, every result in the repo (Nov 2,
      Nov 3, a Nov 15 run through C on a busy machine), where Fides loses,
      and a corrections section pointing to GitHub issues. Left: putting it
      online (AD2's hosting), a quiet-machine run with native numbers and
      the spread (BM8), results kept over time (BM10).

- [~] SL19. Every public function documented with an example that runs in CI (L).
      Nov 22 audit: mostly done — scripts/doctest.py + tools/doctest.fd,
      CI-wired (ci.yml:123,:128, enforced by ci-wiring-check.sh CU7);
      737 /// Example: blocks over 147 files (was 528/31). Precise gap:
      examples on the rest (quic.fd 0, fs.fd 1, ~6000 pub items) —
      mechanical writing, no code or CI work left.
      Done: `scripts/doctest.py` extracts `/// Example:` code blocks from
      .fd sources and runs each as a program through `fid run` — CI-gatable
      (exit 1 on any failure); `(native only)` marker skips FFI examples on
      the interpreter. Nov 15: 528 examples (519 run, 0 fail, 9 native
      only) over 6706 pub items; each checks its result with `assert` or
      `assert_eq` (doctest.py looks only at the exit code). The 31 most used
      modules have an example for nearly every public function: string, vec,
      collections, iter, fmt, math, json, encoding, path, time, datetime,
      sort, set, queue, stack, bigint, decimal, regex, hash, random, result,
      csv, uuid, semver, url, log, metrics, bits, bitset, args, env. Writing
      them fixed `utf8_encode` for U+0080-U+00FF, `random`'s state (a `pub
      const` never advanced: every `uuid_v4()` was the same), `bit_mask(63)`,
      `fmt_bytes`, and the smallstr and rope lengths. Left: the other
      modules; examples on methods (doctest.py reads `/// Example:` at
      column 0 only); doctest.py's failure line is the first `[build]`
      line rather than the error.
      examples (`scribe` renders docs only).
      Alias CN86 (cons-roadmap.md, was [ ]), merged here Dec 4 2026. Its entry, as it was:
        CN86. Every example in the documentation runs (M). Part of SL19.
        Today: CI's doc-examples step is red on recent runs. SL19 is partly
        done: `quic.fd` has 0 examples, `fs.fd` 1, about 6,000 public items
        in all; `tools/doctest` runs the `/// Example:` blocks.
        Done when: every fenced Fides block in README.md, `docs/guides`,
        `docs/reference` and the book compiles with the release compiler,
        and each block with a stated output prints it; the step is green in
        CI; SL19 covers the 50 most used modules.

- [~] VF16. Week-long soak tests of a service under load, with flat memory (release
      I6 is 24 hours) (M).
      Done (Nov 7): `scripts/verify/soak.py` runs `tests/verify/soak_service.fd`
      (HTTP head parse, JSON, a bounded cache) and fits the memory slope of
      the second half. Run: fails at once — L1, ~3.9 KB leaked per request on
      the C path, out of memory after ~1 M requests (15 s); `fid run --leaks`
      names the sites. Checked Nov 16 by reading: L1 was measured on Nov 7,
      before ownership (proposal 0004, Nov 8) made the lowering drop every
      string, Vec and map it names (the sites `--leaks` listed are core's
      and the lowering's: String_slice, concatenation, int_to_str, the Vecs
      of http_parse_head and json_get_*); http.fd and json.fd keep no string
      outside it, and core's HashMap_remove and Vec_clear drop what they
      remove. Nov 16-17, a real socket server under load
      (`scripts/verify/soak_http.py`, docs/verification/soak-http.md): it
      leaked per request on kept-alive connections; found and fixed Nov 17
      (docs/verification/soak-http.md: a handler's result called
      through a function value, and `hc_text`, each kept a second owner).
      After it `soak.py` and `soak_http.py` are flat; a 30-minute socket
      soak took 10.1 million requests, 0 failed, at 6.0 MB (slope -0.04
      MB/hour). Left: the 24-hour run (started Nov 17 16:46,
      build/soak-http-24h/) and the week-long run.

## From release-roadmap.md

- [~] G4. `fides-os` builds with the released compiler, in its own CI (M).
      Nov 15: fides-os builds with `fid` (`emit --boot --load 0x1000000`):
      minimal.fd prints "Hello from Fides OS!" and the shell kernel reaches
      its prompt under QEMU. Its CI (fides-os .github/workflows/build.yml)
      builds fid from pledgeandgrow/fid and boots both; done when it has run
      green there. GRUB from an ISO, user mode, disk and network are not
      tested.
      Nov 22: the released `release/fid.exe` emitted the current shell kernel
      (439,736 bytes); QEMU booted it and printed `Fides OS v0.1` and the
      shell prompt. The public `pledgeandgrow/fides-os` repository currently
      has no GitHub Actions workflows, so the required own-CI run is absent;
      this used the current worktree with uncommitted kernel edits, not a
      clean checkout. Leave partly.

**Acceptance:** a kernel boots and prints under QEMU, from a clean checkout.

## Track H — Concurrency

- [~] I6. A sample service survives a 24-hour load test (M). A short run:
      160,000 requests stay at 5.2 MB with `http_serve_scoped`. The harness
      exists: `scripts/verify/soak.py` (--duration 86400) samples memory and
      heartbeats of `tests/verify/soak_service.fd`, an in-process request
      loop (no socket). Nov 16-17: `scripts/verify/soak_http.py` soaks the
      service over real sockets (docs/verification/soak-http.md); its
      per-request leak on kept-alive connections is fixed
      (docs/verification/soak-http.md), and a 30-minute socket soak
      passed flat: 10.1 million requests, 0 failed, 6.0 MB, slope -0.04
      MB/hour. Nov 22 audit: the recorded `build/soak-http-24h/` result
      directory is absent, so there is no 24-hour result to verify. Left:
      a 24-hour run and a rerun with the release compiler of this tree.
      Keep partial.

## From roadmap.md

- [>] Real hardware testing (QEMU ARM64, QEMU RISC-V, real UEFI firmware) → merged into CN15 (cons-roadmap.md), Dec 4 2026; its text is kept there.

## Moved here on Dec 4 2026 from competitive-roadmap.md

> These goals kept their IDs and their whole text; competitive-roadmap.md keeps a `[>]` line for each.

### Track BM — Measure honestly (competitive)

- [~] BM5. Service benchmarks in the TechEmpower style: plaintext, JSON, database,
      with the client on a separate machine (M).
      Nov 22: the suite exists — bench/service/ (plaintext, json, db,
      queries; Fides native and through C, Go, Node; load client wrk or
      load.py; `serve`/`load` split for a client on another machine over
      HOST/PORT). Verified locally: scripts/service-bench-check.sh PASS
      (selftests agree; fides-c, go and node answered every test right,
      2 s each: plaintext/json/db/queries ~33k/30k/29k/20k req/s for
      fides-c on a busy Windows machine). Separate-machine client
      verified Nov 22: load.py in WSL drove the Windows fides-c server
      over TCP — plaintext/json/db/queries
      17.8k/24.4k/14.9k/15.9k req/s, every reply checked. Weekly CI step
      exists (verify-weekly.yml under wrk on Linux) but has no run yet.
      Left: a real database server (the documented deviation — the
      World table is in memory) and native fides on Windows (pe_ir
      lacks p_signal_check/p_signal_register).
- [~] BM6. Compile-speed benchmarks: hello world, 10k, 100k and 1M lines, clean and
      one-line change (M).
      Done (Nov 15): `bench/compile-speed.sh` with `bench/gen_lines.py` (the
      same program of N lines in Fides, Rust, Go, C++ and Zig, every
      function reachable): `fid check`, Fides native and through C, and each
      rival in debug mode, clean and after a one-line change; `SIZES` up to
      1M; weekly on Linux (hello, 10k, 100k). Left: a recorded run, the 1M
      size measured. Nov 17: 1M measured in part (docs/benchmarks.md): fid
      check 3422 s, rivals 82-185 s, the native build stopped after 5.5 h;
      through C and the change row not run.
- [~] BM8. Runs on Windows and Linux, on a quiet machine, several runs, with spread
      reported (M).
      Done (Nov 15): run.sh gives the spread of the runs beside each best
      time and the load average before and after; on Linux "Fides native"
      is the machine layer (`--target x86_64-linux`; it was the C path
      there); `.github/workflows/verify-weekly.yml` runs every set on Linux,
      best of 5, tables kept as artifacts. Left: a quiet-machine Windows run
      and the first Linux run, published.

### Track ST — Stability and process (competitive)

- [~] AD3. `fides-os` as a standing test of bare-metal work (release G4) (M).
      Nov 22 audit: mostly done — bare-metal.yml's fides-os job (weekly
      + dispatch) + scripts/fides-os-boot.sh + the Nov 17 boot doc exist;
      the standing test works as designed (the first dispatch reported
      drift correctly). Precise gap (external): pledgeandgrow/fides-os
      @main no longer compiles against current fid (fat32/proc/p_malloc
      signatures) — a green run waits on that repo catching up.
      Nov 17: scripts/fides-os-boot.sh boots minimal, shell (banner,
      command list, prompt) and shell-input (echo and mem typed through
      the PS/2 keyboard via QEMU sendkey, timer ticking); bare-metal.yml
      fides-os job on push, PR and weekly, its stage-0 step scoped to what
      building fid reads (FROM=compiler/main.fd); 3/3 locally
      (docs/archive/verification/fides-os-boot-2026-11-17.md). The 4 `guard`
      statements in compiler/ that stopped stage 0 are renamed
      (`FROM=compiler/main.fd scripts/stage0-names-check.sh`: PASS, Nov 18).
      Nov 22: in CI the fides-os job is correctly skipped on push events
      (weekly/dispatch only). The `qemu` job is green again (bare tests
      build — run 44974093228). The fides-os job ran for the first time
      on dispatch run 44974711969 and correctly reported fides-os's own
      drift: pledgeandgrow/fides-os@main no longer compiles against this
      fid — vfs fat32_read_file/fat32_create_file signature changes,
      sched proc_set_priority/PROC_ZOMBIE/PROC_STOPPED/SIGKILL gone, and
      new `p_malloc needs unsafe` safety errors. The standing test works
      as designed; a green run now waits on fides-os catching up to the
      current compiler (work in that repo), plus FIDES_OS_TOKEN if it is
      private.
- [~] AD4. Every internal tool that can be in Fides is (M).
      Nov 22 audit: mostly done — 12 tools/*.fd; ported per
      docs/reference/internal-tools.md: release_notes, release_checksums,
      macho_check, fuzz_triage, doctest + ark/scribe/veil (+ the installer
      flip, AD1). Precise gaps: doctest.fd differs from doctest.py in
      --emit mode (no "native:" summary line, 2/3 differ), and ~20
      drivers remain (scripts/fuzz/*, scripts/verify/*, enc-oracle,
      tests/harness.rs, verify.sh family).
      Done (Nov 15): `docs/reference/internal-tools.md` lists every script and tool
      and what keeps it out of Fides. Ported, with the same output as the
      originals (kept): `tools/release_notes.fd` (scripts/release-notes.py)
      and `tools/release_checksums.fd` (scripts/release-checksums.sh); Nov 16,
      `tools/macho_check.fd` (scripts/macho-check.py) and
      `tools/fuzz_triage.fd` (scripts/fuzz/triage.py). Left:
      most drivers need a process API with timeouts, kill and parallel
      children; the
      shipped ark, scribe and veil are still the Rust ones (AD1).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — the process API with time limits (stdlib/process.fd
      process_spawn, process_wait with a timeout, process_run_argv) is
      there: test_process_spawn matches its 13 lines on run, ccompile,
      pe_ir, --nat and x86_64-linux (WSL). Left: the doctest driver port
      fails tests/tools/doctest/check.sh (1 same, 2 differ: in --emit mode
      tools/doctest.fd lacks scripts/doctest.py's 'native: ...' summary
      line); only 2 of about 25 drivers are ported; the shipped ark, scribe
      and veil are still Rust; WASI and macOS not run.
      Nov 24: the check is clean — tools/doctest.fd tracks each native
      example's build route (emit, or the C-route fallback with emit's
      error) and prints the 'native: N built by emit, M by the C route
      after emit failed' summary, '  C ROUTE' lines and the verbose
      '(native, <route>)' tag, like doctest.py. check.sh: 3 same, 0
      differ. Nov 25: scripts/verify/cov_instrument.py is ported as
      tools/cov_instrument.fd and tests/tools/cov_instrument/check.sh
      passes against Python — plain generated C, line-marked C, #line
      form, sparse-#line form, --self-test and the missing-argument exit:
      6 same, 0 differ. Left of the audit: the remaining drivers to port;
      the shipped ark/scribe/veil are still Rust until a release rebuild.
      Nov 25 evening: 25 more ports, each with a tests/tools/<name>/check.sh
      that runs the original and the port with the same arguments and
      compares stdout, exit status and the files written (all pass, built
      with `fid ccompile`; docs/reference/internal-tools.md has a paragraph
      per tool). Gate and verify: expect, leak_check, stale_cache_test,
      rules_smt, compile_gate (+ bench compile-check), me_measure,
      nat_gate, pass_matrix, variants, coverage, chaos, soak, interleave,
      enc_oracle, gen_brotli_dict. Fuzzing: fuzz_gen (802 programs
      byte-identical; tools/py_random.fd is CPython's MT19937, so a seed
      names the same program), fuzz_vs_c, fuzz_frontend, fuzz_parsers,
      reduce, fuzz_nightly. Target runners: cross_test, wasm_test,
      bare_qemu_test, sanitize. Left: tools/fuzz_triage.fd predates
      triage.py's Nov 19 changes (majority result without a .want, the
      "environment?" group, M24/M25 hints), so fuzz_nightly's check is 1
      same, 1 differ; `--gen` in variants and coverage; the lanes this
      Windows machine cannot run (qemu-user, WSL, QEMU boots, ASan/TSan,
      the @cfg(unix) code of chaos/soak/interleave); clean-bootstrap,
      build-variant, repro, verify.sh/verify-selfhost.sh, tests/harness.rs
      and bench/run.sh, which internal-tools.md lists as not ported and
      why. Eight tools reach getcwd, local time, sockets or affinity
      through their own extern "C" blocks (no stdlib call yet), so they
      build with ccompile, not `fid run`.
      Dec 4 (written, not built or run): tools/fuzz_triage.fd has
      triage.py's Nov 19 changes: a seed without a .want is compared with
      the majority of its backends (else the most common finished result,
      else run's), machine-side failures (timeout, out of memory, a C
      compiler that could not start) are grouped as "environment?" and
      listed at the end, the M24/M25 and q4/q8 hints, addresses as 0x in
      the stderr key line, "want"/"expected" in place of "C". Left:
      tests/tools/fuzz_nightly/check.sh (1 same, 1 differ before) to
      show 2 same.
      Dec 18 (build/goal-triage-1218/fid-patch/fid-29.exe):
      tests/tools/fuzz_nightly/check.sh: 1 same, 1 differ. The runs
      and the kept files are the same (seeds 7 and 8, plain and
      rich); the triage step differs on seed 8, whose program the
      compiler refuses (`if 87 > 214 {`, BG514): triage.py groups it
      with seed 7 under `...: no errors (N ms)` and prints want
      '15822'; the port prints the error's text and want ''. Left:
      which of the two is right for a seed that does not compile,
      then the port or the script; and `--gen` in the variants and
      coverage ports.

## Moved here on Dec 4 2026 from release-roadmap.md

> These goals kept their IDs and their whole text; release-roadmap.md keeps a `[>]` line for each.

### Track A — Release foundations (release)

- [~] A4. The suite runs on the self-hosted compiler too, not only `fidesc` (M).
      Done: `fidesc test --compiler release/fid.exe`. Nov 16: in CI weekly
      (verify-weekly.yml `suite-fid`, Linux and Windows, normal and
      expected-fail). Left: its first results; on every push it is too slow.
      `tests/` parity is a local script today.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — the midend group's stage-0 part holds:
      `scripts/stage0-names-check.sh` passes on its 14 files (and on all
      494), and the frozen fidesc's `dump-ast` parses all 14 (ir_ser.fd
      builds ExternDecl with ExternDecl_new). Left: A4 itself, the suite
      run by fidesc's harness with fid as the compiler (normal and
      expected-fail), still has no first result (not run: a multi-hour
      job on a shared machine); the other groups' stage-0 blockers were
      not checked.
      Dec 18: the weekly suite-fid job has run: on Dec 12 (run 48995222855)
      windows-latest fails and ubuntu-latest is cancelled; on Dec 5 (run
      47505864514) both fail. So the suite on the self-hosted compiler runs in
      CI and does not pass yet.
- [~] A11. `verify-selfhost.sh` baseline restored (S). Saved at 36/47 on all three
      backends. Left: the 11 others are old debugging probes (`probe_*`, removed names,
      the old `str` rule) or run the compiler inside the interpreter, which is slow.
      Nov 18 (stage 0 of Nov 16): survey with `scripts/verify/selfhost-survey.sh`;
      two stale tests fixed (test_mono, test_compiler), the others pass on the
      working tree; the five slow in the interpreter are listed in
      `tests/selfhost/interp-slow.txt` and get `LIMIT_SLOW` (1200 s) in
      verify-selfhost.sh (docs/archive/verification/a11-m7-lint-mixed-2026-11-18.md).
      Left: with the final compiler, `LIMIT=1200 ./verify-selfhost.sh`, then
      `--save` the baseline.

### Track D — Native performance (release)

- [~] D9. `emit` of hello world under 0.5 s: stop re-checking the stdlib on each
      build, by caching its checked form (L).
      Done Nov 4: core.fd is checked once per (compiler, core.fd) pair, a stamp
      in the temp directory skips its bodies after. Hello-world timing not
      re-measured.
      Measured Nov 6: 3.2–3.7 s (front end 2.2 s, then lowering and codegen of
      the whole stdlib). Left: the checked stdlib cached in a binary form
      (competitive CS2) and lowering only what is reached.
      Dec: `fid emit hello.fd` = 2.57 s on this machine (fid built from
      this tree) — improved but still 5x the goal.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — `d9-emit-time-check.sh` (RUNS=3) passes: the cache key is
      the executable's hash on a development build, and pruned and
      unpruned emits match `fid run` on 5 programs. On a busy machine: a
      fresh emit of hello 1.6 s, a rebuild after an edit 1.3 s, up to date
      0.28 s. Left: the 0.5 s target (the lowered stdlib is not cached); a
      RELEASE=1 build (the `src-` cache key); cross-test x86_64-windows and
      x86_64-linux against FID_PE_PRUNE=0.
      Nov 22: the lowered-IR cache was built out and measured, and stays
      OFF by default. Best of 5 (loaded machine, -O2 fid, `emit --nat`):
      plain hello 3403 ms warm vs 3321 no-cache, a `use vec` hello 3433 vs
      3373 — replaying a lowered IrFunction costs about what lowering it
      does (both build the same Vec/Inst objects), and the declaration
      salt, the per-function AST keys and the rewrite of core's 11.4 MB IR
      eat the rest. Landed while measuring: FID_IRCACHE=off/0/no/none/
      false really turn it off (they were read as file paths),
      FID_IRCACHE=auto picks <TEMP>/fid-irc[p]-<hash>.bin with pruned
      (emit) and full (run/dump-c/ccompile) builds in separate files, a
      per-entry check word (format ver 3) stops a torn or damaged file
      from replaying silently wrong IR, FID_IRCACHE_STATS=1 counts
      (tests/tooling/ircache-check.sh gates it). The 0.5 s target needs a
      cheaper artifact than lowered IR, or a faster lower().
      Alias SP3 (llvm-roadmap.md, was [~]), merged here Dec 4 2026. Its entry, as it was:
        SP3. `fid emit` of hello world under 0.5 s, then under 0.1 s (release D9):
        today the front end takes most of it (M).
        Measured under competitive CS1: 631 ms with the binary stdlib and
        the function cache warm (-O2 compiler; front end 138, lower 185,
        mid-end 256, native 43 ms). Left: both targets; lowering and the
        mid-end are now most of it.
        Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
        partly — the whole mid-end works only on what main reaches (e-graph
        functions on hello `--nat`: 152 of 834; a sample 58/54 same), but an
        uncached `emit hello --time` takes 1.0–1.2 s on a loaded machine
        (iropt ~180 ms, lowering ~270, native code ~300). The check script's
        "4 ms" was a cache hit, and its hello expectation is wrong. Left:
        0.5 s, then 0.1 s.
        Nov 23 audit (fid-nov22.exe): 1761 ms total — front end 730
        (typecheck 271, mono 340), lower 259, iropt 177, native code 503.
        Both targets unmet.
        Nov 27 gate (stopped part way; gcc -O2 builds of the Nov 25 and Nov 27 trees,
        scratchpad fb3/fb4 fidg.exe, measured on the same machine):
        `emit hello --no-cache`: total 891-1071 ms, wall 1057-1228 ms (before
        997-1086 / 1322-1405); mono 37 -> 10-13 ms (mono.fd skips bodies it
        cannot change), native code ~240 -> 170-205 ms; build/emit exit right
        after the image is written (main.fd g_main_fast_exit, FID_NO_FAST_EXIT=1
        off). Image identical with FID_MONO_FULL=1. Left: 0.5 s; lowering
        (280-420 ms) and iropt (~200 ms) are most of it.
      Alias CN33 (cons-roadmap.md, was [~]), merged here Dec 4 2026. Its entry, as it was:
        CN33. Hello `emit` under 0.5 s (M). Finishes D9, CS1, SP3.
        Today: 0.93 to 0.96 s on Nov 28 (loaded machine), 0.89 to 1.07 s
        `--no-cache` in the Nov 27 entry of benchmarks.md; D9's Nov 27 note
        puts about 0.6 s of a fresh emit inside the compiler's own timing
        instrumentation. The targets are 0.5 s cold and 0.1 s warm.
        Done when: `bench/compile-check.sh` and the D9 check pass on the
        quiet machine: cold under 0.5 s, a second emit under 0.1 s; the
        stage times are in this entry.
        Dec 2: not met; measured (docs/archive/perf/compile-speed-2026-12-02.md).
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

## Moved here on Dec 4 2026 from cons-roadmap.md

> These goals kept their IDs and their whole text; cons-roadmap.md keeps a `[>]` line for each.

### A. Truth first: bootstrap, CI, release (CN1–CN10) (cons)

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

      Dec 5: the next layer is named. The committed tree does not pass
      its own secrecy analysis under ANY compiler (reproduced with the
      Nov 30 stage0 and with build/shared4 of Dec 3-4): since 095e215c
      ed25519_public_key (@declassify) passes its @secret seed by reference
      to ed_check_seed/ed_expand, and E059 forbids a secret reaching a
      reference parameter — `@declassify` declassifies the return edge only,
      it does not relax flows INSIDE the audited function, yet the E059 fix
      line itself says 'call X from a function marked @declassify'.
      Annotating the helpers is impossible: the taint then cascades through
      sha512_bytes, ed_slice and even Vec.get/set (verified). The fix is in
      compiler/secrecy.fd: a @declassify function must be an audited zone
      whose internal secret flows are unreported, with only the return edge
      declassified — or the ed25519/x25519 restructure the analysis demands.
      Until then every workflow fails at the same step: Build fid (one stage),
      E059 in ed25519_public_key lines 424-425. The qemu-kvm ubuntu-24.04
      failure of android.yml was fixed the same day (qemu-system-x86).
      Dec 5 addition — THE BOOTSTRAP PARADOX: the audited-zone fix was
      applied to compiler/secrecy.fd (the missing `!self.declassify` guard
      in sec_apply_summary, matching the guards sec_ret and the
      write-through-reference check already had) — and the verification
      build still failed with the same E059s. Reason: the secrecy analysis
      is frozen INTO the stage0 binary; the fixed secrecy.fd only takes
      effect in a compiler built FROM it, which stage0 can never produce
      because its own frozen analysis rejects the tree first. The fix
      cannot bootstrap itself. Escape paths, in order of preference:
      (1) strip the @secret/@declassify annotations from stdlib crypto
      LOCALLY (uncommitted), build stage1 with stage0 — no annotations, no
      analysis — then restore them and let the fixed stage1 build the real
      tree; annotations affect checking only, not codegen;
      (2) pin an older stage0 from before the secrecy analysis existed, if
      the tree still compiles under it (unlikely, the tree moves fast);
      (3) a compiler flag/env switch that disables secrecy analysis, if
      one is ever added — worth adding now exactly for this.
      The verification script is build/cnfix/sweep-native.sh; the failed
      build log is build/cnfix/verify-build.log.
      Dec 5 evening — PARADOX ESCAPED LOCALLY: escape path (1) works.
      A snapshot of compiler/+stdlib/ with every annotation token stripped
      (build/cnfix/snap) compiles under the pinned stage0 (EMIT_EXIT=0),
      giving build/cnfix/fid-fixed.exe — a binary whose secrecy analysis
      is the fixed audited-zone one. Gate result: `fid-fixed.exe check
      compiler/main.fd` on the REAL annotated tree prints `no errors`,
      zero E059 — the tree compiles for the first time since 095e215c.
      What remains is mechanical and cross-compilable from one machine
      (scripted in build/cnfix/verify-and-repin.sh): dump-c the real tree
      with fid-fixed, wrap, stage0-build-all.sh -> all six seeds (the
      macOS pair CN1 lacks included), upload to the `stage0` release,
      update the sha256 pins. CI then compiles the tree again.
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
- [x] CN7. The bootstrap from fidesc works, or is not offered (M).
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

      Dec 4: the fidesc-built corruption is root-caused and fixed
      (56ce03f0): the runtime has required every str to carry its counted
      header since the Nov 22 hardening, but the frozen bootstrap's C
      primitives (p_str_concat, p_to_str, p_sb_to_str, ...) still returned
      raw malloc blocks, so the first temporary drop panicked "a str
      without a string header" — the failure postdates the 2g.79 notes,
      which is why they do not mention it. After the fix a fidesc-built
      binary runs string programs correctly (minimal repros in
      build/tg21); whether the compiler itself now runs is decided by the
      rebuild in flight, and the wall re-measurement is
      build/tg21/run-coldboot-measure.sh.

      Dec 5: closed in the second direction. The corruption classes were
      root-caused one after another, each already fixed in source the
      artifacts predated: the counted-string producers (56ce03f0),
      NULL-passing concat ("|cr" + p_getenv), and the malloc-rename
      recursion — fidesc relies on the textual ordering of its
      `#define malloc p_malloc` against the allocator implementation,
      which `fid split-c` breaks by hoisting every define into the
      header all units share; the first allocation recursed
      arena -> malloc -> p_malloc -> arena to the stack guard. With the
      immune `(malloc)` calls a fidesc-built fid compiles the tree and
      produces working binaries (build/tg21/stage1-clean.exe). But the
      wall re-measurement settled the offer: 14.9 GB in 42 seconds of
      type-checking, still climbing — the frozen lowerer frees a fifth
      of what the current sources allocate, and finishing its drop port
      is not worth it against CN101's chain. `bootstrap.sh` now stops
      when no stage 0 is pinned; README, AGENTS.md and stability.md say
      the Rust compiler no longer builds a working fid; 2g.79/CB8 close
      in the same commit.

- [ ] CN101. Version-chain bootstrapping: a release builds the next release (L).
      The structural answer to the frozen-bootstrap drift tax, the rustc
      model. Today's design keeps a frozen foreign compiler (src/*.rs) as
      the permanent root of trust and expects it to compile a moving tree
      forever; every hardening of the runtime or the language (the Nov 22
      counted strings, Vec::filled, future ownership work) silently breaks
      that expectation, and each break costs a rediscovery like the Dec 4
      one. The alternative: the frozen bootstrap's only job is to build
      the FIRST self-hosted release, once in history; from then on each
      tagged release is built by the previous tagged release, and the cold
      chain a skeptic replays is a documented sequence of source-auditable
      steps (v0.x -> v0.y -> ... -> current), each step's compiler
      understanding its own tree by construction. Most of the machinery
      exists: the pinned stage 0 in scripts/stage0.sha256 is already "the
      last release builds the next", CN1 already re-seeds it with each
      release, and the fixpoint check is already run per stage.
      Left: write the chain down per release (which binary built it, its
      fixpoint log), keep the per-release seeds available so any link can
      be replayed, extend the cross-check so two independent lineages
      (the fidesc chain and the release chain) must agree byte-for-byte
      where they overlap — Wheeler's diverse double-compiling, for which
      the project accidentally already has both implementations — and
      decide what then happens to src/*.rs (kept frozen as the historical
      root, or retired per CN7's second horn). Note the honest limit:
      this makes the trust root "auditable source plus rustc, once"
      instead of a permanent foreign implementation; a hex0-style
      full-source bootstrap is the only stronger answer and is not worth
      its years.
      Done when: docs/reference/selfhost.md (or a doc it links) carries
      the chain from the first self-hosted release to the current one,
      each link naming its seed binary and its fixpoint evidence; the
      weekly lane (verify-weekly.yml bootstrap) or a sibling replays one
      link end to end; CN7 closes in one of its two directions.
- [~] CN9. A clean clone builds `fid` with one command, in CI (M).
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
      Dec 4 (written, not run): .github/workflows/clean-clone.yml, on a v*
      tag or by hand with any ref: checks out into an empty directory
      (fails if release/, target/ or build/ exists), runs only `RELEASE=1
      ./scripts/bootstrap.sh` (stage 0 fetched by stage0-fetch.sh), then
      release-fresh.sh, `fid version`, hello on run and ccompile from a
      directory with no stdlib, and fails if release/ holds anything but
      the host's binary, its stamp and the stage-0 directory; ubuntu,
      windows and macos. Wired in scripts/ci-wiring-check.sh. Left: a run
      on all three (needs a push or a dispatch).
      Dec 18: clean-clone.yml ran once, on Dec 10 (run 48466240039, eadc5bce):
      the bootstrap fails on ubuntu-latest, windows-latest and macos-latest.

### C. Generated-code speed (CN21–CN32) (cons)

- [~] CN21. A quiet-machine scoreboard, kept current (S).
      Today: the tables are Nov 17, on a machine with load average 8 to
      44, spreads ±8% to ±136%. BM8 (quiet-machine runs) and BM10 (a
      public page of results) are partly done. fib(40) on Nov 28 on a
      loaded machine: Fides native 0.77 to 0.95 s, Rust 0.39 to 0.61 s.
      Done when: `bench/run.sh` (the core, work and game sets) runs with
      every other process stopped: spreads under 10%; benchmarks.md's first
      table names the commit and the binary; `bench.yml` re-runs it on each
      release and fails on a slowdown over 5% (BM9); BM8 and BM10 close.
      Dec 4 (written; checked with fake result files only): bench/run.sh
      runs each program RUNS times and reports the median and spread
      ((slowest - fastest) / median, "!" over 10%; STAT=best for the old
      cell); bench/quiet.sh samples how busy the CPU is (/proc/stat, the
      Windows processor counter, top) before, between and after
      programs, never while one is timed; QUIET=mark (default) marks a
      busy run, QUIET=refuse will not start one and exits 3. Every run
      writes bench/out/results-<set>.json (each run's time, the commit,
      the fid binary's SHA-256 and `fid version`, toolchains, the quiet
      samples). bench/compare.py fails on a Fides program more than 5%
      slower beyond the larger spread, or newly wrong (BM9);
      bench/scoreboard.py writes docs/benchmarks.md's new Scoreboard
      section between marker comments, quiet runs only (BM10);
      bench/quiet-run.sh runs the core, work and game sets in one
      command. bench.yml gains a `scoreboard` job on v* tags (and a
      dispatch input) that builds this and the previous tag's fid,
      compares them per set and keeps the results as an artifact. Still
      needed: a quiet-machine run of bench/quiet-run.sh on Windows and
      Linux with every spread under 10% and its scoreboard written into
      the page, a first run of the scoreboard job on a tag, a
      ci-wiring-check.sh entry for it; then CN21, BM8 and BM10 close.

### H. Developer experience (CN81–CN90) (cons)

- [~] CN84. positioning.md and the feature tables say what is true (M).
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
      Dec 4 (written; the script's check run): scripts/feature-tables.py
      regenerates the Fides column of 16 comparison tables in
      docs/reference/positioning.md (the 7 "What Fides Doesn't Do"
      tables and the C, Rust and Zig Developer Experience, Ecosystem and
      Platform Support tables, between `<!-- feature-table: ID -->`
      markers) from the new docs/reference/features.json, where each of
      130 features names its evidence (a test path, a `fid`/`ark`
      command found in main.fd/ark.fd, a stdlib module, a builtin, an
      LSP method); `--check` fails when a ✅/⚠️ cell names no test, when
      evidence does not resolve, or when the tables differ from the
      JSON, and passes now (229 rows); `--report` lists the 19 tables
      not generated. The stale rows were corrected against the tree:
      ark, `fid debug` with DWARF/PDB, `fid doc`/scribe, the registry (a
      git index, ⚠️), fuzzing, PGO, LSP rename and code actions,
      workspaces, feature flags and the stdlib rows; hot reload and
      `persist` became ❌ (`fid watch` only re-runs a command), async "no
      coloring" ⚠️. The header's `fid watch` line, the tooling verdicts
      and the README's line count (about 400K, from counts.md) were
      fixed by hand; Developer velocity went from 9/10 to 7/10 (an
      editorial call to confirm); §6 is left to AI100. Still needed: the
      CI step `python3 scripts/feature-tables.py --check --report` in
      ci.yml, a test for `fid watch`, and evidence for (or removal of)
      the 19 head-to-head tables `--report` lists; then [x].

### J. Ecosystem and the proof that the weaknesses are gone (CN96–CN100) (cons)

- [~] CN97. Five examples a newcomer can read and run end to end (M).
      Today: `examples/` has 12 programs; `tests/projects/` has 52
      fixtures; there is no tour; the games need SDL2.
      Done when: five programs in `examples/tour/` (a command-line tool,
      an HTTP service with its test client, a file-format converter, a
      small game with no external library, a program that uses effects,
      capabilities and one safety annotation) each build with `fid emit`
      on three systems, are tested in CI, are each under 300 lines, and
      are the first five chapters of the book.
      Dec 4 (written; run on `fid run` only): five tour programs in examples/tour/ (01_cli word counter with options, 02_http a notes service and its client on 127.0.0.1 port 0 in one program, 03_convert CSV to JSON and back, 04_game 2048 with a scripted demo and `--play`, 05_effects effects, a capability grant, `sandbox`, `@crashfree` and a user effect), each under 300 lines, stdlib only, with a deterministic demo and an `// Expected output:` block; examples/tour/README.md; scripts/tour-check.sh compares output on `run` and, with EMIT=1, on `fid emit` builds. With build/r11/fid.exe all five pass `fid check` and tour-check passes 5 of 5 on `run` (02_http goes through module world's test network there: `fid run` has no sockets). Still needed: the EMIT=1 run on Windows, Linux and macOS (02_http's socket path has never run natively), then the CI step `FID=release/fid${EXE} EMIT=1 bash scripts/tour-check.sh` in the three jobs, the book's first five chapters pointing to these programs, and the lint false positives (unused parameters of functions with declared effects, 05_effects); then [x].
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

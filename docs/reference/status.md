# Fides status

The one page for where the project stands. Counts of files, lines and tests
are generated in [counts.md](counts.md); benchmark results are in
[benchmarks.md](../benchmarks.md); history is in [changelog.md](changelog.md);
open goals are in the [roadmap index](../roadmap/roadmap.md). Other pages link
here instead of repeating it. Updated Dec 30, 2026.

## Release

- **Latest release: v0.8.8-unstable** (Dec 1, 2026): the Windows x64
  installer and its checksums.
- **In preparation: v0.8.9-unstable.1.** It is neither tagged nor published
  (checked Dec 27); it is to ship the Windows x64 installer. The earlier tag
  v0.8.9-unstable was never released: its workflow
  ([50932851263](https://github.com/pledgeandgrow/fid/actions/runs/50932851263))
  failed its macOS x64 archive job; macOS ARM64 was cancelled and the
  checksums/provenance/release job was skipped. Windows and both Linux package
  jobs succeeded. The release
  workflow builds the Windows x64 installer and the Linux x64/ARM64 and macOS
  x64/ARM64 archives through the three-stage, fixpoint-checked bootstrap,
  checks each installed layout, and publishes checksums and provenance only
  when every required package job succeeds. The Windows installer is not
  code-signed.
- **Next release: 0.9.0**, scoped to the hardening needed for a credible 1.0:
  green release evidence, soak and external-project testing, compiler and
  generated-code performance, platform validation, documentation, signing,
  and external pilots. Stable 1.0 remains planned for January 2027 and waits
  for every open and partial final-gate goal in
  [end-roadmap.md](../roadmap/end-roadmap.md), plus the other roadmap goals
  that the 1.0 gate includes.

## Self-hosting

- The compiler in `compiler/*.fd` compiles itself. The release bootstrap
  (`RELEASE=1 scripts/bootstrap.sh`) starts from a released `fid` as stage 0.
  The experimental cold bootstrap from the frozen Rust compiler now reaches
  stage 2 on Windows x64 (`scripts/cold-bootstrap.sh`, Dec 5): stage 1 checked
  the compiler in 548 s at about 1.7 GiB RSS, emitted stage 2 in 14 minutes at
  about 4.5 GiB peak RSS, and stage 2 passed its smoke tests. This proves
  provenance, but it is not yet a practical or portable build path
  (known-bugs 2g.79).
- The native path builds the compiler with no C compiler: `fid emit
  compiler/main.fd` gives a `fid` that rebuilds itself byte for byte
  (`scripts/native-fixpoint.sh`). Dec 25: 112-153 s, 2.4-2.8 GB peak
  commit, with syntax trees and IR freed as the build goes
  ([benchmarks.md](../benchmarks.md)); the Dec 4 figure was 499 s at
  5.41 GiB.
- `src/*.rs` (`fidesc`) is frozen as a language implementation: it does not
  receive new language features and checks less than `fid`
  ([language-guide.md](language-guide.md#where-fid-and-fidesc-differ)). The Dec 5 cold-bootstrap work
  deliberately repaired its generated-C runtime and ownership lowering; those
  are bug fixes needed for provenance, not a resumption of fidesc development.

## Tests (last full runs)

| What | Compiler | Result |
|---|---|---|
| Suite, Windows, native backend, against stored results | Dec 27 tree (`cf12ffa3` with the fixes of [changelog](changelog.md)), native Windows | 1,844 of 1,873 the same. 28 build with neither compiler; `test_gat` is wrong ([known-bugs](known-bugs.md) 2g.125) |
| Suite, Windows, C backend (gcc), against the same results | the same | 1,824 the same. 24 build with neither backend. 15 build only natively: 11 need a library this machine lacks or test the native backend, 4 use `task_panicked`, which the C backend does not have. Of the 10 outputs that differ, 8 are right, `test_async_caller_before_resume` is a test of the native scheduler only, and `test_gat` is wrong in both |
| Must-fail programs (`scripts/diag-tests-check.py`) | the same | 896 of 896 refused or stopped with the expected message |
| Native self-build, byte for byte (`fid emit compiler/main.fd`) | Dec 26 tree (`5edac635`), native Windows | the compiler and the one it builds are identical |
| One-stage build through C, every unit at -O2 | Dec 26 tree with the `-g0` fix | Windows (zig cc) 825 s (Dec 27: 1,365 s with other jobs running); Linux x86-64 in WSL from the pinned stage 0: gcc 435 s, clang 534 s |
| Conformance (one program per rule of [reference.md](reference.md)) | 0.8.9 candidate, C-built Windows | 1,892 of 1,893 on each of `run`, `ccompile`, `emit` and `nat`; the one exception is documented FC39 |
| Leak gate (`scripts/leak-check.sh`) | the same | 52 of 54; `box_of_str` and `rc_sharing` do not compile (2g.124) |
| Broad C-to-WASI comparison | 0.8.9 candidate, batched local run | 1,626 passed; no build or runtime failures |
| Suite, Windows, native backend | 0.8.9 candidate | 1,600 passed; the one failure, `test_bg374_ct_ok`'s constant-time indirect-call rejection, passes on the Dec 20 tree (`run`, `ccompile`, `emit`, `nat`) |
| Suite, Windows, through C | 0.8.9 candidate | 1,637 passed; only local SDL2 and SQLite missing-library builds excluded |
| Suite, Linux x86-64, native backend | 0.8.9 candidate, WSL | 1,580 passed; `test_unix_socket` also passed on a native Linux filesystem after the `/mnt/c` socket limitation was isolated |
| Suite, Linux x86-64, through C | 0.8.9 candidate, WSL | 1,618 passed after the three filesystem-sensitive cases passed on a native Linux filesystem |
| `fid check compiler/main.fd` | Dec 7 tree, C-built Windows and Linux | no errors |
| pe_ir disassembly, FC97 and directed forms | Dec 6 tree, native Windows | 40 of 40 images, 0 undecoded instructions or round-trip failures; 36 of 36 directed forms |
| FreeBSD 15.1 VM, native and C routes | Dec 7 tree, C-built Linux | 42 of 42 images; the five repaired platform cases also passed 5 of 5 directly |
| Android x86-64 emulator, native images | Dec 7 tree, C-built Linux | Full run: 1,558 passed, 0 build failures, 98 skipped; the sole failure was an `adb push` transport error for `test_ed25519`, which passed its isolated rerun. The eight formerly failing cases passed 8 of 8 together |
| ARM64/RISC-V bare metal under QEMU, strict gate | Dec 7 tree, C-built Linux | 11 of 11, 0 skipped |
| Suite, Windows, through C | v0.8.8, Dec 1 | 1,532 of ~1,560 |
| Suite, Windows, `emit` (pe_ir) | v0.8.8, Dec 1 | 1,525 of ~1,560 |
| Suite, Windows, `--nat` | v0.8.8, Dec 1 | 1,536 of ~1,560 |
| Suite, Linux x86-64 / AArch64, through C under QEMU | Nov 29 tree | 1,467 / 1,466 of ~1,560 |
| Native fixpoint (`fid emit`, stage 2 == stage 3) | Nov 29 tree, again Dec 4 | holds |

For the Dec 1 Windows suites above, most of the remaining failures fall into three groups:
- programs that need a system library (SDL2, sqlite3) or sockets and
  signals under QEMU;
- programs compared against the wrong reference: the suite's reference
  had to be a C-built `fid`, because a natively built one ran interpreted
  tasks to their end (not so since FC74, Dec 30: an emit-built one gives
  the same verdicts);
- pe_ir gaps that 0.8.7 has too.

RISC-V was not run on v0.8.8.

**CI is red, but every compiler build now succeeds.** The push run of
`cf63ae4d` ([52056369470](https://github.com/pledgeandgrow/fid/actions/runs/52056369470),
Dec 27) built `fid` on Linux, macOS and Windows; the earlier runs did not. Six
things failed after the builds, and 18 jobs were skipped because of them:
- `test_std_power_flow` was refused by mistake (E058), on every lane;
- `mm-symbol-check.sh` crashed at random on Windows: a real memory error of the
  C runtime, and a second, rarer one of the check itself, whose threads shared a
  lexer table;
- `test_ev10_supervise` and `test_std_android_ndk` cannot be built through C and
  did not say so;
- `test_alloc_thread_heaps` and `test_xml_dtd_ns` pass the interpreter's limits,
  so its output is no reference for them.

The nightly Verify run of the same commit
([52085436782](https://github.com/pledgeandgrow/fid/actions/runs/52085436782))
failed in 6 of 9 jobs. The random-program fuzzers found nothing. Two sanitizer
jobs ended with no memory error found: their failures were comparisons with an
interpreter that cannot run the program, and two tests that misuse memory on
purpose. The other two lost their runner; the cause is not known. The lint job
counted 24 unused names more than allowed.

All of these are repaired in the tree and tested locally; no hosted run has
confirmed them yet. Not repaired: most of the 48 gate scripts that fail in the
nightly `gates` job. 35 of them share a fault in how they read the expected
output, which is fixed; what remains after that has not been measured on Linux.

**Checked Dec 29.** The push run of `a50273e0`
([52210030423](https://github.com/pledgeandgrow/fid/actions/runs/52210030423),
Dec 28) built `fid` on every platform again and failed in six jobs after the
builds: `static-rust` (the counts check: `counts.md` was stale, and is
regenerated), `windows-core` (`mm-symbol-check.sh`), the suite lanes
`linux-arm64`, `macos-arm64-c` and `macos-x64-c`, and the aarch64-windows
suite of `linux-build`. The nightly of Dec 28
([52271541618](https://github.com/pledgeandgrow/fid/actions/runs/52271541618))
failed `fuzz`, the four `sanitize-asan` jobs and `gates`; `opt`,
`sanitize-thread` and `soak` passed. The nightly of Dec 29
([52494446398](https://github.com/pledgeandgrow/fid/actions/runs/52494446398))
was still running at noon: `opt` and `sanitize-asan (0)` had failed,
`sanitize-thread` and `soak` had passed.

**Checked Dec 30.** The push run of `1ce5bb93`
([52647373194](https://github.com/pledgeandgrow/fid/actions/runs/52647373194))
built `fid` on every platform. `windows-core` passes its two new steps, the
reachability gate (OM9) and the unwinding gate (OM57), and stops at the
exact-IR assertions of OM132, as since Dec 26. `linux-build` fails at the
aarch64-windows suite (4 tests do not build), which skips `linux-core` and
with it its own OM9 and OM57 steps. The macOS lanes reached their suites for
the first time: x86_64-macos through C 1,679 passed and 14 failed;
aarch64-macos through C 1,679 and 12, native 1,627 and 9. aarch64-linux
through C 1,677 and 11, native 1,643 and 8. Three tests fail in all three of
those jobs (`test_bg418_c_global_array`, `test_i128_basic`,
`test_midend_inline_closure`; the first is fixed since, BG526), and the four
function-value tests on the two
aarch64 jobs; the names are in PL2's entry of
[end-roadmap.md](../roadmap/end-roadmap.md). The Editors job
([52667511353](https://github.com/pledgeandgrow/fid/actions/runs/52667511353))
is green on `8d35be0e`: the seven checks of FC137 run against the commit's
own `fid lsp`.

Nothing is confirmed on a Mac: the v0.8.9 release's macOS x64 package job
failed, its macOS ARM64 job was cancelled, and the macOS lanes are not
green; on Dec 30 both ran to their suites and failed 14 and 12 tests there.

## Bugs

- [closed.md](../roadmap/closed.md) (bugs-roadmap section): every entry is done (the
  count is in [counts.md](counts.md)).
- New bugs get BG ids in [compiler-roadmap.md](../roadmap/compiler-roadmap.md).
- Older open items and the traps developers must know are in
  [known-bugs.md](known-bugs.md).
- The reviews read code rather than run it; an entry marked "confirmed" was
  reproduced.
- v0.8.8 shipped two bugs: `--nat` built nothing (BG499), and the MySQL and
  Postgres drivers did not compile (BG500). Both are fixed in the
  repository's `stdlib/`, which `fid` reads at run time. The 0.8.8
  installer's `stdlib/` does not have the fixes.

## What holds

- Borrow checking with lifetimes usually inferred, on by default. References
  are restricted: stored references need lifetime parameters, returned
  references must be tied to inputs, and references cannot be sent to tasks.
- Value semantics for `Vec`/`HashMap`/`str`: `var b = a` gives an
  independent value. It is implemented with ownership and counts (proposal
  0004).
- Capabilities on imports (`use m with { IO, FS }`) and `sandbox { }`,
  checked per call site. The sandbox check is transitive. Grants do not
  propagate through the call graph (reference § 9.2).
- Effects (`!IO`, `!Net`, `!{}`, ...) inferred across the call graph, and
  resumable handlers.
- Bounds, overflow and double-free checks panic in every build on every
  backend.
- `comptime` runs ordinary Fides at compile time. Generics have inference,
  bounds and turbofish.
- 21 safety rules ([safety-rules.md](safety-rules.md)), each with a
  must-fail test. `fid qualify` writes the evidence as JSON; it is not a
  certification.
- Native executables with no assembler, linker or C compiler:
  - Windows x64 (`fid emit`, or `--nat`);
  - Linux x86-64, AArch64 and RISC-V ELF;
  - WASM/WASI;
  - Mach-O (built, never run);
  - Multiboot, UEFI and bare metal.

  Other targets go through C with `zig cc`
  ([cross-compilation.md](cross-compilation.md)).
- One binary is the compiler, interpreter, test runner, formatter, linter,
  debugger, fuzzer and language server. `ark` (packages), `scribe` (docs) and
  `veil` (coverage) ship beside it.

## Limits

- **Generated code is slower than Rust's on most programs.** On Dec 2 (quiet
  machine, pe_ir), fib took 0.55 s with v0.8.8 and 0.25 s with the Dec 2
  tree, against 0.18 s for Rust. Across the measured programs the tree is
  1.0 to 7x Rust's time. Details: [benchmarks.md](../benchmarks.md).
  The Dec 20 tree added SSE2 `p_simd_*` intrinsics on the C path,
  stack allocation for `Vec::filled_typed` with `n <= 8`, and `--fast`
  dev builds; generated numeric and small-Vec code is measurably faster,
  though the fib gap remains.
- **Building is slow and memory-hungry.** Self-compiling to C takes about
  45 s with an -O2 build of `fid`. The Dec 5 compile-memory baseline peaks
  at 1,150 / 3,220 / 4,190 MB for `check` / `dump-c` / `emit` of
  `compiler/main.fd`; the Dec 4 native self-emit took 499 s and peaked at
  5.41 GiB of commit; since Dec 25 the same emit peaks at about 2.7 GB in
  150 to 300 s ([benchmarks.md](../benchmarks.md)). `fid run --fast`
  disables 25 heavy iropt passes and builds in about a third of the time
  for iterative editing. An opt-in
  lowered-IR serialization probe of `dump-c` peaked at 13,251 MiB, so cache
  artifacts are not memory-neutral. Cache composition is also not yet
  transparent: a warm hello emit was slower than cold in the Dec 5
  measurement, `fid serve` memory-cache reuse is not byte-stable, and
  repeated C generation can still leak panic-table ordering state (OM112).
  `soleown` and `vecsroa` are on by default since Dec 24; the passes still
  opt-in are the list in [optimization.md](optimization.md).
- **Hot reload (`fid run --watch`).** `fid run --watch <file.fd>` keeps the
  interpreter alive and recompiles/reloads the module on every source change
  (in-process code swap). Useful for rapid iteration; `--watch-interval N`
  sets the poll interval in ms (default 500).
- **Leaks where ownership is not proven.** What the compiler cannot prove
  dead lives until exit. Long-running services should measure with `fid run
  --leaks`.
- **A panic in a task is confined to it on `fid run` and in native Windows
  executables (pe_ir)** (proposal 0012,
  CN74): the task ends, `await` propagates the failure, `task_panicked`
  observes it. The C backend still ends the program at a task's panic; the
  machine layer's leg is in flight. On pe_ir a CPU fault (a bad pointer, a
  stack overflow) in a task still ends the program. Everywhere: no unwinding, so a dead
  task's memory leaks and a mutex it held stays locked.
- **`check` is not proof.** The reviews still find programs that check clean
  and then fault.
- **Data races.** Cross-thread globals are checked and `spawn` arguments are
  deep copies. Raw memory shared through `unsafe` is the programmer's
  responsibility. `Vec`/`HashMap`/`str` are not synchronized.
- **Platforms.** Windows x64 (all backends) and Linux through C are covered
  well. Android has run on an emulator and FreeBSD in a QEMU VM; macOS, iOS
  and OpenBSD build but have never run ([platforms.md](platforms.md)).
- **Ecosystem.** The pacts index has one published pact (`textkit`).
- **Not for safety-critical use.** No independent security review has signed
  off; the review package is ready
  ([review-index.md](../security/review-index.md)).

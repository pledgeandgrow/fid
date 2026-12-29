# Verification

What is verified about the compiler, how, and with which tool. The current
results (suite lanes, conformance, fixpoints, leak gate) are in
[status.md](../reference/status.md); every bug the tools found, fixed or
open, is in [miscompile-log.md](miscompile-log.md), each with a repro in
`tests/verify/bugs/` or a test in the suite. Roadmap lines:
[competitive-roadmap.md § Track VF](../roadmap/competitive-roadmap.md#track-vf--verification-in-place-of-years)
and [llvm-roadmap.md § Track RL](../roadmap/llvm-roadmap.md).

All tools take `--fid <compiler>` (default `release/fid.exe`) and use
`CC="zig cc"` for the C path. Python tools need Python 3.10+; `soak.py` and
`interleave.py` need `psutil`. On Windows the Linux and GCC parts run in WSL
(check it first: `wsl.exe -e sh -c 'echo wsl-ok'`).

## Pages

| Page | What |
|---|---|
| [semantics.md](semantics.md) | VF9: big-step semantics of the language, rule by rule, tested line by line |
| [memory-safety-core.md](memory-safety-core.md) | VF11: the ownership calculus, its claim and proof sketch, the bounded model and the differential check against the compiler |
| [translation-validation.md](translation-validation.md) | VF6: the validator of the IR optimizer (`--validate`) |
| [kill-switches.md](kill-switches.md) | RL19: every switch that turns a pass off, read by `scripts/switch-check.sh` and `scripts/pass-matrix.sh` |
| [hidden-inputs.md](hidden-inputs.md) | what a build reads besides its source, and the cache keys that hold it (`scripts/hidden-inputs.py`) |
| [backend-checks.md](backend-checks.md) | RL9, RL11, RL12: image readers, backend mutants, machine-layer coverage |
| [signal-safety.md](signal-safety.md) | RL23: review of the crash and signal handlers of the native runtime |
| [soak-http.md](soak-http.md) | release I6, VF16: the socket soak and the keep-alive leak it found |
| [miscompile-log.md](miscompile-log.md) | VF19: every bug found, its cause and the test that catches it; triage of a new one |
| [optimization-validation.md](optimization-validation.md) | OM93: the generated matrix of every optimization pass and the proof or validator it has (`scripts/end_om93_matrix.py`) |
| [om220-end-state.md](om220-end-state.md) | OM220: the generated end-state measurement report (`scripts/end_om220_report.py`); a measurement, not a claim that the goals are met |
| [cons-check.md](cons-check.md) | CN100: one OK/OPEN line per consistency indicator (`scripts/cons-check.sh`) |
| [bootstrap-chain.md](bootstrap-chain.md) | CN101: the recorded release-to-release bootstrap links (`scripts/release_chain.py`) |

## Verification tools (track VF)

| VF | Tool | Run |
|----|------|-----|
| VF1 | `scripts/fuzz/gen_programs.py`: seeded random programs on `run`, `ccompile`, `emit` and the checked allocator, which must agree; `--rich` adds a struct, an enum with payloads, strings and f64 arithmetic. A seed names one program, so a seed is a repro. `scripts/fuzz/nightly.sh` runs both kinds and, on Linux, a sample under ASan/UBSan; `--batch` compiles many programs as one file, `--retries` reruns only the backends that disagreed, and `scripts/fuzz/triage.py` groups failures (machine-side ones, such as out of memory or a C compiler that could not start, under "environment?"). `python scripts/fuzz/test_gen_programs.py` checks the harness without a compiler | `N=300 FID=release/fid scripts/fuzz/nightly.sh` |
| VF2 | `scripts/fuzz/gen_vs_c.py`: random programs, each with an equivalent C program built by Clang (`zig cc` -O0/-O2) and GCC (-O0/-O2); all C builds must agree, then `run`, `ccompile`, `emit` must match them. `--avoid` steps around known bugs; `scripts/fuzz/reduce.py` shrinks a failure; `--ext2` adds fixed-precision floats, more of `str` and a `_` arm; `--jobs N`, `--log FILE`; `scripts/fuzz/vf2_long_run.sh` runs 1000+ programs per backend | `python scripts/fuzz/gen_vs_c.py -n 100 --seed 1` |
| VF3 | `scripts/fuzz/fuzz_frontend.py`: mutants of the suite (token edits, splices, cuts, deep nesting, odd bytes) through `fid check`; a crash, internal panic or hang is a finding; `--cov-fid` (a compiler built with counters) keeps inputs that reach new IR blocks; `--mode emit [--target x86_64-linux\|nat]` feeds the whole native pipeline; `--keep <dir>` carries the corpus across batches. The long coverage-guided run is `scripts/verify/vf3-cov-run.sh` | `python scripts/fuzz/fuzz_frontend.py --fid release/fid.exe -n 2000`; `FID=release/fid.exe bash scripts/verify/vf3-cov-run.sh` |
| VF4 | `scripts/verify/variants.py toggle`: each optimizer pass off in turn (iropt passes through `FID_IROPT_OFF`, `PEIR_*` constants in rebuilt compilers); no test's output may change. Whole suite, resumable: `scripts/verify/vf4-run.sh` | `python scripts/verify/variants.py toggle --tree . --sample 60 --gen 20`; `FID=release/fid.exe J=8 bash scripts/verify/vf4-run.sh` |
| VF5 | `tests/bootstrap/test_opt_*.fd`: one test per pass (fold, inline, dce, gvn, tailcall, licm, ranges, register allocation), checked against the interpreter; `tests/bootstrap/test_verify_peir_{coalesce,volatile,xmm,rotate}.fd`: one per `PEIR_*` switch of pe_ir | `python scripts/verify/expect.py tests/bootstrap/test_opt_*.fd` |
| VF6 | `compiler/tv.fd`: `--validate` or `FID_VALIDATE=1` checks each iropt pass that changes a function, and the SSA round trip, and undoes a rejected result ([translation-validation.md](translation-validation.md)). Last checked Dec 6: the directed `tests/tooling/tv-check.sh` gate passes with zero failures (26/26 self-tests, 78/78 pairs, the FC121 and FC122 fault injections as expected); FC121 and FC122 stay partial until the `SUITE=1` false-rejection lane passes | `FID=release/fid.exe bash tests/tooling/tv-check.sh` |
| VF7 | `scripts/verify/variants.py mutate`: compilers with one deliberate bug in a pass; some test must notice. Exit 1 when a mutant survives, 2 when one does not build | `python scripts/verify/variants.py mutate --tree . --tests 'tests/bootstrap/test_opt_*.fd'` |
| VF8 | `scripts/verify/cov_instrument.py` (counters at every function, IR block and source line of the compiler's C; lines from `FID_C_LINE_MARKS=1` marks) + `scripts/verify/coverage.py` (runs the suite, maps blocks and lines back to `compiler/*.fd`; `--goal`, `--goal-lines`, `--record`). The whole run is `scripts/verify/vf8-run.sh`; check: `tests/tooling/vf8-coverage-check.sh` | `FID=release/fid.exe bash scripts/verify/vf8-run.sh` |
| VF9 | [semantics.md](semantics.md), one printed line per rule in `tests/bootstrap/test_verify_semantics_ext.fd`; not mechanised | `python scripts/verify/expect.py tests/bootstrap/test_verify_semantics_ext.fd` |
| VF10 | `tests/conformance/`: at least one test per sentence of the reference that states a rule, every section §1–§13 (file name = section; modules the tests `use` in `_modules/`; count in [counts.md](../reference/counts.md)); `scripts/verify/conformance_coverage.py` fails on a section without a test; `tests/conformance/known-gaps.txt` lists the known failures. CI runs it on run, ccompile, emit and nat (`main.yml`: a test per rule in `static-rust`, the programs in `windows-core`) | `python scripts/verify/expect.py tests/conformance`; `python scripts/verify/conformance_coverage.py --min 1000` |
| VF11 | [memory-safety-core.md](memory-safety-core.md): `scripts/verify/own_model.py`, the bounded model, and `scripts/verify/own_diff.py`, its programs run through `fid` (`run`, `--leaks`, `--checked-alloc`) | `python scripts/verify/own_model.py --size 4 --self-test`; `python scripts/verify/own_diff.py --fid release/fid.exe --size 4 --per 60 --rejected 10`; `bash tests/tooling/vf11-own-model-check.sh` |
| VF12 | `scripts/verify/repro.sh`: each program built twice in different directories, temp folders and times; `dump-c`, `emit`, `ccompile`, the Linux images and `emit --nat` compared byte for byte (`COMPILER=1` also builds fid itself twice) | `FID=release/fid.exe scripts/verify/repro.sh` |
| VF13 | `scripts/verify/clean-bootstrap.sh`: `git archive HEAD` (or `--worktree`) into a new directory, Rust bootstrap from cargo, `scripts/bootstrap.sh` 3 stages, fixpoint; checks first that every imported module is in the tree, keeps `<out>/record.txt` | `scripts/verify/clean-bootstrap.sh` |
| VF14 | `scripts/sanitize.sh`: the suite through C under ASan + UBSan (output must match `fid run`); `SAN=thread`: the threaded programs under ThreadSanitizer; from Windows, `scripts/sanitize-wsl.sh` | `CC=clang scripts/sanitize.sh`, `SAN=thread CC=clang scripts/sanitize.sh` |
| VF15 | `scripts/fuzz/fuzz_parsers.py` + `tests/fuzz/parsers.fd`: json, regex, http, csv, toml, xml, url, uuid, tls (the TLS 1.3 record layer) on mutated input; any panic, crash or hang; long run: `scripts/fuzz/vf15_long_run.sh` | `python scripts/fuzz/fuzz_parsers.py -n 5000`; `FID=release/fid.exe bash scripts/fuzz/vf15_long_run.sh` |
| VF16 | `scripts/verify/soak.py` + `tests/verify/soak_service.fd`: a request handler run for `--duration` s; the memory slope over the second half must be flat. The socket soak: [soak-http.md](soak-http.md) | `python scripts/verify/soak.py --duration 86400` |
| VF17 | `scripts/verify/chaos.py` + `tests/verify/chaos.fd`: dropped/reset/half/silent servers, a reader that goes away, missing files and arguments, stack exhaustion; with `--linux` full disk, out of memory, clock jumps (`--clock`) and network partitions (`--partition`; `scripts/verify/chaos_linux.py`); open findings print OPEN | `python scripts/verify/chaos.py --linux` (`--strict`: open findings fail too) |
| VF18 | `scripts/verify/interleave.py` + `tests/verify/interleave.fd`: atomics, a mutex, a channel pipeline, parallel branches, green tasks, async fns, `select`; thousands of runs on random CPU sets with and without load; `--sched-random` adds the runtimes' seeded scheduler (`FIDES_SCHED_RANDOM`), `--seeds` replays, `--record` logs | `python scripts/verify/interleave.py -n 3000 --shards 4`; `bash tests/tooling/vf18-interleave-check.sh` |
| VF19 | [miscompile-log.md](miscompile-log.md) | — |

`scripts/verify/build-variant.sh <tree> <out.exe> [FILE:FROM=>TO ...]` builds
a compiler from a copy of a tree with edits (VF4, VF7, VF8 use it).
`scripts/verify/expect.py` checks `//>` (an output line), `//! panic`,
`//! error: words`, `//! exit: N`, `//@ backends:` and `//@ env:` in a test
file.

## Reliability of the own backend (track RL)

| RL | Tool | Run |
|----|------|-----|
| RL1 | `scripts/fuzz/gen_vs_c.py --backends all`: the VF2 programs on every backend this host runs (`run`, `ccompile`, `ccompile-O2`, `emit`, `nat`, `emit:<linux target>`, `ccompile:<linux target>` under qemu or WSL) against the C oracle | `python scripts/fuzz/gen_vs_c.py -n 100 --backends all` |
| RL2, RL22 | `scripts/suite-all.sh`: the suite on every lane the host can run; `AGREE=1` fails when lanes disagree; each run ends with `$OUT/report.md` (`scripts/verify/suite-all-report.py`). RL22's release run: `scripts/verify/rl22-release-run.sh` (then `scripts/verify/rl22-paths.py`: each C-path lane against its target's own-backend lanes; disagreements fixed or recorded in `scripts/verify/rl22-recorded.txt`) | `AGREE=1 bash scripts/suite-all.sh`; `FID=$FID bash scripts/verify/rl22-release-run.sh`; `bash tests/tooling/rl2-suite-report-check.sh`; `bash tests/tooling/rl22-paths-check.sh` |
| RL3 | `scripts/pass-matrix.sh <target>`: every switch of [kill-switches.md](kill-switches.md) off in turn, the opt-in mid-end on and each of its passes off, each e-graph family and each rule of rules.fd off; results compared test by test; `RESUME=1`; every native target and one report: `scripts/verify/rl3-matrix-all.sh` | `NATIVE=1 bash scripts/pass-matrix.sh x86_64-linux`; `bash tests/tooling/rl3-rules-off-check.sh` |
| RL4 | `scripts/miscompile-gate.sh`: every fixed entry of the log names a test file; `--run` it passes, `--before <old fid>` it fails without the fix (CI: `main.yml`, job `static-rust`) | `bash scripts/miscompile-gate.sh` |
| RL9 | `scripts/image-check.sh`: every image our writers make (ELF, PE, Mach-O, COFF) through the system's readers and `scripts/image-lint.py` ([backend-checks.md](backend-checks.md)) | `bash scripts/image-check.sh` |
| RL11 | `scripts/mutation-check.sh` (run-time backend mutants, `FID_NAT_MUTATE`) and `scripts/verify/variants.py mutate` (source-edit mutants) | `python scripts/verify/variants.py mutate --only rules-sub-zero-left` |
| RL12 | `scripts/nat-coverage.py`: line and branch coverage of the machine layer ([backend-checks.md](backend-checks.md)); `scripts/verify/coverage.py --modes ...,emit:aarch64-linux,nat --gen 50 --goal 90` | see their headers |
| RL13 | `scripts/verify/repro.sh` on the machine layer's images too; `MANIFEST=` and `--compare` across hosts; `HOSTSIM=1` (another stdlib path, user, zone, locale) and `PAR=4`; `scripts/verify/repro-hosts.sh`: Windows against Linux under WSL; `scripts/verify/bin-diff-locate.py` locates a difference | `MANIFEST=build/m.txt bash scripts/verify/repro.sh`; `bash scripts/verify/repro-hosts.sh`; `bash tests/tooling/rl13-repro-check.sh` |
| RL14 | `scripts/native-fixpoint.sh`: the compiler built by `fid emit`, stage 2 == stage 3; a drift located into `drift.txt`, `STAGE4=1` tells a settling drift from nondeterminism | `STAGE4=1 bash scripts/native-fixpoint.sh`; `bash scripts/native-fixpoint-check.sh` |
| RL15 | `COMPILER=1 scripts/sanitize.sh`: the compiler itself built with ASan/UBSan lowers and runs the tests; from Windows, `scripts/verify/sanitize-compiler-wsl.sh` | `COMPILER=1 CC=clang bash scripts/sanitize.sh`; `FID=$FID SELF=1 bash scripts/verify/sanitize-compiler-wsl.sh`; `bash tests/tooling/rl15-sanitize-compiler-check.sh` |
| RL19 | [kill-switches.md](kill-switches.md) + `scripts/switch-check.sh` (CI: `main.yml`, job `static-rust`) | `bash scripts/switch-check.sh` |
| RL21 | `scripts/fuzz/reduce.py`: `--bad/--good` (disagreement), `--fails <backend>` (same failure), `--cmd` (any command) | see its header |
| RL23 | [signal-safety.md](signal-safety.md) | — |
| A11, M7, L7E, pe 89 | `scripts/verify/selfhost-survey.sh` (tests/selfhost per backend); `SUITE=1 tests/checked_alloc/run.sh` (the suite with `--checked-alloc`; FAULT = a real memory bug); `tests/tooling/lint-unused-check.sh` + `scripts/verify/lint-scan-predict.py`; `bench/mixed.sh` (native against C -O0) | `FID=$FID bash scripts/verify/selfhost-survey.sh`; `FID=$FID SUITE=1 bash tests/checked_alloc/run.sh`; `FID=$FID bash tests/tooling/lint-unused-check.sh`; `FID=$FID bash bench/mixed.sh` |

## Schedules

| Workflow | When | What |
|---|---|---|
| `.github/workflows/verify-nightly.yml` | every night, and by hand | VF1 (`nightly.sh`, plain and `--rich`), VF2 (Clang and GCC against `run`, `ccompile`, `ccompile-O2`, `emit:x86_64-linux`), VF3 (`check` and `emit`), VF15; VF14 ASan + UBSan over the suite and ThreadSanitizer over the threaded programs; the 30-minute socket soak; every Linux-hostable gate of tests/nattools (`scripts/nattools-gates.sh`, skips in tests/nattools/linux-skips.txt). The seed is the date; findings are the run's artifact |
| `.github/workflows/verify-weekly.yml` | Saturdays, and by hand | VF13 clean-tree bootstrap with the fixpoint; VF7 mutants; VF4 every run-time switch and the ranges off; VF8 coverage; VF12 reproducibility (and a manifest to compare with a Windows one); VF18 3000 interleavings; the `own_model.py --size 5` run; the benchmark tables on Linux |
| `.github/workflows/main.yml`, jobs `static-rust` and `windows-core` | every push and pull request | VF10: a test per rule of the reference in `static-rust`; the conformance programs on run, ccompile, emit and nat in `windows-core` |
| `.github/workflows/clean-clone.yml` | on a v* tag, and by hand | a fresh checkout builds with `RELEASE=1 ./scripts/bootstrap.sh` alone on Ubuntu, Windows and macOS; `release-fresh.sh`, `fid version`, a smoke test |
| `.github/workflows/main.yml`, job `static-rust` | every push and pull request | `own_model.py --size 4 --self-test`, `miscompile-gate.sh`, `switch-check.sh`, the counts check (CN85), `ci-wiring-check.sh` and `cons-check.sh` (CN100) |

## What a user meets (release N, A10; competitive ST6, ST10)

| Script | Checks | Runs in |
|---|---|---|
| `scripts/ark-check.sh` | N1: `ark init`, `add --path`, `install`, `list`, then `fid run` and `fid ccompile` of an app using the pact, on a fresh directory and HOME | main.yml (Linux, Windows; `ark-check.sh` also on macOS) |
| `scripts/guide-check.py` (via `quickstart-check.sh`) | N2: docs/reference/quickstart.md followed step by step, its "Output:" blocks compared | main.yml (Linux, Windows) |
| `scripts/fmt-check.sh`, `scripts/fmt-comments.py` | N4: `fmt --check` on the tree; on formatted copies of tests: stable, comments kept, same `fid run` output | main.yml (Linux) |
| `scripts/lint-check.sh` | N5: `fid lint` on every stdlib module, against `scripts/lint-check.baseline` (below) | main.yml (Linux) |
| `tests/tooling/lint-style-check.sh` | L7E style lints: naming and import-order warnings, the Python predictor agreeing with fid, the examples clean | by hand |
| `scripts/projects-check.sh` | N11: the projects of tests/projects/ built, run, lint-clean | main.yml (Linux, Windows) |
| `scripts/install-layout-check.sh` | A10, N12: `fid version`, `run`, `ccompile`, `emit` from an installed layout, started from PATH | ci.yml; release.yml on the installed and unpacked builds |
| `scripts/release-fresh.sh` | A10: release/fid is the stamped release build of this source | release.yml (bootstrap.sh writes the stamp) |
| `scripts/crater.sh`, `scripts/crater/projects.txt`, `scripts/crater/baseline.txt` | ST6: every known project builds as it did with the last release | release.yml |
| `scripts/flake-repeat.sh` | A12: a test run many times beside busy processes, times against the harness limit | by hand |

`.github/workflows/release.yml` (tags, or by hand) builds with the 3-stage
bootstrap on Windows and Linux, installs, updates and uninstalls on the
clean runner, runs crater, and attaches `SHA256SUMS` and a provenance
attestation per file to a draft release (ST10).

### `fid lint` on the standard library (N5)

`scripts/lint-check.sh` lints every `stdlib/*.fd` module and compares the
result with `scripts/lint-check.baseline` (one `module|state|count` line per
module: `clean`, `warnings` with their count, or `unchecked` when the module
does not pass `fid check`). A module missing from the baseline must be
clean. The baseline (201 lines, recorded Nov 17) predates most of today's
stdlib modules: record them with `--save` once they lint clean. `fid lint`
resolves `use` imports (`compiler/compiler.fd` `lint_with_imports`;
`tests/tooling/lint-imports-check.sh`).

Warnings that remain and are not wrong in the modules: `unused import` on a
module used only through names that do not start with `<module>_` (or only
for a trait, `use db`); `unused function` on a function used only as a
value or in a global's initializer (the lint reads calls in function bodies
only); names that mirror C headers or are used stdlib-wide (`vec3`,
`SDLK_a`).

```bash
VERBOSE=1 bash scripts/lint-check.sh release/fid.exe   # every warning
bash scripts/lint-check.sh --save release/fid.exe      # record the state
```

## Past runs

The runs of record, kept as they were in
[docs/archive/verification/](../archive/verification/):

- Nov 16: [infra-runs-2026-11-16.md](../archive/verification/infra-runs-2026-11-16.md) (RL1 seeds 1–10: M12, M13).
- Nov 17: [vf2-v1-long-run](../archive/verification/vf2-v1-long-run-2026-11-17.md),
  [vf3-vf4](../archive/verification/vf3-vf4-2026-11-17.md),
  [vf5-vf7](../archive/verification/vf5-vf7-2026-11-17.md),
  [vf10-conformance](../archive/verification/vf10-conformance-2026-11-17.md) (CF1–CF31),
  [sanitizers](../archive/verification/sanitizers-2026-11-17.md),
  [rl9-rl25-checks](../archive/verification/rl9-rl25-checks-2026-11-17.md),
  [rl10-irfuzz](../archive/verification/rl10-irfuzz-2026-11-17.md),
  [ci4-native-suite](../archive/verification/ci4-native-suite-2026-11-17.md),
  [fides-os-boot](../archive/verification/fides-os-boot-2026-11-17.md).
- Nov 18: [rl1-gen-vs-c](../archive/verification/rl1-gen-vs-c-2026-11-18.md) (seeds 11–60: M7, V1c),
  [rl2-rl3](../archive/verification/rl2-rl3-2026-11-18.md),
  [rl13-rl14](../archive/verification/rl13-rl14-2026-11-18.md),
  [rl15-rl22](../archive/verification/rl15-rl22-2026-11-18.md),
  [vf12-vf13](../archive/verification/vf12-vf13-2026-11-18.md),
  [vf15-parsers](../archive/verification/vf15-parsers-2026-11-18.md),
  [vf17-chaos](../archive/verification/vf17-chaos-2026-11-18.md),
  [vf18-interleave](../archive/verification/vf18-interleave-2026-11-18.md),
  [a11-m7-lint-mixed](../archive/verification/a11-m7-lint-mixed-2026-11-18.md),
  [l7e-style-lints](../archive/verification/l7e-style-lints-2026-11-18.md),
  [st6-crater-baseline](../archive/verification/st6-crater-baseline-2026-11-18.md);
  [vf8-coverage](../archive/verification/vf8-coverage.md).
- VF1, Nov 17 (the stage 0 of Nov 16): 2,300 random programs (seeds
  20261117–20261266 alone, 1000000–1000999 plain and rich in batches of 50)
  on run, ccompile, emit and checked. They found M24 (`x = x;` and
  `promote`; seed 20261189 with `--rich`) and M25 (the checked allocator on a
  `Vec` past 512 elements), plus the interpreter's slowness on programs that
  make many Vecs (I1); everything else that differed was the machine (out of
  memory, a C compiler that could not start), which led to `--retries` and
  triage's "environment?" group. M24 and M25 are fixed. `test_gen_programs.py`
  pins seeds 1, 2, 3, 42 and 1000000 so these seeds stay valid.
- SL5, Nov 17: a connect by name tries every address the name has, IPv6
  included, on every backend (`--nat` Windows through `getaddrinfo`, imports
  75/76 of `ng_win_imports`); `tests/net/real_connect.fd` and
  `tests/bootstrap/test_runtime_connect_retry.fd` print their expected lines
  (each file's "Expected output").

# Testing Fides

How the compiler is tested: the suites, the scripts that run them and the
gates a change or a release must pass. Results of the latest runs are in
[status.md](status.md); test counts in [counts.md](counts.md).

## The suites

| Suite | What it holds | How a test states what it expects |
|---|---|---|
| `tests/bootstrap/` | The main suite: feature tests, bug regressions (`test_bg<N>_*`), expected-fail tests | Output and exit code compared with `fid run`; `// Expected output:` blocks; a file named `*_fail.fd` or with an `// expect-error` line must be rejected |
| `tests/conformance/` | One program per rule of [reference.md](reference.md) §1–§13 | `//! error:` = must be rejected with that message; `//>` lines; `_modules/` holds imported modules, `known-gaps.txt` the open gaps |
| `tests/selfhost/` | Programs that run parts of the self-hosted compiler | `verify-selfhost.sh` |
| `tests/leaks/` | Ownership gate (proposal 0004) | `<name>.expected` and "every block was freed" |
| `tests/nattools/` | Machine-layer checks (`*_check.sh`, `*_parity.sh`, `*_time.sh`) | Each script's own `ok`/`FAIL` lines |
| `tests/tooling/`, `tests/tools/<tool>/check.sh` | Command checks (crash reports, LSP, caches, repl, docs, serve); each `tools/*.fd` port against its original | Each script |
| `tests/projects/`, `tests/verify/` | Whole-program fixtures; bug reproductions, soak and interleave runs, translation-validation pairs | |
| Others | `tests/checked_alloc`, `tests/wasm`, `tests/uefi`, `tests/fuzz`, `tests/ark`, `tests/book`, … | A runner script beside the tests |

Every test's stdout must be the same on every run: a test with random values
prints properties of them, a benchmark prints its timings to stderr. Tests
that link a library Fides does not ship (`test_sqlite`) run only with
`FIDES_TEST_EXTERNAL=1`.

## Running tests

```bash
# One file's tests (test_*, @test, bench_* functions)
fid test tests/bootstrap/test_hashmap.fd
fid test tests/bootstrap/test_hashmap.fd --filter insert --jobs 4

# The bootstrap suite with fid itself
fid test

# Conformance (and any test files) on every backend
python scripts/verify/expect.py --fid release/fid.exe -j 3 tests/conformance

# The suite through the Rust harness, with fid as the compiler under test
cargo build --release
./target/release/fidesc test --compiler release/fid.exe     # run, ccompile, emit vs the interpreter
./target/release/fidesc test --fail                         # expected-fail tests only
./verify.sh            # build fidesc, run its suite, compare with tests/bootstrap/baseline/
./verify.sh --save     # after an intended change: save the new baseline
./verify-selfhost.sh   # tests/selfhost/ on three backends

# Every lane this host can run (C path and own backend), compared test by test
AGREE=1 FID=release/fid.exe JOBS=4 bash scripts/suite-all.sh
NATIVE=1 FID=release/fid.exe JOBS=4 bash scripts/cross-test.sh aarch64-linux   # one lane

# Ownership and memory
bash scripts/leak-check.sh release/fid.exe          # tests/leaks
bash tests/checked_alloc/run.sh                      # emit --checked-alloc
```

The reference for a lane is `fid run` of `FID`: use a C-built `fid`, since a
natively built one runs interpreted tasks to completion and every
task-order test then fails.

`fidesc test` gives each compiled test 30 s. Tests listed in
`scripts/long-tests.txt` run the whole self-hosted compiler inside
themselves; `verify.sh` reruns a C or PE failure of one of them with
`scripts/long-tests.sh` (300 s, `LIMIT=`) and counts it only if that fails
too. A new test of that kind goes into `scripts/long-tests.txt`.

## Gates and checks

| Script | Checks |
|---|---|
| `scripts/tier1.sh`, `scripts/tier2.sh` | The whole suite on a tier-1 / tier-2 platform: every lane, every expected-fail test rejected, every built binary of the right target ([platforms.md](platforms.md)) |
| `scripts/suite-all.sh` (`AGREE=1`) | C path and own backend agree on every test (the release rule) |
| `scripts/nat-gate.sh` (`ALL=1`) | The own backend on the whole suite with the verifiers on (x86-64, AArch64, RISC-V Linux under qemu-user) |
| `scripts/nattools-gates.sh` | Every `tests/nattools` gate |
| `scripts/pass-matrix.sh` | Each optimization pass off: the same results |
| `scripts/miscompile-gate.sh` | Every fixed miscompile in docs/verification/miscompile-log.md names a test that exists (`--run`: and it passes) |
| `scripts/rules-smt.sh` | The rewrite rules proved by z3 |
| `scripts/enc-oracle.py` | The encoders against clang's assembler |
| `scripts/compile-gate.sh` | Compile time per stage against the base commit |
| `scripts/sanitize.sh` | The tests through C under ASan/UBSan (clang) |
| `scripts/fuzz/nightly.sh` | Program generators against C, front-end and parser fuzzing |
| `scripts/crater.sh` | Every known Fides project still builds |
| `scripts/tooling-check.sh`, `scripts/tl-check.sh` | `explain --stages`, `--remarks`, `--time`, `serve`; `fuzz`, did-you-mean, `fix`, the LSP's hints and code actions |
| `scripts/diag-coverage.py` | Every diagnostic has a test, a Fix line and a code |
| `scripts/reference-check.sh` | Every rule of reference.md §1–§13 names functions and error codes that exist and has its conformance test |
| `scripts/feature-tables.py --check --report` | positioning.md's comparison tables match docs/reference/features.json, and every positive Fides claim names evidence |
| `scripts/builtin-coverage.py` | Every runtime builtin of `fid run` is implemented or loudly refused; new silent/unhandled builtins fail against scripts/builtin-silent-baseline.txt |

`FID_VERIFY=1` turns on the IR verifier and the register-allocation checker
for any native build.

## In CI

- **Every push** (`main.yml` after the Dec 5 consolidation): the suite on
  the tier-1 and tier-2 platforms, the own-backend gate on Linux, the z3
  rules, and the static tree gates (counts, reference, feature-table and
  builtin-coverage consistency); `bench.yml` runs the compile-time gate and
  the benchmark check.
- **Nightly** (`verify-nightly.yml`): fuzzing, sanitizers, an HTTP soak,
  the nattools gates.
- **Weekly** (`verify-weekly.yml`): a clean bootstrap from `git archive`,
  the suite with `fid` as the compiler, the whole-compiler tests under load.
- **Release** (`release.yml`): [releasing.md](releasing.md).

## Adding a test

Put `test_<feature>.fd` in `tests/bootstrap/` (a must-fail test:
`test_<feature>_fail.fd`), a rule's test in `tests/conformance/` named after
its section and rule (`s<N>_<M>_<name>.fd`, which `scripts/reference-check.sh` looks for). A fixed bug gets a regression test
that fails without the fix. After `./verify.sh` shows only the intended
change, save the baseline with `./verify.sh --save`.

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
| `scripts/fuzz/nightly.sh` | Program generators against C, front-end and parser fuzzing. Two campaigns have their own drivers: `scripts/fuzz/cn20_release.py` (the strict 24-hour release campaign) and `scripts/fuzz/end_om92_c_fuzz.py` (whole versus optimized C, each difference attributed to a pass with `FID_IROPT_OFF`) |
| `scripts/cons-check.sh` | CN100: one OK/OPEN line per consistency indicator (tools, CI runs, benchmark comparisons, suite results); a missing input is OPEN, never skipped ([cons-check.md](../verification/cons-check.md)) |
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
- **Release** (`release.yml`): [releases.md](releases.md).

## Adding a test

Put `test_<feature>.fd` in `tests/bootstrap/` (a must-fail test:
`test_<feature>_fail.fd`), a rule's test in `tests/conformance/` named after
its section and rule (`s<N>_<M>_<name>.fd`, which `scripts/reference-check.sh` looks for). A fixed bug gets a regression test
that fails without the fix. After `./verify.sh` shows only the intended
change, save the baseline with `./verify.sh --save`.

## Testing without mocks: files, the clock and the network

A test replaces the file system, the clock or the network for the code it
tests, and that code does not change: no interface to inject, no mocking
framework. `stdlib/world.fd` holds the fakes, and the standard library's
effectful functions ask it first.

| Effect the code has | What it touches | Fake | Functions that use the fake |
|---|---|---|---|
| `IO` | files | `world_fake_files()`, `world_file_put` | fs: `fs_read_text`, `fs_read_lines`, `fs_read_bytes`, `fs_write_text`, `fs_write_bytes`, `fs_append_text`, `fs_exists`, `fs_is_file`, `fs_file_size`, `fs_delete`; io: `Reader::open`, `Writer::create`, `Writer::append` |
| `IO` | the clock | `world_fake_clock(ms)`, `world_clock_advance`, `world_clock_auto_step` | time: `clock_now_ms/us/ns`, `clock_elapsed_*`; datetime: `dt_now` |
| `Net` | HTTP | `world_fake_network(handler)`, `world_no_network()` | every http_client request (`http_get`, `http_post`, ...) |

A function whose effects (reference §9.1) have neither `IO` nor `Net`
touches none of these, so there is nothing to fake for it.

```fides
use fs;
use world;

fn count_lines(path: str) -> i64 {          // the code under test
    return fs_read_lines(path).len();
}

@hermetic
fn test_count() {
    world_hermetic();                         // every fake on, all empty
    world_file_put("in.txt", "a\nb\n");
    assert(count_lines("in.txt") == 3);
    assert(world_file_reads() == 1);
}
```

### What a test can check

- Files: `world_file_text(path)`, `world_file_list()`, `world_file_reads()`,
  `world_file_writes()`.
- The clock: `world_clock_read_count()`, `world_clock_peek()`. With
  `world_clock_auto_step(ms)` every reading moves the clock, so code that
  waits for time to pass sees it pass, without sleeping.
- The network: the handler gets the raw request (`world_req_method`,
  `world_req_path`, `world_req_header`, `world_req_body`) and returns a raw
  response (`world_http_response(status, body)`; `""` is a failed
  connection). `world_net_count()`, `world_net_host(i)` and
  `world_net_request(i)` list what was sent; `world_no_network()` refuses
  everything and still records each attempt.

`world_real_files()`, `world_real_clock()`, `world_real_network()` and
`world_real()` turn the fakes off again.

### `@hermetic`: checked at compile time

A function marked `@hermetic` (a test) may reach files, the clock and the
network only through functions that consult `stdlib/world`
(`compiler/typechecker.fd`, `TypeChecker_verify_hermetic`). The checker
follows its calls, including the method calls it resolved, and enters only
callees whose inferred effects have `IO` or `Net`. A direct runtime call
on the way is an error that names the call path:

```
Hermetic error: 'test_load' is @hermetic but reaches files directly:
'read_file' calls 'p_file_read' (effect IO), on the path
test_load -> load_config -> read_file.
```

Such a call is `p_file_*`, `p_dir_*`, `p_mkdir`/`p_remove`/`p_rename`,
`p_clock_*`/`p_time_now`, `p_socket_*`/`p_net_*`/`p_tcp_*`/`p_udp_*`/
`p_dns_*`, or `p_http_*` other than the build and parse helpers. Core's
`read_file` is one of them; `fs_read_text` is the faked one.

Directories (`fs_list_dir`, `fs_mkdir`, `fs_mkdir_all`, `fs_rename`,
`fs_rmdir`, ...), fs's `File` handles and stdlib/net's raw sockets
(`world_fake_sockets`, `world_no_sockets`, `world_real_sockets`) consult
the fakes too, so a `@hermetic` test may reach them. A function passed as
a value (a callback) is not followed by the check.

Tests: `test_world_files`, `test_world_clock`, `test_world_net` (one per
effect), `test_world_dirs`, `test_world_sockets`, `test_world_fakes` (all
three together), `test_world_hermetic`, `test_world_hermetic_sockets`,
and the rejected `test_world_hermetic_fail`,
`test_world_hermetic_clock_fail`, `test_world_hermetic_net_fail`.

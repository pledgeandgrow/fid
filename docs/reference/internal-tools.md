# Internal tools

The project's own tools, what each is written in, and which have a Fides
port in `tools/`. Rule (roadmap AD4): every internal tool that can be in
Fides is. A tool stays in another language when it is someone else's (NSIS,
QEMU, Node's WASI host, z3, Cargo, GitHub Actions) or must work when no
`fid` does (the bootstrap).

Everything built into `fid` is Fides already: lint, fmt, explain, audit,
qualify, test-rules, split-c, lsp, doc, veil, ark ([tool.md](tool.md)).

## The ports

Each port takes its original's command line, environment and output, and is
compared with it by `tests/tools/<name>/check.sh` (both run with the same
arguments; output, exit status and written files compared, times and
temporary names masked). The originals are kept. Build a port with
`CC="zig cc" fid ccompile tools/<name>.fd -o <name>` and run it from the
repository root.

| Port (`tools/`) | Original | Notes |
|---|---|---|
| `release_notes.fd` | `scripts/release-notes.py` | |
| `release_checksums.fd` | `scripts/release-checksums.sh` | SHA-256 from `stdlib/crypto.fd`; adds `--out FILE` |
| `doctest.fd` | `scripts/doctest.py` | Also `fid doctest` |
| `check_stdlib.fd` | `scripts/check-stdlib.sh` | Builds `JOBS` modules at once |
| `gen_brotli_dict.fd` | `scripts/gen-brotli-dict.py` | |
| `macho_check.fd` | `scripts/macho-check.py` | |
| `compile_gate.fd` | `scripts/compile-gate.sh`, `bench/compile-check.sh` (`--bench`) | |
| `stale_cache_test.fd` | `scripts/stale-cache-test.sh` | |
| `leak_check.fd` | `scripts/leak-check.sh` | |
| `nat_gate.fd`, `pass_matrix.fd`, `me_measure.fd` | `scripts/nat-gate.sh`, `pass-matrix.sh`, `me-measure.sh` | Still run `scripts/cross-test.sh`, `rules-smt.sh`, `switch-check.sh` |
| `rules_smt.fd` | `scripts/rules-smt.sh` | z3 stays external |
| `enc_oracle.fd` | `scripts/enc-oracle.py` | clang's assembler stays external; the script's `--pe` mode (pe_ir encoders) is not ported |
| `cross_test.fd` | `scripts/cross-test.sh` | zig cc, qemu-user, Node, wine, WSL stay external |
| `wasm_test.fd` | `scripts/wasm-test.sh` | Node stays (`scripts/wasm-run.mjs`) |
| `bare_qemu_test.fd` | `scripts/bare-qemu-test.sh` | Booting not compared where QEMU is missing |
| `sanitize.fd` | `scripts/sanitize.sh` | The sanitizer runtimes stay external |
| `target_test_lib.fd` | | Shared by the four target runners: children with a time limit (status 124), a pool of `JOBS` |
| `fuzz_gen.fd` (+ `fuzz_programs.fd`), `fuzz_vs_c.fd` | `scripts/fuzz/gen_programs.py`, `gen_vs_c.py` | The same programs for a seed (`py_random.fd` is CPython's MT19937); `--gen` not ported |
| `fuzz_frontend.fd`, `fuzz_parsers.fd` | `scripts/fuzz/fuzz_frontend.py`, `fuzz_parsers.py` | `--cov-fid` not compared |
| `reduce.fd` | `scripts/fuzz/reduce.py` | `fid reduce` is the compiler's own reducer with its own command line |
| `fuzz_triage.fd` | `scripts/fuzz/triage.py` | Its Dec 4 update is not yet compared again (`tests/tools/fuzz_nightly/check.sh`) |
| `fuzz_nightly.fd` | `scripts/fuzz/nightly.sh` | Runs the Fides generator and triage |
| `fuzz_lib.fd`, `py_random.fd` | | Shared by the fuzz ports: Python's `subprocess` and `random` semantics |
| `expect.fd` | `scripts/verify/expect.py` | |
| `variants.fd` | `scripts/verify/variants.py` | `--gen` not ported |
| `coverage.fd`, `cov_instrument.fd` | `scripts/verify/coverage.py`, `cov_instrument.py` | `--gen` not ported |
| `chaos.fd`, `soak.fd`, `interleave.fd` | `scripts/verify/chaos.py`, `soak.py`, `interleave.py` | Checked on Windows only; their `@cfg(unix)` parts are not compiled there |

Common differences from the originals, none reached by the checks: children
start without a shell, so bash's own crash messages are not printed; a
program killed by a signal is `exit 128+n` (Python: `-n`); output is
`\n`-terminated where Python on Windows writes `\r\n`; text is decoded as
UTF-8 and `\d`, `\s` know ASCII and the common Unicode spaces; a bad option
is a one-line error with exit 2 instead of argparse's usage text.

The ports that need what the standard library lacks (sockets, process
memory, CPU affinity, local time, `getcwd`: chaos, soak, interleave,
me_measure, expect, stale_cache_test, variants, coverage) use `extern "C"`
blocks and are built with `fid ccompile`; `fid run` cannot run them.

## Tools written in Fides from the start

| Tool | What it is |
|---|---|
| `ark.fd`, `scribe.fd`, `veil.fd` | Entry points of `compiler/{ark,scribe,veil}.fd`. The installer builds `ark.exe`, `scribe.exe` and `veil.exe` from them with the shipped `fid.exe`; `tests/tooling/tools-selfbuild-check.sh` compares scribe and veil with the frozen Rust tools |
| `site.fd` | The project website ([website.md](../website.md)); it serves this page |
| `cas.fd` | Remote `.fidcache` server: artifacts keyed by content over HTTP |
| `c2fd.fd` | C to Fides translator, best effort ([c2fd.md](c2fd.md)) |
| `apk.fd`, `app_bundle.fd`, `xcframework.fd` | Android APKs (signed), macOS/iOS app bundles and `.ipa`, XCFrameworks, with no platform SDK |
| `onnx2fd.fd`, `audit_model.fd`, `sign_model.fd` | ONNX models to Fides source; model audit (`fid audit --model`); model signing (`tests/tools/sign_model`) |
| `jupyter_kernel.fd` | A Jupyter kernel speaking ZMTP 3.0 itself |

## Not ported

| Tool | Why |
|---|---|
| `scripts/bootstrap.sh`, `scripts/build-selfhost.sh`, `scripts/build-units.sh` | Must work when no `fid` works |
| `scripts/verify/clean-bootstrap.sh`, `build-variant.sh`, `repro.sh` | Each run is a whole bootstrap; could be ported, not compared yet |
| `verify.sh`, `verify-selfhost.sh`, `tests/harness.rs` (`fidesc test`) | Drive Cargo and the Rust harness; `fid test` already runs the suite itself |
| `bench/run.sh`, `bench/check.sh` | Output is timings and a run builds Rust, Zig, C++ and Go too: a port could only be compared on the table's shape |
| `scripts/bare-run.c` | The Linux harness that maps and jumps into a bare binary |
| `scripts/wasm-run.mjs` | It is the WASI host: it must be Node |
| `installer/build-installer.sh`, `.github/workflows/*.yml` | Drive NSIS and GitHub Actions |

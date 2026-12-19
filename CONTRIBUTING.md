# Contributing to Fid

Fid is a self-hosted systems language: its compiler (the `fid` command) is
written in Fid (`compiler/*.fd`) and compiles itself. This page says where
things are and what a change needs; the build and test commands, with
their memory and timing caveats, are in [AGENTS.md](AGENTS.md).

- Questions and ideas: [Discussions](https://github.com/pledgeandgrow/fid/discussions)
- Bugs: [issues](https://github.com/pledgeandgrow/fid/issues/new/choose)
- Security problems: privately, see [SECURITY.md](SECURITY.md)
- Behaviour: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)

## Where things are

| Path | What |
|------|------|
| `compiler/*.fd` | **The compiler.** Every language or compiler change goes here. Module map: [INDEX.md](INDEX.md); pipeline: [architecture.md](docs/reference/architecture.md) |
| `stdlib/*.fd` | Standard library; `stdlib/core.fd` is imported into every program |
| `stdlib/pe_runtime/`, `stdlib/linux_runtime/` | Runtimes of the native Windows and Linux back ends |
| `src/*.rs` | The frozen Rust compiler `fidesc`: it runs the test harness and supports the experimental cold-bootstrap proof. Normal builds use pinned stage 0. Don't add features here |
| `tests/bootstrap/` | Test programs (`test_<name>.fd`; `*_fail.fd` must be rejected) |
| `docs/reference/reference.md` | The language, rule by rule: what `fid` accepts |

## Build and test

You need a C compiler (`zig cc` is the tested one; gcc, clang or tcc also
work), Git Bash on Windows, and Rust only for a cold start or the test
harness. In short:

```bash
./scripts/build-selfhost.sh                    # one stage: release/fid-dev(.exe)
RELEASE=1 CC="zig cc" ./scripts/bootstrap.sh   # 3 stages + fixpoint: release/fid(.exe)
```

Both prefer the pinned self-hosted stage 0 (`release/stage0/`, fetched by
`scripts/stage0-fetch.sh`). The release bootstrap never falls back to
`fidesc`; the one-stage development script still has a last-resort `fidesc`
path for bootstrap work, but that is not the supported normal build. A
one-stage build is enough while you work; run the 3-stage bootstrap, which
checks that the compiler reproduces itself byte for byte, before a change
to lowering, the C generator or the core library lands. Compiler builds take
a lot of memory: run one at a time. The full command list (back ends, suites, gates)
is in [AGENTS.md](AGENTS.md#build-and-test).

A change is checked when the programs it affects give the same output on
every back end it touches (`fid run`, `fid ccompile`, `fid emit`), and a
change to ownership or the runtimes passes `bash scripts/leak-check.sh`.
Add a test for every fix and feature: `tests/bootstrap/test_<feature>.fd`,
or `_fail.fd` for a program the compiler must reject (its first line is
`// expect-error: <message>`). Put test outputs under `tests/` or the
system temp directory, never in the repository root.

For a documentation change, run `python3 scripts/docs-check.py`. It checks
that tracked Markdown is UTF-8 and that local file and anchor links resolve;
code examples are ignored. Keep dated benchmark and CI claims dated, and use
[counts.md](docs/reference/counts.md) instead of copying generated counts.

A miscompile (the compiler accepts a program and its output is wrong) is
fixed only with a test that fails without the fix. Add its row to
[docs/verification/miscompile-log.md](docs/verification/miscompile-log.md)
and show both halves:

```bash
bash scripts/miscompile-gate.sh --fid release/fid-dev --run --only M<n>
bash scripts/miscompile-gate.sh --only M<n> --before <fid built without the fix>
```

## Rules for the working tree

- Never `git stash`, `git reset --hard`, `git checkout -- <file>` or
  `git clean` on a tree with uncommitted changes; compare with `git diff`
  or `git show HEAD:<path>`.
- Never force-push or rewrite `main`'s history.
- Don't commit build output (`release/`, `target/`, `build/`, generated
  `.c`, `.exe`).

## Style

- Plain, short comments that say why. Gate a risky new behaviour behind a
  `const NAME: bool` switch or an environment variable so it can be turned
  off and compared.
- One fix, one test per change.
- Language changes start as a proposal: copy
  [docs/proposals/0000-template.md](docs/proposals/0000-template.md).

## Sending a change

Open a pull request against `main`; the PR template lists the checks. Say
in the PR what you ran locally.

By contributing you agree that your work is licensed under the project's
MIT license ([LICENSE](LICENSE)).

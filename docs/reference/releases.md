# Stability, releases and language changes

> Merged Dec 20 2026 from stability.md and releasing.md:
> the promise and the procedure on one page.

The promise Fides makes to the people who use it, and the rules the project
follows to keep it (roadmap items ST1–ST10).

## The stability promise

From 1.0 on, a program that compiles with a 1.x release compiles with every
later 1.x release and means the same thing. "Means the same thing" covers
output, the exit status, which programs are rejected, and every guarantee the
language reference documents (memory safety, effects, capabilities, safety
annotations).

Three kinds of change are allowed inside 1.x, and each is named in the release
notes:

- **Soundness fixes.** A program the compiler accepted that breaks a documented
  guarantee may be rejected. The release notes show the program and the fix.
- **Bug fixes that change wrong output into right output.** If a backend
  disagreed with the interpreter or the reference, it is brought in line.
- **New warnings.** A warning never stops a build unless the project asked for
  that.

What is not covered: the internals of the compiler and the runtime (`p_*`
builtins, generated C, object file layout), the exact text of error messages,
the speed of a program, and anything marked experimental in the reference.

There is no nightly track. A feature under development ships behind a named
switch (a `FID_*` environment variable);
it either graduates into the language — after which the flag is removed and
the feature is covered by the promise above — or it is removed. Nothing stays
flag-only across a stable release.

## Versions

Releases follow semantic versioning: `1.x.y` where `y` changes for fixes only,
`x` for additions that keep the promise above, and the major number only with a
new edition.

## Editions

A change that would break 1.x code goes into an edition (item ST3). A file
states its edition; the compiler accepts every edition it knows, and code of
different editions links together. An edition changes syntax or defaults,
never the meaning of compiled code across a module boundary.

A file states its edition with `#[edition(2026)]` at the top level. A file that
states none is in the default edition: `fid ... --edition=N`, else the
`edition` of the project's `ark.toml` `[package]`, else 2026. An edition the
compiler does not know is an error. `fid` knows:

- **2026**: the 1.x language.
- **2027**: the next edition, a preview (what it changes may still grow before
  it is stable). A call of a `@deprecated` function is an error instead of a
  warning. `yield` is no keyword: it is an ordinary name (in 2026 it is
  reserved in expression position, where a use is an error that says what to
  write; declaration and field names follow the general word-keyword rule;
  CN68).

## The two compilers

`fid` (the compiler written in Fides, `compiler/*.fd`) is the compiler that
ships and defines the language ([reference.md](reference.md)). The Rust
compiler (`src/*.rs`, `fidesc`) is frozen (item ST1):

- New language and library features land in `compiler/*.fd` only.
- `fid` is built from a pinned earlier build of itself, as Go and Rust are:
  `release/stage0/fid.exe`, checked against `scripts/stage0.sha256`.
  `RELEASE=1 ./scripts/bootstrap.sh` builds three stages through C and
  `NATIVE=1` through `fid emit`; both check that stages 2 and 3 are
  byte-identical. `PIN=1` then makes the checked compiler the next stage 0.
- The source of `fid` may use a new feature only after a stage 0 that knows
  it has been pinned: the compiler learns a change first, its own source
  uses it after the next pin.
- `src/*.rs` keeps the test harness (`fidesc test --compiler <fid>` runs the
  suite on any `fid`). It is not a supported normal build path: `bootstrap.sh`
  stops when no stage 0 is pinned rather than falling back (CN7, Dec 5).
  `scripts/cold-bootstrap.sh` is a separate experimental Windows x64 proof
  that reaches stage 2, not a practical or portable build. `fidesc` gets no
  new features and checks less than `fid` (see
  [language-guide.md](language-guide.md#where-fid-and-fidesc-differ)).

`fid version` prints the release version on a release build and
`<base>+dev` on a dev build (compiler/build_info.fd). Releases before 1.0
are tagged `v0.8.x-unstable`; the stability promise starts with 1.0.

## Releases

- **Cadence** (ST4): a release every six weeks, on a date fixed in advance,
  with whatever is ready. A feature that misses the date waits for the next one.
- **Long-term support** (ST5): every fourth release is an LTS release and gets
  security fixes for a year, and fixes for wrong code the reference forbids.
- **Before each release** (ST6): every known public Fides project is built with
  the release candidate, and a regression blocks the release.
- **Release notes** (ST9) list every change that can affect a working program
  under a **Breaking** heading, even when the promise above allows it: the old
  behaviour, the new one, and what to do.
- **Downloads** (ST10) come with `SHA256SUMS` and a signed build provenance
  attestation for each archive, checked with
  `gh attestation verify <archive> --repo pledgeandgrow/fid`.

## Cutting a release

The steps to cut a release, in order. Each names the script that does it.
Outside this repository they need only NSIS (the installer), a C compiler
(`zig cc`) and, for signing, a code-signing certificate. Run the builds one at
a time on a quiet machine: parallel builds slow each other down by 10x or
more.

### 1. Build and check the compiler

```bash
RELEASE=1 CC="zig cc" ./scripts/bootstrap.sh       # 3 stages, fixpoint checked
scripts/verify/clean-bootstrap.sh                  # the same from a clean `git archive HEAD`
FID=release/fid.exe scripts/verify/repro.sh        # same input, same bytes
bash scripts/leak-check.sh                         # tests/leaks: every block freed
```

Stage 0 is the pinned self-hosted compiler `release/stage0/fid.exe`, checked
against `scripts/stage0.sha256` (`scripts/stage0-fetch.sh` fetches it again
when it does not match); `STAGE0=<exe>` overrides it. A cold start from
`fidesc` does not reach stage 3 on the current tree (known-bugs 2g.79). After
a fixpoint, `PIN=1` makes the last stage the next stage 0.

The fixpoint (stage 2 C == stage 3 C) and the clean bootstrap show that the
shipped `fid.exe` is built from the tagged source and nothing else.

### 2. Run the tests

```bash
./target/release/fidesc test --compiler release/fid.exe
AGREE=1 FID=release/fid.exe JOBS=4 bash scripts/suite-all.sh   # every lane; C and our backend agree
bash scripts/miscompile-gate.sh --run                          # every fixed miscompile's test passes
bash scripts/release-fresh.sh release/fid.exe                  # the stamped build of this source
CC="zig cc" bash scripts/crater.sh release/fid.exe             # every known project still builds
bash scripts/install-layout-check.sh release/fid.exe           # run / ccompile / emit from an installed layout
bash scripts/release-gate.sh <version> --fid release/fid.exe   # version line, no placeholder tokens
```

A release ships only when the two independent paths agree on the suite:
`scripts/suite-all.sh` runs it through the C path and through our own backend
on every target the host can run, and with `AGREE=1` fails when a test passes
on one lane and fails, or does not build, on another
(`scripts/verify/rl22-release-run.sh` records such a run). How the suites and
gates work: [testing.md](testing.md). Record the results in
[status.md](status.md).

After a release, save its crater results as the next baseline:
`scripts/crater.sh --save release/fid.exe`.

### 3. Build, sign and checksum the installer

```bash
FIDES_VERSION=1.0.1 ./installer/build-installer.sh   # default: the version in installer/fides.nsi
```

- **The compiler it ships** is checked first: `scripts/release-fresh.sh
  release/fid.exe` must say it is the stamped release build of this source.
  A missing, unstamped or stale `fid.exe` is rebuilt with `RELEASE=1
  scripts/bootstrap.sh` and checked again; the installer is refused if the
  rebuild fails. `FIDES_NO_REBUILD=1` refuses instead of rebuilding.
- **The companion tools** `ark.exe`, `scribe.exe` and `veil.exe` are built
  by that `fid.exe` from `tools/<tool>.fd` through C (`CC`, default `zig
  cc`), so they always match it. `FIDES_RUST_TOOLS=1` ships the frozen Rust
  builds from `target/release` instead. `fidesc.exe` is the Rust compiler.
- **The version** comes from `FIDES_VERSION` (default: `!define VERSION` in
  `installer/fides.nsi`) and is passed to NSIS, so the two cannot disagree.
- **Signing:** with `FIDES_SIGN_PFX=<certificate.pfx>` and `FIDES_SIGN_PASS`
  set, the installer is signed with Authenticode (`signtool` on Windows,
  `osslsigncode` elsewhere; timestamp server `FIDES_SIGN_TS`, default
  DigiCert). An unsigned installer works, but SmartScreen warns every user.
  Never commit the certificate or its password.
- **Checksums:** the script ends with `scripts/release-checksums.sh`, which
  writes `SHA256SUMS.txt` (installer and shipped binaries) at the repository
  root; `scripts/release-checksums.sh <files>` for other files.

### 4. Publish

1. Update `docs/reference/changelog.md` (its first `## ` section is the
   release notes `scripts/release-notes.py` prints), the version in
   `Cargo.toml` (what `fidesc` reports) and `fid_version_base` in
   `compiler/build_info.fd`. A dev build of `fid` prints that version with
   `+dev`; a release build prints the version `scripts/build-info.sh` writes
   from `FIDES_VERSION`, a `VERSION` file or the tag.
2. Tag the commit and push the tag: `git tag -a v1.0.1 -m "Fides 1.0.1"`.
3. The tag runs `.github/workflows/release.yml` on GitHub's runners:
   - `windows`, `linux`, `macos`: the 3-stage release bootstrap,
     `release-fresh.sh`, `release-gate.sh`; on Windows x64 the installer,
     installed over the previous release, checked from the installed layout
     (`install-layout-check.sh --installed`) and uninstalled; on Linux x64 and
     ARM64 and macOS x64 and ARM64, the `fid-<target>.tar.gz` archive checked
     the same way. Linux x64 also generates the standard library's
     documentation (`scripts/stdlib-docs.sh --zip` →
     `build/fides-stdlib-docs.zip`);
   - `crater`: every known project built with the new `fid`, against the
     last release's results;
   - `publish`: after every package job succeeds, `SHA256SUMS` of every file
     and a Sigstore build-provenance attestation per file, attached to a
     public **prerelease** of the tag with the changelog's first section as
     its notes. Manual workflow runs upload the files without publishing.
4. Check the published release and its workflow. The notes say how the binary
   was checked: fixpoint, clean bootstrap, reproducible build and suite
   results where those records exist. The standard library's pages are not
   tracked: the zip attached to the release is where they are published.

Users check a download with `sha256sum -c SHA256SUMS --ignore-missing`
(Linux, Git Bash) or `Get-FileHash <file> -Algorithm SHA256` (PowerShell),
and its provenance with `gh attestation verify <file> --repo
pledgeandgrow/fid`.

### Security fixes

A fix for a privately reported vulnerability (SECURITY.md) is developed in a
GitHub security advisory's private fork, released as a patch version with the
steps above, and the advisory is published with the release.

### Downloads

`scripts/install.sh` (Linux and macOS) and `scripts/install.ps1`
(Windows) download a release, check it against `SHA256SUMS` and put `fid`
on `PATH`; `FID_VERSION` and `FID_INSTALL_DIR` choose the release and the
directory. The README gives them as one-line installers. Package manifests
for winget, scoop, Homebrew, the AUR and Chocolatey live in `packaging/`
and are not published yet ([packaging/README.md](../../packaging/README.md)).

## Changing the language

A change to the language, to the meaning of a program, or to a public stdlib
API follows this process (ST7):

1. **Proposal.** A file `docs/proposals/NNNN-short-name.md`, in a pull request:
   the problem, the change, examples, what it breaks, the alternatives
   considered, and how `fid` will implement it.
2. **Discussion** on the pull request, for at least two weeks.
3. **Decision** by the maintainers, written into the proposal: accepted,
   rejected, or postponed, with the reasons.
4. **Implementation** behind a flag first when it can break code; the flag goes
   away in the release that ships it, with release notes.

A bug fix, a new stdlib function, or a new warning needs no proposal.

## Security

`SECURITY.md` says how to report a vulnerability, how fast the project
answers, which versions get fixes, and how disclosure works. Fixed
vulnerabilities are published as GitHub security advisories (ST8).

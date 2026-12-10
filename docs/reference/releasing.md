# Releasing Fides

The steps to cut a release, in order. Each names the script that does it.
Outside this repository they need only NSIS (the installer), a C compiler
(`zig cc`) and, for signing, a code-signing certificate. Run the builds one at
a time on a quiet machine: parallel builds slow each other down by 10x or
more.

## 1. Build and check the compiler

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

## 2. Run the tests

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

## 3. Build, sign and checksum the installer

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

## 4. Publish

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

## Security fixes

A fix for a privately reported vulnerability (SECURITY.md) is developed in a
GitHub security advisory's private fork, released as a patch version with the
steps above, and the advisory is published with the release.

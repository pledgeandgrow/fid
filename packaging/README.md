# Packaging drafts

Manifests for publishing Fid through package managers. None of these are
submitted yet — each file is a starting point that needs its checksums and,
for source builds, a review pass.

| Manager | File | Package type | Notes |
|---|---|---|---|
| winget | `winget/Fid.yaml` | installer | Runs `Fid-Setup-*.exe /S`; submit to `microsoft/winget-pkgs` |
| scoop | `scoop/Fid.json` | installer | Silent NSIS install into the bucket; submit to ` ScoopInstaller/Extras` or a `fid` bucket |
| Homebrew | `homebrew/fid.rb` | binary (macOS) | Wraps `fid-*-macos.tar.gz`; needs a tap repo (`pledgeandgrow/homebrew-fid`) |
| AUR | `aur/PKGBUILD` | binary (Linux) | `fid-bin` from `fid-*-linux.tar.gz`; submit to the AUR |
| Chocolatey | `chocolatey/fid.nuspec` | installer | NSIS `/S`; publish with `choco pack` + `choco push` |

## Before submitting

1. Replace every `0.8.9-unstable.1` / `v0.8.9-unstable.1` with the release you are
   publishing, and every `SHA256HERE` with the real hash from the release's
   `SHA256SUMS`.
2. Windows packages install the unsigned `Fid-Setup-*.exe`; users will see a
   SmartScreen prompt until the installer is code-signed.
3. `fid` locates its standard library in `stdlib/` next to the install layout
   (`bin/fid` with `stdlib/` and `runtime/` beside it, or `../stdlib`). Every
   manifest preserves that layout — do not flatten it to a single binary.
4. Winget and Chocolatey reviewers check the installer hash against the
   manifest; keep them in sync per release.

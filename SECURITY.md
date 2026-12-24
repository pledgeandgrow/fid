# Security Policy

## Reporting a vulnerability

Report security problems **privately**, not in a public issue: use the
repository's **Security** tab, **Report a vulnerability** (GitHub private
vulnerability reporting). If that is not possible, open a public issue
that says only "security report, please contact me".

Include the `fid version` output and how you installed it, the back end
(`fid run`, `fid ccompile`, `fid emit`, `fid emit --target ...`), and a
small `.fd` program with the command you ran and what happened versus what
you expected.

We aim to acknowledge a report within **7 days** and to say within
**30 days** whether we accept it and when a fix is planned. Reporters are
credited in the release notes unless they ask not to be.

## What counts

Fid makes safety promises, so a broken promise is a security bug even
when no exploit is shown:

- **Miscompilation of a safety guarantee**: a bounds or overflow check
  removed when it can fail, a borrow- or escape-check hole that lets safe
  code reach freed memory, `@secret` data reaching an output, a
  `sandbox {}` reaching a capability it was not granted.
- **Memory safety in the runtimes** (the C runtime, `stdlib/pe_runtime/`,
  `stdlib/linux_runtime/`, `stdlib/core.fd`) reachable from safe Fid code.
- **The standard library's parsers and network code** (HTTP, TLS,
  WebSocket, JSON, decompressors, ...) given hostile input.
- **The installer and release artifacts**: anything that lets a release or
  `Fid-Setup-*.exe` run code the user did not ask for.
- **The compiler on hostile source**: a crash is a normal bug; code
  execution, writing outside the output path or reading secrets is a
  security bug.

Not security bugs: code inside `unsafe` or `extern "C"` behaving as C
does, limits listed in [known-bugs.md](docs/reference/known-bugs.md), and
the frozen Rust bootstrap compiler `fidesc` on its own.

## Supported versions

`main` (fixes land here first) and the latest release. Older releases are
not supported.

## Not for safety-critical use

Fid is not certified for medical, avionics, automotive or other
safety-critical systems. `fid qualify` writes evidence about a program; it
is not a certification. [safety-rules.md](docs/reference/safety-rules.md)
lists exactly which rules the compiler enforces.

## Release artifact signing

The Windows installer (`Fid-Setup-*.exe`) can be Authenticode-signed so
Windows SmartScreen does not warn on every company machine. Signing is
optional but strongly recommended for any release that reaches users:

- `scripts/installer/build-installer.sh` signs when `FIDES_SIGN_PFX` (a
  `.pfx` code-signing certificate) and `FIDES_SIGN_PASS` (its password) are
  set. It uses `signtool` (Windows SDK) or `osslsigncode` (Linux/macOS),
  whichever is on `PATH`, with a timestamp server
  (`FIDES_SIGN_TS`, default DigiCert).
- Never commit the certificate or its password.
- `release-gate.sh` does not refuse an unsigned installer; signing is a
  release-team decision, not a build gate. An unsigned installer works but
  triggers SmartScreen on Windows.

## Supported versions

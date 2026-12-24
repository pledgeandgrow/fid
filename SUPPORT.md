# Support

## Questions, ideas, show and tell

[GitHub Discussions](https://github.com/pledgeandgrow/fid/discussions).

## Bugs

[Issues](https://github.com/pledgeandgrow/fid/issues), with a
small `.fd` file that shows the problem, the `fid` command you ran, the
`fid version` output, and what you expected. Wrong output on any back end
(a miscompile) gets priority: include both outputs if you can.

## Security problems

Privately, see [SECURITY.md](SECURITY.md).

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md).

## Enterprise adoption

If you are evaluating Fid for production use:

- **Installer signing**: the Windows installer can be Authenticode-signed
  (`FIDES_SIGN_PFX`/`FIDES_SIGN_PASS` in `scripts/installer/build-installer.sh`)
  to avoid Windows SmartScreen warnings. An unsigned installer works but
  triggers SmartScreen on every company machine.
- **Stability promise**: from 1.0 on, a program that compiles with a 1.x
  release compiles with every later 1.x release and means the same thing
  ([docs/reference/releases.md](docs/reference/releases.md)).
- **Platforms**: tier 1 at 1.0 is Windows x64, Linux x64 and WASI/WASI;
  macOS, Linux AArch64/RISC-V, Android and FreeBSD are tier 2
  ([docs/reference/platforms.md](docs/reference/platforms.md)).
- **C/C++ interop**: `extern "C" link` binds C libraries, `@export`
  exposes Fid functions to C, `fid parse-header` generates bindings from
  C headers ([docs/guides/ffi-system-deps.md](docs/guides/ffi-system-deps.md),
  [docs/guides/shared-library-abi.md](docs/guides/shared-library-abi.md),
  [docs/guides/cpp-interop.md](docs/guides/cpp-interop.md)).
- **Vendored C dependencies**: `scripts/vendor-libs.sh` pins SHA-256-verified
  copies of SDL2 and SQLite so CI never silently drops a module for a
  missing system dev library.

## Response times

Security reports: acknowledged within 7 days, disposition within 30 days.
Bug issues: triaged on the next maintainer review; miscompiles get priority.

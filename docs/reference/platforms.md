# Platforms

Where Fides runs and how much each platform is tested. Test results and
the state of CI are in [status.md](status.md); what each CI lane runs, and
what a target skips, is in [tier-checks.md](tier-checks.md); which command
needs which toolchain, and the details of each target, are in
[cross-compilation.md](cross-compilation.md).

## What decides a platform's tier

- **Tier 1**: CI runs the whole suite on every commit and a failure blocks
  the change (the tier-1 jobs of `.github/workflows/main.yml`,
  `scripts/tier1.sh`). A platform counts once its job
  is green.
- **Tier 2**: the compiler builds and programs compile; the suite or a
  sample runs on the platform at release time (the tier-2 jobs of
  `main.yml` and the per-target workflows), not on every commit.
- **Tier 3**: code in the tree that is not checked by running it.

A platform moves up a tier only when the tests of that tier pass on it.

## Tier 1 (targeted)

| Platform | Backends | What CI runs |
|---|---|---|
| Windows x64 | interpreter, C, pe_ir (`fid emit`), machine layer (`--nat`) | the suite on each backend, expected failures, every stdlib module, the native fixpoint, an installed `fid` |
| Linux x64 | interpreter, C | the suite, expected failures, `fid` bootstrapping itself, the release archive on a clean Ubuntu |

`main.yml` also runs `scripts/tier1.sh` on ubuntu-24.04-arm, macos-15 (ARM64)
and macos-15-intel. See
[status.md](status.md) for which jobs are green now. As of Dec 26, macOS ARM64
and native WASI remain candidates here, not newly verified tier-1 platforms:
their required complete native/multi-runtime suite evidence is still absent.

## Tier 2: builds, partly tested

| Platform | Backends | Status |
|---|---|---|
| Linux x86-64, AArch64, RISC-V 64 native | `fid emit --target x86_64-linux\|aarch64-linux\|riscv64-linux` (machine layer) | static ELF, no C compiler or linker; the suite runs under QEMU (`NATIVE=1 scripts/cross-test.sh`); x86-64 `log`/`pow` need FMA3 |
| Shared libraries for Linux and Android | `fid build f.fd --shared --target <triple> [-o lib.so] [--export a,b]` (machine layer) | an ELF `.so` that exports the `@export`, `--export` and `@jni` functions; a C program loads and calls it on x86-64, AArch64 and RISC-V glibc (`tests/nattools/xt69_shared_check.sh`); the Android libraries are checked by structure only; one thread block per library |
| Linux AArch64, RISC-V 64 through C | `fid ccompile --target aarch64-linux\|riscv64-linux` | static musl executables from `zig cc`; the suite under QEMU (RISC-V not run on v0.8.8) |
| macOS x64 and ARM64 through C | `ccompile --target x86_64-macos\|aarch64-macos` | Mach-O from any host with `zig cc`; the suite runs on macOS runners |
| macOS x64 and ARM64 native | `fid emit --target x86_64-macos\|aarch64-macos` (machine layer) | signed Mach-O with structural/runtime-source checks; native-fixpoint and service acceptance routes are wired, but no newly observed Mac execution or complete native suite permits tier-1 promotion |
| WebAssembly (WASI), native | `fid wasm` | preview-1 modules without a C compiler; Dec 26 selected regressions passed 10/10 under Node (one additional documented skip) and 7/7 in the browser, but the complete Node/wasmtime/browser suite is not newly green and the 20 KB size goal is unmet |
| WebAssembly (WASI) through C | `ccompile --target wasm32-wasi` | the optional C route to the native target above: `.wasm` from `zig cc`, run with `node scripts/wasm-run.mjs`; tasks and `spawn` run to their end when entered; processes panic, no signals or socket creation |
| Android | `fid emit --target aarch64-android[<api>]\|x86_64-android` (machine layer) | static PIE over the Linux runtime, or current-source bionic PIE for C imports; the x86_64 emulator suite has historical results and AArch64 ran under qemu-user. Dec 25 dynamic ELF fixtures passed, but no bionic execution occurred; NativeActivity has fake-host checks only |
| FreeBSD | `fid emit --target x86_64-freebsd\|aarch64-freebsd` (machine layer); also `ccompile --target x86_64-freebsd` | its own runtime (linux_runtime/freebsd.fd) and a branded ELF; samples run on a FreeBSD 15.1 kernel under QEMU (tests/nattools/xt_freebsd_vm_check.sh), the suite not; freebsd-vm.yml not green; C functions refused |

## Tier 3: present, not supported

| Platform | Backends | Status |
|---|---|---|
| iOS device and simulator | `fid emit --target aarch64-ios\|aarch64-ios-simulator` | iOS Mach-O, public-API runtime and certificate-backed CMS are build/semantic checked, never run on iOS; needs codesign/device validation (XT79/XT81) and bundles (XT82) |
| Cortex-M (ARMv7-M) | `fid emit --target thumbv7m-none\|thumbv7m-linux` | Thumb-2 code (compiler/nat_thumb.fd); runs under qemu-arm and qemu-system-arm; no floating point |
| UEFI | `fid emit --uefi` (x86-64, pe_ir), `--target aarch64-uefi\|riscv64-uefi` (machine layer) | boots under QEMU + OVMF/EDK2 ([uefi.md](uefi.md)) |
| Bare metal | `emit --bare`, `--boot` | Multiboot images; bare-metal.yml boots every `tests/bootstrap/test_bare_*.fd` under `qemu-system-x86_64 -kernel` and compares COM1 output |
| OpenBSD | `fid emit --target x86_64-openbsd\|aarch64-openbsd` | current-source dynamic libc ELF and libc-only file/process/thread/socket/kqueue runtime; Dec 25 writer/semantic evidence only, no OpenBSD execution |
| NetBSD | `fid emit --target x86_64-netbsd\|aarch64-netbsd` | current-source direct-syscall runtime, LWP/kqueue and ELF notes; no compiler-built NetBSD VM execution |
| Browser / WASI preview 2 / WASM threads | experimental current-source `fid wasm --target` modes | browser loader/typed JS/shared-memory primitives and component/WIT fixtures only; no full Fides browser, scheduler or WASI 0.2 component execution |
| Windows ARM64 | `ccompile --target aarch64-windows`; experimental `emit --target aarch64-windows` | native PE writer/runtime source and unit checks; the windows-arm64 job now wires a target-emitted fid's run/check/emit acceptance and suite lanes, but no new hosted green run has been observed |

Run a target's suite with `scripts/cross-test.sh <target>`: it builds every
test for the target (through C, or the native backend with `NATIVE=1`),
runs it (qemu-user in WSL or on Linux, Node for WASI, wine for Windows PEs
off Windows; macOS binaries are only built off a Mac) and compares output
and exit code with `fid run`.

## Fides 1.0 — what is supported (do not overpromise)

For 1.0, be explicit about which platforms are production-grade and which
are tier 2 / tier 3. The tier of a platform is decided by its tests, not by
wishlists: a platform moves up only when that tier's suite passes.

**Tier 1 at 1.0 (suite runs green, CI blocks):**
- Windows x64 — interpreter, C, pe_ir (`fid emit`)
- Linux x64 — interpreter, C

**Tier 1 candidates, not promoted as of Dec 26:**
- WebAssembly/WASI native — `fid wasm`; needs the complete green
  Node/wasmtime/browser suite and blocking CI
- macOS ARM64 — machine layer (`fid emit --target aarch64-macos`); needs the
  complete green native macos-15 suite on every commit

**Tier 2 at 1.0 (builds and partly tested; not a 1.0 promise):**
- macOS x64 / ARM64 through C — Mach-O from any host with `zig cc`; the suite runs on macOS runners
- macOS x64 / ARM64 native — signed Mach-O and structural checks; the required
  complete native suites are not newly observed green.
- Linux AArch64 / RISC-V 64 native — static ELF under QEMU; RISC-V was not
  run on v0.8.8.
- Shared libraries for Linux and Android — `fid build --shared`; Android
  libraries checked by structure only, `android.yml` has not run green.
- FreeBSD — own runtime, branded ELF, samples run in QEMU; suite not run;
  `freebsd-vm.yml` not green; C functions refused (XT53).

**Not at 1.0:**
- Windows ARM64 — `ccompile --target aarch64-windows` works through zig, and
  `emit --target aarch64-windows` now has an experimental ARM64 PE writer and
  runtime with source/unit coverage. Native execution, complete unwind data
  and the hosted tier-1 suite remain validation gates.
- iOS device/simulator — public runtime and CMS signing have build/semantic
  checks only; codesign/device validation (XT79/XT81) and bundles (XT82) remain.
- OpenBSD — current-source libc-linked images and runtime, with writer/semantic
  checks only; no OpenBSD process has run.
- NetBSD — current-source direct-syscall runtime and notes, without a NetBSD VM
  suite result.
- Browser/WASI preview 2/WASM threads — experimental source and fixtures, not
  runtime-validated platform support.
- Bare metal / Cortex-M (ARMv7-M) / UEFI — tier 3; present in the tree, not
  checked by running it.

If a company's stack needs a platform above tier 2, treat it as "supported
to build, not to run" and validate it themselves before adopting Fid for
production there.

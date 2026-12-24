# Targets and cross-compilation

`fid build` and `fid emit` write executables for another operating system
from any host with nothing else installed: no C compiler, linker, sysroot or
download. `fid ccompile --target` is the C route and needs
[zig](https://ziglang.org) by design. This page says which command takes
which route, and what each target's image and runtime do;
[platforms.md](platforms.md) has each target's tier.

## The no-toolchain path: `fid build` / `fid emit`

| `--target` (either spelling) | Backend | Output |
|---|---|---|
| none, on Windows | pe_ir (compiler/pe_ir*.fd) | a PE for this machine |
| none, on Linux or macOS | the machine layer (compiler/nat_ir.fd, nat_enc.fd, nat_obj.fd) | an ELF or a signed Mach-O for this machine |
| `x86_64-linux` / `linux-x64`, `aarch64-linux` / `linux-arm64`, `riscv64-linux` / `linux-riscv64` (also `--elf`, `--target linux`) | the machine layer, runtime stdlib/linux_runtime/ | a static ELF |
| `x86_64-macos` / `macos-x64`, `aarch64-macos` / `macos-arm64`, `universal` | the machine layer, runtime linux_runtime/darwin.fd | a Mach-O (PIE, ad-hoc signature); `universal`: both slices |
| `x86_64-windows` / `windows-x64` | pe_ir, runtime stdlib/pe_runtime/ | a PE; `@cfg` sees Windows |
| `x86_64-windows` with `--nat` | the machine layer over kernel32 (linux_runtime/win.fd) | a PE |
| `aarch64-ios` / `ios-arm64`, `aarch64-ios-simulator` / `iossim-arm64`, `x86_64-ios-simulator` | the machine layer, linux_runtime/ios.fd | a Mach-O for iOS (2) or the simulator (7) |
| `aarch64-android[<api>]` / `android-arm64`, NDK's `aarch64-linux-android<api>`, `x86_64-android` | the machine layer, linux_runtime/ | a static PIE with `.note.android.ident` |
| `x86_64-freebsd` / `freebsd-x64`, `aarch64-freebsd` | the machine layer, linux_runtime/freebsd.fd | a static ELF branded for FreeBSD |
| `x86_64-openbsd` / `openbsd-x64`, `aarch64-openbsd` | the machine layer; no OpenBSD runtime | an error naming XT53 (below) |
| `aarch64-windows` / `windows-arm64` | none yet | an error naming XT14 (below) |
| `thumbv7m-none`, `thumbv7m-linux` | compiler/nat_thumb.fd | an ELF32 for a Cortex-M board or ARM Linux (below) |
| `aarch64-uefi`, `riscv64-uefi`; `--uefi` for x86-64 | machine layer; pe_ir | a UEFI application ([uefi.md](uefi.md)) |

`fid wasm` writes WebAssembly with no C compiler (below). The OS-first
names (`linux-arm64`, `windows-x64`, `darwin-x64`, `amd64`, `x64`, ...) are
read by `normalize_target` in compiler/main.fd. Machine code, the image
format and the runtime are all written by `fid`, so the same `fid` builds
every target on every host:

```bash
fid build hello.fd --target windows-x64 -o hello.exe   # on Linux or macOS
fid build hello.fd --target linux-arm64 -o hello        # on Windows or macOS
```

## macOS

`nat_macho_img` (compiler/nat_obj.fd, through image_writer.fd) writes a
signed 64-bit Mach-O: PIE, dyld binding into a GOT, an ad-hoc signature, a
symbol table.

**C functions in dylibs.** The runtime calls libSystem through a fixed
import list (`ng_mac_imports`). Any other function of an `extern "C"` block
gets a GOT slot filled by dyld from the classic bind opcodes of
`LC_DYLD_INFO_ONLY`, one `LC_LOAD_DYLIB` per dylib (libSystem first), and a
stub that moves arguments to the C convention. `link "<lib>"` names the
dylib (`nat_macho_dylib_path`): none, or `c`, `m`, `pthread`, `dl`,
`System`, is libSystem; a path (`/...`, `@rpath/...`,
`@executable_path/...`) stays as written; `Name.framework` or
`framework:Name` is the system framework; `z.1.dylib`-style names are under
/usr/lib; anything else is `/usr/lib/lib<name>.dylib`. Limits: up to 6
integer and 8 float arguments, no variadic C functions on arm64, binds are
not lazy (a missing symbol stops the program at launch). Checks:
`fid run tests/nattools/macho_dylib_unit.fd`,
`tests/nattools/macho_imports_check.py`.

**Universal binaries.** `--target universal` (also `universal-macos`,
`universal-darwin`, `universal-apple-darwin`) builds the program once per
slice (x86-64 and arm64, every other flag kept, so `@cfg` sees each
architecture) and `nat_macho_fat` writes the fat header and each slice at a
16 KB boundary; each slice keeps its own signature. `--cpu <name>` goes to
the slices that know the name. Checks: `fid run
tests/nattools/macho_fat_unit.fd`, `tests/nattools/universal_check.sh`.

## iOS

`aarch64-ios` and `aarch64-ios-simulator` (`x86_64-ios-simulator` on an
Intel Mac) build the macOS Mach-O with only LC_BUILD_VERSION changed:
platform 2 or 7, minimum iOS 15.0 or the one named (`aarch64-ios17.2`,
`aarch64-ios16.4-simulator`, `arm64-apple-ios15.0`). `@cfg` sees `macos`.
`ccompile --target aarch64-ios` is refused (no iOS SDK). Checked by
`tests/nattools/xt_ios_target_check.sh`; never run on a simulator or device.

App Store rules ([Apple's guidelines](https://developer.apple.com/app-store/review/guidelines/)
2.5.1, 2.5.2) as they apply to a Fides image:

| Rule | Fides |
|------|-------|
| No JIT, no downloaded code | met: ahead-of-time code only; the runtime's `mprotect` makes guard pages, never executable memory |
| No raw system calls | met: darwin.fd calls libSystem (`nat_mac_call`), never `svc` |
| Public API only | partly (XT79): the iOS import table and runtime use pthread conditions instead of private `__ulock_*`; current-source semantic checks pass, with no device run |
| Sandbox | partly (XT79): process creation is refused and app-owned paths come from the launch environment; no simulator/device validation |
| Signing | partly (XT81): certificate-backed detached CMS, SHA-256 CodeDirectory and XML/DER entitlements pass independent OpenSSL checks; no codesign or device validation |
| Packaging | not met (XT82): no `.app` bundle or `.ipa` |
| Libraries | partly: `extern "C" link` is checked against the macOS SDK |

Set `FID_MAC_SIGN_KEY` and `FID_MAC_SIGN_CERT` together to replace the ad-hoc
CMS blob with a certificate-backed detached signature. The key is an
unencrypted RSA-2048+ or P-256 PKCS#8 key (PKCS#1 RSA is also accepted), in PEM
or DER; the certificate must match it. `FID_MAC_ENTITLEMENTS` still supplies
the XML property list embedded in slots 5 and 7. Without both credential
variables the writer keeps its ad-hoc behavior. These options create the
signature; they do not supply a provisioning profile, Apple trust, notarization
or device acceptance.

## Windows on ARM64

`--target aarch64-windows` belongs to the machine layer, which writes x86-64
PEs only, and pe_ir is x86-64 only; the build stops with an error naming
XT14 (ARM64 PE headers) and XT15-XT18 (calling convention, unwind data,
imports, runtime). `ccompile --target aarch64-windows` builds one through
zig, and an x86-64 PE runs under Windows on ARM's emulation.

## Android, FreeBSD, OpenBSD

These go to the machine layer (main.fd `nat_elf_target_os`), whose ELF
writer brands the image (`g_nat_elf_os`); a Linux image is unchanged. The
note sits at file offset 0xF00 in the first, read-only PT_LOAD, with its own
PT_NOTE and SHT_NOTE.

| Target | EI_OSABI | Note | Other program headers |
|---|---|---|---|
| `*-freebsd` | 9 | `.note.tag`, `FreeBSD`, `__FreeBSD_version` 1400097 | none |
| `*-openbsd` | 0 | `.note.openbsd.ident`, `OpenBSD`, 0 | `PT_OPENBSD_NOBTCFI`; code R+X and data RW in separate PT_LOADs (W^X; `FID_NAT_OFF=wxsplit` gives one RWX segment and `PT_OPENBSD_WXNEEDED`) |
| `*-android<api>` | 0 | `.note.android.ident`, `Android`, API level (34 by default; 21-99) | the Linux ones: ET_DYN, PT_GNU_STACK |

- **Android** runs the Linux runtime's raw system calls. The image is a
  static PIE (ET_DYN, no PT_INTERP) whose `_start` applies its own load bias
  (`ng_gen_pie_reloc`); `--no-pie` is an error. `@cfg` sees `linux`.
  tests/android/adb-test.sh builds the suite, pushes it to a booted emulator
  or device, runs it with `adb shell` and compares with `fid run`.
- **FreeBSD** has its own runtime (linux_runtime/freebsd.fd: FreeBSD's
  system call numbers, errors in the carry flag). `@cfg` sees `freebsd`.
  tests/nattools/xt_freebsd_vm_check.sh boots FreeBSD 15.1 under QEMU
  (x86_64, or `ARCH=aarch64`) and compares output and exit codes.
- **OpenBSD** takes system calls only from libc, so images need the dynamic
  libc link of XT53 and a runtime (XT55); the build stops naming XT53.
  `FID_IMAGE_ONLY=1` writes the branded image over the Linux runtime so its
  headers can be checked; it does not run there.
- A program calling C functions is refused on all three (the machine layer
  links them for glibc's loader only; bionic is XT65). RISC-V is refused.

Checked by `tests/nattools/xt_elf_notes_check.sh` on any host.

## WebAssembly (`fid wasm`, WASI preview 1)

`fid wasm` (compiler/wasm.fd) builds a module that imports
`wasi_snapshot_preview1` and nothing else. Its runtime is the Linux runtime
unchanged: every builtin makes Linux system calls, and
linux_runtime/wasi.fd (`pe_wasi_syscall`) does each with WASI. Run it with
`node scripts/wasm-run.mjs prog.wasm [args...]` (the current folder is the
guest's `.` and `/`, the host's temp folder its `/tmp`) or with wasmtime
(preopen `.`). Node's WASI on Windows has no `fd_readdir`, so wasm-run.mjs
lists folders itself.

| Builtins (stdlib) | WASI |
|---|---|
| file read/write/append (`p_file_*`, `fs_read_text`, `fs_write_*`) | `path_open`, `fd_seek`, `fd_read`, `fd_write`, `fd_close` |
| `p_file_exists`, `p_is_dir`, `p_file_mtime_ms` | `path_filestat_get` |
| `p_file_delete`, `p_rename`, `p_mkdir`, `p_rmdir` | `path_unlink_file`, `path_rename`, `path_create_directory`, `path_remove_directory` |
| `p_dir_list` (`fs_list_dir`, `fs_walk`, `fs_glob`) | `fd_readdir` |
| `p_fs_copy_file` | `fd_read`/`fd_write` |
| `p_fs_map` (a file's pages) | a private copy read with `fd_read` |
| the allocator, `p_mmap_anon` | `memory.grow` plus wasi.fd's free regions |
| `print`, `read_line`, `read_stdin` | `fd_write`, `fd_read` |
| clocks (realtime, monotonic, CPU time) | `clock_time_get` |
| `task_sleep`, the scheduler | `poll_oneoff`, `sched_yield` |
| `p_os_random_u64` | `random_get` |
| arguments, environment | `args_*`, `environ_*` |
| `p_exit`, end of `main`, a panic | `proc_exit` |
| `p_getpid`, `sysconf` | constants (1; 4096-byte pages, 1 processor) |
| absolute paths | the preopen with the longest matching name; relative paths go to `.` |

Not in WASI preview 1: processes (a panic `not available in WebAssembly:
processes (...)`), sockets and `p_co_wait_fd` (the calls fail), signals,
`FID_CPU_LIMIT` and `FID_PROF` (nothing happens), OS threads (a thread runs
to its end when started; tasks switch stacks), `mprotect`/decommit (pages
stay). Memory grows and never shrinks: wasi.fd reuses what munmap gives back
(whole 64 KB pages, smallest fit first); a block the memory cannot hold is
`Panic: out of memory (<n> bytes requested)`, exit 1; `FID_MEM_LIMIT` works
(exit 125).

Checks: `tests/wasm/wasi-check.sh` (one program per group, under Node and
wasmtime when on PATH), `tests/wasm/memory-check.sh`,
`tests/wasm/size-check.sh`, `scripts/wasm-test.sh` (the suite).

## Cortex-M (ARMv7-M, `thumbv7m-*`)

compiler/nat_thumb.fd turns the IR into Thumb-2 for ARMv7-M (Cortex-M3;
M4 and M7 run the same code), over nat_enc.fd's `t2_*`/`t_*` encoders.

| Target | Image | Runs on |
|---|---|---|
| `thumbv7m-none` | ELF32 for a board: vector table at 0, reset handler, `.data` copied from flash | `qemu-system-arm -M mps2-an385` (default) or `lm3s6965evb`, or a real board |
| `thumbv7m-linux` | static ELF32 for ARM Linux (EABI system calls) | `qemu-arm`, 32-bit ARM Linux |

```bash
fid emit prog.fd --target thumbv7m-linux -o prog && qemu-arm ./prog
fid emit prog.fd --target thumbv7m-none -o prog.elf
qemu-system-arm -M mps2-an385 -cpu cortex-m3 -nographic -monitor none \
    -semihosting-config enable=on,target=native -kernel prog.elf
FID_THUMB_BOARD=lm3s6965evb fid emit prog.fd --target thumbv7m-none -o prog.elf
FID_THUMB_FLAT=1 fid emit prog.fd --target thumbv7m-none -o prog.bin   # raw flash
```

- A value is a pair of 32-bit registers (a pointer has 0 in the high word),
  so memory layouts are those of the 64-bit targets. Each value has an
  8-byte frame slot; arguments go in 8-byte slots, results in r0:r1. 64-bit
  division, checked multiplication and variable shifts call helpers
  (`__th_udivmod`, `__th_smul_ovf`, `__th_lsl`, ...); arithmetic panics as
  on the other targets.
- Runtime: linux_runtime merged in. On Linux the generic system call
  numbers map to ARM EABI ones (unmapped: -ENOSYS). With no OS, `write` goes
  to the UART, `exit` through semihosting (the status reaches QEMU), `mmap`
  is a bump allocator, the clock is 0. Atomics are plain loads and stores,
  no frame records (no panic trace), no signals, tasks or threads.
- Boards: `mps2-an385` (RAM 0x20000000, PSRAM heap 0x21000000, CMSDK UART
  0x40004000), `lm3s6965evb` (64 KB RAM at 0x20000000, PL011 UART
  0x4000C000; the 4 MB heap chunk exceeds RAM, so a program works while
  what it allocates fits), `qemu-user` (the no-OS image laid out for
  `qemu-arm`, for testing). Stack and heap overruns fault: `Panic: hard
  fault ...` on the UART, exit 1.
- Not supported: floating-point arithmetic (an operation that needs the FPU
  panics "... is not supported on thumbv7m"), threads and tasks, signals,
  inline assembly, C functions.

Checks: `tests/bootstrap/test_thumb_core.fd`,
`tests/nattools/thumb_check.sh`, `tests/nattools/enc-oracle-pl5.py`,
`scripts/cross-test.sh thumbv7m-linux` (always the native backend; float,
thread, C and autograd tests are skipped, `THUMB_ALL=1` builds them).

## The C route: `fid ccompile --target` needs zig

Compiling C for another OS needs a C compiler for that OS and its C library
headers, startup files and import libraries (musl, MinGW, the macOS SDK
stubs, wasi-libc, FreeBSD's libc). `zig cc` ships all of them, so
`ccompile --target` uses `zig cc -target <triple>` (`cross_zig_triple` in
main.fd: `x86_64-linux-musl`, `x86_64-windows-gnu`, `aarch64-macos`,
`wasm32-wasi`, `x86_64-freebsd`, ...). `fid` bundles no C toolchain.
Without zig it looks for `<t>-gcc` or `<t>-clang` on PATH, else warns and
falls back to the host's compiler, which builds for the host; use
`fid build --target <t>` then. Only the C route reaches `aarch64-windows`;
zig has no libc for OpenBSD or Android, so `ccompile` stops there.
`ccompile` with no `--target` uses the host's C compiler (CC, else gcc,
clang, zig cc).

## How it is checked

- `tests/tooling/build-no-toolchain-check.sh`: `fid build` with no cc, gcc,
  clang, zig or ld on PATH; on Linux or macOS also `--target windows-x64`,
  run under wine (ci.yml `selfhost`, `REQUIRE_WINE=1`).
- `scripts/cross-from-linux.sh`: builds a Linux `fid` with `fid emit
  compiler/main.fd --target x86_64-linux`, uses it to build the suite for
  Windows, runs every PE on Windows (or under wine) and compares with
  `fid run`.
- `scripts/cross-test.sh x86_64-windows-pe` / `x86_64-windows` with
  `NATIVE=1` on Linux or macOS: the suite as Windows PEs under wine (ci.yml
  `natgate`). `tests/tooling/tl6-cross-route-check.sh` checks the routing.
- `scripts/tl-check.sh`: hello built for each OS-first target name.

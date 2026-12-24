# FFI system dependencies

`extern "C" link "lib"` binds a C library, but `fid` does not ship most of
them: `ccompile` links against whatever the host has. If the development
library (header + import library / `.so` / `.dylib`) is missing, the build
either skips the module (status.md: "local SDL2 and SQLite missing-library
builds excluded") or fails at link time — never silently with a wrong
result.

## Vendoring (recommended for reproducible CI)

Instead of relying on each CI machine having the right dev libraries
installed, vendor pinned copies with `scripts/vendor-libs.sh`. It downloads
the latest stable release of each library, verifies SHA-256 against
`vendor/vendor.lock`, and extracts into `vendor/<lib>/`:

```bash
# vendor everything (sqlite3, sdl2)
./scripts/vendor-libs.sh

# or one library at a time
./scripts/vendor-libs.sh sqlite3
./scripts/vendor-libs.sh sdl2
```

The first run records each library's SHA-256 in `vendor/vendor.lock`
(committed, like `scripts/stage0.sha256`); later runs verify against it so
a tampered or mismatched download aborts the build. The downloaded binaries
themselves are gitignored (`/vendor/*/`); CI runs `vendor-libs.sh` before
building.

Use the vendored copies by pointing the C compiler at them:

```bash
# SQLite amalgamation source (compile sqlite3.c into your program)
fid ccompile program.fd --cc-opt "-I vendor/sqlite3"

# SDL2 prebuilt dev libraries (platform-specific include/lib layout)
fid ccompile program.fd \
  --cc-opt "-I vendor/sdl2/include" \
  --cc-opt "-L vendor/sdl2/lib/x64"
```

`vendor/vendor.lock` pins exact versions (for security: never "latest"
floating). To upgrade, edit the URL/version in `scripts/vendor-libs.sh`,
re-run it, and commit the updated lock file.


This page lists each stdlib C dependency and how to install it per platform.
Install the **development** package (headers + import lib), not just the
runtime.

| Module | C library | Windows | macOS | Linux | Notes |
|--------|-----------|---------|-------|-------|-------|
| `math` | libm | system (always) | system (libSystem) | system (`libc-dev`/`build-essential`) | |
| `crypto_bind` | bcrypt | system (`bcrypt.dll`) | n/a | n/a | Windows only |
| `crypto_bind_unix` | OpenSSL libcrypto | n/a | `brew install openssl@3` | `libssl-dev` | OpenSSL 1.1.1 or 3.x |
| `sdl` | SDL2, SDL2_image, SDL2_mixer | `winget install libsdl2` / vcpkg | `brew install sdl2 sdl2_image sdl2_mixer` | `libsdl2-dev libsdl2-image-dev libsdl2-mixer-dev` | games/windowing |
| `sqlite` | sqlite3 | vcpkg/choco `sqlite` | `brew install sqlite` | `libsqlite3-dev` | |
| `gl` / `glu` | OpenGL, GLU | system (`opengl32`) | system (framework) | `libgl-dev libglu-dev` | |
| `gamepad`, `input` | SDL2 | as `sdl` | as `sdl` | as `sdl` | |
| `udp`, `tcp_local` | ws2_32 | system | n/a | n/a | Windows sockets |
| `tls_unix` | OpenSSL libssl | n/a | `brew install openssl@3` | `libssl-dev` | |
| `tls_windows` | secur32, crypt32, ncrypt | system | n/a | n/a | Windows |
| `vulkan` | Vulkan loader | Vulkan SDK | Vulkan SDK | `libvulkan-dev` | |
| `webgpu` | wgpu_native | vendor SDK | vendor SDK | vendor SDK | |
| `blas` | OpenBLAS | vcpkg | `brew install openblas` | `libopenblas-dev` | |
| `android_ndk`, `motion` | Android NDK libs | n/a | n/a | Android NDK | Android targets only |
| `d3d12`, `dxgi` | d3d12, dxgi | Windows SDK | n/a | n/a | Windows only |
| `metal`, `objc` | objc, Metal | n/a | Xcode / SDK | n/a | Apple platforms |

## Per-platform package names

- **Windows (MSYS2):** `pacman -S mingw-w64-x86_64-<lib>` (e.g.
  `mingw-w64-x86_64-openssl`, `mingw-w64-x86_64-sdl2`). Or vcpkg/choco.
- **macOS (Homebrew):** `brew install <lib>`; headers land in
  `/opt/homebrew/include` — `zig cc` finds them there. Frameworks (OpenGL,
  Metal, objc) are supplied by the Xcode SDK.
- **Linux (Debian/Ubuntu):** `apt-get install lib<lib>-dev` (e.g.
  `libssl-dev`, `libsqlite3-dev`, `libsdl2-dev`, `libopenblas-dev`).
- **Android:** the NDK provides the libraries; structure-only checks run
  without a device (`tests/nattools/xt69_shared_check.sh`).
- **FreeBSD:** `pkg install <lib>` (the suite itself does not run on
  FreeBSD; images are built only).

## How to know a build skipped a module

`tools/check_stdlib.fd` imports every stdlib module on its own — it is the
stdlib smoke check. If a module's C library is missing, that module's
`ccompile`/link is the failure, not `fid check` (the bindings themselves
type-check). Run `check_stdlib.fd` on each target before a release to catch
missing system deps rather than discovering them in user builds.

`fid run` never calls C, so a program that only type-checks against a
missing library still runs under the interpreter; the link failure appears
at `fid ccompile`/`fid build` time. Treat a missing dev library as a build
error, not a runtime one.

## For library authors

When you write `extern "C" link "libname" { ... }`, add a one-line comment
naming the system package per platform (as `crypto_bind_unix.fd` does for
OpenSSL). Consumers should not have to guess why `ccompile` fails with an
undefined reference to `libname`.

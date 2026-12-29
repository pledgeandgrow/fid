# Work plan: macOS tier-1 + leak gate coverage

## Status of this session

### Leak gate (CN54) — DONE: added 5 new test programs

| File | What it covers |
|------|---------------|
| `tests/leaks/hashmap_str.fd` | `HashMap<str, str>`: insert, overwrite (frees old value), remove, get, keys iteration, len |
| `tests/leaks/rc_sharing.fd` | `Rc<str>`: clone, reassign (drops old reference), shared ownership, last-drop frees |
| `tests/leaks/str_ops.fd` | `str_trim`, `str_split`, `str_slice`, `str_to_upper`, `str_to_lower`, `str_repeat` — every intermediate string freed |
| `tests/leaks/vec_growth.fd` | `Vec<i64>` growth past initial capacity (1000 pushes), realloc frees old buffer, pop, inline-word elements |
| `tests/leaks/box_of_str.fd` | `Box<str>`, `Box<Vec<i64>>`, struct holding both, copy independence, reassignment frees old inner |

Each has a `//>` expected-output block. They follow the same pattern as existing `tests/leaks/*.fd` and are picked up automatically by `scripts/leak-check.sh` (no files = all `tests/leaks/*.fd`) and `scripts/region-check.sh` (with `FID_REGION_ARENA=1`).

**To validate:** build `fid` and run `./scripts/leak-check.sh` — all 28+3=31 programs must print `ok` and "every block was freed".

---

### macOS tier-1 — INVESTIGATED, not yet actionable from Windows

I'm on a Windows host; I cannot build or run macOS binaries here. What follows is a code/CI analysis so a macOS session can execute it.

#### Current state

| Aspect | Status |
|--------|--------|
| macOS native (`fid emit --target x86_64-macos\|aarch64-macos`) | Tier 3: builds, passes `macho-check.py`, **never run on a Mac** |
| macOS through C (`fid ccompile --target x86_64-macos\|aarch64-macos`) | Tier 2: Mach-O from zig cc, `macos.yml` reaches the suite but **has not gone green** |
| Tier 1 CI (main.yml) | macOS lane runs only `c:aarch64-macos` (C path), **not** `native:aarch64-macos` |
| macos-native.yml | `workflow_dispatch` only (not on push/PR), runs 7 smoke programs, not the full suite |
| platforms.md | Says macOS native is "the one worth having before 1.0" only if its suite runs green |

#### What needs to change (on a Mac host)

**1. Add the native macOS lane to tier1 CI** (`.github/workflows/main.yml`, job `macos-arm64-c`)

Currently line 1075: `LANES: c:aarch64-macos`
Change to: `LANES: c:aarch64-macos native:aarch64-macos`

This makes `scripts/tier1.sh` run the full suite through both the C path and the native backend on macOS ARM64, on every push/PR, blocking merges.

**2. Make macos-native.yml run on push/PR, not just workflow_dispatch**

Change the `on:` trigger from `workflow_dispatch:` to include `push:` and `pull_request:`. The job already builds `fid` (3-stage fixpoint) and runs `test_machine_os_services` + machine batch 8 + UDP + universal + lldb checks.

**3. Expand macos-native.yml to run the full suite**

Add a step like the tier1 job: `NATIVE=1 FID=release/fid JOBS=3 bash scripts/cross-test.sh "$TARGET"` — this builds and runs every suite test through the native backend, compared with `fid run`.

**4. Fix macOS test failures (iteratively)**

Run the suite on macOS, capture failures, fix them one at a time. Likely areas:
- **darwin.fd** — system call translations (errno mapping, open flags, stat layout, directory entries, sockets over kqueue)
- **nat_ir.fd** — Mach-O emission, GOT imports, thread pointer via pthread key, signal handling, `nat_gen_primitives_mac`
- **Lane skips** (`scripts/lane-skips.txt`) — macOS C lane already skips OpenSSL/SDL2/SQLite tests; native lane may need additional skips for tests that can't run on macOS by nature

**5. Promote macOS to tier 1 in platforms.md**

Once the macOS native lane is green on every commit, move macOS from tier 3 to tier 1 in `docs/reference/platforms.md` and update `docs/reference/tier-checks.md`.

---

## What I did in this session

1. **Read and analyzed**: `platforms.md`, `tier-checks.md`, `cross-compilation.md`, `macos-native.yml`, `main.yml` (macOS lanes), `tier1.sh`, `cross-test.sh`, `lane-skips.txt`, `darwin.fd`, `nat_ir.fd` (macOS paths), `leak-check.sh`, all 28 existing leak tests.
2. **Added 5 leak test programs** with expected outputs.
3. **Did not**: build `fid` (requires ~45–500 s self-hosted build), run macOS tests (no Mac), run leak-check (no built fid).

---

## Next steps for a macOS session

1. Build `fid`: `RELEASE=1 CC="zig cc" ./scripts/bootstrap.sh`
2. Run leak check: `./scripts/leak-check.sh` (should pass all 31 programs)
3. On macOS: run the native suite — `NATIVE=1 FID=release/fid JOBS=3 bash scripts/cross-test.sh aarch64-macos` — capture failures, fix them iteratively
4. Update `main.yml` to add `native:aarch64-macos` to the macOS tier1 lane
5. Update `macos-native.yml` to run on push/PR and run the full suite

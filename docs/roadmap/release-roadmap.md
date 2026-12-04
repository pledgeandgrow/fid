# Release Roadmap

> Finished goals (138) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/release-roadmap.md](done/release-roadmap.md). The open and partly done ones moved too (below).

> Closed Dec 4 2026: no goals are added here. Its open and partly done goals
> moved, with their IDs and whole text, to their subject files; each `[>]` line
> says where. See [roadmap.md](roadmap.md).

> Goal: a public beta people can build real programs on, then a stable 1.0.0
> whose promises are all true and all tested. Every track below is part of 1.0.0,
> and all of it is work we can do ourselves. What needs a certifier or money is
> set aside, at the end.
>
> Created: Nov 1, 2026. Update it in the same commit as the work.
> `[x]` done and verified, `[~]` partly done (the note says what is left),
> `[ ]` not started. Sizes are effort, not dates: S = hours, M = days,
> L = weeks, XL = months.

## Where it stands (Nov 2, 2026)

**Works today (tested):** native Windows `.exe` files with no C compiler; the
self-hosted compiler reproduces itself byte for byte; one integer meaning on
the interpreter, C and native paths; sound incremental builds; a real
allocator; local `Vec`s and strings freed by the compiler, a `Vec` passed to
functions that keep nothing included; `@secret`; native threads; `async` that
really suspends; sockets on the native path; HTTP/1.1 and HTTPS, client and
server, 28,000 requests/s on one thread; TLS through Schannel and OpenSSL; C
callbacks and small structs by value; a stdlib with typed `Vec`s and a test for
every module; language support running inside VS Code.
Suite: interpreter 339/339, C 343/343, native 345/345, expected-fail 89/89.
The self-hosted compiler reproduces itself from its second generation on.

**Measured starting point** (Windows x64, seconds):

| Benchmark | fid native | fid via C -O2 | Rust -O | Target for 1.0 |
|---|---|---|---|---|
| fib(40) | 1.77 | 2.95 | 0.46 | ≤ 1.0 |
| Arithmetic loop, 2 billion | 14.0 | 3.51 | 3.89 | ≤ 5.0 |
| Sieve, 20M | 2.63 | 0.42 | 0.31 | ≤ 0.6 |
| HashMap, 1M strings | 1.65 | 0.78 | 1.09 | ≤ 1.0 |
| Peak memory, 30M temporary strings | 2.3 GB | 3.4 GB | 5 MB on 3M | ≤ 50 MB |

**Now** (Nov 2, same machine, best of 3, Rust re-measured in the same run):

| Benchmark | fid native | fid via C -O2 | Rust -O | Target for 1.0 |
|---|---|---|---|---|
| fib(40) | 1.34 | 0.81 | 0.53 | ≤ 1.0 |
| Arithmetic loop, 2 billion | 7.59 | 3.53 | 5.36 | ≤ 5.0 |
| Sieve, 20M | 0.82 | 0.48 | 0.40 | ≤ 0.6 |
| HashMap, 1M strings | 1.04 | 0.80 | 1.12 | ≤ 1.0 |
| Peak memory, 30M temporary strings | not re-measured | not re-measured | 5 MB on 3M | ≤ 50 MB |

Through C, three of four targets are met and two benchmarks beat Rust; fib is
left, where Rust's release mode drops the overflow check Fides keeps. Native
meets the sieve target and is behind on the others: release D6, D13.

Self-compile (`fid dump-c compiler/main.fd`, the compiler built through C):
112–137 s on Nov 2, down from 601 s; 21 s with `fidesc`. See D10, D11.

**Which gap is handled where:**

| Gap | Track |
|---|---|
| `use sqlite` and `use sdl` are untested through `emit` | E |
| A server's request strings stay allocated unless its handler promises to keep none | M, C |
| Native builds are about twice as slow as C on tight loops | D |
| Bare-metal tests only run hosted, where they fault | G |
| Linux has not had a green CI run yet; the last failure was in the test harness | F |
| The 24-hour load test has not been run | I |
| Only SHA-256 and HMAC, unreviewed | J |
| macOS, ARM64, RISC-V and WASM are partial | F |
| Safety annotations are not certified or fully enforced | K, L |
| Safe code can still corrupt memory | M, K |
| The package index is not public | N |

## Release gates

**Public beta** needs: all of tracks A and B; C1–C4; D1–D3; E1–E3; F1–F3;
H1–H2; K1–K3; M1–M3, M6; N1–N2 and N4–N5. N3 Marketplace publication is
external and does not block the beta; any other gap must be documented.

**Stable 1.0.0** needs: every in-house item of every track, A to N, plus every
guide and feature table matching what the compiler does. Items moved to
external-roadmap.md are excluded from the release gate. That includes bare metal
(G), native macOS, ARM64, RISC-V and WASM (F7–F9), crypto verification (J7–J8)
and the safety-critical evidence (L1–L4).

What needs an outside party or money is set aside (see the end) and does not
block 1.0.0. Until those items are done, crypto stays marked "not for production"
and Fides is not described as suitable for medical, automotive or avionics use.

## Decisions needed

Each changes the work below. Recommendations first; none is taken yet.

1. **Native speed:** write a register allocator for the PE backend (recommended
   for 1.0: no dependencies, keeps "no C, no LLVM"), or lean on the C path or
   `llvm-roadmap.md` for release builds.
2. **TLS and crypto:** bind reviewed libraries (done: Schannel on Windows, the
   system's OpenSSL elsewhere). Writing our own TLS is
   not an option for a first release.
3. **Memory model:** compiler-inserted frees with escape analysis (recommended:
   matches "no GC"), or real ownership with moves checked everywhere. A garbage
   collector contradicts `docs/reference/positioning.md`. Precisely: no tracing
   GC and no object-graph walking; counted sharing under value semantics is
   allowed only where the semantics require it, and the compiler must remove
   the count, share or drop it can prove unnecessary
   (`docs/reference/safe-fast-contract.md`).
4. **`async`:** stackful green threads (recommended: simplest, no function
   colouring, matches the existing `test_no_coloring`), or compiled state
   machines.
5. **Platform order:** Linux first (recommended), then macOS, then ARM64.
6. **Package registry:** an index in a Git repository (recommended: cheap to run
   and easy to mirror), or a hosted service.

## Track A — Release foundations

Everything else relies on these.

- [>] A4. The suite runs on the self-hosted compiler too, not only `fidesc` (M). → moved to end-roadmap.md (partly done), Dec 4 2026.
- [>] A11. `verify-selfhost.sh` baseline restored (S). Saved at 36/47 on all three → moved to end-roadmap.md (partly done), Dec 4 2026.

**Acceptance:** a red test blocks a merge, on both compilers.

## Track B — Standard library

On Nov 1, 13 of 108 modules did not compile when imported on their own. All do
now, and `test_stdlib_repaired` runs them. Running them found what compiling
could not: `template` printed JSON quotes, `csv_get` returned them, `replay`
could not read its own files, and `skel` stored the wrong type in a track.
Most modules still have no test, so expect more of this (B12).

**Acceptance:** every stdlib module compiles and has a passing test.

## Track C — Memory

**Acceptance:** a 24-hour text-processing soak test keeps a flat memory profile;
30M temporary strings peak under 50 MB.

## Track D — Native performance

"Faster than everything" cannot be measured, so the aim is two things that can:
the fastest build-to-native among compiled languages, and native code within
1.5× of C on the benchmarks above with no C compiler installed.

- [>] D9. `emit` of hello world under 0.5 s: stop re-checking the stdlib on each → moved to end-roadmap.md (partly done), Dec 4 2026.

**Acceptance:** the Target column above; self-compile under 60 s.

## Track E — C interop

**Acceptance:** one SDL2 and one SQLite example build with `fid emit` and no C
compiler.

## Track F — Platforms

**Acceptance:** Windows, Linux and macOS are fully supported at 1.0.0, on x64 and
ARM64 where the system runs there; RISC-V and WASM pass the suite.

## Track G — Bare metal

- [>] G4. `fides-os` builds with the released compiler, in its own CI (M).: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

**Acceptance:** a race test is rejected; 10,000 concurrent tasks run on a few
threads.

## Track I — Networking

Depends on B, C, H5 and J.

- [>] I6. A sample service survives a 24-hour load test (M). A short run: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

**Acceptance:** an HTTPS service runs for 24 hours under load, with flat memory.

## Track J — Cryptography

Nothing here is ready to protect real data yet. Do not write new primitives.

**Acceptance:** vectors pass in CI; the documented claims match the tests.

## Track K — Language soundness

**Acceptance:** every line in `docs/reference/features.md` has a test proving it,
and a test proving what it rejects.

## Track L — Safety-critical

Fides must not be described as suitable for medical, automotive or avionics use
until this track and L5 (set aside) are complete.

**Acceptance:** every rule has its negative test and traces to its requirement.
This is our evidence, not a certificate: see "Set aside".

## Track M — Memory safety

The goal: **a program with no `unsafe` block cannot corrupt memory.** A memory
bug is rejected at compile time or stops with a panic. It never reads freed
memory or silently damages other data.

Track C makes this more urgent: every compiler-inserted free is a new way to
free too early. M3 and M6 must land before C1 and C2.

Tested on Nov 1, native build:

| Error | What happens today | Fixed by |
|---|---|---|
| `Vec` index out of bounds | Panics | Done |
| Wild or null pointer read | Rejected outside `unsafe`; inside, panics only if unmapped | K1, M2 |
| Double free | Rejected outside `unsafe`; inside, panics, unless the block has been reused | M2, M5, M7 |
| Free of a pointer that is not a block | Panics, on the interpreter, C and native paths | Done (M3) |
| Use after free | Needs `unsafe` to read, but nothing detects it: it read 0 | M7, M8 |
| Two names for one `Vec` | `var b = a` shares it, with no move check | M4, M5 |
| `push` during `for` over the same `Vec` | Rejected in `fid` (Nov 4) | Done (K4) |

K1, K4, K5, K6, C5, C6 and H3 count towards this goal.

M3 found a real leak on its first run: shared slots on the C path came from plain
`malloc`, so `p_free` had ignored every one of them. Any other pointer the
runtime hands out from `malloc` will now panic if freed, rather than leak.

**Acceptance:** every row of the table is rejected or panics, with a test;
sanitizer runs and a week of fuzzing find no memory error in programs without
`unsafe`. Until then the docs must not call Fides memory-safe.

## Track N — Tooling and packages

Some tools exist, but a new user cannot yet get from install to a working
project with packages and editor help. Checked Nov 1:

| Tool | Works today | Missing |
|---|---|---|
| `ark` | `init`, `add`, `install`, `list`, `lock` for path and git packages | No registry: `search` and `publish` only print "not yet implemented" |
| LSP | Completion, go to definition, hover, rename, diagnostics | References, formatting, signature help; not tested in CI |
| VS Code extension | Syntax highlighting | Does not use the LSP; not on the Marketplace |
| `fmt`, `lint`, `test`, `bench`, `profile` | On both compilers | Not run in CI |
| `ark`, `scribe`, `veil` | Rust binaries; since Nov 15 also `fid ark`, `fid doc`, `fid veil` (N8) | The installer still ships the Rust builds |
| Debugging | `debug` and `replay`; `autopsy` on Linux; `emit -g` adds DWARF line tables to the PE (Rust bootstrap only) | DWARF emission in the self-hosted `fid`; variable DIEs |

- [>] N3. VS Code Marketplace publication: moved to external-roadmap.md (Nov 22).
      The extension starts the LSP and provides diagnostics, hover, go to
      definition, completion and rename; only the third-party listing remains.
- [>] N9. Source-level debugging of native Windows builds: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

**Acceptance:** on a clean Windows or Linux machine, a new user follows only the
guide to install Fides, create a project, add a registry package, get completion
and go to definition in VS Code, then format, test and build it.

## Order of work

1. **A, B:** quick, and every other track relies on them.
2. **M1–M3, M6, then C1–C4, D1–D3, E1–E3:** the cheap wins with the most visible
   effect, with the safety checks first so new frees cannot go unnoticed.
3. **F1–F3, H1–H2, K1–K3, N1–N2, N4–N5:** the rest of the beta gate.
   N3 Marketplace publication is external. **→ Public beta**
4. **D4, H3, J, M4–M5, N6:** the large projects, after decisions 1–4 and 6.
5. **K, remaining F4–F6, M and N, docs.**
6. **G, F7–F9, J7–J8, L1–L4:** bare metal, the other platforms, and the safety
   evidence. **→ Stable 1.0.0**

## Set aside

These need an outside party or money, so they wait, and they do not block 1.0.0.

- [>] J9. Independent security review (internal evidence index:
      `docs/security/review-index.md`): moved to external-roadmap.md (Nov 21).
- [>] L5. A qualified toolchain process per IEC 62304, ISO 26262 or DO-178C:
      moved to external-roadmap.md (Nov 21).

## Notes

- Library policy (decided Nov 1): the standard library is pure Fides wherever it
  can be. System libraries serve what only the OS provides (sockets, secure
  random numbers, Schannel). TLS and cryptography bind reviewed libraries. SQLite
  and SDL2 stay optional bindings.
- Keep `src/` and `compiler/` in step: a change to one is not done until the
  other matches and both pass.
- Do not claim a feature in `README.md` or `positioning.md` until its track says
  `[x]`. Several current claims are ahead of the code.
- Related roadmaps: `inc-roadmap.md`, `pe-roadmap.md`, `llvm-roadmap.md`,
  `security-roadmap.md` (now docs/security/), `safety-critical.md` (now docs/proposals/).

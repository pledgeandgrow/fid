# `ccompile` mode combinations (OM203)

Which build mode wins when two pull the build apart, and what the output
artifact looks like. Implemented in `compiler/main.fd` `c_mode_check`
(lines 563–598) and `apply_fid_opt`; every combination below was run on
2026-12-06 with `build/ci-audit/fid-final-windows-c/fid.exe` (fid 1.0.0+dev,
tree 9350205a) against `tests/bootstrap/hello.fd` — each accepted pair
prints its note on stderr and exits 0, each refused pair exits 1 with the
error line quoted below (log: `build/om10/om203.log`).

## Accepted combinations: the note and the artifact shape

| Combination | stderr note | Artifact shape |
|---|---|---|
| `--size --debug` / `-g` | `--size with --debug/-g: the C is built for size (-Os) and keeps its debug information and symbols` | `-Os`, DWARF kept, symbols not stripped (no `-s`) |
| `--size --release` | `--size with --release: -Os, not --release's -O2` | `-Os`; `--release`'s `-O2` loses |
| `--size --cc-opt <n>` | `--size with --cc-opt <n>: -O<n> replaces --size's -Os (function sections and the linker's GC stay)` | `-O<n>`; `--size`'s pruning/GC machinery stays |
| `--size --profile` | `--size with --profile: the profiling anchors and tables stay in the program` | `-Os` with the FID_PROF sampler present |
| `--size --leaks` / `--mem` / `--checked-alloc` | `--size with --leaks/--mem/--checked-alloc: the recording allocator stays in the program` | `-Os` with the recording allocator (P_LEAKS / P_CHECKED_ALLOC) present |
| `--debug --release` | `--debug with --release: --debug's -O0 is used` | `-O0` with debug information |

## Refused combinations

| Combination | Exit | Error |
|---|---|---|
| `--fid-opt off --iropt` | 1 | `error: --fid-opt off keeps the program as written; it cannot go with --iropt or --size` |
| `--fid-opt off --size` | 1 | same error |

`--fid-opt off` means "emit the program as written", so any pipeline that
would transform it (`--iropt`, `--size`) is a contradiction and is refused
rather than silently ignored.

## Rules behind the matrix

- `--size` is a size-first *request*, not a hard guarantee: it sets `-Os`
  plus function sections and linker GC, but an explicit `--cc-opt <n>`
  overrides its optimization level, and introspection that has
  its own flag (`--debug`, `--profile`, `--leaks`) is never removed — the
  note says so instead of surprising the build.
- `--debug`/`-g` wins the optimization level over `--release` (`-O0`),
  because debug information is useless at `-O2`.
- Every flag is part of the build/cache key, so two combinations never
  share an artifact (checked by `om-c-prune-modes-check.sh`, OM59).

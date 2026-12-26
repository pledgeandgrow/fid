# Benchmarks

What we measure, how to reproduce it, and every result the repository has,
losses included (roadmap BM10, AD13). If a number here is wrong, or a rival
program is not the way a good programmer of that language would write it,
[open an issue](#corrections-welcome).

## What is measured

The programs live in [`bench/`](../bench/README.md), each written in Fides,
Rust, Zig, C++ and Go:

| Set | Programs |
|---|---|
| core (`./bench/run.sh`) | `fib` (fib(40)), `loop` (2 billion iterations of integer arithmetic), `sieve` (20M entries), `hashmap` (1M string keys inserted, then looked up) |
| game (`SUITE=game`, BM3) | binarytrees, fannkuch, fasta, knucleotide, mandelbrot, nbody, pidigits, regexredux, revcomp, spectral |
| work (`SUITE=work`, BM4) | compiler, fileread, hash, json, regex, sort, strings |

Every program prints one number; a language that prints a different one is
shown as `WRONG`, not timed. Fides is measured twice: native (`fid emit`:
pe_ir on Windows, the machine layer on Linux) and through C (`fid
ccompile`, `zig cc`). Rivals are built as their users ship them: `rustc -C
opt-level=3`, `zig build-exe -O ReleaseFast`, `clang++ -O2` (`zig c++` when
no Clang is on the PATH), `g++ -O2`, `go build`. Each is written in its own
idiom, not translated word for word (Rust's `vec![true; n]`, C++'s
`std::vector<bool>`, Fides's `Vec<u8>`). Zig has no `hashmap` and no
`strings` program.

Times are wall clock of the whole process (start-up included), in seconds.
Since Dec 4 (CN21) a cell is the **median** of the runs with their spread,
(slowest - fastest) / median; the tables before Dec 4 give the best run.
Binary size, startup and peak memory (BM7, `bench/size.sh`), compile speed
(BM6, `bench/compile-speed.sh`) and service throughput (BM5,
`bench/service/run.sh`) have their own scripts.

## How to reproduce

```bash
./bench/run.sh                    # core set, every language, 3 runs each
RUNS=5 ./bench/run.sh fib sieve   # some programs, 5 runs each
SUITE=game ./bench/run.sh         # or SUITE=work
FID=release/fid.exe bash bench/quiet-run.sh   # the scoreboard run
```

[bench/README.md](../bench/README.md) lists every script and its switches.
In short: `run.sh` checks that all languages print the same number, samples
how busy the machine is (`bench/quiet.sh`; `QUIET=refuse` will not time on a
busy machine), prints Markdown tables with the toolchain versions
(`bench/versions.txt` pins them) and writes JSON results;
`bench/compare.py` fails a Fides cell more than 5% slower than before beyond
the spreads (BM9); `bench/check.sh` and `bench/compile-check.sh` gate run
time and compile time against a baseline recorded on the same machine,
which `.github/workflows/bench.yml` runs base against head on one runner.

## Scoreboard

The current numbers: one quiet-machine run of the core, work and game sets
(`bench/quiet-run.sh`), naming the commit and the fid binary it measured.
The table between the two marker comments is written by
`bench/scoreboard.py` from `bench/run.sh` result files; do not edit it by
hand.

<!-- scoreboard:begin -->

No quiet-machine result file has been recorded yet: the newest numbers are
the Dec 2 (evening) tables under [Results](#results), from runs made before
the JSON results existed.

<!-- scoreboard:end -->

## Results

Newest first. `bench/history.sh` adds a run here as it is; the weekly Linux
runs are merged in by `bench/page-merge.sh` when the website is built.
Unless marked otherwise, runs were on one shared Windows 11 x64 machine
(AMD Ryzen 7 250, 8 cores / 16 threads), often busy with other builds:
compare the columns of one table, not tables of different days.

### Dec 25, 2026 — self-compile time and memory (16 cores, other programs running)

`fid emit compiler/main.fd`, compilers built through C at -O2, one or two
runs each; memory is the peak commit. The edit swaps two operands in one
function of `pe_ir_enc.fd`.

| Build | Before | After |
|---|---|---|
| no cache | 213-219 s, 4,119 MB | 112-116 s, 4,590 MB |
| no cache, one thread (`FID_PE_PAR=0`) | - | 120 s, 4,330 MB |
| empty cache | 234-268 s, 8,233 MB | 119 s, 4,924 MB |
| after the edit | 181 s, 10,366 MB | 77 s, 5,007 MB |

After: front end 21-24 s, lowering 15-17 s, mid-end 62-66 s (31 s after the
edit), native code 11-13 s (9 s). All builds of one source are the same
bytes. The two cache files take 191 MB.

Later the same day, with memory freed as the build goes (compiler-speed.md,
"What a build frees before it ends"). The machine was busier, so compare the
two columns, which ran in turn, and not the times above:

| Build | Before | After |
|---|---|---|
| no cache | 168 s, 4,592 MB | 149-153 s, 2,738-2,772 MB |
| no cache, one thread (`FID_PE_PAR=0`) | - | 173 s, 2,484 MB |
| empty cache | - | 155 s, 2,762 MB |
| after the edit | - | 91 s, 2,578 MB |

With lowered functions trimmed and the memory modes (Dec 25, one run each on a
busy machine, no cache, same bytes): the default, 8 threads, peaks at 2,426 MB
and `--memory=low`, one thread, at 2,102 MB. Code generation takes 28 s and
70 s; both builds took 302 s, because the stages that use one thread in either
mode varied by more than that.

### Dec 25, 2026 — reproducible stripped-hello language baseline (OM3)

`scripts/size/lang-baseline.sh` now gives both Fides lanes an explicit
`--target` (Windows `x86_64-windows`, Linux `x86_64-linux`) instead of relying
on host detection. Every available row below printed `hello` before and after
stripping. The full TSV, logs, binaries and generated tables are in
`build/size/lang-windows-2026-12-25/` and
`build/size/lang-linux-2026-12-25/`. A dash means that toolchain is not
installed on the measurement host, not a failed size run. The Linux Fides
lanes used the existing Windows `release/fid.exe` through the WSL/GCC adapter
in `build/om1-60/`; no compiler was rebuilt.

Windows 11 x64 (as built / stripped bytes):

| Language (mode) | As built | Stripped | Toolchain |
|---|---:|---:|---|
| Fides native | 233,964 | 233,964 | fid 0.8.9+dev |
| Fides via C | - | - | no Windows C compiler installed |
| C / C++ / Rust / Zig | - | - | toolchains not installed |
| Go | 2,493,952 | 1,657,344 | go1.27.3 windows/amd64 |

Linux x86_64 (as built / stripped bytes):

| Language (mode) | As built | Stripped | Toolchain |
|---|---:|---:|---|
| Fides native | 258,032 | 152,616 | fid 0.8.9+dev |
| Fides via C | 117,312 | 100,744 | fid 0.8.9+dev, GCC 13.3.0 |
| C (gcc -O2) | 15,960 | 14,472 | GCC 13.3.0 |
| C++ (g++ -O2) | 15,960 | 14,472 | G++ 13.3.0 |
| Rust (opt-level=3) | 13,249,280 | 375,192 | rustc 1.75.0 |
| Go / Zig / zig C / zig C++ | - | - | toolchains not installed |

The unusually large as-built Rust row includes the distribution's debug
information; `-C strip=symbols` is the comparable stripped row. These are
size measurements only, not performance rankings.

### Dec 5, 2026 — compiler memory, serialization and incremental-cache baseline (MM31/MM51/MM61/MM71/MM81)

Source inspection plus `scripts/mm-baseline.py` (same checked-in stage-0
binary; Windows peak commit charge, not RSS). This is a compiler-scalability
baseline, not a generated-code speed comparison. Full ownership tables:
[reference/memory-maturity-inventory.md](reference/memory-maturity-inventory.md).

Compiler-memory baseline (`bench/compile-mem-baseline.txt`, peak commit MB):

| Input / action | Peak MB |
|---|---:|
| `check compiler/main.fd` | 1,150 |
| `dump-c compiler/main.fd` | 3,220 |
| `emit compiler/main.fd` | 4,190 |
| `check` generated 100k lines | 556 |
| `dump-c` generated 100k lines | 755 |
| `emit` generated 100k lines | 1,723 |
| `check` generated 1M lines | 2,915 |
| `dump-c` generated 1M lines | 4,451 |

A separate native self-emit on Dec 4 took 499 s and peaked at 5.41 GiB of
commit. The high-water mark is serialization: an opt-in `dump-c` of
`compiler/main.fd` with `FID_IRCACHE` wrote 348,530,012 bytes in 10,640
entries and peaked at 13,251 MiB, against the 3,220 MB plain-`dump-c`
baseline. On hello the three IR-adjacent artifacts are 3.9 MB of lowered IR
(478 entries), 3.2 MB of iropt memo and 0.9 MB of machine-code cache beside a
418 KB executable.

Dynamic cache measurements on a uniform generated 100,000-line program
(1,897,159 bytes, cache-friendly rather than compiler-shaped):

| Measurement | Result | Meaning |
|---|---:|---|
| emit, cold | 27.1 s wall, 3,256 MiB peak | iropt is 21.4 s |
| emit, warm identical | 20.5 s wall, 2,971 MiB peak (0.75x cold) | machine cache 1,090 hits / 0 misses; native code 2,533 → 544 ms |
| emit, one-line edit | 16.5 s wall (0.61x cold) | machine cache re-emits only `main`; front end and lowering still run in full |
| emit, no-op | 0.42 s (0.016x cold) | whole-output stamp hit |
| hello emit, cold vs warm | 874 vs 926 ms | warm is slower: lowered-IR hits, but the iropt memo misses 124 functions and machine cache 237 |
| compiler `check`, cold import cache | 50.6 s wall, 1,552 MiB peak | imports 1,859 ms; 77 artifacts saved |
| compiler `check`, warm import cache | 49.5 s wall, 1,404 MiB peak | imports 547 ms; total time barely moves because later stages dominate |

The iropt memo reports the same 839 hits / 137 misses on an identical warm
run and on the one-line edit: the misses are a fixed unstable-key set, not
change-driven reuse. `serve-fncache-check.sh` also showed memory-cache
byte-instability in this tree. The correct conclusion is narrow: function
caches can absorb native emission, but cache composition—not any one
cache—decides whether incremental compilation is a win.

### Dec 4, 2026 — executable-size tooling and baseline (OM1–OM6)

Windows 11 x64, `build/r4/fid.exe` (`fid 1.0.0+dev`), zig 0.16.0 for the C
path. Detailed attribution and the 17-program corpus table:
[archive/perf/size-2026-12-04.md](archive/perf/size-2026-12-04.md).

For `om2_print` (hello):

| Lane | Bytes as built | Main attribution |
|---|---:|---|
| native PE (`fid emit`) | 228,856 | `.text` 194,560; runtime 106,580 bytes of code, core/std-lib 62,272, embedded address tables 21,193 |
| native ELF (`--target x86_64-linux`) | 415,984 | only 126,976 code; 198,040 metadata/debug, `.data` 90,968 |
| WebAssembly (`fid wasm`) | 177,898 | 169,899 code; runtime dominates at 161,911 |
| through C (zig cc) | 382,464 | whole runtime and most compiled core functions stayed linked in this baseline |

Across the 17-program corpus the exact as-built spans were 228,856–280,301
bytes on PE, 415,984–499,216 on ELF, 177,898–590,226 on wasm (two programs
not applicable), and 381,952–402,944 through C. Two runs gave identical
bytes on PE, wasm and C; three ELF programs differed by 80 bytes, within the
2% budget but not byte-reproducible.

The generated-C composition baseline for hello was 839,181 bytes / 28,388
lines: 419,372 bytes of C runtime, 366,789 of compiled Fides functions,
1,020 functions defined and only 127 reachable from `main`. At that point
174 compiled Fides functions (366,197 bytes of C) were kept alive only by
the `__p_fns` trace table. That finding motivated the OM31–OM42 pruning work
above; by the Dec 6 OM34 gate, pruned hello C was 680,798 bytes versus
1,595,998 unpruned.

Hello across languages on the same Windows machine, as built / stripped:
Fides native 228,856 / 215,040; Fides via zig cc 382,464 / 382,464; C gcc
59,164 / 19,456; Rust 125,952 / 125,952; Zig ReleaseSmall 484,352 /
484,352; Go 2,494,464 / 1,657,344. On Windows zig cc, rustc and zig keep
debug data in a PDB, so stripping does not shrink those binaries.

A Dec 6 follow-up measurement of the new mode is not directly comparable
with the Dec 4 corpus baseline because it used the final Windows C compiler
and the OM81 gate: `fid ccompile --size` produced an 89,088-byte hello
versus 138,240 bytes by default, with identical output, while keeping a
distinct artifact-cache key.

### Dec 2, 2026 (evening) — native code generation on a quiet machine: CN22–CN24, CN30–CN32

No other build ran (CPU 6 to 19% busy at the start of each run). Best of 5,
binaries run in turn. **A**: release/fid.exe (v0.8.8-unstable).
**N**: a one-stage build of the Dec 2 tree with the day's native-code
changes (tail calls that accumulate become loops, `math_sqrt` is `sqrtsd`
on pe_ir, `spec` no longer clones `Vec_get`/`set`/`len`/`push`, dead
allocas get no address). **O**: N with those changes off
(`FID_IROPT_OFF=tailacc,specvec FID_PE_OFF=sqrt,deadalloca`). Rust: rustc
1.97.0 -C opt-level=3. Every Fides binary printed the same as A's.

| Program | pe_ir A | O | N | N/A | Rust | N/Rust | `--nat` A | N | N/A | N/Rust | goal |
|---|---|---|---|---|---|---|---|---|---|---|---|
| fib | 0.547 | 0.542 | 0.252 | **0.46** | 0.180 | 1.40 | 0.523 | 0.296 | **0.57** | 1.65 | CN22: 1.25 |
| nbody | 1.292 | 1.289 | 1.115 | 0.86 | 0.160 | 6.97 | 1.013 | 1.011 | 1.00 | 6.28 | CN23: 1.5 |
| spectral | 0.218 | 0.212 | 0.211 | 0.97 | 0.160 | 1.32 | 0.627 | 0.621 | 0.99 | 3.83 | CN23: 1.5 |
| fannkuch | 4.285 | 4.205 | 3.634 | **0.85** | 1.829 | 1.99 | 4.675 | 4.472 | 0.96 | 2.44 | CN24: 1.5 |
| sieve | 0.126 | 0.127 | 0.128 | 1.02 | 0.045 (±1422%) | 2.8 | 0.731 | 0.120 | **0.16** | 2.5 | CN24: 1.5 |
| loop | 1.381 | 1.380 | 1.378 | 1.00 | 1.392 | 0.99 | 3.487 | 3.647 | 1.05 | 2.57 | CN24: 1.5 |
| regex | 2.632 | 2.475 | 1.299 | **0.49** | 0.489 | 2.66 | 1.782 | 1.299 | **0.73** | 2.65 | |
| json | 1.077 | 1.117 | 0.936 | 0.87 | 0.552 | 1.70 | 0.910 | 0.870 | 0.96 | 1.51 | |
| compiler | 0.405 | 0.405 | 0.344 | 0.85 | 0.202 | 1.70 | 0.434 | 0.302 | 0.70 | 1.67 | |

The other twelve programs time the same with A, O and N on both backends
(N/A 0.97 to 1.02).

pe_ir against C (CN30), N's `emit` over A's `ccompile` (zig cc -O2), best
of 5: compiler 1.66, fileread 3.99, hash 1.45, json 1.49, regex 1.66, sort
1.26, strings 1.73 (the goal: 1.15).

Profile-guided builds (CN32), N with and without `--profile-use`, best of
3: pe_ir pidigits 9.781 -> 6.711 s (**0.69**), the eight other game
programs 0.99 to 1.03; `--nat` nbody 0.94, mandelbrot 0.97, the rest 0.99
to 1.03. Same output everywhere.

What is left against Rust: fib keeps a frame (rbp and two callee-saved
registers saved around each call); nbody's `v.get(i)` / `v.set(i, x)` on
seven `Vec<f64>`s keep their header checks and their values in memory.

### Dec 2, 2026 — native code generation: CN22, CN23, CN24 (busy machine)

The same changes as the evening entry, first measured with other builds
running (spreads up to ±120%). B/A on pe_ir: fib 0.49, regex 0.57,
fannkuch 0.81, compiler 0.82, nbody 0.87, json 0.89; the other programs
0.96 to 1.05. The `--nat` sieve went from 0.840 to 0.151 s: A's build had
cloned the inner loop's `is.set(m, 0)` into a whole call per element.
Details in git history.

### Dec 2, 2026 — compile speed (CN35, busy machine)

`SIZES="hello 10000 100000" bash bench/compile-speed.sh` with a one-stage
development build of the Dec 2 tree (not the -O2 release build), load
average 7.8 to 12.6; rivals in debug mode; `change` is the build after a
one-line change, every cache warm. Every executable printed the same.

| Program | Build | fid check | Fides native | Fides via C | Rust | Go | Zig | C++ (Clang) | C++ (GCC) |
|---|---|---|---|---|---|---|---|---|---|
| hello (5 lines) | clean | 0.24 | 1.14 | 6.42 | 1.49 | 6.45 | 4.30 | 7.57 | 0.93 |
| 10000 (10002 lines) | clean | 0.95 | 5.35 | 18.51 | 1.56 | 1.11 | 3.22 | 1.01 | 1.34 |
| 10000 (10002 lines) | change | - | 4.88 | 16.58 | 0.89 | 1.22 | 3.02 | 0.90 | 1.12 |
| 100000 (100062 lines) | clean | 6.86 | 46.05 | 39.28 | 12.03 | 2.71 | 9.72 | 6.72 | 12.57 |
| 100000 (100062 lines) | change | - | 48.16 | 40.18 | 7.18 | 2.56 | 10.84 | 8.61 | 13.06 |
| 1000000 (1000662 lines), release/fid.exe | clean | 37.62 | not run (about 14 GB of memory) | not run | | | | | |

At 100k lines `fid check` is within 3x of Rust and Zig (6.9 s; 3.2 s with
release/fid.exe, 2.0 s of it without the lock-check lowering CN34
removed); the native build is not (46 s, 3x Zig, 10x Go), iropt being 80%
of it. Details: [compile-speed-2026-12-02.md](archive/perf/compile-speed-2026-12-02.md).

### Dec 2, 2026 — big integers, k-nucleotide, sort, file reading, string building (CN25–CN29, busy machine)

Five programs before and after the day's standard-library changes, built by
the same compilers (C and pe_ir by release/fid.exe, `--nat` by a build of the
Dec 2 tree), best of 5, load 74–91%: the rows compare with each other.
Every program printed the same number as the rivals.

| Program | Before C / pe_ir / --nat | After C / pe_ir / --nat | Rust | Zig | C++ (Clang) | Go |
|---|---|---|---|---|---|---|
| pidigits | 16.06 / 32.61 / 50.62 | 1.17 / 1.82 / 1.15 | 2.45 | 2.37 | 9.59 | 1.50 |
| knucleotide | 1.92 / 5.64 / 4.08 | 1.18 / 2.79 / 2.78 | 0.79 | 0.45 | 1.03 | 0.63 |
| sort | 1.83 / 4.20 / 5.09 | 0.21 / 0.23 / 0.24 | 0.21 | 0.62 | 0.49 | 0.49 |
| fileread | 0.49 / 1.79 / 1.37 | 0.54 / 1.59 / 1.30 | 0.24 | 0.23 | 0.25 | 0.24 |
| strings | 0.30 / 0.52 / 0.50 | 0.19 / 0.26 / 0.27 | 0.19 | - | 0.17 | 0.20 |

What changed:

- **pidigits** (`stdlib/bigint.fd`): base 2^30 limbs (were 10^9), limb
  loops through the buffer's address and `@wrapping`, an O(1) quotient when
  the top limbs fix it (`bi_quot_top`), and in-place functions
  (`bigint_mul_i64_in`, `bigint_add_mul_i64_in`, `bigint_copy_in`,
  `bigint_add_in`, `bigint_sub_in`), which the benchmark now uses as the
  rivals update theirs in place.
- **knucleotide** (`stdlib/core.fd`): integer-key maps probe in one function
  (`hm_int_fast_find`, `hm_int_fast_put`). At that date `m.insert(key,
  m.get_or(key, 0) + 1)` still probed twice (Rust uses `entry`); the FC119
  lowering now merges that pair into one `HashMap_upsert_slot_i` call
  (`compiler/lower.fd`).
- **sort** (`vec_raw_sort`): a radix sort from 512 elements, 8 bits a pass
  over only the bytes in which the words differ; heapsort below.
- **strings** (`StringBuilder`): `append_int` and `append_char` write into
  the builder's buffer (`sb_room`, `sb_put_int`, `sb_put_byte`).
- **fileread**: `String_byte_at` checks a headered string in one short
  body; the native backends still call it for every byte.

### Nov 30, 2026 — default, Benchmarks Game and real work sets (busy machine)

All three sets in one night with a fid built natively from the Nov 29 tree
(the v0.8.8-unstable compiler less the day's fixes). Rivals: rustc 1.97.0,
zig 0.16.0, clang++ 21.1.0, g++ 15.2.0, go 1.27.3. Best of 5 (default) or
3 (game, work), ± the spread. Load average 1.4 to 6.3: differences under
~20% are noise. The newest full comparison with every rival.

| Benchmark | Fides native | Fides via C | Rust | Zig | C++ (Clang) | C++ (GCC) | Go |
|---|---|---|---|---|---|---|---|
| fib | 0.83 ±2% | 0.62 ±26% | 0.42 ±67% | 0.44 ±41% | 0.45 ±59% | 0.34 ±57% | 0.60 ±12% |
| hashmap | 1.59 ±16% | 1.01 ±18% | 0.95 ±17% | - | 0.73 ±28% | 0.94 ±6% | 0.65 ±17% |
| loop | 1.63 ±4% | 1.81 ±9% | 1.61 ±9% | 1.82 ±10% | 1.91 ±11% | 1.79 ±4% | 1.63 ±12% |
| sieve | 0.35 ±17% | 0.29 ±21% | 0.30 ±245% | 0.28 ±54% | 0.28 ±39% | 0.28 ±48% | 0.28 ±37% |
| binarytrees | 0.76 ±9% | 0.51 ±16% | 1.09 ±33% | 0.36 ±24% | 0.67 ±13% | 0.64 ±19% | 0.41 ±4% |
| fannkuch | 4.50 ±4% | 2.44 ±6% | 2.08 ±7% | 2.63 ±2% | 2.46 ±15% | 2.04 ±5% | 2.05 ±7% |
| fasta | 0.55 ±23% | 0.53 ±20% | 0.45 ±35% | 0.51 ±4% | 0.44 ±56% | 0.46 ±22% | 0.44 ±28% |
| knucleotide | 3.79 ±5% | 1.49 ±52% | 0.59 ±34% | 0.52 ±35% | 0.61 ±59% | 0.43 ±13% | 0.59 ±41% |
| mandelbrot | 1.10 ±16% | 0.94 ±15% | 0.93 ±18% | 0.94 ±1% | 0.93 ±27% | 0.98 ±4% | 1.05 ±6% |
| nbody | 1.51 ±9% | 1.20 ±11% | 0.37 ±26% | 0.34 ±26% | 0.43 ±29% | 0.45 ±35% | 0.52 ±10% |
| pidigits | 20.66 ±2% | 10.25 ±1% | 2.50 ±11% | 2.32 ±4% | 6.77 ±4% | 1.95 ±7% | 1.46 ±15% |
| regexredux | 1.29 ±24% | 0.92 ±5% | 0.65 ±48% | 0.77 ±11% | 0.68 ±51% | 0.64 ±9% | 0.79 ±28% |
| revcomp | 0.61 ±28% | 0.51 ±25% | 0.54 ±48% | 0.46 ±14% | 0.47 ±80% | 0.50 ±4% | 0.55 ±55% |
| spectral | 0.47 ±18% | 0.49 ±24% | 0.43 ±15% | 0.37 ±47% | 0.38 ±40% | 0.42 ±2% | 0.38 ±39% |
| compiler | 0.59 ±5% | 0.41 ±6% | 0.40 ±23% | 0.41 ±14% | 0.43 ±73% | 0.38 ±9% | 0.35 ±48% |
| fileread | 1.78 ±9% | 0.58 ±33% | 0.36 ±96% | 0.32 ±19% | 0.37 ±121% | 0.32 ±20% | 0.38 ±31% |
| hash | 0.59 ±28% | 0.53 ±35% | 0.41 ±94% | 0.42 ±16% | 0.39 ±61% | 0.42 ±32% | 0.40 ±24% |
| json | 1.33 ±15% | 0.94 ±7% | 0.78 ±18% | 0.92 ±10% | 0.85 ±44% | 0.82 ±3% | 0.78 ±20% |
| regex | 2.65 ±7% | 1.05 ±4% | 0.71 ±13% | 0.86 ±1% | 0.77 ±40% | 0.91 ±3% | 0.70 ±20% |
| sort | 2.51 ±3% | 1.45 ±15% | 0.31 ±289% | 0.66 ±11% | 0.52 ±95% | 0.47 ±18% | 0.54 ±31% |
| strings | 0.63 ±21% | 0.42 ±16% | 0.29 ±70% | - | 0.27 ±106% | 0.34 ±28% | 0.35 ±47% |

Geometric mean of the time against Rust's over the 21 programs (Zig over
its 19):

| Fides native | Fides via C | Rust | Zig | C++ (Clang) | C++ (GCC) | Go |
|---|---|---|---|---|---|---|
| 2.09 | 1.42 | 1.00 | 1.00 | 1.06 | 0.98 | 0.98 |

Through C, Fides was within the noise of the others on loop, sieve, fasta,
mandelbrot, revcomp, spectral, compiler and hashmap; the native backend was
about twice Rust's time overall. The large losses (pidigits, nbody,
knucleotide, sort, native regex and fileread) are what the Dec 2 entries
above work on.

### Nov 27, 2026 — compile time, Nov 25 tree against Nov 27 tree (busy machine)

Both compilers built with gcc -O2: `emit hello --no-cache` 891–1,441 ms
(Nov 25 tree: 997–1,445), `emit --debug hello` 767 ms total (898), self
`dump-c compiler/main.fd` 43.5 s (typecheck 4.9, mono 0.2, lowering 11.8,
C generation 14.9). Details: [compile-time-2026-11-27.md](archive/perf/compile-time-2026-11-27.md).

### Nov 22, 2026 — allocator: heaps, owner return, uninitialized blocks (RT8, C path)

`bash bench/alloc/run.sh`, medians of 5–7, ms, zig cc -O2, mimalloc 2.3.2,
load 30–60%. fid's `p_malloc` (zeroed) / `__p_malloc_uninit` against
`mi_malloc` / `mi_zalloc`:

| program | fid | fid uninit | mi | mi-z |
|---|---|---|---|---|
| small | 271 | 148 | 147 | 453 |
| churn | 192 | 120 | 126 | 614 |
| threads | 127 | 53 | 89 | 330 |
| sizes | 1,916 | 212 (sizes_uninit) | 308 (267) | 5,496 |
| large | 1,387 | - | 364 | 5,905 |

Without the zeroing fid is at or below `mi_malloc`; with it 1.4–1.8x
`mi_malloc` on the small-block programs and 1.7–10x faster than
`mi_zalloc`; sizes and large are the zeroing itself. The Nov 17 run (before
the per-thread heaps) had fid 0.3–0.9x `mi_zalloc`.

### Nov 17, 2026 — Benchmarks Game set (BM3, busy machine)

The first run of `SUITE=game` (stage-0 fid of Nov 16): every language
printed the same values (the last four also checked by
`bench/game/reference.py`). Worst losses then: pidigits 65 s (11–18x the
rivals), knucleotide natively 11 s (4–7x), nbody and spectral natively 3–9x.

### Nov 17, 2026 — real work (BM4, busy machine)

The first run of `SUITE=work`: through C, Fides level with the rivals on the
compiler and JSON programs, 1.2x on hashing, 1.5x on regex, 2–4x on string
building, 3x on file reading, 5x on sorting; native slower than C on every
program.

### Nov 17, 2026 — binary size, startup and peak memory (BM7, busy machine)

`bench/size.sh`: Fides native made the smallest executables (hello 40 KB;
through C 317 KB, Rust 123 KB, Go 2,436 KB), started as fast as Zig (hello
12.5 ms against 13.0 Zig, 16.8 Rust) and used rivals' peak memory except on
`hashmap` (114 MB against 78 MB for C++). The first run (Nov 16):
[size-2026-11-16.md](archive/perf/size-2026-11-16.md); the size tooling and
corpus baseline of Dec 4 (OM1–OM6):
[size-2026-12-04.md](archive/perf/size-2026-12-04.md).

### Nov 17, 2026 — JSON scanning (SL6, busy machine)

`bench/json/json_bench.fd` on a 5.9 MB document: the 256-byte class table
and plain-string table made `json_is_valid` 6–8x faster natively (to
83–89 MB/s) and 5x through C (411–466 MB/s); words-at-a-time string scanning
(`j_plain_words`) reaches 0.9–1.5 GB/s natively and 3.3–5.1 GB/s through C
on long strings. The glTF and Tiled loaders index their JSON once.

### Nov 16–17, 2026 — runtime memory routines (OP23, busy machine)

`bash bench/memops/run.sh`: 64 passes over 1 MB. pe_ir uses msvcrt's
`memchr`/`memcmp`/`memcpy`: 36–61x the program's byte loop. The machine
layer's own word loops (`--nat`), after reading words through pointers on
Nov 17: memchr 31.4 ms, memcmp 12.0, memcpy 8.2 (6x the Nov 16 runtime),
strcmp 76.0, strhash 29.1; still several times msvcrt's vector code.

### Nov 17, 2026 — idle connections (RT11, WSL2 kernel 6.6, C path)

One task per connection, parked on epoll (`bench/idle/run.sh`): 4.64 KB
resident per connection, flat from 1k to 500k; an idle ping 0.10 ms (p50)
at 1k and at 500k; stopped at 589,808 connections by `vm.max_map_count`.
Details: [rt11-idle-connections.md](archive/perf/rt11-idle-connections.md).

### Nov 16, 2026 — compile speed and service benchmarks (busy machine)

Compile speed (BM6), a one-stage build of the Nov 16 tree: at 100k lines
`fid check` 70 s and the native build 327 s, 15–95x the rivals' debug
builds; at 1M lines (Nov 17) `fid check` took 3,422 s and the native build
was stopped after 5.5 h. The Dec 2 entry above is the same script on a
later compiler. Service (BM5, client on the same machine, requests per
second): Fides via C 16,041 plaintext / 14,402 json, Go 13,188 / 11,800,
Node 14,686 / 13,008; the Python client is the limit at these rates. The 5%
gate (BM9, `scripts/bench-noise-check.sh`) on an unchanged compiler: no
false failure in two rounds.

### Nov 15, 2026 (busy machine)

Core set through C only (that day's `fid emit` did not build): fib 1.07 s
(Rust 0.66), hashmap 0.87 (1.82), loop 4.95 (3.94), sieve 0.37 (0.28).

### Nov 3, 2026

Core set: through C, Fides was within 20% of Rust on `loop` and faster on
`hashmap`; native output was 2–3x slower than through C (no optimizer in the
native backend yet) and native `hashmap` was quadratic.

### Nov 2, 2026

The first scoreboard, Fides and Rust only: fib 1.34 s native / 0.81 via C /
0.53 Rust; Rust's own `loop` took 5.36 s here and 3.21 s a day later on the
same laptop.

## Other measurements

These have no rival measured beside them.

- **Self-compile**: `fid dump-c compiler/main.fd` 43.5 s (Nov 27, compiler
  built with gcc -O2); `fid emit compiler/main.fd` (the native fixpoint path)
  499 s on Dec 4 under parallel load, peak commit 5.41 GiB. History:
  [selfhost.md, Numbers](reference/selfhost.md#numbers).
- **Compile-time baselines** per stage (`bench/compile-baseline.txt`,
  `scripts/compile-gate.baseline`) are gate baselines for the machine that
  recorded them, not comparisons.
- **HashMap control bytes** (RT4, Nov 17, C path): one control byte per
  slot, probed 8 at a time (SWAR). Misses cost about a quarter to a half
  (3 x 2M integer misses 205 ms against 865 ms slot by slot), maps that fit
  in cache hit at the same speed, and on maps larger than the caches
  inserts are about 15% slower and hits within 10% (one more memory region
  per probe). A 16-lane SSE2 probe gained nothing measurable, so pe_ir and
  nat_ir have none. `HM_CTRL_ON` stays on: a compiler's maps are small with
  many misses. Flood defense: a map takes a random seed only after an insert
  lands 512 slots past its home group (30,000 colliding keys: 8 ms with it,
  1,622 ms without; `test_stdlib_hashmap_flood.fd`); ordinary maps stay
  unseeded so slot order, and the fixpoint, do not change between runs. The
  keyed string hash is FNV-1a from the seed, not a keyed PRF.
- **Memory returned to the system** (RT7): the C runtime maps 4 MB arena
  chunks and blocks over 1 MB as their own pages, and past 8 MB on a
  thread's free lists unmaps empty chunks and decommits the inside of free
  blocks of 256 KB or more; an ended thread hands its lists to a pool.
  The machine-layer runtime (`stdlib/linux_runtime/base.fd` `pe_trim`) and
  pe_ir's (`stdlib/pe_runtime/conc.fd`) do the same; `FID_MEM_RETURN=0`
  turns trimming off. `p_mem_resident()` gives the resident bytes (-1 where
  unknown). Measured Nov 17 (`test_mem_return.fd`, C path): 100 MB of 32 KB
  strings freed falls to 19 MB resident (100 MB with trimming off); an
  8-thread stress harness ended at 4–6 MB on Windows and about 45 MB on
  Linux, against 803 MB on Linux with trimming off.
- **Serverless cold start** (F32): `fid emit|ccompile handler.fd --entry
  <handler>` builds a program that answers one request (`argv[1]` or one
  stdin line) with the handler's result; `@serverless` checks the handler
  can run cold. `RUNS=200 bash bench/coldstart.sh` times first byte against a
  C handler. Preliminary (Nov 17, busy, an emulated `--entry`): every build
  starts in 8–14 ms at best, nearly all Windows process creation; the native
  image is 46 KB against 191 KB for the C handler and 344 KB through C. The
  quiet-machine run on Windows and Linux is still to be made.
- **LLM weight load** (AI48): Qwen2.5-0.5B-Instruct (630M f32 weights) from
  safetensors through C: one `Vec<f32>` arena 42.0 s and 5.76 GiB peak
  working set; the packed arena (two f32 per word) 29.8–43.9 s and 3.35 GiB.
  Warm-cache samples on a busy machine, not a controlled benchmark:
  `FIDES_BENCH_MODEL=<dir> fid ccompile tests/ml/bench_llm_arena.fd`.
- **HTTP server** (`stdlib/http.fd`, release I4/I6): flat memory under a
  30-minute socket soak, 10.1 million requests at 6.0 MB
  ([soak-http.md](verification/soak-http.md)).

## Known weak spots

Losses are part of the results (Dec 2 numbers, pe_ir, against Rust):

- `nbody` 7x and `spectral` on `--nat` 3.8x: `Vec<f64>` element accesses
  keep their checks and their values in memory.
- `fannkuch`, `sieve`, `regex` 2–2.8x; `fib` 1.4x: Fides checks every
  addition for overflow and keeps a full frame per call.
- Native output is still slower than through C on the work programs
  (1.3–4x; `fileread` 4x: a call per byte).
- `knucleotide` 1.5–3.5x: two map lookups per k-mer where Rust uses `entry`
  (FC119 later merges `insert(get_or(k, d) + x)` into one
  `HashMap_upsert_slot_i` probe).
- Compile speed: a native build of 100k lines is 3–10x the rivals' debug
  builds, and 1M lines does not fit in memory.

## Corrections welcome

Benchmarks are easy to get wrong. If you find a rival program that is slower
than its language allows, a flag a real user would set, a Fides program that
cheats, a number we cannot reproduce, or a machine where the picture is
different, please open an issue at
<https://github.com/pledgeandgrow/fid/issues> with:

- the program and the change (or a pull request against `bench/`);
- the output of `./bench/run.sh` before and after, with the versions it
  prints, your OS and CPU, and whether the machine was otherwise idle.

A corrected rival replaces ours, and the next results table here says so. A
result that makes Fides look worse is as welcome as one that makes it look
better.

# Benchmarks

What we measure, how to reproduce it, and every result the repository has,
losses included (roadmap BM10, AD13). If a number here is wrong, or a rival
program is not the way a good programmer of that language would write it,
[open an issue](#corrections-welcome).

## What is measured

Four programs, each written in Fid, Rust, Zig, C++ and Go, in
[`bench/`](../bench/README.md):

| Program | What it measures | Prints |
|---|---|---|
| `fib` | Recursive calls: `fib(40)` | 102334155 |
| `loop` | Integer arithmetic in a counted loop, 2 billion iterations | one sum |
| `sieve` | A 20-million-entry array, written and read in loops | the number of primes below 20M |
| `hashmap` | One million string keys inserted, then looked up | a sum |

Each program prints one number; a language that prints a different number is
shown as `WRONG`, not timed. Fides is measured twice: native (`fid emit`, the
compiler's own Windows backend, no C compiler) and through C (`fid ccompile`,
`zig cc`). The rivals are built as their users ship them: `rustc -C
opt-level=3`, `zig build-exe -O ReleaseFast`, `clang++ -O2` (a real Clang
when one is on the PATH, `zig c++` otherwise), `g++ -O2` when GCC is on the
PATH, `go build`. Each rival is written in its own idiom, not translated word for word
(Rust's `vec![true; n]`, C++'s `std::vector<bool>`, Go's `[]bool`, Fides's
`Vec<u8>`). Zig has no `hashmap` program yet.

Times are wall clock, best of N runs (the median of N since Dec 4), of the whole process (start-up
included), in seconds.

Real work (BM4: sorting, string building, hashing, a small compiler, JSON,
regex, file reading; `SUITE=work ./bench/run.sh`) is in the Nov 17 entry of
[Results](#results), and so is the Benchmarks Game set (BM3, `SUITE=game
./bench/run.sh`, ten programs). Compile speed at 10k–1M lines against
the rivals (BM6) and service benchmarks with the client on the same machine
(BM5) are in the Nov 16–17 entries; spreads are reported since Nov 17. Not
here yet: a service client on another machine, and Linux runs (BM8:
verify-weekly.yml runs `bench/run.sh` on Linux and pages.yml merges its
runs into the published page; none is in this file). Binary size, startup and peak
memory (BM7, `bench/size.sh`) are in the Nov 17 entry of
[Results](#results).

## How to reproduce

```bash
./bench/run.sh                    # every program, every language, 3 runs each
RUNS=5 ./bench/run.sh fib sieve   # some programs, 5 runs each
FID=release/fid.exe ./bench/run.sh
FID=release/fid.exe bash bench/quiet-run.sh   # the scoreboard run (below)
```

Since Dec 4 (CN21) a cell of `run.sh` is the **median** of the runs and
their spread, (slowest - fastest) / median; a spread over 10% is flagged
`!` (`STAT=best` gives the fastest run, as the tables before Dec 4 do).
`run.sh` samples the share of CPU busy (`bench/quiet.sh`: `/proc/stat` on
Linux, the processor counter on Windows, `top` on macOS) before the first
program, before each row and after the last, never while one of its own
programs runs, and names what else was running. `QUIET=mark` (default)
marks a busy run; `QUIET=refuse` does not start while more than
`QUIET_MAX_PCT` (20) percent is busy and exits 3 when the machine became
busy during the run. Every run also writes its results as JSON
(`bench/out/results-<set>.json`, or `RESULTS=`): each run's time, the
median and spread, the commit, the fid binary's SHA-256, `fid version`, the
toolchains and the load samples. `python3 bench/compare.py old.json
new.json` fails when a Fides cell is more than 5% slower than the old one
beyond the larger of the two spreads (BM9); `python3 bench/scoreboard.py
<set>.json ...` writes the [Scoreboard](#scoreboard) from result files
(quiet runs only, unless `--allow-busy`). `bench/quiet-run.sh` does all of
it for the core, work and game sets with `QUIET=refuse` and 5 runs.

`run.sh` builds every program (`bench/out/`), checks that all languages print
the same number, and prints a Markdown table with the toolchain versions. A
missing toolchain shows as `-`; a run over `LIMIT` seconds (default 120) as
"over 120 s". It needs Bash (Git Bash on Windows), `zig` 0.16 (for `zig cc`,
Zig and the C++ fallback), and `rustc`, `clang++`, `g++` and `go` for those
columns. `bench/versions.txt` pins the versions.

`./bench/check.sh` measures the Fides programs only (`bench/fides/*.fd` and,
since Dec 2, the rows `ROWS` names: by default `game/fides/pidigits.fd`, the
big-integer row of CN26) and fails when one is more
than `LIMIT_PCT` (default 10) percent slower than `bench/baseline.txt`
(`--save` records it; the file is not in the repository: a baseline is only
meaningful on the machine that recorded it). `bench/compile-check.sh` and
`scripts/compile-gate.sh` do the same for the compiler's per-stage times
(`fid emit --time`). The CI workflow `.github/workflows/bench.yml` builds the
base commit's and the head's compiler on one runner and runs both checks;
its results are not kept in the repository.

## Scoreboard

The current numbers: one quiet-machine run of the core, work and game sets
(`bench/quiet-run.sh`), naming the commit and the fid binary it measured.
The table between the two marker comments is written by
`bench/scoreboard.py` from `bench/run.sh` result files; do not edit it by
hand. Older runs, kept as they were, are under [Results](#results).

<!-- scoreboard:begin -->

No quiet-machine result file has been recorded yet: the newest numbers are
the Dec 2 (evening) tables under [Results](#results), from runs made before
the JSON results existed.

<!-- scoreboard:end -->

## Results

### Dec 2, 2026 (evening) — native code generation on a quiet machine: CN22–CN24, CN30–CN32

No other build ran (CPU load 6 to 19% at the start of each run, one
`fid lsp` idle). Every program built from the working tree's standard
library at the repository root, run in turn (A, O, N, ... per run),
best of 5, ± the spread (the first run of each binary is cold, which is
most of the larger spreads). **A**: release/fid.exe (v0.8.8-unstable,
187310fe+changes). **N**: build/perf-cg/fid-cg3.exe, one stage from A
of the Dec 2 working tree (53c6e0cf+changes, with this day's native-code
changes; `scripts/build-selfhost.sh`, 16 units at -O1). **O**: N with
those changes switched off (`FID_IROPT_OFF=tailacc,specvec
FID_PE_OFF=sqrt,deadalloca`), so N/O is what they do alone. Rust: rustc
1.97.0 -C opt-level=3, same session. Every Fides binary printed the same
as A's.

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

The other twelve programs (binarytrees, fasta, fileread, hash, hashmap,
knucleotide, mandelbrot, pidigits, regexredux, revcomp, sort, strings)
time the same with A, O and N on both backends (N/A 0.97 to 1.02).

pe_ir against through C (CN30), N's `emit` against A's `ccompile` (zig
cc -O2), best of 5: compiler 0.321 / 0.193 = 1.66, fileread 1.305 /
0.327 = 3.99, hash 0.365 / 0.251 = 1.45, json 0.954 / 0.639 = 1.49,
regex 1.300 / 0.785 = 1.66, sort 0.111 / 0.088 = 1.26, strings 0.152 /
0.088 = 1.73 (the goal: 1.15). The C is A's and not N's: the working
tree's C generator (codegen_c.fd, not part of these changes) now pushes
and pops a trace frame and stores the line at every call
(`__p_trace_push`), and N's `ccompile` builds are 1.6 to 2.4x slower
than A's (fib 0.372 -> 0.838, loop 1.60 -> 2.62, regex 0.78 -> 1.87),
which would make pe_ir look faster than C on most programs. `ccompile`
also takes gcc ahead of zig cc when gcc is on the PATH: the WinLibs gcc
build of fib runs 3.06 s.
Dec 3: the trace frames are written only with `-g` now (CN73), and a
fid built from the tree (build/tf-fix) builds through C as fast as A
again, best of 3: fib 0.322 s (A 0.379, N 0.858), loop 1.696 s (A 1.611,
N 2.733), same output.

Profile-guided builds (CN32), N, the profiles trained earlier on small
inputs (`fid run --profile`), each program built with and without
`--profile-use`, in turn, best of 3. pe_ir: pidigits 9.781 -> 6.711 s
(**0.69**, spreads 3 to 4%), binarytrees 1.01, fannkuch 1.01, fasta
0.99, knucleotide 0.99, mandelbrot 1.00, nbody 1.00, revcomp 1.00,
spectral 1.03. `--nat`: nbody 0.94, mandelbrot 0.97, every other 0.99 to
1.03 (pidigits 6.955 -> 6.873). Every output the same. (This pidigits
is the program as trained, the copy of the morning; the bench file has
since changed.)

### Dec 2, 2026 — native code generation: CN22, CN23, CN24 (busy Windows machine)

Two compilers, each program built by both from the same source with the
standard library of HEAD (53c6e0cf), run in turn (A, B, A, B, ...),
best of 5, ± the spread. **A**: release/fid.exe (v0.8.8-unstable,
187310fe+changes). **B**: build/perf-cg/fid-cg1.exe, HEAD plus this day's
native-code changes only (one stage from A, `scripts/build-selfhost.sh`,
16 units at -O1 and -O0): accumulating tail calls become loops (CN22,
iropt.fd `iro_tailcalls`), `math_sqrt` is `sqrtsd` on pe_ir (CN23,
`peir_is_c_sqrt`), the `spec` pass no longer clones Vec_get / Vec_set /
Vec_len / Vec_push, which the backends expand at the call site by name
(CN24, `iro_spec_backend_inline`: `v.get(0)` had become a whole call to
`Vec_get_sc2_0`), and pe_ir gives an `Alloca` nothing reads no address
(`deadalloca`). build/perf-cg/fid-cg2.exe, the same plus the fix of a
wrong loop the first version made of `return f(n - 1) + n` (a parameter
read on the add), emits fib, fannkuch and nbody byte for byte as B did.
Other compiler builds ran on the machine the whole time:
spreads up to ±120%, so only differences well past them count. pidigits
is left out (bench/game/fides/pidigits.fd now calls bigint functions
HEAD's library does not have). Every program printed the same with A and
B.

| Program | pe_ir A | pe_ir B | B/A | `--nat` A | `--nat` B | B/A |
|---|---|---|---|---|---|---|
| fib | 0.607 ±34% | 0.297 ±77% | **0.49** | 0.564 ±22% | 0.319 ±34% | **0.56** |
| regex | 2.602 ±13% | 1.482 ±23% | **0.57** | 2.055 ±5% | 1.468 ±18% | **0.71** |
| compiler | 0.394 ±69% | 0.324 ±84% | 0.82 | 0.442 ±40% | 0.302 ±64% | **0.68** |
| fannkuch | 5.653 ±6% | 4.557 ±5% | **0.81** | 4.402 ±6% | 4.310 ±5% | 0.98 |
| nbody | 1.439 ±23% | 1.258 ±31% | 0.87 | 1.084 ±23% | 1.107 ±16% | 1.02 |
| json | 1.233 ±19% | 1.096 ±7% | 0.89 | 1.001 ±25% | 0.914 ±21% | 0.91 |
| sieve | 0.160 ±121% | 0.156 ±118% | 0.97 | 0.840 ±21% | 0.151 ±113% | 0.18 |
| binarytrees | 0.634 | 0.643 | 1.01 | 0.848 | 0.868 | 1.02 |
| fasta | 0.357 | 0.360 | 1.01 | 0.468 | 0.466 | 1.00 |
| fileread | 1.717 | 1.754 | 1.02 | 1.241 | 1.218 | 0.98 |
| hash | 0.407 | 0.401 | 0.99 | 0.446 | 0.451 | 1.01 |
| hashmap | 1.622 | 1.574 | 0.97 | 1.366 | 1.425 | 1.04 |
| knucleotide | 4.572 | 4.806 | 1.05 | 2.981 | 2.781 | 0.93 |
| loop | 1.567 | 1.556 | 0.99 | 4.067 | 4.074 | 1.00 |
| mandelbrot | 0.957 | 0.951 | 0.99 | 1.706 | 1.708 | 1.00 |
| regexredux | 1.206 | 1.189 | 0.99 | 1.033 | 1.086 | 1.05 |
| revcomp | 0.435 | 0.435 | 1.00 | 0.551 | 0.561 | 1.02 |
| sort | 3.178 | 3.064 | 0.96 | 3.782 | 4.045 | 1.07 |
| spectral | 0.231 | 0.232 | 1.00 | 0.680 | 0.676 | 0.99 |
| strings | 0.372 | 0.384 | 1.03 | 0.374 | 0.375 | 1.00 |

(The `--nat` sieve row is the same cause: A's `--nat` build had cloned
`is.set(m, 0)` of the inner loop into `Vec_set_sc3_0`, a whole call per
element; B's has no clone. A's pe_ir build had none, so its row does not
move.)

Against Rust (rustc 1.97.0 -C opt-level=3) and through C (`fid ccompile`,
zig cc), with B, interleaved best of 7 (Rust) and 5 (C), same session:

| Program | Rust | B pe_ir | ratio | B `--nat` | ratio | CN goal |
|---|---|---|---|---|---|---|
| fib | 0.183 ±93% | 0.268 ±5% | 1.47 | 0.315 ±5% | 1.67 | CN22: 1.25 |
| loop | 1.423 ±7% | 1.419 ±5% | 1.00 | 3.461 ±15% | 2.32 | CN24: 1.5 |
| sieve | 0.061 (±1328%) | 0.145 ±16% | 2.4 | 0.132 ±17% | 2.1 | CN24: 1.5 |
| fannkuch | 1.905 ±9% | 4.211 ±14% | 2.21 | 4.232 ±48% | 2.23 | CN24: 1.5 |
| nbody | 0.164 ±25% | 1.171 ±2% | 7.15 | 1.090 ±2% | 6.28 | CN23: 1.5 |
| spectral | 0.165 ±30% | 0.225 ±6% | 1.36 | 0.674 ±2% | 3.90 | CN23: 1.5 |

| Work program | through C | A pe_ir | A/C | B pe_ir | B/C |
|---|---|---|---|---|---|
| compiler | 0.201 | 0.383 | 1.91 | 0.326 | 1.62 |
| fileread | 0.370 | 1.623 | 4.39 | 1.608 | 4.24 |
| hash | 0.251 | 0.395 | 1.57 | 0.389 | 1.55 |
| json | 0.703 | 1.180 | 1.68 | 0.997 | 1.49 |
| regex | 0.837 | 2.484 | 2.97 | 1.372 | 1.68 |
| sort | 1.224 | 2.642 | 2.16 | 2.577 | 2.18 |
| strings | 0.197 | 0.379 | 1.92 | 0.372 | 1.91 |

What it says: fib natively is twice as fast (the recursion `fib(n - 1) +
fib(n - 2)` keeps one call and loops for the other, as LLVM does for Rust;
here only because every added value is provably >= 0, so a checked add
overflows in the new order exactly when it did in the old), but still
1.47x Rust on pe_ir: the rest is the frame (rbp, two callee-saved
registers saved and restored around each call, 0xc0 bytes of frame).
regex, json, compiler and fannkuch lose the `Vec_get_sc2_0` calls. nbody
gets sqrtsd but stays 6-7x Rust: every `v.get(i)` / `v.set(i, x)` of its
seven `Vec<f64>`s keeps its header checks and its values in memory, where
Rust keeps five bodies in registers. Reproduce: build both sets with
`fid emit` / `fid emit --nat` and time them in turn (the scripts used are
plain loops over bench/*/fides/*.fd).

### Dec 2, 2026 — big integers, k-nucleotide, sort, file reading, string building (CN25–CN29, busy Windows machine)

Five programs before and after the day's standard-library changes, built
by the same compilers: through C and `emit` (pe_ir) by `release/fid.exe`
(the v0.8.8-unstable build of Nov 30, `187310fe+changes`), `--nat` by a fid
built from the Dec 2 tree (`build/noleak/fid.exe`, `53c6e0cf+changes`;
`release/fid.exe`'s `--nat` cannot link the tree's Linux runtime, which
calls `nat_panic_hook`). "Before" is the stdlib of the morning (the
binaries built at 10:00), "after" the stdlib at 11:15; `zig cc` at -O2.
The rivals are the Nov 30 binaries in `bench/out/`. Best of 5, the
programs of a row run in turn, wall clock in seconds; Windows 11, load
74–91% (other sessions' compiler builds) all the while: the rows compare
with each other, not with the quiet-machine tables CN21 asks for. Every
program printed the same number as the rivals.

| Program | Before C / pe_ir / --nat | After C / pe_ir / --nat | Rust | Zig | C++ (Clang) | Go |
|---|---|---|---|---|---|---|
| pidigits | 16.06 / 32.61 / 50.62 | 1.17 / 1.82 / 1.15 | 2.45 | 2.37 | 9.59 | 1.50 |
| knucleotide | 1.92 / 5.64 / 4.08 | 1.18 / 2.79 / 2.78 | 0.79 | 0.45 | 1.03 | 0.63 |
| sort | 1.83 / 4.20 / 5.09 | 0.21 / 0.23 / 0.24 | 0.21 | 0.62 | 0.49 | 0.49 |
| fileread | 0.49 / 1.79 / 1.37 | 0.54 / 1.59 / 1.30 | 0.24 | 0.23 | 0.25 | 0.24 |
| strings | 0.30 / 0.52 / 0.50 | 0.19 / 0.26 / 0.27 | 0.19 | - | 0.17 | 0.20 |

What changed:

- **pidigits** (`stdlib/bigint.fd`): limbs are base 2^30 (were 10^9): a
  limb product splits with a shift and a mask instead of a division by
  10^9; the limb loops read and write the buffer through its address
  (`Vec_elem_addr`, copy-on-write kept) and are `@wrapping` (every value is
  bounded by the representation); a quotient that the top three limbs fix
  (a digit, here) costs O(1) in `bigint_div`/`bigint_divmod`
  (`bi_quot_top`); and in-place functions (`bigint_mul_i64_in`,
  `bigint_add_mul_i64_in`, `bigint_copy_in`, `bigint_add_in`,
  `bigint_sub_in`) update a number in its own limbs. The benchmark now uses
  them, as the Rust, C++ and Zig versions update theirs in place and Go's
  `math/big` does with receivers; the algorithm and its order of operations
  are unchanged. The functional API alone (the old benchmark program) went from
  20 to 13 s through C with the first changes (base 10^9 still, unchecked
  limb loops and the O(1) quotient).
- **knucleotide** (`stdlib/core.fd`): `HashMap_insert_i`, `get_or_i` and
  `contains_i` of a map with integer keys and word values probe it in one
  function (`hm_int_fast_find`, `hm_int_fast_put`) instead of through
  `HashMap_insert`/`hm_put`/`hm_hash`/`hm_ctrl_find` and their checks of
  what kind of map it is; the probe, the hash (`hm_int_hash`) and the
  control bytes are the same. Two lookups per k-mer remain (the program
  writes `m.insert(key, m.get_or(key, 0) + 1)`; Rust uses `entry`).
- **sort** (`stdlib/core.fd` `vec_raw_sort`): from 512 elements a radix sort,
  8 bits a pass over only the bytes in which the words differ (4 passes for
  numbers below 2^31), through a buffer of n words; heapsort below that.
- **strings** (`stdlib/core.fd` `StringBuilder`): `append_int` and
  `append_char` write their bytes straight into the builder's buffer
  (`sb_room`, `sb_put_int`, `sb_put_byte`) instead of making a string per
  call; `fid run` keeps the old path.
- **fileread**: `String_byte_at` checks a headered string in one short body
  (the old one called `p_str_hdr_len` per byte); through C the per-byte call
  stays (zig cc does not inline it while it keeps its overflow checks), and
  the native backends call it for every byte (iropt inlines only one-block
  callees). The read itself is 0.2 s of the 0.5 s through C.


All three sets in one night, with a fid built natively from the Nov 29
tree (`fid emit compiler/main.fd`, the compiler of v0.8.8-unstable less
the day's fixes). Rivals: rustc 1.97.0, zig 0.16.0, clang++ 21.1.0, g++
15.2.0, go 1.27.3. Windows 11, MINGW64. Seconds, wall clock, best of 5
(default) or 3 (game, work), ± the spread of the runs. The machine was
busy: the load average rose from 1.4 to 6.3 during the game set, and most
programs run under a second, so differences under ~20% are noise.

Default set (best of 5):

| Benchmark | Fides native | Fides via C | Rust | Zig | C++ (Clang) | C++ (GCC) | Go |
|---|---|---|---|---|---|---|---|
| fib | 0.83 ±2% | 0.62 ±26% | 0.42 ±67% | 0.44 ±41% | 0.45 ±59% | 0.34 ±57% | 0.60 ±12% |
| hashmap | 1.59 ±16% | 1.01 ±18% | 0.95 ±17% | - | 0.73 ±28% | 0.94 ±6% | 0.65 ±17% |
| loop | 1.63 ±4% | 1.81 ±9% | 1.61 ±9% | 1.82 ±10% | 1.91 ±11% | 1.79 ±4% | 1.63 ±12% |
| sieve | 0.35 ±17% | 0.29 ±21% | 0.30 ±245% | 0.28 ±54% | 0.28 ±39% | 0.28 ±48% | 0.28 ±37% |

Benchmarks Game set (best of 3):

| Benchmark | Fides native | Fides via C | Rust | Zig | C++ (Clang) | C++ (GCC) | Go |
|---|---|---|---|---|---|---|---|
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

Real work (best of 3):

| Benchmark | Fides native | Fides via C | Rust | Zig | C++ (Clang) | C++ (GCC) | Go |
|---|---|---|---|---|---|---|---|
| compiler | 0.59 ±5% | 0.41 ±6% | 0.40 ±23% | 0.41 ±14% | 0.43 ±73% | 0.38 ±9% | 0.35 ±48% |
| fileread | 1.78 ±9% | 0.58 ±33% | 0.36 ±96% | 0.32 ±19% | 0.37 ±121% | 0.32 ±20% | 0.38 ±31% |
| hash | 0.59 ±28% | 0.53 ±35% | 0.41 ±94% | 0.42 ±16% | 0.39 ±61% | 0.42 ±32% | 0.40 ±24% |
| json | 1.33 ±15% | 0.94 ±7% | 0.78 ±18% | 0.92 ±10% | 0.85 ±44% | 0.82 ±3% | 0.78 ±20% |
| regex | 2.65 ±7% | 1.05 ±4% | 0.71 ±13% | 0.86 ±1% | 0.77 ±40% | 0.91 ±3% | 0.70 ±20% |
| sort | 2.51 ±3% | 1.45 ±15% | 0.31 ±289% | 0.66 ±11% | 0.52 ±95% | 0.47 ±18% | 0.54 ±31% |
| strings | 0.63 ±21% | 0.42 ±16% | 0.29 ±70% | - | 0.27 ±106% | 0.34 ±28% | 0.35 ±47% |

Geometric mean of the time against Rust's, over the 21 programs (lower is
faster; Zig over the 19 it has):

| Fides native | Fides via C | Rust | Zig | C++ (Clang) | C++ (GCC) | Go |
|---|---|---|---|---|---|---|
| 2.09 | 1.42 | 1.00 | 1.00 | 1.06 | 0.98 | 0.98 |

What it says: through C, Fides is within the noise of the others on loop,
sieve, fasta, mandelbrot, revcomp, spectral, compiler and
hashmap, and 1.4x Rust overall. The native backend is about twice Rust's time
overall. The losses are big and real on pidigits (bignum arithmetic in
Fid: 4x Rust through C, 8x native), nbody (float code: 3–4x), knucleotide
(hash maps of strings: 2.5x through C, 6x native), sort (5x through C) and
regex and fileread natively. Reproduce with `./bench/run.sh`,
`SUITE=game ./bench/run.sh` and `SUITE=work ./bench/run.sh`.

### Nov 27, 2026 — compile time, Nov 25 tree against Nov 27 tree (busy Windows machine)

Both compilers built fully with gcc -O2 for a fair comparison: "before" is
the Nov 25 tree, "after" the Nov 27 tree (neither is a 3-stage fixpoint
build). Runs on a **shared, busy machine** (other sessions' builds were
running), so compare the two columns with each other. Times in
milliseconds; details in
[perf/compile-time-2026-11-27.md](perf/compile-time-2026-11-27.md).

| Measurement | Before (Nov 25 tree) | After (Nov 27 tree) |
|---|---|---|
| `emit hello --no-cache --time`, run 1 (cold), total / wall | 1445 / 1813 | 1441 / 1591 |
| same, run 2 | 1086 / 1405 | 891 / 1057 |
| same, run 3 | 997 / 1322 | 1071 / 1228 |
| `emit --debug hello`, total / wall | 898 / 1,250 | 767 / 967 |
| self `dump-c compiler/main.fd`, total | 57 s (Nov 21 compiler) | 43.5 s (44 s wall) |

In hello, mono went from 33-37 to 10-17 ms and native code from 230-329 to
170-205 ms. Of the 43.5 s self-compile: typecheck 4.9 s, mono 0.2, lowering
11.8, C generation 14.9. `sp12_scaling.sh 400` (lowering time from N=400 to
800): ratio 2.97, under its 3.5 limit (3.8-4.6 before). The 57 s is
the Nov 21 measurement (compiler at -O2 in 8 split units), not a run of the
Nov 25 build.

### Nov 17, 2026 — the Benchmarks Game set (BM3, busy Windows machine)

`SUITE=game RUNS=3 ./bench/run.sh` (`bench/game/`): n-body, spectral-norm,
mandelbrot, fannkuch-redux, binary-trees, fasta, reverse-complement,
k-nucleotide, regex-redux and pidigits, each in Fides, Rust, Zig, C++ and Go.
Every program prints one integer (a 32-bit hash of the output for the last
four) and every language printed the same one: no `WRONG`. The values of
reverse-complement (1054774738), k-nucleotide (3642494098), regex-redux
(2268963707) and pidigits (1413423979) were also computed independently by
`python3 bench/game/reference.py` (Python's `re` and integers). The input of
the last four is fasta's output, made in memory instead of read from stdin.
Rust and Zig have no regular expressions in their standard libraries and
`run.sh` fetches no crates, so regex-redux is one small backtracking matcher,
written the same way in all five languages (Go's `regexp` and C++'s `<regex>`
are not used). pidigits uses `stdlib/bigint.fd` in Fides, `math/big` in Go,
and a small big integer of their own (32-bit limbs, what the spigot needs) in
Rust, C++ and Zig.

Windows 11 x64, 16 cores, other sessions' compiler builds running (load
average 8 to 44 during the runs; the disk filled up during the first run, so
the binary-trees, n-body, reverse-complement and spectral-norm rows were run
again a few minutes later, and those are the rows here). `FID` was the
stage-0 `fid` of Nov 16 (a one-stage build, not a release bootstrap), run on
the stdlib of HEAD. rustc 1.97.0, Zig 0.16.0 (also C++ through `zig c++`),
Go 1.27.3, g++ 15.2.0 (the g++ of WSL, built and timed inside WSL: Linux on
the same machine; the other columns run on Windows).

| Benchmark | Fides native | Fides via C | Rust | Zig | C++ (Clang) | C++ (GCC) | Go |
|---|---|---|---|---|---|---|---|
| binarytrees | 2.38 ±28% | 1.71 ±16% | 2.99 ±43% | 1.01 ±16% | 2.09 ±32% | 1.17 ±136% | 3.99 ±15% |
| fannkuch | 11.40 ±8% | 6.36 ±13% | 4.85 ±12% | 6.76 ±10% | 5.20 ±10% | 4.06 ±14% | 4.82 ±27% |
| fasta | 0.97 ±22% | 0.95 ±5% | 0.75 ±48% | 0.71 ±44% | 0.97 ±52% | 0.48 ±10% | 0.90 ±87% |
| knucleotide | 10.97 ±12% | 4.57 ±11% | 1.84 ±53% | 1.52 ±12% | 2.52 ±26% | 0.74 ±92% | 1.61 ±22% |
| mandelbrot | 3.37 ±43% | 2.16 ±8% | 1.85 ±12% | 1.82 ±24% | 1.75 ±20% | 1.92 ±10% | 2.31 ±16% |
| nbody | 4.17 ±52% | 2.53 ±23% | 0.55 ±26% | 0.49 ±37% | 0.66 ±8% | 0.56 ±5% | 0.81 ±29% |
| pidigits | 64.57 ±4% | 67.78 ±9% | 5.98 ±8% | 5.93 ±6% | 15.90 ±2% | 5.42 ±10% | 3.67 ±0% |
| regexredux | 3.52 ±15% | 2.20 ±3% | 1.46 ±64% | 2.25 ±463% | 1.51 ±5% | 1.12 ±19% | 1.60 ±17% |
| revcomp | 1.09 ±44% | 0.86 ±16% | 0.75 ±109% | 0.79 ±9% | 0.76 ±49% | 0.56 ±58% | 0.85 ±36% |
| spectral | 2.30 ±18% | 0.79 ±4% | 0.61 ±45% | 0.73 ±29% | 0.68 ±37% | 0.35 ±27% | 0.78 ±101% |

Seconds, best of 3, wall clock, ±spread of the runs. Most spreads are over
10%: the machine was not quiet, and these numbers say more about which
programs are slow than about how slow.

What the table shows, losses first:

- **pidigits is 11-18x slower than Rust, Zig, GCC and Go** (65 s against
  3.7-6 s) and 4x slower than Clang's C++ (15.9 s). `stdlib/bigint.fd` keeps base-10^9 limbs in a `Vec` and makes a
  new `BigInt` for every operation; the spigot's two quotients each go
  through `bigint_div`'s general long division, where the rivals divide by
  repeated subtraction (the quotient is a digit) or, in Go, use `math/big`.
- **k-nucleotide is 4-7x slower natively** (11.0 s; 4.6 s through C):
  `HashMap<i64, i64>` inserts and lookups, 35 million of them.
- **n-body and spectral-norm natively are 3-9x slower than the rivals**, and
  fannkuch-redux 1.7-2.8x: floating-point and `Vec` index loops on the
  native backend. Through C, n-body is 3-5x slower, spectral-norm 1-2.3x and
  fannkuch-redux 0.9-1.6x.
- reverse-complement, fasta and mandelbrot natively are 1-2x the rivals'
  times, regex-redux 1.6-3.1x (1-2x through C); binary-trees through C
  (1.71 s) is faster than Rust and Go here and slower than Zig.

### Nov 17, 2026 — real work (BM4, busy Windows machine)

`SUITE=work ./bench/run.sh` (`bench/work/`), Windows 11 Pro, AMD Ryzen 7
250, other sessions' compilers running throughout (load average 13.8
before, 16.0 after: the spreads are wide, read the best times, not the
spreads). `fid` is the Nov 16 one-stage build the day's agents used
(`stage0.exe`), with the working tree's `stdlib/`; rustc 1.97.0, zig
0.16.0, Go 1.27.3, g++ 15.2.0 in WSL. Every language printed the same
number for every program (no `WRONG`). The programs: `compiler` (generate
50000 lines of `let vK = <expr>;`, lex, parse into boxed trees, evaluate),
`fileread` (read a 50 MB text file three times and sum its numbers),
`hash` (FNV-1a over 50 MB, 4 rounds), `json` (parse 15.9 MB of generated
JSON into an arena of nodes and print it back compact, 3 rounds), `regex`
(a Thompson NFA, 8 patterns over 200000 lines), `sort` (5M integers, each
language's own sort), `strings` (a 2M-number string with the string
builder, then hashed). JSON and regex are written by hand, the same
algorithm in every language: Rust's standard library has neither and
`run.sh` fetches no crates.

| Benchmark | Fides native | Fides via C | Rust | Zig | C++ (Clang) | C++ (GCC) | Go |
|---|---|---|---|---|---|---|---|
| compiler | 0.97 ±37% | 0.63 ±19% | 0.67 ±36% | 0.60 ±11% | 0.82 ±12% | 0.65 ±44% | 0.82 ±42% |
| fileread | 5.07 ±84% | 1.43 ±8% | 0.52 ±158% | 0.44 ±18% | 0.52 ±46% | 1.62 ±5% | 0.47 ±58% |
| hash | 1.25 ±16% | 0.68 ±36% | 0.57 ±158% | 0.56 ±38% | 0.60 ±21% | 0.54 ±5% | 0.66 ±27% |
| json | 2.42 ±36% | 1.62 ±5% | 1.59 ±8% | 1.82 ±5% | 1.66 ±28% | 1.90 ±7% | 1.43 ±17% |
| regex | 4.42 ±9% | 2.61 ±9% | 1.72 ±19% | 1.83 ±10% | 2.23 ±14% | 1.72 ±11% | 1.76 ±30% |
| sort | 7.07 ±11% | 2.56 ±8% | 0.46 ±548% | 1.35 ±6% | 0.48 ±29% | 0.79 ±10% | 1.08 ±22% |
| strings | 1.38 ±18% | 0.96 ±11% | 0.48 ±77% | - | 0.47 ±35% | 0.22 ±3% | 0.46 ±49% |

Seconds, best of 3, wall clock. What it says: through C, Fides is level
with the rivals on the small compiler and JSON (within 15% of the
fastest), 1.2x behind on hashing, 1.5x on regex, 2–4x on string building,
3x on file reading and 5x on sorting. Fides native (`pe_ir`) is slower
than Fides through C on every program, most on file reading (3.5x) and
sorting (2.8x). C++ (GCC) runs inside WSL and reads the
50 MB file across the Windows file system, which is why its `fileread` is
the slowest rival. Zig has no `strings` program.

### Nov 17, 2026 — binary size, startup and peak memory (BM7, busy Windows machine)

`bench/size.sh` (all programs: `bench/size/hello` and every `bench/fides/`
program, every language), Windows 11 x64, other sessions' builds running.
`FID` was the stage-0 `fid` of Nov 16 (a one-stage build, not a release
bootstrap). Rivals built as `bench/run.sh` builds them: `rustc -C
opt-level=3` (rustc 1.97.0), `zig build-exe -O ReleaseFast` (Zig 0.16.0),
`zig c++ -O2`, `go build` (Go 1.27.3); no GCC on this machine. Zig has no
`hashmap` program. Every program printed the same as the Fides one (no
`WRONG`). The first recorded run (Nov 16, a Nov 15 `fid`) is
[docs/perf/size-2026-11-16.md](perf/size-2026-11-16.md).

Binary size (KB, as built, not stripped)

| Program | Fides native | Fides via C | Rust | Zig | C++ (Clang) | C++ (GCC) | Go |
|---|---|---|---|---|---|---|---|
| hello | 40 | 317 | 123 | 790 | 187 | - | 2436 |
| fib | 41 | 318 | 123 | 791 | 187 | - | 2436 |
| hashmap | 79 | 318 | 129 | - | 432 | - | 2437 |
| loop | 40 | 317 | 124 | 791 | 187 | - | 2436 |
| sieve | 67 | 317 | 124 | 798 | 356 | - | 2436 |

Startup: hello, best of 20 (ms; wall time of the child process seen from
`bench/peakmem.py`, process creation included; differences under ~3 ms are
noise on this machine)

| Program | Fides native | Fides via C | Rust | Zig | C++ (Clang) | C++ (GCC) | Go |
|---|---|---|---|---|---|---|---|
| hello | 12.5 | 16.8 | 16.8 | 13.0 | 14.9 | - | 20.3 |

Peak memory (MB, peak working set)

| Program | Fides native | Fides via C | Rust | Zig | C++ (Clang) | C++ (GCC) | Go |
|---|---|---|---|---|---|---|---|
| hello | 3.5 | 4.3 | 4.1 | 3.2 | 4.0 | - | 5.8 |
| fib | 3.5 | 4.3 | 4.1 | 3.2 | 4.0 | - | 5.9 |
| hashmap | 114.3 | 114.6 | 131.0 | - | 77.5 | - | 93.0 |
| loop | 3.5 | 4.3 | 4.2 | 3.2 | 4.0 | - | 5.9 |
| sieve | 22.5 | 22.9 | 22.7 | 22.2 | 5.9 | - | 26.2 |

Reading it: Fides native (`fid emit`, pe_ir) makes the smallest executables
of the table (40 KB for hello, 33 KB on Nov 16: the runtime grew), and
starts as fast as Zig. Through C the runtime is linked whole (317 KB, down
from 410 KB on Nov 16). Peak memory is at the rivals' level except
`hashmap` (114 MB against 78 MB for C++ and 93 MB for Go; Rust 131 MB) and
`sieve`, where C++ stores bits (`std::vector<bool>`) and the others a byte
per entry. One run on one machine (BM8: several runs, the spread, Linux).

### Nov 17, 2026 — JSON scanning (SL6, busy Windows machine)

`bench/json/json_bench.fd` builds a 5,895,337-byte document in memory
(12,700 records nested 4 deep: strings with `\"`, `\\` and `\u` escapes,
integers, floats with exponents, booleans, nulls, arrays and objects;
711,213 values) and times `json_is_valid`, `json_index` (the indexed DOM's
one scan), `json_parse` (validate + canonicalize) and lookups. MB/s is
10^6 bytes a second, best of 3 (parse: one run). Same machine as the Nov 16
entry, load average about 14; `fid` was an agent's one-stage build of the
Nov 16 tree (`stage0.exe`), `stdlib/core.fd` as committed. "Before" is
`stdlib/json.fd` with the indexed DOM and the old scanners (`str_byte_at`
and `str_len` at every byte); "after" reads bytes in place with the
length taken once, picks a value's scanner with one load from a 256-byte
class table (JCLASS) and runs a string's plain bytes through a second
table (JSTRC) that stops only at a quote, a backslash or a control byte.

| Scan | Native before | Native after | Through C before | Through C after |
|---|---|---|---|---|
| `json_is_valid` | 10.6–14.7 MB/s | 82.8–88.9 MB/s | 91.0–91.4 MB/s | 410.8–465.6 MB/s |
| `json_index` | 12.2–13.2 MB/s | 42.3–49.0 MB/s | 60.6–66.3 MB/s | 142.9–178.7 MB/s |
| `json_parse` | 1.2–1.4 MB/s | 3.3–3.8 MB/s | 8.1–9.3 MB/s | 14.7–21.0 MB/s |
| one `json_path` (validates the text) | 3.3–4.2 s | 0.40–0.60 s | 0.43–0.63 s | 77–92 ms |
| one `jd_get`/`jd_str` on the index | 1.8–2.0 µs | 1.0–2.0 µs | 0.5–0.9 µs | 0.5–0.7 µs |

Ranges are two runs each, alternating before and after. What it says: the
validating scan is 6–8x faster natively and 5x through C; the index scan
3.5x and 2.5x, where it now spends most of its time adding nodes (five
`Vec` pushes a value); a lookup on the index costs a microsecond against
seconds for the string API on this document. simdjson reads 2–3 GB/s on
one core: through C, Fides's validating scan is about 5x short of that,
natively about 30x. `stdlib/simd.fd` has no byte lanes (its native
vector loops are f64 and i64 only), so the vector step is not there.

Later the same day: strings a word at a time. After 16 plain bytes of a
string, while 16 more bytes of text remain, the scan goes 8 bytes a step
(`j_plain_words` in `stdlib/json.fd`: one aligned word load and three
SWAR tests, for a quote, a backslash and a byte below 0x20), and a leaf
of the index pushes its five words once (`jd_new_leaf`, no later
`d.end.set`). The interpreter cannot read a string a word at a time (a
word load at a string's address gives the string back); `j_words_ok`
finds that out at run time and it keeps the byte loop
(`tests/bootstrap/test_json_swar.fd` checks the word loop against the
grammar at every position and alignment). Same machine, load average
8–15, `stage0.exe`, `stdlib/core.fd` as committed; "before" is the same
`json.fd` with the word loop switched off. Three runs alternating, best
of 3 (5) within a run:

| Scan | Native before | Native after | Through C before | Through C after |
|---|---|---|---|---|
| `json_is_valid`, the 5.9 MB document | 72.6–126.9 MB/s | 67.2–120.0 MB/s | 303.3–442.7 MB/s | 368.9–577.4 MB/s |
| `json_index`, the 5.9 MB document | 38.8–61.5 MB/s | 38.1–61.9 MB/s | 107.6–160.4 MB/s | 113.5–170.4 MB/s |
| `json_is_valid`, 5,000 strings of 1,120 plain bytes (5.6 MB) | 294–330 MB/s | 935–1,549 MB/s | 768–804 MB/s | 3,254–5,087 MB/s |

On long strings the word loop is 3–5x faster natively and 4–6x through C,
where it passes simdjson's 2–3 GB/s for that part of a document. On the
5.9 MB document the strings are short (keys, tags, one 130-byte note a
record) and the native numbers are within the machine's noise; through C
`json_is_valid` gains about 25%. What is left before simdjson: the
structural bytes, numbers and white space still go a byte at a time, and
`json_index` is bound by its `Vec` pushes.

The glTF and Tiled loaders (`stdlib/gltf.fd`, `stdlib/tiled.fd`) now index
their JSON once and walk the index; they rescanned the document (or a
layer's data array) at every lookup before. Loading a 128x128 two-layer
map into a `Tilemap` with the old loaders did not finish in 180 s
natively; with the index the whole test program took 0.45 s
(`tests/bootstrap/test_stdlib_jsondoc_loaders.fd` runs the same code at
32x32 so that the interpreter finishes it).

### Nov 17, 2026 — idle connections (RT11, WSL2 kernel 6.6, C path)

One task per connection, parked on epoll; `bench/idle/run.sh`
(`CBUILD=dumpc`, gcc 15 -O2). 4.64 KB resident per connection, flat from
1k to 500k (1000: 6.8 MB, 100000: 455.6 MB, 500000: 2267.9 MB). An idle
ping takes 0.10 ms (p50) at 1k and at 500k (it was 14 ms at 500k before
parked tasks left the scheduler's list); about 20k connections opened per
second. The run stops at 589,808 connections with `vm.max_map_count`
1048576 (two mappings per task stack before Linux 6.13). Details:
docs/perf/rt11-idle-connections.md.

### Nov 16, 2026 — compile speed and service benchmarks (busy Windows machine)

Windows 11 Pro, AMD Ryzen 7 250 (8 cores, 16 threads), a **busy shared
machine**: other sessions' compilers were running throughout (Git Bash's
load average 8–13). `fid` is a one-stage build of the Nov 16 working tree
(an agent's `fidh1.exe`, not the release build at -O2); rustc 1.97.0, zig
0.16.0, Go 1.27.3, Node 24.10.

**Compile speed** (BM6), `bench/compile-speed.sh`, `SIZES="hello 10000
100000"`, best of 1, wall clock in seconds. Rivals in debug mode; `change`
is the build after a one-line change, every cache warm. The first attempt
failed at 10k lines in Fides and Zig: `gen_lines.py` named its functions
`f0, f1, ...`, and `f32`, `f64`, `f80`, `f128` are type names in both
languages (the functions are `w0, w1, ...` since).

| Program | Build | fid check | Fides native | Fides via C | Rust | Go | Zig | C++ (Clang) |
|---|---|---|---|---|---|---|---|---|
| hello (5 lines) | clean | 1.66 | 10.53 | 32.82 | 1.44 | 1.56 | 6.05 | 10.02 |
| 10000 (10002 lines) | clean | 9.91 | 30.52 | 39.72 | 2.05 | 1.64 | 5.05 | 1.87 |
| 10000 (10002 lines) | change | - | 27.54 | 40.43 | 1.45 | 1.66 | 4.71 | 1.72 |
| 100000 (100062 lines) | clean | 70.44 | 327.10 | 223.90 | 14.54 | 3.43 | 11.43 | 9.85 |
| 100000 (100062 lines) | change | - | 319.31 | 251.78 | 8.92 | 3.50 | 11.60 | 9.60 |
| 1000000 (1000662 lines), Nov 17 | clean | 3421.86 | over 20000 (stopped) | not run | 184.52 | 81.87 | 101.69 | 107.52 |

Dec 2 (cons-roadmap CN35), `FID=build/lang-b/fid-dev.exe SIZES="hello 10000
100000" bash bench/compile-speed.sh`: `fid` is the main session's
one-stage development build of the Dec 2 working tree (not the -O2 release
build), on the same busy machine (load average 7.8 before, 12.6 after);
rustc 1.97, zig 0.16.0, Go 1.27.3; every executable prints the same.

| Program | Build | fid check | Fides native | Fides via C | Rust | Go | Zig | C++ (Clang) | C++ (GCC) |
|---|---|---|---|---|---|---|---|---|---|
| hello (5 lines) | clean | 0.24 | 1.14 | 6.42 | 1.49 | 6.45 | 4.30 | 7.57 | 0.93 |
| 10000 (10002 lines) | clean | 0.95 | 5.35 | 18.51 | 1.56 | 1.11 | 3.22 | 1.01 | 1.34 |
| 10000 (10002 lines) | change | - | 4.88 | 16.58 | 0.89 | 1.22 | 3.02 | 0.90 | 1.12 |
| 100000 (100062 lines) | clean | 6.86 | 46.05 | 39.28 | 12.03 | 2.71 | 9.72 | 6.72 | 12.57 |
| 100000 (100062 lines) | change | - | 48.16 | 40.18 | 7.18 | 2.56 | 10.84 | 8.61 | 13.06 |
| 1000000 (1000662 lines), Dec 2, release/fid.exe | clean | 37.62 (FID_LOCKCHECK=off: the same work as the Dec 2 compiler's check) | not run (about 14 GB of memory) | not run | | | | | |

At 100k lines `fid check` is within 3x of Rust and Zig and within 10x of
Go (6.9 s; 3.2 s with release/fid.exe, 2.0 s of it without the lock-check
lowering CN34 removed); the native build is not (46 s against 29 s, 3x
Zig, and 27 s, 10x Go): iropt is 80% of it (docs/perf/compile-speed-2026-12-02.md).

What it says: at 100k lines Fides takes 15–95x the rivals' debug builds, and
a one-line change costs as much as a clean build (the build cache keys the
whole program; Rust's incremental build saves 40%). `fid check` alone, the
editor's wait, is 70 s at 100k lines, about 1,400 lines a second.

The 1M row (Nov 17, `SIZES=1000000 bash bench/compile-speed.sh`, `fid` the
Nov 16 one-stage build `stage0.exe`) is worse, and on a busier machine: load
average 9–17 during `fid check`, then 13–125 (mostly 20–90) during the
native build, while other sessions built compilers; the rivals were timed
by hand afterwards with the script's commands at load 16–90, and all of
them print the same number (12323). `fid check` took 3422 s, 49x its
100k time for 10x the lines: lexing 87 s, parsing 126 s, the step between
"Resolving imports" and type checking (the program has no imports) about
1470 s, type checking 196 s, borrow checking 1477 s, monomorphization 59 s.
The step before type checking and the borrow checker grow much faster
than the program. The native build (`fid emit`) ran the same front end
(borrow checking 1769 s; 3827 s in all), lowering (497 s) and the IR
optimizer (1619 s), then was still in the `pe_ir` backend after 3 h 55
min there; it was stopped 5 h 34 min after it started, having used 13460
s of CPU (the machine ran almost nothing of it for about an hour of that
time: the load sampler, every 5 minutes, has no sample from 17:00 to
18:11), so the cell is wall time that is not a measurement of the
compiler alone, only a sign of how far it is from the rivals. The build through C and the one-line-change row
were not run (each would take hours more at this rate).

**Service benchmarks** (BM5), `bench/service/run.sh` as run by
`scripts/service-bench-check.sh`: 2 s per test after 1 s warm-up, 8
keep-alive connections, client `bench/service/load.py` (every reply's body
checked) **on the same machine**. Requests per second:

| Test | Fides via C | Go | Node |
|---|---|---|---|
| plaintext | 16041 | 13188 | 14686 |
| json | 14402 | 11800 | 13008 |
| db (in-memory table) | 13595 | 11604 | 13110 |
| queries (20 rows) | 9628 | 8640 | 9143 |

The Python client is the limit at these rates, so this says every server
answered every request right under load, not which is fastest; wrk on Linux
(verify-weekly) and a client on another machine (`run.sh serve` / `load`) are
the measurements to read. Fides native was not measured on Windows: the
`pe_ir` backend has no `p_signal_check` / `p_signal_register`, which
`stdlib/http.fd`'s accept loop calls, so `fid emit` of an HTTP server fails
there.

**The 5% gate on an unchanged compiler** (BM9),
`scripts/bench-noise-check.sh`, `ROUNDS=2 RUNS=5 LIMIT_PCT=5`, the core set:
both rounds passed, no false failure. The largest head/base difference over
the two rounds (the same executable as base and head): fib +1.1% native /
-0.6% through C, hashmap +3.5% / +4.1%, loop +3.1% / +1.4%, sieve +5.1% /
+5.0%. sieve (about 0.3 s) passed only through the gate's 5 ms slack: on a
machine this busy, 5% is at the edge of the noise for the short programs.

### Nov 3, 2026 (bench/README.md)

Windows 11 x64, one laptop, not a quiet machine; best of 3. `fid` built from
the working tree of that day (generics in, copy-on-write off); rustc 1.97.0,
zig 0.16.0 (also C++ through `zig c++`), Go 1.27.3.

| Benchmark | Fides native | Fides via C | Rust | Zig | C++ | Go |
|---|---|---|---|---|---|---|
| fib | 1.37 | 0.92 | 0.59 | 0.64 | 0.61 | 0.96 |
| hashmap | over 60 s | 0.85 | 1.34 | - | 1.29 | 0.94 |
| loop | 8.58 | 3.78 | 3.21 | 3.76 | 3.99 | 3.12 |
| sieve | 0.80 | 0.55 | 0.26 | 0.29 | 0.26 | 0.30 |

What it says: through C, Fides is within 20% of Rust on `loop` and faster than
Rust, C++ and Go on `hashmap`, 1.5x Rust on `fib` and 2x on `sieve`. Native
output was 2–3x slower than through C (no optimizer in the native backend
then), and native `hashmap` was quadratic (20,000 keys: 4 s natively, 0.3 s
through C).

### Nov 2, 2026 (competitive-roadmap.md, "The scoreboard")

Windows x64, best of 3, Fides and Rust only (the other columns were not
measured). The earlier run, kept because it differs from Nov 3's on the same
machine: Rust's `loop` took 5.36 s here and 3.21 s a day later, which says
how noisy one laptop is.

| Benchmark | Fides native | Fides via C | Rust |
|---|---|---|---|
| fib(40) | 1.34 | 0.81 | 0.53 |
| loop, 2 billion | 7.59 | 3.53 | 5.36 |
| sieve, 20M | 0.82 | 0.48 | 0.40 |
| hashmap, 1M strings | 1.04 | 0.80 | 1.12 |

### Nov 15, 2026 (this page's own run)

Run by the agent that wrote this page, 18:00–18:18 on Nov 15, on a **busy
shared machine**: AMD Ryzen 7 250 (8 cores, 16 threads), 31 GB, Windows 11
Pro; at the start about 15 other compiler processes (fid, zig, clang) of
other sessions were running and 7.6 GB of memory was free. Read these as
noisy: the same Rust `hashmap` took 1.34 s on Nov 3 and 1.82 s here.

How: the build flags and the best-of-3 timing of `bench/run.sh`, by a copy of
it (not `run.sh` itself, which builds Fides from the repository root: that
day's working-tree `stdlib/core.fd` needed a newer compiler than the one at
hand). Fides was built with a `fid` compiled from the Nov 15 working tree,
with the standard library of that tree except `core.fd`, taken from commit
a9a8522; `CC="zig cc" fid ccompile`. Toolchains: rustc 1.97.0, zig 0.16.0
(Zig, and C++ through `zig c++ -O2`), Go 1.27.3. Every language printed the
same number for every program. **Fides native was not measured**: `fid emit`
of that compiler and library failed to build even hello world (type errors in
the merged native runtime), so the column is left out rather than filled from
another day.

| Benchmark | Fides via C | Rust | Zig | C++ | Go |
|---|---|---|---|---|---|
| fib | 1.07 | 0.66 | 0.68 | 0.66 | 0.96 |
| hashmap | 0.87 | 1.82 | - | 1.48 | 2.01 |
| loop | 4.95 | 3.94 | 3.24 | 5.05 | 4.05 |
| sieve | 0.37 | 0.28 | 0.28 | 0.29 | 0.39 |

What it says, as far as a noisy run can: through C, Fides is fastest on
`hashmap`, 1.6x the fastest on `fib`, 1.3x on `sieve` (2x on Nov 3, before
`Vec<u8>` held one byte per element) and 1.5x on `loop`, where C++ and Go
were about as slow on this run.

### Other measurements in the repository

These have no rival measured beside them:

- **Self-compile** (`fid dump-c compiler/main.fd`): 43.5 s on Nov 27 with
  the Nov 27 tree's compiler built fully with gcc -O2 (busy machine; the Nov
  27 entry above). 57 s on Nov 21 for
  the 361K-line compiler, built at -O2 in 8 split units (about 6,300 lines
  a second); `fidesc` (Rust) takes ~45 s on the same tree (Nov 20). Earlier,
  on 158,516 lines (67 MB of C): 74 s on Nov 9 at -O2, 229 s at -O0; ~133 s
  on Nov 6; `fidesc` ~21 s. Still the widest gap to Go and Zig
  (roadmap CS1–CS7). Source: [selfhost.md, Numbers](reference/selfhost.md#numbers).
- **Compile-time baselines** per stage, for `tests/bootstrap/hello.fd` and a
  mid-size test, in `bench/compile-baseline.txt` (Nov 9; e.g. hello.fd, native
  emit: 6.1 s total, of which front end 2.7 s, lowering 1.6 s, native code
  1.4 s) and, for the Linux machine layer, `scripts/compile-gate.baseline`
  (hello: 677 ms total). These are gate baselines for the machine that
  recorded them, not comparisons.
- **HTTP server** (`stdlib/http.fd`): a 285 KB executable with no runtime
  dependency, 28,000 requests/s on one thread with the client on the same
  machine, 5.2 MB of memory after 160,000 requests with `http_serve_scoped`
  (release-roadmap.md I4, I6). The client and server shared a machine, so
  this is not a TechEmpower-style number.

## Known weak spots

Losses are part of the results:

- `fib` is 1.5–1.6x Rust through C and over 2x natively: Fides checks every
  addition for overflow; Rust's release mode does not, which also lets LLVM
  turn one of the two recursive calls into a loop.
- `sieve` was about 2x the rivals on Nov 2–3, 1.3x on Nov 15.
- Native output (`fid emit`) is slower than through C on every program.
- `HashMap` keys had to be strings when these programs were written
  (integer keys came on Nov 4–6); `hashmap.fd` still uses string keys, as the
  rivals do.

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

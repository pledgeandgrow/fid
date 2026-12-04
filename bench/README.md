# Benchmarks

The same programs in Fides, Rust, Zig, C++ and Go, built and timed with one
command (competitive roadmap BM1):

```bash
./bench/run.sh              # every program, median of 3
RUNS=5 ./bench/run.sh fib   # one program, median of 5
FID=release/fid.exe ./bench/run.sh
```

Each program prints one number. A language whose output differs from the
others is shown as `WRONG`, not timed; a missing toolchain or program as `-`.
Fides is measured twice: native (`fid emit`) and through C (`fid ccompile`).
Rivals are built as their users ship them: `rustc -C opt-level=3`,
`zig -O ReleaseFast`, `clang++ -O2` (a real Clang when one is on the PATH,
`zig c++` otherwise), `g++ -O2` when GCC is on the PATH, `go build`.

| Program | What it measures |
|---|---|
| `fib` | Recursive calls: fib(40) |
| `loop` | Integer arithmetic in a counted loop, 2 billion iterations |
| `sieve` | A 20-million-entry array, written and read in loops |
| `hashmap` | One million string keys inserted and looked up |

Each program is written the way a good programmer of that language would
write it, not translated word for word: Rust's `vec![true; n]`, C++'s
`std::vector<bool>`, Go's `[]bool`, Fides's `Vec<u8>` (one byte per element
since release D14; it was a `Vec<i64>` before). Zig has no `hashmap` program yet.

Results, losses included, are on one page:
[docs/benchmarks.md](../docs/benchmarks.md).

## Slowdown check

`./bench/check.sh --save` records the Fides times (native and through C) on
this machine in `bench/baseline.txt`; `./bench/check.sh` then exits 1 when a
program got more than 10% slower (`LIMIT_PCT` to change it). Run it in CI or
before a change to code generation lands (release D7).

In CI (`.github/workflows/bench.yml`, BM9) the base commit's compiler and the
head's run in turn on one runner, `BASE_FID=... ./bench/check.sh --ab` with
`LIMIT_PCT=5`: best of `RUNS` each, and a program over the limit is measured
again before it fails (`SLACK_MS`, default 5, absorbs timer noise on short
programs).

## More sets and measures

| Command | Roadmap | What |
|---|---|---|
| `SUITE=game ./bench/run.sh` | BM3 | `bench/game/`: n-body (5M steps), spectral-norm (n = 2000), mandelbrot (4000 x 4000), fannkuch-redux (11), binary-trees (depths 4..16, one allocation per node), fasta (n = 2.5M, its 25M characters folded into a 32-bit hash instead of written), reverse-complement (fasta's three sections for n = 2.5M, made in memory, each reversed and complemented in place), k-nucleotide (fasta's THREE section for n = 1M: hash tables of every 1-, 2-, 3-, 4-, 6-, 12- and 18-long substring), regex-redux (fasta's output for n = 500000: nine variant counts and five substitutions; Rust and Zig have no regular expressions in their standard libraries, so all five run the same small backtracking matcher) and pidigits (10000 digits, Gibbons' spigot; big integers from `stdlib/bigint.fd`, Go's `math/big`, and a small one of their own in Rust, C++ and Zig), in all five languages; each prints one integer (the energy or norm times 1e9, the points in the set, checksum * 1000 + flips, the nodes of every tree, a 32-bit hash of the output), the arithmetic in the same order everywhere so every language must print the same number. `tests/bootstrap/test_verify_bm_*.fd` are the Fides programs on small inputs, checked by the suite against the reference algorithm's values; `python3 bench/game/reference.py` computes the values of the last four independently (Python's `re` and integers). |
| `SUITE=work ./bench/run.sh` | BM4 | `bench/work/`: real work, not loops: sorting 5M integers with each language's own sort, building a 2M-number string with its string builder and hashing it, FNV-1a over 50 MB, a small compiler (generate 50000 lines of `let vK = <expr>;`, 11 MB, then lex, parse into boxed trees and evaluate; Zig has no `strings` program yet), JSON parse and print (15.9 MB of generated JSON parsed into an arena of nodes and printed back compact, 3 rounds), regex (a Thompson NFA, 8 patterns over 200000 generated lines) and file reading (a 50 MB text file, `bench/out/fileread.dat`, written by the first program that needs it, read 3 times and its numbers summed). JSON and regex are written by hand, the same algorithm in every language: Rust has neither in its standard library and `run.sh` fetches no crates, so Go and C++ do not use theirs either. `tests/bootstrap/test_verify_bm_{sort,strings,hash,compiler,json,regex,fileread}.fd` check the Fides ones. |
| `./bench/size.sh` | BM7 | Binary size, startup time (hello, best of 20) and peak memory (`bench/peakmem.py`: ru_maxrss, or the peak working set on Windows) of `bench/size/hello` and every `bench/fides/` program, every language. First recorded run: [docs/archive/perf/size-2026-11-16.md](../docs/archive/perf/size-2026-11-16.md). |
| `./bench/compile-speed.sh` | BM6 | `bench/gen_lines.py` writes the same program of N lines in each language; each is built clean and after a one-line change, plus `fid check` alone. `SIZES="hello 10000 100000 1000000"`. Results: [docs/benchmarks.md](../docs/benchmarks.md). The footer gives the load average before and after. |
| `bash bench/service/run.sh` | BM5 | TechEmpower-style service tests (plaintext, JSON, one row, 20 rows) for Fides, Go and Node, under wrk or `bench/service/load.py`; `serve` / `load` put the client on another machine. See [service/README.md](service/README.md). |
| `bash bench/mixed.sh` | pe 89 | The mixed workload of pe-roadmap item 89 (`bench/mixed/mixed.fd`: 200k StringBuilder appends, 2M Vec pushes and gets, 100k HashMap inserts and lookups, ten rounds), `fid emit` against `fid ccompile --cc-opt 0`, each part alone too (`MIXED_PHASE`); checksums from `bench/mixed/reference.py`; exits 1 over 2x. First run: [docs/archive/verification/a11-m7-lint-mixed-2026-11-18.md](../docs/archive/verification/a11-m7-lint-mixed-2026-11-18.md) (native 0.27x of C -O0). |
| `bash bench/alloc/run.sh` | RT8 | `bench/alloc/`: five allocator programs (small, churn, sizes, threads, large: mimalloc-bench's shapes) in C, built with the C library's malloc/calloc, mimalloc's mi_malloc/mi_zalloc and fid's p_malloc (the C runtime of `fid dump-c bench/alloc/c/rt.fd`), and in Fides through ccompile and emit; prints the best time of each and fid over mimalloc. See bench/alloc/README.md. |
| `bench/versions.txt` | BM2 | The pinned toolchain versions (rustc, zig, clang, go and gcc); `run.sh` names any installed version that differs. `run.sh` prefers a real `clang++` for the C++ (Clang) column and also has a C++ (GCC) column (`g++ -O2`, when on the PATH; on Windows without one, the g++ of WSL, built and timed inside WSL and marked so under the table; `GCC_WSL=0` turns that off). |
| `./bench/history.sh <tables.md> "<machine>"` | BM10 | Adds a run's tables, unchanged, to `docs/benchmarks.md` (newest first). |
| `bash bench/quiet.sh` | CN21, BM8 | One sample of how busy the machine is (CPU share busy, load average, compilers running); exit 3 when over `QUIET_MAX_PCT` (20). `run.sh` sources it and samples before the first program, before each row and after the last (`QUIET=mark` default, `refuse`, `off`). |
| `bash bench/quiet-run.sh` | CN21 | The scoreboard run: the core, work and game sets with `QUIET=refuse`, 5 runs each, JSON results in `bench/out/scoreboard/<date>-<commit>/`, then the scoreboard (`WRITE=1` writes it into `docs/benchmarks.md`). |
| `python3 bench/compare.py old.json new.json` | BM9 | Compares two `run.sh` result files: fails when a Fides cell is more than `--limit` (5) percent slower beyond the larger spread, or WRONG / over the time limit where it was right. |
| `python3 bench/scoreboard.py <set>.json ...` | BM10 | Writes the table between the `scoreboard:begin` / `scoreboard:end` markers of `docs/benchmarks.md` from result files, naming the commit and the fid binary (SHA-256, `fid version`); refuses a busy run unless `--allow-busy`; `--check`, `--print`. |

`run.sh` reports the median of the runs and their spread, (slowest -
fastest) / median, flagging one over 10% with `!` (BM8; the best time
before Dec 4, `STAT=best` still), how busy the machine was before, during
and after (`bench/quiet.sh`), and writes the results as JSON
(`bench/out/results-<set>.json`: every run's time, the commit, the fid
binary's SHA-256 and `fid version`); on Linux "Fides native" is the machine layer
(`emit --target x86_64-linux`). `.github/workflows/verify-weekly.yml` runs
`run.sh` and `size.sh` on Linux every week and keeps the tables as an
artifact.

Still to come (BM5, BM8): a quiet-machine scoreboard run, service
benchmarks with the client on another machine, and published Linux runs.

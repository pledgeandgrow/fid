# Compile speed and memory, Dec 2 2026 (cons-roadmap CN33 to CN42)

Roadmap: docs/roadmap/cons-roadmap.md section D. What was measured, what
was changed, and what is left, per goal.

**Machine.** The shared Windows 11 machine (Ryzen 7 250, 16 threads, 47 GB
commit limit). Other sessions built compilers and ran suites throughout
(the main session's one-stage build 10:21 to about 11:00, suite runs, an
`emit compiler/main.fd`); the CPU sat at 30 to 40% busy before any of
this work's own runs. Read times as best of N on a busy machine: compare
the columns of one table, not tables of different hours.

**Compilers.**
- "before": `release/fid.exe` (v0.8.8-unstable, built Nov 30 from
  187310fe+changes, the installer's binary, zig -O2).
- "after": `build/perf-cn/snap/release/fid-dev.exe`, a one-stage build
  (STAGE0 = release/fid.exe, zig cc, `SPLIT_OPT=-O1 JOBS=1`) of HEAD
  (53c6e0cf) plus this work's four changes only (the working tree did not
  check with release/fid.exe while this ran: compiler/ark.fd's new `use
  crypto;` makes the secrecy check report stdlib/crypto.fd). An -O1 build
  runs slower than the -O2 release one, so a "before/after" pair below is
  always the same binary with a switch, or says which binaries it compares.

## The changes

1. **`fid check` lowers only a program that can lock** (CN34;
   compiler/reach.fd `reach_mentions_lock`, compiler/main.fd cmd_check).
   The lock-order check (lockcheck.fd, CA4) runs on lowered IR, so every
   `fid check` lowered the whole program, core included, after checking
   it. The check only looks at functions that call `p_mutex_lock`,
   `sync_mutex_lock` or `SyncMutex_lock`, directly or through calls; a
   program whose bodies (functions, impl and trait impl methods, global
   and constant initializers) name none of them, nor a `.lock()` method,
   has no such function and is not lowered. String literals do not count
   (the compiler's own tables name `p_mutex_lock` in strings).
   `FID_LOCKCHECK=full` lowers and checks every program, as before.
2. **ICF keeps no serialized bodies** (CN39; compiler/iropt.fd
   `iro_fold_identical`). Identical-function folding kept the serialized
   IR of every candidate (one i64 per byte) for the whole pass; a group
   member's bytes are now serialized again when a later body has its key.
3. **Dominators over packed sets** (CN37; compiler/checks.fd
   `peir_dominators`): the same rounds, order and round limit over 62
   blocks a word instead of one i64 per block (cubic in a function's
   blocks before); the matrix the callers read is filled at the end.
   Checked against the old function on 300 random CFGs (loops, unreachable
   blocks, up to 150 blocks): 0 differences.
4. **The back-edge store walk marks the stores once** (CN37;
   compiler/checks.fd `peir_join_stored`): the blocks that store the slot
   are marked in one pass instead of scanning every store of the function
   for each block the walk visits.

## Before: where the time and memory went (release/fid.exe)

All on the HEAD snapshot (build/perf-cn/snap: its compiler/ and stdlib/)
unless said otherwise; wall clock from process start to exit, peak commit
from GetProcessMemoryInfo (bench/peakmem.py --commit).

| Run | Time | Peak commit |
|---|---|---|
| `fid version` (process start and exit) | 11 ms (best of 9) | 262 MB |
| `check hello.fd` | 159 ms (best of 9; internal total 104 ms, of which ~60 ms lowering for the lock check) | 286 MB |
| `check hello.fd`, FID_LOCKCHECK=off | 58 ms (best of 9) | 274 MB |
| `emit hello.fd`, no caches | 805 ms (best of 5; 684 ms in an earlier quieter hour, D9 check) | 357 MB |
| `emit hello.fd`, up to date | 79 ms (D9 check) | |
| `check` 10k lines | 346 ms | 326 MB |
| `check` 100k lines | 3.19 s (1.99 s with FID_LOCKCHECK=off) | 664 MB |
| `check` 1M lines, FID_LOCKCHECK=off | 37.6 s (lex+parse 7.2, imports 5.8, typecheck 13.1, borrowck 1.7) | 2,922 MB |
| `emit` 25k lines | 9.4 to 11.0 s (iropt 7.2 to 8.7: paramrange 3.2, midend 1.7, icf 0.9, inline2 0.8) | 1,606 MB (722 MB with FID_IROPT_OFF=icf) |
| `emit` 100k lines | 45.0 s (front end 2.8, lower 2.3, iropt 35.6: paramrange 14.2, inline2 6.0, midend 5.4, icf 3.2; pe_ir 3.7) | 5,371 MB |
| `emit --debug` 100k lines | 12.5 s (pe_ir 8.7) | 1,201 MB |
| `check compiler/main.fd` | 35.7 s: the front end 12.7 s (typecheck 8.8), then 23 s lowering the whole compiler for the lock check | 2,708 MB |
| `dump-c compiler/main.fd` | 52.3 s (typecheck 8.7, lower 14.8, C generation 22.3), a loaded hour | |
| LSP, one-function edit (tests/tooling/lsp_edit_latency_probe.py), median of 3 | 1k lines 78 ms, 10k 265 ms, 100k 2,900 ms | |

Profiles (`fid profile --pid` on the running compiler, folded stacks in
build/perf-cn/*.folded; inclusive shares):
- `emit` 100k lines: iropt 100% of the sampled 45 s; peir_range_ops 51%
  (called by paramrange 43% and by peir_unchecked_ops 12%), the inliner
  18% (ime_copy_line 7%: IrFunction_set_meta scans the value list for
  every copied value), ICF 7% (iw_irfunc serialization).
- `dump-c compiler/main.fd`: C generation's peir_unchecked_ops 26% (range
  analysis 14%, peir_guard_ops 10% of which peir_dominators 9%), lowering
  30% (the ownership post-passes lw_rc_stack_vecs 9% and
  lw_rc_cancel_pairs 4%), typecheck 18% (TypeChecker_compute_func_effects
  11%: a round-robin fixpoint that rescans every body each round).
- `check` 1M lines: typecheck 41%, the parser 33% (recursive descent,
  spread over the expression levels), effects 16%.
- With the morning tree's compiler/ark.fd importing crypto (removed by
  the afternoon) (a module with
  @secret), `check compiler/main.fd` spends its time in the secrecy
  fixpoint (secrecy.fd secrecy_check_skipped: every round analyses every
  function of the whole program): 45 s sampled, all of it there. Not
  changed here (secrecy.fd and ark.fd are other sessions' work); it will
  undo CN37 if it stays.

Rivals at 100k lines (debug builds, warm toolchains, same hour): rustc
-C opt-level=0 18.7 s, go build 4.6 s, zig build-exe -O Debug 15.2 s,
zig c++ -O0 11.9 s. All print 107886, as the Fides executables do.

Stage growth, `SIZES="25000 50000 100000" bench/stage-scaling.sh` with
release/fid.exe (nat_ir left out: the working tree's
stdlib/linux_runtime/base.fd needs `nat_panic_hook`, which this older
compiler's nat_ir does not provide):

| Stage | 25000 | 50000 | 100000 | exponent |
|---|---|---|---|---|
| lex | 51 | 101 | 185 | 0.93 |
| parse | 166 | 267 | 534 | 0.84 |
| before type check | 244 | 413 | 693 | 0.75 |
| type check | 294 | 779 | 1164 | 0.99 |
| borrow check | 40 | 76 | 190 | 1.12 |
| mono | 35 | 54 | 118 | 0.88 |
| lowering | 694 | 1079 | 2740 | 0.99 |
| C generation | 620 | 1404 | 2970 | 1.13 |
| iropt | 11570 | 23399 | 45430 | 0.99 |
| pe_ir | 1430 | 2681 | 4816 | 0.88 |

## After

### Correctness checks of the changes

- `dump-c compiler/main.fd`: this work's build and release/fid.exe give
  the same 147 MB of C but for the build-version line (the only `diff`
  hunk). `dump-c tests/bootstrap/test_compiler_sized.fd`: the same.
- 60 tests of tests/bootstrap (every 25th `test_*.fd` without sockets,
  threads or tasks), `emit` with both compilers: all build, all 60 print
  the same; 58 executables are the same size, 2 (test_midend_lend_ref,
  test_str_eq_contexts) differ by 512 bytes. For those `fid explain`
  (checks removed and kept) and the iropt statistics (8,235 -> 7,697
  instructions) are identical, ICF off and paramrange off leave the
  difference, so it is in pe_ir or the merged runtime, which differ between
  release/fid.exe's source (187310fe plus uncommitted changes) and HEAD,
  not in what this work changed.
- `peir_dominators`: the old and new functions compared on 300 random CFGs
  (1 to 150 blocks, back edges, unreachable blocks): 0 differences.
- The lock check: the 50 programs of tests/bootstrap and tests/conformance
  that lock check with identical output by default and with
  FID_LOCKCHECK=full; test_lockcheck_cycle_fail still reports its cycle.
- Conformance (`python scripts/verify/expect.py --backends run -j 2
  tests/conformance`, HEAD's 1,675 files): 1,673 pass with this work's build
  and 1,673 with release/fid.exe, the same two failing
  (s13_3_main_result: exit 7; s4_11_embed: 10 for 9) with both.

### Memory (peak commit, MB; bench/compile-mem.sh, saved as bench/compile-mem-baseline.txt)

| Item | release/fid.exe | this work |
|---|---|---|
| check compiler/main.fd | 2,708 | 1,150 |
| dump-c compiler/main.fd | | 3,220 |
| emit compiler/main.fd | | 4,190 |
| check, 100k lines | 664 | 556 |
| dump-c, 100k lines | | 755 |
| emit, 25k lines | 1,606 | 711 |
| emit, 100k lines | 5,371 | 1,723 |
| check, 1M lines | 2,922 | 2,915 |
| dump-c, 1M lines | 4,473 | 4,451 |
| emit, 1M lines | not run | not run (about 14 GB at 13.5 MB per 1,000 lines; the machine had 8 to 11 GB of commit free) |

### Time

The build with the changes has 2 (first build) or 3 (second build) of its
16 units at -O0 (the build script's ladder after the -O1 compile ran out
of memory with other sessions' builds), so its stage times are slower
than release/fid.exe's wherever those units hold the code (its typecheck
of compiler/main.fd took 28.8 s against 8.8 s). What can be compared:

| Run | release/fid.exe | this work |
|---|---|---|
| `check hello.fd`, best of 9, same minutes | 122 to 141 ms (49 to 58 ms with FID_LOCKCHECK=off) | 67 to 70 ms |
| `bench/compile-check.sh` CHECK_LIMIT_MS=100 | 141 ms, SLOW | 68 ms, ok |
| `check compiler/main.fd` after the front end | 23 s (lowering for the lock check) | 1.8 s |
| C generation of `dump-c compiler/main.fd`, same hour | 20.5 s | 16.6 s |
| `emit hello.fd`, no caches, best of 5 | 656 to 670 ms | 713 to 765 ms (no change aimed at it) |

Stage growth with build/lang-b/fid-dev.exe (the main session's build of
the Dec 2 working tree, which has these changes), `bench/stage-scaling.sh`
with its default sizes, a busy machine (another build ran throughout):

| Stage | 25000 | 50000 | 100000 | 200000 | 400000 | exponent |
|---|---|---|---|---|---|---|
| lex | 24 | 43 | 95 | 263 | 354 | 1.04 |
| parse | 65 | 125 | 318 | 558 | 967 | 0.99 |
| before type check | 117 | 184 | 373 | 822 | 1805 | 1.01 |
| type check | 1089 | 1573 | 2927 | 7369 | 24348 | 1.12 |
| borrow check | 26 | 58 | 79 | 203 | 575 | 1.07 |
| mono | 23 | 43 | 57 | 121 | 350 | 0.93 |
| lowering | 712 | 1208 | 2164 | 7870 | 14806 | 1.15 |
| C generation | 987 | 1598 | 2941 | 13027 | 21625 | 1.19 |
| iropt | 5818 | 9955 | 19366 | 66478 | 130501 | 1.17 |
| pe_ir | 685 | 1214 | 2043 | 6611 | 12262 | 1.08 |
| nat_ir | 3562 | 6760 | 13473 | 46688 | 55341 | 1.07 |

Every stage is within the 1.25 budget. To watch: type check 3.3x from
200k to 400k lines, C generation 4.4x and iropt 3.4x from 100k to 200k.

One-line change at 100k lines (CN36), build/lang-b/fid-dev.exe: `emit`
clean 50.6 s, after `gen_lines.py --touch` 47.5 s (94%).

Compile-speed benchmark (CN35) at hello, 10k and 100k lines with
build/lang-b/fid-dev.exe: the table is in docs/benchmarks.md (Dec 2). At
100k lines: check 6.86 s, native 46.05 s, through C 39.28 s; Rust 12.03,
Go 2.71, Zig 9.72 s.

LSP edit latency (CN42, tests/tooling/lsp_edit_latency_probe.py, median of
3 one-function edits, release/fid.exe): 1k lines 78 ms, 10k 265 ms, 100k
2,900 ms. `fid lsp` does not run the lock check, so CN34's change does not
move these.

## Scripts added

- `bench/stage-scaling.sh` (CN40): every stage's growth, 25k to 400k lines.
- `bench/compile-mem.sh` (CN39) and `bench/peakmem.py --commit`: peak
  memory of check, dump-c and emit, against a baseline or `--ab`.
- `bench/compile-check.sh`: `fid check hello.fd`, CHECK_LIMIT_MS (CN34).
- `tests/tooling/lsp_edit_latency_probe.py` (CN42).
- `.github/workflows/bench.yml`: compile-mem `--ab`, stage-scaling, and
  compile-speed at hello/10k/100k.

## What is left, by size of the win

1. iropt at scale: 80% of a native build at 100k lines, and most of its
   memory. peir_range_ops (paramrange, and again in peir_unchecked_ops)
   is half of it; the inliner's IrFunction_set_meta scans the value list
   for every copied value (a fast path needs the "one entry per id"
   invariant checked first: egraph.fd and ir_ser.fd pad the list).
2. Memory of `emit` at 1M lines (about 14 GB): the lowered IR and the
   checked AST both live through iropt and pe_ir (cmd_build keeps
   `program` for the PE88 fallback).
3. Incremental work: an edit re-runs the front end and all of iropt
   (CN36, CN42).
4. dump-c of the compiler: the range analysis in C generation, lowering's
   ownership post-passes, and the effects fixpoint (a worklist).

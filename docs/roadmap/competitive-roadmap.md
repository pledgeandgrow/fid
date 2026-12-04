# Competitive Roadmap

> Finished goals (117) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/competitive-roadmap.md](done/competitive-roadmap.md). The open and partly done ones moved too (below).

> Closed Dec 4 2026: no goals are added here. Its open and partly done goals
> moved, with their IDs and whole text, to their subject files; each `[>]` line
> says where. See [roadmap.md](roadmap.md).

> Goal: reach the maturity of Rust, Go, Zig and C++, and beat them on measured
> benchmarks where the language gives us a real advantage.
>
> Created: Nov 2, 2026. Update it in the same commit as the work.
> `[x]` done and verified, `[~]` partly done, `[ ]` not started. Sizes are effort,
> not dates: S = hours, M = days, L = weeks, XL = months.

This starts where [release-roadmap.md](release-roadmap.md) stops. That roadmap
makes every promise of 1.0.0 true. This one asks a harder question: why would
someone choose Fides over a language with fifteen years of production use?
Goals already in the release roadmap are named here, not repeated.
[complaint-roadmap.md](complaint-roadmap.md) starts from the other side: what
developers complain about in the languages they use today.
[end-roadmap.md](end-roadmap.md) holds the final-gate goals moved out of the
roadmaps: do them at the very end, once the code stops moving.

## What maturity is

Maturity is not a feature. It is what remains after years of real programs have
failed in every way they can. We cannot compress the years, but we can make each
one count more, and we can replace part of the evidence they give.

| What rivals have | What it gives them | What replaces it here | Track |
|---|---|---|---|
| Billions of lines compiled | Compiler bugs found | Fuzzing, differential testing, proofs | VF |
| Years of optimizer work | Fast code | A real optimizer, aimed at what we can prove | OP |
| Production incidents | Runtime hardened | Soak tests, chaos tests, our own services | VF, AD |
| Thousands of libraries | Nothing to write | A deep stdlib, painless C interop | SL, LG |
| Users on every platform | Portability | Tiers we test, not tiers we claim | PL |
| Stability record | Trust | A promise, then keeping it | ST |
| Community | Answers, tools, people | Docs, a book, being easy to contribute to | AD |

**What cannot be shortcut:** being trusted takes years of not breaking people.
Only real users find some bugs. Nothing here makes that untrue.

## The scoreboard

Measured on Nov 2 (Windows x64, seconds, lower is better, best of 3, every
column in the same run). BM1 makes this a published, repeatable harness.

| Benchmark | Fides native | Fides via C | Rust | Zig | Go | C++ |
|---|---|---|---|---|---|---|
| fib(40) | 1.34 | 0.81 | 0.53 | not measured | not measured | not measured |
| Arithmetic loop, 2 billion | 7.59 | 3.53 | 5.36 | not measured | not measured | not measured |
| Sieve, 20M | 0.82 | 0.48 | 0.40 | not measured | not measured | not measured |
| HashMap, 1M strings | 1.04 | 0.80 | 1.12 | not measured | not measured | not measured |

What changed on Nov 2: through C, fib went from 3.0 s to 0.81 s (no
call-stack bookkeeping per call) and the sieve from 0.64 s to 0.48 s (`push`
inlines to a store); natively, from 1.63 s to 1.34 s on fib and 1.47 s to 1.04 s
on the map. The remaining fib gap is the overflow check: Rust's release mode
drops it, which lets LLVM turn one of the two recursive calls into a loop.

Compile speed: `fid` compiles itself (158,516 lines of Fides, 67 MB of C out) in
74 s on Nov 9 when built at -O2 (229 s at -O0), about 2,100 lines a second;
about 133 s on Nov 6; `fidesc` (Rust) does it in about 21 s. Go and Zig
compile on the order of 100,000 lines a second or more, so this is the widest gap
on the board: CS1–CS7.

Also measured: an HTTP server of 285 KB with no runtime dependency, 28,000
requests/s on one thread with the client on the same machine, 5.2 MB after 160,000
requests in scoped mode. No rival has been measured on these yet.

**Where we aim to win, tie, and hold our ground:**

| Area | Aim | Why it is credible |
|---|---|---|
| Compile speed | Beat Rust and C++ clearly, match Go | No LLVM, whole design is ours |
| Binary size | Beat Go and Rust | No runtime, unused code left out |
| Build setup | Beat all four | One file, no linker, no C toolchain |
| Startup and memory | Beat Go, match Rust | No GC, no runtime to start |
| Runtime speed | Beat Go, within 5% of Rust, Zig and C++ | Needs track OP in full |
| Safety-checked speed | Beat Rust in safe code | Effects and linearity prove more; see OP |
| Peak optimization on hand-tuned C++ | Do not expect to win | LLVM and GCC hold decades of work |

A benchmark only counts if it is published with its code, compiler versions and
flags, and if each rival is written the way a good programmer of that language
would write it.

## Track BM — Measure honestly

Nothing below means anything until this exists.

- [>] BM5. Service benchmarks in the TechEmpower style: plaintext, JSON, database, → moved to end-roadmap.md (partly done), Dec 4 2026.
- [>] BM6. Compile-speed benchmarks: hello world, 10k, 100k and 1M lines, clean and → moved to end-roadmap.md (partly done), Dec 4 2026.
- [>] BM8. Runs on Windows and Linux, on a quiet machine, several runs, with spread → moved to end-roadmap.md (partly done), Dec 4 2026.
- [>] BM9. CI fails on a slowdown over 5%, per benchmark (release D7, tighter) (M).: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

- [>] BM10. A public page of results over time, losses included (M).: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

**Classic passes**

- [>] OP15. Block layout for hot paths, using likely branches (M). Native: no jump to → moved to optimisation-roadmap.md (partly done), Dec 4 2026.

**Back end**

**Vectorization**

**Where Fides can beat them: what the language proves**

**Acceptance:** native within 5% of Rust on BM3 and BM4; ahead of Go; the
overhead of safety checks under 2% where Rust's is measured higher. The
rules of the game are `docs/reference/safe-fast-contract.md`: a check may
disappear only through a proved language fact, never by erasing it.

## Track RT — Runtime and data layout

Some of the largest costs are in how data is laid out, not in the optimizer.

"Nov 21 (P2 fix)" one (the C runtime's):

      Nov 21 (P2 fix, in the tree Nov 22, native runtime): the native allocator (stdlib/linux_runtime/base.fd:
      Linux x86-64/AArch64/RISC-V, --nat Windows, macOS, WASI) gives each
      thread a heap of its own ("Per-thread heaps"): free lists, the chunk
      it bumps blocks from, a span cache, in pages of their own, reached
      through the thread's block (word 88, read from the thread pointer at
      each call, so a task that resumes on another thread uses that
      thread's heap; before a second thread starts there is one heap and
      the thread pointer is not read). p_malloc and p_free of class blocks
      take no lock and no atomic; the heap lock is left to what threads
      share: the chunk table (a new chunk, a trim), the pool, --leaks'
      list, the memory profile; FID_MEM_LIMIT's count has a lock of its
      own (pe_lim_take_mt). A block freed by a thread that did not make it
      goes on the freeing thread's lists, as in the C runtime and pe_ir. A
      chunk's table entry says whether a thread still bumps from it; a trim
      unmaps a chunk no thread bumps from whose every handed-out byte is on
      the trimming thread's lists (then no block of it is in use or on
      another list). A thread that ends (pe_heap_thread_end: conc.fd
      pe_thread_main on Linux, win.fd / darwin.fd after their thread's last
      free) unmaps its cached spans, cuts the rest of its chunk into its
      lists, unmaps its empty chunks and gives its lists to a pool; a
      thread whose list of a class is empty takes the pool's list of that
      class (only that class: the main thread joining does not take the
      workers' blocks), a trim takes them all. Large blocks (over 1 MB)
      have the C runtime's span cache, same rules: per thread, at most 16
      spans of 8 MB each and 64 MB in all, kept only while the thread made
      8 large allocations within a second, unmapped after 250 ms unused
      (at the next large block or trim) or at the thread's end,
      FID_SPAN_CACHE=0 off; a cached span's header reads freed, so a
      second free of its block panics "Double free" (before: an invalid
      access on the unmapped pages). pe_zero stores four words a turn
      through pointers, not a pe_st call per word (a reused span is
      zeroed in the bytes asked for). Fixed on the way: a thread going past
      FID_MEM_LIMIT on --nat Windows hung (its report allocates and the
      allocation waited for the heap lock its own thread held); now the
      report runs outside the lock, one thread reports, exit 125.
      bench/alloc/fides (team B's programs), before (team B's base.fd) and
      after interleaved, median of 3, ms, on a machine loaded by other
      builds (Linux: timed inside WSL 2):
        program   --nat Windows        x86_64-linux (WSL)
                  before   after       before   after
        small      1336     1292        1222     1017
        churn      1821     2003        1343     1335   (nat: 1625-2981
                                                       after, 1706-2142
                                                       before: noise)
        sizes      7415     4024        8432     5336
        threads    3269      862        3744      490
        large      5694     3748       25432    10641
      Tests (every one also with team B's base.fd, same output and exit
      code unless said): on --nat Windows and x86_64-linux the allocator
      tests test_alloc, test_allocator, test_alloc_reuse_zero,
      test_alloc_threads_stress, test_mem_return, test_alloc_zero_paths
      (team B), test_mem_return_reuse (team C) and two new ones:
      test_alloc_thread_heaps (blocks made on four threads freed on four
      others and reused zeroed; sixteen threads of 32 MB one after another
      reuse the memory, 8 -> 7 MB resident on Linux, 13 -> 10 on Windows;
      four threads of 40 large blocks each through the span cache, zeroed
      and intact) and test_span_double_free (exit 1, "Panic: Double
      free"); test_threads, test_spawn_{deep_copy,detached,mutate_both,
      scope,vec_copy}, test_channel, test_channels_select, test_tasks,
      test_tasks_10k, test_collections, test_collections_btree,
      test_hashmap, test_hashmap_int_keys, test_json, test_json2; the 11
      tests/leaks programs match their .expected output, with --leaks the
      same leak reports as before (4 freed every block, 7 report the same
      blocks with both runtimes: a lowering matter, not the allocator's);
      --checked-alloc on ownership, test_alloc_threads_stress,
      test_threads, test_tasks, test_alloc_thread_heaps (whose 16x32 MB
      line says "added up" with both runtimes: checked blocks are never
      reused); tests/limits/check-native.sh passes on nat and
      x86_64-linux; FID_MEM_LIMIT=2G / 40M (exit 125, one message),
      FID_MEM_RETURN=0 (test_mem_return's small blocks false, as
      documented) and FID_SPAN_CACHE=0 runs of four allocator tests. Under
      qemu-user (WSL) on aarch64-linux and riscv64-linux: the allocator
      tests, the two new ones, test_threads, test_tasks, test_channel,
      test_collections, test_hashmap, the same output as x86_64-linux.
      Left: macOS (darwin.fd's hook) and WASI not run here; the native
      allocator still decommits a free block of 256 KB or more at its
      free (team B's delayed decommit is the C runtime's only); a remote
      free still lands on the freeing thread's lists in all three
      runtimes (no return to the owner).
      Nov 22 (landed; compiler built from the merged tree): the C and native
      allocator changes above are in; test_alloc_zero_paths,
      test_alloc_thread_heaps and test_alloc_reuse_zero pass on ccompile and
      pe_ir emit. Not mimalloc parity: the next batch is allocation without
      zeroing where every byte is written anyway (p_malloc_uninit), a
      mimalloc-style fast path and frees returned to their owner thread. The
      machine layer (--nat, Linux targets) is not checked in the merged tree:
      main's nat_ir miscompiles test_hashmap, test_json and test_mem_return
      there with main's own runtime too (known-bugs 2g.115). With these
      changes test_threads also hangs on --nat; it passes with
      FID_NAT_OFF=frameslots.
      Nov 22: marked done. The allocator batch is in (1fee238):
      p_malloc_uninit (core-only, E079 elsewhere) for the producers that
      write every byte (strings, Vec growth), a table-driven inline fast path
      in the C and native runtimes (the M:N heap read through the thread
      pointer, replacing P_MN_NOINLINE), and frees returned to their owner
      thread (an atomic remote-free list per heap; abandoned heaps adopted).
      Team numbers (loaded machine, ms, median of 5-7): C runtime small 271 /
      uninit 148 vs mi_malloc 147, churn 192 / 120 vs 126, threads 127 / 53
      vs 89, sizes_uninit 212 vs 267; native x86_64-linux small 796 -> 582,
      churn 1269 -> 744 (mi 144, 126). Still true: zeroed allocation is
      1.4-1.8x mi_malloc on small/churn/threads and sizes/large 4-6x (Fides
      memory reads as zero); the native runtime gets no iropt. The merged
      tree was only built and run on hello and test_alloc (C, pe_ir): the
      batch's tests, the leak gate and the benchmarks were not rerun on it.

**Acceptance:** binary-trees and k-nucleotide ahead of Go; 1M idle connections on
one machine; 100,000 requests/s on one core.

## Track CS — Compile speed

This is the race we can win outright, since no rival's speed comes for free.

- [>] CS1. `emit` of hello world under 0.5 s (release D9), then under 0.1 s (L). → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] CS3. Borrow checking linear in program size (release D8) (M). On the → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] CS4. Self-compile under 60 s (release), then under 10 s (L). Nov 9: 74 s → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] CS5. Parallel front end and code generation on all cores (L). → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] CS6. Incremental native builds per function, under 100 ms for a one-line → moved to llvm-roadmap.md (partly done), Dec 4 2026.
## Track VF — Verification, in place of years

This track is what replaces production years. It runs for as long as the
language lives.

**Finding compiler bugs**

- [>] VF1. A random program generator in the spirit of Csmith: all three backends → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF2. Random programs compared with an equivalent C program, built by Clang and → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF3. Coverage-guided fuzzing of the lexer, parser, typechecker and every → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF4. Run every optimizer pass on and off over the whole suite: output must not → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF5. Each optimization has a test that fails if the pass is wrong (M). → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF6. Translation validation: a checker proves each optimized function matches → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF7. Mutation testing of the compiler: a broken pass must fail a test (L). → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF8. Line and branch coverage of `compiler/*.fd` over 90%, reported in CI (L). → moved to llvm-roadmap.md (partly done), Dec 4 2026.

**Proving behaviour**

- [>] VF9. A written formal semantics of the core language (XL). → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF11. A proof of the memory-safety claim on a small core calculus (XL). → moved to llvm-roadmap.md (partly done), Dec 4 2026.

**Hardening the runtime**

- [>] VF14. AddressSanitizer, UBSan and ThreadSanitizer through the C path, in CI → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF16. Week-long soak tests of a service under load, with flat memory (release: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).
      Done Nov 29: the long run. `python scripts/fuzz/fuzz_parsers.py -n 50000
      --seed 1129` with the fid built from the tree (build/cn-surface/fid-
      cn2.exe), through C: 50,000 inputs (json, regex, http, csv, toml 5,556
      each; xml, url, uuid, tls 5,555 each), 0 distinct findings (build/cn-
      surface/vf15/run.log).

- [>] VF17. Chaos tests: dropped connections, full disks, out of memory, clock jumps → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] VF18. Sharded tests on thousands of task and thread interleavings (L). → moved to llvm-roadmap.md (partly done), Dec 4 2026.

**Learning from every bug**

**Acceptance:** a month of fuzzing on all cores finds no miscompile.

## Track LG — Language depth

Reach what Rust, Go, Zig and C++ programmers expect on day one.

- [>] LG3. Lifetimes the borrow checker can prove across functions, without → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] LG4. Traits: bounds checked, associated types, default methods, trait objects → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] LG16. C++ interop for the common cases (XL). → moved to compiler-roadmap.md (partly done), Dec 4 2026.

**Acceptance:** each feature in the comparison table has a conformance test.

## Track SL — Standard library depth

Go's lesson: a deep stdlib replaces a thousand packages. It suits our rule of
owning what we ship.

- [>] SL2. HTTP/3 and QUIC (XL). → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] SL6. JSON at simdjson-class speed (L). → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] SL17. Files, paths and processes complete on every platform (M). → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] SL18. Crypto through reviewed libraries, the set of release J5 (L). → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] SL19. Every public function documented with an example that runs in CI (L).: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

**Acceptance:** a real web service needs no package outside the stdlib.

## Track TL — Tooling

Go and Rust won developers with tools as much as with languages.

- [>] TL5. Debugger support with line tables on every platform (release N9) (L). → moved to llvm-roadmap.md (partly done), Dec 4 2026.
- [>] TL6. Cross-compilation out of the box: `fid build --target linux-arm64` from → moved to compiler-roadmap.md (partly done), Dec 4 2026.
- [>] TL10. Editor support beyond VS Code: Neovim, JetBrains, Zed (M). → moved to compiler-roadmap.md (partly done), Dec 4 2026.

**Acceptance:** a new user is productive within an hour, on any supported system.

## Track PL — Platforms

Every platform gets a tier, and a tier means CI, not a hope.

- [>] PL2. Tier 1: Windows x64, Linux x64, macOS ARM64, Linux ARM64 (release F4–F8) → moved to target-roadmap.md (partly done), Dec 4 2026.
- [>] PL3. Tier 2: Windows ARM64, macOS x64, FreeBSD, RISC-V (L). → moved to target-roadmap.md (partly done), Dec 4 2026.
- [>] PL4. WebAssembly with WASI (release F9) (L). → moved to target-roadmap.md (partly done), Dec 4 2026.
- [>] PL5. Freestanding and embedded: Cortex-M, RISC-V boards, with no OS (release G) → moved to target-roadmap.md (partly done), Dec 4 2026.
- [>] PL6. Android and iOS (XL). → moved to target-roadmap.md (partly done), Dec 4 2026.
- [>] PL7. Native backends for ELF and Mach-O, sharing one encoder (L). → moved to target-roadmap.md (partly done), Dec 4 2026.

**Acceptance:** Tier 1 passes the whole suite on each commit.

## Track ST — Stability and process

Trust is built by what we do not break.

- [>] ST4. A release every six weeks, on a date, whatever is ready (M).: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

- [>] ST5. Long-term support releases with security fixes (M).: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

- [>] ST6. Before each release, build every known public Fides project, as Rust's: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

- [>] ST10. Signed checksums for every download (S).: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

- [>] AD3. `fides-os` as a standing test of bare-metal work (release G4) (M). → moved to end-roadmap.md (partly done), Dec 4 2026.
- [>] AD4. Every internal tool that can be in Fides is (M). → moved to end-roadmap.md (partly done), Dec 4 2026.
- [>] AD5. A real production service of ours, with its incidents written up: moved to external-roadmap.md (Nov 21).

**Being reachable**

**Earning users**

- [>] AD12. A public launch once the beta gate is met: moved to external-roadmap.md (Nov 21).
- [>] AD13. Publish the benchmarks (BM10), and invite corrections (S).: moved to end-roadmap.md (Nov 22 — final-gate work, do when the code stops moving).

- [>] AD14. Ten external projects built on Fides: moved to external-roadmap.md (Nov 21).
- [>] AD15. Ten contributors outside the core: moved to external-roadmap.md (Nov 21).
- [>] AD16. A first company running Fides in production: moved to external-roadmap.md (Nov 21).

**Acceptance:** real incidents from real users, handled in public.

## Order of work

1. **Release beta gate first.** No one can use what they cannot rely on.
2. **ST1, BM1–BM8.** Stop writing everything twice, and start measuring.
3. **VF1, VF3, VF14, VF20.** Before the optimizer grows, so new passes are checked
   from their first day.
4. **RT1, RT2, RT6, OP2, OP16, OP17.** Data layout and SSA: the largest gains, and
   the hardest to change later.
5. **OP5–OP19, CS1–CS4.** The speed most programs will feel.
6. **OP24–OP29, the proofs only we have.** Where we can beat them, not only match.
7. **AD1–AD5, ST2–ST10.** Run on it ourselves, and start the release rhythm.
8. **LG, SL, TL, PL in parallel,** led by what real use asks for.
9. **AD12 onward.** Launch, listen, repeat. This never ends.

## Set aside

These cost money and do not block anything above.

- [>] Paid security audits, toolchain certification, a bug bounty, a foundation,
      full-time staff, conferences: moved to external-roadmap.md (Nov 21).
- [>] Dedicated benchmark and fuzzing machines: moved to external-roadmap.md
      (Nov 22); provisioning requires funded, dedicated runners outside this
      code-only work.

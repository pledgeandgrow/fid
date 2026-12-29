# 0017: Compiler parallelism — IR ownership and a pass manager

- **Status:** proposed 2026-12-22. Design + scoping; NOT implemented. This is
  the "is the 500 s compile worth the investment" document: what parallelizing
  the self-hosted compiler would take, what blocks it today, and a staged path.
- **Grounded in measurement** (the 100k-line profile, `fid emit --time`, Dec 22,
  build/fid-gas4): front end 6.0 s, lower 1.8 s, **iropt (mid-end) 23.0 s**,
  native code 3.4 s; the native self-emit is 499 s / 5.41 GiB (benchmarks.md
  Dec 4-5). Within iropt the time is concentrated: **paramrange 8.96 s (39%)**,
  inline2 3.50 s (15%), midend 3.28 s (14%), icf 1.32 s, iv 0.97 s.

## The opportunity

The mid-end is ~80% of a large build and runs per-function passes that are, in
principle, independent. On a 4-8 core machine that is real headroom. But the
honest framing from the feasibility work (Dec 22): **this is not a "spawn
threads over functions" change.** It is building the piece of an LLVM-style
pass manager the compiler never had — IR ownership, per-function isolation, and
a deterministic schedule. Multi-session, high-risk (it edits the compiler that
compiles itself), and the payoff must be measured before the rest is committed.

## What exists today (the feasibility gate, Dec 22)

- **fid has true OS threads.** `stdlib/parallel.fd` runs `par_sum`/`par_dot`/the
  work pool across OS threads via `spawn` / `p_thread_spawn`; pe_ir programs get
  them through `CreateThread` (pe_runtime/conc.fd:15), the interpreter through
  Rust `std::thread` (sync.fd:4). The mechanism is real.
- **Some passes already bound their own work** — the precedent to follow, not
  reinvent: the e-graph caps growth (`EG_MAX_NODES`/`EG_MAX_WORK`, scaled from
  each function's seed and capped, egraph.fd:62/149/198); inline2 carries a
  budget (`g_ime_inl_charged` vs `g_ime_inl_allow`, iropt_me.fd:1255); spec only
  clones hot values and witnesses each clone.

## What blocks naive parallelization (the hard part)

1. **The interpreter cannot do it.** parallel.fd:9-10: a spawned thread gets a
   *fresh* Interpreter with no shared side-table, and pointers passed to threads
   become 0. So `fid run`-based dev/test of the compiler cannot share the IR
   across threads. Any parallel path is **native-`fid.exe`-only** and untestable
   the normal way — a real development cost, not a footnote.
2. **Shared mutable IR.** `iropt_native` (iropt.fd:380) mutates one `IrModule`
   in place. Two threads touching it race. Parallelism needs each function's IR
   owned by one worker at a time — an ownership model the compiler does not have.
3. **Passes write globals.** `peir_range_ops` (paramrange's hot spot) stashes
   results in `g_peir_kept_lo/hi` (checks.fd:6708). Parallel runs need per-call
   output, i.e. refactoring a *core* analysis that bounds-check elimination also
   uses.
4. **Spawn args are simple values.** `parallel.fd` pushes `Vec<i64>`/`i64`; the
   `IrModule` is a complex shared structure, and BG256 forbids function values
   crossing threads. Getting IR to workers needs a shared-pointer workaround.
5. **Interprocedural passes are not per-function.** inline/inline2, paramrange,
   icf, dynspec/hofspec cross function boundaries; they need a worklist or a
   phase split, not a flat parallel-for.

## Design (the shape of a real fix)

**IR ownership.** A function's IR is owned by exactly one worker during a
per-function pass; workers never share a mutable function. Module-level state
that passes write (range globals, weight tables) becomes per-worker or
pre-partitioned, joined at a barrier.

**A pass manager with a declared schedule.** Each pass declares itself
*per-function* or *interprocedural*:
- **Per-function passes** (fold, sccp, dce, gvn, licm, iv, promote, midend, …)
  run across functions in parallel within a phase; a barrier separates phases
  (one phase's output is the next's input). This is the ~25-30% that is safely
  parallel and the right first target.
- **Interprocedural passes** (inline2, paramrange, icf, spec/dynspec/hofspec)
  run on a worklist or in a serial phase; paramrange's *inner* `peir_range_ops`
  calls are per-function and order-independent (min/max joins), so its analysis
  can parallelize even though its fixpoint cannot.

**Determinism is the contract.** The compiler must emit identical output
regardless of thread count or schedule. Per-function passes are independent and
the joins are order-independent (min/max), so a parallel run is reproducible by
construction — but this must be *tested* (same bytes at 1 thread and N threads),
not assumed.

**Native-only, gated.** Off by default behind `FID_COMPILE_JOBS=<n>` (or
`--jobs`, reusing the test-runner's flag); the interpreter path stays sequential.
The build cache (inc.fd) already keys on env, so a parallel build never reuses a
sequential one's artifacts.

## Staged plan (measure at each gate, stop if the prize is small)

1. **Gate 0 — feasibility spike (off-default, native only).** Parallelize
   *one* self-contained per-function pass (suggest `gvn` or `dce`, or paramrange's
   inner `peir_range_ops` loop) over a function chunk, per-call output, behind
   `FID_COMPILE_JOBS`. Measure the 100k-line profile. **If a single pass's
   parallel win is below the noise, stop — the rest is not worth it.**
2. **Gate 1 — IR ownership + the per-function phase.** Refactor the per-function
   loop (iropt.fd:635+) to own each function's IR per worker; parallelize the
   per-function phase; barrier; verify byte-identical output at 1 vs N threads.
   This is the ~25-30% (midend/iv/promote/…) — a safe, modest win.
3. **Gate 2 — paramrange's analysis loop.** Per-call output for
   `peir_range_ops` + parallel per-function analysis (order-independent joins).
   The 39% — the biggest single prize, but it touches a core analysis.
4. **Gate 3 — interprocedural (inline2/icf).** Worklist-parallel; hardest, do
   last, only if Gates 1-2 paid.

Each gate is its own kill switch and its own measured number. No gate defaults
on without the suite green + a byte-identical-output check at multiple thread
counts.

## What it does NOT fix

- **The peak memory** — 5.4 GiB at proposal time, about 2.7 GB since the Dec
  25 early-free work (../benchmarks.md). Parallelism multiplies memory (each
  worker holds IR);
  it does not reduce the peak. The memory wall (compile-mem) is separate —
  per-pass work ceilings and smaller IR representations are that lever.
- **Normal-code runtime.** This is compile time only.
- **The interpreter build.** It stays sequential by necessity.

## Done when (for the whole proposal)

- `FID_COMPILE_JOBS=N` parallelizes the per-function phase; output is
  byte-identical at N=1 and N=8 on the suite and on compiler/main.fd.
- The 100k-line profile shows a measured mid-end win (target: the per-function
  ~25-30% actually dropping, then paramrange if Gate 2 lands).
- Every parallel path is gated, off by default, and the interpreter is unchanged.
- The build cache never mixes parallel and sequential artifacts.

## Decisions to make

- **D1.** Is the 500 s self-compile a real pain worth this investment, or is the
  27 s / 100k-line case (what users hit) enough? This proposal assumes the
  former; if not, stop after Gate 0's measurement.
- **D2.** Per-function ownership (safe, ~25-30%) only, or push into
  interprocedural (paramrange/inline2, the big prizes, the hard part)?
- **D3.** Native-only is a real cost (no `fid run` testing of the parallel
  path). Accept it, or invest in making the parallel path interpreter-testable?

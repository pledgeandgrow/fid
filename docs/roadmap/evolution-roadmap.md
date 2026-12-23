# Evolution Roadmap — Ideas From Other Languages

> Finished goals (9) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/evolution-roadmap.md](done/evolution-roadmap.md). This file keeps the open and partly done ones.

> Language features that Fides does not have, taken from newer or research
> languages (Goose, Hylo, Vale, Pony, Swift, Koka/Roc/Lean, Zig, Odin/Jai,
> Erlang/Gleam, Dafny/SPARK, Unison), and ideas no known language has that
> Fides' own toolchain makes possible (EV17-EV24). EV1-EV24 were checked
> against docs/reference/reference.md and the repo on Nov 24 2026;
> EV25-EV28 were added Nov 28 after comparing Unison. None is in the
> language today.
>
> Estimates are judgments, not measurements. **First version**: it runs and
> its own tests pass. **Solid**: it works on run, C, pe_ir and nat, has
> negative tests, passes the full gate, and survives a review pass. The gap
> is real: generics (0002) landed in two days, and the Nov 22 review still
> found 125 bugs (bugs-roadmap.md).
>
> Sizes: (S) days, (M) weeks, (L) months.

## Before any of this

Two costs come on top of every entry:
- **The test cycle.** A self-hosted build is about 10-15 minutes and the
  full gate hours (the whole-suite run lane alone up to 3): a few verified
  iterations a day, however fast the code is written.
- **Using a feature in the compiler.** compiler/*.fd is built by the
  pinned stage 0 (scripts/stage0.sha256): new syntax cannot appear in the
  compiler's own source until stage 0 is re-pinned to a fid that has it.
      Done Dec 1: the whole suite ran with `fid` as the compiler, the
      v0.8.8-unstable fid.exe (a 3-stage, fixpoint-checked build), on the
      three Windows lanes (scripts/suite-all.sh, `fid run` of the same C-built
      fid as the reference, so the run lane is compared with each): of about
      1,560 programs, 1,532 pass through C, 1,525 on emit (pe_ir), 1,536 on
      --nat. Every failure was sorted: wrong reference (the interpreter has no
      sockets or drops), missing system libraries, pe_ir gaps 0.8.7 has too,
      and four bugs, BG499-BG502, fixed the same day. BG108's tests
      (test_midend_rotate, test_verify_peir_rotate) pass on all three lanes.

## Phase 1 — small, low risk (about a month)

- [ ] EV4. Generators (M). From Python, C#.
      `yield` is a keyword, but `yield e` "evaluates `e`: not implemented
      as a suspension" (reference §10.2). Green tasks already switch
      stacks on every backend, so a generator can be a task that suspends
      at each `yield`. The risk is ownership of values that live across a
      `yield` point.
      First version: about a week. Solid: 2-3 weeks.

## Phase 2 — the security niche (about two months)

- [ ] EV5. Proved contracts (M, then L). From Dafny, Liquid Haskell, SPARK.
      `given e` is checked only for constant arguments and `ensure e` is
      parsed and not checked (reference §2.1).
      Step 1 (M, 1-2 weeks): prove `@crashfree`'s "no division by zero"
      and "no out-of-bounds index" from the range analysis that already
      drops checks (compiler/checks.fd), with no solver.
      Step 2 (L, 2-3 months+): prove `given`/`ensure` with an SMT solver.
      z3 is not part of the compiler today: scripts/rules-smt.sh calls it
      from Python for the rewrite rules. Either z3 becomes an optional
      external tool (against "no external dependencies"), or Fides gets
      its own solver for integer arithmetic (+1-2 months). Loops need
      invariants.

- [~] EV6. Isolated values across threads (M-L). From Swift (region-based
      isolation), Pony (`iso`).
      First slice implemented: a `str`, `Vec` or `HashMap` sent to `spawn`,
      raw `p_thread_spawn` or a channel is isolated before the receiver can
      see it. A fresh temporary or a variable the lowering proves to be on
      its last use is consumed; `p_send_move` moves it without a copy when
      every owner count it reaches is one, and otherwise copies it whole
      and drops the sender's owner. A value still owned by the sender is
      copied whole. Channels and raw thread spawns no longer accept
      structs, enums, tuples, arrays, `Option`/`Result` or `Box`, which
      crossed as pointers into the sender.
      Second slice implemented: the copy-on-write owner counts (counted
      `str` headers, `Vec`/`HashMap` share boxes) are atomic, with the
      first-share transition published by a compare-and-swap, so ownership
      stays exact even when two threads reach one value through a route
      isolation does not close (a mutable global, shared memory in
      `unsafe`, a raw-word cast): no count corruption, no double-free.
      Async task arguments, which are shared through counted ownership
      rather than deep copies, are memory-safe on the same counts. The
      cost is a locked instruction on each copy/drop (~8-9% on a
      copy-heavy microbenchmark). What atomic counts do not order is the
      contents: a mutation racing an unordered copy through such a route
      is still a data race, though no longer memory corruption.
      Left for the solid version:
      static region/unique types rather than a run-time uniqueness scan,
      values held in struct fields (typed channels that can own
      aggregates), and the stdlib audit.
      Dec 17: the static-uniqueness leftover was picked into batch 1 of
      optional-roadmap.md (B1.3). Its analysis: `@linear` types (§8.7)
      already implement most of uniqueness (a linear value moves rather
      than copies and is consumed exactly once); what separates linearity
      from Pony's `iso` is that a unique value can be lent out and become
      unique again when the borrow ends. The proposal question is whether
      `unique` is a mode on ordinary types or a wrapper type in the
      spirit of sync.fd's `Mutex<T>`.
      Nov 29: the globals clause is now partly closed -- the CN52 read
      side checks reads of written globals from threads on both backends,
      with `unsafe` as the documented publish-before-spawn escape, and
      Mutex<T> (private fields, get/set/update) exists in sync.fd as the
      first guarded-state type. Mutable data meant to be
      shared remains behind mutexes, atomics or controlled shared memory.
      First version: about 2 weeks. Solid: 1-2 months.
      Stdlib audit so far: the concurrency modules proper (async, atomic,
      channel, sync) hold no mutable module state; 17 others do without
      internal synchronization (asset, audio_mixer, ecs, events, game,
      http2_tls, https, jni, jobs, matchmaking, mongodb, nn_module,
      physics3d, privacy, router, tensor, vision). The write side of their
      globals is policed by the race check in any program that reaches
      them from a thread, so the exposure is a module that spawns inside
      or is written through a raw-word route, not ordinary use.
      Validation note: the fidesc interpreter now lays strings out as
      counted headered strings in aligned flat memory, runs the runtime
      layer's word arithmetic, and replaces the byte-copy loops with a
      memory move as the native backends do, so the allocator thread
      stress tests (test_alloc_threads_stress, test_alloc_thread_heaps)
      run correct on it — before, they panicked on the first unheadered
      string. The same fast path is not yet in the self-hosted
      interpreter (compiler/interp.fd), which still walks the byte loops.

- [ ] EV29. Sandboxed FFI: native libraries in a memory sandbox (L).
      From RLBox/wasm2c (Firefox's isolation of image and font parsers).
      Capabilities (CD1, now per-symbol `ffi:name` grants) answer "may this
      dependency link native code"; they cannot answer "what can that code
      do", because once native code runs in-process it reads and writes
      the whole address space. That is inherent to raw FFI in every
      language. The one design that closes it: build the C library to
      wasm, compile the wasm to C (the wasm2c route) or run it on the
      project's own wasm backend, and link it behind generated glue — the
      library then executes inside a linear-memory sandbox and *cannot*
      reach process memory outside its own region by construction, so a
      malicious or compromised dependency's FFI surface is bounded by the
      arguments it is passed. Fides is unusually placed for it: the wasm
      encoder and backend exist (no new backend needed), extern blocks
      are already machine-readable in the source, so the marshalling glue
      can be generated from the same declarations the capability check
      reads, and cd1 already knows exactly which symbols a pact uses.
      Step 1: extern blocks marked (or granted) for sandboxing lower to a
      wasm2c-style module plus generated thunk glue; scalars, strings and
      buffers copy across the boundary. Measure the overhead (RLBox
      reports roughly 1.2-2x on the library's own work).
      Step 2: struct-by-value and callback support; `fid audit` reports
      which externs run sandboxed.
      What this does not do: protect the host from a library that is
      passed sensitive data it then mishandles inside its own sandboxed
      execution (that is what @secret is for), and step 1 does not cover
      libraries that need their own threads or syscalls (they stay on the
      process-isolation pattern: a helper binary behind a narrow IPC
      protocol, which ark could generate from the same extern blocks).
      First version: 3-4 weeks. Solid: 2-3 months.

## Phase 3 — the biggest friction (about three months)

- [ ] EV7. Projections (L). From Hylo (`subscript` with `yield`).
      References cannot be returned freely: a returned borrow must be tied
      to an input (reference §8.4), which can make projections awkward. A
      projection lends access to the caller without returning a reference,
      so `get_mut(i)` becomes safe without an explicit lifetime. It fits the
      restricted-reference design
      exactly. New syntax, plus type checker, borrow check, escape check
      and lowering. Write a design proposal first, as for generics (0002)
      and ownership (0004).
      First version: 3-4 weeks. Solid: 2-3 months.

## Later, if users ask for them

- [ ] EV9. Struct-of-arrays layout (M-L). From Jai, Odin, Zig's
      `MultiArrayList`.
      `@soa` on a `Vec<Particle>` stores each field as its own array: good
      for SIMD and caches, and for stdlib/ecs.fd and physics3d.fd. A second
      Vec layout across core, the C runtime's PVec and pe_ir's inlined Vec
      paths (fragile: BG7 broke them for f32).
      First version: 2-3 weeks. Solid: 1-2 months.

- [ ] EV10. Supervised tasks (L). From Erlang, Gleam.
      Today a panic in any task ends the whole program (from-go.md). A
      supervisor restarts a failed task instead. The hard part is
      recovering from a panic the same way on four backends: a dead task
      leaves memory, owner counts and held locks behind.
      First version: 3-4 weeks. Solid: 2-3 months.
      Dec 17: picked into batch 1 of optional-roadmap.md (B1.1), whose
      analysis adds: CN74's semantic decision must land first (the same
      panic behaviour on every backend); EV6's atomic owner counts are
      what make isolation sound at all; and per-task arenas (0005,
      decision D2) are the cheap teardown — a task whose heap is one
      arena is freed in one step, locks included if arena-scoped.
      Common-Lisp restarts were considered and rejected for isolation:
      they repair errors, not corruption.
      Dec 17 (later): CN74's decision landed as proposal 0012 with its
      interpreter leg — the precondition this entry waited on. The
      supervisor's interface exists (`task_panicked`); what a
      supervision tree still needs is the C/native legs of 0012, then
      restart policy as a library (no new syntax: a supervisor is a
      task that observes and re-spawns). The design is proposal
      [0012-task-panic-containment.md](../proposals/0012-task-panic-containment.md),
      the CN74 decision record.

- [ ] EV11. Generational references (L). From Vale.
      A reference that can be stored, checked cheaply on each use: an
      escape hatch for graphs, where Fides uses indices today. Needs a new
      pointer representation and allocator header in three runtimes
      (core, the C runtime, pe_runtime/linux_runtime) and a check on every
      use. Unlike a lifetime-tied view struct, it would support long-lived
      graph edges without borrow lifetimes: last priority.
      First version: 1-2 months. Solid: 3+ months.

## From Goose

Goose (github.com/aardappel/goose, Nov 2026) keeps all data on
compiler-assigned bump stacks freed at scope exit: no allocator, no GC, no
reference counting. Adopting that model would replace Fides' ownership
model, so it is not proposed. These parts fit on their own:

- [ ] EV12. Slices (S-M). `T[:]`, a view of part of a Vec or array that
      cannot outlive it. Fides has no slice type (reference §3.1); the
      rule that references cannot escape already gives the safety.
      Nov 28, stopped by request before verification: stdlib/slice.fd and
      tests/bootstrap/test_ev12_*.fd (8 files) exist; the agent was adding a
      borrow-checker test when stopped. Not run by the parent; the compiler
      changes are not in any built fid (the tree type-checks: `check
      compiler/main.fd` no errors).
      Nov 28 (evening), first run ever: every ev12 _fail test is rejected,
      test_ev12_slice_after_use prints 3 — but test_ev12_slices does not
      compile: `s[i]` yields a reference and `int_to_str` takes i64 by
      value ("only reference parameters can borrow", line 41). Slice
      indexing producing a reference without a copy or auto-deref is the
      unfinished piece.
      Nov 28 (late), root cause pinned exactly, in compiler/escape.fd
      (NOT the parser: `s[i]` rewrites to `s.get(i)` correctly, an
      explicit `s.get(0)` fails identically; a local slice fails too;
      `var x: i64 = s[0]; int_to_str(x)` passes — the copy through a
      typed local launders the roots). The mechanism: escape.fd:2081 —
      BG16's rule flows the receiver's roots into the result of a method
      whose receiver type can hold references (`Slice<'a, T>` holds
      `&'a Vec<T>`, unlike `Vec<T>`, which is why `v.get(0)` compiles and
      `s.get(0)` does not) when the result type "is or holds" a type
      parameter (`get -> T`, ret_tparam). BG16 is right for
      `Option<&T>.unwrap()` — there the result genuinely can be the
      stored reference — but over-conservative for `Slice.get` because
      the instantiation T=i64 is written at the use site (`s: i64[:]`)
      and a copy of an i64 is owned, whatever struct it came from.
      The fix, spec-shaped: when the receiver's instantiation of the
      result's type parameter is statically known at the call site and
      cannot hold references, ret_tparam must not fire. That needs the
      generic type arguments threaded to the method-call checking in
      escape.fd — real work, not a one-liner; the soundness question to
      answer first is whether enum payloads/tuple type arguments can
      ever be reference types in this language at all (if not, the bare
      `-> T` case is owned by construction and BG16's net can narrow to
      results that merely HOLD a type parameter).
      Nov 28 (late), that question answered: YES — `Option<&i64>` is valid
      code (test_borrow_valid_patterns.fd, test_references.fd), so enum
      payloads can be references and BG16's conservatism is load-bearing;
      the cheap narrowing is dead. The remaining honest fix is
      instantiation-aware escape checking: at `s.get(0)` with `s: i64[:]`
      the result is a copy of an i64, owned by construction. One
      slice-specific shortcut worth weighing: T in `Slice<'a, T>` can
      never itself be a reference type in safe code, because the field is
      `&'a Vec<T>` and `Vec<&X>` is rejected (test_escape_store_fail) —
      so for Slice exactly, the ret_tparam flow can never fire
      legitimately. Whether to special-case that or do the general
      instantiation threading is a design call; the general one is the
      right shape if escape checking ever moves post-mono, where `get`'s
      concrete T=i64 return makes ret_tparam false on its own.
      Nov 28 (late), implemented: esc_ret_may_ref in compiler/escape.fd —
      the ret_tparam flow no longer fires when every type parameter the
      result is or holds occurs in the struct's fields inside Vec/HashMap
      element positions (positions that reject reference elements in any
      valid instantiation, test_escape_store_fail), matched positionally
      between the impl's and the struct's parameter lists; anything
      unresolvable keeps the old conservative behaviour, function type
      parameters stay reference-capable, and Option<&T>.unwrap() is
      unaffected because Option's payload positions are not Vec/HashMap
      element positions. The soundness controls
      (test_escape_unwrap_fail, test_escape_store_fail,
      test_borrow_valid_patterns) decide whether this holds; validation
      validation batch on a purpose-built compiler (build/ev12b): PASS.
      test_ev12_slices compiles and prints exactly its expected output,
      test_ev12_slice_after_use passes, all six ev12 _fail tests still
      reject, and the soundness controls are unchanged:
      test_escape_unwrap_fail (Option<&i64>) and test_escape_store_fail
      (Vec<&i64>) still error, test_borrow_valid_patterns still runs.
      EV12's remaining gaps are the ones this validation does not cover:
      suite legs on the other backends.
      Nov 29 (legs, build/fid-tcheck.exe): all six ev12 _fail tests reject
      on check; test_ev12_slices and test_ev12_slice_after_use emit and
      run byte-identically. Two findings: (a) the expected-output comment
      line for tail_of(mid).len() says 3 but the correct value is 2 --
      sub_from gives n = self.n - a, and the Nov-28 build that printed 3
      had the stale-length bug; the comment is stale spec, not a
      divergence. (b) `fs[0]` on an `f64[:]` prints the element's raw
      bits (4612811918334230528) instead of 2.5, on run AND emit -- the
      generic-reference f64-return bug slice.fd:30 already documents as
      worked-around (slice_elem); the workaround no longer holds on the
      current tree, so a real regression sits in mono/lower's generic
      reference-method f64 return. Left open as a tree bug, not an EV12
      gap.
      Alias CN65 (cons-roadmap.md, was [ ]), merged here Dec 4 2026. Its entry, as it was:
        CN65. Slices (L). Finishes EV12.
        Today: there is no slice type (reference §3.1); a function that
        reads part of a `Vec` takes the `Vec` and two indexes. EV12 is not
        started.
        Done when: `&[T]`, a pointer and a length, bounds-checked and not
        storable like other references, is a type a parameter and a local may
        have; `v[a..b]`, slices of strings and `for x in slice` work on every
        backend; the borrow rules of §8.4 apply; conformance tests.

        Nov 30 IMPLEMENTATION MAP (from architectural investigation, no
        code yet): the decisive problem is representation. Every value in
        the language today is one machine word -- str and Vec are single
        pointers to heap objects with headers. A slice is fat: pointer +
        length, two words, and the done-when forbids the heap-boxing
        cheat that would make it one word (it must be a borrow, not an
        allocation). The phases, in order:
        1. Type: add a variant to the Type enum (compiler/ast.fd:101),
           shaped like Ref(Box<Type>, bool) -- element type plus
           mutability. The exhaustiveness checker enumerates every match
           site (the CN63 arity migration proved the pattern: ~176
           mechanical sites; additive here, so most arms just need a
           fallthrough or panic).
        2. Parser: `&[T]` in type position (parse_type) and the `v[a..b]`
           slice-expression syntax -- a new Expr::Slice or a desugar.
           Reference the CN63 parse-time desugar machinery in parser.fd
           for how additions wire in.
        3. Lowering representation: the core surgery. The workable design
           is the classic pair-splitting one -- the typechecker sees one
           slice-typed binding, the lowerer allocates TWO slots (ptr,
           len) per slice local and TWO IR parameters per slice function
           parameter. Touch points: allocas/var_ast_types parallel arrays
           (lower.fd:884 construction), parameter lowering, call-site
           argument marshalling. This is where the multi-session cost
           lives: every backend consumes the IR the same way, so getting
           the IR shape right is backend-neutral, but returns and
           struct-adjacent paths all assume one-slot-per-value.
        4. Slice construction `v[a..b]`: bounds-check a and b against the
           Vec len (Vec indexing already bounds-checks -- copy that
           machinery), compute ptr = vec data + a*elemsize, len = b-a.
        5. Indexing and `for x in slice`: index desugars through the len
           half with the same bounds-check shape; for-in follows the
           CN64 parse-desugar pattern (counter + len comparison).
        6. String slices: str is a heap object with a header; a string
           slice cannot reuse phase-4 layout verbatim -- decide whether
           &str-slices are byte ranges into the same object (no
           allocation, but the len half is byte count) before starting.
        7. Borrow rules of §8.4: slices alias the source Vec -- the
           borrow checker must treat a live slice as a borrow of the
           source; look at how &T parameters are tracked today.
        Do NOT attempt the heap-boxing shortcut: it allocates, violates
        the not-storable requirement backwards, and would have to be
        ripped out.

- [ ] EV14. Variable-size enums (M-L). Each value takes the size of its
      own variant instead of `(1 + max payload)` words; Goose reports 4x
      less memory than a Rust `enum` on its benchmark. An array of them
      can be iterated, not indexed.

- [ ] EV15. Returning an error several frames up (M). `return err from
      load` leaves a function any number of frames up the stack, checked
      statically, with no `Result` or `?` on each call.

## Only possible with an own toolchain

Ideas that need what Fides has and LLVM-based languages do not: the
effects of every function, four independent backends, and checks run on
the final machine code. No language is known to do these; each entry names
the closest existing tool. Checked against the repo on Nov 24: none is
done, some are half there.
      Done Nov 29 (the first version). Verified with the fid built from the
      tree (build/cn-surface/fid-cn2.exe, Nov 29): test_ev16_case_functions
      matches its expected output on run, emit, --nat and ccompile, and the
      five test_ev16_*_fail files are rejected with their messages (a missing
      variant, a second case, different signatures, a method, a plain
      definition beside cases). Reference section 2.1 describes case
      functions.

- [ ] EV17. The compiler writes the OS sandbox (M-L).
      The effects of everything `main` reaches (reference §9.1) become a
      kernel filter installed at start: seccomp-BPF and Landlock on Linux,
      a job object / AppContainer on Windows, pledge/unveil on OpenBSD. A
      program whose source never touches the network cannot open a
      socket, even after an exploit or a compiler bug. Closest: OpenBSD
      `pledge` (called by hand), Capslock for Go (analysis, no
      enforcement), Deno permissions (set by the user at run time).
      Proposed in docs/reference/vision.md (`--isolate`), not
      implemented. The allowlist must include the runtime's own system
      calls (allocator mmap, threads, the signal stack).
      First version (Linux, stdlib/linux_runtime and the C runtime): 1-2
      weeks. Solid (every OS, `sandbox { }` blocks too): 1-2 months.
      Alias XT57 (target-roadmap.md, was [ ]), merged here Dec 4 2026. Its entry, as it was:
        XT57. `pledge` and `unveil` from capabilities (M): the program's
        effects (EV17) become a `pledge` promise string at start; a test that
        a forbidden call is killed.

- [ ] EV18. Diverse redundancy (M, then L).
      `@redundant` already makes two channels and a voter
      (compiler/mono.fd, safety-rules.md SR-19), but both are compiled
      the same way, so one compiler bug breaks both identically. Compile
      the two channels differently and link both into one binary: a
      miscompile in one is caught by the vote at run time (BG108 would
      have been). Closest: aviation's diverse compilers, used by hand by
      separate teams.
      Step 1 (M, 2-3 weeks): different pipelines in one backend (iropt
      off in one channel, the greedy allocator in the other).
      Step 2 (L, 2-3 months): different backends (pe_ir and nat) in one
      image.

- [ ] EV19. Proof-carrying binaries (L).
      The executable carries a section with what was proved per function
      (effects, `@constant_time`, `@no-alloc`, the stack bound), and a
      small independent checker, `fid verify-bin`, re-checks those facts on
      the machine code without trusting the compiler. Builds on the
      machine-level constant-time check (J7), `--validate` (compiler/tv.fd)
      and `fid qualify`. Closest: proof-carrying code (Necula, 1996), never
      in a mainstream language. The checker must stay small and share no
      code with the compiler, or it proves nothing.
      First version (effects and constant time): 3-4 weeks. Solid: 2-3
      months.

- [ ] EV20. Exact stack and time bounds from the machine code (M, then L).
      `@bounded-stack(N)` counts call frames (reference §11). The
      backends know every frame's size, so the bound can be exact bytes:
      `fid bounds main` gives the deepest stack in bytes, and
      `@bounded-stack(bytes = N)` is checked against the final code. On
      Cortex-M (compiler/nat_thumb.fd, a simple in-order core) a cycle
      bound per function (WCET) is possible too. Closest: AbsInt's aiT and
      StackAnalyzer, standalone commercial tools.
      Stack bytes: 1-2 weeks. Cycle bounds on Cortex-M: 2-3 months (needs
      loop bounds).

## The pieces exist already

- [ ] EV23. Verified secret wiping (M).
      Secret functions zero their scratch registers at each return
      (LF20). Next: check on the final code that no copy of a `@secret`
      value is left in a stack slot or a spill after the function
      returns, on pe_ir and nat. The C path cannot be checked this way
      (the C compiler places the values). Closest: Jasmin (verified
      crypto) covers part of it.
      First version: 2-3 weeks. Solid: 1-2 months.
      Nov 28, stopped by request before verification: no test file for it was
      found in the tree; compiler/nat_ir.fd has changes from this batch whose
      purpose is not checked. Not run by the parent; the compiler changes are
      not in any built fid (the tree type-checks: `check compiler/main.fd` no
      errors).

- [ ] EV24. Deterministic simulation of whole systems (M).
      The pieces exist: fakes for files, the clock and HTTP (stdlib/
      world.fd, `@hermetic`, docs/reference/testing.md), the
      random scheduler (`FIDES_SCHED_RANDOM`) and record/replay (`fid run
      --record`, `fid replay`). Joined: one seed drives the scheduler and
      every fake (sockets and threads included), so any concurrency or
      network bug replays exactly. Closest: FoundationDB's and
      TigerBeetle's simulators, built by hand; madsim and turmoil for
      Rust, in part.
      First version: 2-3 weeks. Solid: 1-2 months.
      Nov 28, stopped by request before verification:
      tests/bootstrap/test_ev24_simulation.fd exists (stdlib/world.fd). Not
      verified.
      Nov 28 (evening), first run ever: passes on `run` ("seeds 1..20: 5
      lose an update, 9 lose an audit") with the tree's `fid emit` build.
      Nov 29 (legs, build/fid-tcheck.exe): emits and prints the identical
      deterministic output (same seeds, same counts) as run. ccompile leg
      still open.
      Dec 4 (build/shared4): ccompile prints the same deterministic output
      (same seeds, same counts) as run and emit, so every leg has run. Left
      open by decision (Nov 29): OS threads and sockets are not driven by the
      seed yet.

Picks: EV17 and EV19 fit the security niche best and are the clearest "no
other language does this"; EV18 turns four backends from a maintenance
cost into a feature; EV21 is the easiest to explain. All need EV0 first: a
sandbox or a proof made by a compiler that miscompiles loops proves
nothing.

## From Unison

Unison (unison-lang.org/docs, checked Nov 28 2026) is not a systems
language. Its central bet is that code lives in a content-addressed
database, and its effects are user-defined algebraic effects with typed
handlers. Do not adopt the whole model: a UCM-style database sits badly
with files, Git and vendoring; moving arbitrary computations would make
Fides depend on a managed runtime or cloud, not just a compiler;
unrestricted multi-shot continuations fight stack ownership and
predictable native code. These parts fit Fides:

- [ ] EV25. Typed user-defined abilities (L). From Unison; closest also
      Koka and Frank.
      Today reference §9.1 infers a fixed set of runtime effects, while
      §9.4's handlers are local, carry only `i64`, and `do` cannot return
      a value (docs/book/05-effects.md). An ability declaration gives a
      named interface of typed operations; a handler interprets one, with
      the inferred effect set of the handled block losing that ability.
      Restrict the first version to affine, scoped handlers (resume at
      most once, no captured continuation escaping the handler): enough
      for state, exceptions, logging, IO fakes and parsers, without
      multi-shot continuations fighting ownership and native stack layout.
      Write a design proposal first. The hard parts are effect
      polymorphism through generics and function values, and lowering
      continuations the same way on run, C, pe_ir and nat.
      First version: 6-8 weeks. Solid: 4-6 months.
      Dec 3 (CN69, cons-roadmap): section 9.4's handlers now carry typed
      values (`E.op(s: str) -> T`), `do` gives the value `resume` gives, an
      uncovered `do` is an error and `resume` runs at most once (checked).
      Left here: declared abilities, effect sets losing the handled
      ability, polymorphism through generics and function values.

- [~] EV26. Hash-addressed semantic artifacts (M-L). From Unison.
      Keep files and Git, but hash a normalized AST/typechecked module so
      semantic identity is separate from bytes. Uses: skip work when only
      formatting or comments change, key pure-test caches, record
      dependency identity in `ark.lock`, and drive a semantic rename that
      does not search text. Builds on `ast_ser.fd`, the checked-library
      stamp (D9), `.fides-stamp`, `fid qualify` hashes and the LSP. The
      hard part is the normalization contract: type aliases,
      comptime-generated code, imports and `@cfg` variants must hash what
      they mean, not what they happen to parse to. This is not a
      Unison-style codebase database and does not make names disposable.
      EV21 records what a dependency may do; this records what the
      dependency is.
      First version (module hashes in stamps and the pure-test cache):
      2-3 weeks. Solid (dependency identity and semantic rename): 1-2
      months.
      Dec 17: picked into batch 1 of optional-roadmap.md (B1.5), with a
      scope warning the scan makes explicit: content addressing fixes
      identity, not determinism. The byte-instability
      serve-fncache-check.sh showed is a correctness bug in the writers
      (ml-determinism.md and the MM track own that half); this goal is
      the other half — given deterministic serialization, stop
      invalidating work for reasons that are not semantic.
      Dec 24: the first parsed-AST slice is implemented. `ast_semantic_hash`
      (compiler/ast_hash.fd) returns `sha256:` plus 64 hex digits over the
      separately versioned `ast_semantic_bytes` payload (compiler/ast_ser.fd).
      The payload ignores comments, formatting whitespace, redundant
      parentheses and ordinary function/statement source lines, while keeping
      the negative-line `errdefer` marker and synthetic `no_grad` markers;
      ordinary AST cache serialization still keeps locations. Verified with
      `release/fid.exe run` and `emit --target x86_64-windows` on
      tests/bootstrap/test_ev26_semantic_ast_hash.fd (both print `ev26
      semantic AST hash: ok`); the existing test_ast_ser_words and
      mm_type_unit regression tests also pass on `run`. Not wired into stamps
      or the pure-test cache yet. Typechecked/import/@cfg/comptime identity and
      canonicalization of parser-generated fresh names (such as `no_grad`)
      remain open.

- [ ] EV28. Typed service boundaries (M-L). From Unison's typed service
      calls, without mobile computation.
      A declaration describes the functions a service exposes; the
      compiler writes the schema, server dispatch and client stub, so a
      call across a process is typechecked at both ends and a version
      mismatch is a build or deployment error rather than a JSON decode
      error. Deployment stays conventional: `fid emit` writes separate
      native executables, with no bytecode migration or cloud platform.
      The schema should carry the exposed functions' effects and required
      capabilities as well as their types. Builds on stdlib JSON/CBOR,
      HTTP/2 and gRPC; the hard parts are schema versioning, errors,
      streaming, and refusing references and function values. Closest:
      protobuf/gRPC, Cap'n Proto RPC and OpenAPI generators; the
      difference is one Fides declaration compiling both sides and
      carrying effect and capability information.
      First version (unary calls over HTTP/JSON): 2-3 weeks. Solid
      (schema versions, streaming, errors, generated-code tests): 1-2
      months.

Not proposed: moving arbitrary computations between machines, typed durable
storage of closures, or a managed cloud. Those are Unison's own central
bets and would make Fides a different product. EV26 is the cheapest idea
to adopt; EV25 is the largest and needs a proposal before any code.

## Added Dec 17 2026 — from the optional-roadmap scan

These two were picked into batch 1 of
[optional-roadmap.md](optional-roadmap.md) (B1.2, B1.4), where the longer
analysis lives. Both exploit analysis the compiler already does rather
than adding machinery.

- [ ] EV30. A loop-independence contract (surface S, vectorizer M-L).
      From Fortran's `do concurrent`.
      The measured problem: `nbody` loses about 7x and `spectral` 3.8x to
      Rust on the native backends (benchmarks.md, known weak spots), and
      OP22 records "reductions are never vectorized, and checked `+`
      lanes hold the vectorizer back". Every addition carries overflow
      control flow and every index a bounds check, in every build, and
      control flow is what the vectorizer cannot see through. The
      contract: the programmer declares a loop's iterations independent
      and the compiler may reorder, vectorize and parallelize. Fides
      cannot copy Fortran's unsoundness (a violating loop is undefined
      behavior there); the sound first version is verify-and-reject —
      the compiler proves independence for counted loops over disjoint
      Vec index ranges and rejects what it cannot prove — with
      speculate-and-bail (run-time overlap tests, scalar fallback) as a
      possible later widening. The arithmetic half is backend work, not
      language work: vectorizing checked `+` means masking overflow
      lanes and re-running scalar on detection. Unblocks OP22/TG11
      rather than replacing them.
      First version (surface plus the verifier for the counted-loop
      shapes the lost benchmarks use): 2-3 weeks. Solid (vectorized
      checked arithmetic on pe_ir and nat, conformance tests): 2-3
      months. Write a design proposal first.

- [ ] EV31. Range types (M). From Ada (`type Percent is range 0..100`).
      The compiler already computes value ranges: compiler/checks.fd's
      range analysis is what drops dead bounds and overflow checks
      (EV5 step 1 uses it for `@crashfree`). Range types expose the same
      information in the type system: `i64 in 0..100` cannot be out of
      range, construction is the only checked point, widening is free and
      narrowing is checked; indexing a Vec with an index typed in its
      bounds loses its bounds check because the type says so, not because
      the optimizer got lucky. Converts run-time panics into compile-time
      errors, which positioning.md names as what the checks do not give
      today. The proposal must settle the conversion rules, arithmetic on
      ranged values (range propagation as in Ada, or fallback to the base
      type), and the ergonomics question: a library `Ranged<i64, 0, 100>`
      over const generics is nearly possible today but unergonomic by
      construction while operators cannot be overloaded — language
      feature versus library-plus-operators is a real design decision,
      not a detail (optional-roadmap.md scan row C++/operator-overloading
      is OPEN for the same reason).
      First version (typechecker surface, conversions, check elimination
      through checks.fd): about a month. Solid: 2-3 months. Write a
      design proposal first.

## Totals

- Phase 1 (EV1-EV4): about a month.
- Phase 2 (EV5 step 1, EV6): about two months.
- Phase 3 (EV7): about three months.
- EV1-EV16, solid: roughly 9-15 months of serial work.
- EV17-EV24 first versions: about 4-5 months; solid: roughly 12-18 months
  more. Pick, do not queue them all.
- EV25-EV28 first versions: about 3-4 months after their dependencies;
  solid: roughly 7-12 months more. Pick one; EV26 is cheapest, EV25 largest.

## Moved here on Dec 4 2026 from cons-roadmap.md

> These goals kept their IDs and their whole text; cons-roadmap.md keeps a `[>]` line for each.

### F. The language surface: warts, dead constructs, size (CN57–CN72) (cons)

- [ ] CN57. Operator precedence as everywhere else, in edition 2027 (M).
      Today: the chain is `parse_or`, `parse_bit_or`, `parse_bit_xor`,
      `parse_bit_and`, `parse_shift`, `parse_and`, `parse_equality`,
      `parse_comparison`, `parse_addition`, … (parser.fd:6950–7297). So
      `&&` binds tighter than `|`, `^`, `&`, `<<` and `>>`;
      `flags & 1 != 0` is `flags & (1 != 0)`; `1 << 2 + 1` is 8; and `as`
      binds tighter than any prefix operator (`-x as i32` is
      `-(x as i32)`). Reference §4.1 calls it "the language's rule". No
      goal of any roadmap names it.
      Done when: edition 2027 parses the precedence of C, Rust, Go and Zig
      (`*`, `+`, `<<`, `<`, `==`, `&`, `^`, `|`, `&&`, `||`, each tighter
      than the next) and `-x as i32` is `(-x) as i32`; a conformance test
      per level; `fid fix --edition=2027` inserts the parentheses that keep
      each 2026 program's meaning, and its output gives the same result on
      20 suite programs; reference §4.1 documents both editions.
      Nov 29 (in the tree), the 2026 half: an operand of `&`, `|`, `^`, `<<`
      or `>>` that is a comparison or an `&&` written without parentheses is
      a parse error showing both groupings (`parser.fd:pd_bit_operand_err`),
      so no program means what its author did not read; the compiler and
      every file of tests/bootstrap, stdlib/*.fd, examples and tools check as
      before under it (a verdict comparison of 2,939 files against the
      Nov 28 fid found no parse fallout). Conformance: s4_1_bitand_of_comparison_
      rejected, s4_1_comparison_of_bitand_rejected,
      s4_1_shift_of_comparison_rejected, s4_1_bitand_parenthesized. Left:
      the edition-2027 levels, `-x as i32`, `fid fix --edition=2027`.
- [ ] CN71. Every keyword earns its place (M).
      Today: 78 reserved words, 15 of them type names; `move` and `where`
      are unused; the domain words `layer model grad backward kernel
      component system query state on` are keywords of the grammar; word
      keywords may name functions and variables in most positions
      (reference §1.4). No goal looks at the surface as a whole.
      Done when: reference §1.4 has a table with one row per reserved word
      and a verdict: keyword, contextual word, or library; unused words
      go in edition 2027; the domain words become contextual; this entry
      gives the count after and the reason for each kept keyword; the
      whole suite passes after `fid fix`.
- [ ] CN72. `fid fix` carries a 2026 program to 2027 (M).
      Finishes TL3's leftover.
      Today: `fid fix` applies suggested fixes; a call of a deprecated
      function is reported by `fid lint` only (CU3); `fid fix` neither
      renames nor rewrites deprecated forms; TL3: "upgrades between
      versions" is left.
      Done when: for every change of section F, `fid fix --edition=2027
      <file>` rewrites the mechanical cases and lists the rest with
      file:line; on the compiler, the standard library, the tools, the
      examples and the tests the rewritten files compile and the suite
      passes.

### G. Runtime behaviour: panics, tasks, errors (CN73–CN80) (cons)

- [>] CN74. A task that panics is an error at its `await` (L).
      Today: reference §8.2: a panic "is never caught and never confined
      to the task or thread that raised it: a panic in a spawned task ends
      the whole program as one in `main` does"; nothing unwinds. RT15
      records it as the decision. No goal revisits it.
      Done when: the reference states the rule and a test on every backend
      pins it: either a panic in a spawned task stops that task, its
      `Future` yields an error at the `await` and the enclosing `spawn
      scope` cancels its other tasks, while a panic on the main thread
      still ends the program; or this entry records why the abort rule
      stays, and status.md's Limits say what a service must do instead.
      Dec 17: the semantic decision is proposal 0012 (containment +
      propagation at `await` + observation without propagation +
      Trio-nursery `spawn scope`; detached tasks contained; runtime
      panics stay fatal; no edition gate). **Interpreter leg landed**:
      a panic is confined at the task boundary, `p_future_poll`
      re-panics it in the awaiting task, `p_task_panicked` observes,
      the deadlock detector stays fatal; verified on `fid run` by
      test_task_panic_contained/two_hops/detached/await_propagates
      (backends: run) and s8_2_panic_confined_to_task. Reference §8.2
      states the rule. Still open: the C runtime leg (the design is in
      0012: `__p_panic_do` intercepts, settles the task like normal
      completion and leaves it; threads record and `pthread_exit`;
      propagation in `p_future_poll`), the two native runtimes, the
      `spawn scope` sibling-cancellation, `task_panic_message`'s typed
      ABI (the interpreter has the raw builtin; the word-to-str
      ownership question belongs with the C leg), and widening the
      tests' `//@ backends:` as the legs land.

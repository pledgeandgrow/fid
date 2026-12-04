# Evolution Roadmap — Ideas From Other Languages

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

- [x] EV0. Fix BG108 (the SSA round trip miscompiles loops that rotate
      their variables, on pe_ir and nat) and run the full suite with `fid`
      as the compiler. Building new features on a compiler that miscompiles
      loops makes every estimate below slip.
      Partly Nov 28: BG108 is fixed (bugs roadmap). The whole-suite run with a
      fid built from the Nov 28 tree (fb9) was stopped at 07:00. The run lane
      died at 05:48 (WinError 1455, the paging file too small while six agents
      were building) after 393 ok and 14 failing; its two 'regressions'
      (test_bg370_mavlink_signing, test_bg379_binding_types_ok) pass alone and
      print what the previous fid prints. The ccompile lane finished: 1,806 of
      2,362, and 526 of its 556 failures are builds that failed with no
      message (the C compiler under memory pressure; not checked one by one);
      the rerun of its failures with the previous fid was stopped at 10 ok of
      38. The emit lane did not start. Left: the three lanes again on a quiet
      machine (the session's scratchpad ev0.sh; logs in ev0x/).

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

- [x] EV1. `must_use` results (S). From Rust, Swift.
      Ignoring a returned `Result` (or a function marked `@must_use`) is a
      warning. Type checker only; it already emits warnings
      (`self.warnings` in typechecker.fd).
      First version: hours. Solid: 1 day.
      Done Nov 28: typechecker.fd TypeChecker_check_must_use: a statement that
      drops a returned Result, or the value of a function marked `@must_use`,
      is a warning (the program's own code only, on every build, run and
      check: compiler.fd prints it); `val _ = f();` says nothing.
      test_ev1_must_use.fd passes on run, ccompile and emit with a fid built
      from the tree; tests/tooling/ev1-must-use-check.sh ok (one warning per
      dropped value, on its line, none from the stdlib). Reference section 11.

- [x] EV2. `errdefer` (S). From Zig.
      Cleanup that runs only when the function leaves through an error:
      `?` passing up an `Err`/`None`, or a `return` of one. Today `defer`
      always runs at function exit (reference §5.5). Lowering only: it
      builds on `defer_stack` and the `?` path of
      `Lowerer_lower_try_expr` (whose drops BG65 fixed), and lowers to
      existing IR, so every backend gets it.
      First version: 1 day. Solid: 2-3 days.
      Done Nov 28: `errdefer { }` (parser: a contextual keyword, Stmt::Defer
      with its line negated); lower.fd Lowerer_emit_defers_mode runs it on a
      `?` error exit and on a `return` whose value's tag is Err or None (read
      at the return), not on a normal exit; the type checker refuses it in a
      function that returns no Option or Result. test_ev2_errdefer.fd (the ?
      path, a returned literal and variable, an Option None, a branch not
      taken, the order with defer) and test_ev2_errdefer_fail.fd pass on run,
      ccompile and emit with a fid built from the tree. Reference section 5.5.

- [x] EV3. Tuple, struct and or-patterns (S-M). From Rust, ML.
      Reference §6: "there are no tuple, struct or `|` patterns". The
      parser already rewrites nested constructor patterns into inner
      matches (parser.fd `pd_desugar_arms`); these extend it. The
      exhaustiveness check (`TypeChecker_check_exhaustive`) must learn the
      new shapes.
      First version: 2-3 days. Solid: about a week.
      Nov 28, stopped by request before verification:
      tests/bootstrap/test_ev3_*.fd (9 files) exist, with parser.fd,
      typechecker.fd and lower.fd changes (or-patterns, tuple and struct
      patterns). Not run by the parent; the compiler changes are not in any
      built fid (the tree type-checks: `check compiler/main.fd` no errors).
      Nov 28 (evening), first run ever: a `fid emit` build of the tree runs
      test_ev3_patterns (prints its expected output) and every ev3 _fail
      test is rejected with an error, on `run`. Not yet run on emit/ccompile.
      Done Nov 29 (the first version: or-, tuple and struct patterns, nested,
      checked for exhaustiveness). Verified with the fid built from the tree
      (build/cn-surface/fid-cn2.exe, Nov 29): test_ev3_patterns matches its
      expected output on run, emit, --nat and ccompile, and the eight
      test_ev3_*_fail files are rejected with their messages (non-exhaustive
      tuple, struct, `|` and enum-in-tuple matches; `|` alternatives binding
      different names; a type on a tuple binding). Conformance: s6_or_pattern,
      s6_tuple_pattern, s6_struct_pattern,
      s6_tuple_pattern_nonexhaustive_rejected; reference section 6 describes
      them.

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

## Phase 3 — the biggest friction (about three months)

- [ ] EV7. Projections (L). From Hylo (`subscript` with `yield`).
      References are second-class: they cannot be returned (reference
      §8.4), which is the main pain of writing Fides. A projection lends
      access to the caller without returning a reference, so `get_mut(i)`
      becomes safe with no lifetimes. It fits the second-class design
      exactly. New syntax, plus type checker, borrow check, escape check
      and lowering. Write a design proposal first, as for generics (0002)
      and ownership (0004).
      First version: 3-4 weeks. Solid: 2-3 months.

## Later, if users ask for them

- [x] EV8. Memory reuse in place (M). From Koka, Roc, Lean 4 (Perceus).
      Half of it exists: `vec_own` (stdlib/core.fd) already writes in
      place when a Vec has one owner. Left: hand the last owner over
      instead of sharing then copying, and reuse a freed cell for the next
      allocation of its size. The work is in lower.fd's ownership code,
      where bugs have clustered (BG32, BG82, BG125). Measure the gain
      before starting: it may be small.
      Dec measurement (emit backend): a Vec moved by value into a fn and
      back (`v = grow(v)`, push per call) copies its buffer every call �
      300k pushes on a growing Vec: 82 s; the same loop on fresh Vecs:
      0.35 s. The gain is large on this shape, not small.
      First version: about a week. Solid: 2-3 weeks.
      Done Dec 2 (built from the tree, build/lang-b/fid-dev.exe): the last
      owner is handed over. In `x = f(.., x, ..)`, f's parameter (a str, Vec
      or HashMap the body reads) adopts the caller's owner in a variant
      `f__own<k>` (compiler/lower.fd lw_own_variants, lw_own_param_of): its
      prologue takes no owner of its own and gives the parameter an owned
      slot, so `var w = v; w.push(x); return w;` moves instead of copying; the
      call passes `__move_local(x)`, which moves x out of its slot
      (Lowerer_rc_try_move; one more owner when it cannot). Not into txn,
      defer, regions, spawn scopes; variants are kept out of OP27's
      stack-header analysis. FID_OWN_MOVE_OFF=1 keeps the plain call
      (kill-switches.md). Measured on emit: 300,000 pushes through `v =
      grow(v, i)` take 68 ms, against 70.8 s with FID_OWN_MOVE_OFF=1 (the 82 s
      above). tests/bootstrap/test_ev8_own_move.fd (Vec, str, HashMap,
      recursion, a caller that keeps its value) passes on run, ccompile, emit
      and --nat, and `fid run --leaks` says every block was freed. The other
      half was there already: a freed cell goes to the next allocation of its
      size class (the free lists of the C, pe_ir and native Linux allocators).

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

- [ ] EV11. Generational references (L). From Vale.
      A reference that can be stored, checked cheaply on each use: an
      escape hatch for graphs, where Fides uses indices today. Needs a new
      pointer representation and allocator header in three runtimes
      (core, the C runtime, pe_runtime/linux_runtime) and a check on every
      use. It works against the rule that references cannot be stored:
      last priority.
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

- [x] EV13. Verified byte images (M). `to_bytes` writes a structure in one
      write; `from_bytes` checks every tag, length and link before the
      bytes become a value, so a hostile file returns an error, never a
      bad value. Parsing untrusted input with no parser to get wrong fits
      the security niche. Fides has `@derive(Serialize)` only.
      Nov 28, stopped by request before verification: stdlib/bytes_image.fd,
      tests/bootstrap/test_ev13_bytes_image.fd and
      tests/tooling/ev13-hostile-check.sh exist. Not verified.
      Nov 28 (evening), first run ever: test_ev13_bytes_image passes on
      `run` ("round trip: 3 nodes, equal") with the tree's `fid emit`
      build. ev13-hostile-check.sh not run yet.
      Done Nov 29 (the first version). Verified with the fid built from the
      tree (build/cn-surface/fid-cn2.exe, Nov 29): test_ev13_bytes_image
      matches its expected output on run, emit, --nat and ccompile, and
      tests/tooling/ev13-hostile-check.sh passes: 314 one-byte changes give no
      bad value, 314 cut bodies and 10 hand-made hostile images are all
      refused. The format is documented in the header of
      stdlib/bytes_image.fd.

- [ ] EV14. Variable-size enums (M-L). Each value takes the size of its
      own variant instead of `(1 + max payload)` words; Goose reports 4x
      less memory than a Rust `enum` on its benchmark. An array of them
      can be iterated, not indexed.

- [ ] EV15. Returning an error several frames up (M). `return err from
      load` leaves a function any number of frames up the stack, checked
      statically, with no `Result` or `?` on each call.

- [x] EV16. Case functions (S-M). One overload per enum variant; the
      compiler checks they cover every variant and dispatches through a
      jump table.
      Nov 28, stopped by request before verification:
      tests/bootstrap/test_ev16_*.fd (6 files) exist, with compiler changes.
      Not run by the parent; the compiler changes are not in any built fid
      (the tree type-checks: `check compiler/main.fd` no errors).
      Nov 28 (evening), first run ever: test_ev16_case_functions passes on
      `run` and every ev16 _fail test is rejected, with the tree's `fid
      emit` build.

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
      Proposed in docs/reference/lessons.md (`--isolate`), not
      implemented. The allowlist must include the runtime's own system
      calls (allocator mmap, threads, the signal stack).
      First version (Linux, stdlib/linux_runtime and the C runtime): 1-2
      weeks. Solid (every OS, `sandbox { }` blocks too): 1-2 months.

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

- [x] EV21. A lockfile for the effects of dependencies (M).
      `ark.lock` records each dependency's effects and capabilities; an
      update in which a package gains `Net`, `IO` or `Spawn` (a JSON
      library that starts opening sockets) fails the build until a person
      approves it. Catches the common supply-chain attack automatically.
      Artifacts already carry per-module metadata (LG4, version 5).
      Closest: Capslock (analysis only), cargo-vet (human audits), Deno
      (run-time permissions).
      First version: 1-2 weeks. Solid: about a month.
      Nov 28, stopped by request before verification: compiler/ark.fd changes
      and tests/tooling/ev21-ark-effects-check.sh exist. Not run by the
      parent; the compiler changes are not in any built fid (the tree
      type-checks: `check compiler/main.fd` no errors).
      Done Nov 29 (the first version). Verified with the fid built from the
      tree (build/cn-surface/fid-cn2.exe, Nov 29): tests/tooling/ev21-ark-
      effects-check.sh passes 9 of 9 (a pure pact records `effects = []`, a
      socket call in a comment is not an effect, a pact that starts opening
      sockets fails install, build and audit naming the pact, Net and the
      file, `ark approve` records it, and a pact that drops it is narrowed).
      docs/reference/ark.md has the section "The effects of each pact,
      locked".

- [ ] EV22. A privacy data map from `@sensitive` (M).
      The compiler already tracks where personal data flows
      (compiler/secrecy.fd). `fid privacy-report` writes where it goes
      (files, network, logs) as a GDPR Article 30 record; a flow to a
      destination the program does not declare fails the build. Closest:
      information-flow research (Jif); no compiler produces the report.
      Report: 1-2 weeks. Declared destinations and the build failure:
      about a month.
      Nov 28, stopped by request before verification: compiler/secrecy.fd and
      main.fd changes (`fid privacy-report`), tests/bootstrap/test_ev22_*.fd
      (4) and tests/tooling/ev22-privacy-report-check.sh exist. Not run by the
      parent; the compiler changes are not in any built fid (the tree
      type-checks: `check compiler/main.fd` no errors).
      Nov 28 (evening), first run ever: test_ev22_declared_destinations
      passes on `run` and all three ev22 _fail tests are rejected, with
      the tree's `fid emit` build.
      Nov 29 (legs, build/fid-tcheck.exe): test_ev22_declared_destinations
      emits and runs its expected output; the three _fail tests reject on
      check. First-version behaviour verified on run and emit; ccompile
      leg still open.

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
      world.fd, `@hermetic`, docs/guides/testing-without-mocks.md), the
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

- [ ] EV26. Hash-addressed semantic artifacts (M-L). From Unison.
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

- [x] EV27. Durable schema versions (M). From Unison's typed durable
      storage, narrowed to files and messages.
      Builds on EV13 rather than duplicating it. A struct or enum marked
      `@schema` gets a normalized schema hash; `to_bytes` writes it, and
      `from_bytes` accepts only an exact hash or a declared migration. No
      arbitrary functions or references are persisted, and hostile bytes
      still go through EV13's checked decode. The value over plain
      serialization is that a file written by an old binary cannot
      silently mean the wrong thing in a new one. Closest: protobuf and
      Cap'n Proto schema evolution; the difference is that the schema and
      its migration rules come from the Fides types and are checked by the
      same compiler.
      First version (exact-version structs, no migrations): 1-2 weeks
      after EV13. Solid (enum/Vec/string schemas and explicit migrations):
      1-2 months.
      Nov 28, stopped by request before verification:
      tests/bootstrap/test_ev27_schema.fd exists (on stdlib/bytes_image.fd).
      Not verified.
      Nov 28 (evening), first run ever: passes on `run` with the tree's
      `fid emit` build.
      Done Nov 29 (the first version, and the explicit migrations of the solid
      one). Verified with the fid built from the tree (build/cn-surface/fid-
      cn2.exe, Nov 29): test_ev27_schema matches its expected output on run,
      emit, --nat and ccompile. Note: there is no `@schema` annotation; a
      schema is built by `schema_struct` from `comptime field_names(T)` and
      checked by `schema_accept` (stdlib/bytes_image.fd).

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

## Totals

- Phase 1 (EV1-EV4): about a month.
- Phase 2 (EV5 step 1, EV6): about two months.
- Phase 3 (EV7): about three months.
- EV1-EV16, solid: roughly 9-15 months of serial work.
- EV17-EV24 first versions: about 4-5 months; solid: roughly 12-18 months
  more. Pick, do not queue them all.
- EV25-EV28 first versions: about 3-4 months after their dependencies;
  solid: roughly 7-12 months more. Pick one; EV26 is cheapest, EV25 largest.

# Fides: direction, design principles and lessons

What Fides is for, the rules its design follows, and the lessons taken from
other languages and from IBM's integrated stacks. How Fides compares with
other languages today is in [positioning.md](positioning.md); where the
project stands is in [status.md](status.md). Where a principle below is a
goal the compiler does not meet yet, the text says so.

## Mission

A systems language whose safety and security are checked at compile time,
with no garbage collector and its own toolchain from parser to machine code.
Its core is one combination: borrow-checked references with lifetimes usually
inferred, capabilities, effects, memory budgets and `comptime`, with
native code and no runtime. Domain features (real-time, firmware, gas,
contracts, audit) are rules over that core, opt-in per function.

What Fides is not:

- **Not garbage-collected.** Memory is owned and freed by the compiler's
  ownership rule; what it cannot prove finished lives until exit.
- **Not managed.** No VM; native executables, or C for other targets.
- **Not macro-based.** `comptime` is ordinary Fides run at compile time.
- **Not unsafe by default.** `unsafe { }` must be written out, and `fid
  audit` lists every use a program reaches.
- **Not certified.** It is not suitable for medical, automotive or avionics
  use; `fid qualify` is the compiler's own check.

## Design principles

1. **Safety by construction.** If a bug class can be ruled out at compile
   time, it is: borrows and reference escape, capabilities, effects, data
   races on globals. What cannot (bounds, overflow, double free) is checked
   at run time in every build, on every backend. Relying on discipline is the
   anti-pattern.
2. **No hidden costs.** No hidden control flow (no exceptions), no implicit
   casts, no GC, no runtime type information. The compiler inserts frees and
   counts under the ownership rule; `fid explain --alloc` shows where a
   function allocates and why.
3. **Compile time over run time.** Types, memory and security checks and
   specialization happen in the compiler; no reflection at run time.
4. **Explicit over implicit.** Effects, capabilities, `unsafe` and errors
   (`Result` and `?`) are visible in the source. Allocation is not passed as
   a parameter, as in Zig: the ownership rule decides it, and budgets bound
   it where it matters.
5. **One way to do each thing, with a safe fallback.** One compile-time
   system (`comptime`, not macros plus templates), one error mechanism
   (`Result` and `?`). For shared ownership the fallback is `Rc<T>`/`Arc<T>`,
   not raw pointers.
6. **Composition over inheritance.** Traits compose; there are no class
   hierarchies.
7. **Fast by default.** Optimizations are on without flags. The goal of
   sub-second debug builds holds for small programs only, and hot reload is
   a goal ([benchmarks.md](../benchmarks.md)).
8. **Own the infrastructure.** Lexer to linker, the native backends, the
   runtimes and the standard library are Fides code in this repository; the
   compiler builds itself. The C path uses an external C compiler, and the
   frozen Rust compiler (`fidesc`) remains as the bootstrap reference.
9. **Readable by tools and assistants.** Types and effects say what code
   does; [reference.md](reference.md) cites the compiler function behind
   each rule, and every error carries a code and a Fix line.
10. **Learnable in a week** (a goal): familiar Rust-like syntax, lifetimes
    usually inferred, clear errors.
11. **Domain features cost nothing unless used.** An annotation adds checker
    work only where it is attached; domain modules (`banking`, `medical`,
    ...) are never imported implicitly and must not pull in heavy runtime
    support.
12. **Import-scoped attributes** (a goal, not enforced): domain attributes
    would be valid only after their module is imported. Today the checker
    knows them all without an import.
13. **Tiered support.** Every target has a documented tier
    ([platforms.md](platforms.md)); a feature that works only in the
    interpreter is a prototype, not a feature.
14. **Compile-time budget.** The compiler must stay fast as features grow;
    measure the cost of new checker work before merging. The targets (10,000
    lines under 2 s, 1,000 under 200 ms) are not met today.
15. **Small core.** `stdlib/core.fd` holds the basic types and collections;
    domain logic lives in opt-in modules, never imported by core.
16. **Honest positioning.** Describe Fides as it is: a systems language with
    opt-in domain checks, not a language that does everything. Claims in
    [positioning.md](positioning.md) are generated from evidence where they
    can be.

## The memory model, as decided

Fides first promised one memory model, regions. The language now has one
ownership rule ([proposal 0004](../archive/proposals/0004-ownership-and-layout.md)):
a variable owns its value and is dropped at its scope's end; reading borrows;
storing takes an owner. Around it:

| Mechanism | Role |
|---|---|
| Ownership and counts | The default for every value; `var b = a` gives an independent value |
| References (`&`, `&mut`) | Borrowed access, checked by the borrow checker (on by default); second-class |
| `region r { }` | A scope; `with budget(N)` bounds its memory at compile time; arenas freed in one step on the C backend behind `FID_REGION_ARENA=1` ([proposal 0005](../proposals/0005-region-arenas.md)) |
| `Rc<T>`/`Arc<T>` | Shared ownership (graphs, caches, callbacks), with manual `clone`/`drop` |
| `unsafe { }` | Raw pointers and C calls; listed by `fid audit` |

The reason for keeping `Rc`/`Arc`: patterns ownership cannot express (cycles,
dynamic lifetimes, state shared across threads) would otherwise force raw
pointers. The cross-thread rules are in [memory-model.md](memory-model.md).

## Lessons from other languages

What made languages succeed or fail, and what Fides takes from each.

**From successes:**

1. **Solve a specific, painful problem.** Go (server software at Google),
   Rust (memory safety without GC), Julia (the two-language problem), Erlang
   (telecom reliability). A clear problem beats being better in vague ways.
2. **Simplicity is a feature.** Go limited expressiveness and won; Kotlin won
   over Scala by being simpler. Adding power is easy, removing it nearly
   impossible.
3. **Ecosystem over language.** Python won on its ecosystem, JavaScript on
   the browser, Dart on Flutter. A language without a platform needs a
   framework that makes people switch (Rails for Ruby, Phoenix for Elixir).
4. **Ideas outlast languages.** Haskell's type classes live on in Rust's
   traits; Erlang's actors in Akka, Elixir and Gleam. A language need not win
   commercially to matter (Vale, Idris).
5. **A good runtime carries many languages** (JVM, BEAM, LLVM). Building one's
   own toolchain, as Fides does, gives up that shortcut and must earn its
   keep.

**From failures:**

6. **Technical merit is not adoption.** D is excellent and lost to C++, Rust
   and Go; Crystal and Nim are well designed with small communities.
7. **Complexity is a one-way door.** C++ and Scala cannot remove what they
   added. Every feature is permanent.
8. **"X but better" is the hardest pitch.** V ("C but nicer"), Crystal
   ("Ruby but compiled") and D ("C++ but cleaner") compete with the original
   and every alternative at once.
9. **Being a successor is a triple bind** (Carbon, F#): better than the
   original, better than the alternatives, and a migration path.

**What each language teaches Fides:**

| Language | Lesson |
|---|---|
| C | A small core and a universal ABI; Fides calls C rather than replacing it |
| C++ | The cost of accreted complexity |
| Rust | Memory safety without GC is worth a learning curve; lifetimes are where users suffer |
| Zig | `comptime` can replace macros and much type-system machinery; explicit control; `translate-c` |
| Go | Clear purpose, fast builds, tooling in the box |
| Odin | A target domain (games) gives focus |
| Julia, Erlang | Problem-first design produces something unique |
| Haskell, OCaml | Ideas spread; pragmatism over purity |
| Lean, Idris | Correctness by types is the frontier |
| Mojo | Unifying the AI stack (Python, C++, CUDA) is the most painful open problem |

**Where that leaves Fides.** Its features each exist somewhere (ownership in
Rust, `comptime` in Zig, effects in Koka, object capabilities in E); the
case for Fides is the combination, checked at compile time with native code
and no GC. Combinations are hard to sell, so the lessons point to:

- **Depth before breadth.** A shallow first domain annotation makes users
  distrust the rest; each one needs must-fail tests and no known bypass.
- **Prove it on real projects.** The self-hosting compiler and its standard
  library are the largest Fides programs; there is no third-party production
  use yet.
- **Documentation must match the compiler.** Claims are generated from
  evidence where possible (`scripts/feature-tables.py --check`; counts by
  `scripts/counts.py`, checked in CI).
- **What drives adoption** is a killer use, good docs, editor support
  (`fid lsp`), a package manager (`ark`) and notable projects, not
  translators.

## Lessons from IBM's integrated stacks

AIX and z/OS own their whole stack (compiler, object format, linker, kernel,
runtime, hardware) and get reliability and throughput from co-design. Their
mistakes were owning the hardware, staying closed, and a niche that became a
trap. The lesson Fides takes: own the software stack, run on mainstream
hardware, stay open.

z/OS's software advantages can be had on x86 and ARM; four language-level
features were proposed for that, none built yet:

| Proposal | What it would do | State |
|---|---|---|
| io_uring runtime | Batch I/O submissions behind `async` on Linux, the closest thing to channel I/O | Not built; native Windows tasks use IOCP |
| OS-enforced capabilities | Turn a program's effects into seccomp/Landlock (Linux), job objects (Windows), `pledge` (OpenBSD) filters | Not built: [evolution-roadmap.md](../roadmap/evolution-roadmap.md) EV17 |
| Transactional memory in codegen | A write journal so `txn { }` rolls back memory, not only locals | Not built: `txn` restores locals on every backend |
| Deterministic mode | A build flag for identical output on every run (no timestamps, no OS randomness, fixed scheduling) | Not built: `@deterministic` is per function |

An operating system written in Fides is a later goal, built on these and on
`--bare`/`--boot`; the kernel work lives in the separate fides-os project.

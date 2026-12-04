# Fides Adoption Strategy

> Build it and they will come — only if switching is easy.

> **Measured, Nov 6, 2026 — read this first.** Much of this document is the
> strategy as written in Aug–Sep 2026, and several of its claims were goals,
> not measurements. What is true today:
>
> - **Compile speed:** `fidesc emit` builds hello world in 0.39 s (Nov 3);
>   `fid` turns its own ~361K lines into C in 57 s when built at -O2
>   (Nov 21; about 6,300 lines/s; type check 4.8 s, borrow check 0.7 s,
>   mono 0.6 s, lowering 32.9 s, C generation 19.3 s; Nov 9: 158,516 lines
>   in 74 s), and `fidesc` in ~45 s. Go and Zig compile on the order of 100,000
>   lines/s. "Sub-second" holds for small programs only.
> - **Runtime speed:** fib(40) 1.34 s native, 0.81 s through C, 0.53 s Rust
>   ([scoreboard](../roadmap/competitive-roadmap.md#the-scoreboard)).
> - **Binary size:** hello world from `fidesc emit` is 113 KB; an HTTP server
>   is 285 KB. The "< 4 KB" figures below are targets.
> - **Hot reload:** `fidesc watch` recompiles a Linux ELF program on change
>   and runs it again as a new process. It reports which functions changed;
>   it does not swap code inside a running process. `fid watch <file>
>   [cmd]` re-runs a `fid` command when the file changes (compiler/main.fd
>   `cmd_watch`); it does not reload code either, and no test covers it
>   yet. There is no `fidesc ai` command.
> - **Borrow checker:** Fides has one (`--borrowck=on` by default); it is
>   simpler than Rust's because references cannot be stored or returned.
> - **Platforms:** native output is Windows x64 (`fid emit`; async and
>   tasks work natively since Nov 6) and, partly tested, Linux x64, ARM64
>   and RISC-V 64 (`fid emit --target ...-linux`, the machine layer); other
>   systems through C; WASM, macOS native and bare metal are experimental
>   ([platforms](platforms.md)). The
>   embedded and robotics niches below depend on those targets.
> - **Generics** (proposal 0002) are in `fid`: inference or an error, bounds
>   checked, turbofish with arity check.
> - **Memory:** no GC; the compiler frees what it can prove is finished
>   (Vec/HashMap locals, owned elements, region collections, string
>   temporaries); everything else lives until exit. Copy-on-write value
>   semantics hold for `var b = a` on a `Vec`, `str` or `HashMap` since the
>   ownership rule of proposal 0004 (Nov 7–8; data shared until the first
>   write), struct copies included (Nov 15); the full suite has not run
>   with `fid` as the compiler.
> - **Safety annotations** are 21 checked rules
>   ([safety-rules.md](safety-rules.md)); `fid qualify` writes evidence and
>   says `QUALIFIED` only when every check holds, no `unsafe` code outside
>   the stdlib is reached and no warning is open: the compiler's own check,
>   not a certificate. Fides is not suitable for medical,
>   automotive or avionics use: the medical, automotive and avionics sections
>   below describe a direction, not a product.
> - **Tests:** the full suite last ran on Nov 2 (interp 339/339, C 343/343,
>   PE 345/345, expected-fail 89/89) **with `fidesc`, the Rust compiler, as
>   the compiler under test**. The shipped `fid` has not run the full suite;
>   until Nov 6 its native output crashed on every program using tasks.
>
> **Claims checked by running small programs through `fid` (Nov 6).** Where
> the text below says otherwise, this list is right:
>
> - **Hold:** `@crashfree` rejects `unwrap`, unproven `/`, unchecked
>   arithmetic and calls to unannotated functions (also through a helper);
>   `@gas(N)` adds the cost of callees; `!{}` rejects a function that prints;
>   the borrow checker rejects two live `&mut`; a spawned function writing a
>   global without a lock is rejected; `@constant_time` rejects early
>   returns; bounds and overflow checks panic on every backend.
> - **`sandbox { }`** (fixed by Nov 15): IO through a called function, IO
>   builtins such as `p_file_read`, function values of unknown effect, and
>   C code, run-time loaded code or inline assembly reached directly or
>   through any callee are all rejected (`test_sandbox_helper_io_fail`,
>   `test_sandbox_file_read_fail`, `test_sandbox_ffi_fail`).
> - **`region r with budget(N)`** (fixed by Nov 15): heap growth counts too,
>   directly or through any function or method the block calls; what has no
>   size known at compile time is rejected (`test_budget_heap_fail`,
>   `test_budget_method_fail`).
> - **`@conserve`** (fixed Nov 15): no mint calls or `Money { .. }`
>   literals, no reading or changing `.cents` outside stdlib/money.fd, a
>   Money taken by value must be passed on (never dropped), and a field
>   moved out of a linear struct is consumed (no `Money_add(w.balance,
>   w.balance)`). The money module's `@conserve` operations all keep the
>   total (`Money_add`, `Money_take`, borrowing readers); the destroying
>   ones (`Money_sub`, `Money_to_cents`) are not `@conserve`. Tests:
>   `test_money_*_fail`, `test_money_take`.
> - **`@crashfree` does not rule out every panic:** unbounded recursion (with
>   `@wrapping`) compiles and hits the recursion limit at run time; `@gas`
>   does not bound recursion either.
> - **Fides has `unsafe`:** raw pointers (`*mut T`), writes through them and
>   C calls inside `unsafe { }`, also inside `!{}` functions and `sandbox`.
>   "No bypass" is wrong.
> - **Typed strings at the sinks** (CN94, Nov 30 and Dec 3): every
>   standard-library function that sends text to a database (db.fd,
>   sqlite.fd, postgres.fd, mysql.fd and their `Database` impls), a shell
>   (`process_system/run/capture`, `os_system`) or an HTML page to a
>   browser or mail reader (`html_response`, `mail_set_html`) takes its
>   typed string; a `str` is a type error whose Fix line names the
>   constructors, and http.fd's `str` response builders refuse an HTML
>   content type. A typed string is made by its constructors
>   (`sql_query`/`sql_bind`, `ShellString::literal`/`shell_escape`,
>   `html_literal`/`html_escape`); the text a program hands
>   `sql_query` or `ShellString::literal` is its own. File paths are `str`
>   ([reference.md §4.2](reference.md)).
> - **`txn { }`** (Nov 15): `abort;` inside it restores every local
>   variable of the function as it was at the txn's start and leaves the
>   block, the same on every backend. Globals, memory behind `&mut` or
>   pointers, and IO are not rolled back; assigning a global inside a txn is
>   an error (`test_txn_abort`, `test_txn_global_fail`). A panic still ends
>   the program.
> - **Not working in `fid`:** `build-x86` (out of memory on Nov 6; its exe
>   is untested since, known-bugs 2g.16). Fixed since: `fid wasm` modules
>   validate and run (Nov 15, 316 of 344 suite tests), and ARM64/RISC-V
>   native code comes from the machine layer (`fid emit --target
>   aarch64-linux|riscv64-linux`, Nov 7–9; the old PIR assembly text was
>   removed Nov 17). The 23-pass optimizer, peephole and LTO rows below
>   are `fidesc`'s `build` path; `fid emit` runs a small IR optimizer.
>
> Numbers: [selfhost.md → Numbers](selfhost.md#numbers).


## The Adoption Problem

Every new language faces the chicken-and-egg problem:
- Users want ecosystems before they adopt
- Ecosystems form around users
- Nobody switches languages for marginal improvements

**Fides's strategy: target niches where Fides uniquely wins, then expand.**

---

## Phase 1: Niche Domination (Year 1-2)

### Niche 1: Embedded AI
- **Why Fides wins:** SIMD types + comptime shape verification + bare metal + memory safety
- **Why not Rust:** No SIMD first-class, compile times too slow for iteration
- **Why not Python:** Too slow, no bare metal, GC pauses
- **Target users:** AI researchers deploying models to edge devices
- **Killer feature:** Write AI inference code that runs on a microcontroller with memory safety

### Niche 2: Robotics
- **Why Fides wins:** Real-time effects + capability security + hot reload on running robots
- **Why not Rust:** Async doesn't support real-time well, no hot reload
- **Why not C:** No memory safety, no real-time guarantees
- **Target users:** Robotics startups, autonomous vehicle teams
- **Killer feature (target):** Hot-reload control code on a running robot without safety violations — today `watch` restarts the program

### Niche 3: Safe Embedded Systems
- **Why Fides wins:** Memory safety + tiny binaries + deterministic memory + RISC-V support
- **Why not Rust:** Compile times too slow, borrow checker too rigid for embedded patterns
- **Why not C:** 70% of CVEs are memory safety issues
- **Target users:** IoT device manufacturers, medical device companies
- **Killer feature (target):** Memory-safe firmware with < 4KB binary size — not measured; ARM64/RISC-V runtimes are still stubs

> **Status (Nov 6, 2026):**
> - ❌ **Bare-metal mode** — `fid emit --bare` panics
> - ⚠️ **RISC-V target** — `codegen_riscv.rs` emits RISC-V assembly; the runtime is stubs
> - ✅ **FixedBufferAllocator** — `src/embedded.rs` (Rust compiler)
> - ⚠️ **Hot reload** — function-level change detection, then rebuild and restart
> - ✅ **C interop** — C header parser → Fides FFI bindings (`src/cparser.rs`); `parse-header` on SDL2/SQLite headers is open
> - ✅ **C codegen backend** — 343/343 tests match the interpreter (Nov 2)
>
> These niches remain aspirational until the embedded targets work.

---

## Phase 2: Expansion (Year 2-3)

### Bridge: Systems Programming
- **Why Fides wins:** Memory safety without borrow checker pain + fast compilation + hot reload
- **Migration path:** C interop + C-to-Fides transpiler
- **Target users:** C developers tired of CVEs, Rust developers tired of compile times
- **Killer feature:** Gradually migrate C codebase to memory safety, one file at a time

### Bridge: Web Backends
- **Why Fides wins:** Effect handlers for async I/O + hot reload + fast compilation
- **Migration path:** HTTP server stdlib + JSON serialization (comptime)
- **Target users:** Startups wanting fast iteration + safety
- **Killer feature:** Hot-reload a running web server, see changes instantly

### Bridge: CLI Tools
- **Why Fides wins:** Fast compilation + single binary output + no runtime
- **Migration path:** Simple syntax, familiar to Rust/Go developers
- **Target users:** Go/Rust CLI tool developers
- **Killer feature:** Sub-second compile for small programs + recompile-on-save (`watch`) during development

---

## Phase 3: Mainstream (Year 3-5)

### Bridge: Game Development
- **Why Fides wins:** Hot reload + SIMD + memory safety + fast compilation
- **Target users:** Game studios, indie developers
- **Killer feature:** Change game logic while the game is running

### Bridge: OS Development
- **Why Fides wins:** Bare metal + memory safety + inline assembly + capability security
- **Target users:** OS researchers, security-focused OS projects
- **Killer feature:** Write a memory-safe OS kernel with hot-reloadable drivers

### Bridge: Security-Critical Software
- **Why Fides wins:** Capability security + memory safety + effect system (auditable)
- **Target users:** Cryptography libraries, security tools, government software
- **Killer feature:** Prove no code can access the filesystem without explicit capability

---

## Migration Tools — Making Switching Easy

> **Note:** C-to-Fides and Rust-to-Fides transpilers are nice-to-have community
> goals, not on the critical path. See `docs/future.md` for honest
> feasibility assessment. The FFI generator below is the only migration
> tool that exists today.

### FFI Generator (Working now)
```
// Input: C header (openssl.h)
SSL_CTX* SSL_CTX_new(const SSL_METHOD* method);

// Output: Fides FFI binding
extern "C" fn SSL_CTX_new(method: *const SSL_METHOD) -> *mut SSL_CTX;
```
- Parse C headers automatically
- Generate Fides FFI bindings
- No hand-written bindings needed
- ✅ **Working now** — `fidesc parse-header <file.h>` parses C headers and emits Fides FFI bindings (`src/cparser.rs`)

### C-to-Fides Transpiler (Nice-to-have — see `docs/future.md`)
- Auto-translate C code to Fides code
- Feasible but moderate effort (real C has macros, goto, union punning)
- FFI already covers the interop case; transpiler would help porting logic

### Rust-to-Fides Transpiler (Aspirational — see `docs/future.md`)
- Convert Rust code to Fides code
- Very high effort — lifetimes, macros, async, trait system don't map cleanly
- Practical alternative: use FFI via C ABI, port files manually

---

## Developer Experience — The Secret Weapon

### Fast Compilation (small programs)
```
$ fidesc emit hello.fd
Emitted native executable (113152 bytes)   ← 0.39 s, Nov 3
```
Large programs are slower: the compiler itself (~361K lines) takes 57 s
to turn into C with an -O2 `fid` (Nov 21; 74 s for 158,516 lines on Nov 9;
CS1–CS7 in the competitive roadmap).

### Hot Reload (target)
`fidesc watch` rebuilds and reruns the program on save and reports which
functions changed; it does not swap code in a running process, and `fid
watch` runs `bench`. In-process reload is a target.

### Clear Error Messages
Every error carries an `Exxx` code ([diagnostics.md](diagnostics.md)) and
the source line. There is no region use-after-free check; the compile-time
memory errors are borrow and reference-escape errors, for example:
```
error: 'r' would outlive 'b'
```

### AI-Assisted Development
There is no `fidesc ai` or `fid ai` command. The language reference
([reference.md](reference.md)) cites the compiler function behind each rule,
which is what an AI assistant needs to write Fides that compiles.

---

## Community Building

### Open Source Strategy
- **MIT/Apache license** — permissive, no GPL contamination
- **GitHub** — where developers already are
- **Good first issues** — labeled for newcomers
- **Architecture docs** — help contributors understand the codebase

### Documentation Strategy
- **Fides Book** — free online book (like "The Rust Programming Language")
- **Interactive Tutorial** — learn by doing, in the browser
- **Examples Library** — real-world code for every use case
- **Playground** — try Fides without installing anything

### Conference Strategy
- **Talks at systems conferences** — OSDI, SOSP, PLDI
- **Talks at AI conferences** — NeurIPS, ICML (for the AI/ML angle)
- **Talks at embedded conferences** — Embedded World, IoT World
- **Blog posts** — technical deep dives, benchmarks, case studies

---

## Success Metrics

| Metric | Year 1 | Year 2 | Year 3 | Year 5 |
|---|---|---|---|---|
| GitHub stars | 1K | 10K | 50K | 100K |
| Active developers | 50 | 500 | 2K | 10K |
| Production users | 1 | 10 | 50 | 500 |
| Packages | 10 | 100 | 1K | 10K |
| Conference talks | 1 | 5 | 20 | 50 |
| University courses | 0 | 1 | 5 | 20 |

---

## The Adoption Funnel

```
Awareness (people hear about Fides)
    ↓ 10% convert
Interest (people try the playground)
    ↓ 20% convert
Trial (people install fidesc)
    ↓ 30% convert
Adoption (people use Fides for a project)
    ↓ 50% convert
Advocacy (people recommend Fides to others)
```

**Key conversion points:**
1. **Awareness → Interest:** Killer demos (hot reload on a robot, AI on a microcontroller)
2. **Interest → Trial:** Playground + one-command install
3. **Trial → Adoption:** Fast compilation + hot reload (instant gratification)
4. **Adoption → Advocacy:** Safety + performance (results speak for themselves)

---

# Fides vs The World — Competitive Analysis

> Honest assessment. No ego. No vanity. Just facts.

## The Competition

### C — The Legacy Champion
| Dimension | Rating | Notes |
|---|---|---|
| Performance | 10/10 | Optimal machine code, zero overhead |
| Safety | 1/10 | 70% of CVEs are memory safety issues |
| Flexibility | 10/10 | Can do anything, anywhere |
| Compilation | 8/10 | Fast compilation |
| Ecosystem | 10/10 | Everything talks to C |
| Metaprogramming | 2/10 | Preprocessor hacks |
| Concurrency | 3/10 | Manual, error-prone |
| Developer velocity | 4/10 | No safety net, slow debugging |

**C's fatal flaw:** Memory unsafety is structural, not fixable without changing the language.

### Rust — The Safety Champion
| Dimension | Rating | Notes |
|---|---|---|
| Performance | 9/10 | Near-optimal, zero-cost abstractions |
| Safety | 9/10 | Best in class, but borrow checker is rigid |
| Flexibility | 7/10 | Borrow checker rejects valid patterns |
| Compilation | 2/10 | Universally cited as #1 pain point |
| Ecosystem | 8/10 | Growing fast, crates.io |
| Metaprogramming | 6/10 | Two macro systems, complex |
| Concurrency | 6/10 | Async is "suffering" (their word) |
| Developer velocity | 3/10 | 25-30 min builds, no hot reload |

**Rust's fatal flaw:** Compile times + borrow checker rigidity + async complexity create a productivity tax that never fully goes away.

### Zig — The Elegance Champion
| Dimension | Rating | Notes |
|---|---|---|
| Performance | 9/10 | Excellent, comptime helps |
| Safety | 3/10 | No memory safety, relies on discipline |
| Flexibility | 9/10 | Explicit allocators, comptime |
| Compilation | 7/10 | Fast, but comptime can be slow |
| Ecosystem | 4/10 | Small but growing |
| Metaprogramming | 9/10 | comptime is brilliant, unified |
| Concurrency | 4/10 | Basic, manual |
| Developer velocity | 7/10 | Fast iteration, but no safety net |

**Zig's fatal flaw:** No memory safety. "Engineer discipline" doesn't scale to millions of lines of code.

### Mojo — The AI Champion
| Dimension | Rating | Notes |
|---|---|---|
| Performance | 9/10 | MLIR-based, AI-optimized |
| Safety | 5/10 | Some safety, not Rust-level |
| Flexibility | 8/10 | Python-like + systems-level |
| Compilation | 5/10 | Heavy compile-time, code explosion |
| Ecosystem | 3/10 | Very new, AI-focused |
| Metaprogramming | 8/10 | comptime-like, MLIR-powered |
| Concurrency | 6/10 | AI-parallelism focus |
| Developer velocity | 6/10 | Python syntax helps, but compile cost |

**Mojo's fatal flaw:** Niche focus (AI/ML), not a general systems language. Still depends on MLIR infrastructure.

---

## Fides — Current State

| Dimension | Current | Target | How |
|---|---|---|---|
| Performance | 7/10 | 9/10 | Custom codegen with 23 opt passes (enabled by default), LTO (`--lto`), loop vectorization + SLP (SSE2, constant trips). No PGO, no variable-trip vectorization. LLVM is 20+ years ahead but gap is narrowing. |
| Safety | 8/10 | 10/10 | Capabilities + effects + sandbox + borrow checker + reference escape check + 21 safety rules enforced at compile time. Data races: globals need a lock, spawned arguments must be `@send` and cross as deep copies; the owner counts backing copy-on-write are not atomic, so a simultaneous send of one value, or a mutation while a send copy walks it, is still unchecked (CN52). `var b = a` on a `Vec` shares the data until the first write (copy-on-write, proposal 0004). Binary hardening (stack canaries, PIE, RELRO, NX stack). |
| Flexibility | 7/10 | 10/10 | Inline assembly (x86 only), comptime, FFI, dynamic loading, conditional compilation. Bare metal and ARM64/RISC-V are incomplete. No C++ interop. |
| Compilation | 5/10 | 10/10 | Custom IR, no LLVM, integrated linker on Windows. Sub-second for small programs; ~6,300 lines/s for `fid` on its own source (Nov 21) |
| Ecosystem | 2/10 | 8/10 | Package manager (ark) implemented, no crates registry yet, doc generator (scribe) implemented, 403 stdlib modules. Rust has 100k+ crates. C has everything. |
| Metaprogramming | 8/10 | 10/10 | comptime is powerful: `@derive(Debug/Clone/Serialize/Deserialize)`, `comptime gen { }`, reflection. No procedural macros. |
| Concurrency | 6/10 | 10/10 | OS threads (`spawn`, `@send` arguments), `parallel { }`, green tasks (`async fn`, `task` module), bounded MPSC channels, `select`, atomics (`use atomic`). Native async works since Nov 6. |
| Developer velocity | 7/10 | 10/10 | LSP + formatter + linter + `fid fix` + `fid debug` + `fid profile` + bench + stack traces + error codes with Fix lines. No in-process hot reload (`fid watch` re-runs a command). Dec 4: the tooling rows of the tables below are generated from docs/reference/features.json. |
| Security | 9/10 | 10/10 | sandbox + cap-aware linking + @constant_time + @tainted + binary hardening — compile-time, zero runtime cost. Best-in-class. |
| Tooling | 6/10 | 8/10 | LSP (diagnostics + completion + hover + goto-def), formatter, linter, bench, stack traces. Debugger (`fid debug`; DWARF/PDB from `fid emit -g`), profiler (`fid profile`), doc generator (`fid doc`, scribe), package manager (ark), coverage tool (`fid veil`), fuzzer (`fid fuzz`). Rust has cargo + rust-analyzer + rustfmt + clippy + rustdoc. |
| Community | 1/10 | 7/10 | Independent, no corporate backing. Rust has Mozilla/AWS/Google. Zig has Zig Foundation. |

> **Current state (Aug 2026, corrected Nov 6):**
> - ⚠️ **Compilation is fast only for small programs** — sub-second for hello world; the ~361K-line compiler takes 57 s with an -O2 `fid` (Nov 21; 74 s for 158,516 lines on Nov 9)
> - ✅ **Safety checks work** — effects + capabilities (per call) + borrow checker + escape check are enforced at compile time; regions are scopes with budgets
> - ⚠️ **Hot reload is recompile-and-restart** — `fidesc watch` rebuilds and reruns (Linux ELF), reports changed functions, keeps `persist` variables; no in-process swap
> - ✅ **Custom toolchain works** — self-hosted codegen, linker, ELF/PE/Mach-O/COFF emitters
> - ✅ **`sandbox { }`** — rejects IO in the block and in any function it calls, `p_file_read` included (fixed by Nov 15; until then IO through a called function got through)
> - ✅ **Memory budgets** — `region r with budget(N)` counts heap growth too, through any function the block calls (fixed by Nov 15; until then declared locals only)
> - ✅ **`watch --diff` works** — PIR L2 line diff + binary size delta on each reload
> - ✅ **Capability-aware linking works** — `--caps` flag strips ungranted functions from binary
> - ✅ **Optimizer enabled by default** — 23 passes including const-fold, CSE, GVN, DCE, DSE, inline, unroll, TCO, loop-vec, SLP. `--lto` for aggressive cross-module inlining.
> - ✅ **C codegen at 343/343 test parity** (Nov 2 full suite). Binary hardening: stack canaries, PIE/ASLR, RELRO, NX stack. Stack traces on panic.
> - ✅ **LSP server works** — `fidesc lsp` provides JSON-RPC over stdio with diagnostics, completion, hover, goto-definition. No external dependencies.
> - ✅ **Generics work** — `enum Option<T>`, `struct Foo<T>`, generic functions with inference, checked bounds and turbofish (`fid`)
> - ✅ **Concurrency works** — `spawn` (OS threads), bounded MPSC channels (`p_chan_*`), executor runtime (`p_executor_*`), async IO (`p_net_*`, `p_fs_read_async`), `select` statement
> - ✅ **Tooling works** — `fidesc fmt` (formatter), `fidesc lint` (linter), `fidesc bench` (benchmarking), stack traces on panic
> - ✅ **Type inference works** — Bidirectional (contextual literals, `-> _` return type inference)
> - ✅ **Auto-vectorization works** — Loop-vec (constant trips) + SLP (p_simd_load/store/add/sub/mul/div → SSE2)
> - ✅ **403 stdlib modules** (Nov 19) — core, vec, math, channel, sync, atomic, task, ecs, events, parallel, db, http, json, file, time, plus QUIC/TLS 1.3, databases, industrial and robotics protocols, drivers, media, ML and interop (uefi moved to fides-os)
> - ✅ **Binary hardening** — All C codegen output compiled with stack canaries, PIE/ASLR, full RELRO, NX stack
> - ✅ **Security annotations** — `@constant_time` (side-channel defense), `@tainted` (injection defense)
> - ⚠️ **Package manager (ark)** — path/git deps implemented, registry pending
> - ⚠️ **Debugger** — `fidesc debug` (interpreter) only: `fid` has no debug command (compiler/debugger.fd is not wired); native Linux builds carry `.debug_line` since Nov 9
> - ⚠️ **Cross-compilation** — `build --target arm64-linux`/`riscv64-linux` exist and are experimental; ARM64/RISC-V runtimes are stubs
> - ✅ **Green tasks** — `async fn` runs as a task on its own stack (native since Nov 6; the interpreters run an async body to the end at the call)
> - ⚠️ **Data race checks** — `@send` arguments for `spawn`, locked writes to globals; data shared through a `Vec` handle or pointers is not checked

---

## Where Fides Wins Uniquely

### No other language has ALL of these:
1. **Region-based memory safety** (Rust has borrow checking, Zig has nothing, C has nothing)
2. **Effect handlers for concurrency** — ✅ Effect tracking works + OS threads + channels + executor + select. Rust has working async, Go has goroutines, C has pthreads.
3. **Capability-based security** (No systems language has this)
4. **`sandbox { }` capability revocation** — ⚠️ PARTIAL (direct calls in the block only; IO through a called function gets through)
5. **Compile-time memory budgets** — ⚠️ PARTIAL (counts declared locals; heap growth is not counted)
6. **`persist` variables across hot reloads** — ✅ IMPLEMENTED (no language has scope-level state persistence)
7. **`watch --diff` optimizer visibility** — ✅ IMPLEMENTED (impossible with LLVM-based compilers)
8. **Capability-aware linking** — ✅ IMPLEMENTED (no linker strips code based on capabilities)
9. **comptime metaprogramming** (Zig has it but not type-safe at declaration, Rust uses macros)
10. **Recompile-on-save** (`fidesc watch`, Linux only; restarts the program — not in-process hot reload yet)
11. **Custom toolchain** (Every modern language uses LLVM — we don't. But this also means no LLVM optimizations)
12. **Few external dependencies** (No LLVM, no external linker or assembler on the native Windows path, which still imports kernel32 and msvcrt; other targets need a C compiler. But also: no LLVM ecosystem)
13. **Built-in LSP server** — ✅ IMPLEMENTED (`fidesc lsp` with completion, hover, goto-def. No external deps.)
14. **`@constant_time` annotation** — ✅ IMPLEMENTED (prevents timing side-channel attacks. No other language has this.)
15. **`@tainted` annotation** — ✅ IMPLEMENTED (a tainted parameter cannot reach a sink; the typed-string constructors still accept any string)
16. **Binary hardening by default** — ✅ IMPLEMENTED (stack canaries, PIE, RELRO, NX stack — no opt-in required)
17. **AI/robotics/IoT ready** — ⚠️ PARTIAL (SIMD, bare metal, real-time effects, tensor types, autograd, GPU/SPIR-V exist but no real hardware drivers, no RTOS integration)

### The "Killer App" Argument
What can you do in Fides that you can't do in any other language?

- **Write a safe OS kernel with hot reload** — Rust can do safe kernels but no hot reload. Zig can do hot reload but no safety. C can do kernels but no safety. *(Note: Fides's kernel story is theoretical — no real kernel has been written in Fides yet.)*
- **Write a robot control system with real-time guarantees and memory safety** — Rust's async doesn't support real-time well. Zig has no safety. C has no safety. *(Note: Fides's real-time effects are parsed but the runtime doesn't enforce deadlines yet.)*
- **Deploy a web server with zero external dependencies** — Rust needs a linker. Zig needs a linker. C needs everything. *(Note: Fides's HTTP stdlib is basic — not production-grade.)*
- **Run untrusted plugins with compile-time proof they can't do IO** — the goal of `sandbox { }`. Checked since Nov 15: IO in a function called from the block is rejected too (until then it got through).
- **Prove an embedded system stays within 4KB of memory at compile time** — the goal of `region r with budget(4096)`. Checked since Nov 15: heap growth counts, and what has no size known at compile time is rejected (until then only declared locals counted).
- **Strip all network code from a binary by not granting the Net capability** — `fidesc build --caps "IO"` removes Net-dependent functions. No other linker does this. ✅ This works today.
- **See what the optimizer did when you changed one line** — `fidesc watch --diff` shows PIR + binary size changes. LLVM compilers are black boxes. ✅ This works today.

> **Honest caveat:** Of the "killer apps" above, cap-aware linking and watch
> --diff work today (both in `fidesc`); sandbox and memory budgets are partial. The kernel/robotics/web server
> scenarios are theoretically possible but haven't been demonstrated in real
> deployments. Fides's unique features are real, but their practical value is
> unproven at scale.

---

## Where Fides Could Lose

### Honest Risks

1. **Ecosystem cold start** — Rust has crates.io, C has everything. Fides starts at zero. This is the biggest practical barrier.

2. **Custom codegen quality** — LLVM has 20+ years of optimization. Our codegen will be worse for years. We mitigate by focusing on compilation speed first, optimization quality later.

3. **Region inference complexity** — If region inference requires explicit annotations everywhere, it becomes as annoying as Rust lifetimes. The key is making 90% of code annotation-free.

4. **Effect handler runtime overhead** — Delimited continuations have overhead. We mitigate by compiling effect handlers away when the handler is statically known.

5. **Adoption chicken-and-egg** — People use languages with ecosystems. Ecosystems form around languages with users. We break this by targeting niches where Fides uniquely wins (embedded AI, robotics, safe kernels).

6. **Team size** — Building a custom toolchain is massive work. LLVM has hundreds of contributors. We need to be strategic about what we build vs what we defer.

---

## What Fides Doesn't Do (That Others Do)

This is the honest list of gaps. No spin. The Fides column of these tables
and of the Developer Experience, Ecosystem and Platform Support tables of the
head-to-heads below is generated by `scripts/feature-tables.py` from
[features.json](features.json), where each claim names its evidence (a test,
a `fid` command, a stdlib module); `python scripts/feature-tables.py --check`
fails when a claim has no test or the tables were edited by hand. Edit
features.json, not the tables. The other tables of this file are not
generated and were last checked by hand; where they disagree with a
generated one, the generated one is right. Current state by area:
[status.md](status.md).

### Concurrency & Parallelism

<!-- feature-table: gap-concurrency -->
| Feature | Rust | Zig | Go | C | Fides |
|---|---|---|---|---|---|
| OS threads | ✅ `std::thread` | ✅ `std.Thread` | ✅ goroutines (runtime) | ✅ pthreads | ✅ `spawn` (OS threads), `spawn_scope` |
| Data race prevention | ✅ Send/Sync (compile-time) | ❌ None | ✅ Race detector (runtime) | ❌ None | ⚠️ `@send` on spawned arguments, globals need a lock (E082); the owner counts behind shared `Vec`/`str`/`HashMap` buffers are not atomic (CN52) |
| Channels / message passing | ✅ `std::sync::mpsc` | ❌ None | ✅ Built-in channels | ⚠️ Manual | ✅ bounded MPSC channels (`stdlib/channel.fd`, `p_chan_*`) |
| Mutex / RwLock / Condvar | ✅ `std::sync` | ⚠️ Basic | ✅ `sync` package | ⚠️ pthreads | ✅ `Mutex<T>`, `SyncMutex`, `SyncRwLock` (`stdlib/sync.fd`) |
| Async runtime | ✅ Tokio (mature) | ❌ None | ✅ Built-in (goroutines) | ❌ None | ✅ `async fn` green tasks and an executor (`p_executor_*`, `stdlib/async.fd`) |
| Async file I/O | ✅ tokio::fs | ❌ None | ✅ Built-in | ❌ None | ⚠️ `p_fs_read_async`, `p_net_*` builtins |
| Parallel iterators | ✅ rayon | ❌ None | ⚠️ errgroup | ⚠️ OpenMP | ⚠️ `par_map`/`par_for_each`/`par_reduce` over `Vec<i64>` (`stdlib/parallel.fd`), `parallel { \| a \| b }` |
| Atomic operations | ✅ `std::sync::atomic` | ✅ `@atomicLoad` | ✅ `sync/atomic` | ✅ `stdatomic.h` | ✅ `use atomic` (every ordering runs as SeqCst) |
| Thread-safe ref counting | ✅ `Arc<T>` | ❌ None | ✅ Built-in | ❌ None | ⚠️ `Arc<T>` with manual `clone`/`drop` (`stdlib/rc.fd`) |
| Select statement | ❌ None | ❌ None | ✅ `select` | ❌ None | ✅ `select { case ch => x => { } }` |
<!-- /feature-table: gap-concurrency -->

**Impact:** Fides now has working concurrency: OS threads (`spawn`), bounded
MPSC channels (`p_chan_*`), an executor runtime with non-blocking poll
(`p_executor_*`), async IO (`p_net_*`, `p_fs_read_async`), Go-style
`select` statements for multi-channel multiplexing, green tasks, atomics and
`@send` checks on spawned arguments. Rust's concurrency is more mature
(Send/Sync, Tokio ecosystem).

### Tooling & Developer Experience

<!-- feature-table: gap-tooling -->
| Feature | Rust | Zig | Go | Fides |
|---|---|---|---|---|
| Package manager | ✅ cargo (gold standard) | ⚠️ Zon (immature) | ✅ go modules | ✅ `ark` (`fid ark`): ark.toml, ark.lock, path/git/index dependencies, `[features]`, workspaces |
| Code formatter | ✅ rustfmt | ✅ zig fmt | ✅ gofmt | ✅ `fid fmt` (`--check`, `-w`) |
| Linter | ✅ clippy | ❌ None | ✅ go vet | ✅ `fid lint`: unused functions/imports/parameters, `unwrap()` outside tests, style; `--perf` for quadratic patterns in loops |
| Debugger | ✅ gdb/lldb (DWARF) | ✅ lldb (DWARF) | ✅ delve | ✅ `fid debug` (breakpoints and conditions, step/next/finish, watch, backtrace, locals; runs the program in the interpreter); `fid emit -g` writes DWARF / PDB for gdb, lldb and Windows debuggers |
| Profiler | ✅ perf/flamegraph | ⚠️ Basic | ✅ pprof | ⚠️ `fid profile` (per-function time; `--pid` samples a running program); `fid run --profile` feeds PGO |
| Doc generator | ✅ rustdoc (docs.rs) | ✅ autodoc | ✅ godoc | ✅ `fid doc` / scribe (HTML or Markdown from `///` comments); `fid doctest` runs their examples |
| Test framework | ✅ `#[test]` (mature) | ⚠️ Basic | ✅ `testing` | ✅ `fid test`: `test_*` and `@test` functions, `@should_panic`, `@ignore`; table tests and mocks in `stdlib/test.fd` |
| Benchmarking | ✅ criterion | ⚠️ Basic | ✅ `testing.B` | ✅ `fid bench` (`-n`, through C) |
| Fuzzing | ✅ cargo-fuzz | ❌ None | ✅ go-fuzz | ✅ `fid fuzz` on `fn fuzz_*(Vec<u8>)`; coverage-guided mutation and crash minimization (`stdlib/fuzz.fd`); `fid reduce` shrinks a failing program |
| Property testing | ✅ proptest | ❌ None | ✅ gopter | ❌ No generators/shrinking library for properties (`stdlib/fuzz.fd` mutates bytes) |
| LSP: completion | ✅ rust-analyzer | ✅ zls | ✅ gopls | ✅ `fid lsp` (keywords, symbols, fields) |
| LSP: goto-def | ✅ rust-analyzer | ✅ zls | ✅ gopls | ✅ `fid lsp` |
| LSP: hover | ✅ rust-analyzer | ✅ zls | ✅ gopls | ✅ `fid lsp` (signatures, the inferred type of a local) |
| LSP: rename | ✅ rust-analyzer | ✅ zls | ✅ gopls | ✅ `fid lsp` (`textDocument/rename`, references) |
| LSP: code actions | ✅ rust-analyzer | ⚠️ Partial | ✅ gopls | ⚠️ `fid lsp` (`textDocument/codeAction`: the fixes `fid fix` applies) |
| Stack traces on panic | ✅ Backtrace | ✅ Stack trace | ✅ Stack trace | ✅ Panic traces from the machine stack (run, C, native) |
| REPL history | ✅ evcxr (external) | ❌ None | ❌ None | ⚠️ `fid repl` (multi-line input, `:inspect`); no saved history |
<!-- /feature-table: gap-tooling -->

**Impact:** The core developer workflow is there: `fid lsp`, `fid fmt`,
`fid lint`, `fid fix`, `fid test`, `fid bench`, `fid fuzz`, `fid profile`,
`fid debug`, `fid doc` and the package manager ark. Still missing: a
property-testing library and REPL history. Rust's tooling is more mature
and far more widely used.

### Code Quality & Optimization

<!-- feature-table: gap-codegen -->
| Feature | Rust (LLVM) | Zig (LLVM) | Go | C (GCC/LLVM) | Fides |
|---|---|---|---|---|---|
| Loop unrolling | ✅ Automatic | ✅ Automatic | ⚠️ Limited | ✅ Automatic | ✅ `fid emit` mid-end unrolls (on by default; the C path leaves it to the C compiler) |
| Vectorization (SIMD auto) | ✅ LLVM auto-vec | ✅ LLVM auto-vec | ❌ None | ✅ GCC auto-vec | ⚠️ Machine-layer loop vectorization and `@simd` loops; narrower than LLVM's |
| Inlining | ✅ Cross-crate | ✅ Cross-crate | ⚠️ Limited | ✅ LTO | ✅ Whole-program inlining on `fid emit` (small functions, closures) |
| Link-time optimization | ✅ LTO | ✅ LTO | ❌ None | ✅ LTO | ✅ Whole program by construction: `fid emit` lowers the program and the stdlib it reaches as one unit (`compiler/reach.fd`) |
| Profile-guided opt | ✅ PGO | ✅ PGO | ❌ None | ✅ PGO | ✅ `fid run --profile` then `fid emit --profile-use` (block layout, inlining) |
| Dead code elimination | ✅ LLVM | ✅ LLVM | ✅ Linker | ✅ Linker | ✅ IR-level DCE, reachability (`compiler/reach.fd`), capability-aware stripping |
| Constant propagation | ✅ LLVM | ✅ LLVM | ✅ Compiler | ✅ LLVM | ✅ SCCP and constant folding on `fid emit` |
| Tail call optimization | ✅ LLVM | ✅ LLVM | ❌ None | ✅ LLVM | ✅ Tail calls on `fid emit` (on by default) |
| Escape analysis | ✅ LLVM | ✅ LLVM | ✅ Compiler | ⚠️ Limited | ⚠️ Non-escaping closure environments, Boxes and fixed-size Vecs move to the stack; `fid explain --alloc` says why the rest is on the heap |
| Register allocation | ✅ Graph coloring | ✅ LLVM | ✅ Compiler | ✅ LLVM | ✅ Linear scan with live-range splitting and a checker (`FID_VERIFY=1`); greedy allocator opt-in |
<!-- /feature-table: gap-codegen -->

**Impact:** Fides-generated binaries will be slower than Rust/Zig/C for
compute-heavy workloads. LLVM's auto-vectorization, LTO, and PGO are
decades of engineering we don't have. For I/O-bound or safety-critical
code, this doesn't matter. For HPC, game engines, or data processing,
it does.

### Standard Library Depth

<!-- feature-table: gap-stdlib -->
| Feature | Rust | Go | Python | Fides |
|---|---|---|---|---|
| HTTP client | ✅ reqwest | ✅ net/http | ✅ requests | ✅ `stdlib/http_client.fd`, `https.fd`, HTTP/2 and HTTP/3 |
| HTTP server | ✅ actix/axum | ✅ net/http | ✅ flask/fastapi | ✅ `stdlib/http.fd`, router and middleware, HTTP/2 |
| JSON serialization | ✅ serde_json | ✅ encoding/json | ✅ json | ✅ `stdlib/json.fd`, `@derive(Serialize, Deserialize)`, JSON Schema |
| Regex engine | ✅ regex crate | ✅ regexp | ✅ re module | ✅ `stdlib/regex.fd`: a linear-time engine with captures (and `regex_matches` wildcards) |
| Date/time | ✅ chrono | ✅ time | ✅ datetime | ✅ `stdlib/datetime.fd` (wall clock, calendar), `tz.fd` (TZif time zones) |
| Crypto/hashing | ✅ ring/rustls | ✅ crypto | ✅ hashlib | ✅ SHA-2, BLAKE3, AES-GCM, ChaCha20-Poly1305, Ed25519, X25519, RSA, ECDSA, post-quantum (`stdlib/pqc.fd`) |
| TLS/SSL | ✅ rustls | ✅ crypto/tls | ✅ ssl | ✅ TLS 1.3 in Fides (`stdlib/tls13.fd`), DTLS, QUIC |
| Database drivers | ✅ diesel/sqlx | ✅ database/sql | ✅ psycopg2/etc | ✅ SQLite, PostgreSQL, MySQL, Redis, MongoDB |
| Async I/O | ✅ tokio::fs | ✅ os package | ✅ asyncio | ⚠️ `p_fs_read_async`, `p_net_*`; tasks over IOCP (native Windows) |
| Compression | ✅ flate2/zstd | ✅ compress | ✅ gzip/zlib | ✅ deflate/gzip, zstd, brotli, zip, tar |
| Image processing | ✅ image crate | ✅ image | ✅ PIL | ⚠️ `stdlib/image.fd`, PNG and JPEG decoding |
| Random numbers | ✅ rand crate | ✅ math/rand | ✅ random | ✅ `stdlib/random.fd`, OS randomness (`p_os_random_u64`) |
| Logging | ✅ log/tracing | ✅ log | ✅ logging | ✅ `stdlib/log.fd` (levels, structured fields), `audit_log.fd` |
| CLI parsing | ✅ clap | ✅ flag | ✅ argparse | ✅ `stdlib/args.fd` |
| Temp files | ✅ tempfile | ✅ ioutil | ✅ tempfile | ✅ `fs_temp_file`, `fs_temp_dir` (`stdlib/fs.fd`) |
| Iterators | ✅ Iterator trait | ⚠️ Basic | ✅ Generators | ✅ `for x in vec`, adapters (take, skip, zip, ...) |
| Collections (BTree, etc.) | ✅ std::collections | ✅ Built-in | ✅ collections | ✅ Vec, HashMap, Deque, LinkedList, HashSet, BTreeMap, BTreeSet, RingBuffer, OrderedMap |
| String processing | ✅ std::string | ✅ strings | ✅ str methods | ✅ `stdlib/string.fd`, f-strings, StringBuilder, Unicode |
| Path manipulation | ✅ std::path | ✅ path/filepath | ✅ os.path | ✅ `stdlib/path.fd` |
| Process management | ✅ std::process | ✅ os/exec | ✅ subprocess | ✅ `stdlib/process.fd` (run, capture, env, typed shell strings) |
<!-- /feature-table: gap-stdlib -->

**Impact:** Fides's stdlib has 403 modules (Nov 19). Rust's crates.io has 100k+.
Even Go's standard library is vast. For any real project, you'll need
to build infrastructure that other languages give you for free.

### Language Features Missing

<!-- feature-table: gap-language -->
| Feature | Rust | Zig | Go | C | Fides |
|---|---|---|---|---|---|
| Iterators / generators | ✅ Iterator trait | ⚠️ Basic | ⚠️ Basic | ❌ None | ✅ `for x in vec`, adapters |
| Trait `Display`/`Debug` | ✅ Derive macros | ❌ None | ✅ Stringer | ❌ None | ✅ `@derive(Debug)` |
| `From`/`Into` conversions | ✅ Traits | ❌ None | ❌ None | ❌ None | ❌ No conversion traits; `as` casts and named functions |
| `Drop` trait (custom cleanup) | ✅ Trait | ✅ `defer` | ✅ `defer` | ❌ None | ⚠️ `defer`, `errdefer`; a `drop` method runs at function exit for locals with an explicit struct type |
| `Copy`/`Clone` traits | ✅ Derive | ⚠️ Implicit | ⚠️ Implicit | ⚠️ Implicit | ✅ `@derive(Clone)` |
| `Default` trait | ✅ Derive | ❌ None | ❌ None | ❌ None | ✅ `@derive(Default)` |
| `PartialEq`/`Eq`/`Hash`/`Ord` | ✅ Derive | ❌ None | ⚠️ Built-in | ❌ None | ⚠️ `@derive(PartialEq, Eq)`; struct `==` compares fields; no `Hash`/`Ord` derive |
| Serialization (serde) | ✅ serde (gold standard) | ❌ None | ✅ encoding/json | ❌ None | ✅ `@derive(Serialize, Deserialize)` (JSON) |
| `#[derive]` macros | ✅ Powerful | ❌ None | ❌ None | ❌ None | ✅ `@derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)`; no user-defined derives |
| Error trait / error chaining | ✅ `std::error::Error` | ❌ None | ✅ `error` type | ❌ None | ✅ `Result<T, E>`, `?`, `try { }` |
| Non-exhaustive enums/structs | ✅ `#[non_exhaustive]` | ❌ None | ❌ None | ❌ None | ❌ Not yet |
| Const generics (full) | ✅ Stable | ❌ None | ❌ None | ❌ None | ⚠️ Const generic functions, structs and impls |
| Associated types (full) | ✅ Stable | ❌ None | ❌ None | ❌ None | ⚠️ `type Item` in traits, `T::Item`; bounds on an associated type not yet (CN62) |
| GATs (full) | ✅ Stable | ❌ None | ❌ None | ❌ None | ⚠️ Basic generic associated types |
| Conditional compilation | ✅ `#[cfg]` | ✅ `comptime` | ✅ Build tags | ✅ `#ifdef` | ✅ `@cfg(…)` (platform, os, arch, debug/release, feature) |
| Feature flags | ✅ `#[feature]` | ❌ None | ❌ None | ❌ None | ✅ ark `[features]` and `@cfg(feature = "…")` |
| Workspaces / multi-crate | ✅ cargo workspaces | ✅ build.zig | ✅ go.work | ⚠️ Makefiles | ✅ ark `[workspace] members`, one ark.lock |
| Dynamic loading (.so/.dll) | ✅ libloading | ✅ `@cImport` | ✅ plugin | ✅ dlopen | ✅ `p_dl_open`/`p_dl_sym`/`p_dl_call`, `stdlib/dynlib.fd` |
| C++ interop | ✅ `extern "C++"` | ⚠️ Limited | ❌ None | ✅ Native | ❌ C only |
| Inline functions | ✅ `#[inline]` | ✅ `inline` | ⚠️ Automatic | ✅ `static inline` | ⚠️ The inliner decides; no `inline` attribute |
| Stack traces | ✅ Backtrace | ✅ Stack trace | ✅ Stack trace | ⚠️ glibc backtrace | ✅ Panic traces from the machine stack (run, C, native) |
| Panic recovery | ✅ `catch_unwind` | ❌ None | ✅ `recover()` | ❌ None | ❌ Not yet: a panic ends the program |
| Type inference | ✅ Full HM | ❌ None | ⚠️ Partial | ❌ None | ✅ Bidirectional, generic arguments inferred, `-> _` |
| Select statement | ❌ None | ❌ None | ✅ `select` | ❌ None | ✅ `select { case ch => x => { } }` |
<!-- /feature-table: gap-language -->

**Impact:** Fides now has many patterns that Rust/Go developers expect: iterators
with adapters, `@derive(Debug/Clone/Serialize/Deserialize)`, `?` error chaining,
`try {}` blocks, conditional compilation (`@cfg`), dynamic loading (`p_dl_*`),
type inference (bidirectional + `-> _`), and `select` for channels. Still
missing: `From`/`Into` conversions, `Hash`/`Ord` derive, non-exhaustive
enums, feature flags, workspaces, panic recovery, `where` clauses, nested and
or-patterns.

### Platform & Interop

<!-- feature-table: gap-platform -->
| Feature | Rust | Zig | Go | C | Fides |
|---|---|---|---|---|---|
| Cross-compilation | ✅ `cargo build --target` | ✅ `zig build -Dtarget` | ✅ `GOOS/GOARCH` | ⚠️ Cross-toolchain | ✅ `--target`: native Linux x64/ARM64/RISC-V, Windows, Android, FreeBSD with no external tools; macOS, WASI and others through `zig cc` |
| C translation | ❌ Manual | ✅ `zig translate-c` | ❌ Manual | N/A | ⚠️ `tools/c2fd.fd` translates C to Fides (subset) |
| C++ interop | ✅ `extern "C++"` | ⚠️ Limited | ❌ None | ✅ Native | ❌ C only |
| Dynamic loading | ✅ libloading | ✅ `@cImport` | ✅ plugin | ✅ dlopen | ✅ `p_dl_open`/`p_dl_sym`/`p_dl_call`, `stdlib/dynlib.fd` |
| DWARF debug info | ✅ Full | ✅ Full | ✅ Full | ✅ Full | ✅ `fid emit -g`: DWARF (ELF, Mach-O, PE) and PDB |
| Link with C++ | ✅ Yes | ⚠️ Limited | ❌ No | ✅ Yes | ❌ C only |
| FFI to Python | ✅ PyO3 | ❌ None | ✅ cgo | ✅ ctypes/cffi | ⚠️ Calls into CPython (`stdlib/python.fd`); no Python extension modules |
| FFI to Node.js | ✅ napi-rs | ❌ None | ❌ None | ✅ node-addon | ❌ Via C only |
| WebAssembly (full) | ✅ wasm32 target | ✅ wasm32 target | ✅ wasm target | ⚠️ Emscripten | ⚠️ `fid wasm` (WASI preview 1, Tier 3) and `ccompile --target wasm32-wasi` (Tier 2) |
| Mobile (iOS/Android) | ✅ cargo + targets | ⚠️ Limited | ✅ gomobile | ⚠️ NDK | ⚠️ Android native (Tier 2), iOS device and simulator (Tier 3), `stdlib/android_ndk.fd` |
<!-- /feature-table: gap-platform -->

**Impact:** Cross-compilation needs no external tools on the machine layer: `fid emit --target x86_64-linux`, `aarch64-linux`, `riscv64-linux`, the Android and FreeBSD targets, and Windows x64 (`fid emit`) write executables directly ([platforms.md](platforms.md) gives each target's tier); macOS, WASI and other targets go through C and `zig cc`.
`fid emit -g` writes DWARF (and PDB on Windows), so gdb and lldb read
native Fides binaries. No C++ interop limits integration with existing C++
codebases.

### Ecosystem & Community

<!-- feature-table: gap-ecosystem -->
| Feature | Rust | Zig | Go | C | Fides |
|---|---|---|---|---|---|
| Package registry | ✅ crates.io (100k+) | ❌ None (Zon planned) | ✅ proxy.golang.org | ❌ None | ⚠️ A git index (`ark publish`, `ark search`, `ark yank`); no hosted registry, few packages |
| Documentation hosting | ✅ docs.rs | ⚠️ autodoc | ✅ pkg.go.dev | ⚠️ man pages | ⚠️ The project website (tools/site.fd, pages.yml); no per-package hosting |
| Community size | ✅ Large, active | ✅ Passionate | ✅ Large | ✅ Massive | ❌ Just starting |
| Corporate backing | ✅ Mozilla/AWS/Google | ⚠️ Zig Foundation | ✅ Google | ✅ Everyone | ❌ Independent |
| Conference talks | ✅ Many | ✅ Growing | ✅ Many | ✅ Many | ❌ None |
| Books published | ✅ Many | ⚠️ In progress | ✅ Many | ✅ Many | ⚠️ An in-repo book (docs/book/); none published |
| Online courses | ✅ Many | ⚠️ Growing | ✅ Many | ✅ Many | ⚠️ An in-repo course (docs/course/); none hosted elsewhere |
| Stack Overflow | ✅ 50k+ questions | ⚠️ Growing | ✅ 100k+ | ✅ 500k+ | ❌ None |
| GitHub stars | ✅ 90k+ (rust) | ✅ 30k+ (zig) | ✅ 120k+ (go) | ❌ N/A | ❌ Minimal |
| Production users | ✅ Many (AWS, Cloudflare, Discord) | ⚠️ Growing (Uber, Bun) | ✅ Many (Google, Uber, Twitch) | ✅ Everyone | ❌ None known |
<!-- /feature-table: gap-ecosystem -->

**Impact:** No community means no one to ask for help, no libraries to
reuse, no tutorials to learn from, no conference talks to watch. This is
the coldest of cold starts.

---

## The "100x" Claim — Honest Breakdown

| Claim | Reality | How |
|---|---|---|
| 100x faster compilation than Rust | **Plausible** | No LLVM, no proc macros, integrated linker. But only for small projects — Fides hasn't been tested on large codebases. |
| 100x faster iteration | **Plausible** | Hot reload vs full rebuild. But only if you don't need a debugger, formatter, or linter — which Fides doesn't have. |
| 10x faster runtime than Rust/Zig | **Not plausible** | Same machine code quality. Fides has auto-vec (loop-vec + SLP) but only for constant trip counts. LLVM's auto-vec is more general. LTO is available (`--lto`). |
| 2-3x faster runtime in specific cases | **Plausible for effect-aware opts** | Effect-based dead call elimination, pure call hoisting, and `@deterministic` CSE are unique to Fides. These can eliminate work LLVM can't. |
| 10x fewer bugs than C | **Plausible** | Memory safety eliminates 70% of CVEs. But Fides's own compiler may have bugs that produce wrong code. |
| 10x easier concurrency than Rust | **Plausible** | Effect handlers + channels + select are simpler than Rust's async/Send/Sync/Pin. No "async coloring" of functions. But Fides lacks data race prevention (Send/Sync). |
| 10x smaller binaries than C | **Plausible** | Dead code elimination at IR level, no libc, `--caps` stripping. But C with `-Os` and manual stripping can get close. |
| 10x safer than Rust | **Not plausible** | Rust's borrow checker is proven at scale (Firefox, Linux kernel). Fides's regions are unproven in production. Both are memory-safe. |
| 10x better DX than Rust | **Plausible for iteration** | Hot reload + fast compilation + LSP + formatter + linter. But Rust has mature registry — Fides has ark (package manager), scribe (doc generator), veil (coverage), probe (debugger, `fidesc` only) implemented; the package index (github.com/pledgeandgrow/pacts) is live with the first pacts. |

**The "100x" is about compilation speed and iteration, not runtime performance
or overall developer experience.** Fides compiles fast and hot-reloads, but
the total developer experience (including debugging, tooling, library
availability) is currently worse than Rust, Go, and even C.

---

## Fides vs C — Detailed Head-to-Head

C is the most relevant comparison because Fides is designed as a C replacement.
Both target the same space: systems programming, bare metal, embedded, OS
kernels. Here's an honest feature-by-feature comparison.

### Memory Safety

| Feature | C | Fides |
|---------|---|---|
| Buffer overflow protection | ❌ None | ✅ Bounds checking, always on (dropped where a counted loop proves the index) |
| Use-after-free detection | ❌ None | ✅ Region-based, compile-time |
| Dangling pointer detection | ❌ None | ✅ Region escape detection, compile-time |
| Integer overflow checking | ❌ Silent wrap | ✅ Panics, always on (`@wrapping` to opt out) |
| Division by zero | ❌ UB / crash | ✅ Runtime panic, always on |
| Null pointer dereference | ❌ UB / segfault | ⚠️ Runtime check (no compile-time null tracking yet) |
| Memory leaks | ❌ Manual | ✅ `defer` + region-based cleanup |

**Verdict:** Fides eliminates the entire class of memory safety bugs that cause
70% of C CVEs. Zero runtime cost in most cases (compile-time checks).

### Security

| Feature | C | Fides |
|---------|---|---|
| Capability system | ❌ None | ✅ Compile-time capability checking |
| `sandbox { }` revocation | ❌ Impossible | ⚠️ Compile-time for direct calls only |
| Capability-aware linking | ❌ None | ✅ `--caps` strips ungranted code |
| Effect system | ❌ None | ✅ `!IO`, `!Net`, `!Spawn`, `!{}` (pure) |
| Prove function is pure | ❌ Impossible | ✅ `!{}` annotation, compiler-enforced |
| Prove code can't do IO | ❌ Impossible | ⚠️ `sandbox { }` misses IO in called functions |
| Prove code can't network | ❌ Impossible | ✅ `--caps "IO"` strips Net code |

**Verdict:** Fides has a security model that C fundamentally cannot have. C's
authority is ambient — any code can call `open()` or `socket()` at any time.
Fides's authority is explicit and revocable, verified at compile time.

### Performance

| Feature | C | Fides |
|---------|---|---|
| Machine code quality | ✅ 10/10 (40+ years of optimizer work) | ⚠️ 7/10 (custom codegen, 23 opt passes, loop-vec + SLP, LTO) |
| Auto-vectorization | ✅ GCC/LLVM auto-vec | ✅ Loop-vec + SLP (SSE2, constant trips) |
| Link-time optimization | ✅ LTO | ✅ LTO (`--lto` flag) |
| Profile-guided optimization | ✅ PGO | ❌ Not yet |
| Register allocation | ✅ Graph coloring (mature) | ⚠️ Linear scan (known bug) |
| Zero-cost abstractions | ✅ Yes | ✅ Yes (capabilities, effects, regions all zero-cost) |
| Inline assembly | ✅ Yes (all architectures) | ⚠️ Yes (`asm!`) — x86 only |
| Bare metal support | ✅ Yes | ⚠️ `fid emit --bare` since Nov 6 (Multiboot flat binary, COM1; bare-metal.yml boots the test_bare_* tests under QEMU, green Nov 20) |
| SIMD | ✅ Yes (intrinsics, auto-vec) | ✅ Yes (stdlib `simd.fd` + auto-vec) |
| Compilation speed | ⚠️ Fast but needs external tools | ⚠️ Not measured against Zig; `fid` ~6,300 lines/s on its own source (Nov 21) |
| Binary size | ⚠️ Can be small with effort | ✅ Smaller by default (DCE, no libc, `--caps` stripping) |

**Verdict:** C wins on raw code quality today (LLVM/GCC have 40+ years of
optimization). Fides wins on compilation speed and binary size control. Fides's
codegen will improve over time; C's compilation model won't.

### Developer Experience

<!-- feature-table: c-devex -->
| Feature | C | Fides |
|---|---|---|
| Hot reload | ❌ None | ❌ No in-process reload; `fid watch <file> [cmd]` re-runs a command when the file changes (no test yet) |
| Persist state across reloads | ❌ None | ❌ `persist val` is accepted (test_persist) but nothing reloads code in a running process |
| See optimizer changes | ❌ None | ✅ `fid explain` (checks removed and kept, and why), `fid explain --alloc` |
| REPL | ❌ None | ✅ `fid repl` (multi-line input, `:inspect`, `:ast`) |
| Error messages | ❌ Cryptic preprocessor errors | ✅ Error codes, source context and a Fix line on every message; `fid explain-error` |
| Memory-safe debugging | ❌ Valgrind (slow, external) | ✅ `fid run --leaks`, `--checked-alloc` (guard pages, freed pages inaccessible); bounds and overflow checks |
| Package manager | ❌ None (make/cmake) | ✅ `ark` (`fid ark`): ark.toml, ark.lock, path/git/index dependencies, `[features]`, workspaces |
| LSP / IDE support | ⚠️ clangd (external, mature) | ✅ `fid lsp` (diagnostics, completion, hover, goto-def, rename, references, formatting, signature help, code actions) |
| Debugger | ✅ gdb/lldb (DWARF) | ✅ `fid debug` (breakpoints and conditions, step/next/finish, watch, backtrace, locals; runs the program in the interpreter); `fid emit -g` writes DWARF / PDB for gdb, lldb and Windows debuggers |
| Formatter | ⚠️ clang-format (external) | ✅ `fid fmt` (`--check`, `-w`) |
| Linter | ⚠️ clang-tidy (external) | ✅ `fid lint`: unused functions/imports/parameters, `unwrap()` outside tests, style; `--perf` for quadratic patterns in loops |
| Profiler | ✅ perf/gprof (external) | ⚠️ `fid profile` (per-function time; `--pid` samples a running program); `fid run --profile` feeds PGO |
| Stack traces | ⚠️ glibc backtrace | ✅ Panic traces from the machine stack (run, C, native) |
| Documentation generator | ⚠️ Doxygen (external) | ✅ `fid doc` / scribe (HTML or Markdown from `///` comments); `fid doctest` runs their examples |
| Test framework | ⚠️ Unity/CMocka (external) | ✅ `fid test`: `test_*` and `@test` functions, `@should_panic`, `@ignore`; table tests and mocks in `stdlib/test.fd` |
| Benchmarking | ⚠️ External (perf, hyperfine) | ✅ `fid bench` (`-n`, through C) |
<!-- /feature-table: c-devex -->

**Verdict:** Fides ships its tooling with the compiler (LSP, formatter,
linter, debugger, profiler, doc generator, package manager), where C relies
on external tools. There is no in-process hot reload: `fid watch` re-runs a
command when a file changes.

### Metaprogramming

| Feature | C | Fides |
|---------|---|---|
| Compile-time evaluation | ⚠️ `#define` macros (text substitution) | ✅ `comptime` — type-safe, reflection, code generation |
| Generic code | ⚠️ `_Generic` + macros (ugly) | ✅ Generics `<T>` + traits |
| Reflection | ❌ None | ✅ `comptime` reflection (field_names, field_types, etc.) |
| Code generation | ❌ Preprocessor hacks | ✅ `comptime gen { }` — parse string as Fides source, inject |
| Type-safe macros | ❌ None | ✅ `comptime fn` — compile-time functions with types |

**Verdict:** C's preprocessor is a text substitution engine that creates
bugs. Fides's comptime is a type-safe compile-time evaluation system with
reflection and code generation. Not even close.

### Concurrency

| Feature | C | Fides |
|---------|---|---|
| Threads | ✅ pthreads (manual but works) | ✅ `spawn` + `p_thread_spawn` (OS threads) |
| C11 threads | ✅ `thrd_create`, `mtx_t`, `cnd_t` | ⚠️ pthread mutex+condvar (C codegen) |
| Atomics | ✅ `stdatomic.h` | ❌ Not yet |
| Effect system | ❌ None | ✅ `!Spawn` effect tracking + enforcement |
| Async model | ❌ None (callbacks) | ✅ Executor runtime (`p_executor_*`), non-blocking poll |
| Data race detection | ❌ None | ⚠️ Unlocked writes to globals from spawned code, `@send` arguments; shared `Vec` handles and pointers are not checked |
| Message passing | ❌ Manual | ✅ Bounded MPSC channels (`p_chan_*`) |
| Mutex / locks | ✅ pthread_mutex | ⚠️ pthread mutex (C codegen) |
| Condition variables | ✅ pthread_cond | ⚠️ pthread condvar (C codegen) |
| Thread-local storage | ✅ `__thread` | ⚠️ `@thread_local var` (CN79): numbers and bools with a constant start, per OS thread; not in green tasks (reference §2.7, §10.6) |
| Select statement | ❌ None | ✅ `select { case ch => x => { } default => { } }` |

**Verdict:** C still wins on concurrency maturity (atomics, thread-local
storage, decades of pthreads usage). But Fides now has working threads,
channels, executor runtime, async IO, and `select` — the core concurrency
toolkit. Fides's effect system gives compile-time tracking that C lacks.
The gap is now about maturity (atomics, TLS) not existence.

### Ecosystem

<!-- feature-table: c-ecosystem -->
| Feature | C | Fides |
|---|---|---|
| Libraries | ✅ Everything (40+ years) | ⚠️ Large stdlib (counts.md), C FFI; few external packages |
| C interop | ✅ Native | ✅ `extern "C"` + `fid parse-header` |
| Package manager | ❌ None | ✅ `ark` (`fid ark`): ark.toml, ark.lock, path/git/index dependencies, `[features]`, workspaces |
| Community size | ✅ Massive | ❌ Just starting |
| Documentation | ✅ Vast | ✅ Reference, guides, book, course; `fid doc` for APIs |
| Migration path | N/A | ⚠️ C FFI, `fid parse-header`, `tools/c2fd.fd` (C to Fides, subset) |
<!-- /feature-table: c-ecosystem -->

**Verdict:** C wins on ecosystem — this is the biggest practical barrier
for Fides. But Fides's C interop + FFI generator means you can use existing C
libraries immediately. The migration path from C exists; the reverse
doesn't.

### Platform Support

<!-- feature-table: c-platform -->
| Feature | C | Fides |
|---|---|---|
| Linux | ✅ Full | ✅ Tier 1 (interpreter, C); native ELF x64/ARM64/RISC-V Tier 2 |
| Windows | ✅ Full (native) | ✅ Tier 1: native PE (`fid emit`), C, interpreter |
| macOS | ✅ Full (native) | ⚠️ Through C (Tier 2, macos.yml runs the suite); native Mach-O Tier 3 |
| WASM | ⚠️ Emscripten (external) | ⚠️ `fid wasm` (WASI preview 1, Tier 3) and `ccompile --target wasm32-wasi` (Tier 2) |
| GPU | ❌ CUDA/OpenCL (external) | ⚠️ `fid gpu` (SPIR-V, compiler/gpu.fd); not a platform tier |
| Bare metal | ✅ Yes (mature) | ⚠️ `fid emit --bare`/`--boot` (Multiboot, UEFI; Tier 3); bare-metal.yml boots the test_bare_* tests under QEMU |
| ARM64 | ✅ Full (cross-compile) | ✅ Native Linux ARM64 and C (`--target aarch64-linux`), Tier 2 |
| RISC-V | ✅ Full (cross-compile) | ⚠️ Native Linux RISC-V 64 and C (`--target riscv64-linux`), Tier 2; the full suite has not completed |
| Cross-compilation | ✅ Mature cross-toolchains | ✅ `--target`: native Linux x64/ARM64/RISC-V, Windows, Android, FreeBSD with no external tools; macOS, WASI and others through `zig cc` |
| DWARF debug info | ✅ Full | ✅ `fid emit -g`: DWARF (ELF, Mach-O, PE) and PDB |
| Mobile (iOS/Android) | ✅ NDK / toolchains | ⚠️ Android native (Tier 2), iOS device and simulator (Tier 3), `stdlib/android_ndk.fd` |
| Embedded (RTOS) | ✅ FreeRTOS, Zephyr, etc. | ⚠️ `--bare`, Cortex-M Thumb-2, `stdlib/rtos.fd`; no FreeRTOS/Zephyr integration |
| Dynamic loading | ✅ dlopen/dlsym | ✅ `p_dl_open`/`p_dl_sym`/`p_dl_call`, `stdlib/dynlib.fd` |
<!-- /feature-table: c-platform -->

**Verdict:** Fides matches C on platform coverage and exceeds it on WASM and
GPU (native backends vs external tools). Fides generates object files for all
3 major formats (ELF, PE, Mach-O) with zero external dependencies.

### Summary: Where Fides Beats C

| Dimension | Winner | Why |
|-----------|--------|-----|
| Memory safety | **Fides** | Compile-time, zero cost. C has nothing. |
| Security | **Fides** | Capabilities + sandbox + cap-aware linking. C has nothing. |
| Compilation speed | **Fides** | No external tools, integrated linker. |
| Developer velocity | **Fides** | Hot reload + persist + watch --diff + REPL. |
| Metaprogramming | **Fides** | Type-safe comptime vs text-substitution macros. |
| Binary size control | **Fides** | DCE + `--caps` stripping. C needs manual effort. |
| WASM/GPU | **Fides** | Native backends vs external tools. |
| Ecosystem | **C** | 40+ years of libraries. Fides is just starting. |
| Code quality | **C** | GCC/LLVM have 40+ years of optimization. Auto-vectorization, LTO, PGO. |
| Community | **C** | Massive vs just starting. |
| Concurrency | **Tie** | C has pthreads + atomics + TLS. Fides has threads + channels + select + executor + effect tracking. Both work. C has atomics/TLS, Fides has channels/select/effects. |
| Cross-compilation | **A** | Zero-tool cross-compilation to ARM64, RISC-V, and Windows. No cross-toolchain installation needed. |
| Debugging | **C** | Mature gdb/lldb ecosystem. Fides has `fid debug` and DWARF/PDB from `fid emit -g`, far less used. |
| C++ interop | **C** | Native. Fides is C-only. |
| Portability | **C** | Runs everywhere with a C compiler. Fides needs its own toolchain. |
| Inline assembly (multi-arch) | **C** | gcc/clang inline asm on all arches. Fides is x86 only. |

**Bottom line:** Fides is a safer, faster-to-compile, better DX C replacement
with compile-time security guarantees C cannot match. C's real advantages are
ecosystem (40+ years of libraries), optimizer maturity (40+ years of GCC/LLVM),
concurrency (pthreads/atomics work today), debugging (DWARF + gdb), and
portability (runs everywhere). Fides's advantages are structural (safety,
security, compilation speed); C's advantages are practical (maturity, breadth).

---

## Fides vs Rust — Detailed Head-to-Head

Rust is the most relevant modern comparison because both target safe
systems programming. Both have compile-time memory safety. The key
difference: *how* they achieve it and what it costs the developer.

### Memory Safety

| Feature | Rust | Fides |
|---------|------|---|
| Mechanism | Borrow checker (ownership + lifetimes) | Regions (lexical scopes) |
| Compile-time? | ✅ Yes | ✅ Yes |
| Runtime cost | ✅ Zero | ✅ Zero |
| Learning curve | ❌ Steep (lifetimes, Send/Sync, Pin) | ✅ Gentle (regions are just scopes) |
| False rejections | ❌ Common (borrow checker rejects valid patterns) | ⚠️ Some (`fid` has a borrow checker and a reference-escape check too) |
| Self-referential structs | ❌ Requires `Pin` + `unsafe` | ✅ Allowed (region-scoped) |
| Graph structures | ❌ Requires `Rc<RefCell>` or `unsafe` | ✅ Region-allocated, natural |
| Iterator invalidation | ❌ Prevented via borrow rules | ✅ Prevented via region escape detection |
| Use-after-free | ✅ Prevented | ✅ Prevented (region freed at scope end) |
| Double free | ✅ Prevented | ✅ Prevented (no manual free) |
| Memory leaks | ⚠️ Possible (`Rc` cycles, `mem::forget`) | ✅ Region cleanup is deterministic |

**Verdict:** Both achieve compile-time memory safety. Rust's borrow checker
is more precise (tracks individual borrows) but rejects valid patterns and
has a steep learning curve. Fides also has a borrow checker (simpler, because
references cannot be stored or returned) plus regions, which are scopes; both
reject some valid programs. Fides's safety is less proven: run-time bounds and
overflow checks, values the compiler cannot prove finished leak, and
`unsafe { }` raw pointers are unchecked. Rust wins on precision and maturity.

### Security

| Feature | Rust | Fides |
|---------|------|---|
| Capability system | ❌ None | ✅ Compile-time capabilities |
| `sandbox { }` revocation | ❌ Impossible | ⚠️ Compile-time for direct calls only |
| Capability-aware linking | ❌ None | ✅ `--caps` strips ungranted code |
| Effect system | ❌ None (no tracked effects) | ✅ `!IO`, `!Net`, `!Spawn`, `!{}` |
| Prove function is pure | ❌ No effect tracking | ✅ `!{}` annotation |
| Prove code can't do IO | ❌ Impossible | ⚠️ `sandbox { }` misses IO in called functions |
| `unsafe` escape hatch | ⚠️ Yes (bypasses safety) | ⚠️ Yes: `unsafe { }` for raw pointers and C calls (`fid audit` lists what a program reaches) |
| Memory safety bypass | ⚠️ `unsafe` blocks | ⚠️ `unsafe` blocks (raw pointer writes are unchecked) |

**Verdict:** Fides tracks effects and capabilities, which Rust does not.
Both have an `unsafe` escape hatch: in Fides, raw pointers and C calls need
`unsafe { }`, and `fid audit` lists the unsafe code a program can reach.
`sandbox { }` revokes capabilities for the calls written in the block, but
not yet for the functions they call (Nov 6), so it does not prove a block
can't do IO.

### Performance

| Feature | Rust | Fides |
|---------|------|---|
| Machine code quality | ✅ 9/10 (LLVM backend, 20+ years) | ⚠️ 7/10 (custom codegen, 23 opt passes, loop-vec + SLP, LTO) |
| Auto-vectorization | ✅ LLVM auto-vec (mature, variable trips) | ✅ Loop-vec + SLP (SSE2, constant trips only) |
| Link-time optimization | ✅ LTO | ✅ LTO (`--lto` flag) |
| Profile-guided optimization | ✅ PGO | ❌ Not yet |
| Register allocation | ✅ Graph coloring (LLVM) | ⚠️ Linear scan (known bug) |
| Zero-cost abstractions | ✅ Yes | ✅ Yes |
| Inline assembly | ✅ Yes (`asm!`, all arches) | ⚠️ Yes (`asm!`) — x86 only |
| Bare metal | ✅ Yes (`no_std`) | ⚠️ `fid emit --bare` since Nov 6 (Multiboot flat binary, COM1; bare-metal.yml boots the test_bare_* tests under QEMU, green Nov 20) |
| SIMD | ✅ Yes (std::simd, auto-vec) | ✅ Yes (stdlib `simd.fd` + auto-vec) |
| Compilation speed | ❌ Slow on large projects | ⚠️ Sub-second for small programs; 57 s for `fid`'s own ~361K lines with an -O2 `fid` (Nov 21) |
| Binary size | ⚠️ Moderate (monomorphization bloat) | ✅ Small (DCE + `--caps` stripping) |
| Escape analysis | ✅ LLVM | ❌ Not yet |
| Tail call optimization | ✅ LLVM | ✅ TCO (enabled by default) |

**Verdict:** Rust wins on code quality today (LLVM is mature): fib(40) runs
in 0.53 s against 1.34 s for native Fides (Nov 2). Compile speed is meant to
be Fides's advantage, but it is not yet measured against Rust on the same
program (competitive roadmap BM6).

### Developer Experience

<!-- feature-table: rust-devex -->
| Feature | Rust | Fides |
|---|---|---|
| Hot reload | ❌ None (full recompile) | ❌ No in-process reload; `fid watch <file> [cmd]` re-runs a command when the file changes (no test yet) |
| Persist state across reloads | ❌ None | ❌ `persist val` is accepted (test_persist) but nothing reloads code in a running process |
| See optimizer changes | ❌ None (LLVM black box) | ✅ `fid explain` (checks removed and kept, and why), `fid explain --alloc` |
| REPL | ❌ None (evcxr is external) | ✅ `fid repl` (multi-line input, `:inspect`, `:ast`) |
| Error messages | ✅ Excellent (detailed, helpful, with suggestions) | ✅ Error codes, source context and a Fix line on every message; `fid explain-error` |
| Borrow checker fights | ❌ Daily reality | ✅ Simpler borrow checker: no lifetime annotations, references cannot be stored |
| Async complexity | ❌ "Suffering" (their word) | ⚠️ `async fn` returns `Future<T>` and runs as a green task; effect handlers (`handle`/`resume`) |
| Compile times | ❌ Slow on large projects | ⚠️ Sub-second for small programs; `fid dump-c compiler/main.fd` in 44 s (Nov 27, selfhost.md) |
| Incremental compilation | ⚠️ Partial (still slow) | ⚠️ Function cache (`.fidcache`) reuses unchanged functions; `fid serve` keeps modules |
| IDE: diagnostics | ✅ rust-analyzer | ✅ `fid lsp` |
| IDE: completion | ✅ rust-analyzer | ✅ `fid lsp` (keywords, symbols, fields) |
| IDE: goto-def | ✅ rust-analyzer | ✅ `fid lsp` |
| IDE: hover | ✅ rust-analyzer | ✅ `fid lsp` (signatures, the inferred type of a local) |
| IDE: rename | ✅ rust-analyzer | ✅ `fid lsp` (`textDocument/rename`, references) |
| IDE: code actions | ✅ rust-analyzer | ⚠️ `fid lsp` (`textDocument/codeAction`: the fixes `fid fix` applies) |
| Package manager | ✅ cargo (gold standard) | ✅ `ark` (`fid ark`): ark.toml, ark.lock, path/git/index dependencies, `[features]`, workspaces |
| Formatter | ✅ rustfmt | ✅ `fid fmt` (`--check`, `-w`) |
| Linter | ✅ clippy | ✅ `fid lint`: unused functions/imports/parameters, `unwrap()` outside tests, style; `--perf` for quadratic patterns in loops |
| Debugger | ✅ gdb/lldb (DWARF) | ✅ `fid debug` (breakpoints and conditions, step/next/finish, watch, backtrace, locals; runs the program in the interpreter); `fid emit -g` writes DWARF / PDB for gdb, lldb and Windows debuggers |
| Profiler | ✅ perf/flamegraph | ⚠️ `fid profile` (per-function time; `--pid` samples a running program); `fid run --profile` feeds PGO |
| Doc generator | ✅ rustdoc (docs.rs) | ✅ `fid doc` / scribe (HTML or Markdown from `///` comments); `fid doctest` runs their examples |
| Test framework | ✅ `#[test]` (mature, fixtures, parametrize) | ✅ `fid test`: `test_*` and `@test` functions, `@should_panic`, `@ignore`; table tests and mocks in `stdlib/test.fd` |
| Fuzzing | ✅ cargo-fuzz | ✅ `fid fuzz` on `fn fuzz_*(Vec<u8>)`; coverage-guided mutation and crash minimization (`stdlib/fuzz.fd`); `fid reduce` shrinks a failing program |
| Stack traces | ✅ Full backtrace | ✅ Panic traces from the machine stack (run, C, native) |
| Benchmarking | ✅ criterion | ✅ `fid bench` (`-n`, through C) |
<!-- /feature-table: rust-devex -->

**Verdict:** Fides has the same kinds of tools (package manager, LSP,
formatter, linter, debugger, profiler, doc generator, fuzzer), built into
`fid`. Rust wins on their maturity and on how many people use them
(cargo, rust-analyzer). Fides has no in-process hot reload.

### Metaprogramming

| Feature | Rust | Fides |
|---------|------|---|
| Compile-time evaluation | ⚠️ `const fn` (limited but stable) | ✅ `comptime` (full evaluation) |
| Macros | ⚠️ Two systems (declarative + proc) | ✅ `comptime gen { }` (one system) |
| Reflection | ❌ None (no reflection in safe Rust) | ✅ `comptime` reflection |
| Code generation | ⚠️ Proc macros (external crate, complex) | ✅ `comptime gen { }` (built-in) |
| Type-safe macros | ⚠️ Proc macros are not type-checked | ✅ `comptime fn` is type-safe |
| Derive macros | ✅ `#[derive(Debug, Clone, Serialize)]` (powerful) | ✅ `@derive(Debug, Clone, Serialize, Deserialize)` |
| Build scripts | ⚠️ `build.rs` (separate file) | ✅ `comptime` (inline, same file) |
| Serde (serialization) | ✅ `#[derive(Serialize, Deserialize)]` | ✅ `@derive(Serialize, Deserialize)` → JSON |
| Proc macro ecosystem | ✅ Large (syn, quote, proc-macro2) | ❌ N/A (comptime is the only system) |

**Verdict:** Fides's comptime is simpler and more powerful than Rust's macro
system. One unified system vs two. Type-safe vs not. Built-in vs external
crate. Rust's proc macros are powerful but notoriously hard to write and
debug. Fides's comptime is just Fides code running at compile time.

### Concurrency

| Feature | Rust | Fides |
|---------|------|---|
| Threading | ✅ `std::thread` (safe via Send/Sync) | ✅ `spawn` + `p_thread_spawn` (OS threads) |
| Data race prevention | ✅ Compile-time (Send/Sync) — proven at scale | ⚠️ Partial: unlocked global writes from spawned code and non-`@send` arguments are rejected |
| Async model | ❌ async/await (function coloring, but works) | ✅ Executor runtime + non-blocking poll |
| Function coloring | ❌ `async fn` vs `fn` | ✅ No coloring (effect handlers) |
| `Send`/`Sync` complexity | ❌ Major pain point | ✅ Not needed (effect system) |
| `Pin` safety | ❌ Required for self-referential futures | ✅ Not needed |
| Tokio ecosystem | ✅ Mature (but complex) | ⚠️ Basic executor (`p_executor_*`) |
| Effect-based concurrency | ❌ No | ✅ `!Spawn` effect tracking + enforcement |
| Atomics | ✅ `std::sync::atomic` | ❌ Not yet |
| Mutex / RwLock | ✅ `std::sync` | ⚠️ pthread mutex (C codegen) |
| Channels | ✅ `std::sync::mpsc` | ✅ Bounded MPSC (`p_chan_*`) |
| Parallel iterators | ✅ rayon | ⚠️ `stdlib/parallel.fd` (basic) |
| Async I/O | ✅ tokio::fs, tokio::net | ✅ `p_net_*`, `p_fs_read_async` |
| Thread-safe ref counting | ✅ `Arc<T>` | ❌ Not yet |
| Select statement | ❌ None | ✅ `select { case ch => x => { } }` |

**Verdict:** Rust still wins on concurrency maturity — Send/Sync data race
prevention is proven at scale, Tokio is a mature ecosystem, atomics and
Arc<T> work. But Fides now has working concurrency: OS threads, bounded
MPSC channels, executor runtime, async IO, and `select`. The gap is now
about safety (Send/Sync) and ecosystem depth (Tokio vs basic executor),
not about existence. Fides's effect-based approach avoids function coloring
and Pin complexity — a genuine ergonomic advantage.

### Ecosystem

<!-- feature-table: rust-ecosystem -->
| Feature | Rust | Fides |
|---|---|---|
| Libraries | ✅ crates.io (100k+ crates) | ⚠️ Large stdlib (counts.md), C FFI; few external packages |
| Package manager | ✅ cargo (gold standard) | ✅ `ark` (`fid ark`): ark.toml, ark.lock, path/git/index dependencies, `[features]`, workspaces |
| Documentation | ✅ docs.rs (auto-generated, hosted) | ✅ Reference, guides, book, course; `fid doc` for APIs |
| Community | ✅ Large, active, welcoming (90k+ stars) | ❌ Just starting |
| C interop | ✅ FFI (works but verbose) | ✅ `extern "C"` + `fid parse-header` |
| C++ interop | ✅ `extern "C++"` (cxx crate) | ❌ C only |
| Migration from C | ❌ Requires full rewrite | ⚠️ C FFI, `fid parse-header`, `tools/c2fd.fd` (C to Fides, subset) |
| Corporate backing | ✅ Mozilla, AWS, Google, Microsoft | ❌ Independent |
| Production users | ✅ AWS, Cloudflare, Discord, Firefox | ❌ None known |
| Serialization | ✅ serde (gold standard) | ✅ `@derive(Serialize, Deserialize)` (JSON) |
| Web framework | ✅ actix, axum, rocket | ⚠️ `stdlib/http.fd`, `router.fd`, `middleware.fd`, `template.fd` |
| Database ORM | ✅ diesel, sqlx | ⚠️ `stdlib/db.fd` (one `Database` interface), `sql_builder.fd`, `migrate.fd`; typed SQL strings; no ORM |
| HTTP client | ✅ reqwest | ✅ `stdlib/http_client.fd`, `https.fd`, HTTP/2 and HTTP/3 |
| TLS/SSL | ✅ rustls | ✅ TLS 1.3 in Fides (`stdlib/tls13.fd`), DTLS, QUIC |
| Crypto | ✅ ring, rustls | ✅ SHA-2, BLAKE3, AES-GCM, ChaCha20-Poly1305, Ed25519, X25519, RSA, ECDSA, post-quantum (`stdlib/pqc.fd`) |
| Async runtime | ✅ Tokio (mature) | ✅ `async fn` green tasks and an executor (`p_executor_*`, `stdlib/async.fd`) |
| GUI toolkit | ✅ egui, iced, tauri | ⚠️ Immediate-mode `stdlib/ui.fd`, `webview.fd` |
| Game engine | ✅ bevy | ⚠️ Game stdlib (ecs, physics3d, tilemap, sprite, audio, input) |
<!-- /feature-table: rust-ecosystem -->

**Verdict:** Rust wins decisively on ecosystem. This is Fides's biggest
barrier. cargo + crates.io + docs.rs is a mature, integrated experience.
Fides has the foundation (C interop, FFI generator, the ark package
manager and its git index) but few external packages and no community yet.

### Platform Support

<!-- feature-table: rust-platform -->
| Feature | Rust | Fides |
|---|---|---|
| Linux | ✅ Full | ✅ Tier 1 (interpreter, C); native ELF x64/ARM64/RISC-V Tier 2 |
| Windows | ✅ Full (native) | ✅ Tier 1: native PE (`fid emit`), C, interpreter |
| macOS | ✅ Full (native) | ⚠️ Through C (Tier 2, macos.yml runs the suite); native Mach-O Tier 3 |
| WASM | ✅ Full (wasm32 target, WASI) | ⚠️ `fid wasm` (WASI preview 1, Tier 3) and `ccompile --target wasm32-wasi` (Tier 2) |
| GPU | ❌ No native GPU backend | ⚠️ `fid gpu` (SPIR-V, compiler/gpu.fd); not a platform tier |
| Bare metal | ✅ `no_std` (mature) | ⚠️ `fid emit --bare`/`--boot` (Multiboot, UEFI; Tier 3); bare-metal.yml boots the test_bare_* tests under QEMU |
| ARM64 | ✅ Full (cross-compile) | ✅ Native Linux ARM64 and C (`--target aarch64-linux`), Tier 2 |
| RISC-V | ✅ Full (cross-compile) | ⚠️ Native Linux RISC-V 64 and C (`--target riscv64-linux`), Tier 2; the full suite has not completed |
| Cross-compilation | ✅ Excellent (`cargo build --target`) | ✅ `--target`: native Linux x64/ARM64/RISC-V, Windows, Android, FreeBSD with no external tools; macOS, WASI and others through `zig cc` |
| Mobile (iOS/Android) | ✅ cargo + targets | ⚠️ Android native (Tier 2), iOS device and simulator (Tier 3), `stdlib/android_ndk.fd` |
| Embedded (RTOS) | ✅ no_std + embedded HAL | ⚠️ `--bare`, Cortex-M Thumb-2, `stdlib/rtos.fd`; no FreeRTOS/Zephyr integration |
| DWARF debug info | ✅ Full | ✅ `fid emit -g`: DWARF (ELF, Mach-O, PE) and PDB |
| Dynamic loading | ✅ libloading crate | ✅ `p_dl_open`/`p_dl_sym`/`p_dl_call`, `stdlib/dynlib.fd` |
<!-- /feature-table: rust-platform -->

**Verdict:** Rust wins on cross-compilation and platform maturity. Fides wins
on GPU (native SPIR-V vs nothing) and matches on everything else. Fides's
multi-target codegen works but lacks Rust's polished cross-compilation
tooling.

### Summary: Where Fides Beats Rust

| Dimension | Winner | Why |
|-----------|--------|-----|
| Compilation speed | Not measured | Goal, not result: no same-program comparison yet (BM6). |
| Developer velocity | **Fides** (claimed) | Recompile-on-save + persist + watch --diff + a simpler borrow checker. |
| Security model | **Fides** | Capabilities + sandbox + cap-aware linking. Rust has nothing. |
| Effect system | **Fides** | `!IO`, `!Net`, `!Spawn` tracking. Rust has no effects. |
| Metaprogramming | **Fides** | One unified comptime vs two macro systems. Simpler, type-safe. |
| Async model | **Fides** | Effect handlers + executor (no coloring). Rust async is "suffering". |
| Learning curve | **Fides** | Regions are scopes. Borrow checker takes months. |
| GPU support | **Fides** | Native SPIR-V backend. Rust has no GPU backend. |
| Binary size control | **Fides** | DCE + `--caps` stripping. Rust has monomorphization bloat. |
| Code quality | **Rust** | LLVM 20+ years. Auto-vectorization (variable trips), LTO, PGO, graph-coloring regalloc. Fides has auto-vec (constant trips only). |
| Data race prevention | **Rust** | Send/Sync is proven and compile-time. Fides checks globals and spawned arguments only. |
| Concurrency maturity | **Rust** | std::thread + Send/Sync + Tokio + atomics + Arc. Fides has threads + channels + select + executor but no data race prevention. |
| Ecosystem | **Rust** | cargo + crates.io (100k+) + docs.rs. Fides is just starting. |
| IDE support | **Rust** | rust-analyzer: completion, hover, goto-def, rename, refactor. Fides LSP has completion/hover/goto-def but no rename/code actions. |
| Tooling | **Rust** | cargo + rustfmt + clippy + rustdoc + cargo-fuzz + criterion, mature and widely used. Fides has ark, fmt, lint, debug, profile, doc, fuzz and bench, all young. |
| Corporate backing | **Rust** | Mozilla, AWS, Google, Microsoft. Fides is independent. |
| Community | **Rust** | Large, active, 90k+ GitHub stars. Fides is just starting. |
| Standard library | **Rust** | Vast (collections, net, io, sync, fs, process, etc.). Fides has 403 modules. |
| Error messages | **Rust** | Gold standard — detailed, helpful, with suggestions. Fides has structured errors with codes + suggestions. |
| Debugging | **Rust** | Mature DWARF, gdb/lldb, backtraces. Fides has `fid debug`, panic traces and DWARF/PDB from `fid emit -g`, far less used. |
| Cross-compilation | **Tie** | Rust has `cargo build --target`. Fides has zero-tool `--target arm64-linux|riscv64-linux|x86-64-windows`. Both work well. |
| Serialization | **Tie** | Rust has serde (gold standard). Fides has `@derive(Serialize/Deserialize)` → JSON. |

**Bottom line:** Fides beats Rust on compilation speed (10-100x), developer
velocity (hot reload), security (capabilities + sandbox), and metaprogramming
simplification. Rust beats Fides on practically everything else: ecosystem
maturity, code quality (LLVM), concurrency (Send/Sync + Tokio), tooling
(cargo + rust-analyzer + clippy + rustfmt), standard library depth, error
messages, debugging, and community. Fides's advantage is that Rust's pain
points (compile times, borrow checker, async complexity) are *structural* —
they won't get better. Fides's gaps (ecosystem, code quality, concurrency,
tooling) are *incremental* — they improve with time and contributors. But
"incremental" still means years of work.

---

## Fides vs Zig — Detailed Head-to-Head

Zig is the closest philosophical comparison: both are C replacements,
both have comptime, both target systems programming, both have explicit
allocation. The key difference: Fides has memory safety and capabilities;
Zig has neither.

### Memory Safety

| Feature | Zig | Fides |
|---------|-----|---|
| Mechanism | None (manual, like C) | Regions (compile-time) |
| Buffer overflow | ❌ Runtime panic (debug mode) | ✅ Compile-time + runtime (debug) |
| Use-after-free | ❌ None | ✅ Compile-time (region escape detection) |
| Dangling pointer | ❌ None | ✅ Compile-time (region freed at scope end) |
| Double free | ❌ Manual (can happen) | ✅ Impossible (no manual free) |
| Memory leaks | ❌ Manual (can happen) | ✅ Region cleanup is deterministic |
| Integer overflow | ⚠️ Runtime panic (debug) | ✅ Runtime panic (debug), wrap (release) |
| Bounds checking | ⚠️ Runtime (debug mode) | ✅ Runtime (debug) + compile-time (constants) |
| Allocator model | ✅ Explicit allocators (excellent) | ✅ Regions (similar, but compile-time checked) |
| `defer` cleanup | ✅ Yes | ✅ Yes |

**Verdict:** This is Fides's biggest win over Zig. Zig has *no memory safety* —
it relies on programmer discipline, exactly like C. Fides has compile-time
region-based safety with zero runtime cost. Zig's explicit allocators are
excellent design, but they don't prevent use-after-free or dangling
pointers. Fides's regions do.

### Security

| Feature | Zig | Fides |
|---------|-----|---|
| Capability system | ❌ None | ✅ Compile-time capabilities |
| `sandbox { }` revocation | ❌ Impossible | ⚠️ Compile-time for direct calls only |
| Capability-aware linking | ❌ None | ✅ `--caps` strips ungranted code |
| Effect system | ❌ None | ✅ `!IO`, `!Net`, `!Spawn`, `!{}` |
| Prove function is pure | ❌ Impossible | ✅ `!{}` annotation |
| Prove code can't do IO | ❌ Impossible | ⚠️ `sandbox { }` misses IO in called functions |
| Memory safety | ❌ None | ✅ Compile-time, zero cost |
| Compile-time memory budget | ❌ None (runtime panic only) | ⚠️ `region r with budget(N)` counts declared locals only |

**Verdict:** Fides has a complete security model. Zig has none. Zig is a
better C — fast, explicit, no safety. Fides is a safe C — fast, explicit,
*with* safety and security. If you want C without the bugs, Fides is the
answer, not Zig.

### Performance

| Feature | Zig | Fides |
|---------|-----|---|
| Machine code quality | ✅ 9/10 (LLVM backend) | ⚠️ 7/10 (custom codegen, 23 opt passes, loop-vec + SLP, LTO) |
| Auto-vectorization | ✅ LLVM auto-vec (mature) | ✅ Loop-vec + SLP (SSE2, constant trips only) |
| Link-time optimization | ✅ LTO | ✅ LTO (`--lto` flag) |
| Profile-guided optimization | ✅ PGO | ❌ Not yet |
| Register allocation | ✅ LLVM (graph coloring) | ⚠️ Linear scan (known bug) |
| Zero-cost abstractions | ✅ Yes | ✅ Yes |
| Inline assembly | ✅ Yes (all arches) | ⚠️ Yes — x86 only |
| Bare metal | ✅ Yes (excellent) | ✅ Yes |
| SIMD | ✅ Yes (@Vector, auto-vec) | ✅ Yes (stdlib `simd.fd` + auto-vec) |
| Compilation speed | ✅ 7/10 (fast, but LLVM link) | ✅ 10/10 (no LLVM at all) |
| Binary size | ✅ Small (good DCE) | ✅ Small (DCE + `--caps`) |
| Comptime specialization | ✅ Yes (powerful) | ✅ Yes (powerful) |
| Cross-compilation | ✅ Excellent (built-in) | ✅ Zero-tool cross-compile |

**Verdict:** Zig wins on code quality (LLVM) and cross-compilation
(built-in, excellent). Fides wins on compilation speed (no LLVM dependency).
Both are fast — this is close. Zig's LLVM backend gives it an edge on
optimization quality today.

### Developer Experience

<!-- feature-table: zig-devex -->
| Feature | Zig | Fides |
|---|---|---|
| Hot reload | ⚠️ Partial (Zap, not native) | ❌ No in-process reload; `fid watch <file> [cmd]` re-runs a command when the file changes (no test yet) |
| Persist state across reloads | ❌ None | ❌ `persist val` is accepted (test_persist) but nothing reloads code in a running process |
| See optimizer changes | ❌ None (LLVM black box) | ✅ `fid explain` (checks removed and kept, and why), `fid explain --alloc` |
| REPL | ❌ None | ✅ `fid repl` (multi-line input, `:inspect`, `:ast`) |
| Error messages | ✅ Excellent (detailed, helpful) | ✅ Error codes, source context and a Fix line on every message; `fid explain-error` |
| Memory safety debugging | ❌ Valgrind (external, slow) | ✅ `fid run --leaks`, `--checked-alloc` (guard pages, freed pages inaccessible); bounds and overflow checks |
| Build system | ✅ Built-in (`build.zig` — excellent) | ✅ `ark build`, `ark test` (ark.toml) |
| Package manager | ⚠️ Zon (immature but exists) | ✅ `ark` (`fid ark`): ark.toml, ark.lock, path/git/index dependencies, `[features]`, workspaces |
| Cross-compilation | ✅ One command (`-Dtarget=`) | ✅ `--target`: native Linux x64/ARM64/RISC-V, Windows, Android, FreeBSD with no external tools; macOS, WASI and others through `zig cc` |
| Formatter | ✅ `zig fmt` | ✅ `fid fmt` (`--check`, `-w`) |
| Debugger | ✅ lldb (DWARF) | ✅ `fid debug` (breakpoints and conditions, step/next/finish, watch, backtrace, locals; runs the program in the interpreter); `fid emit -g` writes DWARF / PDB for gdb, lldb and Windows debuggers |
| Stack traces | ✅ Stack trace on panic | ✅ Panic traces from the machine stack (run, C, native) |
| LSP | ✅ zls (community) | ✅ `fid lsp` (diagnostics, completion, hover, goto-def, rename, references, formatting, signature help, code actions) |
| Linter | ❌ None | ✅ `fid lint`: unused functions/imports/parameters, `unwrap()` outside tests, style; `--perf` for quadratic patterns in loops |
| Benchmarking | ⚠️ Basic | ✅ `fid bench` (`-n`, through C) |
| Documentation | ✅ autodoc | ✅ Reference, guides, book, course; `fid doc` for APIs |
<!-- /feature-table: zig-devex -->

**Verdict:** Mixed. Zig wins on build system (Zig's build system is
excellent) and cross-compilation. Fides wins on hot reload, persist, and
watch --diff. Both are fast to compile. Fides's debug-mode safety checks
are a big DX win that Zig lacks entirely.

### Metaprogramming

| Feature | Zig | Fides |
|---------|-----|---|
| Compile-time evaluation | ✅ `comptime` (excellent) | ✅ `comptime` (excellent) |
| Type-safe at declaration | ⚠️ No (types inferred at use) | ✅ Yes (types checked at declaration) |
| Reflection | ⚠️ Limited (@typeInfo) | ✅ Full (field_names, field_types, etc.) |
| Code generation | ✅ Inline assembly + comptime | ✅ `comptime gen { }` (parse + inject) |
| Generic types | ✅ `comptime` parameters | ✅ Generics `<T>` + traits |
| Build scripts | ✅ `build.zig` (Zig code) | ✅ `comptime` (inline, same file) |
| Unified system | ✅ One system (comptime) | ✅ One system (comptime) |

**Verdict:** Close. Both have unified comptime systems — this is a shared
advantage over Rust and C. Zig's comptime is more mature (longer in
development). Fides's comptime has better reflection and type-safety at
declaration. Both are excellent; this is roughly a tie.

### Concurrency

| Feature | Zig | Fides |
|---------|-----|---|
| Threading | ✅ `std.Thread` (works) | ✅ `spawn` + `p_thread_spawn` (OS threads) |
| Atomics | ✅ `@atomicLoad`, `@atomicStore`, `@atomicRmw` | ✅ `p_atomic_load/store/add/cas` builtins |
| Data race prevention | ❌ None | ⚠️ Unlocked writes to globals from spawned code, `@send` arguments; shared `Vec` handles and pointers are not checked |
| Async model | ⚠️ Basic (no async/await) | ✅ Executor runtime + non-blocking poll |
| Effect system | ❌ None | ✅ `!Spawn` effect tracking + enforcement |
| Message passing | ❌ None | ✅ Bounded MPSC channels (`p_chan_*`) |
| Mutex | ✅ `std.Thread.Mutex` | ⚠️ pthread mutex (C codegen) |
| Condition variables | ✅ `std.Thread.Condition` | ⚠️ pthread condvar (C codegen) |
| Select statement | ❌ None | ✅ `select { case ch => x => { } }` |

**Verdict:** Mixed. Zig wins on atomics and build system. Fides wins on
channels, executor runtime, select, and effect tracking. Both have working
threads. Neither has data race prevention. Fides's channel + select model
is closer to Go's concurrency; Zig's is closer to C's pthreads. Fides's
effect system gives compile-time tracking that Zig lacks.

### Ecosystem

<!-- feature-table: zig-ecosystem -->
| Feature | Zig | Fides |
|---|---|---|
| Libraries | ⚠️ Small but growing | ⚠️ Large stdlib (counts.md), C FFI; few external packages |
| Package manager | ⚠️ Zon (immature but exists) | ✅ `ark` (`fid ark`): ark.toml, ark.lock, path/git/index dependencies, `[features]`, workspaces |
| Documentation | ⚠️ Growing (autodoc) | ✅ Reference, guides, book, course; `fid doc` for APIs |
| Community | ✅ Active, passionate (30k+ stars) | ❌ Just starting |
| C interop | ✅ Excellent (best in class) | ✅ `extern "C"` + `fid parse-header` |
| C translation | ✅ `zig translate-c` | ⚠️ `tools/c2fd.fd` translates C to Fides (subset) |
| Corporate backing | ⚠️ Zig Foundation | ❌ Independent |
| Production users | ⚠️ Bun, Uber (growing) | ❌ None known |
| Build system | ✅ `build.zig` (excellent) | ✅ `ark build`, `ark test` (ark.toml) |
| Cross-compilation | ✅ Built-in, excellent | ✅ `--target`: native Linux x64/ARM64/RISC-V, Windows, Android, FreeBSD with no external tools; macOS, WASI and others through `zig cc` |
<!-- /feature-table: zig-ecosystem -->

**Verdict:** Zig wins on ecosystem maturity — it's been around longer,
has a package manager, and has excellent C interop (translate-c is
best-in-class). Fides's C interop is good but not at Zig's level yet. Both
are small ecosystems; both need to grow.

### Platform Support

<!-- feature-table: zig-platform -->
| Feature | Zig | Fides |
|---|---|---|
| Linux | ✅ Full | ✅ Tier 1 (interpreter, C); native ELF x64/ARM64/RISC-V Tier 2 |
| Windows | ✅ Full (native) | ✅ Tier 1: native PE (`fid emit`), C, interpreter |
| macOS | ✅ Full (native) | ⚠️ Through C (Tier 2, macos.yml runs the suite); native Mach-O Tier 3 |
| WASM | ✅ Full (wasm32 target, WASI) | ⚠️ `fid wasm` (WASI preview 1, Tier 3) and `ccompile --target wasm32-wasi` (Tier 2) |
| GPU | ❌ No native GPU backend | ⚠️ `fid gpu` (SPIR-V, compiler/gpu.fd); not a platform tier |
| Bare metal | ✅ Excellent (mature) | ⚠️ `fid emit --bare`/`--boot` (Multiboot, UEFI; Tier 3); bare-metal.yml boots the test_bare_* tests under QEMU |
| ARM64 | ✅ Full (cross-compile) | ✅ Native Linux ARM64 and C (`--target aarch64-linux`), Tier 2 |
| RISC-V | ✅ Full (cross-compile) | ⚠️ Native Linux RISC-V 64 and C (`--target riscv64-linux`), Tier 2; the full suite has not completed |
| Cross-compilation | ✅ Excellent (built-in, one command) | ✅ `--target`: native Linux x64/ARM64/RISC-V, Windows, Android, FreeBSD with no external tools; macOS, WASI and others through `zig cc` |
| DWARF debug info | ✅ Full | ✅ `fid emit -g`: DWARF (ELF, Mach-O, PE) and PDB |
| C translation | ✅ `zig translate-c` | ⚠️ `tools/c2fd.fd` translates C to Fides (subset) |
<!-- /feature-table: zig-platform -->

**Verdict:** Zig wins on cross-compilation (best-in-class, built-in).
Fides wins on GPU (native SPIR-V). Both cover the same platforms. Zig's
cross-compilation is a real advantage — `zig build -Dtarget=aarch64-linux`
just works. Fides requires per-target codegen invocation.

### Summary: Where Fides Beats Zig

| Dimension | Winner | Why |
|-----------|--------|-----|
| Memory safety | **Fides** | Run-time bounds and overflow checks; compile-time borrow and reference-escape checks; no GC, values the compiler cannot prove finished leak. Zig has nothing comparable. |
| Security | **Fides** | Capabilities + sandbox + cap-aware linking. Zig has nothing. |
| Effect system | **Fides** | `!IO`, `!Net`, `!Spawn` tracking. Zig has no effects. |
| Compile-time memory budget | **Neither** | Fides's `region r with budget(N)` counts declared locals only; heap growth is not counted. |
| Hot reload | **Neither** | `fidesc watch` recompiles and restarts (keeps `persist`); no in-process swap. Zig has partial (Zap). |
| Developer velocity | **Fides** | Hot reload + persist + watch --diff + safety checks. |
| GPU support | **Fides** | Native SPIR-V. Zig has no GPU backend. |
| Code quality | **Zig** | LLVM backend. Auto-vectorization (variable trips), LTO, PGO. Fides has auto-vec (constant trips only). |
| Cross-compilation | **Tie** | Zig has `zig build -Dtarget=`. Fides has zero-tool `--target arm64-linux|riscv64-linux|x86-64-windows`. Both work well. |
| Build system | **Zig** | `build.zig` is excellent. Fides has no build system. |
| C interop | **Zig** | `translate-c` is best-in-class. Fides is good but not there. |
| Ecosystem | **Zig** | Longer development, package manager (immature but exists), community. |
| Comptime maturity | **Zig** | Longer in development, more battle-tested. |
| Concurrency | **Tie** | Zig has atomics + TLS. Fides has channels + select + executor + effect tracking. Both have threads. Neither has data race prevention. |
| Debugging | **Zig** | Mature DWARF and lldb use. Fides has `fid debug`, panic traces and DWARF/PDB from `fid emit -g`, far less used. |
| Error messages | **Tie** | Both have excellent error messages. Fides has error codes + source context + suggestions. |
| Community | **Zig** | 30k+ GitHub stars, passionate community. Fides is just starting. |
| Corporate backing | **Zig** | Zig Foundation. Fides is independent. |

**Bottom line:** Fides's advantage over Zig is *safety and security*. Zig is a
better C — fast, explicit, comptime — but it's still C: no memory safety,
no security model, no effect tracking. Fides is a safe C with the same
performance and comptime story, plus compile-time security guarantees
Zig cannot match. Zig's advantages over Fides are practical: better
cross-compilation, better C interop, working concurrency, DWARF debugging,
more mature ecosystem, and LLVM code quality. Fides's advantages are
structural: safety and security that Zig fundamentally lacks.

---

## Fides vs Go — Detailed Head-to-Head

Go is the most popular modern systems language for servers and cloud
infrastructure. Both Fides and Go target systems programming, but Go has
a runtime and GC while Fides is bare-metal with manual region management.

### Where Go Beats Fides

| Feature | Go | Fides |
|---------|-----|-------|
| Concurrency | ✅ Goroutines + channels (excellent, battle-tested) | ✅ Threads + channels + select + executor |
| Standard library | ✅ Vast (net, http, json, crypto, sql, encoding, etc.) | ⚠️ 403 modules, broad but young |
| Tooling | ✅ go fmt + go vet + gopls + pprof + delve | ⚠️ fmt + lint + LSP + bench + `fid debug` + `fid profile` (young, little used) |
| Cross-compilation | ✅ `GOOS=x GOARCH=y go build` | ✅ Zero-tool (`--target`) |
| Build speed | ✅ Fast (compiled language) | ✅ Faster (no runtime, no LLVM) |
| Community | ✅ Huge (Google-backed, 120k+ GitHub stars) | ❌ Just starting |
| Production usage | ✅ Google, Uber, Twitch, Docker, Kubernetes | ❌ None known |
| Documentation | ✅ pkg.go.dev (auto-generated) | ❌ No doc generator |
| Testing | ✅ `testing` package (mature, builtin benchmarks) | ⚠️ `fidesc test` (basic, file-based) |
| Error handling | ✅ `error` interface (simple, explicit) | ✅ `Result<T, E>` + `?` + `try {}` (type-safe) |
| HTTP server | ✅ `net/http` (production-grade) | ⚠️ Basic (stdlib/http.fd) |
| JSON | ✅ `encoding/json` (reflection-based, mature) | ✅ `@derive(Serialize/Deserialize)` (stdlib/json.fd) |
| Database | ✅ `database/sql` (driver interface) | ⚠️ Basic (stdlib/db.fd) |
| Crypto/TLS | ✅ `crypto/tls` (production-grade) | ❌ Not yet |
| Goroutines | ✅ Lightweight, millions possible | ❌ OS threads only (green threads planned) |
| Channels | ✅ Built-in, type-safe | ✅ Bounded MPSC (`p_chan_*`) |
| Select | ✅ Built-in | ✅ `select { case ... }` |
| Race detector | ✅ Built-in (`go test -race`) | ❌ Not yet |
| Backwards compat | ✅ Go 1.x promise (no breaking changes) | ❌ No stability promise yet |
| Module system | ✅ Go modules (versioned, reproducible) | ⚠️ Package manager (ark) — path/git deps done, registry pending |

### Where Fides Beats Go

| Feature | Fides | Go |
|---------|-------|-----|
| Memory safety | ✅ Compile-time borrow and escape checks, no GC (leaks what it cannot prove finished) | ❌ GC (runtime, stop-the-world pauses) |
| No GC pauses | ✅ No runtime, no GC | ❌ GC pauses (even if short) |
| Deterministic cleanup | ✅ Region-based, `defer` | ❌ GC is non-deterministic |
| Zero runtime overhead | ✅ No runtime at all | ❌ Goroutine scheduler, GC, stack growth |
| Binary size | ✅ Tiny (no runtime, DCE, `--caps`) | ❌ Includes runtime (~2MB minimum) |
| Capability security | ✅ Compile-time capabilities + sandbox | ❌ None |
| Effect system | ✅ `!IO`, `!Net`, `!Spawn` | ❌ None |
| Metaprogramming | ✅ comptime (type-safe, reflection) | ❌ No metaprogramming (generics only) |
| Hot reload | ✅ Native JIT + persist | ❌ None (full rebuild) |
| Bare metal | ✅ `--bare` mode | ❌ Requires runtime |
| Inline assembly | ✅ `asm!` | ❌ No inline assembly |
| Custom toolchain | ✅ Self-hosted, no LLVM | ❌ Uses gc/gccgo toolchain |
| GPU | ✅ Native SPIR-V | ❌ No GPU backend |
| WASM (no runtime) | ❌ `fid wasm` output fails validation (Nov 6) | ❌ WASM includes Go runtime (large) |
| Memory budget | ⚠️ `region r with budget(N)` counts declared locals only | ❌ GC can't prove memory bounds |

**Bottom line:** Go wins on everything practical: concurrency (goroutines are
excellent), standard library (vast), tooling (fmt + vet + gopls + delve +
pprof), community (Google-backed), and production usage (Docker, Kubernetes,
Uber). Fides wins on everything structural: no GC, no runtime, compile-time
safety, capabilities, effects, hot reload, bare metal. Go is the pragmatic
choice today; Fides is the principled choice for safety-critical and
resource-constrained systems. Go's concurrency story alone makes it a better
choice for servers and cloud infrastructure — Fides can't compete there yet.

---

## Fides vs Python — Honest Comparison

Python is the most popular programming language in the world. It's not a
systems language, but it's the language Fides users will compare against
for developer experience, library availability, and ease of use.

### Where Python Beats Fides

| Feature | Python | Fides |
|---------|--------|-------|
| Ecosystem | ✅ PyPI (500k+ packages) | ❌ None |
| Data science / ML | ✅ NumPy, Pandas, PyTorch, TensorFlow | ❌ Basic tensor.fd |
| Web frameworks | ✅ Django, Flask, FastAPI | ❌ None |
| Scientific computing | ✅ SciPy, Matplotlib, Jupyter | ❌ None |
| Scripting | ✅ Glue code, automation, DevOps | ❌ Not a scripting language |
| Learning curve | ✅ Trivial (readable, beginner-friendly) | ⚠️ Moderate (regions, effects, capabilities) |
| REPL | ✅ Excellent (IPython, Jupyter) | ⚠️ Basic (no history, no multiline) |
| Dynamic typing | ✅ No type annotations needed | ❌ Static typing required |
| Prototyping speed | ✅ Fastest (no compile, dynamic) | ⚠️ Fast compile but static types |
| String processing | ✅ Excellent (regex, f-strings, methods) | ⚠️ Basic (len, find, slice, split) |
| File I/O | ✅ `open()`, pathlib, shutil | ⚠️ Basic (stdlib/file.fd) |
| Networking | ✅ socket, requests, asyncio | ❌ Basic (stdlib/http.fd) |
| Database | ✅ psycopg2, SQLAlchemy, etc. | ❌ None |
| Testing | ✅ pytest (excellent, fixtures, parametrize) | ⚠️ Basic (fidesc test) |
| Documentation | ✅ Sphinx, docstrings, readthedocs | ❌ None |
| Community | ✅ Massive (millions of developers) | ❌ Just starting |
| Corporate backing | ✅ PSF, Google, Microsoft, Meta | ❌ Independent |
| Education | ✅ Taught in every university | ❌ None |
| AI/ML libraries | ✅ Everything (HuggingFace, OpenAI, etc.) | ❌ Basic tensor.fd |
| Notebooks | ✅ Jupyter (interactive data exploration) | ❌ None |
| Package management | ✅ pip + venv + poetry | ❌ None |
| Cross-platform | ✅ Runs everywhere (interpreted) | ⚠️ Linux-focused |

### Where Fides Beats Python

| Feature | Fides | Python |
|---------|-------|--------|
| Performance | ✅ Compiled, native speed | ❌ Interpreted, 10-100x slower |
| Memory usage | ✅ Minimal (no runtime) | ❌ High (interpreter + objects) |
| Startup time | ✅ Instant (native binary) | ❌ Slow (interpreter startup) |
| Memory safety | ✅ Compile-time borrow and escape checks, no GC (leaks what it cannot prove finished) | ⚠️ GC (no use-after-free, but GC pauses) |
| Type safety | ✅ Compile-time static typing | ❌ Runtime type errors (mypy is optional) |
| Concurrency | ✅ Threads + channels + select | ⚠️ GIL limits threading (asyncio helps) |
| Bare metal | ✅ `--bare` mode | ❌ Requires interpreter |
| Embedded | ✅ Yes (no runtime, small binary) | ❌ Needs Python runtime |
| Real-time | ✅ No GC, deterministic | ❌ GC pauses, GIL |
| Binary distribution | ✅ Single executable | ❌ Needs Python installed |
| Capability security | ✅ Compile-time | ❌ None |
| Effect system | ✅ `!IO`, `!Net` tracking | ❌ None |
| Deterministic execution | ✅ `@deterministic` | ❌ GC non-determinism |
| Memory budget | ✅ Compile-time | ❌ GC can't bound memory |
| Hot reload | ✅ Native JIT + persist | ⚠️ `importlib.reload()` (no state persist) |

**Bottom line:** Python wins on everything that matters for most developers:
ecosystem (500k+ packages), data science (NumPy/PyTorch/Pandas), web
frameworks (Django/FastAPI), community (millions), and ease of use (dynamic
typing, trivial learning curve). Fides wins on performance (native vs
interpreted), safety (compile-time vs runtime), and resource constraints
(no runtime, no GC, bare metal). For data science, ML, web backends, or
scripting, Python is the obvious choice. For embedded, safety-critical, or
performance-sensitive systems, Fides is better — but you'll be building
infrastructure from scratch that Python gives you for free.

---

# Fides Language — Industry Conversion Guide

> How projects from different sectors can migrate to Fides, what they gain,
> what they lose, and whether it's worth it.
>
> The core thesis: **Fides's safety systems (capabilities, effects, regions) are
> domain-agnostic. Learning Fides once unlocks every domain annotation. The
> switching cost is one language. The benefit is every industry.**

---

## The Shared Foundation

Before looking at individual industries, understand why Fides can serve all of
them. Every domain annotation is a *lens* on the same three core systems:

```
┌─────────────────────────────────────────────────────────────┐
│                    Fides CORE SAFETY SYSTEMS                      │
│                                                              │
│  Capabilities    Effects           Regions                   │
│  (authority)     (side effects)    (memory lifetime)         │
│      │               │                  │                    │
│      ▼               ▼                  ▼                    │
│  sandbox { }     !IO !Alloc        region r { }              │
│  @serverless     @deterministic    @firmware                 │
│  @gas            @realtime         @pool                     │
│  @audit          @crashfree        memory budgets             │
│                  @no_grad          @lowpower                 │
│                                                              │
│  Comptime (compile-time codegen + reflection)                │
│      │                                                       │
│      ▼                                                       │
│  @shader  @simd  @differentiable  @interrupt                 │
└─────────────────────────────────────────────────────────────┘
```

**This is why the scope isn't explosion — it's reuse.** Building
`@deterministic` for medical makes `@gas` for blockchain cheaper because
both use the effect system. Building `@pool` for gaming makes `@firmware`
for IoT cheaper because both use the region system.

---

## 1. Gaming — Switching from C++ / C# / Unity / Unreal

### The Pain Today

| Problem | Current "Solution" | Why It Hurts |
|---------|-------------------|--------------|
| Crashes in game loop | Try/catch, hope for the best | One panic = lost player |
| Shader strings | GLSL/HLSL as string literals | No type checking, no IDE support, runtime crashes |
| Memory allocation in hot loop | Custom allocators, manual pools | Boilerplate, error-prone, GC stalls (C#) |
| ECS frameworks | Unity DOTS, Entitas, custom | Each is different, none are native, all are libraries |
| State machine bugs | Enum + switch, no compile-time check | Invalid transitions crash at runtime |
| SIMD optimization | Intrinsics, manual vectorization | Platform-specific, unreadable, unmaintainable |

### What Fides Gives Them

| Fides Feature | Benefit | Impossible In |
|-----------|---------|---------------|
| `@crashfree` | Compiler rejects the operations that can panic (unwrap, unproven `/`, unchecked arithmetic, indexing, unannotated callees); recursion depth is not bounded | C++, C#, Rust (no such check) |
| `@shader` | Write GPU code in Fides, compiler emits SPIR-V — same language, same types | C++ (needs HLSL strings), C# (needs shader strings) |
| `@simd` | Annotate a loop, compiler auto-vectorizes to SSE/AVX/NEON | C++ (manual intrinsics), C# (limited) |
| `@pool` | Zero-allocation object pools, compiler manages pool memory | C++ (manual), C# (GC pressure) |
| `vec2/3/4` + `mat4` + swizzle | First-class math types with operator overloading + SIMD codegen | C# (no SIMD native), Python (no native) |
| ECS (`component`/`system`/`query`) | Native ECS with SoA memory layout, compiler-controlled | C++ (library only), C# (library only) |
| `state` machines | Compile-time verified state transitions — invalid transition = compile error | C++, C#, Rust (all use enum+switch) |
| `on` event handlers | Unified input/collision/tick/lifecycle events | C++ (each framework different), C# (Unity events are magic) |

### What They Lose

| Loss | Severity | Mitigation |
|------|----------|------------|
| Unity/Unreal editor | 🔴 Critical for AAA | Fides targets indie/2D/RTS first. Editor can be built later in Fides |
| Physics engine (PhysX, Havok) | 🔴 Critical | `stdlib/physics.fd` planned. Or FFI to existing engines |
| Asset pipeline | 🟡 Significant | Build tooling in Phase 11. Fides's comptime can process assets |
| Audio engine (Wwise, FMOD) | 🟡 Significant | `stdlib/audio.fd` via FFI |
| Community size | 🔴 Critical | This is the real barrier. Solved by shipping killer games |
| Existing codebase | 🔴 Varies | FFI allows calling C++ libraries. Migration is incremental |

### Migration Path

```
Step 1: Write game logic in Fides, call existing C++ engine via FFI
Step 2: Replace subsystems one at a time (physics, audio, rendering)
Step 3: Use @shader to move GPU code into Fides
Step 4: Use @crashfree to prove the game loop is panic-free
Step 5: Full Fides codebase, zero C++ dependency
```

### Verdict

🟢 **Worth it for indie/2D/RTS/web games.** The `@crashfree` guarantee alone
is a game-changer (pun intended). No other language can prove your game loop
won't crash. For AAA studios locked into Unreal/Unity, the migration cost is
too high — but they're not the target.

**Killer demo:** A 2D game in Fides with `@crashfree` game loop, `@shader` for
GPU effects, and ECS for entities. Under 5000 lines. Zero crashes. Prove it
runs at 60fps. That gets attention.

---

## 2. Blockchain — Switching from Solidity / Rust / Move / Vyper

### The Pain Today

| Problem | Current "Solution" | Why It Hurts |
|---------|-------------------|--------------|
| Gas limit exceeded at runtime | Runtime check, transaction reverts | User pays gas, tx fails, bad UX |
| Non-deterministic execution | Manual auditing | One non-deterministic op = chain fork |
| Reentrancy attacks | Checks-effects-interactions pattern, reentrancy guards | Easy to forget, $1.7B stolen to date |
| Unsafe math (overflow) | Solidity 0.8+ checked arithmetic, but still runtime | Runtime checks cost gas |
| No capability isolation | Anyone can call any public function | Hacks exploit unexpected call paths |
| Auditor bottleneck | Manual review by firms (Trail of Bits, OpenZeppelin) | $50K+ per audit, weeks of delay |

### What Fides Gives Them

| Fides Feature | Benefit | Impossible In |
|-----------|---------|---------------|
| `@gas` | Compiler counts IR ops, verifies gas < limit at compile time | Solidity (runtime only), Rust (no gas concept) |
| `@deterministic` | Compiler rejects FP, random, IO, time, mutable globals — provably deterministic | Solidity (runtime check), Rust (no enforcement) |
| `sandbox { }` | Capability revocation — untrusted contract code can't call IO/FS/Net | Solidity (no isolation), Rust (no compile-time caps) |
| `@emit` | Event emission with signature verification, compiler tracks all emitted events | Solidity (manual emit), Rust (no native events) |
| Effect system | Know at compile time what a function does (reads? writes? allocates?) | Solidity (no effects), Rust (no effect tracking) |
| Comptime | Compile-time code generation for serializers, ABI encoders | Solidity (limited), Rust (macros are complex) |
| Native performance | Fides compiles to native code — fast execution for L2/off-chain | Solidity (EVM interpreted), Rust (yes but complex) |

### What They Lose

| Loss | Severity | Mitigation |
|------|----------|------------|
| EVM compatibility | 🔴 Critical for L1s | Fides targets new L2s/sidechains/app-chains, not EVM |
| Solidity ecosystem (OpenZeppelin, etc.) | 🔴 Critical | Rebuild core libraries in Fides stdlib. Comptime helps |
| Existing DeFi composability | 🔴 Critical | New chain = new composability. This is a fresh start |
| Auditing firm familiarity | 🟡 Significant | Auditors will learn Fides if chains adopt it. `@deterministic` makes auditing easier |
| Wallet/tooling support | 🟡 Significant | Build tooling in Phase 11. Fides's comptime can generate ABIs |

### Migration Path

```
Step 1: Build a Fides VM (interpreter or JIT) as the chain's execution layer
Step 2: Write core contracts (token, vault, governance) in Fides with @gas + @deterministic
Step 3: Use sandbox { } to isolate untrusted contract calls
Step 4: Use @emit for event logging with signature verification
Step 5: Deploy chain with Fides as native contract language
```

### Verdict

🟢 **Worth it for new L1/L2 chains and app-chains.** Compile-time gas
verification is a genuine improvement over Solidity's runtime check.
`@deterministic` eliminates an entire class of consensus bugs. The barrier
is ecosystem (no OpenZeppelin), but new chains start fresh anyway.

**Killer demo:** A simple DEX contract in Fides with `@gas` (compile-time gas
proof), `@deterministic` (provably no IO/random), and `sandbox { }` (isolate
user-provided callbacks). Show the compiler rejecting a contract that
exceeds gas. That's something Solidity cannot do.

---

## 3. Robotics & IoT — Switching from C / C++ / Rust / MicroPython

### The Pain Today

| Problem | Current "Solution" | Why It Hurts |
|---------|-------------------|--------------|
| Missed deadlines (WCET) | Manual timing analysis, oscilloscope | One missed deadline = crashed robot |
| Memory leaks on long runs | Manual free, valgrind, hope | Robot runs for months, leak = crash |
| Heap allocation in control loop | Ban malloc (convention), code review | One malloc = unpredictable latency |
| Interrupt handler bugs | Manual ISR code, register save/restore | One wrong register = corrupted state |
| Watchdog timer management | Manual kicks, hope | Forgot to kick = robot resets mid-operation |
| Battery life | Manual sleep, clock gating | No compiler help for power optimization |
| Safety certification | Manual code review, DO-178C / IEC 61508 | Expensive, slow, error-prone |

### What Fides Gives Them

| Fides Feature | Benefit | Impossible In |
|-----------|---------|---------------|
| `@realtime` | Compiler analyzes WCET, rejects malloc, rejects unbounded loops | C (manual), Rust (no WCET), Zig (no WCET) |
| `@interrupt` | Compiler generates ISR code, vector table, register save/restore, RETI | C (manual asm), Rust (manual) |
| `@firmware` | Compiler strips OS deps, bare metal startup, rejects heap | C (manual linker scripts), Rust (no_std but manual) |
| `@watchdog` (not implemented) | Planned: watchdog kicks at safe points (loop boundaries) | C (manual), Rust (manual) |
| `@lowpower` (not implemented) | Planned: WFI/WFE sleep, clock gating | C (manual), Rust (no support) |
| Region system | Memory safety without GC, without borrow checker complexity | Rust (borrow checker is hard), C (unsafe) |
| `@deterministic` | Provably no FP/random/IO in control loop | C (manual review), Rust (no enforcement) |
| `@pool` (not implemented) | Planned: zero-allocation object pools for sensor data | C (manual), Rust (arena libraries) |

### What They Lose

| Loss | Severity | Mitigation |
|------|----------|------------|
| ROS/ROS2 ecosystem | 🔴 Critical for research robots | FFI to ROS. Or build Fides-native robotics stdlib |
| Vendor SDKs (STM32, NXP, ESP32) | 🔴 Critical | FFI to vendor C headers. `parse-header` already works |
| MicroPython ease of use | 🟡 For prototyping | Fides is more verbose but safer. Use MicroPython for prototypes, Fides for production |
| Existing C codebase | 🟡 Varies | FFI allows calling C. Migration is incremental |
| Arduino ecosystem | 🟡 For hobbyists | Fides targets professional robotics, not Arduino |

### Migration Path

```
Step 1: Write control loop in Fides with @realtime (compiler rejects malloc)
Step 2: Use @interrupt for ISR code (compiler generates vector table)
Step 3: Use @firmware for bare metal startup (no OS dependency)
Step 4: Use @watchdog for automatic watchdog kicks
Step 5: Call vendor SDK via FFI for hardware-specific operations
Step 6: Full Fides firmware, zero C dependency
```

### Verdict

🟢 **Worth it for professional robotics and IoT firmware.** `@realtime`
rejecting malloc at compile time is a genuine safety improvement. The region
system is simpler than Rust's borrow checker for embedded developers who
are used to C. The barrier is vendor SDKs, but FFI solves that.

**Killer demo:** A motor control loop in Fides with `@realtime` (prove no
malloc, bounded loop), `@interrupt` (auto-generated ISR for encoder input),
and `@watchdog` (auto-kick). Show the compiler rejecting a version that
accidentally calls malloc. That's something C and Rust cannot do.

---

## 4. Medical Devices — Switching from C++ / Ada / SPARK / Java

### The Pain Today

| Problem | Current "Solution" | Why It Hurts |
|---------|-------------------|--------------|
| Non-deterministic computation | Manual code review, ban FP | One FP rounding error = wrong dosage |
| Audit trails | Manual logging, hope devs remember | FDA requires audit trail, missing log = non-compliance |
| Untrusted code access | Process isolation, OS-level sandboxing | Heavy, slow, not always available on medical devices |
| Safety certification (IEC 62304, FDA 510(k)) | Expensive external audits | $1M+ per device, 12-18 months |
| Side effects in pure functions | Manual review, code conventions | One hidden side effect = wrong result |

### What Fides Gives Them

| Fides Feature | Benefit | Impossible In |
|-----------|---------|---------------|
| `@deterministic` | Compiler rejects FP, random, IO, time, mutable globals — provably deterministic | C++ (manual), Java (no enforcement), Ada (limited) |
| `@audit` | Compiler auto-instruments every function entry/exit — FDA-compliant audit trail for free | C++ (manual logging), Java (AOP but runtime) |
| `sandbox { }` | Compile-time capability revocation — untrusted code can't access patient data | C++ (OS-level only), Java (SecurityManager deprecated) |
| Effect system | Know at compile time that dosage calculation is pure (!{}) | C++ (no effects), Java (no effects), Ada (limited) |
| Region system | Memory safety without GC — critical for medical device reliability | Java (GC pauses), C++ (unsafe), Rust (borrow checker complexity) |
| `@crashfree` | Reject the operations that can panic in the device controller (recursion depth is not bounded) | C++ (no such check), Java (exceptions everywhere) |

### What They Lose

| Loss | Severity | Mitigation |
|------|----------|------------|
| Ada/SPARK formal verification | 🔴 For safety-critical | Fides's `@deterministic` + `@crashfree` cover most needs. Full formal verification in Phase 12 |
| Existing certified codebase | 🔴 Critical | Recertification required. But Fides's compile-time guarantees may make certification *easier* |
| Java ecosystem (for hospital IT) | 🟡 For non-device code | Fides targets device firmware, not hospital backend |
| Auditing firm familiarity | 🟡 Significant | Auditors will learn Fides if medical companies adopt it. `@audit` makes their job easier |

### Migration Path

```
Step 1: Write dosage calculation in Fides with @deterministic (no FP, no IO)
Step 2: Use @audit for automatic FDA-compliant audit trail
Step 3: Use sandbox { } to isolate patient data access
Step 4: Use @crashfree to prove the device controller cannot panic
Step 5: Use effect system to prove pure functions are actually pure
Step 6: (future) Submit for FDA certification — not possible today
```

### Verdict

🔴 **Not usable for medical devices today.** Fides is not suitable for
medical, automotive or avionics use: the compiler is not qualified, `fid
qualify`'s `QUALIFIED` is the compiler's own check, not a certification, and
no certification body has assessed the toolchain. `@deterministic`, `@audit` and
`@crashfree` are checked rules that a future qualification effort could build
on.

**Killer demo:** A drug dosage calculator in Fides with `@deterministic` (no FP,
integer-only math), `@audit` (auto-logged every call), and `@crashfree`
(proven no panic). Show the compiler rejecting a version that accidentally
uses floating point. That's something C++ and Java cannot do.

---

## 5. Serverless & Edge — Switching from Go / TypeScript / Python / Rust

### The Pain Today

| Problem | Current "Solution" | Why It Hurts |
|---------|-------------------|--------------|
| Cold start latency | Provisioned concurrency, keep-alive | 100ms+ cold starts = bad UX |
| Binary size | Docker images, layers | 100MB+ images for a simple function |
| Unnecessary code in binary | Tree-shaking (JS), manual trimming | Ship entire runtime for one function |
| Security isolation | Containers, V8 isolates | Heavy, slow, attack surface |
| Paying for unused features | Runtime includes everything | Pay for GC, reflection, unused stdlib |
| WASM complexity | Manual WASM compilation, ABI issues | Hard to target, limited language support |

### What Fides Gives Them

| Fides Feature | Benefit | Impossible In |
|-----------|---------|---------------|
| `@serverless` | Compiler tree-shakes, pre-initializes, outputs WASM | Go (manual), TS (bundler-dependent), Python (impossible) |
| Capability-aware linking | `--caps IO` strips all non-IO functions from binary | Go (no caps), TS (no caps), Rust (no caps) |
| Tiny binaries | No runtime, no GC, no VM — KB not MB | Go (MB), Java (100MB+), Python (container) |
| `sandbox { }` | Compile-time capability isolation per function | Go (OS-level), TS (none), Python (none) |
| Native + WASM | Same code compiles to native (edge) or WASM (browser) | Go (WASM but large), Python (no native) |
| Effect system | Know exactly what a function does — bill for actual work | Go (no effects), TS (no effects) |
| Hot reload | `fidesc watch` — instant function-level reload | Go (rebuild), TS (HMR but complex) |

### What They Lose

| Loss | Severity | Mitigation |
|------|----------|------------|
| AWS Lambda/GCP Cloud Run native support | 🔴 Critical | Fides compiles to WASM — works with any WASM-compatible platform |
| npm/pip/crates ecosystem | � Significant | Fides stdlib + ark package manager (Phase 13.4). Start with core libraries |
| Node.js event loop | 🟡 For I/O-heavy code | Fides's effect system + native threads. Different model but capable |
| Existing DevOps tooling | 🟡 Significant | Fides's build system (Phase 11) handles compilation. CI/CD via CLI |

### Migration Path

```
Step 1: Write serverless function in Fides with @serverless (tree-shake + WASM output)
Step 2: Use capability-aware linking: --caps "IO,Net" strips everything else
Step 3: Deploy as WASM module to Cloudflare Workers / Fastly / AWS Lambda (WASM)
Step 4: Use sandbox { } to isolate untrusted request handlers
Step 5: Use effect system to verify functions only do what they declare
```

### Verdict

🟢 **Worth it for edge computing and WASM-based serverless.** Fides's tiny
binaries (KB not MB) and capability-aware linking are genuine advantages
for edge deployment where size and security matter. The barrier is platform
support, but WASM compatibility means Fides works anywhere WASM works.

**Killer demo:** A serverless API in Fides that compiles to a 50KB WASM module
with `@serverless` (tree-shaken), `--caps "IO,Net"` (only IO+Net functions
included), and `sandbox { }` for request isolation. Show it cold-starting
in <1ms. That's something Go and Node.js cannot match.

---

## 6. AI/ML — Switching from Python / C++ / CUDA / Mojo

### The Pain Today

| Problem | Current "Solution" | Why It Hurts |
|---------|-------------------|--------------|
| Two-language problem | Python for research, C++/CUDA for production | Rewrite everything, bugs in translation |
| CUDA strings | Write GPU kernels as string literals | No type checking, no IDE, runtime crashes |
| Shape errors | Runtime dimension mismatch | Crash in production, not at compile time |
| Gradient bugs | Manual autograd, hope it's right | Silent wrong gradients = wrong model |
| Deployment bloat | Ship Python runtime + PyTorch + CUDA | GB-sized containers for a small model |
| Inference latency | Python GIL, interpreter overhead | Slow inference, need ONNX/TensorRT workaround |

### What Fides Gives Them

| Fides Feature | Benefit | Impossible In |
|-----------|---------|---------------|
| `@differentiable` | ⚠️ Typechecker proves differentiability (no IO/Net/Spawn). Autograd transform NOT implemented — no backward pass generated. See Issue 7. | Python (PyTorch runtime), C++ (manual), Mojo (yes but new) |
| `@no_grad` | Disable gradient tracking for inference — zero overhead | Python (torch.no_grad() but runtime), C++ (manual) |
| Shape types | Compile-time dimension checking — shape mismatch = compile error | Python (runtime), C++ (no), Mojo (partial) |
| `@shader` / GPU | Write GPU kernels in Fides, compiler emits SPIR-V | Python (CUDA strings), C++ (CUDA strings) |
| `@simd` | Auto-vectorize inference loops to SSE/AVX/NEON | Python (NumPy runtime), C++ (manual intrinsics) |
| Native performance | No interpreter, no GIL — fast inference | Python (GIL + interpreter), Java (GC) |
| Tiny deployment | Compile model + inference to native binary (KB) | Python (GB container), PyTorch (GB) |
| Layer/model syntax | `layer Dense { ... }` — neural network syntax is native | Python (class boilerplate), C++ (class boilerplate) |
| Quantization | `w ~> q8` — native quantization syntax | Python (manual), C++ (manual) |

### What They Lose

| Loss | Severity | Mitigation |
|------|----------|------------|
| PyTorch/TensorFlow ecosystem | 🔴 Critical for training | Fides targets *inference deployment*, not training. Use PyTorch for training, Fides for deployment |
| Jupyter notebooks | 🔴 Critical for research | Fides REPL exists. Jupyter kernel possible in Phase 11 |
| Python ML libraries (sklearn, pandas, etc.) | 🔴 Critical | Rebuild core libraries in Fides. Start with tensor + autograd |
| Hugging Face model hub | 🟡 Significant | Fides can load exported models (ONNX format). FFI to existing runtimes |
| CUDA ecosystem | 🟡 For training | Fides's SPIR-V backend targets GPU. For training, PyTorch is still better |
| Mojo (direct competitor) | 🟡 Mojo has Python interop | Fides differentiates with safety systems (effects, capabilities, regions) that Mojo lacks |

### Migration Path

```
Step 1: Train model in PyTorch (keep existing workflow)
Step 2: Export model to Fides using comptime (generate Fides code from model graph)
Step 3: Write inference loop in Fides with @no_grad (zero tracing overhead)
Step 4: Use @simd for auto-vectorized inference
Step 5: Use @shader for GPU inference (SPIR-V output)
Step 6: Deploy as tiny native binary (KB not GB)
```

### Verdict

🟡 **Worth it for inference deployment and edge AI, not for training.**
Python's training ecosystem (PyTorch, Jupyter, Hugging Face) is too entrenched
to displace. But *deploying* models is a different story — Fides's tiny binaries,
native performance, `@no_grad`, `@simd`, and `@shader` make it compelling for
production inference. Mojo is the direct competitor, but Fides differentiates with
safety systems Mojo doesn't have.

**Killer demo:** A quantized transformer inference engine in Fides with `@no_grad`
(no tracing), `@simd` (auto-vectorized matmul), shape types (compile-time
dimension checking), and `~> q8` quantization. Deploy as a 100KB binary.
Show it running faster than PyTorch with 1000x smaller deployment. That's
the inference deployment pitch.

---

## 7. Systems Programming — Switching from C / Rust / Zig / Go

### The Pain Today

| Problem | Current "Solution" | Why It Hurts |
|---------|-------------------|--------------|
| Memory safety without GC | Rust (borrow checker) or C (unsafe) | Rust: learning curve. C: segfaults |
| Borrow checker complexity | Fight it, use Rc/RefCell, give up | #1 Rust complaint, 27.9% call it a "big problem" |
| No effect tracking | Manual reasoning, code review | Hidden side effects = bugs |
| No capability isolation | OS-level sandboxing, containers | Heavy, not compile-time |
| Slow compile times (Rust) | sccache, incremental, pray | 45% of Rust quitters cite compile times |
| C's undefined behavior | Sanitizers, valgrind, hope | One UAF = security vulnerability |
| Go's GC | Tune GC, accept pauses | Not suitable for realtime/low-latency |
| Zig's lack of safety | Manual discipline | No compile-time safety guarantees |

### What Fides Gives Them

| Fides Feature | Benefit | Impossible In |
|-----------|---------|---------------|
| Region-based safety | Memory safety without borrow checker complexity | Rust (borrow checker), C (unsafe), Zig (no guarantee) |
| Effect system | Know at compile time what code does (IO? Alloc? Pure?) | C (no), Rust (no), Zig (no), Go (no) |
| Capability system | Compile-time authority revocation — `sandbox { }` | C (no), Rust (no), Zig (no), Go (no) |
| Comptime | Compile-time codegen, reflection, no macros | C (macros), Rust (complex macros), Go (no generics until 1.18) |
| Native codegen | Zero external tools — PE, ELF64, Mach-O, COFF, WASM, SPIR-V | Rust (LLVM), Go (own but limited targets), Zig (LLVM) |
| No GC | Region-based memory management | Go (GC), Java (GC), Python (GC) |
| Memory budgets | Compile-time allocation limit | C (no), Rust (no), Zig (no), Go (no) |
| Fast compilation | No LLVM dependency, direct codegen | Rust (LLVM, slow), C++ (slow), Swift (slow) |

### What They Lose

| Loss | Severity | Mitigation |
|------|----------|------------|
| Rust crate ecosystem | 🔴 Critical | Build core libraries in Fides. FFI for existing C/Rust libraries |
| C ABI compatibility | 🟡 Fides has FFI | FFI works. Fides can call C libraries |
| Zig's C interop story | 🟡 Zig is better at this | Fides's FFI is functional. Improve over time |
| Go's goroutines | 🟡 For concurrent servers | Fides's `parallel { | }` fork-join (Phase 7). Effect system for concurrency safety |
| Rust's borrow checker guarantees | 🟡 Different safety model | Fides's region system provides different but comparable safety. Formal proof in Phase 12 |
| Maturity | 🔴 Critical | This is the real barrier. Solved by time + users + real projects |

### Migration Path

```
Step 1: Write new module in Fides, call existing C/Rust via FFI
Step 2: Use region system for memory safety (simpler than borrow checker)
Step 3: Use effect system to track side effects across the codebase
Step 4: Use sandbox { } to isolate untrusted/plugin code
Step 5: Use comptime for code generation (replace macros/templates)
Step 6: Gradually migrate modules, one at a time
```

### Verdict

🟢 **This is Fides's strongest sector.** The combination of region-based safety
(simpler than Rust), effect tracking (no one has this), capability revocation
(no one has this), and comptime (like Zig) is genuinely unique. The barrier
is ecosystem maturity, not technology.

**Killer demo:** A web server in Fides with sandbox blocks for plugin isolation,
effect-tracked request handlers (prove a handler is pure), region-based
memory management (no GC, no borrow checker), and comptime-generated
serialization. Show it handling 100K requests/sec with zero crashes. That's
the systems programming pitch.

---

## Cross-Industry Synergy: The Real Moat

The killer insight: **switching to Fides for one industry makes switching to
Fides for another industry free.**

```
Gaming company adopts Fides for @crashfree
    → Already has the effect system
    → @deterministic for medical is just another annotation on the same system
    → @gas for blockchain is just another annotation on the same system
    → @realtime for robotics is just another annotation on the same system

Robotics company adopts Fides for @realtime
    → Already has the region system
    → @pool for gaming is just another annotation on the same system
    → @firmware for IoT is just another annotation on the same system
    → memory budgets for safety are just another annotation on the same system
```

**No other language offers this.** If you learn Rust for systems programming,
you can't use it for blockchain gas verification (no effect system). If you
learn Solidity for blockchain, you can't use it for robotics (no realtime
guarantees). If you learn C++ for gaming, you can't use it for medical
devices (no deterministic enforcement).

Fides is the only language where **the safety systems are the product, and the
domain annotations are just configurations of those systems.**

---

## Summary: Migration Difficulty by Industry

| Industry | From | Migration Difficulty | Fides's Value | Verdict |
|----------|------|---------------------|-----------|---------|
| **Systems** | C/Rust/Zig | 🟡 Medium | 🟢 High — unique safety combo | **Primary target** |
| **Robotics/IoT** | C/C++ | 🟡 Medium | 🟢 High — @realtime + @interrupt + @firmware | **Strong target** |
| **Blockchain** | Solidity/Rust | 🟡 Medium | 🟢 High — @gas + @deterministic + sandbox | **Strong target** |
| **Medical** | C++/Ada | 🔴 Hard (regulatory) | 🟢 High — @deterministic + @audit + @crashfree | **Strong target, slow adoption** |
| **Gaming** | C++/C# | 🟡 Medium | 🟢 High — @crashfree + @shader + ECS + @pool | **Good target (indie first)** |
| **Serverless/Edge** | Go/TS | 🟡 Medium | 🟢 High — tiny binaries + WASM + capability linking | **Good target** |
| **AI/ML** | Python/C++ | 🔴 Hard (ecosystem) | 🟡 Medium — inference only, not training | **Niche target (inference)** |

## The Pitch

> **Learn Fides once. Use it for your game server (`@crashfree`), your smart
> contract (`@gas`), your robot firmware (`@realtime`), your medical device
> (`@deterministic`), your edge function (`@serverless`), and your inference
> engine (`@no_grad`). Same language, same safety systems, different
> annotations.**
>
> **No other language does this.**

---

*This document should be updated as domain annotations are implemented and
real migration experiences are gathered.*

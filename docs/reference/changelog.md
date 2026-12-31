# Fides Language Changelog

One entry per release or dated period, newest first. Current status (test
results, fixpoint, open bugs) is in [status.md](status.md); file, line and
test counts are in [counts.md](counts.md); the full history is `git log`.
`scripts/release-notes.py` prints the first section below as the release
notes of the newest release.

## v0.8.9-unstable.1, cross-platform repairs, compiler maturity and faster, smaller builds (Dec 10–30, 2026)

<!-- In preparation: not tagged or published as of Dec 27. The Packages entry says what it is to ship. -->

This is a prerelease. It packages the self-hosted compiler after the December
cross-platform correctness, CI and compiler-maturity work; it is not the stable
1.0 release. The tag v0.8.9-unstable (Dec 22) was never released; this one
replaces it.

- **Packages:** the Windows x64 installer only, built by hand from the tagged
  source through the three-stage, fixpoint-checked bootstrap and covered by
  `SHA256SUMS`. It is not signed and has no build provenance attestation. On
  Linux and macOS, build from source.
- **Compiler maturity (Dec 18–22):** added focused implementations and gates
  for interned strings and structural types, scoped compiler-allocation
  windows, transient numeric IR function ids, update-in-place optimizer folds,
  centralized cache-schema headers, backed lowered-IR cache payloads, numeric
  exact-instance folding buckets, demand-selected SIMD C runtime fragments,
  canonical generated-body reachability edges and ownership-copy reduction.
  These are bounded steps, not claims that the long-term memory and
  optimization roadmaps are complete.
- **Focused maturity validation:** all ten MM gates passed on the integrated
  self-hosted development compiler. Hello generated C fell by 6,144 bytes,
  from 615,369 to 609,225. The suites checked backend output parity, leaks,
  concurrent workers/processes, cache corruption fallback and determinism,
  translation validation, and enabled/disabled retention; compiler-scale peak
  memory remains a separate open measurement.
- **The secret check runs again (Dec 26):** a change of Dec 23 returned from
  the `@secret`/`@sensitive` flow check before it looked at anything and
  counted every function as a declared release, so programs that leak a secret
  compiled. Both are undone: all 60 must-fail secrecy tests are refused again,
  and 131 valid programs that use secrets or cryptography still compile.
- **Fixes (Dec 26):** a `match` used as a value whose arms give a float their
  pattern binds (`match o { Some(x) => x, None => 0.0 }`) gave the float's bits
  as an integer; `*p += 1` through a `&mut i128` crashed; on macOS the profiler
  and panic traces lost the names of functions whose unwind entries the linker
  had merged (this one is not confirmed on a Mac yet). Tests:
  `test_match_float_value`, `test_i128_deref_assign`.
- **Reachability, unwinding and tasks (Dec 29–30):** with the validated
  mid-end on, the `@export` functions of a library were eliminated as dead
  code (BG520). They are roots now, and
  `tests/tooling/om9-dynamic-reach-check.sh` holds every indirect root to
  that (24 cases; a CI step of the Windows job). A Linux build linked by
  zig cc (static musl) reported a stack overflow without a frame (BG522):
  the crash handler walks from the interrupted context, and
  `tests/tooling/om57-gc-metadata-check.sh` is a CI step too. The pruning
  corpus of OM118 was re-recorded on that mid-end. Under an emit-built
  `fid`, the runtime's worker threads corrupted the interpreter of a
  program with tasks (BG523): one interpreted chain holds the interpreter
  at a time, and the suite gives the same verdicts with an emit-built
  reference as with a C-built one (FC74). Two things are left there and
  are in [known-bugs.md](known-bugs.md): the order of many panic traces
  under `fid run` (BG525), and on Linux both that and a scoped task's
  panic ending the program (BG524, fixed on Windows: the panic report of
  a native build is printed under a mutex). The lowering state lives in
  the `Lowerer` now, no longer in about 60 globals (the first clause of
  FC33). New bugs are filed in `docs/roadmap/compiler-roadmap.md`.
- **Checks (Dec 30):** the Editors job runs the LSP feature, inlay-hint,
  bug-fix, debugger, coverage and scribe checks against the commit's own
  `fid lsp` (FC137), and the tree-sitter grammar is what the pinned
  0.27.2 generates.
- **The compiler's modules live by the `unsafe` rules, with no switch
  (Dec 30, CN55):** `check compiler/main.fd` holds `compiler/*.fd` to them.
  A raw word is not a `str` there (`E044`, `test_unsafe_word_as_str_fail.fd`):
  the 212 reads of `p_getenv`, `p_argv` and str-valued maps that relied on
  the conversion go through `p_str_take` now, and every `unsafe` block of
  `compiler/`, `stdlib/` and `tools/` carries a `// SAFETY:` comment
  (36 were added; tests/tooling/cn55-safety-scan.py checks the tree and runs
  in the windows-core job). `FID_UNSAFE_COMPILER=0` restores the old
  behaviour (kill-switches.md). The 212 sites changed no generated code:
  the C of 98 programs is byte-identical.
- **An array literal with a negative first element is copied whole
  (Dec 30, BG526):** outside a declaration such a literal took its element
  type from its first element, and `-1` on its own is an `i8`, so
  `a = [-1, 5]`, an argument, a field or a function's result copied 2 bytes
  of the literal. `test_bg418_c_global_array` printed 1791 for -1 on every
  backend, `fid run` included. The literal takes the type the checker gave
  it (`test_bg526_array_lit_elem_type.fd`).
- **A global array's elements live in its own storage (Dec 30, BG527):**
  a global array was a pointer word aimed at a temporary of `main`'s
  frame, so `g = [...]` inside a function left it pointing into a dead
  frame and `k = g` made `k` a second name of `g`. An assignment to an
  array global copies the elements now
  (`test_bg527_global_array_storage.fd`), on every backend.
- **A global array of structs compiles through C (Dec 30, BG530):**
  `__init_globals` wrote an array global's elements from the AST, with no
  form for a struct literal. It writes none now; the lowered program copies
  the array (`test_bg530_global_array_of_structs.fd`).
- **A closure body's last statement is its value (Dec 30, BG532):** a body
  that ends in an `if`/`else` or a `match` statement returned nothing since
  Dec 27 (the lowerer read its type as void), a body with a statement before
  the value returned nothing always, and the checker typed both that closure
  and a block expression `{ if c { 1 } else { 2 } }` void. The trailing
  statement is the body's value, as in a branch
  (`test_bg532_closure_body_value.fd`).
- **An operand keeps the type its declaration gives it (Dec 31, BG533):**
  since the Dec 26 handoff (FC26) an operator took its operand for an `i64`
  when it was a name declared without a type, a call without arguments or a
  typed const: `t - 1` on a `u64` was a signed subtraction that panics, a
  struct's `add` was not called, an operator on an `i128` was a 64-bit
  one on the struct's address (`test_i128_basic` printed
  `10184000000000`), and `type_name_of(bump())` printed `_`. The lowering
  reads the slot, the callee's return type and the const's type again
  (`test_bg533_wide_name_type.fd`, `test_bg533_declared_operand_type.fd`).
- **A local declared without a type from a negative literal is an `i64`
  (Dec 31, BG534):** since the Dec 26 handoff (FC26) `var half = -1;` was
  an `i8`, the smallest type that holds the literal, so `half * 16`
  panicked "Integer overflow on multiplication" (stdlib
  `hex_decode_bytes`, and with it the X.509, QUIC and SSH tests, on every
  backend). The checker's unary arm now checks a tree of numeric literals
  as an i64 expression when the context gives no integer type (reference
  3.4). A declared type still takes the literal (`val n: i8 = -1`,
  `val mn: i8 = -128`), and `-1` into a `u8` is still an error
  (`test_bg534_negative_literal_decl.fd`).
- **Building `fid` through C takes far less memory (Dec 26):** `zig cc`
  adds debug information by itself, and tracking it through a few giant
  functions took clang to its 13 GB limit, so the hosted Linux builds ran out of
  memory or time. The build scripts pass `-g0`: the three worst units
  now take 676 to 802 MB and 25 to 75 s each at -O2. Units are no longer built
  one at a time (`FID_HEAVY_KB` is 8000, was 500). `build-selfhost.sh` and
  `bootstrap.sh` no longer stop on the bash 3.2 of macOS.
- **Faults of the C backend only (Dec 27):** the first full run of the
  suite through C since Dec 24 found four, all new since then. A `Vec`
  of strings, boxes or structs made inline did not record what it holds, so
  its elements were never freed. Strings that differ only after a zero byte
  compared equal. `x % c` by the smallest value of a signed type
  (`x % -2147483648` on `i32`) panicked with an integer overflow for some
  `x`. A program that uses JSON but no threads or sockets was generated
  without the task runtime its network code names. Tests:
  `tests/leaks/vec_param_strings`, `test_str_length`, `test_frontend_str_nul`,
  `test_fc130_div_const`, `om50-feature-gate-check.py`. Native executables were
  not affected.
- **Environment variables read by several threads (Dec 27):** a program built
  through C for Windows kept the last value read in one buffer for the whole
  process, and freed it at the next read. Two threads that called `env_var` at
  once could read freed memory or free it twice: a silent crash. The compiler's
  own thread check met it; that check also shared one lexer table between its
  threads, which the compiler never does, and now lexes as the compiler does. Each thread now has its own buffer, and so
  has `read_line`. Native executables were not affected.
- **A plain field named as a reference field (Dec 27):** since `StrRef` was
  added on Dec 23, a program that imports `string` and passed a field called
  `r` of its own struct through a reference (`f(b.r)` with `b: &Branch`) was
  refused with E058, `power_flow` among them. The check now looks at the
  variable's struct, not only at the field's name.
- **Test scripts (Dec 27):** the nightly sanitizer script judges a program the
  interpreter cannot run by the test's own expected output, and deletes each
  program after its run. 67 gate scripts read comments after a blank line as
  expected output; they stop at the blank line now.
- **Import library of a DLL (Dec 27):** `fid ccompile --lib` writes
  `<name>.lib` beside the DLL with every C compiler, as the guide says. `zig cc`
  named it `<name>.dll.lib` and gcc wrote none.
- **One copy less (Dec 27):** `return f(v)` takes an owner of a borrowed `v`
  only when `f` changes or keeps it, not when `f` just reads it.
- **Checks (Dec 26):** `switch-check.sh` sees the switches read for one
  backend (`iro_pass_on_for`, `ime_on_for`) and reads each group once; the
  documented `FID_IROPT_OFF=inline` is gone, as `inline2` is the one general
  inliner. `mm-arena-check.sh` builds without code generation workers, which
  use no allocation windows. `om50-feature-gate-check.py` finds the end of a
  block by its braces, not its indentation. Must-fail tests whose expected line had moved are
  corrected.
- **Views and borrowed strings (Dec 23):** `Slice<T>` keeps the address of its
  first element, and the new `StrRef` reads part of a string without copying
  it (proposal 0018, part 2). A reference to a temporary value is now an
  error; it compiled and read freed memory.
- **Fixes found on the way (Dec 23):** `&o.name` and `&v[0]` of a string passed
  as `&str` gave the address of the field, so the callee read the wrong bytes;
  `*r` of a borrowed string gave its first byte; a struct with a `&str` field
  leaked the string; a generic call declared inside a loop or other nested
  block failed with "Unknown function"; a method chained on a generic call's
  result crashed. Tests: `test_str_place_ref`, `test_generic_call_chain`,
  `test_slice_in_block` and `tests/leaks/{views,str_place_ref,generic_call_chain}`.
- **Task panics on native Windows (Dec 23):** a panic in a task or a `spawn`
  thread ends only that task or thread in pe_ir executables, `await` raises
  it again and `task_panicked` reads it (proposal 0012). A panic's `task
  chain:` line was missing from pe_ir executables, because the dead-function
  pass dropped the function that prints it. Tests: `test_task_panic_*`.
- **Faster builds in less memory (Dec 25):** pe_ir generates the functions
  of a large module on several threads (`FID_PE_PAR`), with the same bytes.
  The function and mid-end caches stay in memory as their file's bytes and
  decode an entry when it is used; an edit that only swaps operands, or adds
  a function, is now seen as what it is (stale code could be reused). The
  data section, `promote`, `dse` and the inliner lost loops that were
  quadratic, and the hot passes read instructions in place. Times:
  [benchmarks.md](../benchmarks.md). `bootstrap.sh`
  no longer compiles the last stage's C when it is the C of the stage before
  (`LAST_CC=1` does). `FID_PROF` no longer crashes a C-built program whose
  stack it cannot walk. Checks: `pe_par_check.sh`, `pe_fncache_check.sh`.
- **Self-compiling in 2.7 GB (Dec 25):** `fid emit` drops the syntax trees
  once the program is lowered and a function's IR once its code exists, gives
  back unused room in the lists of functions that wait (core `Vec_trim`),
  holds code and image at one byte a byte, and writes cache records out as
  they are made. Commit peaks at 2.7 GB instead of 4.6; the bytes are the
  same. Fewer threads start when commit is short. `FID_MEM_EARLY=0` keeps
  everything. `Vec_new_bytes` leaked its first buffer, and a program with a
  `Vec<f32>` was built twice. Checks: `mem-early-check.sh`,
  `pe88-irocache-retry-check.sh` (`FID_PE_REJECT=1` makes up the failure),
  `tests/leaks/{vec_new_bytes,vec_trim}`.
- **`fid emit --memory=low|auto` and `--max-memory=<size>` (Dec 25):** one
  code generation thread, or as many as fit in the free memory or the limit;
  the same bytes ([compiler-internals.md](compiler-internals.md)). `fid run
  --max-memory` stays the program's own limit. Lowered functions give back
  unused room at once. Programs with a `Vec` of secrets, a thread-local or
  some async calls were built twice. Check: `mem-modes-check.sh`.
- **Faster programs from `fid emit` on Windows (Dec 26):** on the benchmark
  set the geometric mean of processor time fell from 2.07 to 1.62 times
  Rust's. pe_ir reaches frame values and list elements in one instruction,
  keeps up to ten floats in registers across calls, and tests a list's header
  once per loop instead of once per element. `Vec::filled` and
  `str_bytes_u8` copy in bulk. Bounds checks stay. Each part has an off
  switch ([kill-switches.md](../verification/kill-switches.md)).
- **`fid emit --quick` (Dec 26):** links a precompiled standard library, for
  a quicker build of a slower program
  ([compiler-internals.md](compiler-internals.md)). Check: `quick-check.sh`.
- **`fid run` near its memory limit (Dec 26):** a large free block split in
  the interpreter's heap could overlap the next one, and a program then read
  wrong values. Test: `bg2g49_split_free_unit.fd`.
- **Numbers compiled as strings (Dec 26):** the checked types handed to
  lowering were looked up by the address of a stack copy for literals and
  names, so a float could be taken for a `str`; a compiler built by itself
  crashed. Such expressions keep no record now. Test:
  `tests/selfhost/test_fc26_typed_expr.fd`.
- **Threads that hold one string (Dec 25):** the C backend counted a
  string's owners with plain adds, so real threads that copied one string
  lost counts and it was freed while in use. The count is atomic once a
  program starts a thread. `Box` counts are atomic too, on every backend.
  Test: `test_shared_str_threads.fd`.
- **Panic files after a cached build (Dec 25):** the mid-end cache did not
  keep which file a copied instruction came from, so a rebuild could name
  the wrong file in a panic. Its entries hold that now, and are packed (a
  third of the size), so every function of the compiler fits. Check:
  `irocache-check.sh` step 5b.
- **Cross-platform correctness:** repaired typed and raw channel value
  lowering, task stack growth, Windows recursion exit behavior, Ark lock
  recovery after expected-denied capability operations, macOS runtime
  reachability and locale-sensitive test comparisons, WASI runtime behavior
  and platform-appropriate skips, and Linux signal and profiling cases.
- **CI and release machinery:** fixed the Windows ARM64 test invocation and
  Tier-2 test builds; consolidated target lanes; repaired the release publish
  job's missing checkout and omitted macOS artifacts; added native Linux ARM64
  packaging; and made publication wait for every required package job.
- **Bootstrap and provenance:** normal builds require a pinned self-hosted
  stage 0 rather than silently falling back to `fidesc`. All six stage-0 seeds
  were rebuilt from the repaired source and their hashes pinned. The
  experimental frozen-Rust cold-bootstrap proof reaches stage 2 on Windows
  x64, but remains slow, memory-hungry and non-portable.
- **Compiler and library work since 0.8.8:** includes ownership and
  compile-time mutation fixes, generated-C pruning and size modes, native
  backend and encoder verification, language-edge fixes, expanded tooling,
  and the platform and standard-library repairs recorded in the commit history.
- **Release-candidate validation:** the four-backend conformance suite passed
  1,892 of 1,893 programs on each of `run`, `ccompile`, `emit` and `nat`, with
  only documented FC39 outstanding; the leak gate passed 23 of 23. The final
  batched WASI comparison passed 1,626 programs with no build or runtime
  failures. Broad Windows and Linux suites also completed locally; emulation
  and cross-build inspection are not represented as real-hardware validation.
- **Known limits:** Fides remains unstable, its generated code and compiler
  are slower than established rivals on many programs, compiler memory use is
  high, and long-running services still need leak and soak measurements. Read
  [status.md](status.md) and [platforms.md](platforms.md) before production
  use. The 0.9.0 release is reserved for the remaining 1.0-readiness
  hardening; stable 1.0 waits for all included open and partial roadmap goals.

## Unreleased: Dec 4–7, 2026 — bootstrap provenance, compiler memory, C output modes and verification tooling

Not a release. Work landed after v0.8.8-unstable; current test counts and
platform caveats are in [status.md](status.md).

- **Bootstrap and provenance:** the normal bootstrap no longer falls back to
  `fidesc`; it requires a pinned self-hosted stage 0 (CN7). The experimental
  `scripts/cold-bootstrap.sh` reaches stage 2 on Windows x64 with `P_GC=1`:
  stage 1 checked the compiler in 548 s at about 1.7 GiB RSS, emitted stage 2
  in 14 minutes at about 4.5 GiB peak RSS, and stage 2 passed smoke tests. It
  is a provenance proof, not a practical or portable build path (2g.79). The
  frozen Rust compiler received only correctness repairs needed for that
  proof. A same-source self-hosted parent/child validation emitted identical
  C (117,741,805 bytes), the six stage-0 seeds were re-pinned, and the tree
  was reformatted so the format gate can run. Correctness fixes include
  negative global initializers in fidesc-generated C and dropped compile-time
  mutations inside `for`/`while` bodies.
- **Value-semantics correctness fixes and the first ownership-shape verifier:**
  fixed arrays through `&mut [T; N]` parameters now write through to the caller
  (2g.51 closed), and mutating or assigning a `Vec`/`HashMap` match binding of
  an enum payload copies the payload instead of mutating the scrutinee
  (2g.120 closed), with regression tests
  `tests/bootstrap/test_2g51_array_mut_param.fd` and
  `test_2g120_enum_payload_value_copy.fd`. `scripts/memory-matrix.py` runs the
  ownership/value-semantics suite across the interpreter, C backend, pe_ir and
  the machine layer: the 10 core programs and all 23 `tests/leaks` programs
  pass on every backend with the leak report clean. Sharp reachability no
  longer drops machine-entry runtime hooks (OS syscall forwarders, thread and
  exception entries, `pe_rt_init`/`pe_rt_exit`), which had broken `emit --nat`.
  `compiler/irverify.fd` gains the first enforcing ownership-shape checker
  (proposal 0009): `FID_OWN_VERIFY=1` rejects malformed scalar-owner drops —
  wrong arity, a literal or null owner, a use of an SSA owner after its drop
  must have run, or two drops of one owner on a path that runs both — after
  lowering on the C and machine-layer paths. Aggregate memory drops
  (`__own_drop_*`) are arity-checked only: verifying them needs the memory-state
  analysis the IR does not yet carry. Negative coverage is in
  `tests/bootstrap/test_ownverify_negative.fd`.
- **Compiler memory and incremental compilation:** the MM31/MM51/MM61/MM71/MM81
  inventories are written in
  [memory-maturity-inventory.md](memory-maturity-inventory.md). Compiler-memory
  baseline: `check`/`dump-c`/`emit` of `compiler/main.fd` peak at 1,150 /
  3,220 / 4,190 MB; a compiler-sized opt-in lowered-IR serialization probe
  peaked at 13,251 MiB. On a generated 100k-line program a warm native rebuild
  took 0.75x cold wall time and a one-line edit 0.61x, while hello's warm
  emit was slower than cold because the three cache layers interact badly.
  Proposal 0011 is open for the rest of peak-memory work; its first mechanism,
  per-run e-graph ceilings `FID_EGRAPH_MAX_NODES` and `FID_EGRAPH_MAX_WORK`,
  is implemented and cache-keyed. The negative result is part of the current
  state too: `fid serve` memory-cache reuse is not byte-stable, and OM112's
  repeated-compilation probe still finds panic file-table ordering depending
  on serve state.
- **C output and optimization:** completed and verified OM11, OM20, OM32,
  OM34, OM42, OM74, OM81, OM82, OM104, OM114, OM119, OM131, OM132, OM134,
  OM135, OM150, OM169, OM171, OM199 and OM203. User-visible results: generated
  C is pruned consistently (`hello` C 680,798 bytes versus 1,595,998 unpruned in
  the OM34 gate), panic file metadata is deduplicated, missing callees are
  diagnosed at generation time, `--size` is a real `ccompile` mode (89,088-
  versus 138,240-byte hello in its gate), `--fid-opt off|fast|size|aggressive`
  separates Fides optimization from `--cc-opt`, `--iropt`/`FID_C_IROPT=1` can
  run the mid-end before C generation, the C type lattice and the mode
  conflict matrix are documented, dead allocas are removed, GVN and enum-tag
  CSE are in the mid-end, tied PGO ordering is deterministic, and the root-mode
  matrix covers exports, interrupt entries, no-main modules and `--lib` (fixing
  the annotation-form interrupt and library rooting bugs it exposed). OM184 is
  partial: panic runtime functions now carry `__attribute__((cold))` with
  identical panic output, but Windows PE `.text` did not shrink because
  lld-link merges the cold section on COFF.
- **Native backends and verification:** completed and verified FC96 and FC97:
  the pe_ir encoder oracle compares 824 forms with clang with 0 mismatches
  (7 accepted one-byte-longer empty-REX forms), and 40 PE images round-trip
  through `fid disasm` with 0 undecoded instructions or byte differences.
  FC108 fixed large by-value fixed arrays on pe_ir. The directed mid-end
  corpus passes 131 checks (150 in the final instrumented rerun including
  `gvn_ops`). Branch relaxation, PE import pruning and translation-validation
  coverage advanced but remain open where their entries say so. The pe_ir
  async scheduler now keeps a yielded child from being resumed before its
  caller continues (D23 stress), plain OS threads release their children
  before thread-local teardown, and the pe runtime now implements C-style
  `printf` formatting in Fides for machine-layer images instead of depending
  on a libc printf.
- **Compiler correctness and language edges:** completed and verified FC28,
  FC35, FC41, FC42, FC69, FC113, FC119, BG507 and BG508. Fixes include
  rejection of unimplemented `i128`/`u128`, spawn-scope registration, `@gas`,
  effect-derived secrecy sinks, one command-line flag table, the optimizer
  memo by default, one-probe HashMap upsert, multiline string literals in
  imported modules and inferred Slice methods. The interpreter's 1 MiB memory
  is now allocated in one `Vec::filled` call rather than one word at a time;
  parser state for experimental `Vec<E..>` values is reset between
  compilations in one process; C sanitization handles double-underscore user
  names without hiding `__ecs_*` runtime builtins. Proposal 0008's first part,
  `Vec<E..>` variant streams behind `FID_CONTIGUOUS=1`, is in parser and
  lowering but remains experimental.
- **Tooling and documentation gates:** completed and verified FC131, FC132,
  FC133, FC135, FC136, FC145, FC147, FC148, FC87 and CN84: compiler-compatible
  module resolution, reuse, diagnostic severity/ranges, rename and hover in
  the LSP; per-file user coverage with `--fail-under` in veil; a Debug Adapter
  Protocol server; `@repr(C)` structs plus float/string macros in
  `fid parse-header`; a builtin-coverage gate proving every interpreter
  builtin is implemented or loudly refused (46 currently accepted silent
  cases frozen in `scripts/builtin-silent-baseline.txt`); and generated
  positioning tables whose positive claims resolve to checked evidence in
  `docs/reference/features.json`.
- **Platform evidence added:** FreeBSD 15.1 in QEMU passed 42/42 native and C
  image checks; the sys module's page size, CPU, memory, process-id and
  user/group-id primitives now have explicit FreeBSD implementations (with the
  documented `_SC_AVPHYS_PAGES` fallback). Android x86-64 emulator ran 1,558
  passing native images with
  98 skipped and no build failures (the one `adb push` transport failure
  passed its isolated rerun); strict ARM64/RISC-V bare-metal QEMU gates passed
  11/11. These are manual machine results, not a green CI claim.

## v0.8.8-unstable, language additions, the AI/ML library and fixes (Nov 30, 2026)

Built on Nov 30, published on Dec 1 (Fid-Setup-0.8.8.exe). Its `fid.exe`
comes from the 3-stage release bootstrap (`RELEASE=1 scripts/bootstrap.sh`),
fixpoint checked: stage 2 and stage 3 emit identical C. `fid version`
prints `fid 0.8.8-unstable`.

- **Language:** labels on loops and `loop` as an expression (CN63);
  `for (i, x) in …` (CN64); `Option` and `Result` combinators that change
  types (CN77); `main` may return `Result` (CN78); effect names are
  validated (CN47); an `async fn` that cannot run as a task says so (CN75);
  containers hold every element type (CN95); `must_use` results (EV1);
  `errdefer` (EV2); tuple, struct and or-patterns (EV3); verified byte
  images (EV13); case functions (EV16); a lockfile for the effects of
  dependencies (EV21); durable schema versions (EV27); associated types and
  variadic packs in the type checker. A panic names the function, file and
  line on every backend (CN73, partly: hello grows 3.5% on emit, 9.9% on
  `--nat`).
- **AI/ML library** (aiml-roadmap, 31 entries done, 14 partly): tensor
  strides, views, broadcasting and indexing; bf16 and f16; the operations
  of a decoder block and a CNN; special functions; safetensors, ONNX,
  PyTorch `.pt` without pickle, the Hugging Face Hub, GGUF; a KV cache,
  sampling, structured output and chat templates; an OpenAI-compatible
  server and a gRPC inference service; layers, attention, losses,
  activations, initialisers, optimizers, learning-rate schedules,
  regularisation, checkpoints and `@no_grad`; signed, versioned models;
  anomaly detection. 35 new stdlib modules (activations, blas, gguf, nn_*,
  onnx, optim, train, torch_pt, …), each checked against a reference oracle
  in tests/ml.
- **Bugs roadmap:** 42 entries closed since 0.8.7, among them nine of the
  ten BG258–BG490 entries 0.8.7 left partly done and BG491–BG498 (BG498: a
  generic struct passed by value through `&mut self` was corrupted on the C
  path; generic structs now go by address). Partly done at release: BG229
  (the interpreter's `txn` memory), BG243 (debug lines of inlined calls),
  BG431 (closures capturing a `str` or `Vec` leak).
- **Other roadmaps:** every stdlib parser fuzzed (VF15); TLS 1.3 on every
  platform (SL4); source-level debugging of native Windows builds (N9);
  `__env` dropped from functions that never read it (WP7); the kill-switch
  ledger complete (CN17).
- **Fixes:** exact float printing on native Windows (shortest round-trip
  digits computed in Fid, no msvcrt printf); a `link` library nothing
  reachable calls is not linked, and its functions panic with the library's
  name if called; C names that clash with libc (`link`, `symlink`,
  `readlink`, `strlen`, `strcmp`, `strcpy`, `strcat`, `sched_yield`); a
  method's return type no longer comes from another type's method of the
  same name; a function name used as a value has a function type
  (`Option<f64>.map(dbl)`); nested blocks count once in the parser's depth
  limit; out-of-memory messages give the size requested; the interpreter's
  `p_mem_copy` reads its arguments after the `__env` word (it wiped the
  caller's locals on every copy-on-write of a Vec under `fid run`). The
  cross-target harness honours a test's `//@ backends:` line.
- **Checked** with the release compiler: conformance 1,675 of 1,675, leak
  gate 11 of 11, `fid check compiler/main.fd` clean. With the compiler of
  Nov 29: the native fixpoint (`fid emit` stage 2 == stage 3) and the C
  lanes under QEMU (1,467 / 1,466 of about 1,560 pass on x86-64 / AArch64
  Linux). Benchmarks at release time: docs/benchmarks.md.
- **Found after the release (Dec 1):** the Windows lanes on the release
  `fid.exe` (of about 1,560 each: C 1,532, emit 1,525, `--nat` 1,536) found
  two shipped bugs, fixed in the repository's `stdlib/` (the 0.8.8
  installer's `stdlib/` does not have the fixes): `--nat` built no program
  (BG499: win.fd passed a sixth socket argument `pe_win_socket_call` did
  not take) and the MySQL and Postgres `Database` drivers did not compile
  (BG500: they kept `str` where db.fd's trait takes `SQLString`). Also
  fixed: 16-bit volatile loads and stores on pe_ir and the native Linux
  runtime (BG501), `p_read_stdin` with a negative length on the native
  Linux runtime and `--nat` (BG502).
- **Known issues:** RISC-V not run on this compiler; the Linux C-lane
  failures are mostly tests that need sockets, signals or system libraries
  under QEMU; GitHub Actions CI has not passed since Nov 22; the installer
  is not code-signed; the playground runs the 0.8.7 compiler.

## v0.8.7-unstable, fixes for every open bugs-roadmap entry (Nov 28, 2026)

Released from e1115799. The first fixpoint-checked package since Nov 21
(0.8.1 to 0.8.6 were one-stage builds); `fid version` prints `fid
0.8.7-unstable` (earlier installers printed `fid 1.0.0+dev`).

- **Breaking:** the type checker and safety rules are stricter (below);
  some programs that compiled before are rejected.
- **Bugs roadmap:** every entry done or partly done, none open. Of the 233
  entries of the Nov 27 whole-repo review (BG258–BG490), 223 fixed and
  verified, 10 partly done.
- **Type checker:** const, global and default initializers are checked; a
  literal's fit is checked through fields, indexes and references; a `-> !`
  function must not return; exhaustiveness of nested patterns; visibility
  of types, methods and fields; duplicate definitions and unknown `p_*`
  builtins are errors; integer-to-function casts need `unsafe`; a method's
  `self` must be its impl type.
- **Safety rules:** `@no-alloc`, `@realtime`, `@no-unbounded` loops, `@gas`
  method calls, `@constant_time` string `==`/`contains` and closures,
  sandbox through `dyn` and generic calls, lock order with `SyncMutex`,
  effects through `dyn` and pipes.
- **Code generation:** f32 and narrow integers in payloads, tuples, generic
  fields, map values, `??`, `?`, typed consts, Rc, spawn and format specs;
  fixed arrays in structs, Vecs and enums; spawn with struct results and
  arguments, defaults and named arguments; Vec clone and method-result
  leaks; pe_ir f32 negation; `--nat` narrow folding; wasm signed narrowing.
- **Stdlib:** protocol parsers that no longer panic or loop on hostile input
  (DNP3, IEC 104, IEC 61850, DLMS, DDS, CoAP, tar, safetensors, PNG/BMP);
  bomb limits (HPACK, gRPC, YAML aliases, decimal exponents); security
  fixes (HTTP request smuggling, MAVLink signing, X.509 name constraints,
  Markdown URL XSS, SMTP and Redis injection, QUIC CertificateVerify, SRTP,
  LoRaWAN frame counters); correctness (J1939, OBD-II, SunSpec, Gorilla,
  semver, bigint, JWT dates, MySQL TIME, multi-member gzip).
- **Tools:** `fid test` on Windows and POSIX; doc, doctest, `fmt -w`,
  qualify, profile, `run --timeout`; LSP UTF-16 positions, f-string rename,
  hover with imports; ark: no shell injection, no path traversal.
- **CI and release:** tree-sitter pinned at 0.27.2, release freshness
  (BG284), the Linux archive's version (BG365), the tier-1 expected-fail
  check requires the expected message.
- **Checked:** the 302 regression tests of the review on run, ccompile, emit
  and `--nat`; conformance; leak gate; `fid check compiler/main.fd`. Not
  rerun: the whole bootstrap suite, Linux targets, CI.

## v0.8.5 and v0.8.6-unstable, compile time and the LLVM-roadmap batch (Nov 26–27, 2026)

Both one-stage builds from a self-hosted stage 0, not fixpoint-checked;
`fid version` printed `fid 1.0.0+dev`.

- **The compiler built by its own backend (SP16):** `fid emit
  compiler/main.fd` (pe_ir) builds a working `fid` in about 5 minutes, and
  scripts/native-fixpoint.sh (BACKEND=pe) reaches stage 2 == stage 3 byte
  for byte.
- **Incremental builds:** the native function cache reuses all but the
  edited functions (SP6); incremental relinking keeps a function's slot in
  the layout (SP7). `build`/`emit` exit as soon as the image is written.
- **Compile time:** mono skips bodies it cannot change; lower.fd indexes
  allocas; the import closure can be parsed in parallel (`FID_PAR>=2`,
  opt-in, output byte-identical). Self `dump-c compiler/main.fd` 43.5 s
  (57 s on Nov 21).
- **Optimizer:** specialization (WP14), check hoisting (LF11), the
  sole-owner pass (LF16) and Vec scalar replacement (LF14) change no
  verdict on the suite; `@secret` values kept in registers on the four
  machine targets (LF20). First whole-suite record on `emit` and `--nat`.
- **Conformance:** a `@public` parameter of a `@constant_time` function is
  read by its source index on every backend (CF32); the C path keeps null
  pointer checks (`-fno-delete-null-pointer-checks`, CF37).
- **Fixes:** f64/f32 narrowing in the inliners (BG165); more than 8 task
  arguments is a compile error (BG159); `dyn` of generic impls (BG183,
  BG184), chained generic calls (BG185), `a?.f` on float fields (BG182);
  constant global initializers folded at lowering (2g.119); extern call
  arguments cast to the declared C prototypes (2g.121); store-to-load
  forwarding chains in `ime_forward`; UTF-8 decoders reject invalid input,
  `hkdf_expand` length limit and decimal printing fixes in the stdlib.
- **Build and CI:** `scripts/build-selfhost.sh` retries a failed unit with
  the same flags, `SPLIT_OPT` picks the first level, and the last line says
  what was built; a native stage-0 seed workflow and pinned arm64 stage 0
  assets; gates test that WSL works before using it. On a memory-tight
  machine the commit limit, not free RAM, is the build wall.
- **Docs:** a whole-tree accuracy pass; the Nov 27 whole-repo review
  recorded in the bugs roadmap (BG258–BG489).

## Nov 23–25, 2026: v0.8.4-unstable, type-checker holes, diagnostics and tools

- **Type checker (v0.8.4, Nov 23; breaking for programs that relied on
  the holes):** an assignment checks the value's type; `Vec`, `HashMap`,
  `Rc` and `Arc` with different type arguments are different types; a cast
  that makes a reference, `str` or aggregate out of a word needs `unsafe`;
  assigning to a by-value collection or struct parameter is rejected;
  `Box::new`, `Rc::new` and `Arc::new` have their real types.
- **Silent traps removed:** a bare `None =>` arm is the variant; text after
  an f-string's expression is a parse error; a `defer` runs only if its
  statement ran, and once; `x |> o.m(a)` is `x.m(a)`.
- **Backends agree:** integer-to-float conversion on stores and arguments,
  narrow-width writes in the interpreter, unsigned `f"{u64}"`, `Vec<str>`
  printing and `contains`; Vec's higher-order methods are in core.
- **Bugs roadmap:** the Nov 22 review (BG1–BG127) closed; the Nov 24 review
  added BG128–BG241, most fixed by Nov 27.
- **Diagnostics (TL2):** every message has a test, a Fix line and an error
  code (docs/reference/error-codes.md, `fid explain-error`).
- **LSP (TL4)** and **debugging (TL5):** `emit --debug -g` shows locals
  through DWARF and through PDB (compiler/pdb.fd).
- **Tools in Fid (AD1, AD4):** 25 gate, fuzz and target-runner scripts
  ported to Fid under tools/, each with a check script.
- **New roadmaps:** evolution-roadmap.md (features from other languages) and
  target-roadmap.md.

## Nov 10–22, 2026: v0.8.0 to v0.8.3-unstable, the 1.0 preparation

v0.8.0-unstable was tagged Nov 10, v0.8.1 and v0.8.2 on Nov 21, v0.8.3 on
Nov 22.

- **The tree roughly doubled** ("1.0 release preparation", Nov 19):
  compiler modules, stdlib modules, bootstrap tests and one conformance
  test per rule of reference.md §1–§13.
- **New commands:** `fid fix`, `fuzz`, `reduce` and `--crash-report
  --reduce`, `ir-fuzz`, `serve`, `disasm` (on .fd and on executables),
  `dump-mir`, `emit-ir`, `doc`, `test -run <test>/<row>`, `parse-header
  --link`, `debug` (wired to the self-hosted debugger, Nov 22).
- **New targets:** native WASM (compiler/wasm.fd), native macOS
  (Mach-O), macOS universal binaries, UEFI images (`--uefi`), multiboot
  kernels (`--boot`), Cortex-M Thumb-2, aarch64-windows and x86_64-freebsd.
- **New in the pipeline:** PGO (`run --profile`, `emit --profile-use`),
  translation validation (`--validate`), PDB debug info, binary AST/IR
  caches (`.fidcache`), comptime type parameters, `comptime if`, `inline
  for`, `compile_error`, `comptime_assert` and the build target as comptime
  values; const generics.
- **Runtime:** M:N tasks in the C runtime, faster allocators, tuple map
  keys, `--nat` pipes, run limits; pe_ir native stack traces.
- **Bootstrap:** fidesc compiles the Nov 19 tree again (Nov 20); a
  fidesc-built stage 1 runs out of memory compiling the tree (CB8, 2g.79),
  so the 3-stage bootstrap starts from a pinned self-hosted stage 0. The
  fixpoint was re-verified that way on Nov 21.
- **Packages:** the package index is live (`ark add <name>` resolves a
  registry dependency).

## Nov 15, 2026: release tracks D and F/G

- `&v[i]` and `&arr[i]` are the element's address, so writes through them
  reach the container (D15); C runtime strings keep zero bytes; `StrView`
  slices without copying (D16); per-function reference facts computed once
  in the escape check (D8); benchmarks in CI compare a change with its base
  (D7).
- `fid wasm` writes WASI modules (F9); native macOS executables are written
  and structurally checked (F7); `emit --bare`/`--boot` writes a Multiboot
  kernel that boots under QEMU, and fides-os builds with `fid` (G1, G4).
- Fixed: inline structs in a `Vec` under the interpreter; `emit` dropped a
  struct's `drop` method (2g.23); generic-struct literals of stdlib
  `Stack`/`Queue`/`BTree` (2g.28).

## Nov 7–9, 2026: the machine layer, ownership layouts and speed

- **Machine layer (compiler/nat_ir.fd, nat_enc.fd):** one machine IR and
  register allocator for Linux AArch64, RISC-V 64 and x86-64 (static ELF
  with `.debug_line`) and opt-in Windows x64 (`--nat`); a Linux runtime on
  system calls (threads, M:N tasks, futexes, signals, epoll).
- **Mid-end:** use lists, an IR verifier after every pass (`FID_VERIFY=1`),
  a pass manager with per-pass switches, rewrite rules as data proved by z3
  (`fid test-rules`, scripts/rules-smt.sh), an e-graph, SCCP, LICM, loop
  rotation, load forwarding; scripts/enc-oracle.py checks the encoders
  against clang's assembler; scripts/pass-matrix.sh runs the suite with each
  pass off.
- **Ownership layouts (proposal 0004):** counted strings, a 40-byte `Vec`
  header, counted Boxes, structs held inline in a `Vec`, hashed `HashMap`
  slots; the leak gate (scripts/leak-check.sh).
- **Language facts in the optimizer** (LF12, LF13, LF15, LF17, LF19;
  docs/reference/optimization.md).
- **Speed:** `Vec::filled`; inlined typed Vec access on C; the compiler's
  C split into units compiled at -O2 (`fid split-c`); self-compile 74 s
  (from about 133 s).
- **Native Windows (pe_ir):** tasks on their own stacks, sockets through
  IOCP; native code only for what `main` reaches.
- **Verification:** tests/conformance, docs/verification, fuzzers, soak,
  chaos and interleaving harnesses. Stdlib: brotli, zstd, decimal,
  protobuf, tz, wss.

## Nov 4–6, 2026: release roadmap batches in `fid`

All in the self-hosted compiler; `fidesc` is frozen from here on.

- **Generics (proposal 0002):** inference or an error, bounds checked,
  turbofish.
- **Memory (C5–C8):** owned locals, maps and region collections freed;
  `.fidcache` eviction.
- **Soundness (K4–K11):** iterator invalidation and field-borrow checks,
  trait impl bodies borrow-checked, effects of file/socket/process/clock
  calls, `@cfg` in `fid`; docs/reference/reference.md is the language
  reference.
- **Concurrency (H3–H9):** spawned arguments must be `@send`; `parallel {}`
  branches on threads; `async fn` with f64 and struct arguments and
  results; per-thread free lists in the native allocator.
- **Safety evidence (L1–L4):** every safety annotation enforced with a
  negative test; `fid qualify`; docs/reference/safety-rules.md.
- **Strings (M11):** `&str` borrowed, `str` owned, `@scoped` structs.
- **Fixed:** integer `HashMap` keys; per-call-site effects of higher-order
  functions; frees of plain strings next to a block ending in the string
  magic; C runtime strings freed with `free()`.
- Copy-on-write was written behind `LOWER_COW` (later retired in favour of
  the single ownership rule).

## Nov 1–3, 2026: sessions 36–41, a faster compiler and a real runtime

- **Runtime:** green-thread tasks with stack switching (fibers on Windows,
  ucontext on Linux); `async fn` as a task; non-blocking sockets, HTTP/1.1
  in Fides, TLS (Schannel, OpenSSL), `https`; work-stealing scheduler with a
  deadline heap (100,000 sleepers); real threads on the Windows C path.
- **Integers have one meaning:** add/sub/mul/neg checked at the declared
  width on every backend, `@wrapping` wraps there, division by zero panics,
  `u64` is unsigned.
- **Safety rules:** raw pointers, raw allocation and C calls need `unsafe`;
  a literal must fit its type; writing a global from a thread needs a lock;
  `@bounded-stack` is checked; `@sensitive` data and a consent API
  (`stdlib/privacy.fd`).
- **Memory:** a size-class allocator with a working `p_free`, which panics
  on a double or invalid free; locals that never escape are freed; length
  headers on strings.
- **Speed:** self-compile 601 s to 136 s (one write per print on Windows,
  `inst_at`, hash-map lookups); no per-call call-stack bookkeeping on C
  (panic traces from the machine stack, overflow from the guard page);
  counted loops lose their checks on C and native; native code keeps hot
  locals in registers.
- **One `Vec` implementation:** every backend's `p_vec_*` runs core's
  `Vec_*`.
- **Tools:** `fid check`, `doc`, `test` (each test in its own process,
  benches), `profile`, `lint` (unwrap outside tests), `audit`, `run
  --leaks`, `run --checked-alloc`; `--debug`/`--release`; borrow errors
  name the holder and give a Fix line; `fid` and `fidesc` reject the same
  programs for the same reasons.
- **Platforms and process:** all three ELF targets build with no external
  tools; native builds import from any DLL; Linux CI green; a stability
  promise, semantic versioning, proposals, platform tiers, signed build
  provenance; editor configs beside the VS Code extension.
- **Stdlib:** every module compiles on its own (scripts/check-stdlib.sh);
  `Result.context`; metrics, per-module logging, `config.fd`, health and
  graceful stop in `http_serve`; crypto checked against NIST and RFC
  vectors, randomness from the OS.

## Oct 30, 2026: session 35, the native PE backend reaches its fixpoint

- The native PE backend (IR to x86-64 machine code to `.exe`, no assembler
  or linker) compiles the whole self-hosted compiler, and the natively
  built compiler reproduces itself byte for byte; it matches the
  C-compiled compiler's output and ran `dump-c` of itself faster than it.
- Speed: bulk string stubs, `rep movsq` copies, store-to-load forwarding,
  compare/branch fusion, a slot pool for temporaries.
- Fixes: guard-page stack probes for frames over 4 KB,
  `p_string_starts_with`, deterministic emit.

## Oct 23–27, 2026: sessions 27–34, soundness and the self-hosted release compiler

- **The self-hosted compiler is the release compiler** (Oct 25–27): its
  interpreter and C path match `fidesc` on every test program and example
  that can run here; `RELEASE=1 ./scripts/bootstrap.sh` writes
  `release/fid.exe` and the installer ships it as `fid.exe` beside
  `fidesc.exe`; it finds the stdlib next to itself.
- **Native Windows executables run every test** (Oct 25): a Fides runtime
  for the PE backend (`pert_*` functions), msvcrt and user FFI calls through
  thunks, atomics; float comparison, NaN, unsigned loads and float printing
  fixed; `fidesc test` runs PE binaries instead of only building them.
- **Fast, reproducible and incremental builds** (Oct 25): quadratic work
  removed (`fidesc dump-c` of the compiler 335 s to 16 s, the self-hosted
  stage 1,939 s to 488 s); build stamps skip unchanged rebuilds;
  deterministic C, PE and ELF output; short-circuit `&&`/`||`; supertraits,
  `-> !`, comptime layout reflection; `fidesc test -j N`.
- **Security annotations made sound** (Oct 25): `@secret` is a
  whole-program information-flow pass with `@declassify`; `@constant_time`
  rules enforced, and checked again on the final x86-64 assembly;
  `@crashfree` rejects possible out-of-bounds indexing and overflow;
  `@zeroize` wipes heap data on the C path; `return <expr>` evaluates
  before `defer` blocks run.
- **References cannot dangle** (Oct 24): references are second-class
  (escape check, no lifetime annotations; docs/book/04-ownership.md).
- **Soundness pass** (Oct 23): duplicate definitions, unknown variants,
  pattern arity, return types, every call argument, `&T` vs `&mut T`, and
  falling off a non-void function are errors; if/match have types; about
  160 `&Vec`/`Vec` mix-ups fixed in the compiler; scripts/bootstrap.sh does
  a reproducible 3-stage bootstrap with any C compiler.
- **Branch consolidation** (Oct 24): all work on `main`.

## Sep 2026: v1.0.0 (later tagged v0.7), the first public release

- **Sep 12, session 26:** bootstrap fixpoint verified byte for byte over
  five generations; a self-compilation crash (struct globals emitted as
  pointers) and seven Rust-to-Fides gaps fixed (DynCall, TryUnwrap, LTO
  mode, the x86 codegen port, 19 CLI commands).
- **Sep 9, v1.0.0** (the commit is tagged `v0.7`): the Windows installer
  (NSIS, `Fides-Setup-1.0.0.exe`, built by CI on tags), the self-hosted
  compiler as `fides.exe`, the stdlib and examples; OS modules moved to the
  fides-os project.
- **Sep 8–9, sessions 19–21:** 12 Rust modules ported to the self-hosted
  compiler (wasm, gpu, debugger, hotreload, scribe, veil, tensor, …) and the
  ARM64/RISC-V backends; PE runtime functions, the ELF symbol table, the
  safety annotations enforced in the self-hosted type checker (critical
  blockers CB1, CB6, CB7); bare-metal and boot images, custom ELF sections,
  `@packed`; 26 game and media stdlib modules.
- **Sep 6–8, sessions 16–18:** OS-level features (`@cpu_local`, inline
  asm clobber lists, `--no-std`, UEFI bindings); the ELF64 encoder and
  the interpreter ported to Fides; three Linux native backend bugs fixed.
- **Sep 5, session 15:** the compiler is self-hosted and reaches a
  bootstrap fixpoint (stage 2 == stage 3); the package manager ark is
  written in Fides.

## Aug 27–31, 2026: self-hosting rewrite

- The lexer, parser (SH-7), IR, type checker and lowering (SH-8) and the
  other compiler modules rewritten in Fides and compiling; the seven
  self-host breaking bugs fixed (SH-10).
- Debugging infrastructure: `dump-*` commands, `--trace` stage timing, a
  recursion depth limit, `assert_msg`.
- Every test passes on the interpreter, C and PE backends with no skip or
  known-fail list.
- Runtime effects on `p_*` builtins: the optimizer no longer removes
  side-effecting calls such as `Vec_push`.

## Aug 2026: the language and its safety features

- **Safety and domain annotations:** linear `Money` and `@conserve`
  (compile-time conservation, with a banking demo), `@deterministic`,
  `@crashfree`, `@gas(N)`, `@medical` and `given`/`ensure` contracts,
  typed strings and initialization checks, the safety-lock cluster, safety
  annotations as composable primitives with domain presets, `unsafe {}`
  blocks, `@audit`, field privacy, `txn {}` rollback, regions and their
  error messages.
- **Language:** `async`/`await` with `Future<T>`, spawn and channels;
  generic enums and structs; iterators, error chaining, `@cfg`, derive,
  serde, dynamic loading; ECS, state machines and event handlers; `str +
  str`, transitive imports, tuple destructuring, the pipeline operator `|>`,
  `is` checks; a proposal to replace the original keywords (`pf`, `pv`, …)
  with standard ones.
- **Borrow checker** phases 1–6: field-wise and two-phase borrows,
  non-lexical lifetimes, on by default.
- **AI/ML:** tensors, tape-based autodiff, KV cache regions, quantization,
  differential privacy, tensor parallelism, GPU regions, shape checks,
  hot-swapped weights.
- **Backends and tools:** cross-compilation to ARM64, RISC-V and Windows;
  an optimizer phase (LEA selection, peephole passes); binary hardening in
  the C backend; ark, the LSP server, the linter, profiler, Rc/Arc;
  `Vec`, `HashMap` and `String` moved into the Fides stdlib.

## Aug 2–6, 2026: the first compiler

- The Rust compiler (`fidesc`): lexer, parser, type checker, SSA IR,
  lowering, interpreter, an x86-64 backend, a C backend (`ccompile`),
  monomorphization and module imports, and a direct PE emitter (`emit`,
  no external tools).
- The core language: functions, variables, loops and ranges, arrays,
  structs, enums with data and matching, `Option`/`Result`, built-in
  string and `Vec` methods.

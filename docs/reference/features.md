# Fides feature status

What the language and its compiler `fid` (`compiler/*.fd`) do today, one row
per feature. The language is what `fid` accepts: [reference.md](reference.md)
defines each feature, and the "Spec" column names its section there. Where
this page and reference.md disagree, reference.md is right.

- Current status (release, fixpoint, suite results per backend, open bugs):
  [status.md](status.md). File, line and test counts:
  [counts.md](counts.md).
- The comparison tables of [positioning.md](positioning.md) are generated
  from [features.json](features.json) (one entry per claim, each with its
  evidence; `python scripts/feature-tables.py --check` fails on a claim with
  no test). Change a claim there, not here.
- Commands of `fid`: [tool.md](tool.md). Safety annotations and their rules:
  [safety-rules.md](safety-rules.md). Targets: [platforms.md](platforms.md).

Legend: ✅ works and is tested on every backend that applies; ⚠️ works with
a limit named in the row; ❌ not implemented.

## Compiler and backends

| Feature | State | Notes |
|---|---|---|
| Interpreter (`fid run`) | ✅ | The reference the backends are compared with |
| C backend (`fid ccompile`, `dump-c`) | ✅ | Needs a C compiler (zig cc, clang, gcc, cl, tcc). Hardened output: stack canaries, PIE, RELRO, NX |
| Native Windows x64 (`fid emit`, pe_ir) | ✅ | No assembler, linker or C compiler. `--nat`: the machine layer instead |
| Native Linux x86-64, AArch64, RISC-V 64 (`emit --target`) | ✅ | The machine layer (nat_ir), static ELF |
| macOS Mach-O, universal binaries | ⚠️ | Built, never run on a Mac |
| WASM/WASI (`fid wasm`) | ✅ | Run under Node in the suite lane |
| Cortex-M Thumb-2, UEFI, multiboot, `--bare` | ⚠️ | Built; bare and kernel images checked under QEMU where it is installed |
| Cross-compilation through C | ✅ | `ccompile --target` with `zig cc` ([cross-compilation.md](cross-compilation.md)) |
| Shared libraries (`--dll`, `--so`, `--dylib`) | ⚠️ | Windows x64 DLL verified through Python `ctypes`, C and Fides consumers; Linux/macOS shared-library execution remains unrun |
| CPython abi3 extension wheels (`build --pyext`) | ⚠️ | Scalar limited-API wheel built, installed and imported on Windows x64; arrays and other platform targets are not yet supported/verified |
| GPU (`fid gpu --target spirv\|ptx`) | ⚠️ | Generates code; not part of the suite |
| `build-x86` (compatibility alias) | ✅ | Uses `emit --target x86_64-linux` and the machine layer |
| Self-hosting | ✅ | `RELEASE=1 scripts/bootstrap.sh`: 3 stages, stage 2 == stage 3; `NATIVE=1` does the same through `fid emit` ([selfhost.md](selfhost.md)) |
| Incremental builds | ⚠️ | Output stamps, `.fidcache/` artifact and function caches, the core check stamp; `fid serve` memory-cache byte stability is still open ([incremental.md](incremental.md), [tool.md](tool.md#builds-and-caches)) |
| IR optimizer, machine-layer passes | ✅ | Each pass has an off switch ([optimization.md](optimization.md), docs/verification/kill-switches.md) |
| Diagnostics | ✅ | Error codes with a Fix line ([error-codes.md](error-codes.md), `fid explain-error`) |

## Syntax and items

| Feature | State | Spec |
|---|---|---|
| `fn`, `val`, `var`, `const`, `return`, blocks, optional semicolons | ✅ | §1, §2.1, §5 |
| Default and named arguments | ✅ | §2.1; a method call takes no named arguments |
| Variadic parameters and packs (`...xs: T`) | ✅ | §2.1, [variadic-packs.md](variadic-packs.md) |
| `given` / `ensure` contracts | ✅ | §2.1: compile error on constant arguments, run-time check otherwise (`FID_ENSURE_OFF=1` drops the checks) |
| Structs, enums with data, `impl`, traits (`cap`), `dyn Trait` | ✅ | §2.2–§2.5 |
| Trait default methods, associated types | ✅ | §2.5 |
| Constants, globals, `@thread_local` | ✅ | §2.6, §2.7 |
| Type aliases | ✅ | §2.8 |
| Modules: `use`, `use … as`, `use m { a, b }` lists, `use m::*`, `pub` | ✅ | §2.9; a list limits what is visible |
| `extern "C"` blocks, `fid parse-header` | ✅ | §2.10 |
| Domain declarations: `layer`, `model`, `component`, `system`, `state`, `on`, `query` | ✅ | §2.11: rewritten into structs, impls and functions |
| `#[edition(N)]`, `#[test]`, `#[should_panic]`, `#[ignore]` | ✅ | §2.12; any other attribute is an error |
| `@cfg` conditional compilation | ✅ | §12; the host OS decides |

## Types and expressions

| Feature | State | Spec |
|---|---|---|
| Integers `i8`–`i64`, `u8`–`u64`, `isize`/`usize`, `f32`/`f64`, `bool`, `char` | ✅ | §3.1 |
| `str` (owned) and `&str` (borrowed), typed strings (`SQLString`, …) | ✅ | §3.1, §3.2 |
| `Vec`, `HashMap` (str or integer keys), `Option`, `Result`, `Box`, `Rc`, `Arc`, `Future`, tuples, arrays | ✅ | §3.2, §13 |
| Overflow-checked arithmetic, `@wrapping` | ✅ | §3.5 |
| Operators, f-strings with format specifiers, ranges | ✅ | §1.8, §4.1, §4.2 |
| `?`, `??`, `?.`, `is` | ✅ | §4.5 |
| Casts `as` | ✅ | §4.6 |
| `if` / `match` as values, `loop` with `break v` | ✅ | §4.7, §5.4 |
| Pipe `\|>` | ✅ | §4.8 |
| `try` blocks | ✅ | §4.9 |
| Closures | ✅ | §4.10 |
| `comptime` expressions, blocks, functions, reflection | ✅ | §4.11 |
| Labelled `break`/`continue`, `guard`, `defer` | ✅ | §5.4, §5.5 |
| `txn { }` / `abort;` | ✅ | §5.6: rolls back the function's locals; globals, `&mut` targets and IO are not rolled back |
| Patterns, guards, ranges, exhaustiveness | ✅ | §6 |

## Generics

| Feature | State | Spec |
|---|---|---|
| Generic functions, structs, enums, impls | ✅ | §7.1, monomorphized |
| Bounds `T: A + B`, `where` clauses | ✅ | §7.1; a bound on an associated type (`T::Item: Show`) is not supported |
| Const generics (`const N: usize`) | ✅ | §7.1 |
| Inference, turbofish `f::<T>()` | ✅ | §7.2; only a plain function name takes a turbofish |

## Memory and safety

| Feature | State | Spec |
|---|---|---|
| Value semantics for `Vec`/`HashMap`/`str` (`var b = a` is independent) | ✅ | §8.1, proposal 0004 |
| Ownership: values freed at scope end, no GC | ⚠️ | §8.3; what the compiler cannot prove dead lives until exit (`fid run --leaks` reports it) |
| Bounds, overflow, division and double-free checks | ✅ | §8.2; in every build on every backend |
| Borrow checker (NLL, field-wise, two-phase), on by default | ✅ | §8.4 ([borrowchecker.md](borrowchecker.md)) |
| Restricted references with inferred or explicit lifetimes | ✅ | §8.4: locals, calls and parameter-tied returns; lifetime-parameter structs may hold references; no task sends |
| `unsafe` blocks, raw pointers | ✅ | §8.5; `fid audit` lists the unsafe code a program reaches |
| Regions (`region r { }`, `gpu`, `kv_cache`), budgets, escape checks | ✅ | §8.6; arenas opt-in with `FID_REGION_ARENA=1` (C) |
| `@linear` types | ✅ | §8.7 |
| Use-after-free detection | ✅ | `fid run --checked-alloc`; `fid emit --checked-alloc` (tests/checked_alloc) |
| Stack traces on panic, stack overflow report | ✅ | Compiled code walks the machine stack; the interpreter keeps its own |
| Panic behavior and task isolation | ⚠️ | No unwinding. Native Windows (`pe_ir`) confines an ordinary panic to its task/thread and propagates it through `await`; the C backend still ends the program, and CPU faults in a task are not isolated |

## Effects, capabilities, concurrency

| Feature | State | Spec |
|---|---|---|
| Effects (`!IO`, `!Net`, `!{}`, …), inferred over the call graph | ✅ | §9.1; higher-order functions get the passed function's effects per call site |
| Effect handlers (`handle`, `do`, `resume`) | ✅ | §9.4 |
| Capabilities on imports (`use m with { IO, FS }`) | ⚠️ | §9.2; checked per call site, grants do not propagate through the call graph |
| `sandbox { }` | ✅ | §9.3, transitive |
| `spawn` (OS threads), `@send` arguments | ✅ | §10.1; arguments are deep copies |
| `async fn` / `await` (green tasks) | ✅ | §10.2 |
| `parallel { \| … }` | ✅ | §10.3 |
| Spawn scopes | ✅ | §10.4 |
| Channels, `select` | ✅ | §10.5 |
| Race checks on shared globals | ⚠️ | §10.6; memory shared through `unsafe` is not checked, collections are not synchronized |
| Mutex, RwLock, atomics | ✅ | stdlib (`sync_*`, `atomic_*`) |

## Annotations

| Feature | State | Spec |
|---|---|---|
| Safety annotations (`@crashfree`, `@no-alloc`, `@gas(N)`, `@medical`, `@realtime`, `@constant_time`, …) | ✅ | §11 and [safety-rules.md](safety-rules.md): each rule has a must-fail test. They are checks named after standards, not certification |
| `@secret`, `@sensitive`, `@tainted` (with `@sink`, `@sanitizer`) | ✅ | §11: information flow to output sinks |
| `@conserve`, `@deterministic`, `@audit` | ✅ | §11 |
| `@derive(Debug, Clone, Serialize, Deserialize)` | ✅ | §11 |
| `@simd` | ✅ | [simd-annotation.md](simd-annotation.md) |
| `fid qualify` (safety evidence as JSON) | ✅ | `QUALIFIED` or `NOT_QUALIFIED` with reasons; not a certificate |

## AI/ML

| Feature | State | Spec |
|---|---|---|
| `Tensor` (`stdlib/tensor.fd`), shapes checked at compile time (`Tensor<f32, [784, 128]>`) | ✅ | §3.2, §11 |
| `layer` / `model` with `forward` | ✅ | §2.11 |
| `grad(w) { … backward(loss) }` reverse-mode autodiff, `@differentiable` | ✅ | §11 |
| `@kernel`, `thread_id(dim)` and workgroup builtins | ⚠️ | §11; on the CPU `thread_id` is 0 |
| WGSL/MSL/HLSL generation (`stdlib/gpu_codegen.fd`, `stdlib/gpu_engine.fd`) and host GPU seams | ⚠️ | Deterministic f32 vector add, ordered reduction, row-major GEMM, softmax, RMS norm and SGD source plus CPU twins; host-side Vulkan compute ABI builders, CUDA dynamic-driver bindings and a CPU-only region model; no shader compilation or GPU dispatch yet |
| Quantization (`q8`, `q4`, `~>`, `@quantized`, `stdlib/quant.fd`) | ✅ | §11 |
| `@checkpoint`, `@dp(epsilon=N)`, `@shard`, `@adapter` | ✅ | §11; `@shard`'s collectives run single-rank ([tensor-parallel.md](tensor-parallel.md)) |

## Tools

All built into `fid` ([tool.md](tool.md)): test runner and fuzzer
(`fid test`, `fid fuzz`), formatter, linter, fixer, language server,
debugger with record and replay plus a Debug Adapter Protocol server,
profiler, documentation (`fid doc`),
coverage (`fid veil`), package manager (`fid ark`). `ark`, `scribe` and
`veil` also ship as separate executables built from `tools/*.fd`.

## Notes on individual features

What a few checker features accept, reject and do not do yet, beyond the
rules in [reference.md](reference.md).

### Operators on structs and units of measure

`a + b`, `-`, `*`, `/`, `%` with a struct `a` call `a.add(b)`, `sub`, `mul`,
`div`, `rem` (Rust's names); the operand need not be the same struct
(`Money * 3`). With a struct only on the right, `a op b` calls `b.radd(a)`,
`rsub`, `rmul`, `rdiv`, `rrem` (the right operand is evaluated first). `x +=
e` on a struct variable or field path is `x = x + e`. A missing method, or
one whose parameter does not take the operand, is an error naming it.
`vec2`/`vec3`/`vec4` keep their own operators.

A struct marked `@dimension(...)` holding exactly one `f64` is a unit, its
exponents over the SI bases `m`, `kg`, `s`, `A`, `K`, `mol`, `cd` (-8 to 7):

```fid
@dimension(m = 1)                 struct Len    { value: f64 }
@dimension(m = 1, kg = 1, s = -2) struct Force  { value: f64 }
@dimension(m = 2, kg = 1, s = -2) struct Energy { value: f64 }

val e: Energy = f * d;      // Force * Len: m^2 kg s^-2
val r: f64    = ten / two;  // Len / Len cancels: a plain f64
val k: Len    = 5.0 * d;    // an f64 scales a unit from either side
```

`unit * unit` and `unit / unit` give the unit declaring the summed
(differenced) dimension, or `f64` when it cancels; `f64 / unit` the inverse
unit; `+`, `-`, `%`, `<`/`<=`/`>`/`>=` need the same unit; `==` compares by
content. At run time a unit is its `f64`. Errors: different dimensions
added; no unit declares the result (the message names the annotation to
write); more than one does (give the left unit a `mul`/`div` method); an
integer with a unit (`2 * d`: write `2.0`); a malformed annotation. A method
that takes the operand still wins. Code: typechecker.fd "units of measure",
lower.fd `Lowerer_lower_dim_operator`, ast.fd `dim_*`. Tests:
`test_frontend_struct_ops`, `test_frontend_units_*` (with `_fail` variants),
`test_frontend_struct_compound`. Not done: ordering on non-unit structs
(`p < q` compares addresses; write a `cmp` method), operators on generic
structs.

### Events and contracts (`@event`, `@emit`, `@contract`)

An `@event fn Transfer(from: i64, to: i64, amount: i64) {}` has an empty
body the compiler writes (mono.fd `mn_event_body`): each call appends a
numbered record to standard output, `emit #1 Transfer(i64,i64,i64)
topic=0x6607873a from=1 to=2 amount=50`, the topic being the FNV-1a hash of
the signature. `@emit(A, B)` lists the events a function can emit through
everything it calls (`TypeChecker_verify_emit`):

| Rule | Checked |
|------|---------|
| E1 | an event is a free, non-generic, non-async function with no result, an empty body, and integer, `bool` or `str` parameters; no two share a topic |
| E2 | every listed name is an event; the list is not empty |
| E3 | a function without `@emit`/`@contract` emits no event directly |
| E4 | a function with `@emit`/`@contract` emits, through its calls, exactly what it lists |

Calls are followed through free functions, not method calls. A `@contract`
(a free function) must also be `@deterministic` and have `@gas(N)` (C1),
cannot be re-entered before it returns (C2), and makes no call through a
function value (C3). Tests: `test_emit`, `test_emit_*_fail`,
`test_contract_*_fail`. Not done: indexed fields or an ABI encoding, a
receipt store, reentrancy through methods or trait objects.

### Typed symbols from run-time library loading

```fid
val libm: i64 = p_dl_load("libm.so.6");          // ucrtbase.dll on Windows
val sq: fn(f64) -> f64 = p_dl_find(libm, "sqrt");
println(int_to_str((sq(2.25) * 100.0) as i64));  // 150
```

The lookup takes the declared function type, whose parameters and result
must be C types (`TypeChecker_check_dl_sym`); calls through it are checked
against it. Lowering (`Lowerer_dl_fn_let_type`) makes a function value
marked `__fid_c_fnptr`, which C, pe_ir and nat_ir call as a plain C
function with no env. The interpreter loads libraries and finds symbols but
cannot call machine code through the binding (it stops with a message).
Only a `let`/`val` bound straight from the lookup becomes a C function
pointer; elsewhere write `p_dl_find(lib, name) as fn(..)`. Test:
`test_dlsym_typed_call.fd`. The builtins: [runtime.md](runtime.md).

### Taint flow and lock order

The rules and their tests are SR-18 to SR-21 and the taint rows of
[safety-rules.md](safety-rules.md); `@redundant`, `@partitioned(P)` and
`@serverless` are described there.

- **Taint flow** (`TypeChecker_verify_tainted`): a `@tainted` parameter's
  value must not reach a sink before a sanitizer, nor be returned. Taint
  follows variables, every expression form, stores into containers and
  fields, and calls into user functions (memoised per argument mask); loop
  bodies are walked twice. Sanitizers: `@sanitizer` functions and names such
  as `sql_escape`, `html_escape`, `shell_escape`, `path_normalize`,
  `sanitize`. Sinks: `@sink` functions, output, files, network, processes,
  SQL and HTML builders. Not tracked: control dependence (secrecy is
  `@secret`), closure bodies, impl methods, recursion past the first level.
- **Lock order** (`TypeChecker_verify_lock_order`): each function's summary
  holds the locks it takes and the edges "holding A, takes B"; a cycle among
  named locks (globals, parameters mapped to arguments, locals, fields) is
  reported with each edge's function and line. Lock calls: `p_mutex_lock`,
  `sync_mutex_lock`, the rwlock forms, `with_lock(m, f)`. A spawned call or
  `parallel` branch starts with no lock held; an unlock in `defer` holds the
  lock to the function's end. Not seen: locks through pointers, in
  collections, lock methods, other function values, a lock taken twice (the
  run-time deadlock detector covers that).

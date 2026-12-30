# Optimization

What `fid` does to make a program small or fast: the build modes, the IR
optimizer (compiler/iropt.fd, iropt_me.fd, ssa.fd, rules.fd, egraph.fd),
the language facts it relies on, loop vectorization, and how to turn each
part off. Where the optimizer sits in the pipeline:
[architecture.md](architecture.md). Every switch named here is listed in
[kill-switches.md](../verification/kill-switches.md); the commands in
[tool.md](tool.md). The machine layer's own passes (register allocation,
selection, layout) are in [machine-layer.md](machine-layer.md).

The examples are steps for `scripts/guide-check.py`:

    python scripts/guide-check.py --fid release/fid.exe --guide docs/reference/optimization.md

runs each `fid` block in a fresh directory and compares what it prints with
the "Output:" block after it.

## 1. The modes

A build is one of four modes. The default is the one to ship; the others
trade something for something.

| Mode | Command | Fides mid-end | C compiler | Native code | Gives up |
|------|---------|---------------|------------|-------------|----------|
| default | `fid ccompile f.fd -o f` / `fid emit f.fd -o f` | on for all paths | `-O2` (small), `-O1` (large >16 MB C), `-O0` only with `--cc-opt 0` | optimized | nothing: exact panic traces stay |
| debug | `--debug` | off (no iropt, rules or e-graph: SP13) | `-O0` | default code generation | speed of the program; builds fastest |
| size | `--size` | on, unrolling off | `-Os`, sections and linker GC | no loop alignment, no inline vector bodies (TG19) | some speed; outside profiling (below) |
| debug info | `-g` (with any mode) | on, named slots kept (OM134) | as the mode says | DWARF / PDB; a panic prints the failing frame's values (CE8) | some size |
| fast dev | `fid run f.fd --fast` | on, but `--no-pass inline,fold,dce,tailcall,gvn,licm,iv,promote,sccp,spec,devirt,gconst,dse,dalloca,tagcse,simplify,branchfold,branchfacts,ipcp,closuredevirt,hofspec,dynspec,fielddevirt,soleown,vecsroa` | `-O0` | default code generation | mid-end optimizations; builds 2-3x faster |

`--fast` sets `FID_IROPT_OFF` to disable the heavy mid-end passes so a
dev build compiles in about a third of the time. It is meant for iterative
editing; ship with the default mode or `--release`.

`--release` asks the C compiler for `-O2` explicitly (the default for
programs under 16 MB of C; larger programs get `-O1` unless `--cc-opt`
overrides). `--cc-opt 0|1|2|3|s` (or `FIDES_CC_OPT`) picks the C
compiler's level and wins over all of these; a program over 16 MB of C is
compiled at `-O1` unless told otherwise (gcc and clang take tens of
minutes on one that large at `-O2`).

On `ccompile` and `dump-c`, `--fid-opt off|fast|size|aggressive` chooses the
Fides-side level independently: `off` keeps every function without a mid-end,
`fast` (the default) prunes unreachable code, `size` also drops
profiling-only C metadata, and `aggressive` prunes and runs the mid-end.
`--fid-opt size` does not imply the C and linker flags of `--size`; `off`
rejects `--size` and `--iropt`. See [tool.md](tool.md#builds-and-caches).

`--fdo-profile <file>` passes `-fprofile-use=<file>` to gcc/clang on `ccompile`
for profile-guided optimization of the generated C code. This file is a
**C-toolchain profile** (for GCC, normally a `.gcda` file), not the text file
written by `fid run --profile`. Produce it with the C compiler's
`-fprofile-generate` workflow (`FIDES_CFLAGS` can carry those flags) and a
representative run of the compiled program. The Fides text profile instead
goes to `--profile-use <file>`, as described under Speed below. The two kinds
of profile can be used together: Fides profile data changes IR and C
generation, then GCC or Clang applies its own profile to that C.
`--fdo-profile` requires gcc, clang or zig cc (tcc and cl.exe are rejected).
The profile file name is part of the artifact cache key so different profile
arguments produce different binaries.

On `ccompile --inc`, `--lto` gives GCC, Clang and `zig cc` `-flto` for both
unit compilation and the final link, allowing cross-unit optimization. The
option participates in the object and artifact cache keys, so plain and LTO
objects cannot be mixed. TCC has no LTO: it prints a note and safely builds
ordinary units instead. `--lto` also works with `fid build --lto` for
whole-program C builds (not just `--inc`). Whole-program C builds need no
separate LTO flag.

The interpreter (`fid run`) has no modes: it runs the IR as lowered.

## 2. What every build does

These are on in every mode, `--debug` included, because they change
neither what a program prints nor its panics:

- **Reachability.** `fid emit` lowers only the functions reachable from
  `main` (compiler/reach.fd); entry-like annotations (`@export`,
  `@interrupt`, ...) are roots, property annotations (`@pure`,
  `@constant_time`, ...) are not (FC15). The C path emits only what the
  final live graph reaches: functions, prototypes, strings, globals, types
  and externs (`cg_compute_live`, OM31–OM37). For a closed executable, dyn
  dispatch starts from the types of `MakeDyn` operations, so an implementation
  never converted to a trait object does not retain its methods or layout.
  Libraries, exported/interrupt entry points, no-main modules, disabled
  pruning and register-all retain every implementation because an external
  caller may supply another receiver. Extern declarations and their headers
  use the same liveness decision; only live declarations contribute `PLINK`
  edges. `om35-dyn-pruning-check.sh` and `om36-extern-pruning-check.sh` cover
  the negative cases, open-entry fallbacks and live C callbacks.
- **Shared code.** Identical functions are folded on the machine layer
  after an exact compare (FC16), and generic instances share one body when
  their code is the same (mono).
- **Checks the compiler can prove.** A bounds or overflow check the range
  facts prove cannot fail is removed (compiler/checks.fd, section 7). The
  others stay in every mode: there is no unchecked mode.

## 3. Panics and traces

A panic prints its message and the logical call stack of Fides functions,
in every mode: the trace is built from the machine stack and the function
tables (`__p_fns`), not from per-call bookkeeping, so it costs no time
until something panics.

Create `overflow.fd`:

```fides
fn add(a: i64, b: i64) -> i64 {
    return a + b;
}

fn main() {
    println("before");
    val big: i64 = 9223372036854775807;
    println(add(big, 1));
}
```

`fid run overflow.fd` prints `before` on standard output, then on
standard error `Panic: Integer overflow on addition` with `add` and `main`
in the trace, and exits with status 1. (Not a checked step: the guide
checker counts a non-zero exit as a failed step.)

- `-g` adds each frame's local values to the trace on the native paths
  (CE8; `emit -g` on pe_ir, the Linux targets and `--nat`).
- A panic's message, place and frames are meant not to depend on the
  optimization mode. `ccompile --panic compact|minimal` (OM75) prints less
  on purpose: compact keeps each frame's function and file without the
  call-site rows, minimal prints the message and its line only; an unknown
  mode is refused. The three panic modes are tested by
  tests/tooling/om75-panic-modes-check.sh. Two things still change a trace
  (tests/tooling/om8-panic-modes-check.sh, OM8 and OM76): at `-O2` the C
  compiler inlines small functions, so a panic in one of them is reported
  in its caller, at that caller's call line; and under `--size`, which
  keeps a line table without the call-site rows, the caller frames are
  gone, and so is the place of a small panicking function.

### Observable panic contract and motion barriers (OM212)

The optimizer-facing contract is target-independent even though the runtimes
do not print byte-identical text. `compiler/opt_barriers.fd` defines the
three detail modes and the motion queries; generated C and store motion
consume those queries rather than maintaining separate truth tables.

| Build/mode | Panic place | Logical frames | Call-site lines |
|---|---|---|---|
| C `--panic full` (default) | message, file and line | function and file | yes when line rows are available |
| C `--panic compact` | message, file and line | function and file | no |
| C `--panic minimal` | message, file and line | none | no |
| `fid run` | message, file and line | function and file | yes |
| Native `emit` / `--nat` | message, file and line | function and file | according to the target's line metadata |

Columns are not part of any runtime panic-location contract. All modes print
on standard error and flush standard output before a process-ending panic.
The general formatting rules, including the `Panic: <message> at <file>:<line>
in <function>` form and backend-specific fallbacks, are in
[reference.md](reference.md) §8.2. In particular, the interpreter can include
overflow operands in its message; this is not a cross-backend byte-equality
promise.

Termination is control-flow behavior, not formatting. A panic in `main` (or
one propagated to it) ends the process with status 1. A panic confined to a
joined or detached task ends that task; awaiting propagates the same panic,
while a supervisor can observe it without propagation. Runtime/scheduler
panics are not confined. Backend coverage and the no-unwind rule remain those
of [reference.md](reference.md) §8.2 and [tasks.md](tasks.md) §Containment.

A transform must preserve the **first observable panic**, its message and
place, the frames required by the selected mode, prior output and termination.
It may not move an operation across explicit panic, checked overflow,
division/remainder by zero, bounds checks or another potential trap unless it
proves the same behavior. Source-line metadata is a barrier to motion even in
minimal mode: it can identify the panic itself, and full mode additionally
observes a caller's call-site line. Inlining must retain the required logical
frames; a physical frame disappearing is not by itself permission to change
the logical trace.

This is a conservative legality rule, not a claim that every existing pass is
already verified. The known C `-O2` and `--size` deviations listed above are
still open OM8 work. Explicit IR panics with source metadata lower to
`p_panic_ln`, so all three C modes retain the panic's own line; the focused
full/compact/minimal C probes exit 1 with the required place and frame detail.
`tests/tooling/om212_panic_observability_unit.fd` checks
the policy truth table, source-line/trapping barriers and exact message/stack
differentials for explicit panic, overflow and division around store motion;
its generated-C probes cover full, compact and minimal output. Pass-by-pass
line/stack/output/termination differentials for every pass and backend remain
required before OM212 is complete.

## 4. Size

Measure first. `python scripts/size-report.py` reads an executable (PE or
ELF) and its generated C and writes JSON and Markdown: sections, the
largest symbols, the runtime against generated code, metadata (OM1, OM5);
`--stats` on the C path also prints the panic tables' file names and
bytes (OM74).

`--size` on `ccompile` (OM81) is one mode: the C leaves out what only
outside profiling needs (the `FID_PROF` sampler and the `__p_prof_anchor`
that `fid profile --pid` finds a program by; both stay when the program
calls `p_prof_*` itself), the C compiler gets `-Os` and
`-ffunction-sections -fdata-sections`, and the linker drops unused
sections (`--gc-sections`, `-dead_strip` on macOS, `/Gy /Gw` with cl; tcc
has no such option). `--icf` additionally folds identical code
(`-Wl,--icf=safe`) on ELF targets; folding `__p_fns` would give two
functions one address which breaks panic trace attribution, so only
non-`__p_fns` functions are folded. On `emit`, `--size` is the machine
layer's: no loop alignment, no inline vector bodies, no unrolling.

Create `small.fd`:

```fides
fn main() {
    var total: i64 = 0;
    var i: i64 = 0;
    while i < 10 {
        total = total + i;
        i = i + 1;
    }
    println(total);
}
```

```bash
fid run small.fd
```

Output:

```
45
```

Built both ways (`fid ccompile small.fd -o small` and `fid ccompile
small.fd --size -o small-size`), the two print the same line; the second
is smaller. How much depends on the C compiler and the linker;
tests/tooling/om116-hello-size.sh measures it. For
tests/bootstrap/hello.fd on Windows x64 with `zig cc` (Dec 18):

| Build | bytes |
|-------|------:|
| `fid ccompile` before the pruning and GC work | 396,800 |
| `fid ccompile` | 166,912 |
| `fid ccompile --size` | 112,640 |
| `fid emit` | 221,543 |

The C shrinks too, and the cut has a measured part. For a program that
calls no `p_prof_*` builtin, `--size` writes 596,103 bytes of C against
619,196 (23,093 less: the profiler anchor and the `FID_PROF` sampler are
gone). A program that calls `p_prof_start`/`p_prof_stop` keeps both under
`--size`: 607,513 bytes of C and a 116,224-byte executable, so the sampler
costs 11,410 bytes of C and 3,584 of executable
(tests/tooling/om48-size-bytes-check.sh, Dec 18).

The call-site line table has a separate measurement with linker GC held on
and GCC at `-O2` in both builds (Dec 25,
`tests/tooling/om71-line-table-check.py`): 543 `P_L` assembly rows versus none
add 11,387 bytes of C, 8,008 bytes of ELF and 7,056 bytes of Berkeley-`size`
text. The raw `.text` section is 2,144 bytes smaller with the rows because the
surrounding code lays out differently; the table itself occupies the 8,424-byte
`__p_lt` section. There are no executable per-line stores. `--size` omits these
call-site rows, but its basic panic correctness is not yet complete: caller
frames are intentionally absent and the small-function panic-place failures
described under Panics and traces remain open.

Bare-metal primitives (port I/O, MSRs, page tables) are not declared in a
hosted program's C unless it calls one (OM47).

### Linker GC and symbols, per mode

| Mode | Function and data sections, linker GC | Symbol table |
|------|----------------------------------------|--------------|
| default | on where it pays (below) | kept |
| `--debug` | as the default | kept |
| `--release` | as the default (it only asks the C compiler for `-O2`) | kept |
| `--size` | always on | stripped (`-s`), unless the build has `-g` or `--debug` |

It pays on Linux, FreeBSD, OpenBSD and Android (`-ffunction-sections
-fdata-sections -Wl,--gc-sections`), on Windows with `zig cc` or with
clang on Microsoft's linker (`-Wl,/OPT:REF`), on macOS (`-Wl,-dead_strip`),
on WASI (`-Wl,--gc-sections`), and with MSVC's cl (`/Gy /Gw`, `/OPT:REF`).
It is not asked for with tcc, with GNU ld making a Windows executable
(MinGW gcc: measured, nothing gained), or for `--lib`. `FID_C_GC=0` turns
it off outside `--size`; `-v` prints what was applied. Stripping changes
no panic trace (traces name functions from the program's function table,
not from symbols), and is not done on Mach-O, with cl, or with clang's
MSVC driver.

`tests/tooling/om57-gc-metadata-check.sh` compares GC and non-GC nested and
spawned-thread panics, including their exit status, output and deep logical
frames; it also exercises the stack-overflow crash handler. On Linux x86_64
with GCC 13.3.0 (Dec 25), all comparisons passed and ELF inspection retained
`.eh_frame`, `__p_fns` and `__p_lt`. The PE `.pdata`/`.xdata` half remains to
be run with a Windows C toolchain.

`FIDES_CFLAGS` holds extra flags for the C compiler of a whole-program
build; they come first on its command line (the sanitizers of
`scripts/sanitize.sh` use it, and they keep `zig cc`'s UB sanitizer on,
which is otherwise turned off). They are part of the key of the artifact
a later whole-program build reuses, so one made with other flags is never
taken. They do not reach the units of `ccompile --inc`.

`-fstack-protector-strong` is on by default for gcc/clang/zig cc builds
(stack canary protection against stack buffer overflows). tcc and cl.exe
do not support it and are not given it. It cannot be disabled; use
`FIDES_CFLAGS=-fno-stack-protector` to remove it (not recommended).

## 5. Speed

The default mode is the fast one. Beyond it:

- **Profile-guided builds.** `fid run <program> --profile <file>` records which
  branches and blocks run (compiler/pgo.fd); `fid emit <program> --profile-use
  <profile>` lays out the cold ones last and weighs inlining by it
  (`FID_NAT_OFF=pgolayout`, `FID_IROPT_OFF=inlinepgo` turn those off).
  The pe_ir (Windows) backend respects `pgo_apply()`'s ordering instead of
  re-sorting function names alphabetically, so hot functions are placed
  first in PE executables. Globals are ordered by access frequency (sum of
  PGO call counts of every function that references them) rather than
  alphabetically when a profile is active. Branch hints use
  `__builtin_expect` for blocks the profile shows hot or cold. On the C path,
  `fid ccompile <program> --profile-use <profile>` (or `dump-c`) consumes the
  same Fides profile before C generation. This C-side use is experimental:
  tests/tooling/om87-profile-c-check.py checks the hints and unchanged
  behavior, but no runtime win is claimed. It is independent of, and may be
  combined with, the C-toolchain profile supplied by `--fdo-profile` above.
- **The target CPU.** `--cpu x86-64-v3|x86-64-v4|x86-64-v5` lets the machine layer
  use BMI1 and wider vectors; `--cpu cortex-m3|m4|m7` on the Thumb targets.
  Thumb-2 VFP (Cortex-M4F/M7F) now emits native `VADD.F64`, `VSUB.F64`,
  `VMUL.F64`, `VDIV.F64` through `nat_enc.fd`'s `vfp_dp`/`vfp_mov` instead
  of falling back to `__aeabi_d*` EABI helpers; f64 negation flips the sign
  bit directly.
- **Default IR optimizer on the C path.** `fid ccompile` and `dump-c` run the
  validated Fides mid-end before C generation by default. `--no-iropt` or
  `FID_C_IROPT=0` restores the old pipeline for A/B comparison; an explicit
  `--iropt` overrides `FID_C_IROPT=0`, while `--no-iropt` takes precedence over
  both. The passes use `FID_IROPT_ON`/`FID_IROPT_OFF` like the native paths.

- **Scalar slots and integer casts in generated C.** Without `-g`, a
  non-escaping integer, float or bool `alloca` whose loads and stores all use
  its declared type becomes an ordinary typed C local. A slot whose address
  escapes, whose accesses have another type, or which participates in drop,
  zeroization, persistence or secret handling keeps its memory representation.
  `-g` deliberately disables this promotion so debugger frames can name and
  address the locals. `tests/tooling/om61-scalar-slots-check.py` checks the
  generated forms, retained memory cases, behavior, size and runtime.

  Integer conversion emission has one explicit rule. For `IntExtend`,
  `IntTrunc` and `BitCast`, `FID_C_ON=castsame` permits a plain assignment only
  when the source and destination are integers with exactly the same C type. A
  conversion between different C types keeps its cast: in particular,
  narrowing and real extension are never removed by this rule. Bool, float and
  pointer conversions are outside it. Separately, the mid-end folds an
  extend/truncate round trip or a monotonic narrowing/extension chain only when
  the IR types prove that the result is unchanged; a mixed-sign chain without
  that proof stays. `tests/tooling/om64_cast_codegen_unit.fd` checks the C rule
  on hand-built IR, and `tests/tooling/om64-cast-codegen-check.py` also runs
  conversion-chain, narrowing, overflow and division differentials with the
  switch off and on.

- **SSE2 intrinsics on the C path.** `p_simd_add/sub/mul/div/dot/sum/scale`
  use `__builtin_ia32_addpd/subpd/mulpd/divpd` under
  `#if defined(__SSE2__) && defined(__x86_64__)`, processing two f64 lanes
  per instruction, with a scalar loop for the remainder and a scalar
  `#else` fallback. Pe_ir and the machine layer lower `p_simd_*` through
  their vector MIR (`NVK_FADD64`, `x64_vec`, `x64_vld`/`x64_vst`).
- **`@simd`** on a function asks for vectorization with relaxed cost
  limits ([language-extras.md](language-extras.md#simd)).
- **SLP vectorization.** `ime_slp()` runs by default (`FID_IROPT_OFF=slp`
  turns it off). Packs groups of 2-4 independent same-op f64 BinOps into
  packed `p_simd_*` calls: a splat (uniform operands) packs with
  `Vec_filled_typed`; heterogeneous operands gather with `Vec_new` +
  per-element `Vec_push`. Results are extracted back with `Vec_get` and
  all uses remapped.
- **Loop vectorization.** `ime_vec_loop_try()` runs by default
  (`FID_IROPT_OFF=vecloop` turns it off). Vectorizes simple counted loops
  over `Vec<f64>` elementwise ops (`a[i] = b[i] + c[i]`): packs up to 4
  lanes into a single `p_simd_*` call and leaves the remainder scalar. Also
  vectorizes `f64` reductions (`s = s + a[i]`) via `p_simd_sum(a)` when
  the loop bound equals `a.len()`. Scans back-edges for the induction
  variable, its `Vec_len` bound, and element loads/stores indexed by it.
- **SIMD vector types.** `stdlib/simd.fd` and `stdlib/simd_ext.fd` provide
  fixed-width vector types: `F64x2`, `F64x4` (2/4 f64 lanes) and
  `F32x4`, `F32x8` (4/8 f32 lanes). Elementwise add/sub/mul/div,
  comparisons, min/max, splat, gather, scatter, and `@`-style keyframe
  access are supported. Native backends lower these to SSE2/AVX2/NEON/RVV
  instructions; the C path and interpreter run elementwise loops.
- **Quantized inference.** `stdlib/quant.fd` and `stdlib/quant_ext.fd`
  provide INT8 quantization primitives: `p_quantize_q8`,
  `p_dequantize_q8`, `p_qmatmul`, `p_find_quant_params` for per-tensor
  quantization, plus `q8_conv2d`, `q8_add`, `q8_relu`, `q8_max_pool2d`,
  `q8_relu6`, `q8_linear` for small-model edge inference. Quantized types
  use `Vec<i64>` with scale/zero-point metadata.
- **Autograd.** `stdlib/autograd.fd` provides reverse-mode automatic
  differentiation for training neural networks. `Var` wraps a `Tensor`
  with gradient storage; ops (`add`, `sub`, `mul`, `matmul`, `relu`,
  `sigmoid`, `pow`, `sum`, `mean`, `div`, `pow`) record themselves on a
  global tape; `backward()` walks the tape in reverse calling each op's
  backward rule. SGD and Adam optimizers are provided.
- **ONNX import.** `stdlib/onnx_import.fd` provides ONNX model import:
  `onnx_load(path)` reads an ONNX `.onnx` file into `ModelProto`
  structures (`GraphProto`, `NodeProto`, `TensorProto`, `ValueInfoProto`),
  and `onnx_to_tensors` converts initializers to Fides tensors and nodes
  to Fides operations. ONNX protobuf message types (`TensorProto`,
  `NodeProto`, `GraphProto`, `ModelProto`, `ValueInfoProto`,
  `TensorTypeProto`, `TensorShapeProto`, `DimensionProto`,
  `OperatorSetIdProto`, `StringStringEntryProto`) are defined as Fides
  structs.
- **Stack allocation for small Vecs.** `Vec_filled_typed` with a buffer of at
  most `SMALLVEC_STACK_MAX` (4096) bytes keeps its buffer on the stack next
  to its header instead of the heap, and heap-allocates above that. Lowering
  selects `Vec_init_filled_at` and rewrites the drop to `Vec_drop_stackbuf`;
  that provenance, not a flag in `cap`, prevents the buffer from being freed.
  The existing five-word header and its ordinary positive capacity are
  unchanged. Applies on the C path through `Vec_init_filled_at` in lowering.
- **Escape analysis for owned values.** `escape.fd` `escape_check_owned()`
  tracks whether a local Box, Vec, str or HashMap escapes its function
  (stored to a global, returned, passed to spawn/thread/async, or passed to
  `p_vec_push`/`p_map_insert`/etc. as an element). Results are stored in
  `g_esc_owned_escape` and consulted via `esc_owned_escapes()`; they
  complement LF13's IR-level stack-header analysis (`lw_rc_stack_vecs_fn`,
  `lw_rc_stack_boxes_fn`, `lw_rc_stack_strs_fn` in `lower.fd`) which rewrites
  `Vec_new_typed`/`Vec_drop` into `Vec_init_typed`/`Vec_drop_inplace` on a
  stack header when the header never escapes.
- **Short string optimization (SSO) helpers.** `Vec_new_sso(data, len)`
  builds a Vec whose data word holds up to 7 inline bytes (`P_SSO_FLAG` in
  the cap word), with `Vec_is_sso`, `Vec_sso_data`, `Vec_sso_len`,
  `Vec_sso_byte`, `str_len_sso` and `byte_at_sso` readers. Lowering does
  not yet emit `Vec_new_sso` for string literals; the helpers exist for
  the runtime and for hand-written code.
- `fid explain f.fd [name]` prints which checks the optimizer removed and
  which it kept, and why (CP3); `fid explain f.fd --alloc` where a
  function allocates (CP2); `fid lint --perf` reports quadratic loop patterns,
  explicit whole-value copies of owned parameters, and ownership copies that
  source changes can avoid (CP9, OM214).

## 6. The IR optimizer

The mid-end runs on the native paths by default: pe_ir (`fid emit` on
Windows) runs `iropt_native_pe`; the machine layer runs `iropt_native`, then
`rules_run` (rules.fd) and `egraph_run` (egraph.fd); `fid wasm` runs
`iropt_native_wasm` (inline2 and unroll off unless `FID_IROPT_ON` names
them). `FID_PE_RULES=1` adds the rules and the e-graph on pe_ir. The C path
uses its environment-preserving `c` pipeline only with `--iropt` or
`FID_C_IROPT=1`. Every pass keeps the program's meaning; when in doubt it
does nothing. Only functions `main` reaches are optimized (`midreach`).

`fid explain f.fd --pipeline native|pe|c|wasm` prints the named pipeline's
ordered `pipeline-pass` rows, module/function scope, configured repetition,
the required and preserved invariants, the ordered passes inside `midend`, and
the enabled rule and e-graph rewrites. The driver and this description use
the same backend-explicit C allowlist and kill-switch query; describing a C
pipeline therefore cannot inherit a previous native run's policy state.
Named allocator creation, allocation and free carry `Alloc + Write`, while
statistics carry `Read`. A statistics call observes the allocation/free
sequence, so those calls are neither mergeable nor removable as dead pure
code. The accounting and invalid-handle contracts are in
[memory-model.md](memory-model.md) §Named allocators and observable accounting. Every pass requires and preserves
`values,cfg,terminators,memory-types`; module boundaries additionally check
`call-arity`. These names describe only what `irverify.fd` validates: value
definition/dominance, CFG targets, reachable-block terminators, Store's
float/word representation and direct-call argument counts. They do not claim
that this structural verifier proves ownership or panic semantics.
It reads the same `FID_IROPT_ON`, `FID_IROPT_OFF`, `FID_NAT_OFF`,
`FID_RULES_OFF` and `FID_EGRAPH_OFF` switches as a build. For example,
`--pipeline c` never lists `envtrim`, whose signature change the C ABI cannot
make; `--pipeline wasm` omits inline2 and unroll unless explicitly enabled.
The report lowers but does not optimize the input. The regression gate
`tests/tooling/om121-pipeline-check.py` compares its native rows with
`FID_IROPT_STATS=order` from an actual `fid opt` run.

`fid opt <file> --pipeline native|pe|c|wasm` runs the selected description and
prints the resulting IR; the default is `native`. The C and Wasm entries apply
the same ABI and pass-default choices as their real code generators. An unknown
pipeline is rejected rather than silently running native.

### C pass safety audit (OM22)

`opt_c_pass_class` in `compiler/opt_policy.fd` is the single audit and
enforcement point. It returns `safe`, `unsafe:<reason>`, or `unknown`; only
`safe` is admitted to the C pipeline, including under `FID_IROPT_ON=all`.
The current safe set is: `midreach`, `midend`, `irocache`, `fold`, `simplify`,
`branchfold`, `branchfacts`, `sccp`, `promote`, `dse`, `dce`, `dalloca`,
`tagcse`, `gvn`, `deadf`, `icf`, `inline`, `inline2`, `inlineclo`,
`closuredevirt`, `hofspec`, `dynspec`, `fielddevirt`, `devirt`, `gconst`,
`ipcp`, `spec`, `quietcall`, `guardcall`, `nowritecall`, `callfacts`, `lendref`,
`paramrange`, `licm`, `iv`, `version`, `rotate`, `vsafecall`, `loops`, `sra`,
`loadhoist`, `forward`, `storesink`, `matchfacts`, `unroll`, `linear`,
`placefwd`, `vecdata`, `soleown`, `vecsroa`, `ssa`, `ssaexit`, `licmguard`,
`joinfwd`, `cfgcanon`, and `jumpthread`. Classification permits a pass; it does
not make an otherwise opt-in pass run by default.

`envtrim` is `unsafe:c-abi-environment` because C retains the synthetic
environment word in its uniform ABI. `tailcall`, `mirfold`, and `peephole` are
`unsafe:target-specific`. Every other name—including `licmcall`, `retrange`,
and `vecalias` until separately audited—is `unknown` and denied, not silently
allowed. `tests/tooling/om22_c_policy_unit.fd` checks this fallback, every
classified row in the emitted C pipeline, the unsafe exclusions, and native's
retention of `licmcall`; both default and all-opt-in runs pass.

`fid opt <file> --generics` additionally writes generic-instance provenance and
cost rows to stderr, leaving the optimized IR on stdout unchanged. Each instance
records the originally requested generic (including `Struct::method` origins),
its type arguments in declaration order, its before/after IR instruction counts,
and whether it survived or was pruned. `generic-origin` rows aggregate instance
counts and instruction deltas by source generic. A specialization keeps the
origin and arguments of the request that selected it. These sizes measure IR
instructions, not native machine-code bytes. Provenance is preserved by IR
serialization, translation-validation snapshots and the optimizer memo key;
`tests/tooling/om128-generic-provenance-check.py` also exercises cold and warm
lowered-IR and optimizer caches.

For C/native parity, `tests/tooling/om188-parity-report.py` runs both named
pipelines on the same lowered module with `envtrim` disabled in both. This is
necessary because C retains its uniform environment-word ABI. The report
compares pass activity, per-pass instruction deltas, complete normalized IR,
and per-function IR operation counts. It separately builds and disassembles
both linked images. Their instruction totals include different runtime
implementations—native merges IR runtime functions while C links its
handwritten runtime—so unequal final totals alone are not optimizer defects.
`--check` fails on unexplained IR/pass differences or build/disassembly errors;
`tests/opt/parity-notes.txt` records specific intentional differences.

### Arithmetic semantics, ranges and narrow conversions (OM123/OM143/OM170)

`compiler/opt_semantics.fd` is the shared arithmetic-semantics lattice. It
classifies an operation as Checked, Wrapping, UncheckedProven or PoisonFree
from the function's `@wrapping` contract, the shared unchecked proof and the
operation's own traps. DCE and simplification consume this classification:
removing dead checked arithmetic would remove a panic, while poison-free bit
operations and unused wrapping add/sub/mul are removable. Overflow-free does
not mean trap-free: division/remainder by zero and invalid shift amounts stay
observable in every mode. `tests/tooling/om123_arithmetic_semantics_unit.fd`
executes the lattice and its consumers; the four-backend differential gate is
`tests/tooling/om123-arithmetic-backends-check.sh`.

`compiler/opt_range.fd` provides conservative inclusive integer intervals.
Constants, joins, add/sub, conversions, negation, nonnegative bit-AND and
comparison verdicts are represented; an operation whose mathematical result
crosses its fixed-width result boundary becomes unknown rather than assuming
wrap or panic behavior. Loop-phi propagation and multiplication ranges are
not implemented. Bounds proofs, comparison folding and conversion
simplification use the same intervals.

Simplification collapses same-signedness conversion chains and the pattern
`trunc(binop(extend(x), extend(y)))` only under an explicit width and panic
rule. Bit AND/OR/XOR are exact at the narrow width. Add/sub/mul move there in
wrapping functions; checked add/sub additionally require the narrow operands'
range result to fit the narrow type. A proof that only the wide operation is
unchecked is insufficient: a checked narrow operation could introduce a new
panic. Division, remainder, shifts and mixed-signedness patterns remain
unchanged. `om170_narrow_arithmetic_unit.fd` covers the structural positives
and negatives, and `tests/midend/om170_narrow_arithmetic.fd` exhausts i8/u8
pairs and i16/u16 values against directed constants for six operations.

### Join forwarding and store motion (OM136/OM137)

Opt-in `joinfwd` replaces a load before any store in a join block when every
predecessor's last store to that plain local is the same SSA value and its
definition dominates the load. Conflicting or missing incoming stores remain
memory-based. `tests/midend/joinfwd.fd` checks the exact IR and the positive
and negative CFG shapes.

Opt-in `storesink` moves whole-value scalar stack stores toward their reads
within one block. It admits only slots whose uses are direct loads/stores;
escaped or derived addresses, ownership/drop/persist operations, debug or
secret metadata, zeroization and constant-time frames are barriers. A store
never crosses a call, source line, region/CFG boundary or potentially trapping
operation. `om137_store_sink_unit.fd` checks motion and its negative cases;
`om212_panic_observability_unit.fd` compares explicit panic, checked overflow
and division-by-zero behavior around the real pass. Stores do not yet move
between blocks.

### Closure direct calls (OM153)

`closuredevirt` resolves a CallPtr through a locally known closure environment
to a direct call, including environments reached through local slots and
`Clos_dup`. A non-escaping environment can become stack storage only when the
callee uses its environment for field access alone. Reassigned slots with
multiple possible targets, returned or higher-order environments, and other
unresolved shapes retain generic dispatch. Direct-call conversion does not
change the capture layout or drop protocol. The focused gate
`tests/tooling/om153-closure-devirt-check.py` checks direct and residual
indirect IR; its runtime fixture covers captured, copied, reassigned and
escaping closures under native leak checking.

### Ownership verification and leak modes (OM156/OM167)

`compiler/ownership.fd` writes the ownership transition matrix as executable
states and transitions: Owned, Shared, Borrowed, Raw, Moved and Dropped across
copy, share, lend, adopt, move and drop. The state returned by a transition is
the source handle's state. `om156_ownership_transition_unit.fd` exercises the
matrix and call classification.

`FID_OWN_VERIFY=1` enables an additional, deliberately scoped IR check. For
scalar runtime handles it checks drop arity, rejects literal/null drops, and
reports definite use-after-drop and double-drop with function, instruction and
SSA-value details. It does not prove the complete type-level ownership
contract: lowered `str` and `&str` share a representation, loads do not say
whether they borrow or move, and aggregate `__own_drop_<i>` slot state needs
memory/alias tracking. Runtime implementation functions that manually mirror
counted words are excluded. `test_ownverify_negative.fd` checks useful
use-after-drop and double-drop diagnostics and a valid control.

Leak bookkeeping is an explicit instrumented mode, not ordinary execution.
Generated C activates `P_LEAKS` only for leak checking; that selects the
recording allocator through `P_MEMCHECK`. Ordinary generated C has no active
`P_LEAKS`, and the native runtimes select their leak allocators only under
`--leaks`. Ordinary and instrumented program output must agree, but only the
latter prints a report. `tests/tooling/om167-leak-modes-check.sh` checks clean
teardown on C, pe_ir and the machine layer and exact outstanding-block
accounting on a directed leaky program.

### Order (`iropt_native`)

1. **Module passes before inlining:** `closuredevirt` (a closure call on a
   known environment becomes a direct call), `hofspec` (higher-order
   functions cloned per closure), `dynspec` (a function cloned per
   concrete type of a `dyn` argument), `fielddevirt` (a trait or closure
   call on a field every store of which stores one target), then
   `soleown` / `vecsroa` (default-on since Dec 24).
2. **Inlining:** `inline` (small single-block callees, up to
   `IRO_INLINE_MAX` instructions), then `inline2` (bottom-up across
   functions; when it is off, `inlineclo` inlines once-called closures).
   Inline limits can be tuned with `--fid-inline-limits
   <max,once,caller,sites,flat,bonus,growth,growmin,slack>` or the
   `FID_INLINE2_LIMITS` env var (comma-separated `key=value` pairs).
   The limits: `max` (default 60), `once` (default 400), `caller`
   (default 4000), `sites` (default 64), `flat` (default 24), `bonus`
   (default 8, per constant argument), `growth` (default 40 percent),
   `growmin` (default 600), `slack` (default 300).
3. **Whole-program passes** (need `main`): the internal calling
   convention is marked (`iro_conv_mark`, [register-allocation.md](register-allocation.md#argument-registers-ra7-ra3));
   `envtrim` (unused `__env` parameters dropped), `ipcp` (opt-in),
   `spec` (hot constant arguments get specialized clones), `gconst`
   (never-written globals fold to their initializer), `paramrange` /
   `retrange` (section 7, LF10), the effect masks (`licmcall`,
   `quietcall`, `guardcall`, `nowritecall`) and `lendref` (section 7,
   LF2).
4. **Per function**, on what `main` reaches: iropt_me's restructuring
   passes (`sra`, `loops`, `unroll`, `loadhoist`, `licmguard`, `forward`,
   opt-in `storesink`, `matchfacts`, `vecdata`, `ssa` + `ssaexit`, `linear`,
   `placefwd`, ...),   then `fold`, `simplify`, `branchfold`, `branchfacts`, `sccp`,
   `promote` (retired where `ssa` runs), `devirt`, `closuredevirt`, `dse`,
   dead calls, `dce`, `dalloca`, `tailcall`, `gvn`, `tagcse`, `licm`,
   `iv`, `version` (loop versioning) and `rotate`.
5. **After:** `icf` (functions with the same IR called through the first),
   `deadf` (functions and globals optimization made unreachable),
   `vsafecall` (functions that leave every Vec of their caller as it was,
   for the backend's counted-loop proof) and the library-facts file.
6. **pe_ir only:** `vecguard` (a loop over lists is copied behind one test of
   the lists' headers; the copy keeps its bounds checks).

`FID_IROPT_STATS=1` prints a cost/benefit row per pass (`=order`: the order
passes first ran). Each row contains its aggregate compile time and call count,
net instructions removed and added over all invocations, and `peak-rss`, the
largest resident-memory size sampled immediately before or after an invocation
of that pass. The memory field is per-pass boundary evidence, not a claim that
all process memory was allocated by that pass; it is `-1` where the OS provides
no resident-size query. Timing and RSS naturally vary with the host. CI uses
`tests/tooling/om125-pass-effectiveness-check.py` to compare the deterministic
pass order, call counts and instruction deltas, validate the measurement
fields, and prove that reporting does not change optimized IR. Module passes
such as `spec` and hand-timed function passes use the same counters as the
ordinary per-function passes. `fid emit --time` prints the time per pass.

### Defaults

On by default: every iropt.fd pass named above except the opt-in ones,
and iropt_me.fd's `IME_DEFAULT_ON` list (`loops`, `sra`, `loadhoist`,
`forward`, `matchfacts`, `inline2`, `inlineclo`, `lendref`, `unroll`,
`linear`, `placefwd`, `vecalias`, `version`, `ssa`, `ssaexit`,
`licmguard`, `vecdata`, and since Dec 24 `vecloop`, `slp`, `soleown` and
`vecsroa`). `FID_IROPT_OFF=<a,b>` (or `--no-pass=<a,b>`) turns any of
them off.

Opt-in, on only when `FID_IROPT_ON=<a,b>` (or `all`) names them:
`switch`, `ivsr`, `rotate`, `storesink`, `branchfold`, `ipcp`, `simplify`
and a named `promote`. An opt-in pass is unfinished work: it
graduates under the checklist of section 7 or is retired. Why some stayed
off: [miscompile-log.md](../verification/miscompile-log.md) (M9 ipcp and
`&mut Vec`, M10 dead-function elimination and runtime aliases, M11
envtrim).

### Rules and the e-graph (machine layer)

- **rules.fd**: integer rewrite rules kept as data (`ru_rules`), each
  proved by z3 (`fid test-rules --smt`, `scripts/rules-smt.sh`);
  `FID_RULES_OFF=<index>,...|all` turns single rules off. `purecse`
  merges calls to pure and read-only functions under dominance and write
  barriers (`ru_pure_cse`, using `iro_effect_masks`: each function's
  effects joined with its callees'); `readcse` extends it to reads.
  `FID_RULE_STATS=1` counts hits. Switches: `FID_NAT_OFF=rules,purecse,readcse`.
- **egraph.fd**: store-to-load forwarding for locals (`forward`), an
  e-graph over each function's pure values with placement (`egplace`)
  and the side-effect skeleton (`egskel`). `FID_EGRAPH_OFF=<family>,...`
  turns rule families off; `FID_EGRAPH_STATS=1` counts. Switches:
  `FID_NAT_OFF=egraph,forward,egskel,egplace`. `FID_EGRAPH_MAX_NODES=<n>`,
  `FID_EGRAPH_MAX_WORK=<n>` and `FID_EGRAPH_MAX_ROUNDS=<n>` (proposal 0011,
  OM216) are the run's ceilings of a function's e-graph, over the
  `EG_MAX_NODES` / `EG_MAX_WORK` / `EG_MAX_ROUNDS` constants. Zero rounds
  skips saturation and still extracts the seeded graph. `FID_EGRAPH_STATS=1`
  also reports extraction iterations and functions that hit the extraction cap.

### The pass memo and library facts

- **Memo** (`FID_IROCACHE`, on by default for `fid emit -o <output>`): a
  function whose IR, the IR of everything it calls and the switches match
  an earlier build gets what the passes made of it then. Off with
  `FID_IROPT_STATS`, `--validate`, remarks, a profile or
  `FID_LIBFACTS_IN`; `FID_IROCACHE_VERIFY` runs the passes anyway and
  compares.
- **Library facts** (WP20): `FID_LIBFACTS=<path>` writes

  ```text
  # fid-facts 1
  fn <name> params=<N> effects=<csv> [conv=internal] [@crashfree] ...
  ext <name> mask=<clobber-bitset> size=<bytes>
  ```

  (`fn` lines from iropt.fd, `ext` lines from the machine layer).
  `FID_LIBFACTS_IN=<path>` reads one: `fn` effects let the rules merge
  calls to functions outside the module, `ext` masks feed IPRA. A file
  without the version header is rejected whole.

## 7. Language facts the optimizer uses

Fides promises things C does not: a reference cannot escape, a value has
one owner, a counted loop's index is in bounds. Each fact below says what
the optimizer assumes, which rule makes it true, where the code is, and
the test that fails if the rule stops holding. A fact is listed only once
its rule exists (llvm-roadmap Track LF). The governing invariant — a
check disappears only through a proved fact — is
[the safe-fast contract](safety-rules.md#the-safe-fast-contract).

| Fact | Guaranteed by | Used in | Breaks |
|------|---------------|---------|--------|
| A reference never outlives its target; storage requires a lifetime-parameter struct, returned references are tied to inputs, and references are not sent to tasks (LF2) | the escape check, `escape.fd` | reasoning about loads through references | `test_escape_*_fail.fd`, `test_free_escape.fd` |
| `v.get(i)` / `v.set(i, x)` inside `while i < v.len()` or `for i in 0..v.len()` is in bounds (LF7) | the counted-loop analysis, `checks.fd` `peir_counted_loop` | bounds checks dropped (C, native) | `test_counted_loop.fd` |
| `Vec_len(v)` result is >= 0 (LF20) | range analysis, `checks.fd` `peir_range_ops` (Vec_len results marked [0, MAX]) | negative-index checks dropped when `Vec_len(v)` is passed as a parameter argument (LF10) | `test_counted_loop.fd` |
| `Vec_len(v)` result is >= 0 (LF20) | range analysis, `checks.fd` `peir_range_ops` (Vec_len results marked [0, MAX]) | negative-index checks dropped when `Vec_len(v)` is passed as a parameter argument (LF10) | `test_counted_loop.fd` |
| An add, sub or mul whose operands' ranges keep the result inside i64 cannot overflow (LF8) | integer ranges, `checks.fd` `peir_range_ops` | overflow checks dropped (C, native) | `test_opt_ranges.fd`, `test_opt_ranges_pop_fail.fd` |
| Inside a block entered only from a branch on `x < n`, `x <= n - 1`; the fact holds through single-entry jumps, through unrelated branches, and after a join all of whose ways in carry a fact on the same value (LF9) | `checks.fd` `peir_range_refine`, `peir_range_scan`, `peir_edge_fact`, `peir_join_fact` (a store to the local ends its fact) | as LF8 (`FID_IROPT_OFF=rangejoin`: no join facts) | `test_opt_ranges.fd`, `test_midend_range_join.fd`, `test_midend_range_join_fail.fd` |
| A widened `u8`/`i16`/... value lies in its type's range (LF12) | `checks.fd` `peir_type_range` | as LF8 | `test_opt_ranges.fd` |
| A Vec only ever filled with `Vec::filled(n, x)` and never shortened has at least `n` elements (LF8) | `checks.fd` `peir_filled_vecs` / `peir_filled_lengths` | bounds checks dropped | `test_vec_filled.fd`, `bench/fides/sieve.fd` |
| A value has one owner, dropped at its scope's end; reading borrows (LF15) | the ownership lowering, `lower.fd` "Ownership" | a share or count immediately undone is not made: dup-drop pairs, Vecs or maps shared only to be read, across blocks, joins and loops for read-only copies (`LOWER_CANCEL_*`; [compiler-internals.md](compiler-internals.md)) | `tests/leaks/*.fd` (`scripts/leak-check.sh`), `tests/rc_cancel/check.sh` |
| A string variable only ever assigned literals holds nothing counted (LF17) | literals are `[P_STR_STATIC][len]`; `Str_dup`/`Str_drop` leave them alone | its counts and drop removed (`LOWER_LITERAL_SLOTS`) | `tests/leaks/ownership.fd` |
| A local Vec whose value only reaches core's Vec functions never leaves its function (LF13) | every keep of a Vec goes through `Vec_share`; the pass checks every store and use of the slot (`lw_rc_stack_vecs_fn`) | its header lives on the stack (`LOWER_STACK_VECS`) | `test_vec_filled.fd`, `tests/leaks/value_semantics.fd` |
| A `@constant_time` function's code is checked by the backend (LF18) | `pe_ir.fd` `peir_ct_check`, `nat_ir.fd` `ng_ct_check` | iropt never inlines a `@constant_time` function into one without the annotation and never lowers switches in one | `test_midend_ct_inline.fd`, `test_constant_time_*_fail.fd` |
| A `@zeroize` local's clearing store is kept (LF19) | the lowering emits it at scope exit; `dse` never touches `zeroize_locals`; rules and the e-graph never remove a store | dead-store elimination skips it | `test_return_order.fd` |
| A call to a function that, with everything it calls, reads, writes, allocates and prints nothing gives the same value for the same arguments (WP9, OP25) | computed from the IR, not trusted from annotations: `iro_effect_masks` (a fixpoint over the call graph) | merged under dominance (`ru_pure_cse`); moved out of a loop's header when only quiet instructions precede it (`FID_IROPT_OFF=licmcall`) | `test_midend_effects_deep.fd`, `test_midend_licm_header.fd`, `test_midend_licm_header_fail.fd` |
| A place behind a `&mut` parameter is reached through no other live name; a `&` parameter's place is never written (LF1); what a parameter refers to is never one of the function's own locals (LF2); a local whose address only reaches loads, stores, field addresses or calls that lend it onward overlaps nothing else (`lendref`) | the borrow checker and the escape check; the lowering marks reference parameters (`borrow_kind`). An unmarked pointer parameter is unknown (kind 0): a raw pointer carries no borrow rule | the alias query `ime_addr` / `ime_may_alias`: `loadhoist`, `forward`, `matchfacts`, `linear`, `dse`; `vecalias` extends it to an owned `Vec<i64>`'s buffer (LF3) | `tests/tooling/lendref-check.sh`, `tests/tooling/vecalias-check.sh` |
| In a function only direct internal calls reach, an i64 parameter starts at the join of its arguments' ranges, and its i64 result at the join of its returns' (LF10) | whole-program visibility: `checks.fd` `peir_note_param_ranges`, `peir_ret_join` (two rounds, sound for recursion); `Vec_len(v)` results are marked `[0, MAX]` (LF20) so a parameter receiving `Vec_len(x)` starts at `[0, MAX]` | range analysis as LF8 (`FID_IROPT_OFF=paramrange`, `retrange`) | `test_midend_range_args.fd`, `test_midend_param_range_fail.fd`, `tests/tooling/param-range-check.sh` |
| A versioned loop's fast copy needs one bounds test before the loop (LF11, ME25) | `checks.fd` `peir_entry_guard`, `iropt.fd` `iro_version`; the Vec's slot must not be re-stored between its `len` and the loop | bounds checks hoisted in the fast copy (`FID_IROPT_OFF=version`) | `tests/tooling/version-default-check.sh`, `test_version_negstart_fail.fd` |

### Security-annotation transform contract (OM207/OM208)

The source checker, residual-IR checker and native machine checker form
successive barriers; an earlier pass may not rewrite a forbidden shape into
one that a later checker no longer recognizes. The shared policy entry points
are `opt_transform_allowed` and `opt_code_copy_allowed` in
`compiler/opt_barriers.fd`.

- **Secret-dependent control flow:** do not introduce, duplicate, merge or
  substitute a branch, switch, select, short-circuit operation or loop bound
  whose condition depends on a secret. Source checking rejects these shapes;
  `peir_ct_check` rejects a residual secret `Branch`, and the native machine
  check independently rejects secret conditional branches. Public loop
  counters and trap-only overflow/bounds checks remain legal.
- **Secret-dependent division:** do not replace a checked division with a
  variable-latency integer or floating-point division/remainder involving a
  secret. The signed-constant-divisor strength reduction is allowed only in
  the existing case where the backend emits fixed-latency multiplication.
- **Secret-dependent memory indexing:** do not turn a secret value into a
  memory index or hide such an index behind address arithmetic. The source
  checker rejects it with E098; later address simplification must preserve
  that proof obligation rather than make the value appear independent.
- **Instruction substitution:** arithmetic, compare, conversion and call
  rewriting must preserve the checked constant-time instruction domain.
  Resolving a function value to a direct call is legal only when every
  selected target is itself `@constant_time`; any residual `CallPtr` or
  `DynCall` is rejected, not excused because its current arguments look safe.
- **Secret/sensitive values:** dead-store removal, rematerialization and
  memory rewriting are forbidden. Copying an annotated callee body is legal
  only into an equally annotated caller, so validation and frame wiping
  cannot be escaped by inlining.
- **Zeroize values:** their clearing stores, dead-store barriers and copy
  restrictions are mandatory. A zeroizing callee is not inlined. Register
  allocation may spill only inside the verified/wiped annotated frame; no
  pass may create a residual copy in an unverified caller or backend-owned
  storage.

`tests/tooling/om207_transform_barrier_unit.fd` checks the central policy,
`om207_residual_ct_unit.fd` checks residual IR, and `scripts/pe-ct-check.sh`
checks native output after optimization. The residual-copy validator required
by OM208 is still separate work; this contract does not claim that validator
exists.

**Adding a fact:** the rule comes first (a check that rejects programs
breaking it, or a lowering that makes it true by construction); then a
test that fails when the rule is broken; then a switch to turn the use off
(`LOWER_*`, `FID_IROPT_OFF`, `FID_NAT_OFF`).

**Graduating a pass to on by default** needs all of: a positive and a
negative test; its kill switch here and in kill-switches.md; the full
suite with the pass on and off, compared test by test on every backend
that runs it; the leak gate and the checked-alloc programs unchanged; a
before/after row in [docs/benchmarks.md](../benchmarks.md) on the work
set (no measurable gain: it stays off, with the reason recorded); every
miscompile it ever caused in the miscompile log with a regression test.

**Not carried yet:** relational facts through function boundaries (`i <
v.len()` of a parameter Vec: LF10 carries intervals only, LF20 marks
`Vec_len(v)` results as `[0, MAX]`); range facts
that need a relation over a back edge (the sieve's `m < n`);
interprocedural check hoisting.

## 8. Loop vectorization

The machine layer (`emit` for Linux, macOS and `--nat`; nat_ir.fd section
"OP22", `ng_vz_*`) turns counted loops over `Vec<i64>` / `Vec<f64>`
elements into a vector loop followed by the original loop for the
iterations left over, using the vector MIR of
[machine-layer.md](machine-layer.md#vector-operations-tg11-op21).
`fid run`, the C path and pe_ir use `p_simd_*` calls emitted by
`ime_vec_loop_try()` (runs by default; `FID_IROPT_OFF=vecloop` turns it
off), which processes up to 4 lanes per SIMD instruction.

The C path now emits real SSE2 intrinsics for `p_simd_add/sub/mul/div/dot/sum/scale`
(compiler/codegen_c.fd), guarded by `__SSE2__ && __x86_64__`, with a scalar
`#else` fallback.

A loop is taken when its header compares an `i64` counter `i < n`
(signed, `n` invariant) and its body (one to four blocks in a chain)
holds only: element reads `v.get(i)` of Vecs that do not change in the
loop; lane arithmetic on them and on invariants (`f64` `+ - * /`; `i64`
`& | ^`, and `+ -` only where they wrap: a `@wrapping` function, or
checks.fd proved no overflow); element writes `v.set(i, x)` after every
read; at most one reduction `s = s op lane` into an `i64` local (`^ | &`
or a wrapping `+`; never an `f64` sum on the machine layer, whose rounding
would change; the C path's `ime_vec_loop_try` now also vectorizes `f64`
reductions `s = s + a[i]` via `p_simd_sum(a)` when `n == a.len()`); and
`i = i + 1`. Every access is at index `i`, so iterations never touch the
same element, even when two Vecs are one.

Left alone: a checked `i64` `+`/`-` (except under `@simd`, which takes
them after a run-time pre-scan and unrolls twice), an `f64` accumulator
on the machine layer, a read after a write, the counter in the arithmetic,
an index other than `i`, a call other than the element accesses and
`Vec_len`, more than 16 live vector values.

Before the vector loop, run-time checks (`i >= 0`, `n >= lanes`, each
Vec of 8-byte words with length at least `n`, each written Vec unshared
and owning no elements) send the loop down the scalar path when one
fails; when they hold, no iteration can fail a bounds check. Vectors are
16 bytes (SSE2, NEON, RVV with `--cpu rv64gcv` or `rva23u64`), 32 bytes
under AVX2 (`--cpu x86-64-v3|v4|v5`) unless the loop has a reduction. The
vectorizer assigns its own four vector registers; a loop needing more
keeps values in frame slots (`FID_NAT_OFF=vzspill`: such a loop stays
scalar).

- `FID_NAT_OFF=vectorize`: no loop is vectorized (`simd` is the simd
  module's intrinsics, not this).
- `fid emit <file> --stats` or `FID_NAT_ON=vzdump`: one `[vectorize]`
  line per counted loop on stderr, taken or not, with the reason.
- `FID_NAT_DUMP=<fn>`: the machine IR, with `vld`, `vbin`, `vst`,
  `vsplat`, `vlane`, `vend`.
- Tests: tests/bootstrap/test_vectorize.fd; tests/nattools/vectorize_check.sh,
  vectorize_spill_check.sh, vectorize_bench.sh.

Not done: an allocator-assigned vector register class; reductions under
AVX2; `f64` reductions (only with a reassociation flag); integer `*`;
`f32` lanes; strides and offsets other than `i`; counters stepping by
more than 1; conditions in the body; vectorization on pe_ir and C beyond
the `p_simd_*` call emission.

## 9. Escape hatches

When an optimization is suspected, turn it off and compare. Each switch
changes the output of the compiler only, never the meaning of the program,
so a different result is a bug in the switched-off part
([miscompile-log.md](../verification/miscompile-log.md) says how to file
it).

| To get | Use |
|--------|-----|
| no mid-end at all | `--debug` (or `--no-opt` on `emit`) |
| one mid-end pass off | `--no-pass=<name>` or `FID_IROPT_OFF=<name>` (e.g. `inline`, `licm`, `promote`, `rangejoin`) |
| one machine-layer pass off | `FID_NAT_OFF=<name>` (e.g. `split`, `coalesce`, `fold`, `fregs`, `vectorize`, `rules`, `egraph`) |
| one pe_ir pass off | `FID_PE_OFF=<name>` (e.g. `ra`, `tail`, `layout`) |
| every function lowered, not only the reachable | `FID_LOWER_ALL=1` |
| whole-program C (no pruning) | `FID_C_PRUNE=0`, `FID_C_REACH=0` |
| every C function kept and registered for lookup by name | `FID_C_REGISTER_ALL=1` (OM31) |
| what pruning dropped | `FID_C_PRUNE_DIAG=1` (`[c-prune] dropped: <name>`) |
| the IR verifier and the allocation checker on every build | `FID_VERIFY=1` |
| every mid-end pass checked by translation validation | `--validate` (compiler/tv.fd, VF6) |

The pruning switches are part of the build cache's key, so switching one
does not reuse a build made without it.

## 10. Dynamic lookup

A function is reachable when a call names it. A function reached only by
its name at run time (a string given to a lookup) is not: pruning removes
it. A program that looks functions up by name must keep them:

- export it (`@export`), which makes it a root on every path (since Dec 30,
  BG520, also for the validated mid-end's dead-function elimination, which
  dropped the exports of a library built with `fid ccompile --lib`;
  `tests/tooling/om9-dynamic-reach-check.sh` holds the roots);
- or build with `FID_C_REGISTER_ALL=1` on the C path, which keeps and
  registers every function (larger).

A missing callee is a build error that names the function and the edge
that was expected (OM114), not a wrong result at run time.

## 11. Limitations

- `--fid-opt off|fast|size|aggressive` is a C-path level, not a general
  mid-end `-O` pipeline for every backend; individual passes are still
  switched one by one.
- `--panic compact|minimal` (OM75) is checked by
  tests/tooling/om75-panic-modes-check.sh, on the C path; the smaller line
  table of `--size` (OM76) is run by the size mode of
  tests/tooling/om8-panic-modes-check.sh, which fails there today (OM8),
  and the suite's own tests all run with `--panic full`.
- `FID_C_REGISTER_ALL`, the `--size` profiling cut and the dropped-function
  list are recent: completed entries are in
  docs/roadmap/done/optimisation-roadmap.md and remaining work in
  docs/roadmap/optimisation-roadmap.md.

## 11. Hot reload (`fid run --watch`)

`fid run --watch <file.fd>` keeps the interpreter alive and reloads the module on
source change (in-process hot reload). On every change to the source file
(default check every 500 ms, `--watch-interval N` overrides), `fid` recompiles
the file and reloads its functions into the running interpreter, preserving
memory, globals, and persist state. The first definition wins when functions
with the same name appear in both old and new modules.

```
fid run example.fd --watch --watch-interval 200
```

Useful for rapid iteration: edit the source, save, and the running program
picks up the change without restarting. Does not change program semantics;
output is identical to running `fid run` again after each edit.

## 12. Locals on the stack (LF13)

A value that never leaves its function does not need the heap. After
ownership has placed every drop, the lowering (`compiler/lower.fd`) moves four
kinds of local onto the stack. A value qualifies only if every use of it, and
of its slot, is one the pass knows to be safe (anything else, such as a store
elsewhere, a return, a copy or an unknown call, leaves it on the heap: a miss
costs speed, never correctness). Each pass needs core's entry points in the
"Creation" column; with one missing, it does nothing.

| What | Pass | Creation | Drop | Switch |
|------|------|----------|------|--------|
| Vec header (40 bytes) | `lw_rc_stack_vecs_fn` | `Vec_init_typed`, `Vec_init_filled` | `Vec_drop_inplace` | `LOWER_STACK_VECS` |
| `Vec::filled(n, x)` buffer too | `lw_rc_vbuf_fits`, `lw_rc_stack_vbuf_rewrite` | `Vec_init_filled_at` | `Vec_drop_stackbuf` | `LOWER_STACK_VBUFS` |
| `Vec::filled_typed` buffer (<= 4096 bytes) | `lw_rc_vbuf_fits`, `lw_rc_stack_vbuf_rewrite` | `Vec_init_filled_at` | `Vec_drop_stackbuf` | `LOWER_STACK_VBUFS` |
| `a + b` string | `lw_rc_stack_strs_fn` | `Str_concat_into` | unchanged | `LOWER_STACK_STRS` |
| Box block | `lw_rc_stack_boxes_fn` | stack area | `__p_mem_drop` | `LOWER_STACK_BOXES` |

- **Vec headers.** A local `Vec` whose value reaches only core's `Vec_*`
  functions (argument 1), `p_vec_*` builtins (argument 0), or parameters of
  the program's functions that do the same (`lw_rc_header_safe_params`)
  keeps its header in 5 stack words; the buffer stays on the heap.
  `Vec_drop_inplace` frees the buffer and clears the header.
- **`Vec::filled` buffers.** Also on the stack when `n` is a constant above
  0, the elements are plain non-owning values whose buffer fits in 4096 bytes
  (`SMALLVEC_STACK_MAX`), and every load from the slot goes to an in-place
  reader (`Vec_get/set/len/is_empty/contains/first/last/capacity/reverse/
  to_str/clone`, `p_vec_get/len/is_empty`) or the drop. Such a buffer never
  grows, is never shared or freed; `Vec_drop_stackbuf` wipes it when
  sensitive.
- **`Vec::filled_typed` buffers.** `lw_rc_stack_vbuf_rewrite` emits a stack
  buffer of up to `SMALLVEC_STACK_MAX` (4096) bytes and writes the elements
  inline. The drop selected by lowering is `Vec_drop_stackbuf`, so no flag in
  `cap` is needed and the five-word header keeps its ordinary capacity.
  Above 4096 bytes it heap-allocates as before.

- **Strings.** `var s = a + b` is built in a 128-byte stack area by
  `Str_concat_into` with a literal's header; longer than 111 bytes, or with
  `a`/`b` in the same area, it is a counted heap string as before. The local
  may only be read (printed, passed to the `str_*` readers, an operand of
  another `+`) or dropped; at most 4 per function.

Checks: `dump-c tests/bootstrap/test_stack_str.fd | grep -c "Str_concat_into((void"`,
the same for `test_stack_vbuf.fd` and `Vec_init_filled_at((void`;
`fid run tests/selfhost/test_stack_lower.fd`;
`scripts/leak-check.sh $FID tests/leaks/stack_vbuf_str.fd`. Output never
changes whether a value is on the stack or not.

## 13. Short string optimization (SSO) helpers

`Vec_new_sso(data, len)` builds a Vec whose data word holds up to 7 inline
bytes (little-endian), with `P_SSO_FLAG` (`0x8000000000000000`) set in the
cap word. Readers: `Vec_is_sso`, `Vec_sso_data`, `Vec_sso_len`,
`Vec_sso_byte`, `str_len_sso`, `byte_at_sso`. Lowering does not yet emit
`Vec_new_sso` for string literals; the helpers exist for the runtime and
for hand-written code. Heap strings keep their `[P_STR_RC + count][len]`
header layout; SSO strings are recognized by the flag bit and skip all
heap allocation and refcounting.

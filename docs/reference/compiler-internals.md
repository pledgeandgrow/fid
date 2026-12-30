# Compiler internals

> Merged Dec 29, 2026 (docs consolidation) from seven files:
> `compiler-speed.md`, `compiler-serialization.md`, `compiler-ir-ids.md`,
> `compiler-arenas.md`, `compiler-crash-reports.md`, `compiler-inplace.md`
> and `rc-cancel.md`.
> Each former file is one section below, content unchanged; older documents
> that cite those names mean the section here. Measurements live in
> [../benchmarks.md](../benchmarks.md) and [status.md](status.md); the build
> scripts and kill switches are in [../verification/kill-switches.md](../verification/kill-switches.md).

## Compiler speed: what keeps compiles fast, and how to measure

How the compiler avoids work and how to find where its time goes. The
numbers (self-compile, `emit` of hello, per-stage times) are in
[docs/benchmarks.md](../benchmarks.md); caches and incremental builds are
in [incremental.md](incremental.md).

### Measuring

- `--time` on any build or check prints a `[time]` row per stage (imports,
  typecheck, mono, lower, iropt, native code, prune, ...).
- `FID_IROPT_STATS=1` prints each mid-end pass's time and instruction
  counts; `FID_MONO_STATS=1` the generic instances built and shared.
- `FID_PROF` profiles any program built through C or natively, the compiler
  included (`FID_PROF=folded` keeps whole stacks for a flame graph).
- Time on a quiet machine: several fid or zig processes at once make a
  stage 10-200x slower. Check which stage 0 built the compiler and at which
  optimization level (`release/fid-dev.log`): an -O0 build is several times
  slower.
- Gates: `tests/tooling/pe88-emit-time-check.sh` (best of `RUNS`, default 5,
  `emit --no-cache --time` of hello and test_collections, each under
  `LIMIT_MS`, default 1000; warns when other compilers are running),
  `tests/tooling/d9-emit-time-check.sh` (a release build's fresh `emit` of
  hello under 500 ms), `tests/perf/sp12_scaling.sh` (below).

### Less to compile

- **Reachability before lowering** (compiler/reach.fd, CS4): `emit` and the
  C path lower only what a build can reach from main (roots: core, the
  runtime prefixes `pe_/pert_/pet_/ped_/nat_/p_/__`, trait impl methods,
  comptime functions, interrupt handlers, annotated functions; a kept body
  marks every name it mentions, string literals included). `fid run`
  lowers everything. `FID_LOWER_ALL=1` lowers everything;
  `FID_C_REACH=0` turns it off on the C path; `FID_REACH_WHY=1` traces it.
- **Prune before the mid-end** (main.fd `pe88_prune`, PE88): pe_ir and
  machine-layer builds drop the functions no code can call between
  lowering and iropt (`[build] pe88: N of M functions ... dropped`, a
  `prune` row in `--time`). Edges follow pe_ir's resolution (pert_c_
  overrides, core stand-ins, print formatters, function references,
  strings naming a function, `dyn` candidates, stub dependencies); the
  runtime stays whole. If the backend then fails naming a dropped
  function, the build is redone from every function and says so.
  `FID_PE_PRUNE=0` (or `FID_LOWER_ALL=1`) keeps every function.
- **Checked library stamp** (D9): the bodies of core and the merged runtime
  are not checked again once checked clean (`FIDES_CHECK_CORE=1` checks
  them). Comptime substitution skips functions it cannot change
  (`FID_CT_FULL=1`: all); mono skips bodies it cannot change
  (`FID_MONO_FULL=1`: all).

### Native code on several threads

nat_ir runs MIR passes and allocation on 4 workers by default;
`FID_NAT_PAR=<n>` chooses the count and 0 restores serial preparation. Cache
misses use the workers while cache replay and capture stay serial; without
the cache, emission uses ordered worker buffers too. The image is the serial
one byte for byte ([architecture.md](architecture.md#parallel-code-generation-on-the-machine-layer),
tests/nattools/fc8_par_alloc_check.sh).

pe_ir generates the functions of a large module (60,000 IR instructions) on
half the processors, at most 8; `FID_PE_PAR=<n>` sets the number and 0 turns
it off. The image is the serial one byte for byte
([machine-layer.md](machine-layer.md), tests/nattools/pe_par_check.sh). The
threads read one shared module, so they add little memory; a system short of
memory gets fewer.

### Choosing how much memory a build takes

`fid emit` and `fid build` take two flags. The output is the same whatever
they say, so neither makes an earlier output or a cache out of date
(`tests/tooling/mem-modes-check.sh`).

- `--memory=low|auto` (`FID_MEMORY`). `auto`, the default, starts as many
  code generation threads as fit in the memory that is free. `low` starts one.
- `--max-memory=<size>` (`FID_MAX_MEMORY`), as `2G` or `800M`: `auto` counts
  what is left of it instead when that is less. It is a target: a big program
  takes what it needs, and one thread is the least there is.

Measurements are in [benchmarks.md](../benchmarks.md). Packing the functions
that wait was tried and dropped: the optimizer needs nearly all of them open
at once, and the build got slower and bigger.

### A precompiled library (`--quick`)

`fid emit --quick` compiles the standard library once, keeps its machine code
in a file and links that into each program (`compiler/prelib.fd`, proposal
[0026](../proposals/0026-precompiled-library.md)). The program itself is
compiled as always, but library functions are not inlined into it, so it can
run slower: use it while trying things out, not for a release. Only pe_ir's
Windows executables have it.

The file is made at the first use, in the temporary directory (`FID_PRELIB`
names another place), and again when the compiler, the library or the options
change, or when it is damaged. A build it does not fit is a full one, and
says so. Check: `tests/tooling/quick-check.sh`.

### What a build frees before it ends

`fid emit` builds once, so it drops the syntax trees once the program is
lowered (`forget_front_trees`) and each function's IR once its code exists.
Should pe_ir have to start again from every function, the front end runs
again. A function the mid-end is done with gives back the unused room of its
lists (`IrModule_trim_fn`). Machine code, data and the image are byte Vecs
(`Vec_new_bytes`): at a word a byte the image alone took 770 MB at the end.
New cache records go to a temporary file as they are made and take
the cache's place at the end (`cache_tmp_begin`, `cache_tmp_commit`).
`FID_MEM_EARLY=0` keeps the trees and the IR. The compiler builds itself in
2.7 GB of commit this way, 4.6 GB before. `fid serve` keeps what its
next request uses.

### Reading an instruction without copying it

`peir_inst_of(f, id)` returns a copy: its type and operand lists are shared
and released again. In a hot loop take the position and match in place:

```
val at: i64 = peir_inst_pos(f, id);
if at >= 0 {
    match f.insts.get(at).inst {
        ...
    }
}
```

An arm that changes the function must copy what it still needs first.
`iro_promote` finds every replacement first and rewrites the function once:
once per local made it quadratic.

### Generic instances built once (WP19)

- **At monomorphization** (mono.fd `mono_share_type`, mirroring lower.fd
  `Lowerer_resolve_type`): instance keys use the type arguments as lowering
  sees them, aliases resolved (also inside references, pointers, arrays and
  generic arguments), so `count_of` on `Vec<Meters>` (`type Meters = i64`)
  and on `Vec<i64>` is one `count_of__i64`. Not shared: an alias with an
  `impl` of its own name, functions with L8H specializations, tuple and
  function-type parts, distinct types with the same layout.
  `FID_MONO_SHARE_OFF=1` keys by the spelled types. Check:
  `bash tests/mono_share/check.sh $FID`.
- **After lowering** (iropt.fd `iro_fold_identical`, pass `icf`, on by
  default): every direct call to a function whose IR equals an earlier
  one's goes to the earlier one. `FID_IROPT_OFF=icf` turns it off.

### Parallel front end (`FID_PAR`, SP9, CS5)

`FID_PAR=N` (2 to 16; unset, 1 or anything else: off) runs parts of the
front end in up to N threads. It is opt-in and changes no output: messages
and generated code are byte for byte the sequential ones.

- **Lexing the imports.** The import phase finds the import closure and
  lexes its files a breadth-first wave at a time (lexer.fd `lex_texts_par`,
  `lex_par_plan`: largest file first to the least loaded worker; driver
  compiler.fd `imp_prefetch_lex`). `--time` adds `[time] imports: lexed
  ahead, ...`. Lexing depends on the text alone; a file with a lex error is
  left to the import loop, which reports it where it always did.
- **Parsing ahead.** The closure is then parsed ahead on the workers
  (compiler.fd `pp_parse_ahead`, parser.fd `pp_parse_par`, `pp_predict`,
  `pp_valid`); the import loop still runs sequentially, in the same order,
  and takes a parse ahead only when it is the one it would have made
  (parsing depends on earlier modules' struct and enum names and on parser
  globals). `FID_PARSE_AHEAD=off` turns this step off. Neither step runs
  when the module cache is on or the import cache holds most modules.
- **Checks.** The borrow check (every function body; `on` mode only), and
  the reporting passes of the escape check and the `@secret`/`@sensitive`
  check (after their sequential summary fixpoints) split the functions into
  contiguous chunks (`par_chunk_bounds`; `bc_par_worker`, `esc_par_worker`,
  `sec_par_worker`) once there are at least 64. Chunks' messages are joined
  in order; a reporting pass reads summaries and writes none, so a
  function's messages do not depend on the order. Workers copy the tables
  they need (`par_own_*`) and only read the master's; a chunk never splits
  an impl block, and all trait impls' methods are one chunk (they share
  default bodies).

Not parallel: the type check of bodies (shared state per body: inferred
types, generic instances), and the escape and `@secret` summary fixpoints.
`ModGraph`/`modgraph_levels` give each module a level (modules of one level
do not depend on each other), the unit a per-module check would take.

Checks: `FID=<fid> bash tests/par/par_check.sh` (`TIME=1`: also `check
compiler/main.fd --time`), `SELF=1 bash tests/par/imports_par_check.sh`,
`bash tests/par/parse_par_check.sh`; `tests/selfhost/test_par_escape.fd`,
`test_par_chunks.fd`; `tests/par/lex_par_bench.fd` times the lexer.

### Lowering in linear time (SP12)

Lowering used to be quadratic in a function's or block's length. The
lookups that scanned are now indexed: last-use queries
(`Lowerer_used_after`, one name index per statement list from cowcheck's
`cow_names_stmt`), variable and alloca lookups (`lw_ix_link`), the
ownership clean-up passes (`lw_rc_use_counts`, per-block slot references,
one pass for stack Vec drops), and `IrFunction_emit_line` /
`IrFunction_add_block_param`, which take the block out of the function
before pushing so the instruction list is not copied on every emit. Every
change gives the answer the old scan gave.

Rule for new code: never look up an instruction, function, string or
variable by scanning a list (AGENTS.md known bug 14), and never `get` a
container out of another and push to it while both own it.

Checks: `FID=<fid> bash tests/perf/sp12_scaling.sh [N]` (generated
programs from `tests/perf/sp12_gen.py`: lower(2N)/lower(N) under
`MAX_RATIO`, default 3.5, and correct output), `tests/perf/
sp12_lower_bench.fd` (lowering alone, for a stack sampler),
`tests/selfhost/test_cow_names.fd`, `tests/bootstrap/test_sp12_lowering.fd`.

### The code generator's lookups, and `--debug`

pe_ir resolves calls through sets and indexes, not lists:
`PeirGen.module_fn_set` (the module's functions), an index of extern
declarations for `pe_ir_c_override`, and frame maps indexed by value id
(`pe_idmap_put/get/has`; `pe_idmap_put_first` keeps the first entry as the
old scan did). `emit --debug` also skips the range analysis that removes
bounds and overflow checks (`g_peir_debug_build`, pe_ir and nat_ir): every
check stays, and the build is faster.

### Arena windows per function (SP11)

compiler/inc.fd `fn_arena_begin` takes the C runtime's allocator mark and
`fn_arena_end` returns to it, handing back every arena chunk taken since in
one step; a result survives by being copied out with `fn_arena_keep_*` and
read back with `fn_arena_take_*`. Opt-in: `FID_FN_ARENA=1`, and only in a
compiler built through C (other runtimes have no allocator marks; then
`fn_arena_begin` returns 0 and nothing changes).

A window is sound only when nothing made inside it is reachable after it:
the work must not change a container made outside, set a global to anything
but a scalar, or take an owner of an outside container that was not pinned
first (the full rule is above `fn_arena_on` in inc.fd). The machine layer's
register allocation (`ng_mir_alloc` in nat_ir.fd: each function and each
RA4 trial allocation) runs in a window: it pins `rec.mir`, `rec.slots`, the
target's register lists and RA4's split tables, runs `ng_mir_alloc_body`
through `ng_alloc_keep`, and rebuilds the `NatAlloc` outside. Emission
stays outside (its buffers outlive the function). Cost: `p_arena_restore`
empties the free lists.

Checks: `tests/tooling/fn-arena-check.sh`; `bash
tests/tooling/fn-arena-emit-check.sh [fid]` (the compiler emitted for
x86_64-linux with and without arenas must be byte-identical, `[time] fn
arenas: N windows, M MB given back ...`, small programs on three targets
under `FID_VERIFY=1`; prints wall time and peak memory; `FULL=1` adds the
native suite).

### Task scheduling in the native runtimes (work stealing)

Not compile time, but kept here: the scheduler the typechecker's
thread-local rule (CN79) refers to. In `stdlib/pe_runtime/conc.fd` ("Run
queues", pe_ir) and `stdlib/linux_runtime/conc.fd` ("Worker rings", the
machine layer):

- Each worker owns a 256-slot ring, a Chase-Lev deque taken FIFO. Only its
  worker pushes (plain stores, one fenced store publishing the slot); the
  worker and thieves take by compare-and-swap. No lock.
- A worker with a dry ring takes the global queue's head and its share in
  one lock hold, then steals half of a sibling's ring in one CAS (victims
  from a rotating start). A full ring moves its older half and the new task
  to the global queue.
- The global queue holds what non-worker threads queue (poller, blocking
  pool, main) and, in linux_runtime, sleepers and everything in random
  mode (`FIDES_SCHED_RANDOM`).
- Parking: a worker counts itself idle, checks the rings again, then
  sleeps; a push publishes before reading the idle count, so no wake-up is
  lost.
- So a green task may move between worker threads at every wait: code a
  task runs may not read a thread-local (typechecker
  `TypeChecker_verify_tl_tasks`).

The C runtime instead runs a cooperative scheduler per OS thread
(`__p_cos`); its tasks never move between threads.

Tests: `tests/bootstrap/test_task_steal.fd` (fan-out through a full ring,
a spawn tree, tasks from main; a lost or duplicated task changes the
sums), `tests/ctx_switch/steal_bench.fd [tasks] [work]` (ns per task). Run
them repeatedly, with `FIDES_WORKERS=1,2,3,16`, with
`FIDES_SCHED_RANDOM=7`, and with `--nat`.

## Compiler serialization schemas

The compiler persists parsed ASTs, lowered functions and optimization results.
Those artifacts are cache entries, not a stable public file format: a reader
must reject an artifact whose schema or provenance does not belong to the
current compilation.

### Registry and ownership

`compiler/ast_ser.fd` owns the schema constants and the common header codec:

| Artifact | Constants | Provenance word |
|---|---|---|
| raw AST `Program` payload | `CACHE_AST_PROGRAM_*` | none; the raw payload has only magic and version |
| checked stdlib/runtime AST | `CACHE_STDLIB_*` | library content/configuration hash |
| imported-module AST | `CACHE_IMPORT_*` | source/word/compiler key |
| lowered per-function IR | `CACHE_IR_*` | declaration/environment salt |
| mid-end memo | `CACHE_MEC_*` | compiler identity |
| iropt memo | `CACHE_IMC_*` | compiler identity |

`aw_cache_header` writes three signed 64-bit words in little-endian order:
magic, version and provenance. The payload starts at byte 24. Introducing the
registry preserved the then-existing AST/IR values and wire bytes. Two Dec 25
changes deliberately bump `CACHE_IMC_VERSION`: 2 to 3 for the optimizer-entry
checksum, 3 to 5 for packed entries (`imc_pack`: each word as a mask of its
nonzero bytes, then those bytes) that hold the source files of copied code.
Dec 26 adds validated branch/switch weights to the raw serialized `IrFunction`:
`CACHE_IR_VERSION` and `CACHE_IMC_VERSION` move from 5 to 6 and the standalone
IR file schema is 9. `CACHE_MEC_VERSION` stays 1 because that memo stores deltas,
not raw function payloads. Old affected artifacts are rejected; AST wire bytes
remain unchanged.

`ar_cache_header` consumes the same three words. Wrong magic, wrong version,
wrong provenance and every truncated header set `ArBuf.ok` to false and return
false. Subsequent reads stay failed, so a caller cannot accept a partial
payload after a header error. Artifact owners still validate their own payload
lengths, entry checks and semantic provenance.

AST and IR values decoded from an artifact are owned by their cache or module.
The formats contain no native pointers or process-local numeric symbol/type
IDs. Replaying lowered IR re-interns names into the destination module.
Writers use deterministic vector order; import and IR writers use a temporary
file and rename where their existing format provides atomic replacement.

### Compact writers and optimizer checksums

`AwBuf` normally owns a compact byte vector (`Vec_new_bytes`). `aw_i64`,
`aw_str` and `aw_bytes` use word or bulk operations on that representation.
Directly constructed public `AwBuf` values whose `bytes` field is an ordinary
`Vec::new()` remain supported through the former bytewise fallback; readers
accept both representations. The fallback fixes the previous
`Vec_append_word: not a byte Vec` panic without changing encoded bytes.

IMC entry checksums mix whole words and then the trailing bytes. Schema
version 3 makes that representation change explicit instead of accepting
version-2 artifacts under a different checksum rule.

`tests/tooling/mm_serialization_bytes_unit.fd` compares compact and ordinary
writers with the legacy bytewise encoding at every word alignment, including
signed and extreme words. It also checks binary strings and every truncated
string length, plus compact/plain slice sources and destinations.
`mm-cache-schema-check.sh` includes this fixture on its applicable execution
paths.

### Bounded cache replay

`ArBuf` has an exclusive `end` as well as a cursor. `arbuf_new` covers a whole
vector; `arbuf_bounded` shares a checked half-open range without copying its
payload. Every primitive reader stops at that limit, and `arbuf_done` requires
exact consumption so neither a short read nor an unrecognized suffix is
accepted. Invalid offsets, lengths and overflowing ranges return a poisoned
reader.

The lowered-IR hot path uses `irc_lookup_reader`: a file hit shares `g_irc_buf`,
and a server-memory hit shares its owned entry vector. Nested spawned/main
function records use the same bounded-view mechanism instead of materializing
another payload vector. Decoding still constructs the retained `IrFunction`;
the saving is the redundant serialized-byte copy, not lazy IR objects. A bad
record falls back to ordinary source lowering. `FID_IRCACHE_BORROW=0` selects
the former copying reader for representation-only A/B measurements without
changing artifact format, keys, hit accounting or output.

A cache hit must also reproduce lowering's module-level side effects. Lowered-IR
schema version 5 records the ordered string constants each fresh function lower
actually added, between its ownership types and spawned helpers. `irc_replay`
interns exactly that list. It does not infer interning from `ConstStr`
instructions: synthetic spawn/task names are instructions but are not interned
by fresh lowering, and interning them on replay can root an unreachable worker
and its globals. The `mm_incremental_spawn.fd` sections of
`mm-incremental-check.sh` require real lowered-cache hits and
cold/warm/repeat/off optimized-IR identity, plus real lowered and optimizer hits
with byte-identical C when both cache families are enabled together.

`Lowerer_make_fn_env` creates a four-word zeroed `__fnenv_*` global for a
capture-less function value. `irc_reintern` recreates that declaration when a
replayed `GlobalAddr` names one not already in the module. The
`test_fn_value_static_env.fd` section of `mm-incremental-check.sh` requires real
lowered-cache hits, cold/warm/off C identity, all three environment declarations,
a successful warm-C compile and the expected program output.

The C bootstrap always lowers stage 1 with `FID_IRCACHE`, `FID_IROCACHE` and
`FID_MECACHE` unset: a pinned stage 0 can predate replay side-effect fixes and
must not poison the initial C from an old warm artifact. Stages 2 and 3 use the
caches requested by the caller. This guard does not replace the same-compiler
cold/warm replay check.

The optimizer memo applies the same contract in `imc_take`. File entries decode
through an exact bounded view instead of a whole-artifact cursor, and fresh
owned entries now remain replayable after a large streaming cache write. Its
loader checks payload-plus-checksum ranges without overflowing `off + len`.
Both forms still construct the retained `IrFunction`; neither is lazy IR-object
loading.

`mm_cache_schema_unit.fd` checks exact bounded reads, adjacent-byte isolation,
short words and invalid/overflowing ranges. `mm_incremental_unit.fd` checks
file-backed and owned lookup readers, misses, name collisions, hit accounting
and overreads. It also checks exact optimizer-memo replay from both bounded
file slices and fresh owned entries. `mm-incremental-check.sh` compares borrowed
and copying replay on all applicable execution paths and requires warm hits,
deterministic cache
bytes and byte-identical C. `scripts/mm-ab-baseline.py --only serialization`
measures warm replay at hello, generated-100k and compiler scales after a cold
cache warmup; its report requires actual hits and cold/warm byte parity.

### Verification

`tests/tooling/mm_cache_schema_unit.fd` checks exact bytes, payload position,
all truncation lengths, wrong magic/version/provenance, repeated writes and
concurrent readers. `tests/tooling/mm-cache-schema-check.sh` runs that unit and
the byte-format fixture on the interpreter and native backends, under leak
instrumentation when a C toolchain is available, and checks stdlib/import
cold-warm-off C parity and malformed-header source fallback. The
format-specific cache gates remain responsible for entry-level corruption and
backend behavior.

On Dec 25 the new byte fixture passed on the interpreter and on explicit
Windows `pe_ir` and `--nat` emission with `FID_IROPT_OFF=vecdata`. No C or
leak-instrumented leg could run because no C toolchain was available. The old
release compiler's default native `vecdata` path is invalid for compact byte
vectors, so these focused native results must not be read as default-native or
current-main validation.

### Remaining work

The shared header is a schema and ownership boundary. Lowered-IR and optimizer
memo replay now borrow bounded entry views, and fresh optimizer entries remain
reusable in memory. Whole AST/IR values are still materialized when retained,
stdlib/import artifacts still decode whole programs, the mid-end delta memo
retains its own format, and large cache rewrites still retain old and new
generations. Lazy per-module AST loading, bounded artifact memory for the
remaining boundaries and cross-artifact canonical tables remain open. The reader
unit and integrated incremental gate cover the interpreter, C and applicable
native backends, including warm hits, leak instrumentation and corruption
fallback. Three-scale mechanism-attributed memory evidence remains open; the
self-host dispositions and their exact build evidence live in
[the maturity roadmap](../roadmap/mature-roadmap.md).

## Compact numeric IR identities

This is the MM32 representation, ownership, and lifetime design for compact
compiler-internal identities. Numeric ids accelerate local lookup and dense
membership tables; they are not stable source, cache, object-file, or ABI names.
The implementation deliberately leaves several later-stage costs open rather
than treating every existing numeric field as a completed compact layout.

### Identity domains

| Domain | Canonical identity | Scope and validity | Owner and invalidation |
|---|---|---|---|
| Values | Zero-based `i64` allocated by `IrFunction.next_value` | One `IrFunction`; ids are not reused by DCE | The function owns `value_metas`. Rebuilding a function invalidates ids cached by an analysis. Parameters have value ids but no defining instruction. |
| Instructions | The result value id; `inst_at[id]` stores instruction position + 1 | One `IrFunction`; only values with definitions have entries | The function owns `insts` and `inst_at`. Passes must maintain both and the block instruction lists together. Position is not an id. |
| Blocks | `BasicBlock.id`, allocated by `next_block` | One `IrFunction` | The function owns `blocks`. `current_block_idx` and vector positions are separate from block ids; reorder/delete passes must not conflate them. |
| Functions | Zero-based position in `IrModule.functions` | One live `IrModule`, only while that vector's order is unchanged | The module owns the function vector and `fn_index`. Replacing, reordering, or compacting the vector invalidates ids and requires `HashMap_clear(module.fn_index)`. |
| Types | Structural `ir_type_key`; `ir_type_id` is its zero-based process-local table position | One compiler process and one intern-table generation | The locked global type table owns canonical keys, not callers' `IrType` trees. `ir_type_intern_close` starts a new generation and invalidates prior numeric ids. |
| String constants | Content key in `str_index`; vector position determines the `.str_N` label | One `IrModule` | The module owns `string_constants` and `str_index`. Reordering or removing entries changes labels and invalidates positions. |
| Symbols generally | Interned spelling through `sym_intern` | Process lifetime | The symbol table owns the canonical spelling. A symbol's address or hash-table position is not a portable id. |

A name or structural key remains the canonical cross-boundary representation.
No numeric id in this table may be written to an IR cache, AST cache, memo,
build stamp, object file, diagnostic snapshot, or persistent debug artifact.
A decoder reconstructs names and structural types, then obtains fresh local ids
if a pass needs them.

### Function ids

`IrModule_fn_id(module, name)` returns the current zero-based position through
`fn_index`; a missing name returns `-1`. `IrModule_fn_name(module, id)` resolves
a live position and returns the empty string for an out-of-range id. The empty
string is an invalid-id result, not a second function namespace.

The first integrated consumer is dead-function elimination. It converts the
transient reachable-name list to a dense `Vec<i64>` membership vector once,
then scans functions by position. The fallback selected by `FID_IR_FN_IDS=0`
retains the former transient string-keyed set for output and memory A/B runs.
After compaction, the module replaces `functions` and clears `fn_index`; old
ids must not be retained across that boundary.

Its roots are the entry points (`main`, `main_entry`), interrupt and kernel
functions, and the functions named in `g_ir_exports` (every `@export`
function; BG520, Dec 30: a library's surface is made of functions nothing in
the program calls, and they were eliminated before that), then what
`ir_dfe_root` names: the runtime's functions (`p_`, `__`, `nat_`, the native
runtimes and their alias targets), the collection printers and the bare
image's syscall entry points.

Direct `Inst::Call`, `ConstFnRef`, dynamic calls, callbacks, and backend symbol
references still carry names. Function ids are therefore a transient analysis
representation, not yet a replacement of every string reference in IR.

### Types and metadata

Type interning canonicalizes nested type trees and symbol spellings while
returning a caller-owned tree. The canonical table owns only structural keys.
This preserves the existing ownership and serialization contracts; it does not
make an `IrType` a single numeric word.

`ValueMeta` remains dense: each entry carries an `IrType`, region, effects,
source line, sandbox/linear flags, and borrow kind. Locals, debug bindings,
secret values, zeroization, persistence, and drop metadata remain their current
side vectors. Sparse metadata is a design direction for later work, **not an
implemented representation**. Moving rarely used fields out of `ValueMeta`
requires default-value semantics, deterministic serialization, and explicit
transfer when a pass replaces or clones a function.

### Pass and cache rules

1. An analysis may hold numeric ids only until an edit invalidates their
   domain. Recompute after function-vector compaction, function replacement,
   block renumbering, or type-table shutdown.
2. Never serialize a numeric id as a name, symbol, or type. Serialize the
   canonical spelling or structural key and recreate the local identity.
3. Cache keys and dependency salts must use canonical content, not process
   insertion order or pointer identity.
4. Deterministic output must not depend on the numeric-id fallback setting.
   Fresh processes and warm cache replay must produce byte-identical output.
5. A replacement function owns all of its metadata. Speculative edits publish
   the complete function only after validation; a rejected edit must leave the
   original vectors and indexes untouched.

### Verification and remaining work

`tests/tooling/mm_ir_id_unit.fd` covers reversible lookup, invalid ids,
dead-function elimination, and rebuilt positions. `mm_ir_id_race.fd` covers
independent module-local lookups in workers; `mm-ir-id-check.sh` exercises the
enabled and fallback paths across interpreter, C, PE, and native backends,
leaks, races, fresh processes, and warm lowered-IR replay.

Still open for later MM stages: name-bearing instruction compaction, sparse
value metadata, measured three-scale memory improvements, explicit cache-key
accounting for the representation, a blocking improvement gate, and full
self-hosting proof. Those items are not claimed by this design or by the local
dead-function-elimination integration.

## Compiler temporary arenas

This is the MM22 representation and ownership design. The runtime primitive is
`p_arena_save` / `p_arena_restore`; the compiler-facing API is `fn_arena_*` in
`compiler/inc.fd`. Arena use is opt-in with `FID_FN_ARENA=1` and every call site
keeps an ordinary-allocation fallback.

### Canonical representation

A window is represented by one opaque allocator mark. The mark is process-local
and meaningful only until its matching restore. A window owns temporary
allocations made after the mark; it does not own values allocated before it.

Values that must survive a window are copied into the function-arena hold block.
The hold block is raw C `malloc` storage outside arena chunks and ownership
accounting. It contains only tagged-by-call-order words, byte strings, and word
vectors. `fn_arena_take_*` reconstructs ordinary owned values after restoration.
`fn_arena_close` releases the hold block with its matching C `free`.

Marks, hold-block addresses, and arena pointers are never serialized and never
enter cache or dependency keys.

### Ownership rules

1. Open and close a window in the same serial compiler phase. Nested windows
   refuse to open; runtimes without marks return the ordinary fallback.
   `g_fna_lock` serializes every global-state operation. While a window is open,
   another thread receives the fallback instead of sharing its allocator mark.
   After closure, the pending-result count keeps the hold block reserved until
   every `fn_arena_take_*` has consumed its result; only then may another window
   reset it. `fn_arena_close` also requires an empty pending count.
2. Work inside the window must not mutate global containers or containers owned
   by the caller. In particular, instance-registration and cache tables stay
   outside the window.
3. Pin every outside `Vec` or map whose first owner share could otherwise create
   its share box inside the window. Keep the pin alive until after restoration.
4. Declare result storage before opening the window. Copy each retained result
   with `fn_arena_keep_*` in the statement that produces it, close the window,
   and reconstruct results in the same order with `fn_arena_take_*`.
5. Never return an arena pointer, string, vector, map, AST node, or IR owner
   directly. Only the hold-block copy may cross the boundary.
6. A zero missed-restore count is required. Output with arenas enabled and
   disabled must be byte-identical.

### Phase boundaries

| Phase | Temporary scope | Retained result and rule |
|---|---|---|
| Parser | Private token, spelling, and diagnostic scratch only | A retained `Program` or token vector must be built outside the window or deeply reconstructed; no whole-parse rollback is permitted. |
| Typechecker | Pure comparisons, temporary substitutions, and diagnostic formatting | Global indexes, substitutions, summaries, and server state stay outside. Parallel checking uses the fallback until window state is worker-local. |
| Monomorphization | Recursive structural type and substitution keys | `mono_subst_key_scoped` pins its inputs and returns a hold-block copy. Instance maps and canonical-name registration run after the window closes. |
| Lowering | Analyses with no retained AST/IR owners | The `IrModule`, ownership summaries, and cache entries stay outside unless every element is reconstructed. |
| Optimizer | Per-function analyses and speculative rewrite scratch | Published IR, validation snapshots, CFG/analysis caches, and memo entries remain ordinary owned values. |
| Backend | Machine-analysis and register-allocation temporaries | The native allocation result is copied word-by-word through the hold block; image and object caches stay outside. |

### Integrated paths

- Native register allocation wraps `ng_mir_alloc_body` and reconstructs its
  `NatAlloc` result after restoration.
- Monomorphization wraps `mono_subst_key`, the recursive string-building hot
  path used by function and method instance keys. It does not wrap
  `mono_register_instance`, because that mutates process-global tables.

`tests/tooling/fn-arena-check.sh` checks the primitive and retained-result
contract. `tests/tooling/mm-arena-check.sh` checks backend and mono integration,
leak deltas, races, verifier-enabled builds, warm-cache replay, and enabled/off
byte parity. `tests/tooling/mm_mono_unit.fd` provides the focused mono counters.

## Debugging the compiler: crash reports, `fid reduce`, stage views

Code: compiler/main.fd. Checks: `tests/tooling/rl20-db7-check.sh`,
`tests/tooling/crash-report-check.sh`.

### `--crash-report`

`fid <command> ... --crash-report` runs the same command again as a child
process with `FID_CRASH_TRACE=1`. The child writes a trace on stderr:

- `[stage] <name>`: front end, lowering, iropt, rules, e-graph, native
  code, C generation, the C compiler, each before it starts (`crash_stage`);
- `[iropt] <pass> <function>`: each mid-end pass and its function (`-` for
  a pass over the whole module; iropt.fd and iropt_me.fd `ime_trace`);
- `[nat] <function>`: each function the machine layer compiles
  (`g_nat_trace`).

If the child panics or dies, the parent prints a report from the last trace
lines: stage, pass and function, the panic message and its first frames,
and the `fid reduce` line that reproduces the failure. `--reduce` runs that
line too. (A crashing *program* is reported by `fid run <f> --crash-file
<path>`, which names the compiler's version and build: see
[incremental.md](incremental.md).)

To test the report, crash on purpose with `FID_CRASH_TEST`: `<text>` panics
at the start of the first stage whose name contains it (`lowering`,
`native`); `iropt:<pass>` panics in that pass on its first function;
`iropt:<pass>:<fn>` on function `<fn>`.

### `fid reduce`

```
fid reduce <in.fd> [-o <out.fd>] [--cmd "<command, {} = the file>" |
           --fails <run|check|ccompile|emit|nat|emit:<target>>]
           [--match <text>] [--timeout <s> | --no-timeout]
```

Removes statements and blocks while the failure stays the same: with
`--cmd`, the command's exit status; with `--fails`, the stage (build or
run), the exit status and the first error or panic line, numbers and paths
blurred.

Each try is a child process with a time limit (default 300 s). A try past
the limit is killed with every process it started (POSIX: a watchdog shell
over `pgrep -P`; Windows: PowerShell `WaitForExit`, then `taskkill /T`) and
counts as the failure `timeout`, kept only when the input itself timed
out, so a hanging program can be reduced too. The reducer prints how many
tries were stopped.

### One function, stage by stage

`fid explain <file> --stages <fn>` (also `fid emit ... --explain <fn>`)
prints `<fn>`:

1. as IR after lowering, iropt, the rules and the e-graph;
2. as machine IR after each machine stage (stderr, `[mir]` lines);
3. as machine code, disassembled by disasm.fd `disasm_bytes` (address,
   bytes, instruction).

The function is found through the image's symbol table: ELF `.symtab`, the
COFF symbols of a `--nat` PE (`nat_pe_symbols`), or a Mach-O's
`LC_SYMTAB` (`macho_disasm`: C's leading underscore, a function ends where
the next symbol of its section starts, first slice of a universal binary).
`fid disasm <Mach-O> [--fn <name>]` uses the same reader.

Other views: `fid dump-ir` (IR as lowered), `fid opt <f> [--fn <name>]`
(IR after the optimizer `emit` runs, `iropt_native`; `FID_IROPT_OFF`,
`FID_IROPT_ON`, `FID_IROPT_STATS` work as for `emit`), `fid dump-mir`
(machine IR after allocation), `fid disasm` (machine code), and in the REPL
`:opt <fn>` (the function after the optimizer, headed by its effects).

### The retired PIR path

Until November 2026 a second native pipeline (PIR L1/L2/L3, its optimizer,
linear-scan allocator, assembly-text code generators and assembler) sat
beside the machine layer; its modules are deleted (llvm-roadmap MI18). Its
commands now mean:

| Command | Now |
|---|---|
| `fid pir`, `fid dump-pir`, REPL `:pir` | exit 1 / a message naming the views above |
| `fid codegen <f> [--target x86-64\|arm64\|riscv\|<triple>] [--fn <name>]` | the machine layer's code by function (as `fid disasm`); the short names are the Linux targets |
| `fid codegen <f> --elf\|--coff\|--macho <o>` | the machine layer's object file (as `fid emit --obj`) |
| `fid codegen ... --peephole` | accepted, does nothing |

`fid build-x86` now redirects to `emit --target x86_64-linux` (FC103);
compiler.fd no longer imports x86.fd, elf64.fd or linker.fd. The source files
remain only until their approved deletion. Checks:
`tests/tooling/mi18-pir-retired-check.sh` (`STRICT=1` fails while a retired
module is still imported), `repl-inspect-check.sh`, `repl-exit-check.sh`.

## Update-in-place optimizer passes

This is the MM42 ownership and representation design for optimizer edits. It
covers local instruction rewrites first; it does not claim that whole-function
validation snapshots, SSA temporaries, or serialized cache copies have been
eliminated.

### Canonical edited representation

An `IrFunction` owns its blocks, instruction entries, value metadata, lookup
vectors, and side metadata. During one per-function optimizer sweep, the local
`f` in `iropt_native` is the sole logical writer. `IrFunctionEntry` is copied
out of the module and published back only when the sweep changed it. Vector
handles can share backing storage until mutation, but no pass may rely on that
sharing as permission to mutate another function or cached snapshot.

An instruction replacement keeps all of these unchanged:

- the result value id and its `ValueMeta`;
- its position in `insts` and the corresponding `inst_at[id]` entry;
- every block instruction list and predecessor list;
- locals, debug bindings, generic provenance, and other side metadata.

Only the `Inst` payload changes. This is the canonical local edit. A pass that
adds, removes, moves, or renumbers instructions or blocks has a stronger
invalidation obligation and is not a mere payload replacement.

### Borrow and ownership rules

1. Match `f.insts.get(position).inst` in place when inspecting a hot loop.
   Do not route that read through `IrFunction_get_inst` or `peir_inst_of`, both
   of which return an owned instruction value.
2. Obtain a position from `inst_at` immediately before the match. A parameter
   or missing id has position `-1` and must be skipped. Never treat an
   `Unreachable` fallback as the instruction's actual value.
3. Replace a payload with `IrFunction_set_inst`; do not replace `insts`, the
   function, or its metadata for a local rewrite.
4. Do not retain an instruction enum or vector owner across an edit. Re-read
   the live instruction after every mutation that can affect the analysis.
5. Report `changed` exactly when a payload was replaced. The pass manager then
   invalidates use lists/CFG facts and performs verifier and translation
   validation checks.
6. Keep speculative snapshots independent. Translation validation owns its
   pre-pass copy until it accepts or restores the result. An accepted edit
   publishes metadata with the function; a rejected edit restores all of it.
7. Module replacement and cache publication remain outside the local edit.
   Function ids, CFG keys, memo preimages, and serialized names must be
   recomputed or invalidated at those boundaries.

### Prototype and fallback

The first hot path is integer constant folding (`iro_fold`). Its enabled path
looks up each instruction position and matches the enum in place. It changes
only a foldable `BinOp` payload to the equivalent constant, leaving ids and
metadata intact. `FID_IROPT_INPLACE=0` retains the former owned-enum read as
an A/B fallback.

The rewrite itself was already local through `IrFunction_set_inst`; the
prototype removes the avoidable enum owner on every visited instruction. It
does not alter folding rules, pass order, cache keys, output, or serialization.

### Correctness and determinism gates

The focused gate must compare enabled and fallback output on the same input,
including constants that must not fold because overflow or division traps are
observable. It must run the normal verifier, leak checks, repeated processes,
and warm caches. New or changed test programs must pass interpreter, C, PE,
and `--nat` execution.

Fresh processes and warm replay must produce byte-identical artifacts. Local
position lookup is process- and function-local and is never serialized.
Worker safety comes from each worker owning its module/function edit; the
prototype introduces no global mutable table or shared instruction buffer.

### Still open

Later MM stages still need broader adoption beyond constant folding,
speculative metadata-transfer helpers, measured three-scale memory evidence,
cache-key accounting, a blocking improvement gate, and self-hosting proof.
Validation snapshots and whole-function memo decoding remain intentional until
their own ownership-preserving replacements pass the same gates.

## Counts removed where ownership is known (LF15)

Under proposal 0004 ([memory-model.md](memory-model.md)) a variable owns its
value and drops it at the end of its scope; keeping a value (`var t = s`)
counts it again (`Str_dup`, `Vec_share`, `HashMap_share`) so each owner can
drop its own count. Many such counts are undone by a later drop with
nothing in between that needs them. After lowering, `lw_rc_cancel_pairs`
(compiler/lower.fd) removes them in three steps.

### In one block, and along straight chains of blocks

A `Str_dup`/`Str_drop` or `Box_dup_t`/`Box_drop_t` pair on the same pointer
with nothing between that could free or keep it goes, and so does a Vec or
map share for a temporary that is only read before its drop
(`lw_rc_cancel_share`, `LOWER_CANCEL_SHARES`). With `LOWER_CANCEL_ACROSS`
the scan follows a block into the block it jumps to when nothing else jumps
there (`lw_rc_chain_next`, at most `LW_CHAIN_MAX` = 4 blocks). Test:
`test_rc_cancel_across.fd`.

### Across joins and branches: copies that only read

`lw_rc_cancel_param_slots` handles a count made in one block whose drops are
on every path out of the copy's scope (both arms of an `if`, the join, each
`return`, each loop round):

```fid
fn pick_len(s: str, c: bool) -> i64 {
    var t: str = s;       // Str_dup(s) ... removed
    var n: i64 = 0;
    if c {
        n = show(t);
    } else {
        n = 2;
    }
    return n;             // Str_drop(t) ... removed
}
```

`t` then borrows its source instead of owning a count. That is safe when:

- **The copy only reads.** `t`'s slot is only loaded and stored (its
  address is never taken); besides the copy it is only stored literals
  (its first value, or clearing it right after a drop). Every load is
  dropped or only read (`lw_ps_use_ok`): a string by any call except a free
  or `p_str_append`, by a comparison or a print; a Vec or map by core's
  read-only calls (`lw_rc_read_only_call`), by a share for a keeper, or as a
  by-value parameter of the program's own functions (which copy a parameter
  before changing it).
- **The source outlives every read of the copy.** Either a by-value
  parameter the function never drops, frees, grows in place or stores
  through (`LOWER_CANCEL_PARAM_SLOTS`, `lw_ps_param_untouched`), or a local
  that owns its values and is not *killed* (dropped, stored into, or used
  by more than a read) on a path to a read of `t` before `t` gets a new
  value (`LOWER_CANCEL_LOCAL_SLOTS`, `lw_ps_local_src_ok`, `lw_ps_reaches`).
- **No borrower is borrowed from**, in either direction.
- **No region** is opened in the function (`lw_rg_has_region`).

Then the count and every drop of `t`'s slot go, and a Vec or map slot is
stored the source itself instead of the share. The copy keeps the lifetime
its count had (store to drops); the one difference is a path on which it is
never dropped (a loop that never ends after a kill of a local source), where
a task that borrows the argument and is never awaited could see a freed
value.

Copies that keep their count: one moved out (`return t`, a last-use push),
reassigned or appended to, changed (`w.push(9)`), or readable after its
source is dropped or reassigned.

### Checking it

- `FID_RC_SLOTS_OFF=1` turns the joins-and-branches step off.
- `tests/rc_cancel/check.sh $FID`: the C of `test_rc_cancel_diamond.fd`
  (parameters) and `test_rc_cancel_local.fd` (locals) with the step on and
  off; read-only copies lose their count and drop calls, the others keep
  them; both programs run with `--leaks`, every block freed.
- `scripts/leak-check.sh $FID` and the suite must not change.


# Compiler speed: what keeps compiles fast, and how to measure

How the compiler avoids work and how to find where its time goes. The
numbers (self-compile, `emit` of hello, per-stage times) are in
[docs/benchmarks.md](../benchmarks.md); caches and incremental builds are
in [incremental.md](incremental.md).

## Measuring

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

## Less to compile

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

## Native code on several threads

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

## Choosing how much memory a build takes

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

## A precompiled library (`--quick`)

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

## What a build frees before it ends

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

## Reading an instruction without copying it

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

## Generic instances built once (WP19)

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

## Parallel front end (`FID_PAR`, SP9, CS5)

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

## Lowering in linear time (SP12)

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

## The code generator's lookups, and `--debug`

pe_ir resolves calls through sets and indexes, not lists:
`PeirGen.module_fn_set` (the module's functions), an index of extern
declarations for `pe_ir_c_override`, and frame maps indexed by value id
(`pe_idmap_put/get/has`; `pe_idmap_put_first` keeps the first entry as the
old scan did). `emit --debug` also skips the range analysis that removes
bounds and overflow checks (`g_peir_debug_build`, pe_ir and nat_ir): every
check stays, and the build is faster.

## Arena windows per function (SP11)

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

## Task scheduling in the native runtimes (work stealing)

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

# Register allocation in the machine layer

The register allocators of the machine layer (`compiler/nat_ir.fd`; the
layer itself is docs/reference/machine-layer.md). Switch conventions
(`FID_NAT_OFF`, `FID_NAT_ON`, `FID_NAT_MUTATE`, `FID_VERIFY=1`, `--stats`)
are listed there; calling conventions are docs/reference/calling-conventions.md.

## The default allocator

`ng_mir_alloc` allocates one function:

1. block liveness to a fixed point from use lists (RA2, `uselive`);
2. copy coalescing in two rounds (RA6, `coalesce`), the first only within a
   block, the second over exact liveness;
3. spill weights, each use or definition 8^(loop depth) (RA5, `weights`);
4. a linear scan over segments with holes (RA2, `ng_seg_scan`; `segscan`,
   `holes` fall back to hulls), with rematerialization of constants and
   addresses (`remat`) and IPRA call masks (`ipra`);
5. a second chance in the holes of other ranges for spilled ranges
   (`ng_alloc_holes`);
6. argument registers: hints (RA7) and free fills and trades (RA3), below;
7. floats in the float pool (MI25, `ng_float_assign`; `fregs`), with
   callee-saved float registers (RA18), below;
8. live-range splitting of what still spilled (RA4,
   `ng_mir_alloc_split`), below.

Pools come from `nat_target_desc`: on x86-64 the integer pool is rbx and
r12..r15 (callee-saved) with no caller-saved register (rax..r11 are
argument, result and scratch registers); AArch64 and RISC-V add a few
caller-saved pool registers (x8..x11, t4). Float pools: x86-64 xmm2..xmm11
(`--nat` Windows too; `winfregs` turns it off there), AArch64 v16..v27,
RISC-V ft2..ft11; all caller-saved.

`FID_VERIFY=1` runs the MIR verifier and the allocation checker
(`ng_mir_check`) on every function: no definition into a register a live
value holds, no caller-saved register across a call, every callee-saved
register used is saved. `--stats` prints `[stats] f: spilled N, reloads R,
moves M, frame F`.

## Argument registers (RA7, RA3)

The argument registers are free most of the time. `ng_ra7_info` models what
each operation uses without naming it:

| Operation | Argument registers used implicitly |
|-----------|-----------------------------------|
| call (`MO_CALL`, `MO_CALLR`) | all |
| prologue, epilogue, vector operations | all (an epilogue reads result words 0 and 1) |
| x86-64 division, remainder, high multiply, long copy | rdx |
| x86-64 shift by a register | rcx |

A range may hold argument register R when nothing in it uses R implicitly
(so no call falls inside), nothing in it writes R by name or leaves R's own
content live, and no other range given R overlaps it (`ng_arg_fit`,
`ng_gr_clash`).

- **RA7, hints** (`ng_arg_hints`, `arghint`): a range a move ties to an
  argument register (a parameter, a call operand, a call's result) takes it
  when it fits, so the move emits nothing. A parameter passed on in the same
  position therefore stays put (what WP6 asked for).
- **RA3, fill** (`ng_arg_free`, `argfree`): each spilled integer range, most
  costly first, takes the first argument register it fits.
- **RA3, trade** (`argtrade`): a callee-saved register whose ranges all fit
  argument registers gives them up, so its save and restore go away (a leaf
  may lose its frame, `ng_leaf_ok`); RA2's holes pass then runs again.
- `ng_mir_check_args` judges these choices under `FID_VERIFY=1`; mutation
  `argfree` must be rejected. `--stats`: `[argfree] f: N spilled ranges in
  argument registers, M ranges moved off K callee-saved registers, H
  spilled ranges then given one`.

WP6's internal convention adds argument registers for functions called only
directly (r9 on x86-64, x13..x15 on AArch64, t6 on RISC-V: `internal_conv`,
`ng_argreg_i`, `ng_nregargs_i`); hints use only the platform's `nregargs`.

**`--nat` Windows callbacks.** The layer's convention (arguments in rdi,
rsi, rdx, rcx; callee-saved rbx, rbp, r12..r15) differs from Windows x64,
where rdi, rsi and xmm6..xmm15 are callee-saved. Calls into Windows go
through stubs (`nat_win_call`, `nat_pe_win64_stub`). The only place Windows
calls the layer's code and gets control back is the vectored exception
handler (`ng_gen_primitives_win`), which saves rbp, rdi, rsi and
xmm6..xmm15 around the call; the entry point and thread start never return.
A new such entry must save the same registers.

Tests: `tests/nattools/argfree_unit.fd`, `test_machine_argfree.fd` with
`tests/nattools/machine_ra3_check.sh`; `test_machine_wp6_args.fd` with
`tests/nattools/wp6_args_check.sh`; `tests/nattools/argreg_dead_def_check.sh`;
`tests/nattools/win_callback_regs_check.sh` (the handler's saves in a
`--nat` image).

## Callee-saved float registers (RA18)

The float pool is caller-saved on every target, so a float live across a
call used to spill. RA18 gives such a value a callee-saved float register:
AArch64 d8..d15, RISC-V fs0..fs11 (`ng_float_callee_pool`). x86-64 has none
(System V saves no xmm; on Windows xmm6..xmm15 already serve as pool and
vector class).

`ng_float_assign` gives a range a call falls inside a free callee-saved
float register, or takes one from a lighter active range, else spills; other
ranges prefer caller-saved registers. Used registers are saved after the
integer ones through `ng_save_subset` / `ng_restore_subset` (so shrink
wrapping and tail calls work unchanged); AArch64 pairs neighbouring saves
(`ng_a64_fpair`, `stp d8, d9`), others go through `ng_fsave_slot`.
`.debug_frame` does not describe the float saves (`ng_dwarf_reg` numbers no
float register).

Tasks: `nat_ctx_swap` saves only integer callee-saved registers, so a
module that can start a task (`ng_fcs_tasks`: calls to `p_co_go`,
`p_co_async` or the runtime's task makers) keeps floats off these registers
(`g_ng_fcs_block`, part of the code cache's salt).

Switches: `fcallee`; mutation `fcallee` (registers used but not saved).
`--stats`: `[fcallee] <fn>: N float ranges across calls in callee-saved
float registers`. Tests: `test_machine_fcallee.fd`,
`test_machine_fcallee_tasks.fd`, `tests/nattools/machine_fcallee_check.sh`;
benchmark `tests/nattools/ra18_float_bench.sh`.

## Live-range splitting (RA4)

A value that spilled gets a slot everywhere: every read a load, every write
a store, even in a hot loop with registers to spare. `ng_mir_alloc_split`
allocates once, then `ng_split_plan` cuts the spilled values (integer, f64,
f32; not rematerialized, not the hidden result pointer) into pieces:

- **Around loops**: the largest natural loops (found from jumps back in the
  layout, at most 128 a function) with no call, prologue or epilogue that
  touches the value. The piece is loaded on each edge entering the head
  from outside, and stored on each exit where the value is live when the
  loop writes it.
- **Between calls**: elsewhere, each run of two or more instructions in a
  block that use the value with no call between them.

Pieces are joined to their value by moves that the second allocation keeps
out of the coalescer (`ng_split_pair`). A float piece takes a float
register, while the value may end up an integer with moves crossing classes
(`ng_fmov_any`; MI14, `splitfloat`). The moves of one place form one
parallel move (`nat_par_moves`): before a jump, after a fall-through, or in
an edge block for a conditional branch.

`ng_split_cost` compares the two allocations (slot access 2, register move
or jump 1, each times 8^(loop depth), plus 2 per callee-saved register
saved) and keeps the split only when it is cheaper. Values none of whose
pieces got a register are left whole in a third allocation, and the cheaper
split is kept (`splitprune`). `--stats`: `[split] <fn>: N pieces (L around
loops), E edge blocks, [V values left whole, ]cost A -> B, kept`.

Under `FID_VERIFY=1` the split checker `ng_split_check` proves the split
function is the original but for renamed operands, edge blocks and inserted
moves, and that every read names a vreg holding the value's current
contents on every path (a forward must-analysis).

| Switch | Effect |
|--------|--------|
| `FID_NAT_OFF=split` | no splitting |
| `FID_NAT_OFF=splitprune` | no second split |
| `FID_NAT_OFF=splitfloat` | integer candidates only |
| `FID_NAT_ON=splitall` | every value a candidate, split always kept (stress test) |
| `FID_NAT_MUTATE=split` | no stores at loop exits; the checker must fail |

Limits: only spilled values are split (a callee-saved register held across
a loop that does not use it is not handed to the loop); loops with few
caller-saved registers (x86-64, RISC-V) rarely get one; a rotated loop or a
head laid out after its latch gets runs only; debug information describes a
split variable by its original vreg.

Tests: `tests/nattools/split_unit.fd` and `split_alloc_unit.fd` (build with
`fid ccompile`; planner, checker and whole allocation on hand-made and
random MIR, mutants rejected); `test_machine_split.fd` with
`tests/nattools/machine_split_check.sh` (`FILES=...` for the suite under
`splitall`); `test_machine_split_float.fd` with
`tests/nattools/machine_mi14_check.sh` (also `--nat` Windows' float
registers and the exception handler's saves).

## The greedy allocator (RA9)

`FID_NAT_ON=greedy` replaces the scan's assignment step with
`ng_greedy_assign`, in the style of LLVM's greedy and regalloc2's
backtracking allocators; everything after it (holes, hints, splitting, the
checker) runs unchanged. Ranges (copy-class representatives, as segments)
come off a max-heap, longest first. Each takes its copy partner's register,
else a free caller-saved one, else a free callee-saved one (`ng_reg_ok`,
`ng_seg_reg_ok`, IPRA masks); when none is free it evicts the register whose
interfering ranges are all lighter (at most `NG_GR_EVICT_MAX` evictions a
range, only by a heavier one), else it spills. It has no splitting of its
own and is not used with the fast allocator. On functions with thousands of
ranges it is slower than the scan (segment comparisons stop at 8 million a
function, then overlap of hulls counts as interference).

`FID_NAT_ON=greedycmp` with `--stats` keeps the scan and prints `[ra9] f: N
ranges; linear scan spills L (weight WL), greedy G (weight WG, E
evictions)`; with `greedy`, `[greedy] f: N ranges, E evictions, S spilled
before holes`. The function cache keys on `FID_NAT_ON`. It becomes the
default only if it passes the checker on the whole suite on every target,
never costs more total weight than the scan and is not slower on the
benchmarks.

Tests: `tests/nattools/greedy_unit.fd`, `tests/nattools/seg_unit.fd`,
`test_machine_greedy.fd` with `tests/nattools/machine_batch12_check.sh`;
`tests/nattools/greedy_compare.sh` (suite totals per target),
`tests/nattools/greedy_bench.sh` (benchmarks both ways).

## The fast allocator (RA14)

For debug builds: one pass for positions, no liveness fixed point, no
coalescing, weights or splitting. A value live in more than one block stays
in its frame slot; values local to a block share registers by one linear
scan. It runs with `fid emit --fast-alloc` (or `--fast`), `--debug`,
`FID_NAT_FAST=1` or `g_nat_fast`; the function cache's key holds the mode.
Every `fid emit` prints `[prof] native allocation: <ms>ms, fast allocator |
default allocator` (`g_nat_alloc_ms`). Tests: `test_machine_fast.fd`,
`test_driver_fast_alloc.fd`; timing: `tests/nattools/ra14_fast_alloc_time.sh
[--self]`, which fails when the fast modes' allocation is 10% of the build
or more (run it on a quiet machine).

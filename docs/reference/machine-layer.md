# The machine layer

The machine layer is fid's own native code generator for every target but
default Windows `emit` (which is pe_ir): Linux x86-64, AArch64 and RISC-V 64,
`--nat` Windows, macOS (Mach-O, docs/reference/cross-compilation.md) and
Cortex-M (docs/reference/cross-compilation.md).

| File | What |
|------|------|
| `compiler/mir.fd` | the machine IR (MIR): operations, blocks, liveness, printer, verifier, block parameters |
| `compiler/nat_ir.fd` | IR to MIR selection, MIR passes, register allocation, emission, layout, debug info |
| `compiler/nat_enc.fd` | encoders of the three targets, the selection evaluator (RL6), RVC, fixups |
| `compiler/nat_thumb.fd` | Cortex-M Thumb-2 code |
| `stdlib/linux_runtime/*.fd` | the runtime merged into every build (Linux system calls; `win.fd` for `--nat` Windows over kernel32/ws2_32; `darwin.fd`) |

A function goes: IR -> selection into MIR on virtual registers -> MIR passes
(fusions, branch fusion, jump tables, vectors) -> register allocation
(docs/reference/register-allocation.md) -> post-allocation rules while the
MIR is emitted -> layout, RVC, fixups -> image (docs/reference/image-writer.md).
This is the only allocation path: the pre-MIR `ng_regalloc` path and
`FID_NAT_OFF=mir` were removed (FC10). `python3
tests/nattools/fc10_direct_path_check.py` is the static regression; its
`--compile` option checks `nat_ir.fd`, emits hello with `FID_VERIFY=1` for
Windows x64, Linux x64, AArch64 and RISC-V, and runs the Windows image on a
Windows host. That focused check does not replace the native target suites.
Calling conventions and tail calls: docs/reference/calling-conventions.md,
docs/reference/calling-conventions.md (tail calls). Sizes: docs/reference/counts.md; what passes
where: docs/reference/status.md.

Switches, used throughout this page:

| Switch | Effect |
|--------|--------|
| `FID_NAT_OFF=<a,b>` | turn passes or rules off (`ng_on`) |
| `FID_NAT_ON=<a,b>` | turn opt-in passes on (`ng_opt_in`: `greedy`, `greedycmp`, `splitall`, `bparams`, `relink`, `rvc`, ...) |
| `FID_NAT_MUTATE=<a>` | make a rule wrong on purpose so a check can be seen to catch it (`ng_mutant`; never in a real build) |
| `FID_VERIFY=1` | the MIR verifier, the allocation checker and the selection check (RL6) |
| `FID_NAT_DUMP=<function>` (or `*`) | print the function's MIR |
| `fid emit --stats` | one line per pass and function (`[split]`, `[lf20]`, `[shrinkwrap]`, ...) |

The full list of switches is docs/verification/kill-switches.md;
`scripts/switch-check.sh --list nat` reads them from the code and
`scripts/pass-matrix.sh` runs the suite with each one off.

## The machine IR (MIR)

`compiler/mir.fd` (MI1) holds the target-free part:

| What | Where |
|------|-------|
| an operation: `op`, register fields `r0 r1 r2`, immediates `i0 i1 i2` | `MInst`, `mi_new` |
| operation codes | `MO_LI` .. `MO_BARG`, `MO_LAST` |
| operand kinds: compares, extensions, panics | `NCC_*`, `NEXT_*`, `NP_*` |
| first virtual register | `NG_VBASE` (64; below it a physical register) |
| what an operation reads (`1` r0, `2` r1, `4` r2), whether it defines r0 | `mi_use_mask`, `mi_defines` |
| branches, calls, block ends | `mi_is_br`, `mi_is_cond_br`, `mi_is_call`, `mi_ends_block` |
| blocks, successors, liveness | `MBlocks`, `mi_blocks`, `mi_liveness` |
| printer | `mi_op_name`, `mi_text`, `mir_listing` |
| verifier | `mir_verify`; nat_ir's `ng_mir_verify` adds the target's checks |

A register field holds a vreg or a physical register (0..31; on x86-64 also
60, the zero operand of a compare). Immediates hold constants, labels
(`MO_PLACE` places one), frame offsets (`MO_LDSLOT`, `MO_STSLOT`,
`MO_SLOTADDR`) and kinds. A new operation is added in mir.fd (code,
`MO_LAST`, use mask, `mi_op_name`, `mir_verify`) and selected and emitted in
nat_ir.fd.

### Block parameters

```
place 100            the block's label
bparam v69 0         r0 = parameter i0 (right after the place, from 0)
bparam v70 1
...
barg v72 100 0       the edge to label 100 passes v72 as parameter 0
barg v71 100 1       (right before the block's jump, or at the end of a
bnez v72 100         block that falls into a labeled block)
```

An edge's arguments are one parallel copy. Before a conditional branch they
name their edge by label (taken, or the label fallen into). `mir_verify_bparams`
checks numbering, that a parameter is written only by its `bparam`, that
arguments sit together at the block's end and that every edge passes each
parameter of its target once. `mir_bparams_form` makes every vreg written
more than once (except the struct-result pointer) one vreg per write, with
block parameters where such values are live (SSA; `mir_bparams_ssa_check`);
it leaves a function alone when the entry block has a label or the function
takes a label's address (`MO_ADDR`). `mir_bparams_lower` takes the form out
again (moves sequenced by `mir_par_moves`; a taken conditional edge goes
through an edge block after the function's end).

`FID_NAT_ON=bparams` (off by default) runs the round trip on every function
before allocation (`ng_bparams_round`; not in `@constant_time` code or a
function with a jump table). Debug information does not follow renamed
vregs. Checks: `tests/nattools/bparam_unit.fd` (verifier mutants, 300 random
functions run before, in and after the form);
`tests/nattools/machine_bparams_check.sh` (`test_machine_bparams.fd` on
every target with and without the switch, under `FID_VERIFY=1`).

## Instruction selection (TG1, TG2)

Instructions are selected from a table of rules written as Fides data.
`ng_isel_rows`, `ng_isel_rows_tg1` and `ng_isel_rows_tg1b` build the rows;
`ng_isel_build` groups them by `(arch, op)` and sorts each group by cost. A
row is `[arch, op, form, cost, pre, arg, parg]`: `form` (`NG_IF_*`) is the
instruction or short sequence and `arg` its operand; `pre` (`NG_IP_*`) is
the precondition and `parg` its operand (an immediate class such as
`IMM_S12`, `IMM_MOVZ`; a compare kind; the zero register; a short branch; a
displacement the target's load holds; an indexed form; float registers; an
element scale). `ng_isel_mi` takes the cheapest rule whose precondition
holds and whose form does not decline. `ng_mi_dispatch` tries the table for
every operation `ng_isel_covers` names; the hand-written selection (`ng_li`,
`ng_load`, `ng_brcc`, `ng_fbin`, ...) runs otherwise and with
`FID_NAT_OFF=isel`.

| Family | MIR | Notes |
|---|---|---|
| ALU | ADD, SUB, MUL, AND, OR, XOR, SHL, SAR, SHR, ADDI | x86-64 two-operand and LEA; AArch64 three-register, MADD / MSUB; RISC-V R-type |
| Constants | LI | x86-64 `xor` / `mov r32` / `movabs`; AArch64 MOVZ / MOVN / MOVK; RISC-V ADDI / LUI+ADDIW / chain |
| Shift by a constant | SHI | formed by `ng_fuse_addi` (`FID_NAT_OFF=shi`) |
| Element address | ADDSHL | x86-64 scaled LEA; AArch64 ADD lsl; RISC-V Zba shNadd or SLLI+ADD |
| Compares | SETCC, BRCC | TEST / CMP + SETcc / Jcc; CMP + CSET, CBZ, B.cond; SLT(U), B<cc> short or over JAL |
| Loads, stores | LOAD, STORE, LDX, STX | every size and sign; displacement through a scratch register when out of reach |
| Negation, extension | NEG, NOT, EXT | MOVSX / MOVZX; SXTB..UXTW; Zbb / Zba or shifts |
| Floats | FBIN, FCMP, I2F, F2I | float registers (MI25), else the bits through the scratch pair |
| Vectors | VBIN | SSE2 / AVX2 / NEON / RVV ([below](#vector-operations-tg11-op21)) |
| Division | DIV, REM, MULH | x86-64 over rax:rdx; SDIV / UDIV (+ MSUB); RISC-V M |
| Sign mask | ASR63 | |
| Bit operations | ANDN, BLSR (kinds BLSR / BLSMSK / BLSI) | BMI1 under `--cpu x86-64-v3|v4`; Zbb ANDN under `--cpu`; else two instructions |
| Select | CSEL | CMOVcc; CSEL; Zicond (`--cpu rva23u64`) or a branch over a move |
| Test bit and branch | TBNZ | TEST / BT + Jcc; TBZ / TBNZ; the bit to the sign then BLT / BGE |
| 32-bit | OPW | RISC-V ADDW / SUBW / MULW |
| Memory operand | ALUM | x86-64 `op r, [m]` ([memory operands](#memory-operands-op18)) |

Not in the table (hand-written selection): moves, calls, jumps, jump tables,
BNEZ / BEQZ, PANICIF / TRAP, prologue and epilogue, slot and argument
accesses (SLOTADDR, LDSLOT, STSLOT, LDIN, STOUT), COPY, F32BITS, BRCCM /
SETCCM / ALUMST and vector operations other than VBIN.

Checks under `FID_VERIFY=1` (once per build, from `nat_sel_check`):

- every case of `nat_enc.fd nat_sel_cases` is run by the selection evaluator
  ([RL6](#translation-validation-of-selection-rl6)) and its bytes must equal
  the hand-written selection's;
- `nat_isel_mem_check`: loads, stores, compare-and-branch and float
  operations give the same bytes from the table as by hand;
- `nat_isel_rule_check`: each rule alone, on random operands drawn until it
  is the rule the table would pick, against the operation's meaning (a rule
  no draw reaches is an error);
- `nat_isel_tg1b_check`: the `tg1b` rows (division, conversions, bit
  operations, select, TBNZ) byte for byte against the hand-written selection
  over every register shape that changes the code, and again under each
  `--cpu` that changes a rule.

Mutations: `isel`, `iselimm`, `iselcc`, `iseldiv`, `shi`. Tests:
`test_machine_isel.fd`, `test_machine_isel_tg1.fd`, `test_machine_isel_tg1b.fd`,
`test_machine_rules_random.fd`; scripts `tests/nattools/isel_table_check.sh`,
`isel_rules_check.sh`, `isel_tg1b_check.sh` (images byte-identical with
`FID_NAT_OFF=isel`), `rule_mutation_check.sh`.

## Memory operands (OP18)

Folds on the MIR before allocation:

| Fold | Targets | MIR | Switch |
|------|---------|-----|--------|
| a load read once by an ALU operation (`add r, [m]`) | x86-64 | `MO_ALUM` (`ng_fuse_ldop`) | `ldop` |
| a load read once by a compare, branch or SETCC (`cmp r, [m]`, `cmp size [m], imm`) | x86-64 | `MO_BRCCM`, `MO_SETCCM` (`ng_fuse_memcmp`) | `memcmp` |
| `p.f = p.f op x`, op add, sub, and, or, xor | x86-64 | `MO_ALUMST` (`ng_fuse_rmw`) | `rmw` |
| an extension of a load done by a narrower load | all | 1-, 2-, 4-byte `MO_LOAD` / `MO_LDX` (`ng_fuse_ldext`) | `ldext` |
| a multiply whose product an add or sub reads (`madd` / `msub`) | AArch64 | at emission (`ng_a64_mac`) | `madd` |

Rules (`ng_fb_*`): only vreg moves, constants and line rows may sit between
the load and its user (no store or call), the base is not written in
between, and nothing else reads the loaded value (`ng_fb_deletable`,
`ng_fb_deletable_def`). A checked add keeps its load (it reads the operands
again for the overflow test); only wrapping arithmetic and bit operations
become read-modify-writes. A compare against a constant on a narrow field
adjusts its kind to the field (`ng_memcmp_cc`). Narrow loads rely on all
three targets being little-endian. Mutations `memcmp`, `rmw`, `ldext`.

Checks: `tests/nattools/memop_unit.fd` (also run by `FID_VERIFY=1` builds),
`test_machine_memop.fd` with `tests/nattools/machine_memop_check.sh`,
`test_machine_ldop.fd` with `machine_batch9_check.sh`,
`tests/nattools/enc-oracle-op18.py` (encoders against clang).

## Struct results in two registers (OP12)

A function that returns a struct of one or two words (a pair, an
`Option<i64>`, a `Result` of a word) and whose every caller calls it
directly returns it in argument registers 0 and 1 (`ng_rr_plan`,
`ng_rr_analyze`, `ng_rr_callee_rewrite`; `FID_NAT_OFF=retregs`). The caller
stores the registers into its result slot (`ng_rr_caller_rewrite`) and
`ng_rf_promote` keeps that slot, and the locals it is copied to, in vregs
(`FID_NAT_OFF=retfwd`): field loads become moves (or shift and extend),
field stores masked inserts. A slot qualifies only when every vreg holding
its address is moved, offset by a constant, loaded or stored through,
copied, or passed as the hidden argument of such a call. Its `slotaddr` then
becomes a constant 0 (LF24), so a `match` on the result reads the two
registers directly. A `Result` whose payload owns memory is dropped through
a call that takes the slot's address and stays in memory; a struct of more
than two words keeps the hidden result pointer
(docs/reference/calling-conventions.md).

Checks: `tests/nattools/retfwd_unit.fd`; `test_natabi_retfwd.fd`,
`test_natabi_retregs.fd` with `tests/nattools/machine_retfwd_check.sh`;
`test_natabi_optmatch.fd` with `machine_optmatch_check.sh` (no memory
operation or `slotaddr` left in `index_or`, `div_or`, `count_found`).

## Branch conditions in the flags (RA19)

After select formation (MI24), compares that only feed a branch become one
`BRCC x, y, cc, L`, so the 0/1 value is never in a register:

| Rule | Function | Switch |
|------|----------|--------|
| `SETCC`, copies, then `BNEZ` / `BEQZ` in one straight stretch, up to 32 other instructions between | `ng_fuse_branches` | `brgap` |
| dead reads of the compare's value removed first | `ng_dead_mir` | `deadmir` |
| `!c` (an XOR with an `LI 1`) in the chain flips the condition; the `LI` goes too | `ng_fb_not_of` | `brnot` |
| an extension of the 0/1 (`EXT d, s`, in-place `EXT v, v`) is followed like a copy | | `brext` |
| `a < b && c < d`, `a < b || c < d`: the `CSEL` of two compares becomes two compare-and-branches | `ng_fuse_andor` | `brandor` |
| the compare in a dominating block (`val c = a < b; ...; if c`), `!` and EXT allowed in the chain | `ng_fuse_xblock` | `brxblock` |

`ng_fuse_xblock` requires the compare's operands to be written once, in its
block, before it, and its value and copies to be used by the chain only; an
in-place EXT or `!` is followed to the value's earlier definition in the same
block. The operands then live to the branch instead of the bool, which may
spill more. Mutations `brnot`, `brandor`, `brxblock`, `brgap`.

Not covered: `while a && b` heads select formation leaves alone, `&&` / `||`
whose second operand has a call, and RISC-V without Zicond (no select): these
keep a SETCC.

Checks: `test_machine_brflags.fd`, `test_machine_brflags2.fd`;
`tests/nattools/machine_ra12_ra19_check.sh` (fewer SETCCs than with the
switches off, no CSEL left in `and_if` / `or_if`, mutations change the
output), `machine_ra19_more_check.sh` (also sums spills with and without
`brxblock`). Both count per function, so inlining can hide what they look
for.

## Shrink wrapping (RA12)

`ng_sw_plan` decides, for each callee-saved register a function uses, where
it is saved and which exits restore it; the prologue still builds the frame
record.

- Blocks are the MIR's, plus an edge block on each fall-through into a
  labelled block (a save or restore before a loop head then runs once).
- The save point of register k is the nearest common dominator of the blocks
  that name k, moved up until it qualifies; the entry block means the
  prologue.
- Without restores (`ng_sw_ok`): the save point is on no cycle and dominates
  every exit it reaches (an epilogue, or a call that may become a tail jump).
- With restores (`ng_sw_rest`): when the save point reaches an exit outside
  the part it dominates (`if rare { calls }`), k is restored where each way
  leaves that part; a forward walk over saved / not saved checks the plan.
- Slots do not move. `.debug_frame` describes the prologue's saves only.
- Limits: up to 4096 blocks and 64 candidate checks a function; an
  address-taken or called label stops the plan.

Switches: `FID_NAT_OFF=shrinkwrap` (everything in the prologue),
`swrestore` (no early restores). `--stats`: `[shrinkwrap] <fn>: the prologue
saves A of B callee-saved registers, the others at N later points, restored
early at M`. Tests: `test_machine_shrinkwrap.fd`, `test_machine_shrinkwrap2.fd`;
`tests/nattools/machine_ra12_ra19_check.sh`.

## Jump tables (MI27)

`IrFunction_form_switches` (compiler/ir.fd, ME28) turns a compare chain of
4 or more keys on one value into `Inst::Switch`; a `match` on a narrow
integer does too (`ir_sw_word`: every backend holds narrow values in
canonical form and compares the whole word). The machine layer lowers a
Switch to a jump table when `ng_jt_span` says so (at least 4 keys filling
40% of a span of at most 1024, and not a switch the bit tests do in one AND
per block), else to `ir_switch_plan`'s tree of equality tests, bit tests
and signed compares.

`ng_gen_jtab` records `sub ix, x, lo` (when lo != 0), `jtab ix` (`MO_JTAB`,
i0 the default, i1 = n), n `jte` entries (`MO_JTE`) and a `jmp default`.
`jtab` and `jte` count as conditional branches to their labels
(`mi_is_cond_br`), so liveness and the allocator see every target. Passes
that put code on a fall-through or move blocks leave a function with a
table alone (`mi_has_jtab`): splitting, shrink wrapping, block parameters,
cold layout, select formation. `mir_verify` checks that `jtab` is followed by
exactly n `jte`s.

`ng_jtab_emit` uses the address scratch registers only; each entry is 4
bytes, the target's offset from the entry (`NATFIX_SELF32`), so PIE, PE,
Mach-O and object files need no relocation. The bounds check is unsigned
after the subtraction, so every value outside `[lo, lo + n)` takes the
default.

| target | sequence |
|--------|----------|
| x86-64 | `mov r11, n-1; cmp ix, r11; ja dflt; lea r10, [rip+T]; lea r10, [r10+ix*4]; movsxd r11, [r10]; add r10, r11; jmp r10; T:` |
| AArch64 | `mov x17, n-1; cmp ix, x17; b.hi dflt; adrp/add x16, T; add x16, x16, ix, lsl #2; ldrsw x17, [x16]; add x16, x16, x17; br x16; T:` |
| RISC-V | `li t5, n-1; bgeu t5, ix, +8; jal dflt; auipc/addi t0, T; slli t5, ix, 2; add t0, t0, t5; lw t5, 0(t0); add t0, t0, t5; jr t0; T:` |

Switches: `FID_NAT_OFF=jtab` (the tree), `FID_SWITCH=off` (no Switch: the
compare chain). Tests: `test_machine_jtab.fd` with
`tests/nattools/machine_jtab_check.sh` (every Linux target, `--nat`, PIE);
`test_irswitch_narrow.fd` with `machine_switch_narrow_check.sh`.

## Vector operations (TG11, OP21)

| MIR op | Meaning | x86-64 (SSE2 / AVX2) | AArch64 NEON | RISC-V V |
|--------|---------|----------------------|--------------|----------|
| `MO_VLD` | `V[k]` = w bytes at `r1 + i0` (unaligned) | movdqu / vmovdqu | ldr q | vle64.v |
| `MO_VST` | w bytes at `r0 + i0` = `V[k]` | movdqu / vmovdqu | str q | vse64.v |
| `MO_VBIN` | `V[d] = V[d] op V[b]`, op an `NVK_*` kind | paddq..divpd / VEX | add..fdiv | vadd.vv..vfdiv.vv |
| `MO_VSPLAT` | every 64-bit lane = `r1` | movq + punpcklqdq / vpbroadcastq | dup .2d | vmv.v.x / vfmv.v.f |
| `MO_VLANE` | `r0` = lane 0 or 1 | movq, pshufd | umov / dup d | vmv.x.s, vslidedown.vi |
| `MO_VZMASK` | lanes zeroed where `V[b]` is +-0.0 (registers only) | pxor, cmpneqpd, pand | fcmeq #0.0, bic | vmseq.vi, vmerge.vim |
| `MO_VEND` | end of 256-bit code | vzeroupper | - | - |

The width `i1` is 16 bytes, or 32 under `--cpu x86-64-v3|v4` (AVX2). `MO_VBIN`
is selected from the table; `ng_vbin_hw` is the hand-written form and
`nat_vsel_check` compares the two byte for byte.

The vector class is four registers outside the float pool and the float
scratch pair (`ng_vphys`; `ng_vec_class_check` reports an overlap): x86-64
(System V and `--nat` Windows) xmm/ymm12..15, AArch64 v28..v31, RISC-V
v1..v4 (v0 is the mask). The allocator never sees them: a vector value lives
inside one IR instruction's lowering or in a vector home the producer picks.
Every vector register is caller-saved; `ng_vec_live_check` (part of
`ng_mir_verify`) rejects a read of a vector register that a call or a path
may have left empty. A loop that needs more vector values than four
registers keeps the rest in 16- or 32-byte frame slots past the locals
(`ng_vz_regs`, `ng_vz_pins`, `ng_vz_vslot`, up to `NG_VZ_HOMES` homes;
`FID_NAT_OFF=vzspill` keeps such a loop scalar); the vectorizer itself is
docs/reference/optimization.md (loop vectorization).

`ng_simd_call` lowers stdlib/simd.fd's f64 `add`, `sub`, `mul`, `div`,
`scale`, `dot` (`p_simd_*`) to a vector loop plus a scalar tail when both
Vecs hold 8-byte elements and `b` is at least as long as `a`; the bits equal
the elementwise loops of every other backend (`dot` adds in order, `x / 0`
is 0). The integer lanes `add_i64`, `sub_i64`, `and_i64`, `or_i64`, `xor_i64`
call `@wrapping` Fides loops `simd_lanes_*_i64`, which the machine layer
turns into the same vector loop when argument and result are `Vec<i64>`. Not
used for `@constant_time` functions, `--size` builds, RISC-V without V
(`--cpu rva23u64` or `rv64gcv`), or with `FID_NAT_OFF=simd`. f32 lanes and
`sum` stay calls.

Checks: `tests/nattools/simd_check.sh` (`test_machine_simd.fd` on run,
ccompile and every emit target, `FID_VERIFY=1`, disassembly, encoder
oracles), `simd_i64_check.sh` (`test_simd_i64.fd`),
`vectorize_spill_check.sh` (`test_vectorize_spill.fd`),
`tests/nattools/enc-oracle-tg11.py`.

## Post-allocation rules (TG17, TG7, TG8)

While the allocated MIR is emitted (`ng_mir_emit_pass`), a few rewrites run.
`ng_post_rules` gives each target's row and `ng_post_rule(g, name)` tests
the row and the rule's switch (`FID_NAT_OFF=<rule>`; `ng_post_rule_switch`
spells every rule out for `scripts/switch-check.sh`).

| Target | Rules |
|--------|-------|
| x86-64 (Linux, `--nat` Windows) | ldfwd, ldfwdmov, memop, cmpslot, rmwslot |
| AArch64 | ldfwd, ldfwdmov, wbidx |
| RISC-V 64 | ldfwd, ldfwdmov |

- **ldfwd** (`ng_ld_fwd`): a store of a spilled vreg to its slot followed by
  a read of that vreg becomes a register move, or nothing. Forgotten at a
  label, branch, call, a shrink-wrap save or restore, or a scratch load that
  writes the stored register.
- **ldfwdmov**: the forward survives a register-to-register `MO_MOV` that
  does not write the stored register, reads no spilled vreg, writes no slot
  and does not cross register classes. Mutation `ldfwdmov`.
- **memop** (x86-64): `op d, [rsp + off]` for a spilled ALU operand.
- **cmpslot** (x86-64, `ng_x64_cmp_slot`): `cmp r, [rsp + off]` for a compare
  or branch with one side spilled; the kind is swapped (`ng_cc_swap`) when
  the slot is the left side; `cmp qword [rsp + off], 0` against zero.
- **rmwslot** (x86-64, `ng_x64_rmw_slot`): `op [rsp + off], r` or
  `op qword [rsp + off], imm` when the destination and left operand share
  one slot (one vreg, or two coalesced vregs); not for MUL, `x op x`, or a
  rematerialized value.
- **wbidx** (AArch64, TG8): a pointer stepped by a constant becomes a load
  or store with writeback. Before allocation `ng_wb_pair` moves the step
  `ADDI p2, p, c` (c in -256..255) up next to the access through p over a
  straight stretch that does not name p or p2; at emission `ng_a64_wb_fuse`
  joins the two instructions when the allocator gave p and p2 one register:

  | before | after |
  |--------|-------|
  | `ldr/str t, [n]; add n, n, #c` | `ldr/str t, [n], #c` |
  | `ldr/str t, [n, #c]; add n, n, #c` | `ldr/str t, [n, #c]!` |
  | `add n, n, #c; ldr/str t, [n]` | `ldr/str t, [n, #c]!` |

  It is done at emission because such a load defines two registers and a
  MIR operation one. Mutation `wbidx` swaps post- and pre-indexing.

Every target also drops a move whose registers came out equal, and before
allocation the MIR peephole `ng_peep` (OP19) removes branches to the next
block, threads jumps and drops redundant moves.

**BMI1 masks (TG7).** `ng_fuse_bits` forms `MO_BLSR` with a kind in i0 under
`--cpu x86-64-v3|v4`: 0 `a & (a - 1)` BLSR (`blsr`), 1 `a ^ (a - 1)` BLSMSK
(`blsmsk`), 2 `a & -a` BLSI (`blsi`). Without BMI1 `ng_blsr` uses two
instructions. Mutation `blsx`.

Checks: `--stats` prints `[ldfwd] N slot loads after a store became register
moves`. `tests/nattools/machine_tg17_check.sh [--matrix]`
(`test_machine_ldfwd.fd`, `test_machine_ldfwd2.fd` on every target, rules
on and off); `tests/nattools/tg78_unit.fd` (`nat_tg78_unit_check`),
`test_machine_tg7.fd`, `test_machine_tg8.fd` with
`tests/nattools/machine_tg78_check.sh` (counts the new instructions, runs
the images and mutants), `tests/nattools/enc-oracle-tg78.py`.

## Secrets in registers (LF20)

A function holds a secret (`NatFnRec.secret`) when the IR marks it
(`IrFunction.has_secret`: a `@secret` / `@sensitive` function, parameter or
local, or a `@zeroize` local) or it is `@constant_time`. pe_ir's side is
`PeirGen_wipe_frame` in compiler/pe_ir.fd.

At every return such a function:

1. zeroes `[sp, sp + save_off)` (`ng_wipe_frame`; every value, spill and
   argument slot, not the register save area). Switch `wipe`.
2. zeroes each register any call may clobber (`ng_wipe_regs`; switch
   `wiperegs`), except argument register 0 (the result), argument register 1
   for a two-word result, and a caller-saved pool register its clobber mask
   leaves out (IPRA callers keep values there):

   | target | integer | float / vector |
   |--------|---------|----------------|
   | x86-64 | rax rcx rdx rsi rdi r8-r11 | xmm0-xmm15 |
   | AArch64 | x0-x17 (never x18) | v0-v7, v16-v31 |
   | RISC-V | t0-t6, a0-a7 | ft0-ft11, fa0-fa7 |

   Callee-saved float registers come back from the save area; RISC-V's V
   registers are not zeroed; a leaf zeroes its registers too. Such a
   function makes no sibling-call jumps (`ng_tail_fn_ok`).

Secret values spill last: `ng_secret_ids` starts from the IR's marks
(`IrFunction.zeroize_locals`, `IrFunction.secret_values`) and grows to a
fixed point (loaded from, stored into, or computed from a secret);
`ng_secret_mir` grows it once more on the MIR. Their spill weight gets
`1 << 40` (switch `secretregs`), which every allocator but the fast one
honours. A piece of a split value is as secret as the value.

Checks: `--stats` prints `[lf20] <fn>: S secret values, R in registers; each
return zeroes W registers`. `tests/nattools/machine_lf20_check.sh`
(`test_machine_secret_regs.fd` on every target: R == S under pressure,
fewer with `secretregs` off, zeroing seen in the disassembly, outputs equal).

## Translation validation of selection (RL6)

Under `FID_VERIFY=1` every machine-layer build first runs
`nat_sel_check(arch)`: each operation is selected alone with physical
registers through `ng_mi_dispatch`, and the bytes are run by an evaluator of
the target's instructions (`compiler/nat_enc.fd`, section "RL6") on edge and
random values. A result other than the operation's meaning, or an
instruction the evaluator does not know, stops the build.

| Part | Function | Operations |
|------|----------|------------|
| integer | `nat_sel_eval_case` | LI, MOV, ADD..SHR, NEG, NOT, DIV, REM, MULH, SETCC, EXT, ASR63, ADDSHL, ADDI, SHI |
| floats | `nat_sel_eval_float` | FBIN, FCMP, I2F, F2I; f64 and f32, general and float registers |
| memory | `nat_sel_eval_mem` | LOAD, STORE, LDX, STX of every size and sign |
| branches | `nat_sel_eval_branch` | BRCC, BNEZ, BEQZ, TBNZ, short and long |
| calls | `nat_sel_eval_call` | argument setup then CALL / CALLR, both conventions |

The evaluator's state is 64 registers (float `32 + f`), the flags and a byte
memory (`NselM`) whose unwritten bytes hold patterns that test sign
extension both ways. Run directly: `fid ccompile
tests/nattools/selcheck_more_unit.fd` and run it (every part per target,
under `--cpu` x86-64-v3 and rva23u64, and 12 mutated selections that must be
rejected); also with `FID_NAT_OFF=fregs` and `isel`. Not covered: vector
operations (`nat_vsel_check`), the memory-operand forms
(`nat_memop_unit_check`), jump tables, prologue and epilogue, calls with
float arguments.

## RISC-V compressed instructions (TG9)

Every `fid emit --target riscv64-linux` executable uses the C extension's
2-byte forms (`NG_RVC_DEFAULT`, `ng_rvc_wanted`), through one pass after
layout:

| Setting | Effect |
|---|---|
| (none) | compress, quietly |
| `FID_NAT_ON=rvc`, `--size`, `--stats` | compress (or not) and report `[rvc] N of M instructions in 2 bytes: code A -> B bytes` |
| `FID_NAT_OFF=rvc` | never; wins over the rest |
| `--cpu rv64g` | never (no C extension) |

Not for `--obj` (relocations would need linker relaxation). The ELF's
e_flags say 5 (`EF_RISCV_RVC`) instead of 4, and the CIE's code alignment is
2 (`nat_code_align`).

`ng_rvc_pass` runs after the code's end label is placed, before data layout
and `NatEnc_resolve`. `nat_rvc_compress` keeps at 4 bytes every fixup word,
the second word of an AUIPC pair, the frame prologue (read by
`nat_has_frame` and `.debug_frame`), `jalr ra`, `ebreak`, `ecall`; copies
asm! thunks and `NATFIX_SELF32` entries as data on a 4-byte boundary; lays
out the code again with `nat_rvc_of`'s 2-byte forms; checks that every branch
still reaches (otherwise it refuses and the code stays as it was); and
rewrites labels, fixups and constant offsets. `ng_rvc_pass` then moves line
rows, frame rows, variable ranges and function sizes. Branches (`c.j`,
`c.beqz`, `c.bnez`), `c.jal`, `c.jalr` and `c.ebreak` are never made.
`nat_rvc_expand` is the inverse (for `fid disasm`).

Checks: `tests/nattools/rvc_unit.fd` (`nat_rvc_unit_check`, prints `rvc
ok`), `tests/nattools/enc-oracle-tg9.py` (every form against clang with
`.option rvc`), `tests/nattools/rvc_check.sh` (`test_machine_rvc.fd` and
others under qemu-riscv64, e_flags, sizes), and the suite with
`NATIVE=1 bash scripts/cross-test.sh riscv64-linux`.

### Code size mode (TG19)

`fid emit --size` (`g_nat_size`) prefers smaller code: no 16-byte loop-head
padding on x86-64 (`ng_code_align`), no inlined Vec calls (`vecinline`), no
vectorizers, no mid-end unrolling (`iro_cli_off`), RVC on RISC-V. Shared cold
panic blocks (MI6) and short branches (TG6) are on in every build.
`tests/nattools/tg19_size_check.sh` checks that the default image is smaller
than the uncompressed one and the `--size` one no larger.

## Runtime primitives (MI20)

Every native backend defines the same `nat_*` primitives, the machine code a
runtime cannot write in Fides; the list is `prim_interface_names()` in
compiler/checks.fd.

| Group | Names | Contract |
|---|---|---|
| system | `nat_syscall(n, a..f)` | a Linux system call by generic number; `-ENOSYS` on pe_ir |
| threads | `nat_clone_thread(entry, arg, stack_top, ctid, tls)` | starts `entry(arg)` with thread word `tls`; `*ctid` becomes 0 when it ends; the thread id or `-EAGAIN` |
| | `nat_tls_get()`, `nat_tls_set(v)` | the thread word |
| signals | `nat_sig_handler()`, `nat_sig_restorer()` | the handler's address (Windows: the vectored exception handler), the restorer's (0 on Windows) |
| atomics | `nat_atomic_load/store/add/cas` | 8-byte, sequentially consistent; `add` returns the old value, `cas` 1 or 0 |
| tasks | `nat_ctx_swap(save, sp)`, `nat_ctx_tramp()` | switch contexts; the trampoline a new context starts in |
| calls | `nat_call_fn(addr, nargs, argv)` | `addr(env 0, argv[0..8])` |
| traces | `nat_fn_table()`, `nat_fn_names()` | `[name, address]` pairs; `[address, name]` in address order, then `[end of code, 0]` |
| | `nat_frame_fp()`, `nat_frame_ret(fp)`, `nat_frame_next(fp)` | frame records |
| start | `nat_start_sp()` | `[argc][argv...][0][envp...][0]` |
| target | `nat_arch()`, `nat_os()`, `nat_fma(a, b, c)` | 1 AArch64, 2 RISC-V, 3 x86-64; 0 Linux, 1 Windows, 2 macOS; `a * b + c` rounded once |

The machine layer defines them all (`ng_prim_check` fails a `FID_VERIFY=1`
build when one is missing). pe_ir (`PeirGen_gen_nat_prims`,
`PeirGen_gen_nat_tables`) makes one only when a reached `extern "C"`
declaration names it (all of them under `FID_VERIFY=1`, checked by
`PeirGen_nat_check`); its arguments come in the C convention. Check:
`tests/nattools/mi20_prim_check.sh` (`mi20_prims.fd` on pe_ir and `--nat`,
`LINUX=1` for the Linux targets). stdlib/pe_runtime still calls some `pe_*`
twins (`pe_atomic_*`, `pe_call_fn`, `pe_ctx_swap`).

## Parallel MIR preparation and emission

`FID_NAT_PAR` defaults to 4 workers (0: serial, 1: worker code on the main
thread, 2..16: that many threads). Cache misses run MIR passes and register
allocation in dependency waves. Every worker has its own generator,
allocation state, diagnostics and labels; results and clobber masks are
committed at their serial positions. Cache hits and cache capture remain
serial, as does all emission with the cache on. Without the cache, the
existing ordered worker-buffer emitter runs too. The serial image is
preserved byte for byte. See [architecture.md](architecture.md#parallel-code-generation-on-the-machine-layer)
and `tests/nattools/fc8_par_alloc_check.sh`.

## pe_ir: function cache, threads and `--cpu`

pe_ir (`compiler/pe_ir.fd`) features that mirror the machine layer's:

- **Threads.** The functions of a large module (60,000 IR instructions) are
  generated on several threads: half the processors, at most 8, or
  `FID_PE_PAR=<n>` (0: none). A worker (`pe_par_worker`) emits one function
  at a time from offset 0 with a generator of its own and hands back the
  function cache's record of it; the main thread places the records in the
  serial order (`PeirGen_gen_par`), so the image is the serial one byte for
  byte. A function the cache cannot record is generated by the main thread.
  Workers write no module variable. One thread only: debug builds, a
  profile, frame metadata (`FID_PE_FRAME_METADATA=1`). Check:
  `tests/nattools/pe_par_check.sh`.
  With less memory left than the threads need (600 MB, and 100 MB each) it
  takes fewer (`inc.fd` `mem_fit_threads`).
- **IR freed early.** For `fid emit`, a function's IR is freed once its code
  exists. Each job's function is moved out of the module into a slot
  (`g_pe_par_fns`) that its worker empties; the module keeps the parameter
  and result types, which other functions' code reads. What needs whole
  functions (the types behind `dyn` calls, reachability) is gathered first.
  `FID_MEM_EARLY=0` keeps it all. Check: `tests/tooling/mem-early-check.sh`.
- **Function cache (B5).** `fid emit` / `build` for Windows saves each
  function's code before its references are resolved, keyed by its IR, by
  what a caller reads of each name it uses (`PeirGen_fc_fact`: its
  signature, whether it is defined, its result's range, ...) and by a salt
  (compiler hash, layouts, `FID_PE_OFF`, `FID_PE_CT_OFF`, `--cpu`,
  `--checked-alloc`, ...), in `<output>.fides-fncache.pe`. An edit that
  adds a function or a global keeps the other functions' entries. The file
  stays in memory as its bytes, and an entry is decoded only when it is
  used. `FID_PE_FNCACHE_VERIFY=1` generates every hit again and reports an
  entry that differs. The image is laid out from scratch every
  build, so it is byte-identical to one without the cache. Never cached:
  `@interrupt`, `@constant_time`, `asm!`, dyn values, calls to undefined
  functions, debug builds. `FID_FNCACHE=<path>` moves the file,
  `FID_FNCACHE=0` / `--no-fncache` / `--no-cache` turn it off,
  `FID_PE_FNCACHE_STATS=1` prints hits. Code: `PeirGen_fc_*`,
  `PeirGen_gen_cached`. Check: `tests/nattools/pe_fncache_check.sh`. The
  machine layer's cache is docs/reference/architecture.md.
- **`--cpu x86-64-v3|v4` (OP20).** `SHLX` / `SARX` / `SHRX` for variable
  shifts (`PeirGen_shift_bmi`) and `BLSR` for `x & (x - 1)`
  (`PeirGen_gen_blsr`); ANDN is not selected on pe_ir. No `--cpu`,
  `baseline` and `native` give the default image; an unknown name is an
  error (`nat_cpu_check`). Check: `tests/nattools/pe_cpu_check.sh`
  (`test_pe_cpu_bits.fd`).

Warm rebuilds in `fid serve` (SP8) and in-memory relinking (SP7) are in
docs/reference/incremental.md.

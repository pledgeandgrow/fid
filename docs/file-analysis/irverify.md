# irverify.fd — the IR verifier (own-backend roadmap ME4)

> **New doc, 2026-11-09.**

> **Dec 4:** 175 lines. Both Nov 9 findings are fixed: the clobber report
> (2g.53) and the stamp skip (`FID_VERIFY` is in the build key now,
> inc.fd:554). New since Nov 21: a `Switch`'s targets are checked, one per
> key, with distinct keys (ME28), and `fid emit-ir` verifies a `.fir` module
> as read (main.fd:10969). Callers and line numbers below are of Dec 4.

> **Nov 21:** 166 lines. The `asm!` clobber report is gone since
> `peir_inst_operands` (checks.fd), which it reads operands through, skips
> id -1 (known-bugs 2g.53, Nov 16). A stamp hit still
> skips it (`FID_VERIFY` is not in the build key, 2g.15). New on Nov 21:
> it rejected two suite programs after iropt (2g.109, fixed the same day —
> below; suite not re-run).
>
> **Nov 21 (5fb5516):** the two 2g.109 causes were fixed where they
> lived — the select-statement slot a dominated block found by name is an
> entry-block `Lowerer_txn_raw_slot` now (lower.fd), and `ime_remap`
> covers `PersistLoad`/`PersistSave`/`Backward` while
> `ime_unrenamed_uses` keeps values remap cannot rename (iropt_me.fd).
> Whether `FID_VERIFY=1` passes the two suite programs now is not
> re-checked here. Line numbers below are from Nov 9.

- **Path:** `compiler/irverify.fd`
- **LOC:** 177 (2026-12-04; 144 on Nov 9, 166 on Nov 21). Imports `ast`,
  `ir`, `checks` (`iro_cfg`, `iro_dominates`, `peir_inst_operands`),
  `iropt`. One constant: `IV_MAX_ERRORS = 20`.

**Role:** `ir_verify(module, stage)` returns at most 20 messages. Per
function it checks: each block's instructions exist and appear in one block
only; every operand is a parameter or an instruction of the function;
`Jump`/`Branch`/`Switch` targets are blocks of the function (a switch with
as many targets as keys, no key twice); a value is defined
before its use (earlier in the same block, or in a dominating block).
Unreachable blocks are not checked for dominance. It does not check
terminators, instructions after a terminator, or types (`IrModule_verify` in
ir.fd checks terminators).

## Callers

| Caller | Site | When |
|--------|------|------|
| main.fd `nat_verified` | :7983 | printing wrapper |
| main.fd `cmd_build`, native Linux / `--nat` | :9671-9703 | `FID_VERIFY` set: after lowering, iropt, rules, the e-graph |
| main.fd `cmd_build`, Windows pe_ir | :9984, :10003 | `FID_VERIFY` set: after lowering and iropt |
| main.fd `emit-ir` | :10969 | always: a `.fir` module as read |

Not on the C path (`ccompile`, `dump-c`) or `run`. Status: live, opt-in
(always on for `emit-ir`). The machine IR has its own verifier
(mir.fd `mir_verify`, nat_ir.fd `ng_mir_verify`), also under `FID_VERIFY`.

## Findings — verified

### FIXED (2g.53, Nov 16) — false error on every `asm!` clobber

Operands come from `checks.fd` `peir_inst_operands`, which includes Asm
clobber inputs with id -1 (lowering's encoding). :116 reports
"%N uses %-1, which is defined nowhere". Verified by a harness that builds
one function with `Asm(... clobber ...)` and calls `ir_verify`: 1 error for
the clobber (plus the expected ones for two bad operands). With s18.exe,
`FID_VERIFY=1 emit` on a program with a clobber printed nothing, so it is
not confirmed that that binary runs the verifier on that path.

### FIXED (2g.15) — skipped when the stamp says up to date

`FID_VERIFY` was not in the build key (inc.fd): a second `emit` to the same
output reported "up to date" and verified nothing (verified live Nov 9).
Dec 4: `FID_VERIFY` is among the environment variables of the key
(inc.fd:554), so turning it on rebuilds.

## Findings — code inspection

### INFO

- Asm outputs are not treated as uses (not in `peir_inst_operands`), so a
  bad output id goes unnoticed.
- Block params (`IrFunction_add_block_param`) have ids with no instruction
  and are not parameters: a use would be reported. Nothing creates them
  today.

## Fix order

1. Count Asm outputs as definitions/uses (INFO above), if a pass ever
   rewrites them.

## Verification state

All 144 lines read. Live: harness run of `ir_verify`; stamp skip observed.
Dec 4: all 175 lines read; callers and inc.fd's key list grepped.

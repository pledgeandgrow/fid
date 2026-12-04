# ir.fd — IR data model, indexes, reachability

> **Re-audited 2026-11-09** against the working tree. ir.fd has large
> uncommitted edits (+439/-117 against HEAD) and grew while this audit ran
> (2,733 → 2,908 lines): line numbers are from the last read.

> **Nov 21:** 5,991 lines; `Inst` has 44 variants; 33 modules import it
> (new: `ssa`, `tv`, `ir_ser`, `pgo`, `gpu`, `nat_thumb`, `comptime_eval`;
> 25 of the 33 are reached from main.fd). The pe_ir_stubs helpers (`pert_name`,
> `pe_runtime_alias`, `pe_ir_reachable_from`, ...) now live here. Fixed
> Nov 16 (known-bugs 2g.53): the reference list skips an `asm!` clobber
> (id -1). Still true: `IrModule_get_function` returns the function at the
> index `fn_index` holds without checking its name (SP10's position lookup
> next to it does check). Line numbers below are from Nov 9.

> **Dec 4:** 6,147 lines; `Inst` has 43 variants; 27 modules `use
> compiler::ir`. Fixed since Nov 21: `IrModule_get_function` goes through
> `IrModule_fn_pos`, which checks that the position still holds the name
> and rebuilds a stale index (FC30); `IrModule_add_function`,
> `replace_function` and `pe_module_has_fn` look up through it too (SP10:
> no scans). Still true: `IrModule_optimize` and `IrFunction_constant_fold`
> have no caller; `IrFunction_lookup_local` and `IrFunction_set_meta` scan.
> Line numbers in the findings are of Nov 9 unless marked.

- **Path:** `compiler/ir.fd`
- **LOC:** 6,133 (2026-12-04; 2,908 on Nov 9, 5,991 on Nov 21, 2,551 on
  Oct 22). Imports `ast` only.

**Role:** the typed SSA IR every stage after lowering shares: `IrType`,
`Effect`/`EffectSet`, `Region`, `BorrowKind`, `ValueMeta`, the 43-variant
`Inst`, `BasicBlock`, `IrFunction`, `IrModule`, `lower_type`, struct
layouts, string interning, the structural verifier, IR printing, source
maps. Since Oct it also holds the backend name resolution and call-graph
reachability shared by dead-function elimination, pe_ir and nat_ir
(moved from pe_ir_stubs.fd).

## Callers

Imported (Dec 4) by 27 modules: checks, codegen_c, compiler, comptime_eval,
debugger, egraph, gpu, inc, interp, ir_ser, iropt, iropt_me, irverify,
lockcheck, lower, main, nat_ir, nat_thumb, pe_ir, pe_ir_stubs, pgo, rules,
ssa, tv, veil, wasm, x86. (On Nov 9 the list also had autograd,
codegen_x64, hotreload, opt, pe, pir and regalloc, all deleted since.)
Every CLI command that compiles code reaches it.

| Function | Live callers |
|----------|--------------|
| `IrModule_verify` (:2561) | `fid verify` (main.fd:2682) |
| `IrModule_dead_function_elimination` (:2344) | iropt.fd:157 (`deadf` pass; emit/nat paths) |
| `pe_ir_reachable_from` / `_functions` / `_needed_functions` | iropt.fd:101, pe_ir.fd:471/651/770/4562/4647, DFE |
| `inst_value_refs` (:1229) | lower.fd ownership passes (:13519, :13730, :13765, :13822, :14014) |
| `IrModule_to_str` | `ir`/`dump-ir` (main.fd:465) |
| `IrModule_source_map` | `sourcemap` (main.fd:2723) |
| `IrModule_optimize` (:2005) | none (dead) |

## Indexes (AGENTS.md item 14)

| Index | Where | How it works |
|-------|-------|--------------|
| `IrFunction.inst_at` | :1365, kept by `IrFunction_emit` (:1463) | value id → position in `insts` + 1; 0 = no instruction (parameters, block params). `IrFunction_get_inst` (:1523) and `IrFunction_set_inst` are O(1). |
| `IrModule.fn_index` | :1627 | HashMap name → position + 1, filled lazily by `IrModule_get_function` (:1864) from `HashMap_len` on. Both wholesale replacements of `functions` clear it (ir.fd:2387 DFE, compiler.fd:3745). |
| `IrModule.struct_index` | :1630 | name → position + 1, kept by `IrModule_add_struct`; `IrModule_get_struct` (:1763) checks the name and falls back to a scan. |
| `IrModule.str_index` | :1633 | string → position + 1 in `string_constants`; `IrModule_intern_string` (:1778) is O(1). |

`IrFunction_get_meta` (:1531) reads `value_metas[id]` when its id matches,
else scans.

## Findings — verified (old doc re-checked)

- HIGH `inst_effects` misses `StructCopy`: **FIXED** (:1163, Write).
- MEDIUM `inst_value_refs` misses `StructCopy`: **FIXED** (:1256). The match
  now covers all 43 variants; it is live (lower.fd passes).
- MEDIUM `IrModule_verify` reads `Branch` fields in the wrong order:
  **FIXED** (`Inst::Branch(_, then_b, else_b)`, :2658). CHANGED: it is now
  reached by `fid verify`. It still checks block structure only; use-def
  and dominance live in irverify.fd.
- MEDIUM DFE strips functions reached through pointers: **FIXED**. Roots are
  main, `p_*`, C callbacks, externs; reachability follows calls (resolved to
  aliases and `pert_*`), `ConstFnRef`, `ConstStr` naming a function (thread
  entries), `dyn` methods by suffix, print formatters, autograd builtins and
  stub dependencies (`pe_stub_deps`). Live in iropt.
- MEDIUM linear lookups on the hot path: **FIXED** for `get_inst`,
  `get_function`, `get_struct`, `intern_string`, mostly fixed for
  `get_meta`. See the remaining scans below.

## Findings — code inspection

### FIXED (FC30; Dec 4 ir.fd:2858-2890) — `IrModule_get_function` trusts its index without a name check

:1874 returns `functions[at - 1]` without comparing the name
(`get_struct` does compare). A slot set to a function of another name, or a
`functions` list replaced without `HashMap_clear`, returns the wrong
function silently. Today every in-place `functions.set` keeps the name.

### FIXED (2g.53, Nov 16) — clobber operands are value id -1

`inst_value_refs` (Dec 4: ir.fd:2223-2236) skips an Asm input with id -1
now. Lowering still encodes a clobber as id -1. Nov 9 text:
`inst_value_refs` (:1309-1319) returns every Asm input id, including the
-1 of a clobber. Callers must skip ids < 0.

### INFO (perf) — scans left (PARTLY FIXED)

Fixed by Dec 4 (SP10): `IrModule_add_function`/`replace_function` and
`pe_module_has_fn` use `IrModule_fn_pos`. Not re-checked: `seen` in
`pe_ir_reachable_from`, DFE's membership test, `pe_sort_strs`. Still
scanning (Dec 4): `IrFunction_lookup_local` (:2435) and
`IrFunction_set_meta` (:4130). Nov 9 text:
`IrModule_add_function`/`replace_function` (:1821, :1836) scan by name
(O(F²) while lowering); `IrFunction_lookup_local` (:1510) and
`IrFunction_set_meta` (:2464) scan; `pe_module_has_fn` (:2128) scans all
functions and is called per callee and per `ConstStr` in reachability;
`pe_ir_reachable_from` keeps `seen` as a list (:2217); DFE tests membership
with a scan (:2377); `pe_sort_strs` is an insertion sort.

### INFO — dead code

`IrModule_optimize` (:2005; Dec 4 :3147) and `IrFunction_constant_fold`
(:2393; Dec 4 :4052) have no caller (still true Dec 4: constant_fold is
called only by IrModule_optimize, and compiler.fd:6731 only names it in a
comment). `constant_fold` indexes `blocks` by block id, which only holds
while ids equal positions.

### Inherited, unchanged

- `ir_type_size(Struct)` is 0; use `IrModule_type_size` for structs.
- `lower_type` maps `I128` to `I64`.
- `inst_effects` still ends in `_ => {}`; constants, casts and pointer
  arithmetic have no effects, which is intended.

## Fix order

1. A real clobber list in `Inst::Asm` (the -1 encoding is skipped, not gone).
2. Delete `IrModule_optimize` / `IrFunction_constant_fold`, or call them.
3. Indexes for `lookup_local` and `set_meta`; a set for `seen` and DFE.

## Verification state

All findings above checked by reading current source. `fid verify` was not
run in this audit. The file changed during the audit. Dec 4:
`IrModule_get_function`, `IrModule_fn_pos`, the add/replace functions,
`pe_module_has_fn`, `inst_value_refs`' Asm arm and the dead pair re-read;
importers counted with grep. The callers table above is of Nov 9.

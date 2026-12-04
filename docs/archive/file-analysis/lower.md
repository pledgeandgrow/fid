# lower.fd — AST → SSA IR lowering, with ownership (proposal 0004)

> **Re-audited 2026-11-09** against the working tree (lower.fd has uncommitted
> edits; another session may be editing it). Probes ran with the latest
> self-built compiler (`s18.exe`) on test files outside the repository.

> **Nov 21:** 27,881 lines; it also imports `ir_ser` (the lowered-IR
> cache, `FID_IRCACHE`) and `pgo` (`pgo_apply` at the end of `lower`).
> Fixed: the `asm!` clobber crash below (known-bugs 2g.53, Nov 16: the
> consumers skip an input with id < 0; lowering still stores the clobber
> as id -1); an uninitialised `var m: M;` assigned from a match payload is
> no longer freed twice (2g.2, Nov 15, test_uninit_match_payload); `var t
> = s` copies a struct's Vec fields (2g.3, Nov 15, test_struct_copy_vec).
> New open: a struct-returning function called through a function-pointer
> parameter gets the wrong arguments (2g.47), a global `u64` is read as
> signed (2g.72), `a ?? b` on an `Option<str>` is typed `i64` (2g.54, with
> the type checker), `FID_VERIFY=1` rejects test_ml_full after iropt
> (2g.109). The frozen bootstrap's `src/lower.rs` has none of the
> ownership section, which is why a fid built by fidesc runs out of
> memory self-compiling the tree (2g.79).
>
> **Nov 21 (5fb5516) — 2g.109's lowering half is fixed:** a `select`
> case's variable slot (and the `recv` slot) was emitted with
> `Inst::Alloca` into the current region — inside one case's block — and
> the next case and a later `select` found it by name in blocks it does
> not dominate. Both are now `Lowerer_txn_raw_slot` entry-block slots
> (:9201-9248). The mid-end half of the same bug is in iropt_me.fd.
> Still open: 2g.47, 2g.54, 2g.72, 2g.79. Line numbers below are from
> Nov 9.
>
> **Dec 4:** 38,002 lines. Imports `ast`, `ir_ser`, `cowcheck`, `ir`,
> `pgo`, `parser` (no longer `pe_ir`: the LOW finding below is fixed).
> `LOWER_COW`, `LOWER_ARG_SHARE` and the auto-drop passes are gone (CM3;
> FC32, Dec 3): only comments name them. Every call the lowering emits by a
> fixed name goes through `lw_rt_call` (FC22), which adds the runtime's
> effects (`lw_rt_effects`), so the MEDIUM effect finding is fixed. Still
> true: clobbers are id -1 (consumers skip them), `spawn scope` never
> emits `p_executor_spawn`. The module header (lower.fd:1-26) was
> rewritten Dec 4: it described the Rust port. Collapsed declaration lines
> remain (FC150): `module` and every `use` on line 28 with the next
> section's comment; `pub var g_lower_keep` and `fn lw_keep` on :5503;
> `const LOWER_REF_INDEX` and `fn Lowerer_ref_index_addr` on :17437; eight
> `const`s on :30398; and `LOWER_*` constants followed by the next
> function's `///` doc comment on :30391, :30394, :32724, :34622, :34623,
> :36895, :37368. `lw_keep` and `Lowerer_ref_index_addr` are hidden from a
> grep for `^fn`. Not changed here (code lines; other sessions edit the
> file).

- **Path:** `compiler/lower.fd`
- **LOC:** 38,029 (2026-12-04; 14,023 on Nov 9, 27,881 on Nov 21, 6,930 on
  Oct 22). 358 functions on Nov 9.

**Role:** lowers the checked, monomorphized AST into the `Inst` IR of
`ir.fd`. Builds the `IrModule` (layouts, externs, strings, globals), mangles
impl/trait methods, resolves named/default arguments, computes function
effects, and since Nov 7 inserts every ownership operation (dup, drop, move)
of proposal 0004. The entry point is `lower(program)` (lower.fd:2822).

## Callers

| Caller | Site | Reached from |
|--------|------|--------------|
| `compiler.fd` `lower_to_ir_module` | :2014 | `ir`/`dump-ir`, `pir`, `opt` (main.fd:462/546/617); `interpret_source*` (`run`, `test`, `bench`, `profile`); `veil`; `hotreload` (dead) |
| `compiler.fd` `lower_to_ir_module_with_path` | :2027 | `ccompile`/`compile`/`dump-c`/`split-c` (via `ccompile_source_with_path` :1826), `run` (:2082), `codegen`, `gpu`, `verify`, `sourcemap` (main.fd:2221/2322/2678/2719), `build_x86_linux` (:2382) |
| `compiler.fd` `compile_to_wasm` | :1863 | `wasm` |
| `compiler.fd` `build_executable` | :2135 | `build --native` |
| `main.fd` `cmd_build` | :2885, :2923, :2976, :3057, :3152 | `build` / `emit` (pe_ir PE, ELF, bare, nat_ir Linux / `--nat`) |
| `debugger.fd` | :794 | nothing imports debugger.fd (dead) |

`tests/selfhost/test_lower.fd` and `test_mut.fd` import it directly.

## Switches (all `const`, no environment variable)

| Name | Value | Effect |
|------|-------|--------|
| `LOWER_RC` (:12230) | **true** | Proposal 0004 ownership: a variable owns its value and is dropped at scope end; reads borrow; keeping a value takes an owner (`Lowerer_rc_own_value`); temporaries are dropped at statement end; parameters are borrowed. Off: the old auto-drop passes run instead. |
| `LOWER_BOX_RC` (:12234) | true | `Box::new` makes a counted block (`Box_dup`, `Box_drop_t`). Off: a Box is never freed. |
| `LOWER_INLINE_STRUCTS` (:12239) | true | Structs go into a Vec's buffer through `Vec_push_mem`/`Vec_set_mem`/`Vec_insert_mem` (size ≤ 232 words). Off: each struct element is a heap copy. |
| `LOWER_STACK_VECS` (:13432) | true | LF13: a local Vec that never leaves its function keeps its 40-byte header on the stack (`Vec_init_typed`, `Vec_drop_inplace`). |
| `LOWER_CANCEL_SHARES` (:13664) | true | LF15: a `Vec_share`/`HashMap_share` only read before its drop is not made. |
| `LOWER_LITERAL_SLOTS` (:13666) | true | LF17: string slots that only hold literals are not counted. |
| `LOWER_COW` (:7357) | **false** | Proposal 0001 copy-on-write shares and struct Vec-field shares. Superseded by `LOWER_RC`; must stay off (double frees). |
| `LOWER_ARG_SHARE` (:7363) | false | Callers pass a share of each by-value Vec argument. Only acts with `LOWER_COW`. |

`RC_NONE..RC_BOX` (:12241-12246) are kind codes, not switches.

## What it does now (features the Oct doc missed)

- **Ownership section** (:12220-14023): kind of a type (`Lowerer_rc_kind`),
  dup/drop (`Str_dup`/`Str_drop`, `Vec_share`/`Vec_drop`,
  `HashMap_share`/`HashMap_drop`, `Box_dup`/`Box_drop_t`, generated
  `__own_dup_N`/`__own_drop_N` per struct/enum and the `__p_mem_drop` /
  `__p_mem_dup` dispatchers), temporaries per statement (`Lowerer_lower_stmt`
  wrapper :5777 → `Lowerer_rc_flush`), scopes and loops, move on last use
  (`Lowerer_rc_move_last`, `Lowerer_rc_try_move`), borrow instead of copy
  (`Lowerer_rc_borrow_copy_ok`), parameters copied at entry only when the
  body changes them (:4224-4246).
- **Post passes in `lower()`** (:2822): `lw_rc_cancel_pairs` (dup+drop pairs,
  LF15, LF17) and `lw_rc_stack_vecs` (LF13).
- Value types: `Vec::filled` (`Vec_filled_typed`, :5246), integer-key HashMap
  detection, struct elements stored inline, element type ids (16 + index,
  `P_TID_BOX` for boxes).
- Concurrency: async task adapters for f64/struct arguments
  (`Lowerer_emit_task_adapter`, H9), `parallel` branches lifted to threads
  (`Lowerer_lift_parallel_branch`, H7), `spawn scope` / `cancel scope`
  (:6563, :6572), `await` restores f64/struct/pointer results (:10075).
- Effects: `do` with a continuation closure and `resume` (L3A,
  `Lowerer_lower_do_with_continuation` :4535, `Stmt::Resume` :6553); a
  `handle` ending a function gives its value (`Lowerer_lower_tail_handle`).
- `&T`/`&mut T` parameters tag `ValueMeta.borrow_kind` (LF1, :4129).
- Source line on every value (`Lowerer_emit_inst` :1250), C callbacks
  (`Lowerer_c_callback`), borrowed `&str` (M11), `p_str_concat_int` fusion,
  `select` statement, if/match as values (`lw_value_tail`).

## Findings — verified live

### FIXED (2g.53, Nov 16: consumers skip id -1; the encoding remains, lower.fd:24027 Dec 4) — `asm!` with a `clobber` inside a loop crashes every compiled backend

Lowering encodes a clobber as an input operand with value id -1
(`StringValueId_new("CL:" + reg, -1)`, :10186). `checks.fd`
`peir_inst_operands` passes the -1 on and `peir_loop_facts` does
`Vec_set(-1)`. Probe (`while` loop holding `asm!("nop", clobber("rax"))`):
`fid run` prints 3; `dump-c` and `emit` (default PE and `--nat`) panic
"Vec index out of bounds" in `peir_loop_facts`. The native Linux path
rejects any clobber ("in(\"CL:rax\") is not a 64-bit register"), and
`irverify` reports the -1 as "defined nowhere" (see irverify.md). Fix: give
clobbers their own list in `Inst::Asm`, or have every consumer skip ids < 0.

### Fixed since Oct 23

- `await` / `spawn` under `run`: FIXED. `spawn f(21)` then `await` prints 42
  (interp.fd now runs `p_thread_spawn`/`p_future_poll`).
- `Expr::Coalesce` unreachable / unbound block params: FIXED. `??` lowers
  through a result slot (:9792); `o ?? 7` prints 7. No code calls
  `Lowerer_add_block_param` any more (:1427 is unused).
- `borrow_kind` never set: CHANGED. Reference parameters are tagged (:4129);
  `Expr::Ref` allocas still are not.
- `Stmt::Resume`/`SpawnScope`/`CancelScope` missing: FIXED, all three lower.
- Ownership end to end: a Vec of structs with str and Vec fields plus a Box,
  `run --leaks` (CC=zig cc): "every block was freed"; `var b = a; b.push(2)`
  leaves `a` at length 1 under `run` and `emit`.

### STILL TRUE

- `str` slicing (`s[1..3]`): the typechecker still rejects it ("cannot index
  type str"); lower has no `p_string_slice`.

## Findings — code inspection

### FIXED (FC22; Dec 4 lower.fd:714-746) — calls emitted with an empty effect set

Dec 4: the sites below emit through `lw_rt_call(name, args, ret, extra)`, which adds
`lw_rt_effects(name)` (Read, Alloc, the `runtime_effects` table, else Write) to the `extra`
set, so a spawn, poll or `Vec_set` is no longer pure to `purecse`. Nov 9 text:

`p_thread_spawn` (:4872, :6361, :6405, :10148), `p_future_poll`,
`p_executor_new/run_all/cancel` (:6566-6576), `Vec_set` for `v[i] = x` and
`v[i] op= x` (:5613, :5642), `Vec_get`, `p_vec_get` (:9407), `p_malloc` (6
sites) and `p_chan_try_recv` (:5715) get `EffectSet_new()`.
`runtime_effects` (:354) is applied only on the method/assoc/call paths
(:6822, :6944, :7974). iropt's DCE never drops calls, so nothing is removed,
but `rules.fd` `ru_ext_effects` builds a callee's visible effects from
`inst_effects`: a function whose only effect is a spawn looks pure to
`purecse`. A probe (`start()` = `spawn work()`, called twice) reported
"0 pure calls merged" on aarch64, so no miscompile was seen.

### LOW — `spawn scope` does not use its executor (STILL TRUE Dec 4: `p_executor_spawn` is registered at lower.fd:4221 and emitted nowhere)

`spawn` inside a scope still emits `p_thread_spawn`; `p_executor_spawn` is
registered (:2254) but never emitted. The join works only because the C
runtime's `p_executor_run_all` joins every thread ever spawned and ignores
`exec` (codegen_c.fd:6114). With C the probe printed 6 three times. The PE
backend (`emit`) refuses these programs (`pe_ctx_swap`).

### LOW — `Expr::Index` treats any `I64` receiver as a Vec

STILL TRUE (:9366): `ir_type_eq(arr_ty, IrType::I64)` → `p_vec_get`.
Latent (the typechecker rejects indexing non-collections).

### FIXED (Dec 4: no `use compiler::pe_ir` in lower.fd) — `use compiler::pe_ir` only for `peir_inst_operands`

lower.fd:35 imports pe_ir (and so pe_ir_enc, pe_ir_stubs) to reach a
function that lives in checks.fd. That is the import AGENTS.md item 17 warns
about. `use compiler::checks` is enough.

### FIXED (CM3; FC32, Dec 3) — dead code kept behind switches

Dec 4: `LOWER_COW`, `LOWER_ARG_SHARE`, `lw_auto_drop_*`, `Lowerer_emit_struct_share` and
`Lowerer_emit_vec_share` are gone; `Lowerer_readonly_copy_in` (:18525) remains, used by the
ownership lowering. Nov 9 text: `lw_auto_drop_vecs`/`lw_auto_drop_strs` and helpers (:3223-3896, about 670
lines) run only with `LOWER_RC` off. `Lowerer_emit_struct_share` (:1328),
`Lowerer_emit_vec_share`, `Lowerer_readonly_copy*` and the copy-on-write
parts of `Lowerer_emit_inst` run only with `LOWER_COW` on.

### OBSOLETE (the constant is gone) — stale comment on `LOWER_COW`

The doc comment (:7347-7356) says "On since Nov 6"; the value is false and
the Ownership section says it is replaced.

### Not re-checked / unchanged inherited notes

- `Expr::ComptimeReflect` → `ConstInt(0)` (:10163) and `Expr::Yield`
  evaluating its operand only (:10156): unchanged, not probed.
- Without a handler, `do` evaluates its arguments and continues (:4555).

## Fix order

Dec 4:

1. A real clobber list in `Inst::Asm` (the id -1 encoding is skipped, not gone).
2. Emit `p_executor_spawn` inside `spawn scope`.
3. Split the collapsed declaration lines (FC150).

## Verification state

Static: all switches, `lower()`, the Ownership section headers, the
statement wrapper, parameter copies and the old findings' sites read in
current source. Live (s18.exe): asm crash (dump-c, emit, emit --nat),
await/spawn and `??` under `run`, `--leaks` clean, value semantics, spawn
scope under C. Not run: the test suites.
Dec 4: imports, the removed switches, `lw_rt_call`/`lw_rt_effects`, the
clobber encoding, `p_executor_spawn` and the collapsed lines grepped and
read; no probe run. The callers and switches tables above are of Nov 9
(`build_executable` and `hotreload` are gone; debugger.fd is live).

## Nov 21 evening (optimizer batch, 5bb97b3)

- LF15: str parameter/local copies cancel across blocks now. Two matcher
  fixes in `lw_ps_try_slot`/`lw_ps_lit_store_ok`: the backward walk over
  `load t; drop(t); t = null` stops on neither the drop's own operand load
  (its only reader is the drop) nor the null of the clearing store
  (ConstNull; the skip is LOCAL to that walk — `lw_rc_may_free` is
  untouched, a global change there double-dropped and was reverted); and a
  BitCast-wrapped `Str_dup` result is matched beside the plain in-place
  count. rc_cancel counts: pick_len/both_arms/loop_copy/local_arms 2->0,
  kept 4->2.
- LF13: `lw_rc_stack_strs_fn` also rewrites `h = p_to_str(x)` to
  `Int_to_str_into(env, area, 128, x)` (core renders into the stack area,
  INT64_MIN-safe; test_stack_str_int.fd).
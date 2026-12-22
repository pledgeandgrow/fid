# Compact numeric IR identities

This is the MM32 representation, ownership, and lifetime design for compact
compiler-internal identities. Numeric ids accelerate local lookup and dense
membership tables; they are not stable source, cache, object-file, or ABI names.
The implementation deliberately leaves several later-stage costs open rather
than treating every existing numeric field as a completed compact layout.

## Identity domains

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

## Function ids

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

Direct `Inst::Call`, `ConstFnRef`, dynamic calls, callbacks, and backend symbol
references still carry names. Function ids are therefore a transient analysis
representation, not yet a replacement of every string reference in IR.

## Types and metadata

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

## Pass and cache rules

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

## Verification and remaining work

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

# Update-in-place optimizer passes

This is the MM42 ownership and representation design for optimizer edits. It
covers local instruction rewrites first; it does not claim that whole-function
validation snapshots, SSA temporaries, or serialized cache copies have been
eliminated.

## Canonical edited representation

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

## Borrow and ownership rules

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

## Prototype and fallback

The first hot path is integer constant folding (`iro_fold`). Its enabled path
looks up each instruction position and matches the enum in place. It changes
only a foldable `BinOp` payload to the equivalent constant, leaving ids and
metadata intact. `FID_IROPT_INPLACE=0` retains the former owned-enum read as
an A/B fallback.

The rewrite itself was already local through `IrFunction_set_inst`; the
prototype removes the avoidable enum owner on every visited instruction. It
does not alter folding rules, pass order, cache keys, output, or serialization.

## Correctness and determinism gates

The focused gate must compare enabled and fallback output on the same input,
including constants that must not fold because overflow or division traps are
observable. It must run the normal verifier, leak checks, repeated processes,
and warm caches. New or changed test programs must pass interpreter, C, PE,
and `--nat` execution.

Fresh processes and warm replay must produce byte-identical artifacts. Local
position lookup is process- and function-local and is never serialized.
Worker safety comes from each worker owning its module/function edit; the
prototype introduces no global mutable table or shared instruction buffer.

## Still open

Later MM stages still need broader adoption beyond constant folding,
speculative metadata-transfer helpers, measured three-scale memory evidence,
cache-key accounting, a blocking improvement gate, and self-hosting proof.
Validation snapshots and whole-function memo decoding remain intentional until
their own ownership-preserving replacements pass the same gates.

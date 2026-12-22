# Compiler temporary arenas

This is the MM22 representation and ownership design. The runtime primitive is
`p_arena_save` / `p_arena_restore`; the compiler-facing API is `fn_arena_*` in
`compiler/inc.fd`. Arena use is opt-in with `FID_FN_ARENA=1` and every call site
keeps an ordinary-allocation fallback.

## Canonical representation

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

## Ownership rules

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

## Phase boundaries

| Phase | Temporary scope | Retained result and rule |
|---|---|---|
| Parser | Private token, spelling, and diagnostic scratch only | A retained `Program` or token vector must be built outside the window or deeply reconstructed; no whole-parse rollback is permitted. |
| Typechecker | Pure comparisons, temporary substitutions, and diagnostic formatting | Global indexes, substitutions, summaries, and server state stay outside. Parallel checking uses the fallback until window state is worker-local. |
| Monomorphization | Recursive structural type and substitution keys | `mono_subst_key_scoped` pins its inputs and returns a hold-block copy. Instance maps and canonical-name registration run after the window closes. |
| Lowering | Analyses with no retained AST/IR owners | The `IrModule`, ownership summaries, and cache entries stay outside unless every element is reconstructed. |
| Optimizer | Per-function analyses and speculative rewrite scratch | Published IR, validation snapshots, CFG/analysis caches, and memo entries remain ordinary owned values. |
| Backend | Machine-analysis and register-allocation temporaries | The native allocation result is copied word-by-word through the hold block; image and object caches stay outside. |

## Integrated paths

- Native register allocation wraps `ng_mir_alloc_body` and reconstructs its
  `NatAlloc` result after restoration.
- Monomorphization wraps `mono_subst_key`, the recursive string-building hot
  path used by function and method instance keys. It does not wrap
  `mono_register_instance`, because that mutates process-global tables.

`tests/tooling/fn-arena-check.sh` checks the primitive and retained-result
contract. `tests/tooling/mm-arena-check.sh` checks backend and mono integration,
leak deltas, races, verifier-enabled builds, warm-cache replay, and enabled/off
byte parity. `tests/tooling/mm_mono_unit.fd` provides the focused mono counters.

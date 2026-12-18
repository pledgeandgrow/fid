# Maturity Roadmap — compiler memory, incremental compilation and scalability — finished goals

> Finished (`[x]`) entries of [../mature-roadmap.md](../mature-roadmap.md), unchanged, with their IDs.

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## Track 5: update-in-place passes

- [x] MM41. Lifecycle stage 1: inventory current costs and ownership; record a written measurement baseline (M).
      Dec 18: done as an inventory, section "MM41" of
      docs/reference/memory-maturity-inventory.md: how
      the mid-end edits IR (the function value copied
      out of module.functions and written back around
      every per-function sweep, the module passes in
      place under tv_mod_before, the e-graph and
      rules, the SSA round trip), where copies are
      made (the validation snapshots of tv.fd, the
      serialized memo caches) and what each owns and
      for how long. Measured, from the Dec 5 baseline
      and the cited documents: iropt is 21.4 s of a
      27.1 s cold 100k emit; the hello iropt memo is
      3,154,191 bytes (839 hits, 137 misses on
      identical runs); ME30's per-pass table. Not
      measured, handed to MM47: the validation
      snapshot with validation on, the e-graph's
      transient memory, a per-pass peak.
      python -I tests/tooling/mm-inventory-check.py
      passes on the tree and on HEAD's sources; the
      section's anchors are in that script.

## Track 10: precise reachability and ownership-copy reduction

- [x] MM91. Lifecycle stage 1: inventory current costs and ownership; record a written measurement baseline (M).
      Dec 18: done as an inventory, section "MM91" of
      docs/reference/memory-maturity-inventory.md:
      what keeps a function on each path (the AST
      keep set of reach.fd and c_reach_keep_set, the
      C path's cg_live_graph and its switches, deadf
      and ir_dfe_root, the native path's lw_keep_set
      and its three retries, the audit tooling) and
      where ownership copies are removed
      (Lowerer_rc_own_value, lw_rc_cancel_pairs, the
      opt-in soleown and vecsroa). Measured, from
      the cited documents: hello keeps 175 functions,
      46.6% of its C (Dec 4 audit); 680,297 against
      1,594,452 bytes with FID_C_PRUNE=0, 309
      functions dropped (Dec 5); the executable
      sizes of Dec 18 (OM116, OM117). Not measured,
      handed to MM97: the reach tables at compiler
      scale, an audit at 100k, the copies that
      survive lw_rc_cancel_pairs.
      python -I tests/tooling/mm-inventory-check.py
      passes on the tree and on HEAD's sources.

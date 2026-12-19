# Maturity Roadmap — compiler memory, incremental compilation and scalability — finished goals

> Finished (`[x]`) entries of [../mature-roadmap.md](../mature-roadmap.md), unchanged, with their IDs.

<!-- archived Dec 7 2026 by scripts/roadmap-archive.py -->

## Track 4: compact numeric IR IDs

- [x] MM31. Lifecycle stage 1: inventory current costs and ownership; record a written measurement baseline (M).
      Today: values, instructions and blocks already used dense numeric ids with indexed lookup (`inst_at`, `fn_index`, `str_index`), but types, symbols and metadata were still stringly typed or dense-by-default, and the remaining sparse-metadata paths had never been enumerated.
      Done when: a written inventory covers values, instructions, blocks, functions, types, symbols and sparse metadata: what is numeric versus stringly typed today, ownership and lifetime of each index, the memory cost evidence, and the remaining scan/duplication paths, with a consistency check.
      Dec 5: done as an inventory. `docs/reference/memory-maturity-inventory.md`
      covers all seven aspects; `python3 tests/tooling/mm-inventory-check.py` passes.
      Central finding: numeric ids exist where they help lookup speed but not where
      they help memory — type trees are copied into every value meta, function
      identity is a string at every call site (13 of 43 Inst variants carry string
      payloads), and `ValueMeta` is dense-by-default although most values need only
      a type. Serialized lowered IR averages about 8.1 KB per function on hello
      and about 32.8 KB per function at compiler scale (348.5 MB / 10,640
      entries, `scripts/mm-baseline.py` Dec 5).
      CN39 supplies the compiler-sized evidence: `emit` peak 4,190 MB on
      `compiler/main.fd`, held by the whole-program lowered IR and checked AST.

## Track 6: serialization boundaries

- [x] MM51. Lifecycle stage 1: inventory current costs and ownership; record a written measurement baseline (M).
      Today: parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety existed in partial form (stdlib AST artifact, import cache, lowered-IR cache, mid-end/iropt memos, build stamps) but were not mapped as one boundary.
      Done when: a written inventory covers every artifact boundary's format and version, key and provenance, ownership and lifetime, lazy-versus-eager loading and schema safety, with measurements labeled by input scale and a consistency check keeping the inventory anchored to the source.
      Dec 5: done as an inventory. `docs/reference/memory-maturity-inventory.md`
      maps all six boundaries; `python3 tests/tooling/mm-inventory-check.py` passes.
      Measured on hello: `FID_IRCACHE` payload 3,891,648 bytes / 478 entries (478
      hits on the identical rerun), iropt memo 3,154,191 bytes. At compiler
      scale, writing the opt-in lowered-IR artifact during `dump-c` cost
      348.5 MB on disk and raised peak commit to about 13.25 GB against the
      3.2 GB plain baseline (`scripts/mm-baseline.py`, Dec 5). Gaps handed to
      MM52: no schema/version registry, no lazy decode, cache payloads are whole
      vectors in memory, and the stdlib AST artifact save is not rename-atomic.

## Track 7: incremental function-level compilation

- [x] MM61. Lifecycle stage 1: inventory current costs and ownership; record a written measurement baseline (M).
      Today: function caches, relinking, `fid serve`, content hashes and dependency stamps already existed, but which parts are genuinely function-level versus whole-program had not been separated.
      Done when: a written inventory classifies every incremental layer (parse, checking, lowering, optimization, backend artifacts, relinking, C units, stamps) by what is reused, key/dependency precision, ownership and parallelism, states what remains whole-program, and carries a measurement baseline with a consistency check.
      Dec 5: done as an inventory. `docs/reference/memory-maturity-inventory.md`
      separates function-level reuse (checking in serve, `FID_IRCACHE` lowering,
      iropt memos, `FID_FNCACHE` machine bytes) from whole-program remnants
      (salts, semantic summaries, IR ownership, image layout, cache generations);
      `python3 tests/tooling/mm-inventory-check.py` passes. Measured on hello:
      machine function cache 925,467 bytes beside a 418,368-byte executable.
      `scripts/mm-baseline.py` (Dec 5) measured a warm generated-100k rebuild
      at 0.75x cold wall time with the machine cache absorbing native codegen,
      but the iropt memo re-running a fixed unstable-key set of about 137
      functions on every build, and hello's warm emit slower than cold.
      Parallel cache use is partial and conservative, not a designed invariant.

## Track 8: duplicate-instance coalescing

- [x] MM71. Lifecycle stage 1: inventory current costs and ownership; record a written measurement baseline (M).
      Today: WP19 already shares instances whose type arguments lower alike, and icf already folds byte-identical IR, but layout compatibility, drops, provenance, cross-module identity and cache invalidation had never been inventoried as one mechanism, and the OM200 audit had only a December 4 smoke run.
      Done when: a written inventory covers layout compatibility, drops, provenance, cross-module identity and cache invalidation: what is coalesced at each layer today, what is deliberately not shared and why, ownership of the sharing state, measured duplicate rates on representative small inputs, and what the audit can and cannot see.
      Dec 5: done as an inventory. `docs/reference/memory-maturity-inventory.md`
      covers all five aspects; `python3 tests/tooling/mm-inventory-check.py` passes.
      Measured with fresh stage0 output: hello 772 C functions with 5 duplicate
      groups / 10 instances, om2_medium 800 functions with the same 5 / 10 — every
      one a 1-line handwritten runtime wrapper, zero monomorphized instances on any
      probe. Key finding: exact-shape duplication barely exists; the target problem
      is near-duplicates (same shape modulo callee names/type constants) and
      cross-unit copies under `--inc`, which the current audit cannot measure.
      Also found: the highest-volume generic class (`Vec_`/`HashMap_` instances) is
      excluded from icf candidacy, unexamined since WP19.

## Track 9: generated-C reduction

- [x] MM81. Lifecycle stage 1: inventory current costs and ownership; record a written measurement baseline (M).
      Today: live-only emission, runtime-fragment gates, pooled literals, dead-global pruning, metadata gates and unit packing all existed in some form, with CN39 compile-memory measurements, but there was no single map of what is live-only, gated, pooled, pruned or unit-packed.
      Done when: a written inventory classifies generated-C composition across live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing, with ownership/lifetime, measured size evidence, the compile-memory baseline, and a consistency check.
      Dec 5: done as an inventory. `docs/reference/memory-maturity-inventory.md`
      covers all six aspects; `python3 tests/tooling/mm-inventory-check.py` passes.
      Measured on hello with `release/stage0/fid.exe`: pruning cuts generated C
      from 1,594,452 to 680,297 bytes (57.3%, 309 dropped functions). Runtime
      static inventory: 575 functions / ~292,871 bytes of C text, 173,206 always
      written, of which 105,694 outside the minimal core closure. Compile-memory
      baseline cited from bench/compile-mem-baseline.txt (peak commit: check
      compiler/main.fd 1,150 MB, dump-c 3,220 MB, emit 4,190 MB). Key finding:
      smaller emitted C is not lower compile memory; the whole IR and output
      text still exist before pruning.

<!-- archived Dec 18 2026: MM1, MM11 and MM21 inventory evidence -->

## Track 1: interned strings and symbols

- [x] MM1. Lifecycle stage 1: inventory current costs and ownership; record a written measurement baseline (M).
      Dec 18: `docs/reference/memory-maturity-inventory.md` maps lexer, compiler-name,
      runtime and serialization ownership, lifetime, gaps and costs. Its shared baseline
      covers hello, generated 100k-line and compiler-sized inputs, with commit/private
      bytes distinguished from artifact sizes. `python3 tests/tooling/mm-inventory-check.py`
      passes. This closes the inventory only, not the later string-integration stages.

## Track 2: interned types

- [x] MM11. Lifecycle stage 1: inventory current costs and ownership; record a written measurement baseline (M).
      Dec 18: the MM11 inventory records IR and AST/mono structural identity, compact
      instance ids, cross-worker ownership, serialization boundaries and remaining
      caller-owned tree duplication. Scale-labelled hello, generated 100k-line and
      compiler-sized measurements are recorded; the inventory consistency check passes.
      Later stages remain open until their own full-scope evidence exists.

## Track 3: arena allocation

- [x] MM21. Lifecycle stage 1: inventory current costs and ownership; record a written measurement baseline (M).
      Dec 18: the MM21 inventory maps runtime marks, the retained-result hold block,
      native register allocation, parser, typechecker, mono, lowering, optimizer and
      backend ownership boundaries. It records the three input scales and explicitly
      separates primitive validation from phase coverage and memory savings.
      `python3 tests/tooling/mm-inventory-check.py` passes; later arena stages stay open.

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

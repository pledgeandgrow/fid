# Maturity Roadmap — compiler memory, incremental compilation and scalability

> Created Dec 4 2026 at the user's request: 100 goals for compiler memory maturity.
> `MM` means memory maturity. This file owns implementation memory/scalability work:
> interned strings/types, arenas, compact numeric IR IDs, update-in-place passes,
> serialization boundaries, incremental function-level compilation, duplicate-instance
> coalescing, smaller generated C, precise reachability, less conservative ownership copying,
> and memory-aware parallelization. Generated-code performance remains in
> optimisation-roadmap.md; backend architecture remains in llvm-roadmap.md.
>
> Markers: `[ ]` open, `[~]` partly done, `[x]` done. Every status change needs
> dated proof. Memory evidence must distinguish commit/private bytes from working set.

## Direction

Fides currently pays simultaneously for whole-program compilation, monomorphization,
several large intermediate representations, conservative ownership copying, monolithic
generated C and incomplete incremental compilation. These are implementation costs,
not a permanent requirement of the language. The target compiler uses compact numeric
representations, explicit temporary lifetimes, reusable validated artifacts and a
memory-aware parallel build scheduler.

## Shared ten-stage lifecycle

Each track applies the same ten stages to its scope. The entry's ID encodes its
position: stage 1 is MM1/MM11/.../MM91, stage 2 is MM2/MM12/.../MM92, and so on.
The table owns the common deliverable and effort; entries below own status and
entry-specific acceptance criteria or dated evidence.

| Stage | Deliverable | Size |
|---:|---|:---:|
| 1 | Inventory current costs and ownership; record a written measurement baseline | M |
| 2 | Design a compact canonical representation with explicit ownership and lifetime rules | M |
| 3 | Prototype the hottest compiler path without changing output | M |
| 4 | Integrate the mechanism into the main copy/string/scan-heavy path | L |
| 5 | Enforce correctness invariants with verifier, leak, race and conformance gates | M |
| 6 | Make serialization or deterministic ordering stable across processes and platforms | M |
| 7 | Measure memory on hello, 100k-line and compiler-sized inputs | M |
| 8 | Make incremental caches and dependency keys account for the representation | M |
| 9 | Add a blocking regression gate that preserves the measured improvement | M |
| 10 | Prove the mechanism end-to-end in self-hosting with byte-identical output | L |

For stages 2–10, completion requires the deliverable to cover the track's scope,
measurements on representative compiler-sized input where meaningful, deterministic
and cache-safe behaviour where relevant, and the applicable conformance, leak, race,
verifier and self-host gates. Stage 7 must report all three named input scales; stage
10 requires byte-identical self-hosted output. Stage 1 requires a written inventory
of current mechanisms, ownership and lifetimes, gaps, and scale-labelled measurements.
Completed inventory entries retain their more specific acceptance criteria below.

Without entry-specific dated evidence, a mechanism is absent, partial or not
continuously proven; compiler-wide evidence alone does not complete an item.

## Track and scope matrix

| Track | Scope | IDs |
|---:|---|---|
| 1: interned strings and symbols | Identifier, function-name, method-name and literal storage | MM1–MM10 |
| 2: interned types | Structural type identity and monomorphized instance keys | MM11–MM20 |
| 3: arena allocation | Parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes | MM21–MM30 |
| 4: compact numeric IR IDs | Values, instructions, blocks, functions, types, symbols and sparse metadata | MM31–MM40 |
| 5: update-in-place passes | Ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites | MM41–MM50 |
| 6: serialization boundaries | Parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety | MM51–MM60 |
| 7: incremental function-level compilation | Content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use | MM61–MM70 |
| 8: duplicate-instance coalescing | Layout compatibility, drops, provenance, cross-module identity and cache invalidation | MM71–MM80 |
| 9: generated-C reduction | Live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing | MM81–MM90 |
| 10: precise reachability and ownership-copy reduction | Semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision | MM91–MM100 |

## Track 1: interned strings and symbols

- [ ] MM1. Lifecycle stage 1: inventory current costs and ownership; record a written measurement baseline (M).

- [ ] MM2. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).

- [ ] MM3. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).

- [ ] MM4. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).

- [ ] MM5. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).

- [ ] MM6. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).

- [ ] MM7. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).

- [ ] MM8. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).

- [ ] MM9. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).

- [ ] MM10. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).

## Track 2: interned types

- [ ] MM11. Lifecycle stage 1: inventory current costs and ownership; record a written measurement baseline (M).

- [ ] MM12. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).

- [ ] MM13. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).

- [ ] MM14. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).

- [ ] MM15. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).

- [ ] MM16. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).

- [ ] MM17. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).

- [ ] MM18. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).

- [ ] MM19. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).

- [ ] MM20. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).

## Track 3: arena allocation

- [ ] MM21. Lifecycle stage 1: inventory current costs and ownership; record a written measurement baseline (M).

- [ ] MM22. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).

- [ ] MM23. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).

- [ ] MM24. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).

- [ ] MM25. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).
      Dec 18 (fid-patch/fid-29.exe): tests/tooling/mm-arena-check.sh,
      0 failure(s) in 4 minutes: the runtime
      windows on C, the interpreter and emit with
      retained results; four workers' scoped marks
      over 8 process runs, and the interpreter's
      fallback; native allocation with the arena
      on and off gives byte-identical executables
      for hello (540 windows), test_vec_builtins
      (603) and test_mono (1,030), none missing its
      mark; the warm import and IR caches replay
      byte-identical C with the arena on, on and
      off; the C leak report is the same on and off
      (41 blocks, 1,656 bytes). No workflow and no
      other script runs mm-arena-check.sh: it is a
      gate that nothing blocks on (MM29).

- [ ] MM26. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).

- [ ] MM27. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).

- [ ] MM28. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).

- [ ] MM29. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).

- [ ] MM30. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).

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

- [ ] MM32. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).

- [ ] MM33. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).

- [ ] MM34. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).

- [ ] MM35. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).

- [ ] MM36. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).

- [ ] MM37. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).

- [ ] MM38. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).

- [ ] MM39. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).

- [ ] MM40. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).

## Track 5: update-in-place passes

- [ ] MM42. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).

- [ ] MM43. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).

- [ ] MM44. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).

- [ ] MM45. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).

- [ ] MM46. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).

- [ ] MM47. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).

- [ ] MM48. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).

- [ ] MM49. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).

- [ ] MM50. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).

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

- [ ] MM52. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).

- [ ] MM53. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).

- [ ] MM54. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).

- [ ] MM55. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).

- [ ] MM56. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).

- [ ] MM57. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).

- [ ] MM58. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).

- [ ] MM59. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).

- [ ] MM60. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).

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

- [ ] MM62. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).

- [ ] MM63. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).

- [ ] MM64. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).

- [ ] MM65. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).

- [ ] MM66. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).

- [ ] MM67. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).

- [ ] MM68. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).

- [ ] MM69. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).

- [ ] MM70. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).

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

- [ ] MM72. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).

- [ ] MM73. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).

- [ ] MM74. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).

- [ ] MM75. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).

- [ ] MM76. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).

- [ ] MM77. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).

- [ ] MM78. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).

- [ ] MM79. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).

- [ ] MM80. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).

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

- [ ] MM82. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).

- [ ] MM83. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).

- [ ] MM84. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).

- [ ] MM85. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).
      Dec 18 (fid-patch/fid-29.exe, the build of
      the first round; Windows): the gates of the
      C pruning with pruning on pass.
      tests/tooling/om-c-prune-modes-check.sh:
      28 ok (with fid-1308, built before OM47 and
      OM38 were closed, its om47 and om38 no-main
      lines fail). om50-feature-gate-check.py:
      10 flags, no gated function named outside
      its gate. om50-detection-check.py: 8 of its
      10 flags clean; left are g_c_net's residue in
      hello's C (OM44B, written) and p_select_wait
      under g_c_chan (a builtin of a working tree
      that no built compiler has).
      om52-section-gc-check.sh: ok (10 lines).
      om116-hello-size.sh: 0 failed (398,336 bytes
      before, 112,640 with --size). Left: the
      verifier, leak, race and conformance legs
      over a program built with every pruning
      switch off against one with them on; and
      the same gates once MM83 and MM84's
      reduction exists.

- [ ] MM86. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).

- [ ] MM87. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).

- [ ] MM88. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).

- [ ] MM89. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).

- [ ] MM90. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).

## Track 10: precise reachability and ownership-copy reduction

- [ ] MM92. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).

- [ ] MM93. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).

- [ ] MM94. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).

- [ ] MM95. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).

- [ ] MM96. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).

- [ ] MM97. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).

- [ ] MM98. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).

- [ ] MM99. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).

- [ ] MM100. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).

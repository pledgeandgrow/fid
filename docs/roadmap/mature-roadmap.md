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
> Finished goals are moved unchanged and with their IDs to
> [done/mature-roadmap.md](done/mature-roadmap.md); the first five inventory goals
> (MM31, MM51, MM61, MM71 and MM81) moved there on Dec 7.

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

- [ ] MM52. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).

- [~] MM53. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).
      Dec 23: `compiler/ser_index.fd` is a self-contained lazy artifact prototype:
      a canonical magic/version/provenance header, 32-byte descriptors and
      contiguous payloads in one shared byte vector; bounded cursors decode an
      entry without materializing its payload vector. Per-entry FNV-1a checks
      isolate corruption. `tests/tooling/mm_ser_index_unit.fd` passes on `fid run`
      and native `emit --target x86_64-windows`: three entries / 139 bytes,
      deterministic rewrites, word/byte/empty round trips, wrong header words,
      all 139 truncation lengths, malformed count/offset/length/trailing data,
      missing keys, overreads and corrupt-entry isolation. Both files pass
      `fid fmt --check`. This is primitive evidence, not hottest-path adoption:
      no cache call site or output changed, no compiler-sized memory was measured,
      and MM53 remains partial. Integration requires an `ir_ser.fd` format/version
      migration and its cache callers plus cold/warm/off and corruption parity
      gates. The C backend typechecked and generated C, but no C binary/leak leg
      ran because neither zig nor gcc is available in this shell.

- [ ] MM54. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).

- [ ] MM55. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).

- [ ] MM56. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).

- [ ] MM57. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).

- [ ] MM58. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).

- [ ] MM59. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).

- [ ] MM60. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).

## Track 7: incremental function-level compilation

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

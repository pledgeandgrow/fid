# Maturity Roadmap — compiler memory, incremental compilation and scalability

> Created Dec 4 2026 at the user's request: 100 goals for compiler memory maturity.
> `MM` means memory maturity. This file owns implementation memory/scalability work:
> interned strings/types, arenas, compact numeric IR IDs, update-in-place passes,
> serialization boundaries, incremental function-level compilation, duplicate-instance
> coalescing, smaller generated C, precise reachability, less conservative ownership copying,
> and memory-aware parallelization. Generated-code performance remains in
> optimisation-roadmap.md; backend architecture remains in llvm-roadmap.md.
>
> Markers: `[ ]` open, `[~]` partly done, `[x]` done. Sizes: S days, M weeks,
> L months. Every status change needs dated proof. Memory evidence must distinguish
> commit/private bytes from working set.

## Direction

Fides currently pays simultaneously for whole-program compilation, monomorphization,
several large intermediate representations, conservative ownership copying, monolithic
generated C and incomplete incremental compilation. These are implementation costs,
not a permanent requirement of the language. The target compiler uses compact numeric
representations, explicit temporary lifetimes, reusable validated artifacts and a
memory-aware parallel build scheduler.


## Track 1: interned strings and symbols (MM1–MM10)

- [ ] MM1. For interned strings and symbols, current costs and ownership are inventoried with a written measurement baseline (M).
      Today: identifier, function-name, method-name and literal storage are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for identifier, function-name, method-name and literal storage, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM2. For interned strings and symbols, a compact canonical representation is designed with explicit ownership and lifetime rules (M).
      Today: identifier, function-name, method-name and literal storage are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for identifier, function-name, method-name and literal storage, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM3. For interned strings and symbols, a prototype covers the hottest compiler path without changing output (M).
      Today: identifier, function-name, method-name and literal storage are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for identifier, function-name, method-name and literal storage, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM4. For interned strings and symbols, integration replaces the main copy/string/scan-heavy implementation path (L).
      Today: identifier, function-name, method-name and literal storage are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for identifier, function-name, method-name and literal storage, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM5. For interned strings and symbols, correctness invariants are enforced by verifier, leak, race and conformance gates (M).
      Today: identifier, function-name, method-name and literal storage are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for identifier, function-name, method-name and literal storage, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM6. For interned strings and symbols, serialization or deterministic ordering is stable across processes and platforms (M).
      Today: identifier, function-name, method-name and literal storage are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for identifier, function-name, method-name and literal storage, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM7. For interned strings and symbols, memory savings are measured on hello, 100k lines and compiler-sized inputs (M).
      Today: identifier, function-name, method-name and literal storage are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for identifier, function-name, method-name and literal storage, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM8. For interned strings and symbols, incremental caches and dependency keys account for the representation correctly (M).
      Today: identifier, function-name, method-name and literal storage are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for identifier, function-name, method-name and literal storage, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM9. For interned strings and symbols, a blocking regression gate preserves the measured improvement (M).
      Today: identifier, function-name, method-name and literal storage are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for identifier, function-name, method-name and literal storage, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM10. For interned strings and symbols, the mechanism is proven end-to-end in self-hosting with byte-identical output (L).
      Today: identifier, function-name, method-name and literal storage are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for identifier, function-name, method-name and literal storage, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.


## Track 2: interned types (MM11–MM20)

- [ ] MM11. For interned types, current costs and ownership are inventoried with a written measurement baseline (M).
      Today: structural type identity and monomorphized instance keys are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for structural type identity and monomorphized instance keys, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM12. For interned types, a compact canonical representation is designed with explicit ownership and lifetime rules (M).
      Today: structural type identity and monomorphized instance keys are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for structural type identity and monomorphized instance keys, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM13. For interned types, a prototype covers the hottest compiler path without changing output (M).
      Today: structural type identity and monomorphized instance keys are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for structural type identity and monomorphized instance keys, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM14. For interned types, integration replaces the main copy/string/scan-heavy implementation path (L).
      Today: structural type identity and monomorphized instance keys are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for structural type identity and monomorphized instance keys, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM15. For interned types, correctness invariants are enforced by verifier, leak, race and conformance gates (M).
      Today: structural type identity and monomorphized instance keys are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for structural type identity and monomorphized instance keys, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM16. For interned types, serialization or deterministic ordering is stable across processes and platforms (M).
      Today: structural type identity and monomorphized instance keys are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for structural type identity and monomorphized instance keys, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM17. For interned types, memory savings are measured on hello, 100k lines and compiler-sized inputs (M).
      Today: structural type identity and monomorphized instance keys are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for structural type identity and monomorphized instance keys, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM18. For interned types, incremental caches and dependency keys account for the representation correctly (M).
      Today: structural type identity and monomorphized instance keys are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for structural type identity and monomorphized instance keys, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM19. For interned types, a blocking regression gate preserves the measured improvement (M).
      Today: structural type identity and monomorphized instance keys are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for structural type identity and monomorphized instance keys, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM20. For interned types, the mechanism is proven end-to-end in self-hosting with byte-identical output (L).
      Today: structural type identity and monomorphized instance keys are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for structural type identity and monomorphized instance keys, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.


## Track 3: arena allocation (MM21–MM30)

- [ ] MM21. For arena allocation, current costs and ownership are inventoried with a written measurement baseline (M).
      Today: parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM22. For arena allocation, a compact canonical representation is designed with explicit ownership and lifetime rules (M).
      Today: parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM23. For arena allocation, a prototype covers the hottest compiler path without changing output (M).
      Today: parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM24. For arena allocation, integration replaces the main copy/string/scan-heavy implementation path (L).
      Today: parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM25. For arena allocation, correctness invariants are enforced by verifier, leak, race and conformance gates (M).
      Today: parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM26. For arena allocation, serialization or deterministic ordering is stable across processes and platforms (M).
      Today: parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM27. For arena allocation, memory savings are measured on hello, 100k lines and compiler-sized inputs (M).
      Today: parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM28. For arena allocation, incremental caches and dependency keys account for the representation correctly (M).
      Today: parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM29. For arena allocation, a blocking regression gate preserves the measured improvement (M).
      Today: parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM30. For arena allocation, the mechanism is proven end-to-end in self-hosting with byte-identical output (L).
      Today: parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parser, typechecker, mono, lowering, optimizer and backend temporary lifetimes, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.


## Track 4: compact numeric IR IDs (MM31–MM40)

- [ ] MM31. For compact numeric IR IDs, current costs and ownership are inventoried with a written measurement baseline (M).
      Today: values, instructions, blocks, functions, types, symbols and sparse metadata are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for values, instructions, blocks, functions, types, symbols and sparse metadata, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM32. For compact numeric IR IDs, a compact canonical representation is designed with explicit ownership and lifetime rules (M).
      Today: values, instructions, blocks, functions, types, symbols and sparse metadata are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for values, instructions, blocks, functions, types, symbols and sparse metadata, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM33. For compact numeric IR IDs, a prototype covers the hottest compiler path without changing output (M).
      Today: values, instructions, blocks, functions, types, symbols and sparse metadata are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for values, instructions, blocks, functions, types, symbols and sparse metadata, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM34. For compact numeric IR IDs, integration replaces the main copy/string/scan-heavy implementation path (L).
      Today: values, instructions, blocks, functions, types, symbols and sparse metadata are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for values, instructions, blocks, functions, types, symbols and sparse metadata, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM35. For compact numeric IR IDs, correctness invariants are enforced by verifier, leak, race and conformance gates (M).
      Today: values, instructions, blocks, functions, types, symbols and sparse metadata are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for values, instructions, blocks, functions, types, symbols and sparse metadata, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM36. For compact numeric IR IDs, serialization or deterministic ordering is stable across processes and platforms (M).
      Today: values, instructions, blocks, functions, types, symbols and sparse metadata are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for values, instructions, blocks, functions, types, symbols and sparse metadata, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM37. For compact numeric IR IDs, memory savings are measured on hello, 100k lines and compiler-sized inputs (M).
      Today: values, instructions, blocks, functions, types, symbols and sparse metadata are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for values, instructions, blocks, functions, types, symbols and sparse metadata, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM38. For compact numeric IR IDs, incremental caches and dependency keys account for the representation correctly (M).
      Today: values, instructions, blocks, functions, types, symbols and sparse metadata are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for values, instructions, blocks, functions, types, symbols and sparse metadata, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM39. For compact numeric IR IDs, a blocking regression gate preserves the measured improvement (M).
      Today: values, instructions, blocks, functions, types, symbols and sparse metadata are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for values, instructions, blocks, functions, types, symbols and sparse metadata, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM40. For compact numeric IR IDs, the mechanism is proven end-to-end in self-hosting with byte-identical output (L).
      Today: values, instructions, blocks, functions, types, symbols and sparse metadata are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for values, instructions, blocks, functions, types, symbols and sparse metadata, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.


## Track 5: update-in-place passes (MM41–MM50)

- [ ] MM41. For update-in-place passes, current costs and ownership are inventoried with a written measurement baseline (M).
      Today: ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM42. For update-in-place passes, a compact canonical representation is designed with explicit ownership and lifetime rules (M).
      Today: ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM43. For update-in-place passes, a prototype covers the hottest compiler path without changing output (M).
      Today: ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM44. For update-in-place passes, integration replaces the main copy/string/scan-heavy implementation path (L).
      Today: ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM45. For update-in-place passes, correctness invariants are enforced by verifier, leak, race and conformance gates (M).
      Today: ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM46. For update-in-place passes, serialization or deterministic ordering is stable across processes and platforms (M).
      Today: ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM47. For update-in-place passes, memory savings are measured on hello, 100k lines and compiler-sized inputs (M).
      Today: ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM48. For update-in-place passes, incremental caches and dependency keys account for the representation correctly (M).
      Today: ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM49. For update-in-place passes, a blocking regression gate preserves the measured improvement (M).
      Today: ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM50. For update-in-place passes, the mechanism is proven end-to-end in self-hosting with byte-identical output (L).
      Today: ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for ownership contracts, verifier-checked editing, metadata transfer and speculative rewrites, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.


## Track 6: serialization boundaries (MM51–MM60)

- [ ] MM51. For serialization boundaries, current costs and ownership are inventoried with a written measurement baseline (M).
      Today: parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM52. For serialization boundaries, a compact canonical representation is designed with explicit ownership and lifetime rules (M).
      Today: parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM53. For serialization boundaries, a prototype covers the hottest compiler path without changing output (M).
      Today: parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM54. For serialization boundaries, integration replaces the main copy/string/scan-heavy implementation path (L).
      Today: parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM55. For serialization boundaries, correctness invariants are enforced by verifier, leak, race and conformance gates (M).
      Today: parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM56. For serialization boundaries, serialization or deterministic ordering is stable across processes and platforms (M).
      Today: parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM57. For serialization boundaries, memory savings are measured on hello, 100k lines and compiler-sized inputs (M).
      Today: parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM58. For serialization boundaries, incremental caches and dependency keys account for the representation correctly (M).
      Today: parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM59. For serialization boundaries, a blocking regression gate preserves the measured improvement (M).
      Today: parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM60. For serialization boundaries, the mechanism is proven end-to-end in self-hosting with byte-identical output (L).
      Today: parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for parse artifacts, typed interfaces, IR, dependency provenance, lazy loading and schema safety, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.


## Track 7: incremental function-level compilation (MM61–MM70)

- [ ] MM61. For incremental function-level compilation, current costs and ownership are inventoried with a written measurement baseline (M).
      Today: content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM62. For incremental function-level compilation, a compact canonical representation is designed with explicit ownership and lifetime rules (M).
      Today: content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM63. For incremental function-level compilation, a prototype covers the hottest compiler path without changing output (M).
      Today: content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM64. For incremental function-level compilation, integration replaces the main copy/string/scan-heavy implementation path (L).
      Today: content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM65. For incremental function-level compilation, correctness invariants are enforced by verifier, leak, race and conformance gates (M).
      Today: content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM66. For incremental function-level compilation, serialization or deterministic ordering is stable across processes and platforms (M).
      Today: content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM67. For incremental function-level compilation, memory savings are measured on hello, 100k lines and compiler-sized inputs (M).
      Today: content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM68. For incremental function-level compilation, incremental caches and dependency keys account for the representation correctly (M).
      Today: content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM69. For incremental function-level compilation, a blocking regression gate preserves the measured improvement (M).
      Today: content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM70. For incremental function-level compilation, the mechanism is proven end-to-end in self-hosting with byte-identical output (L).
      Today: content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for content hashes, precise dependencies, lowering, optimization, backend artifacts and parallel cache use, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.


## Track 8: duplicate-instance coalescing (MM71–MM80)

- [ ] MM71. For duplicate-instance coalescing, current costs and ownership are inventoried with a written measurement baseline (M).
      Today: layout compatibility, drops, provenance, cross-module identity and cache invalidation are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for layout compatibility, drops, provenance, cross-module identity and cache invalidation, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM72. For duplicate-instance coalescing, a compact canonical representation is designed with explicit ownership and lifetime rules (M).
      Today: layout compatibility, drops, provenance, cross-module identity and cache invalidation are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for layout compatibility, drops, provenance, cross-module identity and cache invalidation, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM73. For duplicate-instance coalescing, a prototype covers the hottest compiler path without changing output (M).
      Today: layout compatibility, drops, provenance, cross-module identity and cache invalidation are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for layout compatibility, drops, provenance, cross-module identity and cache invalidation, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM74. For duplicate-instance coalescing, integration replaces the main copy/string/scan-heavy implementation path (L).
      Today: layout compatibility, drops, provenance, cross-module identity and cache invalidation are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for layout compatibility, drops, provenance, cross-module identity and cache invalidation, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM75. For duplicate-instance coalescing, correctness invariants are enforced by verifier, leak, race and conformance gates (M).
      Today: layout compatibility, drops, provenance, cross-module identity and cache invalidation are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for layout compatibility, drops, provenance, cross-module identity and cache invalidation, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM76. For duplicate-instance coalescing, serialization or deterministic ordering is stable across processes and platforms (M).
      Today: layout compatibility, drops, provenance, cross-module identity and cache invalidation are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for layout compatibility, drops, provenance, cross-module identity and cache invalidation, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM77. For duplicate-instance coalescing, memory savings are measured on hello, 100k lines and compiler-sized inputs (M).
      Today: layout compatibility, drops, provenance, cross-module identity and cache invalidation are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for layout compatibility, drops, provenance, cross-module identity and cache invalidation, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM78. For duplicate-instance coalescing, incremental caches and dependency keys account for the representation correctly (M).
      Today: layout compatibility, drops, provenance, cross-module identity and cache invalidation are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for layout compatibility, drops, provenance, cross-module identity and cache invalidation, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM79. For duplicate-instance coalescing, a blocking regression gate preserves the measured improvement (M).
      Today: layout compatibility, drops, provenance, cross-module identity and cache invalidation are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for layout compatibility, drops, provenance, cross-module identity and cache invalidation, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM80. For duplicate-instance coalescing, the mechanism is proven end-to-end in self-hosting with byte-identical output (L).
      Today: layout compatibility, drops, provenance, cross-module identity and cache invalidation are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for layout compatibility, drops, provenance, cross-module identity and cache invalidation, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.


## Track 9: generated-C reduction (MM81–MM90)

- [ ] MM81. For generated-C reduction, current costs and ownership are inventoried with a written measurement baseline (M).
      Today: live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM82. For generated-C reduction, a compact canonical representation is designed with explicit ownership and lifetime rules (M).
      Today: live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM83. For generated-C reduction, a prototype covers the hottest compiler path without changing output (M).
      Today: live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM84. For generated-C reduction, integration replaces the main copy/string/scan-heavy implementation path (L).
      Today: live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM85. For generated-C reduction, correctness invariants are enforced by verifier, leak, race and conformance gates (M).
      Today: live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM86. For generated-C reduction, serialization or deterministic ordering is stable across processes and platforms (M).
      Today: live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM87. For generated-C reduction, memory savings are measured on hello, 100k lines and compiler-sized inputs (M).
      Today: live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM88. For generated-C reduction, incremental caches and dependency keys account for the representation correctly (M).
      Today: live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM89. For generated-C reduction, a blocking regression gate preserves the measured improvement (M).
      Today: live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM90. For generated-C reduction, the mechanism is proven end-to-end in self-hosting with byte-identical output (L).
      Today: live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for live-only emission, runtime fragments, pooled literals, dead globals, metadata gates and unit packing, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.


## Track 10: precise reachability and ownership-copy reduction (MM91–MM100)

- [ ] MM91. For precise reachability and ownership-copy reduction, current costs and ownership are inventoried with a written measurement baseline (M).
      Today: semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM92. For precise reachability and ownership-copy reduction, a compact canonical representation is designed with explicit ownership and lifetime rules (M).
      Today: semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM93. For precise reachability and ownership-copy reduction, a prototype covers the hottest compiler path without changing output (M).
      Today: semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM94. For precise reachability and ownership-copy reduction, integration replaces the main copy/string/scan-heavy implementation path (L).
      Today: semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM95. For precise reachability and ownership-copy reduction, correctness invariants are enforced by verifier, leak, race and conformance gates (M).
      Today: semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM96. For precise reachability and ownership-copy reduction, serialization or deterministic ordering is stable across processes and platforms (M).
      Today: semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM97. For precise reachability and ownership-copy reduction, memory savings are measured on hello, 100k lines and compiler-sized inputs (M).
      Today: semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM98. For precise reachability and ownership-copy reduction, incremental caches and dependency keys account for the representation correctly (M).
      Today: semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM99. For precise reachability and ownership-copy reduction, a blocking regression gate preserves the measured improvement (M).
      Today: semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

- [ ] MM100. For precise reachability and ownership-copy reduction, the mechanism is proven end-to-end in self-hosting with byte-identical output (L).
      Today: semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision are absent, partial, or not continuously proven; current evidence is mostly compiler-wide rather than attributed to this mechanism.
      Done when: this aspect is implemented for semantic roots, indirect edges, trait retention, memory-frugal graphs, copy attribution and last-use precision, measured on representative compiler-sized input, deterministic, cache-safe where relevant, and clean under the relevant conformance, leak, race, verifier and self-host gates.

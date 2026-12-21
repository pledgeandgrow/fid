# Next 100 goals: optimisation and mature compiler

Selection date: 2026-12-20. This is a prioritization checklist only; no roadmap status was changed.

## Batch at a glance

- **Optimisation: 50 goals** — 38 partial goals to finish and 12 open prerequisites.
- **Mature compiler: 50 goals** — lifecycle stages 2–6 across all ten workstreams; all are open.
- **Excluded:** completed goals, continuous/end-roadmap goals, and later comparative benchmark or ratio targets.
- **Completion rule:** use each goal's existing roadmap acceptance text. Partial work means close the remaining evidence gap, not restart the goal.

The optimisation order follows the roadmap's own *Immediate order of attack*. The mature order establishes representation, prototypes, integration, correctness, and determinism before the later measurement, cache, regression-gate, and self-hosting stages.

## Optimisation — 50 goals

OM30 remains after OM22–OM29: the C mid-end becomes default only after its semantic and optimization prerequisites are accepted.

### O1 — Finish measurement and semantic gates — 4 goals

| ID | State | Goal | Source line |
|---|---|---|---:|
| OM3 | Partial | The language comparison baseline is automated (S). | `optimisation-roadmap.md:96` |
| OM7 | Partial | Optimized and unoptimized C outputs are semantically compared (M). | `optimisation-roadmap.md:104` |
| OM8 | Partial | Panic and trace fidelity are gated under optimization (M). | `optimisation-roadmap.md:118` |
| OM9 | Partial | Dynamic and indirect reachability behavior is gated (M). | `optimisation-roadmap.md:146` |

### O2 — Finish linker garbage collection — 5 goals

| ID | State | Goal | Source line |
|---|---|---|---:|
| OM52 | Partial | ELF GCC/clang builds use section GC correctly (S). | `optimisation-roadmap.md:491` |
| OM53 | Partial | Windows GNU/lld builds use section GC correctly (S). | `optimisation-roadmap.md:525` |
| OM54 | Partial | MSVC uses the equivalent stripping mechanism (S). | `optimisation-roadmap.md:546` |
| OM55 | Partial | macOS dead stripping is correct when that target is built (S). | `optimisation-roadmap.md:560` |
| OM56 | Partial | WASI/WebAssembly dead stripping is correct (M). | `optimisation-roadmap.md:574` |

### O3 — Make reachability and pruning honest — 12 goals

| ID | State | Goal | Source line |
|---|---|---|---:|
| OM12 | Partial | Language functions and handwritten runtime functions are separated (S). | `optimisation-roadmap.md:168` |
| OM13 | Partial | Core functions are no longer blanket roots (M). | `optimisation-roadmap.md:184` |
| OM14 | Partial | Runtime features form an explicit dependency graph (M). | `optimisation-roadmap.md:190` |
| OM17 | Partial | Trait and closure reachability is precise (M). | `optimisation-roadmap.md:205` |
| OM18 | Open | Threads, tasks and async roots are feature-dependent (M). | `optimisation-roadmap.md:220` |
| OM19 | Open | Dead monomorphized instances are pruned (M). | `optimisation-roadmap.md:227` |
| OM35 | Partial | Dead types, vtables and forwarders are pruned (M). | `optimisation-roadmap.md:328` |
| OM36 | Partial | Dead extern declarations, stubs and libraries are pruned (M). | `optimisation-roadmap.md:336` |
| OM37 | Partial | Reachability has one implementation and one meaning (M). | `optimisation-roadmap.md:344` |
| OM108 | Partial | Global initializer observability uses effects, not shape (M). | `optimisation-roadmap.md:874` |
| OM113 | Partial | Incremental and cached C builds prune identically (M). | `optimisation-roadmap.md:890` |
| OM120 | Open | OM31–OM40 close only on evidence (S). | `optimisation-roadmap.md:917` |

### O4 — Split the always-linked runtime — 4 goals

| ID | State | Goal | Source line |
|---|---|---|---:|
| OM43 | Partial | Runtime implementations are emitted on demand (M). | `optimisation-roadmap.md:356` |
| OM44 | Partial | Networking is a separately selected feature (M). | `optimisation-roadmap.md:396` |
| OM45 | Partial | Concurrency is a separately selected feature (M). | `optimisation-roadmap.md:450` |
| OM49 | Partial | The always-required runtime core is minimal (M). | `optimisation-roadmap.md:473` |

### O5 — Complete and enable the C mid-end — 10 goals

| ID | State | Goal | Source line |
|---|---|---|---:|
| OM21 | Partial | The C path can run iropt behind a flag (S). | `optimisation-roadmap.md:235` |
| OM22 | Open | Mid-end passes are audited for C-backend assumptions (M). | `optimisation-roadmap.md:262` |
| OM23 | Open | Checked-arithmetic semantics survive optimization (M). | `optimisation-roadmap.md:270` |
| OM24 | Open | C-path inlining is safe and profitable (M). | `optimisation-roadmap.md:277` |
| OM25 | Open | Constant and branch optimization work on the C path (M). | `optimisation-roadmap.md:284` |
| OM26 | Open | IR dead code, dead stores and dead functions run before C generation (M). | `optimisation-roadmap.md:291` |
| OM27 | Open | Closure and dynamic-call devirtualization benefit the C path (M). | `optimisation-roadmap.md:298` |
| OM28 | Open | Effect-driven optimization is available to the C path (L). | `optimisation-roadmap.md:305` |
| OM29 | Open | Loop optimizations are validated for C output (M). | `optimisation-roadmap.md:312` |
| OM30 | Open | The C mid-end becomes default (L). | `optimisation-roadmap.md:319` |

### O6 — Improve remaining code and metadata — 4 goals

| ID | State | Goal | Source line |
|---|---|---|---:|
| OM64 | Partial | Redundant casts and integer widening/narrowing are removed (M). | `optimisation-roadmap.md:627` |
| OM65 | Partial | Control-flow generation is simplified (M). | `optimisation-roadmap.md:635` |
| OM76 | Partial | Size mode can omit nonessential introspection (S). | `optimisation-roadmap.md:700` |
| OM86 | Partial | Optimization artifacts are reproducible and cache-safe (M). | `optimisation-roadmap.md:760` |

### O7 — Verify the mid-end and dataflow foundation — 3 goals

| ID | State | Goal | Source line |
|---|---|---|---:|
| OM126 | Partial | Optimization reaches deterministic fixed points (M). | `optimisation-roadmap.md:935` |
| OM133 | Partial | SSA promotion coverage is complete and reported (M). | `optimisation-roadmap.md:971` |
| OM136 | Partial | Loads forward values across simple CFG joins (M). | `optimisation-roadmap.md:976` |

### O8 — Build verified CFG improvements — 2 goals

| ID | State | Goal | Source line |
|---|---|---|---:|
| OM146 | Partial | CFG canonicalization is a separate verified pass (M). | `optimisation-roadmap.md:1017` |
| OM147 | Partial | Jump threading is semantics-preserving (M). | `optimisation-roadmap.md:1022` |

### O9 — Finish runtime, ABI and cross-target evidence — 5 goals

| ID | State | Goal | Source line |
|---|---|---|---:|
| OM181 | Partial | Print locking is conditional and composable (M). | `optimisation-roadmap.md:1147` |
| OM184 | Partial | Panic paths are physically cold (S). | `optimisation-roadmap.md:1193` |
| OM189 | Partial | ABI behavior has executable oracle tests (M). | `optimisation-roadmap.md:1235` |
| OM194 | Partial | Cross-target codegen has a semantic oracle corpus (M). | `optimisation-roadmap.md:1283` |
| OM200 | Partial | Duplicate generic instances are coalesced when legal (M). | `optimisation-roadmap.md:1308` |

### O10 — Audit generated-C undefined behavior — 1 goal

| ID | State | Goal | Source line |
|---|---|---|---:|
| OM213 | Partial | Generated C is audited for undefined behavior (M). | `optimisation-roadmap.md:1376` |

## Mature compiler — 50 goals

Each workstream must satisfy its stages in order. The stage waves below are dependency floors, not a requirement to run all ten workstreams concurrently. MM25 and MM85 contain dated evidence but remain unchecked, so they stay in this batch until their acceptance is complete.

| Workstream | Stage 2: representation | Stage 3: prototype | Stage 4: integration | Stage 5: correctness | Stage 6: determinism |
|---|---:|---:|---:|---:|---:|
| Interned strings and symbols | MM2 | MM3 | MM4 | MM5 | MM6 |
| Interned types | MM12 | MM13 | MM14 | MM15 | MM16 |
| Arena allocation | MM22 | MM23 | MM24 | MM25 | MM26 |
| Compact numeric IR IDs | MM32 | MM33 | MM34 | MM35 | MM36 |
| Update-in-place passes | MM42 | MM43 | MM44 | MM45 | MM46 |
| Serialization boundaries | MM52 | MM53 | MM54 | MM55 | MM56 |
| Incremental function-level compilation | MM62 | MM63 | MM64 | MM65 | MM66 |
| Duplicate-instance coalescing | MM72 | MM73 | MM74 | MM75 | MM76 |
| Generated-C reduction | MM82 | MM83 | MM84 | MM85 | MM86 |
| Precise reachability and ownership-copy reduction | MM92 | MM93 | MM94 | MM95 | MM96 |

### Stage-by-stage execution list

#### M2 — Representation and ownership — 10 goals

MM2, MM12, MM22, MM32, MM42, MM52, MM62, MM72, MM82, MM92.

| ID | Workstream | Goal | Source line |
|---|---|---|---:|
| MM2 | Interned strings and symbols | Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). | `mature-roadmap.md:74` |
| MM12 | Interned types | Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). | `mature-roadmap.md:94` |
| MM22 | Arena allocation | Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). | `mature-roadmap.md:114` |
| MM32 | Compact numeric IR IDs | Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). | `mature-roadmap.md:149` |
| MM42 | Update-in-place passes | Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). | `mature-roadmap.md:169` |
| MM52 | Serialization boundaries | Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). | `mature-roadmap.md:189` |
| MM62 | Incremental function-level compilation | Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). | `mature-roadmap.md:209` |
| MM72 | Duplicate-instance coalescing | Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). | `mature-roadmap.md:229` |
| MM82 | Generated-C reduction | Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). | `mature-roadmap.md:249` |
| MM92 | Precise reachability and ownership-copy reduction | Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). | `mature-roadmap.md:290` |

#### M3 — Hottest-path prototype — 10 goals

MM3, MM13, MM23, MM33, MM43, MM53, MM63, MM73, MM83, MM93.

| ID | Workstream | Goal | Source line |
|---|---|---|---:|
| MM3 | Interned strings and symbols | Lifecycle stage 3: prototype the hottest compiler path without changing output (M). | `mature-roadmap.md:76` |
| MM13 | Interned types | Lifecycle stage 3: prototype the hottest compiler path without changing output (M). | `mature-roadmap.md:96` |
| MM23 | Arena allocation | Lifecycle stage 3: prototype the hottest compiler path without changing output (M). | `mature-roadmap.md:116` |
| MM33 | Compact numeric IR IDs | Lifecycle stage 3: prototype the hottest compiler path without changing output (M). | `mature-roadmap.md:151` |
| MM43 | Update-in-place passes | Lifecycle stage 3: prototype the hottest compiler path without changing output (M). | `mature-roadmap.md:171` |
| MM53 | Serialization boundaries | Lifecycle stage 3: prototype the hottest compiler path without changing output (M). | `mature-roadmap.md:191` |
| MM63 | Incremental function-level compilation | Lifecycle stage 3: prototype the hottest compiler path without changing output (M). | `mature-roadmap.md:211` |
| MM73 | Duplicate-instance coalescing | Lifecycle stage 3: prototype the hottest compiler path without changing output (M). | `mature-roadmap.md:231` |
| MM83 | Generated-C reduction | Lifecycle stage 3: prototype the hottest compiler path without changing output (M). | `mature-roadmap.md:251` |
| MM93 | Precise reachability and ownership-copy reduction | Lifecycle stage 3: prototype the hottest compiler path without changing output (M). | `mature-roadmap.md:292` |

#### M4 — Main-path integration — 10 goals

MM4, MM14, MM24, MM34, MM44, MM54, MM64, MM74, MM84, MM94.

| ID | Workstream | Goal | Source line |
|---|---|---|---:|
| MM4 | Interned strings and symbols | Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). | `mature-roadmap.md:78` |
| MM14 | Interned types | Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). | `mature-roadmap.md:98` |
| MM24 | Arena allocation | Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). | `mature-roadmap.md:118` |
| MM34 | Compact numeric IR IDs | Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). | `mature-roadmap.md:153` |
| MM44 | Update-in-place passes | Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). | `mature-roadmap.md:173` |
| MM54 | Serialization boundaries | Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). | `mature-roadmap.md:193` |
| MM64 | Incremental function-level compilation | Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). | `mature-roadmap.md:213` |
| MM74 | Duplicate-instance coalescing | Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). | `mature-roadmap.md:233` |
| MM84 | Generated-C reduction | Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). | `mature-roadmap.md:253` |
| MM94 | Precise reachability and ownership-copy reduction | Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). | `mature-roadmap.md:294` |

#### M5 — Verifier, leak, race and conformance invariants — 10 goals

MM5, MM15, MM25, MM35, MM45, MM55, MM65, MM75, MM85, MM95.

| ID | Workstream | Goal | Source line |
|---|---|---|---:|
| MM5 | Interned strings and symbols | Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). | `mature-roadmap.md:80` |
| MM15 | Interned types | Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). | `mature-roadmap.md:100` |
| MM25 | Arena allocation | Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). | `mature-roadmap.md:120` |
| MM35 | Compact numeric IR IDs | Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). | `mature-roadmap.md:155` |
| MM45 | Update-in-place passes | Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). | `mature-roadmap.md:175` |
| MM55 | Serialization boundaries | Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). | `mature-roadmap.md:195` |
| MM65 | Incremental function-level compilation | Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). | `mature-roadmap.md:215` |
| MM75 | Duplicate-instance coalescing | Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). | `mature-roadmap.md:235` |
| MM85 | Generated-C reduction | Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). | `mature-roadmap.md:255` |
| MM95 | Precise reachability and ownership-copy reduction | Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). | `mature-roadmap.md:296` |

#### M6 — Deterministic serialization and ordering — 10 goals

MM6, MM16, MM26, MM36, MM46, MM56, MM66, MM76, MM86, MM96.

| ID | Workstream | Goal | Source line |
|---|---|---|---:|
| MM6 | Interned strings and symbols | Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). | `mature-roadmap.md:82` |
| MM16 | Interned types | Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). | `mature-roadmap.md:102` |
| MM26 | Arena allocation | Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). | `mature-roadmap.md:137` |
| MM36 | Compact numeric IR IDs | Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). | `mature-roadmap.md:157` |
| MM46 | Update-in-place passes | Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). | `mature-roadmap.md:177` |
| MM56 | Serialization boundaries | Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). | `mature-roadmap.md:197` |
| MM66 | Incremental function-level compilation | Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). | `mature-roadmap.md:217` |
| MM76 | Duplicate-instance coalescing | Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). | `mature-roadmap.md:237` |
| MM86 | Generated-C reduction | Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). | `mature-roadmap.md:278` |
| MM96 | Precise reachability and ownership-copy reduction | Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). | `mature-roadmap.md:298` |

## What comes after this batch

The remaining 40 mature goals are stages 7–10: memory measurements, incremental-cache and dependency-key support, blocking regression gates, and byte-identical self-hosted proof. They should follow only after the relevant stage 2–6 foundations are accepted.

For optimisation, continue through the remaining live roadmap order after these 50, without pulling continuous goals back from the end roadmap or starting later benchmark targets ahead of their prerequisites.

Full goal acceptance details remain in `docs/roadmap/optimisation-roadmap.md` and `docs/roadmap/mature-roadmap.md` at the source lines listed above.

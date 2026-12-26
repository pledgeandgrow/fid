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

Dec 25/26 stage-10 evidence rule: `tests/tooling/mm-selfhost-check.sh` binds a
before/after source manifest to the bootstrap's normalized stage-2/stage-3 C
fixpoint and runs each selected full track gate on that fixpoint compiler. Its
pass is self-host evidence, not permission to skip the full-track scope check.
A one-stage `fid-dev` or passing focused units do not satisfy stage 10. The
December 25 `release/fid-dev.exe` (SHA-256
`e48ca10c6dde46ed85e092117c416735060bff2881bd667774435abc97dcf268`) is one-stage.
Its then-fresh 164,212,675-byte C was not a fixpoint; on December 26 another
session's active build had truncated `build/selfhost/fid-dev.c` to zero bytes.
No current-main paired stage-2/stage-3 artifacts exist, so these are focused
or incomplete artifacts only. The December 24 mm3 diagnostic pair is itself
byte-identical (both C files SHA-256
`0d756ba05a7fdb14b8b06d0cfb19b9a4be54976d2e4d9e978abf49a96333dde3`), but its
`selfhost-warm-driver.log` says `selfhost warm C differs`; it predates current
main and has no stable-source manifest, so it completes none of these goals.
A fixpoint and track gates from different compilers or source trees must not be
combined into one stage-10 proof. The separate December 25/26 `build/rel089`
release run also has byte-identical `c2.c`/`c3.c` (164,464,757 bytes each;
SHA-256 `c41188a8047bd0306b75403a46c5321636a2471dfd6d7a16692fd0a79428d8d3`).
It belongs to that release tree, has no MM source manifest or full track-gate
result, and is not current-main stage-10 completion evidence.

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

- [~] MM2. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).
      Dec 24: `sym.fd` and the MM1 inventory define process-lifetime canonical
      storage, ordinary-owner fallback and pointer-free serialization. Partial:
      local/AST/backend names still lack one compact namespace and numeric-id design.

- [~] MM3. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).
      Dec 24: lexer spelling plus selected IR/mono names are implemented prototypes;
      Dec 22 focused gates found output parity. Full hottest-path and memory evidence remain.

- [~] MM4. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).
      Dec 24: integration is real in lexing and selected IR/mono construction, but not all
      identifier, function, method and literal storage; this is not full-track adoption.

- [~] MM5. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).
      Dec 24: `mm-symbol-check.sh` covers verifier, leaks, four workers, interpreter/C/native
      paths and is CI-blocking. A diagnostic run from the main directory with the rebuilt
      stage-3 compiler had 0 failures, including C/native races and warm-cache parity;
      retained blocks/bytes were 5 / 336 enabled versus 7 / 385 disabled. This diagnostic
      does not replace current-main-tree stage-10 evidence.

- [~] MM6. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).
      Dec 24: the gate requires repeated-process and enabled/disabled byte parity; Dec 22
      integrated evidence passed. Fresh cross-platform/self-host proof is still absent.

- [~] MM7. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).
      Dec 24: `mm-ab-baseline.py --only strings` supports all three scales and records
      commit/RSS separately. No current-tree three-scale run was permitted in this lane.

- [~] MM8. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).
      Dec 24: structural text, never pointers, crosses artifacts; the gate requires warm
      import/IR hits on/on/off with identical C. Full namespace adoption remains open.

- [~] MM9. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).
      Dec 24: the symbol gate blocks Linux and Windows CI and checks retained-block delta.
      A compiler-sized memory-improvement threshold is not yet measured or enforced.

- [~] MM10. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).
      Dec 24 disposition: open/blocked. The pinned stage-0 check passed at 06:21, but the
      source manifest changed during the following two-minute quiet window, so no valid
      controlled main-tree bootstrap was started. The diagnostic symbol gate had 0 failures;
      it is not current-main self-host byte-identity proof.
      Dec 25 focused smoke: `fid run tests/tooling/mm_symbol_unit.fd` passed. This used the
      existing release compiler, not a current-main self-hosted compiler; no controlled
      fixpoint, three-scale measurement or self-hosted byte-identity run was performed.
      Dec 25 rebuilt-`fid-dev` evidence: interpreter unit/race and Windows `pe_ir`/`--nat`
      unit/race checks passed; repeated and enabled/disabled hello C was byte-identical.
      The C legs could not run (`zig` was absent, and the located Clang ran out of memory);
      warm mono replay also ended out of memory. No fixpoint or full stage-3 track gate exists.
      Dec 26 full focused gate on the preserved December 25 `fid-dev`: C/interpreter/
      `pe_ir`/`--nat` units and races, leak delta and repeated/on/off hello C all passed.
      Its sole failure was warm-cache cold compilation reporting undefined `pledge_getenv`
      while another session edited `stdlib/os.fd`; this run is source-skew-blocked, not a
      clean full-gate pass. Rerun on the final rebuilt fixpoint compiler.
      Dec 26 rerun after the `os.fd` update: full focused gate 0 failures, including
      real warm import/IR hits with on/on/off byte-identical C. Retention was 5 blocks /
      336 bytes enabled versus 7 / 385 disabled. The before/after manifests differ, including
      `codegen_c.fd`, `iropt.fd`, `nat_ir.fd` and `core.fd`, so this is diagnostic mixed-tree
      evidence rather than a stable-source run. Current-main self-host fixpoint identity
      and full identifier/function/method/literal adoption are still absent, so this is not
      MM10 completion.

## Track 2: interned types

- [~] MM12. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).
      Dec 24: MM11 documents structural keys, process-local ids, caller-owned trees,
      locking and shutdown. Persistent shared trees and sparse compact storage remain undesigned.

- [~] MM13. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).
      Dec 24: IR constructors and mono mangle/key paths are working prototypes with numeric
      instance ids; focused replay preserved output. Hottest-path memory reduction is unproved.

- [~] MM14. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).
      Dec 24: integration covers selected IR/mono constructors, but direct enum construction,
      structural equality and caller-owned tree duplication remain throughout the main paths.

- [~] MM15. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).
      Dec 24: `mm-type-check.sh` covers all IR/AST variants, replay, verifier, leak delta,
      concurrent workers and C/native paths, and blocks CI. The diagnostic rebuilt-stage-3
      run had 0 failures. Type retention was 62 blocks / 2,441 bytes in both modes;
      mono was 80 / 3,264 enabled versus 82 / 3,464 disabled. Current-main-tree
      stage-10 evidence remains separate.

- [~] MM16. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).
      Dec 24: content keys are portable and process-local ids are excluded; fresh on/on/off
      determinism had Dec 22 evidence. Current cross-platform and self-host replay remain open.

- [~] MM17. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).
      Dec 24: `mm-ab-baseline.py --only types` now covers the three required scales with
      byte hashes and peak commit/RSS labels. No current-tree three-scale A/B result exists.

- [~] MM18. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).
      Dec 24: structural content keys and warm import/IR replay on/on/off are gated. Numeric
      ids never cross artifacts; broader direct-constructor adoption and fresh proof remain.

- [~] MM19. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).
      Dec 24: type/mono correctness and retention-delta gates block Linux and Windows CI.
      Neutral micro-retention is not a measured compiler-sized improvement, so this stays partial.

- [~] MM20. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).
      Dec 24 disposition: open/blocked. The pinned stage-0 check passed at 06:21, but the
      source manifest changed during the following two-minute quiet window, so no valid
      controlled main-tree bootstrap was started. The diagnostic type gate had 0 failures;
      it is not current-main self-host byte-identity proof.
      Dec 25 focused smoke: `mm_type_unit.fd` and `mm_mono_unit.fd` passed on the
      interpreter after the ordinary-`AwBuf` compatibility fix. `mm_type_unit.fd` and
      `test_ast_ser_words.fd` also passed with explicit `--target x86_64-windows` native
      emission. No current-main self-host fixpoint or self-hosted byte identity was run.
      Dec 25 rebuilt-`fid-dev` evidence: both interpreter units passed, including all IR/AST
      variants, structural cache replay and compact mono identities. The full C/leak/race
      track gate and controlled stage-2/stage-3 fixpoint remain unrun.
      Dec 26 full focused gate on that preserved binary: 25 C type-race processes and the
      type-race interpreter/native/`--nat` paths passed, but 16 legs failed with undefined
      `pledge_getenv` during concurrent `stdlib/os.fd` edits. The unit/mono/leak/replay result
      is therefore invalid for the current tree and must be rerun on the final fixpoint build.
      Dec 26 rerun after `os.fd` settled: every C, interpreter, `--nat`, race, leak, fresh/
      warm parity leg passed; type retention was 65 blocks / 2,561 bytes in both modes and
      mono 83 / 3,384 enabled versus 85 / 3,584 disabled. Two `pe_ir` builds failed in
      parallel workers through `p_str_no_header` and `PeirGen_resolve_call__own1`
      (`mm_type_unit`, `mm_mono_race`). The before/after manifests differ, including
      `codegen_c.fd`, `iropt.fd`, `nat_ir.fd` and `core.fd`, so the rerun is diagnostic
      mixed-tree evidence, not stable-source proof. That shared backend blocker, absent
      current-main fixpoint identity and incomplete direct-constructor adoption keep MM20 partial.
      Dec 26 PE lifetime follow-up: the failure required both parallel generation and early
      release. `PeirGen_par_job` replaced its global IR slot from the worker, running the
      shared IR graph's destructors while other workers were still reading; the allocators'
      cross-thread owner-return path was not the defect. The worker-side replacement is
      removed, while the existing main-thread early release after the join is unchanged.
      `pe_par_check.sh` now always includes `mm_type_unit.fd` and `mm_mono_race.fd`. The
      edited source passed `fid check compiler/main.fd` (no errors, 175,320 ms), and a
      fixed-source PE unit above the 60,000-instruction parallel threshold passed `FID_VERIFY=1`
      at `FID_PE_PAR=0` and
      three runs at 4, with all four 389,865-byte images identical. The pre-rebuild binary
      still failed that MM gate (2 failed), so actual-unit/full-gate validation awaits the
      integrated rebuild; no self-host byte identity is claimed.

## Track 3: arena allocation

- [~] MM22. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).
      Dec 24: `compiler-arenas.md` defines marks, hold-block ownership, pinning, fallbacks and
      every phase boundary. Raw large-allocation/leak accounting and worker-local windows remain unresolved.

- [~] MM23. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).
      Dec 24: native register allocation and mono structural-key windows are real prototypes;
      parser, typechecker, lowering and optimizer prototypes are absent or were rejected for regressions.

- [~] MM24. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).
      Dec 24: only native allocation and mono keys are integrated. Whole retained AST/IR phases
      correctly remain outside windows, so full track-scope integration is not achieved.

- [~] MM25. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).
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
      Dec 24: the gate is wired on Linux/Windows (MM29). A diagnostic rebuilt-stage-3 run
      had 0 failures: 256 / 445 / 1,042 nonzero native windows on hello/vec/mono, zero missed
      restores and byte-identical executables, plus warm-cache parity and equal 43-block /
      1,736-byte retention on/off. Raw arena large-allocation accounting and current-main
      stage-10 evidence remain open.

- [~] MM26. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).
      Dec 24: marks and hold addresses never cross artifacts; Dec 22 gates covered fresh/warm
      byte parity. Current cross-platform and self-host evidence is still required.

- [~] MM27. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).
      Dec 24: `mm-ab-baseline.py --only arenas` supports all scales and requires active windows
      plus byte parity. No current-tree three-scale measurement was run under this lane's limits.

- [~] MM28. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).
      Dec 24: arena state is process-local and excluded from keys; warm-cache output parity is
      gated. Only the two integrated phases have this evidence, not the full arena scope.

- [~] MM29. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).
      Dec 24: `mm-arena-check.sh` now blocks Linux and Windows CI. It preserves correctness and
      retention delta, but no measured compiler-sized memory improvement/threshold is enforced.

- [~] MM30. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).
      Dec 24 disposition: open/blocked. The pinned stage-0 check passed at 06:21, but the
      source manifest changed during the following two-minute quiet window (`interp.fd`,
      `nat_ir.fd`, `nat_obj.fd`, `wasm.fd` and `amp.fd`), so no valid controlled main-tree
      bootstrap was started. The diagnostic
      arena gate had 0 failures with nonzero native windows and zero missed restores, but a
      current-main fixpoint and the same gate on that new stage 3 are still required.
      Dec 25 focused smoke: `fid run tests/tooling/fn_arena_unit.fd` passed with 120
      functions; the expected interpreter fallback opened 0 windows. No current-main
      self-host fixpoint, new stage-3 gate or self-hosted byte identity was run.
      Dec 25 rebuilt-`fid-dev` retry was resource-blocked before producing output:
      `Panic: out of memory (67108872 bytes requested)`. This is not a passing result.
      A controlled current-main fixpoint and full track gate remain required.
      Dec 26 full focused gate: concurrent scoped marks passed in eight C processes and the
      interpreter; hello/Vec native allocation was byte-identical with 478/551 windows and
      zero missed restores. Four sections failed after undefined `pledge_getenv` appeared
      during concurrent `stdlib/os.fd` edits: runtime units, mono native allocation, warm
      replay and the leak build. These are source-skew blockers; rerun on the fixpoint build.
      Dec 26 rerun after the `os.fd` update: hello/Vec/mono native allocation passed with
      478/551/1,143 windows, zero missed restores and byte-identical executables. Mono-key
      warm import/IR replay passed with four arena windows and on/on/off byte-identical C;
      retention was 46 blocks / 1,856 bytes in both modes, and the C leak delta passed.
      The gate still exited 1 only because `fn_arena_unit` `pe_ir` emission panicked through
      `p_str_no_header` in `PeirGen_par_job`. The arenas-off runtime leg itself passed with
      the expected output and `windows: 0 opened`; the nested outer `FAIL runtime window gate`
      prefix was previously misattributed to that passing leg. The enabled runtime case had
      321 restored windows. The before/after manifests differ, including `codegen_c.fd`,
      `iropt.fd`, `nat_ir.fd` and `core.fd`, so this is diagnostic mixed-tree evidence, not
      stable-source proof. Only native allocation and mono-key integration are in scope, and
      no current-main fixpoint exists.
      Dec 26 correction and PE follow-up: `plain.txt` contains all eight expected lines and
      `plain.err` is exactly `windows: 0 opened, 0 back at their mark, arena chunk 1`; no
      arena implementation change is needed for the alleged arenas-off failure. The shared
      PE worker-cleanup fix described under MM20 leaves parallel generation and main-thread
      early release enabled. Its fixed-source synthetic parity checks passed, but the old
      compiler still fails the real MM regression gate. Rerun `fn-arena-check.sh` and the
      track gate on the integrated rebuild before treating the PE blocker as resolved.

## Track 4: compact numeric IR IDs

- [~] MM32. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).
      Dec 24: `compiler-ir-ids.md` covers every identity domain, owner, invalidation and cache
      boundary. Name-bearing instruction compaction and the sparse-ValueMeta layout remain only directions.

- [~] MM33. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).
      Dec 24: module-local numeric function membership is prototyped in dead-function elimination
      with a string-set A/B fallback; unit/race tests preserve ids and output.

- [~] MM34. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).
      Dec 24: DFE is integrated, but calls, function references, dynamic symbols and dense value
      metadata still carry their old representation. Full main-path compaction remains open.

- [~] MM35. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).
      Dec 24: `mm-ir-id-check.sh` covers reversible/invalid ids, DFE, index rebuild, races, leaks,
      verifier and execution paths, and blocks CI. The diagnostic rebuilt-stage-3 run had 0
      failures on interpreter, C and Linux native paths, with 24 blocks / 1,320 bytes retained
      in both modes and warm-cache byte parity.

- [~] MM36. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).
      Dec 24: process-local positions are never serialized; fresh and warm numeric/string fallback
      parity is gated. Current cross-platform and self-host evidence remains outstanding.

- [~] MM37. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).
      Dec 24: `mm-ab-baseline.py --only ir-ids` extends the three-scale commit/RSS and byte-hash
      harness to numeric membership. Harness support is not a completed three-scale measurement.

- [~] MM38. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).
      Dec 24: canonical names remain the persistent keys and numeric ids are reconstructed locally;
      warm replay is gated. Name-bearing IR and sparse metadata still need their cache accounting.

- [~] MM39. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).
      Dec 24: the numeric-id gate now blocks Linux and Windows CI. It checks non-regression in
      retention and correctness, not a measured three-scale memory improvement.

- [~] MM40. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).
      Dec 24 disposition: open/blocked. The pinned stage-0 check passed at 06:21, but the
      source manifest changed during the following two-minute quiet window (`interp.fd`,
      `nat_ir.fd`, `nat_obj.fd`, `wasm.fd` and `amp.fd`), so no valid controlled main-tree
      bootstrap was started. The diagnostic
      numeric-ID gate had 0 failures, but a current-main fixpoint and the same gate on that new
      stage 3 are still required.
      Dec 25 focused smoke: `fid run tests/tooling/mm_ir_id_unit.fd` passed. No
      current-main self-host fixpoint, new stage-3 gate or self-hosted byte identity was run.
      Dec 25 rebuilt-`fid-dev` evidence: the interpreter unit passed stable/reversible ids,
      invalid-id rejection, exact DFE and index rebuilding. This remains focused evidence;
      no controlled stage-2/stage-3 C identity or full fixpoint-compiler track gate exists.
      Dec 26 full focused gate on the preserved `fid-dev`: 0 failures across C, interpreter,
      `pe_ir`, `--nat`, enabled/disabled races, verifier, leaks and warm replay. Fresh and
      warm numeric/string-fallback C was byte-identical; retention was 27 blocks / 1,440 bytes
      in both modes. This completes the focused track gate only, not current-main self-host
      stage 10 or the broader compact-ID scope.

## Track 5: update-in-place passes

- [~] MM42. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).
      Dec 24: `compiler-inplace.md` defines local payload edits, metadata transfer, snapshots,
      invalidation and publication. Whole-function snapshots, SSA temporaries and memo copies lack replacements.

- [~] MM43. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).
      Dec 24: integer constant folding matches the live instruction in place and retains an
      owned-enum fallback; focused gates preserve traps, ids, metadata and output.

- [~] MM44. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).
      Dec 24: the main fold pass is integrated, but other per-function/module passes and
      validation/cache boundaries still copy as inventoried. This is single-pass adoption.

- [~] MM45. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).
      Dec 24: `mm-inplace-check.sh` covers translation validation/rollback, traps, metadata,
      workers, leaks, interpreter/C/native parity and blocks CI. The diagnostic mm3-stage-3
      rerun passed all four unit C/interpreter/native/leak legs, with no invalid free/access,
      plus enabled/fallback C, translation validation, optimized executables and warm replay:
      0 failures. This validates the completed `pdb_loc_expr` integration diagnostically;
      current-main self-host evidence remains tracked under MM50.

- [~] MM46. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).
      Dec 24: local positions never cross artifacts; enabled/fallback/repeated and warm-cache C
      must be identical. Dec 22 evidence passed, but current cross-platform/self-host proof is absent.

- [~] MM47. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).
      Dec 24: `mm-ab-baseline.py --only inplace` enables the C mid-end and supports all three
      scales with A/B output hashes. No current three-scale per-pass or whole-process result was run.

- [~] MM48. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).
      Dec 24: output-preserving editing is outside persistent keys and warm lowering/iropt replay
      is gated. Memo preimages still own whole-function encodings and broader pass coverage is open.

- [~] MM49. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).
      Dec 24: the in-place gate now blocks Linux and Windows CI. No allocation or compiler-sized
      peak-memory improvement threshold is yet established for it to preserve.

- [~] MM50. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).
      Dec 24 disposition: open/blocked. The pinned stage-0 check passed at 06:21, but the
      source manifest changed during the following two-minute quiet window (`interp.fd`,
      `nat_ir.fd`, `nat_obj.fd`, `wasm.fd` and `amp.fd`), so no valid controlled main-tree
      bootstrap was started. After the current `pdb_loc_expr` integration was complete, the
      full diagnostic in-place gate passed with 0 failures, including all four unit legs and
      integrated C/TV/optimized/warm sections. That used the older mm3 stage 3, not a
      current-main fixpoint; a controlled current-main fixpoint and the same fully passing
      track gate on its new stage 3 remain required.
      Dec 25 focused smoke: `fid run tests/tooling/mm_inplace_unit.fd` passed,
      including its 400-worker section. No current-main self-host fixpoint, new stage-3
      track gate or self-hosted byte identity was run.
      Dec 25 rebuilt-`fid-dev` evidence: the interpreter unit passed payload replacement,
      id/lookup preservation, metadata retention, trap rejection and 400 workers. Full
      track scope and current-main self-host byte identity remain unproved.
      Dec 26 full focused gate: C, interpreter, `--nat`, leak instrumentation, enabled/
      fallback/repeated C, translation validation, optimized executables and warm replay all
      passed. The sole failure was Windows `pe_ir` emission: parallel workers panicked on
      `p_str_no_header` through `PeirGen_resolve_call__own1`. That backend blocker and the
      absent current-main fixpoint keep MM50 partial.
      Dec 26 rerun: C and interpreter units, enabled/fallback/repeated C, translation
      validation, optimized executables and warm replay passed. The `pe_ir`, `--nat` and
      leak-instrumented compiler builds instead failed to parse current `compiler/main.fd`
      at lines 7164-7166 (`expected fn but got ...`): the preserved December 25 compiler is
      now too old for the tree, so this rerun neither clears the earlier backend blocker nor
      supplies current-compiler evidence. The before/after manifests also differ, including
      `codegen_c.fd`, `iropt.fd`, `nat_ir.fd` and `core.fd`; this was not a stable-source run.
      Other pass/snapshot scope and a current-main fixpoint-plus-track-gate run remain open.

## Track 6: serialization boundaries

- [~] MM52. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).
      Dec 24: the schema registry and `compiler-serialization.md` now include bounded ranges,
      exact-consumption and ownership rules. AST/memo boundaries still lack lazy compact representations.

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
      `fid fmt --check`. This is primitive evidence, not full-track adoption:
      no compiler-sized memory was measured, and MM53 remains partial beyond the
      integrated cache paths described below.
      Dec 24: bounded `ArBuf` views now reach the lowered-IR lookup and nested replay
      path without a wire-format migration. The optimizer memo also replays bounded
      file slices and fresh owned entries through `imc_take`. The diagnostic rebuilt-stage-3
      incremental gate had 0 failures on interpreter, C and Linux native paths, including
      real optimizer hits, cold/warm/corruption parity and function-environment C execution.
      Current-main-tree self-host evidence and the rest of the track scope remain open.

- [~] MM54. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).
      Dec 24: `irc_lookup_reader` and `ir_byte_reader` eliminate outer and nested serialized
      payload copies on lowered-IR hits, with `FID_IRCACHE_BORROW=0` as fallback. `imc_take`
      extends exact bounded replay to the optimizer memo and keeps fresh owned entries reusable
      after streaming writes. The diagnostic rebuilt compiler exercised these paths end to end.
      AST and mid-end delta boundaries still materialize whole payloads; current-main-tree
      self-host evidence is tracked at MM60/MM70.

- [~] MM55. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).
      Dec 24: bounded-range/overread units and `mm_ser_index_unit.fd` are CI-gated, with
      borrowed/copying execution parity in `mm-incremental-check.sh`. The diagnostic
      rebuilt-stage-3 incremental and cache-schema gates both had 0 failures on interpreter,
      C and Linux native paths, including verifier and leak-instrumented legs; current-main
      self-host proof remains at MM60.

- [~] MM56. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).
      Dec 24: the lowered-IR wire format and keys are unchanged; deterministic cache bytes and
      cold/warm/copy-fallback/off parity passed the diagnostic rebuilt-stage-3 full gate.
      Cross-platform and current-main self-host replay remain open.

- [~] MM57. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).
      Dec 24: the A/B harness measures warm serialization at all three scales and requires hits
      plus cold/warm parity. Hello smoke passed with 497 hits in both modes, but used the old binary
      and equal 165.5 MiB peaks; this validates the harness, not the new mechanism or three scales.

- [~] MM58. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).
      Dec 24: bounded borrowing is representation-only and excluded from cache salts/stamps;
      canonical keys and artifact bytes are unchanged. `fc21` has unrelated concurrent failures,
      and warm current-compiler replay remains to be verified.

- [~] MM59. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).
      Dec 24: serialization and incremental gates now block Linux and Windows CI, including
      corruption fallback and bounded/copying parity. No measured memory improvement threshold exists yet.

- [~] MM60. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).
      Dec 24 disposition: open/blocked. The pinned stage-0 check passed at 06:21, but the
      source manifest changed during the following two-minute quiet window (`interp.fd`,
      `nat_ir.fd`, `nat_obj.fd`, `wasm.fd` and `amp.fd`), so no valid controlled main-tree
      bootstrap was started. The diagnostic
      cache-schema and incremental gates both had 0 failures, but current-main fixpoint identity
      and same-compiler warm replay with real lowered-cache hits remain unproved.
      Dec 25 partial evidence: the new `mm_serialization_bytes_unit.fd` passed on the
      interpreter and explicit Windows `pe_ir`/`--nat` emission with `FID_IROPT_OFF=vecdata`.
      It checks compact and directly constructed ordinary `AwBuf` storage against legacy wire
      bytes, binary strings, slices and truncation. Explicit Windows native
      `mm_cache_schema_unit.fd` (including 400 workers) and `mm_ser_index_unit.fd` passed.
      The full schema gate passed its interpreter, stdlib/import cold/warm/off parity and
      corruption-fallback sections, but had 7 failures in unavailable C/target-environment
      legs: no C toolchain was installed, and unqualified native `emit` produced Mach-O files
      that failed with `Exec format error`. The old release compiler also requires `vecdata`
      off for these compact-Vec native tests. No C/leak leg, current-main self-host fixpoint
      or self-hosted byte identity was completed, so the lifecycle goal remains partial.

## Track 7: incremental function-level compilation

- [~] MM62. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).
      Dec 24: shared-buffer entries now have bounded outer/nested readers and an explicit copying
      fallback. Whole-function IR ownership, broad salts and cross-layer dependency design remain.

- [~] MM63. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).
      Dec 24: per-function lowering reuse is a working prototype with bounded replay, one-body
      edit reuse and corruption fallback. Reader units passed on interpreter, C and Linux
      native paths in the diagnostic rebuilt-stage-3 gate.

- [~] MM64. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).
      Dec 24: `Lowerer_lower_func` consumes the bounded reader directly. A diagnostic rebuilt
      compiler exercised integrated replay with real lowered and optimizer hits. Optimization/backend
      artifacts, semantic summaries and layout remain separate or whole-program; current-main
      self-host evidence remains at MM70.

- [~] MM65. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).
      Dec 24: `mm-incremental-check.sh` gates borrowed/copying modes, verifier, leaks,
      execution paths, edits and corruption in CI. The diagnostic rebuilt-stage-3 run had
      0 failures on interpreter, C and Linux native paths. Its function-environment section
      also compiled and ran warm C with all required declarations and expected output.

- [~] MM66. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).
      Dec 24: cold/warm/repeat/copy-fallback/off produced identical C and deterministic cache
      bytes in the diagnostic rebuilt-stage-3 gate; optimizer memo replay likewise had real
      hits and byte parity. Cross-platform and current-main self-host replay remain open.

- [~] MM67. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).
      Dec 24: Dec 5 measured hello and generated-100k warm/edit behavior; serialization now has
      a three-scale warm A/B harness. A current compiler-sized incremental memory measurement is absent.

- [~] MM68. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).
      Dec 24: one-body edits retain unrelated hits and representation borrowing does not alter
      keys. Program-wide salts and coarse module/global dependencies still limit precision.

- [~] MM69. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).
      Dec 24: incremental correctness/determinism now blocks Linux and Windows CI. It does not
      enforce warm-build time or memory improvement, so the measured-improvement half remains open.

- [~] MM70. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).
      Dec 24 disposition: open/blocked. The pinned stage-0 check passed at 06:21, but the
      source manifest changed during the following two-minute quiet window (`interp.fd`,
      `nat_ir.fd`, `nat_obj.fd`, `wasm.fd` and `amp.fd`), so no valid controlled main-tree
      bootstrap was started. The diagnostic
      incremental and standalone irocache gates had 0 failures with real warm hits, including
      293/293 optimizer hits on the unchanged closure replay. Current-main fixpoint identity and
      same-compiler compiler-scale cold/warm/off byte identity remain unproved.
      Dec 25 partial evidence: `mm_imc_lifecycle_unit.fd` passed retained mode on the
      interpreter and one-shot mode with explicit Windows native emission. It verified empty
      one-shot memo state, IMC version 3 and an exact real file-backed reload.
      `mm_incremental_unit.fd` passed explicit Windows native runs with
      `FID_IRCACHE_BORROW=1` and `0`. The full incremental gate passed lowered/optimizer
      cold/warm/repeat/off parity, edit reuse and corruption fallback, but had 10 failures
      from the same C/target environment plus the old release compiler's spawn-name replay
      retaining `replay_worker`. No C/leak leg, large-streaming lifecycle test, current-main
      self-host fixpoint or compiler-scale self-hosted byte identity was completed.

## Track 8: duplicate-instance coalescing

- [~] MM72. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).
      Dec 24: exact ICF has numeric signature/body buckets and transient ownership rules. Layout-
      compatible near-duplicates, drop behavior, cross-unit identity and stable decisions still need design.

- [~] MM73. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).
      Dec 24: exact-body ICF is implemented with hash buckets plus exact serialized comparison;
      unit tests preserve different bodies and address identity. Target near-duplicate gains are unmeasured.

- [~] MM74. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).
      Dec 24: exact ICF runs in the main iropt pipeline before DFE. Vec/HashMap generics and
      cross-unit COMDAT-style sharing remain excluded, so full duplicate-instance integration is incomplete.

- [~] MM75. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).
      Dec 24: `mm-coalesce-check.sh` covers exact folding, address identity, translation validation,
      workers/processes, leaks and execution parity, and blocks CI. The diagnostic rebuilt-stage-3
      run had 0 failures on interpreter, C and Linux native paths, including four independent
      processes, optimized execution, leak instrumentation and deterministic warm replay.

- [~] MM76. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).
      Dec 24: canonical candidate order and warm replay are gated, with Dec 22 integrated evidence.
      Stable cross-module decisions and current self-host/platform proof remain absent.

- [~] MM77. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).
      Dec 24: the inventory measures small exact-shape groups and finds no monomorphized duplicates;
      it explicitly cannot see target near-duplicates. Generated-100k and compiler-scale attribution remain missing.

- [~] MM78. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).
      Dec 24: warm lowering/iropt replay is deterministic, but ICF decisions are recomputed and
      alias changes can broadly invalidate lowering. Stable cached coalescing provenance is not implemented.

- [~] MM79. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).
      Dec 24: exact-coalescing correctness now blocks Linux and Windows CI. There is no measured
      duplicate/memory reduction baseline or threshold for the gate to preserve.

- [~] MM80. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).
      Dec 24 disposition: open/blocked. The pinned stage-0 check passed at 06:21, but the
      source manifest changed during the following two-minute quiet window (`interp.fd`,
      `nat_ir.fd`, `nat_obj.fd`, `wasm.fd` and `amp.fd`), so no valid controlled main-tree
      bootstrap was started. The diagnostic
      exact-coalescing gate had 0 failures, but a current-main fixpoint and the same gate on that
      new stage 3 are still required.
      Dec 25 focused smoke: `fid run tests/tooling/mm_coalesce_unit.fd` passed. No
      current-main self-host fixpoint, new stage-3 gate or self-hosted byte identity was run.
      Dec 25 rebuilt-`fid-dev` evidence: the interpreter unit passed exact-only folding,
      call/address identity, DFE and 400 workers. Near-duplicate/full-track scope and
      current-main self-host byte identity remain open.
      Dec 26 full focused gate on the preserved `fid-dev`: 0 failures across C, interpreter,
      `pe_ir`, `--nat`, leaks, four processes, translation validation, enabled/disabled
      execution and warm lowering/optimizer replay. Enabled fresh-process C was deterministic.
      This is a full focused-track pass, not a current-main self-host fixpoint or proof of
      the excluded near-duplicate/cross-unit scope.

## Track 9: generated-C reduction

- [~] MM82. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).
      Dec 24: demand-selected SIMD declarations/definitions share one live-IR gate and own no
      persistent state. The larger runtime closure, metadata and unit-packing representations remain open.

- [~] MM83. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).
      Dec 24: the SIMD runtime fragment is a working output-reduction prototype with conservative
      whole-program fallback. It does not prototype reduction for the largest remaining C fragments.

- [~] MM84. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).
      Dec 24: SIMD selection is integrated into C generation for all C targets. Runtime services,
      registration metadata and duplicate unit content still dominate beyond this one fragment.

- [~] MM85. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).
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
      Dec 24: `mm-generated-c-check.sh` blocks CI and covers SIMD/leaks/races/targets. The
      diagnostic rebuilt-stage-3 run passed runtime gating, native output, warm caches and
      Windows/Linux/WASI feature selection, but had 2 failures: GCC rejected the generated
      `_mm_mul_epi64` SIMD C, so the SIMD C runtime and leak legs did not complete. The source
      generator now uses SSE2 stores plus `_mm_set_epi64x`, with unsigned products preserving
      the low 64 bits. A focused current-source `CCodeGen_generate` harness emitted that C;
      normal and `P_LEAKS` runs passed nine negative/extreme i64 multiplication lanes, and the
      instrumented run freed every block. The resumed current-source diagnostic-driver gate then
      passed with 0 failures, including C/leak execution, four concurrent processes, warm caches
      and Windows/Linux/WASI feature selection. Its newly reachable link leg exposed a missing
      compact-f32 helper and incorrect f32 pointer strides; the emitted helper and loads/stores
      were repaired, and direct 13-lane add/sub/mul tests passed normally and with `P_LEAKS`,
      again freeing every block. This is diagnostic-driver evidence, not a current-main result.

- [~] MM86. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).
      Dec 24: repeated processes, warm caches and Windows/Linux/WASI feature selection are gated.
      Current cross-platform execution and self-host byte identity remain unverified.

- [~] MM87. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).
      Dec 24: hello C-size reductions and generic compile-memory baselines are recorded, but
      generated-100k/compiler mechanism-attributed memory and C-size measurements are still missing.

- [~] MM88. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).
      Dec 24: live feature selection has deterministic warm lowering replay. Runtime fragments
      are regenerated, not reusable stable artifacts, and unit-packing invalidation remains coarse.

- [~] MM89. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).
      Dec 24: generated-C correctness now blocks Linux and Windows CI. CI supplies no baseline-fid
      or size/memory threshold, so it does not yet preserve a measured reduction automatically.

- [~] MM90. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).
      Dec 24 disposition: open/blocked. The pinned stage-0 check passed at 06:21, but the
      source manifest changed during the following two-minute quiet window (`interp.fd`,
      `nat_ir.fd`, `nat_obj.fd`, `wasm.fd` and `amp.fd`), so no valid controlled main-tree
      bootstrap was started. The old diagnostic gate's SIMD C compile and dependent leak leg
      failed because `_mm_mul_epi64` initialized `__m128i` from `int`. Current-source focused
      evidence now covers the SSE2 replacement: generated C compiled, nine wrapping i64 lanes
      passed normally and with `P_LEAKS`, and every block was freed. A stable-snapshot
      compiler-scale replay also reproduced the warm-only OM106 drift: cold/cache-off C matched,
      while warm C added only three assignments in `cmd_privacy_report` despite real lowered and
      optimizer hits. Warm import-cache use alone matched cold; lowered-IR replay alone, with
      import/optimizer/midend caches off, reproduced the exact warm hash with 11,421 hits. Thus
      lowered replay is the isolated correctness blocker; no speculative OM106 change was made.
      The resumed exact `cmd_privacy_report` regression passed cold/warm/repeat/off C identity in
      plain mode (512 lowered hits) and optimized mode (512 lowered and 100 optimizer hits).
      The resumed current-source diagnostic-driver generated-C gate also passed with 0 failures;
      direct SSE2 i64 and compact-f32 runtime lanes passed normally and with `P_LEAKS`.
      The full track gate on a controlled current-main three-stage fixpoint remains required.
      Dec 25 focused static checks: `om41-runtime-inventory.py --check` and
      `om50-feature-gate-check.py` passed, inventorying 559 runtime functions, 153 variables
      and 13 feature flags with no outside-gate references. No current-main self-host
      fixpoint, full new stage-3 track gate or self-hosted byte identity was run.
      Dec 25 rebuilt-`fid-dev` evidence: repeated hello C was byte-identical, SIMD C retained
      its runtime, and both static inventory/feature gates passed. Larger runtime-fragment
      reduction and controlled current-main self-host parity remain incomplete.
      Dec 26 full focused gate on the preserved `fid-dev`: 0 failures. It passed runtime
      inventory/gating, deterministic hello C, pruned/fallback selection, C/`pe_ir`/`--nat`
      execution, leaks, four processes, warm hits/parity and Windows/Linux/WASI selection.
      This does not prove current-main self-host output identity or the larger runtime,
      metadata and unit-packing reductions outside the integrated SIMD fragment.

## Track 10: precise reachability and ownership-copy reduction

- [~] MM92. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M).
      Dec 24: `ir_generated_body_callees` is a canonical caller-owned edge list shared by IR DFE
      and C liveness. A single root table for every reach layer and complete copy-attribution design remain open.

- [~] MM93. Lifecycle stage 3: prototype the hottest compiler path without changing output (M).
      Dec 24: generated-body edges and default LF15 ownership cancellation are working prototypes;
      focused fixtures remove redundant counts while retaining moves, mutation and long lifetimes.

- [~] MM94. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L).
      Dec 24: IR DFE, C liveness and lowering ownership cancellation are integrated. AST/native/root
      tables still duplicate conservative rules and indirect/trait retention remains imprecise.

- [~] MM95. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M).
      Dec 24: `mm-reachability-check.sh` covers the canonical-edge negative self-test, ownership
      conformance/leaks, translation validation and execution parity, and blocks CI. The diagnostic
      rebuilt-stage-3 run had 0 failures on C and Linux native paths, four concurrent optimized
      programs, leak instrumentation and deterministic warm replay.

- [~] MM96. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M).
      Dec 24: generated-body output and warm lowering/iropt replay must be deterministic; Dec 22
      evidence passed. Current cross-platform and self-host proof remains outstanding.

- [~] MM97. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M).
      Dec 24: hello/om2 reach and copy-count evidence exists, but the inventory explicitly lacks
      100k/compiler reach-table audits and surviving-copy attribution at the required scales.

- [~] MM98. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M).
      Dec 24: warm replay preserves generated-body and ownership results. Shared root decisions
      are not a stable cache artifact and indirect dependency precision remains incomplete.

- [~] MM99. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M).
      Dec 24: reachability/ownership correctness now blocks Linux and Windows CI. No compiler-sized
      retained-function, memory or surviving-copy improvement threshold is enforced.

- [~] MM100. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L).
      Dec 24 disposition: open/blocked. The pinned stage-0 check passed at 06:21, but the
      source manifest changed during the following two-minute quiet window (`interp.fd`,
      `nat_ir.fd`, `nat_obj.fd`, `wasm.fd` and `amp.fd`), so no valid controlled main-tree
      bootstrap was started. The diagnostic
      reachability/ownership gate had 0 failures, but a current-main fixpoint and the same gate
      on that new stage 3 are still required.
      Dec 25 focused smoke: `om105-runtime-roots-check.sh` passed both normally and with
      `SELFTEST=1`. No current-main self-host fixpoint, new stage-3 gate or self-hosted byte
      identity was run.
      Dec 25 rebuilt-`fid-dev` evidence: `test_vec_builtins.fd` passed on the interpreter;
      repeated optimized C was byte-identical, and the runtime-roots negative self-test passed.
      Indirect/trait precision, remaining root-table scope and current-main self-host parity
      are not complete.
      Dec 26 full focused gate with Clang: the sole failure was `rc_cancel`, whose local
      enabled/disabled output was contaminated by MSVC linker warnings LNK4078/LNK4254.
      Canonical generated-body edges, generated Vec bodies, translation validation, optimized
      C, `pe_ir`, `--nat`, leaks, concurrency and warm replay passed. The Zig rerun had 0
      failures, including ownership-copy reduction (13 counts removed), enabled/disabled
      output parity with every block freed, and all generated-body/backend/leak/warm legs.
      The rerun before/after manifests differ (7,245 to 7,254 files), including changes to
      `codegen_c.fd`, `iropt.fd`, `nat_ir.fd`, `core.fd` and reachability tests/scripts; it is
      diagnostic mixed-tree evidence, not stable-source proof. No current-main fixpoint exists,
      and indirect/trait precision plus the remaining root-table scope are still incomplete.

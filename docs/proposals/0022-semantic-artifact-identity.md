# 0022: Semantic artifact identity and cache invalidation

- **Status:** proposed; parsed-AST hashing, conservative parsed-AST stamp
  metadata and an opt-in transitive parsed-AST reuse path are implemented
  (EV26), but configured/expanded/typechecked semantic identity is not yet a
  cache-validity contract
- **Decision:** (pending)

## Problem

Incremental stamps and test caches keyed by source bytes rebuild when only
comments or formatting change. Replacing a byte hash with the current parsed
AST hash would be unsafe: parsing alone has not resolved imports and type
aliases, selected `@cfg` variants, or expanded comptime code. Two parsed
modules with the same local AST can therefore mean different programs in
different dependency/configuration contexts.

The reverse error is also possible. Parser-generated fresh names can make two
equivalent parse trees hash differently. Semantic identity needs an explicit
normalization boundary and a conservative fallback, not a new name for the
source hash.

## Change

Use a versioned, domain-separated semantic identity alongside the existing
byte identity:

```text
module-byte:      hash of exact source bytes
module-semantic:  hash of the normalized, typechecked module in its context
build-key:        compiler, target, edition, flags and relevant environment
artifact-key:     module-semantic + transitive dependency identities + build-key
```

`ast_semantic_hash` remains useful as **parsed-AST identity**. Its current
`sha256:` digest and separately versioned `ast_semantic_bytes` payload are not
promoted to whole-module semantic identity. A stamp must label which level a
hash represents; an unlabeled `semantic` field is forbidden.

### Normalization levels

1. **Parsed AST (implemented).** Ignore comments, formatting whitespace,
   redundant parentheses and ordinary source locations. Preserve semantic
   markers such as `errdefer` and `no_grad`. Names and literal values remain
   significant. This level is suitable for diagnostics, experiments and a
   future formatting-only fast path whose result is independently checked.
2. **Configured AST.** Resolve file/module identity, apply `@cfg` under the
   build key, and record the selected import paths. Unselected branches do not
   contribute bytes; selected attributes and declarations do.
3. **Expanded AST.** Expand comptime and derive output under a recorded
   compiler/comptime environment identity. Canonicalize compiler-generated
   fresh names by their structural binding site, never by a process-global
   counter. User names remain significant.
4. **Typechecked module.** Normalize aliases to their resolved types where the
   alias itself is not part of the public API, include inferred types/effects
   that affect downstream checking, and identify generic declarations before
   monomorphization. Public API identity is a separate digest so changing an
   alias's spelling can preserve implementation identity while still changing
   API identity.

A module's artifact key includes the semantic identities of its resolved
dependencies and the complete build key. It never incorporates absolute paths,
timestamps, unordered map iteration, source line tables or process-specific
fresh-name counters.

### Stamps

Extend the stamp format with optional records such as:

```text
parsed-ast sha256:<64 hex> <path>
semantic sha256:<64 hex> <path>
```

Byte hashes and absent-path records remain mandatory. Old stamps remain
readable. A new compiler must not treat a missing or unrecognized semantic
record as a hit.

The initial integration only **writes and verifies** parsed-AST records while
continuing to use byte hashes for ordinary up-to-date decisions. The current
opt-in reuse slice is deliberately narrower than whole-module semantic
identity: `FID_SEMANTIC_CACHE=1` independently reparses every stamped file and
may promote a byte miss only when the complete transitive parsed identities
match. A byte hit remains valid without the override. Any missing identity,
parse failure, changed absent path, build-key change or damaged output falls
back to a miss. Configured, expanded and typechecked semantic hits still
require:

- every source and absent-path dependency has a semantic identity;
- import resolution and the build key are identical;
- the output artifact is intact;
- the semantic reader accepts the complete record, with no trailing or
  truncated payload;
- any input lacking a supported identity falls back to the byte comparison.

Semantic identity changes cache lookup, not correctness. A semantic hash
collision or normalization bug must not turn an unknown context into a cache
hit: conservative fallback is required at every incomplete level.

### Pure-test cache

A pure test may be cached only after its declared purity and complete runtime
environment are represented in the key:

```text
test-key = test function semantic identity
         + transitive pure callee semantic identities
         + compiler/backend/build key
         + explicit input/fake-world seed identity
```

A test that reads files, environment, clocks, random state, network, global
mutable state or an OS scheduler is not pure merely because its AST is
unchanged. `@hermetic`/`world.fd` tests include their seed and fake-world
initial state. Real threads and sockets remain outside the pure-test cache
until EV24 gives them deterministic identities.

The pure-test cache itself is a separate implementation milestone; this
proposal does not claim one exists today.

## What it breaks

Existing stamps remain valid as byte-keyed stamps. Adding labeled records
requires a reader that accepts both the old and new format. No language source
changes meaning and no edition gate is needed.

Semantic renaming and `ark.lock` dependency identities are later consumers of
the same contract. They are not implemented by adding hashes to stamps and
must not reuse parsed-AST identity as if it were typechecked identity.

## Alternatives

- **Keep byte hashes only.** Correct and simple, but formatting-only edits
  continue to invalidate all downstream work.
- **Use the current parsed-AST hash now.** Rejected: imports, `@cfg`, aliases
  and comptime context make it an incomplete validity key.
- **Hash formatted source.** Easy, but formatting choices become part of the
  semantic contract and semantic rename remains textual.
- **A Unison-style codebase database.** Rejected for this goal. Files, Git and
  vendoring remain authoritative; hashes are metadata and cache keys.

## Implementation

1. **Keep the primitive tested.** `ast_semantic_bytes`,
   `ast_semantic_hash`, `test_ev26_semantic_ast_hash`, `test_ast_ser_words`
   and the `mm_type_unit` regression tests cover the existing parsed level.
2. **Stamp metadata (implemented).** `IncStamp` carries labeled
   `parsed-ast sha256:` records alongside mandatory byte dependencies. The
   hosted front end records the main file, core, parsed runtime files and
   Fides imports; reparsing a path updates its record. The reader accepts old
   stamps and rejects malformed, truncated, duplicate, orphaned or
   unknown-algorithm records. `inc_up_to_date` remains the ordinary byte-keyed
   check. `ev26_semantic_stamp` covers round-trip, old-stamp compatibility,
   formatting-only byte misses and malformed rows. The no-std main/import path
   is also wired and covered by `ev26_no_std_pipeline`.
3. **Transitive parsed-AST reuse (implemented, opt-in).**
   `compiler/semantic_cache.fd` wraps the byte check for hosted `ccompile` and
   Windows `emit`. With `FID_SEMANTIC_CACHE=1`, a byte miss is promoted only
   after every stamped file reparses successfully and matches its stored
   parsed identity; exact output, build-key and absent-path checks still apply.
   Legacy stamps can retain byte hits but cannot be promoted. The production
   policy is covered by `ev26_semantic_reuse`, including main/dependency
   formatting hits, semantic-change misses and poisoning controls. This does
   not claim configured/typechecked identity or a rebuilt-CLI differential.
4. **Contextual normalization.** Add configured/expanded/typechecked payload
   versions in that order. Each gets positive equivalence tests and negative
   tests for dependency, configuration and generated-code changes.
5. **Contextual semantic reuse.** Extend the opt-in path only after those
   identities exist. A differential gate runs both modes and compares every
   output and diagnostic verdict.
6. **Pure tests (blocked).** Implement the cache only after purity and
   environment keys are complete. Current `!Pure` does not establish identity
   for mutable globals, clocks, environment, scheduling or fake-world state.
   Record hit/miss reasons and test a formatting-only edit, a callee edit, an
   imported constant edit, a `@cfg` switch and a comptime output change.
7. **Later consumers.** Add `ark.lock` semantic dependency identity and
   semantic rename only after the typechecked module contract is stable.

**Verification.** Hash determinism across processes and map orders; malformed
and adversarial serialization; no absolute path/line dependence; all cache
hits justified by identical outputs. A deterministic writer bug remains a
correctness bug and is outside the cover of semantic caching (see
`ml-determinism.md`).

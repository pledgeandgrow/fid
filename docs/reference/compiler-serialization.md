# Compiler serialization schemas

The compiler persists parsed ASTs, lowered functions and optimization results.
Those artifacts are cache entries, not a stable public file format: a reader
must reject an artifact whose schema or provenance does not belong to the
current compilation.

## Registry and ownership

`compiler/ast_ser.fd` owns the schema constants and the common header codec:

| Artifact | Constants | Provenance word |
|---|---|---|
| raw AST `Program` payload | `CACHE_AST_PROGRAM_*` | none; the raw payload has only magic and version |
| checked stdlib/runtime AST | `CACHE_STDLIB_*` | library content/configuration hash |
| imported-module AST | `CACHE_IMPORT_*` | source/word/compiler key |
| lowered per-function IR | `CACHE_IR_*` | declaration/environment salt |
| mid-end memo | `CACHE_MEC_*` | compiler identity |
| iropt memo | `CACHE_IMC_*` | compiler identity |

`aw_cache_header` writes three signed 64-bit words in little-endian order:
magic, version and provenance. The payload starts at byte 24. The constants
preserve the existing on-disk values; introducing the registry does not change
cache bytes.

`ar_cache_header` consumes the same three words. Wrong magic, wrong version,
wrong provenance and every truncated header set `ArBuf.ok` to false and return
false. Subsequent reads stay failed, so a caller cannot accept a partial
payload after a header error. Artifact owners still validate their own payload
lengths, entry checks and semantic provenance.

AST and IR values decoded from an artifact are owned by their cache or module.
The formats contain no native pointers or process-local numeric symbol/type
IDs. Replaying lowered IR re-interns names into the destination module.
Writers use deterministic vector order; import and IR writers use a temporary
file and rename where their existing format provides atomic replacement.

## Verification

`tests/tooling/mm_cache_schema_unit.fd` checks exact bytes, payload position,
all truncation lengths, wrong magic/version/provenance, repeated writes and
concurrent readers. `tests/tooling/mm-cache-schema-check.sh` runs that unit on
the interpreter and native backends, under leak instrumentation, and checks
stdlib/import cold-warm-off C parity and malformed-header source fallback.
The format-specific cache gates remain responsible for entry-level corruption
and backend behavior.

## Remaining work

This shared header is a schema and ownership boundary, not lazy artifact
loading. Whole AST/IR vectors are still materialized, and large cache
rewrites still retain old and new generations. Lazy per-module/per-function
loading, bounded artifact memory and cross-artifact canonical tables remain
open. Consequently MM52–MM56 are not marked complete from header sharing
alone.

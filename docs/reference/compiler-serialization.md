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

## Bounded cache replay

`ArBuf` has an exclusive `end` as well as a cursor. `arbuf_new` covers a whole
vector; `arbuf_bounded` shares a checked half-open range without copying its
payload. Every primitive reader stops at that limit, and `arbuf_done` requires
exact consumption so neither a short read nor an unrecognized suffix is
accepted. Invalid offsets, lengths and overflowing ranges return a poisoned
reader.

The lowered-IR hot path uses `irc_lookup_reader`: a file hit shares `g_irc_buf`,
and a server-memory hit shares its owned entry vector. Nested spawned/main
function records use the same bounded-view mechanism instead of materializing
another payload vector. Decoding still constructs the retained `IrFunction`;
the saving is the redundant serialized-byte copy, not lazy IR objects. A bad
record falls back to ordinary source lowering. `FID_IRCACHE_BORROW=0` selects
the former copying reader for representation-only A/B measurements without
changing artifact format, keys, hit accounting or output.

A cache hit must also reproduce lowering's module-level side effects. Lowered-IR
schema version 5 records the ordered string constants each fresh function lower
actually added, between its ownership types and spawned helpers. `irc_replay`
interns exactly that list. It does not infer interning from `ConstStr`
instructions: synthetic spawn/task names are instructions but are not interned
by fresh lowering, and interning them on replay can root an unreachable worker
and its globals. The `mm_incremental_spawn.fd` sections of
`mm-incremental-check.sh` require real lowered-cache hits and
cold/warm/repeat/off optimized-IR identity, plus real lowered and optimizer hits
with byte-identical C when both cache families are enabled together.

`Lowerer_make_fn_env` creates a four-word zeroed `__fnenv_*` global for a
capture-less function value. `irc_reintern` recreates that declaration when a
replayed `GlobalAddr` names one not already in the module. The
`test_fn_value_static_env.fd` section of `mm-incremental-check.sh` requires real
lowered-cache hits, cold/warm/off C identity, all three environment declarations,
a successful warm-C compile and the expected program output.

The C bootstrap always lowers stage 1 with `FID_IRCACHE`, `FID_IROCACHE` and
`FID_MECACHE` unset: a pinned stage 0 can predate replay side-effect fixes and
must not poison the initial C from an old warm artifact. Stages 2 and 3 use the
caches requested by the caller. This guard does not replace the same-compiler
cold/warm replay check.

The optimizer memo applies the same contract in `imc_take`. File entries decode
through an exact bounded view instead of a whole-artifact cursor, and fresh
owned entries now remain replayable after a large streaming cache write. Its
loader checks payload-plus-checksum ranges without overflowing `off + len`.
Both forms still construct the retained `IrFunction`; neither is lazy IR-object
loading.

`mm_cache_schema_unit.fd` checks exact bounded reads, adjacent-byte isolation,
short words and invalid/overflowing ranges. `mm_incremental_unit.fd` checks
file-backed and owned lookup readers, misses, name collisions, hit accounting
and overreads. It also checks exact optimizer-memo replay from both bounded
file slices and fresh owned entries. `mm-incremental-check.sh` compares borrowed
and copying replay on all applicable execution paths and requires warm hits,
deterministic cache
bytes and byte-identical C. `scripts/mm-ab-baseline.py --only serialization`
measures warm replay at hello, generated-100k and compiler scales after a cold
cache warmup; its report requires actual hits and cold/warm byte parity.

## Verification

`tests/tooling/mm_cache_schema_unit.fd` checks exact bytes, payload position,
all truncation lengths, wrong magic/version/provenance, repeated writes and
concurrent readers. `tests/tooling/mm-cache-schema-check.sh` runs that unit on
the interpreter and native backends, under leak instrumentation, and checks
stdlib/import cold-warm-off C parity and malformed-header source fallback.
The format-specific cache gates remain responsible for entry-level corruption
and backend behavior.

## Remaining work

The shared header is a schema and ownership boundary. Lowered-IR and optimizer
memo replay now borrow bounded entry views, and fresh optimizer entries remain
reusable in memory. Whole AST/IR values are still materialized when retained,
stdlib/import artifacts still decode whole programs, the mid-end delta memo
retains its own format, and large cache rewrites still retain old and new
generations. Lazy per-module AST loading, bounded artifact memory for the
remaining boundaries and cross-artifact canonical tables remain open. The reader
unit and integrated incremental gate cover the interpreter, C and applicable
native backends, including warm hits, leak instrumentation and corruption
fallback. Three-scale mechanism-attributed memory evidence remains open; the
self-host dispositions and their exact build evidence live in
[the maturity roadmap](../roadmap/mature-roadmap.md).

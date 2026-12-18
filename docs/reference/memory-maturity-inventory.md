# Memory-maturity inventory: MM81, MM51, MM61, MM31, MM71, MM41 and MM91

Baseline written Dec 5, 2026. This is an inventory of what exists, what owns
it, what it costs and where memory is still spent. It is not proof that the
mechanisms themselves are mature: those are the design, prototype and
integration steps that follow each inventory (MM32+, MM52+, MM62+, MM72+,
MM82+, MM42+ and MM92+).

Method: source inspection of `compiler/*.fd`, the existing inventory scripts
in `tests/tooling/`, `bench/compile-mem-baseline.txt`, and small probes with
`release/stage0/fid.exe` (`build: exe:4bd18eb65639505d`). Sizes are decimal
bytes. The probes are smoke-scale (`tests/bootstrap/hello.fd`), not a claim
about compiler-sized inputs; the compiler-sized memory figures come from the
checked-in compile-memory baseline. A second dynamic pass the same day
(`scripts/mm-baseline.py`, same binary) measured cold/warm/no-op/one-line-edit
runs of a generated uniform 100,000-line program plus cold/warm `check` and
`dump-c` of `compiler/main.fd`; its memory figures are Windows peak commit
charge, not RSS.

## Measurement baseline

| Measurement | Result | Meaning |
|---|---:|---|
| hello `dump-c`, normal pruning | 680,297 bytes / 24,636 lines | generated C with the live-only path |
| hello `dump-c`, `FID_C_PRUNE=0` | 1,594,452 bytes / 58,579 lines | whole-program C fallback |
| reduction attributed to C pruning on hello | 914,155 bytes (57.3%) | shallow smoke measurement only |
| dropped functions reported by `FID_C_PRUNE_DIAG=1` | 309 | dead on hello after lowering/reachability |
| handwritten C runtime inventory | 575 functions, 155 variables, about 292,871 bytes of C text | static approximation from `om41-runtime-inventory.py` |
| always-written runtime text | 173,206 bytes | 67,512 minimal core + 105,694 other services |
| hello lowered-IR cache (`FID_IRCACHE`) | 3,891,648 bytes, 478 entries | second identical run: 478 hits |
| hello machine function cache | 925,467 bytes | `<output>.fides-fncache`, x86_64-linux emit |
| hello iropt memo cache | 3,154,191 bytes | `<output>.fides-irocache`, x86_64-linux emit |
| hello x86_64-linux executable | 418,368 bytes | native output used for the two cache files above |

Compiler-memory baseline (`bench/compile-mem-baseline.txt`, peak commit MB):

| Item | MB |
|---|---:|
| `check compiler/main.fd` | 1,150 |
| `dump-c compiler/main.fd` | 3,220 |
| `emit compiler/main.fd` | 4,190 |
| `check` generated 100k lines | 556 |
| `dump-c` generated 100k lines | 755 |
| `emit` generated 100k lines | 1,723 |
| `check` generated 1M lines | 2,915 |
| `dump-c` generated 1M lines | 4,451 |

The cache-artifact numbers are disk payload sizes, not peak compiler memory.
They still matter for memory maturity because every artifact is currently
materialized as whole vectors/records in the compiler before reuse or reuse
decisions.

Dynamic cache and incremental measurements (`scripts/mm-baseline.py`, Dec 5;
peak figures are Windows peak commit charge in MiB; the generated input is a
uniform 100,000-line program of 1,897,159 bytes, cache-friendly and not
compiler-shaped):

| Measurement | Result | Meaning |
|---|---:|---|
| `check compiler/main.fd`, cold import cache | 50.6 s wall, 1,552 MiB peak; imports 1,859 ms | 0 hits, 83 parsed, 77 saved |
| `check compiler/main.fd`, warm import cache | 49.5 s wall, 1,404 MiB peak; imports 547 ms | 77 hits, 6 parsed; typecheck (~10.5 s) and later stages dominate, so total time barely moves |
| `dump-c compiler/main.fd` with `FID_IRCACHE` | 86.5 s wall, 13,251 MiB peak | opt-in serialization probe: writes 348,530,012 bytes / 10,640 entries; compare plain `dump-c` at 3,220 MB above — whole-artifact materialization is the largest measured memory cost of any cache boundary |
| generated 100k emit, cold | 27.1 s wall, 3,256 MiB peak | iropt is 21.4 s of it |
| generated 100k emit, warm | 20.5 s wall, 2,971 MiB peak (0.75x cold) | pe_fncache 1,090 hits / 0 misses cuts native code 2,533 → 544 ms |
| generated 100k emit, one-line edit | 16.5 s wall (0.61x cold) | pe_fncache re-emits only `main` (1 miss); front end and lowering still run in full |
| generated 100k emit, no-op | 0.42 s (0.016x cold) | whole-output stamp hit; the floor is compiler startup, not compilation |
| hello emit, cold vs warm | 874 vs 926 ms | warm is slower: 1,161 lowered-IR hits but the iropt memo still misses 124 and the function cache 237 — a key-stability interaction across the three caches |
| iropt memo, identical warm and edit runs | 839 hits / 137 misses both times | the misses are not change-driven: about 137 of 976 functions have unstable memo keys or content across identical builds and re-run every time |

## MM81 — generated-C reduction inventory

| Aspect | What exists now | Ownership and lifetime | Current cost / evidence | Main remaining cost or risk |
|---|---|---|---|---|
| live-only emission | `codegen_c.fd` computes `cg_live_graph` from `main`, exports, runtime roots, callbacks, live global initializers, calls, function references, strings after lookup-by-name is live, and dyn-call targets. `cg_is_live` then filters definitions, prototypes, strings, globals, externs, structs and the `__p_fns` table. | `g_cg_live`, `g_cg_live_globals`, `g_cg_live_externs`, `g_cg_live_structs`, dyn-type state and diagnostics are process-global, mutable and reset per compilation (`OM112` state restoration). The `IrModule` is borrowed read-only while the graph is built. | Hello C falls from 1,594,452 to 680,297 bytes in the smoke probe; 309 functions are dropped. | The graph is conservative around runtime roots, dynamic dispatch and lookup-by-name. Graph construction still scans the whole lowered module, so output reduction does not by itself bound compile memory. |
| runtime fragments | `cg_compute_bare_prims` computes feature booleans (`g_c_ml`, `g_c_net`, `g_c_json`, `g_c_threads`, and the other service gates) from live instructions; `emit_runtime_impl` writes fragments under those gates. `--size` drops profiling-only pieces when legal. | Generator globals are reset per output. The runtime text itself is generated fresh into the output builder on every `dump-c`/`ccompile`; there is no reusable serialized runtime fragment boundary. | Static inventory: about 292,871 bytes of handwritten runtime text. 173,206 bytes are still always written, of which 105,694 bytes are outside the minimal core closure. | The largest always-written service is concurrency (about 57,879 bytes), followed by file, allocation observability and profiling. Feature gates are heuristic and must remain conservative for FFI, callbacks and inline assembly. |
| pooled literals | `emit_string_consts` scans only live functions, deduplicates `ConstStr` through `string_const_index`, emits one headered static object per distinct string, and deduplicates function-name strings. Panic file names are stored once with a small integer index (`OM74`). | The pool is owned by the `CCodeGen` instance and dies with it. Generated literals are static data in the output program. | This is already a real pooling mechanism, not just a proposal; it also avoids relying on C-compiler literal merging. | The scan is repeated for every unit/build. The metadata tables (`__p_fns`, line spans, file indexes) still scale with live functions and can pin function bodies by address. |
| dead globals | Live globals are computed after function reachability. Literal-only unread globals are prunable; non-literal initializers stay because they may observe effects. `OM106` additionally removes write-only scalar globals under strict exclusions. | `g_cg_live_globals` and `g_cg_wo_globals` are compilation-global HashMaps. Initializer expressions remain owned by the IR module even when their global is omitted. | Covered by `om-c-prune-modes-check.sh` fixtures for dead initializers, `FID_C_INIT_ROOTS=all`, write-only globals and observable/panicking initializers. | Correctness depends on conservative treatment of inline assembly, persistence, address use and initialization order. No precise ownership/copy-cost attribution exists yet. |
| metadata gates | `__p_fns` is filtered through `cg_is_live`; file names are deduplicated and indexed; line rows can be disabled; the profiling anchor is omitted in a legal `--size` build but otherwise retained for attach-by-pid. | Metadata is emitted after function bodies and owned by the output text. Generator decisions are compilation-global. | `om-c-prune-modes-check.sh` checks the size mode, profiling-anchor behavior and file-name deduplication. | Metadata is small on hello but significant at compiler scale; registration tables also interfere with linker dead stripping because they take addresses. |
| unit packing | `ccompile --inc` lowers into per-module `IrUnit`s, writes `//@FN` unit marks, scopes prototypes/layouts/literals, caches objects in `.fidcache`, moves or copies generic instances toward callers, and keeps core type dispatches plus ownership helpers in main's unit. | Unit objects are build artifacts keyed by unit input and flags. In-memory ownership is per unit during generation; the seeded store is read-only. | Documented in `incremental.md`; checked by the `inc-*` tooling gates. | Main's unit still carries shared tables and helpers. Static copies of generic instances can trade compile memory/object reuse for duplicated output bytes. Shared prelude/prototype changes can invalidate many units. |

### MM81 ownership summary

The generated-C reduction machinery owns little long-lived state. Its cost is
mostly transient: the full lowered module, the reachability HashMaps, the
output builder and the per-unit object cache inputs. The important memory
fact is that reducing emitted C is not the same as reducing compile memory:
the whole IR and the whole generated text still exist before pruning and
splitting. The first useful reduction target is the always-written runtime
closure (about 105,694 bytes outside the minimal core in the static
inventory), followed by metadata/registration tables and duplicate generic
instances in incremental units.

## MM51 — serialization-boundary inventory

| Boundary / artifact | Format and key | Ownership and lifetime | Schema safety / provenance | Current cost and gap |
|---|---|---|---|---|
| stdlib AST artifact (`fid-ast-<hash>.bin`) | `AwBuf` bytes: magic `4473414` (`FIDA`), format version 5 in `astcache_save`, library hash, `same` flag, core Program, optionally merged Program, then library file pairs. Key folds core text, each runtime file name/text and edition. | A hit deserializes a complete `Program` into process-global stdlib memo state (`g_stdlib_cache`, merged memo). `fid serve` can keep that Program alive across requests. | Truncation/desync sets `ArBuf.ok` false. Wrong magic/version/hash misses. `comptime splice` sources are excluded. Unlike the import cache, the save path writes the final file directly rather than through the temporary-file rename. | Avoids lexing/parsing but not the memory of a full AST. Both core and merged forms may coexist in memory in the server. No lazy per-module or per-item loading. |
| imported-module AST cache (`fid-imp-<hash>.bin`) | magic `4473417`, version 1, content/word key, path, import names, qualified calls, serialized `Program`. Key includes module text plus words that are struct/enum/import names. | One-shot builds only; a hit returns a whole owned `Program`. Disabled after a cache inconsistency and off in server/module-cache modes. | Writes are atomic in practice: temporary file then rename (Windows replace fallback). Wrong magic/version/key/path or truncation misses. | Whole-module granularity. A one-line edit invalidates the module. Parser state must be replayed separately (`imp_replay_names`, qualified calls) — a fragile provenance boundary. |
| lowered per-function IR cache (`FID_IRCACHE`, or server memory) | magic `5062211`, version 4, salt, then entries `{key,name,bytes,check}`. Each entry is a serialized `IrFunction` plus spawned functions and ownership types. Key is a hash of the source-level `Func`; salt folds program signatures, layouts/globals/externs, compiler identity and environment. | Entries are whole byte vectors in memory (`g_irc_old`, `g_irc_new`, optionally `g_irc_mem_recs`). Hits re-record into the new generation; unused old entries are dropped when the file is rewritten. | Every entry carries a check word; loading stops at corruption. Salt mismatch rejects the file. Replay re-interns names into the live module. | Hello payload: 3,891,648 bytes for 478 entries. Function-granular lowering reuse exists, but the cache is kept as whole vectors and rewritten as a generation — no mmap or lazy decode. Line provenance in keys means edits can invalidate unrelated later functions. |
| mid-end memo cache (`FID_MECACHE`) | magic `MEC` (`0x3143454D`), version 1, compiler-identity salt, bounded to 20,000 entries. Entries hold rewrite/egraph results with check words. | In-memory old/new generations plus used-set; rewritten after the pass. | Salted by `inc_compiler_hash`; malformed entries stop loading. | Reduces pass recomputation but is another serialized representation of IR fragments. A memo cache, not a canonical IR storage boundary. |
| iropt memo cache (`FID_IROCACHE`) | magic `IMC` (`0x31434D49`), version 2, compiler-identity salt; per-function pass results. Output-adjacent default file in native builds; `FID_IROCACHE_VERIFY=1` reruns passes and compares. | Old/new generations in memory; hit bytes decoded/replayed as needed. | Version, salt and entry checks; optional verify-mode mismatch detection. | Hello native emit wrote 3,154,191 bytes. A large second serialization of per-function IR beside the lowered-IR cache and the native function cache. |
| build stamps (`.fides-stamp`) and dependency records | text format `fides-stamp-fd 2`: build key, output/C hashes, input file hashes and absent-path records. | Small, output-adjacent, rewritten per build. Dependency records are process-global while a build runs. | Compiler identity, command line and selected environment in the key. Missing files are provenance too, so creating a previously missing import invalidates correctly. | Whole-output granularity. Avoids repeated work but does not lower memory on a changed input. |

### MM51 measurement baseline

- On hello the three IR-adjacent artifacts are 3.9 MB (lowered IR, 478
  entries), 3.2 MB (iropt memo) and 0.9 MB (machine function cache) beside a
  418 KB executable — serialization outweighs the output by an order of
  magnitude even at smoke scale.
- At compiler scale the lowered-IR artifact is 348,530,012 bytes for 10,640
  entries, about 32.8 KB per function (hello averages 8.1 KB — the
  per-function payload grows with program type complexity, not just with the
  function). Writing it during a `dump-c` of `compiler/main.fd` raised peak
  commit to 13,251 MiB against the plain-`dump-c` baseline of 3,220 MB:
  whole-vector artifact materialization is the single largest measured memory
  cost of any serialization boundary.
- On the generated 100,000-line input the iropt memo alone is 64,039,902
  bytes versus 3,747,310 bytes for the machine function cache of the same
  build.
- The import cache is the cheap boundary: 77 artifacts, 18.63 MiB for the
  compiler's own imports, cutting the import phase 1,859 → 547 ms on a warm
  `check` — but the total `check` time barely moves because typecheck and
  later stages dominate.

### MM51 ownership summary

Serialization exists, but it is not yet a memory-frugal boundary. Every format
is versioned and most are hash/check protected, yet artifacts are decoded into
whole owned AST/IR values or retained as whole byte vectors. There is no lazy
loading, no shared canonical string/type table across artifacts, and no single
schema/version registry. The main memory risk is duplication across the AST
artifact, lowered-IR cache, mid-end memo, iropt memo and native function cache.

## MM61 — incremental function-level compilation inventory

| Layer | What is reused now | Key / dependency precision | Ownership and parallelism | What is still whole-program or costly |
|---|---|---|---|---|
| source and imports | File bytes, tokens and parsed modules are memoized in process. Imported modules can be reused from the on-disk AST cache. `fid serve` keeps module parses in memory. | File content hash/text equality; import key includes selected word identities and compiler identity. | Parallel prefetch lexing/parsing exists for imports, but cache ownership is process-local and mutable. | Whole modules, not functions. Parser side effects and qualified-name provenance must be replayed explicitly. |
| checking | CB2 in `fid serve` skips unchanged function bodies using item token hashes and a dependency pool. | Function/method item keys (`fn:f`, `impl:T:m`, `trait:T:m`) plus names mentioned; changes propagate to a fixpoint. | Server-process memory. Whole-program passes still run on every request. | Effects, lock ordering, race/escape/secrecy summaries and other global passes remain whole-program. Incremental checking, not incremental compilation by itself. |
| lowering | `FID_IRCACHE` reuses serialized lowered `IrFunction`s. | Per-function source key plus program-wide salt. Cache hit re-interns names into the current module. | In-memory vector generations; server can keep records without a file. No designed parallel cache use. | The salt is necessarily broad (layouts, globals, externs, signatures are program-wide). Replay materializes complete functions and spawned copies before later passes. |
| optimization | `FID_MECACHE` memoizes rewrite/egraph work; `FID_IROCACHE` memoizes per-function iropt results. | Compiler identity, function/pass keys; iropt has a verify mode. | Separate old/new generations and files. | Multiple optimization artifacts duplicate related IR. Cross-function IPO and pass ordering limit independence. |
| native backend | `FID_FNCACHE` reuses emitted function bytes before fixups; dependencies include callee clobber/effect/layout facts. `fid serve` can hold it in memory. | Per-function key plus configuration/module salts; dependent facts validated before replay. | Bytes are replayed at a new layout. Parallel emission is restricted with the function cache in parts of `nat_ir.fd`. | A hit still participates in whole-image layout/fixup resolution. RISC-V and object/universal/parallel modes often need fresh layouts. |
| relinking | `fid serve --relink` reuses a kept layout: unchanged functions stay at addresses, changed ones reuse slots when possible, only fixups are redone. | Kept-layout identity includes cache path/salts, architecture, object format and code before functions. | Server-only memory ownership. Falls back to fresh layout when unsafe. | Not byte-identical to a fresh layout after edits (behavior is checked); fresh layout required in several modes. |
| C compilation | `ccompile --inc` reuses per-unit objects; a seeded store provides read-only shared objects. | Unit input bytes/layouts plus build flags and environment; seeded/local/remote CAS lookup. | Unit builds can be independent; cache artifacts are output/store owned. | Function-level changes amplify to module-unit granularity. Main's unit carries shared tables/helpers and changes often. |
| whole-output stamps | `.fides-stamp` can skip a build or C compilation entirely when inputs and output bytes are unchanged. | Compiler identity, arguments, environment, file hashes and absent-path records. | Small output-adjacent text file. | Coarse-grained; no memory reduction on a changed input. |

### MM61 measurement baseline

Dynamic pass on the generated 100,000-line input (uniform and cache-friendly):

- Warm identical rebuild: 0.75x cold wall time (20.5 s vs 27.1 s). The
  machine function cache absorbs native code generation almost entirely
  (1,090 hits / 0 misses; 2,533 → 544 ms) while the front end, lowering and
  most of iropt still run end to end.
- One-line edit: 0.61x cold wall time. The function cache re-emits only
  `main` (1 miss), but the iropt memo shows the same 839 hits / 137 misses as
  the identical warm run — the misses are a fixed unstable-key set, not
  change-driven reuse, so memoized functions are re-optimized on every build
  whether or not anything changed.
- No-op rebuild: 0.42 s through the whole-output stamp.
- On hello the warm emit is slower than cold (926 vs 874 ms): the lowered-IR
  cache hits fully but the iropt memo misses 124 functions and the machine
  cache 237, so a warm run pays serialization/replay costs and still
  recomputes. Cache composition, not any single cache, decides whether
  incremental compilation is a win.
- `serve-fncache-check.sh` currently fails on this tree: the first
  serve-built image matches one-shot `emit`, but the memory-cache second
  image differs from byte 41 — in-memory function-cache reuse is not
  byte-stable today.

### MM61 ownership summary

The compiler already has function-level pieces, but they are not one coherent
incremental compilation system. The accurate statement is narrower: checking
has function-body reuse inside `fid serve`; lowering has per-function cached
artifacts; optimization has per-function memos; native emission has
per-function machine-code artifacts; C compilation has per-module-unit object
artifacts. The whole-program layers that remain are program-wide salts and
semantic summaries, IR ownership, optimization order, image layout, and cache
generation management. Parallel cache use is partial and conservative rather
than a designed invariant.

## MM31 — compact numeric IR IDs inventory

| Aspect | What exists now | Ownership and lifetime | Current cost / evidence | Main remaining cost or risk |
|---|---|---|---|---|
| values | Numeric per-function ids from a dense `next_value` counter, never reused or compacted within a function. Every value owns a `ValueMeta` (7 fields: `IrType` tree, region, `EffectSet`, source line, sandbox/linear/borrow flags) in `value_metas`. | Per `IrFunction`; metas live as long as the function. Entries are (id, meta) pairs: dense fast path when `value_metas[id].id == id`, linear-scan fallback otherwise (4 scan sites in `ir.fd`). | The type tree is copied into every value's meta rather than interned: struct/generic types carry heap strings per value. EffectSet is carried per value whether or not effects are interesting. | No compression of uninteresting metas; no id reuse after DCE; pass transforms that append metas out of order silently reintroduce linear scans. |
| instructions | `Vec<ValueIdInst>` pairs plus `inst_at` (value id -> position+1, O(1) lookup; parameters have ids but no instruction). `find_inst` binary-searches the id-ordered vector (CS4). | Per function. The same id is stored up to four times: in the pair, in `inst_at`, in the block's instruction list, in the meta entry. | CN39/AGENTS trap 14: lookup through `inst_at`/`fn_index`/`str_index` is mandated because scans used to dominate. | Instructions are copy-on-read in this language: `insts.get(i)` copies the instruction enum; passes that rewrite in place must use the CS4 empty-slot dance, and audit relies on discipline, not types. |
| blocks | Numeric ids in creation order, `blocks` a Vec indexed by position; block params are (id, type) pairs. | Per function. | Cheap. | `current_block_idx` is a position, not an id — reorder/delete passes must keep the two views straight by hand. |
| functions | Identity is the name string everywhere: `Inst::Call` carries the callee's name in every call instruction; `fn_index` is a lazy HashMap name -> position+1. | Module-level; index filled on demand and invalidated with `HashMap_clear` when `module.functions` is replaced (trap 14). | A call instruction is one enum node plus a heap string reference per call site rather than a numeric function id. | Function references, dyn calls and callbacks all key off the same strings; renaming/folding passes (icf) must rewrite every call site textually. No numeric function-id space exists across the module. |
| types | `IrType`: 18 variants; `Struct(name)` and `Generic(name, args)` carry strings and nested trees. No type table, no interning, no numeric type ids. | Type trees are owned per use site: per value meta, per param, per global. | Structurally the largest stringly typed duplication path: the same `Vec<str>`-shaped type is re-materialized at every value that holds it. | Layout-compatible types are deliberately distinct at this layer (MM71 depends on that); any future type-id interning must preserve the distinction or record it alongside. |
| symbols | String constants are interned module-wide (`string_constants` + `str_index` HashMap). Function, type, global and local names are not interned in one table. | `str_index` lives with the module; names elsewhere are ordinary heap strings shared by rc. | 13 of 43 `Inst` variants carry string payloads (`Call`, `ConstFnRef`, `GlobalAddr`, `DynCall`, `Asm`, `Panic`, region/persist ops). | The same callee name string is repeated at every call site. Interning exists only for data strings, not for the symbol namespace the compiler itself manipulates. |
| sparse metadata | `locals`/`dbg_locals` bind names to value ids with a backward linear scan (shadowing); `secret_values`, `zeroize_locals`, `persist_vars`, `drop_locals` are per-function name/id lists. Effects are per-function (`function_effects` + lazy `effects_index`) and per-value in meta. | Per function, duplicated for debug (`dbg_locals` keeps every binding past scope end, DB4). | Small per function, but the scans are hot during lowering; DB4 doubles binding storage for debuggability whether or not debugging is on. | Metadata that only a few values carry (linearity, secrecy, borrow kind) is stored densely in every meta instead of sparsely — the inverse of what the memory-optimal layout would do. |

### MM31 measurement baseline

- Serialized lowered IR averages about 8.1 KB per function on hello
  (`FID_IRCACHE`: 3,891,648 bytes / 478 entries) — most of it type trees,
  names and metas, since the instruction payloads themselves are small enums.
- At compiler scale the same artifact averages about 32.8 KB per function
  (348,530,012 bytes / 10,640 entries in a `dump-c` of `compiler/main.fd`),
  four times the hello average — the per-function payload grows with program
  type complexity, not just with the function. Writing that artifact raised
  the build's peak commit to 13,251 MiB, so the duplicated type/name/meta
  representation is the largest measured memory cost in the inventory.
- CN39 measured what whole-program IR ownership costs at scale: `emit` peak
  commit 4,190 MB on `compiler/main.fd`; the 1M-line emit is unmeasurable on
  this machine (about 14 GB extrapolated), held by "the lowered IR of the
  whole program through iropt and pe_ir, and the checked AST".
- CN39 also measured the cost of fat per-value representations indirectly:
  ICF's serialized bodies (one i64 per byte in a `Vec<i64>`) were 0.9 GB of a
  25k-line program's 1.6 GB peak before the re-serialize-on-compare fix.

### MM31 ownership summary

The IR already has numeric ids where they matter for lookup speed (values,
blocks, inst_at) but not where they matter for memory: type trees, symbol
names and metas are duplicated per use site, and function identity is a string
at every call site. The dense-by-default `ValueMeta` inverts the sparsity
structure of the data — most values need only a type, yet every value carries
effects, regions, borrow flags and line info. The inventory's central finding
for MM32: the winning representation is interned types + numeric function ids
+ sparse side-tables for the rarely used meta fields, and all three are
absent today, while the id/index scaffolding needed to hang them off already
exists.

## MM71 — duplicate-instance coalescing inventory

| Aspect | What exists now | Ownership and lifetime | Current cost / evidence | Main remaining cost or risk |
|---|---|---|---|---|
| layout compatibility | WP19 mono sharing: an instance is keyed by its type arguments as lowering sees them. A type alias without an impl of its own resolves to its target, so `f__Meters` and `f__i64` are one instance built once. Deliberately not shared: aliases with their own impls (method resolution differs), L8H-specialized type arguments, and distinct same-layout structs. | `g_mono_alias_at`/`g_mono_share_*` are process-global, reset per compilation from the program's alias table. | `FID_MONO_STATS=1` reports instance keys versus built instances; `FID_MONO_SHARE_OFF=1` restores spelled-type keys. On hello nothing shares (no aliases), so the mechanism is cold in the smoke probe. | Sharing is exact-type-after-alias-resolution only. Two structs with identical fields, or `i64` versus `u64` in a type whose body never depends on signedness, still produce full duplicate instances. No layout-equality analysis exists. |
| drops | No drop-aware coalescing analysis. Instances whose type arguments differ only in drop behavior (one needs a drop, the other does not) are full duplicates today; conversely nothing proves a merge is safe when one side must drop and the other must not. | Drop ownership is lowered per instance (LOWER_RC), inside each copied body. | The OM200 audit explicitly declines legality decisions: "type provenance and address-use rules still decide whether a duplicate may share one symbol". | This is the correctness crux of MM72+: a coalesced instance must have one unambiguous drop/ownership behavior. Today there is no analysis that even enumerates where drop behavior differs between instances. |
| provenance | `iro_fold_identical` (icf, WP19) folds byte-identical lowered IR by redirecting direct `Inst::Call` sites to the first copy. Candidate exclusions encode provenance conservatively: no main/builtins, no runtime prefixes (`p_`, `pe_`, `nat_`, `Vec_`, `HashMap_`, `__`), no `_len`/`_length` or pe-runtime alias targets, no C callbacks, interrupt or kernel functions, no non-first entries of a name. | Runs once in iropt after inline2, before dead-function elimination; folded copies become unreachable and deadf removes them. Redirect table is transient. | icf is TV-verified per run (`tv_mod_before`/`tv_mod_after`: a failed validation cancels the fold). Only `Inst::Call` is redirected — a `ConstFnRef` or callback that took the copy's address keeps it alive, preserving function-identity semantics but capping savings. | The most-duplicated class is excluded: `Vec_`/`HashMap_` instances (the highest-volume generics) are never icf candidates because of their runtime-alias role. Whether that exclusion is still necessary is unexamined. |
| cross-module identity | None. Instances are keyed and folded within one compilation. Under `ccompile --inc`, generic instances are moved or copied toward callers per unit, so the same instance can exist as a static copy in several object files; the seeded object store dedups artifacts by content hash but the duplicates are still emitted and compiled. | Unit copies are per-unit statics; the CAS object store owns the dedup of bytes, not the linker-visible symbols. | Documented in `incremental.md`; no measurement exists of how many bytes the copies cost across a multi-unit build. | Cross-unit instance duplication is invisible to single-C audits (om200 reads one C file). No cross-module instance identity or COMDAT-style folding exists in the native backends either. |
| cache invalidation | Mono sharing is upstream of lowering, so its decisions are baked into `FID_IRCACHE` entries — consistent because the cache salt covers program-wide type/layout facts. icf runs after lowering per build and is not cached: it re-serializes and re-compares candidates on every build. | icf's serialized candidate bytes are transient per build (Vec<i64>, one i64 per byte). | CN39: keeping every candidate's bytes was 0.9 GB of a 25k-line program's 1.6 GB peak; the fix re-serializes on compare instead, trading memory for time. | Sharing/folding outcomes are not stable artifacts: a change in an unrelated alias table can change instance keys program-wide, invalidating lowered-IR cache entries wholesale through the salt. |

### MM71 measurement baseline

Exact-shape duplicate audit (`om200-instance-coalesce-audit.py`, fresh
`release/stage0/fid.exe` output):

| Input | C functions | Duplicate groups / instances | Composition |
|---|---:|---:|---|
| hello | 772 | 5 / 10 | all 1-line handwritten runtime wrappers (`p_print`/`p_print_int`, `p_alloc`/`__p_malloc_uninit`, clock pair, context pair, ata pair) |
| om2_medium | 800 | 5 / 10 | same runtime groups |
| om2_vec / om2_hashmap | (same shape) | 5 / 10 | same runtime groups |
| build/om119/control.c (Dec 4) | 1,022 | 6 / 12 | same runtime groups + one user-code coincidence (`p_is_ws_c`/`_jh_blank`) |

The central measurement finding: **the exact-shape audit finds zero
monomorphized-instance duplicates on every probe**. Exact-shape duplication
modulo the function's own name barely exists, because real instances differ
in callee names, type constants and sizes. The duplication the goal cares
about is near-duplicate (same shape modulo callees/constants) or cross-unit
exact duplication under `--inc`, neither of which the current audit measures.
Native-backend evidence at iropt level on hello: deadf removed 15 dead
functions and 5 dead globals after icf; no icf folds were reported (nothing
byte-identical survived inlining).

### MM71 ownership summary

Coalescing exists at two layers already — alias-resolved instance keys in
mono (exact-type only) and byte-identical IR folding in icf (exact-body only,
with the biggest generic class excluded). What does not exist anywhere:
layout-compatibility analysis, drop-behavior analysis, near-duplicate
detection, cross-module instance identity, and stable cached coalescing
decisions. The measurement baseline shows the current exact-shape audit
cannot even see the target problem; MM72 must first build a shape analysis
that normalizes callee names and type constants, then attach legality rules
for drops, provenance and address identity before any merging is designed.

## MM41 — update-in-place passes inventory

Dec 18 source inventory of how the mid-end edits IR: which passes write a
function in place, which copy it first, where copies are made for validation
and caching, and what is measured. No new probes: the scale figures are the
Dec 5 baseline above and the documents cited. Line numbers are those of HEAD
f1e959b8.

| Aspect | What exists now | Ownership and lifetime | Current cost / evidence | Main remaining cost or risk |
|---|---|---|---|---|
| per-function pipeline | `iropt_native` copies the entry out of `module.functions` (`var f: IrFunction = entry.func`, iropt.fd:873), runs the per-function passes on the copy and writes it back when one changed (`entry.func = f; module.functions.set`, iropt.fd:1129 to 1131). Timed through `iro_time` (iropt.fd:1553): fold, simplify, branchfold, branchfacts, sccp, promote, dse, dalloca, dce, tailcall, gvn, tagcse and iv, and the mid-end passes of iropt_me.fd (`IME_DEFAULT_ON`: loops, sra, loadhoist, forward, matchfacts, inline2, ssa, ssaexit, unroll, linear, placefwd, vecalias, version, inlineclo, lendref, licmguard, vecdata). `version` returns a whole new function value (iropt.fd:1088). | A `Vec` field of the copied function is a handle, so the copy shares its buffers until a pass replaces one; the write-back publishes the edited value. Instructions are copy-on-read in this language (`insts.get(i)` copies the enum, MM31). | Per-pass peak memory not measured. The pipeline is 21.4 s of a 27.1 s cold 100k `emit` (Dec 5, `scripts/mm-baseline.py`). | One function value in and out per function per sweep, and one enum copy per instruction read inside every pass: MM31's per-read cost, times the pass count. |
| module passes | closuredevirt, hofspec, dynspec, fielddevirt, vecsroa, inline, inline2, inlineclo, envtrim, ipcp, spec, gconst, icf and deadf edit `module.functions` entries in place, each after a `tv_mod_before` (iropt.fd:435 to 712, 1153, 1178). spec, hofspec and dynspec add cloned functions; no pass copies the whole module. | Clones are full `IrFunction` values that later passes walk like the originals; the module's own vectors are edited by index. | ME30 table (Nov 16, `docs/archive/perf/mid-end/README.md`): on one test program inline2 costs 21,182 against 1,801 iropt ms, on the other it multiplies the IR by 3.2; spec costs 5.5 s of iropt for no change in instructions; deadf and envtrim double iropt's time. | Module-wide state is invalidated by hand (AGENTS.md trap 14: `HashMap_clear(module.fn_index)` when `module.functions` is replaced). |
| e-graph and rules | `egraph_run(module: &mut IrModule)` (egraph.fd:3379) edits each function in place and writes it back (egraph.fd:3520); per function it seeds an e-graph (`eg_function`, egraph.fd:1447) and saturation rebuilds the classes in place (`eg_rebuild`, egraph.fd:472). Extraction rewrites an instruction into its cheaper equal form and adds none (egraph.fd:17 to 20). `rules_run` (rules.fd:797) rewrites an integer operation with a constant operand in place and turns a repeated pure call into a move. | The e-graph (nodes, union-find, hashes) is transient per function and dies with the pass; only rewritten instructions remain. Node and work ceilings exist (SP14: `FID_EGRAPH_MAX_NODES`, `FID_EGRAPH_MAX_WORK`). | Not measured: no memory figure for the transient e-graph beside the function. | A second structure sized like the function's instructions stands beside it while saturating; the ceilings bound it, a measurement does not. |
| SSA round trip | `ssa_round_trip` (compiler/ssa.fd:1949, called at iropt_me.fd:3612) builds SSA for one function from its slot form, optimizes it there and converts it back before any backend reads the IR; it runs inside `ime_function_passes` (iropt_me.fd:3552). | Frontier and renaming state is transient; the function is left in slot form again. | Not measured separately; it is inside the `midend` timing bucket. | The round trip materializes a second instruction population (values and phis) and undoes it. |
| validation copies | With `--validate` (`FID_VALIDATE`) every per-function pass first calls `tv_before`, which is `tv_snapshot` (tv.fd:196, 138): a copy of every Vec the pass edits in place (blocks, instructions, metas, locals). Every module pass calls `tv_mod_before` (tv.fd:4038), a copy of every function with globals and layouts; a rejected result restores the copy. Off by default: `tv_before` returns an empty function. | Snapshots live inside the pass frame and are dropped with it. | Not measured with validation on: no `FID_VALIDATE` A/B exists. | Validation roughly doubles the pipeline's live IR when on: the snapshot is a deep Vec clone, not a share. |
| verifier hooks | `FID_VERIFY=each` runs `ir_verify` before the pipeline and after every pass (`iro_verify_each`, `iro_verify_fn_each`, iropt.fd:323 and 331; irverify.fd:18), stopping at the first malformed boundary and naming its pass and the violated invariant (FC24, OM122). | Read-only over the module; diagnostics transient. | Not measured. | Linear per function, paid after every pass, whenever on. |
| shared analyses | One CFG, dominator tree and loop tree for iropt, iropt_me, egraph, rules and irverify (`IroCfg`, checks.fd:7612 and 7631): one CFG per function shape, handed back while no edit changed the key (`FID_IROPT_OFF=cfgcache` turns the cache off), forgotten on change (`iro_uses_forget`). | Cached per function shape inside the pipeline; no module-level copy. | Not measured. | Any edit that changes a block or an edge changes the key, and the CFG and every fact that depends on it are built again. |
| cached copies | `FID_MECACHE` memoizes the rules and e-graph results per function (ir_ser.fd:1667); `FID_IROCACHE` memoizes the per-function iropt results (ir_ser.fd:2909): a hit replays the recorded result or decodes a whole `IrFunction` into `entry.func` (iropt.fd:885 to 894). | Old and new byte-vector generations in memory; output-adjacent files. | The hello iropt memo is 3,154,191 bytes; the 100k build's is 64,039,902 bytes against 3,747,310 for its machine cache; 839 hits and 137 misses on identical warm and edit runs (all Dec 5, in the baseline above). | Serialized artifacts duplicate per-function IR beside the live module (MM51). |

### MM41 measurement baseline

- Dec 5 (`scripts/mm-baseline.py`, peak commit): generated 100k `emit`, cold,
  27.1 s wall and 3,256 MiB peak, iropt 21.4 s of it; iropt memo 839 hits and
  137 misses on identical runs, so a fixed unstable-key set is optimized
  again on every build whether or not anything changed.
- Dec 5: hello `emit` warm is slower than cold (926 against 874 ms) because
  the iropt memo still misses 124 functions and the function cache 237.
- Dec 5, the size of one function's serialized IR at each scale: about
  8.1 KB per function on hello (3,891,648 bytes, 478 entries) and about
  32.8 KB at compiler scale (348,530,012 bytes, 10,640 entries).
- Nov 16 (`docs/archive/perf/mid-end/README.md`, ME30): per-pass iropt ms
  with and without each module pass; inline2 21,182 against 1,801 ms on one
  test program, spec 5.5 s for no change, deadf and envtrim about double.
- CN39 (in the MM31 baseline): ICF's serialized bodies (one i64 per byte in
  a `Vec<i64>`) were 0.9 GB of a 25k-line program's 1.6 GB peak before the
  re-serialize-on-compare fix.
- Not measured anywhere: the validation snapshot's cost with validation on,
  the e-graph's transient memory, and a per-pass peak (every figure is
  whole-process commit).

### MM41 ownership summary

No mid-end pass owns long-lived state: the analyses share `IroCfg`, e-graphs
and SSA state die with the pass, and the module is never copied whole. The
copying sits at three boundaries: the function value taken out of
`module.functions` and written back around every sweep, the deep clones `tv`
makes when validating, and the serialized memo caches that decode whole
functions on a hit. Gaps handed to MM42 (the design of a compact canonical
representation with explicit ownership and lifetime rules): the get-and-set
boundary and the instruction copy on every read, the validation snapshot as
a deep clone, and the three unmeasured costs above, which MM47 measures.

## MM91 — precise reachability and ownership-copy reduction inventory

Dec 18 source inventory of what makes a function, a runtime helper or a
stdlib function live enough to be kept on each path, and where ownership
copies are removed today. No new probes. Line numbers are those of HEAD
f1e959b8; where the working tree of Dec 18 differs, the row says so.

| Aspect | What exists now | Ownership and lifetime | Current cost / evidence | Main remaining cost or risk |
|---|---|---|---|---|
| AST keep set | `reach_keep_set` (reach.fd:28) builds a table of the keys `fn:<name>` and `impl:<type>:<method>` to keep. Roots: `main`, every core function, every runtime function (the lowering, the backends and the C runtime call them by name), trait impl methods (dynamic dispatch), comptime functions, interrupt handlers and annotated functions. A kept body marks every name it mentions: calls, method names, identifiers (function values) and string literals (functions started by name). `g_lower_keep` (lower.fd:18) lets the lowering skip what is not kept. The C path builds the same table through `c_reach_keep_set` (compiler.fd:9276), set at compiler.fd:9179. Switches: `FID_LOWER_ALL=1` (reach.fd:29) and `FID_C_REACH=0` (compiler.fd:9176) lower every function; `FID_C_REGISTER_ALL=1` (compiler.fd:9279, OM31) lowers every function so a target named at run time still exists to be registered; `FID_REACH_SHARP=0` (reach.fd:64) keeps the whole runtime rooted; `FID_REACH_WHY=1` names the root of each kept function. `FID_REACH_CORE=sharp` was written Dec 18 in a working tree and is not in HEAD. | The table is built once per module and read by the lowering; dropped with the compile. | Not measured: the table's size and build time at compiler scale. | Every root is conservative: a dyn call keeps each implementor of its trait, a name in a string literal keeps its function. |
| C-path emission liveness | `cg_live_graph` (codegen_c.fd:7395) starts from `main`, exports, the runtime roots, callbacks, live global initializers, calls, function references, strings once a lookup by name is live, and dyn-call targets; `cg_is_live` (codegen_c.fd:6426) then filters definitions, prototypes, strings, globals, externs, structs and the `__p_fns` table. Roots: `cg_runtime_root` (codegen_c.fd:6253), names the generated C calls without an IR call. Two rules were narrowed: a string that names a function roots it only in a program that can look a function up by name (OM16; `FID_C_STR_ROOTS=all` is the old rule, codegen_c.fd:6267), and the map printing helpers wait for a live map (OM15; `FID_C_RT_ROOTS=all`, codegen_c.fd:6323). `FID_C_PRUNE=0` gives the whole-program C (codegen_c.fd:7353), `FID_C_PRUNE_DIAG=1` lists what was dropped (codegen_c.fd:7311). | Its state is process-global and reset per compilation (OM112); the module is read-only while the graph is built. | Dec 4 audit of hello: 175 functions keep 364,999 of 783,544 C bytes (46.6%); 15 of them are runtime roots (23,833 bytes). Dec 5: hello's C is 680,297 bytes against 1,594,452 with `FID_C_PRUNE=0`; 309 functions dropped. | The graph follows names, so one live helper keeps its whole chain: `HashMap_to_str` brings 107,414 bytes over 46 functions, `Vec_filled_typed` 83,458 over 36. The roots list is hand-maintained (OM45 lists what is left: 12 `p_thread_*`, 5 `p_task_*`, 6 `p_executor_*`). |
| runtime residue | Feature gates decide which helper families the C text gets at all: `g_c_bare_prims` (codegen_c.fd:7720), `g_c_net` (codegen_c.fd:7747), `g_c_proc`, `g_c_chan`, `g_c_sig` and `g_c_mmap`, and `g_c_file` and `g_c_env` since 95d1c397 (OM46), set by `cg_compute_bare_prims` from the live calls of the builtins each feature is made of. | Nothing is kept in memory; a gate only chooses which definitions are written. | OM47 (Dec 18): the 17 kernel and hardware stubs and the 8 volatile accessors are written only for a bare-metal program. OM44 (Dec 18, 1491e9ce): hello's C defines none of the `p_net_*` functions, `p_co_accept`, `__p_co_nonblock` (and `_once`) and the async IO helpers; what is left in every program is the scheduler's event loop (56 functions in hello). OM52: Linux builds compile with `-ffunction-sections -fdata-sections` and link with `-Wl,--gc-sections` (`FID_C_GC=0` restores the old flags). | Each family needs its own predicate on builtin names; a builtin reached only through a string defeats it. |
| IR-level dead code | `deadf` (`IrModule_dead_function_elimination`, wired at iropt.fd:1175) removes functions no call reaches after optimization. Its roots are `main`, the `p_*` and `__*` names, the pe and native runtime functions, `Vec_to_str`, `HashMap_to_str`, `vec_buf_alloc` and the syscall dispatchers (`ir_dfe_root`, ir.fd:3814), plus the functions the module's data names (`ir_data_named_fns`, ir.fd:3826). On by default; `FID_IROPT_OFF=deadf` turns it off. | Runs on the module in place, before the backends. | Not measured separately: the ME30 table gives deadf with and without the pass, not what it removes. | Its root set is a second copy of the reachability rules; a root added to one of them is forgotten in the other. |
| native paths | The machine layers compile what the lowering kept: `lw_keep_set` (main.fd:8297) builds the native emit path's core-name list, and a program without `main` lowers everything (WP20, a library build roots its own functions). When a backend fails on the pruned module because it names a function nothing called before, the build is made again from every function (`g_lower_keep = 0`): wasm at main.fd:5929, the machine layer at main.fd:10592, pe_ir at main.fd:10860 (PE88). | Transient per compile attempt. | Dec 18 (OM116, OM117, `tests/tooling/om116-hello-size.sh`): hello is 396,800 bytes as an executable before the pruning work, 166,912 pruned, 112,640 with `--size`, 221,543 native on Windows; 6,911,328 / 3,568,160 / 131,592 / 424,944 on x86_64-linux. | A retry compiles the program twice when the first set was too narrow. |
| audit tooling | `fid explain <f> --reach-all` prints the table of `cg_reach_audit` (codegen_c.fd:6582; OM11, main.fd:5607): each admission most likely to be over-conservative with the subtree it brings in. `scripts/reach-audit.py` compares two audits and wrote `docs/archive/perf/reach-audit-hello.md`; `--alloc` lists the allocation sites. | Read-only; the reports are files. | Dec 18 (OM116) on `tests/opt/corpus/om2_medium.fd`: C 1,810,375 against 819,109 bytes, the executable 405,504 against 208,896 (141,824 with `--size`, 266,332 through `fid emit`). | No audit exists at 100k or compiler scale; hello's kept share does not predict a big program's. |
| ownership-copy reduction | Proposal 0004 (`docs/archive/proposals/0004-ownership-and-layout.md`) is one rule: a variable owns its value and drops it at scope end, reading borrows. `LOWER_RC` (lower.fd:7413) turns it on; a kept value takes an owner at `Lowerer_rc_own_value` (lower.fd:7716, 11490, 12311, 12835). Parameters are borrowed and temporaries drop at the end of their statement. After lowering, `lw_rc_cancel_pairs` removes a count that a later drop undoes, in three steps (`docs/reference/rc-cancel.md`, LF15). | Nothing is retained past the lowering; the pass edits the function it is in. | Dec 2 profile of `dump-c compiler/main.fd` (`docs/archive/perf/compile-speed-2026-12-02.md`): lowering is 30% of the time, the ownership post-passes `lw_rc_stack_vecs` 9% and `lw_rc_cancel_pairs` 4%. | Not measured: how many own and drop copies survive `lw_rc_cancel_pairs` in a compiled program. |
| opt-in passes | `soleown` and `vecsroa` (iropt.fd:503 to 515, 12284 to 12293) remove copies the front end must keep conservative: a vector that has one owner loses its `vec_own` calls (LF16), and a small local Vec of words becomes stack slots, at most `IRO_VSROA_MAX = 8` elements (LF14, iropt.fd:12301). Both are opt-in (`FID_IROPT_ON=soleown,vecsroa`); CN31 (optimisation-roadmap.md) tracks making them default. | Transient per function. | Not in the default pipeline: no default build pays or gains from them. | Their soundness depends on the alias facts of the mid-end, which is why they stay opt-in. |

### MM91 measurement baseline

- Dec 4 (`docs/archive/perf/reach-audit-hello.md`): hello keeps 175
  functions, 364,999 of 783,544 C bytes (46.6%); 15 are runtime roots
  (23,833 bytes); the widest subtrees are `HashMap_to_str` (107,414 bytes,
  46 functions), `Vec_filled_typed` (83,458, 36) and `Vec_sort` (24,620, 8).
- Dec 5: hello's C is 680,297 bytes against 1,594,452 with `FID_C_PRUNE=0`,
  309 functions dropped.
- Dec 18 (OM116, OM117): hello 396,800 bytes before, 166,912 pruned,
  112,640 with `--size`, 221,543 native on Windows; x86_64-linux
  6,911,328 / 3,568,160 / 131,592 / 424,944; `om2_medium`'s C 1,810,375
  against 819,109 bytes; its executable 405,504 against 208,896.
- Dec 18: OM47's gates are in HEAD; OM44's nine names (1491e9ce) and
  OM46's file and environment builtins (95d1c397) are gated; hello's C
  is then 605,015 bytes (a build of 95d1c397).
- Dec 2: `lw_rc_stack_vecs` 9% and `lw_rc_cancel_pairs` 4% of
  `dump-c compiler/main.fd`.
- Not measured anywhere: the memory of the reach tables at compiler scale,
  an audit at 100k or compiler scale, and the number of ownership copies
  that survive `lw_rc_cancel_pairs`. status.md gives the scale of the
  problem: a `fid emit` of the compiler needs about 5.5 GiB of commit.

### MM91 ownership summary

The same conservative roots are paid three times on the C path: `reach.fd`
decides what the lowering keeps, `deadf` and `ir_dfe_root` what the IR
keeps, and `cg_live_graph` what the C text gets; the native paths add
`lw_keep_set` and three retries with every function. Each of them owns only
a transient table, so the cost is compile time and the size of what is
kept, not a leak. Ownership copies are removed where the lowering can see
the count and its drop. Gaps handed to MM92 (the design of a compact
canonical representation with explicit ownership and lifetime rules): one
root table read by the three reach passes, a count of the copies that
survive `lw_rc_cancel_pairs` on hello and on the compiler, and an audit at
compiler scale, which MM97 measures.

## Immediate implications for the next MM steps

1. **MM82 / generated-C reduction:** measure and attack the 105,694-byte
   always-written non-minimal runtime closure first; then registration and
   metadata tables. Do not confuse smaller output with lower compiler memory.
2. **MM52 / serialization boundaries:** create one schema/version registry and
   an ownership contract before adding more artifacts. Prioritize lazy decode
   or streaming reuse of lowered IR over yet another whole-module format.
3. **MM62 / incremental compilation:** define the dependency contract between
   per-function lowering, optimization memos and backend artifacts before
   making caches more aggressive. The broad program-wide salts are currently
   the correctness anchor.
4. **MM32 / compact numeric IR IDs:** intern type trees and symbol names and
   introduce numeric module-level function ids before touching meta layout;
   then move rarely used meta fields (linearity, secrecy, borrow kind) into
   sparse side-tables. The `inst_at`/`fn_index` scaffolding to hang this off
   already exists.
5. **MM72 / duplicate-instance coalescing:** the exact-shape audit cannot see
   the target problem (zero monomorphized duplicates on every probe). Build a
   shape analysis that normalizes callee names and type constants first, then
   write legality rules for drops, provenance and address identity, and
   re-examine the `Vec_`/`HashMap_` exclusion in icf.
6. Compiler-sized dynamic numbers now exist (`scripts/mm-baseline.py`, Dec 5):
   the import cache cuts `check` imports 1,859 → 547 ms without moving total
   time; machine-code cache hits nearly eliminate native codegen on a warm
   rebuild; the iropt memo re-runs a fixed unstable-key set of about 137
   functions on every build; and writing the opt-in lowered-IR artifact costs
   more peak memory than any other measured mechanism. What is still missing
   is mechanism-attributed memory — every figure is whole-process peak
   commit — and a compiler-shaped rather than uniform generated input.

Validation anchor: `python3 tests/tooling/mm-inventory-check.py` checks that
the implementation facts cited here still have source anchors. It is an
inventory consistency check, not the MM blocking regression gate.

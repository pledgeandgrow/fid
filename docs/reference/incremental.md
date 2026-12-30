# Incremental compilation, build caches and `fid serve`

What fid reuses between builds: per-module objects of `ccompile --inc`, the
on-disk import cache (CB1), a long-lived `fid serve` with incremental checks
(CB2) and in-memory native relinking (SP7), and the compiler identity every
cache is keyed on. The machine layer's per-function code cache is in
[architecture.md](architecture.md#the-machine-layers-per-function-cache); how fast each stage runs, and the
switches that compare against the slow path, are in
[compiler-internals.md](compiler-internals.md). The Dec 5 measurements of what these
layers actually reuse—and where warm builds can be slower—are in
[memory-maturity-inventory.md](memory-maturity-inventory.md) and
[benchmarks.md](../benchmarks.md).

## The cache key and the version (`fid version`)

`fid version` (also `--version`, `-V`) prints:

```
fid <version> (self-hosted Fides compiler)
build: exe:<16 hex digits>          the hash of the executable's bytes
commit: <commit>                    release builds only
built: <YYYY-MM-DD>                 release builds only
cache key: src:<hex> | exe:<hex>    what the build caches are keyed on
```

All of it comes from `compiler/build_info.fd`, whose values
`scripts/build-info.sh` writes before a release build
(`RELEASE=1 scripts/bootstrap.sh`) and empties again with `--reset`.

- **Version** (N12): the release's version when the build has one, else
  `<fid_version_base>+dev` (the base is set by hand when a release is
  tagged). `build-info.sh` takes the release version from `FIDES_VERSION`
  (release.yml and the installer; a leading `v` is dropped), a `VERSION`
  file at the repository root, or a tag `v<version>` on the commit built.
  Crash reports carry the same version (`fid run --crash-file`, and
  `__p_build_version` in programs built through C).
- **Cache key** (D9): every build cache (the checked-core stamp, the stdlib
  AST artifact, the import cache, the mid-end and iropt memos, pe_ir's
  function cache, the `--inc` units, the build stamps) is keyed on
  `inc.fd` `inc_compiler_hash()`, so a rebuilt compiler never reuses what
  an older one wrote. A development build keys on the hash of its
  executable's bytes (`exe`, a read of the whole executable on every
  command that consults a cache). A release build keys on
  `fid_build_source` (a hash of every `.fd` under `compiler/` and
  `stdlib/` but `build_info.fd`, line endings ignored) plus the
  executable's size (`src`): the size keeps a bootstrap's stages apart.
  `FIDES_SELF_HASH=exe` makes a release build key on its bytes again.

Checks: `tests/tooling/n12-version-check.sh`,
`tests/tooling/d9-emit-time-check.sh` (also times a fresh `emit` of hello
against `LIMIT_MS`, default 500, enforced for a release build),
`tests/tooling/crash-report-check.sh` (each with `FID=<fid>`).

## `fid ccompile --inc`: C per IR unit

The lowered program is cut into lower.fd's `IrUnit`s (`ir_units_split`, one
per source module) and each unit's C is generated from that unit alone:

- its own functions;
- a stub (prototype only) of every function it imports: the calls and
  function references of `IrUnit.imports`, the targets of `__c_fn_`
  adapters, every `<Type>_<method>` a `dyn` call can dispatch to (with the
  dyn types its calls can reach), and the C callbacks;
- only the tables the C generator reads: extern declarations, C callbacks,
  the globals its functions address, and the struct layouts it names.

The unit owning `main` also writes the tail (C `main`, the runtime, the
`__p_fns` table of panic traces and lookups by name), with a stub of every
function: its C depends on the other units' signatures, not their bodies.
A function calling the library loader (`p_dl_*`) keeps its body there.

Each object is stored in `<output dir>/.fidcache` under the hash of the
unit's generator input (its ir_ser bytes and layouts) and the build's flags
(`inc_unit_build_key`: the arguments, but not the input and output names,
`--inc`, `--seed-store`, `CC` or `FID_HOME`; `-g`, `--leaks` and `--mem`
write the input's name into the C, so then it stays in the key). A unit
whose key has an object is neither generated nor compiled; a build whose
keys all match is "C translation unchanged". The text of one unit still
passes through `split_c_units` (`g_split_only`), which keeps globals'
definitions with their initializers in main's unit (`extern` elsewhere),
puts `__init_globals` only there, and scopes prototypes, literals and
layouts to what the unit names.

Code: compiler/compiler.fd, section "B1 (inc-roadmap): C per IrUnit"
(`ccompile_inc_prepare`, `incu_unit_c`); main.fd `build_c_units_ir`.

### Where shared functions go

- **Generic instances** start in the unit of the generic's module and are
  placed at their callers (`incu_place_instances`). On the text path,
  `c_place_instances_at_callers` moves an instance named by one other unit
  only, and `c_copy_instances_to_callers` gives the first calling unit the
  one external definition and every other a `static` copy (repeated to a
  fixpoint, 16 rounds at most). Never copied: an instance whose address is
  taken (two copies would compare unequal), one the generic's own unit
  calls, and any instance when prototypes are not scoped per unit. A frame
  in a `static` copy shows no name in a panic trace.
- **Layouts and externs** are scoped per unit like prototypes.
- **`__eq_<S>` helpers** go to their type's module (`record_func_modules`).
- **Core's dispatches over the program's types** (`__p_elem_drop`,
  `__p_elem_dup`, `__p_mem_drop`, `__p_mem_dup`, `__p_key_strs`) live in
  main's unit, so core's unit key does not depend on the program.
- **Still in main's unit**: the numbered ownership helpers (`__own_dup_N`)
  and the `__p_fns` table, which changes when a live function is added or
  removed. An `#include` or `// PLINK:` line is shared by every unit, so the
  first extern of a new header rebuilds every unit.

### The seeded store (B6)

An installed toolchain also reads a read-only store of unit objects,
`cache/` beside `fid.exe` (`fid_seed_store_dir`). Lookup order
(`inc_artifact_get`): the local `.fidcache`, the seeded store, then the
remote store `FIDES_CAS`. A build never writes to or evicts from the seeded
store. `fid ccompile <file.fd> --inc -o <out> --seed-store <dir>` fills one
with every unit's object but main's; the installer runs it on hello and the
examples with the compiler it ships. A program that edits core, or whose
modules share an instance of a core generic, has its own core unit.

### Switches

| Switch | Effect |
|---|---|
| `FIDES_INC_IR=off` (or `FIDES_INC_FLAT=1`) | the old path: whole-program C cut into units |
| `FIDES_INC_INSTANCES=move` / `home` | instances moved only, never copied / left in the generic's unit |
| `FIDES_INC_LAYOUTS=off` | no per-unit scoping of structs and externs |
| `FIDES_INC_EQ=main` | `__eq_` helpers in main's unit |
| `FIDES_INC_EFFECTS=off` | prototypes not scoped per unit |
| `FIDES_INC_SCOPE_DATA=off` | every unit gets every global and C function |
| `FIDES_INC_DISPATCH=core` | core's type dispatches stay in core |
| `FIDES_SEED_STORE=<dir>` / `off` | another seeded store / none |
| `FIDES_INC_DEBUG=1` | `[inc] ...` lines: units, stubs, layouts, instances, copies, seeded-store hits |

Checks: `scripts/inc-check.sh` (`SUITE=1`, `FIXPOINT=1`) and, under
tests/tooling/, `inc-ir-units-check.sh`, `inc-ir-dispatch-check.sh`,
`inc-instance-check.sh`, `inc-instance-copies-check.sh`,
`inc-layouts-check.sh`, `inc-layouts-ffi-check.sh`, `inc-globals-check.sh`,
`inc-seed-store-check.sh` (`FID=<fid>`, `CC=<cc>`).

## The import cache (CB1)

A one-shot compile (`check`, `run`, `ccompile`, `dump-c`, `emit`, `build`)
neither lexes nor parses an imported module whose text has not changed.
When `cached_parse` misses, the module's `Program` is written with the AST
serializer (`compiler/ast_ser.fd`) to `fid-imp-<hash>.bin` in
`FID_IMPCACHE_DIR`, else `TEMP`/`TMPDIR`/`/tmp` (written under another name
and renamed; one file per module path). Code: compiler.fd, section "CB1:
import cache on disk".

The key hashes the module's text, for each distinct word of it whether it
is a known struct, enum or import name (only those can change the parse),
and `inc_compiler_hash`. On a hit the parser state a parse would have set
is put back: the import names (`imp_replay_names`) and the `module::name`
calls (`g_imp_qcalls`). A parse that numbered a turbofish call, saw
`@secret`/`@sensitive` or `@import`ed a C header is not kept. The cache is
used only by the first build of a process and never with the in-memory
module cache; a failed parse turns it off for the rest of the build.

`FID_IMPCACHE=off` turns it off; stderr reports `[build] import cache: H
hit(s), P parsed, S saved`. Check: `tests/tooling/cb1-impcache-check.sh`
(fixture `tests/projects/cb1_impcache`; `TIME=1` also times `fid check
compiler/main.fd` cold and warm).

## Lowered per-function IR cache (MM62)

`FID_IRCACHE=<file>` reuses lowered `IrFunction` records keyed by the whole
function AST and a declaration/environment salt. `auto` selects separate
pruned and full-build files; it is otherwise off by default. A hit replays the
function's spawned helpers and ownership types and re-interns module strings.
`FID_IRCACHE_STATS=1` reports hits and records.

MM62 separates a cache entry's identity from its payload ownership. Newly
lowered entries own their byte vectors. Entries read from disk instead retain
`(off, len)` into one `g_irc_buf` owner, leaving their per-entry vector empty.
The reader validates ranges and entry check words before exposing the slice.
A hit deserializes through a bounded reader over the requested payload rather
than copying it; `FID_IRCACHE_BORROW=0` selects the former copying reader for
representation-only A/B checks. Rewriting used entries streams backed and
owned payloads directly into the new artifact. Consequently loading, replay
and rewriting no longer allocate one duplicate vector per old function. The
serialized schema and cache keys are unchanged.

`tests/tooling/mm_incremental_unit.fd` checks both representations and slice
validation. `tests/tooling/mm-incremental-check.sh` checks all native execution
modes, leak instrumentation, cold/warm/repeat/off byte parity, deterministic
cache rewrites, unrelated hits after a one-body edit, and malformed artifact
fallback. Whole-artifact output buffers and full IR deserialization remain;
this is not yet lazy or memory-mapped compilation.

### Optimizer memo lifetime

The IMC memo uses compact byte buffers and streaming writes. One-shot `emit`
calls `imc_forget` from `imc_finish` before code generation, including the
no-new-entries and small/large-write paths; this clears both generations, the
backing buffer, used set and index. `fid serve` instead retains the memo for
later requests, and a subsequent process loads the artifact on `imc_begin`.

`tests/tooling/mm_imc_lifecycle_unit.fd` checks retained and one-shot state,
current IMC magic/version 3, an exact file-backed hit through
`imc_lookup`/`imc_take`, the no-new-entries finish branch and artifact cleanup.
On Dec 25 its retained mode passed on the interpreter and one-shot mode passed
with explicit Windows native emission. The `>= 32,000,000`-byte streaming
branch was not exercised, and no C or leak-instrumented lifecycle leg was
available locally.

## `fid serve`: a long-lived compiler

`fid serve` keeps the parsed standard library, the merged native runtime and
the parses of imported modules in memory, so a second check or build does
not lex, parse or check the library again. Code: main.fd `cmd_serve`,
`serve_request`, `serve_build`, `serve_socket`; compiler.fd
`serve_client_ask`, `check_text_errors`.

### On stdin

One request a line; each answer ends with `done <status>` (0: no errors,
1: errors, 2: an unknown request) and stdout is flushed:

| Request | Does |
|---|---|
| `check <file.fd>` | what `fid check <file.fd>` checks |
| `emit <file.fd> [flags]` | `fid emit`, same output files |
| `ccompile <file.fd> [flags]` | `fid ccompile`, same C and executable |
| `quit` | ends the server (so does the end of stdin) |

A request's words stand for the command line while it runs (`inc.fd
argv_at`), so every flag works as in the one-shot command. After each
request what it set is put back (`serve_reset_build_state`: the runtime
merged into the library, the `@cfg` target, `--debug`, `--time`;
`serve_reset_backend_state`: `--debug`, `--size`, `--stats`, `--cpu`,
`--leaks`, `--checked-alloc`, `--load`, `--remarks`).

Between build requests the server keeps the lowered IR (ir_ser.fd;
`FID_SERVE_IRCACHE=0`: not) and the machine layer's per-function code in
memory (`g_nat_fncache_mem`; no cache file is read or written), so a nat_ir
build (`--target *-linux`, `*-macos`, `--nat`) of an edited program is
intended to compile only what the edit reached. This in-memory reuse is not
yet byte-stable: the Dec 5 `serve-fncache-check.sh` run had the first
serve-built image match one-shot `fid emit`, but the second memory-cache
image differed from byte 41. Use `--no-cache`/`--no-fncache` or a fresh
process when byte identity matters. Repeated C generation in one server is
also not fully isolated: OM112's Dec 6 run found the panic file-table order
can depend on serve state. `--no-cache` or `--no-fncache` builds without
the function cache; `FID_FNCACHE=<file>` names a file instead. pe_ir builds
(the Windows default) do not use the machine layer's memory cache. `fid
serve --relink` (or `FID_NAT_ON=relink`) also relinks in place (below).

### On a TCP port, shared with `fid check` and the LSP

```
fid serve --port 7070
FID_SERVE=7070 fid check app.fd       # or: fid check app.fd --server 7070
FID_SERVE=7070 fid lsp                # the editor's diagnostics and quick fixes
```

The server writes a random key to `<home>/.fid/serve-<port>.key`
(`USERPROFILE` on Windows, else `HOME`) and removes it when it stops. A
client connects to 127.0.0.1, sends `key <key>` and one request, and reads
until `done <status>`. Answer lines: `e <error>` (with `\` as `\\` and line
ends as `\n`/`\r`), `o <note>`, `done <status>`. Requests: `check`,
`check-text <bytes> <path|->` followed by that many bytes (the editor's
unsaved text), `emit`, `ccompile`, `quit` (ends the connection), `stop`
(ends the server). One client at a time, one connection per request.

When no server answers (no key file, nothing listening, a wrong key) or it
cannot read the file (a relative path from another directory), `fid check`
and the LSP check by themselves, with the same result. The port listens on
every interface: the key keeps out anyone who cannot read the user's
files. An `emit` or `ccompile` through the socket prints on the server's
stdout; the client gets the status.

Checks (tests/tooling/): `serve-modcache-check.sh`, `serve-build-check.sh`,
`serve-socket-check.sh` with `serve_lsp_probe.py`, `serve-fncache-check.sh`.

### Incremental checks (CB2)

After a check request that passes, the server keeps each module's file,
text and top-level items (functions, methods, declarations, import and
module lines, `#[..]` attributes), each with a hash of its tokens without
positions, the names it defines and the words it mentions. The next request
(also an LSP `check-text`) compares against that state:

1. A changed, new or removed item is *changed*; the names it defines go
   into a pool.
2. An item mentioning a pooled name is *affected* (a signature, a struct or
   a callee's effects, allocation or escape summary may have changed); its
   names join the pool, to a fixpoint. `main` counts only where it is
   called or passed.
3. A changed import, module line or attribute changes its whole module.
4. Every body is checked when the program's own imports or attributes, the
   settings (core, runtime, borrow-check mode, `@cfg` target and features,
   edition) or a module without a file (a C header) changed.
5. When a module spawns threads and the program is registered as `main`,
   every body of that module is checked (the race check reads what the
   checker records there).

Every other body whose key (`fn:f`, `impl:T:m`, `trait:T:m`) is defined
once goes into the skip set the checker, escape, secrecy and borrow passes
already take for core. Whole-program passes (effects, `verify_*`, lock
order, races, escape summaries, lifetime ties) run on every request. A
check request ends after the borrow check (no comptime, mono or lints);
its note says what was checked:

```
main.fd: no errors (41 ms, 2 module parses reused, 2 of 7 bodies checked)
main.fd: no errors (812 ms, all bodies checked: first check)
```

Limits: the whole-program passes are what is left of a request's time on a
large program; an edit to a widely used body rechecks all its transitive
callers; warnings are not part of the answer.

Switches: `FID_CB2=off` (every request is a full check), `FID_CB2_DEBUG=1`
(changed and checked keys on stderr), `FID_SERVE_TIME=1` (stage times; the
`cb2 plan` row is the comparison). Check:
`tests/tooling/cb2-incremental-check.sh` (part A: twelve edits of a
three-module program, same answers with CB2 on and off; part B: times
`compiler/main.fd` against the 50 ms target, `STRICT_TIME=1` makes a miss
fail). Build requests skip unchanged bodies too (`cb2_request_build`):
`tests/tooling/sp8-edit-rebuild-check.sh` times a one-line edit rebuilt
through a warm `fid serve` (SP8).

### Relinking in memory (SP7)

With the per-function cache in memory, a build also keeps the last build's
layout, so after an edit unchanged functions keep their bytes at their
offsets, changed ones go back into their old slots when they fit, and only
the fixups are resolved again. Code: nat_ir.fd, section "SP7: incremental
relinking in memory" (`nl_*`; hooks in `ng_mir_finish`, `nc_replay`,
`nc_start`, `nat_generate_image1`).

A build whose fixups resolve keeps (`nl_commit`) its cache path and salt
(`nc_cfg_salt`, `nc_mod_salt`), architecture, object format, the start of
its functions, and each function's slot (from its start to the next one's).
A function of the earlier layout that this build does not place keeps its
slot as zeros. The next build uses the kept layout (`nl_begin`) when the
cache, salt, architecture, format and code in front of the functions are
the same and at least half the kept functions are present:

| Function | Where it goes |
|---|---|
| a cache hit that fits its slot | replayed at its old offset |
| compiled again, fits its slot | emitted after the reserved code, then moved into its slot (`nl_move`); on x86-64 a function with a padded loop head moves only by a multiple of 16 |
| new, or outgrew its slot | after the reserved code; the old slot stays zeros |
| folded onto identical code | its label points at that code |

The panic-trace table, symbols, DWARF lines and frame rows are sorted by
address afterwards. A fresh layout is used on RISC-V (short calls and RVC
depend on every address), for object files, with parallel emission, with
`FID_NAT_OFF=relink`, when a reference is out of reach in the kept layout
(the build reruns afresh), and after a layout less than half used. Such an
image runs the same as a fresh build but is not the same bytes; with no
change it is byte-identical to the previous build.

`--stats` prints `[relink] ...` lines (fresh layout and why, or how many
functions stayed in place, moved into place, or were placed after).
`nat_relink_counts()` and `nat_relink_start(name)` expose the numbers to a
driver or test. Check: `bash tests/nattools/relink_check.sh [fid]` (one
`fid serve`, two edits, x86-64 Linux, AArch64 Linux and `--nat` Windows,
`FID_VERIFY=1`; unchanged functions keep their addresses,
`relink_syms.py`).

## What is not in `inc.fd`

The opt-in reuse of a parsed AST by content (`FID_SEMANTIC_CACHE=1`,
`compiler/semantic_cache.fd`, EV26) is deliberately outside `inc.fd`:
proposal 0022 describes it, and `docs/verification/hidden-inputs.md` lists
its inputs. `compiler/ser_index.fd` (MM53) decodes the entries of a
persistent artifact lazily; no pipeline uses it yet.

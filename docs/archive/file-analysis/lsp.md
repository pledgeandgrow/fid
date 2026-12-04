# lsp.fd

> **Re-audited 2026-11-09** against the current source and the latest `fid` build (s18).
> New: every symbol request crashes the server (double free). Oct 23 findings still true.
>
> **Dec 4:** statuses below re-checked against the source and one scripted session
> (build/r4/fid.exe: `initialize`, `didOpen` of a file with a type error on line 6, `hover`,
> `definition`, `rename`, `shutdown`, `exit`). Every request answered: the diagnostic is on
> line 5 (0-based), hover and definition find `add` although the file has a type error, rename
> edits the two code occurrences and not the one in a comment, exit code 0. Of the findings,
> two hold: trait-impl methods are not read, and rename builds without the document's path.

- **Path:** `compiler/lsp.fd`
- **LOC:** 5,610 (2026-12-04; 4,576 on Nov 21, 1,082 on Nov 9; Rust `src/lsp.rs`: 1,039). Nov 21: the two
  NEW live findings below are fixed (known-bugs 2g.5, Nov 15): the double free had the same
  cause as 2g.2 (`var program: Program;` from a match payload), and diagnostics take the line
  of a `(line N)` or ` --> f:L:C` message (`parse_error_position`, compiler.fd). The server now also answers
  `initialized`, `textDocument/references`, `signatureHelp`, `inlayHint`, `codeAction` and
  `formatting` (fmt.fd), and imports `build_info`, `comptime_eval`, `fmt`. The code-inspection
  findings were not re-checked; line numbers below are from Nov 9.
- **Role:** language server over stdio: Content-Length framing, `initialize` (position encoding
  UTF-16, BG330), `initialized`, `shutdown` / `exit` (BG488 handshake), `didOpen` / `didChange`
  (full sync) / `didSave` / `didClose`, `publishDiagnostics` and pull `textDocument/diagnostic`,
  `completion`, `hover`, `definition`, `rename`, `references`, `formatting`, `signatureHelp`,
  `inlayHint`, `documentSymbol`, `codeAction`; `-32601` for unknown requests.

## Callers

| Caller | Site | Use |
|---|---|---|
| `compiler/main.fd` | `lsp` → `lsp_run()` | `fid lsp` |

Imports `compiler::ast`, `compiler::json`, `compiler::compiler` (`build_program_with_path`,
`get_diagnostics`). Because of the last one, `fid check compiler/lsp.fd` type-checks the whole
compiler (did not finish in 115 s).

Changed since Oct 23: `doc_set` / `doc_remove` take `&mut Vec<DocEntry>` (commit e655b58, Nov 3).
Before, opened documents were not kept.

## Findings

### Verified live (scripted JSON-RPC session piped into `fid lsp`)

- **FIXED (2g.5, Nov 15; Dec 4 session) — completion, hover, definition and rename all crash.** After
  `initialize` + `didOpen` of a valid two-function file, each of the four requests ends the
  process with `Panic: Double free` in `vec_buf_free`, called from `Vec_drop` ←
  `__own_drop_67` ← `__own_drop_4` ← `handle_<request>` ← `lsp_run`. Common code: each handler
  gets a `Program` from `build_program_with_path` (:488, :604, :743, :823) into
  `var program: Program;` and drops it at the end. The program likely shares Vec buffers with
  the cached stdlib (cause is in ownership lowering or compiler.fd, not confirmed).
- **FIXED (2g.5; Dec 4 session: line 6 published as 0-based line 5) — diagnostics point at the wrong place.** A type error on line 2 is published with
  range line 0, character 0..1. The message keeps `(line 2)` but `parse_error_position`
  (compiler.fd) does not extract it.
- **OK:** `initialize` response, empty diagnostics for clean code, `-32601` for an unknown method.

### From code inspection

- **MOSTLY FIXED — every symbol feature gives up on broken code.** When the build fails,
  completion, hover and the other symbol handlers fall back to `parse_program_only` (the
  parsed program still answers; only a parse failure gives `Json::Null`), and they pass the
  document's path (`lsp_doc_path(uri)`, BG461) so local `use`s resolve. Left: `handle_rename`
  still builds with `OptStr::None` as the path (lsp.fd:1632).
- **MEDIUM — PARTLY — full pipeline per request.** Each request still type-checks the document;
  imported modules unchanged since the last check are not lexed or parsed again
  (`modcache_enable`, CB2).
- **MEDIUM — STILL TRUE — trait-impl methods invisible.** Only `program.impls` is scanned
  (lsp.fd:1110, :1370); `trait_impls` is never read (no match in lsp.fd, Dec 4).
- **FIXED — rename is a text search.** `handle_rename` takes code occurrences only
  (`lsp_code_occ`: not in strings or comments) and drops other functions' locals
  (`lsp_drop_locals`); the Dec 4 session left a comment's `add` alone. `find_all_occurrences`
  remains for `references`, filtered by `lsp_drop_locals`.
- **FIXED (BG330) — columns are bytes.** Positions are converted to and from UTF-16 units
  (lsp.fd:469-640) and `initialize` announces `positionEncoding: "utf-16"`.
- **LOW — parser globals grow** across requests (see parser.md).
- **INFO — the raw runtime strings** `p_read_line` / `p_read_stdin` are used as `str` (:70, :102).
  An empty line is told from EOF by `p_stdin_eof()` now.

## Fix order

1. Read `trait_impls` in hover, completion and definition.
2. Pass `lsp_doc_path(uri)` in `handle_rename` as the other handlers do.
3. Skip the borrow check for symbol requests.

## Verification state

- Live: four scripted sessions (one per symbol request) and one diagnostics session, input built
  with a small Python script; stdout and stderr read.
- `fid check compiler/lsp.fd`: not finished within 115 s (pulls in compiler.fd).
- 2026-12-04: dispatch, handlers' build/fallback code, rename and UTF-16 code read; one
  scripted session (initialize, didOpen, hover, definition, rename, shutdown, exit) with
  build/r4/fid.exe. Other gates: tests/tooling's lsp checks (lsp_tl4_features, lsp_probe) were
  not re-run here.

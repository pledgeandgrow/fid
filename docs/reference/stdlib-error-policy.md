# Stdlib error policy: how a stdlib function says "this failed"

Measured Dec 20 2026 over the 468 modules (11.7 MB, 12,008 public functions):
81 return `Result`, 68 return `Option`, 3,122 return a bare `i64`, 48
functions document a "0 on failure" sentinel, 1,081 `panic(`/`assert(` calls
exist, and only four modules (json, db, dns, typed_strings) offer `_safe`
variants. The conventions grew module by module; this page fixes one
convention for new code and ranks the cleanup of the old. It is the stdlib
companion to the language's ownership rule (proposal 0004) and the raw-builtin
rule in AGENTS.md trap 25.

## The rules

1. **Raw builtins stay in their wrapper modules.** `p_file_read`, `p_getenv`,
   `p_argv`, `p_read_line`, `p_read_stdin` return a raw `i64` (0 on failure)
   and are called only by core (`read_file`, `env_var`, `arg_at`, `read_line`,
   `read_stdin`) and their dedicated wrappers (`env.fd`, `args.fd`, `fs.fd`,
   `file.fd`). No other module calls them directly; game.fd's `load_asset`
   is the documented exception because its API *is* a raw word (rule 6).
2. **New fallible APIs return `Option<T>`** — `None` means failure, matching
   core's `read_file`. Use `Result<T, E>` only when callers must branch on
   *why* it failed (db, net protocols with error codes).
3. **Untrusted-input parsers ship two entry points, the json.fd pattern.**
   `x_parse` may panic on invalid input and its `///` doc starts with
   `PANICS on invalid input`; `x_parse_safe` returns `Option` and never
   panics. Fuzz drivers (tests/fuzz/parsers.fd) treat any panic as a
   finding, so the safe variant is what the fuzzer targets.
4. **Sentinels are compatibility, not design.** A documented sentinel
   (`Returns 0 on failure`) stays until callers migrate; new APIs prefer
   `Option`. Never reuse a sentinel that a legitimate value can wear: 0 is
   a valid asset handle's neighbour, `""` is a valid string, -1 is a valid
   index in some modules. When a sentinel can collide, say so in the doc.
5. **`panic` is for bugs, bad input is for `Option`.** Panicking on malformed
   input from outside the process is a defect unless rule 3 documents it.
   The ML modules' shape panics (tensor_index, nn_layers, grad_rules) are
   program-bug class: each `///` doc names the mismatch that panics.
6. **Raw-word APIs document their release function.** A function returning
   an `i64` word (a handle) states in its `///` doc: what 0 means, who owns
   the word, and the function that releases it (`p_str_free` for a string
   word, `p_free` for a plain block). game.fd's `load_asset` is the model
   after its Dec 20 repair: it used to return `p_file_read`'s word with no
   contract at all.
7. **Hermetic-testable code routes through the fakes.** Library functions
   that `@hermetic` tests must exercise go through `world.fd`'s fakes (the
   fs/time/net layer), not through raw builtins that bypass them
   (docs/guides testing-without-mocks, now in reference/testing.md).

## What deviates today (the cleanup order)

| Deviation | Where | Fix |
|---|---|---|
| `_safe` variants exist in 4 of 468 modules | json, db, dns, typed_strings | rule 3 for every parser that reads untrusted input (xml, yaml, toml, csv, http2, quic next) |
| 48 documented "0 on failure" sentinels | fs, file, env, args, dataset, game, … | rule 2/4: `Option` wrappers exist for the core five; the rest migrate per module |
| Raw builtin calls outside wrappers | game.fd (load_asset, documented), dataset.fd (p_file_read_bytes, deliberate: fake-world bypass commented at the call) | rule 1/7 audit when the module is next touched |
| Undocumented panic paths | spread; json.fd documents its five | rule 3/5: `///` PANICS line wherever a panic is reachable |
| Raw-word handles without a release contract | fixed in game.fd Dec 20; audit webrtc/ecs handles | rule 6 |

Dec 21 tranche: `csv_parse`, `xml_parse` and `toml_parse` now document
their lenient contract in the `///` docs (the fuzz charter's "none of
these is documented to panic" now holds by documentation, not only by
testing), and the audit found `http_client`'s `HttpResponse` already
compliant — its struct doc states `status` 0 = transport failure, the
sentinel every failure path returns.

## Migration discipline

Convergence is per module, in traffic order (the modules the book, examples
and tests exercise first), and every migration keeps the old entry point
working until the changelog says otherwise — the stability promise
(releases.md) applies from 1.0, and this is pre-1.0, but a silently changed
return type is still a silent break. The lint ratchet
(scripts/stdlib-lint-gate.py) guards the sibling campaign: quadratic string
building. When a module is migrated, its lint counts may only fall.
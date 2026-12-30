# Known bugs and traps

Open bugs of the self-hosted compiler (`fid`) and the traps a developer must
know. Fixed bugs are recorded in git history and
[changelog.md](changelog.md); current status is in [status.md](status.md).
Ids (`2g.79`, `2c.10`, ...) are stable: tests and other pages cite them, so a
kept entry keeps its id and a fixed one is deleted, not renumbered.

## Open bugs

**2g.124 — two leak checks no longer compile (E079).** `tests/leaks/box_of_str.fd`:
`v: Box::new(Vec::new())` for a `Box<Vec<i64>>` field is rejected as `Box<Vec>`.
`tests/leaks/rc_sharing.fd`: `*r` of an `Rc<str>` is rejected as "cannot
dereference non-reference type". The Dec 22 `release/fid.exe` rejects both too,
so `scripts/leak-check.sh` fails on them. Not fixed; the commit that began it
is not known.

**2g.125 — a `str` through an associated type prints as its address.** In
native Windows executables, `test_gat.fd` prints a number where the text is
expected: a value typed `T::Item` loses its `str` type. Older compilers do the
same. Seen Dec 26, not fixed.

**2g.126 — `comptime embed()` of a file is one store per byte.** The 3,557
bytes of `runtime/c/collections.c` become a 1.7 MB C function
(`fc70_collections_source`), and clang spent about 80% of its optimization
time for that unit in one pass (SROA). The result is right; it costs compile
time. Seen Dec 26, not fixed: emit the bytes as a constant.

**BG521 — the parallel Windows self-emit panics (Dec 29, 2026).** `fid emit
compiler/main.fd`, the Windows x64 backend with its parallel workers on,
stops after about 90 s with "Panic: a str without a string header", from
every worker at once (`PeirGen_resolve_call__own1`). `--memory=low` (one
worker) builds the same compiler in about 100 s. Until it is fixed, pass
`--memory=low` to every `emit` of the compiler. The repro is
`tests/verify/bugs/bg521_par_emit_panic.sh`; the entry is BG521 in
`docs/roadmap/compiler-roadmap.md`.

**BG524, the Linux half — panic reports interleave, and a scoped task's
panic ends the program (Dec 30, 2026).** In a Windows `fid emit` build the
report is printed under a mutex since Dec 30 (101 reports on 101 lines in
every run of `test_task_panic_many`). With the Linux machine layer
(`emit --target x86_64-linux`), the same test prints 12 to 33 of its 101
reports on a line with another's, and it exits with status 1 before
"after scope": a panic in a `spawn scope` is not contained there, where
Windows and `fid run` contain it.

**BG525 — the order of many panic traces under `fid run` is not fixed
(Dec 30, 2026).** With an emit-built `fid` the worker threads race for the
interpreter's turn, so `test_task_panic_many` prints its 100 traces in a
different order each run; stdout, the exit status and the first trace are
stable. With a C-built `fid` the order is the queue's on an idle machine
and changes under load. The suite compares the first `Panic:` line of a
test without an expected-output block, so no verdict depends on it.

**BG528 — a global of a struct, array or `Vec` type cannot be declared
without an initial value (Dec 30, 2026).** `var a: P;` is rejected with
"cannot assign i8 to global 'a' of type P", and so are `var b: [f64; 2];`
and `var d: Vec<i64>;`, where reference §2.7 says the global holds the
zero value of its type. `var g: str;` is accepted. Also in stage0. Not
fixed.

**BG529 — `fid fmt` prints `return[1, 2];` for `return [1, 2];`
(Dec 30, 2026).** The tokens are the same and the program runs; a reader
takes it for an index. Also in stage0. Not fixed.

**BG530 — the C backend does not compile a global array of structs
(Dec 30, 2026).** `var gs: [P; 2] = [P { x: 1, y: 2 }, P { x: 3, y: 4 }];`
fails under `ccompile` ("incompatible types when assigning to type
'struct P_s'", "redefinition of '__ginit_P'"): `__init_globals` writes an
array global's elements from the AST and has no form for a struct literal.
`fid run` and `emit` are right. Also in stage0. Not fixed.

**BG531 — the C of `compiler/main.fd` is not the same from one run to the
next (Dec 30, 2026).** One `dump-c` in a few differs in one function by an
equivalent return (seen in `Option_unwrap`); the others are byte-identical,
so the fixpoint holds on a retry. `RELEASE=1 scripts/bootstrap.sh` compares
stage 2 C with stage 3 C and can fail for this alone. Not fixed.

**Stale tests in `tests/selfhost` (Dec 30, 2026).** `verify-selfhost.sh`
reports ten regressions against its baseline, all of them the same under
the tree's C-built and emit-built compilers: `test_irverify` (the IR
verifier's messages carry a phase prefix the test's strings lack, 15 of
20 sub-checks), `test_lower` and `test_mut` (they call
`Lowerer_add_extern_1`, removed from `lower.fd` on Dec 17), and
`test_parse_par` (it times out under the interpreter). The comptime oracle
is 40 of 40 twice.

**Stdlib quadratic string builders — Dec 21, 2026, no goal ID yet (the
roadmap files were under edit by another session).** `fid lint --perf`
flags loop-concat accumulation across the 468 modules; the ratchet
(`python3 scripts/stdlib-lint-gate.py`, nightly VF15 job) baselines the
counts in `scripts/stdlib-lint-baseline.txt` and fails on any rise.
Migrated and verified: `hc_chunked` (http.fd — a DoS shape on chunked
bodies) and `json_string`/`json_unescape`/`json_pretty` (json.fd is now
lint-clean; output byte-identical on interp and C). Worst remaining:
graphql 45, datetime 44, markdown 38, deep_link 30, sql_builder 29, yaml
26, xml 25; core.fd's display functions (`Vec_to_str` ×5,
`HashMap_to_str_k` ×5, `Vec_to_str_k` ×3, `ByteBuffer.to_str`) are
confirmed genuine by the new lint and await their migration. The lint
check itself became self-accumulation-aware Dec 21 (compiler.fd CP9,
verified with a probe file and a fresh one-stage self-hosted build): only
`x = x + ...` assignments to a str-typed variable inside a loop warn now —
fresh bounded concats and the byte-access idiom no longer do, so the
baseline holds real work only. Migration order and the error-model
sibling campaign: [stdlib-error-policy.md](stdlib-error-policy.md).

**Resolved Dec 21, 2026 — features.json evidence honesty.** The
iterators evidence was repointed to stdlib:core + stdlib:vec (stdlib:iter
was deleted in 3acf7ebf), and the comparison text now states the two
limitations it implied: web-framework's `template.fd` is variables and
filters only (`{% if %}`/`{% for %}` render as literal text), and
game-engine's ecs event dispatcher is a placeholder. positioning.md was
regenerated and the feature-tables gate is green. The modules' `///`
docs carry the same warnings (template, webrtc, ui, ecs, camera, game).

**The stdlib error model is incoherent at scale — Dec 21, 2026.** Of
11,697 typed public functions only 81 return `Result` and 68 `Option`;
48 document a "0 on failure" sentinel; `_safe` variants exist in 4 of 468
modules; 1,081 `panic(`/`assert(` calls. The convention is now written
down with a measured deviation table
([stdlib-error-policy.md](stdlib-error-policy.md)); converging the old
APIs is per-module campaign work under breaking-change discipline.
game.fd's `load_asset` was repaired Dec 21 (documented 0 sentinel,
`p_str_free` release contract, text-only warning) — its first fix.

**2g.79 — fidesc cold bootstrap works, but is too slow and memory-hungry.**
The correctness blockers are fixed: on Dec 5 a fidesc-built stage 1 checked
`compiler/main.fd` under `P_GC=1` in 548 seconds at about 1.7 GiB RSS, emitted
stage 2 in 14 minutes with about 4.5 GiB peak RSS, and the stage-2 binary
passed smoke tests. The remaining bug is practicality, not existence. The path
needs the conservative collector (currently Windows-only), runs with the AST
and import cache serializers disabled, and is far slower and more memory-hungry
than the pinned self-hosted bootstrap. `scripts/cold-bootstrap.sh` is therefore
a provenance proof, while `scripts/bootstrap.sh` still requires a self-hosted
stage 0. Follow-up validation on Dec 5 ran two full cache-enabled checks: the
first saved 77 import-cache entries and the second hit all 77 and decoded the
stdlib AST artifact (`Stdlib parsed ok (cached)`), both with no errors. The
strict-C mismatch that remained after those checks has been isolated and fixed.
fidesc emitted negative global initializers as zero, so `g_lw_own_move` never
enabled the EV8 ownership-move optimization; and `aggressive_comptime_stmt`
dropped mutations made inside `for`/`while` bodies because it never wrote the
statement back, making nested compile-time loop unrolling depend on enum-payload
aliasing. An apparent `sec_apply_summary` difference in the first comparison was
not a miscompile: `compiler/secrecy.fd` changed between those two emissions. On
Dec 5 a same-source snapshot stamped with identical build metadata was emitted
by the fixed compiler, that C was compiled, and the child emitted the compiler
again: the two C files were byte-identical (117,741,805 bytes, sha256
`cb278fb6919ae5badb348c87d2a87bb69e8d580977dca1afc47a50f20394eed4`). This was a
self-hosted parent/child validation of the compiler source; the full fidesc cold
chain has not yet been rerun end-to-end after the writeback fix. The remaining
cold-bootstrap bug is practicality and portability, not a known correctness
blocker.


**2g.27 (partly) — borrow, reference-escape and `@secret` errors in an
imported module** are reported against the importing file and a line of the
module (checked Dec 4 for borrowck). Type errors already name the module's own
file and line.

**2c.10 (partly) — 128-bit integers: what is left.** `i128` and `u128`
compute on 128 bits since Dec 18 (proposal 0010: a two-word struct of
`stdlib/wide.fd`, each operator a call of it; `test_i128_basic.fd`,
`test_i128_literals.fd`, `test_i128_forms.fd`), with literals, float casts
and f-string specs. Left:
- an operator is a call, and a literal past 64 bits is read from its digits
  each time it runs, so both are slower than their 64-bit forms;
- past 2^53 a cast to a float may be off by the last bit (each word is
  rounded, then their sum);
- `comptime` does not fold 128-bit values: one declared `i128` / `u128` is
  computed at run time, and 128-bit arithmetic inside any other comptime
  block is checked as 64-bit (a compile error past i64);
- a hex literal takes no type suffix (`0xFF as u128`, as for every width).
A 128-bit payload of a type parameter (`Option<i128>`, `Result<u128, E>`),
as any plain struct payload of a type parameter, is now owned and freed by
its enum (lower.fd `lw_own_payload_on`; `FID_OWN_PAYLOAD=0` turns that off).
Checked with a one-stage build on run, emit, `--nat` and ccompile; the
suites and the three-stage fixpoint were not run with it.

**2g.117 — `fidesc run --max-steps` does not bound waiting tasks.** In the
Rust interpreter a channel or scheduler wait is not counted as a step, so a
livelocked interleave (`tests/bootstrap/test_task_interleave.fd`) never
returns; it once held a `verify.sh --save` run for 15 hours. Run that test
with a wall-clock timeout.

**2g.82 — `fid serve` memory function-cache reuse is not byte-stable.**
Hit and miss images of the file-backed cache were made identical on Nov 21,
but the in-memory cache used between `fid serve` build requests is not there:
the Dec 5 `serve-fncache-check.sh` run had the first serve-built image match
one-shot `emit`, while the second memory-cache image differed from byte 41.
Use `--no-fncache` or a fresh process when byte identity matters. The `--debug`
sections of a cache hit still need their own comparison.

**2g.49 — interpreter OOM flake.** Under memory pressure `fid run` sometimes
stops with `p_malloc: OOM — failed to allocate new arena chunk` (seen on
hex_decode, regex_replace, test_http2_frames); the same run then passes.
Retry before calling it a regression on a loaded CI runner.

### Not re-checked since they were partly fixed

- **2g.100** — native crash traces: the innermost function stays a frame
  now; the malformed `called from` line was not re-checked.
- **2g.103** — x86-64 CFI claiming r14/r15 saves at CFA-24 where the
  prologue stores nothing (part of the report was checker artifact).
- **2g.26** — a call written directly as a `match` scrutinee in a very large
  function crashed an older stage-0 C generator; binding the result first
  avoids it.

## Traps

**2g.119 — non-constant global initializers run at the top of `main`.**
Constant ones (arithmetic, bitwise, comparisons) are folded into data
(`lw_fold_const_init`); one that calls a function is assigned when `main`
starts, after the runtime's boot hooks, and overwrites anything a hook
wrote. Do not make runtime state depend on such a global's value before
`main`.

**2d.3 — nondeterministic self-hosted type/borrow check.** Regenerating
the compiler's C from identical sources once failed with different errors per
run (HashMap iteration order suspected); not reproduced since Oct 25. Retry a
failing build once before assuming a regression.

**2d.2 — `Vec` parameter promotion and `cast_arg`.** A mutated `Vec<T>`
parameter may be promoted to `Ptr(Vec)` while callers were lowered against
`Vec`. `cast_arg` (both C generators) loads the handle with `*(void**)` only
when the pointee type equals the destination type; a broader rule
dereferenced `str` and broke `Parser_new`. The promotion itself is still
inconsistent.

**1.39 — `wsl.exe` on PATH is not a working WSL.** It exists on every
Windows. A gate must test `wsl.exe -e sh -c 'echo wsl-ok'` first, or it
reports every Linux image as "output differs"; paths written to `fid serve`'s
stdin need `cygpath -m`. A Linux image that prints nothing on Windows is a
missing runner, not a backend difference.

**1.38 — build scripts under `set -u`.** A variable a new line reads must
exist on every path, and a retry of a failed unit must use the same C flags
as the first build (`-w` and the `-Wno-*`, or the generated C's
integer-to-pointer conversions become errors). Run a changed build script to
its end, the success path included.

**Compiler-source conventions:**

- `Box<T>` in compiler source is a recursive pointer wrapper for AST/IR
  fields, not the language's `Box::new`; match patterns auto-unbox, but
  `Box<Expr>`/`Box<Type>`/`Box<IrType>` need the `box_*_unbox()` helpers.
- `str` lowers to `Ptr(U8)` in the IR: never pass it as a struct.
- User functions take a hidden `__env` word first (after the result pointer
  of a struct return). Do not pass it to `extern` or runtime `p_*`
  functions; a runtime builtin that core also defines as a Fides function
  receives it first (read the last N arguments).
- Runtime calls need their effects (`runtime_effects`, `lw_rt_call` in
  lower.fd), or the optimizer deletes side-effecting calls as dead.
- Allocas take the current region (`Lowerer_current_region`); match-arm
  bindings are truncated after each arm so they do not leak into later arms.
- Pipeline stages print progress with `p_eprint_str` (stderr `[build]`
  lines); a new stage should too, so a crash shows where it happened.

**HTTP request arenas are C-backend only — Dec 21, 2026.**
`http_request_arena_new` is a `p_arena_save` mark and
`http_request_arena_free` a `p_arena_restore`: under `fid ccompile` the
restore rolls the allocator back to the mark, so every allocation inside
the window — managed strings the arena wrappers return included — is gone
afterwards; never use or return arena-window data after the free. Under
`fid run` the save returns 0 and the restore is a no-op, so nothing is
bulk-freed and the program owns what `http_request_alloc` returned
(`p_free` it). `fid emit` has no native implementation of either builtin.
The usage examples in http.fd and arena.fd showed the dangerous
free-then-return pattern until Dec 21; they and the `///` docs now show
the safe one. `done/roadmap.md` still lists the arena as a finished
feature; reconcile at the next roadmap pass.

**Not bugs:** `test_sqlite` needs libsqlite3 and `examples/minimal_game.fd`
needs SDL2.

More traps (ownership, string and Vec layouts, the debug allocator, the
high-risk files) are in AGENTS.md, "Known Bugs" and "HIGH-RISK FILES".

# Known bugs and traps

Open bugs of the self-hosted compiler (`fid`) and the traps a developer must
know. Fixed bugs are recorded in git history and
[changelog.md](changelog.md); current status is in [status.md](status.md).
Ids (`2g.79`, `2c.10`, ...) are stable: tests and other pages cite them, so a
kept entry keeps its id and a fixed one is deleted, not renumbered.

## Open bugs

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


**2g.120 — match bindings of `Vec`/`HashMap` enum payloads can mutate the
scrutinee.** A pattern binding is a copy under the value rule of §8.1, but
`Lowerer_load_enum_field` reads the owning handle without adding an owner and
`Lowerer_mb_owns_copy` makes an owning copy only for strings and owning
structs. A direct `Vec` or `HashMap` payload binding therefore still aliases
the payload when the arm writes through it. For example, matching
`E::VecPayload(v)` and running `v.push(7)` inside the arm makes the original
payload one element longer on `fid run`, `ccompile` and `emit`; it should
change only the binding's copy. `HashMap.insert` through a binding shows the
same bug. The copy path must treat `RC_VEC` and `RC_MAP` as owning payloads
when the arm assigns or mutates the binding (and code that means to replace
the enum must write the enum back explicitly).

**2g.23 — pe_ir: a by-value fixed array past ~28 KB reads garbage.**
A `[i64; N]` parameter passed by value truncates past about index 3,500 under
the default Windows `emit`; `pub const` arrays and a local copy read fine.
Seen with unicode_data's 3,832-entry table. Roadmap FC108.

**2g.51 — fixed arrays through `&mut` parameters.** Writes through a
`&mut [i64; N]` parameter are lost on `fid run` and C (checked Dec 4: `h[3] =
f[3] + g[3]` in a callee leaves the caller's `h[3]` at 0; returning a fixed
array works). stdlib/x25519.fd uses a ten-field struct instead.

**2g.57 — `Vec<str>.sort()` does not order strings** (checked Dec 4:
`pear apple fig` stays as pushed). `Vec_sort` orders words; sort strings with
`sort_by` (stdlib/vec.fd) and a string comparison. Also: `HashMap.keys()` is
in insertion order.

**2g.27 (partly) — borrow, reference-escape and `@secret` errors in an
imported module** are reported against the importing file and a line of the
module (checked Dec 4 for borrowck). Type errors already name the module's own
file and line.

**2c.10 — no 128-bit integers.** `i128`/`u128` are rejected with E020 ("not
supported yet"), so nothing is silently narrowed, but `compiler/ir.fd` still
maps them to 64 bits internally. The design is proposal 0010 (two-word
values, `stdlib/wide.fd`), not built.

**2g.117 — `fidesc run --max-steps` does not bound waiting tasks.** In the
Rust interpreter a channel or scheduler wait is not counted as a step, so a
livelocked interleave (`tests/bootstrap/test_task_interleave.fd`) never
returns; it once held a `verify.sh --save` run for 15 hours. Run that test
with a wall-clock timeout.

**2g.49 — interpreter OOM flake.** Under memory pressure `fid run` sometimes
stops with `p_malloc: OOM — failed to allocate new arena chunk` (seen on
hex_decode, regex_replace, test_http2_frames); the same run then passes.
Retry before calling it a regression on a loaded CI runner.

### Not re-checked since they were partly fixed

- **2g.82** — function cache: hit and miss images were made identical
  (Nov 21), but a cache hit's `--debug` sections and `fid serve` rebuilds
  were not compared again.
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

**Not bugs:** `test_sqlite` needs libsqlite3 and `examples/minimal_game.fd`
needs SDL2.

More traps (ownership, string and Vec layouts, the debug allocator, the
high-risk files) are in AGENTS.md, "Known Bugs" and "HIGH-RISK FILES".

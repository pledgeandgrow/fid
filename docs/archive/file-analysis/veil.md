# veil.fd

- **Path:** `compiler/veil.fd` — module `compiler::veil`
- **LOC:** 877 (2026-12-04; 742 on Nov 21, 516 on Nov 9). Rust
  `src/veil.rs`: 367.
- **Dec 4:** works. `fid veil d1.fd --output <dir>` (build/r4/fid.exe, a
  two-function program) ran it, printed `Functions: 2/474`, `Lines:
  5/5309`, `Instructions: 17/25261` and the branches never taken, created
  the output directory and wrote `coverage.txt`, exit 0; a missing input
  prints `Cannot read <path>` with exit 1. Findings 1-5 are fixed (below);
  6 holds: the totals and the branch list are mostly core's. `fid test
  --coverage` (CT8) runs a child `fid veil` (main.fd:3272-3280).
- **Nov 21:** finding 1 is fixed (known-bugs 2g.2, Nov 15: the lowering
  freed an uninitialised `var m: M;` from a match payload twice). Finding
  2 no longer holds in the source: `Interpreter_set_debug_hook` now turns
  on coverage recording (`cov_on`), the interpreter records every
  instruction run, and `vl_cover_module` reads it back
  (`Interpreter_cov_count`/`_cov_fn`/`_cov_id`); not re-run here.
  `fid test --coverage` double-freed in `run_with_coverage` when the
  covered program panicked; a fix was written Nov 18 (2g.30: the result's
  payload is lent to `vl_cover_module`), confirmed when
  tests/tooling/test-coverage-check.sh passes. It also imports
  `comptime_eval` and `ast`. Line numbers below are from Nov 9.
- **Role:** the `veil` coverage tool: function / line / instruction
  coverage of one program run in the interpreter, as a text or HTML report.
- **Status:** WORKING (Dec 4 probe): reached from `fid veil` and `fid test
  --coverage`; it counts function, line, instruction and branch coverage
  (the interpreter's `cov_on` recording) and writes the report. Was
  **broken** on Nov 9 (a double free before any report, and 0% always).
- **Re-audited:** 2026-11-09; status, findings and callers re-checked
  2026-12-04.

## Where it is called

| Caller | Line (Dec 4) | What |
|---|---|---|
| `compiler/main.fd` | 34 | `use compiler::veil` |
| `compiler/main.fd` | 366 | `fid veil` → `cmd_veil` |
| `compiler/main.fd` | 3280 | `fid test --coverage`: a child `fid veil` |

Imports: `core`, `vec`, `string`, `compiler::ir`, `compiler::compiler`
(`lower_to_ir_module`), `compiler::interp`.

## What it does

(Line numbers as of Dec 4.)

- `collect_all_coverage` (:277) lists every function, every instruction and
  every `(function, source line)` of the lowered module. The module includes
  core, so the report lists core's functions too.
- `run_with_coverage` (:543) lowers the source with its path, and
  `vl_cover_module` collects the structure, runs `main` in an `Interpreter`
  with coverage recording on, reads back what ran (functions, lines,
  instructions, branch directions) and takes the panic trace.
- `veil_run` (:618) makes the output directory and writes
  `<output>/coverage.txt` or `coverage.html` (default output dir
  `coverage`), checking each write, and returns the text.
- `CoverageData_mark_*` (:221-240) would record what ran; nothing calls
  them (`vl_cover_module` fills the sets from the interpreter's record).

## Findings

### Verified live (2026-11-09, `release/fid.exe` and `s18.exe`)

1. **FIXED (2g.2, 2g.30) — `fid veil` crashes with "Double free" after the
   program runs.** `run_with_coverage` (:543) lends the result's payload
   to `vl_cover_module`; the Dec 4 probe wrote its report. Nov 9 text: Both binaries, on a hello-world and on a struct test: the
   program's output appears, then
   `Panic: Double free` in `Vec_drop` ← `__own_drop_17` ←
   `run_with_coverage` ← `veil_run`. No report file is written; exit 1.
   Cause (reduced in a scratch probe): a local declared without a value
   (`var module: IrModule;`, :301) and assigned from a `match` payload
   binding (:303, `module = m;`) is freed twice when the function ends
   (likely once as `module` and once inside `module_result`; the exact pair
   was not traced). The 15-line repro
   (`var m: M; match r { ResM::Ok(mm) => { m = mm; } … }`) gives the same
   "Double free" under `fid run`; giving `m` an initial value makes it pass.
   This is an ownership bug in `lower.fd` (proposal 0004 assignment
   ownership), hit here first. Workaround in veil: initialize `module` or
   use `m` inside the match arm.
2. **FIXED — coverage is always 0%.** The interpreter records every
   instruction run (`Interpreter_set_debug_hook` sets `cov_on`) and
   `vl_cover_module` reads it back; the Dec 4 probe counted 17
   instructions of 2 functions. Nov 9 text: `Interpreter_set_debug_hook`
   (interp.fd:5593-5595) only sets `debug_mode`, which nothing reads; no
   per-instruction callback exists, so `covered_lines`,
   `covered_instructions`, `called_functions` stay empty and
   `compute_func_counts` (:199) reports `0/N` for every function. The
   comments at :292-297 and :319-321 say so (their line reference
   "interp.fd:2712" is stale; it is :5593 now).
3. **FIXED — a missing input exited 0.** Dec 4: `Cannot read <path>` and
   exit 1 (`veil_run` reads with `read_file`, :621; `cmd_veil` returns 1).

### From code inspection

4. **FIXED — output directory is not created, write not checked.**
   `veil_run` calls `p_mkdir(output_dir)` (:665) and checks each
   `p_file_write` (:669, :676); the Dec 4 probe's new directory was made.
5. **FIXED — `p_file_read` used as `str`.** `read_file` (:621). Nov 9
   text (:342): AGENTS.md rule 25 says
   `p_file_read` is a raw `i64` (0 on failure) and code should use
   `read_file`. It type-checks because `compiler::*` modules are checked
   leniently (a scratch copy renamed out of `compiler::` fails with "cannot
   assign i64 to … str" for the same call in hotreload.fd).
6. **STILL TRUE, LOW — the report covers core.** `collect_all_coverage`
   (:277) walks `module.functions`, which holds every core function the
   program pulls in: Dec 4, a 2-function program reported 474 functions
   and listed core's branches (`Option_is_some line 116`).
7. **Faithful to Rust (unchanged):** the structure walk, `CoverageData`
   shape, the three percentages, and both report generators.

## Fix order

1. Filter core (and runtime) functions out of the report (finding 6).

## Verification state

- 2026-11-09: whole file read. `fid veil` run with `release/fid.exe` and
  `s18.exe` on two scratch programs (both crash as above); nonexistent input
  probed; the double free reduced to a 15-line program under `fid run`.
- 2026-12-04: `run_with_coverage`, `collect_all_coverage`, `veil_run` and
  main.fd's callers read; `fid veil` run on a scratch program and on a
  missing file with build/r4/fid.exe.

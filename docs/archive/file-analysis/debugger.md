# debugger.fd — `fid debug`: interactive source-level debugger

- **Path:** `compiler/debugger.fd` — module `compiler::debugger`
- **LOC:** 2,205 (2026-12-04; 978 on Nov 21, 977 on Nov 9). Rust
  `src/debugger.rs`: 965.
- **Role:** `fid debug <file.fd> [--echo]` (main.fd `cmd_debug` →
  `Debugger_new` / `Debugger_run`): a source-level debugger over the
  self-hosted interpreter. Commands come from standard input, one per line
  (`read_line`; an empty line repeats the last, end of input quits):
  break / delete / info breakpoints, run, start, continue, step, next,
  finish, print, info locals|args|functions|watches, backtrace, list,
  watch, ir, effects, quit.
- **Status:** WIRED and working (Dec 4 probe below). It was dead until
  Nov 21: `fid debug` was wired on Nov 22 (dcbadcf8, TL5) and the stepping
  executor `Debugger_exec_fn` came on Nov 25 (905d756b).
- **Re-audited:** 2026-12-04 (header, the function list, `cmd_debug`, the
  helpers of the Nov 9 findings; one session probed).

## Where it is called

main.fd's dispatch sends `debug` to `cmd_debug` (main.fd:380, :11646),
which reads the file and calls `Debugger_new(source, path)` and
`Debugger_run`. tests/tooling/fid-debug-session-check.sh drives a fixed
session. `fid replay` (CT7, main.fd `cmd_replay`) replays recordings of
`fid run --record` and does not use this module.

Imports: `core`, `vec`, `string`, `compiler::ast`, `compiler::lexer`,
`compiler::parser`, `compiler::interp`, `compiler::ir`,
`compiler::compiler`, `compiler::lower`.

## What it has

- `Breakpoint`, `Debugger`, `Debugger_parse_bp_spec`, add/delete/list
  breakpoints and watches, `Debugger_list_source`, `format_value`,
  `parse_command`, the IR/effects/locals printers (`show_ir`,
  `show_effects`, `print_locals`, `list_functions`).
- The run loop: `Debugger_exec_fn` (:1575) runs the input file's functions
  itself, instruction by instruction, over the interpreter's state, and
  stops through `Debugger_should_stop` (breakpoints by function, line or
  file:line, stepping depth, watches); calls into core, the stdlib or the
  runtime run as one step. `Debugger_prompt` (:1359) and
  `Debugger_prompt_before_run` (:1920) read the commands; values are shown
  through the interpreter's memory (`dbg_value_text`, structs and strings
  included); `Debugger_backtrace` prints frames with arguments and lines.
- `save_trace` / `load_trace` / `replay_trace` (:2044-2173): a text trace
  format; nothing outside this file calls them.
- Dec 4 (FC146, written, not run): the functions of imported modules
  outside the standard library are stepped too, each frame listed from its
  own file (`frame_files`, `Debugger_load_file`); `break <spec> if <cond>`
  and `condition` (`dbg_cond_holds`); `up`/`down`/`frame` over the values
  each caller had at the call (`frame_values`, `sel_frame`); `print p.a.b`
  (`dbg_value_of`). tests/tooling/fid-debug-session-check.sh session 4.

Probe (Dec 4, build/r4/fid.exe): `break add:2`, `run`, `print a`, `bt`,
`continue` on a two-function program stop at line 2 with `add (a = 2, b =
3)`, print `a = 2`, show both frames, and finish printing `5`.

## Findings

### Verified live (probe)

1. **FIXED (by Dec 4) — command and breakpoint parsing never split.**
   `str_find_char` takes a `str` now and compares its first byte
   (:396), so `break main:10` and `print a` split; the probe above uses
   both. Nov 9 text:
   `parse_command` (:299) and `Debugger_parse_bp_spec` (:96) call the local
   `str_find_char(s, ch: i64)` with a string literal (`" "`, `":"`). The
   byte is compared with the literal's address, so nothing is ever found.
   Probe (a `compiler::` module, so it compiles the same way):
   `str_find_char("main:10", ":")` → `-1`; with `58` → `4`. So
   `break main:10` would be one command word `break main:10`, and
   `main:10` would be a function name with line -1. (native_debugger.fd
   and hotreload.fd, which had the same bug, were deleted Dec 3, FC141.)

### From code inspection

2. **FIXED (Nov 22-25) — dead and not a debugger.** It is wired
   (`cmd_debug`) and steps through `Debugger_exec_fn`, its own executor of
   the input file's functions; it needs no per-instruction hook in
   interp.fd.
3. **FIXED — "no stdin in library code".** The prompts read `read_line`
   (:1364, :1924). The comment above `replay_trace` (:2122-2128) still
   says library code has no stdin: stale, `replay_trace` itself only
   prints.
4. **FIXED — the header's claim of a `debug` command** is true now; the
   header (:1-23) lists the commands.
5. **STILL TRUE, LOW — trace format.** `load_trace` (:2070) keeps only the
   fifth word as the value, so a value with spaces is cut; lines with
   fewer than five words are dropped; `str_to_int` has no error path
   (bad numbers become 0). No caller outside this file uses the trace
   functions.
6. **FIXED — `p_file_read` used as `str`.** `load_trace` reads through
   `read_file` (Option) now.
7. **OBSOLETE — type check.** The module is part of every self-build of
   `compiler/main.fd`; `check compiler/main.fd` covers it.

## Fix order

1. Delete or wire the unused `save_trace` / `load_trace` / `replay_trace`
   (`fid replay` has its own format), and the stale stdin comment with them.

## Verification state

- 2026-11-09: header, all function headers, `Debugger_run`, trace code
  read; importers and dispatch grepped; `str_find_char` behaviour probed;
  stubbed type check run.
- 2026-12-04: header, function list, `cmd_debug`, `str_find_char`,
  `load_trace` and the prompts read; one `fid debug` session probed with
  build/r4/fid.exe.

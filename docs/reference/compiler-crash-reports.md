# Debugging the compiler: crash reports, `fid reduce`, stage views

Code: compiler/main.fd. Checks: `tests/tooling/rl20-db7-check.sh`,
`tests/tooling/crash-report-check.sh`.

## `--crash-report`

`fid <command> ... --crash-report` runs the same command again as a child
process with `FID_CRASH_TRACE=1`. The child writes a trace on stderr:

- `[stage] <name>`: front end, lowering, iropt, rules, e-graph, native
  code, C generation, the C compiler, each before it starts (`crash_stage`);
- `[iropt] <pass> <function>`: each mid-end pass and its function (`-` for
  a pass over the whole module; iropt.fd and iropt_me.fd `ime_trace`);
- `[nat] <function>`: each function the machine layer compiles
  (`g_nat_trace`).

If the child panics or dies, the parent prints a report from the last trace
lines: stage, pass and function, the panic message and its first frames,
and the `fid reduce` line that reproduces the failure. `--reduce` runs that
line too. (A crashing *program* is reported by `fid run <f> --crash-file
<path>`, which names the compiler's version and build: see
[incremental.md](incremental.md).)

To test the report, crash on purpose with `FID_CRASH_TEST`: `<text>` panics
at the start of the first stage whose name contains it (`lowering`,
`native`); `iropt:<pass>` panics in that pass on its first function;
`iropt:<pass>:<fn>` on function `<fn>`.

## `fid reduce`

```
fid reduce <in.fd> [-o <out.fd>] [--cmd "<command, {} = the file>" |
           --fails <run|check|ccompile|emit|nat|emit:<target>>]
           [--match <text>] [--timeout <s> | --no-timeout]
```

Removes statements and blocks while the failure stays the same: with
`--cmd`, the command's exit status; with `--fails`, the stage (build or
run), the exit status and the first error or panic line, numbers and paths
blurred.

Each try is a child process with a time limit (default 300 s). A try past
the limit is killed with every process it started (POSIX: a watchdog shell
over `pgrep -P`; Windows: PowerShell `WaitForExit`, then `taskkill /T`) and
counts as the failure `timeout`, kept only when the input itself timed
out, so a hanging program can be reduced too. The reducer prints how many
tries were stopped.

## One function, stage by stage

`fid explain <file> --stages <fn>` (also `fid emit ... --explain <fn>`)
prints `<fn>`:

1. as IR after lowering, iropt, the rules and the e-graph;
2. as machine IR after each machine stage (stderr, `[mir]` lines);
3. as machine code, disassembled by disasm.fd `disasm_bytes` (address,
   bytes, instruction).

The function is found through the image's symbol table: ELF `.symtab`, the
COFF symbols of a `--nat` PE (`nat_pe_symbols`), or a Mach-O's
`LC_SYMTAB` (`macho_disasm`: C's leading underscore, a function ends where
the next symbol of its section starts, first slice of a universal binary).
`fid disasm <Mach-O> [--fn <name>]` uses the same reader.

Other views: `fid dump-ir` (IR as lowered), `fid opt <f> [--fn <name>]`
(IR after the optimizer `emit` runs, `iropt_native`; `FID_IROPT_OFF`,
`FID_IROPT_ON`, `FID_IROPT_STATS` work as for `emit`), `fid dump-mir`
(machine IR after allocation), `fid disasm` (machine code), and in the REPL
`:opt <fn>` (the function after the optimizer, headed by its effects).

## The retired PIR path

Until November 2026 a second native pipeline (PIR L1/L2/L3, its optimizer,
linear-scan allocator, assembly-text code generators and assembler) sat
beside the machine layer; its modules are deleted (llvm-roadmap MI18). Its
commands now mean:

| Command | Now |
|---|---|
| `fid pir`, `fid dump-pir`, REPL `:pir` | exit 1 / a message naming the views above |
| `fid codegen <f> [--target x86-64\|arm64\|riscv\|<triple>] [--fn <name>]` | the machine layer's code by function (as `fid disasm`); the short names are the Linux targets |
| `fid codegen <f> --elf\|--coff\|--macho <o>` | the machine layer's object file (as `fid emit --obj`) |
| `fid codegen ... --peephole` | accepted, does nothing |

`fid build-x86` now redirects to `emit --target x86_64-linux` (FC103);
compiler.fd no longer imports x86.fd, elf64.fd or linker.fd. The source files
remain only until their approved deletion. Checks:
`tests/tooling/mi18-pir-retired-check.sh` (`STRICT=1` fails while a retired
module is still imported), `repl-inspect-check.sh`, `repl-exit-check.sh`.

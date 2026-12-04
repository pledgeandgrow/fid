# Miscompile triage: which layer or pass (OM94)

`scripts/miscompile-triage.py` takes one program that prints the wrong thing
and finds the layer, then the pass, whose switch makes it right. It builds
and runs the program once as it is (the base) and once per configuration of
a matrix that turns one layer or one pass off at a time, through the
run-time switches of [kill-switches.md](kill-switches.md). No compiler is
rebuilt; every configuration is one `fid` build and one run.

    python scripts/miscompile-triage.py prog.fd --fid release/fid.exe --backend emit
    python scripts/miscompile-triage.py prog.fd --fid release/fid.exe --backend nat --jobs 4
    python scripts/miscompile-triage.py prog.fd --fid release/fid.exe --backend ccompile
    python scripts/miscompile-triage.py prog.fd --fid release/fid.exe --backend emit \
        --target aarch64-linux --runner "wsl.exe -e qemu-aarch64 {wslexe}"
    python scripts/miscompile-triage.py prog.fd --fid release/fid.exe --dry-run

## Backends and what each matrix holds

| `--backend` | Code generator | Layers tried, in this order |
|---|---|---|
| `run` | the interpreter | front |
| `ccompile` | C (`--target` for cross C) | front, reach (C pruning and roots, `--fid-opt off`), iropt only under `FID_C_IROPT=1` / `--arg --iropt`, cgen (`FID_C_OFF`), tool (`--cc-opt 0`, `--cc-opt 1`, `FID_C_GC=0`: the C compiler's level and the linker's section GC) |
| `emit` | pe_ir on Windows with no `--target`; nat_ir for a Linux, macOS or FreeBSD target and on other hosts | front, reach (`FID_LOWER_ALL=1`, `FID_PE_PRUNE=0`, `FID_IROPT_OFF=midreach,deadf`), iropt, rules (nat_ir, or pe_ir under `FID_PE_RULES=1`), pe (`FID_PE_OFF`) or nat (`FID_NAT_OFF`) |
| `nat` | `emit --nat`, the machine layer on Windows | as `emit` on nat_ir |

The front layer is every backend's: `FID_MONO_FULL=1`,
`FID_MONO_SHARE_OFF=1`, `FID_CT_FULL=1`, `FID_OWN_MOVE_OFF=1`,
`FID_RC_SLOTS_OFF=1`, `FID_INIT_PRUNE=0`, `FID_SWITCH=off`. Each layer has a
whole-off row (`<layer>-all`) and one row per switch; a last row,
`everything-off`, turns every layer off at once, and when even that is wrong
the bug is not in an optimisation (lowering, the runtime, the library). On
the native backends two more rows, `FID_VERIFY=each` and `FID_VALIDATE=1`,
turn nothing off; their `tv:` and verifier lines, printed under the row,
can name the pass by themselves.

The single-pass lists are read from the compiler's source as
`scripts/switch-check.sh` reads them (`iro_pass_on` minus the opt-in `ime_on`
passes plus those in `IME_DEFAULT_ON`; `ng_on`, `ru_on`, `eg_on`;
`peir_on`; the e-graph families of `eg_rule_named`), so a new pass is in the
matrix at once. `--src DIR` reads another tree: use the one the fid binary
was built from.

## Modes and options

- Layered (default): the whole-off rows run first; only a layer whose
  whole-off row gives the right output is expanded into its single passes.
  `--full` runs every row. `--only REGEX` keeps the rows whose tag matches
  (the base always runs).
- `--jobs N` builds N configurations at once (each in its own directory;
  the verdict is read in matrix order, not in the order they finish).
- `--timeout S` limits each build and each run (600 s by default); a row
  that times out counts as wrong.
- `--keep` keeps the built executables (by default only the logs and outputs
  stay).
- `--env NAME=value` and `--arg ARG` go into every build (base included); a
  list variable (`FID_IROPT_OFF`, `FID_NAT_OFF`, `FID_PE_OFF`, `FID_C_OFF`,
  `FID_EGRAPH_OFF`, `FID_RULES_OFF`) is extended by a row, not replaced.
- `--runner TEMPLATE` runs what was built: `{exe}` is its path, `{wslexe}`
  the same path as WSL sees it, `{py}` this Python. The default runs Windows
  and host executables directly, Linux targets through `wsl.exe -e` (with
  `qemu-aarch64` / `qemu-riscv64` for those targets) on Windows, WASI
  through `node scripts/wasm-run.mjs`.
- `--dry-run` builds nothing: it prints the matrix with each row's
  environment and command and writes the bundle's skeleton.

The expected output is, in this order: `--expected FILE` (compared line by
line, trailing blanks and CRLF ignored; `--expect-exit N`, default 0); the
program's `// Expected output:` block (`// Expected exit: N`; lines compared
without their outer blanks, a line ending in `...` matching any line that
starts with the rest, as `scripts/cross-test.sh` does); else what `fid run`
prints with the same fid. `--backend run` needs one of the first two.

## The bundle

`build/triage/<program>-<backend>-<time>/` (or `--out DIR`):

| File | What |
|---|---|
| `<program>.fd` | the program as triaged |
| `expected.txt` | the expected output, and where it came from in `results.json` |
| `fid-version.txt` | `fid version`'s text, the binary's SHA-256 and path |
| `environment.txt` | the host, Python, and the `--env` variables |
| `matrix.tsv` | one line per configuration: tag, layer, kind, status (`ok`, `wrong`, `build-fail`, `timeout`), exit code, switches |
| `results.json` | the same with every command, environment, time, the first fixing configuration and pass |
| `runs/<tag>/` | `cmd.txt` (build and run commands), `env.txt`, `build.log`, `stdout.txt`, `stderr.txt`, `rc.txt` |
| `repro.sh` | the base build and run (wrong), then the first fixing pass's (right) |
| `log-entry.md` | a row for [miscompile-log.md](miscompile-log.md) "Wrong code" (`M?`, status `open`) and a triage line naming the fixing configurations |

To log it: give the row the next M number, reduce the program
(`scripts/fuzz/reduce.py`), put it in `tests/verify/bugs/` with its `//>` /
`//!` lines (a pass switch for its build is `//@ env: NAME=value`), name it
in the row's "Caught by" column and fill in "How it escaped".

Exit status: 0 when a layer or pass was found, 1 when the base is right or
nothing in the matrix fixes it, 2 on a usage error.

Written Dec 4 and checked with `--dry-run` and a stub compiler only (a
Python script that builds a wrong program unless one given switch is set):
the layered and `--full` modes, `--jobs`, build failures, the `ccompile`
`--cc-opt 0` row, the "nothing fixes it" and "base is right" ends. Not yet
run on a real miscompile with a real fid.

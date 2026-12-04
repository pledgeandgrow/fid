# Optimisation Roadmap — only the code a program needs, and a real C mid-end — finished goals

> Archived Dec 4 2026 from [../optimisation-roadmap.md](../optimisation-roadmap.md): every finished (`[x]`) entry,
> unchanged, with its ID, under the headings it had there. Open and
> partly done goals stay in the live file. IDs cited in code, tests and
> scripts/ci-wiring-check.sh are found here.

## A. Measurement, correctness and budgets (OM1–OM10)

- [x] OM1. A machine-readable size report exists (S).
      Today: sizes are measured by hand with `ls`, `objdump` and ad-hoc Python.
      Done when: `scripts/size-report.py` accepts an executable and generated
      C, emits JSON and Markdown with file size, sections, largest symbols,
      runtime/generated-code split, metadata cost and toolchain, and works on
      PE and ELF.
      Dec 4: validated locally. `scripts/size-report.py` parsed both
      `build/size/bin/pe-om2_print.exe` (228,856 B PE x86-64) and
      `build/size/bin/elf-om2_print` (415,984 B ELF), accepted generated C
      with `--c`, and emitted JSON plus Markdown containing file size,
      sections, symbols, classification split, metadata, C composition and
      toolchain fields.
- [x] OM2. A standard pruning corpus exists (S).
      Today: hello is the only size probe, and even it has two variants.
      Done when: `tests/opt/corpus/` covers print, integers, floats, Vec,
      str, HashMap, file I/O, processes, sockets, threads, tasks, closures,
      `dyn`, FFI callbacks, panics, exports and one medium realistic program;
      each test names the runtime features it expects.
      Dec 4: validated locally. The corpus has 17 programs covering every
      named feature, including `om2_medium.fd`; every file carries a
      `//@ size-features:` declaration. The recorded corpus build has 67
      rows in `build/size/sizes.tsv`; all Windows rows that ran report `ok`
      (Linux rows are recorded as built but not run on this host, and the two
      unsupported WASI socket/process rows are explicit skips).
- [x] OM5. Generated-C composition is measured (S).
      Dec 4: measured from dump-c output only (hello: 1,020 functions defined, 127 reachable; 174 of 176 compiled Fides functions kept only by __p_fns; indirect closure calls are a strcmp chain); the compiler report was then added as evidenced below.
      Today: minimal hello has about 1,346 rough C definitions but only 161
      `__p_fns` entries; the compiler does not report that discrepancy.
      Done when: `--stats` reports lowered, live and emitted functions,
      runtime functions, lines/bytes, strings, trace sites and pruning counts
      without changing output bytes.
      Dec 4: implemented for `dump-c` and `ccompile` in
      `compiler/codegen_c.fd`/`compiler/main.fd`. With the freshly emitted
      `build/om5/fid-om5.exe`, `tests/bootstrap/hello.fd` reports
      `lowered_functions=479 live_functions=175 emitted_functions=175
      runtime_functions=854 lines=28413 bytes=839793 strings=17
      trace_sites=597 pruned_functions=304 pruned_globals=0
      pruned_externs=3 pruned_structs=0`; the line/byte counts match `wc`.
      `tests/tooling/om5-c-stats-check.sh` passed, proving the report fields
      exist and plain versus `--stats` generated C is byte-identical; a
      `ccompile --stats` hello built and ran successfully.

## K. Pruning validation and hardening (OM101–OM120)

- [x] OM102. Strict prototype compilation is gated (S).
      Today: the first pruned hello failed the C compile with implicit declarations
      of `Vec_remove`, `Vec_reverse` and `Vec_truncate`; strictness is currently
      whatever zig cc happens to enforce.
      Done when: corpus generated C compiles with `-Werror=implicit-function-declaration`
      (and `-Wmissing-prototypes` where applicable) in a scripted check on Windows
      and Linux; a failure names the missing symbol and the edge that should have
      kept it.
      Dec 4: `tests/tooling/om102-strict-proto-check.sh` generates the C of every
      OM2 corpus program per target (`fid dump-c --target x86_64-windows` /
      `x86_64-linux`) and compiles it with zig cc under
      `-Werror=implicit-function-declaration -Wmissing-prototypes` — zig ships
      both targets' headers on every host, so the one script is the check on
      Windows and on Linux. First run (`FID=build/om5/fid-om5.exe`): PASS, 34 of
      34 target compiles with zero implicit declarations; the missing-prototype
      warning count is reported per program (27–28, all runtime helpers of the
      single-file amalgamation, so the warning stays non-fatal as the roadmap
      words it). A failure names the missing symbol read from clang's error and
      the edge that should have kept it (the generated-C function whose body
      calls it).
- [x] OM103. The dynamic-edge harness is green on the final compiler (S).
      Today: `tests/tooling/om31-prune-check.sh` is written but has never run against
      a compiler containing the pruning changes.
      Done when: the harness passes end to end: dead function/string absent, live
      string present, `FID_C_PRUNE=0` restores the dead function, and spawn,
      function-reference and trait-object outputs are exactly correct.
      Dec 4: `tests/tooling/om31-prune-check.sh` passed end to end with both
      `build/fc73/fid-fc73.exe` and the freshly emitted `build/om5/fid-om5.exe`
      (`om31-prune-check: PASS`). The runs proved the dead function and its
      string absent, the live string present, `FID_C_PRUNE=0` restoration, and
      the spawn/function-reference/trait-object outputs.

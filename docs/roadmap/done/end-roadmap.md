# End Roadmap — Final-Gate Goals — finished goals

> Archived Dec 4 2026 from [../end-roadmap.md](../end-roadmap.md): every finished (`[x]`) entry,
> unchanged, with its ID, under the headings it had there. Open and
> partly done goals stay in the live file. IDs cited in code, tests and
> scripts/ci-wiring-check.sh are found here.

## Track H — Concurrency

- [x] N9. Source-level debugging of native Windows builds: line tables a standard
      debugger can read (L).
      Done: `fidesc emit -g` writes DWARF v4 sections (`.debug_line` etc.) into
      the PE with per-instruction line tables; `ccompile -g` annotates generated
      C with `#line` to `.fd` sources. Left: same emission in the self-hosted
      `fid` (compiler/*.fd), variable DIEs, verify with gdb/lldb/VS debugger.
      Checked Nov 15: `fid` writes `.debug_line` (DWARF 4) on the three Linux
      targets (compiler/nat_enc.fd nat_debug_line; competitive TL5). For
      Windows, still left in the backend's files: CodeView/PDB or DWARF from
      pe_ir, `#line` in compiler/codegen_c.fd's C, variable locations.
      Nov 16 (not run yet): pe_ir writes DWARF 4 (.debug_abbrev,
      .debug_info, .debug_line) into the PE of `fid emit --debug`/`-g`
      for the input file's functions: gdb and lldb on Windows read it
      (llvm DB3; scripts/pe-dwarf-check.py). Left: a PDB for the Visual
      Studio debugger and WinDbg, variable locations (llvm DB4), checking
      it in gdb/lldb on a Windows host.
      Nov 16: `fid ccompile -g` writes `#line` to the .fd source and builds
      with -g (competitive TL5), so gdb/lldb on a C build shows .fd lines;
      a panic also prints the failing frame's values (complaint CE8). Left:
      pe_ir's CodeView/PDB, variable locations, a check with a debugger.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — pe_dbg_vars_check.sh: 9 passed, 3 failed. --debug builds
      are right (DWARF decoded, pe-dwarf-check, a scripted debugger run
      reads 25 of 25 values, with steps and function breakpoints), and -g
      output and its pe-dwarf-check pass; objdump in WSL reads the
      sections with no warning (the script's own objdump step fails on a
      Git Bash path). Left: -g (optimized) shows wrong values for main's
      locals (total = 0, want 45), and inlined functions' lines have no
      rows; with FID_PE_DEBUG_RA=1 parameters show as optimized out; no
      gdb/lldb session (not installed).
      Nov 21 (c082ee6, 2g.104): `emit -g` reads only the instructions in a function's blocks (peir_dbg_live) — an inst the optimizer detached showed stale slots for main's locals; FID_PE_DEBUG_RA=1 keeps parameters in their slots.
      Nov 21 evening: the PDB leftover is covered — compiler/pdb.fd writes
      a PDB for `emit -g` on the pe_ir and --nat paths (llvm DB3, marked
      done today). Variable locations in optimized builds and a real
      gdb/lldb/WinDbg session stay open.
      Done Nov 29 (the rest moved to cons-roadmap CN88, as decided Nov 29).
      With the fid built from the tree (build/cn-surface/fid-cn4.exe)
      tests/nattools/pe_dbg_vars_check.sh passes 20 of 20: `--debug` reads 25
      of 25 values; `-g` reads 2 of 22 and none wrong (it showed wrong values
      before); FID_PE_DEBUG_RA=1 reads 14 of 25, none wrong; gdb breaks, steps
      and prints the locals of a --debug build, and on the -g build breaks at
      line 29 of the inlined scale with a backtrace naming it; llvm-dwarfdump
      --verify passes. lldb is not installed. Left, in CN88: more variables
      visible in optimized builds.

<!-- archived Dec 7 2026 by scripts/roadmap-archive.py -->

### A. Truth first: bootstrap, CI, release (CN1–CN10) (cons)

- [x] CN7. The bootstrap from fidesc works, or is not offered (M).
      Today: CB8 is open: a `fid` built by `fidesc` needs more than 16 GB
      to self-compile (known-bugs 2g.79), so `bootstrap.sh` falls back to
      `fidesc` only to fail later; part of the ownership lowering was
      ported to `src/lower.rs` on Nov 21 and the wall was not re-measured.
      Done when: either `RELEASE=1 ./scripts/bootstrap.sh` with no stage 0
      pinned completes three stages on a 16 GB machine and the fixpoint
      holds; or the README, AGENTS.md and stability.md say that the Rust
      compiler no longer builds a working `fid` and `bootstrap.sh` stops
      when no stage 0 is pinned instead of falling back. Either way CB8
      closes, in the same commit.

      Dec 4: the fidesc-built corruption is root-caused and fixed
      (56ce03f0): the runtime has required every str to carry its counted
      header since the Nov 22 hardening, but the frozen bootstrap's C
      primitives (p_str_concat, p_to_str, p_sb_to_str, ...) still returned
      raw malloc blocks, so the first temporary drop panicked "a str
      without a string header" — the failure postdates the 2g.79 notes,
      which is why they do not mention it. After the fix a fidesc-built
      binary runs string programs correctly (minimal repros in
      build/tg21); whether the compiler itself now runs is decided by the
      rebuild in flight, and the wall re-measurement is
      build/tg21/run-coldboot-measure.sh.

      Dec 5: closed in the second direction. The corruption classes were
      root-caused one after another, each already fixed in source the
      artifacts predated: the counted-string producers (56ce03f0),
      NULL-passing concat ("|cr" + p_getenv), and the malloc-rename
      recursion — fidesc relies on the textual ordering of its
      `#define malloc p_malloc` against the allocator implementation,
      which `fid split-c` breaks by hoisting every define into the
      header all units share; the first allocation recursed
      arena -> malloc -> p_malloc -> arena to the stack guard. With the
      immune `(malloc)` calls a fidesc-built fid compiles the tree and
      produces working binaries (build/tg21/stage1-clean.exe). But the
      wall re-measurement settled the offer: 14.9 GB in 42 seconds of
      type-checking, still climbing — the frozen lowerer frees a fifth
      of what the current sources allocate, and finishing its drop port
      is not worth it against CN101's chain. `bootstrap.sh` now stops
      when no stage 0 is pinned; README, AGENTS.md and stability.md say
      the Rust compiler no longer builds a working fid; 2g.79/CB8 close
      in the same commit.

<!-- archived Dec 7 2026 by scripts/roadmap-archive.py -->

### H. Developer experience (CN81–CN90) (cons)

- [x] CN84. positioning.md and the feature tables say what is true (M).
      And the README.
      Today: positioning.md's header says its tables are the strategy of
      Aug and Sep, then the tables follow: "Package manager: not yet",
      "Debugger: no debugger", "Doc generator: not yet", "Package
      registry: none", beside a paragraph saying that ark, `fid debug` and
      scribe exist. The stable-1.0.0 gate text requires every guide and
      feature table to match the compiler. AI100 covers its §6 only.
      Done when: the comparison tables of positioning.md are regenerated
      by a script from `docs/reference/features.md` and the compiler, or
      removed with a link to status.md; CI fails when a table cell names a
      feature that has no test; AI100's non-ML rows and VF10's D24 close.
      Dec 4 (written; the script's check run): scripts/feature-tables.py
      regenerates the Fides column of 16 comparison tables in
      docs/reference/positioning.md (the 7 "What Fides Doesn't Do"
      tables and the C, Rust and Zig Developer Experience, Ecosystem and
      Platform Support tables, between `<!-- feature-table: ID -->`
      markers) from the new docs/reference/features.json, where each of
      130 features names its evidence (a test path, a `fid`/`ark`
      command found in main.fd/ark.fd, a stdlib module, a builtin, an
      LSP method); `--check` fails when a ✅/⚠️ cell names no test, when
      evidence does not resolve, or when the tables differ from the
      JSON, and passes now (229 rows); `--report` lists the 19 tables
      not generated. The stale rows were corrected against the tree:
      ark, `fid debug` with DWARF/PDB, `fid doc`/scribe, the registry (a
      git index, ⚠️), fuzzing, PGO, LSP rename and code actions,
      workspaces, feature flags and the stdlib rows; hot reload and
      `persist` became ❌ (`fid watch` only re-runs a command), async "no
      coloring" ⚠️. The header's `fid watch` line, the tooling verdicts
      and the README's line count (about 400K, from counts.md) were
      fixed by hand; Developer velocity went from 9/10 to 7/10 (an
      editorial call to confirm); §6 is left to AI100.
      Dec 7: `python3 scripts/feature-tables.py --check` passes
      (16 tables, 229 rows, 130 features; positioning.md already matches
      features.json) and `--report` lists only 1 table not generated
      (positioning.md:257). CI step added at
      .github/workflows/main.yml so the gate runs on every push;
      validated locally. Remaining: evidence for (or removal of) the
      unreportable head-to-head tables and a test for `fid watch`.


<!-- merged Dec 20 2026 from done/external-roadmap.md -->

## Third-party publishing (from external-roadmap.md)

- [x] **N3. Publish the VS Code extension on the Marketplace** (from
      release-roadmap N3). Done Nov 28 2026: fid-lang 0.1.0 is live on the
      Visual Studio Marketplace
      (marketplace.visualstudio.com/items?itemName=pledgeandgrow.fid-lang,
      publisher pledgeandgrow) and on Open VSX
      (open-vsx.org/extension/pledgeandgrow/fid-lang, the registry VS Code
      forks — VSCodium, Cursor, Windsurf — actually query; the top hit for
      "fid" there on day one). The extension in editors/vscode/ was brought
      up to the language first: the grammar learned raw strings, float
      exponents and the ~25 keywords added since it was written; the dead
      fides-lang.org links became fid-lang.org; snippets, a changelog, the
      brand icon (docs/fid-logo.svg) and an error dialog that points at the
      install docs were added. Left as polish, not part of this goal: the
      Open VSX namespace verification checkmark (the claim issue for
      pledgeandgrow is filed with Eclipse) and the editor-setup page on the
      website, which still says the extension is not published.

<!-- archived Dec 26 2026 manually; scoped to OM93 and OM195 -->

### From optimisation-roadmap.md

- [x] OM93. Every optimization has a proof or validator story (L).
      Today: some native passes have translation validation, rules or SMT
      evidence, but the C-path composition does not.
      Done when: each enabled pass has at least one of targeted semantic tests,
      IR verification, translation validation, rule proof or documented manual
      reasoning; the matrix is visible in docs.
      Dec 26: `scripts/end_om93_matrix.py` derives 261 rows from the current
      mid-end, rules, e-graph, native, PE and C-output pipelines and records
      each row's proof or validation mechanism in
      `docs/verification/optimization-validation.md`. `--write`, `--check` and
      `--self-test` pass; `tests/tooling/end-om93-matrix-check.py` passes 4/4,
      including missing/stale evidence rejection. The matrix records the
      correctness stories, not a claim that every long validation run is green;
      those runs remain owned by their existing gates.

- [x] OM195. Whole-program compile time has a hard regression budget (M).
      Today: compile speed is measured in pieces, but optimization additions can regress end-to-end time unnoticed.
      Done when: a fixed source corpus records parse/check/lower/optimize/codegen/link time; CI fails beyond documented percentage budgets per stage.
      Dec 26: `scripts/compile-gate.sh` measures a fixed hello/hashmap/tasks
      corpus with cold (`FIDES_NO_CACHE=1`) best-of-three runs, records numeric
      total and per-stage times including native image/write stages, and fails
      a stage beyond the documented 10% budget or when a stage disappears.
      Its six-case offline regression fixture passes. A real best-of-three
      comparison saved `build/end-om195-best3/baseline` and passed at the 10%
      limit; a prior one-run comparison failed from timing noise and is not
      used as the recorded result. CI wiring is checked by
      `scripts/ci-wiring-check.sh`.

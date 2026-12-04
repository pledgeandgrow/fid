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

# Own-Backend Roadmap: better than LLVM where we can, different where it pays

> Finished goals (169) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/llvm-roadmap.md](done/llvm-roadmap.md). This file keeps the open and partly done ones.

*Rewritten Nov 7, 2026. The previous version (parts F-1 to I-6, the passes of the
frozen Rust compiler) is in git history: `git show 9c06851:docs/roadmap/llvm-roadmap.md`.
The IDs `src/*.rs` and `AGENTS.md` mention (F-1A, I-2D, ...) refer to it.*

## The bet

We will not out-tune LLVM's -O2 across every program: it has decades of work in
it. We can do three things it cannot, and we already have the start of each:

1. **Compile 10x faster for code within 10–30% of LLVM's** (Cranelift's class),
   with no C toolchain, no assembler and no linker: `fid emit` already encodes
   machine code and writes PE and ELF files itself.
2. **Optimize with facts LLVM never gets**: ownership, second-class references,
   checked arithmetic, effects, and the whole program in one build.
3. **Be trusted without decades of users**: we have LLVM itself as an oracle
   (the C path builds through clang), and a design small enough to check pass by
   pass, rule by rule.

LLVM stays where it is strongest: `fid ccompile` (clang through `zig cc`) is the
maximum-speed tier, and the reference our backends are measured and tested
against.

## What we have built (Nov 7)

| Piece | Where | State |
|---|---|---|
| IR: blocks, single-assignment values, locals in `Alloca`, `inst_at` / `fn_index` tables | `compiler/ir.fd` | no phis, no use lists |
| IR optimizer: inlining of small one-block functions, constant folding, DCE, LICM, dominators | `compiler/iropt.fd` | on the native paths; kill switches (`IRO_LICM`, `iro_pass_on`) |
| Check removal: counted loops, integer ranges | `compiler/checks.fd` | shared by the C and native paths (`PEIR_RANGES`) |
| Windows x64 backend: IR -> machine code, PE writer | `compiler/pe_ir.fd`, `pe_ir_enc.fd`, `pe_ir_stubs.fd` | 7 callee-saved registers, r10/r11 and xmm2–xmm7 for call-free ranges, copy coalescing, loop rotation, instruction selection |
| ARM64 and RISC-V backend: IR -> machine code, static ELF | `compiler/nat_ir.fd`, `nat_enc.fd` | values in x19–x28 / s1–s11 by linear scan over live-range hulls with block liveness; the rest in stack slots |
| Linux runtime on system calls: threads, M:N tasks, futexes, signals, traces | `stdlib/linux_runtime/` | own context switch (`nat_ctx_swap`) |
| C path through clang | `compiler/codegen_c.fd` | LLVM quality, the oracle |
| Old PIR path (L1–L3, its optimizer and allocator) | `compiler/pir.fd`, `opt.fd`, `regalloc.fd`, `codegen_x64.fd` | not used by `fid emit`; `build --native` crashes |
| **Since Nov 8–9:** machine IR, one allocator (IPRA, checker), x86-64 Linux target, debug sections | `compiler/nat_ir.fd`, `nat_enc.fd` | AArch64, RISC-V, x86-64 Linux; suite 273 / 271 / 272 of 317 (Nov 9) |
| **Since Nov 8–9:** IR verifier, rules, e-graph and load forwarding | `compiler/irverify.fd`, `rules.fd`, `egraph.fd` | on the native Linux path; `FID_VERIFY=1`, `fid test-rules [--smt]` |
| **Since Nov 8–9:** encoder oracle, pass matrix, SMT proofs | `scripts/enc-oracle.py`, `pass-matrix.sh`, `rules-smt.sh` | 1,181 forms, 0 mismatches; all 108 rule obligations proved by z3 |
| **Since Nov 9:** Windows x64 on the machine layer (opt-in `fid emit --nat`), line tables | `compiler/nat_ir.fd`, `nat_enc.fd`, `stdlib/linux_runtime/win.fd` | a PE with imports, the Linux runtime over kernel32; 301 of 338 suite tests; `.debug_line` on Linux |
| Reference escape check (references are second-class) | `compiler/escape.fd` | a language rule, not yet used by the optimizer |

**Audit notes (Nov 9, from reading every module; details in
docs/archive/file-analysis/):** the table above is from Nov 7–9 and lags the code
in these places.
- iropt.fd has about 20 passes, not 4: module passes inline, gconst (on)
  and inline2, envtrim, ipcp, spec (opt-in); per function fold,
  branchfacts, sccp, promote, devirt, dce, tailcall, gvn, licm (on) and
  the iropt_me passes, simplify, branchfold, dse (opt-in); deadf is opt-in.
  `FID_IROPT_OFF` / `FID_IROPT_ON=name|all` are the switches: there is no
  `--no-pass` flag (ME5), and `iro_time` does not time devirt or the
  module passes. Not run on the C path.
- WP7 (envtrim) is written and opt-in since the evening of Nov 9 (a
  caller still passes the trimmed environment slot); WP14 (specialize) is written, opt-in;
  WP15 (deadf) and WP10 (read-only call merging, `FID_RULES_ON=readcse`)
  are opt-in now, and WP10 misses a write after the call in a loop body;
  WP5 never takes effect (the only indirect-call target comes from a load);
  WP8 and WP17 have uncommitted code (WP8 never fires; Nov 16: it does
  now, ng_leaf_ok); WP20's facts
  writer and reader disagree on the effect format. (Nov 15: the WP10 loop
  write and the WP20 format are fixed, and WP9/WP10 see callees'
  effects transitively; see the track. Nov 17: WP7, WP14 and WP15 are on by
  default, `FID_IROPT_OFF=envtrim/spec/deadf`; WP10 since OP25,
  `FID_IROPT_OFF=readcse`.)
- ME13 and branchfacts treat float compares like integer ones (wrong for
  NaN); ME14/SCCP folds narrow integer types with 64-bit arithmetic, so a
  narrow overflow panic is lost (known-bugs 2g.11, 2g.12).
- The machine layer is also x86-64 (Linux and `--nat`), its pool includes
  caller-saved registers with IPRA, and `ng_regalloc` remains for
  `FID_NAT_OFF=mir`. rules and the e-graph run on `--nat` Windows too.
- The old PIR path is still used by `emit --boot`, `codegen` and
  `build --native` with the default target (which panics in
  `pass_jump_thread`, not `pass_dse`).
- LF1: lower.fd now sets `borrow_kind` on reference parameters
  (uncommitted, Nov 9).

The cost of today's shape: `pe_ir` and `nat_ir` lower the same IR twice, with
two register allocators, two call lowerings and two sets of overflow-check
sequences. Every improvement is written twice, or only once.

## How the five ideas work

**1. One machine layer, thin targets.** Between the IR and the encoders sits a
machine IR (MIR): per function, blocks of machine-level instructions over
virtual registers, with target-neutral operations (add, compare-and-branch,
load, store, call, return) and target-specific ones where a target has
something better. One lowering IR -> MIR implements the language's semantics
(checked arithmetic, narrowing, struct copies, calls, panics) once. After it,
everything is shared: liveness, the register allocator, frame layout, the call
convention lowering, the peephole pass, block layout. A target supplies a
description (registers, classes, which are callee-saved, the call convention),
instruction selection rules (MIR patterns -> its instructions) and its encoder.
x64, AArch64 and RISC-V become three thin directories. Cranelift's VCode and
regalloc2 are the model; we write ours in Fides.

**2. Rules instead of fifty passes.** First real SSA: mem2reg turns locals into
values with block parameters (no phi nodes). Then an e-graph mid-end: each
function's pure values go into an e-graph, rewrite rules add equal forms
(`x + 0 = x`, `(a + b) - b = a`, `x * 2 = x << 1`), and extraction picks the
cheapest. CSE and GVN fall out of the e-graph's hash-consing; constant folding is
a rule; LICM is where extraction places a value (Cranelift's "aegraph" keeps the
side-effecting skeleton fixed and lets pure values float). A rule is small and
can be tested on its own: by random inputs, and by an SMT check of `lhs == rhs`.

**3. The whole program.** A build sees every function. Compile bottom-up over the
call graph and each function's real clobber set is known before its callers are
compiled: a caller keeps values in registers the callee never touches
(interprocedural register allocation). Internal functions need no ABI: they take
arguments where the caller has them. Effects say which calls are pure: those
are values like any other in the e-graph, merged and hoisted.

**4. The language's guarantees.** A `&mut` reference cannot alias anything else
live, a reference cannot escape (escape.fd proves it), an owned value has one
owner: alias analysis is a lookup, not a guess. Checked arithmetic plus range
analysis decides which checks can never fire. A value that never escapes its
function can live on the stack, or in registers.

**5. Compile speed as a feature.** No text anywhere between source and bytes;
functions compile independently once the IR exists, so in parallel; each
function's machine code is cached by a hash of its IR and of what it calls, so a
one-line edit recompiles one function and relinks in memory.

## Reading the goals

`[x]` done, `[~]` partly done, `[ ]` not started. Size: S (a day or two), M (a
week), L (several weeks), XL (months). Each goal names where it lands.

---

## Track MI — One machine layer (30)

- [~] MI5. One lowering IR -> MIR for every language rule now written twice in
      `pe_ir.fd` and `nat_ir.fd`: checked add/sub/mul, narrowing, MIN / -1,
      division by zero, struct copies, closures, dyn calls, print routing (L).
      Nov 8–9: one lowering for the three Linux targets; `pe_ir.fd` keeps its own
      until MI14.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      failed — nothing of the Windows half is done: pe_ir is still the
      Windows default (main.fd sets nat_win only with `--nat`) and there is
      no `--pe` escape hatch. On a 75-program sample `--nat` matches or
      beats pe_ir (72 same, 3 where it fixes pe_ir, 0 differ). Left: the
      full x86_64-windows vs x86_64-windows-pe comparison, then the switch.
      Nov 22: absorbs MI7 (call lowering — `ng_gen_call_std`/`ng_load_args_i`
      on every machine-layer target; mi7_call_parity 19 same, 0 differ);
      MI8 (frame layout) is done. What is left of all three is the same
      thing: the pe_ir half, retired under MI17.
      Nov 27 (night): the whole-suite comparison was run
      (`tests/nattools/mi5_nat_peir_check.sh` with release/fid-v27.exe, a
      copy of the fid-dev of Nov 25; 1,331 programs; build/verify-nov27/).
      The first pass ran beside other sessions' builds and two heavy runs
      of this one: its 27 "machine-layer only build failures" were "out of
      memory" and 48 programs were never reached (the shell's fork limit),
      so every program not "same" was built again on its own, the last 27
      one at a time. Result: 1,287 print the same on both backends (1,285
      by the script; test_alloc_owner_return's interpreter run timed out
      and its two native outputs are identical, test_deref_minimal panics
      the same way on both and only the message differs); pe_ir is wrong
      and `--nat` right on 6 (test_asm_pe, test_float_text_long,
      test_span_double_free, test_stdlib_repaired, test_vec_sized_layout,
      and test_read_line_long, where pe_ir hangs: BG250); `--nat` is wrong
      on 6 (the four f32 programs of BG165, in flight; test_fix_fnval_c_ptr:
      BG248; bench_sleepers: BG249); only pe_ir builds 5 (BG251); only
      `--nat` builds 4 (pe_ir lacks cbrt, hypot, p_string_from,
      p_string_substring, p_volatile_load16 and p_volatile_store16);
      neither builds 21 (16 the checker rejects, among them five @secret
      errors inside stdlib's quic module and a thread-safety error in
      stdlib/parallel; four that need p_volatile_load16/store16 on either
      backend; test_uefi_hello); 2 are another session's unfinished tests
      (BG183, BG159). The gate (no differ, no machine-layer-only build
      failure) does not pass: 6 and 5, all real. pe_ir is still the
      Windows default. Still partly.
      Nov 27 (day): no new comparison. Four of the six programs `--nat`
      gets wrong were BG165, fixed in the Nov 27 batch; BG248, BG249 and
      BG251 are the other session's. Re-run
      tests/nattools/mi5_nat_peir_check.sh once they close.
- [>] MI7. One call lowering: arguments to registers and the outgoing area,
      `__env`, varargs spawns, results; parallel moves solved once: merged
      into MI5 (Nov 22). Done on every machine-layer target (mi7_call_parity
      19 same, 0 differ); the pe_ir remainder tracks in MI17.
- [~] MI9. Struct values as several MIR values when small (scalar replacement at
      the machine level), memory otherwise (M).
      Nov 22 audit: `ng_rr_plan`/`ng_rf_promote` already keep eligible
      one- and two-word struct results and copied result slots in MIR vregs;
      `test_natabi_retregs.fd`, `test_natabi_retfwd.fd`, and
      `test_natabi_optmatch.fd` cover those paths. Left: general scalar
      replacement of small local structs that are not returned through the
      direct-call result-slot path. Keep partial.
      Nov 27 (day): not touched. Left as written: general scalar
      replacement of small local structs that are not returned through the
      direct-call result-slot path (nat_ir.fd, a design piece of the
      machine layer). Another session edits nat_ir.fd this afternoon (debug
      info, call lowering).
      Dec 24 focused slice: iropt_me's existing SRA already scalarizes local
      structs and fixed arrays, including whole-local copies, so no duplicate
      machine-level pass was added. tests/midend/sra.fd now also covers a
      loop-carried three-word struct and an f32 pair. Its FID_VERIFY=1 native
      x86_64-windows run matched all twelve expected lines, including
      "struct loop 71" and "struct float 6.75". This is current-source unit
      validation, not a rebuilt-compiler or all-target gate; arbitrary
      machine-local aggregates and the full suites remain. Still partly.
- [~] MI14. Port Windows x64 to MIR, keeping every optimization `pe_ir.fd` has
      (coalescing, rotation, xmm values, selection) as MIR passes or rules (XL).
      Nov 9: Windows x64 runs on the MIR, opt-in (`fid emit --nat`; pe_ir stays
      the default and was not touched): the x86-64 selection and allocator of
      MI15, a PE with its import table (`nat_pe`, NATFIX_RVA32), Win64 calls
      through one thunk (`nat_win_call`: rbx and r12–r15, the allocated
      registers, are callee-saved there too), TLS in a TlsAlloc slot, the
      TEB's StackLimit per task context. The runtime is the Linux one with its
      system calls mapped onto kernel32 / ws2_32 / bcrypt (win.fd). Suite: 301
      of 338 match the interpreter (304 with the `pe_sh` hook platforms added).
      Measured against pe_ir (best of 3, Nov 9): fib 1400 / 1598 ms, loop
      4018 / 13043, sieve 485 / 1003 (3537 before), hashmap 1450 / 2568,
      float loop 642 / 1364. Closed since: inline `Vec_len/get/set/push`
      (`vecinline`, on every target), checks.fd's unchecked operations
      (`unchecked`), RA5, RA6, RA8, RA18's first step, division panics with
      " at line N" (`panicline`). The runtime conditions (platforms, RT9,
      RT13, RT15): a task yield 252 ns (pe_ir 243), a task's stack overflow
      "Panic: Stack overflow" with status 1 (the TEB stack fields travel
      with nat_ctx_swap, the guard a PAGE_GUARD page), 200 echo clients.
      pe_runtime retires with pe_ir (agreed with platforms). Left before the
      default switches: the speed gap above (an xmm register class,
      splitting at calls, cheaper calls), RT11's epoll over AFD (platforms,
      in win.fd), PDB (DB3).
      Nov 16 (nat side, not measured): cheaper calls — frameless leaves
      (WP8 fires now), sibling calls as jumps (OP13, `ng_tail_at`), struct
      results of two words in registers (ME27). Left: the xmm register
      class (f64 values live in general registers and move through
      xmm0/xmm1, `xmmcache`) and splitting live ranges at calls (RA2/RA4:
      ranges are hulls; a value live across a call takes a callee-saved
      register for its whole range) — both changes to ng_mir_alloc's
      design, not attempted without a build to measure them.
      Checked Nov 16: the COFF symbol table of `--nat` images (the
      equivalent of pe_ir's `pe_append_coff_symbols`) is there: nat_enc.fd
      `nat_pe_symbols`, called from nat_ir.fd for every placed function
      unless `FID_NAT_OFF=debug`; scripts/nat-tools-check.sh compares the
      two images (not run yet).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — floats in float registers on `--nat` by default (180 ranges;
      `FID_NAT_OFF=winfregs` turns it off), machine_fregs_check 0 failures,
      machine_mi14_check 34 ok and 1 failure (test_machine_simd fails the
      allocation check, argument register). `--nat` is still slower than
      pe_ir: loop 6635 vs 2274 ms, sieve 1381 vs 501, hashmap 2340 vs 1622
      (fib and bench_float faster). Left: the checker failures, speed, the
      suites with winfregs/splitfloat.
      Nov 21: 2g.88 fixed (see RA3) — the checker's rejection of argument-register hints on x86-64 was its own miss.
      Nov 27 (night): the speed comparison, tests/nattools/mi14_bench.sh
      with release/fid-v27.exe (a copy of the fid-dev of Nov 25), on a
      quiet machine (load 14%, 17 GB free): wall-clock ms, best of 3,
      `--nat` / pe_ir. fib 686 / 666 (0.97); loop 1580 / 3692 (2.34);
      sieve 260 / 925 (3.56); hashmap 1651 / 1397 (0.85); bench_float
      640 / 656 (1.02); every output equal. `--nat` is faster on fib and
      hashmap and slower on the counted loop and the sieve, as on Nov 21
      (then 6635 / 2274, 1381 / 501, 2340 / 1622: all three slower). With
      the same compiler: mi7_call_parity.sh 13 same, 0 differ (one re-run
      after an out of memory under load); machine_mi14_check.sh 25 ok and
      10 fail, machine_fregs_check.sh 21 ok and 4 fail. Of those 14, 7
      are the two scripts taking `wsl.exe` on PATH for a working WSL
      (this machine has no distribution), 1 a disassembly pattern that
      counts the scratch registers of a runtime `round` routine, and 6
      one expectation: that the splitter keeps `around` on all four
      targets, which it declines (cost 13780 -> 13780) while every
      output is right. Left: the default switch (the loop and the
      sieve), those three stale expectations, the suites with
      winfregs/splitfloat. Still partly.
      Nov 27 (day): the three stale expectations were the gate's, and are
      fixed (f10eb6a1). With release/fid-night.exe (the build of 11:30):
      machine_mi14_check.sh 33 ok, 0 fail; machine_fregs_check.sh 25 ok, 0
      fail. `around` is no split candidate on any target since RA18's
      callee-saved float registers; `between` is, and the gate checks it
      now: 11 pieces kept on x86-64 and `--nat` (cost 2637 -> 1741), 10 on
      AArch64 and RISC-V, 13 values spilled against 22 with
      FID_NAT_OFF=splitfloat (7 against 17). The 7 WSL failures were
      wsl.exe on PATH with no distribution. Left: the default switch (the
      loop 2.34x and the sieve 3.56x slower on `--nat`), the suites with
      winfregs/splitfloat. Still partly.
      Nov 27 (day, evening): the whole suite on `--nat` Windows beside
      pe_ir (2,056 programs, the -O2 build of 16:19): 38 fail on both (the
      suite's own on these backends) and 7 on `--nat` only. Three need
      bare-metal builtins the machine layer's Windows target lacks
      (test_mmu, test_boot, test_bare_paging: "not available in native
      Windows executables") and one a link to p_idt_set_entry
      (test_os_gaps): BG251. In three the backends disagree and neither is
      on the bugs roadmap: test_asm_pe (pe_ir exits 1, `--nat` 0),
      test_shape (both exit 1, `--nat` prints nothing),
      test_lib_audio_mixer (pe_ir exits 0 with its output, `--nat`
      0xC000041D, an unhandled exception). Logs: build/llvm19/suite-on.raw.
      Nov 27 (night, 23:10 run): the two legs of the chain of the 19:10
      run, the whole of tests/bootstrap on `--nat` Windows beside the
      default leg (release/fid-night.exe, the -O2 build of 16:19).
      FID_NAT_OFF=winfregs: 2,032 of 2,099 pass and 30 files fail that
      the default leg passes (2,043 of 2,056). In the leg all 30 "do not
      compile" and are one range of the list, test_bg396 to
      test_verify_legacy_print_types (17 test_verify_bm_* among them):
      a window in which another session edited the tree, it seems. Built
      again on their own at 23:10, with the same switch: 30 of 30 pass.
      FID_NAT_OFF=splitfloat: 2,055 of 2,122 pass and 30 fail that the
      default leg passes; on their own 18 pass (test_std_modbus to
      test_std_objc, one range of the list again) and 12 are another
      session's uncommitted expected-fail tests (BG296, 332, 333, 373,
      417), which fail with the default switch too, 0 of 12: they wait
      for its fixes and are no result of this goal. So once each is
      built on its own, no file fails with a float switch off that the
      default `--nat` run passes; the 37 the default leg fails, both
      legs fail (python build/llvm19/suite-diff.py nat natwin natsplit;
      logs build/llvm19/suite-nat*.raw, suite-re-*.raw). Left: the
      default switch (the loop 2.34x and the sieve 3.56x slower on
      `--nat`). Still partly.
- [~] MI16. A macOS AArch64 target: the AArch64 selection and a Mach-O writer
      (release F7) (L).
      Nov 15 (verified in code; release-roadmap F7): `fid emit --target
      aarch64-macos|x86_64-macos` runs the machine layer's selection and writes
      a PIE Mach-O (`nat_generate_macho`, `compiler/nat_enc.fd` `nat_macho`:
      dyld rebases, libSystem binds into a GOT, an ad-hoc code signature), the
      runtime over libSystem in `stdlib/linux_runtime/darwin.fd`. Left: running
      it on a Mac (`.github/workflows/macos-native.yml`), and F7's open runtime
      parts (errno, directory listing, sockets, process spawn, signals).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919): not
      checkable here — darwin.fd now translates recvfrom/accept peer
      addresses and implements sysinfo, and macos_udp_check passes at link
      level (both macOS targets bind _recvfrom, _sysctlbyname); udp_peer.fd
      is right on x86_64- and aarch64-linux, which do not reach darwin.fd.
      Running it needs a macOS host. Left: that run, recvfrom/sendto with an
      address on `--nat` Windows, the macos-native.yml step.
- [~] MI17. Retire `pe_ir.fd`'s and `nat_ir.fd`'s own lowerings once their MIR
      ports match on the whole suite (M).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — pe_ir computes float `%` now (x87 FPREM, exact fmod):
      test_float_rem_exact is right on run, ccompile and `--nat`, 10 of 11
      on pe_ir (an f32 result cast `as i64` gives i64::MAX there);
      mi5_nat_peir_check on a 75-program sample: 72 same, 3 where `--nat`
      fixes pe_ir. Left: that pe_ir bug, the full-suite comparison, then
      retiring the lowerings (pe_ir is still the default).
      Nov 21 (5fb5516, 2g.95): pe_ir's ConstFloat for F32 emits `p_f32_to_bits(value)` — it stored the f64 pattern's low 32 bits (0.0 for 2^63), which sent the saturating `f32 as i64` check to i64::MAX/MIN.
      Nov 22: this also retires the pe_ir halves of MI5, MI7 and MI8 — the
      only piece left of the three. Release-roadmap D13's open pe_ir work is
      bounded by this goal: a retired lowering does not need it.
      Nov 22 check (fid-dev): mi5_nat_peir_check on an 8-program subset:
      5 same, 3 differ. Re-check Nov 22 under fid-nov22 (1fee238 frame-slot
      fix): all three now match `run` — the differs were 2g.115, verified
      fixed. The gate is clear; what remains is the full-suite comparison,
      then retiring the lowerings (pe_ir is still the default).
      Nov 27 (night): the full-suite comparison is done (MI5's note of that
      day): `--nat` is at least as good as pe_ir everywhere but for BG165
      (in flight), BG248, BG249 and the five gaps of BG251. Left: those,
      then retiring the lowerings (pe_ir is still the default). Still
      partly.
      Nov 27 (day): not touched; the lowerings are retired once MI5's
      comparison is clean, and that waits on BG248, BG249 and BG251
      (another session's). mi5_nat_peir_check.sh was not run again on the
      -O2 build of 16:19, release/fid-night.exe.
- [>] MI20. Machine code primitives for the runtime already exist per target
      (`ng_gen_primitives*` in `nat_ir.fd`, the stubs of `pe_ir_stubs.fd`); move
      them behind one interface: merged into MI19 (Nov 22). The interface is
      done; what remained open — the primitives in MIR — is MI19's goal.

## Track RA — One register allocator (20)

- [~] RA1. Today: `nat_ir.fd` allocates callee-saved registers over live-range
      hulls from block liveness; `pe_ir.fd` has its own allocator with
      coalescing and call-free ranges. Replace both with one allocator on MIR (L).
      Nov 8: one linear-scan allocator for the three Linux targets
      (`ng_mir_alloc`); pe_ir keeps its own.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — `FID_PE_OFF=ra` builds pe_ir without its allocator:
      test_pe_ra_off is right both ways (images 158,963 vs 218,867 bytes),
      ra1_pe_ra_off_check on 117 programs gives 114 same, 0 differ (1
      out-of-memory build). Left: deleting pe_ir's allocator, which waits
      for MI17 and the Windows default.
      Nov 27 (day): the gate was not run to its end. Two attempts were
      stopped, one when the machine ran out of commit, one when five jobs
      side by side made it crawl. tests/nattools/ra1_pe_ra_off_check.sh
      takes the interpreter's output of each of its 137 programs as the
      reference, and some of them run minutes there. Left: the gate on the
      -O2 build of 16:19, release/fid-night.exe, then deleting pe_ir's
      allocator (MI17, the Windows default).
      Nov 27 (day, evening): tests/nattools/ra1_pe_ra_off_check.sh with the
      -O2 build of 16:19: 137 programs, 132 same, 0 off-fixes, 0 off-only
      build failures, 4 built neither way
      (test_frontend_comptime_if_assign, test_machine_selfhost_rt,
      test_std_regmap, test_std_svd: plain `fid emit` does not build them
      either way, as in the whole-suite run); the switch takes effect
      (test_pe_ra_off's image differs; 25.9 MB of images with the
      allocator, 36.6 MB without). One DIFF in the first pass,
      test_lowering_async_generic_task: a task program whose lines change
      order, or mingle, when the machine is loaded (both exit 0; the same
      three times out of three on its own, with and without the allocator,
      and it passes in the whole-suite run). The gate now builds and runs
      such a program once more on its own before it counts it. Left:
      deleting pe_ir's allocator, which waits for MI17 and the Windows
      default.
- [~] RA9. Second-chance or backtracking allocation in the style of regalloc2 /
      LLVM's greedy, behind a switch, compared with linear scan (XL).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — the greedy allocator (`FID_NAT_ON=greedy`) passes
      FID_VERIFY=1 on x86-64, AArch64, RISC-V and `--nat`, greedy_unit
      12/12, and 14 benchmarks print what linear scan's print at 0.85–1.14
      of its time. It is not consistently better (AArch64 main spills
      214 -> 236), and machine_batch12's per-function checks fail (the
      functions are inlined). Left: the full suite, greedy_compare.sh.
      Dec 24: tests/nattools/greedy_unit.fd adds `multi`: a shorter, heavier
      incoming range overlaps two light adjacent ranges sharing the last
      available register, forcing both to be evicted, requeued and spilled.
      The FID_VERIFY=1 native x86_64-windows test passed full/evict/multi/
      touch/random on all three target descriptions (15 lines); no allocator
      source change was needed. The full suite and performance comparison
      remain. Still partly.

## Track TG — Thin targets: selection and encoders (20)

- [x] TG5. A disassembler for our own output (`fid disasm`), table-driven from the
      same encoder descriptions, so the two cannot drift (L).
      Nov 16: compiler/disasm.fd decodes what nat_enc.fd (and nat_ir.fd's raw
      words) emit on x86-64 (prefixes, REX, VEX BMI2/FMA, ModRM/SIB/rip,
      ALU, shifts, mov/lea/movzx/movsx, setcc/jcc, SSE2/4.1), AArch64 and
      RISC-V 64 (with Zba/Zbb), anything else as `.word`/`.byte`;
      `fid disasm <file.fd> [--target <t>] [--fn f]` (no file written),
      `fid disasm <ELF or PE>` by symbol, `--raw --arch <a>`.
      scripts/disasm-check.sh compares it with llvm-objdump (x86-64:
      instruction boundaries; AArch64/RISC-V: no word left undecoded).
      Nov 17: the table is done: compiler/disasm.fd "The encoding forms:
      one table" (docs/reference/image-writer.md), checked by
      tests/nattools/enc_table_unit.fd; scripts/disasm-check.sh now pads
      with nops for llvm-objdump (tests/nattools/disasm_pad.py) and sends
      each listed instruction back through clang's assembler.
      Left: nat_enc.fd's encoders reading the same table (the EFW_*
      constants) instead of their own constants.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — compiler/disasm.fd decodes from one table (enc_table_unit
      ok); disasm-check: x86-64 instruction starts agree with objdump,
      AArch64 and RISC-V round trips all ok, but the x86-64 round trip fails
      on 3 tests (`shl rbx, 1` emitted as C1 /n 1 reassembles as D1 /n).
      Left: nat_enc.fd's encoders still use their own words (no EFW_ use),
      and that round trip (emit D1 or accept the alternative).
      Nov 22: the round trip half done — x64_shift_imm emits the D1 /ext
      form for n == 1 (one byte shorter, the canonical form clang gives
      `C1 /ext 1` back as); disasm already decodes D1. Validated with a
      built -O0 fid: enc-oracle 1192 forms 0 mismatches, and a 40-step
      shift loop prints the same on pe_ir, --nat and the interpreter.
      The EFW_ unification is still open (nat_enc.fd uses its own
      constants, disasm.fd has all 411 EFW_ references).
      Dec 24: image disassembly now filters symbols before making code
      extents. ELF accepts STT_FUNC, plus STT_NOTYPE in an SHF_EXECINSTR
      section, and excludes sized STT_OBJECT data. PE/COFF accepts only
      section 1 (.text), type 0x20 symbols and skips auxiliary records.
      The new tests/nattools/disasm_image_unit.fd constructs synthetic ELF
      and PE images covering accepted functions and labels, rejected data
      symbols, whole-image listings and named lookups. A native pre-fix run
      failed exactly five checks: "ELF object symbol is not disassembled",
      "ELF object lookup reports no function", "COFF non-function .text
      symbol is not disassembled", "COFF symbol outside .text is not
      disassembled", and "COFF data lookup reports no function". The
      post-fix native x86_64-windows run exited 0 with "disasm image symbols
      ok". The native enc_table_unit run printed "table ok", "a64 ok" and
      "rv64 ok", then exited 1 with "no row `bt {rm}, {ib}`": the checked-in
      test requests that row while the checked-in table has
      "bt {rms}, {ib}"; that template mismatch is in unchanged code.
      No llvm-objdump comparison was run because it was unavailable. The
      encoder-side EFW_ unification remains open; nat_enc.fd was not touched.
      Dec 24 (later): the encoder side is now shared too. The 174 EFW_ fixed
      words moved unchanged into dependency-free compiler/enc_forms.fd, imported
      by both disasm.fd and nat_enc.fd; nat_enc's AArch64 and RISC-V encoders
      consume those constants (including derived alias, shift, load/store,
      branch, floating-point and atomic forms), while rv_r/rv_i/rv_s retain
      their public API for nat_asm.fd. A static comparison against HEAD's
      decoder table found all 174 names and values identical. The native
      x86_64-windows FID_VERIFY=1 enc_table_unit run prints "table ok", "a64
      ok", "rv64 ok" and "x64 ok" and exits 0; the test now covers sh1add,
      sh2add and sh3add and uses the table's canonical "bt {rms}, {ib}" row.
      The first run caught and fixed an incorrect sh2add refactor before the
      green run. disasm_image_unit also builds natively with FID_VERIFY=1,
      prints "disasm image symbols ok" and exits 0. This closes the remaining
      EFW_ unification; the earlier x86-64 shift round-trip fix and decoder
      image checks are unchanged. No llvm-objdump rerun was available here.
- [~] TG11. SIMD as MIR vector operations: SSE2/AVX2, NEON, RVV, for the `simd`
      module and loops the vectorizer picks (XL).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — vector values get frame slots (the vectorizer spills to 4–6
      vector slots), stdlib/simd.fd has the integer intrinsics,
      enc-oracle-tg11 113 forms 0 mismatches, the sse/avx2/neon/rvv images
      are right when run by hand. Left: test_machine_simd case_n fails the
      allocation check on every x86-64 target under FID_VERIFY=1, the pe_ir
      build of test_simd_i64 crashes in its wrap section, reductions (red6,
      redk) are not vectorized.
      Nov 21 (5fb5516): the test_simd_i64 crash the check hit (2g.96) was an itoa scratch buffer under saved r14 in pe_ir_stubs, not SIMD codegen — fixed; the sse/avx2/neon/rvv images were right.
      Nov 27 (day): with release/fid-night.exe (the build of 11:30)
      test_machine_simd builds clean under FID_VERIFY=1 on x86_64-linux,
      `--nat` Windows and pe_ir (the allocation-check failure of Nov 21 is
      gone, 2g.88), and the pe_ir image of test_simd_i64 prints its
      expected lines (2g.96). Left: the reductions (red6, redk) are not
      vectorized, and the vectorizer's loops as MIR vector operations.
      Still partly.
      Nov 27 (night, 19:10 run): tests/nattools/vectorize_spill_check.sh
      with the -O2 build of 16:19: 32 ok, 6 fail, 12 skip (no runner here
      for the Linux images). The gate looked its loops up by function name;
      the Nov 27 inliner takes small functions whole, so wide, splats and
      deep sit inside their caller `one`: the gate follows them now
      (8f7a96af). Then wide, splats and many are vectorized through spill
      slots on SSE2, AVX2 (wide's vectors are 32 bytes), NEON, RVV and
      `--nat` Windows; deep stays scalar (more than 16 homes); with
      FID_NAT_OFF=vzspill and with FID_NAT_OFF=vectorize every loop stays
      scalar; `fid run` and ccompile print the expected lines. The 6
      failures are one gap, the reductions red6 and redk: "not vectorized:
      an instruction the vectorizer does not handle" on the five targets
      (the Nov 25 compiler prints the same lines). Left: those reductions
      in the vectorizer (nat_ir.fd, another session's file), then the
      vectorizer's loops as MIR vector operations.
      Dec 24 (later): the rejected instruction is GetElemPtr from iropt's
      inlined Vec.get, not the reduction arithmetic. nat_ir now recognizes
      that pointer plus its Load/Store as the equivalent element access,
      with the same counter, invariant-Vec and 8-byte-element restrictions;
      tests/nattools/vectorize_inline_unit.fd covers get, set and a
      non-counter rejection. Its native FID_VERIFY=1 run prints "vectorize
      inline ok". The installed fid's already-compiled backend still reports
      red6/redk unvectorized; no compiler rebuild or end-to-end vectorized
      image was run here. The target-on-MIR work also remains. Still partly.
- [~] TG16. A WASM target on MIR: structured control flow from MIR's CFG
      (relooper / stackifier), our own module writer, replacing the invalid
      `wasm.fd` output (L).
      Done (Nov 15): `wasm.fd` is no longer invalid: rewritten as the
      machine layer's lowering on WASM's stack machine, its own module
      writer, i32 addresses, a funcref table, WASI preview 1 through
      stdlib/linux_runtime/wasi.fd; control flow is a "switch loop" (one
      loop, br_table to each IR block), not a stackifier. 316 of 344 suite
      tests match `fid run` (scripts/wasm-test.sh `ALL=1`). Float `%` and
      f32 <-> f64 casts fixed the same day (known-bugs 2g.13). Left: the
      port onto MIR itself (one lowering with the native targets) and a
      relooper/stackifier in place of the switch loop.
      Nov 18 (not yet run with a built compiler): control flow is
      structured. compiler/wasm.fd "Structured control flow" is a
      stackifier (Ramsey's dominator-tree translation: loop / block / if,
      br / br_if); the switch loop stays only for functions that may
      switch tasks and for irreducible CFGs; FID_WASM_SWITCH=1 forces it.
      Checked by tests/wasm/stackify-check.sh (valid modules, the same
      output as the switch loop), which CI's wasm32 lane runs;
      scripts/wasm-test.sh counts a module Node does not validate
      (tests/wasm/validate.mjs) as BUILD. Left: the port onto MIR (one
      lowering with nat_ir; it needs MIR target-neutral enough for a stack
      machine, e.g. an emit hook over NatFnRec.mir that wasm.fd walks
      instead of IR: not started).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — the stackifier: stackify-check passes 10 of 10 (e.g.
      test_wasm_collections, 304 functions structured), the modules
      validate, both builds print the same, structured modules are about 9%
      smaller. Left: the target on MIR (wasm.fd still lowers from IR).
      Nov 27 (day): not touched here. Another session is building the port
      onto MIR (build/tg16-fid-v5: its fid-dev.exe runs the suite's
      WebAssembly programs through `fid wasm` this afternoon).
      Nov 30: the port landed — `FID_WASM_MIR=1 fid wasm` runs
      nat_select_mir + wm_init/wm_gen_function + the stackifier over
      NatFnRec (valid module, correct output, ~3× the IR build's bytes:
      wnull/wtrace/wsimd were off in MIR mode). Wired the first two in:
      MIR mode now honours the wnull bias (g.bias, wwrap_a at the
      MIR store/import/scratch address sites) and wtrace frame records
      (tr_off/tr_name in wm_prologue/epilogue); wsimd stays off — MIR
      vector ops lower to byte copies. One marshaling fix along the
      way: wm_call_import_mir wraps only wg_wasi_ptrs-marked i32 args
      (fd_write's fd is a value, not an address), matching wg_call_import.
      Verification pending: fid-tg16 built; a MIR-mode stackify-check /
      suite leg has not run.
      Dec 24 focused check: FID_WASM_MIR=1 `fid wasm` of tests/bootstrap/
      hello.fd and the IR-path build both pass Node validation and print the
      same output under scripts/wasm-run.mjs. The MIR module reports 121
      structured functions and 24 task switch loops. No suite leg or MIR SIMD
      execution was run; the roadmap's byte-copy SIMD lowering remains.
      Dec 24 MIR SIMD slice: MO_VLD/MO_VST now use v128 memory operations;
      MO_VBIN implements all current integer/float kinds, including f32x4 and
      the two 16-byte halves of f32x8, and VSPLAT, VLANE, VZMASK and VBTEST have
      explicit SIMD lowering over the existing per-vector scratch cells.
      Unsupported widths/kinds still take the backend's controlled bad-op path.
      tg16_wasm_simd_unit passes as a FID_VERIFY=1 native x86_64-windows current-
      source test. Its instruction probe now calls wm_emit_inst itself. Node
      24.21.0 validates and executes f32 add/sub/mul/div with exact expected IEEE
      bit patterns (40800000, bf800000, 40700000, 3f19999a). The same run checks
      a 32-byte VZMASK with +0, -0 and nonzero f64 lanes in both halves, plus
      VBTEST modes 0/1/2 where only the second half can change the answer. Those
      probes caught and now prevent the i32/i64 VBTEST mixing and the use of
      i64x2.eq (which made -0 unequal to +0) in VZMASK. This is not a rebuilt-
      compiler suite run: full MIR @simd modules, integer arithmetic execution,
      VSPLAT/VLANE execution and relooper coverage remain. Still partly.
- [~] TG21. `Vec<f32>` as contiguous IEEE f32 storage (L).
      Today a `Vec<f32>` element is an 8-byte word holding the bits of the
      f64 equal to the value (or, in the second word form BG464/BG301
      readers tolerate, the f32 bits in the low half). vec_esz already
      gives compact elements to Vec<u8>/Vec<u16>/Vec<u32>/Vec<i32> (codes
      1/2/4, lw_vec_elem_code in lower.fd); f32 has no code, so a 0.5B
      model in f32 costs 8 bytes a weight and no vector load can read the
      buffer. The change: f32 gets element code 4; Vec_push/set store the
      value's IEEE f32 bits in those 4 bytes; Vec_get reads them back as
      f32; every place that widens an f32 to f64 bits for storage and
      narrows on read (lower.fd's Vec/HashMap paths, struct fields of
      BG270, the interpreter, the C runtime's vec_ld/vec_st callers,
      pe_ir, wasm) uses the one form. `Vec::filled(n, x)` (BG299) and the
      sort/compare readers that accept "either word form" go back to one.
      Done when: tests/ml/test_simd_f32.fd, test_blas.fd and the Vec<f32>
      conformance tests pass bit-identically on run, ccompile, emit
      (x86-64/AArch64/RISC-V Linux, both Windows backends) and wasm; a
      Vec<f32> of n elements uses 4n bytes of buffer (measurable through
      vec internals or the allocator stats); nothing reads the old f64
      form.
      Dec 3 empirical probe (release fid, ccompile, reading the buffer
      through a raw pointer): `v.push(1.5 as f32)` stores the value as the
      WIDENED f64 bit pattern in an 8-byte word (hi 0x3FF80000, lo 0) —
      not the f32 bits 0x3FC00000 — while `Vec::filled` already stores the
      f32 bits low-half through Lowerer_rc_as_i64's BitCast. So the write
      forms are genuinely mixed today (hence the "either form" readers),
      and the element-code flip alone corrupts data: the f64 form's low 32
      bits are mantissa low bits, not the f32 pattern. The funnel to fix
      first is the float-to-word conversion of Vec element arguments in
      method-call lowering (v.push / v.set / index-assign) plus
      Vec::extend; p_vec_get is emitted with the element type as its IR
      return type (word_repr), so the read-side conversion lives inside
      each backend's vec builtin, not the lowerer. Vec<u32>/<i32> prove
      compact typed vecs already work on every backend, so the storage
      machinery (vec_ld/vec_st, header code) needs no new mechanism.
      Note: lower.fd is mid-refactor in the working tree (Dec 3, ~2100
      lines changed, do-with continuations); coordinate before editing.
      Dec 3 evening, dump-ir of `v.push(x); v.set(0,x); v.get(0)` on a
      `Vec<f32>`: the IR carries the element TYPED end to end — the push
      and set Calls take the f32 value itself, no BitCast, no
      p_f64_to_bits, and the get Call returns f32 directly. So the
      widening the memory probe sees happens below the IR: inside the
      vec-method instantiation machinery (the special-cased method list
      near lower.fd:32634) or the backend ABI boundary where a typed f32
      meets the word-based core functions (core.fd Vec_push takes
      `value: i64` and stores it unchanged; vec_st already truncates to
      the low 32 bits for code 4 correctly). Implementation shape is
      therefore: (1) find where the instantiated vec push/set convert the
      typed element to the word — make it emit `p_f32_to_bits`
      (zero-extended) rather than widening through f64; (2) the symmetric
      get/pop/read conversion `p_f32_from_bits` of the low half — readers
      that "accept either form" then only see the one form; (3) flip
      lw_vec_elem_code for F32 to 4; (4) audit Vec::extend/insert/remove/
      clone/resize, which copy words bitwise and are safe once writes are
      uniform, plus sort/eq/to_str readers. vec_sz_push in core.fd already
      routes compact codes away from the 8-byte path, so no core.fd
      storage change is needed.
      Dec 24 current-tree check: lw_vec_elem_code now gives f32 code 4 and
      the lowerer converts element words through p_f32_to_bits/from_bits;
      the compact-storage implementation is from concurrent work, not this
      check. FID_VERIFY=1 native Windows builds of test_tg21_vec_f32_compact
      and test_tg21_vec_f32_construct print all their expected lines.
      tests/nattools/tg21_vec_f32_layout.fd additionally measures adjacent
      element addresses: stride 4, with 1.5 and -2.25 read back from those
      addresses, and prints "layout ok". The required run/ccompile/all-target/
      wasm matrix and old-form audit have not run here. Still partly.
- [~] TG22. Scalar locals in registers on the C path (M).
      codegen_c.fd has cg_scalar_allocas (BG244 machinery): an alloca read
      and written only as a whole word of its type becomes a plain C local
      instead of an alloca() slot. The f32 GEMM micro-kernel's sixteen f32
      accumulators do not become one — disassembly shows them in stack
      memory with a mulss/addss round-trip per multiply-add, ~1 flop/cycle
      where the scalar SSE pipe allows ~2. Find why the accumulators are
      rejected (the f32 store/load type mismatch vec lowering introduces,
      the bitcast through i64, or the pseudo-phi at the loop header) and
      admit them. Done when: the C of tests/nattools' f32 kernel bench
      shows the accumulators as plain `float` locals, the time halves or
      better, and the conformance suite is unchanged.
      Dec 3 root-cause correction (probe with release fid `opt`, the full
      mid-end): even a PURE scalar i64 loop accumulator —
      `while i<n { acc = acc + i*3; i = i+1 }` with no pointers, no
      aliasing — still lowers to an alloca with a Load in the loop-header
      block and Stores in the body after every mid-end pass. iropt's
      promote admits only slots whose loads have ONE reaching store
      (iro_promote's per-alloca dataflow); a loop-carried accumulator has
      two (the init and the update) and needs a phi at the loop header,
      which the pass never builds. The ssa pass round-trips without
      claiming them either. So the blocker is not that the C path skips
      the optimizer — the mid-end itself has no SSA construction with phi
      insertion for loop-carried mutable scalars, on ANY backend. The fix
      scope is therefore bigger than first framed: real mem2reg with phi
      nodes in iropt (Cytron-style or the simpler two-pass
      insertion+rename), THEN the C path benefit falls out either by
      running the mid-end there (the C path currently runs none) or by
      cg_scalar_allocas's lighter per-function analysis once the IR no
      longer round-trips the slots. Note the machine layer's own register
      allocator (nat_ir) does keep the loop variable in a register on
      native builds — the alloca round-trip is still emitted but allocated
      away; the C path has no such second chance because generated C
      memory is real memory to the C compiler only when it can prove the
      same facts, which the alloca() formulation prevents.
      Dec 24 focused slice: codegen_c's existing cg_scalar_allocas already
      admits the loop-carried scalar slots without running the whole mid-end,
      so the C optimizer was not enabled globally. The new
      tests/nattools/tg22_c_scalars.fd has sixteen f32 accumulators and its
      check requires typed C float locals with no alloca-backed storage; the
      generated kernel has 95 float locals and no alloca. A separate
      FID_VERIFY=1 native x86_64-windows build printed "kernel 800". Generated-C
      compilation, disassembly, the required 2x performance result and
      conformance gates remain (no C toolchain was available). Still partly.
- [~] TG23. f32 vector lanes: MIR operations, a hardware F32x8, and the
      vectorizer shapes a GEMM needs (XL).
      Three parts. (a) TG11's vector MIR is 64-bit lanes only: add NVK
      kinds for f32x4 (SSE, NEON .4s, RVV e32, WASM SIMD128) and f32x8
      (AVX2) — lane width as part of the operation, not only the register
      width — with encoders checked by enc-oracle-tg11. (b) stdlib/simd.fd's
      F32x4/F32x8 stop being scalar structs of lanes on native builds:
      loads/stores/add/sub/mul/div/min/max/fma compile to the vector
      operations of (a) through ng_simd_call, as the f64 intrinsics do.
      (c) the OP22 vectorizer admits Vec<f32> loops once TG21 gives them a
      lane layout, plus the indexed shapes a GEMM micro-kernel writes:
      `acc[j] = acc[j] + a * b[j]` with loop-invariant `a` (a broadcast),
      constant-offset indices (`a[i + k]` with k invariant), and several
      independent accumulators in one loop. C path: the same loops through
      TG22's scalar locals, vectorized by the C compiler or not — the C
      number is measured apart, as AI15 says. Done when: a Fides f32 GEMM
      micro-kernel written with the simd intrinsics vectorizes on x86-64
      AVX2 and NEON (the MIR dump shows the f32 vector operations), keeps
      the exact ascending-k rounding or documents reassociation, and the
      AI15 benchmark numbers move within reach of OpenBLAS.
      Dec 24 first binary32 vector slice: nat_enc adds NVK_FADD32/FSUB32/
      FMUL32/FDIV32 and nvk_f32, with commutation and x86 SSE/AVX and
      AArch64 .4s selection; disasm and the encoder-oracle name tables know
      the same forms. RVV MIR rejects these kinds while its vset and vector
      memory accesses remain e64, rather than selecting semantically wrong
      code. enc_table_unit covers A64, SSE and AVX 128/256 forms;
      tg23_vec_f32_unit checks selector words and the RVV guard. Native
      FID_VERIFY=1 x86_64-windows runs printed "table ok", "a64 ok", "rv64
      ok", "x64 ok", "x64 f32 selection ok", "a64 f32 selection ok" and
      "rv64 e64 guard ok". These validate current source modules in focused
      test executables, not a rebuilt compiler. The assembler oracle could
      not run without a C toolchain; hardware-intrinsic lowering, Vec<f32>
      loop vectorization, F32x8 GEMM, NEON execution and RVV e32 remain.
      Dec 24 WASM lane lowering: the MIR target maps all four f32 NVK kinds
      to SIMD128 f32x4 arithmetic and handles a 32-byte vector as two exact
      16-byte halves. tg16_wasm_simd_unit's generated modules validate and
      execute under Node with the expected add/sub/mul/div IEEE bit patterns.
      f32 reductions, full F32x4/F32x8 intrinsic ABI, FMA/GEMM, rounding and
      benchmark gates remain. Still partly.

## Track ME — SSA and a rules mid-end (30)

- [>] ME22. Loop canonical form: preheaders, single latches, dedicated exits:
      folded into ME23/ME25 (Nov 22) — canonical form is their prerequisite,
      not a deliverable of its own. Written, opt-in (`FID_IROPT_ON=loops`,
      `ime_canonical_loops`), not run on the suite yet.
## Track WP — The whole program (20)

- [~] WP6. Custom conventions for internal functions: arguments in the registers
      the caller already has them in, more than 8 register arguments, results in
      several registers (L).
      `internal_conv` on `IrFunction`, marked by `iro_env_trim` for every
      function meeting the internal predicate (not address-taken, not a dyn
      target, not extern/callback/runtime). nat_ir consults it on both sides:
      `ng_load_args_i`/`ng_argreg_i`/`ng_nregargs_i` give internal calls the
      extended set — x64 gains r9 (4->5; r8/r10/r11 are the generator's
      temporaries), AArch64 gains x13-x15 (8->11), RISC-V gains t6 (8->9).
      pe_ir ignores the flag and keeps the platform convention everywhere —
      consistent because a call is emitted by one backend. Not done:
      multi-register results (IR `Return` is single-value) and the
      args-already-in-registers case the allocator's hints mostly cover.
      Nov 16: results in several registers done for struct results of up
      to two words (ME27, `ng_rr_plan`: the result register and argument
      register 1), without `internal_conv` (whose pass is opt-in): the
      machine layer finds the functions only called directly itself.
      Left: arguments in the registers the caller already has them in.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — arguments where the caller has them, through RA7's hints on
      by default: wp6_args_check fwd3 16 -> 8 moves, totals 193 -> 179
      (x86-64), 172 -> 161, 169 -> 159; but fwd5 gains nothing on AArch64
      (66) and gets one more move on RISC-V (68 vs 67), and the hints trip
      the allocation checker on x86-64 (test_machine_simd, test_ai_stdlib).
      Left: those, or the hints opt-in again; the native suite.
      Nov 21: 2g.88 fixed (see RA3).
      Nov 25 check (rebuilt fid-dev): the checker trips are gone — all
      four targets emit test_machine_wp6_args clean under FID_VERIFY=1
      and outputs are right; moves now fall on every target
      (x86_64 186->183, aarch64 174->172, riscv64 170->164, --nat
      windows 186->183). wp6_args_check still fails one leg:
      aarch64 fwd3 keeps 17 moves with or without the hints (the
      call's parameters are not passed in place there — a hint/coalesce
      gap, not a correctness bug). Left: that leg; the native suite.
      Nov 27 (day): wp6_args_check.sh 23 ok, 1 fail with
      release/fid-night.exe (the build of 11:30; its two "output differs"
      on x86_64 were wsl.exe with no distribution, fixed in f10eb6a1):
      AArch64 fwd3 keeps 17 moves with or without the hints. That is no
      hint or coalesce gap: AArch64's allocatable registers are x8-x11 and
      x19-x28 (nat_ir.fd, the target description) and none of the argument
      registers x0-x7 is among them (they are the generator's scratch: li,
      and, or), so a parameter live past its first instructions moves at
      entry and again at the call, hints or not. Left: x0-x7 in the pool
      where the generator does not need them (a change of the machine
      layer's design, MI's grade); the native suite. Still partly.
      Nov 27 (night, 19:10 run): the native suite ran, the whole of
      tests/bootstrap on `--nat` Windows with the -O2 build of 16:19
      (WP14's note of the evening): none of its 7 `--nat`-only failures
      (MI14's entry) is one of argument passing, and wp6_args_check.sh is
      23 ok. Left: AArch64's pool (the note of the day).

## Track LF — The language's guarantees as optimizer facts (25)

- [~] LF13. Escape analysis: a `Vec`, `str` or struct that never leaves its function
      is allocated on the stack (L). Nov 9: a local Vec whose value only
      reaches core's Vec functions keeps its 40-byte header on the stack
      (`lw_rc_stack_vecs`, `LOWER_STACK_VECS`); not yet strings, structs or the
      buffer itself, or a Vec passed to the program's own functions.
      Nov 17: Vec::filled(n const, plain x) of <= 512 bytes also keeps its
      buffer on the stack when only read or changed in place
      (lw_rc_vbuf_fits, Vec_init_filled_at, Vec_drop_stackbuf); a local
      `a + b` string that is only read is built in a 128-byte stack area
      (lw_rc_stack_strs_fn, Str_concat_into) with a heap fallback; Vecs
      passed to the program's own functions keep stack headers (OP27). Docs:
      docs/reference/optimization.md. Left: other string producers,
      Vec::new()+push buffers, temporaries.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — small Vec::filled buffers and Str_concat_into on the stack
      work: test_stack_str, test_stack_vbuf, test_stack_lower and
      tests/leaks/stack_vbuf_str are right on run, ccompile and emit; leak
      gate 10/10. Left: other string producers, Vec::new()+push buffers,
      temporaries and structs on the stack.
      Nov 21 (evening): `int_to_str` of a local joins them — core
      Int_to_str_into (core.fd) renders into the caller's stack area as
      [P_STR_STATIC][len] digits NUL (the value kept <= 0 so INT64_MIN
      needs no negation; the heap p_to_str when the area cannot be used),
      and lw_rc_stack_strs_fn rewrites `h = p_to_str(x)` to
      `Int_to_str_into(env, area, 128, x)` under the same readers-only
      rule (test_stack_str_int.fd: INT64_MIN, INT64_MAX, concat, lengths
      on run; `--leaks` needs a self-hosted-lineage binary). Left: the
      data-dependent and unbounded producers, Vec::new()+push buffers.
      Nov 22: `bool_to_str` joins it — core Bool_to_str_into renders
      "true"/"false" into the area ([P_STR_STATIC][len], cap >= 24, the
      heap p_bool_to_str when the area cannot be used), and
      lw_rc_stack_strs_fn rewrites `h = p_bool_to_str(b)` (the lowerer's
      f-string bool conversion; p_to_str_bool accepted too). BUILT AND
      VALIDATED (a -O0 fid from the self-hosted stage 0): the f-string
      temps too — a created value used only through its BitCast by
      reader calls, a print or its drop now rewrites into its own area
      (the casts the f-string lowering makes were what disqualified
      them), LOWER_STACK_STR_MAX 4 -> 8 (an f-string with one embedded
      value uses up to 3 areas). test_stack_str_bool.fd: all three
      conversions in areas, no p_bool_to_str call left in main, --leaks
      clean; test_stack_str/_vbuf/_int byte-identical. That closes the
      "temporaries" Left below for strings. p_char_to_str is not a
      producer any more: RT3's static one-byte table never allocates.
      Also: test_stack_str_int.fd's header expected 3 where the program
      prints 5 (str_len("-451|")), fixed; fidesc's interpreter panics on
      it (BitAnd on a Ptr in core's p_str_hdr_len) — pre-existing, the
      test had never run under fidesc (suite last run Nov 2). Left: the
      data-dependent and unbounded producers, Vec::new()+push buffers,
      the suite legs.
      Nov 22 producer audit (the full producer list is lower.fd:22396; the
      pattern match at :24117 covers exactly p_str_concat and p_to_str):
      p_char_to_str is NOT a producer any more — RT3 (pe_runtime/linux_
      runtime/codegen_c __p_chr1) hands out one of 256 static one-byte
      strings, so it never allocates; only the call and a no-op drop
      remain. p_bool_to_str / p_to_str_bool ("true"/"false") DOES allocate
      on every backend (C: p_malloc(6); native: pe_dup): Bool_to_str_into
      (the Int_to_str_into shape) written Nov 22 with the pattern-match
      entries; stdlib bool_to_str itself returns literals, the allocating
      path is the lowerer's interpolation conversion. Data-dependent
      (medium) — p_float_to_str / p_to_str_float: up to ~330 chars, need
      Float_to_str_into(env, area, cap, x) with a cap policy and the
      Str_concat_into-style heap fallback. Unbounded (hard) — p_to_str_vec,
      p_to_str_map, p_str_join_n, p_sb_to_str, the json/tensor/simd dumpers:
      output length is a runtime function of a whole data structure; a
      512-byte frame area defeats the budget rationale, so a two-phase
      render-length-then-render core API is the way. Vec::new()+push stack
      buffers need a static push-count bound (counted-loop facts LF7/LF8
      feeding the escape pass) or a core Vec_init_stackbuf that promotes to
      heap on push overflow — that entry point does not exist today.
      Nov 27 (day): not touched: lower.fd is another session's file this
      afternoon (BG203, BG228, BG230, BG241). Left as written: the
      data-dependent and unbounded producers, Vec::new()+push buffers, the
      suite legs.
      Nov 30: four more bounded producers joined — core Str_slice_into /
      Str_slice_len_into (String_slice/String_slice_len), Str_repeat_into
      (String_repeat) and Str_map_case_into (String_to_uppercase/
      String_to_lowercase through p_str_map_case), all rendering
      [P_STR_STATIC][len] bytes NUL into the caller's 128-byte area with
      the heap fallback. lw_rc_stack_strs_fn takes the module now and
      lw_rc_stack_str_rewrite maps str_slice / String_slice(_len) /
      String_repeat / String_to_upper|lowercase calls to them (each arm
      gated on lw_module_has_fn). Verified Nov 30 (fid-tg16): a local
      `str_slice`/`str_to_upper`/`str_repeat` in main reports "no heap
      allocations" under `explain --alloc` and prints right on run and
      emit. Left: the data-dependent producers
      (float_to_str next per the Nov 22 audit), Vec::new()+push buffers.
      Dec 24 residual ownership gate: tests/leaks/lf13_residual_heap.fd covers
      a local float_to_str result, Vec::new()+push and a filled Vec that grows
      twice. Its FID_VERIFY=1 native x86_64-windows --leaks run matched the
      expected output and reported "every block was freed". Float_to_str_into
      is now provided by both native runtimes; pe_runtime's pe_fx_render and
      pe_fx_sink render into the caller's aligned static area when it fits and
      otherwise return the normal counted heap string. The lowerer gates the
      rewrite on the merged Float_to_str_into entry point, so C builds without
      that entry do not receive an unresolved call. test_stack_lower also
      passed its 13 focused cases. Vec::new()+push remains conservatively
      heap-backed: an unbounded growable stack buffer still needs a proved
      push bound or a runtime promotion marker before Vec_drop_stackbuf is
      sound. Other unbounded producers remain.
- [~] LF21. Regions freed in one step instead of object by object (release C6) (M).
      Checked Nov 16: blocked on a design decision (competitive OP29): an
      arena that takes every allocation while a region runs would free
      core's buffers of outer values grown inside it, values it hands out
      and other threads' allocations; the C runtime's `p_arena_save`/
      `_restore` is that kind of arena. Needs a per-thread region arena and
      an escape rule for region values first. Nov 16: proposal 0005
      accepted and written for the C backend (FID_REGION_ARENA=1; see
      competitive OP29). Left: the machine layer's runtime
      (stdlib/linux_runtime, `--nat`), where p_region_word is 0 today.
      Nov 27 (day): not touched: stdlib/linux_runtime is another session's
      this afternoon (BG249's task stacks). The leftover is the design
      piece the entry names: the per-thread region arena of proposal 0005
      in the Linux runtime, where pert_region_word answers that no region
      is ever open.
      Alias CN53 (cons-roadmap.md, was [ ]), merged here Dec 4 2026. Its entry, as it was:
        CN53. Memory is not used after its region ends (M).
        Today: `freed_regions` is written once (typechecker.fd:22901) and
        never read, `var_regions` likewise; the file's header promises
        "Region checking (use-after-free, …)" and only the budget is
        checked. Reference §8.6: "there is no check that nothing uses a
        region's memory after its end". LF21 and LF13 (region arena, escape
        analysis) are partly done; `FID_REGION_ARENA=1` exists on the C path.
        The escape paths the check or the copy-out must cover: a return
        value; a field or element of a structure outside the region; a
        global; a channel send; a spawned task; a closure that outlives the
        region; the control-flow exits `?`, `break` and `continue`; a region
        whose body suspends (`await`, `yield`). Raw pointers and integer
        handles into a region either are rejected across its boundary in
        safe code or stay inside `unsafe` with the rule written down. The
        native backends have no arena runtime at all: pe_ir and nat_ir treat
        regions as scopes, so "copied out on every backend" means building
        the arena there or proving the copy-out path does not need it.
        Done when: a reference, a collection or a handle that leaves a
        region while pointing into it is an error, or is copied out on every
        backend with a test per backend; arenas are the default on every
        backend or this entry says why not; the two dead fields are read or
        deleted.
      Note (Dec 4 2026 review of overlaps): competitive OP29, which this entry waits on, is finished: done/competitive-roadmap.md.
      Dec 24 LF21 implementation: both native runtimes now have per-thread
      arena stacks, P_ARENA_TAGW allocation headers, whole-mapping LIFO release,
      parent/current switching, dirty flags, save/restore and the unknown-`?`
      retention operation. The machine-layer allocator recognizes arena blocks
      in p_free; PE's allocator entry hook and reachability edge are in
      pe_ir_stubs.fd/ir.fd. Contained panic and thread/exit boundaries restore
      regions, copying a panic message out first. Focused Windows --nat runs of
      regions.fd and region_escapes.fd matched the escape outputs and reported
      "every block was freed"; lf21_region_runtime.fd verified real arena
      headers, nested control words and OS-thread isolation, and
      lf21_region_panic.fd recovered with regions 0. The pinned fid predates the
      new PE machine-code hook, so the PE hook still needs a rebuilt-fid focused
      run; ordinary PE output alone is not evidence for that hook. Arenas remain
      opt-in pending the full platform/leak gates, and checked-alloc page closing
      is still separate. Still partly.

## Track SP — Compile speed (20)

- [>] SP3. `fid emit` of hello world under 0.5 s, then under 0.1 s (release D9): → merged into D9 (release-roadmap.md), Dec 4 2026; its text is kept there.
- [~] SP8. A one-line edit rebuilds in under 100 ms (with SP4–SP7) (L).
      ~0.5 s on hello with every cache warm (CS6, Nov 13).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      failed — `fid serve` builds after an edit re-check only what the edit
      reaches (2 of 5 bodies) but take 0.9–2.0 s (release 1840/2023 ms,
      debug 1241/899 ms on a busy machine), and the image after an edit
      differs from a one-shot emit (sp8-edit-rebuild-check fails steps 2
      and 3). Left: under 100 ms, the same image as a one-shot build.
      Nov 21: see SP20 — hit-order fixed; `fid serve` rebuilds not re-checked.
      Nov 22 audit: warm AST/module/body/function caches exist and the
      in-memory IR cache is opt-in (`FID_SERVE_IRCACHE=1`); the measured
      latency and image mismatch above still fail acceptance. Keep partial.
      Nov 22 ad-hoc probe with `FID_SERVE_IRCACHE=1` (`release/fid.exe`,
      x86_64-linux): the edited rebuild took 9266 ms; its output matched a
      one-shot emit for the small 3-body fixture. This was on a busy host
      during other builds, so it is diagnostic, not a benchmark result;
      it confirms the 100 ms target is not close.
      Nov 27 baseline (Nov 25 fid-dev, x86_64-linux, sp8 program, --time):
      an edited rebuild ~1.1 s, of it typecheck 250, mono 220 (the merged
      runtime's: `fid run` of the same file takes 45 / 50), lower 300,
      prune 35, iropt 220, rules+egraph 30, the machine layer 53 (record
      26); the back end is not where the time goes. The image differed
      from the one-shot emit because of the kept layout (SP7: off by
      default now) and stale x86-64 loop padding in hits (SP6: loop
      functions start on 16); with a size-neutral edit and relinking off
      the served image was the one-shot one, with the in-memory IR cache
      on and off. The IR cache is on in `fid serve` by default now
      (FID_SERVE_IRCACHE=0: off; lowering ~300 -> ~150-190 ms). Left:
      typecheck/mono of the merged runtime per request, lowering and the
      mid-end per request (compiler.fd, mono.fd, iropt.fd).
      Nov 27 gate (stopped part way; gcc -O2 builds of the Nov 25 and Nov 27 trees,
      scratchpad fb3/fb4 fidg.exe, measured on the same machine):
      sp8-edit-rebuild-check PASS: an edited rebuild gives the one-shot image
      (steps 2-5); serve-fncache-check PASS. Times: release 1278/2144 ms,
      debug 628/672 ms; under 100 ms is not met (typecheck+mono of the merged
      runtime and lowering are most of it).
- [~] SP9. Front end in parallel per module where modules do not depend on each
      other (L).
      Competitive CS5: `FID_PAR=N` splits the borrow check's functions over
      N threads (opt-in; diagnostics as sequential), measured a net loss.
      Left: imports, type check and escape per module.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — the import closure is lexed in parallel: test_lex_par the
      same over 10 runs, lex_par_bench 1013 ms on 1 thread to 255 ms on 8
      (same tokens), imports_par_check ok. Left: parsing, type check and
      escape per module in parallel.
      Nov 22 blocker audit. Parser: 15 g_* globals are written during a parse
      and would race (g_import_set, g_qualified_calls, g_at_imports,
      g_turbofish_types, g_pd_sequential_vars — the last two accumulate across
      ALL parses and are read later by mono.fd/lower.fd); worse, module N's
      parse consumes the accumulated struct/enum name sets of modules 1..N-1
      (cached_parse's struct_names/enum_names, with a deferral scheme), which
      is the real cross-module data dependency. Typecheck: one TypeChecker
      instance accumulates every module's symbol tables (register_program is
      the shared-table writer; bodies mostly read), plus 35 module globals
      written while checking (g_tc_program_module, g_tc_program_copy, the
      generic-call memo g_tc_gc_*, spec sets, comptime depth — the comptime
      evaluator runs the interpreter mid-check). The pattern to copy already
      exists: escape.fd's parallel reporting pass (esc_par_copy, per-worker
      checker copies, globals set before spawn / reset after await). Plan:
      (1) move the g_pd_* scratch into Parser, make turbofish/sequential vars
      per-program mergeable Vecs; (2) parse level-by-level over modgraph_levels
      (already computed), seeding name sets from a token-level pre-scan
      (extend token_use_paths to type names) instead of parse order;
      (3) typecheck = sequential registration then parallel body-checking with
      per-worker memo/spec sets merged deterministically. Parse-level
      parallelism is moderate; typecheck is the hard one.
      Nov 27 (uncommitted, `check compiler/main.fd` clean; not yet run in a
      rebuilt fid): steps 1 and 2 done, opt-in with FID_PAR=N. (1) The
      parser's per-parse scratch (g_pd_impl_selfs, g_pd_timpl_selfs,
      g_pd_last_*impl_self, g_pd_impl_lts) is in Parser, the B19 decl lists
      are locals; a parse made by Parser_side keeps everything else it
      changes (import set and its additions, `module::name` calls, @import
      headers, turbofish calls and `__pcall_k` locals numbered from 0,
      @secret / splice flags) in the Parser (ParseSide), applied to the
      globals by parser_side_apply when the import loop takes it.
      (g_pd_sequential_vars is never written: nothing to merge.) (2) The
      closure is parsed ahead in N threads (parser.fd pp_parse_par), each
      module with the names pp_predict (the import loop run on
      lexer.fd token_module_scan: uses, struct/enum names, `module` name,
      import names) expects the loop to know at its first parse — exact
      prediction instead of levels: no wave barrier, every module at once.
      cached_parse takes a parse ahead only when pp_valid says the loop's
      own would be the same (every word of the text the same struct / enum /
      import name to both: a parse asks about no other name; the numbers
      fit); otherwise it parses as before, so output is the sequential
      front end's by construction. Also with a cold import cache
      (pp_imp_cold). Measured on the current tree with
      tests/par/parse_ahead_probe.fd (ccompile'd by the Nov 25 fid):
      compiler/main.fd's 71 modules, all 71 taken, 0 differ; the loop's
      parses 650-1000 ms one after another vs 170-230 ms for the parse ahead
      in 8 threads (word scans and name copies included); with no names at
      all (`bad`) none is taken and 39 would have differed.
      tests/selfhost/test_parse_par.fd: workers equal this thread on
      ccompile and emit (1/2/4/8 threads). Post-build gate:
      tests/par/parse_par_check.sh (SELF=1), timing tests/par/parse_par_bench.sh.
      Left: step 3 (type check bodies in parallel), on by default.
      Nov 27: parsing ahead of the import loop in parallel (parser.fd scratch
      in Parser, ParseSide, pp_* in compiler.fd), opt-in with FID_PAR>=2;
      `dump-c compiler/main.fd` with FID_PAR=4 is byte-identical to sequential
      (Nov 27 fid). Not run before the stop: parse_par_check.sh,
      imports_par_check.sh, the FID_PP_VERIFY row, parse_par_bench.sh. Left:
      those checks, then on by default; type check in parallel (step 3).
      Nov 27 (day): the four checks (tests/par/parse_par_check.sh and
      imports_par_check.sh, each with and without SELF=1) and the bench
      were not run to their end: the attempt was stopped when the machine
      ran out of commit. FID_PAR stays opt-in. Left: those checks on the
      -O2 build of 16:19, release/fid-night.exe, the bench on a quiet
      machine, then on by default; step 3 (the type check in parallel).
      Nov 27 (day, evening): the four checks pass with the -O2 build of
      16:19, the first run on a built compiler.
      tests/par/parse_par_check.sh with and without SELF=1: test_parse_par
      as expected on ccompile and emit in 1, 2, 4 and 8 threads; the import
      loop of compiler/main.fd could take all 71 modules ahead, 0 differ, 0
      parsed again (with wrong names none is taken and 39 would differ);
      `fid check` of ark, par_escape, http2 and parse_par gives the same
      messages with FID_PAR=2/4/8, five times with 8, and with the parse
      ahead off; dump-c identical with FID_PAR=4; FID_PP_VERIFY verifies 12
      modules, 0 differ; a cold and a warm import cache give the same; with
      SELF=1, compiler/main.fd checked sequential and with FID_PAR=8.
      tests/par/imports_par_check.sh with and without SELF=1: ok. Bench
      (tests/par/parse_par_bench.sh, the parse phase of compiler/main.fd's
      71 modules, beside the RA1 gate): 1,859 ms on one thread, 890 on 2,
      546 on 4, 328 on 8, 340 on 16; the loop's own parses 1,568 to 2,081
      ms. Left: on by default (FID_PAR is read in compiler.fd, lexer.fd,
      parser.fd, borrowck.fd, escape.fd and secrecy.fd; another session
      edits lexer.fd, parser.fd and escape.fd today), step 3 (the type
      check in parallel), the parallel code generation.
      Dec 24 focused current-source check: a FID_VERIFY=1 native
      x86_64-windows test_parse_par build printed every expected line; AST
      bytes and ParseSide results matched sequential parsing at 1, 2, 4 and
      8 threads, twice at each width, including the failed-parse case. The
      installed fid's sequential and FID_PAR=4/FID_PP_VERIFY=1 checks of
      parse_ahead_probe.fd also matched after removing timings and cache-hit
      counts. No broad parse script, rebuilt-compiler run or new benchmark was
      performed. Parallel body typechecking and on-by-default remain. Still
      partly.
      Dec 24 later: the opt-in FID_PAR body-checking slice now uses isolated
      subprocesses over contiguous body units, preceding-shard inference seeds,
      ordered parent merges, and whole-round sequential fallback on spawn,
      report, or convergence failure. The current-source native harness passed
      ten fixtures at 1/2/4/16 workers plus corrupt-report fallback; parent
      verification confirmed real merge markers, sequential/parallel output and
      exit parity for state, forward inference, six diagnostic fixtures, and
      duplicate/cyclic inference. A rebuilt-fid run and performance evidence
      remain; imports, escape, and on-by-default all-core front ends are not
      completed by this slice. Still partly.
- [~] SP12. Self-compile under 60 s, then under 10 s (M, then L).
      Competitive CS4: `dump-c compiler/main.fd` ~25 s wall with the -O2
      compiler (under 60 s). Left: under 10 s (lowering and C generation
      are ~22 s of it).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — the lowering changes keep their answers (test_sp12_lowering,
      test_cow_names, test_stack_lower pass), but lowering is still
      super-linear: sp12_scaling.sh 400 fails (N=400 -> 800 takes 3.8–4.6x,
      limit 3.5). `check compiler/main.fd --time` takes 35 s; the dump-c
      self-compile was not timed with this build (memory). Left: under 10 s.
      Nov 27 gate (stopped part way; gcc -O2 builds of the Nov 25 and Nov 27 trees,
      scratchpad fb3/fb4 fidg.exe, measured on the same machine):
      `dump-c compiler/main.fd`: 43.5 s (typecheck 4.9, mono 0.2, lower 11.8,
      C 14.9 s), under 60 s; sp12_scaling.sh 400: ratio 2.97 (< 3.5, was
      3.8-4.6; lower.fd alloca_type index). Self C identical with
      FID_MONO_FULL=1 and with FID_PAR=4. Left: under 10 s.
- [~] SP13. A debug mode with no mid-end and the fast allocator (RA14): 5x faster
      than release mode (S).
      `fid emit --debug`: no iropt, rules or e-graph (main.fd cmd_build);
      Nov 15 it also sets nat_ir's `g_nat_fast` (RA14's allocator).
      Left: measuring the 5x (scripts/tooling-check.sh prints both totals).
      Nov 17: emit --debug on the machine layer keeps the function cache
      beside its output (<output>.fides-fncache, main.fd debug_cache_setup;
      --ir-cache opts into the lowered-IR cache until ir_ser's format is
      compact); tests/tooling/sp13-debug-cache-check.sh; measured about 2x
      (docs/archive/perf/sp13-debug-caches.md). Nov 17: ir_ser.fd's lowered-IR cache
      stores its byte buffers one byte per byte (iw_bytes/ir_bytes, file
      version 2; it wrote 8 bytes per byte, twice nested: a 357 MB cache).
      Left: the lowered-IR cache by default and lowering's fixed cost.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      failed — `emit --debug` is 1.7x faster than release (1100 vs 1867 ms
      on a busy machine), not 5x. sp13-debug-cache-check fails 3 (its
      `--stats` run gets no cache; release builds write caches since CB3),
      and by hand an image from the warm cache after a one-line edit differs
      from a `--no-cache` build (32,352 bytes; both run right). Left: 5x,
      warm images equal to fresh ones, the lowered-IR cache by default.
      Nov 21: see SP20 — the hit-order cause of 2g.82 is fixed; a warm `--debug` image vs `--no-cache` is not re-checked.
      Nov 22: this goal is a composition — `emit --debug` = no mid-end +
      RA14's allocator + the function/IR caches; its 5x bar is bounded by
      RA14 and by lowering's fixed cost (SP12's domain). Checked (fid-dev):
      cold/warm images identical to `--no-cache`; measured 1.82x cold /
      2.44x warm — still short of 5x. sp13-debug-cache-check's leg 4 is
      stale: release builds write caches since CB3.
      Nov 23 audit (fid-nov22.exe): emit --debug hello 987 ms vs release
      1761 ms = 1.78x — consistent, still short of 5x.
      Nov 25: sp13-debug-cache-check PASSes every leg (fid-dev of the
      day's tree): a cold debug build writes the cache, an edit reuses
      297 functions, warm image = cache-less image byte for byte (the
      2g.82/SP20 class of divergence is gone with nc_pm_note, DB4), and
      leg 4 now asserts the CB3 behavior it once called a leak (release
      builds write .fides-fncache/.fides-irocache by design). Two check
      fixes: --stats deliberately excludes the default cache path
      (nc_path_pick), so the reuse leg observes hits through an explicit
      FID_FNCACHE (which bypasses the exclusion), and leg 1 asserts the
      file, not the stats-only log line. Measured 1.85x cold / 2.43x
      warm on the -O0 fid-dev. The 5x bar stays unmet and is
      architectural on small programs: the front end (~500 ms of the
      624 ms cold debug here) is identical in both modes, so even a
      zero-cost backend caps at ~2.3x without front-end caching
      (SP12/CB2's domain). Left: the 5x, blocked on that.
      Nov 27 gate (stopped part way; gcc -O2 builds of the Nov 25 and Nov 27 trees,
      scratchpad fb3/fb4 fidg.exe, measured on the same machine):
      `emit --debug hello`: total 898 -> 767 ms, wall 1250 -> 967 ms; still
      not 5x release (front end the same in both modes).
      Nov 29: `--debug` also skips the check-removal range analysis (every
      check stays); with the code generator's quadratic lookups fixed
      (docs/reference/compiler-speed.md, Nov 29), compiler/main.fd builds with
      `--debug` in 167 s against 10 min by default (3.6x), veil in 88 s
      against 246 s (2.8x). Left: 5x; the parser and lowering are most of what
      remains.

## Track RL — Reliability: trusted without decades (25)

- [>] RL1. Differential testing against LLVM: random programs (release VF1/VF2) → merged into VF2 (competitive-roadmap.md), Dec 4 2026; its text is kept there.
- [~] RL3. A pass on/off matrix: the suite with each mid-end pass and each rule
      group disabled gives the same output (M).
      `scripts/pass-matrix.sh` (`NATIVE=1`). Nov 9, x86-64 Linux, 8 tests
      (integers, checked arithmetic, closures, generics, maps, match,
      floats, tasks), 6 iropt and 7 native switches: each one off gives
      the same results as all on. One run had a missing interpreter
      reference (exit 127, out of memory), not a difference. Nov 15: the
      script takes every switch from the compiler's source
      (`scripts/switch-check.sh --list`: on Nov 15 14 iropt and 22
      backend/rule-group switches incl. rules, purecse, egraph, forward,
      peep, pairs, probe, coldpanic; it tried 6 and 14 before), adds a third round (`FID_IROPT_ON=all`, then each of the 16
      opt-in passes off) and compares results test by test, not by count;
      any target incl. x86_64-windows (`--nat`). Left: a run on the whole
      suite on each target (not run since this change).
- [~] RL9. Image files checked by the system tools: `llvm-readobj`, `dumpbin`,
      `readelf`; every executable we write must load and pass them (S).
      `readelf` reads our ELF executables and their debug sections without a
      warning. Nov 15: `scripts/image-check.sh` builds every writer's images
      (ELF for the three Linux targets, PE from pe_ir and `--nat`, Mach-O
      for both macOS targets) and runs each installed reader: readelf,
      llvm-readobj, llvm-objdump, llvm-dwarfdump --verify, dumpbin,
      objdump, scripts/macho-check.py; a warning or error fails the image.
      Nov 17: the two writer bugs image-lint.py found (no SHT_DYNAMIC
      section for PT_DYNAMIC; COFF long names at string offset 0) fixed by
      TG13, checked on real programs by
      tests/nattools/rl9_writer_fixes_check.sh
      (docs/archive/verification/rl9-rl25-checks-2026-11-17.md).
      Left: a recorded run with every reader installed; loading (running)
      each image is cross-test.sh's part.
      Nov 27 (night) (release/fid-night.exe, the build of 07:41): every
      format, `scripts/image-check.sh`: 226 checks passed, 0 failed
      (build/verify-nov27/image-check-night.log); the one reader not
      installed is otool (macOS). The 15 failures recorded before
      (DW_AT_decl_file 0 on generated functions, e52b278d) are gone.
      Left: loading each image on its target (cross-test.sh), otool.
      Nov 25 (fid-dev of the day's tree): `FORMATS="pe coff efi"
      scripts/image-check.sh` — 33 checks passed, 0 failed: every PE
      image (pe_ir emit + --nat emit), the COFF object and the EFI app
      read clean under dumpbin (MSVC 14.50) across hello, test_closure,
      test_hashmap, test_float, test_tasks and test_uefi_hello. ELF and
      Mach-O legs unrun — readelf/llvm-* live in WSL, whose distro is
      gone this session, and zig 0.16's objdump is not llvm-flag
      compatible (no -d). Left: the ELF/Mach-O legs when WSL is back.
      Nov 23 audit (fid-nov22.exe): image-check 98 passed, 5 failed — all 5
      are out-of-memory build kills under parallel load (196 KB–393 KB
      allocs failing; dumpbin LNK1102 "mémoire insuffisante"), not image
      defects; llvm-readobj/llvm-objdump/llvm-dwarfdump/otool not installed
      here. Needs a solo re-run plus the missing readers.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — dynamically linked ELF images carry .dynamic at PT_DYNAMIC
      and pass image-lint and readelf on 3 Linux targets; image-lint-check 0
      failed; image-check on hello 22 passed, 1 failed: the COFF object
      (`codegen --coff`) does not build (LoadLibraryA, GetProcAddress,
      FreeLibrary undefined). Left: the COFF path, a run with
      llvm-readobj/objdump/dwarfdump installed.
      Nov 21 (5fb5516, 2g.110): COFF objects name their imports — nat_coff_imports writes undefined symbols, ADDR64 relocations and /DEFAULTLIB: directives (coff_obj_imports_check.sh).
      Dec 18 (the same build): scripts/image-check.sh over the
      default programs and every writer: 226 checks passed, 0
      failed, in 180 s. Readers: llvm-readobj, llvm-objdump and
      llvm-dwarfdump (LLVM 21, installed since), dumpbin and
      objdump, readelf through WSL, image-lint.py, macho-check.py
      and check_efi.py; images: ELF for the three Linux targets and
      the objects, PE from pe_ir and --nat, Mach-O for both macOS
      targets, the UEFI application and the COFF object. Not
      installed: otool (a Mac). Left: loading the macOS images on a
      Mac; the other targets load in their cross-test lanes.
- [>] RL11. Mutation testing of the backend: a deliberately broken rule or pass → merged into VF7 (competitive-roadmap.md), Dec 4 2026; its text is kept there.
- [>] RL12. Line and branch coverage of `compiler/mir*.fd` and every target over → merged into VF8 (competitive-roadmap.md), Dec 4 2026; its text is kept there.
- [~] RL14. The fixpoint built by our own backend: stage 2 == stage 3 through
      `fid emit` on every native host (L).
      Done (Nov 15): `scripts/native-fixpoint.sh` (BACKEND=pe, nat or
      linux) builds compiler/main.fd with `fid emit` from a snapshot, then
      with that stage, compares the two byte for byte and checks stage 3
      runs and compiles hello. Left: no run yet — whether `emit` builds the
      compiler at all is not known.
      Nov 23 audit (fid-nov22.exe): stage 2 (`emit compiler/main.fd`) was
      OOM-killed mid-imports under parallel load after 17 s — a retry on an
      idle machine is needed, but 2g.114 (pe_ir self-emit's unresolved
      labels, crashing binary) is expected to block the fixpoint anyway.
      Nov 27 (night, 19:10 run): the first run of
      scripts/native-fixpoint.sh that finishes, on pe_ir (Windows): stage 2
      (`fid emit compiler/main.fd` with the zig -O2 build of 16:19) in 299
      s, stage 3 (built by stage 2) in 641 s, the two executables equal
      byte for byte (28,471,168); stage 3 runs hello and compiles it; its
      last check compared the interpreter's stderr with the native output
      and could not pass: fixed. Run again from end to end with the fixed
      script at 19:54: the same (252 s, 673 s, exit 0). Left: BACKEND=nat
      on Windows and the three Linux hosts.
      Nov 27 (night, the 23:10 run): BACKEND=nat on Windows, the tree of
      23:13, release/fid-night.exe (the zig -O2 build of 16:19) as stage
      1 (build/llvm19/fix-nat2). The chain's own attempt had not
      started: the script passed `emit --nat compiler/main.fd`, which
      fid read as the file (fixed in f7a61a6e). Stage 2, the first
      compiler built by `emit --nat`: 18,542,650 bytes in 236 s. Stage 3
      (stage 2 compiling the tree with `emit --nat`): the first run died
      at 539 s, "out of memory (1073741824 bytes requested)" in
      Vec_push, from aw_i64, nc_wentry, nc_finish: the writer of the
      function cache file, whose 77.8 MB are held one word per byte (a
      1 GiB vector) beside the 5 GB the compile holds, with under 5 GB
      of commit free on the machine; the second run, 8 GB free, built
      in 549 s: 18,575,315 bytes. Stage 3 runs hello and builds it with
      `--nat` and with pe_ir. Stage 2 and stage 3 are not equal: 32,665
      bytes more, 351 functions of another size (build/llvm19/pecmp.py,
      through the COFF symbols), and the generated names are numbered
      apart. Stage 4 (stage 3 compiling the tree): 534 s, and equal to
      stage 3 byte for byte (8520d855d2e00caf...). So the backend
      reproduces itself from stage 3 on; what stage 2 and stage 3
      disagree on is two compilers: stage 1 is the C build of 16:19 and
      stage 2 is built from the tree of 23:13, another session's edits
      in it. The entry's own test, stage 2 == stage 3, does not hold
      here: to say whether it would with a stage 1 of the same source
      needs a C build of the current tree. The 1 GiB buffer is a cost of
      the cache writer (compiler/ast_ser.fd AwBuf holds a byte in a
      word), not of this goal: worth a row of its own. Still partly.
      Nov 28 (night, the 00:39 run): a stage 1 of the same source, and
      stage 2. The snapshot of 00:10 (build/llvm19/fix-nat3/tree: 65
      compiler modules, 403 stdlib modules). Stage 1: its C, made by
      release/fid-night.exe (the pinned Nov 21 stage 0 no longer checks
      the tree: typechecker.fd 19790), built as scripts/build-selfhost.sh
      builds, in 16 units: ten at -O2, units 1 and 3 at -O1, units 4, 6,
      7 and 9 at -O0 (at -O1 each ended in "Allocation failed" beside
      another session's emulator): fidC.exe, 33,580,544 bytes, 01:17.
      Stage 2: fidC.exe builds the snapshot with `emit --nat` in 4 min
      27 s: fid2c.exe, 18,580,435 bytes, 01:24. Stage 3 (fid2c.exe
      building the snapshot) is not made. One run of it reached the
      function cache writer at 01:33 with the machine's commit at its
      wall (two Android emulators of another session beside it, 3.8 GB
      and 0.6 GB) and died "out of memory (268435456 bytes requested)";
      then no window with 9 GB of commit free came before the run ended
      at 01:48. The stage takes about 9 minutes with 9 GB of commit free:
      `bash build/llvm19/rl14-nat-stage3.sh` makes it and compares (it
      waits for the machine and stops itself at 1.5 GB). So the entry's
      test on `--nat`, stage 2 == stage 3 with a stage 1 of the same
      source, has not run to its end. Still partly.
      Nov 28 (night, the 01:56 run): no stage made. With the cache on,
      stage 3 found no moment in 50 minutes with 9 GB of commit free and
      no build of another session: that session built (00:09, 00:24,
      02:37, 03:05), tested with its new compiler (3.3 GB) and ran
      Android emulators (3.8 GB), and the machine went from 1.2 GB to
      12.8 GB free in between. A second way is written, both stages with
      the function cache off (FID_FNCACHE=0: `bash build/llvm19/
      rl14-nat-nocache.sh`; it also compares that stage 2 with the one
      made with the cache on): stage 2 then held under 3 GB at 2 min 36 s
      (2,953 MB) where it holds 6.8 GB with the cache. It was stopped
      twice, by its own guard: once at the commit floor (1.2 GB free,
      that session's test compiler beside it) and once to give way to its
      build at 03:05. Left: about 14 minutes of the machine with no build
      of another session in them. Still partly.
- [>] RL15. Sanitizer runs of the compiler itself through the C path (ASan, → merged into VF14 (competitive-roadmap.md), Dec 4 2026; its text is kept there.
- [>] RL22. Two independent paths kept on purpose: our backend and the C path. A → moved to end-roadmap.md (partly done; continuing obligation), Dec 20 2026.

- [~] RL25. Every target's ABI tested against C: calls into C and callbacks from C
      (`qsort`) on every target (M).
      qsort and bsearch call Fides comparisons on the three Linux targets.
      Nov 15: `tests/bootstrap/test_verify_abi_c_records.fd` — 16-byte
      records sorted and searched through C with i32 results of both signs,
      labs and memcmp; suite-all.sh runs it on every lane. Nov 17:
      `tests/bootstrap/test_verify_abi_c_mixed.fd` (f64 arguments mixed
      with i32 and pointers in one C call: ldexp, frexp, modf, strtod,
      fmod); `tests/nattools/rl25_abi_lanes_check.sh` runs both tests on
      every lane the host has (C, pe_ir, `--nat`, the three Linux targets
      native and through C, wasm32-wasi) against their expected output;
      `tests/nattools/tg15_win_dll_check.sh` for DLL imports on `--nat`
      (docs/archive/verification/rl9-rl25-checks-2026-11-17.md). Nov 18: the C
      path keeps extern "C" names (codegen_c.fd extern_func_names: `ldexp`
      was called as p_ldexp_user). Left: a recorded run on Windows (pe_ir,
      `--nat`), WASM and macOS with the final compiler; a Fides function
      passed to an imported C function (ldyn, `--nat` IAT) needs an
      adapter (ConstFnRef gives C the address of a function that takes
      `__env` first), as pe_ir's c_adapters and the C path's `__c_fn_<f>`
      have.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — rl25_abi_lanes_check passes on C, pe and nat, the C cross
      lanes (x86_64/aarch64/riscv64-linux, wasm32-wasi) and the native
      records lanes on 3 Linux targets, but native x86_64-linux
      test_verify_abi_c_mixed crashes in libc strtod (invalid memory access
      at 0x8). Left: that; the aarch64/riscv64 dynamic lanes (no target
      glibc here); the macOS lanes.
      Nov 21 (5fb5516, 2g.99): a dynamic x86-64 image now writes a PT_TLS phdr and keeps its TLS block at `fs:[-8]` (a thread's at fs+72) — libc's strtod no longer faults (ldyn_tls_check.sh).
      Nov 23 audit (fid-nov22.exe): C lanes and the mixed-callback lanes
      pass; the nat/x86_64-linux record-callback lanes miscompile — sorted
      records come back in a repeated first element's order
      (`1:10 1:10 1:10 ...` instead of ascending), the same class of
      native-lowering defect as 2g.118. aarch64/riscv64 dynamic lanes
      skipped (no target glibc), macOS lanes unrun.
      Dec 24 focused check (release/fid.exe, FID_VERIFY=1, explicit
      `--nat --target x86_64-windows`): both test_verify_abi_c_records
      and test_verify_abi_c_mixed built and matched every expected output
      line. The script's no-target `--nat` lane selected C/Linux and could
      not run because zig is absent; that is not an ABI result. Left: the
      native x86_64-linux record-callback defect, aarch64/riscv64 dynamic
      lanes and macOS.

## Track DB — Debugging and visibility (10)

- [>] DB10. Symbol maps for every image we write, readable by `addr2line`-style
      tools: merged into DB1 (Nov 22) — one debug-info goal. Verified before
      the fold: wasm "name" sections and Mach-O __DWARF green on both macOS
      targets in db10_check; open legs (lldb, `llvm-dwarfdump --verify`,
      dbg-check.py tail, DB3's PDB) now track under DB1.

---

## Order of work

1. **Measure and protect first:** SP2, RL8 (encoder oracles), RA15 (allocation
   checker on the existing `nat_ir` allocator), ME4 (IR verifier), RL3. These
   make every later change safe.
2. **The machine layer:** MI1–MI11, then the ports in order MI12 (AArch64),
   MI13 (RISC-V), MI14 (x64), each gated on unchanged suite results. RA1–RA8 come
   with it: one allocator for all three.
3. **SSA:** ME1–ME5, then ME3 (mem2reg), which multiplies what every later pass
   can do.
4. **The rules mid-end:** ME6–ME19.
5. **Whole program and language facts:** WP2–WP9, LF1–LF9, LF13.
6. **Speed:** SP5–SP8 once the machine layer is in place.

The x64 port (MI14) needs the agreement of whoever owns `pe_ir.fd` at the time:
it replaces that file's lowering.

## What we do not do

- An LLVM IR or C++ API compatibility layer: the C path is our LLVM.
- Exception tables and unwinding for exceptions: Fides has none (DB6 is for
  debuggers and profilers only).
- A JIT tier: `fid run` interprets, and compile speed (SP) makes builds fast
  instead.
- A second front end language for rules: the rules are Fides data.

## Moved here on Dec 4 2026 from competitive-roadmap.md

> These goals kept their IDs and their whole text; competitive-roadmap.md keeps a `[>]` line for each.

### Track CS — Compile speed (competitive)

- [~] CS1. `emit` of hello world under 0.5 s (release D9), then under 0.1 s (L).
      Nov 22 audit: NOT done — best on record 631 ms, ~0.7 s through
      pe_ir after an edit; lower 185-275 ms, iropt 70-180 ms and native
      code 43-310 ms rerun every build, and the lowered-IR cache measured
      4.5x slower than lowering. CAVEAT: the Nov 22 mecache FAILs are NOT
      regressions — h_damaged.log fails on a core.fd:607 type error
      (nat_win_call 10 args, wants 11); Nov 21's pass is the last clean
      Nov 22 evening: DONE — the e-graph memo now runs WITH the skeleton.
      mec_delta (ir_ser.fd) appends: the instructions the skeleton put
      only into rewritten block lists (collected from the appended zone
      only — pulling existing bodies in exposed the delta to what it
      cannot serialize), their metas from the first appended id on, and
      the final next_value; mec_apply appends sequentially and grows
      inst_at/metas to next_value; the egraph memo key now mixes
      g_eg_skel (switches must not cross). A delta that does not
      round-trip is simply not recorded (mec_note verifies against a
      hash covering inst_at, value_metas and next_value). Validated with
      a -O0 fid-mec under suite load (build/mecache-check-v4.out):
      mecache-check 11/12 — hello/families/unary executables
      BYTE-IDENTICAL memo-off/cold/warm, 205/205 recorded and hit,
      kill-switches and damaged-file behavior right; TIME=1 rows:
      egraph 760 ms cold -> 148-150 ms warm (-80%), rules 262 -> 178.
      The remaining lever for the 0.5 s target is lower (185 ms) +
      iropt (68 ms); the memo's one boundary: a function whose LOGGED
      rewrite is a string constant records nothing (interning a ConstStr
      on replay is unimplemented) — it recomputes, correctly (rulesrand's
      1 of 245).
      Done: ~360 ms (Nov 2, fidesc); ~370 ms internal build time today
      (`fid emit hello.fd --target x86_64-linux`, ~780 ms wall incl. process
      start; type check ~85, borrow ~170, mid-end ~170).
      Nov (this session, -O2 fid-dev, hello `--nat` with the CS2 artifact
      and the CS6 binary fn-cache both warm): **631 ms total** — frontend
      138 ms (stdlib deser 45, tc register 19, typecheck 25, escape+secrecy
      16, lints 6, mono 17, borrowck 0), lower 185, mid-end 256 (iropt 68 +
      rules 48 + egraph 140), native code 43 (alloc+emit 8 on cache hit).
      The trusted-core skip was extended to escape/secrecy report passes and
      the lint body-walk (typecheck 43→25, escape+secrecy 27→16, lints 12→6
      ms vs before the extension); all escape/secrecy expected-fail tests
      still fire and lint output is unchanged. Summaries still flow through
      the fixpoints — only trusted bodies' reporting is skipped.
      Left (the 0.1 s stretch): lower 185 + mid-end 256 are now ~2/3 of the
      time — both per-decl work on the merged stdlib that nothing caches;
      stdlib deser itself is 45. Frontend is no longer the bottleneck.
      Nov 8-9 (`fid`): native code only for what main reaches (and what it
      names), iropt on those only: hello's executable 127 KB -> 33 KB. With
      the compiler itself built at -O2 (split into 8 units, `split-c`) hello
      takes 1.7 s instead of 6.4 s (type check 0.36 s, borrow check 0.19,
      lowering 0.45, native code 0.09; `[prof]` lines on `emit`).
      Nov 17: rules + e-graph memoized per function across builds
      (compiler/ir_ser.fd mec_*, FID_MECACHE, default on;
      docs/archive/perf/mid-end/cs1-midend-memo.txt; tests/tooling/mecache-check.sh).
      On a synthetic module of 300 functions (probes built by the Nov 16
      compiler): rules + e-graph ~400-500 ms with the memo off, ~430-480 ms
      cold, ~27-36 ms warm. Left: hello's cold/warm rows with this run's
      compiler (`TIME=1 tests/tooling/mecache-check.sh`).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — `TIME=1 mecache-check.sh` (--nat) passes every line: hello
      cold 179 misses recorded, warm 179 hits and the same bytes, the off
      modes and a damaged memo handled; rules + e-graph 22 + 42 ms with the
      memo off, 19 + 9 ms warm. Left: hello is not under 0.5 s: about 0.7 s
      internal through pe_ir after a one-line edit and 2.4 s through --nat
      (loaded machine); lowering, iropt and native code still run in full
      on every build.
      Nov 22 (`release/fid-nov22.exe`, a stage-0 self-hosted build of the
      merged tree at -O1/-O0 — a -O2 fid is faster): `emit
      tests/bootstrap/hello.fd` with the output removed first, three runs:
      total build 425, 426, 463 ms (typecheck ~180, lower ~172, iropt ~97,
      native ~155). Under 0.5 s on a deliberately slower-compiled fid;
      the 0.1 s stretch stays open.
- [~] CS3. Borrow checking linear in program size (release D8) (M). On the
      Nov 22 audit: mostly done — prefix queries are table lookups
      (borrowck.fd:2029-2072), remaining scans are not program-size, and
      cs3-borrowck-scaling.sh PASSES flat to 160k lines (29-33 µs/line).
      Nov 22 measured (build/cs3-1m-check.out, roadmap sizes 10k/100k):
      29,297 ns/line at 10k and 32,162 at 100k — FLAT (ratio 1.10
      against the script's budget of 3). The 1M leg OOM'd on one
      536,870,920-byte allocation with the suite co-loading the machine
      (half a GB in one table: 2^26+1 words, value-id-indexed); a quiet
      rerun is queued (build/cs3-1m-retry.out, fires at >=15 GB free).
      The old 1477 s at 1M (benchmarks.md, Nov 17, -O0 stage-0 class)
      predates the flat-table fixes and may also count map teardown
      (the [time] borrowck mark spans free_maps, compiler.fd:5475-5528).
      The CS8 "prefix queries remain" note is stale.
      compiler itself: 16 s (Nov 6).
      Nov 8: the reference-escape check iterates its fixpoint only over the
      functions whose result can hold a reference (scalars, strings and
      declared types cannot), not every function. With the -O2 compiler the
      borrow check of the compiler is 5.4 s.
      Nov (later): `release_dead_borrows` no longer scans every live borrow
      per statement — borrows are bucketed by the statement after their
      last_use (`dead_at`), released in one batched pass with per-call
      key->index maps.
      Later: the remaining keyed scans are gone — borrow entries are
      tombstones (borrowers.clear() / borrower=None instead of Vec.remove,
      so positions never move) behind eagerly maintained maps: sb_ix /
      mb_ix / bo_ix for exact queries and sb_pfx / mb_pfx prefix-count maps
      for the "inclusive" queries (prefix = range, still not hashable as an
      exact key). `declare_var`'s per-var release went O(live borrows) ->
      O(1). Borrow-dense synthetic (500 vars, 1500 borrows): ~2.3 s -> ~135
      ms (~17x); borrowck of the compiler is ~0.16-0.6 s of a ~5 s check.
      All expected-fail borrow diagnostics byte-identical.
      Alias CN35 (cons-roadmap.md, was [~]), merged here Dec 4 2026. Its entry, as it was:
        CN35. The compile-speed benchmark at 10k, 100k and 1M lines (M).
        In CI. Finishes BM6, CS3, CS5.
        Today: Nov 16 build: at 100k lines Fides took 15 to 95x the rivals'
        debug builds (`check` 70 s, native 327 s); at 1M lines `fid check`
        took 3,422 s against 82 to 185 s, and the native build was stopped
        after 5 h 34 min. Since then CS3 says the borrow check is flat to
        160k lines and SP12 that lowering grows less; the benchmark was not
        re-run, and the 1M leg ran out of memory on one 536,870,912-byte
        table.
        Done when: `bench/compile-speed.sh` runs at the three sizes with the
        release compiler on the quiet machine and its table is in
        benchmarks.md: at 100k lines `check` and the native build within 3x
        Rust and Zig debug builds and within 10x Go; the 1M leg completes;
        the script runs in `bench.yml`.
        Dec 2: partly (table in docs/benchmarks.md, the Dec 2 rows). Run with
        build/lang-b/fid-dev.exe (the Dec 2 tree, a development build; busy
        machine, load 7.8 to 12.6): at 100k lines `fid check` 6.86 s, native
        46.05 s, through C 39.28 s; Rust 12.03, Go 2.71, Zig 9.72, clang
        6.72 s. `check` is within 3x Rust/Zig and 10x Go (release/fid.exe:
        3.19 s, 1.99 s of it once the lock-check lowering is gone, CN34); the
        native build is not (limit 27 s): iropt takes 80% of it (paramrange
        14.2 s, inline2 6.0, midend 5.4, ICF 3.2 at 100k with release/fid.exe).
        The 1M leg: `fid check` 37.6 s (was 3,422 s on Nov 16; Go 82, Rust
        185, Zig 102 s build, Nov 17), `dump-c` 71 s and 4.5 GB; the native
        build was not run: about 14 GB of memory (CN39), more than the
        machine had free. bench.yml now runs `SIZES="hello 10000 100000"
        bench/compile-speed.sh` (setup-go added); the 1M leg stays a local
        run. Left: iropt's time (and memory) at scale, then the 1M native leg.
- [~] CS4. Self-compile under 60 s (release), then under 10 s (L). Nov 9: 74 s
      Nov 22 audit: under 60 s MET — release/gate-nov21-c.log records
      dump-c in 32 s with the -O2 stage 0; the fixpoint caveat is
      superseded (FIXPOINT OK + RELEASE OK at :12-13). Precise gap: under
      10 s (lowering 19.7 s, C gen 10.3 s, front end 8.7 s); and the
      -O0-built release/fid.exe takes 368 s for the same work — the bar
      is met by the -O2 class only.
      with the compiler built at -O2 (8 split units), against 229 s at -O0;
      the -O2 compiler emits the same C (fixpoint). Of the 74 s: type check
      18 s, borrow check 5, mono 5, lowering 24, C generation 20.
      Later (this machine): `dump-c compiler/main.fd` on the -O2 release
      compiler ~25 s wall (71.9 MB C) — the 60 s target is met; <10 s
      remains. With the same release binary, `check compiler/main.fd
      --time` reports type check ~23-30 s on a loaded machine (was ~29 s
      before the CS8 tables on a comparable run — noisy machine, treat
      ±20%). `fid-dev.exe` is -O0: expect ~11x inflation there.
      Next: the <10 s stretch — measured (this session, -O2 fid-dev,
      `dump-c compiler/main.fd`, 22.9 s): the premise that frontend work
      dominates is stale at -O2. Real split: frontend to mono ~5.7 s
      (imports ~1.3, typecheck ~2.9, escape+secrecy ~1.5), **lower 16.4 s +
      C codegen 6.1 s = ~22.5 s of the 22.9**. `FID_C_REACH=1` (new, opt-in)
      applies reach_keep_set to the C path — verified the filtered C still
      compiles and runs — but on the self-compile reach keeps ~97% of fns
      (73.6→71.4 MB C; lower unchanged): it only pays off on small programs
      (a `use vec` hello: −7.5% C).
      `FID_IRCACHE=<file>` (opt-in, this session): the CS6-style per-function
      *lowered-IR* artifact — `compiler/ir_ser.fd` (620 lines: `IrFunction`
      codec over all 45 `Inst` variants; key = `aw_func` AST hash, salt =
      signatures+decl context; spawned `__own_*` helpers and `own_types`
      deltas replayed with the fn; strings re-interned). Verified correct:
      hit-vs-miss and miss-vs-nocache C byte-identical incl. `use vec`
      programs, truncated file falls back. **Measured negative**: warm hit
      ~6.9 s vs fresh ~1.6 s on a `use vec` hello (~4.5x slower) —
      deserializing an `IrFunction` costs ≈ lowering it (same Vec/Inst
      construction plus decode), the salt+per-fn key pass serializes every
      signature and fn AST each build, and the artifact is ~126 MB for a
      trivial program. Post-lower is the wrong cache point: CS6's
      post-encode native bytes replay cheaply because the cached payload is
      opaque; IR is not. Left for <10 s: make `lower()` itself faster —
      profile for hot spots (the pass is per-fn linear work today), or cut
      what it lowers; there is no artifact shortcut here.
      Nov 22 re-measure (best of 5, `emit --nat`, -O2 fid): the 4.5x warm
      loss no longer reproduces (SP13's byte codec shrank the artifact),
      but it is still a wash-to-loss: plain hello 3403 ms warm vs 3321
      no-cache, `use vec` hello 3433 vs 3373; core's IR alone is an
      11.4 MB artifact. Verdict unchanged: post-lower is the wrong cache
      point. The opt-in gained real off-values, `FID_IRCACHE=auto` paths
      (pruned and full builds in separate files), per-entry check words
      (ver 3) and a stats line — release-roadmap D9,
      tests/tooling/ircache-check.sh.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — `dump-c compiler/main.fd` with the -O2 compiler (8 units)
      takes 57 s wall for today's 361K-line tree (121 MB of C): under 60 s.
      Lowering (33 s by [prof]) and C generation (19 s) dominate; type
      check 4.8 s, borrow check 0.7, mono 0.6. Left: under 10 s;
      test_lower_lookups is right on ccompile and emit but `run` panics
      (extern strlen is not available in the interpreter); no fixpoint or
      suite check in this run.
      Nov 29: the code generator's per-call list scans and its frame maps were
      quadratic (docs/reference/compiler-speed.md, Nov 29); `fid emit
      compiler/main.fd` by an emit-built compiler went from about 15 to 17
      minutes to 10 (native code 614 s to 266 s), and `--debug` to 167 s. The
      60 s and 10 s targets are not met.
- [~] CS5. Parallel front end and code generation on all cores (L).
      Nov 22 audit: NOT done — all parallelism is opt-in slices (lex
      FID_PAR, borrowck 64+ units, escape/secrecy reporting, nat codegen
      FID_NAT_PAR; the five spawn sites in compiler/ are the only ones);
      parse, body typecheck, mono, lowering, iropt, C and pe_ir codegen
      are sequential. par_check ok. What is parallel is too small to pay
      for the spawn (borrowck ~15 ms of hello's 147-251 ms front end).
      Done (borrowck slice, opt-in): `FID_PAR=N` splits the borrow check's
      function set across N workers (own `BorrowChecker` each, chunks merged
      in order — diagnostics byte-identical to sequential, verified on an
      80-function borrow-error file). Units pass as chunk bounds over a
      shared read-only `g_bc_units` (spawn args must be `@send`; `Vec<Func>`
      is not). The spawn table `p_thread_entries` was raised 2048 -> 8192 in
      both codegens — the compiler's own ~4.9k functions overran it
      silently. Measured: borrowck of the compiler 7.9 s seq vs 10.1 s par
      (-O0, loaded machine) — a net loss: borrowck is now a small share of
      check post-CS3, and OS-thread spawn + join overhead exceeds it. Left
      (the real targets): imports and escape+secrecy are the same per-unit
      shape and are the larger phases (imports ~1.3 s, escape ~1.0 s,
      typecheck ~1.3 s vs borrowck ~0.16 s on a quiet check); imports has
      name-set ordering constraints.
      Escape and @secret reporting passes parallel too (FID_PAR=N, opt-in;
      escape.fd esc_par_report, secrecy.fd sec_par_report): summaries are
      fixed after the fixpoint (the reporting pass writes none), each worker
      copies the tables it needs into buffers of its own and keeps no shared
      value (owner counts are not atomic), chunks never split an impl block
      or the trait impls (par_chunk_bounds; the borrowck slice now uses it
      and gives each worker its own copy of the LG3 tables), and messages
      are merged in order with the dedup rule, so output is byte-identical
      (tests/par/par_check.sh, docs/reference/compiler-speed.md). Left:
      type check of bodies and import resolution (compiler.fd), plus a
      measurement on check compiler/main.fd --time.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — tests/par/par_check.sh: ok; escape (75 messages) and @secret
      (70) give the same output with FID_PAR=2, 4 and 16;
      test_escape_par_fail, test_secret_par_fail, test_par_chunks and
      test_par_escape pass on run, ccompile and emit. Left: type check of
      bodies, import resolution, lowering and code generation are not
      parallel; FID_PAR is opt-in; no timing comparison was run.
      Dec 24 later: SP9's isolated-subprocess body typechecking and ordered
      state/message merge now pass the focused current-source 1/2/4/16-worker
      and corruption-fallback matrix, including parent-rerun real-merge and
      diagnostic parity checks. This is another opt-in correctness slice, not
      CS5 completion: lowering/code generation remain, no speedup is claimed,
      and rebuilt-compiler plus performance gates are still open.
- [~] CS6. Incremental native builds per function, under 100 ms for a one-line
      Nov 22 audit: the soundness Left is RESOLVED — build/
      cache-tv-check.out (Nov 22 01:43): irocache-check 0 failed, 0
      mismatches; edits rerun only the edited function and match the
      no-memo build. The nat_ir function cache is on by default for every
      machine-layer emit (main.fd:7921-7927; the "debug-only" comment at
      :7099 is stale). Precise gap: the time — a one-line edit is ~700 ms
      through pe_ir (front end + lowering rerun whole-program, nothing
      caches them); machine-layer edit-reuse 0/240 (SP6).
      Nov 22 evening: with the e-graph memo live under the skeleton
      (CS1's note), a warm rebuild also skips ~80% of the e-graph's
      per-emit time; the remaining 700 ms -> 100 ms path is the same
      wall as CS1's (front end + lowering rerun whole-program).
      change (L).
      Done: whole-output incremental caching on `emit`, `ccompile`, and `build`
      — `.fides-stamp` records compiler identity, output hash, and every dep
      file hash; unchanged inputs print "is up to date" and do no work, and a
      touched dep correctly invalidates. An in-memory L2 IR cache keys modules
      by source hash within a process. Left: per-function native code reuse —
      the artifact machinery now exists (below) but its text format makes
      the load dominate.
      Artifact cache (opt-in, `FID_FNCACHE=<path>`): per-function record of
      pre-resolve bytes + symbolic fixups keyed by a content hash of the
      whole `IrFunction` (instructions, blocks, value metas, flags) plus a
      module/config salt (layouts, globals, externs, trait tables, function
      set, arch, pass toggles, libfacts). On a key+salt hit the function is
      a synthetic record (same MIR length, trap/call counts, and call edges —
      so postorder and the cold splitter see the same shape); at emit its
      bytes replay at the new offset and fixups re-register against the live
      label space (fn names, string/global data, singletons, and lazily
      re-created panic-line stubs). Verified: miss and uncached emits are
      byte-identical (zero cost when off); hit emits are deterministic
      (converged images equal across runs) and run correctly — layouts can
      legitimately differ from all-fresh images since replays relink.
      Binary format (this session): the cache now uses ast_ser.fd's byte
      codec (AwBuf/ArBuf, `p_file_write_vec`/`p_file_read_bytes` — no
      NUL-through-str), version 2 with a `GBD`-magic header. Measured on the
      -O2 fid-dev, hello `--nat`: 288 KB artifact (was ~550 KB text), and on
      a warm hit `native code` 138→35 ms with `nat alloc+emit` 86→9 ms;
      repeated hits converge deterministically and the emitted binary runs.
      Left: cold-split fidelity is approximate (order can shift), cached
      functions get no line-table rows, and a one-line change still
      recompiles the whole binary (~0.5 s on hello vs the 100 ms target —
      the frontend+mid-end around the cache is the gap, not the cache).
      Nov 13 blocker analysis (fid-dev -O2, hello --nat, all caches warm):
      frontend 125 ms (astcache deser ~40 + typecheck 33 + borrowck 11 +
      mono 18), mid-end 237 ms, native-with-fncache ~30 ms. The mid-end is
      the next cache boundary but it is NOT per-function: iro_inline,
      iro_conv_mark, iro_ipcp/spec/envtrim (iro_pass_on defaults on) read
      and rewrite across the module — a callee change alters callers'
      optimized IR, so a pre-opt per-function key is unsound. Phase C
      needs call-graph transitive-closure keys (or a per-fn/module pass
      split) before hits can skip the mid-end.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      partly — the mid-end memo with sound keys (iro_imc_key, iro_imc_salt):
      irocache-check.sh fails 1 of its 5 steps. Cold and warm builds (22
      misses, then 22 hits and the same bytes), edits 1-3 and the off modes
      pass. Left: FID_IROCACHE_VERIFY=1 reports mismatches on most hits
      (test_irocache_closure 18 of 22, hello 18/21, test_matrix_mul 74/91,
      test_hashmap 98/116) although the executables are byte-identical, so
      the memo is not shown sound (it is already on by default for `emit
      -o` through CB3); a one-line edit still takes 700 ms (target 100).
      Nov 21 (c082ee6, 2g.93): the verify comparison hashes the post-pass bytes of a hit (imc_verify_post) — the mismatches were comparing unlike hashes, not wrong replays.
      Nov 27 (day): llvm-roadmap's SP6 is done (its cache gate and the
      tail-summary gate pass on the -O2 build of 16:19) and SP7 is done
      (relink_check.sh 21 ok on x86-64, AArch64 and `--nat` Windows: an
      edit puts every function back, the changed ones into their places).
      The 100 ms of SP8 is not met (docs/archive/perf/compile-time-2026-11-27.md).
      Alias CB3 (complaint-roadmap.md, was [~]), merged here Dec 4 2026. Its entry, as it was:
        CB3. "Incremental builds are not incremental" (C++, Rust). A one-line
        change rebuilds one function, not the crate (competitive CS6) (L).
        Nov 22: the .fidcache AST/IR cache works (cb1-impcache-check
        passes); the "one-line change recompiles one module" target needs
        a Linux-built fid for the cross-from-linux validation.
        Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
        partly — the mid-end memo is on by default and reruns only `tri main`
        after the one-line edit of test_cb3_one_edit.fd; nat_ir hits all 308
        functions on a warm build; outputs are right. Left:
        cb3-incremental-check.sh fails 3 checks: pe_ir's function cache misses
        1 function on an unchanged rebuild and 2 after the edit (want 0 and
        1), and nat_ir re-emits pe_win_dl_load/find/unload/call on every warm
        build. The front end still runs on the whole program (~1.0 s wall per
        edit through pe_ir).
        Nov 21: see CS6 — the memo-verify mismatches (2g.93) were the comparison, not the replay.
      Alias CN36 (cons-roadmap.md, was [~]), merged here Dec 4 2026. Its entry, as it was:
        CN36. A one-line change costs a quarter of a clean build (M).
        Finishes CS6, SP8.
        Today: a one-line edit takes about 700 ms against a 100 ms target
        (CS6). The function cache reuses 273 to 275 of 275 functions after an
        edit (SP6); the back end starts over; the build cache keys the whole
        program.
        Done when: at 100k lines the build after a one-line change takes at
        most 25% of the clean build on the quiet machine; hello under
        100 ms; the numbers are in this entry.
        Dec 2: measured, not met (build/lang-b/fid-dev.exe, the main
        session's build of the Dec 2 tree, a busy machine): `emit` of
        gen_lines.py's 100k-line program 50.6 s clean, 47.5 s after
        `gen_lines.py --touch` (one constant of w0) with every cache the clean
        build left: 94% of the clean build. The front end, lowering and the
        whole of iropt run again (iropt is 80% of the build, CN35); only the
        backend's function cache is reused. Hello: an emit with nothing
        changed answers from the stamp in 79 ms (D9 check), an edit rebuilds
        in 626 ms. Left: iropt results kept per function across builds (the
        rules/e-graph memo, CS1, does this for two passes only) and the front
        end re-checking only what the edit reaches.

### Track VF — Verification, in place of years (competitive)

- [>] VF2. Random programs compared with an equivalent C program, built by Clang and → moved to end-roadmap.md (partly done; continuing obligation), Dec 20 2026.

- [>] VF3. Coverage-guided fuzzing of the lexer, parser, typechecker and every → moved to end-roadmap.md (partly done; continuing obligation), Dec 20 2026.

- [>] VF4. Run every optimizer pass on and off over the whole suite: output must not → moved to end-roadmap.md (partly done; continuing obligation), Dec 20 2026.

- [~] VF6. Translation validation: a checker proves each optimized function matches
      Nov 22 audit: the Nov 21 failure is largely fixed — build/
      tv-check-rerun.out: 22 faults caught none missed, 0 rejected, SMT
      obligations all proved; tv-check still fails on 1 SMT example of 9.
      Remaining: that example, the SUITE=1 suite-wide run, licm/inline/
      module passes.
      the original, on a chosen set of passes (XL).
      Scoped (Nov 7): docs/verification/translation-validation.md — witnesses
      from each iropt pass checked by a separate small checker, SMT for
      straight-line code. Nothing built: it needs a `--validate` mode in
      `compiler/iropt.fd`. Open.
      Done (Nov 16): `compiler/tv.fd`, on with `--validate` or
      `FID_VALIDATE=1`. Witnesses for fold, dce, gvn and the SSA round trip
      (the id correspondence; effects kept in order on equal operands, folds
      evaluated at their type, may-panic values kept or covered by an equal
      one that runs first), random-input runs for every per-function pass
      (llvm RL5); a rejected result is undone. Test
      `tests/bootstrap/test_ssa_validate.fd`. Left: a suite run with it on;
      licm, inline and the module passes; SMT for straight-line code.
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      failed — the validator does not catch the miscompiles it is meant to.
      tv-check.sh: 3 failed. The self-test (24 cases) and the SMT examples
      (9) are as expected, but faults injected into main_run after inline,
      gconst, fold, forward, sccp and dse are not caught (6 of 12), and the
      program printed 43 instead of 42: an injected miscompile reached the
      executable. test_ssa_validate and test_tv_inject each get 1 rejected
      result (Str_drop: pass inline2 rejected), and the tests produce no
      SMT obligation. So the Nov 16 "Done" does not hold: these passes are
      not validated yet. Left: catch those faults, triage the inline2
      rejection, SMT obligations, then the SUITE=1 run.
      Nov 21 (c082ee6, 2g.90): tv distinguishes a real fault from a witness out of scope (`n/a` when inline2 changed the blocks) and injects into values the output depends on (tv_live_of).
      Dec 24 focused current-source validation: FID_VERIFY=1 native
      x86_64-windows builds of tv_selftest_main and tv_pairs_main printed
      "tv selftest ok" (26 cases, 26 as expected) and "tv pairs ok" (78 pairs,
      78 as expected). The self-test also wrote all nine SMT-LIB examples.
      Neither a z3 module nor executable was available, so those obligations
      were generated but not proved in this run. No SUITE=1 or compiler fault-
      injection run was performed; those gates remain. Still partly.
- [>] VF7. Mutation testing of the compiler: a broken pass must fail a test (L). → moved to end-roadmap.md (partly done; continuing obligation), Dec 20 2026.

- [>] VF8. Line and branch coverage of `compiler/*.fd` over 90%, reported in CI (L). → moved to end-roadmap.md (partly done; continuing obligation), Dec 20 2026.

- [~] VF9. A written formal semantics of the core language (XL).
      Nov 22 audit: the entry lags the tree — docs/verification/
      semantics-2.md covers floats, strings, enums, generics, closures,
      references, effects, concurrency, memory, traits/regions/async
      (§5-§19), each rule tied to test_verify_semantics_ext.fd; the
      "Left: floats, strings..." list is done. Remaining (its §22): no
      mechanisation in a proof assistant.
      First piece (Nov 7): docs/verification/semantics.md, a big-step
      semantics of the integer core (types, checked/wrapping arithmetic,
      casts, shifts, short circuit, `if` values, loops, match, calls,
      structs, `Vec<i64>`), each rule tied to its reference section; its
      arithmetic rules are the C prelude of `gen_vs_c.py`, so VF2 tests the
      compiler against it. Left: floats, strings, enums, generics, closures,
      references, effects, concurrency, memory; mechanisation.
- [~] VF11. A proof of the memory-safety claim on a small core calculus (XL).
      Nov 22 audit: the entry lags the tree — beyond the pen-and-paper
      calculus there is a machine-checked bounded model (scripts/verify/
      own_model.py: CoW, boxes, structs/enums, closures, Rc, two refs)
      and own_diff.py comparing the lowering against it; the check
      exists (last artifact: 1 failed). Remaining: the mechanised
      proof-assistant proof and a green model check.
      First piece (Nov 7): docs/verification/memory-safety-core.md — the
      calculus of proposal 0004's ownership rule, its invariant and a
      pen-and-paper preservation/progress sketch, with the five compiler
      checks it rests on (escape check, borrow checker, the lowering's
      dup/drop insertion, thread copies, collection drops). Left:
      mechanising it, proving the lowering is that translation,
      copy-on-write, structs/enums/closures/regions/Rc.
      Dec 24 focused model check: `own_model.py --size 4 --self-test`
      explored the base calculus (70,771 programs, 46,671 accepted) and all
      five extensions with zero failures, and caught all 17 mutants;
      `own_diff.py --self-test` also passed. This is the bounded Python
      model, not the proof-assistant proof. The compiler differential run
      and the mechanised preservation/progress proof remain.
- [>] VF14. AddressSanitizer, UBSan and ThreadSanitizer through the C path, in CI → moved to end-roadmap.md (partly done; continuing obligation), Dec 20 2026.

- [~] VF17. Chaos tests: dropped connections, full disks, out of memory, clock jumps
      (L).
      Done (Nov 7): `scripts/verify/chaos.py` + `tests/verify/chaos.fd`.
      Run: dropped and reset connections, half responses, a closed stdout and
      missing files are handled on ccompile and emit; findings C1 (no read
      timeout: a silent server hangs the client), C2 (emit `read_file` of a
      missing file panics), C3 (emit names a stack overflow "invalid memory
      access"), C4 (Linux: `file_append` reports success when the disk is
      full), C5 (out of memory aborts with SIGABRT). Left: clock jumps
      (libfaketime or a VM), partitions between machines.
      Nov 22 (WSL kali, chaos.c by fid-nov22.exe, gcc 15): `chaos_linux.py
      clock` — 20/21 cases pass over no jump, realtime ±1 h and all-clocks
      +1 h through clockjump.so (the project's own LD_PRELOAD shim; no
      libfaketime needed): sleeps, tasks, timeouts, tokens, cosleeps and
      waitfds all keep their real times under the jumps. The one failure:
      "clock tasks (all clocks +1h)" wakes 600/300/900 instead of
      300/600/900 — all deadlines expire at the jump but the runtime
      dequeues them out of deadline order. `chaos_linux.py partition`
      (two user namespaces + veth + nftables, `unshare -rn`): 4/6 —
      whole-answer fetch, mid-answer read timeout, heal-after-2.5 s and
      connect-timeout all pass; the two blocking-with-no-timeout cases
      (mid-answer read, connect into the partition) hung and were killed
      at 12 s — a caller without a timeout never learns the link is dead.
      Dec 19 (a reading of the C runtime in codegen_c.fd,
      no run): the timers are dequeued in deadline
      order. The heap orders by wake time and then by
      creation (__p_th_less), and __p_pl_due pops it
      while the top's time has come and makes each
      task ready. A jump that takes all three
      deadlines of the clock "tasks" case at once
      (300, 600 and 900 ms) makes the three tasks
      ready in one pass of the poller; they go to
      the global queue and idle workers are woken
      for them (__p_mn_ready), so the order they
      print in is the order the workers take them
      and reach the print: 600/300/900 is one
      sample of that, not a queue that lost its
      order. Left, a decision first: tasks made
      ready together run in wake order (the
      scheduler would have to serialize them), or
      the chaos check accepts any order of the
      three lines for the all-at-once case. The two
      partition cases without a timeout stay.
      Dec 24 portable judgment slice: chaos.py now rejects a crash even when a
      scenario's ordinary predicate would accept its nonzero exit, validates
      every chaos_linux.py RESULT record, and reports malformed JSON/schema as
      a failed scenario instead of raising in the host driver. The new
      tests/verify/chaos_judge_test.py covers crash/timeout precedence,
      deliberate stack-overflow classification, known-finding strictness and
      backend-specific findings, valid/malformed/missing helper results: 10
      unit tests passed. No real host/Linux chaos scenario was run; full-disk,
      OOM, clock, partition and fixed-finding integration gates remain.
      Still partly.
- [>] VF18. Sharded tests on thousands of task and thread interleavings (L). → moved to end-roadmap.md (partly done; continuing obligation), Dec 20 2026.

### Track TL — Tooling (competitive)

- [~] TL5. Debugger support with line tables on every platform (release N9) (L).
      Nov 22 evening: `fid debug` is wired — cmd_debug (main.fd) reads
      the file and runs compiler/debugger.fd's Debugger_new/Debugger_run
      with the same flow as fidesc's; usage line added. Fixed on the way:
      debugger.fd's bare `use compiler;` (it poisoned the whole import
      set of any importer — use compiler::compiler; now) and its private
      int_to_hex clashing with string.fd's (renamed dbg_int_to_hex).
      Left: a run of the interactive session as validation (the module
      checks clean; the command needs a tty).
      Nov 22 audit: mostly done — line tables on every platform
      (nat_enc.fd:3994-4003 DWARF, :8154-8160 Mach-O, :3708-3709 PE;
      pdb.fd writes a real PDB, DB3 validated Nov 21); `fid replay`
      replays --record traces (main.fd:346-347). Precise gaps: `fid` has
      no interactive `debug` command (compiler/debugger.fd is wired into
      fidesc only), and DB4 variable locations are open (no
      DW_TAG_variable in images) — the real remaining work.
     Done: `-g`/`--debug` on `fidesc emit`/`build`/`ccompile` — PE gets
     `.debug_abbrev/.debug_info/.debug_line/.debug_str` (DWARF v4, per-instruction
     line tables); the C backend emits `#line` back to `.fd` source and passes
     `-g` to the C compiler. Left: port DWARF emission to `compiler/*.fd`
     (self-hosted `fid` doesn't emit it), variable/location DIEs, ELF/Mach-O.
     Nov 15 (checked): the note is behind — `fid` writes `.debug_line`
     (DWARF 4) for the input file's functions on the three Linux targets
     (compiler/nat_enc.fd nat_debug_line, nat_ir.fd line rows; llvm-roadmap
     DB1/DB2). Still left, in files of the backend group: `#line` in the C
     that compiler/codegen_c.fd writes (it has none), CodeView/PDB for
     pe_ir (DB3), variable locations (DB4), Mach-O.
     Nov 16, C path: `fid ccompile -g` writes `#line <n> "<file>.fd"` before
     each source line of the input file's functions and methods (the
     lowering's source lines; a `#line` back to the C file after each), and
     passes -g to gcc/clang/zig cc; the directives are inside function
     bodies, so `split-c` keeps them with their function. Off without -g
     (the fixpoint's C is unchanged). test_cback_debug_info.fd. Left:
     CodeView/PDB for pe_ir (DB3), DB4, Mach-O, cl.exe's /Zi, imported
     modules' functions (only the input file's get lines).
     Nov 16, default Windows backend (not run yet): `fid emit --debug`/`-g`
     (or FID_PE_DEBUG=1) writes DWARF 4 line tables and function entries
     for the input file into the PE (llvm DB3; gdb, lldb, llvm-dwarfdump
     read them; scripts/pe-dwarf-check.py). Left for Windows: a PDB for
     Visual Studio and WinDbg (DB3), variables (DB4).
     Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
     partly — tl5-lines-check.sh: ok (13 lines): `ccompile -g` writes
     `#line` to main.fd and to an imported module and runs; Mach-O
     __DWARF line tables for aarch64 and x86_64 macOS (none with
     FID_NAT_OFF=debug); pe_ir -g passes pe-dwarf-check and runs;
     test_cback_debug_info is right on run and ccompile. Left:
     macho_dwarf_unit misses 2 of its 25 lines (nat_dbg_written_path
     writes a relative lib/util.fd as util.fd, so __debug_line is 107
     bytes, not 111): the expectation or the path rule must change; lldb
     on a Mac not run; variables (DB4).
     Nov 24, cleared: nat_dbg_written_path now derives main_dir for a
     no-directory input by anchoring on an absolute source path, so
     lib/util.fd is written under lib/ — macho_dwarf_unit passes all 25
     lines (__debug_line is 111 bytes, `file 2 lib/util.fd`). Left:
     lldb on a Mac not run; variables (DB4).
     Nov 25 (fid built from the 905d756b tree): variables done on Windows.
     `fid emit --debug -g` of test_pe_dbg_vars.fd: 25 of 25 expected values
     read through the DWARF with 2 steps and 2 function breakpoints
     (pe_dbg_run_check.py), 22 of 22 read through the PDB alone with
     dbghelp, as Visual Studio and WinDbg do (pe_pdb_locals_check.py);
     pe_pdb_check.py --unit passes; `fid debug` runs scripted sessions
     (`--echo`, fid-debug-session-check.sh: ok); tl5-lines-check.sh ok.
     Left: lldb on a Mac, which only CI can run (macos-native.yml now has
     the step, tests/nattools/macos_lldb_check.sh: breakpoint, variables,
     bt, dwarfdump --verify); `-g` without `--debug` inlines small
     functions and loses their lines (BG243); C variables are v0..vN in a
     `ccompile -g` build (BG244); nat_ir location lists are one byte wide
     (BG245).
     Dec 24: that final paragraph was stale. BG244 and BG245 are in the
     done roadmap; BG243 now has nat_ir inline records and PDB inline
     sites. New direct coverage is tests/nattools/nat_inl_unit.fd (typed
     NatDbgInline callee/declaration/call lines, non-empty code range and
     no-record fallback), and c_dbg_names_unit.fd's no-debug expectation
     now follows OM62's scalar C local rather than the retired fixed-stack
     slot form. Focused runs: nat_inl_unit and all 11 c_dbg_names_unit
     checks pass; pe_dwarf_inl_check and llvm-dwarfdump --verify pass;
     pe_dbg_run_check passes the optimized PE's inline checks (4 of 23
     optimized variables available, so not a strict variable check);
     pe_pdb_inline_check resolves 3 inline frames through dbghelp;
     dbg_hold_check passes on x86_64/aarch64/riscv64-linux with 9 marked
     variables versus 0 with dbghold off, one-byte entries 3 versus 9,
     and DWARF verification on all three. gdb was not installed, so its
     optional native run was skipped. TL5 stays partly done: the Mac/lldb
     acceptance and the platform debugger session records remain.

## Moved here on Dec 4 2026 from cons-roadmap.md

> These goals kept their IDs and their whole text; cons-roadmap.md keeps a `[>]` line for each.

### B. Test truth: conformance, platforms, oracles (CN11–CN20) (cons)

- [>] CN11. Conformance on every backend, in CI (M). → moved to end-roadmap.md (partly done; continuing obligation), Dec 20 2026.

- [>] CN16. The backends agree on every program of the suite (M). → moved to end-roadmap.md (open; continuing obligation), Dec 20 2026.

- [>] CN18. The miscompile log has no open row (M). → moved to end-roadmap.md (partly done; continuing obligation), Dec 20 2026.

- [>] CN20. Twenty-four hours of fuzzing, nothing found (M). → moved to end-roadmap.md (open; strict-end evidence), Dec 20 2026.

### D. Compile speed and memory (CN33–CN42) (cons)

- [~] CN37. The compiler builds itself in 20 s to C, 2 min natively (L).
      Finishes CS4, SP12.
      Today: `dump-c compiler/main.fd` 43.5 s for 369K lines (type check
      4.9, lowering 11.8, C generation 14.9); `fid emit` about 5 minutes.
      CS4's target is under 10 s.
      Done when: under 20 s for `dump-c` and under 120 s for `emit` on the
      quiet machine with the release compiler; the per-stage times are in
      this entry and in `docs/perf/`.
      Dec 2: not met; two causes fixed (docs/archive/perf/compile-speed-2026-12-02.md).
      Profile of `dump-c compiler/main.fd` (`fid profile --pid` on
      release/fid.exe): C generation's bounds-check analysis
      (checks.fd peir_unchecked_ops) 26% of the run, of it peir_dominators
      9% (element-by-element dominator sets, cubic in a function's
      blocks), lowering 30% (the ownership post-passes lw_rc_stack_vecs
      9%, lw_rc_cancel_pairs 4%), typecheck 18% (compute_func_effects 11%:
      every round rescans every body). Changed: peir_dominators runs the
      same rounds over packed sets (62 blocks a word; 0 differences from
      the old function on 300 random CFGs) and peir_join_stored marks a
      slot's stores once per walk instead of scanning every store per
      block. The C of compiler/main.fd is byte-identical to release/fid.exe's
      but for the build-version line (147,352,658 bytes; the version string
      is 5 bytes shorter). Times, HEAD snapshot, a busy machine:
      release/fid.exe 52.3 s (typecheck 8.7, lower 14.8, C generation
      22.3) and 53.3 s (8.9 / 15.1 / 20.5); this work's build (13 to 14 units
      at -O1, the rest -O0, so its typecheck ran 28.8 s) C generation 16.6 s
      against 20.5 s in the same hour. `check compiler/main.fd` loses its
      23 s of lowering (CN34). Not measured to the end: `emit
      compiler/main.fd` (its peak commit is 4,190 MB, CN39). Left: the
      range analysis itself (peir_range_ops), the ownership post-passes and
      the effects fixpoint (a worklist), each a pass of several percent;
      the secrecy fixpoint once any imported module has @secret (a
      `use crypto;` in compiler/ark.fd on the morning of Dec 2, gone by the
      afternoon, made `check compiler/main.fd` spend 45 s there in another
      session's run: whole-program rounds over every function).
- [>] CN39. Compile memory is measured and bounded (M). → moved to end-roadmap.md (partly done; continuing obligation), Dec 20 2026.

- [ ] CN41. Stage 1 fits the CI runner (M).
      Today: `scripts/build-units.sh` orders the units under 24 GB of
      memory; about 30 minutes a stage on a 16 GB runner; a unit over the
      limit goes down the -O2, -O1, -O0 ladder. `Build fid (one stage)`
      killed the hosted Linux and macOS runners with exit 143 from Nov 23
      to 27.
      Done when: the build step finishes in under 20 minutes on GitHub's
      16 GB Linux and macOS runners with every unit at -O2 (its last line
      says so), and three pushes in a row keep it green.
      Dec 2: not worked on (it needs CI runs, which this machine's sessions
      do not start). Measured here only what feeds it: `dump-c
      compiler/main.fd` writes 147,353,133 bytes of C (HEAD 53c6e0cf), and,
      once stage 0 is a compiler with CN34's change, its `check
      compiler/main.fd` (every build script's stage0-check step) skips the
      23 s of lowering for the lock check.
- [~] CN42. Diagnostics after an edit in under 200 ms at 100k lines (M).
      Today: the language server publishes diagnostics after a save. At
      100k lines `fid check` took 70 s on the Nov 16 build (BM6); after an
      edit on hello the build takes about 700 ms (CS6). No goal states a
      per-edit time for the editor at 100k lines.
      Done when: in the 100k-line project of CN35, the language server
      publishes diagnostics within 200 ms of a save that changes one
      function, measured by the LSP probes of `tests/tooling`; the number
      is in this entry.
      Dec 2: measured, not met. New probe
      `tests/tooling/lsp_edit_latency_probe.py <fid> <file.fd> [--edits N]
      [--limit-ms 200]`: opens the file in `fid lsp`, then changes the
      first function's constant (gen_lines.py --touch's edit) N times as
      full-text didChange and times each publishDiagnostics; exit 1 over
      the limit. With release/fid.exe, median of 3 edits: 1k lines 78 ms,
      10k 265 ms, 100k 2,900 ms (open 3,473 ms). Every edit runs the whole
      front end again (compiler.fd check_text_errors -> build_program; CB2
      skips only modules an edit cannot reach, and this program is one
      module). Left: checking again only the changed function and what
      depends on its signature. Seen on the way, not investigated: in the
      probe's first runs (hello, 1k lines) a didSave sent after a didChange
      got no publishDiagnostics from release/fid.exe `lsp` and the probe
      waited for ever; it no longer sends didSave.
      Dec 24 focused consistency check: the existing CB2 implementation now
      compares top-level item token hashes, propagates changed-name dependencies
      to a fixpoint and supplies skip_bodies to the checkers. lsp_run enables the
      module cache, and both lsp_program_entry and check_text_errors enter
      cb2_request in that long-lived process; an edit therefore reaches the
      incremental checker rather than only reusing whole-module parses.
      PART=A FID=release/fid.exe tests/tooling/cb2-incremental-check.sh passed
      all 12 steps and its checked-body assertions against FID_CB2=off: an
      unchanged request checked 0 of 7 bodies and a one-function edit checked
      2 of 7, with equivalent diagnostics for body/type errors, cross-module
      signature and field edits, sandbox effects and comment-only movement.
      This is focused current-code behavior through the pinned compiler, not a
      rebuilt-compiler LSP run. The Dec 2 measurements remain historical; the
      100k-line sub-200-ms acceptance has not been rerun or met here. Still partly.

### H. Developer experience (CN81–CN90) (cons)

- [~] CN88. Debugging native builds with the standard tools (M).
      Finishes TL5, N9, BG243, BG244, BG245.
      Today: `emit -g` shows 25 of 25 values through DWARF and 22 of 22
      through the PDB with dbghelp (Nov 25); lldb on a Mac was not run;
      variables in optimized builds are open; inlined lines, the C
      variable names `v0..vN` and one-byte DWARF location lists are partly
      done. `fid debug` is wired, and its interactive session was never
      run as a validation.
      Done when: gdb (Linux), lldb (macOS) and dbghelp (Windows) stop a
      program built with `emit -g` on a source line, print the locals at
      `-O`, and give a stack of `fn at file:line`; one recorded session per
      system is under `docs/verification/`; `fid debug` has a recorded
      interactive session.
      Related, not merged (Dec 4 2026 review of overlaps): XT74 (target-roadmap.md), debugging on Android.
      Dec 24: BG243 is now closed by direct nat_ir inline-record coverage,
      decoded PE DWARF and three dbghelp-resolved PDB inline frames;
      BG244's focused unit is all true after updating its no-debug scalar-
      slot expectation, and BG245's dbg_hold_check passes all three Linux
      targets (9 marked variables versus 0 with the hold pass disabled;
      llvm-dwarfdump --verify on each). This recovery round did not add a
      platform debugger session record. Still required for CN88: the
      macOS/lldb run, the Linux/gdb run (gdb is absent here), strict local
      variable checks in optimized builds, and the recorded sessions the
      acceptance text names. [~].

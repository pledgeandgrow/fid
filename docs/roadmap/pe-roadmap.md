# Native Windows Backend Roadmap (self-hosted)

> Finished goals (100) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/pe-roadmap.md](done/pe-roadmap.md). This file keeps the open and partly done ones.

> Goal: Fides is independent. `fid` makes Windows `.exe` files and rebuilds
> itself with no C compiler and no Rust; native programs run about as fast
> as C-built ones.
>
> Last updated: Nov 9, 2026 (status block; the items below are the Oct 27–Nov 6 record).

## Where it stands

- **Now (Nov 9, 2026):** `fid emit` / `fid build` on Windows
  (`compiler/pe_ir*.fd`) is the native Windows x64 path and needs no C
  compiler. It runs the IR optimizer (`compiler/iropt.fd`, about 20 passes;
  docs/archive/file-analysis/iropt.md) and a whole-function linear-scan register
  allocator (`PEIR_GLOBAL_RA`) that also uses r10/r11 for values no call
  crosses and xmm registers for f64 (`PEIR_VOLATILE_RA`, `PEIR_XMM_RA`), with
  copy coalescing and loop rotation. Only functions reachable from `main` are
  generated. Tasks switch on their own stacks (`pe_ctx_swap`) and sockets wait
  through IOCP/AFD (Nov 8); native async worked on Nov 6 and broke in builds
  of Nov 9 afternoon (iropt passes envtrim/gconst/deadf; fixed again in
  the evening's fid31, known-bugs 2f.2). `emit --bare` builds
  (pe_ir_stubs' bare runtime). `build --native` with the default target goes
  to the old PIR path in compiler.fd `build_executable` (not pe.fd) and
  panics in opt.fd; compiler/pe.fd is reached only by `emit --boot`, which
  panics. Opt-in alternative: `fid emit --nat` (the machine layer, nat_ir).
  The paragraphs below are the Oct 27–31 record.
- **In the repository (`main`, 1305b74, Oct 27):** the self-hosted compiler makes
  executables only through C (`fid ccompile`, `fid build`); its own native
  path (`build --native`: PIR → x86-64 → `compiler/pe.fd`) crashes on every
  program. The Rust compiler's PE backend (`src/pe.rs`, `fidesc emit`) works:
  282/282 tests match the interpreter natively.
- **Done and verified:** `src/pe.rs` (IR → machine code → PE, values in
  stack slots) is fully ported to `compiler/pe_ir_enc.fd` (encoder, imports,
  labels, .rdata, PE writer), `compiler/pe_ir_stubs.fd` (73 machine-code
  stubs, runtime tables, reachability) and `compiler/pe_ir.fd` (instruction
  lowering, entry-list stack frames). All 12 test programs emit native exes
  whose output and exit codes are byte-identical to `fidesc emit`
  (hello/arithmetic/struct/globals/checked-arith/match/float/enum/closure/
  vec/hashmap/strings). Verified end-to-end through a rebuilt
  `release/fid-dev.exe`: `fid emit` and `fid build` on Windows produce
  working PE exes via `pe_ir_generate_pe`, and failures exit 1 with clear
  messages. The stack-frame bug that collapsed every slot to one offset is
  fixed — root cause was sorting borrowed `func.value_metas`/`func.insts`
  in place; the port now iterates them directly like `x86.fd` does.
  Remaining: the release `fid.exe` rebuild (`NATIVE=1` bootstrap) and
  the perf stretch goals (items 88–89). Items 28–56 all verified
  (Oct 30–31); install-layout `pe_runtime` lookup fixed by moving the
  runtime to `stdlib/pe_runtime/` (Oct 31). Do not reuse
  `compiler/pe.fd` (PIR-based, a different design).
- **Rust PE fixes found on the way (also not merged):** struct/enum globals
  were sized 8 bytes; string-initialized globals had no address; frames over
  4 KB needed stack probes (one type-checker function has a 77 KB frame);
  command-line arguments were split wrongly; five runtime functions the
  compiler uses were missing. With them, `fidesc emit compiler/main.fd`
  gives a working native compiler.
- **Known speed gap (Oct 27; closed by items 61–70, see item 87):** that
  native compiler takes 5 min 51 s for
  `dump-c compiler/main.fd`, against 16 s for the C build. Main cause: PE
  `p_malloc` calls `GetProcessHeap` + `HeapAlloc` on every allocation (and
  `p_free` calls `HeapFree`), while the C runtime uses a bump allocator over
  4 MB chunks with a no-op `p_free`.

Working rule: port by reading the code side by side with `src/pe.rs`, in
small steps, checking with a few quick test programs; one full
`fidesc test -j 4` and `fidesc test --fail` at the end.

## Steps

1. Native `.exe` from `fid` (goals 1–60)
2. Fast native code (goals 61–100)
3. `fid` builds itself without C: a compiler emitted by the C-built `c1`
   reproduces itself byte for byte; then `fidesc emit` → `fid1` → `fid2` →
   `fid3` with `fid2 == fid3`; a `NATIVE=1` mode in `scripts/bootstrap.sh`.
4. Ship it: the installer ships a natively built `fid.exe`; docs and CI
   describe the C-free build.
5. No C runtime: float printing and parsing (Ryu, Eisel–Lemire), math
   (an fdlibm port) and string helpers in Fides, so native programs import
   only Windows system DLLs, not `msvcrt.dll`.
6. Pure-Fides standard library (encoding, log, datetime, decimal, bigint,
   crypto, compression, config formats, HTTP; later TLS).
7. Optimized native code: the PIR path (optimizer, register allocator)
   working end to end.
8. Linux the same way: port the raw-syscall ELF backend.

---

## Step 1: Native `.exe` from `fid`

Goal: `fid emit program.fd -o program.exe` makes a Windows `.exe` directly,
with no C compiler. Done when the `.exe` from `fid` prints the same output as
`fidesc` on the test programs.

## Step 2: Fast native code

Goal: natively built programs run about as fast as the C-built ones. Done
when the allocator is the fast bump allocator, and a natively built `fid`
compiles the compiler in roughly C-build time, not 6 minutes.

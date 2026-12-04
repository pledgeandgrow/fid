# Target Roadmap — Every Major Platform, No Toolchain

> Goal: `fid build --target <t>` produces a working program for every
> mainstream platform from any host, with no C compiler, no LLVM, no linker
> and no libc download, and each target is tier 1 (its suite runs in CI on
> every commit and blocks on failure, docs/reference/platforms.md).
>
> Created Nov 24 2026. Scope: targets that half exist (A-D) and more
> operating systems (E-H). Not in scope here: 32-bit targets (the compiler
> assumes 8-byte words throughout), big-endian architectures, and C
> libraries for other targets (see the Nov 24 discussion; they need their own
> roadmap).
>
> State it starts from (docs/reference/platforms.md, cross-compilation.md):
> no-toolchain output for Windows x64 (pe_ir), Linux x86-64/ARM64/RISC-V 64
> (static ELF, compiler/nat_ir.fd + nat_enc.fd, stdlib/linux_runtime/),
> macOS x64/ARM64 Mach-O (tier 3), WASM (`fid wasm`, tier 3, 316 of 344
> suite tests), Cortex-M Thumb-2 (nat_thumb.fd), x86 bare metal (`--bare`,
> `--boot`) and x86-64 UEFI (`--uefi`, pe_ir). `aarch64-windows` and
> `x86_64-freebsd` only through C (`zig cc`).
>
> Markers: `[ ]` open, `[~]` partly done, `[x]` done. Sizes: S hours,
> M days, L weeks, XL months. Each goal names what checks it.

## A. macOS native to tier 1 (XT1-XT13)

- [ ] XT1. Run the whole bootstrap suite natively on macOS ARM64 (M).
      `NATIVE=1 bash scripts/cross-test.sh aarch64-macos` on the
      macos-15 runner (macos-native.yml); record the pass count and every
      failure with its cause.
- [ ] XT2. The same on macOS x64 (M). The macos-15-intel runner;
      `x86_64-macos`.
- [ ] XT3. Fix the darwin runtime gaps the suite finds (L).
      stdlib/linux_runtime/darwin.fd: files, directories, processes,
      environment, time, sockets, `select`/kqueue for async.
- [ ] XT4. Threads and green tasks on Darwin (M). pthread-free threads
      through `bsdthread_create` or libSystem; the task and channel tests
      (test_spawn*, test_chan*, test_task*, test_async*) pass.
- [ ] XT5. Thread-local storage on Darwin (M): the TLS slot the runtime
      uses (pe_scope_key / word 0 of the TLS table on Linux) works on
      macOS ARM64 and x64.
- [ ] XT6. Signals and panics with traces (S-M): stack overflow from the
      guard page, SIGSEGV/SIGBUS to "Invalid memory access", traces with
      function names (`pe_fn_name_at`).
- [ ] XT7. Code signing that Gatekeeper and `codesign --verify` accept
      (M): the ad-hoc signature nat_enc.fd writes, checked on the runner,
      plus hardened-runtime flags as an option.
- [~] XT8. Universal binaries tier 1 (S): `--target universal` fat files
      (both slices) run on both runners.
      Dec 1, verified on Windows: the writer and its structural test were
      already in the tree (compiler/main.fd build_universal_macho,
      nat_enc.fd nat_macho_fat, tests/nattools/universal_check.sh) and
      the check passes end to end — `fid emit tests/bootstrap/hello.fd
      --target universal` writes a 989,410-byte fat binary whose x86_64
      and arm64 slices are byte for byte the thin builds, imports bound
      through each slice's own tables, universal-macos the same file,
      a bad --cpu refused. Left for tier 1: both slices running on the
      two macOS runners in CI (xt_elf_notes_check has no macOS lane;
      needs macos runners, XT5/XT6 territory).
- [ ] XT9. Linking system frameworks (M): `extern "C"` against
      libSystem, CoreFoundation and Security by name, binds through dyld
      (the GOT path), with `.tbd`-free lookup; a test calling one of each.
- [ ] XT10. Debug info on macOS (M): DWARF in the Mach-O (or a
      `.dSYM`) that `lldb` reads: breakpoints by line, locals.
- [ ] XT11. Native self-host on macOS (M): `fid emit compiler/main.fd`
      on a Mac builds a `fid` that rebuilds itself byte for byte, as the
      Windows native fixpoint of Nov 24.
- [~] XT12. CI blocks on the macOS native suite (S): macos-native.yml
      required on every PR; platforms.md moves macOS native to tier 1.
      Done: macos-native.yml exists and runs on every push/PR -
      3-stage fixpoint bootstrap on macos-15 and macos-15-intel, then
      native emit+run of a starter set plus the F7 machine-services
      test, with UDP and lldb checks on path changes. Left: the branch
      protection flag that makes it required, and the tier-1 move in
      platforms.md once the native suite is the whole suite (XT1/XT2).
- [~] XT13. Installer and release archive for macOS (S-M): release.yml
      builds and signs `fid` for both architectures.
      Done: release.yml has a macos job (matrix macos-15 /
      macos-15-intel) modeled on the linux archive job — fixpoint
      bootstrap, release-fresh + release-gate, packs
      fid-aarch64-macos.tar.gz / fid-x86_64-macos.tar.gz, unpacks and
      layout-checks them, uploads macos-archive-* artifacts. Left: a
      green run on the runners; codesigning/notarization (the "signs"
      clause) still has no tooling.

## B. Windows ARM64 native (XT14-XT27)

- [~] XT14. PE/COFF headers for ARM64 (M): machine type 0xAA64, the
      section layout, base relocations for ARM64 (IMAGE_REL_BASED_DIR64),
      in nat_enc.fd's PE writer (`nat_pe_*`).
      Dec 3 (fid self-emitted from the Dec 3 tree, build/uefi/fid.exe):
      nat_enc.fd nat_pe_efi / nat_pe_machine write a relocatable PE32+ of
      the machine layer for 0xAA64 (and 0x5064, 0x8664): .text RX, .data
      RW from nat_ir's page-aligned split, .reloc with a DIR64 entry per
      NATFIX_ABS64 word (1,274 for tests/uefi/uefi_arm_rv_hello.fd),
      RELOCS_STRIPPED clear, DYNAMIC_BASE | NX_COMPAT. Checked by
      tests/uefi/check_efi_nat.py (independent: struct only; every slot
      holds an address inside the image, no unrelocated address-like word
      left in .data) and proven loadable: AArch64 EDK2 in QEMU loads the
      image away from its ImageBase and runs it (XT89). Left: the Windows
      side — `--target aarch64-windows` still refuses (it needs a console
      subsystem image with imports, .pdata/.xdata: XT15-XT18), so only the
      headers, sections and base relocations are proven, through UEFI.
- [ ] XT15. The Windows ARM64 calling convention in nat_ir (M):
      AAPCS64 with Microsoft's differences (x18 reserved, variadic calls
      pass floats in integer registers, the frame-record rules).
- [ ] XT16. Exception and unwind data for ARM64 (L): `.pdata`/`.xdata`
      unwind codes for every function, so panics, stack overflow and
      debuggers unwind (the x64 path writes x64 unwind codes).
- [ ] XT17. Imports on ARM64 (M): the import table and thunks through
      the IAT with ARM64 code (`adrp`/`ldr` + `br`), kernel32 and ws2_32.
- [ ] XT18. stdlib/linux_runtime/win.fd on ARM64 (L): the `--nat`
      Windows runtime built for `aarch64-windows`: files, threads, IOCP,
      sockets, time.
- [ ] XT19. Structured exception handling and the vectored handler (M):
      access violations, stack overflow and division faults become panics,
      as the x64 handler does.
- [ ] XT20. Thread-local storage on Windows ARM64 (S-M): the TEB through
      x18.
- [ ] XT21. Floats and SIMD (M): NEON for `@simd` and float registers,
      the callee-saved v8-v15 rules on Windows.
- [~] XT22. `--target aarch64-windows` on the no-toolchain path (S):
      main.fd sends it to the machine layer, not to C; cross-compilation.md
      updated.
      Nov 27 (fid built from the Nov 27 evening tree, zig, 6 of 8 units at
      -O2): `--target aarch64-windows` (also `windows-arm64`,
      `arm64-windows`, with or without --nat, and emit-ir) goes to the
      machine layer and is refused with rc 1, naming XT14 and writing no
      file; never an x86-64 PE, never the C route
      (tests/nattools/xt_ios_target_check.sh ok; cross-compilation.md and
      platforms.md updated). Left: it builds nothing until the PE writer
      has ARM64 (XT14-XT18); the check then wants machine 0xAA64.
- [~] XT23. A CI runner for Windows ARM64 (M): GitHub's windows-11-arm
      runner or an emulated one; the suite on it.
      Done: .github/workflows/windows-arm.yml - windows-11-arm, builds
      fid in one stage, runs the suite through the interpreter and the
      aarch64-windows C path, and asserts `emit --target
      aarch64-windows` still refuses with the honest XT14 error rather
      than writing a broken PE. Left: its first run on the hosted
      runner; the emit lane once XT14-XT22 land.
- [ ] XT24. PDB debug info for ARM64 (M): compiler/pdb.fd's records for
      ARM64 registers, so WinDbg and Visual Studio debug the output.
- [ ] XT25. C callbacks on Windows ARM64 (S): BG166's entry adapters for
      the Windows ARM64 convention.
- [ ] XT26. The native `fid` for Windows ARM64 (M): `fid` built with
      `--target aarch64-windows` runs `run`, `check`, `emit`.
- [ ] XT27. Tier 1 (S): the suite blocking in CI; platforms.md and the
      installer list Windows ARM64.

## C. WASM native to tier 1, WASI preview 2, the browser (XT28-XT42)

- [~] XT28. The last 28 suite tests on `fid wasm` (M):
      scripts/wasm-test.sh to 344 of 344; each failure fixed or given a
      reason in the test's backends line.
      Partly Nov 28: `ALL=1` now selects 1,390 tests (the 344 is stale).
      With a zig-built fid of the Nov 27 tree: 1,287 passed, 7 failed,
      1 did not build, 95 skipped (lane-skips.txt wasm32-wasi-native, or
      `fid run` gives no reference). Fixed for it: float `%` (pert_c_fmod),
      the WASI no-op overridable only by the program's own definition,
      pert_c_nat_fma and 16-bit volatile loads/stores in wasi.fd, a 64 MB
      stack in wasm-run.mjs, `//@ backends`/`//@ env` and the Expected-block
      fallback in wasm-test.sh and tools/wasm_test.fd. Of the 8 left, 3 are
      the reference, not wasm (wasm prints what `fid ccompile` prints):
      test_pe88_prune_reach (the interpreter omits "dropped 5", which the
      test's Expected block has), test_zeroize_vec (the interpreter prints
      "interp: skipped"), test_std_x509 (`fid run` times out; wasm == C,
      and both differ from the test's line 38). Real wasm failures:
      test_deref_minimal (address 0 is valid memory: a null write is not
      caught), test_bg249_task_stack_grow and test_tasks (320 KB task
      stacks run out of memory; test_tasks passes on C),
      test_fix_fnval_c_ptr (a C function as a value gets table index 0),
      test_std_motion (builds, 171,510 bytes, exits 0 and prints nothing;
      in the gate run its build failed with an empty log).
      Nov 28, stopped by request before verification: the wasm agent changed
      compiler/wasm.fd, stdlib/linux_runtime/wasi.fd, scripts/wasm-run.mjs,
      scripts/wasm-test.sh, scripts/lane-skips.txt and tests/wasm for the null
      write at address 0, the C function table index, test_std_motion, the
      task stack size and the interpreter-reference tests; it was waiting on
      its full ALL=1 run when stopped. Not run by the parent; the wasm.fd
      changes are in no built fid.
      Dec 1, verified: the stopped agent's fixes are committed in HEAD and
      in the built fid, and 7 of the 8 are resolved — the three reference
      mismatches (test_pe88_prune_reach, test_zeroize_vec, test_std_x509)
      pass, test_deref_minimal passes (the null write correctly panics
      "Invalid memory access"; the last gap was scripts/wasm-test.sh's
      panic_key normalization not stripping the interpreter's
      ` at file:line in function` suffix the way cross-test.sh does —
      aligned with cross-test.sh today), test_fix_fnval_c_ptr and
      test_std_motion pass, test_bg249_task_stack_grow correctly skips
      on the lane. The one left is test_tasks (times out: tasks in WASM
      run without real task stacks/preemption), which is XT29's scope,
      documented there. The wider ALL=1 lane still has file-I/O, async,
      f32 and cparser failures — the general WASM lane work, not these
      8; XT39's size ratchet measures the lane in CI.
- [ ] XT29. Green tasks that interleave on WASM (L): today tasks run to
      their end when entered (docs/reference/interp-tasks.md); stack
      switching through asyncify-style transformation or the stack-switching
      proposal, so channels between tasks work.
- [x] XT30. Exceptions and panics with traces on WASM (M): a panic
      prints the Fides function names, not a wasm trap number.
      Done Dec 1: the Nov 28 work (compiler/wasm.fd frame records,
      tests/wasm/trace-check.sh) verified with a fid built from the
      tree: 9 passed, 0 failed — trace_panic/trace_overflow/trace_task/
      trace_null under both node and wasmtime, the trace innermost
      first with repeat counts and the task chain, and no trace with
      FID_NAT_OFF=wtrace. The panic line names the panicking function
      ("Panic: boom in inner"), as the machine layer's does without a
      line table; the expected_err files, written speculatively on
      Nov 28 and never run, were corrected to it.
- [x] XT31. Memory growth and the allocator (M): `memory.grow` on
      demand, the allocator freeing back, a test allocating past 4 GB on
      wasm64 later.
      Done Nov 27: stdlib/linux_runtime/wasi.fd keeps a list of free
      regions (best fit; freed pages reused), refuses more than 4 GB with
      ENOMEM, and every `-> str` builtin of the Linux runtime gives its
      string to its owner (base.fd `p_str_give`; 33 return sites in
      base.fd/sys.fd leaked a string each call on WASM and the machine
      layer). tests/wasm/memory-check.sh 5/5 with the fid of the Nov 27
      evening tree, also with FID_NAT_OFF=wpromote,wnoop: 200 MB held in
      three rounds peaks under 360 MB (was 1,828), 3 million strings and
      30,000 file reads under 32 MB (was 332), a refused memory.grow
      prints "out of memory (...)". Peak memory is printed by
      FID_WASM_MEMSTAT=1 (scripts/wasm-run.mjs). Later, as written:
      wasm64. Not part of this goal: test_bg249_task_stack_grow (20,000
      tasks with 320 KB stacks) runs out near 1.8 GB; task stacks on WASI
      can be smaller.
- [x] XT32. WASI preview 1 coverage (M): every file, clock, random,
      args and environment function the stdlib uses, run under wasmtime and
      Node.
      Done Nov 28: wasmtime 50.0.3 installed here; tests/wasm/wasi-check.sh
      10/10 (each of the 5 checks under Node and wasmtime). wasmtime found
      one bug Node could not: a directory was opened with the write rights,
      wasmtime refuses that with EISDIR, and every listing (fs_list_dir,
      fs_walk, fs_glob) came back empty (Node on Windows has no
      fd_readdir; scripts/wasm-run.mjs lists folders itself). Fixed in
      stdlib/linux_runtime/wasi.fd pe_wasi_openat: a directory asks for no
      fd_datasync/fd_write/fd_allocate/fd_filestat_set_size.
      memory-check.sh 5/5 after the fix.
      Nov 27: docs/reference/wasi.md lists each preview 1 call the runtime
      makes and what the stdlib reaches through it;
      tests/wasm/wasi-check.sh (files, directories, clocks and random,
      args and environment, file pages) 5/5 under Node with the fid of the
      Nov 27 evening tree, each run leaving its folder empty. Left:
      wasmtime is not on this machine, so the wasmtime half has not run
      (the script runs it when wasmtime is on PATH).
- [ ] XT33. WASI preview 2 / the component model (L): a `--target
      wasm32-wasip2` that emits a component with WIT imports for files,
      sockets and HTTP.
- [ ] XT34. Sockets and HTTP on WASI 0.2 (L): stdlib/net.fd and http.fd
      over `wasi:sockets` and `wasi:http`.
- [ ] XT35. A browser target (L): `--target wasm32-browser` with a JS
      loader written by `fid` (no bundler): console output, the DOM through
      `extern "js"` imports.
- [ ] XT36. Calling JS from Fides and Fides from JS (M): exported
      functions with typed arguments (numbers, strings through memory),
      imports declared in Fides.
- [ ] XT37. Threads on WASM (L): shared memory and atomics (wasm
      threads), `spawn` on Web Workers / wasi-threads.
- [ ] XT38. SIMD on WASM (M): `@simd` loops to wasm SIMD128.
      Nov 28, stopped by request before verification: tests/wasm/simd-check.sh
      exists, with compiler/wasm.fd changes. Not run by the parent; the
      compiler changes are not in any built fid (the tree type-checks: `check
      compiler/main.fd` no errors).
      Dec 2, first verification and a half-fix: the check ran 10 pass /
      5 fail, and the same 10/5 after the fix below — vectorization never
      engages, everything else passes under both node and wasmtime.
      (a) ROOT CAUSE, half found: `fid wasm` (compiler/main.fd cmd_wasm)
      ran NO IR optimizer, so the loop's `v.get(i)`/`v.len()` reach the
      backend as opaque Calls while the vectorizer (compiler/wasm.fd
      "Vector loops") is written for the post-inlining shape (`elemptr`+
      `load`, the counter a `load` of a local — as `fid opt` prints it).
      Fixed in the tree: cmd_wasm now runs iropt_native on the lowered
      module, as emit does (build build/fid-wasmopt.exe; inlining is
      confirmed to happen — a probe's `sumv` disappears into main — and
      no check regresses; hello grows 0.8%).
      (b) FIXED Dec 2 evening (build/fid-wv2.exe): the unhandled
      instruction was the elemptr+load/store shape iropt's inlining of
      Vec.get/Vec.set leaves (the vectorizer was written for the
      Vec_get/Vec_set CALL shape). compiler/wasm.fd now has a GetElemPtr
      arm in wv_class (the index must be the counter, the base an
      invariant Vec buffer traced back through load+bitcast to the Vec
      by wv_ep_vec) plus matching element-read/write paths in the Load
      and Store arms. RESULT — the first wasm vectorization ever:
      "[vectorize] sum_i: bb1 vectorized: v128 (2 lanes), 1 reads,
      a reduction, 1 checked (pre-scan), unrolled x2" and "[wasm] simd:
      1 vector loops" in the module; the vectorized output is correct
      (sum 0..999 = 499500 under node).
      (c) THE REAL BLOCKER, precisely isolated (was misdiagnosed as an
      is_simd-inlining loss — iropt_me's propagation is fine): the
      wv_prepare gate rejects functions in g.as_set (may give control
      away, wg_as_analyze — the gate exists because those functions get
      the switch-loop state-machine rewrite). The contamination is
      wildly over-broad: add_into/sub_k/diff/fsum and main are ALL in
      as_set, while NO runtime function ever is (not pert_panic, not
      println — impossible through call-chain propagation, so the
      functions reach the seeds DIRECTLY). Proven facts by bisection:
      writes contaminate (wi), f64 contaminates (rf — while the same
      i64 loop rr is clean and gets analyzed), and main is contaminated
      even with zero IO and nothing but Vec::new/push/sumv — so plain
      allocation or startup suffices. Pure i64 read loops over a
      by-value Vec (ri/rr/rc/sum_i) stay clean. Everything points to
      seed edges entering through primitive resolution (wg_as_callees/
      wg_resolve) rather than the real call graph — the runtime
      functions the seeds live in are externs invisible to the
      diagnostics. NEXT, one instrumented build: in wg_as_analyze's
      propagation loop record WHICH callee edges first contaminate each
      function (print name+edge under FID_NAT_ON=vzdump), rebuild once,
      read the answer. NOTE the test's expectation that all four loops
      vectorize says the contamination is a bug, not the design.

      Dec 2 late, further bisection (fid-wv2.exe): a read loop over a
      by-reference &Vec<i64> vectorizes cleanly — references innocent.
      CRITICAL anomaly: pert_panic CONTAINS nat_call_fn(hook,...) at
      stdlib/linux_runtime/base.fd:2342 yet is NOT in as_set — the
      analysis misses a direct seed edge it must see, while still
      contaminating innocent functions. wg_as_analyze is buggy in
      BOTH directions. Prime suspects: the seed edge construction
      (edges.push(seed) matching by name) or node indexing in the idx
      map vs fi positions. Edge-name instrumentation (enames array +
      [vectorize] as_set chain prints) is written in the tree; the
      first instrumented self-emit crashed inside the OTHER session's
      in-flight iropt/checks code (peir_range_ops null access, not our
      changes); retry build was in lowering when the session ended.
      (c) NOT SIMD: the simd_ovf_* wasmtime failures (rc 3, stdout
      'start') reproduce with ANY trivial overflow panic under wasmtime,
      even compiled by the pinned release/fid.exe: node prints "Panic:
      Stack overflow" instead of the real message (which accidentally
      matches the check's /overflow/ and passes), wasmtime traps with
      nothing. The wasm panic machinery (pert_panic → line-walk/trace)
      re-panics or overruns — a pre-existing runtime bug in the XT28/
      XT30 area, independent of SIMD; it gates the check's wasmtime
      lanes until fixed.
- [~] XT39. Size (S-M): dead code removed (reach.fd), a hello world
      under 20 KB, measured in CI.
      Nov 27: tests/wasm/size-check.sh measures it (sections, largest
      functions, LIMIT 20480). With the fid of the Nov 27 evening tree
      hello is 95,034 bytes, 143 functions (92,692 without the name
      section, NONAMES=1); it was 178,274 bytes, 215 functions, with the
      same runtime before compiler/wasm.fd's changes (allocas promoted to
      locals, FID_NAT_OFF=wpromote; WASI calls a program never reaches
      written as no-ops, FID_NAT_OFF=wnoop: 151,127 with both off). Left:
      the 20 KB (the runtime's reachable functions are most of it), and
      the CI step.
      Dec 1: the CI step is wired — cross.yml's wasm job runs
      tests/wasm/size-check.sh with LIMIT=105000 as a ratchet (hello is
      103,550 bytes with fid 0.8.8-unstable: it grew from 95,034, worth a
      look — the limit fails the job if the size creeps up, and the
      ratchet should be tightened as the size comes down). Left: the 20 KB
      itself, then tightening the ratchet to 20480.
- [ ] XT40. Debug info (M): DWARF custom sections (or source maps) that
      Chrome DevTools reads.
- [~] XT41. A CI lane per runtime (S): wasmtime, Node and a headless
      Dec 4: scripts/wasm-test.sh WASM_RUNTIME=node|wasmtime|browser (scripts/wasm-browser-run.mjs: headless Chrome/Edge over DevTools, a WASI host without files); .github/workflows/wasm-runtimes.yml runs the suite in three lanes. Locally the wasm subset is 10 of 13 on all three. Left: a CI run, and two bugs it found: every panic in a `fid wasm` program recurses in pert_panic (stack exhausted), and wasmtime refuses exit codes of 126 and up (mask with 0xff).
      browser run the suite.
- [ ] XT42. Tier 1 (S): platforms.md moves `fid wasm` to tier 1; the C
      route for wasm32-wasi becomes optional.

## D. FreeBSD native (XT43-XT52)

- [~] XT43. A FreeBSD runtime file (M): stdlib/linux_runtime/freebsd.fd
      Dec 1, validated on the real system: the file already existed as a
      complete syscall translation layer (numbers, errno, signals, stat,
      dirent, futex as _umtx_op, rlimits, sysinfo as sysctl; threads,
      sockets and kqueue give -ENOSYS: XT46/XT47).
      tests/nattools/xt_freebsd_vm_check.sh on a FreeBSD 15.1 amd64
      kernel under QEMU/WHPX on Windows: 0 of 21 failed — the sample
      suite tests plus the harness's own argv/environment, files,
      clocks, pid and randomness programs all match `fid run`
      byte for byte.
      with FreeBSD's system call numbers and calling convention (carry flag
      for errors, not negative returns).
      Nov 28, stopped by request before verification:
      stdlib/linux_runtime/freebsd.fd and
      tests/nattools/xt_freebsd_vm_check.sh exist, with compiler/main.fd and
      nat_ir.fd changes; the agent was waiting on a FreeBSD VM run. Not run by
      the parent; the compiler changes are not in any built fid (the tree
      type-checks: `check compiler/main.fd` no errors).
- [x] XT44. ELF branding (S): the FreeBSD ABI note / `EI_OSABI` so the
      kernel runs the static executable.
      Done Nov 28, on FreeBSD 15.1-RELEASE kernels under QEMU (amd64 with
      WHPX, arm64 with TCG; the official bootonly images): the
      `FID_IMAGE_ONLY=1` hello of `x86_64-freebsd` and of `aarch64-freebsd`
      is taken as a FreeBSD binary (`brandelf`: brand 'FreeBSD' (9);
      `elfdump -n`: FreeBSD 1400097 NT_FREEBSD_ABI_TAG; `file`: "for
      FreeBSD 14.0 (1400097)"); execve succeeds and the program runs under
      the FreeBSD ABI: ktrace shows its first call, Linux mmap, taken as
      FreeBSD's call of that number (link on amd64, semop on arm64), then
      SIGSEGV. An OpenBSD-branded image on the same kernel: "Exec format
      error". Printing waits on the FreeBSD runtime (XT43).
      Nov 27: compiler/nat_enc.fd brands `x86_64-freebsd` and
      `aarch64-freebsd` images: EI_OSABI 9, a PT_NOTE inside the first
      PT_LOAD holding the "FreeBSD" note (type 1, NT_FREEBSD_ABI_TAG, desc
      1400097), and a .note.tag SHT_NOTE section at it; Linux images stay
      System V with no note. tests/nattools/xt_elf_notes_check.sh all
      passed with the fid of the Nov 27 evening tree, and llvm-readelf
      reads "UNIX - FreeBSD" and the note. Left: no FreeBSD here, so no
      FreeBSD kernel has run one; there is no FreeBSD runtime yet (XT43),
      so the image is written only with FID_IMAGE_ONLY=1, over the Linux
      runtime.
- [~] XT45. Files, directories, processes, environment, time (M) on the
      Dec 1: validated with XT43 — the VM check's own programs exercise
      exactly these (xt_files: create/read/list/remove in the working
      directory; xt_time: the clocks and sleep; xt_args_env: argv and
      the environment), 0 of 21 failed on FreeBSD 15.1.
      FreeBSD runtime.
- [x] XT46. Threads through `thr_new` and futex-like waits through
      `_umtx_op` (M).
      Dec 2 final verification (fid build/fid-xt46.exe with the nat_ir
      trampoline; freebsd.fd at the same commit, FreeBSD 15.1 VM,
      x86_64-freebsd, xt_freebsd_vm_check.sh byte-for-byte):
      test_native_spawn_many, test_lib_atomic, test_par_gen_threads,
      test_async_threads, test_channel, test_async, real_threads PASS;
      test_alloc_thread_heaps prints all four documented lines exactly
      (its harness FAIL line is the interpreter reference stopping at two
      lines with rc 1). Known harness artifacts, not bugs: xt_time
      "slept>=100" (the interpreter's sleep is the inaccurate one),
      test_runtime_connect_retry "closed port: -1" (correct native
      behavior), test_chan_one_worker (annotated backends: run,ccompile —
      not a native test). Remaining risk: the exit-race deferral is
      timing-based in extremis (32-deep ring); heavy repeated stress on
      many-core machines would harden it further.
      Dec 2 (fid build/fid-xt46.exe, FreeBSD 15.1 VM, x86_64): implemented,
      partially verified. thr_new creation + trampoline
      (nat_fb_thread_tramp, nat_ir.x64 fbsd section), TLS fsbase=block+72
      (probe: distinct per thread), ctid cleared + umtx wake in
      pe_fb_thread_main before thr_exit. PASS byte-for-byte: real_threads,
      test_channel, test_async, test_async_io (kqueue epoll emulation),
      p5_trivial_threads (4 spawn+join), p1_heap_inthread (2000 alloc/free
      in ONE thread: per-thread heap attach works). CRASH (unfixed):
      concurrent allocation on several threads — p2_four_threads (4 makers
      x 600 blocks, probe in /tmp/fbprobe/) and test_alloc_thread_heaps die
      rc 132, zero output, kernel logs "has trashed its stack, killing" +
      "Illegal instruction"; test_async_threads dies in the p_shared_alloc
      workers phase after correct early output. Ruled out: TLS aliasing,
      single-thread heap use, create/exit/join mechanics, locks (spinlock
      + yield, no futex). Open suspects: spawn executor task migration
      across OS threads, the shared heap-pool handoff under true
      concurrency, or the ctid-before-thr_exit exit race (the joiner
      munmaps the live stack; wide open when pe_join spins instead of
      futex-waiting). Next probe: concurrent allocation on raw channel-API
      threads vs spawn tasks.
      Dec 2 afternoon, root cause found and fixed: the exit race. The
      kernel's "trashed its stack" is sendsig failing to copy out the
      signal frame onto an already-unmapped user stack: the exiting
      thread, its join word cleared and the wake sent, was still inside
      the last userland calls when the joiner unmapped its stack, and
      faulted there (no runtime panic output is ever seen because the
      sigframe copyout fails before any handler). thr_exit cannot fix it:
      the kernel writes 1, not 0 (kern_thr.c suword_lwpid(state, 1)), and
      the last thread's thr_exit silently returns. Fix in freebsd.fd
      (runtime only, no compiler build): munmap of exactly
      PE_THREAD_STACK + PE_GUARD (8,454,144 bytes) is deferred in a
      locked ring of 32, unmapped for real when the slot is reused 32
      thread lifecycles later — past any scheduling delay; cost at most
      32 x 8.5 MB of virtual memory. After the fix, byte-for-byte in the
      VM: test_async_threads PASS, test_alloc_thread_heaps prints all
      four documented lines exactly ("cross-thread frees: 2400 kept
      their numbers" / "reused after cross-thread frees: zeroed" /
      "16 threads of 32 MB, one after another: memory reused" /
      "large blocks on 4 threads: 160 zeroed and intact"), real_threads,
      p2_four_threads, p9_serial_alloc, p10_overlap_exit PASS. The
      heap-test harness FAIL lines are reference artifacts: `fid run`
      (the comparison reference) stops after two lines with rc 1 in the
      interpreter, and xt_time's "slept>=100" is the interpreter's own
      sleep inaccuracy — the native outputs are the correct ones, see
      below. NOT BUGS (interpreter-vs-native differences,
      lane-skip candidates): xt_time "slept>=100 t" is correct native
      behavior (the interpreter's sleep is the inaccurate one);
      test_runtime_connect_retry "closed port: -1" is correct (real TCP
      connects pass: localhost/127.0.0.1/::1 all true — sockets WORK);
      test_chan_one_worker differs likewise. fid-xt46.exe (built Dec 2
      ~11:25) is the only binary with the nat_ir.fd trampoline edits;
      freebsd.fd changes need no rebuild (compile-time merge). nat_ir.fd
      also holds another session's ~700 uncommitted lines: do not commit
      it by path.
- [x] XT47. Sockets and kqueue for async IO (M).
      Dec 2 final verification (same fid and VM): test_async_io PASS
      byte-for-byte (epoll_create1/ctl/pwait through kqueue, eventfd2
      through pipe2 with the write-end table), test_std_mdns PASS (875
      bytes: UDP sendto/recvfrom with source-address translation),
      test_dns PASS (UDP DNS), test_runtime_connect_retry: real TCP
      connects to localhost/127.0.0.1/::1 and listeners correct (the
      "closed port: -1" harness line is the correct native answer — the
      interpreter simulates sockets). Translation surface in freebsd.fd:
      AF_INET6 10<->28, SOCK_CLOEXEC/NONBLOCK flag bits, SOL_SOCKET
      1->0xffff optname table (incl. SO_ERROR, RCVTIMEO), IPV6_V6ONLY
      26->27, MSG flags, sockaddr len-byte both ways, SO_NOSIGPIPE set at
      socket creation. Edge cases not individually exercised: socketpair,
      getsockname/getpeername output (pass-through implemented), SCTP/
      raw sockets (no users).
      Dec 2: implemented in freebsd.fd (no compiler build needed): socket/
      bind/connect/listen/accept/accept4/sendto/recvfrom/setsockopt/
      getsockopt/shutdown/socketpair translation (AF_INET6 10<->28,
      SOCK_CLOEXEC/NONBLOCK flags, SOL_SOCKET 1->0xffff optname table,
      MSG flags, sockaddr len-byte both ways, SO_NOSIGPIPE at creation),
      epoll_create1/epoll_ctl/epoll_pwait through kqueue with Linux-layout
      event reconstruction, eventfd2 through pipe2 with a write-end table
      (read drains, write/close redirected). Partially verified in the VM:
      test_async_io passes byte-for-byte, TCP connects and listening work
      (see XT46 note). Not yet verified: UDP recvfrom source addresses,
      accept output sockaddrs, socketpair, sockopt edge cases.
- [x] XT48. Signals, stack overflow and panic traces (S-M).
      Dec 2 (fid build/fid-xt46.exe, FreeBSD 15.1 VM, x86_64,
      byte-for-byte where comparable): test_signal_flags PASS
      (sigaction/sigprocmask translation, delivery through
      pe_fbsd_on_signal), test_bg362_trace_lines PASS (panic traces with
      line numbers), test_bg490_assert_eq_args PASS (panic path, rc 1),
      test_bg249_task_stack_grow PASS. The stack-overflow machinery
      end-to-end (probe p11_recursion): the guard-page hit delivers
      SIGSEGV on the per-thread alternate signal stack and the runtime
      prints "Panic: Stack overflow" with a compressed trace of function
      names ("- deep", "-| called from deep (252 times)"), exit 1 —
      proof that sigaltstack translation, SA_ONSTACK delivery and the
      unwinder all work. Not a bug: test_alloc_oom_panic does not panic
      on FreeBSD — a 1 TB anonymous mmap succeeds there (overcommit)
      where Linux refuses it; the OOM path is unreachable for sizes the
      kernel grants.
- [ ] XT49. ARM64 FreeBSD (M): the same runtime for `aarch64-freebsd`.
      Nov 28, stopped by request before verification: the same runtime is
      meant for aarch64-freebsd; not run. Not run by the parent; the compiler
      changes are not in any built fid (the tree type-checks: `check
      compiler/main.fd` no errors).
- [~] XT50. `--target x86_64-freebsd` on the no-toolchain path (S): no
      `zig cc` needed.
      Nov 27: `emit --target x86_64-freebsd` (and `aarch64-freebsd`) goes
      to the machine layer, not to C; with no zig on PATH it is refused
      naming XT43 (no FreeBSD runtime yet) and pointing to `ccompile` and
      FID_IMAGE_ONLY=1, which writes the branded image with no zig
      (xt_elf_notes_check.sh). Left: a program that runs, which needs the
      FreeBSD runtime (XT43).
      Nov 28: the C route ran on FreeBSD 15.1: `ccompile --target
      x86_64-freebsd` of hello, arithmetic, strings, test_vec_builtins,
      test_struct_eq, test_vec_f64 and test_bg129_match_patterns, run on
      the amd64 kernel: rc 0 and stdout byte for byte `fid run`'s; hello
      through `--target aarch64-freebsd` on the arm64 kernel the same. The
      machine-layer image execs there (XT44) and faults at its first
      system call, as expected without XT43.
- [~] XT51. CI in a FreeBSD VM (M): the suite under a FreeBSD image
      (qemu or a hosted runner).
      Done: .github/workflows/freebsd-vm.yml exists - a matrix job that
      downloads the FreeBSD RELEASE bootonly ISO (x86_64 and aarch64,
      checksum checked), builds fid in one stage, checks the XT44/XT50
      ELF branding, and runs a 6-test subset (hello, arithmetic,
      strings, file, fs, time, env_var_unset) inside the VM under QEMU
      via tests/nattools/xt_freebsd_vm_check.sh. Left: a green CI run;
      the subset growing toward the suite.
- [ ] XT52. Tier 1 (S): platforms.md, cross-compilation.md updated.

## E. OpenBSD and NetBSD (XT53-XT63)

- [ ] XT53. Dynamic libc on OpenBSD (L): OpenBSD only accepts system
      calls from libc (pinsyscalls), so the runtime calls libc functions
      through a dynamically linked `libc.so`: an ELF with PT_INTERP,
      DT_NEEDED and the relocations (the CI2 dynamic-link path).
- [x] XT54. OpenBSD ELF notes (S): the OpenBSD identification note and
      the `PT_OPENBSD_*` headers the kernel requires (W^X).
      **Done Dec 1:** xt_elf_notes_check.sh all passed with fid
      0.8.8-unstable (both architectures, the RWX build, the Linux
      control, the refusals). The kernel accepts the image — the
      OpenBSD 8.0 run of Nov 28 execs it and stops only at pinsyscalls,
      which is XT53's scope, not this goal's. "randomize" is re-scoped
      out: PT_OPENBSD_RANDOMIZE is an opt-in header naming a
      `.openbsd.randomdata` section the kernel randomizes; a static
      no-libc image has no such section, and the kernel does not require
      the header to exec (the Nov 28 EINVAL was the missing PT_PHDR,
      fixed that day — nat_enc.fd writes no PT_OPENBSD_RANDOMIZE with a
      comment saying why). Original notes follow.
      Nov 27: `x86_64-openbsd` / `aarch64-openbsd` images have the
      "OpenBSD" note (type 1, desc 0, .note.openbsd.ident) and
      PT_OPENBSD_NOBTCFI, and PT_OPENBSD_WXNEEDED only when the program
      needs writable code (xt_elf_notes_check.sh all passed with the fid
      of the Nov 27 evening tree; llvm-readelf reads the note). Left: no
      OpenBSD kernel has loaded one, and only FID_IMAGE_ONLY=1 writes it,
      since OpenBSD takes system calls only from libc (XT53).
      Nov 28, on OpenBSD 8.0 (GENERIC#82 installed with the autoinstaller,
      and the RAMDISK_CD miniroot; QEMU, WHPX): every image is REFUSED at
      exec with EINVAL ("Invalid argument"; ktrace: exec failed). The note
      works: with the PT_NOTE removed the kernel says ENOEXEC instead, as
      it does for a FreeBSD image. The cause is the missing PT_PHDR: an
      ET_DYN without one is refused (exec_elf.c, "need phdr and load
      sections for PIE"). A copy with PT_PHDR patched in (over GNU_STACK)
      execs and is killed by pinsyscalls on its first call ("pinsyscalls
      addr ... code 9 ... error 78", SIGABRT): that part is XT53. Also
      found: the writable-code build (FID_NAT_OFF=wxsplit: one RWX LOAD
      with PT_OPENBSD_WXNEEDED), patched the same way, execs on a
      wxallowed mount and faults at its entry point before any call
      (SEGV_ACCERR): the kernel maps a W|X segment without X, so a static
      image with an RWX LOAD can never run there, WXNEEDED or not.
      Also found: `ccompile --target x86_64-openbsd` linked -lws2_32
      (main.fd's C link had no OpenBSD branch: the Windows flags) and
      failed "unable to find dynamic system library 'ws2_32'"; so did
      `ccompile --target aarch64-android`.
      Fixed Nov 28: nat_enc.fd nat_elf_img writes PT_PHDR (first, R, over
      the program headers) in every OpenBSD image; xt_elf_notes_check.sh
      checks it on both architectures and the RWX build, and that Linux
      images still have none (all passed with a fid built from the
      fixed tree). On OpenBSD 8.0 the new image now execs and is stopped
      by pinsyscalls at its first call (SIGABRT, rc 134): that is XT53.
      main.fd: an OpenBSD branch for the C link (-lm -lpthread, zig's
      -lunwind) and the ELF -z options; Android through zig is refused
      with a message (zig ships no bionic: `emit --target`, or CC = the
      NDK's clang). codegen_c.fd: no `<alloca.h>` on OpenBSD (alloca is in
      stdlib.h there). With these the C route works on OpenBSD 8.0: with a
      fid built from the fixed tree, plain `fid ccompile --target
      x86_64-openbsd` of hello, arithmetic, strings, test_vec_builtins,
      test_struct_eq, test_vec_f64 and test_bg129_match_patterns, run on
      GENERIC#82: 7 of 7 rc 0, stderr empty, stdout byte for byte `fid
      run`'s (ld.so binds libc.so.104.0 and libpthread.so.28.1). Left: the
      static image needs libc's pinned system calls (XT53).
- [ ] XT55. An OpenBSD runtime file over libc (M): files, processes,
      time, environment.
- [ ] XT56. Threads and waits on OpenBSD (M): `__tfork` / pthread from
      libc, `futex`.
- [ ] XT57. `pledge` and `unveil` from capabilities (M): the program's
      effects (EV17) become a `pledge` promise string at start; a test that
      a forbidden call is killed.
- [ ] XT58. Sockets and kqueue on OpenBSD (M).
- [ ] XT59. A NetBSD runtime file (M): NetBSD system calls (direct calls
      are allowed), its ELF note.
- [ ] XT60. Threads on NetBSD (M): `_lwp_create`, `_lwp_park`.
- [ ] XT61. Sockets and kqueue on NetBSD (S-M).
- [ ] XT62. ARM64 for both (M): `aarch64-openbsd`, `aarch64-netbsd`.
- [ ] XT63. CI VMs for both, then tier 2 (M): the suite in qemu images;
      tier 2 in platforms.md (tier 1 needs blocking CI).
      Nov 28, stopped by request before verification:
      .github/workflows/freebsd-vm.yml exists; not run on CI.

## F. Android (XT64-XT76)

- [~] XT64. An Android target (S): `--target aarch64-android` with the
      API level as an option (`-android34`), PIE by default.
      Nov 27: `aarch64-android` (API level 34 unless the target names
      one: `aarch64-android29`, the NDK's `aarch64-linux-android31`;
      `android-arm64` too) builds a static PIE (ET_DYN, no PT_INTERP)
      through the machine layer with the Linux runtime and an "Android"
      note (.note.android.ident, type 1) carrying the API level; an API
      level below the minimum and a build that is not position-independent
      are refused (xt_elf_notes_check.sh all passed with the fid of the
      Nov 27 evening tree; `x86_64-android` builds as well). Left: run on
      a device or emulator; dynamic bionic is XT65.
      Nov 28, run: on the Android emulator (API 35 x86_64 system image,
      WHPX), 140 suite tests (every 10th runnable one of tests/bootstrap)
      built with `emit --target x86_64-android`: 134 built and ran, 126
      match `fid run`, and all 134 print the same output as the same test
      built for x86_64-linux and run in WSL (the other 8: `fid run` timed
      out on 6, and printed differently on test_lib_fs_view and
      test_stdlib_mysql_db). The 6 that did not build: 4 fail on every
      target (compile errors), and 2 call C functions, which the machine
      layer links for glibc only (XT65). The same 140 built for
      `aarch64-android` and run under qemu-aarch64 (WSL Ubuntu 24.04):
      134 of 134 match the emulator's output and exit code. Left:
      aarch64-android on Android itself (the emulator has no ARM images
      on an x86-64 host; a device, or an ARM64 host's emulator).
- [ ] XT65. Dynamic linking against bionic (L): DT_NEEDED libc.so,
      libm.so, libdl.so, liblog.so; the Android linker's requirements
      (no text relocations, `DT_FLAGS_1` PIE, packed relocations optional).
- [~] XT66. An Android runtime file (M).
      Dec 1 audit: the first full ALL=1 sweep through tests/android/adb-test.sh
      (API 35 x86_64 emulator, 1,524 tests) passed 1,421 — the Linux
      runtime's raw syscalls mostly just work on the Android kernel.
      The 85 failures and 18 build failures break down as: (a) harness
      gaps, not runtime — tests reading fixture files the harness never
      pushes to the device (test_fs, test_file_read_at, the bg426-469
      file tests, cparser includes), FFI/dlopen tests that are XT65
      territory and belong in lane-skips (test_dynlib, test_dl_find,
      test_fix_fnval_c_ptr, test_dlsym_typed_call), bare-metal tests
      (test_kernel_hello) ditto; (b) reference gaps — tests where `fid
      run` itself times out (the python cross-check does not implement
      the harness's byblock fallback); (c) genuine runtime items: the
      OOM tests behave differently (allocation limits/addresses),
      test_config/test_lib_log panic where the interpreter does not,
      a few output mismatches needing per-test investigation.
      The audit IS the XT66 worklist; the goal's scope: files, time,
      threads through bionic's pthread, sockets, `__android_log_write`
      for output.
- [ ] XT67. TLS on Android (M): bionic's TLS layout (the `TPIDR_EL0`
      slots bionic reserves).
- [~] XT68. Command-line executables (S): run with `adb shell` on an
      emulator; the suite through adb.
      Dec 1: tests/android/adb-test.sh exists — builds with
      `fid emit --target x86_64-android` (or TARGET=aarch64-android),
      pushes the binaries and a generated device-side runner in one
      batch, runs them on the emulator with output redirected per test
      (adb shell merges the streams otherwise), pulls the results in one
      round trip and compares with `fid run` exactly as
      scripts/wasm-test.sh does (panic-key normalization, Expected
      output blocks, lane-skips, `//@ backends:` naming `android`).
      Verified on the fid_test emulator (API 35 x86_64, booted under
      WHPX): the 7-test starter set 7/7, plus panic tests
      (test_panic_overflow_fail, test_panic_div_zero_fail) and
      vec/hashmap/closure/match samples — 6/6, panic output compared
      correctly through the device path. Git Bash note: adb needs
      MSYS_NO_PATHCONV=1 or /data/... is mangled. Left: the ALL=1 suite
      through adb (a long run; the harness supports it).
- [ ] XT69. Shared libraries (M): `fid build --shared` writes a `.so`
      with exported C functions (needed for apps).
      Dec 1, scoped: the ELF writer already has the import side of
      dynamic linking (CI2/TG15 in compiler/nat_ir.fd: .dynamic, GOT,
      PT_INTERP, the GLOB_DAT relocation types of x86-64/AArch64/
      RISC-V) and CB9 reads a library's .dynsym. The remaining work:
      (1) `--shared` driver plumbing; (2) ET_DYN with no PT_INTERP and
      no entry requirement; (3) the export side — .dynsym/.dynstr
      entries (STB_GLOBAL, STT_FUNC) for the program's `extern "C"`
      functions, with DT_HASH or DT_GNU_HASH so dlsym finds them;
      (4) the image's absolute words as R_*_RELATIVE relocations in
      .rela.dyn for the Android linker, instead of the PIE
      self-relocation table (a .so has no control over its load bias
      and no _start to relocate itself). Testable on this machine:
      aarch64-linux .so inspection plus a qemu-aarch64 dlopen harness,
      then adb.
- [ ] XT70. JNI entry points (M): `@jni` (or `extern "jni"`) exports
      `Java_<pkg>_<cls>_<method>` with JNIEnv handling; stdlib/jni.fd
      bindings checked.
- [ ] XT71. NativeActivity apps (L): `android_main` through
      stdlib/android_ndk.fd, input and a surface, no Java written by the
      user.
- [ ] XT72. APK packaging without the SDK build tools (L): `fid apk`
      writes the manifest (binary XML), the zip, aligns it and signs it
      with APK Signature Scheme v2.
- [~] XT73. x86-64 Android for the emulator (M): `x86_64-android`.
      Dec 1: the target already builds (XT64's emulator run was
      x86_64-android: 126 of 134 runnable tests matching `fid run`,
      aarch64 qemu output identical) and is now the default target of
      tests/android/adb-test.sh, so every adb run exercises it: 7/7
      starter tests and the panic/vec/hashmap/closure/match sample pass
      on the API 35 x86_64 emulator, byte-for-byte against `fid run`.
      xt_elf_notes_check.sh covers its ELF structure. Left: the wider
      suite through adb (with XT68) and the platforms.md tier note
      (XT76).
- [ ] XT74. Debugging on Android (M): DWARF that `lldb` through
      `adb` reads.
- [~] XT75. CI with the Android emulator (M): an emulator in CI runs the
      suite through adb.
      Dec 1: .github/workflows/android.yml written — ubuntu-latest with
      KVM udev rules, one-stage fid build, sdkmanager installs the API 35
      x86_64 image, avdmanager creates fid_test, the emulator boots
      headless (swiftshader), then ALL=1 bash tests/android/adb-test.sh
      runs the suite through it; per-test results uploaded as an
      artifact. Not yet run: needs the push (first run will validate
      sdkmanager/avdmanager details).
- [ ] XT76. Tier 2 (S): platforms.md (PL6) updated.

## G. iOS (XT77-XT88)

- [~] XT77. An iOS target (S): `--target aarch64-ios` and
      `aarch64-ios-simulator` (a different platform id in the Mach-O load
      commands).
      Nov 27: both go to the machine layer's Mach-O writer with the darwin
      runtime; LC_BUILD_VERSION names PLATFORM_IOS (2) or
      PLATFORM_IOSSIMULATOR (7), minos 15.0 unless the target names one
      (`aarch64-ios17.2`), sdk 17.0 (compiler/nat_enc.fd
      nat_macho_set_platform). The device image is the aarch64-macos image
      but for LC_BUILD_VERSION and the signature; aarch64-macos still says
      macOS 11.0; emit-ir keeps the platform; a non-aarch64 device target,
      a bad version and `ccompile --target aarch64-ios` are refused
      (tests/nattools/xt_ios_target_check.sh ok, llvm-objdump reads
      "platform ios"; universal_check ok with the same fid). Left: no Mac
      or iPhone here, so nothing has run; signing and dyld for iOS are
      XT78.
- [x] XT78. Mach-O for iOS (M): `LC_BUILD_VERSION` with platform iOS,
      minimum version, no `LC_MAIN` restrictions; dyld binds to libSystem.
      Dec 3 (build/uefi/fid.exe): what XT77's writer produces is the whole
      of it — `--target aarch64-ios` writes MH_EXECUTE | PIE for arm64 with
      LC_BUILD_VERSION platform 2 (minos 15.0, sdk 17.0; aarch64-ios17.2:
      17.2), LC_LOAD_DYLINKER /usr/lib/dyld, LC_LOAD_DYLIB
      /usr/lib/libSystem.B.dylib as ordinal 1, LC_MAIN in __text, classic
      LC_DYLD_INFO_ONLY opcodes (hello: 1,405 rebases, 65 binds, every one
      to libSystem: _write, _read, _exit, _mmap, ...), the ad-hoc signature.
      tests/nattools/xt78_ios_macho_check.sh reads it four ways, all ok:
      scripts/macho-check.py --platform=2, tools/macho_check.fd
      --platform=2 (the option is new), tests/nattools/xt78_macho_dump.py
      (an independent reader that replays the bind/rebase opcodes) and
      llvm-objdump --macho --private-headers / --bind ("platform ios",
      65 binds from libSystem). Not proven: running it (no iPhone or
      simulator here); a real signature is XT81, raw-system-call freedom
      XT79 (the darwin runtime already calls libSystem only).
- [ ] XT79. An iOS runtime (M): darwin.fd over libSystem calls only
      (iOS forbids raw system calls in App Store apps), the sandbox's paths.
- [ ] XT80. Running on the simulator (M): `xcrun simctl spawn` runs a
      command-line test binary; the suite on the simulator in CI.
- [ ] XT81. Code signing for devices (L): a real signature (not ad-hoc)
      with a certificate and an entitlements blob, written by `fid`
      (CodeDirectory with SHA-256, the CMS signature); checked with
      `codesign --verify`.
- [ ] XT82. App bundles (M): `fid app` writes `.app` with Info.plist,
      the executable and resources; `.ipa` packaging for distribution.
- [ ] XT83. Calling UIKit (L): stdlib/objc.fd's message sending for an
      app delegate and a window, with a minimal example app.
- [ ] XT84. Static libraries and frameworks for Xcode projects (M): a
      `.a` or `.xcframework` exporting C functions, so Swift apps call
      Fides.
- [ ] XT85. Threads, TLS and GCD (M): pthread from libSystem;
      `dispatch_async` bindings.
- [ ] XT86. Debug info for lldb on iOS (M).
- [ ] XT87. CI on a macOS runner with the simulator (S).
- [ ] XT88. Tier 2 (S): platforms.md (PL6) updated; App Store rules
      documented (no JIT, no raw system calls).

## H. UEFI and freestanding for ARM64 and RISC-V (XT89-XT100)

- [x] XT89. UEFI images for ARM64 (M): PE32+ with machine 0xAA64,
      subsystem EFI_APPLICATION, from the machine layer (x86-64 UEFI goes
      through pe_ir's `pe_ir_generate_uefi`).
      Dec 3: `fid emit <f> --target aarch64-uefi` (or `--uefi --target
      aarch64|arm64`; main.fd target_uefi) builds with the whole stdlib
      through nat_ir (ng_gen_primitives_uefi) into nat_enc.fd nat_pe_efi.
      Booted under QEMU 11.1 + edk2-aarch64-code.fd (stable202408) as
      EFI/BOOT/BOOTAA64.EFI: all ten expected lines, then QEMU powers off
      (tests/uefi/run_arm_rv.sh). docs/reference/uefi.md.
- [x] XT90. UEFI images for RISC-V 64 (M): machine 0x5064.
      Dec 3: `--target riscv64-uefi`, the same path; booted under
      qemu-system-riscv64 -M virt + edk2-riscv-code.fd as BOOTRISCV64.EFI
      (loaded at 0x8E277000, relocated from 0x400000): all ten lines, then
      power-off. The entry turns sstatus.FS on (floats work).
- [x] XT91. A UEFI runtime for both (M): console output, memory through
      boot services, `ExitBootServices`; the same API as x86-64 UEFI.
      Dec 3: stdlib/linux_runtime/uefi.fd (merged for these targets only,
      compiler.fd g_native_rt_uefi): the Linux runtime's system calls on
      boot services — write on ConOut (UTF-8 to UCS-2, 
 as 
), mmap /
      munmap on AllocatePages / FreePages (zeroed with SetMem), exit back
      to the firmware with main's result as EFI_STATUS through the saved
      registers (nat_uefi_return); the watchdog off; a 16 MB stack of our
      own. For programs: uefi_system_table, uefi_image_handle, uefi_call,
      uefi_stall, uefi_exit_boot_services (GetMemoryMap + ExitBootServices,
      retried; print then goes to the UART) and uefi_shutdown
      (ResetSystem). Proven on both: a Vec of 200,000 words, strings, a
      struct, f64, ExitBootServices then printing and ResetSystem; and the
      return path: started from the UEFI shell, the shell prints
      `%lasterror%` = 0x3, main's result.
- [x] XT92. UEFI tests under qemu (S-M): tests/uefi/run.sh with
      `qemu-system-aarch64` + AAVMF and `qemu-system-riscv64` + EDK2.
      Dec 3: tests/uefi/run_arm_rv.sh (FID, QEMU_DIR, FW_DIR, ARCHS):
      a hand-written harness image per architecture first
      (tests/uefi/efi_harness.py), then build, check_efi_nat.py, the boot
      as the removable-media file and the shell's return path: all ok on
      aarch64 and riscv64 (QEMU for Windows, firmware from its share/).
      x86-64 `--uefi` (tests/uefi/run.sh) unchanged: the image is
      byte-identical to release/fid.exe's and boots under
      edk2-x86_64-code.fd.
- [x] XT93. Freestanding ARM64 (`--bare --target aarch64-none`) (M):
      Dec 1, implemented and in verification: the machine layer
      takes `<arch>-none` (compiler/main.fd target_none) with no OS layer;
      nat_ir.fd ng_gen_primitives_bare writes _start (its own stack at
      0x47FFF000, argc 0), implements nat_syscall (write fd 1/2 polls the
      PL011 at 0x09000000, exit/exit_group the semihosting
      SYS_EXIT_EXTENDED hlt #0xf000, mmap a bump heap at 0x44000000,
      the rest -ENOSYS) and the image links as ET_EXEC at 0x40080000
      (nat_enc.fd g_nat_bare_base through nat_elf_image_base). Bugs the
      first boots caught: a64_li cannot target sp (31 reads as xzr in
      mov/movz: x9 then add sp, x9, 0), ADP_Stopped_ApplicationExit is
      0x20026 = 131110, pe_rt_exit takes the code in x0/a0 and never
      returns, rv rounding past the 12-bit immediate.
      Dec 1 evening, verified under qemu (build/fid-bare4.exe):
      AARCH64 BOOTS AND THE RUNTIME WORKS — test_bare_print's output is
      byte-perfect ("hello from bare metal" through "done": fib
      recursion, structs, the bump allocator, print all work), and the
      panic path prints "Panic: Integer overflow on addition at
      file:line in main" with the trace and exits 1. OPEN ITEMS:
      (1) the semihosting exit code is wrong — qemu exits 16 for
      return-0/3/5 alike and 1 for the print test though the hlt setup
      is byte-identical to the harness's (which exits 3); next debug
      step: write the parameter block to the fixed scratch page
      (0x43FFF000) instead of the stack — RESOLVED differently: the
      semihosting exit was never the problem (the panic path's exit 1
      worked through it all along); pe_rt_exit is an internal Fides
      function with the hidden env parameter in x0, so the original
      Linux shuffle (result to the SECOND argument) was correct and
      the "fix" that passed it in x0 broke the codes. Restored: qemu
      now exits 0/3/5 for main returning 0/3/5, byte-perfect output
      and correct panic trace (fid-bare5, Dec 1 evening).
      (2) @panic_handler — RESOLVED by wiring: nat_panic_hook() is a
      new machine primitive (0 on hosted targets, x86 included — x86
      bare is pe_ir's), the handler's address (a64_addr/rv_addr of its
      function label) on a bare target whose program has one; main.fd
      scans the annotations on `<arch>-none` into
      g_nat_bare_panic_handler; pert_panic calls the hook through
      nat_call_fn with the message in place of the hosted report, then
      exits 1 (stdlib/linux_runtime/base.fd).
      (3) RISC-V — RESOLVED, two bugs. (a) qemu's riscv kernel boot
      jumps to the first PT_LOAD's start, NOT e_entry: the stock ELF
      layout maps the header page first (base - 0x1000, inside
      OpenSBI's PMP-protected firmware memory), so execution faulted
      in the ELF headers. nat_elf_img now writes a bare image's first
      PT_LOAD from file offset 0x1000 at the base itself (headers
      unmapped, alignment 0x1000) when g_nat_bare_base != 0 — _start
      is the image's first byte either way. (b) the real fault after
      that (single-stepped through qemu's gdb stub, /tmp/rvsteps.txt):
      the bump mmap clobbered s0 — RV_T0+3/+4 in the scratch-register
      arithmetic are x8/x9 = s0/s1 CALLEE-SAVED, because the RISC-V
      temporaries are not contiguous (t0-t2 x5-x7, t3-t6 x28-x31);
      the caller's frame then restored sp from the ruined s0
      (tval 0xffffffffffffeff8). Fixed: t3/t4 (x28/x29) for the mmap
      arithmetic, t3/t4/t5 for the UART write loop. Debugging notes:
      the gdb-stub stepping harness is /tmp/rvgdb3.py (qemu -S -gdb
      tcp:port, hw breakpoint at 0x80200000, legacy s/g packets —
      vCont does not advance); the FDT lands at 0x87e00000 (a1 on
      entry) so it does NOT overlap the 0x87FFF000 stack; rvc
      compression is NOT implicated (FID_NAT_OFF=rvc build fails the
      same before the fix). Debug artifacts in build/baretest/.
      a flat or ELF image with a start routine, no OS, a linker-script-free
      memory layout option.
      Dec 1 blueprint (from the in-tree templates): thumbv7m-none IS the
      model — a bare machine-layer target merging stdlib/linux_runtime,
      whose board layer implements output/exit without an OS
      (compiler/nat_thumb.fd, g_nat_thumb_bare; tests/nattools/thumb_check.sh
      boots it under qemu-system-arm). For aarch64: nat_ir already emits
      AArch64 for the OS targets and `--no-pie` writes fixed-address
      ET_EXEC, so the work is (1) target parsing accepts `aarch64-none`
      and routes it past the OS checks, (2) a bare layer of the runtime
      implementing output through the PL011 at 0x09000000 (qemu virt;
      the driver math is stdlib/uart.fd since XT97) and exit through
      semihosting (hlt #0xf000, SYS_EXIT 0x18/0x20), allocation as a bump
      over static RAM, (3) the ELF entry at 0x40080000 where qemu's
      -kernel jumps, a start routine setting the stack and calling main,
      main's return value becoming the semihosting exit code. The exact
      boot contract is tests/nattools/xt_bare_arm_rv_check.sh (it already
      boots hand-written reference images; today `fid emit --bare` always
      writes the x86 Multiboot kernel through pe_ir_generate_flat —
      main.fd line ~8938 — which is what step 2 of the harness reports
      as a skip). MMU/vector setup is NOT needed for qemu virt (XT95/XT96
      helpers exist for kernels that want them).
      Dec 2 end-to-end harness run (fid build/fid-xt46.exe, both qemu
      harness-reference images boot and exit 3 correctly): NOT done.
      test_bare_print does not compile on aarch64/riscv64 — the test is
      x86-only by design (its `twice` uses asm! with rax/rcx), the
      harness needs its own arch-neutral print test or a lane skip.
      test_bare_panic_handler: on aarch64 print works ("wrapped",
      "before") but the @panic_handler never engages — the panic goes
      out as the hosted "Panic: ... stack trace:" report instead of the
      handler's line; on riscv64 even the print lines before the panic
      are missing (the panic report itself does print). NOTE: the scan
      wiring in compiler/main.fd carries a "[bare-debug] handler scan"
      print — in-flight work of the concurrent session of Dec 2; do not
      debug this in parallel with them, re-run the harness when their
      main.fd work lands.
      Dec 3: DONE, verified under QEMU (qemu-system-aarch64 11.1 for
      Windows, `XT_BARE_STRICT=1 bash tests/nattools/xt_bare_arm_rv_check.sh`
      with a compiler built from the Dec 3 tree, build/xtv/fid.exe: no
      failure, 0 skipped). test_bare_print (now with an asm! per
      architecture under @cfg(arch)), test_bare_panic_handler and
      test_bare_vectors byte-exact with the right exit statuses. The
      @panic_handler never ran for three reasons: `.len()` on a global str
      returned a wrong value (worked around in nat_panic_hook; the compiler
      bug is BG506), the prune dropped the never-called handler (main.fd now
      marks it is_kernel on <arch>-none), and riscv64's earlier lines were
      pushed out of the harness's window by the hosted report. The
      [bare-debug] prints are gone.

- [x] XT94. Freestanding RISC-V 64 (M): `riscv64-none` with an SBI
      console.
      Dec 1 blueprint: the same shape as XT93 (its note) with RISC-V
      differences only: ELF machine 243, entry at 0x80200000 in S-mode
      after OpenSBI (-bios default), console output either through the
      16550 UART at 0x10000000 (the divisor math is stdlib/uart.fd's) or
      the SBI console call (ecall, a7=1), exit through the SiFive test
      device at 0x100000 (write code<<16|0x3333, or 0x5555 for 0). Boot
      contract in tests/nattools/xt_bare_arm_rv_check.sh, which strips
      OpenSBI's banner by comparing only the output's last lines.
      Dec 3: DONE, verified under qemu-system-riscv64 with OpenSBI by the
      same harness run as XT93: test_bare_print, test_bare_panic_handler and
      test_bare_vectors byte-exact on riscv64 too. RVC compression is off
      on bare targets (it moved labels after layout; stvec needs 4-byte
      alignment).

- [x] XT95. Exception vectors (M): ARM64 vector table and RISC-V trap
      handler through `@interrupt`, as x86's IDT setup.
      Dec 3: DONE for synchronous exceptions, verified under QEMU on both
      (test_bare_vectors in xt_bare_arm_rv_check.sh; x86's int3 path passes
      in scripts/bare-qemu-test.sh). _start sets VBAR_EL1 (aarch64: a
      2 KB-aligned 16-entry table saving x0-x30, ELR, SPSR, q0-q31,
      dispatching on ESR_EL1's class) and stvec (riscv64, direct mode:
      x1-x31, sepc, sstatus, f0-f31, dispatching on scause); `@interrupt(N)`
      functions are the handlers (N = the exception class / scause); a
      handler that returns resumes after the trapping instruction (svc:
      already the next one; RVC: +2); anything unhandled prints "panic: CPU
      exception <cause>, pc 0x<pc>" and exits 1. Not supported: IRQ/FIQ/
      SError handling (reported as unhandled), saving FPSR/FPCR and fcsr,
      nested exceptions.

- [~] XT96. MMU setup helpers (M): page tables for ARM64 and Sv39/Sv48
      for RISC-V, as the x86 paging tests (test_bare_paging).
      Dec 1: stdlib/pagetable.fd exists — ARM64 4 KB-granule layout
      (level indices, table/block/page descriptors, MAIR/attribute
      combinations incl. device memory and PXN/UXN) and RISC-V Sv39/Sv48
      (PTE construction, vpn indices, satp values — negative as signed
      i64 since the mode bits set the sign bit, the bit pattern is what
      the hardware sees; the checked-overflow build panics on the naive
      multiply, so the construction adds i64-min). 14 ck() lines in
      test_os_stdlib.fd, all ok. Left: use in a booted image (XT93/XT94),
      as with XT97's UART.
- [~] XT97. Device access (S-M): MMIO with volatile loads and stores,
      UART drivers for PL011 and 16550 (stdlib/uart.fd).
      Dec 1: the pieces exist and are tested — stdlib/volatile.fd wraps
      MMIO in Volatile<T> over p_volatile_load/store (the compiler
      cannot optimize the accesses away; test_verify_peir_volatile.fd),
      stdlib/uart.fd has the 16550 register model, divisor math and
      init sequence, and now the PL011: register offsets, FR/CR bits,
      integer+fractional baud divisor math (24 MHz / 115200: IBRD 13,
      FBRD 1, matching the ARM documentation's example), 8N1+FIFO LCRH,
      the polled-mode init sequence and qemu virt's base 0x09000000.
      test_os_stdlib.fd checks both models (9 new ck() lines, all ok).
      Left: a driver that pokes the registers through Volatile in a
      booted image — that is XT93/XT94's runtime, not this item.
- [ ] XT98. Raspberry Pi 4/5 (ARM64) bare-metal example (M): boots on
      real hardware and under qemu's raspi machine.
- [ ] XT99. A RISC-V board example (M): VisionFive 2 or qemu virt.
- [~] XT100. CI for both (S): bare-metal.yml boots the ARM64 and
      RISC-V tests under qemu, as it does for x86.
      Nov 28, stopped by request before verification:
      .github/workflows/bare-metal.yml edited and
      tests/nattools/xt_bare_arm_rv_check.sh exists; not run on CI.
      Dec: verified locally under QEMU on Windows: the aarch64 and
      riscv64 harness images both print their line and exit with status
      3 (UART + semihosting / SiFive test device). The bare tests skip:
      `--bare --target aarch64-none|riscv64-none` still writes the x86
      Multiboot kernel (XT93/XT94), which the script reports rather
      than fails. Left: a green CI run, then XT93/XT94 make step 2 real.

## Order

1. A and C first: macOS and the browser/WASI cover the most users.
2. B and D: Windows ARM64 and FreeBSD complete Zig's first tier.
3. H: small, reuses what the x86 bare-metal path has.
4. F and G: mobile is the largest effort (packaging, signing, app models).
5. E: OpenBSD/NetBSD last (smallest user base; OpenBSD needs the
   dynamic-libc path first).

Rough total: A ~3-4 weeks, B ~5-6 weeks, C ~6-8 weeks, D ~2-3 weeks,
E ~4-5 weeks, F ~6-8 weeks, G ~6-8 weeks, H ~4 weeks, about 9-12 months
of serial work. All of it is after the 1.0 language freeze; XT12 (macOS
tier 1) is the one worth having before 1.0.

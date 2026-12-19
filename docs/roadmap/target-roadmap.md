# Target Roadmap — Every Major Platform, No Toolchain

> Finished goals (24) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/target-roadmap.md](done/target-roadmap.md). This file keeps the open and partly done ones.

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
- [~] XT5. Thread-local storage on Darwin (M): the TLS slot the runtime
      uses (pe_scope_key / word 0 of the TLS table on Linux) works on
      macOS ARM64 and x64.
      Dec 4 (written, not run): on macOS the thread block lives under a
      pthread key: nat_ir's macOS `nat_tls_get`/`nat_tls_set` call
      `nat_tls_get_mac`/`nat_tls_set_mac` and emit no TPIDR_EL0 or fs
      access, so `@thread_local`, sync_tls keys, the `spawn scope` slot
      and per-thread heaps all go through it.
      stdlib/linux_runtime/darwin.fd now creates the key in
      `pe_mac_start` (aborting if pthread_key_create fails, the ready
      flag set only after the key exists), and `pe_mac_clone` starts
      detached pthreads with the Linux thread stack size (8 MB;
      `pe_mac_thread_attr`); the import-33 constant has its true name,
      PE_M_PTHREAD_ATTR_SETSTACKSIZE. tests/nattools/xt5_darwin_tls.fd
      (four threads, a nested scope) and xt5_darwin_tls_check.sh (skips
      off Darwin); both macOS targets emit hello and the test with
      build/r11/fid.exe. Still needed: run xt5_darwin_tls_check.sh on
      arm64 and x86-64 macOS; optionally an inline TPIDRRO_EL0/gs read
      in nat_ir's `ng_gen_primitives_mac` instead of calling
      pthread_getspecific; drop the unused runtime stack mapped per
      macOS thread in conc.fd `pe_spawn_os`; then [x].
- [~] XT6. Signals and panics with traces (S-M): stack overflow from the
      guard page, SIGSEGV/SIGBUS to "Invalid memory access", traces with
      function names (`pe_fn_name_at`).
      Dec 4 (written, not run): stdlib/linux_runtime/darwin.fd's `pe_mac_on_signal` decides whether a SIGSEGV/SIGBUS is a stack overflow from the Darwin ucontext's sp (within 64 KB of it, or inside the main thread's window below the frame `pe_mac_start` now records in `pe_mac_stack_top`), and tells `pe_on_signal` through the thread block's guard words (on macOS `nat_start_sp` is a heap block and pthread stacks are not the runtime's). The trace starts at the faulting frame: the handler's frame record is pointed at the ucontext's pc and fp (x86-64 rip/rbp/rsp at 144/64/72, arm64 pc/fp/sp at 272/248/264 of the mcontext), so `pe_fn_name_at` names the faulting function. Hello emits for aarch64-macos and x86_64-macos still build; `fid check` passes on tests/nattools/xt6_overflow.fd, xt6_null_write.fd and xt6_panic.fd. Still needed: run tests/nattools/xt6_darwin_fault_check.sh on an arm64 and an x86-64 Mac, and an overflow test on a spawned thread (exact thread guards need runtime-owned pthread stacks with a safe unmap at exit); then [x].
- [~] XT7. Code signing that Gatekeeper and `codesign --verify` accept
      (M): the ad-hoc signature nat_enc.fd writes, checked on the runner,
      plus hardened-runtime flags as an option.
      Dec 4 (written, checker run; new writer run once in the
      interpreter): compiler/nat_obj.fd writes the ad-hoc signature as
      `codesign -s -` does: CodeDirectory 0x20400 with the executable
      segment, SHA-256 and 4 KB pages, an empty requirement set in
      special slot 2 and an empty CMS blob. FID_MAC_HARDENED=1 adds
      CS_RUNTIME with a 0x20500 directory whose runtime field is the SDK
      version; FID_MAC_ENTITLEMENTS=<plist> embeds the entitlements as
      XML (slot 5) and DER (slot 7); FID_MAC_IDENTIFIER sets the
      identifier. tools/macho-sign-check.py recomputes every page and
      special-slot hash and checks fields and layout; it passes the old
      fid's aarch64 and x86_64 hello images and catches four injected
      corruptions; the new writer's hardened, entitled output (run in
      the interpreter on a fake arm64 image) passes it with all
      expectations; the default output has not been run.
      tests/nattools/xt7_codesign_check.sh runs the checker everywhere
      and codesign --verify --strict, spctl and the image on a Mac
      (ad-hoc images are rejected by Gatekeeper by design). Still
      needed: rebuild fid, run xt7_codesign_check.sh on Windows or Linux
      and on a macOS arm64 and x86_64 machine (the DER entitlements as
      codesign -d shows them); the FID_MAC_* switches in the build key
      (inc.fd); then [x].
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
- [~] XT9. Linking system frameworks (M): `extern "C"` against
      libSystem, CoreFoundation and Security by name, binds through dyld
      (the GOT path), with `.tbd`-free lookup; a test calling one of each.
      Dec 18 (checked by structure, not run on a Mac): the binding was
      already in the tree (TG15, `nat_macho_dylib_path`): `extern "C" link
      "CoreFoundation.framework"` names the library in the source.
      `tests/nattools/xt9_frameworks.fd` calls `getpid`,
      `CFAbsoluteTimeGetCurrent` and `SecRandomCopyBytes`;
      `xt9_frameworks_check.sh` finds, for aarch64-macos and x86_64-macos,
      an `LC_LOAD_DYLIB` for each of the three libraries and one bind per
      symbol to a `__DATA` pointer, with the ad-hoc signature still valid.
      Open: run the script on an arm64 and an x86-64 Mac (it runs the
      program there and expects `pid ok`, `time ok`, `random ok`).

- [ ] XT10. Debug info on macOS (M): DWARF in the Mach-O (or a
      `.dSYM`) that `lldb` reads: breakpoints by line, locals.
- [ ] XT11. Native self-host on macOS (M): `fid emit compiler/main.fd`
      on a Mac builds a `fid` that rebuilds itself byte for byte, as the
      Windows native fixpoint of Nov 24.
      Related, not merged (Dec 4 2026 review of overlaps): CN14 (cons-roadmap.md), macOS confirmed.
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
- [~] XT23. A CI runner for Windows ARM64 (M): GitHub's windows-11-arm
      runner or an emulated one; the suite on it.
      Done: .github/workflows/windows-arm.yml - windows-11-arm, builds
      fid in one stage, runs the suite through the interpreter and the
      aarch64-windows C path, and asserts `emit --target
      aarch64-windows` still refuses with the honest XT14 error rather
      than writing a broken PE. Left: its first run on the hosted
      runner; the emit lane once XT14-XT22 land.
      Dec 18: windows-arm.yml ran on Dec 5 (runs 47539044484 and 47535556791):
      the windows-arm64 job fails in both.
- [ ] XT24. PDB debug info for ARM64 (M): compiler/pdb.fd's records for
      ARM64 registers, so WinDbg and Visual Studio debug the output.
- [ ] XT25. C callbacks on Windows ARM64 (S): BG166's entry adapters for
      the Windows ARM64 convention.
- [ ] XT26. The native `fid` for Windows ARM64 (M): `fid` built with
      `--target aarch64-windows` runs `run`, `check`, `emit`.
- [ ] XT27. Tier 1 (S): the suite blocking in CI; platforms.md and the
      installer list Windows ARM64.

## C. WASM native to tier 1, WASI preview 2, the browser (XT28-XT42)

- [ ] XT29. Green tasks that interleave on WASM (L): today tasks run to
      their end when entered (docs/reference/tasks.md); stack
      switching through asyncify-style transformation or the stack-switching
      proposal, so channels between tasks work.
      Its test: test_tasks (from XT28, Dec 4), which times out on
      `fid wasm` because a task runs to its end when entered; it passes
      on C.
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
- [~] XT40. Debug info (M): DWARF custom sections (or source maps) that
      Chrome DevTools reads.
      Dec 18 (written and checked, not loaded in Chrome): `fid wasm -g`
      writes `.debug_abbrev`, `.debug_info`, `.debug_line` and
      `.debug_str` (DWARF 4, addresses are offsets into the Code
      section): one compile unit, one subprogram per function body, one
      line sequence per function (compiler/wasm.fd "Debug info (XT40)").
      `tests/wasm/debug-check.sh` passes: a hand decoder
      (`check_dwarf.py`) finds every marked line of `debug_lines.fd`,
      `llvm-dwarfdump --verify` reports no error, and wasmtime's trap
      trace names the right file and lines. Without `-g` the module is
      unchanged (hello world 99,754 bytes; 116,010 with `-g`). Open: a
      session in Chrome DevTools; `DW_AT_comp_dir`; variables and types;
      the check in CI.

- [~] XT41. A CI lane per runtime (S): wasmtime, Node and a headless
      browser run the suite.
      Dec 4: scripts/wasm-test.sh WASM_RUNTIME=node|wasmtime|browser
      (scripts/wasm-browser-run.mjs: headless Chrome/Edge over DevTools, a
      WASI host without files); .github/workflows/wasm-runtimes.yml runs
      the suite in three lanes. The two bugs the lanes found are fixed:
      every panic recursed (wasm.fd had no nat_panic_hook primitive; now
      0, so pert_panic reports), and the exit status is its low byte
      (wasm.fd _start, wasi.fd exit), so wasmtime takes 300 as 44. With
      build/r10 the wasm subset passes 13 of 13 on node, wasmtime 50 and
      headless Chrome (10 of 13 before).
      Dec 4, later (written, not run): wasmtime refuses an exit status of
      126 to 255 (WASI reserves them), so on WASM_RUNTIME=wasmtime
      scripts/wasm-test.sh lists a test whose wanted status (its Expected
      exit, else `fid run`'s) is 126 or more, after the low byte, as SKIP
      with that reason instead of FAIL. Left: a CI run of the three lanes
      (needs a push).
      Dec 7: two separate causes made the lanes red — the artifact's CPU,
      which took a whole lane down before any test ran, and 13 tests that
      were already failing (Dec 5's browser lane: 1468 passed, 13 failed,
      2 did not build). The three lanes share the image (ubuntu-26.04,
      provisioner 20261111.635) but not the hardware: Dec 6's browser lane
      recorded 1576 `BUILD <test>: ` lines with an empty reason and 3152
      SIGILLs, and Dec 7's node lane died at `release/fid version` (exit
      132) with a binary that runs under WSL here; the wasmtime lane
      finished (1522 passed, 13 failed, 0 did not build, 122 skipped of
      1657). Cause: `zig cc` compiles for the *native* CPU when the target
      is the host, so the build runner (a CPU with AVX-512) put 46,659
      `zmm` and 21,506 `ymm` instructions in release/fid-dev.
      scripts/ci/build-fid.sh now asks zig for `-mcpu=baseline` (a caller's
      -mcpu/-march/-target is kept), so every CI compiler built through it
      is portable, and wasm-runtimes.yml rebuilds the artifact on a lane's
      runner when it still does not run there. Reproducing the 13 with that
      artifact also taught scripts/wasm-test.sh to say what the red lanes
      could not: `fid version` and `fid run tests/bootstrap/hello.fd` are
      checked before the suite and stop it with one message when the
      compiler cannot run here (a signal is named: SIGILL, SIGSEGV...); a
      BUILD reason is never empty (the error line, else the status with the
      signal, else the log's last line — Dec 6's were bare); a coded
      `error[E0NN]:` (not only the bare `error: `) counts as a compile
      error, and "needs a native build" is a reason the interpreter is no
      reference (test_http_server was a FAIL, not a SKIP); a FAIL names the
      first differing output line (or the two panics); and on wasmtime a
      trap becomes "Panic: <msg>" with status 1 as scripts/wasm-run.mjs
      makes it on node, so test_deref_minimal's deliberate dangling deref
      compares on both. wasmtime also gets `-W max-wasm-stack=8388608`, the
      stack node has: test_cn80_deep_recursion (10,000 frames) trapped with
      "call stack exhausted" (134) and now passes.
      Left for a compiler build (all reproduced with the Dec 7 artifact):
      the wasm backend prints 0 where `fid run` prints f32 values
      (test_bg279_print_float_vec, test_bg299_vec_f32_literal_args,
      test_bg301_vec_f32_sort, test_f32_from_f64_values,
      test_tg21_vec_f32_compact, test_tg21_vec_f32_construct,
      test_vec_f32_index; test_fc75_interp_printf, which exercises printf,
      failed on that lane and passes here, unexplained), and
      test_zeroize_vec wipes 4 buffers where its Expected output says 3.
      test_ev6_chan_typed blocks under WASI (a producer spawned into a
      two-deep channel sends three items before main receives; rc 124)
      like the skipped test_bg194_chan_task_wait, so it belongs in
      scripts/lane-skips.txt. test_cn80_deep_recursion is also an
      interpreter regression: `fid run` of the Dec 7 artifact panics
      "Invalid memory access" at depth 4000 and up (2000 is fine) where
      release/fid.exe of Nov 30 runs all 10,000 — for known-bugs.md. The
      release path shares the zig default (scripts/bootstrap.sh builds the
      C of release/fid.exe with CC="zig cc" and no -mcpu), so a release on
      an AVX-512 runner ships an AVX-512 compiler.
      Left: a CI run of the three lanes (needs a push).
- [ ] XT42. Tier 1 (S): platforms.md moves `fid wasm` to tier 1; the C
      route for wasm32-wasi becomes optional.

## D. FreeBSD native (XT43-XT52)

- [~] XT51. CI in a FreeBSD VM (M): the suite under a FreeBSD image
      (qemu or a hosted runner).
      Done: .github/workflows/freebsd-vm.yml exists - a matrix job that
      downloads the FreeBSD RELEASE bootonly ISO (x86_64 and aarch64,
      checksum checked), builds fid in one stage, checks the XT44/XT50
      ELF branding, and runs a 6-test subset (hello, arithmetic,
      strings, file, fs, time, env_var_unset) inside the VM under QEMU
      via tests/nattools/xt_freebsd_vm_check.sh. Left: a green CI run;
      the subset growing toward the suite.
      Dec 4: the suite. tests/nattools/xt_freebsd_suite.sh runs every test
      of the suite (adb-test.sh's selection: 1,622 on aarch64) on a FreeBSD
      kernel: built with `fid emit --target <arch>-freebsd`, 250 images per
      boot on a FAT drive with tests/bootstrap's fixtures, stdout back in
      base64, compared with `fid run` by adb-test.sh's rules (lane-skips,
      `//@ backends:`, Expected blocks, panic keys); the VM driver is
      tests/nattools/fbvm.py. Checked first on 13 socket tests on aarch64
      (10 pass; test_runtime_connect_retry is the interpreter reference,
      test_bg205_socket_poll_fd_range needs p_socket_poll, which no native
      Linux target has). freebsd-vm.yml runs it on x86_64 after the
      sample (KVM; aarch64 under TCG would not fit the job), not blocking
      until a first CI run sets the baseline, results uploaded as an
      artifact. Left: that CI run, then making the step blocking.
      Dec 4 (run, aarch64 under TCG on this machine): the whole suite on
      aarch64-freebsd with build/xt49/fid-xt49.exe
      (tests/nattools/xt_freebsd_suite.sh, FreeBSD 15.1 bootonly ISO,
      JOBS=3): 1,546 passed, 29 failed, 25 did not build, 23 skipped, of
      1,623 (build/freebsd-suite/aarch64/results.txt,
      build/freebsd-suite-aarch64.log). Of the 25 that did not build, 10
      call C functions (extern "C"; the machine layer links those for
      glibc only, not FreeBSD's libc), 5 use builtins no native
      Linux-family target has (p_socket_poll, p_intern_str,
      p_string_is_empty/parse_int, p_gt_*), 2 are the
      comptime-reflection internal error (test_ev27_schema,
      test_fc36_comptime_reflect_no_ice), 3 ran out of memory in the
      .fidcache writers (ast_ser.fd:23, ir_ser.fd:2368) with three
      builds at once, and 5 (test_bg340, bg374, bg465, bg468, fc52) gave
      compile errors to look at. The failures are mostly tasks and
      channels (test_task_interleave, test_task_wait_cancel,
      test_chan_one_worker, test_chan_send_waits_full,
      test_async_suspend, test_bg194_chan_task_wait ...), dynamic
      loading (test_dl_find, test_dlsym_typed_call, test_dynlib),
      processes and sockets (test_process_pipes, test_ws_local,
      test_runtime_connect_retry, the interpreter reference), and a few
      others (test_qualified_names, test_fc39_match_value_no_arm,
      test_zeroize_vec, test_alloc_oom_panic); the outputs read back
      from the VM were not kept, so each still needs triage, first
      against the same tests on aarch64-linux to tell FreeBSD faults
      from machine-layer ones. Still needed: that triage, the x86_64 run
      in CI (KVM), dynamic linking against FreeBSD's libc for extern
      "C", then making the freebsd-vm.yml step blocking; then [x].
- [~] XT52. Tier 1 (S): platforms.md, cross-compilation.md updated.
      Dec 4: both documents updated — platforms.md moves FreeBSD native
      from tier 3 to tier 2 (runtime, branding, what the VM check covers on
      x86_64 and aarch64); cross-compilation.md no
      longer says there is no FreeBSD runtime (target table, the FreeBSD
      paragraph, the C-only list). Left for tier 1: a green, blocking
      freebsd-vm.yml (XT51) and the suite in the VM, not a sample.

## E. OpenBSD and NetBSD (XT53-XT63)

- [ ] XT53. Dynamic libc on OpenBSD (L): OpenBSD only accepts system
      calls from libc (pinsyscalls), so the runtime calls libc functions
      through a dynamically linked `libc.so`: an ELF with PT_INTERP,
      DT_NEEDED and the relocations (the CI2 dynamic-link path).
- [ ] XT55. An OpenBSD runtime file over libc (M): files, processes,
      time, environment.
- [ ] XT56. Threads and waits on OpenBSD (M): `__tfork` / pthread from
      libc, `futex`.
- [>] XT57. `pledge` and `unveil` from capabilities (M): the program's → merged into EV17 (evolution-roadmap.md), Dec 4 2026; its text is kept there.
- [ ] XT58. Sockets and kqueue on OpenBSD (M).
- [~] XT59. A NetBSD runtime file (M): NetBSD system calls (direct calls
      are allowed), its ELF note.
      Dec 4 (written, not built: nothing selects it yet):
      stdlib/linux_runtime/netbsd.fd is the Linux runtime's NetBSD
      layer, built like freebsd.fd: `pe_nbsd_syscall` turns the
      runtime's Linux system calls into NetBSD ones through a new
      seven-argument primitive `nat_nbsd_sc` (mmap's padding word; amd64
      `syscall` with the 7th argument at [rsp+8], aarch64 `svc #0` with
      the number in x17, carry flag on error), with the call numbers for
      amd64 and aarch64 in one table (doubtful ones marked `(?)`), errno
      mapping, open/fcntl/at/mmap flags, stat and getdents layouts,
      clocks, signals (`__sigaction_sigtramp` with a version-2
      trampoline the image must supply as `nat_sig_restorer`; siginfo
      and ucontext translated), fork, wait4, sysinfo/getrandom/affinity
      through sysctl. The [unverified NetBSD design note](../reference/netbsd-port.md)
      gives the nat_ir primitives to add (with FreeBSD's functions as the model), the
      `.note.netbsd.ident` (name NetBSD, type 1, desc 1000000000) and
      `.note.netbsd.pax` notes byte for byte, and the main.fd,
      compiler.fd and nat_obj.fd changes. `fid check` of the file merged
      with the base runtime gives only the errors freebsd.fd also gives
      (base runtime, unsafe). Still needed: the
      x86_64-netbsd/aarch64-netbsd targets in main.fd, nat_ir.fd,
      nat_obj.fd and compiler.fd; checking every `(?)` number against
      NetBSD 10's syscalls.master and headers; a run in a NetBSD VM
      (hello, files, spawn, a crash report, sockets) on both
      architectures; then [x].
- [~] XT60. Threads on NetBSD (M): `_lwp_create`, `_lwp_park`.
      Dec 4 (written with XT59, not built): netbsd.fd's threads:
      `pe_nb_clone` takes a `getcontext` and calls `_lwp_create` with
      pc, sp, the argument and the thread pointer replaced;
      `pe_nb_thread_main` clears the join word, wakes waiters and calls
      `_lwp_exit`; futexes are a spinlock-protected table of parked LWPs
      over `___lwp_park60`/`_lwp_unpark` (a wake before the park is
      remembered); a thread's stack is unmapped only after `_lwp_wait`
      (in place of FreeBSD's thr_exit state word). NetBSD's own
      `__futex` is not used (its number unconfirmed). Still needed: the
      compiler side of XT59, `_lwp_setprivate` for the thread pointer in
      nat_ir, and test_native_spawn_many and the task tests in a NetBSD
      VM; then [x].
- [~] XT61. Sockets and kqueue on NetBSD (S-M).
      Dec 4 (written with XT59, not built): netbsd.fd's sockets as on
      FreeBSD (AF_INET6 24, MSG_NOSIGNAL 0x400, accept4 through
      `paccept`) and epoll/eventfd over kqueue (40-byte kevent, read and
      write filters) and a pipe; kevent's number (435) is marked
      doubtful, since NetBSD 10 may have a newer kevent call. Still
      needed: the compiler side of XT59, the numbers checked, and the
      socket tests in a NetBSD VM; then [x].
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
      Dec 4, the harness half of the worklist (written, not yet run on the
      emulator): tests/android/adb-test.sh pushes all of tests/bootstrap
      (one tar, unpacked by toybox tar under /data/local/tmp/fidtest/tests)
      instead of only at_import/, for the fixture tests (test_fs,
      test_file_read_at, test_binary_io, the BG426-469 file tests, the
      cparser include tests, test_lib_fs_*, test_io_streams, ...); the
      lane-skips added for Android since Dec 1 cover the dlopen and C
      linkage tests, and four more are added now (test_tls13_local,
      test_stdlib_postgres_tls, test_verify_abi_c_mixed,
      test_verify_abi_c_tls: C linkage, XT65). Not skipped:
      test_std_aarch64_sys, test_std_regmap and test_std_riscv_csr, whose
      Dec 1 BUILD errors (no p_volatile_load16/store16) predate the 16-bit
      volatile builtins added the same afternoon (8b90c603, linux_runtime
      sys.fd pert_volatile_load16/store16): the next run should build them.
      Next: an ALL=1 emulator run to see
      what is left of (a), then (c): the OOM tests, test_config,
      test_lib_log, test_stdlib_trace, test_trace_spans.
- [ ] XT67. TLS on Android (M): bionic's TLS layout (the `TPIDR_EL0`
      slots bionic reserves).
- [~] XT69. Shared libraries (M): `fid build --shared` writes a `.so`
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
      Dec 18 (loads and runs on Linux, not loaded on Android): `fid build
      f.fd --shared --target <linux or android triple> [-o lib.so]
      [--export a,b]` writes an ET_DYN image with no PT_INTERP: the
      `@export`, `--export` and `@jni` functions in `.dynsym` (found
      through DT_HASH), DT_SONAME, one R_*_RELATIVE per absolute word, one
      GLOB_DAT per imported C function, and an `.init_array` entry that
      runs the global initializers (nat_obj.fd `nat_elf_shared`,
      image_writer.fd `img_elf_dyn`, nat_ir.fd `ng_shared_image`).
      `tests/nattools/xt69_shared_check.sh` passes: a C harness built by
      `zig cc` does `dlopen`/`dlsym` and calls every export on
      x86_64-linux (WSL), aarch64-linux and riscv64-linux (qemu), 15
      checks each; the aarch64-android and x86_64-android libraries are
      checked by structure only. Open: a load by bionic (no NDK here); one
      thread block per library, so calls from several threads share a
      heap and a thread started inside the library is not supported; the
      runtime's start-up state (`pe_rt_init`) is not set; a misspelled
      `--export` name is ignored without a message.

- [~] XT70. JNI entry points (M): `@jni` (or `extern "jni"`) exports
      `Java_<pkg>_<cls>_<method>` with JNIEnv handling; stdlib/jni.fd
      bindings checked.
      Dec 18 (exported and called through a fake JNIEnv, not run in a
      VM): `@jni("pkg.Class")` or `@jni("pkg.Class", "method")` on a
      function exports it as `Java_<pkg>_<cls>_<method>` with the JNI
      name mangling (nat_obj.fd `nat_jni_symbol`); it takes `JNIEnv*` and
      the object or class as its first two parameters.
      `tests/nattools/xt70_jni_check.sh` passes on x86_64, aarch64 and
      riscv64: the six `Java_org_fides_Demo_*` names are the whole of
      `.dynsym`, and a C harness calls them with a JNIEnv table.
      `tests/bootstrap/test_jni_table_spec.fd` checks the 235 slots of
      stdlib/jni.fd against the specification's order, and
      `scripts/jni-table-check.py` against a JDK 17 `jni.h`. Open: a run
      inside a Java VM or ART; overloaded natives (the `__<signature>`
      suffix); the two-parameter rule is reported at build time, not by
      `fid check`.

- [ ] XT71. NativeActivity apps (L): `android_main` through
      stdlib/android_ndk.fd, input and a surface, no Java written by the
      user.
- [~] XT72. APK packaging without the SDK build tools (L): `fid apk`
      writes the manifest (binary XML), the zip, aligns it and signs it
      with APK Signature Scheme v2.
      Dec 4 (written, partly run): tools/apk.fd builds a NativeActivity
      APK with no SDK build tool: a binary XML AndroidManifest.xml,
      lib/<abi>/lib<name>.so stored and 16 KiB aligned, assets, and APK
      Signature Scheme v2+v3 signing with an RSA-2048+ or P-256 PKCS#8
      key and a self-signed certificate or --cert; no resources.arsc,
      since the manifest refers to no resource. On a fake arm64 .so with
      a P-256 key, `fid run tools/apk.fd` produced an APK that
      `apksigner verify` (build-tools 35) accepts with v2 and v3 true,
      that `zipalign -c -P 16 4` accepts, and that
      tests/tooling/apk_check.py checks in full; aapt2 dump badging read
      the unsigned build's package, SDK levels, NativeActivity and
      native-code arm64-v8a. Signing in the interpreter took about 37
      minutes; the RSA, unsigned and refusal cases of
      tests/tooling/apk-check.sh have not been run. Still needed: the
      `fid apk` route in compiler/main.fd (owned by another session) and
      tools/apk.fd in the installer, a full run of apk-check.sh, a
      compiled apk tool for practical signing speed, and installing and
      launching an APK on a device or emulator once XT69 builds a real
      .so; then [x].
- [ ] XT74. Debugging on Android (M): DWARF that `lldb` through
      `adb` reads.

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
      Dec 18, the cause: compiler/ir_ser.fd `ir_module_load` declares the
      module's target in `var target` and again, inside its loop over the C
      callback entries, in a second `var target`; the struct it returns reads
      the second one, which the loop body leaves empty, so a loaded module's
      target is always "": `emit-ir file.fir` without `--target` says "no
      machine-layer target ''", and the "was lowered for X" warning never
      fires. The other checks of tests/nattools/xt_ios_target_check.sh pass
      `--target` by hand. Behind it is BG509, found the same day (a
      declaration in a loop body rebinds the outer name for the rest of the
      function): the rename of the inner variable is the least edit, BG510's
      fix in lower.fd the general one. Neither built.
      Dec 18 (a compiler built from HEAD bcb61b2d plus the fix, one
      stage with zig cc: build/goal-triage-1218/patchbuild/fid-dev.exe):
      compiler/ir_ser.fd `ir_module_load` reads the C callback entries
      into `cb_target`, so the module's `target` stays what the file
      says. tests/nattools/xt_ios_target_check.sh passes; without the
      fix it stopped at "emit-ir of aarch64-ios-simulator IR". The
      general cause is BG509 (not BG510, as the note above says); its
      fix in lower.fd is prepared. The target itself is unchanged:
      nothing has run on a Mac or an iPhone.
- [ ] XT79. An iOS runtime (M): darwin.fd over libSystem calls only
      (iOS forbids raw system calls in App Store apps), the sandbox's paths.
- [~] XT80. Running on the simulator (M): `xcrun simctl spawn` runs a
      command-line test binary; the suite on the simulator in CI.
      Dec 4 (written, not run): scripts/ios-sim-test.sh builds each test
      with `fid emit --target aarch64-ios-simulator` (x86_64 on an Intel
      Mac), picks or creates an iPhone simulator, boots it, runs each
      binary with `xcrun simctl spawn` and compares with `fid run` or the
      test's Expected output (results.txt: PASS/FAIL/BUILD/SKIP; `*-ios*`
      lane skips honored; SUITE=1 for the whole suite). Still needed: a
      run on a Mac (none here), then [x] with the pass count.
- [ ] XT81. Code signing for devices (L): a real signature (not ad-hoc)
      with a certificate and an entitlements blob, written by `fid`
      (CodeDirectory with SHA-256, the CMS signature); checked with
      `codesign --verify`.
- [~] XT82. App bundles (M): `fid app` writes `.app` with Info.plist,
      the executable and resources; `.ipa` packaging for distribution.
      Dec 4 (written; checked on Windows, not on a Mac):
      tools/app_bundle.fd builds `<Name>.app` from a `fid emit` macOS or
      iOS executable: macOS gets Contents/{Info.plist, PkgInfo,
      MacOS/<exe>, Resources/}, iOS a flat bundle with MinimumOSVersion,
      UIRequiredDeviceCapabilities, CFBundleSupportedPlatforms (iPhoneOS
      or iPhoneSimulator), UIDeviceFamily, UILaunchScreen, PNG icons and
      an optional embedded.mobileprovision. The platform and minimum OS
      come from the Mach-O header's LC_BUILD_VERSION (a `--target` that
      disagrees, or an x86-64 executable for an iOS device, is refused);
      Info.plist is an escaped XML plist (`--plist KEY=VALUE` extras).
      `--ipa` (Payload/<Name>.app) and `--zip` write archives with their
      own zip writer (deflate and CRC from compress.fd) whose entries
      are marked made on Unix with modes 0755 for the executable and
      directories and 0644 for files, so a bundle made on Windows keeps
      its x bit. tests/tooling/app-bundle-check.sh passes on Windows
      with build/r11/fid.exe (57 ok: layout, plistlib, zipfile modes and
      CRCs, six refusals); the bundle is unsigned and the tool prints
      what codesign, notarization or the provisioning profile need.
      Still needed: `fid app` in main.fd (a cmd_app running the tool)
      and the tool in the installer; the check on a Mac (plutil -lint,
      simctl install); signing through XT7/XT81; Assets.car and the DT*
      keys App Store submission checks; then [x].
- [ ] XT83. Calling UIKit (L): stdlib/objc.fd's message sending for an
      app delegate and a window, with a minimal example app.
- [~] XT84. Static libraries and frameworks for Xcode projects (M): a
      `.a` or `.xcframework` exporting C functions, so Swift apps call
      Fides.
      Dec 4 (written; checked here, not on a Mac): tools/xcframework.fd
      writes Apple static libraries (`lib`: a BSD ar archive whose first
      member is a sorted `__.SYMDEF SORTED` table read from each
      Mach-O's LC_SYMTAB, deterministic headers, a fat file for
      arm64+x86_64), C headers of a .fd file's `@export` and `extern
      "C"` functions or of a signature spec (`header`, `--fides-api` for
      the fides_init/fides_call entry points), and .xcframework
      directories (`framework`: xcodebuild's Info.plist with
      AvailableLibraries for ios-arm64, ios-arm64-simulator and
      macos-arm64_x86_64, Headers/<Module>/module.modulemap so Swift can
      `import` it, each archive's architectures and LC_BUILD_VERSION
      platform checked against its identifier).
      tests/tooling/xcframework-check.sh passes here with 0 failures
      against an independent Python reader and generator
      (tests/tooling/xcframework_check.py); an archive of a real `fid
      emit --obj --target aarch64-ios` object also passes, but that
      object's only global is `_fid_main`: native objects export no
      `@export` function yet (nat_obj.fd's g_nat_obj_exports is filled
      by no code in nat_ir.fd) and have no init entry, so two fid
      objects in one archive collide. Working path today: `fid ccompile
      --lib` then `clang -c -target arm64-apple-ios` per slice, then
      this tool. Still needed: C-convention export wrappers and an init
      entry in nat_ir.fd's object path, a `--staticlib` option, and the
      check on macOS (nm, lipo, xcodebuild, a Swift link); then [x].
- [ ] XT85. Threads, TLS and GCD (M): pthread from libSystem;
      `dispatch_async` bindings.
- [ ] XT86. Debug info for lldb on iOS (M).
- [~] XT87. CI on a macOS runner with the simulator (S).
      Dec 4 (written, not run): .github/workflows/ios-simulator.yml
      (macos-15; on pushes that touch the iOS files and by hand, input
      `suite`) builds fid in one stage, runs xt_ios_target_check.sh, then
      scripts/ios-sim-test.sh, and puts results.txt in the job summary
      and an artifact. Still needed: its first run, then [x].
      Dec 18: ios-simulator.yml: the simulator job passed on Dec 13 (run
      49166902671, 70713a52, started by hand) and failed on the next push (run
      49190966580, Dec 14, cba6b85e).
- [~] XT88. Tier 2 (S): platforms.md (PL6) updated; App Store rules
      documented (no JIT, no raw system calls).
      Dec 4: the App Store rules are documented
      (cross-compilation.md § App Store rules, and the iOS row of
      platforms.md): no JIT and no raw system calls are met by
      construction (ahead-of-time code, every system call through
      libSystem); the private `__ulock_*` futex and fork/execve (XT79),
      signing (XT81) and bundles (XT82) are not. Left: tier 2 needs a
      checked build at release time, which needs the simulator run (XT80,
      XT87); iOS stays tier 3 until then.

## H. UEFI and freestanding for ARM64 and RISC-V (XT89-XT100)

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
      Dec 4 (written, not built or booted): tests/bootstrap/test_bare_uart.fd
      is that driver. On a bare aarch64 image it programs the PL011 at
      0x09000000 itself (pl011_init_seq through Volatile store32, FR.BUSY
      and FR.TXFF polled) and writes its middle line byte by byte into DR;
      on riscv64 the same with the 16550 at 0x10000000 (uart_init_seq,
      store8, LSR.THRE/TEMT polled); hosted builds print the line.
      tests/nattools/xt_bare_arm_rv_check.sh boots it on both. Done when
      that script shows its three lines on both boards.
- [ ] XT98. Raspberry Pi 4/5 (ARM64) bare-metal example (M): boots on
      real hardware and under qemu's raspi machine.
- [~] XT99. A RISC-V board example (M): VisionFive 2 or qemu virt.
      Dec 4 (written, not built or booted): examples/riscv_virt_hello.fd
      for qemu virt (`fid emit --bare --target riscv64-none`, then
      `qemu-system-riscv64 -M virt -bios default -nographic -kernel`):
      prints through the runtime's console, programs and writes the 16550
      itself through Volatile, uses the heap, a Vec of structs and
      recursion, and ends QEMU with main's status through the SiFive test
      device; examples/README.md describes it. Its `//@ arch: riscv64`
      line makes xt_bare_arm_rv_check.sh (which now reads that line) boot
      it on riscv64 only. Done when that check shows its five lines.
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

## Moved here on Dec 4 2026 from competitive-roadmap.md

> These goals kept their IDs and their whole text; competitive-roadmap.md keeps a `[>]` line for each.

### Track PL — Platforms (competitive)

- [~] PL2. Tier 1: Windows x64, Linux x64, macOS ARM64, Linux ARM64 (release F4–F8)
      Nov 22 audit: the three Nov 22 blocker fixes are in the tree
      (cross-test HOST_ARCH; native_debugger PTRACE_GETREGSET;
      pe_win_stat st_dev/st_ino). Precise gap: a green tier1.yml run has
      never happened (33 runs: 30 cancelled, 2 failed, 0 success) and
      macOS ARM64's self-hosted fid dies in the 3-stage fixpoint
      (CB8/2g.79) — the single blocker also behind PL7 and PL6's iOS.
      (XL).
      Nov 17: scripts/tier1.sh (lanes, expected-fail, binaries) per
      platform; .github/workflows/tier1.yml on windows-latest,
      ubuntu-latest, ubuntu-24.04-arm, macos-15; scripts/lane-skips.txt
      for tests a target cannot run; dynamic binaries without a qemu
      loader are SKIP; bin-target-check.py fails runtime names imported
      from a shared library (docs/reference/tier-checks.md). Left: green
      full runs on all four (validation run and CI).
      Nov 22: two blockers fixed on this machine. pl2-lane-skips-check
      failed on a real aarch64 host (ubuntu-24.04-arm): cross-test.sh
      dropped the qemu runner on `uname -m`, ignoring HOST_ARCH, so the
      stand-in ELFs were exec'd directly (rc 126); the runner now follows
      HOST_ARCH and the check forces x86_64 — PASS in WSL. A smoke tier1
      (c and pe lanes PASS on Windows) exposed an `--nat` lane bug:
      fs_copy_file onto itself returned 0 and emptied the file —
      pe_win_stat never filled st_dev/st_ino, so pe_zc_same_file always
      said different files; pe_win_stat now fills them through
      GetFileInformationByHandle (import slot 80); `self: 27 true` on
      the --nat lane with a fid-dev rebuilt with the new import, and
      the focused tier1 lane passes. Third blocker: the arm64 runner
      itself failed cargo build — src/native_debugger.rs used the
      x86-only PTRACE_GETREGS; it now uses PTRACE_GETREGSET/NT_PRSTATUS
      on aarch64 (cargo check --target aarch64-unknown-linux-gnu PASS,
      in the worktree). Left: green full runs
      on all four; macos-arm64 has no machine here (CI's macos-15).
- [~] PL3. Tier 2: Windows ARM64, macOS x64, FreeBSD, RISC-V (L).
      Nov 22 audit: all four targets build and pass bin-target-check; 7
      riscv64 binaries ran under qemu matching `fid run` (Nov 21).
      Precise gap: the Windows ARM64, FreeBSD and macOS x64 binaries have
      never been EXECUTED (format checked only); tier2.yml has never been
      green (31 runs, 0 success).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      validated — `@cfg` knows freebsd and unix (test_cfg, test_cfg_unix,
      test_cfg_platforms pass), and tier2-targets-check.sh passes: every
      program builds for aarch64-windows, x86_64-macos, x86_64-freebsd and
      riscv64-linux and passes bin-target-check, and the 7 riscv64 binaries
      run under qemu-riscv64 as under `fid run`. Left: running the Windows
      ARM64, FreeBSD and macOS x64 binaries (only their file format was
      checked here; tier2.yml's jobs were not looked at).
      Nov 27 check (release/fid-v27.exe, a copy of the fid-dev of Nov 25; a
      smoke run, not the suite: hello, test_closure, test_hashmap,
      test_float, test_tasks, test_int_semantics through scripts/tier2.sh
      WITH_NATIVE=1): every program builds on all six lanes —
      c:aarch64-windows, c:x86_64-macos, c:x86_64-freebsd,
      c:riscv64-linux, native:riscv64-linux, native:x86_64-macos (the
      C build of test_tasks for x86_64-freebsd died once inside the
      parallel run, with no error text, and builds on its own; it passes
      scripts/bin-target-check.py); 35 built binaries checked, 0 not an
      executable of their target. No lane ran: this host has no QEMU, no
      WSL distribution, no ARM64 Windows and no Mac, and tier2.yml still
      has no green run. Left, unchanged: the whole suite on each lane, a
      green tier2.yml, and executing the Windows ARM64, FreeBSD, macOS x64
      and RISC-V binaries. Still partly.
- [~] PL4. WebAssembly with WASI (release F9) (L).
      Nov 22 audit: wasi_snapshot_preview1-only imports, _start export,
      task switching validated (task-switch-check.sh 3 passed); CI lane
      wired in suite-all.yml. Precise gaps: the full suite through
      wasm-test.sh (316/344; sample: test_fix_fnval_struct_ret fails),
      threads run to their end (preview 1 has none), lane 0 successes
      (4 failed, 27 cancelled).
      Done: `fidesc wasm` emits a runnable .wasm (80 KB on hello) via
      `src/wasm.rs`/`compiler/wasm.fd`. Left: it imports a custom Fides
      `env` host API (`p_print`, `p_str_concat`, `p_panic`, …), not
      `wasi_snapshot_preview1` — real WASI needs fd_write/proc_exit
      mapping and a `_start` export.
      Checked Nov 15: that "Left" is done in `fid`. Two paths: `fid
      ccompile --target wasm32-wasi` (C through zig cc, Nov 7) and `fid
      wasm` (compiler/wasm.fd rewritten Nov 15: imports only
      `wasi_snapshot_preview1`, exports `_start` and `memory`; the Linux
      runtime over WASI in stdlib/linux_runtime/wasi.fd; no C compiler).
      Both run under `node scripts/wasm-run.mjs`; `fid wasm`: 316 of 344
      suite tests match `fid run` (scripts/wasm-test.sh `ALL=1`), hello is
      37.7 KB. Float `%` and f32 <-> f64 casts fixed on both paths Nov 15
      (known-bugs 2g.13). Left: the other 28 tests (processes, Node's
      fd_readdir on Windows, bugs shared with the native backends), tasks
      that switch stacks (they run to their end), `fid wasm` in CI
      (scripts/ci/cross.yml runs the C path's wasm32-wasi before a release).
      Nov 18 (not yet run with a built compiler): `fid wasm` tasks switch
      stacks (compiler/wasm.fd "Tasks": the WASM stack is unwound and
      rewound, asyncify-style); processes are a clear panic `not available
      in WebAssembly: processes (...)`, and so on the C path (codegen_c.fd
      p_system, p_process_run, process_spawn, `system`); C functions
      without a WebAssembly version panic when called; bare-metal builtins
      do nothing. scripts/wasm-run.mjs lists directories itself on Windows
      (Node's fd_readdir there is ENOSYS); scripts/wasm-test.sh counts
      `not available in WebAssembly` and FFI the interpreter cannot run as
      SKIP and an invalid module as BUILD. CI's wasm32 lane
      (.github/workflows/suite-all.yml) runs scripts/wasm-test.sh,
      tests/wasm/task-switch-check.sh and tests/wasm/stackify-check.sh.
      Left: a full run of those; threads still run to their end when they
      start (WASI preview 1 has none).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      validated — task-switch-check.sh: 3 passed (test_wasm_task_switch as
      expected; test_wasm_process panics "not available in WebAssembly:
      processes (p_system)"; test_wasm_array_bounds); stackify-check gives
      the same output with 35 task-switch loops; wasm-test.sh skips C
      functions with no wasm version with a clear message. Left: the full
      suite through wasm-test.sh (a 40-test sample: 35 pass, and
      test_fix_fnval_struct_ret fails); threads; the CI lane not checked.
      Nov 27 (night): the whole suite through scripts/wasm-test.sh ALL=1
      with release/fid-v27.exe (the compiler of Nov 25): 1,315 programs, 4
      at a time, 04:07 to 06:17, beside a compiler build: `fid wasm: 1116
      passed, 35 failed, 25 did not build, 139 skipped`. Not a clean count:
      the run shared the machine with that build, and most of the skips
      (97) are programs whose interpreter reference did not finish in 300
      s under that load; the other skips are FFI and processes, which
      WebAssembly does not have. The 154 worth running again are listed in
      build/verify-nov27/wasm-rerun-files.txt: by the run's per-program
      files, the 146 whose WebAssembly output or exit code differs from
      their reference and 8 build failures besides the 19 the checker
      rejects on every backend. Named in the log: failures test_float_rem_exact,
      test_machine_float_mod, test_interp_f32_narrow,
      test_machine_tailcall_narrow, test_deref_minimal, test_alloc_oom_panic,
      test_alloc_thread_heaps, test_bg195_mutex_task_sleep, the FFI
      programs test_ffi, test_dynlib, test_dl_find, test_dlsym_typed_call
      (a skip elsewhere), and three in flight in another session (BG182,
      BG183, BG184); build failures test_asm_c, test_cfg_platforms,
      test_bg184_dyn_cast_inline and the checker's 20. test_bg224_xml_toml_
      depth_limit failed there and is fixed for WebAssembly since
      18255c75. Left: run that list on a quiet machine and sort it (the
      interpreter's own bugs, tests in flight, gaps of WebAssembly, gaps
      every backend has), then the gaps it names; threads; the CI lane.
      Nov 27 (night), the evening's three checks with release/fid-v27.exe:
      the default WebAssembly set 13 of 13, tests/wasm/task-switch-check.sh
      3 of 3, tests/wasm/stackify-check.sh 12 of 12.
- [~] PL5. Freestanding and embedded: Cortex-M, RISC-V boards, with no OS (release G)
      Nov 22 audit: Thumb-2 oracles green (enc-oracle-pl5.py 226 forms,
      op21 662 forms, 0 mismatches), test_thumb_core 23/23, thumb_check
      10 passed under qemu-arm. Precise gap: the no-OS images (vector
      table, UART, semihosting exit) have never been executed — no
      qemu-system-arm locally and bare-metal.yml has no thumb step.
      (L).
      Done: `--no-std` skips `core.fd` and still emits static ELFs —
      verified on `riscv64-linux` (43 KB) and `arm64-linux` (40 KB) with
      zero external tools; `compiler/embedded.fd` holds the bare-metal
      helpers. Left: a true no-OS target (flat binary, no ELF runtime),
      Cortex-M (needs a Thumb-2 encoder — arm64 emits A64 only).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      validated — Cortex-M code generation (compiler/nat_thumb.fd, Thumb-2):
      enc-oracle-pl5.py 226 forms and enc-oracle-op21.py 662 forms, 0
      mismatches; test_thumb_core 23/23; thumb_check.sh: 10 passed
      (thumbv7m-linux under qemu-arm: core, overflow panic, exit status;
      the thumbv7m-none qemu-user board; image shape for mps2-an385 and
      lm3s6965evb). Left: the no-OS images (vector table, UART, semihosting
      exit) were not run: no qemu-system-arm here.
      Nov 22: the no-OS images RUN — qemu-system-arm installed (WSL, apt),
      thumb_check.sh 11 passed 0 failed: the mps2-an385 board images boot
      under qemu-system-arm (-semihosting-config, UART on stdio) and print
      the same lines with the same exit statuses as `fid run` for both
      test_thumb_core and thumb_exit. lm3s6965evb: thumb_exit's image
      (312 KB) outgrew the board's 256 KB flash — a capacity fact the
      emit reports cleanly ("does not fit in the board's flash"), now a
      documented skip in thumb_check.sh; the whole check also runs under
      WSL from Windows (the MSYS path mangling of wsl.exe arguments broke
      the board runs from Git Bash — run it inside WSL instead).
      bare-metal.yml installs qemu-system-arm + qemu-user and runs
      thumb_check.sh as its own step. Left: RISC-V no-OS boards (no
      emitter for a riscv64 `none` target), and a green bare-metal.yml
      run with the new step.
      Nov 27 check (no QEMU on this host): enc-oracle-pl5.py 226 forms and
      enc-oracle-op21.py 662 forms, 0 mismatches (release/fid-v27.exe, a
      copy of the fid-dev of Nov 25); thumb_check.sh with its default
      release/fid.exe of Nov 23: 3 passed, 1 failed — the interpreter run
      of test_thumb_core and the shape of the two thumbv7m-none images of
      mps2-an385 (test_thumb_core, thumb_exit) pass, and the failure is
      "qemu-arm is not installed" (the no-OS images were checked, not run;
      their execution was last verified Nov 22, 11 passed). No riscv
      `none` target is in compiler/ at 7b32d1e9. Left, unchanged: the QEMU
      legs here, RISC-V no-OS boards, a green bare-metal.yml run. Still
      partly.
- [~] PL6. Android and iOS (XL).
      Nov 22 audit: NOT done, and the entry understates what exists —
      stdlib/jni.fd, objc.fd, android_ndk.fd (+lifecycle/biometrics/
      haptics) since 49fb2b9: bridge logic tested in the interpreter
      against fake VMs (test_std_jni, test_std_objc). Nothing links for
      real: no android/ios target in normalize_target, no .so/apk/ipa
      production, iOS blocked behind PL7's Mach-O-on-Mac gap.
      Done: the static arm64-linux ELF is Android-adjacent — direct
      syscalls, no libc dependency, so it should run under `adb shell`
      (unverified on a device). Left: device testing, Android NDK/ABI
      quirks, and iOS entirely (needs the Mach-O backend + Apple syscall
      numbers + code signing).
      Nov 27 check: unchanged, not done — no android or ios target string
      exists in compiler/ at 7b32d1e9; what exists is the bridge logic
      (stdlib/jni.fd, objc.fd, android_ndk.fd) with its interpreter tests
      (test_std_jni, test_std_objc, test_std_android_ndk). Nothing is
      linked for or run on a device. Still partly.
- [~] PL7. Native backends for ELF and Mach-O, sharing one encoder (L).
      Nov 22 audit: the one-encoder claim is real — nat_enc.fd (13,289
      lines) holds nat_elf (:2712), nat_pe (:3501) and nat_macho (:8133,
      PIE, dyld binds, ad-hoc signature) over the single nat_ir MIR;
      macos-native.yml is fully written. Precise gap: no Mach-O binary
      has ever run on a Mac — all 4 completed runs died in the self-hosted
      fixpoint (CB8/2g.79), the same blocker as PL2's macOS lane.
      Done: `build --target` emits valid static ELF64 executables for all
      three arches with zero external tools — x86-64-linux, arm64-linux, and
      riscv64-linux all produce correct ELF headers (machine 62/183/243,
      ET_EXEC), and the x86-64 ELF **runs natively under WSL** (prints
      `Hello, Fides!`). Fixed a VReg-shadowing bug that printed raw virtual
      registers (`str v6`, `sd v9`), non-canonical `fp`/`return` mnemonics,
      unsigned-only immediates on negative offsets (`add xN, x29, #-24` →
      `sub`; `[x29, #-N]` → LDUR/STUR), and >255-byte stack slots (via x9).
      Left: Mach-O backend, encoder sharing between ELF targets, and running
      the emitted binaries under qemu/native CI.
      Checked Nov 15: the old `build --target` path above is retired in
      practice (platforms.md, Tier 3); `fid emit --target` on the machine
      layer (compiler/nat_ir.fd, one MIR, one allocator, the encoders of
      compiler/nat_enc.fd) writes ELF for x86_64/aarch64/riscv64-linux
      (`nat_elf`, `nat_elf_debug`: symbols, DWARF lines, CFI), Mach-O for
      x86_64/aarch64-macos (`nat_macho`: PIE, dyld binds, an ad-hoc code
      signature, and since Nov 15 a symbol table) and PE for `--nat`
      (`nat_pe`, with COFF symbols since Nov 15), so the "Mach-O backend"
      and the shared encoder are done. The Linux binaries run under
      qemu-user/WSL (`NATIVE=1 scripts/cross-test.sh <target>`;
      scripts/ci/cross.yml before a release). Left: running the Mach-O
      output on a Mac (`.github/workflows/macos-native.yml` is written; no
      recorded run), and the suite on each commit (PL2).
      Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
      validated — the stage-0 rename (`guard` -> `hops` in ssa.fd and
      egraph.fd): stage0-names-check.sh (FROM=compiler/main.fd) PASS, 72
      files; fidesc dump-ast parses both with no parse error. The Nov 20
      macos-native.yml run passes stage 1 (dump-c and C compile on both
      macOS jobs) and stops at stage 2 (the CB8 memory blocker). Left: no
      Mach-O binary has run on a Mac yet; the suite on each commit (PL2).
      Nov 27 check (release/fid-v27.exe of Nov 25; clang 21 and the LLVM
      tools are on this host now, so the image readers run for real):
      scripts/image-check.sh over hello, test_closure, test_hashmap,
      test_float, test_tasks and test_uefi_hello, every writer (elf, pe,
      macho, obj, efi, coff) read by the readers installed here (only otool
      is missing): 211 checks passed, 15 failed — all one defect in the
      debug information, llvm-dwarfdump on the three Linux ELFs of five
      programs: "DIE has DW_AT_decl_file with an invalid file index 0".
      Index 0 is what ng_gen_function records for a function without a
      source file (nat_ir.fd: g_nat_line_file_ix = 0 when ir_fn_src_file is
      empty), written as decl_file for the ten generated ownership helpers
      (__own_dup_N, __own_drop_N, __p_mem_dup/drop, __p_elem_dup/drop); the
      Mach-O writer shares it (macho_dwarf_check.py on hello built with -g
      for aarch64-macos: llvm-dwarfdump --verify fails on 10). The Mach-O
      images are otherwise sound: macho_imports_check.py ok on
      test_machine_ldyn_targets (atoi, hypot, ldexp bound through
      libSystem), macho-check.py "well-formed Mach-O executable" for it and
      for hello -g (page hashes verified). No Mach-O binary has run on a
      Mac: macos-native.yml failed Nov 23, 24 and 25. Left: that decl_file
      (index 1, or no attribute, for a generated function), running the
      Mach-O output on a Mac, the suite on each commit (PL2). Still partly.

## Moved here on Dec 4 2026 from cons-roadmap.md

> These goals kept their IDs and their whole text; cons-roadmap.md keeps a `[>]` line for each.

### B. Test truth: conformance, platforms, oracles (CN11–CN20) (cons)

- [ ] CN13. Linux runs, not only builds (M).
      Today: status.md: "Linux targets were not run" for v0.8.7; real
      coverage is Windows x64 and Linux through C. The dev machine has no
      WSL distribution and no QEMU (AGENTS.md trap 28), so Linux runs are
      CI-only. `Cross` had no result on e1115799.
      Done when: `cross-test.sh` for x86_64-linux, aarch64-linux and
      riscv64-linux is green in CI on a release commit: every program's
      output and exit status equal `fid run`'s; the three counts are in
      this entry and in status.md's platform paragraph.
- [ ] CN14. macOS confirmed (M).
      Today: PL7 and F7: no Mach-O binary built by `fid` has ever run on a
      Mac; `macos-native.yml` has no completed green run; status.md:
      "nothing is confirmed on a Mac".
      Done when: on a macOS runner `fid emit` of hello and of the service
      benchmark builds and runs; CN4's script completes its `run`, C and
      native lanes there; PL7, F7 and MI16 close with the numbers.
      Related, not merged (Dec 4 2026 review of overlaps): XT11 (target-roadmap.md), the native self-host fixpoint on a Mac, a narrower goal than this one.
- [ ] CN15. Real hardware (M).
      Today: end-roadmap "Real hardware testing": a real ARM64 board, a
      real RISC-V board and real UEFI firmware are left; bare metal ran
      hosted, then under QEMU (`bare-metal.yml`, green Nov 22).
      Done when: one program built by `fid emit --target aarch64-linux`
      runs on a physical ARM64 board and one built by `emit --uefi` boots
      on real firmware or on OVMF; a serial log or a photo is under
      `docs/verification/`; this entry names the board.
      Alias (no ID) (end-roadmap.md, was [~]), merged here Dec 4 2026. Its entry, as it was:
        Real hardware testing (QEMU ARM64, QEMU RISC-V, real UEFI firmware)
        Nov 22: QEMU ARM64/RISC-V/x86-64 and OVMF UEFI all work (release F8/G1);
        real boards and real UEFI firmware need hardware CI runners (competitive PL3/PL5).
        — QEMU ARM64 and RISC-V done (release F8), x86-64 bare images under qemu-system-x86_64 (release G1). UEFI images (above) boot under OVMF in QEMU (`tests/uefi/run.sh`). Left: real boards (competitive PL3, PL5) and real UEFI firmware (not tried).
      Related, not merged (Dec 4 2026 review of overlaps): XT98 and XT100 (target-roadmap.md), boards of their own targets.

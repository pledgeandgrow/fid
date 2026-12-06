# NetBSD machine-layer design note (XT59–XT61)

> **Unverified implementation design, not platform documentation.** NetBSD is
> not a supported target. Current status and acceptance criteria belong to
> [target-roadmap.md](../roadmap/target-roadmap.md) entries XT59 (runtime and
> compiler integration), XT60 (threads) and XT61 (sockets and kqueue).

As of Dec 4, 2026, `stdlib/linux_runtime/netbsd.fd` was written but had not
been built or run. Nothing selected it: the compiler-side work in nat_ir.fd,
nat_obj.fd, main.fd and compiler.fd remained unwritten. This note records the
proposed implementation, modelled on FreeBSD (XT43–XT52). Line numbers are as
of Dec 4 and drift; function names are the stable reference. Constants and
kernel behaviour marked for checking must be verified against NetBSD 10 before
implementation or claims of support.

## 1. What netbsd.fd provides and expects

It is the FreeBSD layer's shape (`stdlib/linux_runtime/freebsd.fd`): the
Linux runtime (base, conc, math, sys) is unchanged; its `nat_syscall`
(Linux generic numbers and structures) goes to the layer, which makes
NetBSD system calls.

Provided (Fides functions the machine code calls):

| Function | Role | FreeBSD's |
|---|---|---|
| `pe_nbsd_syscall(n, a..f)` | target of `nat_syscall` | `pe_fbsd_syscall` |
| `pe_nbsd_on_signal(sig, info, uc)` | what `nat_sig_handler`'s code calls | `pe_fbsd_on_signal` |
| `pe_nb_clone(entry, arg, stack_top, ctid, tls)` | target of `nat_clone_thread` | `pe_fb_clone` |
| `pe_nb_thread_main(p)` | the thread trampoline's call; never returns | `pe_fb_thread_main` |

Expected (machine-code primitives nat_ir.fd must emit on NetBSD):

| Primitive | What it is |
|---|---|
| `nat_nbsd_sc(n, a, b, c, d, e, f, g) -> i64` | one NetBSD system call with up to SEVEN arguments; carry set -> `-errno` |
| `nat_nb_thread_tramp() -> i64` | the address of the thread trampoline (the new LWP's pc) |
| `nat_sig_restorer() -> i64` | on NetBSD: the address of the signal trampoline, version 2 (not 0 as on FreeBSD) |
| `nat_arch()`, `nat_os()` | as on FreeBSD: 3 on x86-64; `nat_os()` 0 (Linux-like) |

## 2. The system call convention

- amd64: `syscall`; number in rax; arguments rdi, rsi, rdx, r10, r8, r9;
  a seventh argument is read by the kernel from the user stack at
  `rsp + 8` (above the return-address slot; NetBSD amd64 syscall.c copies
  arguments past the sixth from `tf_rsp + 8`). Error: carry flag, errno
  in rax. Second result in rdx (fork, getpid, pipe).
- aarch64: `svc #0`; number in **x17** (libc's SYS.h: `mov x17, #SYS_x;
  svc #0`), not x8 as Linux and FreeBSD; arguments x0-x7. Error: carry
  (C flag), errno in x0 (`b.cs` to cerror). Second result in x1.
  To check in the VM: that the kernel reads x17 (not the svc immediate).

Only `mmap` needs the seventh argument (`mmap(addr, len, prot, flags, fd,
PAD, pos)`: NetBSD still has the PAD word, so `pos` is the seventh).
`lseek(fd, PAD, off, whence)` is four.

`nat_nbsd_sc` code:

- x86-64 (Fides calls: `n` rdi, `a` rsi, `b` rdx, `c` rcx, `d..g` at
  `[rsp+8]`, `[rsp+16]`, `[rsp+24]`, `[rsp+32]`, as `nat_fbsd_sc` reads
  them, nat_ir.fd `ng_gen_primitives_x64_fbsd` ~27836): as nat_fbsd_sc,
  plus the seventh: `mov rax, rdi; mov rdi, rsi; mov rsi, rdx; mov rdx,
  rcx; mov r10, [rsp+8]; mov r8, [rsp+16]; mov r9, [rsp+24]; mov r11,
  [rsp+32]; sub rsp, 16; mov [rsp+8], r11; syscall; lea rsp, [rsp+16]`
  (lea, not add: keep the carry), `jae ok; neg rax; ok: mov rdi, rax;
  ret` — as nat_fbsd_sc, which moves rax to rdi before `ret` (the
  result register of a Fides call on this layer).
- AArch64 (`n` x0, `a..g` x1-x7): `mov x17, x0; mov x0..x6, x1..x7;
  svc #0; b.lo ok; neg x0, x0; ok: ret` (nat_fbsd_sc ~34081, with x17
  in place of x8 and seven moves in place of six).

## 3. nat_ir.fd integration plan

1. `fn ng_nbsd(g) -> bool { return !g.win && !g.mac && g_nat_elf_os ==
   "netbsd"; }` beside `ng_fbsd` (~27784).
2. `ng_gen_primitives_x64` (~27767): `else if ng_nbsd(g) {
   ng_gen_primitives_x64_nbsd(g); }`.
3. `ng_gen_primitives_x64_nbsd`, from `ng_gen_primitives_x64_fbsd`
   (~27810) with these differences:
   - Entry: NetBSD's exec leaves rsp on argc, argv, envp, auxv (the
     Linux layout; NetBSD crt0 reads `(%rsp)`), so the Linux entry's
     `mov rax, rsp` (ng_gen_primitives_x64_linux), not FreeBSD's
     `mov rax, rdi`. Exit: rax = 1 (SYS_exit), as FreeBSD.
   - `nat_syscall` -> `ng_win_forward(g, "pe_nbsd_syscall", 3)`.
   - `nat_nbsd_sc` as in section 2.
   - `nat_clone_thread` -> `ng_win_forward(g, "pe_nb_clone", 1)` when
     `ng_has_fn(g, "pe_nb_clone")`, else -ENOSYS. `nat_nb_thread_tramp`:
     the trampoline's address. The kernel enters the trampoline with the
     ucontext's registers (pe_nb_clone sets them): rdi = the start block,
     rsp = stack_top - 8, fsbase = the TLS base. Trampoline body as
     FreeBSD's: `mov rsi, rdi; xor edi, edi; xor ebp, ebp; and rsp, -16;
     call pe_nb_thread_main; ud2`.
   - `nat_tls_get`: `fs:[-8]` as Linux and FreeBSD.
   - `nat_tls_set(v)`: when the thread has no fs base yet
     (`_lwp_getprivate()`, syscall 316, gives 0 after exec), set it with
     `_lwp_setprivate(v + 72)` (syscall 317: on amd64 it sets fsbase and
     the LWP's l_private together); else `fs:[-8] = v`. This replaces
     FreeBSD's `sysarch(AMD64_GET/SET_FSBASE)` (165, 128/129).
   - `nat_sig_handler`: the same glue as FreeBSD's (sig, info, uc ->
     `pe_nbsd_on_signal(env 0, sig, info, uc)`).
   - `nat_sig_restorer`: the signal trampoline, siginfo version 2 (what
     libc's `__sigtramp_siginfo_2` is). The kernel calls the handler with
     its return address set to it and the ucontext's address in r15:
     `mov rdi, r15; mov eax, 308 (SYS_setcontext); syscall; mov rdi, -1;
     mov eax, 1 (SYS_exit); syscall; ud2`. The primitive returns its
     address (`lea rdi, [tramp]; ret`). base.fd's `pe_sig_install` then
     passes it in `act + 16` with SA_RESTORER, and netbsd.fd hands it to
     `__sigaction_sigtramp(sig, nsa, osa, tramp, 2)`. NetBSD 10 has no
     kernel trampoline for native programs: without it a handler cannot
     be installed (EINVAL).
4. AArch64, in `ng_gen_primitives` (~33981):
   - Entry (~34021): FreeBSD takes the start block from x0; NetBSD: sp on
     argc as Linux (to check: if the kernel hands it in x0 instead, do as
     FreeBSD). Exit (~34041): `mov x17, #1` (SYS_exit in x17), not x8.
   - `nat_syscall` (~34077): `if ng_a64(g) && ng_nbsd(g)`:
     `ng_mac_forward(g, "pe_nbsd_syscall", 7, 3)`, then `nat_nbsd_sc`
     (section 2).
   - `nat_clone_thread` (~34491, FreeBSD's branch): `pe_nb_clone`
     (`ng_mac_forward(g, "pe_nb_clone", 5, 1)`) and the trampoline
     (`mov x1, x0; mov x0, #0; mov x29, #0; bl pe_nb_thread_main; brk`);
     the kernel enters it with x0 = the start block, sp = stack_top,
     tpidr_el0 = the TLS base.
   - `nat_tls_set` (~34588: `msr tpidr_el0, x0`): use
     `_lwp_setprivate(x0)` (x17 = 317) on NetBSD, so the kernel's
     l_private (what it restores on a context switch and gives new
     LWPs) agrees. To check: plain `msr` may be enough.
   - `nat_sig_restorer` (~34705, now 0 for every non-mac target): on
     NetBSD the trampoline `mov x0, x28; mov x17, #308; svc #0; mov x0,
     #-1; mov x17, #1; svc #0; brk` (the kernel's sendsig puts the
     ucontext's address in x28 and the trampoline in lr — to check).
5. `ng_sig_fn` (~8159): `if ng_nbsd(g) && ng_has_fn(g,
   "pe_nbsd_on_signal") { return "pe_nbsd_on_signal"; }`.
6. The merge check (~36129, FreeBSD's): a NetBSD image without
   `pe_nbsd_syscall` is an error "the NetBSD layer of the runtime
   (stdlib/linux_runtime/netbsd.fd) is not merged".
7. Anything else that tests `ng_fbsd` (grep `ng_fbsd`) for an
   OS-dependent choice: look at each; most (no cleartid, no restorer
   with FreeBSD's kernel trampoline) differ on NetBSD as written above.

## 4. The ELF image (nat_obj.fd `nat_elf_*`, image writer)

NetBSD's kernel runs a static ELF as a NetBSD program only when it has
NetBSD's identification note (exec_elf.c `netbsd_elf_signature` /
`netbsd_elf_note`); without it the exec fails (ENOEXEC) or another
emulation takes it. EI_OSABI stays 0 (System V): NetBSD's own toolchain
writes 0 (ELFOSABI_NETBSD 2 is not used).

The notes, in one PT_NOTE (the kernel reads every note of every
PT_NOTE), each 4-aligned:

```
.note.netbsd.ident  namesz 7  descsz 4  type 1 (NT_NETBSD_IDENT)
                    "NetBSD\0" + 1 byte of padding
                    desc: u32 __NetBSD_Version__ = 1000000000 (10.0;
                          MMmmrrpp00 — 900000000 for 9.0)
.note.netbsd.pax    namesz 4  descsz 4  type 3 (NT_NETBSD_PAX)
                    "PaX\0"
                    desc: u32 flags: PAX_MPROTECT 0x01, PAX_NOMPROTECT
                          0x02, PAX_GUARD 0x04, PAX_NOGUARD 0x08,
                          PAX_ASLR 0x10, PAX_NOASLR 0x20
```

In bytes (little-endian), the ident note is `07 00 00 00 04 00 00 00
01 00 00 00 4E 65 74 42 53 44 00 00 00 CA 9A 3B` (1000000000 =
0x3B9ACA00), 24 bytes; the PaX note `04 00 00 00 04 00 00 00 03 00 00
00 50 61 58 00` + the flags word, 20 bytes.

PaX MPROTECT is on by default on NetBSD (security.pax.mprotect.global=1
on amd64 and aarch64 since NetBSD 8, to be checked on 10): a mapping
cannot be both writable and executable. The machine layer's image is one
RWX PT_LOAD unless code and data are split (`dsplit > 0` in
`nat_elf_img`, nat_obj.fd ~548; FID_NAT_OFF=wxsplit makes one segment).
So: emit the PaX note with PAX_NOMPROTECT (0x02) when `dsplit <= 0` (as
OpenBSD gets PT_OPENBSD_WXNEEDED there, ~549-551), and it does no harm to
emit it always. Not needed: `.note.netbsd.march` (MIPS and 32-bit ARM
only) and `.note.netbsd.mcmodel` (SPARC64).

Changes in nat_obj.fd (~75-150, FreeBSD's lines in brackets):

- `nat_elf_osabi` [96]: nothing (NetBSD gets 0).
- `nat_elf_note_name` [104]: `"NetBSD"`.
- `nat_elf_note_section` [118]: `".note.netbsd.ident"`.
- `nat_elf_note` [~128-150]: for NetBSD append the PaX note after the
  ident note in the same Vec (the PT_NOTE's size is the Vec's length,
  `nat_elf_img` ~600, so it covers both). The ident note's word is
  `g_nat_elf_os_ver`.
- `nat_elf_img` (~530-615): nothing else; PIE: build NetBSD as a fixed
  ET_EXEC (the default static image) first; whether NetBSD's kernel runs
  a static ET_DYN with no PT_INTERP is to be checked before PIE.

## 5. main.fd (FreeBSD's lines)

- `normalize_target` (~933): accept `netbsd` as the first word
  (`netbsd-x86_64`).
- `cross_target_os` (~951-975): `if str_contains(target, "netbsd") {
  return "netbsd"; }`.
- `nat_elf_target_os` (~1182): add `"netbsd"`.
- A constant beside `XT_FREEBSD_VERSION` (~1228):
  `const XT_NETBSD_VERSION: i64 = 1000000000;`.
- `nat_elf_target_error` (~1233-1252): `if os == "netbsd" { return ""; }`
  (x86_64 and aarch64 only, as now).
- `cmd_build` (~9860-9887): `g_nat_elf_os_ver = XT_NETBSD_VERSION` for
  netbsd, and the `[build] Target: NetBSD (machine layer, the Linux
  runtime over its NetBSD layer)` line.
- ~9987: `g_native_rt_nbsd = nat_bos == "netbsd";` next to
  `g_native_rt_fbsd`.
- ~10007: `g_cfg_os = "netbsd"` (add to the freebsd/openbsd condition).
- The ELF lists at ~6810 (`gc_elf`) and ~7006, the unknown-target message
  (~6340), and the xt_goal text (~10371) where FreeBSD's is.

## 6. compiler.fd (FreeBSD's lines)

- `pub var g_native_rt_nbsd: bool = false;` beside `g_native_rt_fbsd`
  (~3868); reset with it (~4159, ~4175).
- The runtime merge (~5374): `if g_native_rt_nbsd {
  rt_files.push("netbsd.fd"); }`.
- @cfg (PL3, ~3898, ~3914, ~10244-10262): `netbsd` an OS name,
  `g_cfg_now_netbsd`, and `unix` true on it; host detection (~10338)
  optional (`/netbsd` is the kernel file on a NetBSD host).

## 7. What netbsd.fd does differently from freebsd.fd

- Futexes: no `_umtx_op`. NetBSD parks LWPs, not addresses:
  `___lwp_park60(CLOCK_MONOTONIC, 0, ts, 0, hint, 0)` (478) sleeps the
  calling LWP; `_lwp_unpark(lid, hint)` (321) wakes one, and an unpark
  before the park is remembered (the park returns EALREADY at once). The
  waiters of each word are in a table under a spinlock (`pe_nb_parks`,
  base.fd `pe_lock`): wait = check the word and enter the table under the
  lock, then park; wake = take up to n LWPs of the word out of the table,
  then unpark each. NetBSD 10's own `__futex` system call (Linux
  semantics) would be simpler; its number was not certain, so it is not
  used.
- Threads: `_lwp_create(ucontext, 0, &lid)` (309). The ucontext comes
  from `getcontext` (307) — the kernel checks the segment selectors,
  flags and SPSR it carries — with pc, sp, the first argument, the frame
  pointer and the thread pointer (`_UC_TLSBASE`) replaced; `uc_flags =
  _UC_CPU | _UC_TLSBASE`. The LWP is not detached: NetBSD has no
  cleartid, so the joiner's munmap of the thread's stack first does
  `_lwp_wait(lid)` (312), which returns once the LWP has left for good —
  the role thr_exit's state word has on FreeBSD (freebsd.fd
  `pe_fb_munmap`). The lid word is recorded by the stack's base before
  `_lwp_create`.
- fork: the child gets the parent's pid in rax/x0 (rdx/x1 = 1, which
  `nat_nbsd_sc` does not return), so the child is told by `result ==
  getpid() before the fork`.
- Signals: `__sigaction_sigtramp` (340) with the trampoline, version 2;
  `struct sigaction` is { handler, sigset_t (16 bytes), int flags };
  siginfo has si_code at 4 (before si_errno), si_addr at 16.
- getrandom: `kern.arandom` (sysctl {1, 81}), 256 bytes a call.
  sysinfo: `hw.physmem64`, `vm.uvmexp2`, CLOCK_MONOTONIC.
  sched_getaffinity: `hw.ncpuonline` bits.
- AF_INET6 is 24 (FreeBSD 28); MSG_NOSIGNAL 0x400; accept4 is
  `paccept(fd, sa, len, NULL, flags)`; EVFILT_READ/WRITE are 0/1 and
  struct kevent is 40 bytes with u32 filter and flags.
- `stat`: mode at 8, ino at 16, nlink at 24 (FreeBSD: ino 8, nlink 16,
  mode 24). dirent: the name at 13 (FreeBSD 24), so a Linux record can be
  longer than the NetBSD one: getdents reads two thirds of the buffer.

## 8. Numbers to check against the NetBSD 10 sources before the first run

Marked `(?)` in netbsd.fd. From sys/kern/syscalls.master: sched_yield
350; pipe2 453, paccept 456, renameat 458, mkdirat 461, fstatat 466,
openat 468, unlinkat 471 (the *at block of NetBSD 6/7); ___lwp_park60
478; __kevent50 435 and whether NetBSD 10 moved struct kevent to a new
number with `ext[4]` (then use that number and its larger struct). Also
the ones believed sure (each worth one look): 197 mmap with PAD, 199
lseek with PAD, 202 __sysctl, 281 __sigaltstack14, 293 __sigprocmask14,
307 getcontext, 308 setcontext, 309-321 _lwp_*, 340
__sigaction_sigtramp, 344 kqueue, 390 __getdents30, 394 __socket30, 425
__setitimer50, 427 __clock_gettime50, 430 __nanosleep50, 437 __pollts50,
440 __fstat50, 449 __wait450.

Headers: `_UC_TLSBASE` 0x00080000 (amd64 and aarch64 mcontext.h); the
aarch64 ucontext layout (uc_mcontext at 64, __gregs[35] with SP 31, PC
32, SPSR 33, TPIDR 34); amd64 (uc_mcontext at 56, __gregs[26]: RDI 0,
RBP 12, RIP 21, RSP 24; _mc_tlsbase at 264); MADV_FREE 6; F_DUPFD_CLOEXEC
12; O_DIRECTORY 0x200000, O_CLOEXEC 0x400000, O_DSYNC 0x10000, O_DIRECT
0x80000; SO_SNDTIMEO 0x100b, SO_RCVTIMEO 0x100c; HW_NCPUONLINE 16;
VM_UVMEXP2 5 and `free` at 32 in struct uvmexp_sysctl; WCONTINUED 0x10;
CLOCK_MONOTONIC 3, CLOCK_THREAD_CPUTIME_ID 0x20000000,
CLOCK_PROCESS_CPUTIME_ID 0x40000000; errno 85-98 (EILSEQ 85 ..
ENOTRECOVERABLE 98).

Behaviour: the aarch64 number register (x17); the aarch64 entry
(argc at sp); the signal trampolines' registers (r15 on amd64, x28 on
aarch64); whether `_lwp_create` copies the lid out before the LWP runs
(netbsd.fd waits for it either way); PaX MPROTECT's default.

## 9. Validation (once sections 3-6 exist)

```
fid emit tests/bootstrap/hello.fd --target x86_64-netbsd -o hello
readelf -n hello            # NetBSD ident note (and PaX) present
readelf -lh hello           # PT_NOTE inside the first PT_LOAD
```

Then in a NetBSD 10 VM (qemu, as `.github/workflows/freebsd-vm.yml` does
FreeBSD): hello, a file test (tests/bootstrap/test_file_*), a spawn test
(test_native_spawn_many: threads, the park table, the stack munmap after
_lwp_wait), a signal test (a crash report: the trampoline), the
profiler (`run --profile`: SIGPROF and the ucontext offsets), a socket
test (XT61) and `fid run` of the suite sample freebsd-vm.yml uses.

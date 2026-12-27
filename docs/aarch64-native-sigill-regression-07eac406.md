# BG517 (proposed) — AArch64/RISC-V native backend emits illegal instructions (SIGILL); regression from 07eac406

- **Status:** root-caused; fix under verification (revert of the shift/mul-fusion encoders to hardcoded opcodes).
- **Severity:** High — blocks the tier-1 Linux-native AArch64/RISC-V lanes (PL2, CN4; target-roadmap). The C lane (`ccompile`) is unaffected and remains the healthy path.
- **Introduced by:** `07eac406` "Add target backends platform runtimes and CI lanes" (Dec 24 2026 19:46), in the Dec-24 19:45–19:46 batch.
- **Confirmed at:** `9276cc31` (HEAD, Dec 26). **Last good:** `3e26104b` (Dec 24 17:14).
- **Found:** Dec 27 2026, VPS validation (Ubuntu 24.04 x86_64, `release/fid` built from `9276cc31+changes` via the 3-stage bootstrap).

## Symptom

`fid emit --target aarch64-linux` (and `riscv64-linux`) builds a valid-looking static ELF, but running it dies with **SIGILL (signal 4)** during runtime startup (`pe_rt_init` → `pe_chunk_add`), *before `main`*. Every AArch64/RISC-V native program crashes.

Suite evidence (full `suite-all.sh`, release compiler, Linux x86-64 host):

| lane | passed | failed |
|------|--------|--------|
| c:aarch64-linux (C backend) | 1648 | 33 |
| c:riscv64-linux (C backend) | 1648 | 33 |
| **native:aarch64-linux** | 527 | **1117** |
| **native:riscv64-linux** | 504 | **1140** |
| native:x86_64-linux | 1405 | 240 (separate async/thread + SIGFPE issues) |

1114 of the 1149 native-aarch64 failures are `rc 132` (SIGILL) — systematic, including the trivial `ret42`.

## Reproduction

```sh
release/fid emit --target aarch64-linux tests/bootstrap/ret42.fd -o r
qemu-aarch64 r ; echo $?      # got 132 (SIGILL); expected 42
```

The faulting word is `0x0000FD4A` (objdump: `udf #64842`) at the shift site inside `pe_chunk_add`. It decomposes as `(63<<10)|(10<<5)|10` — an AArch64 SBFM/UBFM shift-bitfield instruction (imms=63, Rn=Rd=x10) **with its base opcode (top 16 bits) zeroed**. `main` itself is encoded correctly (`mov x0,#0x2a; ret`).

## Root cause

`07eac406` refactored the AArch64 shift/bitfield and mul-fuse encoders in `compiler/nat_enc.fd`
(`a64_shift_imm`, `a64_asr63`, the SBFM/UBFM helpers, MADD/MSUB) from **hardcoded opcode literals**
to **named constants** moved into the new dependency-free module `compiler/enc_forms.fd`:

```
a64_shift_imm / a64_asr63 / SBFM·UBFM helpers / MADD·MSUB:
-  NatEnc_word(e, 0xD3400000 | ...)     # 3e26104b (GOOD)
+  NatEnc_word(e, EFW_A64_UBFM | ...)   # 07eac406 (BAD); constants live in enc_forms.fd
```

`enc_forms.fd` defines them correctly (`EFW_A64_SBFM = 0x93400000`, `EFW_A64_UBFM = 0xD3400000`,
`EFW_A64_MADD = 0x9B000000`) and `nat_enc.fd` imports the module (`use compiler::enc_forms;`, line 33).
Yet the **built compiler emits the shift with the base opcode zeroed** — the named constants resolve to
0 for these encoders at build time, while other A64 encoders (ADD/LDR/MOV/BL, used by the startup code)
are unaffected. The zeroed word decodes as `udf` → SIGILL.

Most plausible mechanism: the bootstrap's pinned stage-0 (built Dec 10, *before* `enc_forms.fd` existed)
does not inline the new module's `pub const` words during `dump-c`, baking 0 into every stage. (The exact
stage is the one link still to confirm; the culprit change and symptom are established.)

## Bisect evidence

| commit | date | `ret42` aarch64 | buildable | verdict |
|--------|------|------------------|-----------|---------|
| `3e26104b` | Dec 24 17:14 | **exit 42** | yes | **GOOD** |
| `efc3ae02`→`07eac406` batch | Dec 24 19:45 | — | **no** | transiently broken |
| `9276cc31` (HEAD) | Dec 26 | **SIGILL** | yes | **BAD** |

The Dec-24 19:45–19:46 batch (4 commits in ~1 minute) is *transiently inconsistent*: each imports
`compiler::diagnostic` in `typechecker.fd`, but `compiler/diagnostic.fd` does not exist in those trees
(added later) — so none can be built or bisected individually. `07eac406` is the commit that added
`enc_forms.fd` and rewrote the A64 backend (`nat_ir +1724`, `nat_enc 475`, `base.fd +458`).

## Fix direction

- **Quick (verifying):** revert `a64_shift_imm`, `a64_asr63`, the SBFM/UBFM helpers and MADD/MSUB to
  the hardcoded opcodes (semantically identical; bypasses the broken constant resolution). Verify with
  `ret42` → 42 under `qemu-aarch64`.
- **Proper:** fix `enc_forms.fd` constant resolution through the bootstrap (`dump-c` inlining the new
  module's `pub const` words), or re-pin stage-0 to a compiler that knows `enc_forms`.

## Related but separate — triaged Dec 27, a DIFFERENT bug (`isel`)

The CN20 `emit-x86_64-linux` SIGFPE/overflow repros (round 1, 14/25) and the native x86_64
async/thread suite failures (240) are **not** this AArch64 encoder bug. Switch-bisection on repro
`20261228.fd` and on `test_async.fd` pins both to **`isel`** — the instruction-selection table
(`ng_isel_on`, `compiler/nat_ir.fd`):

| switch | repro `20261228.fd` | `test_async.fd` |
|--------|--------------------|------------------|
| default (`emit --target x86_64-linux`) | SIGFPE (rc 1) | SIGFPE (rc 1) |
| `FID_IROPT_OFF=promote/ssa/gvn/licm` | SIGFPE | — |
| `FID_NAT_OFF=divmagic/unchecked/peep/shi/addshl` | SIGFPE | — |
| **`FID_NAT_OFF=isel`** | **rc 0, `98496`** | **rc 0, `result = 42 / task1 = 100`** |

So the "async/thread" label was a misdiagnosis — those are `isel` arithmetic miscompiles (SIGFPE)
that happen to occur in async tests. The x86_64 isel table mis-selects an operation (division/
remainder is the likely candidate given SIGFPE); the hand-written selection (`isel` off) is correct.
Whether `isel` broke in the same `07eac406` `nat_ir` rewrite or another commit needs its own bisect.
It deserves its own BG entry; workaround today is `FID_NAT_OFF=isel`.
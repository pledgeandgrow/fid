# BG517 (proposed) — AArch64/RISC-V native backend emits illegal instructions (SIGILL); regression from 07eac406

- **Status:** root-caused; resolved on `main` by `c92311ec` ("Fix literal operator tree type propagation"). The symptom only reproduces on `/root/fid` = `9276cc31` + uncommitted FC26 `compiler/lower.fd` edits (other session's dirty tree); clean `9276cc31` and `main` (`64b2e530`) are unaffected.
- **Severity:** High — blocked the tier-1 Linux-native AArch64/RISC-V lanes (PL2, CN4; target-roadmap). The C lane (`ccompile`) is unaffected and remains the healthy path.
- **Introduced by:** not a compiler commit — the FC26 `compiler/lower.fd` changes (other session's uncommitted edits, not on `main`) narrow literal/const expression trees to i8/i16 where i64 is required.
- **Confirmed at:** `/root/fid` = `9276cc31` + FC26 `lower.fd` dirty edits. **Not present at:** clean `9276cc31` (`/root/fid-clean`) or `main` (`64b2e530`, includes `c92311ec`).
- **Found:** Dec 27 2026, VPS validation (Ubuntu 24.04 x86_64).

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

The symptom is **not** an `enc_forms` / `nat_enc` bug. On clean `9276cc31` (and on `main`)
the AArch64 shift/bitfield encoders emit correct opcodes and `ret42` exits 42 under `qemu-aarch64`.

The bug reproduces only on `/root/fid` = `9276cc31` + uncommitted FC26 `compiler/lower.fd`
edits (other session's dirty tree). Those changes narrow literal/const expression trees to i8/i16
where i64 is required (the typechecker-side fix is `c92311ec`, "Fix literal operator tree type
propagation", already on `main`). For the BG517 expression

```
pub const BASE: i64 = 0x93400000;
... BASE | (63 << 16) ...
```

the dirty lower types `BASE | (63 << 16)` as `BinOp ; i8` (clean emits `i64`). The C backend then
truncates the shift result to 8 bits, so `63 << 16` becomes 0 and the AArch64 SBFM/UBFM base opcode
(`0x93400000` / `0xD3400000`) is emitted as `0x00000000 | ...` — i.e. the top 16 bits are zeroed.
The zeroed word decodes as `udf` (#64842, `0x0000FD4A` at the `pe_chunk_add` shift site) → SIGILL
during runtime startup, before `main`. `main` itself (`mov x0,#0x2a; ret`) is encoded correctly.

`Lowerer_checked_ident_type` also lacks a module-const lookup, but this gap is latent here because
the typechecker already records the const's declared type via `typed_expr_note`, so
`Lowerer_checked_expr_type` resolves `BASE` to i64 through the checked-expression map.

## Bisect evidence

| tree | `ret42` aarch64 | `BASE \| (63 << 16)` IR type | verdict |
|------|------------------|------------------------------|---------|
| clean `9276cc31` (`/root/fid-clean`, no workaround) | **exit 42** | `i64` | **GOOD** |
| `9276cc31` + FC26 `lower.fd` (`/root/fid`, dirty) | **SIGILL** | `i8` | **BAD** |
| `main` `64b2e530` (incl. `c92311ec`, + other-session dirty `lower.fd`) | **exit 42** | `i64` | **GOOD** |

The Dec-24 19:45–19:46 batch (4 commits in ~1 minute, including `07eac406`) is *transiently
inconsistent*: each imports `compiler::diagnostic` in `typechecker.fd`, but `compiler/diagnostic.fd`
does not exist in those trees (added later) — so none can be built or bisected individually. `07eac406`
added `enc_forms.fd` and rewrote the A64 backend, but on clean `9276cc31` the encoders resolve their
constants correctly and no SIGILL occurs. The `enc_forms` refactor is coincidental, not causal.

## Fix direction

The proper fix is `c92311ec` "Fix literal operator tree type propagation" (typechecker.fd, already on
`main`): literal-only operator trees propagate i64 instead of each leaf picking its narrowest type,
so `63 << 16` and `BASE | (63 << 16)` stay i64 and the AArch64 base opcode is never zeroed.

- **Committed workaround:** `e38a15d7` hardcodes the AArch64 shift/mul-fuse opcode literals in
  `compiler/nat_enc.fd`. It masks the symptom but is unnecessary on clean `9276cc31` or `main`.
  Verified: `ret42` aarch64 exits 42 with and without the workaround on clean trees.
- **Still open (other session's tree):** `Lowerer_checked_ident_type` in `compiler/lower.fd` does not
  look up module-level consts (`BASE`). Latent today because `typed_expr_type` supplies the const's
  declared type from typechecking; should be added as defense-in-depth. Do not commit the other
  session's uncommitted `lower.fd` edits.

Verified on clean `9276cc31` (`/root/fid-clean`, no workaround): `ret42` aarch64 → 42 under
`qemu-aarch64`; `enc` (`BASE | (63 << 16)`) emits `i64`; `dump-ir` shows no i8/i16 BinOp in `main`.

## Related but separate — BG518 (x86_64 SIGFPE), same root cause

The CN20 `emit-x86_64-linux` SIGFPE repros and the native x86_64 async/thread suite failures share
the same root cause as BG517: the FC26 `compiler/lower.fd` dirty edits narrow literal/const trees to
i8/i16. Switch-bisection pinned both repros to `FID_NAT_OFF=isel` (rc 0), but that is a *mask*, not
the root cause — on clean `9276cc31` the same repros pass with `isel` **on** (default). The x86_64
isel table itself is not buggy on clean HEAD; the narrow-typed IR from the dirty lower triggers a
divide error only through the isel emission path.

`FID_NAT_OFF=isel` remains a valid workaround on the dirty tree, but the proper fix is `c92311ec`
(i64 propagation for literal trees), already on `main`. See `docs/isel-x86_64-native-sigfpe.md`.
# BG518 (proposed) — x86_64 native backend SIGFPE miscompile: same root cause as BG517 (dirty FC26 `lower.fd`), not an `isel` table bug

- **Status:** root-caused; resolved on `main` by `c92311ec` ("Fix literal operator tree type propagation"). The symptom only reproduces on `/root/fid` = `9276cc31` + uncommitted FC26 `compiler/lower.fd` edits (other session's dirty tree); clean `9276cc31` and `main` (`64b2e530`) are unaffected even with `isel` on (default).
- **Severity:** High — blocked the tier-1 Linux-native x86_64 lane. 240 native x86_64 suite failures + the CN20 fuzz finding.
- **NOT from `07eac406` or `isel`:** `ng_isel_on` dates to `49fb2b984` "1.0 release preparation" (Nov 19 2026), and `07eac406` made **zero** `isel` changes in `nat_ir.fd`. The x86_64 isel table is correct on clean HEAD; the dirty lower's narrow-typed IR triggers a divide error only through the isel emission path.
- **Found:** Dec 27 2026, VPS validation (CN20 fuzz round 1 + the native x86_64 suite lane).

## Symptom

`fid emit --target x86_64-linux` builds programs that die with **SIGFPE** (signal 8, divide error) where the interpreter succeeds. CN20 fuzz round 1: 14/25 programs disagreed. The `native:x86_64-linux` suite lane: 240 failures — including `test_async*`, `real_threads`, `test_alloc_thread_heaps`, which had been read as "async/thread" problems. They are not: they are arithmetic miscompiles (SIGFPE) that happen to occur inside async tests.

## Reproduction

```sh
release/fid emit --target x86_64-linux repro.fd -o r && ./r   # SIGFPE on dirty tree; interpreter prints the right answer
```

Repros kept at `build/fuzz/cn20-release-20261227/round-000001/nightly/20261228.fd` (fuzz), `tests/bootstrap/test_async.fd` (interpreter `result = 42 / task1 = 100`, rc 0; default native SIGFPE only on the dirty tree), and the reduced 29-line repro at `/tmp/repro-min.fd`.

## Root cause

The symptom is **not** an `isel` table bug. On clean `9276cc31` (and on `main`) the same repros pass with `isel` **on** (default) — `repro142` → `98496` rc 0, `test_async` → `OK` rc 0, reduced repro → rc 0.

The bug reproduces only on `/root/fid` = `9276cc31` + uncommitted FC26 `compiler/lower.fd` edits. Those changes narrow literal/const expression trees to i8/i16 where i64 is required (fixed on `main` by `c92311ec`). The narrow-typed IR produces an x86_64 divide whose result/operand is truncated or mis-sized through the isel emission path, raising SIGFPE (divide error). Turning `isel` off (`FID_NAT_OFF=isel`) uses the hand-written selection, which handles the narrow types correctly, so the crash disappears — but that masks the symptom rather than fixing the cause.

A reduced 29-line repro confirms the pattern: on the dirty tree it SIGFPEs with `isel` on and runs clean with `isel` off; on clean `9276cc31` it runs clean either way.

## Workaround

`FID_NAT_OFF=isel` — disables the table, uses the hand-written selection. Correct output on the dirty tree; the cost is whatever the hand-written selection gives up (speed). Unnecessary on clean `9276cc31` or `main`.

## Fix direction

The proper fix is `c92311ec` "Fix literal operator tree type propagation" (typechecker.fd, already on `main`): literal-only operator trees propagate i64, so the narrow-typed IR that triggers the x86_64 divide error is never produced. No `nat_ir.fd` / isel-table change is needed on clean HEAD.

## Relation to BG517

BG517 (AArch64/RISC-V SIGILL) and BG518 (x86_64 SIGFPE) share the **same root cause**: the FC26 `compiler/lower.fd` dirty edits narrow literal/const trees to i8/i16. BG517 manifests as a zeroed AArch64 base opcode (`BASE | (63 << 16)` typed i8 → C truncates → `udf` → SIGILL); BG518 manifests as an x86_64 divide error through the isel path. Both are fixed by `c92311ec` and are absent on clean `9276cc31` and `main`. The C backend (`ccompile`) is unaffected by both.
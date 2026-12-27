# BG518 (proposed) — x86_64 native backend SIGFPE miscompile: instruction-selection table (`isel`)

- **Status:** narrowed to `isel`; workaround `FID_NAT_OFF=isel`; root cause (the exact bad table row / operation) not yet pinned.
- **Severity:** High — blocks the tier-1 Linux-native x86_64 lane. 240 native x86_64 suite failures + the CN20 fuzz finding.
- **NOT from `07eac406`:** `ng_isel_on` (the isel switch) dates to `49fb2b984` "1.0 release preparation" (Nov 19 2026), and `07eac406` (Dec 24) made **zero** `isel` changes in `nat_ir.fd`. This is a separate, older, narrower bug than the AArch64 `enc_forms` SIGILL (BG517).
- **Found:** Dec 27 2026, VPS validation (CN20 fuzz round 1 + the native x86_64 suite lane).

## Symptom

`fid emit --target x86_64-linux` builds programs that die with **SIGFPE** (signal 8, divide error) or panic on integer overflow where the interpreter succeeds. CN20 fuzz round 1: 14/25 programs disagreed. The `native:x86_64-linux` suite lane: 240 failures — including `test_async*`, `real_threads`, `test_alloc_thread_heaps`, which had been read as "async/thread" problems. They are not: they are `isel` arithmetic miscompiles (SIGFPE) that happen to occur inside async tests.

## Reproduction

```sh
release/fid emit --target x86_64-linux repro.fd -o r && ./r   # SIGFPE; interpreter prints the right answer
```

Repros kept at `build/fuzz/cn20-release-20261227/round-000001/nightly/20261228.fd` (fuzz) and `tests/bootstrap/test_async.fd` (interpreter `result = 42 / task1 = 100`, rc 0; default native SIGFPE).

## Root cause (narrowed to one switch)

The instruction-selection table — `isel` (`ng_isel_on`, `compiler/nat_ir.fd`; "rows by target and operation in cost order") — mis-selects an operation. Switch-bisection on both repros:

| switch | `20261228.fd` | `test_async.fd` |
|--------|----------------|------------------|
| default (`emit --target x86_64-linux`) | SIGFPE (rc 1) | SIGFPE (rc 1) |
| `FID_IROPT_OFF=promote / ssa / gvn / licm` | SIGFPE | — |
| `FID_NAT_OFF=divmagic / unchecked / peep / shi / addshl` | SIGFPE | — |
| **`FID_NAT_OFF=isel`** | **rc 0 → `98496`** | **rc 0 → `result = 42 / task1 = 100`** |

Turning `isel` off (hand-written selection) makes both correct. SIGFPE (divide error) points at the isel table mis-selecting **division / remainder** for x86_64 — or an op whose wrong selection yields a division by zero. The hand-written selection is correct, so the table row (or its cost ordering) is at fault.

## Workaround

`FID_NAT_OFF=isel` — disables the table, uses the hand-written selection. Correct output; the cost is whatever the hand-written selection gives up (speed).

## Fix direction

Find the bad x86_64 `isel` table row for division/remainder (the SIGFPE candidate) in `compiler/nat_ir.fd` (`ng_isel_on` / the selection table), or the rule that selects it. Then bisect the isel-table history to find the introducing commit: `isel` has existed since Nov 19, and there is no recorded green native-x86_64 suite run, so this may be a long-standing narrow bug (only specific ops/programs hit it) rather than a recent regression.

## Relation to BG517

BG517 (AArch64/RISC-V SIGILL, `enc_forms` shift constants → 0) is a **different** bug: different backend (AArch64 vs x86_64), different mechanism (constant resolution vs instruction selection), different signal (SIGILL vs SIGFPE). Both surfaced from the Dec-24 native-backend work, but BG518 (`isel`) predates `07eac406` and is not caused by it. The C backend (`ccompile`) is unaffected by both.
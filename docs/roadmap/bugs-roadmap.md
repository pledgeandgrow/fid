# Bugs roadmap

> Finished goals (504) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/bugs-roadmap.md](done/bugs-roadmap.md). The open and partly done ones moved too (below).

> Closed Dec 4 2026: no goals are added here. Its open and partly done goals
> moved, with their IDs and whole text, to their subject files; each `[>]` line
> says where. See [roadmap.md](roadmap.md).

A list of defects in the self-hosted compiler (`compiler/*.fd`), found by
reading the code on Nov 22 2026: ten review passes over the 56 modules that
`compiler/main.fd` reaches (the 24 modules nothing reaches were left out).
Each entry names the place, what is wrong, and an input that triggers it.

How far to trust it:
- **Not run.** Every entry comes from reading the source; none was
  confirmed by building or running a program, except where an entry says so.
  "Confidence" says how sure the reviewer was.
- **New only.** Entries already in `docs/reference/known-bugs.md` (§2g) or
  in `docs/archive/file-analysis/` were left out, and so were the bugs fixed in the
  working tree on Nov 22 (strict string headers, M10 in the stdlib, the
  generic-struct Vec push, the nat `@constant_time` and DLL fixes).
- **Line numbers** are those of Nov 22 evening; `lower.fd` was being edited
  during the review, so its function names are the reliable reference.

Severity: **critical** = silent wrong code or a safety guarantee broken;
**high** = a crash or wrong result on a plausible program, or a check that
accepts an unsafe program; **medium** = narrower conditions; **low** =
latent (no current caller) or minor.

Counts at the review: 17 critical, 38 high, 34 medium, 17 low (106 open
entries), plus one found and fixed during the review (BG100).

Status Nov 24 (after the Nov 22-24 fix batches, built and run on run, C,
emit, nat and the tooling checks): 127 entries, 127 done `[x]`, 0 open.
The Nov 24 batch closed the last of the review list: BG85, BG108 (in
ssa.fd `ssa_materialize`), BG115, BG116 (already consistent), BG121,
BG123, and BG126 (fixed-array returns routed through sret) — and the
last three partly-done marks: BG40's remaining `p_vec_clone` and
`p_vec_zeroize` element-code gaps, BG45 and BG46.

Nov 24 review: 114 new entries, BG128-BG241 (22 critical, 51 high, 29
medium, 12 low); see "Found by the Nov 24 whole-repo review" below.
Status Nov 25 (the Nov 24 and Nov 25 fixes, run with the Nov 25 fid on
run, C, emit, and --nat / `fid wasm` where an entry names them): 71 done
`[x]`, 8 partly done `[~]` (BG159, BG165, BG166, BG182, BG183, BG185,
BG204, BG227), 35 open. BG242-BG246, found Nov 25, are open.
Status Nov 27 (checkbox count at be36317, the v0.8.5-unstable commit):
BG128-BG241: 80 done `[x]`, 3 partly done `[~]` (BG183, BG204, BG227), 31
open; BG242-BG246 open. The whole file: 207 `[x]`, 3 `[~]`, 36 `[ ]`.
Status Nov 27 (night run, 10:15): BG128-BG241: 97 done `[x]`, 3
partly `[~]` (BG183, BG204, BG227), 14 open; BG242 done, BG243-BG246
open; BG247 done; BG248-BG257: BG253, BG254, BG255 and BG257 done, 6
open. The whole file: 230 `[x]`, 3 `[~]`, 24 `[ ]`.
Nov 27 review: 109 new entries, BG258-BG366 (3 critical, 25 high, 46
medium, 35 low), all open; see "Found by the Nov 27 whole-repo review"
below.
Checkbox count over the whole file, Nov 27 evening: **230 `[x]`, 27
`[~]`, 232 `[ ]`** (the [~] count grew as entries were split during
triage; BG489 was added after the count).
Nov 27 second run: 122 new entries, BG367-BG488 (4 critical, 41 high,
51 medium, 26 low), all open; see "Found by the Nov 27 whole-repo
review, second run" below.
Status Nov 27 (night): every open entry has a fix written; the whole file
is 321 done `[x]`, 169 partly `[~]`, 0 open. Of BG258-BG490, 89 are `[x]`: the
fixed code is stdlib, a runtime, a script or a tool, and its test passes
when run with the fid of Nov 27 01:25. 142 are `[~]`: the fix and its test
are written, but the fix is compiler code (or has a C-runtime half), so it
waits for a rebuilt compiler. `fid check compiler/main.fd` with the old fid
finds no errors in the tree with all of them. Each entry's note names the
files, the test and what to watch. BG489 is BG393 filed again.
Status Nov 28 (verified): a compiler built from that tree, in three stages
from the Nov 27 01:25 fid (so its own C runtime is new too), passes all
302 bug tests of BG258-BG490 on run, ccompile, emit and --nat, plus the new
tool and LSP checks. It also passes `check compiler/main.fd` with no errors,
conformance on run (1,618 of 1,618; 8 failed only under memory pressure and
pass rerun alone) and the leak gate (11 of 11). The whole file is 453 done
`[x]`, 37 partly `[~]`, 0 open. The 37 partly done are another session's
BG183-BG256 batch (27) and ten of these: BG369, BG384 and BG431 (partial
fixes), BG323 and BG366 (the installer), BG359 (stage-0 pin), BG485
(release.yml), BG435 (a race), BG438 (a failure path) and BG475 (a 512 MiB
input), each with what is left. Not run: the whole bootstrap suite on the
new compiler, and the Linux targets.
Status Nov 29: the BG183-BG256 batch and BG491-BG494 were verified with
compilers built from the tree (build/cn-surface/fid-cn2/3/4.exe, `fid
emit` builds), each test run on run, emit, --nat and ccompile where it
names them, the leak tests under `run --leaks`; four needed one more fix
the tests showed (BG244, BG252, BG493: compiler; BG244: its check script).
The whole file is 482 done `[x]`, 13 partly `[~]`, 0 open, of 495. The 13:
BG205 (a Linux C build), BG229 (a txn still costs about 0.8 s next to a
large heap under `fid run`), BG243 (the inline sites of nat_ir and the PDB),
and the ten above (BG323, BG359, BG366, BG369, BG384, BG431, BG435, BG438,
BG475, BG485).
Status Dec 1: the three Windows lanes of the suite (scripts/suite-all.sh:
C, emit, --nat) ran on the v0.8.8-unstable fid.exe and found BG499-BG502,
all fixed the same day. The file is 502 entries: 499 done, 3 partly
(BG229, BG243, BG431), 0 open.

Status markers as in the other roadmaps: `[ ]` open, `[~]` partly done,
`[x]` done.

## Found by the Nov 24 whole-repo review

Found on Nov 24 by fifteen review passes over the compiler, the three
runtimes and the standard library (two rounds; each pass checked its
findings against this file, known-bugs.md §2g and docs/archive/file-analysis/),
with the self-hosted compiler built that day (release/fid-dev.exe). Unlike
the Nov 22 review, nearly every entry was confirmed by running a program:
"Confirmed Nov 24" names how; "Read only" marks the few that were not.
Probe programs are not in the repo. Line numbers move: the function
names are the reference.

### Low
      Nov 29 deepened analysis (build/cur probes): an idle txn next to
      the 20,000-element Vec costs 0 ms — the snapshot share itself is
      free. The cost is the copy-on-write copy the first mutation of a
      shared owned value pays inside the txn: one element write copies
      the whole vector, about 1.4 s in the interpreter (a bare 20,000-
      element clone is 6.7 s there; the stdlib copy loops are
      interpreted word loops). Two redesigns were weighed and one was
      tried and reverted: (1) write-log rollback instead of snapshots —
      implemented (lower.fd g_lower_interp, p_txn_rollback) and then
      reverted Nov 29, because reference.md §5.6 requires that data
      reached through &mut parameters or pointers is NOT rolled back,
      and a memory write log cannot distinguish those writes from
      writes to the txn function's own locals (a struct field write
      must roll back, a write through a reference must not, and both
      are plain memory stores). The write log is memory-scoped; the
      txn semantics are ownership-scoped. (2) making the interpreter's
      copy fast: the copy-on-write copy is the only cost, so a bulk
      memory fast path in interp.fd (as p_vec_push and friends already
      have) or a copy that skips write-log noting for memory allocated
      inside the txn itself (its bytes never need rollback: the
      allocator state is restored) is the semantics-preserving fix.
      Note the write-log's per-byte noting is itself a floor on the
      cost while big copies are logged.

      Nov 29 final measurements (fid5, the fixes below in tree): one write-txn
      next to a 20,000-word Vec costs 799ms, next to 2,000 words 85ms — linear
      at ~40ns per copied byte, the cost of one bounds-checked byte load+store
      in the compiled interpreter's Vec-of-bytes memory; idle txns are free.
      In the tree, verified semantics-preserving (all 12 conformance
      s5_6_txn/s5_6_abort tests pass incl. mut-ref-not-rolled-back): (1)
      interp_vec_own's copy skips write-log notes for memory allocated inside
      the txn (sound: new memory vanishes with the heap-end rollback; reused
      memory is already byte-noted by the reuse zeroing, earliest note wins
      the reverse-order restore); (2) the reuse zeroing skips notes for memory
      free since before the txn (tx_freed tracks the rest); (3) p_mem_copy has
      a native fast path with the same skip; (4) stdlib vec_own bulk-copies
      with vec_copy_bytes. None of it helps measurably — the residual cost is
      the byte-wise memory access itself, not the write log. THE FIX THAT
      WOULD WORK: copy memory.data ranges at native speed (a memmove-style
      primitive or the compiled runtime's Vec range copy) in interp_vec_own
      and the p_mem_copy fast path, instead of per-byte loops; the note
      skipping here is the necessary companion. One more build+verify cycle
      than this session had left.
      Nov 30 — found why the p_mem_copy fast path never helped: it was
      dead code. `p_mem_copy` is not in `Interpreter_is_runtime_func`
      (p_memset and p_mem_resident are), so every guest call ran
      core.fd's interpreted word loop — ~640 ms for a write-txn's
      copy-on-write of a shared 20,000-word Vec (a bare interpreted
      clone takes 4.6 s). Registered it, and `Memory_bulk_copy` (new)
      does the range move with the compiled fid's `p_mem_copy` over the
      Vec's data buffer, in interp_vec_own, Memory_copy and the
      p_mem_copy handler. Note semantics preserved: the handler still
      byte-notes a dst not in tx_allocs; interp_vec_own's copy relies on
      the heap-end rollback. Timing verification pending (the fid with
      it built; a suite leg has not run).
      Nov 30 regression, fixed: core defines p_mem_copy as a Fides
      function, so its calls are lowered with the `__env` word first
      (env, dst, src, n), and the new handler took the first three
      arguments: it copied `src` bytes from dst to address 0, over the
      caller's locals, on every copy-on-write of a Vec under `fid run`
      ("Invalid memory access" in vec_own; 18 conformance tests, s8_1_*
      and others). It also matched only Value::Int, and p_malloc gives a
      Value::Ptr. The handler now reads the last three arguments, each a
      word of either kind (tensor_addr_of).
## Found while fixing the Nov 25 batch (TL2/TL4/TL5, the six bugs)

- [>] BG243. `tests/tooling/dbg_decl_lines_check` fails: an inlined → moved to compiler-roadmap.md (partly done), Dec 4 2026.

## Found by the Nov 27 whole-repo review

Found on Nov 27 by five review passes, one per area: the front end (lexer,
parser, typechecker, borrowck, escape, mono, comptime); the backends
(lowering, iropt, e-graph, C, pe_ir, the machine layer), compared against
`fid run`; the runtime (core.fd, interp.fd, the pe_ir and machine-layer
runtimes, the C runtime); the standard library; and the tools (main.fd
commands, fmt, LSP, scribe/veil/ark, tools/, scripts/, CI workflows, the
installer). Each pass checked its findings against this file (BG1-BG257),
known-bugs.md §2g and the bugs being fixed at the time. Where two passes
found the same bug, their findings are merged into one entry ("found by two
passes").

Probes used the zig build of the Nov 27 tree from 01:25. Its sources are
older than the working tree in 26 compiler/*.fd files, so each entry's
function was diffed against the working tree, and an entry is kept only
where that code is unchanged. Borrow-read findings were dropped for this
reason, since the LG3 commits came after that build. "Confirmed Nov 27"
names the backends a probe ran on: run = `fid run`, ccompile = C,
emit = pe_ir, --nat = `emit --nat`. Linux targets were not run. "Read only"
marks the few entries no probe could reach. The probe programs are not in
the repo. Function names are the reference; line numbers move.

## Found by the Nov 27 whole-repo review, second run

Found later on Nov 27 by six more review passes. Each covered an area the
first run touched lightly or not at all:
- the deeper checkers: traits, generics, safety annotations, sandbox,
  locks, patterns and `?`;
- the backends on features other than f32 and narrow integers: arrays,
  spawn, default and named arguments, variadics, the optimizer switches,
  wasm;
- the system builtins of the four runtimes: files, environment,
  processes, stdin, and leaks in common patterns;
- stdlib crypto, encodings and compression;
- stdlib protocols and domain modules: network, industrial, databases,
  formats, math, physics, media;
- the remaining commands and tools: `fid test`, ark, repl, audit,
  notebook, LSP hover, fmt, scripts.

Same rules as the first run:
- **New only.** Every pass checked its findings against BG1-BG366 and
  known-bugs.md §2g. Where two passes found the same bug, it is one entry
  ("found by two passes").
- **Stale probe compiler.** The probe compiler is the 01:25 build. A
  compiler entry cites only functions that are unchanged in the working
  tree.
- **Current stdlib.** Stdlib and runtime code is read from the repo at
  run time, so those probes are current.
- **Backend names.** run = `fid run`, ccompile = C, emit = pe_ir,
  --nat = `emit --nat`, wasm = `fid wasm` under Node. Linux targets were
  not run.
- **Line numbers.** Line numbers move; function names are the reference.

### Medium

- [>] BG431. A closure that captures a `str` or `Vec` (or map) leaks the → moved to compiler-roadmap.md (partly done), Dec 4 2026.

## Found by the Nov 28 ML batch (AI1, AI11, AI25/26, AI56, AI72-75, AI80/81)

Found while writing stdlib modules against the tests/ml oracles, with a fid
built from the Nov 28 tree (fb8/fb9). Reproducers are in the entries.

- [>] BG507. A string literal that spans a raw line break did not act as → moved to compiler-roadmap.md (open), Dec 4 2026.

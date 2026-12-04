# rules.fd — rewrite rules as data, pure-call merging, rule tests

> **New doc 2026-11-09.** Read at 822 lines while another session was editing it (read-only call
> merging became opt-in, a library-facts reader was added). Line numbers are of that state.

> **Nov 21:** 1,079 lines. It imports `ast`, `checks`, `egraph`, `inc`,
> `ir`, `ir_ser` (the mid-end memo, `FID_MECACHE`) and `iropt`. main.fd
> runs it on the machine-layer path (Linux, macOS, `--nat`) and in
> `emit-ir --mid-end`. The HIGH finding below was fixed Nov 15 (a write
> after the second call on a loop back to it stops the merge, as the end
> of that finding says), before readcse went on by default (Nov 17). Line
> numbers below are from Nov 9.

> **Dec 4:** both Nov 9 findings are fixed: the loop back-edge check in `ru_read_reuse` (Nov 15,
> rules.fd:551-557) and the facts-file format (the file is read by iropt.fd now, below).
> `build/r4/fid.exe test-rules`: 27 rules, 0 failed. New since Nov 9: `FID_RULES_OFF=<index>,..|all`
> turns rules off one by one for the pass matrix (RL3), and `FID_NAT_MUTATE=rule<i>|rulec<i>`
> mutates one for the mutation gates.

- **Path:** `compiler/rules.fd`
- **LOC:** 1,161 (2026-12-04; 822 on Nov 9, 1,079 on Nov 21)
- **Role:** 27 identity rules on integer BinOps (`ru_rules`, Dec 4 :121), applied in place
  (`ru_rewrite` :351); merging of repeated pure calls under dominance (`ru_pure_cse`, WP9) and of
  read-only calls with no write between (WP10, `readcse`, on by default since Nov 17);
  `fid test-rules` self-test and SMT-LIB proof files (ME16, ME17). Library facts
  (`FID_LIBFACTS_IN`) are read by iropt.fd (`iro_lib_mask`) and reach this file's pure and
  read-only call tests through `iro_call_mask` (rules.fd:443-471, :1157-1161).

## Where it is called

| Caller | Site (Dec 4) | Mechanism |
|---|---|---|
| `main.fd` `cmd_build`, nat_ir path | :9692, :9772 | `rules_run(&mut nat_mod)` after `iropt_native`, skipped by `--debug` only |
| `main.fd` `emit-ir --mid-end` | :10983 | after iropt |
| `main.fd` dispatch | :337 | `fid test-rules [--smt <dir>]` → `rules_selftest` (+ `rules_smt`) |

Only importer: `main.fd`. Not on the pe_ir default Windows path, C path or `run`.

## What it does

- Rules: `x+0`, `0+x`, `x-0`, `x-x`, `x*1`, `1*x`, `x*0`, `0*x`, `x/1`, `x&0`, `0&x`, `x&-1`,
  `x&x`, `x|0`, `0|x`, `x|x`, `x^0`, `0^x`, `x^x`, `x<<0`, `x>>0`, and `x==x`..`x>=x`. Integers
  only, operand types equal; result is a `BitCast` move, a constant or a bool.
- Pure calls: a callee whose externally visible effects (`ru_ext_effects`: local alloca traffic
  ignored, `@crashfree`/`@no-alloc` drop Diverge/Alloc) are empty, scalar result, not a runtime
  prefix (`p_`, `pe_`, `pert_`, `nat_`); the second call becomes a move when the first's block
  dominates. Arguments keyed by constant value or by id.
- Read-only calls (`readcse`): same, when every path between the two calls is free of writes
  (`ru_read_reuse` :409).
- Library facts: `FID_LIBFACTS_IN=<file>` marks absent callees pure/read-only (Nov 9:
  `ru_lib_load` here; Dec 4: read by iropt.fd's `iro_lib_mask`).

## Switches

- `FID_NAT_OFF=rules`, `FID_NAT_OFF=purecse` (`ru_on`).
- `FID_NAT_OFF=readcse` (or `FID_IROPT_OFF=readcse`) turns read-only call merging off (`ru_on`;
  on by default since Nov 17, OP25; it was opt-in through `FID_RULES_ON=readcse` and
  `ru_opt_in` from Nov 9: "an access at -1 on every native program").
- `FID_RULE_STATS=1` prints hits per rule (ME18). `FID_LIBFACTS_IN=<path>`.

## Findings

### Code inspection

#### FIXED (Nov 15; Dec 4 rules.fd:551-557) — read-only call merging misses writes after the second call in a loop

Dec 4: a predecessor equal to `bi` at any depth checks `bi`'s part after the call once
(`tail_done`). Nov 9 text:

`ru_read_reuse` (:409-450) walks predecessors backward from the second call's block `bi`.
`seen2[bi]` is set first, so when the walk reaches `bi` again through a loop back edge it is
skipped, and the part of `bi` after the call (`bk+1..end`) is checked only for a direct self
loop (:423). Example: `a = rd()` before a `while` loop whose body does `b = rd(); G = G + 1;`
with `rd` a multi-block function reading `G`: the body call is replaced by `a` although the store
to `G` sits on the path body → header → body. Fix: when a predecessor is `bi` at any depth, check
`ru_block_barrier(f, esc, bi, bk + 1, MAX)`. Nov 15: a write after the second call on a loop
back to it stops the merge (llvm-roadmap WP10); readcse is on by default since Nov 17
(`FID_NAT_OFF=readcse` turns it off).

#### FIXED — library-facts reader never sees read-only entries

Dec 4: `ru_lib_load` is gone; iropt.fd's `iro_parse_effects_field` reads the `effects=` field and
strips the leading `!`. Nov 9 text: `ru_lib_load` (:780-) accepts effect pieces `read`/`diverge`, but iropt's writer emits
`!read,...` (ir.fd `EffectSet_to_str`): the first piece always fails. Only `pure` entries load.

#### INFO — checked, no defect found

- Each rule is exact under checked arithmetic (its left side never overflows); `fid test-rules`
  (s18): 27 rules, 0 failed. The SMT files use `bvashr` for `>>`, irrelevant for shift 0.
- `ru_rewrite` walks `f.insts`, including instructions in no block: harmless.
- Pure-call merging needs dominance only; a pure callee reads no memory, so no barrier check is
  needed. A callee that calls anything has the call's pessimistic IO effect, so only leaf
  functions qualify.
- `x & -1` matches only the literal -1, so unsigned all-ones constants (255 as u8) are not used:
  missed rewrite only.

## Fix order

Nothing open from the Nov 9 findings. (Missed rewrite only: `x & -1` still matches the literal
-1 alone, not unsigned all-ones constants; not re-checked Dec 4.)

## Verification state

- Whole file read. Live: `s18.exe test-rules` passes. A probe for the loop case (rd.fd) was built
  with s18 for aarch64-linux, but s18 is older than this code (its line says "0 pure calls
  merged") and its nat backend panicked in `ng_mir_key` (nat_ir, not this file), so the finding
  is code inspection only.
- Dec 4: `ru_read_reuse`, the switches and the callers re-read; `fid test-rules` run with
  build/r4/fid.exe (27 rules, 0 failed). The loop probe was not re-run.

# egraph.fd — e-graph rewriting and local store-to-load forwarding

> **New doc 2026-11-09.** Read at 790 lines.

- **Path:** `compiler/egraph.fd`
- **LOC:** 4,118 (2026-12-04; 4,079 on Nov 21, 790 on Nov 9). Nov 21: it also
  imports `checks`, `inc`, `ir_ser` (the mid-end memo, `FID_MECACHE`), `iropt` and `ssa`; main.fd
  runs it after iropt and the rules on the machine-layer path (Linux, macOS, `--nat`) and in
  `emit-ir --mid-end`.
- **Dec 4:** both Nov 9 findings are fixed (ME7, SP14; below). Since Nov 9 it also folds unary
  operations and floats, places instructions by dominance (`egplace`, ME8, on by default since
  Nov 17), keeps a side-effect skeleton (`egskel`, ME7, on since Nov 21), and each rule family
  can be turned off (`FID_EGRAPH_OFF`, RL3). Line numbers in the findings are from Nov 9 unless
  marked.
- **Role:** per function, pure integer/bool values become e-nodes; equality saturation with
  built-in rules; each instruction is rewritten in place into its class's cheapest form, a
  constant, or a move from an earlier dominating equal value (ME6-ME11). Also forwards loads of
  plain scalar locals from their single dominating store or the last store in the block (ME3 step).

## Where it is called

| Caller | Site | Mechanism |
|---|---|---|
| `main.fd` `cmd_build`, nat_ir path | :9701, :9773 (Dec 4) | `egraph_run(&mut nat_mod)` after `iropt_native` and `rules_run`, skipped by `--debug` only |
| `main.fd` `emit-ir --mid-end` | :10985 (Dec 4) | after iropt |

Only importer: `main.fd`. Not on the pe_ir default Windows path, the C path or `run`.
Uses `iro_cfg` / `iro_dominates` (checks.fd since Nov 15).

## What it does

- `egraph_run` (:768): over every function (not only reachable ones), `eg_forward` then
  `eg_function`. Returns [loads forwarded, instructions rewritten] for the `[prof] native
  mid-end` line.
- Nodes: const, binary op, neg, not, bitnot, leaf; key includes the operand type string.
- `eg_round` (:227) rules: commutation, flipped comparisons, constant folding (`eg_fold`, marked
  `@wrapping`, refuses anything that would panic or does not fit the type, u64 never folded),
  identities (`x+0`, `x*1`, `x&-1`, `x*0`, `x-x`, `x==x`, ...), `x*2 = x+x`, `!!b = b`; in
  `@wrapping` functions `x*2^s = x<<s` and `(x+c1)+c2 = x+(c1+c2)`.
- Extraction: cost 1 per op, 3 mul, 20 div/mod; rewrites only when the new operands dominate.
- Limits: `EG_MAX_NODES` = 20000, `EG_MAX_ROUNDS` = 8, 50 cost iterations.
- Switches: `FID_NAT_OFF=egraph`, `FID_NAT_OFF=forward` (`eg_on` :79); Dec 4 also `egplace`,
  `egskel` (FID_NAT_OFF or FID_IROPT_OFF for egplace), `FID_EGRAPH_OFF=<rule families>`,
  `FID_EGRAPH_STATS`.

## Findings

### Code inspection

#### FIXED (ME7; Dec 4 egraph.fd:1108-1125) — wrapping reassociation computes `c1 + c2` in checked arithmetic

Dec 4: the sum is `eg_fold(EB_ADD, c1, c2, ty, true)`, wrapped in i64 and narrowed to the type
(never u64), and no node is made when it does not fold. Nov 9 text:
`eg_round` (:280-285): in a `@wrapping` function `(x + c1) + c2` adds `inner.get(2) + k` in
`eg_round`, which is not `@wrapping`. Two large constants panic the compiler. The sum is also not
narrowed to the type (an i32 constant above 2^31 is made). Compute it in a `@wrapping` helper and
narrow it.

#### FIXED (SP14; Dec 4 egraph.fd:116-125, :1168-1180) — `!!b` rule is quadratic

Dec 4: the graph keeps a list of its unary nodes (`unary`) and of its additions (`adds`); the
double-negation and reassociation rules scan only those, and class constants are found through
`kconst`. Nov 9 text: the `EK_NOT` arm scans every node for each `not` node (:301-310). Bounded by `EG_MAX_NODES`, but
20000² comparisons are possible on a large function.

#### INFO — checked, no defect found

- Forwarding: a candidate local is a non-struct, non-array `Alloca` used only as a Load/Store
  address; the cross-block case needs exactly one store whose block dominates the load
  (single-def stored value: sound). Types must match.
- Identities removed only where they cannot remove a panic (no `x/x`, `0/x`).
- Unused parameter `module` in `eg_function`.

## Fix order

Nothing open from the Nov 9 findings.

## Verification state

- Whole file read. No live probe: s18 predates this file (its mid-end line has no e-graph counts).
- Dec 4: the two findings' code, the switches and the callers re-read (not the whole file).

## Nov 21 evening (optimizer batch, 5bb97b3)

- ME7: the side-effect skeleton is on by default — `g_eg_skel = on_e &&
  eg_on("egskel")` (FID_NAT_OFF=egskel off), on egskel-check's 9 PASS and
  the 60-test sample; the full suite with it on is still owed.
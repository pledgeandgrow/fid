# Safety rules and their evidence

Each rule `fid` enforces, the requirement it implements, and the tests that
show it holds (release L1–L4). `fid qualify <file.fd>` prints the same table
as JSON, says whether each test file is present, and lists which functions
of the program carry which rules.

This is evidence for a reviewer, not a certificate. No certification body
has assessed the toolchain, and Fides is not described as suitable for
medical, automotive or avionics use (release roadmap, Track L).

| Id | Rule | Requirement | Rejected by (negative tests) | Accepted by |
|---|---|---|---|---|
| SR-1 | `@no-alloc` | No dynamic allocation: no allocating call, builtin method (`push`, `insert`, `clone`, `split`…) or string `+` | `test_safety_method_alloc_fail`, `test_medical_fail` | `test_medical`, `test_safety_annotations` |
| SR-2 | `@no-recursion` | No direct or indirect recursion | `test_safety_recursion_fail` | `test_safety_annotations` |
| SR-3 | `@no-unbounded` | No `while` or `loop` without a bound | `test_safety_annotations_fail` | `test_safety_annotations` |
| SR-4 | `@no-panic` (`@crashfree`) | No `unwrap`, unchecked division, indexing or overflowing arithmetic | `test_crashfree_fail`, `test_crashfree_index_fail`, `test_crashfree_overflow_fail`, `test_crashfree_method_fail` | `test_safety_annotations` |
| SR-5 | `@no-indirect` | No call through a function value, closure or `dyn` | `test_safety_indirect_fail` | `test_safety_annotations` |
| SR-6 | `@requires-audit` | A `@medical` function carries `@audit` | `test_safety_no_audit_fail` | `test_medical` |
| SR-7 | transitive | An annotated function calls only functions with the same guarantees | `test_medical_fail`, `test_crashfree_method_fail` | `test_safety_annotations` |
| SR-8 | `@firmware` | No OS-dependent call (files, sockets, processes, environment) | `test_firmware_os_fail` | `test_os_features` |
| SR-9 | `@gas(N)` | Static cost within N, the callees' included. A loop counts per trip and needs a static trip count: a `for` over a range with literal bounds, or a counted `while` (`var i = <literal>` last sets `i` before it in the same block, the condition is `i < N` / `i <= N` with a literal `N`, the body steps `i` once at its top level by a literal `k >= 1`, writes it nowhere else and has no `continue`). Any other loop, a `loop`, and recursion are rejected, in the function and in everything it calls (FC41) | `test_gas_fail`, `test_gas_loop_fail`, `test_fc41_gas_while_param_fail`, `test_fc41_gas_loop_fail`, `test_fc41_gas_recursion_fail`, `test_fc41_gas_callee_loop_fail`, `test_fc41_gas_counter_reset_fail` | `test_gas`, `test_fc41_gas_counted` |
| SR-10 | `@bounded-stack` | Nothing reachable recurses or calls through a function value | `test_bounded_stack_fail` | `test_bounded_stack` |
| SR-11 | `@deterministic` | No IO, time or randomness effect | `test_deterministic_fail` | `test_deterministic` |
| SR-12 | `@tainted` | A function with a tainted parameter does no IO or Net effect (on parameters only: function-level `@tainted` is rejected as misplaced; impl and trait-impl methods are checked too, FC43) | `test_tainted_param_fail`, `test_fc43_tainted_method_fail` | none yet |
| SR-13 | `@secret` | A secret reaches no output, global, branch or unmarked return. A match guard on a secret taints its arm, an early return or loop exit under a secret condition taints what follows, and file writes (`p_file_write*`, `p_write*`, `write_file`) are sinks (`secrecy.fd:sec_is_output_sink`; probed Dec 4) | `test_secret_output_fail`, `test_secret_global_fail`, `test_secret_branch_fail`, `test_secret_helper_fail`, `test_secret_return_fail` | `test_secret` |
| SR-14 | `@constant_time` | No secret-dependent branch, early return or index | `test_constant_time_fail`, `test_constant_time_branch_fail`, `test_constant_time_index_fail` | `test_constant_time` |
| SR-15 | `sandbox` | Code in a sandbox uses only granted capabilities. Under `fid run` the block also runs with every capability revoked (lowering calls `p_sandbox_enter`/`p_sandbox_exit` around it, on every way out), so a call the checker cannot see through is stopped too (`tests/tooling/runtime-sandbox-block-check.sh`); compiled programs rely on the compile-time check | `test_sandbox_fail`, `test_sandbox_alloc_fail`, `test_runtime_sandbox_fail` | `test_sandbox`, `test_runtime_sandbox_block` |
| SR-16 | `@send` | A spawned call's arguments and captures are `@send` | `test_spawn_send_fail`, `test_send_fail` | `test_async` |
| SR-17 | borrows | No change to a `Vec` a `for` loop walks; no field assignment `s.x =` or nested `s.a.z =` while `s` or `s.a` is borrowed (known-bugs 2g.9); a `&mut self` user method counts as a change whatever its name (FC40) | `test_iter_invalidation_fail`, `test_field_borrow_fail`, `test_fc40_mut_method_named_get_fail` | `test_borrowck` |
| SR-18 | lock order | Locks are taken in one order across the call graph (CA4) | `test_lock_order_fail`, `test_lock_order_param_fail` | `test_lock_order` |
| SR-19 | `@redundant` | Dual-channel execution with a voter (`compiler/mono.fd` makes `f_chan_a`, `f_chan_b` and a voter `f` that stops the program when they disagree). The function returns a scalar, is not generic or `async`, takes no `&mut`/`*mut` parameter, and nothing it reaches has an IO, Net, Spawn, Write, Noise or Comm effect, writes a global or starts a task. Not done: the two channels run on the calling thread, not on separate cores | `test_redundant_io_fail`, `test_redundant_global_fail`, `test_redundant_result_fail` | `test_redundant` |
| SR-20 | `@partitioned(P)` | ARINC 653 spatial partitioning, checked at compile time: no mutable global reached by the code of two partitions (shared helpers included), no direct call into another partition's entry, and no variable handed to two partitions by reference or pointer (a global handed by reference counts as reached); ARINC ports (`SamplingPort`, `QueuingPort`) may be handed. Not done: temporal partitioning (a schedule table) | `test_partitioned_shared_fail`, `test_partitioned_call_fail`, `test_partitioned_ref_fail`, `test_partitioned_ptr_fail`, `test_partitioned_global_ref_fail` | `test_partitioned`, `test_partitioned_ref` |
| SR-21 | `@serverless` | A handler writes no global, starts no task, reads no global initialized by code | `test_serverless_state_fail`, `test_serverless_coldstart_fail`, `test_serverless_spawn_fail` | `test_serverless` |

The tests are in `tests/bootstrap/`; each negative test names the error it
expects on its first line (`// expect-error:`), and the harness
(`fidesc test --compiler fid`) fails if the program is accepted.

## Known limits

- A method call is matched to a user method by name (`.m` → the first
  `Type_m`); the receiver's type is not used. A builtin method with the same
  name as a user method is checked as the user method.
- `@gas` is a static bound only: there is no run-time gas meter
  (`IrFunction.gas_limit` is recorded but no backend checks it), so a loop
  whose trips it cannot count, a `loop` and recursion are rejected rather
  than metered (FC41; `typechecker.fd:gas_bound_problem`, `gas_trips_for`,
  `gas_trips_while`). What it does not see: a counter changed through a
  reference (`&mut i` handed to a call) or inside an expression block; a
  call through a function value, which is not charged (`@contract` forbids
  it); and a builtin's own work (a builtin costs one node). A
  constant (`const N`) is not a literal bound. The bound covers the library
  code a `@gas` function reaches too, and a method call `.m` reaches every
  method named `m`, so a library method that loops over its length is
  rejected under `@gas`.
- The checks run in `fid`; `fidesc` (frozen) checks less: see
  [language-guide.md § 10](language-guide.md).
- `qualify` reports evidence only. The steps a certification needs (tool
  qualification plan, independent review, a qualified test suite) are in
  [safety-critical.md](../proposals/safety-critical.md).

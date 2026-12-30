# Safety: the contract, `unsafe` and the annotation rules

What safe Fides promises, which code must stand in `unsafe`, and each rule
`fid` enforces with the tests that show it holds. `fid qualify <file.fd>`
prints the rule table below as JSON, says whether each test file is present,
and lists which functions of the program carry which rules. The checks run
in `fid`; the frozen `fidesc` checks less
([language-guide.md § 10](language-guide.md)).

This is evidence for a reviewer, not a certificate: no certification body has
assessed the toolchain, and Fides is not described as suitable for medical,
automotive or avionics use. Current qualification, information-flow, SBOM and
constant-time verification status is in
[safety-critical.md](../security/safety-critical.md).

## The safe-fast contract

The rule the compiler, the optimizer and the roadmap answer to: where a pass,
a roadmap entry or a page disagrees with it, that is a bug. In safe code (a
program that reaches no `unsafe` block and no `@unsafe` function outside the
trusted base):

1. **Memory safety.** No use after free, no out-of-bounds access, no write
   through an alias the compiler cannot see: each is excluded statically or
   caught by a run-time check that panics, never silent.
2. **Data-race freedom** ([memory-model.md](memory-model.md)).
3. **Checks disappear only through proof.** The optimizer removes a bounds,
   overflow, division, owner-count or drop check only when a rule the
   compiler enforces elsewhere proves it cannot fire, never on an assumption
   ([optimization.md](optimization.md#7-language-facts-the-optimizer-uses) lists each fact with its rule,
   the test that fails when the rule breaks, and its kill switch).

For any operation that could break the contract exactly one of four things
happens: the compiler proves it cannot happen (no cost); the programmer
proves or declares it (`given`/`ensure`, `@crashfree`, `@no-alloc`, a
counted loop); the run time checks it (a panic); or the language forbids the
pattern. Being fast while safe means moving operations up that list.

There is no tracing garbage collector, but `str`, `Vec` and `HashMap` share
buffers under owner counts so that `var b = a` is an O(1) independent copy
(proposals 0004, 0006). Counted sharing is allowed only where value
semantics need it; the compiler removes a count, share or drop when it
proves one owner, a last use or no escape ([compiler-internals.md](compiler-internals.md));
what it cannot prove dead lives until exit (`fid run --leaks` reports it),
never freed twice or early. The safety rules (second-class references,
exclusive `&mut`, one owner, whole-program effects) are what the optimizer
exploits, which is why they are enforced first.

### Where the contract does not hold yet

- **Threads** (roadmap CN52): data behind raw pointers is not checked, and
  locks taken inside a closure body are not part of lock-order checking
  (BG235).
- **Regions** (LF21): a reference cannot leave its region and a value kept
  outside one gets an owner of its own; arenas exist only behind
  `FID_REGION_ARENA=1` on the C path.
- **The trusted base** (CN55): core and the runtimes are exempt from the
  `unsafe` rule (below); `fid audit` lists and justifies unsafe code but does
  not prove the rules hold inside it. Raw-address stdlib APIs the SAFETY
  comments mark unchecked are not yet `@unsafe`.
- **Optimizer trust:** backends do not agree on every suite program, and
  the passes that remove the most overhead are opt-in
  ([status.md](status.md)).

## Who needs `unsafe`

Code that can read or write memory nobody vouched for stands in an
`unsafe { }` block or in an `@unsafe` function, whose caller makes the
promise (typechecker.fd `TypeChecker_require_unsafe`; E097). That is:

- reading or writing through a raw pointer (`*mut T`, `*const T`), and
  making a pointer from an integer;
- `p_malloc`, `p_alloc`, `p_free`, `p_realloc`, `p_memcpy`, `p_memset`;
- core's raw-memory writers (`tc_core_raw_memory_fn`,
  `tc_core_raw_writer_fn`): `p_mem_copy`, `p_copy_words`, `p_zero_words`,
  `p_str_copy_n`, `p_str_free`, `p_str_append`, `p_str_adopt`. Core's
  readers (`p_str_hash`, `p_str_equal`, `p_bytes_eq`, `p_mem_find_byte`,
  `p_str_cstr_len`, `p_str_hdr_len`), copiers (`p_str_from_ptr`,
  `p_str_take`), allocators (`p_str_alloc`, `p_str_buf`) and functions
  without the `p_` prefix stay callable in safe code; the unzeroed
  allocators (`p_malloc_uninit`, `p_str_alloc_uninit`) are callable from
  core and the runtimes only (`TypeChecker_check_core_only`);
- calling an `extern "C"` function (one whose name does not start with `p_`
  and that no trusted header declares);
- calling an `@unsafe` function, as a free function, a method, an
  associated function or by a module-qualified name
  (`calling the @unsafe function NAME() needs an `unsafe` block`), and
  taking one as a value. An `@unsafe` method of a generic struct is checked
  at its calls. `@unsafe` functions are recorded per program
  (`tc_note_unsafe_fns`: `name`, or `Struct_method`); a later safe function
  of the same name replaces the record.

An `@unsafe` function's body is one `unsafe` block. A safe function that
calls one inside `unsafe` is a safe wrapper and keeps the contract. Every
`unsafe` block needs a `// SAFETY:` comment on its line or right above it;
`fid lint` fails without one (compiler.fd `lint_unsafe_safety`;
tests/tooling/cn55-safety-lint-check.sh). `fid lint` reads one file, and the
compiler's modules type-check only as a whole, so over `compiler/`,
`stdlib/` and `tools/` the same rule is read by
tests/tooling/cn55-safety-scan.py (the check script runs it on the two
files `fid lint` saw, then over the tree; the windows-core job runs that).

**Checked:** the program (with or without a `module x;` declaration), the
modules it imports, the standard library's modules, and the compiler's own
modules (`FID_UNSAFE_COMPILER=0` exempts those again;
[kill-switches.md](../verification/kill-switches.md)). In the compiler's
own modules a raw word is not a `str` either (Dec 30: `E044`,
`TypeChecker_types_compatible`); it becomes one through `p_str_take`, which
gives a counted string an owner and copies a C string, with 0 as `""`.
That conversion was "casting an integer to `str`" without `unsafe`, by
another road, at 212 sites (119 `p_getenv`, 53 `p_argv`, 33 map reads, 2
raw reads, 5 helper signatures; the count of the switch when it still
reported them), all rewritten; no site needed an `unsafe` cast. **Not
checked: the
trusted base** (`tc_path_is_trusted_base`), the code that implements the
safe types and builtins on raw words and is merged into programs, not
imported. Its `unsafe` blocks carry `// SAFETY:` comments all the same:

- `stdlib/core.fd`: Vec, str, HashMap and Box themselves (headers, buffers,
  owner counts, the allocator calls); the functions of core a program could
  misuse are gated at their callers instead (above);
- `stdlib/pe_runtime/*.fd`: the builtins of native Windows executables
  (`pert_*`);
- `stdlib/linux_runtime/*.fd`: the same for nat_ir's targets, over system
  calls and the backend's primitives (`pe_ld`/`pe_st`, `nat_atomic_*`,
  `nat_ctx_swap`).

Tests: `test_frontend_unsafe_module_decl` / `_fail`,
`test_frontend_unsafe_import_fail`, `test_unsafe_call_{user,method,static,qualified}_fail`,
`test_unsafe_raw_apis` / `_fail`, `test_unsafe_call_ok`,
`test_unsafe_call_fn_value_fail`, `test_unsafe_call_generic_method_fail`,
`test_unsafe_word_as_str_fail`, and `fid check compiler/main.fd` (the
compiler's own modules, with the rule on and no switch).

## Annotation rules and their evidence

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
| SR-12 | `@tainted` | A tainted parameter's value reaches no sink (output, files, network, processes, SQL/shell/HTML builders or a `@sink` function) before a sanitizer, and is not returned unsanitized. Function-level `@tainted` is rejected as misplaced; impl and trait-impl methods are checked too (FC43) | `test_tainted_param_fail`, `test_taint_flow_var_fail`, `test_taint_flow_callee_fail`, `test_taint_flow_return_fail`, `test_fc43_tainted_method_fail` | `test_taint_flow`, `test_taint_flow_sanitized_call` |
| SR-13 | `@secret` | A secret reaches no output, global, branch or unmarked return. A match guard on a secret taints its arm, an early return or loop exit under a secret condition taints what follows, and file writes (`p_file_write*`, `p_write*`, `write_file`) are sinks (`secrecy.fd:sec_is_output_sink`) | `test_secret_output_fail`, `test_secret_global_fail`, `test_secret_branch_fail`, `test_secret_helper_fail`, `test_secret_return_fail` | `test_secret` |
| SR-14 | `@constant_time` | No secret-dependent branch, early return or index | `test_constant_time_fail`, `test_constant_time_branch_fail`, `test_constant_time_index_fail` | `test_constant_time` |
| SR-15 | `sandbox` | Code in a sandbox uses only granted capabilities. Under `fid run` the block also runs with every capability revoked (lowering calls `p_sandbox_enter`/`p_sandbox_exit` around it, on every way out), so a call the checker cannot see through is stopped too (`tests/tooling/runtime-sandbox-block-check.sh`); compiled programs rely on the compile-time check | `test_sandbox_fail`, `test_sandbox_alloc_fail`, `test_runtime_sandbox_fail` | `test_sandbox`, `test_runtime_sandbox_block` |
| SR-16 | `@send` | A spawned call's arguments and captures are `@send` | `test_spawn_send_fail`, `test_send_fail` | `test_async` |
| SR-17 | borrows | No change to a `Vec` a `for` loop walks; no field assignment `s.x =` or nested `s.a.z =` while `s` or `s.a` is borrowed; a `&mut self` user method counts as a change whatever its name (FC40) | `test_iter_invalidation_fail`, `test_field_borrow_fail`, `test_fc40_mut_method_named_get_fail` | `test_borrowck` |
| SR-18 | lock order | Locks are taken in one order across the call graph (CA4) | `test_lock_order_fail`, `test_lock_order_param_fail` | `test_lock_order` |
| SR-19 | `@redundant` | Dual-channel execution with a voter (`compiler/mono.fd` makes `f_chan_a`, `f_chan_b` and a voter `f` that stops the program when they disagree). The function returns a scalar, is not generic or `async`, takes no `&mut`/`*mut` parameter, and nothing it reaches has an IO, Net, Spawn, Write, Noise or Comm effect, writes a global or starts a task. Not done: the two channels run on the calling thread, not on separate cores | `test_redundant_io_fail`, `test_redundant_global_fail`, `test_redundant_result_fail` | `test_redundant` |
| SR-20 | `@partitioned(P)` | ARINC 653 spatial partitioning, checked at compile time: no mutable global reached by the code of two partitions (shared helpers included), no direct call into another partition's entry, and no variable handed to two partitions by reference or pointer (a global handed by reference counts as reached); ARINC ports (`SamplingPort`, `QueuingPort`) may be handed. Not done: temporal partitioning (a schedule table) | `test_partitioned_shared_fail`, `test_partitioned_call_fail`, `test_partitioned_ref_fail`, `test_partitioned_ptr_fail`, `test_partitioned_global_ref_fail` | `test_partitioned`, `test_partitioned_ref` |
| SR-21 | `@serverless` | A handler writes no global, starts no task, reads no global initialized by code | `test_serverless_state_fail`, `test_serverless_coldstart_fail`, `test_serverless_spawn_fail` | `test_serverless` |

The tests are in `tests/bootstrap/`; each negative test names the error it
expects on its first line (`// expect-error:`), and the harness fails if the
program is accepted.

### Known limits

- A method call is matched to a user method by name (`.m` → the first
  `Type_m`); the receiver's type is not used. A builtin method with the same
  name as a user method is checked as the user method.
- `@gas` is a static bound only: no backend meters gas at run time
  (`IrFunction.gas_limit` is recorded, not checked), so an uncountable loop,
  a `loop` and recursion are rejected (typechecker.fd `gas_bound_problem`,
  `gas_trips_for`, `gas_trips_while`). Not seen: a counter changed through a
  reference or inside an expression block; a call through a function value
  (not charged; `@contract` forbids it); a builtin's own work (one node). A
  `const N` is not a literal bound. The bound covers the library code a
  `@gas` function reaches, and `.m` reaches every method named `m`, so a
  library method that loops over its length is rejected under `@gas`.

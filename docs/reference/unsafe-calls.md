# Who needs `unsafe` (release M2, M10)

`fid` holds raw memory to one rule: code that can write or read memory
nobody vouched for stands in an `unsafe { }` block (with a `// SAFETY:`
comment saying why the access is sound) or in an `@unsafe` function, whose
caller makes that promise. The check is `TypeChecker_require_unsafe` in
`compiler/typechecker.fd`.

## What needs it

- reading or writing through a raw pointer (`*mut T`, `*const T`);
- `p_malloc`, `p_alloc`, `p_free`, `p_realloc`, `p_memcpy`, `p_memset`;
- core's raw-memory writers (BG10, `tc_core_raw_memory_fn`): `p_mem_copy`,
  `p_copy_words`, `p_zero_words`, `p_str_copy_n`, `p_str_free`,
  `p_str_append`, `p_str_adopt`. Core's readers (`p_str_hash`,
  `p_str_equal`, `p_bytes_eq`, `p_mem_find_byte`, `p_str_cstr_len`,
  `p_str_hdr_len`), copiers (`p_str_from_ptr`, `p_str_take`) and allocators
  (`p_str_alloc`, `p_str_buf`) stay callable in safe code, and so do core's
  functions without the `p_` prefix (`vec_st`, `Str_drop`, `Box_drop_t`);
- making a pointer from an integer;
- calling an `extern "C"` function (one whose name does not start with `p_`
  and that no trusted header declares);
- **calling an `@unsafe` function** (release M10): a free function, a method
  (`x.m()`) or an associated function (`S::f()`), also by a module-qualified
  name (`volatile::ptr_read(a)`). The message is
  `calling the @unsafe function NAME() needs an `unsafe` block`.

An `@unsafe` function's body is one `unsafe` block, so it may call other
`@unsafe` functions directly. A safe function that calls one inside an
`unsafe` block is a safe wrapper: it is the one that keeps the contract.

## Which code is checked

- the program being compiled, with or without a `module x;` declaration
  (release M2: before, a program file that declared its module was not
  checked; `g_tc_program_module`, the last module
  `TypeChecker_register_program` sees);
- the modules it imports from outside the standard library directory
  (`tc_note_module_file`, called by `compiler.fd record_module_file`).

- the standard library's modules (release M10), except its trusted base:
  `stdlib/core.fd`, `stdlib/pe_runtime/` and `stdlib/linux_runtime/`
  (`tc_path_is_trusted_base`). Their `unsafe` blocks carry `// SAFETY:`
  comments, listed by `fid audit <file> --stdlib --strict`.
- the compiler's own modules (`compiler::*`, CN55, Dec 1), `compiler/main.fd`
  too when fid compiles itself. `FID_UNSAFE_COMPILER=0` exempts them again
  (docs/verification/kill-switches.md).

Not checked: the trusted base (below).

Every `unsafe` block needs a `// SAFETY:` comment, on its line or in the
comment lines right above it: one without is an error of `fid lint`
(CN55, compiler.fd `lint_unsafe_safety`; `fid lint` exits 1;
tests/tooling/cn55-safety-lint-check.sh).

## The trusted base, file by file (CN55)

The trusted base is the code that implements the safe types and the
builtins on raw words; it is merged into programs by the compiler, not
imported. Holding it to the rule would put nearly every function body in an
`unsafe` block, which says nothing a reader does not see from the file's
name. It is kept, each file for the reason below, and its `unsafe` blocks
(written where a raw pointer is read or written) carry `// SAFETY:`
comments all the same.

- `stdlib/core.fd`: Vec, str, HashMap and Box themselves: headers, buffers,
  owner counts and the allocator calls behind every safe operation on them.
  The functions of core a program could misuse are gated at their callers
  instead (`tc_core_raw_memory_fn`, `tc_core_raw_writer_fn`: `p_mem_copy`,
  `Str_drop`, `vec_st`, ...), and its allocators of unzeroed memory are
  callable from core and the runtimes only (`TypeChecker_check_core_only`:
  `p_malloc_uninit`, `p_str_alloc_uninit`).
- `stdlib/pe_runtime/{base,conc,data,tensor}.fd`: the builtins of native
  Windows executables (`pert_*`): strings, files, threads, tasks, channels,
  JSON and tensors over raw words loaded and stored by address.
- `stdlib/linux_runtime/{base,conc,math,sys,win,darwin,freebsd,wasi}.fd`:
  the same for nat_ir's targets, on system calls (`nat_syscall`) and the
  backend's primitives (`pe_ld`/`pe_st`, `nat_atomic_*`, `nat_ctx_swap`).
  `math.fd` (4 raw-word uses in 452 lines) and `pe_runtime/tensor.fd` (5)
  are the next candidates to leave the base: their raw uses are few enough
  to wrap.

## How @unsafe functions are found

`TypeChecker_register_program` records the functions each program marks
`@unsafe` (`tc_note_unsafe_fns`): a free function under its name, a method
or associated function as `Struct_method`. A later program that defines the
same name without `@unsafe` replaces the record, so the program's own safe
function of the same name as a library's `@unsafe` one is not affected.

Closed on Dec 1 (CN55): taking an `@unsafe` function as a value (passing
it by name, storing it) needs `unsafe` as a call does, so a call through a
function value cannot reach one from safe code
(`test_unsafe_call_fn_value_fail.fd`); an `@unsafe` method of a generic
struct is checked at its calls (`test_unsafe_call_generic_method_fail.fd`).
The stdlib's own calls are checked with the rest of the stdlib (M10); the
trusted base's are not.

## Tests

- `tests/bootstrap/test_frontend_unsafe_module_decl_fail.fd`,
  `test_frontend_unsafe_module_decl.fd` (M2, `module x;`);
- `test_frontend_unsafe_import_fail.fd` (M2, imported user module);
- `test_unsafe_call_user_fail.fd`, `test_unsafe_call_method_fail.fd`,
  `test_unsafe_call_static_fail.fd`, `test_unsafe_call_qualified_fail.fd`,
  `test_unsafe_raw_apis_fail.fd` (M10: each call form outside `unsafe`);
- `test_unsafe_call_ok.fd`, `test_unsafe_raw_apis.fd` (the same calls inside
  `unsafe` and from `@unsafe` functions);
- `test_unsafe_call_fn_value_fail.fd`, `test_unsafe_call_generic_method_fail.fd`
  (CN55: the two lookup holes);
- `fid check compiler/main.fd` (CN55: the compiler's own modules, clean
  under the rule) and tests/tooling/cn55-safety-lint-check.sh (the lint).

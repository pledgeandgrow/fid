# Calling conventions

How a Fides call looks on every backend: the IR's convention (one for all
backends, made by `compiler/lower.fd`), the C backend's representation of
values, then each native backend's registers, and tail calls. The SRET
rule, the `__env` parameter and the enum layout must agree across
`lower.fd`, `codegen_c.fd`, `pe_ir*.fd`, `nat_ir.fd`, `wasm.fd` and the
runtimes. Ownership and the runtime layouts (strings, `Vec`, `HashMap`,
`Box`) are in [memory-model.md](memory-model.md) and [the str ABI](memory-model.md#the-str-abi-one-word).

## 1. The IR's convention

`Lowerer_lower_func` gives every user function the parameters

```
[sret]  __env  p0 p1 ...
```

- **`sret`**: a function whose result is a `Struct` (structs and enums) or
  an `Array` (BG126: an array value is a pointer to its data) gets a hidden
  first parameter, `Ptr(ret_ty)`. The callee copies its result there
  (`Lowerer_emit_sret_copy` → `Lowerer_emit_struct_copy`) and returns
  nothing. The caller allocas a buffer, passes it first and uses the buffer
  as the call's value. This holds for free functions, methods and
  associated functions alike.
- **`__env`**: every user function takes it, so a function value can be
  called uniformly. A direct call passes 0; a closure call passes the
  closure's environment.
- **Externs and runtime builtins (`p_*`)** take no `__env`. A builtin
  returns by value.
- **Calls through a function value (`CallPtr`)** pass `(sret, env, args)`
  on every backend: the result pointer of a struct, enum or array result
  first, then the environment (codegen_c `sret_call`, pe_ir
  `peir_callptr_sret`, nat_ir `ng_callptr_sret`, wasm `cp_sret`;
  `tests/bootstrap/test_fix_fnval_struct_ret.fd`).

```fides
fn foo(x: i64) -> ParseResultExpr { ... }
```
```c
void foo(void* sret, void* __env, int64_t x);   /* C backend */
foo(result_buf, (void*)0, 42);
```

On the native paths the IR optimizer changes this for functions that only
the program calls (`iropt.fd`):

- **WP7 `iro_env_trim`** drops `__env` from a function that never reads it,
  and the matching argument at every direct call. Kept: `main`, address-taken
  functions, `DynCall` targets, externs, C callbacks, runtime helpers
  (`p_`, `pe_`, `pert_`, `nat_` names), interrupt handlers, GPU kernels.
- **WP6 internal convention**: such functions (`internal_conv`) may use the
  extra argument registers of section 5. The C path keeps the full convention
  unless `--iropt`, `FID_C_IROPT=1` or `--fid-opt aggressive` enables the
  mid-end before C generation.

## 2. Values in the C backend

- Integers, floats, `bool`, `str`, pointers and opaque handles (`Vec`,
  `HashMap`, `Tensor`) are one C scalar of at most 8 bytes.
- `Struct` and `Array` values are a `void*` to a buffer. A plain
  `Inst::Load`/`Inst::Store` of a struct type moves only the pointer; a
  `Store` with `store_ty: Some(Struct(..))` is a `memcpy` of the whole
  struct.
- `c_ret_type` is `void` for an aggregate result (`is_aggregate_ret`): the
  result goes through `sret`.
- `Lowerer_emit_struct_copy` copies field by field; a struct-typed field (an
  inline enum or struct) goes through `Lowerer_load_enum_field` and a
  `memcpy` store.

`cast_arg` (codegen_c.fd) makes arguments fit the C prototype: arrays decay
to element pointers; float ↔ integer/pointer via union punning; integer →
`(void*)`, pointer → `(int64_t)`; a `Ptr(T)` passed to a parameter of type
`T` (a `&mut Vec` slot forwarded to a by-value `Vec`) is dereferenced with
`*(void**)` only when the pointee type equals the parameter type (AGENTS.md
known bug 4); a generic struct is passed by address.

A closure call on the C backend dispatches on the closure's function name
(field 0 of the environment): an `if`/`else` chain over the live user
functions with the right parameter count and result type.

Float constants are emitted from their bits, so NaN payloads, ±inf and
`-0.0` survive (and the C of stage 2 and 3 agree):

```c
((union { uint64_t u; double f; }){ .u = 0x7FF8000000000000ULL }).f
```

`p_f64_to_bits` / `p_f32_to_bits` are the runtime externs behind
`f64_to_bits` / `f32_to_bits`.

## 3. Enum layout

`Lowerer_make_enum_layout`: a tag word, then payload words.

- A payload field takes 8 bytes, except a struct-typed field (a struct, an
  enum, a tuple or a generic struct instance, `Lowerer_held_ir`), which is
  held **inline** at its full layout size.
- The payload is the largest variant's sum of field sizes, rounded up to 8:
  `size = (1 + ceil(max_payload / 8)) * 8`, fields `__tag` at 0 and
  `__data0`, `__data1`, ... at 8, 16, ...
- Enums and structs can contain each other, so the layouts are recomputed
  until no size changes (at most 20 rounds).
- A field of a generic type parameter (`lw_rc_is_param`) is one word,
  read with `Lowerer_load_param_payload`.

```fides
struct Point { x: f64, y: f64 }
enum Shape { Circle(f64), Rect(Point, Point) }   // tag + 32 bytes = 40
```

**Match bindings.** For each binding the lowerer takes the field's address
(`GetFieldPtr`, the index advancing by `Lowerer_enum_field_slots`) and
`Lowerer_load_enum_field` reads it: a `Load` for a word, and for a
struct-typed field an alloca plus a `memcpy` store. That copy owns nothing.
A binding the arm changes, or reads after the arm replaces the scrutinee
(FC18, BG32), becomes a variable owning a copy of its own.

`Box::new(x)` allocates `ir_type_size` bytes with `p_malloc` and copies the
value in; matching on a `Box` reads through it.

## 4. Collections at a call

- `Vec` and `HashMap` are opaque handles (one word). Every backend's
  `p_vec_*` runs core's `Vec_*` (AGENTS.md known bug 16).
- A struct pushed into a `Vec` is held in its buffer (element code
  `15 + words`, `LOWER_INLINE_STRUCTS`).
- `for v in vec` reads `len`/`get`; changing the `Vec` inside the loop is a
  borrow error (`test_iter_invalidation_fail.fd`).
- HashMap integer keys are stored as `key ^ HM_INT_XOR`
  (`0x5DEECE66D1234567`, core.fd), so the empty (0) and removed (-1) slot
  markers stay free; the two keys that would map onto them panic
  (`test_hashmap_int_keys.fd`).
- Parameters are borrowed; one the body changes is copied at entry.
  Keeping a value takes an owner (`Lowerer_rc_own_value`). Details:
  [memory-model.md](memory-model.md).

## 5. Native backends

### pe_ir (Windows `emit`, the default)

| | |
|---|---|
| Arguments | rcx, rdx, r8, r9, then `[rsp + 32 + 8(i - 4)]` (Win64 positions) |
| Result | rax |
| Floats | f64 as its bits in the integer register; f32 as its raw 32 bits, zeros above (widened or narrowed at a call whose other side differs) |
| Frame | `push rbp; mov rbp, rsp`; the outgoing area (32-byte shadow space and the widest call's stack arguments) reserved once in the prologue |
| Callee-saved values | rbx, rsi, rdi, r12–r15 and xmm6, xmm7, saved in frame slots when used (`PeirGen_restore_regs`); r10, r11, r8, r9 hold values only across ranges with no call |
| C function pointers | Win64: the first four arguments by position in rcx/rdx/r8/r9 or xmm*i*, no env; float result in xmm0 |
| Secrets (LF20) | a function with `@zeroize` locals or `@constant_time` clears its frame and rcx, rdx, r8–r11, xmm0–xmm5 before returning (`PeirGen_wipe_frame`; `FID_PE_OFF=wipe`) |

### nat_ir (the machine layer: Linux x86-64, AArch64, RISC-V; `--nat` Windows; macOS)

The layer's own convention, from `nat_target_desc`. Every program function
uses it; C functions are reached through stubs (below).

| Target | Arguments | Internal adds (WP6) | Result | Callee-saved |
|---|---|---|---|---|
| x86-64 | rdi, rsi, rdx, rcx | r9 | rdi | rbx, r12–r15 |
| AArch64 | x0–x7 | x13–x15 | x0 | x19–x28, d8–d15 (RA18) |
| RISC-V 64 | a0–a7 | t6 | a0 | s1–s11, fs0–fs11 (RA18) |

- The result is in argument register 0 on every target (x86-64 too: rax is
  a scratch register there). A struct of 16 bytes comes back in argument
  registers 0 and 1 (ME27/OP12, [machine-layer.md](machine-layer.md)).
- Arguments past the registers go to 8-byte outgoing slots at `[sp + 8k]`
  (`MO_STOUT`); the callee reads them as `MO_LDIN`. The stack is 16-byte
  aligned at a call; there is no red zone.
- Floats cross a call as their bits in general registers (an f32 as its
  32-bit pattern zero-extended); inside a function they live in float
  registers (`fregs`).
- x86-64 reserves r8, r9 (spill), r10, r11 (addresses), rax (division,
  high product), rcx (shift count) and rdx (division, copies) for the
  generator. AArch64 keeps x18 (the platform register) untouched.
- `--nat` Windows uses the x86-64 convention above; callbacks and the
  vectored exception handler also keep rdi, rsi and xmm6–xmm15, which
  Windows requires.
- **Calls to C** (CI2, TG15): a call to a C function the dynamic linker
  binds goes through a stub per import and signature that moves the
  arguments to System V (rdi, rsi, rdx, rcx, r8, r9; xmm0–7), Win64
  (`--nat` Windows, IAT), AAPCS64 (Apple's stack packing on macOS) or
  RISC-V lp64d. `FID_NAT_OFF=ldyn` turns the imports off.
- **Program functions handed to C** (BG166, L6C): the call passes an entry
  adapter (`ng_cbx_adapter_x64` / `_risc`) that takes C's arguments, calls
  the function with a null `__env` and returns in C's result register. A
  function with a hidden result pointer gets none. `FID_NAT_OFF=cbadapt`.
- Register details: [register-allocation.md](register-allocation.md),
  [machine-layer.md](machine-layer.md).

### WASM (`fid wasm`)

Every function takes and returns `i64`s: its IR parameters (`sret` first,
then `__env`) and one result (0 for `void`). Floats travel as their bits.
Allocas live on a stack in linear memory (global 0 is its pointer); a
function pointer is a table index. Builtins run the runtime's `pert_*`
with a null `__env`, as on the native targets. See [wasi.md](cross-compilation.md).

### Thumb-2 (Cortex-M, `nat_thumb.fd`)

A 64-bit IR value is a register pair (low, high); a pointer is its 32-bit
address with 0 above. Every argument goes in an 8-byte slot of the
caller's outgoing area at `[sp + 8k]`; the result comes back in r0:r1;
every function saves r4–r8 and lr; r12 is scratch. See
[cortex-m.md](cross-compilation.md).

## 6. Tail calls

Three mechanisms turn `return f(..)` into a jump.

1. **The IR's loop** (OP13, every backend that runs the IR optimizer):
   `iro_tailcalls` turns a self-recursive call in tail position (its only
   use the return) into a jump to the function's start.
   `FID_IROPT_OFF=tailcall`.
2. **pe_ir** (OP13): a sibling call to a Fides function with every argument
   in a register (at most four) becomes restore registers, drop the frame,
   `jmp`, when nothing points into the frame (`peir_frame_escapes`) and the
   function wipes nothing. `peir_tail_via_slot` also finds the shape an
   inlined `return g(x)` leaves (store to a result slot, then return of
   it). `FID_PE_OFF=tail`.
3. **nat_ir** (OP13, MI28): after allocation, a call in tail position
   (`ng_tail_at`: only moves, constants, labels and jumps to an epilogue,
   the result still in the result register) to a compiled Fides function
   that returns in one register becomes the epilogue and a jump
   (`ng_epilogue_tail`). This covers sibling and mutual recursion too.
   `FID_NAT_OFF=tailcall` turns it off.

### When nat_ir jumps

All of these must hold:

- the function is not `@constant_time`, and does not wipe its registers on
  return (a secret function, LF20) (`ng_tail_fn_ok`);
- **stack arguments fit** (`ng_tail_stack_ok`): each outgoing stack slot
  (`MO_STOUT`) has an index below the number of stack parameters this
  function received, and no `MO_LDIN` follows the first of them. The
  stores then go to this function's own incoming area (`ng_st_incoming`),
  where the callee, entered with the same stack pointer, reads them. A
  callee needing more stack arguments than the caller was given stays a
  call (`few` / `many` in `tests/bootstrap/test_machine_tailcall_stack.fd`);
- **no argument carries this frame's address** (`ng_tail_taint`).

### Frame addresses (MI28)

A struct local passed by reference, a struct result slot, a spawn's
argument block: each is an `MO_SLOTADDR`. After a jump the frame is the
callee's, so such an address must not reach it. The decision is per call:

- **The analysis** (`ng_ft_run`, mode 0) follows frame addresses from
  `MO_SLOTADDR` (and reads of the stack or frame register) through every
  operation that computes a register from registers: virtual registers for
  the whole function, physical ones forward over the blocks (a call
  clobbers the caller-saved, argument and result registers). A load gives
  a clean value. A call that receives a frame address (in a register its
  argument window sets, or an `MO_STOUT`) stays a call.
- **Escapes.** A frame address stored to memory (`MO_STORE`, `MO_STX`,
  `MO_STSLOT`, `MO_ALUMST`, a vector splat) or handed to a callee that may
  keep or return it marks every call of the function.
- **Callee summaries** (`ng_ft_settle`, `ng_ft_run` mode 1): a callee is
  clean when nothing derived from its arguments is stored, returned or
  passed to a callee that is not clean; reading through an argument is
  fine (`fn len(t: &S) -> i64`). The least fixed point over the callees
  reached, once per build, kept by label; a group past 64 functions or 32
  rounds counts as escaping. Indirect calls, imports, runtime stubs and
  primitives are not clean.
- **Why loads are clean**: a frame address is in memory only if this
  function or a callee stored it, and both are escapes. References are
  second-class (reference.md "Escape rules", `compiler/escape.fd`): one may be
  returned only from a reference parameter, which a summary sees.
- **Function cache** (SP20): each cache entry keeps the function's summary
  (`nc_note_ft`) and the summaries it read (`dep_ft`); `ng_ft_esc_map`
  seeds summaries from replayed callees; `nc_deps_ok` / `nc_ft_hold` drop a
  replay whose summaries changed (`nc_give_up_callers`). A summary group
  past the 64/32 limit can give other (still correct) jumps with the cache
  than without. Check: `tests/nattools/sp20_fncache_tail_check.sh`.
- Functions over 40,000 MIR operations are not analysed (every call
  marked).
- `FID_NAT_OFF=tailframe`: the old rule, no jumps at all in a function with
  an `MO_SLOTADDR`.

```fid
struct Acc { a: i64, b: i64, c: i64 }

fn acc_sum(t: &Acc, d: i64) -> i64 {          // clean: only reads t
    if d <= 0 { return t.a + t.b * 2 + t.c * 3; }
    return acc_sum(t, d - 1) + 1;
}

fn walk(n: i64, total: i64) -> i64 {
    if n == 0 { return total; }
    var t: Acc = Acc { a: n % 7, b: n % 5, c: 1 };
    return walk(n - 1, total + acc_sum(&t, 1));  // a jump: passes numbers
}

fn peek(n: i64) -> i64 {
    var t: Acc = Acc { a: n, b: n + 1, c: n + 2 };
    return acc_sum(&t, 2);                       // a call: passes &t
}
```

`walk` runs three million levels deep in one frame even with
`FID_IROPT_OFF=tailcall`, and so does mutual recursion, which the IR's loop
never covered.

### Tests

- Stack arguments: `tests/bootstrap/test_machine_tailcall_stack.fd`,
  `tests/nattools/tailcall_deep.fd` (`tests/nattools/machine_batch4_check.sh`).
- Frame addresses: `tests/bootstrap/test_machine_tailcall_frame.fd`,
  `tests/nattools/tailcall_frame_deep.fd`
  (`tests/nattools/machine_tailcall_frame_check.sh`, which also builds with
  `FID_NAT_OFF=tailframe` and `tailcall` and expects the deep test to
  overflow without the jumps).

# Language extras

> Merged Dec 29, 2026 (docs consolidation) from three single-feature pages:
> `variadic-packs.md`, `simd-annotation.md` and `comptime-splice.md`. Each
> former page is one section below; older documents citing those names mean
> the section here. The canonical rules are in [reference.md](reference.md);
> where this file and reference.md disagree, reference.md is right.

## Variadic packs (comptime tuples)

A variadic parameter whose type is a type parameter that types
nothing else is a *pack*: each argument keeps its own type.

```fid
fn show_all<T>(label: str, ...xs: T) -> str {
    var out: str = label + " (" + int_to_str(xs.len()) + "):";
    for x in xs {
        out = out + " " + describe(x);   // describe's overload for x's type
    }
    return out;
}

show_all("mixed", 1, "two", true)
```

A variadic parameter of a concrete type (`...ns: i64`) is not a pack: its
arguments are packed into a `Vec<i64>` at run time.

### How it is compiled

Before type checking (compiler/mono.fd, section "L8E: variadic packs",
called from `mono_desugar_variadics`):

- A call with `m` arguments after the fixed ones calls the clone
  `show_all__pack<m>`, whose pack is `m` parameters `xs__0: T__0` ..
  `xs__<m-1>: T__<m-1>`. Ordinary monomorphization then makes one instance
  per call shape (the argument types).
- In the clone's body:

| Written | Becomes |
|---|---|
| `xs.len()` | the constant `m` |
| `xs.get(K)`, `K` a literal below `m` | `xs__K` |
| `for x in xs { B }` | `B` once per element, `x` bound to `xs__k`, `T` read as `T__k` |
| `f(.., xs)`, `f` a pack or a Vec variadic function | `f(.., xs__0, .., xs__<m-1>)` |

- `break` and `continue` of an unrolled `for x in xs` act as in a loop
  (`mono_pack_unroll_jumps`): each copy runs in a one-pass loop
  `for __pk_once_N in 0..1`, so `continue` ends that copy; `break` also sets
  a flag `__pk_brk_N` that skips the copies after it. A `break` of a loop
  inside the body stays that loop's.
- Any other use of `xs` (`xs.get(i)` with a variable `i`, `xs[i]`, `xs`
  passed to an ordinary parameter) is an error, since the elements have no
  single type:

```
Type error (in 'pick'): the pack 'xs' (`...xs: T`) has no single type: its elements each have their own.
```

### Limits

- Packs on methods, and calls of a pack function with named arguments, are
  not supported (the call is left as written and the checker rejects it).
- A local variable named like the pack inside the pack function's body is
  read as the pack.
- `fid lint` and the no-stdlib build (`--bare`, `--elf`, `--boot`) run `mono_desugar_variadics` but do
  not read its errors; a misused pack there reports `undefined variable`.

Tests: tests/bootstrap/test_variadic_pack.fd, test_variadic_pack_jumps.fd,
test_variadic_pack_forward.fd, test_variadic_pack_index_fail.fd,
test_variadic_pack_forward_fail.fd.

## @simd

`@simd` on a function asks for its loops to be vectorized. It never changes
what the function computes: every path prints the same output, and an
overflow panics where it would without the annotation.

| Path | What `@simd` does |
|------|-------------------|
| `fid run` (interpreter) | nothing: the loops run as written |
| C (`ccompile`, `dump-c`) | `p_simd_add/sub/mul/div/dot/sum/scale` emit `__builtin_ia32_addpd/subpd/mulpd/divpd` under `#if defined(__SSE2__) && defined(__x86_64__)`, two f64 lanes per instruction, with a scalar `#else` fallback; `P_SIMD_FN` attribute also set under GCC (codegen_c.fd) |
| machine layer (`fid emit` for Linux x86-64, AArch64, RISC-V with V, `--nat` Windows, macOS) | the loop vectorizer ([optimization.md](optimization.md#8-loop-vectorization)) takes more loops and unrolls them, below |
| WASM | the loops the machine layer would take get a SIMD128 loop (two i64 or f64 lanes) in front (wasm.fd, "Vector loops") |
| pe_ir (the default Windows `emit`) | nothing: pe_ir does not vectorize |

### The machine layer

compiler/nat_ir.fd, section "OP22: automatic loop vectorization":
`NgVz.simd` (set in `ng_vz_try` from `IrFunction.is_simd`),
`ng_vz_simd_kind`, `ng_vz_scan`, `ng_vz_guard`, `ng_vz_body`.

Outside `@simd` the vectorizer leaves a loop with a checked i64 `+` or `-`
alone: lanes would wrap where the scalar loop panics. In a `@simd` function
it also takes

- a checked i64 `+` or `-` whose operands are element reads `v.get(i)` /
  `v[i]` or invariants (`c[i] = a[i] + b[i]`, `v[i] = v[i] - k`);
- a checked `s = s + v.get(i)` reduction into an i64 local,

and proves before the vector loop, at run time, that none can overflow
(`ng_vz_guard`): each invariant operand is in [-2^31, 2^31); for the
reduction, `s` starts in [-2^61, 2^61) and fewer than 2^30 iterations are
left; a vector pre-scan of each Vec that feeds one of them finds every
element in [-2^31, 2^31). Then every sum or difference of two operands stays
within 2^32 and any sum of the reduction's elements within 2^62, so the
wrapping vector operations give exactly what the checked ones would. When a
check fails the vector loop is skipped and the loop runs as written,
panicking on the same element with the same elements written before it
(tests/nattools/simd_ovf_*.fd). The pre-scan reads what the loop reads: the
loop reads each element at index `i` only, before it writes it.

The vector loop of a `@simd` function is unrolled twice (two vectors a
trip, then one, then the scalar tail).

Not taken, also under `@simd`: an `f64` sum (lanes change the rounding, and
the C path does not reassociate either), an i64 `*` (no 64-bit vector
multiply before AVX-512), a checked `+` of computed lanes
(`s = s + (a[i] ^ b[i])`), loops with `if`, `Vec_push`, or the counter in
the arithmetic. So the four loops of tests/bootstrap/test_simd_annotation.fd
stay scalar natively; test_simd_native.fd has the ones that are taken.

### Switches and dump

- `FID_NAT_OFF=vzsimd`: `@simd` changes nothing on the machine layer.
- `FID_NAT_OFF=vzunroll`: the relaxations stay, the unrolling goes.
- `FID_NAT_OFF=vectorize`: no loop is vectorized.
- `fid emit --stats` (or `FID_NAT_ON=vzdump`): the `[vectorize]` line of a
  `@simd` loop ends with what `@simd` added:

  ```
  [vectorize] sum_i: bb1 vectorized: 16-byte vectors (2 lanes), 1 reads, 0 writes, 0 splats, reduction +, @simd: 1 checked (pre-scan of 1 Vecs, 0 invariants), unrolled x2
  [vectorize] sum_plain: bb1 not vectorized: a reduction other than ^ | & or a wrapping +
  ```

### Tests

- tests/bootstrap/test_simd_annotation.fd: four `@simd` functions, the same
  output on every path.
- tests/bootstrap/test_simd_native.fd: the loops `@simd` lets in, the same
  loop without `@simd`, an `f64` sum; lengths 0..9, 33 and 1001; elements
  and an invariant past 2^31 (the pre-scan skips the vector loop).
- tests/nattools/simd_native_check.sh `<fid> [runs]`: run and ccompile of
  both; FID_VERIFY=1 builds for SSE2, AVX2, NEON, RVV and `--nat`; the
  `[vectorize]` lines; 4 `vld` in sum_i's MIR (2 with `vzunroll` off); the
  images' output with `vzsimd` and `vzunroll` off; the overflow programs;
  the speed of tests/nattools/simd_bench.fd. Its timings are not recorded in
  [benchmarks.md](../benchmarks.md) yet.

### Not done

AVX2 for a loop with a reduction (lane extraction reads lanes 0 and 1 only),
`f64` reductions under a flag that allows reassociation, an i64 `*`, checked
operations on computed lanes, a runtime-dispatched AVX2 path without
`--cpu`; pe_ir and the interpreter ignore `@simd`.

## Expressions written at compile time: `comptime splice` and `gensym`

`comptime gen { }` adds
declarations; `comptime splice { }` writes an expression in place. Together
with `gensym` they cover what hygienic macros are used for, without a second
language: the code that writes code is ordinary comptime Fid.

### `comptime splice { block }`

An expression. The block runs inside the compiler (the comptime evaluator,
`compiler/comptime_eval.fd`) and returns the expression's source text as a
string; that text, parsed as exactly one expression, takes the splice's
place before type checking. Everything after that (type checking, borrow
checking, lowering) sees only the generated expression.

```fid
comptime fn sum_upto(n: i64) -> str {
    var s: str = "0";
    var i: i64 = 1;
    while i <= n {
        s = s + " + " + int_to_str(i);
        i = i + 1;
    }
    return s;
}

fn main() -> i64 {
    println(comptime splice { return sum_upto(4); });   // 0 + 1 + 2 + 3 + 4
    val n = 3;
    println(comptime splice { return "n * " + int_to_str(2); });   // 6
    comptime splice { return "println(5)"; };          // as a statement
    return 0;
}
```

- Where: the statements and expressions of a function or a method (impl
  blocks, trait impls) and a constant's initializer. A splice inside a
  closure or a trait's default method is not expanded; the type checker
  reports it (`this comptime splice { } was not expanded`).
- The text may hold another splice; it is expanded too, to a depth of 16.
- Errors, each naming the splice's line: the block cannot run at compile time
  (I/O, an unknown function, ...); the block returns something other than a
  string (`test_frontend_comptime_splice_value_fail.fd`); the text is not one
  expression (`test_frontend_comptime_splice_fail.fd`). Unlike
  `comptime <expr>`, a splice never falls back to running when the program
  does: there is nothing to run.
- The generated tokens count lines from the splice's line, so a type error
  inside the generated expression points at the splice. Generated tokens use
  the program's stated edition (or its default when none is stated), including
  CN57 precedence/cast grouping and CN71 edition keywords.

#### The call form: `comptime splice make(args)`

What a macro call in an expression does: `comptime splice` followed by a
call of a `comptime fn` that returns source text is the splice
`comptime splice { return make(args); }`. The arguments are evaluated at
compile time too, and the result is type-checked where it stands (a str
spliced where an i64 is wanted is the ordinary type error,
`test_frontend_comptime_splice_type_fail.fd`).

```fid
comptime fn square_of(e: str) -> str {
    val t = gensym("sq");
    return "{ val " + t + " = " + e + "; " + t + " * " + t + " }";
}

fn main() -> i64 {
    val x = 4;
    println(comptime splice square_of("x + 1"));       // 25
    println(comptime splice square_of("3") + 1);       // 10: the splice is the call only
    return 0;
}
```

`comptime splice(x)` (the word followed by `(`) stays a `comptime` call of
a function named `splice`. Tests: `test_frontend_comptime_splice_call.fd`,
`test_frontend_comptime_splice_call_fail.fd`.

Implementation: `parser.fd` `parse_comptime_expr` makes the call
`__comptime_splice(ComptimeBlock(block), line)` and sets
`parser_saw_splice()`; `comptime_eval.fd` `process_gen` then runs
`ct_expand_splices` (only when a splice was parsed, and only on bodies that
hold comptime nodes), `ct_expand_splice` evaluates the block and parses the
text with `parser.fd` `parse_expression_source_edition`.

### Hygiene: `gensym(prefix)`

`gensym("t")` gives a name no declaration of the program uses and no earlier
`gensym` gave (`t__gs1`, `t__gs2`, ...; `comptime_eval.fd` `ct_gensym`).
Generated code names what it introduces with it, so it cannot capture or
shadow the caller's names:

```fid
comptime fn offset_by_100(e: str) -> str {
    val t = gensym("t");
    return "{ val " + t + " = 100; " + t + " + " + e + " }";
}

fn main() -> i64 {
    val t = 7;
    println(comptime splice { return offset_by_100("t"); });   // 107, not 200
    return 0;
}
```

A name the generated text spells out (`e` above, the caller's `t`) means
that name where the splice stands: that is the point of writing it.

`gensym` is compile-time code's: it is known in `comptime gen` and
`comptime splice` blocks, in `comptime { }` and `comptime e`, and in the body
of a `comptime fn` (the type checker treats that body as compile-time code,
`typechecker.fd`; `test_frontend_gensym_comptime_fn.fd`). An ordinary
function calling it is an error (`test_frontend_gensym_runtime_fail.fd`). A
`comptime fn` the program calls when it runs (arguments not known before)
gets a fresh string from each call, `<prefix>__gsr<n>` (`lower.fd`
`Lowerer_lower_gensym_rt`): nothing is declared at run time, so there is
nothing for it to avoid. A function of the program's own named `gensym` wins
over the builtin everywhere.

### `==` on generated types

A struct or enum that `comptime gen` creates compares by content with `==`,
as a declared one does. `compiler.fd` synthesizes `__eq_<T>` for declared
types (`synthesize_enum_eq` / `synthesize_struct_eq`) before `process_gen`
runs; `process_gen` makes the same helpers for the types it adds
(`comptime_eval.fd` `ct_gen_synth_eq`: field by field for a struct, Vec
fields through `Vec_eq_words` / `Vec_eq_strs`; tag and payload for an enum;
generic types skipped; a `__eq_<T>` the program writes wins). Test:
`test_frontend_gen_eq.fd`.

### Tests

| Test | Checks |
|------|--------|
| `test_frontend_comptime_splice.fd` | splices in calls, statements, an impl method, a constant; nested splice; gensym hygiene; run-time gensym |
| `test_frontend_comptime_splice_call.fd` | `comptime splice make(args)`: compile-time arguments, gensym hygiene, in a method; `comptime splice(x)` still a call |
| `test_frontend_comptime_splice_call_fail.fd` | a call form whose text is not one expression |
| `test_frontend_comptime_splice_type_fail.fd` | a spliced expression is type-checked in place |
| `test_frontend_comptime_splice_fail.fd` | text that is not one expression |
| `test_frontend_comptime_splice_value_fail.fd` | a block that returns no string |
| `test_frontend_gensym_comptime_fn.fd` | gensym in a `comptime fn` used by gen blocks |
| `test_frontend_gensym_runtime_fail.fd` | gensym outside compile-time code |
| `test_frontend_gen_eq.fd` | `==` / `!=` on a generated struct and enum |
| `test_frontend_gensym.fd` | gensym in a gen block, generated enums/consts/impls |


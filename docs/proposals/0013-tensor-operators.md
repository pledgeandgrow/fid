# 0013: Operators on tensors, shapes in types, `grad_of`

- **Status:** accepted and built (Dec 18) for the parts under "Change".
- **Decision:** taken Dec 18 by the maintainer for aiml-roadmap AI9: the
  full set of arithmetic operators, the ordering comparisons, `+=` and a
  new `@` for the matrix product. AI60 (shapes) and AI69 (`grad_of`) are
  built on the same day and recorded here because they share the syntax.

## Problem

Every tensor operation was a function call. A linear layer read
`add(matmul(x, w), b)`, and a mistake in the shapes showed at run time, in
the middle of a training run:

```fides
val h: Tensor = add(matmul(x, w), b);     // [B, D] by [F, D]: a panic, later
```

A gradient existed only as a block written around the code that computes
the loss (`grad(x) { ... backward(loss); }`), so it could not be passed to
an optimizer or stored.

## Change

**Operators.** A value of a struct type, or of the builtin `Tensor`, takes
an operator from a method of its type:

| Written | Calls | Notes |
|---|---|---|
| `a + b`, `a - b`, `a * b`, `a / b`, `a % b` | `a.add(b)`, `sub`, `mul`, `div`, `rem` | existed for structs (CL10) |
| `a + k` with `k` a number, where `add` takes the type itself | `a.add_scalar(k)` (`sub_scalar`, `mul_scalar`, `div_scalar`) | new |
| `k + a` with `k` not a struct | `a.radd(k)` (`rsub`, `rmul`, `rdiv`, `rrem`) | existed |
| `-a` | `a.neg()` | new |
| `a < b`, `a <= b`, `a > b`, `a >= b` | `a.lt(b)`, `le`, `gt`, `ge` | new; the result has the method's type |
| `a @ b` | `a.matmul(b)` | new operator |
| `a += b` (and `-=`, `*=`, `/=`, `%=`) | `a = a + b` | existed for structs, now for `Tensor` |

`@` has the precedence of `*` and associates to the left. It stands on the
line of its left operand: an `@` that starts a line opens an annotation, as
before. `==` and `!=` keep their meaning (two values are equal or not); they
are never element-wise.

`stdlib/tensor.fd` gives `Tensor` these methods in an `impl Tensor` block.
`+ - * /` and the comparisons work element by element and broadcast:
shapes are aligned from the right and each pair of dimensions must be
equal, or one of them 1. A comparison gives a tensor of 1.0 and 0.0.
`a @ b` multiplies `[.., M, K]` by `[K, N]`. Tensor elements are `f64`, so
these operators follow float arithmetic: nothing traps, an overflow is an
infinity. The checked integer arithmetic of the language is unchanged.

**Shapes.** `Tensor<f32, [B, T, D]>` already parsed. Its dimensions are now
checked (`compiler/shapecheck.fd`): a dimension is an integer, the name of
an integer constant, or a name that stands for one size throughout a
function's signature. A call binds each name to the argument's size; `@`,
`matmul`, the arithmetic operators and `transpose` have shape rules; a
plain `Tensor` is dynamic and is checked at run time as before.

**`grad_of`.** `grad_of(f)` is the gradient of `f` with respect to its
first parameter, `grad_of(f, k)` with respect to parameter `k`: a function
of f's parameters that returns a `Tensor`. `f` is a function of the file
or a closure (`fn(x: Tensor) -> f64 { .. }`) bound by `val` in the same function; the result is a value to
store, pass and call.

## What it breaks

Nothing that compiled. `a + b` on two tensors, `-a`, `a < b` and `a @ b`
were type errors. A struct with a method named `neg`, `lt`, `le`, `gt` or
`ge` now answers `-a` and the comparisons, which were errors on a struct.
A function named `grad_of` in a program is shadowed by the form: no
standard-library module defines one.

## Alternatives

- **Traits (`Add`, `Mul`, ...) instead of method names.** The existing rule
  for structs (CL10) goes by method name, and a second mechanism for the
  same operators would leave two. A capability per operator can be added
  later over the same methods.
- **No `@`; `matmul(a, w)` only.** Rejected by the decision: the product is
  the most frequent operation of the domain, and `*` must stay
  element-wise to match the other operators.
- **Shapes as const generics (`Tensor<f32, B, T, D>`).** The rank would be
  fixed by the type's parameter list, and broadcasting needs shapes of
  several ranks in one rule.
- **A new binary operator in the AST for `@`.** `BinOp` is shared with the
  IR, so every backend would need an arm for an operator that never
  reaches it. The parser writes the method call instead.

## Implementation

- `compiler/parser.fd`: `@` in `pd_binary` (the method call `matmul`);
  `grad_of` in the primary expression (`pd_grad_of`, `pd_grad_functions`).
- `compiler/typechecker.fd`: `tc_tensor_name`, `tc_cmp_method`,
  `TypeChecker_operator_owner`; the scalar form in
  `TypeChecker_check_struct_operator`.
- `compiler/lower.fd`: `lw_op_owner`, `lw_cmp_method`, plan 4 of
  `Lowerer_binop_plan`.
- `compiler/shapecheck.fd`: the shape rules; called from `compiler.fd`
  after the secrecy check.
- `compiler/fmt.fd`: `fmt_at_is_binary` spaces `a @ b` as an operator.
- `stdlib/tensor.fd`: `impl Tensor`, `broadcast_shape`.
- Tests: `tests/conformance/s4_2_tensor_*.fd`, `s3_2_shape_*.fd`,
  `tests/bootstrap/test_grad_of.fd`.
- No flag: the forms were errors before.

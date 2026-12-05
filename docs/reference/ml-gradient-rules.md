# Gradient rules (aiml-roadmap AI66)

`stdlib/grad_rules.fd` holds a backward rule (a vector-Jacobian product)
for each operation of the training set. Each operation `<op>` has a
forward function `gr_<op>_fwd` and a backward function `gr_<op>_vjp`; the
backward function takes the forward's inputs (or the part of them the
rule needs) and `g`, the gradient of a scalar loss with respect to the
forward output, and returns the gradient of that loss with respect to each
differentiable input, as torch.autograd does. An operation with two or
three differentiable inputs returns a `GrGrad2 { a, b }` or
`GrGrad3 { a, b, c }` in the order of the forward function's arguments.

All values are flat `Vec<f64>` in row-major order with the shapes passed
as `Vec<i64>`. Integer inputs (indices, targets) get no gradient. The
definitions are PyTorch's.

The runtime tape of `grad { } / backward()` (compiler/interp.fd and
compiler/codegen_c.fd) still has its nine primitives (add, sub, mul,
matmul, scale, relu, sigmoid, sum, mean); wiring these rules into it is
the compiler half of AI66 and is not done yet.

## The rules

Notation: `g` is the upstream gradient, `y` the forward output, `⊙` the
elementwise product, sums along the axis named in the row.

| Operation | Forward (`gr_<op>_fwd`) | Backward (`gr_<op>_vjp`) |
|---|---|---|
| exp | `y = exp(x)` | `dx = g ⊙ exp(x)` |
| log | `y = ln x` | `dx = g / x` |
| sqrt | `y = √x` | `dx = g / (2√x)` |
| tanh | `y = tanh x` | `dx = g ⊙ (1 − tanh²x)` |
| gelu (exact) | `y = x Φ(x)` | `dx = g ⊙ (Φ(x) + x φ(x))`, Φ/φ the standard normal CDF/density |
| silu | `y = x σ(x)` | `dx = g ⊙ σ(x)(1 + x(1 − σ(x)))` |
| pow | `y = aᵇ` (same shapes) | `da = g ⊙ b aᵇ⁻¹` (0 where b = 0); `db = g ⊙ aᵇ ln a` (0 where a = 0, b ≥ 0) |
| softmax (axis) | `y = exp(x − max) / Σ exp(x − max)` | `dx = y ⊙ (g − Σₖ gₖ yₖ)` |
| sum (axis) | `y = Σₖ xₖ`, axis removed | `dx = g` copied along the axis |
| mean (axis) | `y = (1/n) Σₖ xₖ` | `dx = g / n` copied along the axis |
| concat (axis) | `y = [a, b]` along the axis | `da, db` = the two parts of g |
| slice | `y = x[start : start + size·step : step]` per axis | `dx` = g at the sliced places, 0 elsewhere |
| pad (constant) | `y` = x with `before`/`after` values per axis | `dx` = the part of g over x |
| gather (axis) | `y[p] = x[p with p_axis = index[p]]` | `dx[p with p_axis = index[p]] += g[p]` |
| scatter (axis) | `y` = x with `y[p with p_axis = index[p]] = src[p]` | `dx = g` with the written places zeroed; `dsrc[p] = g[p with p_axis = index[p]]` (no repeated targets) |
| scatter_add (axis) | `y` = x with `src[p]` added at `p with p_axis = index[p]` | `dx = g`; `dsrc = gather(g, index)` |
| transpose / permute | `y = x.permute(perm)` | `dx = g.permute(perm⁻¹)` |
| reshape | same values, new shape | `dx = g` reshaped back |
| broadcast | `y` = x repeated to `out_shape` (NumPy rule) | `dx = gr_unbroadcast(g)`: g summed over the added axes and the size-1 axes |
| layer norm (last axis, d) | `x̂ = (x − μ)/√(σ² + ε)`, `y = γ x̂ + β` | `dx = (1/√(σ²+ε)) (ĝ − mean(ĝ) − x̂ mean(ĝ x̂))`, `ĝ = g γ`; `dγ = Σ_rows g x̂`; `dβ = Σ_rows g` |
| batch norm (training, per channel over n and the spatial axes) | as layer norm, the group a channel | as layer norm, the means over the channel's n·s values; `dγ`, `dβ` per channel |
| embedding | `y[i] = table[idx[i]]` | `dtable[idx[i]] += g[i]` |
| cross-entropy from logits (mean) | `L = (1/n) Σᵣ (logsumexp(zᵣ) − zᵣ[tᵣ])` | `dz = (g/n)(softmax(zᵣ) − onehot(tᵣ))` |
| conv2d (NCHW; stride, padding, dilation, groups) | `stdlib/conv.fd cv_conv2d` | `dx`: g spread back through the kernel (the transposed convolution); `dw[oc, ic, i, j] = Σ g[b, oc, oy, ox] x[b, ic, oy·s − p + i·d, …]`; `db = Σ g` over batch and positions |
| max_pool2d (NCHW) | `cv_max_pool2d` | each output's g goes to its window's maximum (the first of equal maxima, as the forward picks it) |
| avg_pool2d (NCHW, count_include_pad either way) | `cv_avg_pool2d` | each output's g divided by its window's divisor (torch's) and spread over the window's inputs |

`gr_unbroadcast(g, out_shape, shape)` is the step every broadcasting binary
operation ends its backward pass with, on each operand; `gr_broadcast_vjp`
is the same function under the module's naming.

## Checks

`tests/ml/test_grad_rules.fd` packs each operation's differentiable
inputs into one vector p and checks:

- the rule against central finite differences in f64,
  `(L(p + h eⱼ) − L(p − h eⱼ)) / 2h` with `L = Σ g ⊙ y`, h = 1e-5, every
  component within 1e-5, at `GR_POINTS` seeded random points per operation
  (default 100);
- the output and the rule against torch.autograd in float64 within 1e-9,
  three points per operation, from `tests/ml/oracle/grad_rules.json`
  (written by `tests/ml/oracle/gen_grad_rules.py`).

```bash
build/r11/fid.exe run tests/ml/test_grad_rules.fd               # 100 points
GR_POINTS=10 build/r11/fid.exe run tests/ml/test_grad_rules.fd  # quicker
BACKENDS=ccompile bash tests/ml/check.sh grad_rules
python tests/ml/oracle/gen_grad_rules.py                          # regenerate the oracle
```

## Not here

conv2d and pooling in NHWC (transpose to NCHW first), the transposed
convolution's own gradient, max pooling's tie rule beyond "the first
maximum", the running statistics of batch norm, scatter with repeated
targets (torch leaves it unspecified), and second derivatives.

# Printing tensors (`stdlib/tensor.fd`, aiml-roadmap AI56)

A tensor prints as PyTorch prints a float64 tensor (`str(t)` with torch's
default print options), with two changes to the suffixes:

- the dtype is written `dtype=f64` (torch: `dtype=torch.float64`), and it
  is always printed;
- `shape=(d0, d1, ...)` comes before it, always (Python's tuple text:
  `()` for a 0-d tensor, `(5,)` for a 1-d one). It takes the place of the
  `size=(...)` torch prints for an empty tensor that is not 1-d and when
  `edgeitems` is 0.

```
tensor([[1., 2.],
        [3., 4.]], shape=(2, 2), dtype=f64)
tensor([ 1.5000e+09, -2.0000e+10,  3.0000e+08], shape=(3,), dtype=f64)
tensor([[-0.4123,  0.9813, -0.3425,  ..., -1.3091, -1.3109,  0.8257],
        ...,
        [ 0.9258, -0.3079, -0.2806,  ..., -0.9809, -1.9150,  0.4675]],
       shape=(40, 40), dtype=f64)
tensor([], shape=(2, 0), dtype=f64)
tensor(3.2500, shape=(), dtype=f64)
```

`print(t)`, `println(t)`, `f"{t}"` and `f"{t:>40}"` of a `Tensor` call
`__tensor_fmt(t)` when the program imports `tensor` (`use tensor;`), so
they print this text (compiler/lower.fd; a compiler older than that change
prints `p_tensor_to_str`'s text, and `tensor::to_str` still does).

## Functions

| Function | What |
|---|---|
| `__tensor_fmt(t: Tensor) -> str` | the text with the current options (what `print` and f-strings use) |
| `tensor_format(t: Tensor, precision: i64, threshold: i64, edgeitems: i64, linewidth: i64, sci_mode: i64) -> str` | the text with these options; the current ones are not changed |
| `tensor_set_printoptions(precision: i64, threshold: i64, edgeitems: i64, linewidth: i64, sci_mode: i64)` | sets the current options (`torch.set_printoptions`) |
| `tensor_reset_printoptions()` | back to the defaults (`profile="default"`) |
| `tensor_printoptions() -> Vec<i64>` | the current options: `[precision, threshold, edgeitems, linewidth, sci_mode]` |
| `tensor_fmt_fixed(v: f64, p: i64) -> str` | Python's `format(v, ".{p}f")` |
| `tensor_fmt_sci(v: f64, p: i64) -> str` | Python's `format(v, ".{p}e")` |

The options, with torch's defaults:

| Option | Default | Meaning |
|---|---|---|
| `precision` | 4 | digits after the point (a negative value counts as 0) |
| `threshold` | 1000 | a tensor of more elements than this is summarized |
| `edgeitems` | 3 | elements kept at each end of each summarized axis (a negative value counts as 0) |
| `linewidth` | 80 | where rows wrap and where the suffixes go to a new line |
| `sci_mode` | `TENSOR_SCI_AUTO` (0) | `TENSOR_SCI_ON` (1) always scientific, `TENSOR_SCI_OFF` (2) never |

The options are module state of `tensor` (one set per program, not per
thread).

## The rules (torch/_tensor_str.py, ported)

The formatter looks at the elements the print shows (all of them, or the
edges of a summarized tensor, `get_summarized_data`), and of those only
the finite nonzero ones:

- **Integer mode**: every such value is integral. Values print with no
  digits after the point and a trailing `.` (`1.`, `-12.`, `-0.`); `nan`,
  `inf` and `-inf` print without it.
- **Scientific mode** (when `sci_mode` is auto): the largest |value|
  divided by the smallest is more than 1000, or the largest is more than
  1e8, or the smallest is less than 1e-4. Then every value prints as
  `{:.{precision}e}` (`1.5000e+09`; an exponent has at least two digits).
  Integer mode and scientific mode together print in scientific notation.
- Otherwise every value prints as `{:.{precision}f}`.
- **One width** for every element: the longest text among those values
  (in integer mode, plus one for the `.`); each element is right-aligned
  to it. With no finite nonzero value (all zeros, all nan/inf) the tensor
  is in integer mode, not scientific, width 1.
- **Rows wrap** at `linewidth`: a row holds
  `max(1, floor((linewidth - indent) / (width + 2)))` elements, where
  `indent` is 7 (`tensor(`) plus one per enclosing `[`; a continuation
  line is indented by `indent + 1`.
- **Summaries**: when the tensor has more than `threshold` elements, each
  axis longer than `2 * edgeitems` keeps its first and last `edgeitems`
  entries with `...` between them (` ...` as an element of the last axis,
  `...` as a row of an outer axis). With `edgeitems` 0 the last axis prints
  as `[...]`.
- **Nesting**: sub-tensors of an n-d tensor are separated by `,`, then
  `n - 1` newlines (one blank line between matrices of a 3-d tensor, two
  between blocks of a 4-d one), then the indent.
- **Empty tensors** print `[]`; a 0-d tensor prints its one value.
- **Suffixes** (`_add_suffixes`): each suffix goes on the same line after
  `, ` unless that line would then be longer than `linewidth` (counted as
  torch counts it: the length of the last line plus 2, plus the suffix
  and its `, `), in which case it goes on a new line indented by 7.

Numbers are formatted from the exact decimal value of the f64 (a big
integer of `m * 5^k` or `m * 2^k`), rounded half to even, as Python's
`format` does: `2.675` is `2.67` at two digits (the double is
2.67499999...), `0.25` is `0.2` at one. So the text is the same on every
backend and does not depend on the C library's `printf`. A NaN prints as
`nan` whatever its sign bit, as in Python; `-0.0` keeps its sign
(`-0.0000`, `-0.`).

## Tests

`tests/ml/test_tensor_print.fd` checks the text of 30 tensors against
`tests/ml/oracle/tensor_print.json`, which
`tests/ml/oracle/gen_tensor_print.py` writes with torch's own
`_tensor_str` and `_add_suffixes` (and checks that with torch's suffixes
they give exactly `str(t)`): 1-d to 4-d, integer mode, mixed signs and
`-0.0`, scientific mode chosen for tiny, huge and wide-ranging values and
for 1e-300 / 1e300 / subnormals, nan and inf, rows and suffixes that wrap,
summaries of 1-d, 2-d and 3-d tensors, precision 2 and 8 through
`tensor_set_printoptions`, scientific mode forced on and off, explicit
options (edgeitems 2 and linewidth 40, edgeitems 0, ties at precision 1),
empty tensors (`(0,)`, `(2, 0)`) and a 0-d tensor. It also checks the
number formatting on its own and that the options are reset (42 checks
in all). The three big summarized tensors are stored as a formula
(`gen`) rather than their data, so the oracle stays small and the test
stays quick on `run`.

A 0-d tensor's element is read with `sum(t)`: the C runtime's
`p_tensor_get` and `p_tensor_set` (compiler/codegen_c.fd) return early
for an empty index, so `get(t, [])` is 0 and `set(t, [], x)` does nothing
on `ccompile` (`run` and `emit` are right).
`tests/ml/test_tensor_fstring.fd` checks `print`, `println` and f-strings
of a tensor (it needs a compiler with the `__tensor_fmt` lowering).

## Not ported

torch's printer also handles complex tensors (two formatters), integer
and bool dtypes (no `.`), sparse, quantized, nested and meta tensors,
`grad_fn` and `requires_grad`, and devices. Fides tensors are float64
only, so none of these apply.

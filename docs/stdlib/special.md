[All modules](index.md)

# special -- Fides Documentation

Special functions in one module, for scalars in f64 and f32 and element by
element over a `Tensor` (aiml-roadmap AI11): tanh, sinh, cosh, asinh,
atanh, erf, erfc, erfinv, the gamma family (tgamma, lgamma, digamma and
the sign of gamma), expm1, log1p, exp2, log2, cbrt, hypot, atan2, sigmoid
and gelu (the exact form and the tanh form).

```fides
use special;

val t = special_tanh(0.5);              // 0.46211715726000974
val g = special_gelu_f32(1.0 as f32);   // 0.8413447
val l = special_lgamma(100.0);          // 359.1342053695754
```

The module is pure Fides over the bits of f64 values: it calls no libm
function, so `run`, `ccompile` and `emit` give the same bits. `math.fd`
keeps its own exp, log, sin, cos and pow; special.fd uses only its
`math_sqrt` (IEEE square root) for a first approximation that is then
corrected.

## Names

| Form | Name | Example |
|---|---|---|
| f64 | `special_<f>(x: f64) -> f64` | `special_erf(0.5)` |
| f32 | `special_<f>_f32(x: f32) -> f32` | `special_erf_f32(0.5 as f32)` |
| Tensor, f64 | `special_<f>_tensor(t: Tensor) -> Tensor` | `special_erf_tensor(t)` |
| Tensor, f32 | `special_<f>_tensor_f32(t: Tensor) -> Tensor` | `special_erf_tensor_f32(t)` |

`<f>` is one of `tanh sinh cosh asinh atanh erf erfc erfinv tgamma lgamma
digamma expm1 log1p exp2 log2 cbrt sigmoid gelu gelu_tanh`, and the two
argument functions `special_hypot(x, y)` and `special_atan2(y, x)` (with
`_f32`, and the Tensor forms `special_hypot_tensor(x, y)`,
`special_atan2_tensor(y, x)` over two tensors of one shape; different
shapes panic). `special_gamma_sign(x)` (and `_f32`) is the sign of
gamma(x), so that `special_gamma_sign(x) * exp(special_lgamma(x))` is
gamma(x) where tgamma overflows. The gamma family here is tgamma, lgamma,
digamma and gamma_sign; polygamma, the incomplete gamma functions and
beta are not in it.

A `Tensor` holds f64 values. A Tensor form returns a new tensor of the same
shape and leaves its argument as it was. The `_tensor_f32` forms round
each element to f32, apply the f32 function, and store the f32 result
(exactly, as its f64 widening).

`gelu(x) = x/2 (1 + erf(x/sqrt 2))`; `gelu_tanh(x) = x/2 (1 + tanh(sqrt(2/pi)
(x + 0.044715 x^3)))` with 0.044715 the decimal number (as PyTorch's
`approximate="tanh"` writes it), not its nearest double.

## Accuracy

Every f64 function evaluates in double-double arithmetic (a value is
hi + lo, about 106 bits: two-sum, two-product by Veltkamp's split, no fused
multiply-add) and rounds once at the end. An f32 function widens its
argument, calls the f64 function and rounds the result to f32 (a second
rounding of a value already within about half an ulp of f64, so the f32
error stays within half an f32 ulp plus 2^-29).

`tests/ml/special_ulp.sh` draws 100,000 arguments per function and type
(fixed seeds; uniform over the interesting range, log-uniform magnitudes
down to the subnormals and up to the overflow, and arguments next to 1,
-1, the zeros of lgamma and digamma and the minimum of gamma), runs them
through `fid emit`, and compares with mpmath at 80 digits. The error is
|result - exact| / ulp(exact), ulp(v) = 2^(max(e, emin) - p + 1) for
2^e <= |v| < 2^(e+1). The goal's bound is 1 ulp (2 for the inverse
functions erfinv, asinh, atanh). Measured on Nov 28 2026 (a fid built from
the tree that night, `emit`, Windows x64):

| Function | f64 max ulp | f32 max ulp |
|---|---|---|
| tanh | 0.5000 | 0.5000 |
| sinh | 0.5000 | 0.5000 |
| cosh | 0.5000 | 0.5000 |
| asinh | 0.5000 | 0.5000 |
| atanh | 0.5000 | 0.5000 |
| erf | 0.5000 | 0.5000 |
| erfc | 0.5000 | 0.5000 |
| erfinv | 0.5000 | 0.5000 |
| tgamma | 0.5000 | 0.5000 |
| lgamma | 0.5000 | 0.5000 |
| digamma | 0.5000 | 0.5000 |
| expm1 | 0.5000 | 0.5000 |
| log1p | 0.5000 | 0.5000 |
| exp2 | 0.5000 | 0.5000 |
| log2 | 0.5000 | 0.5000 |
| cbrt | 0.5000 | 0.5000 |
| hypot | 0.5000 | 0.5000 |
| atan2 | 0.5000 | 0.5000 |
| sigmoid | 0.5000 | 0.5000 |
| gelu | 0.5000 | 0.5000 |
| gelu_tanh | 0.5000 | 0.5000 |

(special_ulp.py prints four decimals: every maximum rounds to 0.5000, so
each sampled result is the correctly rounded value or next to a halfway
point between two values of the type.)
The same run checks monotonicity: over the sorted sampled arguments, no
two neighbours' results go against the function's direction on its
monotonic intervals (all functions above but hypot and atan2, which take
two arguments). The in-tree tests (`tests/ml/test_special_*.fd`) also
check consecutive doubles at every point where the method changes.

Known limits, not met by the sampling but true:

- lgamma has a zero in every interval (-n-1, -n); digamma has one zero on
  each negative interval. Near a negative zero both are computed as a
  difference of two values of size 1 (the reflection formula), so the
  relative error grows as the result goes to 0: for a result r the
  absolute error is about 2^-100, so the error passes 1 ulp only when
  |r| < about 2^-47, a few dozen doubles around each such zero (the
  positive zeros of lgamma at 1 and 2 and of digamma at 1.4616... use
  Taylor series there and have no such loss).
- tgamma(x) and digamma(x) for 0 < |x| < 2^-60 return 1/x and -1/x: the
  term -gamma (Euler's constant) is below 2^-60 of the result and can move
  the rounding only next to a tie (error at most 0.5 + 2^-60 ulp).

## NaN and infinity rules

A NaN argument gives a NaN; a NaN result is the quiet NaN
0x7ff8000000000000. The other rules follow C99 Annex F for the functions C
has (all but erfinv, digamma, gamma_sign, sigmoid, gelu and gelu_tanh):

| Function | Rules |
|---|---|
| tanh | tanh(±0) = ±0; tanh(±inf) = ±1 |
| sinh | sinh(±0) = ±0; sinh(±inf) = ±inf; overflow gives ±inf |
| cosh | cosh(±0) = 1; cosh(±inf) = +inf; overflow gives +inf |
| asinh | asinh(±0) = ±0; asinh(±inf) = ±inf |
| atanh | atanh(±0) = ±0; atanh(±1) = ±inf; NaN for \|x\| > 1 |
| erf | erf(±0) = ±0; erf(±inf) = ±1 |
| erfc | erfc(-inf) = 2; erfc(+inf) = +0; erfc(0) = 1 |
| erfinv | erfinv(±0) = ±0; erfinv(±1) = ±inf; NaN for \|x\| > 1 |
| tgamma | tgamma(±0) = ±inf; NaN at the negative integers and at -inf; tgamma(+inf) = +inf; overflow (x > 171.62...) gives +inf; the result is subnormal near -176 and rounds to a zero of gamma's sign below about -178 |
| lgamma | lgamma(±0) = +inf; +inf at the negative integers; lgamma(±inf) = +inf; lgamma(1) = lgamma(2) = +0 |
| gamma_sign | +1 for x > 0 and +0; -1 at -0; for x < 0 not an integer, -1 on (-1, 0), (-3, -2), ... and +1 on (-2, -1), (-4, -3), ...; NaN at the negative integers and at -inf |
| digamma | digamma(+0) = -inf; digamma(-0) = +inf (the limits from each side); NaN at the negative integers and at -inf; digamma(+inf) = +inf |
| expm1 | expm1(±0) = ±0; expm1(+inf) = +inf; expm1(-inf) = -1; overflow gives +inf |
| log1p | log1p(±0) = ±0; log1p(-1) = -inf; NaN for x < -1; log1p(+inf) = +inf |
| exp2 | exp2(±0) = 1; exp2(-inf) = +0; exp2(+inf) = +inf; exact at the integers; overflow gives +inf, underflow +0 |
| log2 | log2(±0) = -inf; log2(1) = +0; NaN for x < 0; log2(+inf) = +inf; exact at the powers of 2 |
| cbrt | cbrt(±0) = ±0; cbrt(±inf) = ±inf; cbrt(y^3) = y when y^3 is a double |
| hypot | +inf when either argument is ±inf, even if the other is NaN; else NaN when either is NaN; hypot(x, ±0) = \|x\| |
| atan2 | atan2(±0, -0) = ±pi; atan2(±0, +0) = ±0; atan2(±0, x < 0) = ±pi; atan2(±0, x > 0) = ±0; atan2(y < 0, ±0) = -pi/2; atan2(y > 0, ±0) = pi/2; atan2(±y, -inf) = ±pi and atan2(±y, +inf) = ±0 for finite y > 0; atan2(±inf, x) = ±pi/2 for finite x; atan2(±inf, -inf) = ±3pi/4; atan2(±inf, +inf) = ±pi/4 |
| sigmoid | sigmoid(±0) = 0.5; sigmoid(+inf) = 1; sigmoid(-inf) = +0 |
| gelu, gelu_tanh | f(±0) = ±0; f(+inf) = +inf; f(-inf) = -0 (and -0 where the result underflows below 0) |

The f32 forms follow the same rules in f32 (overflow and underflow at the
f32 range: tgamma_f32 overflows past about 35.04, for example).

## How each is computed

- exp (inside): x = k ln 2 + r with ln 2 in three parts (the first with 21
  zero low bits, so k * it is exact), r halved 9 times, a Taylor series of
  e^r - 1 to degree 12 and 9 steps of p <- p (2 + p), which keep the
  relative accuracy of e^r - 1 for small r.
- log (inside): x = 2^k m with m in [sqrt(1/2), sqrt 2); log m =
  2 atanh((m - 1)/(m + 1)) by its series; log1p(x) = 2 atanh(x/(2 + x))
  for |x| < 1/4.
- tanh, sinh, cosh from e^x - 1 near 0 and e^x elsewhere; asinh as
  log1p(x + x^2/(1 + sqrt(1 + x^2))) below 1/2, log(x + sqrt(x^2 + 1)) up
  to 2^28 and log(2x) above; atanh as the atanh series up to 1/4 and
  log1p(2x/(1 - x))/2 above.
- erf by the series e^(-x^2) sum 2^n x^(2n+1)/(1 3 5 ... (2n+1)) (no
  cancellation: every term has one sign) below 3; erfc = 1 - erf below 3
  and the continued fraction e^(-x^2)/sqrt(pi) / (x + (1/2)/(x + 1/(x +
  (3/2)/(x + ...)))) above (200 to 40 terms as x grows).
- erfinv by Halley's iteration y <- y - u/(1 + y u), u = (erf(y) - x) /
  erf'(y) (with erfc(y) - (1 - x) above 1/2, so that 1 - x stays exact),
  from Winitzki's approximation; it stops when the step is below 2^-40 of
  y (one more cubic step leaves about 2^-120).
- lgamma: Taylor series around 1 and 2 for |x - 1|, |x - 2| < 1/64 (the
  zeta coefficients); otherwise the argument is shifted up to 25 by the
  product x (x + 1) ... and Stirling's series with 15 Bernoulli terms;
  log(pi / |sin(pi x)|) - lgamma(1 - x) below 0, sin(pi x) computed after
  an exact reduction of x. tgamma = exp(lgamma) with the sign of
  sin(pi x) below 0. digamma: Taylor series around its zero 1.4616...,
  else a shift to 25 and the asymptotic series, and psi(1 - x) -
  pi cot(pi x) below 0.
- exp2(x) = e^(x ln 2) with x ln 2 in double-double; log2 = k + log(m) /
  ln 2.
- cbrt: a first guess from the bits, six Newton steps in double, one
  correction in double-double.
- hypot: both arguments scaled by the same power of 2, x^2 + y^2 exact in
  double-double, its double-double square root.
- atan2: the ratio of the smaller to the larger in double-double, atan by
  atan(k/8) + atan((t - k/8)/(1 + t k/8)) and the series, then the octant.
- sigmoid: 1/(1 + e^-x) for x >= 0, e^x/(1 + e^x) below; gelu as x/2 erfc(-x
  /sqrt 2); gelu_tanh with 1 + tanh(v) = 2 e^(2v)/(1 + e^(2v)) for v < 0,
  so the negative side keeps its relative accuracy down to the subnormals.

The double-double constants (ln 2, pi, sqrt pi, the Bernoulli, zeta and
digamma Taylor coefficients, atan(k/8)) were computed with mpmath at 120
digits: hi the nearest double, lo the nearest double to the rest.

## Speed

The double-double evaluation costs tens to a few hundred double
operations per call (erf and erfc near 3, erfinv, digamma and lgamma below
25 the most). In `fid run` (the interpreter) a call took from 0.1 to 1
second on the shared machine on Nov 28; compiled (`ccompile`, `emit`) the 100,000 samples of a function
take seconds. This module is the accurate reference; a fast path for
tensors (AI16, AI24) is a separate goal.

## Tests

- `tests/ml/test_special_hyp.fd`, `test_special_erf.fd`,
  `test_special_gamma.fd`, `test_special_exp.fd`: values against
  `tests/ml/oracle/special_*.json` (mpmath, rounded once to the type)
  within the bound, the special values bit for bit, and monotonic groups
  of consecutive doubles where the method changes.
- `tests/ml/test_special_tensor.fd`: the Tensor forms against the oracle
  and against the scalar forms, bit for bit.
- `tests/ml/oracle/gen_special.py` writes the oracle files.
- `bash tests/ml/special_ulp.sh` (not part of check.sh; about 20 minutes):
  the 100,000-point sampling above.

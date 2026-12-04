# A semantics of core Fides (VF9)

A big-step operational semantics of the language, written from the
reference ([reference.md](../reference/reference.md); each rule names its
section). §1–4 are the integer core: the eight integer types, `bool`,
locals, arithmetic with its panics, casts, comparisons, short-circuit
operators, `if` as a value, blocks, `while`/`for` with `break`/`continue`,
`match` on integers, first-order calls, structs of integers and `Vec<i64>`
as a handle. §5–20 extend it to floats and `f32`, strings, enums with
`Option`/`Result`, generics, closures, references, effects, memory,
`i128`, arrays and tuples, traits and `dyn`, `defer`, regions, `@linear`,
effect handlers, channels and `select`, threads and green tasks, and the
points settled in the reference (float to integer casts, HashMap order, the
output of threads). It is not mechanised (§22).

Each rule of §5–20 names the line of
`tests/bootstrap/test_verify_semantics_ext.fd` that tests it (F1, S3, …):
that test prints, rule by rule, what the rule says, so a backend that
disagrees with a rule fails the suite. Memory safety has its own calculus
and bounded model: [memory-safety-core.md](memory-safety-core.md).

It is also executable: `scripts/fuzz/gen_vs_c.py` writes, for each random
program, a C program whose helper functions (`add_i8`, `div_u32`, `shl_i16`,
`vget`, …) are exactly the rules of §3 below, and checks every backend
against it (VF2). A rule changed here must be changed there.

## 1. Values

For an integer type τ ∈ {i8, i16, i32, i64, u8, u16, u32, u64} with width
w(τ) ∈ {8, 16, 32, 64}:

- range(iN) = [−2^(N−1), 2^(N−1) − 1], range(uN) = [0, 2^N − 1];
- a value of type τ is a mathematical integer n ∈ range(τ), written n:τ.

`bool` has the values true and false. A struct value is a finite map from
its field names to values (§2.2: structs are values). A `Vec<i64>` value is
a **handle** h, an address of a heap cell holding a sequence of i64 values
(§8.1: Vec is a handle).

Two functions on mathematical integers are used below:

- wrap_τ(n): the unique m ∈ range(τ) with m ≡ n (mod 2^w(τ));
- trunc(a / b): the quotient rounded toward zero; a rem b = a − b·trunc(a/b)
  (the sign of the remainder is the sign of a).

## 2. Configurations and outcomes

- An environment ρ maps names to locations; a store σ maps locations to
  values; a heap H maps handles to sequences of i64.
- A function table F maps names to (parameters, body, attributes); the one
  attribute here is `@wrapping`.

Evaluating an expression gives either a value or **panic**:

    F, ρ ⊢ ⟨e, σ, H⟩ ⇓ ⟨v, σ', H'⟩        or        F, ρ ⊢ ⟨e, σ, H⟩ ⇓ panic

Executing a statement gives one of: normal completion ⟨σ', H'⟩, `break`,
`continue`, `return v`, or panic. Panic propagates through every rule: if a
premise panics, the conclusion panics, and **no later premise is evaluated**.
The order of premises is the order of evaluation; it is observable only
through panics and output, both of which are part of the outcome.

The observable result of a program is the text it printed and its exit
status: 0 when `main` returns, 1 on panic (§8.2: "prints `Panic: <message>`
and a stack trace on stderr and exits with status 1"). Standard error is not
part of the result.

## 3. Expressions

**Literals.** An integer literal n in a context that expects τ evaluates to
n:τ; the program is rejected at compile time unless n ∈ range(τ) (§3.4). A
literal with no expected type has the smallest of i8, i16, i32, i64 that
holds it; a `val`/`var` with no annotation initialised from literals only is
i64 (§3.4).

**Variables.** ρ(x) = ℓ, σ(ℓ) = v ⟹ x ⇓ v.

**Binary arithmetic.** Both operands have the same type τ (the type checker
inserts no conversion; `as` is required otherwise, §3.4). Evaluate the left
operand, then the right: a:τ, b:τ. Then, in a function **without**
`@wrapping` (§3.5):

| e | result |
|---|---|
| a + b, a − b, a · b | the exact result r if r ∈ range(τ), else **panic** |
| a / b | **panic** if b = 0; **panic** if τ signed, a = min(τ), b = −1; else trunc(a/b):τ |
| a % b | **panic** if b = 0; else (a rem b):τ (min(τ) rem −1 = 0 is in range: no panic, BG463) |
| −a (τ signed) | **panic** if a = min(τ), else (−a):τ |

In a `@wrapping` function, `+ − ·` and `−a` give wrap_τ(r) instead of
panicking. Division and remainder by zero still panic ("`/` and `%` by zero
always panic", §3.5); min/−1 in a `@wrapping` function is not specified by
the reference and is left out of this core.

**Bitwise.** a & b, a | b, a ^ b and ~a act on the two's-complement bit
patterns of width w(τ) and read the result back as τ. For shifts, the shift
amount s is the value of the right operand, required here to satisfy
0 ≤ s < w(τ) (the reference does not say what a larger amount does; the
fuzzer masks it):

- a << s = wrap_τ(a · 2^s): the low w(τ) bits are kept, never a panic;
- a >> s = floor(a / 2^s): arithmetic for signed τ, logical for unsigned
  (both are floor division of the value, since an unsigned value is ≥ 0).

**Comparisons.** `== != < > <= >=` on two values of type τ compare the
integers (so unsigned types compare unsigned, §3.5) and give a bool. On two
structs of the same type, `==` is true iff every field is equal (§2.2).

**Short circuit.** a && b: evaluate a; if false, the result is false and b
is not evaluated; else the result is b. a || b: dually (§4.2).

**Casts.** For integer types σ → τ: (n:σ) as τ = wrap_τ(n):τ (§4.6). This
covers widening (the value is kept), narrowing (the low bits are kept) and a
change of signedness at the same width (the bit pattern is kept and read in
τ: `200u8 as i8` = −56).

**if as a value.** `if c { e₁ } else { e₂ }`: evaluate c; then exactly one
of e₁, e₂ (§4.7). Its type is the type of the branches; a branch that is
itself an `if` value has that `if`'s type.

**Calls.** f(e₁, …, eₖ): evaluate the arguments left to right to v₁ … vₖ;
bind fresh locations to the parameters (integers and structs are copied:
§2.2 "copied ... when passed by value"; a Vec argument copies the handle);
execute the body under F with f's `@wrapping` attribute; the result is the
value of its `return` (or of its trailing expression, §2.1). A `return`
inside nested loops ends the call.

**Vec.** `Vec::new()` allocates a fresh handle h with H(h) = ⟨⟩.
`v.push(x)` appends; `v.len()` is the length as i64; `v.get(i)` and `v[i]`
are the i-th element (0-based), and **panic** unless 0 ≤ i < len (§8.2);
`v.set(i, x)` likewise. Since v evaluates to a handle, every name bound to
the same handle sees the change (§8.1: `var b = a; b.push(2)` changes `a`).

## 4. Statements

- `val x: τ = e` / `var x: τ = e`: evaluate e to v; bind x to a fresh
  location holding v. `val` names cannot be assigned (§5.1, compile time).
- `x = e`: evaluate e; store it at ρ(x). `x op= e` is `x = x op e` with x
  read once (§5.3). `s.f = e` updates one field of the struct in s.
- `if c { S₁ } else { S₂ }`: evaluate c, run one block. A block's
  declarations are not visible after it.
- `while c { S }`: evaluate c; if false, complete normally; else run S:
  normal or `continue` ⟹ repeat; `break` ⟹ complete normally; `return v` or
  panic ⟹ propagate.
- `for i in a..b { S }`: a and b are evaluated once; i takes a, a+1, …, b−1
  (`..=` includes b) (§5.4); `break`/`continue` as for `while`.
- `match e { p₁ => { S₁ } … _ => { Sₙ } }` on an integer: evaluate e once;
  run the first arm whose pattern holds (a literal k: equality; a range
  `k..=m`: k ≤ v ≤ m; `k..m`: k ≤ v < m; `_` or a name: always) (§6).
- `println(e)` for an integer e of type τ appends the decimal text of the
  integer (unsigned types print unsigned, §3.5) and a newline to the output.

## 5. Floats (§3.1, §4.2, §4.6)

Values of `f64` are the IEEE 754 binary64 values (finite, ±0, ±∞, NaN);
`f32` the binary32 ones. Write ⟦x⟧ for the real a finite float denotes and
round(r) for round-to-nearest-even into the type.

- **F-arith.** For ⊕ ∈ {+, −, ×, ÷} on two floats: the IEEE result,
  round(⟦a⟧ ⊕ ⟦b⟧) on finite operands, with the IEEE rules for ±0, ±∞ and
  NaN. **No float operation panics**; in particular a ÷ 0.0 is ±∞ or NaN
  (F1: `0.1 + 0.2 == 0.3` is false; F2: `1.0 / 0.0` > 1.0e308 and
  `-1.0 / 0.0` < −1.0e308).
- **F-mixed.** An integer operand of a float operation is first converted
  as by `as f64` (rule F-itof); the result type is `f64` unless neither
  operand is `f64` (§4.2) (F6).
- **F-cmp.** `==` `!=` `<` `<=` `>` `>=` are IEEE comparisons: every one is
  false when an operand is NaN except `!=`, which is true; −0.0 == 0.0
  (F3, F7).
- **F-ftoi.** `x as iN` / `x as uN` for finite x whose truncation toward
  zero is in range(τ): trunc(⟦x⟧) (F4: 2.7 → 2, −2.7 → −2, −0.5 → 0).
  Out of range, ±∞ or NaN: was unspecified on Nov 16; settled on Nov 17
  (§20.1, reference §4.6): the nearest end of range(τ), and 0 for NaN.
  The fuzzer (`gen_vs_c.py --ext`) generates only in-range casts.
- **F-itof.** `n as f64`: round(n) (F5: 2^53 + 1 → 2^53).
- **F-lit.** A literal `d.d[e±d]` denotes round(its decimal value); `1e5`
  is not a float (§1.6).

Executable form: `scripts/fuzz/gen_vs_c.py --ext` computes its float
operations in C `double` (IEEE on every host it runs on), so VF2 checks
these rules on random programs.

## 6. Strings (§1.8, §4.2, §8.1, §13.4)

A `str` value is a finite sequence of bytes s = s₀…sₙ₋₁. Its length is n,
**including zero bytes** (§1.8, RT2).

- **S-lit.** A literal denotes the bytes of its text after escapes; `\0`,
  `\x00` and `\u{0}` are a zero byte of the string and the literal goes on;
  `\u{…}` is its UTF-8 encoding (S1: `str_len("ab\0cd")` = 5,
  `str_len("\u{e9}")` = 2).
- **S-concat.** `s + t` = the sequence s·t (S2).
- **S-eq.** `s == t` iff the sequences are equal (length and bytes) (S2).
- **S-cmp.** `str_compare(s, t)` ∈ {−1, 0, 1} by lexicographic order on
  bytes as unsigned values, a proper prefix being smaller (S4).
- **S-slice.** `str_slice(s, a, b)` for 0 ≤ a ≤ b ≤ n is sₐ…s_{b−1};
  `str_byte_at(s, i)` for 0 ≤ i < n is sᵢ as an integer 0–255 (S3).
- **S-value.** Strings are values: binding, passing and assigning give the
  same sequence, and nothing can change a sequence in place, so sharing is
  not observable (§8.1) (S5).
- **S-fmt.** `f"…{e}…"` is the concatenation of the literal parts and the
  text form of each `e`, left to right; the text form of an integer is its
  decimal digits with a leading `-` when negative, of a str itself, of a
  bool `true`/`false` (S6).

## 7. Enums, `Option`, `Result`, match (§2.3, §4.5, §6, §13.2)

A value of `enum E` is a pair ⟨V, (v₁, …, vₖ)⟩ of a variant of E and a
payload whose arity and types are V's.

- **E-ctor.** `E::V(e₁, …, eₖ)`: evaluate e₁…eₖ left to right; the value
  is ⟨V, (v₁…vₖ)⟩ (E1).
- **E-match.** `match e { p₁ [if g₁] => b₁, … }`: evaluate e to v; take
  the first i such that pᵢ matches v (binding its names) and gᵢ, evaluated
  with those bindings, is true; evaluate bᵢ. `_` and a bare name match
  anything; `a..=b` matches integers in [a, b], `a..b` in [a, b). A match
  on an enum or bool is exhaustive by the type checker, so no arm matching
  is impossible there; on integers or strings with no arm matching, a
  `match` statement does nothing (E1, E2).
- **E-eq.** For an enum without type parameters, `==` is true iff the
  variants are equal and the payloads are equal component-wise (E3).
- **E-value.** Enums are values (§8.1): assigning the variable afterwards
  does not change a copy (E5).
- **E-try.** `e?` where e ⇓ `Option::None` (or `Result::Err(x)`): the
  enclosing function returns `Option::None` (`Result::Err(x)`); where
  e ⇓ `Some(v)` (`Ok(v)`), the value is v (E4).
- **E-default.** `e ?? d`: e ⇓ `Some(v)` gives v; e ⇓ `None` gives the
  value of d (evaluated only then). `o.unwrap_or(d)` evaluates d first (it
  is a call) (E4).
- **E-unwrap.** `o.unwrap()` on `None` (`Err`) panics.

## 8. Generics, closures, references, effects (§4.10, §7, §8.4, §9.1)

- **G-mono.** A call of a generic function f⟨T̄⟩ with the type arguments ā
  that inference or a turbofish gives (§7.2) means a call of f with ā
  substituted for T̄ in its body: the meaning of a generic program is the
  meaning of its monomorphised program (`compiler/mono.fd`). No rule
  depends on a type argument except through the instance's body (G1, G2).
- **C-make.** `fn(x̄) => e` evaluated in ρ, σ gives the closure value
  ⟨x̄, e, ρ_c⟩ where ρ_c maps each free variable y of e to a **copy** of
  σ(ρ(y)) taken now (capture by value, §4.10) (C1: changing n after the
  closure is made does not change what it computes).
- **C-call.** Calling ⟨x̄, e, ρ_c⟩ with values v̄ evaluates e in ρ_c
  extended with x̄ ↦ v̄. A named function is the closure with empty ρ_c
  (C2, C3).
- **R-ref.** `&x` / `&mut x` evaluate to the location ρ(x) (a place, not a
  copy); `*r` reads σ(r's location); `*r = v` writes it. The borrow and
  escape rules (§8.4) are static: they make every location a reference
  holds alive while the reference is used — that is the content of
  [memory-safety-core.md](memory-safety-core.md) — and they reject
  programs; they add no run-time step (R1, R2).
- **Effects.** Effects (§9.1) are a static judgement Γ ⊢ f : !ε over the
  call graph; they reject programs and **change no rule above**. The
  dynamic semantics of an accepted program is the same with every effect
  annotation erased. (Tested by the rest of the suite's effect tests, not
  here: an effect annotation cannot change a printed value.)

## 9. Memory, collections and concurrency (§8.1, §10, §13.3)

- **M-value.** `Vec`, `HashMap`, `str`, `Box` and structs holding them are
  values: after `var b = a`, no operation on b is observable through a and
  conversely. The lowering implements this with shared buffers and copy
  on the first write (proposal 0004); that the implementation is the value
  semantics is what [memory-safety-core.md](memory-safety-core.md)
  checks (M1, M2, M3).
- **M-vec.** A `Vec<T>` value is a finite sequence. `push(x)` appends;
  `get(i)` for 0 ≤ i < len is the i-th element, otherwise **panic**
  (§8.2); `set(i, x)` likewise. (`pop` of an empty Vec: not settled
  here; the reference does not say.)
- **M-map.** A `HashMap<K, V>` value is a finite map; `insert(k, v)`
  updates it and `get(k)` of a present key gives its value (M3); an absent
  key is not settled here (`get_or` names the default). Iteration order
  (`keys`, `values`): ascending keys, §20.2.
- **T-spawn.** `spawn f(ē)` evaluates ē in the current thread (copying each
  argument whole, §10.1), then starts f(v̄) on a thread of its own; the
  value is a future. `await t` blocks until that thread has returned v
  and gives v. When f and what it calls neither print nor assign a global
  (the race check of §10.6 guarantees the latter for globals; data shared
  through raw pointers is outside the rule), the result is the same as the
  sequential call f(v̄) at the `spawn` (T1). Output of concurrent threads:
  §20.3 (each `print` call's text is whole; calls are ordered only by
  happens-before edges).
- **Panic and exit.** As in §2: a panic prints `Panic: <message>` on
  stderr and the process exits with status 1; in a spawned thread the
  same (the whole process ends).

## 10. `f32` (§3.1, §4.2, §4.6)

Write round32(r) for round-to-nearest-even into binary32.

- **F32-arith.** For ⊕ ∈ {+, −, ×, ÷} on two `f32` values:
  round32(⟦a⟧ ⊕ ⟦b⟧), with the IEEE rules for ±0, ±∞ and NaN; the result
  is an `f32`. Each operation rounds once, to binary32. (Computing in
  binary64 and rounding the result to binary32 gives the same value for
  these four operations, since 53 ≥ 2·24 + 2; keeping a binary64
  intermediate across two operations does not.)
- **F32-cmp.** As F-cmp, on the binary32 values.
- **F32-cast.** `x as f32` for an `f64` x is round32(x); `y as f64` for an
  `f32` y is exact (every binary32 value is a binary64 value);
  `n as f32` for an integer n is round32(n), rounded once.
- **F32-lit.** A float literal given to an `f32` is the `f64` the literal
  denotes (F-lit) converted by F32-cast.
- **F32-ftoi.** As F-ftoi and §20.1.

Tested by `tests/verify/bugs/m22_f32_rounding.fd` (F8–F10: `0.1f + 0.2f ==
0.3f` holds in binary32, `16777216f + 1f` is 16777216, a third is not the
binary64 third), not by the suite test: two backends break it (§21, M22).

## 11. `i128` and `u128` (§3.1, §3.5)

- **I-core.** The rules of §1–§3 with w(i128) = w(u128) = 128:
  range(i128) = [−2^127, 2^127 − 1], range(u128) = [0, 2^128 − 1], the same
  panics on overflow, division by zero and min/−1, the same wrap_τ under
  `@wrapping` and in casts (I1: 3·10^9 squared, divided by 7, the
  remainder; all values fit in i64).
- **I-wide.** In particular a value outside range(i64) is a value of
  `i128` (i64::MAX + 1 does not overflow). The compiler breaks this (§21,
  D20): `tests/verify/bugs/d20_i128_wide.fd`.

## 12. Arrays and tuples (§3.2, §8.1)

An array value of type `[T; n]` is a sequence of n values of T; a tuple
value of type `(T₁, …, Tₙ)` is an n-tuple.

- **A-lit.** `[e₁, …, eₙ]`: evaluate e₁ … eₙ left to right; the value is
  ⟨v₁, …, vₙ⟩.
- **A-index.** `a[i]`: evaluate a, then i; **panic** (`Array index out of
  bounds`) unless 0 ≤ i < n; else vᵢ (§3.2, §8.2).
- **A-set.** `a[i] = e` replaces element i of the array a names (same
  check) (A1: `[4, 5, 6]` read at 0 and 2, `[1, 2, 3]` written at 1, the
  array passed whole to a function).
- **A-val.** Arrays are values: `var b = a` and passing `a` by value copy
  the sequence, so `b[0] = 9` does not change `a` (§8.1). The compiler
  breaks this (§21, M21): `tests/verify/bugs/m21_array_assign_aliases.fd`.
- **U-lit.** `(e₁, …, eₙ)`, n ≥ 2: evaluate left to right; the value is the
  n-tuple. `(e)` is e.
- **U-let.** `val (x₁, …, xₙ) = e`: evaluate e once to ⟨v₁, …, vₙ⟩; bind xᵢ
  to vᵢ (U1). A function returning a tuple returns the whole tuple (U1:
  `qr(17, 5)` = (3, 2)).
- **U-val.** Tuples are values (§8.1).

## 13. Traits and `dyn` (§2.5)

- **D-static.** `v.m(ē)` where v : S and S implements the `cap` C that
  declares m: if S's impl of C defines m, call it with self = v; else call
  C's default body of m with self = v. A default body calls methods on
  `self` by the same rule, so it sees the type's own methods (D1: `Pt`'s
  `twice_show` is the default, 2 · `show()`; `Sq` overrides it).
- **D-make.** `e as dyn C`: evaluate e to a value u of type S (S
  implements C); the value is the object ⟨S, u⟩, which holds **a copy** of
  u (structs are values, §8.1). An object stays valid wherever it is
  passed or returned, and assigning the variable e named afterwards does
  not change it. The compiler breaks this (§21, M20):
  `tests/verify/bugs/m20_dyn_from_local_dangles.fd`.
- **D-call.** `d.m(ē)` where d ⇓ ⟨S, u⟩: as D-static with v = u (D2: the
  same function `show_dyn` gives 3 for a `Pt` and 16 for a `Sq`).
- **D-super.** `cap Sub: A + B` adds A's and B's methods to Sub; calls go
  by D-static and D-call.

## 14. `defer` (§5.5)

Write D(r) for the deferred blocks attached to a `return` r: the blocks of
the `defer` statements that come before r in the function's text (§5.5:
attached by position, also when the `defer` was in a branch that did not
run).

- **X-return.** `return e` (or the end of the body): evaluate e to v; then
  run the blocks of D(r), **last registered first**; then the call returns
  v. So a call in e runs before the deferred blocks (X1: `c`, then `r` from
  the return value, then `b`, `a`).
- **X-panic.** A panic ends the program (§2); deferred blocks do not
  run.
- A deferred block runs at function exit, not at the end of the block
  that holds it.

## 15. Regions (§8.6)

- **RG-scope.** `region r { S }` (with or without `with budget(N)`)
  evaluates as the block `{ S }`: the names it declares are not visible
  after it, and the outcome is the block's outcome.
- **RG-keep.** Freeing at a region's end, by the static drops of release
  C6 or by an arena (`FID_REGION_ARENA=1`), is not observable in an
  accepted program: a value that something outside the region keeps (a
  variable declared before it, a field or element of one, a return value,
  a global, a channel, another task) is unchanged after the region (RG1:
  a string made in the region and pushed on an outer `Vec` prints after
  it).
- **RG-budget.** The budget check is static (it rejects programs) and adds
  no run-time step.

## 16. `@linear` (§8.7)

- **L-erase.** The linearity rules (used exactly once, not in a loop, not
  captured) are static. A `@linear` struct value is a struct value, and an
  accepted program means what it means with `@linear` erased (L1). Since
  the value is used once, whether it is moved or copied is not observable.

## 17. Effect handlers (§9.4)

- **H-handle.** `handle { S } with { E.op(x̄) => { B }, … }`: run S. If S
  completes without reaching a `do`, the statement completes as S does.
- **H-do.** `do E.op(ē)` reached while running S: evaluate ē left to right
  to v̄ (each as `i64`), then run the handler B of E.op with x̄ bound to v̄
  and `cont` bound to k, the rest of S after the `do`. When B completes,
  the `handle` statement completes, and the program continues after it.
- **H-resume.** `resume(cont, v)` in B runs k to its end, then B continues
  after the `resume` (H1: `a`, the handler prints 5, `c`).
- **H-drop.** If B completes without `resume`, k never runs (H2: `c` is
  not printed; `d`, after the statement, is).
- Not covered: the value v given to `resume` (a `do` is a statement in
  the tested programs), a `do` outside any matching handler (lowered as
  the evaluation of its arguments only), nested handlers, `resume` twice.

## 18. Channels and `select` (§10.5)

A channel is a handle c (as `Vec` is in §1) to a FIFO queue Q(c) of
`i64` values with a capacity.

- **K-send.** `channel_send(c, v)`: wait while Q(c) is full; append v.
- **K-recv.** `channel_recv(c)`: wait while Q(c) is empty and c is open;
  remove and give the first value (K1).
- **K-fifo.** The values one thread sends on c are received in the order
  it sent them, whichever thread receives them (K1, K3: a producer thread
  sends 10, 20, 30; the main thread receives them in that order and then
  awaits the producer's result).
- **K-select.** `select { case c₁ => x => B₁ … [default => B₀] }`:
  evaluate c₁ … cₙ left to right; then, in that order, take the first cᵢ
  whose queue is not empty **now**, remove its first value, bind it to x
  and run Bᵢ; if none, run B₀, or nothing when there is no `default`.
  `select` never waits (K2: 208, then −1 from the default).
- Not settled here: `channel_recv` on a closed, empty channel (the runtimes
  give a sentinel, and do not agree on which), and sending the value
  −9223372036854775807, which `select` takes for "empty".

## 19. Async green tasks (§10.2)

- **Y-call.** Calling an `async fn` f(ē) that the task can carry (§10.2):
  evaluate ē, then start a task running f's body **at once**, on its own
  stack, until the task first waits (`task_yield`, `task_sleep`, an `await`
  of an unfinished future, a channel operation that waits); then the
  caller continues. The value is a future of the task.
- **Y-await.** `await t`: run other tasks until the task of t has
  returned v; the value is v (Y1: 10 and 20). Awaiting a finished task
  gives its value at once.
- **Y-order.** Which ready task runs next is unspecified; a program's
  output may depend on it only through §20.3.
- An `async fn` the task cannot carry runs to its end at the call (§10.2),
  which is then a plain call.
- `fid run` breaks Y-call (§21, D23): it runs every task to its end at the
  call. `tests/verify/bugs/d23_run_async_runs_to_end.fd`.

## 20. Points settled with the reference (Nov 17)

### 20.1 Float to integer casts (reference §4.6)

**F-ftoi-total.** `x as τ` for a float x and an integer type τ never
panics:

- x finite: t = trunc(⟦x⟧) (toward zero); the result is t if
  t ∈ range(τ), min(τ) if t < min(τ), max(τ) if t > max(τ);
- x = +∞: max(τ); x = −∞: min(τ);
- x NaN: 0.

This is Rust's and Java's rule (for the types Java has). It replaces the
"unspecified" of F-ftoi. Repro: `tests/verify/bugs/d21_float_to_int_saturates.fd`
(D21, fixed Dec 3).

### 20.2 HashMap iteration order (reference §13.3)

**M-order.** `m.keys()` gives the keys of m in **ascending** order:
integer keys by value, `str` keys by bytes as `str_compare` (a proper
prefix first). `m.values()` gives the values in the order of `m.keys()`.
The order does not depend on the insertion order, the capacity or the
addresses of the strings (O1: keys 30, 10, 20 inserted in that order come
out 10, 20, 30, values 1, 2, 3). String keys: D22 (fixed Dec 3),
`tests/verify/bugs/d22_hashmap_str_keys_order.fd`.

### 20.3 Output of several threads and tasks (reference §10.7)

**O-atomic.** The text of one `print` or `println` call is written whole:
another thread's output never appears inside it.

**O-order.** Output is ordered when a happens-before edge orders the calls:
program order inside one thread or task; a thread's (task's) calls before
it returns come before the calls of the thread that awaits its future
after `await` returns (O2: `t` before ` 1`); the joins at the end of
`spawn scope` and `parallel` likewise; a thread's calls before
`channel_send` come before the receiver's calls after the `channel_recv`
that takes that value. Any two calls that no such edge orders may come
in either order.

## 21. Where the compiler disagreed

Each rule a backend broke has a repro in `tests/verify/bugs/` and an entry
in [miscompile-log.md](miscompile-log.md): same-width casts (M1), an `if`
value whose branch is an `if` (M2), `println` of a u64 ≥ 2^63 (M3),
`dyn` made from a local (M20, D-make), array assignment aliasing (M21,
A-val), `f32` rounding (M22), an enum copy losing its tag under dead store
elimination (M23, E-value), saturating float casts (D21), string-key order
(D22) and `async fn` interleaving on `run` (D23, Y-call). All were fixed on
Dec 3 (CN18) and pass on run, ccompile, emit and `--nat`. Open: `i128` /
`u128` (D20, I-wide) have no 128-bit representation below the type checker;
until proposal 0010 is built the compiler rejects them (E020).

## 22. What is left

- Mechanisation in a proof assistant (Coq, Lean, K):
  none is installed where this was written, so nothing here is checked by
  one. The executable pieces are `gen_vs_c.py` (§1–4, and §5–7 with
  `--ext`), `own_model.py` (§8 references and §9 memory) and the suite
  test with its repros.
- 128-bit integers (§11, D20).
- Not covered: comptime (§4.11), `parallel` branches (§10.3) beyond the
  join of §20.3, the value passed by `resume`, nested handlers, a closed
  channel, `Rc`/`Arc` counts, `extern "C"` calls, `unsafe` and raw
  pointers (§8.5), tensors.

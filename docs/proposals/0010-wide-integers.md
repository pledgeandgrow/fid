# 0010: 128-bit integers (`i128`, `u128`)

- **Status:** draft (Dec 4). The runtime half is written
  (`stdlib/wide.fd`, test `tests/bootstrap/test_d20_wide_lib.fd`). It has
  not been built or run, and nothing calls it from the compiler yet. The
  lowering half below is not written.
- **Problem:** reference §3.1 says `i128` and `u128` are 128-bit integers,
  but the compiler computes them on one 64-bit word.
  `compiler/ir.fd` (`Type::I128 => IrType::I64`,
  `Type::U128 => IrType::U64`, twice each) maps both to a 64-bit IR type.
  The interpreter, the C generator, pe_ir and nat_ir then do 64-bit
  arithmetic, so `i64::MAX + 1` in an `i128` panics on every backend.
  This is miscompile log D20, known-bugs 2c.10, cons-roadmap CN18 and
  semantics-2.md §11 I-wide.
- **Decision proposed:** lower a 128-bit value to a two-word struct. Lower
  each operator on it to a call into core. Change no backend.

## Why a struct and not a new IR type

An `IrType::I128` would have to be taught to every consumer of the IR:

- the interpreter's value cells;
- the C generator (where `__int128` exists on GCC and Clang but not MSVC
  or tcc);
- pe_ir's and nat_ir's instruction selection, register allocation (a pair
  of registers), calling convention, spills and compares;
- iropt, the e-graph and rules, SCCP's lattice, and the translation
  validator.

That is several thousand lines on the four paths the gates check, and every
one of them is a place to miscompile.

A two-word struct is a type every backend already handles: it can be passed,
returned, stored in Vecs, used as a field and as an enum payload. If the
lowering turns each operator into a call to a Fides function, the four
backends compute the same thing by construction. They run the same core
code, as `p_vec_*` does (AGENTS.md known bug 16: one `Vec` implementation).
The cost is speed: an `i128` add becomes a call instead of `add`/`adc`.
The inliner and SROA (`vecsroa`, struct scalar replacement) take back most
of that on the native paths. A later IR type can replace the struct path
behind the same tests.

## The runtime (written)

`stdlib/wide.fd` holds the runtime:

- `W128 { lo: u64, hi: u64 }`, two's complement. One struct serves both
  signednesses, and the function name says which: `i128_*` signed,
  `u128_*` unsigned, `w128_*` either.
- Checked `add`/`sub`/`mul`/`neg`, which panic on overflow as §3.5 says the
  built-in integers do.
- `div`/`rem`, truncating toward zero. They panic on a zero divisor;
  `MIN / -1` panics and `MIN % -1` is 0.
- Wrapping `add`/`sub`/`neg`/`mul`, for `@wrapping` functions.
- Bitwise `and`/`or`/`xor`/`not`.
- Shifts: `shl`, logical and arithmetic `shr`. They panic on an amount
  outside 0..127, the check §3.5 makes for the narrower types.
- Signed and unsigned compares.
- Checked narrowing to `i64`/`u64`.
- Decimal text both ways.

Multiplication builds the 64×64 product from 32-bit halves, so no step
overflows. Division uses a fast path when both values fit a word, and
otherwise restoring long division one quotient bit at a time (128 steps).
Each step tracks the bit shifted out of the remainder. That is enough for a
correct first version; a Knuth D division on 32-bit digits is the later
speed-up.

When the lowering half lands, these functions move into `stdlib/core.fd`
under the `__i128_*` names the lowering calls, and `wide.fd` keeps the
public names as thin wrappers.

## The lowering (not written)

1. **Types.** `compiler/ir.fd`'s two maps send `Type::I128`/`U128` to the
   struct type of `W128`, not to `I64`/`U64`. A struct is laid out by
   `compute_struct_layout`, so a field of type `i128` takes two words, and
   the GetFieldPtr offset rule (AGENTS.md known bug 24) already covers it.
   The ownership rule (proposal 0004) treats `W128` as a plain-data struct:
   no drop, and copied by value.
2. **Literals.** A literal typed `i128`/`u128` (by annotation or inference)
   is lowered to a `W128` struct literal. The lexer must keep the digits of
   a literal over i64 (today it rejects 10^19 and up), and the type checker
   must accept such a literal only where the expected type is 128-bit.
3. **Operators.** `Lowerer_lower_binary` and the unary minus look at the
   operand type. For a 128-bit type they emit `Call __i128_add(a, b)` (and
   the same for the other operators) in place of `Binary`. The function's
   `@wrapping` mark picks the wrapping variant. Compares give a bool from
   `__i128_cmp`/`__u128_cmp`. Compound assignment (`+=`) goes through the
   same path.
4. **Casts.** `as` between a 128-bit type and a narrower integer type
   widens with `i128_from_i64`/`u128_from_u64` (signed or unsigned by the
   source type), or narrows to `lo` (the `as` rule: keep the low bits). A
   checked `try_into`-style conversion uses `i128_to_i64`. Casts to and
   from floats are a separate step; until then the type checker rejects
   them with a Fix line.
5. **Printing and text.** `println`/`int_to_str`/f-strings of a 128-bit
   value call `__i128_to_str`/`__u128_to_str`. `parse` gets the same
   functions.
6. **Hashing and equality.** A `HashMap` key of a 128-bit type hashes both
   words. `==` is `w128_eq`, which by proposal 0002's struct-equality rule
   it would be anyway.
7. **comptime.** `compiler/comptime_eval.fd` folds 128-bit constants only
   once it has a two-word value. Until then it leaves them to run time:
   skip folding when the type is 128-bit.
8. **FFI.** An `extern "C"` parameter of a 128-bit type passes as
   `__int128` on System V and AArch64 and has no MSVC type. Reject it with
   a Fix line until a backend needs it.

## Done when

- `d20_i128_wide.fd` (`i64::MAX + 1` in an `i128`) prints
  `9223372036854775808` on run, ccompile, emit and `--nat`.
- `test_d20_wide_lib.fd` passes on the same four backends (the runtime
  alone).
- The conformance rules of §3.1 and §3.5 for `i128`/`u128` hold:
  overflow, division by zero, shift range, the edges and casts.
- `check compiler/main.fd` is clean, and the leak gate and the
  three-stage fixpoint are unchanged. The compiler itself uses no 128-bit
  type, so its C must stay byte-identical.

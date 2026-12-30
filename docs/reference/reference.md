# Fides Language Reference

This reference describes the language that the self-hosted compiler `fid`
accepts. The sources are `compiler/*.fd`. The Rust compiler `fidesc`
(`src/*.rs`) is frozen and no longer defines the language. Where the two
differ, see [§14](#14-differences-from-fidesc).

Each rule names the place in the compiler that implements it, as
`file:function`. Examples come from `tests/bootstrap/` or were checked against
the code. "Not implemented" means the parser accepts the construct and no later
pass gives it a meaning.

Contents:

1. [Lexical structure](#1-lexical-structure)
2. [Items](#2-items)
3. [Types](#3-types)
4. [Expressions and operators](#4-expressions-and-operators)
5. [Statements](#5-statements)
6. [Patterns and match](#6-patterns-and-match)
7. [Generics](#7-generics)
8. [Memory and ownership](#8-memory-and-ownership)
9. [Effects, capabilities and sandbox](#9-effects-capabilities-and-sandbox)
10. [Concurrency](#10-concurrency)
11. [Annotations](#11-annotations)
12. [Conditional compilation](#12-conditional-compilation)
13. [The prelude](#13-the-prelude)
14. [Differences from fidesc](#14-differences-from-fidesc)
15. [Docs that disagree with the compiler](#15-docs-that-disagree-with-the-compiler)

---

## 1. Lexical structure

Source: `compiler/lexer.fd` (`Lexer.tokenize`, `keyword_or_ident`,
`read_operator`, `read_number`, `read_string`).

### 1.1 Source text and whitespace

A source file is UTF-8. Space, tab, newline, carriage return, form feed and
vertical tab separate tokens. Non-ASCII text may appear in comments and in
string and character literals only; anywhere else it is a lex error
(`unexpected character`).

### 1.2 Comments

- `//` starts a comment that runs to the end of the line. `///` and `//!` are
  ordinary line comments to the compiler.
- `/*` starts a comment that ends at the first `*/`. Block comments do not nest.

### 1.3 Identifiers

An identifier is an ASCII letter or `_` followed by ASCII letters, digits and
`_`. The single character `_` is an identifier token; the parser gives it a
meaning in patterns (wildcard) and types (inferred type).

### 1.4 Keywords

These words are reserved (`keyword_or_ident_a` … `keyword_or_ident_type`):

```
fn val var mut const given ensure cap type return
if else match select struct enum impl pub use module
with async await comptime defer spawn yield move static try in
as dyn where region sandbox unsafe txn persist for while
loop break continue handle do interrupt extern guard is resume true false
layer model grad backward kernel component system query state on
i8 i16 i32 i64 i128 u8 u16 u32 u64 u128 f32 f64 bool str void
```

The Dec 24 CN71 audit covers every reserved word. **K** means keyword in the
indicated edition; **name** means an ordinary identifier. There are 78 K words
in edition 2026 and 76 in edition 2027. No word has become a library name;
the domain-word contextualization is recorded as open in CN71 rather than
claimed by this table.

| Word | 2026 | 2027 | Reason for the verdict |
|---|---|---|---|
| `fn` | K | K | function and closure syntax |
| `val` | K | K | immutable local declaration |
| `var` | K | K | mutable local or global declaration |
| `mut` | K | K | mutable reference and binding modifier |
| `const` | K | K | compile-time constant declaration |
| `given` | K | K | precondition clause |
| `ensure` | K | K | postcondition clause |
| `cap` | K | K | trait (capability) declaration |
| `type` | K | K | type alias and comptime type parameter |
| `return` | K | K | function return |
| `if` | K | K | conditional statement and expression |
| `else` | K | K | alternative branch |
| `match` | K | K | pattern matching |
| `select` | K | K | channel selection |
| `struct` | K | K | structure declaration |
| `enum` | K | K | enumeration declaration |
| `impl` | K | K | inherent and trait implementation |
| `pub` | K | K | exported item modifier |
| `use` | K | K | module import |
| `module` | K | K | module identity declaration |
| `with` | K | K | capability/effect clause |
| `async` | K | K | asynchronous function modifier |
| `await` | K | K | future wait expression |
| `comptime` | K | K | compile-time expression and generation |
| `defer` | K | K | scope-exit statement |
| `spawn` | K | K | task creation and scoped task syntax |
| `yield` | K | name | no generators; edition 2027 removes CN68's rejected form |
| `move` | K | name | unused closure modifier; captures already move or copy by rule |
| `static` | K | K | global storage declaration |
| `try` | K | K | typed try block |
| `in` | K | K | `for` iterator separator |
| `as` | K | K | cast, import alias and extern rename |
| `dyn` | K | K | trait-object type |
| `where` | K | K | trait and const-parameter bounds (§7.1) |
| `region` | K | K | region block |
| `sandbox` | K | K | sandbox block |
| `unsafe` | K | K | explicitly audited unsafe block |
| `txn` | K | K | transaction block |
| `persist` | K | K | persistent local declaration |
| `for` | K | K | iterator loop |
| `while` | K | K | conditional loop |
| `loop` | K | K | unconditional loop expression/statement |
| `break` | K | K | loop exit, optionally with a value |
| `continue` | K | K | next loop iteration |
| `handle` | K | K | effect handler statement |
| `do` | K | K | effect operation statement |
| `interrupt` | K | K | interrupt declaration |
| `extern` | K | K | foreign declaration |
| `guard` | K | K | guard statement |
| `is` | K | K | runtime type test |
| `resume` | K | K | effect resumption |
| `true` | K | K | Boolean literal |
| `false` | K | K | Boolean literal |
| `layer` | K | K | neural-network layer declaration; contextualization open |
| `model` | K | K | model declaration; contextualization open |
| `grad` | K | K | gradient block; contextualization open |
| `backward` | K | K | backward statement; contextualization open |
| `kernel` | K | K | `@kernel` domain vocabulary; contextualization open |
| `component` | K | K | component declaration; contextualization open |
| `system` | K | K | system declaration; contextualization open |
| `query` | K | K | query statement; contextualization open |
| `state` | K | K | state-machine declaration; contextualization open |
| `on` | K | K | event/transition handler; contextualization open |
| `i8` | K | K | signed 8-bit integer type |
| `i16` | K | K | signed 16-bit integer type |
| `i32` | K | K | signed 32-bit integer type |
| `i64` | K | K | signed 64-bit integer type |
| `i128` | K | K | signed 128-bit integer type |
| `u8` | K | K | unsigned 8-bit integer type |
| `u16` | K | K | unsigned 16-bit integer type |
| `u32` | K | K | unsigned 32-bit integer type |
| `u64` | K | K | unsigned 64-bit integer type |
| `u128` | K | K | unsigned 128-bit integer type |
| `f32` | K | K | 32-bit floating-point type |
| `f64` | K | K | 64-bit floating-point type |
| `bool` | K | K | Boolean type |
| `str` | K | K | string type |
| `void` | K | K | no-value type |

- Only the exact word is a keyword: `i8x`, `u16v`, `f64s` are identifiers.
- `q8` and `q4` are other spellings of `i8` in a type (`parse_type`), not
  reserved words: they may also name a variable (`val q4: i64 = 1;`;
  `test_fix_type_word_idents.fd`). The type names
  above are reserved: `val f32 = 1;` is an error that says so
  (`test_fix_type_word_name_fail.fd`).
- `where` introduces bounds after a signature (§7.1), so it remains a keyword
  in both editions. `move` before a closure is an edition-2026 error that says
  why: a closure copies what it captures already (CN51,
  `s1_4_move_closure_rejected.fd`). Edition 2027 removes the unused `move`
  keyword and treats it as an ordinary name everywhere
  (`s1_4_move_name_in_2027.fd`). In either edition it may still name a
  function or a variable.
- `yield` is a keyword in edition 2026 only. The former `yield e` form and
  other expression-position uses are errors that say what to write instead
  (§10.2). Declaration and field names still follow the general word-keyword
  rule below: an unused `val yield`, `fn yield` or `yield` field is valid,
  but an expression consisting of `yield` is rejected
  (`s1_4_yield_declaration_names_in_2026.fd`,
  `s1_4_yield_reserved_in_2026.fd`). Edition 2027 has no `yield` keyword: in
  a file of edition 2027 (`#[edition(2027)]`, `--edition=2027`, or ark.toml's
  `edition`) it is an ordinary name everywhere (`lexer.fd:lex_edition_words`;
  CN68, `s1_4_yield_name_in_2027.fd`).
- `kernel` is used only as the annotation `@kernel`.
- The word keywords (all but the type names) may also be used as the name of a
  function, method, parameter, field or local variable (`expect_ident_or_keyword`,
  `token.fd:is_word_keyword`). A keyword that starts a statement (`query`,
  `select`, `region`, `do`, …; `parse_stmt`) still does so there, and one that
  starts an item does so at the top level (`state`, `system`, `on`, …). A
  keyword followed by an assignment operator or `.` at the start of a
  statement is a variable (`handle.fd = 3;`, `state += 1;`), and `handle`
  starts a handler only as `handle {`.

Contextual words have a meaning only in one position: `parallel` (statement
start), `scope` (`spawn scope`, `cancel scope`), `gen` (`comptime gen`), `case`
and `default` (in `select`), `gpu`, `kv_cache`, `budget`, `window` (in
`region`), `include` and `link` (in `extern`), `asm` followed by `!`, `in`, `out`
and `clobber` (in `asm!`), and `self` as a parameter name.

### 1.5 Integer literals

- Decimal: `123`, `1_000_000`. Underscores are allowed between digits.
- Hexadecimal `0xFF`, binary `0b1010`, octal `0o17` (prefix letter in either
  case), with underscores too: `0xFF_FF` is 65535, `0b1010_1010` is 170. A
  letter or digit right after the digits that is no digit of the radix is
  an error (`0b2`, `0xFG`; `check_radix_end`).
- A type right after a number is a cast to it (`read_number_suffix`): `42u8`
  is `42 as u8`, `3f64` is `3 as f64`; the suffixes are `i8` … `i64`, `u8`
  … `u64`, `f32`, `f64`, `usize`, `isize`. An integer that does not fit
  the suffix's type is an error (`300u8`: `does not fit in u8`), and so is
  an integer suffix on a float (`s1_5_suffix_u8.fd`,
  `s1_6_literal_suffix_too_big_rejected.fd`).
- A decimal literal above `i64::MAX` keeps its 64 bits (`lex_parse_int`), so
  `18446744073709551615` is valid for a `u64` (`test_int_width.fd`). A
  decimal or `0x` literal of 2^64 or more is a 128-bit integer (§3.1): an
  `i128` when it is at most 2^127 − 1, else a `u128`; past 2^128 − 1 it is
  an error, and so is a `0b` or `0o` literal past 64 bits (`check_int_fits`).

A minus sign is never part of a literal; `-1` is negation applied to `1`.

### 1.6 Floating-point literals

A float literal is digits, `.`, at least one digit, and an optional exponent
`e`/`E` with an optional sign: `3.14`, `1.5e-3`, `1_000.25`. Digits followed
by an exponent and no fraction (`1e5`, `5e3`, `1E-9`) are also a float (only
when digits follow the `e`). `.5` is a float where an operand starts, and
`1.` is one when no digit, `.`, letter or `_` follows the dot
(`s1_6_float_dot_forms.fd`).

### 1.7 Character literals

`'c'` is an integer literal whose value is the Unicode scalar value of the
character (`read_char_lit`): `val c: i64 = 'A';` gives 65. Escapes: `\n` `\t`
`\r` `\\` `\'` `\"` `\0` `\xHH` `\u{H…}` (up to 6 hex digits).

### 1.8 String literals

- `"…"`: escapes `\n` `\t` `\r` `\\` `\"` `\0` `\xHH` `\u{H…}`. Any other escape
  (including `\'`) is a lex error. `\0`, `\x00` and `\u{0}` are a zero byte
  of the string, and the rest of the literal is kept: a string carries its
  length, so `str_len("ab\0cd")` is 5, and `p_file_write` and
  `p_file_append` write all of it, zero bytes included.
- Raw strings `r"…"` and `r#"…"#` (any number of `#`) take their content
  literally; the closing delimiter is `"` followed by the same number of `#`.
- Format strings `f"…{expr}…"`: text outside braces takes the same escapes as a
  plain string. Each `{…}` (braces may nest) is lexed and parsed again as an
  expression (`parser.fd:parse_fstring_parts`); a string, f-string, raw
  string or char literal inside it is read whole, so a `}`, `{`, `"` or
  `:` in it belongs to the literal (`f"{str_len("a}c")}"` is `3`,
  `f"{c == ':'}"` compares with `':'`; `lexer.fd:lex_fstr_expr_end`), and
  a lex error inside it is an error of the program. The result has type
  `str`. A literal brace in the text is written as an escape: `\x7B` or
  `\u{7b}` for `{`, `\x7D` or `\u{7d}` for `}` (`f"\x7Bx\x7D"` is the text
  `{x}`). `{{` is not an escape: it opens a nested block, so `f"{{x}}"`
  prints the value of `x`. Each expression is type-checked; it
  may be text, a number, a bool, a `Vec` or a `Tensor` — a struct (or a reference to one)
  is an error, since it has no text form
  (`TypeChecker_check_fstring_part`; `test_frontend_fstring.fd`,
  `test_frontend_fstring_struct_fail.fd`). After the expression a `:` at
  brace depth introduces a format specifier — `[fill][<|>|^][#][0][+]
  [width][.precision][x|X|b|o]` — so `f"{x:.2}"` prints `1.50` for `x = 1.5`,
  `f"{n:5}"` pads `7` to `"    7"`, and `f"{x:#x}"` prints `0xff`
  (`lower.fd:Lowerer_lower_fstr_fmt`, core's `fstr_fmt_*`). `:` inside
  brackets or a `::` path stays part of the expression. A `Tensor` in
  `print`, `println` or `f"{t}"` prints as `__tensor_fmt(t)` of
  stdlib/tensor.fd (PyTorch's `str(t)`; docs/stdlib/tensor-printing.md).
- There are no byte-string literals (`b"…"`).

### 1.9 Operators and punctuation

```
+  +=  -  -=  ->  *  *=  /  /=  %  %=
=  ==  =>  !  !=  <  <=  <<  <<=  >  >=  >>  >>=
&  &&  &=  |  ||  |=  |>  ^  ^=  ~  ~>
.  ..  ..=  ...  ,  :  ::  ;  ?  ??  ?.
(  )  {  }  [  ]  #  @
```

When a generic argument list is closed, a `>>`, `>>=` or `>=` token is split so
that its first `>` closes the list (`parser.fd:split_gt`): `Vec<Vec<i64>>`
parses.

### 1.10 Semicolons

The parser consumes a `;` after a statement or item if there is one; it does not
require it. This program is valid:

```fides
fn main() -> i64 {
    val x = 1
    print(x)
    return 0
}
```

---

## 2. Items

Source: `parser.fd:parse_top_level_item`. A file is a sequence of items, each
optionally preceded by `pub`. Items can be in any order. A struct literal
`Name { … }` parses when the parser already knows `Name` as a struct (§4.3),
or, whatever it knows, when `Name` is capitalised and `{` is followed by a
field name (an identifier or a word keyword) and `:`, or by `..`
(`pd_field_init_follows`): `Dev { handle: h }` is a literal even when `Dev`
is declared further down or in a module that is parsed later. An empty
literal `Name {}` is recognised only for a struct the parser already knows.
Structs and enums of `core` and of imported modules are known before
the file is parsed.

### 2.1 Functions

```
function   = ["pub"] ["async" | "comptime" | "interrupt"] "fn" name
             [generic-params] "(" [params] ")" ["->" type] [effects]
             {("given" | "ensure") expr [","]} block
params     = param {"," param} [","]
param      = {annotation} ["..."] name [":" type ["=" expr]]
effects    = "!" name | "!" "{" [name {"," name}] "}"
```

- A missing return type means `void`. `-> !` means the function never returns
  (`Type::Never`). `-> _` asks the type checker to infer the return type from
  the `return` statements (`typechecker.fd:TypeChecker_check_func_body`).
- A function declared to return a value (not `void`, `!` or `_`) must not reach
  the end of its body without returning, except `main`
  (`TypeChecker_check_func_body`, `stmts_always_leave`;
  `test_missing_return_break_fail.fd`).
- A trailing expression statement, or a trailing `if`/`else` or `match`, is the
  function's value (`lower.fd`, function body lowering; `test_if_expr_value.fd`):

  ```fides
  fn max(a: i64, b: i64) -> i64 {
      if a > b { a } else { b }
  }
  ```

- `self` with no type is a parameter of type `Self`; it is also written
  `self: T`, `self: &T` or `self: &mut T`. `&self` is `self: &Self` and
  `&mut self` is `self: &mut Self`, in an `impl` block's methods and in a
  trait's (`cap`) method declarations (`parse_params`; `s2_3_ref_self.fd`,
  `s2_3_ref_self_trait.fd`).
- Default values: `fn add(a: i64, b: i64 = 10)`. A call may leave out trailing
  parameters that have defaults (`TypeChecker_register_program` counts the
  required ones); lowering supplies the default.
- Named arguments: `add(b: 2, a: 1)`. Lowering puts them in parameter order:
  positional arguments fill the first parameters, a named one the parameter
  of its name, one left out takes its default. A call with named
  arguments is checked (`TypeChecker_check_named_args`): a name that is no
  parameter, a parameter given twice, a positional argument after a named
  one, a parameter without a default left out, and a named argument of the
  wrong type are errors (`test_frontend_named_args.fd` and three `_fail`
  tests; `s2_1_named_*.fd`). A method call takes no named arguments:
  `s.add(k: 2)` is a parse error (`expected ) but got 'Colon'`).
- `...name: T` (variadic, last parameter). With a concrete type (`...ns: i64`)
  the extra arguments are packed into a `Vec<i64>`; with a type parameter
  that types nothing else it is a pack, each argument with its own type,
  read only as `xs.len()`, `xs.get(K)` with a literal `K`, `for x in xs` or
  passed on whole (`mono.fd:mono_desugar_variadics`, before type checking;
  [language-extras.md](language-extras.md), `test_variadic_args.fd`,
  `test_variadic_pack.fd`).
- `given e` is a precondition. A call whose arguments are constants and make
  `e` false is a compile error (`TypeChecker_verify_contracts`,
  `test_contracts_fail.fd`). Every other call is checked at run time on
  entry to the function, in every build: a false `e` panics with `given <e>
  of '<f>' (line <n>) does not hold`, `<e>` being the condition as written
  (`parser.fd:pd_contract_checks`; CN50, `s2_1_given_checked_at_run_time.fd`,
  `s2_1_given_run_time_check_panics.fd`).
- `ensure e` is a postcondition, checked at run time at every `return` of the
  function (and at its end when it returns nothing), in every build: a false
  one panics with `ensure <e> of '<f>' (line <n>) does not hold`. In `e`,
  `result` is the value returned. The parser makes each `return x;` into
  `{ val result = x; <checks>; return result; }` (`parser.fd:pd_ensure_body`;
  CN49, `s2_1_ensure_result.fd`, `s2_1_ensure_fails_panics.fd`).
- `FID_ENSURE_OFF=1` at compile time leaves both the `given` and the
  `ensure` run-time checks out (docs/verification/kill-switches.md).
- `async fn` is covered in §10, `comptime fn` in §4.11, `interrupt fn` in §11
  (`@interrupt`).
- Case functions (EV16): `fn area(Shape::Circle(r), scale: i64) -> i64`
  is one case of `area`. The cases of one name, one per variant of an enum,
  with the same other parameters and result, are one function that
  dispatches on the variant (`area(s, 2)`); a case may name the other
  parameters differently, and its last expression is its result. They must
  cover every variant (`no case for: Shape::Dot`), have one case per variant
  and the same signature, be free functions (not methods), and the name may
  not also have a plain definition (parser.fd `pd_case_functions`;
  `test_ev16_case_functions.fd` and five `test_ev16_*_fail.fd`).
- Functions cannot be nested. A `fn` inside a block is a closure expression
  (§4.10).

### 2.2 Structs

```
struct = "struct" Name ["<" T {"," T} ">"] "{" {["pub"] field ":" type ["=" expr] [","]} "}"
       | "struct" Name ["<" T {"," T} ">"] "(" ["pub"] type {"," ["pub"] type} ")" ";"
       | "struct" Name ";"
```

- A field without `pub` is private to the module that declares the struct:
  reading it from another module is an error (`TypeChecker_check_expr_inner`,
  `Expr::FieldAccess`; `test_field_privacy_fail.fd`).
- A tuple struct `struct C(u8, pub str);` has fields `_0`, `_1`, ...:
  `C(1, "a")` makes one, `c.0` reads a field (and `c.0 = x` writes it),
  `C(a, b)` is a pattern. A unit struct `struct E;` has no fields and its
  name is its value (`E`, `E.m()`). Both may be used before their
  declaration (`pd_cn67_prescan`). `x.N` is always the field `_N`, and the digits
  after a `.` are a field index, never a float (`q.0.1` is `(q.0).1`;
  `lexer.fd:read_field_index`); on a tuple it is an error that says to
  destructure it (§5.1, `s2_2_tuple_index_on_tuple_rejected.fd`).
- The tuple and unit structs and struct-like variants (§2.3) of an
  imported module are used the same way in the file being compiled
  (`pd_cn67_import`; `s2_2_tuple_struct_other_module.fd`,
  `s2_2_unit_struct_other_module.fd`, `s2_3_struct_variant_other_module.fd`);
  a name that file declares itself keeps its own meaning. An imported
  module cannot itself use another module's tuple struct constructor, unit
  struct value or struct-like variant literal or pattern (it may use `.N`
  and the module's functions).
- A struct literal names every field it sets: `Point { x: 1, y: 2 }`;
  `Point { x, y }` is `Point { x: x, y: y }`. A field left out that has no
  default is an error that names it: `the literal of struct 'Point' leaves
  out 'y', which has no default` (`TypeChecker_check_struct_missing`;
  `s2_2_field_left_out_rejected.fd`). `..base` copies the remaining fields
  from another value of the same struct (`parse_struct_lit_expr`,
  `test_spread.fd`).
- A field may declare a default: `port: i64 = 8080`. A literal ending in a
  bare `..` (`Config { port: 80, .. }`) gives every field it leaves out its
  default; a field left out that has none is an error
  (`TypeChecker_check_struct_defaults`). The default expression is written in
  at each such literal during monomorphization (`mn_fill_struct_defaults`),
  so it is evaluated once per literal; it is type-checked against the field.
  Defaults are not filled in a global's or constant's initializer
  (`test_frontend_struct_defaults.fd`, `_fail.fd`).
- Struct values are copied on assignment and when passed by value (§8.1).
- `==` and `!=` on two structs compare field by field (`test_struct_eq.fd`).

### 2.3 Enums

```
enum    = "enum" Name ["<" T {"," T} ">"] "{" {variant [","]} "}"
variant = Name ["(" [ [name ":"] type {"," [name ":"] type} ] ")"]
        | Name "{" name ":" type {"," name ":" type} [","] "}"
        | Name "=" ["-"] int
```

- A variant has no payload or a parenthesised payload list; a payload may be
  named (`V(x: i64)`). A struct-like variant `V { x: i64, y: i64 }` is a
  variant with named fields: `E::V { y: 2, x }` makes one (every field, in
  any order; a field left out is an error, `field 'h' of 'Shape::Rect' is
  not given`), `E::V { x, y: p, .. }` matches it (CN67, `pd_sv_literal`;
  `s2_3_struct_variant.fd`, `s2_3_struct_variant_missing_field_rejected.fd`).
- A variant without a payload may give its discriminant, `A = 1` (negative
  too); one without is the one before it plus 1, the first 0; two variants
  with the same value are an error. `e as i64` (or any integer type) of an
  enum none of whose variants has a payload is its variant's discriminant,
  or its position when the enum gives none (`Lowerer_cn67_enum_cast`).
- A variant is constructed with its enum's name: `Option::Some(5)`,
  `Shape::Empty`. A bare `Some(5)` is a call of an undefined function `Some`.
- `==` on enum values compares the tag and the payload
  (`compiler.fd:synthesize_enum_eq`, for enums without type parameters).
- A recursive enum holds itself through `Box`: `Node(Box<Tree>)`
  (`test_box_owned_fail.fd`).

### 2.4 impl blocks

```
impl = "impl" ["<" T {"," T} ">"] Name ["<" … ">"] "{" {["pub"] function} "}"
```

- Methods are called as `value.method(args)`. A function of the block whose
  first parameter is not `self` is called as `Name::function(args)`.
- A type may have several `impl` blocks.
- `impl<T> Slot<T> { … }`: the type parameters after `impl` are in scope in the
  methods. The argument list after the type name is skipped by the parser
  (`parse_impl_or_trait_impl`).
- Annotations may be written before a method of an `impl` block (CU3:
  `@deprecated(use = "m2") fn m`); in a trait impl `@x fn` is a parse error.
- A method whose name is `drop` is called for some locals at function exit
  (§8.3).

### 2.5 Traits (`cap`)

Traits are declared with `cap`:

```
trait  = "cap" Name [":" Super {"+" Super}] "{" {assoc | method} "}"
assoc  = "type" Name ["<" T {"," T} ">"] [";"]
method = ["pub"] "fn" name ["<" … ">"] "(" params ")" ["->" type] (block | [";"])
impl-trait = "impl" ["<" T … ">"] Trait "for" Type "{" {("type" Name "=" type ";") | ["pub"] function} "}"
```

From `test_generics_full.fd`:

```fides
cap Show {
    fn show(self) -> str;
}

impl Show for Pt {
    pub fn show(self: Pt) -> str { return "pt" + int_to_str(self.x); }
}
```

- A method with a body is a default; an impl that leaves it out gets it
  (`test_trait_default.fd`).
- `cap Sub: A + B` gives `Sub` the methods of `A` and `B`; an impl of `Sub`
  must provide them (`compiler.fd` merges supertrait methods before checking).
- An impl must provide every method without a default and every associated
  type, and the trait must exist (`TypeChecker_verify_trait_impls`;
  `test_trait_verify_fail.fd`). An impl method's parameter count,
  parameter types and return type are compared with the trait's wherever the
  trait writes a concrete type (`TypeChecker_check_impl_sig`;
  `test_trait_sig_fail.fd`).
- A trait method may be generic (`fn m<U: Show>(self, x: U) -> U`). A call
  binds the method's type parameters from its arguments, on a value of a
  concrete type or through a bound `T: Trait`, and is monomorphized per type;
  bounds on them are checked at the call and usable in the body. An impl's
  method must declare the same number of type parameters (it may name them
  differently) and no bound the trait lacks; a default body that an impl
  does not override keeps its type parameters
  (`test_trait_generic_method.fd`, `test_trait_generic_method_generic_impl.fd`,
  `test_trait_generic_default_method.fd`, `test_trait_generic_method_arity_fail.fd`,
  `test_trait_generic_method_bound_fail.fd`,
  `test_trait_generic_method_impl_bound_fail.fd`). A generic method cannot be
  called through `dyn Trait` (it is not object-safe); the trait's other
  methods still can (`test_trait_generic_method_dyn_fail.fd`).
- `impl<T> Show for Slot<T>` implements a trait for a generic struct
  (`test_trait_generic_impl.fd`).
- `dyn Trait` is a trait-object type; a value is made with `v as dyn Trait`
  and its methods, defaults included, are dispatched at run time
  (`test_trait_object.fd`, `test_frontend_dyn_default.fd`). The object
  holds a copy of a struct `v` (structs are values, §8.1): a later change
  of `v` does not show through it, and it outlives the function that made
  it (`test_cn18_dyn_copy.fd`). The cast needs
  the type to implement the trait (`test_dyn_not_impl_fail.fd`). A
  struct, enum, string, bool or number given where a `dyn T` is wanted, or a
  `dyn T` where one of those is wanted, is a type error: the object exists only
  where the cast made it (`TypeChecker_dyn_incompatible`;
  `test_frontend_dyn_coerce_fail.fd`, `test_frontend_dyn_unwrap_fail.fd`).
  A type parameter stays compatible; a `dyn` of another trait is not (CN46,
  `s2_5_dyn_other_trait_rejected.fd`).
- Two trait-shaped declarations reuse the trait syntax with a contextual
  keyword. `ability Name { fn op(self, x: T) -> R; }` names a set of
  operations: the `do` expressions and `handle` arms that use one are
  checked against the declared types, and a function that performs one
  must itself require the ability (`compiler/abilities.fd`, EV25,
  proposal 0021). `service Name { fn op(self, x: T) -> Result<R, str>; }`
  declares a typed service, and `fid service` writes its schema, a client
  and a server (schema version 1: unary operations over `i64`, `bool` and
  `str`; `compiler/service.fd`, EV28, proposal 0023).

### 2.6 Constants

```
const = "const" NAME ":" type "=" expr [";"]
```

The initialiser is stored and substituted at each use
(`lower.fd:Lowerer_lower_program`, `Lowerer_insert_constant`). Assigning to a
constant is an error (`test_const_assign_fail.fd`).

### 2.7 Global variables

```
global = ["@thread_local"] ("var" | "static") name ":" type ["=" expr] [";"]
```

`static` is another spelling of `var`. There is no top-level `val`: it is a
parse error that suggests `const` (a fixed value) or `var`
(`test_fix_top_level_val_fail.fd`). Without an initialiser the global holds
the zero value of its type (`0`, `0.0`, `""`). An initialiser that is not a
constant runs before `main` (`Lowerer_lower_program`, `global_inits`;
`test_global_init.fd`). Writing a global from code that runs on another thread
is checked (§10.6).

`@thread_local var x: T = c;` gives each OS thread its own `x`: every
thread, main included, starts with `c`, and a thread's reads and writes reach
only its own value (`s2_7_thread_local_per_thread.fd`). It is the one
annotation a global takes; any other is a parse error that says so
(`s2_7_global_annotation_rejected.fd`).

- `T` is an integer type, `f32`, `f64` or `bool`, and `c` a constant (a
  literal, a `const`, arithmetic and casts of them; no initializer is 0):
  one word per thread, with nothing to free when a thread ends and nothing
  to run when it starts (`s2_7_thread_local_types.fd`,
  `s2_7_thread_local_const_init.fd`; `s2_7_thread_local_str_rejected.fd`,
  `s2_7_thread_local_init_rejected.fd`). A program has at most 256.
- `&x` of a thread-local is rejected: it has no address, each thread reaches
  its own value by the name (`s10_6_thread_local_ref_rejected.fd`).
- Each read or write is a runtime call (`Lowerer_tl_read`, `p_tl_get(k)` /
  `p_tl_set(k, word)`), so a thread-local is slower than a plain global. A
  C build with TCC, which has no thread-local storage, stops at an `#error`.
  Every backend runs `s2_7_thread_local_per_thread.fd`.
- Threads, tasks and the race check: §10.6.

### 2.8 Type aliases

```
alias = "type" Name "=" type [";"]
```

An alias to a struct can be used in a struct literal (`parse_type_alias`).
An alias resolves through other aliases to a type; a cycle of aliases
(`type A = B; type B = A;`) is an error, not a stack overflow
(`s2_8_alias_cycle_rejected.fd`, `test_bg240_alias_chain.fd`).

### 2.9 Modules and `use`

```
module = "module" seg {"::" seg} [";"]
use    = "use" seg {"::" seg} ["::" "*"] ["as" name] ["{" ("*" | name {"," name}) "}"]
         ["with" "{" [Cap {"," Cap}] "}"] [";"]
```

- `module a::b;` names the file's module. That name is the unit of
  visibility: an item without `pub` used from another module is an error
  (`TypeChecker_check_visibility`). The program file's module is `main`.
- `use a::b;` loads the module from, in order: `<dir of the file>/a/b.fd`,
  `<dir>/a/b/mod.fd`, the standard library directory, and the project root
  (the first ancestor directory holding `stdlib/core.fd` or `Cargo.toml`)
  (`compiler.fd`, import resolution). `core` is always loaded and needs no
  `use`.
- `use m;`, `use m::*;` and `use m { * };` make all public items of the
  module visible. `use m { a, b };` (also written `use m::{a, b};`) makes
  only `a` and `b` of `m` visible in the importing file: a function,
  constant, global, struct, enum or type alias of `m` that the list leaves
  out is an error there (`typechecker.fd:TypeChecker_check_use_list`;
  `s2_9_list_limits_rejected.fd`, `s2_9_list_type_rejected.fd`), unless the
  same file also imports the whole of `m`; `m::f()` is held to the list too.
  A name in the list that the program does not define is an error
  (`TypeChecker_check_use_lists`; `s2_9_list_unknown_name_rejected.fd`), and
  so is an empty list `{ }` (`parse_use`; `s2_9_list_empty_rejected.fd`).
  `core` is always loaded whole: a list on `use core` is an error
  (`s2_9_list_on_core_rejected.fd`).
- `use m as j;` or `use a::m;` makes `j::f()` / `m::f()` call the function `f`
  of that module, which decides between two modules that define the same name
  (`test_qualified_names.fd`).
- `with { IO, FS }` grants capabilities (§9.2).
- A version pin `use m = "1.0";` is a parse error (`parse_use` returns an error
  after reading the string).
- A `use` inside a function body is an error that says to move it to the
  top of the file (`err_use_in_function.fd`); imports are file-level.

### 2.10 extern "C"

```
extern = "extern" ["\"" abi "\""] {"include" string | "link" string}
         ( "{" {"fn" decl} "}" | "fn" decl )
decl   = c_name ["as" fides_name] "(" params ")" ["->" type] [";"]
```

From `test_ffi.fd`:

```fides
extern "C" include "<math.h>" link "m" {
    fn sqrt as pledge_sqrt(x: f64) -> f64;
}
```

- `include` adds a C header, `link` a library. `as` gives the function a
  different Fides name.
- In the program's own module, calling an extern function whose name does not
  start with `p_` needs `unsafe` (`TypeChecker_check_expr_inner`, `Expr::Call`).
- Only named functions can be passed to a C function expecting a callback
  (`TypeChecker_check_c_callbacks`; `test_c_callback_closure_fail.fd`). A
  closure is refused, its captures named, with the fix: the callback's state
  goes through the C function's user data pointer, `&mut state as *u8` in
  the call (the struct's address; parsed `&mut (state as *u8)`), and the
  callback turns it back with `ctx as *State` (`test_c_callback_user_data.fd`,
  `test_c_callback_capture_fail.fd`).

### 2.11 Domain declarations

These declarations are rewritten into ordinary items before type checking
(`compiler.fd:desugar_layers_models`, `desugar_phase8b`, `desugar_query_stmts`):

| Declaration | Becomes |
|---|---|
| `layer L(args) { fields; fn forward(…) }` | a struct, an impl and a constructor. A layer must have `forward`. |
| `model M { name: Layer(args), …; fn forward(…) }` | a struct and an impl. A model must have `forward`. |
| `component C { fields }` | a struct |
| `system S(params) { body }` | a function |
| `state S { A { on e => B, … } … }` | an enum with one variant per state, `S_initial()` and `S_handle(state, event)` |
| `on event(params) { body }` | a function `__on_event` |
| `query (A, B) { body }` (statement) | a loop over entities that have components `A` and `B` |

### 2.12 `#[…]` attributes

`fid` reads three kinds of `#[name(arg, …)]`: `#[edition(N)]` at the top
level (the file's edition), and `#[test]`, `#[should_panic]` and `#[ignore]`
before a function, which are the annotations `@test`, `@should_panic` and
`@ignore` on it. Any other attribute is an error ("unknown attribute"). `@`
annotations (§11) are the form the compiler uses. `fid test file.fd` runs the functions whose names start with
`test_` and those marked `@test`, leaves out an `@ignore` one, passes a
`@should_panic` one when it fails, and runs the `bench_` functions
(`main.fd:cmd_test_file`, `test_fns`, `test_passed`).

---

## 3. Types

Source: `parser.fd:parse_type`, `ast.fd:Type`, `typechecker.fd`.

```
type = prim | Name | Name "<" type {"," type} ">" | Name "::" Assoc ["<" … ">"]
     | "&" ["mut"] type | "*" ["mut" | "const"] type
     | "[" type ";" (int | NAME) "]" | "(" [type {"," type}] ")"
     | "fn" "(" [type {"," type}] ")" "->" type | "dyn" Trait | "_" | "!"
prim = i8 | i16 | i32 | i64 | i128 | u8 | u16 | u32 | u64 | u128
     | f32 | f64 | bool | str | void
```

### 3.1 Primitive types

| Type | Values |
|---|---|
| `i8` `i16` `i32` `i64` | signed integers |
| `u8` `u16` `u32` `u64` | unsigned integers |
| `f32` `f64` | IEEE floats |
| `bool` | `true`, `false` |
| `str` | a pointer to NUL-terminated bytes (immutable text) |
| `void` | no value |
| `!` | never returns |

`i128` and `u128` are the 128-bit signed and unsigned integers (proposal
0010). A value is two words, and each operator is a call into
`stdlib/wide.fd`, which a program that names either type imports by itself;
every backend runs that same code. The rules of §3.4 and §3.5 hold at 128
bits: overflow, division by zero and an out-of-range shift panic, and
`@wrapping` wraps. Three things differ from the narrower integers:

- A literal past 64 bits (decimal or `0x`) is an `i128` when it fits one,
  else a `u128`; the suffix `u128` / `i128` on a decimal literal, or `as`,
  says otherwise (`5u128`, `0xFF as u128`). i128's minimum is written
  `-170141183460469231731687303715884105727 - 1`: the minus is an operator.
  Such a literal is read from its digits each time it is evaluated.
  `str_to_i128(s)` and `str_to_u128(s)` read text; `i128_str(x)` and
  `u128_str(x)` give it back.
- A narrower integer widens by itself where a 128-bit one is expected (a
  declaration, an argument, a field, an operand). The other way, between
  `i128` and `u128`, and to a narrower integer, `as` is written. `as` also
  converts to and from `f64` and `f32`, as for the narrower integers
  (§4.6: toward zero, saturating, NaN is 0); past 2^53 the float nearest a
  128-bit value may be off by its last bit.
- An f-string spec (`{x:#x}`, `{x:>40}`, `{x:+}`) applies as to a 64-bit
  integer. `extern "C"` signatures do not take them, and a `comptime` value
  declared `i128` / `u128` is computed when the program runs.
- `i128` and `u128` do not mix in one operator, and neither mixes with a
  float. A shift has its left operand's type, and its amount is an `i64`.

`usize` and `isize` are the target's pointer-width integers: `u64` and `i64`
on 64-bit targets, `u32` and `i32` on wasm32 and 32-bit ARM
(`parser.fd:pd_usize_bits`, set from the target before parsing).
`char` is a type of its own, a Unicode scalar value, and a character literal
has it: `val c = 'a'` makes c a `char`. The checks treat it as an unsigned
32-bit integer: it widens to a wider integer (`val n: i64 = c`), an integer
becomes a `char` only with `as` (`n as char`; it may not fit), and `char`
arithmetic gives an integer (`'7' - '0'`). Where an integer is expected, a
character literal adapts as an integer literal does: `b == 'a'` with b a
byte, `val u: u8 = 'A'`, `v.push('x')` into a `Vec<u8>` (`tc_unchar`). It is
held in a word and prints as its number (`println('a')` prints 97). Patterns
read a character literal as an integer (`match b { 'a' => .. }`). A user
struct or enum of one of these names keeps the name. Slices: `T[:]` (§3.2).

### 3.2 Compound types

- `[T; N]`: a fixed-size array; `N` is an integer literal or, in a generic
  function, a const parameter name. Indexing is bounds-checked at run time
  (`Panic: Array index out of bounds`). A `[T; N]` with `N` a name accepts
  only an array whose elements are compatible with `T` (of any length, `N`
  being bound per call), never a value of another type, and a name `N`
  declared nowhere is an error, `unknown array length 'N'`
  (`TypeChecker_fc38_size_known`; `s3_3_array_const_str_rejected.fd`,
  `s3_3_array_const_elem_rejected.fd`,
  `s3_3_array_const_undeclared_rejected.fd`). Struct field types are not
  checked this way yet.
- `T[:]`: a slice, a read-only view of part of a `Vec` (`Slice<T>` of
  stdlib/slice.fd): `v[a:b]` (elements `a` to `b - 1`), `v[a:]`, `v[:b]`,
  `v[:]`; `s[i]` reads an element (bounds-checked), and `s.len()`, `for x
  in s` and `s[a:b]` work on it. Nothing is copied. A slice is held like a
  reference (§8.4): it is not stored, does not outlive its `Vec`, and the
  `Vec` is not changed while it lives (`test_ev12_slices.fd` and the
  `test_ev12_*_fail.fd` tests). `&[T]` is not a type
- `StrRef`: a borrowed part of a `str` (`StrRef<'a>` of stdlib/string.fd; the
  lifetime is left out as for a reference), made with `str_ref(s, a, b)`
  (bytes `a` to `b - 1`) or `str_ref_all(s)`: `.len()`, `.byte(i)`,
  `.sub(a, b)`, `.trim()`, `.find_byte(c, from)`, `.starts_with(s)`,
  `.ends_with(s)`, `.eq(r)`, `.eq_str(s)`; `.to_str()` is the one copy. It
  is held like a reference (§8.4) and does not outlive its `str`
  (`test_str_ref.fd`, `tests/leaks/views.fd`; proposal 0018).
- `(T, U, …)`: a tuple. `(T)` is `T`; `()` is the empty tuple.
- `fn(T, U) -> R`: a function value (named function or closure). The `->` is
  required.
- `&T`, `&mut T`: references (§8.4). `*mut T`, `*const T`: raw pointers (§8.5).
- `Vec<T>`, `HashMap<K, V>`, `Option<T>`, `Result<T, E>`, `Box<T>`, `Rc<T>`,
  `Arc<T>`, `Future<T>`: library and runtime types (§13).
- `Name<A, B>`: an instance of a generic struct or enum.
- `T::Item`: an associated type. For a concrete `T` it is the type `T`'s
  impl binds (`impl Iter for Counter { type Item = i64; }`); for a type
  parameter it is abstract: it matches the same associated type, a type
  parameter, or a type not yet known, and nothing else
  (`TypeChecker_assoc_concrete`; CN43). `Self::Item` inside a trait stays
  compatible with any type.
- `_`: a type to infer. In a `val`/`var` annotation it is the type the
  initializer gives in its place (`val x: _ = 5` is an `i64`, `Vec<_>` from a
  `Vec<i64>` is a `Vec<i64>`), after which the variable has that type; in
  `-> _` it is inferred from the returns (§2.1); in a parameter's type it is
  an error (`typechecker.fd:tc_fill_infer`).
- `Tensor<f64, [2, 3]>` is a shaped tensor type. A dimension is an integer,
  the name of an integer constant, or a name that stands for one size
  throughout a function's signature (`fn lin(x: Tensor<f64, [B, D]>, w:
  Tensor<f64, [D, F]>) -> Tensor<f64, [B, F]>`). Shapes are checked when the
  program is compiled (`shapecheck.fd:shape_check`, proposal 0013):
  - a call binds each name to the size of the first argument that fixes it,
    and every later use must agree (`s3_2_shape_symbolic_call_holds.fd`,
    `s3_2_shape_call_arg_rejected.fd`);
  - `a @ b` of `[.., M, K]` by `[K, N]` is `[.., M, N]`; the function
    `matmul` takes two dimensions on each side
    (`s3_2_shape_batched_matmul_holds.fd`, `s3_2_shape_matmul_rejected.fd`);
  - the operators `+ - * /` and the ordering comparisons broadcast; the
    functions `add`, `sub` and `mul` take one shape
    (`s3_2_shape_broadcast_holds.fd`, `s3_2_shape_broadcast_rejected.fd`,
    `s3_2_shape_add_function_rejected.fd`);
  - `transpose` reverses the dimensions; `-a` and an operator with a number
    keep them (`s3_2_shape_transpose_holds.fd`,
    `s3_2_shape_scalar_keeps_holds.fd`);
  - a declared shape, an assignment and a function's result must have the
    value's shape (`s3_2_shape_let_rejected.fd`,
    `s3_2_shape_assign_rejected.fd`, `s3_2_shape_return_rejected.fd`);
  - inside a function two different names are two different sizes
    (`s3_2_shape_symbolic_body_holds.fd`,
    `s3_2_shape_symbolic_body_rejected.fd`);
  - `a @ b` with more than two dimensions on the right is one product per
    leading index: `[.., M, K]` by `[.., K, N]` is `[.., M, N]`, both sides
    with the same number of dimensions and equal leading ones
    (`shapecheck.fd:shck_matmul_both`; at run time
    `tensor.fd:tensor_op_matmul_both`; `s3_2_shape_matmul_both_holds.fd`,
    `s3_2_shape_matmul_both_rejected.fd`);
  - `transpose_last(a)` (and `a.transpose_last()`) exchanges the last two
    dimensions, `[.., M, N]` to `[.., N, M]`, and `swap_axes(a, i, j)`
    dimensions `i` and `j` when both are integers or names of integer
    constants; with any other `i` or `j` the result's shape is not known
    (`shapecheck.fd:shck_transpose_last`, `shck_swap_axes`;
    `s3_2_shape_transpose_last_holds.fd`,
    `s3_2_shape_transpose_last_rejected.fd`,
    `s3_2_shape_swap_axes_holds.fd`, `s3_2_shape_swap_axes_rejected.fd`);
  - `reshape2(a, r, c)`, `reshape3` and `reshape4` give the dimensions
    written: an integer or the name of an integer constant is that size, any
    other expression a size nothing is known about (it fits any). When every
    size on both sides is a number, the two shapes must hold the same number
    of elements. `reshape(a, dims)`, whose dimensions are a `Vec`, stays
    dynamic (`shapecheck.fd:shck_reshape`; `s3_2_shape_reshape_holds.fd`,
    `s3_2_shape_reshape_rejected.fd`, `s3_2_shape_reshape_use_rejected.fd`).
  A plain `Tensor` has a shape known only at run time: it is given where a
  shaped tensor is declared and the other way round, and nothing is checked
  against it before run time (`s3_2_shape_dynamic_holds.fd`). An error names
  both shapes and the dimension that differs.
- `@shape(N, E)` gives a shape to a value that is not a `Tensor`: a buffer
  such as a `Vec<f32>`, or a view of one, that holds its elements row by
  row. It is written on a parameter (`@shape(N, E) x: &Vec<f32>`), on a
  function (the shape of its result), on a `val`/`var` and on a struct field
  (`pub @shape(E, F) gate: LlmTensorRef`); each argument is a dimension as
  in a shaped tensor type. The value's type and its code are unchanged; the
  shape is checked by the rules above for calls, declarations, assignments
  and results (`shapecheck.fd:shck_ann_shape`, `shck_param_shape`,
  `shck_ret_shape`; `s3_2_shape_buffer_holds.fd`,
  `s3_2_shape_buffer_rejected.fd`, `s3_2_shape_buffer_local_rejected.fd`). A
  field's shape is read through a variable or field whose declared type
  names the struct (`val z: LlmLayer = ..; z.gate`), and a name in it is the
  size of that name in the function that reads the field: every value of the
  struct type has the fields' shapes under the same names
  (`shapecheck.fd:shck_field_shape`;
  `s3_2_shape_buffer_field_rejected.fd`). Nothing relates the shape to the
  buffer's length: the function that fills the buffer does. stdlib/llm.fd
  states its decoder's shapes this way, so a program that hands a buffer to
  the wrong stage, or a stage the wrong weight, does not compile
  (`tests/ml/test_llm_shapes.fd`, `s3_2_shape_llm_decoder_rejected.fd`).

### 3.3 Type compatibility

`TypeChecker_types_compatible` decides whether a value of one type may be used
where another is declared. It accepts:

- equal types (after aliases are resolved);
- `!` on either side, and a type not yet known (a written `_` is first
  replaced by what it stands for, §3.2);
- a `dyn T` where a `dyn T` of the same trait, a type parameter or an
  unknown type is wanted (a `dyn A` is not a `dyn B`, and §2.5 lists what
  else is rejected);
- an associated type as §3.2 says;
- a type parameter of the current function against itself, another type
  parameter or an unknown type, not against a concrete type: in
  `fn f<T>(x: T) -> i64`, `return x` is an error (CN46). `core` and `vec`,
  whose generic code works on the words of `T`, accept a type parameter or
  an associated type on either side, as do the parameters a variadic pack
  becomes (`T__1`, `T__2`, ...); `FID_TC_LOOSE=1` accepts it everywhere
  (`tc_strict_generics`);
- `Name` against `Name<…>` (a generic used without arguments), and any two
  instances of `Vec`, `HashMap`, `Rc` or `Arc` of which at least one names no
  type arguments (`Vec`, or `HashMap::new()` where nothing says what K and V
  are). An untyped `var v = Vec::new()` / `var m = HashMap::new()` takes
  its type from its first push or insert (`v.push(1.5)`: a `Vec<f64>`;
  `m.insert(3, "x")`: a `HashMap<i64, str>`), and later ones are checked
  against it; one that is never filled and goes nowhere typed (as an
  argument, a return, a field, `&mut`, a `for`) is an error, "cannot infer
  the element type", outside core, vec and the compiler
  (`tc_strict_generics`). Two instances that name different type arguments
  are not compatible (`Vec<str>` is not a `Vec<i64>`;
  `tc_collection_instances_compatible`);
- integer to any integer (whether the value fits is a separate check, §3.4),
  and integer to float;
- tuples element by element;
- raw pointers with the same mutability and compatible pointees, `&T` to
  `*T`, a raw pointer to an integer, and an integer to a raw pointer only inside
  `unsafe` (`test_int_to_ptr_safe_fail.fd`).

It rejects a float where an integer is expected
(`safety/test_float_to_int_fail.fd`), and `str` against an integer
(`test_str_int_fail.fd`). Only the modules that implement `str` and `Vec`
(`core`, `vec`) may treat `str` as an integer; a raw word becomes a `str`
in every other module through core's wrappers (`arg_at`, `env_var`,
`read_file`, `read_line`) or `p_str_take`, and the compiler's own modules
are held to that too (`test_unsafe_word_as_str_fail.fd`, Dec 30).

### 3.4 Integer literals and narrowing

- A literal takes the integer type the context expects (`i8` … `u64`). Without
  one it takes the smallest of `i8`, `i16`, `i32`, `i64` that holds it
  (`infer_int_type`). An unannotated `val`/`var` initialised from an expression
  of only literals is an `i64`: `var i = 0;` is an `i64`.
- A literal given to an integer type must fit it (`TypeChecker_check_value_fits`):

  ```fides
  var x: u8 = 300;            // error: the literal does not fit in u8.
  ```

  A negative literal fits only a signed type.
- A value of a wider integer type, or a float,
  given to a narrower integer variable is an error; `as` converts:

  ```fides
  var big: i64 = 5000000000;
  var small: i32 = big;       // error: a i64 may not fit in i32.
  var c: i32 = big as i32;
  ```

  An expression with a literal operand (`x & 0xFF`) is exempt. The check runs
  in imported modules too.
- The check applies to `val`/`var` declarations and to `x = e`. A plain
  assignment `x = e` (to a local, a parameter or a global) also checks that
  `e` has the variable's type, as a declaration does
  (`TypeChecker_check_assign_type`): assigning a `bool` to an `i64` variable,
  or a number to a `str` one, is `cannot assign … to variable …`.

### 3.5 Integer arithmetic at run time

`+`, `-`, `*` and negation panic on overflow at the declared width, unless the
function is `@wrapping`, where they wrap. `/` and `%` by zero always panic.
A signed type's minimum `% -1` is 0 (the remainder is in range; only the
quotient `MIN / -1` overflows). Unsigned types are unsigned for division, remainder, comparison, `>>` and
printing (`test_int_width.fd`; `safety/test_overflow_add.fd`,
`test_overflow_sub.fd`, `test_overflow_mul.fd`, `test_div_zero.fd`).

---

## 4. Expressions and operators

Source: `parser.fd:parse_expr` down to `parse_primary`; types from
`typechecker.fd:TypeChecker_check_expr_inner`.

### 4.1 Precedence

From lowest to highest. Binary operators of one level associate to the left.
Levels 4 to 13 are one precedence-climbing loop, `pd_binary`, which
`parse_or` starts, with each operator's level from `pd_binop_level`.

| Level | Operators | Parser function |
|---|---|---|
| 1 | `\|>` | `parse_pipe_forward` |
| 2 | `??` | `parse_coalesce` |
| 3 | `..` `..=` (one, not chained) | `parse_range` |
| 4 | `\|\|` | `parse_or`, `pd_binary` |
| 5 | `\|` | `pd_binary` |
| 6 | `^` | `pd_binary` |
| 7 | `&` | `pd_binary` |
| 8 | `<<` `>>` | `pd_binary` |
| 9 | `&&` | `pd_binary` |
| 10 | `==` `!=` | `pd_binary` |
| 11 | `<` `>` `<=` `>=`, `is` | `pd_binary` |
| 12 | `+` `-` | `pd_binary` |
| 13 | `*` `/` `%` `@` | `pd_binary` |
| 14 | prefix `-` `!` `~` `&` `&mut` `*` `comptime` | `parse_unary` |
| 15 | postfix `.f` `.m(…)` `?.f` `[i]` `?` `as T` `~> T` | `parse_postfix` |

Edition 2027 (CN57) changes only levels 4–13 and the prefix/cast boundary.
Its binary table, again lowest to highest, is:

| Level | Operators | Parser function |
|---|---|---|
| 4 | `\|\|` | `parse_or`, `pd_binary` |
| 5 | `&&` | `pd_binary` |
| 6 | `\|` | `pd_binary` |
| 7 | `^` | `pd_binary` |
| 8 | `&` | `pd_binary` |
| 9 | `==` `!=` | `pd_binary` |
| 10 | `<` `>` `<=` `>=`, `is` | `pd_binary` |
| 11 | `<<` `>>` | `pd_binary` |
| 12 | `+` `-` | `pd_binary` |
| 13 | `*` `/` `%` `@` | `pd_binary` |

There, `-x as i32` is `(-x) as i32`; writing `-(x as i32)` keeps the other
grouping. `pd_prefix_cast_2027` preserves that explicit parenthesized form.
Edition 2026 keeps the table above and its postfix-cast rule without change.

Consequences:

- In edition 2026, `&&`, `==`, `!=`, `<`, `>`, `<=` and `>=` bind tighter
  than `|`, `^`, `&`, `<<` and `>>` here, where C, Rust and Go have `&&` on
  the other side of the bitwise operators. So that no program means what its
  author did not read, an operand of `|`, `^`, `&`, `<<` or `>>` that is a
  comparison or an `&&` written without parentheses is a parse error that
  shows both groupings: `flags & 1 != 0` is rejected; write `(flags & 1) != 0`
  (or `flags & (1 != 0)`), and `a == b & c` is rejected the same way
  (`parser.fd:pd_bit_operand_err`; `s4_1_bitand_of_comparison_rejected.fd`).
  Edition 2027 instead applies its table directly and has no such ambiguity
  error.
- `+` binds tighter than `<<` in both editions: `1 << 2 + 1` is `8`.
- In edition 2026, `as` is a postfix operator, so it binds tighter than any
  prefix or binary operator: `-x as i32` is `-(x as i32)`,
  `a + b as i64` is `a + (b as i64)`, and `*s as f64` is `*(s as f64)` (an
  error, "cannot dereference non-reference type f64", which says to write
  `(*s) as f64`; `test_fix_deref_cast_line_fail.fd`). Edition 2027 puts casts
  below unary prefix operators, as described above.
- A call's result can be called on the same line: `pick(1)(5)`,
  `fs.get(1)(5)`, `(fn(x: i64) -> i64 { return x * x; })(7)`. The parser
  reads `e(args)` as `{ val __pcall_k = e; __pcall_k(args) }`
  (`parse_postfix`; `test_fix_call_result_call.fd`). A `(` on the next line
  starts a new statement.
- `await e` and `spawn e` take a prefix-level operand:
  `await a + await b` is `(await a) + (await b)`. `yield e` is not an
  expression: edition 2026 rejects it and edition 2027 treats `yield` as an
  ordinary name (§10.2).
- `a @ b` is the matrix product, `a.matmul(b)` (§4.2). The `@` stands on the
  line of its left operand: an `@` that starts a line opens an annotation
  (`s4_2_tensor_matmul_operator.fd`).
- Assignment is a statement (§5.3), not an operator.

### 4.2 Operator typing

- Arithmetic `+ - * / %` on two integers give the wider type; with a float
  operand they give `f64` (or `f32` when neither operand is `f64`).
- Bitwise `& | ^ << >>` (and their `=` forms) take integers: a float operand is
  an error (`s4_2_bitwise_float_rejected.fd`,
  `test_bg201_float_shift_assign_fail.fd`).
- `+` on two `str` values concatenates. `+` on a typed string (`SQLString`,
  `ShellString`, `HTMLString`, `JSONString`, `PathString`) is an error.
  Any other arithmetic with a `str` operand (`"n = " + 5`, `"abc" * 2`,
  `s - 1`) is a type error, `arithmetic on a str`, whose Fix line names
  `int_to_str` or an f-string (FC37; `s4_2_str_plus_int_rejected.fd`,
  `s4_2_str_mul_rejected.fd`, `s4_2_str_sub_rejected.fd`). The runtime
  layer and `compiler/` modules, where a `str` is a machine word, are
  exempt.
- A typed string (stdlib/typed_strings.fd) is a struct, and a string
  literal does not convert to one: it is made by its constructors
  (`sql_query`/`sql_bind`, `ShellString::literal`/`shell_escape`,
  `html_literal`/`html_escape`, `json_escape`, `path_safe`/`path_within`).
  Every standard-library function that sends text to a database takes a
  `SQLString`, to a shell a `ShellString`, and an HTML page to a browser or
  mail reader an `HTMLString` (CN94; the list is in typed_strings.fd's
  header). A `str` given to one is a type error whose Fix line names the
  constructors (`s4_2_sql_sink_pg_str_rejected.fd`,
  `s4_2_shell_sink_os_system_rejected.fd`, `s4_2_html_sink_str_rejected.fd`).
  http.fd's `str` response builders refuse a `text/html` or
  `application/xhtml+xml` content type with a 500 (`s4_2_html_sink_typed.fd`).
  The file system is not a typed sink: file functions take a `str` path;
  `path_safe`/`path_within` give the empty path for an absolute path, a
  drive letter or a `..` segment (`s4_2_path_safe_confines.fd`).
- `== != < > <= >=` give `bool`. `==` and `!=` on two `str` values compare
  text. A `str` compared with a number is an error
  (`safety/test_str_int_compare_fail.fd`); to test a runtime `str` for null
  write `(s as i64) == 0`. `< > <= >=` on two `str` values are an error in a
  program too: text is ordered by `str_compare(a, b)`, negative, zero or
  positive (`s4_2_str_order_rejected.fd`, `test_bg202_str_compare.fd`).
- `&&` and `||` require `bool` operands and short-circuit.
- `!` requires `bool`; `~` requires an integer; `-` requires a number.
- `if` and `while` conditions must be `bool`, `i32` or `i64`. An integer literal
  alone is an `i8` and is rejected (`if 1 { }` is an error).
- On `vec2`/`vec3`/`vec4` values, `+`/`-` work between vectors of one size,
  `*` and `/` with a float, and swizzles (`.xy`, `.rgb`) give a vector of the
  swizzle's length.
- A struct, and the builtin `Tensor`, take an operator from a method of the
  type (proposal 0013; `typechecker.fd:TypeChecker_check_struct_operator`,
  `lower.fd:Lowerer_binop_plan`; `s4_2_struct_neg_compare_methods.fd`):
  - `a + b`, `a - b`, `a * b`, `a / b`, `a % b` call `a.add(b)`, `sub`,
    `mul`, `div`, `rem`, and have the method's type;
  - with a number on the right and a method that takes the type itself,
    `a + k` calls `a.add_scalar(k)` (`sub_scalar`, `mul_scalar`,
    `div_scalar`; `s4_2_struct_neg_compare_methods.fd`);
  - with a left operand that is no struct, `k + a` calls `a.radd(k)`
    (`rsub`, `rmul`, `rdiv`, `rrem`);
  - `-a` calls `a.neg()`;
  - `a < b`, `a <= b`, `a > b`, `a >= b` call `a.lt(b)`, `le`, `gt`, `ge`
    and have that method's type, which need not be `bool`;
  - `a @ b` calls `a.matmul(b)`;
  - `a += b` (and `-=`, `*=`, `/=`, `%=`) is `a = a + b`.
  `==` and `!=` are not taken from a method: they compare the two values
  (`s4_2_struct_neg_compare_methods.fd`).
- `stdlib/tensor.fd` (`use tensor;`) gives `Tensor` these methods. `+ - * /`
  and the ordering comparisons work element by element and broadcast: the
  shapes are aligned from the right, and each pair of dimensions is equal
  or one of them is 1. A comparison gives a tensor of 1.0 and 0.0. `a @ b`
  multiplies `[.., M, K]` by `[K, N]`. Tensor elements are `f64`: these
  operators follow float arithmetic and do not trap
  (`s4_2_tensor_operators.fd`, `s4_2_tensor_compare.fd`,
  `s4_2_tensor_broadcast.fd`). A tensor with text, `a @ k` with a number
  and a tensor compared with a number are type errors
  (`s4_2_tensor_plus_str_rejected.fd`,
  `s4_2_tensor_matmul_number_rejected.fd`,
  `s4_2_tensor_compare_number_rejected.fd`).

### 4.3 Primary expressions

- Literals (§1); `true`, `false`.
- A name: a local, parameter, constant, global or function (a function name is
  a value of `fn` type, `test_expr_values.fd`).
- A call `f(args)`; a named argument is `name: expr`.
- `Name::<T, U>(args)`: a call with explicit type arguments (§7.2).
- `Name::member` and `Name::member(args)`: an enum variant if `Name` is an enum;
  otherwise `m::f(args)` for an imported module `m` (§2.9); otherwise an
  associated function of a struct (`Vec::new()`, `Point::origin()`).
- `Name { field: expr, …, ..base }`: a struct literal, when `Name` is a known
  struct (§2.2).
- `[a, b, c]`: an array literal. Its element type is the first element's when
  that is a float, string or bool literal, an f-string or a cast, else `i64`;
  a declared `[T; n]` (`val a: [f64; 2] = [x, y]`) gives it too. Every
  element must have that type (`array element type mismatch`)
  (`parser.fd:pd_array_lit_type`, CN58).
- `(e)` and the tuple `(a, b, …)`.
- `{ stmts; expr }`: a block; its value is its last expression statement.
- `if`, `match`, closures, `try { }`, `await`, `spawn`, `comptime`:
  below. `yield` is not a primary expression (§10.2).
- `asm!("template", in("reg") expr, out("reg") expr, clobber("reg"))`: inline
  assembly. The value is `i64` with an `out` operand, otherwise `void`. The C
  backend emits it as a comment; the native Windows backend encodes it. In the
  program's own module it needs an `unsafe { }` block or an `@unsafe` function
  (§8.5).

### 4.4 Field access, methods, indexing

- `e.f` reads a field; through a reference it reads the referent's field.
  `e.0` reads field `_0` of a tuple struct (§2.2). A tuple has no `.0`:
  `p.0` of a tuple is a type error that points to destructuring
  (`val (a, b) = p;`, §5.1; `test_fix_tuple_dot_fail.fd`).
- `e.m(args)` calls a method. `Vec`, `HashMap`, `Rc`, `Arc` and the core
  struct `String` have built-in methods (§13); other types use their `impl`
  blocks. A method of a `str` is core's `str_<method>` with the string first:
  `s.len()`, `s.find(x)`, `s.split(",")` are `str_len(s)`, `str_find(s, x)`,
  `str_split(s, ",")`, checked and lowered as those calls (§13.4; CN60).
- `e[i]` indexes an array or a `Vec`; the index must be a number.

### 4.5 `?`, `??`, `?.` and `is`

- `e?` requires `Option<T>` or `Result<T, E>` and has type `T`; on `None` or
  `Err` it returns from the enclosing function with that value.
- `e ?? d` requires `Option<T>`; it is the payload of `Some`, or `d`.
- `e?.f` is an `Option`: `Some(p.f)` when `e` is `Some(p)`, `None` when it
  is `None`; `e?.m(args)` is `Some(p.m(args))` or `None`. It is the match
  `match e { Option::Some(p) => Option::Some(p.f), Option::None =>
  Option::None }` (`parser.fd:parse_postfix`): `e` is evaluated once, a
  chain `a?.b?.c` is an `Option` of the last field, and `e?.f ?? d` gives
  the field or `d` (`test_optional_chain.fd`, `s4_5_optional_chain_*.fd`).
- `e is Name` is a `bool`: an enum-variant test at run time (`x is Some`), or a
  type test (`x is i64`) (`test_is.fd`).

### 4.6 Casts

`e as T` has type `T`. It converts between numeric types, between integers
and raw pointers, between `str` and `i64`, and from a concrete type to
`dyn Trait`. Every other pair is accepted too, except a cast that makes a
reference (`128 as &i64`, `p as &T`), a `str` (`5 as str`) or a struct, an
enum, a collection, a tuple or an array (`7 as Vec<i64>`) out of a word that
is not one: outside `unsafe` each is `Safety error: casting … to … needs an
`unsafe` block` (`TypeChecker_check_cast`, `TypeChecker_check_str_cast`).
Making a raw pointer from an integer
with a cast (`n as *mut i64`) stays allowed in safe code: a raw pointer
cannot be read or written without `unsafe`. `e ~> T` is a quantisation cast
(`QuantCast`).

Numeric casts (docs/verification/semantics.md §5, §10, §20.1):

- integer to integer: the low bits are kept, read in the target type
  (`200u8 as i8` is −56);
- integer or `f64` to `f32` / `f64`: rounded to the nearest value of the
  target, ties to even; `f32` to `f64` is exact;
- float to integer: truncated toward zero; a value outside the target's
  range gives the nearest end of the range (`1.0e300 as i64` is
  `9223372036854775807`, `-5.5 as u8` is 0, `300.7 as u8` is 255), +∞ the
  maximum, −∞ the minimum, NaN gives 0. A cast never panics, on any
  backend (`lower.fd` `Lowerer_lower_f2i_sat`;
  `tests/conformance/s4_6_float_saturate_*.fd`).

### 4.7 if and match as expressions

`if c { a } else { b }` has the type of its branches; a branch that diverges
takes the other's type. Without `else` the type is `void`. A `match` used as a
value has the type of its first arm that does not diverge
(`test_if_expr_value.fd`, `test_expr_values.fd`).

### 4.8 Pipe forward

`x |> f(a)` is `f(x, a)`; `x |> f` is `f(x)`; `x |> o.m(a)` is `x.m(a)`
(`Expr::PipeForward`).

### 4.9 try blocks

`try { stmts; expr }` has type `Result<T, i64>`, where `T` is the type of the
last expression (`Expr::TryBlock`; `test_pe_try_block.fd`).

### 4.10 Closures

```
closure = "fn" "(" params ")" ["->" type] (block | "=>" expr)
```

From `test_expr_values.fd`:

```fides
fn make_adder(n: i64) -> fn(i64) -> i64 {
    return fn(x: i64) => x + n;
}
```

- Without `-> type` the return type is inferred from the body and its
  `return` statements.
- A closure captures the variables it names by value when it is created; the
  values are copied into an environment (`lower.fd:Lowerer_make_fn_env`), on
  the heap, or in the frame when the closure is only called there
  (`lw_stack_envs`). To capture by reference, capture a `&` or `&mut`.
- A closure that captures a linear variable is an error
  (`test_linear_closure_fail.fd`); one that captures a reference cannot escape
  (§8.4).

### 4.11 Compile-time evaluation

- `comptime e` and `comptime { stmts }` are evaluated while compiling
  (`compiler/comptime_eval.fd`).
- A `comptime` that cannot be evaluated is a compile error; it does not
  silently run when the program does (`s4_11_fatal_not_runtime.fd`;
  `FID_CT_FALLBACK=1` warns and runs it at run time instead).
- Comptime arithmetic is checked: overflow, a shift amount outside 0..63, a
  left shift that drops bits and division/modulo corner overflow are errors
  with the operands in the message, never silently wrapped values
  (`s4_11_arith_overflow_rejected.fd`, `s4_11_shift_amount_rejected.fd`).
- A comptime value landing in a narrower integer declaration is checked
  while compiling, and the error names the value: `val x: i8 = comptime
  (200 + 100)` is "the comptime value 300 does not fit in i8"
  (`s4_11_comptime_value_fit_rejected.fd`).
- A comptime error names the statement it failed on and the chain of
  comptime calls that produced it (`s4_11_error_trace_names_fn.fd`).
- Evaluation has a fuel budget (100 million steps by default, `FID_CT_FUEL`
  to change): a comptime that would run away is an error, never a hang of
  the compiler (`s4_11_fuel_budget_error.fd`).
- A const is comptime-known: `comptime` resolves a const's name to its
  initializer's value (`s4_11_const_computes.fd`).
- `comptime fn` marks a function for compile-time calls; a call with literal
  arguments is evaluated at compile time.
- `comptime T: type` declares a comptime type parameter of a function: a
  type parameter the caller fills by inference or `f::<T>(..)`, as any type
  parameter, whose reflection the body computes per instantiation
  (`s4_11_comptime_type_param.fd`). A generic function's comptime nodes are
  evaluated once monomorphization has filled its parameters.
- A statement `comptime if cond { .. } else { .. }` selects its branch while
  compiling: the branch not taken is not type checked, and its locals are as
  visible as any other statement's (`s4_11_comptime_if_stmt.fd`). Inside a
  generic function the selection waits for the instantiation, and both
  branches are checked as the runtime code they are
  (`s4_11_comptime_if_generic.fd`).
- `inline for v in a..b { .. }` unrolls while compiling: one copy of the
  body per iteration with the loop variable a comptime-known literal, so
  comptime expressions over it compute (`s4_11_inline_for.fd`). The range
  must be known at compile time (`s4_11_inline_for_unknown_bound_fail.fd`);
  at most 4096 iterations unroll, and `break`/`continue` are errors in the
  body (there is no loop to leave).
- A struct field carries `@annotations` as a parameter does (`@secret token:
  str`), and annotation reflection reads them: `comptime
  struct_annotations("S")` and `comptime field_annotations("S", "f")` give
  the names as a comptime Vec<str>, so compile-time code can act on the
  safety annotations a declaration carries (`s4_11_field_annotations.fd`).
  `field_names_of("S")` and `field_count_of("S")` take the struct's name
  as a string; a `comptime T: type` function gets it with `comptime
  type_name(T)` (`s4_11_secret_field_comptime.fd`).
- `comptime embed("path")` reads a file of the project while compiling, its
  bytes a comptime Vec<i64> — the one file read comptime code may do. The
  path is relative to the project root and never leaves it (`..` and
  absolute paths are errors) (`s4_11_embed.fd`,
  `s4_11_embed_escape_rejected.fd`).
- The build's target as comptime values: `target_os()`, `target_arch()`
  (str), `build_debug()` and `feature_enabled("x")` (bool) give what `@cfg`
  reads: the target a `--target` named, the host otherwise
  (`s4_11_target_query.fd`). A statement `comptime if` over them gates
  code inside a function body; `@cfg` (§12) gates whole declarations.
- `compile_error("msg")` in comptime code stops the build with the message
  (`s4_11_compile_error.fd`); `comptime_assert(cond, "msg")` checks while
  compiling — false stops the build, true leaves nothing in the program
  (`s4_11_comptime_assert.fd`). Both are comptime-only: calling one outside
  comptime code is an error.
- `comptime gen { … }` (statement) generates code (`test_comptime_gen.fd`):
  the block's value, a string, is parsed and its functions, structs, enums,
  constants, impl blocks and trait impls are added to the program. A
  generated name already declared is an error
  (`test_comptime_gen_clash_fail.fd`, `test_frontend_gen_enum_clash_fail.fd`),
  and so is a generated trait, global, type alias, extern block or `use`.
  `gensym("helper")` in the block gives a name nothing in the program
  declares (`helper__gs1`, …), for helpers that must not collide with the
  program's names (`test_frontend_gensym.fd`); it is also known in a
  `comptime fn` (`test_frontend_gensym_comptime_fn.fd`); `==` compares a
  generated struct or enum by content (`test_frontend_gen_eq.fd`). Generated
  declarations inherit the program's stated edition (or its default when none
  is stated), so precedence, prefix casts and edition keywords do not silently
  revert to the compiler process default.
- `comptime splice { ... }` / `comptime splice make(args)` (expression): the
  block's value, or the comptime fn call's, is a string that is parsed as
  one expression in the splice's place before type checking
  (docs/reference/comptime-splice.md, `test_frontend_comptime_splice.fd`,
  `test_frontend_comptime_splice_call.fd`).
- Reflection: `comptime type_name(T)`, `is_struct(T)`, `is_enum(T)`,
  `field_count(T)`, `field_names(T)`, `field_types(T)`, `enum_variants(E)`,
  `struct_size(T)`, `field_offset(T.f)`, `enum_discriminant(E.V)`,
  `function_effects(f)`, `function_capabilities(m)` (`parse_comptime_expr`;
  `test_comptime_reflect.fd`).

---

## 5. Statements

Source: `parser.fd:parse_stmt`, `typechecker.fd:TypeChecker_check_stmt_inner`.

### 5.1 Declarations

```
let      = ("val" | "var") name [":" type] "=" expr
         | "var" name ":" type                         // not yet assigned
         | ("val" | "var") "(" name {"," name} ")" "=" expr
persist  = "persist" ("val" | "var") name [":" type] "=" expr
```

- `val` binds a name that cannot be assigned again
  (`test_val_assign_fail.fd`). It does not freeze the value: methods that
  change a `Vec` may still be called on a `val`, and a field of a `val`
  struct may be assigned (`s5_1_val_field_assign.fd`).
- `var` binds a name that can be assigned. `var x: T;` declares it without a
  value; reading it before an assignment is an error (`Init error`,
  `test_init_guarantee_fail.fd`, `test_init_guarantee_cond_fail.fd`).
- A declaration may shadow an earlier one, also in the same block, with another
  type.
- A bare block `{ .. }` is a scope: its declarations end with it and what
  they own is dropped there (an `Rc` made in it gives its count back at
  the `}`; `test_cn18_block_scope_rc.fd`). A block used as a value whose
  last expression has a managed type keeps its variables to the
  function's end.
- `val (a, b) = t;` destructures a tuple; the counts must match.
- Annotations may precede a `val`/`var` (`@zeroize`, `@secret`, `@sensitive`);
  annotations before any other statement are a parse error.
- `persist` keeps a variable's value across hot reloads and across calls of
  its function: `fid run` keeps it, and the C backend keeps an integer, float
  or bool `persist` in a static slot per function (FC66). The native backends
  (`emit`, `--nat`) and wasm still start it from its initial value on each
  call, as the C backend does for a str, Vec or struct `persist`.

### 5.2 Expression statements

Any expression followed by an optional `;`.

### 5.3 Assignment

```
assign = place op expr
place  = name | name "[" expr "]" | expr "." field | "*" expr
op     = "=" | "+=" | "-=" | "*=" | "/=" | "%=" | "&=" | "|=" | "^=" | "<<=" | ">>="
```

- The left side is a place: a variable, `*p`, a field path, or an element of
  any of these: `v[i] = x`, `v[i][j] = x`, `s.items[i] = x`,
  `s.list[0].f = y`. An element of a place that is not a variable is changed
  in a copy of that place, which is stored back, outermost last; each index
  expression is evaluated once (`parser.fd:pd_place_assign`, CN59). A call's
  result is not a place ("not a place").
- `p.x.y = v` assigns a nested field.
- `*p = v` writes through a reference, or through a raw pointer inside
  `unsafe`.
- A parameter of scalar type may be assigned (`test_param_mut.fd`). A by-value
  parameter of type `Vec`, `HashMap` or a struct may not be changed — by
  assignment to it or its fields, or by a method that changes it — because the
  caller would not see the change (`TypeChecker_check_param_change`):

  ```fides
  fn f(v: Vec<i64>) { v.push(1); }   // error: 'v' is a by-value parameter of 'f'
  ```

  Take `&mut Vec<i64>` instead. `var v = v;` silences the check and gives a
  copy of its own (proposal 0004, §8.1): changing the copy leaves the
  caller's value as it was (`tests/conformance/s5_3_copy_then_change.fd`).

### 5.4 Control flow

```
if     = "if" expr block ["else" (if | block)]
while  = "while" expr block
for    = "for" name "in" expr block
loop   = "loop" block
guard  = "guard" expr "=>" (block | statement)
```

- `for x in a..b` and `for x in a..=b` iterate a range; `for x in v` iterates a
  `Vec` (elements), an array (elements) or a `HashMap` (keys).
  `for i, x in v` also gives `i` the iteration count from 0 (an i64).
  A `str` is none of these: `for c in s` is a type error; its bytes are
  `for b in str_bytes(s)` (`test_cn18_for_str_fail.fd`). `str_bytes` returns
  the bytes as `Vec<i64>`; `str_bytes_u8` the same bytes packed as `Vec<u8>`,
- `independent for i in lo..hi { out[i] = value; }` asks the compiler to
  prove the iterations independent. It is accepted only for a direct
  counted range and a body of one plain element assignment whose index and
  value are the loop variable or a literal; any other shape is a parse
  error that says what is wrong, never an unchecked assumption (EV30,
  proposal 0024; `tests/tooling/ev30_independent_unit.fd`).
- Changing the `Vec` a `for` loop walks is an error
  (`test_iter_invalidation_fail.fd`).
- A loop can carry a label, `'outer: loop`, `'outer: while` or `'outer: for`;
  `break 'outer` leaves the loop the label is on from however deep inside,
  and `continue 'outer` iterates it. Without a label `break` and `continue`
  apply to the innermost loop.
- `loop` is an expression where a value is wanted: `val x: i64 = loop { ..
  break v; .. }` binds what `break v` gives. The type annotation is required,
  and every `break` of such a loop must carry a value. Anywhere else
  `break` with a value is an error, since nothing would read the value: in
  a `loop` statement (`s5_4_loop_break_value_discarded.fd`) and in a
  `while` or `for`, which are never expressions
  (`err_break_value_while.fd`, `err_break_value_for.fd`; CN51).
- `guard c => s` is `if !c { s }`.
- `return [expr]`.

### 5.5 defer

`defer { stmts }` (braces are required). The deferred blocks of a function run
when it returns, last registered first (`lower.fd:Lowerer_emit_defers`;
`test_defer.fd`). They run at function exit, not block exit. A deferred block
runs only if its `defer` statement executed, and once however many times the
statement ran (in a loop too); a `return` before the `defer` statement does
not run it.

`errdefer { stmts }` (`errdefer` is a contextual keyword: the word followed
by `{`) is a deferred block that runs only when the function leaves
through an error: a `?` that passes an `Err` or a `None` up, or a `return`
whose value is an `Err` or a `None` (a literal or any value holding one; the
returned value's tag is read when the function returns). A normal return
runs the `defer` blocks only. The `defer` and `errdefer` blocks of an error
exit run together, last registered first, each only if its statement
executed. `errdefer` in a function that returns no `Option` or `Result` is
an error, since it could never run (`lower.fd:Lowerer_emit_defers_mode`;
`test_ev2_errdefer.fd`, `test_ev2_errdefer_fail.fd`).

### 5.6 Blocks with a meaning

| Statement | Meaning |
|---|---|
| `{ stmts }` | a nested scope |
| `unsafe { }` | allows raw-pointer and raw-memory operations (§8.5); references taken inside are not borrow-checked, but a change or read that conflicts with a borrow from outside is still an error (§8.4; `s8_4_unsafe_not_checked.fd`) |
| `sandbox { }` | revokes all capabilities (§9.3) |
| `region r [with budget(N)] { }`, `region gpu r …`, `region kv_cache r with budget(N) [window(W)] { }` | §8.6 |
| `txn { }`, `abort;` | a transaction over the function's local variables: at entry each live local is snapshotted (a string, Vec or HashMap shared copy-on-write, a struct copied with its owned fields); `abort;` (a contextual keyword, allowed only inside `txn`) puts every one back and leaves the innermost txn; reaching the end keeps the changes. The same on every backend (lowering, `Lowerer_txn_open`). Assigning a global inside a txn is an error, since it would not be rolled back; data reached through `&mut` parameters or pointers, and IO, are not rolled back (`test_txn_abort.fd`) |
| `handle { } with { … }`, `do E.op(args)`, `resume(cont, v)` | effect handlers (§9.4) |
| `select { }`, `parallel { }`, `spawn scope { }`, `cancel scope;` | §10 |
| `grad(x) { }`, `backward(loss)` | automatic differentiation; `backward` needs an `f64` or tensor. The table of the training operations' forward and backward rules (`stdlib/grad_rules.fd`) is [ml-gradient-rules.md](ml-gradient-rules.md) |
| `grad_of(f)`, `grad_of(f, k)` | the gradient of `f` with respect to its parameter `k` (0 when left out), which must be a `Tensor`: a function of f's parameters that returns a `Tensor`, to store, pass and call (`grad_of(loss)(x)`). `f` is a function of the same file, or a closure bound by `val` in the same function (`parser.fd:pd_grad_of`, proposal 0013; `s5_6_grad_of.fd`, `test_grad_of.fd`) |
| `no_grad { }` | (a contextual keyword followed by `{`) autograd recording is off inside: tensor operations add nothing to the tape, and recording comes back after the block, after an early `return` or `?` out of it, and when blocks nest. A `break` or `continue` that leaves the block keeps recording off until the function returns. `p_ag_tape_len()` counts the tape's entries (`parser.fd:pd_no_grad_body`; `test_ai70_no_grad.fd`) |
| `query (A, B) { }` | §2.11 |

---

## 6. Patterns and match

Source: `parser.fd:parse_pattern`, `parse_match_stmt`, `parse_match_expr`.

```
match   = "match" expr "{" {arm} "}"
arm     = pattern ["if" expr] "=>" body [","]
pattern = alt {"|" alt}
alt     = "_" | ["-"] int ["..=" ["-"] int | ".." ["-"] int] | string
        | "true" | "false" | name
        | Enum "::" Variant ["(" binding {"," binding} ")"]
        | Variant "(" binding {"," binding} ")"
        | "(" pattern {"," pattern} ")" | Struct "{" field {"," field} ["," ".."] "}"
binding = name [":" type-name] | pattern
```

- In a `match` statement (one that starts a statement) every arm body is a
  block: `1 => { … }`. In a `match` used as a value, an arm body may also be a
  single expression: `val s = match n { 0 => 10, _ => 20 };`. A statement
  `match x { 1 => f(), _ => g(), }` is a parse error.
- An integer pattern is a literal, negative too (`-1 =>`, CN58;
  `s6_negative_int_pattern.fd`). `a..=b` and `a..b` match ranges.
- A bare name binds the value and matches anything, unless it is a unit
  variant of the scrutinee's enum: `None =>` on an `Option` is
  `Option::None =>`, as `Some(x)` is, and binds nothing
  (`TypeChecker_bare_pattern_is_unit_variant`,
  `Lowerer_bare_pattern_is_unit_variant`; `s6_bare_unit_variant.fd`,
  `s6_bare_unit_variant_first_arm.fd`).
- `Variant(x, y)` without the enum name works when the variant can be resolved
  from the scrutinee's type or is unique (`TypeChecker_resolve_pattern_enum`).
- Bindings are names (`_` allowed), optionally with a type name
  (`Some(v: i64)`). Constructor patterns nest (`Some(Ok(x))`, LG8: parser.fd
  `pd_chain` makes the arms a chain of inner matches; `s6_nested_pattern.fd`).
- `A | B =>` matches any of its alternatives, which must bind the same names;
  an alternative inside another pattern holds no pattern of its own
  (`1 | 2 =>`, `Day::Sat | Day::Sun =>`). `(a, b) =>` is a tuple pattern
  (its names take no type), `Point { x, .. } =>` a struct pattern, and they
  nest (`(Some(a), _) =>`). EV3, CN61; `test_ev3_patterns.fd`,
  `s6_or_pattern.fd`, `s6_tuple_pattern.fd`, `s6_struct_pattern.fd`.
- An arm guard `if expr` is checked after the pattern matches
  (`test_match_guard.fd`).
- A `match` on an enum must cover every variant, and one on `bool` both values,
  unless an arm is `_` or a name (`TypeChecker_check_exhaustive`;
  `test_match_nonexhaustive_fail.fd`); a match of tuple or struct patterns,
  and of `|` alternatives, is checked element by element and field by field
  the same way (`test_ev3_tuple_nonexhaustive_fail.fd`,
  `test_ev3_struct_nonexhaustive_fail.fd`, `test_ev3_or_nonexhaustive_fail.fd`).
  A `match` on integers or strings is not checked for exhaustiveness. A
  `match` used as a value on an integer, a string or a range, with no `_`
  or binding arm, panics `no arm matched` when no arm takes the value
  (`s6_match_int_no_arm_panics.fd`); a match
  statement with no arm for the value does nothing.

---

## 7. Generics

Source: `parser.fd:parse_func`, `typechecker.fd:TypeChecker_check_generic_call`,
`compiler/mono.fd`. Design: `docs/archive/proposals/0002-real-generics.md`.

### 7.1 Declarations

```
generic-params = "<" gp {"," gp} ">"
gp             = T [":" Trait {"+" Trait}] | N ":" int-type | "const" N ":" int-type
```

- Functions, structs, enums, `impl` blocks and trait impls take type
  parameters. A function's bounds may also follow its signature:
  `fn f<T>(x: T) -> str where T: Show + Size` is `fn f<T: Show + Size>`. A
  `where` clause names type parameters of the function; a bound on an
  associated type (`T::Item: Show`) is not supported yet (CN62).
- `T: A + B` bounds a type parameter by one or more traits; every bound is
  checked at each call.
- `N: i64` (any integer type keyword) declares a const parameter; `[T; N]` in
  a parameter takes the array's length (`test_const_generic.fd`).
- Structs and `impl` blocks take const parameters too, written `const N:
  usize` (or `N: i64`): `struct Matrix<T, const N: usize>` takes a number as
  its argument (`Matrix<i64, 3>`), and the size is part of the type, so
  `Matrix<i64, 3>` and `Matrix<i64, 2>` are different types. A function
  generic over `N` (`fn trace<const N: usize>(m: Matrix<i64, N>)`) gets `N`
  from the argument's type, and in `impl<T, const N: usize> Matrix<T, N>`
  every method sees `N` as a constant; each size is its own instantiation
  (`test_const_generic_struct.fd`, `test_const_generic_impl.fd`). A const
  parameter's type must be an integer type
  (`test_diag_parse_struct_const_type_fail.fd`). A size mismatch is an
  error that still names the internal form of the number, e.g. `expects
  'Matrix<i64, __const_2>', got 'Matrix<i64, __const_3>'`
  (`test_const_generic_struct_size_fail.fd`).
- A bound or `where` clause naming a trait declared nowhere is an error at
  the declaration (`fn pr<T: Shwo>`: ``unknown trait 'Shwo' in the bound `T: Shwo` ``), with a
  did-you-mean Fix line (FC44; `s7_1_unknown_bound_trait_rejected.fd`,
  `s7_1_unknown_where_trait_rejected.fd`). Bounds on `impl` blocks and on
  trait method declarations are not checked this way yet.
- In a generic body each type parameter is compatible with itself only
  (§3.3): `fn conv<T, U>(x: T) -> U { return x; }` is an error at its
  declaration (FC46; `s3_2_type_param_other_rejected.fd`).
- Generic functions are monomorphised: each set of type arguments gets its own
  copy (`mono.fd`).

### 7.2 Calls

- Type arguments are inferred from the arguments, and from the expected type
  when only the result mentions a parameter (`val z: i64 = zero();`).
- A type parameter that nothing gives is an error:
  `cannot infer the type parameter 'T' of 'make'`
  (`safety/test_generic_unbound_fail.fd`).
- An argument that does not implement a bound is an error:
  `i64 does not implement Show (required by T: Show in 'twice')`
  (`safety/test_generic_bound_fail.fd`).
- An integer literal given for a type parameter is an `i64`.
- `f::<T, U>(args)` gives the type arguments; their number must equal the
  function's type parameters (`mono.fd:mono_turbofish_callee`;
  `test_diag_turbofish_count_fail.fd`). Only a plain function name takes a turbofish.
- A reference cannot be a generic argument (§8.4).
- Methods of a generic `impl` are typed per receiver: on a `Slot<f64>` the
  method's `T` is `f64`. On a value written without type arguments (a bare
  `Option`) `T` is `i64`.

---

## 8. Memory and ownership

### 8.1 Values and handles

- Numbers, `bool`, structs, enums, tuples and arrays are values: assignment and
  by-value passing copy them.
- `Vec`, `HashMap` and `str` behave as values too: assigning one gives an
  independent value. The data is shared until one side writes; the first
  write copies it (`core.fd:Vec_share`, `vec_own`; ownership rule of
  proposal 0004, `lower.fd` `LOWER_RC = true`):

  ```fides
  var a: Vec<i64> = Vec::new();
  a.push(1);
  var b = a;
  b.set(0, 99);
  b.push(2);
  print(a.len());   // 1, and a.get(0) is still 1
  ```

  Copying a struct copies the collections it holds the same way: after
  `var t = s; t.v.push(2)`, `s.v` is unchanged.
- `str` values are immutable, so sharing one is not observable.
- Only `@linear` struct types move (§8.7).

### 8.2 Run-time checks

Indexing a `Vec` or an array out of bounds, `unwrap` of `None` or `Err`,
`first`/`last` of an empty `Vec`, overflow and division by zero panic: the
program prints `Panic: <message>` and a stack trace on stderr and exits with
status 1 (`safety/test_oob_vec_get.fd`, `test_unwrap_none.fd`,
`test_empty_vec_first.fd`).

**The panic rule** (CN74, proposal 0012; `fid run` implements it in
full, and native Windows executables (pe_ir) for all but CPU faults. The
other compiled backends land the same rule leg by leg — until then
a task's panic still ends the program there, as it did everywhere
before):

- A panic is confined to the task or thread that raised it. It prints
  `Panic: <message>` and the stack trace on stderr at the moment it
  happens, the task ends, and the program goes on. A panic in `main`
  still ends the program with status 1 — as does one that reaches
  `main` through the propagation below (`test_task_panic_fail.fd`,
  `test_task_panic_contained.fd`, `test_task_panic_detached.fd`).
- `await` of a panicked task panics in the awaiting task with the same
  panic: the failure travels the task chain one hop at a time
  (`test_task_panic_two_hops.fd`). Silence is impossible by accident —
  the only way not to receive a task's panic is to read it first:
  `task_panicked(t)` observes it without propagating (the supervisor's
  interface), and `task_result` / `p_co_result` stay raw word reads. A
  panicked task's result word is meaningless. Code that can fail and
  must go on returns `Result` or `Option` instead; `@no-panic` and
  `@crashfree` prove a function cannot panic (§12).
- A panic of the runtime itself — the deadlock detector, the scheduler,
  the allocator — is not confined: it ends the program.
- It prints `Panic: <message>` and the stack trace on stderr, flushes
  stdout (what the program printed before is not lost), and a panic
  that ends the program exits with status 1.
- The message ends with the panic's place, ` at <file>:<line> in
  <function>`: the innermost frame of the program outside core, so a panic
  inside `Vec`'s code, `unwrap` or `panic(...)` names the line that called
  it (CN73). The trace that follows has a line per frame, innermost first,
  core's `panic` left out, a repeated frame counted:

  ```
  Panic: Integer overflow on addition at src/calc.fd:13 in add
  stack trace:
      add at src/calc.fd:13
      main at src/calc.fd:19
  ```

  The file is as the build was given it when relative, from `stdlib/` for
  the standard library, else by its name alone. Every backend prints each
  frame's line, a C build from line rows the assembler writes into a
  section of its own (`__p_lt`), at no cost per call; a function the C
  compiler inlined is still a frame of its own. The rows need GCC or clang
  on x86-64 or AArch64 ELF, or clang on Windows; with tcc, cl, MinGW GCC,
  macOS and WebAssembly a frame shows its file only (`    add
  (src/calc.fd)`) and inlined code is its caller's frame.
  `FID_C_LT_OFF=1` writes no rows; `ccompile -g` keeps a frame record per
  call instead. `fid run` also prints an overflow's operands (`... on
  addition: 9223372036854775800 + 100 at ...`).
  Test: tests/tooling/cn73-panic-place-check.sh.
- Nothing unwinds: no drop or cleanup code runs after a panic. Memory, files
  and sockets are given back by the operating system when the process ends.
  What a dead task owned therefore stays allocated (the owner counts are
  atomic: it is a leak, not a corruption) and a mutex it held stays locked —
  a service that restarts tasks bounds the leak, and per-task arenas
  (proposal 0005) are the structural answer.
- A stack overflow is a panic: `Panic: Stack overflow` (an OS guard page
  catches it; status 1). `fid run` stops at its recursion limit first, a
  panic that names the flag (CN80):

  | Build | How deep a recursion may go | What stops it |
  |---|---|---|
  | `fid run` | 20,000 nested calls by default; `--max-recursion N` sets it, `0` removes it | `Panic: Recursion depth limit (N) exceeded ...`, then (with `0`) the host stack: `Panic: Stack overflow` |
  | `ccompile`, `emit`, `--nat`, Linux targets | as deep as the thread's stack holds (10,000 frames of a small function fit, the test below) | `Panic: Stack overflow` |
| `fid run --fast` | skips 21 heavy iropt passes (`inline`,`fold`,`dce`,`tailcall`,`gvn`,`licm`,`iv`,`promote`,`sccp`,`spec`,`devirt`,`gconst`,`dse`,`dalloca`,`tagcse`,`simplify`,`branchfold`,`branchfacts`,`ipcp`,`closuredevirt`,`hofspec`,`dynspec`,`fielddevirt`,`soleown`,`vecsroa`) | same as without `--fast`; builds 2-3x faster; meant for iterative editing |
| `fid run --watch` | recompiles and reloads the module on every source change (in-process hot reload) | same as without `--watch`; `--watch-interval N` sets the poll interval in ms (default 500) |



  `tests/bootstrap/test_cn80_deep_recursion.fd` recurses 10,000 deep with the
  same result on every backend. A memory fault in
  `unsafe` code is reported the same way, as `Panic: Invalid memory access
  (null or dangling pointer)`.
- In a bare-metal build (`fid emit --bare`) a panic calls the program's
  `@panic_handler` function if it has one, else prints on COM1 and halts.

**Tasks are not killed.** Cancelling a task (`task_token_cancel`, a token's
deadline from `task_token_with_timeout`, `task_scope_cancel`) is a request
the task sees at its next checkpoint: a cancellable wait
(`task_sleep_cancellable`, `task_recv_cancellable`,
`task_wait_read_cancellable`/`task_wait_write_cancellable`,
`task_join_cancellable`) returns early and reports that it was cancelled,
and the task returns along its normal path, so its drops and `defer` blocks
run. A task that reaches no checkpoint runs to its end. No backend has a
mid-way kill: it would skip the drops of what the task owns, and nothing
unwinds. `fid run` interleaves tasks as the C and native runtimes do,
switching at yields, sleeps, awaits, joins and channel receives
(docs/reference/tasks.md, `test_task_interleave.fd`).

### 8.3 What is freed automatically

There is no garbage collector and no general destructor mechanism. The compiler
frees:

- the `str`, `Vec`, `HashMap` or `Box` a variable owns, with what it holds,
  when the variable's scope ends and when the variable is assigned again
  (the ownership rule of proposal 0004, §8.1: a place that keeps a value
  takes an owner of its own, `Lowerer_rc_own_value`, and an owner is
  dropped with `Lowerer_rc_drop`; `tests/leaks/`, checked by
  `scripts/leak-check.sh`, since freeing shows in no program's output);
- the temporaries of a statement that nothing kept, at the statement's end
  (`Lowerer_lower_stmt`);
- for a local declared with an explicit struct type whose struct has a method
  `drop`, that method is called at function exit, last declared first
  (`Lowerer_lower_let_stmt`, `Lowerer_emit_drops`; `test_drop.fd`).

A value turned into a word (`f() as i64`) and memory from `p_malloc` are the
program's to free; a value a global holds lives until the process exits.

### 8.4 References

`&e` and `&mut e` make references; `*r` reads through one. Methods and field
access read through references automatically.

**Borrow rules** (`compiler/borrowck.fd`, after type checking; mode
`--borrowck=on` by default, also `warn` and `off`):

1. `&mut x` is an error while any borrow of `x` (or of a related path such as a
   field) is active (`test_borrowck_fail.fd`).
2. `&x` is an error while `&mut x` is active.
3. Changing `x` — assignment, field or index assignment, write through it, or a
   changing method — is an error while a borrow of `x` is active
   (`test_field_borrow_fail.fd`). A user method taking `&mut self` is a
   changing method whatever its name, `get` or `first` included (FC40,
   `bc_user_mut_method`; `s8_4_mut_method_named_get_rejected.fd`).
4. Reading `x`, or a field path of it, is an error while a mutable borrow of
   it, of a field under it or of a path above it is active
   (`test_lg3_read_during_mut_borrow_fail.fd`,
   `s8_4_read_while_mut_borrowed_rejected.fd`). A mutable borrow of `s.y`
   does not stop a read of `s.x`, and a shared borrow does not stop a read.

A borrow ends at the borrower's last use. `&s.x` and `&s.y` may coexist.

Inside `unsafe { }` a reference taken is neither checked against rules 1
and 2 nor recorded as a borrow (`borrowck.fd` `unsafe_depth`;
`s8_4_unsafe_not_checked.fd`). Rules 3 and 4 still hold there for borrows
taken outside the block: assigning or reading `x` inside `unsafe` while an
outer `&x` / `&mut x` is live is an error, and so is changing a Vec a `for`
loop iterates over (`check_mutation`, `check_read`).

**Escape rules** (`compiler/escape.fd`): references are second-class.

- A reference may be passed to a call, held in a local, and returned when it
  comes from a reference parameter. `Option`, `Result` and tuples may hold
  references in those same places.
- A function may not return a reference to a local or to a by-value parameter
  (`test_escape_return_fail.fd`).
- A reference may not outlive the block of what it points to
  (`test_escape_scope_fail.fd`):

  ```fides
  var a: i64 = 1;
  var r: &i64 = &a;
  {
      var b: i64 = 2;
      r = &b;          // error: 'r' would outlive 'b'
  }
  ```

- A reference may not be stored: not in a struct field, enum variant, array,
  `Vec` (`v.push(&x)`, `test_escape_store_fail.fd`), `Box`, global, or through
  another reference; not passed to a non-reference parameter of a generic or
  storing function; not sent to another task (`spawn f(&x)`). A reference to a local
  (or a closure capturing one) may not be passed, after the first argument,
  to a runtime builtin that keeps it:
  `p_vec_push`/`set`/`insert`/`resize`, `p_map_insert`/`set`,
  `p_chan_send`, `p_tls_set`, `p_atomic_store`/`cas`, `p_thread_spawn`,
  `p_co_go`, `p_co_async` (FC45, `escape.fd:esc_keeps_arg_builtin`;
  `s8_4_ref_to_keeping_builtin_rejected.fd`). The exception
  is a struct with a lifetime parameter: `struct View<'a> { r: &'a T }` may
  hold a reference in a field, and a value of it is held like a reference
  (rooted where its fields point; a local, a parameter, a result or a field
  of another such struct, never stored; `test_frontend_lifetime_struct.fd`,
  docs/reference/borrowchecker.md).
- `&&T` and `&mut &T` are errors.
- A closure that captures a reference is rooted like that reference
  (`test_escape_closure_fail.fd`).

**Lifetimes** (`fid` only; parser, `compiler/escape.fd`, `compiler/borrowck.fd`).
Without them, which reference parameters a function's result borrows from is
inferred from its body. A signature can name it instead:

```fides
fn first<'a>(x: &'a i64, y: &i64) -> &'a i64 { return x; }
```

- Lifetimes are declared in the function's `<...>` (`'b: 'a` bounds are
  accepted and not used); `'static` needs no declaration. A lifetime of the
  result must be one a parameter carries. Either mistake is a parse error
  (`test_frontend_lifetime_undeclared_fail.fd`).
- The result borrows from exactly the parameters whose type carries one of the
  result's lifetimes: callers see that, not the body's inference, and a body
  returning a borrow of another parameter is an error
  (`test_frontend_lifetime_body_fail.fd`).
- `val r = first(&a, &b)` makes `r` a borrower of `a` (the first tied
  argument written `&path`), so the borrow rules above hold across the call
  (`test_frontend_lifetime_borrow_fail.fd`; `test_frontend_lifetime.fd`).
- The type stays `&T`: the names are kept as `@lifetime` annotations on the
  parameters and the function. Lifetimes on trait-method signatures are kept
  and an impl's method may tie its result only to the parameters the trait's
  ties it to. A struct may declare lifetime parameters
  (`struct View<'a> { r: &'a T }`) to hold a reference (escape rules above);
  `View<'a>` is the type `View`.

Passing `&c` where `&mut Counter` is expected is a type error
(`test_mut_ref_fail.fd`).

### 8.5 unsafe and raw pointers

`*mut T` and `*const T` are raw pointers. In the program's own module these
need an `unsafe { }` block or an `@unsafe` function
(`TypeChecker_require_unsafe`):

- reading through a raw pointer (`test_deref_safe_fail.fd`) and writing
  through one;
- `p_malloc`, `p_alloc`, `p_free`, `p_realloc`, `p_memcpy`, `p_memset`
  (`test_malloc_safe_fail.fd`);
- making a pointer from an integer (`test_int_to_ptr_safe_fail.fd`);
- calling an `extern "C"` function whose name does not start with `p_`;
- calling an `@unsafe` function, method or associated function
  (``calling the @unsafe function f() needs an `unsafe` block``;
  `test_unsafe_call_user_fail.fd`);
- inline assembly `asm!(...)` (`test_asm_unsafe_fail.fd`).

The rules hold in the program (also when it declares `module x;`), in every
module it imports, in the standard library and in the compiler's own
modules; only the trusted base, `stdlib/core.fd` and the runtimes
`stdlib/pe_runtime/` and `stdlib/linux_runtime/`, is exempt, each file for a
reason written in docs/reference/safety-rules.md. An `unsafe` block without
a `// SAFETY:` comment (on its line or right above it) is an error of
`fid lint`. `&T` converts to `*mut T` without
`unsafe`. A double free panics with `Double free`, a free of anything that is
not a live block with `Invalid free` (`test_double_free_fail.fd`,
`test_bad_free_fail.fd`).

### 8.6 Regions

`region r { … }` is a scope. `region r with budget(N) { … }` adds up the
compile-time sizes of the `val`/`var` declarations in the block (an integer's
width in bytes, 8 per `f64` or reference, 16 per `str`, 24 per `Vec`, 48 per
`HashMap`, 8 per struct field; `TypeChecker_type_size`) and
reports an error when the sum exceeds `N` (`TypeChecker_check_stmt_inner`,
`Stmt::RegionBlock`; `test_budget_fail.fd`). Heap allocations in the block
count too: one whose size is known at compile time is added to the sum
(`p_malloc(N)` with a constant `N`, 24 per `Vec::new()`, an f-string of
text, integers and bools: its literal bytes, 20 per integer, 5 per bool, 1);
any other is an error (`… allocates on the heap: '.push()'`): growing
methods (`push`, `insert`, `clone`, `to_str`, …) on a `Vec`, `HashMap` or
string, string `+`, an allocating builtin, a constant-size allocation inside
a loop in the region, and a call to a function that allocates, itself or
through what it calls (`TypeChecker_budget_call`, `TypeChecker_compute_heap_alloc`;
`test_budget_heap_fail.fd`). A method called on a value of a user type that
allocates only through another method call is not seen, and neither is a
region nested in an expression (a closure). The `kv_cache` region's budget
is not held to the heap rule: the cache is bounded by its window. `region kv_cache` requires a
budget (`test_kv_cache_fail.fd`); `region gpu` has the same check
(`test_gpu_region_fail.fd`). A variable declared in a region is not visible
after it (`regions/test_region_escape.fd`). What a region's variables own is
dropped by the ownership rule (§8.3; `test_mem_owned_drop.fd`), at the
region's end with an arena (below; `Lowerer_rc_scope_close`,
`Inst::RegionEnd`), otherwise with the scope around it. Anything else
allocated in a region lives on while something owns it.

**Nothing uses a region's memory after its end** (CN53). Region lifetimes
use the static lexical-depth relation in `compiler/escape.fd`: a local's
storage outlives every block and region nested in its declaring scope. A
reference or raw-pointer target may retain a local root only when the target's
scope is no deeper than that root, so outer storage may be borrowed inside a
nested region but inner storage may not be retained outside it. A function
result may retain a parameter-tied root, but not a root to a function local.
Casting a reference to a raw pointer changes the handle's type, not its root,
and cannot bypass these checks (`om162_region_lifetime_unit.fd`,
`s8_6_nested_region_lifetimes.fd`,
`s8_6_cast_ref_leaves_region_rejected.fd`). Owned values leaving a region are
a separate case: ownership and, with an arena, copy-out keep them valid as
described below. What is checked, on every backend:

- A reference into a region may not leave it: not by a variable, field or
  closure declared outside, a `return`, a `break` or `continue`, a channel
  or a spawned task (the §8.4 escape rules, `compiler/escape.fd`: a region
  is a block; `s8_6_ref_leaves_region_rejected.fd`,
  `regions/test_region_ref_escape_fail.fd`). A raw pointer made from such a
  reference is held by the same rule.
- A handle made inside a region (`x as i64`, `x as *mut T` of a `str`, a
  collection, a struct or a function value) needs `unsafe`: casting
  `Vec<str>` to `i64` inside region `r` needs an `unsafe` block
  (`TypeChecker_check_cast`; `regions/test_region_handle_fail.fd`). Turning
  an integer back into a handle needs `unsafe` anywhere (§8.5), so a handle
  into a region is followed only in code that vouches for it.
- A value (a `str`, `Vec`, `HashMap`, `Box`, struct, enum or closure) made
  in a region and kept outside it (a variable or field declared before it,
  an element of an outside collection, a return value, `?`, `break`, a
  global, a channel send, a spawned task's argument, a closure, across an
  `await` in the region) is not freed with the region: it gets an owner of
  its own (proposal 0004) and, where the region has an arena, it is copied
  out of it first (`regions/test_region_escape_paths.fd` on every backend;
  `tests/leaks/region_escapes.fd` in the leak gate with the arenas on and
  off).

A C build made with `FID_REGION_ARENA=1` (proposal 0005; not the default)
gives each region an arena, except a region that awaits, a `gpu` and a
`kv_cache` region. What the region allocates comes from the arena and goes
back at its end at once; a value kept outside the region is copied out
first, so programs print the same with or without arenas. Other backends
have no arenas: a region's blocks are ordinary heap blocks freed when
their last owner drops them. An arena makes a region faster, not safer.

### 8.7 Linear types

A struct annotated `@linear` is used exactly once (`TypeChecker_consume_var`,
`TypeChecker_pop_scope`):

- using it a second time is an error (`was already consumed (moved)`,
  `test_money_linear_fail.fd`);
- leaving its scope without using it is an error (`is linear but was never
  consumed`, `test_banking_lost_money_fail.fd`);
- using it inside a loop is an error (`test_loop_linear_fail.fd`);
- assigning a new value while the old one is unused is an error;
- a closure may not capture it.

After an `if`, a linear variable counts as used only if both branches used it.

---

## 9. Effects, capabilities and sandbox

### 9.1 Effects

Every function has an inferred set of effects (`TypeChecker_compute_func_effects`,
`TypeChecker_scan_expr_for_effects`), propagated through calls to a fixpoint:

| Effect | Produced by |
|---|---|
| `IO` | `print`, `println`, `print_int`, `print_float`, `print_str`, `p_print_*`, `p_eprint_str`, `p_file_*`, `p_dir_*`, `p_process_*`, `p_clock_*`, `p_time_now`, `p_getenv`, `p_env_get`, `p_read_line`, `p_read_stdin`, `p_os_random_u64`, `p_system`, `p_mkdir`, `p_rename`, `p_remove` |
| `Net` | `p_socket_*`, `p_net_*`, `p_http_*` (except names containing `build` or `parse`), `p_tls_*`, `p_dns_*` |
| `Spawn` | `p_spawn_process`, `p_spawn_thread`, `p_thread_spawn` |
| `Diverge` | `p_panic` |
| `Alloc` | `p_vec_new`, `p_vec_push`, `p_map_new`, `p_map_insert`, `p_string_concat`, other `p_*` allocation builtins, `p_kv_cache_*` |
| `Read`, `Write` | `p_kv_cache_*` |
| `Diff` | `p_tensor_*` operations, `p_quantize_q8`, `p_dequantize_q8`, `p_qmatmul` |
| `Noise` | `p_dp_noise`, `p_dropout`, `p_gaussian_noise` |
| `Comm` | `p_all_reduce`, `p_broadcast`, `p_all_gather`, `p_scatter`, `p_send_tensor`, `p_recv_tensor` |

A function declares effects after its return type: `!IO`, `!{IO, Net}`, or `!{}`
for none. For a top-level function with a declaration, an inferred effect that
is not declared is an error (`TypeChecker_verify_declared_effects`):

```fides
fn bad() !{} {
    print("not pure!");    // error: inferred effect '!IO'
}
```

- Declared names are checked, on functions and `impl` methods: a name must
  be one of the effects above, `Yield`, `Pure` (every effect but `IO`, `Net`
  and `Spawn`), or a user effect a `do E.op(..)` or a handler of the program
  names (CN47); any other name is an error, `declares unknown effect 'X'`
  (`TypeChecker_check_effect_names`, `tc_known_effect`;
  `s9_1_unknown_effect_name_rejected.fd`, `s9_1_user_effect_name_accepted.fd`).
- Higher-order functions are effect-polymorphic. Inside
  `fn apply(f: fn(i64) -> i64, x: i64) -> i64`, a call through `f` adds no
  effect; each call of `apply` adds the effects of the function passed: a
  named function's inferred effects, a closure's body's, nothing when the
  caller forwards its own function parameter, and every effect for any other
  function value (`TypeChecker_register_ho`, `TypeChecker_passed_fn_effects`;
  `effects/test_effect_ho_instantiation.fd`). So a `!{}` function may call
  `apply(pure_inc, 41)`.
- Effects of `impl` methods are not compared with their declarations; a call
  from a function with a declaration to a method whose declared effects it
  lacks is an error (`TypeChecker_check_method_call_rules`).

### 9.2 Capabilities

`use m with { IO, FS }` grants capabilities. When any import of the program has
a `with` clause, the program runs in strict mode: a call that needs a
capability not granted is an error (`TypeChecker_collect_capabilities`,
`TypeChecker_check_capability`; `capability/test_cap_deny_io.fd`):

| Capability | Calls that need it |
|---|---|
| `IO` | `print`, `println`, `print_int`, `print_float`, `print_str` |
| `FS` | `read_file`, `write_file`, `file_open`, `file_read`, `file_write` |
| `Net` | `http_get`, `http_post`, `socket_connect`, `socket_send`, `socket_recv` |
| `Spawn` | `spawn`, `exec`, `system`, `p_thread_spawn` |
| `Alloc` | `p_malloc`, `p_free`, `p_malloc_persistent`, `p_arena_save`, `p_arena_restore` |
| `Crypto` | `p_os_random_u64`, and every function of the cryptography modules `crypto`, `sha256`, `sha512`, `ed25519`, `x25519`, `crypto_bind`, `crypto_bind_rsa`, `crypto_bind_unix`, `tls_crypto` (`tc_crypto_module`, `TypeChecker_check_crypto_call`); their calls to each other need nothing |

The check runs in every function except those of `core`, and it follows
calls: a call needs the capabilities of everything the callee reaches at any
depth, and the error names the chain (`TypeChecker_compute_cap_needs`,
`TypeChecker_check_cap_transitive`; `capability/test_cap_transitive_chain.fd`):

```text
error[E090]: Capability error: 'level1()' requires 'IO' capability, reached
through level1 -> level2 -> level3 -> print (not granted to module 'main')
```

The runtime primitives count the same way as the table's names:
`p_print_*`, `p_eprint_str`, `p_read_line`, `p_read_stdin` are `IO`;
`p_file_*`, `p_dir_*`, `p_fs_read`, `p_fs_write`, `p_mkdir`, `p_rename`,
`p_remove` are `FS`; `p_socket_*`, `p_unix_*`, `p_net_*`, `p_tls_*`,
`p_dns_*` and `p_http_*` (except names containing `build` or `parse`) are
`Net`; `p_process_*`, `p_spawn_process`, `p_spawn_thread`, `p_system` are
`Spawn`. The needs are a fixpoint over the call graph, so wrappers and
recursive cycles carry what they reach. A method call is looked up as
`Type.method` with the receiver type the checker infers; one whose
receiver type is not known carries the needs of every method of that name
in the program.

A call through a function value follows the same provenance rules as the
effect system: a named function carries its direct and transitive needs, a
closure carries the calls in its body, and a higher-order call checks the
function values passed to its function-typed parameters. Forwarding the
caller's own function parameter defers the check to its call site; a value
whose target is unknown conservatively needs every transitive capability.
A named raw allocation primitive still needs `Alloc` at that call
(`TypeChecker_check_cap_indirect`, `TypeChecker_check_cap_fn_args`;
`tests/tooling/cn48_capability_unit.fd`).

Two capabilities do not propagate the same way. `Alloc` guards the raw
memory primitives at their own call sites only: every managed value
allocates, so a transitive `Alloc` would be every function. `Crypto`
propagates from the functions of the cryptography modules — a caller of a
wrapper around `crypto_sha256_hex` needs it — but not from
`p_os_random_u64`: core's hash maps seed themselves from it, and a
transitive bit there would make every map a cryptographic operation
(`TypeChecker_check_crypto_call`). `FID_CAP_TRANSITIVE=0` keeps the
direct name checks only.

### 9.3 sandbox

Inside `sandbox { }` every call in the table above is an error, whatever has
been granted (`Sandbox error: 'print()' requires 'IO' capability`,
`test_sandbox_fail.fd`). So is a call to anything whose effects include
`IO`, `Net` or `Spawn`: an IO builtin (`p_file_read`, `p_getenv`,
`p_socket_*`, …), a function whose inferred effects (transitive, as for
`!{}`) include one, a method of a user type that does, a higher-order
function given such a function, and a call through a function value
(`Sandbox error: 'logit()' has effect '!IO'`, `TypeChecker_check_sandbox_call`;
`test_sandbox_helper_io_fail.fd`, `test_sandbox_file_read_fail.fd`). So is
code whose effects are not known: a C function declared `extern "C"`, a
function loaded at run time (`p_dl_*`), a raw system call, inline assembly,
and any function or method that reaches one of them through its callees
(`TypeChecker_compute_ffi_reach`; a call `x.m()` whose receiver type is not
known counts when any method named `m` reaches C code;
`test_sandbox_ffi_fail.fd`). Pure functions may be called.

### 9.4 Effect handlers

```
handle   = "handle" block "with" "{" handler {"," handler} "}"
handler  = Effect "." op "(" [param {"," param}] ")" ["->" Type] "=>" block
param    = name [":" Type]
do       = "do" Effect "." op "(" [args] ")"
do_stmt  = do ";"
           | ("val" | "var") name [":" Type] "=" do ";"
           | name "=" do ";"
resume   = "resume" "(" "cont" "," expr ")"
```

`do E.op(args)` inside the `handle` block runs the matching handler with the
arguments bound to its names. In the handler, `cont` is the rest of the
`handle` block after the `do`, and `resume(cont, v)` runs it
(`test_effect_handler.fd`, `test_effect_resume.fd`, `test_effect_noresume.fd`).
A handler that does not resume ends the `handle` block: the rest after the
`do` does not run.

Types (CN69, `TypeChecker_check_handle`, `TypeChecker_check_do`):

- A handler's name has the type it writes (`Log.msg(s: str, n: i64)`); a
  name written without one has the type of the first `do`'s argument for it
  (an integer literal: `i64`; a handler no `do` runs: `i64`). Every `do`
  passes one value for each name, each of that name's type
  (`s9_4_handler_typed_str_i64.fd`, `s9_4_handler_typed_f64.fd`,
  `s9_4_handler_typed_struct.fd`, `s9_4_handler_param_type_from_do.fd`,
  `s9_4_do_arg_type_rejected.fd`, `s9_4_do_arity_rejected.fd`). A `str`,
  `Vec` or struct argument reaches the handler whole: the name owns a copy
  of it as a `val` does, dropped at the handler's end (`tests/leaks/
  effect_values.fd`).
- A `do` has a value only as the whole right side of a `val`, a `var` or an
  `=`: `val x = do E.op(..);`, `x = do E.op(..);`. That value is the `v` of
  the handler's `resume(cont, v)`, and its type is the handler's `-> T`, else
  the `val`'s or the assigned variable's type, else the type of the value
  the handler's first `resume` gives (checked with only the handler's
  names); when none gives it, it is an error. Every `resume` of a handler
  gives a value of that type (`s9_4_do_value_val.fd`,
  `s9_4_do_value_assign.fd`, `s9_4_do_value_struct.fd`,
  `s9_4_do_value_type_from_resume.fd`, `s9_4_do_value_in_loop.fd`,
  `s9_4_resume_value_type_rejected.fd`,
  `s9_4_do_value_unknown_type_rejected.fd`). A `do` statement ignores the
  value. When the handler does not resume, the name is never bound
  (`s9_4_do_value_no_resume.fd`).
- A `do` that gives a value may not be a statement of an `unsafe`, `region`,
  `txn`, `sandbox`, `grad` or `query` block itself (an `if` or `match` in it
  is fine): those blocks' statements are lowered one by one, with no rest to
  resume into (`s9_4_do_value_in_unsafe_rejected.fd`).

Which handler (CN69):

- A `do` runs the handler of the innermost `handle` block around it, in the
  same function, that handles `E.op`. A `do` no such block covers is an
  error, "no handler for `do E.op`" (`s9_4_do_no_handler_rejected.fd`):
  handlers are lexical, so a `do` in another function
  (`s9_4_do_outside_handle_rejected.fd`) or in a closure
  (`s9_4_do_in_closure_rejected.fd`, a closure may run after the block) is
  not covered. The compiler lowers a `do` that reaches it uncovered anyway to
  a panic naming the operation, `no handler for effect operation E.op`.
- A handler's own body is not inside its `handle` block: a `do` there runs a
  handler of a block around that one (`s9_4_do_in_handler_goes_out.fd`).

`resume` runs at most once (CN69, `TypeChecker_hx_resume_count`):

- `resume(cont, v)` runs the rest of the `handle` block at most once for each
  `do`; there are no multi-shot continuations. A `resume` may be a statement
  of the handler's body or of an `if`/`match` in it; on any one path through
  the body there is at most one. A handler that may resume twice is an error
  (`s9_4_resume_twice_rejected.fd`), and so is a `resume` in a loop, a
  closure, a nested block or another statement of the handler
  (`s9_4_resume_in_loop_rejected.fd`). One `resume` on each branch is fine
  (`s9_4_resume_on_branches.fd`). When the rest returns to the handler, the
  handler goes on after its `resume`.
- `resume` outside a handler is an error
  (`s9_4_resume_outside_handler_rejected.fd`), and `cont` is a name only as
  `resume`'s first argument (`s9_4_cont_not_a_value_rejected.fd`).

---

## 10. Concurrency

### 10.1 spawn

`spawn f(args)` starts `f(args)` on an OS thread (`lower.fd`, `Expr::Spawn`,
`p_thread_spawn`) and gives a `Future<T>`, where `T` is `f`'s return type.
`spawn` of any other expression evaluates it at once.

- Every argument of the spawned call, and every variable the expression names,
  must be `@send` (`TypeChecker_is_send_type`; `test_spawn_send_fail.fd`).
  Numbers, `bool`, `str`, enums, structs marked `@send`, structs whose fields
  are all `@send`, and `Vec`, `HashMap`, `Option`, `Result`, `Box`, `Future`,
  `Mutex`, `Channel` of such types are `@send`. References, raw pointers and
  function values are not (§10.6). An `Arc<T>`
  is `@send` only when `T` is sync (§11 `@sync`): the thread shares the
  same `T`, so a `T` holding a `str`, `Vec`, map, `Rc` or `Box` is
  rejected (atomic owner counts do not order contents across threads, and
  an `Rc` count is not atomic; memory-model.md); `Arc<Mutex<T>>` is the way
  to share
  it (`s10_1_spawn_arc_sync_ok.fd`, `s10_1_spawn_arc_not_sync_rejected.fd`,
  CN51). The spawned callee is normally a named function. A closure literal,
  or a local bound directly to one, may be spawned only when every capture is
  `@send` and has no owner count the two threads would share
  (`s10_1_spawn_closure_value_rejected.fd`, despite its historical name, and
  `s10_1_spawn_closure_nonsend.fd`). Any other function-typed local or global
  is rejected because its captures are not known (§10.6).
- No task is left behind (CA6, `docs/reference/tasks.md`):
  a `spawn f(x)` is accepted only when its handle is read later in the
  function (awaited, joined, passed on, returned or stored:
  `val t = spawn f(x); ... await t`), when it is inside `spawn scope { }`
  (§10.4), or when it is detached by name, `spawn detached f(x)`. A spawn
  whose handle is dropped (`spawn f(x);` as a statement) or never read is a
  "Concurrency error" (`test_spawn_unjoined_fail.fd`,
  `test_spawn_unjoined_handle_fail.fd`).
- `spawn detached f(x)` starts the task as `spawn f(x)` does, with the same
  checks of its arguments, and gives `void`: there is no handle. `detached`
  is a contextual word (`spawn detached(5)` still calls a function named
  `detached`). A detached green task's block is freed when it finishes; the
  end of a `spawn scope` still joins every thread, detached ones included
  (`test_spawn_detached.fd`).
- A struct, enum or tuple whose fields hold strings and collections is a
  spawn argument (EV6): the thread gets it whole,
  with copies of its own of every `str`, `Vec` and `HashMap` in it, nested
  structs, enum payloads and struct elements of a Vec included
  (`test_ev6_struct_spawn.fd`). A generic struct or enum is looked into
  with its type arguments put in (`Wrap<Tag>`, CN76). The same holds for
  `spawn detached`, a `spawn` in a `spawn scope`, and a `parallel { }`
  branch that is one call. What the thread changes in its copy does not
  show in the caller's value, and what the caller changes after the spawn
  does not show in the thread's (`s10_1_spawn_struct_task_change_not_seen`,
  `s10_1_spawn_nested_struct_copy`, `s10_1_spawn_enum_tuple_owned`,
  `s10_1_spawn_generic_struct_owned`, `s10_3_parallel_struct_owned_arg`,
  `s10_4_spawn_scope_detached_struct`; leak gate
  `tests/leaks/spawn_structs.fd`). One that holds a `Box` or an `Rc` is
  rejected: those are shared by their copies, with counts that are not
  atomic ("cannot be copied for the new thread",
  `test_spawn_owned_struct_fail.fd`, `s10_1_spawn_generic_box_rejected`).
  A fixed array holding strings or collections is still rejected.
- Every argument is isolated before the thread starts: the two threads
  share no buffer or owner count. It moves with no copy when the sending
  statement owns it (a fresh temporary, or a variable on its last use) and
  the compiler proves at compile time that nothing else owns it or
  anything in it (a fresh value, or a local whose every definition is
  fresh, that is never aliased or kept elsewhere, and into which only fresh
  values are stored; `lower.fd` `Lowerer_su_*`). Otherwise it is copied
  whole (`test_ev6_static_unique.fd`, `test_spawn_move_last_use.fd`,
  `test_spawn_move_zero_copy.fd`). `FID_EV6_STATIC=0` makes every send a
  copy.
- The raw `p_thread_spawn(name, nargs, args...)` form carries its arguments
  after `nargs` as untyped words. Primitive words, synchronization handles
  and `str`/`Vec`/`HashMap` values may cross it; the owned values are
  isolated as above, while aggregates such as structs, enums, tuples,
  arrays, `Option`/`Result` and `Box` are rejected
  (`test_thread_spawn_move_zero_copy.fd`,
  `test_thread_spawn_struct_send_fail.fd`). Prefer `spawn f(x)`, which
  keeps the argument types.

### 10.2 async and await

```fides
async fn compute_value(x: i64) -> Future<i64> { … }   // the body returns i64
val r = await compute_value(1);
```

- Declare an `async fn`'s result as `Future<T>`; its body returns `T`
  (`TypeChecker_check_func_body`).
- `await e` requires a `Future<T>` and gives `T` (`test_async_fail.fd`).
- An `async fn` runs as a green task on its own stack: it starts at the call
  and runs until it first waits, then the caller continues. Float and struct
  arguments and results pass through an adapter; an `async fn` whose
  parameters or result the task cannot carry runs to its end at the call
  (`lower.fd:lw_is_async_task`, `Lowerer_task_adaptable`). That includes
  a reference parameter, since a reference cannot reach another task
  (§8.4): the function runs on its caller's stack, and where it waits its
  caller waits (`test_lowering_async_ref.fd`).
  Each call of such a function carries a warning saying it runs there,
  with the reason (`TypeChecker_cn75_call_note`; `fid lint` lists them):

  | `async fn` has | What happens |
  |---|---|
  | a parameter or result of a number, `bool`, `str`, `f64`, a `Vec`, a `HashMap`, or a struct | carried; the function runs as a task |
  | a reference parameter (`x: &T`) | runs to its end at each call; warning |
  | a parameter or result of a `Box`, `Future`, `dyn` type, function type, enum or tuple | runs to its end at each call; warning |
  | more than 8 parameters | error E079 at the declaration |
- An `async fn` may be a method of an impl block or a trait impl, and a
  `cap` may declare `async fn m(..) -> Future<T>;`. The method runs as a
  task as an async function does, through `dyn` too
  (`lower.fd:lw_split_async_methods`; `test_lowering_async_method.fd`).
  An async method of a generic impl runs as a task per instance (its
  `self` and any generic struct argument travel as heap copies:
  `Lowerer_task_gstruct`; `test_lowering_async_generic_method.fd`,
  `test_lowering_async_generic_task.fd`), and a `cap`'s `async fn` with a
  default body gives each impl that uses the default an async method
  (`test_lowering_async_cap_default.fd`). A `dyn` value of a generic trait
  impl is not supported.
  The stdlib module `task` provides `task_go`, `task_yield`, `task_run`,
  `task_sleep`, `task_result`, …
- Fides deliberately has no generators (CN68). `yield` is reserved in edition
  2026 expression position, where the former `yield e` form and other uses
  are parse errors that say what to write instead: collect values in a Vec,
  send each on a channel, or call `task_yield()` to let other tasks run.
  Declaration and field names follow §1.4's general word-keyword rule and do
  not suspend or produce anything. The alternatives serve different intents;
  `task_yield()` only schedules and does not produce a value or suspend a
  generator. In edition 2027 `yield` is an ordinary name everywhere (§1.4).

### 10.3 parallel

```fides
parallel {
    | a = fib(n);
    | b = fib(n + 1);
    | val k: i64 = n * 2;
      println("branch " + int_to_str(k));
}
```

Branches are separated by `|` (`parse_parallel_stmt`; `test_parallel_branches.fd`).
A branch that is one call is spawned on a thread; `x = f(…)` is spawned and `x`
gets the result when the threads are joined; another branch runs as a function
of its own on its own thread when it reads only word-sized locals and assigns
none; any other branch runs in order on the current thread. All threads are
joined before the statement ends.

### 10.4 spawn scope

`spawn scope { … }` runs its body; at the end the threads the scope started
and has not joined yet are joined (`lower.fd`, `Stmt::SpawnScope`). A
`spawn f(x)` written in the scope's body (not in a closure or another
function it calls) starts through the scope's executor (`p_executor_spawn`,
FC35); a thread started before the scope, a `spawn detached` one, and one
another thread starts while the scope is open are not waited for. In the C
runtime the scope's end also joins the threads its own thread started with
a plain spawn since the scope opened (a function the scope calls); the
native runtimes (`emit`, `--nat`) still join every thread started since the
scope opened. `cancel scope;` cancels the pending tasks of the innermost
scope (`test_spawn_scope.fd`, `test_cancellation.fd`,
`test_fc35_scope_own_tasks.fd`).

### 10.5 Channels and select

The `channel` module provides `channel_create(capacity)`, `channel_send`,
`channel_recv`, `channel_try_recv`, `channel_close`, `channel_is_closed`
(`test_channel.fd`). The builtins `p_chan_create`, `p_chan_send` and
`p_chan_recv` are the runtime layer; the value given to `p_chan_send` must be
`@send` (`test_send_fail.fd`). Because a channel is untyped and carries one
word, only primitive words, synchronization handles, and `str`/`Vec`/
`HashMap` values may cross it. As with `spawn`, a `str`, `Vec` or `HashMap`
moves without a copy when the compiler proves it unique and it is sent on
its last use (§10.1), and is otherwise copied whole
(`test_chan_move_last_use.fd`, `test_chan_move_zero_copy.fd`,
`test_ev6_static_unique.fd`). On these raw channels a struct, enum, tuple,
array, `Option`/`Result` or `Box` is rejected: it would cross as a pointer
into the sender rather than an isolated value
(`test_chan_struct_send_fail.fd`).

A typed channel, `Chan<T>` (`use channel;`, EV6), carries values of `T`
whole: numbers, `bool`, floats, `str`, `Vec` and `HashMap` of such values,
and structs, enums, tuples, `Option` and `Result` of such values,
including structs whose fields own strings and collections
(`test_ev6_chan_typed.fd`):

```fides
use channel;
val jobs: Chan<Job> = chan_new(16);     // capacity 16
jobs.send(Job { id: 1, name: "a", data: Vec::new() });   // false once closed
match jobs.recv() {                     // blocks while empty
    Option::Some(j) => println(j.name),
    Option::None => {}                  // closed and empty
}
jobs.close();
```

- `c.send(v)` hands `v` over as a spawn argument is (§10.1): moved when
  proved unique and on its last use, else copied whole. A struct, enum or
  tuple travels as a heap copy of its own that `recv` moves into the
  receiver's value. `recv()` gives `Some(value)`, which the receiver owns,
  and `None` once the channel is closed and empty; `close()` and
  `is_closed()` as for the raw channel.
- At each `send` the element type must be `@send` and hold no `Box` or
  `Rc` ("cannot hand its values to another thread whole",
  `test_ev6_chan_box_fail.fd`), and must be known: a send on a `Chan<U>`
  whose `U` is a type parameter of generic code is rejected ("in generic
  code", `test_ev6_chan_generic_send_fail.fd`).
- A `Chan<i64>` cannot tell the value `CHAN_CLOSED()` from "closed and
  empty", as `channel_recv`; values still queued when a channel is
  dropped are not freed. `p_chan_take(w)`, the builtin `recv` uses, turns
  a channel word back into a value of the declared type and is only
  accepted as the initializer of a typed binding (`val v: T =
  p_chan_take(w);`).

```
select = "select" "{" {"case" expr "=>" name "=>" block [","]
                      | "timeout" "(" expr ")" "=>" block [","]
                      | "default" "=>" block [","]} "}"
```

`select` polls its cases in order and takes the first whose channel has a
value, binding it to the name; a closed, empty channel counts as ready and
gives 0 (`test_channels_select.fd`).

- With `default`, a select whose cases are all empty runs `default` at once.
- Without `default`, it waits until a case is ready: it polls again, giving
  other tasks the turn between rounds (the first 64 rounds yield, the later
  ones nap 1 ms), so a task or thread that sends later is waited for, and
  the wait does not keep a core busy (`s10_5_select_waits_for_task.fd`,
  `s10_5_select_waits_for_thread.fd`, `s10_5_select_late_second_case.fd`,
  `s10_5_select_task_waits_for_main.fd`, `s10_5_select_closed_ends_wait.fd`).
  The wait is a cancellable one (§8.2, "Tasks are not killed"): when the
  token in the task's slot (a `timeout(ms) { }` block's, a cancelled
  task's) is cancelled or its deadline passes, the select ends with no
  case run (`s10_5_select_wait_cancellable.fd`).
- `timeout(ms) => { body }`, an integer number of milliseconds evaluated
  once when the select starts, bounds the wait: when no case is ready by
  then, `body` runs. Cases are polled before the deadline is checked, so a
  ready case wins and `timeout(0)` polls once
  (`s10_5_select_timeout_fires.fd`, `s10_5_select_timeout_case_wins.fd`).
  A select has one `timeout` at most, and not beside `default`, which
  would leave it nothing to wait for (`s10_5_select_timeout_default_rejected.fd`,
  `s10_5_select_two_timeouts_rejected.fd`); `ms` is an integer
  (`s10_5_select_timeout_not_integer_rejected.fd`).
- `select { }` with no case, `timeout` or `default` does nothing.

### 10.6 Threads and globals

A mutable global that threads share is held in a lock type (CN52):
`Mutex<T>` (stdlib `sync`: `mutex_new(v)`, then
`get`, `set`, `update`, each under the lock), `Atomic` (stdlib `atomic`) or
`SyncCounter` (stdlib `sync`). The check (`TypeChecker_verify_no_races`)
reads the global's type, not the calls around the access:

- A function that runs on another thread (named in `spawn` or
  `p_thread_spawn`, a `parallel` branch), or any function it calls, may not
  write a plain mutable global (`test_race_global_fail.fd`,
  `s10_6_spawned_global_write_rejected.fd`), nor read one that is written
  anywhere — in setup before the spawn too (`test_cn52_race_read_fail.fd`,
  `s10_6_spawned_reads_written_global_rejected.fd`). A global no code
  assigns may be read from any thread (`s10_6_spawned_global_read_ok.fd`).
- A lock call around the access does not make it pass (`p_mutex_lock`,
  `sync_mutex_lock`, a read or write lock): the check cannot tell which
  global a lock guards (`s10_6_lock_call_not_enough_rejected.fd`).
- A global of a lock type is used from any thread through its methods
  (`s10_6_mutex_global_ok.fd`, `s10_6_counter_global_ok.fd`). It gets its
  value in its declaration: assigning the global itself while a thread
  uses it is rejected (`s10_6_lock_global_assigned_rejected.fd`). The lock
  types are the stdlib's; a program's own struct named `Atomic` or `Mutex`
  is not one (`s10_6_own_lock_named_struct_rejected.fd`).
- Inside `unsafe { }` (or an `@unsafe` function) an access of a global is
  not counted: that is the escape for an ordering the check cannot see (a
  table written before the threads start and only read after, a plain
  global used only with a mutex held), stated in the block's `// SAFETY:`
  comment, which `fid lint` requires (`s10_6_unsafe_access_ok.fd`).

A write and the read of the same global in one function are reported once,
as the write. Without these rules the read could race the write (a wrong
value for a scalar, a torn header for an owned `str`/`Vec`/`HashMap` — a
data race on contents, not memory corruption, the owner counts being
atomic). Data shared through pointers is not checked; a pointer is not
`@send` (§10.1).

Thread-locals (CN79, `@thread_local var`, §2.7) are each thread's own:

- None of the rules above applies to one: a thread reads and writes only its
  own value, with no lock type and no `unsafe` (`s2_7_thread_local_per_thread.fd`,
  `test_cn79_thread_local_threads.fd`: eight threads count to 20,000 each).
  Every OS thread has its own: a `spawn`ed thread, a thread started by a
  thread, a `parallel { }` branch, `p_thread_spawn`
  (`s10_6_thread_local_nested_threads.fd`).
- A thread-local is not sent to another thread or task: naming one as an
  argument of `spawn f(..)`, `p_thread_spawn`, `task_go`, `p_co_go` and the
  other task starters, or of an `async fn` call, is rejected
  (`s10_6_thread_local_sent_rejected.fd`); there its name means that
  thread's own value. A copy in a local is an ordinary value
  (`s10_6_thread_local_sent_copy_ok.fd`).
- Green tasks get no value of their own, and code they run may not use a
  thread-local: an `async fn`, a function started by `task_go`, `p_co_go`,
  `task_scope_go`, `task_timeout` or `async_spawn`, and every function
  those reach (followed as the race check follows calls) is rejected when
  it reads or assigns one (`s10_6_thread_local_async_rejected.fd`): a task
  can move to another worker thread at each wait. A value per task is a
  parameter or a local of the task. Tasks running beside a thread leave its thread-locals
  alone (`s10_6_thread_local_with_tasks.fd`). The check is conservative: a
  function that main and a task both call may not use a thread-local, and
  an `async fn` that runs to its end at its call (§10.2) counts as a task.

Function values (BG256): an arbitrary function value is not `@send`, since its
type does not say what it captures. It is rejected as an argument of a spawned
call and as a variable the `spawn` expression names
(`s10_1_fn_value_spawn_rejected.fd`). `spawn k()` is accepted only when `k` is
a closure literal or a local bound directly to one and every capture is
`@send` with no owner count shared between the threads; an `i64` capture is
accepted (`s10_1_spawn_closure_value_rejected.fd`, a historical filename), a
raw-pointer capture is rejected (`s10_1_spawn_closure_nonsend.fd`), and a
string capture is rejected (`test_spawn_closure_capture_fail.fd`). A local or
global holding a named function or an unknown closure is rejected
(`test_spawn_fn_value_local_fail.fd`, `test_spawn_fn_value_global_fail.fd`).
Spawn a named function and pass the captured data as arguments when the
closure cannot be inspected. Stdlib `parallel`'s higher-order helpers
(`par_map`, `par_for_each`, `par_reduce`, `par_sum_by`) run on the calling
thread.

### 10.7 Output of threads and tasks

Rules (docs/verification/semantics.md §20.3):

- The text of one `print` or `println` call is written whole: another
  thread's output never appears inside it.
- Calls are ordered when one happens before the other: in program order
  inside a thread or task; a thread's or task's calls before it returns
  before those its awaiter makes after `await` returns
  (`test_verify_semantics_ext.fd`, line O2); before and after the joins at
  the end of `spawn scope` and `parallel`; a sender's calls before
  `channel_send` before the receiver's after the `channel_recv` that takes
  that value. Calls that no such order relates may appear in either order;
  a program whose output depends on it has more than one correct output.

---

## 11. Annotations

```
annotation = "@" name {"-" name} ["(" arg {"," arg} ")"]
arg        = name ["=" arg] | int | float | string | "[" arg {"," arg} "]"
```

Annotations are written before a top-level `fn` or `struct` (after or before
`pub`), before a method of an `impl` block (§2.4), before a function
parameter or a struct field (§4.11), before a `val`/`var` statement, and
(`@thread_local` only) before a global (§2.7). They cannot be written on
methods of a trait impl (§2.4), enums or other items, and an annotated function cannot also be `async`, `comptime` or
`interrupt` (the parser expects `fn` after the annotations). A parameter
annotation is allowed on a trait impl's method too. The `@tainted`, `@dp`,
`@shard`, `@adapter` and `@allocator` checks below walk `impl` and trait-impl
methods as well as free functions (FC43; `s11_tainted_method_rejected.fd`,
`s11_dp_method_rejected.fd`, `s11_shard_method_rejected.fd`,
`s11_adapter_method_rejected.fd`, `s11_allocator_method_rejected.fd`).

Every annotation name is checked: a name not in the table below is an error
(`Unknown annotation`), and one on the wrong kind of item is an error
(`Misplaced annotation`) (`typechecker.fd:annotation_target_mask`,
`check_one_annotation_fd`).

| Annotation | On | What it does | Where |
|---|---|---|---|
| `@deterministic` | fn | No `IO`, `Net`, `Spawn` or `Diverge` effect and no floating point; methods it calls must be `@deterministic` | `typechecker.fd:TypeChecker_verify_deterministic`, `TypeChecker_check_method_call_rules` |
| `@conserve` | fn | No `IO`/`Net`/`Spawn`/`Diverge` effect, no floats, calls only `@conserve` functions and methods, never a mint (`Money_new`, `Money_from_cents`, `Money_from_dollars`), no `Money { .. }` literal outside `stdlib/money.fd` (whose `Money_add`/`Money_sub` build their result from their inputs; a `Money { .. }` literal does not parse outside the module that declares `Money`) | `typechecker.fd:TypeChecker_verify_conserve` |
| `@gas(N)` | fn | The body's static cost (nodes, loops counted per trip) plus its callees' must not exceed `N`. Every loop the function or anything it calls runs must have a static trip count: a `for` over `a..b` / `a..=b` with literal bounds, or a counted `while` (`var i = <literal>` last sets `i` before it in the same block; `while i < N` / `i <= N` with a literal `N`; the body steps `i` once at its top level by `i = i + k` / `i += k` with a literal `k >= 1`, writes it nowhere else and has no `continue`). Any other loop, a `loop`, and recursion are rejected (`Gas error: ... has no static bound`, E093): nothing meters gas at run time (`s11_gas_exceeded.fd`, `s11_gas_within.fd`, `s11_gas_nonliteral_loop_rejected.fd`; FC41) | `typechecker.fd:TypeChecker_verify_gas`, `gas_bound_problem`, `gas_trips_for`, `gas_trips_while` |
| `@no-alloc` | fn | No allocating call or method (`push`, `Vec::new`, string `+`, …) | `typechecker.fd:check_safety_body` |
| `@no-recursion` | fn | No direct or indirect recursion | `typechecker.fd:check_safety_body`, `TypeChecker_verify_safety_annotations` |
| `@no-unbounded` | fn | No `while` loop | `typechecker.fd:check_safety_body` |
| `@no-indirect` | fn | No call through a function or `dyn` parameter or dynamic dispatch | `typechecker.fd:check_safety_body` |
| `@no-panic` | fn | No `unwrap`/`expect`/`p_panic`, no division or remainder unless the divisor is a non-zero literal or a never-assigned parameter that leading `if p == 0 { return ..; }` and `if p == -1 { return ..; }` guards (or one `||` guard) exclude, no unchecked indexing or overflow (unless `@wrapping`) | `typechecker.fd:check_safety_body`, `scan_for_panic_risks` |
| `@requires-audit` | fn | The function must also be `@audit` | `typechecker.fd:check_safety_body` |
| `@bounded-stack[(N)]` | fn | Everything reachable is non-recursive and called directly; with `N`, the deepest call chain is at most `N` frames | `typechecker.fd:TypeChecker_verify_safety_annotations` |
| `@firmware` | fn | No OS-dependent runtime call (files, sockets, processes, threads, environment) | `typechecker.fd:check_safety_body`, `is_os_dependent_func` |
| `@crashfree` | fn | `no-panic` + `no-unbounded` | `typechecker.fd:expand_safety_primitives` |
| `@medical`, `@dal-a` | fn | `no-alloc` + `no-recursion` + `no-unbounded` + `no-panic` + `requires-audit` | `typechecker.fd:expand_safety_primitives` |
| `@safety-critical` | fn | `no-alloc` + `no-recursion` + `no-unbounded` + `no-panic` + `no-indirect` | `typechecker.fd:expand_safety_primitives` |
| `@autosar` | fn | `no-alloc` + `no-recursion` + `no-unbounded` + `no-panic` | `typechecker.fd:expand_safety_primitives` |
| `@audit` | fn | Logs entry (with parameters) and exit at run time; satisfies `@requires-audit` | `lower.fd:Lowerer_lower_func` |
| `@constant_time` | fn | No `IO`/`Net`, no early return, no branch, loop, short-circuit, index or division on secret data (every parameter not `@public`), calls only `@constant_time` functions. `fid` also checks pe_ir/nat_ir final machine code; the C path checks IR, not the C compiler's machine output | `typechecker.fd:TypeChecker_verify_constant_time`; `checks.fd:peir_ct_*`; `nat_ir.fd:ng_ct_check` |
| `@public` | param | The parameter is not secret for `@constant_time` | `typechecker.fd:ct_secret_dependence` |
| `@realtime` | fn | No `IO`/`Net`/`Spawn` effect, no `while`, no recursion, no allocating, blocking or dynamic-dispatch call | `typechecker.fd:TypeChecker_verify_realtime` |
| `@differentiable` | fn | Restricts effects for automatic differentiation | `typechecker.fd:TypeChecker_verify_differentiable` |
| `@jni("pkg.Class")`, `@jni("pkg.Class", "method")`, `@jni("pkg.Class", "method", "<signature>")` | fn | In a shared library (`fid build --shared`), exports the function as `Java_<pkg>_<cls>_<method>` with the JNI name mangling. A third argument is the JVM argument signature of an overloaded method (what stands between the parentheses of its descriptor: `"II"`, `"[ILjava/lang/String;"`, `""` for no argument) and gives the long name `Java_<pkg>_<cls>_<method>__<mangled signature>`; two `@jni` functions with one short name and no signature do not build. The function's first two parameters are the `JNIEnv*` and the object or class: one with fewer is a type error (E079, `test_jni_params_fail.fd`). In any other build the function is an ordinary one (`s11_jni_annotation.fd`) | `nat_obj.fd:nat_jni_symbol`, `nat_jni_symbol_long` |
| `@quantized` | fn | Restricts effects; must not reach `dequantize_q8` | `typechecker.fd:TypeChecker_verify_quantized` |
| `@checkpoint` | fn | Requires `@differentiable` and `@deterministic` | `typechecker.fd:TypeChecker_verify_checkpoint` |
| `@dp(epsilon=E)` | fn | Requires the `Noise` effect, a positive epsilon, and callees whose total epsilon is at most `E` | `typechecker.fd:TypeChecker_verify_dp` |
| `@shard` | fn | Requires the `Comm` effect | `typechecker.fd:TypeChecker_verify_shard` |
| `@adapter` | fn | Requires at least one parameter | `typechecker.fd:TypeChecker_verify_adapter` |
| `@tainted` | param | The parameter's value may not reach a sink (output, files, the network, processes, SQL/shell/HTML builders, a `@sink` function), also inside a callee, unless a sanitizer (a `@sanitizer` function, or `sql_escape`, `html_escape`, ...) cleans it first (`test_taint_flow*.fd`); on a function the name check reports it as misplaced | `typechecker.fd:TypeChecker_verify_tainted`, `tf_call` |
| `@sink`, `@sanitizer` | fn | A sink, and a function whose result is clean, for the `@tainted` check | `typechecker.fd:tf_call` |
| `@secret`, `@sensitive` | fn, param, local | The value may not reach an output, log, file, network, global, spawn or call through a function value; a `@secret` function's result is secret | `secrecy.fd:sec_analyze_func` |
| `@declassify` | fn | An audited release: inside the marked function secret or sensitive values may reach outputs directly or through helpers, and the function may return them or write them through reference parameters; its result is not secret. Output whose branch or loop condition depends on a secret remains checked | `secrecy.fd:sec_analyze_func`, `sec_ret` |
| `@zeroize` | local | The variable (and the bytes of a `str` or `Vec` it holds) is overwritten with zeros at function exit | `lower.fd:Lowerer_lower_let_stmt`, `Lowerer_emit_zeroize` |
| `@shape(N, E)` | fn, struct field, param, local | The shape of a buffer that is not a `Tensor`, checked at compile time like a shaped tensor type (§3.2); on a function, the shape of its result | `shapecheck.fd:shck_ann_shape` |
| `@wrapping` | fn | Integer arithmetic wraps instead of panicking on overflow | `lower.fd:Lowerer_lower_func` |
| `@must_use` | fn | A statement that drops the function's value is a warning; so is one that drops any returned `Result`, marked or not. Only the program's own code is reported, on every build, run and check; `val _ = f();` drops it on purpose and says nothing (`test_ev1_must_use.fd`, `tests/tooling/ev1-must-use-check.sh`) | `typechecker.fd:TypeChecker_check_must_use` |
| `@no_grad` | fn | Autograd recording is off in the function's body, at every exit (`?` included) given back as it was; as `no_grad { }` (§5.6) | `parser.fd:pd_no_grad_body` |
| `@deprecated[(use = "f")]`, `@deprecated("text")` | fn | Each call of the function (other than its own) is a warning, which names the replacement `f` or gives the text; `fid lint` prints it (`test_frontend_deprecated.fd`) | `typechecker.fd:TypeChecker_warn_deprecated` |
| `@unsafe` | fn | The whole body is an `unsafe` block | `typechecker.fd:TypeChecker_check_func` |
| `@allocator(name)` | fn | Requires an argument; nothing else | `typechecker.fd:TypeChecker_verify_allocator_params` |
| `@interrupt(N)` | fn | An interrupt handler for vector `N` (also `interrupt fn`) | `lower.fd:Lowerer_lower_func` |
| `@kernel`, `@shader` | fn | A GPU entry point; arguments give the workgroup size | `lower.fd:Lowerer_lower_func` |
| `@simd` | fn | Marks the function for wider loop vectorisation | `lower.fd:Lowerer_lower_func` |
| `@linear` | struct | Values are used exactly once (§8.7) | `typechecker.fd:TypeChecker_register_program` |
| `@send` | struct | Values may be sent to another thread (§10.1) | `typechecker.fd:TypeChecker_register_program`, `TypeChecker_is_send_type` |
| `@sync` | struct | A struct whose values threads may share by reference, through an `Arc` (CN51): every field must be sync (`TypeChecker_is_sync_type`: numbers, `bool`, `char`, `Mutex`, `Channel`, `RwLock`, the atomics, `@sync` structs, and `Option`, `Result`, `Arc`, tuples, arrays and `&T` of sync types; a `str`, `Vec`, `HashMap`, `Rc`, `Box`, `Cell`, `&mut`, raw pointer, function or trait object is not: an `Rc` count is not atomic, and an atomic count does not order a collection's contents across threads (memory-model.md)). A field that is not is a "Thread safety error" naming the field and its type (`TypeChecker_check_sync_structs`; `s11_sync_struct_accepted.fd`, `s11_sync_field_rc_rejected.fd`, `s11_sync_field_str_rejected.fd`, `s11_sync_field_struct_rejected.fd`). A struct without `@sync` is sync when all its fields are | `typechecker.fd:TypeChecker_is_sync_type`, `TypeChecker_check_sync_structs` |
| `@repr(C)` | struct | C-compatible field layout | `lower.fd:Lowerer_make_struct_layout` |
| `@packed` | struct | Fields with no padding | `lower.fd:Lowerer_make_struct_layout` |
| `@derive(…)` | struct | Generates `S_debug_str` (Debug), `S_clone` (Clone), `S_to_json` (Serialize), `S_default` (Default), `S_from_json` and `S_from_json_error` (Deserialize: each field read from its key; the error names a missing key or a wrong type), `S_equals` (PartialEq, Eq) | `compiler.fd:process_derive` |
| `@cfg(…)` | fn, struct | §12 | `compiler.fd:apply_cfg_filter`, `check_cfg` |
| `@panic_handler` | fn | In a bare-metal (`emit --bare`) or UEFI (`emit --uefi`) image, the function a panic or a failed check calls; elsewhere not read | `main.fd:cmd_build` (`pe_ir_generate_flat`, `pe_ir_generate_uefi`) |
| `@test`, `@should_panic`, `@ignore` | fn | `fid test` runs a `@test` function whatever its name, passes a `@should_panic` one when it fails, and skips an `@ignore` one (`#[test]` etc. are the same, §2.12) | `main.fd:test_fns`, `test_passed` |
| `@thread_local` | global | Each thread has its own value of the global (§2.7, §10.6; CN79). `@cpu_local` is not an annotation: on a global it is a parse error, elsewhere an unknown annotation, each saying to write `@thread_local` (`s11_cpu_local_removed.fd`) | `parser.fd` (items), `typechecker.fd:TypeChecker_check_thread_locals`, `lower.fd:Lowerer_tl_read` |

A function with any of the safety primitives (`no-alloc`, `no-recursion`,
`no-unbounded`, `no-indirect`, `no-panic`, `requires-audit`, `bounded-stack`,
`firmware`) may call only functions and methods that have every primitive it
has (`check_safety_body`, `TypeChecker_check_method_call_rules`;
`test_crashfree_method_fail.fd`). Built-in methods of `Vec`, `HashMap`, `str`,
`Option` and `Result` are judged by the rules above. Rule-by-rule requirements
and tests: [safety-rules.md](safety-rules.md).

---

## 12. Conditional compilation

`@cfg(…)` on a function or a struct keeps the item only when every argument
holds (`compiler.fd:apply_cfg_filter`, `check_cfg`; `test_cfg.fd`). Arguments:

| Argument | Holds when |
|---|---|
| `linux`, `windows`, `macos`; `platform = "…"`, `os = "…"` with those values | the target's system is that one: the one `--target` names, else the system `fid` runs on (from the `OS` environment variable, `/proc/self/exe` and `/bin/freebsd-version`; `compiler.fd:apply_cfg_filter`) |
| `x86_64`, `aarch64`, `arm64`, `riscv64`, `riscv`; `arch = "…"`, `target_arch = "…"` with those values | the target's architecture is that one (`compiler.fd:cfg_arch_is`; `arm64` is `aarch64`, `riscv` is `riscv64`; `x86_64` when there is no `--target`) |
| `feature = "f"` | ark turned feature `f` on for the project |
| `release` | the build is not under `--debug` |
| `debug` | the build is under `--debug` |
| anything else | always |

The platform is the target's when `--target` names one, the host's
otherwise. `@cfg` is not available on enums, `impl` blocks, globals or
statements — inside a function body, `comptime if` with §4.11's target
queries (`comptime if comptime target_os() == "windows" { .. }`) is the
form.

---

## 13. The prelude

`stdlib/core.fd` is loaded into every program. All its items are public.

### 13.1 Functions

`print(x)` (built in, any value), `println(x)`, `assert(c)`, `assert_msg(c, msg)`,
`assert_eq(a, b)`, `assert_ne(a, b)` and their `_msg` forms, `panic(msg)`,
`max`, `min`, `abs`, `clamp` (on `i64`), `int_to_str`, `float_to_str`,
`byte_to_str`, and the string functions of §13.4.

### 13.2 Option and Result

```fides
pub enum Option<T> { Some(T), None }
pub enum Result<T, E> { Ok(T), Err(E) }
```

- `Option`: `is_some`, `is_none`, `unwrap`, `unwrap_or`, `map`, `and_then`,
  `or_else`, `unwrap_or_else`, `expect`, `context(msg)` (to `Result<T, str>`).
- `Result`: `is_ok`, `is_err`, `unwrap`, `unwrap_or`, `ok`, `err`, `map`,
  `map_err`, `and_then`, `unwrap_or_else`, `expect`, `context(msg)`,
  `with_context(f)`.
- `map` and `and_then` take a function from `T` to `T`.

Traits `Iterator` and `Error` are declared in core.

### 13.3 Vec and HashMap

`Vec<T>`: `Vec::new()`, `push`, `pop`, `len`, `is_empty`, `get`, `set`, `clear`,
`capacity`, `insert`, `remove`, `contains`, `reverse`, `first`, `last`,
`extend`, `truncate`, `sort`, `for_each`, `fold`, `any`, `all`, `find`,
`position`, `clone`, `map`, `filter` (`TypeChecker_check_method_call`). `push`
and `set` check the element type (`test_vec_elem_fail.fd`). A `Vec` written
without an element type holds `i64`. `Vec::filled(n, x)` makes `n` elements,
each `x` (Rust's `vec![x; n]`), for numbers, bools, strings, Vecs and maps; a
`Vec` of structs or enums is built with `push`.

`v.sort()` sorts ascending in place and is not stable: elements that compare
equal may change places (Rust's `sort_unstable`; `stdlib/core.fd`
`Vec_sort`, CN27).

`HashMap<K, V>`: `HashMap::new()`, `insert`, `get`, `contains`, `remove`, `len`,
`is_empty`, `clear`, `get_or`, `keys`, `values`, `clone`. Without type
arguments it is `HashMap<str, i64>`.

`m.keys()` gives the keys in ascending order
(docs/verification/semantics.md §20.2): integer keys by value, `str` keys
byte by byte as `str_compare`. `m.values()` gives the values in the order of
`m.keys()`. The order does not depend on insertion order, capacity or where
the strings are in memory (`stdlib/core.fd` `HashMap_keys`;
`tests/conformance/s13_3_map_str_keys_*.fd`).

`Box::new(x)` gives `Box<T>`; `*b` gives the `T`. `Rc::new` and `Arc::new` give
`Rc<T>`/`Arc<T>` with `clone`, `drop`, `get`, `count` (`Rc::new(41)` is an
`Rc<i64>`, as a literal is an `i64`). The last `drop` frees the value and
what it owns. Nothing drops an `Rc` or `Arc` handle by itself: `drop`
does, once per copy.

### 13.4 Strings

A `str`'s methods are these functions with the string first (`s.trim()` is
`str_trim(s)`, §4.4). Core provides `str_len`, `str_byte_at`, `str_slice`,
`str_concat`, `str_equal`, `str_compare`, `str_find`, `str_rfind`,
`str_contains`, `str_starts_with`, `str_ends_with`, `str_trim`,
`str_trim_start`, `str_trim_end`, `str_split`, `str_split_char`, `str_lines`,
`str_replace`, `str_repeat`, `str_to_upper`, `str_to_lower`, `str_parse_int`,
`str_parse_hex`, `str_parse_float`, `str_bytes`, `str_bytes_u8`, `str_from_bytes`, and others;
the module `string` adds `str_join` and more. `StringBuilder` builds strings
(`StringBuilder::new()`, `append_str`, `to_str`; `test_method_concat.fd`).

### 13.5 Special functions (`use special;`)

Not in the prelude; stdlib/special.fd. `special_<f>(x: f64) -> f64`,
`special_<f>_f32(x: f32) -> f32`, `special_<f>_tensor(t)` and
`special_<f>_tensor_f32(t)` (the f32 Tensor form rounds each element to f32
first), for `<f>` in tanh, sinh, cosh, asinh, atanh, erf, erfc, erfinv,
tgamma, lgamma, digamma, gamma_sign, expm1, log1p, exp2, log2, cbrt,
sigmoid, gelu, gelu_tanh; and `special_hypot(x, y)`, `special_atan2(y, x)`.
The module calls no libm function, so the backends give the same bits; each
result is within 1 ulp of the exact value (2 for erfinv, asinh, atanh;
measured maxima in docs/stdlib/special.md). NaN and the infinities follow C99
Annex F where C has the function:

- A NaN argument gives a NaN (0x7ff8000000000000), except that `hypot` is
  +inf when either argument is infinite.
- tanh(±0)=±0, tanh(±inf)=±1; sinh(±0)=±0, sinh(±inf)=±inf; cosh(±0)=1,
  cosh(±inf)=+inf; asinh(±0)=±0, asinh(±inf)=±inf; atanh(±0)=±0,
  atanh(±1)=±inf, NaN for |x|>1.
- erf(±0)=±0, erf(±inf)=±1; erfc(−inf)=2, erfc(+inf)=+0; erfinv(±0)=±0,
  erfinv(±1)=±inf, NaN for |x|>1.
- tgamma(±0)=±inf, NaN at the negative integers and at −inf,
  tgamma(+inf)=+inf, +inf past 171.62…; lgamma(±0)=+inf, +inf at the
  negative integers and at ±inf, lgamma(1)=lgamma(2)=+0; digamma(+0)=−inf,
  digamma(−0)=+inf, NaN at the negative integers and at −inf,
  digamma(+inf)=+inf; gamma_sign is ±1 (−1 at −0), NaN at the negative
  integers and at −inf.
- expm1(±0)=±0, expm1(+inf)=+inf, expm1(−inf)=−1; log1p(±0)=±0,
  log1p(−1)=−inf, NaN below −1, log1p(+inf)=+inf; exp2(±0)=1,
  exp2(−inf)=+0, exp2(+inf)=+inf, exact at the integers; log2(±0)=−inf,
  log2(1)=+0, NaN below 0, log2(+inf)=+inf, exact at the powers of 2;
  cbrt(±0)=±0, cbrt(±inf)=±inf.
- hypot(±inf, y)=+inf for any y, NaN included; hypot(x, ±0)=|x|.
- atan2(±0, −0)=±π, atan2(±0, +0)=±0, atan2(±0, x<0)=±π, atan2(±0,
  x>0)=±0, atan2(y<0, ±0)=−π/2, atan2(y>0, ±0)=π/2, atan2(±y, −inf)=±π and
  atan2(±y, +inf)=±0 for finite y>0, atan2(±inf, finite x)=±π/2,
  atan2(±inf, −inf)=±3π/4, atan2(±inf, +inf)=±π/4.
- sigmoid(±0)=0.5, sigmoid(+inf)=1, sigmoid(−inf)=+0; gelu and gelu_tanh:
  f(±0)=±0, f(+inf)=+inf, f(−inf)=−0.
- Overflow gives the infinity of the result's sign; a result below half the
  smallest subnormal gives the zero of its sign.

---

## 14. Differences from fidesc

`fid` defines the language. The rules where `fid` and the frozen `fidesc`
differ are listed in
[language-guide.md, "Where `fid` and `fidesc` differ"](language-guide.md#where-fid-and-fidesc-differ),
with the rules and tests in [safety-rules.md](safety-rules.md).

---

## 15. Docs that disagree with the compiler

Where another document disagrees with this reference, this reference and
the conformance suite (`tests/conformance/`) win, and the other document is
the one to fix. The feature status table of
[positioning.md](positioning.md) is a status page, not a
definition of the language: rows that differ between the compilers say so
(§14).

`scripts/reference-check.sh` (run in CI, `.github/workflows/main.yml`, job `static-rust`) keeps
this reference in step with the compiler: every rule of §1–§13 that names a
function or an error code must name one the compiler has and be covered by
a conformance test (exceptions: `scripts/verify/reference-check-allow.txt`).

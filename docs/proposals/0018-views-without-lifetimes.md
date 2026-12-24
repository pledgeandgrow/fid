# 0018: Views without lifetime syntax

- **Status:** part 2 (views that hold an address) is implemented in
  `stdlib/slice.fd` and `stdlib/string.fd`; part 1 (no lifetime syntax):
  implementation steps 1 and 2 are in (the borrow checker takes its borrows
  from the escape check's fixpoint summaries, `FID_INFER_TIES=0` restoring
  the elided rule; a struct with a reference field is a view struct with no
  lifetime declared), gated by `scripts/infer-ties-diff.sh`: Dec 23, 0 of
  4643 tests differed between the two rules; Dec 24, the two pin tests
  differ, as they must. Step 3 (migrating the sources, removing the syntax)
  is pending.
- **Decision:** (pending) steps 1-2 land before 1.0, so no transition form
  is needed; step 3 removes the syntax outright rather than keeping an
  ignore-and-warn phase.

## Problem

**Lifetimes are written where the compiler already knows the answer.** This
is rejected, although `first` only ever returns `x`:

```fides
fn first(x: &i64, y: &i64) -> &i64 { return x; }

fn main() -> i64 {
    var a: i64 = 1;
    var b: i64 = 2;
    val r = first(&a, &b);
    b = 5;              // E080: b is borrowed by r
    return *r + b;
}
```

It is accepted once the signature says `<'a>(x: &'a i64, y: &i64) -> &'a i64`.
`compiler/escape.fd` infers which parameters a result borrows from, but
`borrowck.fd` (`bc_elided_ties`) does not read that and assumes all of them.
A struct holding a reference is rejected without `<'a>` (E058), although the
name adds nothing: a struct's lifetimes are not matched by name
([borrowchecker.md](../reference/borrowchecker.md#not-checked)).

**Reading part of a value costs a copy or repeated checks.**

- `str_slice` allocates and copies (`String_slice_len` in `stdlib/core.fd`).
- `Slice<T>` held only a reference to the `Vec`, so each `get` checked the
  slice's bounds, then the Vec's, and loaded the Vec's header again. Each `get`
  was also a call: the inliner leaves out a function that calls `panic` itself
  (`ime_panic_frame`, so that crash traces stay complete).
- `StrView` (`stdlib/string.fd`) copies no bytes, but it owns a share of its
  string, so making one changes the owner count.
- n-body takes 6.97x Rust's time on pe_ir ([benchmarks.md](../benchmarks.md),
  Dec 2 evening). CN23 puts that down to `Vec<f64>` accesses that keep their
  header and bounds checks.

A micro-benchmark on Windows x64 (Dec 23, `fid emit`, 20 million 12-byte
substrings, 3 runs, whole process, machine not checked for other load):

| Loop body | Seconds |
|---|---|
| `str_slice` and `str_len` | 1.38, 1.02, 1.21 |
| bounds check and length only, no string made | 0.21, 0.07, 0.07 |

The second row is a floor, not a prediction: it never reads the bytes.

## Change

### 1. No lifetime syntax

`'a`, `'static` and lifetime parameters leave the language.

```fides
fn first(x: &i64, y: &i64) -> &i64 { return x; }   // borrows from x only
struct View { r: &i64, k: i64 }                    // holds a reference
```

- **A function with a body** borrows from the parameters its body can return
  a borrow of. A result that borrows from none (today's `'static`) ties
  nothing.
- **A signature without a body** (a trait method, a function type, an
  `extern`) borrows from every reference parameter.
- **When the inference cannot tell**, the result borrows from every reference
  parameter. It never guesses fewer.
- **A struct with a reference field**, or with a field of such a struct, is a
  *view struct*. It follows today's rules for `struct View<'a>`: held in a
  local, passed or returned, never stored in a `Vec`, map, `Box` or global,
  and never sent to a task.

Diagnostics, `fid lsp` and `scribe` show the inferred result ("borrows from
`x`"), so the contract stays visible without being written.

### 2. Views that hold an address and a length

A live shared borrow already stops the owner from changing. A view can
therefore read the buffer's address and length once, when it is made.

- **`Slice<T>`** also keeps the address of its first element: one bounds check
  per access and no Vec header. Elements that are not whole words (small types,
  structs held inline) are still read through the `Vec`. The API and the
  `v[a:b]` syntax stay.
- **`StrRef`** (new) is a borrowed part of a `str`, with `len`, `byte`, `sub`,
  `eq`, `eq_str`, `starts_with`, `ends_with`, `find_byte`, `trim` and `to_str`.
  Only `to_str` allocates. It is a type of its own because a `&str` is a
  NUL-terminated string with a header, which a substring is not. `StrView`
  stays, for a view that must be stored.
- **The failed checks are functions of their own** (`slice_index_fail`,
  `str_ref_index_fail`), so the reads are inlined. A crash trace names the
  caller of the read, not `get`.
- **A view of a temporary is an error** (`escape.fd`, `esc_check_temp`). A
  temporary is freed at the end of its statement, and the check used to give it
  its block's lifetime: `val r = id(&mk(100));` compiled and read freed memory.

`str_slice` keeps its meaning. `fid lint --perf` suggests a view when the
result is only read.

## What it breaks

- **Source with `'a`.** `fid fix` removes it. Until the removal, the names are
  parsed, ignored and warned about.
- **Functions with bodies: nothing else is expected.** Today a body may only
  return borrows its signature declares, so the inferred set is within the
  declared one. The exception is a result the inference cannot tell, which
  must be counted before the switch.
- **Trait methods lose precision.** One that ties its result to a single
  parameter will tie it to all, so some callers must end a borrow sooner.
- **A body edit can change a public contract**: returning a borrow of `y` as
  well as `x` can break callers. `ark`'s API check on publish must compare
  the inferred borrows.

Removing syntax needs an edition after 1.0. Doing it before 1.0 avoids
supporting both forms.

## Alternatives

- **Keep lifetimes as an option.** No work, but two ways to say one thing,
  and the one the compiler can infer is the noisier.
- **A `from { x }` clause.** Blood infers borrows for functions with bodies
  and asks for this clause on ones without, when several inputs could be
  lent. It restores the precision lost on trait methods. Left out until real
  code needs it; it can be added later without breaking anything.
- **Move by default, as Blood does.** It avoids owner counts, but it changes
  what `var b = a` means in every program and undoes value semantics.
  Removing counts on a last use gets part of the gain with no language change.

## Implementation

1. **Share the summaries.** Done (Dec 23). `escape_check` already runs
   before the borrow checker (`compiler.fd`): `esc_publish_ties` hands the
   fixpoint's per-function summaries to the borrow check (escape.fd), and
   `bc_sig_ties_keyed` (borrowck.fd) reads them under `FID_INFER_TIES`,
   keyed as escape keys them (`f.name`, `Struct_method`,
   `TraitImplType_method`). The fixpoint runs over every function with a
   reference result, skipped or not, so no separate cache is needed; a
   signature without a body (a trait method) has no summary and keeps the
   coarse rule. The gate is `scripts/infer-ties-diff.sh`: the suite twice
   over one fid, `fid check` verdicts (borrowck is front-end only), Dec 23:
   0 of 4643 tests differed.
2. **View structs.** Done (Dec 24). The set is computed from field types,
   to a fixpoint, in both passes (`esc_collect_lt_structs` refreshes the
   alias flags each round; `g_bc_lt_structs` reads the finished map); a
   struct that declares lifetimes stays a view struct whatever its fields
   say, so the change is additive for existing sources. Tests:
   `test_view_nolifetime{,_nested,_store_fail,_block_fail,_return_fail}.fd`.
3. **Migrate.** Outside tests, only `stdlib/slice.fd` writes lifetimes.
   `fid fix` exists (TL3) but is error-driven; pre-1.0, skip the transition
   form: migrate the tree, remove the parser code, and give `'a` a targeted
   parse error naming the change.
4. **Views.** Done, apart from `unsafe` writes to a viewed `Vec`, which need
   their own tests: `test_slice_elements`, `test_str_ref`,
   `test_slice_in_block`, `test_*_of_temporary_fail`, `tests/leaks/views`.

**Tests.** Every `_fail` lifetime test keeps failing for the same reason with
its lifetimes removed, except those about the syntax itself. New must-fail
tests: a view outliving its owner, `push` while a view lives, a view sent to
a task, and recursive and generic functions returning borrows. A wrong tie is
a silent miscompile, so step 1 runs both rules over the suite and reports
every difference before it becomes the default. Pin tests for the switch:
`test_infer_ties_elided{,_transitive}.fd` (an elided signature borrows only
what the body can return, interprocedurally) and `test_infer_ties_mut_fail.fd`
(inference never guesses fewer); `test_view_nolifetime*` covers step 2.

**Speed gate.** `bench/run.sh` before and after on a quiet machine, for
n-body, json, regex, strings and compiler. Step 4 ships only if they improve.

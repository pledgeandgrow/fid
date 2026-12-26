# Borrow checker

The borrow checker of `fid` is compiler/borrowck.fd, a pass of its own after
type checking; the reference escape check is compiler/escape.fd. The rules
as the language states them are [reference.md § 8.4](reference.md#84-references).
Errors are E080 ([error-codes.md](error-codes.md#e080--borrow-conflict)) and
name the borrow that holds the value (`Held by: 'r' (&v, line 5)`) with a
`Fix:` line.

`--borrowck=off|warn|on` (a global flag, default `on`) turns the pass off or
makes its errors warnings. The checker is front-end only: no backend
changes, so a checker bug is a silent miscompilation, not a crash. The
frozen `fidesc` (src/borrowck.rs) checks the three rules, field paths,
two-phase borrows and NLL, but not K4/K5, borrows across calls or borrowed
strings.

## The three rules

1. **One `&mut` at a time:** `&mut x` while any borrow of `x` is live is an
   error.
2. **Many `&`, no `&mut`:** `&x` while `&mut x` is live is an error.
3. **No change while borrowed:** assigning or changing `x` while any borrow
   of `x` is live is an error.

`unsafe { }` blocks and `@unsafe` functions skip all three. Only `&T` and
`&mut T` are tracked: linear values, raw pointers and plain value moves are
not affected.

## Borrow paths and lifetimes

- **Field paths:** a borrow's key is a path (`s.a`, `s.inner.x`).
  `&mut s` conflicts with `&s.x`, `&mut s.x` with `&s.x`; `&s.x` and `&s.y`
  coexist. A nested write `s.a.z = ..` checks every prefix; casts are
  looked through.
- **Elements:** `&v[i]` is a borrow of `v`; `&mut v[0]` and `&mut v[1]`
  with distinct constant indices do not conflict.
- **Non-lexical lifetimes:** a borrow ends at its borrower's last use
  (`release_dead_borrows`, from a pre-pass that records each variable's last
  statement), at its scope's end, or when the borrower is reassigned
  (`release_borrow_by`). The old borrow is released before the new value is
  checked, so `mr = &mut z` after `mr = &mut y` is accepted.

```fides
var v = 10;
val r = &v;
print(*r);     // last use of r: the borrow ends
v = 20;        // accepted
```

### Two-phase borrows (Phase 4)

While a call's arguments are evaluated, a `&mut` argument is *reserved*
(`in_reservation_phase`, `reserved_mut_borrows`), not active: a shared
borrow made in the same argument list does not conflict with it, so
`copy_first(&mut v, &v)` is accepted. The reserved borrows become active
once the arguments are done and their temporary shared borrows released.

## Other checks of the pass

- **Iterator invalidation (K4):** changing a `Vec` while a `for` loop walks
  it is an error (`test_iter_invalidation_fail.fd`).
- **Field writes (K5):** `s.x = 1` while `s` is borrowed is an error; trait
  impl bodies are checked too.
- **Methods that change their receiver:** `recv.m(..)` counts as a change
  to `recv` unless `m` is a builtin reader (`bc_read_method`) or every user
  method called `m` (impls, trait impls, trait declarations) takes `self` as
  `&` or by value (`bc_user_read_method`, from `g_bc_meth_kind`). A builtin
  changing method's name (`push`, `insert`, `set`, ...:
  `bc_builtin_mut_method`) is a change whatever a user method of that name
  takes; a `&mut self` user method is a change whatever its name
  (`test_fc40_mut_method_named_get_fail.fd`).
- **Borrowed strings:** a `str` field of a `@scoped` struct reads as `&str`,
  which cannot be returned as `str`, stored, or passed to a user function's
  `str` parameter; a `@scoped` struct cannot be stored or sent
  (`test_borrowed_str_return_fail.fd`, `test_borrowed_str_pass_fail.fd`,
  `test_scoped_store_fail.fd`).
- **Escape (escape.fd, E058):** a reference cannot be stored, returned from
  a local, outlive its block, or be sent to another task.
- **Threads:** no trait-based `Send`/`Sync`: every argument of a spawned
  call must be `@send` ([memory-model.md](memory-model.md)). `@sync` is
  recorded and not checked.

## Borrows across calls

For `val r = f(args)` and `val r = recv.m(args)` the checker records which
arguments the result borrows; escape.fd already proves a returned reference
comes from a parameter.

**Which arguments the result borrows** (`bc_sig_ties`):

- a signature with lifetimes: the parameters carrying one of the result's
  lifetimes (`fn pick<'a>(x: &'a i64, y: &'a i64) -> &'a i64`: both;
  `fn first<'a>(x: &'a i64, y: &i64) -> &'a i64`: `x` only; `'static`:
  none);
- a signature without lifetimes whose result is a reference: every
  reference parameter (sound; write lifetimes to tie it to fewer);
- a method: parameter 0 is the receiver, so
  `fn peek_a<'a>(self: &'a Holder) -> &'a i64` makes `val r = h.peek_a()` a
  borrower of `h`, mutably when `self` is `&mut`. Methods are found by name;
  a name in several impls takes the union of their ties, and `Type_m` is
  found for a call written as a function.

**What each argument makes the result borrow** (`bc_tie_one`):

- `&path` / `&mut path`: that path, shared or mutably, and what `path`
  borrows when it is a variable holding borrows;
- a variable holding a shared borrow: what it borrows (`val q = &a;
  val r = only(q)`: `r` borrows `a` after `q` is dead);
- a variable holding a mutable borrow: the borrow is handed over
  (`bc_hand_over_mut`): `val m = &mut a; val r = id_mut(m)` makes `r` hold
  `&mut a` until its last use; if `r` ends first and `m` is used again, `m`
  holds it again (`bc_mut_release_handed`);
- a receiver: its path (mutably for `&mut self`) and what it borrows; a
  receiver bound to a reference (`val q = &a; q.m()`) passes on what it
  points to (`ref_vars`);
- `val w = v` where `v` holds borrows: `w` holds the same (a `&mut` moves).

Each tied argument is its own borrow: `r` holds the first, `r#1`, `r#2`, ...
the others, and all end when `r` does. Diagnostics name `r`.

**Trait methods:** `cap Pick { fn pick<'a>(self: &'a Self, other: &i64) ->
&'a i64; }` keeps its lifetimes as a function does (parser.fd
`pd_check_lifetimes`). An impl's method may tie its result only to the
parameters the trait's ties it to (`TypeChecker_check_impl_lifetimes`), and
the checker adds the trait's ties to `.m` (`bc_trait_sig_ties`).

**Structs with lifetime parameters:** `struct View<'a> { r: &'a i64, k: i64 }`
may hold a reference in a field (a field's lifetime must be declared;
`impl<'a> View<'a>` lets its methods use `'a`). A value of such a struct is
held like a reference (escape.fd `g_esc_lt_structs`): a local, a parameter
(`View<'a>` or `&View<'a>`, not `&mut View`), a result
(`fn make<'a>(x: &'a i64) -> View<'a>`) or a field of another such struct,
never stored in a Vec, HashMap, Box, global, other struct or task.
`val v = View { r: &a, .. }` makes `v` a borrower of `a`
(`bc_record_struct_borrow`; `v.r = &b`: `bc_record_field_borrow`).

Tests: `test_frontend_lifetime_*` (`_mut`, `_multi`, `_struct`, and the
`_fail` ones: `_mut`, `_mut_back`, `_multi`, `_method`, `_elided`, `_chain`,
`_struct_borrow`, `_struct_call`, `_struct_block`, `_struct_return`,
`_struct_store`, `_field_undeclared`), `test_frontend_method_read`,
`test_frontend_method_mut_fail`, `test_frontend_trait_lifetime` / `_fail` /
`_undeclared_fail`, `test_frontend_ref_field_fail`.

**Region lifetimes:** regions use the same lexical storage-depth relation as
other blocks (`escape.fd`, `EscRoot`). Outer storage may be borrowed in nested
regions; a target at a shallower depth may not retain a reference or raw
pointer to inner storage. Returns may retain parameter roots but not local
roots, and casts preserve the roots. These are compile-time checks, not a
runtime use-after-free workaround (`om162_region_lifetime_unit.fd` and the
§8.6 conformance fixtures).

## Not checked

- Reads against a mutable borrow: using `m` while `r = id_mut(m)` lives is
  not an error.
- A struct's lifetime parameters are not matched by name against a
  signature's (one lifetime each, by the parameter's position); generic
  structs with lifetimes are not instantiated by lifetime.
- No variance or subtyping of references.

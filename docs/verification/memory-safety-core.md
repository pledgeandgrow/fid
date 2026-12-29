# Memory safety on a core calculus (VF11)

A small calculus, λ-own, for the ownership rule of
[proposal 0004](../archive/proposals/0004-ownership-and-layout.md), the claim stated
for it, and a pen-and-paper proof sketch naming the compiler checks the
claim rests on. The calculus is checked by machine up to a bound
(`scripts/verify/own_model.py`, [The bounded model](#the-bounded-model-own_modelpy)),
and the model's programs are run through the compiler and compared
(`scripts/verify/own_diff.py`, [The differential check](#the-differential-check-own_diffpy)).
None of it is mechanised in a proof assistant.

## The claim

> A program accepted by `fid`, with no `unsafe`, `extern` or raw pointer,
> never reads or writes a freed heap block and never frees one twice.

Leaks are not excluded (a leak is safe; `scripts/verify/soak.py` measures
them, and VF16 found one, see [miscompile-log.md](miscompile-log.md) L1).

## The calculus λ-own

Types and values:

    τ ::= int | box             (box: a counted heap value — str, Vec, HashMap)
         | &τ                   (a borrow in this parameter-only core model)
    v ::= n | ℓ                 (ℓ: a heap address)

A heap H maps addresses to cells ⟨count, payload⟩. A frame maps variables to
values and marks each variable *owner* or *borrow*. Expressions are in
A-normal form (every intermediate value is named), which is what lowering
produces:

    e ::= x | n | new                     (allocate: count 1)
        | dup x                           (count + 1, same ℓ)
        | read x | write x n              (use the payload)
        | f(x₁, …, xₖ)                    (parameters borrow)
    s ::= let x = e                       (x owns the result)
        | x := e                          (drop the old value, own the new)
        | drop x                          (count − 1; free at 0; x cleared)
        | move y ← x                      (y owns, x is cleared: last use)
        | if x { s* } else { s* } | while x { s* } | return x

The lowering of proposal 0004 is a translation from source Fides into this
form: rule 2 gives `dup`/`move` at each place a value is kept, rule 3 a
`drop` at each scope exit and before each assignment, rule 4 a `drop` of
each unkept temporary at the end of its statement, rule 5 borrowed
parameters (with a `dup` at entry when the callee changes one).

Reduction is the usual small-step relation on ⟨frames, H⟩, with one rule of
interest: `read x` / `write x` when x's value ℓ has no cell in H is **stuck**
(that is a use after free), and `drop x` when H(ℓ) has count 0 or no cell is
stuck (a double free).

## The invariant

For a configuration ⟨frames, H⟩ define, for each address ℓ:

- owners(ℓ) = the number of owner variables, in all frames, holding ℓ, plus
  the number of times ℓ is held inside the payload of a live cell (an
  element of a Vec);
- borrows(ℓ) = the borrow variables holding ℓ.

**Inv.** For every ℓ:

1. (counts) ℓ ∈ dom(H) ⟺ owners(ℓ) > 0, and then H(ℓ).count = owners(ℓ);
2. (borrows are covered) if a borrow variable in frame k holds ℓ, some owner
   of ℓ is a variable of a frame j < k (an older frame), or a cell reachable
   from one, and **that owner is not dropped, assigned or moved while frame k
   is live**.

## Proof sketch

*Initial state:* empty heap, no variables: Inv holds.

*Preservation,* by cases on the step:

- `let x = new`: a fresh ℓ with count 1 and one owner (x). (1) holds.
- `let y = dup x`: count + 1, owners + 1. (1) holds.
- `move y ← x`: one owner leaves, one arrives: count unchanged. (1) holds.
- `drop x`: owners − 1 and count − 1; at 0, ℓ leaves H and has no owners.
  Could a borrow of ℓ survive? Only if its covering owner was x; (2) says x
  is not dropped while the borrowing frame is live, and frames newer than
  x's are the only ones that can hold a borrow covered by x. So no borrow
  survives. (2) holds.
- `x := e`: a `drop` of the old value then an own of the new: as above.
- call `f(x₁, …)`: the new frame's parameters are borrows of values the
  caller owns (or borrows, covered further down): (2) holds for the new
  frame with j = the caller or older. Counts do not change. (1) holds.
- `return x`: the callee's owners are dropped (as `drop`); the returned
  value is moved or `dup`ed into the caller's temporary (rule 2: returning
  keeps a value). Its borrows end with the frame. A borrow cannot be
  returned (escape check), so no borrow outlives its frame.
- `read`/`write x`: x holds ℓ; if x is an owner, owners(ℓ) > 0 so ℓ ∈ H by
  (1); if x is a borrow, its covering owner is live by (2), so again ℓ ∈ H.
  The step is not stuck.

*Progress:* by the last case, no `read`/`write` gets stuck, and `drop x` is
only inserted for an owner x, whose count is ≥ 1 by (1). So a well-formed
configuration never reaches the stuck states, which are exactly the use
after free and the double free.

## Extensions

The calculus grows by four kinds of owner and a second reference. Each is
in the bounded model (`own_model.py --ext ...`); the cases below extend the
proof sketch the same way.

    τ ::= … | Pr                 (a struct { f: box, g: box })
            | Ob                 (an enum { Nb, Sb(box) })
            | fn() -> τ          (a closure; captures by value)
            | Rc<box>            (a counted, shared, unchangeable cell)
    s ::= … | let s = Pr { f: x, g: y } | s.f := y | write s.f | s := t
            | let o = Sb(x) | o := Nb | let y = match o { Sb(v) => v, Nb => new }
            | let c = || e[x] | c()
            | let h = Rc::new(x) | let k = h.clone() | let y = h.get() | h.count()

**Owners.** owners(ℓ) of the invariant now also counts each managed field
of a struct variable, the payload of an enum variable, the box a closure
captured (its environment), and the content of an Rc cell (the cell is one
owner of it). An Rc cell ρ is owned by its handle variables:
H(ρ).count = handles(ρ), so `h.count()` is the number of live handles —
an observable count, which the differential check compares.

**Preservation, the new cases:**

- `let s = Pr { f: x, g: y }`: one `dup` per field (two for x = y): each
  field is one more owner. `let t = s` dups every managed field (the
  lowering's `__own_dup_N`); `s := t` dups t's fields *before* it drops
  s's old ones, which is what keeps `s := s` from freeing (the mutant that
  drops first is caught).
- `s.f := y`: `dup y`, then drop the old field. `write s.f`: copy-on-write
  on the field's cell, as on a variable's.
- An enum's payload is one owner; a `match` that keeps the payload dups it
  (the enum still holds it: it is not a move); `o := Nb` drops it.
- A closure owns a `dup` of what it captures, made when the closure is;
  copying the closure dups the environment, its scope's end drops it. The
  capture is a snapshot: a later write to x finds x's cell shared (count 2)
  and copies it, so the closure still reads the old value — the value
  semantics of "closures capture by value" (reference §4.6). A closure that
  read the variable instead is caught by its first such program.
- `Rc::new(x)`: a fresh cell (count 1) owning a `dup` of x. `clone` counts
  the cell, `get` dups the content, the last handle's drop frees the cell
  and drops the content. Nothing writes through an Rc, so it needs no
  copy-on-write; it holds boxes only, so no cycle can be built (a leak by
  cycle is outside the claim, as in Rust).
- Two references: Inv 2 holds for each separately. Rule 1 (no `&mut x`
  while any borrow of x is live) and rule 2 (no `&x` while `&mut x` is
  live) keep at most one changing path to a cell, so the snapshot a shared
  borrow takes cannot be changed behind it.

The proof of these cases leans on two more checks, added to the table
below: a write needs a `&mut` (a write through `&x` would change a cell
another owner shares without copying it: miscompile log OW1 shows `fid`
accepted one until Dec 3), and the closure's and the Rc's drops (OW3,
OW4).

## What the proof leans on

Each lemma above is a check in the compiler. If one is wrong, the claim is.

| Lemma | Check | Where | Tested by |
|---|---|---|---|
| In this core calculus, a borrow is never stored, returned, sent or captured by an escaping closure | reference escape check | `compiler/escape.fd` | `test_escape_*_fail.fd` |
| While a borrow of x is live, x is not assigned, dropped or moved (the "not dropped while frame k is live" of Inv 2) | borrow checker, K4/K5 | `compiler/borrowck.fd` | `test_borrow*_fail.fd`, `test_iter_invalidation_fail.fd` |
| Lowering inserts exactly one drop per owner on every path, a `dup` or a move wherever a value is kept, and clears a moved variable; it moves only a value nothing reads again, through its name or a reference | the ownership pass (`LOWER_RC`; `Lowerer_last_use` for moves) | `compiler/lower.fd`, section "Ownership" | `tests/leaks` (`scripts/leak-check.sh`), `--checked-alloc` runs, `scripts/verify/own_diff.py`; `ow2_*`, `ow6_*`, `ow7_copy_moves_while_borrowed.fd` |
| Counts are not shared between threads | values sent to a thread are copied (rule 8) | `lower.fd` spawn lowering | `test_spawn_send_fail.fd` |
| Collections drop their elements once | Vec/HashMap element ownership by type id | `stdlib/core.fd` `Vec_drop`, `HashMap_drop` | `test_vec_builtins.fd` |
| A change goes through an owner or a `&mut`, never a `&` (so a shared borrow's cell is never written behind it) | type checker / borrow checker | `compiler/typechecker.fd`, `compiler/borrowck.fd` | `test_mut_ref_fail.fd`; `tests/verify/bugs/ow1_write_through_shared_ref.fd` |
| A struct copy dups every managed field; an assignment dups before it drops | the ownership pass (`__own_dup_N`) | `compiler/lower.fd` | `own_diff.py --ext struct`, `tests/leaks/value_semantics.fd` |
| A closure reads and owns its captures and drops them; an Rc drops what it holds with its last handle | closure and Rc lowering | `compiler/lower.fd` | `own_diff.py --ext closure,rc`; `ow3_closure_capture_struct.fd`, `ow4_rc_of_struct.fd` |

The full language additionally permits parameter-tied returned references and
references in lifetime-parameter structs. Those cases are outside λ-own and
its proof sketch; see [borrowchecker.md](../reference/borrowchecker.md).

The third row is the large one: it is an informal claim about a few
thousand lines of lowering, and it is where bugs have been (AGENTS.md known
bugs 20–25). The fuzzers of VF1/VF2 under `--checked-alloc` (the `checked`
backend of `scripts/fuzz/gen_programs.py`) test it from outside.

## The bounded model (`own_model.py`)

`own_model.py` enumerates every program of an extended λ-own up to N
statements, applies the compiler's rules, and runs each accepted program
two ways. This is exhaustive bounded model checking, not a proof: a bug
that needs more than N statements is not excluded.

### What is modelled

Source statements over owners `a`, `b`, a reference `r`, and in callees a
`&mut` parameter `p` and a local `t`:

    let x = new | let x = y | x = new | x = y | write x | read x
    x.push(y)   | let y = x.pop()      | let r = &x | let r = &mut x
    r = &x      | r = &mut x           | { … }      | f_k(&mut x)

`x` may be `r` (or `p`) wherever the source allows a write through a
`&mut`. Boxes hold a number and a list of boxes, so a `Vec<Vec<…>>`
is covered, and `push`/`pop` move boxes in and out of boxes. The callees
f₀…f₄ write, reassign, push into themselves, copy-then-write and pop
through their parameter.

**Checks** (the front end): names declared before use; the borrow rules
of reference §8.4 with non-lexical lifetimes (a borrow is live until the
reference's last use; changing the borrowed variable — assignment, write,
push, pop, `&mut` — while it is live is an error; `&x` while `&mut x` is
live is an error); the escape rule (a reference may not be pointed at a
variable of a block deeper than its own).

**Lowered run** (proposal 0004): counted cells; `let x = y` duplicates;
`x = y` duplicates y, then drops x's old value; a write, push or pop on a
cell whose count is above 1 copies it first and counts the elements of the
copy; a block's owners are dropped at its end, last declared first;
parameters are borrowed (places), never dropped by the callee. After every
statement Inv 1 above is checked: each live cell's count is
the number of owners (variables and elements) holding it, and every owner
holds a live cell. A use of a freed cell or a drop of one is a failure; so
is any cell left at the end (a leak).

**Value run:** the same program on plain trees (no heap, no counts); a
reference is the place it names. The lowered run must read exactly what
the value run reads: the lowering is the value semantics (reference §8.1,
semantics.md M-value).

**Two-phase borrows** (borrowchecker.md Phase 4): `x.push(*r)` is
accepted when that push is r's last use, also when r borrows x: the push's
`&mut x` is reserved while its argument reads r. The lowered run reads r
(and dups the value) before it changes x, so this is sound, and `fid`
accepts it.

**Moves at last use** (compiler/lower.fd `Lowerer_last_use`):
`let x = y` hands y's value over without a `dup` when no later statement
names y, and y is then "moved" (a read of it is a failure). The compiler
decides by name; the model also requires that no reference pointing to y
is used later. The mutant `move_ignores_refs` drops that second condition
and is caught by `let a = new; let r = &a; { let b = a }; let b = r` (use
after free) — the shape of OW7.

### Extensions

`--ext` (default `all`) explores, beside the base calculus, each of these
with a smaller base alphabet (`ext_base`: new, copy, assignment, write,
read, push, one borrow of each kind, the call f₂) up to `--ext-size`
statements (default `--size`):

| Extension | Statements | Lowered run |
|---|---|---|
| `refs2` | a second reference `q`: `let q = &x`, `let q = &mut x`, `q = &x`, writes, reads and pushes through q | each reference is checked on its own (the borrow rules hold for every borrow of x) |
| `struct` | `let s = Pr { f: a, g: a }`, `let u = Pr { f: a, g: *r }`, `let u = s`, `s = u`, `let b = s.f`, `s.f = y`, `write s.f`, `read s` | a struct is two owner slots; a copy dups both fields, an assignment dups the new fields then drops the old, a field write is copy-on-write on the field |
| `enum` | `let o = Sb(x)`, `let o = Nb`, `let w = o`, `o = Sb(x)`, `o = Nb`, `let y = match o { Sb(v) => v, Nb => new }`, `read o` | the payload is one owner; the match dups it |
| `closure` | `let c = \|\| read x`, `let d = c`, `c()` | the closure owns a dup of x made at the capture; a copy dups it; scope end drops it |
| `rc` | `let h = Rc::new(x)`, `let k = h.clone()`, `h = k.clone()`, `let y = h.get()`, `read h.count()`, `read h.get()` | a counted cell owning a dup of x; clone counts the cell, get dups the content; the last handle frees the cell and drops the content; `count` is read as a value and must equal the value run's number of live handles |

The value run gives structs and enums as tuples, a closure the value it
captured, an Rc an id into a table of values that never change.

### Result

| Bound | Programs | Accepted | Failures | Time |
|---|---|---|---|---|
| 3 statements | 1,763 | 1,351 | 0 | < 1 s |
| 4 statements | 70,771 | 46,089 | 0 | 2 s |
| 5 statements | 3,399,403 | 1,859,415 | 0 | 91 s |

(Windows x64, Python 3.14, Nov 16; with two-phase pushes accepted, Nov
18: size 4 gives 46,671 accepted, size 5 1,896,043 in 50 s, 0 failures.)
The extensions:

| Extension | Size 4: programs / accepted | Size 5: programs / accepted | Failures | Time (size 5) |
|---|---|---|---|---|
| refs2 | 25,830 / 12,887 | 833,504 / 326,991 | 0 | 11 s |
| struct | 9,303 / 7,857 | 222,960 / 180,453 | 0 | 5 s |
| enum | 48,524 / 44,464 | 1,456,878 / 1,276,583 | 0 | 34 s |
| closure | 13,970 / 11,820 | 349,056 / 278,067 | 0 | 7 s |
| rc | 16,278 / 13,958 | 459,032 / 373,053 | 0 | 10 s |

Each mutant is caught, with the first counterexample the search finds
(the base ones at size 4):

| Mutant | Caught by |
|---|---|
| borrow checker off | `let a = new; let r = &a; f1(&mut a); let b = r` → use after free |
| escape check off | `let a = new; let r = &a; { let b = new; r = &b }; let b = r` → use after free |
| `x = y` drops before it duplicates | `…; a = a` → use after free |
| no copy on a shared write | `let a = new; …; f2(&mut a)` (push a into itself) → a cycle, leak |
| the copy does not count its elements | `let a = new; f2(&mut a); f2(&mut a)` → count 1, owners 2 |
| no drop at a block's end | `…{ …; let b = new }` → a cell without owner |
| a callee drops its parameter | `let a = new; …; f0(&mut a)` → an owner holds a freed cell |
| the borrow checker follows only `r` (refs2) | `let a = new; let q = &a; f2(&mut a); read q` → reads the old value |
| a struct copy does not count its fields | `let a = new; write a; let s = Pr { f: a, g: a }; let u = s` → count 3, owners 5 |
| `s.f = y` does not drop the old field | `…; let s = Pr { f: a, g: a }; s.f = a` → count 4, owners 3 |
| `s = t` drops the old fields first | `let a = new; let s = Pr { f: a, g: a }; write a; s = s` → use after free |
| a match keeping the payload does not count it | `…; let o = Sb(a); let b = match o { … }` → count 2, owners 3 |
| a closure captures without counting | `let a = new; write a; write a; let c = \|\| read a` → count 1, owners 2 |
| a closure reads the variable, not the capture | `let a = new; let c = \|\| read a; write a; c()` → reads 1, the value semantics 0 |
| Rc clone does not count | `…; let h = Rc::new(a); let k = h.clone()` → count 1, owners 2 |
| Rc get does not count | `…; let h = Rc::new(a); let b = h.get()` → count 2, owners 3 |
| a move at the last use by name, a reference to the variable read later (OW7) | `let a = new; let r = &a; { let b = a }; let b = r` → use after free |

`python3 scripts/verify/own_model.py --size 4 --self-test` runs on every
push (main.yml, `static-rust` job: the five extensions at size 4 too, and all 17
mutants, 5 s); `--size 5` every week
(verify-weekly.yml, own-model job; about 2 minutes with the extensions).
`tests/tooling/vf11-own-model-check.sh` checks all of this and, given a
compiler, runs the differential check below.

### What it rests on

The model's checks are a transcription of the reference's rules, not of
`compiler/borrowck.fd` and `compiler/escape.fd`; its lowering is a
transcription of proposal 0004, not `compiler/lower.fd`. So it shows the
**rules** are sound (to the bound) and pins which mistakes break them.
That the compiler implements them is tested by the suite
(`test_borrow*_fail.fd`, `test_escape_*_fail.fd`, tests/leaks,
`--checked-alloc`) and by running the model's own programs
through the compiler (below).

## The differential check (`own_diff.py`)

`scripts/verify/own_diff.py --fid <fid> [--size N] [--per K] [--rejected M]`
takes K accepted programs of each feature (base and the five extensions):
first one for every statement kind, statement and pair of consecutive
kinds no chosen program has yet, then every k-th of those that read
something. Each becomes a Fides function (a box is
`struct Bx { n: i64, kids: Vec<Bx> }`, `Pr`, `Ob`, closures
`fn() -> str`, `Rc<Bx>`; the callees f₀…f₄ are translated from the model
too); a batch file calls them in turn, each followed by a marker line. It
runs `fid run`, `fid run --leaks` and `fid run --checked-alloc` on each
batch and requires, per program: the printed lines are the model's value
reads, no block allocated on its lines is left, no fault. A batch that does
not build is split until each program `fid check` rejects is alone; those
are listed (`--strict` fails on them). With `--rejected M`, M programs the
model rejects for a borrow or escape reason are each checked alone:
`fid check` must reject them too. The report is `<out>/own_diff.json`.

The first runs (Nov 18, with the Nov 16 compiler) found OW1–OW7 in
[miscompile-log.md](miscompile-log.md), repros in `tests/verify/bugs/`: a
write through a shared reference accepted (OW1), leaks of `*p = v` through
`&mut` and of a popped struct element (OW2, OW6), closures capturing a
struct (OW3), `Rc` of a struct (OW4), borrows kept active past their last
use (OW5, stricter than §8.4), and a move at the last use by name while a
reference still read the variable (OW7, the one memory-safety failure). All
were fixed on Dec 3 (CN18).

    python3 scripts/verify/own_diff.py --fid $FID --size 4 --per 60 --rejected 10 --out build/own-diff
    bash tests/tooling/vf11-own-model-check.sh     # FID=$FID

## What is left

- Mechanising the calculus and the proof for all sizes (Coq/Lean/Iris; none
  is installed here). The bounded model checks every program up to 5
  statements, the extensions up to the same bound.
- A proof that `lower.fd`'s ownership pass is the translation assumed above:
  `own_diff.py` is a sampled differential test (every statement of each
  feature, then every k-th program); the full run (`--per -1`) takes hours.
- Not in the model: regions (§8.6), `@linear` (§8.7), `Arc` and threads
  beyond rule 8 (the model is one thread), `Box<T>` (LOWER_BOX_RC),
  `HashMap` and `str` payloads, generic `Option`/`Result` (the user enum
  stands for them), the `?` error path, `defer`, closures that change their
  captures, field borrows (`&mut s.f`), a struct or closure behind a
  reference.
- `stdlib/rc.fd`'s `rc_new`/`rc_drop` over `i64` are manual counting (a
  second `rc_drop` frees twice): outside the claim, like `unsafe`.
- The C and native runtimes themselves (the allocator, the counted-string
  header of known bug 21) are trusted.

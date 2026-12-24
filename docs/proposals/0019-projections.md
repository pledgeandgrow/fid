# 0019: Projections as checked, ephemeral places

- **Status:** proposed
- **Decision:** (pending)

## Problem

A safe mutable element accessor cannot return an unrestricted `&mut T`: the
returned reference would have to be tied to the receiver and could then be
stored or kept after the receiver is used again. Returning `T` is safe but
copies the element, and a `set` method requires a second lookup and bounds
check. This is especially awkward for generic containers and views.

Proposal 0018 makes borrowed view structs easier to write, but it does not
provide a mutable place whose borrow ends with one caller operation. Slices
still need a separate `get` and `set`, and user-defined containers cannot
express the place operation that built-in indexing has.

## Change

Add a **projection**, a function-like declaration whose result is lent only
for the caller's current place operation:

```fides
impl<T> Vec<T> {
    pub projection get_mut(self: &mut Vec<T>, i: i64) -> T {
        if i < 0 || i >= self.len() {
            panic("Vec index out of bounds");
        }
        lend vec_element_place(self, i)  // internal place primitive
    }
}

var v: Vec<i64> = Vec::new();
v.push(1);
v.get_mut(0) = 9;       // one checked, exclusive place operation
val x: i64 = v.get_mut(0);  // read, then copy i64
```

`projection` and `lend` are contextual words: they have this meaning only in
a projection declaration and at the tail of its body. They remain ordinary
names elsewhere. This avoids reviving edition-2026 `yield` or adding two more
reserved words (CN71).

A projection has a receiver, an explicit result element type, and a body that
ends in `lend p`, where `p` is a place expression. The first version accepts
one tail `lend`; conditional preambles are allowed, but loops, `defer`,
`async`, `await`, `spawn`, closures, recursion and effect operations are not.
These restrictions make the first lowering a checked place calculation, not
a coroutine.

The result type is not a reference type in the ordinary type system. A
projection call is legal only in these contexts:

- assignment, compound assignment and mutation of the projected place;
- a read that immediately copies or moves according to the ordinary element
  type rules;
- an immediate `&p` or `&mut p` whose borrow cannot outlive the enclosing
  statement and cannot be returned or stored.

A projection call cannot be stored as a function value, returned as a value,
sent to another task, captured by a closure, or used through `dyn`. Shared and
exclusive receiver borrows follow the existing borrow checker. A mutable
projection requires an exclusive receiver for the whole operation.

### Generic and library projections

Projections may be generic and may return a generic `T`. Monomorphization must
preserve the concrete element layout; no raw-word cast may turn an `f64` or an
inline struct into an `i64`. Public projections are part of a library's API,
including receiver mutability, element type and inferred effects.

Built-in indexing may later desugar to the same internal place machinery, but
the first version leaves existing indexing syntax unchanged. `stdlib/slice.fd`
is the initial user: `get_mut` must perform only the slice bounds check and
must not recheck the source `Vec`.

## What it breaks

No existing program changes meaning. The contextual declaration forms are new;
ordinary identifiers named `projection` or `lend` remain valid. No edition
gate is needed for the additive first version.

A projection is not a general replacement for references, iterators or
generators. In particular, it has no resumable state and no value can own its
result.

## Alternatives

- **Return `&mut T`.** Already expressible only under the reference escape
  rules; making it unrestricted would allow aliasing and dangling pointers.
- **Return a view struct.** Useful for long-lived shared views (0018), but a
  mutable view still has to be tracked as a borrow and can be kept beyond one
  operation. A projection deliberately cannot escape.
- **Pairs of `get` and `set`.** No frontend work, but two lookups, two bounds
  checks and copies for read-modify-write operations.
- **General Hylo-style coroutine projections.** Multiple suspension points
  and arbitrary code after `yield` require ownership-preserving continuations
  on every backend. That is a separate, much larger feature; this proposal
  uses a single tail place so all backends see ordinary IR.

## Implementation

1. **Syntax and AST.** Add contextual `projection` declarations and tail
   `lend`, with an AST node distinct from `Expr::Yield`. Serialization,
   semantic hashing, formatting and LSP support must treat the node as a place
   declaration, not as scheduling or generator syntax.
2. **Checking.** Reject illegal bodies and escaping call contexts. Resolve
   generic methods with the existing method machinery. Borrow the receiver for
   the complete place operation and root the result place in that receiver.
3. **Lowering.** Lower the preamble once, then lower the tail place in the
   caller's access context. Introduce no heap object, task, continuation or
   new runtime representation. Assignment uses the place directly; a read
   performs the ordinary typed load after the preamble.
4. **Monomorphization and review.** Verify `i64`, `f64`, strings, inline
   structs and generic nested containers. `fid explain` should show the
   projection preamble and the resulting typed place; no optimizer pass is
   required for correctness.
5. **Adoption.** Add `Slice.get_mut` only after the generic tests pass. Do not
   rewrite compiler sources to use projections until a stage 0 containing the
   feature is pinned.

**Tests.** One conformance file per illegal escape/body form; positive tests
for read, write, compound assignment, immediate borrowing and generic `f64` /
inline-struct results; bounds panics; aliasing rejection; a slice test proving
mutation does not copy the whole `Vec`. Run the focused tests on `run`, C,
pe_ir and nat before calling the first version complete. A separate negative
LSP/formatting test prevents `lend` from being accepted as generator
`suspension`.

**Kill switch.** `FID_PROJECTIONS=0` rejects the new declaration syntax while
the implementation is reviewed. Removing the switch is a language-stability
decision, not an optimization decision.

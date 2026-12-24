# 0025: Checked integer range types

- **Status:** proposed
- **Decision:** (pending)

## Problem

The compiler already derives integer ranges to remove dead bounds and overflow
checks, but that information is not a source-level contract. A percentage,
small array index or byte-like value is checked repeatedly at each use, or a
missing check becomes a run-time panic. A library `Ranged<i64, 0, 100>` cannot
integrate implicit widening, arithmetic or Vec indexing without operator
overloading and special conversion syntax.

A range type should make construction the checked point and let the existing
range analysis consume a fact guaranteed by the type.

## Change

Support ranged integer types in aliases, parameters, locals and return types:

```fides
type Percent = i64 in 0..=100;
type SmallIndex = i64 in 0..16;  // half-open: 0 through 15

fn clamp_percent(x: i64) -> Percent {
    return x as Percent;           // checked conversion
}

fn fifth(v: Vec<i64>) -> i64 {
    val i: SmallIndex = 5;
    return v[i];                    // no bounds check only if 5 < v.len()
}
```

`..=` is inclusive and `..` is half-open, matching the distinction already
used by ranges elsewhere in the language. Empty and reversed ranges are
compile-time errors. The first version accepts signed and unsigned fixed-width
integer bases with compile-time integer bounds representable in that base. No
floating-point, `bool`, `char`, platform-sized or arbitrary symbolic bounds.

The runtime representation is exactly the base integer. Range information is
compile-time metadata; there is no tag, heap object or additional ownership.

### Construction and conversion

- A compile-time constant outside its destination range is a compile error.
- A base-integer to range conversion uses `as RangeType` and is checked. A
  dynamic out-of-range value panics with the value, destination bounds and
  source location. `@wrapping` does not suppress this conversion check.
- Range to its base type is implicit and exact.
- Widening from a range whose lower and upper bounds are both contained in the
  destination range is implicit and has no run-time check.
- Narrowing uses `as DestinationRange` and is checked unless the source range
  is already a subtype.
- Generic code may use a ranged type argument, but the first version does not
  infer new symbolic range parameters.

A ranged value's validity is invariant. Raw-pointer writes, inline assembly,
FFI and other `unsafe` operations that can construct an invalid underlying word
are the caller's proof obligation, just as for other invalid enum/value states.
Safe assignment cannot bypass construction or conversion.

### Arithmetic

The first version deliberately uses **fallback to the base type** for `+`,
`-`, `*`, `/`, `%`, shifts and unary negation. For example, `Percent + i64`
returns `i64`; assigning the result back to `Percent` requires a checked
conversion. Ordinary checked overflow rules still apply to that base-type
operation.

This avoids surprising anonymous result ranges and complex divisor holes. A
later proposal can add interval propagation for operations where a precise
nonempty interval is representable. Comparison consumes ranged values without
conversion and returns `bool` as usual.

### Indexing and optimization

When a ranged integer indexes a Vec, array or slice, the checker records its
nonnegative lower bound and upper bound. The bounds check is removed only when
the type proves both `0 <= index` and `index < len` for the actual container
length. A range alone does not prove every index valid for every Vec.

`checks.fd` may consume the same facts for overflow/bounds elimination, but the
typechecker must accept/reject programs without relying on an optimizer being
enabled. The type guarantee is correctness; check elimination is a consequence.

### Library versus language

The language form is justified by implicit widening, checked `as` conversions,
ordinary operators and direct Vec-index integration. It does **not** add
operator overloading. A future library `Ranged<Base, Lo, Hi>` can wrap the same
representation for APIs that prefer a named generic type, but it is not the
first implementation.

## What it breaks

The `Base in lo..hi` type form is additive. `in` is already part of the language
and gains a type-position meaning; ordinary `in` expressions keep their
behavior. No edition gate is needed for the additive syntax.

Serialization and semantic hashing include both bounds and inclusivity. Public
API diffs treat a range change as a type change even though the machine
representation is unchanged. C/FFI declarations expose only the base integer;
they do not claim the foreign function preserves the range.

## Alternatives

- **Library-only `Ranged`.** Possible with const generics, but construction,
  operators and indexing become noisy without operator overloading.
- **Full dependent types.** Much more general, with substantially higher
  checking and inference complexity; fixed integer intervals address the
  immediate contract/use case.
- **Always propagate arithmetic intervals.** Attractive later, but division,
  shifts, overflow and non-contiguous results complicate the first version.
  Base-type fallback is explicit and predictable.
- **Assume annotations without checks.** Rejected: an invalid ranged word
  would make later check elimination unsound.

## Implementation

1. **Type and parser.** Add a ranged-integer type variant with base, bound
   values and inclusivity. Thread it through aliases, specialization,
   serialization, semantic hashes, formatting and LSP. Exhaustiveness checks
   must reject it in unsupported containers/FFI positions explicitly.
2. **Checking and conversion.** Implement constant construction, checked `as`,
   subtyping/widening and arithmetic fallback. Diagnostics name the value and
   range. No implicit base-to-range conversion for dynamic values.
3. **Lowering.** Represent the value as its base integer and lower dynamic
   conversion to the same explicit panic branch on every backend. No runtime
   layout changes.
4. **Range facts.** Publish the interval to existing checks/range analysis.
   Verify that disabling optimization never changes acceptance or runtime
   correctness, and that no stale range survives mutation or unsafe casts.
5. **Review switch.** `FID_RANGE_TYPES=0` rejects ranged type syntax during
   review. Compiler-source adoption waits for a stage 0 that supports it.

**Tests.** Inclusive/half-open endpoints; invalid/empty bounds; signed and
unsigned extremes; constant rejection; dynamic conversion panic; implicit
widening and checked narrowing; base-type arithmetic; comparisons; generic
use; Vec/array/slice index check elimination; mutation and unsafe invalidation;
FFI restrictions; and semantic/API hash differences. Run positives and
negatives on `run`, C, pe_ir and nat, with `fid explain` confirming which
checks are removed.

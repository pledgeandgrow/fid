# 0021: Declared affine abilities and effect rows

- **Status:** proposed; declared abilities are implemented (`compiler/abilities.fd`:
  a declaration registry, typed operation and handler checks, propagation
  to a fixpoint; `tests/tooling/ev25_abilities_unit.fd`); effect rows,
  generic substitution and continuation lowering are not
- **Decision:** (pending)

## Problem

Section 9.4 handlers now carry typed arguments and results and enforce an
affine `resume`, but an operation's interface is still inferred from whichever
`do` sites and handlers happen to exist. A `do` is confined to a `handle` block
in the same function, and the fixed runtime effect set cannot say that a
library function needs `State<Config>` or `Log`.

This makes effect interfaces unstable: adding a `do` with a different argument
type can change the meaning of unrelated handlers, and a helper cannot expose
its required handler in its signature. Declared abilities should provide that
interface without adopting multi-shot or escaping continuations.

## Change

### Declarations

```fides
ability State<S> {
    get() -> S;
    put(next: S) -> void;
}

ability Log {
    write(message: str) -> void;
}

fn read_name() -> str !{State<Config>} {
    return do State<Config>.get().name;
}
```

An ability declaration gives every operation a name, typed parameters and a
result type. Operations have no default body. An ability may have ordinary
type parameters; references, function values and non-`@send` values follow the
same ownership restrictions as other function signatures.

`do Ability.op(args)` uses the declared signature. For a generic ability the
compiler infers the type arguments from the expected operation result and
arguments where possible; an explicit `do State<Config>.get()` is the fallback.
Duplicate or unknown operations and mismatched arguments are errors at the
`do` site.

The word `ability` is contextual at a top-level declaration. Existing effect
names (`IO`, `Net`, `Spawn`, and the other fixed effects) remain valid and
cannot be redeclared as abilities.

### Propagation and handling

A `do` that is not handled in the current function adds the ability to that
function's inferred effect set instead of being rejected immediately:

```fides
fn program() -> str !{State<Config>, Log} {
    log_name();                    // Log
    return read_name();            // State<Config>
}
```

A `handle body with { ... }` checks every operation against the declaration.
The handled body's effect set loses the handled ability; the handler bodies'
own effects remain. A handler for only some operations leaves the unhandled
operations' ability in the result effect set. At `main` and other externally
visible entry points, every remaining user ability must be listed in the
signature; an undeclared inferred ability is an ordinary effect error.

This is effect subtraction for one ability instance, not deletion by operation
name: handling `State<Config>` does not remove `State<Other>`. Nested handlers
choose the innermost dynamically active handler for the same ability instance,
while a handler's own body is outside that handler, preserving section 9.4's
existing rule.

A handler that does not resume exits its `handle` expression as it does today.
`resume` remains affine and scoped: at most once on every path, never in a
loop or closure, and `cont` is not a value. No continuation may escape, be
stored, cross a task/thread, or be resumed after its handler returns.

### Effect polymorphism

Effect sets gain row variables only where a higher-order signature needs them:

```fides
fn apply<T, effect E>(f: fn() -> T !{E}) -> T !{E} {
    return f();
}

fn log_around<T, effect E>(f: fn() -> T !{E}) -> T !{E, Log} {
    do Log.write("enter");
    return f();
}
```

`effect E` declares an effect-row parameter, not a runtime type. Instantiation
substitutes and unions rows; duplicate effects collapse. A function value's
type includes its row, so a `!{}` function cannot be passed where `!{Log}` is
required and then have its effects silently erased. Existing higher-order
per-call inference remains the shorthand for source that does not write a row.

Trait methods and `dyn` function signatures must use explicit rows. The first
version does not infer rows through a `dyn` table whose concrete implementation
is unknown. Generic abilities and row variables are monomorphized before
lowering; no type or effect dictionary is added to the runtime representation.

## What it breaks

Existing local handlers keep their syntax and behavior. Declared operation
signatures can expose inconsistencies that inference previously accepted, but
only for code that opts into an ability declaration.

Allowing an unhandled `do` to propagate changes section 9.4's rule. During
migration, the current same-function rule stays in edition 2026; declared
abilities and cross-function propagation are edition 2027. `fid fix` can add
inferred concrete effect annotations, but it must list ambiguous generic
handlers for manual review rather than guessing a row variable.

No managed runtime, cloud database, multi-shot continuation or arbitrary
mobile computation is introduced.

## Alternatives

- **Keep local inferred handlers.** Smaller, but helpers cannot describe their
  handler requirements and interfaces remain dependent on use sites.
- **Exceptions only.** Non-resuming errors are simpler, but do not cover state,
  logging, IO fakes or parsers. Proposal 0020 considers a deliberately narrow
  non-local error form separately.
- **Multi-shot delimited continuations.** Powerful enough for backtracking and
  probabilistic programming, but ownership, stack copying and predictable
  native layout become substantially harder. Not part of this proposal.
- **Unison-style content-addressed abilities and durable computations.** The
  ability interface is independent of EV26's semantic hashes; no codebase
  database or process migration is needed.

## Implementation

1. **Declarations and serialization.** Add `AbilityDef` and typed operation
   signatures to the AST, module imports, `ast_ser`, semantic hashing,
   formatter, LSP and documentation generation. Resolve generic ability
   instances like generic structs.
2. **Concrete effect propagation.** Infer user abilities through the direct
   call graph to a fixpoint alongside fixed effects. Implement handler
   subtraction and entry-point checking. Edition 2026 keeps the old rule;
   edition 2027 accepts propagation only for declared abilities.
3. **Direct-call lowering.** Represent the active handler context explicitly
   in IR and pass it through direct synchronous calls that require abilities.
   The context is scoped and borrowed; it is not a global. A non-resuming
   handler exits through the existing handle-block control flow. All backends
   consume the same explicit IR, with no native unwinder dependency.
4. **Rows and function values.** Add row substitution to function types,
   generics and trait signatures. Closure lowering must carry the handler
   context only for the lexical extent proved by the scoped-continuation
   rules; reject escaping closures requiring an ability in the first version.
5. **Backend work.** Lower direct calls first, then rows/function values on
   `run`, C, pe_ir and nat. Verify drops when a handler resumes once and when
   it does not resume. No backend may implement propagation by a mutable
   process-global handler pointer.
6. **Migration.** Add concrete `fid fix --edition=2027` annotations only after
   inference is stable. Do not use declared abilities in compiler sources
   until stage 0 is re-pinned.

**Tests.** Declaration/arity/type errors; generic ability instances; concrete
propagation through several frames; partial and nested handlers; effect
subtraction; row-polymorphic pure and effectful function values; trait/dyn
rejection and support as implemented; affine-resume regressions; unhandled
entry-point errors; edition behavior; and leak tests for owned arguments,
results and handler state. Run the complete focused set on all four backends.

**Kill switch.** `FID_ABILITIES=0` rejects ability declarations and
cross-function propagation. Existing section 9.4 handlers remain available
under their edition rules while the design is reviewed.

# 0020: Statically scoped multi-frame error return

- **Status:** proposed
- **Decision:** (pending)

## Problem

Deep parsing and I/O code often turns every intermediate return type into
`Result` only to forward the same error with `?`. The forwarding is safe, but
it obscures the ordinary return types and adds identical branches to every
frame. The existing effect handlers resume at the operation; they do not
express a non-resumable exit to a particular caller.

A general non-local `longjmp` is not acceptable: it could skip destructors,
cross tasks, leave locks held, or target a stack frame that no longer exists.

## Change

Permit a checked exit to a named, statically enclosing function:

```fides
fn load(path: str) -> Result<Config, LoadError> {
    val text = read_config(path);       // may exit to load
    return Result::Ok(parse_config(text));
}

fn parse_config(text: str) -> Config {
    if text.len() == 0 {
        return LoadError::Empty from load;
    }
    // ordinary parsing, with no Result in this signature
}
```

For the first version, `return e from f` is legal only when all of these are
proved:

- `f` returns `Result<T, E>` and `e` has type `E`;
- every call to the raising function is in the direct, synchronous call graph
  rooted at this same `f`, with no possible entry from another root;
- that call graph is acyclic and contains no function-pointer, `dyn`, FFI,
  `comptime`-generated, task, thread, signal or interrupt boundary;
- every intermediate frame can run its ordinary `defer` statements and drops.

The raising function's signature records the target in its API (for example,
diagnostics display `exits to load with LoadError`). A call outside the proved
root is a compile error, not a run-time search for a stack frame. Recursion,
function values and generated targets are left out rather than given dynamic
semantics.

At the boundary, `load` returns `Result::Err(e)`. Every intermediate frame runs
its `defer` statements and drops in the same order as an ordinary early return.
No lock is implicitly released except by the existing scoped guard/drop rules.
The feature never crosses a task or thread and cannot target a frame that has
already returned.

The first version allows one error type per target and only direct calls whose
complete graph the compiler can see. Generic raising functions are allowed only
after monomorphization proves the same target and error type for every instance.

## What it breaks

No existing source changes meaning. The `return e from f` form is new; `from`
is contextual in this form and remains an ordinary identifier elsewhere.

Public API checking must include the target and error type. Moving a raising
function to another target, or making a previously direct call indirect, can
make callers invalid and must be reported by `ark`'s API checks.

This is not an exception mechanism: there is no dynamic handler lookup, no
catch of arbitrary errors, and no resumption at the raise site.

## Alternatives

- **Keep `Result` and `?`.** Already general and composable. This proposal is
  justified only if real code shows substantial forwarding boilerplate.
- **A typed non-resuming effect.** More general and avoids naming one concrete
  function, but requires ability declarations, effect polymorphism and a
  handler-lowering design (EV25). It should be the long-term route if more
  than simple local call trees need this behavior.
- **Stack unwinding.** Rejected: it introduces backend-specific unwinder ABI,
  foreign-frame questions and a dynamic target validity problem.
- **A hidden `Result` in every intermediate signature.** The implementation
  may use equivalent branches, but silently changing source-level signatures
  would make trait and function-value behavior ambiguous. The checked call
  graph restriction avoids that ambiguity.

## Implementation

1. **AST and type checking.** Record the target and error expression in a new
   statement node. Build the target-rooted direct call graph and reject every
   unsupported entry or boundary before lowering. Include the exit contract in
   semantic hashes, formatting, diagnostics and LSP hover.
2. **IR lowering.** Give each checked target region an error slot. At the raise,
   store the owned error and branch through ordinary cleanup. After every call
   that can exit, test the slot and branch through the caller's cleanup; the
   boundary constructs `Result::Err`. No machine stack is unwound.
3. **Backend neutrality.** The same explicit IR branches run on `run`, C,
   pe_ir and nat. No `setjmp`, exception tables or runtime panic machinery is
   involved. Unused intermediate return values are never observed on the exit
   path.
4. **Ownership.** Reuse the ordinary early-return drop paths. Add leak tests
   for strings, Vecs, boxes and scoped guards in every intermediate frame.
5. **Review gate.** `FID_MULTIFRAME_ERRORS=0` rejects the syntax until the call
   graph and ownership tests pass. Adoption in compiler sources waits for a
   stage 0 containing the feature.

**Tests.** Positive two- and three-frame exits; every `defer` order; error
ownership; generic `f64` and inline-struct ordinary returns; wrong target/error
type; external entry; recursion; indirect/dyn/FFI calls; task/thread and
async boundaries; target returning while an attempted raise is unreachable.
Run positives and negatives on all four backends, plus the leak checker.

If this checked-call-graph version proves too restrictive for real parsers,
stop and design a typed non-resuming ability instead of adding dynamic stack
search as a fallback.

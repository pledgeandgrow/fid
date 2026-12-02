# 0009: No structural memory leaks in safe Fides

- **Status:** accepted as the memory-model contract; implementation is in
  progress. This proposal sharpens proposal 0004 and does not introduce a
  tracing garbage collector.
- **Decision:** safe Fides must not use "leave it allocated" as the answer
  to unknown ownership. Every managed allocation is released when its owner,
  scope, task, or region ends. Ownership the compiler cannot make explicit is
  a compile-time error, never a silent leak.

## The guarantee, stated honestly

Fides can and should guarantee:

> In safe Fides, every managed allocation is automatically released when its
> owner, scope, task, or region ends.

It cannot guarantee that every arbitrary program uses bounded memory. A cache,
global queue, listener list, or other still-reachable data structure can grow
forever in any language, including one with a tracing GC. Those are semantic
leaks: the memory is reachable and the program can still use it. They are
outside this guarantee.

The guarantee also excludes memory whose ownership is deliberately outside
the safe model:

- raw memory manipulated in `unsafe` code;
- direct calls to low-level allocation primitives;
- memory owned by external C libraries unless the FFI declaration or wrapper
  says who owns it;
- memory a program intentionally keeps reachable until process exit.

Managed memory means `str`, `Vec`, `HashMap`, structs, enums and tuples that
contain them, `Box`, `Rc`, `Arc`, closure environments, futures, tasks,
channels and values stored in them, provided the values remain inside safe
Fides ownership.

## Rules

1. **Ownership is total.** Every managed value has an owner. Type erasure is
   not ownership erasure: values crossing `dyn`, `Future`, `Result`, closure
   environments, arrays, vectors, maps, channels and FFI boundaries either
   carry enough type information to drop them or are rejected.
2. **No unknown-ownership fallback.** Lowering may not fall back to treating
   a managed value as a plain `i64` because its type is inconvenient to
   recover. That is a compiler bug first and, when user-visible, a
   compile-time error rather than a leak.
3. **Scopes and control flow drop exactly once.** Variables are dropped at
   scope end and when replaced. Temporaries are dropped at statement end
   unless ownership is transferred. This holds through `return`, `break`,
   `continue`, `?`, `defer`, `errdefer`, task cancellation, region exits and
   closure destruction.
4. **`Rc` and `Arc` are owned values.** Copying a handle counts one more
   owner automatically; scope exit drops one automatically. `clone()` remains
   as an explicit additional copy, but it is not required for correctness.
   Manual `.drop()` is not part of safe use: it would release the same owner
   again. The last owner releases the payload according to its type tag.
5. **Shared payloads are values, not mutable aliases.** `get()` on an
   `Rc`/`Arc` gives an owned copy for an aggregate payload and an owned handle
   for a collection payload. Copy-on-write then preserves Fides value
   semantics. Without interior mutable shared state, a strong ownership cycle
   cannot be constructed in safe code.
6. **Regions are the graph-shaped-memory answer.** Object graphs, request
   memory, compiler-like structures and intentionally cyclic topologies belong
   in regions (or in index-based data structures) whose bulk lifetime is
   explicit. Region escape checking must copy out soundly or reject escapes.
7. **Threads do not share non-atomic ownership.** Values sent to tasks and
   channels are copied or moved so no non-atomic count is shared. `Arc` may
   share only where atomic counting and immutable payload semantics make that
   sound; otherwise it follows the same copy rule.
8. **The IR is checked.** The ownership verifier must be able to account for
   every SSA value of managed type on every control-flow path: moved, stored,
   returned, or dropped exactly once; never zero times and never twice.

## What implementation must fix

The contract exposes these known holes, tracked in the compiler roadmap:

- replacement through `*p = v` must drop the old managed value (FC18);
- dynamic-call struct results, untyped `Result` region exits and repeated
  awaits must not deliberately leak (FC27);
- lowering must stop re-inferring types with an `i64` fallback where the type
  checker already knows the answer (FC26);
- closure environments, arrays, enum payloads, collections of structs and
  collections of shared handles must all use the same ownership rule;
- the leak gate must cover shared ownership, aggregate replacement, escaping
  closures, regions, task results, enum payloads and nested collections.

## Alternatives rejected

- **A tracing GC:** contrary to the realtime, deterministic, bare-metal and
  no-pause goals, and still unable to eliminate semantic leaks.
- **Retaining the leak fallback:** simple, but incompatible with a memory-safe
  systems language. It turns every missing type or ownership edge into a
  silent leak.
- **Manual `Rc`/`Arc` drops:** incompatible with automatic ownership unless
  the language gains full linear move checking. Fides deliberately uses value
  semantics and copies instead.

## Compatibility

Programs that already treat values as values need no source change. Programs
that rely on manual `Rc`/`Arc` drops must remove those calls; smaller scopes
or regions express early release. Programs that mutate an aggregate directly
through `Rc::get()` were relying on shared mutable aliases and must instead
replace the value or use an explicit synchronization/interior-mutability type
when one exists.

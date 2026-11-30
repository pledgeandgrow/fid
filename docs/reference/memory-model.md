# Memory model

What one thread may see of another's writes. Fides uses the C++11 model, as C,
Rust, Swift and Zig do (proposal 0003).

## What the compiler checks against data races

A data race is two threads touching the same location, at least one writing,
with nothing ordering them. The goal is that safe Fides cannot have one. What
is checked today (`fid`):

- A global written by a function that runs on another thread must be written
  under a lock or through an atomic: the compiler rejects the program
  otherwise ("Race error ... writes the global ... with no lock"). The
  read side is checked too (Nov 29): a thread that *reads* a mutable
  global another thread writes, without holding a lock, is rejected the
  same way ("... reads the global ... which is written, with no lock").
  A read may hold a read lock (a write may not). If either side slipped
  past the check, a scalar torn read would be a wrong value and an owned
  `str`/`Vec`/`HashMap` copied while written could tear the header word
  of one value between reader and writer; the counts are atomic, so even
  that stays a wrong-value race and cannot corrupt memory — but it is a
  race, and the rule the checker enforces is the strict one: a mutable
  global a thread touches, it touches under the lock.
  The check cannot see a happens-before edge the program establishes by
  other means — the publish-before-spawn pattern, where a table is written
  in setup and only read by the workers afterwards, looks identical to a
  race. The escape is `unsafe`: reads and writes of a mutable global
  inside an `unsafe` block (or an `@unsafe` function) are exempt, and the
  SAFETY comment is where the edge is stated (Nov 29 — the compiler's own
  parallel workers use exactly this for their published tables).
- A value sent to another thread (`spawn`, `p_thread_spawn`, a channel) must be
  `@send`: numbers, `bool`, `str`, enums, `@send` structs, structs whose fields
  are all `@send`, and `Vec`/`HashMap`/`Option`/`Result`/`Box`/`Future`/
  `Mutex`/`Channel` of such types. References and raw pointers are not
  (`test_spawn_send_fail.fd`, `test_race_ptr_fail.fd`).
- Shared memory between threads is meant to be `p_shared_alloc` blocks used
  through atomics, or data behind a mutex.

Spawn arguments, raw `p_thread_spawn` arguments and channel sends of `str`,
`Vec` and `HashMap` are isolated before the receiver can see them
(`compiler/lower.fd`, `stdlib/core.fd`). When the sent expression is a value
the sending statement owns outright — a fresh temporary or a variable moved
on its last use — the compiler consumes it and `p_send_move` transfers it
without a copy when every owner count it reaches is one (immutable strings
need no count). Otherwise it is copied whole and that owner is dropped. A
value still owned by the sender is copied whole with `p_send_copy` as before.
Thus the fast path never shares an owner count, and the copy path shares no
buffer. A plain struct, enum or array passed to `spawn` is heap-copied; one
holding owned data is rejected. Channels and raw `p_thread_spawn` are
stricter because they carry untyped words: primitive words, synchronization
handles, and `str`/`Vec`/`HashMap` values may be sent, while structs, enums,
tuples, arrays, `Option`/`Result` and `Box` are rejected rather than
crossing as pointers into the sender.

The owner counts that back copy-on-write — counted `str` headers and the
`Vec`/`HashMap` share boxes — are **atomic**: increments, decrements and
the first-share compare-and-swap go through the same atomic operations as
`Arc` counts, so two threads that reach the same value through a route
isolation does not close (a mutable global, shared memory in `unsafe`, a
raw-word cast) cannot corrupt its ownership, and exactly the last owner
frees. `Rc` and `Box` counts stay non-atomic by design: they are the
single-threaded ownership types, the typechecker rejects them on every
thread-crossing path, and `Arc` is the counted type meant to be shared.

The counts being exact does not order the *contents*: mutating a value in
one thread while another copies or reads it through such a route is still
a data race (copy-on-write protects contents only when the mutation and
the sharing are themselves ordered — inside one thread, or across a lock,
a channel or a spawn). The race that remains is a data race on contents,
not memory corruption.

`unsafe` code that shares raw memory without these is responsible for its own
ordering.

## Synchronization

These operations order memory: everything a thread wrote before a *release*
is visible to a thread after the matching *acquire*.

| Release | Matching acquire |
|---|---|
| Unlocking a mutex | Locking it next |
| Sending on a channel | Receiving that value |
| `spawn f(x)` | The start of `f` |
| The end of a task | `await` on it, or the end of its `spawn scope` |
| An atomic store with `Release`, `AcqRel` or `SeqCst` | An atomic load with `Acquire`, `AcqRel` or `SeqCst` that reads it |

## Atomics

`use atomic;` gives `Atomic` (one shared 64-bit word) and the orders:

- `Relaxed`: the operation is atomic, and orders nothing else. For counters.
- `Release` (stores) / `Acquire` (loads): publication, as in the table above.
- `AcqRel`: both, for read-modify-write operations (`swap`, `compare_swap`,
  `fetch_add`).
- `SeqCst`: as `AcqRel`, and all `SeqCst` operations form one order that
  every thread agrees on.

```fides
use atomic;
val data: Atomic = atomic_new(0);
val ready: Atomic = atomic_new(0);
// writer
data.store(42, Order::Relaxed);
ready.store(1, Order::Release);
// reader
while ready.load(Order::Acquire) == 0 {}
println(data.load(Order::Relaxed));   // always 42
```

`memory_fence(order)` orders the accesses around it as an atomic with that
order would.

## On each backend

Today every atomic operation runs as `SeqCst`, which is always correct (a
stronger order than asked for):

| Backend | Load | Store | Read-modify-write |
|---|---|---|---|
| C (gcc, clang, zig) | C11 `atomic_load` (seq_cst) | `atomic_store` (seq_cst) | `atomic_fetch_add`, `atomic_compare_exchange_strong` |
| C (MSVC) | `InterlockedCompareExchange64` | `InterlockedExchange64` | `InterlockedExchangeAdd64`, `InterlockedCompareExchange64` |
| Native x86-64 | `mov` | `xchg` | `lock xadd`, `lock cmpxchg` |
| Interpreter | one thread at a time | | |

On x86-64 a `mov` load and an `xchg` store are sequentially consistent, so the
native path loses nothing. Lowering `Relaxed`, `Acquire` and `Release` to
cheaper instructions matters on ARM64 (`ldar`/`stlr` instead of full
barriers) and is left for that backend.

# Memory model

What one thread may see of another's writes. Fides uses the C++11 model, as C,
Rust, Swift and Zig do (proposal 0003).

## What the compiler checks against data races

A data race is two threads touching the same location, at least one writing,
with nothing ordering them. The goal is that safe Fides cannot have one. What
is checked today (`fid`):

- A mutable global that threads share is held in a lock type: `Mutex<T>`
  (stdlib `sync`: the value and its mutex in one object, private fields,
  every way to the value through `get`/`set`/`update`, which lock),
  `Atomic` (stdlib `atomic`) or `SyncCounter` (stdlib `sync`) — CN52's
  strict rule (Dec 1). The race check reads the global's type, not the
  names of the calls around the access: a function that runs on another
  thread and writes a plain mutable global is rejected ("Race error ...
  writes the global ... with no lock type holding it"), and so is one that
  *reads* a plain mutable global written anywhere, in setup before the
  spawn included ("... reads the global ..., which is written ...").
  Taking a lock (`p_mutex_lock`, `sync_mutex_lock`, a read or write lock)
  around a plain global no longer makes it pass: the check cannot tell
  which global a lock guards, and before the strict rule a mutex made on
  the spot, guarding nothing, passed. A lock-typed global gets its value in
  its declaration; assigning the global itself while threads use it is a
  race and is rejected too. A program's own struct named `Atomic` or
  `Mutex` is no lock type: only the stdlib's are. If either side slipped
  past the check, a scalar torn read would be a wrong value and an owned
  `str`/`Vec`/`HashMap` copied while written could tear the header word
  of one value between reader and writer; the counts are atomic, so even
  that stays a wrong-value race and cannot corrupt memory — but it is a
  race.
  The check cannot see a happens-before edge the program establishes by
  other means — the publish-before-spawn pattern, where a table is written
  in setup and only read by the workers afterwards, looks identical to a
  race; so does a plain global used only with a mutex held. The escape is
  `unsafe`: reads and writes of a mutable global inside an `unsafe` block
  (or an `@unsafe` function) are exempt, and the `// SAFETY:` comment
  (which `fid lint` requires, CN55) is where the edge or the lock is
  stated (the compiler's own parallel workers use exactly this for their
  published tables).
- A function value is not `@send` (BG256, decided Dec 1): its type does
  not say whether it captures anything, so it does not reach another
  thread. A spawned function is named in the `spawn`; stdlib `parallel`'s
  higher-order helpers (`par_map`, `par_reduce`, ...) run on the calling
  thread for that reason.
- A value sent to another thread (`spawn`, `p_thread_spawn`, a channel) must be
  `@send`: numbers, `bool`, `str`, enums, `@send` structs, structs whose fields
  are all `@send`, and `Vec`/`HashMap`/`Option`/`Result`/`Box`/`Future`/
  `Mutex`/`Channel` of such types. References and raw pointers are not
  (`test_spawn_send_fail.fd`, `test_race_ptr_fail.fd`).
- Shared memory between threads is meant to be `p_shared_alloc` blocks used
  through atomics, or data behind a mutex.

Spawn arguments, raw `p_thread_spawn` arguments, raw channel sends of
`str`, `Vec` and `HashMap`, and every value sent on a typed channel
(`Chan<T>`, `stdlib/channel.fd`) are isolated before the receiver can see
them (`compiler/lower.fd`, `stdlib/core.fd`). Whether a value moves or is
copied is decided at compile time (EV6, `lower.fd` `Lowerer_su_*`), with no
run-time scan: it moves with no copy when the sending statement owns it (a
fresh temporary, or a variable moved on its last use) and the function's
source proves that nothing else owns it or anything inside it — a fresh
value, or a local whose every definition is fresh, that is never kept
anywhere else (alias, field, element, argument, capture, reference,
return), and into which only fresh values are stored. Anything else is
copied whole with `p_send_copy`, which shares no buffer and no owner count
with the original. So neither path ever shares an owner count between the
threads. The analysis is conservative: a construct it does not know counts
as another owner, which costs a copy, never sharing.

Structs, enums and tuples cross too, their strings and collections with
them: `spawn` heap-copies such an argument, and a typed channel carries it
as a heap copy that `recv` moves into the receiver's value. When the value
is not proved unique, the copy gets whole copies of its own of every
`str`, `Vec` and `HashMap` in it (`__send_dup_<i>`, generated per type;
core's `__p_elem_send`/`__p_mem_send` for struct elements of a Vec or a
map). A `Box` or an `Rc` inside is rejected (shared by its copies, with a
count that is not atomic). Raw channels and raw `p_thread_spawn` stay
stricter because they carry untyped words: primitive words,
synchronization handles, and `str`/`Vec`/`HashMap` values may be sent,
while structs, enums, tuples, arrays, `Option`/`Result` and `Box` are
rejected rather than crossing as pointers into the sender — `Chan<T>` is
the typed way to send them.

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

### Module state in the standard library (EV6 audit, Dec 1)

The concurrency modules proper (`async`, `atomic`, `channel`, `sync`) hold
no mutable module state. Seventeen other modules do, with no lock; none of
them starts an OS thread itself (`http2_tls` and `http` run their
connections as green tasks with `task_go`, on the thread that serves). A
program that reaches any of this state from a spawned thread, directly or
through a function value the module stores (`jobs`' backend functions), is
rejected by the race check above (`test_ev6_stdlib_state_thread_fail.fd`;
checked for `events`, `jobs` and `nn_module`), so these modules are used
from the main thread. No global access in them is inside `unsafe`, so none
is exempt.

| Module | Global(s) | Kind |
|---|---|---|
| asset | `g_asset_mgr` | state changed in use (counts, totals) |
| audio_mixer | `g_mixer` | state changed in use |
| ecs | `ECS_COMP_NAMES`, `ECS_DEAD` | registries that grow in use |
| events | `EV_NAMES`, `EV_HANDLERS`, `EVQ_NAMES`, `EVQ_ARGS` | handler registry and queue |
| game | `GAME_FB`, `GAME_FB_PATH` | frame buffer drawn into; output setting |
| http2_tls | `h2t_creds` | set before the accept task starts, then read |
| https | `https_server_creds` | set by `https_serve`, read by the accept hook |
| jni | `jni_names` | table filled lazily on first use |
| jobs | `JB_TABLE`, `JB_IDS`, `JB_RECS`, `JB_NEXT` | in-memory backend; id counter |
| matchmaking | `mm_crc_table` | CRC table filled lazily |
| mongodb | `mg_salt_keys`, `mg_salt_vals` | SCRAM salt cache |
| nn_module | `NN_SEED`, `NN_NEXT_STREAM` | seed setting; stream counter |
| physics3d | `g_gravity_x/y/z` | gravity setting |
| privacy | `consent_registry` | consent map (a handle) |
| router | `RT_SERVED` | routers registered for serving |
| tensor | `tsp_cur_*` (5) | print options |
| vision | `vis_pattern` | BRIEF pattern filled lazily |

Making one of them usable from threads means its state becomes a
`Mutex<T>`, an `Atomic` or a `SyncCounter` (the guarded types the race
check accepts), or, for the lazily filled tables, a value computed where it
is used.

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

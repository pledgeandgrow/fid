# Memory model

What one thread may see of another's writes, how values cross threads, and
the one-word `str`. Fides uses the C++11 model, as C, Rust, Swift and Zig do
(proposal 0003). Ownership and the heap layouts are proposal 0004. That every
managed allocation is released when its owner, scope, task or region ends —
the no-structural-leaks contract — is proposal
[0009](../proposals/0009-no-structural-leaks.md).

## What the compiler checks against data races

A data race is two threads touching the same location, at least one writing,
with nothing ordering them. Safe Fides is meant to have none. `fid` checks:

- **Shared globals are lock-typed.** A mutable global that threads share is
  held in a lock type: `Mutex<T>` (stdlib `sync`: the value and its mutex in
  one object, reached only through `get`/`set`/`update`, which lock),
  `Atomic` (stdlib `atomic`) or `SyncCounter` (stdlib `sync`). The check reads
  the global's type, not the calls around the access: a function that runs
  on another thread and writes a plain mutable global is rejected ("Race
  error ... writes the global ... with no lock type holding it", E082), and
  so is one that *reads* a plain mutable global written anywhere, setup
  before the spawn included ("... reads the global ..., which is written").
  A lock taken around a plain global does not make it pass (the check cannot
  tell which global a lock guards). A lock-typed global gets its value in its
  declaration; assigning the global itself while threads use it is rejected.
  A program's own struct named `Atomic` or `Mutex` is no lock type.
- **`unsafe` is the escape.** The check cannot see a happens-before edge the
  program makes by other means (a table written in setup and only read by
  the workers looks like a race). Reads and writes of a mutable global inside
  `unsafe { }` or an `@unsafe` function are exempt; the `// SAFETY:` comment
  `fid lint` requires states the edge or the lock. The compiler's own
  parallel workers use exactly this for their published tables.
- **Values sent are `@send`** (`spawn`, `p_thread_spawn`, a channel):
  numbers, `bool`, `str`, enums, `@send` structs, structs whose fields are
  all `@send`, and `Vec`/`HashMap`/`Option`/`Result`/`Box`/`Future`/
  `Mutex`/`Channel` of such types. References and raw pointers are not
  (`test_spawn_send_fail.fd`, `test_race_ptr_fail.fd`).
- **Function values and closures:** an arbitrary function value is not
  `@send`, because its type does not say whether it captures anything. A
  closure literal, or a local bound directly to one, is the narrow exception:
  `spawn k()` is accepted only when every capture is `@send` and has no owner
  count that the two threads would share (`s10_1_spawn_closure_value_rejected.fd`,
  despite its historical name, and `s10_1_spawn_closure_nonsend.fd`). A
  function-typed local or global whose closure expression is not known is
  rejected. Stdlib `parallel`'s higher-order helpers (`par_map`, `par_reduce`,
  ...) therefore run on the calling thread.
- Shared memory between threads is `p_shared_alloc` blocks used through
  atomics, or data behind a mutex.

## How values cross threads

Spawn arguments, raw `p_thread_spawn` arguments, raw channel sends of `str`,
`Vec` and `HashMap`, and every value sent on a typed channel (`Chan<T>`,
stdlib/channel.fd) are isolated before the receiver can see them. Move or
copy is decided at compile time (lower.fd `Lowerer_su_*`): the value moves
with no copy when the sending statement owns it (a fresh temporary, or a
variable on its last use) and the function provably keeps no other owner of
it or of anything inside it (never aliased, stored, passed, captured,
referenced or returned; only fresh values stored into it). Anything else is
copied whole with `p_send_copy`, which shares no buffer and no owner count
with the original. A construct the analysis does not know counts as another
owner: it costs a copy, never sharing.

Structs, enums and tuples cross too: `spawn` heap-copies such an argument,
and a typed channel carries a heap copy that `recv` moves into the
receiver's value. A copy gets copies of its own of every `str`, `Vec` and
`HashMap` in it (`__send_dup_<i>`, generated per type; core's
`__p_elem_send`/`__p_mem_send` for struct elements of a Vec or a map). A
`Box` or an `Rc` inside is rejected (its copies share what it holds, and an
`Rc`'s count is not atomic). Raw channels and raw `p_thread_spawn` carry untyped words:
primitive words, synchronization handles and `str`/`Vec`/`HashMap` may be
sent; structs, enums, tuples, arrays, `Option`/`Result` and `Box` are
rejected (`Chan<T>` is the typed way).

The owner counts of counted `str` headers, of `Box` and of the
`Vec`/`HashMap` share boxes are **atomic** (the same operations as `Arc`,
with a compare-and-swap for the first share), so two threads that reach one
value through a route isolation does not close (a global in `unsafe`, shared memory, a raw-word
cast) cannot corrupt its ownership, and exactly the last owner frees. (The
C backend counts strings with plain adds until the program starts its first
thread.) `Rc` counts are not atomic by design. The type checker rejects `Rc`
and `Box` on every thread-crossing path, and `Arc` is the counted type meant
to be shared.
Exact counts do not order the *contents*: changing a value in one thread
while another reads it through such a route is still a data race on
contents, though not memory corruption. `unsafe` code that shares raw memory
is responsible for its own ordering.

### Module state in the standard library

The concurrency modules (`async`, `atomic`, `channel`, `sync`) hold no
mutable module state. The modules below do, with no lock; none starts an OS
thread itself (`http2_tls` and `http` run connections as green tasks on the
serving thread). A program that reaches this state from a spawned thread,
directly or through a function value the module stores (`jobs`' backends),
is rejected by the race check (`test_ev6_stdlib_state_thread_fail.fd`), so
these modules are used from the main thread.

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

Making one usable from threads means holding its state in `Mutex<T>`,
`Atomic` or `SyncCounter`, or, for a lazily filled table, computing the
value where it is used.

## Synchronization

Everything a thread wrote before a *release* is visible to a thread after
the matching *acquire*.

| Release | Matching acquire |
|---|---|
| Unlocking a mutex | Locking it next |
| Sending on a channel | Receiving that value |
| `spawn f(x)` | The start of `f` |
| The end of a task | `await` on it, or the end of its `spawn scope` |
| An atomic store with `Release`, `AcqRel` or `SeqCst` | An atomic load with `Acquire`, `AcqRel` or `SeqCst` that reads it |

## Atomics

`use atomic;` gives `Atomic` (one shared 64-bit word) and the orders:

- `Relaxed`: atomic, orders nothing else. For counters.
- `Release` (stores) / `Acquire` (loads): publication, as above.
- `AcqRel`: both, for read-modify-writes (`swap`, `compare_swap`,
  `fetch_add`).
- `SeqCst`: as `AcqRel`, and all `SeqCst` operations form one order every
  thread agrees on.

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

Every atomic operation runs as `SeqCst` on every backend: correct, and
stronger than asked for. Cheaper `Relaxed`/`Acquire`/`Release` sequences
would matter on AArch64 and RISC-V; they are not done.

| Backend | Load | Store | Read-modify-write |
|---|---|---|---|
| C (gcc, clang, zig) | C11 `atomic_load` (seq_cst) | `atomic_store` (seq_cst) | `atomic_fetch_add`, `atomic_compare_exchange_strong` |
| C (MSVC) | `InterlockedCompareExchange64` | `InterlockedExchange64` | `InterlockedExchangeAdd64`, `InterlockedCompareExchange64` |
| Native x86-64 | `mov` | `xchg` | `lock xadd`, `lock cmpxchg` |
| Native AArch64 | `ldar` | `stlr` + `dmb` | `ldaxr`/`stlxr` loop |
| Native RISC-V | `fence`; `ld`; `fence` | `fence`; `sd`; `fence` | `amoadd.d`, `lr.d`/`sc.d` loop |
| Interpreter | one thread at a time | | |

The native sequences are nat_ir.fd's `nat_atomic_*` primitives
(`ng_gen_primitives2`).

## Named allocators and observable accounting

`create_allocator(name)` returns an opaque allocator handle. Every creation
returns a distinct handle, including when two names are equal: the name is a
diagnostic label, not a key that merges allocators. The handle and its
accounting state live until process exit; there is no allocator-destroy
operation.

`allocator_alloc(&a, n)` allocates from exactly `a`. For a positive `n`, it
returns a nonzero block address or `0` when the size/accounting arithmetic
overflows or allocation fails. A negative `n` or an invalid handle returns
`0`. A zero-size request may return a nonzero block handle, but contributes
zero requested bytes and provides no usable payload byte. The raw block must
not be freed with general `p_free` or passed to a different allocator.

`allocator_bytes_used(&a)` is the sum of the **requested** sizes of blocks
currently live in `a`. It excludes allocator headers, alignment and allocator
state, and returns `0` for an invalid handle. `allocator_free(&a, p)` removes
that requested size only when `p` is a currently live block owned by `a`.
Null, unknown, foreign-owner and repeated frees have no accounting effect and
do not dereference the supplied address. Blocks and accounting still live at
process exit are reclaimed by the operating system.

These operations are observable: allocation and free are `Alloc + Write`,
and statistics are `Read`. Consequently an optimizer cannot merge, reorder or
delete them merely because their returned pointer or statistics value appears
unused. The current state tables are not internally synchronized; concurrent
use requires external synchronization and the ordinary data-race rules.

Focused contracts are executed by
`tests/tooling/om211_allocator_observability_unit.fd` (interpreter and
generated C before/after the C mid-end) and
`tests/tooling/om211_allocator_native.fd` (native runtime).

## The `str` ABI: one word

A `str` is one machine word: the address of its first byte. The two words in
front of it say what it is:

| Kind | `s - 16` | `s - 8` | Made by |
|------|----------|---------|---------|
| heap string | `P_STR_RC + count` | length | `p_str_alloc` (core), `p_str_alloc_c` (C), the native concat stub, `p_str_adopt` for runtime results |
| literal | `P_STR_STATIC` | length | the C string table, pe_ir and nat_ir `.rdata` |
| one-byte string | `P_STR_STATIC` | 1 | the C runtime's 256 static strings, `pert_char_to_str` |
| plain C string | anything | anything | a C function's result, before `p_str_adopt` |

`p_str_hdr_len` checks the header; `p_str_length` falls back to a NUL scan
for a plain C string. So `str_len` is O(1) (`test_str_length`), every byte up
to the length is part of the string, zero bytes included
(`test_str_zero_bytes`, `test_frontend_str_nul`), and a NUL follows the last
byte, so the address goes to a C function that wants `char*` unchanged.
Binary data reaches files and sockets: `p_file_write_bin(path, data, n)`
writes `n` bytes, and `p_file_write`/`p_file_append` write the full counted
length, on every backend (`test_file_write_bin`, `test_binary_io`).

A two-word `{ptr, len}` `str` is not planned: it would change the calling
convention and struct layouts on every backend at once, need a conversion at
every C call, break code that tests a runtime `str` for null with
`(s as i64) == 0`, and double the cost of every `str` argument and field,
for one gain, substrings without a copy, which `StrView` (stdlib/string.fd,
`{base, start, len}`) already gives. Should copying substrings become a
measured bottleneck where `StrView` cannot be used, the first step would be
a slice kind of header that points at its owner, under the same one-word ABI.

## Region arenas in batch

Lowering plans the exact-size allocations at the start of a region arena
(proposal 0005) so that they share the arena's first extent
(`compiler/region_batch.fd`, OM163). Only the reservation changes: every
block keeps its own header, ownership and release. Planning stops before
the first allocation of a size not known at compile time, the first
destructor and any other unknown call; from there on the arena grows as
before. A region with a source budget, an incomplete prefix, non-local
control flow before the boundary or no close is left unchanged. Check:
`tests/leaks/region_batch.fd`.

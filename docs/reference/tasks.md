# Tasks: structured spawning, cancellation, timeouts

How tasks start, wait, get cancelled and report a panic, on every backend
(C, pe_ir, the machine layer, the interpreter). The language rules are in
[reference.md](reference.md) §10; the library is stdlib/task.fd.

## No task left behind (`spawn`)

A task cannot outlive the function that started it unless the program says
so by name. `fid` accepts a `spawn f(x)` in three forms:

| Form | Accepted because |
|------|------------------|
| `val t = spawn f(x); ... await t` | the handle is read later in the function: awaited, joined, passed on, returned or stored |
| `spawn scope { spawn f(x); ... }` | the scope joins every task its body starts |
| `spawn detached f(x)` | the task is let go by name (value `void`, no handle) |

Anything else (`spawn work(1);`, or a handle never read again) is a
"Concurrency error ... never awaited, joined or detached" with a Fix line.
`detached` is a contextual word: `spawn detached(5)` still calls a function
named `detached`. A detached green task is freed when it finishes
(`p_co_detach`); a detached thread runs to its end, but the end of a
`spawn scope` joins every thread the program started, detached ones too.

The check (typechecker.fd `ca6_names`, `ca6_scope_depth`) does not follow a
handle assigned to an existing variable (`h = spawn f(x)`), counts a read of
a shadowing variable of the same name, and does not check a dropped future
of a direct `async fn` call. Tests: `test_spawn_detached.fd`,
`test_spawn_unjoined_fail.fd`, `test_spawn_unjoined_handle_fail.fd`,
`test_spawn_scope.fd`.

## Cancellation: a request, seen at the next checkpoint

Fides has no preemptive kill on any backend: a task stopped mid-way would
skip the drops of what it owns, and nothing unwinds. Cancelling
(`task_token_cancel(tok)`, a deadline from `task_token_with_timeout`, or
`task_scope_cancel`) is seen at the task's next checkpoint:
`task_sleep_cancellable` returns false, `task_recv_cancellable` returns
`None`, `task_wait_*_cancellable` and `task_join_cancellable` say so. The
task then returns along its normal path, so its drops and `defer` blocks
run. A task that never reaches a checkpoint runs to its end.

### The token slot

Every task has a token slot, and so does the code outside tasks on each
thread; a new task starts with an empty slot. `p_task_token()` reads it,
`p_task_set_token(t)` replaces it and returns the old one. A token is three
words, `[cancelled][deadline ms, 0 for none][the token held before]`, and
counts as cancelled when its flag is set, its deadline passed, or either
holds further down the chain (so an inner block stops at an outer deadline).

| Runtime | Slot of a task | Slot outside tasks |
|---|---|---|
| C (codegen_c.fd) | `__p_co.tok` | `__p_tok_outside` (thread-local) |
| pe_ir (pe_runtime/conc.fd) | task block word 30 | TLS slot `pert_tls_tok` |
| machine layer (linux_runtime/conc.fd) | task block word 28 | thread block word 10 |
| interpreter (interp.fd) | `ITask.token` | `g_itask_tok_outside` |

When the slot holds a token, the builtin waits wait in slices of at most
10 ms (never past the first deadline on the chain) and give up once it is
cancelled; with an empty slot a wait costs one load and one test:

| Wait | Result when the token stops it |
|---|---|
| `p_co_sleep(ms)` (`task_sleep`) | 1 (0: the whole time passed) |
| `await f` (`p_future_poll`) | 0; the awaited task goes on, unawaited |
| `p_chan_recv` | the pending value, as for a closed, empty channel |
| `p_chan_send` | false, as for a closed channel |
| `p_co_wait_fd` (`task_wait_read/_write`, `p_co_recv`, `p_co_accept`) | 0, not ready |

A cancelled `await` gives the zero word, meaningless for a string, struct or
Vec result: check `timeout`'s `else` (or the token) first. Thread joins
(`p_thread_join`, awaiting a `spawn` on an OS thread) still wait to the end.
Tests: `test_task_wait_cancel.fd` (every backend), `tests/cancel/send_full.fd`
(compiled backends), `tests/cancel/check.sh`.

## Timeout blocks: `timeout(ms) { } else { }`

```fid
use task;

fn fetch_all() -> i64 {
    timeout(500) {
        // every wait in here, and in what it calls, that respects
        // cancellation gives up 500 ms after the block started
        val ok: bool = task_sleep_cancellable(2000, task_current_token());
    } else {
        println("gave up");   // the deadline passed while the body ran
    }
    return 0;
}
```

- The block puts a token that cancels itself after `ms` milliseconds
  (monotonic clock) in the running task's slot for the body; the body
  always runs, and waits that respect cancellation return early.
- `else { }` (optional) runs after the body when the deadline passed or the
  token was cancelled while the body ran, also when no wait noticed.
- Leaving the body (end, `return`, `break`, `continue`, `?`) restores the
  previous token; blocks nest. A task started inside does not inherit the
  deadline. `ms` is an integer; `timeout` is a contextual word.
- Built as ordinary statements: the parser (`parse_timeout_stmt`) writes
  `if __timeout_block(ms) { body }` (with `else`, a check of
  `__timeout_expired()` after it); lowering (`Lowerer_lower_timeout`)
  allocates the token, installs it and frees it at the end.
- Limits: do not keep `task_current_token()` past the block (it is freed
  there); waits that ignore tokens (a blocking `sync_channel_recv`, a raw
  `p_co_sleep` with an empty slot) ignore the block; `abort;` in a txn and
  effect handlers' jumps out of the block do not restore the old token.

Tests: `test_timeout_block.fd`, `test_timeout_block_type_fail.fd`,
`test_timeout_name.fd`.

## The task chain of a panic

After a panic's trace, the runtime prints the tasks the panicking one was
running for:

```
Panic: b failed
...
task chain: b <- a <- main
```

Each step is the task awaiting the previous one, else the task in whose
turn it runs (an `async` call not yet suspended). The chain ends at the code
outside tasks (`main`, or `(thread)` off the main thread), or at
`(started by f)` when neither exists. `spawn` on a thread has no chain.
Printed by `__p_co_print_chain` (C), `pert_task_chain` (pe_ir) and
`pe_co_print_chain` (machine layer). Test: `test_task_chain_fail.fd`.

## Containment (CN74, proposal 0012)

On `fid run` and in native Windows executables (pe_ir) — the other compiled
backends land the same rule leg by leg — a panic is confined to the task or thread that raised it: it prints as
above, the task ends, the program goes on. `await` of the task panics in
the awaiting task with the same panic, so a failure is never silently
lost; a supervisor does not await but reads `task_panicked(t)` and
starts the work again. A panic in `main` still ends the program, and a
panic of the runtime itself (the deadlock detector, the scheduler) is
never confined.

## Tasks in `fid run`

The interpreter's tasks interleave as the compiled runtimes' do. A task runs
until it waits; the switches are the checkpoints of stdlib/task.fd:

| Call | Switches |
|---|---|
| `task_yield()` | always (in a task) |
| `task_sleep(ms)`, every `*_cancellable` wait | always; the time really passes |
| `await f`, joining a `spawn` | until the task has ended |
| `task_run()` | until every task has ended |
| a channel receive with nothing to receive | until a value comes, the channel closes, or no sender is left |
| `p_chan_try_recv`, `p_task_is_ready`, `p_task_poll_nonblocking` finding nothing | one turn for the others |
| `task_wait_read/_write` | one turn (the interpreter's sockets are simulated) |
| locking a mutex another task holds | until it is unlocked |

`task_go` queues the task (it starts at the next switch); an `async fn` call
and `spawn f(x)` enter it at once and run it until it first waits.

How (interp.fd "Interleaved tasks"): each interpreted task runs on a task of
the C runtime `fid` is built with, so its interpreter frames have a stack of
their own; one runs at a time, and the per-call-chain state (`InterpCtx`) is
swapped by `Interpreter_host_switch`. An interpreted call needs a lot of C
stack, so the interpreter asks the C runtime for deep task stacks through
`__p_co_stack` (address space only, committed as it grows). A runtime
without it gives the default task stack (calls kept within 640 KB:
`Panic: Task stack exhausted`; too little on Linux and macOS, where tasks
then run to their end when started). A natively built `fid` (pe_ir, machine
layer) and WebAssembly run tasks to their end when started, as does a run
under `--record`/replay. This is why the suite's reference must be a
C-built `fid`. At most 256 tasks have a stack at once; more `task_go` tasks
wait for one.

Test: `test_task_interleave.fd` (run, ccompile, emit).

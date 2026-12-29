# 0012: Task panic containment

- **Status:** proposed; the `fid run` and pe_ir legs are implemented (Dec 23:
  reference §8.2, `tests/bootstrap/test_task_panic_contained.fd`); the other
  compiled backends are not
- **Decision:** (pending — this is the CN74 semantic decision)

Roadmap entries: **CN74** (cons-roadmap.md), **EV10** (evolution-roadmap.md).

## Problem

Today a panic ends the program, wherever it happens (reference.md §8.2):
it is never caught and never confined to the task or thread that raised
it. A panic in one worker of a server kills every other worker, the
accept loop, and every in-flight request of every other client. For a
language that targets services this is the largest semantic hole: there
is no unit of failure smaller than the process, so no supervision
structure (EV10) can be built at all — a supervisor that dies with its
workers supervises nothing.

The constraints that shape the answer are already fixed:

- **Nothing unwinds, ever** (RT15, §8.2). No drops run at a panic. Any
  design that requires unwinding is out.
- **`await f` yields `T`**, not a `Result`. Wrapping it is a breaking
  type change for every program.
- Cancellation is already cooperative and checkpoint-based
  (`docs/reference/tasks.md`): tokens, cancellable waits, `timeout(ms)`
  blocks, `cancel scope;`. There is no preemptive kill, and a stopped
  task is never left mid-flight by outside force — only by its own
  checkpoints or, here, by its own panic.
- The task chain (`b <- a <- main`, CA9) already exists in every
  runtime's panic trace. It is exactly the path a panic should travel.

## Change

### The rule

**A panic is confined to the task or thread that raises it.** In detail:

1. **A panic in a spawned task or thread stops that task.** Its
   remaining code never runs (nothing unwinds, as today). The panic
   prints its message, trace and task chain to stderr and writes the
   crash report exactly as today — containment is not silence. The
   panic is recorded in the task's control block (a panicked flag and
   a copy of the message). The process continues.
2. **A panic on the main thread still ends the program**, status 1,
   exactly as today. So does a propagated panic that arrives at the
   main thread (see 3): once main is panicking, the program is over.
3. **`await` propagates.** `await f` (that is, `p_future_poll`) on a
   task that panicked does not yield a value: it panics in the awaiting
   task with the original message. Because the awaiting task is itself
   contained, the panic travels the task chain one hop at a time, and
   at every hop the same rule applies again. A program whose main
   awaits everything dies of a task panic exactly as it does today —
   the difference is when and how observably, not whether. Silence is
   impossible by accident: the only way not to receive a panic is to
   look at it first (see 4).
4. **The raw task API observes without propagating** — this is the
   supervisor's interface:
   - `task_panicked(t) -> bool` — true once the task ended by a panic.
   - `task_panic_message(t) -> str` — the panic's message (`""` when
     the task did not panic or is still running). **Deferred to the
     compiled-backend leg**: the builtin exists in the interpreter, but
     its static return type is the raw-word `i64` (it is not in the
     lowering's typed table), and the right ABI — a counted, owned
     string copy of a message the runtime keeps — is the same question
     the C leg answers for its own task records. Landing it twice in
     two shapes is worse than landing it once.
   - `task_result(t)` / `p_co_result` stay raw word reads: no
     propagation, and a panicked task's result word is meaningless
     (do not read it; check `task_panicked` first). `task_done` is
     true for a panicked task: it did end.
   - Observation does not consume. `task_panicked` is a read, not a
     pop: a later `await` of the same task still propagates. The panic
     belongs to every consumer of the task, and a probe by one part of
     the program must not silence it for another. The way not to
     receive a panic is to never await the task — which is exactly the
     supervisor's shape: it reads `task_panicked` and starts the work
     again instead of awaiting.
   - `task_run()` is a raw primitive too: it drains the scheduler and
     does not propagate. Programs built on the `task_*` layer alone are
     in supervisor territory by choice.
5. **`spawn scope { }` is a failure unit** (the Trio nursery rule). A
   panic in a task of the scope:
   - cancels the scope's other tasks at once — the same cooperative
     cancellation `cancel scope;` performs, so siblings stop at their
     checkpoints with their drops running, in order, as cancellation
     already works today;
   - is joined like every other task at the end of the scope;
   - then re-panics at the end of the scope body with the first
     panic's message. The scope does not swallow failures; it converts
     a group failure into one failure at a structured point. A
     supervisor that wants the group outcome without dying uses the
     raw API (4), not the syntactic scope.
6. **A detached task is contained like any other.** Its panic stops it,
   prints, and the program continues. This is a deliberate change from
   today (see "What it breaks"): a detached task is the fire-and-forget
   primitive, Erlang's unlinked process. Making it unobservable *and*
   fatal would be the worst combination.
7. **Panics of the runtime itself are not confined.** The deadlock
   detector ("Tasks are deadlocked"), a scheduler or allocator panic,
   a panic in the panic path itself: these end the program. They are
   process-level facts, not task failures.
8. **Bare metal is unchanged** (`@panic_handler` / COM1+halt): there
   are no tasks there to be confined to.

### A supervisor, written with what this proposal adds

```fides
use task;

// one worker of the pool; panics on bad input
fn work(n: i64) -> i64 {
    if n < 0 { panic("bad unit of work"); }
    return n * 2;
}

fn main() -> i64 {
    val t = task_go("work", -1);
    task_run();
    if task_panicked(t) {
        println("worker died: " + task_panic_message(t));
        // restart it, escalate, shed load — the program decides
        return 1;
    }
    println("result: " + task_result(t));
    return 0;
}
```

### Why propagation is the default and observation is explicit

Erlang contains crashes *and* makes crash reports a first-class
observability stream; Elixir's `Task.await` re-raises the crash in the
caller while `Task.yield` returns `{:exit, reason}` for the supervisor.
Trio's nursery cancels siblings and re-raises at the structured point.
This proposal is the composition of those three proven pieces, adapted
to a language with no unwinding and no catch:

- `await` ≈ Elixir's `Task.await` (re-raise),
- the `task_*` layer ≈ the monitor/`yield` API (observe),
- `spawn scope` ≈ Trio's nursery (cancel siblings, re-raise at the join).

What is deliberately not in it: CL-style restarts. A restart repairs an
*error* at the point it happened; a panic in Fides means corrupted or
unknown state in a heap nothing unwinds, and continuing the task is not
sound. EV10's note records this rejection.

## What it breaks

Behavioral changes for programs that compile today, none of them
type-level:

1. **A panic in a task nobody ever observes no longer ends the
   program.** Before: instant death. After: the task dies, the trace
   prints, the program continues. Programs that await their tasks in
   main (the shape CA6 already pushes toward) see no change in whether
   the program dies — only that the death is ordered (siblings are
   cancelled and joined first) and better reported.
2. **`spawn scope` programs see siblings cancelled and joined before
   the process dies of the propagated panic** — strictly more graceful,
   and the same net death for an unobserved scope.
3. **`task_go`/`task_run` programs that never inspect** now survive a
   worker's panic. The trace still prints. This is the crash-only
   service pattern changing meaning; the migration path is one line —
   inspect with `task_panicked` after `task_run` and exit nonzero, or
   keep the handles and `await` them.

Whether this needs an edition (docs/reference/releases.md): argued no.
The type system is untouched; no program that compiles today fails to
compile. The behavioral delta is confined to panics nobody observes,
and the direction is the one CN74 mandates. If the maintainers decide
the crash-only pattern must be opt-in preserved, the gate is an edition
2027 item and both behaviors are cheap to keep — the decision is
recorded here either way.

## Limits that stay (written into reference.md §8.2 with the rule)

- **A dead task's heap allocations leak.** Nothing unwinds, so nothing
  drops; the atomic owner counts (EV6) keep the leak from being a
  corruption. For a service this is a bounded-leak-per-restart cost;
  the structural answer is per-task arenas (proposal 0005, D2), which
  turn teardown into one free. Until then, restart intensity belongs
  to the operator: a task that panics often enough should end the
  program, and supervision (EV10) is where that policy will live.
- **A mutex held by a dead task stays locked.** Waiters block (or stop
  at their tokens, which is what cancellable waits are for). Rust-style
  poisoning is future work; it needs per-task lock tracking the
  runtimes do not have.
- A panic inside `timeout(ms) { }` is a panic like any other: the
  token is a cancellation device, not a containment one.

## Alternatives

- **Keep the abort rule** (CN74's second branch): rejected — it is what
  makes services impossible, and the machinery for better already
  exists (tokens, chains, structured scopes).
- **`await` yields a zero word or a sentinel**: rejected — meaningless
  for `str`/`Vec` results; the cancellation design notes already
  rejected it for the same reason.
- **`await` yields `Result<T, Panic>`**: rejected for v1 — a breaking
  type change to every program; may be revisited as an edition item
  independently of this proposal, which does not need it.
- **Panic propagation as a silent chain** (the awaiting task dies with
  no new trace): rejected — every hop prints, because a panic that
  crossed tasks silently is undebuggable. The chain itself (CA9) makes
  the path readable.
- **Containing only green tasks, not OS threads**: rejected — the
  semantic contract must not depend on which primitive spawned the
  work; the thread implementation is simpler, not harder (the OS
  reclaims the stack wholesale at thread exit).
- **Preemptive kill of siblings** instead of cooperative cancellation:
  rejected — no preemptive kill exists anywhere in the language, and a
  task killed at an arbitrary point leaves the same debris as the one
  that panicked.

## Implementation

One rule, four runtimes, interpreter first — it is the reference oracle
(`fid run`), and the suite's cross-backend comparisons mean a runtime
must not land the new behavior before its tests exist. Order:

1. **Interpreter** (`compiler/interp.fd`). The machinery is nearly
   present: a task runs its function through `Interpreter_run_eager`
   inside `Interpreter_itask_body` / `itask_run_here`, and a panic
   already travels the interpreter as a `RunResult::Panic` outcome. The
   change: catch the panic outcome at the task boundary, record flag +
   message in the `ITask`, mark the task done, let the host green task
   end normally. `Interpreter_itask_await` re-panics (as the awaiting
   task's own panic outcome) when the awaited task is recorded
   panicked. New builtins `p_task_panicked` / `p_task_panic_message` in
   `itask_builtin`. Spawn-scope cancellation: the scope's cancel token
   is set when one of its tasks is recorded panicked; the scope join
   re-panics with the first panic.
2. **C runtime** (`compiler/codegen_c.fd`). `__p_panic_do` is the single
   interception point. New behavior there, after printing exactly what
   it prints today:
   - on a green task (`__p_co_cur` set): copy the message into
     runtime-owned memory, set the task's `panicked`/`panic_msg` words,
     settle it as done (wake joiners as normal completion does), then
     leave the task the way its trampoline does at normal end — the
     scheduler never reschedules a done task, so the abandoned stack
     is never re-entered. Add the two words to `struct __p_co`.
   - on a spawned thread (thread-local marker set at thread start):
     record in the thread's slot, end the thread (`pthread_exit` /
     `ExitThread`): the OS reclaims the stack wholesale.
   - otherwise (main, or a runtime panic): `exit(1)` as today.
   The `P_LIB`/`fides_call` longjmp comes *after* the task/thread
   check: a panic inside a task started by embedded code must not jump
     to a possibly dead jmpbuf.
   Propagation lives in `__p_co_await` and `__p_ft_poll` — or once, in
   `p_future_poll` after the underlying poll — re-entering `p_panic`
   with the recorded message when the awaited computation panicked.
3. **pe_ir runtime** (`stdlib/pe_runtime/conc.fd`): the same logic in
   the Fides-written runtime — task block word for the panic state,
   `pert` panic path records and switches away, await re-panics.
4. **Machine-layer runtime** (`stdlib/linux_runtime/conc.fd`): same.
5. **Reference and tests.**
   - reference.md §8.2 rewritten to the rule above; §10 task/scope
     sections updated; `docs/reference/tasks.md` gains the supervisor
     pattern.
   - `tests/bootstrap/test_task_panic_fail.fd` is retired or repurposed
     — it pins the rule this proposal replaces.
   - New: panic in a task awaited from main (program dies, ordered);
     panic observed via `task_panicked` (program survives); panic in a
     spawn scope cancels siblings (a sibling's cancellation checkpoint
     observed before the scope's re-panic); panic in a detached task
     (program survives); propagation across two hops (chain in the
     output). Conformance entries per rule.
   - The suite runs every backend, so a runtime leg lands with its
     tests in the same change.

### What this session of the proposal's life delivered

(v1 of the design; implementation legs checked off in the roadmap
entries CN74/EV10 as they land — interpreter first, then the C
runtime, then the native runtimes.)

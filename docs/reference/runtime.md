# The runtime: limits, reports, sandbox, processes

What a running Fides program offers beyond the language: resource limits,
leak and memory reports, the run-time sandbox, child processes, Unix
sockets, library loading and type names. Tasks, cancellation and the task
chain of a panic are in [tasks.md](tasks.md).

## Resource limits (`FID_MEM_LIMIT`, `FID_CPU_LIMIT`)

Every backend reads two limits from the environment when the program starts:

| Variable | Value | Past the limit |
|----------|-------|----------------|
| `FID_MEM_LIMIT` | bytes, or with `K`, `M`, `G` (`64M`, `1.5G`) | `fid: memory limit of N bytes exceeded (FID_MEM_LIMIT): U bytes in use, A more asked for`, a stack trace, exit code 125 |
| `FID_CPU_LIMIT` | seconds of CPU time (`2`, `0.5`) | `fid: CPU time limit of S seconds exceeded (FID_CPU_LIMIT)`, exit code 124 (as `timeout`) |

Unset, empty or `0` means no limit. A value that is not a number stops the
program at start (exit code 2), so a typo does not run it unlimited. With
no limit set the allocator pays one test of a global per call.

- **Memory** counts the live bytes of the Fides heap: each block counts its
  size class while alive (a block over 1 MiB, what the system gave for it).
  Memory the C runtime takes with `malloc` itself (thread stacks, libc
  buffers) and blocks dropped in bulk by `p_arena_restore` are not counted.
- **CPU time** is user plus system time of the whole process. Linux and
  macOS (C path) use `RLIMIT_CPU`/`SIGXCPU` (whole seconds, rounded up);
  Windows has a watcher thread reading `GetProcessTimes` every 10 ms.

| Backend | Memory | CPU time | Code |
|---------|--------|----------|------|
| C (`ccompile`) | yes | yes; none on WASI | compiler/codegen_c.fd `emit_limits_runtime` |
| pe_ir (default Windows `emit`) | yes | yes (watcher thread) | stdlib/pe_runtime/conc.fd `pert_limits_boot`, `pert_lim_take`/`_give`, called from pe_ir_stubs.fd's entry and allocator |
| machine layer, Linux targets | yes | yes (`RLIMIT_CPU`) | stdlib/linux_runtime/sys.fd `pe_lim_init` |
| machine layer, `--nat` Windows | yes | yes (watcher thread, win.fd) | same |
| machine layer, macOS, WASI | yes | no | same |
| interpreter (`fid run`) | yes | yes | compiler/interp.fd, "Run-time resource limits" |

C-path build options: `-DP_LIM_MEM_DEFAULT=<bytes>` and
`-DP_LIM_CPU_DEFAULT_MS=<ms>` are the limits when the variable is unset;
`-DP_NO_ENV_LIMITS` ignores both variables. `fid` itself is built with
`-DP_NO_ENV_LIMITS` (scripts/bootstrap.sh, build-selfhost.sh), so the
variables limit the program it runs, not the compiler.

Under `fid run`: memory counts what a compiled program would count for the
same values (a call's allocas and the literals laid out before start are
not counted); a string the interpreter stores in memory stays counted for
the whole run, so a program that keeps storing new strings hits the limit
sooner than compiled. CPU time starts after compiling and is read every
4096 instructions. `fid run <file> --max-mem <bytes[K|M|G]> --cpu-limit
<seconds>` give the limits when the variable is unset (`--leaks` passes
them on to its C build). Separate from this is the interpreter's own
simulated memory (about 127 MB of program bytes; past it, `p_malloc: OOM`),
so a `FID_MEM_LIMIT` above that is never reached under `fid run`.

Checks: `tests/limits/check.sh` (C), `tests/limits/check-run.sh` (`fid
run`), `tests/limits/check-native.sh [FID] [TARGET]` (native).

## Reports of the C path

`fid run` with one of these flags builds through C; `fid ccompile` takes
them too. The code is in compiler/codegen_c.fd; `tests/memprof/check.sh`
checks each report.

**Leaks with the allocating line** (`--leaks`): at exit, the blocks never
freed, grouped by where they were allocated:

```
fid --leaks: 3 block(s), 120 bytes, never freed; by where they were allocated:
       120 bytes in      3 block(s): make_buf <- main, allocated at tests/memprof/leak_line.fd:8
```

The functions are the first Fides frames at the allocation. The line is the
input file's (each of its functions stores `"file.fd:LINE"` in the
thread-local `__p_mc_at`); a block allocated inside core gets the line of
the input file's call that led to it. On pe_ir (`fid emit ... --leaks`),
`FID_LEAK_ALLOC_COUNTS=1` also prints allocation and free counts per size
class: a hint only, since they include runtime-internal blocks; the block
list is the verdict.

**Memory profile** (`--mem`, `P_MEMPROF` in the C): every allocation of the
debug allocator, printed at exit:

```
fid --mem: 9 allocation(s), 1045 bytes; 6 freed (525 bytes); peak 612 bytes live
  by function:
         512 bytes in      2 allocation(s): keep
  by line:
         512 bytes in      2 allocation(s): tests/memprof/mem_profile.fd:23
```

Bytes are the sizes asked for; "by function" is the innermost Fides
function, "by line" the input file's line; each list shows the 20 largest
of up to 3072 places.

**Memory flame graphs**: with `--mem`, `FID_MEM_FOLDED=<file>` also writes
the bytes allocated under each whole stack as collapsed stacks (outermost
first, up to 32 frames, 3072 stacks, the rest as `(other stacks)`):

```bash
FID_MEM_FOLDED=mem.folded fid run app.fd --mem
flamegraph.pl --countname=bytes mem.folded > mem.svg   # or inferno, speedscope
```

Widths are bytes asked for, not bytes live at exit
(`__p_ms_note`/`__p_ms_write`; `tests/memprof/check_folded.sh`). The CPU
profile is `fid profile`.

## The run-time sandbox

`sandbox { body }` takes every capability away from the code in `body`:

1. **At compile time** (every backend), the type checker
   (`sandbox_depth`) rejects any call in the body that needs a capability
   (IO, files, network, processes, environment, C functions, loaded
   libraries, assembly) and any call through a function value it cannot
   follow (rule SR-15, [safety-rules.md](safety-rules.md)).
2. **At run time** (`fid run`), lowering (`Lowerer_lower_sandbox`) brackets
   the body with `p_sandbox_enter()`/`p_sandbox_exit()` on every way out
   (end, `return`, `?`, `break`/`continue`); the interpreter revokes every
   capability in between and stops a builtin that needs one:

   ```
   Sandbox error: 'p_file_exists' needs capability 'FS', which was revoked at run time
   ```

   This catches what the type checker cannot see, such as a function value
   held in a struct (`tests/tooling/sandbox_block_probe.fd`).

A program may not call `p_sandbox_enter`/`p_sandbox_exit` itself
(`test_sandbox_exit_direct_fail`). Under `fid run` only, `p_cap_revoke(cap)`
gives up `"IO"`, `"FS"`, `"Net"`, `"Spawn"`, `"Env"`, `"FFI"` or `"all"`
for the rest of the run (0, or -1 for an unknown name), and
`p_cap_revoked(cap)` tells whether it is revoked. In compiled programs
core's `p_sandbox_enter`/`p_sandbox_exit` do nothing: the compile-time check
is the one that holds.

Tests: `test_runtime_sandbox_block.fd` (every backend),
`tests/tooling/runtime-sandbox-block-check.sh`,
`tests/tooling/runtime-sandbox-check.sh`.

## Child processes with pipes (stdlib/process.fd)

`Command::spawn()` starts the program directly, without a shell: every
argument reaches it as one word, `%NAME%` is not expanded. It returns at
once with a `Child`:

```fid
use process;

var c: Command = Command::new("sort");
c.pipe_stdin();
c.pipe_stdout();
match c.spawn() {
    Option::Some(ch) => {
        var child: Child = ch;
        child.write("pear\napple\n");
        child.close_stdin();
        val text: str = child.read_all_stdout();   // "apple\npear\n"
        val code: i64 = child.wait();              // 0
        child.release();
    }
    Option::None => { }
}
```

- `pipe_stdin`/`pipe_stdout`/`pipe_stderr` choose the piped streams;
  `stderr_to_stdout()` merges stderr into stdout; `stdin(data)` writes data
  then closes the input; `env`, `env_remove` and `cwd` apply. A pipeline
  (`pipe(&next)`) runs through the shell with `output()`; `spawn` returns
  None for it.
- `Child`: `write`, `close_stdin`, `read_stdout`/`read_stderr` (next chunk,
  up to 64 KB, None at the end), `read_all_stdout`/`read_all_stderr`,
  `wait` (closes stdin first), `wait_timeout`, `kill`, `id`, `release`.
- Below it: `process_spawn_io(argv, env, dir, io)` with the `PROC_PIPE_*`
  bits, `process_write`, `process_read`, `process_read_all`,
  `process_close_stdin`, `process_wait`, `process_kill`, `process_release`,
  over the runtime functions `fid_proc_spawn_io`, `fid_proc_write`,
  `fid_proc_read`, `fid_proc_close_in`.
- Reading one pipe to its end while the child fills the other can block
  both: read them in turn, or merge them.

| Runtime | Pipes |
|---|---|
| C (`__p_child_spawn`) | `CreatePipe` on Windows; `pipe` + `dup2` + `execvp` on POSIX (SIGPIPE ignored during a write). None on WASI |
| pe_ir (pe_runtime/base.fd `pe_px_spawn`) | `CreatePipe`, `SetHandleInformation` |
| machine layer, Linux/macOS (linux_runtime/sys.fd `pe_px_spawn`) | an AF_UNIX socket pair per stream, placed at fd 0/1/2 with `fcntl(F_DUPFD)` |
| machine layer, `--nat` Windows (linux_runtime/win.fd) | `CreatePipe`, `SetHandleInformation` |
| `fid run` (interp.fd "Pipes") | no live pipes: the child starts at its first read, wait, kill or pid, with what was written as its input; its output is handed over once it ended |

Test: `tests/bootstrap/test_process_pipes.fd`.

## Unix-domain sockets (stdlib/unix_socket.fd)

`UnixListener::bind(path)`, `accept`, `close` (removes the path) and
`UnixStream::connect(path)`, `write_str`, `read_str`, `close`, over
`p_unix_listen(path)` and `p_unix_connect(path)` (-1 on failure) and the
TCP socket builtins. C: `AF_UNIX` (Windows 10 1803+ through ws2_32); pe_ir:
ws2_32 AF_UNIX; machine layer: Linux, macOS (darwin.fd translates the
address), `--nat` Windows; `fid run`: simulated inside the process (no file
at the path). Test: `tests/bootstrap/test_unix_socket.fd` (run it on a local
file system: a WSL `/mnt/c` folder may not hold socket files).

## Loading a library at run time

| Builtin | Gives |
|---------|-------|
| `p_dl_load(path: str) -> i64` | the OS handle (`LoadLibraryA`, `dlopen(RTLD_NOW)`), 0 when it cannot be loaded |
| `p_dl_find(lib: i64, name: str) -> i64` | the symbol's address (`GetProcAddress`, `dlsym`), 0 when missing |
| `p_dl_unload(lib: i64) -> i64` | 0 when released, -1 otherwise |
| `p_dl_call(f: i64, arg: i64) -> i64` | calls `f` as `int64_t (*)(int64_t)` |

The C runtime, pe_ir, the machine layer and the interpreter have them; a
typed `p_dl_find` result can be called as a function value (see
[positioning.md](positioning.md#fides-feature-status)). The C runtime has the loader only in
a program that calls these (old glibc needs `-ldl`); on WASI loading always
fails. `p_dl_open`/`p_dl_sym` are the old simulation (sequential handles,
fake addresses; `test_dlopen.fd`). Test: `tests/bootstrap/test_dl_find.fd`.

## Run-time type names

`type_name_of(x)` (also `p_type_name(x)`) is the name of x's type as a
`str` (`i64`, `Vec<f64>`, a struct's name), fixed after monomorphization,
so in a generic function it names that instance's type. Lowering
(`Lowerer_type_name_of`) turns it into a string constant; the argument is
not evaluated. Test: `tests/bootstrap/test_type_name_of.fd`.

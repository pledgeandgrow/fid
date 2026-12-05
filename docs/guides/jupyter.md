# Jupyter kernel

`tools/jupyter_kernel.fd` is a Jupyter kernel for Fides (aiml-roadmap
AI54). JupyterLab, the classic notebook, `jupyter console` and
`jupyter_client` talk to it as to any kernel: it speaks Jupyter's standard
transport, ZeroMQ, with no ZeroMQ library. The program implements ZMTP 3.0
(the ZeroMQ wire protocol) itself over the stdlib's TCP sockets.

## Install

```
fid ccompile tools/jupyter_kernel.fd -o fid-jupyter-kernel.exe
```

Put `fid-jupyter-kernel(.exe)` and `fid` on `PATH`, or write their full
paths into `editors/jupyter/kernel.json`:

```json
"argv": ["C:/path/fid-jupyter-kernel.exe", "-f", "{connection_file}",
         "--fid", "C:/path/fid.exe"]
```

Then register the kernel spec:

```
jupyter kernelspec install editors/jupyter --name fides --user
jupyter kernelspec list        # shows `fides`
```

The kernel has to be built: `fid run tools/jupyter_kernel.fd` exits at
once, since the interpreter has no sockets.

Command line: `fid-jupyter-kernel -f <connection file> [--fid <fid>]`. The
`fid` that runs the cells is `--fid`, else `$FID`, else `fid` on `PATH`.

## What a cell is

Each cell runs as `fid run` of a program the kernel builds:

1. the definitions of the earlier cells that compiled: `fn`, `struct`,
   `enum`, `impl`, `trait`, `const`, `type`, `use`, `extern` and
   `@annotated` items. A cell that defines a name again replaces the old
   definition (`fn area`, `struct Point`; for `impl`, `use` and `extern`
   the whole first line is the name);
2. the cell's own definitions;
3. `fn main() -> i64 { <the cell's other lines> return 0; }`.

When the last line of a cell is an expression (no `;`, not a statement),
its value is printed as the cell's result (`Out[n]`), as `fid repl` does.
A last `println(...)` or assignment without its `;` gets one.

```fides
fn square(x: i64) -> i64 { return x * x; }
```

```fides
val n: i64 = 6;
square(n) + n          // Out[2]: 42
```

Variables do not carry over from one cell to the next: each cell is its own
`main`. Definitions do carry over, so keep state in functions or recompute
it. The program file is written to the kernel's working directory (the
notebook's directory) so that a `use` of a module beside the notebook
resolves, and is removed when the cell ends.

## Output, errors, display

- stdout goes out as a `stream` message when the cell ends (not while it
  runs).
- A failing cell sends an `error`: `CompileError` when `fid` printed a
  diagnostic, `RuntimeError` for a panic or a non-zero exit,
  `KeyboardInterrupt` after an interrupt. The traceback is `fid`'s stderr
  with each `fid_jupyter_<pid>.fd:L` replaced by the cell and line it came
  from: `cell[3]:2:5` (or `cell[1]:4` for a definition kept from cell 1).
- Rich display (AI55): lines between `@@fid-display <mime>` and `@@fid-end`
  in stdout are sent as `display_data` of that MIME type, in order with the
  text around them:

  ```fides
  println("@@fid-display image/svg+xml");
  println(plot_svg);          // an SVG string, e.g. from stdlib/plot.fd
  println("@@fid-end");
  ```

  `image/png` takes base64 text. A result value that starts with `<svg` is
  also sent as `image/svg+xml`.

## Interrupt and shutdown

`kernel.json` sets `"interrupt_mode": "message"`: Jupyter's interrupt
button sends `interrupt_request` on the control channel, and the kernel
kills the running cell's `fid run` child (process_kill). The cell ends with
`KeyboardInterrupt`; what it had printed is still shown. The control and
heartbeat channels are served while a cell runs, and a second
`execute_request` waits on the shell channel until the first ends. A cell
cannot catch the interrupt: `cancel scope;` inside cells is not wired to it.

`shutdown_request` (restart or not) stops a running cell and ends the
kernel; Jupyter starts a new one for a restart, with an empty session.

## Protocol

- Connection file: `transport` must be `tcp`, `signature_scheme`
  `hmac-sha256` (or empty: no signing); `ip` 127.0.0.1 (the default) binds
  the loopback address only, any other value every address.
- ZMTP 3.0, NULL mechanism, the kernel as server: shell, control and stdin
  are `ROUTER`, iopub `PUB` (every message goes to every subscriber, topic
  `kernel.<session>.<msg_type>`), hb `REP` (echo).
- Messages (protocol 5.3): `<IDS|MSG>`, the HMAC-SHA256 of header,
  parent_header, metadata and content in hex, then those four. A message
  with a wrong signature is dropped.
- Answered: `kernel_info`, `execute`, `is_complete` (incomplete while a
  bracket is open), `complete`, `inspect` and `history` (empty answers),
  `comm_info`, `interrupt`, `shutdown`. stdin requests are never sent
  (`input()` is not supported).

## Check

`tests/tooling/jupyter-kernel-check.py` builds the kernel (or takes
`KERNEL=<exe>`), starts it on a connection file of its own and, with
`jupyter_client` when it is installed and with its own ZMTP client
otherwise, checks `kernel_info_reply`, the heartbeat and an
`execute_request` whose output is `42`, then shuts the kernel down:

```
FID=build/r11/fid.exe python tests/tooling/jupyter-kernel-check.py
```

## Limits

- Output arrives when the cell ends, not while it runs.
- No variables across cells, no completion or inspection, no stdin, no
  debugger.
- Each cell pays a whole `fid run` (type check of the session's
  definitions and the cell, then the interpreter).

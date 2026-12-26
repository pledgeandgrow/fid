# Embeddable playground (CN87)

Runnable Fides code in any page, like the Rust Playground's embeds. The
compiler is the **self-hosted `fid`** (`compiler/main.fd`) built directly for
WASI preview 1. Nothing is sent to a server. The page loads `fid.wasm` once,
runs each job in a fresh WASI instance in a module worker, and displays the
commit recorded in `compiler.json`. It does not load the frozen Rust `fidesc`
compiler.

| File | What it is |
|---|---|
| `embed.js` | Turns every `.fides-playground` element into an editor with Run, a mode menu, Reset, the fid commit, "Open in playground" and output |
| `embed.html` | One playground filling the page, for an `<iframe>`; its code comes from the address |
| `example.html` | A documentation page with three presets and an iframe |
| `../../scripts/playground-build.py` | Builds `fid.wasm`, packages the standard library and WASI shim, and writes the exact source/WASM hashes |
| `../../scripts/playground-embed-check.mjs` | Offline Node check of the same worker, presets, modes and artifact label |
| `../../scripts/playground-browser-check.mjs` | Headless-browser hello gate, with an optional full conformance comparison |

## Build the bundle

```bash
npm install --prefix build/playground-deps --no-save --no-package-lock \
  --ignore-scripts @bjorn3/browser_wasi_shim@0.4.2
python3 scripts/playground-build.py --fid release/fid-dev \
  --out build/playground \
  --shim build/playground-deps/node_modules/@bjorn3/browser_wasi_shim/dist
```

On Windows, use `--fid release/fid-dev.exe` and `python` if `python3` is not
on `PATH`. A normal deployment refuses uncommitted compiler, standard-library
or embedded-C-runtime inputs. `--allow-dirty` is for local evidence only and
marks the visible label `+dirty`. `--source-dir` accepts an already frozen
`compiler/` + `stdlib/` + `runtime/c/` snapshot so a local build does not change
inputs halfway through; its source hash describes that snapshot.

The output directory contains `fid.wasm`, `stdlib.json`, `compiler.json`,
`wasi-shim/`, the three source pages and `index.html` (the full playground).
The compiler and standard library are built from the same source snapshot.
`compiler.json` names the base commit, whether it was dirty, the source SHA-256
and the SHA-256 of the exact WASM bytes. The offline check verifies the last
of these rather than trusting the filename.

## Script

```html
<pre class="fides-playground" data-mode="run">
fn main() {
    println("Hello from an embedded playground");
}
</pre>
<script src="https://fid-lang.org/playground/embed.js"
        data-assets="https://fid-lang.org/playground/"></script>
```

The element's text is the preset (indentation its lines share is removed).
Attributes of the element: `data-mode` (`run`, `tokens`, `ast`, `ir`),
`data-modes="run,ir"` (the modes offered), `data-autorun`, `data-stdin`,
`data-rows`, `data-code-url` (load the preset from a file). Attributes of the
script: `data-assets` (the bundle directory; default the script's own
directory), `data-shim` (default `wasi-shim/index.js` in that bundle), and
`data-playground` (the target of "Open in playground"). Ctrl+Enter runs.

A run over 120 s ends the worker; the next run starts a new one. Each run sends
a `fides-result` event (`detail`: `stdout`, `stderr`, `exitCode`, or `error`)
from the element. `FidesEmbed.mount(element, code)` and
`FidesEmbed.mountAll()` mount elements added later. `FidesEmbed.compile(mode,
source, stdin, files, env)` is the driver used by the conformance gate;
`files` can supply virtual sibling modules.

## Iframe

```html
<iframe src="https://fid-lang.org/playground/embed.html#<share hash>"
        width="100%" height="360" style="border:0" title="Fides playground"></iframe>
```

The hash is the full playground's share-link form
(`btoa(encodeURIComponent(code))`), so a playground "Share" link becomes an
embed by putting `embed.html` in place of `playground`.
`?code=<URL-encoded code>` works too, and `?mode=`, `?modes=`, `?autorun`,
`?stdin=`, `?theme=light|dark`.

## Offline and browser gates

After building the bundle, neither check needs CDN or website access:

```bash
node scripts/playground-embed-check.mjs --assets build/playground
node scripts/playground-browser-check.mjs --assets build/playground \
  --fid release/fid-dev --report build/playground-browser.json
```

The first drives `embed.js`'s actual worker under Node: helpers, artifact
hash/commit metadata, all three example presets, a generic function outside the
frozen compiler's language, all three inspection modes and an unknown mode. The
Node host uses the 64 MiB worker stack of `scripts/wasm-run.mjs`. Each job runs
in a fresh IPC child which is reaped after its result arrives: graceful V8 WASM
cleanup can terminate with native status 127 even after `wasi.start()` returned
0. This isolates the offline semantic checks from that host cleanup defect; it
is not evidence that a persistent browser worker works. The second serves the
bundle only on loopback, starts Chrome/Chromium/Edge headless with the
equivalent V8 stack setting, runs hello through the page's own worker,
compares stdout and exit status with host `fid run`, checks the visible commit
label, and rejects non-local asset requests. `--timeout N` bounds each browser
evaluation and host run (180 s maximum and default). The JSON report and log
include timed stages through asset loading, WASM compilation, shim loading,
worker messages, WASI entry and linear-memory sizes; failures name the exact
last stage. `--main-thread` runs a bounded diagnostic comparison against the
same worker function, not the playground's normal execution mode. Both
deployment workflows run these checks before uploading Pages.

The full conformance comparison is explicit because it is much longer than the
hello deployment gate:

```bash
node scripts/playground-browser-check.mjs --assets build/playground \
  --fid release/fid-dev --conformance --report build/playground-conformance.json
```

It selects every `tests/conformance/**/*.fd` program except `_modules`, skips
only files whose `//@ backends:` excludes `run`, supplies `_modules` through
the virtual filesystem, applies `//@ env:` entries, and compares browser stdout
and exit status with `fid run`. `--limit N` is a partial smoke run and is
reported as such; it is not evidence that the full suite passed.

## Hosting

Serve the complete output directory together. A page on another origin that
uses the script form fetches `fid.wasm`, `stdlib.json`, `compiler.json` and the
WASI shim modules across origins, so they need
`Access-Control-Allow-Origin: *`; the iframe form needs nothing. The Pages
workflows build this directory at `_site/playground/` and deploy `index.html`
as `/playground/`.

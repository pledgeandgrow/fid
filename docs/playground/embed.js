/*
 * docs/playground/embed.js — an embeddable Fides playground (roadmap L10D).
 *
 * Put runnable Fides code in any page:
 *
 *   <pre class="fides-playground" data-mode="run">
 *   fn main() {
 *       println("Hello from an embedded playground");
 *   }
 *   </pre>
 *   <script src="https://fid-lang.org/playground/embed.js"
 *           data-assets="https://fid-lang.org/playground/"></script>
 *
 * Every element with class `fides-playground` (or a `data-fides-run`
 * attribute) becomes an editor with Run, a mode menu (run, tokens, ast, ir),
 * Reset, "Open in playground" and an output pane. The code in the element is
 * the preset (indentation common to its lines is removed);
 * `data-code-url` loads it from a file instead. Per element:
 *
 *   data-mode="run|tokens|ast|ir"             the first mode (default run)
 *   data-modes="run,ir"                     the modes offered
 *   data-autorun                            run once when shown
 *   data-stdin="text"                       standard input of the program
 *   data-rows="12"                          height of the editor
 *
 * On the script tag:
 *
 *   data-assets   where fid.wasm, stdlib.json and compiler.json are
 *                 (default: the directory the script was loaded from). A
 *                 page on another origin needs those files and wasi-shim/
 *                 served with CORS (Access-Control-Allow-Origin), or a copy.
 *   data-shim     the ES module of @bjorn3/browser_wasi_shim (default:
 *                 wasi-shim/index.js beside fid.wasm, version 0.4.2)
 *   data-playground  the full playground, for "Open in playground"
 *                 (default https://fid-lang.org/playground)
 *
 * Without a script tag of its own, an iframe works the same: embed.html,
 * next to this file, is a page that is one playground filling the frame,
 * its code in the address after `#` (the full playground's share-link form:
 * base64 of encodeURIComponent(code)) or in `?code=`:
 *
 *   <iframe src="https://fid-lang.org/playground/embed.html#Zm4lMjBtYWlu..."
 *           width="100%" height="360" style="border:0"></iframe>
 *
 * The compiler is the self-hosted fid's WASI build, compiled once per page
 * and run in a module worker (one per page, shared by every embed); a run
 * over 120 s ends the worker, which the next run restarts.
 * scripts/playground-embed-check.mjs runs this worker under Node.
 */
(function (root) {
  'use strict';

  var MODES = ['run', 'tokens', 'ast', 'ir'];
  var MODE_ARGS = {
    run: ['run', '/main.fd'],
    tokens: ['tokens', '/main.fd'],
    ast: ['ast', '/main.fd'],
    ir: ['ir', '/main.fd'],
  };
  var TIMEOUT_MS = 120000;
  var DEFAULT_PLAYGROUND = 'https://fid-lang.org/playground';

  // ── Pure helpers (tested by scripts/playground-embed-check.mjs) ─────

  /** The playground's share-link form: base64 of encodeURIComponent. */
  function encodeShare(code) {
    return btoa(encodeURIComponent(code));
  }

  function decodeShare(hash) {
    try {
      return decodeURIComponent(atob(hash.replace(/^#/, '')));
    } catch (e) {
      return null;
    }
  }

  /** Code from an element's text: no leading/trailing blank lines, and the
   * indentation every non-blank line shares removed. */
  function dedent(text) {
    var lines = String(text).replace(/\r\n?/g, '\n').split('\n');
    while (lines.length && lines[0].trim() === '') lines.shift();
    while (lines.length && lines[lines.length - 1].trim() === '') lines.pop();
    var cut = Infinity;
    lines.forEach(function (l) {
      if (l.trim() === '') return;
      var n = l.match(/^[ \t]*/)[0].length;
      if (n < cut) cut = n;
    });
    if (cut === Infinity) cut = 0;
    return lines.map(function (l) { return l.slice(cut); }).join('\n') + (lines.length ? '\n' : '');
  }

  function parseModes(attr) {
    if (!attr) return MODES.slice();
    var out = attr.split(',').map(function (m) { return m.trim(); })
      .filter(function (m) { return MODES.indexOf(m) >= 0; });
    return out.length ? out : MODES.slice();
  }

  // ── The worker (stringified into a Blob; under Node, called directly) ─
  //
  // init {type:'init', module|wasm, stdlib} -> {type:'ready'}
  // {mode, source, stdin} -> {type:'result', stdout, stderr, exitCode}
  // any failure -> {type:'error', message}
  function workerMain(self, shim, MODE_ARGS, trace) {
    var enc = new TextEncoder();
    var assets = null;
    function stage(name, detail) {
      if (trace) self.postMessage({ type: 'stage', stage: name, detail: detail || null });
    }
    stage('shim-loaded');

    // Build real nested shim.Directories: fid resolves imports below stdlib/
    // and the conformance driver can supply sibling modules as files.
    function put(root, path, file) {
      var parts = path.split('/').filter(function (p) { return p; });
      if (!parts.length || parts.some(function (p) { return p === '.' || p === '..'; })) {
        throw new Error('invalid playground file path ' + path);
      }
      var dir = root;
      for (var i = 0; i < parts.length - 1; i++) {
        var next = dir.get(parts[i]);
        if (!next) { next = new shim.Directory(new Map()); dir.set(parts[i], next); }
        if (!(next instanceof shim.Directory)) throw new Error('not a directory: ' + parts[i]);
        dir = next.contents;
      }
      dir.set(parts[parts.length - 1], file);
    }

    self.onmessage = async function (event) {
      try {
        var data = event.data;
        if (data && data.type === 'init') {
          stage('init-received', { hasModule: !!data.module, wasmBytes: data.wasm ? data.wasm.byteLength : 0 });
          if (!assets) {
            assets = (async function () {
              var module = data.module || (data.wasm ? await WebAssembly.compile(data.wasm) : null);
              if (!module) throw new Error('init carried neither a module nor wasm bytes');
              stage('module-ready');
              var stdlib = new Map(Object.entries(data.stdlib || {}).map(function (e) {
                return [e[0], new shim.File(enc.encode(e[1]))];
              }));
              stage('stdlib-ready', { modules: stdlib.size });
              return { module: module, stdlib: stdlib };
            })();
          }
          await assets;
          self.postMessage({ type: 'ready' });
          return;
        }
        if (!assets) throw new Error('worker received work before init');
        var a = await assets;
        var args = MODE_ARGS[data.mode];
        if (!args) throw new Error('unknown mode ' + data.mode);
        stage('run-received', { mode: data.mode });
        var root = new Map();
        a.stdlib.forEach(function (file, name) { put(root, 'stdlib/' + name, file); });
        Object.entries(data.files || {}).forEach(function (e) {
          put(root, e[0], new shim.File(enc.encode(e[1])));
        });
        put(root, 'main.fd', new shim.File(enc.encode(data.source)));
        var stdout = '', stderr = '';
        var od = new TextDecoder(), ed = new TextDecoder();
        var fds = [
          new shim.OpenFile(new shim.File(enc.encode(data.stdin || ''))),
          new shim.ConsoleStdout(function (b) { stdout += od.decode(b, { stream: true }); }),
          new shim.ConsoleStdout(function (b) { stderr += ed.decode(b, { stream: true }); }),
          new shim.PreopenDirectory('/', root),
        ];
        var env = ['FID_HOME=/', 'FIDES_NO_CACHE=1'];
        Object.entries(data.env || {}).forEach(function (e) { env.push(e[0] + '=' + e[1]); });
        var wasi = new shim.WASI(['fid'].concat(args), env, fds, { debug: false });
        stage('wasi-created');
        var wasiImports = wasi.wasiImport;
        if (trace) {
          ['poll_oneoff', 'random_get', 'proc_exit'].forEach(function (name) {
            var original = wasiImports[name];
            wasiImports[name] = function () {
              stage('wasi-' + name + '-begin', { args: Array.prototype.slice.call(arguments) });
              var result = original.apply(this, arguments);
              stage('wasi-' + name + '-end', { result: result });
              return result;
            };
          });
        }
        stage('instantiate-begin');
        var instance = await WebAssembly.instantiate(a.module, { wasi_snapshot_preview1: wasiImports });
        stage('instantiate-done', { memoryBytes: instance.exports.memory.buffer.byteLength });
        stage('start-begin');
        var exitCode = wasi.start(instance);
        stage('start-end', { exitCode: exitCode, memoryBytes: instance.exports.memory.buffer.byteLength });
        stdout += od.decode();
        stderr += ed.decode();
        self.postMessage({ type: 'result', stdout: stdout, stderr: stderr, exitCode: exitCode });
      } catch (error) {
        stage('worker-error', { message: error && error.message ? error.message : String(error) });
        self.postMessage({ type: 'error', message: error && error.message ? error.message : String(error) });
      }
    };
  }

  var api = {
    MODES: MODES,
    MODE_ARGS: MODE_ARGS,
    encodeShare: encodeShare,
    decodeShare: decodeShare,
    dedent: dedent,
    parseModes: parseModes,
    workerMain: workerMain,
  };

  if (typeof module === 'object' && module.exports) {
    module.exports = api;
  }
  if (typeof document === 'undefined') return;

  // ── Browser side ───────────────────────────────────────────────────

  var script = document.currentScript;
  var scriptBase = script && script.src ? script.src.replace(/[^/]*$/, '') : './';
  var config = {
    assets: (script && script.getAttribute('data-assets')) || scriptBase,
    shim: script && script.getAttribute('data-shim'),
    playground: (script && script.getAttribute('data-playground')) || DEFAULT_PLAYGROUND,
  };
  if (!/\/$/.test(config.assets)) config.assets += '/';
  config.assets = new URL(config.assets, script && script.src ? script.src : document.baseURI).href;
  if (!config.shim) config.shim = config.assets + 'wasi-shim/index.js';
  else config.shim = new URL(config.shim, config.assets).href;

  var trace = [];
  function mark(stage, detail) {
    var entry = { stage: stage, ms: Math.round(performance.now()), detail: detail || null };
    trace.push(entry);
    if (trace.length > 300) trace.shift();
    if (typeof root.__fidesStage === 'function') {
      try { root.__fidesStage(JSON.stringify(entry)); } catch (e) { /* telemetry must not break the page */ }
    }
  }

  var metadataPromise = null;
  function loadMetadata() {
    if (!metadataPromise) {
      mark('metadata-fetch-begin');
      metadataPromise = fetch(config.assets + 'compiler.json').then(function (r) {
        if (!r.ok) throw new Error('compiler.json: HTTP ' + r.status);
        mark('metadata-fetch-done');
        return r.json();
      });
    }
    return metadataPromise;
  }

  var assetsPromise = null;
  function loadAssets() {
    if (!assetsPromise) {
      mark('assets-load-begin');
      assetsPromise = Promise.all([
        fetch(config.assets + 'fid.wasm').then(function (r) {
          if (!r.ok) throw new Error('fid.wasm: HTTP ' + r.status);
          mark('wasm-fetch-done', { contentLength: r.headers.get('Content-Length') });
          mark('wasm-compile-begin', { streaming: !!WebAssembly.compileStreaming });
          return WebAssembly.compileStreaming
            ? WebAssembly.compileStreaming(r).then(function (m) {
                mark('wasm-compile-done');
                return m;
              }).catch(function (e) {
                mark('wasm-compile-streaming-fallback', { message: e.message });
                return fetch(config.assets + 'fid.wasm').then(function (r2) { return r2.arrayBuffer(); })
                  .then(function (b) { return WebAssembly.compile(b); });
              })
            : r.arrayBuffer().then(function (b) { return WebAssembly.compile(b); });
        }),
        fetch(config.assets + 'stdlib.json').then(function (r) {
          if (!r.ok) throw new Error('stdlib.json: HTTP ' + r.status);
          mark('stdlib-fetch-done');
          return r.json();
        }),
        loadMetadata(),
      ]).then(function (v) {
        mark('assets-load-done', { stdlibModules: Object.keys(v[1]).length });
        return { module: v[0], stdlib: v[1], compiler: v[2] };
      });
      assetsPromise.catch(function () { assetsPromise = null; });
    }
    return assetsPromise;
  }

  // One worker for the page, restarted after a timeout or a crash.
  var worker = null, workerReady = null, queue = Promise.resolve();
  function startWorker() {
    mark('worker-create');
    var src = 'import * as shim from ' + JSON.stringify(config.shim) + ';\n(' +
      workerMain.toString() + ')(self, shim, ' + JSON.stringify(MODE_ARGS) + ', true);\n';
    var url = URL.createObjectURL(new Blob([src], { type: 'text/javascript' }));
    var w = new Worker(url, { type: 'module' });
    worker = w;
    var readyResolve, readyReject;
    var ready = new Promise(function (resolve, reject) { readyResolve = resolve; readyReject = reject; });
    ready.catch(function () {});
    w.onmessage = function (e) {
      if (e.data.type === 'stage') mark('worker:' + e.data.stage, e.data.detail);
      else if (e.data.type === 'ready') { mark('worker-ready-message'); readyResolve(w); }
      else if (e.data.type === 'error') readyReject(new Error(e.data.message));
    };
    w.onerror = function (e) {
      mark('worker-start-error', { message: e.message });
      readyReject(new Error(e.message || 'the compiler worker failed to start'));
    };
    workerReady = loadAssets().then(function (a) {
      mark('worker-init-post');
      w.postMessage({ type: 'init', module: a.module, stdlib: a.stdlib });
      return ready;
    });
    workerReady.catch(function () { stopWorker(); });
    return workerReady;
  }
  function stopWorker() {
    if (worker) worker.terminate();
    worker = null;
    workerReady = null;
  }

  /** Run one job; jobs from every embed on the page go one at a time. */
  function compile(mode, source, stdin, files, env) {
    var job = queue.then(function () {
      mark('compile-begin', { mode: mode });
      return new Promise(function (resolve, reject) {
        var settled = false;
        var timer = setTimeout(function () {
          settled = true;
          mark('compile-timeout');
          stopWorker();
          reject(new Error('Execution timed out (' + TIMEOUT_MS / 1000 + ' s). Compiler restarted.'));
        }, TIMEOUT_MS);
        function fail(error) {
          if (settled) return;
          settled = true;
          clearTimeout(timer);
          mark('compile-error', { message: error.message });
          reject(error);
        }
        (workerReady || startWorker()).then(function (w) {
          if (settled) return;
          mark('worker-ready');
          w.onmessage = function (e) {
            if (e.data.type === 'stage') { mark('worker:' + e.data.stage, e.data.detail); return; }
            if (e.data.type === 'result') {
              settled = true;
              clearTimeout(timer);
              mark('result-received', { exitCode: e.data.exitCode });
              resolve(e.data);
            } else if (e.data.type === 'error') {
              stopWorker();
              fail(new Error(e.data.message));
            }
          };
          w.onerror = function (e) {
            stopWorker();
            fail(new Error(e.message || 'the compiler worker failed'));
          };
          mark('job-post', { mode: mode });
          w.postMessage({ mode: mode, source: source, stdin: stdin || '', files: files || {}, env: env || {} });
        }, fail);
      });
    });
    queue = job.catch(function () {});
    return job;
  }

  var STYLE = [
    '.fpe{font:14px/1.45 system-ui,sans-serif;border:1px solid var(--fpe-border,#d0d4dc);border-radius:8px;overflow:hidden;margin:1em 0;background:var(--fpe-bg,#fff);color:var(--fpe-fg,#1d2330)}',
    '.fpe-bar{display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:6px 8px;background:var(--fpe-bar,#f2f4f8);border-bottom:1px solid var(--fpe-border,#d0d4dc)}',
    '.fpe-bar button,.fpe-bar select{font:inherit;padding:3px 10px;border:1px solid var(--fpe-border,#c3c8d2);border-radius:5px;background:var(--fpe-bg,#fff);color:inherit;cursor:pointer}',
    '.fpe-bar .fpe-run{background:#2f6fde;border-color:#2f6fde;color:#fff}',
    '.fpe-bar .fpe-run:disabled{opacity:.6;cursor:wait}',
    '.fpe-bar a{margin-left:auto;color:#2f6fde;text-decoration:none;font-size:13px}',
    '.fpe-bar a.fpe-compiler{margin-left:0}',
    '.fpe-code{display:block;width:100%;box-sizing:border-box;border:0;padding:10px 12px;font:13px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace;resize:vertical;tab-size:4;background:transparent;color:inherit;outline:none}',
    '.fpe-out{margin:0;padding:8px 12px;max-height:22em;overflow:auto;font:12.5px/1.45 ui-monospace,SFMono-Regular,Consolas,monospace;white-space:pre-wrap;word-break:break-word;border-top:1px solid var(--fpe-border,#d0d4dc);background:var(--fpe-out,#f8f9fb)}',
    '.fpe-out:empty{display:none}',
    '.fpe-err{color:#b3261e}',
    '.fpe-meta{color:#6b7280;font-size:12px}',
    '@media (prefers-color-scheme:dark){.fpe{--fpe-bg:#171a21;--fpe-fg:#e6e8ee;--fpe-bar:#20242d;--fpe-border:#343a46;--fpe-out:#12151b}.fpe-err{color:#ff8a80}}',
  ].join('\n');

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function mount(host, preset) {
    if (host.__fidesEmbed) return host.__fidesEmbed;
    var modes = parseModes(host.getAttribute('data-modes'));
    var first = host.getAttribute('data-mode');
    if (modes.indexOf(first) < 0) first = modes[0];
    var stdin = host.getAttribute('data-stdin') || '';
    var rows = parseInt(host.getAttribute('data-rows') || '0', 10);

    var box = el('div', 'fpe');
    var bar = el('div', 'fpe-bar');
    var runBtn = el('button', 'fpe-run', 'Run');
    runBtn.type = 'button';
    var modeSel = el('select');
    modeSel.setAttribute('aria-label', 'What to show');
    modes.forEach(function (m) {
      var o = el('option', null, m === 'run' ? 'Run' : m === 'ir' ? 'SSA IR' : m === 'ast' ? 'AST' : m.charAt(0).toUpperCase() + m.slice(1));
      o.value = m;
      modeSel.appendChild(o);
    });
    modeSel.value = first;
    if (modes.length < 2) modeSel.style.display = 'none';
    var resetBtn = el('button', null, 'Reset');
    resetBtn.type = 'button';
    var meta = el('span', 'fpe-meta');
    var compilerTag = el('a', 'fpe-compiler fpe-meta', 'fid');
    compilerTag.target = '_blank';
    compilerTag.rel = 'noopener';
    loadMetadata().then(function (m) {
      var label = m.commit.slice(0, 12) + (m.dirty ? '+dirty' : '');
      compilerTag.textContent = 'fid ' + label;
      compilerTag.href = 'https://github.com/pledgeandgrow/fid/commit/' + m.commit;
      compilerTag.title = 'Self-hosted fid · source ' + m.sourceSha256 + ' · WASM ' + m.wasmSha256;
    }, function (e) {
      compilerTag.textContent = 'fid metadata unavailable';
      compilerTag.title = e.message;
    });
    var open = el('a', null, 'Open in playground ↗');
    open.target = '_blank';
    open.rel = 'noopener';
    var code = el('textarea', 'fpe-code');
    code.spellcheck = false;
    code.setAttribute('aria-label', 'Fides code');
    code.value = preset;
    code.rows = rows > 0 ? rows : Math.min(24, Math.max(4, preset.split('\n').length));
    var out = el('pre', 'fpe-out');
    out.setAttribute('aria-live', 'polite');

    function syncLink() { open.href = config.playground + '#' + encodeShare(code.value); }
    syncLink();
    code.addEventListener('input', syncLink);
    code.addEventListener('keydown', function (e) {
      if (e.key === 'Tab' && !e.shiftKey && !e.ctrlKey && !e.metaKey) {
        e.preventDefault();
        var s = code.selectionStart, t = code.selectionEnd;
        code.value = code.value.slice(0, s) + '    ' + code.value.slice(t);
        code.selectionStart = code.selectionEnd = s + 4;
        syncLink();
      } else if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
        e.preventDefault();
        run();
      }
    });

    function show(text, isErr) {
      out.textContent = '';
      var span = el('span', isErr ? 'fpe-err' : null, text);
      out.appendChild(span);
    }

    function run() {
      runBtn.disabled = true;
      meta.textContent = assetsPromise ? 'running fid…' : 'loading self-hosted fid…';
      var t0 = performance.now();
      return compile(modeSel.value, code.value, stdin).then(function (r) {
        out.textContent = '';
        if (r.stdout) out.appendChild(el('span', null, r.stdout));
        // The pane shows diagnostics without ANSI colour escapes.
        if (r.stderr) out.appendChild(el('span', 'fpe-err', r.stderr.replace(/\x1b\[[0-9;]*m/g, '')));
        if (!r.stdout && !r.stderr) out.appendChild(el('span', 'fpe-meta', '(no output)'));
        meta.textContent = 'exit ' + r.exitCode + ' · ' + Math.round(performance.now() - t0) + ' ms';
        host.dispatchEvent(new CustomEvent('fides-result', { detail: r, bubbles: true }));
        return r;
      }, function (err) {
        show(err.message, true);
        meta.textContent = '';
        host.dispatchEvent(new CustomEvent('fides-result', { detail: { error: err.message }, bubbles: true }));
      }).then(function (r) { runBtn.disabled = false; return r; });
    }

    runBtn.addEventListener('click', run);
    resetBtn.addEventListener('click', function () { code.value = preset; syncLink(); out.textContent = ''; meta.textContent = ''; });
    bar.appendChild(runBtn);
    bar.appendChild(modeSel);
    bar.appendChild(resetBtn);
    bar.appendChild(compilerTag);
    bar.appendChild(meta);
    bar.appendChild(open);
    box.appendChild(bar);
    box.appendChild(code);
    box.appendChild(out);
    host.textContent = '';
    host.appendChild(box);
    host.classList.add('fides-playground-ready');
    var handle = { run: run, element: box, getCode: function () { return code.value; }, setCode: function (s) { code.value = s; syncLink(); } };
    host.__fidesEmbed = handle;
    if (host.hasAttribute('data-autorun')) run();
    return handle;
  }

  /** Turn every not-yet-mounted embed under `scope` into a playground. */
  function mountAll(scope) {
    scope = scope || document;
    var hosts = scope.querySelectorAll('.fides-playground:not(.fides-playground-ready),[data-fides-run]:not(.fides-playground-ready)');
    return Promise.all(Array.prototype.map.call(hosts, function (host) {
      var url = host.getAttribute('data-code-url');
      var src = url
        ? fetch(url).then(function (r) { return r.text(); })
        : Promise.resolve(host.textContent);
      return src.then(function (text) { return mount(host, dedent(text)); });
    }));
  }

  if (!document.getElementById('fpe-style')) {
    var st = el('style');
    st.id = 'fpe-style';
    st.textContent = STYLE;
    document.head.appendChild(st);
  }
  api.mount = function (host, code) { return mount(host, dedent(code == null ? host.textContent : code)); };
  api.mountAll = mountAll;
  api.config = config;
  api.compile = compile;
  // Diagnostic counterpart for browsers whose dedicated-worker stack cannot
  // host fid's recursive WASM paths. The normal UI remains worker-based.
  var mainShimPromise = null;
  api.compileMain = function (mode, source, stdin, files, env) {
    if (!mainShimPromise) mainShimPromise = import(config.shim);
    return Promise.all([loadAssets(), mainShimPromise]).then(function (v) {
      return new Promise(function (resolve, reject) {
        var host = { onmessage: null, postMessage: null };
        host.postMessage = function (m) {
          if (m.type === 'stage') { mark('main:' + m.stage, m.detail); return; }
          if (m.type === 'ready') {
            mark('main-ready');
            host.onmessage({ data: { mode: mode, source: source, stdin: stdin || '', files: files || {}, env: env || {} } });
          } else if (m.type === 'result') resolve(m);
          else if (m.type === 'error') reject(new Error(m.message));
        };
        workerMain(host, v[1], MODE_ARGS, true);
        mark('main-init-post');
        host.onmessage({ data: { type: 'init', module: v[0].module, stdlib: v[0].stdlib } });
      });
    });
  };
  api.getTrace = function () { return trace.slice(); };
  root.FidesEmbed = api;
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { mountAll(); });
  else mountAll();
})(typeof globalThis !== 'undefined' ? globalThis : this);

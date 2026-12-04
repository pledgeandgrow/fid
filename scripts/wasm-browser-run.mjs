// wasm-browser-run.mjs — run a Fides program built for WebAssembly in a
// headless browser (target-roadmap XT41: the third runtime of the wasm lane,
// beside Node's WASI, scripts/wasm-run.mjs, and wasmtime).
//
//   node scripts/wasm-browser-run.mjs prog.wasm [args...]
//
// Starts Chrome/Chromium (or Edge) headless, talks to it over the DevTools
// protocol with Node's own WebSocket and fetch (no npm package), and runs
// the module in a page through the small WASI preview 1 host below. The
// program's stdout and stderr come back as bytes and are written to this
// process's, its exit status is this process's: the same contract as
// scripts/wasm-run.mjs, so scripts/wasm-test.sh compares it the same way
// (WASM_RUNTIME=browser).
//
// What the page's host gives: fds 0-2 (stdin is this process's stdin, read
// whole before the run), arguments, environment (this process's), clocks,
// random_get, sched_yield, poll_oneoff for clock subscriptions (a sleep),
// proc_exit. A browser has no file system and no preopened directories:
// fd_prestat_get answers EBADF (none), and the first call that needs a file
// or directory ends the program with
//   Panic: not available in the browser: <call>
// on stderr and exit status 1, which scripts/wasm-test.sh lists as SKIP.
// A trap is reported as scripts/wasm-run.mjs reports it ("Panic: ...", the
// program's WASM frames as a stack trace).
//
// Environment:
//   CHROME=<path>          the browser (default: the first of google-chrome,
//                          chromium, chromium-browser, chrome, msedge on
//                          PATH, then the usual Windows/macOS locations)
//   FID_BROWSER_TIMEOUT=s  seconds before the run is abandoned (default 60)
import { readFile, mkdtemp, rm } from 'node:fs/promises';
import { existsSync, readFileSync } from 'node:fs';
import { spawn } from 'node:child_process';
import { tmpdir } from 'node:os';
import path from 'node:path';
import process from 'node:process';

const [file, ...args] = process.argv.slice(2);
if (!file) {
  console.error('usage: node scripts/wasm-browser-run.mjs <prog.wasm> [args...]');
  process.exit(2);
}

function findBrowser() {
  if (process.env.CHROME) return process.env.CHROME;
  const names = ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'chrome', 'msedge'];
  const dirs = (process.env.PATH || '').split(path.delimiter);
  const exts = process.platform === 'win32' ? ['.exe', ''] : [''];
  for (const n of names) {
    for (const d of dirs) {
      for (const e of exts) {
        const p = path.join(d, n + e);
        if (d && existsSync(p)) return p;
      }
    }
  }
  const fixed = [
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
  ];
  for (const p of fixed) if (existsSync(p)) return p;
  return null;
}

const browser = findBrowser();
if (!browser) {
  process.stderr.write('wasm-browser-run: no Chrome/Chromium/Edge found (set CHROME)\n');
  process.exit(2);
}

// stdin: whatever this process was given (scripts/wasm-test.sh: /dev/null)
let stdin = Buffer.alloc(0);
try { stdin = readFileSync(0); } catch { /* no stdin */ }

const wasm = await readFile(file);
const profile = await mkdtemp(path.join(tmpdir(), 'fid-wasm-browser-'));
const flags = [
  '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
  '--disable-extensions', '--disable-background-networking', '--disable-sync',
  '--mute-audio', `--user-data-dir=${profile}`, '--remote-debugging-port=0',
  // the program's recursion: V8's limit for the page's thread (a Node
  // worker gets 64 MB in scripts/wasm-run.mjs; the browser's main thread
  // stack is the OS default, so only part of that is safe)
  '--js-flags=--stack-size=3800',
];
// a CI runner's kernel often refuses the user namespaces the sandbox uses;
// the program run is our own test, not web content
if (process.platform === 'linux') flags.push('--no-sandbox');
flags.push('about:blank');
const chrome = spawn(browser, flags, { stdio: ['ignore', 'ignore', 'pipe'] });
let chromeErr = '';
chrome.stderr.on('data', (d) => { chromeErr += d; });

let finished = false;
async function cleanup() {
  if (!chrome.killed) chrome.kill('SIGKILL');
  await new Promise((r) => { if (chrome.exitCode !== null) r(); else { chrome.once('exit', r); setTimeout(r, 3000); } });
  for (let i = 0; i < 10; i++) {
    try { await rm(profile, { recursive: true, force: true }); break; } catch { await new Promise((r) => setTimeout(r, 200)); }
  }
}
const limit = Number(process.env.FID_BROWSER_TIMEOUT || 60) * 1000;
const timer = setTimeout(async () => {
  if (finished) return;
  process.stderr.write(`wasm-browser-run: no result after ${limit / 1000} s\n`);
  await cleanup();
  process.exit(124);
}, limit);

async function devtoolsPort() {
  const f = path.join(profile, 'DevToolsActivePort');
  for (let i = 0; i < 300; i++) {
    if (existsSync(f)) {
      const lines = readFileSync(f, 'utf8').split(/\r?\n/);
      if (lines[0]) return Number(lines[0]);
    }
    if (chrome.exitCode !== null) break;
    await new Promise((r) => setTimeout(r, 50));
  }
  throw new Error('the browser did not start: ' + chromeErr.slice(0, 400));
}

// The page side: a WASI preview 1 host, run with the module's bytes
// (base64), the arguments, environment and stdin. Returns
// { code, out, err } with out/err in base64.
const pageMain = async function (b64, argv, envList, stdinB64) {
  const fromB64 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
  const toB64 = (u8) => { let s = ''; for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000)); return btoa(s); };
  const bytes = fromB64(b64);
  const stdinBytes = fromB64(stdinB64);
  let stdinPos = 0;
  const out = [], err = [];
  const enc = new TextEncoder();
  let memory = null;
  class Exit { constructor(c) { this.code = c; } }
  class Missing { constructor(n) { this.name = n; } }
  const view = () => new DataView(memory.buffer);
  const u8 = () => new Uint8Array(memory.buffer);
  const EBADF = 8, ESPIPE = 70, EINVAL = 28;
  const strs = (list, ptrs, buf) => {
    const v = view(), m = u8();
    let p = buf;
    list.forEach((s, i) => { const e = enc.encode(s); v.setUint32(ptrs + 4 * i, p, true); m.set(e, p); m[p + e.length] = 0; p += e.length + 1; });
    return 0;
  };
  const sizes = (list, cnt, sz) => {
    const v = view();
    v.setUint32(cnt, list.length, true);
    v.setUint32(sz, list.reduce((a, s) => a + enc.encode(s).length + 1, 0), true);
    return 0;
  };
  const t0 = performance.now();
  const host = {
    fd_write(fd, iovs, n, nw) {
      if (fd !== 1 && fd !== 2) return EBADF;
      const v = view(); let total = 0;
      for (let i = 0; i < n; i++) {
        const p = v.getUint32(iovs + 8 * i, true), l = v.getUint32(iovs + 8 * i + 4, true);
        (fd === 1 ? out : err).push(u8().slice(p, p + l)); total += l;
      }
      v.setUint32(nw, total, true); return 0;
    },
    fd_read(fd, iovs, n, nr) {
      if (fd !== 0) return EBADF;
      const v = view(); let total = 0;
      for (let i = 0; i < n && stdinPos < stdinBytes.length; i++) {
        const p = v.getUint32(iovs + 8 * i, true), l = v.getUint32(iovs + 8 * i + 4, true);
        const k = Math.min(l, stdinBytes.length - stdinPos);
        u8().set(stdinBytes.subarray(stdinPos, stdinPos + k), p); stdinPos += k; total += k;
      }
      v.setUint32(nr, total, true); return 0;
    },
    fd_close(fd) { return fd <= 2 ? 0 : EBADF; },
    fd_seek(fd) { return fd <= 2 ? ESPIPE : EBADF; },
    fd_fdstat_get(fd, buf) {
      if (fd > 2) return EBADF;
      const v = view(); v.setUint8(buf, 2); v.setUint16(buf + 2, 0, true);
      v.setBigUint64(buf + 8, 0xffffffffn, true); v.setBigUint64(buf + 16, 0n, true); return 0;
    },
    fd_prestat_get() { return EBADF; },
    fd_prestat_dir_name() { return EBADF; },
    proc_exit(c) { throw new Exit(c); },
    clock_time_get(id, _prec, at) {
      const ns = id === 0 ? BigInt(Date.now()) * 1000000n : BigInt(Math.round((performance.now() - t0) * 1e6));
      view().setBigUint64(at, ns, true); return 0;
    },
    clock_res_get(_id, at) { view().setBigUint64(at, 1000n, true); return 0; },
    random_get(p, l) { const m = u8(); for (let i = 0; i < l; i += 65536) crypto.getRandomValues(m.subarray(p + i, p + Math.min(l, i + 65536))); return 0; },
    args_sizes_get(c, s) { return sizes(argv, c, s); },
    args_get(p, b) { return strs(argv, p, b); },
    environ_sizes_get(c, s) { return sizes(envList, c, s); },
    environ_get(p, b) { return strs(envList, p, b); },
    sched_yield() { return 0; },
    poll_oneoff(inp, outp, n, nev) {
      // clock subscriptions only (a sleep): busy-wait to the earliest
      // deadline, the page has no blocking sleep; anything else is missing
      const v = view(); let wait = 0n; let k = 0;
      for (let i = 0; i < n; i++) {
        const s = inp + 48 * i;
        if (v.getUint8(s + 8) !== 0) throw new Missing('poll_oneoff on a file or socket');
        const t = v.getBigUint64(s + 24, true);
        const abs = (v.getUint16(s + 40, true) & 1) !== 0;
        const d = abs ? t - BigInt(Math.round((performance.now() - t0) * 1e6)) : t;
        if (i === 0 || d < wait) wait = d;
        const e = outp + 32 * k++;
        v.setBigUint64(e, v.getBigUint64(s, true), true); v.setUint16(e + 8, 0, true); v.setUint8(e + 10, 0);
      }
      const end = performance.now() + Number(wait > 0n ? wait : 0n) / 1e6;
      while (performance.now() < end) { /* sleep */ }
      v.setUint32(nev, k, true); return 0;
    },
  };
  const module = await WebAssembly.compile(bytes);
  const wasi = {};
  for (const imp of WebAssembly.Module.imports(module)) {
    if (imp.kind !== 'function') continue;
    if (imp.module === 'wasi_snapshot_preview1' && host[imp.name]) { wasi[imp.name] = host[imp.name]; continue; }
    const name = imp.module + '.' + imp.name;
    const fn = () => { throw new Missing(imp.name.startsWith('path_') || imp.name.startsWith('fd_') ? imp.name + ' (no file system)' : name); };
    if (imp.module === 'wasi_snapshot_preview1') wasi[imp.name] = fn;
  }
  const imports = { wasi_snapshot_preview1: wasi };
  for (const imp of WebAssembly.Module.imports(module)) {
    if (imp.module !== 'wasi_snapshot_preview1' && imp.kind === 'function') {
      imports[imp.module] = imports[imp.module] || {};
      imports[imp.module][imp.name] = () => { throw new Missing(imp.module + '.' + imp.name); };
    }
  }
  Error.stackTraceLimit = 200;
  const instance = await WebAssembly.instantiate(module, imports);
  memory = instance.exports.memory;
  let code = 0;
  const nl = String.fromCharCode(10);
  try {
    instance.exports._start();
  } catch (e) {
    if (e instanceof Exit) code = e.code;
    else if (e instanceof Missing) {
      err.push(enc.encode('Panic: not available in the browser: ' + e.name + nl)); code = 1;
    } else {
      let msg = String(e && e.message || e);
      if (e instanceof RangeError && /call stack/i.test(msg)) msg = 'Stack overflow';
      else if (/out of bounds/i.test(msg)) msg = 'Invalid memory access (null or dangling pointer)';
      else msg = 'WebAssembly trap: ' + msg;
      // the program's WASM frames, as scripts/wasm-run.mjs prints them
      const names = [];
      for (const line of String(e && e.stack || '').split(nl)) {
        const m = /^\s+at (.+?) \(wasm:\/\//.exec(line);
        if (!m) continue;
        if (/^(pe_|pert_|pet_|ped_|lrt_|nat_)/.test(m[1]) || m[1] === '_start') continue;
        names.push(m[1]);
      }
      let tr = '';
      if (names.length) {
        tr = 'stack trace:' + nl + '    - ' + names[0] + nl;
        for (let i = 1; i < names.length;) {
          let j = i; while (j < names.length && names[j] === names[i]) j++;
          tr += '    -| called from ' + names[i] + (j - i > 1 ? ' (' + (j - i) + ' times)' : '') + nl;
          i = j;
        }
      }
      err.push(enc.encode('Panic: ' + msg + nl + tr)); code = 1;
    }
  }
  const join = (parts) => { const n = parts.reduce((a, p) => a + p.length, 0); const r = new Uint8Array(n); let o = 0; for (const p of parts) { r.set(p, o); o += p.length; } return r; };
  return { code, out: toB64(join(out)), err: toB64(join(err)) };
};

let code = 1;
try {
  const port = await devtoolsPort();
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  const page = targets.find((t) => t.type === 'page');
  if (!page) throw new Error('no page target');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = () => reject(new Error('DevTools connection failed')); });
  let id = 0;
  const pending = new Map();
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) { pending.get(msg.id)(msg); pending.delete(msg.id); }
  };
  const send = (method, params) => new Promise((resolve) => { const i = ++id; pending.set(i, resolve); ws.send(JSON.stringify({ id: i, method, params })); });
  const env = Object.entries({ ...process.env, TEMP: '/tmp', TMP: '/tmp', TMPDIR: '/tmp' }).map(([k, v]) => `${k}=${v}`);
  const expr = `(${pageMain.toString()})(${JSON.stringify(wasm.toString('base64'))}, ${JSON.stringify([file, ...args])}, ${JSON.stringify(env)}, ${JSON.stringify(stdin.toString('base64'))})`;
  const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.error) throw new Error('DevTools: ' + JSON.stringify(r.error));
  if (r.result.exceptionDetails) {
    const d = r.result.exceptionDetails;
    throw new Error('the page: ' + (d.exception && d.exception.description || d.text));
  }
  const v = r.result.result.value;
  process.stdout.write(Buffer.from(v.out, 'base64'));
  process.stderr.write(Buffer.from(v.err, 'base64'));
  code = v.code;
  ws.close();
} catch (e) {
  process.stderr.write('Panic: WebAssembly host (browser): ' + String(e && e.message || e) + '\n');
  code = 1;
}
finished = true;
clearTimeout(timer);
await cleanup();
// exitCode, not exit(): on Windows a pipe is written asynchronously
process.exitCode = code;

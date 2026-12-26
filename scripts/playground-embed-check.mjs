#!/usr/bin/env node
// scripts/playground-embed-check.mjs — the embeddable playground
// (docs/playground/embed.js, roadmap L10D) compiles and runs preset code.
//
//   node scripts/playground-embed-check.mjs [--assets <dir>] [--shim <index.js>]
//
// <dir> holds the playground's self-hosted fid.wasm, stdlib.json and
// compiler.json (default: build/playground, or $FIDES_PLAYGROUND_ASSETS);
// --shim is @bjorn3/browser_wasi_shim's dist/index.js (default: the bundle's
// wasi-shim/index.js, or $FIDES_WASI_SHIM).
//
// Checks, with embed.js's own worker function (the one the page puts in a
// Blob worker) driven the way the page drives it:
//   1. the helpers: share links round-trip and match the full playground's
//      form (btoa(encodeURIComponent(code))); dedent of indented preset code;
//      the mode list of data-modes;
//   2. init, then the presets of docs/playground/example.html: each <pre
//      class="fides-playground"> is run in its first mode; hello prints its
//      line, the loop prints 5050, the type error fails with a diagnostic;
//   3. every inspection mode (tokens, ast, ir) answers;
//   4. embed.html and example.html load embed.js and use its class names.
// Exit 0 when all hold, 1 on a failure, 2 when the assets are missing.
import assert from 'node:assert/strict';
import { fork } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const args = process.argv.slice(2);
const opt = (name, env, dflt) => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : process.env[env] || dflt;
};
const assets = opt('--assets', 'FIDES_PLAYGROUND_ASSETS', join(root, 'build', 'playground'));
const shimPath = opt('--shim', 'FIDES_WASI_SHIM', join(assets, 'wasi-shim', 'index.js'));
for (const [what, p] of [['fid.wasm', join(assets, 'fid.wasm')], ['stdlib.json', join(assets, 'stdlib.json')], ['compiler.json', join(assets, 'compiler.json')], ['the WASI shim', shimPath]]) {
  if (!existsSync(p)) {
    console.log(`playground-embed-check: ${what} not found at ${p} (--assets / --shim)`);
    process.exit(2);
  }
}

const embed = createRequire(import.meta.url)(join(root, 'docs', 'playground', 'embed.js'));
const say = console.log.bind(console);
let failures = 0;
const check = async (label, fn) => {
  try {
    await fn();
    say(`ok    ${label}`);
  } catch (e) {
    failures++;
    say(`FAIL  ${label}: ${e.message}`);
  }
};

// 1. helpers
await check('share links round-trip in the playground form', () => {
  const code = 'fn main() {\n    println("héllo + 100% #1");\n}\n';
  const h = embed.encodeShare(code);
  assert.equal(h, Buffer.from(encodeURIComponent(code), 'latin1').toString('base64'));
  assert.equal(embed.decodeShare('#' + h), code);
  assert.equal(embed.decodeShare('#not base64!'), null);
});
await check('dedent removes shared indentation and blank edges', () => {
  assert.equal(embed.dedent('\n    fn main() {\n        x();\n    }\n  \n'), 'fn main() {\n    x();\n}\n');
  assert.equal(embed.dedent('\r\n\ta\r\n\t\tb\r\n'), 'a\n\tb\n');
  assert.equal(embed.dedent(''), '');
});
await check('data-modes keeps known modes in order', () => {
  assert.deepEqual(embed.parseModes('ir, run,bogus'), ['ir', 'run']);
  assert.deepEqual(embed.parseModes(''), embed.MODES);
  assert.deepEqual(embed.parseModes('bogus'), embed.MODES);
});

// 2. The same workerMain and browser WASI shim, with the WASM runner's 64 MB
// stack. Each job gets a fresh IPC child: Node/V8 can terminate with native
// status 127 while collecting or tearing down this compiler's WASM instance,
// even after wasi.start() returned 0. Reaping the isolated child after its
// result arrives keeps that host cleanup defect from invalidating semantic
// checks. The browser gate separately exercises the real persistent worker.
const childPath = fileURLToPath(new URL('./playground-node-worker.mjs', import.meta.url));
function startChild() {
  const child = fork(childPath, [shimPath], {
    execArgv: ['--stack-size=65536'], serialization: 'advanced',
    stdio: ['ignore', 'ignore', 'inherit', 'ipc'],
  });
  const inbox = [], waiters = [];
  let closing = false, failure = null;
  const exited = new Promise((resolveExit) => child.once('exit', resolveExit));
  const reject = (error) => {
    if (!failure) failure = error;
    for (const w of waiters.splice(0)) { clearTimeout(w.timer); w.reject(failure); }
  };
  child.on('error', reject);
  child.on('exit', (code, signal) => {
    if (!closing) reject(new Error(`compiler child exited before replying (code ${code}, signal ${signal})`));
  });
  child.on('message', (m) => {
    const w = waiters.shift();
    if (w) { clearTimeout(w.timer); w.resolve(m); } else inbox.push(m);
  });
  const next = () => {
    if (failure) return Promise.reject(failure);
    if (inbox.length) return Promise.resolve(inbox.shift());
    return new Promise((resolveMessage, rejectMessage) => {
      const w = { resolve: resolveMessage, reject: rejectMessage, timer: null };
      w.timer = setTimeout(() => {
        const i = waiters.indexOf(w);
        if (i >= 0) waiters.splice(i, 1);
        rejectMessage(new Error('no reply in 300 s'));
      }, 300000);
      waiters.push(w);
    });
  };
  const send = (m) => {
    if (failure) return Promise.reject(failure);
    child.send(m);
    return next();
  };
  const close = async () => {
    closing = true;
    if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL');
    await exited;
  };
  return { send, close };
}
async function withChild(fn) {
  const child = startChild();
  try { return await fn(child.send); }
  finally { await child.close(); }
}

const wasm = readFileSync(join(assets, 'fid.wasm'));
const stdlib = JSON.parse(readFileSync(join(assets, 'stdlib.json'), 'utf-8'));
const wasmBytes = wasm.buffer.slice(wasm.byteOffset, wasm.byteOffset + wasm.byteLength);
async function runJob(job) {
  return withChild(async (send) => {
    const init = await send({ type: 'init', wasm: wasmBytes, stdlib });
    assert.equal(init.type, 'ready', JSON.stringify(init));
    return send(job);
  });
}
const compiler = JSON.parse(readFileSync(join(assets, 'compiler.json'), 'utf-8'));
await check('the label identifies this exact self-hosted fid WASM', () => {
  assert.equal(compiler.compiler, 'fid');
  assert.equal(compiler.selfHosted, true);
  assert.match(compiler.commit, /^[0-9a-f]{40}$/);
  assert.equal(compiler.wasmSha256, createHash('sha256').update(wasm).digest('hex'));
  assert.ok(compiler.sourceSha256);
});
let ready = false;
await check('init compiles the compiler in an isolated worker', async () => {
  await withChild(async (send) => {
    const before = await send({ mode: 'run', source: 'fn main() {}' });
    assert.equal(before.type, 'error', 'work before init must be refused');
    const r = await send({ type: 'init', wasm: wasmBytes, stdlib });
    assert.equal(r.type, 'ready', JSON.stringify(r));
    ready = true;
  });
});

const page = readFileSync(join(root, 'docs', 'playground', 'example.html'), 'utf-8');
const presets = [...page.matchAll(/<pre class="fides-playground"([^>]*)>([\s\S]*?)<\/pre>/g)].map((m) => {
  const attrs = m[1];
  const modes = embed.parseModes((attrs.match(/data-modes="([^"]*)"/) || [])[1]);
  let mode = (attrs.match(/data-mode="([^"]*)"/) || [])[1];
  if (!modes.includes(mode)) mode = modes[0];
  const text = m[2].replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
  return { mode, source: embed.dedent(text) };
});
const want = [
  { exit: 0, out: /^Hello from an embedded playground\n$/ },
  { exit: 0, out: /^5050\n$/ },
  { exit: 'nonzero', err: /error/i },
];
await check(`example.html has ${want.length} presets`, () => assert.equal(presets.length, want.length));
if (ready) {
  for (const [i, p] of presets.entries()) {
    const w = want[i];
    if (!w) break;
    await check(`preset ${i + 1} (${p.mode}) ${w.exit === 0 ? 'runs' : 'is rejected'}`, async () => {
      const r = await runJob({ mode: p.mode, source: p.source, stdin: '' });
      assert.equal(r.type, 'result', r.message);
      if (w.exit === 0) assert.equal(r.exitCode, 0, r.stderr);
      else assert.notEqual(r.exitCode, 0);
      if (w.out) assert.match(r.stdout.replace(/\r/g, ''), w.out);
      if (w.err) assert.match(r.stderr + r.stdout, w.err);
    });
  }
  await check('current-fid generics run (not the frozen fidesc language)', async () => {
    const source = 'fn identity<T>(x: T) -> T { return x; }\n' +
      'fn main() { println(int_to_str(identity(42))); }\n';
    const r = await runJob({ mode: 'run', source, stdin: '' });
    assert.equal(r.type, 'result', r.message);
    assert.equal(r.exitCode, 0, r.stderr);
    assert.equal(r.stdout.replace(/\r/g, ''), '42\n');
  });
  // 3. inspection modes
  for (const [mode, needle] of [['tokens', 'fn'], ['ast', 'Program'], ['ir', 'fn main']]) {
    await check(`mode ${mode}`, async () => {
      const r = await runJob({ mode, source: 'fn main() { println("test"); }' });
      assert.equal(r.type, 'result', r.message);
      assert.equal(r.exitCode, 0, r.stderr);
      assert.ok(r.stdout.includes(needle), `no ${needle} in the output`);
    });
  }
  await check('an unknown mode is an error, not a crash', async () => {
    const r = await runJob({ mode: 'bogus', source: '' });
    assert.equal(r.type, 'error');
  });
}

// 4. the pages
await check('embed.html and example.html load embed.js', () => {
  const frame = readFileSync(join(root, 'docs', 'playground', 'embed.html'), 'utf-8');
  for (const [name, html] of [['embed.html', frame], ['example.html', page]]) {
    assert.match(html, /<script src="embed\.js" data-assets="\.\/"><\/script>/, name);
  }
  assert.match(frame, /fides-playground/);
  assert.match(frame, /decodeURIComponent\(atob\(location\.hash\.slice\(1\)\)\)/);
  assert.match(page, /<iframe[^>]+src="embed\.html\?/);
});

say(failures ? `playground-embed-check: ${failures} FAILED` : 'playground-embed-check: the embed runs its presets');
process.exit(failures ? 1 : 0);

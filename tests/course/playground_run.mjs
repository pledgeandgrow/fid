#!/usr/bin/env node
// tests/course/playground_run.mjs -- run Fides files the way the browser
// playground runs them, for tests/course/check_labs.py --playground.
//
//   node tests/course/playground_run.mjs [--assets <dir>] [--shim <index.js>] file.fd...
//
// Each file is compiled and run by the playground's own compiler (the WASI
// build of self-hosted fid, `fid.wasm`, with `stdlib.json`) through the worker
// of docs/playground/embed.js, driven as the page drives it (`run` mode, empty
// standard input). <dir> defaults to build/playground or
// $FIDES_PLAYGROUND_ASSETS; the shim to that bundle's wasi-shim/index.js or
// $FIDES_WASI_SHIM (the same defaults as scripts/playground-embed-check.mjs).
//
// Prints one JSON object: { "<file>": { "stdout", "stderr", "exitCode" } or
// { "error" } }. Exit 0 when every file was run (whatever it printed), 1 on
// a failure of the harness, 2 when the assets are missing.
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Worker } from 'node:worker_threads';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
const args = process.argv.slice(2);
const files = [];
const flags = {};
for (let i = 0; i < args.length; i++) {
  if (args[i] === '--assets' || args[i] === '--shim') { flags[args[i]] = args[i + 1]; i++; }
  else files.push(args[i]);
}
const assets = flags['--assets'] || process.env.FIDES_PLAYGROUND_ASSETS || join(root, 'build', 'playground');
const shimPath = flags['--shim'] || process.env.FIDES_WASI_SHIM || join(assets, 'wasi-shim', 'index.js');
for (const [what, p] of [['fid.wasm', join(assets, 'fid.wasm')], ['stdlib.json', join(assets, 'stdlib.json')], ['the WASI shim', shimPath]]) {
  if (!existsSync(p)) {
    process.stderr.write(`playground_run: ${what} not found at ${p} (--assets / --shim)\n`);
    process.exit(2);
  }
}

const nodeWorker = new Worker(new URL('../../scripts/playground-node-worker.mjs', import.meta.url), {
  workerData: { shimPath }, resourceLimits: { stackSizeMb: 64 },
});
const inbox = [], waiters = [];
nodeWorker.on('message', (m) => {
  const w = waiters.shift();
  if (w) w(m); else inbox.push(m);
});
const next = () => new Promise((res, rej) => {
  const t = setTimeout(() => rej(new Error('no reply in 300 s')), 300000);
  const done = (m) => { clearTimeout(t); res(m); };
  if (inbox.length) done(inbox.shift()); else waiters.push(done);
});
const send = (m) => { nodeWorker.postMessage(m); return next(); };

const out = {};
try {
  const wasm = readFileSync(join(assets, 'fid.wasm'));
  const stdlib = JSON.parse(readFileSync(join(assets, 'stdlib.json'), 'utf-8'));
  const r = await send({ type: 'init', wasm: wasm.buffer.slice(wasm.byteOffset, wasm.byteOffset + wasm.byteLength), stdlib });
  if (r.type !== 'ready') throw new Error('init: ' + JSON.stringify(r));
  for (const f of files) {
    // the playground's share links carry LF line endings
    const source = readFileSync(f, 'utf-8').replace(/\r\n?/g, '\n');
    try {
      const res = await send({ mode: 'run', source, stdin: '' });
      out[f] = res.type === 'result'
        ? { stdout: res.stdout, stderr: res.stderr, exitCode: res.exitCode }
        : { error: res.message || 'no result' };
    } catch (e) {
      out[f] = { error: e.message };
    }
  }
} catch (e) {
  process.stderr.write(`playground_run: ${e.message}\n`);
  process.stdout.write(JSON.stringify(out) + '\n');
  process.exit(1);
}
await nodeWorker.terminate();
process.stdout.write(JSON.stringify(out) + '\n');
process.exit(0);

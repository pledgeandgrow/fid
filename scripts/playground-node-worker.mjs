#!/usr/bin/env node
// Node host for docs/playground/embed.js's workerMain. A 64 MB worker stack
// matches scripts/wasm-run.mjs; Node's main-thread stack is too small for the
// self-hosted compiler's recursive WASM paths. The offline check can also run
// this file as an IPC child, with the shim path as argv[2], to isolate each
// compiler instance's native lifetime in IPC-child mode.
import { parentPort, workerData } from 'node:worker_threads';
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const embed = createRequire(import.meta.url)(join(root, 'docs', 'playground', 'embed.js'));
const shim = await import(pathToFileURL(workerData ? workerData.shimPath : process.argv[2]).href);
// browser_wasi_shim's debug logging is host noise, not guest stdout (which
// workerMain returns in its result message).
console.log = () => {};
const host = {
  onmessage: null,
  postMessage: (message) => parentPort ? parentPort.postMessage(message) : process.send(message),
};
embed.workerMain(host, shim, embed.MODE_ARGS);
(parentPort || process).on('message', (data) => host.onmessage({ data }));

// XT35/XT37 independent core-WASM fixture checks, not Fides driver emission.
import { readFile } from 'node:fs/promises';
import assert from 'node:assert/strict';
import { instantiateFides, ready } from '../../stdlib/wasm_browser_loader.mjs';
import { spawnFidesWorker } from '../../stdlib/wasm_worker_host.mjs';

const dir = new URL('../../build/roadmap-targets/xt35-fixtures/', import.meta.url);
assert.equal(ready, null, 'Node must not auto-start a browser document');
const browserBytes = await readFile(new URL('browser.wasm', dir));
const module = await WebAssembly.compile(browserBytes);
let captured = '';
let runtime;
runtime = await instantiateFides(module, {
  imports: { fides: { capture(ptr, len) {
    captured = runtime.readString(ptr, len);
    return len;
  } } },
});
assert.equal(runtime.call('add', -3, 2.5), -0.5);
assert.equal(runtime.call('big', 9007199254740992n), 9007199254740993n);
const text = 'Fides 你好🙂';
const len = runtime.writeString(64, text);
assert.equal(runtime.call('capture', 64, len), len);
assert.equal(captured, text);
assert.equal(runtime.call('put', 100, 233), 233);
assert.equal(new Uint8Array(runtime.memory.buffer)[100], 233);
assert.throws(() => runtime.call('missing'), /missing Fides export/);
console.log('xt35 browser loader fixture ok (Number, BigInt, JS import, UTF-8, memory)');

const threadBytes = await readFile(new URL('threads.wasm', dir));
const memory = new WebAssembly.Memory({ initial: 1, maximum: 1, shared: true });
const results = await Promise.all(Array.from({ length: 8 }, () =>
  spawnFidesWorker({ moduleBytes: threadBytes, memory, entry: 'work', arg: 1n })));
assert.deepEqual(results.map(BigInt).sort((a, b) => a < b ? -1 : 1),
  [0n, 1n, 2n, 3n, 4n, 5n, 6n, 7n]);
assert.equal(new BigInt64Array(memory.buffer)[0], 8n);
console.log('xt37 shared-memory fixture ok (8 real Node Workers, 8 atomic adds)');
console.log('FIXTURE ONLY: no rebuilt fid, no Fides browser emit, no scheduler integration.');

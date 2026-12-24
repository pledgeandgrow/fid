// XT37: a minimal shared-memory Web Worker host. It deliberately runs a
// named numeric entry with one argument; it is not a claim that the full
// Fides scheduler or WASI filesystem is transferable between workers.
const isNode = typeof process !== 'undefined' && !!process.versions?.node;

async function runEntry(data) {
  const memory = data.memory;
  if (!(memory?.buffer instanceof SharedArrayBuffer)) throw new Error('a shared WebAssembly.Memory is required');
  const imports = { ...(data.imports || {}), env: { ...((data.imports || {}).env || {}), memory } };
  const module = await WebAssembly.compile(data.moduleBytes);
  const instance = await WebAssembly.instantiate(module, imports);
  const entry = instance.exports[data.entry || 'work'];
  if (typeof entry !== 'function') throw new Error('missing worker entry: ' + (data.entry || 'work'));
  return entry(data.arg ?? 0);
}

if (isNode) {
  const { isMainThread, parentPort, workerData } = await import('node:worker_threads');
  if (!isMainThread && workerData?.fidesWorker) {
    runEntry(workerData).then(
      (result) => parentPort.postMessage({ ok: true, result }),
      (error) => parentPort.postMessage({ ok: false, error: String(error?.stack || error) }),
    );
  }
}

if (!isNode && typeof self !== 'undefined' && typeof document === 'undefined') {
  self.onmessage = async (event) => {
    try { self.postMessage({ ok: true, result: await runEntry(event.data) }); }
    catch (error) { self.postMessage({ ok: false, error: String(error?.stack || error) }); }
  };
}

export async function spawnFidesWorker({ moduleBytes, memory, entry = 'work', arg = 0, imports = {} }) {
  if (!(memory?.buffer instanceof SharedArrayBuffer)) throw new Error('a shared WebAssembly.Memory is required');
  const data = { fidesWorker: true, moduleBytes, memory, entry, arg, imports };
  if (isNode) {
    const { Worker } = await import('node:worker_threads');
    const worker = new Worker(new URL(import.meta.url), { workerData: data });
    return new Promise((resolve, reject) => {
      worker.once('message', async (message) => {
        await worker.terminate();
        if (message.ok) resolve(message.result);
        else reject(new Error(message.error));
      });
      worker.once('error', reject);
    });
  }
  const worker = new Worker(new URL(import.meta.url), { type: 'module' });
  return new Promise((resolve, reject) => {
    worker.onmessage = (event) => {
      worker.terminate();
      if (event.data.ok) resolve(event.data.result);
      else reject(new Error(event.data.error));
    };
    worker.onerror = (event) => { worker.terminate(); reject(event.error || new Error(event.message)); };
    worker.postMessage(data);
  });
}

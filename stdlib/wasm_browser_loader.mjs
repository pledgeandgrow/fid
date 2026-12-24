// XT35/XT36: fid-written browser loader (no bundler). The compiler replaces
// __WASM_FILE__ with the sibling core module's file name. Also importable in
// Node for focused tests; automatic _start runs only in a browser document.
const utf8 = new TextDecoder();
const encoder = new TextEncoder();

export async function instantiateFides(wasmUrl, options = {}) {
  let memory = null;
  let instance = null;
  const bytes = (ptr, len) => {
    if (!memory) throw new Error('Fides memory is not initialized');
    return new Uint8Array(memory.buffer, ptr, len);
  };
  const readString = (ptr, len) => utf8.decode(bytes(ptr, len));
  const writeString = (ptr, text, capacity = undefined) => {
    const data = encoder.encode(text);
    const room = capacity === undefined ? data.length : Math.min(data.length, capacity);
    bytes(ptr, room).set(data.subarray(0, room));
    if (capacity !== undefined && capacity > room) bytes(ptr + room, 1)[0] = 0;
    return room;
  };
  class Exit { constructor(code) { this.code = code; } }
  const output = (fd, data) => {
    if (options.output) options.output(fd, data);
    else if (fd === 2) console.error(utf8.decode(data));
    else console.log(utf8.decode(data));
  };
  const wasi = {
    fd_write(fd, iovs, count, written) {
      if (fd !== 1 && fd !== 2) return 8;
      const view = new DataView(memory.buffer);
      let total = 0;
      for (let i = 0; i < count; i++) {
        const ptr = view.getUint32(iovs + i * 8, true);
        const len = view.getUint32(iovs + i * 8 + 4, true);
        output(fd, bytes(ptr, len).slice());
        total += len;
      }
      view.setUint32(written, total, true);
      return 0;
    },
    fd_read() { return 8; },
    fd_close(fd) { return fd <= 2 ? 0 : 8; },
    fd_seek() { return 70; },
    fd_fdstat_get(fd, at) {
      if (fd > 2) return 8;
      const v = new DataView(memory.buffer);
      v.setUint8(at, 2); v.setUint16(at + 2, 0, true);
      v.setBigUint64(at + 8, 0xffffffffn, true);
      v.setBigUint64(at + 16, 0n, true);
      return 0;
    },
    fd_prestat_get() { return 8; },
    fd_prestat_dir_name() { return 8; },
    proc_exit(code) { throw new Exit(code); },
    clock_time_get(id, _precision, at) {
      const ns = id === 0 ? BigInt(Date.now()) * 1000000n : BigInt(Math.round(performance.now() * 1e6));
      new DataView(memory.buffer).setBigUint64(at, ns, true); return 0;
    },
    clock_res_get(_id, at) { new DataView(memory.buffer).setBigUint64(at, 1000n, true); return 0; },
    random_get(ptr, len) {
      const out = bytes(ptr, len);
      for (let i = 0; i < len; i += 65536) crypto.getRandomValues(out.subarray(i, Math.min(len, i + 65536)));
      return 0;
    },
    sched_yield() { return 0; },
    args_sizes_get(count, size) {
      const v = new DataView(memory.buffer); v.setUint32(count, 0, true); v.setUint32(size, 0, true); return 0;
    },
    args_get() { return 0; },
    environ_sizes_get(count, size) {
      const v = new DataView(memory.buffer); v.setUint32(count, 0, true); v.setUint32(size, 0, true); return 0;
    },
    environ_get() { return 0; },
  };
  const fides = {
    log(ptr, len) { output(1, bytes(ptr, len).slice()); },
    dom_set_text(selectorPtr, selectorLen, textPtr, textLen) {
      if (typeof document === 'undefined') throw new Error('DOM is only available in a browser');
      const node = document.querySelector(readString(selectorPtr, selectorLen));
      if (!node) throw new Error('DOM selector did not match: ' + readString(selectorPtr, selectorLen));
      node.textContent = readString(textPtr, textLen);
    },
  };
  const imports = { wasi_snapshot_preview1: wasi, fides };
  for (const [module, values] of Object.entries(options.imports || {})) {
    imports[module] = { ...(imports[module] || {}), ...values };
  }
  let source = wasmUrl;
  if (!(source instanceof WebAssembly.Module)) {
    const response = await fetch(wasmUrl);
    if (!response.ok) throw new Error('WASM fetch failed: ' + response.status);
    // Compile bytes explicitly: file:// and simple test servers need not
    // provide the application/wasm MIME type required by compileStreaming.
    source = await WebAssembly.compile(await response.arrayBuffer());
  }
  instance = await WebAssembly.instantiate(source, imports);
  memory = instance.exports.memory;
  if (!(memory instanceof WebAssembly.Memory)) throw new Error('Fides module does not export memory');
  let exitCode = 0;
  if (options.start && instance.exports._start) {
    try { instance.exports._start(); }
    catch (e) { if (e instanceof Exit) exitCode = e.code; else throw e; }
  }
  return {
    instance, memory, exports: instance.exports, exitCode,
    readString, writeString,
    call(name, ...args) {
      if (!(name in instance.exports)) throw new Error('missing Fides export: ' + name);
      return instance.exports[name](...args);
    },
  };
}

export const wasmFile = '__WASM_FILE__';
export const ready = typeof document === 'undefined' ? null :
  instantiateFides(new URL(wasmFile, import.meta.url), { start: true });
export default instantiateFides;

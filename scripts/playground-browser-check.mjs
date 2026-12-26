#!/usr/bin/env node
// scripts/playground-browser-check.mjs — CN87: run the real self-hosted fid
// playground in headless Chrome/Chromium/Edge, with no npm test dependency.
//
//   node scripts/playground-browser-check.mjs --assets build/playground
//   node scripts/playground-browser-check.mjs --assets build/playground \
//     --fid release/fid-dev --conformance [--limit N] [--report results.json]
//
// The default gate runs hello through docs/playground/embed.js's own worker
// and compares its stdout/exit status with `fid run`. Every browser evaluation
// is bounded by --timeout seconds (180 maximum, default 180). Stage telemetry
// records fetch/compile, worker messages, WASI entry, and linear-memory sizes.
// --main-thread is a diagnostic comparison, not the playground's normal mode.
// --conformance repeats that comparison for every tests/conformance program
// which selects the run backend. A --limit run is explicitly partial.
import { createServer } from 'node:http';
import { existsSync, readFileSync } from 'node:fs';
import { mkdtemp, readdir, readFile, rm, writeFile, mkdir } from 'node:fs/promises';
import { spawn, spawnSync } from 'node:child_process';
import { dirname, extname, join, resolve, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { tmpdir } from 'node:os';
import assert from 'node:assert/strict';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2);
const option = (name, dflt) => {
  const i = argv.indexOf(name);
  return i >= 0 ? argv[i + 1] : dflt;
};
const assets = resolve(option('--assets', join(root, 'build', 'playground')));
const fid = resolve(option('--fid', join(root, 'release', process.platform === 'win32' ? 'fid-dev.exe' : 'fid-dev')));
const conformance = argv.includes('--conformance');
const mainThread = argv.includes('--main-thread');
const limit = Number(option('--limit', '0'));
const runTimeout = Math.min(180, Math.max(1, Number(option('--timeout', '180')) || 180));
const runTimeoutMs = runTimeout * 1000;
const stackKb = Math.min(262144, Math.max(3800, Number(option('--stack-kb', '65536')) || 65536));
const reportPath = resolve(option('--report', join(root, 'build', 'playground-browser-report.json')));
for (const name of ['fid.wasm', 'stdlib.json', 'compiler.json', 'embed.js', 'embed.html', 'wasi-shim/index.js']) {
  if (!existsSync(join(assets, name))) {
    console.error(`playground-browser-check: missing ${name} in ${assets}`);
    process.exit(2);
  }
}

function findBrowser() {
  if (process.env.CHROME) return process.env.CHROME;
  const names = ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'chrome', 'msedge'];
  for (const dir of (process.env.PATH || '').split(process.platform === 'win32' ? ';' : ':')) {
    for (const name of names) {
      for (const ext of process.platform === 'win32' ? ['.exe', ''] : ['']) {
        const p = join(dir, name + ext);
        if (dir && existsSync(p)) return p;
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
  return fixed.find((p) => existsSync(p)) || null;
}
const browser = findBrowser();
if (!browser) {
  console.error('playground-browser-check: no Chrome/Chromium/Edge found (set CHROME)');
  process.exit(2);
}

const mime = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8', '.json': 'application/json; charset=utf-8', '.wasm': 'application/wasm' };
const server = createServer(async (req, res) => {
  try {
    const pathname = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
    const rel = pathname === '/' ? 'embed.html' : pathname.replace(/^\/+/, '');
    const file = resolve(assets, rel);
    if (file !== assets && !file.startsWith(assets + sep)) { res.writeHead(403).end(); return; }
    const data = await readFile(file);
    res.writeHead(200, { 'Content-Type': mime[extname(file)] || 'application/octet-stream', 'Content-Length': data.length, 'Cache-Control': 'no-store' });
    res.end(data);
  } catch {
    res.writeHead(404).end('not found');
  }
});
await new Promise((resolveListen) => server.listen(0, '127.0.0.1', resolveListen));
const origin = `http://127.0.0.1:${server.address().port}`;
const profile = await mkdtemp(join(tmpdir(), 'fid-playground-chrome-'));
const flags = ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
  '--disable-extensions', '--disable-background-networking', '--disable-sync', '--mute-audio',
  `--user-data-dir=${profile}`, '--remote-debugging-port=0', `--js-flags=--stack-size=${stackKb}`];
if (process.platform === 'linux') flags.push('--no-sandbox');
flags.push('about:blank');
const chrome = spawn(browser, flags, { stdio: ['ignore', 'ignore', 'pipe'] });
let chromeErr = '';
chrome.stderr.on('data', (d) => { chromeErr += d; });
let ws;
let cleaned = false;
async function cleanup() {
  if (cleaned) return;
  cleaned = true;
  if (ws) ws.close();
  if (chrome.exitCode === null && chrome.pid) {
    if (process.platform === 'win32') {
      spawnSync('taskkill', ['/pid', String(chrome.pid), '/T', '/F'], { stdio: 'ignore', windowsHide: true });
    } else chrome.kill('SIGKILL');
  }
  await new Promise((r) => { if (chrome.exitCode !== null) r(); else { chrome.once('exit', r); setTimeout(r, 3000); } });
  if (server.closeAllConnections) server.closeAllConnections();
  await new Promise((r) => server.close(r));
  for (let i = 0; i < 10; i++) {
    try { await rm(profile, { recursive: true, force: true }); break; }
    catch { await new Promise((r) => setTimeout(r, 200)); }
  }
}
process.on('SIGINT', async () => { await cleanup(); process.exit(130); });

async function devtoolsPort() {
  const file = join(profile, 'DevToolsActivePort');
  for (let i = 0; i < 300; i++) {
    if (existsSync(file)) {
      const lines = readFileSync(file, 'utf8').split(/\r?\n/);
      if (lines[0]) return Number(lines[0]);
    }
    if (chrome.exitCode !== null) break;
    await new Promise((r) => setTimeout(r, 50));
  }
  throw new Error(`browser did not start: ${chromeErr.slice(0, 500)}`);
}

function hostRun(file, env = {}) {
  return new Promise((resolveRun) => {
    const child = spawn(fid, ['run', file], { cwd: root, env: { ...process.env, FID_HOME: root, FIDES_NO_CACHE: '1', ...env } });
    let out = '', err = '';
    child.stdout.on('data', (d) => { out += d; });
    child.stderr.on('data', (d) => { err += d; });
    const timer = setTimeout(() => { child.kill('SIGKILL'); resolveRun({ exitCode: 'timeout', stdout: out, stderr: err }); }, runTimeoutMs);
    child.on('error', (e) => { clearTimeout(timer); resolveRun({ exitCode: 'host-error', stdout: out, stderr: String(e) }); });
    child.on('close', (code) => { clearTimeout(timer); resolveRun({ exitCode: code, stdout: out.replace(/\r\n/g, '\n'), stderr: err.replace(/\r\n/g, '\n') }); });
  });
}

async function walk(dir) {
  const out = [];
  for (const ent of await readdir(dir, { withFileTypes: true })) {
    const p = join(dir, ent.name);
    if (ent.isDirectory()) out.push(...await walk(p));
    else if (ent.name.endsWith('.fd')) out.push(p);
  }
  return out;
}

const report = { compiler: JSON.parse(await readFile(join(assets, 'compiler.json'), 'utf8')),
  runTimeoutSeconds: runTimeout, stackKb: stackKb, execution: mainThread ? 'main-thread' : 'worker', stages: [], hello: null,
  conformance: conformance ? { complete: false, pass: 0, fail: 0, skip: 0, failures: [] } : null };
const requests = [];
const stageStart = Date.now();
function recordStage(entry) {
  const item = { hostMs: Date.now() - stageStart, ...entry };
  report.stages.push(item);
  console.log(`stage ${item.hostMs}ms ${item.stage}${item.detail ? ` ${JSON.stringify(item.detail)}` : ''}`);
}
let exitCode = 0;
try {
  const port = await devtoolsPort();
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  const page = targets.find((t) => t.type === 'page');
  if (!page) throw new Error('no page target');
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error('DevTools connection failed')); });
  let id = 0;
  const pending = new Map();
  ws.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.id && pending.has(msg.id)) { pending.get(msg.id)(msg); pending.delete(msg.id); }
    if (msg.method === 'Network.requestWillBeSent') requests.push(msg.params.request.url);
    if (msg.method === 'Runtime.bindingCalled' && msg.params.name === '__fidesStage') {
      try { recordStage(JSON.parse(msg.params.payload)); }
      catch (e) { recordStage({ stage: 'telemetry-error', detail: { message: e.message } }); }
    }
  };
  const send = (method, params = {}) => new Promise((res) => {
    const i = ++id; pending.set(i, res); ws.send(JSON.stringify({ id: i, method, params }));
  });
  const evaluate = async (expression, timeout = 10000) => {
    let timer;
    const reply = await Promise.race([
      send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }),
      new Promise((_, rej) => { timer = setTimeout(() => rej(new Error(`page evaluation timed out after ${timeout / 1000} s`)), timeout); }),
    ]).finally(() => clearTimeout(timer));
    if (reply.error) throw new Error(JSON.stringify(reply.error));
    if (reply.result.exceptionDetails) {
      const d = reply.result.exceptionDetails;
      throw new Error(d.exception && (d.exception.description || d.exception.value) || d.text);
    }
    return reply.result.result.value;
  };
  await send('Runtime.enable');
  await send('Network.enable');
  await send('Runtime.addBinding', { name: '__fidesStage' });
  recordStage({ stage: 'navigate' });
  await send('Page.navigate', { url: `${origin}/embed.html` });
  for (let i = 0; i < 200; i++) {
    if (await evaluate('!!(window.FidesEmbed && FidesEmbed.compile)')) break;
    await new Promise((r) => setTimeout(r, 100));
    if (i === 199) throw new Error('playground did not initialize');
  }
  const browserRun = (source, files = {}, env = {}) => evaluate(
    `FidesEmbed.${mainThread ? 'compileMain' : 'compile'}('run', ${JSON.stringify(source)}, '', ${JSON.stringify(files)}, ${JSON.stringify(env)})`, runTimeoutMs);

  const helloSource = 'fn main() {\n    println("Hello from self-hosted fid");\n}\n';
  const helloFile = join(profile, 'hello.fd');
  await writeFile(helloFile, helloSource);
  const expected = await hostRun(helloFile);
  console.log('host fid run hello completed; loading and running browser fid', { exitCode: expected.exitCode });
  const actual = await browserRun(helloSource);
  console.log('browser fid worker returned');
  assert.equal(actual.exitCode, 0, actual.stderr || 'browser hello failed');
  assert.equal(actual.stdout.replace(/\r\n/g, '\n'), 'Hello from self-hosted fid\n');
  assert.equal(actual.stdout.replace(/\r\n/g, '\n'), expected.stdout, 'browser and fid run stdout differ');
  assert.equal(actual.exitCode, expected.exitCode, 'browser and fid run exit statuses differ');
  const label = await evaluate('document.querySelector(".fpe-compiler").textContent');
  const short = report.compiler.commit.slice(0, 12) + (report.compiler.dirty ? '+dirty' : '');
  assert.ok(label.includes(short), `page label ${JSON.stringify(label)} does not name ${short}`);
  report.hello = { pass: true, stdout: actual.stdout, exitCode: actual.exitCode, label };
  console.log(`PASS  browser hello == fid run (${label})`);

  if (conformance) {
    const suite = join(root, 'tests', 'conformance');
    const modules = {};
    const moduleDir = join(suite, '_modules');
    if (existsSync(moduleDir)) {
      for (const file of await walk(moduleDir)) modules[relative(suite, file).split(sep).join('/')] = await readFile(file, 'utf8');
    }
    let files = (await walk(suite)).filter((f) => !f.startsWith(moduleDir + sep)).sort();
    if (limit > 0) files = files.slice(0, limit);
    for (const file of files) {
      const name = relative(root, file).split(sep).join('/');
      const source = await readFile(file, 'utf8');
      const backend = source.match(/^\s*\/\/@\s*backends:\s*(.*)$/m);
      if (backend && !backend[1].split(',').map((s) => s.trim()).includes('run')) {
        report.conformance.skip++; continue;
      }
      const env = {};
      for (const m of source.matchAll(/^\s*\/\/@\s*env:\s*([^=]+)=(.*)$/gm)) env[m[1].trim()] = m[2].trim();
      const want = await hostRun(file, env);
      const got = await browserRun(source, modules, env);
      const same = got && got.exitCode === want.exitCode && got.stdout.replace(/\r\n/g, '\n') === want.stdout;
      if (same) {
        report.conformance.pass++;
        console.log(`ok    ${name}`);
      } else {
        report.conformance.fail++;
        report.conformance.failures.push({ file: name, want, got });
        console.log(`FAIL  ${name}: host exit ${want.exitCode}, browser exit ${got && got.exitCode}; ` +
          `stdout ${want.stdout.length} vs ${got ? got.stdout.length : 'error'} bytes`);
      }
    }
    if (report.conformance.fail) exitCode = 1;
    report.conformance.complete = limit === 0;
  }
  const external = requests.filter((url) => !url.startsWith(origin) && !url.startsWith('blob:') && !url.startsWith('data:') && url !== 'about:blank');
  assert.deepEqual(external, [], `playground made non-local requests: ${external.join(', ')}`);
} catch (e) {
  const last = report.stages.length ? report.stages[report.stages.length - 1].stage : null;
  console.error(`playground-browser-check: ${e.message}; last stage: ${last || 'none'}`);
  report.error = e.message;
  report.lastStage = last;
  if (!report.hello) report.hello = { pass: false, error: e.message, lastStage: last };
  exitCode = 1;
} finally {
  report.requests = requests;
  await mkdir(dirname(reportPath), { recursive: true });
  await writeFile(reportPath, JSON.stringify(report, null, 2) + '\n');
  await cleanup();
}
if (conformance) {
  const c = report.conformance;
  console.log(`playground conformance: ${c.pass} pass, ${c.fail} fail, ${c.skip} skip` +
    `${limit ? ` (LIMIT ${limit}: partial)` : c.complete ? ' (complete selection)' : ' (incomplete)'}`);
}
process.exitCode = exitCode;

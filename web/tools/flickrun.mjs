// flickrun.mjs: copy of shot.mjs for long evals (tools/flick2.js). Extra: --cdpt=<s> CDP call timeout (default 150),
// --pngdir=<dir> saves eval result lines "PNG:<name>:<base64>" as <dir>/<name>.png. Usage as shot.mjs:
// node tools/flickrun.mjs "<url>" "" --eval=@tools/flick2.js --fpscap --cdpt=1500 --pngdir=_shots/flicker/x
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const args = process.argv.slice(2);
const url = args[0];
const out = args[1];
const opt = Object.fromEntries(args.slice(2).map((a) => { const [k, v] = a.replace(/^--/, '').split('='); return [k, v ?? true]; }));
const [W, H] = (opt.size || '1600x900').split('x').map(Number);
const PORT = Number(opt.port || 9300 + Math.floor(Math.random() * 90));
// Chrome first, then Edge (Chromium, preinstalled on Windows) so a fresh machine works without Chrome.
const CHROME = process.env.CHROME || [
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
  'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
].find((p) => fs.existsSync(p)) || 'chrome';
// Killed runs (taskkill /F) skip the finally below and leak their Chrome profile: sweep hg-shot-*/hg-pm-* dirs older
// than 3 h first. A dir is deleted only when it can be renamed (Windows refuses while a Chrome still holds files in it).
for (const d of (() => { try { return fs.readdirSync(os.tmpdir()); } catch { return []; } })()) {
  if (!/^hg-(shot|pm)-/.test(d)) continue;
  const p = path.join(os.tmpdir(), d);
  try {
    if (Date.now() - fs.statSync(p).mtimeMs < 3 * 3600e3) continue;
    const gone = d.endsWith('.del') ? p : p + '.del';
    if (gone !== p) fs.renameSync(p, gone);
    fs.rmSync(gone, { recursive: true, force: true });
  } catch { /* in use or already gone */ }
}
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'hg-shot-'));

const chrome = spawn(CHROME, [
  '--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`,
  ...(opt.soft ? ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] : opt.fpscap ? ['--ignore-gpu-blocklist'] : ['--ignore-gpu-blocklist', '--disable-gpu-vsync', '--disable-frame-rate-limit']),
  `--window-size=${W},${H}`, '--force-device-scale-factor=1', '--no-first-run', '--disable-extensions', 'about:blank',
], { stdio: 'ignore' });
const dropProfile = () => { try { fs.rmSync(profile, { recursive: true, force: true }); } catch { /* ignore */ } };
process.on('exit', dropProfile);
for (const sig of ['SIGINT', 'SIGTERM']) process.on(sig, () => { try { spawnSync('taskkill', ['/F', '/T', '/PID', String(chrome.pid)]); } catch { /* ignore */ } dropProfile(); process.exit(130); });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const logs = [];
const _push = logs.push.bind(logs);
logs.push = (...a) => { if (opt.verbose) console.log('LOG', ...a); return _push(...a); };
let ws, nextId = 1;
const pending = new Map();
function send(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = nextId++;
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
    setTimeout(() => { if (pending.has(id)) { pending.delete(id); reject(new Error(`timeout: ${method}`)); } }, Number(opt.cdpt || 150) * 1000);
  });
}
async function evaluate(expr) {
  const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
  return r.result?.value;
}

let code = 0;
try {
  let targets;
  for (let i = 0; i < 60; i++) {
    try { targets = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json(); if (targets.length) break; } catch { /* wait */ }
    await sleep(500);
  }
  const page = targets.find((t) => t.type === 'page');
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) { const p = pending.get(m.id); pending.delete(m.id); m.error ? p.reject(new Error(m.error.message)) : p.resolve(m.result); return; }
    if (m.method === 'Runtime.consoleAPICalled') {
      const t = m.params.type;
      if (t === 'error' || t === 'warning') logs.push(`console.${t}: ${m.params.args.map((a) => a.value ?? a.description).join(' ')}`);
    } else if (m.method === 'Runtime.exceptionThrown') {
      logs.push(`exception: ${m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text}`);
    } else if (m.method === 'Log.entryAdded') {
      const e = m.params.entry;
      if (e.level === 'error' || e.level === 'warning') logs.push(`log.${e.level}: ${e.text} ${e.url || ''}`);
    }
  };
  await send('Runtime.enable'); await send('Log.enable'); await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url });

  const t0 = Date.now();
  const limit = Number(opt.timeout || 240) * 1000;
  while (Date.now() - t0 < limit) {
    const ok = await evaluate(opt.selftest ? '!!window.__selftest' : '!!(window.__app && window.__app.ready)').catch((e) => { console.log('poll:', e.message); return false; });
    if (opt.verbose) console.log('t', ((Date.now() - t0) / 1000).toFixed(0), ok, await evaluate("document.getElementById('loadtxt')?.textContent").catch(() => '?'));
    if (ok) break;
    await sleep(700);
  }
  console.log('ready after', ((Date.now() - t0) / 1000).toFixed(1), 's; status:', await evaluate("document.getElementById('loadtxt')?.textContent + ' | err: ' + document.getElementById('errtxt')?.textContent + ' | ' + JSON.stringify(window.__errors||[])"));
  const frames = Number(opt.frames || 6);
  const t1 = Date.now();
  const f0 = await evaluate('(window.__app && window.__app.frames) || 0');
  while (Date.now() - t1 < 90000) {
    const f = await evaluate('(window.__app && window.__app.frames) || 0');
    if (f - f0 >= frames) break;
    await sleep(500);
  }
  console.log('gpu:', await evaluate('window.__app?.glRenderer'));
  if (opt.measure) {
    await evaluate('window.__app.perfReset()');
    await sleep(Number(opt.measure) * 1000);
    console.log('perf:', await evaluate('JSON.stringify(window.__app.perfRead())'));
  }
  if (opt.selftest) console.log(await evaluate('JSON.stringify(window.__selftest, null, 1)'));
  if (opt.eval) { let r = String(await evaluate(opt.eval.startsWith('@') ? fs.readFileSync(opt.eval.slice(1), 'utf8') : decodeURIComponent(opt.eval))); if (opt.pngdir) { fs.mkdirSync(opt.pngdir, { recursive: true }); r = r.split('\n').map((l) => { const m = /^PNG:([\w.-]+):(.*)$/.exec(l); if (!m) return l; fs.writeFileSync(path.join(opt.pngdir, m[1] + '.png'), Buffer.from(m[2], 'base64')); return 'png ' + m[1]; }).join('\n'); } console.log('eval:', r); }
  console.log('title:', await evaluate('document.title'));
  console.log('page errors:', await evaluate('JSON.stringify(window.__errors || [])'));
  if (out) {
    const shot = await send('Page.captureScreenshot', { format: 'png' });
    fs.mkdirSync(path.dirname(path.resolve(out)), { recursive: true });
    fs.writeFileSync(out, Buffer.from(shot.data, 'base64'));
    console.log('saved', out);
  }
  console.log(logs.length ? `console issues (${logs.length}):\n  ${[...new Set(logs)].join('\n  ')}` : 'console: clean');
} catch (e) {
  console.error('shot failed:', e);
  code = 1;
} finally {
  try { ws?.close(); } catch { /* ignore */ }
  chrome.kill();
  await sleep(500);
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch { /* ignore */ }
  process.exit(code);
}

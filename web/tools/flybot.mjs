// Flybot auditor: sweeps the whole region headless and lists the worst spots with screenshots. Doc: _docs/flybot.mjs.md
// Run through tools/flybot.sh (it holds the GPU lock). Exit 0 = report written, 3 = one batch done (run again), other = error.
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { classify } from './flybot_kinds.mjs';

try { os.setPriority(0, os.constants.priority.PRIORITY_BELOW_NORMAL); } catch { /* keep normal */ } // Chrome + server inherit it

const HERE = path.dirname(fileURLToPath(import.meta.url));
const WEB = path.join(HERE, '..');
const ROOT = path.join(WEB, '..');
const PY = process.env.PYTHON || 'python';
const opt = Object.fromEntries(process.argv.slice(2).map((a) => { const [k, ...v] = a.replace(/^--/, '').split('='); return [k, v.length ? v.join('=') : true]; }));
if (opt.help) {
  console.log('sh web/tools/flybot.sh [--quick] [--q=low|high|max] [--tiles=0_0,-1_2,v1:2_2] [--no-v1] [--run=NAME] [--fresh] [--report] [--batch=N] [--size=1600x900]');
  process.exit(0);
}
const Q = opt.q || 'high';
const quick = !!opt.quick;
const RUN = opt.run || `${quick ? 'quick' : 'full'}-${Q}${opt.tiles ? '-sel' : ''}`;
const OUT = path.join(WEB, '_shots', 'flybot', RUN);
const TILES = path.join(OUT, 'tiles'), SHOTS = path.join(OUT, 'shots');
if (opt.fresh) fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(TILES, { recursive: true }); fs.mkdirSync(SHOTS, { recursive: true });

const readJson = (p, d = null) => { try { return JSON.parse(fs.readFileSync(p, 'utf8')); } catch { return d; } };
const writeAtomic = (p, data) => { fs.writeFileSync(p + '.tmp', data); fs.renameSync(p + '.tmp', p); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ---------------------------------------------------------------- what to sweep
const man = readJson(path.join(WEB, 'assets', 'manifest.json'));
const regionId = opt.region || man.defaultRegion || man.regions?.[0]?.id;
const region = readJson(path.join(WEB, 'assets', man.regions.find((r) => r.id === regionId).file));
// data rectangle in scene metres (x east, z south), from the region bbox; the bird's limit is this inset 60 m
const M = 111320;
const dataRect = [
  (region.bbox.west - region.origin.lon) * M * Math.cos(region.origin.lat * Math.PI / 180), -(region.bbox.north - region.origin.lat) * M,
  (region.bbox.east - region.origin.lon) * M * Math.cos(region.origin.lat * Math.PI / 180), -(region.bbox.south - region.origin.lat) * M,
];
const reach = [dataRect[0] + 60, dataRect[1] + 60, dataRect[2] - 60, dataRect[3] - 60]; // CFG.bounds inset

const rectOf = (r) => r.rect || [r.t[0] * region.tile, r.t[1] * region.tile, (r.t[0] + 1) * region.tile, (r.t[1] + 1) * region.tile];
const streamTiles = region.tiles.filter((r) => r.files?.city?.file).map((r) => ({ key: `${r.t[0]}_${r.t[1]}`, rect: rectOf(r) }));
// v1 (?stream=0, whole-city files) over the same data rectangle, in 3 x 3 cells
const v1Cells = [];
const assetUrl = (f) => `/assets/${f}`;
for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) {
  const w = (dataRect[2] - dataRect[0]) / 3, h = (dataRect[3] - dataRect[1]) / 3;
  v1Cells.push({ key: `v1:${i}_${j}`, v1: true, rect: [dataRect[0] + i * w, dataRect[1] + j * h, dataRect[0] + (i + 1) * w, dataRect[1] + (j + 1) * h],
    urls: { trees: assetUrl('trees.json'), props: assetUrl('roofprops.json') } });
}

let plan;
if (opt.tiles) {
  const want = String(opt.tiles).split(',').map((s) => s.trim()).filter(Boolean);
  plan = [...streamTiles, ...v1Cells].filter((t) => want.includes(t.key));
  const miss = want.filter((k) => !plan.some((t) => t.key === k));
  if (miss.length) { console.error('unknown tiles:', miss.join(' ')); process.exit(2); }
} else if (quick) { // 8 tiles spread over the reachable area + 2 v1 cells
  const picks = new Set();
  for (const fx of [0.2, 0.5, 0.8]) for (const fz of [0.2, 0.5, 0.8]) {
    if (picks.size >= 8) break;
    const x = reach[0] + (reach[2] - reach[0]) * fx, z = reach[1] + (reach[3] - reach[1]) * fz;
    const t = streamTiles.find((s) => x >= s.rect[0] && x < s.rect[2] && z >= s.rect[1] && z < s.rect[3]);
    if (t) picks.add(t);
  }
  plan = [...picks, ...(opt['no-v1'] ? [] : v1Cells.filter((c) => c.key === 'v1:1_1' || c.key === 'v1:1_2'))];
} else plan = [...streamTiles, ...(opt['no-v1'] ? [] : v1Cells)];

const fileKey = (k) => k.replace(':', '-');
const donePath = (k) => path.join(TILES, fileKey(k) + '.json');
const tryPath = (k) => path.join(TILES, fileKey(k) + '.try');
// A tile gets 2 attempts, then 1 more in every later run (flybot.sh sets one FLYBOT_SESSION for all its batches).
const SESSION = process.env.FLYBOT_SESSION || `${process.pid}-${Date.now()}`;
const tries = (k) => { const t = readJson(tryPath(k), 0); return typeof t === 'number' ? { n: t, s: null } : t; };
const pending = () => plan.filter((t) => { if (fs.existsSync(donePath(t.key))) return false; const r = tries(t.key); return r.n < 2 || r.s !== SESSION; });

// ---------------------------------------------------------------- report
function report() {
  const cfg = readJson(path.join(OUT, 'config.json'), {});
  const done = plan.map((t) => readJson(donePath(t.key))).filter(Boolean);
  const failed = plan.filter((t) => !fs.existsSync(donePath(t.key))).map((t) => t.key);
  let issues = done.flatMap((d) => d.issues.map((i) => classify({ ...i, stream: d.v1 ? 'v1' : 'tiles' })));
  issues.sort((a, b) => (a.stream === 'v1') - (b.stream === 'v1') || b.severity - a.severity || String(a.tile).localeCompare(String(b.tile)));
  const uniq = [];
  for (const i of issues) { // the same spot reported by two tiles (landmarks, borders)
    const ghost = i.kind === 'ghost-collider'; // found again on every page load: one defect, not several
    const s = uniq.find((o) => o.kind === i.kind && (ghost ? o.mesh === i.mesh : Math.hypot(o.x - i.x, o.z - i.z) < 5 && Math.abs(o.y - i.y) < 4));
    if (s) { if (s.stream !== i.stream) s.stream = 'both'; if (!ghost) s.count = (s.count || 1) + (i.count || 1); if (!s.shot && i.shot) s.shot = i.shot; continue; }
    uniq.push(i);
  }
  for (const i of uniq) if (i.stream === 'v1') i.severity = Math.max(1, i.severity - 10); // v1 = the fallback path (?stream=0)
  uniq.sort((a, b) => b.severity - a.severity || String(a.tile).localeCompare(String(b.tile)));
  const shot = (id) => (id ? `shots/${fileKey(id)}.jpg` : null);
  uniq.forEach((i, n) => { i.id = n + 1; i.shot = shot(i.shot); });
  const perf = done.flatMap((d) => d.perf.map(({ p95Ms, ...p }) => ({ ...p, maxMs: p.maxMs ?? p95Ms, stream: d.v1 ? 'v1' : 'tiles', shot: shot(p.shot) }))); // old "p95Ms" was the max
  const worst = [...perf].sort((a, b) => b.avgMs - a.avgMs).slice(0, 20);
  const count = {};
  for (const i of uniq) { const k = count[i.kind] || (count[i.kind] = { n: 0, max: 0 }); k.n++; k.max = Math.max(k.max, i.severity); }
  const q = (arr, f) => (arr.length ? [...arr].sort((a, b) => a - b)[Math.floor((arr.length - 1) * f)] : 0);
  const stats = { tilesDone: done.length, tilesPlanned: plan.length, failed, seconds: Math.round(done.reduce((s, d) => s + (d.stats?.s || 0), 0)), pushes: done.reduce((s, d) => s + (d.stats?.pushes || 0), 0), drops: done.reduce((s, d) => s + (d.stats?.drops || 0), 0), frameMs: { median: q(perf.map((p) => p.avgMs), 0.5), p90: q(perf.map((p) => p.avgMs), 0.9) }, cpuBusy: q(done.map((d) => d.stats?.cpuBusy || 0), 0.5) };
  const others = done.map((d) => d.stats?.cpuOther).filter((v) => v !== undefined && v !== null);
  stats.cpuOther = others.length ? q(others, 0.5) : null; // CPU of processes other than the flybot's own
  const load = stats.cpuOther === null ? 'other processes\' CPU not measured: read the ms as relative only'
    : `other processes' CPU median ${stats.cpuOther} %${stats.cpuOther > 25 ? ' (BUSY: rank views against each other only, do not read the ms as absolute)' : ''}`;
  writeAtomic(path.join(OUT, 'report.json'), JSON.stringify({ run: RUN, config: cfg, stats, issues: uniq, worstPerf: worst, perf }, null, 1));
  const md = [`# Flybot ${RUN}`, '', `q=${Q}, ${quick ? 'quick' : 'full'}, ${cfg.gpu || ''}, ${cfg.size?.join('x') || ''}`,
    `tiles ${done.length}/${plan.length} (${failed.length ? 'failed/not run: ' + failed.join(' ') : 'all done'}), ${stats.seconds} s of checks, ${stats.pushes} pushes, ${stats.drops} roof drops`,
    `frame interval ms (vsync 60, 1600x900 fixed): median ${stats.frameMs.median}, p90 ${stats.frameMs.p90}; ${load}`, '', '## Issues by kind', '| kind | spots | max severity |', '|---|---|---|',
    ...Object.entries(count).sort((a, b) => b[1].max - a[1].max).map(([k, v]) => `| ${k} | ${v.n} | ${v.max} |`),
    '', '## Top 30', '| # | sev | kind | tile | x y z | note | shot |', '|---|---|---|---|---|---|---|',
    ...uniq.slice(0, 30).map((i) => `| ${i.id} | ${i.severity} | ${i.kind} | ${i.tile} | ${i.x} ${i.y} ${i.z} | ${i.note}${i.count ? ' (x' + i.count + ')' : ''} | ${i.shot || ''} |`),
    '', '## Slowest 20 views', '| tile | view | avg ms | max ms | cpu ms | calls | Mtris | attached | other CPU % | shot |', '|---|---|---|---|---|---|---|---|---|---|',
    ...worst.map((p) => `| ${p.tile} | ${p.kind} ${p.name} (${p.x},${p.y},${p.z}) | ${p.avgMs} | ${p.maxMs} | ${p.cpuMs} | ${p.calls} | ${(p.tris / 1e6).toFixed(2)} | ${p.attached ?? '-'} | ${p.cpuOther ?? '-'} | ${p.shot} |`), ''];
  writeAtomic(path.join(OUT, 'summary.md'), md.join('\n'));
  // contact sheet: worst issues with a picture, a few per kind, then the slowest views
  const per = {}, sheet = [];
  for (const i of uniq) if (i.shot && sheet.length < 24 && (per[i.kind] = (per[i.kind] || 0) + 1) <= 6) sheet.push({ file: path.join(OUT, i.shot), label: `#${i.id} s${i.severity} ${i.kind} ${i.tile}: ${i.mesh || ''}` });
  for (const p of worst.slice(0, 6)) sheet.push({ file: path.join(OUT, p.shot), label: `slow ${p.avgMs} ms ${p.tile} ${p.kind} ${p.calls} calls` });
  writeAtomic(path.join(OUT, 'sheet.json'), JSON.stringify(sheet));
  const r = spawnSync(PY, ['-I', path.join(HERE, 'flybot_data.py'), 'sheet', path.join(OUT, 'sheet.json'), path.join(OUT, 'sheet.jpg')], { encoding: 'utf8' });
  if (r.status !== 0) console.log('contact sheet failed:', r.stderr?.slice(-400));
  console.log(`report: ${path.join(OUT, 'summary.md')} (${uniq.length} issues, ${done.length}/${plan.length} tiles)`);
}

if (opt.report) { report(); process.exit(0); }
let todo = pending();
if (!todo.length) { report(); process.exit(0); }
const v1 = !todo.some((t) => !t.v1); // stream tiles first, then the v1 pass (needs a reload with ?stream=0)
const batch = todo.filter((t) => !!t.v1 === v1).slice(0, Number(opt.batch || (v1 ? 9 : 24)));
console.log(`run ${RUN}: ${plan.length - todo.length}/${plan.length} done; this batch ${batch.length} ${v1 ? 'v1 cells' : 'tiles'}`);

// ---------------------------------------------------------------- road centre lines (from the tile build data)
const roadsPath = path.join(OUT, 'roads.json');
if (!fs.existsSync(roadsPath)) {
  const r = spawnSync(PY, [path.join(HERE, 'flybot_data.py'), 'roads', regionId, roadsPath], { encoding: 'utf8', cwd: ROOT });
  if (r.status !== 0) console.log('no road data (street checks reduced):', r.stderr?.slice(-300));
}
const roads = readJson(roadsPath, []);

// ---------------------------------------------------------------- server + Chrome
const [W, H] = String(opt.size || '1600x900').split('x').map(Number);
const serve = spawn(process.execPath, [path.join(WEB, 'serve.mjs'), String(opt.port || 8874)], { stdio: ['ignore', 'pipe', 'ignore'], windowsHide: true });
const PORT = 9400 + Math.floor(Math.random() * 90);
const CHROME = process.env.CHROME || [
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
  'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
].find((p) => fs.existsSync(p)) || 'chrome';
for (const d of (() => { try { return fs.readdirSync(os.tmpdir()); } catch { return []; } })()) { // profiles left by killed runs
  if (!/^hg-shot-fb-/.test(d)) continue;
  const p = path.join(os.tmpdir(), d);
  try { if (Date.now() - fs.statSync(p).mtimeMs > 3 * 3600e3) { fs.renameSync(p, p + '.del'); fs.rmSync(p + '.del', { recursive: true, force: true }); } } catch { /* in use */ }
}
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'hg-shot-fb-'));
let chrome = null, ws = null;
function cleanup() {
  try { ws?.close(); browser?.close(); } catch { /* ignore */ }
  if (chrome?.pid) try { spawnSync('taskkill', ['/F', '/T', '/PID', String(chrome.pid)], { windowsHide: true }); } catch { /* ignore */ }
  try { serve.kill(); } catch { /* ignore */ }
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch { /* ignore */ }
}
process.on('exit', cleanup);
for (const sig of ['SIGINT', 'SIGTERM']) process.on(sig, () => process.exit(130));

const logs = [];
let nextId = 1;
const pendingCalls = new Map();
function send(method, params = {}, timeout = 150000) {
  return new Promise((resolve, reject) => {
    const id = nextId++;
    const timer = setTimeout(() => { if (pendingCalls.delete(id)) reject(new Error(`timeout: ${method}`)); }, timeout);
    pendingCalls.set(id, { resolve, reject, timer });
    ws.send(JSON.stringify({ id, method, params }));
  });
}
async function evaluate(expr, timeout) {
  const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true }, timeout);
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result?.value;
}

const cpuTimes = () => os.cpus().reduce((a, c) => { const t = Object.values(c.times).reduce((x, y) => x + y, 0); return { idle: a.idle + c.times.idle, total: a.total + t }; }, { idle: 0, total: 0 });
// CPU seconds used so far by this run's own Chrome (all its processes), to tell its load from other programs'
let browser = null;
function chromeCpu() {
  return new Promise((resolve) => {
    if (!browser) { resolve(null); return; }
    const id = nextId++;
    const end = (v) => { clearTimeout(timer); browser.removeEventListener('message', on); resolve(v); };
    const on = (ev) => { const m = JSON.parse(ev.data); if (m.id === id) end(m.result ? m.result.processInfo.reduce((s, p) => s + p.cpuTime, 0) : null); };
    const timer = setTimeout(() => end(null), 5000);
    browser.addEventListener('message', on);
    browser.send(JSON.stringify({ id, method: 'SystemInfo.getProcessInfo' }));
  });
}
let code = 0, current = null;
try {
  const base = await new Promise((resolve, reject) => {
    let s = '';
    serve.stdout.on('data', (c) => { s += c; const m = s.match(/http:\/\/\S+\//); if (m) resolve(m[0]); });
    serve.on('exit', () => reject(new Error('server exited')));
    setTimeout(() => reject(new Error('server timeout')), 20000);
  });
  chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`, '--ignore-gpu-blocklist',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding', `--window-size=${W},${H}`, '--force-device-scale-factor=1', '--no-first-run', '--disable-extensions', 'about:blank'], { stdio: 'ignore' });
  let targets;
  for (let i = 0; i < 240; i++) {
    try { targets = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json(); if (targets.length) break; } catch { /* wait */ }
    await sleep(500);
  }
  ws = new WebSocket(targets.find((t) => t.type === 'page').webSocketDebuggerUrl);
  await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
  ws.onclose = () => { for (const [, p] of pendingCalls) { clearTimeout(p.timer); p.reject(new Error('Chrome connection closed')); } pendingCalls.clear(); };
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pendingCalls.has(m.id)) { const p = pendingCalls.get(m.id); pendingCalls.delete(m.id); clearTimeout(p.timer); m.error ? p.reject(new Error(m.error.message)) : p.resolve(m.result); return; }
    if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') logs.push(`console.error: ${m.params.args.map((a) => a.value ?? a.description).join(' ')}`);
    else if (m.method === 'Runtime.exceptionThrown') logs.push(`exception: ${m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text}`);
    else if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error') logs.push(`log.error: ${m.params.entry.text} ${m.params.entry.url || ''}`);
  };
  await send('Runtime.enable'); await send('Log.enable'); await send('Page.enable');
  try {
    const v = await (await fetch(`http://127.0.0.1:${PORT}/json/version`)).json();
    const s = new WebSocket(v.webSocketDebuggerUrl);
    await new Promise((r, j) => { s.onopen = r; s.onerror = j; });
    browser = s;
  } catch { /* cpuOther stays unknown */ }
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  const t0 = Date.now();
  await send('Page.navigate', { url: `${base}?autostart=1&dpr=1&q=${Q}&region=${regionId}${v1 ? '&stream=0' : ''}` }); // dpr=1: fixed resolution, no adaptive drop
  let ready = false;
  while (Date.now() - t0 < 420000) {
    ready = await evaluate('!!(window.__app && window.__app.ready)').catch(() => false);
    if (ready) break;
    await sleep(1000);
  }
  if (!ready) throw new Error('game did not become ready: ' + logs.slice(0, 5).join(' | '));
  await sleep(1500);
  const info = await evaluate(`import('/tools/flybot_page.js').then((m) => { window.__fb = m; return m.init(${JSON.stringify({ roads, quick, reach })}); })`, 240000);
  console.log(`ready in ${((Date.now() - t0) / 1000).toFixed(0)} s, q=${info.q}, stream=${info.stream}, ${info.gpu}`);
  writeAtomic(path.join(OUT, 'config.json'), JSON.stringify({ q: Q, quick, region: regionId, gpu: info.gpu, size: info.size, reach: reach.map(Math.round), tiles: opt.tiles || null }));
  const loadLogs = logs.splice(0);

  let first = true;
  for (const t of batch) {
    current = t.key;
    writeAtomic(tryPath(t.key), JSON.stringify({ n: tries(t.key).n + 1, s: SESSION }));
    const t1 = Date.now(), chrome0 = await chromeCpu(), node0 = process.cpuUsage(), cpu0 = cpuTimes();
    const res = await evaluate(`window.__fb.tile(${JSON.stringify(t)})`, 600000);
    for (const s of res.shots) writeAtomic(path.join(SHOTS, fileKey(s.id) + '.jpg'), Buffer.from(s.data.split(',')[1], 'base64'));
    delete res.shots;
    const cpu1 = cpuTimes(); // how loaded the whole machine was: frame times of a busy run are not comparable
    res.stats.cpuBusy = Math.round(100 * (1 - (cpu1.idle - cpu0.idle) / Math.max(1, cpu1.total - cpu0.total)));
    const node1 = process.cpuUsage(node0), chrome1 = await chromeCpu();
    const ownMs = chrome0 === null || chrome1 === null ? null : Math.max(0, chrome1 - chrome0) * 1000 + (node1.user + node1.system) / 1000;
    res.stats.cpuOther = ownMs === null ? null : Math.round(100 * Math.max(0, cpu1.total - cpu0.total - (cpu1.idle - cpu0.idle) - ownMs) / Math.max(1, cpu1.total - cpu0.total));
    for (const p of res.perf) { p.cpuBusy = res.stats.cpuBusy; p.cpuOther = res.stats.cpuOther; }
    // places.json 404 = expected: places.js tries the per-region file first
    const errs = [...new Set([...(first ? loadLogs : []), ...logs.splice(0)])].filter((e) => !/404.*assets\/places\//.test(e));
    first = false;
    for (const e of errs.slice(0, 5)) res.issues.push({ kind: 'console-error', severity: 55, x: (t.rect[0] + t.rect[2]) / 2, y: 0, z: (t.rect[1] + t.rect[3]) / 2, note: e.slice(0, 300), tile: t.key, metric: { n: errs.length } });
    writeAtomic(donePath(t.key), JSON.stringify(res));
    fs.rmSync(tryPath(t.key), { force: true });
    console.log(`${t.key}: ${res.issues.length} spots, ${res.perf.map((p) => p.avgMs).join('/')} ms, ${((Date.now() - t1) / 1000).toFixed(0)} s cpu ${res.stats.cpuBusy}% (others ${res.stats.cpuOther ?? '?'}%) ${JSON.stringify(res.stats.times)}`);
  }
  current = null;
  code = pending().length ? 3 : 0;
  if (!code) report();
} catch (e) {
  console.error(`flybot failed${current ? ' on ' + current : ''}:`, e.message || e);
  if (logs.length) console.error(logs.slice(-5).join('\n'));
  code = 2;
}
process.exit(code);

// Photo-match shots: load the game ONCE per quality, then for every view put the camera at an exact spot (no bird), wait for the tiles,
// and capture one PNG per grade variant. Views + variants are JSON; the grade is set live on the uniforms (no file edits needed to compare).
// Usage: node tools/photomatch.mjs --base=http://127.0.0.1:8765/ --q=high --views=views.json --out=_shots/photomatch/raw [--variants=v.json]
//        [--size=1600x900] [--settle=7] [--only=id1,id2] [--extra=&look=1]
// views.json: [{ "id": "dth", "x": .., "y": .., "z": .., "yaw": deg (0 = north, 90 = west, game convention), "pitch": deg, "fov": vertical deg }]
// variants.json: [{ "name": "cur" }, { "name": "t1", "grade": { "lift": 0.02, "contrast": 0.25, "wb": [1,1,1], "green": 0.3, "saturation": 1.05,
//                  "warm": 1, "vignette": 0.2 }, "ae": { "key": -2.4 }, "exposure": 1.0, "fogMul": 0.8 }]   (missing keys = game values)
// Always headless with the frame limit on (shared desktop GPU); one Chrome, closed at the end.
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const opt = Object.fromEntries(process.argv.slice(2).map((a) => { const [k, ...v] = a.replace(/^--/, '').split('='); return [k, v.length ? v.join('=') : true]; }));
const [W, H] = (opt.size || '1600x900').split('x').map(Number);
const PORT = 9300 + Math.floor(Math.random() * 90);
const views = JSON.parse(fs.readFileSync(opt.views, 'utf8')).filter((v) => !opt.only || opt.only.split(',').includes(v.id));
const variants = opt.variants ? JSON.parse(fs.readFileSync(opt.variants, 'utf8')) : [{ name: 'cur' }];
const q = opt.q || 'high', settle = Number(opt.settle || 7);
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
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'hg-pm-'));
const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`, '--ignore-gpu-blocklist',
  `--window-size=${W},${H}`, '--force-device-scale-factor=1', '--no-first-run', '--disable-extensions', 'about:blank'], { stdio: 'ignore' });
const dropProfile = () => { try { fs.rmSync(profile, { recursive: true, force: true }); } catch { /* ignore */ } };
process.on('exit', dropProfile);
for (const sig of ['SIGINT', 'SIGTERM']) process.on(sig, () => { try { spawnSync('taskkill', ['/F', '/T', '/PID', String(chrome.pid)]); } catch { /* ignore */ } dropProfile(); process.exit(130); });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let ws, nextId = 1;
const pending = new Map();
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = nextId++;
  pending.set(id, { resolve, reject });
  ws.send(JSON.stringify({ id, method, params }));
  setTimeout(() => { if (pending.has(id)) { pending.delete(id); reject(new Error(`timeout: ${method}`)); } }, 150000);
});
const evaluate = async (expr) => (await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true })).result?.value;

// In-page helpers: camera override on the player (bird frozen + hidden), grade variants on the live uniforms.
const HOOK = `(() => {
  const app = window.__app, P = app.player, S = app.stage, u = S.output.uniforms;
  const orig = { lift: u.uLift.value, contrast: u.uContrast.value, wb: u.uWB.value.toArray(), green: u.uGreen.value, saturation: u.uSat.value,
    warm: u.uWarm.value, vignette: u.uVignette.value, ae: { ...S.exposure.opts }, fogBase: S._fogBase };
  window.__pm = { cam: null, orig };
  P.update = () => {};
  const upd = P.updateCamera.bind(P);
  P.updateCamera = function (dt) {
    const c = window.__pm.cam; if (!c) return upd(dt);
    const cam = S.camera, yaw = c.yaw * Math.PI / 180, pit = c.pitch * Math.PI / 180;
    if (c.agl && !c.grounded) { // eye height above the street: ray from rayY (default 6 m, below the roofs) down; a cast from 60 m hit roofs
      const ry = c.rayY ?? 6, o = this.pos.clone().set(c.x, ry, c.z), d = o.clone().set(0, -1, 0);
      let h = app.world.raycast(o, d, ry + 40, this._rout), from = ry;
      if (!h) { o.y = 60; from = 60; h = app.world.raycast(o, d, 120, this._rout); } // street higher than rayY: fall back
      if (h) {
        c.y = from - h.distance + c.agl; c.grounded = true; window.__pm.groundY = from - h.distance;
        const up = app.world.raycast(o.set(c.x, c.y, c.z), d.set(0, 1, 0), 40, this._rout); // something above the eye = inside a building / under an awning
        window.__pm.over = up ? up.distance : -1;
      } else { // nothing to hit: over the lake (water is not a collider) or the tile is not loaded. Never leave y undefined (= NaN camera = black frame)
        const gb = app.world.groundBelow(c.x, 60, c.z, 0, 120, 0.6); // land (bridge deck) or water surface, whichever is higher
        const gy = gb ? gb.y : (app.world.overWater(c.x, c.z) ? app.world.waterY : 0);
        c.y = gy + c.agl; c.grounded = true; window.__pm.groundY = gy; window.__pm.over = -2; // -2 = fallback used
        console.warn('photomatch: no ground ray at', c.x, c.z, '-> fallback ground', gy, gb ? (gb.water ? '(water)' : '(land)') : '(none)');
      }
    }
    if (![c.x, c.y, c.z, yaw, pit, c.fov].every(Number.isFinite)) { window.__pm.bad = c.id; return upd(dt); } // invalid pose: keep the game camera, never NaN
    cam.position.set(c.x, c.y, c.z); this.pos.set(c.x, c.y, c.z);
    cam.lookAt(c.x - Math.sin(yaw) * Math.cos(pit), c.y + Math.sin(pit), c.z - Math.cos(yaw) * Math.cos(pit));
    if (Math.abs(cam.fov - c.fov) > 1e-3) { cam.fov = c.fov; cam.updateProjectionMatrix(); }
    S.adaptNear(c.y, 3); if (S.setEdgeFog) S.setEdgeFog(0); this.pigeon.root.visible = false;
  };
  window.__pmGrade = (v) => {
    const g = { ...orig, ...(v.grade || {}) };
    u.uLift.value = g.lift; u.uContrast.value = g.contrast; u.uWB.value.fromArray(g.wb); u.uGreen.value = g.green;
    u.uSat.value = g.saturation; u.uWarm.value = g.warm; u.uVignette.value = g.vignette;
    Object.assign(S.exposure.opts, orig.ae, v.ae || {});
    S.exposure.reset(v.exposure ?? orig.ae.base);
    S._fogBase = orig.fogBase * (v.fogMul ?? 1); S.scene.fog.density = S._fogBase;
  };
  return 'hooked';
})()`;

let code = 0;
try {
  let targets;
  for (let i = 0; i < 240; i++) { // 120 s: Chrome starts slowly while Blender runs
    try { targets = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json(); if (targets.length) break; } catch { /* wait */ }
    await sleep(500);
  }
  ws = new WebSocket(targets.find((t) => t.type === 'page').webSocketDebuggerUrl);
  await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
  ws.onmessage = (ev) => { const m = JSON.parse(ev.data); if (m.id && pending.has(m.id)) { const p = pending.get(m.id); pending.delete(m.id); m.error ? p.reject(new Error(m.error.message)) : p.resolve(m.result); } };
  await send('Runtime.enable'); await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  const v0 = views[0];
  const url = `${opt.base}?q=${q}&cam=fly&x=${v0.x}&y=${Number.isFinite(v0.y) ? v0.y : 30}&z=${v0.z}&yaw=${v0.yaw}&pitch=${v0.pitch}&autostart=1${opt.extra || ''}`;
  console.log('open', url);
  await send('Page.navigate', { url });
  const t0 = Date.now();
  while (Date.now() - t0 < 300000 && !(await evaluate('!!(window.__app && window.__app.ready)').catch(() => false))) await sleep(1000);
  console.log('ready after', ((Date.now() - t0) / 1000).toFixed(0), 's; errors:', await evaluate('JSON.stringify(window.__errors||[])'));
  console.log(await evaluate(HOOK));
  fs.mkdirSync(opt.out, { recursive: true });
  for (const v of views) {
    await evaluate(`window.__pm.cam = ${JSON.stringify(v)}; 1`);
    const t1 = Date.now();
    await sleep(2000);
    while (Date.now() - t1 < 90000 && !(await evaluate('!window.__app.stream || window.__app.stream.idle()'))) await sleep(1000);
    await sleep(settle * 1000); // eye adaptation + TAA history + late props
    for (const g of variants) {
      if (g.js) await evaluate(`(() => { ${g.js} })(); 1`); // optional in-page JS per variant (debug A/B, e.g. light_1224 bird shadow)
      await evaluate(`window.__pmGrade(${JSON.stringify(g)}); 1`);
      await sleep(4500);
      const shot = await send('Page.captureScreenshot', { format: 'png' });
      const file = path.join(opt.out, `${v.id}_${q}_${g.name}.png`);
      fs.writeFileSync(file, Buffer.from(shot.data, 'base64'));
      console.log('saved', file, 'groundY', await evaluate('String(window.__pm.groundY) + " over " + String(window.__pm.over) + (window.__pm.bad ? " BAD-POSE " + window.__pm.bad : "")'), 'ev', await evaluate('String(window.__app.stage.exposure.enabled) + " " + Number(window.__app.stage.exposure.ev).toFixed(3)'), 'idle-wait', ((Date.now() - t1) / 1000).toFixed(0), 's');
    }
  }
  console.log('page errors:', await evaluate('JSON.stringify(window.__errors || [])'));
} catch (e) {
  console.error('photomatch failed:', e);
  code = 1;
} finally {
  try { ws?.close(); } catch { /* ignore */ }
  chrome.kill();
  await sleep(500);
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch { /* ignore */ }
  process.exit(code);
}

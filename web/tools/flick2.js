// Flicker probe at several distances (eval for tools/flickrun.mjs; long: needs --cdpt). Camera pose is forced each frame (bird hidden),
// wind / grain / lake / grass frozen. Points: one tree cluster seen from ftd metres, NW building walls seen head-on from fwd metres.
// Each point is measured with every runtime switch in fsw (applied alone, then undone):
//   base, notaa, noao, nocs, frzsh (shadow map frozen after one update), noclouds, notrees
// Prints per point+switch: mean % pixels changed per frame, lag-2 %, hot = worst 40x24 cell %, LOD counts.
// fdump=<switch list> also returns PNG lines: the view (half size) and a heat map of how often each pixel changed (white = every frame).
// URL: fn frames (24), fth channel threshold (10), ftd tree distances (20,60,120,250), fwd wall distances (3,8,20), fnw walls (2), fsw, fdump.
(async () => {
  const a = window.__app; const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const P = new URLSearchParams(location.search);
  const N = Number(P.get('fn') || 24), TH = Number(P.get('fth') || 10);
  const TD = (P.get('ftd') || '20,60,120,250').split(',').filter(Boolean).map(Number);
  const WD = (P.get('fwd') || '3,8,20').split(',').filter(Boolean).map(Number);
  const NW = Number(P.get('fnw') || 2);
  const SW = (P.get('fsw') || 'base,notaa,noao,nocs,frzsh,noclouds,notrees').split(',');
  const DUMP = new Set((P.get('fdump') || 'base').split(','));
  const st = a.stage, cam = st.camera, V3 = cam.position.constructor;
  const idle = async () => { const w0 = performance.now(); while (performance.now() - w0 < 60000 && (a.streamHeld || (a.stream && !a.stream.idle()))) await sleep(250); };
  await idle(); await sleep(3000);
  const gl = st.renderer.getContext(); const W = gl.drawingBufferWidth, H = gl.drawingBufferHeight;
  const tm = await import(new URL('src/treemat.js', location.href).href); tm.windU.uWindDir.value.z = 0;
  if (a.grass?.setWind) a.grass.setWind(0);
  if (a.grass) { a.grass.update = () => {}; if (a.grass.time) a.grass.time.value = 0; }
  if (st.output?.uniforms?.uGrain) st.output.uniforms.uGrain.value = 0;
  if (a.lake) a.lake.update = () => {};

  let pose = null, hook = null;
  const orig = st.render.bind(st);
  st.render = () => {
    if (pose) { if (pose.v) { pose.p.add(pose.v); pose.t.add(pose.v); } cam.position.copy(pose.p); cam.up.set(0, 1, 0); cam.lookAt(pose.t); cam.updateMatrixWorld(); }
    if (a.player?.pigeon?.root) a.player.pigeon.root.visible = false;
    orig();
    if (hook) hook();
  };
  const down = new V3(0, -1, 0);
  const ground = (x, z) => { const h = a.world.raycast(new V3(x, 400, z), down, 800); return h ? h.point.y : 0; };
  async function goTo(p, t) {
    a.player.spawn({ x: p.x, y: p.y, z: p.z, yaw: Math.atan2(-(t.x - p.x), -(t.z - p.z)) });
    pose = { p: p.clone(), t: t.clone() };
    await sleep(500); await idle(); await sleep(3000); // stream + eye adaptation + TAA history
  }

  const cur = new Uint8Array(W * H * 4), prev = new Uint8Array(W * H * 4), pp = new Uint8Array(W * H * 4), freq = new Uint16Array(W * H);
  const GX = 40, GY = 24; let FLIPMAP = false;
  const tst = a.treeLayer?.userData.stats;
  function measure() {
    return new Promise((done) => {
      const grid = new Int32Array(GX * GY); const res = [], res2 = [], res3 = [], lods = new Set(); let got = 0, have = false; freq.fill(0);
      hook = () => {
        gl.bindFramebuffer(gl.FRAMEBUFFER, null);
        gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, cur);
        if (tst) lods.add(`${tst.lod0}/${tst.lodMid}/${tst.lod1}`);
        if (have) {
          let n = 0, n2 = 0, n3 = 0;
          for (let i = 0, p = 0; i < cur.length; i += 4, p++) {
            if (got > 1) { const L = cur[i] + 2 * cur[i + 1] + cur[i + 2], L1 = prev[i] + 2 * prev[i + 1] + prev[i + 2], L2 = pp[i] + 2 * pp[i + 1] + pp[i + 2], d1 = L - L1, d0 = L1 - L2; if ((d1 > 4 * TH && d0 < -4 * TH) || (d1 < -4 * TH && d0 > 4 * TH)) { n3++; if (FLIPMAP) freq[p]++; } }
            if (got > 1 && Math.max(Math.abs(cur[i] - pp[i]), Math.abs(cur[i + 1] - pp[i + 1]), Math.abs(cur[i + 2] - pp[i + 2])) > TH) n2++;
            if (Math.max(Math.abs(cur[i] - prev[i]), Math.abs(cur[i + 1] - prev[i + 1]), Math.abs(cur[i + 2] - prev[i + 2])) > TH) {
              n++; if (!FLIPMAP) freq[p]++; const x = p % W, y = (p / W) | 0; grid[Math.floor((H - 1 - y) / H * GY) * GX + Math.floor(x / W * GX)]++;
            }
          }
          res.push(n / (W * H) * 100); if (got > 1) { res2.push(n2 / (W * H) * 100); res3.push(n3 / (W * H) * 100); }
        }
        pp.set(prev); prev.set(cur); have = true;
        if (++got > N) {
          hook = null;
          const cell = (W / GX) * (H / GY) * N; let hot = 0, hc = 0;
          for (const g of grid) { const v = g / cell * 100; hot = Math.max(hot, v); if (v > 2) hc++; }
          const avg = (r) => r.reduce((s, v) => s + v, 0) / Math.max(1, r.length);
          done({ mean: avg(res), lag2: avg(res2), flip: avg(res3), hot, hc, lods: [...lods].slice(0, 3).join(' ') });
        }
      };
    });
  }
  async function png(name, heat) {
    const w = W >> 1, h = H >> 1, cv = new OffscreenCanvas(w, h), cx = cv.getContext('2d'), im = cx.createImageData(w, h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const sx = x * 2, sy = H - 1 - y * 2, di = (y * w + x) * 4;
      if (heat) { let m = 0; for (let k = 0; k < 4; k++) m = Math.max(m, freq[(sy - (k >> 1)) * W + sx + (k & 1)] || 0); const v = Math.min(255, m / N * 255 * 1.5); im.data[di] = v; im.data[di + 1] = v; im.data[di + 2] = v; }
      else { const si = (sy * W + sx) * 4; im.data[di] = cur[si]; im.data[di + 1] = cur[si + 1]; im.data[di + 2] = cur[si + 2]; }
      im.data[di + 3] = 255;
    }
    cx.putImageData(im, 0, 0);
    const b = await cv.convertToBlob({ type: 'image/png' }); const buf = new Uint8Array(await b.arrayBuffer());
    let bin = ''; for (let i = 0; i < buf.length; i += 8192) bin += String.fromCharCode(...buf.subarray(i, i + 8192));
    return `PNG:${name}:${btoa(bin)}`;
  }

  const fx = st.nearfx || {};
  const SWITCH = {
    base: null,
    notaa: () => { if (!fx.taa?.enabled) return null; fx.taa.enabled = false; return () => { fx.taa.enabled = true; fx.taa.reset = true; }; },
    noao: () => { if (!st.gtao?.enabled) return null; st.gtao.enabled = false; return () => { st.gtao.enabled = true; }; },
    nocs: () => { if (!fx.cs?.enabled) return null; fx.cs.enabled = false; return () => { fx.cs.enabled = true; }; },
    frzsh: () => { const sm = st.renderer.shadowMap; sm.autoUpdate = false; sm.needsUpdate = true; return () => { sm.autoUpdate = true; }; },
    noclouds: () => { if (st.params.get('clouds') === '0') return null; st.params.set('clouds', '0'); return () => st.params.delete('clouds'); },
    notrees: () => { if (!a.treeLayer) return null; a.treeLayer.visible = false; return () => { a.treeLayer.visible = true; }; },
  };
  const out = [`size ${W}x${H} q=${P.get('q')} frames ${N}`]; const pngs = [];
  async function runPoint(tag) {
    for (const s of SW) {
      // "m<switch>": same switch while the camera drifts sideways ~0.25 px/frame at the target; heat map = flips (up then down = sparkle)
      const mv = s.length > 1 && s[0] === 'm' && SWITCH[s.slice(1)] !== undefined, key = mv ? s.slice(1) : s;
      const f = SWITCH[key]; if (f === undefined) { out.push(`${tag} ${s}: unknown switch`); continue; }
      const undo = f ? f() : null;
      if (f && !undo) continue; // switch does not apply at this level
      const p0 = pose.p.clone(), t0 = pose.t.clone();
      if (mv) {
        const fw = t0.clone().sub(p0), dist = fw.length(); const right = new V3(-fw.z, 0, fw.x).normalize();
        pose.v = right.multiplyScalar(dist * 0.0004); FLIPMAP = true;
      }
      await sleep(key === 'base' && !mv ? 200 : 900);
      const r = await measure();
      out.push(`${tag} ${s}: mean ${r.mean.toFixed(3)}% lag2 ${r.lag2.toFixed(3)}% flip ${r.flip.toFixed(3)}% hot ${r.hot.toFixed(1)}% cells>2% ${r.hc} lod ${r.lods}`);
      if (DUMP.has(s)) { pngs.push(await png(`${tag}_${s}_view`, false)); pngs.push(await png(`${tag}_${s}_heat`, true)); }
      if (mv) { pose.v = null; FLIPMAP = false; pose.p.copy(p0); pose.t.copy(t0); await sleep(600); }
      if (undo) { undo(); await sleep(300); }
    }
  }

  // ---- trees: the densest cluster within 300 m of the start
  const start = cam.position.clone();
  const items = (a.treeLayer?.userData.debugItems?.() || []).filter((it) => Math.hypot(it.x - start.x, it.z - start.z) < 300);
  if (items.length && TD.length) {
    const sample = items.length > 500 ? items.filter((_, i) => i % Math.ceil(items.length / 500) === 0) : items;
    let best = sample[0], bn = -1;
    for (const c of sample) { let n = 0; for (const o of items) if (Math.hypot(o.x - c.x, o.z - c.z) < 25) n++; if (n > bn) { bn = n; best = c; } }
    const tc = new V3(best.x, best.y + best.cy, best.z);
    out.push(`tree cluster at ${best.x.toFixed(0)},${best.z.toFixed(0)} (${bn} trees within 25 m, h ${(best.cy * 2).toFixed(1)} m, r0 ${best.r0.toFixed(0)} m)`);
    for (const D of TD) {
      let pick = null, far = -1;
      for (let k = 0; k < 24; k++) {
        const th = k / 24 * Math.PI * 2, x = best.x + Math.cos(th) * D, z = best.z + Math.sin(th) * D;
        const p = new V3(x, Math.max(ground(x, z), best.y) + (D <= 60 ? 5 : D <= 120 ? 12 : 25), z);
        const dir = tc.clone().sub(p); const len = dir.length(); dir.normalize();
        const h = a.world.raycast(p, dir, Math.max(1, len - best.rad));
        const free = h ? h.distance : len;
        if (free > far) { far = free; pick = p; }
        if (!h) break;
      }
      await goTo(pick, tc);
      await runPoint(`T${D}`);
    }
  }
  // ---- walls: horizontal rays from the start, walls with free space in front
  const g0 = ground(start.x, start.z) + 5, walls = [];
  for (let k = 0; k < 36 && walls.length < NW; k++) {
    const th = k / 36 * Math.PI * 2, o = new V3(start.x, g0, start.z), dir = new V3(Math.cos(th), 0, Math.sin(th));
    const h = a.world.raycast(o, dir, 80);
    if (!h || Math.abs(h.normal.y) > 0.2) continue;
    const n = new V3(h.normal.x, 0, h.normal.z).normalize();
    if (n.dot(dir) > -0.7) continue; // head-on-ish only
    const back = a.world.raycast(h.point.clone().addScaledVector(n, 0.3), n, Math.max(...WD) + 2);
    if (back) continue;
    if (walls.some((w) => w.p.distanceTo(h.point) < 20)) continue;
    walls.push({ p: h.point.clone(), n, name: h.mesh?.name || '?' });
  }
  for (const [wi, w] of walls.entries()) {
    out.push(`wall ${wi} at ${w.p.x.toFixed(1)},${w.p.y.toFixed(1)},${w.p.z.toFixed(1)} mesh ${w.name}`);
    for (const D of WD) {
      const p = w.p.clone().addScaledVector(w.n, D); const t = w.p.clone().addScaledVector(w.n, -1); t.y -= 0.15 * D;
      await goTo(p, t);
      await runPoint(`W${wi}_${D}`);
    }
  }
  st.render = orig;
  return out.join('\n') + '\n' + pngs.join('\n');
})()

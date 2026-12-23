// Profiles tile attach while flying north over tile borders (same flight as selftest w1b-no-hitch-crossing-tiles). Run with shot.mjs --eval=@tools/attachprof.js.
// Records per frame: frame time, render() CPU time, GL upload bytes/ms (bufferData/bufferSubData/tex*), shader compiles; per attach slice / BVH build (stream.prof).
// Prints the worst frames with what ran in them, plus per-label maxima.
(async () => {
  const app = window.__app, st = app.stream, r = app.stage.renderer, gl = r.getContext();
  const sleep = (ms) => new Promise((res) => setTimeout(res, ms));
  const until = async (f, ms) => { const t0 = performance.now(); while (!f() && performance.now() - t0 < ms) await sleep(100); return f(); };
  const fr = { up: 0, upMs: 0, tex: 0, texMs: 0, sh: 0 };
  const wrap = (name, kind) => { const f = gl[name].bind(gl); gl[name] = (...a) => { const t = performance.now(); const out = f(...a); const ms = performance.now() - t;
    if (kind === 'buf') { const d = a[1]; fr.up += d?.byteLength ?? (typeof d === 'number' ? d : 0); fr.upMs += ms; } else if (kind === 'tex') { fr.tex++; fr.texMs += ms; } else fr.sh++; return out; }; };
  ['bufferData', 'bufferSubData'].forEach((n) => wrap(n, 'buf')); ['texImage2D', 'texSubImage2D', 'texStorage2D', 'compressedTexImage2D'].forEach((n) => wrap(n, 'tex')); wrap('linkProgram', 'sh');
  const render0 = r.render.bind(r); let rMs = 0;
  r.render = (s, c) => { const t = performance.now(); render0(s, c); rMs += performance.now() - t; };
  const frames = []; let last = 0, run = true;
  const loop = () => { const t = performance.now(); if (last) frames.push({ t: last, dt: t - last, rMs, ...fr }); last = t; rMs = 0; fr.up = 0; fr.upMs = 0; fr.tex = 0; fr.texMs = 0; fr.sh = 0; if (run) requestAnimationFrame(loop); };
  const sp = { x: 0, z: 330 }, player = app.player;
  st.prof = []; // attaches during the teleport + settle are profiled too (labels / maxima); the frame list starts with the flight
  player.spawn({ x: sp.x + 100, y: 40, z: -140, yaw: 0 }, 'fly'); player.cooldown = 99;
  await sleep(1500); await until(() => st.idle(), 60000); await sleep(800);
  last = performance.now(); requestAnimationFrame(loop);
  await sleep(300);
  app.input.keys.add('KeyW');
  await sleep(9000);
  app.input.keys.clear(); run = false; await sleep(100);
  const prof = st.prof; st.prof = null;
  const lbl = {}, top = [...prof].sort((a, b) => b.ms - a.ms).slice(0, 6).map((p) => `${p.k}:${p.key}:${p.l.slice(0, 30)}:${p.ms}${p.tris ? ':' + p.tris + 't' : ''}`);
  for (const p of prof) { const k = p.k + ':' + (p.k === 'bvh' ? p.l.replace(/_-?\d+_-?\d+/, '') : p.l); const o = lbl[k] ||= { n: 0, max: 0, sum: 0 }; o.n++; o.max = Math.max(o.max, p.ms); o.sum += p.ms; }
  for (const k in lbl) lbl[k].sum = +lbl[k].sum.toFixed(1);
  const worst = [...frames].sort((a, b) => b.dt - a.dt).slice(0, 8).map((f) => ({ dt: +f.dt.toFixed(1), render: +f.rMs.toFixed(1), upMB: +(f.up / 1048576).toFixed(2), upMs: +f.upMs.toFixed(1), tex: f.tex, texMs: +f.texMs.toFixed(1), link: f.sh,
    work: prof.filter((p) => p.t >= f.t && p.t < f.t + f.dt).map((p) => `${p.k}:${p.l.slice(0, 22)}:${p.ms}`).join(' ') }));
  const dts = frames.map((f) => f.dt).sort((a, b) => a - b);
  return JSON.stringify({ frames: frames.length, max: +dts[dts.length - 1].toFixed(1), p95: +dts[Math.floor(dts.length * 0.95)].toFixed(1), over50: dts.filter((d) => d > 50).length, flown: Math.round(-140 - player.pos.z),
    attachLog: st.log.slice(-12), labels: lbl, top, maxStep: st.stats.maxStepMs, maxBvh: st.stats.maxBvhMs, grows: st.batcher.stats.grows, worst, totalUpMB: +(frames.reduce((s, f) => s + f.up, 0) / 1048576).toFixed(1) });
})()

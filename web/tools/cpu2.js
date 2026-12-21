// CPU ms per frame of the main loop parts + frame time (after stream idle)
(async () => {
  const app = window.__app, st = app.stage; const sl = (ms) => new Promise((res) => setTimeout(res, ms));
  const t0 = performance.now();
  while (performance.now() - t0 < 40000 && (app.streamHeld || (app.stream && !app.stream.idle()))) await sl(200);
  await sl(4000);
  const acc = {}; const undo = [];
  const wrap = (obj, fn, key) => { if (!obj || !obj[fn]) return; const o = obj[fn]; obj[fn] = function (...a) { const t = performance.now(); const r = o.apply(this, a); const e = acc[key] || (acc[key] = { ms: 0, n: 0 }); e.ms += performance.now() - t; e.n++; return r; }; undo.push(() => { obj[fn] = o; }); };
  wrap(st, 'render', 'stage.render'); wrap(app.stream, 'update', 'stream.update'); wrap(app.near, 'update', 'near.update'); wrap(app.roofProps, 'update', 'roofProps.update'); wrap(st.renderer.shadowMap, 'render', 'shadowMap.render'); wrap(st.renderer, 'render', 'renderer.render');
  app.perfReset(); const f0 = app.frames; await sl(5000); const n = app.frames - f0; const d = app.perfRead(); undo.forEach((u) => u());
  const out = { fps: d.fps, avg: d.avgMs, p95: d.p95Ms, max: d.maxMs, dpr: st.renderer.getPixelRatio(), frames: n };
  for (const [k, e] of Object.entries(acc)) out[k] = +(e.ms / n).toFixed(2) + 'ms x' + (e.n / n).toFixed(1);
  return JSON.stringify(out);
})()

// per-pass draw-call profile: waits for stream idle, wraps composer passes / shadowMap / reflection, tallies visible+in-frustum meshes by class
(async () => {
  const app = window.__app, st = app.stage, r = st.renderer, gl = r.getContext();
  const sl = (ms) => new Promise((res) => setTimeout(res, ms));
  const t0 = performance.now();
  while (performance.now() - t0 < 40000 && (app.streamHeld || (app.stream && !app.stream.idle()))) await sl(200);
  await sl(3000);
  r.info.autoReset = false;
  const acc = {}; const wrap = (obj, fn, key) => { const o = obj[fn]; obj[fn] = function (...a) { gl.finish(); const t = performance.now(), c0 = r.info.render.calls, g0 = r.info.render.triangles; const res = o.apply(this, a); gl.finish(); const e = acc[key] || (acc[key] = { ms: 0, calls: 0, tris: 0 }); e.ms += performance.now() - t; e.calls += r.info.render.calls - c0; e.tris += r.info.render.triangles - g0; return res; }; return () => { obj[fn] = o; }; };
  const undo = [];
  if (st.composer) st.composer.passes.forEach((p, i) => { if (p.enabled) undo.push(wrap(p, 'render', `${i}:${p.constructor.name}`)); });
  undo.push(wrap(r.shadowMap, 'render', 'shadowMap'));
  if (app.lake?.high?.visible) undo.push(wrap(app.lake.high, 'onBeforeRender', 'reflect'));
  const f0 = app.frames; await sl(3000); const n = app.frames - f0; undo.forEach((u) => u());
  const out = { frames: n, pass: {} };
  for (const [k, a] of Object.entries(acc)) out.pass[k] = { ms: +(a.ms / n).toFixed(1), calls: Math.round(a.calls / n), kt: Math.round(a.tris / n / 1000) };
  r.info.autoReset = true;
  // class tally of visible meshes (parent chain visible)
  const cls = {}; const cam = st.camera;
  const T = {};
  st.scene.traverseVisible((o) => {
    if (!(o.isMesh || o.isInstancedMesh)) return;
    let k = o.name.replace(/-?\d+/g, '#').replace(/_#_#/g, '').replace(/_\d+$/, '');
    if (o.isInstancedMesh) k = 'INST:' + k;
    const e = cls[k] || (cls[k] = { n: 0, cast: 0, tris: 0 });
    e.n++; if (o.castShadow) e.cast++; const g = o.geometry; e.tris += (g.index ? g.index.count : g.attributes.position.count) / 3 * (o.isInstancedMesh ? o.count : 1);
  });
  out.cls = Object.entries(cls).sort((a, b) => b[1].n - a[1].n).slice(0, 22).map(([k, e]) => `${k}: n=${e.n} cast=${e.cast} kt=${Math.round(e.tris / 1000)}`);
  out.dpr = r.getPixelRatio(); out.tiles = app.stream ? app.stream.attached() : '-';
  return JSON.stringify(out);
})()

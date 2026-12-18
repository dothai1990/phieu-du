// Per-pass profile, run with: node tools/shot.mjs "<url>" out.png --eval=@tools/profile_eval.js
// Wraps composer passes, shadow map, water reflection with gl.finish() timers + renderer.info deltas, averages over ~3 s.
(async () => {
  const app = window.__app, st = app.stage, r = st.renderer, gl = r.getContext();
  r.info.autoReset = false;
  const acc = {}; let frames = 0;
  const add = (k, ms, info0) => {
    const a = acc[k] || (acc[k] = { ms: 0, calls: 0, tris: 0, n: 0 });
    a.ms += ms; a.n++;
    a.calls += r.info.render.calls - info0.calls; a.tris += r.info.render.triangles - info0.tris;
  };
  const wrap = (obj, fn, key) => {
    const orig = obj[fn];
    obj[fn] = function (...args) {
      gl.finish();
      const t = performance.now(), i0 = { calls: r.info.render.calls, tris: r.info.render.triangles };
      const res = orig.apply(this, args);
      gl.finish();
      add(key, performance.now() - t, i0);
      return res;
    };
    return () => { obj[fn] = orig; };
  };
  const undo = [];
  const comp = st.composer;
  if (comp) comp.passes.forEach((p, i) => { if (p.enabled) undo.push(wrap(p, 'render', `${i}:${p.constructor.name}`)); });
  undo.push(wrap(r.shadowMap, 'render', 'shadowMap'));
  if (app.lake?.high?.visible) undo.push(wrap(app.lake.high, 'onBeforeRender', 'waterReflect(total)'));
  const sceneInfo = () => { let meshes = 0, vis = 0; st.scene.traverse((o) => { if (o.isMesh) { meshes++; if (o.visible) vis++; } }); return { meshes, vis }; };
  const f0 = app.frames;
  await new Promise((res) => setTimeout(res, 3500));
  frames = app.frames - f0;
  undo.forEach((u) => u());
  const out = { frames, perFrame: {} };
  for (const [k, a] of Object.entries(acc)) out.perFrame[k] = { ms: +(a.ms / frames).toFixed(2), calls: +(a.calls / frames).toFixed(0), tris: +(a.tris / frames / 1000).toFixed(0) + 'k' };
  r.info.autoReset = true;
  out.programs = r.info.programs?.length; out.geometries = r.info.memory.geometries; out.textures = r.info.memory.textures;
  const tr = app.stage.scene.getObjectByName('TreeInstances_models')?.userData.stats;
  out.trees = tr ? { lod0: tr.lod0, lod1: tr.lod1, total: tr.total } : null;
  out.scene = sceneInfo();
  return JSON.stringify(out);
})()

// CPU split of player.update: node tools/shot.mjs "<url>" out.png --eval=@tools/cpu_eval.js
(async () => {
  const app = window.__app, p = app.player, w = app.world;
  const acc = {};
  const wrap = (obj, fn, key) => {
    const o = obj[fn];
    obj[fn] = function (...a) { const t = performance.now(); const r = o.apply(this, a); const a2 = acc[key] || (acc[key] = { ms: 0, n: 0, max: 0 }); const d = performance.now() - t; a2.ms += d; a2.n++; a2.max = Math.max(a2.max, d); return r; };
  };
  wrap(w, 'collideSphere', 'collideSphere'); wrap(w, 'raycast', 'raycast'); wrap(w, 'groundBelow', 'groundBelow'); wrap(w, 'overWater', 'overWater');
  wrap(p.pigeon, 'update', 'pigeon.update'); wrap(p, 'update', 'player.update'); wrap(p, 'updateCamera', 'updateCamera');
  const f0 = app.frames;
  await new Promise((r) => setTimeout(r, 3000));
  const fr = app.frames - f0;
  const out = { frames: fr, mode: p.mode, pos: p.pos.toArray().map((v) => +v.toFixed(1)), items: w.items.length, meshes: w.meshes.length };
  for (const [k, a] of Object.entries(acc)) out[k] = { perFrameMs: +(a.ms / fr).toFixed(2), calls: +(a.n / fr).toFixed(1), maxMs: +a.max.toFixed(1) };
  return JSON.stringify(out);
})()

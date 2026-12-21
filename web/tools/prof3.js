// draw-call tally by layer for meshes in the camera frustum (main pass) -- waits for stream idle first
(async () => {
  const app = window.__app, st = app.stage;
  const sl = (ms) => new Promise((res) => setTimeout(res, ms));
  const t0 = performance.now();
  while (performance.now() - t0 < 40000 && (app.streamHeld || (app.stream && !app.stream.idle()))) await sl(200);
  await sl(3000);
  const cam = st.camera; cam.updateMatrixWorld(true);
  const M = cam.projectionMatrix.clone().multiply(cam.matrixWorldInverse);
  const e = M.elements; const pl = [];
  const mk = (a, b, c, d) => { const l = Math.hypot(a, b, c); pl.push([a / l, b / l, c / l, d / l]); };
  mk(e[3] - e[0], e[7] - e[4], e[11] - e[8], e[15] - e[12]); mk(e[3] + e[0], e[7] + e[4], e[11] + e[8], e[15] + e[12]);
  mk(e[3] - e[1], e[7] - e[5], e[11] - e[9], e[15] - e[13]); mk(e[3] + e[1], e[7] + e[5], e[11] + e[9], e[15] + e[13]);
  mk(e[3] - e[2], e[7] - e[6], e[11] - e[10], e[15] - e[14]);
  const inF = (o) => { const g = o.geometry; if (o.isInstancedMesh) { if (!o.boundingSphere) o.computeBoundingSphere(); } else if (!g.boundingSphere) g.computeBoundingSphere(); const s = (o.isInstancedMesh ? o.boundingSphere : g.boundingSphere).clone().applyMatrix4(o.matrixWorld); for (const p of pl) if (p[0] * s.center.x + p[1] * s.center.y + p[2] * s.center.z + p[3] < -s.radius) return false; return true; };
  const cat = (o) => {
    let n = o.name, p = o.parent; const chain = []; while (p) { chain.push(p.name); p = p.parent; }
    const c = chain.join('/');
    if (/RoofProps/.test(c)) return 'roofprops';
    if (/NearDetail/.test(c)) return 'near';
    if (/Tree/i.test(c) || /Tree/i.test(n) || /_imp/.test(n)) return 'trees';
    if (/Grass/i.test(n) || /Grass/i.test(c)) return 'grass';
    if (/^BldgTile/.test(n)) return 'bldgTile:' + n.replace(/^BldgTile_-?\d+_-?\d+_/, '').replace(/_\d+$/, '');
    if (/^GroundTile/.test(n)) return 'groundTile:' + n.replace(/^GroundTile_-?\d+_-?\d+_/, '').replace(/_\d+$/, '');
    if (/^Detail/.test(n)) return 'detail';
    return 'other:' + n.slice(0, 18);
  };
  const R = {};
  st.scene.traverseVisible((o) => { if (!(o.isMesh || o.isInstancedMesh)) return; if (o.isInstancedMesh && o.count === 0) return; if (!inF(o)) return; const k = cat(o); const g = o.geometry; const tr = (g.index ? g.index.count : g.attributes.position.count) / 3 * (o.isInstancedMesh ? o.count : 1); const r = R[k] || (R[k] = { n: 0, kt: 0 }); r.n++; r.kt += tr / 1000; });
  let tot = 0; const rows = Object.entries(R).sort((a, b) => b[1].n - a[1].n).map(([k, v]) => { tot += v.n; return `${k}=${v.n}(${Math.round(v.kt)}k)`; });
  return JSON.stringify({ total: tot, tiles: app.stream ? app.stream.attached() : '-', cam: [Math.round(cam.position.x), Math.round(cam.position.z)], rows });
})()

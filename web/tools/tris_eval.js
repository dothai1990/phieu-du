// Per-category triangle/draw-call count of what the main camera draws now. Run: node tools/shot.mjs "<url>" "" --eval=@tools/tris_eval.js
(async () => {
  const app = window.__app, st = app.stage, cam = st.camera;
  await new Promise((r) => setTimeout(r, 1500));
  const THREE_ = Object.getPrototypeOf(cam.matrixWorldInverse).constructor; // Matrix4
  const fr = cam.projectionMatrix.clone().multiply(cam.matrixWorldInverse);
  const cat = {};
  const vis = (o) => { for (let n = o; n; n = n.parent) if (!n.visible) return false; return true; };
  const planes = [];
  const e = fr.elements;
  const mk = (a, b, c, d) => { const l = Math.hypot(a, b, c); return [a / l, b / l, c / l, d / l]; };
  planes.push(mk(e[3] - e[0], e[7] - e[4], e[11] - e[8], e[15] - e[12]), mk(e[3] + e[0], e[7] + e[4], e[11] + e[8], e[15] + e[12]),
    mk(e[3] + e[1], e[7] + e[5], e[11] + e[9], e[15] + e[13]), mk(e[3] - e[1], e[7] - e[5], e[11] - e[9], e[15] - e[13]),
    mk(e[3] - e[2], e[7] - e[6], e[11] - e[10], e[15] - e[14]), mk(e[3] + e[2], e[7] + e[6], e[11] + e[10], e[15] + e[14]));
  st.scene.traverse((o) => {
    if (!o.isMesh || !vis(o) || !o.geometry?.attributes?.position) return;
    const g = o.geometry;
    if (o.frustumCulled) {
      if (!g.boundingSphere) g.computeBoundingSphere();
      const c = g.boundingSphere.center.clone().applyMatrix4(o.matrixWorld), r = g.boundingSphere.radius * 1.0;
      if (planes.some((p) => p[0] * c.x + p[1] * c.y + p[2] * c.z + p[3] < -r * (o.matrixWorld.elements[0] > 1.5 ? 1 : 1))) return;
    }
    const n = (g.index ? g.index.count : g.attributes.position.count) / 3 * (g.isInstancedBufferGeometry ? g.instanceCount : o.isInstancedMesh ? o.count : 1);
    if (!n) return;
    let k = o.name.replace(/_-?\d+(_-?\d+)?/g, '_#').replace(/^([a-z]+)_v\d+/, '$1_v');
    k = k.replace(/_(\d+)$/, '').slice(0, 28);
    const a = cat[k] || (cat[k] = { calls: 0, tris: 0 });
    a.calls++; a.tris += n;
  });
  const arr = Object.entries(cat).sort((a, b) => b[1].tris - a[1].tris).slice(0, 18).map(([k, v]) => `${k}: ${v.calls}c ${(v.tris / 1000).toFixed(0)}k`);
  return arr.join('\n');
})()

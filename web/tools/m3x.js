// matrix eval + per-frame draw stats: settle 4 s, 5 s frame stats, then one frame with renderer.info summed over all passes
(async () => {
  const a = window.__app; const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const w0 = performance.now(); while (performance.now() - w0 < 60000 && (a.streamHeld || (a.stream && !a.stream.idle()))) await sleep(200); // stream idle first
  await sleep(4000); a.perfReset(); await sleep(5000); const d = a.perfRead();
  const inf = a.stage.renderer.info; inf.autoReset = false;
  inf.reset(); const f0 = a.frames; await sleep(1000); const nf = Math.max(1, a.frames - f0);
  const calls = Math.round(inf.render.calls / nf), tris = inf.render.triangles / nf; inf.autoReset = true;
  let vis = 0; a.stage.scene.traverseVisible((o) => { if (o.isMesh || o.isInstancedMesh) vis++; });
  const s = a.stream ? a.stream.info() : null;
  return JSON.stringify({ fps: d.fps, avg: d.avgMs, p95: d.p95Ms, max: d.maxMs, dpr: a.stage.renderer.getPixelRatio(), calls, ktris: Math.round(tris / 1000), meshes: vis, tiles: s ? s.attached : '-', gpuMB: s ? s.gpuMB : '-' });
})()

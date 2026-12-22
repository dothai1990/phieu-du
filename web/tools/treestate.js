// Probe (eval for shot.mjs): tree instance counts as the shadow pass sees them (state at the START of stage.render, i.e. before the
// controller runs) vs after the frame. Prints frames where visible tree meshes have instanceCount 0 at frame start.
(async () => {
  const a = window.__app; const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const w0 = performance.now(); while (performance.now() - w0 < 60000 && (a.streamHeld || (a.stream && !a.stream.idle()))) await sleep(200);
  await sleep(4000);
  const meshes = []; a.stage.scene.traverse((o) => { if (o.isMesh && /_(leaf|bark|imp|leafMid|barkMid)$/.test(o.name)) meshes.push(o); });
  const sum = () => { let vis = 0, cnt = 0; for (const m of meshes) { if (m.visible) { vis++; cnt += m.geometry.instanceCount; } } return [vis, cnt]; };
  const orig = a.stage.render.bind(a.stage); const rows = []; let n = 0;
  await new Promise((done) => {
    a.stage.render = () => { const s0 = sum(); orig(); const s1 = sum(); rows.push(`${s0.join('/')}->${s1.join('/')}`); if (++n >= 8) { a.stage.render = orig; done(); } };
  });
  return `meshes ${meshes.length}; visible/instances at frame start -> end:\n` + rows.join('\n');
})()

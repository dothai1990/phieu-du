// Flicker probe (eval for shot.mjs): still camera, N consecutive frames read back from the canvas, frame-to-frame diff.
// URL params: fn=<frames, default 40>, fth=<channel diff threshold, default 10>,
//   fx=<comma list of switches applied cumulatively, one measurement per step>: base, nowind, nograin, nolake, nograss, noao, nogod, nobloom, nodof, noaa
// Prints per step: % pixels changed per frame (mean/max), tree LOD counts seen; the last step also prints a 40x24 grid of change frequency
// ('.' <0.05 %, '-' <0.5, '+' <2, '#' <10, '@' more of the cell's pixels changed per frame).
(async () => {
  const a = window.__app; const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const P = new URLSearchParams(location.search);
  const N = Number(P.get('fn') || 40), TH = Number(P.get('fth') || 10);
  const steps = (P.get('fx') || 'base,nowind,nograin,nolake,nograss').split(',');
  const w0 = performance.now(); while (performance.now() - w0 < 60000 && (a.streamHeld || (a.stream && !a.stream.idle()))) await sleep(200);
  await sleep(5000);
  const gl = a.stage.renderer.getContext(); const W = gl.drawingBufferWidth, H = gl.drawingBufferHeight;
  const cur = new Uint8Array(W * H * 4), prev = new Uint8Array(W * H * 4), pp = new Uint8Array(W * H * 4);
  const GX = 40, GY = 24;
  const st = a.treeLayer?.userData.stats;
  const origRender = a.stage.render.bind(a.stage);
  async function measure() {
    const grid = new Int32Array(GX * GY); const res = [], res2 = []; const lods = []; const camp = new Set(); let got = 0, have = false;
    await new Promise((done) => {
      a.stage.render = () => {
        origRender();
        gl.bindFramebuffer(gl.FRAMEBUFFER, null);
        gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, cur);
        lods.push(st ? `${st.lod0}/${st.lodMid}/${st.lod1}` : '-');
        const c = a.stage.camera.position; camp.add(`${c.x.toFixed(3)},${c.y.toFixed(3)},${c.z.toFixed(3)}`);
        if (have) {
          let n = 0, n2 = 0;
          for (let i = 0; i < cur.length; i += 4) {
            if (got > 1 && Math.max(Math.abs(cur[i] - pp[i]), Math.abs(cur[i + 1] - pp[i + 1]), Math.abs(cur[i + 2] - pp[i + 2])) > TH) n2++;
            const d = Math.max(Math.abs(cur[i] - prev[i]), Math.abs(cur[i + 1] - prev[i + 1]), Math.abs(cur[i + 2] - prev[i + 2]));
            if (d > TH) { n++; const p = i >> 2, x = p % W, y = (p / W) | 0; grid[Math.floor((H - 1 - y) / H * GY) * GX + Math.floor(x / W * GX)]++; }
          }
          res.push(n / (W * H) * 100); res2.push(n2 / (W * H) * 100);
        }
        pp.set(prev); prev.set(cur); have = true;
        if (++got > N) { a.stage.render = origRender; done(); }
      };
    });
    const mean2 = res2.reduce((s, v) => s + v, 0) / res2.length; const mean = res.reduce((s, v) => s + v, 0) / res.length, mx = Math.max(...res);
    let map = '';
    for (let y = 0; y < GY; y++) { for (let x = 0; x < GX; x++) { const v = grid[y * GX + x] / (N * (W / GX) * (H / GY)) * 100; map += v < 0.05 ? '.' : v < 0.5 ? '-' : v < 2 ? '+' : v < 10 ? '#' : '@'; } map += '\n'; }
    const uniq = [...new Set(lods)];
    return { mean, mean2, mx, lods: uniq.length + ':' + uniq.slice(0, 4).join(' '), cams: camp.size, map };
  }
  async function dumpPng() {
    // amplified |frame N - frame N-2| (x6) of the last frames as a PNG data url
    const cv = new OffscreenCanvas(W, H), cx = cv.getContext('2d'), im = cx.createImageData(W, H);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const si = ((H - 1 - y) * W + x) * 4, di = (y * W + x) * 4;
      for (let k = 0; k < 3; k++) im.data[di + k] = Math.min(255, Math.abs(cur[si + k] - pp[si + k]) * 6);
      im.data[di + 3] = 255;
    }
    cx.putImageData(im, 0, 0);
    const b = await cv.convertToBlob({ type: 'image/png' }); const buf = new Uint8Array(await b.arrayBuffer());
    let bin = ''; for (let i = 0; i < buf.length; i += 8192) bin += String.fromCharCode(...buf.subarray(i, i + 8192));
    return '\nPNG:' + btoa(bin);
  }
  let png = '';
  const out = [];
  let last = null;
  for (const s of steps) {
    if (s === 'nowind') { const m = await import(new URL('src/treemat.js', location.href).href); m.windU.uWindDir.value.z = 0; if (a.grass?.setWind) a.grass.setWind(0); }
    if (s === 'nograin' && a.stage.output) a.stage.output.uniforms.uGrain.value = 0;
    if (s === 'nolake' && a.lake) a.lake.update = () => {};
    if (s === 'nograss' && a.grass) { a.grass.update = () => {}; a.grass.time.value = 0; }
    if (s === 'swapfix') { const c = a.stage.composer, r0 = c.render.bind(c); c.render = (d) => { r0(d); c.swapBuffers(); }; }
    if (s === 'noao') a.stage.gtao.enabled = false;
    if (s === 'nogod') a.stage.godrays.enabled = false;
    if (s === 'nobloom') a.stage.bloom.enabled = false;
    if (s === 'nodof') a.stage.dof.enabled = false;
    if (s === 'noaa') { a.stage.fxaa.enabled = false; a.stage.smaa.enabled = false; }
    await sleep(1200);
    last = await measure();
    if (P.get('dump') === s) png = await dumpPng();
    out.push(`${s}: mean ${last.mean.toFixed(4)}% (lag2 ${last.mean2.toFixed(4)}%) max ${last.mx.toFixed(4)}% lod0/mid/imp ${last.lods} cams ${last.cams}`);
  }
  return out.join('\n') + '\n' + last.map + png;
})()

// ?prof=1 (2026-12-31 maxperf): small overlay with GPU ms per render pass (EXT_disjoint_timer_query_webgl2; CPU ms of each pass when the
// browser has no GPU timer), frame interval, draw calls, triangles, drawing-buffer size, DPR and quality, plus a "Chép" button that copies
// one text block (what a player pastes back to us). Loaded by main.js only with ?prof=1, so it costs nothing otherwise.
// How: methods are wrapped at install (stage.render, shadowMap.render split per light, the lake mirror, every composer pass). Timer queries
// cannot nest, so a section that starts inside another ends the outer query and restarts it afterwards: each label gets its OWN time
// (exclusive), e.g. "main" = scene draw without the shadow maps and mirror that three draws inside it. app.profRead() returns the numbers.
const VI = { shadow1: 'Bóng 1', shadow2: 'Bóng 2', shadow3: 'Bóng 3', shadow4: 'Bóng 4', shadow: 'Bóng', mirror: 'Gương hồ', main: 'Cảnh',
  ao: 'AO', contact: 'Bóng tiếp xúc', taa: 'TAA', aa: 'Khử răng cưa', godrays: 'Tia nắng', dof: 'Nhoè sâu', bloom: 'Bloom',
  exposure: 'Phơi sáng', post: 'Màu cuối', other: 'Khác' };
const QV = { low: 'Thấp', high: 'Cao', max: 'Tối đa', phone: 'Điện thoại' };

export function installProf(app) {
  const st = app.stage, r = st.renderer, gl = r.getContext(), info = r.info;
  if (st._prof) return st._prof;
  const ext = gl.getExtension('EXT_disjoint_timer_query_webgl2'), TE = ext?.TIME_ELAPSED_EXT;
  info.autoReset = false; // the composer calls renderer.render per pass: count the whole frame (reset in the stage.render wrapper)
  if (st._gpuT) st._gpuT.paused = true; // one timer query at a time: dynres gets its frame time from here

  const free = [], pending = [], stack = [];
  let seg = null, frame = 0, win = newWin(), last = null, tPrev = 0, frameRes = { f: -1, ms: 0 };
  function newWin() { return { t0: performance.now(), frames: 0, gpuFrames: new Set(), gpu: {}, cpu: {}, calls: {}, tris: {}, fi: 0, fiN: 0, cpuR: 0, callsF: 0, trisF: 0 }; }
  const add = (o, k, v) => { o[k] = (o[k] || 0) + v; };

  function start(label) {
    seg = { label, t: performance.now(), c: info.render.calls, tr: info.render.triangles, q: null, f: frame };
    if (ext && pending.length < 400) { seg.q = free.pop() || gl.createQuery(); gl.beginQuery(TE, seg.q); } // cap: results that never arrive
  }
  function end() {
    if (!seg) return;
    if (seg.q) { gl.endQuery(TE); pending.push(seg); }
    add(win.cpu, seg.label, performance.now() - seg.t); add(win.calls, seg.label, info.render.calls - seg.c); add(win.tris, seg.label, info.render.triangles - seg.tr);
    seg = null;
  }
  const push = (label) => { end(); stack.push(label); start(label); };
  const pop = () => { end(); stack.pop(); if (stack.length) start(stack[stack.length - 1]); };
  function wrap(obj, key, label) {
    const f = obj[key];
    if (!f || f.__prof) return;
    const w = function (...a) { push(label); try { return f.apply(this, a); } finally { pop(); } };
    w.__prof = true; w.__orig = f; obj[key] = w;
  }

  function poll() {
    if (!ext) return;
    if (gl.getParameter(ext.GPU_DISJOINT_EXT)) { for (const s of pending) free.push(s.q); pending.length = 0; return; }
    while (pending.length && gl.getQueryParameter(pending[0].q, gl.QUERY_RESULT_AVAILABLE)) {
      const s = pending.shift(), ms = gl.getQueryParameter(s.q, gl.QUERY_RESULT) / 1e6;
      free.push(s.q);
      add(win.gpu, s.label, ms); win.gpuFrames.add(s.f);
      if (s.f !== frameRes.f) { if (frameRes.f >= 0 && st._gpuT) st._gpuT.ms = frameRes.ms; frameRes = { f: s.f, ms: 0 }; }
      frameRes.ms += ms;
    }
  }

  function passLabel(p) {
    const fx = st.nearfx || {};
    if (p === st.gtao) return 'ao'; if (p === st.godrays) return 'godrays'; if (p === st.dof) return 'dof'; if (p === st.bloom) return 'bloom';
    if (p === st.exposure) return 'exposure'; if (p === st.output) return 'post'; if (p === st.fxaa || p === st.smaa) return 'aa';
    if (p === fx.cs) return 'contact'; if (p === fx.taa) return 'taa'; if (p.constructor?.name === 'RenderPass') return 'main';
    return (p.constructor?.name || 'pass').replace(/Pass$/, '').toLowerCase();
  }
  function hookLate() { // passes / lake mesh that appear or get rebuilt after install
    for (const p of st.composer?.passes || []) wrap(p, 'render', passLabel(p));
    const w = app.lake?.high;
    if (w && w.onBeforeRender && !w.onBeforeRender.__prof) wrap(w, 'onBeforeRender', 'mirror');
  }

  // shadow maps: one call per light so each CSM cascade gets its own time (same rules three applies inside render)
  const sm = r.shadowMap, smRender = sm.render;
  sm.render = function (lights, scene, camera) {
    if (this.enabled === false || (this.autoUpdate === false && this.needsUpdate === false) || !lights.length) return smRender.call(this, lights, scene, camera);
    const nu = this.needsUpdate, cl = st.csmSun?.csm?.lights || [];
    for (const l of lights) {
      if (!l.shadow || (l.shadow.autoUpdate === false && l.shadow.needsUpdate === false)) continue;
      const i = cl.indexOf(l);
      this.needsUpdate = nu;
      push(i >= 0 ? 'shadow' + (i + 1) : 'shadow');
      try { smRender.call(this, [l], scene, camera); } finally { pop(); }
    }
    this.needsUpdate = false;
  };

  const stRender = st.render;
  st.render = function () {
    const t = performance.now();
    if (tPrev) { win.fi += Math.min(t - tPrev, 200); win.fiN++; }
    tPrev = t;
    poll(); hookLate();
    info.reset(); frame++;
    push('other');
    try { stRender.call(this); } finally {
      pop();
      win.frames++; win.cpuR += performance.now() - t; win.callsF += info.render.calls; win.trisF += info.render.triangles;
      if (t - win.t0 > 1000) { last = summary(win); win = newWin(); draw(); }
    }
  };

  function summary(w) {
    const n = Math.max(1, w.frames), gN = Math.max(1, w.gpuFrames.size), src = ext && w.gpuFrames.size ? w.gpu : w.cpu, div = src === w.gpu ? gN : n;
    const keys = Object.keys(VI).filter((k) => src[k] != null || w.calls[k]);
    for (const k of Object.keys(src)) if (!keys.includes(k)) keys.push(k);
    const pass = keys.map((k) => ({ k, ms: +((src[k] || 0) / div).toFixed(2), calls: Math.round((w.calls[k] || 0) / n) }));
    const bw = r.domElement.width, bh = r.domElement.height;
    return {
      timer: src === w.gpu ? 'gpu' : 'cpu', pass, sum: +pass.reduce((a, p) => a + p.ms, 0).toFixed(1),
      frameMs: +(w.fi / Math.max(1, w.fiN)).toFixed(1), fps: +(1000 * w.fiN / Math.max(1, w.fi)).toFixed(1), cpuRender: +(w.cpuR / n).toFixed(1),
      calls: Math.round(w.callsF / n), mtris: +(w.trisF / n / 1e6).toFixed(2), buf: [bw, bh], mp: +(bw * bh / 1e6).toFixed(2),
      dpr: window.devicePixelRatio || 1, pr: +r.getPixelRatio().toFixed(3), scale: st._dyn ? st._dynS : null, win: [window.innerWidth, window.innerHeight],
      q: st.quality, gpu: app.glRenderer || '?', dyn: st.dynInfo || null,
    };
  }

  function text(s) {
    if (!s) return 'prof: chưa có số';
    const L = [`Phiêu Du prof ${new Date().toISOString().slice(0, 19)}`, `gpu: ${s.gpu}`, `url: ${location.search}`,
      `q=${s.q} dpr=${s.dpr} pr=${s.pr} scale=${s.scale ?? '-'} buffer=${s.buf[0]}x${s.buf[1]} (${s.mp} MP) window=${s.win[0]}x${s.win[1]}`,
      `frame ${s.frameMs} ms (${s.fps} fps) cpuRender ${s.cpuRender} ms ${s.timer}Sum ${s.sum} ms calls ${s.calls} tris ${s.mtris} M`,
      `pass (${s.timer} ms, calls):`, ...s.pass.map((p) => `  ${p.k} ${p.ms} ${p.calls}`)];
    if (s.dyn) L.push(`dynres s=${s.dyn.s} interval=${s.dyn.fi} gpu=${s.dyn.gpu}`);
    return L.join('\n');
  }

  // overlay (plain Vietnamese, short)
  const box = document.createElement('div'); box.id = 'hg-prof';
  box.style.cssText = 'position:fixed;top:8px;right:8px;z-index:9999;background:rgba(0,0,0,.66);color:#fff;font:12px/1.35 monospace;padding:6px 8px;border-radius:6px;white-space:pre;pointer-events:none;max-height:90vh;overflow:auto';
  const pre = document.createElement('div');
  const btn = document.createElement('button');
  btn.textContent = 'Chép';
  btn.style.cssText = 'pointer-events:auto;margin-top:4px;font:12px sans-serif;padding:2px 10px;cursor:pointer';
  btn.onclick = async (e) => {
    e.stopPropagation();
    const t = text(last);
    try { await navigator.clipboard.writeText(t); } catch (err) {
      const ta = document.createElement('textarea'); ta.value = t; document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); } catch (e2) { /* nothing more to try */ } ta.remove();
    }
    btn.textContent = 'Đã chép'; setTimeout(() => { btn.textContent = 'Chép'; }, 1500);
  };
  box.append(pre, btn);
  document.body.appendChild(box);
  function draw() {
    const s = last;
    const head = [`${QV[s.q] || s.q} · ${s.buf[0]}×${s.buf[1]} · DPR ${s.dpr}${s.scale != null ? ' · tỉ lệ ' + s.scale.toFixed(2) : ''}`,
      `${s.fps} khung/giây · ${s.frameMs} ms · CPU vẽ ${s.cpuRender} ms`, `Lượt vẽ ${s.calls} · tam giác ${s.mtris} tr`,
      s.timer === 'gpu' ? `GPU ms (tổng ${s.sum})` : 'CPU ms (máy không đo được GPU)'];
    pre.textContent = head.concat(s.pass.filter((p) => p.ms >= 0.05 || p.calls).map((p) => `${(VI[p.k] || p.k).padEnd(14)}${p.ms.toFixed(2).padStart(6)}  ${String(p.calls).padStart(5)}`)).join('\n');
  }

  const api = { read: () => last, text: () => text(last), ext: !!ext };
  app.profRead = api.read; app.profText = api.text;
  st._prof = api;
  return api;
}

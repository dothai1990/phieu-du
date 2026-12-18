// settle 4 s after ready (first-use driver work), then 5 s of frame stats -> compact JSON
(async () => { const a = window.__app; await new Promise((r) => setTimeout(r, 4000)); a.perfReset(); await new Promise((r) => setTimeout(r, 5000)); const d = a.perfRead(); return JSON.stringify({ fps: d.fps, avg: d.avgMs, p95: d.p95Ms, max: d.maxMs, dpr: a.stage.renderer.getPixelRatio() }); })()

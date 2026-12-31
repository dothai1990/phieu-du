// "Nhìn gần không giả" (2026-12-23): contact shadows + TAA for Cao / Tối đa, plugged into the stage's composer from outside.
// installNearFx(stage) once after the composer exists; it follows stage.setQuality through stage.onQuality.
// Per-level knobs: CFG.quality.<q>.contactShadows / .taa (objects, { on: false } to switch off); missing keys use NEAR_DEFAULTS below.
// URL: ?cs=0|1 contact shadows, ?taa=0|1 TAA (0 = back to SMAA/FXAA of the level), ?taasharp=<0..1> sharpen, ?nearfx=0 = not installed at all.
import { ContactShadowPass } from './contactshadow.js';
import { TAAPass } from './taa.js';

export const NEAR_DEFAULTS = {
  low: { contactShadows: { on: false }, taa: { on: false } },
  high: {
    contactShadows: { on: true, steps: 12, dist: 0.5, thick: 0.14, strength: 0.5, fade: 35, scale: 0.75 },
    taa: { on: true, alpha: 0.9, alphaMove: 0.8, moveRef: 12, sharpen: 0.25, jitter: 1 },
  },
  max: {
    contactShadows: { on: true, steps: 16, dist: 0.6, thick: 0.14, strength: 0.55, fade: 60, scale: 1 },
    taa: { on: true, alpha: 0.92, alphaMove: 0.82, moveRef: 12, sharpen: 0.3, jitter: 1 },
  },
};

function knobs(q, cfg, key, flag, P) {
  const o = { ...(NEAR_DEFAULTS[q] || NEAR_DEFAULTS.low)[key], ...(cfg?.[key] || {}) };
  if (P.has(flag)) o.on = P.get(flag) !== '0';
  return o.on ? { ...NEAR_DEFAULTS.high[key], ...o } : o; // ?cs=1 at Thấp borrows the Cao numbers
}

export function installNearFx(stage) {
  const comp = stage.composer;
  if (!comp || stage.nearfx) return stage.nearfx || null;
  if (stage.params.get('nearfx') === '0') return null; // ?nearfx=0: not installed at all (bisecting)
  const P = stage.params, depth = comp.renderTarget2.depthTexture;
  const fx = { cs: null, taa: null };
  stage.nearfx = fx;

  const insertAfter = (pass, ref) => { const i = comp.passes.indexOf(ref); comp.insertPass(pass, i < 0 ? comp.passes.length : i + 1); };
  const insertBefore = (pass, ref) => { const i = comp.passes.indexOf(ref); comp.insertPass(pass, i < 0 ? comp.passes.length : i); };

  stage.onQuality((q, cfg) => {
    const cs = knobs(q, cfg, 'contactShadows', 'cs', P);
    if (cs.on && !fx.cs) { fx.cs = new ContactShadowPass(depth, stage.camera, stage.sunDir, cs); insertAfter(fx.cs, stage.gtao); }
    if (fx.cs) { fx.cs.enabled = !!cs.on; if (cs.on) fx.cs.setOptions(cs); }

    const ta = knobs(q, cfg, 'taa', 'taa', P);
    if (P.has('taasharp')) ta.sharpen = parseFloat(P.get('taasharp')) || 0;
    if (ta.on && !fx.taa) { fx.taa = new TAAPass(depth, stage.camera, ta); fx.taa.keepOnResize = P.get('taakeep') !== '0'; insertBefore(fx.taa, stage.bloom); }
    if (fx.taa) {
      if (ta.on && !fx.taa.enabled) fx.taa.reset = true;
      fx.taa.enabled = !!ta.on;
      if (ta.on) fx.taa.setOptions(ta);
    }
    if (ta.on) { stage.fxaa.enabled = false; stage.smaa.enabled = false; } // TAA replaces the edge AA of the level
  });

  // jitter the camera around the whole frame (scene, AO, water mirror see the same shifted projection)
  const render = comp.render.bind(comp);
  comp.render = (dt) => {
    const t = fx.taa && fx.taa.enabled ? fx.taa : null;
    if (t) t.beginFrame();
    try { render(dt); } finally { if (t) t.endFrame(); }
  };
  return fx;
}

// "Nhìn gần không giả" (2026-12-23): close-range photo detail for walls (buildingmat.js) and ground (groundmat.js).
// One texture-array pair (web/assets/walldetail/, ambientCG CC0, built by web/tools/walldetail_pack.py):
//   uWDA = albedo (sRGB, high-passed), uWDN = (normal x, normal y, roughness). Layers: 0 plaster, 1 painted plaster (peeling),
//   2 brick, 3 concrete, 4 tile cladding, 5 asphalt. Sampled with hex-tile blending (3 taps, random offset per hex cell) so the
//   repeat does not show; full within uWDD.x m of the eye, gone past uWDD.y. Loaded lazily when quality >= Cao (512 px; Tối đa
//   1024 px). Thấp never loads it: only the cheap ALU part (sun-fade, glass pane tilt) runs there. ?wd=0 turns everything off.
import * as THREE from 'three';
import { wantedQuality } from './config.js';

const Q = new URLSearchParams(location.search);
const OFF = Q.get('wd') === '0';
// Photo part (texture arrays, hex sampling) compiled in only when the start quality is Cao/Tối đa (?wd=1 forces it): Thấp never samples
// it, and the dead code cost ~shader compile time on every wall/ground program. Switching Thấp -> Cao in game needs a reload for it.
const PHOTO = !OFF && (Q.get('wd') === '1' || wantedQuality() !== 'low');
const BASE = 'assets/walldetail/';
const LAYERS = 6;

export const WD = {
  uniforms: {
    uWDA: { value: null }, uWDN: { value: null },
    uWDOn: { value: 0 },                                         // 1 once the arrays are on the GPU (and quality >= Cao)
    uWDD: { value: new THREE.Vector2(Q.has('wdn') ? +Q.get('wdn') : 12, Q.has('wdf') ? +Q.get('wdf') : 26) }, // full detail .. none (m)
    uWDK: { value: Q.has('wdk') ? +Q.get('wdk') : 1 },           // overall strength (A/B)
    uWDX: { value: OFF ? 0 : 1 },                                // cheap ALU part (sun-fade, glass) on/off
    uWDS: { value: [1.6, 1.6, 1.4, 2.0, 1.2, 2.5] },             // metres per tile (meta.json overrides)
    uWDM: { value: Array.from({ length: LAYERS }, () => new THREE.Vector3(0.3, 0.3, 0.3)) }, // mean linear albedo per layer
  },
  size: 0, want: 0, token: 0,
};

async function loadArrays(size) {
  const tok = ++WD.token;
  const img = (n) => new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = rej; i.src = BASE + n; });
  const [meta, a, n] = await Promise.all([fetch(BASE + 'meta.json').then((r) => r.json()), img(`alb_${size}.jpg`), img(`nr_${size}.jpg`)]);
  if (tok !== WD.token) return;                                  // a newer request (quality changed) wins
  const toArray = (im, srgb) => {
    const c = document.createElement('canvas'); c.width = im.width; c.height = im.height;
    const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(im, 0, 0);
    const layers = Math.round(im.height / im.width);
    const t = new THREE.DataArrayTexture(new Uint8Array(g.getImageData(0, 0, im.width, im.height).data.buffer), im.width, im.width, layers);
    t.format = THREE.RGBAFormat; t.type = THREE.UnsignedByteType;
    t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter;
    t.generateMipmaps = true; t.anisotropy = 8; t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    t.needsUpdate = true;
    return t;
  };
  const u = WD.uniforms;
  u.uWDA.value?.dispose(); u.uWDN.value?.dispose();
  u.uWDA.value = toArray(a, true); u.uWDN.value = toArray(n, false);
  meta.layers.forEach((l, i) => { if (i < LAYERS) { u.uWDS.value[i] = l.metres; u.uWDM.value[i].set(...l.mean); } });
  WD.size = size;
  u.uWDOn.value = WD.want ? 1 : 0;
}

// bq = buildingmat uBQ (0 Thấp, 1 Cao, 2 Tối đa).
export function wdQuality(bq) {
  if (!PHOTO) return;
  WD.want = bq > 0.5 ? (bq > 1.5 ? 1024 : 512) : 0;
  if (!WD.want) { WD.uniforms.uWDOn.value = 0; return; }
  if (WD.size === WD.want) { WD.uniforms.uWDOn.value = 1; return; }
  WD.uniforms.uWDOn.value = WD.size ? 1 : 0;                     // keep the old size on screen while the new one loads
  loadArrays(WD.want).catch((e) => console.warn('walldetail: textures missing, detail off', e?.message || e));
}

// Follow a quality uniform without touching the code that sets it (buildingmat U.uBQ is set by stage / materials.js).
export function wdWatch(u) {
  if (u.__wd) return;
  let v = u.value;
  Object.defineProperty(u, 'value', { get: () => v, set: (x) => { const ch = x !== v; v = x; if (ch) wdQuality(x); }, configurable: true, enumerable: true });
  u.__wd = true;
  wdQuality(v);
}

// ---- GLSL shared by walls and ground: samplers + hex-tile sampler. Gradients come from outside (no derivatives in branches).
// Uniforms + hash: always (the cheap wall part uses them). WD_CORE adds the hex sampler (photo part only).
const WD_BASE = /* glsl */`
uniform highp sampler2DArray uWDA, uWDN; uniform float uWDOn, uWDK, uWDX; uniform vec2 uWDD; uniform float uWDS[6]; uniform vec3 uWDM[6];
vec2 wdH2(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }
`;
export const WD_CORE = WD_BASE + /* glsl */`
// Hex tiling (Mikkelsen 2022, offsets only): 3 taps per texture at a random offset per hex cell, weights sharpened by luminance.
// uv in tiles; gx/gy = its screen derivatives. alb = linear albedo / layer mean (1 = average), nrm = tangent normal xy, rgh = roughness.
void wdSample(vec2 uv, vec2 gx, vec2 gy, float layer, out vec3 alb, out vec2 nrm, out float rgh) {
  vec2 sk = mat2(1.0, -0.57735027, 0.0, 1.15470054) * (uv * 2.4);
  vec2 b = floor(sk); vec3 t = vec3(fract(sk), 0.0); t.z = 1.0 - t.x - t.y;
  float s = step(0.0, -t.z), s2 = 2.0 * s - 1.0;
  vec3 w = vec3(-t.z * s2, s - t.y * s2, s - t.x * s2);
  vec2 v1 = b + vec2(s, s), v2 = b + vec2(s, 1.0 - s), v3 = b + vec2(1.0 - s, s);
  vec3 a1 = textureGrad(uWDA, vec3(uv + wdH2(v1), layer), gx, gy).rgb;
  vec3 a2 = textureGrad(uWDA, vec3(uv + wdH2(v2), layer), gx, gy).rgb;
  vec3 a3 = textureGrad(uWDA, vec3(uv + wdH2(v3), layer), gx, gy).rgb;
  vec3 lu = vec3(dot(a1, vec3(0.3, 0.59, 0.11)), dot(a2, vec3(0.3, 0.59, 0.11)), dot(a3, vec3(0.3, 0.59, 0.11)));
  w = w * w * w * w * (0.4 + lu); w /= dot(w, vec3(1.0));
  vec3 n1 = textureGrad(uWDN, vec3(uv + wdH2(v1), layer), gx, gy).rgb;
  vec3 n2 = textureGrad(uWDN, vec3(uv + wdH2(v2), layer), gx, gy).rgb;
  vec3 n3 = textureGrad(uWDN, vec3(uv + wdH2(v3), layer), gx, gy).rgb;
  int li = int(layer + 0.5);
  alb = (a1 * w.x + a2 * w.y + a3 * w.z) / max(uWDM[li], vec3(0.01));
  vec3 nr = n1 * w.x + n2 * w.y + n3 * w.z;
  nrm = nr.xy * 2.0 - 1.0; rgh = nr.z;
}
`;

// ---- walls. Hook lines in buildingmat.js (all marked "walldetail"): WD_WALL_DECL before FACADE, WD_WALL after it; weatherWall sets gWPeel, facade() sets gWM, main calls
// wdWall() after wallBump, the normal pass adds WD_NORMAL, the roughness pass adds WD_ROUGH.
const _WALL_DECL = (PHOTO ? WD_CORE : WD_BASE) + /* glsl */`
float gWPeel = 0.0, gWM = 0.0;            // peeled-to-brick share (weatherWall) | plain-wall share of the pixel (facade)
vec2 gWN = vec2(0.0); float gWW = 0.0;    // detail normal (wall frame: x along the wall, y up) and its weight
float gWR = 1.0, gWRw = 0.0;              // detail roughness and its weight
// Plain wall = facade0 left the weathered wall colour as is, or only darkened it (shadows keep the chroma).
float wdWallMask(vec3 col, vec3 w) {
  float lc = dot(col, vec3(1.0)), lw = dot(w, vec3(1.0));
  vec3 ca = col / max(lc, 1e-4), cb = w / max(lw, 1e-4);
  float r = lc / max(lw, 1e-4);
  return (1.0 - smoothstep(0.01, 0.04, dot(abs(ca - cb), vec3(1.0)))) * smoothstep(0.35, 0.6, r) * (1.0 - smoothstep(1.06, 1.2, r));
}
`;
// Close-range photo block of wdWall (only when PHOTO).
const WALL_PHOTO = /* glsl */`
  // close range: photo albedo / normal / roughness
  float d = length(vViewPosition);
  float k = uWDOn * uWDK * (1.0 - smoothstep(uWDD.x, uWDD.y, d)) * step(0.5, uBQ);
  if (k > 0.002 && kd < 3.5 && gWM + gWPeel > 0.01) {
    float lay = gWPeel > 0.5 ? 2.0 : wdLayer(seed, st, kd, p.y);
    float sc = 1.0 / uWDS[int(lay + 0.5)];
    vec2 off = vec2(fract(seed * 0.731), fract(seed * 0.377)) * 7.0;
    vec3 alb; vec2 nrm; float rgh;
    wdSample((vec2(p.x, -p.y) + off) * sc, gDPX * vec2(sc, -sc), gDPY * vec2(sc, -sc), lay, alb, nrm, rgh);
    float m = max(wall, gWPeel);
    if (gWPeel > 0.5) c = mix(c, alb * uWDM[2] * 0.85, k * gWPeel);                // photo brick where the plaster fell off
    else c = mix(c, c * mix(vec3(1.0), alb, lay > 3.5 ? 1.0 : 0.85), k * m);
    // moss / black mould just above the pavement, following the photo grain
    float foot = (1.0 - smoothstep(0.05, 0.6, p.y)) * smoothstep(0.42, 0.7, bn(p * 2.3 + seed) + (alb.g - 1.0) * 0.6) * wk;
    c = mix(c, c * vec3(0.55, 0.66, 0.46), clamp(foot, 0.0, 0.8) * k * m);
    gWN = nrm * (lay > 3.5 ? 1.0 : 0.8); gWW = k * m;
    gWR = mix(0.95, rgh, lay > 3.5 ? 0.9 : 0.6); gWRw = k * m;
  }
`;
// After FACADE (uses wxK, bn, gDPX, gGlR, gH, uBQ).
const _WALL = /* glsl */`
// Layer per lot: tube / old / tập thể fronts = plaster or peeling paint (some tube fronts tiled up to the 2nd floor), French = plaster,
// modern = concrete, utility = concrete, side / back walls = plaster or bare concrete, trim = plaster.
float wdLayer(float seed, float st, float kd, float v) {
  float h = fract(seed * 0.6180339 + 0.21);
  if (kd > 1.5) return 0.0;
  if (st > 4.5 || (st > 2.5 && st < 3.5)) return 3.0;
  if (kd > 0.5) return h < 0.35 ? 3.0 : 0.0;
  if (st < 0.5 && h > 0.8 && v < 7.6) return 4.0;
  if (st > 1.5 && st < 2.5) return h < 0.3 ? 1.0 : 0.0;
  return h < 0.55 ? 1.0 : 0.0;
}
vec3 wdWall(vec3 c, vec2 p, float seed, float st, float kd, float fh, float L, float aa) {
  if (uWDX < 0.5 || kd > 3.5) return c;
  float wk = wxK(st, kd);
  float wall = gWM * (1.0 - step(1.5, kd) * 0.5);
  // cheap, every quality: upper storeys sun-faded (lighter, less saturated), big soft colour drift along the facade
  float fade = smoothstep(3.0, 16.0, p.y) * 0.16 * min(wk, 1.0) * (st > 2.5 && st < 3.5 ? 0.3 : 1.0);
  float l = dot(c, vec3(0.299, 0.587, 0.114));
  c = mix(c, mix(c, vec3(l), 0.5) * 1.12 + 0.012, fade * wall);
  c *= 1.0 + (bn(p * vec2(0.11, 0.07) + seed * 3.7) - 0.5) * 0.12 * wall;
  // modern glass + aluminium: per-pane tilt (reflections break pane to pane), raised mullions, panel joints on the spandrels
  if (st > 2.5 && st < 3.5 && kd < 0.5) {
    float gh = 4.4, fv = p.y - gh, gr = step(fv, 0.0);
    float fi = floor(fv / fh), fy = gr > 0.5 ? p.y : fv - fi * fh;
    float np = max(1.0, floor(L / 1.5 + 0.5)), pw = L / np, pi = min(floor(p.x / pw), np - 1.0), pfu = p.x - (pi + 0.5) * pw;
    float spandrel = fh * 0.34;
    vec2 tl = wdH2(vec2(pi + seed * 13.0, fi + 7.0)) - 0.5;
    float glassB = gr > 0.5 ? 1.0 : step(spandrel, fy) * step(fy, fh - 0.18);
    float near = 1.0 - smoothstep(0.05, 0.4, aa);
    gH += glassB * (pfu * tl.x * 0.014 + (fy - fh * 0.6) * tl.y * 0.01 + 0.0012 * sin(p.y * 2.1 + p.x * 0.7 + seed) * near);
    float mull = 1.0 - smoothstep(0.03, 0.045, abs(abs(pfu) - pw * 0.5));
    gH += 0.03 * mull * near;
    float spd = (1.0 - glassB) * (1.0 - gr);
    float jt = max(1.0 - smoothstep(0.006, 0.012 + aa, abs(abs(pfu) - pw * 0.5)), 1.0 - smoothstep(0.006, 0.012 + aa, abs(fy - spandrel * 0.5)));
    float tone = 0.95 + 0.1 * wdH2(vec2(pi * 3.0 + seed, fi)).x;
    c = mix(c, c * tone * (1.0 - 0.55 * jt), spd);
    gH -= 0.004 * jt * spd * near;
    gGlR = max(gGlR, spd * (1.0 - jt) * 0.35);                 // aluminium composite panels mirror the sky a little
  }
${PHOTO ? WALL_PHOTO : ''}  return c;
}
`;

// After the facade normal pass (normal = view-space normal there). Same wall frame as the photo-window normal (gDPX/gDPY).
const _NORMAL = /* glsl */`
{ vec3 q1w = dFdy(-vViewPosition), q0w = dFdx(-vViewPosition);
  if (gWW > 0.002) {
    vec3 q1p = cross(q1w, normal), q0p = cross(normal, q0w);
    vec3 Tt = q1p * gDPX.x + q0p * gDPY.x, Bt = q1p * gDPX.y + q0p * gDPY.y;
    float sc = inversesqrt(max(dot(Tt, Tt), max(dot(Bt, Bt), 1e-12)));
    normal = normalize(normal + gWW * (Tt * sc * gWN.x + Bt * sc * gWN.y));
  } }
`;
const _ROUGH = /* glsl */`
 roughnessFactor = mix(roughnessFactor, gWR, gWRw);`;

// ---- ground (groundmat.js): horizontal surfaces in world xz. wdGround() runs right after the procedural colour; the normal
// pass adds WD_GNOR (world-space tilt like the grass), the roughness pass WD_GROUGH.
const _GROUND = WD_CORE + /* glsl */`
vec2 wdGN = vec2(0.0); float wdGR = 1.0, wdGRw = 0.0;
vec3 wdGround(vec3 c, vec3 wp, float layer, float strength) {
  vec2 p = wp.xz;
  vec2 gx = dFdx(p), gy = dFdy(p);
  vec3 fn = cross(dFdx(wp), dFdy(wp));
  float top = step(0.72 * length(fn), abs(fn.y));
  float k = uWDOn * uWDK * (1.0 - smoothstep(uWDD.x, uWDD.y, length(vViewPosition))) * top;
  if (k > 0.002) {
    float sc = 1.0 / uWDS[int(layer + 0.5)];
    vec3 alb; vec2 nrm; float rgh;
    wdSample(p * sc, gx * sc, gy * sc, layer, alb, nrm, rgh);
    c *= mix(vec3(1.0), alb, k * strength);
    wdGN = nrm * k * strength; wdGR = rgh; wdGRw = k * strength * 0.7;
  }
  return c;
}
`;
const _GNOR = /* glsl */`
if (wdGRw > 0.0) normal = normalize(normal + (viewMatrix * vec4(wdGN.x, 0.0, -wdGN.y, 0.0)).xyz * 0.9);
`;
const _GROUGH = /* glsl */`
 roughnessFactor = mix(roughnessFactor, wdGR, wdGRw);`;

// ?wd=0: the GLSL is left out entirely (stubs keep the hook lines valid) -> true A/B, also for shader compile time.
export const WD_WALL_DECL = OFF ? 'float gWPeel = 0.0, gWM = 0.0; float wdWallMask(vec3 a, vec3 b) { return 0.0; }\n' : _WALL_DECL;
export const WD_WALL = OFF ? 'vec3 wdWall(vec3 c, vec2 p, float s, float st, float kd, float fh, float L, float aa) { return c; }\n' : _WALL;
export const WD_NORMAL = PHOTO ? _NORMAL : '';
export const WD_ROUGH = PHOTO ? _ROUGH : '';
export const WD_GROUND = !PHOTO ? 'vec3 wdGround(vec3 c, vec3 wp, float l, float k) { return c; }\n' : _GROUND;
export const WD_GNOR = PHOTO ? _GNOR : '';
export const WD_GROUGH = PHOTO ? _GROUGH : '';
export const WD_PHOTO = PHOTO;

// "Tường và mái thật hơn" (2026-12-30): weathering, decals and anti-repeat for NORMAL city buildings. Procedural (ALU only, no
// new texture, 0 MB GPU). Used by buildingmat.js (M_bfacade / M_broof shaders) and materials.js (textured wall / roof tiles).
// ?wallx=1 = new look (0..1.5 = strength, default 0 = off). Live A/B in a ?wallx=1 session: window.__hgWear.value = 0 | 1.

import * as THREE from 'three';

const Q = new URLSearchParams(typeof location !== 'undefined' ? location.search : '');
export const uWear = { value: Q.has('wallx') && Number.isFinite(parseFloat(Q.get('wallx'))) ? parseFloat(Q.get('wallx')) : 0 };
// Default OFF (2026-12-30: fps cost over 5 % before the noise/LOD cut, not re-verified, selftests not run). Off = GLSL left out.
export const WX_ON = uWear.value > 0;
if (typeof window !== 'undefined') window.__hgWear = uWear;

// 128x128 random bytes (16 KB): value noise in one fetch. The sin-hash noise cost ~15 % fps on the iGPU at high views.
const noiseData = new Uint8Array(128 * 128);
for (let i = 0, x = 12345; i < noiseData.length; i++) { x = (Math.imul(x, 1103515245) + 12345) >>> 0; noiseData[i] = x >>> 24; }
const noiseTex = new THREE.DataTexture(noiseData, 128, 128, THREE.RedFormat);
noiseTex.wrapS = noiseTex.wrapT = THREE.RepeatWrapping; noiseTex.magFilter = noiseTex.minFilter = THREE.LinearFilter; noiseTex.needsUpdate = true;
export const wxNoise = { uWxN: { value: noiseTex } };
const WN = 'uniform sampler2D uWxN;\nfloat wn(vec2 p){ vec2 i = floor(p), f = p - i; f = f*f*(3.0-2.0*f); return textureLod(uWxN, (i + f + 0.5) / 128.0, 0.0).r; }\n';

// Walls. Goes after COMMON (bx, bh2, bn, SRGB, vWXZ) and before FACADE. facade0 fills gS* (window sill above this pixel) and
// gA* (painted AC above it); wxWall runs after the windows are drawn and touches only the plain-wall share of the pixel.
export const WX_WALL = !WX_ON ? `float gSX, gSD, gSW, gAX, gAD;
vec3 wxWall(vec3 c, vec3 w, vec2 p, float seed, float st, float kind, float fh, float e, float wa) { return c; }
float wxBump(vec2 p, float seed, float kind, float aa) { return 0.0; }
vec3 wxMacro(vec3 c, vec2 p, float kind, float fade, float wa, float e) { return c; }
` : WN + /* glsl */`
float gSX = 99.0, gSD = -1.0, gSW = 0.0;     // offset from the window centre line, distance below the sill (m), half width
float gAX = 99.0, gAD = -1.0;                // same below a painted AC unit
float wxPlain(vec3 col, vec3 w) {
  float lc = dot(col, vec3(1.0)), lw = dot(w, vec3(1.0));
  vec3 d = abs(col / max(lc, 1e-4) - w / max(lw, 1e-4));
  float r = lc / max(lw, 1e-4);
  return (1.0 - smoothstep(0.02, 0.06, dot(d, vec3(1.0)))) * smoothstep(0.45, 0.7, r) * (1.0 - smoothstep(1.12, 1.3, r));
}
vec3 wxWall(vec3 c, vec3 w, vec2 p, float seed, float st, float kind, float fh, float e, float wa) {
  if (wa <= 0.0 || e > 0.22) return c;                                  // off, or too far to see: wxMacro carries the far look
  wa *= 1.0 - smoothstep(0.13, 0.22, e);
  float m = wxPlain(c, w);
  if (m <= 0.01) return c;
  float u = p.x, v = p.y;
  float gh = st < 0.5 ? 3.9 : st < 1.5 ? 3.2 : st < 2.5 ? 4.5 : st < 3.5 ? 4.4 : st < 4.5 ? 3.4 : 3.0;
  float fv = v - gh, ground = step(fv, 0.0), fi = floor(fv / fh);
  float flr = ground > 0.5 ? gh : fh, fy = ground > 0.5 ? v : fv - fi * fh;
  float age = smoothstep(0.1, 0.75, fract(seed * 0.7717 + 0.13));      // some lots were painted last year, some never
  float a = wa * (0.35 + 0.65 * age);
  vec3 o = c;
  if (kind > 1.5) {                                                     // parapets, slab edges: black humid mould
    float b = wn(vec2(u * 2.1 + seed * 3.0, v * 0.6)) * 0.62 + wn(p * vec2(5.5, 4.0) + seed) * 0.38;
    c = mix(c, c * vec3(0.34, 0.36, 0.33), smoothstep(0.4, 0.68, b) * min(0.85 * a, 1.0));
    return mix(o, c, m);
  }
  if (gSD > 0.0 && gSD < 2.5 && abs(gSX) < gSW + 0.15) {                             // rain streaks under the sill: two corner runs + a faint wash
    float dx = abs(gSX), len = 0.35 + 0.9 * wn(vec2(u * 1.3 + seed * 9.0, fi * 2.7));
    float corner = 1.0 - smoothstep(0.02, 0.1 + e, abs(dx - gSW + 0.02));
    float wash = (1.0 - smoothstep(gSW - 0.12, gSW + 0.06, dx)) * smoothstep(0.42, 0.8, wn(vec2(u * 9.0 + seed, v * 0.6)));
    float s = clamp(corner * 0.9 + wash * 0.8, 0.0, 1.0) * exp(-gSD / len) * smoothstep(0.03, 0.1, gSD);
    c = mix(c, c * vec3(0.5, 0.5, 0.46), clamp(s * a, 0.0, 0.85));
  }
  if (gAD > 0.0 && gAD < 2.5 && abs(gAX + 0.1) < 0.45) {                                                      // AC condensate: a thin brownish run below one end of the unit
    float x = gAX + 0.2 + (wn(vec2(v * 2.6, seed)) - 0.5) * 0.08;
    float s = (1.0 - smoothstep(0.02, 0.09 + e, abs(x))) * exp(-gAD / 1.3) + 0.5 * (1.0 - smoothstep(0.05, 0.3, abs(gAX))) * exp(-gAD / 0.3);
    c = mix(c, c * vec3(0.55, 0.5, 0.41), clamp(s * min(wa, 1.0), 0.0, 0.85));
  }
  // mould hanging from the slab / cornice line above
  if (flr - fy < 1.5) {
    float hang = exp(-(flr - fy) * 2.0) * step(0.3, fy) * smoothstep(0.46, 0.76, wn(vec2(u * 1.5 + seed * 5.0, fi * 3.1)));
    hang *= 0.45 + 0.55 * smoothstep(0.3, 0.75, wn(vec2(u * 9.0 + seed * 2.0, v * 0.8)));
    c = mix(c, c * vec3(0.38, 0.4, 0.37), clamp(hang * a, 0.0, 0.8));
  }
  // black mould / splash at the wall foot
  if (v < 1.55) {
    float top = 0.3 + 1.2 * wn(vec2(u * 0.8 + seed * 2.0, 1.5));
    float bm = (1.0 - smoothstep(top * 0.25, top, v)) * smoothstep(0.34, 0.68, wn(p * vec2(2.6, 3.2) + seed) * 0.7 + wn(p * 9.0) * 0.3);
    c = mix(c, c * 0.3 + SRGB(14, 16, 12), clamp(bm * 0.85 * a, 0.0, 0.85));
  }
  // patched plaster: ragged rectangles of newer render or grey cement
  {
    vec2 cs = vec2(3.1, 2.7), g = p / cs + vec2(seed * 1.7, 0.0), id = floor(g);
    float h = bh2(id + seed * 7.3);
    if (h > (kind > 0.5 ? 0.66 : 0.78)) {
      vec2 f = fract(g) * cs, ctr = cs * (0.36 + 0.28 * vec2(bh2(id + 3.1), bh2(id + 5.7)));
      vec2 hs = min(vec2(0.2 + 0.8 * bh2(id + 9.2), 0.18 + 0.7 * bh2(id + 1.4)), cs * 0.3);
      vec2 rag = vec2(wn(p * 3.3 + seed), wn(p * 3.3 + seed + 9.0)) - 0.5;
      float r = bx(f - ctr + rag * 0.24, hs, e);
      vec3 pc = fract(h * 31.0) < 0.5 ? c * 1.16 + 0.018 : mix(c, SRGB(136, 133, 124), 0.6);
      c = mix(c, pc * (0.92 + 0.16 * wn(p * 5.0 + seed)), r * min(0.85 * wa, 1.0));
    }
  }
  // cracks: short wandering near-vertical / diagonal lines, gone at distance
  {
    vec2 cs = vec2(1.9, 2.3), g = p / cs + vec2(seed * 0.37, 0.5), id = floor(g);
    float h = bh2(id * 1.7 + seed * 3.9);
    if (h > 0.74 && e < 0.05) {
      vec2 f = fract(g) * cs;
      float x = cs.x * (0.3 + 0.4 * fract(h * 17.0)) + (fract(h * 43.0) - 0.5) * 0.9 * (f.y - cs.y * 0.5)
              + (wn(vec2(f.y * 4.0, h * 50.0)) - 0.5) * 0.18 + (wn(vec2(f.y * 17.0, h * 9.0)) - 0.5) * 0.05;
      float line = 1.0 - smoothstep(0.003, 0.004 + e, abs(f.x - x));
      float len = smoothstep(0.15, 0.5, f.y) * (1.0 - smoothstep(cs.y * 0.55, cs.y * 0.9, f.y));
      c = mix(c, c * 0.42, line * len * min(wa, 1.0) * clamp(0.016 / e, 0.0, 1.0));
    }
  }
  // faded poster remnants at hand height: torn washed-out paper with an abstract block, no lettering
  if (ground > 0.5 && v > 0.8 && v < 2.5 && e < 0.12) {
    float g = u / 1.3 + seed * 2.3, id = floor(g), h = bh2(vec2(id, seed * 5.1));
    if (h > (kind > 0.5 ? 0.76 : 0.86)) {
      vec2 f = vec2((fract(g) - 0.5) * 1.3, v - 1.6 + 0.2 * (fract(h * 23.0) - 0.5));
      vec2 hs = vec2(0.2 + 0.2 * fract(h * 7.0), 0.26 + 0.2 * fract(h * 13.0));
      vec2 rag = vec2(wn(p * 7.0 + id), wn(p * 7.0 + id + 4.0)) - 0.5;
      float r = bx(f + rag * 0.14, hs, e) * smoothstep(0.22, 0.34, wn(p * 4.2 + id * 3.0));
      float pr = fract(h * 41.0);
      vec3 pc = pr < 0.25 ? SRGB(180, 172, 154) : pr < 0.5 ? SRGB(160, 130, 118) : pr < 0.75 ? SRGB(128, 140, 150) : SRGB(188, 174, 132);
      pc = mix(pc, pc * 0.7, bx(f - vec2(0.0, hs.y * 0.3), hs * vec2(0.7, 0.3), e));
      c = mix(c, pc * (0.85 + 0.25 * wn(p * 11.0)), r * 0.7 * min(wa, 1.0));
    }
  }
  // brick courses ghosting through thin render (close up only)
  if (e < 0.022) {
    float patchy = smoothstep(0.52, 0.72, wn(p * vec2(0.7, 0.9) + seed * 13.0));
    float row = floor(v / 0.075);
    float mortar = max(step(fract(v / 0.075), 0.16), step(fract(u / 0.22 + 0.5 * row), 0.06));
    c *= 1.0 + patchy * (0.05 * (bh2(vec2(floor(u / 0.22 + 0.5 * row), row)) - 0.5) * 2.0 - 0.09 * mortar) * min(wa, 1.0) * (1.0 - smoothstep(0.014, 0.022, e));
  }
  return mix(o, c, m);
}
// Height of the same brick ghost (metres), added to the wall bump.
float wxBump(vec2 p, float seed, float kind, float aa) {
  float k = 1.0 - smoothstep(0.005, 0.016, aa);
  if (uWear <= 0.0 || k <= 0.0 || kind > 1.5) return 0.0;
  float patchy = smoothstep(0.52, 0.72, wn(p * vec2(0.7, 0.9) + seed * 13.0));
  float row = floor(p.y / 0.075);
  float mortar = max(step(fract(p.y / 0.075), 0.16), step(fract(p.x / 0.22 + 0.5 * row), 0.06));
  return (-0.0035 * mortar * patchy + (wn(p * 38.0 + seed) - 0.5) * 0.0025) * k * min(uWear, 1.0);
}
// Large-scale world-space tone drift (neighbouring lots and whole blocks differ) and, past the detail fade, the streaks and
// black parapets that would otherwise average away into one flat colour.
vec3 wxMacro(vec3 c, vec2 p, float kind, float fade, float wa, float e) {
  float k = min(uWear, 1.0);
  if (k <= 0.0) return c;
  float block = wn(vWXZ * 0.022 + 31.0);
  c *= 1.0 + ((wn(vWXZ * 0.07 + vec2(p.y * 0.08, 0.0)) - 0.5) * 0.18 + (block - 0.5) * 0.16) * k;
  c *= mix(vec3(1.0), vec3(1.05, 1.0, 0.92), smoothstep(0.58, 0.82, block) * k);
  fade = max(fade, smoothstep(0.13, 0.22, e));
  if (fade > 0.0) {
    float s = smoothstep(0.52, 0.82, wn(vec2((vWXZ.x + vWXZ.y) * 0.62, p.y * 0.11)));
    c *= 1.0 - fade * wa * (kind < 1.5 ? 0.22 * s : 0.1 + 0.25 * s);
  }
  return c;
}
`;

// Roofs. Goes after ROOF's helpers; runs on the finished roof colour. p = roof-local metres, age = pipeline weathering 0..1.
export const WX_ROOF = !WX_ON ? 'vec3 wxRoof(vec3 c, vec2 p, float seed, float type, float e, float age, float aa) { return c; }\n' : WN + /* glsl */`
vec3 wxRoof(vec3 c, vec2 p, float seed, float type, float e, float age, float aa) {
  if (uWear <= 0.0) return c;
  float w = clamp(uWear * min(uWx * 2.0, 1.0) * (0.45 + 0.8 * age), 0.0, 1.2);
  float far = smoothstep(0.3, 1.2, aa);
  float dq = 1.0 - smoothstep(0.03, 0.09, e);
  float dt = 1.0 - smoothstep(0.14, 0.24, e);
  vec3 c0 = c;
  if (dt > 0.0) {
  if (type > 1.5 && type < 2.5) {             // clay tile: tile-to-tile tone, replaced tiles, moss in the joints, lichen runs
    float row = floor(p.y * 4.8);
    float h = bh2(vec2(floor(p.x * 5.0 + 0.5 * row), row) + seed * 3.1);
    c *= 1.0 + (h - 0.5) * 0.4 * dq;
    c = mix(c, c * vec3(1.38, 1.06, 0.86), step(0.93, h) * dq * 0.75);
    c = mix(c, c * 0.52, step(h, 0.05) * dq);
    c *= 1.0 + (wn(p * 1.15 + seed * 4.0) - 0.5) * 0.34 * (1.0 - 0.5 * far);
    float mz = smoothstep(0.5, 0.76, wn(p * 0.9 + seed * 8.0) * 0.7 + wn(p * 4.3) * 0.3);
    float joint = 1.0 - smoothstep(0.05, 0.35, fract(p.y * 4.8));
    c = mix(c, SRGB(52, 60, 38), mz * w * mix(0.4, 0.3 + 0.5 * joint, dq));
    c *= 1.0 - 0.3 * w * smoothstep(0.56, 0.84, wn(vec2(p.x * 2.6 + seed, p.y * 0.35)));
  } else if (type > 0.5 && type < 1.5) {      // corrugated metal: rust runs below the fastener lines, patched sheets, rust blooms
    float fr = fract(p.y / 1.2 + seed);
    float run = smoothstep(0.52, 0.8, wn(vec2(p.x * 7.0 + seed * 5.0, p.y * 0.45))) * (1.0 - smoothstep(0.05, 0.9, fr));
    c = mix(c, SRGB(122, 60, 30), run * min(w, 1.0) * 0.8 * (1.0 - far));
    vec2 sid = vec2(floor(p.x / 0.9 + seed), floor(p.y / 2.4));
    float h = bh2(sid * 2.3 + seed);
    if (h > 0.88) c = mix(c, h > 0.95 ? SRGB(150, 156, 158) : SRGB(106, 62, 42), 0.62 * (1.0 - 0.6 * far));
  } else {                                    // flat concrete / garden slab: repair patches (tar, new screed), ponding mould
    vec2 g = p / 3.1 + seed, id = floor(g);
    float h = bh2(id * 1.9 + seed);
    if (h > 0.68) {
      vec2 f = (fract(g) - 0.5) * 3.1, hs = min(vec2(0.4 + bh2(id + 2.0) * 0.9, 0.3 + bh2(id + 4.0) * 0.8), vec2(1.3));
      vec2 rag = vec2(wn(p * 3.0 + seed), wn(p * 3.0 + seed + 5.0)) - 0.5;
      c = mix(c, h > 0.85 ? SRGB(64, 64, 62) : SRGB(160, 156, 142), bx(f + rag * 0.25, hs, e) * 0.62 * min(w, 1.0));
    }
    c = mix(c, SRGB(46, 48, 42), smoothstep(0.58, 0.8, wn(p * 0.45 + seed * 11.0) * 0.7 + wn(p * 2.7) * 0.3) * 0.55 * min(w, 1.0));
  }
  c = mix(c0, c, dt);
  }
  if (type > 0.5 && type < 1.5) c = mix(c, SRGB(112, 66, 42), smoothstep(0.54, 0.8, wn(p * 0.35 + seed * 9.0)) * 0.42 * w);
  float k = min(uWear, 1.0);
  c *= 1.0 + ((wn(vWXZ * 0.045 + 5.0) - 0.5) * 0.22 + (wn(vWXZ * 0.013 + 17.0) - 0.5) * 0.18) * k;
  return c;
}
`;

// Textured wall / roof tiles (M_wallbay, M_wallwin_a/b, M_roofcl, M_roof_tin*): hide the repeat with a world-space tone drift;
// the plain bay wall (no openings) also blends in a second copy shifted sideways, patch by patch.
export const isWallTexMaterial = (m) => !!m && /^M_(wallbay|wallwin_[ab]|roofcl|roof_tin)/.test(m.name || '');
export function patchWallTex(m) {
  if (!WX_ON || !isWallTexMaterial(m) || m.userData.wallTexPatched || !m.map) return;
  m.userData.wallTexPatched = true;
  const shift = m.name === 'M_wallbay';
  const prev = m.onBeforeCompile, key = m.customProgramCacheKey.bind(m), base = key();
  m.onBeforeCompile = function (sh, r) {
    prev.call(this, sh, r);
    sh.uniforms.uWear = uWear;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vWxP;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n vWxP = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>
varying vec3 vWxP; uniform float uWear;
float wxH(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float wxN(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f); return mix(mix(wxH(i), wxH(i+vec2(1,0)), f.x), mix(wxH(i+vec2(0,1)), wxH(i+vec2(1,1)), f.x), f.y); }`)
      .replace('#include <map_fragment>', `#include <map_fragment>
if (uWear > 0.0) {
  float wxk = min(uWear, 1.0);
  vec2 wq = vWxP.xz + vec2(vWxP.y * 0.7, -vWxP.y * 0.4);
  ${shift ? 'vec3 wxT = texture2D(map, vMapUv + vec2(0.47, 0.0)).rgb * diffuse;\n  diffuseColor.rgb = mix(diffuseColor.rgb, wxT, smoothstep(0.42, 0.58, wxN(wq * 0.31)) * wxk);' : ''}
  diffuseColor.rgb *= 1.0 + ((wxN(wq * 0.12 + 3.0) - 0.5) * 0.26 + (wxN(wq * 0.031 + 11.0) - 0.5) * 0.18) * wxk;
}`);
  };
  m.customProgramCacheKey = () => base + '+walltex' + (shift ? 's' : '');
  m.needsUpdate = true;
}

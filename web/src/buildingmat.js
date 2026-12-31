// Procedural facades and roofs for the far city (materials M_bfacade / M_broof, made by pipeline/bldg.py).
// Per vertex: COLOR_0 = wall / roof colour (linear), uv = metres (facade: u along wall, v height; roof: roof-local),
// _ba = (seed 0..64, style + 8*kind, floorH), _bl = wall length. Styles: 0 tube house, 1 old house, 2 French colonial,
// 3 modern, 4 tập thể, 5 utility. Kinds: 0 front, 1 side/back, 2 trim, 3 parapet. Roof types: 0 flat, 1 tôn, 2 tile, 3 garden.
// No textures: windows, shutters, cages, shop shutters, corrugation, tiles, stains are drawn from these numbers, so every
// lot differs. Detail is averaged out by pixel footprint (fwidth) so far buildings do not shimmer.
import * as THREE from 'three';
import { giU, GI_VERT_DECL, GI_VERT, GI_FRAG_DECL, GI_FRAG } from './gi.js';
import { WD, wdWatch, WD_WALL_DECL, WD_WALL, WD_NORMAL, WD_ROUGH } from './walldetail.js';   // walldetail: close-range wall materials
import { intU, INT_ON, INT_DECL, INT_FAR_VIEW, INT_FAR_ATWIN, INT_FAR_STORE, INT_FAR_APPLY } from './interior.js';   // [interior] rooms behind window glass
import { GLASS_DECL, GLASS_MODERN, GLASS_ROOM, GLASS_TINT, GLASS_FAR, GLASS_FARGL, GLASS_NRM, GLASS_STREET, WS_DECL, WS_PRE, WS_PANEL, WS_OUTER, WS_WIN, G2_WIN, GLASS2_ON, G2_FAR_REFL } from './glass.js';   // [glass] modern curtain walls
import { fkU, FK_ON, FR_DECL, FR_MAIN, FR_TONE, FR_KIT, FR_AFTER, SH_KIT } from './frenchfacade.js';   // [facades] French + shophouse kits
import { uWear, wxNoise, WX_ON, WX_WALL, WX_ROOF, isWallTexMaterial, patchWallTex } from './wallwear.js';   // [wallx] grime, decals, anti-repeat (default off, ?wallx=1)

const Q = new URLSearchParams(location.search);
const qnum = (k, d) => (Q.has(k) && Number.isFinite(parseFloat(Q.get(k))) ? parseFloat(Q.get(k)) : d);
const U = {
  uWear,                                      // [wallx]
  uBQ: { value: 0 },                          // 0 low, 1 high, 2 max (stage quality; richer detail only when affordable)
  uSoft: { value: qnum('soft', 1) },
  uPoiDbg: { value: qnum('poidbg', 0) },       // ?poidbg=1: every tube / tập thể lot shows a hashed POI class (preview before the asset rebuild); 2..7 = force class 1..6            // far soft corners + parapet grime (soft=0 off, for A/B)
  uWx: { value: qnum('wx', 0.5) },            // weathering strength (wx=0 off, wx=1 = old full grime; 0.5 since 2026-12-28: cream walls read grey at 1, light_1225 rawe sat 0.18 -> 0.27)
  uNear: { value: 0 },                        // 1 when real near-detail geometry exists: painted balconies/cages are off wherever its 100 m cell is drawn
  uNearG: { value: new THREE.Vector4(0, 0, 1, 1) }, // cell grid of the near-detail visibility texture: (ix0, iz0, nx, nz)
  uNearTex: { value: null },
  uRP: { value: 0 },                          // 1 when rooftop props exist: fade painted roof clutter inside their range
  uRPD: { value: new THREE.Vector2(300, 450) },
  uAT: { value: null }, uATN: { value: null }, uATM: { value: null },   // D24 photo atlas (albedo, normal, per-cell rects as a float texture)
  uATOn: { value: 0 }, uATDelight: { value: 0 }, uATNOn: { value: 0 }, uNearWin: { value: qnum('nwin', 1) },
  uCntA: { value: new THREE.Vector4(0, 0, 0, 0) }, uCntB: { value: new THREE.Vector2(0, 0) }, // cells per type: tube, french, door, shop | balcony, modern
  uAO: { value: new THREE.Vector4(qnum('aok', 1), qnum('aod', 0.3), qnum('aog', 1.2), qnum('aof', 0.22)) }, // baked AO: ambient strength, direct share, gamma, floor
};

wdWatch(U.uBQ);   // walldetail: loads its textures when quality >= Cao

const COMMON = /* glsl */`
varying vec2 vBP; varying vec4 vBA; varying float vEL; varying vec2 vWXZ;
uniform float uBQ, uWx, uSoft, uNear, uRP, uPoiDbg, uWear; uniform vec2 uRPD; uniform vec4 uNearG; uniform sampler2D uNearTex;
uniform sampler2D uAT, uATN, uATM; uniform float uATOn, uATDelight, uATNOn, uNearWin; uniform vec4 uCntA; uniform vec2 uCntB;
float gPF = 1.0; float gRP = 1.0; float gH = 0.0; // painted-feature fades (near geometry / roof props), set per pixel in main
float gCB = 0.0;   // 1 = this wall has real cast balcony slabs + rails in the city mesh (_BA.y += 32, massing round 2): no painted ones
float gPW = 1.0; float gPWw = 1.0; float gPK1 = 0.0; float gPC = 0.0;   // gPC: POI ground-floor class (0 none, 1 glass, 2 shutter, 3 eatery, 4 office, 5 hotel, 6 civic)                                   // photo windows: 0 where real near-detail window units are drawn
vec2 gDPX = vec2(0.0), gDPY = vec2(0.0);           // screen derivatives of the wall coordinate (continuous, taken once in main)
float gGlR = 0.0, gPY = 1.0; vec3 gEm = vec3(0.0); // glass reflection weight, height inside the pane (0 bottom .. 1 top), rare lit interior
vec3 gNM = vec3(0.0, 0.0, 1.0); float gNW = 0.0;   // atlas normal (tangent space) and its weight
#define SRGB(r,g,b) pow(vec3(r,g,b)/255.0, vec3(2.2))
float bh2(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float bn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
  return mix(mix(bh2(i), bh2(i+vec2(1,0)), f.x), mix(bh2(i+vec2(0,1)), bh2(i+vec2(1,1)), f.x), f.y); }
float bx(vec2 q, vec2 hs, float e){ vec2 d = abs(q) - hs; return 1.0 - smoothstep(-e, e, max(d.x, d.y)); }
`;

const FACADE = /* glsl */`${INT_DECL /* [interior] */}
vec3 pickCol(float r, vec3 a, vec3 b, vec3 c, vec3 d){ return r < 0.25 ? a : r < 0.5 ? b : r < 0.75 ? c : d; }

// ---------------- D24 photo atlas (web/assets/facade_atlas): real windows, doors and shop fronts cropped from street photos.
// Types: 0 window_tube, 1 window_french, 2 door, 3 shopfront, 4 balcony. uATM rows 3t..3t+2 hold per cell
// (u0,v0,u1,v1) | (aspect, glass x0,y0,x1) | (glass y1, has glass, lit, 0); v runs downward from the top-left, like glTF uv.
float atCnt(float t) { return t < 0.5 ? uCntA.x : t < 1.5 ? uCntA.y : t < 2.5 ? uCntA.z : t < 3.5 ? uCntA.w : uCntB.x; }
float atAspect(float t, float pick) {
  float c = atCnt(t);
  return texelFetch(uATM, ivec2(int(min(floor(pick * c), c - 1.0)), int(t) * 3 + 1), 0).x;
}
// One cell, fitted ("contain") into box (metres) centred on q, or stretched to fill it (stretch = 1). rgb = colour, a = coverage.
// hs = half size of the drawn opening; gm = dark / blue-grey glass share of the pixel; cy = height inside the pane (0 bottom, 1 top).
vec4 atWin(float t, float pick, vec2 q, vec2 box, float e, float stretch, float mir, out vec2 hs, out float gm, out float cy) {
  float c = atCnt(t);
  // real sizes (m): the opening is never scaled up to a photo's crop: tube 1.4 x 2.0, French 1.3 x 2.6, door 1.2 x 2.4, modern 2.4 x 2.2
  box = min(box, t < 0.5 ? vec2(1.4, 2.0) : t < 1.5 ? vec2(1.3, 2.6) : t < 2.5 ? vec2(1.2, 2.4) : t > 4.5 ? vec2(2.4, 2.2) : vec2(99.0));
  hs = box * 0.5; gm = 0.0; cy = 0.5;
  if (c < 0.5) { hs = vec2(0.0); return vec4(0.0); }
  int k = int(min(floor(pick * c), c - 1.0)), row = int(t) * 3;
  vec4 r0 = texelFetch(uATM, ivec2(k, row), 0), r1 = texelFetch(uATM, ivec2(k, row + 1), 0), r2 = texelFetch(uATM, ivec2(k, row + 2), 0);
  float w = stretch > 0.5 ? box.x : min(box.x, box.y * r1.x), h = stretch > 0.5 ? box.y : w / r1.x;
  hs = vec2(w, h) * 0.5;
  float cov = bx(q, hs, e);
  vec2 cl = clamp(q / vec2(w, h) + 0.5, 0.004, 0.996);
  float sx = mir > 0.5 ? -1.0 : 1.0;
  if (mir > 0.5) cl.x = 1.0 - cl.x;
  vec2 sz = r0.zw - r0.xy;
  vec2 uv = r0.xy + vec2(cl.x, 1.0 - cl.y) * sz;
  vec2 gx = vec2(gDPX.x / w * sx, -gDPX.y / h) * sz, gy = vec2(gDPY.x / w * sx, -gDPY.y / h) * sz;
  float rho = max(length(gx), length(gy)) * 4096.0;                       // keep the mip level above the cell size: no bleeding from neighbours
  float sc = min(1.0, 36.0 / max(rho, 1e-4)); gx *= sc; gy *= sc;
  vec4 tx = textureGrad(uAT, uv, gx, gy);
  vec3 col = tx.rgb * 0.92;
  float lum = dot(col, vec3(0.2126, 0.7152, 0.0722));
  gm = (1.0 - smoothstep(0.045, 0.2, lum)) * smoothstep(-0.015, 0.02, col.b - col.r + 0.012);
  if (r2.y > 0.5) {
    vec2 g = vec2(cl.x, 1.0 - cl.y);
    gm = max(gm, 0.55 * step(r1.y, g.x) * step(g.x, r1.w) * step(r1.z, g.y) * step(g.y, r2.x));
  }
  cy = cl.y;${INT_FAR_ATWIN /* [interior] */}
  if (uATDelight > 0.5) col *= pow(clamp(0.3 / (lum + 0.06), 0.55, 1.9), 0.45);                  // de-light: flatten the sun / shade baked into the photo, the game sun does the lighting
  if (uATNOn > 0.5) {
    vec3 n = textureGrad(uATN, uv, gx, gy).xyz * 2.0 - 1.0;
    n.x *= sx;
    gNM = n; gNW = max(gNW, cov * (1.0 - smoothstep(0.1, 0.35, e)));
  }
  return vec4(col, cov);
}

// Photo windows are drawn after the whole procedural facade, from at most two "slots" filled by the call sites below:
// slot A = one window (surround + photo) or one panel (door, shop front), slot B = a balcony panel. Sampling the atlas in
// only two places keeps the shader small: eight inlined copies made the driver compile for 20+ s and Chrome's GPU watchdog
// killed the context (white screen, "Shader Error 1282").
int gAM = 0, gBM = 0;                              // slot modes: 0 empty, 1 window, 2 panel
float gAt, gAp, gAe, gAdq, gAr, gAs, gAmr, gAk, gBt, gBp, gBe, gBk; vec2 gAq, gAb, gBq, gBb; vec3 gAw;
void atPaint(inout vec3 col, vec3 wall, float t, float pick, vec2 q, vec2 box, float e, float dq, float pr, float sd) {
  gAM = 1; gAw = wall; gAt = t; gAp = pick; gAq = q; gAb = box; gAe = e; gAdq = dq; gAr = pr; gAs = sd;
}
void atPanel(inout vec3 col, float t, float pick, vec2 q, vec2 box, float e, float mir, float k) {
  gAM = 2; gAt = t; gAp = pick; gAq = q; gAb = box; gAe = e; gAmr = mir; gAk = k;
}
void atPanelB(inout vec3 col, float t, float pick, vec2 q, vec2 box, float e, float k) {
  gBM = 2; gBt = t; gBp = pick; gBq = q; gBb = box; gBe = e; gBk = k;
}
// One slot. Window: casing (lit on top, darker below), sill + shadow under it, the photo, and a shadow inside the opening
// along the top and one side (looks recessed). pr = per-bay random, sd = which side the inner shadow falls on.
// Panel: stretched to the box, shadow under the lintel, no surround.
${WS_DECL /* [winsoft] */}
void atRun(inout vec3 col, int mode, vec3 wall, float t, float pick, vec2 q, vec2 box, float e, float dq, float pr, float sd, float mir, float k) {
  vec2 hs; float gm, cy;${WS_PRE /* [winsoft] */}
  vec4 ph = atWin(t, pick, q, box, e, mode == 2 ? 1.0 : 0.0, mode == 2 ? mir : 0.0, hs, gm, cy);
  if (hs.x <= 0.0) return;
  if (mode == 2) {${WS_PANEL /* [winsoft] */}
    vec3 pc = ph.rgb * (1.0 - 0.4 * (1.0 - smoothstep(0.0, 0.2, hs.y - q.y)));
    col = mix(col, pc, ph.a * k);
    if (gNW > 0.0) gNW *= k;
    return;
  }
  k = gPWw;                                                                 // windows: kind-0 rule or kind-1 rule by floor row (set in facade())
  float cs = 0.075 + 0.04 * pr;                                             // casing thickness
  float outer = ${WS_OUTER};
  float lit = smoothstep(-hs.y - cs, hs.y + cs, q.y);
  col = mix(col, wall * mix(0.78, 1.14, lit) + 0.012, outer * dq);
  float below = -(q.y + hs.y + cs);                                         // under the sill: drip shadow
  float sxm = 1.0 - smoothstep(hs.x + cs, hs.x + cs + 0.3, abs(q.x));
  col *= 1.0 - 0.26 * sxm * k * dq * smoothstep(-0.03, 0.0, below) * (1.0 - smoothstep(0.0, 0.3, below));
  col = mix(col, wall * 1.2 + 0.03, bx(q + vec2(0.0, hs.y + cs + 0.025), vec2(hs.x + cs + 0.07, 0.03), e) * k * dq);   // sill highlight
  vec3 pc = ph.rgb;
  float topD = hs.y - q.y, sideD = sd > 0.0 ? q.x + hs.x : hs.x - q.x;
  pc *= 1.0 - 0.5 * (1.0 - smoothstep(0.0, 0.16, topD)) - 0.28 * (1.0 - smoothstep(0.0, 0.1, sideD));
  float gmk = ph.a * gm * k;${WS_WIN /* [winsoft] */}${G2_WIN /* [glass2] */}
  if (pr > 0.8 && pr < 0.93) pc = mix(pc, vec3(0.62, 0.52, 0.42) * (0.55 + 0.5 * fract(pr * 91.0)), clamp(gm * 1.4, 0.0, 0.75)); // curtain behind the glass
  col = mix(col, pc, ph.a * k);${INT_FAR_STORE /* [interior] */}
  gGlR = max(gGlR, gmk * (0.55 + 0.9 * fract(pr * 37.0)));                  // pane-to-pane variation of the reflection
  gPY = cy;
  if (pr > 0.972 && gm > 0.3) gEm += vec3(1.0, 0.76, 0.46) * 0.22 * gmk * (0.6 + fract(pr * 53.0)); // rare lit room
  if (gNW > 0.0) gNW *= k;
}
void atFinish(inout vec3 col) {
  if (gAM > 0) atRun(col, gAM, gAw, gAt, gAp, gAq, gAb, gAe, gAdq, gAr, gAs, gAmr, gAk);${INT_FAR_APPLY /* [interior] */}
  if (gBM > 0) atRun(col, 2, vec3(0.0), gBt, gBp, gBq, gBb, gBe, 0.0, 0.0, 0.0, 0.0, gBk);
}

${GLASS_DECL /* [glass] */}
${FR_DECL /* [facades] */}
vec3 facade0(vec2 p, vec3 wall, float seed, float st, float kind, float fh, float L, float e, out float gl) {
  gl = 0.0;
  float u = p.x, v = p.y;
  vec3 col = wall;
  float n1 = bn(vec2(u * 1.1, v * 0.6) + seed * 3.1);
  float streak = bn(vec2(u * 2.2 + seed * 5.0, v * 0.14));
  float side = step(0.5, kind);
  col *= 0.86 + 0.2 * n1;
  col *= 1.0 - (0.10 + 0.08 * side) * smoothstep(0.55, 0.85, streak);
  col = mix(col, vec3(dot(col, vec3(0.34))), 0.1 * side);
  col *= mix(0.72, 1.0, smoothstep(0.0, 2.4, v));
  if (kind > 1.5) return col * (kind > 2.5 ? 1.0 : 1.08);
  float gh = st < 0.5 ? 3.9 : st < 1.5 ? 3.2 : st < 2.5 ? 4.5 : st < 3.5 ? 4.4 : st < 4.5 ? 3.4 : 3.0;
  float fv = v - gh;
  float ground = step(fv, 0.0);
  float fi = floor(fv / fh);
  gPWw = min(gPW, 1.0 - gPK1 * step(fi, 3.5));          // side/back walls: near window units cover rows <= floor 3 (ground row = -1); floor 4+ stays painted
  float fy = ground > 0.5 ? v : fv - fi * fh;           // height inside the floor
  float fvar = fract(seed * 0.137);                      // per-lot variant
  float vq = fract(seed * 0.0731 + 0.3);

  // ---------------- sparse side / back walls
  if (side > 0.5 || st > 4.5) {
    float bw = 3.6 + 1.4 * fract(seed * 0.31);
    float bi = floor(u / bw);
    float r = bh2(vec2(bi + seed * 3.0, fi * 2.0 + ground));
    vec2 q = vec2(u - (bi + 0.5) * bw, (ground > 0.5 ? v - 1.9 : fy - fh * 0.52));
    float has = step(0.4, r);
    if (has > 0.5) { gSX = q.x; gSD = -q.y - 0.55; gSW = 0.45; }   // [wallx]
    if (uATOn > 0.5) {                      // photo windows / doors on the plain side walls
      float dqA = 1.0 - smoothstep(0.04, 0.22, e);
      float pk = fract(r * 13.7 + seed * 0.137), wt = st > 1.5 && st < 2.5 ? 1.0 : 0.0;
      if (has > 0.5) atPaint(col, wall, wt, pk, q, vec2(0.95, 1.1), e, dqA, fract(r * 31.7 + 0.13), fract(seed * 0.37) - 0.5);
      if (ground > 0.5 && has < 0.5 && r < 0.3) atPanel(col, 2.0, pk, vec2(u - (bi + 0.5) * bw, v - 1.1), vec2(0.9, 2.1), e, 0.0, gPW);
      return col;
    }
    float w = bx(q, vec2(0.45, 0.55), e) * has;
    float wi = bx(q, vec2(0.37, 0.47), e) * has;
    vec3 sg = mix(SRGB(58, 68, 78), SRGB(118, 134, 146), smoothstep(-0.5, 0.5, q.y) * 0.7);
    vec3 sfr = fract(seed * 0.37) < 0.5 ? SRGB(226, 222, 210) : SRGB(120, 112, 100);
    sg = fract(r * 11.0) < 0.2 ? SRGB(80, 112, 84) * (0.8 + 0.2 * step(0.5, fract(q.y * 9.0))) : sg;
    col = mix(col, sfr, w);
    col = mix(col, sg, wi);
    if (uBQ > 0.5) col = mix(col, col * 0.7, bx(q + vec2(0.0, 0.62), vec2(0.5, 0.1), e) * has * 0.6);
    if (ground > 0.5 && has < 0.5 && r < 0.3) col = mix(col, SRGB(70, 60, 52), bx(vec2(u - (bi + 0.5) * bw, v - 1.1), vec2(0.45, 1.05), e));
    return col;
  }

  // ---------------- shop band (tube houses, tập thể): shutter / open shop + sign
  if (ground > 0.5 && (st < 0.5 || (st > 3.5 && st < 4.5))) {
    float pc = gPC;
    if (pc > 5.5) {                         // civic POI: plain plastered ground floor with one wooden double door, no shop, no sign
      float dr = bx(vec2(u - L * 0.5, v - 1.15), vec2(min(0.8, L * 0.3), 1.15), e);
      return mix(col, mix(SRGB(84, 62, 44), SRGB(58, 42, 30), step(abs(u - L * 0.5), 0.02)), dr);
    }
    float margin = 0.28;
    float shT = gh - 0.95 - 0.95 * step(0.45, bh2(vec2(seed, 2.7))) * bh2(vec2(seed, 3.3));   // shutter top differs per shop
    margin = 0.18 + 0.5 * bh2(vec2(seed, 4.1)) * step(0.5, bh2(vec2(seed, 4.7)));
    float inShop = bx(vec2(u - L * 0.5, v - shT * 0.5), vec2(L * 0.5 - margin, shT * 0.5), e);
    float rr = bh2(vec2(seed, 9.1));
    vec3 shutCol = pickCol(fract(seed * 0.37), SRGB(122, 124, 126), SRGB(84, 104, 116), SRGB(84, 108, 92), SRGB(134, 94, 80));
    float open = step(0.5, rr);
    if (pc > 0.5) open = abs(pc - 2.0) < 0.5 ? step(0.8, rr) : 1.0;            // shutter class: mostly closed; glass/eatery/office/hotel: open fronts
    float dqs = 1.0 - smoothstep(0.05, 0.3, e);
    float rib = 0.82 + 0.18 * smoothstep(0.1, 0.5, abs(fract(v * 12.0) - 0.5) * 2.0) * mix(0.5, 1.0, dqs);   // roll-up shutter slats
    vec3 shop = shutCol * rib * (0.8 + 0.2 * smoothstep(0.0, 1.2, v));
    shop *= 1.0 - 0.18 * step(0.7, bn(vec2(u * 0.8 + seed, v * 0.35)));                                    // grime on the slats
    // open shop: rolled-up shutter box on top, lit interior with shelves and goods, dark counter at the bottom
    float litK = fract(seed * 5.0);
    vec3 wallIn = mix(SRGB(38, 33, 29), SRGB(84, 72, 58), 0.35 + 0.5 * litK);
    vec2 gc = floor(vec2(u / 0.26, v / 0.34));
    float gr = bh2(gc + seed * 3.0);
    vec3 inner = wallIn * (0.85 + 0.15 * gr);                                         // D25: generic dark interior, no trade goods / colour blocks
    inner = mix(inner, SRGB(40, 34, 30), (1.0 - smoothstep(0.5, 0.9, v)) * 0.6 + smoothstep(0.0, 1.0, abs(u - L * 0.5) / L) * 0.15);
    inner = mix(inner, shutCol * rib * 0.9, step(shT * (0.4 + 0.4 * fract(seed * 3.7)), v));      // half-open roll-up shutter
    float gate = step(0.84, abs(fract(u / 0.13) - 0.5) * 2.0) * step(0.5, fract(seed * 9.1)) * dqs;   // folding gate bars on some shops
    inner = mix(inner, SRGB(46, 48, 50), gate * 0.8 * step(v, shT * 0.55));
    shop = mix(shop, inner, open * step(0.12, v) * step(u, L - 0.3));
    float isE = step(abs(pc - 3.0), 0.5);
    if (pc > 0.5 && abs(pc - 2.0) > 0.5) {  // POI fronts (D25: generic look only): glazed shop / office / hotel door, lit open eatery
      float isG = step(abs(pc - 1.0), 0.5), isO = step(abs(pc - 4.0), 0.5), isH = step(abs(pc - 5.0), 0.5), glz = isG + isO + isH;
      vec3 gl3 = mix(SRGB(50, 60, 68), SRGB(116, 128, 138), clamp(smoothstep(0.2, shT, v) * 0.6 + 0.3 * bn(vec2(u * 0.3 + seed, v * 0.2)), 0.0, 1.0));   // sky in the glass
      vec3 inL = mix(inner, inner * 1.6 + SRGB(20, 15, 8), isE + 0.6 * isG + 0.5 * isH);     // lit interior: eatery warm, shop / hotel softer
      vec3 fr = mix(inL, mix(inL, gl3, 0.5 + 0.4 * isO), glz);
      float pit = isO > 0.5 ? 1.1 : 1.0 + 0.4 * fract(seed * 2.3);
      float frm = step(1.0 - 0.12 / pit, abs(fract((u - margin) / pit) - 0.5) * 2.0) + isG * (step(abs(v - 2.18), 0.04) + step(v, 0.3)) + isO * step(v, 0.14);
      fr = mix(fr, SRGB(170, 172, 170), clamp(frm, 0.0, 1.0) * glz * dqs * gPW);          // aluminium frames (near cells: real frames)
      fr = mix(fr, mix(wall * 0.9, fr, bx(vec2(u - L * 0.5, v - 1.2), vec2(min(0.85, L * 0.25), 1.2), e)), isH);   // hotel: one glass door
      float si = floor(u / 0.42);
      fr = mix(fr, pickCol(fract(si * 0.37 + seed), SRGB(140, 82, 74), SRGB(84, 100, 128), SRGB(120, 130, 118), SRGB(150, 140, 104)),
               step(v, 0.45) * step(0.55, bh2(vec2(si, seed))) * isE * 0.8 * dqs * gPW);   // eatery: low stool stacks by the door
      shop = fr;
    }
    if (uATOn > 0.5 && open < 0.5) {         // closed shop: photo shop front (roll-up, grille, wooden doors), repeated across the width, alternate panels mirrored
      float pk = fract(seed * 0.173 + 0.31), a = atAspect(3.0, pk);
      float bW = L - 2.0 * margin, n = clamp(floor(bW / (shT * a) + 0.5), 1.0, 7.0), pw = bW / n;
      float xx = u - (L * 0.5 - bW * 0.5), pi2 = clamp(floor(xx / pw), 0.0, n - 1.0);
      atPanel(col, 3.0, pk, vec2(xx - (pi2 + 0.5) * pw, v - shT * 0.5), vec2(pw, shT), e, mod(pi2, 2.0), 1.0);
      col = mix(col, col * 0.7, bx(vec2(u - L * 0.5, v - shT - 0.05), vec2(bW * 0.5, 0.08), e) * 0.5);   // lintel shadow
    } else col = mix(col, shop, inShop);
    // sign band
    // faded board with thin letter strokes (muted, no saturated blocks); ~40% of lots only get a plain lintel
    float sgY = min(shT + 0.45, gh - 0.3), hasSg = step(0.4, bh2(vec2(seed, 6.3)));
    vec3 signCol = pickCol(fract(seed * 0.53), SRGB(150, 140, 126), SRGB(122, 126, 128), SRGB(164, 152, 130), SRGB(140, 134, 124));   // D25: muted neutral boards, no brand-like colours
    float tidy = step(0.5, pc) * step(0.5, abs(pc - 2.0)) * (1.0 - isE);                                  // glass / office / hotel: one plain board
    if (tidy > 0.5) { hasSg = 1.0; signCol = pickCol(fract(seed * 0.71), SRGB(188, 186, 180), SRGB(146, 150, 152), SRGB(92, 96, 100), SRGB(170, 162, 148)); }
    signCol = mix(signCol, wall, 0.45) * (0.82 + 0.18 * bn(vec2(u * 0.6 + seed, v * 0.4)));
    float sg = bx(vec2(u - L * 0.5, v - sgY), vec2(L * 0.5 - 0.12, 0.28), e);
    col = mix(col, hasSg > 0.5 ? signCol : wall * 0.86, sg * (hasSg > 0.5 ? 0.9 : 0.55));
    if (hasSg > 0.5 && tidy < 0.5) {
      // D25: only faint weathered blotches, nothing letter-like
      float tx = smoothstep(0.6, 0.85, bn(vec2(u * 1.1 + seed * 5.0, (v - sgY) * 2.5))) * step(abs(v - sgY), 0.2) * step(0.4, u) * step(u, L - 0.4) * dqs;
      col = mix(col, signCol * 0.78, tx * 0.3);
    }
    if (isE > 0.5) {                        // eatery: striped awning (muted pair) over the opening
      vec3 aw = pickCol(fract(seed * 0.29), SRGB(150, 118, 106), SRGB(112, 124, 136), SRGB(160, 148, 116), SRGB(118, 132, 120));
      aw = mix(aw, SRGB(206, 202, 192), step(0.5, fract(u / 0.6)) * 0.7) * mix(0.75, 1.0, smoothstep(shT - 0.05, shT + 0.4, v));
      col = mix(col, aw, bx(vec2(u - L * 0.5, v - shT - 0.22), vec2(L * 0.5 - 0.12, 0.24), e) * gPF);   // near cells: the 3D awning replaces it
    }
    return col;
  }

  float bwid = st < 0.5 ? (L < 4.2 ? L : L < 6.4 ? L * 0.5 : L / 2.7) : st < 1.5 ? 2.5 : st < 2.5 ? max(L / max(2.0, floor(L / 3.5 + 0.5)), 2.6) : st < 3.5 ? 1.6 : 2.4;
  float nb = max(1.0, floor(L / bwid + 0.5));
  float hFl = bh2(vec2(fi * 1.9 + 3.0, seed * 1.1));                     // each storey may have another window count
  if (st < 1.5 || st > 3.5) nb = max(1.0, nb + (hFl > 0.82 ? 1.0 : hFl < 0.14 ? -1.0 : 0.0));
  bwid = L / nb;
  float bi = clamp(floor(u / bwid), 0.0, nb - 1.0);
  float bxl = u - (bi + 0.5) * bwid;
  vec2 id = vec2(bi + seed * 13.0, fi + ground * 7.0);
  float r = bh2(id * vec2(1.7, 2.9) + seed);
  float r2 = bh2(id * vec2(3.3, 1.3) + seed * 2.0);

  // ---------------- French colonial: tall windows, green louvred shutters, cornice lines, pilasters
  if (st > 1.5 && st < 2.5) {
    float ww = min(bwid * 0.42, 1.25), wh = (ground > 0.5 ? gh : fh) * 0.62;
    float sill = ground > 0.5 ? 0.55 : 0.32 * fh;
    vec2 q = vec2(bxl, fy - sill - wh * 0.5);
    gSX = bxl; gSD = sill - fy; gSW = ww * 0.5;   // [wallx]${FR_KIT /* [facades] */}
    if (uATOn > 0.5) {                      // photo French window (louvred shutters, casement): fitted into the old opening plus the shutter leaves
      float pk = bh2(vec2(fi * 3.7 + 1.0, seed * 2.1)) * 0.55 + 0.45 * bh2(vec2(bi * 1.3 + fi * 3.7, seed * 2.1));
      atPaint(col, wall, 1.0, pk, q, vec2(min(bwid * 0.85, ww * 1.9), wh), e, 1.0 - smoothstep(0.04, 0.22, e), r2, fract(seed * 0.37) - 0.5);
    } else {                                // one tail below for both window paths ([facades]: one kit call site = one inlined copy)
    float win = bx(q, vec2(ww * 0.5, wh * 0.5), e);
    float frame = win - bx(q, vec2(ww * 0.5 - 0.07, wh * 0.5 - 0.07), e);
    vec3 glass = mix(SRGB(48, 62, 76), SRGB(120, 150, 170), smoothstep(-0.4, 0.4, q.y) * 0.5 + 0.2 * r2);
    glass = mix(glass, SRGB(240, 200, 130), step(0.9, r2) * 0.55);
    float mull = step(abs(q.x), 0.03) + step(abs(abs(q.y) - wh * 0.1), 0.025);
    vec3 shutC = mix(SRGB(70, 110, 78), SRGB(98, 126, 82), fract(seed * 0.29));
    float open = step(0.2, r);
    float shW = ww * 0.5;
    float sh = bx(vec2(abs(q.x) - ww * 0.5 - shW * 0.5 - 0.02, q.y), vec2(shW * 0.5, wh * 0.5), e) * open;
    float louv = 0.7 + 0.3 * smoothstep(0.2, 0.8, abs(fract(q.y * 12.0) - 0.5) * 2.0);
    col = mix(col, shutC * (uBQ > 0.5 ? louv : 0.85), sh);
    col = mix(col, mix(glass, SRGB(235, 232, 220), clamp(mull, 0.0, 1.0)), win);
    col = mix(col, SRGB(240, 238, 228), frame);
    gl = win * (1.0 - clamp(mull, 0.0, 1.0)) * (1.0 - frame);
    col = mix(col, col * 1.15 + 0.05, bx(vec2(bxl, fy - sill + 0.04), vec2(ww * 0.5 + 0.1, 0.05), e));           // sill
    }${FR_AFTER /* [facades] */}
    float pil = max(step(u, 0.5), step(L - 0.5, u));
    col = mix(col, wall * 1.12 + 0.04, pil * 0.6);
    float band = step(fy, 0.14) * (1.0 - ground) + step(fh - 0.28, fy) * (1.0 - ground);
    col = mix(col, wall * 1.12 + 0.03, band * 0.7);
    if (ground > 0.5) col *= 0.92 + 0.08 * step(0.5, fract(v * 2.0));                                          // rusticated joints
    return col;
  }

  // ---------------- modern [glass]: curtain wall / ribbon / punched windows, tinted glass, frames, dirt (web/src/glass.js)
  if (st > 2.5 && st < 3.5) {${GLASS_MODERN}${GLASS_ROOM}
    return col;
  }

${SH_KIT /* [facades] */}
  // ---------------- tube house / old house / tập thể: windows with balcony, cage, shutter, AC, laundry
  float old = step(0.5, st) * step(st, 1.5);
  float tt = step(3.5, st);
  float szF = 0.86 + 0.3 * bh2(vec2(fi * 2.3 + 1.0, seed * 0.7)), szH = 0.9 + 0.22 * bh2(vec2(fi * 0.9 + 5.0, seed * 1.7));
  float ww = (old > 0.5 ? 1.25 : tt > 0.5 ? 1.5 : clamp(bwid * 0.68, 1.1, 2.6)) * szF;
  float wh = (old > 0.5 ? 1.5 : tt > 0.5 ? 1.35 : fh * 0.58) * szH;
  float sill = (old > 0.5 ? 0.9 : tt > 0.5 ? 0.9 : fh * 0.22) + (bh2(id + seed * 2.0) - 0.5) * 0.3;
  ww = min(ww, bwid - 0.35);
  if (ground > 0.5) {                       // old house ground floor: door
    vec2 qd = vec2(bxl, v - 1.1);
    if (uATOn > 0.5) {
      float pk = fract(seed * 0.211 + 0.17);
      atPanel(col, 2.0, pk, qd, vec2(1.15, 2.2), e, 0.0, gPW * step(bi, 0.5));
      if (bi > 0.5) atPaint(col, wall, 0.0, fract(r * 9.3 + seed * 0.11), vec2(bxl, v - 1.6), vec2(0.9, 1.0), e, 1.0 - smoothstep(0.04, 0.22, e), r2, fract(seed * 0.37) - 0.5);
      return col;
    }
    col = mix(col, SRGB(96, 64, 44), bx(qd, vec2(0.6, 1.1), e) * step(bi, 0.5));
    float w0 = bx(vec2(bxl, v - 1.6), vec2(0.45, 0.5), e) * step(0.5, bi);
    return mix(col, SRGB(70, 52, 40), w0);
  }
  vec2 q = vec2(bxl, fy - sill - wh * 0.5);
  float win0 = bx(q, vec2(ww * 0.5, wh * 0.5), e);
  // some bays are bricked up, or hold a vent / an AC hole instead of a window
  float rb = bh2(id * vec2(2.1, 7.7) + seed * 1.3);
  float blank = step(rb, 0.06), vent = step(0.06, rb) * step(rb, 0.11), acH = step(0.11, rb) * step(rb, 0.16);
  float hole = blank + vent + acH;
  if (hole < 0.5) { gSX = bxl; gSD = sill - fy; gSW = ww * 0.5; }   // [wallx]
  bool phW = uATOn > 0.5;                 // photo windows replace the drawn glass / frame / shutter
  float win = phW ? 0.0 : win0 * (1.0 - hole);
  float lit = step(0.86, r2);
  vec3 glass = mix(SRGB(44, 56, 66), SRGB(110, 135, 152), smoothstep(-0.4, 0.5, q.y) * 0.6 * r2);
  glass = mix(glass, SRGB(250, 214, 150), lit * 0.5);
  glass = mix(glass, SRGB(16, 18, 20), step(0.6, r2) * step(r2, 0.74) * 0.92);   // dark open interiors
  vec3 curtain = pickCol(fract(r * 7.0), SRGB(230, 220, 200), SRGB(200, 120, 110), SRGB(120, 160, 190), SRGB(236, 236, 230));
  glass = mix(glass, curtain, step(0.55, r) * step(r, 0.7) * 0.8);
  float mull = step(abs(q.x), 0.03) * step(0.0, fvar - 0.35);
  float frameW = 0.07;
  float frame = (win0 - bx(q, vec2(ww * 0.5 - frameW, wh * 0.5 - frameW), e)) * (1.0 - hole) * (phW ? 0.0 : 1.0);
  float fvw = mix(fvar, bh2(id * vec2(4.3, 1.1) + seed), step(0.72, bh2(id * vec2(1.3, 6.1) + seed)));   // odd frame colours
  vec3 frameC = fvw < 0.5 ? SRGB(238, 238, 232) : (fvw < 0.8 ? SRGB(110, 78, 52) : SRGB(170, 175, 178));
  col = mix(col, mix(glass, frameC, clamp(mull, 0.0, 1.0)), win);
  col = mix(col, frameC, frame);
  if (phW && hole < 0.5) {
    float pickW = mix(bh2(vec2(fi * 3.7 + 1.0, seed * 2.1)), bh2(vec2(bi * 1.3 + fi * 3.7, seed * 2.1)), step(0.5, fract(seed * 0.37)));
    atPaint(col, wall, 0.0, pickW, q, vec2(ww, wh), e, 1.0 - smoothstep(0.04, 0.22, e), bh2(id * vec2(6.1, 2.7) + seed * 3.0), fract(seed * 0.37) - 0.5);
  }
  col = mix(col, wall * 0.86 + vec3(0.02), win0 * blank * 0.9);                                       // bricked-up window
  col = mix(col, col * 0.6, (win0 - bx(q, vec2(ww * 0.5 - 0.06, wh * 0.5 - 0.06), e)) * blank);
  float ventB = bx(q + vec2(0.0, wh * 0.25), vec2(0.3, 0.2), e) * vent;
  col = mix(col, mix(SRGB(46, 46, 48), SRGB(120, 120, 118), step(0.5, fract(q.y * 14.0))), ventB);
  col = mix(col, SRGB(26, 24, 24), bx(q + vec2(0.0, wh * 0.2), vec2(0.17, 0.17), e) * acH);        // AC pipe hole
  col = mix(col, SRGB(232, 232, 228), bx(q + vec2(0.0, wh * 0.25), vec2(0.5, 0.2), e) * acH * step(0.5, r));
  gl = win * (1.0 - frame) * (1.0 - clamp(mull, 0.0, 1.0));
  // closed wooden / tôn shutter on some windows
  float shut = step(r, 0.22) * win;
  vec3 shutC = pickCol(fract(seed * 0.41), SRGB(70, 110, 78), SRGB(120, 86, 60), SRGB(150, 155, 150), SRGB(90, 120, 150));
  col = mix(col, shutC * (0.8 + 0.2 * step(0.5, fract(q.y * 10.0))), shut);
  gl *= 1.0 - step(r, 0.22);
  // iron cage (chuồng cọp) on the whole lot when fvar says so, and on tập thể windows
  if (uBQ > 0.0 && ((fvar > 0.45 && fvar < 0.7) || tt > 0.5)) {
    vec2 cq = vec2(bxl, fy - sill - wh * 0.5);
    float cage = bx(cq, vec2(ww * 0.5 + 0.18, wh * 0.5 + 0.15), e) * mix(gPF, 1.0, old * step(0.5, fi)) * (1.0 - hole);
    float grid = max(step(fract(cq.x * 5.0 + 0.5), 0.14), step(fract(cq.y * 4.0 + 0.5), 0.14));
    float edge = cage - bx(cq, vec2(ww * 0.5 + 0.1, wh * 0.5 + 0.08), e);
    vec3 iron = mix(SRGB(60, 52, 48), SRGB(120, 70, 40), fract(seed * 3.0));
    col = mix(col, iron, clamp(edge + cage * grid * 0.7, 0.0, 1.0) * 0.9);
  }
  // balcony slab + rail at the sill of some lots
  if (fvar > 0.7 && tt < 0.5 && old < 0.5 && gCB < 0.5 && uATOn > 0.5 && uCntB.x > 1.5) {   // one balcony cell would stretch over whole walls
    atPanelB(col, 4.0, 0.0, vec2(u - L * 0.5, fy - 0.45), vec2(max(L - 0.3, 1.0), 0.95), e, gPF);
  } else if (fvar > 0.7 && tt < 0.5 && old < 0.5 && gCB < 0.5) {
    float slab = bx(vec2(u - L * 0.5, fy - 0.1), vec2(L * 0.5 - 0.15, 0.12), e) * gPF;
    float rail = bx(vec2(u - L * 0.5, fy + 0.45), vec2(L * 0.5 - 0.15, 0.4), e) * step(0.5, fract(u * 5.0)) * gPF;
    col = mix(col, wall * 0.75, slab);
    col = mix(col, SRGB(40, 40, 42), rail * 0.8);
  }
  if (tt > 0.5) {  // long concrete balcony ledge each floor
    col = mix(col, wall * 0.62, bx(vec2(u - L * 0.5, fy - 0.08), vec2(L * 0.5, 0.1), e) * gPF);
    if (uBQ > 0.0 && r > 0.8) col = mix(col, pickCol(fract(r * 9.0), SRGB(200, 60, 60), SRGB(60, 100, 190), SRGB(240, 240, 230), SRGB(240, 200, 60)),
                                       bx(vec2(bxl, fy - 0.9), vec2(0.5, 0.35), e) * gPF);
  }
  // AC unit / plant / laundry accents
  float acc = bh2(id * vec2(5.1, 2.3) + seed);
  if (acc < 0.2) { gAX = bxl + ww * 0.5 + 0.45; gAD = sill - 0.3 - fy; }   // [wallx]
  if (acc < 0.2) col = mix(col, SRGB(236, 236, 232), bx(vec2(bxl + ww * 0.5 + 0.45, fy - sill - 0.1), vec2(0.38, 0.22), e) * gPF);
  else if (acc < 0.3 && uBQ > 0.0) col = mix(col, SRGB(58, 120, 60), bx(vec2(bxl, fy - sill + 0.12), vec2(ww * 0.45, 0.2), e));
  else if (acc < 0.36 && uBQ > 0.0) col = mix(col, pickCol(fract(acc * 40.0), SRGB(220, 70, 70), SRGB(70, 110, 200), SRGB(240, 235, 220), SRGB(230, 190, 60)),
                                               bx(vec2(bxl + 0.3, fy - sill - wh * 0.45), vec2(0.45, 0.4), e) * step(0.5, fract(q.x * 3.0)) * gPF);
  return col;
}

// ---------------- weathering: Hanoi grime, by typology (old quarter heaviest, modern lightest)
float wxK(float st, float kind) {
  float k = st < 0.5 ? 1.0 : st < 1.5 ? 1.15 : st < 2.5 ? 0.8 : st < 3.5 ? 0.3 : st < 4.5 ? 1.2 : 0.7;
  return k * uWx * (1.0 + 0.12 * step(0.5, kind));
}
vec3 wxDesat(vec3 c, float k) { float l = dot(c, vec3(0.299, 0.587, 0.114)); return mix(c, vec3(1.0, 0.93, 0.82) * l, k); }

// Painted walls: palette toward grey-brown, repaint shifts per storey, mottling, water streaks under slabs and sills,
// rising damp, dark corners, peeled plaster showing brick.
vec3 weatherWall(vec3 c, vec2 p, float seed, float st, float kind, float fh, float L, float dq, float wk) {
  float u = p.x, v = p.y;
  float gh = st < 0.5 ? 3.9 : st < 1.5 ? 3.2 : st < 2.5 ? 4.5 : st < 3.5 ? 4.4 : st < 4.5 ? 3.4 : 3.0;
  float fv = v - gh;
  float ground = step(fv, 0.0);
  float fi = floor(fv / fh);
  float flr = ground > 0.5 ? gh : fh;
  float fy = ground > 0.5 ? v : fv - fi * fh;
  c = wxDesat(c, (0.32 + 0.14 * wk) * min(uWx, 1.0)) * (1.0 - 0.08 * min(wk, 1.2));
  c *= mix(vec3(1.0), vec3(1.06, 1.0, 0.9), 0.6 * min(wk, 1.0));          // warm grey-brown, like aged render
  // repaint: each storey (and part of it) was painted at another time
  float hF = bh2(vec2(fi * 1.7 + 11.0, seed));
  float seg = bh2(vec2(fi * 3.1 + seed, floor(u / max(1.5, L * 0.45))));
  float sh = (hF - 0.5) * (0.4 + 0.6 * seg);
  c *= 1.0 + sh * 0.24 * wk;
  c += vec3(sh * 0.03, sh * 0.012, -sh * 0.03) * wk;
  // mottling + fine grain
  c *= 1.0 + (bn(p * vec2(1.1, 0.17) + seed * 2.3) - 0.5) * 0.2 * wk * (1.0 - 0.7 * step(1.5, kind));          // vertical, soft: water runs down
  float dmpP = smoothstep(0.5, 0.85, bn(p * vec2(0.45, 0.2) + seed * 5.0 + 3.0));   // big damp patches, darker toward the base
  c *= 1.0 - 0.2 * wk * dmpP * (1.0 - step(1.5, kind)) * (0.35 + 0.65 * (1.0 - smoothstep(0.0, 7.0, v)));
  c *= 1.0 + (bn(p * 3.1 + seed) - 0.5) * 0.16 * wk * dq;
  c *= 1.0 + (bn(p * 17.0 + seed) - 0.5) * 0.12 * dq;
  // water streaks: below the slab above, and below the sills
  float sA = bn(vec2(u * 4.5 + seed * 7.0, v * 0.30));
  float sB = bn(vec2(u * 13.0 + seed * 3.0, v * 0.55));
  float sk = smoothstep(0.50, 0.85, sA * 0.65 + sB * 0.45);
  float sill = st < 0.5 ? fh * 0.28 : st < 1.5 ? 1.1 : st < 2.5 ? 0.32 * fh : st < 3.5 ? 0.0 : 0.95;
  float rampS = exp(-(flr - fy) * 0.55) * step(0.35, fy);
  float rampW = fy < sill && sill > 0.01 && ground < 0.5 ? exp(-(sill - fy) * 1.7) : 0.0;
  float trim = step(1.5, kind);                                    // slab edges, soffits, coping: plain plaster, no blotches
  float streak = mix(sk * max(max(rampS * 0.9, rampW), 0.22), sk * 0.2, trim);
  c = mix(c, c * vec3(0.55, 0.58, 0.53), clamp(0.8 * wk * streak, 0.0, 0.9));
  // rising damp at the base + soot / splash
  float dEdge = 0.45 + 0.8 * bn(vec2(u * 1.7 + seed, 4.0));
  float damp = (1.0 - smoothstep(dEdge * 0.5, dEdge, v)) * step(kind, 1.5);
  c = mix(c, c * vec3(0.52, 0.56, 0.48), clamp(damp * 0.6 * wk, 0.0, 0.8));
  c *= 1.0 - 0.18 * wk * (1.0 - smoothstep(0.0, 0.35, v)) * step(0.55, bn(p * vec2(22.0, 16.0) + seed));
  // corners: moss / black mould
  float cd = min(u, L - u);
  float cm = 1.0 - smoothstep(0.0, 0.3 + 0.9 * bn(vec2(v * 0.8 + seed, 7.0)), cd);
  c = mix(c, SRGB(40, 46, 36), clamp(cm * 0.5 * wk, 0.0, 0.7));
  // edge wear: dirt band just inside the corner, worn light plaster on the arris, chipped plaster patches
  float eb = smoothstep(0.05, 0.18, cd) * (1.0 - smoothstep(0.22, 0.6, cd));
  c *= 1.0 - 0.2 * wk * eb * (0.5 + 0.8 * bn(vec2(v * 1.3 + seed, cd * 3.0)));
  c = mix(c, c * 1.16 + 0.015, (1.0 - smoothstep(0.0, 0.07, cd)) * 0.55 * min(wk, 1.0));
  float chip = (1.0 - smoothstep(0.0, 0.05 + 0.2 * bn(vec2(v * 2.4 + seed * 3.0, 2.0)), cd)) * smoothstep(0.58, 0.7, bn(vec2(v * 1.6 + seed * 5.0, 6.0)));
  // peeled plaster -> bare plaster rim -> brick: few large irregular blotches, mostly at the base, corners and under sills
  float pl = bh2(vec2(seed, 5.5));
  vec2 pw = p + vec2(0.9, 1.6) * vec2(bn(p * vec2(0.9, 0.4) + seed), bn(p * vec2(0.9, 0.4) + seed + 17.0));   // domain warp: ragged, mostly vertical
  float x = bn(pw * vec2(0.8, 0.2) + seed * 4.0) * 0.7 + bn(pw * vec2(2.4, 0.7) + seed * 9.0) * 0.3 + (bn(p * 9.0 + seed) - 0.5) * 0.07 * dq;
  float zone = 0.17 * (1.0 - smoothstep(0.3, 1.8, v)) + 0.08 * (1.0 - smoothstep(0.1, 0.9, cd)) + 0.07 * rampW + 0.06 * rampS;
  float thr = 0.80 - 0.04 * pl - zone;
  float gate = smoothstep(0.6, 1.0, wk) * step(0.4, pl) * (kind > 1.5 ? 0.0 : 1.0);
  float outer = smoothstep(thr, thr + 0.02, x) * gate;
  float inner = smoothstep(thr + 0.03, thr + 0.05, x) * gate;
  gWPeel = inner;   // walldetail: photo brick here
  float row = floor(v / 0.075);
  vec2 bc = vec2(u / 0.22 + 0.5 * row, row);
  float mortar = max(step(fract(bc.x), 0.07), step(fract(v / 0.075), 0.14));
  vec3 brick = mix(SRGB(132, 84, 64), SRGB(96, 62, 50), bh2(floor(bc))) * (0.8 + 0.3 * bn(p * 9.0));
  brick = mix(SRGB(120, 80, 64), mix(brick, SRGB(168, 158, 142), mortar), dq);
  c = mix(c, c * 1.14 + 0.02, outer * 0.55);                                                           // bare plaster rim: lighter, not grey
  c = mix(c, brick, inner * 0.92);
  c = mix(c, mix(SRGB(150, 146, 134), brick, 0.55 * dq), chip * smoothstep(0.25, 0.8, wk));
  return c;
}

// Tiny height field (metres) for bump: render stepped slightly per storey, trowel mottling, stucco grain. Not planar, not busy.
float wallBump(vec2 p, float seed, float st, float kind, float fh, float aa) {
  float gh = st < 0.5 ? 3.9 : st < 1.5 ? 3.2 : st < 2.5 ? 4.5 : st < 3.5 ? 4.4 : st < 4.5 ? 3.4 : 3.0;
  float fv = p.y - gh;
  float fi = floor(fv / fh);
  float k = 1.0 - smoothstep(0.04, 0.2, aa);
  float h = (bh2(vec2(fi * 1.3 + 2.0, seed)) - 0.5) * 0.035 * step(0.0, fv);           // each storey rendered at its own thickness
  h += (bn(p * vec2(1.4, 0.9) + seed * 2.0) - 0.5) * 0.03 * uWx;
  h += bn(p * 13.0 + seed) * 0.006 * k * uWx;
  return h * step(kind, 1.5);
}

vec3 facadeFar(vec3 wc, float st, float kind) {
  float wk = wxK(st, kind);
  return wxDesat(wc, (0.32 + 0.14 * wk) * min(uWx, 1.0)) * mix(vec3(1.0), vec3(1.06, 1.0, 0.9), 0.6 * min(wk, 1.0)) * (1.0 - 0.08 * min(wk, 1.2)) * (1.0 - 0.07 * wk) * (kind < 1.5 ? 0.82 : 1.0);
}

vec3 facade(vec2 p, vec3 wall, float seed, float st, float kind, float fh, float L, float e, out float gl) {
  float wk = wxK(st, kind);
  float dq = 1.0 - smoothstep(0.04, 0.22, e);
  vec3 w = weatherWall(wall, p, seed, st, kind, fh, L, dq, wk);
  gAM = 0; gBM = 0;
  vec3 col = facade0(p, w, seed, st, kind, fh, L, e, gl);
  atFinish(col);${GLASS_TINT /* [glass] */}
  gWM = wdWallMask(col, w);   // walldetail: plain-wall share of the pixel
  if (uWear > 0.0) col = wxWall(col, w, p, seed, st, kind, fh, e, uWear * clamp(wk * 2.0, 0.0, 1.3));   // [wallx]
  col = wxDesat(col, 0.3 * wk);                           // faded paint, dull signs and shutters
  return col * (1.0 - 0.06 * wk);
}
`;

// Fresnel reflection of the sky / environment on photo glass, darker toward the street (opposite buildings) and low in each pane.
const GLASS_REFL = /* glsl */`
#if defined( USE_ENVMAP ) && defined( ENVMAP_TYPE_CUBE_UV )
if (gGlR > 0.003) {
  vec3 nG = geometryNormal;${GLASS_NRM}
  float nvG = saturate(dot(nG, geometryViewDir));
  float frG = 0.06 + 0.94 * pow(1.0 - nvG, 5.0);
  vec3 radG = getIBLRadiance(geometryViewDir, nG, 0.16);
  vec3 rwG = inverseTransformDirection(reflect(-geometryViewDir, nG), viewMatrix); float ryG = rwG.y;
  radG = mix(radG, radG * vec3(0.24, 0.23, 0.22) + 0.01, smoothstep(0.42, -0.1, ryG) * 0.85);   // reflected ray goes down: street + facades across
  radG *= mix(0.5, 1.0, smoothstep(0.0, 0.5, gPY));${GLASS_STREET}                                              // lower part of the pane mirrors the buildings opposite
  reflectedLight.indirectSpecular += radG * (0.05 + 1.1 * frG) * gGlR;
}
#endif
`;

const ROOF = /* glsl */`
vec3 rxDesat(vec3 c, float k) { float l = dot(c, vec3(0.299, 0.587, 0.114)); return mix(c, vec3(1.0, 0.93, 0.82) * l, k); }
// Roof colour policy (also the far-away average): grey weathered concrete, tôn mostly rust red / faded green, dull tile.
// age = pipeline weathering 0..1 (_BA.z): old roofs are duller, darker, rustier.
vec3 roofBase(vec3 base, float seed, float type, float age) {
  float w = min(uWx, 1.0);
  vec3 b = rxDesat(base, (0.26 + 0.16 * age) * w) * (1.0 - 0.12 * age * w);
  if (type < 0.5) b = mix(b, SRGB(124, 121, 112), 0.55 * w);
  else if (type < 1.5) {
    float r = fract(seed * 0.37 + 0.11);
    vec3 t = r < 0.42 ? SRGB(150, 64, 50) : r < 0.70 ? SRGB(64, 104, 86) : r < 0.84 ? SRGB(126, 132, 132) : SRGB(122, 84, 62);
    b = mix(b, t, 0.35 * w);                     // the pipeline already tints tôn (rust / green / zinc): only nudge it
  } else if (type < 2.5) b = mix(b, SRGB(134, 72, 54), 0.3 * w) * (1.0 - 0.1 * w);
  return b;
}
vec3 roofCol(vec2 p, vec3 base, float seed, float type, float e, float age) {
  float n = bn(p * 0.7 + seed);
  float st = bn(p * 0.22 + seed * 2.0);
  float dq = 1.0 - smoothstep(0.04, 0.25, e);
  float w = min(uWx * (0.55 + 0.9 * age), 1.2);        // old roofs get far more stain / rust / moss than new ones
  vec3 col = roofBase(base, seed, type, age);
  if (type < 0.5) {                         // flat concrete: stains, damp patches, moss, small clutter
    col *= 0.8 + 0.28 * n;
    col = mix(col, col * 0.55, smoothstep(0.52, 0.85, st) * 0.75 * w);
    col = mix(col, SRGB(70, 82, 52), smoothstep(0.68, 0.86, bn(p * 0.55 + seed * 7.0)) * 0.4 * w);
    col *= 1.0 + (bn(p * 11.0 + seed) - 0.5) * 0.12 * dq;
    vec2 g = floor(p / 2.4); vec2 f = fract(p / 2.4);
    float h = bh2(g + seed);
    if (h > 0.9) col = mix(col, h > 0.96 ? SRGB(222, 222, 216) : SRGB(112, 112, 108), bx(f - 0.5, vec2(0.2, 0.14), e * 0.4) * gRP);
  } else if (type < 1.5) {                  // tôn: corrugation, sheet-to-sheet fading, seams, rust
    float cor = 0.8 + 0.2 * (uBQ > 0.0 ? sin(p.x * 14.0) * smoothstep(0.0, 0.6, 1.0 / max(e * 40.0, 1.0)) : 0.0);
    col *= cor * (0.82 + 0.3 * n);
    float sheet = bh2(vec2(floor(p.x / 0.9) + seed, floor(p.y / 2.4)));
    col *= 0.86 + 0.28 * sheet * w + 0.14 * (1.0 - w);
    float seam = step(fract(p.y / 1.2 + seed), 0.025);
    col = mix(col, col * 0.62, seam);
    float rust = smoothstep(0.5, 0.75, bn(p * 0.9 + seed * 3.0)) + seam * 0.5 * step(0.5, bn(p * 2.0 + seed));
    col = mix(col, SRGB(128, 66, 38), clamp(rust, 0.0, 1.0) * 0.55 * w);
    col = mix(col, col * 0.62, smoothstep(0.55, 0.9, st) * 0.55 * w);
    col = mix(col, SRGB(70, 80, 60), smoothstep(0.75, 0.9, bn(p * 0.6 + seed * 6.0)) * 0.25 * w);
  } else if (type < 2.5) {                  // tile: rows + column ridges + moss
    float rows = fract(p.y * 4.8), cols = fract(p.x * 5.0 + 0.5 * floor(p.y * 4.8));
    float t = 0.78 + 0.22 * smoothstep(0.0, 0.5, rows) * (0.75 + 0.25 * smoothstep(0.0, 0.2, abs(cols - 0.5) * 2.0));
    col *= t * (0.78 + 0.34 * n);
    col = mix(col, SRGB(66, 80, 50), smoothstep(0.55, 0.85, bn(p * 0.8 + seed * 5.0)) * 0.5 * w);
    col = mix(col, col * 0.6, smoothstep(0.6, 0.9, st) * 0.4 * w);
  } else {                                  // rooftop garden: weathered slab with soft weed / moss patches (no discrete pots)
    col = mix(col, SRGB(124, 121, 112), 0.4 * min(w, 1.0)) * (0.8 + 0.3 * n);
    col = mix(col, SRGB(74, 90, 56), smoothstep(0.55, 0.8, bn(p * 0.7 + seed * 3.0)) * 0.45);
    col = mix(col, col * 0.6, smoothstep(0.58, 0.85, st) * 0.6 * w);
    col *= 1.0 + (bn(p * 10.0 + seed) - 0.5) * 0.12 * dq;
  }
  return col;
}
`;

// glTF export flips v (1 - v), so undo it in the vertex shader to get metres again.
function patch(mat, kind) {
  if (mat.userData.bldgPatched) return;
  mat.userData.bldgPatched = true;
  mat.roughness = 0.9; mat.metalness = 0;
  mat.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, { uAT: U.uAT, uATN: U.uATN, uATM: U.uATM, uATOn: U.uATOn, uATDelight: U.uATDelight, uATNOn: U.uATNOn, uNearWin: U.uNearWin, uCntA: U.uCntA, uCntB: U.uCntB, uBQ: U.uBQ, uWx: U.uWx, uSoft: U.uSoft, uPoiDbg: U.uPoiDbg, uNear: U.uNear, uNearG: U.uNearG, uNearTex: U.uNearTex, uRP: U.uRP, uRPD: U.uRPD, uWear: U.uWear }, wxNoise, WD.uniforms, intU, fkU);   // walldetail uniforms; [interior] intU; [facades] fkU
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nattribute vec3 _ba; attribute float _bl; attribute float _el;\nvarying vec2 vBP; varying vec4 vBA; varying float vEL; varying vec2 vWXZ;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n vBP = vec2(uv.x, 1.0 - uv.y); vBA = vec4(_ba, _bl); vEL = _el; vWXZ = (modelMatrix * vec4(transformed, 1.0)).xz;');
    const body = kind === 'facade' ? `
      if (uNear > 0.5) {   // painted balconies/cages/ACs are off exactly where the real geometry of that 100 m cell is drawn
        vec2 cg = floor(vWXZ / 100.0) - uNearG.xy;
        float on = (cg.x >= 0.0 && cg.y >= 0.0 && cg.x < uNearG.z && cg.y < uNearG.w) ? texture2D(uNearTex, (cg + 0.5) / uNearG.zw).r : 0.0;
        gPF = 1.0 - on; gPW = on;   // gPW holds the near flag until kd is known (below)
      }
      vec2 bp = vBP; float aa = max(fwidth(bp.x), fwidth(bp.y));
      gDPX = dFdx(bp); gDPY = dFdy(bp);${INT_FAR_VIEW /* [interior] */}
      float e = max(aa * 0.7, 0.012);
      float sk = vBA.y; gCB = step(31.5, sk); sk -= 32.0 * gCB; float kd = floor((sk + 0.5) / 8.0); float sty = floor(sk - kd * 8.0 + 0.5);${FR_MAIN /* [facades] */}
      gPK1 = uNear > 0.5 ? gPW * uNearWin * step(0.5, kd) * step(sty, 4.5) : 0.0;   // kind-1 rule, applied per floor row in facade()
      gPW = uNear > 0.5 ? 1.0 - gPW * uNearWin * step(kd, 0.5) : 1.0;   // front walls: no painted photo window where the real window units are drawn
      float gGl = 0.0;
      vec3 wc = vColor.rgb;
      float Lw = vEL > 0.5 ? vEL : vBA.w;               // _EL (bevel-aware wall length) when the pipeline provides it${FR_TONE /* [facades] */}
      gPC = floor(vBA.z / 8.0); float fhz = vBA.z - 8.0 * gPC;   // _BA.z = floorH + 8 * POI class (pipeline/bldg.py ex_fh)
      if (uPoiDbg > 0.5) gPC = uPoiDbg > 1.5 ? uPoiDbg - 1.0 : floor(fract(vBA.x * 0.917 + 0.13) * 7.0);
      vec3 cc = facade(bp, wc, vBA.x, sty, kd, max(fhz, 2.5), max(Lw, 1.0), e, gGl);
      gH = wallBump(bp, vBA.x, sty, kd, max(fhz, 2.5), aa) + wxBump(bp, vBA.x, kd, aa);
      cc = wdWall(cc, bp, vBA.x, sty, kd, max(fhz, 2.5), max(Lw, 1.0), aa);   // walldetail: photo detail, grime, glass panes
      float fade = smoothstep(0.25, 1.1, aa);
      cc = mix(cc, facadeFar(wc, sty, kd)${GLASS_FAR /* [glass] */}, fade); gGl *= 1.0 - fade;
      if (uSoft > 0.0) {   // soft corners at any distance: the band widens with the pixel size so a far corner keeps a ~2 px dark/rounded edge
        float cdc = bp.x > Lw + 0.1 ? 99.0 : max(min(bp.x, Lw - bp.x), 0.0);   // u past _EL (walls cut at 63 m) is not a corner
        float rS = max(0.28, aa * 1.8);
        float tS = (1.0 - smoothstep(0.0, rS, cdc)) * (1.0 - step(1.5, kd)); tS *= tS;   // walls only (kind 0/1)
        float nzS = 0.45 + 0.9 * bn(vec2(bp.y * 0.3 + vBA.x * 7.0, 3.0));   // irregular along the height
        float chS = smoothstep(0.62, 0.74, bn(vec2(bp.y * 1.3 + vBA.x * 3.0, 9.0))) * (1.0 - smoothstep(0.0, 0.45, tS));   // chipped, lighter patch inside the band
        cc *= 1.0 - 0.34 * uSoft * tS * nzS;
        cc = mix(cc, cc * 1.22 + 0.02, chS * tS * uSoft * (1.0 - step(1.5, kd)));
        gH -= 0.5 * rS * tS * uSoft;              // bent normal at the arris (bump path)
        float tr = step(1.5, kd) * (1.0 - step(2.5, kd));                  // slabs / parapet trim: soot + rain grime
        cc *= 1.0 - 0.2 * uSoft * tr * (0.35 + 0.65 * bn(vec2(bp.x * 0.7 + vBA.x * 5.0, 1.0 + bp.y * 0.5)));
      }
      cc = wxMacro(cc, bp, kd, fade, uWear * clamp(wxK(sty, kd) * 2.0, 0.0, 1.3) * (1.0 - gGl), e);   // [wallx]
      gGlR *= 1.0 - fade;${GLASS_FARGL /* [glass] */} gNW *= 1.0 - fade; gEm *= 1.0 - fade;
      gGl = max(gGl, gGlR);
      diffuseColor.rgb = cc;` : `
      gRP = uRP > 0.5 ? smoothstep(uRPD.x, uRPD.y, length(vViewPosition)) : 1.0;
      vec2 bp = vBP; float aa = max(fwidth(bp.x), fwidth(bp.y));
      float e = max(aa * 0.7, 0.01);
      float gGl = 0.0;
      vec3 rc = vColor.rgb;
      vec3 cc = roofCol(bp, rc, vBA.x, vBA.y, e, vBA.z);
      cc = mix(cc, roofBase(rc, vBA.x, vBA.y, vBA.z) * 0.86, smoothstep(0.3, 1.2, aa));
      cc = wxRoof(cc, bp, vBA.x, vBA.y, e, vBA.z, aa);   // [wallx]
      diffuseColor.rgb = cc;`;
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\n' + COMMON + (kind === 'facade' ? WD_WALL_DECL + WX_WALL + FACADE + WD_WALL : ROOF + WX_ROOF))
      .replace('#include <map_fragment>', body)
      .replace('#include <color_fragment>', '')
      .replace('#include <normal_fragment_maps>', kind === 'facade' ? `#include <normal_fragment_maps>
      if (gNW > 0.001) {   // photo normal map in the wall frame (x along the wall, y up), from the screen derivatives of the wall coordinate
        vec3 q1 = dFdy(-vViewPosition), q0 = dFdx(-vViewPosition);
        vec3 q1p = cross(q1, normal), q0p = cross(normal, q0);
        vec3 Tt = q1p * gDPX.x + q0p * gDPY.x, Bt = q1p * gDPX.y + q0p * gDPY.y;
        float sc = inversesqrt(max(dot(Tt, Tt), max(dot(Bt, Bt), 1e-12)));
        vec3 pn = normalize(mat3(Tt * sc, Bt * sc, normal) * normalize(gNM * vec3(0.8, 0.8, 1.0)));
        normal = normalize(mix(normal, pn, gNW));
      }
      { vec3 dpx = dFdx(-vViewPosition), dpy = dFdy(-vViewPosition); float dhx = dFdx(gH), dhy = dFdy(gH);
        vec3 r1 = cross(dpy, normal), r2 = cross(normal, dpx); float det = dot(dpx, r1);
        normal = normalize(abs(det) * normal - sign(det) * (dhx * r1 + dhy * r2)); }` + WD_NORMAL : '#include <normal_fragment_maps>')
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n roughnessFactor = mix(roughnessFactor, 0.2, gGl);' + (kind === 'facade' ? WD_ROUGH : ''))
      .replace('#include <emissivemap_fragment>', kind === 'facade' ? '#include <emissivemap_fragment>\n totalEmissiveRadiance += gEm;' : '#include <emissivemap_fragment>')
      .replace('#include <lights_fragment_end>', kind === 'facade' ? '#include <lights_fragment_end>\n' + (Q.get('gr') === '0' ? '' : GLASS2_ON ? G2_FAR_REFL : GLASS_REFL) : '#include <lights_fragment_end>');
    if (Q.get('atn') === '0') sh.fragmentShader = sh.fragmentShader.replaceAll('uATNOn > 0.5', 'false');
    if (Q.has('atcode')) { let i = 0; const m = parseInt(Q.get('atcode')); sh.fragmentShader = sh.fragmentShader.replaceAll('uATOn > 0.5', () => ((m >> i++) & 1 ? 'uATOn > 0.5' : 'false')); }   // debug: bitmask of photo-window sites kept
  };
  mat.customProgramCacheKey = () => 'bldg-' + kind + '-v8wx' + (WX_ON ? '1' : '0') + (INT_ON ? 'i1' : '') + 'g1' + (FK_ON ? 'fk1' : '');   // [interior] [facades]
  mat.needsUpdate = true;
}

export const isBuildingMaterial = (m) => !!m && /^M_(bfacade|broof)$/.test(m.name || '');

// Patch every facade/roof material under `root`; `stage.onQuality` keeps the detail level in sync.
export function patchBuildingMaterials(root, stage) {
  const seen = new Set();
  root.traverse((o) => {
    if (!o.isMesh) return;
    for (const m of Array.isArray(o.material) ? o.material : [o.material]) {
      if (isWallTexMaterial(m)) patchWallTex(m);   // [wallx]
      if (!isBuildingMaterial(m) || seen.has(m)) continue;
      seen.add(m);
      patch(m, m.name === 'M_bfacade' ? 'facade' : 'roof');
    }
  });
  if (seen.size && stage?.onQuality) {
    stage.onQuality((q) => { U.uBQ.value = q === 'max' ? 2 : q === 'high' ? 1 : 0; });
  }
  return seen.size;
}

// Painted-feature fades: near-detail geometry (balconies, cages) and rooftop props replace the painted versions up close.
// tex = R8 grid (255 = this 100 m cell's near detail is drawn); grid = (ix0, iz0, nx, nz)
export const setNearDetail = (on, tex, grid) => { U.uNear.value = on ? 1 : 0; if (tex) { U.uNearTex.value = tex; U.uNearG.value.set(...grid); } };
export const setRoofProps = (on, d0, d1) => { U.uRP.value = on ? 1 : 0; if (d0) U.uRPD.value.set(d0, d1); };
export const aoUniform = U.uAO.value; // (ambient strength, direct share, gamma, floor): tuned live via app.ao

// Wraps one material with the baked _ao / _gi light (see setupAO). Needs `_ao` + `_gi` on every mesh that draws it (a missing attribute reads 0).
// Exported for materials.js: the batched Ground_* group meshes use the ground-offset clone of a material, which no tile root holds (2026-12-25).
export function wrapAO(m) {
  if (m.userData.aoWrapped) return;
  m.userData.aoWrapped = true;
  const prev = m.onBeforeCompile, key = m.customProgramCacheKey.bind(m);
  m.onBeforeCompile = function (sh, r) {
    prev.call(this, sh, r);
    sh.uniforms.uAO = U.uAO; sh.uniforms.uGI = giU.uGI; sh.uniforms.uGIc = giU.uGIc;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float _ao; varying float vAOv; ' + GI_VERT_DECL)
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n vAOv = _ao;' + GI_VERT);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying float vAOv; uniform vec4 uAO; ' + GI_FRAG_DECL)
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n{ float a = mix(1.0, mix(uAO.w, 1.0, pow(clamp(vAOv, 0.0, 1.0), uAO.z)), uAO.x);\n reflectedLight.indirectDiffuse *= a; reflectedLight.indirectSpecular *= a; reflectedLight.directDiffuse *= mix(1.0, a, uAO.y); }' + GI_FRAG);
  };
  const base = key();
  m.customProgramCacheKey = () => base + '+ao+gi1';
  m.needsUpdate = true;
}

// Baked per-vertex light (pipeline ao.py + gi.py) on Bldg_*/Ground_*/Near_*/Detail_* meshes: _AO (sky visibility, 0 occluded .. 1 open)
// scales the indirect light fully and the sun a little (dark alleys); _GI (one bounce of the default sun, D31) adds warm fill; plus a
// wall-foot contact shadow (gi.js). Call after every other material patch (it wraps their onBeforeCompile). No _AO in the file -> nothing
// changes. Meshes using a wrapped material (this root or an earlier tile) but lacking the attributes get _ao = 1, _gi = 0 (same batch layout).
export function setupAO(root) {
  if (Q.get('bao') === '0') return 0;
  const mats = new Set(), rendered = [];
  root.traverse((o) => {
    if (!o.isMesh || o.userData.collisionOnly || !o.geometry?.attributes?.position) return;
    rendered.push(o);
    if (o.geometry.attributes._ao) for (const m of Array.isArray(o.material) ? o.material : [o.material]) mats.add(m);
  });
  for (const o of rendered) {
    const ga = o.geometry.attributes;
    if (ga._ao && ga._gi) continue;
    if (!(Array.isArray(o.material) ? o.material : [o.material]).some((m) => mats.has(m) || m?.userData?.aoWrapped)) continue;
    const n = ga.position.count;
    if (!ga._ao) o.geometry.setAttribute('_ao', new THREE.BufferAttribute(new Float32Array(n).fill(1), 1));
    if (!ga._gi) o.geometry.setAttribute('_gi', new THREE.BufferAttribute(new Float32Array(n), 1));
  }
  if (!mats.size) return 0;
  for (const m of mats) wrapAO(m);
  return mats.size;
}

// Roads: the asphalt texture reads blue under the sky light. Keep its luminance, make it neutral dark grey, and add wear
// (lighter worn patches, darker oil/patch areas, fine cracks, grain) from world position. Call after mergeTiles (tiles clone
// the material) and before setupAO.
export function patchRoads(root) {
  if (Q.get('road') === '0') return 0;
  const seen = new Set();
  root.traverse((o) => {
    if (!o.isMesh) return;
    for (const m of Array.isArray(o.material) ? o.material : [o.material]) {
      if (!m || seen.has(m) || m.name !== 'M_asphalt') continue;
      seen.add(m);
      m.onBeforeCompile = (sh) => {
        sh.vertexShader = sh.vertexShader
          .replace('#include <common>', '#include <common>\nvarying vec3 vRW;')
          .replace('#include <begin_vertex>', '#include <begin_vertex>\n vRW = (modelMatrix * vec4(transformed, 1.0)).xyz;');
        sh.fragmentShader = sh.fragmentShader
          .replace('#include <common>', '#include <common>\nvarying vec3 vRW;\nfloat rh(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }\nfloat rn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f); return mix(mix(rh(i), rh(i+vec2(1,0)), f.x), mix(rh(i+vec2(0,1)), rh(i+vec2(1,1)), f.x), f.y); }')
          .replace('#include <map_fragment>', `#include <map_fragment>
          { vec2 w = vRW.xz;
            float l = dot(diffuseColor.rgb, vec3(0.299, 0.587, 0.114));
            float fw = length(fwidth(w));
            float dq = 1.0 - smoothstep(0.03, 0.2, fw);
            float pat = rn(w * 0.09), wear = rn(w * 0.31 + 9.0);
            // wear = wide soft tone drift only (no iso-lines: a thin contour of the noise draws jigsaw outlines)
            float k = 0.88 + 0.24 * pat;
            k *= 1.0 + 0.1 * (wear - 0.5) - 0.1 * (rn(w * 0.18 + 40.0) - 0.5);
            k *= 1.0 + (rn(w * 7.0) - 0.5) * 0.16 * dq + (rn(w * 23.0) - 0.5) * 0.1 * dq;
            diffuseColor.rgb = vec3(l * 0.95) * vec3(1.03, 1.0, 0.95) * k; }`);
      };
      m.customProgramCacheKey = () => 'road-asphalt-v2';
      m.needsUpdate = true;
    }
  });
  return seen.size;
}

// D24: the photo atlas (facadeatlas.js) fills these; uATOn = 0 keeps the drawn windows.
export const atlasUniforms = U;

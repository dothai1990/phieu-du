// Grass ground material: one shader patch for every grass surface (city lawns, islets).
// Why: the glb grass is a single tiled photo with flat vertex tint, which reads as plastic. Here the albedo is
// built from world-space layers (lush / dry / mossy dirt) with noise masks, a damp band along the lake edge,
// a far copy of the texture at another scale and angle (kills tiling) and a detail normal. Specular is cut
// (real turf is matte). Falls back to the glb look if the textures are missing.
import * as THREE from 'three';
import { wantedQuality, CFG } from './config.js';
import { WD, WD_GROUND, WD_GNOR, WD_GROUGH } from './walldetail.js';   // walldetail: close-range photo grain (pavement concrete, asphalt)

// ---- ?gtex=1 (2026-12-30, default off until fps + selftest are measured) ground texture realism: anti-tiling + macro variation on grass / asphalt / pavement grain,
// uneven broken sunken relaid paving, stains, gum, leaves, utility lids, road puddles and tar seams, close-range detail normal. No textures added.
const GM_Q = (() => { try { return new URLSearchParams(location.search); } catch (e) { return new URLSearchParams(''); } })();
const GTEX = GM_Q.get('gtex') === '1';
// stochastic texture sampling (I. Quilez, 2 taps): the offset changes across a noise field, so the repeat never lines up
const stochGlsl = (noise) => /* glsl */`
vec3 gtStoch(sampler2D tx, vec2 uv, vec2 gx, vec2 gy) {
  float n = ${noise}(uv * 0.55) * 8.0, i = floor(n), f = n - i;
  vec3 a = textureGrad(tx, uv + sin(vec2(3.0, 7.0) * i), gx, gy).rgb, b = textureGrad(tx, uv + sin(vec2(3.0, 7.0) * (i + 1.0)), gx, gy).rgb;
  return mix(a, b, smoothstep(0.2, 0.8, f - 0.1 * dot(a - b, vec3(1.0))));
}
`;
// value noise with its gradient (value, d/dx, d/dy): detail normal without screen derivatives
const gradGlsl = (hash) => /* glsl */`
vec3 gtND(vec2 p) {
  vec2 i = floor(p), f = fract(p), u = f * f * (3.0 - 2.0 * f), du = 6.0 * f * (1.0 - f);
  float a = ${hash}(i), b = ${hash}(i + vec2(1.0, 0.0)), c = ${hash}(i + vec2(0.0, 1.0)), d = ${hash}(i + vec2(1.0, 1.0));
  float k1 = b - a, k2 = c - a, k4 = a - b - c + d;
  return vec3(a + k1 * u.x + k2 * u.y + k4 * u.x * u.y, du * vec2(k1 + k4 * u.y, k2 + k4 * u.x));
}
`;

export const NOISE_GLSL = /* glsl */`
float gHash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float gNoise(vec2 p) {
  vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(gHash(i), gHash(i + vec2(1.0, 0.0)), f.x), mix(gHash(i + vec2(0.0, 1.0)), gHash(i + vec2(1.0, 1.0)), f.x), f.y);
}
float gFbm(vec2 p) { return gNoise(p) * 0.68 + gNoise(p * 2.31 + 7.1) * 0.32; } // 2 octaves: this runs per pixel on every lawn
// x = dry amount, y = bare/mossy dirt amount (world space, so every lawn varies the same way)
vec2 grassMacro(vec2 p) {
  float dry = smoothstep(0.50, 0.74, gFbm(p * 0.021 + 11.0)) * 0.85 + smoothstep(0.62, 0.8, gNoise(p * 0.13 + 5.0)) * 0.35;
  float dirt = smoothstep(0.72, 0.9, gFbm(p * 0.075 + 3.0)) * 0.75;
  return vec2(clamp(dry, 0.0, 1.0), dirt);
}
`;

const FAR_WET = new THREE.DataTexture(new Uint8Array([255]), 1, 1, THREE.RedFormat, THREE.UnsignedByteType); // "far from water" until the field is built
FAR_WET.needsUpdate = true;

export const GROUND = {
  tex: null, // {a, b, dry, dirt, nor} once loaded
  uniforms: {
    uGA: { value: null }, uGB: { value: null }, uGD: { value: null }, uGT: { value: null }, uGN: { value: null },
    uWet: { value: FAR_WET }, uWetBox: { value: new THREE.Vector4(0, 0, 1, 1) }, // x0, z0, 1/w, 1/h (metres)
    uMean: { value: new THREE.Vector4(0.127, 0.161, 0.034, 0) }, uMeanB: { value: new THREE.Vector3(0.06, 0.109, 0.023) },
    uMeanD: { value: new THREE.Vector3(0.056, 0.07, 0.014) }, uMeanT: { value: new THREE.Vector3(0.33, 0.306, 0.111) },
    uPalLush: { value: new THREE.Color(0.17, 0.225, 0.045) }, uPalDry: { value: new THREE.Color(0.2, 0.17, 0.06) },
    uPalDirt: { value: new THREE.Color(0.15, 0.11, 0.055) },
    uSpecK: { value: 0.15 }, uNorK: { value: 0.5 },
  },
};

function loadTex(url, srgb, aniso = 8) {
  return new Promise((res, rej) => {
    new THREE.TextureLoader().load(url, (t) => {
      t.wrapS = t.wrapT = THREE.RepeatWrapping;
      t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      t.anisotropy = aniso;
      t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter;
      res(t);
    }, undefined, rej);
  });
}

// Load the ground set from assets/ground/ (see pipeline/fetch_textures.py), or the 2K set in assets/ground_hi/ (pipeline/fetch_hires.py,
// D22 "Tối đa"). Same file names, same mean colours. Returns false if absent.
export async function loadGroundTextures(base, hi = wantedQuality() === 'max') {
  GROUND.wantHi = hi;
  try {
    let dir = hi ? 'ground_hi/' : 'ground/', an = hi ? 16 : 8;
    if (hi) { // hi set missing -> normal set
      const ok = await fetch(base + dir + 'grass_a.jpg', { method: 'HEAD' }).then((r) => r.ok, () => false);
      if (!ok) { dir = 'ground/'; an = 8; }
    }
    const [a, b, dry, dirt, nor, meta] = await Promise.all([
      loadTex(base + dir + 'grass_a.jpg', true, an), loadTex(base + dir + 'grass_b.jpg', true, an), loadTex(base + dir + 'grass_dry.jpg', true, an),
      loadTex(base + dir + 'dirt.jpg', true, an), loadTex(base + dir + 'grass_a_nor.jpg', false, an), fetch(base + 'ground/ground.json').then((r) => r.json()),
    ]);
    const U = GROUND.uniforms, old = GROUND.tex;
    U.uGA.value = a; U.uGB.value = b; U.uGD.value = dry; U.uGT.value = dirt; U.uGN.value = nor;
    const m = meta.mean;
    U.uMean.value.set(...m.grass_a, 0); U.uMeanB.value.set(...m.grass_b); U.uMeanD.value.set(...m.grass_dry); U.uMeanT.value.set(...m.dirt);
    GROUND.tex = { a, b, dry, dirt, nor, hi: dir === 'ground_hi/' };
    if (old) for (const t of Object.values(old)) t.isTexture && t.dispose();
    return true;
  } catch (e) {
    console.warn('ground textures not loaded, keeping glb grass:', e?.message || e);
    return false;
  }
}

// Distance-to-lake field (R8, 0..16 m) from the lake triangles: drives the damp band. 2 m cells, chamfer transform.
export function buildWetField(geometry, cell = 2, maxD = 16) {
  const pos = geometry.attributes.position, idx = geometry.index;
  const n = idx ? idx.count : pos.count;
  let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
  for (let i = 0; i < pos.count; i++) { const x = pos.getX(i), z = pos.getZ(i); x0 = Math.min(x0, x); x1 = Math.max(x1, x); z0 = Math.min(z0, z); z1 = Math.max(z1, z); }
  x0 -= maxD + 2; z0 -= maxD + 2; x1 += maxD + 2; z1 += maxD + 2;
  const W = Math.ceil((x1 - x0) / cell), H = Math.ceil((z1 - z0) / cell);
  const d = new Float32Array(W * H).fill(1e6);
  for (let t = 0; t < n; t += 3) {
    const g = (k) => (idx ? idx.getX(t + k) : t + k);
    const ax = pos.getX(g(0)), az = pos.getZ(g(0)), bx = pos.getX(g(1)), bz = pos.getZ(g(1)), cx = pos.getX(g(2)), cz = pos.getZ(g(2));
    const den = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz);
    if (Math.abs(den) < 1e-9) continue;
    const i0 = Math.max(0, Math.floor((Math.min(ax, bx, cx) - x0) / cell)), i1 = Math.min(W - 1, Math.ceil((Math.max(ax, bx, cx) - x0) / cell));
    const j0 = Math.max(0, Math.floor((Math.min(az, bz, cz) - z0) / cell)), j1 = Math.min(H - 1, Math.ceil((Math.max(az, bz, cz) - z0) / cell));
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const px = x0 + (i + 0.5) * cell, pz = z0 + (j + 0.5) * cell;
      const u = ((bz - cz) * (px - cx) + (cx - bx) * (pz - cz)) / den, v = ((cz - az) * (px - cx) + (ax - cx) * (pz - cz)) / den;
      if (u >= -0.02 && v >= -0.02 && u + v <= 1.02) d[j * W + i] = 0;
    }
  }
  const S = Math.SQRT2;
  for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) {
    let v = d[j * W + i];
    if (i > 0) v = Math.min(v, d[j * W + i - 1] + 1);
    if (j > 0) { v = Math.min(v, d[(j - 1) * W + i] + 1); if (i > 0) v = Math.min(v, d[(j - 1) * W + i - 1] + S); if (i < W - 1) v = Math.min(v, d[(j - 1) * W + i + 1] + S); }
    d[j * W + i] = v;
  }
  for (let j = H - 1; j >= 0; j--) for (let i = W - 1; i >= 0; i--) {
    let v = d[j * W + i];
    if (i < W - 1) v = Math.min(v, d[j * W + i + 1] + 1);
    if (j < H - 1) { v = Math.min(v, d[(j + 1) * W + i] + 1); if (i < W - 1) v = Math.min(v, d[(j + 1) * W + i + 1] + S); if (i > 0) v = Math.min(v, d[(j + 1) * W + i - 1] + S); }
    d[j * W + i] = v;
  }
  const bytes = new Uint8Array(W * H);
  for (let k = 0; k < bytes.length; k++) bytes[k] = Math.min(255, Math.round((d[k] * cell) / maxD * 255));
  const tex = new THREE.DataTexture(bytes, W, H, THREE.RedFormat, THREE.UnsignedByteType);
  tex.magFilter = tex.minFilter = THREE.LinearFilter;
  tex.wrapS = tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.needsUpdate = true;
  GROUND.uniforms.uWet.value = tex;
  GROUND.uniforms.uWetBox.value.set(x0, z0, 1 / (W * cell), 1 / (H * cell));
  return tex;
}

const FRAG_DECL = /* glsl */`
varying vec3 vGW;
uniform sampler2D uGA, uGB, uGD, uGT, uGN, uWet;
uniform vec4 uWetBox, uMean;
uniform vec3 uMeanB, uMeanD, uMeanT, uPalLush, uPalDry, uPalDirt;
uniform float uSpecK, uNorK;
${NOISE_GLSL}
${GTEX ? stochGlsl('gNoise') : ''}`;

const FRAG_MAP = /* glsl */`
{
  vec2 gp = vGW.xz;
  mat2 rot = mat2(0.80, -0.60, 0.60, 0.80);
  vec3 a1 = ${GTEX ? 'gtStoch(uGA, gp * 0.36, dFdx(gp) * 0.36, dFdy(gp) * 0.36)' : 'texture2D(uGA, gp * 0.36).rgb'};
  vec3 a2 = texture2D(uGA, rot * gp * 0.057 + 0.31).rgb;
  vec3 b1 = texture2D(uGB, rot * gp * 0.23 + 0.5).rgb;
  vec3 mA = uMean.rgb;
  vec3 lush = mix(vec3(1.0), a1 / mA, 0.7) * clamp(a2 / mA, vec3(0.75), vec3(1.4));
  vec3 lushB = mix(vec3(1.0), b1 / uMeanB, 0.7) * clamp(a2 / mA, vec3(0.75), vec3(1.4));
  lush = mix(lush, lushB, smoothstep(0.3, 0.7, gNoise(gp * 0.045 + 40.0)) * 0.7);
  lush *= uPalLush;
  vec3 dryC = (${GTEX ? 'gtStoch(uGD, gp * 0.2, dFdx(gp) * 0.2, dFdy(gp) * 0.2)' : 'texture2D(uGD, gp * 0.2).rgb'} / uMeanD) * uPalDry;
  vec3 dirtC = (${GTEX ? 'gtStoch(uGT, rot * gp * 0.16, rot * dFdx(gp) * 0.16, rot * dFdy(gp) * 0.16)' : 'texture2D(uGT, rot * gp * 0.16).rgb'} / uMeanT) * uPalDirt;
  vec2 mac = grassMacro(gp);
  float wd = texture2D(uWet, (gp - uWetBox.xy) * uWetBox.zw).r * 16.0;
  float damp = 1.0 - smoothstep(0.2, 5.5, wd);
  vec3 col = mix(lush, dryC, mac.x * (1.0 - 0.7 * damp));
  col = mix(col, dirtC, clamp(mac.y * (1.0 - damp * 0.6) + (1.0 - smoothstep(0.0, 0.9, wd)) * 0.2, 0.0, 1.0));
  col *= mix(1.0, 0.74, damp);
${GTEX ? '  col *= 1.0 + 0.22 * (gNoise(gp * 0.017 + 63.0) - 0.5) + 0.14 * (gNoise(gp * 0.083 + 29.0) - 0.5); // macro brightness + warm / cool drift\n  col *= mix(vec3(0.95, 1.0, 0.92), vec3(1.07, 1.0, 0.9), gNoise(gp * 0.031 + 7.0));\n' : ''}  diffuseColor.rgb = col;
}
`;

const FRAG_NOR = /* glsl */`
#include <normal_fragment_maps>
{
  vec2 gp = vGW.xz;
  vec3 n1 = texture2D(uGN, gp * 0.36).xyz * 2.0 - 1.0;
  vec3 n2 = texture2D(uGN, gp * 0.9 + 0.17).xyz * 2.0 - 1.0;
  vec2 t = (n1.xy + n2.xy * 0.6) * uNorK;
  normal = normalize(normal + (viewMatrix * vec4(t.x, 0.0, t.y, 0.0)).xyz);
}
`;

// Apply to a standard material; shares GROUND.uniforms (textures and tuning are global).
export function patchGroundMaterial(mat) {
  if (!GROUND.tex || mat.userData.groundPatched) return;
  mat.userData.groundPatched = true;
  mat.roughness = 1; mat.metalness = 0;
  mat.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, GROUND.uniforms);
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', 'varying vec3 vGW;\n#include <common>')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n vGW = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\n' + FRAG_DECL)
      .replace('#include <map_fragment>', FRAG_MAP)
      .replace('#include <normal_fragment_maps>', FRAG_NOR)
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n reflectedLight.directSpecular *= uSpecK; reflectedLight.indirectSpecular *= uSpecK;');
  };
  mat.customProgramCacheKey = () => 'ground-grass-v1' + (GTEX ? 't' : '');
  mat.needsUpdate = true;
}

// ---- Pavement (M_pavement: sidewalks, lakeside paths, plots) --------------------------------------------------------------------
// Why: the glb pavement is one photo of large hexagon pavers, perfectly uniform: plastic at street height. Here it is drawn in the shader in
// world space as real Hà Nội paving: 20-50 cm pavers (grey concrete tiles in the streets, stone / red brick near the lake), every paver with its
// own tone and tilt (bump), joints with dirt or moss, replaced / cracked / missing pavers, poured-cement and tar repair patches, oil stains, worn
// patches, grime at wall feet (baked _ao). Macro noise by world position removes repetition. Beyond ~0.05-0.16 m per pixel the detail fades to
// the average colour (also saves fill cost). No texture is added: it reads the ground set already loaded (uGT dirt as fine grain, uWet lake distance).
const PAVE_DECL = /* glsl */`
varying vec3 vGW;
uniform sampler2D uGT, uWet;
uniform vec4 uWetBox;
uniform vec3 uMeanT;
float pH(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec2 pH2(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }
float pN(vec2 p) {
  vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(pH(i), pH(i + vec2(1.0, 0.0)), f.x), mix(pH(i + vec2(0.0, 1.0)), pH(i + vec2(1.0, 1.0)), f.x), f.y);
}
float pvH = 0.0, pvK = 0.0; // bump height (m) + strength, read by the normal pass
float pvGl = 0.0; vec2 pvG = vec2(0.0); // [gtex] wet / oil gloss, detail-normal gradient (dh/dx, dh/dz)
${GTEX ? stochGlsl('pN') + gradGlsl('pH') : ''}`;

// 2026-12-28 review: per-paver tone was 0.58..1.38 (+-40 %) = chessboard. Now +-PVJ (default 0.12), hue drift halved. ?pvj=0.4 = the old look.
// 2026-12-29 review_1229: blotchy black ground from 45-120 m (tar / stain / wet decals did not fade with distance), 6-10 m black "skid" snakes and
// bright ~3 m ellipses on asphalt (the wet-gutter decal: darker + glossy, and it spilled over every road wider than the data `hw`), a 3-4 m concrete
// strip next to one kerb (gutter = everything beyond hw - 0.35). ?gmfade=0 = old decals (pavement + road), ?gmgut=0 = old gutter.
const GMFADE = GM_Q.get('gmfade') === '0' ? 0 : 1, GMGUT = GM_Q.get('gmgut') === '0' ? 0 : 1;
const GMF_S = GMFADE.toFixed(1), GMG_S = GMGUT.toFixed(1);
const PVJ = (() => { try { const v = parseFloat(new URLSearchParams(location.search).get('pvj')); return Number.isFinite(v) ? v : 0.12; } catch (e) { return 0.12; } })();
const PVJ_S = PVJ.toFixed(3), PVH_S = (PVJ >= 0.3 ? 1 : 0.5).toFixed(2);
// [gtex] per paver: relaid blocks of a different tile batch, polished / dirty pavers, broken halves, sunk pavers, chipped corners.
const PAVE_TILE = /* glsl */`
    crack *= step(pH(id + 61.0), 0.45) * 0.75; // fewer, fainter iso-line cracks (they read as scribbles); snapped pavers below
    vec2 bid = floor((id + vec2(floor(pH(vec2(floor(id.y / 3.0), 5.0)) * 4.0), 0.0)) / vec2(4.0, 3.0));
    float bh = pH(bid + 71.0 + kind);
    if (bh > 0.9) pc = (bh > 0.97 ? vec3(0.23, 0.12, 0.09) : bh > 0.935 ? vec3(0.17, 0.175, 0.18) : base * 1.27) * (0.93 + 0.14 * r.x);
    pc *= 1.0 - 0.26 * step(0.78, pH(id + 23.0)) * smoothstep(0.3, 0.7, pN(p * 6.0 + id));
    float gtSunk = max(step(0.955, pH(id + 43.0)), step(0.8, pN((id + 0.5) * g.xy * 0.9 + 60.0))); // singles + settled spots
    float gtHalf = 0.0;
    if (pH(id + 31.0 + kind) > 0.94) { // snapped paver: a ragged diagonal break, one half lower and darker
      float ba = pH(id + 37.0) * 6.2832;
      float bl = dot((f - 0.5) * g.xy, vec2(cos(ba), sin(ba))) + (pN(p * 23.0) - 0.5) * 0.035;
      crack = max(crack, 1.0 - smoothstep(0.002, 0.005 + fw * 1.5, abs(bl)));
      gtHalf = step(0.0, bl); pc *= 1.0 - 0.12 * gtHalf;
    }
    if (pH(id + 53.0) > 0.86) { // broken-off corner filled with dirt
      vec2 cr = step(vec2(0.5), pH2(id + 57.0));
      float cd = length((f - cr) * g.xy) + (pN(p * 41.0) - 0.5) * 0.02;
      crack = max(crack, 1.0 - smoothstep(0.022, 0.03 + fw, cd));
    }
`;
// [gtex] near-range decals on the paving (inside the dl branch): utility lids, chewing gum, fallen leaves.
const PAVE_DECALS = /* glsl */`
    { // cast-iron / concrete utility lids and drain grates set into the paving, one candidate per 6 m cell
      vec2 mc = floor(p / 6.0);
      if (pH(mc + 101.0) > 0.45) {
        vec2 md = p - (mc + 0.2 + 0.6 * pH2(mc + 103.0)) * 6.0;
        float kindL = pH(mc + 105.0);
        vec2 hs = kindL > 0.8 ? vec2(0.3, 0.13) : kindL > 0.4 ? vec2(0.26) : vec2(0.2);
        vec2 ad = abs(md) - hs; float sd = max(ad.x, ad.y);
        float body = 1.0 - smoothstep(-fw, fw, sd);
        if (body > 0.0) {
          float pat = kindL > 0.8 ? step(0.45, fract(md.x * 22.0)) : step(0.5, fract((md.x + md.y) * 14.0)) * step(0.5, fract((md.x - md.y) * 14.0));
          pat = mix(pat, 0.4, smoothstep(0.006, 0.02, fw));
          vec3 iron = kindL > 0.8 ? mix(vec3(0.018), vec3(0.09, 0.085, 0.08), pat) : vec3(0.085, 0.075, 0.066) * (0.8 + 0.55 * pat);
          iron *= 0.8 + 0.4 * pN(p * 7.0);
          col = mix(col, iron, body);
          h = mix(h, 0.0015 * pat * step(sd, -0.03), body);
        }
        col *= 1.0 - 0.55 * (1.0 - smoothstep(0.006, 0.012 + fw, abs(sd))) - 0.55 * (1.0 - smoothstep(0.004, 0.008 + fw, abs(sd + 0.035)));
      }
    }
    float gtNear = 1.0 - smoothstep(0.01, 0.028, fw);
    if (gtNear > 0.0) {
      vec2 gc2 = floor(p / 0.26); // chewing gum spots, clustered
      float gh = pH(gc2 + 91.0);
      if (gh > 0.93 - 0.14 * smoothstep(0.5, 0.75, pN(p * 0.4 + 90.0))) {
        float gd = length(p - (gc2 + 0.2 + 0.6 * pH2(gc2 + 93.0)) * 0.26), gr = 0.008 + 0.012 * pH(gc2 + 95.0);
        float gdot = (1.0 - smoothstep(gr - fw, gr + fw, gd)) * gtNear;
        col = mix(col, pH(gc2 + 97.0) > 0.3 ? vec3(0.055, 0.05, 0.048) : vec3(0.4, 0.38, 0.35), gdot * 0.8);
      }
      float lm = max(smoothstep(0.56, 0.74, pN(p * 0.27 + 140.0)), wall * 0.6); // fallen leaves drift into patches and wall feet
      if (lm > 0.0) {
        vec2 lc = floor(p / 0.16);
        if (pH(lc + 111.0) > 1.0 - 0.34 * lm) {
          vec2 ld = p - (lc + 0.3 + 0.4 * pH2(lc + 113.0)) * 0.16;
          float la = pH(lc + 117.0) * 6.2832;
          ld = vec2(cos(la) * ld.x + sin(la) * ld.y, cos(la) * ld.y - sin(la) * ld.x);
          float le = length(ld / vec2(0.042, 0.019 + 0.012 * pH(lc + 119.0)));
          float leaf = (1.0 - smoothstep(1.0 - fw * 40.0, 1.0 + fw * 40.0, le)) * gtNear;
          float lh = pH(lc + 121.0);
          vec3 lcol = lh > 0.66 ? vec3(0.3, 0.2, 0.035) : lh > 0.25 ? vec3(0.13, 0.065, 0.022) : vec3(0.08, 0.11, 0.025);
          lcol *= 1.0 - 0.45 * (1.0 - smoothstep(0.0, 0.0035, abs(ld.y))); // midrib
          col = mix(col, lcol, leaf);
          h += leaf * 0.003;
        }
      }
    }
`;
// [gtex] after the near branch: macro variation, water and oil stains, dust along walls, detail grain + normal. All fade with distance.
const PAVE_FAR = /* glsl */`
  col *= 1.0 + 0.2 * (pN(p * 0.016 + 3.0) - 0.5) + 0.12 * (pN(p * 0.075 + 11.0) - 0.5);
  col *= mix(vec3(0.95, 1.0, 1.04), vec3(1.07, 1.0, 0.91), pN(p * 0.033 + 71.0));
  {
    float fk = 1.0 - smoothstep(0.02, 0.07, fw);
    float wn = pN(p * 0.8 + 200.0) * 0.8 + pN(p * 3.6 + 5.0) * 0.2;
    float ws = smoothstep(0.69, 0.73, wn) * fk;                              // water stain: darker blot with a pale dried rim
    col *= 1.0 - 0.24 * ws;
    col *= 1.0 + 0.16 * smoothstep(0.655, 0.685, wn) * (1.0 - smoothstep(0.69, 0.72, wn)) * fk;
    pvGl = smoothstep(0.76, 0.8, wn) * fk * 0.8;                             // the middle is still wet
    col *= 1.0 - 0.22 * pvGl;
    vec2 oc = floor(p / 1.1);                                                 // oil drips: a small splash of blots
    if (pH(oc + 131.0) > 0.84) {
      vec2 od = p - (oc + 0.3 + 0.4 * pH2(oc + 133.0)) * 1.1;
      float orad = 0.06 + 0.13 * pH(oc + 135.0);
      float ob = (1.0 - smoothstep(orad * 0.5, orad + fw, length(od) + (pN(p * 17.0) - 0.5) * 0.14 + (pN(p * 5.0) - 0.5) * 0.1)) * fk;
      col = mix(col, vec3(0.03, 0.027, 0.023), ob * 0.55);
      pvGl = max(pvGl, ob * 0.45);
    }
    float gw = wall * smoothstep(0.3, 0.7, pN(p * 2.4 + 17.0) * 0.7 + pN(p * 9.0) * 0.3); // ragged soil line at wall feet
    col = mix(col, vec3(0.09, 0.072, 0.05), gw * 0.45);
    float dn = (1.0 - smoothstep(0.004, 0.016, fw)) * top;
    if (dn > 0.0) {
      vec3 n1 = gtND(p * 34.0), n2 = gtND(p * 93.0 + 7.0);
      pvG = (n1.yz * 34.0 * 0.0022 + n2.yz * 93.0 * 0.0009) * dn;
      col *= 1.0 + ((n2.x - 0.5) * 0.2 + (n1.x - 0.5) * 0.08) * dn;
    }
  }
`;

const PAVE_MAP = (ao) => /* glsl */`
{
  vec2 p = vGW.xz;
  vec3 fnw = cross(dFdx(vGW), dFdy(vGW));
  float top = step(0.72 * length(fnw), abs(fnw.y));
  float fw = max(fwidth(p.x), fwidth(p.y));
  float dl = (1.0 - smoothstep(0.05, 0.16, fw)) * top;
  float ao = ${ao};
  float wd = texture2D(uWet, (p - uWetBox.xy) * uWetBox.zw).r * 16.0;
  float lakeK = 1.0 - smoothstep(8.0, 16.0, wd);
  // macro fields (world space, 3 cheap noises)
  float z = pN(p * 0.028 + vec2(7.3, 3.1));
  float mPatch = smoothstep(0.66, 0.70, pN(p * 0.12 + vec2(21.0, 5.0)));
  float tone = pN(p * 0.045 + 2.0) * 0.6 + pN(p * 0.19 + 9.0) * 0.4;
  float wall = clamp((0.92 - ao) * 2.2, 0.0, 1.0);
  // kind of paving by zone: 0 concrete 40, 1 concrete 30, 2 slab 50, 3 stone 30 (lakeside), 4 red brick 22x11 running bond
  float kind = (lakeK > 0.5 + 0.3 * (z - 0.5)) ? (z > 0.52 ? 4.0 : 3.0) : (z < 0.5 ? 0.0 : (z < 0.74 ? 1.0 : 2.0));
  vec4 g = kind < 0.5 ? vec4(0.40, 0.40, 0.0, 0.0055) : kind < 1.5 ? vec4(0.30, 0.30, 0.0, 0.0055) : kind < 2.5 ? vec4(0.50, 0.50, 0.0, 0.006) : kind < 3.5 ? vec4(0.30, 0.30, 0.0, 0.0045) : vec4(0.22, 0.11, 1.0, 0.0035);
  vec3 base = kind < 0.5 ? vec3(0.30, 0.275, 0.24) : kind < 1.5 ? vec3(0.31, 0.275, 0.225) : kind < 2.5 ? vec3(0.33, 0.31, 0.275) : kind < 3.5 ? vec3(0.32, 0.28, 0.225) : vec3(0.23, 0.08, 0.055);
  base *= (0.82 + 0.36 * tone) * 0.95;
  vec3 grain = ${GTEX ? 'gtStoch(uGT, p * 2.3, dFdx(p) * 2.3, dFdy(p) * 2.3)' : 'texture2D(uGT, p * 2.3).rgb'} / uMeanT; // sampled outside the branch (derivatives)
  vec3 col = base * 0.97; float h = 0.0;
  if (dl > 0.001) {
    vec2 pw = p;
${GTEX ? '    pw += (vec2(pN(p * 0.7 + 3.0), pN(p * 0.7 + 17.0)) - 0.5) * 0.035 + (vec2(pN(p * 4.3), pN(p * 4.3 + 9.0)) - 0.5) * 0.007;\n' : ''}    float row = floor(pw.y / g.y);
    vec2 q = vec2(pw.x / g.x + g.z * 0.5 * mod(row, 2.0), pw.y / g.y);
    vec2 id = floor(q), f = fract(q);
    float d = min(min(f.x, 1.0 - f.x) * g.x, min(f.y, 1.0 - f.y) * g.y); // m to the joint line
    vec2 r = pH2(id + kind * 37.0);
    float r2 = pH(id + 11.7 + kind);
    float jw = g.w;
    // paver colour: own tone + slight hue drift; some pavers replaced by plain cement, some missing
    vec3 pc = base * (0.98 + ${PVJ_S} * 2.0 * (r.x - 0.5)) * vec3(1.0 + ${PVH_S} * 0.2 * (r.y - 0.5), 1.0, 1.0 - ${PVH_S} * 0.3 * (r.y - 0.5));
    float repl = step(r2, 0.09);
    pc = mix(pc, vec3(0.27, 0.26, 0.24) * (0.9 + 0.2 * r.y), repl);
    float miss = step(0.996, r2); // 2026-12-28: was 0.985 (1.5 % black soil squares read as a chessboard)
    // cracks: one meandering line per damaged paver (iso-line of a noise)
    float dmg = step(0.09, r2) * step(r2, 0.26);
    float cn = abs(pN((p + id * 1.7) * 4.5) - 0.5);
    float crack = dmg * (1.0 - smoothstep(0.002, 0.011 + fw * 2.0, cn));
${GTEX ? PAVE_TILE : ''}    // joint: dirt, moss where damp (lakeside, wall feet) ; soil around the paver edge
    float jq = 1.0 / (1.0 + fw / jw * 0.35); // thin joints melt into the paver colour with distance
    float j = (1.0 - smoothstep(jw * 0.5, jw + fw * 0.8, d)) * jq;
${GTEX ? '    j *= 0.5 + 0.75 * pN(p * 1.9 + 8.0); j = clamp(j, 0.0, 1.0); // some joints are packed with grime, some nearly closed\n' : ''}
    float jh = (1.0 - smoothstep(0.0, jw * 2.0 + fw * 3.0, d)) * jq; // wider soft profile for the bump (a 5 mm step aliases into dots)
    float moss = clamp(max(lakeK * 0.8, wall * 0.9) * smoothstep(0.35, 0.65, pN(p * 3.1 + 4.0)) + smoothstep(0.78, 0.9, pN(p * 0.6 + 13.0)), 0.0, 1.0);
    vec3 jc = mix(vec3(0.115, 0.098, 0.08), vec3(0.05, 0.075, 0.022), moss);
    float edgeDirt = (1.0 - smoothstep(0.0, 0.035, d)) * (0.15 + 0.35 * wall + 0.2 * tone);
    pc *= 1.0 - edgeDirt;
    pc *= 0.9 + 0.2 * pN(p * 11.0 + id);
    pc = mix(pc, vec3(0.085, 0.07, 0.058), crack * 0.8);
    vec3 soil = vec3(0.075, 0.06, 0.045) * (0.7 + 0.6 * pN(p * 17.0));
    soil = mix(soil, vec3(0.05, 0.075, 0.025), moss * 0.7);
    pc = mix(pc, soil, miss);
    pc = mix(pc, jc, j * (1.0 - miss * 0.7));
${GTEX ? '    pc *= 1.0 - 0.3 * gtSunk * (1.0 - smoothstep(0.0, 0.06, d)) - 0.14 * gtSunk; // sunk pavers hold dirty water\n' : ''}
    // paver height: own offset + tilt, rounded edge, sunk joint, hole when missing
    float bev = smoothstep(0.0, 0.012, d);
    h = (r.x - 0.5) * 0.005 + dot(r - 0.5, (f - 0.5) * g.xy) * 0.025 - (1.0 - bev) * 0.0025 - jh * 0.004 - miss * 0.03 - crack * 0.002;
${GTEX ? '    h -= gtSunk * 0.007 + gtHalf * 0.004;\n' : ''}
    // poured cement patch over the tiles (expansion cuts every 1.4 m)
    vec3 cem = vec3(0.25, 0.243, 0.225) * (0.88 + 0.24 * pN(p * 2.7 + 8.0));
    vec2 cg = abs(fract(p / 1.4 + 0.5) - 0.5) * 1.4;
    cem = mix(cem, vec3(0.13, 0.12, 0.11), (1.0 - smoothstep(0.002, 0.006 + fw, min(cg.x, cg.y))) * jq);
    float pe = smoothstep(0.0, 0.03, abs(pN(p * 0.12 + vec2(21.0, 5.0)) - 0.68)); // dark seam where the patch meets the tiles
    cem = mix(vec3(0.11, 0.1, 0.09), cem, 0.35 + 0.65 * pe);
    col = mix(pc, cem, mPatch);
    h *= 1.0 - mPatch * 0.8;
    // grain from the dirt photo
    col *= mix(1.0, clamp(dot(grain, vec3(0.3333)), 0.6, 1.5), 0.4);
    col *= 0.93 + 0.14 * pN(p * 31.0);
${GTEX ? PAVE_DECALS : ''}  }
  // repair tar, oil stains, worn / bleached patches, grime at wall feet
  // GMF = 1: patches are rarer, lighter, and fade to the plain paving beyond ~30-75 m (pixel > 3.5-10 cm); stains fade to 35 %
  float gmFar = ${GMF_S} * smoothstep(0.015, 0.05, fw);
  float tarT = mix(0.80, 0.87, ${GMF_S});
  float tar = smoothstep(tarT, tarT + 0.04, pN(p * 0.33 + pN(p * 1.7) * 0.8 + vec2(40.0, 12.0))) * (1.0 - gmFar);
  col = mix(col, mix(vec3(0.045, 0.045, 0.05), vec3(0.11, 0.11, 0.115), ${GMF_S}) * (0.8 + 0.4 * pN(p * 9.0)), tar * 0.9);
  float stain = smoothstep(0.52, 0.8, pN(p * 0.9 + 31.0) * 0.6 + pN(p * 0.27 + 5.0) * 0.4) * 0.45
              + smoothstep(0.74, 0.8, pN(p * 2.2 + 3.0)) * smoothstep(0.5, 0.72, pN(p * 0.31)) * 0.4;
  stain *= mix(1.0, 0.2, gmFar);
  col *= 1.0 - stain * (0.5 + 0.5 * (1.0 - lakeK * 0.3));
  float worn = smoothstep(0.58, 0.8, pN(p * 0.42 + 90.0)) * (1.0 - 0.7 * gmFar);
  col = mix(col, vec3(dot(col, vec3(0.3333))) * 1.12 + 0.01, worn * 0.35);
  col *= 1.0 - 0.45 * wall;
  col *= mix(vec3(1.0), vec3(0.85, 0.95, 0.7), wall * 0.25);
${GTEX ? PAVE_FAR : ''}  // vertical faces (kerbs, plinths): plain concrete, vertex colour still applies
  col = mix(vec3(0.16, 0.155, 0.145) * (0.8 + 0.4 * pN(vec2(vGW.x + vGW.z, vGW.y) * 5.0)), col, top);
  // D31 granite kerb top (groundgen KERB_TOP = 0.16 m, 1 cm over the 0.15 m apron): speckled grey stone, worn, grime where it meets the wall shade
  if (top * step(0.155, vGW.y) * step(vGW.y, 0.168) > 0.5) {
    col = vec3(0.35, 0.34, 0.325) * (0.84 + 0.32 * pN(p * 43.0)) * (0.88 + 0.24 * pN(p * 2.7 + 6.0)) * (1.0 - 0.35 * stain) * (1.0 - 0.3 * wall);
  }
  // groundgen marks the kerb-side vertices of the raised apron with extra blue (dirt along the kerb). Undo the tint before color_fragment multiplies it in.
#if defined( USE_COLOR ) || defined( USE_COLOR_ALPHA )
  if (vGW.y > 0.145 && vGW.y < 0.155 && top > 0.5) {
${GTEX ? '    float kerbK = clamp((vColor.b - vColor.r - 0.03) / 0.16, 0.0, 1.0); // 0 on tiles built before 2026-12-30\n    float kg = smoothstep(0.45, 1.0, kerbK + (pN(p * 2.6 + 44.0) - 0.5) * 0.45);\n    col = mix(col, vec3(0.085, 0.07, 0.05) * (0.7 + 0.6 * pN(p * 23.0)), kg * 0.55);\n' : ''}    col.b *= min(1.0, (vColor.r + 0.021) / max(vColor.b, 1e-3));
  }
#endif
  diffuseColor.rgb = col;
  pvH = h; pvK = dl * (1.0 - smoothstep(0.012, 0.05, fw));
}
`;

const PAVE_NOR = /* glsl */`
#include <normal_fragment_maps>
if (pvK > 0.0) {
  vec3 dpx = dFdx(-vViewPosition), dpy = dFdy(-vViewPosition);
  vec3 R1 = cross(dpy, normal), R2 = cross(normal, dpx);
  float det = dot(dpx, R1);
  vec3 grad = sign(det) * (dFdx(pvH) * R1 + dFdy(pvH) * R2);
  normal = normalize(abs(det) * normal - grad * pvK);
}
${GTEX ? 'normal = normalize(normal + (viewMatrix * vec4(-pvG.x, 0.0, -pvG.y, 0.0)).xyz);\n' : ''}`;


// 2026-12-25 light_1225 street bounce: shaded street ground only saw the blue HDRI sky (hangbai road b/r 1.9, photo 1.2): the warm light
// reflected by the sunlit facades opposite was missing (baked _gi on road tiles ~0.03, too sparse). Ground in sun shadow next to a lit row is
// where that bounce is strongest, so: extra indirect = sun colour x gain x tint, full where the direct sun is blocked, x `open` where it is lit.
// The sun colour comes from the light uniform, so it follows the sun / time of day. Tune: CFG.streetBounce, live window.__streetBounce.value.
const SBc = CFG.streetBounce || { gain: 0, open: 0, tint: [1, 1, 1] };
export const STREET_BOUNCE = { uSB: { value: new THREE.Vector4(SBc.tint[0] * SBc.gain, SBc.tint[1] * SBc.gain, SBc.tint[2] * SBc.gain, SBc.open) } };
if (new URLSearchParams(location.search).get('sb') === '0') STREET_BOUNCE.uSB.value.set(0, 0, 0, 0);
window.__streetBounce = STREET_BOUNCE.uSB;
const SB_DECL = 'uniform vec4 uSB;\n';
const SB_FRAG = `
#if NUM_DIR_LIGHTS > 0
{ vec3 sbB = BRDF_Lambert( material.diffuseColor );
  vec3 sbE = directionalLights[ 0 ].color * max( dot( normal, directionalLights[ 0 ].direction ), 0.0 ) * sbB;
  float sbLit = clamp( dot( reflectedLight.directDiffuse, vec3( 0.2126, 0.7152, 0.0722 ) ) / max( dot( sbE, vec3( 0.2126, 0.7152, 0.0722 ) ), 1e-6 ), 0.0, 1.0 );
  reflectedLight.indirectDiffuse += directionalLights[ 0 ].color * uSB.rgb * mix( uSB.w, 1.0, 1.0 - sbLit ) * sbB; } // street bounce
#endif`;

export function patchPavementMaterial(mat) {
  if (!GROUND.tex || mat.userData.pavePatched === mat.uuid) return; // a clone() copies userData but not onBeforeCompile: its uuid differs, so it gets patched again
  mat.userData.pavePatched = mat.uuid;
  mat.map = null; mat.normalMap = null; mat.roughnessMap = null; // the hexagon photo is replaced by the shader below
  mat.roughness = 0.92; mat.metalness = 0;
  const prevCompile = mat.onBeforeCompile;
  mat.onBeforeCompile = function (sh, r) {
    prevCompile?.call(this, sh, r);
    Object.assign(sh.uniforms, { uGT: GROUND.uniforms.uGT, uWet: GROUND.uniforms.uWet, uWetBox: GROUND.uniforms.uWetBox, uMeanT: GROUND.uniforms.uMeanT }, WD.uniforms, STREET_BOUNCE);
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', 'varying vec3 vGW;\n#include <common>')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n vGW = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\n' + PAVE_DECL + WD_GROUND + SB_DECL)
      .replace('#include <map_fragment>', PAVE_MAP(this.userData.aoWrapped ? 'clamp(vAOv, 0.0, 1.0)' : '1.0') + '\n diffuseColor.rgb = wdGround(diffuseColor.rgb, vGW, 3.0, 0.75);') // vAOv = baked _ao (declared by setupAO, which wraps this function)
      .replace('#include <normal_fragment_maps>', PAVE_NOR + WD_GNOR)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>' + (GTEX ? '\n roughnessFactor = mix(roughnessFactor, 0.34, pvGl);' : '') + WD_GROUGH)
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n reflectedLight.directSpecular *= 0.45; reflectedLight.indirectSpecular *= 0.5;' + SB_FRAG);
  };
  mat.customProgramCacheKey = () => 'ground-pave-v1wdsb' + (mat.userData.aoWrapped ? 'a' : '') + (GTEX ? 't' : '');
  mat.needsUpdate = true;
}

export const isPavementMaterial = (m) => !!m && m.name === 'M_pavement';

export const isGrassMaterial = (m) => !!m && /grass/i.test(m.name || '');

// ---- Asphalt (M_asphalt, D31 real streets) --------------------------------------------------------------------------------------------
// Why: the road was one flat grey sheet. pipeline/groundgen.py (_street) now gives kerbed roads road-local data: uv = (s/4, t/4) with s = metres
// along the way (mod 72) and t = lateral metres (+ left); COLOR_0 bytes R = junction-mouth distance, G = zebra distance, B = half width + paint
// profile (see groundgen.py header of the D31 block). From that the shader draws worn white paint (edge / centre / lane lines, zebras at the
// OSM footway=crossing ways, stop lines on the approach half), a concrete gutter with drain grates and wet stains, tyre tracks, repair patches,
// cracks and manhole lids. Old tiles (grey vertex colour, B >= 219) keep the v2 look. Far away the detail fades to its average.
// ---- ?roadwear=1 (2026-12-30, default off): the sheet of asphalt gets what a Hanoi street really has: utility-trench strips, long
// sealed cracks, alligator cracking in spots, oil drips where motorbikes park along the kerb, kerb dust, chipped paint. ALU only.
// Every decal reuses the gmR fade of ?gmfade, so nothing new turns blotchy from above. Legacy tiles (no road coordinates) get world-space parts.
const RW_ON = GM_Q.get('roadwear') !== '0'; // 2026-12-30 main: on by default after A/B; ?roadwear=0 = old
const RW_DECL = !RW_ON ? '' : /* glsl */`
float rwGloss = 0.0;
// F2 - F1 of a jittered 2x2 cell search: the crazed "crocodile skin" crack net
float rwNet(vec2 p) {
  vec2 i = floor(p - 0.5), f = p - i; float a = 8.0, b = 8.0;
  for (int k = 0; k < 4; k++) {
    vec2 c = vec2(float(k & 1), float(k >> 1)), o = c + 0.15 + 0.7 * vec2(rH(i + c), rH(i + c + 19.7));
    float d = length(f - o); if (d < a) { b = a; a = d; } else if (d < b) b = d;
  }
  return b - a;
}
`;
const ROAD_DECL = /* glsl */`
varying vec3 vRW; varying vec2 vRUv;
float rH(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float rN(vec2 p) {
  vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(rH(i), rH(i + vec2(1.0, 0.0)), f.x), mix(rH(i + vec2(0.0, 1.0)), rH(i + vec2(1.0, 1.0)), f.x), f.y);
}
// antialiased band of width w around c; thinner than a pixel -> fades to its coverage
float rBand(float x, float c, float w, float fw) { fw = max(fw, 1e-4); return clamp((w * 0.5 - abs(x - c)) / fw + 0.5, 0.0, 1.0) * min(1.0, 2.0 * w / fw); }
float rHW(float i) { return i < 0.5 ? 2.0 : i < 1.5 ? 2.5 : i < 2.5 ? 3.0 : i < 3.5 ? 3.25 : i < 4.5 ? 3.5 : i < 5.5 ? 4.5 : i < 6.5 ? 5.5 : 7.0; } // = groundgen.MARK_HW
vec3 rSrgb(vec3 c) { return mix(c * 12.92, 1.055 * pow(max(c, vec3(1e-6)), vec3(1.0 / 2.4)) - 0.055, step(vec3(0.0031308), c)) * 255.0; }
float rWet = 0.0;
float gtGl = 0.0; vec2 gtG = vec2(0.0);
${GTEX ? stochGlsl('rN') + gradGlsl('rH') : ''}`;

const RW_ROAD = /* glsl */`
    { // [roadwear] road coordinates
      float rwK = (1.0 - 0.75 * gmR) * (1.0 - 0.5 * inJ);
      // utility trench: a 0.45-0.8 m strip along the way, 8-30 m long, newer (darker) or older (greyer) tar, sealed edges
      float seg = floor(s / 36.0);
      for (float n = 0.0; n < 2.0; n += 1.0) {
        vec2 id = vec2(seg, n * 7.0 + 3.0 + floor(hw));
        if (rH(id) < 0.42) continue;
        float tc = (rH(id + 4.0) - 0.5) * 2.0 * max(hw - 0.9, 0.2), wd = 0.45 + 0.35 * rH(id + 9.0);
        float len = 8.0 + 22.0 * rH(id + 2.0), s0 = seg * 36.0 + rH(id + 6.0) * (36.0 - len);
        float inS = smoothstep(s0 - fs, s0 + fs, s) * (1.0 - smoothstep(s0 + len - fs, s0 + len + fs, s));
        float tt = t - tc + 0.05 * (rN(vec2(s * 0.8, n)) - 0.5);
        float body = rBand(tt, 0.0, wd, ft) * inS;
        col = mix(col, col * (rH(id + 8.0) > 0.4 ? 0.74 : 1.17) * (0.93 + 0.14 * rN(w * 11.0)), body * 0.85 * rwK);
        col *= 1.0 - 0.3 * (rBand(abs(tt), wd * 0.5, 0.025, ft) * inS + rBand(s, s0, 0.03, fs) * rBand(tt, 0.0, wd, ft)) * rwK * dq;
      }
      // sealed cracks: one meandering lengthwise line per 14 m, one crosswise every ~11 m
      float sg1 = floor(s / 14.0), t1 = (rH(vec2(sg1, 41.0)) - 0.5) * 2.0 * (hw - 0.6);
      float l1 = rBand(t, t1 + 0.22 * (rN(vec2(s * 0.9, sg1)) - 0.5) + 0.06 * (rN(vec2(s * 4.0, 1.0)) - 0.5), 0.022, ft) * step(0.35, rH(vec2(sg1, 5.0)));
      float sg2 = floor(s / 11.0), s2 = (sg2 + 0.2 + 0.6 * rH(vec2(sg2, 13.0))) * 11.0;
      float l2 = rBand(s, s2 + 0.3 * (rN(vec2(t * 1.7, sg2)) - 0.5) + 0.07 * (rN(vec2(t * 7.0, 2.0)) - 0.5), 0.02, fs)
               * step(0.55, rH(vec2(sg2, 27.0))) * smoothstep(-0.3, 0.3, t * (rH(vec2(sg2, 3.0)) - 0.5) + 0.15);
      col *= 1.0 - 0.45 * max(l1, l2) * step(at, hw - 0.2) * rwK * dq;
      // motorbikes parked at the kerb: oil drips under each engine, scuffs from kick stands, in clusters along the way
      float bay = floor(s / 0.78), side = step(0.0, t);
      vec2 bid = vec2(bay, side * 57.0 + floor(hw));
      float clus = smoothstep(0.42, 0.62, rN(vec2(s * 0.06, side * 9.0 + 1.0)));
      vec2 od = vec2((fract(s / 0.78) - 0.3 - 0.4 * rH(bid)) * 0.78, at - (hw - 0.75 - 0.35 * rH(bid + 3.0)));
      od += (vec2(rN(w * 6.0), rN(w * 6.0 + 8.0)) - 0.5) * 0.12;
      float oil = (1.0 - smoothstep(0.4, 1.0, length(od / vec2(0.09 + 0.13 * rH(bid + 5.0), 0.2 + 0.2 * rH(bid + 7.0))))) * clus * step(0.3, rH(bid + 11.0));
      float kbx = smoothstep(hw - 1.6, hw - 1.0, at) * (1.0 - smoothstep(hw - 0.05, hw + 0.15, at));
      col *= 1.0 - 0.13 * clus * kbx * rwK;                                   // the parking strip is greyer-dark overall
      col = mix(col, vec3(0.035, 0.032, 0.028), oil * 0.66 * rwK * step(at, hw));
      rwGloss = max(rwGloss, oil * step(0.6, rH(bid + 13.0)) * rwK * dq);
      // engine drips down the middle of each lane
      float drip = step(0.62, rN(vec2(s * 5.0, floor(at / lw) + 3.0))) * rBand(lt + 0.2 * (rN(vec2(s * 0.3, 4.0)) - 0.5), lw * 0.5, 0.22, ft) * rN(vec2(s * 9.0, t * 9.0));
      col *= 1.0 - 0.3 * drip * (1.0 - inJ) * dq * rwK;
      // dry dust and grit swept against the kerb
      float dust = smoothstep(hw - 0.34, hw - 0.08, at) * (1.0 - smoothstep(hw + 0.1, hw + 0.3, at)) * (0.4 + 0.6 * rN(vec2(s * 1.4, t * 8.0)));
      col = mix(col, vec3(0.29, 0.25, 0.19), dust * 0.42 * rwK);
    }
`;
const RW_WORLD = /* glsl */`
  { // [roadwear] world space: crack nets + sealed blobs (old and new tiles)
    float rwK = 1.0 - 0.75 * gmR0;
    vec2 wp = w + vec2(rN(w * 0.9), rN(w * 0.9 + 33.0)) * 0.5;
    float netM = smoothstep(0.74, 0.86, rN(w * 0.27 + 71.0)) * (1.0 - smoothstep(0.012, 0.05, fw));
    if (netM > 0.001) {
      float e = rwNet(wp * 4.3 + vec2(rN(w * 6.0), rN(w * 6.0 + 2.0)) * 0.45);
      col *= 1.0 - 0.3 * netM * (1.0 - smoothstep(0.006, 0.028 + fw * 3.0, e)) * smoothstep(0.3, 0.6, rN(w * 2.1 + 3.0));
    }
    // filled potholes / cuts: rough rectangles, one maybe per 4.5 m cell, each turned its own way, ragged edge, tar seam
    vec2 pid = floor(w / 4.5);
    if (rH(pid + 61.0) > 0.8) {
      float ang = rH(pid + 62.0) * 3.14159; mat2 R = mat2(cos(ang), -sin(ang), sin(ang), cos(ang));
      vec2 q = R * (w - (pid + 0.3 + 0.4 * vec2(rH(pid + 63.0), rH(pid + 64.0))) * 4.5);
      q += (vec2(rN(w * 5.0), rN(w * 5.0 + 19.0)) - 0.5) * 0.16;
      vec2 hs = vec2(0.22 + 0.55 * rH(pid + 65.0), 0.18 + 0.3 * rH(pid + 66.0));
      vec2 d = abs(q) - hs; float sd = max(d.x, d.y);
      float body = 1.0 - smoothstep(-fw, fw, sd);
      col = mix(col, col * (rH(pid + 67.0) > 0.45 ? 0.76 : 1.16) * (0.9 + 0.2 * rN(w * 14.0)), body * 0.85 * rwK);
      col *= 1.0 - 0.3 * (1.0 - smoothstep(0.008, 0.02 + fw, abs(sd))) * rwK * dq;
    }
    col *= 1.0 + 0.12 * (rN(w * vec2(0.23, 0.19) + 5.0) - 0.5) + 0.07 * (rN(w * 1.3) - 0.5) * rwK;
  }
`;

// [gtex] road coordinates: tar-bead seams (lane joint + cross joints where a day's paving ended), puddles lying in the gutter.
const GT_ROAD = /* glsl */`
    {
      float gk = 1.0 - smoothstep(0.02, 0.09, fw);
      float sg3 = floor(s / 23.0), s3 = (sg3 + 0.15 + 0.7 * rH(vec2(sg3, 83.0))) * 23.0;
      float seamX = rBand(s + 0.09 * (rN(vec2(t * 3.0, sg3)) - 0.5), s3, 0.045, fs) * step(0.35, rH(vec2(sg3, 87.0)));
      float seamL = rBand(t + 0.07 * (rN(vec2(s * 1.6, 9.0)) - 0.5), 0.35 * (rH(vec2(floor(hw), 89.0)) - 0.5), 0.035, ft)
                  * smoothstep(0.35, 0.5, rN(vec2(s * 0.045, 91.0)));
      float seam = max(seamX, seamL) * step(at, hw - 0.3) * gk * (1.0 - inJ);
      col = mix(col, vec3(0.035, 0.033, 0.032), seam * 0.75);
      gtGl = max(gtGl, seam * 0.5);
      float pn = rN(vec2(s * 0.55, t * 1.3) + 300.0) * 0.82 + rN(w * 5.0) * 0.18;
      float band = smoothstep(hw - 1.15, hw - 0.45, at) * (1.0 - smoothstep(hw - 0.04, hw + 0.04, at));
      float pud = smoothstep(0.69, 0.72, pn) * band * (1.0 - gmR) * (1.0 - inJ);
      col *= 1.0 - 0.14 * smoothstep(0.62, 0.69, pn) * band * (1.0 - gmR);          // damp rim around the puddle
      col *= 1.0 - 0.3 * pud;
      gtGl = max(gtGl, pud * 0.85);
      rWet = max(rWet, pud);
    }
`;
// [gtex] world space (every road): resurfaced stretches and macro tone, loose chippings + detail normal close to the eye.
const GT_WORLD = /* glsl */`
  {
    float big = rN(w * 0.031 + 80.0) + (rN(w * 0.21 + 4.0) - 0.5) * 0.12;
    col *= 1.0 - 0.09 * smoothstep(0.6, 0.63, big) + 0.07 * smoothstep(0.34, 0.31, big);
    col *= mix(vec3(0.97, 1.0, 1.03), vec3(1.04, 1.0, 0.95), rN(w * 0.055 + 31.0));
    float dn = 1.0 - smoothstep(0.004, 0.018, fw);
    if (dn > 0.0) {
      vec3 n1 = gtND(w * 31.0), n2 = gtND(w * 77.0 + 5.0);
      gtG = (n1.yz * 31.0 * 0.0024 + n2.yz * 77.0 * 0.0012) * dn * (1.0 - rWet);
      col *= 1.0 + ((n2.x - 0.5) * 0.3 + smoothstep(0.78, 0.92, n1.x) * 0.35 - smoothstep(0.22, 0.1, n1.x) * 0.2) * dn;
    }
  }
`;

// [gtex] the glb asphalt photo repeats every 4 m along the road: sample it stochastically instead of the plain map lookup
const ROAD_MAP = /* glsl */`
#include <map_fragment>
${GTEX ? '#ifdef USE_MAP\n  diffuseColor.rgb = diffuse * gtStoch(map, vMapUv, dFdx(vMapUv), dFdy(vMapUv));\n#endif\n' : ''}{
  vec2 w = vRW.xz;
  float l = dot(diffuseColor.rgb, vec3(0.299, 0.587, 0.114));
  float fw = length(fwidth(w));
  float dq = 1.0 - smoothstep(0.03, 0.2, fw);
  float k = 0.88 + 0.24 * rN(w * 0.09);
  k *= 1.0 + 0.1 * (rN(w * 0.31 + 9.0) - 0.5) - 0.1 * (rN(w * 0.18 + 40.0) - 0.5);
  k *= 1.0 + (rN(w * 7.0) - 0.5) * 0.16 * dq + (rN(w * 23.0) - 0.5) * 0.1 * dq;
  vec3 col = vec3(l * 0.95) * vec3(1.03, 1.0, 0.95) * k;
#ifdef RD_VC
  vec3 code = rSrgb(vColor.rgb);
#else
  vec3 code = vec3(255.0);
#endif
  float gmR0 = ${GMF_S} * smoothstep(0.015, 0.05, fw);
  if (code.b > 219.0) {
#ifdef RD_VC
    col *= vColor.rgb; // legacy tile: per-road grey tone
#endif
  } else {
    float cb = floor((code.b - 52.0) / 3.0 + 0.5);
    float hwI = floor(cb / 6.0 + 0.01), mode = cb - hwI * 6.0;
    float hw = rHW(hwI);
    float dj = (code.r - 52.0) / 6.0 - 2.0, dz = (code.g - 52.0) / 6.0;
    float s = vRUv.x * 4.0, t = vRUv.y * 4.0, at = abs(t);
    float fs = max(fwidth(s), 1e-4), ft = max(fwidth(t), 1e-4), fz = max(fwidth(dz), 1e-4);
    bool one = mode > 3.5;
    float lanes = one ? max(1.0, floor(2.0 * hw / 3.2 + 0.3)) : max(1.0, floor(hw / 3.2 + 0.3));
    float lw = one ? 2.0 * hw / lanes : hw / lanes;
    float inJ = 1.0 - smoothstep(-0.5, 1.5, dj);
    // tyre tracks: two darker polished bands per lane
    float lt = one ? mod(t + hw, lw) : mod(at, lw);
    float tyre = (rBand(lt, lw * 0.5 - 0.8, 0.6, ft) + rBand(lt, lw * 0.5 + 0.8, 0.6, ft)) * (0.55 + 0.45 * rN(vec2(s * 0.05, t))) * (1.0 - inJ);
    float gmR = ${GMF_S} * smoothstep(0.015, 0.05, fw); // decals fade out between ~12 m and ~40 m (main 12-29: 45 m views were still blotchy)
    col *= 1.0 - 0.12 * tyre * (1.0 - 0.8 * gmR);
    // repair patches: rectangles in road coordinates (darker new tar or bleached old)
    vec2 pc = vec2(floor(s / 6.0), floor((t + 8.0) / 2.4)), pf = vec2(fract(s / 6.0), fract((t + 8.0) / 2.4));
    vec2 pin = vec2(0.08 + 0.3 * rH(pc + 1.3), 0.08 + 0.3 * rH(pc + 8.1));
    float inPatch = step(0.9, rH(pc + 3.7)) * rBand(pf.x, 0.5, 1.0 - 2.0 * pin.x, fs / 6.0) * rBand(pf.y, 0.5, 1.0 - 2.0 * pin.y, ft / 2.4) * step(at, hw - 0.45);
    col = mix(col, col * (rH(pc + 5.0) > 0.5 ? mix(0.7, 0.82, ${GMF_S}) : mix(1.16, 1.08, ${GMF_S})), inPatch * (1.0 - 0.6 * gmR));
    // cracks: noise iso-lines stretched along the road, near only
    // these noise iso-lines were the 6-10 m black "snakes" and the dark ellipse rings at street level (cn above): GMF = 1 -> shorter, thinner, fainter, fewer
    float cn2 = abs(rN(vec2(s * mix(0.35, 1.1, ${GMF_S}), t * 1.6) + 17.0) - 0.5);
    col *= 1.0 - mix(0.45, 0.2, ${GMF_S}) * (1.0 - smoothstep(mix(0.004, 0.002, ${GMF_S}), mix(0.012, 0.008, ${GMF_S}) + fw * 1.5, cn2))
         * smoothstep(mix(0.55, 0.68, ${GMF_S}), mix(0.75, 0.82, ${GMF_S}), rN(vec2(s, t) * 0.11 + 4.0)) * dq;
    // gutter: 35 cm concrete strip at the kerb, a joint every metre, grime in the corner
    // GMG = 1: only the last 0.35 m before the kerb; beyond hw (mesh wider than the data) stays asphalt, no 3-4 m concrete strip
    float gut = smoothstep(hw - 0.35 - ft, hw - 0.35 + ft, at) * (1.0 - ${GMG_S} * smoothstep(hw + 0.1, hw + 0.4, at));
    vec3 gc = vec3(0.30, 0.29, 0.27) * (0.85 + 0.3 * rN(w * 3.0)) * (1.0 - 0.35 * rBand(mod(s, 1.0), 0.5, 0.02, fs) * dq);
    gc *= 1.0 - 0.5 * smoothstep(hw - 0.12, hw, at);
    col = mix(col, gc, gut);
    // wet stains along the gutter (darker + glossy)
    // GMF = 1: the stain is the long black / glossy "skid" (8 m x 1.7 m): rarer, 3x shorter, fainter, only inside the gutter band, gone with distance
    float wetT = mix(0.5, 0.64, ${GMF_S});
    rWet = smoothstep(wetT, wetT + 0.22, rN(vec2(s * mix(0.12, 0.3, ${GMF_S}), at * 0.6) + 23.0)) * smoothstep(hw - 1.3, hw - 0.25, at)
         * (1.0 - ${GMF_S} * smoothstep(hw + 0.1, hw + 0.3, at)) * (1.0 - inJ) * (1.0 - gmR);
    col *= 1.0 - mix(0.38, 0.2, ${GMF_S}) * rWet;
    // drain grate every 24 m per side, in the gutter
    float sg = mod(s + (t > 0.0 ? 12.0 : 0.0), 24.0);
    float drain = rBand(sg, 12.0, 0.62, fs) * rBand(at, hw - 0.19, 0.34, ft) * (1.0 - inJ);
    float slot = rBand(fract(sg * 16.0), 0.5, 0.45, fs * 16.0);
    col = mix(col, mix(vec3(0.025), vec3(0.12, 0.11, 0.10), slot * dq + (1.0 - dq) * 0.4), drain);
    // manhole lid every 36 m at a hashed lateral spot
    float ms = mod(s, 36.0) - 18.0;
    float mt = (rH(vec2(floor(s / 36.0), 2.0)) - 0.5) * max(0.0, hw - 1.3) * 1.4;
    float mr = length(vec2(ms, t - mt));
    float lid = (1.0 - smoothstep(0.3, 0.3 + fw, mr)) * step(2.4, hw) * (1.0 - inJ);
    col = mix(col, vec3(0.07, 0.065, 0.06) * (0.8 + 0.2 * rBand(fract((ms + t) * 12.0), 0.5, 0.5, fw * 12.0) * dq), lid);
    col = mix(col, vec3(0.17, 0.165, 0.16), rBand(mr, 0.33, 0.05, fw) * step(2.4, hw) * (1.0 - inJ) * dq);
${RW_ON ? RW_ROAD : ''}${GTEX ? GT_ROAD : ''}    // paint
    float paint = 0.0;
    float dash = rBand(mod(s, 9.0), 1.5, 3.0, fs), clr = step(3.4, dz) * smoothstep(0.5, 2.0, dj);
    if (mode > 0.5) {
      float edgeOn = (abs(mode - 2.0) < 0.5 || abs(mode - 3.0) < 0.5 || abs(mode - 5.0) < 0.5) ? 1.0 : 0.0;
      paint = edgeOn * rBand(at, hw - 0.5, 0.15, ft) * smoothstep(0.5, 2.0, dj);
      if (!one) {
        paint = max(paint, rBand(t, 0.0, 0.15, ft) * (abs(mode - 3.0) < 0.5 ? 1.0 : dash) * clr);
        for (float q = 1.0; q < 4.0; q += 1.0) if (q < lanes) paint = max(paint, rBand(at, q * lw, 0.12, ft) * dash * clr);
      } else {
        for (float q = 1.0; q < 6.0; q += 1.0) if (q < lanes) paint = max(paint, rBand(t + hw, q * lw, 0.12, ft) * dash * clr);
      }
    }
    // zebra (any kerbed road with an OSM crossing): 3 m long bars parallel to the road, 0.5 m paint / 0.5 m gap
    paint = max(paint, rBand(dz, 0.0, 3.0, fz) * rBand(fract((t + hw + 0.25) / 1.0), 0.5, 0.5, ft) * step(at, hw - 0.6));
    // stop line 0.4 m wide, 1.2 m before the zebra, on the half where traffic comes in (right-hand traffic; one-way = along the way)
    float gdot = dFdx(dz) * dFdx(s) + dFdy(dz) * dFdy(s); // < 0: the crossing is ahead (+s)
    float app = one ? step(gdot, 0.0) : (gdot < 0.0 ? step(t, 0.0) : step(0.0, t));
    paint = max(paint, rBand(dz, 2.7, 0.4, fz) * app * step(at, hw - 0.4) * step(0.5, mode));
    float wear = clamp(smoothstep(0.25, 0.75, rN(vec2(s * 0.7, t * 2.0) + 50.0)) * 0.5 + 0.5 * mix(0.6, smoothstep(0.2, 0.6, rN(w * 6.0)), dq), 0.0, 1.0);
    wear *= 1.0 - 0.6 * tyre;
${RW_ON ? '    wear *= 1.0 - 0.75 * smoothstep(0.42, 0.72, rN(vec2(s * 2.3, t * 6.0) + 9.0) * 0.6 + rN(w * 13.0) * 0.4) * dq; // [roadwear] chipped, flaked paint\n    wear *= 0.72 + 0.28 * smoothstep(0.3, 0.6, rN(vec2(s * 0.09, t * 0.7)));\n' : ''}    col = mix(col, vec3(0.6, 0.6, 0.56) * (0.9 + 0.1 * k), paint * wear * 0.92);
    rWet *= 1.0 - paint;
  }
${RW_ON ? RW_WORLD : ''}${GTEX ? GT_WORLD : ''}  diffuseColor.rgb = col;
}
`;

// Returns true when patched. Shares GROUND (no textures needed: it reads the glb asphalt photo for grain). Chains any earlier onBeforeCompile;
// buildingmat.setupAO wraps this one later and keeps the baked _ao working.
export function patchAsphaltMaterial(mat) {
  if (!mat || mat.name !== 'M_asphalt') return false;
  if (mat.userData.roadPatched === mat.uuid) return true;
  mat.userData.roadPatched = mat.uuid;
  const prevCompile = mat.onBeforeCompile;
  mat.onBeforeCompile = function (sh, r) {
    prevCompile?.call(this, sh, r);
    const vc = this.vertexColors ? '#define RD_VC 1\n' : '';
    Object.assign(sh.uniforms, WD.uniforms, STREET_BOUNCE);
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', 'varying vec3 vRW; varying vec2 vRUv;\n#include <common>')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n vRW = (modelMatrix * vec4(transformed, 1.0)).xyz; vRUv = uv;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\n' + vc + ROAD_DECL + RW_DECL + WD_GROUND + SB_DECL)
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>' + SB_FRAG)
      .replace('#include <map_fragment>', ROAD_MAP + '\n diffuseColor.rgb = wdGround(diffuseColor.rgb, vRW, 5.0, 0.8);')
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n' + (GTEX ? 'normal = normalize(normal + (viewMatrix * vec4(-gtG.x, 0.0, -gtG.y, 0.0)).xyz);\n' : '') + WD_GNOR)
      .replace('#include <color_fragment>', '')
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n roughnessFactor *= mix(1.0, ' + (GMFADE ? '0.6' : '0.35') + ', rWet);' + (RW_ON ? '\n roughnessFactor = mix(roughnessFactor, 0.32, rwGloss);' : '') + (GTEX ? '\n roughnessFactor = mix(roughnessFactor, 0.3, gtGl);' : '') + WD_GROUGH.replace('wdGRw)', 'wdGRw * (1.0 - rWet))'));
  };
  mat.customProgramCacheKey = () => 'road-asphalt-d31wdsb' + (mat.vertexColors ? 'c' : '') + (RW_ON ? 'w' : '') + (GTEX ? 't' : '');
  mat.needsUpdate = true;
  return true;
}

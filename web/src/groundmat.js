// Grass ground material: one shader patch for every grass surface (city lawns, islets).
// Why: the glb grass is a single tiled photo with flat vertex tint, which reads as plastic. Here the albedo is
// built from world-space layers (lush / dry / mossy dirt) with noise masks, a damp band along the lake edge,
// a far copy of the texture at another scale and angle (kills tiling) and a detail normal. Specular is cut
// (real turf is matte). Falls back to the glb look if the textures are missing.
import * as THREE from 'three';
import { wantedQuality, CFG } from './config.js';
import { WD, WD_GROUND, WD_GNOR, WD_GROUGH } from './walldetail.js';   // walldetail: close-range photo grain (pavement concrete, asphalt)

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
`;

const FRAG_MAP = /* glsl */`
{
  vec2 gp = vGW.xz;
  mat2 rot = mat2(0.80, -0.60, 0.60, 0.80);
  vec3 a1 = texture2D(uGA, gp * 0.36).rgb;
  vec3 a2 = texture2D(uGA, rot * gp * 0.057 + 0.31).rgb;
  vec3 b1 = texture2D(uGB, rot * gp * 0.23 + 0.5).rgb;
  vec3 mA = uMean.rgb;
  vec3 lush = mix(vec3(1.0), a1 / mA, 0.7) * clamp(a2 / mA, vec3(0.75), vec3(1.4));
  vec3 lushB = mix(vec3(1.0), b1 / uMeanB, 0.7) * clamp(a2 / mA, vec3(0.75), vec3(1.4));
  lush = mix(lush, lushB, smoothstep(0.3, 0.7, gNoise(gp * 0.045 + 40.0)) * 0.7);
  lush *= uPalLush;
  vec3 dryC = (texture2D(uGD, gp * 0.2).rgb / uMeanD) * uPalDry;
  vec3 dirtC = (texture2D(uGT, rot * gp * 0.16).rgb / uMeanT) * uPalDirt;
  vec2 mac = grassMacro(gp);
  float wd = texture2D(uWet, (gp - uWetBox.xy) * uWetBox.zw).r * 16.0;
  float damp = 1.0 - smoothstep(0.2, 5.5, wd);
  vec3 col = mix(lush, dryC, mac.x * (1.0 - 0.7 * damp));
  col = mix(col, dirtC, clamp(mac.y * (1.0 - damp * 0.6) + (1.0 - smoothstep(0.0, 0.9, wd)) * 0.2, 0.0, 1.0));
  col *= mix(1.0, 0.74, damp);
  diffuseColor.rgb = col;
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
  mat.customProgramCacheKey = () => 'ground-grass-v1';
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
`;

// 2026-12-28 review: per-paver tone was 0.58..1.38 (+-40 %) = chessboard. Now +-PVJ (default 0.12), hue drift halved. ?pvj=0.4 = the old look.
const PVJ = (() => { try { const v = parseFloat(new URLSearchParams(location.search).get('pvj')); return Number.isFinite(v) ? v : 0.12; } catch (e) { return 0.12; } })();
const PVJ_S = PVJ.toFixed(3), PVH_S = (PVJ >= 0.3 ? 1 : 0.5).toFixed(2);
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
  vec3 grain = texture2D(uGT, p * 2.3).rgb / uMeanT; // sampled outside the branch (derivatives)
  vec3 col = base * 0.97; float h = 0.0;
  if (dl > 0.001) {
    float row = floor(p.y / g.y);
    vec2 q = vec2(p.x / g.x + g.z * 0.5 * mod(row, 2.0), p.y / g.y);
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
    // joint: dirt, moss where damp (lakeside, wall feet) ; soil around the paver edge
    float jq = 1.0 / (1.0 + fw / jw * 0.35); // thin joints melt into the paver colour with distance
    float j = (1.0 - smoothstep(jw * 0.5, jw + fw * 0.8, d)) * jq;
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
    // paver height: own offset + tilt, rounded edge, sunk joint, hole when missing
    float bev = smoothstep(0.0, 0.012, d);
    h = (r.x - 0.5) * 0.005 + dot(r - 0.5, (f - 0.5) * g.xy) * 0.025 - (1.0 - bev) * 0.0025 - jh * 0.004 - miss * 0.03 - crack * 0.002;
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
  }
  // repair tar, oil stains, worn / bleached patches, grime at wall feet
  float tar = smoothstep(0.80, 0.84, pN(p * 0.33 + pN(p * 1.7) * 0.8 + vec2(40.0, 12.0)));
  col = mix(col, vec3(0.045, 0.045, 0.05) * (0.8 + 0.4 * pN(p * 9.0)), tar * 0.9);
  float stain = smoothstep(0.52, 0.8, pN(p * 0.9 + 31.0) * 0.6 + pN(p * 0.27 + 5.0) * 0.4) * 0.45
              + smoothstep(0.74, 0.8, pN(p * 2.2 + 3.0)) * smoothstep(0.5, 0.72, pN(p * 0.31)) * 0.4;
  col *= 1.0 - stain * (0.5 + 0.5 * (1.0 - lakeK * 0.3));
  float worn = smoothstep(0.58, 0.8, pN(p * 0.42 + 90.0));
  col = mix(col, vec3(dot(col, vec3(0.3333))) * 1.12 + 0.01, worn * 0.35);
  col *= 1.0 - 0.45 * wall;
  col *= mix(vec3(1.0), vec3(0.85, 0.95, 0.7), wall * 0.25);
  // vertical faces (kerbs, plinths): plain concrete, vertex colour still applies
  col = mix(vec3(0.16, 0.155, 0.145) * (0.8 + 0.4 * pN(vec2(vGW.x + vGW.z, vGW.y) * 5.0)), col, top);
  // D31 granite kerb top (groundgen KERB_TOP = 0.16 m, 1 cm over the 0.15 m apron): speckled grey stone, worn, grime where it meets the wall shade
  if (top * step(0.155, vGW.y) * step(vGW.y, 0.168) > 0.5) {
    col = vec3(0.35, 0.34, 0.325) * (0.84 + 0.32 * pN(p * 43.0)) * (0.88 + 0.24 * pN(p * 2.7 + 6.0)) * (1.0 - 0.35 * stain) * (1.0 - 0.3 * wall);
  }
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
`;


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
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>' + WD_GROUGH)
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n reflectedLight.directSpecular *= 0.45; reflectedLight.indirectSpecular *= 0.5;' + SB_FRAG);
  };
  mat.customProgramCacheKey = () => 'ground-pave-v1wdsb' + (mat.userData.aoWrapped ? 'a' : '');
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
`;

const ROAD_MAP = /* glsl */`
#include <map_fragment>
{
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
    col *= 1.0 - 0.12 * tyre;
    // repair patches: rectangles in road coordinates (darker new tar or bleached old)
    vec2 pc = vec2(floor(s / 6.0), floor((t + 8.0) / 2.4)), pf = vec2(fract(s / 6.0), fract((t + 8.0) / 2.4));
    vec2 pin = vec2(0.08 + 0.3 * rH(pc + 1.3), 0.08 + 0.3 * rH(pc + 8.1));
    float inPatch = step(0.9, rH(pc + 3.7)) * rBand(pf.x, 0.5, 1.0 - 2.0 * pin.x, fs / 6.0) * rBand(pf.y, 0.5, 1.0 - 2.0 * pin.y, ft / 2.4) * step(at, hw - 0.45);
    col = mix(col, col * (rH(pc + 5.0) > 0.5 ? 0.7 : 1.16), inPatch);
    // cracks: noise iso-lines stretched along the road, near only
    float cn = abs(rN(vec2(s * 0.35, t * 1.6) + 17.0) - 0.5);
    col *= 1.0 - 0.45 * (1.0 - smoothstep(0.004, 0.012 + fw * 1.5, cn)) * smoothstep(0.55, 0.75, rN(vec2(s, t) * 0.11 + 4.0)) * dq;
    // gutter: 35 cm concrete strip at the kerb, a joint every metre, grime in the corner
    float gut = smoothstep(hw - 0.35 - ft, hw - 0.35 + ft, at);
    vec3 gc = vec3(0.30, 0.29, 0.27) * (0.85 + 0.3 * rN(w * 3.0)) * (1.0 - 0.35 * rBand(mod(s, 1.0), 0.5, 0.02, fs) * dq);
    gc *= 1.0 - 0.5 * smoothstep(hw - 0.12, hw, at);
    col = mix(col, gc, gut);
    // wet stains along the gutter (darker + glossy)
    rWet = smoothstep(0.5, 0.72, rN(vec2(s * 0.12, at * 0.6) + 23.0)) * smoothstep(hw - 1.3, hw - 0.25, at) * (1.0 - inJ);
    col *= 1.0 - 0.38 * rWet;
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
    // paint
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
    col = mix(col, vec3(0.6, 0.6, 0.56) * (0.9 + 0.1 * k), paint * wear * 0.92);
    rWet *= 1.0 - paint;
  }
  diffuseColor.rgb = col;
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
      .replace('#include <common>', '#include <common>\n' + vc + ROAD_DECL + WD_GROUND + SB_DECL)
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>' + SB_FRAG)
      .replace('#include <map_fragment>', ROAD_MAP + '\n diffuseColor.rgb = wdGround(diffuseColor.rgb, vRW, 5.0, 0.8);')
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n' + WD_GNOR)
      .replace('#include <color_fragment>', '')
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n roughnessFactor *= mix(1.0, 0.35, rWet);' + WD_GROUGH.replace('wdGRw)', 'wdGRw * (1.0 - rWet))'));
  };
  mat.customProgramCacheKey = () => 'road-asphalt-d31wdsb' + (mat.vertexColors ? 'c' : '');
  mat.needsUpdate = true;
  return true;
}

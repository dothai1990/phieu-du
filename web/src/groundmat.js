// Grass ground material: one shader patch for every grass surface (city lawns, islets).
// Why: the glb grass is a single tiled photo with flat vertex tint, which reads as plastic. Here the albedo is
// built from world-space layers (lush / dry / mossy dirt) with noise masks, a damp band along the lake edge,
// a far copy of the texture at another scale and angle (kills tiling) and a detail normal. Specular is cut
// (real turf is matte). Falls back to the glb look if the textures are missing.
import * as THREE from 'three';
import { wantedQuality } from './config.js';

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
    vec3 pc = base * (0.58 + 0.8 * r.x) * vec3(1.0 + 0.2 * (r.y - 0.5), 1.0, 1.0 - 0.3 * (r.y - 0.5));
    float repl = step(r2, 0.09);
    pc = mix(pc, vec3(0.27, 0.26, 0.24) * (0.9 + 0.2 * r.y), repl);
    float miss = step(0.985, r2);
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

export function patchPavementMaterial(mat) {
  if (!GROUND.tex || mat.userData.pavePatched === mat.uuid) return; // a clone() copies userData but not onBeforeCompile: its uuid differs, so it gets patched again
  mat.userData.pavePatched = mat.uuid;
  mat.map = null; mat.normalMap = null; mat.roughnessMap = null; // the hexagon photo is replaced by the shader below
  mat.roughness = 0.92; mat.metalness = 0;
  const prevCompile = mat.onBeforeCompile;
  mat.onBeforeCompile = function (sh, r) {
    prevCompile?.call(this, sh, r);
    Object.assign(sh.uniforms, { uGT: GROUND.uniforms.uGT, uWet: GROUND.uniforms.uWet, uWetBox: GROUND.uniforms.uWetBox, uMeanT: GROUND.uniforms.uMeanT });
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', 'varying vec3 vGW;\n#include <common>')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n vGW = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\n' + PAVE_DECL)
      .replace('#include <map_fragment>', PAVE_MAP(this.userData.aoWrapped ? 'clamp(vAOv, 0.0, 1.0)' : '1.0')) // vAOv = baked _ao (declared by setupAO, which wraps this function)
      .replace('#include <normal_fragment_maps>', PAVE_NOR)
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n reflectedLight.directSpecular *= 0.45; reflectedLight.indirectSpecular *= 0.5;');
  };
  mat.customProgramCacheKey = () => 'ground-pave-v1' + (mat.userData.aoWrapped ? 'a' : '');
  mat.needsUpdate = true;
}

export const isPavementMaterial = (m) => !!m && m.name === 'M_pavement';

export const isGrassMaterial = (m) => !!m && /grass/i.test(m.name || '');

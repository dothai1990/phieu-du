// D24 photo atlas of real windows, doors, shop fronts and a balcony (web/assets/facade_atlas, cropped from Commons photos).
// Loads meta.json + the albedo (2K at Thấp, 4K at Cao/Tối đa) + the normal map (Cao and up), builds a small float texture with the
// per-cell rects, and switches the far-facade shader (buildingmat.js) and the near-detail material M_facadeAtlas over to it.
// Meta is read with a top-left origin (v grows downward), which is also glTF's uv convention, so textures use flipY = false.
import * as THREE from 'three';
import { atlasUniforms as U } from './buildingmat.js';
import { wantedQuality } from './config.js';
import { intU, INT_ON, INT_DECL, INT_NEAR, setInteriorQuality, setInteriorSwatches } from './interior.js';   // [interior] rooms behind the glass of near window units
import { WINSOFT_ON, GLASS2_ON, nearVertex, NEAR_HEAD, WS_NEAR_MAP, WS_NEAR_NRM, G2_NEAR_REFL, patchNearGlass } from './glass.js';   // [winsoft] [glass2]

const TYPES = ['window_tube', 'window_french', 'door', 'shopfront', 'balcony', 'window_modern']; // row order in the shader (uATM)
const WIDTH = 64;
// D25: shop-front crops that read as text/brand (sf014, sf018) or reveal a trade (sf068a mannequins, sf069a/b painted figures)
// Source of truth = meta.json "exclude" (pack_atlas writes it, winunit reads it); this list is only the fallback for older meta files.
const NO_TEXT_FALLBACK = ['sf014', 'sf018', 'sf068a', 'sf069a', 'sf069b'];

const state = { tex: {}, loading: {}, near: new Set(), q: 'low', ok: false, attribution: [], base: '', files: {} };
// Photos are de-lit (sun/shade divided out, meta v2 albedo_delit*): used everywhere without the shader de-light. ?atraw=1 = old behaviour (raw photo + shader de-light) for A/B.
const RAW = new URLSearchParams(location.search).get('atraw') === '1';
const albedoFile = (hi) => {
  const f = state.files;
  // manifest uses camelCase keys, meta.json snake_case: accept both
  const pick = RAW ? (hi ? f.albedo : (f.albedo2k ?? f.albedo_2k)) : (hi ? (f.albedoDelit ?? f.albedo_delit) : (f.albedoDelit2k ?? f.albedo_delit_2k));
  return (typeof pick === 'string' ? pick : pick?.file)?.replace(/^.*\//, '') || (RAW ? (hi ? 'albedo.jpg' : 'albedo_2k.jpg') : (hi ? 'albedo_delit.jpg' : 'albedo_delit_2k.jpg'));
};

function loadTex(url, srgb) {
  return new Promise((res) => {
    new THREE.TextureLoader().load(url, (t) => {
      t.flipY = false;
      t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping;
      t.generateMipmaps = true;
      t.minFilter = THREE.LinearMipmapLinearFilter;
      t.magFilter = THREE.LinearFilter;
      t.anisotropy = 4;
      t.needsUpdate = true;
      res(t);
    }, undefined, () => res(null));
  });
}
const want = (key, file, srgb) => (state.tex[key] ? Promise.resolve(state.tex[key]) : (state.loading[key] ??= loadTex(state.base + file, srgb).then((t) => (state.tex[key] = t))));

function buildMeta(meta) {
  const per = TYPES.map(() => []);
  const NO_TEXT = new Set(Array.isArray(meta.exclude) ? meta.exclude : NO_TEXT_FALLBACK);
  for (const c of meta.cells || []) { if (NO_TEXT.has(c.id)) continue; const i = TYPES.indexOf(c.type); if (i >= 0 && per[i].length < WIDTH) per[i].push(c); }
  const data = new Float32Array(WIDTH * TYPES.length * 3 * 4);
  per.forEach((cells, t) => cells.forEach((c, k) => {
    const g = c.glass_rect;
    const put = (row, a, b, cc, d) => data.set([a, b, cc, d], ((t * 3 + row) * WIDTH + k) * 4);
    put(0, c.u0, c.v0, c.u1, c.v1);
    put(1, c.aspect, g ? g[0] : 0, g ? g[1] : 0, g ? g[2] : 0);
    put(2, g ? g[3] : 0, g ? 1 : 0, c.lit ? 1 : 0, 0);
  }));
  const tex = new THREE.DataTexture(data, WIDTH, TYPES.length * 3, THREE.RGBAFormat, THREE.FloatType);
  tex.minFilter = tex.magFilter = THREE.NearestFilter;
  tex.generateMipmaps = false;
  tex.needsUpdate = true;
  return { tex, counts: per.map((a) => a.length) };
}

// Shorter grouped credit lines from meta.attribution (used when the manifest has none for the atlas).
export function atlasCredits(meta) {
  const by = new Map();
  for (const a of meta?.attribution || []) {
    const lic = a.licence || 'CC BY';
    if (!by.has(lic)) by.set(lic, new Set());
    if (a.author) by.get(lic).add(String(a.author).replace(/\s+from\s+.+$/i, ''));
  }
  return [...by].map(([lic, who]) => `Ảnh cửa và mặt tiền (Wikimedia Commons, ${lic}): ${[...who].join(', ')}`);
}

function applyQuality() {
  const q = state.q;
  const hi = q !== 'low';
  want(hi ? 'a4k' : 'a2k', albedoFile(hi), true).then((t) => {
    if (!t || state.q !== q) return;
    U.uAT.value = t;
    for (const m of state.near) if (m.map !== t) { m.map = t; m.needsUpdate = true; }
  });
  if (hi) want('n', 'normal.jpg', false).then((t) => {
    if (!t || state.q === 'low') return;
    U.uATN.value = t; U.uATNOn.value = 1;
    for (const m of state.near) if (m.normalMap !== t) { m.normalMap = t; m.needsUpdate = true; }
  });
  else { U.uATNOn.value = 0; for (const m of state.near) if (m.normalMap) { m.normalMap = null; m.needsUpdate = true; } }
}

// Near-detail material M_facadeAtlas: atlas albedo + normal, plus the same glass reflection as the far facade.
const NEAR_GLASS = /* glsl */`
#if defined( USE_ENVMAP ) && defined( ENVMAP_TYPE_CUBE_UV )
{ float lumA = dot(diffuseColor.rgb, vec3(0.2126, 0.7152, 0.0722));
  float gmA = (1.0 - smoothstep(0.045, 0.2, lumA)) * smoothstep(-0.015, 0.02, diffuseColor.b - diffuseColor.r + 0.012);${INT_ON ? ' gmA = max(gmA, gIntW * 0.85);' : '' /* [interior] */}
  float nvG = saturate(dot(geometryNormal, geometryViewDir));
  float frG = 0.06 + 0.94 * pow(1.0 - nvG, 5.0);
  vec3 radG = getIBLRadiance(geometryViewDir, geometryNormal, 0.16);
  float ryG = inverseTransformDirection(reflect(-geometryViewDir, geometryNormal), viewMatrix).y;
  radG = mix(radG, radG * vec3(0.24, 0.23, 0.22) + 0.01, smoothstep(0.42, -0.1, ryG) * 0.85);
  reflectedLight.indirectSpecular += radG * (0.05 + 1.1 * frG) * gmA * 0.9; }
#endif
`;

// Call for every loaded scene that may hold M_facadeAtlas (near_detail.glb). Safe before or after the atlas has loaded.
export function useAtlasOnNear(root) {
  patchNearGlass(root);   // [glass2] flat vertex-colour M_glass of the same near roots
  let n = 0;
  root.traverse((o) => {
    if (!o.isMesh) return;
    for (const m of Array.isArray(o.material) ? o.material : [o.material]) {
      if (!m || m.name !== 'M_facadeAtlas' || state.near.has(m)) continue;
      state.near.add(m); n++;
      m.roughness = 0.82; m.metalness = 0;
      m.onBeforeCompile = (sh) => {
        // de-light only for raw photos (?atraw=1): the default albedo_delit* is already de-lit
        const delight = RAW ? '\n diffuseColor.rgb *= pow(clamp(0.3 / (dot(diffuseColor.rgb, vec3(0.2126, 0.7152, 0.0722)) + 0.06), 0.55, 1.9), 0.45);' : '';
        if (INT_ON) Object.assign(sh.uniforms, intU);   // [interior]
        sh.fragmentShader = sh.fragmentShader
          .replace('#include <common>', '#include <common>\n' + INT_DECL)
          .replace('#include <map_fragment>', '#include <map_fragment>' + delight + INT_NEAR)
          .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>' + (INT_ON ? '\n totalEmissiveRadiance += gIntEm;' : ''))
          .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n' + (GLASS2_ON ? G2_NEAR_REFL(INT_ON) : NEAR_GLASS));
        if (WINSOFT_ON || GLASS2_ON) {   // [winsoft] [glass2] world position + noise for the near window units
          sh.vertexShader = nearVertex(sh.vertexShader);
          sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\n' + NEAR_HEAD)
            .replace('#include <map_fragment>', '#include <map_fragment>' + WS_NEAR_MAP)
            .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>' + WS_NEAR_NRM);
        }
      };
      m.customProgramCacheKey = () => 'facadeAtlasNear-v4' + (RAW ? 'r' : 'd') + (INT_ON ? 'i1' : '') + (WINSOFT_ON ? 'w' : '') + (GLASS2_ON ? 'g' : '');
      if (state.tex.a2k || state.tex.a4k) { m.map = state.tex.a4k && state.q !== 'low' ? state.tex.a4k : state.tex.a2k; }
      m.needsUpdate = true;
    }
  });
  if (n) applyQuality();
  return n;
}

// baseUrl = web/assets/ ; manifest may list the atlas as files.facadeAtlas (path of meta.json). Resolves { meta, credits } or null.
export async function initFacadeAtlas(stage, baseUrl, manifest) {
  if (new URLSearchParams(location.search).get('atlas') === '0') return null;
  const listed = manifest?.files?.facadeAtlas;
  const metaName = (typeof listed === 'string' ? listed : listed?.file ?? listed?.path) || 'facade_atlas/meta.json';
  let meta = null;
  try { const r = await fetch(baseUrl + metaName, { cache: 'no-cache' }); if (r.ok) meta = await r.json(); } catch { /* no atlas: drawn windows stay */ }
  if (!meta?.cells?.length) return null;
  state.base = baseUrl + metaName.replace(/[^/]*$/, '');
  state.files = (typeof listed === 'object' && listed?.files) || meta.files || {};
  state.attribution = meta.attribution || [];
  const m = buildMeta(meta);
  setInteriorSwatches(meta);   // [interior]
  U.uATM.value = m.tex;
  U.uCntA.value.set(m.counts[0], m.counts[1], m.counts[2], m.counts[3]);
  U.uCntB.value.set(m.counts[4], m.counts[5]);
  state.ok = m.counts[0] > 0 && m.counts[1] > 0 && m.counts[2] > 0 && m.counts[3] > 0;
  if (!state.ok) return { meta, credits: atlasCredits(meta) };
  state.q = wantedQuality();
  const first = state.q !== 'low' ? 'a4k' : 'a2k';
  await want(first, albedoFile(first === 'a4k'), true);
  if (!state.tex[first]) { state.ok = false; return null; }
  U.uAT.value = state.tex[first];
  U.uATOn.value = 1; U.uATDelight.value = RAW ? 1 : 0;
  setInteriorQuality(state.q);   // [interior]
  stage.onQuality((q) => { state.q = q || 'low'; applyQuality(); setInteriorQuality(state.q); });
  return { meta, credits: atlasCredits(meta) };
}

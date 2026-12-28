// Asset loading: manifest.json, city/landmarks/pigeon glb (meshopt, draco, ktx2 aware), trees.json.
// Every file is optional; missing ones are reported in `missing` and main.js falls back to placeholders.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { parseTrees } from './trees.js';

const BASE = new URL('../assets/', import.meta.url).href;
const DEFAULTS = {
  city: 'city.glb', landmarks: 'landmarks.glb', pigeon: 'pigeon.glb', colliders: 'colliders.glb', trees: 'trees.json',
  treeModels: 'trees_models.glb', nearDetail: 'near_detail.glb', props: 'props.glb', roofProps: 'roofprops.json', bikes: 'bikes.glb',
};

async function fetchJson(name) {
  try {
    const r = await fetch(BASE + name, { cache: 'no-cache' });
    if (!r.ok) return null;
    return await r.json();
  } catch { return null; }
}

async function exists(name) {
  try {
    const r = await fetch(BASE + name, { method: 'HEAD', cache: 'no-cache' });
    return r.ok;
  } catch { return false; }
}

// manifest.files may be {city:"city.glb",...} or ["city.glb", ...] or [{name|file|path, role|type}]
function fileMap(manifest) {
  const map = {};
  const f = manifest?.files ?? manifest?.assets;
  const rolesByName = (n) => {
    const l = n.toLowerCase();
    if (l.includes('tree') && l.includes('model')) return 'treeModels';
    if (l.includes('near_detail')) return 'nearDetail';
    if (l.includes('roofprops')) return 'roofProps';
    if (l === 'props.glb') return 'props';
    if (l === 'bikes.glb') return 'bikes';
    return Object.keys(DEFAULTS).find((k) => l.includes(k.toLowerCase()));
  };
  if (f && !Array.isArray(f) && typeof f === 'object') {
    for (const [k, v] of Object.entries(f)) {
      const name = typeof v === 'string' ? v : v?.file ?? v?.path ?? v?.name;
      const role = DEFAULTS[k] ? k : rolesByName(k);
      if (name && role) map[role] = name;
    }
  } else if (Array.isArray(f)) {
    for (const v of f) {
      const name = typeof v === 'string' ? v : v?.file ?? v?.path ?? v?.name;
      if (!name) continue;
      const role = (typeof v === 'object' && (v.role || v.type) && DEFAULTS[v.role || v.type]) || rolesByName(name.split('/').pop());
      if (role) map[role] = name;
    }
  }
  return map;
}

export function attributionList(manifest) {
  const a = manifest?.attribution ?? manifest?.attributions ?? manifest?.credits;
  const out = [];
  const add = (x) => {
    if (!x) return;
    if (typeof x === 'string') { out.push(x); return; }
    if (Array.isArray(x)) { x.forEach(add); return; }
    if (typeof x === 'object') {
      const text = x.text ?? x.name ?? x.title ?? x.source;
      if (text) out.push(x.license && !String(text).includes(x.license) ? `${text} (${x.license})` : String(text));
      else Object.values(x).forEach(add);
    }
  };
  add(a);
  return out;
}

// One GLTFLoader with Draco + KTX2 + meshopt. dispose() frees the decoder workers (the streamer keeps its loader for the whole session).
export function createGltfLoader(renderer) {
  const draco = new DRACOLoader().setDecoderPath(new URL('../vendor/three/examples/jsm/libs/draco/gltf/', import.meta.url).href);
  const ktx2 = new KTX2Loader().setTranscoderPath(new URL('../vendor/three/examples/jsm/libs/basis/', import.meta.url).href).detectSupport(renderer);
  const loader = new GLTFLoader().setDRACOLoader(draco).setKTX2Loader(ktx2).setMeshoptDecoder(MeshoptDecoder);
  return { loader, dispose() { draco.dispose(); ktx2.dispose(); } };
}

export const fetchManifest = () => fetchJson('manifest.json');

// D18: region index for ?stream=1. ?regionUrl=<absolute url of a region.json> (debug, needs CORS) wins; else manifest.regions[?region= | defaultRegion | first];
// else the default path regions/ha-noi/region.json. Resolves { region, id, base } (base = folder url of region.json, files in it are relative to it) or null.
export async function loadRegion(manifest, params) {
  let url = params.get('regionUrl');
  if (!url) {
    const list = manifest?.regions || [];
    const id = params.get('region') || manifest?.defaultRegion || list[0]?.id || 'ha-noi';
    const ent = list.find((r) => r.id === id);
    url = new URL(ent?.file || `regions/${id}/region.json`, BASE).href;
  }
  try {
    const r = await fetch(url, { cache: 'no-cache' });
    if (!r.ok) return null;
    const region = await r.json();
    if (!Array.isArray(region?.tiles)) return null;
    return { region, id: region.id || 'region', base: url.replace(/[^/]*$/, '') };
  } catch { return null; }
}

// D18: the region's always-on features (water + embankment, landmarks) as gltf. Missing/failed ones resolve to null.
export async function loadRegionFeatures(regionInfo, renderer) {
  const { loader, dispose } = createGltfLoader(renderer);
  const f = regionInfo.region.features || {};
  const one = async (e) => {
    if (!e?.file) return null;
    try { return await loader.loadAsync(new URL(e.file, regionInfo.base).href); } catch (err) { console.warn('region feature failed:', e.file, err?.message || err); return null; }
  };
  try { const [water, landmarks] = await Promise.all([one(f.water), one(f.landmarks)]); return { water, landmarks }; } finally { dispose(); }
}

export async function loadAssets(renderer, onProgress = () => {}, { skip = [] } = {}) {
  const manifest = await fetchJson('manifest.json');
  // Listed files load as named; roles the manifest does not list fall back to the default name (probed with HEAD).
  const listed = fileMap(manifest);
  const named = { ...DEFAULTS, ...listed };
  const hasListed = Object.keys(listed).length > 0;
  const result = { manifest, city: null, landmarks: null, colliders: null, pigeon: null, trees: null, treeModels: null, nearDetail: null, props: null, roofProps: null, bikes: null, missing: [] };

  const { loader: gltf, dispose: disposeLoaders } = createGltfLoader(renderer);

  const jobs = ['city', 'landmarks', 'pigeon', 'colliders', 'trees', 'treeModels', 'nearDetail', 'props', 'roofProps', 'bikes'];
  const frac = Object.fromEntries(jobs.map((j) => [j, 0]));
  const report = () => onProgress(jobs.reduce((s, j) => s + frac[j], 0) / jobs.length);

  await Promise.all(jobs.map(async (role) => {
    const name = named[role];
    // a manifest with a files section is authoritative: unlisted roles are not probed (no 404 for the optional colliders.glb)
    if (skip.includes(role)) { frac[role] = 1; report(); return; } // streamed instead (?stream=1): not "missing"
    if (!name || (!listed[role] && (hasListed || !(await exists(name))))) { result.missing.push(role); frac[role] = 1; report(); return; }
    try {
      if (role === 'trees') {
        result.trees = parseTrees(await (await fetch(BASE + name, { cache: 'no-cache' })).json());
      } else if (role === 'roofProps') {
        result.roofProps = await fetchJson(name);
      } else {
        result[role] = await gltf.loadAsync(BASE + name, (e) => {
          if (e.lengthComputable) { frac[role] = e.loaded / e.total; report(); }
        });
      }
    } catch (err) {
      console.warn('asset failed:', name, err);
      result.missing.push(role);
    }
    frac[role] = 1; report();
  }));
  disposeLoaders();
  result.manifest = manifest;
  return result;
}

// Static scenery: freeze matrices, set shadow flags, sharpen textures.
// Material sanity: with an HDRI lighting the scene, shiny dielectrics read as plastic or mirrors.
// Non-metals get a roughness floor (glass lower); metalness only survives on real metal (gold, tin roofs).
export function tameMaterial(m, floor = 0.55) {
  if (!m || !m.isMeshStandardMaterial) return;
  const glass = /glass|water/i.test(m.name);
  const metal = /gold|metal|steel|tin/i.test(m.name);
  m.roughness = Math.max(m.roughness ?? 1, glass ? 0.2 : metal ? 0.35 : floor);
  if (!metal) m.metalness = Math.min(m.metalness ?? 0, 0.1);
}

export function prepareStatic(root, { castRegex = /^(Bldg_|ThapRua|CauTheHuc|DenNgocSon|ThapBut|Tree)/, castAll = false, maxAniso = 4 } = {}) {
  root.updateMatrixWorld(true);
  root.traverse((o) => {
    o.matrixAutoUpdate = false;
    if (!o.isMesh) return;
    if (/collider/i.test(o.name)) { o.visible = false; o.castShadow = o.receiveShadow = false; return; } // collision only
    let n = o, cast = castAll;
    while (n && !cast) { if (castRegex.test(n.name)) cast = true; n = n.parent; }
    o.castShadow = cast;
    o.receiveShadow = true;
    o.frustumCulled = true;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of mats) {
      if (!m) continue;
      tameMaterial(m);
      for (const k of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap']) {
        if (m[k]) m[k].anisotropy = maxAniso;
      }
    }
  });
  return root;
}

// Merge the city's per-cell meshes (Bldg_<ix>_<iz>[_k], Ground_<ix>_<iz>[_k]) into one mesh per
// (tile, material, class) so the GPU draws ~300 draws instead of ~2000. The original cell meshes stay in
// the scene but invisible: world.js still builds its BVH from them (names Bldg_* keep working for probes).
const GROUND_OFFSET = { M_grass: 2, M_pavement: 3, M_asphalt: 4 }; // overlay layers over Ground_Base: pull toward camera
export function mergeTiles(root, { cell = 100, tile = 300 } = {}) {
  const per = Math.max(1, Math.round(tile / cell));
  root.updateMatrixWorld(true);
  const rootInv = root.matrixWorld.clone().invert();
  const groups = new Map();
  root.traverse((o) => {
    if (!o.isMesh || o.isInstancedMesh || o.isSkinnedMesh || Array.isArray(o.material) || o.userData.renderOnly) return;
    const m = /^(Bldg|Ground)_(-?\d+)_(-?\d+)/.exec(o.name);
    if (!m || !o.geometry?.attributes?.position) return;
    const sig = Object.keys(o.geometry.attributes).sort().join(',') + (o.geometry.index ? 'i' : 'n');
    const tx = Math.floor(+m[2] / per), tz = Math.floor(+m[3] / per);
    const key = `${m[1]}|${tx}|${tz}|${o.material.uuid}|${sig}`;
    let g = groups.get(key);
    if (!g) groups.set(key, g = { cls: m[1], tx, tz, material: o.material, meshes: [] });
    g.meshes.push(o);
  });
  const tiles = [];
  const mats = new Map();
  for (const g of groups.values()) {
    const geos = g.meshes.map((o) => o.geometry.clone().applyMatrix4(o.matrixWorld).applyMatrix4(rootInv));
    const merged = geos.length === 1 ? geos[0] : mergeGeometries(geos, false);
    if (geos.length > 1) geos.forEach((x) => x.dispose());
    if (!merged) continue; // incompatible attributes: leave these cells visible
    let mat = g.material;
    if (g.cls === 'Ground' && GROUND_OFFSET[mat.name]) {
      mat = mats.get(mat.uuid);
      if (!mat) {
        mat = g.material.clone();
        mat.polygonOffset = true; mat.polygonOffsetFactor = -1; mat.polygonOffsetUnits = -GROUND_OFFSET[g.material.name];
        mats.set(g.material.uuid, mat);
      }
    }
    const mesh = new THREE.Mesh(merged, mat);
    mesh.name = `${g.cls}Tile_${g.tx}_${g.tz}_${g.material.name || 'm'}`;
    mesh.userData.renderOnly = true;
    mesh.matrixAutoUpdate = false;
    mesh.castShadow = g.cls === 'Bldg';
    mesh.receiveShadow = true;
    root.add(mesh);
    for (const o of g.meshes) {
      o.visible = false; o.castShadow = false; o.userData.collisionOnly = true;
      // collision needs positions + index only
      for (const k of ['normal', 'uv', 'color', '_ba', '_bl', '_el', '_ao', '_gi']) o.geometry.deleteAttribute(k);
    }
    tiles.push(mesh);
  }
  root.updateMatrixWorld(true);
  return tiles;
}

// Mesh (or a parent node) named *_NoCol: render-only detail, kept out of the collision BVH.
export function isNoCol(m) {
  for (let n = m; n; n = n.parent) if (n.name.includes('_NoCol')) return true;
  return false;
}

// D18: mergeTiles for ONE tile file, as a generator (stream.js runs it a few ms per frame). `root` = the tile's gltf scene (identity transform);
// `getMat(material, offset, sample)` returns the shared material (materials.js). `sink(cls, material, geometry, name)` (optional) receives each merged group instead of a mesh being added to root (then `draw` stays empty). Drawn tile meshes (`BldgTile_<key>_<mat>`, `GroundTile_...`) are added to root;
// cell meshes stay as invisible collision-only copies (position + index; `_NoCol` ones are dropped). Returns { draw, cols, other } when done:
//   draw = merged meshes, cols = meshes that must collide (cell copies + any other non-NoCol mesh), other = remaining drawn meshes (Detail_*, ...).
export function* mergeTileSteps(root, key, getMat, sink = null) {
  root.updateMatrixWorld(true);
  const rootInv = root.matrixWorld.clone().invert();
  const groups = new Map(), singles = [];
  root.traverse((o) => {
    if (!o.isMesh || !o.geometry?.attributes?.position) return;
    const m = /^(Bldg|Ground)_(-?\d+)_(-?\d+)/.exec(o.name);
    if (!m || o.isInstancedMesh || o.isSkinnedMesh || Array.isArray(o.material) || o.userData.renderOnly) { singles.push(o); return; }
    const sig = Object.keys(o.geometry.attributes).sort().join(',') + (o.geometry.index ? 'i' : 'n');
    const k = `${m[1]}|${o.material.uuid}|${sig}`;
    let g = groups.get(k);
    if (!g) groups.set(k, g = { cls: m[1], material: o.material, meshes: [] });
    g.meshes.push(o);
  });
  const draw = [], cols = [], drop = [];
  let n = 0;
  for (const g of groups.values()) {
    const geos = g.meshes.map((o) => o.geometry.clone().applyMatrix4(o.matrixWorld).applyMatrix4(rootInv));
    const merged = geos.length === 1 ? geos[0] : mergeGeometries(geos, false);
    if (geos.length > 1) geos.forEach((x) => x.dispose());
    if (!merged) { singles.push(...g.meshes); continue; } // incompatible attributes: leave these cells visible
    const mat = getMat(g.material, g.cls === 'Ground' && !!GROUND_OFFSET[g.material.name], { geometry: merged, castShadow: g.cls === 'Bldg' });
    if (sink) sink(g.cls, mat, merged, g.material.name || 'm'); // the batcher (batch.js) takes the geometry into a shared group mesh
    else {
      const mesh = new THREE.Mesh(merged, mat);
      mesh.name = `${g.cls}Tile_${key}_${g.material.name || 'm'}_${n++}`;
      mesh.userData.renderOnly = true;
      mesh.matrixAutoUpdate = false;
      mesh.castShadow = g.cls === 'Bldg';
      mesh.receiveShadow = true;
      root.add(mesh);
      draw.push(mesh);
    }
    for (const o of g.meshes) {
      if (isNoCol(o)) { drop.push(o); continue; } // only ever drawn: the merged copy replaces it
      o.visible = false; o.castShadow = false; o.userData.collisionOnly = true;
      o.material = getMat(o.material, false); // never drawn: no primer sample
      for (const k of ['normal', 'uv', 'color', '_ba', '_bl', '_el', '_ao', '_gi']) o.geometry.deleteAttribute(k);
      cols.push(o);
    }
    yield;
  }
  for (const o of drop) { o.geometry.dispose(); o.removeFromParent(); }
  const other = [];
  for (const o of singles) {
    if (!o.visible || o.userData.collisionOnly) continue;
    other.push(o);
    if (!isNoCol(o) && !o.isInstancedMesh && !/^(water|Tree|Lake)/i.test(o.name)) cols.push(o);
  }
  root.updateMatrixWorld(true);
  return { draw, cols, other };
}

// Free the GPU/CPU side of a loaded subtree: BVHs and geometries. Materials and textures are shared (materials.js) and stay.
export function disposeTree(root) {
  root.traverse((o) => {
    const g = o.geometry;
    if (!g) return;
    g.disposeBoundsTree?.();
    g.dispose();
    if (o.isInstancedMesh) o.dispose();
  });
}

// Pull the water out of a scene: returns { geometry (world-baked, every Water* mesh merged), y } or null. Water meshes are removed from the scene.
export function extractWater(city) {
  const found = [];
  city.traverse((o) => { if (o.isMesh && /^water/i.test(o.name)) found.push(o); });
  if (!found.length) return null;
  const pos = [], idx = [];
  const v = new THREE.Vector3();
  let sy = 0, n = 0, hasIdx = false;
  for (const f of found) {
    f.updateWorldMatrix(true, false);
    const src = f.geometry.attributes.position;
    const base = n;
    for (let i = 0; i < src.count; i++) {
      v.fromBufferAttribute(src, i).applyMatrix4(f.matrixWorld);
      pos.push(v.x, v.y, v.z); sy += v.y;
    }
    if (f.geometry.index) { hasIdx = true; for (const k of f.geometry.index.array) idx.push(base + k); }
    else for (let i = 0; i < src.count; i++) idx.push(base + i);
    n += src.count;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pos), 3));
  if (hasIdx || found.length > 1) g.setIndex(idx);
  const y = n ? sy / n : -0.6;
  for (const f of found) f.parent?.remove(f);
  return { geometry: g, y };
}

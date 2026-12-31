// Trees from trees.json. Real species library (trees_models.glb + assets/trees/lib.json, made by pipeline/treegen.py):
// LOD0 = full mesh (bark tubes + alpha leaf cards, wind in the shader) for the near field, LOD1 = 8-view impostor baked at load time.
// Per-tree culling and LOD choice run on the CPU every frame into one instanced buffer per variant (a few hundred trees, ~0.1 ms).
// Fallback when the library is missing: simple trunk + crown instances (buildTrees).
import * as THREE from 'three';
import { windU, leafMaterial, barkMaterial, impostorMaterial, impostorDepthMaterial } from './treemat.js';
import { installShadowMapDebug } from './shadowdbg.js';
import { CFG, wantedQuality } from './config.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { bakeImpostor } from './treeimp.js';
import { thinLeaves, thinBark } from './treemid.js';

// Accepts: [{x,z,h,r,v,s,yaw}] (s = species id, v = variant), [[x,z,h,r]], {trees:[...]}, optional y (ground height).
// Also tolerated: {e|east, n|north} instead of x/z (z = -north), {height}, {radius|crown}.
export function parseTrees(json) {
  let arr = json;
  if (arr && !Array.isArray(arr)) arr = arr.trees || arr.items || arr.data || [];
  const out = [];
  for (const t of arr || []) {
    let x, z, h, r, y = 0, v, s, yaw;
    if (Array.isArray(t)) { [x, z, h, r, y, v] = t; }
    else if (t && typeof t === 'object') {
      x = t.x ?? t.e ?? t.east;
      z = t.z ?? (t.n !== undefined ? -t.n : t.north !== undefined ? -t.north : undefined);
      h = t.h ?? t.height; r = t.r ?? t.radius ?? t.crown; y = t.y ?? 0; v = t.v ?? t.variant; s = t.s; yaw = t.yaw;
    }
    if (!Number.isFinite(x) || !Number.isFinite(z)) continue;
    h = Number.isFinite(h) && h > 0 ? h : 9;
    r = Number.isFinite(r) && r > 0 ? r : h * 0.32;
    out.push({ x, y: Number.isFinite(y) ? y : 0, z, h, r, v: Number.isFinite(v) ? v : 0, s: typeof s === 'string' ? s : null, yaw: Number.isFinite(yaw) ? yaw : null });
  }
  return out;
}

// ---------------------------------------------------------------- fallback (no library): two InstancedMeshes per 200 m chunk
const CHUNK = 200;
function chunkOf(trees) {
  const map = new Map();
  for (const t of trees) {
    const key = `${Math.floor(t.x / CHUNK)}_${Math.floor(t.z / CHUNK)}`;
    let a = map.get(key);
    if (!a) map.set(key, a = []);
    a.push(t);
  }
  return map;
}

export function buildTrees(list, { shadows = true } = {}) {
  const group = new THREE.Group();
  group.name = 'TreeInstances_json';
  if (!list.length) return group;
  const trunkGeo = new THREE.CylinderGeometry(0.14, 0.24, 1, 6);
  trunkGeo.translate(0, 0.5, 0);
  const crownGeo = new THREE.IcosahedronGeometry(1, 1);
  const trunkMat = new THREE.MeshStandardMaterial({ color: 0x5b4632, roughness: 1 });
  const crownMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.95, flatShading: true });
  const m = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(), p = new THREE.Vector3(), c = new THREE.Color();
  const up = new THREE.Vector3(0, 1, 0);
  for (const [key, trees] of chunkOf(list)) {
    const n = trees.length;
    const trunk = new THREE.InstancedMesh(trunkGeo, trunkMat, n);
    const crown = new THREE.InstancedMesh(crownGeo, crownMat, n);
    for (let i = 0; i < n; i++) {
      const t = trees[i];
      const rnd = ((Math.sin(i * 127.1 + t.x * 3.7 + t.z * 11.3) * 43758.5453) % 1 + 1) % 1;
      q.setFromAxisAngle(up, rnd * 6.283);
      const trunkH = Math.max(1, t.h - t.r * 0.8);
      m.compose(p.set(t.x, t.y, t.z), q, s.set(1, trunkH, 1));
      trunk.setMatrixAt(i, m);
      m.compose(p.set(t.x, t.y + t.h - t.r, t.z), q, s.set(t.r, t.r * (0.8 + rnd * 0.25), t.r));
      crown.setMatrixAt(i, m);
      c.setHSL(0.26 + (rnd - 0.5) * 0.06, 0.5 + rnd * 0.12, 0.13 + rnd * 0.06);
      crown.setColorAt(i, c);
    }
    for (const im of [trunk, crown]) {
      im.matrixAutoUpdate = false;
      im.instanceMatrix.needsUpdate = true;
      im.castShadow = shadows;
      im.receiveShadow = true;
      im.computeBoundingSphere();
    }
    crown.instanceColor.needsUpdate = true;
    trunk.name = `TreeTrunks_${key}`;
    crown.name = `TreeCrowns_${key}`;
    group.add(trunk, crown);
  }
  return group;
}

// D18 (?stream=1) without a species library: the fallback trees per tile (same addTrees/removeTrees API as buildTreesFromModels).
export function buildTreesFallbackStream() {
  const group = new THREE.Group();
  group.name = 'TreeInstances_json';
  const per = new Map();
  group.userData.whenReady = Promise.resolve();
  group.userData.removeTrees = (key) => {
    const g = per.get(key);
    if (!g) return 0;
    let n = 0;
    g.traverse((o) => { if (o.isInstancedMesh) { n = Math.max(n, o.count); o.geometry.dispose(); o.material.dispose(); o.dispose(); } });
    g.removeFromParent(); per.delete(key);
    return n;
  };
  group.userData.addTrees = (key, list) => {
    group.userData.removeTrees(key);
    const g = buildTrees(list);
    g.name = 'TreeInstances_' + key;
    group.add(g); per.set(key, g);
    return list.length;
  };
  group.userData.treeCount = (key) => { let n = 0; for (const [k, g] of per) if (key === undefined || k === key) g.traverse((o) => { if (o.isInstancedMesh && /^TreeTrunks/.test(o.name)) n += o.count; }); return n; };
  return group;
}

// ---------------------------------------------------------------- species library
const BASE0 = new URL('../assets/', import.meta.url).href;
// 2026-12-25: ?treelib=<dir relative to the page> loads lib.json, trees_models.glb and textures from a staging copy (test only)
const TREELIB = (() => { try { const v = new URLSearchParams(location.search).get('treelib'); return v ? new URL(v.endsWith('/') ? v : v + '/', location.href).href : null; } catch (e) { return null; } })();
const BASE = TREELIB || BASE0;
const urlParams = new URLSearchParams(location.search);
const LOD0_BASE = Number(urlParams.get('tlod0') || 52);   // LOD0 -> LOD1 switch distance for a 10 m tree (m)
const LOD_FAR = Number(urlParams.get('tfar') || 1300);    // trees beyond this are not drawn
const MID_TRIS = Number(urlParams.get('tmidtris') || 8000); // variants heavier than this get a mid LOD (tmidtris=1e9: off)
const MID_AT = Number(urlParams.get('tmid') || 0.5);        // LOD0 -> mid switch at this fraction of the LOD0 radius
const REFL_FAR = Number(urlParams.get('trefl') || 650);     // trees drawn (as impostors) in the lake reflection
const BAND = Number(urlParams.get('tband') || 2.5);   // half-width of the dithered cross-fade (m); wide bands stipple whole canopies

function rnd01(i, a, b) { return ((Math.sin(i * 91.7 + a * 3.1 + b * 7.9) * 43758.5453) % 1 + 1) % 1; }

function loadTex(url, { srgb, repeat, aniso = 4 }) {
  return new Promise((res, rej) => {
    new THREE.TextureLoader().load(url, (t) => {
      t.flipY = false; // glTF uv convention
      t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping;
      t.anisotropy = aniso; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter;
      res(t);
    }, undefined, rej);
  });
}

function instGeo(src, cap) {
  const g = new THREE.InstancedBufferGeometry();
  g.index = src.index;
  for (const k of Object.keys(src.attributes)) g.setAttribute(k, src.attributes[k]);
  return g;
}

// D18 (?stream=1): pass an empty list, then group.userData.addTrees(key, list) / removeTrees(key) per streamed tile (after userData.whenReady).
// Instance buffers per variant start small and double when a tile brings more trees; the impostors are baked once for the whole library.
// ?dap=<t>: leaf shadow pass discards where a 2-octave value noise (shadow-map texel space) is below t (default 0.36; 0 = off).
// 2026-12-29 review_1229 (street #4: tree shadows on the east embankment still solid black blobs): default 0.36 -> 0.44 (~1 texel in 3 open instead of 1 in 5);
// ?shfix=0 = 0.36 again (the same switch also restores stage.js shadow intensity / fill light), ?dap=<t> still wins.
const DAPPLE = (() => { try { const q = new URLSearchParams(location.search), v = parseFloat(q.get('dap')); return Number.isFinite(v) ? v : q.get('shfix') === '0' ? 0.36 : 0.44; } catch (e) { return 0.44; } })();
function dappleDepth(m) {
  const prev = m.onBeforeCompile, key = m.customProgramCacheKey ? m.customProgramCacheKey() : 'leafDepth';
  m.onBeforeCompile = (sh, r) => {
    prev?.call(m, sh, r);
    sh.fragmentShader = sh.fragmentShader
      .replace('void main() {', `float dpH( vec2 p ) { vec3 q = fract( vec3( p.xyx ) * 0.1031 ); q += dot( q, q.yzx + 33.33 ); return fract( ( q.x + q.y ) * q.z ); }
float dpN( vec2 p ) { vec2 i = floor( p ), f = fract( p ); f = f * f * ( 3.0 - 2.0 * f ); return mix( mix( dpH( i ), dpH( i + vec2( 1.0, 0.0 ) ), f.x ), mix( dpH( i + vec2( 0.0, 1.0 ) ), dpH( i + vec2( 1.0, 1.0 ) ), f.x ), f.y ); }
void main() {`)
      .replace('#include <alphatest_fragment>', '#include <alphatest_fragment>\n  if ( dpN( gl_FragCoord.xy * 0.11 ) * 0.6 + dpN( gl_FragCoord.xy * 0.37 + 7.0 ) * 0.4 < ' + DAPPLE.toFixed(3) + ' ) discard;');
  };
  m.customProgramCacheKey = () => key + 'Dap' + DAPPLE;
  m.needsUpdate = true;
}

export function buildTreesFromModels(list, gltf, { shadows = true, renderer = null, stream = false } = {}) {
  const group = new THREE.Group();
  group.name = 'TreeInstances_models';
  let hasLib = false;
  gltf.scene.traverse((o) => { if (/^[a-z]+_v\d+$/.test(o.name)) hasLib = true; });
  if (!hasLib) return null;
  const st = { ready: false, lod0: 0, lod1: 0, total: list.length, baked: false, variants: 0, error: null, grown: 0 };
  group.userData.stats = st;
  group.userData.whenReady = init(group, list, gltf, shadows, st, renderer, stream).catch((e) => { st.error = String(e?.message || e); console.error('trees: library failed', e); });
  return group;
}

async function init(group, list, gltf, shadows, st, renderer, stream) {
  const lib = await (await fetch(BASE + 'trees/lib.json', { cache: 'no-cache' })).json();
  if (TREELIB) gltf = await new GLTFLoader().loadAsync(TREELIB + 'trees_models.glb');
  const wq = wantedQuality();
  // 2026-12-25: 4096 leaf atlas (lib.atlasHi) at Cao/Tối đa: near leaves at 1-2 m were magnified 2-4x on the 2048 atlas. ?tatlas=lo = 2048 only.
  const hiAtlas = lib.atlasHi && (wq === 'high' || wq === 'max') && urlParams.get('tatlas') !== 'lo';
  const [atlas, ...barkTex] = await Promise.all([loadTex(BASE + (hiAtlas ? lib.atlasHi : lib.atlas), { srgb: true, aniso: hiAtlas ? 8 : 4 }),
    ...lib.species.flatMap((sp) => [loadTex(BASE + sp.bark, { srgb: true, repeat: true }), loadTex(BASE + sp.barkN, { srgb: false, repeat: true })])]);
  // 2026-12-24: leaf normal atlas only when Cao/Tối đa is wanted at start (Thấp: no extra download / texture memory)
  const atlasN = lib.atlasN && (wq === 'high' || wq === 'max') ? await loadTex(BASE + lib.atlasN, { srgb: false }).catch(() => null) : null;
  const leaf = leafMaterial(atlas, false, atlasN), leafMid = leafMaterial(atlas, true, atlasN);
  // 2026-12-28 review (ink-black tree shadows): the crown cards cover the shadow map completely. Cut stochastic ~10-40 cm holes into the LEAF
  // shadow pass (noise on the shadow-map texel); PCF then blurs them into dapples with soft edges. ?dap=0 = off (old), ?dap=<0..0.6> = hole share.
  if (DAPPLE > 0) for (const m of [leaf.depth, leafMid.depth]) dappleDepth(m);

  // flat variant table
  const vars = []; const spIndex = new Map();
  lib.species.forEach((sp, si) => {
    const bark = barkMaterial(barkTex[si * 2], barkTex[si * 2 + 1], sp.tint), barkMid = barkMaterial(barkTex[si * 2], barkTex[si * 2 + 1], sp.tint, true);
    spIndex.set(sp.id, { sp, first: vars.length, n: sp.variants.length });
    for (const v of sp.variants) {
      let root = null; gltf.scene.traverse((o) => { if (o.name === v.node) root = o; });
      if (!root) continue;
      const meshes = []; root.traverse((o) => { if (o.isMesh) meshes.push(o); });
      const lm0 = meshes.find((m) => m.material?.name === 'M_leaf');
      const bm0 = meshes.find((m) => m !== lm0);
      vars.push({ ...v, sp: sp.id, barkGeo: bm0.geometry, leafGeo: lm0 ? lm0.geometry : null, bark, barkMid, tintBark: sp.tint });
    }
  });
  if (!vars.length) throw new Error('no tree variants in glb');
  st.variants = vars.length;

  // species fallback by legacy v / unknown id
  const ids = lib.species.map((s) => s.id);
  const makeItems = (arr, tile) => {
    const out = [];
    arr.forEach((t, i0) => {
      const i = tile ? Math.floor(rnd01(0, t.x, t.z) * 1e6) : i0; // streamed tile: from the position (same look whatever the order in the tile file); v1: the index in trees.json
      let ent = t.s && spIndex.get(t.s);
      if (!ent) ent = spIndex.get(ids[(Math.abs(Math.round(t.v)) + i) % ids.length]);
      const vi = ent.first + (((Math.abs(Math.round(t.v)) || 0) + (t.s ? 0 : i)) % ent.n);
      const V = vars[vi];
      const r1 = rnd01(i, t.x, t.z), r2 = rnd01(i + 7, t.z, t.x);
      const k = t.h / V.H;
      out.push({
        x: t.x, y: t.y, z: t.z, k, vi, yaw: t.yaw ?? r1 * 6.2831853, tint: 0.88 + r2 * 0.24, seed: r1, tile,
        rad: Math.max(V.R, V.H * 0.5) * k * 1.05, cy: V.H * 0.5 * k, mid: V.tris > MID_TRIS, r0: (LOD0_BASE + 0.35 * t.h * (V.H > 14 ? 1.6 : 1)) * (0.9 + 0.2 * Math.min(2, k)),
      });
    });
    return out;
  };
  let items = makeItems(list, '');
  const cap = vars.map(() => 0);   // instances each variant has room for (buffers)
  const cnt = vars.map(() => 0);   // trees of each variant in `items`
  for (const it of items) cnt[it.vi]++;
  vars.forEach((V, vi) => { cap[vi] = stream ? Math.max(8, cnt[vi]) : cnt[vi]; });

  // ---- LOD0 meshes (bark + leaves) and LOD1 impostor meshes per variant
  const mk = (a) => new THREE.InstancedBufferAttribute(new Float32Array(a * 4), 4).setUsage(THREE.DynamicDrawUsage);
  const guard = () => {};
  for (const [vi, V] of vars.entries()) {
    V.a0 = mk(cap[vi]); V.b0 = mk(cap[vi]); V.a1 = mk(cap[vi]); V.b1 = mk(cap[vi]);
    V.aR = mk(cap[vi]); V.bR = mk(cap[vi]); // reflection pass: every tree in range as an impostor
    V.m0 = []; V.mM = [];
    for (const [geo, mt] of [[V.barkGeo, V.bark], [V.leafGeo, leaf]]) {
      if (!geo) continue;
      const g = instGeo(geo); g.setAttribute('iA', V.a0); g.setAttribute('iB', V.b0); g.instanceCount = 0;
      const me = new THREE.Mesh(g, mt.mat);
      me.customDepthMaterial = mt.depth; me.castShadow = shadows; me.receiveShadow = true; me.frustumCulled = false; me.visible = false;
      me.name = V.node + (mt === leaf ? '_leaf' : '_bark'); guard(me);
      V.m0.push(me); group.add(me);
    }
    V.cnt0 = 0; V.cnt1 = 0; V.cntM = 0; V.cntR = 0;
    if (V.tris > MID_TRIS && V.leafGeo && cap[vi]) { // mid LOD: thinned bigger leaf cards + bark without twigs
      V.aM = mk(cap[vi]); V.bM = mk(cap[vi]);
      for (const [geo, mt] of [[thinBark(V.barkGeo, V.trunkH), V.barkMid], [thinLeaves(V.leafGeo), leafMid]]) {
        const g = instGeo(geo); g.setAttribute('iA', V.aM); g.setAttribute('iB', V.bM); g.instanceCount = 0;
        const me = new THREE.Mesh(g, mt.mat);
        me.customDepthMaterial = mt.depth; me.castShadow = shadows; me.receiveShadow = true; me.frustumCulled = false; me.visible = false;
        me.name = V.node + (mt === leafMid ? '_leafMid' : '_barkMid'); guard(me);
        V.mM.push(me); group.add(me);
      }
    }
  }

  // ---- impostors are baked on the first frame (needs the renderer)
  const bakeAll = (renderer) => {
    for (const V of vars) {
      const parts = [{ geometry: V.barkGeo, map: V.bark.mat.map, tint: V.tintBark, leaf: false }];
      if (V.leafGeo) parts.push({ geometry: V.leafGeo, map: atlas, tint: [1, 1, 1], leaf: true });
      const b = bakeImpostor(renderer, parts);
      const q = new THREE.PlaneGeometry(1, 1);
      const g = new THREE.InstancedBufferGeometry(); g.index = q.index;
      for (const k of Object.keys(q.attributes)) g.setAttribute(k, q.attributes[k]);
      g.setAttribute('iA', V.a1); g.setAttribute('iB', V.b1); g.instanceCount = 0;
      const me = new THREE.Mesh(g, impostorMaterial(b.alb, b.nor, b.quad, 8));
      me.customDepthMaterial = impostorDepthMaterial(b.alb, b.quad, 8); // D22: only used while castShadow is on (max)
      me.frustumCulled = false; me.visible = false; me.receiveShadow = true; me.name = V.node + '_imp'; guard(me);
      V.m1 = me; V.rts = b.rts; group.add(me);
      const gR = new THREE.InstancedBufferGeometry(); gR.index = q.index;
      for (const k of Object.keys(q.attributes)) gR.setAttribute(k, q.attributes[k]);
      gR.setAttribute('iA', V.aR); gR.setAttribute('iB', V.bR); gR.instanceCount = 0;
      V.mR = new THREE.Mesh(gR, me.material); V.mR.frustumCulled = false; V.mR.visible = false; V.mR.receiveShadow = true; V.mR.name = V.node + '_impRefl'; group.add(V.mR);
    }
    st.baked = true;
  };

  // ---- per-frame update (main perspective camera only)
  const fr = new THREE.Matrix4(), planes = [], fru = new THREE.Frustum();
  let tStart = performance.now();
  let aoSaved = null; // [geometry, instanceCount] stashed while the GTAO override pass renders (restored by scene.onAfterRender)
  const ctl = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshBasicMaterial({ visible: true, colorWrite: false, depthWrite: false }));
  ctl.geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(9), 3));
  ctl.frustumCulled = false; ctl.renderOrder = -1e6; ctl.name = 'TreeController';
  ctl.onBeforeRender = (renderer, scene, camera) => {
    if (!camera.isPerspectiveCamera || camera.position.y < -0.5) return; // mirror camera of the lake pass sits below the water
    if (scene.overrideMaterial) {
      // GTAO draws the scene with an override material that cannot read instance attributes: draw no trees in that pass,
      // then put the counts back when that render ends. Leaving them at 0 made the NEXT frame's shadow map (drawn before this
      // controller runs) see no trees -> trees cast no shadow whenever AO was on (Cao/Tối đa).
      if (!aoSaved) {
        aoSaved = [];
        for (const V of vars) for (const me of [...V.m0, ...V.mM, ...(V.m1 ? [V.m1] : [])]) { aoSaved.push([me.geometry, me.geometry.instanceCount]); me.geometry.instanceCount = 0; }
      }
      if (!scene.__treeAOHook) {
        const prev = scene.onAfterRender;
        scene.onAfterRender = function (r, s, c) { if (aoSaved) { for (const [g, n] of aoSaved) g.instanceCount = n; aoSaved = null; } return prev.call(this, r, s, c); };
        scene.__treeAOHook = true;
      }
      return;
    }
    if (st.warming) return;
    const now = performance.now();
    windU.uTime.value = (now - tStart) / 1000;
    if (!st.baked) bakeAll(renderer);
    fr.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    fru.setFromProjectionMatrix(fr);
    const P = fru.planes, cp = camera.position;
    for (const V of vars) { V.cnt0 = 0; V.cnt1 = 0; V.cntM = 0; }
    let n0 = 0, n1 = 0, nM = 0;
    // D22: per-quality multipliers (1 for low/high): LOD0/mid reach, draw distance, impostors casting shadows
    const tq = CFG.active?.trees, lodMul = tq?.lod0 ?? 1, farMul = LOD_FAR * (tq?.far ?? 1), impShadow = !!tq?.impostorShadow;
    windU.uTrans.value = tq?.translucency ?? 0;
    for (const V of vars) if (V.m1) V.m1.castShadow = impShadow && shadows;
    const put = (A, B, n, it, y) => {
      const o = n * 4;
      A[o] = it.x; A[o + 1] = it.y; A[o + 2] = it.z; A[o + 3] = it.k;
      B[o] = it.yaw; B[o + 1] = y; B[o + 2] = it.tint; B[o + 3] = it.seed;
    };
    for (const it of items) {
      it.dm = 1e9; // distance to the main camera, read by the lake reflection (1e9 = not drawn this frame)
      const dx = it.x - cp.x, dy = it.y + it.cy - cp.y, dz = it.z - cp.z;
      const d = Math.hypot(dx, dy, dz);
      if (d > farMul) continue;
      if (d > it.rad + 14) { // keep near trees even when off-screen (shadows); cull the rest
        let out = false;
        for (let p = 0; p < 6; p++) {
          const pl = P[p];
          if (pl.normal.x * (it.x) + pl.normal.y * (it.y + it.cy) + pl.normal.z * it.z + pl.constant < -it.rad) { out = true; break; }
        }
        if (out) continue;
      }
      it.dm = d;
      const V = vars[it.vi];
      // one fade rule: t = 0 LOD0 .. 1 mid (or impostor if the variant has no mid) .. 2 impostor; neighbours dither-complement each other
      const hasMid = it.mid && V.mM.length > 0;
      const r0 = it.r0 * lodMul, rm = r0 * MID_AT, ramp = (v, lo, hi) => (v <= lo ? 0 : v >= hi ? 1 : (v - lo) / (hi - lo));
      const tB = ramp(d, r0 - BAND, r0 + BAND); // last step: -> impostor
      const tA = hasMid ? ramp(d, rm - BAND, rm + BAND) : tB;
      const t = hasMid ? tA + tB : tA;
      if (t < 1) { put(V.a0.array, V.b0.array, V.cnt0++, it, 1 - t); n0++; }
      if (hasMid && t > 0 && t < 2) { put(V.aM.array, V.bM.array, V.cntM++, it, t); nM++; }
      if (V.m1 && (hasMid ? t > 1 : t > 0)) { put(V.a1.array, V.b1.array, V.cnt1++, it, hasMid ? 2 - t : 1 - t); n1++; }
    }
    st.lod0 = n0; st.lod1 = n1; st.lodMid = nM;
    const flush = (a, b, cnt) => {
      a.clearUpdateRanges(); b.clearUpdateRanges();
      if (cnt) { a.addUpdateRange(0, cnt * 4); b.addUpdateRange(0, cnt * 4); a.needsUpdate = true; b.needsUpdate = true; }
    };
    for (const V of vars) {
      for (const me of V.m0) { me.visible = V.cnt0 > 0; me.geometry.instanceCount = V.cnt0; }
      flush(V.a0, V.b0, V.cnt0);
      for (const me of V.mM) { me.visible = V.cntM > 0; me.geometry.instanceCount = V.cntM; }
      if (V.aM) flush(V.aM, V.bM, V.cntM);
      if (V.m1) { V.m1.visible = V.cnt1 > 0; V.m1.geometry.instanceCount = V.cnt1; flush(V.a1, V.b1, V.cnt1); }
    }
  };

  // Warm-up (main.js, before the menu): every tree mesh drawn once so geometry, textures and programs are on the GPU before play.
  group.userData.warm = (on) => {
    st.warming = on;
    for (const [vi, V] of vars.entries()) {
      for (const me of [...V.m0, ...V.mM, V.m1, V.mR]) if (me) { me.visible = on && cap[vi] > 0; me.geometry.instanceCount = on ? 1 : 0; }
    }
  };

  // Lake reflection pass (Water.onBeforeRender): all LOD meshes off, every tree within REFL_FAR as an impostor from a separate buffer.
  const saved = [];
  group.userData.reflection = {
    before(camera) {
      if (!st.baked) return;
      const cp = camera.position;
      for (const V of vars) V.cntR = 0;
      // D22 (max): trees near the main camera keep their real LOD0/mid meshes in the mirror; the impostor list then skips them
      const wt = CFG.active?.water, keep = !!(wt?.trees), keepR = CFG.active?.trees?.lod0 ?? 1;
      for (const it of items) {
        const V = vars[it.vi];
        if (!V.mR || Math.hypot(it.x - cp.x, it.z - cp.z) > REFL_FAR) continue;
        if (keep && it.dm < it.r0 * keepR) continue;
        const o = V.cntR++ * 4, A = V.aR.array, B = V.bR.array;
        A[o] = it.x; A[o + 1] = it.y; A[o + 2] = it.z; A[o + 3] = it.k;
        B[o] = it.yaw; B[o + 1] = 0; B[o + 2] = it.tint; B[o + 3] = it.seed;
      }
      saved.length = 0;
      for (const V of vars) {
        for (const me of keep ? [V.m1] : [...V.m0, ...V.mM, V.m1]) if (me) { saved.push(me, me.visible); me.visible = false; }
        if (!V.mR) continue;
        V.mR.visible = V.cntR > 0; V.mR.geometry.instanceCount = V.cntR;
        V.aR.clearUpdateRanges(); V.bR.clearUpdateRanges();
        if (V.cntR) { V.aR.addUpdateRange(0, V.cntR * 4); V.bR.addUpdateRange(0, V.cntR * 4); V.aR.needsUpdate = true; V.bR.needsUpdate = true; }
      }
    },
    after() {
      for (let i = 0; i < saved.length; i += 2) saved[i].visible = saved[i + 1];
      for (const V of vars) if (V.mR) V.mR.visible = false;
      saved.length = 0;
    },
  };
  group.add(ctl);

  // ---- D18: trees per streamed tile. Buffers per variant double when a tile brings more trees; the geometry is disposed first so the old
  //      instance buffers (and the VAOs holding them) are freed on the GPU — the shared vertex data re-uploads on the next draw.
  const regrow = (vi) => {
    const V = vars[vi];
    let nc = Math.max(8, cap[vi]);
    while (nc < cnt[vi]) nc *= 2;
    if (nc === cap[vi]) return;
    cap[vi] = nc; st.grown++;
    const set = (me, a, b) => { if (me) { me.geometry.dispose(); me.geometry.setAttribute('iA', a); me.geometry.setAttribute('iB', b); } };
    V.a0 = mk(nc); V.b0 = mk(nc); V.a1 = mk(nc); V.b1 = mk(nc); V.aR = mk(nc); V.bR = mk(nc);
    for (const me of V.m0) set(me, V.a0, V.b0);
    set(V.m1, V.a1, V.b1); set(V.mR, V.aR, V.bR);
    if (V.aM) { V.aM = mk(nc); V.bM = mk(nc); for (const me of V.mM) set(me, V.aM, V.bM); }
  };
  const byTile = new Map(); // tile key -> its items
  group.userData.addTrees = (key, arr) => {
    group.userData.removeTrees(key);
    const its = makeItems(arr, key);
    byTile.set(key, its);
    for (const it of its) { items.push(it); cnt[it.vi]++; }
    for (let vi = 0; vi < vars.length; vi++) if (cnt[vi] > cap[vi]) regrow(vi);
    st.total = items.length;
    return its.length;
  };
  group.userData.removeTrees = (key) => {
    const its = byTile.get(key);
    if (!its) return 0;
    const dead = new Set(its);
    items = items.filter((it) => !dead.has(it));
    for (const it of its) cnt[it.vi]--;
    byTile.delete(key);
    st.total = items.length;
    return its.length;
  };
  group.userData.debugItems = () => items; // tools/flick.js: per-tree state (dm = distance this frame)
  group.userData.treeCount = (key) => (key === undefined ? items.length : (byTile.get(key)?.length || 0));
  if (renderer) bakeAll(renderer);
  if (SHDBG) installShadowDebug(vars, renderer, group);
  installShadowMapDebug(renderer); // ?shadowmapdbg=1
  st.ready = true;
}

// ?treeshadowdbg=1: counts tree draws in the shadow pass (window.__treeShadowDbg); ?treeshadowdbg=off: trees cast no shadow (A/B).
const SHDBG = urlParams.get('treeshadowdbg');
function installShadowDebug(vars, renderer, group) {
  const d = { passes: 0, draws: 0, inst: 0, zero: 0, hidden: 0, byMat: {}, last: null };
  window.__treeShadowDbg = d;
  for (const V of vars) {
    for (const me of [...V.m0, ...V.mM]) {
      if (SHDBG === 'off') { me.castShadow = false; continue; }
      me.onBeforeShadow = (r, o, cam, sc, g, mat) => {
        d.draws++; d.inst += g.instanceCount; if (!g.instanceCount) d.zero++;
        const k = (mat.customProgramCacheKey?.() || mat.type) + (mat.isMeshDepthMaterial ? '' : '!');
        d.byMat[k] = (d.byMat[k] || 0) + 1;
      };
    }
  }
  if (!renderer) return;
  const sm = renderer.shadowMap, orig = sm.render.bind(sm);
  sm.render = (lights, scene, camera) => {
    if (sm.enabled && (sm.autoUpdate || sm.needsUpdate)) {
      d.passes++;
      let vis = 0, n = 0;
      for (const V of vars) for (const me of V.m0) { n += me.geometry.instanceCount; if (me.visible) vis++; }
      d.last = { lights: lights.length, cast: lights.filter((l) => l.castShadow).length, treeInst: n, visMeshes: vis, cam: camera.type, ext: lights[0]?.shadow?.camera?.right };
    }
    return orig(lights, scene, camera);
  };
}

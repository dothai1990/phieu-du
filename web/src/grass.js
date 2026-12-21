// Real 3D grass: GPU-instanced tufts (several blades each) on grass surfaces only, in distance layers.
// Layers (near lawn / mid / far / islet reeds) are chunked on a world grid so frustum culling works; chunks
// are built lazily around the camera (time-sliced), points come from the grass triangles themselves (no raycasts):
// a point is dropped when a road/pavement/plinth triangle covers it. No collision (blades are not in the BVH).
// Wind, distance fade, colour variation and the lawn macro pattern live in the vertex shader (shared with groundmat.js).
import * as THREE from 'three';
import { NOISE_GLSL, GROUND } from './groundmat.js';
import { CFG } from './config.js';

const CELL = 16; // spatial index cell (m)

// ---- layer table. href = height the tuft geometry is authored at; per-instance height scales it.
// fade = [in start, in end, out start, out end] in metres from the camera.
const LAYERS = [
  { name: 'near', cs: 8, spacing: 0.13, nb: 8, href: 0.12, spread: 0.07, width: 0.0085, h: [0.06, 0.16], fade: [-1, 0, 8, 12.5], range: 13, wind: 0.045, seed: 1,
    pal: [[0.11, 0.23, 0.04], [0.23, 0.34, 0.05], [0.38, 0.31, 0.10]] },
  { name: 'mid', cs: 16, spacing: 0.32, nb: 6, href: 0.22, spread: 0.12, width: 0.014, h: [0.1, 0.25], fade: [3.5, 7, 21, 31], range: 32, wind: 0.08, seed: 2,
    pal: [[0.11, 0.22, 0.04], [0.22, 0.32, 0.05], [0.37, 0.30, 0.10]] },
  { name: 'far', cs: 32, spacing: 0.8, nb: 5, href: 0.35, spread: 0.2, width: 0.026, h: [0.16, 0.38], fade: [16, 25, 48, 66], range: 68, wind: 0.12, seed: 3,
    pal: [[0.10, 0.21, 0.04], [0.21, 0.31, 0.05], [0.36, 0.29, 0.09]] },
  { name: 'reed', cs: 16, spacing: 0.3, nb: 8, href: 0.8, spread: 0.12, width: 0.03, h: [0.45, 1.0], fade: [-1, 0, 36, 55], range: 56, wind: 0.2, seed: 4, islet: true,
    pal: [[0.17, 0.28, 0.045], [0.34, 0.38, 0.08], [0.46, 0.36, 0.13]] },
];

const VERT_DECL = /* glsl */`
attribute vec3 iPos; attribute vec4 iP; attribute vec3 aN; attribute vec2 aQ;
uniform float uTime; uniform vec4 uFade; uniform float uWind; uniform vec3 uSunDir;
uniform vec3 uC0, uC1, uC2; uniform sampler2D uWet; uniform vec4 uWetBox;
varying vec3 vCol; varying float vT; varying vec3 vWV;
${NOISE_GLSL}
`;

const VERT_BEGIN = /* glsl */`
vec3 gT; vec3 objectNormal;
{
  float h = iP.x, yaw = iP.y, seed = iP.z, zone = iP.w;
  float d = distance(iPos, cameraPosition);
  float k = smoothstep(uFade.x, uFade.y, d) * (1.0 - smoothstep(uFade.z, uFade.w, d));
  vec2 mac = grassMacro(iPos.xz);
  k *= 1.0 - 0.9 * smoothstep(0.3, 0.85, mac.y);        // bare patches carry fewer blades
  float sc = clamp((k - seed * 0.5) * 2.0, 0.0, 1.0);   // thin out with seed, so the fade dissolves
  float cy = cos(yaw), sy = sin(yaw);
  vec3 lp = position * (h * sc);
  vec3 w = vec3(cy * lp.x + sy * lp.z, lp.y, -sy * lp.x + cy * lp.z);
  float ph = uTime * 1.35 + iPos.x * 0.37 + iPos.z * 0.29;
  float sway = sin(ph) * 0.55 + sin(ph * 2.7 + seed * 6.2831) * 0.22 + 0.2;
  float bend = aQ.x * aQ.x * uWind * h * sc * sway;
  w.x += bend * 0.82; w.z += bend * 0.57;
  gT = iPos + w;
  vec3 nr = vec3(cy * aN.x + sy * aN.z, 0.0, -sy * aN.x + cy * aN.z);
  float face = sign(dot(nr.xz, uSunDir.xz) + 1e-4);
  objectNormal = normalize(vec3(0.0, 1.0, 0.0) * 0.72 + nr * face * 0.28);
  float r1 = fract(seed * 7.31), r2 = fract(seed * 13.7);
  vec3 c = mix(uC0, uC1, r1);
  c = mix(c, uC2, clamp(step(0.93, r2) * 0.9 + mac.x * 0.75 * (0.4 + r1), 0.0, 1.0));
  float wd = texture2D(uWet, (iPos.xz - uWetBox.xy) * uWetBox.zw).r * 16.0;
  c *= mix(1.0, 0.68, 1.0 - smoothstep(0.2, 5.5, wd));
  c *= mix(0.28, 1.0, pow(aQ.x, 0.75)) * (0.88 + 0.24 * aQ.y);
  vCol = c; vT = aQ.x; vWV = gT - cameraPosition;
}
`;

const FRAG_DECL = 'varying vec3 vCol; varying float vT; varying vec3 vWV; uniform vec3 uSunDir; uniform float uSpecK; uniform float uGlow;\n';

export class GrassSystem {
  constructor(stage) {
    this.stage = stage;
    this.root = new THREE.Group();
    this.root.name = 'GrassInstances';
    this.root.matrixAutoUpdate = false;
    this.layers = LAYERS.map((L) => this._makeLayer(L));
    this.stores = new Map(); // surface stores: '__static' (v1 / landmarks / features) + one per streamed tile (D18); { key, tris, cover, box }
    this.jobs = [];           // streamed tiles waiting for their surfaces to be indexed (time-sliced in update)
    this.spacingMul = 1; this.rangeMul = 1;
    this.time = { value: 0 };
    this.enabled = true;
    this.stats = { instances: 0, chunks: 0 };
    this._lastCam = new THREE.Vector3(1e9, 0, 0);
    stage.scene.add(this.root);
    stage.grassRoot = this.root; // lets the AO normal pass skip it (it cannot draw instanced blades)
    this.setQuality('low');
  }

  // ---------------------------------------------------------------- surfaces
  // grassMeshes: [{ mesh, islet: bool }]; coverMeshes: meshes whose upward faces can hide grass (roads, plinths).
  // v1 / main.js: everything in one go (the static store).
  // allCover (stream mode): keep every low up-facing cover triangle, not only those near the static grass (the embankment hides grass of the TILES).
  setSurfaces(grassMeshes, coverMeshes, allCover = false) {
    this.stores.clear(); this.jobs.length = 0;
    this.stores.set('__static', this._buildStore('__static', grassMeshes, coverMeshes, null, allCover));
    this._clearChunks();
  }

  // D18: a streamed tile's surfaces, indexed later (update(), a few ms per frame). `rect` = the tile's [x0, z0, x1, z1].
  queueTile(key, grassMeshes, coverMeshes, rect) {
    this.removeTile(key);
    this.jobs.push({ key, grassMeshes, coverMeshes, rect });
  }

  // Detach: forget the tile's triangles and drop the blade chunks that touched its area (they rebuild from what is left).
  removeTile(key) {
    this.jobs = this.jobs.filter((j) => j.key !== key);
    const st = this.stores.get(key);
    if (!st) return;
    this.stores.delete(key);
    if (st.box) this._dropChunksIn(st.box);
  }

  _runJobs(budgetMs) {
    const t0 = performance.now();
    while (this.jobs.length) {
      const j = this.jobs.shift();
      const st = this._buildStore(j.key, j.grassMeshes, j.coverMeshes, j.rect);
      this.stores.set(j.key, st);
      if (st.box) this._dropChunksIn(st.box);
      if (performance.now() - t0 > budgetMs) break;
    }
  }

  // blade chunks overlapping box [x0, z0, x1, z1] are dropped (rebuilt on demand)
  _dropChunksIn(box) {
    for (const L of this.layers) {
      for (const [key, c] of L.chunks) {
        const [i, j] = key.split(',').map(Number);
        if ((i + 1) * L.cs < box[0] || i * L.cs > box[2] || (j + 1) * L.cs < box[1] || j * L.cs > box[3]) continue;
        this._drop(c); L.chunks.delete(key);
      }
    }
    this._lastCam.set(1e9, 0, 0);
  }

  // rect = a streamed tile's [x0, z0, x1, z1] (null = the static store). Cover triangles are kept near the store's own grass (one cell of tolerance for
  // tiles) and, for tiles, within 12 m of the tile border (a plinth/road over a neighbour tile's lawn edge).
  _buildStore(key, grassMeshes, coverMeshes, rect, allCover = false) {
    const T = [], G = [], segs = [];
    const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
    const ab = new THREE.Vector3(), ac = new THREE.Vector3();
    for (const { mesh, islet } of grassMeshes) {
      mesh.updateWorldMatrix(true, false);
      const pos = mesh.geometry.attributes.position, idx = mesh.geometry.index;
      const n = idx ? idx.count : pos.count;
      const edges = new Map();
      const gid = islet ? segs.length : -1;
      const key = (p) => `${Math.round(p.x * 50)},${Math.round(p.z * 50)}`;
      for (let t = 0; t < n; t += 3) {
        const g = (k) => (idx ? idx.getX(t + k) : t + k);
        a.fromBufferAttribute(pos, g(0)).applyMatrix4(mesh.matrixWorld);
        b.fromBufferAttribute(pos, g(1)).applyMatrix4(mesh.matrixWorld);
        c.fromBufferAttribute(pos, g(2)).applyMatrix4(mesh.matrixWorld);
        ab.subVectors(b, a); ac.subVectors(c, a);
        const ny = ab.z * ac.x - ab.x * ac.z; // (ab x ac).y
        const area = Math.abs(ny) / 2;
        if (area < 1e-5) continue;
        const nl = ab.cross(ac).length();
        if (Math.abs(ny) / nl < 0.6) continue; // walls
        if (ny < 0) { T.push(a.x, a.y, a.z, c.x, c.y, c.z, b.x, b.y, b.z); } else { T.push(a.x, a.y, a.z, b.x, b.y, b.z, c.x, c.y, c.z); }
        G.push(gid);
        if (islet) {
          for (const [p, q] of [[a, b], [b, c], [c, a]]) {
            const k1 = key(p), k2 = key(q), ek = k1 < k2 ? k1 + '|' + k2 : k2 + '|' + k1;
            const e = edges.get(ek);
            if (e) e.n++; else edges.set(ek, { n: 1, ax: p.x, az: p.z, bx: q.x, bz: q.z });
          }
        }
      }
      if (islet) {
        const s = [];
        for (const e of edges.values()) if (e.n === 1) s.push(e.ax, e.az, e.bx, e.bz);
        segs.push(Float32Array.from(s));
      }
    }
    const tris = { v: Float32Array.from(T), g: Int16Array.from(G), segs, grid: new Map() };
    this._index(tris);
    // cover triangles: only those near some grass triangle (cells that hold grass)
    const tol = rect ? 1 : 0, M = 12;
    const near = (cx, cz) => {
      if (allCover) return true;
      const ci = Math.floor(cx / CELL), cj = Math.floor(cz / CELL);
      for (let i = ci - tol; i <= ci + tol; i++) for (let j = cj - tol; j <= cj + tol; j++) if (tris.grid.has(this._cellKey(i, j))) return true;
      return !!rect && cx > rect[0] - M && cx < rect[2] + M && cz > rect[1] - M && cz < rect[3] + M && (cx < rect[0] + M || cx > rect[2] - M || cz < rect[1] + M || cz > rect[3] - M);
    };
    const C = [];
    if (tris.v.length || rect) for (const mesh of coverMeshes) {
      mesh.updateWorldMatrix(true, false);
      const pos = mesh.geometry.attributes.position, idx = mesh.geometry.index;
      const n = idx ? idx.count : pos.count;
      for (let t = 0; t < n; t += 3) {
        const g = (k) => (idx ? idx.getX(t + k) : t + k);
        a.fromBufferAttribute(pos, g(0)).applyMatrix4(mesh.matrixWorld);
        b.fromBufferAttribute(pos, g(1)).applyMatrix4(mesh.matrixWorld);
        c.fromBufferAttribute(pos, g(2)).applyMatrix4(mesh.matrixWorld);
        if (Math.min(a.y, b.y, c.y) > 2.2) continue;
        ab.subVectors(b, a); ac.subVectors(c, a);
        const ny = ab.z * ac.x - ab.x * ac.z;
        const nl = ab.cross(ac).length();
        if (Math.abs(ny) / (nl || 1) < 0.5 || Math.abs(ny) < 1e-4) continue;
        const cx = (a.x + b.x + c.x) / 3, cz = (a.z + b.z + c.z) / 3;
        if (!near(cx, cz)) continue;
        C.push(a.x, a.y, a.z, b.x, b.y, b.z, c.x, c.y, c.z);
      }
    }
    const cover = { v: Float32Array.from(C), grid: new Map() };
    this._index(cover);
    // xz box of everything the store holds (+ margin): chunks and lookups outside it never look inside
    let x0 = 1e9, z0 = 1e9, x1 = -1e9, z1 = -1e9;
    for (const arr of [tris.v, cover.v]) for (let o = 0; o < arr.length; o += 3) { x0 = Math.min(x0, arr[o]); x1 = Math.max(x1, arr[o]); z0 = Math.min(z0, arr[o + 2]); z1 = Math.max(z1, arr[o + 2]); }
    const box = x0 > x1 ? null : [x0 - 1, z0 - 1, x1 + 1, z1 + 1];
    return { key, tris, cover, box };
  }

  _cellKey(i, j) { return i * 65536 + j; }

  _index(S) {
    const v = S.v;
    for (let t = 0; t < v.length / 9; t++) {
      const o = t * 9;
      const x0 = Math.min(v[o], v[o + 3], v[o + 6]), x1 = Math.max(v[o], v[o + 3], v[o + 6]);
      const z0 = Math.min(v[o + 2], v[o + 5], v[o + 8]), z1 = Math.max(v[o + 2], v[o + 5], v[o + 8]);
      for (let i = Math.floor(x0 / CELL); i <= Math.floor(x1 / CELL); i++) for (let j = Math.floor(z0 / CELL); j <= Math.floor(z1 / CELL); j++) {
        const k = this._cellKey(i, j);
        let l = S.grid.get(k);
        if (!l) S.grid.set(k, l = []);
        l.push(t);
      }
    }
  }

  // ---------------------------------------------------------------- layers
  _makeLayer(L) {
    const rnd = mulberry(L.seed * 977);
    const pos = [], q = [], nrm = [], ind = [];
    for (let i = 0; i < L.nb; i++) {
      const ang = rnd() * 6.2832, r = L.spread * Math.sqrt(rnd());
      const bx = Math.cos(ang) * r, bz = Math.sin(ang) * r;
      const da = ang + (rnd() - 0.5) * 1.6; // lean mostly outward
      const dx = Math.cos(da), dz = Math.sin(da);
      const len = L.href * (0.65 + 0.55 * rnd());
      const lean = 0.12 + rnd() * 0.6;
      const hw0 = L.width * (0.8 + 0.5 * rnd());
      const px = -dz, pz = dx;
      const seed = rnd();
      const base = pos.length / 3;
      const pt = (t, hw) => {
        const off = len * lean * Math.pow(t, 1.7);
        const x = bx + dx * off, z = bz + dz * off, y = len * t * (1 - 0.3 * lean * t);
        return [[x + px * hw, y, z + pz * hw], [x - px * hw, y, z - pz * hw]];
      };
      for (const [t, hw] of [[0, hw0], [0.5, hw0 * 0.8]]) {
        for (const p of pt(t, hw)) { pos.push(...p); q.push(t, seed); nrm.push(dx, 0, dz); }
      }
      const tip = pt(1, 0)[0];
      pos.push(...tip); q.push(1, seed); nrm.push(dx, 0, dz);
      ind.push(base, base + 1, base + 2, base + 1, base + 3, base + 2, base + 2, base + 3, base + 4);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    geo.setAttribute('aQ', new THREE.Float32BufferAttribute(q, 2));
    geo.setAttribute('aN', new THREE.Float32BufferAttribute(nrm, 3));
    geo.setIndex(ind);
    const mat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.9, metalness: 0, side: THREE.DoubleSide });
    const U = {
      uTime: null, uFade: { value: new THREE.Vector4(...L.fade) }, uWind: { value: L.wind }, uSunDir: { value: this.stage.sunDir },
      uC0: { value: new THREE.Color(...L.pal[0]) }, uC1: { value: new THREE.Color(...L.pal[1]) }, uC2: { value: new THREE.Color(...L.pal[2]) },
      uSpecK: { value: 0.12 }, uGlow: { value: L.islet ? 0.5 : 0.35 },
    };
    // one-sided lighting: both faces take the same (up-leaning) normal, so the backside is not dark
    const nfb = THREE.ShaderChunk.normal_fragment_begin.replace('gl_FrontFacing ? 1.0 : - 1.0', '1.0');
    mat.onBeforeCompile = (sh) => {
      Object.assign(sh.uniforms, U, { uTime: this.time, uWet: GROUND.uniforms.uWet, uWetBox: GROUND.uniforms.uWetBox });
      sh.vertexShader = sh.vertexShader
        .replace('#include <common>', '#include <common>\n' + VERT_DECL)
        .replace('#include <beginnormal_vertex>', VERT_BEGIN)
        .replace('#include <begin_vertex>', 'vec3 transformed = gT;');
      sh.fragmentShader = sh.fragmentShader
        .replace('#include <common>', '#include <common>\n' + FRAG_DECL)
        .replace('#include <color_fragment>', 'diffuseColor.rgb = vCol;')
        .replace('#include <normal_fragment_begin>', nfb)
        .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
          totalEmissiveRadiance += vCol * vT * uGlow * pow(max(dot(normalize(vWV), uSunDir), 0.0), 3.0);`)
        .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n reflectedLight.directSpecular *= uSpecK; reflectedLight.indirectSpecular *= uSpecK;');
    };
    mat.customProgramCacheKey = () => 'grass-blade-v1';
    return { ...L, U, geo, mat, baseFade: L.fade.slice(), chunks: new Map(), queue: [], baseSpacing: L.spacing, baseRange: L.range };
  }

  setQuality(q) {
    const gx = CFG.quality[q]?.grass; // D22: max = density x2 (spacing / sqrt2: density goes with 1/spacing^2), range x1.5; chunking unchanged
    this.spacingMul = q === 'low' ? 1.5 : gx ? 1 / Math.sqrt(gx.density) : 1;
    this.rangeMul = q === 'low' ? 0.8 : gx ? gx.range : 1;
    for (const L of this.layers) {
      L.spacing = L.baseSpacing * this.spacingMul;
      L.range = L.baseRange * this.rangeMul;
      const f = L.baseFade, r = this.rangeMul; // blades vanish before their chunk is dropped
      L.U.uFade.value.set(f[0], f[1], f[2] * r, f[3] * r);
    }
    this._clearChunks();
  }

  _clearChunks() {
    for (const L of this.layers) {
      for (const c of L.chunks.values()) this._drop(c);
      L.chunks.clear(); L.queue.length = 0;
    }
    this._lastCam.set(1e9, 0, 0);
  }

  _drop(c) {
    if (c.mesh) { this.root.remove(c.mesh); c.mesh.geometry.dispose(); }
  }

  // ---------------------------------------------------------------- chunk build
  _covered(x, y, z) {
    for (const st of this.stores.values()) {
      const bb = st.box;
      if (!bb || x < bb[0] || x > bb[2] || z < bb[1] || z > bb[3]) continue;
      const S = st.cover;
      const l = S.grid.get(this._cellKey(Math.floor(x / CELL), Math.floor(z / CELL)));
      if (!l) continue;
      const v = S.v;
      for (let k = 0; k < l.length; k++) {
        const o = l[k] * 9;
        const ax = v[o], az = v[o + 2], bx = v[o + 3], bz = v[o + 5], cx = v[o + 6], cz = v[o + 8];
        const d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz);
        const u = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / d, w = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / d;
        if (u < 0 || w < 0 || u + w > 1) continue;
        const ty = u * v[o + 1] + w * v[o + 4] + (1 - u - w) * v[o + 7];
        if (ty > y - 0.015 && ty < y + 1.3) return true;
      }
    }
    return false;
  }

  _build(L, li, ci, cj) {
    const cs = L.cs, sp = L.spacing;
    const x0 = ci * cs, z0 = cj * cs;
    const data = [], iP = [];
    const cap = 14000;
    for (const store of this.stores.values()) {
      const bb = store.box;
      if (!bb || bb[2] < x0 - 1 || bb[0] > x0 + cs + 1 || bb[3] < z0 - 1 || bb[1] > z0 + cs + 1) continue;
      const S = store.tris;
      if (!S.v.length) continue;
      const cand = new Set();
      for (let i = Math.floor((x0 - 1) / CELL); i <= Math.floor((x0 + cs + 1) / CELL); i++) for (let j = Math.floor((z0 - 1) / CELL); j <= Math.floor((z0 + cs + 1) / CELL); j++) {
        const l = S.grid.get(this._cellKey(i, j));
        if (l) for (const t of l) cand.add(t);
      }
      const v = S.v;
      for (const t of cand) {
        const gid = S.g[t];
        if (L.islet && gid < 0) continue;
        const o = t * 9;
        const ax = v[o], az = v[o + 2], bx = v[o + 3], bz = v[o + 5], cx = v[o + 6], cz = v[o + 8];
        const bx0 = Math.max(x0, Math.min(ax, bx, cx)), bx1 = Math.min(x0 + cs, Math.max(ax, bx, cx));
        const bz0 = Math.max(z0, Math.min(az, bz, cz)), bz1 = Math.min(z0 + cs, Math.max(az, bz, cz));
        if (bx0 > bx1 || bz0 > bz1) continue;
        const den = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz);
        for (let ix = Math.ceil(bx0 / sp - 0.5); ix <= Math.floor(bx1 / sp - 0.5); ix++) for (let iz = Math.ceil(bz0 / sp - 0.5); iz <= Math.floor(bz1 / sp - 0.5); iz++) {
          const r0 = hash2(ix, iz, L.seed * 11 + 1), r1 = hash2(ix, iz, L.seed * 11 + 2);
          const px = (ix + 0.5 + (r0 - 0.5) * 0.9) * sp, pz = (iz + 0.5 + (r1 - 0.5) * 0.9) * sp;
          const u = ((bz - cz) * (px - cx) + (cx - bx) * (pz - cz)) / den, w = ((cz - az) * (px - cx) + (ax - cx) * (pz - cz)) / den;
          if (u < 0 || w < 0 || u + w > 1) continue;
          const py = u * v[o + 1] + w * v[o + 4] + (1 - u - w) * v[o + 7];
          const r2 = hash2(ix, iz, L.seed * 11 + 3), r3 = hash2(ix, iz, L.seed * 11 + 4);
          let zone = 1, hk = 1;
          if (L.islet) {
            const e = edgeDist(S.segs[gid], px, pz);
            const edgeF = smooth(3.6, 0.25, e);
            const clump = hash2(Math.floor(px / 1.7), Math.floor(pz / 1.7), 77) > 0.62 ? 0.55 : 0;
            const dens = Math.max(edgeF, clump);
            if (r3 > dens) continue;
            zone = edgeF; hk = 0.5 + 0.5 * Math.max(edgeF, clump * 0.6);
          }
          if (this._covered(px, py, pz)) continue;
          if (data.length >= cap * 3) break;
          data.push(px, py - 0.01, pz);
          iP.push((L.h[0] + (L.h[1] - L.h[0]) * r2 * hk) / L.href, r3 * 6.2832 + r0 * 3, r2, zone);
        }
      }
    }
    const n = data.length / 3;
    if (!n) return { mesh: null, n: 0 };
    const g = new THREE.InstancedBufferGeometry();
    g.index = L.geo.index;
    for (const k of ['position', 'aQ', 'aN']) g.setAttribute(k, L.geo.attributes[k]);
    g.setAttribute('iPos', new THREE.InstancedBufferAttribute(Float32Array.from(data), 3));
    g.setAttribute('iP', new THREE.InstancedBufferAttribute(Float32Array.from(iP), 4));
    g.instanceCount = n;
    const pad = 0.5 * sp + L.h[1] + 0.3;
    g.boundingSphere = new THREE.Sphere(new THREE.Vector3(x0 + cs / 2, 0, z0 + cs / 2), Math.SQRT1_2 * cs + pad + 8);
    // y spread is small on the lawns; a generous radius keeps the culling safe on slopes
    const mesh = new THREE.Mesh(g, L.mat);
    mesh.frustumCulled = true;
    mesh.receiveShadow = true; mesh.castShadow = false;
    mesh.matrixAutoUpdate = false;
    mesh.name = `Grass_${L.name}_${ci}_${cj}`;
    this.root.add(mesh);
    return { mesh, n };
  }

  // ---------------------------------------------------------------- per frame
  update(camera, dt, budgetMs = 3) {
    this.time.value += dt;
    if (!this.enabled) return;
    if (this.jobs.length) this._runJobs(budgetMs);
    if (!this.stores.size) return;
    const cp = camera.position;
    const moved = cp.distanceToSquared(this._lastCam) > 1.0;
    if (moved) {
      this._lastCam.copy(cp);
      this.layers.forEach((L, li) => {
        // looking down from height: ground distance matters, so use xz range plus height
        const r = L.range + L.cs;
        L.queue.length = 0;
        const i0 = Math.floor((cp.x - r) / L.cs), i1 = Math.floor((cp.x + r) / L.cs), j0 = Math.floor((cp.z - r) / L.cs), j1 = Math.floor((cp.z + r) / L.cs);
        for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) {
          const dx = Math.max(i * L.cs - cp.x, 0, cp.x - (i + 1) * L.cs), dz = Math.max(j * L.cs - cp.z, 0, cp.z - (j + 1) * L.cs);
          const d = Math.hypot(dx, dz, cp.y);
          const key = i + ',' + j;
          let c = L.chunks.get(key);
          if (d < L.range + 4 && !c) L.queue.push({ key, i, j, d });
          if (c && c.mesh) c.mesh.visible = d < L.range + 2;
        }
        L.queue.sort((a, b) => a.d - b.d);
        // drop far chunks
        for (const [key, c] of L.chunks) {
          const [i, j] = key.split(',').map(Number);
          const cx = (i + 0.5) * L.cs, cz = (j + 0.5) * L.cs;
          if (Math.hypot(cx - cp.x, cz - cp.z) > L.range * 1.6 + L.cs) { this._drop(c); L.chunks.delete(key); }
        }
      });
    }
    const t0 = performance.now();
    let built = false;
    for (let li = 0; li < this.layers.length; li++) {
      const L = this.layers[li];
      while (L.queue.length) {
        const q = L.queue.shift();
        if (L.chunks.has(q.key)) continue;
        const c = this._build(L, li, q.i, q.j);
        L.chunks.set(q.key, c); built = true;
        if (performance.now() - t0 > budgetMs) break;
      }
      if (performance.now() - t0 > budgetMs) break;
    }
    if (built || moved) this._count();
  }

  _count() {
    let n = 0, c = 0;
    for (const L of this.layers) for (const k of L.chunks.values()) if (k.mesh) { n += k.n; c++; }
    this.stats.instances = n; this.stats.chunks = c;
  }

  // Build everything around the camera now (after spawn).
  prime(camera) { this.update(camera, 0, 1e9); }

  pending() { return this.layers.reduce((s, L) => s + L.queue.length, 0); }
}

// ---------------------------------------------------------------- helpers
function mulberry(a) { return () => { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function hash2(ix, iz, s) { let h = (Math.imul(ix, 374761393) + Math.imul(iz, 668265263) + Math.imul(s, 1103515245)) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); h ^= h >>> 16; return (h >>> 0) / 4294967296; }
function smooth(e0, e1, x) { const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0))); return t * t * (3 - 2 * t); }
function edgeDist(segs, x, z) {
  let best = 1e9;
  for (let i = 0; i < segs.length; i += 4) {
    const ax = segs[i], az = segs[i + 1], dx = segs[i + 2] - ax, dz = segs[i + 3] - az;
    const l2 = dx * dx + dz * dz || 1e-9;
    const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / l2));
    const ex = ax + dx * t - x, ez = az + dz * t - z;
    const d = ex * ex + ez * ez;
    if (d < best) best = d;
  }
  return Math.sqrt(best);
}

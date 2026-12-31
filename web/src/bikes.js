// Parked motorbikes (SPEC D28 update 2026-12-24): static, on their stand, no riders. bikes.glb has Bike_<t> (detailed, ~1.4-2k tris) and BikeLod_<t>
// (~110 tris) per type; each streamed tile brings bikes.json {bikes:[{t,x,y,z,ry,c,p?}]} (scene metres; ry = yaw, p = pitch (front up) for a bike
// standing across the kerb apron edge, c = body colour as sRGB hex). Per tile and type: one set of InstancedMeshes; every instance is in one bucket:
// detailed (< nearD), LOD (< far) or hidden (beyond far), with hysteresis. Body parts (material "bike_paint") take the bike colour from
// instanceColor; the other parts keep their vertex colours. No collision (not in `scenery`), hidden in the lake mirror (main.js).
import * as THREE from 'three';
import { tameMaterial } from './assets.js';
import { DRAWS2, InstanceGroups, mergeInstParts, instMaterial } from './batch.js';

const NEAR_D = { low: 22, high: 45, max: 60 };     // detailed model within this distance (m)
const FAR = { low: 70, high: 150, max: 180 };      // nothing beyond
const HYST = 5;
const SHADOW = { low: 0, high: 30, max: 45 };      // detailed bikes nearer than this cast shadows (low: none)
const MOVE2 = 3 * 3;                               // re-bucket after the camera moved this far (squared m)

// ?draws2: paint + rest of one bike model -> one part; aPm.w = 1 on the painted vertices, the others ignore instanceColor
const KEEP_COLOR = `#ifdef USE_INSTANCING_COLOR\nif ( aPm.w < 0.5 ) vColor.rgb = color.rgb;\n#endif`;
function mergeBikes(parts) {
  let material = null;
  for (const e of parts.values()) for (const b of ['near', 'far']) {
    const ps = e[b];
    if (!ps) continue;
    material ||= instMaterial(ps[0].material, 'bike', { color: KEEP_COLOR });
    const geometry = mergeInstParts(ps, (p) => (p.paint ? 1 : 0));
    for (const p of ps) p.geometry.dispose();
    e[b] = [{ geometry, material, paint: true }];
  }
}

const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _qp = new THREE.Quaternion(), _p = new THREE.Vector3(), _one = new THREE.Vector3(1, 1, 1);
const _y = new THREE.Vector3(0, 1, 0), _z = new THREE.Vector3(0, 0, 1), _c = new THREE.Color();

export class Bikes {
  constructor(gltf) {
    this.root = new THREE.Group();
    this.root.name = 'Bikes';
    this.q = 'high';
    this.nearD = NEAR_D.high; this.far = FAR.high; this.shadow = SHADOW.high;
    this._gen = 0; this._cam = null; this._warm = false;
    this.tiles = new Map();     // key -> { chunks, count }
    this.count = 0;
    // type -> { near: parts, far: parts|null }; parts = [{ geometry, material, paint }] (shared by every tile, never disposed with a tile)
    const parts = new Map();
    gltf.scene.updateMatrixWorld(true);
    gltf.scene.traverse((n) => {
      const mm = /^(Bike|BikeLod)_(.+)$/.exec(n.name);
      if (!mm) return;
      const t = mm[2], lod = mm[1] === 'BikeLod';
      let e = parts.get(t);
      if (!e) parts.set(t, e = { near: null, far: null });
      if (e[lod ? 'far' : 'near']) return;
      const inv = n.matrixWorld.clone().invert(), ps = [];
      n.traverse((o) => {
        if (!o.isMesh || !o.geometry?.attributes?.position) return;
        tameMaterial(o.material);
        ps.push({ geometry: o.geometry.clone().applyMatrix4(inv.clone().multiply(o.matrixWorld)), material: o.material, paint: /paint/i.test(o.material.name || '') || lod });
      });
      if (ps.length) e[lod ? 'far' : 'near'] = ps;
    });
    for (const [t, e] of [...parts]) { if (!e.near) { e.near = e.far; e.far = null; } if (!e.near) parts.delete(t); }
    if (DRAWS2) mergeBikes(parts);
    this.parts = parts;
    // bikes: only the detailed models cast shadows
    this.groups = DRAWS2 ? new InstanceGroups(this.root, new Map([...parts].map(([t, e]) => [t, { near: e.near[0], far: e.far?.[0] || null }])), { farShadow: false, pad: 1.5 }) : null;
  }

  // bikes.json of one streamed tile. Returns the instance count (all buckets).
  addTile(key, json) {
    this.removeTile(key);
    const groups = new Map();
    for (const it of json?.bikes ?? []) {
      if (!this.parts.has(it.t)) continue;
      let g = groups.get(it.t);
      if (!g) groups.set(it.t, g = []);
      g.push(it);
    }
    const chunks = [];
    let total = 0;
    for (const [t, items] of groups) { chunks.push(this._chunk(t, items)); total += items.length; }
    this.tiles.set(key, { chunks, count: total });
    this.count += total;
    if (this.groups) this.groups.addTile(key, chunks);
    if (this._cam) for (const c of chunks) this._rebucket(c, key);
    this.groups?.flush();
    return total;
  }

  removeTile(key) {
    const t = this.tiles.get(key);
    if (!t) return;
    this.groups?.removeTile(key);
    for (const c of t.chunks) for (const im of c.meshes) { im.removeFromParent(); im.dispose(); }
    this.count -= t.count;
    this.tiles.delete(key);
  }

  _chunk(t, items) {
    const e = this.parts.get(t), n = items.length;
    const mats = new Float32Array(n * 16), cols = new Float32Array(n * 3), pos = new Float32Array(n * 3);
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity, z0 = Infinity, z1 = -Infinity;
    items.forEach((it, i) => {
      _q.setFromAxisAngle(_y, it.ry || 0);
      if (it.p) _q.multiply(_qp.setFromAxisAngle(_z, it.p));
      _m.compose(_p.set(it.x, it.y || 0, it.z), _q, _one).toArray(mats, i * 16);
      _c.setHex(parseInt(it.c || 'b0b0b0', 16), THREE.SRGBColorSpace).toArray(cols, i * 3);
      pos[i * 3] = it.x; pos[i * 3 + 1] = it.y || 0; pos[i * 3 + 2] = it.z;
      x0 = Math.min(x0, it.x); x1 = Math.max(x1, it.x); y0 = Math.min(y0, it.y || 0); y1 = Math.max(y1, it.y || 0); z0 = Math.min(z0, it.z); z1 = Math.max(z1, it.z);
    });
    const cen = new THREE.Vector3((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
    let rad = 0;
    for (let i = 0; i < n; i++) rad = Math.max(rad, Math.hypot(pos[i * 3] - cen.x, pos[i * 3 + 1] - cen.y, pos[i * 3 + 2] - cen.z));
    const sphere = new THREE.Sphere(cen, rad + 1.5);
    const st = new Uint8Array(n).fill(9);
    if (this.groups) return { t, n, mats, cols, pos, cx: cen.x, cz: cen.z, r: rad, st, lod: !!e.far, on: true, sh: false, init: false, gen: -1, nNear: 0, nFar: 0, meshes: [] };
    const mk = (ps) => {
      const attr = new THREE.InstancedBufferAttribute(new Float32Array(n * 16), 16).setUsage(THREE.DynamicDrawUsage);
      const cattr = new THREE.InstancedBufferAttribute(new Float32Array(n * 3), 3).setUsage(THREE.DynamicDrawUsage);
      const ims = ps.map((part) => {
        const im = new THREE.InstancedMesh(part.geometry, part.material, 1);
        im.instanceMatrix = attr;
        if (part.paint) im.instanceColor = cattr;
        im.count = 0; im.visible = false;
        im.matrixAutoUpdate = false; im.receiveShadow = true; im.castShadow = false;
        im.boundingSphere = sphere;
        this.root.add(im);
        return im;
      });
      return { attr, cattr, ims };
    };
    const nb = mk(e.near), fb = e.far ? mk(e.far) : null;
    return { n, mats, cols, pos, cx: cen.x, cz: cen.z, r: rad, st, init: false, gen: -1, nNear: 0, nFar: 0, nb, fb, meshes: fb ? [...nb.ims, ...fb.ims] : nb.ims };
  }

  // bucket per instance: 0 detailed, 1 LOD, 2 hidden (9 = not classified yet); hysteresis HYST on both thresholds
  _rebucket(c, key) {
    c.gen = this._gen;
    const { x, y, z } = this._cam;
    if (this.groups) { // shadow flag of the tile's chunk, as _vis() sets it for the separate meshes
      const sh = this.shadow > 0 && Math.hypot(c.cx - x, c.cz - z) - c.r < this.shadow;
      if (sh !== c.sh) { c.sh = sh; this.groups.touch(key); }
    }
    if (c.init && c.nNear === 0 && c.nFar === 0 && Math.hypot(c.cx - x, c.cz - z) - c.r > this.far + HYST) return;   // all hidden and still far
    const nd = this.nearD, fd = this.far;
    let changed = !c.init;
    for (let i = 0; i < c.n; i++) {
      const dx = c.pos[i * 3] - x, dy = c.pos[i * 3 + 1] - y, dz = c.pos[i * 3 + 2] - z, d = Math.sqrt(dx * dx + dy * dy + dz * dz), s = c.st[i];
      let b;
      if (s === 9) b = d < nd ? 0 : d < fd ? 1 : 2;
      else if (s === 0) b = d > nd + HYST ? (d < fd ? 1 : 2) : 0;
      else if (s === 1) b = d < nd - HYST ? 0 : d > fd + HYST ? 2 : 1;
      else b = d < fd - HYST ? (d < nd ? 0 : 1) : 2;
      if (!(c.fb || c.lod) && b === 1) b = 0;            // no LOD model: detailed up to `far`
      if (b !== s) { c.st[i] = b; changed = true; }
    }
    c.init = true;
    if (!changed) return;
    if (this.groups) {
      c.nNear = 0; c.nFar = 0;
      for (let i = 0; i < c.n; i++) { if (c.st[i] === 0) c.nNear++; else if (c.st[i] === 1) c.nFar++; }
      this.groups.touch(key);
      return;
    }
    const A = c.nb.attr.array, AC = c.nb.cattr.array, B = c.fb?.attr.array, BC = c.fb?.cattr.array, M = c.mats, C = c.cols;
    let ia = 0, ib = 0;
    for (let i = 0; i < c.n; i++) {
      const s = c.st[i];
      if (s === 0) { A.set(M.subarray(i * 16, i * 16 + 16), ia * 16); AC.set(C.subarray(i * 3, i * 3 + 3), ia * 3); ia++; }
      else if (s === 1) { B.set(M.subarray(i * 16, i * 16 + 16), ib * 16); BC.set(C.subarray(i * 3, i * 3 + 3), ib * 3); ib++; }
    }
    c.nNear = ia; c.nFar = ib;
    for (const im of c.nb.ims) im.count = ia;
    c.nb.attr.needsUpdate = true; c.nb.cattr.needsUpdate = true;
    if (c.fb) { for (const im of c.fb.ims) im.count = ib; c.fb.attr.needsUpdate = true; c.fb.cattr.needsUpdate = true; }
    this._vis(c);
  }

  _vis(c) {
    const w = this._warm;
    for (const im of c.nb.ims) { im.visible = w || c.nNear > 0; im.castShadow = this.shadow > 0 && c.nNear > 0 && Math.hypot(c.cx - this._cam.x, c.cz - this._cam.z) - c.r < this.shadow; }
    if (c.fb) for (const im of c.fb.ims) im.visible = w || c.nFar > 0;
  }

  setQuality(q) {
    this.q = q;
    this.nearD = NEAR_D[q] ?? NEAR_D.high; this.far = FAR[q] ?? FAR.high; this.shadow = SHADOW[q] ?? SHADOW.high;
    this._gen++;
  }

  update(camera) {
    const p = camera.position, cam = this._cam;
    if (!cam || (cam.x - p.x) ** 2 + (cam.y - p.y) ** 2 + (cam.z - p.z) ** 2 > MOVE2) { this._cam = { x: p.x, y: p.y, z: p.z }; this._gen++; }
    for (const [key, t] of this.tiles) for (const c of t.chunks) if (c.gen !== this._gen) this._rebucket(c, key);
    this.groups?.flush();
  }

  // shader warm-up: draw every mesh once (counts stay; a mesh with count 0 still compiles its program). It runs before the first update()
  // (no camera yet) and no bike may be in view at the spawn: show and un-cull everything, or bike_paint compiles when first seen (a hitch).
  warm(on) {
    this._warm = on;
    if (this.groups) { this.groups.warm(on); return; }
    for (const t of this.tiles.values()) for (const c of t.chunks) { for (const im of c.meshes) im.frustumCulled = !on; this._vis(c); }
  }

  stats() {
    let near = 0, far = 0;
    for (const t of this.tiles.values()) for (const c of t.chunks) { near += c.nNear; far += c.nFar; }
    return { total: this.count, near, far, hidden: this.count - near - far, nearD: this.nearD, far: this.far };
  }
}

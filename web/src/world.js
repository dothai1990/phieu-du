// Collision world: BVH per static mesh, sphere push-out, rays (ground, camera arm).
import * as THREE from 'three';
import { CFG } from './config.js';
import {
  computeBoundsTree, disposeBoundsTree, acceleratedRaycast, SAH, CENTER, INTERSECTED, NOT_INTERSECTED,
} from 'three-mesh-bvh';

THREE.BufferGeometry.prototype.computeBoundsTree = computeBoundsTree;
THREE.BufferGeometry.prototype.disposeBoundsTree = disposeBoundsTree;
THREE.Mesh.prototype.raycast = acceleratedRaycast;

const _v = new THREE.Vector3();
const _p = new THREE.Vector3();
const _n = new THREE.Vector3();
const _c = new THREE.Vector3();
const _inv = new THREE.Matrix4();
const _box = new THREE.Box3();
const _nm = new THREE.Matrix3();
const _down = new THREE.Vector3(0, -1, 0);
const _wo = new THREE.Vector3();
const _gout = { normal: new THREE.Vector3() };
// ground probe pattern: centre + 4 points around the feet
const CELL = 64;
const _bp = new THREE.Vector3();
const SPREAD = [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]];

export class World {
  constructor() {
    this.items = []; // { mesh, box, inv, scale, tileKey, tris }
    this.tiles = new Map(); // D18: tileKey -> Set of items (addTile / removeTile)
    this.meshes = []; // collidable meshes (for Raycaster)
    this.grid = new Map(); // broad phase for raycast: 64 m xz cells -> items whose world box overlaps (Raycaster alone inverts 1700 matrices per ray)
    this._cand = [];
    this.raycaster = new THREE.Raycaster();
    this.raycaster.firstHitOnly = true;
    this.water = null; // mesh used only for "is there water below" tests (the first of `waters`)
    this.waters = [];
    this.waterY = 0;
    this._wtri = null; // lake outline as world x/z triangles [ax,az,bx,bz,cx,cz,...]
    this.stats = { triangles: 0 };
  }

  // Lake mesh (or a list of water meshes, D18: several water bodies): kept for ray tests, plus the outline as 2D triangles for the cheap overWater().
  setWater(mesh) {
    const list = !mesh ? [] : Array.isArray(mesh) ? mesh : [mesh];
    this.waters = list;
    this.water = list[0] || null;
    this._wtri = null;
    if (!list.length) return;
    const chunks = [], v = new THREE.Vector3();
    let first = true;
    for (const m of list) {
      m.updateWorldMatrix(true, false);
      const pos = m.geometry.attributes.position;
      const idx = m.geometry.index;
      const n = idx ? idx.count : pos.count;
      const w = new Float32Array(n * 2);
      for (let i = 0; i < n; i++) {
        v.fromBufferAttribute(pos, idx ? idx.getX(i) : i).applyMatrix4(m.matrixWorld);
        w[i * 2] = v.x; w[i * 2 + 1] = v.z;
        if (first && i === 0) { this.waterY = v.y; first = false; }
      }
      chunks.push(w);
    }
    if (chunks.length === 1) this._wtri = chunks[0];
    else { this._wtri = new Float32Array(chunks.reduce((s, c) => s + c.length, 0)); let o = 0; for (const c of chunks) { this._wtri.set(c, o); o += c.length; } }
  }

  // True when (x, z) is inside the lake outline, at any height.
  overWater(x, z) {
    const t = this._wtri;
    if (!t) return false;
    for (let i = 0; i < t.length; i += 6) {
      const ax = t[i], az = t[i + 1], bx = t[i + 2], bz = t[i + 3], cx = t[i + 4], cz = t[i + 5];
      const s1 = (x - bx) * (az - bz) - (ax - bx) * (z - bz);
      const s2 = (x - cx) * (bz - cz) - (bx - cx) * (z - cz);
      const s3 = (x - ax) * (cz - az) - (cx - ax) * (z - az);
      if (!((s1 < 0 || s2 < 0 || s3 < 0) && (s1 > 0 || s2 > 0 || s3 > 0))) return true;
    }
    return false;
  }

  // Collect collidable meshes under root. Skips water, instanced meshes (trees) and sky.
  collect(root, filter) {
    const list = [];
    root.updateMatrixWorld(true);
    root.traverse((o) => {
      if (!o.isMesh || o.isInstancedMesh || o.isSkinnedMesh) return;
      if (!o.geometry?.attributes?.position) return;
      if (filter && !filter(o)) return;
      list.push(o);
    });
    return list;
  }

  // Register one collidable mesh: BVH + world box + 64 m grid cells. `tileKey` (D18) tags the item so removeTile can drop it again.
  addMesh(mesh, tileKey = null) {
    const g = mesh.geometry;
    // streamed tiles (tileKey): CENTER split builds ~3-4x faster than SAH (a 30 ms BVH froze a frame); queries stay well under 1 ms
    if (!g.boundsTree) g.computeBoundsTree({ strategy: tileKey != null && !CFG.stream.attachV0 ? CENTER : SAH, maxLeafSize: 12 });
    g.computeBoundingBox();
    mesh.updateMatrixWorld(true);
    const box = g.boundingBox.clone().applyMatrix4(mesh.matrixWorld);
    const inv = mesh.matrixWorld.clone().invert();
    const scale = Math.cbrt(Math.abs(mesh.matrixWorld.determinant())) || 1;
    const tris = (g.index ? g.index.count : g.attributes.position.count) / 3;
    const item = { mesh, box, inv, scale, tileKey, tris };
    this.items.push(item);
    for (let cx = Math.floor(box.min.x / CELL); cx <= Math.floor(box.max.x / CELL); cx++) {
      for (let cz = Math.floor(box.min.z / CELL); cz <= Math.floor(box.max.z / CELL); cz++) {
        const k = cx * 65536 + cz;
        let l = this.grid.get(k);
        if (!l) this.grid.set(k, l = []);
        l.push(item);
      }
    }
    this.meshes.push(mesh);
    this.stats.triangles += tris;
    if (tileKey != null) {
      let set = this.tiles.get(tileKey);
      if (!set) this.tiles.set(tileKey, set = new Set());
      set.add(item);
    }
    return item;
  }

  // D18: collision of one tile = its meshes. addTile builds every BVH at once; stream.js calls addMesh one mesh per step instead (time budget).
  addTile(key, meshes) { for (const m of meshes) this.addMesh(m, key); return this.tiles.get(key)?.size || 0; }
  hasTile(key) { return this.tiles.has(key); }

  // Drop a tile's collision: items leave the list, the 64 m grid and the BVH is freed (geometries are disposed by the caller).
  removeTile(key) {
    const set = this.tiles.get(key);
    if (!set) return 0;
    this.tiles.delete(key);
    for (const it of set) {
      const box = it.box;
      for (let cx = Math.floor(box.min.x / CELL); cx <= Math.floor(box.max.x / CELL); cx++) {
        for (let cz = Math.floor(box.min.z / CELL); cz <= Math.floor(box.max.z / CELL); cz++) {
          const k = cx * 65536 + cz, l = this.grid.get(k);
          if (!l) continue;
          const i = l.indexOf(it);
          if (i >= 0) l.splice(i, 1);
          if (!l.length) this.grid.delete(k);
        }
      }
      it.mesh.geometry.disposeBoundsTree?.();
      this.stats.triangles -= it.tris;
    }
    this.items = this.items.filter((it) => !set.has(it));
    const gone = new Set(); for (const it of set) gone.add(it.mesh);
    this.meshes = this.meshes.filter((m) => !gone.has(m));
    this._cand.length = 0;
    return set.size;
  }

  // Build BVHs in small chunks so the loading bar can move.
  async register(list, onProgress, tileKey = null) {
    let i = 0;
    for (const mesh of list) {
      this.addMesh(mesh, tileKey);
      if (++i % 4 === 0) {
        onProgress?.(i / list.length);
        await new Promise((r) => setTimeout(r, 0));
      }
    }
    onProgress?.(1);
  }

  // Push a sphere out of geometry. center is modified in place.
  // Returns contact info: normals (array of Vector3), best up-facing normal.
  collideSphere(center, radius, out = { normals: [], up: null, upY: 0 }) {
    out.normals.length = 0; out.up = null; out.upY = 0;
    for (let iter = 0; iter < 2; iter++) {
      let any = false;
      for (const it of this.items) {
        if (center.x + radius < it.box.min.x || center.x - radius > it.box.max.x ||
            center.y + radius < it.box.min.y || center.y - radius > it.box.max.y ||
            center.z + radius < it.box.min.z || center.z - radius > it.box.max.z) continue;
        const bvh = it.mesh.geometry.boundsTree;
        _c.copy(center).applyMatrix4(it.inv);
        const lr = radius / it.scale;
        let moved = false;
        _nm.getNormalMatrix(it.mesh.matrixWorld);
        bvh.shapecast({
          intersectsBounds: (b) => (b.distanceToPoint(_c) < lr ? INTERSECTED : NOT_INTERSECTED),
          intersectsTriangle: (tri) => {
            tri.closestPointToPoint(_c, _p);
            const d = _p.distanceTo(_c);
            if (d >= lr) return false;
            if (d > 1e-5) _n.copy(_c).sub(_p).divideScalar(d);
            else tri.getNormal(_n);
            _c.addScaledVector(_n, lr - d);
            moved = true;
            // normal back to world space (uniform scale assumed); pooled vectors, valid until the next call
            const pool = out._pool || (out._pool = []);
            const wn = (pool[out.normals.length] ||= new THREE.Vector3()).copy(_n).applyMatrix3(_nm).normalize();
            out.normals.push(wn);
            if (wn.y > out.upY) { out.upY = wn.y; out.up = wn; }
            return false;
          },
        });
        if (moved) { center.copy(_c).applyMatrix4(it.mesh.matrixWorld); any = true; }
      }
      if (!any) break;
    }
    return out;
  }

  // First hit along a ray against collidable meshes. Returns { distance, point, normal, mesh } or null.
  // Pass `out` ({ normal: Vector3 }) from a hot loop to avoid allocating the normal.
  raycast(origin, dir, far, out) {
    const rc = this.raycaster;
    this._qid = (this._qid | 0) + 1;
    rc.set(origin, dir);
    rc.near = 0; rc.far = far;
    // broad phase: only meshes whose world box the segment can touch
    const cand = this._cand; cand.length = 0;
    const ex = origin.x + dir.x * far, ez = origin.z + dir.z * far;
    for (let cx = Math.floor(Math.min(origin.x, ex) / CELL); cx <= Math.floor(Math.max(origin.x, ex) / CELL); cx++) {
      for (let cz = Math.floor(Math.min(origin.z, ez) / CELL); cz <= Math.floor(Math.max(origin.z, ez) / CELL); cz++) {
        const l = this.grid.get(cx * 65536 + cz);
        if (!l) continue;
        for (let i = 0; i < l.length; i++) {
          const it = l[i];
          if (it._q === this._qid) continue; // already tested (box spans several cells)
          it._q = this._qid;
          if (it.box.containsPoint(origin)) cand.push(it.mesh);
          else if (rc.ray.intersectBox(it.box, _bp) && _bp.distanceToSquared(origin) <= far * far) cand.push(it.mesh);
        }
      }
    }
    const hits = cand.length ? rc.intersectObjects(cand, false) : [];
    if (!hits.length) return null;
    const h = hits[0];
    const normal = out?.normal || new THREE.Vector3();
    if (h.face) normal.copy(h.face.normal).transformDirection(h.object.matrixWorld); else normal.set(0, 1, 0);
    return { distance: h.distance, point: h.point, normal, mesh: h.object };
  }

  // Height of the walkable surface below (x, y, z): ray starts maxUp above, goes maxDown below y.
  // { y, water } or null. A lake hit counts only when it is above the land hit.
  // spread > 0: also probe 4 points that far around (x, z) and take the highest land hit,
  // so thin gaps (bridge planks) do not drop the bird.
  groundBelow(x, y, z, maxUp, maxDown, spread = 0) {
    const far = maxUp + maxDown;
    let landY = -Infinity;
    for (let k = 0; k < (spread > 0 ? SPREAD.length : 1); k++) {
      _v.set(x + SPREAD[k][0] * spread, y + maxUp, z + SPREAD[k][1] * spread);
      const land = this.raycast(_v, _down, far, _gout);
      if (land && y + maxUp - land.distance > landY) landY = y + maxUp - land.distance;
    }
    let water = false;
    if (this.water) {
      _wo.set(x, y + maxUp, z);
      this.raycaster.set(_wo, _down);
      this.raycaster.near = 0;
      this.raycaster.far = far;
      const wh = this.waters.length > 1 ? this.raycaster.intersectObjects(this.waters, false) : this.raycaster.intersectObject(this.water, false);
      if (wh.length) {
        const wy = y + maxUp - wh[0].distance;
        if (wy > landY) { landY = wy; water = true; }
      }
    }
    if (landY === -Infinity) return null;
    return { y: landY, water };
  }

  // True if the segment a->b crosses collidable geometry (used by self-test).
  segmentBlocked(a, b) {
    _v.copy(b).sub(a);
    const len = _v.length();
    if (len < 1e-6) return null;
    return this.raycast(a, _v.divideScalar(len), len);
  }
}

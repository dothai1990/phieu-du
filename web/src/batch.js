// D18 perf: tiles of a 2x2 group (400 m) share ONE merged mesh per material (class, material, attribute layout), like v1's 300 m merge (fewer draw calls than one mesh
// per 200 m tile). Each group mesh owns capacity buffers: a tile joining APPENDS its triangles into the spare room and uploads only that range (updateRanges); a tile
// leaving shifts the later parts down and uploads only the moved tail. A full re-copy + re-upload happens only when the capacity is outgrown (x1.5 steps) - rare.
// Each mesh keeps a list of parts { key, v0, vn, i0, inn, sphere, box } = where that tile's vertices / indices sit in the group buffers. Called from stream.js.
import * as THREE from 'three';
import { isNoCol } from './assets.js';

const COL_DROP = ['normal', 'uv', 'color', '_ba', '_bl', '_el', '_ao', '_gi']; // collision copies keep position + index only
const VSTEP = 1 << 15;                                                  // vertices copied per step (one cell mesh may be split over steps)
const CHUNK = 1 << 19;                                                  // elements copied per step when a group buffer is regrown (2 MB of Float32)
const _m = new THREE.Matrix4(), _n = new THREE.Matrix3();

// plain typed array of an attribute (interleaved ones are unpacked)
function plainArray(a) {
  if (!a.isInterleavedBufferAttribute) return a.array;
  const out = new Float32Array(a.count * a.itemSize);
  for (let i = 0; i < a.count; i++) for (let k = 0; k < a.itemSize; k++) out[i * a.itemSize + k] = a.getComponent(i, k);
  return out;
}

const IDENT = new THREE.Matrix4();
const layoutOf = (g) => Object.keys(g.attributes).sort().map((k) => `${k}:${g.attributes[k].itemSize}${plainArray(g.attributes[k]).constructor.name}`).join(',');

export class TileBatcher {
  // parent = Object3D the group meshes go into; span = tiles per group side (1 = one mesh per tile, as before)
  constructor(parent, { span = 2 } = {}) {
    this.parent = parent; this.span = Math.max(1, span | 0);
    this.entries = new Map(); // `${gkey}|${mkey}` -> entry
    this.byTile = new Map();  // tile key -> Set(entry)
    this.seq = 0;
    this.stats = { grows: 0, appends: 0, shifts: 0 };
  }

  groupOf(t) { return `${Math.floor(t[0] / this.span)}_${Math.floor(t[1] / this.span)}`; }

  // Appends geometry (a tile's merged cells) to its group's mesh for this material; `geometry` is consumed (not uploaded, just dropped). Returns the group mesh.
  add(tl, material, geometry, { cls, name = 'm' }) {
    const gkey = this.groupOf(tl.t), ek = `${gkey}|${cls}|${material.uuid}|${layoutOf(geometry)}${geometry.index ? 'i' : 'n'}`;
    let e = this.entries.get(ek);
    if (!e) {
      const mesh = new THREE.Mesh(new THREE.BufferGeometry(), material);
      mesh.name = `${cls}Tile_${gkey}_${name}_${this.seq++}`;
      mesh.userData.renderOnly = true;
      mesh.matrixAutoUpdate = false;
      mesh.castShadow = cls === 'Bldg';
      mesh.receiveShadow = true;
      this.parent.add(mesh);
      e = { ek, gkey, cls, mesh, parts: [], vcount: 0, icount: 0, vcap: 0, icap: 0 };
      this.entries.set(ek, e);
    }
    this._append(e, { key: tl.key, geo: geometry });
    let s = this.byTile.get(tl.key);
    if (!s) this.byTile.set(tl.key, s = new Set());
    s.add(e);
    geometry.dispose();
    return e.mesh;
  }

  meshesOf(key) { return [...(this.byTile.get(key) || [])].map((e) => e.mesh); }

  // Drops the tile's triangles. Returns { dead: meshes with nothing left (removed + disposed), alive: group meshes now without it }.
  removeTile(key) {
    const dead = [], alive = [];
    for (const e of this.byTile.get(key) || []) {
      const j = e.parts.findIndex((p) => p.key === key);
      if (j < 0) continue;
      if (e.parts.length === 1) {
        e.mesh.removeFromParent(); e.mesh.geometry.dispose(); this.entries.delete(e.ek); dead.push(e.mesh);
      } else { this._shiftOut(e, j); alive.push(e.mesh); }
    }
    this.byTile.delete(key);
    return { dead, alive };
  }

  dispose() { for (const e of this.entries.values()) { e.mesh.removeFromParent(); e.mesh.geometry.dispose(); } this.entries.clear(); this.byTile.clear(); }

  // ---- D18 hitch fix (2026-12-23): attach a tile's cell meshes straight into the group buffers, in small resumable steps --------------------------------
  // Replaces assets.mergeTileSteps + add() for streamed tiles: no per-tile mergeGeometries (a 10-30 ms block per material) and one copy less. Per material group:
  // reserve room (a regrow copies the old parts CHUNK elements per step; the old mesh keeps drawing until the swap), copy each cell mesh into place (one step each),
  // then commit (upload range + bounds). Until commit the reserved indices are 0 = degenerate triangles, so a half-written part never shows.
  // Same result as mergeTileSteps: { draw: group meshes, cols: collision-only cell copies, other: single meshes (Detail_*, Ground_Base_*...) }. Yields step labels.
  // getMat(material, offset, sample) = MaterialStore.shared. stream.js holds unloads while a job runs, so no part moves under a running attach.
  *attachSteps(tl, root, getMat) {
    root.updateMatrixWorld(true);
    const rootInv = root.matrixWorld.clone().invert();
    const groups = new Map(), singles = [];
    root.traverse((o) => {
      if (!o.isMesh || !o.geometry?.attributes?.position) return;
      const m = /^(Bldg|Ground)_(-?\d+)_(-?\d+)/.exec(o.name);
      if (!m || o.isInstancedMesh || o.isSkinnedMesh || Array.isArray(o.material) || o.userData.renderOnly) { singles.push(o); return; }
      if (m[1] === 'Ground' && !o.userData.collisionOnly) { // ground group materials are wrapped by the baked _ao/_gi light (materials.js shared): every mesh needs both
        const ga = o.geometry.attributes, n = ga.position.count;
        if (!ga._ao) o.geometry.setAttribute('_ao', new THREE.BufferAttribute(new Float32Array(n).fill(1), 1));
        if (!ga._gi) o.geometry.setAttribute('_gi', new THREE.BufferAttribute(new Float32Array(n), 1));
      }
      const k = `${m[1]}|${o.material.uuid}|${layoutOf(o.geometry)}${o.geometry.index ? 'i' : 'n'}`;
      let g = groups.get(k);
      if (!g) groups.set(k, g = { cls: m[1], material: o.material, meshes: [] });
      g.meshes.push(o);
    });
    yield 'group';
    const draw = new Set(), cols = [], drop = [];
    for (const g of groups.values()) {
      const first = g.meshes[0];
      const mat = getMat(g.material, g.cls === 'Ground', { geometry: first.geometry, castShadow: g.cls === 'Bldg' });
      if (mat.userData.aoWrapped && g.cls !== 'Ground') for (const o of g.meshes) { // wrapped material: every mesh needs _ao / _gi (a missing one reads 0 = fully occluded)
        const ga = o.geometry.attributes, n = ga.position.count;
        if (!ga._ao) o.geometry.setAttribute('_ao', new THREE.BufferAttribute(new Float32Array(n).fill(1), 1));
        if (!ga._gi) o.geometry.setAttribute('_gi', new THREE.BufferAttribute(new Float32Array(n), 1));
      }
      let vn = 0, inn = 0;
      for (const o of g.meshes) { const c = o.geometry.attributes.position.count; vn += c; inn += o.geometry.index ? o.geometry.index.count : c; }
      const r = yield* this._reserve(tl, mat, first.geometry, vn, inn, g.cls, g.material.name || 'm');
      const { e, part } = r;
      let vo = 0, io = 0;
      for (const o of g.meshes) {
        _m.multiplyMatrices(rootInv, o.matrixWorld);
        const n = yield* this._writeSteps(e, part, o.geometry, vo, io, _m);
        vo += n.v; io += n.i;
        if (isNoCol(o)) drop.push(o);
        else { o.visible = false; o.castShadow = false; o.userData.collisionOnly = true; o.material = getMat(o.material, false); for (const k of COL_DROP) o.geometry.deleteAttribute(k); cols.push(o); }
        yield 'copy';
      }
      this._commit(e, part);
      draw.add(e.mesh);
      yield 'commit';
    }
    for (const o of drop) { o.geometry.dispose(); o.removeFromParent(); }
    const other = [];
    for (const o of singles) {
      if (!o.visible || o.userData.collisionOnly) continue;
      other.push(o);
      if (!isNoCol(o) && !o.isInstancedMesh && !/^(water|Tree|Lake)/i.test(o.name)) cols.push(o);
    }
    root.updateMatrixWorld(true);
    return { draw: [...draw], cols, other };
  }

  // Room for vn vertices / inn indices of tile tl in its group's mesh for this material. Returns { e, part } (part.pending until _commit).
  *_reserve(tl, material, layoutGeo, vn, inn, cls, name) {
    const gkey = this.groupOf(tl.t), ek = `${gkey}|${cls}|${material.uuid}|${layoutOf(layoutGeo)}${layoutGeo.index ? 'i' : 'n'}`;
    let e = this.entries.get(ek);
    if (!e) {
      const mesh = new THREE.Mesh(new THREE.BufferGeometry(), material);
      mesh.name = `${cls}Tile_${gkey}_${name}_${this.seq++}`;
      mesh.userData.renderOnly = true; mesh.matrixAutoUpdate = false;
      mesh.castShadow = cls === 'Bldg'; mesh.receiveShadow = true;
      mesh.visible = false; // nothing to draw until the first commit
      this.parent.add(mesh);
      e = { ek, gkey, cls, mesh, parts: [], vcount: 0, icount: 0, vcap: 0, icap: 0 };
      this.entries.set(ek, e);
    }
    let s = this.byTile.get(tl.key);
    if (!s) this.byTile.set(tl.key, s = new Set());
    s.add(e);
    const part = { key: tl.key, v0: e.vcount, vn, i0: e.icount, inn, sphere: null, box: null, pending: true };
    if (e.vcount + vn > e.vcap || e.icount + inn > e.icap) yield* this._growSteps(e, layoutGeo, e.vcount + vn, e.icount + inn);
    const g = e.mesh.geometry;
    g.index.array.fill(0, part.i0, part.i0 + inn); // stale tail (a shifted-out part) must not draw
    g.index.addUpdateRange(part.i0, inn); g.index.needsUpdate = true; // upload the zeros too: the GPU copy past icount still holds old indices after an unload
    e.vcount += vn; e.icount += inn; e.parts.push(part);
    g.setDrawRange(0, e.icount);
    return { e, part };
  }

  // New bigger buffers for e; the old parts are copied CHUNK elements per step while the old geometry keeps drawing; swapped at the end.
  *_growSteps(e, layoutGeo, vt, it) {
    const old = e.mesh.geometry, first = !e.vcap;
    const f = first ? 2.2 : 1.5; // a group holds up to span^2 tiles: start roomy, so most later tiles append without a regrow (fewer full re-uploads)
    const vcap = Math.max(Math.ceil(vt * f), 1024), icap = Math.max(Math.ceil(it * f), 1536);
    const g = new THREE.BufferGeometry();
    for (const name of Object.keys(layoutGeo.attributes)) {
      const ta = layoutGeo.attributes[name], sz = ta.itemSize, Arr = plainArray(ta).constructor;
      const dst = new Arr(vcap * sz), src = e.vcount ? old.attributes[name].array : null, n = e.vcount * sz;
      if (dst.length > CHUNK) yield 'alloc';
      for (let k = 0; k < n; k += CHUNK) { dst.set(src.subarray(k, Math.min(n, k + CHUNK)), k); if (n > CHUNK) yield 'grow'; }
      g.setAttribute(name, new THREE.BufferAttribute(dst, sz, ta.normalized));
    }
    const ix = vcap > 65535 ? new Uint32Array(icap) : new Uint16Array(icap);
    for (let k = 0; k < e.icount; k += CHUNK) { ix.set(old.index.array.subarray(k, Math.min(e.icount, k + CHUNK)), k); if (e.icount > CHUNK) yield 'grow'; }
    g.setIndex(new THREE.BufferAttribute(ix, 1));
    g.setDrawRange(0, e.icount);
    g.boundingSphere = old.boundingSphere; g.boundingBox = old.boundingBox;
    e.mesh.geometry = g; e.vcap = vcap; e.icap = icap;
    old.dispose();
    this.stats.grows++;
  }

  // Copies one cell mesh (matrix m: mesh -> root space) to part offset (vo, io), at most VSTEP vertices / 3 x VSTEP indices per step; grows part.box.
  // Returns { v, i } counts written.
  *_writeSteps(e, part, geo, vo, io, m) {
    const g = e.mesh.geometry, vc = geo.attributes.position.count, v0 = part.v0 + vo, ident = m.equals(IDENT), me = m.elements;
    const nm = ident ? null : _n.getNormalMatrix(m).elements.slice();
    const box = part.box || (part.box = new THREE.Box3());
    for (let s0 = 0; s0 < vc; s0 += VSTEP) {
      const s1 = Math.min(vc, s0 + VSTEP);
      for (const name of Object.keys(g.attributes)) {
        const a = g.attributes[name], sz = a.itemSize, src = plainArray(geo.attributes[name]), d = a.array;
        d.set(src.subarray(s0 * sz, s1 * sz), (v0 + s0) * sz);
        const isPos = name === 'position';
        if (ident ? !isPos : !(isPos || name === 'normal' || name === 'tangent')) continue;
        // same math as BufferGeometry.applyMatrix4, in place on the destination (float attributes; tile files carry no quantized positions); positions also grow the box
        let x0 = box.min.x, y0 = box.min.y, z0 = box.min.z, x1 = box.max.x, y1 = box.max.y, z1 = box.max.z;
        for (let i = (v0 + s0) * sz, end = (v0 + s1) * sz; i < end; i += sz) {
          let x = d[i], y = d[i + 1], z = d[i + 2];
          if (!ident) {
            if (isPos) { const w = 1 / (me[3] * x + me[7] * y + me[11] * z + me[15]); const X = (me[0] * x + me[4] * y + me[8] * z + me[12]) * w, Y = (me[1] * x + me[5] * y + me[9] * z + me[13]) * w; z = (me[2] * x + me[6] * y + me[10] * z + me[14]) * w; x = X; y = Y; }
            else { const nx = nm[0] * x + nm[3] * y + nm[6] * z, ny = nm[1] * x + nm[4] * y + nm[7] * z, nz = nm[2] * x + nm[5] * y + nm[8] * z, l = Math.hypot(nx, ny, nz) || 1; x = nx / l; y = ny / l; z = nz / l; }
            d[i] = x; d[i + 1] = y; d[i + 2] = z;
          }
          if (isPos) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; if (z < z0) z0 = z; if (z > z1) z1 = z; }
        }
        if (isPos) { box.min.set(x0, y0, z0); box.max.set(x1, y1, z1); }
      }
      if (s1 < vc) yield 'copy';
    }
    const ix = g.index.array, i0 = part.i0 + io, idx = geo.index ? geo.index.array : null, ic = idx ? idx.length : vc;
    for (let k0 = 0; k0 < ic; k0 += 3 * VSTEP) {
      const k1 = Math.min(ic, k0 + 3 * VSTEP);
      if (idx) for (let k = k0; k < k1; k++) ix[i0 + k] = idx[k] + v0; else for (let k = k0; k < k1; k++) ix[i0 + k] = v0 + k;
      if (k1 < ic) yield 'copy';
    }
    return { v: vc, i: ic };
  }

  // Part fully written: bounds, upload ranges (vertices + indices of the part), visible.
  _commit(e, part) {
    const g = e.mesh.geometry;
    part.box ||= new THREE.Box3(); part.sphere = part.box.getBoundingSphere(new THREE.Sphere()); part.pending = false; // box grown while copying
    for (const name of Object.keys(g.attributes)) { const a = g.attributes[name], sz = a.itemSize; a.addUpdateRange(part.v0 * sz, part.vn * sz); a.needsUpdate = true; }
    g.index.addUpdateRange(part.i0, part.inn); g.index.needsUpdate = true;
    this._bounds(e);
    e.mesh.visible = true;
    this.stats.appends++;
  }

  _bounds(e) {
    const g = e.mesh.geometry;
    let s = null, b = null;
    for (const p of e.parts) { if (!p.sphere) continue; s = s ? s.union(p.sphere) : p.sphere.clone(); b = b ? b.union(p.box) : p.box.clone(); }
    g.boundingSphere = s || new THREE.Sphere(); g.boundingBox = b || new THREE.Box3();
  }

  _append(e, np) {
    const geo = np.geo, pos = geo.attributes.position;
    const addV = pos.count, addIdx = geo.index ? geo.index.array : null, addI = addIdx ? addIdx.length : addV;
    geo.computeBoundingSphere(); geo.computeBoundingBox();
    const part = { key: np.key, v0: e.vcount, vn: addV, i0: e.icount, inn: addI, sphere: geo.boundingSphere.clone(), box: geo.boundingBox.clone() };
    const g = e.mesh.geometry;
    if (e.vcount + addV > e.vcap || e.icount + addI > e.icap) { this._grow(e, part, geo, addIdx); return; }
    // room left: copy the new part into place and upload just that range
    for (const name of Object.keys(g.attributes)) {
      const a = g.attributes[name], sz = a.itemSize;
      a.array.set(plainArray(geo.attributes[name]), part.v0 * sz);
      a.addUpdateRange(part.v0 * sz, addV * sz); a.needsUpdate = true;
    }
    const ix = g.index.array, base = part.v0;
    if (addIdx) for (let k = 0; k < addI; k++) ix[part.i0 + k] = addIdx[k] + base; else for (let k = 0; k < addI; k++) ix[part.i0 + k] = base + k;
    g.index.addUpdateRange(part.i0, addI); g.index.needsUpdate = true;
    e.vcount += addV; e.icount += addI; e.parts.push(part);
    g.setDrawRange(0, e.icount);
    this._bounds(e);
    this.stats.appends++;
  }

  // Capacity outgrown: new (bigger) buffers = the existing parts copied as they are + the new part; the old geometry is dropped.
  _grow(e, part, geo, addIdx) {
    const old = e.mesh.geometry;
    const vt = e.vcount + part.vn, it = e.icount + part.inn;
    const vcap = Math.max(Math.ceil(vt * 1.35), 1024), icap = Math.max(Math.ceil(it * 1.35), 1536);
    const g = new THREE.BufferGeometry();
    for (const name of Object.keys(geo.attributes)) {
      const ta = geo.attributes[name], sz = ta.itemSize, Arr = plainArray(ta).constructor;
      const dst = new Arr(vcap * sz);
      if (e.vcount) dst.set(old.attributes[name].array.subarray(0, e.vcount * sz), 0);
      dst.set(plainArray(ta), part.v0 * sz);
      g.setAttribute(name, new THREE.BufferAttribute(dst, sz, ta.normalized));
    }
    const ix = vcap > 65535 ? new Uint32Array(icap) : new Uint16Array(icap);
    if (e.icount) ix.set(old.index.array.subarray(0, e.icount), 0);
    if (addIdx) for (let k = 0; k < part.inn; k++) ix[part.i0 + k] = addIdx[k] + part.v0; else for (let k = 0; k < part.inn; k++) ix[part.i0 + k] = part.v0 + k;
    g.setIndex(new THREE.BufferAttribute(ix, 1));
    e.vcount = vt; e.icount = it; e.vcap = vcap; e.icap = icap; e.parts.push(part);
    g.setDrawRange(0, it);
    e.mesh.geometry = g;
    this._bounds(e);
    old.dispose();
    this.stats.grows++;
  }

  // Removes part j: later parts move down (vertices + indices), only that tail is re-uploaded.
  _shiftOut(e, j) {
    const g = e.mesh.geometry, p = e.parts[j], v1 = p.v0 + p.vn, i1 = p.i0 + p.inn;
    for (const name of Object.keys(g.attributes)) {
      const a = g.attributes[name], sz = a.itemSize;
      a.array.copyWithin(p.v0 * sz, v1 * sz, e.vcount * sz);
      if (e.vcount > v1) { a.addUpdateRange(p.v0 * sz, (e.vcount - v1) * sz); a.needsUpdate = true; }
    }
    const ix = g.index.array;
    ix.copyWithin(p.i0, i1, e.icount);
    for (let k = p.i0, n = e.icount - p.inn; k < n; k++) ix[k] -= p.vn;
    if (e.icount > i1) { g.index.addUpdateRange(p.i0, e.icount - i1); g.index.needsUpdate = true; }
    e.parts.splice(j, 1);
    for (let k = j; k < e.parts.length; k++) { e.parts[k].v0 -= p.vn; e.parts[k].i0 -= p.inn; }
    e.vcount -= p.vn; e.icount -= p.inn;
    g.setDrawRange(0, e.icount);
    this._bounds(e);
    this.stats.shifts++;
  }
}

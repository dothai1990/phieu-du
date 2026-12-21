// D18 perf: tiles of a 2x2 group (400 m) share ONE merged mesh per material (class, material, attribute layout), like v1's 300 m merge (fewer draw calls than one mesh
// per 200 m tile). Each group mesh owns capacity buffers: a tile joining APPENDS its triangles into the spare room and uploads only that range (updateRanges); a tile
// leaving shifts the later parts down and uploads only the moved tail. A full re-copy + re-upload happens only when the capacity is outgrown (x1.5 steps) - rare.
// Each mesh keeps a list of parts { key, v0, vn, i0, inn, sphere, box } = where that tile's vertices / indices sit in the group buffers. Called from stream.js.
import * as THREE from 'three';

// plain typed array of an attribute (interleaved ones are unpacked)
function plainArray(a) {
  if (!a.isInterleavedBufferAttribute) return a.array;
  const out = new Float32Array(a.count * a.itemSize);
  for (let i = 0; i < a.count; i++) for (let k = 0; k < a.itemSize; k++) out[i * a.itemSize + k] = a.getComponent(i, k);
  return out;
}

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

  _bounds(e) {
    const g = e.mesh.geometry;
    let s = null, b = null;
    for (const p of e.parts) { s = s ? s.union(p.sphere) : p.sphere.clone(); b = b ? b.union(p.box) : p.box.clone(); }
    g.boundingSphere = s; g.boundingBox = b;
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

// Rooftop props (water tanks, solar heaters, antennas, dishes, tarps, plants, laundry, AC units, boxes): props.glb has one node
// Prop_<t> per type, roofprops.json lists placements {t,x,y,z,ry,s} in scene metres. One InstancedMesh per (type part, ~200 m chunk):
// chunks are hidden beyond `far`, cast shadows only when near; no collision (not in `scenery`), hidden in the lake mirror (main.js).
import * as THREE from 'three';
import { tameMaterial } from './assets.js';

const CHUNK = 200;
const FAR = { low: 210, high: 400, max: 550 };   // hide distance by quality
const SHADOW = 110;                              // chunks nearer than this cast shadows

const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _p = new THREE.Vector3(), _s = new THREE.Vector3(), _y = new THREE.Vector3(0, 1, 0);

export class RoofProps {
  // v1: new RoofProps(gltf, list) = roofprops.json as one list. D18 (?stream=1): new RoofProps(gltf, null), then addTile(key, json) / removeTile(key) per streamed tile.
  constructor(gltf, list = null) {
    this.root = new THREE.Group();
    this.root.name = 'RoofProps';
    this.far = FAR.high;
    this.chunks = [];
    this.count = 0;
    // type -> parts [{geometry, material}] relative to the node (shared by every tile's InstancedMeshes: never disposed with a tile)
    const parts = new Map();
    gltf.scene.updateMatrixWorld(true);
    gltf.scene.traverse((n) => {
      const t = /^Prop_(.+)$/.exec(n.name);
      if (!t || parts.has(t[1])) return;
      const inv = n.matrixWorld.clone().invert();
      const ps = [];
      n.traverse((o) => {
        if (!o.isMesh || !o.geometry?.attributes?.position) return;
        const g = o.geometry.clone().applyMatrix4(inv.clone().multiply(o.matrixWorld));
        tameMaterial(o.material);
        ps.push({ geometry: g, material: o.material });
      });
      if (ps.length) parts.set(t[1], ps);
    });
    this.parts = parts;
    this.tiles = new Map(); // tile key -> { chunks, count }
    if (list) this._add('', list);
  }

  // D18: the placements of one tile (props.json of the tile, {props:[...]}). One InstancedMesh per (type part, chunk) as in v1. Returns the instance count.
  addTile(key, json) {
    this.removeTile(key);
    return this._add(key, json);
  }

  // Drops the tile's InstancedMeshes (instance buffers freed; the shared part geometry/materials stay).
  removeTile(key) {
    const t = this.tiles.get(key);
    if (!t) return;
    const dead = new Set(t.chunks);
    for (const c of t.chunks) for (const im of c.meshes) { im.removeFromParent(); im.dispose(); }
    this.chunks = this.chunks.filter((c) => !dead.has(c));
    this.count -= t.count;
    this.tiles.delete(key);
  }

  _add(key, list) {
    const parts = this.parts;
    // group placements by type + chunk. A streamed tile is ONE chunk column (all its props, also the ~3 % lying just over its edge: they would make up to 4 extra
    // chunks per type, +40 % instanced draws); the chunk centre is the tile centre.
    const groups = new Map();
    const tk = /^(-?\d+)_(-?\d+)$/.exec(key);
    for (const it of list?.props ?? list ?? []) {
      const t = String(it.t).replace(/^Prop_/, '');
      if (!parts.has(t)) continue;
      const ci = tk ? +tk[1] : Math.floor(it.x / CHUNK), cj = tk ? +tk[2] : Math.floor(it.z / CHUNK);
      const k = `${t}|${ci}|${cj}`;
      let g = groups.get(k);
      if (!g) groups.set(k, g = { t, cx: (ci + 0.5) * CHUNK, cz: (cj + 0.5) * CHUNK, items: [] });
      g.items.push(it);
    }
    const mine = [];
    let total = 0;
    for (const g of groups.values()) {
      const meshes = [];
      for (const part of parts.get(g.t)) {
        const im = new THREE.InstancedMesh(part.geometry, part.material, g.items.length);
        g.items.forEach((it, i) => {
          _q.setFromAxisAngle(_y, it.ry || 0);
          const s = it.s ?? 1;
          if (Array.isArray(s)) _s.set(s[0], s[1], s[2]); else _s.setScalar(s);
          _m.compose(_p.set(it.x, it.y, it.z), _q, _s);
          im.setMatrixAt(i, _m);
        });
        im.instanceMatrix.setUsage(THREE.StaticDrawUsage);
        im.matrixAutoUpdate = false;
        im.receiveShadow = true;
        im.computeBoundingSphere();
        this.root.add(im);
        meshes.push(im);
      }
      const c = { x: g.cx, z: g.cz, meshes, on: true, sh: false };
      this.chunks.push(c); mine.push(c);
      total += g.items.length;
    }
    this.count += total;
    if (key) this.tiles.set(key, { chunks: mine, count: total });
    return total;
  }

  setQuality(q) { this.far = FAR[q] || FAR.high; }

  // Painted roof clutter fades out over this distance range (m), so it is gone where the props are drawn.
  paintRange() { return [this.far * 0.8, this.far * 1.15]; }

  update(camera) {
    const cx = camera.position.x, cz = camera.position.z;
    const half = CHUNK * 0.7; // chunk centre -> corner, so a chunk is kept while any part is in range
    for (const c of this.chunks) {
      const d = Math.hypot(c.x - cx, c.z - cz) - half;
      const on = d < this.far;
      if (on !== c.on) { c.on = on; for (const m of c.meshes) m.visible = on; }
      const sh = d < SHADOW;
      if (sh !== c.sh) { c.sh = sh; for (const m of c.meshes) m.castShadow = sh; }
    }
  }

  warm(on) { for (const c of this.chunks) for (const m of c.meshes) m.visible = on || c.on; }
}

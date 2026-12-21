// Real balconies, cages, awnings, cantilevers and rooftop rooms (near_detail.glb, meshes Near_<ix>_<iz>_NoCol per 100 m cell).
// Only the cells around the camera are drawn (hysteresis); never collided, never in the lake mirror (main.js hides `root` there).
// `tex` is a small R8 grid of the drawn cells: building shaders switch their painted balconies/cages off exactly there.
import * as THREE from 'three';
import { prepareStatic, disposeTree } from './assets.js';

const RANGE = { low: [90, 112], high: [130, 155], max: [200, 230] }; // show / hide distance (m) of the cell centre, by quality
const SHADOW = { low: 55, high: 60, max: 110 };                       // cells nearer than this (to the cell square) cast shadows

export class NearDetail {
  // v1: new NearDetail(gltf) = one global near_detail.glb. D18 (?stream=1): new NearDetail(null, { cellRange: region.cellRange }) then addTile/removeTile per streamed tile;
  // the R8 lookup grid is allocated once for the whole region (cellRange = [ix0, iz0, ix1, iz1], inclusive), a removed cell writes 0.
  constructor(gltf = null, { cellRange = null } = {}) {
    this.root = gltf ? gltf.scene : new THREE.Group();
    this.root.name = 'NearDetail';
    this.cells = [];
    this.tiles = new Map(); // tile key -> { root, cells }
    if (gltf) {
      prepareStatic(this.root, { castRegex: /^Near_/ });
      this._collect(this.root, null);
    }
    let x0 = 1e9, z0 = 1e9, x1 = -1e9, z1 = -1e9;
    if (cellRange) { [x0, z0, x1, z1] = cellRange; }
    else for (const c of this.cells) { x0 = Math.min(x0, c.ix); z0 = Math.min(z0, c.iz); x1 = Math.max(x1, c.ix); z1 = Math.max(z1, c.iz); }
    const nx = Math.max(1, x1 - x0 + 1), nz = Math.max(1, z1 - z0 + 1);
    this.grid = [x0, z0, nx, nz];
    this.data = new Uint8Array(nx * nz);
    this.tex = new THREE.DataTexture(this.data, nx, nz, THREE.RedFormat, THREE.UnsignedByteType);
    this.tex.minFilter = this.tex.magFilter = THREE.NearestFilter;
    this.tex.generateMipmaps = false;
    this.tex.unpackAlignment = 1;
    this.tex.needsUpdate = true;
    this.range = RANGE.high;
    this.shadowR = SHADOW.high;
    this.enabled = true;
    this.shown = 0;
    this.meshCount = 0;
  }

  // Near_<ix>_<iz>* groups below `root` -> cells (hidden until update() switches them on)
  _collect(root, tileKey) {
    const out = [], taken = new Set();
    root.traverse((o) => {
      const m = /^Near_(-?\d+)_(-?\d+)/.exec(o.name);
      if (!m || taken.has(o)) return;
      o.traverse((c) => taken.add(c)); // a Near_ group owns everything below it
      const meshes = [];
      o.traverse((c) => { if (c.isMesh) meshes.push(c); });
      const c = { o, ix: +m[1], iz: +m[2], x: (+m[1] + 0.5) * 100, z: (+m[2] + 0.5) * 100, on: false, sh: true, meshes, tile: tileKey };
      out.push(c);
      this.cells.push(c);
      this.meshCount += meshes.length;
      o.visible = false;
    });
    return out;
  }

  // D18: one streamed tile's near.glb. `prep(root)` (optional) swaps in shared materials / the facade atlas, once per material (main.js).
  // Returns the number of cells added.
  addTile(key, gltf, prep = null) {
    this.removeTile(key);
    const root = gltf.scene;
    root.name = 'NearTile_' + key; // not Near_*: _collect would take the root itself for a cell
    prepareStatic(root, { castRegex: /^Near_/ });
    prep?.(root);
    const cells = this._collect(root, key);
    for (const c of cells) {
      if (c.ix < this.grid[0] || c.iz < this.grid[1] || c.ix >= this.grid[0] + this.grid[2] || c.iz >= this.grid[1] + this.grid[3]) console.warn('near: cell outside the region grid', c.ix, c.iz);
    }
    this.root.add(root);
    this.tiles.set(key, { root, cells });
    return cells.length;
  }

  // Drops the tile's cells: lookup entries back to 0, geometry disposed (materials are shared and stay).
  removeTile(key) {
    const t = this.tiles.get(key);
    if (!t) return;
    const dead = new Set(t.cells);
    for (const c of t.cells) {
      if (c.on) this._write(c, 0);
      this.meshCount -= c.meshes.length;
    }
    this.cells = this.cells.filter((c) => !dead.has(c));
    t.root.removeFromParent();
    disposeTree(t.root);
    this.tiles.delete(key);
    this.tex.needsUpdate = true;
  }

  _write(c, v) {
    const gx = c.ix - this.grid[0], gz = c.iz - this.grid[1];
    if (gx >= 0 && gz >= 0 && gx < this.grid[2] && gz < this.grid[3]) this.data[gz * this.grid[2] + gx] = v;
  }

  setQuality(q) { this.range = RANGE[q] || RANGE.high; this.shadowR = SHADOW[q] || SHADOW.high; }

  // Call every frame with the camera.
  update(camera) {
    const cx = camera.position.x, cz = camera.position.z;
    const [show, hide] = this.range;
    let n = 0, dirty = false;
    for (const c of this.cells) {
      const d = Math.hypot(c.x - cx, c.z - cz);
      const on = this.enabled && (c.on ? d < hide : d < show);
      if (on !== c.on) {
        c.on = on; c.o.visible = on; dirty = true;
        this._write(c, on ? 255 : 0);
      }
      if (on) {
        n++;
        // the shadow pass is the expensive one: only the cells right around the camera cast shadows
        const box = Math.hypot(Math.max(Math.abs(c.x - cx) - 50, 0), Math.max(Math.abs(c.z - cz) - 50, 0));
        const sh = box < this.shadowR;
        if (sh !== c.sh) { c.sh = sh; for (const m of c.meshes) m.castShadow = sh; }
      }
    }
    if (dirty) this.tex.needsUpdate = true;
    this.shown = n;
  }

  // Warm-up: show every cell once so programs and buffers are ready before play.
  warm(on) { for (const c of this.cells) c.o.visible = on || c.on; }
}

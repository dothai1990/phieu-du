// Real balconies, cages, awnings, cantilevers and rooftop rooms (near_detail.glb, meshes Near_<ix>_<iz>_NoCol per 100 m cell).
// Only the cells around the camera are drawn (hysteresis); never collided, never in the lake mirror (main.js hides `root` there).
// `tex` is a small R8 grid of the drawn cells: building shaders switch their painted balconies/cages off exactly there.
import * as THREE from 'three';
import { prepareStatic } from './assets.js';

const RANGE = { low: [90, 112], high: [150, 175], max: [200, 230] }; // show / hide distance (m) of the cell centre, by quality
const SHADOW = { low: 55, high: 75, max: 110 };                       // cells nearer than this (to the cell square) cast shadows

export class NearDetail {
  constructor(gltf) {
    this.root = gltf.scene;
    this.root.name = 'NearDetail';
    prepareStatic(this.root, { castRegex: /^Near_/ });
    this.cells = [];
    const taken = new Set();
    this.root.traverse((o) => {
      const m = /^Near_(-?\d+)_(-?\d+)/.exec(o.name);
      if (!m || taken.has(o)) return;
      o.traverse((c) => taken.add(c)); // a Near_ group owns everything below it
      const meshes = [];
      o.traverse((c) => { if (c.isMesh) meshes.push(c); });
      this.cells.push({ o, ix: +m[1], iz: +m[2], x: (+m[1] + 0.5) * 100, z: (+m[2] + 0.5) * 100, on: false, sh: true, meshes });
      o.visible = false;
    });
    let x0 = 1e9, z0 = 1e9, x1 = -1e9, z1 = -1e9;
    for (const c of this.cells) { x0 = Math.min(x0, c.ix); z0 = Math.min(z0, c.iz); x1 = Math.max(x1, c.ix); z1 = Math.max(z1, c.iz); }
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
        this.data[(c.iz - this.grid[1]) * this.grid[2] + (c.ix - this.grid[0])] = on ? 255 : 0;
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

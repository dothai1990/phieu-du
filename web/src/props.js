// Rooftop props (water tanks, solar heaters, antennas, dishes, tarps, plants, laundry, AC units, boxes): props.glb has one node
// Prop_<t> per type, roofprops.json lists placements {t,x,y,z,ry,s} in scene metres. One InstancedMesh per (type part, ~200 m chunk):
// chunks are hidden beyond `far`, cast shadows only when near; no collision (not in `scenery`), hidden in the lake mirror (main.js).
import * as THREE from 'three';
import { tameMaterial } from './assets.js';
import { windU } from './treemat.js';
import { CFG } from './config.js';
import { DRAWS2, InstanceGroups, mergeInstParts, instMaterial, instDepthMaterial } from './batch.js';

// D31 cloth flutter (vertex shader, local prop space: y up, see pipeline/rooftop.py p_laundry / p_tarp). Phase per instance from its position.
// laundry: garments hang from the line at y = 1.9, their free bottom swings across the line (z) and a little along it;
// tarp: the ridge (y = 0.55) breathes up/down and sideways while the tied-down corners stay put.
const FLUTTER = {
  laundry: `float fk = clamp( ( 1.9 - position.y ) / 0.8, 0.0, 1.0 ); fk *= fk;
	float fph = instanceMatrix[3].x * 0.37 + instanceMatrix[3].z * 0.23 + position.x * 1.9;
	transformed.z += fk * ( 0.11 * sin( uTime * 2.6 + fph ) + 0.045 * sin( uTime * 6.9 + fph * 2.3 ) ) * uWindDir.z;
	transformed.x += fk * 0.035 * sin( uTime * 3.7 + fph * 1.3 ) * uWindDir.z;`,
  tarp: `float fk = clamp( position.y / 0.55, 0.0, 1.0 );
	float fph = instanceMatrix[3].x * 0.31 + instanceMatrix[3].z * 0.19;
	transformed.y += fk * ( 0.035 * sin( uTime * 3.3 + fph ) + 0.015 * sin( uTime * 8.1 + fph * 1.7 + position.x * 2.0 ) ) * uWindDir.z;
	transformed.z += fk * 0.025 * sin( uTime * 2.4 + fph * 0.7 ) * uWindDir.z;`,
};
function clothMaterial(m, kind) {
  const c = m.clone();
  c.onBeforeCompile = (sh) => {
    sh.uniforms.uTime = windU.uTime; sh.uniforms.uWindDir = windU.uWindDir;
    sh.vertexShader = 'uniform float uTime; uniform vec3 uWindDir;\n' + sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n#ifdef USE_INSTANCING\n' + FLUTTER[kind] + '\n#endif');
  };
  c.customProgramCacheKey = () => 'cloth-' + kind;
  return c;
}

const CHUNK = 200;
const FAR = { low: 210, high: 400, max: 550 };   // hide distance by quality
const SHADOW = 110;                              // chunks nearer than this cast shadows
// Distance LOD (props.glb has the detailed Prop_<t> and the low-poly PropLod_<t> per type): an instance uses the detailed model within LOD_D metres of the camera,
// the low-poly one beyond. Hysteresis: detail -> LOD only past D + LOD_HYST, LOD -> detail only under D - LOD_HYST (no flicker at the threshold).
const LOD_D = { low: 45, high: 70, max: 80 };
const LOD_HYST = 8;
const LOD_MOVE2 = 4.5 * 4.5;                     // re-bucket only after the camera moved this far (squared, m) since the last pass

// ?draws2: the material parts of one model -> one part (laundry / tarp cloth keeps its flutter, gated by aPm.w = 1)
function mergeProps(parts) {
  const made = new Map(), depth = instDepthMaterial();
  for (const e of parts.values()) for (const b of ['near', 'far']) {
    const ps = e[b];
    if (!ps) continue;
    const kind = ps.find((p) => p.flut)?.flut || '';
    const geometry = mergeInstParts(ps, (p) => (p.flut ? 1 : 0));
    let material = made.get(kind);
    if (!material) made.set(kind, material = instMaterial(ps[0].base, 'prop-' + kind,
      kind ? { uniforms: { uTime: windU.uTime, uWindDir: windU.uWindDir }, vertex: `#ifdef USE_INSTANCING\nif ( aPm.w > 0.5 ) {\n${FLUTTER[kind]}\n}\n#endif` } : {}));
    for (const p of ps) p.geometry.dispose();
    e[b] = [{ geometry, material, depth }];
  }
}

const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _p = new THREE.Vector3(), _s = new THREE.Vector3(), _y = new THREE.Vector3(0, 1, 0);

export class RoofProps {
  // v1: new RoofProps(gltf, list) = roofprops.json as one list. D18 (?stream=1): new RoofProps(gltf, null), then addTile(key, json) / removeTile(key) per streamed tile.
  constructor(gltf, list = null) {
    this.root = new THREE.Group();
    this.root.name = 'RoofProps';
    this.far = FAR.high;
    this.lodD = LOD_D.high;                      // detail / LOD switch distance (m) of the current quality
    this._gen = 0;                               // bumped when the camera moved enough (or the quality changed): chunks re-bucket once per generation
    this._cam = null;                            // camera position of the last re-bucket pass
    this._warm = false;
    this.chunks = [];
    this.count = 0;
    // type -> { near: parts | null, far: parts | null } (parts = [{geometry, material}] relative to the node; near = Prop_<t>, far = PropLod_<t>).
    // Shared by every tile's InstancedMeshes: never disposed with a tile. Only one of the two (old props.glb, or a type without LOD) -> near = it, far = null, used at every distance.
    const parts = new Map();
    gltf.scene.updateMatrixWorld(true);
    gltf.scene.traverse((n) => {
      const m = /^(Prop|PropLod)_(.+)$/.exec(n.name);
      if (!m) return;
      const t = m[2], isLod = m[1] === 'PropLod';
      let e = parts.get(t);
      if (!e) parts.set(t, e = { near: null, far: null });
      if (e[isLod ? 'far' : 'near']) return;
      const inv = n.matrixWorld.clone().invert();
      const ps = [];
      n.traverse((o) => {
        if (!o.isMesh || !o.geometry?.attributes?.position) return;
        const g = o.geometry.clone().applyMatrix4(inv.clone().multiply(o.matrixWorld));
        tameMaterial(o.material);
        // D31: cloth parts of laundry lines / tarps flutter (?look=0 or ?flutter=0: static as before); the far LOD model stays static
        const kind = /laundry/.test(t) ? 'laundry' : /tarp/.test(t) ? 'tarp' : null;
        const flut = !isLod && kind && /cloth/i.test(o.material.name || '') && CFG.lookOn !== false && !/[?&]flutter=0/.test(location.search);
        ps.push(DRAWS2 ? { geometry: g, material: o.material, base: o.material, flut: flut ? kind : null }
          : { geometry: g, material: flut ? clothMaterial(o.material, kind) : o.material });
      });
      if (ps.length) e[isLod ? 'far' : 'near'] = ps;
    });
    for (const [t, e] of [...parts]) {
      if (!e.near) { e.near = e.far; e.far = null; }  // only a LOD node: use it at every distance
      if (!e.near) parts.delete(t);
    }
    if (DRAWS2) mergeProps(parts);
    this.parts = parts;
    this.groups = DRAWS2 ? new InstanceGroups(this.root, new Map([...parts].map(([t, e]) => [t, { near: e.near[0], far: e.far?.[0] || null }]))) : null;
    this.tiles = new Map(); // tile key -> { chunks, count } (draws2: { entries, cx, cz, on, sh, gen, count })
    if (list) this._add('', list);
  }

  // D18: the placements of one tile (props.json of the tile, {props:[...]}). One InstancedMesh per (type part, chunk) as in v1. Returns the instance count.
  addTile(key, json) {
    this.removeTile(key);
    return this._add(key, json);
  }

  // Drops the tile's InstancedMeshes (instance buffers freed; the shared part geometry/materials stay). Near/far meshes of a chunk share their instance attributes: dispose is idempotent.
  removeTile(key) {
    const t = this.tiles.get(key);
    if (!t) return;
    if (t.entries) { this.groups.removeTile(key); this.count -= t.count; this.tiles.delete(key); return; }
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
    if (this.groups && tk) return this._addGrouped(key, [...groups.values()], (+tk[1] + 0.5) * CHUNK, (+tk[2] + 0.5) * CHUNK);
    const mine = [];
    let total = 0;
    for (const g of groups.values()) {
      const c = this._chunk(g);
      this.chunks.push(c); mine.push(c);
      total += g.items.length;   // TOTAL instances (near + far): selftest / streamtest compare this with the json counts
    }
    this.count += total;
    if (key) this.tiles.set(key, { chunks: mine, count: total });
    if (this._cam) for (const c of mine) if (c.lod) this._rebucket(c, this._cam.x, this._cam.y, this._cam.z);
    return total;
  }

  // ?draws2, streamed tile: its instances go into the shared per-type InstancedMeshes of its tile group (batch.js InstanceGroups)
  _addGrouped(key, groups, cx, cz) {
    let total = 0;
    const entries = groups.map((g) => {
      const n = g.items.length, lod = !!this.parts.get(g.t).far;
      const mats = new Float32Array(n * 16), pos = new Float32Array(n * 3);
      g.items.forEach((it, i) => {
        _q.setFromAxisAngle(_y, it.ry || 0);
        const s = it.s ?? 1;
        if (Array.isArray(s)) _s.set(s[0], s[1], s[2]); else _s.setScalar(s);
        _m.compose(_p.set(it.x, it.y, it.z), _q, _s).toArray(mats, i * 16);
        pos[i * 3] = it.x; pos[i * 3 + 1] = it.y; pos[i * 3 + 2] = it.z;
      });
      total += n;
      return { t: g.t, n, lod, mats, pos, cols: null, st: new Uint8Array(n).fill(2), on: true, sh: false };
    });
    const t = { entries, cx, cz, on: true, sh: false, gen: -1, count: total };
    this.tiles.set(key, t);
    this.count += total;
    this.groups.addTile(key, entries);
    if (this._cam) { this._tileUpdate(key, t, this._cam.x, this._cam.z); this.groups.flush(); }
    return total;
  }

  // range / shadow flags of one grouped tile and, when the camera moved, its detail / LOD split (same hysteresis as _rebucket)
  _tileUpdate(key, t, cx, cz) {
    const d = Math.hypot(t.cx - cx, t.cz - cz) - CHUNK * 0.7, on = d < this.far, sh = d < SHADOW;
    if (on !== t.on || sh !== t.sh) { t.on = on; t.sh = sh; for (const e of t.entries) { e.on = on; e.sh = sh; } this.groups.touch(key); }
    if (!on || t.gen === this._gen) return;
    t.gen = this._gen;
    const { x, y, z } = this._cam, hi = this.lodD + LOD_HYST, lo = this.lodD - LOD_HYST;
    const hi2 = hi * hi, lo2 = lo * lo, mid2 = this.lodD * this.lodD;
    let changed = false;
    for (const e of t.entries) for (let i = 0; i < e.n; i++) {
      const dx = e.pos[i * 3] - x, dy = e.pos[i * 3 + 1] - y, dz = e.pos[i * 3 + 2] - z, d2 = dx * dx + dy * dy + dz * dz, s = e.st[i];
      const f = !e.lod ? 0 : s === 2 ? (d2 > mid2 ? 1 : 0) : s === 1 ? (d2 >= lo2 ? 1 : 0) : (d2 > hi2 ? 1 : 0);
      if (f !== s) { e.st[i] = f; changed = true; }
    }
    if (changed) this.groups.touch(key);
  }

  // One chunk of one type: all its instance matrices (mats, never changes), plus per-instance state. With a LOD model: two buffers (near / far) that are
  // refilled by _rebucket(); the near and far InstancedMeshes of every part share the buffer of their bucket. Without: one static buffer, always all drawn.
  _chunk(g) {
    const e = this.parts.get(g.t), items = g.items, n = items.length, lod = !!e.far;
    const mats = new Float32Array(n * 16), px = new Float32Array(n), py = new Float32Array(n), pz = new Float32Array(n);
    let sMax = 0;
    items.forEach((it, i) => {
      _q.setFromAxisAngle(_y, it.ry || 0);
      const s = it.s ?? 1;
      if (Array.isArray(s)) _s.set(s[0], s[1], s[2]); else _s.setScalar(s);
      _m.compose(_p.set(it.x, it.y, it.z), _q, _s);
      _m.toArray(mats, i * 16);
      px[i] = it.x; py[i] = it.y; pz[i] = it.z;
      sMax = Math.max(sMax, _s.x, _s.y, _s.z);
    });
    // bounding sphere of the whole chunk (both buckets, every instance): fixed, so frustum culling stays right while the counts change
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity, z0 = Infinity, z1 = -Infinity;
    for (let i = 0; i < n; i++) {
      x0 = Math.min(x0, px[i]); x1 = Math.max(x1, px[i]); y0 = Math.min(y0, py[i]); y1 = Math.max(y1, py[i]); z0 = Math.min(z0, pz[i]); z1 = Math.max(z1, pz[i]);
    }
    const cen = new THREE.Vector3((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
    let pr = 0;
    for (const ps of [e.near, e.far]) for (const p of ps || []) {
      if (!p.geometry.boundingSphere) p.geometry.computeBoundingSphere();
      pr = Math.max(pr, p.geometry.boundingSphere.center.length() + p.geometry.boundingSphere.radius);
    }
    let rad = 0, r = 0;
    for (let i = 0; i < n; i++) {
      rad = Math.max(rad, Math.hypot(px[i] - cen.x, py[i] - cen.y, pz[i] - cen.z));
      r = Math.max(r, Math.hypot(px[i] - g.cx, pz[i] - g.cz));
    }
    const sphere = new THREE.Sphere(cen, rad + pr * sMax);

    const mk = (ps, arr, usage) => {
      const attr = new THREE.InstancedBufferAttribute(arr, 16);
      attr.setUsage(usage);
      const ims = ps.map((part) => {
        const im = new THREE.InstancedMesh(part.geometry, part.material, 1);
        im.instanceMatrix = attr;   // replaces the 1-instance buffer the constructor made
        im.count = n;
        im.matrixAutoUpdate = false;
        im.receiveShadow = true;
        im.boundingSphere = sphere;
        if (part.depth) im.customDepthMaterial = part.depth;
        this.root.add(im);
        return im;
      });
      return { attr, arr, ims };
    };
    const nb = mk(e.near, lod ? new Float32Array(n * 16) : mats, lod ? THREE.DynamicDrawUsage : THREE.StaticDrawUsage);
    const fb = lod ? mk(e.far, new Float32Array(n * 16), THREE.DynamicDrawUsage) : null;
    if (lod) { for (const im of nb.ims) { im.count = 0; im.visible = false; } for (const im of fb.ims) { im.count = 0; im.visible = false; } }
    return {
      x: g.cx, z: g.cz, r, on: true, sh: false, lod, n, mats, px, py, pz,
      st: new Uint8Array(n).fill(2),   // per instance: 0 = detail, 1 = LOD, 2 = not classified yet
      init: false, gen: -1, nNear: lod ? 0 : n, nFar: 0,
      nb, fb, meshes: fb ? [...nb.ims, ...fb.ims] : nb.ims,
    };
  }

  // Sets which instances use the detailed model (within lodD) and which the LOD model, with hysteresis; rewrites the two buffers only when something changed.
  _rebucket(c, x, y, z) {
    c.gen = this._gen;
    const hi = this.lodD + LOD_HYST, lo = this.lodD - LOD_HYST;
    if (c.init && c.nNear === 0 && Math.hypot(c.x - x, c.z - z) - c.r > hi) return;   // whole chunk beyond the band and already all LOD: nothing can flip
    const hi2 = hi * hi, lo2 = lo * lo, mid2 = this.lodD * this.lodD;
    const { n, px, py, pz, st } = c;
    let changed = !c.init, nn = 0;
    for (let i = 0; i < n; i++) {
      const dx = px[i] - x, dy = py[i] - y, dz = pz[i] - z, d2 = dx * dx + dy * dy + dz * dz, s = st[i];
      const f = s === 2 ? (d2 > mid2 ? 1 : 0) : s === 1 ? (d2 >= lo2 ? 1 : 0) : (d2 > hi2 ? 1 : 0);   // far if (was LOD and not yet under D-H) or (was detail and past D+H)
      if (f !== s) { st[i] = f; changed = true; }
      if (!f) nn++;
    }
    c.init = true;
    if (!changed) return;
    const a = c.nb.arr, b = c.fb.arr, m = c.mats;
    let ia = 0, ib = 0;
    for (let i = 0; i < n; i++) {
      const o = i * 16;
      if (st[i]) { for (let k = 0; k < 16; k++) b[ib + k] = m[o + k]; ib += 16; } else { for (let k = 0; k < 16; k++) a[ia + k] = m[o + k]; ia += 16; }
    }
    c.nNear = nn; c.nFar = n - nn;
    for (const im of c.nb.ims) im.count = nn;
    for (const im of c.fb.ims) im.count = n - nn;
    c.nb.attr.needsUpdate = true; c.fb.attr.needsUpdate = true;
    this._vis(c);
  }

  // Visible = chunk in range and the bucket not empty (warm: everything, so the shaders compile).
  _vis(c) {
    const on = c.on || this._warm;
    for (const im of c.nb.ims) im.visible = on && (this._warm || !c.lod || c.nNear > 0);
    if (c.fb) for (const im of c.fb.ims) im.visible = on && (this._warm || c.nFar > 0);
  }

  setQuality(q) {
    this.far = FAR[q] || FAR.high;
    this.lodD = LOD_D[q] || LOD_D.high;
    this._gen++;   // every chunk in range is re-checked on the next update()
  }

  // Painted roof clutter fades out over this distance range (m), so it is gone where the props are drawn.
  paintRange() { return [this.far * 0.8, this.far * 1.15]; }

  update(camera) {
    const cx = camera.position.x, cy = camera.position.y, cz = camera.position.z;
    const cam = this._cam;
    if (!cam || (cam.x - cx) ** 2 + (cam.y - cy) ** 2 + (cam.z - cz) ** 2 > LOD_MOVE2) { this._cam = { x: cx, y: cy, z: cz }; this._gen++; }
    const half = CHUNK * 0.7; // chunk centre -> corner, so a chunk is kept while any part is in range
    for (const c of this.chunks) {
      const d = Math.hypot(c.x - cx, c.z - cz) - half;
      const on = d < this.far;
      if (on !== c.on) { c.on = on; if (c.lod) this._vis(c); else for (const m of c.meshes) m.visible = on || this._warm; }
      const sh = d < SHADOW;
      if (sh !== c.sh) { c.sh = sh; for (const m of c.meshes) m.castShadow = sh; }
      if (on && c.lod && c.gen !== this._gen) this._rebucket(c, this._cam.x, this._cam.y, this._cam.z);
    }
    if (this.groups) {
      for (const [key, t] of this.tiles) if (t.entries) this._tileUpdate(key, t, cx, cz);
      this.groups.flush();
    }
  }

  warm(on) {
    this._warm = on;
    this.groups?.warm(on);
    for (const c of this.chunks) { if (c.lod) this._vis(c); else for (const m of c.meshes) m.visible = on || c.on; }
  }

  // Debug / test hook: instances drawn with the detailed vs the LOD model (near + far = this.count) and the current switch distance.
  stats() {
    let near = 0, far = 0;
    for (const c of this.chunks) { near += c.nNear; far += c.nFar; }
    for (const t of this.tiles.values()) for (const e of t.entries || []) for (let i = 0; i < e.n; i++) { if (e.st[i] === 0) near++; else if (e.st[i] === 1) far++; }
    return { total: this.count, near, far, lodD: this.lodD, hyst: LOD_HYST };
  }
}

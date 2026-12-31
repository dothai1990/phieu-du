// D18 tile streamer (?stream=1). Loads/unloads the 200 m tiles listed in a region.json (see docs/D18_PLAN.md 1.3, 3.2, 3.3):
//   priority = distance (camera, and the bird 3 s ahead) x view direction; <= CFG.stream.concurrent fetches; attach (material swap + merge) is a
//   generator run within CFG.stream.attachMs per frame, one tile at a time; BVH per mesh within CFG.stream.bvhMs per frame, only for tiles near the bird;
//   delayed unload with full dispose (geometries, BVH); the tile under the bird is pinned; a byte budget (region `gpu` estimate) caps what stays loaded:
//   over budget, tiles outside the needed ring (want) go least-recently-needed first (D18 S3); the ring itself is never evicted.
// W1b: besides city.glb a tile brings near.glb / props.json / trees.json (layers: which ones to read); they are fetched together and handed to the systems
//   (neardetail / props / trees / grass) by main.js through `layerAttach(tile)` (a generator, run inside the attach slices) and `onDetach(tile)`.
import * as THREE from 'three';
import { CFG } from './config.js';
import { createGltfLoader, mergeTileSteps, disposeTree, prepareStatic } from './assets.js';
import { TileBatcher } from './batch.js';

// 2026-12-30 perf: the small detail meshes of a tile (*_NoCol: wires, AC units, plants, signs; one draw each, not merged) are hidden beyond
// cfg.detailFar[quality] m, where they are under a pixel wide. ?detfar=0 = always drawn (old), ?detfar=<m>.
const DETAIL_FAR_Q = (() => { try { const v = new URLSearchParams(location.search).get('detfar'); return v === null ? NaN : parseFloat(v); } catch (e) { return NaN; } })();
const _dv = new THREE.Vector3();

const now = () => performance.now();
const _fwd = new THREE.Vector3();
const tick = () => new Promise((r) => setTimeout(r, 0));

// distance from (x, z) to the xz rectangle [x0, z0, x1, z1] (0 inside)
const distRect = (x, z, r) => Math.hypot(Math.max(r[0] - x, 0, x - r[2]), Math.max(r[1] - z, 0, z - r[3]));
const inRect = (x, z, r) => x >= r[0] && x < r[2] && z >= r[1] && z < r[3];

export class TileStream {
  // region = { region, id, base } from assets.loadRegion; store = MaterialStore; parent = Object3D the tile scenes go into
  // layers = { near, props, trees, bikes }: which optional tile files are read (false = skipped: ?near=0 / ?props=0 / ?trees=0)
  constructor({ renderer, parent, world, store, regionInfo, quality = 'low', layers = {} }) {
    this.layers = { near: true, props: true, trees: true, bikes: true, ...layers };
    this.world = world; this.store = store; this.parent = parent;
    this.region = regionInfo.region; this.id = regionInfo.id; this.base = regionInfo.base;
    this.cfg = CFG.stream;
    try { if (new URLSearchParams(location.search).get('attach') === 'v0') this.cfg.attachV0 = true; } catch { /* no location (tests) */ }
    this.batcher = new TileBatcher(parent, { span: this.cfg.batch ?? 2 });  // tiles of a 2x2 group share one merged mesh per material (batch.js)
    this.loaders = createGltfLoader(renderer);
    this.loader = this.loaders.loader;
    this.tiles = new Map();
    const T = this.region.tile || 200;
    for (const rec of this.region.tiles) {
      const f = rec.files?.city;
      if (!f?.file) continue;
      const [tx, tz] = rec.t;
      const rect = rec.rect || [tx * T, tz * T, (tx + 1) * T, (tz + 1) * T];
      const box = rec.aabb ? [rec.aabb[0], rec.aabb[2], rec.aabb[3], rec.aabb[5]] : rect; // [x0, z0, x1, z1] of the real geometry
      const key = `${tx}_${tz}`;
      const lf = (n) => (this.layers[n] && rec.files?.[n]?.file ? new URL(rec.files[n].file, this.base).href : null);
      const near = rec.files?.near;
      this.tiles.set(key, {
        key, t: [tx, tz], rect, box, cx: (box[0] + box[2]) / 2, cz: (box[1] + box[3]) / 2,
        url: new URL(f.file, this.base).href, gpu: (f.gpu || (f.bytes || 0) * 4) + (this.layers.near && near ? near.gpu || (near.bytes || 0) * 4 : 0), tris: f.tris || 0,
        urls: { near: lf('near'), props: lf('props'), trees: lf('trees'), bikes: lf('bikes') }, extra: null, counts: null,
        state: 'none', root: null, gltf: null, draw: [], cols: [], other: [], colIdx: 0, colDone: false,
        d: 1e9, score: 1e9, pinned: false, needCol: false, keepCol: false, want: false, keep: false, unloadAt: 0, errAt: 0, lastWant: 0,
      });
    }
    this.setQuality(quality);
    this.onAttach = null; this.onDetach = null;       // hooks(tile): main.js keeps the lake-mirror hide list in sync; onDetach also frees the tile's near/props/trees/grass
    this.layerAttach = null;                          // function*(tile): hands tile.extra { near: gltf|null, props: json|null, trees: json|null } to the systems (may yield between steps)
    this.job = null;                                  // current attach job { tile, gen, ms, steps, maxStep }
    this.queue = [];                                  // tiles to fetch, best first
    this.lastPlan = 0; this.vel = { x: 0, z: 0 }; this.lastPos = null;
    this.focus = { x: 0, z: 0 };
    this.log = [];                                    // per attached tile: { key, ms, steps, maxStep, bvhMs, bvhMax }
    this.stats = { attached: 0, unloaded: 0, evicted: 0, fetched: 0, maxStepMs: 0, maxBvhMs: 0, errors: 0, peakGpuMB: 0 };
    this.holdFrames = 0;
    this.prof = null;                                 // [] = record every attach slice / BVH build { t, k, key, l, ms } (profiling, tools/attachprof.js)
    this._lbl = '';
  }

  setQuality(q) {
    this.q = q;
    const c = this.cfg;
    this.range = c.range[q] || c.range.low;
    this.budget = (c.budgetMB[q] || c.budgetMB.low) * 1048576;
  }

  setBudgetMB(mb) { this.budget = mb * 1048576; }
  // bytes (estimate) of what is loaded or on its way: attached, attaching, decoded, fetching
  gpuHeld() { let b = 0; for (const t of this.tiles.values()) if (t.state !== 'none' && t.state !== 'error') b += t.gpu; return b; }

  tileAt(x, z) { for (const t of this.tiles.values()) if (inRect(x, z, t.rect)) return t; return null; }
  attached() { let n = 0; for (const t of this.tiles.values()) if (t.state === 'attached') n++; return n; }
  gpuLoaded() { let b = 0; for (const t of this.tiles.values()) if (t.state === 'attached' || t.state === 'decoded') b += t.gpu; return b; }
  info() {
    let fetching = 0, decoded = 0, att = 0, col = 0;
    for (const t of this.tiles.values()) { if (t.state === 'fetching') fetching++; else if (t.state === 'decoded') decoded++; else if (t.state === 'attached') { att++; if (t.colDone) col++; } }
    return { tiles: this.tiles.size, attached: att, collided: col, fetching, decoded, gpuMB: +(this.gpuLoaded() / 1048576).toFixed(1), budgetMB: +(this.budget / 1048576).toFixed(0), range: this.range, ...this.stats };
  }

  // Nothing in flight or waiting to be attached (selftest / loading screens).
  idle() { if (this.job) return false; for (const t of this.tiles.values()) if (t.state === 'fetching' || t.state === 'decoded' || t.state === 'attaching') return false; return true; }

  // True when the ground at (x, z) can be trusted: no tile there (outside the built area), the tile failed to load, or it is attached with its collision built.
  isReady(x, z) {
    const t = this.tileAt(x, z);
    return !t || t.state === 'error' || (t.state === 'attached' && t.colDone);
  }
  whenReady(x, z, timeoutMs = 20000) {
    const t0 = now();
    return new Promise((res) => { const f = () => (this.isReady(x, z) || now() - t0 > timeoutMs ? res(this.isReady(x, z)) : setTimeout(f, 40)); f(); });
  }

  // ---- planning: which tiles to load / keep / collide --------------------------------------------------------------
  // cam = { x, z, dx, dz } (camera position and unit view direction on xz); pos = { x, z } = the bird
  _plan(cam, pos, dt) {
    const c = this.cfg, t = now();
    const dtp = (t - this.lastPlan) / 1000;
    this.lastPlan = t;
    if (this.lastPos && dtp > 0.01 && dtp < 1) {
      const k = Math.min(1, dtp * 3), vx = (pos.x - this.lastPos.x) / dtp, vz = (pos.z - this.lastPos.z) / dtp;
      if (Math.abs(vx) < 80 && Math.abs(vz) < 80) { this.vel.x += (vx - this.vel.x) * k; this.vel.z += (vz - this.vel.z) * k; } // a teleport is not a velocity
      else { this.vel.x = 0; this.vel.z = 0; }
    }
    this.lastPos = { x: pos.x, z: pos.z };
    const px = pos.x + this.vel.x * c.lookAhead, pz = pos.z + this.vel.z * c.lookAhead;
    const list = [];
    for (const tl of this.tiles.values()) {
      const dCam = distRect(cam.x, cam.z, tl.box), dPred = distRect(px, pz, tl.box), dBird = distRect(pos.x, pos.z, tl.box);
      tl.pinned = inRect(pos.x, pos.z, tl.rect);
      tl.d = Math.min(dCam, dPred);
      const vx = tl.cx - cam.x, vz = tl.cz - cam.z, vl = Math.hypot(vx, vz) || 1;
      const facing = Math.max(0, (vx * cam.dx + vz * cam.dz) / vl);
      tl.score = tl.pinned ? -1 : tl.d * (1 - c.viewBias * facing);
      tl.needCol = tl.pinned || dBird < c.collideR;
      tl.keepCol = tl.pinned || dBird < c.collideR + c.collideHyst;
      list.push(tl);
    }
    // collision tiles first, then by score; the byte budget cuts the tail of what is WANTED (the cut is deterministic, so nothing thrashes)
    list.sort((a, b) => (b.pinned - a.pinned) || (b.needCol - a.needCol) || (a.score - b.score));
    let cum = 0;
    this.queue.length = 0;
    for (const tl of list) {
      cum += tl.gpu;
      const must = tl.pinned || tl.needCol;
      tl.want = must || (tl.d < this.range && cum <= this.budget);
      tl.keep = tl.want || tl.d < this.range * c.hysteresis;
      if (tl.want) { tl.lastWant = t; tl.evict = false; }
      if (tl.state === 'error' && t - tl.errAt > 10000) tl.state = 'none';
      if (tl.state === 'none' && tl.want) this.queue.push(tl);
      if (tl.keep) tl.unloadAt = 0;
      else if ((tl.state === 'attached' || tl.state === 'decoded') && !tl.unloadAt) tl.unloadAt = t + c.unloadDelay * 1000;
    }
    // over budget: evict least-recently-needed tiles that are not in the needed ring (want) - tiles already due to go first, then the oldest
    let held = this.gpuHeld();
    this.stats.peakGpuMB = Math.max(this.stats.peakGpuMB, +(held / 1048576).toFixed(1));
    for (const tl of this.queue) if (tl.state === 'none') held += tl.gpu; // make room for what is about to be fetched, not after it arrived
    if (held > this.budget) {
      const cand = list.filter((tl) => !tl.want && (tl.state === 'attached' || tl.state === 'decoded'));
      cand.sort((a, b) => (a.keep - b.keep) || (a.lastWant - b.lastWant));
      for (const tl of cand) {
        if (held <= this.budget) break;
        tl.keep = false; tl.evict = true; tl.unloadAt = Math.min(tl.unloadAt || t, t);
        held -= tl.gpu;
      }
    }
  }

  // ---- fetch / decode ----------------------------------------------------------------------------------------------
  _fetchMore() {
    let n = 0;
    for (const tl of this.tiles.values()) if (tl.state === 'fetching') n++;
    const max = this.q === 'phone' ? 2 : this.cfg.concurrent;
    let held = this.gpuHeld();
    for (const tl of this.queue) {
      if (n >= max) break;
      if (tl.state !== 'none') continue;
      // wait while the old tiles are still held (unloads wait for a running attach), else parallel fetches overshoot the budget by several heavy tiles.
      // The ring under the bird always starts. No deadlock: everything wanted fits the budget, so what is in the way gets evicted.
      if (!tl.pinned && !tl.needCol && held + tl.gpu > this.budget) break;
      held += tl.gpu;
      tl.state = 'fetching'; n++;
      const t0 = now();
      const opt = (u, f) => (u ? f(u).catch((e) => { console.warn('stream: tile layer failed', u, e?.message || e); return null; }) : Promise.resolve(null)); // a failed layer never fails the tile
      const json = (u) => fetch(u).then((r) => (r.ok ? r.json() : Promise.reject(new Error('HTTP ' + r.status))));
      Promise.all([this.loader.loadAsync(tl.url), opt(tl.urls.near, (u) => this.loader.loadAsync(u)), opt(tl.urls.props, json), opt(tl.urls.trees, json), opt(tl.urls.bikes, json)]).then(([gltf, near, props, trees, bikes]) => {
        tl.fetchMs = now() - t0; this.stats.fetched++;
        const extra = { near, props, trees, bikes };
        if (tl.state !== 'fetching') { disposeTree(gltf.scene); this._dropExtra(extra); return; }
        tl.gltf = gltf; tl.extra = extra; tl.state = 'decoded';
      }).catch((e) => { console.warn('stream: tile failed', tl.key, e?.message || e); tl.state = 'error'; tl.errAt = now(); this.stats.errors++; });
    }
  }

  _dropExtra(extra) { if (extra?.near) disposeTree(extra.near.scene); }
  _dropDecoded(tl) { disposeTree(tl.gltf.scene); this._dropExtra(tl.extra); tl.gltf = null; tl.extra = null; tl.state = 'none'; }

  // ---- attach: one tile at a time, as a generator the frame budget slices ---------------------------------------------
  *_attachGen(tl) {
    const root = tl.gltf.scene;
    root.name = 'Tile_' + tl.key;
    prepareStatic(root);                                              // shadow flags + frozen matrices (before merging: the merge sets its own flags)
    yield 'prep';
    // cell meshes go straight into the 2x2 group buffers, one mesh per step (batch.js attachSteps; was mergeTileSteps: one mergeGeometries per material = 10-30 ms blocks)
    this._lbl = 'merge';
    const getMat = (m, off, smp) => this.store.shared(m, off, smp);
    let out;
    if (this.cfg.attachV0) { // A/B only (?attach=v0): the 2026-12-22 path, one mergeGeometries per material group then batcher.add
      const batched0 = [];
      out = yield* mergeTileSteps(root, tl.key, getMat, (cls, mat, geo, name) => { batched0.push(this.batcher.add(tl, mat, geo, { cls, name })); });
      out.draw = [...new Set(batched0)];
    } else out = yield* this.batcher.attachSteps(tl, root, getMat);
    const batched = out.draw;
    for (const o of out.other) {                                       // Detail_* and the rest: shared materials, bounds ready
      o.material = Array.isArray(o.material) ? o.material.map((m) => this.store.shared(m, false, o)) : this.store.shared(o.material, false, o);
      o.geometry.computeBoundingSphere();
    }
    this.store.finishTile(root);
    tl.root = root; tl.draw = batched; tl.cols = out.cols; tl.other = out.other;
    tl.gltf = null;                                                    // parser caches/animations are not needed any more
    this.parent.add(root);
    root.updateMatrixWorld(true);
    yield 'other';
    if (this.layerAttach) { // labelled per step for the profile: main.js runs near, props, trees, then grass (each present layer = one step)
      const names = ['near', 'props', 'trees', 'bikes'].filter((n) => tl.extra?.[n]);
      let i = 0;
      this._lbl = names[0] || 'grass';
      for (const _ of this.layerAttach(tl)) { yield; this._lbl = names[++i] || 'grass'; } // eslint-disable-line no-unused-vars
    }               // near / props / trees / grass of this tile
    tl.extra = null;
    tl.state = 'attached'; tl.colIdx = 0; tl.colDone = !tl.cols.length;
    this.stats.attached++;
    this.onAttach?.(tl);
  }

  _runAttach(budgetMs, unlimited) {
    if (!this.job) {
      let best = null;
      for (const tl of this.tiles.values()) if (tl.state === 'decoded' && (tl.want || tl.keep) && (!best || tl.score < best.score)) best = tl;
      // decoded but nobody wants it any more: drop it instead of attaching
      for (const tl of this.tiles.values()) if (tl.state === 'decoded' && !tl.keep && !tl.pinned) this._dropDecoded(tl);
      if (!best) return;
      this.job = { tile: best, gen: this._attachGen(best), ms: 0, steps: 0, maxStep: 0 };
      best.state = 'attaching';
    }
    const j = this.job, start = now();
    do {
      const s0 = now();
      let r;
      try { r = j.gen.next(); } catch (err) {               // a throw mid-attach must not strand a half-reserved part in 'attaching'
        console.warn('stream: attach failed', j.tile.key, err?.message || err);
        this.batcher.removeTile(j.tile.key); this.job = null; j.tile.state = 'error'; j.tile.errAt = now(); this.stats.errors++; return;
      }
      const ms = now() - s0;
      j.ms += ms; j.steps++; j.maxStep = Math.max(j.maxStep, ms);
      if (this.prof) this.prof.push({ t: s0, k: 'attach', key: j.tile.key, l: (typeof r.value === 'string' ? r.value : this._lbl) || 'end', ms: +ms.toFixed(2) });
      this.stats.maxStepMs = Math.max(this.stats.maxStepMs, ms);
      if (r.done) { this.job = null; j.tile.attachMs = j.ms; this._log(j.tile, { ms: +j.ms.toFixed(1), steps: j.steps, maxStep: +j.maxStep.toFixed(1) }); return; } // one tile per frame
    } while (unlimited || now() - start < budgetMs);
  }

  _log(tl, o) { tl.logRec = { key: tl.key, bvhMs: 0, bvhMax: 0, ...o }; this.log.push(tl.logRec); if (this.log.length > 300) this.log.shift(); }

  // ---- collision: BVH per mesh, only tiles near the bird -------------------------------------------------------------
  _runCol(budgetMs, unlimited) {
    const start = now();
    let cand = null;
    for (const tl of this.tiles.values()) {
      if (tl.state !== 'attached') continue;
      if (tl.colDone && !tl.keepCol) { this.world.removeTile(tl.key); tl.colDone = false; tl.colIdx = 0; continue; }
      if (!tl.colDone && tl.needCol && (!cand || tl.score < cand.score)) cand = tl;
    }
    if (!cand) return;
    do { // at least one mesh per frame (a BVH build cannot be split), more while the budget lasts
      const s0 = now();
      const cm = cand.cols[cand.colIdx];
      this.world.addMesh(cm, cand.key);
      const ms = now() - s0;
      if (this.prof) this.prof.push({ t: s0, k: 'bvh', key: cand.key, l: cm.name, tris: (cm.geometry.index ? cm.geometry.index.count : cm.geometry.attributes.position.count) / 3, ms: +ms.toFixed(2) });
      this.stats.maxBvhMs = Math.max(this.stats.maxBvhMs, ms);
      if (cand.logRec) { cand.logRec.bvhMs = +(cand.logRec.bvhMs + ms).toFixed(1); cand.logRec.bvhMax = +Math.max(cand.logRec.bvhMax, ms).toFixed(1); }
      if (++cand.colIdx >= cand.cols.length) { cand.colDone = true; return; }
    } while (unlimited || now() - start < budgetMs);
  }

  // ---- unload ---------------------------------------------------------------------------------------------------------
  _unloadDue(t, force) {
    if (this.job && !force) return; // a running attach owns spare room in the group buffers (batch.js): unloads wait for it (one tile = a few frames)
    for (const tl of this.tiles.values()) {
      if (tl.pinned || tl.keep) continue;
      if (tl.state !== 'attached' && tl.state !== 'decoded') continue;
      if (!force && !(tl.unloadAt && t >= tl.unloadAt)) continue;
      this.unload(tl);
    }
  }
  unload(tl) {
    if (tl.state === 'decoded') { this._dropDecoded(tl); tl.evict = false; return; }
    if (tl.state !== 'attached') return;
    tl.gone = this.batcher.removeTile(tl.key);                         // { dead, alive }: group meshes that vanished / were rebuilt without this tile (onDetach reads it)
    this.onDetach?.(tl);
    this.world.removeTile(tl.key);
    tl.root.removeFromParent();
    disposeTree(tl.root);                                              // geometries (merged + cell copies + detail) and BVHs; materials are shared
    tl.root = null; tl.draw = []; tl.cols = []; tl.other = []; tl.colIdx = 0; tl.colDone = false; tl.unloadAt = 0; tl.state = 'none'; tl.logRec = null; tl.counts = null;
    this.stats.unloaded++;
    if (tl.evict) this.stats.evicted++;
    tl.evict = false;
  }
  unloadAll() { for (const tl of this.tiles.values()) { if (tl.state === 'fetching') tl.state = 'none'; this.unload(tl); } }

  // ---- per frame ---------------------------------------------------------------------------------------------------------
  // camera = THREE camera; pos = the bird { x, z }. unlimited = loading screen (no frame budget).
  update(camera, pos, dt, unlimited = false) {
    const t = now();
    camera.getWorldDirection(_fwd);
    const fl = Math.hypot(_fwd.x, _fwd.z) || 1;
    if (unlimited || t - this.lastPlan > this.cfg.planMs) this._plan({ x: camera.position.x, z: camera.position.z, dx: _fwd.x / fl, dz: _fwd.z / fl }, pos, Math.max(dt, 0.016));
    this._fetchMore();
    this._runAttach(this.cfg.attachMs, unlimited);
    this._runCol(this.cfg.bvhMs, unlimited);
    this._unloadDue(t, false);
    if (unlimited || t - (this._detT || 0) > this.cfg.planMs) { this._detT = t; this._cullDetail(camera.position); }
  }

  _cullDetail(p) {
    const far = DETAIL_FAR_Q >= 0 ? DETAIL_FAR_Q : (this.cfg.detailFar?.[this.q] || 0);
    if (!far) return;
    for (const tl of this.tiles.values()) {
      if (tl.state !== 'attached') continue;
      for (const o of tl.other) {
        const s = o.geometry?.boundingSphere;
        if (!s || !/_NoCol/.test(o.name + ' ' + (o.parent?.name || ''))) continue;
        // hide only after the first draw: a mesh hidden from attach uploads its geometry late (stream-no-leak saw Detail_* +2 on the second trip)
        if (!o.userData.drawn) { if (!o.userData.drawHook) { o.userData.drawHook = true; o.onAfterRender = () => { o.userData.drawn = true; }; } continue; }
        _dv.copy(s.center).applyMatrix4(o.matrixWorld);
        o.visible = _dv.distanceTo(p) - s.radius < far;
      }
    }
  }

  // Loading screen: load everything within `radius` of (x, z) (and collision within CFG.stream.collideR), then resolve.
  async prime(x, z, radius, camera, onProgress, timeoutMs = 90000) {
    const pos = { x, z }, t0 = now();
    const need = () => [...this.tiles.values()].filter((t) => inRect(x, z, t.rect) || distRect(x, z, t.box) < radius);
    camera.position.set(x, 60, z); camera.updateMatrixWorld(true);
    for (;;) {
      this.update(camera, pos, 0.05, true);
      const n = need();
      const done = n.filter((t) => t.state === 'error' || (t.state === 'attached' && (t.colDone || !t.needCol))).length;
      onProgress?.(n.length ? done / n.length : 1);
      if (done >= n.length) return true;
      if (now() - t0 > timeoutMs) { console.warn('stream: prime timed out', done, '/', n.length); return false; }
      await tick();
    }
  }

  dispose() { this.unloadAll(); this.batcher.dispose(); this.loaders.dispose(); }
}

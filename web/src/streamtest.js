// D18 selftest group for ?stream=1 (hooked from selftest.js). streamPrepare() runs first: it loads collision for every tile so the
// old checks (which assume the whole city is collidable) see the same world as v1. streamChecks() runs last and exercises load / unload / teleport.
import * as THREE from 'three';
import { CFG } from './config.js';
import { TileMaskBounds, RectBounds } from './bounds.js';

// Leak check: geometries the renderer uploaded (WebGLGeometries adds its 'dispose' listener) and not yet disposed. main.js imports this module
// before the first frame when ?selftest=1&stream=1, so every upload is seen.
const _gpuGeo = new Set();
{
  const P = THREE.BufferGeometry.prototype, add = P.addEventListener, disp = P.dispose;
  P.addEventListener = function (type, fn) { if (type === 'dispose' && fn?.name === 'onGeometryDispose') _gpuGeo.add(this); return add.call(this, type, fn); };
  P.dispose = function () { _gpuGeo.delete(this); return disp.call(this); };
}
// owner of each live uploaded geometry: the first named ancestors of a scene object using it, or 'orphan' (uploaded, not disposed, not in the scene = leak)
function geoOwners(scene, set) {
  const own = new Map();
  scene.traverse((o) => {
    if (!o.geometry || !set.has(o.geometry) || own.has(o.geometry)) return;
    const names = [];
    for (let n = o; n && names.length < 3; n = n.parent) if (n.name) names.push(n.name.replace(/_-?\d+.*$/, '_*'));
    own.set(o.geometry, names.reverse().join('/') || o.type);
  });
  const out = {};
  for (const g of set) { const k = own.get(g) || 'orphan:' + (g.name || g.type); out[k] = (out[k] || 0) + 1; }
  return out;
}
const orphans = (o) => Object.entries(o).reduce((n, [k, v]) => n + (k.startsWith('orphan:') ? v : 0), 0);
// near cells upload when first drawn (<= 155 m) and stay uploaded while their tile is attached: how many are up depends on where the camera
// has been, not on a leak (a near cell that is detached but not disposed shows up as an orphan instead)
const nearUp = (app) => { let n = 0; app.near?.root.traverse((o) => { if (o.geometry && _gpuGeo.has(o.geometry)) n++; }); return n; };
const geoDiff = (a, b, raw = false) => { const d = {}; for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) { const v = (b[k] || 0) - (a[k] || 0); if (v) d[k] = v; } if (raw) return d; const g = {}; for (const [k, v] of Object.entries(d)) { const kk = k.split('/')[0]; g[kk] = (g[kk] || 0) + v; } return Object.entries(g).sort((x, y) => Math.abs(y[1]) - Math.abs(x[1])).slice(0, 12).map(([k, v]) => `${k} ${v > 0 ? '+' : ''}${v}`).join(', '); };

// Program identity for the "no new shader program" checks. three's shared shadow depth material gets `.map` of whatever mesh is drawn, but only a program
// REBUILD (first mesh of a new kind: instanced, skinned, 4-component colour...) reads it: so the same depth shader exists with and without the `uv` token
// (token 7), depending on which mesh came first. Both are the same code for a mesh without alphaTest (a few ms to compile), so the token is dropped for `depth`.
const progId = (k) => (k.startsWith('depth') ? k.split(',').map((v, i) => (i === 7 ? '' : v)).join(',') : k);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const distRect = (x, z, r) => Math.hypot(Math.max(r[0] - x, 0, x - r[2]), Math.max(r[1] - z, 0, z - r[3]));
// number of scene-root nodes of a .glb, read from its JSON chunk only (near_detail.glb is large; the rest of the file is dropped)
async function glbSceneNodes(url) {
  const rd = (await fetch(url)).body.getReader();
  let buf = new Uint8Array(0), need = 20;
  while (buf.length < need) {
    const { value, done } = await rd.read();
    if (done) throw new Error('short glb ' + url);
    const b = new Uint8Array(buf.length + value.length); b.set(buf); b.set(value, buf.length); buf = b;
    if (buf.length >= 20) need = 20 + new DataView(buf.buffer).getUint32(12, true);
  }
  rd.cancel();
  const g = JSON.parse(new TextDecoder().decode(buf.subarray(20, need)));
  return g.scenes[g.scene || 0].nodes.length;
}
const until = async (fn, ms = 30000) => { const t0 = performance.now(); while (performance.now() - t0 < ms) { if (fn()) return true; await sleep(40); } return false; };

export async function streamPrepare(app) {
  const { stream, player, world } = app;
  const sp = { x: player.pos.x, z: player.pos.z };
  app.__progKeys = new Set(app.stage.renderer.info.programs.map((p) => progId(p.cacheKey))); // programs after the warm-up, before any streaming beyond the spawn ring
  const stl = stream.tileAt(sp.x, sp.z), srec = app.region.tiles.find((t) => `${t.t[0]}_${t.t[1]}` === stl?.key);
  app.__streamSpawn = { ready: stream.isReady(sp.x, sp.z), ground: !!world.groundBelow(sp.x, player.pos.y + 1, sp.z, 0, 80), tile: stl?.key,
    near: stl?.counts?.near ?? -1, wantNear: srec?.files?.near?.nodes || 0, city: stl?.state === 'attached' };
  CFG.stream.collideR = 1e5; // every tile collides: the world the old checks were written for
  const t0 = performance.now();
  // 180 s (was 60): BVH for all 72 tiles needs ~40 s on an idle iGPU laptop but > 60 s while other jobs load the CPU (2026-12-23: the 35e97f6 code
  // also stopped at 65/72); the checks after it still want every tile, only the wait is longer. __streamPrepMs shows how long it took.
  await until(() => stream.idle() && [...stream.tiles.values()].every((t) => !t.needCol || t.colDone || t.state === 'error'), 180000);
  await sleep(600);
  app.__streamPrepMs = Math.round(performance.now() - t0);
  app.__w1bAll = w1bSnapshot(app); // every tile attached: the per-tile layers must add up to the v1 globals
  const keys = app.stage.renderer.info.programs.map((p) => progId(p.cacheKey));
  app.__prepNew = app.stage.renderer.info.programs.filter((p) => !app.__progKeys.has(progId(p.cacheKey))).map((p) => p.name + ' ' + p.cacheKey.slice(0, 90));
  app.__progKeys = new Set(keys);
  // from here on remember who made each new shader program (the object + material that was being drawn when the program count went up)
  const r = app.stage.renderer, rbd = r.renderBufferDirect, ri = r.info;
  app.__newProg = [];
  r.renderBufferDirect = function (camera, scene, geometry, material, object, group) {
    const n = ri.programs.length;
    const out = rbd.call(this, camera, scene, geometry, material, object, group);
    if (ri.programs.length > n) {
      const path = []; for (let o = object; o && path.length < 4; o = o.parent) if (o.name) path.push(o.name);
      app.__newProg.push(`${material.type}${material.name ? ' "' + material.name + '"' : ''} map=${material.map ? (material.map.name || material.map.uuid.slice(0, 6)) : '-'} alphaTest=${material.alphaTest} alphaMap=${!!material.alphaMap} on ${object.type} ${path.join('<') || '?'} castShadow=${object.castShadow} at ${Math.round(player.pos.x)},${Math.round(player.pos.z)}`);
    }
    return out;
  };
}

// W1b: what the per-tile layers hold right now, next to what region.json says the attached tiles carry
function w1bSnapshot(app) {
  const { stream, region, near, roofProps, treeLayer } = app;
  const rec = new Map(region.tiles.map((t) => [`${t.t[0]}_${t.t[1]}`, t]));
  const att = [...stream.tiles.values()].filter((t) => t.state === 'attached');
  let wantTrees = 0, wantProps = 0, wantNear = 0, badTile = [];
  for (const t of att) {
    const f = rec.get(t.key)?.files || {};
    const w = { trees: f.trees?.n || 0, props: f.props?.n || 0, near: f.near?.nodes || 0 };
    wantTrees += w.trees; wantProps += w.props; wantNear += w.near;
    const have = { trees: treeLayer ? treeLayer.userData.treeCount(t.key) : 0, props: roofProps?.tiles.get(t.key)?.count || 0, near: near?.tiles.get(t.key)?.cells.length || 0 };
    if (have.trees !== w.trees || have.props !== w.props || have.near !== w.near) badTile.push(`${t.key} trees ${have.trees}/${w.trees} props ${have.props}/${w.props} near ${have.near}/${w.near}`);
  }
  const lit = near ? near.data.reduce((n, v) => n + (v ? 1 : 0), 0) : 0, on = near ? near.cells.filter((c) => c.on).length : 0;
  return { tiles: att.length, all: stream.tiles.size, trees: treeLayer ? treeLayer.userData.treeCount() : 0, props: roofProps?.count || 0, nearCells: near?.cells.length || 0, wantTrees, wantProps, wantNear, badTile, lit, on };
}

export async function streamChecks(app, check) {
  const { stream, player, world, stage } = app;
  const ri = stage.renderer.info;
  const sp = CFG.spawn;
  const s0 = app.__streamSpawn || {};
  check('stream-spawn-ready', s0.ready && s0.ground && s0.city && s0.near === s0.wantNear, `tile ${s0.tile}: city attached + collision before the first frame (${s0.ready}), ground below the bird ${s0.ground}, near cells ${s0.near}/${s0.wantNear}`);

  check('stream-no-new-programs-load-all', !app.__prepNew.length && !(app.store?.lateKeys.length), `loading all ${stream.tiles.size} tiles after the warm-up added programs: ${app.__prepNew.join(' | ') || 'none'}; late materials: ${(app.store?.lateKeys || []).join(',') || 'none'}`);

  { // W1b: near / props / trees / water come from the tile files, never from the v1 globals
    const a = app.assets || {}, w = app.__w1bAll || {};
    const res = performance.getEntriesByType('resource').map((r) => r.name);
    const glob = res.filter((n) => /\/assets\/(near_detail\.glb|trees\.json|roofprops\.json|city\.glb|landmarks\.glb)(\?|$)/.test(n));
    const tileFiles = res.filter((n) => /\/tiles\/[-\d]+_[-\d]+\/(near\.glb|props\.json|trees\.json)/.test(n)).length;
    check('w1b-no-global-files', !glob.length && !a.nearDetail && !a.trees && !a.roofProps, `global files fetched: ${glob.map((n) => n.split('/').pop()).join(',') || 'none'}; per-tile near/props/trees files fetched: ${tileFiles}`);
    check('w1b-counts-per-tile', !w.badTile?.length && w.tiles === w.all, `${w.tiles}/${w.all} tiles attached after ${app.__streamPrepMs} ms; trees ${w.trees}, props ${w.props}, near cells ${w.nearCells} (region.json: ${w.wantTrees} / ${w.wantProps} / ${w.wantNear}); mismatches: ${(w.badTile || []).slice(0, 4).join(' | ') || 'none'}`);
    // v1 totals come from the v1 files themselves, so a rebuild cannot leave a stale number here
    const v1 = {};
    try { v1.trees = (await (await fetch(new URL('../assets/trees.json', import.meta.url))).json()).trees.length; v1.props = (await (await fetch(new URL('../assets/roofprops.json', import.meta.url))).json()).props.length; v1.near = await glbSceneNodes(new URL('../assets/near_detail.glb', import.meta.url)); } catch (e) { v1.err = String(e); }
    // 2026-12-24: tiles are built per tile (D31 street-row trees, clutter-only near cells, per-tile ownership) while v1 keeps the old split build,
    // so stream = region.json totals exactly, and v1 is only a sanity bound (props and near cells within 3 %, trees >= 90 % of v1).
    // Near cells need slack: a 100 m cell can hold one pole's clutter only, so it comes and goes when that pole moves across the border.
    const v1ok = !v1.err && Math.abs(w.props - v1.props) <= 0.03 * v1.props && w.trees >= 0.9 * v1.trees && w.nearCells >= 0.97 * v1.near;
    check('w1b-totals-vs-v1', v1ok && w.trees === w.wantTrees && w.props === w.wantProps && w.nearCells === w.wantNear, `stream ${w.trees} trees, ${w.props} props, ${w.nearCells} near cells (region.json ${w.wantTrees} / ${w.wantProps} / ${w.wantNear}); v1 file totals ${v1.trees} / ${v1.props} / ${v1.near} ${v1.err || ''}`);
    check('w1b-near-lookup', w.lit === w.on, `lookup cells lit ${w.lit} = cells drawn ${w.on} (at the load-all moment)`);
  }

  // back to normal streaming numbers; unload quickly so the test is short
  CFG.stream.collideR = 250; CFG.stream.unloadDelay = 0.4;
  // The unload checks (teleport, near-lookup, leak) need tiles that are out of range. The region is 1.6 x 1.8 km: with the Cao/Tối đa range (1000/1400 m, x 1.25
  // hysteresis) every tile stays in range from anywhere, so these checks use the Thấp range (700 m); the budget check below sets its own limits.
  const range0 = stream.range;
  stream.range = Math.min(stream.range, CFG.stream.range.low);
  const goto = async (x, z) => {
    player.spawn({ x, y: 60, z, yaw: 0 }, 'fly'); player.cooldown = 99;
    let held = false;
    const okReady = await until(() => { held ||= app.streamHeld; return stream.isReady(x, z) && stream.idle(); }, 40000);
    await sleep(400);
    const g = world.groundBelow(x, 100, z, 0, 400);
    return { okReady, held, ground: !!g };
  };
  const settle = async () => { await sleep(1800); await until(() => stream.idle(), 20000); await sleep(600); };

  // Baseline = the spawn reached from the far corner (the same way as the trip back at the end): then the same tiles are attached both times.
  // (Straight from the start the base would also hold tiles that were only kept by the hysteresis band, and a trip there and back never reloads them.)
  await goto(700, -700); await settle();
  await goto(sp.x, sp.z); await settle();
  const grassN = () => (app.grass?.root.children.length || 0) + nearUp(app); // blade chunks + uploaded near cells depend on where the camera was (not a tile leak): left out of the geometry counts
  const ownBase = geoOwners(app.stage.scene, _gpuGeo);
  const base = { geo: ri.memory.geometries - grassN(), tex: ri.memory.textures, progs: ri.programs.length, att: stream.attached(), items: world.items.length, set: [...stream.tiles.values()].filter((t) => t.state === 'attached').map((t) => t.key).sort().join() };
  stream.stats.maxStepMs = 0; stream.stats.maxBvhMs = 0;
  stream.stats.peakGpuMB = +(stream.gpuHeld() / 1048576).toFixed(1); // the load-all above (collideR 1e5) goes over the budget on purpose; the budget checks judge the run after it
  const maxProgs = [], progKeys = app.__progKeys;

  // near-lookup: cells near the camera read 255 in the lookup texture; after their tile is gone the entry reads 0 (a stale 255 would hide painted windows over nothing)
  const nearAt = (c) => app.near.data[(c.iz - app.near.grid[1]) * app.near.grid[2] + (c.ix - app.near.grid[0])];
  const nearOn = app.near ? app.near.cells.filter((c) => c.on) : [];
  const nearIdx = nearOn.map((c) => ({ ix: c.ix, iz: c.iz, tile: c.tile }));
  const nearLit = nearOn.length > 0 && nearOn.every((c) => nearAt(c) === 255);

  // fly (teleport) over 6 tiles in a row: no new shader program, ground below every stop, tile under the bird loaded before it moves again
  const route = [[sp.x, 130], [sp.x - 200, -70], [sp.x - 400, -270], [sp.x - 400, -470], [sp.x - 200, -610], [sp.x, -510]];
  let heldSeen = 0, allReady = true, allGround = true;
  for (const [x, z] of route) {
    const r = await goto(x, z);
    if (r.held) heldSeen++;
    allReady &&= r.okReady; allGround &&= r.ground;
    maxProgs.push(ri.programs.length);
  }
  check('stream-teleport-ground', allReady && allGround, `${route.length} stops, tile ready + ground below at each: ${allReady && allGround}; bird was held while a tile loaded at ${heldSeen} stop(s)`);
  // MirrorShader = the lake mirror: first used when the lake is first seen at q=high, not a tile material
  const fresh = ri.programs.filter((p) => !progKeys.has(progId(p.cacheKey)) && p.name !== 'MirrorShader');
  check('stream-no-new-programs', !fresh.length && (app.store?.lateKeys.length || 0) === 0, `programs ${base.progs} -> ${maxProgs.join(',')} new: ${fresh.map((p) => p.name + ' ' + p.cacheKey.slice(0, 120)).join(' | ') || '-'}; made by: ${(app.__newProg || []).slice(0, 4).join(' | ') || '-'}; materials first seen after warm-up: ${(app.store?.lateKeys || []).join(',') || 'none'}`);
  await settle();
  const far = { geo: ri.memory.geometries - grassN(), att: stream.attached(), items: world.items.length };
  check('stream-unloads-far', far.att < base.att, `attached ${base.att} -> ${far.att} tiles; geometries ${base.geo} -> ${far.geo}; collision items ${base.items} -> ${far.items}`);

  { // W1b: after the tiles were dropped the layers hold only what the attached tiles carry, and removed near cells read 0 in the lookup
    const f = w1bSnapshot(app);
    check('w1b-detach-clears-layers', !f.badTile.length && f.trees === f.wantTrees && f.props === f.wantProps && f.nearCells === f.wantNear && f.lit === f.on,
      `${f.tiles}/${f.all} tiles attached: trees ${f.trees}/${f.wantTrees}, props ${f.props}/${f.wantProps}, near cells ${f.nearCells}/${f.wantNear}, lookup lit ${f.lit} = drawn ${f.on}; tile mismatches: ${f.badTile.slice(0, 3).join(' | ') || 'none'}`);
  }

  { // stream-teleport: 600 m jump with the frame loop running: ground under the bird within 5 s, and every tile that is out of range of the new place gets detached
    const to = { x: sp.x, z: 90 }, from = { x: player.pos.x, z: player.pos.z };
    // phone range for this jump: with 700 m the only tiles out of range after it were far corners, loaded only when they happen to fit the byte budget
    const r700 = stream.range; stream.range = CFG.stream.range.phone;
    const R = stream.range * CFG.stream.hysteresis + 20;
    const old = [...stream.tiles.values()].filter((t) => t.state === 'attached' && distRect(to.x, to.z, t.box) > R);
    player.spawn({ x: to.x, y: 60, z: to.z, yaw: 0 }, 'fly'); player.cooldown = 99;
    const t0 = performance.now();
    const okGround = await until(() => !app.streamHeld && stream.isReady(to.x, to.z) && !!world.groundBelow(to.x, 100, to.z, 0, 400), 20000);
    const ms = Math.round(performance.now() - t0);
    await settle();
    const left = old.filter((t) => t.state !== 'none');
    stream.range = r700;
    check('stream-teleport', okGround && ms <= 5000 && old.length > 0 && !left.length,
      `${Math.round(Math.hypot(to.x - from.x, to.z - from.z))} m jump: ground under the bird after ${ms} ms (limit 5000); ${old.length} tiles were out of range (> ${Math.round(R)} m) of the new place, ${left.length} still loaded${left.length ? ': ' + left.slice(0, 4).map((t) => t.key + ' ' + t.state).join(',') : ''}`);
  }

  { // near-lookup (second half): the cells seen at the start are gone with their tiles (a far corner) and read 0; cells of tiles still there read what they show
    await goto(700, -700); await settle(); // > range x hysteresis from the spawn: its tiles are detached
    const gone = nearIdx.filter((c) => !app.near.cells.some((q) => q.ix === c.ix && q.iz === c.iz));
    const val = (c) => app.near.data[(c.iz - app.near.grid[1]) * app.near.grid[2] + (c.ix - app.near.grid[0])];
    check('near-lookup', nearLit && gone.length > 0 && gone.every((c) => val(c) === 0) && app.near.data.reduce((n, v) => n + (v ? 1 : 0), 0) === app.near.cells.filter((q) => q.on).length,
      `at the start ${nearOn.length} near cells on, all 255: ${nearLit}; later ${gone.length} of them removed with their tile, entries all 0: ${gone.every((c) => val(c) === 0)}; lit entries = cells on`);
  }

  // back to the start: memory returns to the baseline (no leak)
  await goto(sp.x, sp.z); await settle();
  const ownBack = geoOwners(app.stage.scene, _gpuGeo);
  const back = { geo: ri.memory.geometries - grassN(), tex: ri.memory.textures, att: stream.attached(), items: world.items.length, set: [...stream.tiles.values()].filter((t) => t.state === 'attached').map((t) => t.key).sort().join() };
  const within = (a, b) => Math.abs(a - b) <= Math.max(2, b * 0.05);
  const orph = { base: orphans(ownBase), back: orphans(ownBack) };
  // Compared at (nearly) the same attached tile set: both measures are taken at the spawn after coming from the far corner. A tile at the rim of the
  // range may still differ by timing, so the expected geometry count follows the attached-tile count (per-tile average); the true-leak rules stay strict.
  const sameSet = back.set === base.set, expGeo = base.geo + (back.att - base.att) * (base.geo / Math.max(1, base.att));
  // ONE-TIME uploads (2026-12-28, measured: not a leak): the trip above flies past landmarks, bike types and near cells that were never drawn from the spawn, and a
  // geometry that three.js uploaded once stays on the GPU for good (landmark LOD0 levels, shared bike parts, never disposed with a tile). So the first pass
  // 'base -> back' only needs the growth to come from those owners; the leak test proper is the PLATEAU: one more far-corner trip and back, with every one-time
  // upload done by then. A leak (tile geometry not disposed on detach) adds the same amount on every trip and breaks the plateau; one-time uploads do not.
  const oneTime = /_LOD\d(\/|$)|^Bikes(\/|$)|^NearTile_/, grew = Object.entries(geoDiff(ownBase, ownBack, true)).filter(([k, v]) => v > 0 && !oneTime.test(k));
  await goto(700, -700); await settle();
  await goto(sp.x, sp.z); await settle();
  const ownBack2 = geoOwners(app.stage.scene, _gpuGeo);
  const back2 = { geo: ri.memory.geometries - grassN(), tex: ri.memory.textures, att: stream.attached(), items: world.items.length };
  const exp2 = back.geo + (back2.att - back.att) * (back.geo / Math.max(1, back.att)), orph2 = orphans(ownBack2), grow2 = geoDiff(ownBack, ownBack2);
  check('stream-no-leak', Math.abs(back.att - base.att) <= 2 && !grew.length && within(back2.geo, exp2) && within(back.tex, base.tex) && within(back2.tex, back.tex) && within(back.items, base.items) && within(back2.items, back.items) && orph.back <= orph.base && orph2 <= orph.back,
    `geometries ${base.geo} -> ${far.geo} -> ${back.geo} (first pass, spawn reached from the far corner at ${base.att} -> ${back.att} tiles, same set: ${sameSet}) -> ${back2.geo} (plateau: a second far-corner trip, expected ${exp2.toFixed(0)} at ${back2.att} tiles); textures ${base.tex} -> ${back.tex} -> ${back2.tex}; collision items ${base.items} -> ${far.items} -> ${back.items} -> ${back2.items}; uploaded geometries out of the scene (leaked) ${orph.base} -> ${orph.back} -> ${orph2}; first-pass growth by owner (one-time uploads only: landmark LOD levels / bikes / near cells; any other owner growing fails): ${geoDiff(ownBase, ownBack) || 'none'}${grew.length ? ' | UNEXPECTED: ' + grew.map(([k, v]) => k + ' +' + v).join(', ') : ''}; second trip growth by owner: ${grow2 || 'none'}`);
  const slow = stream.log.filter((l) => l.ms > 100);
  check('stream-attach-steps', stream.stats.maxStepMs < 60 && stream.stats.maxBvhMs < 60, `longest attach step ${stream.stats.maxStepMs.toFixed(1)} ms, longest BVH build ${stream.stats.maxBvhMs.toFixed(1)} ms, tiles whose attach took >100 ms in total: ${slow.length} (of ${stream.log.length}); info ${JSON.stringify(stream.info())}`);
  const gpu = stream.gpuLoaded() / 1048576;
  check('stream-budget', gpu <= stream.budget / 1048576 && stream.stats.peakGpuMB <= stream.budget / 1048576 * 1.15, `loaded ${gpu.toFixed(0)} MB (estimate) <= budget ${(stream.budget / 1048576).toFixed(0)} MB; peak over the run ${stream.stats.peakGpuMB} MB`);
  // W1b: fly across tile borders for real (frame loop running): no frame over 100 ms while tiles (city + near + props + trees + grass) attach
  CFG.stream.unloadDelay = 4;
  {
    await goto(sp.x + 100, -140); await settle();
    player.spawn({ x: sp.x + 100, y: 40, z: -140, yaw: 0 }, 'fly'); player.cooldown = 99;
    await sleep(500);
    app.perfReset();
    app.input.keys.add('KeyW');
    const t0 = performance.now();
    while (performance.now() - t0 < 9000) await sleep(100);
    app.input.keys.clear();
    const p = app.perfRead();
    check('w1b-no-hitch-crossing-tiles', p.maxMs < 100, `flew ${Math.round(Math.abs(player.pos.z + 140))} m north over ${Math.round(Math.abs(player.pos.z + 140) / 200 * 10) / 10} tile(s), max frame ${p.maxMs} ms, p95 ${p.p95Ms} ms, ${p.frames} frames; spikes >50 ms: ${p.spikes.map((q) => q.ms).join(',') || 'none'}; longest attach slice ${stream.stats.maxStepMs.toFixed(1)} ms`);
  }

  stream.range = range0;
  await budgetCheck(app, check, goto, settle);
  boundMaskCheck(app, check);
  regionPickerCheck(app, check);
}


// budget: the byte budget is per quality (Thấp smaller than Cao), the whole run stayed inside it, and over budget the tiles outside the needed ring go
// (least recently needed first) while the ring itself stays: the tile under the bird and the ones within collideR keep their collision.
async function budgetCheck(app, check, goto, settle) {
  const { stream, player } = app, B = CFG.stream.budgetMB;
  const MB = 1048576, b0 = stream.budget, sp = CFG.spawn;
  const perQ = B.low < B.high && B.high < B.max && B.phone < B.low;
  await goto(sp.x, sp.z); await settle();
  const before = stream.gpuHeld() / MB, att0 = stream.attached(), ev0 = stream.stats.evicted;
  // a tight budget: fly to a far corner; what stays loaded must fit unless it is the needed ring
  const tight = Math.max(30, Math.round(before * 0.45));
  stream.setBudgetMB(tight);
  const g = await goto(sp.x - 400, -470); await settle();
  const ring = [...stream.tiles.values()].filter((t) => t.want || t.pinned || t.needCol);
  const ringOk = ring.every((t) => t.state === 'attached' && (t.colDone || !t.needCol));
  const ringMB = ring.reduce((n, t) => n + t.gpu, 0) / MB, held = stream.gpuHeld() / MB;
  const evicted = stream.stats.evicted - ev0;
  stream.setBudgetMB(b0 / MB);
  await goto(sp.x, sp.z); await settle();
  check('budget', perQ && g.okReady && ringOk && held <= Math.max(tight, ringMB) + 0.5 && evicted > 0 && stream.stats.peakGpuMB <= b0 / MB * 1.15,
    `budgets MB phone ${B.phone} < low ${B.low} < high ${B.high} < max ${B.max}: ${perQ}; with ${tight} MB (was holding ${before.toFixed(0)} MB / ${att0} tiles) at a far corner: holding ${held.toFixed(0)} MB, needed ring ${ring.length} tiles ${ringMB.toFixed(0)} MB all attached with collision ${ringOk}, ${evicted} tiles evicted; peak with the normal budget ${stream.stats.peakGpuMB} MB <= ${(b0 / MB * 1.15).toFixed(0)}`);
}

// bound-mask: the flying area is the built tiles. The region is a rectangle, so an L shape is made up: the notch (tile 1,1) is the unbuilt one.
function boundMaskCheck(app, check) {
  const { player } = app;
  const T = 200, I = CFG.bounds.inset;
  const L = new TileMaskBounds([{ t: [0, 0] }, { t: [1, 0] }, { t: [0, 1] }], T, I);
  const rect = new RectBounds({ x0: L.x0, x1: L.x1, z0: L.z0, z1: L.z1 });
  // distances: the concave corner (200, 200) is the nearest edge for (150, 150) (the bounding rectangle says 90 m, the notch 11 m), and a corner of the L is rounded (inset from the tile)
  const dCorner = L.dist(150, 150), dFar = L.dist(100, 100), dEdge = L.dist(100, 380), dOut = L.dist(300, 300);
  const distOk = Math.abs(dCorner - (Math.hypot(50, 50) - I)) < 1e-6 && rect.dist(150, 150) > dCorner + 50 && Math.abs(dFar - (100 - I)) < 1e-6 && Math.abs(dEdge - (400 - 380 - I)) < 1e-6 && dOut < -I + 1e-6;
  // the real region (a rectangle of built tiles): mask = rectangle away from the corners
  const real = player.bounds, isMask = real instanceof TileMaskBounds;
  let sameAsRect = isMask;
  if (isMask) for (const [x, z] of [[real.x1 - 20, 0], [real.x0 + 30, 100], [100, real.z1 - 25], [-300, real.z0 + 10], [0, 330]]) { const m = real.dist(x, z), r = new RectBounds(real).dist(x, z); sameAsRect &&= r > 150 ? m > 100 : Math.abs(m - r) < 1e-6; } // far from the edge the mask has nothing to report
  // pushed in: a bird inside the notch tile is moved out; a bird flying at the concave corner never gets closer than the inset
  const q = { x: 300, z: 300 };
  L.clamp(q);
  const clampOk = L.dist(q.x, q.z) > -1e-6;
  const sv = player.bounds;
  player.setBounds(L);
  const DT = 1 / 60, keys = app.input.keys;
  let minD = 1e9, pressed = false, maxD = -1e9;
  player.spawn({ x: 140, y: 110, z: 40, yaw: -3 * Math.PI / 4 }, 'fly'); player.cooldown = 99; // toward +x +z = the notch
  keys.clear(); keys.add('KeyW');
  for (let i = 0; i < 900; i++) { player.update(DT); const d = player.edgeDistOf(player.pos.x, player.pos.z); minD = Math.min(minD, d); if (player.edgePress) pressed = true; if (i > 600) maxD = Math.max(maxD, d); }
  const endD = player.edgeDistOf(player.pos.x, player.pos.z);
  keys.clear();
  player.spawn({ x: 300, y: 110, z: 300, yaw: 0 }, 'fly'); player.cooldown = 99; player.update(DT);
  const pushedOut = player.edgeDistOf(player.pos.x, player.pos.z) > -1e-6;
  player.setBounds(sv);
  check('bound-mask', distOk && sameAsRect && clampOk && minD > -1e-3 && pressed && endD < 15 && pushedOut,
    `L mask: dist at the notch corner ${dCorner.toFixed(1)} m (bbox rectangle ${rect.dist(150, 150).toFixed(0)}), inside the notch ${dOut.toFixed(0)}; ${isMask ? 'region mask = rectangle at 5 points' : 'bounds are not a mask'}: ${sameAsRect}; flew 15 s at the corner: closest ${minD.toFixed(2)} m (>= 0), settled ${endD.toFixed(1)} m, hint ${pressed}; bird placed in the notch is pushed out: ${pushedOut}`);
  const sp = CFG.spawn; player.spawn(sp);
}

// region-picker: the start screen lists the manifest's regions (one region = the name only); a start point per region; picking calls the handlers.
function regionPickerCheck(app, check) {
  const { ui } = app;
  const man = (app.assets?.manifest?.regions || []).map((r) => r.id);
  const rows = (sel) => [...document.querySelectorAll(sel + ' button')].map((b) => b.dataset.r || b.dataset.s);
  const shown = !document.getElementById('regionrow').hidden;
  const real = rows('[data-regions]');
  const nameShown = document.getElementById('region').textContent === app.region.name;
  const oneOk = man.length > 1 ? JSON.stringify(real) === JSON.stringify(man) : !shown && real.length === 0;
  const sp0 = app.region.spawns?.[0], spOk = !sp0 || (app.curSpawn().x === sp0.x && app.curSpawn().z === sp0.z);
  // several regions (made up): buttons in manifest order, the current one marked, a click reports the id
  const got = [], gotSp = [];
  const oR = ui.onRegion, oS = ui.onSpawn;
  ui.onRegion = (id) => got.push(id); ui.onSpawn = (id) => gotSp.push(id);
  ui.setRegions([{ id: 'a', name: 'A' }, { id: 'b', name: 'B' }, { id: 'c', name: 'C' }], 'b');
  const b3 = rows('[data-regions]'), on = [...document.querySelectorAll('[data-regions] button.on')].map((b) => b.dataset.r), vis3 = !document.getElementById('regionrow').hidden;
  document.querySelector('[data-regions] button[data-r="c"]').click();
  ui.setSpawns([{ id: 's1', name: 'S1' }, { id: 's2', name: 'S2' }], 's1');
  const sp2 = rows('[data-spawns]'), visSp = !document.getElementById('spawnrow').hidden;
  document.querySelector('[data-spawns] button[data-s="s2"]').click();
  ui.setSpawns([{ id: 's1', name: 'S1' }], 's1');
  const oneSpawnHidden = document.getElementById('spawnrow').hidden;
  // back to the real ones
  ui.onRegion = oR; ui.onSpawn = oS;
  ui.setRegions(man.map((id) => ({ id, name: (app.assets.manifest.regions.find((r) => r.id === id) || {}).name || id })), app.region.id);
  ui.setSpawns((app.region.spawns || []).map((s) => ({ id: s.id, name: s.name })), (app.curSpawn && app.region.spawns?.[0]?.id) || null);
  let stored = 'n/a';
  try { stored = localStorage.getItem('phieudu.region'); } catch (e) { stored = 'blocked'; }
  check('region-picker', app.streamOn && man.includes(app.region.id) && oneOk && nameShown && spOk && JSON.stringify(b3) === '["a","b","c"]' && JSON.stringify(on) === '["b"]' && vis3 && got.join() === 'c'
    && JSON.stringify(sp2) === '["s1","s2"]' && visSp && gotSp.join() === 's2' && oneSpawnHidden,
    `manifest regions [${man}], buttons [${real}] row shown ${shown} (one region: name only), name line "${document.getElementById('region').textContent}", start point = region.spawns[0]: ${spOk}; made-up 3 regions -> [${b3}] current [${on}] click -> [${got}]; 2 start points -> [${sp2}] click -> [${gotSp}], 1 start point hides the row ${oneSpawnHidden}; saved region ${stored}`);
}

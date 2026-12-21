// D18 selftest group for ?stream=1 (hooked from selftest.js). streamPrepare() runs first: it loads collision for every tile so the
// old checks (which assume the whole city is collidable) see the same world as v1. streamChecks() runs last and exercises load / unload / teleport.
import * as THREE from 'three';
import { CFG } from './config.js';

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
const geoDiff = (a, b) => { const d = {}; for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) { const v = (b[k] || 0) - (a[k] || 0); if (v) d[k] = v; } return Object.entries(d).sort((x, y) => Math.abs(y[1]) - Math.abs(x[1])).slice(0, 12).map(([k, v]) => `${k} ${v > 0 ? '+' : ''}${v}`).join(', '); };

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const until = async (fn, ms = 30000) => { const t0 = performance.now(); while (performance.now() - t0 < ms) { if (fn()) return true; await sleep(40); } return false; };

export async function streamPrepare(app) {
  const { stream, player, world } = app;
  const sp = { x: player.pos.x, z: player.pos.z };
  app.__progKeys = new Set(app.stage.renderer.info.programs.map((p) => p.cacheKey)); // programs after the warm-up, before any streaming beyond the spawn ring
  app.__streamSpawn = { ready: stream.isReady(sp.x, sp.z), ground: !!world.groundBelow(sp.x, player.pos.y + 1, sp.z, 0, 80), tile: stream.tileAt(sp.x, sp.z)?.key };
  CFG.stream.collideR = 1e5; // every tile collides: the world the old checks were written for
  const t0 = performance.now();
  await until(() => stream.idle() && [...stream.tiles.values()].every((t) => !t.needCol || t.colDone || t.state === 'error'), 60000);
  await sleep(600);
  app.__streamPrepMs = Math.round(performance.now() - t0);
  app.__w1bAll = w1bSnapshot(app); // every tile attached: the per-tile layers must add up to the v1 globals
  const keys = app.stage.renderer.info.programs.map((p) => p.cacheKey);
  app.__prepNew = app.stage.renderer.info.programs.filter((p) => !app.__progKeys.has(p.cacheKey)).map((p) => p.name + ' ' + p.cacheKey.slice(0, 90));
  app.__progKeys = new Set(keys);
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
  check('stream-spawn-ready', s0.ready && s0.ground, `tile ${s0.tile} attached + collision before the first frame; ground below the bird: ${s0.ground}`);

  check('stream-no-new-programs-load-all', !app.__prepNew.length && !(app.store?.lateKeys.length), `loading all ${stream.tiles.size} tiles after the warm-up added programs: ${app.__prepNew.join(' | ') || 'none'}; late materials: ${(app.store?.lateKeys || []).join(',') || 'none'}`);

  { // W1b: near / props / trees / water come from the tile files, never from the v1 globals
    const a = app.assets || {}, w = app.__w1bAll || {};
    const res = performance.getEntriesByType('resource').map((r) => r.name);
    const glob = res.filter((n) => /\/assets\/(near_detail\.glb|trees\.json|roofprops\.json|city\.glb|landmarks\.glb)(\?|$)/.test(n));
    const tileFiles = res.filter((n) => /\/tiles\/[-\d]+_[-\d]+\/(near\.glb|props\.json|trees\.json)/.test(n)).length;
    check('w1b-no-global-files', !glob.length && !a.nearDetail && !a.trees && !a.roofProps, `global files fetched: ${glob.map((n) => n.split('/').pop()).join(',') || 'none'}; per-tile near/props/trees files fetched: ${tileFiles}`);
    check('w1b-counts-per-tile', !w.badTile?.length && w.tiles === w.all, `${w.tiles}/${w.all} tiles attached; trees ${w.trees}, props ${w.props}, near cells ${w.nearCells} (region.json: ${w.wantTrees} / ${w.wantProps} / ${w.wantNear}); mismatches: ${(w.badTile || []).slice(0, 4).join(' | ') || 'none'}`);
    check('w1b-totals-vs-v1', w.trees === 1012 && w.props === 13848 && w.nearCells === 234, `stream ${w.trees} trees, ${w.props} props, ${w.nearCells} near cells; v1 file totals 1012 / 13848 / 234`);
    check('w1b-near-lookup', w.lit === w.on, `lookup cells lit ${w.lit} = cells drawn ${w.on} (at the load-all moment)`);
  }

  // back to normal streaming numbers; unload quickly so the test is short
  CFG.stream.collideR = 250; CFG.stream.unloadDelay = 0.4;
  const goto = async (x, z) => {
    player.spawn({ x, y: 60, z, yaw: 0 }, 'fly'); player.cooldown = 99;
    let held = false;
    const okReady = await until(() => { held ||= app.streamHeld; return stream.isReady(x, z) && stream.idle(); }, 40000);
    await sleep(400);
    const g = world.groundBelow(x, 100, z, 0, 400);
    return { okReady, held, ground: !!g };
  };
  const settle = async () => { await sleep(1800); await until(() => stream.idle(), 20000); await sleep(600); };

  await goto(sp.x, sp.z); await settle();
  const grassN = () => (app.grass?.root.children.length || 0) + nearUp(app); // blade chunks + uploaded near cells depend on where the camera was (not a tile leak): left out of the geometry counts
  const ownBase = geoOwners(app.stage.scene, _gpuGeo);
  const base = { geo: ri.memory.geometries - grassN(), tex: ri.memory.textures, progs: ri.programs.length, att: stream.attached(), items: world.items.length };
  stream.stats.maxStepMs = 0; stream.stats.maxBvhMs = 0;
  const maxProgs = [], progKeys = app.__progKeys;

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
  const fresh = ri.programs.filter((p) => !progKeys.has(p.cacheKey) && p.name !== 'MirrorShader');
  check('stream-no-new-programs', !fresh.length && (app.store?.lateKeys.length || 0) === 0, `programs ${base.progs} -> ${maxProgs.join(',')} new: ${fresh.map((p) => p.name + ' ' + p.cacheKey.slice(0, 400)).join(' | ') || '-'}; materials first seen after warm-up: ${(app.store?.lateKeys || []).join(',') || 'none'}`);
  await settle();
  const far = { geo: ri.memory.geometries - grassN(), att: stream.attached(), items: world.items.length };
  check('stream-unloads-far', far.att < base.att, `attached ${base.att} -> ${far.att} tiles; geometries ${base.geo} -> ${far.geo}; collision items ${base.items} -> ${far.items}`);

  { // W1b: after the tiles were dropped the layers hold only what the attached tiles carry, and removed near cells read 0 in the lookup
    const f = w1bSnapshot(app);
    check('w1b-detach-clears-layers', !f.badTile.length && f.trees === f.wantTrees && f.props === f.wantProps && f.nearCells === f.wantNear && f.lit === f.on,
      `${f.tiles}/${f.all} tiles attached: trees ${f.trees}/${f.wantTrees}, props ${f.props}/${f.wantProps}, near cells ${f.nearCells}/${f.wantNear}, lookup lit ${f.lit} = drawn ${f.on}; tile mismatches: ${f.badTile.slice(0, 3).join(' | ') || 'none'}`);
  }

  // back to the start: memory returns to the baseline (no leak)
  await goto(sp.x, sp.z); await settle();
  const ownBack = geoOwners(app.stage.scene, _gpuGeo);
  const back = { geo: ri.memory.geometries - grassN(), tex: ri.memory.textures, att: stream.attached(), items: world.items.length };
  const within = (a, b) => Math.abs(a - b) <= Math.max(2, b * 0.05);
  const orph = { base: orphans(ownBase), back: orphans(ownBack) };
  check('stream-no-leak', within(back.geo, base.geo) && within(back.tex, base.tex) && within(back.items, base.items) && orph.back <= orph.base,
    `geometries ${base.geo} -> ${far.geo} -> ${back.geo}; textures ${base.tex} -> ${back.tex}; collision items ${base.items} -> ${far.items} -> ${back.items}; tiles ${base.att} -> ${back.att}; uploaded geometries out of the scene (leaked) ${orph.base} -> ${orph.back}; uploaded by owner, back - base: ${geoDiff(ownBase, ownBack) || 'none'}`);
  const slow = stream.log.filter((l) => l.ms > 100);
  check('stream-attach-steps', stream.stats.maxStepMs < 60 && stream.stats.maxBvhMs < 60, `longest attach step ${stream.stats.maxStepMs.toFixed(1)} ms, longest BVH build ${stream.stats.maxBvhMs.toFixed(1)} ms, tiles whose attach took >100 ms in total: ${slow.length} (of ${stream.log.length}); info ${JSON.stringify(stream.info())}`);
  const gpu = stream.gpuLoaded() / 1048576;
  check('stream-budget', gpu <= stream.budget / 1048576, `loaded ${gpu.toFixed(0)} MB (estimate) <= budget ${(stream.budget / 1048576).toFixed(0)} MB`);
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
}

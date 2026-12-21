// D18 selftest group for ?stream=1 (hooked from selftest.js). streamPrepare() runs first: it loads collision for every tile so the
// old checks (which assume the whole city is collidable) see the same world as v1. streamChecks() runs last and exercises load / unload / teleport.
import { CFG } from './config.js';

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
  const keys = app.stage.renderer.info.programs.map((p) => p.cacheKey);
  app.__prepNew = app.stage.renderer.info.programs.filter((p) => !app.__progKeys.has(p.cacheKey)).map((p) => p.name + ' ' + p.cacheKey.slice(0, 90));
  app.__progKeys = new Set(keys);
}

export async function streamChecks(app, check) {
  const { stream, player, world, stage } = app;
  const ri = stage.renderer.info;
  const sp = CFG.spawn;
  const s0 = app.__streamSpawn || {};
  check('stream-spawn-ready', s0.ready && s0.ground, `tile ${s0.tile} attached + collision before the first frame; ground below the bird: ${s0.ground}`);

  check('stream-no-new-programs-load-all', !app.__prepNew.length && !(app.store?.lateKeys.length), `loading all ${stream.tiles.size} tiles after the warm-up added programs: ${app.__prepNew.join(' | ') || 'none'}; late materials: ${(app.store?.lateKeys || []).join(',') || 'none'}`);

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
  const base = { geo: ri.memory.geometries, tex: ri.memory.textures, progs: ri.programs.length, att: stream.attached(), items: world.items.length };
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
  check('stream-no-new-programs', !fresh.length && (app.store?.lateKeys.length || 0) === 0, `programs ${base.progs} -> ${maxProgs.join(',')} new: ${fresh.map((p) => p.name + ' ' + p.cacheKey.slice(0, 90)).join(' | ') || '-'}; materials first seen after warm-up: ${(app.store?.lateKeys || []).join(',') || 'none'}`);
  await settle();
  const far = { geo: ri.memory.geometries, att: stream.attached(), items: world.items.length };
  check('stream-unloads-far', far.att < base.att, `attached ${base.att} -> ${far.att} tiles; geometries ${base.geo} -> ${far.geo}; collision items ${base.items} -> ${far.items}`);

  // back to the start: memory returns to the baseline (no leak)
  await goto(sp.x, sp.z); await settle();
  const back = { geo: ri.memory.geometries, tex: ri.memory.textures, att: stream.attached(), items: world.items.length };
  const within = (a, b) => Math.abs(a - b) <= Math.max(2, b * 0.05);
  check('stream-no-leak', within(back.geo, base.geo) && within(back.tex, base.tex) && within(back.items, base.items),
    `geometries ${base.geo} -> ${far.geo} -> ${back.geo}; textures ${base.tex} -> ${back.tex}; collision items ${base.items} -> ${far.items} -> ${back.items}; tiles ${base.att} -> ${back.att}`);
  const slow = stream.log.filter((l) => l.ms > 100);
  check('stream-attach-steps', stream.stats.maxStepMs < 60 && stream.stats.maxBvhMs < 60, `longest attach step ${stream.stats.maxStepMs.toFixed(1)} ms, longest BVH build ${stream.stats.maxBvhMs.toFixed(1)} ms, tiles whose attach took >100 ms in total: ${slow.length} (of ${stream.log.length}); info ${JSON.stringify(stream.info())}`);
  const gpu = stream.gpuLoaded() / 1048576;
  check('stream-budget', gpu <= stream.budget / 1048576, `loaded ${gpu.toFixed(0)} MB (estimate) <= budget ${(stream.budget / 1048576).toFixed(0)} MB`);
  CFG.stream.unloadDelay = 4;
}

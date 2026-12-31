// In-page half of the flybot auditor (tools/flybot.mjs imports it into the running game). Doc: _docs/flybot_page.js.md
// It stops the game's own loop and drives player / stream / render by hand, so every check runs on what the game really loaded.
import * as THREE from 'three';
import { World } from '../src/world.js';
import { CFG } from '../src/config.js';
import { classify, noCollider } from './flybot_kinds.mjs';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const rnd = (v, k = 2) => (v === null || v === undefined ? v : +Number(v).toFixed(k));
const UP = V(0, 1, 0), DOWN = V(0, -1, 0);
const GROUND_RE = /^(Ground|Embankment)/;
const GROUND_MAT = /M_(asphalt|pavement|grass|stone|ground|road)/i;
const matName = (m) => (Array.isArray(m.material) ? m.material[0] : m.material)?.name || '';
const label = (m) => (m ? `${m.name}${matName(m) && !m.name.includes(matName(m)) ? ' [' + matName(m) + ']' : ''}` : '?');

let A = null, C = null; // app, config

export async function init(cfg) {
  A = window.__app; C = cfg;
  A.stage.renderer.setAnimationLoop(null); // the flybot renders by hand from here on
  A.input.keys.clear();
  C.roadsFlat = [];
  for (const r of cfg.roads) {
    for (let i = 0; i + 1 < r.pts.length; i++) {
      const [ax, az] = r.pts[i], [bx, bz] = r.pts[i + 1], L = Math.hypot(bx - ax, bz - az);
      if (L > 1e-3) C.roadsFlat.push({ ax, az, bx, bz, L, ux: (bx - ax) / L, uz: (bz - az) / L, hw: r.hw, id: r.id, name: r.name });
    }
  }
  ghostCheck();
  return { ok: true, ghosts: C.ghosts.length, gpu: A.glRenderer, q: A.stage.quality, stream: !!A.stream, tiles: A.stream ? [...A.stream.tiles.keys()] : [], size: [A.stage.renderer.domElement.width, A.stage.renderer.domElement.height] };
}

// Collision meshes that are not drawn where they collide: a mesh with InstancedBufferGeometry is drawn at its instances, but
// World raycasts / collides the bare template, so it stands invisible at the model origin. Reported once, then removed so
// that the other checks only see real geometry.
function ghostCheck() {
  C.ghosts = [];
  const bad = A.world.items.filter((it) => it.mesh.geometry.isInstancedBufferGeometry);
  if (!bad.length) return;
  const box = new THREE.Box3();
  for (const it of bad) box.union(it.box);
  const c = box.getCenter(V());
  // evidence: fly straight at it with the game's own controller
  const p = A.player, I = A.input, dir = V(1, 0, 0), start = V(box.min.x - 4, 3, c.z);
  p.spawn({ x: start.x, y: start.y - p.P.off, z: start.z, yaw: -Math.PI / 2 }, 'fly');
  p.aimPitch = CFG.fly.levelPitch; p.cooldown = 1e9;
  I.keys.clear(); I.keys.add('KeyW');
  for (let i = 0; i < 110; i++) p.update(1 / 60);
  I.keys.clear();
  const went = p.pos.x - start.x, blocked = p.pos.x < box.max.x - 0.5 && Math.abs(p.speed) < 2;
  const names = [...new Set(bad.map((it) => it.mesh.name))];
  mkIssue(C.ghosts, 'ghost-collider', 92, V(c.x, 3, c.z), { meshes: bad.length, box: [box.min.toArray().map((v) => rnd(v, 1)), box.max.toArray().map((v) => rnd(v, 1))], pushWentM: rnd(went, 1), pushBlocked: blocked },
    `${bad.length} tree template meshes (${names.slice(0, 3).join(', ')}...) are registered as colliders at the model origin: invisible obstacle${blocked ? ', stops the bird' : ''}`, { mesh: names[0], wide: true });
  A.world.tiles.set('__flybot_ghost', new Set(bad));
  A.world.removeTile('__flybot_ghost');
}

// ---------------------------------------------------------------- frames
const center = V(); // shadow centre
function frame(dt = 1 / 60, unlimited = false) {
  const st = A.stage, cam = st.camera;
  A.lake?.update(dt);
  A.stream?.update(cam, A.player.pos, dt, unlimited);
  A.near?.update(cam); A.roofProps?.update(cam); A.bikes?.update(cam);
  A.grass?.update(cam, dt);
  st.updateShadow(center.copy(A.player.pos), A.player.pos.y);
  st.render();
}
const raf = () => new Promise((r) => requestAnimationFrame(r));
async function frames(n) { for (let i = 0; i < n; i++) { await raf(); frame(); } }

// Run the stream until everything wanted here is attached (or time out).
async function settle(maxMs) {
  const t0 = performance.now();
  if (!A.stream) { for (let i = 0; i < 3; i++) frame(1 / 60, true); return { ok: true, s: 0 }; }
  let calm = 0;
  while (performance.now() - t0 < maxMs) {
    A.stream.update(A.stage.camera, A.player.pos, 0.05, true);
    const waiting = A.stream.queue.some((t) => t.state === 'none');
    if (A.stream.idle() && !waiting && A.stream.isReady(A.player.pos.x, A.player.pos.z)) calm++; else calm = 0;
    if (calm >= 6) break;
    await sleep(30);
  }
  return { ok: calm >= 6, s: rnd((performance.now() - t0) / 1000, 1) };
}

// ---------------------------------------------------------------- geometry helpers
let vis = null, visGeos = [], groundMeshes = null; // visual-only meshes of the current tile (not in the collision world)
const _box = new THREE.Box3();

function worldBox(m) {
  const g = m.geometry;
  if (!g.boundingBox) g.computeBoundingBox();
  m.updateWorldMatrix(true, false);
  return _box.copy(g.boundingBox).applyMatrix4(m.matrixWorld);
}
const hitsRect = (b, r, pad) => b.max.x > r[0] - pad && b.min.x < r[2] + pad && b.max.z > r[1] - pad && b.min.z < r[3] + pad;

function gatherVisual(rect) {
  disposeVisual();
  vis = new World();
  const known = new Set(A.world.meshes);
  const add = (m) => {
    if (!m.isMesh || m.isInstancedMesh || m.isSkinnedMesh || known.has(m) || m.userData.renderOnly) return; // renderOnly = drawn copies (merged draws, landmark LOD1)
    const p = m.geometry?.attributes?.position;
    if (!p || p.count < 3) return;
    if (/^(Primer|water|Lake|Grass|EdgeSkirt|Tree)/i.test(m.name)) return;
    if (!hitsRect(worldBox(m), rect, 45)) return;
    known.add(m);
    if (!m.geometry.boundsTree) { m.geometry.computeBoundsTree({ indirect: true, maxLeafSize: 12 }); visGeos.push(m.geometry); } // indirect: leave the index (draw ranges) alone
    vis.addMesh(m);
  };
  if (A.stream) for (const t of A.stream.tiles.values()) { if (t.state === 'attached' && hitsRect({ min: V(t.box[0], 0, t.box[1]), max: V(t.box[2], 0, t.box[3]) }, rect, 45)) t.other.forEach((o) => o.traverse(add)); }
  A.near?.root.traverse(add);
  A.stage.scene.getObjectByName('Scenery')?.traverse((o) => { if (!/^Tree/.test(o.parent?.name || '')) add(o); });
}
function disposeVisual() {
  for (const g of visGeos) { g.disposeBoundsTree?.(); }
  visGeos = []; vis = null;
}

// first hit on collision + visual geometry
function ray(o, d, far) {
  const a = A.world.raycast(o, d, far);
  const ha = a && { distance: a.distance, point: a.point.clone(), normal: a.normal.clone(), mesh: a.mesh, col: true };
  const b = vis?.raycast(o, d, ha ? ha.distance : far);
  if (b && (!ha || b.distance < ha.distance)) return { distance: b.distance, point: b.point.clone(), normal: b.normal.clone(), mesh: b.mesh, col: false };
  return ha;
}

// Nearest surface seen from inside: rays on the collision meshes with both sides, counting back faces.
const _lr = new THREE.Ray(), _m3 = new THREE.Matrix3(), _inv = new THREE.Matrix4();
const INSIDE_DIRS = [V(1, 0, 0), V(-1, 0, 0), V(0, 0, 1), V(0, 0, -1), V(0, 1, 0), V(0.707, 0.707, 0), V(0, 0.707, 0.707), V(-0.707, 0.707, 0), V(0, 0.707, -0.707)];
function insideTest(p, far = 25) {
  const items = A.world.items.filter((it) => p.x > it.box.min.x - far && p.x < it.box.max.x + far && p.z > it.box.min.z - far && p.z < it.box.max.z + far && p.y < it.box.max.y + 1);
  let back = 0, mesh = null, nearest = Infinity;
  for (const d of INSIDE_DIRS) {
    let best = null;
    for (const it of items) {
      _inv.copy(it.inv);
      _lr.origin.copy(p); _lr.direction.copy(d); _lr.applyMatrix4(_inv);
      const h = it.mesh.geometry.boundsTree?.raycastFirst(_lr, THREE.DoubleSide);
      if (!h) continue;
      const dist = h.distance * it.scale;
      if (dist <= far && (!best || dist < best.dist)) best = { dist, n: h.face.normal, it };
    }
    if (!best) continue;
    const n = V().copy(best.n).applyMatrix3(_m3.getNormalMatrix(best.it.mesh.matrixWorld)).normalize();
    if (n.dot(d) > 0.05) { back++; if (best.dist < nearest) { nearest = best.dist; mesh = best.it.mesh; } }
  }
  return { inside: back >= 7, back, mesh };
}

// ---------------------------------------------------------------- roads
function segsIn(rect, pad = 20) {
  return C.roadsFlat.filter((s) => Math.max(s.ax, s.bx) > rect[0] - pad && Math.min(s.ax, s.bx) < rect[2] + pad && Math.max(s.az, s.bz) > rect[1] - pad && Math.min(s.az, s.bz) < rect[3] + pad);
}
function segDist(s, x, z) {
  const t = Math.max(0, Math.min(s.L, (x - s.ax) * s.ux + (z - s.az) * s.uz));
  const qx = s.ax + s.ux * t, qz = s.az + s.uz * t;
  return { d: Math.hypot(x - qx, z - qz), qx, qz };
}
// signed distance to the nearest carriageway edge (< 0 = on the asphalt); a median between two one-way ways is not road (pipeline/roadmask.py)
function roadEdge(segs, x, z) {
  let best = 99, bs = null, bq = null;
  const cand = [];
  for (const s of segs) {
    const q = segDist(s, x, z), e = q.d - s.hw;
    if (e < 3) cand.push([e, s, q]);
    if (e < best) { best = e; bs = s; bq = q; }
  }
  if (best < 0) {
    for (const [, s, q] of cand) {
      if (s.id !== bs.id && Math.abs(s.ux * bs.ux + s.uz * bs.uz) > 0.85 && (bq.qx - x) * (q.qx - x) + (bq.qz - z) * (q.qz - z) < 0) return { e: 0.01, s: bs };
    }
  }
  return { e: best, s: bs };
}
// road points of a rect, every `step` metres of centre line
function roadPoints(rect, step) {
  const out = [];
  for (const s of segsIn(rect, 0)) {
    for (let t = (step / 2) % Math.max(step, 0.1); t < s.L; t += step) {
      const x = s.ax + s.ux * t, z = s.az + s.uz * t;
      if (x >= rect[0] + 1 && x < rect[2] - 1 && z >= rect[1] + 1 && z < rect[3] - 1) out.push({ x, z, ux: s.ux, uz: s.uz, hw: s.hw, name: s.name, id: s.id });
    }
  }
  return out;
}

// ground height = the ground meshes only (a ray from above would land on roofs and objects)
function collectGround(rect) {
  groundMeshes = new World();
  for (const it of A.world.items) {
    if (!hitsRect(it.box, rect, 30)) continue;
    if (GROUND_RE.test(it.mesh.name) || GROUND_MAT.test(matName(it.mesh))) groundMeshes.addMesh(it.mesh);
  }
}
function groundHit(x, z) {
  const h = groundMeshes.raycast(V(x, 40, z), DOWN, 60);
  return h ? { y: 40 - h.distance, asphalt: /asphalt|road/i.test(matName(h.mesh)) } : null;
}
function groundAt(x, z) { return groundHit(x, z)?.y ?? null; }

// ---------------------------------------------------------------- issues
function mkIssue(list, kind, severity, p, metric, note, extra = {}) {
  list.push(classify({ kind, severity: Math.round(Math.max(1, Math.min(100, severity))), x: rnd(p.x), y: rnd(p.y), z: rnd(p.z), metric, note, ...extra }));
}
function dedupe(list, radius = 7) {
  list.sort((a, b) => b.severity - a.severity);
  const out = [];
  for (const i of list) {
    const same = out.find((o) => o.kind === i.kind && Math.hypot(o.x - i.x, o.z - i.z) < radius && Math.abs(o.y - i.y) < 6);
    if (same) { same.count = (same.count || 1) + 1; continue; }
    out.push(i);
  }
  return out;
}

// ---------------------------------------------------------------- 1. walls: scripted pushes with the game's own player code
// Start in front of a surface, hold W, watch the bird's centre: crossing a surface = passed through; stopping with nothing there = invisible wall.
function push(start, dir, mode, secs) {
  const p = A.player, I = A.input, P = p.P;
  const off = mode === 'fly' ? P.off : P.walkY, r = mode === 'fly' ? P.radius : P.walkR;
  const yaw = Math.atan2(-dir.x, -dir.z);
  p.spawn({ x: start.x, y: start.y - off, z: start.z, yaw }, mode);
  p.aimPitch = CFG.fly.levelPitch; p.cooldown = 1e9; // never "land" in the middle of a push
  I.keys.clear(); I.keys.add('KeyW');
  const c = V(), prev = V().copy(start), seg = V();
  let cross = null, soft = null, still = 0, i = 0;
  const n = Math.round(secs * 60);
  for (; i < n; i++) {
    p.update(1 / 60);
    c.copy(p.pos); c.y += off;
    seg.copy(c).sub(prev);
    const len = seg.length();
    if (!cross && len > 1e-4) {
      const at = (h) => ({ h, at: h.point.clone(), dist: Math.hypot(h.point.x - start.x, h.point.z - start.z) });
      let h = ray(prev, seg.divideScalar(len), len);
      if (h && noCollider(h.mesh.name)) { // never collides by design: note it, keep looking for a real surface
        soft = soft || at(h);
        const a = A.world.raycast(prev, seg, len);
        h = a && { distance: a.distance, point: a.point.clone(), normal: a.normal.clone(), mesh: a.mesh, col: true };
      }
      if (h) cross = at(h);
    }
    if (len < 0.008 && i > 25) still++; else still = 0;
    prev.copy(c);
    if (still > 20) break;
    if (cross && c.distanceTo(cross.at) > 4) break;
  }
  I.keys.clear();
  const travelled = Math.hypot(c.x - start.x, c.z - start.z);
  return { end: c.clone(), travelled, stopped: still > 20 || (p.speed + p.walkSpeed) < 0.3, cross, soft, r, edge: p.edgePress, mode: p.mode };
}

// is the surface at `dist` along dir more than a thin rod / edge? 4 parallel rays around the line
function solid(start, dir, dist) {
  const side = V(-dir.z, 0, dir.x);
  const offs = [side.clone().multiplyScalar(0.4), side.clone().multiplyScalar(-0.4), V(0, 0.4, 0), V(0, -0.4, 0)];
  let n = 0;
  for (const o of offs) {
    const h = ray(start.clone().add(o), dir, dist + 1.2);
    if (h && Math.abs(h.distance - dist) < 0.7) n++;
  }
  return n >= 3;
}

function judgePush(issues, start, dir, res, ctx) {
  const { end, travelled, r, cross } = res;
  for (const hit of [cross, res.soft]) {
    if (!hit) continue;
    const cross = hit;
    const depth = end.clone().sub(cross.at).dot(dir);
    const h = cross.h;
    const flat = Math.abs(h.normal.y) > 0.75;
    if (!flat && depth > 0.3 && solid(start, dir, cross.dist)) {
      const wall = h.col ? 'collision surface' : 'visible surface with no collider';
      mkIssue(issues, h.col ? 'tunnel' : 'pass-through', h.col ? 85 + Math.min(10, depth) : 35 + Math.min(35, depth * 14), cross.at,
        { depthM: rnd(depth), mode: ctx.mode }, `${ctx.mode} push goes ${rnd(depth, 1)} m into ${wall}: ${label(h.mesh)} (${ctx.where})`, { mesh: label(h.mesh), view: [rnd(start.x), rnd(start.y), rnd(start.z)] });
    }
  }
  // blocked with nothing visible in front
  if (!cross && res.stopped && !res.edge && travelled < ctx.gap - 1.5 && res.mode === ctx.mode) {
    const side = V(-dir.z, 0, dir.x);
    let seen = false;
    for (const o of [V(), side.clone().multiplyScalar(r), side.clone().multiplyScalar(-r), V(0, r, 0), V(0, -r, 0), V(0, -r * 2, 0)]) if (ray(end.clone().add(o), dir, r + 0.8)) { seen = true; break; }
    if (!seen && !ray(end, DOWN, r + 0.5) && !ray(end, UP, r + 0.3)) {
      mkIssue(issues, 'invisible-wall', 40 + Math.min(20, ctx.gap - travelled), end, { shortByM: rnd(ctx.gap - travelled), mode: ctx.mode }, `${ctx.mode} push stops ${rnd(ctx.gap - travelled, 1)} m short with nothing visible ahead (${ctx.where})`, { view: [rnd(start.x), rnd(start.y), rnd(start.z)] });
    }
  }
  // ended inside a building (bird), or the camera behind it
  const bi = insideTest(end);
  if (bi.inside) mkIssue(issues, 'bird-inside', 90, end, { backRays: bi.back }, `bird ends inside ${label(bi.mesh)} after a ${ctx.mode} push (${ctx.where})`, { mesh: label(bi.mesh), view: [rnd(start.x), rnd(start.y), rnd(start.z)] });
  for (let i = 0; i < 40; i++) A.player.updateCamera(1 / 60);
  const cp = A.stage.camera.position;
  const ci = insideTest(cp);
  if (ci.inside && !bi.inside) mkIssue(issues, 'camera-inside', 70, cp, { backRays: ci.back }, `chase camera inside ${label(ci.mesh)} after a ${ctx.mode} push (${ctx.where})`, { mesh: label(ci.mesh), view: [rnd(start.x), rnd(start.y), rnd(start.z)] });
}

// one push toward `target` point found by a ray (dir horizontal)
function testSurface(issues, stats, hit, dir, mode, where) {
  const P = A.player.P;
  const back = mode === 'fly' ? Math.min(6, hit.distance - 0.4) : Math.min(2.5, hit.distance - 0.4);
  if (back < 1) return;
  const start = hit.point.clone().addScaledVector(dir, -back);
  // near the flight limit the game pushes / clamps the bird (D27): a push there jumps through walls on its own
  if (A.player.edgeDistOf(start.x, start.z) < 42 || A.player.edgeDistOf(hit.point.x, hit.point.z) < 42) return;
  if (mode === 'walk') {
    const g = groundAt(start.x, start.z);
    if (g === null) return;
    start.y = g + P.walkY;
  }
  const r = mode === 'fly' ? P.radius : P.walkR;
  // the start itself must be free, else the push says nothing
  for (const d of [V(1, 0, 0), V(-1, 0, 0), V(0, 0, 1), V(0, 0, -1)]) if (ray(start, d, r + 0.05)) return;
  if (insideTest(start).inside) return; // the ray that found the wall came out of another building
  const gap = ray(start, dir, back + 6)?.distance ?? back + 6;
  const res = push(start, dir, mode, mode === 'fly' ? 2.2 : 3);
  stats.pushes++;
  judgePush(issues, start, dir, res, { mode, gap: Math.min(gap, back), where });
}

function wallTests(issues, stats, rect) {
  const pts = roadPoints(rect, 14);
  if (!pts.length) return;
  const nWalls = C.quick ? 5 : 14;
  const step = Math.max(1, Math.floor(pts.length / nWalls));
  for (let i = 0, k = 0; i < pts.length && k < nWalls; i += step, k++) {
    const q = pts[i], g = groundAt(q.x, q.z) ?? 0;
    const side = k % 2 ? 1 : -1;
    const dir = V(-q.uz * side, 0, q.ux * side);
    if (k % 3 === 2) dir.applyAxisAngle(UP, 0.6); // some oblique pushes
    for (const [h, mode] of [[1.1, 'walk'], [3.2, 'fly'], [8 + (k % 3) * 4, 'fly']]) {
      const o = V(q.x, g + h, q.z);
      const hit = ray(o, dir, 30);
      if (!hit || Math.abs(hit.normal.y) > 0.45) continue;
      testSurface(issues, stats, hit, dir, mode, `${q.name || 'road'} h=${h} m`);
    }
  }
}

// landmarks: radial pushes from outside, several heights
function landmarkTests(issues, stats, rect) {
  const groups = new Map();
  for (const it of A.world.items) {
    const n = it.mesh.name;
    if (/^(Bldg|Ground|Embankment|Water|City|Detail|Near|Tile)/.test(n) || !n.includes('_')) continue;
    const k = n.split('_')[0];
    if (!groups.has(k)) groups.set(k, new THREE.Box3());
    groups.get(k).union(it.box);
  }
  for (const [name, box] of groups) {
    const c = box.getCenter(V());
    if (c.x < rect[0] || c.x >= rect[2] || c.z < rect[1] || c.z >= rect[3]) continue;
    stats.landmarks.push(name);
    const rad = Math.min(60, Math.hypot(box.max.x - box.min.x, box.max.z - box.min.z) / 2) + 5;
    const base = Math.max(box.min.y, groundAt(c.x, c.z) ?? box.min.y);
    const top = box.max.y;
    const heights = [['walk', base + 1.1], ['fly', base + 2.6], ['fly', Math.min(top - 1, base + (top - base) * 0.6)]];
    const nd = C.quick ? 4 : 8;
    for (let a = 0; a < nd; a++) {
      const ang = (a / nd) * Math.PI * 2 + 0.2;
      const dir = V(-Math.cos(ang), 0, -Math.sin(ang));
      for (const [mode, y] of heights) {
        const o = V(c.x + Math.cos(ang) * rad, y, c.z + Math.sin(ang) * rad);
        const hit = ray(o, dir, rad + 2);
        if (!hit || Math.abs(hit.normal.y) > 0.6) continue;
        // only the landmark itself (not a tree-lined house in front of it)
        if (hit.point.x < box.min.x - 0.5 || hit.point.x > box.max.x + 0.5 || hit.point.z < box.min.z - 0.5 || hit.point.z > box.max.z + 0.5) continue;
        testSurface(issues, stats, hit, dir, mode, `landmark ${name}`);
      }
    }
  }
}

// dive onto roofs: the bird must not fall through what it sees
function roofTests(issues, stats, rect, rand) {
  let done = 0;
  const want = C.quick ? 4 : 12;
  for (let t = 0; t < want * 5 && done < want; t++) {
    const x = rect[0] + rand() * (rect[2] - rect[0]), z = rect[1] + rand() * (rect[3] - rect[1]);
    const h = ray(V(x, 90, z), DOWN, 100);
    if (!h || h.point.y < 3 || h.normal.y < 0.5) continue;
    const p = A.player, I = A.input;
    p.spawn({ x, y: h.point.y + 2.5, z, yaw: 0 }, 'fly');
    p.cooldown = 1e9;
    I.keys.clear(); I.keys.add('ShiftLeft');
    for (let i = 0; i < 80; i++) p.update(1 / 60);
    I.keys.clear();
    done++; stats.drops++;
    const end = p.pos.clone(); end.y += p.P.off;
    const moved = Math.hypot(end.x - x, end.z - z);
    if (moved < 0.6 && end.y < h.point.y - 0.25) {
      // thin things (wire, sign) are not a roof
      let around = 0;
      for (const [dx, dz] of [[0.5, 0], [-0.5, 0], [0, 0.5], [0, -0.5]]) { const q = ray(V(x + dx, h.point.y + 1, z + dz), DOWN, 2); if (q) around++; }
      if (around >= 3) mkIssue(issues, 'roof-fall-through', h.col ? 85 : 45, h.point, { depthM: rnd(h.point.y - end.y), collidable: h.col }, `bird sinks ${rnd(h.point.y - end.y, 1)} m through ${label(h.mesh)}`, { mesh: label(h.mesh) });
    }
  }
}

// ---------------------------------------------------------------- 2. foreign objects
const CS = 0.5;
function carriagewayScan(issues, stats, rect) {
  const segs = segsIn(rect, 20);
  if (!segs.length) return;
  const W = Math.ceil((rect[2] - rect[0]) / CS), H = Math.ceil((rect[3] - rect[1]) / CS);
  const road = new Uint8Array(W * H), gy = new Float32Array(W * H).fill(NaN);
  for (const s of segs) {
    const rr = s.hw - 0.55; // keep off the kerb: balconies / kerbside things are fine there
    if (rr <= 0) continue;
    const x0 = Math.max(0, Math.floor((Math.min(s.ax, s.bx) - rr - rect[0]) / CS)), x1 = Math.min(W - 1, Math.floor((Math.max(s.ax, s.bx) + rr - rect[0]) / CS));
    const z0 = Math.max(0, Math.floor((Math.min(s.az, s.bz) - rr - rect[1]) / CS)), z1 = Math.min(H - 1, Math.floor((Math.max(s.az, s.bz) + rr - rect[1]) / CS));
    for (let j = z0; j <= z1; j++) for (let i = x0; i <= x1; i++) {
      if (road[j * W + i]) continue;
      const x = rect[0] + (i + 0.5) * CS, z = rect[1] + (j + 0.5) * CS;
      if (segDist(s, x, z).d < rr && roadEdge(segs, x, z).e < -0.5) road[j * W + i] = 1;
    }
  }
  // ground under a road cell; "on the road" also needs asphalt to be what is drawn there (not pavement laid over the way)
  const paved = new Uint8Array(W * H); // 0 unknown, 1 asphalt, 2 something else
  const ground = (k) => {
    if (paved[k]) return;
    const g = groundHit(rect[0] + ((k % W) + 0.5) * CS, rect[1] + (((k / W) | 0) + 0.5) * CS);
    paved[k] = g?.asphalt ? 1 : 2;
    gy[k] = g ? g.y : -999;
  };
  const known = new Set(A.world.meshes);
  const found = new Map(); // cell -> {lo, hi, names}
  const mark = (p, mesh) => {
    const i = Math.floor((p.x - rect[0]) / CS), j = Math.floor((p.z - rect[1]) / CS);
    if (i < 0 || j < 0 || i >= W || j >= H || !road[j * W + i]) return;
    ground(j * W + i);
    const h = p.y - gy[j * W + i];
    if (paved[j * W + i] !== 1 || h < 0.4 || h > 3.0) return;
    let c = found.get(j * W + i);
    if (!c) found.set(j * W + i, c = { lo: 9, hi: -9, names: new Map(), y: p.y });
    c.lo = Math.min(c.lo, h); c.hi = Math.max(c.hi, h);
    c.names.set(mesh, (c.names.get(mesh) || 0) + 1);
  };
  const a = V(), b = V(), cc = V(), p = V(), tb = new THREE.Box3();
  const meshes = [...A.world.meshes, ...(vis?.meshes || [])].filter((m) => !GROUND_RE.test(m.name) && !GROUND_MAT.test(matName(m)));
  for (const m of meshes) {
    const mb = worldBox(m);
    if (!hitsRect(mb, rect, 0) || mb.min.y > 6 || mb.max.y < 0.3) continue;
    const pos = m.geometry.attributes.position, idx = m.geometry.index, mw = m.matrixWorld;
    const n = idx ? idx.count : pos.count;
    for (let t = 0; t + 2 < n; t += 3) {
      a.fromBufferAttribute(pos, idx ? idx.getX(t) : t).applyMatrix4(mw);
      b.fromBufferAttribute(pos, idx ? idx.getX(t + 1) : t + 1).applyMatrix4(mw);
      cc.fromBufferAttribute(pos, idx ? idx.getX(t + 2) : t + 2).applyMatrix4(mw);
      tb.makeEmpty(); tb.expandByPoint(a); tb.expandByPoint(b); tb.expandByPoint(cc);
      if (tb.min.y > 5 || tb.max.y < 0.3 || !hitsRect(tb, rect, 0)) continue;
      const k = Math.min(40, Math.max(1, Math.ceil(Math.max(a.distanceTo(b), b.distanceTo(cc), cc.distanceTo(a)) / 0.45)));
      for (let u = 0; u <= k; u++) for (let v = 0; v <= k - u; v++) {
        p.set(0, 0, 0).addScaledVector(a, u / k).addScaledVector(b, v / k).addScaledVector(cc, (k - u - v) / k);
        mark(p, m);
      }
    }
  }
  // connected cells = one object
  const seen = new Set();
  for (const start of found.keys()) {
    if (seen.has(start)) continue;
    const stack = [start]; seen.add(start);
    let n = 0, low = 0, sx = 0, sz = 0, lo = 9, hi = -9, y = 0, solidCol = false;
    const names = new Map();
    while (stack.length) {
      const k = stack.pop(), c = found.get(k), i = k % W, j = (k / W) | 0;
      n++; lo = Math.min(lo, c.lo); hi = Math.max(hi, c.hi);
      if (c.lo <= 1.2) { low++; sx += i; sz += j; y += c.lo + gy[k]; }
      for (const [m, v] of c.names) names.set(m, (names.get(m) || 0) + v);
      for (let dj = -1; dj <= 1; dj++) for (let di = -1; di <= 1; di++) {
        const nk = (j + dj) * W + i + di;
        if (i + di >= 0 && i + di < W && found.has(nk) && !seen.has(nk)) { seen.add(nk); stack.push(nk); }
      }
    }
    if (low === 0) continue; // nothing below 1.2 m: an overhang (balcony, awning, sign), normal here
    const area = low * CS * CS;
    const vertical = hi - lo;
    if (low < 3 && vertical < 1.2) continue; // specks: kerb stones, edges of flat things
    const mesh = [...names].sort((u, v) => v[1] - u[1])[0][0];
    const at = V(rect[0] + (sx / low + 0.5) * CS, y / low + 0.3, rect[1] + (sz / low + 0.5) * CS);
    const road0 = roadEdge(segs, at.x, at.z);
    solidCol = known.has(mesh);
    mkIssue(issues, 'object-in-road', 30 + Math.min(30, area * 2) + (lo < 0.8 ? 8 : 0) + (solidCol ? 12 : 0), at,
      { areaM2: rnd(area), fromH: rnd(lo), toH: rnd(hi), insideKerbM: rnd(-road0.e), collides: solidCol }, `${label(mesh)} stands on the carriageway of ${road0.s?.name || 'a road'}: ${rnd(area, 1)} m2 below 1.2 m, up to ${rnd(hi, 1)} m`,
      { mesh: label(mesh), along: road0.s ? [rnd(road0.s.ux, 3), rnd(road0.s.uz, 3)] : null });
  }
  stats.roadCells = road.reduce((s, v) => s + v, 0);
}

// trees / motorbikes / roof props from the tile's own placement files: on the road, floating, stuck in a wall
async function placedScan(issues, stats, rect, urls) {
  const segs = segsIn(rect, 20);
  const get = async (u, key) => { if (!u) return []; try { const j = await (await fetch(u)).json(); return Array.isArray(j) ? j : j[key] || []; } catch { return []; } };
  const inRect = (o) => o.x >= rect[0] && o.x < rect[2] && o.z >= rect[1] && o.z < rect[3];
  const trees = (await get(urls.trees, 'trees')).filter((t) => !Array.isArray(t) && inRect(t));
  const bikes = (await get(urls.bikes, 'bikes')).filter(inRect);
  const props = (await get(urls.props, 'props')).filter(inRect);
  stats.placed = { trees: trees.length, bikes: bikes.length, props: props.length };
  const support = (x, y, z, r, up) => { // highest surface under the object's footprint
    let best = null, mesh = null;
    for (const [dx, dz] of [[0, 0], [r, 0], [-r, 0], [0, r], [0, -r]]) {
      const h = ray(V(x + dx, y + up, z + dz), DOWN, 40);
      if (h && (best === null || h.point.y > best)) { best = h.point.y; mesh = h.mesh; }
    }
    return { y: best, mesh };
  };
  const one = (o, type, r, up, gapMax) => {
    const y = o.y || 0;
    const s = support(o.x, y, o.z, r, up);
    const gap = s.y === null ? 99 : y - s.y;
    if (gap > gapMax) mkIssue(issues, 'floating', 25 + Math.min(45, gap * 20), V(o.x, y, o.z), { gapM: rnd(Math.min(gap, 99)) }, `${type} floats ${s.y === null ? 'over nothing' : rnd(gap, 2) + ' m above ' + label(s.mesh)}`, { mesh: type });
  };
  for (const t of trees) {
    one(t, `tree ${t.s || ''}`, 0.3, 0.8, 0.3);
    const e = roadEdge(segs, t.x, t.z);
    if (e.e < -0.4) mkIssue(issues, 'tree-in-road', 45 + Math.min(20, -e.e * 8), V(t.x, (t.y || 0) + 1, t.z), { insideKerbM: rnd(-e.e) }, `tree ${t.s} trunk ${rnd(-e.e, 1)} m inside the carriageway of ${e.s?.name || 'a road'}`, { mesh: `tree ${t.s}` });
  }
  for (const b of bikes) {
    one(b, `motorbike ${b.t}`, 0.35, 0.6, 0.22);
    const e = roadEdge(segs, b.x, b.z);
    if (e.e < -0.8) mkIssue(issues, 'bike-in-road', 30 + Math.min(20, -e.e * 6), V(b.x, (b.y || 0) + 0.5, b.z), { insideKerbM: rnd(-e.e) }, `motorbike ${rnd(-e.e, 1)} m inside the carriageway of ${e.s?.name || 'a road'}`, { mesh: 'motorbike' });
    const bi = insideTest(V(b.x, (b.y || 0) + 0.6, b.z));
    if (bi.inside) mkIssue(issues, 'object-in-wall', 30, V(b.x, (b.y || 0) + 0.6, b.z), { backRays: bi.back }, `motorbike inside ${label(bi.mesh)}`, { mesh: 'motorbike' });
  }
  for (const p of props) one(p, `roof prop ${p.t}`, 0.3, 0.6, 0.35);
}

// ---------------------------------------------------------------- holes
let holeRT = null;
function holeScan(issues, stats, rect, box) {
  const x0 = Math.max(rect[0], box[0]) + 0.4, z0 = Math.max(rect[1], box[1]) + 0.4, x1 = Math.min(rect[2], box[2]) - 0.4, z1 = Math.min(rect[3], box[3]) - 0.4;
  if (x1 - x0 < 5 || z1 - z0 < 5) return;
  const W = Math.min(1024, Math.round((x1 - x0) * 5)), H = Math.min(1024, Math.round((z1 - z0) * 5));
  const st = A.stage, r = st.renderer, scene = st.scene;
  const cam = new THREE.OrthographicCamera((x0 - x1) / 2, (x1 - x0) / 2, (z1 - z0) / 2, (z0 - z1) / 2, 1, 800);
  cam.position.set((x0 + x1) / 2, 400, (z0 + z1) / 2);
  cam.up.set(0, 0, -1); // image top = north (-z)
  cam.lookAt((x0 + x1) / 2, 0, (z0 + z1) / 2);
  holeRT?.dispose();
  holeRT = new THREE.WebGLRenderTarget(W, H);
  const hidden = [];
  scene.traverse((o) => {
    if (!o.visible) return;
    if (o.isInstancedMesh || o.isSkinnedMesh || o.isSprite || o.isPoints || /^(EdgeSkirt|Grass|Pigeon|NearDetail|RoofProps|Bikes|TreeInstances)/.test(o.name) || o === st.sky) { o.visible = false; hidden.push(o); }
  });
  const prev = { bg: scene.background, om: scene.overrideMaterial, fog: scene.fog, col: r.getClearColor(new THREE.Color()), a: r.getClearAlpha(), rt: r.getRenderTarget() };
  const buf = new Uint8Array(W * H * 4);
  try {
    scene.background = null; scene.fog = null;
    scene.overrideMaterial = holeScan.mat || (holeScan.mat = new THREE.MeshBasicMaterial({ color: 0x00ff00, side: THREE.DoubleSide }));
    r.setClearColor(0xff00ff, 1);
    r.setRenderTarget(holeRT); r.clear(); r.render(scene, cam);
    r.readRenderTargetPixels(holeRT, 0, 0, W, H, buf);
  } finally {
    r.setRenderTarget(prev.rt); r.setClearColor(prev.col, prev.a);
    scene.background = prev.bg; scene.overrideMaterial = prev.om; scene.fog = prev.fog;
    for (const o of hidden) o.visible = true;
  }
  const bad = new Uint8Array(W * H);
  let total = 0;
  for (let i = 0; i < W * H; i++) if (buf[i * 4] > 200 && buf[i * 4 + 1] < 60 && buf[i * 4 + 2] > 200) { bad[i] = 1; total++; }
  stats.holePx = total;
  const sx = (x1 - x0) / W, sz = (z1 - z0) / H;
  for (let s = 0; s < W * H; s++) {
    if (!bad[s]) continue;
    const stack = [s]; bad[s] = 0;
    let n = 0, ax = 0, az = 0;
    while (stack.length) {
      const k = stack.pop(), i = k % W, j = (k / W) | 0;
      n++; ax += i; az += j;
      for (const nk of [i > 0 ? k - 1 : -1, i < W - 1 ? k + 1 : -1, k - W, k + W]) if (nk >= 0 && nk < W * H && bad[nk]) { bad[nk] = 0; stack.push(nk); }
    }
    const area = n * sx * sz;
    if (n < 6) continue;
    const x = x0 + (ax / n + 0.5) * sx, z = z1 - (az / n + 0.5) * sz; // row 0 of the read-back is the bottom (south)
    mkIssue(issues, 'ground-hole', 45 + Math.min(40, area * 3), V(x, 0, z), { areaM2: rnd(area), px: n }, `no geometry under the sky here (${rnd(area, 1)} m2 seen from above)`, { top: true });
  }
  // collision holes: the eye sees ground but the bird would fall
  let miss = 0;
  const step = C.quick ? 4 : 2;
  const cells = new Map();
  for (let x = x0 + 1; x < x1; x += step) for (let z = z0 + 1; z < z1; z += step) {
    if (A.world.overWater(x, z) || A.world.raycast(V(x, 120, z), DOWN, 160)) continue;
    miss++;
    const k = Math.floor(x / 10) + ':' + Math.floor(z / 10);
    const c = cells.get(k) || { n: 0, x: 0, z: 0 };
    c.n++; c.x += x; c.z += z; cells.set(k, c);
  }
  stats.colHolePts = miss;
  for (const c of cells.values()) {
    const at = V(c.x / c.n, 0, c.z / c.n);
    mkIssue(issues, 'collision-hole', 60 + Math.min(30, c.n * 2), at, { points: c.n }, `no collision under ${c.n} sample point(s): the bird falls through`, { top: true });
  }
}

// ---------------------------------------------------------------- 3 + 4. performance, black frames, missing tiles
const small = document.createElement('canvas'); small.width = 64; small.height = 36;
const sctx = small.getContext('2d', { willReadFrequently: true });
function frameStats() {
  sctx.drawImage(A.stage.renderer.domElement, 0, 0, 64, 36);
  const d = sctx.getImageData(0, 0, 64, 36).data;
  let s = 0, s2 = 0, dark = 0;
  const n = d.length / 4;
  for (let i = 0; i < d.length; i += 4) { const l = 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2]; s += l; s2 += l * l; if (l < 6) dark++; }
  return { mean: rnd(s / n, 1), std: rnd(Math.sqrt(Math.max(0, s2 / n - (s / n) ** 2)), 1), dark: rnd(dark / n, 3) };
}

const out = document.createElement('canvas'); out.width = 640; out.height = 360;
const octx = out.getContext('2d');
function snapshot(marker, text) { // call right after a render
  octx.drawImage(A.stage.renderer.domElement, 0, 0, 640, 360);
  if (marker) {
    const q = marker.clone().project(A.stage.camera);
    if (q.z < 1 && Math.abs(q.x) < 1.1 && Math.abs(q.y) < 1.1) {
      const x = (q.x + 1) * 320, y = (1 - q.y) * 180;
      octx.strokeStyle = '#ff00d0'; octx.lineWidth = 2.5;
      octx.beginPath(); octx.arc(x, y, 18, 0, Math.PI * 2); octx.stroke();
      octx.beginPath(); octx.moveTo(x - 27, y); octx.lineTo(x - 8, y); octx.moveTo(x + 8, y); octx.lineTo(x + 27, y); octx.stroke();
    }
  }
  if (text) {
    octx.font = '13px sans-serif';
    octx.fillStyle = 'rgba(0,0,0,0.65)'; octx.fillRect(0, 0, 640, 20);
    octx.fillStyle = '#fff'; octx.fillText(text.slice(0, 100), 5, 14);
  }
  return out.toDataURL('image/jpeg', 0.72);
}

async function perfPoint(wp, tileKey, perf, issues, shots) {
  const p = A.player, st = A.stage;
  p.spawn({ x: wp.x, y: wp.y, z: wp.z, yaw: wp.yaw }, 'fly');
  p.aimPitch = wp.pitch;
  for (let i = 0; i < 90; i++) p.updateCamera(1 / 60);
  st.camera.updateMatrixWorld(true);
  const s = await settle(12000);
  A.grass?.prime?.(st.camera);
  await frames(6);
  const info = st.renderer.info;
  info.autoReset = false;
  const ms = [], cpu = [];
  let calls = 0, tris = 0;
  const n = 18;
  let prev = await raf();
  for (let i = 0; i < n; i++) { // interval between displayed frames (vsync capped), i.e. the fps the player gets
    info.reset();
    const t0 = performance.now();
    frame();
    cpu.push(performance.now() - t0); calls += info.render.calls; tris += info.render.triangles;
    const now = await raf();
    ms.push(now - prev); prev = now;
  }
  info.autoReset = true;
  frame();
  const fs = frameStats();
  const id = `perf_${tileKey}_${wp.kind}${wp.n}`;
  shots.push({ id, data: snapshot(null, `${tileKey} ${wp.kind} ${wp.name || ''}`) });
  ms.sort((a, b) => a - b);
  const avg = ms.reduce((a, b) => a + b, 0) / ms.length;
  const inf = A.stream?.info();
  const row = { cpuMs: rnd(cpu.reduce((a, b) => a + b, 0) / cpu.length, 1), tile: tileKey, kind: wp.kind, name: wp.name || '', x: rnd(wp.x), y: rnd(wp.y), z: rnd(wp.z), yaw: rnd(wp.yaw, 3), avgMs: rnd(avg, 1), maxMs: rnd(ms[ms.length - 1], 1), calls: Math.round(calls / n), tris: Math.round(tris / n), settleS: s.s, settled: s.ok, attached: inf?.attached, gpuMB: inf?.gpuMB, frame: fs, shot: id };
  perf.push(row);
  const at = V(wp.x, wp.y, wp.z);
  if (fs.mean < 8 || fs.std < 3 || fs.dark > 0.6) mkIssue(issues, 'black-frame', 95, at, fs, `${wp.kind} view is black / blank`, { shot: id });
  if (A.stream) {
    const missing = [...A.stream.tiles.values()].filter((t) => (t.state === 'error') || (t.want && t.state !== 'attached' && Math.hypot(t.cx - wp.x, t.cz - wp.z) < 250));
    if (missing.length) mkIssue(issues, 'tile-missing', 90, at, { n: missing.length, settleS: s.s }, `tiles not attached after ${s.s} s: ${missing.map((t) => t.key + ':' + t.state).join(' ')}`, { shot: id });
  }
}

function waypoints(rect, groundY) {
  const [x0, z0, x1, z1] = rect, cx = (x0 + x1) / 2, cz = (z0 + z1) / 2, w = x1 - x0, h = z1 - z0;
  const pts = roadPoints(rect, 8);
  const nearest = (x, z, used) => pts.filter((p) => !used.some((u) => Math.hypot(u.x - p.x, u.z - p.z) < w * 0.2)).sort((a, b) => Math.hypot(a.x - x, a.z - z) - Math.hypot(b.x - x, b.z - z))[0];
  const want = C.quick ? [[cx, cz]] : [[x0 + w * 0.25, z0 + h * 0.25], [x0 + w * 0.75, z0 + h * 0.75]];
  const out = [], used = [];
  want.forEach(([x, z], i) => {
    const q = nearest(x, z, used);
    if (!q) return;
    used.push(q);
    const g = groundY(q.x, q.z);
    out.push({ kind: 'street', n: i, name: q.name, x: q.x, z: q.z, y: g + 2.6, yaw: Math.atan2(-q.ux, -q.uz) + (i % 2 ? Math.PI : 0), pitch: -0.06 });
  });
  if (!out.length) out.push({ kind: 'street', n: 0, x: cx, z: cz, y: groundY(cx, cz) + 3, yaw: Math.atan2(cx, cz), pitch: -0.1 });
  const inward = Math.atan2(cx, cz); // yaw looking back toward the region centre: the heaviest view
  out.push({ kind: 'roof', n: 0, x: cx, z: cz, y: 30, yaw: inward, pitch: -0.22 });
  out.push({ kind: 'high', n: 0, x: cx, z: cz, y: 120, yaw: inward, pitch: -0.45 });
  return out;
}

// ---------------------------------------------------------------- screenshots of issues
function viewFrom(P) {
  const from = P.clone(); from.y += 0.35;
  let best = null;
  for (let a = 0; a < 12; a++) for (const el of [0.3, 0.7]) {
    const ang = (a / 12) * Math.PI * 2;
    const d = V(Math.cos(ang) * Math.cos(el), Math.sin(el), Math.sin(ang) * Math.cos(el));
    const h = ray(from, d, 14);
    const clear = h ? h.distance : 14;
    const score = clear - el * 2;
    if (!best || score > best.score) best = { score, d, clear };
  }
  const len = Math.max(1.2, Math.min(11, best.clear - 0.4));
  return from.clone().addScaledVector(best.d, len);
}
async function issueShot(issue, tileKey, id) {
  const st = A.stage, cam = st.camera;
  const P = V(issue.x, issue.y, issue.z);
  let eye;
  if (issue.top) { P.y = 0; eye = V(P.x + 4, 22, P.z + 9); }
  else if (issue.wide) eye = V(P.x + 14, 9, P.z + 14);
  else if (issue.along) { // from the road, a few metres back
    const d = V(issue.along[0], 0, issue.along[1]);
    const back = [d, d.clone().negate()].map((u) => ({ u, c: ray(V(P.x, P.y + 1.5, P.z), u, 9)?.distance ?? 9 })).sort((a, b) => b.c - a.c)[0];
    eye = V(P.x, P.y + 2.6, P.z).addScaledVector(back.u, Math.max(2, back.c - 0.5));
  } else if (issue.view) { // the push start, raised a little and pulled back
    const s = V(...issue.view);
    const d = s.clone().sub(P); d.y = 0; if (d.lengthSq() < 0.01) d.set(1, 0, 0); d.normalize();
    eye = s.clone().addScaledVector(d, 1.5); eye.y = Math.max(s.y, P.y) + 1.6;
    if (ray(P.clone().addScaledVector(d, 0.3), eye.clone().sub(P).normalize(), eye.distanceTo(P) - 0.3)) eye = viewFrom(P);
  } else eye = viewFrom(P);
  A.player.spawn({ x: P.x, y: Math.max(2, P.y), z: P.z, yaw: 0 }, 'fly'); // stream / LOD follow the bird
  cam.position.copy(eye); cam.lookAt(P); cam.updateMatrixWorld(true);
  st.adaptNear(eye.y, 3);
  if (cam.fov !== CFG.camFov) { cam.fov = CFG.camFov; cam.updateProjectionMatrix(); }
  A.pigeon && (A.pigeon.root.visible = false);
  if (A.player.pigeon) A.player.pigeon.root.visible = false;
  A.grass?.prime?.(cam);
  await frames(4);
  frame();
  const data = snapshot(P, `#${tileKey} ${issue.kind} s${issue.severity} ${issue.mesh || ''}`);
  if (A.player.pigeon) A.player.pigeon.root.visible = true;
  return { id, data };
}

// ---------------------------------------------------------------- one tile
export async function tile(spec) {
  const T0 = performance.now(), times = {};
  const lap = (k, t) => { times[k] = rnd((performance.now() - t) / 1000, 1); };
  const tl = spec.v1 ? null : A.stream.tiles.get(spec.key);
  const full = spec.v1 ? spec.rect : tl.rect;
  const box = spec.v1 ? spec.rect : tl.box;
  // only what the bird can reach (the flight limit is the data rectangle, inset): the tile grid sticks out past it
  const inter = [Math.max(full[0], C.reach[0]), Math.max(full[1], C.reach[1]), Math.min(full[2], C.reach[2]), Math.min(full[3], C.reach[3])];
  const rect = inter[2] - inter[0] > 12 && inter[3] - inter[1] > 12 ? inter : full;
  const cx = (rect[0] + rect[2]) / 2, cz = (rect[1] + rect[3]) / 2;
  let seed = [...spec.key].reduce((s, c) => (s * 31 + c.charCodeAt(0)) >>> 0, 7);
  const rand = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
  const issues = [], perf = [], shots = [], stats = { pushes: 0, drops: 0, landmarks: [] };
  const ghosts = C.ghosts.splice(0); // goes out with the first tile of this page load (the report merges repeats)
  let t = performance.now();
  if (A.stream) {
    A.player.spawn({ x: cx, y: 60, z: cz, yaw: 0 });
    const ok = await A.stream.prime(cx, cz, 150, A.stage.camera, null, 60000);
    if (!ok || tl.state !== 'attached') mkIssue(issues, 'tile-missing', 90, V(cx, 30, cz), { state: tl.state }, `tile ${spec.key} did not attach (${tl.state}) within 60 s`);
    await settle(8000);
  }
  lap('prime', t); t = performance.now();
  gatherVisual(rect);
  collectGround(rect);
  const groundY = (x, z) => groundAt(x, z) ?? 0;
  holeScan(issues, stats, rect, box); lap('holes', t); t = performance.now();
  carriagewayScan(issues, stats, rect); lap('road', t); t = performance.now();
  const urls = spec.v1 ? spec.urls : tl.urls;
  await placedScan(issues, stats, rect, urls); lap('placed', t); t = performance.now();
  wallTests(issues, stats, rect); lap('walls', t); t = performance.now();
  landmarkTests(issues, stats, rect); lap('landmarks', t); t = performance.now();
  roofTests(issues, stats, rect, rand); lap('roofs', t); t = performance.now();

  const list = dedupe([...ghosts, ...issues.filter((i) => i.x >= C.reach[0] && i.x <= C.reach[2] && i.z >= C.reach[1] && i.z <= C.reach[3])]);
  // screenshots: worst issues, at most 2 per kind first so one noisy kind cannot take them all
  const pick = [], per = {};
  const maxShots = 6;
  for (const i of list) { if (pick.length < maxShots && (per[i.kind] || 0) < 2 && !i.shot) { pick.push(i); per[i.kind] = (per[i.kind] || 0) + 1; } }
  for (const i of list) { if (pick.length < maxShots && !i.shot && !pick.includes(i)) pick.push(i); }
  let k = 0;
  for (const i of pick) {
    const id = `${spec.key}_${k++}_${i.kind}`;
    shots.push(await issueShot(i, spec.key, id));
    i.shot = id;
  }
  lap('shots', t); t = performance.now();
  // views last: they move the bird around and change what is loaded
  const wps = waypoints(rect, groundY).filter((w) => !spec.v1 || w.kind !== 'roof');
  for (const wp of wps) await perfPoint(wp, spec.key, perf, issues, shots);
  lap('perf', t);
  disposeVisual(); groundMeshes = null;
  const late = issues.slice().filter((i) => i.kind === 'black-frame' || i.kind === 'tile-missing');
  for (const i of late) if (!list.includes(i)) list.push(i);
  list.sort((a, b) => b.severity - a.severity);
  for (const i of list) { delete i.view; delete i.along; }
  return { key: spec.key, v1: !!spec.v1, issues: list.map((i) => ({ ...i, tile: spec.key })), perf, shots, stats: { ...stats, times, s: rnd((performance.now() - T0) / 1000, 1) } };
}

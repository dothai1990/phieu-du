// Scene probing helpers for the self-test and debug camera presets (no game logic).
import * as THREE from 'three';

const DOWN = new THREE.Vector3(0, -1, 0);

// Grid-scan for flat, upward-facing spots whose first hit satisfies pred(hit).
// Returns [{x, y, z, mesh}] (at most `max`).
export function scanFlat(world, pred, o = {}) {
  const { x0 = -400, x1 = 400, z0 = -500, z1 = 500, step = 10, flatR = 3, flatTol = 0.25, yTop = 400, minNy = 0.95, max = 1e9 } = o;
  const out = [];
  const org = new THREE.Vector3();
  for (let z = z0; z <= z1; z += step) {
    for (let x = x0; x <= x1; x += step) {
      const h = world.raycast(org.set(x, yTop, z), DOWN, yTop + 50);
      if (!h || h.normal.y < minNy || !pred(h)) continue;
      const y = h.point.y;
      let flat = true;
      for (let k = 0; k < 8 && flat; k++) {
        const a = k * Math.PI / 4;
        const h2 = world.raycast(org.set(x + Math.cos(a) * flatR, yTop, z + Math.sin(a) * flatR), DOWN, yTop + 50);
        if (!h2 || Math.abs(h2.point.y - y) > flatTol) flat = false;
      }
      if (flat) { out.push({ x, y, z, mesh: h.mesh }); if (out.length >= max) return out; }
    }
  }
  return out;
}

// True if mesh or one of its ancestors has this exact name.
export function underName(mesh, name) {
  for (let n = mesh; n; n = n.parent) if (n.name === name) return true;
  return false;
}

export function nodePos(scene, name) {
  const n = scene.getObjectByName(name);
  return n ? n.getWorldPosition(new THREE.Vector3()) : null;
}

// Lakeside street spot: flat ground, lake within ~50 m on one side, a Bldg_ facade ~6 m ahead.
// Returns { x, y, z, yaw (radians) } or null.
export function pickStreet(world, wallDist = 6) {
  const spots = scanFlat(world, (h) => /^Ground_/.test(h.mesh.name) && h.point.y < 3, { x0: -260, x1: 260, z0: -300, z1: 300, step: 6, flatR: 1.2 });
  let best = null;
  const org = new THREE.Vector3();
  for (const s of spots) {
    if (Math.abs(s.x) < 90 || Math.abs(s.x) > 200) continue;
    const side = Math.sign(s.x);
    let lake = false;
    for (let d = 10; d <= 60 && !lake; d += 5) lake = !!world.groundBelow(s.x - side * d, 5, s.z, 0, 20)?.water;
    if (!lake) continue;
    for (let a = 0; a < 24; a++) {
      const dir = new THREE.Vector3(Math.sin(a * Math.PI / 12), 0, -Math.cos(a * Math.PI / 12));
      const h = world.raycast(org.set(s.x, s.y + 2, s.z), dir, 30);
      if (!h || !/^Bldg_/.test(h.mesh.name) || Math.abs(h.normal.y) > 0.3) continue;
      const err = Math.abs(h.distance - wallDist);
      if (err < 0.6 && (!best || err < best.err)) best = { x: s.x, y: s.y, z: s.z, yaw: Math.atan2(-dir.x, -dir.z), err };
    }
    if (best && best.err < 0.2) break;
  }
  return best;
}

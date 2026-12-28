// Landmark cull (streaming only): a landmark is drawn only where its ground tile is attached, else it floats above empty ground at the horizon
// (q=low loads fewer tiles than the always-on landmarks.glb has buildings). Each landmark root (child of the glTF scene) goes to the tile whose rect holds
// its world-bbox centre (same half-open rect test as stream.js inRect); stream.onAttach / onDetach toggle `visible` on those roots. No per-frame work.
// Collision is NOT touched: the LOD0 colliders stay in world.js for good (a hidden landmark only exists where its tile is unloaded, i.e. out of collideR).
import * as THREE from 'three';

const _box = new THREE.Box3(), _c = new THREE.Vector3();
// Islets sit on the lake: their ground is part of the node and the water is always on (features/water.glb), so they never float -> never culled.
const ALWAYS = /^(ThapRua|DenNgocSon)(_|$)/;

// root = landmarks scene (already in its final place: matrixWorld is read here); stream = TileStream (its onAttach/onDetach are wrapped, so call this AFTER main.js set them)
// Returns { nodes, culled, shown() } or null when there is nothing to do (no stream / no landmarks).
export function installLandmarkCull(root, stream) {
  if (!root || !stream?.tiles) return null;
  root.updateMatrixWorld(true);
  const byTile = new Map(); // tile key -> [landmark root]
  let free = 0;
  for (const node of root.children) {
    if (ALWAYS.test(node.name)) { free++; continue; }
    _box.makeEmpty().setFromObject(node);
    if (_box.isEmpty()) { free++; continue; }
    _box.getCenter(_c);
    let key = null;
    for (const tl of stream.tiles.values()) { const r = tl.rect; if (_c.x >= r[0] && _c.x < r[2] && _c.z >= r[1] && _c.z < r[3]) { key = tl.key; break; } }
    if (key == null) { free++; continue; } // no tile record there: nothing will ever attach, so nothing to wait for
    let l = byTile.get(key);
    if (!l) byTile.set(key, l = []);
    l.push(node);
  }
  const set = (key, v) => { const l = byTile.get(key); if (l) for (const n of l) n.visible = v; };
  for (const [key, l] of byTile) { const tl = stream.tiles.get(key); const v = tl?.state === 'attached'; for (const n of l) n.visible = v; }
  const onA = stream.onAttach, onD = stream.onDetach;
  stream.onAttach = (tl) => { onA?.(tl); set(tl.key, true); };
  stream.onDetach = (tl) => { onD?.(tl); set(tl.key, false); };
  let culled = 0;
  for (const l of byTile.values()) culled += l.length;
  return { nodes: culled + free, culled, free, tiles: byTile.size, shown: () => { let n = 0; for (const l of byTile.values()) for (const x of l) if (x.visible) n++; return n; } };
}

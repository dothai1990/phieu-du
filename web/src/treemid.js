// Mid-LOD for heavy tree variants, built at load from the LOD0 meshes (no extra files):
// leaves = every other card, scaled up around its centre so the crown keeps its density; bark = same vertex buffers,
// index list without the smallest triangles above the trunk (twigs that are sub-pixel at mid range).
import * as THREE from 'three';

function hash01(i) { const s = Math.sin(i * 12.9898 + 78.233) * 43758.5453; return s - Math.floor(s); }

// Leaf cards are quads: vertices 4c..4c+3, triangles (0,1,2) (0,2,3).
export function thinLeaves(src, keep = 0.5, grow = 1.35) {
  const P = src.attributes.position, nCards = Math.floor(P.count / 4);
  const pick = [];
  for (let c = 0; c < nCards; c++) if (hash01(c) < keep) pick.push(c);
  const names = Object.keys(src.attributes);
  const g = new THREE.BufferGeometry();
  for (const k of names) {
    const a = src.attributes[k], n = a.itemSize, arr = new a.array.constructor(pick.length * 4 * n);
    for (let j = 0; j < pick.length; j++) arr.set(a.array.subarray(pick[j] * 4 * n, pick[j] * 4 * n + 4 * n), j * 4 * n);
    g.setAttribute(k, new THREE.BufferAttribute(arr, n, a.normalized));
  }
  const pos = g.attributes.position.array;
  for (let j = 0; j < pick.length; j++) {
    let cx = 0, cy = 0, cz = 0;
    for (let v = 0; v < 4; v++) { const o = (j * 4 + v) * 3; cx += pos[o]; cy += pos[o + 1]; cz += pos[o + 2]; }
    cx /= 4; cy /= 4; cz /= 4;
    for (let v = 0; v < 4; v++) {
      const o = (j * 4 + v) * 3;
      pos[o] = cx + (pos[o] - cx) * grow; pos[o + 1] = cy + (pos[o + 1] - cy) * grow; pos[o + 2] = cz + (pos[o + 2] - cz) * grow;
    }
  }
  const idx = new Uint32Array(pick.length * 6);
  for (let j = 0; j < pick.length; j++) idx.set([j * 4, j * 4 + 1, j * 4 + 2, j * 4, j * 4 + 2, j * 4 + 3], j * 6);
  g.setIndex(new THREE.BufferAttribute(idx, 1));
  g.computeBoundingSphere();
  return g;
}

// Shares the attribute buffers with the source; only the index differs.
export function thinBark(src, trunkH, dropFrac = 0.5) {
  const P = src.attributes.position, I = src.index.array, nTri = I.length / 3;
  const area = new Float32Array(nTri), cyv = new Float32Array(nTri);
  for (let t = 0; t < nTri; t++) {
    const a = I[t * 3], b = I[t * 3 + 1], c = I[t * 3 + 2];
    const ux = P.getX(b) - P.getX(a), uy = P.getY(b) - P.getY(a), uz = P.getZ(b) - P.getZ(a);
    const vx = P.getX(c) - P.getX(a), vy = P.getY(c) - P.getY(a), vz = P.getZ(c) - P.getZ(a);
    area[t] = Math.hypot(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx);
    cyv[t] = (P.getY(a) + P.getY(b) + P.getY(c)) / 3;
  }
  const lowY = trunkH * 1.3;
  const hi = []; for (let t = 0; t < nTri; t++) if (cyv[t] > lowY) hi.push(area[t]);
  hi.sort((x, y) => x - y);
  const cut = hi.length ? hi[Math.floor(hi.length * dropFrac)] : 0;
  const out = [];
  for (let t = 0; t < nTri; t++) if (cyv[t] <= lowY || area[t] >= cut) out.push(I[t * 3], I[t * 3 + 1], I[t * 3 + 2]);
  const g = new THREE.BufferGeometry();
  for (const k of Object.keys(src.attributes)) g.setAttribute(k, src.attributes[k]);
  g.setIndex(new THREE.BufferAttribute(new (P.count > 65535 ? Uint32Array : Uint16Array)(out), 1));
  g.boundingSphere = src.boundingSphere;
  return g;
}

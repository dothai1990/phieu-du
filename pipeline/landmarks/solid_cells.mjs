// Low solid geometry of the landmark models -> ground cells the carriageway must stay out of (input of pipeline/road_clear.py).
// usage: node pipeline/landmarks/solid_cells.mjs <landmarks.glb> <out.json>     (read-only on the glb; full-detail meshes only, leaf cards skipped)
// out: {cell: 0.5, items: {<landmark>: [[j, i0, i1], ...]}} = row runs; cell (i, j) covers Blender x in [i, i+1)*cell, y (= -scene z) in [j, j+1)*cell
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const LIB = path.join(HERE, '..', '..', 'web', 'vendor', 'three', 'examples', 'jsm', 'libs', 'draco', 'gltf', 'draco_decoder.js');
const CELL = 0.5, H0 = 0.4, H1 = 3.0;          // the height band flybot's carriageway scan reports
const SKIP = /Leaf|LawnLush|Grass|_L1$|_LOD1$/; // foliage / lawn and the far LOD never make a wall

const [src, out] = process.argv.slice(2);
const draco = await new Function('require', '__dirname', fs.readFileSync(LIB, 'utf8') + '\nreturn DracoDecoderModule;')(createRequire(import.meta.url), path.dirname(LIB))({});
const buf = fs.readFileSync(src);
const jlen = buf.readUInt32LE(12);
const gl = JSON.parse(buf.subarray(20, 20 + jlen).toString('utf8'));
const bin = buf.subarray(20 + jlen + 8);

function decode(prim) {
  const ext = prim.extensions.KHR_draco_mesh_compression;
  const bv = gl.bufferViews[ext.bufferView];
  const data = new Int8Array(bin.buffer, bin.byteOffset + (bv.byteOffset || 0), bv.byteLength);
  const dec = new draco.Decoder(), db = new draco.DecoderBuffer(), mesh = new draco.Mesh();
  db.Init(data, data.length);
  const st = dec.DecodeBufferToMesh(db, mesh);
  if (!st.ok()) throw new Error('draco: ' + st.error_msg());
  const n = mesh.num_points(), pos = new Float32Array(n * 3), arr = new draco.DracoFloat32Array();
  dec.GetAttributeFloatForAllPoints(mesh, dec.GetAttributeByUniqueId(mesh, ext.attributes.POSITION), arr);
  for (let i = 0; i < n * 3; i++) pos[i] = arr.GetValue(i);
  const idx = [], f = new draco.DracoInt32Array();
  for (let i = 0; i < mesh.num_faces(); i++) { dec.GetFaceFromMesh(mesh, i, f); idx.push([f.GetValue(0), f.GetValue(1), f.GetValue(2)]); }
  for (const o of [arr, f, mesh, db, dec]) draco.destroy(o);
  return { pos, idx };
}

function matOf(nd) {
  if (nd.matrix) return nd.matrix;
  const [x, y, z, w] = nd.rotation || [0, 0, 0, 1], [sx, sy, sz] = nd.scale || [1, 1, 1], [tx, ty, tz] = nd.translation || [0, 0, 0];
  return [(1 - 2 * (y * y + z * z)) * sx, 2 * (x * y + z * w) * sx, 2 * (x * z - y * w) * sx, 0,
    2 * (x * y - z * w) * sy, (1 - 2 * (x * x + z * z)) * sy, 2 * (y * z + x * w) * sy, 0,
    2 * (x * z + y * w) * sz, 2 * (y * z - x * w) * sz, (1 - 2 * (x * x + y * y)) * sz, 0, tx, ty, tz, 1];
}
const mul = (a, b) => { const r = new Array(16).fill(0); for (let c = 0; c < 4; c++) for (let row = 0; row < 4; row++) for (let k = 0; k < 4; k++) r[c * 4 + row] += a[k * 4 + row] * b[c * 4 + k]; return r; };

const cache = new Map(), items = new Map();
function walk(ni, parent) {
  const nd = gl.nodes[ni], m = mul(parent, matOf(nd));
  const name = nd.name || '';
  if (nd.mesh !== undefined && !SKIP.test(name)) {
    const lm = name.split('_')[0];
    if (!items.has(lm)) items.set(lm, new Set());
    const cells = items.get(lm);
    gl.meshes[nd.mesh].primitives.forEach((prim, pi) => {
      const key = nd.mesh + ':' + pi;
      if (!cache.has(key)) cache.set(key, decode(prim));
      const { pos, idx } = cache.get(key);
      for (const tri of idx) {
        const p = tri.map(v => { const x = pos[v * 3], y = pos[v * 3 + 1], z = pos[v * 3 + 2]; return [m[0] * x + m[4] * y + m[8] * z + m[12], m[1] * x + m[5] * y + m[9] * z + m[13], m[2] * x + m[6] * y + m[10] * z + m[14]]; });
        if (Math.max(p[0][1], p[1][1], p[2][1]) < H0 || Math.min(p[0][1], p[1][1], p[2][1]) > H1) continue;
        const L = Math.max(...[[0, 1], [1, 2], [2, 0]].map(([a, b]) => Math.hypot(p[a][0] - p[b][0], p[a][1] - p[b][1], p[a][2] - p[b][2])));
        const k = Math.max(1, Math.ceil(L / 0.25));
        for (let i = 0; i <= k; i++) for (let j = 0; j <= k - i; j++) {
          const u = i / k, v = j / k, w = 1 - u - v;
          const h = u * p[0][1] + v * p[1][1] + w * p[2][1];
          if (h < H0 || h > H1) continue;
          cells.add(Math.floor((u * p[0][0] + v * p[1][0] + w * p[2][0]) / CELL) + ',' + Math.floor(-(u * p[0][2] + v * p[1][2] + w * p[2][2]) / CELL));
        }
      }
    });
  }
  for (const c of nd.children || []) walk(c, m);
}
const I = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
for (const r of gl.scenes[gl.scene || 0].nodes) walk(r, I);
const res = {};
let total = 0;
for (const [k, set] of [...items].sort()) {
  if (!set.size) continue;
  const runs = [];                                                       // [j, first i, last i]
  for (const [i, j] of [...set].map(c => c.split(',').map(Number)).sort((a, b) => a[1] - b[1] || a[0] - b[0])) {
    const last = runs[runs.length - 1];
    if (last && last[0] === j && last[2] === i - 1) last[2] = i; else runs.push([j, i, i]);
  }
  res[k] = runs; total += set.size;
}
fs.writeFileSync(out, JSON.stringify({ cell: CELL, items: res }));
console.log('landmarks %d, cells %d -> %s', Object.keys(res).length, total, out);

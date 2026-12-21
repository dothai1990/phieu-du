// Flight boundary shapes (D27 rectangle, D18 S3 tile mask). Both answer the same questions for player.js:
//   dist(x, z)            signed distance (m) to the edge: > 0 inside the flying area, < 0 outside
//   sides(x, z, cb)       calls cb(dist, nx, nz) for each edge that matters here; (nx, nz) = outward unit normal
//   clamp(p)              moves p = {x, z} back inside (in place)
//   x0, x1, z0, z1        bounding box of the flying area (checks and the old rectangle tests read these)

const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

export class RectBounds {
  constructor(b) { this.x0 = b.x0; this.x1 = b.x1; this.z0 = b.z0; this.z1 = b.z1; }
  dist(x, z) { return Math.min(x - this.x0, this.x1 - x, z - this.z0, this.z1 - z); }
  sides(x, z, cb) { cb(this.x1 - x, 1, 0); cb(x - this.x0, -1, 0); cb(this.z1 - z, 0, 1); cb(z - this.z0, 0, -1); }
  clamp(p) { p.x = clamp(p.x, this.x0, this.x1); p.z = clamp(p.z, this.z0, this.z1); }
}

// Flying area = the BUILT tiles of a region (their rects from region.json), pulled in by `inset` m. The distance to the edge is the distance to the
// nearest tile that is not built, minus the inset. Only the 3 x 3 tiles around the point are looked at: the inset plus the soft band (100 m) is less
// than one tile (200 m), so a farther tile can never matter. Any shape works (L, holes): the nearest-tile distance is the distance to the union.
export class TileMaskBounds {
  // tiles = [{ rect: [x0, z0, x1, z1] }] (region.tiles), tile = tile size (m), inset = m kept from an unbuilt tile.
  // clip = { x0, x1, z0, z1 } (optional, the area the data really covers, e.g. the region bbox): the 200 m tile grid sticks out past the data at the rim
  // (ha-noi: ~120 m of tile with no ground on the east side), so the flying area is also kept `inset` m inside this rectangle (the D27 rule).
  constructor(tiles, tile = 200, inset = 60, clip = null) {
    this.T = tile; this.inset = inset; this.built = new Set();
    let x0 = Infinity, z0 = Infinity, x1 = -Infinity, z1 = -Infinity;
    for (const t of tiles) {
      const r = t.rect || [t.t[0] * tile, t.t[1] * tile, (t.t[0] + 1) * tile, (t.t[1] + 1) * tile];
      this.built.add(this._key(Math.floor((r[0] + r[2]) / 2 / tile), Math.floor((r[1] + r[3]) / 2 / tile)));
      x0 = Math.min(x0, r[0]); z0 = Math.min(z0, r[1]); x1 = Math.max(x1, r[2]); z1 = Math.max(z1, r[3]);
    }
    this.x0 = x0 + inset; this.x1 = x1 - inset; this.z0 = z0 + inset; this.z1 = z1 - inset;
    this.clip = clip ? { x0: Math.max(this.x0, clip.x0 + inset), x1: Math.min(this.x1, clip.x1 - inset), z0: Math.max(this.z0, clip.z0 + inset), z1: Math.min(this.z1, clip.z1 - inset) } : null;
    if (this.clip) { this.x0 = this.clip.x0; this.x1 = this.clip.x1; this.z0 = this.clip.z0; this.z1 = this.clip.z1; }
    this._n = { d: 1e9, nx: 0, nz: 0, i: 0, j: 0 };
  }
  _key(i, j) { return i + ',' + j; }
  isBuilt(x, z) { return this.built.has(this._key(Math.floor(x / this.T), Math.floor(z / this.T))); }

  // nearest unbuilt tile within the 3 x 3 block around (x, z): this._n = { d (0 inside it), nx, nz (unit vector toward it), i, j }, or d = 1e9 if none
  _nearest(x, z) {
    const T = this.T, ti = Math.floor(x / T), tj = Math.floor(z / T), n = this._n;
    n.d = 1e9;
    for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) {
      const i = ti + a, j = tj + b;
      if (this.built.has(this._key(i, j))) continue;
      const qx = clamp(x, i * T, (i + 1) * T), qz = clamp(z, j * T, (j + 1) * T), d = Math.hypot(qx - x, qz - z);
      if (d < n.d) { n.d = d; n.i = i; n.j = j; n.nx = qx - x; n.nz = qz - z; }
    }
    if (n.d >= 1e9) return n;
    if (n.d > 1e-6) { n.nx /= n.d; n.nz /= n.d; }
    else { // inside an unbuilt tile: "outward" = toward its centre (leaving it means going the other way)
      const cx = (n.i + 0.5) * T - x, cz = (n.j + 0.5) * T - z, l = Math.hypot(cx, cz);
      if (l > 1e-6) { n.nx = cx / l; n.nz = cz / l; } else { n.nx = 1; n.nz = 0; }
    }
    return n;
  }
  dist(x, z) {
    const n = this._nearest(x, z), d = n.d >= 1e9 ? 1e9 : n.d - this.inset, c = this.clip;
    return c ? Math.min(d, x - c.x0, c.x1 - x, z - c.z0, c.z1 - z) : d;
  }
  sides(x, z, cb) {
    const n = this._nearest(x, z), c = this.clip;
    if (n.d < 1e9) cb(n.d - this.inset, n.nx, n.nz);
    if (c) { cb(c.x1 - x, 1, 0); cb(x - c.x0, -1, 0); cb(c.z1 - z, 0, 1); cb(z - c.z0, 0, -1); }
  }
  clamp(p) {
    const c = this.clip;
    if (c) { p.x = clamp(p.x, c.x0, c.x1); p.z = clamp(p.z, c.z0, c.z1); }
    for (let k = 0; k < 4; k++) {
      const n = this._nearest(p.x, p.z);
      if (n.d >= 1e9 || n.d >= this.inset) return;
      if (n.d > 1e-6) { const m = this.inset - n.d; p.x -= n.nx * m; p.z -= n.nz * m; continue; }
      // inside an unbuilt tile: leave by the nearest of its four borders, plus the inset
      const T = this.T, x0 = n.i * T, z0 = n.j * T, c = [[p.x - x0, -1, 0], [x0 + T - p.x, 1, 0], [p.z - z0, 0, -1], [z0 + T - p.z, 0, 1]].sort((a, b) => a[0] - b[0])[0];
      if (c[1]) p.x = c[1] < 0 ? x0 - this.inset : x0 + T + this.inset; else p.z = c[2] < 0 ? z0 - this.inset : z0 + T + this.inset;
    }
  }
}

// Place names (D32): nearest tourist place within its radius, with hysteresis. Data = assets/places/places.json (pipeline/places/fetch_place_photos.py).
// Cheap on purpose: a few places, one distance pass every CHECK frames, no allocation.
const CHECK = 6;        // frames between distance passes
const LEAVE = 1.15;     // stay on the current place until the bird is this far past its radius (no flicker at the edge)
const SWITCH = 20;      // another place wins only when it is this many metres closer

export class Places {
  constructor() {
    this.list = [];
    this.current = null;      // place the notice shows now, or null
    this.onChange = null;     // (place|null) => void
    this._n = 0;
  }

  // Region file: assets/places/<region>/places.json, else assets/places/places.json when its `region` matches. No file = no places (silent).
  async load(regionId, base = 'assets/places/') {
    for (const url of [`${base}${regionId}/places.json`, `${base}places.json`]) {
      try {
        const r = await fetch(url, { cache: 'no-cache' });
        if (!r.ok) continue;
        const d = await r.json();
        if (d.region && regionId && d.region !== regionId) continue;
        this.base = url.slice(0, url.lastIndexOf('/') + 1);
        this.list = (d.places || []).filter((p) => Number.isFinite(p.position?.x) && Number.isFinite(p.position?.z));
        return this.list.length;
      } catch { /* try next */ }
    }
    return 0;
  }

  photoUrl(place, ph) { return this.base + ph.file; }

  // x, z in scene metres (bird position). Call every frame; the pass runs every CHECK-th call.
  update(x, z) {
    if (!this.list.length || ++this._n % CHECK) return;
    let best = null, bd = 1e9, cd = 1e9;
    for (const p of this.list) {
      const dx = x - p.position.x, dz = z - p.position.z;
      const d = Math.sqrt(dx * dx + dz * dz);
      if (p === this.current) cd = d;
      if (d < p.radius && d < bd) { bd = d; best = p; }
    }
    const cur = this.current;
    let next = best;
    if (cur && cd < cur.radius * LEAVE && (!best || best === cur || cd - bd < SWITCH)) next = cur;
    if (next !== cur) { this.current = next; this.onChange?.(next); }
  }

  reset() { if (this.current) { this.current = null; this.onChange?.(null); } }
}

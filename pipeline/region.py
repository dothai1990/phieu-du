"""D18 / P2: load + validate pipeline/regions/<id>.json and give tile/cell/OSM-snapshot maths for one region (pure Python, no bpy).

Tile/cell maths is NOT re-implemented here: it delegates to pipeline/tiles.py (tile 200 m = 2x2 cells of 100 m, floor index, scene
metres +X east / -Z north). The JSON must repeat the same cell/tile/block numbers, otherwise load() refuses it (one source of truth = tiles.py).

  python pipeline/region.py [id]      validate + print a summary (tiles per OSM snapshot, missing tiles)
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geo  # noqa: E402
import tiles as T  # noqa: E402

ROOT = os.path.dirname(HERE)
REGIONS_DIR = os.path.join(HERE, "regions")
RAW_OSM = os.path.join(ROOT, "data", "raw", "osm")
LEGACY_OSM = RAW_OSM                      # v1 layout: data/raw/osm/<layer>.json (before D18/P2)
LAYERS = ("buildings", "highways", "water", "green", "trees", "landmarks")


class RegionError(ValueError):
    pass


def _need(cond, msg):
    if not cond:
        raise RegionError(msg)


def _bbox(b, where):
    _need(isinstance(b, dict) and all(k in b for k in ("south", "west", "north", "east")), where + ": bbox needs south/west/north/east")
    _need(b["south"] < b["north"] and b["west"] < b["east"], where + ": bbox is empty/inverted")
    return (float(b["south"]), float(b["west"]), float(b["north"]), float(b["east"]))


class RegionConfig:
    """One region (id, origin, tile grid, OSM snapshots). Use region.load(id)."""

    def __init__(self, d, path="<dict>"):
        self.raw, self.path = d, path
        for k in ("id", "name", "origin", "cell", "tile", "block", "style", "areas", "osm", "spawns", "attribution"):
            _need(k in d, "%s: missing key %r" % (path, k))
        self.id, self.name, self.style = d["id"], d["name"], d["style"]
        _need(isinstance(self.id, str) and self.id.replace("-", "").replace("_", "").isalnum(), path + ": bad id")
        o = d["origin"]
        _need(isinstance(o, dict) and -90 < o.get("lat", 999) < 90 and -180 < o.get("lon", 999) < 180, path + ": bad origin")
        self.geo = geo.Region(o)
        self.cell, self.tile, self.block = d["cell"], d["tile"], d["block"]
        _need((self.cell, self.tile, self.block) == (T.CELL, T.TILE, T.BLOCK),
              "%s: cell/tile/block %s must equal pipeline/tiles.py %s (grid maths is shared)" % (path, (self.cell, self.tile, self.block), (T.CELL, T.TILE, T.BLOCK)))
        self.areas = []
        for a in d["areas"]:
            _need(isinstance(a, dict) and "id" in a, path + ": area needs id")
            _need(("bbox" in a) != ("tiles" in a), "%s: area %s needs exactly one of bbox/tiles" % (path, a["id"]))
            if "bbox" in a:
                _bbox(a["bbox"], path + ":" + a["id"])
            else:
                t = a["tiles"]
                _need(len(t) == 4 and t[0] <= t[2] and t[1] <= t[3], "%s: area %s tiles = [tx0,tz0,tx1,tz1]" % (path, a["id"]))
            self.areas.append(a)
        osm = d["osm"]
        self.margin = osm.get("margin", 100)
        _need(isinstance(self.margin, (int, float)) and self.margin >= 0, path + ": osm.margin")
        self.snapshots = {}
        for sid, s in osm.get("snapshots", {}).items():
            _need(s.get("dir"), "%s: snapshot %s needs dir" % (path, sid))
            _need(s.get("cover", "intersects") in ("intersects", "contains"), "%s: snapshot %s cover" % (path, sid))
            self.snapshots[sid] = dict(s, bbox=_bbox(s["bbox"], path + ":" + sid))
        self.overrides = {k: v for k, v in osm.get("overrides", {}).items()}
        for k, v in self.overrides.items():
            _need(v in self.snapshots or v == "tile", "%s: override %s -> unknown snapshot %r" % (path, k, v))
        self.tiles_dir = osm.get("tilesDir", "tiles")
        self.detail_zones = d.get("detailZones", [])
        self.landmarks = d.get("landmarks", {})
        _need(isinstance(self.landmarks, dict), path + ": landmarks must be an object")
        _need(isinstance(self.landmarks.get("inventory", ""), str), path + ": landmarks.inventory must be a path string (data/raw/landmarks/<id>/inventory.json)")
        self.spawns = d["spawns"]
        for sp in self.spawns:
            _need(all(k in sp for k in ("id", "name", "x", "z")), path + ": spawn needs id/name/x/z")
        self.attribution = d["attribution"]

    # ---- grid maths: delegated to tiles.py (same index convention, tile = floor(ix/2) / floor(x/200))
    @staticmethod
    def tile_of_cell(ix, iz):
        return T.tile_of_cell(ix, iz)

    @staticmethod
    def tile_of_xz(x, z):
        return T.tile_of_xz(x, z)

    @staticmethod
    def tkey(t):
        return T.tkey(t)

    @staticmethod
    def rect_of(t):
        return T.rect_of(t)

    @staticmethod
    def parse_tkey(s):
        a, b = s.split("_")
        return (int(a), int(b))

    def cells_of(self, t):
        return [(t[0] * 2 + i, t[1] * 2 + j) for i in (0, 1) for j in (0, 1)]

    def tile_of_latlon(self, lat, lon):
        x, _, z = self.geo.to_scene(lat, lon)
        return self.tile_of_xz(x, z)

    # ---- lat/lon <-> tile rect
    def scene_rect_of_bbox(self, bbox):
        """(S,W,N,E) lat/lon -> scene rect [x0,z0,x1,z1] (z grows southwards)."""
        s, w, n, e = bbox
        x0, _, z1 = self.geo.to_scene(s, w)
        x1, _, z0 = self.geo.to_scene(n, e)
        return [x0, z0, x1, z1]

    def tile_bbox(self, t, margin=None):
        """Lat/lon (S,W,N,E) of tile t's rect grown by `margin` metres (default osm.margin), rounded to 6 decimals (~0.1 m)."""
        m = self.margin if margin is None else margin
        x0, z0, x1, z1 = self.rect_of(t)
        s, w = self.geo.from_scene(x0 - m, z1 + m)
        n, e = self.geo.from_scene(x1 + m, z0 - m)
        return tuple(round(v, 6) for v in (s, w, n, e))

    def tiles_of_bbox(self, bbox):
        """All tiles whose rect overlaps (positive area) the lat/lon bbox."""
        x0, z0, x1, z1 = self.scene_rect_of_bbox(bbox)
        out = []
        for tx in range(math.floor(x0 / self.tile), math.floor(x1 / self.tile) + 1):
            for tz in range(math.floor(z0 / self.tile), math.floor(z1 / self.tile) + 1):
                r = self.rect_of((tx, tz))
                if r[2] > x0 and r[0] < x1 and r[3] > z0 and r[1] < z1:
                    out.append((tx, tz))
        return out

    def area_tiles(self):
        """Sorted tiles of all `areas` (what `--tiles missing` and the P3 build loop work on)."""
        ts = set()
        for a in self.areas:
            if "bbox" in a:
                ts.update(self.tiles_of_bbox(_bbox(a["bbox"], a["id"])))
            else:
                x0, z0, x1, z1 = a["tiles"]
                ts.update((tx, tz) for tx in range(x0, x1 + 1) for tz in range(z0, z1 + 1))
        return sorted(ts)

    # ---- OSM snapshots
    def osm_root(self):
        return os.path.join(RAW_OSM, self.id)

    def snapshot_dir(self, sid):
        return os.path.join(self.osm_root(), self.snapshots[sid]["dir"])

    def tile_file(self, t):
        return os.path.join(self.osm_root(), self.tiles_dir, self.tkey(t) + ".json.gz")

    def ledger_path(self):
        return os.path.join(self.osm_root(), "ledger.json")

    def base_snapshot(self, t):
        """Snapshot id that owns tile t's OSM data when it comes from a whole-bbox snapshot, else None (= its own per-tile file)."""
        k = self.tkey(t)
        if k in self.overrides:
            return None if self.overrides[k] == "tile" else self.overrides[k]
        x0, z0, x1, z1 = self.rect_of(t)
        for sid, s in self.snapshots.items():                      # file order = priority
            bx0, bz0, bx1, bz1 = self.scene_rect_of_bbox(s["bbox"])
            if s.get("cover", "intersects") == "contains":
                hit = x0 >= bx0 and z0 >= bz0 and x1 <= bx1 and z1 <= bz1
            else:
                hit = x1 > bx0 and x0 < bx1 and z1 > bz0 and z0 < bz1
            if hit:
                return sid
        return None

    def osm_source(self, t):
        """('snapshot', id, dir) | ('tile', None, file) | ('missing', None, file) for tile t."""
        sid = self.base_snapshot(t)
        if sid:
            return ("snapshot", sid, self.snapshot_dir(sid))
        f = self.tile_file(t)
        return ("tile", None, f) if os.path.exists(f) else ("missing", None, f)

    def missing_tiles(self):
        """Tiles of the areas with no OSM data yet (not covered by a base snapshot, no per-tile file)."""
        return [t for t in self.area_tiles() if self.osm_source(t)[0] == "missing"]

    def base_osm_dir(self):
        """Directory with <layer>.json of the base snapshot: the first snapshot dir that holds all 6 layers; else the legacy data/raw/osm
        when it still holds them (checkout from before the move); else the first snapshot dir (a missing file then fails loudly in osmdata.load).
        A half-restored snapshot dir never wins over a complete legacy one."""
        full = lambda d: all(os.path.isfile(os.path.join(d, n + ".json")) for n in LAYERS)
        dirs = [self.snapshot_dir(sid) for sid in self.snapshots]
        for d in dirs:
            if full(d):
                return d
        if full(LEGACY_OSM):
            return LEGACY_OSM
        return dirs[0] if dirs else LEGACY_OSM


def load(rid="ha-noi"):
    p = os.path.join(REGIONS_DIR, rid + ".json")
    _need(os.path.exists(p), "no region config %s" % p)
    with open(p, encoding="utf8") as f:
        d = json.load(f)
    _need(d.get("id") == rid, "%s: id %r != file name" % (p, d.get("id")))
    return RegionConfig(d, p)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    rc = load(sys.argv[1] if len(sys.argv) > 1 else "ha-noi")
    ts = rc.area_tiles()
    by = {}
    for t in ts:
        by.setdefault(rc.osm_source(t)[1] or rc.osm_source(t)[0], []).append(t)
    print("region %s (%s) origin %s  tile %d m  cell %d m  areas %d -> %d tiles" % (rc.id, rc.name, (rc.geo.lat0, rc.geo.lon0), rc.tile, rc.cell, len(rc.areas), len(ts)))
    for k, v in sorted(by.items()):
        print("  %-16s %d tiles" % (k, len(v)))
    print("  missing:", [rc.tkey(t) for t in rc.missing_tiles()] or "none")

"""Pure-Python OSM loading + 2D geometry helpers (no bpy). All coordinates are metres via geo.to_blender (x east, y north)."""
import glob, json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geo import to_blender  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import region as _region  # noqa: E402  (D18/P2: snapshot dir comes from pipeline/regions/<id>.json)
# v1 build = ha-noi base snapshot data/raw/osm/ha-noi/base_20261217/<layer>.json (falls back to the pre-P2 data/raw/osm/<layer>.json).
# P3a: replace by a per-tile source (region.RegionConfig.osm_source).
RAW = _region.load("ha-noi").base_osm_dir()


# ---- D18 / P3a: per-tile source + view. Default (no use_source call) = v1 behaviour: whole base snapshot, no filter.
_SRC = None            # None | ("snapshot", dir) | ("tile", file.json.gz)
_VIEW = None           # None | {"default": (S,W,N,E), "water": (S,W,N,E)} lat/lon boxes: elements whose bounds miss the box are skipped
_CACHE = {}            # source key -> {layer: [elements]}   (a base snapshot is parsed once per process)


def use_source(kind=None, path=None):
    """kind 'snapshot' (path = dir with <layer>.json) | 'tile' (path = .json.gz written by fetch_osm.py) | None (back to v1 RAW)."""
    global _SRC
    _SRC = (kind, path) if kind else None


def use_view(default=None, water=None):
    """Lat/lon boxes (S,W,N,E) that limit what load() returns (context margin of a tile); water layer gets its own, wider box."""
    global _VIEW
    _VIEW = None if default is None else {"default": default, "water": water or default}


def _layer(name):
    if _SRC is None:
        with open(os.path.join(RAW, name + ".json"), encoding="utf8") as f:
            return json.load(f)["elements"]
    key = _SRC
    if key not in _CACHE:
        if len(_CACHE) >= 2:
            _CACHE.pop(next(iter(_CACHE)))
        if key[0] == "tile":
            import gzip
            with gzip.open(key[1], "rt", encoding="utf8") as f:
                _CACHE[key] = {k: v.get("elements", []) for k, v in json.load(f)["layers"].items()}
        else:
            _CACHE[key] = {}
    if key[0] == "snapshot" and name not in _CACHE[key]:
        with open(os.path.join(key[1], name + ".json"), encoding="utf8") as f:
            _CACHE[key][name] = json.load(f)["elements"]
    return _CACHE[key].get(name, [])


def _hits(e, box):
    s, w, n, ee = box
    b = e.get("bounds")
    if b:
        return b["maxlat"] >= s and b["minlat"] <= n and b["maxlon"] >= w and b["minlon"] <= ee
    if "lat" in e:
        return s <= e["lat"] <= n and w <= e["lon"] <= ee
    return True


def load(name):
    els = _layer(name)
    if _VIEW is not None:
        box = _VIEW["water"] if name == "water" else _VIEW["default"]
        els = [e for e in els if _hits(e, box)]
    return els


def pts_of(geom):
    return [to_blender(g["lat"], g["lon"])[:2] for g in geom]


def stitch(segs):
    """Join open polylines (lists of lat/lon-derived points) into closed rings."""
    rings, open_ = [], [list(s) for s in segs if len(s) > 1]
    key = lambda p: (round(p[0], 3), round(p[1], 3))
    while open_:
        cur = open_.pop()
        while key(cur[0]) != key(cur[-1]):
            for i, s in enumerate(open_):
                if key(s[0]) == key(cur[-1]):
                    cur += s[1:]; open_.pop(i); break
                if key(s[-1]) == key(cur[-1]):
                    cur += s[::-1][1:]; open_.pop(i); break
                if key(s[-1]) == key(cur[0]):
                    cur = s[:-1] + cur; open_.pop(i); break
                if key(s[0]) == key(cur[0]):
                    cur = s[::-1][:-1] + cur; open_.pop(i); break
            else:
                break
        if key(cur[0]) == key(cur[-1]) and len(cur) >= 4:
            rings.append(cur[:-1])
    return rings


def rel_rings(e):
    outer = [pts_of(m["geometry"]) for m in e.get("members", []) if m.get("role") == "outer" and m.get("geometry")]
    inner = [pts_of(m["geometry"]) for m in e.get("members", []) if m.get("role") == "inner" and m.get("geometry")]
    return stitch(outer), stitch(inner)


def way_ring(e):
    p = pts_of(e["geometry"])
    if len(p) >= 4 and abs(p[0][0] - p[-1][0]) < 1e-3 and abs(p[0][1] - p[-1][1]) < 1e-3:
        return p[:-1]
    return None


def area(r):
    return 0.5 * sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))


def ccw(r):
    return r if area(r) > 0 else r[::-1]


def centroid(r):
    a = area(r)
    if abs(a) < 1e-6:
        return (sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r))
    cx = cy = 0.0
    for i in range(len(r)):
        x0, y0 = r[i]; x1, y1 = r[(i + 1) % len(r)]
        c = x0 * y1 - x1 * y0
        cx += (x0 + x1) * c; cy += (y0 + y1) * c
    return cx / (6 * a), cy / (6 * a)


def pip(pt, r):
    x, y = pt; inside = False; n = len(r)
    j = n - 1
    for i in range(n):
        xi, yi = r[i]; xj, yj = r[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def seg_dist(p, a, b):
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    qx, qy = ax + t * dx, ay + t * dy
    return math.hypot(px - qx, py - qy), (qx, qy)


def ring_dist(p, r):
    if not r:
        return 1e9           # empty ring (tile without a lake): infinitely far
    return min(seg_dist(p, r[i], r[(i + 1) % len(r)])[0] for i in range(len(r)))


def is_convex(r):
    s = 0
    for i in range(len(r)):
        a, b, c = r[i], r[(i + 1) % len(r)], r[(i + 2) % len(r)]
        cr = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if cr * area(r) < -1e-6:
            return False
    return True


class SegGrid:
    """Uniform grid over polyline segments for nearest-distance queries."""
    def __init__(self, cell=40.0):
        self.cell, self.g, self.segs = cell, {}, []

    def add_line(self, pts, tag=None):
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            idx = len(self.segs); self.segs.append((a, b, tag))
            x0, x1 = sorted((a[0], b[0])); y0, y1 = sorted((a[1], b[1]))
            for cx in range(int(x0 // self.cell), int(x1 // self.cell) + 1):
                for cy in range(int(y0 // self.cell), int(y1 // self.cell) + 1):
                    self.g.setdefault((cx, cy), []).append(idx)

    def within(self, p, r):
        """All (distance, tag) of segments closer than r."""
        out, seen = [], set()
        k = int(r // self.cell) + 1
        cx, cy = int(p[0] // self.cell), int(p[1] // self.cell)
        for i in range(cx - k, cx + k + 1):
            for j in range(cy - k, cy + k + 1):
                for idx in self.g.get((i, j), ()):
                    if idx in seen:
                        continue
                    seen.add(idx)
                    a, b, tag = self.segs[idx]
                    d = seg_dist(p, a, b)[0]
                    if d < r:
                        out.append((d, tag))
        return out

    def nearest(self, p, rmax):
        best = (rmax, None, None)
        r = int(rmax // self.cell) + 1
        cx, cy = int(p[0] // self.cell), int(p[1] // self.cell)
        seen = set()
        for i in range(cx - r, cx + r + 1):
            for j in range(cy - r, cy + r + 1):
                for idx in self.g.get((i, j), ()):
                    if idx in seen:
                        continue
                    seen.add(idx)
                    a, b, tag = self.segs[idx]
                    d, q = seg_dist(p, a, b)
                    if d < best[0]:
                        best = (d, q, tag)
        return best


def load_buildings():
    """-> list of dict(id, ring(ccw), tags, part). Relations: outer rings only (holes ignored)."""
    out = []
    for e in load("buildings"):
        t = e.get("tags", {})
        rings = []
        if e["type"] == "way":
            r = way_ring(e)
            if r:
                rings = [r]
        elif e["type"] == "relation":
            rings = rel_rings(e)[0]
        for k, r in enumerate(rings):
            if len(r) < 3 or abs(area(r)) < 4:
                continue
            out.append({"id": e["id"] * 10 + k if e["type"] == "relation" else e["id"], "ring": ccw(r), "tags": t,
                        "part": "building:part" in t and "building" not in t})
    return out


NOLAKE = ([], [])      # tile without a lake in its context: empty outer ring (pip -> False, ring_dist -> 1e9)


def load_lake():
    """-> (outer_ring ccw, [island rings ccw]) of the biggest natural=water relation."""
    best = None
    for e in load("water"):
        if e["type"] == "relation" and e.get("tags", {}).get("water") == "lake":
            o, i = rel_rings(e)
            if o:
                best = (ccw(max(o, key=lambda r: abs(area(r)))), [ccw(r) for r in i])
    return best


def parse_roads(els):
    """OSM highway elements -> list of dict(id, pts, hw, name, tags); rail / tunnel / construction skipped."""
    out = []
    for e in els:
        t = e.get("tags", {})
        hw = t.get("highway")
        if not hw or hw in ("construction", "proposed", "corridor", "elevator") or t.get("tunnel") in ("yes", "building_passage"):
            continue
        if t.get("area") == "yes":
            continue
        out.append({"id": e["id"], "pts": pts_of(e["geometry"]), "hw": hw, "name": t.get("name", ""), "tags": t})
    return out


def road_clear_ways():
    """Fitted ways of every region (pipeline/road_clear.py: data/raw/landmarks/<region>/road_clear.json), {way id str: entry}."""
    out = {}
    for p in sorted(glob.glob(os.path.join(ROOT, "data", "raw", "landmarks", "*", "road_clear.json"))):
        with open(p, encoding="utf8") as f:
            out.update(json.load(f)["ways"])
    return out


def apply_road_clear(roads, ways):
    """Swap each fitted way for its pieces (first keeps the OSM id, later ones id*100+k). "w" = carriageway width override, read by groundgen.road_w.
    An entry made from other geometry (OSM refreshed since road_clear.py ran) is ignored."""
    out = []
    for r in roads:
        c = ways.get(str(r["id"]))
        if not c or c["n"] != len(r["pts"]) or math.hypot(c["p0"][0] - r["pts"][0][0], c["p0"][1] - r["pts"][0][1]) > 0.05:
            out.append(r)
            continue
        for k, p in enumerate(c["pieces"]):
            q = dict(r, id=r["id"] if k == 0 else r["id"] * 100 + k, pts=[tuple(v) for v in p["pts"]], hw=p["hw"] or r["hw"])
            if p["w"]:
                q["w"] = p["w"]
            out.append(q)
    return out


def load_roads():
    """-> list of dict(pts, hw, name, tags[, w]) from highways.json (rail/tunnel/construction skipped), kept off buildings and landmarks (road_clear.json)."""
    return apply_road_clear(parse_roads(load("highways")), road_clear_ways())


def load_green():
    out = []
    for e in load("green"):
        t = e.get("tags", {})
        kind = None
        if t.get("leisure") in ("park", "garden", "recreation_ground", "playground"):
            kind = "park"
        elif t.get("landuse") in ("grass", "forest", "recreation_ground", "village_green", "meadow") or t.get("natural") in ("wood", "scrub", "grassland"):
            kind = "grass"
        if not kind:
            continue
        rings = [way_ring(e)] if e["type"] == "way" else rel_rings(e)[0]
        for r in rings:
            if r and len(r) >= 3:
                out.append({"id": e["id"], "ring": ccw(r), "kind": kind, "tags": t})
    return out


def load_trees():
    return [to_blender(e["lat"], e["lon"])[:2] + (e.get("tags", {}),) for e in load("trees")]

"""D29 makeregion: existing-region match, shared frame, region config (pipeline/regions/<id>.json) from a resolver candidate.

match_existing(lat, lon): a region whose origin is within MATCH_M metres, or whose area bbox holds the point, is reused
("Hồ Gươm" -> ha-noi). Frame: a NEW place within FRAME_KM of an existing region takes that region's origin (same
geo.Region frame, same global tile ids; config key "frame" = id of the frame's first region) so the player can fly from one
region into the next; tiles already in an area of another region of the frame are left out ("sharedTiles") and not rebuilt.
Only places far from every region get their own origin. make_config builds on regionsetup.propose() and adds: style by
country (fallback FALLBACK_STYLE), a whole-bbox base OSM snapshot "base" (areas + 100 m), a default detail zone,
heightsSidecar, and an n x n tile box snapped to the grid around the point for --size-km (0.4 km -> 2x2 tiles).
"""
import datetime, glob, math, os, sys

from ..regionsetup import geocode as GC
from ..regionsetup.propose import propose, slug

PIPE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PIPE not in sys.path:
    sys.path.insert(0, PIPE)
import geo  # noqa: E402
import region as R  # noqa: E402

MATCH_M = 500.0
FRAME_KM = 30.0
STYLES = {"vn": "hanoi"}           # country -> pipeline/styles/<name>.py
FALLBACK_STYLE = "hanoi"           # only style written so far (D29: others to come)
SNAP_MARGIN = 100.0
TILE = 200.0


def haversine_m(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742000.0 * math.asin(min(1.0, math.sqrt(h)))


def existing_regions():
    out = []
    for p in sorted(glob.glob(os.path.join(R.REGIONS_DIR, "*.json"))):
        rid = os.path.splitext(os.path.basename(p))[0]
        try:
            out.append(R.load(rid))
        except Exception:          # a broken config must not block resolving
            continue
    return out


def frame_of(rc):
    return rc.raw.get("frame") or rc.id


def match_existing(lat, lon, tol_m=MATCH_M, regions=None):
    """-> (RegionConfig, distance_m, why) of the best matching existing region, or None."""
    best = None
    for rc in regions if regions is not None else existing_regions():
        d = haversine_m((lat, lon), (rc.geo.lat0, rc.geo.lon0))
        inside = any("bbox" in a and a["bbox"]["south"] <= lat <= a["bbox"]["north"] and a["bbox"]["west"] <= lon <= a["bbox"]["east"]
                     for a in rc.areas)
        if d <= tol_m or inside:
            why = "origin %.0f m away" % d if d <= tol_m else "inside area bbox"
            if best is None or d < best[1]:
                best = (rc, d, why)
    return best


def nearest_frame(lat, lon, regions=None, km=FRAME_KM):
    """-> (frame id, nearest RegionConfig of that frame, distance m) when an existing region origin is within km, else None."""
    best = None
    for rc in regions if regions is not None else existing_regions():
        d = haversine_m((lat, lon), (rc.geo.lat0, rc.geo.lon0))
        if d <= km * 1000 and (best is None or d < best[2]):
            best = (frame_of(rc), rc, d)
    return best


def pick_style(cc):
    s = STYLES.get((cc or "").lower(), FALLBACK_STYLE)
    if not os.path.exists(os.path.join(PIPE, "styles", s + ".py")):
        s = FALLBACK_STYLE
    note = None if (cc or "").lower() in STYLES else "no style for country %r yet: using %r" % (cc, s)
    return s, note


def _bbox_of_rect(g, x0, z0, x1, z1):
    """Scene rect (x east, z = -north) -> lat/lon bbox."""
    s, w = g.from_scene(x0, z1)
    n, e = g.from_scene(x1, z0)
    return {"south": round(s, 6), "west": round(w, 6), "north": round(n, 6), "east": round(e, 6)}


def snapped_box(g, lat, lon, size_km):
    """n x n tiles (n = size/200 m) nearest the point, 1 m inside the tile edges -> (bbox, scene rect)."""
    e, nn = g.east_north(lat, lon)
    x, z = e, -nn
    n = max(1, int(round(size_km * 1000.0 / TILE)))
    tx0, tz0 = int(math.floor(x / TILE - n / 2.0 + 0.5)), int(math.floor(z / TILE - n / 2.0 + 0.5))
    r = (tx0 * TILE + 1, tz0 * TILE + 1, (tx0 + n) * TILE - 1, (tz0 + n) * TILE - 1)
    return _bbox_of_rect(g, *r), r


def _grow(b, origin, m):
    g = geo.Region(origin)
    e0, n0 = g.east_north(b["south"], b["west"])
    e1, n1 = g.east_north(b["north"], b["east"])
    return _bbox_of_rect(g, e0 - m, -(n1 + m), e1 + m, -(n0 - m))


def make_config(cand, query=None, size_km=None, rid=None, with_coverage=True, today=None, regions=None, own_frame=False):
    """-> (config dict validated by region.RegionConfig, proposal dict, notes list). Config keys beyond region.py's schema:
    frame, sharedTiles, heightsSidecar, makeregion (all ignored by RegionConfig)."""
    regions = existing_regions() if regions is None else regions
    p = propose(cand, query=query, with_coverage=with_coverage)
    reg = p["region"]
    notes = [n for n in p["notes"] if "pick another id" not in n and "only 'hanoi'" not in n]
    if rid:
        reg["id"] = slug(rid)
    rid = reg["id"]
    fr = None if own_frame else nearest_frame(cand["lat"], cand["lon"], regions)
    if fr:
        frame, near, dist = fr
        reg["origin"] = dict(near.raw["origin"])                 # exact copy: same frame, same global tile ids
        reg["frame"] = frame
        notes.append("joins frame %s (origin of %s, %.1f km away): same tile grid" % (frame, near.id, dist / 1000))
    else:
        reg["frame"] = rid
    g = geo.Region(reg["origin"])
    if size_km:
        bbox, rect = snapped_box(g, cand["lat"], cand["lon"], float(size_km))
    else:
        bbox = reg["areas"][0]["bbox"]                            # proposal box (lat/lon, frame independent)
        e0, n0 = g.east_north(bbox["south"], bbox["west"])
        e1, n1 = g.east_north(bbox["north"], bbox["east"])
        rect = (e0, -n1, e1, -n0)
    ex, nz = g.east_north(cand["lat"], cand["lon"])
    reg["spawns"] = [{"id": rid, "name": cand["name"], "x": round(ex, 1), "y": 28, "z": round(-nz, 1), "yaw": 0}]
    info = "makeregion from %r (%s)" % (query or cand["name"], "%.2f km box snapped to tiles" % size_km if size_km else cand.get("kind"))
    tmp = R.RegionConfig(dict(reg, areas=[{"id": "core", "bbox": bbox}]), "<tmp>")
    want = tmp.tiles_of_bbox((bbox["south"], bbox["west"], bbox["north"], bbox["east"]))
    shared = {}
    if fr:
        for o in regions:
            if frame_of(o) == reg["frame"] and o.id != rid:
                ks = sorted(set(want) & set(o.area_tiles()))
                if ks:
                    shared[o.id] = [o.tkey(t) for t in ks]
    taken = {tuple(int(v) for v in k.split("_")) for ks in shared.values() for k in ks}
    own = sorted(t for t in want if t not in taken)
    if shared:
        reg["areas"] = [{"id": "t%d_%d" % t, "info": info, "tiles": [t[0], t[1], t[0], t[1]]} for t in own]
        reg["sharedTiles"] = shared
        notes.append("%d tile(s) already in %s: shared, not rebuilt" % (len(taken & set(want)), ", ".join(sorted(shared))))
    else:
        reg["areas"] = [{"id": "core", "info": info, "bbox": bbox}]
    style, sn = pick_style(cand.get("country_code"))
    reg["style"] = style
    if sn:
        notes.append(sn)
    day = today or datetime.date.today().isoformat()
    reg["osm"]["snapshots"] = {"base": {"dir": "base", "fetched": day, "cover": "intersects", "bbox": _grow(bbox, reg["origin"], SNAP_MARGIN),
                                        "info": "whole-bbox snapshot (areas + 100 m) fetched by makeregion; tiles use it, no per-tile refetch"}}
    reg["detailZones"] = [{"id": "core", "kit": "facade-edges", "streets": [],
                           "info": "default zone from makeregion: facade kit only near a lake (zone.classify), within the region box",
                           "within": {"maxAbsEast": round(max(abs(rect[0]), abs(rect[2]))), "maxAbsNorth": round(max(abs(rect[1]), abs(rect[3])))},
                           "nearWater": {"water": "lake", "maxDist": 110.0},
                           "edge": {"minLen": 3.0, "streetMaxDist": 20.0, "facingMin": 0.3}}]
    reg["landmarks"] = {}
    reg["heightsSidecar"] = "data/raw/heights/%s.json" % rid
    reg["makeregion"] = {"query": query, "label": cand.get("label"), "country": cand.get("country_code"), "kind": cand.get("kind"),
                         "point": {"lat": cand["lat"], "lon": cand["lon"]}, "sizeKm": size_km, "created": day}
    if own:
        R.RegionConfig(reg, "<makeregion %s>" % rid)
    else:
        notes.append("every tile is already built in %s: nothing new to build" % ", ".join(sorted(shared)))
    if os.path.exists(os.path.join(R.REGIONS_DIR, rid + ".json")):
        notes.append("region id %r already exists: it is reused as is (pass --id for a new one)" % rid)
    return reg, p, notes


def joins(reg, regions=None):
    """Region the config joins (other region of the same frame, nearest origin first), or None."""
    fr = reg.get("frame")
    for o in regions if regions is not None else existing_regions():
        if o.id != reg.get("id") and frame_of(o) == fr:
            return o
    return None


def write_config(reg):
    from .core import write_json_atomic
    p = os.path.join(R.REGIONS_DIR, reg["id"] + ".json")
    write_json_atomic(p, reg)
    return p


def candidate_near(cands, lat, lon, max_m=150.0):
    best = min(cands, key=lambda c: haversine_m((lat, lon), (c["lat"], c["lon"])), default=None)
    return best if best and haversine_m((lat, lon), (best["lat"], best["lon"])) <= max_m else None


def synthetic_candidate(lat, lon, name):
    """UI pick with no cached candidate: a bare point (kind 'other', 1.5 km box unless --size-km)."""
    nm = (name or "").split(" — ")[0].strip() or "%.4f,%.4f" % (lat, lon)
    ctx = (name or "").split(" — ")[1] if " — " in (name or "") else ""
    cc = GC.country_hint(GC.fold(name or "")) or ""
    return {"name": nm, "label": name or nm, "context": ctx, "lat": lat, "lon": lon, "kind": "other", "category": "", "type": "",
            "country_code": cc, "bbox": None, "score": 0.0, "route": "pick"}

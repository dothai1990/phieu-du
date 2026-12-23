"""D29 region proposal: resolver candidate -> D18 region config (pipeline/regions/<id>.json schema) + tiles + coverage hints.

propose(candidate, query=None, coverage=True) -> {"region": <config validated by pipeline/region.py RegionConfig>,
                                                   "tiles": {...}, "coverage": {...}, "candidate": {...}, "notes": [...]}
Box size by place kind (geocode.type_info): lake / landmark / temple / street ~1.5 x 1.5 km, district / city / nature
~3 x 3 km; a lake/landmark/temple/nature area whose own OSM bbox is bigger gets that bbox + 150 m margin, capped at 4 km a side.
The proposal is NOT written into pipeline/regions/ (a person picks and copies it); the CLI can save it under data/work/.
"""
import os, re, sys

from . import coverage as COV
from .geocode import fold

PIPE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PIPE not in sys.path:
    sys.path.insert(0, PIPE)
import geo  # noqa: E402  (pipeline/geo.py: same projection the build uses)
import region as R  # noqa: E402  (validation + tile maths, read-only use)
import tiles as T  # noqa: E402

SIZE_KM = {"lake": 1.5, "landmark": 1.5, "temple": 1.5, "street": 1.5, "other": 1.5, "district": 3.0, "city": 3.0, "nature": 3.0}
GROW_KINDS = {"lake", "landmark", "nature", "temple"}   # districts/cities stay 3 km around the point
MARGIN_M = 150.0
MAX_M = 4000.0
STYLES = {"vn": "hanoi"}   # only style built so far; others fall back to "generic" (to be written)


def slug(s):
    s = re.sub(r"[^a-z0-9]+", "-", fold(s)).strip("-")
    return s[:40].strip("-") or "region"


def _box_m(c, g):
    """Half sizes (east, north) in metres and centre offset, from kind + the candidate's own bbox."""
    half = SIZE_KM.get(c.get("kind"), 1.5) * 500.0
    he = hn = half
    ce = cn = 0.0
    b = c.get("bbox")
    if b and c.get("kind") in GROW_KINDS:
        e0, n0 = g.east_north(b["south"], b["west"])
        e1, n1 = g.east_north(b["north"], b["east"])
        oe, on = (e1 - e0) / 2 + MARGIN_M, (n1 - n0) / 2 + MARGIN_M
        if oe > he or on > hn:
            ce, cn = (e0 + e1) / 2, (n0 + n1) / 2
            he, hn = min(max(he, oe), MAX_M / 2), min(max(hn, on), MAX_M / 2)
    return he, hn, ce, cn


def propose(c, query=None, with_coverage=True, alternatives=()):
    origin = {"lat": round(c["lat"], 4), "lon": round(c["lon"], 4)}
    g = geo.Region(origin)
    he, hn, ce, cn = _box_m(c, g)
    s, w = g.from_scene(ce - he, -(cn - hn))
    n, e = g.from_scene(ce + he, -(cn + hn))
    bbox = {"south": round(s, 6), "west": round(w, 6), "north": round(n, 6), "east": round(e, 6)}
    city = (c.get("context") or "").split(",")[0].strip()
    base = c["name"] if re.search(r"[a-z]", fold(c["name"])) else (c.get("name_en") or c["name"])   # CJK name -> English
    # city prefix keeps ids unique across countries ("Tây Hồ" exists in Ha Noi and Hangzhou)
    rid = slug(city + " " + base) if city and fold(city) not in fold(base) and c.get("kind") != "city" else slug(base)
    cc = (c.get("country_code") or "").lower()
    cov = COV.hints(bbox, cc, query_osm=with_coverage)
    region = {
        "id": rid,
        "name": "%s · %s" % (city, c["name"]) if city and fold(city) != fold(c["name"]) and c.get("kind") != "city" else c["name"],
        "origin": origin,
        "cell": T.CELL, "tile": T.TILE, "block": T.BLOCK,
        "style": STYLES.get(cc, "generic"),
        "areas": [{"id": "core", "info": "proposed by pipeline/regionsetup from %r (%s, %.1f x %.1f km)" % (
            query or c["name"], c.get("kind"), 2 * he / 1000, 2 * hn / 1000), "bbox": bbox}],
        "osm": {"margin": 100, "tilesDir": "tiles", "snapshots": {}, "overrides": {}},
        "detailZones": [],
        "landmarks": {},
        "spawns": [{"id": rid, "name": c["name"], "x": round(ce, 1), "y": 28, "z": round(-cn, 1), "yaw": 0}],
        "attribution": cov["attribution"],
    }
    cfg = R.RegionConfig(region, "<proposal %s>" % rid)   # raises RegionError if the schema drifts
    tl = cfg.tiles_of_bbox((bbox["south"], bbox["west"], bbox["north"], bbox["east"]))
    txs, tzs = [t[0] for t in tl], [t[1] for t in tl]
    notes = []
    if region["style"] == "generic":
        notes.append("no building style for country %r yet (only 'hanoi'); build uses generic rules" % cc)
    if os.path.exists(os.path.join(R.REGIONS_DIR, rid + ".json")):
        notes.append("region id %r already exists in pipeline/regions/: pick another id before saving" % rid)
    if c.get("kind") == "city":
        notes.append("city-sized match: box is %.0f km around the centre; pick a landmark/district for a better spot" % (2 * he / 1000))
    return {"version": 1, "query": query, "candidate": c, "alternatives": list(alternatives), "region": region,
            "tiles": {"count": len(tl), "range": [min(txs), min(tzs), max(txs), max(tzs)] if tl else None,
                      "size_km": [round(2 * he / 1000, 2), round(2 * hn / 1000, 2)]},
            "coverage": cov, "notes": notes}

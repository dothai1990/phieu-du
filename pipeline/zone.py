"""Building heights (SPEC D4), landmark exclusion and detail-zone classification. Pure Python, deterministic (seed = OSM id)."""
import json, math, os, random
import osmdata as O

FLOOR_H = 3.3
GROUND_H = 3.9  # shopfront floor
# streets whose frontage gets full tube-house facades (OSM spells Lê/Lý Thái Tổ both ways)
STREETS = ("Đinh Tiên Hoàng", "Lê Thái Tổ", "Lý Thái Tổ", "Hàng Khay", "Cầu Gỗ", "Lò Sũ", "Hàng Dầu", "Tràng Tiền", "Đinh Lễ", "Hồ Hoàn Kiếm", "Báo Khánh")
LAKE_NEAR = 110.0   # building centroid max distance to the lake shore
FACE_DIST = 20.0   # facade edge midpoint max distance to the street centreline
# landmark footprints are built by landmarks.glb: drop OSM buildings near these (name, x, y metres, radius).
# D18 P3b: the list lives in pipeline/regions/<id>.json `landmarks.cut` ([[name, x, y, r], ...]); configure(rc) fills it (empty until then: call configure before prepare).
LANDMARK_CUT = []
# OSM building ids (osmdata.load_buildings ids: way = way id, relation = rel id*10+k) of the inventory landmarks: drawn by landmarks.glb, dropped in prepare().
# Filled by configure(rc) from `landmarks.inventory` (data/raw/landmarks/<id>/inventory.json items[].osm).
LANDMARK_IDS = set()


# D18 / P3a: the detail-zone rule lives in pipeline/regions/<id>.json `detailZones[0]`; configure() overwrites the constants above from it
# (defaults above = the ha-noi rule, so v1 callers that never call configure() behave as before).
WITHIN = (700.0, 800.0)   # |east| <= , |north| <=   (metres from the region origin)
MIN_EDGE = 3.0            # facade edge shorter than this is skipped
FACING_MIN = 0.3          # edge faces the street when (street point - mid) . outward normal > FACING_MIN * distance

# D30 data-driven heights: {osm_id: {"h", "src", "conf"}} from data/raw/heights/<region>.json (pipeline/heights_sidecar.py),
# loaded by configure(rc) from the region key `heightsSidecar`; empty = v1 seeded guess for every untagged building.
HEIGHTS = {}
HEIGHTS_SRC = None
TUBE_AREA = 150.0         # footprint below this = tube-house class (same split as the guess below and bldg typology)
TUBE_MIN_FLOORS = 2
SLIVER_AREA, SLIVER_MAX_FLOORS = 40.0, 6   # 10-35 m2 OSM slivers next to towers read 8-9 floors (4 m pixels mix the neighbour's roof)
H_MAX = 120.0
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_heights(path):
    """Read a sidecar JSON (keys = OSM id, '_meta' skipped). Missing file -> {} (build still works on the guess)."""
    global HEIGHTS, HEIGHTS_SRC
    HEIGHTS, HEIGHTS_SRC = {}, None
    if not path:
        return 0
    p = path if os.path.isabs(path) else os.path.join(_ROOT, path)
    if not os.path.exists(p):
        print("zone: heights sidecar %s missing -> seeded guess (python pipeline/heights_sidecar.py <region>)" % p)
        return 0
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    HEIGHTS = {int(k): v for k, v in d.items() if not k.startswith("_") and isinstance(v, dict) and v.get("h", 0) > 0}
    HEIGHTS_SRC = p
    return len(HEIGHTS)


def configure(rc):
    """Read detailZones[0] of a region.RegionConfig (kit 'facade-edges'): streets, within, nearWater.maxDist, edge.{minLen,streetMaxDist,facingMin}; landmarks.cut -> LANDMARK_CUT."""
    global STREETS, LAKE_NEAR, FACE_DIST, WITHIN, MIN_EDGE, FACING_MIN, LANDMARK_CUT, LANDMARK_IDS
    load_heights(getattr(rc, "raw", {}).get("heightsSidecar"))
    cut = getattr(rc, "landmarks", {}).get("cut")
    if cut is not None:
        LANDMARK_CUT = [(str(n), float(x), float(y), float(r)) for n, x, y, r in cut]
    LANDMARK_IDS = set()
    inv = getattr(rc, "landmarks", {}).get("inventory")
    if inv:
        p = inv if os.path.isabs(inv) else os.path.join(_ROOT, inv)
        if not os.path.exists(p):
            print("zone: landmark inventory %s missing -> no landmark ids dropped (python pipeline/landmarks/inventory.py --region <id>)" % p)
        else:
            with open(p, encoding="utf-8") as f:
                items = json.load(f).get("items", [])
            for it in items:
                for o in it.get("osm", []):
                    if o[:1] == "w" and o[1:].isdigit():
                        LANDMARK_IDS.add(int(o[1:]))
                    elif o[:1] == "r" and o[1:].isdigit():
                        LANDMARK_IDS.update(int(o[1:]) * 10 + j for j in range(10))   # relation building = rel id*10 + ring index (osmdata.load_buildings)
    zones = [z for z in rc.detail_zones if z.get("kit") == "facade-edges"]
    if not zones:
        return
    z = zones[0]
    STREETS = tuple(z["streets"])
    LAKE_NEAR = float(z["nearWater"]["maxDist"])
    WITHIN = (float(z["within"]["maxAbsEast"]), float(z["within"]["maxAbsNorth"]))
    e = z["edge"]
    MIN_EDGE, FACE_DIST, FACING_MIN = float(e["minLen"]), float(e["streetMaxDist"]), float(e["facingMin"])


def levels_of(b):
    """-> (levels, height_m, source) per D4: height tag, then levels*3.3, then the D30 sidecar (source 'google'/'gba'), then seeded guess by footprint."""
    t = b["tags"]
    rnd = random.Random(b["id"])
    a = abs(O.area(b["ring"]))
    try:
        if "height" in t:
            h = float(str(t["height"]).split()[0].replace(",", "."))
            if 2 <= h <= 150:
                return max(1, round((h - 0.6) / FLOOR_H)), h, "height"
    except ValueError:
        pass
    try:
        if "building:levels" in t:
            n = int(float(t["building:levels"]))
            if 1 <= n <= 40:
                return n, n * FLOOR_H + 0.6, "levels"
    except ValueError:
        pass
    s = HEIGHTS.get(b["id"])
    if s:
        # satellite height: keep it, but tube houses get >= 2 floors (pixel mixing never makes a 1-storey shophouse) and nothing passes 120 m
        h = min(max(float(s["h"]), FLOOR_H + 0.6), H_MAX)
        if a < TUBE_AREA:
            h = max(h, TUBE_MIN_FLOORS * FLOOR_H + 0.6)
        if a < SLIVER_AREA:
            h = min(h, SLIVER_MAX_FLOORS * FLOOR_H + 0.6)
        n = max(1, round((h - 0.6) / FLOOR_H))
        return n, round(h, 2), str(s.get("src", "google"))
    if a < 150:
        n = rnd.choices([2, 3, 4, 5], [2, 4, 4, 2])[0]      # nhà ống
    elif a < 600:
        n = rnd.choices([3, 4, 5, 6], [2, 4, 3, 1])[0]
    elif a < 2000:
        n = rnd.choices([4, 5, 6, 8], [2, 3, 3, 2])[0]
    else:
        n = rnd.choices([5, 7, 9, 11], [2, 3, 2, 1])[0]
    return n, n * FLOOR_H + 0.6, "guess"


def prepare(buildings, lake):
    """Drop landmark/lake buildings and parts; fold explicit part heights into the parent. -> kept list with levels/height."""
    outer, islands = lake
    parts = [b for b in buildings if b["part"]]
    kept = []
    lm_rings = []   # footprints of dropped inventory landmarks: building:part ways inside them are dropped too
    for b in buildings:
        if b["part"]:
            continue
        if b["id"] in LANDMARK_IDS:
            lm_rings.append(b["ring"])
            continue
        c = O.centroid(b["ring"])
        if O.pip(c, outer) and not any(O.pip(c, i) for i in islands):
            continue  # inside the water
        if any(O.pip(c, i) for i in islands):
            continue  # island = landmarks.glb
        if any(math.hypot(c[0] - x, c[1] - y) < r for _, x, y, r in LANDMARK_CUT):
            continue
        b["c"] = c
        kept.append(b)
    for p in parts:
        if p["id"] in LANDMARK_IDS:
            continue
        c = O.centroid(p["ring"])
        if any(O.pip(c, r) for r in lm_rings):
            continue
        if "height" in p["tags"] or "building:levels" in p["tags"]:
            for b in kept:
                if O.pip(c, b["ring"]) and "height" not in b["tags"] and "building:levels" not in b["tags"]:
                    b["tags"] = dict(b["tags"], **{k: v for k, v in p["tags"].items() if k in ("height", "building:levels")})
                    break
    for b in kept:
        b["levels"], b["height"], b["hsrc"] = levels_of(b)
    return kept


def street_grid(roads):
    g = O.SegGrid(30.0)
    for r in roads:
        if any(s in r["name"] for s in STREETS):
            g.add_line(r["pts"], r["name"])
    return g


def classify(kept, lake, roads):
    """Set b['detail'] = list of facade edge indices (edge i: ring[i] -> ring[i+1]); empty list = plain block."""
    outer, _ = lake
    sg = street_grid(roads)
    n = 0
    for b in kept:
        b["detail"] = []
        c = b["c"]
        if abs(c[0]) > WITHIN[0] or abs(c[1]) > WITHIN[1]:
            continue
        if O.ring_dist(c, outer) > LAKE_NEAR:
            continue
        r = b["ring"]
        for i in range(len(r)):
            a, bb = r[i], r[(i + 1) % len(r)]
            L = math.hypot(bb[0] - a[0], bb[1] - a[1])
            if L < MIN_EDGE:
                continue
            m = ((a[0] + bb[0]) / 2, (a[1] + bb[1]) / 2)
            nx, ny = (bb[1] - a[1]) / L, -(bb[0] - a[0]) / L  # outward normal for CCW rings
            d, q, _ = sg.nearest(m, FACE_DIST)
            if q is None:
                continue
            if (q[0] - m[0]) * nx + (q[1] - m[1]) * ny > FACING_MIN * d:
                b["detail"].append(i)
        n += bool(b["detail"])
    return n

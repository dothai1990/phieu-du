"""Per-building facade reference data for the first rows along the main named streets + around big water (2026-12-24, any region).

Output: data/raw/facades/<region>.json keyed by OSM building id (way id; relation = id*10+k like osmdata.load_buildings), one record per
building with a style class and facade fields, each field = {"v": value, "src": where it comes from, "conf": 0..1}.
Optional shopfront fields (2026-12-28, NOT generated here: filled later from street photos, read by facadestyle.shop_spec): balcony none|iron|concrete|caged,
shutter louvered|panel|none, shutter_colour, awning none|fabric|metal, awning_colour, signage none|board|vertical|lightbox, sign_colour, shop open-goods|closed-shutter|
cafe|office|none, levels (photo source, conf >= 0.5). Schema + defaults: data/work/shops_1228/README.md. A rerun of this script keeps no hand-filled fields: merge them back.
Sources (all cached under data/raw/facades/cache/, same command resumes):
  - OSM tags of the base snapshot (data/raw/osm/<region>/base_*/buildings.json; Overpass, ODbL): building, building:levels,
    building:colour, roof:*, building:architecture, start_date, heritage, name, shop/amenity/office/tourism.
  - POI shopfront classes data/raw/poi/<region>.json (glass/office/hotel/eatery/shutter/civic) -> ground floor + signage.
  - Wikidata (wbgetentities) for buildings with a wikidata tag: P149 architectural style, P571 inception.
  - Wikimedia Commons geosearch (namespace File) on a 220 m grid over the zone: geotagged photos + licence/author (extmetadata),
    attached to the buildings within 45 m (camera position, not the subject: conf low). --thumbs N downloads N 640 px thumbnails.
Region-generic: origin from pipeline/regions/<id>.json, country from its "country" key or the COUNTRY_BOX table; zone = buildings
<= STREET_D m from a named main road (ROAD_CLASSES, alleys dropped by the country's ALLEY words) or <= LAKE_D m from big water
(>= WATER_MIN_A m2); no street-name lists. Street quarter: "planned" (colonial grid, big lots) when the 75th percentile footprint of
the street's first row >= PLANNED_P75 m2, else "old" (tiny tube lots). Kits by country/era: KITS (written to meta.kits, read by
pipeline/facadestyle.py). Buildings in data/raw/landmarks/inventory.json + data/raw/landmarks/<region>/inventory.json are skipped.
No Google Street View, no Mapillary. Generic User-Agent, 1 request/s, TLS on.
usage: PYTHONHASHSEED=0 python pipeline/facade_ref.py --region <id> [--offline] [--thumbs 40] [--out path]
"""
import argparse
import glob
import hashlib
import json
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = "Mozilla/5.0 (compatible; facade-ref/1.0; research script)"
PACE = 4.0              # s between uncached API calls (Commons answered 429 at 1 req/s)
LAKE_D = 115.0          # m from the lake shore: first rows around the lake
STREET_D = 26.0         # m from a main street centreline: first row of that street
ROAD_CLASSES = ("primary", "secondary", "tertiary", "pedestrian", "living_street", "residential", "unclassified")
ALLEY = {"VN": r"^(ngõ|ngách|hẻm|kiệt|hẽm)\b"}      # named alleys are not "main streets" (first row = alley houses)
WATER_MIN_A = 30000.0   # m2: water bodies that count as "the lake" (Hồ Gươm 113 000 m2)
PLANNED_P75 = 110.0     # m2: 75th percentile first-row footprint of a street above this = planned (colonial) quarter
# country by origin when the region file has no "country": (lat0, lat1, lon0, lon1); first match wins (boxes overlap)
COUNTRY_BOX = {"VN": (8.2, 23.4, 102.1, 109.6), "LA": (13.9, 22.5, 100.1, 107.7), "KH": (10.4, 14.7, 102.3, 107.7)}
# facade kits per country / era: colonial = kit for pre-1955 / heritage / planned-quarter civic lots, shophouse = kit for tube lots.
# Shader kit codes: french -> 6 (web/src/frenchfacade.js), tube -> 7. None = no kit (lots keep the generic shader).
KITS = {"VN": {"colonial": "french", "shophouse": "tube"}, "LA": {"colonial": "french", "shophouse": "tube"},
        "KH": {"colonial": "french", "shophouse": "tube"}, "*": {"colonial": None, "shophouse": None}}
# palettes (sRGB) per style: picked by a hash of the id when OSM has no building:colour
PAL = {
    "french": ["#EAD9A8", "#E3BE6E", "#F0D78C", "#ECE4CF", "#E6C45C", "#E9CFA0"],      # cream / Hanoi ochre yellow / pale yellow
    "indochine": ["#E6C45C", "#E3BE6E", "#EAD9A8"],
    "tube": ["#EDEBE4", "#D9D6CF", "#E8D6C4", "#DCE3E4", "#E9E0B9", "#E7C9C3", "#CFD9C8", "#F1EEE8", "#C9C2B6"],
    "old": ["#D8CDB4", "#C9B79A", "#E0D2B0"],
    "soviet": ["#D9D2C0", "#CFC6B0", "#C9C9BF"],
    "modern": ["#E8E8E4", "#C8CACB", "#D6D0C4", "#B9BEC2"],
    "temple": ["#E0B85A", "#C9A26B"],
}
STYLE_BASE = {"french_villa": "french", "french_office": "french", "french_shophouse": "french", "indochine": "indochine",
              "soviet_block": "soviet", "tube_shop": "tube", "old_house": "old", "modern_tower": "modern", "modern_lowrise": "modern",
              "mall": "modern", "temple": "temple"}
WINDOW = {"french": "french_tall_shutter", "indochine": "french_tall_shutter", "tube": "alu_glass_large", "old": "wood_shutter",
          "soviet": "alu_sliding_grille", "modern": "glass_curtain", "temple": "wood_lattice"}


def F(v, src, conf):
    return {"v": v, "src": src, "conf": round(conf, 2)}


# ------------------------------------------------------------------ cached HTTP
def cache_dir(region):
    d = os.path.join(ROOT, "data", "raw", "facades", "cache")
    os.makedirs(d, exist_ok=True)
    return d


def get_json(url, cdir, offline):
    key = hashlib.sha1(url.encode()).hexdigest()[:20]
    p = os.path.join(cdir, key + ".json")
    if os.path.exists(p):
        with open(p, encoding="utf8") as f:
            return json.load(f)
    if offline:
        return None
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for k in range(4):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                data = json.loads(r.read().decode("utf8"))
            break
        except Exception as ex:          # 429 / hiccup: honour Retry-After, back off long, then give up on this URL (rerun resumes)
            ra = getattr(ex, "headers", None) and ex.headers.get("Retry-After")
            wait = int(ra) if ra and str(ra).isdigit() else 30 * (k + 1)
            print("http fail", k, url[:90], ex, "wait", wait, flush=True)
            time.sleep(min(wait, 180))
    else:
        return None
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf8") as f:
        json.dump({"url": url, "data": data}, f, ensure_ascii=False)
    os.replace(tmp, p)                   # atomic: an interrupted run never leaves half a file
    time.sleep(PACE)
    with open(p, encoding="utf8") as f:
        return json.load(f)


# ------------------------------------------------------------------ region + geometry (lat/lon -> local metres around the origin)
LAT0, LON0 = 0.0, 0.0
KX, KY = 111320.0, 110540.0
COUNTRY = "*"


def setup(region):
    """Origin + country from pipeline/regions/<region>.json (sets the module globals used by xy())."""
    global LAT0, LON0, KX, COUNTRY
    with open(os.path.join(ROOT, "pipeline", "regions", region + ".json"), encoding="utf8") as f:
        cfg = json.load(f)
    LAT0, LON0 = cfg["origin"]["lat"], cfg["origin"]["lon"]
    KX = 111320.0 * math.cos(math.radians(LAT0))
    COUNTRY = cfg.get("country") or next((c for c, (a, b, c0, c1) in COUNTRY_BOX.items() if a <= LAT0 <= b and c0 <= LON0 <= c1), "*")
    return cfg


def xy(lat, lon):
    return ((lon - LON0) * KX, (lat - LAT0) * KY)


def seg_d(p, a, b):
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 < 1e-9 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def poly_d(p, pts):
    return min(seg_d(p, pts[i], pts[i + 1]) for i in range(len(pts) - 1)) if len(pts) > 1 else 1e9


def area(r):
    return 0.5 * abs(sum(r[i][0] * r[i - 1][1] - r[i - 1][0] * r[i][1] for i in range(len(r))))


def kits():
    return KITS.get(COUNTRY, KITS["*"])


def is_main_road(t):
    nm = t.get("name", "")
    return bool(nm) and t.get("highway") in ROAD_CLASSES and not re.search(ALLEY.get(COUNTRY, r"^$a"), nm.lower())


def landmark_ids(region=None):
    """{building id as used by the pipeline}: way 'w123' -> 123, relation 'r123' -> 1230..1239 (osmdata: id*10+k).
    Global inventory + the region's own (data/raw/landmarks/<region>/inventory.json)."""
    out = set()
    items = []
    for p in [os.path.join(ROOT, "data", "raw", "landmarks", "inventory.json")] + \
             ([os.path.join(ROOT, "data", "raw", "landmarks", region, "inventory.json")] if region else []):
        if os.path.exists(p):
            with open(p, encoding="utf8") as f:
                items += json.load(f).get("items", [])
    for it in items:
        for s in it.get("osm", []):
            m = re.match(r"([wr])(\d+)$", str(s))
            if not m:
                continue
            i = int(m.group(2))
            out.update([i] if m.group(1) == "w" else [i * 10 + k for k in range(10)])
    return out


# ------------------------------------------------------------------ load
def load(region):
    base = sorted(glob.glob(os.path.join(ROOT, "data", "raw", "osm", region, "base_*")))[-1]
    rd = lambda n: json.load(open(os.path.join(base, n + ".json"), encoding="utf8"))["elements"]
    blds = []
    for e in rd("buildings"):
        t = e.get("tags", {})
        if e["type"] == "way":
            rings = [(e["id"], e.get("geometry", []))]
        elif e["type"] == "relation":
            outs = [m.get("geometry", []) for m in e.get("members", []) if m.get("role") == "outer"]
            rings = [(e["id"] * 10 + k, g) for k, g in enumerate(outs)]
        else:
            continue
        for bid, g in rings:
            r = [xy(q["lat"], q["lon"]) for q in g if q]
            if len(r) < 3 or area(r) < 4 or ("building:part" in t and "building" not in t):
                continue
            lat = sum(q["lat"] for q in g) / len(g); lon = sum(q["lon"] for q in g) / len(g)
            blds.append({"id": bid, "osm": ("r" if e["type"] == "relation" else "w") + str(e["id"]), "tags": t, "ring": r,
                         "lat": lat, "lon": lon, "c": xy(lat, lon), "area": area(r)})
    lakes = []                                                  # big water outlines (shore polylines)
    for e in rd("water"):
        gs = [m.get("geometry", []) for m in e.get("members", []) if m.get("role") == "outer"] if e["type"] == "relation" else [e.get("geometry", [])]
        for g in gs:
            r = [xy(q["lat"], q["lon"]) for q in g if q]
            if len(r) > 2 and area(r) >= WATER_MIN_A:
                lakes.append(r)
    roads = []
    for e in rd("highways"):
        t = e.get("tags", {})
        if is_main_road(t) and e.get("geometry"):
            roads.append((re.sub(r"^(phố|đường)\s+", "", t["name"], flags=re.I), [xy(q["lat"], q["lon"]) for q in e["geometry"]]))
    return base, blds, lakes, roads


def front_len(ring, rpts):
    """Length of the footprint edge whose midpoint is nearest the street (frontage, m)."""
    best = (1e9, 0.0)
    for i in range(len(ring) - 1):
        a, b = ring[i], ring[i + 1]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 1.5:
            continue
        d = poly_d(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), rpts)
        if d < best[0] - 0.5:
            best = (d, L)
    return best[1]


def hpick(bid, n, k=0):
    return int(hashlib.md5(f"{bid}:{k}".encode()).hexdigest()[:8], 16) % n


# ------------------------------------------------------------------ classify
def classify(b, quarter, d_lake, levels, poi, wd):
    """quarter: 'planned' (colonial grid) | 'old' | None. Style names keep the colonial kit name (french_*); a country without a
    colonial kit gets old_house / modern_lowrise instead."""
    s = _classify(b, quarter, d_lake, levels, poi, wd)
    if s["v"].startswith("french") and not kits()["colonial"]:
        s = F("modern_lowrise" if s["v"] == "french_office" else "old_house", s["src"] + " (no colonial kit)", s["conf"])
    return s


def _classify(b, quarter, d_lake, levels, poi, wd):
    t = b["tags"]; bt = t.get("building", "yes"); nm = (t.get("name", "") + " " + t.get("name:en", "")).lower()
    a = b["area"]; arch = (t.get("building:architecture", "") + " " + " ".join(wd.get("styles", []))).lower()
    sd = str(t.get("start_date", wd.get("inception", "")))[:4]
    yr = int(sd) if sd.isdigit() else None
    pc = (poi or {}).get("class")
    if bt in ("temple", "shrine", "pagoda", "church") or t.get("amenity") == "place_of_worship" or "religion" in t \
            or re.search(r"\b(đền|chùa|đình|miếu|temple|pagoda)\b", nm):
        return F("temple", "osm:building/amenity/name", 0.9)
    if t.get("shop") in ("mall", "department_store") or ("plaza" in nm and a > 1200) or "trung tâm thương mại" in nm:
        return F("mall", "osm:shop/name", 0.8)
    if re.search(r"french|colonial|neoclass|beaux|pháp|thuộc địa", arch):
        return F("french_office" if a > 400 else "french_villa", "osm/wikidata:architecture", 0.85)
    if re.search(r"indochin|đông dương|art deco", arch):
        return F("indochine", "osm/wikidata:architecture", 0.85)
    if re.search(r"tập thể|ktt\b|khu tập thể", nm):
        return F("soviet_block", "osm:name", 0.8)
    if (yr and yr < 1955) or t.get("heritage") or t.get("historic"):
        if levels and levels >= 7:
            return F("modern_lowrise", "osm:heritage but >= 7 levels", 0.4)
        sty = "french_office" if a > 380 else "french_villa" if bt in ("house", "detached") or (quarter == "planned" and a > 160) \
            else "french_shophouse"
        return F(sty, "osm:start_date<1955/heritage", 0.7)
    if levels and levels >= 9:
        return F("modern_tower", "osm:building:levels>=9", 0.75)
    if re.search(r"hotel|khách sạn|bank|ngân hàng|tower|tòa nhà|building|office|vietcombank|bidv|agribank|techcombank", nm) \
            or pc in ("hotel", "office", "glass") and a > 300:
        if levels is None or levels >= 5 or a > 600:
            return F("modern_tower" if (levels or 0) >= 9 else "modern_lowrise", "osm:name/poi class", 0.55)
    if yr and 1955 <= yr < 1990 and bt in ("apartments", "residential") and a > 300:
        return F("soviet_block", "osm:start_date 1955-1990 + apartments", 0.6)
    if bt in ("apartments", "residential") and a > 500 and (levels or 5) <= 6:
        return F("soviet_block", "osm:apartments, big footprint", 0.35)
    if bt in ("government", "office", "school", "hospital", "university", "civic") and (levels or 3) <= 5:
        if quarter == "planned" or d_lake < 200:
            return F("french_office", "rule:civic building in the French quarter", 0.45)
        return F("modern_lowrise", "rule:civic building", 0.35)
    if quarter == "planned":
        if a > 300 and (levels or 3) <= 5:
            return F("french_office", "rule:French-quarter street, big footprint, <= 5 levels", 0.45)
        if 110 < a <= 300 and (levels or 3) <= 4:
            return F("french_shophouse", "rule:French-quarter street, mid footprint", 0.35)
        if a > 600:
            return F("modern_lowrise", "rule:French-quarter street, very big", 0.35)
        return F("tube_shop", "rule:French-quarter street, small lot", 0.4)
    if a > 700 and (levels or 5) >= 5:
        return F("modern_lowrise", "rule:big footprint", 0.4)
    if levels is not None and levels <= 2 and a < 160 and quarter == "old":
        return F("old_house", "rule:old-quarter street, <= 2 levels", 0.45)
    return F("tube_shop", "rule:default shophouse (1990s-2000s rebuilt tube house)", 0.4)


def facade_fields(b, sty, quarter, front, levels, poi, d_lake=1e9):
    t = b["tags"]; base = STYLE_BASE[sty]; bid = b["id"]
    out = {}
    c = t.get("building:colour")
    out["colour"] = F(c.upper(), "osm:building:colour", 0.9) if c and re.match(r"#[0-9a-fA-F]{6}$", c) else \
        F(PAL[base][hpick(bid, len(PAL[base]))], "palette:" + base, 0.3)
    if t.get("roof:colour"):
        out["roof_colour"] = F(t["roof:colour"], "osm:roof:colour", 0.9)
    if t.get("roof:shape"):
        out["roof_shape"] = F(t["roof:shape"], "osm:roof:shape", 0.9)
    elif base in ("french", "indochine"):
        out["roof_shape"] = F("hipped" if sty != "french_shophouse" else "flat_balustrade", "rule:" + sty, 0.35)
    win = WINDOW[base]
    if sty == "modern_lowrise" and hpick(bid, 3, 5) == 0:
        win = "stone_punched"                        # stone-clad hotel/bank with punched windows
    out["window"] = F(win, "rule:" + sty, 0.4)
    if base in ("french", "indochine"):
        out["window_head"] = F("arched" if hpick(bid, 3, 2) == 0 or sty == "french_office" else "flat", "rule:hash", 0.25)
        out["shutter_colour"] = F(["#4E7A55", "#5E7F4A", "#6B4A32"][hpick(bid, 3, 3)], "palette:shutter", 0.25)
    pc = (poi or {}).get("class")
    if base in ("french", "indochine") and d_lake <= 80.0 and front > 20:
        g = F("arcade", "rule:water-front colonial block, frontage > 20 m", 0.3)
    elif pc in ("glass", "office", "hotel"):
        g = F("shopfront_glass", "poi:" + pc, 0.7)
    elif pc == "eatery":
        g = F("open_eatery", "poi:eatery", 0.7)
    elif pc == "shutter":
        g = F("rolling_shutter", "poi:shutter", 0.7)
    elif pc == "civic":
        g = F("door", "poi:civic", 0.7)
    else:
        g = F({"french": "shopfront_glass", "indochine": "door", "tube": "rolling_shutter", "old": "wood_doors", "soviet": "rolling_shutter",
               "modern": "shopfront_glass", "temple": "wood_doors"}[base], "rule:" + sty, 0.3)
    out["ground"] = g
    bw = {"french": 3.4, "indochine": 3.6, "tube": 4.2, "old": 2.6, "soviet": 3.0, "modern": 1.6, "temple": 3.0}[base]
    out["bays"] = F(max(1, round(front / bw)) if front > 0 else 1, "rule:frontage %.1f m / %.1f m" % (front, bw), 0.4)
    out["balcony"] = F({"french": "stone_balustrade", "indochine": "iron_rail", "tube": "glass_steel", "old": "none", "soviet": "long_concrete",
                        "modern": "none", "temple": "none"}[base], "rule:" + sty, 0.3)
    out["signage"] = F({"french": "low", "indochine": "low", "tube": "high", "old": "medium", "soviet": "medium", "modern": "medium",
                        "temple": "none"}[base] if pc != "civic" else "none", "rule/poi", 0.4)
    out["levels"] = F(levels, "osm:building:levels", 0.9) if levels else F(None, "none", 0.0)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", default="ha-noi")
    ap.add_argument("--offline", action="store_true", help="use only the cache (no network)")
    ap.add_argument("--thumbs", type=int, default=40)
    ap.add_argument("--out", default="", help="output path (default data/raw/facades/<region>.json)")
    a = ap.parse_args()
    setup(a.region)
    cdir = cache_dir(a.region)
    base, blds, lakes, roads = load(a.region)
    skip = landmark_ids(a.region)
    pp = os.path.join(ROOT, "data", "raw", "poi", a.region + ".json")
    poi = json.load(open(pp, encoding="utf8")) if os.path.exists(pp) else {}
    zone = []
    for b in blds:
        dl = min((poly_d(b["c"], lk) for lk in lakes), default=1e9)
        best = min(((poly_d(b["c"], pts), s) for s, pts in roads), default=(1e9, None))
        if dl <= LAKE_D or best[0] <= STREET_D:
            b["d_lake"] = dl; b["street"] = best[1] if best[0] <= STREET_D * 1.6 else None
            b["rpts"] = next((pts for s, pts in roads if s == best[1] and poly_d(b["c"], pts) == best[0]), None)
            zone.append(b)
    zone.sort(key=lambda b: b["id"])
    qa = {}                                                     # street quarter from the first-row lot sizes (no name lists)
    for b in zone:
        if b["street"]:
            qa.setdefault(b["street"], []).append(b["area"])
    quarter = {s: ("planned" if sorted(v)[int(len(v) * 0.75)] >= PLANNED_P75 else "old") for s, v in qa.items()}
    print("zone", len(zone), "landmarks skipped", sum(1 for b in zone if b["id"] in skip), flush=True)
    # Wikidata
    wd = {}
    qids = sorted({b["tags"]["wikidata"] for b in zone if re.match(r"Q\d+$", b["tags"].get("wikidata", ""))})
    styleq = set()
    for i in range(0, len(qids), 40):
        u = "https://www.wikidata.org/w/api.php?action=wbgetentities&format=json&props=claims|labels&languages=vi|en&ids=" + "|".join(qids[i:i + 40])
        j = get_json(u, cdir, a.offline)
        for q, ent in ((j or {}).get("data", {}).get("entities", {}) or {}).items():
            cl = ent.get("claims", {})
            sts = [c["mainsnak"]["datavalue"]["value"]["id"] for c in cl.get("P149", []) if c["mainsnak"].get("datavalue")]
            inc = [c["mainsnak"]["datavalue"]["value"]["time"][1:5] for c in cl.get("P571", []) if c["mainsnak"].get("datavalue")]
            wd[q] = {"style_q": sts, "inception": inc[0] if inc else ""}
            styleq.update(sts)
    lab = {}
    sq = sorted(styleq)
    for i in range(0, len(sq), 40):
        u = "https://www.wikidata.org/w/api.php?action=wbgetentities&format=json&props=labels&languages=en&ids=" + "|".join(sq[i:i + 40])
        j = get_json(u, cdir, a.offline)
        for q, ent in ((j or {}).get("data", {}).get("entities", {}) or {}).items():
            lab[q] = ent.get("labels", {}).get("en", {}).get("value", q)
    for v in wd.values():
        v["styles"] = [lab.get(q, q) for q in v["style_q"]]
    # Commons geotagged photos on a grid over the zone
    xs = [b["c"][0] for b in zone]; ys = [b["c"][1] for b in zone]
    photos = {}
    if zone:
        step = 300.0
        x0 = math.floor(min(xs) / step) * step; y0 = math.floor(min(ys) / step) * step     # grid anchored to the origin: cache-stable
        gx = int((max(xs) - x0) / step) + 1; gy = int((max(ys) - y0) / step) + 1
        for ix in range(gx + 1):
            for iy in range(gy + 1):
                x = x0 + ix * step; y = y0 + iy * step
                if min(math.hypot(x - bx, y - by) for bx, by in zip(xs, ys)) > 220:
                    continue
                lat = LAT0 + y / KY; lon = LON0 + x / KX
                u = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&list=geosearch&gsnamespace=6&gslimit=100"
                     f"&gsradius=220&gscoord={lat:.6f}|{lon:.6f}")
                j = get_json(u, cdir, a.offline)
                for g in ((j or {}).get("data", {}).get("query", {}) or {}).get("geosearch", []):
                    if re.search(r"\.(jpe?g|png)$", g["title"], re.I):
                        photos[g["title"]] = {"title": g["title"], "lat": g["lat"], "lon": g["lon"]}
        titles = sorted(photos)
        for i in range(0, len(titles), 40):
            u = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&prop=imageinfo&iiprop=url|extmetadata&iiurlwidth=640"
                 "&iiextmetadatafilter=LicenseShortName|Artist|DateTimeOriginal|GPSMapDatumv|ImageDescription&titles="
                 + urllib.parse.quote("|".join(titles[i:i + 40]), safe="|"))
            j = get_json(u, cdir, a.offline)
            for pg in ((j or {}).get("data", {}).get("query", {}) or {}).get("pages", {}).values():
                ii = (pg.get("imageinfo") or [{}])[0]; md = ii.get("extmetadata") if isinstance(ii.get("extmetadata"), dict) else {}   # Commons: [] when empty
                if pg.get("title") in photos:
                    photos[pg["title"]].update({"url": ii.get("descriptionurl"), "thumb": ii.get("thumburl"),
                                                "lic": md.get("LicenseShortName", {}).get("value", ""),
                                                "author": re.sub("<[^>]+>", "", md.get("Artist", {}).get("value", ""))[:80],
                                                "date": md.get("DateTimeOriginal", {}).get("value", "")[:10]})
    plist = [p for p in photos.values() if p.get("lic") and re.search(r"CC|Public domain|PD", p["lic"], re.I)]
    for p in plist:
        p["xy"] = xy(p["lat"], p["lon"])
    out = {}
    stats = {}
    for b in zone:
        if b["id"] in skip:
            continue
        t = b["tags"]
        lv = t.get("building:levels", "")
        levels = int(float(lv)) if re.match(r"^\d+(\.\d+)?$", lv) else None
        q = t.get("wikidata", "")
        w = wd.get(q, {})
        pz = poi.get(str(b["id"]))
        qt = quarter.get(b["street"])
        sty = classify(b, qt, b["d_lake"], levels, pz, w)
        front = front_len(b["ring"], b["rpts"]) if b["rpts"] else math.sqrt(b["area"])
        rec = {"osm": b["osm"], "name": t.get("name", ""), "street": b["street"], "lat": round(b["lat"], 7), "lon": round(b["lon"], 7),
               "area_m2": round(b["area"], 1), "frontage_m": round(front, 1), "d_lake_m": round(min(b["d_lake"], 9999), 1),
               "osm_tags": {k: v for k, v in sorted(t.items()) if k.split(":")[0] in ("building", "roof", "start_date", "heritage", "historic",
                                                                                  "name", "shop", "amenity", "office", "tourism", "wikidata")},
               "style": sty}
        if w:
            rec["wikidata"] = {"id": q, "styles": w.get("styles", []), "inception": w.get("inception", "")}
        rec["quarter"] = qt
        rec.update(facade_fields(b, sty["v"], qt, front, levels, pz, b["d_lake"]))
        near = sorted(((math.hypot(p["xy"][0] - b["c"][0], p["xy"][1] - b["c"][1]), p) for p in plist), key=lambda x: (x[0], x[1]["title"]))
        rec["photos"] = [{"title": p["title"], "url": p.get("url"), "thumb": p.get("thumb"), "lic": p["lic"], "author": p.get("author", ""),
                          "date": p.get("date", ""), "dist_m": round(d, 1), "conf": 0.2} for d, p in near[:3] if d <= 45]
        out[str(b["id"])] = rec
        stats[sty["v"]] = stats.get(sty["v"], 0) + 1
    od = os.path.join(ROOT, "data", "raw", "facades")
    meta = {"region": a.region, "snapshot": os.path.basename(base), "made": "pipeline/facade_ref.py", "country": COUNTRY, "kits": kits(),
            "zone": {"lake_m": LAKE_D, "street_m": STREET_D, "water_min_m2": WATER_MIN_A, "road_classes": list(ROAD_CLASSES),
                     "planned_p75_m2": PLANNED_P75, "quarters": dict(sorted(quarter.items()))}, "counts": dict(sorted(stats.items())), "photos_cc": len(plist), "landmarks_skipped": sorted(skip & {b["id"] for b in zone}),
            "licence": "OSM ODbL; Wikidata CC0; photos: own licence per entry (Commons)"}
    dst = a.out or os.path.join(od, a.region + ".json")
    tmp = dst + ".tmp"
    with open(tmp, "w", encoding="utf8") as f:
        json.dump({"meta": meta, "buildings": out}, f, ensure_ascii=False, indent=0, sort_keys=True)
    os.replace(tmp, dst)
    print("buildings", len(out), "counts", meta["counts"], "cc photos", len(plist), flush=True)
    # thumbnails of photos attached to lake-front buildings (for checking the classes by eye)
    if a.thumbs > 0 and not a.offline:
        td = os.path.join(od, "thumbs"); os.makedirs(td, exist_ok=True)
        seen = []
        for k, r in sorted(out.items(), key=lambda kv: kv[1]["d_lake_m"]):
            for p in r["photos"]:
                if p["thumb"] and p["title"] not in seen:
                    seen.append(p["title"])
        for ttl in seen[:a.thumbs]:
            fn = os.path.join(td, re.sub(r"[^A-Za-z0-9._-]+", "_", ttl[5:])[:90])
            if os.path.exists(fn):
                continue
            u = photos[ttl]["thumb"]
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=40) as r:
                    data = r.read()
                with open(fn + ".tmp", "wb") as f:
                    f.write(data)
                os.replace(fn + ".tmp", fn)
            except Exception as ex:
                print("thumb fail", ttl, ex, flush=True)
            time.sleep(PACE)
    return 0


if __name__ == "__main__":
    sys.exit(main())

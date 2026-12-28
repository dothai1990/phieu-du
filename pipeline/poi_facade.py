"""POI -> broad ground-floor facade class per OSM building (SPEC D25 / D29 round 2): data/raw/poi/<region>.json = {osm_id: {class, srcs, conf, n}}.

Only a generic "feel" is taken from the data (glass shopfront / roller shutter / open eatery / office / hotel lobby / civic), never a name,
brand, colour pair or trade-specific prop (D25). Houses without a class keep the typical random fronts (D23).

Sources (cached, no network unless --fetch):
  data/raw/poi/<region>/osm_pois.json        Overpass JSON (shop / amenity / craft / office / tourism / named leisure), ODbL
  data/raw/poi/<region>/overture_places.json Overture Places rows (wkt, confidence, basic_category), CDLA-Permissive 2.0; only confidence >= 0.8
  Missing files are first copied from experiments/realdata/cache/{osm_pois_full,overture_places_full}.json (round-2 feasibility caches).
Assignment: POI inside a building polygon -> that building; else the nearest facade within 5 m. Small houses (12..300 m2) -> the class goes
to every lot of the house. Big blocks (> 300 m2: rows split into lots, the post office...) -> entry has "big": true + "pts" [[x, y, code, w]]
(Blender metres): bldg.py gives a lot only the class of the POIs inside it or within 5 m of its ring (a point inside a block does not say
which shop is on the street; lots without a nearby POI stay typical). Mixed classes -> ground-floor priority rule (`pick`).
Deterministic: same inputs -> byte-identical JSON (sorted keys, rounded numbers).

  python pipeline/poi_facade.py --region ha-noi [--fetch] [--check]
"""
import json, math, os, re, shutil, sys, collections as C

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

CLASSES = ["glass", "shutter", "eatery", "office", "hotel", "civic"]       # code = index + 1 (0 = no data / typical front)
CODE = {c: i + 1 for i, c in enumerate(CLASSES)}
MAX_AREA = 300.0      # m2: only small houses (shophouses) get a class
MIN_AREA = 12.0       # slivers / kiosks drawn as buildings
NEAR_M = 5.0          # POI outside every polygon: nearest facade within this distance
OV_CONF = 0.8

# ---- category tables (round-2 s19_poi_facade.py; broad groups only)
OSM_SHOP = {"clothes": "glass", "shoes": "glass", "bag": "glass", "jewelry": "glass", "mobile_phone": "glass", "cosmetics": "glass", "beauty": "glass", "hairdresser": "glass",
            "massage": "glass", "gift": "glass", "books": "glass", "art": "glass", "photo": "glass", "optician": "glass", "department_store": "glass", "supermarket": "glass",
            "travel_agency": "glass", "perfumery": "glass", "florist": "glass", "electronics": "glass", "computer": "glass", "watches": "glass", "boutique": "glass",
            "tailor": "glass", "variety_store": "glass", "outdoor": "glass", "sports": "glass", "stationery": "glass", "fabric": "glass", "furniture": "glass",
            "convenience": "shutter", "motorcycle": "shutter", "hardware": "shutter", "laundry": "shutter", "dry_cleaning": "shutter", "copyshop": "shutter", "car_repair": "shutter",
            "bicycle": "shutter", "wholesale": "shutter", "mobile_phone_repair": "shutter", "greengrocer": "shutter", "butcher": "shutter", "alcohol": "shutter", "general": "shutter",
            "doityourself": "shutter", "car_parts": "shutter", "motorcycle_repair": "shutter",
            "bakery": "eatery", "coffee": "eatery", "confectionery": "eatery", "beverages": "eatery", "ice_cream": "eatery", "tea": "eatery", "deli": "eatery", "pastry": "eatery"}
OSM_AMEN = {"restaurant": "eatery", "cafe": "eatery", "bar": "eatery", "pub": "eatery", "fast_food": "eatery", "ice_cream": "eatery", "food_court": "eatery", "biergarten": "eatery",
            "nightclub": "eatery", "bank": "office", "bureau_de_change": "office", "post_office": "office", "police": "office", "townhall": "office", "courthouse": "office",
            "embassy": "office", "language_school": "office", "pharmacy": "glass", "clinic": "glass", "dentist": "glass", "doctors": "glass", "veterinary": "glass",
            "school": "civic", "kindergarten": "civic", "college": "civic", "university": "civic", "place_of_worship": "civic", "hospital": "civic", "theatre": "civic",
            "library": "civic", "cinema": "civic", "arts_centre": "civic", "community_centre": "civic", "marketplace": "shutter", "bicycle_rental": "shutter"}
OSM_TOUR = {"hotel": "hotel", "hostel": "hotel", "guest_house": "hotel", "motel": "hotel", "apartment": "hotel", "museum": "civic", "gallery": "glass", "information": "glass"}
OSM_SKIP_AMEN = {"atm", "bench", "toilets", "drinking_water", "parking", "fountain", "parking_entrance", "waste_basket", "shelter", "taxi", "bicycle_parking",
                 "motorcycle_parking", "charging_station", "fuel", "vending_machine", "telephone", "post_box", "recycling", "clock", "loading_dock"}
OV_BASIC = {"hotel": "hotel", "lodging": "hotel", "private_lodging": "hotel", "restaurant": "eatery", "coffee_shop": "eatery", "cafe": "eatery", "bar": "eatery",
            "casual_eatery": "eatery", "fast_food_restaurant": "eatery", "non_alcoholic_beverage_venue": "eatery", "smoothie_juice_bar": "eatery", "music_venue": "eatery",
            "food_and_beverage_store": "shutter", "convenience_store": "shutter", "hardware_home_and_garden_store": "shutter", "auto_dealer": "shutter", "home_service": "shutter",
            "manufacturer": "shutter", "fashion_and_apparel_store": "glass", "personal_or_beauty_service": "glass", "wellness_service": "glass", "shopping": "glass",
            "electronics_store": "glass", "flowers_and_gifts_store": "glass", "books_music_and_video_store": "glass", "arts_crafts_and_hobby_store": "glass",
            "personal_care_and_beauty_store": "glass", "art_gallery": "glass", "travel_service": "glass", "professional_service": "office", "real_estate_service": "office",
            "bank_or_credit_union": "office", "financial_service": "office", "government_office": "office", "event_or_party_service": "office",
            "elementary_school": "civic", "specialty_school": "civic", "historic_site": "civic", "hospital": "civic", "arts_and_entertainment": "civic"}
GROUND = ("eatery", "glass", "shutter")     # street-level trades: win over upper-floor uses (hotel rooms, offices)


def cls_osm(t):
    if "shop" in t:
        return OSM_SHOP.get(t["shop"], "glass")
    a = t.get("amenity")
    if a:
        if a in OSM_SKIP_AMEN:
            return None
        return OSM_AMEN.get(a, "glass" if t.get("name") else None)
    if "tourism" in t:
        return OSM_TOUR.get(t["tourism"])
    if "office" in t:
        return "office"
    if "craft" in t:
        return "shutter"
    return None


def pick(votes):
    """votes: [(src, class, weight)] of one building -> (class, srcs, conf) by the ground-floor priority rule:
    1) any street-level trade (eatery / glass / shutter) wins over hotel / office / civic (those live upstairs or behind; 45 % of houses mix);
       among them the highest summed weight, ties -> eatery > glass > shutter;
    2) else civic if its weight >= the rest together (a small temple / school house), else hotel (a lobby door) if present, else office."""
    sc = C.defaultdict(float)
    for _, c, w in votes:
        sc[c] += w
    tot = sum(sc.values())
    g = [c for c in GROUND if sc.get(c)]
    if g:
        win = max(g, key=lambda c: (round(sc[c], 6), -GROUND.index(c)))
    elif sc.get("civic", 0) >= tot - sc.get("civic", 0):
        win = "civic"
    elif sc.get("hotel"):
        win = "hotel"
    else:
        win = "office"
    srcs = sorted({s for s, c, _ in votes if c == win})
    return win, srcs, round(sc[win] / tot, 3)


# ---- sources
def src_dir(region):
    return os.path.join(ROOT, "data", "raw", "poi", region)


def out_path(region):
    return os.path.join(ROOT, "data", "raw", "poi", region + ".json")


EXP = os.path.join(ROOT, "experiments", "realdata", "cache")


def ensure_sources(region, fetch=False, bbox=None):
    d = src_dir(region); os.makedirs(d, exist_ok=True)
    for name, exp in (("osm_pois.json", "osm_pois_full.json"), ("overture_places.json", "overture_places_full.json")):
        p = os.path.join(d, name)
        if os.path.exists(p):
            continue
        if not fetch and os.path.exists(os.path.join(EXP, exp)):
            shutil.copyfile(os.path.join(EXP, exp), p)
            print("copied", exp, "->", p)
        elif fetch:
            (fetch_osm if name.startswith("osm") else fetch_overture)(p, bbox)
        else:
            raise SystemExit("missing %s (run with --fetch)" % p)


def fetch_osm(path, bbox):
    """Overpass, same query as experiments/realdata/s18_poi_full.py (3 mirrors)."""
    import urllib.parse, urllib.request
    S, W, N, E = bbox
    q = f"""[out:json][timeout:120];
(nwr["shop"]({S},{W},{N},{E}); nwr["amenity"]({S},{W},{N},{E}); nwr["craft"]({S},{W},{N},{E}); nwr["office"]({S},{W},{N},{E});
 nwr["tourism"]({S},{W},{N},{E}); nwr["leisure"]["name"]({S},{W},{N},{E}););
out center meta;"""
    for m in ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"):
        try:
            req = urllib.request.Request(m, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": "phieu-du-pipeline"})
            b = urllib.request.urlopen(req, timeout=150).read()
            json.loads(b)
            open(path + ".tmp", "wb").write(b); os.replace(path + ".tmp", path)
            print("overpass", m, len(b)); return
        except Exception as ex:          # next mirror
            print("overpass fail", m, ex)
    raise SystemExit("all Overpass mirrors failed")


def fetch_overture(path, bbox, release="2026-12-16.0"):
    """Overture Places via anonymous S3 + pyarrow bbox filter (~10-30 s per bbox)."""
    import pyarrow.dataset as ds, pyarrow.fs as pafs
    from shapely import wkb
    S, W, N, E = bbox
    fs = pafs.S3FileSystem(anonymous=True, region="us-west-2")
    flt = (ds.field("bbox", "xmin") >= W) & (ds.field("bbox", "xmax") <= E) & (ds.field("bbox", "ymin") >= S) & (ds.field("bbox", "ymax") <= N)
    d = ds.dataset(f"overturemaps-us-west-2/release/{release}/theme=places/type=place/", filesystem=fs, format="parquet")
    rows = d.to_table(columns=["id", "geometry", "names", "confidence", "basic_category"], filter=flt).to_pylist()
    for r in rows:
        r["wkt"] = wkb.loads(bytes(r["geometry"])).wkt; del r["geometry"]
    json.dump(rows, open(path + ".tmp", "w", encoding="utf8"), ensure_ascii=False, default=str); os.replace(path + ".tmp", path)
    print("overture places", len(rows))


_PT = re.compile(r"POINT\s*\(\s*([-0-9.eE]+)\s+([-0-9.eE]+)\s*\)")


def load_pois(region):
    """-> [(src, class, weight, x, y)] in Blender metres. OSM weight 1 (+0.25 named); Overture weight = confidence (>= 0.8 only)."""
    from geo import to_blender
    d = src_dir(region); out = []
    for e in json.load(open(os.path.join(d, "osm_pois.json"), encoding="utf8"))["elements"]:
        t = e.get("tags", {}); c = cls_osm(t)
        if not c:
            continue
        la, lo = (e["lat"], e["lon"]) if e["type"] == "node" else (e["center"]["lat"], e["center"]["lon"])
        x, y = to_blender(la, lo)[:2]
        out.append(("osm", c, 1.25 if t.get("name") else 1.0, x, y))
    for p in json.load(open(os.path.join(d, "overture_places.json"), encoding="utf8")):
        conf = p.get("confidence") or 0.0
        c = OV_BASIC.get(p.get("basic_category"))
        m = _PT.match(p.get("wkt", ""))
        if conf < OV_CONF or not c or not m:
            continue
        x, y = to_blender(float(m.group(2)), float(m.group(1)))[:2]
        out.append(("ov", c, round(conf, 4), x, y))
    return out


def assign(buildings, pois):
    """buildings: osmdata.load_buildings() dicts -> {id: (class, srcs, conf, n)} for small houses."""
    import osmdata as O
    G = 20.0; grid = C.defaultdict(list); info = []
    for k, b in enumerate(buildings):
        r = b["ring"]; xs = [p[0] for p in r]; ys = [p[1] for p in r]
        info.append((min(xs), min(ys), max(xs), max(ys), abs(O.area(r))))
        for gx in range(int(math.floor(min(xs) / G)), int(math.floor(max(xs) / G)) + 1):
            for gy in range(int(math.floor(min(ys) / G)), int(math.floor(max(ys) / G)) + 1):
                grid[(gx, gy)].append(k)
    votes = C.defaultdict(list)
    for src, c, w, x, y in pois:
        cand = set()
        for gx in range(int(math.floor((x - NEAR_M) / G)), int(math.floor((x + NEAR_M) / G)) + 1):
            for gy in range(int(math.floor((y - NEAR_M) / G)), int(math.floor((y + NEAR_M) / G)) + 1):
                cand.update(grid.get((gx, gy), ()))
        inside = [k for k in sorted(cand) if info[k][0] <= x <= info[k][2] and info[k][1] <= y <= info[k][3] and O.pip((x, y), buildings[k]["ring"])]
        if inside:
            k = min(inside, key=lambda k: info[k][4])          # nested parts: the smallest polygon
        else:
            best = None
            for k in sorted(cand):
                b0 = info[k]
                if x < b0[0] - NEAR_M or x > b0[2] + NEAR_M or y < b0[1] - NEAR_M or y > b0[3] + NEAR_M:
                    continue
                dd = O.ring_dist((x, y), buildings[k]["ring"])
                if dd <= NEAR_M and (best is None or dd < best[0] - 1e-9):
                    best = (dd, k)
            if best is None:
                continue
            k = best[1]
        if info[k][4] >= MIN_AREA:                      # a POI of a big block stays with that block (never moved to a neighbour)
            votes[k].append((src, c, w, x, y))
    res = {}
    for k, v in votes.items():
        c, srcs, conf = pick([t[:3] for t in v])
        r = {"class": c, "srcs": srcs, "conf": conf, "n": len(v)}
        if info[k][4] > MAX_AREA:      # big block: the class is only a summary; bldg.py gives each lot the class of the POIs at that lot
            r["big"] = True
            r["pts"] = sorted([round(x, 1), round(y, 1), CODE[cc], round(w, 3)] for _, cc, w, x, y in v)
        res[str(buildings[k]["id"])] = r
    return res


def region_bbox(region):
    """(S, W, N, E) to fetch POIs for. ha-noi: its first area bbox (unchanged). Another region: its first OSM snapshot bbox (areas may be tile lists without a bbox,
    and the snapshot is where the buildings come from)."""
    import region as R
    rc = R.load(region)
    if region != R.T.REGION_ID and rc.snapshots:
        return tuple(next(iter(rc.snapshots.values()))["bbox"])
    a = next(a["bbox"] for a in rc.areas if "bbox" in a)
    return a["south"], a["west"], a["north"], a["east"]


def use_region_osm(region):
    """Point osmdata at the region's own base snapshot (osmdata's default is the ha-noi v1 data) and return the region config."""
    import osmdata as O, region as R
    rc = R.load(region)
    d = rc.base_osm_dir()
    if region != R.T.REGION_ID and not os.path.abspath(d).startswith(os.path.abspath(rc.osm_root())):
        raise SystemExit("no complete base snapshot for %s (got %s): run the osm step first" % (region, d))
    O.use_source("snapshot", d); O.use_view(None)
    return rc


def build(region="ha-noi", fetch=False):
    import osmdata as O
    use_region_osm(region)
    ensure_sources(region, fetch, region_bbox(region) if fetch else None)
    bl = [b for b in O.load_buildings() if not b.get("part")]
    res = assign(bl, load_pois(region))
    p = out_path(region)
    with open(p + ".tmp", "w", encoding="utf8", newline="\n") as fh:
        json.dump({k: res[k] for k in sorted(res, key=int)}, fh, sort_keys=True, separators=(",", ":"))
    os.replace(p + ".tmp", p)
    return bl, res


# ---- runtime side (bldg.py / citygen.py)
_CACHE = {}


def table(region="ha-noi"):
    """{int osm id: entry}; {} when data/raw/poi/<region>.json does not exist (every house typical, as before)."""
    if region not in _CACHE:
        p = out_path(region)
        d = json.load(open(p, encoding="utf8")) if os.path.exists(p) else {}
        _CACHE[region] = {int(k): v for k, v in d.items()}
    return _CACHE[region]


def code_at(entry, ring=None, pt=None, near=NEAR_M):
    """Class code (0..6) for a lot ring (small house: the house class; big block: POIs inside the ring or within `near` m of it)
    or for a facade point `pt` (big block: POIs within `near` m of the point)."""
    import osmdata as O
    if not entry:
        return 0
    if not entry.get("big"):
        return CODE[entry["class"]]
    v = []
    for x, y, cc, w in entry["pts"]:
        if ring is not None and (O.pip((x, y), ring) or O.ring_dist((x, y), ring) <= near):
            v.append(("p", CLASSES[cc - 1], w))
        elif pt is not None and math.hypot(x - pt[0], y - pt[1]) <= near:
            v.append(("p", CLASSES[cc - 1], w))
    return CODE[pick(v)[0]] if v else 0


def check(bl, res):
    """Coverage report: whole bbox and the Dinh Tien Hoang lakefront row (experiments/realdata/out/segment.json set A)."""
    import osmdata as O
    area = {b["id"]: abs(O.area(b["ring"])) for b in bl}
    small = [i for i, a in area.items() if MIN_AREA <= a <= MAX_AREA]
    tub = [i for i, a in area.items() if 25 <= a <= MAX_AREA]

    def cov(ids):
        h = [i for i in ids if str(i) in res]
        return {"n": len(ids), "with_class": len(h), "pct": round(100.0 * len(h) / max(1, len(ids)), 1),
                "classes": dict(sorted(C.Counter(res[str(i)]["class"] for i in h).items())),
                "both_sources": sum(1 for i in h if len(res[str(i)]["srcs"]) == 2), "mixed_votes": sum(1 for i in h if res[str(i)]["conf"] < 1.0)}
    rep = {"all_buildings": cov(list(area)), "small_12_300m2": cov(small), "shophouse_25_300m2": cov(tub),
           "big_blocks_with_pois": sum(1 for v in res.values() if v.get("big"))}
    segp = os.path.join(ROOT, "experiments", "realdata", "out", "segment.json")
    if os.path.exists(segp):
        seg = json.load(open(segp, encoding="utf8"))
        a = [o["id"] for o in seg if o.get("set") == "A"]
        rep["dinh_tien_hoang_A"] = cov([i for i in a if i in area])
        rep["dinh_tien_hoang_A_rows"] = [(i, round(area.get(i, 0)), res.get(str(i), {}).get("class")) for i in a]
    return rep


if __name__ == "__main__":
    av = sys.argv[1:]
    reg = av[av.index("--region") + 1] if "--region" in av else "ha-noi"
    bl, res = build(reg, "--fetch" in av)
    print("wrote", out_path(reg), len(res), "houses with a class")
    if "--check" in av:
        print(json.dumps(check(bl, res), ensure_ascii=False, indent=1))

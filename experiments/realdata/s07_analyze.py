"""Join OSM segment buildings with Overture heights / MS / OSM+Overture POIs. Outputs out/stats.json, out/houses.csv, out/pois.csv"""
import csv, json, math, os, sys, re, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from shapely import wkt as swkt
from shapely.geometry import Polygon, Point
from shapely.ops import transform
from collections import Counter

seg = json.load(open(os.path.join(OUT, "segment.json"), encoding="utf8"))
def to_m(g):
    return transform(lambda x, y, z=None: en(y, x), g)
def sp(r): return Polygon(r).buffer(0)
for o in seg: o["poly"] = sp(o["ring"])

# ---- Overture buildings
ob = json.load(open(os.path.join(CACHE, "overture_buildings.json"), encoding="utf8"))
for r in ob:
    r["poly"] = to_m(swkt.loads(r["wkt"]))
    r["src"] = (r["sources"][0]["dataset"] if r["sources"] else "?")
# ---- MS
ms = json.load(open(os.path.join(CACHE, "ms_bbox.json"), encoding="utf8"))
for r in ms: r["poly"] = sp([en(y, x) for x, y in r["ring"]])

def best(poly, cands):
    bi, bo = None, 0
    for c in cands:
        if not poly.intersects(c["poly"]): continue
        i = poly.intersection(c["poly"]).area
        u = poly.union(c["poly"]).area
        if u and i / u > bo: bi, bo = c, i / u
    return bi, bo

houses = []
for o in seg:
    m, iou = best(o["poly"], ob)
    mm, iou2 = best(o["poly"], ms)
    t = o["tags"]
    row = {"id": o["id"], "set": o["set"], "area_m2": o["area"], "osm_levels": t.get("building:levels"), "osm_height": t.get("height"),
           "our_h": o["our_h"], "our_src": o["our_src"], "ov_iou": round(iou, 2), "ov_src": m["src"] if m else None,
           "ov_height": m["height"] if m else None, "ov_floors": m["num_floors"] if m else None, "ov_class": m["class"] if m else None,
           "ms_iou": round(iou2, 2), "ms_height": mm["props"].get("height") if mm else None}
    houses.append(row); o["row"] = row

def norm(s):
    s = unicodedata.normalize("NFD", (s or "").lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").replace("đ", "d")
    return re.sub(r"[^a-z0-9 ]", " ", s).split()
def sim(a, b):
    A, B = set(norm(a)), set(norm(b))
    return len(A & B) / max(1, min(len(A), len(B))) if A and B else 0

# ---- POIs
pj = json.load(open(os.path.join(CACHE, "osm_pois.json"), encoding="utf8"))
osm_pois = []
for e in pj["elements"]:
    t = e.get("tags", {})
    kind = next((k for k in ("shop", "amenity", "craft", "office", "tourism") if k in t), None)
    if not kind and "name" not in t: continue
    if e["type"] == "node": lat, lon = e["lat"], e["lon"]
    else:
        c = e.get("center");
        if not c: continue
        lat, lon = c["lat"], c["lon"]
    osm_pois.append({"src": "osm", "id": f'{e["type"][0]}{e["id"]}', "name": t.get("name"), "cat": f'{kind}={t[kind]}' if kind else ("building" if "building" in t else "-"), "xy": en(lat, lon),
                     "hn": t.get("addr:housenumber"), "ts": e.get("timestamp", "")[:10], "check": t.get("check_date") or t.get("survey:date"), "isb": e["type"] != "node" and "building" in t})
op = json.load(open(os.path.join(CACHE, "overture_places.json"), encoding="utf8"))
ov_pois = []
for r in op:
    g = swkt.loads(r["wkt"]); nm = (r["names"] or {}).get("primary")
    s = r["sources"][0] if r["sources"] else {}
    ov_pois.append({"src": "ov", "id": r["id"][:8], "name": nm, "cat": (r.get("basic_category") or "") + "/" + ((r.get("taxonomy") or {}).get("primary") or ""), "conf": r["confidence"],
                    "xy": en(g.y, g.x), "ts": (s.get("update_time") or "")[:10], "ds": s.get("dataset"), "status": r.get("operating_status")})
print("OSM poi elements", len(osm_pois), "of which named shop-like", sum(1 for p in osm_pois if p["name"] and p["cat"] not in ("-", "building")))
print("Overture places in bbox", len(ov_pois), Counter(p["ds"] for p in ov_pois).most_common(5), "status", Counter(p["status"] for p in ov_pois))

def assign(p):
    pt = Point(p["xy"]); best_b, bd = None, 1e9
    for o in seg:
        d = o["poly"].distance(pt)
        if d < bd: best_b, bd = o, d
    return (best_b, bd)
st = {"A": [o for o in seg if o["set"] == "A"], "B": [o for o in seg if o["set"] == "B"]}
for p in osm_pois + ov_pois:
    b, d = assign(p); p["bld"] = b["id"] if b and d <= 5 else None; p["bd"] = round(d, 1)
    p["set"] = b["set"] if p["bld"] else None
# POIs by building
def pois_by(src, named=True):
    m = {}
    for p in (osm_pois if src == "osm" else ov_pois):
        if p["bld"] and p["name"] and (src == "ov" or p["cat"] not in ("-", "building")):
            m.setdefault(p["bld"], []).append(p)
    return m
mo, mv = pois_by("osm"), pois_by("ov")
n = len(seg)
stats = {"n_A": len(st["A"]), "n_B": len(st["B"]),
         "osm_height_tag": sum(1 for o in seg if o["tags"].get("height")), "osm_levels_tag": sum(1 for o in seg if o["tags"].get("building:levels") and not o["tags"].get("height")),
         "our_guess": sum(1 for o in seg if o["our_src"] == "guess"),
         "ov_matched(iou>=.5)": sum(1 for h in houses if h["ov_iou"] >= .5), "ov_has_height": sum(1 for h in houses if h["ov_iou"] >= .5 and h["ov_height"]),
         "ov_has_floors": sum(1 for h in houses if h["ov_iou"] >= .5 and h["ov_floors"]),
         "ov_src_of_matched": dict(Counter(h["ov_src"] for h in houses if h["ov_iou"] >= .5)),
         "ms_matched": sum(1 for h in houses if h["ms_iou"] >= .5), "ms_height_pos": sum(1 for h in houses if h["ms_height"] and h["ms_height"] > 0),
         "houses_with_osm_poi": len(mo), "houses_with_ov_poi": len(mv), "houses_with_either": len(set(mo) | set(mv)), "houses_with_both": len(set(mo) & set(mv)),
         "A_with_osm_poi": len([k for k in mo if any(o["id"] == k and o["set"] == "A" for o in seg)]),
         "A_with_ov_poi": len([k for k in mv if any(o["id"] == k and o["set"] == "A" for o in seg)]),
         "osm_named_in_bldg": sum(len(v) for v in mo.values()), "ov_named_in_bldg": sum(len(v) for v in mv.values())}
# OSM<->Overture agreement over the whole bbox (named shops)
osm_named = [p for p in osm_pois if p["name"] and p["cat"] not in ("-", "building")]
agree = 0; ov_near = 0
for p in osm_named:
    c = [q for q in ov_pois if q["name"] and math.dist(p["xy"], q["xy"]) <= 40]
    if c: ov_near += 1
    if any(sim(p["name"], q["name"]) >= .6 for q in c): agree += 1
stats["bbox_osm_named_shops"] = len(osm_named); stats["bbox_osm_with_ov_nearby"] = ov_near; stats["bbox_osm_name_match_ov_40m"] = agree
stats["bbox_ov_named"] = sum(1 for q in ov_pois if q["name"])
rev = 0
for q in ov_pois:
    if q["name"] and any(sim(q["name"], p["name"]) >= .6 and math.dist(p["xy"], q["xy"]) <= 40 for p in osm_named): rev += 1
stats["bbox_ov_name_match_osm_40m"] = rev
# freshness
def yr(l): return Counter(x["ts"][:4] for x in l if x["ts"])
stats["osm_poi_edit_year"] = dict(yr(osm_named)); stats["ov_place_update_year"] = dict(yr([q for q in ov_pois if q["name"]]))
stats["osm_check_date_n"] = sum(1 for p in osm_named if p["check"])
stats["ov_conf_mean_named"] = round(sum(q["conf"] for q in ov_pois if q["name"]) / max(1, sum(1 for q in ov_pois if q["name"])), 2)
stats["ov_conf_ge_0.8"] = sum(1 for q in ov_pois if q["name"] and q["conf"] >= .8)
# bbox-wide height stats (Overture vs OSM)
stats["bbox_ov_buildings"] = len(ob); stats["bbox_ov_height"] = sum(1 for r in ob if r["height"]); stats["bbox_ov_floors"] = sum(1 for r in ob if r["num_floors"])
stats["bbox_ov_src"] = dict(Counter(r["src"] for r in ob))
stats["bbox_ov_height_by_src"] = dict(Counter(r["src"] for r in ob if r["height"] or r["num_floors"]))
stats["bbox_ms_n"] = len(ms)
# POIs within 60m of segment by osm/ov (not just in buildings)
json.dump(stats, open(os.path.join(OUT, "stats.json"), "w", encoding="utf8"), indent=1, ensure_ascii=False)
print(json.dumps(stats, indent=1, ensure_ascii=False))
with open(os.path.join(OUT, "houses.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); keys = list(houses[0].keys()) + ["osm_pois", "ov_pois"]; w.writerow(keys)
    for h in houses:
        w.writerow([h[k] for k in list(houses[0].keys())] + ["; ".join(f'{p["name"]} [{p["cat"]}]' for p in mo.get(h["id"], [])), "; ".join(f'{p["name"]} [{p["cat"]}, c={p["conf"]:.2f}]' for p in mv.get(h["id"], []))])
json.dump({"osm": [{k: v for k, v in p.items()} for p in osm_pois if p["bld"]], "ov": [{k: v for k, v in p.items()} for p in ov_pois if p["bld"]]}, open(os.path.join(OUT, "pois_in_segment.json"), "w", encoding="utf8"), ensure_ascii=False)
json.dump([h for h in houses], open(os.path.join(OUT, "houses.json"), "w"), ensure_ascii=False)

"""Study segment: Dinh Tien Hoang, east side of the lake, northing -400 .. +345 m of the street (Tran Tien junction -> Hang Dau/Lo Su).
Frontage set A = buildings whose footprint touches the 25 m strip east of the street (all OSM building ways incl. no-tag levels).
Context set B = buildings within 60 m of the street (east side). Writes out/segment.json (ids, tags, our current height via zone.levels_of rule)."""
import json, os, sys, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

FLOOR_H = 3.3
def levels_of(b):  # copy of pipeline/zone.py:levels_of (D4)
    t = b["tags"]; rnd = random.Random(b["id"]); a = abs(area(b["ring"]))
    try:
        if "height" in t:
            h = float(str(t["height"]).split()[0].replace(",", "."))
            if 2 <= h <= 150: return max(1, round((h - 0.6) / FLOOR_H)), h, "height"
    except ValueError: pass
    try:
        if "building:levels" in t:
            n = int(float(t["building:levels"]))
            if 1 <= n <= 40: return n, n * FLOOR_H + 0.6, "levels"
    except ValueError: pass
    if a < 150: n = rnd.choices([2, 3, 4, 5], [2, 4, 4, 2])[0]
    elif a < 600: n = rnd.choices([3, 4, 5, 6], [2, 4, 3, 1])[0]
    elif a < 2000: n = rnd.choices([4, 5, 6, 8], [2, 3, 3, 2])[0]
    else: n = rnd.choices([5, 7, 9, 11], [2, 3, 2, 1])[0]
    return n, n * FLOOR_H + 0.6, "guess"

hw = json.load(open(OSM_HWY, encoding="utf8"))
segs = []
for e in hw["elements"]:
    if "Đinh Tiên Hoàng" in e.get("tags", {}).get("name", "") and "geometry" in e:
        l = [en(g["lat"], g["lon"]) for g in e["geometry"]]
        segs += [(l[i], l[i + 1]) for i in range(len(l) - 1)]
B = load_osm_buildings()
out = []
for b in B:
    if b["tags"].get("building:part") and not b["tags"].get("building"): continue
    c = centroid(b["ring"])
    if not (-415 < c[1] < 350 and c[0] > 0): continue
    dv = min(min(seg_dist(p, a, bb) for a, bb in segs) for p in b["ring"])
    dc, near = min((seg_dist(c, a, bb), (a, bb)) for a, bb in segs)
    if dv > 60: continue
    a, bb = near
    if c[0] < (a[0] + bb[0]) / 2 - 3: continue   # west of the street = lake side
    lv, h, src = levels_of(b)
    t = b["tags"]
    out.append({"id": b["id"], "set": "A" if dv <= 25 else "B", "dv": round(dv, 1), "c": [round(c[0], 2), round(c[1], 2)],
                "area": round(abs(area(b["ring"])), 1), "ring": [[round(x, 2), round(y, 2)] for x, y in b["ring"]],
                "tags": {k: v for k, v in t.items() if k in ("building", "building:levels", "height", "name", "addr:housenumber", "addr:street", "amenity", "shop", "tourism", "office", "building:material", "roof:shape", "start_date", "check_date", "note", "operator", "brand")},
                "our_levels": lv, "our_h": round(h, 1), "our_src": src})
json.dump(out, open(os.path.join(OUT, "segment.json"), "w", encoding="utf8"), ensure_ascii=False)
A = [o for o in out if o["set"] == "A"]
print("A", len(A), "B", len(out) - len(A))
from collections import Counter
print("our_src A", Counter(o["our_src"] for o in A), "B", Counter(o["our_src"] for o in out if o["set"] == "B"))
print("A ids", [o["id"] for o in A])

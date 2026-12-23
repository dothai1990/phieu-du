"""Round 2 / steps 1-2: per-building table for the whole game bbox: OSM truth, our current guess, GBA LoD1 match.
Out: out/v2_table.json (list of dicts; ring in metres), out/v2_table.csv. Truth rule: height tag (m) else building:levels*3.3+0.6 (the game's own D4 convention)."""
import csv, json, os, sys, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT := os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "pipeline"))
from common import *
import zone as Z
from shapely import wkt as swkt
from shapely.geometry import Polygon
from shapely.ops import transform
from shapely.strtree import STRtree

S, W, N, E = 21.0215, 105.8455, 21.0355, 105.8585
FH = 3.3


def truth_of(t):
    try:
        if "height" in t:
            h = float(str(t["height"]).split()[0].replace(",", "."))
            if 2 <= h <= 150:
                return h, "height"
    except ValueError:
        pass
    try:
        if "building:levels" in t:
            n = int(float(t["building:levels"]))
            if 1 <= n <= 40:
                return n * FH + 0.6, "levels"
    except ValueError:
        pass
    return None, None


def main():
    bl = []
    for b in load_osm_buildings():
        if "building" not in b["tags"]:
            continue
        c = centroid(b["ring"])
        la, lo = ll(*c)
        if S <= la <= N and W <= lo <= E:
            bl.append(b)
    print("OSM buildings in bbox:", len(bl))
    gba = json.load(open(os.path.join(CACHE, "gba_full.json")))
    gp = []
    for g in gba:
        gp.append(transform(lambda x, y, z=None: en(y, x), swkt.loads(g["wkt"])).buffer(0))
    tree = STRtree(gp)
    rows = []
    for b in bl:
        poly = Polygon(b["ring"]).buffer(0)
        if poly.is_empty or poly.area < 1:
            continue
        t = b["tags"]
        th, tsrc = truth_of(t)
        tt = {k: v for k, v in t.items() if k not in ("height", "building:levels")}
        lv, gh, gs = Z.levels_of({"id": b["id"], "tags": tt, "ring": b["ring"]})  # current rule, tags stripped = pure guess
        best, bi = 0.0, None
        bc, bj = 0.0, None   # best 'cover' = intersection / OSM area (GBA polygon covers the OSM footprint)
        sumA = 0.0; wsum = 0.0
        for j in tree.query(poly):
            g = gp[j]
            i = poly.intersection(g).area
            if i <= 0:
                continue
            u = poly.area + g.area - i
            iou = i / u
            if iou > best:
                best, bi = iou, j
            if i / poly.area > bc:
                bc, bj = i / poly.area, j
        r = {"id": b["id"], "area": round(poly.area, 1), "truth_h": th, "truth_src": tsrc, "guess_h": round(gh, 2), "guess_lv": lv,
             "gba_iou": round(best, 3), "gba_h": round(gba[bi]["height"], 2) if bi is not None else None,
             "gba_cover": round(bc, 3), "gba_c_h": round(gba[bj]["height"], 2) if bj is not None else None,
             "gba_var": round(gba[bi]["var"], 2) if bi is not None else None, "gba_src": gba[bi]["source"] if bi is not None else None,
             "btype": t.get("building"), "name": t.get("name"), "street": t.get("addr:street"), "ring": b["ring"]}
        r["cls"] = "small" if r["area"] < 150 else "mid" if r["area"] < 600 else "large"
        rows.append(r)
    random.Random(2026).shuffle(rows)  # deterministic split: truth rows get fold by hash of id
    for r in rows:
        r["val"] = (r["id"] * 2654435761 % 100) < 30
    json.dump(rows, open(os.path.join(OUT, "v2_table.json"), "w", encoding="utf8"), ensure_ascii=False)
    keys = [k for k in rows[0] if k != "ring"]
    w = csv.DictWriter(open(os.path.join(OUT, "v2_table.csv"), "w", newline="", encoding="utf-8-sig"), fieldnames=keys, extrasaction="ignore")
    w.writeheader(); w.writerows(rows)
    tr = [r for r in rows if r["truth_h"]]
    print("rows", len(rows), "truth", len(tr), "truth+gba>=.4", sum(1 for r in tr if r["gba_iou"] >= .4), "all gba>=.4", sum(1 for r in rows if r["gba_iou"] >= .4))
    from collections import Counter
    print("truth by cls", Counter(r["cls"] for r in tr), "all by cls", Counter(r["cls"] for r in rows))
    print("truth src", Counter(r["truth_src"] for r in tr), "val", sum(1 for r in tr if r["val"]))


main()

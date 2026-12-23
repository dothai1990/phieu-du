"""Compare our current heights vs OSM tags vs GBA LoD1 vs Google 2.5D Temporal for each house. Outputs out/heights.csv, out/heights_stats.json"""
import csv, json, os, sys, statistics as stt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import numpy as np
from shapely import wkt as swkt
from shapely.geometry import Polygon, Point
from shapely.ops import transform
seg = json.load(open(os.path.join(OUT, "segment.json"), encoding="utf8"))
houses = {h["id"]: h for h in json.load(open(os.path.join(OUT, "houses.json")))}
gba = json.load(open(os.path.join(CACHE, "gba_bbox.json")))
for g in gba: g["poly"] = transform(lambda x, y, z=None: en(y, x), swkt.loads(g["wkt"]))
gt = None
if os.path.exists(os.path.join(CACHE, "gt_window.npy")):
    arr = np.load(os.path.join(CACHE, "gt_window.npy")); meta = json.load(open(os.path.join(CACHE, "gt_window.json")))
    from pyproj import Transformer
    gt = (arr, meta["transform"], Transformer.from_crs(4326, 32648, always_xy=True))
rows = []
for o in seg:
    poly = Polygon(o["ring"]).buffer(0)
    bi, bo = None, 0
    for g in gba:
        if poly.intersects(g["poly"]):
            i = poly.intersection(g["poly"]).area; u = poly.union(g["poly"]).area
            if i / u > bo: bi, bo = g, i / u
    r = {"id": o["id"], "set": o["set"], "area": o["area"], "our_h": o["our_h"], "our_src": o["our_src"], "osm_levels": o["tags"].get("building:levels"), "osm_height": o["tags"].get("height"),
         "gba_iou": round(bo, 2), "gba_h": round(bi["height"], 1) if bi and bo >= .4 else None, "gt_h": None, "gt_p90": None}
    if gt:
        arr, tf, T = gt
        a, b, c, d, e, f = tf  # affine a,b,c,d,e,f
        xs, ys = zip(*[T.transform(*ll(x, y)[::-1]) for x, y in o["ring"]])
        # rasterise via polygon test on pixel centres
        pm = Polygon(o["ring"]).buffer(0)
        c0 = int((min(xs) - c) / a) ; c1 = int((max(xs) - c) / a) + 1; r0 = int((max(ys) - f) / e); r1 = int((min(ys) - f) / e) + 1
        vals = []
        H = arr[1]
        for rr in range(max(r0, 0), min(r1, H.shape[0])):
            for cc in range(max(c0, 0), min(c1, H.shape[1]), 2):
                X, Y = c + (cc + .5) * a, f + (rr + .5) * e
                lat, lon = T.transform(X, Y, direction="INVERSE")[1], T.transform(X, Y, direction="INVERSE")[0]
                if pm.contains(Point(en(lat, lon))): vals.append(float(H[rr, cc]))
        vals = [v for v in vals if v > -90]
        if vals: r["gt_h"] = round(float(np.median(vals)), 1); r["gt_p90"] = round(float(np.percentile(vals, 90)), 1)
    rows.append(r)
w = csv.DictWriter(open(os.path.join(OUT, "heights.csv"), "w", newline="", encoding="utf-8-sig"), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
def st(key, ref="our_h"):
    p = [(r[key], r[ref]) for r in rows if r[key] is not None]
    if not p: return None
    d = [a - b for a, b in p]
    return {"n": len(p), "mean_src": round(stt.mean(a for a, _ in p), 1), "mean_ours": round(stt.mean(b for _, b in p), 1), "mean_diff": round(stt.mean(d), 1), "mean_abs_diff": round(stt.mean(abs(x) for x in d), 1)}
S = {"n_houses": len(rows), "gba_matched(iou>=.4)": sum(1 for r in rows if r["gba_h"] is not None), "gba_vs_ours": st("gba_h"), "gt_n": sum(1 for r in rows if r["gt_h"] is not None), "gt_vs_ours": st("gt_h"),
     "gba_bbox_n": len(gba), "gba_bbox_h_mean": round(stt.mean(g["height"] for g in gba), 1)}
# agreement GBA vs OSM tagged
tag = [r for r in rows if r["osm_height"] or r["osm_levels"]]
S["tagged"] = [(r["id"], r["our_h"], r["gba_h"], r["gt_h"]) for r in tag]
json.dump(S, open(os.path.join(OUT, "heights_stats.json"), "w"), indent=1); print(json.dumps(S, indent=1))

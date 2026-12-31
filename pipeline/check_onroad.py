"""check_onroad.py: how many automatically placed objects stand on the carriageway / a zebra / against a facade (1228 'vật giữa đường'). Pure Python, read-only.

usage: python pipeline/check_onroad.py [--solid-only [--fitted]] [--tiles DIR] [--work DIR] [--roads-work DIR] [--poles] [--near] [--json OUT] [--top N]
  --tiles  published tiles root  (default web/assets/regions/ha-noi/tiles)    trees.json, bikes.json, props.json per tile
  --work   tile work dir         (default data/work/ha-noi/tiles)             trees_debug.json (src), prep.pkl (buildings), cells/Near_*.npz
  --roads-work  where the roads come from (default = --work of the live region; roads are region data, the same in every stage)
  --poles  also run wires.build per tile (read-only import) and count poles on the carriageway / zebra (the pole agent owns wires.py)
  --near   count near-layer geometry (facade clutter, awnings, signs ... from Near_*.npz) hanging over the carriageway
Carriageway / zebra / lean model: pipeline/roadmask.py. Median / island trees are not on any asphalt band, so they are never counted.
Classes: tree[osm|row|park|infill|shore] (base on road, trunk+low limbs (< 4.5 m) leaning over the road, on zebra, within 1.5 m of a facade),
bike (centre or an end on road, centre on zebra), roofprop (roof prop above the road), near (geometry < 4.5 m over the road), pole,
solid_landmark / solid_building (carriageway inside a landmark model or a building; exit 1 over --max-lm / --max-bld).
"""
import argparse
import glob
import json
import math
import os
import pickle
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import roadmask as RM  # noqa: E402
import osmdata as O  # noqa: E402
import tiles as T  # noqa: E402

ROOT = os.path.dirname(HERE)
LIVE_WORK = os.path.join(ROOT, "data", "work", "ha-noi", "tiles")
LIVE_TILES = os.path.join(ROOT, "web", "assets", "regions", "ha-noi", "tiles")
LEAN_MIN = 0.3        # m of low bark over the asphalt that counts as 'leans over the road'
FACADE = 1.5          # m: trunk this close to a facade blocks a door / shop front


def loadj(p, default=None):
    try:
        with open(p, encoding="utf8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def tiles_in(root):
    return sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)) and "_" in d) if os.path.isdir(root) else []


class Rows:
    def __init__(self):
        self.tot, self.road, self.zebra, self.lean, self.door = {}, {}, {}, {}, {}
        self.worst = []

    def add(self, cls, road=False, zebra=False, lean=False, door=False):
        for d, f in ((self.tot, True), (self.road, road), (self.zebra, zebra), (self.lean, lean), (self.door, door)):
            d[cls] = d.get(cls, 0) + (1 if f else 0)

    def bad(self, score, x, z, tile, cls, oid, why):
        self.worst.append((round(score, 2), round(x, 1), round(z, 1), tile, cls, oid, why))


def facade_dist(bg, x, y):
    cx, cy = int(x // 20), int(y // 20)
    best = 99.0
    for i in (cx - 1, cx, cx + 1):
        for j in (cy - 1, cy, cy + 1):
            for ring in bg.get((i, j), ()):
                best = min(best, 0.0 if O.pip((x, y), ring) else O.ring_dist((x, y), ring))
    return best


def bgrid(blds):
    bg = {}
    for b in blds:
        xs = [p[0] for p in b["ring"]]; ys = [p[1] for p in b["ring"]]
        for i in range(int(min(xs) // 20), int(max(xs) // 20) + 1):
            for j in range(int(min(ys) // 20), int(max(ys) // 20) + 1):
                bg.setdefault((i, j), []).append(b["ring"])
    return bg


def near_clusters(rm, work, tile, R):
    """Near-layer vertices over the carriageway (> 0.25 m inside the band), 1 m cells. Low (< 1.2 m) = base of poles / bins; high = awning / sign / cable overhang."""
    import numpy as np
    seen = {}
    for f in glob.glob(os.path.join(work, tile, "cells", "Near_*.npz")):
        kind = os.path.basename(f).split("_")[-1][:-4]
        z = np.load(f)["pos"]
        z = z[(z[:, 2] > 0.1) & (z[:, 2] < 4.5)]
        for x, y, h in z[::2]:                                           # every 2nd vertex is plenty for 1 m cells
            e = rm.edge(float(x), float(y))[0]
            if e < -0.25:
                k = (round(float(x)), round(float(y)), kind, "low" if h < 1.2 else "high")
                seen[k] = max(seen.get(k, 0.0), -e)
    for (x, y, kind, lv), d in seen.items():
        c = "near_%s_%s" % (kind, lv)
        R.add(c, road=True)
        R.bad(d, x, -y, tile, c, "-", "%.1f m inside the asphalt" % d)


def poles(rm, prep, t, R, tile):
    import wires as W
    out = []
    x0, z0, x1, z1 = T.rect_of(t)
    W.build(prep["roads"], prep["buildings"], (x0 - 42, -z1 - 42, x1 + 42, -z0 + 42), prep["lake"], own=T.rect_of(t), poles_out=out, near_out={})
    for rid, k, x, y, lane in out:
        e = rm.edge(x, y)[0]
        zb = rm.on_zebra(x, y)
        R.add("pole", road=e < 0, zebra=zb)
        if e < 0 or zb:
            R.bad(-e if e < 0 else 0.1, x, -y, tile, "pole", "%s/%s" % (rid, k), "on road" if e < 0 else "zebra")


def solid(roads, a, R):
    """Carriageway under / inside buildings and landmark models (1231): m2 of asphalt each solid stands on (pipeline/road_clear.py occupancy = real low geometry
    of the landmark models + building rings). -> number of failures."""
    import road_clear as RC
    import region as REG
    occ = RC.Occupancy(REG.load(a.region))
    ov = RC.overlap(occ, roads)
    lm = {n: v for n, v in ov.items() if not (n[0] == "w" and n[1:].isdigit())}
    bl = {n: v for n, v in ov.items() if n not in lm}
    for name, o in (("landmark", lm), ("building", bl)):
        R.tot["solid_" + name], R.road["solid_" + name] = len(o), sum(v >= 1.0 for v in o.values())
    print("solid on carriageway: landmarks %d objects %.0f m2, buildings %d objects %.0f m2" % (len(lm), sum(lm.values()), len(bl), sum(bl.values())))
    for n, v in sorted(ov.items(), key=lambda kv: -kv[1])[:8]:
        print("   %-24s %.1f m2" % (n, v))
    bad = sum(v > a.max_lm for v in lm.values()) + (sum(bl.values()) > a.max_bld)
    print("%s: %d landmark(s) over %.1f m2, buildings %.0f m2 (limit %.0f)" % ("FAIL" if bad else "OK", sum(v > a.max_lm for v in lm.values()), a.max_lm, sum(bl.values()), a.max_bld))
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tiles", default=LIVE_TILES); ap.add_argument("--work", default=LIVE_WORK); ap.add_argument("--roads-work", default=LIVE_WORK)
    ap.add_argument("--poles", action="store_true"); ap.add_argument("--near", action="store_true"); ap.add_argument("--json"); ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--only", help="comma list of tiles")
    ap.add_argument("--region", default="ha-noi")
    ap.add_argument("--solid-only", action="store_true", help="only the building / landmark vs carriageway check")
    ap.add_argument("--fitted", action="store_true", help="solid check on the raw OSM + road_clear.json (what the next rebuild gets) instead of the built prep.pkl roads")
    ap.add_argument("--max-lm", type=float, default=2.5, help="m2 of carriageway one landmark may stand on"); ap.add_argument("--max-bld", type=float, default=400.0, help="m2, all buildings together")
    a = ap.parse_args()
    R = Rows()
    if a.fitted:
        import road_clear as RC
        import region as REG
        els = RC.raw_elements(REG.load(a.region), "highways")
        roads = O.apply_road_clear(O.parse_roads([e for (k, _), e in sorted(els.items()) if k == "way"]), O.road_clear_ways())
    else:
        roads = RM.load_all_roads(work=a.roads_work)
    if a.solid_only:
        return solid(roads, a, R)
    rm = RM.RoadMask(roads)
    only = set(a.only.split(",")) if a.only else None
    for tile in tiles_in(a.tiles):
        if only and tile not in only:
            continue
        td = os.path.join(a.tiles, tile)
        prep = None
        pp = os.path.join(a.work, tile, "prep.pkl")
        if os.path.exists(pp):
            with open(pp, "rb") as f:
                prep = pickle.load(f)
        bg = bgrid(prep["buildings"]) if prep else {}
        dbg = {(d["x"], d["z"]): d["src"] for d in (loadj(os.path.join(a.work, tile, "trees_debug.json"), []) or [])}
        for i, tr in enumerate(loadj(os.path.join(td, "trees.json"), {"trees": []})["trees"]):
            x, y = tr["x"], -tr["z"]
            cls = "tree_" + dbg.get((tr["x"], tr["z"]), "?")
            e = rm.edge(x, y)[0]
            road = e < 0
            lean = False
            if not road and tr.get("s"):
                dep = 0.0
                for dx, dz in RM.lean_points(tr["s"], tr.get("v", 0), tr["h"], tr.get("yaw", 0.0)):
                    dep = max(dep, -rm.edge(x + dx, y - dz)[0])
                lean = dep > LEAN_MIN
            zb = rm.on_zebra(x, y, 1.2)
            door = bool(bg) and facade_dist(bg, x, y) < FACADE
            R.add(cls, road=road, zebra=zb, lean=lean, door=door)
            if road:
                R.bad(-e + 1.0, x, tr["z"], tile, cls, i, "trunk on asphalt")
            elif lean:
                R.bad(dep, x, tr["z"], tile, cls, i, "%s lean %.1f m over asphalt" % (tr.get("s"), dep))
            elif zb:
                R.bad(0.5, x, tr["z"], tile, cls, i, "on zebra")
        for i, b in enumerate(loadj(os.path.join(td, "bikes.json"), {"bikes": []})["bikes"]):
            x, y = b["x"], -b["z"]
            f = (math.cos(b["ry"]), math.sin(b["ry"]))
            pts = [(x, y), (x + f[0] * .6, y + f[1] * .6), (x - f[0] * .6, y - f[1] * .6)]
            e = min(rm.edge(px, py)[0] for px, py in pts)
            zb = rm.on_zebra(x, y, 1.0)
            R.add("bike", road=e < -0.1, zebra=zb)
            if e < -0.1 or zb:
                R.bad(-e if e < -0.1 else 0.3, x, b["z"], tile, "bike", i, "on asphalt %.1f m" % -e if e < -0.1 else "on zebra")
        for i, p in enumerate(loadj(os.path.join(td, "props.json"), {"props": []})["props"]):
            e = rm.edge(p["x"], -p["z"])[0]
            R.add("roofprop", road=e < -0.5)
            if e < -0.5:
                R.bad(-e, p["x"], p["z"], tile, "roofprop", i, p["t"])
        if a.near and prep:
            near_clusters(rm, a.work, tile, R)
        if a.poles and prep:
            poles(rm, prep, tuple(int(v) for v in tile.split("_")), R, tile)
    fail = solid(roads, a, R)
    # report
    print("%-18s %6s %8s %8s %8s %8s" % ("class", "total", "on-road", "zebra", "lean>.3", "<1.5m facade"))
    for c in sorted(R.tot):
        print("%-18s %6d %8d %8d %8d %8d" % (c, R.tot[c], R.road[c], R.zebra[c], R.lean[c], R.door[c]))
    tr = [c for c in R.tot if c.startswith("tree_")]
    print("%-18s %6d %8d %8d %8d %8d" % ("TREES ALL", sum(R.tot[c] for c in tr), sum(R.road[c] for c in tr), sum(R.zebra[c] for c in tr), sum(R.lean[c] for c in tr), sum(R.door[c] for c in tr)))
    print("worst %d (score = m over asphalt; x,z scene):" % a.top)
    for w in sorted(R.worst, key=lambda w: -w[0])[:a.top]:
        print("  %5.2f x=%8.1f z=%8.1f tile=%-6s %-16s id=%s  %s" % w)
    if a.json:
        with open(a.json, "w", encoding="utf8") as f:
            json.dump({"total": R.tot, "road": R.road, "zebra": R.zebra, "lean": R.lean, "door": R.door, "worst": sorted(R.worst, key=lambda w: -w[0])[:200]}, f, ensure_ascii=False, indent=1)
    return fail


if __name__ == "__main__":
    sys.exit(main())

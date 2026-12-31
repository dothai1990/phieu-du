"""Landmark / tile-building overlap check (2026-12-29: Metropole hotel block + Nhà hát Lớn southern grounds were still drawn by tiles inside the hand models).
Pure Python (no Blender). For every landmark of data/raw/landmarks/<region>/inventory.json list the tile buildings that still intersect its footprint after the
drops zone.py applies (inventory `osm` ids, `landmarks.cut` circles). Exit 1 when any is left.
Run: python pipeline/check_lm_overlap.py [--region ha-noi] [--src prep|osm] [--margin 0] [--min-overlap 1.5] [--min-area 0]
  --src prep  (default) buildings of data/work/<region>/tiles/*/prep.pkl (the last build) + data/work/prep.pkl (v1), with the CURRENT inventory drops re-applied
  --src osm   every OSM building way of the region snapshot + tile files (what the next rebuild sees; use right after inventory.py)
  --margin    a building closer than this many metres to the landmark ring also counts (hand models overhang the OSM ring: steps, eaves); default 0
  --min-overlap  shared area (m2) below which an overlap is ignored (OSM neighbours share walls)
Landmark footprint = footprints.json rings + building:part rings + `lot` rings (grounds, inventory.py LOTS) of the item (Blender x east / y north metres, same frame as prep.pkl rings).
Every row printed fails the check (exit 1)."""
import argparse
import glob
import gzip
import json
import math
import os
import pickle
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import osmdata as O  # noqa: E402


def seg_cross(a, b, c, d):
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


def ring_rel(a, b, margin):
    """'overlap' when the polygons share area, 'near' when closer than margin, else None. Also returns the ring distance."""
    n, m = len(a), len(b)
    for i in range(n):
        for j in range(m):
            if seg_cross(a[i], a[(i + 1) % n], b[j], b[(j + 1) % m]):
                return "overlap", 0.0
    if O.pip(O.centroid(b), a) or O.pip(O.centroid(a), b) or any(O.pip(p, a) for p in b[:1]) or any(O.pip(p, b) for p in a[:1]):
        return "overlap", 0.0
    d = min(min(O.seg_dist(p, a[i], a[(i + 1) % n])[0] for i in range(n)) for p in b)
    d = min(d, min(min(O.seg_dist(p, b[i], b[(i + 1) % m])[0] for i in range(m)) for p in a))
    return ("near" if d < margin else None), d


def overlap_m2(a, b, step=0.5):
    """Area (m2) shared by polygons a and b (sampled on a `step` m grid; exact enough for 'how much of this house is inside the landmark')."""
    x0, x1 = max(min(p[0] for p in a), min(p[0] for p in b)), min(max(p[0] for p in a), max(p[0] for p in b))
    y0, y1 = max(min(p[1] for p in a), min(p[1] for p in b)), min(max(p[1] for p in a), max(p[1] for p in b))
    if x1 <= x0 or y1 <= y0:
        return 0.0
    n = 0
    y = y0 + step / 2
    while y < y1:
        x = x0 + step / 2
        while x < x1:
            if O.pip((x, y), a) and O.pip((x, y), b):
                n += 1
            x += step
        y += step
    return n * step * step


def load_prep(region):
    seen = {}
    paths = sorted(glob.glob(os.path.join(ROOT, "data", "work", region, "tiles", "*", "prep.pkl")))
    v1 = os.path.join(ROOT, "data", "work", "prep.pkl")
    if os.path.exists(v1):
        paths.append(v1)
    for p in paths:
        with open(p, "rb") as f:
            for b in pickle.load(f).get("buildings", []):
                if not b.get("part"):
                    seen.setdefault(b["id"], b)
    return seen, len(paths)


def load_osm(region, cfg):
    sys.path.insert(0, os.path.join(HERE, "landmarks"))
    from landmarks import inventory as INV   # noqa: E402
    import geo  # noqa: E402
    G = geo.Region(cfg["origin"])
    osm_root = os.path.join(ROOT, "data", "raw", "osm", region)
    files = sorted(glob.glob(os.path.join(osm_root, "*", "buildings.json")) + glob.glob(os.path.join(osm_root, cfg.get("osm", {}).get("tilesDir", "tiles"), "*.json.gz")))
    seen = {}
    for k, e in INV.load_elements(files).items():
        t = e.get("tags", {})
        if k[0] != "w" or not t.get("building") or t.get("building:part") or not e.get("geometry"):
            continue
        ring = [tuple(G.to_blender(p["lat"], p["lon"])[:2]) for p in e["geometry"]]
        if len(ring) > 3 and ring[0] == ring[-1]:
            ring = ring[:-1]
        seen[int(k[1:])] = dict(id=int(k[1:]), ring=ring, tags=t, height=None)
    return seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", default="ha-noi")
    ap.add_argument("--src", choices=("prep", "osm"), default="prep")
    ap.add_argument("--margin", type=float, default=0.0)
    ap.add_argument("--min-overlap", type=float, default=1.5, help="m2 of shared area below which an overlap is ignored")
    ap.add_argument("--min-area", type=float, default=0.0)
    a = ap.parse_args()
    cfg = json.load(open(os.path.join(ROOT, "pipeline", "regions", a.region + ".json"), encoding="utf-8"))
    base = os.path.join(ROOT, "data", "raw", "landmarks", a.region)
    inv = json.load(open(os.path.join(base, "inventory.json"), encoding="utf-8"))["items"]
    foot = json.load(open(os.path.join(base, "footprints.json"), encoding="utf-8"))
    dropped = set()
    for it in inv:
        for o in it.get("osm", []):
            if o[:1] == "w" and o[1:].isdigit():
                dropped.add(int(o[1:]))
            elif o[:1] == "r" and o[1:].isdigit():
                dropped.update(int(o[1:]) * 10 + j for j in range(10))
    cuts = [(float(x), float(y), float(r)) for _, x, y, r in cfg.get("landmarks", {}).get("cut", [])]
    if a.src == "prep":
        blds, nsrc = load_prep(a.region)
        print("source: %d prep.pkl files, %d buildings" % (nsrc, len(blds)))
    else:
        blds = load_osm(a.region, cfg)
        print("source: OSM snapshot + tile files, %d building ways" % len(blds))
    kept = {}
    for i, b in blds.items():
        if i in dropped:
            continue
        c = O.centroid(b["ring"])
        if any(math.hypot(c[0] - x, c[1] - y) < r for x, y, r in cuts):
            continue
        if abs(O.area(b["ring"])) < a.min_area:
            continue
        kept[i] = (b, c, [p[0] for p in b["ring"]], [p[1] for p in b["ring"]])
    bad = []
    for it in inv:
        f = foot.get(it["node"])
        if not f:
            continue
        lrings = [[tuple(p) for p in r] for r in f["rings"] if len(r) > 2] + [[tuple(p) for p in pt["ring"]] for pt in f.get("parts", []) if len(pt["ring"]) > 2]             + [[tuple(p) for p in r] for r in f.get("lot", []) if len(r) > 2]
        for lr in lrings:
            x0, x1 = min(p[0] for p in lr) - a.margin, max(p[0] for p in lr) + a.margin
            y0, y1 = min(p[1] for p in lr) - a.margin, max(p[1] for p in lr) + a.margin
            for i, (b, c, xs, ys) in kept.items():
                if max(xs) < x0 or min(xs) > x1 or max(ys) < y0 or min(ys) > y1:
                    continue
                rel, d = ring_rel(lr, b["ring"], a.margin)
                if rel:
                    ov = overlap_m2(lr, b["ring"]) if rel == "overlap" else 0.0
                    if rel == "overlap" and ov < a.min_overlap:
                        continue                                    # shared wall / a few cm of OSM drift, not a building inside the model
                    bad.append((it["node"], i, rel, d, abs(O.area(b["ring"])), b.get("height"), b["tags"].get("name") or b["tags"].get("building", ""), c, ov))
    seen = set()
    print("%d landmarks, %d dropped ids, %d cut circles, margin %.1f m" % (len(inv), len(dropped), len(cuts), a.margin))
    if not bad:
        print("OK: no tile building intersects a landmark footprint")
        return 0
    print("%-22s %-12s %-8s %6s %8s %7s %6s  %-10s  %s" % ("landmark", "building", "kind", "dist m", "area m2", "in m2", "h m", "scene x,z", "tag"))
    for n, i, rel, d, ar, h, tag, c, ov in sorted(bad, key=lambda r: (r[0], r[1])):
        if (n, i) in seen:
            continue
        seen.add((n, i))
        print("%-22s w%-11d %-8s %6.1f %8.0f %7.0f %6s  %5.0f,%-5.0f %s" % (n, i, rel, d, ar, ov, "-" if h is None else "%.1f" % h, c[0], -c[1], tag))
    print("FAIL: %d building(s) inside / next to %d landmark(s)" % (len(seen), len({n for n, _ in seen})))
    return 1


if __name__ == "__main__":
    sys.exit(main())

"""Window-unit coverage by style x wall kind (painted windows vs units built), skip reasons, units/tris per lod. Pure python (no Blender): python pipeline/cov_stats.py  (~1 min)."""
import sys, os, pickle, math, collections, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import osmdata as O, bldg as BG, citygen as C, neardetail as ND, wlayout as WL, groundgen as G, signage as SG
C.Soup.tess = staticmethod(lambda ring, holes=(): (list(ring), [(0,i,i+1) for i in range(1,len(ring)-1)]))
P = pickle.load(open(os.path.join(os.path.dirname(HERE), "data", "work", "prep.pkl"), "rb"))
SG.set_roads(P["roads"]); rg = BG.road_grid(P["roads"]); lots = BG.make_lots(P["buildings"], rg); grid = BG.LotGrid(lots)
print("lots", len(lots), "whole", sum(1 for l in lots if l["whole"]))
fih = collections.Counter(); paint = collections.Counter(); built = collections.Counter(); walls = collections.Counter(); wlen = collections.Counter()
t0 = time.time()
S = C.Soup(); NS = C.Soup()
for l in lots:
    if l["whole"]: continue
    BG.gen_lot(S, l, grid, rg)
    ND.lot_detail(NS, l, grid, rg)
    if "edges" not in l: continue
    fh = max(l["floorH"], 2.5)
    for e in l["edges"]:
        if not e["segs"]: continue
        walls[(l["typ"], e["kind"])] += 1
        if e["L"] < 1.5 or l["typ"] not in WL.GH: continue
        w = e.get("_w") or WL.windows(l["typ"], l["seed"], fh, min(e["L"], 63.0), l["H"], e["kind"])
        for wn in w:
            if wn["t"] == "win" and not wn["hole"]:
                paint[(l["typ"], e["kind"])] += 1
                if wn.get("_built"):
                    built[(l["typ"], e["kind"])] += 1; fih[(e["kind"], wn["fi"])] += 1
print("t", time.time() - t0)
for k in sorted(set(paint) | set(walls)):
    print("typ %d kind %d walls %d painted %d built %d" % (k[0], k[1], walls[k], paint[k], built[k]))
import winunit
print(dict(winunit.STATS)); print(ND.SKIP); print("tris", NS.n_tris())

print(sorted(fih.items()))
